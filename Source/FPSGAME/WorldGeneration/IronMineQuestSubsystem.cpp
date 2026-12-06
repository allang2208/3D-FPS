#include "IronMineQuestSubsystem.h"
#include "ForestVillageMap.h"
#include "IronMineAditMistVFX.h"
#include "TemperateHillsWorld.h"
#include "VillageInteriorLighting.h"
#include "../Building/ColdSteelDoubleDoor.h"
#include "../Monsters/HandBrainMonster.h"
#include "../Monsters/InfectedDogMonster.h"
#include "../Monsters/MonsterAIController.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/WitchRebuiltMonster.h"
#include "../UI/TransitLoadingSubsystem.h"
#include "AI/NavigationSystemBase.h"
#include "Components/CapsuleComponent.h"
#include "Components/DecalComponent.h"
#include "Components/LightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/Level.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "NavigationSystem.h"
#include "NiagaraComponent.h"

namespace
{
const FName TagCompound(TEXT("IronMine.R1"));
const FName TagRuin(TEXT("IronMine.Ruin"));
const FName TagRestored(TEXT("IronMine.Restored"));
const FName TagSolid(TEXT("IronMine.Solid"));
const FName TagQuestMonster(TEXT("IronMineQuest.Monster"));

const TCHAR* IMHandBrainClassPath = TEXT("/Game/Monsters/HandBrain/BP_HandBrain.BP_HandBrain_C");
const TCHAR* IMInfectedDogClassPath = TEXT("/Game/Monsters/InfectedDog/BP_InfectedDog.BP_InfectedDog_C");
const TCHAR* IMMonsterAIClassPath = TEXT("/Game/Monsters/AI/BP_MonsterAIController.BP_MonsterAIController_C");

struct FIronMineDoorSpec
{
    FName BuildingMeshName;
    FVector LocalDoorPos;
    const TCHAR* LeftMeshPath;
    const TCHAR* RightMeshPath;
    float HalfOpeningY;
    float LeafHalfThickCm;
    float OpenAngleDeg;
    float OpenSeconds;
};

static const FIronMineDoorSpec IMEntryDoorSpecs[] = {
    {
        FName(TEXT("SM_QRY_WorkerShelter")),
        FVector(0.0, 376.0, 16.5),
        TEXT("/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_ShelterDoor_L.SM_QRY_ShelterDoor_L"),
        TEXT("/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_ShelterDoor_R.SM_QRY_ShelterDoor_R"),
        72.0f,
        2.8f,
        90.0f,
        0.72f,
    },
};

struct FIronMineGarrisonSlotDef
{
    FVector LocalPos;   // IronMine_Compound local cm (Origin = (+3800, -3900, -180), Yaw = 0)
    float LocalYawDeg;
    float LeashRadiusCm;
};

// 7 clearance-audited open-yard spawn coordinates clear of Adit, Headframe, Crusher, Gate, Shoring & Rails!
static const FIronMineGarrisonSlotDef IMGarrisonSlots[IronMineQuest::TotalMonsters] = {
    // Slots 0..1: 2 Witches (central-north upper terrace & recessed main pit floor)
    { FVector(  580.0, -160.0, 0.0),   20.0f, 3200.0f },
    { FVector( -640.0, -320.0, 0.0),   55.0f, 3200.0f },
    // Slots 2..5: 4 Infected Dogs (gate forecourt, east open terrace, main pit & NW yard)
    { FVector( -360.0, 1280.0, 0.0),   85.0f, 3400.0f },
    { FVector(  280.0,  960.0, 0.0),  110.0f, 3400.0f },
    { FVector( -920.0,  420.0, 0.0),   40.0f, 3400.0f },
    { FVector(  760.0, -820.0, 0.0),  -35.0f, 3400.0f },
    // Slot 6: 1 Hand-Brain (dead-center open upper haulage yard, clear of R2 pit shoring!)
    { FVector(  440.0,  620.0, 0.0),   75.0f, 3200.0f },
};

void GatherIMMonsterAssetPaths(TArray<FSoftObjectPath>& Out)
{
    Out.Emplace(IMHandBrainClassPath);
    Out.Emplace(IMInfectedDogClassPath);
    Out.Emplace(IMMonsterAIClassPath);
    Out.Emplace(TEXT("/Game/Monsters/WitchRebuilt/SK_WitchRebuilt.SK_WitchRebuilt"));
    Out.Emplace(TEXT("/Game/Monsters/WitchRebuilt/CorpseFollow/SK_WitchRebuilt_CorpseFollow.SK_WitchRebuilt_CorpseFollow"));
    for (const TCHAR* Clip : { TEXT("Idle"), TEXT("Walk"), TEXT("CastPoison"), TEXT("ThrowPoisonBottle"), TEXT("DeathBackward"), TEXT("Hit"), TEXT("TurnLeft"), TEXT("TurnRight") })
    {
        Out.Emplace(FString::Printf(TEXT("/Game/Monsters/WitchRebuilt/Animations/A_WitchRebuilt_%s.A_WitchRebuilt_%s"), Clip, Clip));
    }
}
}

bool UIronMineQuestSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
    return Super::ShouldCreateSubsystem(Outer) && ForestVillageMap::Is(Cast<UWorld>(Outer));
}

bool UIronMineQuestSubsystem::DoesSupportWorldType(EWorldType::Type WorldType) const
{
    return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

TStatId UIronMineQuestSubsystem::GetStatId() const
{
    RETURN_QUICK_DECLARE_CYCLE_STAT(UIronMineQuestSubsystem, STATGROUP_Tickables);
}

void UIronMineQuestSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    Collection.InitializeDependency<UTaskTrackingSubsystem>();
    SpawnedSlots.SetNum(IronMineQuest::TotalMonsters);
    if (auto* Tracking = GetWorld()->GetSubsystem<UTaskTrackingSubsystem>())
    {
        Tracking->RegisterSource(this);
    }
    LevelAddedHandle = FWorldDelegates::LevelAddedToWorld.AddUObject(this, &UIronMineQuestSubsystem::HandleLevelAddedToWorld);
}

