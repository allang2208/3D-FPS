#include "FPSImpactFXSubsystem.h"
#include "../Skills/ChainSlashAssets.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/PoisonMaggotVenomFX.h"
#include "Camera/CameraComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/DecalComponent.h"
#include "Components/AudioComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/Character.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "Materials/MaterialInstance.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "PhysicsEngine/PhysicsSettings.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundAttenuation.h"
#include "HAL/IConsoleManager.h"
#include "UObject/ConstructorHelpers.h"
#include "../Building/VoxelBuildWorld.h"
#include "../WorldGeneration/RiverPilotFXSubsystem.h"
#include "../Water/ClearwaterWater.h"
#include "../Monsters/DrownedNunWater.h"

namespace FPSImpact
{
    static TAutoConsoleVariable<float> MaxDistance(TEXT("fps.Impact.MaxDistance"), 12000.f, TEXT("Impact FX cull distance in cm, adjusted for optics."));
    static TAutoConsoleVariable<float> DetailDistance(TEXT("fps.Impact.DetailDistance"), 2500.f, TEXT("Full impact detail distance in cm."));
    static TAutoConsoleVariable<float> BurstsPerSecond(TEXT("fps.Impact.BurstsPerSecond"), 40.f, TEXT("World-wide cosmetic impact rate; no effect on damage."));
    static TAutoConsoleVariable<float> HardSurfaceSparks(TEXT("fps.Impact.Sparks"), 1.f, TEXT("Hard-surface (metal/stone) bullet impact spark intensity multiplier (0-2; water bodies never spark)."));
    constexpr int32 TorchGroup=9;
    constexpr int32 Starts[] = {0,48,72,104,128,224,228,232,264,424};
    constexpr int32 Counts[] = {48,24,32,24,96,4,4,32,160,192};
    constexpr const TCHAR* Names[] = {TEXT("Metal"),TEXT("Wood"),TEXT("Stone"),TEXT("Dirt"),TEXT("Glass"),TEXT("Flesh")};
    EFPSImpactSurface FromName(const FString& Name)
    {
        const FString S = Name.ToLower();
        // Explicit water-surface identifiers take top priority so water bodies never spark.
        if (S.Contains(TEXT("clearwater")) || S.Contains(TEXT("stillwater")) || S.Contains(TEXT("singlelayerwater"))
            || S.Contains(TEXT("watersurface")) || S.Contains(TEXT("waterplane")) || S.Contains(TEXT("waterpool"))
            || S.Contains(TEXT("waterbody")) || S.Contains(TEXT("puddle")) || S.Contains(TEXT("abyssfluid"))
            || S.Contains(TEXT("abysswater")) || S.Contains(TEXT("liquid")) || S.Contains(TEXT("riverwater"))
            || S.Contains(TEXT("lakewater")) || S.Contains(TEXT("pondwater")) || S.Contains(TEXT("oceanwater"))
            || S.Contains(TEXT("fountainwater")) || S.Contains(TEXT("springwater")))
            return EFPSImpactSurface::Water;
        if (S.Contains(TEXT("metal")) || S.Contains(TEXT("steel")) || S.Contains(TEXT("iron"))
            || S.Contains(TEXT("armor")) || S.Contains(TEXT("brass")) || S.Contains(TEXT("copper"))
            || S.Contains(TEXT("alloy")) || S.Contains(TEXT("titanium")) || S.Contains(TEXT("grate"))
            || S.Contains(TEXT("rail")) || S.Contains(TEXT("rebar")) || S.Contains(TEXT("pipe")))
            return EFPSImpactSurface::Metal;
        if (S.Contains(TEXT("wood")) || S.Contains(TEXT("timber")) || S.Contains(TEXT("plank")) || S.Contains(TEXT("bark")))
            return EFPSImpactSurface::Wood;
        if (S.Contains(TEXT("glass")))
            return EFPSImpactSurface::Glass;
        if (S.Contains(TEXT("flesh")) || S.Contains(TEXT("skin")))
            return EFPSImpactSurface::Flesh;
        if (S.Contains(TEXT("dirt")) || S.Contains(TEXT("soil")) || S.Contains(TEXT("mud")) || S.Contains(TEXT("grass")) || S.Contains(TEXT("sand")))
            return EFPSImpactSurface::Dirt;
        if (S.Contains(TEXT("stone")) || S.Contains(TEXT("concrete")) || S.Contains(TEXT("rock"))
            || S.Contains(TEXT("brick")) || S.Contains(TEXT("gravel")) || S.Contains(TEXT("marble"))
            || S.Contains(TEXT("masonry")) || S.Contains(TEXT("slate")) || S.Contains(TEXT("cobble"))
            || S.Contains(TEXT("asphalt")) || S.Contains(TEXT("pavement")) || S.Contains(TEXT("tile"))
            || S.Contains(TEXT("cliff")) || S.Contains(TEXT("granite")))
            return EFPSImpactSurface::Stone;
        // Generic water keywords (checked after solid materials so dry riverside rocks/bridges/tanks still spark cleanly).
        if ((S.Contains(TEXT("water")) && !S.Contains(TEXT("tower")) && !S.Contains(TEXT("tank")) && !S.Contains(TEXT("proof")))
            || S.Contains(TEXT("river")) || S.Contains(TEXT("lake")) || S.Contains(TEXT("pond"))
            || S.Contains(TEXT("ocean")) || S.Contains(TEXT("stream")) || S.Contains(TEXT("seabed")))
            return EFPSImpactSurface::Water;
        return EFPSImpactSurface::Unknown;
    }
    const FLinearColor DustColors[] = {
        {.29f,.28f,.26f,1.f}, {.34f,.22f,.105f,1.f}, {.54f,.51f,.45f,1.f},
        {.25f,.17f,.085f,1.f}, {.58f,.69f,.72f,1.f}, {.12f,.016f,.012f,1.f}};
}

UFPSImpactFXSubsystem::UFPSImpactFXSubsystem()
{
    ConstructorHelpers::FObjectFinder<UStaticMesh> Plane(TEXT("/Engine/BasicShapes/Plane.Plane"));
    ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
    PlaneMesh = Plane.Object; ChipMesh = Cube.Object;
    {
        ConstructorHelpers::FObjectFinder<UMaterialInterface> SparkV2(TEXT("/Game/Weapons/GunplayFX/Impacts/M_ImpactSparkV2.M_ImpactSparkV2"));
        ConstructorHelpers::FObjectFinder<UMaterialInterface> SparkV1(TEXT("/Game/Weapons/GunplayFX/Impacts/M_ImpactSparkV1.M_ImpactSparkV1"));
        ParticleMaterials.Add(SparkV2.Object ? SparkV2.Object : SparkV1.Object);
    }
    for (const TCHAR* Name : {TEXT("M_ImpactDustV1"), TEXT("M_ImpactChipV1")})
    {
        const FString Path = FString::Printf(TEXT("/Game/Weapons/GunplayFX/Impacts/%s.%s"), Name, Name);
        ConstructorHelpers::FObjectFinder<UMaterialInterface> Asset(*Path);
        ParticleMaterials.Add(Asset.Object);
    }
    for (const TCHAR* Name : {TEXT("M_FleshMistV1"), TEXT("M_FleshDropletV2")})
    {
        const FString Path = FString::Printf(TEXT("/Game/Weapons/GunplayFX/Impacts/Blood/%s.%s"), Name, Name);
        ConstructorHelpers::FObjectFinder<UMaterialInterface> Asset(*Path);
        ParticleMaterials.Add(Asset.Object);
    }
    ConstructorHelpers::FObjectFinder<UMaterialInterface> BloodMark(TEXT("/Game/Weapons/GunplayFX/Impacts/Blood/M_FleshStainV3.M_FleshStainV3"));
    BloodStainMaterial = BloodMark.Object;
    // A round landing on a body reports with the gun-hit cue instead of the generic
    // flesh bank, which is what distinguishes firearm hits from melee hits.
    ConstructorHelpers::FObjectFinder<USoundBase> GunHit(TEXT("/Game/Audio/WeaponHit20260916/S_GunHit.S_GunHit"));
    GunHitSound = GunHit.Object;
    ConstructorHelpers::FObjectFinder<UMaterialInterface> GroundWave(TEXT("/Game/Monsters/Mutant3Meshy/Effects/M_Mutant3LandingWave.M_Mutant3LandingWave"));
    ParticleMaterials.Add(GroundWave.Object);
    ConstructorHelpers::FObjectFinder<UMaterialInterface> SacWave(TEXT("/Game/Monsters/BellowSacLobber/V04/FX/M_BellowPressureWave.M_BellowPressureWave"));
    ParticleMaterials.Add(SacWave.Object);
    ConstructorHelpers::FObjectFinder<UMaterialInterface> BleedMist(TEXT("/Game/Combat/Bleeding20261027/M_BleedBurstMist.M_BleedBurstMist"));
    ConstructorHelpers::FObjectFinder<UMaterialInterface> BleedDrop(TEXT("/Game/Combat/Bleeding20261027/M_BleedBurstDrop.M_BleedBurstDrop"));
    ParticleMaterials.Add(BleedMist.Object);ParticleMaterials.Add(BleedDrop.Object);
    ParticleMaterials.Add(ParticleMaterials[0].Get()); // torch showers share the spark material, with their own slots
    static_assert(FPSImpact::Counts[FPSImpact::TorchGroup]==TorchSparkSlots);
    ConstructorHelpers::FObjectFinder<USoundBase> Flight(TEXT("/Game/Monsters/BellowSacLobber/V04/Audio/S_BellowFlight.S_BellowFlight"));
    ConstructorHelpers::FObjectFinder<USoundBase> Fuse(TEXT("/Game/Monsters/BellowSacLobber/V04/Audio/S_BellowFuse.S_BellowFuse"));
    ConstructorHelpers::FObjectFinder<USoundBase> Rupture(TEXT("/Game/Monsters/BellowSacLobber/V04/Audio/S_BellowRupture.S_BellowRupture"));
    ConstructorHelpers::FObjectFinder<USoundBase> Contact(TEXT("/Game/Monsters/BellowSacLobber/V04/Audio/S_BellowContact.S_BellowContact"));
    SacFlightSound=Flight.Object; SacFuseSound=Fuse.Object; SacRuptureSound=Rupture.Object; SacContactSound=Contact.Object;
    ConstructorHelpers::FObjectFinder<USoundBase> PounceSound(TEXT("/Game/Monsters/Mutant3Meshy/Effects/S_Mutant3PounceImpact.S_Mutant3PounceImpact"));
    PounceImpactSound = PounceSound.Object;
    for (const TCHAR* Name : FPSImpact::Names)
    {
        const FString DecalPath = FString::Printf(TEXT("/Game/Weapons/GunplayFX/Impacts/MI_ImpactMark_%s.MI_ImpactMark_%s"), Name, Name);
        ConstructorHelpers::FObjectFinder<UMaterialInterface> Material(*DecalPath);
        DecalMaterials.Add(Material.Object);
        for (int32 I=0; I<3; ++I)
        {
            const FString Path = FString::Printf(TEXT("/Game/Weapons/GunplayFX/Impacts/S_Impact_%s_%d.S_Impact_%s_%d"), Name,I,Name,I);
            ConstructorHelpers::FObjectFinder<USoundBase> Sound(*Path);
            Sounds.Add(Sound.Object);
        }
    }
}

