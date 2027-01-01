#include "NewPlayerTutorialSubsystem.h"
#include "ForestVillageMap.h"
#include "TemperateHillsWorld.h"
#include "../FPSGAMECharacter.h"
#include "../FPSGAMEPlayerController.h"
#include "../Characters/VillageArtisanVitalsComponent.h"
#include "../Monsters/MinerZombie.h"
#include "../NPC/ChapelDialogueComponent.h"
#include "../NPC/VillageBlacksmithResident.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/TransitLoadingSubsystem.h"
#include "../Weapons/Unarmed/FPSUnarmedIdleComponent.h"
#include "Components/BoxComponent.h"
#include "Components/SceneComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "NavigationSystem.h"
#include "TimerManager.h"

namespace
{
    constexpr int32 BarrierSegmentCount = 32;
    constexpr float BarrierThicknessCm = 120.f;
    constexpr float BarrierHalfHeightCm = 1400.f;
    constexpr double CompletionDisplaySeconds = 5.5;
}

bool UNewPlayerTutorialSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
    return Super::ShouldCreateSubsystem(Outer) && ForestVillageMap::Is(Cast<UWorld>(Outer));
}

bool UNewPlayerTutorialSubsystem::DoesSupportWorldType(EWorldType::Type WorldType) const
{
    return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

TStatId UNewPlayerTutorialSubsystem::GetStatId() const
{
    RETURN_QUICK_DECLARE_CYCLE_STAT(UNewPlayerTutorialSubsystem, STATGROUP_Tickables);
}

void UNewPlayerTutorialSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    Collection.InitializeDependency<UTaskTrackingSubsystem>();
    TutorialZombies.SetNum(NewPlayerTutorial::ZombieCount);
    Wave2Zombies.SetNum(NewPlayerTutorial::Wave2ZombieCount);
    ZombieLastHealth.Init(NewPlayerTutorial::TutorialZombieHealth, NewPlayerTutorial::ZombieCount);
    ZombieLastLocations.Init(FVector::ZeroVector, NewPlayerTutorial::ZombieCount);
    if (auto* Tracking = GetWorld() ? GetWorld()->GetSubsystem<UTaskTrackingSubsystem>() : nullptr)
    {
        Tracking->RegisterSource(this);
    }
}

void UNewPlayerTutorialSubsystem::Deinitialize()
{
    if (UWorld* World = GetWorld())
    {
        World->GetTimerManager().ClearTimer(AutoDialogueTimer);
        if (auto* Tracking = World->GetSubsystem<UTaskTrackingSubsystem>())
        {
            Tracking->UnregisterSource(this);
        }
        for (const auto& ZombieSlot : TutorialZombies)
        {
            if (AMinerZombie* Zombie = ZombieSlot.Get())
            {
                UNavigationSystemV1::UnregisterNavigationInvoker(*Zombie);
            }
        }
        for (const auto& ZombieSlot : Wave2Zombies)
        {
            if (AMinerZombie* Zombie = ZombieSlot.Get())
            {
                UNavigationSystemV1::UnregisterNavigationInvoker(*Zombie);
            }
        }
    }
    DestroyBarrier();
    DestroyBlacksmithBeacon();
    TutorialZombies.Reset();
    Wave2Zombies.Reset();
    ZombieLastHealth.Reset();
    ZombieLastLocations.Reset();
    Super::Deinitialize();
}

bool UNewPlayerTutorialSubsystem::IsTutorialBlacksmith(const AActor* Actor)
{
    if (!IsValid(Actor)) return false;
    if (const auto* Artisan = Cast<AVillageArtisanMerchant>(Actor); Artisan && Artisan->IsTutorialQuestBlacksmith())
    {
        return true;
    }
    return Actor->ActorHasTag(NewPlayerTutorial::TagBlacksmith);
}

bool UNewPlayerTutorialSubsystem::CanFirstAidTutorialBlacksmith(const UWorld* World, const AActor* Artisan, FString* OutBlockedReason)
{
    if (!IsTutorialBlacksmith(Artisan) || !World) return true;
    const auto* Sub = World->GetSubsystem<UNewPlayerTutorialSubsystem>();
    if (!Sub) return true;
    const ENewPlayerTutorialStage Stage = Sub->GetCurrentStage();
    if (Stage == ENewPlayerTutorialStage::MoveAndAttack || Stage == ENewPlayerTutorialStage::CombatTutorial)
    {
        if (OutBlockedReason) *OutBlockedReason = TEXT("请先击杀周围的矿工再急救铁匠");
        return false;
    }
    if (Stage == ENewPlayerTutorialStage::LootDropsTutorial)
    {
        if (OutBlockedReason) *OutBlockedReason = TEXT("请先按 [Z] 键拾取周围掉落物，再急救铁匠");
        return false;
    }
    return true;
}

