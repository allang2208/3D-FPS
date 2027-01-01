#include "DemolisherBombProjectile.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "BellowSacCameraShake.h"
#include "ExplosiveWarningSubsystem.h"
#include "FPSCombatHealthComponent.h"
#include "MonsterTargeting.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/FPSFireballProjectile.h"
#include "../Skills/FPSIceWall.h"
#include "../Skills/MeteorAssets.h"
#include "../Weapons/FPSImpactFXSubsystem.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "../WorldGeneration/GrassDeform/GrassDeformSubsystem.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/DecalComponent.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkinnedMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "DynamicMesh/DynamicMeshAttributeSet.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/Controller.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
bool IsDemolisherWarningSceneSurface(const FHitResult& Hit)
{
    const UPrimitiveComponent* Component = Hit.GetComponent();
    if (!Component || Hit.bStartPenetrating || Cast<USkinnedMeshComponent>(Component)
        || Component->GetCollisionResponseToChannel(ECC_Visibility) != ECR_Block)
        return false;
    const auto IsUnit = [](const AActor* Actor)
    { return Actor && (Actor->IsA<APawn>() || Actor->FindComponentByClass<UFPSCombatHealthComponent>()); };
    const AActor* Actor = Component->GetOwner();
    for (int32 Depth = 0; Actor && Depth < 8; ++Depth, Actor = Actor->GetOwner())
        if (IsUnit(Actor)) return false;
    Actor = Component->GetOwner();
    for (int32 Depth = 0; Actor && Depth < 8; ++Depth, Actor = Actor->GetAttachParentActor())
        if (IsUnit(Actor)) return false;
    return true;
}

void ConfigureFusePointLight(UPointLightComponent* Light)
{
    if (!Light) return;
    Light->SetMobility(EComponentMobility::Movable);
    Light->SetCastShadows(false);
    Light->SetCastVolumetricShadow(false);
    Light->SetUseInverseSquaredFalloff(false);
    Light->SetIntensityUnits(ELightUnits::Unitless);
    Light->SetLightFalloffExponent(7.5f);
    Light->SetInverseExposureBlend(0.76f);
    Light->SetIntensity(2.4f);
    Light->SetLightColor(FLinearColor(1.0f, 0.45f, 0.12f));
    Light->SetAttenuationRadius(480.f);
    Light->SetSourceRadius(8.f);
    Light->SetSoftSourceRadius(16.f);
    Light->SetSpecularScale(0.18f);
    Light->SetVolumetricScatteringIntensity(0.f);
    Light->SetMaxDrawDistance(3400.f);
    Light->SetMaxDistanceFadeRange(700.f);
}
} // namespace

ADemolisherScorchMark::ADemolisherScorchMark()
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = false;

    RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
    RootComponent = RootScene;

    ScorchDecal = CreateDefaultSubobject<UDecalComponent>(TEXT("ScorchDecal"));
    ScorchDecal->SetupAttachment(RootScene);
    ScorchDecal->SetFadeScreenSize(0.002f);

    BlastFlash = CreateDefaultSubobject<UPointLightComponent>(TEXT("BlastFlash"));
    BlastFlash->SetupAttachment(RootScene);
    BlastFlash->SetMobility(EComponentMobility::Movable);
    BlastFlash->SetCastShadows(false);
    BlastFlash->SetCastVolumetricShadow(false);
    BlastFlash->SetIntensityUnits(ELightUnits::Lumens);
    BlastFlash->SetLightColor(FLinearColor(1.0f, 0.44f, 0.10f));
    BlastFlash->SetIntensity(0.f);
    BlastFlash->SetVolumetricScatteringIntensity(0.f);
    BlastFlash->SetMaxDrawDistance(4200.f);
}

void ADemolisherScorchMark::InitScorch(const FVector& GroundPoint, const FVector& GroundNormal, float RadiusCM, bool bSelfDestructTier)
{
    const FVector N = GroundNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
    SetActorLocation(GroundPoint + N * 3.f);
    SetActorRotation(FRotationMatrix::MakeFromX(-N).Rotator());

    Age = 0.f;
    TotalLife = bSelfDestructTier ? 4.8f : 3.2f;
    HeatCoolDuration = bSelfDestructTier ? 1.45f : 0.90f;
    FadeStart = bSelfDestructTier ? 1.95f : 1.15f;
    InitialHeat = bSelfDestructTier ? 1.0f : 0.82f;
    PeakFlashLumens = bSelfDestructTier ? 28000.f : 15000.f;

    const float DecalR = FMath::Max(110.f, RadiusCM * (bSelfDestructTier ? 0.88f : 0.80f));
    if (ScorchDecal)
    {
        ScorchDecal->DecalSize = FVector(64.f, DecalR, DecalR);
        if (auto* ScorchMat = LoadObject<UMaterialInterface>(nullptr, MeteorSpellAssets::Scorch))
        {
            ScorchDecal->SetDecalMaterial(ScorchMat);
            ScorchMID = ScorchDecal->CreateDynamicMaterialInstance();
            if (ScorchMID)
            {
                ScorchMID->SetVectorParameterValue(TEXT("ImpactCenter"), FLinearColor(GroundPoint));
                ScorchMID->SetVectorParameterValue(TEXT("SurfaceNormal"), FLinearColor(N));
                ScorchMID->SetScalarParameterValue(TEXT("ImpactSeed"), FMath::FRand());
                ScorchMID->SetScalarParameterValue(TEXT("ImpactHeat"), InitialHeat);
                ScorchMID->SetScalarParameterValue(TEXT("ScarFade"), 1.f);
            }
        }
    }
    if (BlastFlash)
    {
        BlastFlash->SetWorldLocation(GroundPoint + N * 48.f);
        BlastFlash->SetAttenuationRadius(FMath::Max(420.f, RadiusCM * 2.15f));
        BlastFlash->SetIntensity(PeakFlashLumens);
    }
    SetLifeSpan(TotalLife + 0.1f);
}

