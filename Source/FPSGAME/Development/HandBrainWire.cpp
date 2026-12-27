#include "HandBrainWire.h"
#include "KukriCombatWireAudit.h"
#include "DevelopmentSpawnComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Monsters/HandBrainMonster.h"
#include "../Monsters/HandBrainEffects.h"
#include "../Monsters/HandBrainFearComponent.h"
#include "../Monsters/MonsterAIController.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/MonsterCorpseRagdollComponent.h"
#include "Kismet/GameplayStatics.h"
#include "GameFramework/DamageType.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/StatusEffectsComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Engine/NetDriver.h"
#include "Engine/World.h"
#include "Engine/Engine.h"
#include "TimerManager.h"
#include "EngineUtils.h"

namespace HBWire
{
    bool Enabled()
    {
#if WITH_EDITOR
        static const bool Active=FParse::Param(FCommandLine::Get(),TEXT("HandBrainWire"));
        return Active;
#else
        return false;
#endif
    }
    void Configure(UWorld* World)
    {
#if DO_ENABLE_NET_TEST
        if(auto* Driver=World->GetNetDriver())
        {
            FPacketSimulationSettings Settings;
            const bool Lag=FParse::Param(FCommandLine::Get(),TEXT("HBWeak"));
            Settings.PktLag=Lag?65:0;
            Settings.PktLoss=Lag?3:0;
            Driver->SetPacketSimulationSettings(Settings);
            UE_LOG(LogTemp,Display,TEXT("HBW_NET lag=%d loss=%d"),Driver->PacketSimulationSettings.PktLag,Driver->PacketSimulationSettings.PktLoss);
        }
#endif
    }
    const TCHAR* const Names[]={TEXT("guest"),TEXT("host"),TEXT("dodge"),TEXT("inside"),TEXT("interrupt"),
        TEXT("cleanse"),TEXT("late"),TEXT("left"),TEXT("right"),TEXT("slam"),TEXT("howl"),TEXT("death")};
    UFPSCombatHealthComponent* Life(APawn* P){return P?P->FindComponentByClass<UFPSCombatHealthComponent>():nullptr;}
}