void UIronMineQuestSubsystem::Deinitialize()
{
    FWorldDelegates::LevelAddedToWorld.Remove(LevelAddedHandle);
    LevelAddedHandle.Reset();
    if (auto* World = GetWorld())
    {
        if (auto* Tracking = World->GetSubsystem<UTaskTrackingSubsystem>())
        {
            Tracking->UnregisterSource(this);
        }
        if (bCompoundNavInvoker && CompoundActor.IsValid())
        {
            UNavigationSystemV1::UnregisterNavigationInvoker(*CompoundActor);
        }
        for (const auto& Slot : SpawnedSlots)
        {
            if (ACharacter* Monster = Slot.Get())
            {
                UNavigationSystemV1::UnregisterNavigationInvoker(*Monster);
            }
        }
    }
    DestroyCampDoors();
    DestroyAditMistVFX();
    bCompoundNavInvoker = false;
    SpawnedSlots.Reset();
    MonsterPreload.Reset();
    Super::Deinitialize();
}

void UIronMineQuestSubsystem::DestroyCampDoors()
{
    for (auto& DoorPtr : CampDoors)
    {
        if (AColdSteelDoubleDoor* Door = DoorPtr.Get())
        {
            if (!Door->IsActorBeingDestroyed()) Door->Destroy();
        }
    }
    CampDoors.Reset();
}

void UIronMineQuestSubsystem::DestroyAditMistVFX()
{
    if (AIronMineAditMistVFX* VFX = AditMistVFX.Get())
    {
        if (!VFX->IsActorBeingDestroyed()) VFX->Destroy();
    }
    AditMistVFX.Reset();
}

void UIronMineQuestSubsystem::SyncAditMistVFX(bool bRepaired)
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_DedicatedServer) return;

    AActor* Site = CompoundActor.Get();
    if (!IsValid(Site))
    {
        DestroyAditMistVFX();
        return;
    }

    const FName TargetMeshName = bRepaired ? FName(TEXT("SM_IM_MineAdit_Restored")) : FName(TEXT("SM_IM_MineAdit_Ruined"));
    const UStaticMeshComponent* AditComp = nullptr;
    TInlineComponentArray<UStaticMeshComponent*> Meshes(Site);
    for (const UStaticMeshComponent* Part : Meshes)
    {
        if (Part && Part->GetStaticMesh() && Part->GetStaticMesh()->GetFName() == TargetMeshName)
        {
            AditComp = Part;
            break;
        }
    }
    if (!AditComp) return;

    // SM_IM_MineAdit_* faces local +X outward (placed yaw=180 -> compound -X toward mine yard/rails).
    // Position swirling black mist right at the dark timber portal mouth (+105 cm local X, +6 cm Z).
    const FTransform AditTf = AditComp->GetComponentTransform();
    const FVector MouthWorld = AditTf.TransformPosition(FVector(105.0, 0.0, 6.0));
    const FRotator OutwardRot = AditTf.GetRotation().Rotator();

    AIronMineAditMistVFX* VFX = AditMistVFX.Get();
    if (!IsValid(VFX) || VFX->IsActorBeingDestroyed())
    {
        FActorSpawnParameters Params;
        Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        VFX = World->SpawnActor<AIronMineAditMistVFX>(AIronMineAditMistVFX::StaticClass(), FTransform(OutwardRot, MouthWorld), Params);
        AditMistVFX = VFX;
    }
    if (IsValid(VFX))
    {
        VFX->InitializePortalMist(MouthWorld, OutwardRot, 138.f, 275.f);
    }
}

void UIronMineQuestSubsystem::SyncCampDoors(bool bRepaired)
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_Client) return;

    AActor* Site = CompoundActor.Get();
    if (!bRepaired)
    {
        DestroyCampDoors();
        return;
    }
    if (!IsValid(Site)) return;

    int32 ValidCount = 0;
    for (const auto& DoorPtr : CampDoors)
    {
        if (DoorPtr.IsValid() && !DoorPtr->IsActorBeingDestroyed()) ++ValidCount;
    }
    if (ValidCount == UE_ARRAY_COUNT(IMEntryDoorSpecs) && CampDoors.Num() == UE_ARRAY_COUNT(IMEntryDoorSpecs)) return;
    DestroyCampDoors();

    const FQuat InwardLocalRot(FRotator(0.f, -90.f, 0.f));
    TInlineComponentArray<UStaticMeshComponent*> Meshes(Site);
    for (const FIronMineDoorSpec& Spec : IMEntryDoorSpecs)
    {
        const UStaticMeshComponent* BuildingComp = nullptr;
        for (const UStaticMeshComponent* Part : Meshes)
        {
            if (Part && Part->GetStaticMesh() && Part->GetStaticMesh()->GetFName() == Spec.BuildingMeshName)
            {
                BuildingComp = Part;
                break;
            }
        }
        if (!BuildingComp) continue;

        UStaticMesh* LeftMesh = LoadObject<UStaticMesh>(nullptr, Spec.LeftMeshPath);
        UStaticMesh* RightMesh = LoadObject<UStaticMesh>(nullptr, Spec.RightMeshPath);
        if (!LeftMesh || !RightMesh) continue;

        const FTransform CompTf = BuildingComp->GetComponentTransform();
        const FTransform DoorWorldTf(CompTf.GetRotation() * InwardLocalRot, CompTf.TransformPosition(Spec.LocalDoorPos), FVector::OneVector);

        // Spawn into PersistentLevel so replicated doors remain NetGUID-mapped across independent Host/Client streaming cycles!
        FActorSpawnParameters Params;
        Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

        if (AColdSteelDoubleDoor* Door = World->SpawnActor<AColdSteelDoubleDoor>(AColdSteelDoubleDoor::StaticClass(), DoorWorldTf, Params))
        {
            FColdSteelDoubleDoorConfig Config;
            Config.bStandalone = true;
            Config.FrameMesh = nullptr;
            Config.LeftMesh = LeftMesh;
            Config.RightMesh = RightMesh;
            Config.LeftHinge = FVector(0.f, -Spec.HalfOpeningY, 0.f);
            Config.RightHinge = FVector(0.f, Spec.HalfOpeningY, 0.f);
            Config.OpenAngleDegrees = Spec.OpenAngleDeg;
            Config.OpenSeconds = Spec.OpenSeconds;
            Config.AutoCloseSeconds = 0.f;
            Config.LeafHalfThicknessCm = Spec.LeafHalfThickCm;
            Door->ConfigureStandaloneDoubleLeaf(Config);
            Door->Tags.AddUnique(TEXT("IronMineCampDoor"));
            // Welcoming open inward on restored barracks so warm 1F interior is visible; players & workers toggle freely!
            Door->SetDoorOpenAuto(true, 1.f, false);
            CampDoors.Add(Door);
        }
    }
}