ENewPlayerTutorialStage UNewPlayerTutorialSubsystem::GetCurrentStage() const
{
    return Hills.IsValid() ? Hills->GetNewPlayerTutorialState().GetStage() : ENewPlayerTutorialStage::Inactive;
}

int32 UNewPlayerTutorialSubsystem::GetDefeatedZombieCount() const
{
    return Hills.IsValid() ? Hills->GetNewPlayerTutorialState().DefeatedCount() : 0;
}

bool UNewPlayerTutorialSubsystem::IsNewPlayerTestSession() const
{
    return (Hills.IsValid() && Hills->IsTransientNewPlayerTest())
        || UColdSteelStatusModel::IsNewPlayerTestActive(GetWorld());
}

void UNewPlayerTutorialSubsystem::ResolveHills()
{
    UWorld* World = GetWorld();
    if (!World || Hills.IsValid()) return;
    const double Now = World->GetTimeSeconds();
    if (Now < NextResolveAt) return;
    NextResolveAt = Now + 0.25;
    for (TActorIterator<ATemperateHillsWorld> It(World); It; ++It)
    {
        if (It->IsForestVillage())
        {
            Hills = *It;
            break;
        }
    }
}

FVector UNewPlayerTutorialSubsystem::ComputeArenaCenterWorld() const
{
    if (!Hills.IsValid() || !Hills->GetVillageSite().bPlaced) return FVector::ZeroVector;
    const FVector2D XY = Hills->GetVillageSite().World(
        NewPlayerTutorial::BlacksmithDoorLocal.X, NewPlayerTutorial::BlacksmithDoorLocal.Y);
    return FVector(XY.X, XY.Y, Hills->Height(XY.X, XY.Y));
}

FVector UNewPlayerTutorialSubsystem::SnapToVillageGround(const FVector2D& WorldXY, float CapsuleHalfHeight) const
{
    const double BaseZ = Hills.IsValid() ? Hills->Height(WorldXY.X, WorldXY.Y) : 0.0;
    FVector Candidate(WorldXY.X, WorldXY.Y, BaseZ + CapsuleHalfHeight + 4.0);
    if (UWorld* World = GetWorld())
    {
        FHitResult Hit;
        FCollisionQueryParams Query(SCENE_QUERY_STAT(TutorialGroundSnap), false);
        if (World->LineTraceSingleByChannel(Hit, FVector(WorldXY.X, WorldXY.Y, BaseZ + 320.0),
            FVector(WorldXY.X, WorldXY.Y, BaseZ - 320.0), ECC_WorldStatic, Query)
            && Hit.bBlockingHit && Hit.ImpactNormal.Z >= 0.55f)
        {
            Candidate.Z = Hit.ImpactPoint.Z + CapsuleHalfHeight + 3.0;
        }
    }
    return Candidate;
}

void UNewPlayerTutorialSubsystem::DestroyBarrier()
{
    if (AActor* Barrier = ArenaBarrier.Get())
    {
        if (IsValid(Barrier)) Barrier->Destroy();
    }
    ArenaBarrier.Reset();
}