void ADemolisherScorchMark::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    Age += FMath::Max(0.f, DeltaSeconds);

    if (BlastFlash && BlastFlash->IsVisible())
    {
        const float FlashFade = FMath::Exp(-Age * 14.5f) * FMath::Clamp((0.30f - Age) / 0.08f, 0.f, 1.f);
        BlastFlash->SetIntensity(PeakFlashLumens * FlashFade);
        if (Age >= 0.32f)
        {
            BlastFlash->SetIntensity(0.f);
            BlastFlash->SetVisibility(false);
        }
    }

    if (ScorchMID)
    {
        const float HeatT = FMath::Clamp(1.f - Age / FMath::Max(0.1f, HeatCoolDuration), 0.f, 1.f);
        const float Heat = InitialHeat * HeatT * HeatT;
        const float FadeSpan = FMath::Max(0.2f, TotalLife - FadeStart);
        const float FadeAlpha = (Age <= FadeStart) ? 1.f : FMath::Clamp(1.f - (Age - FadeStart) / FadeSpan, 0.f, 1.f);
        const float SmoothFade = FadeAlpha * FadeAlpha * (3.f - 2.f * FadeAlpha);
        ScorchMID->SetScalarParameterValue(TEXT("ImpactHeat"), Heat);
        ScorchMID->SetScalarParameterValue(TEXT("ScarFade"), SmoothFade);
    }

    if (Age >= TotalLife)
        Destroy();
}

UMaterialInterface* ADemolisherBombProjectile::ResolveWarningZoneMaterial()
{
    if (auto* V2 = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/Demolisher/Materials/M_ExplosiveWarningZone.M_ExplosiveWarningZone")))
        return V2;
    return LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/BellowSacLobber/V02/Projectile/M_BellowRuptureRing.M_BellowRuptureRing"));
}

void ADemolisherBombProjectile::UpdateGroundWarningMaterial(UDynamicMeshComponent* TargetRing, float FuseProgress, float UrgencyTier, float RadiusCM)
{
    if (!TargetRing) return;
    TargetRing->SetCustomPrimitiveDataFloat(0, FMath::Clamp(FuseProgress, 0.f, 1.f));
    TargetRing->SetCustomPrimitiveDataFloat(1, FMath::Clamp(UrgencyTier, 0.f, 1.f));
    TargetRing->SetCustomPrimitiveDataFloat(2, FMath::Max(80.f, RadiusCM));
}

ADemolisherBombProjectile::ADemolisherBombProjectile()
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = true;
    SetReplicateMovement(true);
    SetNetUpdateFrequency(30.f);

    RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
    RootComponent = RootScene;

    BombMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BombMesh"));
    BombMesh->SetupAttachment(RootScene);
    BombMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    BombMesh->SetGenerateOverlapEvents(false);
    BombMesh->SetCanEverAffectNavigation(false);
    BombMesh->SetCastShadow(false);
    BombMesh->bReceivesDecals = false;
    BombMesh->bAffectDistanceFieldLighting = false;
    BombMesh->SetVisibleInRayTracing(false);
    BombMesh->SetCullDistance(5000.f);

    WarningRing = CreateDefaultSubobject<UDynamicMeshComponent>(TEXT("WarningRing"));
    WarningRing->SetupAttachment(RootScene);
    WarningRing->SetAbsolute(true, true, true);
    WarningRing->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    WarningRing->SetGenerateOverlapEvents(false);
    WarningRing->SetCanEverAffectNavigation(false);
    WarningRing->SetCastShadow(false);
    WarningRing->bReceivesDecals = false;
    WarningRing->SetVisibleInRayTracing(false);
    WarningRing->bAffectDistanceFieldLighting = false;
    WarningRing->SetCullDistance(5500.f);
    if (WarningRingMaterial) WarningRing->SetMaterial(0, WarningRingMaterial);
    WarningRing->SetVisibility(false);

    FuseLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FuseLight"));
    FuseLight->SetupAttachment(RootScene);
    FuseLight->SetRelativeLocation(FVector(0.f, 0.f, 16.f));
    ConfigureFusePointLight(FuseLight);

    FuseAudio = CreateDefaultSubobject<UAudioComponent>(TEXT("FuseAudio"));
    FuseAudio->SetupAttachment(RootScene);
    FuseAudio->SetAutoActivate(false);
    FuseAudio->bAutoDestroy = false;
    FuseAudio->bOverrideAttenuation = true;
    FSoundAttenuationSettings Atten;
    Atten.bAttenuate = true;
    Atten.bSpatialize = true;
    Atten.DistanceAlgorithm = EAttenuationDistanceModel::Linear;
    Atten.AttenuationShapeExtents = FVector(160.f);
    Atten.FalloffDistance = 1200.f;
    Atten.bEnableOcclusion = true;
    Atten.OcclusionVolumeAttenuation = 0.45f;
    FuseAudio->SetAttenuationOverrides(Atten);
}

void ADemolisherBombProjectile::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ADemolisherBombProjectile, BlastRadius);
    DOREPLIFETIME(ADemolisherBombProjectile, FuseSeconds);
    DOREPLIFETIME(ADemolisherBombProjectile, SurfaceNormal);
    DOREPLIFETIME(ADemolisherBombProjectile, ContactPoint);
    DOREPLIFETIME(ADemolisherBombProjectile, bSceneContact);
    DOREPLIFETIME(ADemolisherBombProjectile, bSettledOnGround);
    DOREPLIFETIME(ADemolisherBombProjectile, BornAt);
    DOREPLIFETIME(ADemolisherBombProjectile, ContactAt);
    DOREPLIFETIME(ADemolisherBombProjectile, BurstAt);
}

