#include "HillsTavernSite.h"
#include "VillageDistantGlow.h"
#include "ForestVillageRelief.h"
#include "ForestVillageRegion.h"

#include "HillsTavernInterior.h"
#include "HillsTavernCookingStation.h"
#include "HillsTavernAudio.h"
#include "TavernMirrorReflection.h"
#include "SmithSignMotion.h"
#include "VillageInteriorLighting.h"
#include "HillsWindmill.h"
#include "VillageShopTorches.h"
#include "VillageChimneySmoke.h"
#include "TemperateHillsStreamingPrivate.h"
#include "AI/NavigationSystemBase.h"
#include "../NPC/VillageTavernBard.h"
#include "../NPC/VillageTavernChef.h"
#include "../NPC/VillageTavernKeeper.h"
#include "../Building/ColdSteelDoor.h"
#include "../Building/BuildingDaylight.h"
#include "Components/ChildActorComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Engine/Level.h"
#include "VillageExteriorDetail.h"
#include "VillageCanopyDetail.h"
#include "PCGComponent.h"
#include "Engine/LevelStreamingDynamic.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"

namespace
{
static int32 GTavernFloorLightCulling = 1;
static FAutoConsoleVariableRef CVarTavernFloorLightCulling(
    TEXT("fps.Tavern.FloorLightCulling"),
    GTavernFloorLightCulling,
    TEXT("1 = dynamically cull off-floor & outdoor-occluded Tavern interior point lights + off-floor Bard Grooms (default), 0 = keep all 32 lights always on."),
    ECVF_Default);

static int32 GTavernPerfLightOpt = 1;
static FAutoConsoleVariableRef CVarTavernPerfLightOpt(
    TEXT("fps.Tavern.PerfLightOpt"),
    GTavernPerfLightOpt,
    TEXT("1 = tighten Tavern room/floor light radii & disable redundant GI/Reflections on small candles and bounce fills (default), 0 = legacy radii."),
    ECVF_Default);

static int32 GTavernIndoorPropPerf = 1;
static FAutoConsoleVariableRef CVarTavernIndoorPropPerf(
    TEXT("fps.Tavern.IndoorPropPerf"),
    GTavernIndoorPropPerf,
    TEXT("1 = disable redundant VSM shadows, RT BLAS, and Lumen DF on enclosed Tavern PolishV2 indoor furniture while preserving shell/roof/floors (default), 0 = legacy."),
    ECVF_Default);

static int32 GTavernPauseSkyCaptureIndoors = 1;
static FAutoConsoleVariableRef CVarTavernPauseSkyCaptureIndoors(
    TEXT("fps.Tavern.PauseSkyCaptureIndoors"),
    GTavernPauseSkyCaptureIndoors,
    TEXT("1 = pause per-frame RealTimeSkyCapture (~3.1 ms GPU Compute) while local camera is strictly inside the enclosed Tavern with 12 s periodic RecaptureSky refresh (default), 0 = keep capturing every frame."),
    ECVF_Default);

static int32 GTavernSuppressExteriorShadowsIndoors = 1;
static FAutoConsoleVariableRef CVarTavernSuppressExteriorShadowsIndoors(
    TEXT("fps.Tavern.SuppressExteriorShadowsIndoors"),
    GTavernSuppressExteriorShadowsIndoors,
    TEXT("1 = suppress distant exterior road-lamp & searchlight VSM shadows while local camera is strictly inside the enclosed Tavern shell (zero exterior look change; restores immediately on exit), 0 = legacy."),
    ECVF_Default);

// Per-world local-client state so multiple PIE worlds never collide.
static TMap<TWeakObjectPtr<const UWorld>, bool> GTavernStrictlyInsideByWorld;

static bool IsTavernManagedLightComp(const UPointLightComponent* Lamp)
{
    return IsValid(Lamp)
        && (Lamp->ComponentHasTag(TEXT("VillageTavern.CounterPendant"))
            || Lamp->ComponentHasTag(TEXT("VillageTavern.InnLight")));
}
}

UHillsTavernSite::UHillsTavernSite()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.TickInterval = 0.15f;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.bAllowTickOnDedicatedServer = false;
}

bool UHillsTavernSite::IsLocalViewerStrictlyInsideTavern(const UWorld* World)
{
    if (GTavernSuppressExteriorShadowsIndoors == 0 || !World || World->GetNetMode() == NM_DedicatedServer)
    {
        return false;
    }
    const bool* Found = GTavernStrictlyInsideByWorld.Find(TWeakObjectPtr<const UWorld>(World));
    return Found && *Found;
}

