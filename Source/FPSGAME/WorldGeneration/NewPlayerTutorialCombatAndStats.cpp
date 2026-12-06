#include "NewPlayerTutorialSubsystem.h"
#include "TemperateHillsChapel.h"
#include "TemperateHillsWorld.h"
#include "../NPC/ChapelNun.h"
#include "../FPSGAMECharacter.h"
#include "../FPSGAMEPlayerController.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MinerZombie.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../NPC/ChapelDialogueComponent.h"
#include "../NPC/VillageBlacksmithResident.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "NavigationSystem.h"
#include "TimerManager.h"

namespace
{
    UColdSteelStatusModel* ResolveModelForPlayerCombat(const UWorld* World, const APlayerController* PC)
    {
        if (PC && IsValid(PC->GetPawn()))
        {
            if (UColdSteelStatusModel* Auth = ColdSteelAuthority::ForPawn(PC->GetPawn()))
            {
                return Auth;
            }
        }
        if (World && World->GetNetMode() != NM_DedicatedServer)
        {
            if (UGameInstance* GI = World->GetGameInstance())
            {
                return GI->GetSubsystem<UColdSteelStatusModel>();
            }
        }
        return nullptr;
    }

    bool ModelHasGiftSwordCombat(const UColdSteelStatusModel* Model)
    {
        if (!Model) return false;
        for (const FColdSteelItem& Item : Model->Items())
        {
            if (Item.Definition == NewPlayerTutorial::GiftWeaponId) return true;
        }
        return false;
    }
}

bool UNewPlayerTutorialSubsystem::IsStatusTutorialActive(const UWorld* World)
{
    if (!World) return false;
    const auto* Sub = World->GetSubsystem<UNewPlayerTutorialSubsystem>();
    if (!Sub || !Sub->Hills.IsValid()) return false;
    return Sub->Hills->GetNewPlayerTutorialState().IsStatusTutorial();
}

int32 UNewPlayerTutorialSubsystem::GetRemainingAttributePoints(const APlayerController* PC) const
{
    const UColdSteelStatusModel* Model = ResolveModelForPlayerCombat(GetWorld(), PC);
    return Model ? FMath::Max(0, Model->AttributePoints) : 0;
}

void UNewPlayerTutorialSubsystem::NotifyAttributePointAllocated(UWorld* World, APlayerController* PC, int32 RemainingPoints)
{
    if (!World) return;
    if (auto* Sub = World->GetSubsystem<UNewPlayerTutorialSubsystem>())
    {
        Sub->DispatchPotionAction(PC, NewPlayerTutorial::EPotionActionKind::AllocatedAttributePoint, RemainingPoints);
    }
}

void UNewPlayerTutorialSubsystem::DestroyBlacksmithBeacon()
{
    if (AActor* Beacon = BlacksmithBeacon.Get())
    {
        if (IsValid(Beacon)) Beacon->Destroy();
    }
    BlacksmithBeacon.Reset();
}