bool UFPSImpactFXSubsystem::DoesSupportWorldType(EWorldType::Type Type) const
{ return Type == EWorldType::Game || Type == EWorldType::PIE; }

void UFPSImpactFXSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
    Super::OnWorldBeginPlay(InWorld);
    // A dedicated turret classifies only the contacts that have an outbound cue.
    // It never constructs particle renderers or plays the burst.
    for (auto& Surface : SurfaceTypes) Surface = EFPSImpactSurface::Unknown;
    for (const FPhysicalSurfaceName& Surface : UPhysicsSettings::Get()->PhysicalSurfaces)
        if (Surface.Type > SurfaceType_Default && Surface.Type < SurfaceType_Max)
            SurfaceTypes[Surface.Type] = FPSImpact::FromName(Surface.Name.ToString());
    if (InWorld.GetNetMode() == NM_DedicatedServer) return;
    // Remote players can land a chain hit before the viewer has learned or equipped the skill.
    ChainImpactLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(FSoftObjectPath(ChainSlash::ImpactWave));
    if (!PlaneMesh || !ChipMesh) return;
    for (int32 Group=0; Group<5; ++Group)
        if (!ParticleMaterials[Group]) return;

    SurfaceCache.Reserve(256);
    // Allocate at world start, never on the contact path. Shared materials,
    // no per-particle components, MIDs, physics bodies, lights or shadow passes.
    for (int32 Group=0; Group<ParticleGroups; ++Group)
    {
        auto* Renderer = NewObject<UInstancedStaticMeshComponent>(this);
        Renderer->SetMobility(EComponentMobility::Movable);
        Renderer->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Renderer->SetGenerateOverlapEvents(false);
        Renderer->SetCanEverAffectNavigation(false);
        Renderer->SetCastShadow(false);
        Renderer->bReceivesDecals = false;
        Renderer->bVisibleInRayTracing = false;
        Renderer->bAffectDynamicIndirectLighting = false;
        Renderer->bAffectDistanceFieldLighting = false;
        Renderer->SetStaticMesh(Group == 2 ? ChipMesh : PlaneMesh);
        Renderer->SetMaterial(0, ParticleMaterials[Group]);
        Renderer->SetNumCustomDataFloats(Group>=3 ? 6 : 4);
        Renderer->PreAllocateInstancesMemory(FPSImpact::Counts[Group]);
        Transforms[Group].Init(FTransform(FQuat::Identity,FVector::ZeroVector,FVector::ZeroVector),FPSImpact::Counts[Group]);
        Renderer->AddInstances(Transforms[Group],false,false,false);
        Renderer->RegisterComponentWithWorld(&InWorld);
        Renderers.Add(Renderer);
    }
    for (int32 I=0; I<DecalSlots; ++I)
    {
        auto* Decal = NewObject<UDecalComponent>(this);
        Decal->SetMobility(EComponentMobility::Movable);
        Decal->SetVisibility(false);
        Decal->SetFadeScreenSize(.002f);
        // Seed one existing idle slot per surface for entry PSO preparation.
        // AddDecal still assigns the actual hit's material before showing it.
        if(DecalMaterials.IsValidIndex(I))Decal->SetDecalMaterial(DecalMaterials[I]);
        Decal->RegisterComponentWithWorld(&InWorld);
        Decals.Add(Decal);
    }
    // Blood has a small independent pool so wall hits cannot overwrite it.
    for (int32 I=0; I<BloodDecalSlots; ++I)
    {
        auto* Decal = NewObject<UDecalComponent>(this);
        Decal->SetMobility(EComponentMobility::Movable);
        Decal->SetVisibility(false);
        Decal->SetFadeScreenSize(.00025f);
        Decal->SetDecalMaterial(BloodStainMaterial);
        Decal->RegisterComponentWithWorld(&InWorld);
        BloodDecals.Add(Decal);
    }
    FSoundAttenuationSettings Attenuation;
    Attenuation.bAttenuate = true; Attenuation.bSpatialize = true;
    Attenuation.AttenuationShapeExtents = FVector(120.f);
    Attenuation.FalloffDistance = 5800.f;
    Attenuation.bEnableOcclusion = false; // No secondary visibility traces for tiny transients.
    for (int32 I=0; I<VoiceSlots; ++I)
    {
        auto* Voice = NewObject<UAudioComponent>(this);
        Voice->bAutoDestroy = false; Voice->SetAutoActivate(false);
        Voice->bOverrideAttenuation = true;
        Voice->SetAttenuationOverrides(Attenuation);
        Voice->RegisterComponentWithWorld(&InWorld);
        Voices.Add(Voice);
    }
    Attenuation.AttenuationShapeExtents = FVector(120.f);
    Attenuation.FalloffDistance = 1880.f;
    Attenuation.bEnableOcclusion = true;
    Attenuation.OcclusionVolumeAttenuation = .35f;
    Attenuation.OcclusionLowPassFilterFrequency = 1200.f;
    for (int32 I=0; I<2; ++I)
    {
        auto* Voice = NewObject<UAudioComponent>(this);
        Voice->bAutoDestroy = false; Voice->SetAutoActivate(false);
        Voice->bOverrideAttenuation = true; Voice->SetAttenuationOverrides(Attenuation);
        Voice->SetSound(PounceImpactSound); Voice->RegisterComponentWithWorld(&InWorld);
        PounceVoices.Add(Voice);
    }
    LastBudgetTime = InWorld.GetTimeSeconds();
    // Separate bounded voices keep gunfire from stealing the danger/rupture cue.
    Attenuation.AttenuationShapeExtents=FVector(250.f);
    Attenuation.FalloffDistance=2150.f;
    Attenuation.DistanceAlgorithm=EAttenuationDistanceModel::Linear;
    Attenuation.OcclusionVolumeAttenuation=.55f;
    Attenuation.OcclusionLowPassFilterFrequency=1800.f;
    for (int32 I=0; I<6; ++I)
    {
        auto* Voice=NewObject<UAudioComponent>(this);
        Voice->bAutoDestroy=false; Voice->SetAutoActivate(false);
        Voice->bOverrideAttenuation=true; Voice->SetAttenuationOverrides(Attenuation);
        Voice->RegisterComponentWithWorld(&InWorld); SacVoices.Add(Voice);
    }
    bReady = true;
}

EFPSImpactSurface UFPSImpactFXSubsystem::SurfaceForObject(const UObject* Object)
{
    if (!Object) return EFPSImpactSurface::Unknown;
    if (const auto* Physical=Cast<UPhysicalMaterial>(Object))
    {
        const auto Type=Physical->SurfaceType.GetValue();
        if(Type>SurfaceType_Default && Type<SurfaceType_Max && SurfaceTypes[Type]!=EFPSImpactSurface::Unknown)
            return SurfaceTypes[Type];
    }
    const TWeakObjectPtr<const UObject> Key(Object);
    if (const auto* Found = SurfaceCache.Find(Key)) return *Found;
    EFPSImpactSurface Result = FPSImpact::FromName(Object->GetName());
    // Material instance names can be opaque; walk only their material ancestry,
    // not texture dependencies or every mesh material slot.
    const UMaterialInstance* Instance = Cast<UMaterialInstance>(Object);
    for (int32 Depth=0; Result==EFPSImpactSurface::Unknown && Instance && Instance->Parent && Depth<8; ++Depth)
    {
        Result = FPSImpact::FromName(Instance->Parent->GetName());
        Instance = Cast<UMaterialInstance>(Instance->Parent);
    }
    if (SurfaceCache.Num() >= 256) SurfaceCache.Reset();
    SurfaceCache.Add(Key,Result);
    return Result;
}

bool UFPSImpactFXSubsystem::IsWaterImpact(const FHitResult& Hit)
{
    return ResolveSurface(Hit, false) == EFPSImpactSurface::Water;
}

bool UFPSImpactFXSubsystem::IsWaterHit(const FHitResult& Hit) const
{
    const UPrimitiveComponent* Component = Hit.GetComponent();
    const AActor* Actor = Hit.GetActor();
    // Layer 1: Registered water surfaces & submerged riverbeds/lakes/fountains/puddles.
    if (const UWorld* World = GetWorld())
        if (const auto* RiverFX = World->GetSubsystem<URiverPilotFXSubsystem>())
            if (RiverFX->IsSubmergedRiverbed(Hit))
                return true;
    // Layer 2: Native water actor & fluid surface component classes.
    if (Cast<AClearwaterWater>(Actor) || Cast<UDNWaterSurface>(Component))
        return true;
    // Layer 3: Explicit water/fluid tags.
    static const FName WaterTags[] = {TEXT("Impact.Water"), TEXT("Water"), TEXT("Fluid")};
    for (const FName& Tag : WaterTags)
        if ((Component && Component->ComponentHasTag(Tag)) || (Actor && Actor->ActorHasTag(Tag)))
            return true;
    // Layer 4: UE5 SingleLayerWater shading model on the struck material.
    if (Component)
    {
        int32 Section = INDEX_NONE;
        const UMaterialInterface* Material = Hit.FaceIndex != INDEX_NONE ? Component->GetMaterialFromCollisionFaceIndex(Hit.FaceIndex, Section) : nullptr;
        if (!Material && Component->GetNumMaterials() == 1) Material = Component->GetMaterial(0);
        if (Material && Material->GetShadingModels().HasShadingModel(MSM_SingleLayerWater))
            return true;
    }
    return false;
}

