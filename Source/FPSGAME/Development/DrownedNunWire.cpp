#include "BriarHoodWire.h"
#if WITH_EDITOR
#include "KukriCombatWireAudit.h"
#include "../Monsters/DrownedNunLord.h"
#include "../Monsters/DrownedNunShield.h"
#include "../Monsters/DrownedNunWater.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/FatZombieAnimInstance.h"
#include "../Skills/ColdSteelSkillTypes.h"
#include "Animation/AnimSequence.h"
#include "EngineUtils.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Kismet/GameplayStatics.h"

void ABriarWireController::ReadNun()
{
    for(TActorIterator<ADrownedNunLord> It(GetWorld());It;++It)
    {
        ADrownedNunLord& N=**It;
        if(!N.bLoaded)continue;
        auto* Mesh=N.GetMesh();
        Mesh->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        if(!bReady)
        {
            bReady=true;
            UE_LOG(LogTemp,Display,TEXT("DN_READY clips=%d sounds=%d data=%d shield=%d"),N.Clips.Num(),N.Waves.Num(),
                int32(N.Water->Cache!=nullptr),int32(N.WardOptics!=nullptr));
            if(!HasAuthority())ServerBriarReady();
        }
        if(LastSerial!=N.Motion.Serial&&N.Presented==N.Motion.Serial)
        {
            if(const auto* A=Cast<UFatZombieAnimInstance>(Mesh->GetAnimInstance());A&&A->ActiveClip)
            {
                LastSerial=N.Motion.Serial;
                UE_LOG(LogTemp,Display,TEXT("DN_POSE serial=%d action=%d clip=%s elapsed=%.4f at=%.4f"),
                    LastSerial,int32(N.Motion.Action),*A->ActiveClip->GetName(),N.Clock()-N.Motion.Start,A->ClipTime);
            }
        }
        float Shield=0,Limit=0;
        N.Combat->GetShield(Shield,Limit);
        if(Shield!=LastWard)
        {
            UE_LOG(LogTemp,Display,TEXT("DN_HUD value=%.1f max=%.1f visible=%d"),Shield,Limit,int32(N.Ward->IsVisible()));
            LastWard=Shield;
        }
        if(N.Burst.At>0&&LastBurst!=N.Burst.At)
        {
            LastBurst=N.Burst.At;
            UE_LOG(LogTemp,Display,TEXT("DN_RING sectors=%d age=%.3f"),N.Burst.Limits.Num(),N.Clock()-LastBurst);
        }
        uint8 Flying=0;
        for(int32 J=0;J<N.Bolts.Num();++J)if(N.Bolts[J]->IsVisible())Flying|=1<<J;
        if(Flying!=LastFlying){UE_LOG(LogTemp,Display,TEXT("DN_BOLT mask=%d"),int32(Flying));LastFlying=Flying;}
    }
}

