#include "LoadbearerAIAuditCommandlet.h"
#include "../FPSGAMECharacter.h"
#include "../Monsters/LoadbearerOpeners.h"
#include "../Monsters/LoadbearerResonator.h"
#include "../Monsters/LoadbearerStoneBody.h"
#include "../Monsters/MonsterTargeting.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Combat/CombatStatusFormula.h"
#include "../UI/StatusEffectsComponent.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../Survival/FPSSurvivalComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "UObject/UnrealType.h"
#include "../Monsters/MonsterAIController.h"
#include "../Monsters/MonsterCharacterMovementComponent.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Movement/EntityBodyContact.h"
#include "BehaviorTree/BehaviorTree.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/WorldSettings.h"

int32 ULoadbearerAIAuditCommandlet::Main(const FString& Params)
{
    using P=ELoadbearerPose;
    int32 Count=0,Failures=0;
    auto Expect=[&](bool bOK,const TCHAR* Label)
    {
        ++Count;
        if(!bOK)++Failures;
        UE_LOG(LogTemp,Display,TEXT("[LB44] %s %s"),bOK?TEXT("PASS"):TEXT("FAIL"),Label);
    };
    TStrongObjectPtr<UGameInstance> GI(NewObject<UGameInstance>(GEngine));
    GI->InitializeStandalone(TEXT("LoadbearerAI"));
    UWorld* World=GI->GetWorld();
    if(!World){GI->Shutdown();return 1;}
    FURL URL;
    World->SetGameMode(URL);
    World->InitializeActorsForPlay(URL);
    World->GetWorldSettings()->NotifyBeginPlay();
    World->BeginPlay();
    auto Box=[&](const FVector& Where,const FVector& Extent)
    {
        auto* A=World->SpawnActor<AActor>();
        auto* Collision=NewObject<UBoxComponent>(A);
        A->SetRootComponent(Collision);
        A->AddInstanceComponent(Collision);
        Collision->SetBoxExtent(Extent);
        Collision->SetCollisionProfileName(TEXT("BlockAll"));
        Collision->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
        Collision->SetWorldLocation(Where);
        Collision->RegisterComponent();
        return A;
    };
    AActor* Floor=Box(FVector(0,0,-50),FVector(2500,2500,50));
    FActorSpawnParameters Spawn;
    Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Lord=World->SpawnActor<ALoadbearerLord>(FVector(0,0,ALoadbearerLord::SpawnOffset),FRotator::ZeroRotator,Spawn);
    auto* Player=World->SpawnActor<AFPSGAMECharacter>(FVector(210.*ALoadbearerLord::BodyScale,0,98),FRotator::ZeroRotator,Spawn);
    auto* Contacts=World->GetSubsystem<UEntityContactSubsystem>();
    Expect(Lord && Player && Contacts,TEXT("Transient world, player and lord"));
    if(Lord && Player && Contacts)
    {
        // Test the real player capsule without requiring an interactive controller.
        Player->Tags.AddUnique(TEXT("PlayerAlly"));
        Player->GetCharacterMovement()->bRunPhysicsWithNoController=true;
        Lord->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
        if(!Lord->GetController())Lord->SpawnDefaultController();
        auto* AI=Cast<AMonsterAIController>(Lord->GetController());
        Expect(AI && AI->Behavior && AI->Behavior->GetName()==TEXT("BT_Monster") &&
            AI->GetBlackboardComponent(),TEXT("Common controller, BT and blackboard"));
        TArray<FSoftObjectPath> FullPaths,ServerPaths;
        ALoadbearerLord::GatherAssetPaths(FullPaths,true);
        ALoadbearerLord::GatherAssetPaths(ServerPaths,false);
        int32 Missing=0,VisualOnServer=0;
        for(const auto& Path:FullPaths)
        {
            if(!Path.TryLoad())
            {
                UE_LOG(LogTemp,Display,TEXT("[LB47] unresolved %s"),*Path.ToString());
                ++Missing;
            }
        }
        for(const auto& Path:ServerPaths)
        {
            const FString Key=Path.ToString();
            if(Key.Contains(TEXT("/AudioV43/")) || Key.Contains(TEXT("M_LB_PressureFilm")) ||
               Key.Contains(TEXT("SM_LB_DoubleAxe")) || Key.Contains(TEXT("SM_LB_ChainHaft")) ||
               Key.Contains(TEXT("SM_LB_ForgedLink")))++VisualOnServer;
        }
        Expect(!Missing && Lord->bDualReady && Lord->Clips.Num()==int32(P::StoneBreak)+1 &&
            !Lord->Clips.Contains(nullptr),TEXT("Every gameplay preload and primary clip resolves"));
        Expect(VisualOnServer==0 && FullPaths.Num()>ServerPaths.Num(),TEXT("Authority-only path omits audio and cosmetic equipment"));
        UE_LOG(LogTemp,Display,TEXT("[LB47] paths visual=%d authority=%d unresolved=%d"),FullPaths.Num(),ServerPaths.Num(),Missing);
        const auto* Move=Cast<UMonsterCharacterMovementComponent>(Lord->GetCharacterMovement());
        const auto& Agent=Lord->GetCharacterMovement()->GetNavAgentPropertiesRef();
        Expect(Move && Agent.AgentRadius==125.f && Agent.AgentHeight==300.f && Agent.AgentStepHeight==40.f &&
            !Move->bUseFlatBaseForFloorChecks,TEXT("Large profile and wide stair support"));
        Expect(Contacts->IsEntityRegistered(Lord) && Contacts->IsEntityRegistered(Player),TEXT("Both live envelopes registered"));
        Expect(Contacts->HasActiveCameraShield(Lord) && Lord->GetCapsuleComponent()->CanCharacterStepUpOn==ECB_No &&
            !Lord->GetCharacterMovement()->bEnablePhysicsInteraction,TEXT("Camera shield and step-up discipline"));
        Expect(Contacts->GetEnvelopeExtentAlongDir(Lord,FVector::ForwardVector)>105.f &&
            Lord->Combat->StopRange()>=Contacts->ComputeMinCombatStopRange(Lord,4.f),TEXT("Envelope-aware pursuit stop"));
        Expect(Contacts->ClampMeleeLungeDelta(Lord,Player,FVector::ForwardVector,160.f)<120.f,
            TEXT("Lunge ends before player envelope"));
        const auto PoolAt=[&](float X)
        {
            Player->SetActorLocation(FVector(X*ALoadbearerLord::BodyScale,0.,98.),false,nullptr,ETeleportType::TeleportPhysics);
            FLoadbearerOpeners Pool;
            Lord->BuildOpeners(Player,Pool);
            return Pool;
        };
        const auto CountChoices=[&](const FLoadbearerOpeners& Pool,P Action)
        {
            int32 N=0;
            for(int32 I=0;I<10000;++I)if(Pool.Pick((I+.5)/10000.)==Action)++N;
            return N;
        };
        const auto Close=PoolAt(210);
        const int32 Slashes=CountChoices(Close,P::Slash);
        Expect(Slashes==5000 && CountChoices(Close,P::Chop)==5000,TEXT("Static 262.5 cm: horizontal / vertical"));
        const uint16 Before=Lord->Motion.Serial;
        bool Ready=true;
        for(int32 I=0;I<32;++I)Ready&=Lord->CanMonsterAttack(Player);
        Expect(Ready && Before==Lord->Motion.Serial && Lord->LastOpening==P::Idle,TEXT("Readiness queries do not commit"));
        Lord->LastOpening=P::Slash;
        const int32 Repeated=CountChoices(PoolAt(210),P::Slash);
        Expect(Repeated>0 && Repeated<Slashes,TEXT("Reduced but legal repeat"));
        Lord->LastOpening=P::Idle;
        Player->GetCharacterMovement()->Velocity=FVector(0,210,0);
        const int32 Crossing=CountChoices(PoolAt(210),P::Slash);
        Expect(Crossing>Slashes && Crossing<10000,TEXT("Crossing favours a sweep"));
        UE_LOG(LogTemp,Display,TEXT("[LB44] 10000 uniform picks, sweep counts static=%d afterSweep=%d lateral=%d"),
            Slashes,Repeated,Crossing);
        Player->GetCharacterMovement()->Velocity=FVector::ZeroVector;
        Expect(CountChoices(PoolAt(179),P::Slash)==10000 && CountChoices(PoolAt(251),P::Slash)==10000 &&
            CountChoices(PoolAt(325),P::Reach)==10000 && PoolAt(470).Pick(.5)==P::Leap,TEXT("First-phase range boundaries"));
        Expect(PoolAt(700).Pick(.5)==P::Leap && PoolAt(1121).Choices.IsEmpty(),TEXT("Leap clearance and maximum"));
        Lord->Motion.bUnbound=true;
        const auto Stone=PoolAt(275);
        Expect(CountChoices(Stone,P::Sling)>0 && CountChoices(Stone,P::StoneSweep)>0,TEXT("Stone-only overlap"));
        Lord->Motion.LeftSince=0.;
        const auto Dual=PoolAt(260);
        Expect(Lord->bDualReady && CountChoices(Dual,P::Chop)>0 && CountChoices(Dual,P::Slash)>0 &&
            CountChoices(Dual,P::StoneSweep)>0,TEXT("Dual axe and chain sweep overlap"));
        const auto Far=PoolAt(390);
        Expect(CountChoices(Far,P::Reach)>0 && CountChoices(Far,P::StoneCast)>0,TEXT("Reach vs stone with stable footing"));
        AActor* Ledge=Box(FVector(100.,0.,13.),FVector(15,15,13));
        const auto Uneven=PoolAt(390);
        Expect(CountChoices(Uneven,P::Reach)==10000,TEXT("Blocked step retains standing cleave"));
        Ledge->Destroy();
        Lord->Motion.bUnbound=false;
        Lord->Motion.LeftSince=-1.;
        PoolAt(185);
        AActor* Wall=Box(FVector(133.75,0.,160.),FVector(6,60,160));
        Expect(!Lord->HasMonsterCloseSight(Player) && !Lord->TryStartMonsterAttack(Player),
            TEXT("Near pillar rejects both stop and attack"));
        Wall->Destroy();
        PoolAt(210);
        Lord->Readiness.Until=-1.;
        const bool Committed=Lord->Combat->TryAttack(Player);
        Expect(Committed && Lord->Motion.Serial==uint16(Before+1) && Lord->LastOpening==Lord->Motion.Pose &&
            (Lord->Motion.Pose==P::Slash || Lord->Motion.Pose==P::Chop) && !Lord->CanMonsterAttack(Player),
            TEXT("Combat component commits one opener and locks reentry"));
        // Use one authority and an unpossessed simulated role. This exercises
        // the actual rep-notifies with out-of-order references, not sockets.
        // Two separate contact ledgers, shared by both hands and the slab.
        Lord->StrikeContacts().Add(Player);
        bool bDistinct=true;
        for(P ReturnPose:{P::Backswing,P::Pullback,P::StoneReturn})
        {
            Lord->Motion.Pose=ReturnPose;
            bDistinct&=!Lord->StrikeContacts().Contains(Player);
            Lord->StrikeContacts().AddUnique(Player);
            Lord->StrikeContacts().AddUnique(Player);
            bDistinct&=Lord->StrikeContacts().Num()==1 && Lord->OpeningContacts.Num()==1;
            Lord->ReturnContacts.Reset();
        }
        Expect(bDistinct,TEXT("Return swing permits a fresh contact without repeating within that leg"));
        Lord->CancelMonsterAttack();
        Lord->Combat->ResetToughnessOnReturnHome();
        Lord->Motion.bUnbound=true;
        Lord->Motion.LeftSince=0.;
        Lord->ChooseMotion(true);
        const FDamageEvent Point;
        auto* Status=UCombatStatusFormula::GetOrAdd(Lord);
        auto* Display=UStatusEffectsComponent::GetOrCreate(Lord);
        const auto HasWard=[](AActor* Actor)
        {
            const auto* View=Actor->FindComponentByClass<UStatusEffectsComponent>();
            if(!View)return false;
            return View->Snapshot().ContainsByPredicate([](const FStatusEffectView& V)
            {
                return V.Type==TEXT("loadbearerStoneGuard") && V.Kind==TEXT("buff") && V.Remaining>0.f;
            });
        };
        const auto BeginWard=[&]()
        {
            Lord->SwingPose=P::Resonance;
            Lord->ChooseMotion();
            Lord->StartResonance();
        };
        const float Normal=Lord->TakeDamage(24.f,Point,nullptr,Player);
        Expect(Normal>0.f && !Lord->HasStoneGuard() && !HasWard(Lord),TEXT("No passive damage reduction"));
        BeginWard();
        Expect(Lord->HasStoneGuard() && HasWard(Lord) && Display && Lord->Resonator &&
            Lord->ActorHasTag(TEXT("ControlImmune")),TEXT("Ward and timed UI start with attack"));
        if(Lord->Resonator)
        {
            // Drive two consecutive ring crossings on a living target at
            // low test damage. Replaying a frame must not charge SAN again.
            if(auto* Survival=Player->FindComponentByClass<UFPSSurvivalComponent>())
            {
                const float OldDamage=Lord->SlashDamage;
                Lord->SlashDamage=12.f;
                const FVector Origin=Player->GetActorLocation()+FVector(130.,0.,0.);
                Lord->Pulse.Origin=Lord->Echo.Origin=Origin;
                const float Sanity=Survival->GetState().Sanity;
                Lord->SweepPulse(0,0.f,150.f);
                Lord->SweepPulse(0,0.f,150.f);
                const float AfterFirst=Survival->GetState().Sanity;
                Lord->SweepPulse(1,0.f,150.f);
                const float AfterSecond=Survival->GetState().Sanity;
                Expect(FMath::IsNearlyEqual(Sanity-AfterFirst,5.f) &&
                       FMath::IsNearlyEqual(AfterFirst-AfterSecond,5.f),TEXT("One SAN debit per distinct pulse"));
                UE_LOG(LogTemp,Display,TEXT("[LB47] pulse SAN %.2f %.2f %.2f"),Sanity,AfterFirst,AfterSecond);
                Lord->SlashDamage=OldDamage;
            }
            else Expect(false,TEXT("Player survival component"));
            const float Protected=Lord->TakeDamage(24.f,Point,nullptr,Player);
            UE_LOG(LogTemp,Display,TEXT("[LB47] Normal=%.4f Guarded=%.4f"),Normal,Protected);
            Expect(FMath::IsNearlyEqual(Protected,Normal*.5f,.0001f),TEXT("Exactly half post-defense damage"));
            Lord->Combat->ApplyHitWithToughnessScale(1.f,[&](){return Lord->TakeDamage(20.f,Point,nullptr,Player);},100000.f);
            Expect(Lord->Combat->IsToughnessBroken() && Lord->HasStoneGuard() &&
                CombatControl::IsImmune(Lord),TEXT("Guard survives broken poise, HP and poise still change"));
            Status->AddStun(2.f);
            Status->AddFreeze(2.f);
            Status->AddPetrify(2.f,1.2f);
            Status->AddBind(2.f);
            Lord->Combat->ReceiveParry(Player,1.5f,140.f);
            Lord->Combat->ReceiveDirectedKnockback(Player,FVector::ForwardVector,120.f);
            Lord->Combat->ReceiveDirectedPull(Player,Player->GetActorLocation(),150.f);
            const bool bDraw=Lord->Combat->ReceiveFalconDraw(Player,Player->GetActorLocation());
            Expect(!bDraw && !Status->IsFrozen() && !Status->IsStunned() && !Status->IsPetrified() &&
                Status->MovementMultiplier()>0.f && !Lord->IsMonsterControlled() && Lord->HasStoneGuard(),
                TEXT("Stun freeze bind petrify parry pull and knockback blocked"));
            Status->AddSlow(2.f,.15f);
            Expect(!Status->IsImmune() && Status->MovementMultiplier()<1.f,TEXT("Slow allowed: no full status immunity"));
            Status->ClearAllDebuffs();

            ALoadbearerLord* Replica=World->SpawnActor<ALoadbearerLord>(
                FVector(1600,0,ALoadbearerLord::SpawnOffset),FRotator::ZeroRotator,Spawn);
            auto MirrorDisplay=[&]()
            {
                auto* Tx=Lord->FindComponentByClass<UFPSStatusReplicationComponent>();
                auto* Rx=Replica->FindComponentByClass<UFPSStatusReplicationComponent>();
                const auto* Field=FindFProperty<FStructProperty>(UFPSStatusReplicationComponent::StaticClass(),TEXT("State"));
                if(!Tx || !Rx || !Field)return false;
                Tx->PublishWorldTargetEffects();
                Field->CopyCompleteValue_InContainer(Rx,Tx);
                Rx->ProcessEvent(Rx->FindFunctionChecked(TEXT("OnRep_State")),nullptr);
                return true;
            };
            Expect(Replica!=nullptr,TEXT("Simulated observer created"));
            if(Replica)
            {
                if(auto* Controller=Replica->GetController())Controller->UnPossess();
                Replica->SwapRoles();
                Replica->Motion=Lord->Motion;
                Replica->OnRep_Motion();
                Expect(!Replica->HasAuthority() && !Replica->Resonator && Replica->HasStoneGuard() &&
                    Replica->ActorHasTag(TEXT("ControlImmune")) && MirrorDisplay() && HasWard(Replica),
                    TEXT("Late observer sees protection before stone actor resolves"));
                const float PreviousHP=Replica->Health;
                Expect(Replica->TakeDamage(40.f,Point,nullptr,Player)==0.f && Replica->Health==PreviousHP &&
                    !Replica->TryStartMonsterAttack(Player),TEXT("Client role cannot change HP or start a move"));
                Replica->LoosePose.Position=FVector(1610.,100.,15.);
                Replica->LoosePose.Stamp=Replica->Clock();
                Replica->OnRep_LoosePose();
                Expect(Replica->Stone && Replica->Stone->GetComponentLocation().Equals(Replica->LoosePose.Position,1.) &&
                    Replica->Stone->GetComponentScale().Equals(FVector(ALoadbearerLord::BodyScale),.001) &&
                    !Replica->Stone->IsSimulatingPhysics(),TEXT("Late stone is scaled, interpolated and not dual-simulated"));
            }
            auto* OldStone=Lord->Resonator.Get();
            Expect(OldStone->TakeDamage(80.f,Point,nullptr,Player)==80.f,TEXT("Stone uses independent unhalved damage"));
            Lord->Pulse.Stamp=Lord->Clock();
            OldStone->TakeDamage(Lord->ComputeStoneMaxHealth(),Point,nullptr,Player);
            Expect(Lord->Motion.Pose==P::StoneBreak && !Lord->HasStoneGuard() &&
                !Lord->ActorHasTag(TEXT("ControlImmune")) && !HasWard(Lord) &&
                !Lord->Resonator && Lord->Pulse.Stamp<0. && !OldStone->GetActorEnableCollision(),
                TEXT("Shatter clears guard, collision and pulses, enters forced recoil"));
            Expect(OldStone->TakeDamage(80.f,Point,nullptr,Player)==0.f,TEXT("Retired stone rejects late damage"));
            if(Replica)
            {
                Replica->Motion=Lord->Motion;
                Replica->OnRep_Motion();
                Expect(!Replica->HasStoneGuard() && !Replica->ActorHasTag(TEXT("ControlImmune")) &&
                    MirrorDisplay() && !HasWard(Replica),TEXT("Proxy recoil releases guard and icon"));
                Replica->SwapRoles();
                Replica->Destroy();
            }
            Lord->BreakUntil=0.;
            Lord->Combat->ResetToughnessOnReturnHome();
            Lord->ChooseMotion(true);
            BeginWard();
            Lord->Motion.Started=Lord->Clock()-LoadbearerBeat::WindowEnd-.01;
            Lord->BeatsReleased=LoadbearerBeat::Count;
            Lord->AdvanceResonance(LoadbearerBeat::WindowEnd+.01);
            Expect(!Lord->HasStoneGuard() && !HasWard(Lord) && !Lord->Resonator &&
                Lord->Motion.Pose==P::Resonance && FMath::IsNearlyEqual(
                    Lord->TakeDamage(24.f,Point,nullptr,Player),Normal,.0001f),
                TEXT("Recovery after tenth beat has full incoming damage"));
            Lord->CancelMonsterAttack();
            BeginWard();
            Lord->CancelMonsterAttack();
            Expect(!HasWard(Lord) && !Lord->HasStoneGuard(),TEXT("Interrupted setup leaves no buff"));
            BeginWard();
        }
        Lord->Health=0.f;
        Lord->ChooseMotion();
        Expect(!HasWard(Lord) && !Lord->HasStoneGuard() && !Lord->Resonator,TEXT("Death cancels active ward"));
        Expect(!Contacts->HasActiveCameraShield(Lord) && !Contacts->IsEntityRegistered(Lord),
            TEXT("Death removes envelope and camera shield before combat tick stops"));
    }
    if(Lord)Lord->Destroy();
    if(Player)Player->Destroy();
    Floor->Destroy();
    World->EndPlay(EEndPlayReason::Quit);
    GI->Shutdown();
    GEngine->DestroyWorldContext(World);
    World->DestroyWorld(false);
    GI.Reset();
    CollectGarbage(RF_NoFlags,true);
    UE_LOG(LogTemp,Display,TEXT("[LB44] checks=%d failures=%d"),Count,Failures);
    return Failures==0 ? 0 : 1;
}
