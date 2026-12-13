#include "FPSImpactFXSubsystem.h"
#include "../Skills/ChainSlashAssets.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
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

namespace FPSImpact
{
    static TAutoConsoleVariable<float> MaxDistance(TEXT("fps.Impact.MaxDistance"), 12000.f, TEXT("Impact FX cull distance in cm, adjusted for optics."));
    static TAutoConsoleVariable<float> DetailDistance(TEXT("fps.Impact.DetailDistance"), 2500.f, TEXT("Full impact detail distance in cm."));
    static TAutoConsoleVariable<float> BurstsPerSecond(TEXT("fps.Impact.BurstsPerSecond"), 40.f, TEXT("World-wide cosmetic impact rate; no effect on damage."));
    constexpr int32 TorchGroup=9;
    constexpr int32 Starts[] = {0,48,72,104,128,224,228,232,264,424};
    constexpr int32 Counts[] = {48,24,32,24,96,4,4,32,160,192};
    constexpr const TCHAR* Names[] = {TEXT("Metal"),TEXT("Wood"),TEXT("Stone"),TEXT("Dirt"),TEXT("Glass"),TEXT("Flesh")};
    EFPSImpactSurface FromName(const FString& Name)
    {
        const FString S = Name.ToLower();
        if (S.Contains(TEXT("metal")) || S.Contains(TEXT("steel")) || S.Contains(TEXT("iron"))) return EFPSImpactSurface::Metal;
        if (S.Contains(TEXT("wood")) || S.Contains(TEXT("timber")) || S.Contains(TEXT("plank")) || S.Contains(TEXT("bark"))) return EFPSImpactSurface::Wood;
        if (S.Contains(TEXT("glass"))) return EFPSImpactSurface::Glass;
        if (S.Contains(TEXT("flesh")) || S.Contains(TEXT("skin"))) return EFPSImpactSurface::Flesh;
        if (S.Contains(TEXT("dirt")) || S.Contains(TEXT("soil")) || S.Contains(TEXT("mud")) || S.Contains(TEXT("grass")) || S.Contains(TEXT("sand"))) return EFPSImpactSurface::Dirt;
        if (S.Contains(TEXT("stone")) || S.Contains(TEXT("concrete")) || S.Contains(TEXT("rock")) || S.Contains(TEXT("brick")) || S.Contains(TEXT("gravel")) || S.Contains(TEXT("marble"))) return EFPSImpactSurface::Stone;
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
    for (const TCHAR* Name : {TEXT("M_ImpactSparkV1"), TEXT("M_ImpactDustV1"), TEXT("M_ImpactChipV1")})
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
    if (InWorld.GetNetMode() == NM_DedicatedServer) return;
    // Remote players can land a chain hit before the viewer has learned or equipped the skill.
    ChainImpactLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(FSoftObjectPath(ChainSlash::ImpactWave));
    if (!PlaneMesh || !ChipMesh) return;
    for (int32 Group=0; Group<5; ++Group)
        if (!ParticleMaterials[Group]) return;
    for (auto& Surface : SurfaceTypes) Surface = EFPSImpactSurface::Unknown;
    for (const FPhysicalSurfaceName& Surface : UPhysicsSettings::Get()->PhysicalSurfaces)
        if (Surface.Type > SurfaceType_Default && Surface.Type < SurfaceType_Max)
            SurfaceTypes[Surface.Type] = FPSImpact::FromName(Surface.Name.ToString());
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

EFPSImpactSurface UFPSImpactFXSubsystem::ResolveSurface(const FHitResult& Hit,bool bBodyContact)
{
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
        const auto Surface = SurfaceForObject(Component);
        if (Surface != EFPSImpactSurface::Unknown) return Surface;
        // Landscape / authored procedural ground remain dirt without a tagged layer.
        const FString ClassName=Component->GetClass()->GetName();
        if (ClassName.Contains(TEXT("Landscape")) || (Actor && Actor->GetClass()->GetFName()==TEXT("TemperateHillsWorld"))) return EFPSImpactSurface::Dirt;
    }
    return EFPSImpactSurface::Stone;
}

void UFPSImpactFXSubsystem::SpawnImpact(const FHitResult& Hit, UCameraComponent* ViewCamera, bool bPlaySound, bool bDecal)
{
    RenderContact(Hit,ViewCamera,bPlaySound,bDecal,EContactKind::Standard);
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

void UFPSImpactFXSubsystem::RenderContact(const FHitResult& Hit,UCameraComponent* ViewCamera,bool bPlaySound,bool bDecal,EContactKind Kind)
{
    if (!bReady || !Hit.bBlockingHit || !IsValid(ViewCamera)) return;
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
    const auto Surface=ResolveSurface(Hit,Kind==EContactKind::BladeBody);
    static const bool TraceLegend=FParse::Param(FCommandLine::Get(),TEXT("KukriCombatWireAudit"));
    if(TraceLegend&&Kind!=EContactKind::Standard)
        UE_LOG(LogTemp,Display,TEXT("HATCHET_WIRE_SURFACE body=%d surface=%d actor=%s near_actor=%d"),Kind==EContactKind::BladeBody,int32(Surface),*GetNameSafe(Hit.GetActor()),
            Hit.GetActor()&&FVector::DistSquared(Hit.ImpactPoint,Hit.GetActor()->GetActorLocation())<FMath::Square(110.));
    const bool Full=ApparentDistance<FMath::Max(0.f,FPSImpact::DetailDistance.GetValueOnGameThread());
    const bool Far=ApparentDistance>6000.f;
    const FVector Normal=Hit.ImpactNormal.GetSafeNormal(SMALL_NUMBER,FVector::UpVector);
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
        AddFleshBurst(Flesh,SkinNormal,Axis,Cut,Full,Far,bLanding?&Ground:nullptr);
        if (bLanding) AddBloodStain(Ground,Flesh.ImpactPoint,Now);
        if(Full&&Distance<2500.f)
        {
            AddBloodWall(Flesh,Axis,ViewCamera,Now);
        }
        if (bPlaySound) PlayImpactSound(Hit.ImpactPoint,Surface,Distance,Now);
        return;
    }
    const FVector Position=Hit.ImpactPoint+Normal*1.2f;
    int32 SparkCount=Surface==EFPSImpactSurface::Metal?(Full?5:Far?1:2):0;
    if(Kind!=EContactKind::Standard)
    {
        if(Surface==EFPSImpactSurface::Metal)SparkCount=Full?8:Far?1:3;
        else if(Surface==EFPSImpactSurface::Stone)SparkCount=Full?3:1;
    }
    const int32 ChipCount=Surface==EFPSImpactSurface::Flesh?0:(Full?2:Far?0:1);
    for(int32 I=0;I<SparkCount;++I)AddParticle(0,Position,Normal,Surface,1.f);
    AddParticle(1,Position,Normal,Surface,Far?1.25f:1.f);
    for(int32 I=0;I<ChipCount;++I)AddParticle(2,Position,Normal,Surface,1.f);
    if (bDecal && ApparentDistance<3000.f) AddDecal(Hit,Surface,Now);
    if (bPlaySound) PlayImpactSound(Hit.ImpactPoint,Surface,Distance,Now);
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

    P.Color=FPSImpact::DustColors[static_cast<uint8>(Surface)];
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
        || Cast<AVoxelBuildWorld>(Hit.GetActor()) || !Hit.GetComponent() || !Hit.GetComponent()->bReceivesDecals)return;
    if(Hit.GetComponent()->ComponentHasTag(TEXT("Glass.Broken")))return;
    UMaterialInterface* Material=DecalMaterials[static_cast<uint8>(Surface)];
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
    const int32 Bank=static_cast<uint8>(Surface);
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
                if(Group==FPSImpact::TorchGroup)Size.Y*=FMath::Lerp(1.f,.62f,Life);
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