void UIronMineQuestSubsystem::AddRestoredEntryAssets(TArray<FSoftObjectPath>& Paths)
{
    for (const FIronMineDoorSpec& Spec : IMEntryDoorSpecs)
    {
        Paths.AddUnique(FSoftObjectPath(Spec.LeftMeshPath));
        Paths.AddUnique(FSoftObjectPath(Spec.RightMeshPath));
    }
}

bool UIronMineQuestSubsystem::PrepareRestoredEntry(ATemperateHillsWorld& Source, ULevel& Level, AActor& Anchor)
{
    if (!Source.IsIronMineRepaired() || Anchor.GetLevel() != &Level || !Anchor.ActorHasTag(TagCompound)) return false;
    Hills = &Source;
    if (!CompoundActor.IsValid() || CompoundActor->GetLevel() != &Level || CompoundActor.Get() != &Anchor)
    {
        DestroyCampDoors();
        DestroyAditMistVFX();
        CompoundActor = &Anchor;
        bAppliedCompoundState = false;
        bCompoundNavInvoker = false;
    }
    ApplyCompoundState(true);
    if (!IsRestoredEntry(&Anchor)) return false;

    const FVector Start = Source.GetStartLocation();
    bool bCheckedDoor = false;
    bool bHasReachableDoor = false;
    TInlineComponentArray<UStaticMeshComponent*> Buildings(&Anchor);
    for (const FIronMineDoorSpec& Spec : IMEntryDoorSpecs)
    {
        const auto* Slot = Buildings.FindByPredicate([&](const UStaticMeshComponent* Part)
        {
            return Part && Part->GetStaticMesh() && Part->GetStaticMesh()->GetFName() == Spec.BuildingMeshName;
        });
        if (!Slot) continue;
        const FVector Expected = (*Slot)->GetComponentTransform().TransformPosition(Spec.LocalDoorPos);
        if (FVector::DistSquared2D(Expected, Start) > FMath::Square(4000.0)) continue;
        bCheckedDoor = true;
        const auto* Left = Cast<UStaticMesh>(FSoftObjectPath(Spec.LeftMeshPath).ResolveObject());
        const auto* Right = Cast<UStaticMesh>(FSoftObjectPath(Spec.RightMeshPath).ResolveObject());
        if (!Left || !Right) return false;
        bool bFound = false;
        for (TActorIterator<AColdSteelDoubleDoor> It(GetWorld()); It; ++It)
        {
            if (!It->HasActorBegunPlay() || FVector::DistSquared(It->GetActorLocation(), Expected) > FMath::Square(15.0)) continue;
            TInlineComponentArray<UStaticMeshComponent*> Parts(*It);
            bool bLeftReady = false, bRightReady = false;
            for (const auto* Part : Parts)
            {
                if (!Part->IsRegistered() || !Part->IsQueryCollisionEnabled() || !Part->IsVisible() ||
                    Part->GetCollisionResponseToChannel(ECC_Visibility) != ECR_Block) continue;
                bLeftReady |= (Part->GetStaticMesh() == Left);
                bRightReady |= (Part->GetStaticMesh() == Right);
            }
            if (bLeftReady && bRightReady) { bFound = true; break; }
        }
        if (!bFound) return false;
        bHasReachableDoor = true;
    }
    return !bCheckedDoor || bHasReachableDoor;
}

void UIronMineQuestSubsystem::HandleLevelAddedToWorld(ULevel* Level, UWorld* World)
{
    if (!Level || World != GetWorld() || World->bIsTearingDown) return;
    for (AActor* Actor : Level->Actors)
    {
        if (IsValid(Actor) && Actor->ActorHasTag(TagCompound))
        {
            if (CompoundActor.Get() != Actor)
            {
                CompoundActor = Actor;
                bAppliedCompoundState = false;
                bCompoundNavInvoker = false;
            }
            if (!Hills.IsValid())
            {
                for (TActorIterator<ATemperateHillsWorld> It(World); It; ++It)
                {
                    if (It->IsForestVillage()) { Hills = *It; break; }
                }
            }
            if (Hills.IsValid())
            {
                ApplyCompoundState(Hills->GetIronMineQuestState().bRepaired);
            }
            break;
        }
    }
}

void UIronMineQuestSubsystem::ResolveWorldActors()
{
    UWorld* World = GetWorld();
    if (!World) return;
    if (!Hills.IsValid())
    {
        for (TActorIterator<ATemperateHillsWorld> It(World); It; ++It)
        {
            if (It->IsForestVillage())
            {
                Hills = *It;
                break;
            }
        }
    }
    if (!CompoundActor.IsValid() && (bAppliedCompoundState || bCompoundNavInvoker || CampDoors.Num() > 0 || AditMistVFX.IsValid()))
    {
        DestroyCampDoors();
        DestroyAditMistVFX();
        bAppliedCompoundState = false;
        bCompoundNavInvoker = false;
    }
    if (!CompoundActor.IsValid())
    {
        const double Now = World->GetTimeSeconds();
        if (Now >= NextActorScanAt && IsAnyPlayerNearIronMine(42000.0f))
        {
            NextActorScanAt = Now + 1.0;
            for (TActorIterator<AActor> It(World); It; ++It)
            {
                if (IsValid(*It) && It->ActorHasTag(TagCompound))
                {
                    CompoundActor = *It;
                    bAppliedCompoundState = false;
                    break;
                }
            }
        }
    }
}