void ADemolisherBombProjectile::BeginPlay()
{
    Super::BeginPlay();
    if (GetNetMode() == NM_DedicatedServer)
    {
        if (FuseLight)
        {
            FuseLight->SetVisibility(false);
            FuseLight->SetComponentTickEnabled(false);
        }
        return;
    }
    if (!ProjectileMeshAsset)
        ProjectileMeshAsset = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Monsters/MineZombies/Demolisher/Props/SM_DemolisherDynamite_Projectile.SM_DemolisherDynamite_Projectile"));
    if (BombMesh && ProjectileMeshAsset && !BombMesh->GetStaticMesh())
        BombMesh->SetStaticMesh(ProjectileMeshAsset);
    if (!WarningRingMaterial)
        WarningRingMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Monsters/MineZombies/Demolisher/Materials/M_ExplosiveWarningZone.M_ExplosiveWarningZone"));
    if (WarningRing && WarningRingMaterial)
        WarningRing->SetMaterial(0, WarningRingMaterial);
    if (!ContactSound)
        ContactSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/BellowSacLobber/V04/Audio/S_BellowContact.S_BellowContact"));
    if (!FuseSizzleSound)
        FuseSizzleSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Skills/FireMagic20260921/S_MeteorBurn.S_MeteorBurn"));
    if (BombMesh && BombMesh->GetNumMaterials() > 4)
        FuseEmberMID = BombMesh->CreateAndSetMaterialInstanceDynamic(4);
    if (auto* Registry = GetWorld()->GetSubsystem<UExplosiveWarningSubsystem>())
        Registry->RegisterThreat(this);
}

void ADemolisherBombProjectile::EndPlay(const EEndPlayReason::Type Reason)
{
    if (UWorld* World = GetWorld())
        if (auto* Registry = World->GetSubsystem<UExplosiveWarningSubsystem>())
            Registry->UnregisterThreat(this);
    if (FuseAudio) FuseAudio->Stop();
    Super::EndPlay(Reason);
}

double ADemolisherBombProjectile::Clock() const
{
    const UWorld* World = GetWorld();
    if (!World) return 0.0;
    const AGameStateBase* GS = World->GetGameState();
    return GS ? GS->GetServerWorldTimeSeconds() : World->GetTimeSeconds();
}

float ADemolisherBombProjectile::FuseRemaining() const
{
    return IsArmed() ? FMath::Max(0.f, FuseSeconds - float(Clock() - ContactAt)) : FuseSeconds;
}

float ADemolisherBombProjectile::FuseProgress() const
{
    return IsArmed() ? FMath::Clamp(1.f - FuseRemaining() / FMath::Max(0.01f, FuseSeconds), 0.f, 1.f) : 0.f;
}

bool ADemolisherBombProjectile::ExposureTo(APawn* Player, float& OutDistance) const
{
    if (!Player || !GetWorld()) { OutDistance = BIG_NUMBER; return false; }
    const APawn* ContactPawn = MonsterTargeting::ContactBody(Player);
    FVector Closest = ContactPawn->GetActorLocation();
    if (const auto* Shape = Cast<UPrimitiveComponent>(ContactPawn->GetRootComponent()))
        Shape->GetClosestPointOnCollision(GetActorLocation(), Closest);
    OutDistance = FVector::Dist(GetActorLocation(), Closest);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(DemolisherBombExposure), false, this);
    Query.AddIgnoredActor(Player);
    if (ContactPawn != Player) Query.AddIgnoredActor(ContactPawn);
    const FVector TraceStart = GetActorLocation() + SurfaceNormal.GetSafeNormal() * 14.f;
    return !RangedAttackQuery::LineTraceTest(GetWorld(), DamageSource.Get(), TraceStart, Closest, ECC_Visibility, Query);
}

void ADemolisherBombProjectile::Launch(APawn* Source, const FVector& LaunchVelocity, float InBlastDamage, float InBlastRadius, float InFuseSeconds)
{
    SetOwner(Source);
    SetInstigator(Source);
    DamageSource = Source;
    DamageController = Source ? Source->GetController() : nullptr;
    Velocity = LaunchVelocity;
    AngularVelocity = FRotator(FMath::FRandRange(360.f, 520.f), FMath::FRandRange(-180.f, 180.f), FMath::FRandRange(-140.f, 140.f));
    BounceCount = 0;
    bSettledOnGround = false;
    BlastDamage = FMath::Max(1.f, InBlastDamage);
    BlastRadius = FMath::Clamp(InBlastRadius, 120.f, 650.f);
    FuseSeconds = FMath::Clamp(InFuseSeconds, 0.35f, 5.f);
    BornAt = Clock();
    ContactAt = -1.0;
    BurstAt = -1.0;
    SetLifeSpan(FuseSeconds + 5.5f);
    ForceNetUpdate();
}

bool ADemolisherBombProjectile::SweepFlight(UWorld* World, const AActor* Ignore, const AActor* Shooter, const FVector& Start, const FVector& End, FHitResult& OutHit)
{
    if (!World) return false;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(DemolisherBombFlight), false, Ignore);
    if (Shooter) Query.AddIgnoredActor(Shooter);
    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_WorldStatic);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    Objects.AddObjectTypesToQuery(ECC_Pawn);
    Objects.AddObjectTypesToQuery(ECC_PhysicsBody);
    TArray<FHitResult> Contacts;
    RangedAttackQuery::SweepObjects(World, Shooter, Contacts, Start, End, FQuat::Identity, Objects, FCollisionShape::MakeSphere(CollisionRadius), Query);
    bool bFound = false;
    for (const FHitResult& Contact : Contacts)
    {
        const UPrimitiveComponent* Comp = Contact.GetComponent();
        const APawn* Pawn = Cast<APawn>(Contact.GetActor());
        const bool bOpponentBody = Pawn && MonsterTargeting::IsOpponentPawn(Pawn) && Comp == Pawn->GetRootComponent();
        const auto* IceWall = Cast<AFPSIceWall>(Contact.GetActor());
        const bool bSolidIceWall = IceWall && IceWall->IsSolid();
        if (!Comp || (!bOpponentBody && !bSolidIceWall && Comp->GetCollisionResponseToChannel(ECC_Visibility) != ECR_Block))
            continue;
        // Ignore allied monsters in flight so squadmates never prematurely block a thrown bomb!
        if (Pawn && !bOpponentBody) continue;
        if (!bFound || Contact.Time < OutHit.Time)
        {
            OutHit = Contact;
            bFound = true;
        }
    }
    return bFound;
}