void UNewPlayerTutorialSubsystem::EnsureBarrierState(bool bWantBarrier)
{
    if (!bWantBarrier)
    {
        DestroyBarrier();
        return;
    }
    if (ArenaBarrier.IsValid() || !Hills.IsValid() || !Hills->GetVillageSite().bPlaced) return;
    UWorld* World = GetWorld();
    if (!World) return;

    const FVector Center = ComputeArenaCenterWorld();
    FActorSpawnParameters Spawn;
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    Spawn.ObjectFlags |= RF_Transient;
    AActor* Barrier = World->SpawnActor<AActor>(AActor::StaticClass(), Center, FRotator::ZeroRotator, Spawn);
    if (!Barrier) return;

    Barrier->Tags.Add(NewPlayerTutorial::TagArenaBarrier);
    Barrier->SetActorHiddenInGame(true);

    USceneComponent* Root = NewObject<USceneComponent>(Barrier, TEXT("BarrierRoot"), RF_Transient);
    Root->SetMobility(EComponentMobility::Static);
    Barrier->SetRootComponent(Root);
    Barrier->AddInstanceComponent(Root);
    Root->SetWorldLocation(Center);
    Root->RegisterComponent();

    const double InnerRadius = NewPlayerTutorial::ArenaRadiusCm;
    const double MidRadius = InnerRadius + BarrierThicknessCm * 0.5;
    const double StepRad = (2.0 * PI) / static_cast<double>(BarrierSegmentCount);
    // Overlap adjacent boxes slightly so capsules can never squeeze through a corner seam.
    const float SegmentHalfLength = static_cast<float>(MidRadius * FMath::Sin(StepRad * 0.5) + 45.0);
    const float SegmentHalfThick = BarrierThicknessCm * 0.5f;

    for (int32 i = 0; i < BarrierSegmentCount; ++i)
    {
        const double Angle = StepRad * static_cast<double>(i);
        const double CosA = FMath::Cos(Angle);
        const double SinA = FMath::Sin(Angle);
        const FVector LocalPos(CosA * MidRadius, SinA * MidRadius, 400.0);
        const FRotator LocalRot(0.0, FMath::RadiansToDegrees(Angle), 0.0);

        UBoxComponent* Wall = NewObject<UBoxComponent>(Barrier,
            *FString::Printf(TEXT("AirWall_%02d"), i), RF_Transient);
        Wall->SetupAttachment(Root);
        Wall->SetMobility(EComponentMobility::Static);
        Wall->InitBoxExtent(FVector(SegmentHalfThick, SegmentHalfLength, BarrierHalfHeightCm));
        Wall->SetRelativeLocationAndRotation(LocalPos, LocalRot);
        Wall->SetHiddenInGame(true);
        Wall->SetVisibility(false);
        Wall->SetCollisionObjectType(ECC_WorldStatic);
        Wall->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
        Wall->SetCollisionResponseToAllChannels(ECR_Ignore);
        Wall->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
        Wall->SetGenerateOverlapEvents(false);
        Wall->SetCanEverAffectNavigation(false);
        Barrier->AddInstanceComponent(Wall);
        Wall->RegisterComponent();
    }

    ArenaBarrier = Barrier;
    UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL air_wall built center=%s radius=%.0fcm segments=%d"),
        *Center.ToString(), InnerRadius, BarrierSegmentCount);
}

void UNewPlayerTutorialSubsystem::SpawnTutorialBlacksmith(bool bStartDowned)
{
    if (!Hills.IsValid() || !Hills->HasAuthority() || Hills->IsVillageBlacksmithRepaired()) return;
    if (TutorialBlacksmith.IsValid()) return;
    UWorld* World = GetWorld();
    if (!World) return;

    const FTemperateVillageSite& Site = Hills->GetVillageSite();
    const FVector2D SmithXY = Site.World(NewPlayerTutorial::BlacksmithNpcLocal.X, NewPlayerTutorial::BlacksmithNpcLocal.Y);
    const FVector2D LookXY = Site.World(NewPlayerTutorial::TavernSpawnLocal.X, NewPlayerTutorial::TavernSpawnLocal.Y);
    const FVector SpawnLoc = SnapToVillageGround(SmithXY, AVillageBlacksmithResident::CapsuleHalfHeight);
    const FRotator SpawnRot = FVector(LookXY - SmithXY, 0.0).Rotation();
    const FTransform SpawnTransform(SpawnRot, SpawnLoc);

    AVillageBlacksmithResident* Smith = World->SpawnActorDeferred<AVillageBlacksmithResident>(
        AVillageBlacksmithResident::StaticClass(), SpawnTransform, Hills.Get(), nullptr,
        ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
    if (!Smith) return;

    Smith->Tags.AddUnique(NewPlayerTutorial::TagBlacksmith);
    Smith->SetTutorialQuestBlacksmith(true);
    if (auto* Vitals = Smith->FindComponentByClass<UVillageArtisanVitalsComponent>())
    {
        if (bStartDowned) Vitals->ForceDownedForTutorial();
        Vitals->OnRevivedFromFirstAid.AddUObject(this, &UNewPlayerTutorialSubsystem::HandleBlacksmithRevived);
    }
    UGameplayStatics::FinishSpawningActor(Smith, SpawnTransform);
    TutorialBlacksmith = Smith;
    UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL spawned blacksmith downed=%d loc=%s"),
        bStartDowned ? 1 : 0, *SpawnLoc.ToString());
}