EFPSImpactSurface UFPSImpactFXSubsystem::ResolveSurface(const FHitResult& Hit,bool bBodyContact)
{
    if (!bBodyContact && IsWaterHit(Hit))
        return EFPSImpactSurface::Water;
    const UPrimitiveComponent* Component = Hit.GetComponent();
    const AActor* Actor = Hit.GetActor();
    // Explicit tags allow armor/props to override a pawn or a generic physmat.
    static const FName Tags[] = {TEXT("Impact.Metal"),TEXT("Impact.Wood"),TEXT("Impact.Stone"),TEXT("Impact.Dirt"),TEXT("Impact.Glass"),TEXT("Impact.Flesh")};
    for (int32 I=0; I<6; ++I)
        if ((Component && (Component->ComponentHasTag(Tags[I]) || Component->ComponentHasTag(FName(FPSImpact::Names[I]))))
            || (Actor && Actor->ActorHasTag(Tags[I]))) return static_cast<EFPSImpactSurface>(I);
    if (Hit.PhysMaterial.IsValid())
    {
        const auto Type = Hit.PhysMaterial->SurfaceType.GetValue();
        if (Type > SurfaceType_Default && Type < SurfaceType_Max && SurfaceTypes[Type] != EFPSImpactSurface::Unknown)
            return SurfaceTypes[Type];
        const auto Surface = SurfaceForObject(Hit.PhysMaterial.Get());
        if (Surface != EFPSImpactSurface::Unknown) return Surface;
    }
    if (bBodyContact || Cast<APawn>(Actor)) return EFPSImpactSurface::Flesh;
    // A merged building mesh has many materials and a shared physics material.
    // Resolve the struck cell instead of treating slot zero as the whole wall.
    if (const auto* Building = Cast<AVoxelBuildWorld>(Actor))
    {
        FVoxelBuildKey Key;
        if (Building->ResolveHit(Hit,Key))
        {
            const auto Surface = FPSImpact::FromName(Building->VolumeMaterialAt(Key.Volume,Key.Cell).ToString());
            if (Surface != EFPSImpactSurface::Unknown) return Surface;
        }
    }
    if (Component)
    {
        int32 Section = INDEX_NONE;
        UMaterialInterface* Material = Hit.FaceIndex != INDEX_NONE ? Component->GetMaterialFromCollisionFaceIndex(Hit.FaceIndex,Section) : nullptr;
        if (!Material && Component->GetNumMaterials()==1) Material=Component->GetMaterial(0);
        if (Material)
        {
            const auto Physical = SurfaceForObject(Material->GetPhysicalMaterial());
            if (Physical != EFPSImpactSurface::Unknown) return Physical;
            const auto Surface = SurfaceForObject(Material);
            if (Surface != EFPSImpactSurface::Unknown) return Surface;
        }
        // StaticMeshActor components are generically named "StaticMeshComponent0": inspect
        // the underlying StaticMesh asset name (cached O(1)) before falling back to Stone.
        if (const auto* SMC = Cast<UStaticMeshComponent>(Component))
        {
            if (const UStaticMesh* MeshAsset = SMC->GetStaticMesh())
            {
                const auto MeshSurface = SurfaceForObject(MeshAsset);
                if (MeshSurface != EFPSImpactSurface::Unknown) return MeshSurface;
            }
        }
        const auto Surface = SurfaceForObject(Component);
        if (Surface != EFPSImpactSurface::Unknown) return Surface;
        // Landscape / authored procedural ground remain dirt without a tagged layer.
        const FString ClassName=Component->GetClass()->GetName();
        if (ClassName.Contains(TEXT("Landscape")) || (Actor && Actor->GetClass()->GetFName()==TEXT("TemperateHillsWorld"))) return EFPSImpactSurface::Dirt;
    }
    return EFPSImpactSurface::Stone;
}

FViperImpact FViperImpact::Capture(UWorld* World,const FHitResult& Hit)
{
    if(!World || !Hit.bBlockingHit || Hit.bStartPenetrating)return {};
    auto* Impacts=World->GetSubsystem<UFPSImpactFXSubsystem>();
    if(!Impacts)return {};
    const auto* Component=Hit.GetComponent();
    if(Component && Component->ComponentHasTag(TEXT("Glass.Broken")))return {};
    const auto Surface=Impacts->ResolveSurface(Hit,false);
    const AActor* Target=Hit.GetActor();
    const bool Body=Surface!=EFPSImpactSurface::Water && IsValid(Target)
        && Target->FindComponentByClass<UMonsterCombatComponent>()!=nullptr;
    return {Surface,Body};
}

bool FViperImpact::Play(UWorld* World,const FVector& Point,const FVector& Normal,const FVector& Travel,bool bBody)
{
    if(!World || World->GetNetMode()==NM_DedicatedServer || IsRunningDedicatedServer())return false;
    auto* Spray=World->GetSubsystem<UPoisonMaggotVenomFX>();
    return Spray && Spray->AddViperImpact(Point,Normal,Travel,bBody);
}

void UFPSImpactFXSubsystem::SpawnViperImpact(const FHitResult& Hit,UCameraComponent* ViewCamera,const FViperImpact& Contact)
{
    RenderContact(Hit,ViewCamera,true,true,EContactKind::Standard,&Contact);
}

void UFPSImpactFXSubsystem::SpawnImpact(const FHitResult& Hit, UCameraComponent* ViewCamera, bool bPlaySound, bool bDecal)
{
    RenderContact(Hit,ViewCamera,bPlaySound,bDecal,EContactKind::Standard);
}

void UFPSImpactFXSubsystem::SpawnFerroImpact(const FHitResult& Hit,UCameraComponent* ViewCamera,bool bSparksOnly)
{
    RenderContact(Hit,ViewCamera,!bSparksOnly,!bSparksOnly,bSparksOnly?EContactKind::FerroReplay:EContactKind::Ferro);
}

void UFPSImpactFXSubsystem::SpawnBladeContact(const FHitResult& Hit,UCameraComponent* ViewCamera,bool bWorld)
{
    if(!IsValid(ViewCamera))return;
    // Melee overlaps and sector contacts need not be blocking hits to the collision system.
    FHitResult Contact=Hit;
    Contact.bBlockingHit=true;
    if(Contact.ImpactNormal.IsNearlyZero())
        Contact.ImpactNormal=(ViewCamera->GetComponentLocation()-Contact.ImpactPoint).GetSafeNormal(SMALL_NUMBER,FVector::UpVector);
    RenderContact(Contact,ViewCamera,false,false,bWorld?EContactKind::BladeScenery:EContactKind::BladeBody);
}

void UFPSImpactFXSubsystem::SpawnTorchEmbers(const FVector& Point,const FVector& Normal,UCameraComponent* ViewCamera)
{
    FHitResult Contact;
    Contact.bBlockingHit=true;
    Contact.ImpactPoint=Point;
    Contact.ImpactNormal=Normal;
    RenderContact(Contact,ViewCamera,false,false,EContactKind::Torch);
}