void UNewPlayerTutorialSubsystem::EnsureBlacksmithBeacon(bool bWantBeacon)
{
    UWorld* World = GetWorld();
    if (!bWantBeacon || !World || World->GetNetMode() == NM_DedicatedServer)
    {
        DestroyBlacksmithBeacon();
        return;
    }
    if (!Hills.IsValid() || !Hills->GetVillageSite().bPlaced) return;

    const ENewPlayerTutorialStage CurStage = Hills->GetNewPlayerTutorialState().GetStage();
    FVector TargetLoc = FVector::ZeroVector;
    if (CurStage == ENewPlayerTutorialStage::VisitChapel)
    {
        const FTemperateChapelSite& ChapelSite = Hills->GetChapelSite();
        if (ChapelSite.bPlaced)
        {
            TargetLoc = SnapToVillageGround(ChapelSite.Entry(), 0.f);
        }
        else if (const AChapelNun* Nun = TemperateHillsChapel::FindNun(Hills.Get()))
        {
            TargetLoc = Nun->GetActorLocation();
        }
        else
        {
            DestroyBlacksmithBeacon();
            return;
        }
        TargetLoc.Z += 12.0;
    }
    else if (AVillageBlacksmithResident* Smith = TutorialBlacksmith.Get(); IsValid(Smith))
    {
        TargetLoc = Smith->GetActorLocation();
        TargetLoc.Z -= AVillageBlacksmithResident::CapsuleHalfHeight;
        // Rise visibly straight from above the downed Blacksmith's head.
        TargetLoc.Z += 36.0;
    }
    else
    {
        const FVector2D SmithXY = Hills->GetVillageSite().World(
            NewPlayerTutorial::BlacksmithNpcLocal.X, NewPlayerTutorial::BlacksmithNpcLocal.Y);
        TargetLoc = SnapToVillageGround(SmithXY, 0.f);
        TargetLoc.Z += 36.0;
    }

    if (AActor* Existing = BlacksmithBeacon.Get(); IsValid(Existing))
    {
        if (FVector::DistSquared(Existing->GetActorLocation(), TargetLoc) > 16.0)
        {
            Existing->SetActorLocation(TargetLoc);
        }
        return;
    }

    UStaticMesh* PillarMesh = Cast<UStaticMesh>(
        StaticLoadObject(UStaticMesh::StaticClass(), nullptr, NewPlayerTutorial::BlacksmithBeaconMeshPath));
    if (!PillarMesh) return;

    FActorSpawnParameters Spawn;
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    Spawn.ObjectFlags |= RF_Transient;
    AActor* Beacon = World->SpawnActor<AActor>(AActor::StaticClass(), TargetLoc, FRotator::ZeroRotator, Spawn);
    if (!Beacon) return;

    Beacon->Tags.Add(NewPlayerTutorial::TagBlacksmithBeacon);
    USceneComponent* Root = NewObject<USceneComponent>(Beacon, TEXT("BeaconRoot"), RF_Transient);
    Root->SetMobility(EComponentMobility::Movable);
    Beacon->SetRootComponent(Root);
    Beacon->AddInstanceComponent(Root);
    Root->SetWorldLocation(TargetLoc);
    Root->RegisterComponent();

    UStaticMeshComponent* Pillar = NewObject<UStaticMeshComponent>(Beacon, TEXT("BlacksmithGoldBeam"), RF_Transient);
    Pillar->SetupAttachment(Root);
    Pillar->SetMobility(EComponentMobility::Movable);
    Pillar->SetStaticMesh(PillarMesh);
    Pillar->SetRelativeScale3D(FVector(1.30f, 1.30f, 2.40f));
    Pillar->SetCollisionProfileName(TEXT("NoCollision"));
    Pillar->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Pillar->SetCastShadow(false);
    Pillar->bAffectDistanceFieldLighting = false;
    Pillar->bReceivesDecals = false;
    Pillar->ComponentTags.AddUnique(TEXT("Warehouse.SkipOutline"));
    Beacon->AddInstanceComponent(Pillar);
    Pillar->RegisterComponent();

    // Warm golden beacon fill compliant with ue5-lighting-workflow (no shadows, k=7.0 tight falloff).
    UPointLightComponent* Glow = NewObject<UPointLightComponent>(Beacon, TEXT("BlacksmithGoldGlow"), RF_Transient);
    Glow->SetupAttachment(Root);
    Glow->SetMobility(EComponentMobility::Movable);
    Glow->SetRelativeLocation(FVector(0.f, 0.f, 95.f));
    Glow->SetIntensity(6.5f);
    Glow->SetIntensityUnits(ELightUnits::Candelas);
    Glow->SetAttenuationRadius(430.f);
    Glow->SetUseInverseSquaredFalloff(false);
    Glow->SetLightFalloffExponent(7.0f);
    Glow->SetLightColor(FLinearColor(0.98f, 0.74f, 0.24f, 1.f));
    Glow->SetSourceRadius(42.f);
    Glow->SetSoftSourceRadius(85.f);
    Glow->SpecularScale = 0.14f;
    Glow->SetCastShadows(false);
    Glow->MaxDrawDistance = 4200.f;
    Glow->MaxDistanceFadeRange = 800.f;
    Beacon->AddInstanceComponent(Glow);
    Glow->RegisterComponent();

    BlacksmithBeacon = Beacon;
    UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL blacksmith golden beacon active at %s"), *TargetLoc.ToString());
}