void ATemperateHillsWorld::BindStreamedVillageBuildings()
{
    ULevelStreamingDynamic* Stream = Streaming ? Streaming->VillageLevel.Get() : nullptr;
    ULevel* Level = Stream ? Stream->GetLoadedLevel() : nullptr;
    StreamedTavern.Reset();
    StreamedWindmill.Reset();
    StreamedBakery.Reset();
    StreamedGunshop.Reset();
    if (!Level) return;
    if (IsForestVillage() && Streaming->ForestRegion.IsValid())
        ForestVillageRelief::FitLevelDressing(*Level,*Streaming->ForestRegion.Get());
    UVillageExteriorDetail::BindLevel(*Level);
    if (GetNetMode() != NM_DedicatedServer && !PCGLayers.IsEmpty())
        UVillageCanopyDetail::For(*this)->SetForest(PCGLayers[0]);
    AActor* Tavern = nullptr;
    const bool bLocalSigns = GetNetMode() != NM_DedicatedServer;
    for (AActor* Actor : Level->Actors)
    {
        if (!IsValid(Actor)) continue;
        if (bLocalSigns && Actor->GetClass() == AActor::StaticClass())
        {
            TInlineComponentArray<UPointLightComponent*> StaticLights(Actor);
            for (UPointLightComponent* Light : StaticLights)
                if (Light->VolumetricScatteringIntensity > 0.f)
                    UVillageInteriorLighting::ApplyVolumetricBudget(Light);
        }
        if (bLocalSigns && Actor->ActorHasTag(TEXT("VillageShop.HangingSign")))
            USmithSignMotion::BindToAssembly(*Actor);
        if (Actor->ActorHasTag(TEXT("VillageWindmill.Site"))) StreamedWindmill = Cast<AHillsWindmill>(Actor);
        else if (Actor->ActorHasTag(TEXT("VillageTavern.Site"))) Tavern = Actor;
        else if (Actor->ActorHasTag(TEXT("VillageBakery.Site"))) StreamedBakery = Actor;
        else if (Actor->ActorHasTag(TEXT("VillageGunshop.Site"))) StreamedGunshop = Actor;
        else if (Actor->ActorHasTag(TEXT("VillageTailorShop.Site"))) StreamedTailorShop = Actor;
    }
    StreamedTavern = Tavern;
    RefreshVillageStreetLighting();
    if (AHillsWindmill* Windmill = StreamedWindmill.Get())
        Windmill->ApplyRepairState(IsWindmillRepaired());
    OnRep_VillageBakery();
    OnRep_VillageGunshop();
    OnRep_VillageTailorShop();
    if (Tavern)
    {
        UHillsTavernSite* Site = Tavern->FindComponentByClass<UHillsTavernSite>();
        if (!Site)
        {
            Site = NewObject<UHillsTavernSite>(Tavern);
            Tavern->AddInstanceComponent(Site);
            Site->RegisterComponent();
        }
        Site->Bind(*this);
    }
    if (VillageDistantGlow) VillageDistantGlow->RequestAnchorRefresh();
}

void UHillsTavernSite::Bind(ATemperateHillsWorld& WorldOwner)
{
    if (Hills.Get() != &WorldOwner)
    {
        if (Hills.IsValid())
        {
            Hills->OnTavernRepairChanged.RemoveAll(this);
            if (Hills->TavernAreaOccupied.IsBoundToObject(this)) Hills->TavernAreaOccupied.Unbind();
        }
        Hills = &WorldOwner;
        for (AActor* Actor : GetOwner()->GetLevel()->Actors)
            if (IsValid(Actor) && Actor->ActorHasTag(TEXT("VillageTavern.Vision")))
                InteriorVision = Cast<ABuildingDaylight>(Actor);
        WorldOwner.OnTavernRepairChanged.AddUObject(this,&UHillsTavernSite::Refresh);
        if (WorldOwner.HasAuthority())
            WorldOwner.TavernAreaOccupied.BindUObject(this,&UHillsTavernSite::RepairAreaOccupied);
        if (GetOwner()->GetNetMode() != NM_DedicatedServer && !TavernAudio.IsValid())
        {
            UHillsTavernAudioComponent* Audio = GetOwner()->FindComponentByClass<UHillsTavernAudioComponent>();
            if (!Audio)
            {
                Audio = NewObject<UHillsTavernAudioComponent>(GetOwner());
                GetOwner()->AddInstanceComponent(Audio);
                Audio->RegisterComponent();
            }
            TavernAudio = Audio;
        }
        if (GetOwner()->GetNetMode() != NM_DedicatedServer && !MirrorReflection.IsValid())
        {
            UTavernMirrorReflectionComponent* Mirror = GetOwner()->FindComponentByClass<UTavernMirrorReflectionComponent>();
            if (!Mirror)
            {
                Mirror = NewObject<UTavernMirrorReflectionComponent>(GetOwner());
                GetOwner()->AddInstanceComponent(Mirror);
                Mirror->RegisterComponent();
            }
            MirrorReflection = Mirror;
        }
    }
    if (UHillsTavernAudioComponent* Audio = TavernAudio.Get())
    {
        Audio->SetContext(Hills.Get(), InteriorVision.Get(), Hills->IsTavernRepaired());
    }
    if (UTavernMirrorReflectionComponent* Mirror = MirrorReflection.Get())
    {
        Mirror->SetRepairedState(Hills->IsTavernRepaired());
    }
    Refresh();
}