void AHandBrainWireController::ServerReadyForBrain_Implementation()
{
    if(HBWire::Enabled())ReadyForBrain=true;
}
void AHandBrainWireController::Report()
{
    if(Stage<0||!GetPawn())return;
    const auto* E=GetPawn()->FindComponentByClass<UHandBrainEyeView>();
    const auto* S=GetPawn()->FindComponentByClass<UCombatStatusFormula>();
    UE_LOG(LogTemp,Display,TEXT("HBW_RX case=%s mask=%d early=%.3f endView=%d endLease=%d endLock=%d"),
        HBWire::Names[Stage],Seen,FirstAge,int32(E&&E->Ready),int32(UHandBrainGripLease::Restrains(GetPawn())),int32(S&&S->BlocksMovement()));
}
void AHandBrainWireController::ClientBrainCase_Implementation(int32 Index)
{
    if(!HBWire::Enabled())return;
    Report();
    Seen=0;FirstAge=-1.f;
    Stage=Index;
    if(Index==6&&!HasAuthority()&&FParse::Param(FCommandLine::Get(),TEXT("HBReentryGC")))
    {
        FTimerHandle GC,Probe;
        GetWorld()->GetTimerManager().SetTimer(GC,FTimerDelegate::CreateLambda([]()
        {if(GEngine)GEngine->ForceGarbageCollection(true);}),.26f,false);
        GetWorld()->GetTimerManager().SetTimer(Probe,FTimerDelegate::CreateLambda([]()
        {
            const FSoftObjectPath ClassPath(TEXT("/Game/Monsters/HandBrain/BP_HandBrain.BP_HandBrain_C"));
            UE_LOG(LogTemp,Display,TEXT("HBW_REENTRY resident=%d"),int32(ClassPath.ResolveObject()!=nullptr));
        }),.88f,false);
    }
    if(Index<0)ExitAt=GetWorld()->GetRealTimeSeconds()+.45;
}
void AHandBrainWireController::Tick(float Delta)
{
    Super::Tick(Delta);
    if(!HBWire::Enabled()||!IsLocalController())return;
    if(ExitAt>0.&&GetWorld()->GetRealTimeSeconds()>=ExitAt){FPlatformMisc::RequestExit(false);return;}
    APawn* P=GetPawn();
    if(!P)return;
    for(TActorIterator<AHandBrainMonster> It(GetWorld());It;++It)
    {
        auto* M=*It;
        if(!ReadyForBrain)
        {
            ReadyForBrain=true;
            if(!HasAuthority()){HBWire::Configure(GetWorld());ServerReadyForBrain();}
            UE_LOG(LogTemp,Display,TEXT("HBW_READY local=%d"),int32(HasAuthority()));
        }
        if(Stage<0)continue;
        if(M->State==EHandBrainState::Grasp)
        {
            if(FirstAge<0.)FirstAge=M->StateSeconds;
            if(M->AttackCast.Marks)Seen|=1;
            if(M->FirstPalm&&M->AttackCast.Marks==1&&!M->AttackCast.Resolved)Seen|=64;
            if(M->AttackCast.CaughtFirst.Contains(P))Seen|=128;
            if(M->GraspCrown&&M->GraspCrown->IsVisible())Seen|=256;
        }
        if(M->State==EHandBrainState::SweepLeft)Seen|=512;
        if(M->State==EHandBrainState::SweepRight)Seen|=1024;
        if(M->State==EHandBrainState::Slam)Seen|=2048;
        if(M->State==EHandBrainState::Howl)Seen|=4096;
        if(M->Dead())Seen|=16384;
        if(M->CorpseRagdoll->HasSoftDeath())Seen|=32768;
    }
    if(Stage<0)return;
    if(auto* Eye=P->FindComponentByClass<UHandBrainEyeView>();Eye&&Eye->Ready)
    {
        Seen|=2;
        if(Eye->Confirmed)Seen|=4;
        if(Eye->Mounted.IsValid())Seen|=8;
    }
    if(UHandBrainGripLease::Restrains(P))Seen|=16;
    if(auto* Status=P->FindComponentByClass<UCombatStatusFormula>();Status&&Status->BlocksMovement())Seen|=32;
    if(auto* Fear=P->FindComponentByClass<UHandBrainFearComponent>();Fear&&Fear->Stacks>0)Seen|=8192;
}
AHandBrainWireMode::AHandBrainWireMode()
{
    PlayerControllerClass=AHandBrainWireController::StaticClass();
    PlayerStateClass=AColdSteelPlayerState::StaticClass();
    DefaultPawnClass=AFPSGAMECharacter::StaticClass();
    PrimaryActorTick.bCanEverTick=true;
}
void AHandBrainWireMode::SpawnSubject(bool Late)
{
    if(IsValid(Brain))Brain->Destroy();
    const auto* Items=GetDefault<UDevelopmentSpawnComponent>();
    const auto* Entry=Items->Monsters.FindByPredicate([](const auto& V){return V.Id==TEXT("HandBrain");});
    if(!Entry)return;
    FActorSpawnParameters Spawn;
    Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    Brain=GetWorld()->SpawnActor<AHandBrainMonster>(Entry->CharacterClass.LoadSynchronous(),FVector(Late?0.:-620.,0,104),FRotator::ZeroRotator,Spawn);
    if(!Brain)return;
    if(auto* AI=Cast<AMonsterAIController>(Brain->GetController()))AI->SetDecisionEnabled(false);
    if(Late)Brain->SetNetCullDistanceSquared(25.);
}
void AHandBrainWireMode::BeginPlay()
{
    Super::BeginPlay();
    if(!HBWire::Enabled())return;
    GetWorld()->SpawnActor<AKukriCombatWireFloor>(FVector(0,0,-20),FRotator::ZeroRotator);
    if(auto* PC=GetWorld()->GetFirstPlayerController();PC&&PC->IsLocalController()&&PC->GetPawn())
        PC->GetPawn()->SetActorLocation(FVector(1480,670,99),false,nullptr,ETeleportType::TeleportPhysics);
    SpawnSubject(false);
    if(!Brain||!GetWorld()->GetNetDriver()){UE_LOG(LogTemp,Error,TEXT("HBW_INIT failed"));FPlatformMisc::RequestExit(false);return;}
    HBWire::Configure(GetWorld());
    UE_LOG(LogTemp,Display,TEXT("HBW_LISTEN dedicated=%d net=%d asset=%s"),int32(GetNetMode()==NM_DedicatedServer),
        int32(Brain->GetIsReplicated()),*Brain->GetClass()->GetPathName());
    GLog->Flush();
}
void AHandBrainWireMode::BeginCase()
{
    ++Stage;
    if(Stage==1&&!Host)++Stage;
    if(Stage>=UE_ARRAY_COUNT(HBWire::Names))
    {
        Peer->ClientBrainCase(-1);
        if(Host)Host->ClientBrainCase(-1);
        UE_LOG(LogTemp,Display,TEXT("HBW_END failures=%d"),Failures);
        GLog->Flush();ExitAt=GetWorld()->GetRealTimeSeconds()+1.;return;
    }
    if(Stage==6)SpawnSubject(true);
    if(!IsValid(Brain)){FPlatformMisc::RequestExit(false);return;}
    Brain->SetState(EHandBrainState::Idle);
    Brain->SlamLeft=0.f;Brain->HowlLeft=Stage==10?0.f:60.f;
    Brain->GraspLeftSeconds=Brain->SweepLeftSeconds=0.f;
    Target=Stage==1?Host->GetPawn():Peer->GetPawn();
    Start=Stage==7?FVector(0,-162,99):Stage==8?FVector(0,162,99):Stage==9?FVector(160,0,99):FVector(620,0,99);
    for(AHandBrainWireController* PC:{Host.Get(),Peer.Get()})
    {
        if(!PC||!PC->GetPawn())continue;
        APawn* P=PC->GetPawn();
        const FVector AtPoint=P==Target?Start:FVector(1480,670,99);
        P->SetActorLocation(AtPoint,false,nullptr,ETeleportType::TeleportPhysics);
        if(auto* C=Cast<ACharacter>(P))
        {
            C->GetCharacterMovement()->StopMovementImmediately();
            C->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
        }
        PC->ClientSetLocation(AtPoint,FRotator(0,180,0));
        UCombatStatusFormula::GetOrAdd(P)->CleanseDebuffs(999);
        if(auto* Health=HBWire::Life(P)){Health->Health=Health->MaxHealth;Health->ClearDialogueInvulnerable();}
        P->ForceNetUpdate();
        PC->ClientBrainCase(Stage);
    }
    Brain->SetActorLocationAndRotation(FVector(0,0,104),FRotator::ZeroRotator,false,nullptr,ETeleportType::TeleportPhysics);
    At=GetWorld()->GetTimeSeconds();
    Changed=Started=Bound=Released=false;
    Marks=Hits=0;
}
void AHandBrainWireMode::FinishCase()
{
    const float Damage=Initial-HBWire::Life(Target)->Health;
    const double Travel=FVector::Dist2D(Start,Target->GetActorLocation());
    const bool Clean=GetNetMode()!=NM_DedicatedServer||(!Brain->SpectralFX&&!Brain->GraspCrown&&!Brain->FirstPalm&&!Brain->SealSurface());
    bool Ok=Started&&Clean;
    if(Stage==2)Ok&=Damage==0.f&&!Bound;
    else if(Stage<=6)Ok&=Damage>0.f&&Bound&&Released&&Hits==1&&Marks==1;
    else if(Stage==7||Stage==8)Ok&=Damage>0.f&&Travel>55.;
    else if(Stage==9)Ok&=Damage>0.f&&FMath::Abs(Brain->SlamCenter.Z-3.f)<5.f;
    else if(Stage==10)Ok&=Brain->HowlHits>0;
    else Ok&=Brain->Dead()&&Bound&&Released&&Hits==1&&
        (Brain->CorpseRagdoll->HasSoftDeath()==(GetNetMode()!=NM_DedicatedServer));
    if(!Ok)++Failures;
    UE_LOG(LogTemp,Display,TEXT("HBW_TX case=%s ok=%d started=%d hpDelta=%.1f marks=%d hits=%d bound=%d clear=%d travel=%.1f clean=%d"),
        HBWire::Names[Stage],int32(Ok),int32(Started),Damage,Marks,Hits,int32(Bound),int32(Released),Travel,int32(Clean));
    BeginCase();
}
void AHandBrainWireMode::Tick(float Delta)
{
    Super::Tick(Delta);
    if(!HBWire::Enabled())return;
    const double Now=GetWorld()->GetTimeSeconds();
    if(ExitAt>=0.){if(GetWorld()->GetRealTimeSeconds()>=ExitAt)FPlatformMisc::RequestExit(false);return;}
    if(GetWorld()->GetRealTimeSeconds()>400.){FPlatformMisc::RequestExit(false);return;}
    if(!Peer)
    {
        for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
            if(auto* PC=Cast<AHandBrainWireController>(It->Get());PC&&PC->GetPawn())
            {if(PC->IsLocalController())Host=PC;else Peer=PC;}
        if(!Peer)return;
        At=Now;
    }
    if(!Peer->GetPawn()||!Peer->ReadyForBrain)return;
    if(Stage<0)
    {
        // Never seed an alternate player record while the real guest
        // handshake is in flight: its replacement would reset the HP sample.
        auto* PS=Peer->GetPlayerState<AColdSteelPlayerState>();
        auto* Model=PS?PS->GetShadowModel():nullptr;
        if(!PS||!PS->IsGuestInitialized()||!Model||Model->RuntimePawn()!=Peer->GetPawn()){At=Now;return;}
        if(Now-At>2.)
        {
            UE_LOG(LogTemp,Display,TEXT("HBW_PROFILE guest=ready"));
            BeginCase();
        }
        return;
    }
    if(!IsValid(Target)||!HBWire::Life(Target))return;
    if(!Started)
    {
        if(Now-At<(Stage==11?1.60:.65))return;
        Initial=HBWire::Life(Target)->Health;
        Started=Brain->Combat->TryAttack(Target);
        UE_LOG(LogTemp,Display,TEXT("HBW_START case=%s state=%d target=%s"),HBWire::Names[Stage],int32(Brain->State),*Target->GetActorLocation().ToString());
        At=Now;if(!Started)FinishCase();return;
    }
    const double Age=Now-At;
    Marks|=Brain->AttackCast.Marks;
    Hits=FMath::Max(Hits,Brain->AttackCast.Consumed.Num());
    const bool Locked=UHandBrainGripLease::Restrains(Target);
    Bound|=Locked;
    if(Bound&&!Locked)Released=true;
    if(!Changed)
    {
        if((Stage==2||Stage==3)&&Brain->AttackCast.Marks&&Brain->StateSeconds>HandBrainSeal::Reveal+.16f)
        {
            const FVector Point=Start+FVector(0,Stage==2?310.:134.,0);
            Target->SetActorLocation(Point,false,nullptr,ETeleportType::TeleportPhysics);
            Peer->ClientSetLocation(Point,FRotator(0,180,0));Changed=true;
        }
        if(Stage==4&&Age>1.25){Brain->InterruptAttack(.42f);Changed=true;}
        if(Stage==5&&Age>1.22){UCombatStatusFormula::GetOrAdd(Target)->CleanseDebuffs(999);Changed=true;}
        if(Stage==6&&Age>1.11){Brain->SetNetCullDistanceSquared(225000000.);Brain->ForceNetUpdate();Changed=true;}
        if(Stage==11&&Age>1.32)
        {
            UGameplayStatics::ApplyDamage(Brain,1000000.f,nullptr,nullptr,UDamageType::StaticClass());
            Changed=true;
        }
    }
    if(Age>(Stage==10?3.55:Stage==3?3.04:Stage==7||Stage==8?2.1:2.68))FinishCase();
}