void ADemolisherBombProjectile::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (HasAuthority() && BurstAt < 0.0)
    {
        float Remaining = FMath::Max(DeltaSeconds, 0.f);
        const float GravZ = GetWorld()->GetGravityZ();
        const FVector Gravity(0.f, 0.f, GravZ);
        constexpr float RestOffsetCM = 4.3f; // Exact 3-stick bundle half-thickness so it lies flush on ground (zero hover!)

        while (Remaining > UE_SMALL_NUMBER && !bSettledOnGround)
        {
            const float Dt = FMath::Min(Remaining, 1.f / 60.f);
            Remaining -= Dt;

            const FVector Start = GetActorLocation();
            const FVector End = Start + Velocity * Dt + Gravity * (0.5f * Dt * Dt);
            FHitResult Hit;
            if (SweepFlight(GetWorld(), this, DamageSource.Get(), Start, End, Hit))
            {
                const FVector Normal = Hit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
                const bool bHitPawn = Hit.GetActor() && Hit.GetActor()->IsA<APawn>();
                const bool bHitWalkableFloor = (Normal.Z >= 0.55f) && !bHitPawn;

                // Arm fuse immediately on very first contact (wall, player, or floor), never sticking in mid-air!
                if (ContactAt < 0.0)
                {
                    ContactAt = Clock();
                    SurfaceNormal = Normal;
                    ContactPoint = Hit.ImpactPoint;
                    bSceneContact = IsDemolisherWarningSceneSurface(Hit);
                    ForceNetUpdate();
                }

                const float Vn = FVector::DotProduct(Velocity, Normal);
                const FVector Vt = Velocity - Normal * Vn;

                if (!bHitWalkableFloor)
                {
                    // Wall / pillar / player body hit -> physically bounce/deflect & keep falling to the floor!
                    if (bHitPawn)
                    {
                        Velocity = Vt * 0.18f + Normal * FMath::Clamp(-Vn * 0.18f, 35.f, 130.f);
                    }
                    else
                    {
                        Velocity = Vt * 0.48f + Normal * FMath::Max(30.f, -Vn * 0.30f);
                    }
                    AngularVelocity = AngularVelocity * 0.65f;
                    SetActorLocation(Hit.ImpactPoint + Normal * (RestOffsetCM + 0.5f));
                }
                else
                {
                    // Walkable floor hit -> weighty 1-2 low hops, brief rolling friction, then lie flat on its side flush on floor!
                    SurfaceNormal = Normal;
                    ContactPoint = Hit.ImpactPoint;
                    bSceneContact = IsDemolisherWarningSceneSurface(Hit);

                    if (-Vn > 150.f && BounceCount < 2)
                    {
                        const float Restitution = (BounceCount == 0) ? 0.25f : 0.13f;
                        Velocity = Vt * 0.52f + Normal * (-Vn * Restitution);
                        AngularVelocity = AngularVelocity * 0.50f;
                        ++BounceCount;
                        SetActorLocation(Hit.ImpactPoint + Normal * (RestOffsetCM + 0.4f));
                        ForceNetUpdate();
                    }
                    else
                    {
                        // Floor roll / slide friction until resting dead-flat on ground
                        const FVector FlatVel = FVector::VectorPlaneProject(Vt, Normal);
                        const float FlatSpeed = FlatVel.Size();
                        const float NextSpeed = FMath::Max(0.f, FlatSpeed - 620.f * Dt);
                        if (NextSpeed <= 28.f)
                        {
                            // Lay 3-stick bundle (length along local +Z) horizontally flat on its side flush on the floor!
                            FVector LayDir = FlatSpeed > 5.f
                                ? FlatVel.GetSafeNormal()
                                : FVector::VectorPlaneProject(GetActorUpVector(), Normal).GetSafeNormal();
                            if (LayDir.IsNearlyZero())
                                LayDir = FVector::VectorPlaneProject(FVector::ForwardVector, Normal).GetSafeNormal(UE_SMALL_NUMBER, FVector::RightVector);

                            SetActorLocation(Hit.ImpactPoint + Normal * RestOffsetCM);
                            SetActorRotation(FRotationMatrix::MakeFromXZ(Normal, LayDir).Rotator());
                            Velocity = FVector::ZeroVector;
                            AngularVelocity = FRotator::ZeroRotator;
                            bSettledOnGround = true;
                            ForceNetUpdate();
                        }
                        else
                        {
                            const FVector RollDir = FlatVel / FlatSpeed;
                            Velocity = RollDir * NextSpeed;
                            SetActorLocation(Hit.ImpactPoint + Normal * (RestOffsetCM + 0.15f));
                            // Gently roll along floor tangent while remaining horizontal
                            const FRotator FlatRot = FRotationMatrix::MakeFromXZ(Normal, RollDir).Rotator();
                            SetActorRotation(FMath::RInterpTo(GetActorRotation(), FlatRot, Dt, 16.f));
                        }
                    }
                }
            }
            else
            {
                SetActorLocation(End);
                Velocity += Gravity * Dt;
                if (!AngularVelocity.IsNearlyZero())
                    AddActorWorldRotation(AngularVelocity * Dt);
            }
        }

        // Safety ground snap if settled flag not reached after 4s of freefall into void
        if (ContactAt < 0.0 && (Clock() - BornAt) >= 4.0)
        {
            ContactAt = Clock();
            SurfaceNormal = FVector::UpVector;
            ContactPoint = GetActorLocation();
            bSceneContact = false;
            Velocity = FVector::ZeroVector;
            bSettledOnGround = true;
            ForceNetUpdate();
        }
        if (ContactAt >= 0.0 && (Clock() - ContactAt) >= double(FuseSeconds))
            Detonate();
    }
    Present(DeltaSeconds);
}

void ADemolisherBombProjectile::Detonate()
{
    if (!HasAuthority() || BurstAt >= 0.0) return;
    BurstAt = Clock();
    ForceNetUpdate();
    SetLifeSpan(1.0f);

    ApplyHostileBlastDamage(
        GetWorld(),
        GetActorLocation() + SurfaceNormal.GetSafeNormal() * 14.f,
        BlastRadius,
        BlastDamage,
        0.35f,
        480.f,
        160.f,
        DamageController.Get(),
        DamageSource.IsValid() ? DamageSource.Get() : static_cast<AActor*>(this),
        this);
}