bool UHillsTavernSite::RepairAreaOccupied() const
{
    // Also cover the roof and eaves that will be replaced. A character standing
    // on the ridge has its capsule bottom slightly above the mesh.
    const AActor* Shell = GetOwner();
    const FTransform& Frame = Shell->GetActorTransform();
    FBox Footprint(FVector(-670.,-450.,-10.),FVector(670.,450.,670.));
    TInlineComponentArray<UStaticMeshComponent*> Parts(Shell);
    for (const UStaticMeshComponent* Part : Parts)
    {
        if (Part->ComponentHasTag(TEXT("VillageTavern.NoCollision"))) continue;
        if (Part->ComponentHasTag(TEXT("VillageTavern.Ruined")) || Part->ComponentHasTag(TEXT("VillageTavern.Repaired")))
            Footprint += Part->CalcBounds(Part->GetComponentTransform().GetRelativeTransform(Frame)).GetBox();
    }
    Footprint.Max.Z += 4.;
    return GetWorld()->OverlapAnyTestByObjectType(Frame.TransformPosition(Footprint.GetCenter()),Frame.GetRotation(),
        FCollisionObjectQueryParams(ECC_Pawn),FCollisionShape::MakeBox(Footprint.GetExtent() * Frame.GetScale3D().GetAbs()),
        FCollisionQueryParams(SCENE_QUERY_STAT(VillageTavernRepair),false,Shell));
}

void UHillsTavernSite::Refresh()
{
    if (!Hills.IsValid()) return;
    const bool bRepaired = Hills->IsTavernRepaired();
    if (UHillsTavernAudioComponent* Audio = TavernAudio.Get())
    {
        Audio->SetContext(Hills.Get(), InteriorVision.Get(), bRepaired);
    }
    if (UTavernMirrorReflectionComponent* Mirror = MirrorReflection.Get())
    {
        Mirror->SetRepairedState(bRepaired);
    }
    if (Hills->HasAuthority())
    {
        UpdateKeeper(bRepaired);
        UpdateBard(bRepaired);
        UpdateChef(bRepaired);
        UpdateCookingStation(bRepaired);
    }
    if (Furnishings.IsValid() && bShowingRepaired == bRepaired) return;
    if (InteriorVision.IsValid())
        InteriorVision->RoomMaximum.Z = bRepaired ? 952. : 320.;
    if (Hills->HasAuthority()) UpdateRoomDoors(bRepaired);

    AActor* Shell = GetOwner();
    TInlineComponentArray<UStaticMeshComponent*> Parts(Shell);
    for (UStaticMeshComponent* Part : Parts)
    {
        const bool bRuin = Part->ComponentHasTag(TEXT("VillageTavern.Ruined"));
        if (!bRuin && !Part->ComponentHasTag(TEXT("VillageTavern.Repaired"))) continue;
        const bool bPresent = bRuin != bRepaired;
        Part->SetVisibility(bPresent);
        Part->SetHiddenInGame(!bPresent);
        const bool bSolid = bPresent && !Part->ComponentHasTag(TEXT("VillageTavern.NoCollision"));
        const auto Collision = bSolid ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision;
        if (Part->GetCollisionEnabled() != Collision)
        {
            Part->SetCollisionEnabled(Collision);
            // ISM physics creation/destruction already updates its cached navigation
            // relevance, so the primitive's change notification can skip the octree.
            if (Hills->HasAuthority() && Part->CanEverAffectNavigation())
                FNavigationSystem::UpdateComponentData(*Part);
        }
    }

    if (Shell->GetNetMode() != NM_DedicatedServer)
    {
        if (bRepaired && GTavernIndoorPropPerf != 0)
        {
            ApplyIndoorPropPerf(*Shell);
        }
        TInlineComponentArray<UPointLightComponent*> Lamps(Shell);
        for (UPointLightComponent* Lamp : Lamps)
        {
            if (IsTavernManagedLightComp(Lamp))
            {
                if (bRepaired) UVillageInteriorLighting::ApplyAppearance(Lamp);
                Lamp->SetVisibility(bRepaired);
                Lamp->SetHiddenInGame(!bRepaired);
            }
        }
    }

    VillageShopTorches::Apply(*Shell,VillageShopTorches::EShop::Tavern,bRepaired);
    VillageChimneySmoke::Apply(*Shell,bRepaired);
    if (Furnishings.IsValid()) Furnishings->Destroy();
    FActorSpawnParameters Spawn;
    Spawn.Owner = Shell;
    Spawn.OverrideLevel = Shell->GetLevel();
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    AActor* Interior = GetWorld()->SpawnActor<AActor>(AActor::StaticClass(),Shell->GetActorTransform(),Spawn);
    if (!Interior) return;
    USceneComponent* RoomRoot = NewObject<USceneComponent>(Interior,TEXT("TavernFloor"));
    RoomRoot->SetMobility(EComponentMobility::Static);
    Interior->SetRootComponent(RoomRoot);
    Interior->AddInstanceComponent(RoomRoot);
    RoomRoot->SetupAttachment(Shell->GetRootComponent());
    RoomRoot->SetRelativeTransform(FTransform::Identity);
    RoomRoot->RegisterComponent();
    Interior->Tags.Add(TEXT("VillageTavern.Interior"));
    Furnishings = Interior;
    bShowingRepaired = bRepaired;
    FHillsTavernInterior::Populate(*Interior,*RoomRoot,bRepaired);

    if (Shell->GetNetMode() != NM_DedicatedServer)
    {
        ManagedLights.Reset();
        LastFurnishingsComponentCount = -1;
        SetComponentTickEnabled(bRepaired);
        if (bRepaired)
        {
            RebuildManagedLights();
            UpdateFloorLightCulling();
        }
    }
}