void UIronMineQuestSubsystem::ApplyCompoundState(bool bRepaired)
{
    AActor* Site = CompoundActor.Get();
    if (!IsValid(Site)) return;
    if (bAppliedCompoundState && bAppliedRepaired == bRepaired) return;

    const bool bAuthority = GetWorld() && GetWorld()->GetNetMode() != NM_Client;
    const bool bRenderLights = GetWorld() && GetWorld()->GetNetMode() != NM_DedicatedServer;

    TInlineComponentArray<UStaticMeshComponent*> Meshes(Site);
    for (UStaticMeshComponent* Part : Meshes)
    {
        const bool bIsGroundMesh = Part->GetStaticMesh() && Part->GetStaticMesh()->GetName().Contains(TEXT("WorkGround"));
        if (Part->bReceivesDecals && !bIsGroundMesh)
        {
            Part->SetReceivesDecals(false);
        }
        const bool bRuin = Part->ComponentHasTag(TagRuin);
        const bool bRestored = Part->ComponentHasTag(TagRestored);
        if (!bRuin && !bRestored) continue;
        const bool bShow = (bRuin != bRepaired);
        Part->SetVisibility(bShow);
        Part->SetHiddenInGame(!bShow);
        const ECollisionEnabled::Type DesiredCol = (bShow && Part->ComponentHasTag(TagSolid))
            ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision;
        if (Part->GetCollisionEnabled() != DesiredCol)
        {
            Part->SetCollisionEnabled(DesiredCol);
            if (bAuthority && Part->CanEverAffectNavigation())
            {
                FNavigationSystem::UpdateComponentData(*Part);
            }
        }
    }

    TInlineComponentArray<UDecalComponent*> Decals(Site);
    for (UDecalComponent* Decal : Decals)
    {
        const bool bRuin = Decal->ComponentHasTag(TagRuin);
        const bool bRestored = Decal->ComponentHasTag(TagRestored);
        if (!bRuin && !bRestored) continue;
        const bool bShow = (bRuin != bRepaired);
        Decal->SetVisibility(bShow);
        Decal->SetHiddenInGame(!bShow);
    }

    TInlineComponentArray<ULightComponent*> Lights(Site);
    for (ULightComponent* Light : Lights)
    {
        if (auto* PointLight = Cast<UPointLightComponent>(Light))
        {
            if (PointLight->VolumetricScatteringIntensity > 0.f)
            {
                UVillageInteriorLighting::ApplyVolumetricBudget(PointLight);
            }
        }
        const bool bRuin = Light->ComponentHasTag(TagRuin);
        const bool bRestored = Light->ComponentHasTag(TagRestored);
        if (!bRuin && !bRestored) continue;
        const bool bShow = (bRuin != bRepaired) && bRenderLights;
        Light->SetVisibility(bShow);
        Light->SetHiddenInGame(!bShow);
    }

    TInlineComponentArray<UNiagaraComponent*> NiagaraComps(Site);
    for (UNiagaraComponent* NiagaraComp : NiagaraComps)
    {
        const bool bRuin = NiagaraComp->ComponentHasTag(TagRuin);
        const bool bRestored = NiagaraComp->ComponentHasTag(TagRestored);
        if (!bRuin && !bRestored) continue;
        const bool bShow = (bRuin != bRepaired) && bRenderLights;
        NiagaraComp->SetVisibility(bShow);
        NiagaraComp->SetHiddenInGame(!bShow);
        if (bShow) NiagaraComp->Activate(true);
        else NiagaraComp->DeactivateImmediate();
    }

    if (bAuthority)
    {
        SyncCampDoors(bRepaired);
    }
    if (bRenderLights)
    {
        SyncAditMistVFX(bRepaired);
    }

    bAppliedCompoundState = true;
    bAppliedRepaired = bRepaired;
    if (Hills.IsValid())
    {
        Hills->NotifyOutpostLightingChanged();
    }
    UE_LOG(LogTemp, Display, TEXT("IRONMINE_QUEST compound state applied repaired=%d doors=%d"), bRepaired ? 1 : 0, CampDoors.Num());
}

void UIronMineQuestSubsystem::NotifyQuestStateChanged(ATemperateHillsWorld* WorldActor)
{
    if (WorldActor) Hills = WorldActor;
    ResolveWorldActors();
    if (!Hills.IsValid()) return;

    const FIronMineQuestState& State = Hills->GetIronMineQuestState();
    if (!State.bRepaired && GetWorld() && GetWorld()->GetNetMode() != NM_Client)
    {
        DestroyCampDoors();
    }
    ApplyCompoundState(State.bRepaired);

    if (State.bRepaired)
    {
        DespawnAllMonsters();
        if (MonsterPreload.IsValid())
        {
            MonsterPreload->CancelHandle();
            MonsterPreload.Reset();
        }
        bAssetsReady = false;
    }

    const EIronMineQuestStage PrevStage = ObservedStage;
    const EIronMineQuestStage CurStage = State.GetStage();
    const bool bAllCleared = IronMineQuest::AreAllMonstersDefeated(State.DefeatedMask);
    const bool bJustBriefed = bInitializedObservedState
        && (PrevStage == EIronMineQuestStage::Locked || PrevStage == EIronMineQuestStage::TalkToNun)
        && CurStage == EIronMineQuestStage::ClearMonsters;
    if (!bInitializedObservedState || ObservedGeneration != State.Generation)
    {
        bInitializedObservedState = true;
        ObservedGeneration = State.Generation;
        ObservedStage = CurStage;
        bObservedAllCleared = bAllCleared;
        bLocalProximityFocusLatched = false;
    }
    else
    {
        ObservedStage = CurStage;
        bObservedAllCleared = bAllCleared;
    }
    if (UWorld* World = GetWorld())
    {
        if (auto* Tracking = World->GetSubsystem<UTaskTrackingSubsystem>())
        {
            if (CurStage == EIronMineQuestStage::ClearMonsters || CurStage == EIronMineQuestStage::ReportToNun)
            {
                const bool bLocalNear = IsLocalPlayerNearIronMine(IronMineQuest::DiscoverRadiusCm + 2000.0f);
                if (Tracking->SelectedTask().IsNone() || (bJustBriefed && bLocalNear))
                {
                    if (Tracking->SelectedTask() != IronMineQuest::TaskId)
                    {
                        Tracking->ToggleTask(IronMineQuest::TaskId);
                    }
                }
            }
            else
            {
                bLocalProximityFocusLatched = false;
                Tracking->ClearSelectedTask(IronMineQuest::TaskId);
            }
        }
    }
}

void UIronMineQuestSubsystem::RequestMonsterAssets()
{
    if (bAssetsReady || MonsterPreload.IsValid()) return;
    UWorld* World = GetWorld();
    if (!World) return;
    const double Now = World->GetTimeSeconds();
    if (Now < NextAssetRetryAt) return;

    TArray<FSoftObjectPath> Paths;
    GatherIMMonsterAssetPaths(Paths);
    if (Paths.IsEmpty())
    {
        bAssetsReady = true;
        return;
    }
    TWeakObjectPtr<UIronMineQuestSubsystem> WeakSelf(this);
    MonsterPreload = UAssetManager::GetStreamableManager().RequestAsyncLoad(
        Paths,
        FStreamableDelegate::CreateLambda([WeakSelf]()
        {
            if (UIronMineQuestSubsystem* Self = WeakSelf.Get())
            {
                Self->OnMonsterAssetsLoaded();
            }
        }),
        FStreamableManager::AsyncLoadHighPriority);
}