bool UNewPlayerTutorialSubsystem::ShouldUseAlternateWave2Spawn() const
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->GetVillageSite().bPlaced) return false;

    const FTemperateVillageSite& Site = Hills->GetVillageSite();
    auto MinPlayerDistSq = [&](const FVector2D (&Locals)[NewPlayerTutorial::Wave2ZombieCount]) -> double
    {
        double BestSq = DBL_MAX;
        for (int32 i = 0; i < NewPlayerTutorial::Wave2ZombieCount; ++i)
        {
            const FVector2D WXY = Site.World(Locals[i].X, Locals[i].Y);
            for (auto It = World->GetPlayerControllerIterator(); It; ++It)
            {
                const APlayerController* PC = It->Get();
                const APawn* Pawn = PC ? PC->GetPawn() : nullptr;
                if (!IsValid(Pawn)) continue;
                const FVector P = Pawn->GetActorLocation();
                BestSq = FMath::Min(BestSq, FVector2D::DistSquared(FVector2D(P.X, P.Y), WXY));
            }
        }
        return BestSq;
    };

    const double DefaultMinSq = MinPlayerDistSq(NewPlayerTutorial::Wave2ZombieSpawnsLocal);
    if (DefaultMinSq >= FMath::Square(NewPlayerTutorial::Wave2MinSafeSpawnDistCm))
    {
        return false;
    }
    const double AltMinSq = MinPlayerDistSq(NewPlayerTutorial::Wave2AltSpawnsLocal);
    return AltMinSq > DefaultMinSq;
}

void UNewPlayerTutorialSubsystem::RestoreTutorialPlayerVitals(APlayerController* PreferredPC)
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->HasAuthority()) return;

    auto RestoreForController = [&](APlayerController* PC)
    {
        if (!IsValid(PC)) return;
        if (APawn* Pawn = PC->GetPawn(); IsValid(Pawn))
        {
            if (auto* HealthComp = Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
                HealthComp && !HealthComp->IsDead() && HealthComp->MaxHealth > 0.f)
            {
                HealthComp->Health = HealthComp->MaxHealth;
                Pawn->ForceNetUpdate();
            }
        }
        if (UColdSteelStatusModel* Model = ResolveModelForPlayerCombat(World, PC))
        {
            Model->RestoreCombatStamina(Model->MaxStamina());
            if (Model->RuntimePawn() && Model->RuntimePawn() == PC->GetPawn())
            {
                Model->SyncRuntime();
            }
        }
    };

    if (IsValid(PreferredPC))
    {
        RestoreForController(PreferredPC);
        return;
    }
    for (auto It = World->GetPlayerControllerIterator(); It; ++It)
    {
        RestoreForController(It->Get());
    }
}