void UHillsTavernSite::ApplyIndoorPropPerf(AActor& Shell)
{
    TInlineComponentArray<UStaticMeshComponent*> Parts(&Shell);
    for (UStaticMeshComponent* Part : Parts)
    {
        if (!IsValid(Part)) continue;
        const bool bIsV2IndoorProp = Part->ComponentHasTag(TEXT("VillageTavern.PolishV2"));
        const bool bIsDecorNoCol = Part->ComponentHasTag(TEXT("VillageTavern.NoCollision"))
            && !Part->ComponentHasTag(TEXT("VillageTavern.NativeRoomWall"));
        if (!bIsV2IndoorProp && !bIsDecorNoCol)
        {
            // Keep static architectural casters pinned in VSM static cache so Tavern geometry avoids spurious page rebuilds.
            const bool bIsHangingSign = Part->ComponentHasTag(TEXT("VillageShop.SignLinks"))
                || Part->ComponentHasTag(TEXT("VillageShop.SignBoard"));
            if (!bIsHangingSign && Part->CastShadow && Part->Mobility == EComponentMobility::Static
                && Part->ShadowCacheInvalidationBehavior != EShadowCacheInvalidationBehavior::Rigid)
            {
                Part->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Rigid;
                Part->MarkRenderStateDirty();
            }
            // Keep Tavern hanging sign and non-Nanite exterior doorway/window joinery locked to LOD0 so nothing
            // around the Tavern doorway snaps into low-poly while visible to the player.
            if (UStaticMesh* Mesh = Part->GetStaticMesh())
            {
                const FName MeshName = Mesh->GetFName();
                if (bIsHangingSign
                    || MeshName == TEXT("SM_SmithSignBracketR2")
                    || MeshName == TEXT("SM_SmithSignBoardR2")
                    || MeshName == TEXT("SM_SmithSignLinksR2")
                    || MeshName == TEXT("SM_TavernSign")
                    || MeshName == TEXT("SM_InnWindowFrame_JoineryR4")
                    || MeshName == TEXT("SM_TavernChimneyFlashing"))
                {
                    Part->SetForcedLodModel(1);
                }
            }
            continue;
        }

        // Enclosed indoor furniture & decorative clutter: all tavern interior lights are NoShadow,
        // while outer stone facade, roof, floors, and partitions keep full Shadows + RT + Lumen DF.
        Part->SetCastShadow(false);
        Part->SetVisibleInRayTracing(false);
        Part->bAffectDistanceFieldLighting = false;
        Part->SetReceivesDecals(false);

        if (auto* ISM = Cast<UInstancedStaticMeshComponent>(Part))
        {
            const int32 MaxCull = bIsDecorNoCol ? 2200 : 3200;
            if (ISM->InstanceEndCullDistance <= 0 || ISM->InstanceEndCullDistance > MaxCull)
            {
                ISM->SetCullDistances(MaxCull - 500, MaxCull);
            }
        }
        else
        {
            const float MaxDraw = bIsDecorNoCol ? 2200.f : 3200.f;
            if (Part->LDMaxDrawDistance <= 0.f || Part->LDMaxDrawDistance > MaxDraw)
            {
                Part->LDMaxDrawDistance = MaxDraw;
            }
        }
    }
}

