#include "GuardDropWireAudit.h"
#include "KukriCombatWireAudit.h"
#include "../FPSGAMECharacter.h"
#include "../Monsters/PriestessGuardLord.h"
#include "../Monsters/MonsterAIController.h"
#include "../Monsters/MonsterTraits.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Multiplayer/ColdSteelSharedInventorySubsystem.h"
#include "../UI/ColdSteelPickup.h"
#include "../UI/ColdSteelStatusModel.h"
#include "GameFramework/DamageType.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"

namespace GuardCheck
{
    bool Enabled()
    {
#if WITH_EDITOR
        static const bool Flag=FParse::Param(FCommandLine::Get(),TEXT("GuardDropWire"));
        return Flag;
#else
        return false;
#endif
    }
    constexpr TCHAR Plan[]=TEXT("craft_plan_tailor_set_priestess_guard");
    int32 Bodies(UWorld* World)
    {
        int32 Bits=0;
        for (TActorIterator<APriestessGuardLord> It(World);It;++It)
        {
            if (!It->IsMonsterDead() || It->CurrentAction().Motion!=EPriestessMotion::Dead ||
                It->GetMesh()->GetCollisionEnabled()!=ECollisionEnabled::NoCollision) continue;
            int32 Props=0;
            TInlineComponentArray<UStaticMeshComponent*> Parts(*It);
            for(const auto* Part:Parts)
                if(Part && Part->IsRegistered() && Part->GetStaticMesh() && Part->GetStaticMesh()->GetName()==TEXT("SM_PG_Halberd")
                    && Part->GetCollisionEnabled()==ECollisionEnabled::NoCollision) ++Props;
            const bool Dedicated=World->GetNetMode()==NM_DedicatedServer;
            if(Props==(Dedicated?0:1) && !It->IsActorTickEnabled() &&
                (Dedicated || It->GetMesh()->bPauseAnims))
                Bits|=It->CurrentAction().bReactionBridge?2:1;
        }
        return Bits;
    }
    FString Items(UWorld* World,int32& Count,AColdSteelPickup*& First)
    {
        TArray<FString> Keys;
        First=nullptr;
        for (TActorIterator<AColdSteelPickup> It(World);It;++It)
        {
            const auto& Item=It->GetSharedItem();
            if(Item.Definition!=Plan) continue;
            if(Item.Count!=1 || Item.InstanceId.IsEmpty() || Item.Place!=2 || Item.Map!=TEXT("Entry")){Count=-2;return TEXT("Invalid");}
            Keys.Add(Item.InstanceId);
            if(!First) First=*It;
        }
        Count=Keys.Num();
        Keys.Sort();
        return FString::Join(Keys,TEXT(","));
    }
}