void ADemolisherBombProjectile::Present(float DeltaSeconds)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    const double Now = Clock();

    if (BurstAt >= 0.0)
    {
        if (BombMesh) BombMesh->SetVisibility(false, false);
        if (WarningRing) WarningRing->SetVisibility(false);
        if (FuseLight) FuseLight->SetVisibility(false);
        if (FuseAudio) FuseAudio->Stop();
        if (!bBurstPresented)
        {
            bBurstPresented = true;
            if (Now - BurstAt < 0.45)
            {
                SpawnExplosionPresentation(GetWorld(), GetActorLocation(), SurfaceNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector), BlastRadius, false, this);
            }
        }
        return;
    }

    const float Age = FMath::Max(0.f, float(Now - BornAt));
    if (ContactAt >= 0.0)
    {
        if (!bContactPresented)
        {
            bContactPresented = true;
            if (Now - ContactAt < 0.25 && ContactSound)
                ColdSteelSpatialAudio::PlayAtLocation(this, ContactSound, GetActorLocation(), EColdSteelAudioTier::HeavyDefense, 0.9f, FMath::FRandRange(0.92f, 1.06f));
            if (FuseAudio && FuseSizzleSound && !FuseAudio->IsPlaying())
            {
                FuseAudio->SetSound(FuseSizzleSound);
                FuseAudio->SetVolumeMultiplier(0.32f);
                FuseAudio->SetPitchMultiplier(1.35f);
                FuseAudio->Play();
            }
        }
        const float Alpha = FuseProgress();
        const float PulseFreq = FMath::Lerp(6.f, 18.f, Alpha * Alpha);
        const float Pulse = 0.5f + 0.5f * FMath::Sin(Age * PulseFreq * 2.f * PI);
        const float ScalePulse = bSettledOnGround ? (1.f + (0.04f + 0.11f * Alpha) * Pulse) : 1.f;
        if (BombMesh)
        {
            BombMesh->SetRelativeRotation(FRotator::ZeroRotator);
            BombMesh->SetRelativeScale3D(FVector(ScalePulse));
        }
        if (FuseEmberMID)
        {
            FuseEmberMID->SetScalarParameterValue(TEXT("EmissiveBoost"), FMath::Lerp(16.f, 62.f, Alpha) * (0.65f + 0.7f * Pulse));
            FuseEmberMID->SetVectorParameterValue(TEXT("EmberColor"), FMath::Lerp(FLinearColor(1.0f, 0.38f, 0.05f), FLinearColor(1.0f, 0.85f, 0.35f), Alpha * Pulse));
        }
        if (FuseLight)
        {
            FuseLight->SetVisibility(true);
            FuseLight->SetIntensity(FMath::Lerp(2.6f, 5.4f, Alpha) * (0.75f + 0.45f * Pulse));
        }
        const FVector RingOrigin = bSceneContact ? ContactPoint : GetActorLocation();
        const bool bNeedInitialRing = !bWarningSurfaceBuilt && WarningRingMaterial && (bSettledOnGround || SurfaceNormal.Z >= 0.55f);
        const bool bNeedSettleRefine = bSettledOnGround && !bWarningRefinedOnSettle && WarningRingMaterial
            && (!bWarningSurfaceBuilt || FVector::DistSquared(WarningBuiltOrigin, RingOrigin) > FMath::Square(18.f));
        if (bNeedInitialRing || bNeedSettleRefine)
        {
            bWarningSurfaceBuilt = true;
            if (bSettledOnGround) bWarningRefinedOnSettle = true;
            WarningBuiltOrigin = RingOrigin;
            BuildGroundWarningSurface(GetWorld(), this, RingOrigin, SurfaceNormal, bSceneContact, BlastRadius, WarningRing);
        }
        if (bWarningSurfaceBuilt && WarningRing && WarningRing->IsVisible())
        {
            UpdateGroundWarningMaterial(WarningRing, Alpha, 0.f, BlastRadius);
        }
    }
    else
    {
        // Replicated physics rotation drives air tumble cleanly on all clients; keep fuse ember bright in flight
        if (BombMesh) BombMesh->SetRelativeRotation(FRotator::ZeroRotator);
        if (FuseEmberMID) FuseEmberMID->SetScalarParameterValue(TEXT("EmissiveBoost"), 22.f + 10.f * FMath::Sin(Age * 24.f));
    }

    // Pooled sparks shed from burning fuse tip (zero per-frame actor/component allocations)
    SparkAccum += DeltaSeconds;
    const float SparkInterval = (ContactAt >= 0.0) ? FMath::Lerp(0.08f, 0.035f, FuseProgress()) : 0.06f;
    if (SparkAccum >= SparkInterval)
    {
        SparkAccum = 0.f;
        if (auto* FX = GetWorld()->GetSubsystem<UFPSImpactFXSubsystem>())
        {
            UCameraComponent* ViewCam = nullptr;
            for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
            {
                const APlayerController* PC = It->Get();
                if (PC && PC->IsLocalController() && PC->GetPawn())
                {
                    ViewCam = PC->GetPawn()->FindComponentByClass<UCameraComponent>();
                    break;
                }
            }
            if (ViewCam)
                FX->ShedTorchEmbers(GetActorLocation() + FVector(0.f, 0.f, 12.f), FVector(0.f, 0.f, 90.f), ViewCam);
        }
    }
}