void UHillsTavernSite::RebuildManagedLights()
{
    ManagedLights.Reset();
    AActor* Shell = GetOwner();
    if (!IsValid(Shell) || Shell->GetNetMode() == NM_DedicatedServer) return;

    const FTransform InvShell = Shell->GetActorTransform().Inverse();
    const bool bOpt = (GTavernPerfLightOpt != 0);

    auto RegisterLamp = [&](UPointLightComponent* Lamp, bool bIsRuntime)
    {
        if (!IsValid(Lamp)) return;
        const FVector Local = InvShell.TransformPosition(Lamp->GetComponentLocation());
        const uint8 Floor = (Local.Z < 310.0) ? 0 : ((Local.Z < 625.0) ? 1 : 2);
        const bool bNoIES = Lamp->ComponentHasTag(TEXT("VillageInterior.NoIES"));
        const bool bBounceFill = bNoIES && Lamp->SourceRadius >= 70.f;
        const bool bSmallCandle = bNoIES && !bBounceFill && Lamp->SourceRadius <= 22.f && Lamp->AttenuationRadius <= 650.f;
        const bool b2FGuestRoom = (Floor == 1) && !bBounceFill && FMath::Abs(Local.Y - 200.0) > 150.0;
        const bool bStairwell = (Local.X < -340.0);
        const bool bWindowAnchor =
            (Floor == 0 && !bIsRuntime && !bBounceFill && Local.X > -160.0 && Local.X < 60.0 && Local.Y < 260.0) // 1F Taproom chandeliers
            || (Floor == 1 && !bBounceFill && !b2FGuestRoom && Local.X > -220.0 && Local.X < 280.0)               // 2F corridor
            || (Floor == 2 && !bBounceFill && Local.X > 120.0 && Local.Y < 80.0);                                 // 3F parlour chandelier

        if (bOpt)
        {
            float MaxR = Lamp->AttenuationRadius;
            float MaxDraw = Lamp->MaxDrawDistance;
            if (bSmallCandle)
            {
                MaxR = FMath::Min(MaxR, bIsRuntime ? 360.f : 420.f);
                MaxDraw = (MaxDraw <= 0.f) ? 1400.f : FMath::Min(MaxDraw, 1400.f);
                Lamp->bAffectGlobalIllumination = false;
                Lamp->bAffectReflection = false;
                Lamp->bAffectTranslucentLighting = false;
                Lamp->SetIndirectLightingIntensity(0.f);
            }
            else if (bBounceFill)
            {
                MaxR = FMath::Min(MaxR, Floor == 1 ? 640.f : 720.f);
                MaxDraw = (MaxDraw <= 0.f) ? 1900.f : FMath::Min(MaxDraw, 1900.f);
                Lamp->bAffectReflection = false;
                // Diffuse fill lights already approximate bounce; disabling secondary GI & translucency cuts Lumen + Hair transmittance cost.
                Lamp->bAffectGlobalIllumination = false;
                Lamp->bAffectTranslucentLighting = false;
                Lamp->SetIndirectLightingIntensity(0.f);
            }
            else if (b2FGuestRoom)
            {
                // 4x3.5m enclosed guest rooms do not need 7.8m spheres bleeding through 2 floors and 3 masonry walls.
                MaxR = FMath::Min(MaxR, 560.f);
                MaxDraw = (MaxDraw <= 0.f) ? 1700.f : FMath::Min(MaxDraw, 1700.f);
                Lamp->bAffectTranslucentLighting = false;
            }
            else if (Floor == 0)
            {
                MaxR = FMath::Min(MaxR, bIsRuntime ? 520.f : 680.f);
                MaxDraw = (MaxDraw <= 0.f) ? 2000.f : FMath::Min(MaxDraw, 2000.f);
                // Keep direct specular & GI on 1F key pendants, but disable secondary translucent-light
                // overlap on diffuse room lights outside the immediate bar counter so HairStrands/glass
                // don't evaluate 15+ redundant local lights per pixel.
                if (!Lamp->ComponentHasTag(TEXT("VillageTavern.CounterPendant")))
                {
                    Lamp->bAffectTranslucentLighting = false;
                }
            }
            else if (Floor == 1)
            {
                MaxR = FMath::Min(MaxR, 660.f);
                MaxDraw = (MaxDraw <= 0.f) ? 1900.f : FMath::Min(MaxDraw, 1900.f);
            }
            else
            {
                MaxR = FMath::Min(MaxR, 760.f);
                MaxDraw = (MaxDraw <= 0.f) ? 2000.f : FMath::Min(MaxDraw, 2000.f);
            }

            if (Lamp->AttenuationRadius > MaxR + 1.f)
            {
                Lamp->SetAttenuationRadius(MaxR);
            }
            if (MaxDraw > 0.f && (Lamp->MaxDrawDistance <= 0.f || Lamp->MaxDrawDistance > MaxDraw + 1.f))
            {
                Lamp->SetMaxDrawDistance(MaxDraw);
                Lamp->SetMaxDistanceFadeRange(FMath::Min(400.f, MaxDraw * 0.25f));
            }
        }

        FManagedLight Entry;
        Entry.Light = Lamp;
        Entry.Floor = Floor;
        Entry.bWindowAnchor = bWindowAnchor;
        Entry.bStairwell = bStairwell;
        Entry.b2FGuestRoom = b2FGuestRoom;
        Entry.bActive = Lamp->IsVisible();
        ManagedLights.Add(Entry);
    };

    TInlineComponentArray<UPointLightComponent*> ShellLamps(Shell);
    for (UPointLightComponent* Lamp : ShellLamps)
    {
        if (IsTavernManagedLightComp(Lamp))
        {
            RegisterLamp(Lamp, false);
        }
    }

    // Also manage Tavern's 2 indoor always-lit chain lamps so they cull when outside/far or upstairs.
    TInlineComponentArray<UChildActorComponent*> ChildSockets(Shell);
    for (UChildActorComponent* Socket : ChildSockets)
    {
        if (!IsValid(Socket)) continue;
        if (!Socket->ComponentHasTag(TEXT("TavernInnerPierLamp")) && !Socket->ComponentHasTag(TEXT("TavernInnerGableLamp"))) continue;
        if (AActor* LampActor = Socket->GetChildActor())
        {
            if (UPointLightComponent* Lamp = LampActor->FindComponentByClass<UPointLightComponent>())
            {
                RegisterLamp(Lamp, false);
            }
        }
    }

    int32 FurnishCompCount = 0;
    if (AActor* Interior = Furnishings.Get())
    {
        FurnishCompCount = Interior->GetComponents().Num();
        TInlineComponentArray<UPointLightComponent*> RuntimeLamps(Interior);
        for (UPointLightComponent* Lamp : RuntimeLamps)
        {
            RegisterLamp(Lamp, true);
        }
    }
    LastFurnishingsComponentCount = FurnishCompCount;
}