void UIronMineQuestSubsystem::OnMonsterAssetsLoaded()
{
    if (FSoftObjectPath(IMHandBrainClassPath).ResolveObject()
        && FSoftObjectPath(IMInfectedDogClassPath).ResolveObject())
    {
        bAssetsReady = true;
        AssetFailures = 0;
    }
    else
    {
        MonsterPreload.Reset();
        ++AssetFailures;
        if (UWorld* World = GetWorld())
        {
            NextAssetRetryAt = World->GetTimeSeconds() + FMath::Min(10.0, 2.0 * AssetFailures);
        }
    }
}

void UIronMineQuestSubsystem::DespawnAllMonsters()
{
    for (auto& Slot : SpawnedSlots)
    {
        if (ACharacter* Monster = Slot.Get())
        {
            UNavigationSystemV1::UnregisterNavigationInvoker(*Monster);
            if (!Monster->IsActorBeingDestroyed()) Monster->Destroy();
        }
        Slot.Reset();
    }
    if (bCompoundNavInvoker && CompoundActor.IsValid())
    {
        UNavigationSystemV1::UnregisterNavigationInvoker(*CompoundActor);
    }
    bCompoundNavInvoker = false;
}

void UIronMineQuestSubsystem::SpawnSlotMonster(int32 SlotIndex)
{
    if (SlotIndex < 0 || SlotIndex >= IronMineQuest::TotalMonsters || !bAssetsReady) return;
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_Client || !CompoundActor.IsValid()) return;

    UClass* MonsterClass = nullptr;
    if (IronMineQuest::IsWitchSlot(SlotIndex))
    {
        MonsterClass = AWitchRebuiltMonster::StaticClass();
    }
    else if (IronMineQuest::IsDogSlot(SlotIndex))
    {
        MonsterClass = Cast<UClass>(FSoftObjectPath(IMInfectedDogClassPath).ResolveObject());
    }
    else
    {
        MonsterClass = Cast<UClass>(FSoftObjectPath(IMHandBrainClassPath).ResolveObject());
    }
    if (!MonsterClass) return;

    const auto* Defaults = MonsterClass->GetDefaultObject<ACharacter>();
    const UCapsuleComponent* Cap = Defaults ? Defaults->GetCapsuleComponent() : nullptr;
    const float HalfHeight = Cap ? Cap->GetScaledCapsuleHalfHeight() : 96.0f;
    const float CapRadius = Cap ? Cap->GetScaledCapsuleRadius() : 42.0f;

    const FIronMineGarrisonSlotDef& Def = IMGarrisonSlots[SlotIndex];
    const FVector NominalWorld = IronMineQuest::LocalToWorld(Def.LocalPos);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(IronMineMonsterSpawnCheck), false);
    auto* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World);

    const FCollisionShape TestCap = FCollisionShape::MakeCapsule(CapRadius + 16.0f, FMath::Max(16.0f, HalfHeight - 6.0f));
    auto TryValidateSpot = [&](double WX, double WY, FVector& OutCenter) -> bool
    {
        const double TerZ = Hills.IsValid() ? Hills->Height(WX, WY) : IronMineQuest::LevelOrigin.Z;
        FHitResult Hit;
        if (!World->LineTraceSingleByChannel(Hit, FVector(WX, WY, TerZ + 450.0), FVector(WX, WY, TerZ - 450.0), ECC_WorldStatic, Query))
            return false;
        if (Hit.bStartPenetrating || Hit.ImpactNormal.Z < 0.84f) return false;
        if (FMath::Abs(Hit.ImpactPoint.Z - TerZ) > 95.0) return false;
        const FVector Candidate(WX, WY, Hit.ImpactPoint.Z + HalfHeight + 6.0);
        if (World->OverlapBlockingTestByChannel(Candidate, FQuat::Identity, ECC_Pawn, TestCap, Query)) return false;
        if (World->OverlapBlockingTestByChannel(Candidate + FVector(0.0, 0.0, 28.0), FQuat::Identity, ECC_Pawn, TestCap, Query)) return false;
        OutCenter = Candidate;
        return true;
    };

    FVector SpawnLoc = NominalWorld;
    bool bFoundClear = false;
    if (Nav)
    {
        FNavLocation NavLoc;
        if (Nav->ProjectPointToNavigation(NominalWorld, NavLoc, FVector(120.0, 120.0, 220.0)))
        {
            bFoundClear = TryValidateSpot(NavLoc.Location.X, NavLoc.Location.Y, SpawnLoc);
        }
    }
    if (!bFoundClear) bFoundClear = TryValidateSpot(NominalWorld.X, NominalWorld.Y, SpawnLoc);
    if (!bFoundClear)
    {
        static const double Radii[] = { 120.0, 220.0, 340.0, 480.0, 620.0 };
        for (double R : Radii)
        {
            for (int32 K = 0; K < 12 && !bFoundClear; ++K)
            {
                const double Ang = (double(K) / 12.0) * 2.0 * PI;
                FVector ValidPt;
                if (TryValidateSpot(NominalWorld.X + R * FMath::Cos(Ang), NominalWorld.Y + R * FMath::Sin(Ang), ValidPt))
                {
                    SpawnLoc = ValidPt;
                    bFoundClear = true;
                }
            }
            if (bFoundClear) break;
        }
        if (!bFoundClear && Hills.IsValid())
        {
            SpawnLoc.Z = Hills->Height(SpawnLoc.X, SpawnLoc.Y) + HalfHeight + 8.0;
        }
    }

    const FTransform SpawnXform(FRotator(0.0f, IronMineQuest::LocalYawToWorld(Def.LocalYawDeg), 0.0f), SpawnLoc);
    ACharacter* Monster = World->SpawnActorDeferred<ACharacter>(
        MonsterClass, SpawnXform, Hills.Get(), nullptr,
        ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn);
    if (!Monster) return;

    if (UClass* AIClass = Cast<UClass>(FSoftObjectPath(IMMonsterAIClassPath).ResolveObject()))
    {
        Monster->AIControllerClass = AIClass;
    }
    Monster->AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;
    Monster->Tags.AddUnique(TagQuestMonster);

    if (auto* Dog = Cast<AInfectedDogMonster>(Monster))
    {
        Dog->LeashRadius = Def.LeashRadiusCm;
        Dog->AggroRadius = 1750.0f;
    }
    else if (auto* Brain = Cast<AHandBrainMonster>(Monster))
    {
        Brain->LeashRadius = Def.LeashRadiusCm;
        Brain->AggroRadius = 1700.0f;
    }
    else if (auto* Witch = Cast<AWitchRebuiltMonster>(Monster))
    {
        Witch->AggroRadius = 1750.0f;
    }

    Monster->FinishSpawning(SpawnXform);
    if (!Monster->GetController()) Monster->SpawnDefaultController();
    if (auto* AI = Cast<AMonsterAIController>(Monster->GetController()))
    {
        if (CompoundActor.IsValid()) AI->SetEncounterArea(CompoundActor.Get());
        AI->WanderRadius = 420.0f;
        AI->GroupAlertRadius = 1800.0f;
    }
    UNavigationSystemV1::RegisterNavigationInvoker(*Monster, 4500.0f, 6000.0f);
    SpawnedSlots[SlotIndex] = Monster;
    UE_LOG(LogTemp, Display, TEXT("IRONMINE_QUEST spawned slot=%d class=%s at=%s"),
        SlotIndex, *MonsterClass->GetName(), *Monster->GetActorLocation().ToCompactString());
}