void UNewPlayerTutorialSubsystem::SpawnTutorialZombie(int32 SlotIndex)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return;
    if (!TutorialZombies.IsValidIndex(SlotIndex) || TutorialZombies[SlotIndex].IsValid()) return;
    UWorld* World = GetWorld();
    if (!World) return;

    const FTemperateVillageSite& Site = Hills->GetVillageSite();
    const FVector2D ZombieXY = Site.World(
        NewPlayerTutorial::ZombieSpawnsLocal[SlotIndex].X,
        NewPlayerTutorial::ZombieSpawnsLocal[SlotIndex].Y);
    const FVector2D SmithXY = Site.World(NewPlayerTutorial::BlacksmithNpcLocal.X, NewPlayerTutorial::BlacksmithNpcLocal.Y);
    const FVector SpawnLoc = SnapToVillageGround(ZombieXY, 91.5f);
    const FRotator SpawnRot = FVector(SmithXY - ZombieXY, 0.0).Rotation();
    const FTransform SpawnTransform(SpawnRot, SpawnLoc);

    AMinerZombie* Zombie = World->SpawnActorDeferred<AMinerZombie>(
        AMinerZombie::StaticClass(), SpawnTransform, Hills.Get(), nullptr,
        ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn);
    if (!Zombie) return;

    const bool bCombatNow = (GetCurrentStage() == ENewPlayerTutorialStage::CombatTutorial);
    Zombie->Tags.AddUnique(NewPlayerTutorial::TagMinerZombie);
    Zombie->Level = NewPlayerTutorial::TutorialZombieLevel;
    Zombie->MaxHealth = NewPlayerTutorial::TutorialZombieHealth;
    Zombie->Health = NewPlayerTutorial::TutorialZombieHealth;
    Zombie->AttackDamage = NewPlayerTutorial::TutorialZombieDamage;
    Zombie->ExperienceReward = 0;
    Zombie->bHelmetBlocksFirstHeadshot = false;
    Zombie->AggroRadius = static_cast<float>(bCombatNow
        ? NewPlayerTutorial::ZombieCombatAggroCm
        : NewPlayerTutorial::ZombieInitialAggroCm);
    Zombie->LeashRadius = static_cast<float>(NewPlayerTutorial::ArenaRadiusCm - 200.0);

    UGameplayStatics::FinishSpawningActor(Zombie, SpawnTransform);
    if (!IsValid(Zombie) || Zombie->IsActorBeingDestroyed()) return;

    UNavigationSystemV1::RegisterNavigationInvoker(*Zombie, 3200.f, 4200.f);
    Zombie->ForceNetUpdate();
    TutorialZombies[SlotIndex] = Zombie;
    if (ZombieLastHealth.IsValidIndex(SlotIndex)) ZombieLastHealth[SlotIndex] = Zombie->Health;
    if (ZombieLastLocations.IsValidIndex(SlotIndex)) ZombieLastLocations[SlotIndex] = SpawnLoc;
    UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL spawned MinerZombie[%d] loc=%s"), SlotIndex, *SpawnLoc.ToString());
}

void UNewPlayerTutorialSubsystem::DespawnEncounterZombies()
{
    for (int32 i = 0; i < TutorialZombies.Num(); ++i)
    {
        if (AMinerZombie* Zombie = TutorialZombies[i].Get())
        {
            UNavigationSystemV1::UnregisterNavigationInvoker(*Zombie);
            if (IsValid(Zombie)) Zombie->Destroy();
        }
        TutorialZombies[i].Reset();
    }
    bEncounterSpawned = false;
    bCombatAggroBoosted = false;
}

void UNewPlayerTutorialSubsystem::DespawnTutorialBlacksmith()
{
    if (AVillageBlacksmithResident* Smith = TutorialBlacksmith.Get())
    {
        if (auto* Vitals = Smith->FindComponentByClass<UVillageArtisanVitalsComponent>())
        {
            Vitals->OnRevivedFromFirstAid.RemoveAll(this);
        }
        if (IsValid(Smith)) Smith->Destroy();
    }
    TutorialBlacksmith.Reset();
}

void UNewPlayerTutorialSubsystem::OnBlacksmithShopRepaired()
{
    if (GetWorld() && GetWorld()->GetNetMode() != NM_Client)
    {
        DespawnTutorialBlacksmith();
    }
}