void UHillsTavernSite::UpdateFloorLightCulling()
{
    AActor* Shell = GetOwner();
    UWorld* World = GetWorld();
    if (!bShowingRepaired || !IsValid(Shell) || !World || Shell->GetNetMode() == NM_DedicatedServer)
    {
        return;
    }

    // O(1) component-count check to re-index once async 1F dressing lights finish spawning on Furnishings.
    if (AActor* Interior = Furnishings.Get())
    {
        if (Interior->GetComponents().Num() != LastFurnishingsComponentCount)
        {
            RebuildManagedLights();
        }
    }

    // Locate local player camera (Listen-Server & Multi-PIE safe). In headless QA without a local PC, keep all visible.
    APlayerController* LocalPC = nullptr;
    for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
    {
        APlayerController* Cand = It->Get();
        if (IsValid(Cand) && Cand->IsLocalController())
        {
            LocalPC = Cand;
            break;
        }
    }

    auto EnsureResidentsLocated = [&]()
    {
        if (!Bard.IsValid())
        {
            for (TActorIterator<AVillageTavernBard> It(World); It; ++It)
            {
                if (IsValid(*It))
                {
                    Bard = *It;
                    break;
                }
            }
        }
        if (!Keeper.IsValid())
        {
            for (TActorIterator<AVillageTavernKeeper> It(World); It; ++It)
            {
                if (IsValid(*It))
                {
                    Keeper = *It;
                    break;
                }
            }
        }
        if (!Chef.IsValid())
        {
            for (TActorIterator<AVillageTavernChef> It(World); It; ++It)
            {
                if (IsValid(*It))
                {
                    Chef = *It;
                    break;
                }
            }
        }
    };

    const bool bCullEnabled = (GTavernFloorLightCulling != 0) && (LocalPC != nullptr);
    if (!bCullEnabled)
    {
        EnsureResidentsLocated();
        if (!FMath::IsNearlyEqual(PrimaryComponentTick.TickInterval, 0.15f))
        {
            SetComponentTickInterval(0.15f);
        }
        for (FManagedLight& E : ManagedLights)
        {
            if (UPointLightComponent* L = E.Light.Get(); IsValid(L) && !E.bActive)
            {
                L->SetVisibility(true);
                E.bActive = true;
            }
        }
        if (AVillageTavernBard* BardActor = Bard.Get())
        {
            BardActor->SetPerformanceDetailActive(true);
        }
        if (AVillageTavernKeeper* KeeperActor = Keeper.Get())
        {
            KeeperActor->SetPerformanceDetailActive(true);
        }
        if (AVillageTavernChef* ChefActor = Chef.Get())
        {
            ChefActor->SetPerformanceDetailActive(true);
        }
        return;
    }

    FVector EyeWorld = FVector::ZeroVector;
    FRotator EyeRot = FRotator::ZeroRotator;
    LocalPC->GetPlayerViewPoint(EyeWorld, EyeRot);
    const FVector LocalEye = Shell->GetActorTransform().InverseTransformPosition(EyeWorld);

    const double DistSqFromCenter = LocalEye.SizeSquared();
    const bool bBeyondRange = DistSqFromCenter > FMath::Square(2400.0);
    const float DesiredInterval = bBeyondRange ? 0.50f : 0.15f;
    if (!FMath::IsNearlyEqual(PrimaryComponentTick.TickInterval, DesiredInterval))
    {
        SetComponentTickInterval(DesiredInterval);
    }

    // Only scan for replicated 1F residents when viewer is within 24 m of the tavern (zero TActorIterator overhead across the map).
    if (!bBeyondRange)
    {
        EnsureResidentsLocated();
    }
    const bool bInsideEnvelope =
        LocalEye.X >= -760.0 && LocalEye.X <= 760.0 &&
        LocalEye.Y >= -640.0 && LocalEye.Y <= 920.0 &&
        LocalEye.Z >= -80.0  && LocalEye.Z <= 1060.0;

    // Strictly behind the closed street wall (Y = -426) and within the enclosed Tavern shell,
    // never triggering on the porch or street so exterior night lighting/sky stays 100% untouched.
    const bool bStrictlyInside = !bBeyondRange &&
        LocalEye.X >= -680.0 && LocalEye.X <= 680.0 &&
        LocalEye.Y >= -375.0 && LocalEye.Y <= 840.0 &&
        LocalEye.Z >= -60.0  && LocalEye.Z <= 1020.0;
    if (bPublishedStrictlyInside != bStrictlyInside)
    {
        bPublishedStrictlyInside = bStrictlyInside;
        if (const UWorld* W = GetWorld())
        {
            GTavernStrictlyInsideByWorld.FindOrAdd(TWeakObjectPtr<const UWorld>(W)) = bStrictlyInside;
        }
    }
    UpdateIndoorSkyCaptureGate(bStrictlyInside);

    bool bWantFloor[3] = { false, false, false };
    bool bWant2FGuestRooms = false;
    bool bLookUpStairs = false;
    bool bWant1FResidentDetail = false;

    if (!bBeyondRange)
    {
        if (bInsideEnvelope)
        {
            // Restrict stairwell trigger to the actual west staircase bay (X<-370, Y>180) instead of X<-240,
            // so standing in the 1F west taproom does not turn on all 2F guest-room lights overhead.
            const bool bOnStairwell = (LocalEye.X < -370.0 && LocalEye.Y > 180.0 && LocalEye.Z >= 120.0);
            bWantFloor[0] = (LocalEye.Z < 440.0) || (bOnStairwell && LocalEye.Z < 540.0);
            bWantFloor[1] = (LocalEye.Z >= 240.0 && LocalEye.Z < 740.0) || bOnStairwell;
            bWant2FGuestRooms = (LocalEye.Z >= 240.0 && LocalEye.Z < 740.0);
            bWantFloor[2] = (LocalEye.Z >= 520.0) || (bOnStairwell && LocalEye.Z >= 460.0);
            bLookUpStairs = (LocalEye.Z < 340.0 && LocalEye.X < -180.0 && LocalEye.Y > 120.0);
            bWant1FResidentDetail = bWantFloor[0];
        }
        else
        {
            // Outside on street/courtyard: keep only window-facing anchors warm; keep 1F residents visible across porch/doorway.
            const double DistSqDoor = FVector::DistSquared(LocalEye, FVector(0.0, -426.0, 120.0));
            bWant1FResidentDetail = (DistSqDoor <= FMath::Square(1500.0));
        }
    }

    for (FManagedLight& E : ManagedLights)
    {
        UPointLightComponent* L = E.Light.Get();
        if (!IsValid(L)) continue;
        bool bWant = false;
        if (!bBeyondRange)
        {
            if (bInsideEnvelope)
            {
                const bool bFloorAllowed = (E.Floor == 1 && E.b2FGuestRoom) ? bWant2FGuestRooms : bWantFloor[E.Floor];
                bWant = bFloorAllowed || (bLookUpStairs && E.Floor == 1 && E.bStairwell);
            }
            else
            {
                bWant = E.bWindowAnchor;
            }
        }
        if (E.bActive != bWant)
        {
            L->SetVisibility(bWant);
            E.bActive = bWant;
        }
    }

    if (AVillageTavernBard* BardActor = Bard.Get())
    {
        BardActor->SetPerformanceDetailActive(bWant1FResidentDetail);
    }
    if (AVillageTavernKeeper* KeeperActor = Keeper.Get())
    {
        KeeperActor->SetPerformanceDetailActive(bWant1FResidentDetail);
    }
    if (AVillageTavernChef* ChefActor = Chef.Get())
    {
        ChefActor->SetPerformanceDetailActive(bWant1FResidentDetail);
    }
}