void UIronMineQuestSubsystem::UpdateAuthorityGarrison()
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_Client || !Hills.IsValid() || !Hills->bReady) return;
    if (auto* Loading = World->GetGameInstance()->GetSubsystem<UTransitLoadingSubsystem>();
        Loading && Loading->IsHoldingGameplayInput())
    {
        return;
    }

    const FIronMineQuestState& State = Hills->GetIronMineQuestState();
    if (State.bRepaired)
    {
        DespawnAllMonsters();
        return;
    }

    if (State.GetStage() < EIronMineQuestStage::ClearMonsters
        && IsAnyPlayerNearIronMine(IronMineQuest::DiscoverRadiusCm))
    {
        Hills->DiscoverIronMineQuest();
    }

    for (int32 Slot = 0; Slot < IronMineQuest::TotalMonsters; ++Slot)
    {
        if (State.DefeatedMask & (1u << Slot))
        {
            if (ACharacter* Stale = SpawnedSlots[Slot].Get())
            {
                UNavigationSystemV1::UnregisterNavigationInvoker(*Stale);
                SpawnedSlots[Slot].Reset();
            }
            continue;
        }
        ACharacter* Monster = SpawnedSlots[Slot].Get();
        if (!Monster) continue;

        const UMonsterCombatComponent* Combat = Monster->FindComponentByClass<UMonsterCombatComponent>();
        if (Combat && Combat->IsDead())
        {
            UNavigationSystemV1::UnregisterNavigationInvoker(*Monster);
            SpawnedSlots[Slot].Reset();
            Hills->MarkIronMineMonsterDefeated(Slot);
        }
    }

    const uint8 MaskNow = Hills->GetIronMineQuestState().DefeatedMask;
    if (IronMineQuest::AreAllMonstersDefeated(MaskNow))
    {
        if (bCompoundNavInvoker && CompoundActor.IsValid())
        {
            UNavigationSystemV1::UnregisterNavigationInvoker(*CompoundActor);
            bCompoundNavInvoker = false;
        }
        return;
    }

    if (!CompoundActor.IsValid())
    {
        DespawnAllMonsters();
        return;
    }

    const bool bShouldEngage = (State.GetStage() == EIronMineQuestStage::ClearMonsters) || IsAnyPlayerNearIronMine(16500.0f);
    if (!bShouldEngage) return;

    RequestMonsterAssets();
    if (!bAssetsReady) return;

    if (!bCompoundNavInvoker)
    {
        UNavigationSystemV1::RegisterNavigationInvoker(*CompoundActor, 5200.0f, 6800.0f);
        bCompoundNavInvoker = true;
    }

    int32 SpawnedThisTick = 0;
    for (int32 Slot = 0; Slot < IronMineQuest::TotalMonsters && SpawnedThisTick < 2; ++Slot)
    {
        if (MaskNow & (1u << Slot)) continue;
        if (SpawnedSlots[Slot].IsValid()) continue;
        SpawnSlotMonster(Slot);
        ++SpawnedThisTick;
    }
}

bool UIronMineQuestSubsystem::IsAnyPlayerNearIronMine(float RadiusCm) const
{
    UWorld* World = GetWorld();
    if (!World) return false;
    const double R2 = FMath::Square(double(RadiusCm));
    for (auto It = World->GetPlayerControllerIterator(); It; ++It)
    {
        if (const APlayerController* PC = It->Get())
        {
            if (const APawn* Pawn = PC->GetPawn())
            {
                if (FVector::DistSquared2D(Pawn->GetActorLocation(), IronMineQuest::CompoundCenter) <= R2)
                    return true;
            }
        }
    }
    return false;
}

bool UIronMineQuestSubsystem::IsLocalPlayerNearIronMine(float RadiusCm) const
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_DedicatedServer) return false;
    const double R2 = FMath::Square(double(RadiusCm));
    for (auto It = World->GetPlayerControllerIterator(); It; ++It)
    {
        if (const APlayerController* PC = It->Get(); PC && PC->IsLocalController())
        {
            if (const APawn* Pawn = PC->GetPawn())
            {
                if (FVector::DistSquared2D(Pawn->GetActorLocation(), IronMineQuest::CompoundCenter) <= R2)
                    return true;
            }
        }
    }
    return false;
}

bool UIronMineQuestSubsystem::IsLocalPlayerNearVillage(float RadiusCm) const
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->GetVillageSite().bPlaced) return false;
    const FVector Center = Hills->GetVillageSite().Ground;
    const double R2 = FMath::Square(double(RadiusCm));
    for (auto It = World->GetPlayerControllerIterator(); It; ++It)
    {
        if (const APlayerController* PC = It->Get(); PC && PC->IsLocalController())
        {
            if (const APawn* Pawn = PC->GetPawn())
            {
                if (FVector::DistSquared2D(Pawn->GetActorLocation(), Center) <= R2)
                    return true;
            }
        }
    }
    return false;
}

void UIronMineQuestSubsystem::TickLocalProximityFocus()
{
    if (!Hills.IsValid()) return;
    const FIronMineQuestState& State = Hills->GetIronMineQuestState();
    if (State.GetStage() != EIronMineQuestStage::ClearMonsters)
    {
        bLocalProximityFocusLatched = false;
        return;
    }
    if (!bLocalProximityFocusLatched && IsLocalPlayerNearIronMine(8500.0f))
    {
        bLocalProximityFocusLatched = true;
        if (auto* Tracking = GetWorld()->GetSubsystem<UTaskTrackingSubsystem>();
            Tracking && Tracking->SelectedTask().IsNone())
        {
            Tracking->ToggleTask(IronMineQuest::TaskId);
        }
    }
}