void UNewPlayerTutorialSubsystem::EnsureEncounterActors(ENewPlayerTutorialStage Stage)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return;

    if (Stage == ENewPlayerTutorialStage::Inactive || Stage == ENewPlayerTutorialStage::Completed)
    {
        if (bEncounterSpawned) DespawnEncounterZombies();
        if (bWave2Spawned) DespawnWave2Zombies();
        if (Hills->IsVillageBlacksmithRepaired()) DespawnTutorialBlacksmith();
        return;
    }

    // Keep the tutorial Blacksmith present across active stages until the real Blacksmith shop is repaired.
    if (!Hills->IsVillageBlacksmithRepaired() && !TutorialBlacksmith.IsValid())
    {
        const bool bShouldBeDowned = (Stage <= ENewPlayerTutorialStage::FirstAidBlacksmith);
        SpawnTutorialBlacksmith(bShouldBeDowned);
    }

    if ((Stage == ENewPlayerTutorialStage::MoveAndAttack || Stage == ENewPlayerTutorialStage::CombatTutorial)
        && !bEncounterSpawned)
    {
        const uint8 Mask = Hills->GetNewPlayerTutorialState().DefeatedMask;
        for (int32 i = 0; i < NewPlayerTutorial::ZombieCount; ++i)
        {
            if ((Mask & (1u << i)) == 0u)
            {
                SpawnTutorialZombie(i);
            }
        }
        bEncounterSpawned = true;
    }

    if (Stage == ENewPlayerTutorialStage::CombatTutorial && !bCombatAggroBoosted)
    {
        bCombatAggroBoosted = true;
        for (const auto& Slot : TutorialZombies)
        {
            if (AMinerZombie* Zombie = Slot.Get(); IsValid(Zombie) && Zombie->State != ENurseState::Dead)
            {
                Zombie->AggroRadius = static_cast<float>(NewPlayerTutorial::ZombieCombatAggroCm);
            }
        }
    }
}

void UNewPlayerTutorialSubsystem::NotifyWorldTutorialStateChanged(ATemperateHillsWorld* WorldActor)
{
    if (IsValid(WorldActor)) Hills = WorldActor;
    SyncStageFromWorld();
}

void UNewPlayerTutorialSubsystem::SyncStageFromWorld()
{
    if (!Hills.IsValid()) return;
    const FNewPlayerTutorialState& State = Hills->GetNewPlayerTutorialState();
    const ENewPlayerTutorialStage NewStage = State.GetStage();

    if (ObservedGeneration != MAX_uint32 && ObservedGeneration != State.Generation)
    {
        if (GetWorld() && GetWorld()->GetNetMode() != NM_Client)
        {
            DespawnEncounterZombies();
            DespawnWave2Zombies();
            DespawnTutorialBlacksmith();
        }
        DestroyBarrier();
        DestroyBlacksmithBeacon();
        bInitializedObserved = false;
        bLocalMoved = false;
        bLocalSlid = false;
        bLocalAttacked = false;
        bCapturedInitialSpawn = false;
        LocalMoveTime = 0.0f;
        LocalBoundPotionSlot = INDEX_NONE;
        NextPotionSupplyCheckAt = 0.0;
        NextLootSupplyCheckAt = 0.0;
        NextSwordCheckAt = 0.0;
        NextSkillCheckAt = 0.0;
        Wave2InitialSpawnAt = 0.0;
        Wave2RespawnAt = 0.0;
        Wave2RespawnCount = 0;
        bFallbackLootSpawned = false;
        bPendingCompletionNotice = false;
        ShowCompletionUntil = 0.0;
    }
    ObservedGeneration = State.Generation;

    const bool bStageChanged = !bInitializedObserved || ObservedStage != NewStage;
    const ENewPlayerTutorialStage PrevStage = ObservedStage;
    ObservedStage = NewStage;
    bInitializedObserved = true;

    if (!bStageChanged) return;

    EnsureBarrierState(State.IsBarrierActive());
    EnsureBlacksmithBeacon((NewStage >= ENewPlayerTutorialStage::MoveAndAttack
        && NewStage <= ENewPlayerTutorialStage::FirstAidBlacksmith)
        || NewStage == ENewPlayerTutorialStage::VisitChapel);

    if (GetWorld() && GetWorld()->GetNetMode() != NM_DedicatedServer)
    {
        if (NewStage >= ENewPlayerTutorialStage::MoveAndAttack && NewStage <= ENewPlayerTutorialStage::VisitChapel)
        {
            EnsureTrackedSelected(true);
            PersistStageToLocalProfile(NewStage);
        }
        else if (NewStage == ENewPlayerTutorialStage::Completed)
        {
            if (GetWorld()->GetNetMode() != NM_Client)
            {
                if (bEncounterSpawned) DespawnEncounterZombies();
                if (bWave2Spawned) DespawnWave2Zombies();
            }
            if (PrevStage >= ENewPlayerTutorialStage::MoveAndAttack && PrevStage <= ENewPlayerTutorialStage::VisitChapel)
            {
                ShowCompletionUntil = GetWorld()->GetTimeSeconds() + CompletionDisplaySeconds;
                PersistStageToLocalProfile(NewStage);
                const auto* LocalPC = Cast<AFPSGAMEPlayerController>(UGameplayStatics::GetPlayerController(GetWorld(), 0));
                const bool bDialogueOpen = LocalPC && LocalPC->GetChapelDialogue() && LocalPC->GetChapelDialogue()->IsOpen();
                if (bDialogueOpen)
                {
                    bPendingCompletionNotice = true;
                }
                else
                {
                    PostCompletionBannerNotice();
                }
            }
            EnsureTrackedSelected(false);
        }

        PostStageTransitionNotices(PrevStage, NewStage);
    }
}