void UHillsTavernSite::UpdateIndoorSkyCaptureGate(bool bStrictlyInside)
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_DedicatedServer) return;

    const bool bWantPause = bStrictlyInside && (GTavernPauseSkyCaptureIndoors != 0);
    if (!bWantPause)
    {
        RestorePausedSkyCapture();
        return;
    }

    USkyLightComponent* Sky = PausedRealTimeSkyLight.Get();
    if (!IsValid(Sky))
    {
        for (TObjectIterator<USkyLightComponent> It; It; ++It)
        {
            USkyLightComponent* Candidate = *It;
            if (!IsValid(Candidate) || !Candidate->IsRegistered() || Candidate->GetWorld() != World) continue;
            if (Candidate->IsVisible() && Candidate->bRealTimeCapture)
            {
                Sky = Candidate;
                PausedRealTimeSkyLight = Candidate;
                break;
            }
        }
    }
    if (!IsValid(Sky)) return;

    const double Now = World->GetTimeSeconds();
    if (!bSkyCapturePausedByTavern)
    {
        if (Sky->bRealTimeCapture)
        {
            Sky->SetRealTimeCapture(false);
            bSkyCapturePausedByTavern = true;
            LastIndoorSkyRecaptureAt = Now;
        }
    }
    else if ((Now - LastIndoorSkyRecaptureAt) >= 12.0)
    {
        // Periodic single-shot refresh keeps time-of-day/weather ambient accurate without paying 3.1 ms every frame.
        Sky->RecaptureSky();
        LastIndoorSkyRecaptureAt = Now;
    }
}

void UHillsTavernSite::RestorePausedSkyCapture()
{
    if (!bSkyCapturePausedByTavern) return;
    if (USkyLightComponent* Sky = PausedRealTimeSkyLight.Get(); IsValid(Sky) && Sky->IsRegistered())
    {
        Sky->SetRealTimeCapture(true);
    }
    bSkyCapturePausedByTavern = false;
}

void UHillsTavernSite::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    UpdateFloorLightCulling();
}

void UHillsTavernSite::UpdateRoomDoors(bool bRepaired)
{
    if (!bRepaired)
    {
        for (const auto& Door : RoomDoors)
            if (Door.IsValid()) Door->Destroy();
        RoomDoors.Reset();
        return;
    }
    if (!RoomDoors.IsEmpty()) return;
    AActor* Shell = GetOwner();
    TInlineComponentArray<UStaticMeshComponent*> Sockets(Shell);
    FActorSpawnParameters Spawn;
    Spawn.Owner = Shell;
    Spawn.OverrideLevel = Shell->GetLevel();
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    for (UStaticMeshComponent* Socket : Sockets)
    {
        if (!Socket->ComponentHasTag(TEXT("VillageTavern.RoomDoor")) || !Socket->GetStaticMesh()) continue;
        if (auto* Door = GetWorld()->SpawnActor<AColdSteelDoor>(AColdSteelDoor::StaticClass(), Socket->GetComponentTransform(), Spawn))
        {
            // Hang the leaves on the east jamb on both sides of the corridor and allow
            // bidirectional away-from-player manual swing.
            const bool bPositiveHinge = Socket->GetRelativeRotation().Yaw < 0.f;
            Door->ConfigureStandaloneLeaf(Socket->GetStaticMesh(), bPositiveHinge, .65f, 0.f);
            RoomDoors.Add(Door);
        }
    }
}