void UIronMineQuestSubsystem::Tick(float DeltaTime)
{
    UWorld* World = GetWorld();
    if (!World) return;
    const double Now = World->GetTimeSeconds();
    if (Now < NextTickAt) return;
    NextTickAt = Now + 0.35;

    ResolveWorldActors();
    if (!Hills.IsValid() || !Hills->bReady) return;

    const FIronMineQuestState& State = Hills->GetIronMineQuestState();
    if (State.bRepaired && (MonsterPreload.IsValid() || bAssetsReady))
    {
        if (MonsterPreload.IsValid())
        {
            MonsterPreload->CancelHandle();
            MonsterPreload.Reset();
        }
        bAssetsReady = false;
    }
    if (CompoundActor.IsValid())
    {
        ApplyCompoundState(State.bRepaired);
    }
    else if (AditMistVFX.IsValid())
    {
        DestroyAditMistVFX();
    }

    if (World->GetNetMode() != NM_Client)
    {
        UpdateAuthorityGarrison();
    }
    TickLocalProximityFocus();
}

void UIronMineQuestSubsystem::AppendTrackedTasks(const APawn* Viewer, TArray<FTrackedTaskView>& Out)
{
    AppendQuestView(Viewer, Out, ETaskViewPurpose::Tracker);
}

void UIronMineQuestSubsystem::AppendJournalTasks(const APawn* Viewer, TArray<FTrackedTaskView>& Out)
{
    AppendQuestView(Viewer, Out, ETaskViewPurpose::Journal);
}

void UIronMineQuestSubsystem::AppendQuestView(const APawn* Viewer, TArray<FTrackedTaskView>& Out, ETaskViewPurpose Purpose)
{
    if (!IsValid(Viewer) || !Hills.IsValid()) return;
    const FIronMineQuestState& State = Hills->GetIronMineQuestState();
    const EIronMineQuestStage Stage = State.GetStage();
    const bool bEarlyReport = Hills->CanReportEarlyIronMine();
    if (Stage == EIronMineQuestStage::Locked && !bEarlyReport) return;

    const bool bJournal = (Purpose == ETaskViewPurpose::Journal);
    if (!bJournal && Stage == EIronMineQuestStage::Completed) return;

    const int32 Witches = IronMineQuest::WitchesDefeated(State.DefeatedMask);
    const int32 Dogs = IronMineQuest::DogsDefeated(State.DefeatedMask);
    const int32 Brain = IronMineQuest::HandBrainDefeated(State.DefeatedMask);
    const int32 Total = IronMineQuest::TotalDefeated(State.DefeatedMask);

    auto& Task = Out.AddDefaulted_GetRef();
    Task.Id = IronMineQuest::TaskId;
    Task.InstanceId = FString::Printf(TEXT("%s/%u"),
        Hills->WorldId.IsValid() ? *Hills->WorldId.ToString() : TEXT("ironmine"), State.Generation);
    Task.Title = INVTEXT("重夺赤岭铁矿场");
    Task.Area = bEarlyReport
        ? (bJournal ? INVTEXT("村庄教堂 · 汇报铁矿场已清理") : INVTEXT("村庄教堂"))
        : (bJournal ? INVTEXT("村庄委托 · 赤岭铁矿场") : INVTEXT("赤岭铁矿场"));
    Task.Priority = 73;
    Task.State = (Stage == EIronMineQuestStage::Completed)
        ? ETrackedTaskState::Completed : ETrackedTaskState::InProgress;

    if (bEarlyReport)
    {
        Task.Stage = INVTEXT("回村告知教堂修女");
        Task.Hint = INVTEXT("你已提前清除赤岭铁矿场的全部怪物，返回村庄与教堂修女对话选择「我已经清理了铁矿场」即可直接完成并修复铁矿场。");
        auto& Obj = Task.Objectives.AddDefaulted_GetRef();
        Obj.Id = TEXT("report.early");
        Obj.Text = INVTEXT("回村向教堂修女说明「我已经清理了铁矿场」");
        Obj.State = ETrackedObjectiveState::Active;
        return;
    }

    switch (Stage)
    {
    case EIronMineQuestStage::TalkToNun:
        Task.Stage = INVTEXT("第二步 · 找修女了解情况");
        Task.Hint = INVTEXT("前往村内教堂与修女交谈，进入「了解情报 → 重夺赤岭铁矿场」了解西部峡谷铁矿场的变故。");
        break;
    case EIronMineQuestStage::ClearMonsters:
        Task.Stage = FText::Format(INVTEXT("第三步 · 清除铁矿场怪物 ({0}/{1})"), Total, IronMineQuest::TotalMonsters);
        Task.Hint = INVTEXT("沿西林道岔路向西北前往赤岭铁矿场（M 键地图已标记），清除盘踞其中的 2 只巫婆、4 只感染犬与 1 只手脑。");
        break;
    case EIronMineQuestStage::ReportToNun:
        Task.Stage = INVTEXT("第四步 · 回修女处汇报");
        Task.Hint = INVTEXT("铁矿场怪物已全部清除。返回村内教堂向修女汇报，即可修复赤岭铁矿场并开启每日铁矿补给与深层富矿面。");
        break;
    case EIronMineQuestStage::Completed:
        Task.Stage = INVTEXT("已完成 · 铁矿场已恢复");
        Task.Hint = INVTEXT("赤岭铁矿场已恢复运转，深层铁矿脉已开放开采，运矿马车每日将为所有玩家送来生铁矿。");
        break;
    default:
        break;
    }

    const bool bDiscoveredMidway = (Stage >= EIronMineQuestStage::ClearMonsters) && !Hills->IsVillageWallRepaired();
    if (bDiscoveredMidway)
    {
        auto& Obj = Task.Objectives.AddDefaulted_GetRef();
        Obj.Id = TEXT("discover.ironmine");
        Obj.Text = INVTEXT("探索并发现破败的赤岭铁矿场");
        Obj.State = ETrackedObjectiveState::Completed;
    }
    else
    {
        {
            auto& Obj = Task.Objectives.AddDefaulted_GetRef();
            Obj.Id = TEXT("accept");
            Obj.Text = INVTEXT("修复村庄城墙，接取「重夺赤岭铁矿场」任务");
            Obj.State = ETrackedObjectiveState::Completed;
        }
        {
            auto& Obj = Task.Objectives.AddDefaulted_GetRef();
            Obj.Id = TEXT("briefing");
            Obj.Text = INVTEXT("与教堂修女对话，了解铁矿场情况");
            Obj.State = (Stage > EIronMineQuestStage::TalkToNun)
                ? ETrackedObjectiveState::Completed : ETrackedObjectiveState::Active;
        }
    }
    if (Stage >= EIronMineQuestStage::ClearMonsters)
    {
        const bool bCleared = Stage >= EIronMineQuestStage::ReportToNun;
        auto AddKillRow = [&](FName Id, const FText& Label, int32 Cur, int32 Max)
        {
            auto& Obj = Task.Objectives.AddDefaulted_GetRef();
            Obj.Id = Id;
            Obj.Text = Label;
            Obj.Current = Cur;
            Obj.Target = Max;
            Obj.State = (bCleared || Cur >= Max) ? ETrackedObjectiveState::Completed : ETrackedObjectiveState::Active;
        };
        AddKillRow(TEXT("clear.witches"), INVTEXT("清除铁矿场的巫婆"), Witches, IronMineQuest::WitchCount);
        AddKillRow(TEXT("clear.dogs"), INVTEXT("清除铁矿场的感染犬"), Dogs, IronMineQuest::DogCount);
        AddKillRow(TEXT("clear.handbrain"), INVTEXT("清除铁矿场的手脑"), Brain, IronMineQuest::HandBrainCount);
    }
    if (Stage >= EIronMineQuestStage::ReportToNun)
    {
        auto& Obj = Task.Objectives.AddDefaulted_GetRef();
        Obj.Id = TEXT("report");
        Obj.Text = INVTEXT("回教堂向修女汇报并恢复铁矿场");
        Obj.State = (Stage == EIronMineQuestStage::Completed)
            ? ETrackedObjectiveState::Completed : ETrackedObjectiveState::Active;
    }
}