void UFPSImpactFXSubsystem::RenderContact(const FHitResult& Hit,UCameraComponent* ViewCamera,bool bPlaySound,bool bDecal,EContactKind Kind,const FViperImpact* Venom)
{
    if (!bReady || !Hit.bBlockingHit || !IsValid(ViewCamera)) return;
    const bool bFerro=Kind==EContactKind::Ferro || Kind==EContactKind::FerroReplay;
    const bool bBullet=Kind==EContactKind::Standard || Kind==EContactKind::Ferro;
    // Whole-pane break owns its burst/audio. Do not leave a floating bullet decal
    // on glass whose collision and visible surface were just removed by damage.
    if(Hit.GetComponent() && Hit.GetComponent()->ComponentHasTag(TEXT("Glass.Broken")))return;
    const FVector ToHit=Hit.ImpactPoint-ViewCamera->GetComponentLocation();
    const float Distance=ToHit.Size();
    const double Now=GetWorld()->GetTimeSeconds();
    // Reject before surface lookup or any renderer update. ADS retains distant
    // readable hits without making their physical particle sizes enormous.
    const float LensScale=FMath::Clamp(FMath::Tan(FMath::DegreesToRadians(ViewCamera->FieldOfView*.5f)),.28f,1.f);
    const float ApparentDistance=Distance*LensScale;
    if (ApparentDistance>FMath::Max(0.f,FPSImpact::MaxDistance.GetValueOnGameThread())
        || FVector::DotProduct(ToHit,ViewCamera->GetForwardVector()) < -Distance*.1f) return;
    if (BudgetFrame!=GFrameCounter) {BudgetFrame=GFrameCounter;FrameBursts=0;}
    BurstTokens=FMath::Min(8.f,BurstTokens+static_cast<float>(FMath::Max(0.,Now-LastBudgetTime))*FMath::Max(0.f,FPSImpact::BurstsPerSecond.GetValueOnGameThread()));
    LastBudgetTime=Now;
    if (FrameBursts>=8 || BurstTokens<1.f) return;
    // Coalesce overlapping cosmetic hits on the same surface, including catch-up
    // volleys. Never feed this decision back into projectile/damage processing.
    for (const auto& Recent:RecentHits)
        if (Recent.Component==Hit.Component && Now-Recent.Time<.025 && FVector::DistSquared(Recent.Position,Hit.ImpactPoint)<36.f) return;
    RecentHits[RecentCursor]={Hit.Component,Hit.ImpactPoint,Now};
    RecentCursor=(RecentCursor+1)%UE_ARRAY_COUNT(RecentHits);
    ++FrameBursts; BurstTokens-=1.f; Camera=ViewCamera;
    if(Kind==EContactKind::Torch)
    {
        const FVector Normal=Hit.ImpactNormal.GetSafeNormal(SMALL_NUMBER,FVector::UpVector);
        const bool Near=ApparentDistance<FMath::Min(1600.f,FPSImpact::DetailDistance.GetValueOnGameThread());
        const int32 Count=Near?FMath::RandRange(72,90):ApparentDistance<3600.f?32:10;
        const FVector Fan=FMath::VRandCone(Normal,.46f);
        const FVector Drift=FVector::VectorPlaneProject(Fan,Normal)*28.f+FVector::UpVector*16.f;
        bool ChipsAvailable=true, SparksAvailable=true;
        for(int32 I=0;I<Count && ActiveParticles<MaxActiveParticles && (ChipsAvailable||SparksAvailable);++I)
        {
            const auto Type=I%11==0?ETorchDebris::Char:I%4==0?ETorchDebris::Streak:ETorchDebris::Spark;
            // Both spark shapes share slots. A full group cannot free a slot during this burst.
            bool& Available=Type==ETorchDebris::Char?ChipsAvailable:SparksAvailable;
            if(!Available)continue;
            const FVector Offset=FVector::VectorPlaneProject(FMath::VRand(),Normal)*FMath::FRandRange(0.f,3.5f);
            Available=AddTorchDebris(Type,Hit.ImpactPoint+Normal*2.f+Offset,Fan,Drift,Normal);
        }
        return;
    }
    const auto Surface=Venom ? Venom->Surface : ResolveSurface(Hit,Kind==EContactKind::BladeBody);
    // Water bodies and submerged beds own their own splash/ripple FX via URiverPilotFXSubsystem.
    // Strictly suppress dry sparks, dust, rock chips, bullet decals, and dry impact audio.
    if (Surface==EFPSImpactSurface::Water)
    {
        // Registered rivers/Clearwater/fountains already emit in TryBulletCrossing; unregistered
        // SingleLayerWater / tagged water meshes fall back cleanly here (deduplicated in RiverFX).
        if (bBullet)
        {
            if (auto* RiverFX=GetWorld()?GetWorld()->GetSubsystem<URiverPilotFXSubsystem>():nullptr)
            {
                const FVector Normal=Hit.ImpactNormal.GetSafeNormal(SMALL_NUMBER,FVector::UpVector);
                const FVector Incoming=(Hit.TraceEnd-Hit.TraceStart).GetSafeNormal(SMALL_NUMBER,-Normal);
                RiverFX->EmitBulletSplashFallback(Hit.ImpactPoint,Normal,Incoming,35000.f);
            }
        }
        return;
    }
    static const bool TraceLegend=FParse::Param(FCommandLine::Get(),TEXT("KukriCombatWireAudit"));
    if(TraceLegend&&!bFerro&&Kind!=EContactKind::Standard)
        UE_LOG(LogTemp,Display,TEXT("HATCHET_WIRE_SURFACE body=%d surface=%d actor=%s near_actor=%d"),Kind==EContactKind::BladeBody,int32(Surface),*GetNameSafe(Hit.GetActor()),
            Hit.GetActor()&&FVector::DistSquared(Hit.ImpactPoint,Hit.GetActor()->GetActorLocation())<FMath::Square(110.));
    const bool Full=ApparentDistance<FMath::Max(0.f,FPSImpact::DetailDistance.GetValueOnGameThread());
    const bool Far=ApparentDistance>6000.f;
    const FVector Normal=Hit.ImpactNormal.GetSafeNormal(SMALL_NUMBER,FVector::UpVector);
    // The custom burst replaces the normal hard-surface burst and coexists with the
    // ordinary impact response on a character. A replicated trace is cosmetic only.
    if(bFerro)
    {
        const FVector Travel=(Hit.TraceEnd-Hit.TraceStart).GetSafeNormal(SMALL_NUMBER,-Normal);
        AddHardSurfaceSparks(Hit.ImpactPoint+Normal*1.2f,Normal,Travel,Surface,Full,Far,false,true);
        if(Kind==EContactKind::FerroReplay)return;
    }
    const bool bLiquid=Venom && Venom->CanSplash() && FViperImpact::Play(GetWorld(),Hit.ImpactPoint,Normal,
        (Hit.TraceEnd-Hit.TraceStart).GetSafeNormal(SMALL_NUMBER,-Normal),Venom->bMonster);
    if (Surface==EFPSImpactSurface::Flesh)
    {
        // A gameplay sweep can start inside a movement capsule. Place the visible cut on the
        // victim's nearby physics surface without altering the hit submitted for damage.
        FHitResult CutHit;
        const bool Cut=Kind==EContactKind::BladeBody;
        if(Cut)
        {
            CutHit=Hit;
            const FVector Outward=(ViewCamera->GetComponentLocation()-Hit.ImpactPoint).GetSafeNormal(SMALL_NUMBER,Normal);
            const auto* Victim=Cast<ACharacter>(Hit.GetActor());
            auto* Skin=Victim?Victim->GetMesh():nullptr;
            FHitResult SurfaceHit;
            FCollisionQueryParams Query(SCENE_QUERY_STAT(BladeBloodSurface),false);
            if(Skin&&Skin->LineTraceComponent(SurfaceHit,Hit.ImpactPoint+Outward*35.f,Hit.ImpactPoint-Outward*35.f,Query))
            {
                CutHit.ImpactPoint=SurfaceHit.ImpactPoint;
                CutHit.ImpactNormal=SurfaceHit.ImpactNormal;
            }
            else if(Hit.bStartPenetrating && Hit.GetComponent())
            {
                FVector Point;
                if(Hit.GetComponent()->GetClosestPointOnCollision(Hit.ImpactPoint+Outward*(Hit.GetComponent()->Bounds.SphereRadius*2.+5.),Point)>0.f)
                {CutHit.ImpactPoint=Point;CutHit.ImpactNormal=Outward;}
            }
        }
        const FHitResult& Flesh=Cut?CutHit:Hit;
        const FVector SkinNormal=Flesh.ImpactNormal.GetSafeNormal(SMALL_NUMBER,Normal);
        FHitResult Ground;
        const bool bLanding=Distance<4500.f && FindBloodLanding(Flesh,ViewCamera,Now,Ground);
        const FVector Incoming=(Hit.TraceEnd-Hit.TraceStart).GetSafeNormal(SMALL_NUMBER,-Normal);
        const FVector Axis=Cut?(SkinNormal*.76f+FVector::VectorPlaneProject(Incoming,SkinNormal)*.65f).GetSafeNormal(SMALL_NUMBER,SkinNormal):
            (Normal*.72f-Incoming*.28f).GetSafeNormal(SMALL_NUMBER,Normal);
        AddFleshBurst(Flesh,SkinNormal,Axis,Cut,Full&&!bLiquid,Far,bLanding?&Ground:nullptr);
        if (bLanding) AddBloodStain(Ground,Flesh.ImpactPoint,Now);
        if(Full&&Distance<2500.f)
        {
            AddBloodWall(Flesh,Axis,ViewCamera,Now);
        }
        if (bPlaySound) PlayImpactSound(Hit.ImpactPoint,Surface,Distance,Now);
        return;
    }
    if(bLiquid)
    {
        // Replace the spark/dust burst. Keep the original impact sound and surface mark.
        if(bDecal && ApparentDistance<3000.f)AddDecal(Hit,Surface,Now);
        if(bPlaySound)PlayImpactSound(Hit.ImpactPoint,Surface,Distance,Now);
        return;
    }
    const FVector Position=Hit.ImpactPoint+Normal*1.2f;
    const FVector Incoming=(Hit.TraceEnd-Hit.TraceStart).GetSafeNormal(SMALL_NUMBER,-Normal);
    if(!bFerro && (Surface==EFPSImpactSurface::Metal || Surface==EFPSImpactSurface::Stone))
        AddHardSurfaceSparks(Position,Normal,Incoming,Surface,Full,Far,Kind!=EContactKind::Standard);
    const int32 ChipCount=(Surface==EFPSImpactSurface::Flesh||Surface==EFPSImpactSurface::Water)?0:(Full?2:Far?0:1);
    AddParticle(1,Position,Normal,Surface,Far?1.25f:1.f);
    for(int32 I=0;I<ChipCount;++I)AddParticle(2,Position,Normal,Surface,1.f);
    if (bDecal && ApparentDistance<3000.f) AddDecal(Hit,Surface,Now);
    if (bPlaySound) PlayImpactSound(Hit.ImpactPoint,Surface,Distance,Now);
}

