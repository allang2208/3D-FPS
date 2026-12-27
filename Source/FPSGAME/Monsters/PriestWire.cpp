#include "PriestWire.h"
#include "ChoirScore.h"
#include "MonsterAIController.h"
#include "MonsterCombatComponent.h"
#include "FatZombieAnimInstance.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Engine/World.h"
#include "Engine/DamageEvents.h"
#include "Engine/NetDriver.h"
#include "EngineUtils.h"
#include "Misc/CommandLine.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Animation/AnimSequence.h"

namespace PriestWire
{
    static bool Enabled()
    {
#if WITH_EDITOR
        static const bool Audit=FParse::Param(FCommandLine::Get(),TEXT("DHPWire"));
        return Audit;
#else
        return false;
#endif
    }
}
APriestWireMode::APriestWireMode()
{
    PlayerControllerClass=APriestWireController::StaticClass();
    DefaultPawnClass=APriestWireTarget::StaticClass();
}
void APriestWireMode::BeginPlay()
{
    Super::BeginPlay();
    if(!PriestWire::Enabled())return;
    auto* Pad=GetWorld()->SpawnActor<AActor>();
    auto* Floor=NewObject<UBoxComponent>(Pad);
    Pad->SetRootComponent(Floor);Floor->SetBoxExtent(FVector(3200,3200,50));
    Floor->SetWorldLocation(FVector(0,0,950));Floor->SetCollisionProfileName(TEXT("BlockAll"));Floor->RegisterComponent();
    if(GetWorld()->GetNetDriver())UE_LOG(LogTemp,Display,TEXT("DHP_WIRE_READY netmode=%d"),int32(GetNetMode()));
}
float APriestWireTarget::TakeDamage(float Amount,const FDamageEvent& Event,AController* By,AActor* Source)
{
    if(PriestWire::Enabled()&&Cast<ADarkHighPriestBoss>(Source)&&Amount>0.f){++Count;return Amount;}
    return Super::TakeDamage(Amount,Event,By,Source);
}
void APriestWireController::ServerObservePriest_Implementation(int32 Flags,int32 LocalHits,int32 Casts,int32 Breaks)
{
    if(!PriestWire::Enabled()||IsLocalController())return;
    Remote=Flags;VoiceCount=Casts;BreakCount=Breaks;
    Good&=LocalHits==0;
}
void APriestWireController::ClientPriestFinished_Implementation(bool Passed)
{
    if(!PriestWire::Enabled())return;
    UE_LOG(LogTemp,Display,TEXT("DHP_WIRE_CLIENT pass=%d mask=%x"),Passed,Seen);
    EndAt=GetWorld()->GetRealTimeSeconds()+.5;
}
void APriestWireController::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
#if WITH_EDITOR
    if(!PriestWire::Enabled()||!GetWorld()->GetNetDriver())return;
    const double Real=GetWorld()->GetRealTimeSeconds();
    if(Watchdog==0.)Watchdog=Real+180.;
    if(EndAt>0.||Real>Watchdog)
    {
        if(Real>EndAt)FPlatformMisc::RequestExit(false);
        return;
    }
    auto* Probe=Cast<APriestWireTarget>(GetPawn());
    if(!Probe)return;
    if(!HasAuthority())
    {
        if(!IsLocalController())return;
        if(!Boss.IsValid())for(TActorIterator<ADarkHighPriestBoss> It(GetWorld());It;++It){Boss=*It;break;}
        auto* P=Boss.Get();if(!P||P->HasAuthority())return;
        const int32 Before=Seen;
        const auto* Anim=Cast<UFatZombieAnimInstance>(P->GetMesh()->GetAnimInstance());
        if(P->bShowingEntry&&P->Age()>.65&&P->Age()<3.1&&Anim&&Anim->ActiveClip==P->EntryClip&&
           FMath::Abs(Anim->ClipTime-P->Age())<.18)Seen|=1<<8;
        const int32 Id=int32(P->Rite.Move);
        if(P->State==ENurseState::Attack&&P->Rite.bLocked&&P->Moves.IsValidIndex(Id)&&
           P->Rite.Serial==P->PresentedSerial&&Anim&&Anim->ActiveClip==P->Moves[Id]&&
           FMath::Abs(Anim->ClipTime-(P->Now()-P->Rite.Started))<.18)
        {
            const int32 Marks=Id==4||Id==5?3:Id==6?16:0;
            if(P->Rite.Marks.Num()==Marks)Seen|=1<<Id;
        }
        if(P->bGlassVisible&&P->Shield.Remaining>0)Seen|=1<<9;
        if(P->PresentedRipples>0)Seen|=1<<10;
        if(P->PresentedBreaks==1)Seen|=1<<11;
        if((Seen&(1<<11))&&!P->bGlassVisible)Seen|=1<<12;
        if(P->bDismountPresented&&P->State==ENurseState::Dead&&P->GetMesh()->GetSingleNodeInstance())Seen|=1<<13;
        if(Seen!=Before||VoiceCount!=int32(P->PresentedRiteVoices)||BreakCount!=int32(P->PresentedBreaks))
        {
            VoiceCount=P->PresentedRiteVoices;BreakCount=P->PresentedBreaks;
            ServerObservePriest(Seen,Probe->Count,VoiceCount,BreakCount);
            UE_LOG(LogTemp,Display,TEXT("DHP_WIRE_OBS flags=%x id=%d age=%.3f localHits=%d voices=%d ripples=%u breaks=%d"),
              Seen,Id,P->Age(),Probe->Count,VoiceCount,P->PresentedRipples,BreakCount);
        }
        return;
    }
    if(IsLocalController())
    {
        if(Phase==-3){Probe->GetCharacterMovement()->DisableMovement();Probe->SetActorLocation(FVector(0,2600,1100));Phase=-2;}
        return;
    }
    if(Boss.IsValid()&&Phase>=0&&Phase<8)
    {
        auto* CastOwner=Boss.Get();
        if(!bReportedTargetLoss&&CastOwner->State==ENurseState::Attack&&CastOwner->CombatTarget()!=Probe)
        {
            bReportedTargetLoss=true;
            UE_LOG(LogTemp,Display,TEXT("DHP_WIRE_PERCEPTION id=%d retained=%d"),Phase,CastOwner->RiteTarget.Get()==Probe);
        }
        if(!bReportedLock&&CastOwner->Rite.bLocked&&CastOwner->Rite.Move!=EChoirMove::None)
        {
            bReportedLock=true;
            UE_LOG(LogTemp,Display,TEXT("DHP_WIRE_LOCK id=%d range=%.1f dz=%.1f marks=%d"),Phase,
                FVector::Dist2D(CastOwner->GetActorLocation(),Probe->GetActorLocation()),
                CastOwner->GetActorLocation().Z-Probe->GetActorLocation().Z,CastOwner->Rite.Marks.Num());
        }
    }
    if(Real<At)return;
    if(Phase==-3)
    {
        Probe->GetCharacterMovement()->DisableMovement();
        Probe->GetCapsuleComponent()->SetCapsuleSize(42,92);Probe->SetActorLocation(FVector(750,0,1094));
        auto* P=GetWorld()->SpawnActor<ADarkHighPriestBoss>(FVector(0,0,1161.9),FRotator::ZeroRotator);if(!P)return;
        Boss=P;
        if(auto* AI=Cast<AMonsterAIController>(P->GetController()))AI->SetDecisionEnabled(false);
        if(GetNetMode()==NM_DedicatedServer)
            Good&=!P->Ink&&!P->Glow&&!P->Bounce&&!P->WardGlass&&!P->EntryVoice&&!P->RiteVoice&&!P->BreakVoice&&P->RiteSounds.IsEmpty();
        UE_LOG(LogTemp,Display,TEXT("DHP_WIRE_ROLE dedicated=%d assets=%d roleOK=%d"),GetNetMode()==NM_DedicatedServer,P->RiteSounds.Num(),Good);
        // Open the actor channel after the entrance has started, as with late relevancy.
        P->SetReplicates(false);Phase=-2;At=Real+.84;return;
    }
    auto* P=Boss.Get();
    if(!P&&Phase<11)return;
    if(Phase==-2){P->SetReplicates(true);P->ForceNetUpdate();Phase=-1;At=Real+2.65;return;}
    if(Phase==-1&&(P->bShowingEntry||!P->AttackCooldownReady()||(Remote==0&&P->Age()<6.)))return;
    if(Phase<8)
    {
        if(Phase>=0)
        {
            const int32 Expected=Phase==6?2:Phase==7?0:1;
            const int32 Hits=Probe->Count-BaseCount;
            Good&=Hits==Expected&&bReportedLock;
            UE_LOG(LogTemp,Display,TEXT("DHP_WIRE_HIT move=%s count=%d expected=%d"),Choir::Notes[Phase].Id,Hits,Expected);
        }
        ++Phase;
        if(Phase<8)
        {
            constexpr double Ranges[]={198,207,908,550,584,706,735,456};
            P->SetActorLocationAndRotation(FVector(0,0,1161.9),FRotator::ZeroRotator,false,nullptr,ETeleportType::TeleportPhysics);
            Probe->SetActorLocation(FVector(Ranges[Phase],0,1094),false,nullptr,ETeleportType::TeleportPhysics);
            P->GetCharacterMovement()->StopMovementImmediately();
            P->ReviewMove=EChoirMove(Phase);BaseCount=Probe->Count;
            bReportedLock=false;bReportedTargetLoss=false;
            const bool Fired=P->Combat->TryAttack(Probe);
            Good&=Fired&&P->Rite.Move==P->ReviewMove;
            UE_LOG(LogTemp,Display,TEXT("DHP_WIRE_CAST id=%d fired=%d serial=%d"),Phase,Fired,P->Rite.Serial);
            At=Real+Choir::Notes[Phase].Frames/60.+1.94;
            return;
        }
    }
    if(Phase==8)
    {
        Good&=P->Shield.Remaining>0;
        P->TakeDamage(150.f,FDamageEvent(),this,Probe);Phase=9;At=Real+.40;return;
    }
    if(Phase==9)
    {
        P->TakeDamage(P->Shield.Maximum*2.4f,FDamageEvent(),this,Probe);
        Good&=P->Shield.bShattered&&P->Shield.Remaining==0;Phase=10;At=Real+1.92;return;
    }
    if(Phase==10)
    {
        P->TakeDamage(9999999.f,FDamageEvent(),this,Probe);Phase=11;At=Real+2.1;return;
    }
    const bool Passed=Good&&Remote==0x3fff&&VoiceCount==8&&BreakCount==1;
    UE_LOG(LogTemp,Display,TEXT("DHP_WIRE_HOST pass=%d flags=%x hits=%d casts=%d breaks=%d net=%d"),Passed,Remote,Probe->Count,VoiceCount,BreakCount,int32(GetNetMode()));
    ClientPriestFinished(Passed);EndAt=Real+1.7;
#endif
}