bool ADemolisherBombProjectile::BuildGroundWarningSurface(
    UWorld* World,
    const AActor* IgnoreActor,
    const FVector& Origin,
    const FVector& HintNormal,
    bool bUseHintNormal,
    float RadiusCM,
    UDynamicMeshComponent* TargetRing)
{
    if (!World || !TargetRing) return false;
    using namespace UE::Geometry;
    constexpr int32 Segments = 64;
    constexpr int32 Cols = Segments + 1; // Seam-free UV.x in [0..1]
    constexpr int32 NumRings = 7;
    constexpr float RingFracs[NumRings] = { 0.00f, 0.22f, 0.44f, 0.64f, 0.80f, 0.92f, 1.00f };
    constexpr int32 Count = NumRings * Cols;
    constexpr float LiftCM = 1.4f;

    FCollisionQueryParams Query(SCENE_QUERY_STAT(DemolisherWarningSurface), true, IgnoreActor);
    if (IgnoreActor && IgnoreActor->GetOwner()) Query.AddIgnoredActor(IgnoreActor->GetOwner());
    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_WorldStatic);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    Objects.AddObjectTypesToQuery(ECC_PhysicsBody);
    TArray<FHitResult> Hits;

    const auto TraceScene = [&](const FVector& Start, const FVector& End, FHitResult& Out)
    {
        Hits.Reset();
        World->LineTraceMultiByObjectType(Hits, Start, End, Objects, Query);
        bool bFound = false;
        for (const FHitResult& Hit : Hits)
            if (IsDemolisherWarningSceneSurface(Hit) && (!bFound || Hit.Time < Out.Time))
            { Out = Hit; bFound = true; }
        if (!bFound)
        {
            FHitResult VisHit;
            if (World->LineTraceSingleByChannel(VisHit, Start, End, ECC_Visibility, Query) && IsDemolisherWarningSceneSurface(VisHit))
            { Out = VisHit; bFound = true; }
        }
        return bFound;
    };

    FHitResult Anchor;
    const FVector CleanHint = HintNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
    bool bFound = bUseHintNormal && TraceScene(Origin + CleanHint * 18.f, Origin - CleanHint * 48.f, Anchor);
    if (!bFound)
        bFound = TraceScene(Origin + FVector(0.f, 0.f, 36.f), Origin - FVector(0.f, 0.f, FMath::Max(160.f, RadiusCM)), Anchor);
    if (!bFound)
    {
        TargetRing->SetVisibility(false);
        return false;
    }

    const FVector Normal = Anchor.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
    const float Height = FVector::DotProduct(Origin - Anchor.ImpactPoint, Normal);
    if (FMath::Abs(Height) >= RadiusCM)
    {
        TargetRing->SetVisibility(false);
        return false;
    }
    const FVector Center = Origin - Normal * Height;
    const float OuterR = FMath::Sqrt(FMath::Max(100.f, FMath::Square(RadiusCM) - FMath::Square(Height)));
    const float Reach = FMath::Min(75.f, RadiusCM * 0.38f);
    FVector Tangent, Bitangent;
    Normal.FindBestAxisVectors(Tangent, Bitangent);

    // Sample radial points once per unique azimuth (64 rays per ring; center ring shares Anchor point)
    TArray<FVector> SamplePoints;
    TArray<FVector> SampleNormals;
    TArray<bool> SampleValid;
    SamplePoints.SetNum(NumRings * Segments);
    SampleNormals.SetNum(NumRings * Segments);
    SampleValid.SetNumZeroed(NumRings * Segments);

    for (int32 RIdx = 0; RIdx < NumRings; ++RIdx)
    {
        const float Rad = OuterR * RingFracs[RIdx];
        if (RIdx == 0)
        {
            for (int32 I = 0; I < Segments; ++I)
            {
                SampleValid[I] = true;
                SamplePoints[I] = Anchor.ImpactPoint;
                SampleNormals[I] = Normal;
            }
            continue;
        }
        for (int32 I = 0; I < Segments; ++I)
        {
            const float Angle = 2.f * PI * I / Segments;
            const FVector Radial = Tangent * FMath::Cos(Angle) + Bitangent * FMath::Sin(Angle);
            const FVector Sample = Center + Radial * Rad;
            FHitResult Hit;
            const int32 SIdx = RIdx * Segments + I;
            SampleValid[SIdx] = TraceScene(Sample + Normal * Reach, Sample - Normal * Reach, Hit)
                && FVector::DotProduct(Hit.ImpactNormal, Normal) > 0.45f
                && FVector::DistSquared(Hit.ImpactPoint, Origin) <= FMath::Square(RadiusCM + 28.f);
            SamplePoints[SIdx] = SampleValid[SIdx] ? Hit.ImpactPoint : Sample;
            SampleNormals[SIdx] = SampleValid[SIdx] ? Hit.ImpactNormal.GetSafeNormal() : Normal;
        }
    }

    FDynamicMesh3 Mesh;
    Mesh.EnableAttributes();
    TArray<FVector> Points;
    TArray<FVector> Normals;
    TArray<bool> Valid;
    Points.SetNum(Count);
    Normals.SetNum(Count);
    Valid.SetNumZeroed(Count);

    for (int32 RIdx = 0; RIdx < NumRings; ++RIdx)
    {
        for (int32 C = 0; C < Cols; ++C)
        {
            const int32 VIdx = RIdx * Cols + C;
            const int32 SIdx = RIdx * Segments + (C % Segments);
            Valid[VIdx] = SampleValid[SIdx];
            Points[VIdx] = SamplePoints[SIdx];
            Normals[VIdx] = SampleNormals[SIdx];
            Mesh.AppendVertex(FVector3d(Points[VIdx] + Normals[VIdx] * LiftCM - Center));
            Mesh.Attributes()->PrimaryNormals()->AppendElement(FVector3f(Normals[VIdx]));
            Mesh.Attributes()->PrimaryUV()->AppendElement(FVector2f(float(C) / Segments, RingFracs[RIdx]));
        }
    }

    const auto Connected = [&](int32 A, int32 B)
    {
        const FVector Delta = Points[B] - Points[A];
        const FVector N = (Normals[A] + Normals[B]).GetSafeNormal();
        const float MaxStep = FMath::Clamp(Delta.Size2D() * 0.22f, 5.f, 18.f);
        return FVector::DotProduct(Normals[A], Normals[B]) > 0.58f
            && FMath::Abs(FVector::DotProduct(Delta, N)) < MaxStep;
    };
    const auto AddTri = [&](int32 A, int32 B, int32 C)
    {
        if (!Valid[A] || !Valid[B] || !Valid[C] || !Connected(A, B) || !Connected(B, C) || !Connected(C, A)) return;
        const int32 T = Mesh.AppendTriangle(A, B, C);
        if (T < 0) return;
        const FIndex3i Idx(A, B, C);
        Mesh.Attributes()->PrimaryNormals()->SetTriangle(T, Idx);
        Mesh.Attributes()->PrimaryUV()->SetTriangle(T, Idx);
    };
    for (int32 RIdx = 0; RIdx < NumRings - 1; ++RIdx)
    {
        for (int32 C = 0; C < Segments; ++C)
        {
            const int32 A0 = RIdx * Cols + C;
            const int32 B0 = RIdx * Cols + C + 1;
            const int32 A1 = (RIdx + 1) * Cols + C;
            const int32 B1 = (RIdx + 1) * Cols + C + 1;
            if (RIdx == 0)
            {
                AddTri(A0, B1, A1);
            }
            else
            {
                AddTri(A0, B0, B1);
                AddTri(A0, B1, A1);
            }
        }
    }

    const bool bHasSurface = Mesh.TriangleCount() > 0;
    TargetRing->SetWorldTransform(FTransform(FQuat::Identity, Center, FVector::OneVector));
    TargetRing->SetMesh(MoveTemp(Mesh));
    TargetRing->SetVisibility(bHasSurface);
    return bHasSurface;
}