void UFPSImpactFXSubsystem::AddHardSurfaceSparks(const FVector& Position,const FVector& Normal,const FVector& Incoming,
    EFPSImpactSurface Surface,bool bFull,bool bFar,bool bMelee,bool bFerro)
{
    float SparkScale=FMath::Clamp(FPSImpact::HardSurfaceSparks.GetValueOnGameThread(),0.f,2.f);
    if(SparkScale<=.01f || ActiveParticles>=MaxActiveParticles-4)return;
    const bool bMetal=Surface==EFPSImpactSurface::Metal;
    const bool bStone=Surface==EFPSImpactSurface::Stone;
    if(!bFerro && !bMetal && !bStone)return;

    // Smart multi-pellet shotgun & heavy-volley throttling: full density on the first hit this
    // frame, tapering cleanly on simultaneous pellets/high occupancy so Group 9 (192 slots) never starves.
    const float VolleyScale=FrameBursts>=4 ? .45f : (FrameBursts>=2 ? .72f : 1.f);
    const float LoadScale=(ActiveParticles>(MaxActiveParticles*72)/100) ? .55f : 1.f;
    SparkScale*=VolleyScale*LoadScale;

    const double Now=GetWorld()->GetTimeSeconds();
    const FVector Reflected=(Incoming-2.f*FVector::DotProduct(Incoming,Normal)*Normal).GetSafeNormal(SMALL_NUMBER,Normal);
    const FVector SprayAxis=(Reflected*.58f+Normal*.42f).GetSafeNormal(SMALL_NUMBER,Normal);
    const int32 GroupStart=FPSImpact::Starts[FPSImpact::TorchGroup];
    const int32 GroupCount=FPSImpact::Counts[FPSImpact::TorchGroup];

    auto AcquireSparkSlot=[&]() -> int32
    {
        if(ActiveParticles>=MaxActiveParticles)return INDEX_NONE;
        for(int32 I=0;I<GroupCount;++I)
        {
            const int32 Idx=(TorchSparkCursor+I)%GroupCount;
            if(Particles[GroupStart+Idx].Life<=0.f)
            {
                TorchSparkCursor=(Idx+1)%GroupCount;
                return GroupStart+Idx;
            }
        }
        return INDEX_NONE;
    };

    if(bFerro)
    {
        // Distribute the bright spines around the plane of the hit. At a glancing
        // angle they lean toward the reflection instead of crossing the surface.
        FRandomStream Stream(int32(GetTypeHash(Position)^uint32(GFrameCounter)));
        FVector U,V;
        Normal.FindBestAxisVectors(U,V);
        const FVector Skim=FVector::VectorPlaneProject(Reflected,Normal);
        const float Phase=Stream.FRandRange(0.f,2.f*PI);
        const float DepthScale=bFar?1.40f:bFull?1.f:1.18f;
        if(!bFar)
        {
            for(int32 I=FPSImpact::Starts[0];I<FPSImpact::Starts[0]+FPSImpact::Counts[0];++I)
            {
                if(Particles[I].Life>0.f)continue;
                auto& P=Particles[I];P=FParticle();
                P.Born=Now;P.Position=Position;P.Velocity=Normal*32.f;
                P.Life=.058f;P.Size=FVector(8.f,11.f,1.f)*DepthScale;
                P.Color=FLinearColor(1.f,.88f,.60f);P.Opacity=1.f;
                ++ActiveParticles;
                break;
            }
        }
        // Use a private random stream so graphics settings never consume gameplay random values.
        const float Density=FMath::Min(1.20f,SparkScale);
        const int32 Runners=FMath::Max(1,FMath::RoundToInt((bFull?5.f:bFar?1.f:3.f)*Density));
        const int32 Spray=FMath::RoundToInt((bFull?14.f:bFar?4.f:8.f)*Density);
        const int32 Embers=FMath::RoundToInt((bFull?8.f:bFar?0.f:3.f)*Density);
        for(int32 I=0;I<Runners+Spray+Embers;++I)
        {
            const int32 Slot=AcquireSparkSlot();
            if(Slot==INDEX_NONE)break;
            const bool Hot=I<Runners;
            const bool Ember=I>=Runners+Spray;
            const float Angle=Phase+(Hot?2.f*PI*float(I)/Runners:2.39996323f*I)+Stream.FRandRange(-.23f,.23f);
            const FVector Radial=U*FMath::Cos(Angle)+V*FMath::Sin(Angle);
            const float Lift=Hot?Stream.FRandRange(.24f,.64f):Stream.FRandRange(.22f,1.55f);
            const FVector Dir=(Radial+Normal*Lift+Skim*(Hot?1.18f:.62f)).GetSafeNormal(SMALL_NUMBER,Normal);
            auto& P=Particles[Slot];P=FParticle();
            P.Born=Now;
            P.Position=Position+Normal*.55f+Radial*Stream.FRandRange(.1f,1.35f);
            P.Velocity=Dir*(Hot?Stream.FRandRange(680.f,980.f):Ember?Stream.FRandRange(105.f,245.f):Stream.FRandRange(285.f,615.f));
            P.Gravity=Hot?-510.f:Ember?-920.f:-730.f;
            P.EmberDrag=Hot?2.4f:Ember?2.8f:4.1f;
            P.Life=Hot?Stream.FRandRange(.16f,.25f):Ember?Stream.FRandRange(.31f,.46f):Stream.FRandRange(.12f,.26f);
            const float Width=Hot?1.18f:Ember?.92f:.72f;
            const float Length=Hot?Stream.FRandRange(11.f,17.f):Ember?Stream.FRandRange(1.5f,3.2f):Stream.FRandRange(4.f,9.f);
            P.Size=FVector(Width*Stream.FRandRange(.83f,1.18f),Length,1.f)*DepthScale;
            P.Color=Hot?FLinearColor(1.f,.87f,.53f):Ember?FLinearColor(1.f,.33f,.035f)
                :FLinearColor(1.f,Stream.FRandRange(.48f,.76f),.12f);
            P.Opacity=Ember?.84f:1.f;
            P.Variation=Stream.FRand();
            P.bHasLandingPlane=true;P.LandingPoint=Position-Normal*1.2f;P.LandingNormal=Normal;
            P.bVelocityStretch=!Ember;
            ++ActiveParticles;
        }
        return;
    }

    // Tier 1: Instantaneous incandescent star-core flash right at the contact point (Group 0).
    if(!bFar)
    {
        const int32 CoreCount=bMetal?(bFull && FrameBursts<=2 ? 2 : 1):1;
        const int32 Start=FPSImpact::Starts[0],End=Start+FPSImpact::Counts[0];
        int32 Spawned=0;
        for(int32 I=Start;I<End&&Spawned<CoreCount&&ActiveParticles<MaxActiveParticles;++I)
        {
            if(Particles[I].Life>0.f)continue;
            auto& P=Particles[I];P=FParticle();
            P.Born=Now;
            P.Position=Position+Normal*.4f;
            const FVector Side=FVector::VectorPlaneProject(FMath::VRand(),Normal);
            P.Velocity=Normal*FMath::FRandRange(18.f,44.f)+Side*FMath::FRandRange(10.f,28.f);
            P.Gravity=0.f;
            P.Life=bMetal?FMath::FRandRange(.044f,.068f):FMath::FRandRange(.036f,.056f);
            const float CoreScale=bMetal?FMath::FRandRange(5.2f,7.8f):FMath::FRandRange(3.2f,4.8f);
            P.Size=FVector(CoreScale,CoreScale*FMath::FRandRange(1.25f,1.75f),1.f);
            P.Color=bMetal?FLinearColor(1.f,.82f,.38f):FLinearColor(1.f,.56f,.14f);
            P.Opacity=bMetal?1.f:.92f;
            ++ActiveParticles;
            ++Spawned;
        }
    }

    // Tier 2 (Metal Full/Mid): 2-3 dramatic fast long "ricochet runner" hero streaks that race outward!
    const int32 HeroCount=bMetal ? FMath::Clamp(FMath::RoundToInt((bFull?3:bFar?0:1)*SparkScale),0,4) : 0;
    for(int32 H=0;H<HeroCount;++H)
    {
        const int32 Slot=AcquireSparkSlot();
        if(Slot==INDEX_NONE)break;
        auto& P=Particles[Slot];P=FParticle();
        P.Born=Now;
        P.Position=Position+Normal*FMath::FRandRange(.4f,1.4f);
        FVector Dir=FMath::VRandCone(Reflected,.42f);
        if(FVector::DotProduct(Dir,Normal)<.14f)
            Dir=(Dir+Normal*(.26f-FVector::DotProduct(Dir,Normal))).GetSafeNormal(SMALL_NUMBER,Normal);
        P.Velocity=Dir*FMath::FRandRange(540.f,840.f);
        P.EmberDrag=FMath::FRandRange(1.75f,2.35f);
        P.Gravity=-520.f;
        P.Life=FMath::FRandRange(.22f,.38f);
        const float W=FMath::FRandRange(1.05f,1.55f);
        const float L=FMath::FRandRange(11.0f,18.0f);
        P.Size=FVector(W,L,1.f);
        P.Color=FLinearColor(1.f,FMath::FRandRange(.70f,.90f),FMath::FRandRange(.22f,.46f));
        P.Opacity=1.f;
        P.Variation=FMath::FRand();
        P.bHasLandingPlane=true;
        P.LandingPoint=Position-Normal*2.2f;
        P.LandingNormal=Normal;
        P.bVelocityStretch=true;
        ++ActiveParticles;
    }

    // Tier 3: Dense velocity-stretched ricochet / flint spark spray along physical reflection cone (Group 9).
    const int32 BaseStreaks=bMetal?(bFull?(bMelee?10:9):bFar?2:5):(bFull?(bMelee?5:5):bFar?1:2);
    const int32 StreakCount=FMath::Clamp(FMath::RoundToInt(BaseStreaks*SparkScale),1,15);
    for(int32 S=0;S<StreakCount;++S)
    {
        const int32 Slot=AcquireSparkSlot();
        if(Slot==INDEX_NONE)break;
        auto& P=Particles[Slot];P=FParticle();
        P.Born=Now;
        P.Position=Position+Normal*FMath::FRandRange(0.2f,1.2f);
        const bool bGrazing=(S%3==0);
        FVector Dir=FMath::VRandCone(bGrazing?Reflected:SprayAxis,bMetal?(bGrazing?.78f:.50f):.68f);
        if(FVector::DotProduct(Dir,Normal)<.12f)
            Dir=(Dir+Normal*(.24f-FVector::DotProduct(Dir,Normal))).GetSafeNormal(SMALL_NUMBER,Normal);
        const float Speed=bMetal?FMath::FRandRange(280.f,560.f):FMath::FRandRange(210.f,440.f);
        P.Velocity=Dir*Speed;
        P.EmberDrag=bMetal?FMath::FRandRange(2.8f,3.8f):FMath::FRandRange(3.0f,4.0f);
        P.Gravity=bMetal?-580.f:-640.f;
        P.Life=bMetal?FMath::FRandRange(.15f,.32f):FMath::FRandRange(.12f,.26f);
        const float W=bMetal?FMath::FRandRange(.90f,1.42f):FMath::FRandRange(.72f,1.12f);
        const float L=bMetal?FMath::FRandRange(6.4f,12.2f):FMath::FRandRange(4.6f,8.4f);
        P.Size=FVector(W,L,1.f);
        P.Color=bMetal
            ?FLinearColor(1.f,FMath::FRandRange(.48f,.78f),FMath::FRandRange(.08f,.26f))
            :FLinearColor(1.f,FMath::FRandRange(.36f,.54f),FMath::FRandRange(.04f,.10f));
        P.Opacity=bMetal?1.f:.96f;
        P.Variation=FMath::FRand();
        P.bHasLandingPlane=true;
        P.LandingPoint=Position-Normal*2.2f;
        P.LandingNormal=Normal;
        P.bVelocityStretch=true;
        ++ActiveParticles;
    }

    // Tier 4: Slower gravity-curling cooling embers cascading downward (Group 9).
    const int32 BaseEmbers=bMetal?(bFull?5:bFar?0:2):(bFull?2:0);
    const int32 EmberCount=FMath::Clamp(FMath::RoundToInt(BaseEmbers*SparkScale),0,7);
    for(int32 E=0;E<EmberCount;++E)
    {
        const int32 Slot=AcquireSparkSlot();
        if(Slot==INDEX_NONE)break;
        auto& P=Particles[Slot];P=FParticle();
        P.Born=Now;
        P.Position=Position+Normal*.6f;
        FVector Dir=FMath::VRandCone((Normal*.72f+FVector::UpVector*.28f).GetSafeNormal(SMALL_NUMBER,Normal),.88f);
        if(FVector::DotProduct(Dir,Normal)<.15f)
            Dir=(Dir+Normal*.35f).GetSafeNormal(SMALL_NUMBER,Normal);
        P.Velocity=Dir*FMath::FRandRange(95.f,225.f)+FVector(0,0,FMath::FRandRange(20.f,60.f));
        P.EmberDrag=FMath::FRandRange(2.0f,2.8f);
        P.Gravity=-720.f;
        P.Life=FMath::FRandRange(.28f,.54f);
        const float W=FMath::FRandRange(.95f,1.45f);
        P.Size=FVector(W,W*FMath::FRandRange(2.0f,3.6f),1.f);
        P.Color=FLinearColor(1.f,FMath::FRandRange(.38f,.62f),.05f);
        P.Opacity=.95f;
        P.Variation=FMath::FRand();
        P.bHasLandingPlane=true;
        P.LandingPoint=Position-Normal*2.2f;
        P.LandingNormal=Normal;
        P.bVelocityStretch=true;
        ++ActiveParticles;
    }
}