void UNewPlayerTutorialSubsystem::SpawnWave2TutorialZombie(int32 Wave2Index, bool bUseAlternate)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return;
    if (!Wave2Zombies.IsValidIndex(Wave2Index) || Wave2Zombies[Wave2Index].IsValid()) return;
    UWorld* World = GetWorld();
    if (!World) return;

    const FTemperateVillageSite& Site = Hills->GetVillageSite();
    const FVector2D& LocalPt = bUseAlternate
        ? NewPlayerTutorial::Wave2AltSpawnsLocal[Wave2Index]
        : NewPlayerTutorial::Wave2ZombieSpawnsLocal[Wave2Index];
    const FVector2D ZombieXY = Site.World(LocalPt.X, LocalPt.Y);
    FVector2D FaceXY = Site.World(NewPlayerTutorial::BlacksmithNpcLocal.X, NewPlayerTutorial::BlacksmithNpcLocal.Y);
    if (const APlayerController* FirstPC = UGameplayStatics::GetPlayerController(World, 0))
    {
        if (const APawn* PlayerPawn = FirstPC->GetPawn(); IsValid(PlayerPawn))
        {
            const FVector PLoc = PlayerPawn->GetActorLocation();
            FaceXY = FVector2D(PLoc.X, PLoc.Y);
        }
    }
    const FVector SpawnLoc = SnapToVillageGround(ZombieXY, 91.5f);
    const FRotator SpawnRot = FVector(FaceXY - ZombieXY, 0.0).Rotation();
    const FTransform SpawnTransform(SpawnRot, SpawnLoc);

    AMinerZombie* Zombie = World->SpawnActorDeferred<AMinerZombie>(
        AMinerZombie::StaticClass(), SpawnTransform, Hills.Get(), nullptr,
        ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn);
    if (!Zombie) return;

    Zombie->Tags.AddUnique(NewPlayerTutorial::TagMinerZombie);
    Zombie->Level = NewPlayerTutorial::TutorialZombieLevel;
    Zombie->MaxHealth = NewPlayerTutorial::Wave2ZombieHealth;
    Zombie->Health = NewPlayerTutorial::Wave2ZombieHealth;
    Zombie->AttackDamage = NewPlayerTutorial::Wave2ZombieDamage;
    Zombie->ExperienceReward = 0;
    // Prevent safety-helmet first-headshot 0-damage block so Heavy Strike / Dash Attack reliably 1-shots.
    Zombie->bHelmetBlocksFirstHeadshot = false;
    Zombie->AggroRadius = static_cast<float>(NewPlayerTutorial::ZombieCombatAggroCm);
    Zombie->LeashRadius = static_cast<float>(NewPlayerTutorial::ArenaRadiusCm - 200.0);

    UGameplayStatics::FinishSpawningActor(Zombie, SpawnTransform);
    if (!IsValid(Zombie) || Zombie->IsActorBeingDestroyed()) return;

    UNavigationSystemV1::RegisterNavigationInvoker(*Zombie, 3200.f, 4200.f);
    Zombie->ForceNetUpdate();
    Wave2Zombies[Wave2Index] = Zombie;
    UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL spawned Wave2 MinerZombie[%d] (0 XP, %s) loc=%s"),
        Wave2Index, bUseAlternate ? TEXT("East road alt") : TEXT("West Gate road"), *SpawnLoc.ToString());
}

void UNewPlayerTutorialSubsystem::DespawnWave2Zombies()
{
    for (int32 i = 0; i < Wave2Zombies.Num(); ++i)
    {
        if (AMinerZombie* Zombie = Wave2Zombies[i].Get())
        {
            UNavigationSystemV1::UnregisterNavigationInvoker(*Zombie);
            if (IsValid(Zombie)) Zombie->Destroy();
        }
        Wave2Zombies[i].Reset();
    }
    bWave2Spawned = false;
    Wave2InitialSpawnAt = 0.0;
    Wave2RespawnAt = 0.0;
    Wave2RespawnCount = 0;
}

void UNewPlayerTutorialSubsystem::GrantTutorialSkillMasteryLevelUp(APlayerController* PC)
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->HasAuthority()) return;

    bool bGrantedAny = false;
    auto GrantForController = [&](APlayerController* Controller)
    {
        UColdSteelStatusModel* Model = ResolveModelForPlayerCombat(World, Controller);
        if (!Model) return;
        if (Model->Level < 2)
        {
            const bool bOk = Model->GrantLevel(1);
            UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL skill_mastery_levelup ok=%d -> Lv.%d points=%d"),
                bOk ? 1 : 0, Model->Level, Model->AttributePoints);
        }
        bGrantedAny = true;
    };

    if (IsValid(PC))
    {
        GrantForController(PC);
    }
    if (!bGrantedAny)
    {
        for (auto It = World->GetPlayerControllerIterator(); It; ++It)
        {
            GrantForController(It->Get());
        }
    }
}

void UNewPlayerTutorialSubsystem::OpenForcedBlacksmithDialogue(APlayerController* TargetPC, float DelaySeconds)
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->HasAuthority()) return;

    if (!Hills->IsVillageBlacksmithRepaired() && !TutorialBlacksmith.IsValid())
    {
        SpawnTutorialBlacksmith(false);
    }

    APlayerController* EffectivePC = IsValid(TargetPC) ? TargetPC : UGameplayStatics::GetPlayerController(World, 0);
    TWeakObjectPtr<AFPSGAMEPlayerController> WeakPC = Cast<AFPSGAMEPlayerController>(EffectivePC);
    TWeakObjectPtr<AVillageBlacksmithResident> WeakSmith = TutorialBlacksmith;
    World->GetTimerManager().ClearTimer(AutoDialogueTimer);
    World->GetTimerManager().SetTimer(AutoDialogueTimer,
        FTimerDelegate::CreateWeakLambda(this, [WeakPC, WeakSmith]()
        {
            AFPSGAMEPlayerController* PC = WeakPC.Get();
            AVillageBlacksmithResident* Smith = WeakSmith.Get();
            if (!IsValid(PC) || !IsValid(Smith)) return;
            if (UChapelDialogueComponent* Dialogue = PC->GetChapelDialogue())
            {
                Dialogue->OpenTutorialBlacksmithAfterRescue(Smith);
            }
        }), FMath::Max(0.05f, DelaySeconds), false);
}

