#include "MountainObservatoryMechanism.h"
#include "Components/BoxComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Pawn.h"
#include "Net/UnrealNetwork.h"

AMountainObservatoryMechanism::AMountainObservatoryMechanism()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = false;

    bReplicates = true;
    bAlwaysRelevant = true;
    SetReplicateMovement(false);
    SetNetUpdateFrequency(15.f);
    SetMinNetUpdateFrequency(1.f);
    SetNetDormancy(DORM_DormantAll);

    PivotRoot = CreateDefaultSubobject<USceneComponent>(TEXT("PivotRoot"));
    SetRootComponent(PivotRoot);

    RotatingDomeMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("RotatingDomeMesh"));
    RotatingDomeMesh->SetupAttachment(PivotRoot);
    RotatingDomeMesh->SetRelativeLocation(FVector::ZeroVector);
    RotatingDomeMesh->SetMobility(EComponentMobility::Movable);
    RotatingDomeMesh->SetCastShadow(false); // Translucent leaded-glass dome must not cast opaque shadow sheets
    RotatingDomeMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    RotatingDomeMesh->SetCanEverAffectNavigation(false);
    RotatingDomeMesh->bReceivesDecals = false;
    RotatingDomeMesh->bVisibleInRayTracing = false;
    RotatingDomeMesh->bAffectDistanceFieldLighting = false;
    RotatingDomeMesh->LDMaxDrawDistance = 95000.f;

    DomeFinialMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("DomeFinialMesh"));
    DomeFinialMesh->SetupAttachment(RotatingDomeMesh);
    DomeFinialMesh->SetRelativeLocation(FVector(0.f, 0.f, 763.f));
    DomeFinialMesh->SetMobility(EComponentMobility::Movable);
    DomeFinialMesh->SetCastShadow(false);
    DomeFinialMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    DomeFinialMesh->SetCanEverAffectNavigation(false);
    DomeFinialMesh->bReceivesDecals = false;
    DomeFinialMesh->bVisibleInRayTracing = false;
    DomeFinialMesh->bAffectDistanceFieldLighting = false;
    DomeFinialMesh->LDMaxDrawDistance = 75000.f;

    TelescopeYawMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("TelescopeYawMesh"));
    TelescopeYawMesh->SetupAttachment(PivotRoot);
    // Dome collar sits at +1235 cm above plaza datum; trunnion pivot sits at +1400 cm -> +165 cm offset.
    TelescopeYawMesh->SetRelativeLocation(FVector(0.f, 0.f, 165.f));
    TelescopeYawMesh->SetMobility(EComponentMobility::Movable);
    TelescopeYawMesh->SetCollisionProfileName(UCollisionProfile::BlockAll_ProfileName);
    TelescopeYawMesh->SetCanEverAffectNavigation(false);
    TelescopeYawMesh->bReceivesDecals = false;
    TelescopeYawMesh->bAffectDistanceFieldLighting = false;
    TelescopeYawMesh->LDMaxDrawDistance = 45000.f;

    TelescopeTubeMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("TelescopeTubeMesh"));
    TelescopeTubeMesh->SetupAttachment(TelescopeYawMesh);
    TelescopeTubeMesh->SetRelativeLocation(FVector::ZeroVector);
    TelescopeTubeMesh->SetMobility(EComponentMobility::Movable);
    TelescopeTubeMesh->SetCollisionProfileName(UCollisionProfile::BlockAll_ProfileName);
    TelescopeTubeMesh->SetCanEverAffectNavigation(false);
    TelescopeTubeMesh->bReceivesDecals = false;
    TelescopeTubeMesh->bAffectDistanceFieldLighting = false;
    TelescopeTubeMesh->LDMaxDrawDistance = 45000.f;

    ControlWheelTrigger = CreateDefaultSubobject<UBoxComponent>(TEXT("ControlWheelTrigger"));
    ControlWheelTrigger->SetupAttachment(PivotRoot);
    // Brass handwheel pedestal in SM_Obs_MainBase is at local (+185, +80, 955..1110 cm); relative to Z=1235 -> Z=-205 cm.
    ControlWheelTrigger->SetRelativeLocation(FVector(185.f, 80.f, -205.f));
    ControlWheelTrigger->SetBoxExtent(FVector(62.f, 62.f, 95.f));
    ControlWheelTrigger->SetMobility(EComponentMobility::Movable);
    ControlWheelTrigger->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    ControlWheelTrigger->SetCollisionObjectType(ECC_WorldDynamic);
    ControlWheelTrigger->SetCollisionResponseToAllChannels(ECR_Ignore);
    ControlWheelTrigger->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
}