void UNewPlayerTutorialSubsystem::AdvanceStageAuthority(ENewPlayerTutorialStage NextStage, uint8 NextMask, TOptional<uint32> OverrideFlags)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return;
    const uint32 NextFlags = OverrideFlags.IsSet()
        ? OverrideFlags.GetValue()
        : Hills->GetNewPlayerTutorialState().Flags;
    Hills->SetNewPlayerTutorialStateAuthority(NextStage, NextMask, NextFlags);
}

void UNewPlayerTutorialSubsystem::HandleBlacksmithRevived(APawn* Rescuer)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return;
    const FNewPlayerTutorialState State = Hills->GetNewPlayerTutorialState();
    if (State.GetStage() != ENewPlayerTutorialStage::FirstAidBlacksmith) return;

    AdvanceStageAuthority(ENewPlayerTutorialStage::TalkToBlacksmith, NewPlayerTutorial::AllZombiesMask);
    OpenForcedBlacksmithDialogue(IsValid(Rescuer) ? Cast<APlayerController>(Rescuer->GetController()) : nullptr, 0.15f);
}

void UNewPlayerTutorialSubsystem::NotifyBlacksmithDialogueAcknowledged(APlayerController* PC)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return;
    const FNewPlayerTutorialState State = Hills->GetNewPlayerTutorialState();
    const ENewPlayerTutorialStage Stage = State.GetStage();
    if (Stage == ENewPlayerTutorialStage::TalkToBlacksmith)
    {
        uint32 NextFlags = State.Flags;
        if ((NextFlags & FNewPlayerTutorialState::FlagGiftGranted) == 0u)
        {
            GrantBlacksmithTutorialGift(PC);
            NextFlags |= FNewPlayerTutorialState::FlagGiftGranted | FNewPlayerTutorialState::FlagSkillsTaught;
        }
        AdvanceStageAuthority(ENewPlayerTutorialStage::EquipAndSwitchSword, NewPlayerTutorial::AllZombiesMask, NextFlags);
    }
    else if (Stage == ENewPlayerTutorialStage::TalkBlacksmithLevelUp)
    {
        uint32 NextFlags = State.Flags;
        if ((NextFlags & FNewPlayerTutorialState::FlagSkillRewardLevelGranted) == 0u)
        {
            GrantTutorialSkillMasteryLevelUp(PC);
            NextFlags |= FNewPlayerTutorialState::FlagSkillRewardLevelGranted;
        }
        AdvanceStageAuthority(ENewPlayerTutorialStage::AttributePointsTutorial, NewPlayerTutorial::AllEncounterZombiesMask, NextFlags);
        UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL stage -> AttributePointsTutorial (Blacksmith level-up dialogue acknowledged)"));
    }
}

void UNewPlayerTutorialSubsystem::NotifyChapelDialogueCompleted(APlayerController* PC)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return;
    if (Hills->GetNewPlayerTutorialState().GetStage() != ENewPlayerTutorialStage::VisitChapel) return;
    if (UWorld* World = GetWorld()) World->GetTimerManager().ClearTimer(AutoDialogueTimer);
    EnsureBarrierState(false);
    DespawnEncounterZombies();
    DespawnWave2Zombies();
    AdvanceStageAuthority(ENewPlayerTutorialStage::Completed, NewPlayerTutorial::AllEncounterZombiesMask);
    Hills->AcceptVillageRebuildChapter1Authority();
    UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL stage -> Completed -> Accepted Main Quest Chapter 1 (Rebuild Village)"));
}