void UFPSImpactFXSubsystem::SpawnAmethystImpactSparks(const FVector& Point,const FVector& Normal,UCameraComponent* ViewCamera)
{
    if(!bReady||!GetWorld()||GetWorld()->GetNetMode()==NM_DedicatedServer||!IsValid(ViewCamera)||ActiveParticles>=MaxActiveParticles-16)
        return;
    const FVector To=Point-ViewCamera->GetComponentLocation();
    if(To.SizeSquared()>FMath::Square(6000.))return;
    Camera=ViewCamera;
    const double Now=GetWorld()->GetTimeSeconds();
    const FVector N=Normal.GetSafeNormal(1e-4f,FVector::UpVector);

    // 1) Crisp geometric lattice spark streaks (Group 0: alternating vivid royal-violet & champagne-gold!)
    {
        const int32 Start=FPSImpact::Starts[0],End=Start+FPSImpact::Counts[0];
        int32 Spawned=0;
        for(int32 I=Start;I<End&&Spawned<7&&ActiveParticles<MaxActiveParticles;++I)
        {
            if(Particles[I].Life>0.f)continue;
            auto& P=Particles[I];P=FParticle();
            const FVector Side=FVector::VectorPlaneProject(FMath::VRand(),N).GetSafeNormal();
            // Angular 60-deg crystalline lattice directions around surface normal!
            const float Angle=FMath::DegreesToRadians(Spawned*51.4f+FMath::FRandRange(-12.f,12.f));
            const FVector T1=Side.IsNearlyZero()?FVector::RightVector:Side;
            const FVector T2=FVector::CrossProduct(N,T1).GetSafeNormal();
            const FVector LatticeDir=(N*FMath::FRandRange(0.45f,0.95f)+(T1*FMath::Cos(Angle)+T2*FMath::Sin(Angle))*FMath::FRandRange(0.55f,1.0f)).GetSafeNormal();
            P.Position=Point+N*1.6f;
            P.Born=Now;
            P.Velocity=LatticeDir*FMath::FRandRange(175.f,360.f);
            P.Gravity=-320.f;
            P.Life=FMath::FRandRange(0.14f,0.26f);
            P.Size=FVector(0.55f,FMath::FRandRange(2.4f,5.2f),1.f);
            const bool bGold=(Spawned%3==0);
            P.Color=bGold?FLinearColor(1.0f,0.82f,0.38f):FLinearColor(0.74f,0.20f,1.0f);
            P.Opacity=0.95f;
            ++ActiveParticles;
            ++Spawned;
        }
    }
    // 2) Sharp spinning faceted crystal lattice micro-shards (Group 2: angular 3D crystal splinters!)
    {
        const int32 Start=FPSImpact::Starts[2],End=Start+FPSImpact::Counts[2];
        int32 Spawned=0;
        for(int32 I=Start;I<End&&Spawned<4&&ActiveParticles<MaxActiveParticles;++I)
        {
            if(Particles[I].Life>0.f)continue;
            auto& P=Particles[I];P=FParticle();
            const FVector Side=FVector::VectorPlaneProject(FMath::VRand(),N);
            P.Position=Point+N*1.8f;
            P.Born=Now;
            P.Velocity=N*FMath::FRandRange(95.f,210.f)+Side*FMath::FRandRange(80.f,185.f);
            P.Gravity=-560.f;
            P.Life=FMath::FRandRange(0.18f,0.34f);
            P.Size=FVector(0.24f,0.68f,1.35f);
            P.Rotation=FRotator(FMath::FRandRange(-180.f,180.f),FMath::FRandRange(-180.f,180.f),FMath::FRandRange(-180.f,180.f));
            P.Spin=FRotator(640.f,-520.f,780.f);
            P.Color=(Spawned==0)?FLinearColor(0.96f,0.80f,0.44f):FLinearColor(0.62f,0.18f,0.95f);
            P.Opacity=1.f;
            ++ActiveParticles;
            ++Spawned;
        }
    }
}

void UFPSImpactFXSubsystem::ShedTorchEmbers(const FVector& Point,const FVector& Airflow,UCameraComponent* ViewCamera)
{
    if(!bReady||!IsValid(ViewCamera)||ActiveParticles>=MaxActiveParticles-32)return;
    const FVector To=Point-ViewCamera->GetComponentLocation();
    if(To.SizeSquared()>FMath::Square(1500.)||FVector::DotProduct(To,ViewCamera->GetForwardVector())<0.)return;
    Camera=ViewCamera;
    const FVector Drift=Airflow.GetClampedToMaxSize(95.);
    const FVector Axis=(FVector::UpVector*85.+Drift*.55).GetSafeNormal();
    const int32 Count=FMath::FRand()<.28f?2:1;
    for(int32 I=0;I<Count;++I)
        AddTorchDebris(FMath::FRand()<.24f?ETorchDebris::Char:ETorchDebris::Spark,Point+FMath::VRand()*2.2f,Axis,Drift,FVector::ZeroVector);
}

bool UFPSImpactFXSubsystem::AddTorchDebris(ETorchDebris Type,const FVector& Point,const FVector& Axis,const FVector& Drift,const FVector& SurfaceNormal)
{
    if(ActiveParticles>=MaxActiveParticles)return false;
    const bool Char=Type==ETorchDebris::Char,Streak=Type==ETorchDebris::Streak,Impact=!SurfaceNormal.IsZero();
    const int32 Group=Char?2:FPSImpact::TorchGroup;
    const int32 Count=FPSImpact::Counts[Group],Start=FPSImpact::Starts[Group];
    for(int32 I=0;I<Count;++I)
    {
        const int32 Index=Char?I:(TorchSparkCursor+I)%Count;
        auto& P=Particles[Start+Index];
        if(P.Life>0.f)continue;
        if(!Char)TorchSparkCursor=(Index+1)%Count;
        P=FParticle();
        P.Born=GetWorld()->GetTimeSeconds();P.Position=Point;
        const FVector Direction=FMath::VRandCone(Axis,Impact?(Streak?.65f:1.25f):.47f);
        const float Speed=Impact?(Streak?FMath::FRandRange(245.f,395.f):FMath::FRandRange(72.f,220.f)):FMath::FRandRange(32.f,69.f);
        P.Velocity=Direction*Speed+FVector::UpVector*(Impact?27.f:17.f);
        P.EmberDrag=Streak?2.3f:FMath::FRandRange(1.6f,3.0f);
        P.EmberDrift=Drift;
        P.Gravity=Streak?-215.f:Char?FMath::FRandRange(-88.f,-34.f):FMath::FRandRange(-30.f,22.f);
        if(!Impact)P.EmberDrift.Z+=Char?18.f:31.f;
        P.Life=Streak?FMath::FRandRange(.30f,.55f):Char?FMath::FRandRange(.8f,1.55f):FMath::FRandRange(.54f,1.32f);
        const float Width=(Impact?1.f:.63f)*FMath::FRandRange(.8f,1.55f);
        P.Size=FVector(Width,Width*(Char?1.65f:Streak?6.f:FMath::FRandRange(1.3f,2.4f)),Char?Width*.17f:1.f);
        P.Color=Char?FLinearColor(.23f,.071f,.023f):FLinearColor(1.f,FMath::FRandRange(.42f,.87f),Streak?.16f:.055f);
        P.Opacity=1.f;P.Variation=FMath::FRand();
        P.Rotation=FRotator(P.Variation*160.f,0,0);
        P.Spin=FRotator(170.f+220.f*P.Variation,105.f,220.f-400.f*P.Variation);
        P.bHasLandingPlane=Impact;P.LandingPoint=Point-SurfaceNormal*2.f;P.LandingNormal=SurfaceNormal;
        ++ActiveParticles;
        return true;
    }
    return false;
}

void UFPSImpactFXSubsystem::AddParticle(int32 Group,const FVector& Position,const FVector& Normal,EFPSImpactSurface Surface,float DetailScale)
{
    if(ActiveParticles>=MaxActiveParticles)return;
    const double Now=GetWorld()->GetTimeSeconds();
    const int32 Start=FPSImpact::Starts[Group],End=Start+FPSImpact::Counts[Group];
    int32 Slot=INDEX_NONE;
    for(int32 I=Start;I<End;++I)if(Particles[I].Life<=0.f){Slot=I;break;}
    if(Slot==INDEX_NONE)return; // Full pool drops cosmetic detail; never allocates.
    auto& P=Particles[Slot];P=FParticle();
    P.Position=Position;P.Born=Now;
    FVector Side=FMath::VRand();Side=FVector::VectorPlaneProject(Side,Normal);

    const int32 SurfaceIdx=static_cast<int32>(Surface);
    P.Color=(SurfaceIdx>=0&&SurfaceIdx<UE_ARRAY_COUNT(FPSImpact::DustColors))?FPSImpact::DustColors[SurfaceIdx]:FLinearColor(.5f,.5f,.5f,1.f);
    P.Velocity=Normal*FMath::FRandRange(Group==0?180.f:35.f,Group==0?420.f:100.f)+Side*(Group==0?115.f:45.f);
    P.Rotation=FRotator(FMath::FRandRange(-180.f,180.f),FMath::FRandRange(-180.f,180.f),FMath::FRandRange(-180.f,180.f));
    if(Group==0){P.Life=FMath::FRandRange(.12f,.24f);P.Gravity=-450.f;P.Size=FVector(.65f,FMath::FRandRange(3.f,6.f),1.f);P.Color=FLinearColor(1.f,.56f,.12f);P.Opacity=.95f;}
    else if(Group==1){P.Life=Surface==EFPSImpactSurface::Flesh?.18f:FMath::FRandRange(.26f,.42f);P.Gravity=12.f;P.Size=FVector(Surface==EFPSImpactSurface::Metal?4.f:7.f)*DetailScale;P.Opacity=Surface==EFPSImpactSurface::Glass?.19f:.48f;}
    else
    {
        P.Life=FMath::FRandRange(.22f,.38f);P.Gravity=-650.f;P.Opacity=1.f;
        P.Size=Surface==EFPSImpactSurface::Wood?FVector(.18f,.4f,FMath::FRandRange(1.5f,3.f)):FVector(.45f,.7f,.4f);
        P.Spin=FRotator(500.f,-370.f,650.f);
        if(Surface==EFPSImpactSurface::Glass){P.Size=FVector(.1f,.8f,1.4f);P.Color=FLinearColor(.55f,.65f,.68f);}
    }
    ++ActiveParticles;
}

