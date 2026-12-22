#include "EntityContactAuditCommandlet.h"

#include "EntityBodyContact.h"
#include "FPSCharacterMovementComponent.h"
#include "PlayerKnockdownComponent.h"
#include "StableRidingHorse.h"
#include "../FPSGAMECharacter.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Monsters/AshenHornbearerLord.h"
#include "../Monsters/BlueCrystalOreSpider.h"
#include "../Monsters/BlueCrystalSeveredHand.h"
#include "../Monsters/BoundCongregate.h"
#include "../Monsters/ChestSerpentElite.h"
#include "../Monsters/FleshHandMonster.h"
#include "../Monsters/ForestWolfMonster.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MinerZombie.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/MonsterTargeting.h"
#include "../Monsters/NurseZombie.h"
#include "../Monsters/PoisonMaggotMonster.h"
#include "../Monsters/QuadrupedAnimationTemplate.h"
#include "../Monsters/SpiralPillarM14.h"
#include "../Monsters/WolfMonster.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Survival/FPSSurvivalComponent.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/WorldSettings.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/App.h"

int32 UEntityContactAuditCommandlet::Main(const FString& Params)
{
    int32 Checks = 0;
    int32 Failures = 0;
    auto Expect = [&](bool bCond, const TCHAR* Name, const FString& Detail = FString())
    {
        ++Checks;
        if (bCond)
        {
            UE_LOG(LogTemp, Display, TEXT("[EntityContactAudit][PASS] %s %s"), Name, *Detail);
        }
        else
        {
            ++Failures;
            UE_LOG(LogTemp, Error, TEXT("[EntityContactAudit][FAIL] %s %s"), Name, *Detail);
        }
    };

    TStrongObjectPtr<UGameInstance> GI(NewObject<UGameInstance>(GEngine));
    GI->InitializeStandalone(TEXT("EntityContactAudit"));
    UWorld* World = GI->GetWorld();
    if (!World)
    {
        UE_LOG(LogTemp, Error, TEXT("[EntityContactAudit] Failed to create standalone GameWorld"));
        GI->Shutdown();
        return 1;
    }

    FURL AuditURL;
    World->SetGameMode(AuditURL);
    World->InitializeActorsForPlay(AuditURL);
    World->GetWorldSettings()->NotifyBeginPlay();
    World->BeginPlay();

    UEntityContactSubsystem* ContactSub = World->GetSubsystem<UEntityContactSubsystem>();
    Expect(ContactSub != nullptr, TEXT("SubsystemCreated"));
    if (!ContactSub)
    {
        GI->Shutdown();
        return 1;
    }

    // Build flat walkable floor (top at Z=0) + solid test wall (X in [-160, -100], inner face X=-100).
    AActor* Arena = World->SpawnActor<AActor>(AActor::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator);
    UBoxComponent* FloorCol = NewObject<UBoxComponent>(Arena, TEXT("AuditFloor"));
    Arena->SetRootComponent(FloorCol);
    Arena->AddInstanceComponent(FloorCol);
    FloorCol->SetMobility(EComponentMobility::Static);
    FloorCol->SetBoxExtent(FVector(4000.f, 4000.f, 50.f));
    FloorCol->SetCollisionProfileName(TEXT("BlockAll"));
    FloorCol->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    FloorCol->SetWorldLocation(FVector(0.f, 0.f, -50.f));
    FloorCol->RegisterComponent();

    UBoxComponent* WallCol = NewObject<UBoxComponent>(Arena, TEXT("AuditWall"));
    Arena->AddInstanceComponent(WallCol);
    WallCol->SetupAttachment(FloorCol);
    WallCol->SetMobility(EComponentMobility::Static);
    WallCol->SetBoxExtent(FVector(30.f, 600.f, 200.f));
    WallCol->SetCollisionProfileName(TEXT("BlockAll"));
    WallCol->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    WallCol->SetWorldLocation(FVector(-130.f, 0.f, 150.f)); // Inner face at X = -100
    WallCol->RegisterComponent();

    auto SpawnChar = [&](UClass* Cls, const FVector& Loc, float YawDeg) -> ACharacter*
    {
        FActorSpawnParameters SP;
        SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        ACharacter* C = World->SpawnActor<ACharacter>(Cls, Loc, FRotator(0.f, YawDeg, 0.f), SP);
        if (C && C->GetCharacterMovement())
        {
            C->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
            C->GetCharacterMovement()->bForceNextFloorCheck = true;
        }
        return C;
    };

    auto TickWorld = [&](int32 Steps, float Dt = 1.f / 60.f)
    {
        for (int32 I = 0; I < Steps; ++I)
        {
            ++GFrameCounter;
            FApp::SetDeltaTime(Dt);
            World->Tick(LEVELTICK_All, Dt);
        }
    };

    // Spawn Player + all 4 Phase 1 pilot monsters well separated initially.
    AFPSGAMECharacter* Player = Cast<AFPSGAMECharacter>(SpawnChar(AFPSGAMECharacter::StaticClass(), FVector(0.f, 0.f, 98.f), 0.f));
    AForestWolfMonster* Wolf  = Cast<AForestWolfMonster>(SpawnChar(AForestWolfMonster::StaticClass(), FVector(600.f, 0.f, 62.f), 180.f));
    AMinerZombie* Miner       = Cast<AMinerZombie>(SpawnChar(AMinerZombie::StaticClass(), FVector(600.f, 500.f, 94.f), 180.f));
    UClass* NurseClass = LoadClass<ANurseZombie>(nullptr, TEXT("/Game/Monsters/NurseZombie/BP_NurseZombie.BP_NurseZombie_C"));
    if (!NurseClass) NurseClass = ANurseZombie::StaticClass();
    ANurseZombie* Nurse       = Cast<ANurseZombie>(SpawnChar(NurseClass, FVector(600.f, 1000.f, 94.f), 180.f));
    AAshenHornbearerLord* Stag = Cast<AAshenHornbearerLord>(SpawnChar(AAshenHornbearerLord::StaticClass(), FVector(600.f, -600.f, 104.f), 180.f));

    TickWorld(5);

    // ── Check 1: Layer 1 Capsule Discipline + Root Capsule Preservation ──
    auto CheckLayer1 = [&](ACharacter* C, const TCHAR* Label, float ExpectedRootR)
    {
        const bool bValid = IsValid(C) && C->GetCapsuleComponent() && C->GetCharacterMovement();
        const bool bNoStepUp = bValid && C->GetCapsuleComponent()->CanCharacterStepUpOn == ECB_No;
        const bool bNoWildPush = bValid && !C->GetCharacterMovement()->bEnablePhysicsInteraction;
        const float ActualR = bValid ? C->GetCapsuleComponent()->GetUnscaledCapsuleRadius() : -1.f;
        const bool bRootUnchanged = FMath::IsNearlyEqual(ActualR, ExpectedRootR, 1.5f);
        Expect(bNoStepUp && bNoWildPush && bRootUnchanged, Label,
            FString::Printf(TEXT("stepUp=%d physInt=%d rootR=%.1f(exp=%.1f)"),
                bNoStepUp ? 1 : 0, bNoWildPush ? 0 : 1, ActualR, ExpectedRootR));
    };
    CheckLayer1(Player, TEXT("Layer1_Player"), 42.f);
    CheckLayer1(Wolf,   TEXT("Layer1_ForestWolf"), 34.f);
    CheckLayer1(Miner,  TEXT("Layer1_MinerZombie"), 29.f);
    CheckLayer1(Nurse,  TEXT("Layer1_NurseZombie"), 34.f);
    CheckLayer1(Stag,   TEXT("Layer1_AshenHornbearer"), 62.f);
    Expect(ContactSub->GetRegisteredEntityCount() >= 5, TEXT("Layer1_AllPilotsRegistered"),
        FString::Printf(TEXT("count=%d"), ContactSub->GetRegisteredEntityCount()));

    // ── Check 2: Layer 2 Approach Barrier & Tangential Glide across all 4 pilots ──
    auto TestApproach = [&](ACharacter* Mob, const TCHAR* Label, float StartOffsetX)
    {
        if (!IsValid(Player) || !IsValid(Mob)) return;
        const FVector MobLoc = Mob->GetActorLocation();
        const FVector StartPlayer(MobLoc.X - StartOffsetX, MobLoc.Y, 98.f);
        Player->SetActorLocation(StartPlayer, false, nullptr, ETeleportType::TeleportPhysics);
        Player->SetActorRotation(FRotator(0.f, 0.f, 0.f));
        auto* PMove = Player->GetCharacterMovement();
        PMove->StopMovementImmediately();
        PMove->SetMovementMode(MOVE_Walking);
        PMove->bForceNextFloorCheck = true;

        float MaxObservedPen = -1000.f;
        for (int32 Step = 0; Step < 40; ++Step)
        {
            PMove->Velocity = FVector(420.f, 0.f, 0.f);
            ContactSub->ApplyPlayerApproachBarrier(Player, PMove, 1.f / 60.f);
            FHitResult Hit;
            PMove->SafeMoveUpdatedComponent(PMove->Velocity * (1.f / 60.f), Player->GetActorQuat(), true, Hit);
            ContactSub->ApplyPlayerPostMoveSeparation(Player, PMove, 1.f / 60.f);
            float Pen = -1000.f; FVector N = FVector::ZeroVector;
            if (ContactSub->ComputeDeepestNodeOverlap(Player, Mob, Pen, N))
            {
                MaxObservedPen = FMath::Max(MaxObservedPen, Pen);
            }
        }
        const float LateralGlide = FMath::Abs(Player->GetActorLocation().Y - MobLoc.Y);
        Expect(MaxObservedPen <= 8.f && LateralGlide > 1.f, Label,
            FString::Printf(TEXT("maxPen=%.2fcm lateralGlide=%.1fcm"), MaxObservedPen, LateralGlide));
    };
    TestApproach(Wolf,  TEXT("Layer2_Approach_ForestWolf"), 180.f);
    TestApproach(Miner, TEXT("Layer2_Approach_Miner"),      160.f);
    TestApproach(Nurse, TEXT("Layer2_Approach_Nurse"),      160.f);
    TestApproach(Stag,  TEXT("Layer2_Approach_AshenBoss"),  260.f);

    // ── Check 3: Layer 2 Overlap Self-Healing + Solid Wall Guard ──
    if (IsValid(Player) && IsValid(Wolf))
    {
        // Inner wall face is at X=-100 -> player capsule center must NEVER drop below X=-58 (-100 + 42)!
        Player->SetActorLocation(FVector(-52.f, 0.f, 98.f), false, nullptr, ETeleportType::TeleportPhysics);
        Wolf->SetActorLocation(FVector(+10.f, 0.f, 62.f), false, nullptr, ETeleportType::TeleportPhysics);
        Wolf->SetActorRotation(FRotator(0.f, 180.f, 0.f));
        Player->GetCharacterMovement()->StopMovementImmediately();
        Wolf->GetCharacterMovement()->StopMovementImmediately();
        Wolf->GetCharacterMovement()->SetMovementMode(MOVE_Walking);

        float InitialPen = 0.f; FVector N0 = FVector::ZeroVector;
        ContactSub->ComputeDeepestNodeOverlap(Player, Wolf, InitialPen, N0);

        for (int32 Step = 0; Step < 45; ++Step)
        {
            ContactSub->ApplyPlayerPostMoveSeparation(Player, Player->GetCharacterMovement(), 1.f / 60.f);
            ContactSub->TickMonsterContact(Wolf, 1.f / 60.f);
        }
        float FinalPen = 0.f; FVector N1 = FVector::ZeroVector;
        ContactSub->ComputeDeepestNodeOverlap(Player, Wolf, FinalPen, N1);
        const float PlayerX = float(Player->GetActorLocation().X);
        const float WolfX   = float(Wolf->GetActorLocation().X);
        Expect(InitialPen > 25.f && FinalPen <= 3.0f && PlayerX >= -59.5f && WolfX > 35.f,
            TEXT("Layer2_OverlapHeal_And_WallGuard"),
            FString::Printf(TEXT("initPen=%.1f finalPen=%.2f playerX=%.1f(wall=-58) wolfX=%.1f"),
                InitialPen, FinalPen, PlayerX, WolfX));
    }

    // ── Check 4: Layer 2 Teammate Gentle Slide-Past (does NOT hard-block velocity) ──
    AFPSGAMECharacter* Teammate = Cast<AFPSGAMECharacter>(SpawnChar(AFPSGAMECharacter::StaticClass(), FVector(200.f, -1200.f, 98.f), 180.f));
    if (IsValid(Player) && IsValid(Teammate))
    {
        Player->SetActorLocation(FVector(125.f, -1200.f, 98.f), false, nullptr, ETeleportType::TeleportPhysics);
        auto* PMove = Player->GetCharacterMovement();
        PMove->Velocity = FVector(300.f, 0.f, 0.f);
        ContactSub->ApplyPlayerApproachBarrier(Player, PMove, 1.f / 60.f);
        Expect(PMove->Velocity.X >= 295.f, TEXT("Layer2_TeammateNoDoorwayHardBlock"),
            FString::Printf(TEXT("velX=%.1f"), PMove->Velocity.X));
        Teammate->Destroy();
    }

    // ── Check 5: Layer 3 Camera Shield blocks ECC_Camera AND ignores ECC_Visibility (zero bullet interference!) ──
    auto TestCameraShield = [&](ACharacter* Mob, const TCHAR* Label, float ProbeDistX)
    {
        if (!IsValid(Mob)) return;
        const bool bRegisteredShield = ContactSub->HasActiveCameraShield(Mob);
        const FVector MobLoc = Mob->GetActorLocation();
        const FVector RayStart(MobLoc.X - ProbeDistX, MobLoc.Y, MobLoc.Z + 12.f);
        const FVector RayEnd(MobLoc.X + 20.f, MobLoc.Y, MobLoc.Z + 12.f);
        FCollisionQueryParams Q(SCENE_QUERY_STAT(AuditCamShield), false);
        FHitResult CamHit;
        const bool bCamBlocked = World->SweepSingleByChannel(CamHit, RayStart, RayEnd, FQuat::Identity,
            ECC_Camera, FCollisionShape::MakeSphere(9.f), Q) && CamHit.GetActor() == Mob;
        FHitResult VisHit;
        World->LineTraceSingleByChannel(VisHit, RayStart, RayEnd, ECC_Visibility, Q);
        const bool bVisHitAuxShield = VisHit.bBlockingHit && VisHit.GetComponent()
            && VisHit.GetComponent()->GetName().Contains(TEXT("CamShield"));
        Expect(bRegisteredShield && bCamBlocked && !bVisHitAuxShield, Label,
            FString::Printf(TEXT("shield=%d camHit=%d(%s) visHitShield=%d"),
                bRegisteredShield ? 1 : 0, bCamBlocked ? 1 : 0,
                CamHit.GetComponent() ? *CamHit.GetComponent()->GetName() : TEXT("NONE"),
                bVisHitAuxShield ? 1 : 0));
    };
    TestCameraShield(Wolf,  TEXT("Layer3_CamShield_ForestWolf"), 135.f);
    TestCameraShield(Miner, TEXT("Layer3_CamShield_Miner"),      120.f);
    TestCameraShield(Nurse, TEXT("Layer3_CamShield_Nurse"),      120.f);
    TestCameraShield(Stag,  TEXT("Layer3_CamShield_AshenBoss"),  210.f);

    // ── Check 6: Layer 4 Reference-Counted FPawnPassthroughLease (zero leak, hard walls intact) ──
    if (IsValid(Wolf) && IsValid(Player))
    {
        Wolf->SetActorLocation(FVector(1200.f, 0.f, 62.f), false, nullptr, ETeleportType::TeleportPhysics);
        Player->SetActorLocation(FVector(0.f, 0.f, 98.f), false, nullptr, ETeleportType::TeleportPhysics);
        ContactSub->AcquirePassthroughLease(Wolf, TEXT("LeaseA"), 2.0f, true);
        ContactSub->AcquirePassthroughLease(Wolf, TEXT("LeaseB"), 2.0f, true);
        const bool bIgnoredBoth = Wolf->GetCapsuleComponent()->GetCollisionResponseToChannel(ECC_Pawn) == ECR_Ignore
            && Wolf->GetCapsuleComponent()->GetCollisionResponseToChannel(ECC_WorldStatic) == ECR_Block
            && ContactSub->AreMutuallyPassthrough(Player, Wolf);
        ContactSub->ReleasePassthroughLease(Wolf, TEXT("LeaseA"));
        const bool bStillIgnoredWithB = Wolf->GetCapsuleComponent()->GetCollisionResponseToChannel(ECC_Pawn) == ECR_Ignore;
        ContactSub->ReleasePassthroughLease(Wolf, TEXT("LeaseB"));
        const bool bRestoredClean = Wolf->GetCapsuleComponent()->GetCollisionResponseToChannel(ECC_Pawn) == ECR_Block
            && !ContactSub->AreMutuallyPassthrough(Player, Wolf);
        Expect(bIgnoredBoth && bStillIgnoredWithB && bRestoredClean, TEXT("Layer4_PassthroughLease_RefCount"),
            FString::Printf(TEXT("both=%d keepB=%d restored=%d"), bIgnoredBoth ? 1 : 0, bStillIgnoredWithB ? 1 : 0, bRestoredClean ? 1 : 0));
    }

    // ── Check 7: Death Cleanup — Corpses NEVER block movement or 1P camera (same-frame synchronous + raycast check)! ──
    if (IsValid(Miner) && IsValid(Wolf) && IsValid(Player))
    {
        UGameplayStatics::ApplyDamage(Miner, 99999.f, nullptr, Player, nullptr);
        UGameplayStatics::ApplyDamage(Wolf,  99999.f, nullptr, Player, nullptr);
        // Verify synchronous same-frame cleanup (0 ticks wait!) + post-tick stability:
        const bool bSameFrameClear = !ContactSub->HasActiveCameraShield(Miner) && !ContactSub->HasActiveCameraShield(Wolf);
        TickWorld(3);
        const bool bMinerCleared = !ContactSub->HasActiveCameraShield(Miner);
        const bool bWolfCleared  = !ContactSub->HasActiveCameraShield(Wolf);
        float DummyPen = 0.f; FVector DummyN = FVector::ZeroVector;
        const bool bNoOverlapMiner = !ContactSub->ComputeDeepestNodeOverlap(Player, Miner, DummyPen, DummyN);
        const bool bNoOverlapWolf  = !ContactSub->ComputeDeepestNodeOverlap(Player, Wolf, DummyPen, DummyN);
        // Physical ECC_Camera sweep across dead Miner must NOT hit any leftover BodyCamShield!
        FHitResult DeadCamHit;
        FCollisionQueryParams DeadQ(SCENE_QUERY_STAT(AuditDeadCam), false);
        const FVector MLoc = Miner->GetActorLocation();
        const bool bDeadCamHitShield = World->SweepSingleByChannel(DeadCamHit,
            MLoc + FVector(-120.f, 0.f, 12.f), MLoc + FVector(20.f, 0.f, 12.f), FQuat::Identity,
            ECC_Camera, FCollisionShape::MakeSphere(9.f), DeadQ)
            && DeadCamHit.GetComponent() && DeadCamHit.GetComponent()->GetName().Contains(TEXT("CamShield"));
        Expect(bSameFrameClear && bMinerCleared && bWolfCleared && bNoOverlapMiner && bNoOverlapWolf && !bDeadCamHitShield,
            TEXT("Layer1_DeathCleanup_ZeroGhostBlock"),
            FString::Printf(TEXT("sameFrame=%d minerClear=%d wolfClear=%d deadCamShield=%d"),
                bSameFrameClear ? 1 : 0, bMinerCleared ? 1 : 0, bWolfCleared ? 1 : 0, bDeadCamHitShield ? 1 : 0));
    }

    // ── Check 8: StopRange Floor Audit on Pilots ──
    if (IsValid(Nurse) && IsValid(Miner) && IsValid(Stag))
    {
        const float NurseStop = Nurse->FindComponentByClass<UMonsterCombatComponent>()->StopRange();
        const float MinerStop = Miner->FindComponentByClass<UMonsterCombatComponent>()->StopRange();
        const float StagStop  = Stag->FindComponentByClass<UMonsterCombatComponent>()->StopRange();
        Expect(NurseStop >= 115.f && MinerStop >= 108.f && StagStop >= 180.f, TEXT("Layer4_PilotStopRangeFloors"),
            FString::Printf(TEXT("nurse=%.1f miner=%.1f stag=%.1f"), NurseStop, MinerStop, StagStop));
    }

    // ── Check 9: Phase 2 Full Roster Rollout (Scope==2) across Diverse Monster Families ──
    Expect(UEntityContactSubsystem::GetContactGovernanceScope() == 2, TEXT("Phase2_ScopeDefaultIsAllMonsters"),
        FString::Printf(TEXT("scope=%d"), UEntityContactSubsystem::GetContactGovernanceScope()));

    // Spawn legacy AWolfMonster deferred with its authored DA_Wolf_AnimationSet so BeginPlay is 100% clean (0 errors).
    AWolfMonster* LegacyWolf = nullptr;
    {
        const FTransform WolfT(FRotator(0.f, 180.f, 0.f), FVector(1800.f, 0.f, 62.f));
        LegacyWolf = World->SpawnActorDeferred<AWolfMonster>(AWolfMonster::StaticClass(), WolfT, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
        if (LegacyWolf)
        {
            LegacyWolf->AnimationSet = LoadObject<UQuadrupedAnimationSet>(nullptr, TEXT("/Game/Monsters/Wolf/DA_Wolf_AnimationSet.DA_Wolf_AnimationSet"));
            UGameplayStatics::FinishSpawningActor(LegacyWolf, WolfT);
            if (LegacyWolf->GetCharacterMovement())
            {
                LegacyWolf->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
                LegacyWolf->GetCharacterMovement()->bForceNextFloorCheck = true;
            }
        }
    }
    ABlueCrystalOreSpider* OreSpider  = Cast<ABlueCrystalOreSpider>(SpawnChar(ABlueCrystalOreSpider::StaticClass(), FVector(1800.f, 600.f, 94.f), 180.f));
    AChestSerpentElite* ChestSerpent  = Cast<AChestSerpentElite>(SpawnChar(AChestSerpentElite::StaticClass(), FVector(1800.f, 1200.f, 94.f), 180.f));
    ASpiralPillarM14* SpiralM14       = Cast<ASpiralPillarM14>(SpawnChar(ASpiralPillarM14::StaticClass(), FVector(1800.f, -600.f, 120.f), 180.f));
    UClass* BoundClass = LoadClass<ABoundCongregate>(nullptr, TEXT("/Game/Monsters/BoundCongregate/BP_BoundCongregate.BP_BoundCongregate_C"));
    if (!BoundClass) BoundClass = ABoundCongregate::StaticClass();
    ABoundCongregate* BoundLord       = Cast<ABoundCongregate>(SpawnChar(BoundClass, FVector(1800.f, -1400.f, 230.f), 180.f));
    AFleshHandMonster* FleshHand      = Cast<AFleshHandMonster>(SpawnChar(AFleshHandMonster::StaticClass(), FVector(2400.f, 0.f, 94.f), 180.f));
    TickWorld(4);

    auto CheckPhase2Mob = [&](ACharacter* Mob, const TCHAR* Label, bool bExpectShield)
    {
        if (!IsValid(Mob)) { Expect(false, Label, TEXT("spawn_failed")); return; }
        const bool bReg = ContactSub->IsEntityRegistered(Mob);
        const bool bShieldOk = !bExpectShield || ContactSub->HasActiveCameraShield(Mob);
        const auto* CombatComp = Mob->FindComponentByClass<UMonsterCombatComponent>();
        const float Stop = CombatComp ? CombatComp->StopRange() : 0.f;
        const float MinStop = ContactSub->ComputeMinCombatStopRange(Mob, 4.f);
        const bool bStopOk = (Stop + 0.5f >= MinStop);
        const bool bLayer1 = Mob->GetCapsuleComponent() && Mob->GetCapsuleComponent()->CanCharacterStepUpOn == ECB_No;
        Expect(bReg && bShieldOk && bStopOk && bLayer1, Label,
            FString::Printf(TEXT("reg=%d shield=%d stop=%.1f(min=%.1f) stepNo=%d"),
                bReg ? 1 : 0, bShieldOk ? 1 : 0, Stop, MinStop, bLayer1 ? 1 : 0));
    };
    CheckPhase2Mob(LegacyWolf,   TEXT("Phase2_LegacyWolf"),      true);
    CheckPhase2Mob(OreSpider,    TEXT("Phase2_OreSpider"),       true);
    CheckPhase2Mob(ChestSerpent, TEXT("Phase2_ChestSerpent"),    true);
    CheckPhase2Mob(SpiralM14,    TEXT("Phase2_SpiralPillarM14"), true);
    CheckPhase2Mob(BoundLord,    TEXT("Phase2_BoundCongregate"), true);
    CheckPhase2Mob(FleshHand,    TEXT("Phase2_FleshHand"),       true);

    // Verify Phase 2 Universal Dead-Entity Auto-Prune on SpiralPillarM14 (which disables Combat->TickComponent on death!):
    if (IsValid(SpiralM14) && IsValid(Player))
    {
        UGameplayStatics::ApplyDamage(SpiralM14, 999999.f, nullptr, Player, nullptr);
        // Trigger player barrier scan so lazy PruneDeadOrInvalidEntities() destroys shields even if Combat tick disabled!
        Player->SetActorLocation(FVector(1500.f, -600.f, 98.f), false, nullptr, ETeleportType::TeleportPhysics);
        Player->GetCharacterMovement()->Velocity = FVector(120.f, 0.f, 0.f);
        ContactSub->ApplyPlayerApproachBarrier(Player, Player->GetCharacterMovement(), 1.f / 60.f);
        const bool bPruned = !ContactSub->IsEntityRegistered(SpiralM14) && !ContactSub->HasActiveCameraShield(SpiralM14);
        Expect(bPruned, TEXT("Phase2_UniversalDeadAutoPrune_M14"),
            FString::Printf(TEXT("reg=%d shield=%d"),
                ContactSub->IsEntityRegistered(SpiralM14) ? 1 : 0, ContactSub->HasActiveCameraShield(SpiralM14) ? 1 : 0));
    }

    // ── Check 10: AshenHornbearer SpinHindKick Live Combat Reach Verification (Zero Whiffs Behind/Outside Body Envelope!) ──
    // Tag Player as PlayerAlly (without a remote-looking headless PlayerController whose uninitialized guest guard returns 0 dmg).
    if (IsValid(Player) && IsValid(Stag))
    {
        Player->Tags.AddUnique(TEXT("PlayerAlly"));
        MonsterTargeting::RegisterPlayerAlly(Player);
        UFPSCombatHealthComponent* PHealth = Player->FindComponentByClass<UFPSCombatHealthComponent>();
        if (PHealth) { PHealth->MaxHealth = 500.f; PHealth->Health = 500.f; }
        const float StagHH = Stag->GetCapsuleComponent() ? Stag->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 104.f;
        const float PlayerHH = Player->GetCapsuleComponent() ? Player->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 88.f;
        Stag->SetActorLocation(FVector(0.f, -2000.f, StagHH + 2.f), false, nullptr, ETeleportType::TeleportPhysics);
        Stag->SetActorRotation(FRotator(0.f, 0.f, 0.f)); // Facing +X -> Rear is -X!
        Stag->GetCharacterMovement()->StopMovementImmediately();
        Stag->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
        Stag->GetCharacterMovement()->bForceNextFloorCheck = true;

        // Case A: Player stands 235 cm directly behind Stag (outside old close-bypass & blocked by 3-bead hindbody @ 170 cm)
        Player->SetActorLocation(FVector(-235.f, -2000.f, PlayerHH + 2.f), false, nullptr, ETeleportType::TeleportPhysics);
        Player->GetCharacterMovement()->bRunPhysicsWithNoController = true;
        Player->GetCharacterMovement()->StopMovementImmediately();
        Player->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
        Player->GetCharacterMovement()->bForceNextFloorCheck = true;
        TickWorld(12); // Settle both capsules onto floor in MOVE_Walking

        const float HpBefore = PHealth ? PHealth->Health : 500.f;
        const uint32 FallbackBeforeKick = PHealth ? PHealth->GetUnifiedFallbackKnockbackCount() : 0u;
        const FVector PlayerStartPos = Player->GetActorLocation();
        const bool bStartedKick = Stag->TryStartMonsterAttack(Player);
        const bool bIsSpinKick = (Stag->State == EAshenHornbearerState::SpinHindKick);
        TickWorld(75); // Cross SpinHindKickHitTime = 0.87s (1.25s total)
        const float HpAfter = PHealth ? PHealth->Health : 500.f;
        const float KickDmg = HpBefore - HpAfter;
        const float PlayerMoved = float(FVector::Dist2D(PlayerStartPos, Player->GetActorLocation()));
        const float StagYawAfter = float(Stag->GetActorRotation().Yaw);
        const float EffectiveKickReach = ContactSub->ComputeEnvelopeAwareHitReach(Stag, Player, Stag->SpinHindKickHitRadius, 215.f);
        const bool bPlayerKnockedDown = UPlayerKnockdownComponent::IsKnockedDown(Player);
        const uint32 FallbackAfterKick = PHealth ? PHealth->GetUnifiedFallbackKnockbackCount() : 0u;
        Expect(bStartedKick && bIsSpinKick && KickDmg > 1.f && PlayerMoved > 50.f && EffectiveKickReach >= 385.f,
            TEXT("Ashen_SpinHindKick_LiveHit_Rear235cm"),
            FString::Printf(TEXT("started=%d isKick=%d stagYaw=%.1f dmg=%.1f knockbackDist=%.1fcm effReach=%.1fcm"),
                bStartedKick ? 1 : 0, bIsSpinKick ? 1 : 0, StagYawAfter, KickDmg, PlayerMoved, EffectiveKickReach));
        Expect(bPlayerKnockedDown && FallbackAfterKick == FallbackBeforeKick,
            TEXT("Ashen_SpinHindKick_Knockdown_And_SkipFallback"),
            FString::Printf(TEXT("knockedDown=%d fallbackDelta=%u"),
                bPlayerKnockedDown ? 1 : 0, FallbackAfterKick - FallbackBeforeKick));

        // Case B: Outer kick reach check at 340 cm (old 330 cm center-to-center whiffed; new 400 cm envelope-aware hits!)
        const float OuterDist = 340.f;
        const float FarDist   = 465.f;
        Player->SetActorLocation(FVector(-OuterDist, -2000.f, PlayerHH + 2.f), false, nullptr, ETeleportType::TeleportPhysics);
        const float ReachAt340 = ContactSub->ComputeEnvelopeAwareHitReach(Stag, Player, Stag->SpinHindKickHitRadius, 215.f);
        Expect(OuterDist <= ReachAt340 && FarDist > ReachAt340,
            TEXT("Ashen_SpinHindKick_ReachEnvelopeBand"),
            FString::Printf(TEXT("reach=%.1fcm (340<=reach<465)"), ReachAt340));

        MonsterTargeting::UnregisterPlayerAlly(Player);
        Player->Tags.Remove(TEXT("PlayerAlly"));
    }

    // ── Check 11: Phase 3 LeapStrike Unified Lease + Safe Non-Overlapping Teleport Helper ──
    if (IsValid(Player) && IsValid(LegacyWolf))
    {
        Player->SetActorLocation(FVector(500.f, 2000.f, 98.f), false, nullptr, ETeleportType::TeleportPhysics);
        LegacyWolf->SetActorLocation(FVector(1000.f, 2000.f, 62.f), false, nullptr, ETeleportType::TeleportPhysics);
        if (auto* FPSMove = Cast<UFPSCharacterMovementComponent>(Player->GetCharacterMovement()))
        {
            FPSMove->BeginLeapMonsterPassthrough();
            const bool bLeapActive = ContactSub->AreMutuallyPassthrough(Player, LegacyWolf);
            FPSMove->EndLeapMonsterPassthroughImmediate();
            const bool bLeapRestored = !ContactSub->AreMutuallyPassthrough(Player, LegacyWolf)
                && Player->GetCapsuleComponent()->GetCollisionResponseToChannel(ECC_Pawn) == ECR_Block;
            Expect(bLeapActive && bLeapRestored, TEXT("Phase3_LeapPassthrough_UnifiedLease"),
                FString::Printf(TEXT("active=%d restored=%d"), bLeapActive ? 1 : 0, bLeapRestored ? 1 : 0));
        }

        const FVector SafeSpot = ContactSub->FindSafeNonOverlappingSpot(LegacyWolf, Player->GetActorLocation());
        const float DistFromPlayer = float(FVector::Dist2D(SafeSpot, Player->GetActorLocation()));
        Expect(DistFromPlayer >= 115.f, TEXT("Phase3_FindSafeNonOverlappingSpot"),
            FString::Printf(TEXT("distFromPlayer=%.1fcm"), DistFromPlayer));
    }

    // ── Check 12: P0 O(1) Index Map SwapRemove Integrity + Crouch Z Clearance ──
    if (IsValid(Player) && IsValid(LegacyWolf) && IsValid(Nurse))
    {
        // Unregister middle entity (OreSpider) & verify remaining entities stay 100% O(1) indexed!
        ContactSub->UnregisterEntity(OreSpider);
        const bool bSwapIntact = !ContactSub->IsEntityRegistered(OreSpider)
            && ContactSub->IsEntityRegistered(Player)
            && ContactSub->IsEntityRegistered(LegacyWolf)
            && ContactSub->IsEntityRegistered(ChestSerpent);
        Expect(bSwapIntact, TEXT("P0_IndexMap_SwapRemoveIntegrity"));

        // Dynamic crouch clearance: hovering SeveredHand positioned above crouching head height!
        ABlueCrystalSeveredHand* HoverHand = Cast<ABlueCrystalSeveredHand>(
            SpawnChar(ABlueCrystalSeveredHand::StaticClass(), FVector(0.f, 3000.f, 200.f), 180.f));
        if (IsValid(HoverHand))
        {
            HoverHand->GetCharacterMovement()->SetMovementMode(MOVE_Flying);
            HoverHand->SetActorLocation(FVector(0.f, 3000.f, 200.f), false, nullptr, ETeleportType::TeleportPhysics);
            Player->SetActorLocation(FVector(0.f, 3000.f, 98.f), false, nullptr, ETeleportType::TeleportPhysics);
            Player->GetCapsuleComponent()->SetCapsuleHalfHeight(88.f);
            float StandPen = -100.f; FVector StandN = FVector::ZeroVector;
            const bool bStandOverlap = ContactSub->ComputeDeepestNodeOverlap(Player, HoverHand, StandPen, StandN) && StandPen > 0.f;
            // Crouch lowers player capsule center + half-height (top drops from Z=186 to Z=122 < hand bottom Z=160)
            Player->GetCapsuleComponent()->SetCapsuleHalfHeight(55.f);
            Player->SetActorLocation(FVector(0.f, 3000.f, 67.f), false, nullptr, ETeleportType::TeleportPhysics);
            float CrouchPen = -100.f; FVector CrouchN = FVector::ZeroVector;
            const bool bCrouchOverlap = ContactSub->ComputeDeepestNodeOverlap(Player, HoverHand, CrouchPen, CrouchN) && CrouchPen > 0.f;
            Player->GetCapsuleComponent()->SetCapsuleHalfHeight(88.f);
            Player->SetActorLocation(FVector(0.f, 3000.f, 98.f), false, nullptr, ETeleportType::TeleportPhysics);
            Expect(bStandOverlap && !bCrouchOverlap, TEXT("P0_DynamicCrouchClearance"),
                FString::Printf(TEXT("standOverlap=%d(pen=%.1f) crouchOverlap=%d"),
                    bStandOverlap ? 1 : 0, StandPen, bCrouchOverlap ? 1 : 0));
            HoverHand->Destroy();
        }
    }

    // ── Check 13: P1 AStableRidingHorse Registration & Cleanup + Bone HeadCamShields ──
    {
        AStableRidingHorse* Horse = Cast<AStableRidingHorse>(
            SpawnChar(AStableRidingHorse::StaticClass(), FVector(800.f, 3000.f, 96.f), 0.f));
        if (IsValid(Horse))
        {
            TickWorld(2);
            const bool bHorseReg = ContactSub->IsEntityRegistered(Horse);
            Horse->Destroy();
            TickWorld(2);
            const bool bHorseUnreg = !ContactSub->IsEntityRegistered(Horse);
            Expect(bHorseReg && bHorseUnreg, TEXT("P1_StableRidingHorse_ContactRegistration"),
                FString::Printf(TEXT("reg=%d unreg=%d"), bHorseReg ? 1 : 0, bHorseUnreg ? 1 : 0));
        }

        // Verify protruding-maw bone HeadCamShields were created cleanly on ChestSerpent & OreSpider (client/editor world)
        ABlueCrystalOreSpider* SpiderShieldTest = Cast<ABlueCrystalOreSpider>(
            SpawnChar(ABlueCrystalOreSpider::StaticClass(), FVector(1200.f, 3000.f, 94.f), 180.f));
        auto HasHeadCamShieldComp = [](const AActor* Mob) -> bool
        {
            if (!IsValid(Mob)) return false;
            TArray<UCapsuleComponent*> Caps;
            Mob->GetComponents<UCapsuleComponent>(Caps);
            for (const UCapsuleComponent* C : Caps)
            {
                if (C && C->GetName().Contains(TEXT("HeadCamShield"))
                    && C->GetCollisionResponseToChannel(ECC_Camera) == ECR_Block
                    && C->GetCollisionResponseToChannel(ECC_Visibility) == ECR_Ignore)
                {
                    return true;
                }
            }
            return false;
        };
        const bool bSerpentHeadShield = HasHeadCamShieldComp(ChestSerpent);
        const bool bSpiderHeadShield  = HasHeadCamShieldComp(SpiderShieldTest);
        Expect(bSerpentHeadShield && bSpiderHeadShield, TEXT("P1_BoneHeadCamShield_SerpentAndSpider"),
            FString::Printf(TEXT("serpent=%d spider=%d"), bSerpentHeadShield ? 1 : 0, bSpiderHeadShield ? 1 : 0));
        if (IsValid(SpiderShieldTest)) SpiderShieldTest->Destroy();
    }

    // ── Check 14: Unified Fallback Knockback (Player Side: Generic Hit Applies, Existing Knockback/Knockdown/DoT Skips!) ──
    {
        AFPSGAMECharacter* FreshPlayer = Cast<AFPSGAMECharacter>(SpawnChar(AFPSGAMECharacter::StaticClass(), FVector(0.f, 3400.f, 98.f), 0.f));
        ANurseZombie* FreshNurse       = Cast<ANurseZombie>(SpawnChar(NurseClass, FVector(180.f, 3400.f, 94.f), 180.f));
        if (IsValid(FreshPlayer) && IsValid(FreshNurse))
        {
            FreshPlayer->GetCharacterMovement()->bRunPhysicsWithNoController = true;
            UFPSCombatHealthComponent* FPHealth = FreshPlayer->FindComponentByClass<UFPSCombatHealthComponent>();
            if (FPHealth) { FPHealth->MaxHealth = 500.f; FPHealth->Health = 500.f; }
            TickWorld(5);

            // P0 ClampPlayerLungeDistance on upright standing FreshPlayer against FreshNurse (before any knockdown!), then passthrough lease!
            const float ClampedDist = ContactSub->ClampPlayerLungeDistance(FreshPlayer, FVector(1.f, 0.f, 0.f), 140.f, 6.f);
            ContactSub->AcquirePassthroughLease(FreshPlayer, TEXT("AuditLungeLease"), 1.0f, true);
            const float LeaseDist = ContactSub->ClampPlayerLungeDistance(FreshPlayer, FVector(1.f, 0.f, 0.f), 140.f, 6.f);
            ContactSub->ReleasePassthroughLease(FreshPlayer, TEXT("AuditLungeLease"));
            Expect(ClampedDist < 95.f && LeaseDist >= 139.f, TEXT("P0_ClampPlayerLungeDistance_And_Lease"),
                FString::Printf(TEXT("clamped=%.1fcm lease=%.1fcm"), ClampedDist, LeaseDist));

            // 14A: Generic monster melee hit WITHOUT its own knockback -> unified fallback MUST fire and push player back!
            const FVector StartP = FreshPlayer->GetActorLocation();
            const uint32 CountBefore = FPHealth ? FPHealth->GetUnifiedFallbackKnockbackCount() : 0u;
            UGameplayStatics::ApplyDamage(FreshPlayer, 25.f, FreshNurse->GetController(), FreshNurse, UEnemyMeleeDamage::StaticClass());
            TickWorld(16); // Flush next-tick timer + finish 0.16s cubic ease-out push!
            const float MovedGeneric = float(FVector::Dist2D(StartP, FreshPlayer->GetActorLocation()));
            const uint32 CountAfterGeneric = FPHealth ? FPHealth->GetUnifiedFallbackKnockbackCount() : 0u;
            Expect(CountAfterGeneric == CountBefore + 1 && MovedGeneric >= 35.f,
                TEXT("UnifiedKB_Player_GenericMeleeApplies"),
                FString::Printf(TEXT("count=%u->%u moved=%.1fcm"), CountBefore, CountAfterGeneric, MovedGeneric));

            // 14B: Attack WITH existing LaunchCharacter right after ApplyDamage -> unified fallback MUST SKIP!
            TickWorld(15); // Clear anti-spam cooldown
            UGameplayStatics::ApplyDamage(FreshPlayer, 25.f, FreshNurse->GetController(), FreshNurse, UEnemyMeleeDamage::StaticClass());
            FreshPlayer->LaunchCharacter(FVector(-450.f, 0.f, 180.f), true, true);
            TickWorld(15);
            const uint32 CountAfterLaunch = FPHealth ? FPHealth->GetUnifiedFallbackKnockbackCount() : 0u;
            Expect(CountAfterLaunch == CountAfterGeneric,
                TEXT("UnifiedKB_Player_SkipsWhenLaunchPresent"),
                FString::Printf(TEXT("count=%u->%u"), CountAfterGeneric, CountAfterLaunch));

            // 14C: DoT / Survival / Poison damage -> unified fallback MUST SKIP!
            TickWorld(25); // Let player land & settle
            UGameplayStatics::ApplyDamage(FreshPlayer, 15.f, FreshNurse->GetController(), FreshNurse, UMaggotPoisonDamage::StaticClass());
            UGameplayStatics::ApplyDamage(FreshPlayer, 15.f, FreshNurse->GetController(), FreshNurse, UStatusMagicDamage::StaticClass());
            if (FPHealth) FPHealth->ApplySurvivalDamage(10.f);
            TickWorld(12);
            const uint32 CountAfterDoT = FPHealth ? FPHealth->GetUnifiedFallbackKnockbackCount() : 0u;
            Expect(CountAfterDoT == CountAfterLaunch,
                TEXT("UnifiedKB_Player_SkipsDoTAndSurvival"),
                FString::Printf(TEXT("count=%u->%u"), CountAfterLaunch, CountAfterDoT));

            // 14D: Attack on already knocked-down player -> unified fallback MUST SKIP!
            if (UPlayerKnockdownComponent* KD = UPlayerKnockdownComponent::GetOrCreate(FreshPlayer))
            {
                KD->Apply();
                TickWorld(2);
                UGameplayStatics::ApplyDamage(FreshPlayer, 20.f, FreshNurse->GetController(), FreshNurse, UEnemyMeleeDamage::StaticClass());
                TickWorld(10);
                const uint32 CountAfterKD = FPHealth ? FPHealth->GetUnifiedFallbackKnockbackCount() : 0u;
                Expect(CountAfterKD == CountAfterDoT,
                    TEXT("UnifiedKB_Player_SkipsWhenKnockedDown"),
                    FString::Printf(TEXT("count=%u->%u"), CountAfterDoT, CountAfterKD));
            }

            // ── Check 15: Unified Fallback Knockback (Monster Side: Generic Hit Applies, Explicit Knockback Skips!) ──
            FreshPlayer->SetActorLocation(FVector(0.f, 3700.f, 98.f), false, nullptr, ETeleportType::TeleportPhysics);
            FreshNurse->SetActorLocation(FVector(160.f, 3700.f, 94.f), false, nullptr, ETeleportType::TeleportPhysics);
            FreshNurse->GetCharacterMovement()->StopMovementImmediately();
            FreshNurse->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
            TickWorld(4);
            UMonsterCombatComponent* NCombat = FreshNurse->FindComponentByClass<UMonsterCombatComponent>();
            if (NCombat)
            {
                // 15A: Generic attack WITHOUT explicit ReceiveMeleeKnockback -> unified monster fallback applies!
                const FVector NurseStart = FreshNurse->GetActorLocation();
                const uint32 MobCount0 = NCombat->GetUnifiedFallbackKnockbackCount();
                UGameplayStatics::ApplyDamage(FreshNurse, 10.f, nullptr, FreshPlayer, nullptr);
                TickWorld(16);
                const float NurseMoved = float(FVector::Dist2D(NurseStart, FreshNurse->GetActorLocation()));
                const uint32 MobCount1 = NCombat->GetUnifiedFallbackKnockbackCount();
                Expect(MobCount1 == MobCount0 + 1 && NurseMoved >= 20.f,
                    TEXT("UnifiedKB_Monster_GenericAttackApplies"),
                    FString::Printf(TEXT("count=%u->%u moved=%.1fcm"), MobCount0, MobCount1, NurseMoved));

                // 15B: Attack WITH explicit ReceiveMeleeKnockback right after ApplyDamage -> unified fallback MUST SKIP!
                TickWorld(15); // Clear cooldown & previous push
                UGameplayStatics::ApplyDamage(FreshNurse, 10.f, nullptr, FreshPlayer, nullptr);
                NCombat->ReceiveMeleeKnockback(FreshPlayer, 90.f);
                TickWorld(16);
                const uint32 MobCount2 = NCombat->GetUnifiedFallbackKnockbackCount();
                Expect(MobCount2 == MobCount1,
                    TEXT("UnifiedKB_Monster_SkipsExplicitKnockback"),
                    FString::Printf(TEXT("count=%u->%u"), MobCount1, MobCount2));
            }

            FreshPlayer->Destroy();
            FreshNurse->Destroy();
        }
    }

    if (IsValid(LegacyWolf)) LegacyWolf->Destroy();
    if (IsValid(OreSpider)) OreSpider->Destroy();
    if (IsValid(ChestSerpent)) ChestSerpent->Destroy();
    if (IsValid(SpiralM14)) SpiralM14->Destroy();
    if (IsValid(BoundLord)) BoundLord->Destroy();
    if (IsValid(FleshHand)) FleshHand->Destroy();
    if (IsValid(Player)) Player->Destroy();
    if (IsValid(Wolf)) Wolf->Destroy();
    if (IsValid(Miner)) Miner->Destroy();
    if (IsValid(Nurse)) Nurse->Destroy();
    if (IsValid(Stag)) Stag->Destroy();
    if (IsValid(Arena)) Arena->Destroy();
    if (World->HasBegunPlay()) World->EndPlay(EEndPlayReason::Quit);
    GI->Shutdown();
    GEngine->DestroyWorldContext(World);
    World->DestroyWorld(false);
    GI.Reset();
    CollectGarbage(RF_NoFlags, true);

    UE_LOG(LogTemp, Display, TEXT("[EntityContactAudit][SUMMARY] checks=%d failures=%d"), Checks, Failures);
    return Failures == 0 ? 0 : 1;
}