void UNewPlayerTutorialSubsystem::TickAuthorityProgression(float DeltaTime)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return;
    const FNewPlayerTutorialState State = Hills->GetNewPlayerTutorialState();
    const ENewPlayerTutorialStage Stage = State.GetStage();
    if (!State.IsActive()) return;

    EnsureEncounterActors(Stage);

    if (Stage == ENewPlayerTutorialStage::MoveAndAttack || Stage == ENewPlayerTutorialStage::CombatTutorial)
    {
        uint8 NextMask = State.DefeatedMask;
        bool bAnyZombieDamaged = false;
        const FVector ArenaCenter = ComputeArenaCenterWorld();

        for (int32 i = 0; i < NewPlayerTutorial::ZombieCount; ++i)
        {
            if ((NextMask & (1u << i)) != 0u) continue;
            AMinerZombie* Zombie = TutorialZombies.IsValidIndex(i) ? TutorialZombies[i].Get() : nullptr;
            if (!IsValid(Zombie) || Zombie->IsActorBeingDestroyed()
                || Zombie->State == ENurseState::Dead || Zombie->Health <= 0.f)
            {
                if (bEncounterSpawned)
                {
                    NextMask |= static_cast<uint8>(1u << i);
                    const FVector DropPos = IsValid(Zombie) ? Zombie->GetActorLocation()
                        : (ZombieLastLocations.IsValidIndex(i) ? ZombieLastLocations[i] : ArenaCenter);
                    SpawnTutorialZombieDropAuthority(i, DropPos);
                }
                continue;
            }
            if (ZombieLastLocations.IsValidIndex(i)) ZombieLastLocations[i] = Zombie->GetActorLocation();
            if (ZombieLastHealth.IsValidIndex(i))
            {
                if (Zombie->Health < ZombieLastHealth[i] - 0.5f)
                {
                    bAnyZombieDamaged = true;
                }
                ZombieLastHealth[i] = Zombie->Health;
            }
            // Prevent any tutorial zombie from ever wandering or being knocked outside the air wall.
            const FVector ZLoc = Zombie->GetActorLocation();
            const FVector2D Delta2D(ZLoc.X - ArenaCenter.X, ZLoc.Y - ArenaCenter.Y);
            const double MaxZombieR = NewPlayerTutorial::ArenaRadiusCm - 150.0;
            if (Delta2D.SizeSquared() > MaxZombieR * MaxZombieR)
            {
                const FVector2D ClampedXY = FVector2D(ArenaCenter.X, ArenaCenter.Y) + Delta2D.GetSafeNormal() * (MaxZombieR - 60.0);
                Zombie->SetActorLocation(SnapToVillageGround(ClampedXY, 91.5f), false, nullptr, ETeleportType::TeleportPhysics);
            }
        }

        ENewPlayerTutorialStage NextStage = Stage;
        if ((NextMask & NewPlayerTutorial::AllZombiesMask) == NewPlayerTutorial::AllZombiesMask)
        {
            RestoreTutorialPlayerVitals();
            NextStage = State.HasFlag(FNewPlayerTutorialState::FlagLootPickedUp)
                ? ENewPlayerTutorialStage::FirstAidBlacksmith
                : ENewPlayerTutorialStage::LootDropsTutorial;
        }
        else if (Stage == ENewPlayerTutorialStage::MoveAndAttack)
        {
            bool bPlayerNearBlacksmith = bAnyZombieDamaged || (NextMask != 0u);
            if (!bPlayerNearBlacksmith)
            {
                for (auto It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
                {
                    const APlayerController* PC = It->Get();
                    const APawn* Pawn = PC ? PC->GetPawn() : nullptr;
                    if (!IsValid(Pawn)) continue;
                    if (FVector::DistSquared2D(Pawn->GetActorLocation(), ArenaCenter)
                        <= FMath::Square(NewPlayerTutorial::CombatTriggerRadiusCm))
                    {
                        bPlayerNearBlacksmith = true;
                        break;
                    }
                }
            }
            if (bPlayerNearBlacksmith)
            {
                NextStage = ENewPlayerTutorialStage::CombatTutorial;
            }
        }

        if (NextStage != Stage || NextMask != State.DefeatedMask)
        {
            AdvanceStageAuthority(NextStage, NextMask);
        }
    }
    else if (Stage == ENewPlayerTutorialStage::LootDropsTutorial)
    {
        TickLootTutorialSafetyAuthority();
    }
    else if (Stage == ENewPlayerTutorialStage::FirstAidBlacksmith)
    {
        if (AVillageBlacksmithResident* Smith = TutorialBlacksmith.Get(); IsValid(Smith))
        {
            if (const auto* Vitals = Smith->FindComponentByClass<UVillageArtisanVitalsComponent>();
                Vitals && !Vitals->IsDowned())
            {
                AdvanceStageAuthority(ENewPlayerTutorialStage::TalkToBlacksmith, NewPlayerTutorial::AllZombiesMask);
            }
        }
    }
    else if (Stage == ENewPlayerTutorialStage::EquipAndSwitchSword)
    {
        TickSwordTutorialAuthority();
    }
    else if (Stage == ENewPlayerTutorialStage::SkillCombatTutorial)
    {
        TickSkillCombatAuthority();
    }
    else if (Stage == ENewPlayerTutorialStage::AttributePointsTutorial)
    {
        TickAttributeTutorialAuthority();
    }
    else if (State.IsPotionTutorial())
    {
        TickPotionTutorialSafetyAuthority();
    }
}