void UNewPlayerTutorialSubsystem::CompleteSkillCombatAndTriggerLevelUpDialogue(APlayerController* PreferredPC, uint32 NextFlags)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return;
    Wave2RespawnAt = 0.0;

    APlayerController* TargetPC = IsValid(PreferredPC)
        ? PreferredPC
        : (GetWorld() ? UGameplayStatics::GetPlayerController(GetWorld(), 0) : nullptr);

    if ((NextFlags & FNewPlayerTutorialState::FlagSkillRewardLevelGranted) == 0u)
    {
        GrantTutorialSkillMasteryLevelUp(TargetPC);
        NextFlags |= FNewPlayerTutorialState::FlagSkillRewardLevelGranted;
    }
    RestoreTutorialPlayerVitals(TargetPC);

    AdvanceStageAuthority(ENewPlayerTutorialStage::TalkBlacksmithLevelUp, NewPlayerTutorial::AllEncounterZombiesMask, NextFlags);
    OpenForcedBlacksmithDialogue(TargetPC, 0.45f);
    UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL stage -> TalkBlacksmithLevelUp (+1 level granted, forced Blacksmith dialogue queued)"));
}

void UNewPlayerTutorialSubsystem::TickSkillCombatAuthority()
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->HasAuthority()) return;

    const FNewPlayerTutorialState State = Hills->GetNewPlayerTutorialState();
    uint8 NextMask = State.DefeatedMask | NewPlayerTutorial::AllZombiesMask;

    if (Wave2Zombies.Num() != NewPlayerTutorial::Wave2ZombieCount)
    {
        Wave2Zombies.SetNum(NewPlayerTutorial::Wave2ZombieCount);
    }
    const double Now = World->GetTimeSeconds();
    if (!bWave2Spawned)
    {
        if (Wave2InitialSpawnAt <= 0.0)
        {
            Wave2InitialSpawnAt = Now + 0.6;
            return;
        }
        if (Now < Wave2InitialSpawnAt) return;
        Wave2InitialSpawnAt = 0.0;
        const bool bUseAlt = ShouldUseAlternateWave2Spawn();
        for (int32 i = 0; i < NewPlayerTutorial::Wave2ZombieCount; ++i)
        {
            if ((NextMask & (1u << (NewPlayerTutorial::ZombieCount + i))) == 0u)
            {
                SpawnWave2TutorialZombie(i, bUseAlt);
            }
        }
        bWave2Spawned = true;
    }

    const FVector ArenaCenter = ComputeArenaCenterWorld();
    const double MaxZombieR = NewPlayerTutorial::ArenaRadiusCm - 150.0;
    for (int32 i = 0; i < NewPlayerTutorial::Wave2ZombieCount; ++i)
    {
        const uint8 Bit = static_cast<uint8>(1u << (NewPlayerTutorial::ZombieCount + i));
        if ((NextMask & Bit) != 0u) continue;
        AMinerZombie* Zombie = Wave2Zombies.IsValidIndex(i) ? Wave2Zombies[i].Get() : nullptr;
        if (!IsValid(Zombie) || Zombie->IsActorBeingDestroyed()
            || Zombie->State == ENurseState::Dead || Zombie->Health <= 0.f)
        {
            NextMask |= Bit;
            continue;
        }
        const FVector ZLoc = Zombie->GetActorLocation();
        const FVector2D Delta2D(ZLoc.X - ArenaCenter.X, ZLoc.Y - ArenaCenter.Y);
        if (Delta2D.SizeSquared() > MaxZombieR * MaxZombieR)
        {
            const FVector2D ClampedXY = FVector2D(ArenaCenter.X, ArenaCenter.Y) + Delta2D.GetSafeNormal() * (MaxZombieR - 60.0);
            Zombie->SetActorLocation(SnapToVillageGround(ClampedXY, 91.5f), false, nullptr, ETeleportType::TeleportPhysics);
        }
    }

    if (Now >= NextSkillCheckAt)
    {
        NextSkillCheckAt = Now + 0.6;
        for (auto It = World->GetPlayerControllerIterator(); It; ++It)
        {
            UColdSteelStatusModel* Model = ResolveModelForPlayerCombat(World, It->Get());
            if (!Model) continue;
            if (!Model->IsSkillLearned(NewPlayerTutorial::SkillHeavyStrike))
            {
                Model->GrantSkillFromQuest(NewPlayerTutorial::SkillHeavyStrike);
            }
            if (!Model->IsSkillLearned(NewPlayerTutorial::SkillDashAttack))
            {
                Model->GrantSkillFromQuest(NewPlayerTutorial::SkillDashAttack);
            }
            if (!ModelHasGiftSwordCombat(Model))
            {
                Model->AddItem(NewPlayerTutorial::GiftWeaponId, 1);
            }
        }
    }

    const bool bWave2Cleared = (NextMask & NewPlayerTutorial::Wave2ZombiesMask) == NewPlayerTutorial::Wave2ZombiesMask;
    const bool bHeavyDone = State.HasFlag(FNewPlayerTutorialState::FlagHeavyStrikeUsed);
    const bool bDashDone = State.HasFlag(FNewPlayerTutorialState::FlagDashAttackUsed);
    const bool bSkillsDone = bHeavyDone && bDashDone;
    if (bWave2Cleared && bSkillsDone)
    {
        CompleteSkillCombatAndTriggerLevelUpDialogue(nullptr, State.Flags);
    }
    else if (bWave2Cleared && !bSkillsDone)
    {
        if (Wave2RespawnAt <= 0.0)
        {
            Wave2RespawnAt = Now + 1.5;
            if (NextMask != State.DefeatedMask)
            {
                AdvanceStageAuthority(ENewPlayerTutorialStage::SkillCombatTutorial, NextMask);
            }
        }
        else if (Now >= Wave2RespawnAt)
        {
            Wave2RespawnAt = 0.0;
            ++Wave2RespawnCount;
            for (int32 i = 0; i < Wave2Zombies.Num(); ++i)
            {
                if (AMinerZombie* Zombie = Wave2Zombies[i].Get())
                {
                    UNavigationSystemV1::UnregisterNavigationInvoker(*Zombie);
                }
                Wave2Zombies[i].Reset();
            }
            const uint8 ResetMask = NewPlayerTutorial::AllZombiesMask;
            const bool bUseAlt = ShouldUseAlternateWave2Spawn();
            for (int32 i = 0; i < NewPlayerTutorial::Wave2ZombieCount; ++i)
            {
                SpawnWave2TutorialZombie(i, bUseAlt);
            }
            bWave2Spawned = true;
            AdvanceStageAuthority(ENewPlayerTutorialStage::SkillCombatTutorial, ResetMask);

            const TCHAR* DirLabel = bUseAlt ? TEXT("主街另一侧") : TEXT("城门方向");
            const FString MissingDesc = (!bHeavyDone && !bDashDone)
                ? FString::Printf(TEXT("尚缺「重击」与「冲刺攻击」，%s再次刷新 2 只矿工供演练。"), DirLabel)
                : (!bHeavyDone
                    ? FString::Printf(TEXT("尚未成功施展「重击」（长按左键蓄满松手），%s已再刷 2 只矿工。"), DirLabel)
                    : FString::Printf(TEXT("尚未成功施展「冲刺攻击」（W+Shift 冲刺蓄满保持 Shift 点左键），%s已再刷 2 只矿工。"), DirLabel));
            for (auto It = World->GetPlayerControllerIterator(); It; ++It)
            {
                if (UColdSteelStatusModel* Model = ResolveModelForPlayerCombat(World, It->Get()))
                {
                    Model->PostBannerNotice(TEXT("招式尚未完成 · 增援再次袭来"),
                        MissingDesc, FString(), 3.6f, EColdSteelNoticeTone::Warning);
                }
            }
            UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL wave2 respawn #%d (heavy=%d dash=%d)"),
                Wave2RespawnCount, bHeavyDone ? 1 : 0, bDashDone ? 1 : 0);
        }
    }
    else if (NextMask != State.DefeatedMask)
    {
        Wave2RespawnAt = 0.0;
        AdvanceStageAuthority(ENewPlayerTutorialStage::SkillCombatTutorial, NextMask);
    }
}