void ADemolisherBombProjectile::ApplyHostileBlastDamage(
    UWorld* World,
    const FVector& Origin,
    float RadiusCM,
    float CenterDamage,
    float EdgeDamageScale,
    float KnockbackSpeed,
    float KnockbackLift,
    AController* InstigatorCtrl,
    AActor* DamageCauser,
    const AActor* IgnoreActor)
{
    if (!World) return;

    // 1) Damage overlapping player IceWalls cleanly (demolition charges shatter ice barricades!)
    TArray<FOverlapResult> WallOverlaps;
    FCollisionQueryParams WallQuery(SCENE_QUERY_STAT(DemolisherBlastIceWalls), false, IgnoreActor);
    if (DamageCauser) WallQuery.AddIgnoredActor(DamageCauser);
    FCollisionObjectQueryParams WallObj;
    WallObj.AddObjectTypesToQuery(ECC_WorldDynamic);
    WallObj.AddObjectTypesToQuery(ECC_WorldStatic);
    TSet<TWeakObjectPtr<AFPSIceWall>> HitWalls;
    if (World->OverlapMultiByObjectType(WallOverlaps, Origin, FQuat::Identity, WallObj, FCollisionShape::MakeSphere(RadiusCM), WallQuery))
    {
        for (const FOverlapResult& Ov : WallOverlaps)
        {
            if (auto* Wall = Cast<AFPSIceWall>(Ov.GetActor()); Wall && Wall->IsSolid() && !HitWalls.Contains(Wall))
            {
                HitWalls.Add(Wall);
                UGameplayStatics::ApplyDamage(Wall, CenterDamage * 1.35f, InstigatorCtrl, DamageCauser, UEnemyRangedDamage::StaticClass());
            }
        }
    }

    // 2) Hostile-only opponents (players / friendly artisans / village defense structures) — ZERO friendly fire on monsters!
    TArray<APawn*> Victims;
    MonsterTargeting::GatherAreaOpponents(World, Origin, RadiusCM, Victims);
    for (APawn* Victim : Victims)
    {
        if (!IsValid(Victim)) continue;
        const auto* Health = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
        if (Health ? Health->IsDead() : !MonsterTargeting::IsActiveArtisan(Victim)) continue;

        const APawn* ContactPawn = MonsterTargeting::ContactBody(Victim);
        FVector Closest = ContactPawn->GetActorLocation();
        if (const auto* Shape = Cast<UPrimitiveComponent>(ContactPawn->GetRootComponent()))
            Shape->GetClosestPointOnCollision(Origin, Closest);
        const float Distance = FVector::Dist(Origin, Closest);
        if (Distance > RadiusCM) continue;

        // Hard-cover occlusion check (walls, pillars, IceWalls block the shockwave)
        FCollisionQueryParams Query(SCENE_QUERY_STAT(DemolisherBlastSight), false, IgnoreActor);
        if (DamageCauser) Query.AddIgnoredActor(DamageCauser);
        Query.AddIgnoredActor(Victim);
        if (ContactPawn != Victim) Query.AddIgnoredActor(ContactPawn);
        if (RangedAttackQuery::LineTraceTest(World, DamageCauser, Origin, Closest, ECC_Visibility, Query))
            continue;

        const float Falloff = FMath::Lerp(1.f, FMath::Clamp(EdgeDamageScale, 0.1f, 1.f), FMath::Clamp(Distance / FMath::Max(1.f, RadiusCM), 0.f, 1.f));
        const float Applied = UGameplayStatics::ApplyDamage(Victim, CenterDamage * Falloff, InstigatorCtrl, DamageCauser, UEnemyRangedDamage::StaticClass());

        if (Applied > 0.f && KnockbackSpeed > 0.f)
        {
            if (auto* VictimChar = Cast<ACharacter>(Victim))
            {
                const FVector PushDir = (VictimChar->GetActorLocation() - Origin).GetSafeNormal2D();
                if (!PushDir.IsNearlyZero())
                    VictimChar->LaunchCharacter(PushDir * (KnockbackSpeed * Falloff) + FVector(0.f, 0.f, KnockbackLift * Falloff), false, false);
            }
        }
    }
}