void UNewPlayerTutorialSubsystem::TickLocalPresentation(float DeltaTime)
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_DedicatedServer || !Hills.IsValid()) return;
    if (bPendingCompletionNotice)
    {
        const auto* LocalPC = Cast<AFPSGAMEPlayerController>(UGameplayStatics::GetPlayerController(World, 0));
        if (!LocalPC || !LocalPC->GetChapelDialogue() || !LocalPC->GetChapelDialogue()->IsOpen())
        {
            bPendingCompletionNotice = false;
            ShowCompletionUntil = World->GetTimeSeconds() + CompletionDisplaySeconds;
            PostCompletionBannerNotice();
        }
    }
    const FNewPlayerTutorialState& State = Hills->GetNewPlayerTutorialState();
    if (!State.IsActive()) return;

    const auto* Loading = World->GetGameInstance() ? World->GetGameInstance()->GetSubsystem<UTransitLoadingSubsystem>() : nullptr;
    if (Loading && Loading->IsHoldingGameplayInput()) return;

    APlayerController* LocalPC = UGameplayStatics::GetPlayerController(World, 0);
    AFPSGAMECharacter* Player = LocalPC ? Cast<AFPSGAMECharacter>(LocalPC->GetPawn()) : nullptr;
    if (!IsValid(LocalPC) || !IsValid(Player)) return;

    if (State.GetStage() == ENewPlayerTutorialStage::MoveAndAttack)
    {
        if (!bCapturedInitialSpawn)
        {
            bCapturedInitialSpawn = true;
            LocalSpawnPoint = Player->GetActorLocation();
            LocalInitialMagAmmo = Player->GetMagazineAmmo();
        }
        if (!bLocalMoved)
        {
            if (FVector::DistSquared2D(Player->GetActorLocation(), LocalSpawnPoint) >= FMath::Square(140.0))
            {
                bLocalMoved = true;
            }
            else if (Player->GetVelocity().Size2D() > 50.f)
            {
                LocalMoveTime += DeltaTime;
                if (LocalMoveTime >= 0.25f) bLocalMoved = true;
            }
        }
        if (!bLocalSlid && Player->IsSliding())
        {
            bLocalSlid = true;
        }
        if (!bLocalAttacked)
        {
            const int32 CurMag = Player->GetMagazineAmmo();
            const auto* Unarmed = Player->FindComponentByClass<UFPSUnarmedIdleComponent>();
            if ((LocalInitialMagAmmo != INDEX_NONE && CurMag < LocalInitialMagAmmo)
                || (Unarmed && Unarmed->IsPunching())
                || (!LocalPC->bShowMouseCursor
                    && (LocalPC->IsInputKeyDown(EKeys::LeftMouseButton) || LocalPC->WasInputKeyJustPressed(EKeys::LeftMouseButton))))
            {
                bLocalAttacked = true;
            }
        }
    }
}

void UNewPlayerTutorialSubsystem::Tick(float DeltaTime)
{
    Super::Tick(DeltaTime);
    ResolveHills();
    if (!Hills.IsValid() || !Hills->bSurfaceReady || !Hills->GetVillageSite().bPlaced) return;

    SyncStageFromWorld();
    const FNewPlayerTutorialState& State = Hills->GetNewPlayerTutorialState();
    // Fast-path once tutorial is inactive/completed and cleanup has settled (zero steady-state overhead).
    if (!State.IsActive() && !bPendingCompletionNotice && !bEncounterSpawned && !bWave2Spawned
        && !ArenaBarrier.IsValid() && !BlacksmithBeacon.IsValid())
    {
        return;
    }

    EnsureBarrierState(State.IsBarrierActive());
    const ENewPlayerTutorialStage CurStage = State.GetStage();
    EnsureBlacksmithBeacon((CurStage >= ENewPlayerTutorialStage::MoveAndAttack
        && CurStage <= ENewPlayerTutorialStage::FirstAidBlacksmith)
        || CurStage == ENewPlayerTutorialStage::VisitChapel);

    if (Hills->HasAuthority())
    {
        TickAuthorityProgression(DeltaTime);
    }
    TickLocalPresentation(DeltaTime);
    TickArenaBoundsSafety();
}