void UFPSImpactFXSubsystem::AddFleshBurst(const FHitResult& Hit,const FVector& Normal,const FVector& Axis,bool bCut,bool Full,bool Far,const FHitResult* Ground)
{
    const double Now=GetWorld()->GetTimeSeconds();
    for(int32 Group=3;Group<=4;++Group)
    {
        const int32 Requested=Group==3?(Full?3:Far?1:2):(Far?1:Full?11:6);
        auto* Fluid=GetWorld()->GetSubsystem<UFluidPresentationSubsystem>();
        const int32 Wanted=Fluid?Fluid->AllocateDetail(Hit.ImpactPoint,Requested,true):Requested;
        int32 Added=0;
        const int32 Start=FPSImpact::Starts[Group],End=Start+FPSImpact::Counts[Group];
        for(int32 Slot=Start;Slot<End && Added<Wanted && ActiveParticles<MaxActiveParticles;++Slot)
        {
            if(Particles[Slot].Life>0.f)continue;
            auto& P=Particles[Slot];P=FParticle();
            P.Born=Now;
            P.Position=Hit.ImpactPoint+Normal*2.f;
            P.Rotation.Roll=BloodRandom.FRandRange(-180.f,180.f);
            P.Variation=BloodRandom.FRand();
            const FVector Direction=BloodRandom.VRandCone(Axis,FMath::DegreesToRadians(Group==3?36.f:(bCut?24.f:48.f)));
            if(Group==3)
            {
                P.Position+=FVector::VectorPlaneProject(Direction,Normal)*3.f;
                P.Velocity=Direction*BloodRandom.FRandRange(65.f,115.f)+FVector(0,0,14.f);
                P.Life=BloodRandom.FRandRange(.32f,.44f);P.Gravity=-25.f;
                P.Size=FVector(BloodRandom.FRandRange(25.f,33.f)*(Far?1.15f:1.f));
                P.Color=FLinearColor(.34f,.010f,.007f);
                P.Opacity=Added==0?.80f:.48f;
            }
            else
            {
                P.Velocity=Direction*BloodRandom.FRandRange(150.f,290.f)+FVector(0,0,24.f);
                if(bCut)P.Velocity*=1.22f;
                P.Life=BloodRandom.FRandRange(.60f,.88f);P.Gravity=-980.f;
                P.Size=FVector(BloodRandom.FRandRange(1.6f,2.9f),BloodRandom.FRandRange(5.f,9.f),1.f);
                P.Color=FLinearColor(BloodRandom.FRandRange(.23f,.36f),.006f,.004f);
                P.Opacity=.96f;
                if(Ground)
                {
                    P.LandingPoint=Ground->ImpactPoint;P.LandingNormal=Ground->ImpactNormal;
                    P.bHasLandingPlane=true;
                    if(Added<4 && (!bCut||Added>=2))
                    {
                        // A few heavier drops connect the airborne burst to its
                        // queried landing point. Solve the same analytic motion
                        // used in Tick; no per-drop traces or physics bodies.
                        const float Height=FMath::Max(0.f,static_cast<float>(P.Position.Z-Ground->ImpactPoint.Z));
                        const float Flight=FMath::Clamp(FMath::Sqrt(2.f*Height/980.f),.24f,1.1f)*BloodRandom.FRandRange(.96f,1.06f);
                        const float Travel=(1.f-FMath::Exp(-1.6f*Flight))/1.6f;
                        const FVector Spread=FVector::VectorPlaneProject(BloodRandom.VRand()*BloodRandom.FRandRange(2.f,12.f),P.LandingNormal);
                        const FVector Target=P.LandingPoint+Spread+P.LandingNormal*.5f;
                        P.Velocity=(Target-P.Position-FVector(0,0,P.Gravity*.5f*Flight*Flight))/Travel;
                        P.Life=Flight+.18f;
                        P.Size.Y*=.75f;
                    }
                }
            }
            if(Group==4&&Full&&Added<2)
            {
                // Two thin ligaments split in the age-driven mask; use existing drop slots.
                P.Size.X*=.72f;P.Size.Y*=2.1f;
            }
            ++Added;++ActiveParticles;
        }
    }
}

bool UFPSImpactFXSubsystem::FindBloodLanding(const FHitResult& Hit,UCameraComponent* ViewCamera,double Now,FHitResult& Ground)
{
    // At most two queries per accepted burst, globally capped near 11/sec.
    // The vertical fallback reaches the floor below a head/chest hit even when
    // the initial outward ray hits an unsuitable prop or steep wall.
    if(!BloodStainMaterial)return false;
    if(Now-LastBloodStainTime<.09)
    {
        // Closely spaced shots on the same creature share the recent ground
        // result, keeping falling drops connected without extra traces.
        if(Now-LastBloodLandingTime<.18 && LastBloodVictim==Hit.GetActor()
            && IsValid(LastBloodLanding.GetComponent()) && FVector::DistSquared(LastBloodOrigin,Hit.ImpactPoint)<FMath::Square(75.f))
        {Ground=LastBloodLanding;return true;}
        return false;
    }
    LastBloodStainTime=Now;
    const FVector Incoming=(Hit.TraceEnd-Hit.TraceStart).GetSafeNormal(SMALL_NUMBER,-Hit.ImpactNormal);
    const FVector Axis=(Hit.ImpactNormal*.72f-Incoming*.28f).GetSafeNormal();
    const FVector Start=Hit.ImpactPoint+Hit.ImpactNormal*3.f+FVector(0,0,8.f);
    FVector Offset=FVector::VectorPlaneProject(Axis,FVector::UpVector)*FMath::FRandRange(25.f,70.f);
    Offset+=FVector(FMath::FRandRange(-15.f,15.f),FMath::FRandRange(-15.f,15.f),0.f);
    FCollisionQueryParams Params(SCENE_QUERY_STAT(FleshImpactStain),true,Hit.GetActor());
    Params.AddIgnoredActor(ViewCamera->GetOwner());
    for(int32 Attempt=0;Attempt<2;++Attempt)
    {
        const FVector End=Start+(Attempt==0?Offset:FVector::ZeroVector)-FVector(0,0,600.f);
        if(!GetWorld()->LineTraceSingleByChannel(Ground,Start,End,ECC_Visibility,Params))continue;
        UPrimitiveComponent* Component=Ground.GetComponent();
        if(Component && Component->bReceivesDecals && !Component->IsSimulatingPhysics()
            && Ground.ImpactNormal.Z>.35f && !Cast<APawn>(Ground.GetActor()) && !Cast<AVoxelBuildWorld>(Ground.GetActor()))
        {
            LastBloodLanding=Ground;LastBloodOrigin=Hit.ImpactPoint;LastBloodVictim=Hit.GetActor();LastBloodLandingTime=Now;
            return true;
        }
        if(Ground.GetActor() && Cast<APawn>(Ground.GetActor()))Params.AddIgnoredActor(Ground.GetActor());
    }
    return false;
}

void UFPSImpactFXSubsystem::AddBloodWall(const FHitResult& Hit,const FVector& Axis,UCameraComponent* View,double Now)
{
    if(!View||Now-LastBloodWallTime<.12)return;
    auto* Fluid=GetWorld()->GetSubsystem<UFluidPresentationSubsystem>();
    if(Fluid&&!Fluid->ReserveGeometryQueries(1))return;
    LastBloodWallTime=Now;
    FHitResult Wall;FCollisionQueryParams Query(SCENE_QUERY_STAT(BloodWallResidue),true,Hit.GetActor());
    Query.AddIgnoredActor(View->GetOwner());
    const FVector Start=Hit.ImpactPoint+Hit.ImpactNormal*5;
    if(GetWorld()->LineTraceSingleByChannel(Wall,Start,Start+Axis*180.f-FVector(0,0,25),ECC_Visibility,Query))
        if(auto* Component=Wall.GetComponent();Component&&Component->bReceivesDecals&&!Component->IsSimulatingPhysics()
            &&FMath::Abs(Wall.ImpactNormal.Z)<.5f&&!Cast<APawn>(Wall.GetActor())&&!Cast<AVoxelBuildWorld>(Wall.GetActor()))
            AddBloodStain(Wall,Hit.ImpactPoint,Now);
}

void UFPSImpactFXSubsystem::AddBloodStain(const FHitResult& Ground,const FVector& Origin,double Now)
{
    UPrimitiveComponent* Component=Ground.GetComponent();
    int32 Index=INDEX_NONE;
    for(int32 I=0;I<BloodDecalSlots;++I)
        if(BloodDecalUntil[I]>Now && BloodDecals[I]->GetAttachParent()==Component
            && FVector::DistSquared(BloodDecals[I]->GetComponentLocation(),Ground.ImpactPoint)<FMath::Square(25.f))
        {Index=I;break;}
    if(Index!=INDEX_NONE)
    {
        // Repeated hits feed the existing patch instead of suppressing blood
        // or layering identical transparent decals at the same location.
        auto* Existing=BloodDecals[Index].Get();
        const float Growth=FMath::Min(1.13f,34.f/Existing->DecalSize.Y);
        Existing->DecalSize.Y*=Growth;Existing->DecalSize.Z*=Growth;
        Existing->MarkRenderStateDirty();
        FLinearColor Color=Existing->DecalColor;
        const float RemainingFlight=FMath::Max(0.f,Color.G-static_cast<float>(Now));
        Existing->SetFadeIn(RemainingFlight,RemainingFlight>0.f?.09f:0.f);
        Existing->SetFadeOut(RemainingFlight+22.f,6.f,false);Existing->SetLifeSpan(0.f);
        Color.G=static_cast<float>(Now)+RemainingFlight;Existing->SetDecalColor(Color);
        BloodDecalUntil[Index]=Now+RemainingFlight+28.;
        return;
    }
    Index=BloodDecalCursor;BloodDecalCursor=(BloodDecalCursor+1)%BloodDecalSlots;
    auto* Decal=BloodDecals[Index].Get();Decal->SetVisibility(false);
    Decal->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
    const FVector Normal=Ground.ImpactNormal.GetSafeNormal();
    const bool Wall=FMath::Abs(Normal.Z)<.5f;
    const FQuat Rotation=Wall?FRotationMatrix::MakeFromXZ(-Normal,FVector::UpVector).ToQuat()
        :(-Normal).ToOrientationQuat()*FQuat(FVector::ForwardVector,BloodRandom.FRandRange(0.f,2.f*PI));
    const float Radius=BloodRandom.FRandRange(16.f,24.f);
    Decal->DecalSize=FVector(8.f,Radius,Radius*BloodRandom.FRandRange(.85f,1.2f));
    Decal->SetWorldLocationAndRotation(Ground.ImpactPoint+Normal*.3f,Rotation);
    Decal->AttachToComponent(Component,FAttachmentTransformRules::KeepWorldTransform);
    const float Height=FMath::Max(0.f,static_cast<float>(Origin.Z-Ground.ImpactPoint.Z));
    const float Flight=Wall?FMath::Clamp(float(FVector::Dist(Origin,Ground.ImpactPoint))/260.f,.08f,.5f)
        :FMath::Clamp(FMath::Sqrt(2.f*Height/980.f),.24f,1.1f);
    Decal->SetDecalColor(FLinearColor(BloodRandom.FRand(),static_cast<float>(Now)+Flight,Wall?1.f:0.f,1.f));
    Decal->SetFadeIn(Flight,.09f);Decal->SetFadeOut(Flight+22.f,6.f,false);Decal->SetLifeSpan(0.f);
    Decal->SetVisibility(true);BloodDecalUntil[Index]=Now+Flight+28.;
}

void UFPSImpactFXSubsystem::ClearImpactDecalsForComponent(const UPrimitiveComponent* Component)
{
    for(int32 I=0;I<Decals.Num();++I)
        if(IsValid(Decals[I]) && Decals[I]->GetAttachParent()==Component)
        {
            Decals[I]->SetVisibility(false);
            Decals[I]->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
            DecalUntil[I]=0.;
        }
}