void UNewPlayerTutorialSubsystem::TickAttributeTutorialAuthority()
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->HasAuthority()) return;
    const double Now = World->GetTimeSeconds();
    if (Now < NextSkillCheckAt) return;
    NextSkillCheckAt = Now + 0.35;

    const FNewPlayerTutorialState State = Hills->GetNewPlayerTutorialState();
    for (auto It = World->GetPlayerControllerIterator(); It; ++It)
    {
        UColdSteelStatusModel* Model = ResolveModelForPlayerCombat(World, It->Get());
        if (!Model) continue;
        if (Model->Level < 2 && !State.HasFlag(FNewPlayerTutorialState::FlagSkillRewardLevelGranted))
        {
            GrantTutorialSkillMasteryLevelUp(It->Get());
            const uint32 NextFlags = State.Flags | FNewPlayerTutorialState::FlagSkillRewardLevelGranted;
            AdvanceStageAuthority(ENewPlayerTutorialStage::AttributePointsTutorial, NewPlayerTutorial::AllEncounterZombiesMask, NextFlags);
            return;
        }
        if (Model->AttributePoints <= 0)
        {
            const uint32 NextFlags = State.Flags | FNewPlayerTutorialState::FlagAttributePointsAllocated;
            AdvanceStageAuthority(ENewPlayerTutorialStage::PotionBagTutorial, NewPlayerTutorial::AllEncounterZombiesMask, NextFlags);
            UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL stage -> PotionBagTutorial (attribute points allocated)"));
            return;
        }
    }
}