void AMountainObservatoryMechanism::BeginPlay()
{
    Super::BeginPlay();
    TargetYawDeg = WrapYaw360(TargetYawDeg);
    TargetPitchDeg = FMath::Clamp(TargetPitchDeg, MinPitchDeg, MaxPitchDeg);
    CurrentYawDeg = TargetYawDeg;
    CurrentPitchDeg = TargetPitchDeg;
    if (GetNetMode() == NM_DedicatedServer)
    {
        if (RotatingDomeMesh) RotatingDomeMesh->SetVisibility(false, false);
        if (DomeFinialMesh) DomeFinialMesh->SetVisibility(false, false);
    }
    ApplyMechanismPose();
    SetActorTickEnabled(false);
}

void AMountainObservatoryMechanism::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AMountainObservatoryMechanism, TargetYawDeg);
    DOREPLIFETIME(AMountainObservatoryMechanism, TargetPitchDeg);
    DOREPLIFETIME(AMountainObservatoryMechanism, OperatorPawn);
}

float AMountainObservatoryMechanism::WrapYaw360(float Degrees)
{
    float Wrapped = FMath::Fmod(Degrees, 360.f);
    if (Wrapped < 0.f)
    {
        Wrapped += 360.f;
    }
    return Wrapped;
}

FVector AMountainObservatoryMechanism::GetControlWheelWorldLocation() const
{
    return ControlWheelTrigger ? ControlWheelTrigger->GetComponentLocation() : GetActorLocation();
}

bool AMountainObservatoryMechanism::CanPawnOperate(const APawn* Pawn) const
{
    if (!IsValid(Pawn))
    {
        return false;
    }
    if (IsValid(OperatorPawn) && OperatorPawn != Pawn)
    {
        return false;
    }
    const double DistSq = FVector::DistSquared(Pawn->GetActorLocation(), GetControlWheelWorldLocation());
    return DistSq <= FMath::Square(static_cast<double>(MaxOperateDistanceCm));
}

bool AMountainObservatoryMechanism::ServerToggleOperate(APawn* RequestPawn)
{
    if (!HasAuthority() || !IsValid(RequestPawn))
    {
        return false;
    }
    if (OperatorPawn == RequestPawn)
    {
        FlushNetDormancy();
        OperatorPawn = nullptr;
        WakeTickIfNeeded();
        ForceNetUpdate();
        return true;
    }
    if (!CanPawnOperate(RequestPawn))
    {
        return false;
    }
    FlushNetDormancy();
    OperatorPawn = RequestPawn;
    WakeTickIfNeeded();
    ForceNetUpdate();
    return true;
}

void AMountainObservatoryMechanism::ServerReleaseOperator(APawn* RequestPawn)
{
    if (!HasAuthority())
    {
        return;
    }
    if (OperatorPawn && (RequestPawn == nullptr || OperatorPawn == RequestPawn))
    {
        FlushNetDormancy();
        OperatorPawn = nullptr;
        WakeTickIfNeeded();
        ForceNetUpdate();
    }
}

void AMountainObservatoryMechanism::ServerSetTargetAngles(APawn* RequestPawn, float NewYawDeg, float NewPitchDeg)
{
    if (!HasAuthority() || !IsValid(RequestPawn) || OperatorPawn != RequestPawn)
    {
        return;
    }
    if (!CanPawnOperate(RequestPawn))
    {
        FlushNetDormancy();
        OperatorPawn = nullptr;
        ForceNetUpdate();
        return;
    }
    FlushNetDormancy();
    TargetYawDeg = WrapYaw360(NewYawDeg);
    TargetPitchDeg = FMath::Clamp(NewPitchDeg, MinPitchDeg, MaxPitchDeg);
    WakeTickIfNeeded();
}

void AMountainObservatoryMechanism::ApplyLocalSteerPreview(float NewYawDeg, float NewPitchDeg)
{
    TargetYawDeg = WrapYaw360(NewYawDeg);
    TargetPitchDeg = FMath::Clamp(NewPitchDeg, MinPitchDeg, MaxPitchDeg);
    WakeTickIfNeeded();
}