void UFPSImpactFXSubsystem::AddDecal(const FHitResult& Hit,EFPSImpactSurface Surface,double Now)
{
    // Broken panes cannot retain impact marks, including hits from melee paths.
    // No projected bullet holes on deforming flesh or loose dirt. No decals on
    // merged destructible buildings: a removed cell would leave a floating mark.
    if(Surface==EFPSImpactSurface::Flesh || Surface==EFPSImpactSurface::Dirt || Surface==EFPSImpactSurface::Glass
        || Surface==EFPSImpactSurface::Water || Surface==EFPSImpactSurface::Unknown
        || Cast<AVoxelBuildWorld>(Hit.GetActor()) || !Hit.GetComponent() || !Hit.GetComponent()->bReceivesDecals)return;
    if(Hit.GetComponent()->ComponentHasTag(TEXT("Glass.Broken")))return;
    const int32 DecalIdx=static_cast<int32>(Surface);
    if(!DecalMaterials.IsValidIndex(DecalIdx))return;
    UMaterialInterface* Material=DecalMaterials[DecalIdx];
    if(!Material)return;
    for(int32 I=0;I<DecalSlots;++I)
        if(DecalUntil[I]>Now && Decals[I]->GetAttachParent()==Hit.GetComponent() && FVector::DistSquared(Decals[I]->GetComponentLocation(),Hit.ImpactPoint)<16.f)return;
    const int32 Index=DecalCursor;DecalCursor=(DecalCursor+1)%DecalSlots;
    auto* Decal=Decals[Index].Get();Decal->SetVisibility(false);
    Decal->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
    Decal->SetDecalMaterial(Material);
    const FVector Normal=Hit.ImpactNormal.GetSafeNormal();
    const FQuat Rotation=(-Normal).ToOrientationQuat()*FQuat(FVector::ForwardVector,FMath::FRandRange(0.f,2.f*PI));
    Decal->DecalSize=FVector(.7f,2.3f,Surface==EFPSImpactSurface::Wood?3.5f:2.3f);
    Decal->SetWorldLocationAndRotation(Hit.ImpactPoint+Normal*.3f,Rotation);
    Decal->AttachToComponent(Hit.GetComponent(),FAttachmentTransformRules::KeepWorldTransform,Hit.BoneName);
    Decal->SetFadeIn(0.f,.025f);Decal->SetFadeOut(6.f,1.f,false);
    // SetFadeOut schedules component destruction even when owner destruction
    // is disabled. Keep the fixed pool alive while retaining the shader fade.
    Decal->SetLifeSpan(0.f);
    Decal->SetVisibility(true);DecalUntil[Index]=Now+7.;
}

void UFPSImpactFXSubsystem::PlayImpactSound(const FVector& Position,EFPSImpactSurface Surface,float Distance,double Now)
{
    if(Distance>6000.f || Now-LastSoundTime<.035)return;
    int32 Slot=INDEX_NONE;
    for(int32 I=0;I<VoiceSlots;++I)if(VoiceUntil[I]<=Now && !Voices[I]->IsPlaying()){Slot=I;break;}
    if(Slot==INDEX_NONE)return; // Preserve playing tails; skip extra impacts.
    const int32 Bank=static_cast<int32>(Surface);
    if(Bank<0 || Bank>=6)return;
    int32 Variant=FMath::RandRange(0,2);if(Variant==LastSoundVariant[Bank])Variant=(Variant+1)%3;
    const bool bTarget=Surface==EFPSImpactSurface::Flesh;
    USoundBase* Sound=bTarget&&GunHitSound?GunHitSound:Sounds[Bank*3+Variant];if(!Sound)return;
    auto* Voice=Voices[Slot].Get();Voice->SetSound(Sound);Voice->SetWorldLocation(Position);
    Voice->SetVolumeMultiplier(bTarget?.85f:(Surface==EFPSImpactSurface::Metal?.28f:.23f));
    Voice->SetPitchMultiplier(FMath::FRandRange(.94f,1.06f));Voice->Play();
    VoiceUntil[Slot]=Now+.45;LastSoundVariant[Bank]=Variant;LastSoundTime=Now;
}

void UFPSImpactFXSubsystem::Tick(float DeltaTime)
{
    const double Now=GetWorld()->GetTimeSeconds();
    const FVector Eye=Camera.IsValid()?Camera->GetComponentLocation():FVector::ZeroVector;
    for(int32 Group=0;Group<ParticleGroups;++Group)
    {
        bool Dirty=false;
        for(int32 Local=0;Local<FPSImpact::Counts[Group];++Local)
        {
            auto& P=Particles[FPSImpact::Starts[Group]+Local];if(P.Life<=0.f)continue;
            Dirty=true;
            const float Age=FMath::Max(0.f,static_cast<float>(Now-P.Born));
            if(Age>=P.Life || !Camera.IsValid())
            {
                P.Life=0.f;--ActiveParticles;
                Transforms[Group][Local].SetScale3D(FVector::ZeroVector);
                continue;
            }
            const float Life=Age/P.Life;
            // Analytic non-colliding motion: no raycasts/Chaos bodies per fragment.
            const bool bMist=Group==3||Group==7,bDrop=Group==4||Group==8;
            const float Drag=bMist?6.f:bDrop?1.6f:Group==1?5.f:P.EmberDrag;
            const float Damping=Drag>0.f?FMath::Exp(-Drag*Age):1.f;
            const float Travel=Drag>0.f?(1.f-Damping)/Drag:Age;
            FVector Position=P.Position+P.Velocity*Travel+FVector(0,0,P.Gravity*.5f*Age*Age);
            if(P.EmberDrag>0.f)
            {
                // Drag transfers the fragment from its launch velocity to the moving air.
                const float Phase=P.Variation*2.f*PI;
                Position+=P.EmberDrift*(Age-Travel)+FVector(FMath::Sin(Phase+5.f*Age),FMath::Cos(Phase+3.7f*Age),0.)*(3.f*Age);
            }
            if(P.bHasLandingPlane && FVector::DotProduct(Position-P.LandingPoint,P.LandingNormal)<.3f)
            {
                P.Life=0.f;--ActiveParticles;Transforms[Group][Local].SetScale3D(FVector::ZeroVector);
                continue;
            }
            const FVector Velocity=P.Velocity*Damping+FVector(0,0,P.Gravity*Age);
            FQuat Rotation=(P.Rotation+P.Spin*Age).Quaternion();
            if(Group!=2 && Group!=5 && Group!=6)
            {
                const FVector Facing=(Eye-Position).GetSafeNormal();
                Rotation=(Group==0 || Group==FPSImpact::TorchGroup || bDrop)?FRotationMatrix::MakeFromZY(Facing,Velocity+P.EmberDrift*(1.f-Damping)).ToQuat()
                    :FRotationMatrix::MakeFromZ(Facing).ToQuat()*FQuat(FVector::UpVector,FMath::DegreesToRadians(P.Rotation.Roll));
            }
            const float SizeScale=Group==1?.65f+Life*1.5f:bMist?.70f+Life*1.25f:1.f;
            FVector Size=P.Size*SizeScale;
            if(P.EmberDrag>0.f)
            {
                Size*=1.f-.78f*FMath::SmoothStep(.42f,1.f,Life);
                if(Group==FPSImpact::TorchGroup)
                {
                    if(P.bVelocityStretch)
                    {
                        const float Stretch=FMath::Clamp(float(Velocity.Size())/340.f,.30f,1.75f);
                        Size.Y*=Stretch;
                        Size.X*=FMath::Lerp(1.f,FMath::InvSqrt(FMath::Max(.35f,Stretch)),.45f);
                    }
                    else
                    {
                        Size.Y*=FMath::Lerp(1.f,.62f,Life);
                    }
                }
            }
            if(bDrop)
            {
                const float Stretch=FMath::Clamp(float(Velocity.Size())/240.f,.55f,1.6f);
                Size.Y*=Stretch*FMath::Lerp(1.f,.40f,Life);
                Size.X*=FMath::InvSqrt(Stretch);
            }
            Transforms[Group][Local]=FTransform(Rotation,Position,Size/100.f);
            float Fade=bDrop?1.f-FMath::SmoothStep(.78f,1.f,Life):Group==2?1.f-FMath::SmoothStep(.5f,1.f,Life):FMath::Square(1.f-Life);
            if(bMist)Fade=FMath::SmoothStep(0.f,.035f,Life)*(1.f-FMath::SmoothStep(.20f,1.f,Life));
            if(P.EmberDrag>0.f)Fade=1.f-FMath::SmoothStep(.26f,1.f,Life);
            const float NearFade=Group>=3&&Group!=FPSImpact::TorchGroup?FMath::SmoothStep(12.f,45.f,static_cast<float>(FVector::Dist(Eye,Position))):1.f;
            const float Cooling=P.EmberDrag>0.f?1.f-.80f*Life:1.f;
            const float Data[]={P.Color.R,P.Color.G*Cooling,P.Color.B*Cooling*Cooling,P.Opacity*Fade*NearFade,Life,P.Variation};
            Renderers[Group]->SetCustomData(Local,MakeArrayView(Data,Group>=3?6:4),false);
        }
        if(Dirty)Renderers[Group]->BatchUpdateInstancesTransforms(0,Transforms[Group],false,true,true);
    }
}

TStatId UFPSImpactFXSubsystem::GetStatId() const
{ RETURN_QUICK_DECLARE_CYCLE_STAT(UFPSImpactFXSubsystem,STATGROUP_Tickables); }

void UFPSImpactFXSubsystem::Deinitialize()
{
    ChainImpactLoad.Reset();
    bReady=false;ActiveParticles=0;
    for(const auto& Renderer:Renderers)if(Renderer)Renderer->DestroyComponent();
    for(const auto& Decal:Decals)if(Decal)Decal->DestroyComponent();
    for(const auto& Decal:BloodDecals)if(Decal)Decal->DestroyComponent();
    for(const auto& Voice:Voices)if(Voice){Voice->Stop();Voice->DestroyComponent();}
    for(const auto& Voice:PounceVoices)if(Voice){Voice->Stop();Voice->DestroyComponent();}
    for(const auto& Voice:SacVoices)if(Voice){Voice->Stop();Voice->DestroyComponent();}
    SacVoices.Reset();
    PounceVoices.Reset();
    Renderers.Reset();Decals.Reset();BloodDecals.Reset();Voices.Reset();SurfaceCache.Reset();Camera.Reset();
    LastBloodLanding=FHitResult();LastBloodVictim.Reset();
    Super::Deinitialize();
}