void UNewPlayerTutorialSubsystem::TickArenaBoundsSafety()
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid()) return;
    const FNewPlayerTutorialState& State = Hills->GetNewPlayerTutorialState();
    if (!State.IsBarrierActive()) return;

    const FVector ArenaCenter = ComputeArenaCenterWorld();
    const double MaxR = NewPlayerTutorial::ArenaRadiusCm;

    // Authority hard safety clamp in case a leap/dash/knockback ever clips past the physical ring.
    if (Hills->HasAuthority())
    {
        for (auto It = World->GetPlayerControllerIterator(); It; ++It)
        {
            APlayerController* PC = It->Get();
            ACharacter* Pawn = PC ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
            if (!IsValid(Pawn)) continue;
            const FVector Pos = Pawn->GetActorLocation();
            const FVector2D Delta2D(Pos.X - ArenaCenter.X, Pos.Y - ArenaCenter.Y);
            if (Delta2D.SizeSquared() > FMath::Square(MaxR + 80.0))
            {
                const FVector2D SafeXY = FVector2D(ArenaCenter.X, ArenaCenter.Y) + Delta2D.GetSafeNormal() * (MaxR - 120.0);
                if (auto* Move = Pawn->GetCharacterMovement()) Move->StopMovementImmediately();
                Pawn->SetActorLocation(SnapToVillageGround(SafeXY, 96.f), false, nullptr, ETeleportType::TeleportPhysics);
            }
        }
    }

    // Local gentle hint when player bumps against the invisible boundary.
    if (World->GetNetMode() != NM_DedicatedServer)
    {
        const double Now = World->GetTimeSeconds();
        if (Now >= NextEdgeHintAt)
        {
            const APlayerController* LocalPC = UGameplayStatics::GetPlayerController(World, 0);
            const APawn* Pawn = LocalPC ? LocalPC->GetPawn() : nullptr;
            if (IsValid(Pawn) && FVector::DistSquared2D(Pawn->GetActorLocation(), ArenaCenter) >= FMath::Square(MaxR - 140.0))
            {
                NextEdgeHintAt = Now + 4.5;
                if (auto* Model = World->GetGameInstance() ? World->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr)
                {
                    Model->PostNotice(TEXT("铁匠铺外围区域暂时封锁"),
                        TEXT("请先援助铁匠解决眼前危机，完成后即可自由探索村庄。"),
                        FString(), 2.8f, EColdSteelNoticeTone::Warning);
                }
            }
        }
    }
}