void ABriarWireMode::TickNun()
{
    ADrownedNunLord* N=Nun.Get();
    APawn* P=Peer?Peer->GetPawn():nullptr;
    if(!N||!P||!Peer->bReady||!N->bLoaded)return;
    auto* HP=P->FindComponentByClass<UFPSCombatHealthComponent>();
    if(!HP){Finish(false);return;}
    const double T=GetWorld()->GetTimeSeconds();
    const float Age=float(T-At);
    // Actual combat selector and controller, two successive no-CD cases on each side.
    constexpr float Dist[]={134,134,290,900,1070,1070,320,410,410,410,410,410,410};
    constexpr float End[]={1.76f,1.76f,2.53f,3.44f,3.22f,3.22f,2.4f,2.7f,2.4f,6.8f,5.95f,1.8f,4.4f};
    if(Stage>=0&&HP->Health<PriorHP-.01f)
    {
        ++Contacts;
        UE_LOG(LogTemp,Display,TEXT("DN_DAMAGE stage=%d hit=%d t=%.3f amount=%.1f"),Stage,Contacts,Age,PriorHP-HP->Health);
        PriorHP=HP->Health;
    }
    if(Stage<0||Age>=End[Stage])
    {
        if(Stage>=0)UE_LOG(LogTemp,Display,TEXT("DN_DONE stage=%d hits=%d lost=%.2f ward=%.1f ring=%.2f push=%u"),
            Stage,Contacts,CaseHP-HP->Health,N->WardHealth,N->Burst.At,HP->GetUnifiedFallbackKnockbackCount());
        if(++Stage>=int32(UE_ARRAY_COUNT(End))){Finish(true);return;}
        HP->ClearDialogueInvulnerable();
        // The profile owns maximum health and periodically restores it. Use its
        // real limit so the profile clamp cannot masquerade as an extra strike.
        HP->Health=CaseHP=PriorHP=HP->MaxHealth;
        if(IsValid(Screen)){Screen->Destroy();Screen=nullptr;}
        At=T;Contacts=Pulse=0;
        N->SetActorLocationAndRotation(P->GetActorLocation()-FVector(Dist[Stage],0,P->GetActorLocation().Z-98.15),
            FRotator::ZeroRotator,false,nullptr,ETeleportType::TeleportPhysics);
        N->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
        if(Stage==6)N->NextArc=0.;
        const bool Started=Stage<7?N->Combat->TryAttack(P):false;
        if(Stage==9)N->SetNetCullDistanceSquared(100.f);
        if(Stage==11)N->TryStartMonsterKnockdown(P,FVector(850,0,520),1.2f);
        if(Stage==12)UGameplayStatics::ApplyDamage(N,100000.f,Peer,P,UDamageType::StaticClass());
        UE_LOG(LogTemp,Display,TEXT("DN_CASE stage=%d serial=%u start=%d action=%d ds=%d data=%d sounds=%d"),
            Stage,N->Motion.Serial,int32(Started),int32(N->Motion.Action),int32(GetNetMode()==NM_DedicatedServer),
            int32(N->Water->Cache!=nullptr),N->Waves.Num());
        return;
    }
    if(Stage==6&&Pulse==0&&Age>.26f)
    {
        ++Pulse;
        Screen=GetWorld()->SpawnActor<AKukriWireMetalWall>(P->GetActorLocation()-FVector(143,0,0),FRotator::ZeroRotator);
    }
    if(Stage==9&&Pulse==0&&Age>.7f){++Pulse;N->SetNetCullDistanceSquared(FMath::Square(7500.f));N->ForceNetUpdate();}
    if(Stage==7||Stage==8||Stage==10)
    {
        if(Pulse<3&&Age>.10f+.15f*Pulse)
        {
            ++Pulse;
            // Directly supply accepted contacts. Never alter inventory or pretend to validate a client gun.
            const uint32 Id=Stage*100+Pulse;
            N->ObserveGunContact(P,Id,T);N->ObserveGunContact(P,Id,T);
            UE_LOG(LogTemp,Display,TEXT("DN_PRESSURE stage=%d n=%d hp=%.1f"),Stage,Pulse,N->WardHealth);
        }
        if(Stage==7&&Pulse>=3&&Pulse<=4&&Age>.81f+.38f*(Pulse-3))
        {
            const FVector Start=P->GetPawnViewLocation();
            const FVector D=(N->GetActorLocation()-Start).GetSafeNormal();
            FHitResult H;
            FCollisionQueryParams Q(SCENE_QUERY_STAT(DNWire),true,P);
            const bool Live=DNWard::Trace(GetWorld(),P,H,Start,Start+D*680.,ECC_Visibility,Q)&&N->IsWardSurface(H);
            FHitResult Rewound(N,N->GetMesh(),N->GetActorLocation(),-D);
            Rewound.TraceStart=Start;Rewound.ImpactPoint=N->GetActorLocation();Rewound.bBlockingHit=true;
            const bool Replay=DNWard::ClipReport(Rewound,P,T-.075);
            const float Before=N->Health;
            FColdSteelSkillShot Shot;
            if(Live&&Replay)DNWard::Stop(Pulse==3?H:Rewound,P,Pulse==3?120.f:215.f,D,Shot);
            ++Pulse;
            UE_LOG(LogTemp,Display,TEXT("DN_BLOCK live=%d rewind=%d ward=%.1f body=%.1f"),int32(Live),int32(Replay),N->WardHealth,Before-N->Health);
        }
    }
}
#endif