AGuardDropWireMode::AGuardDropWireMode()
{
    PlayerControllerClass=AGuardDropWireController::StaticClass();
    PlayerStateClass=AColdSteelPlayerState::StaticClass();
    DefaultPawnClass=AFPSGAMECharacter::StaticClass();
}
void AGuardDropWireMode::BeginPlay()
{
    Super::BeginPlay();
    if(!GuardCheck::Enabled())return;
    GetWorld()->SpawnActor<AKukriCombatWireFloor>(FVector(0,0,-20),FRotator::ZeroRotator);
    UE_LOG(LogTemp,Display,TEXT("PG_DROP_READY dedicated=%d"),GetNetMode()==NM_DedicatedServer);
}
void AGuardDropWireController::ServerObservedPlans_Implementation(int32 Count,const FString& Keys,int32 Bodies)
{
    if(!GuardCheck::Enabled()||IsLocalController()||Keys.Len()>160)return;
    Observed=Count;PeerKeys=Keys;PeerPose=Bodies;
}
void AGuardDropWireController::ClientEndGuardAudit_Implementation(bool Passed)
{
    if(!GuardCheck::Enabled())return;
    UE_LOG(LogTemp,Display,TEXT("PG_DROP_CLIENT passed=%d"),Passed);
    Exit=GetWorld()->GetRealTimeSeconds()+.5;
}
void AGuardDropWireController::Tick(float Dt)
{
    Super::Tick(Dt);
    if(!GuardCheck::Enabled() || !GetWorld()->GetNetDriver())return;
    const double Time=GetWorld()->GetRealTimeSeconds();
    if(Exit>0.){if(Time>Exit)FPlatformMisc::RequestExit(false);return;}
    APawn* P=GetPawn();
    if(!P)return;
    if(HasAuthority() && IsLocalController())
    {
        if(!Stage){P->SetActorLocation(FVector(1150,0,99));Stage=1;}
        return;
    }
    int32 Count=0;
    AColdSteelPickup* Pickup=nullptr;
    const FString Keys=GuardCheck::Items(GetWorld(),Count,Pickup);
    const int32 Bodies=GuardCheck::Bodies(GetWorld());
    if(!HasAuthority())
    {
        if(IsLocalController() && (LastSent!=Count||LastPose!=Bodies))
        {
            LastSent=Count;LastPose=Bodies;
            UE_LOG(LogTemp,Display,TEXT("PG_DROP_OBSERVE plans=%d settled=%d"),Count,Bodies);
            ServerObservedPlans(Count,Keys,Bodies);
        }
        return;
    }
    auto* PS=GetPlayerState<AColdSteelPlayerState>();
    auto* Model=PS?PS->GetShadowModel():nullptr;
    if(!PS||!PS->IsGuestInitialized()||!Model||Model->RuntimePawn()!=P||Observed==-1)return;
    auto* Shared=GetWorld()->GetSubsystem<UColdSteelSharedInventorySubsystem>();
    if(!Stage)
    {
        P->SetActorLocation(FVector(520,0,99));
        ClientSetLocation(P->GetActorLocation(),FRotator(0,180,0));
        auto Spawn=[&](float Y)
        {
            auto* Guard=GetWorld()->SpawnActor<APriestessGuardLord>(FVector(0,Y,97),FRotator::ZeroRotator);
            if(Guard)if(auto* AI=Cast<AMonsterAIController>(Guard->GetController()))AI->SetDecisionEnabled(false);
            return Guard;
        };
        Up=Spawn(-195);Down=Spawn(195);
        if(auto* Cleanup=Spawn(560))Cleanup->Destroy();
        Good=Count==0 && Shared && Up.IsValid() && Down.IsValid() && Down->TryStartMonsterKnockdown(nullptr,FVector::ZeroVector,4.f);
        if(Down.IsValid()) Down->SetNetCullDistanceSquared(1.f);
        Start=Time;Stage=1;
        UE_LOG(LogTemp,Display,TEXT("PG_DROP_SPAWN good=%d"),Good);
        return;
    }
    const double Age=Time-Start;
    if(Good && Stage==1 && Age>=1.65)
    {
        Good=Count==0;
        for(auto* Guard:{Up.Get(),Down.Get()})
        {
            if (!Guard){Good=false;continue;}
            UGameplayStatics::ApplyDamage(Guard,1000000.f,this,P,UDamageType::StaticClass());
            UGameplayStatics::ApplyDamage(Guard,1000000.f,this,P,UDamageType::StaticClass());
            MonsterTraits::TryDropDeathLoot(Guard,this);
            Good &= Guard->IsMonsterDead();
        }
        Stage=2;
        UE_LOG(LogTemp,Display,TEXT("PG_DROP_TWO_KILLS good=%d"),Good);
    }
    if(Good && Stage==2 && Age>=4.65)
    {
        Stage=3;
        Down->SetNetCullDistanceSquared(FMath::Square(9500.f));
        Down->ForceNetUpdate();
        UE_LOG(LogTemp,Display,TEXT("PG_DROP_LATE plans=%d registered=%d settled=%d"),Count,Shared->Data().Drops.Num(),Bodies);
    }
    if(Good && Stage==3 && Age>=5.25 && PeerPose==3 && Observed==2 && Pickup)
    {
        Good=Count==2 && Keys==PeerKeys && Bodies==3 && Shared->Data().Drops.Num()==2;
        const FVector Near=Pickup->GetActorLocation()+FVector(35,0,85);
        P->SetActorLocation(Near,false,nullptr,ETeleportType::TeleportPhysics);
        ClientSetLocation(Near,FRotator::ZeroRotator);
        Stage=4;
    }
    if(Good && Stage==4 && Age>=5.65 && Pickup)
    {
        // Submit the same server-side pickup twice; the stale instance must be rejected.
        FString Reason;
        const bool Taken=Shared->Pickup(Model,PS,Pickup,true,Reason);
        const bool Duplicate=Shared->Pickup(Model,PS,Pickup,true,Reason);
        int64 Units=0;
        for(const auto& Item:Model->Items())if(Item.Definition==GuardCheck::Plan && Item.Place!=2) Units+=Item.Count;
        UE_LOG(LogTemp,Display,TEXT("PG_DROP_PICKUP taken=%d duplicate=%d units=%lld reason=%s"),Taken,Duplicate,Units,*Reason);
        Good=Taken&&!Duplicate&&Units==1;
        Stage=5;
        return;
    }
    if((Stage==5 && Observed==1 && PeerKeys==Keys) || !Good || Age>13.)
    {
        const bool Passed=Good && Stage==5 && Count==1 && Observed==1 && PeerKeys==Keys && Shared->Data().Drops.Num()==1;
        UE_LOG(LogTemp,Display,TEXT("PG_DROP_HOST passed=%d stage=%d world=%d guest=%d settled=%d guestPose=%d"),Passed,Stage,Count,Observed,Bodies,PeerPose);
        ClientEndGuardAudit(Passed);
        Exit=Time+2.;
    }
}