bool UIronMineQuestSubsystem::ReadJournalDetails(const APawn* Viewer, const FTrackedTaskView& Task, FTaskJournalDetails& Out) const
{
    if (!IsValid(Viewer) || Task.Id != IronMineQuest::TaskId || !Hills.IsValid()) return false;

    const FIronMineQuestState& State = Hills->GetIronMineQuestState();
    const EIronMineQuestStage Stage = State.GetStage();
    const int32 Witches = IronMineQuest::WitchesDefeated(State.DefeatedMask);
    const int32 Dogs = IronMineQuest::DogsDefeated(State.DefeatedMask);
    const int32 Brain = IronMineQuest::HandBrainDefeated(State.DefeatedMask);

    Out.Introduction = INVTEXT("赤岭铁矿场：沿主路西林道岔路向西北深入峡谷尽头，便可见昔日为村庄锻炉供铁的赤岭铁矿场。如今矿井井架倾塌、铁轨扭曲、碎矿棚荒废，已被 2 只巫婆、4 只感染犬与 1 只手脑盘踞。外围露天铁矿脉虽仍可冒死开采，唯有清剿全部魔物并回教堂汇报，方能重立井架、打通矿道并恢复每日运铁马车。");
    Out.Reward = INVTEXT("永久恢复赤岭铁矿场（立井井架、矿洞口与窄轨矿车网、碎矿棚、两层工人宿舍、大门牌坊与夜间照明），外围与北崖全部 14 处富铁矿脉开放采集，每日运矿马车自动为所有玩家个人主仓库提供生铁矿，并解锁修女「外围据点」四线纯灵魂升级。");

    auto PushStep = [&](FName Id, const FText& Text, const FText& Hint, ETrackedObjectiveState StepState, int32 Cur = 0, int32 Max = 0)
    {
        auto& Row = Out.Steps.AddDefaulted_GetRef();
        Row.Id = Id;
        Row.Text = Text;
        Row.Hint = Hint;
        Row.State = StepState;
        Row.Current = Cur;
        Row.Target = Max;
    };

    if (Hills->CanReportEarlyIronMine())
    {
        PushStep(TEXT("early.cleared"), INVTEXT("1. 已提前清除赤岭铁矿场的全部怪物"),
            INVTEXT("2 只巫婆、4 只感染犬与 1 头手脑均已肃清。"),
            ETrackedObjectiveState::Completed, IronMineQuest::TotalMonsters, IronMineQuest::TotalMonsters);
        PushStep(TEXT("early.report"), INVTEXT("2. 回村向教堂修女说明「我已经清理了铁矿场」"),
            INVTEXT("在修女对话中选择「我已经清理了铁矿场」即可直接完成任务并恢复赤岭铁矿场。"),
            ETrackedObjectiveState::Active);
        return true;
    }

    const bool bInClear = (Stage == EIronMineQuestStage::ClearMonsters);
    const bool bCleared = (Stage >= EIronMineQuestStage::ReportToNun);
    PushStep(TEXT("clear.witches"), INVTEXT("清除铁矿场的巫婆"), INVTEXT("注意躲避巫婆的剧毒投掷与远程法术。"),
        bCleared || Witches >= IronMineQuest::WitchCount ? ETrackedObjectiveState::Completed : bInClear ? ETrackedObjectiveState::Active : ETrackedObjectiveState::Pending,
        Witches, IronMineQuest::WitchCount);
    PushStep(TEXT("clear.dogs"), INVTEXT("清除铁矿场的感染犬"), INVTEXT("利用碎矿棚与轨道岩台拉开距离。"),
        bCleared || Dogs >= IronMineQuest::DogCount ? ETrackedObjectiveState::Completed : bInClear ? ETrackedObjectiveState::Active : ETrackedObjectiveState::Pending,
        Dogs, IronMineQuest::DogCount);
    PushStep(TEXT("clear.handbrain"), INVTEXT("清除铁矿场的手脑"), INVTEXT("手脑盘踞在铁矿场中心广场，咆哮吟唱时口部为弱点。"),
        bCleared || Brain >= IronMineQuest::HandBrainCount ? ETrackedObjectiveState::Completed : bInClear ? ETrackedObjectiveState::Active : ETrackedObjectiveState::Pending,
        Brain, IronMineQuest::HandBrainCount);
    PushStep(TEXT("report"), INVTEXT("清除完毕后回教堂向修女汇报，恢复赤岭铁矿场"),
        INVTEXT("与教堂修女汇报即可重建赤岭铁矿场、开放深层铁矿脉并恢复每日铁矿补给。"),
        Stage == EIronMineQuestStage::Completed ? ETrackedObjectiveState::Completed
            : Stage == EIronMineQuestStage::ReportToNun ? ETrackedObjectiveState::Active : ETrackedObjectiveState::Pending);
    return true;
}