void AMountainObservatoryMechanism::ConfigureObservatoryMeshes(
    UStaticMesh* DomeMesh,
    UStaticMesh* FinialMesh,
    UStaticMesh* TelescopeYawMeshAsset,
    UStaticMesh* TelescopeTubeMeshAsset)
{
    if (RotatingDomeMesh && DomeMesh)
    {
        RotatingDomeMesh->SetStaticMesh(DomeMesh);
    }
    if (DomeFinialMesh && FinialMesh)
    {
        DomeFinialMesh->SetStaticMesh(FinialMesh);
    }
    if (TelescopeYawMesh && TelescopeYawMeshAsset)
    {
        TelescopeYawMesh->SetStaticMesh(TelescopeYawMeshAsset);
    }
    if (TelescopeTubeMesh && TelescopeTubeMeshAsset)
    {
        TelescopeTubeMesh->SetStaticMesh(TelescopeTubeMeshAsset);
    }
    ApplyMechanismPose();
}

void AMountainObservatoryMechanism::OnRep_MechanismState()
{
    TargetYawDeg = WrapYaw360(TargetYawDeg);
    TargetPitchDeg = FMath::Clamp(TargetPitchDeg, MinPitchDeg, MaxPitchDeg);
    WakeTickIfNeeded();
}

void AMountainObservatoryMechanism::WakeTickIfNeeded()
{
    const float YawDelta = FMath::Abs(FMath::FindDeltaAngleDegrees(CurrentYawDeg, TargetYawDeg));
    const float PitchDelta = FMath::Abs(TargetPitchDeg - CurrentPitchDeg);
    const bool bNeedsTick = IsValid(OperatorPawn) || YawDelta > 0.04f || PitchDelta > 0.04f;
    SetActorTickEnabled(bNeedsTick);
}

void AMountainObservatoryMechanism::ApplyMechanismPose()
{
    const FRotator CoaxialYaw(0.f, CurrentYawDeg, 0.f);
    if (RotatingDomeMesh)
    {
        RotatingDomeMesh->SetRelativeRotation(CoaxialYaw);
    }
    if (TelescopeYawMesh)
    {
        TelescopeYawMesh->SetRelativeRotation(CoaxialYaw);
    }
    if (TelescopeTubeMesh)
    {
        // Positive Pitch in UE5 rotates +X optical barrel upward toward +Z cleanly through the +X meridian slit.
        TelescopeTubeMesh->SetRelativeRotation(FRotator(CurrentPitchDeg, 0.f, 0.f));
    }
}

void AMountainObservatoryMechanism::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    if (HasAuthority() && OperatorPawn)
    {
        if (!IsValid(OperatorPawn) || !CanPawnOperate(OperatorPawn))
        {
            OperatorPawn = nullptr;
            ForceNetUpdate();
        }
    }

    const float YawDiff = FMath::FindDeltaAngleDegrees(CurrentYawDeg, TargetYawDeg);
    const float MaxYawStep = YawRateDegPerSec * DeltaSeconds;
    if (FMath::Abs(YawDiff) <= MaxYawStep)
    {
        CurrentYawDeg = TargetYawDeg;
    }
    else
    {
        CurrentYawDeg = WrapYaw360(CurrentYawDeg + FMath::Sign(YawDiff) * MaxYawStep);
    }

    const float PitchDiff = TargetPitchDeg - CurrentPitchDeg;
    const float MaxPitchStep = PitchRateDegPerSec * DeltaSeconds;
    if (FMath::Abs(PitchDiff) <= MaxPitchStep)
    {
        CurrentPitchDeg = TargetPitchDeg;
    }
    else
    {
        CurrentPitchDeg = FMath::Clamp(CurrentPitchDeg + FMath::Sign(PitchDiff) * MaxPitchStep, MinPitchDeg, MaxPitchDeg);
    }

    ApplyMechanismPose();

    const bool bSettled = FMath::Abs(FMath::FindDeltaAngleDegrees(CurrentYawDeg, TargetYawDeg)) <= 0.04f
        && FMath::Abs(TargetPitchDeg - CurrentPitchDeg) <= 0.04f;
    if (bSettled && !IsValid(OperatorPawn))
    {
        SetActorTickEnabled(false);
    }
}