void ADemolisherBombProjectile::SpawnExplosionPresentation(
    UWorld* World,
    const FVector& Origin,
    const FVector& SurfaceNormal,
    float RadiusCM,
    bool bSelfDestructTier,
    const AActor* IgnoreActor)
{
    if (!World || World->GetNetMode() == NM_DedicatedServer) return;

    const FVector UpN = SurfaceNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
    const FRotator UpRot = FRotationMatrix::MakeFromZ(UpN).Rotator();

    // 1) Radius-exact explosion VFX:
    //    - NS_MeteorImpactR8 owns horizontal radius in cm via User.ImpactRadius (keep component scale = 1.0!)
    //    - NS_FireballImpactRealistic scales from BaselineRadius=210.375 cm & BaselineCombustionScale=0.765 + User.ImpactGrowth
    //    - AFireballShockwave expands cleanly to exact RadiusCM edge
    auto* FluidBudget = World->GetSubsystem<UFluidPresentationSubsystem>();
    if (auto* MeteorFX = LoadObject<UNiagaraSystem>(nullptr, MeteorSpellAssets::Impact))
    {
        if (auto* NC = UNiagaraFunctionLibrary::SpawnSystemAtLocation(World, MeteorFX, Origin + UpN * 6.f, UpRot, FVector::OneVector, true, false, ENCPoolMethod::AutoRelease))
        {
            NC->SetVariableFloat(TEXT("User.ImpactRadius"), RadiusCM);
            NC->SetVariableFloat(TEXT("User.SurfaceHit"), 1.f);
            NC->SetVariableVec3(TEXT("User.LocalUp"), UpRot.UnrotateVector(FVector::UpVector));
            if (FluidBudget) FluidBudget->ConfigureSmoke(NC, bSelfDestructTier ? 11 : 8, false);
            NC->Activate(true);
        }
    }
    if (auto* FireFX = LoadObject<UNiagaraSystem>(nullptr, TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/NS_FireballImpactRealistic.NS_FireballImpactRealistic")))
    {
        constexpr float FireballBaselineRadius = 210.375f;
        constexpr float FireballBaselineScale = 0.765f;
        const float ScaleRatio = FMath::Clamp(RadiusCM / FireballBaselineRadius, 0.75f, 2.2f);
        if (auto* NC = UNiagaraFunctionLibrary::SpawnSystemAtLocation(World, FireFX, Origin + UpN * 10.f, UpRot, FVector(ScaleRatio * FireballBaselineScale), true, false, ENCPoolMethod::AutoRelease))
        {
            NC->SetVariableFloat(TEXT("User.SurfaceHit"), 1.f);
            NC->SetVariableVec3(TEXT("User.LocalUp"), UpRot.UnrotateVector(FVector::UpVector));
            NC->SetVariableFloat(TEXT("User.ImpactGrowth"), ScaleRatio - 1.f);
            if (FluidBudget) FluidBudget->ConfigureSmoke(NC, bSelfDestructTier ? 8 : 6, false);
            NC->Activate(true);
        }
    }
    if (auto* HeatMat = LoadObject<UMaterialInterface>(nullptr, MeteorSpellAssets::HeatMaterial))
    {
        if (auto* Wave = World->SpawnActor<AFireballShockwave>(Origin + UpN * 4.f, UpRot))
            Wave->Setup(HeatMat, RadiusCM, true);
    }
    if (auto* GrassDeform = World->GetSubsystem<UGrassDeformSubsystem>())
    {
        GrassDeform->AddImpulse(Origin, RadiusCM * (bSelfDestructTier ? 1.25f : 1.15f), bSelfDestructTier ? 1.35f : 1.0f, bSelfDestructTier ? 1100.f : 950.f);
    }

    // 2) Reuse pooled embers (both tiers), corpse rupture shockwave (self-destruct only), and camera shake
    if (auto* FX = World->GetSubsystem<UFPSImpactFXSubsystem>())
    {
        bool bWaveSpawned = false;
        const float ShakeRange = bSelfDestructTier ? 1400.f : 1000.f;
        const float ShakeScale = bSelfDestructTier ? 1.35f : 0.90f;
        for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
        {
            APlayerController* PC = It->Get();
            APawn* Player = PC ? PC->GetPawn() : nullptr;
            if (!PC || !PC->IsLocalController() || !Player) continue;
            if (!bWaveSpawned)
            {
                if (auto* Cam = Player->FindComponentByClass<UCameraComponent>())
                {
                    if (bSelfDestructTier)
                        FX->SpawnSacRupture(Origin - UpN * 4.f, UpN, RadiusCM, Cam);
                    FX->SpawnTorchEmbers(Origin + UpN * 12.f, UpN, Cam);
                    bWaveSpawned = true;
                }
            }
            const float Dist = FVector::Dist(Origin, Player->GetActorLocation());
            if (Dist < ShakeRange && PC->PlayerCameraManager)
            {
                const float Falloff = FMath::Square(1.f - Dist / ShakeRange);
                PC->PlayerCameraManager->StartCameraShake(UBellowSacCameraShake::StaticClass(), ShakeScale * Falloff);
            }
        }
    }

    // 3) Fast-cooling & rapid-dissipating ground blast scorch + brief unshadowed flash (3.2s bomb / 4.8s self-destruct)
    FHitResult GroundHit;
    FCollisionQueryParams DecalQuery(SCENE_QUERY_STAT(DemolisherScorchDecal), false, IgnoreActor);
    if (World->LineTraceSingleByChannel(GroundHit, Origin + FVector(0.f, 0.f, 45.f), Origin - FVector(0.f, 0.f, 160.f), ECC_WorldStatic, DecalQuery))
    {
        FActorSpawnParameters ScorchParams;
        ScorchParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        if (auto* Scorch = World->SpawnActor<ADemolisherScorchMark>(GroundHit.ImpactPoint, FRotator::ZeroRotator, ScorchParams))
            Scorch->InitScorch(GroundHit.ImpactPoint, GroundHit.ImpactNormal, RadiusCM, bSelfDestructTier);
    }

    // 4) Reuse Fireball / Meteor layered explosion SFX
    const TCHAR* SfxPath = bSelfDestructTier
        ? MeteorSpellAssets::LandSound
        : TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/S_FireballImpactLayered.S_FireballImpactLayered");
    if (auto* BoomSfx = LoadObject<USoundBase>(nullptr, SfxPath))
    {
        ColdSteelSpatialAudio::PlayAtLocation(World, BoomSfx, Origin, EColdSteelAudioTier::HeavyDefense, bSelfDestructTier ? 1.25f : 1.05f, bSelfDestructTier ? FMath::FRandRange(0.84f, 0.94f) : FMath::FRandRange(0.95f, 1.08f));
    }
}