void UHillsTavernSite::UpdateKeeper(bool bRepaired)
{
    if (!bRepaired)
    {
        if (Keeper.IsValid()) Keeper->Destroy();
        Keeper.Reset();
        return;
    }
    if (Keeper.IsValid()) return;

    AActor* Shell = GetOwner();
    FVector Standing(-120.,267.,-2.3);
    if (Shell->ActorHasTag(TEXT("VillageTavern.HallRoadR3"))) Standing+=FHillsTavernInterior::RefitCounterOffset;
    const FTransform StandingPoint(FRotator(0.,-90.,0.),Standing);
    FActorSpawnParameters Spawn;
    Spawn.Owner = Hills.Get();
    Spawn.OverrideLevel = Shell->GetLevel();
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    Keeper = GetWorld()->SpawnActor<AVillageTavernKeeper>(AVillageTavernKeeper::StaticClass(),
        StandingPoint * Shell->GetActorTransform(), Spawn);
}

void UHillsTavernSite::UpdateBard(bool bRepaired)
{
    if (!bRepaired)
    {
        if (Bard.IsValid()) Bard->Destroy();
        Bard.Reset();
        return;
    }
    if (Bard.IsValid()) return;

    AActor* Shell = GetOwner();
    // Stand cleanly beside the West flank of the 1F bar counter (post-refit (-296, 464, -2.3),
    // 76 cm West of the counter end at X=-220), angled 18 deg inward toward the taproom & bar guests.
    FVector Standing(-326., 188., -2.3);
    if (Shell->ActorHasTag(TEXT("VillageTavern.HallRoadR3"))) Standing += FHillsTavernInterior::RefitCounterOffset;
    const FTransform StandingPoint(FRotator(0., -72., 0.), Standing);
    FActorSpawnParameters Spawn;
    Spawn.Owner = Hills.Get();
    Spawn.OverrideLevel = Shell->GetLevel();
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    Bard = GetWorld()->SpawnActor<AVillageTavernBard>(AVillageTavernBard::StaticClass(),
        StandingPoint * Shell->GetActorTransform(), Spawn);
}

void UHillsTavernSite::UpdateChef(bool bRepaired)
{
    if (!bRepaired)
    {
        if (Chef.IsValid()) Chef->Destroy();
        Chef.Reset();
        return;
    }
    if (Chef.IsValid()) return;

    AActor* Shell = GetOwner();
    if (!Shell) return;
    FActorSpawnParameters Spawn;
    Spawn.Owner = Hills.Get();
    Spawn.OverrideLevel = Shell->GetLevel();
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    Chef = GetWorld()->SpawnActor<AVillageTavernChef>(
        AVillageTavernChef::StaticClass(),
        AVillageTavernChef::GetStandingTransform(*Shell), Spawn);
}

void UHillsTavernSite::UpdateCookingStation(bool bRepaired)
{
    if (!bRepaired)
    {
        if (CookingStation.IsValid()) CookingStation->Destroy();
        CookingStation.Reset();
        return;
    }
    if (CookingStation.IsValid())
    {
        CookingStation->ApplyVillageState();
        return;
    }
    AActor* Shell = GetOwner();
    if (!Shell) return;
    FActorSpawnParameters Spawn;
    Spawn.Owner = Hills.Get();
    Spawn.OverrideLevel = Shell->GetLevel();
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    CookingStation = GetWorld()->SpawnActor<AHillsTavernCookingStation>(
        AHillsTavernCookingStation::StaticClass(),
        AHillsTavernCookingStation::GetStationTransform(*Shell), Spawn);
}

void UHillsTavernSite::EndPlay(EEndPlayReason::Type Reason)
{
    SetComponentTickEnabled(false);
    RestorePausedSkyCapture();
    PausedRealTimeSkyLight.Reset();
    if (const UWorld* W = GetWorld())
    {
        GTavernStrictlyInsideByWorld.Remove(TWeakObjectPtr<const UWorld>(W));
    }
    bPublishedStrictlyInside = false;
    ManagedLights.Reset();
    LastFurnishingsComponentCount = -1;
    if (Hills.IsValid())
    {
        Hills->OnTavernRepairChanged.RemoveAll(this);
        if (Hills->TavernAreaOccupied.IsBoundToObject(this)) Hills->TavernAreaOccupied.Unbind();
    }
    if (GetOwner() && GetOwner()->HasAuthority())
    {
        UpdateKeeper(false);
        UpdateBard(false);
        UpdateChef(false);
        UpdateCookingStation(false);
        UpdateRoomDoors(false);
    }
    else
    {
        // Multiplayer clients only hold non-owning weak refs to server-replicated NPCs & doors.
        Keeper.Reset();
        Bard.Reset();
        Chef.Reset();
        CookingStation.Reset();
        RoomDoors.Reset();
    }
    if (Furnishings.IsValid()) Furnishings->Destroy();
    Furnishings.Reset();
    Hills.Reset();
    Super::EndPlay(Reason);
}
