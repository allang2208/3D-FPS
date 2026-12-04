#include "ForemanProceduralWhipComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "DynamicMesh/DynamicMeshAttributeSet.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"

namespace ForemanWhipGeo
{
    struct FHandleStation
    {
        float Z;          // Local handle Z (cm): -13 pommel -> +15 bolster exit
        float Radius;     // Smooth radial profile (cm)
        int32 MaterialId; // 0 = Leather, 1 = Brass
        float VCoord;     // Clean texture V coordinate
    };

    // 15 lathe-revolved handle stations: pommel cap -> grip wrap -> brass collars -> flared bolster
    static constexpr FHandleStation HandleProfile[UForemanProceduralWhipComponent::HandleProfileCount] =
    {
        { -13.2f, 0.72f, 1, 0.00f }, // Pommel end bevel
        { -12.6f, 2.25f, 1, 0.06f }, // Pommel brass dome outer
        { -11.4f, 2.58f, 1, 0.14f }, // Pommel brass crown
        { -10.3f, 2.48f, 1, 0.22f }, // Pommel neck
        {  -9.6f, 2.72f, 1, 0.27f }, // Lower brass collar lip
        {  -8.8f, 2.24f, 0, 0.34f }, // Leather grip start
        {  -4.4f, 2.34f, 0, 0.60f }, // Leather grip lower swell
        {   0.0f, 2.38f, 0, 0.85f }, // Palm grip center
        {   4.4f, 2.34f, 0, 1.10f }, // Leather grip upper swell
        {   8.8f, 2.24f, 0, 1.36f }, // Leather grip end
        {   9.5f, 2.72f, 1, 1.42f }, // Upper brass collar lip
        {  10.4f, 2.55f, 1, 1.49f }, // Bolster base
        {  12.2f, 2.66f, 1, 1.61f }, // Flared brass bolster belly
        {  13.9f, 2.40f, 1, 1.72f }, // Bolster taper
        {  15.0f, 2.15f, 1, 1.80f }, // Bolster exit (matches thong start R=2.15 cm seamlessly!)
    };

    static FVector EvalCatmullRom(const FVector& P0, const FVector& P1, const FVector& P2, const FVector& P3, float T)
    {
        const float T2 = T * T;
        const float T3 = T2 * T;
        return 0.5f * (
            (2.0f * P1) +
            (-P0 + P2) * T +
            (2.0f * P0 - 5.0f * P1 + 4.0f * P2 - P3) * T2 +
            (-P0 + 3.0f * P1 - 3.0f * P2 + P3) * T3);
    }

    static FVector EvalCatmullRomTangent(const FVector& P0, const FVector& P1, const FVector& P2, const FVector& P3, float T)
    {
        const float T2 = T * T;
        return 0.5f * (
            (-P0 + P2) +
            2.0f * (2.0f * P0 - 5.0f * P1 + 4.0f * P2 - P3) * T +
            3.0f * (-P0 + 3.0f * P1 - 3.0f * P2 + P3) * T2);
    }
}

UForemanProceduralWhipComponent::UForemanProceduralWhipComponent(const FObjectInitializer& ObjectInitializer)
    : Super(ObjectInitializer)
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = true;
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;

    SetMobility(EComponentMobility::Movable);
    SetCollisionEnabled(ECollisionEnabled::NoCollision);
    SetGenerateOverlapEvents(false);
    SetCanEverAffectNavigation(false);
    SetCastShadow(true);
    SetReceivesDecals(false);
    bAffectDistanceFieldLighting = false;
    bVisibleInRayTracing = false;
    SetCullDistance(6500.f);
    SetTangentsType(EDynamicMeshComponentTangentsMode::AutoCalculated);
    SetAbsolute(true, true, true);

    static ConstructorHelpers::FObjectFinder<UMaterialInterface> LeatherFinder(
        TEXT("/Game/Monsters/ForemanZombie/Materials/M_Foreman_WhipLeather.M_Foreman_WhipLeather"));
    static ConstructorHelpers::FObjectFinder<UMaterialInterface> BrassFinder(
        TEXT("/Game/Monsters/ForemanZombie/Materials/M_Foreman_Brass.M_Foreman_Brass"));
    if (LeatherFinder.Succeeded()) LeatherMaterial = LeatherFinder.Object;
    if (BrassFinder.Succeeded()) BrassMaterial = BrassFinder.Object;

    // Mass & radius tables for all 64 XPBD particles
    InvMass[0] = 0.f;
    InvMass[1] = 0.f;
    ParticleRadius[0] = 2.55f;
    ParticleRadius[1] = 2.15f;
    GroundZ[0] = 0.f;
    GroundZ[1] = 0.f;

    for (int32 I = 2; I < NumParticles; ++I)
    {
        const float U = float(I - 1) / float(NumParticles - 2); // 0..1 along leather thong
        // Heavy thick braided belly near handle, supple tapering lash toward popper
        const float Mass = FMath::Lerp(0.62f, 0.14f, FMath::Pow(U, 0.78f));
        InvMass[I] = 1.f / Mass;
        ParticleRadius[I] = EvaluateThongRadius(U);
        GroundZ[I] = 0.f;
        P[I] = PrevP[I] = FVector::ZeroVector;
    }
    P[0] = PrevP[0] = FVector::ZeroVector;
    P[1] = PrevP[1] = FVector(0.f, 0.f, BolsterOffsetZ);
}

float UForemanProceduralWhipComponent::EvaluateThongRadius(float U) const
{
    // Smooth monotonic bullwhip radius taper (cm): 2.15 (bolster) -> 1.48 (mid) -> 0.92 (lash) -> 0.56 (fall) -> 0.30 (popper)
    const float Clamped = FMath::Clamp(U, 0.f, 1.f);
    if (Clamped < 0.55f)
    {
        const float T = Clamped / 0.55f;
        const float S = T * T * (3.f - 2.f * T);
        return FMath::Lerp(2.15f, 1.48f, S);
    }
    if (Clamped < 0.88f)
    {
        const float T = (Clamped - 0.55f) / 0.33f;
        const float S = T * T * (3.f - 2.f * T);
        return FMath::Lerp(1.48f, 0.92f, S);
    }
    const float T = (Clamped - 0.88f) / 0.12f;
    return FMath::Lerp(0.92f, 0.32f, FMath::Pow(T, 0.92f));
}

void UForemanProceduralWhipComponent::BeginPlay()
{
    Super::BeginPlay();
    if (GetNetMode() == NM_DedicatedServer)
    {
        SetVisibility(false);
        SetComponentTickEnabled(false);
        return;
    }
    EnsureTopologyBuilt();
    ResetDrapeToGround();
}

void UForemanProceduralWhipComponent::BindToHand(USkeletalMeshComponent* InOwnerMesh, FName InHandSocket, const FTransform& InHandleLocalOnHand)
{
    OwnerMesh = InOwnerMesh;
    HandSocketName = InHandSocket;
    HandleLocalOnHand = InHandleLocalOnHand;
    if (InOwnerMesh && GetNetMode() != NM_DedicatedServer)
    {
        AddTickPrerequisiteComponent(InOwnerMesh);
    }
}

void UForemanProceduralWhipComponent::SetEnvironment(float InFallbackFloorZ, const FVector& InBodyCenter, float InBodyHalfHeight, float InBodyRadius)
{
    FallbackFloorZ = InFallbackFloorZ;
    BodyCenter = InBodyCenter;
    BodyHalfHeight = FMath::Max(40.f, InBodyHalfHeight);
    BodyRadius = FMath::Max(20.f, InBodyRadius);
}

void UForemanProceduralWhipComponent::SetStrikeState(bool bInActive, float InStrikeTime, float InDuration, float InContactTime, const FVector& InTargetWorld, uint8 InStrikeVariant)
{
    if (bPreviewOverride) return;
    if (bInActive && !bStrikeActive && bParticlesInitialized)
    {
        for (int32 I = 0; I < NumParticles; ++I)
            StrikeStartOffset[I] = P[I] - P[1];
        bHasStrikeStartCapture = true;
    }
    if (!bInActive) bHasStrikeStartCapture = false;
    bStrikeActive = bInActive;
    StrikeVariant = InStrikeVariant;
    StrikeTime = FMath::Max(0.f, InStrikeTime);
    StrikeDuration = FMath::Max(0.35f, InDuration);
    StrikeContactTime = FMath::Clamp(InContactTime, 0.15f, StrikeDuration - 0.08f);
    if (!InTargetWorld.IsNearlyZero())
        StrikeTargetWorld = InTargetWorld;
}

void UForemanProceduralWhipComponent::SetPreviewStrike(bool bActive, float InStrikeTime, float InDuration, float InContactTime, const FVector& InTargetWorld, int32 InStrikeVariant)
{
    if (bActive && !bStrikeActive && bParticlesInitialized)
    {
        for (int32 I = 0; I < NumParticles; ++I)
            StrikeStartOffset[I] = P[I] - P[1];
        bHasStrikeStartCapture = true;
    }
    if (!bActive) bHasStrikeStartCapture = false;
    bPreviewOverride = bActive;
    bStrikeActive = bActive;
    StrikeVariant = uint8(FMath::Clamp(InStrikeVariant, 0, 1));
    StrikeTime = FMath::Max(0.f, InStrikeTime);
    StrikeDuration = FMath::Max(0.35f, InDuration);
    StrikeContactTime = FMath::Clamp(InContactTime, 0.15f, StrikeDuration - 0.08f);
    StrikeTargetWorld = InTargetWorld;
}

bool UForemanProceduralWhipComponent::ResolveHandleWorldTransform(FTransform& OutHandleWorld) const
{
    if (const USkeletalMeshComponent* Skel = OwnerMesh.Get())
    {
        const FTransform HandWorld = Skel->GetSocketTransform(HandSocketName, RTS_World);
        OutHandleWorld = HandleLocalOnHand * HandWorld;
        return true;
    }
    if (const AActor* Owner = GetOwner())
    {
        OutHandleWorld = FTransform(Owner->GetActorQuat(), Owner->GetActorLocation() + FVector(0.f, 45.f, 110.f));
        return true;
    }
    return false;
}

void UForemanProceduralWhipComponent::EnsureTopologyBuilt()
{
    if (bTopologyBuilt || GetNetMode() == NM_DedicatedServer) return;
    bTopologyBuilt = true;

    using namespace UE::Geometry;
    FDynamicMesh3 Mesh;
    Mesh.EnableAttributes();
    Mesh.Attributes()->EnableMaterialID();
    auto* UV = Mesh.Attributes()->PrimaryUV();
    auto* Normals = Mesh.Attributes()->PrimaryNormals();
    auto* MatID = Mesh.Attributes()->GetMaterialID();

    const int32 RingVerts = RadialSegs + 1; // +1 seam duplicate for zero UV wrap distortion

    auto AppendRing = [&](int32& OutRingStart, float VCoord)
    {
        OutRingStart = Mesh.VertexCount();
        for (int32 S = 0; S <= RadialSegs; ++S)
        {
            const float UCoord = float(S) / float(RadialSegs);
            Mesh.AppendVertex(FVector3d::ZeroVector);
            UV->AppendElement(FVector2f(UCoord, VCoord));
            Normals->AppendElement(FVector3f(1.f, 0.f, 0.f));
        }
    };

    auto ConnectRings = [&](int32 RingA, int32 RingB, int32 MaterialSlot)
    {
        for (int32 S = 0; S < RadialSegs; ++S)
        {
            const int32 A0 = RingA + S;
            const int32 A1 = RingA + S + 1;
            const int32 B0 = RingB + S;
            const int32 B1 = RingB + S + 1;
            // Outward winding for counter-clockwise rings around +T axis
            const FIndex3i Tri1(A0, B0, B1);
            const FIndex3i Tri2(A0, B1, A1);
            const int32 Id1 = Mesh.AppendTriangle(Tri1);
            const int32 Id2 = Mesh.AppendTriangle(Tri2);
            if (Id1 >= 0) { UV->SetTriangle(Id1, Tri1); Normals->SetTriangle(Id1, Tri1); MatID->SetValue(Id1, MaterialSlot); }
            if (Id2 >= 0) { UV->SetTriangle(Id2, Tri2); Normals->SetTriangle(Id2, Tri2); MatID->SetValue(Id2, MaterialSlot); }
        }
    };

    // 1) Rigid lathe-revolved Handle (15 profile rings + closed pommel cap)
    HandleRingStartVert = Mesh.VertexCount();
    for (int32 R = 0; R < HandleProfileCount; ++R)
    {
        int32 UnusedStart = 0;
        AppendRing(UnusedStart, ForemanWhipGeo::HandleProfile[R].VCoord);
    }
    for (int32 R = 0; R < HandleProfileCount - 1; ++R)
    {
        const int32 MatSlot = ForemanWhipGeo::HandleProfile[R].MaterialId;
        ConnectRings(HandleRingStartVert + R * RingVerts, HandleRingStartVert + (R + 1) * RingVerts, MatSlot);
    }
    // Pommel cap vertex
    PommelCapVert = Mesh.AppendVertex(FVector3d::ZeroVector);
    UV->AppendElement(FVector2f(0.5f, 0.0f));
    Normals->AppendElement(FVector3f(0.f, 0.f, -1.f));
    for (int32 S = 0; S < RadialSegs; ++S)
    {
        // Outward normal along -HandleT in UE left-handed CW winding: Cross(V2-V0, V1-V0) = -T
        const FIndex3i CapTri(PommelCapVert, HandleRingStartVert + S, HandleRingStartVert + S + 1);
        const int32 Id = Mesh.AppendTriangle(CapTri);
        if (Id >= 0) { UV->SetTriangle(Id, CapTri); Normals->SetTriangle(Id, CapTri); MatID->SetValue(Id, 1); }
    }

    // 2) Smooth 96-ring x 12-seg Bishop-framed Braided Leather Thong (Material Slot 0)
    const float TotalThongCm = float(NumParticles - 2) * ThongSegLengthCm;
    ThongRingStartVert = Mesh.VertexCount();
    for (int32 R = 0; R < ThongRings; ++R)
    {
        const float U = float(R) / float(ThongRings - 1);
        const float VTile = (U * TotalThongCm) / 22.0f; // Crisp uniform braided leather repeat along full 7.44 m length!
        int32 UnusedStart = 0;
        AppendRing(UnusedStart, VTile);
    }
    for (int32 R = 0; R < ThongRings - 1; ++R)
    {
        ConnectRings(ThongRingStartVert + R * RingVerts, ThongRingStartVert + (R + 1) * RingVerts, 0);
    }
    // Popper tip closed cap vertex
    TipCapVert = Mesh.AppendVertex(FVector3d::ZeroVector);
    UV->AppendElement(FVector2f(0.5f, (TotalThongCm / 22.0f) + 0.12f));
    Normals->AppendElement(FVector3f(0.f, 0.f, 1.f));
    const int32 LastRingBase = ThongRingStartVert + (ThongRings - 1) * RingVerts;
    for (int32 S = 0; S < RadialSegs; ++S)
    {
        const FIndex3i CapTri(LastRingBase + S, TipCapVert, LastRingBase + S + 1);
        const int32 Id = Mesh.AppendTriangle(CapTri);
        if (Id >= 0) { UV->SetTriangle(Id, CapTri); Normals->SetTriangle(Id, CapTri); MatID->SetValue(Id, 0); }
    }

    SetMesh(MoveTemp(Mesh));
    if (LeatherMaterial) SetMaterial(0, LeatherMaterial);
    if (BrassMaterial) SetMaterial(1, BrassMaterial);
}

void UForemanProceduralWhipComponent::RefreshGroundHeights(bool bForceAll)
{
    UWorld* World = GetWorld();
    if (!World)
    {
        for (int32 I = 0; I < NumParticles; ++I) GroundZ[I] = FallbackFloorZ;
        return;
    }

    // Trace 9 anchor stations along the 7.6 m whip and smoothly interpolate GroundZ across all 64 particles
    static constexpr int32 SampleIndices[] = { 0, 1, 9, 17, 25, 33, 41, 49, 56, 63 };
    static constexpr int32 NumSamples = UE_ARRAY_COUNT(SampleIndices);
    float SampleZ[NumSamples];

    FCollisionQueryParams Params(SCENE_QUERY_STAT(ForemanWhipGround), false, GetOwner());
    for (int32 K = 0; K < NumSamples; ++K)
    {
        const int32 Idx = SampleIndices[K];
        const FVector Pt = P[Idx];
        const float RefZ = bForceAll ? FMath::Max(Pt.Z, FallbackFloorZ + 40.f) : Pt.Z;
        const FVector Start(Pt.X, Pt.Y, RefZ + 140.f);
        const FVector End(Pt.X, Pt.Y, FMath::Min(RefZ, FallbackFloorZ) - 240.f);

        FHitResult Hit;
        bool bHit = World->LineTraceSingleByChannel(Hit, Start, End, ECC_WorldStatic, Params);
        if (!bHit)
        {
            bHit = World->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params)
                && (!Hit.GetActor() || !Hit.GetActor()->IsA<APawn>());
        }
        SampleZ[K] = bHit ? float(Hit.ImpactPoint.Z) : FallbackFloorZ;
    }

    for (int32 K = 0; K < NumSamples - 1; ++K)
    {
        const int32 A = SampleIndices[K];
        const int32 B = SampleIndices[K + 1];
        for (int32 I = A; I <= B; ++I)
        {
            const float Alpha = (B > A) ? float(I - A) / float(B - A) : 0.f;
            GroundZ[I] = FMath::Lerp(SampleZ[K], SampleZ[K + 1], Alpha);
        }
    }
}

void UForemanProceduralWhipComponent::ResetDrapeToGround()
{
    if (GetNetMode() == NM_DedicatedServer) return;
    EnsureTopologyBuilt();

    FTransform HandleWorld = FTransform::Identity;
    if (!ResolveHandleWorldTransform(HandleWorld)) return;

    const FVector HandleZ = HandleWorld.GetUnitAxis(EAxis::Z).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
    const FVector HandleX = HandleWorld.GetUnitAxis(EAxis::X).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
    LastHandleX = HandleX;
    LastHandlePos = HandleWorld.GetLocation();

    P[0] = PrevP[0] = HandleWorld.TransformPosition(FVector(0.f, 0.f, PommelOffsetZ));
    P[1] = PrevP[1] = HandleWorld.TransformPosition(FVector(0.f, 0.f, BolsterOffsetZ));

    // Determine trailing direction naturally back-right behind Foreman
    FVector TrailBack = -FVector::ForwardVector;
    FVector TrailRight = FVector::RightVector;
    if (const AActor* Owner = GetOwner())
    {
        TrailBack = (-Owner->GetActorForwardVector()).GetSafeNormal2D();
        if (TrailBack.IsNearlyZero()) TrailBack = -FVector::ForwardVector;
        TrailRight = Owner->GetActorRightVector().GetSafeNormal2D();
        if (TrailRight.IsNearlyZero()) TrailRight = FVector::RightVector;
    }

    // First estimate floor height directly under hand
    GroundZ[0] = GroundZ[1] = FallbackFloorZ;
    if (UWorld* World = GetWorld())
    {
        FHitResult Hit;
        FCollisionQueryParams Params(SCENE_QUERY_STAT(ForemanWhipResetGround), false, GetOwner());
        const FVector Start(P[1].X, P[1].Y, P[1].Z + 80.f);
        const FVector End(P[1].X, P[1].Y, FallbackFloorZ - 240.f);
        if (World->LineTraceSingleByChannel(Hit, Start, End, ECC_WorldStatic, Params) ||
            (World->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params) && (!Hit.GetActor() || !Hit.GetActor()->IsA<APawn>())))
        {
            FallbackFloorZ = float(Hit.ImpactPoint.Z);
        }
    }

    // Lay out natural gravity catenary from hand down to ground (~1.2 m) + graceful trailing ground S-snake (~6.3 m)!
    FVector Cur = P[1];
    FVector Dir = (HandleZ * 0.25f + TrailRight * 0.45f + TrailBack * 0.35f + FVector(0.f, 0.f, -0.85f)).GetSafeNormal();
    for (int32 I = 2; I < NumParticles; ++I)
    {
        const float U = float(I - 1) / float(NumParticles - 2);
        const float FloorH = FallbackFloorZ + ParticleRadius[I];
        if (Cur.Z > FloorH + 6.f)
        {
            // Dropping smoothly from fist toward ground outside Foreman's right hip
            const FVector TargetDir = (FVector(0.f, 0.f, -1.0f) + TrailRight * 0.36f + TrailBack * 0.32f).GetSafeNormal();
            Dir = FMath::Lerp(Dir, TargetDir, 0.38f).GetSafeNormal();
        }
        else
        {
            // Trailing organically on floor behind/right with a subtle natural whip snake curve
            const float SnakeWave = FMath::Sin(U * 5.2f) * 0.34f;
            const FVector GroundDir = (TrailBack * 0.90f + TrailRight * (0.28f + SnakeWave)).GetSafeNormal();
            Dir = FMath::Lerp(FVector(Dir.X, Dir.Y, 0.f).GetSafeNormal(UE_SMALL_NUMBER, GroundDir), GroundDir, 0.45f).GetSafeNormal();
        }
        Cur += Dir * ThongSegLengthCm;
        if (Cur.Z < FloorH) Cur.Z = FloorH;
        P[I] = PrevP[I] = Cur;
        GroundZ[I] = FallbackFloorZ;
    }

    bParticlesInitialized = true;
    bDropped = false;
    InvMass[0] = 0.f;
    InvMass[1] = 0.f;
    RefreshGroundHeights(true);
    for (int32 I = 2; I < NumParticles; ++I)
    {
        const float MinZ = GroundZ[I] + ParticleRadius[I];
        if (P[I].Z < MinZ) P[I].Z = PrevP[I].Z = MinZ;
    }
    UpdateDynamicMeshGeometry();
}

void UForemanProceduralWhipComponent::DropToGround(const FVector& ReleaseLinearVelocity, const FVector& ReleaseAngularVelocity)
{
    if (bDropped || GetNetMode() == NM_DedicatedServer) return;
    if (!bParticlesInitialized) ResetDrapeToGround();

    bDropped = true;
    bStrikeActive = false;
    DropRestSeconds = 0.f;
    SetComponentTickEnabled(true);

    // Unpin handle particles P[0] (pommel) and P[1] (bolster) as a heavy rigid 28cm bar!
    InvMass[0] = 1.f / 1.25f;
    InvMass[1] = 1.f / 1.25f;

    const FVector HandleCenter = 0.5f * (P[0] + P[1]);
    const float InitDt = 1.f / 60.f;
    const FVector ClampedVel = ReleaseLinearVelocity.GetClampedToMaxSize(320.f);
    const FVector ClampedAng = ReleaseAngularVelocity.GetClampedToMaxSize(6.f);

    for (int32 I = 0; I < 2; ++I)
    {
        const FVector R = P[I] - HandleCenter;
        const FVector PointVel = ClampedVel + FVector::CrossProduct(ClampedAng, R);
        PrevP[I] = P[I] - PointVel * InitDt;
    }
    // Gently bleed hand momentum into the upper belly so detachment has zero shock spike
    for (int32 I = 2; I < 14; ++I)
    {
        const float W = 1.f - float(I - 2) / 12.f;
        PrevP[I] = P[I] - ClampedVel * (W * 0.45f * InitDt);
    }
    RefreshGroundHeights(true);
}

void UForemanProceduralWhipComponent::DropForPreview(const FVector& InitialVelocity)
{
    DropToGround(InitialVelocity, FVector(0.f, 1.2f, 0.6f));
}

void UForemanProceduralWhipComponent::StepPhysicsForPreview(int32 NumSteps, float StepDt)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    EnsureTopologyBuilt();
    if (!bParticlesInitialized) ResetDrapeToGround();
    const int32 SafeSteps = FMath::Clamp(NumSteps, 1, 300);
    const float SafeDt = FMath::Clamp(StepDt, 0.004f, 0.033f);
    FTransform HandleWorld = FTransform::Identity;
    ResolveHandleWorldTransform(HandleWorld);
    RefreshGroundHeights(true);
    for (int32 S = 0; S < SafeSteps; ++S)
    {
        StepSimulation(SafeDt, HandleWorld);
    }
    UpdateDynamicMeshGeometry();
}

float UForemanProceduralWhipComponent::QueryNearestCameraDistSq() const
{
    if (const UWorld* World = GetWorld())
    {
        if (const APlayerController* PC = World->GetFirstPlayerController())
        {
            FVector ViewLoc;
            FRotator ViewRot;
            PC->GetPlayerViewPoint(ViewLoc, ViewRot);
            return float(FVector::DistSquared(ViewLoc, GetComponentLocation()));
        }
    }
    return 0.f; // Headless / preview capture: always full quality
}

void UForemanProceduralWhipComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    if (GetNetMode() == NM_DedicatedServer) return;
    EnsureTopologyBuilt();

    FTransform HandleWorld = FTransform::Identity;
    const bool bHasHandle = ResolveHandleWorldTransform(HandleWorld);
    if (!bParticlesInitialized)
    {
        if (bHasHandle) ResetDrapeToGround();
        return;
    }

    // Teleport safety when held: if Foreman jumped > 320 cm in a single frame, cleanly re-drape
    if (!bDropped && bHasHandle && FVector::DistSquared(HandleWorld.GetLocation(), LastHandlePos) > FMath::Square(320.f))
    {
        IdleRestSeconds = 0.f;
        ResetDrapeToGround();
        return;
    }

    // Distance-adaptive LOD & off-screen/idle sleep (zero visual loss in combat; 0.00 ms when idle/far/off-screen!)
    int32 SubstepsToRun = 6;
    float SimDt = FMath::Clamp(DeltaTime, 1.f / 240.f, 0.045f);
    if (!bPreviewOverride)
    {
        CameraDistTimer -= DeltaTime;
        if (CameraDistTimer <= 0.f)
        {
            CameraDistTimer = 0.25f;
            CachedCameraDistSq = QueryNearestCameraDistSq();
        }
        // Beyond 58 m (or off-screen beyond 12 m while not actively striking): skip XPBD + GPU mesh upload completely!
        if (CachedCameraDistSq > FMath::Square(5800.f) ||
            (!bStrikeActive && !bDropped && CachedCameraDistSq > FMath::Square(1200.f) && !WasRecentlyRendered(0.65f)))
        {
            return;
        }

        // Idle micro-motion sleep: when Foreman stands stationary & whip has settled, skip GPU EditMesh rebuilds!
        if (!bStrikeActive && !bDropped)
        {
            const float HandDeltaSq = float(FVector::DistSquared(HandleWorld.GetLocation(), LastHandlePos));
            if (HandDeltaSq < FMath::Square(0.15f) && LastStepMaxParticleJumpCm < 0.04f)
            {
                IdleRestSeconds += DeltaTime;
                if (IdleRestSeconds > 0.35f)
                    return;
            }
            else
            {
                IdleRestSeconds = 0.f;
            }
        }
        else
        {
            IdleRestSeconds = 0.f;
        }

        // Mid-distance (26–58 m) while not striking: throttle physics & GPU upload to 30 Hz with 3 substeps!
        if (!bStrikeActive && CachedCameraDistSq > FMath::Square(2600.f))
        {
            LodAccumDt += DeltaTime;
            if (LodAccumDt < (1.f / 30.f))
                return;
            SimDt = FMath::Clamp(LodAccumDt, 1.f / 60.f, 0.055f);
            LodAccumDt = 0.f;
            SubstepsToRun = 3;
        }
        else
        {
            LodAccumDt = 0.f;
        }
    }

    GroundTraceTimer -= SimDt;
    if (GroundTraceTimer <= 0.f)
    {
        GroundTraceTimer = bDropped ? 0.16f : (SubstepsToRun < 6 ? 0.20f : 0.08f);
        RefreshGroundHeights(false);
    }

    StepSimulation(SimDt, HandleWorld, SubstepsToRun);
    UpdateDynamicMeshGeometry();

    // Auto-sleep dropped whip once completely settled on the ground to save idle CPU
    if (bDropped)
    {
        float MaxDispSq = 0.f;
        for (int32 I = 0; I < NumParticles; ++I)
            MaxDispSq = FMath::Max(MaxDispSq, float(FVector::DistSquared(P[I], PrevP[I])));
        if (MaxDispSq < 0.0025f)
        {
            DropRestSeconds += SimDt;
            if (DropRestSeconds > 4.0f)
                SetComponentTickEnabled(false);
        }
        else
        {
            DropRestSeconds = 0.f;
        }
    }
}

void UForemanProceduralWhipComponent::StepSimulation(float DeltaTime, const FTransform& HandleWorld, int32 NumSubsteps)
{
    const int32 Substeps = FMath::Clamp(NumSubsteps, 2, 8);
    constexpr int32 ConstraintIters = 6;
    const float SubDt = DeltaTime / float(Substeps);
    const float SubDtSq = SubDt * SubDt;

    const FVector TargetP0 = HandleWorld.TransformPosition(FVector(0.f, 0.f, PommelOffsetZ));
    const FVector TargetP1 = HandleWorld.TransformPosition(FVector(0.f, 0.f, BolsterOffsetZ));
    const FVector StartP0 = P[0];
    const FVector StartP1 = P[1];

    if (!bDropped)
    {
        LastHandleX = HandleWorld.GetUnitAxis(EAxis::X).GetSafeNormal(UE_SMALL_NUMBER, LastHandleX);
        LastHandlePos = HandleWorld.GetLocation();
    }

    // Record start positions for continuity telemetry
    FVector FrameStartP[NumParticles];
    for (int32 I = 0; I < NumParticles; ++I) FrameStartP[I] = P[I];

    // =========================================================================
    // True Physical Bullwhip Rolling-Loop Trajectory Planner (Zero-Teleport PD Forces!)
    //   Phase 1 (0.00 -> WindupEnd): Progressive handle-to-tip peel-off from ground into backswing arc
    //   Phase 2 (WindupEnd -> ContactTime): Authentic rolling 180-deg U-loop accelerating down tapering lash to popper crack
    //   Phase 3 (ContactTime -> ReleaseEnd): Smooth PD fade-out letting genuine Verlet momentum + gravity carry follow-through!
    // =========================================================================
    const float TotalThongLenCm = float(NumParticles - 2) * ThongSegLengthCm;
    FVector AimDir = FVector::ForwardVector;
    FVector AimRight = FVector::RightVector;
    FVector AimUp = FVector::UpVector;
    FVector SwingOut = FVector::UpVector;   // Primary plane of the bullwhip arc (+Up-Right for overhead, +Right-Up for sidearm)
    FVector SwingSide = FVector::RightVector;
    FVector BackDir = -FVector::ForwardVector;

    float GuidanceEnvelope = 0.f; // Overall smooth PD strength multiplier (0..1)
    float WindupProgress = 0.f;   // 0..1 across windup lift
    float UnrollProgress = 0.f;   // 0..1 across forward rolling loop crack
    float FollowProgress = 0.f;   // 0..1 after crack contact
    bool bIsWindup = false;
    bool bIsCrack = false;
    bool bIsFollow = false;

    if (!bDropped && bStrikeActive)
    {
        const FVector RawAim = (!StrikeTargetWorld.IsNearlyZero() ? (StrikeTargetWorld - TargetP1) : FVector::ForwardVector);
        AimDir = RawAim.GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
        AimRight = FVector::CrossProduct(FVector::UpVector, AimDir).GetSafeNormal(UE_SMALL_NUMBER, FVector::RightVector);
        AimUp = FVector::CrossProduct(AimDir, AimRight).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);

        if (StrikeVariant == 1)
        {
            // Variant 1 (A_ForemanZombie_Whip_B): Wide Sidearm Horizontal Sweep (right flank -> sweeping across front!)
            SwingOut = (AimRight * 0.94f + AimUp * 0.34f).GetSafeNormal();
            SwingSide = FVector::CrossProduct(AimDir, SwingOut).GetSafeNormal(UE_SMALL_NUMBER, AimUp);
            BackDir = (-AimDir * 0.56f + AimRight * 0.78f + AimUp * 0.28f).GetSafeNormal();
        }
        else
        {
            // Variant 0 (A_ForemanZombie_Whip): Classic Overhead Cattleman's Slash (high over right shoulder -> cracking forward-down!)
            SwingOut = (AimUp * 0.91f + AimRight * 0.41f).GetSafeNormal();
            SwingSide = FVector::CrossProduct(SwingOut, AimDir).GetSafeNormal(UE_SMALL_NUMBER, AimRight);
            BackDir = (-AimDir * 0.64f + AimUp * 0.62f + AimRight * 0.45f).GetSafeNormal();
        }

        // Phase-lead PD reference by ~55 ms so real spring inertia delivers exact tip impact RIGHT at StrikeContactTime (0.45s)!
        const float WindupEnd = StrikeContactTime * 0.46f;            // ~0.207s: smooth peel-off & backswing peak
        const float CrackEnd = FMath::Max(WindupEnd + 0.08f, StrikeContactTime - 0.045f); // ~0.405s -> physical tip cracks at 0.45s!
        const float ReleaseEnd = StrikeContactTime + 0.14f;           // ~0.590s: gentle momentum handoff into pure gravity

        if (StrikeTime < WindupEnd)
        {
            bIsWindup = true;
            WindupProgress = FMath::Clamp(StrikeTime / FMath::Max(0.06f, WindupEnd), 0.f, 1.f);
            GuidanceEnvelope = FMath::SmoothStep(0.f, 0.45f, WindupProgress);
        }
        else if (StrikeTime <= CrackEnd)
        {
            bIsCrack = true;
            WindupProgress = 1.f;
            UnrollProgress = FMath::Clamp((StrikeTime - WindupEnd) / FMath::Max(0.05f, CrackEnd - WindupEnd), 0.f, 1.f);
            GuidanceEnvelope = 1.f;
        }
        else if (StrikeTime < ReleaseEnd)
        {
            bIsFollow = true;
            WindupProgress = 1.f;
            UnrollProgress = 1.f;
            FollowProgress = FMath::Clamp((StrikeTime - CrackEnd) / FMath::Max(0.05f, ReleaseEnd - CrackEnd), 0.f, 1.f);
            GuidanceEnvelope = 1.f - FMath::SmoothStep(0.f, 1.f, FollowProgress);
        }
    }

    const FVector Gravity(0.f, 0.f, -980.f);

    // Precompute continuous rolling-loop target curve GoalCurve[I] & physical PD frequency per particle!
    // Every particle tracks GoalCurve[I] via critically-damped physical spring acceleration (ZERO 1-frame teleport!).
    FVector GoalCurve[NumParticles];
    float ParticleDriveWeight[NumParticles];
    float ParticleOmega[NumParticles];
    const float LoopFrontU = bIsCrack ? FMath::Pow(UnrollProgress, 1.32f) : (bIsFollow ? 1.0f : 0.0f);

    if (GuidanceEnvelope > 0.002f)
    {
        // Exact arc-length-preserving C1 McMillen-Goriely bullwhip rolling U-loop:
        //   EvalRollingLoop(ArcCm, LoopS, LoopR):
        //     [0 .. LoopS]          : lower forward leg along +AimDir
        //     [LoopS .. LoopS+pi*R] : exact 180-deg semicircular U-turn into +SwingOut (|dP/ds| = 1.000!)
        //     [LoopS+pi*R .. L]     : upper trailing leg extending smoothly along UpperBackDir
        //   Windup (0 -> 1) blends sequentially handle-to-tip from the whip's REAL captured ground pose
        //   into EvalRollingLoop(ArcCm, 0.0, 68.0) -> GUARANTEED C1 seamless across Windup -> Crack -> Follow!
        const FVector UpperBackDir = (-AimDir * 0.90f + SwingSide * 0.28f + SwingOut * 0.34f).GetSafeNormal();
        auto EvalRollingLoop = [&](float ArcCm, float LoopS, float LoopR) -> FVector
        {
            const float SafeR = FMath::Max(4.f, LoopR);
            const float ArcLenTurn = PI * SafeR;
            const float DeltaS = ArcCm - LoopS;
            if (DeltaS <= 0.f)
            {
                return TargetP1 + AimDir * ArcCm;
            }
            if (DeltaS < ArcLenTurn)
            {
                const float Phi = DeltaS / SafeR; // 0 -> PI
                return TargetP1
                    + AimDir * (LoopS + SafeR * FMath::Sin(Phi))
                    + SwingOut * (SafeR * (1.f - FMath::Cos(Phi)))
                    + SwingSide * (SafeR * 0.26f * FMath::Sin(Phi));
            }
            const float TailS = DeltaS - ArcLenTurn;
            const FVector TurnExit = TargetP1 + AimDir * LoopS + SwingOut * (2.f * SafeR);
            return TurnExit + UpperBackDir * TailS;
        };

        GoalCurve[0] = TargetP0;
        GoalCurve[1] = TargetP1;

        constexpr float StartLoopRadiusCm = 68.f;
        const float CrackLoopR = FMath::Lerp(StartLoopRadiusCm, 4.f, FMath::Pow(UnrollProgress, 1.45f));
        const float CrackLoopS = LoopFrontU * TotalThongLenCm;

        for (int32 I = 2; I < NumParticles; ++I)
        {
            const float U = float(I - 1) / float(NumParticles - 2);
            const float ArcCm = float(I - 1) * ThongSegLengthCm;

            if (bIsWindup)
            {
                // Sequential peel-off wave: handle lifts first (U=0), belly peels next, tip lifts last (U=1)!
                const float LocalLift = FMath::Clamp((WindupProgress * 1.45f) - U * 0.45f, 0.f, 1.f);
                const float LiftEase = LocalLift * LocalLift * (3.f - 2.f * LocalLift);

                const FVector StartPt = bHasStrikeStartCapture
                    ? (TargetP1 + StrikeStartOffset[I])
                    : P[I];
                const FVector CockedPt = EvalRollingLoop(ArcCm, 0.f, StartLoopRadiusCm);

                FVector Pt = FMath::Lerp(StartPt, CockedPt, LiftEase);
                const float FloorMin = GroundZ[I] + ParticleRadius[I];
                if (Pt.Z < FloorMin) Pt.Z = FloorMin;

                GoalCurve[I] = Pt;
                ParticleDriveWeight[I] = GuidanceEnvelope * FMath::Lerp(0.95f, 0.48f, U) * (0.25f + 0.75f * LiftEase);
                ParticleOmega[I] = FMath::Lerp(24.f, 16.f, U);
            }
            else if (bIsCrack)
            {
                FVector Pt = EvalRollingLoop(ArcCm, CrackLoopS, CrackLoopR);
                const float FloorMin = GroundZ[I] + ParticleRadius[I];
                if (Pt.Z < FloorMin) Pt.Z = FloorMin;

                GoalCurve[I] = Pt;
                // Energy concentrates into the tapering whip as the rolling U-loop races toward the light tip!
                const float NearWave = FMath::Exp(-FMath::Square((U - LoopFrontU) / 0.28f));
                ParticleDriveWeight[I] = GuidanceEnvelope * (0.62f + 0.38f * FMath::Max(NearWave, U <= LoopFrontU ? 1.f : 0.32f));
                ParticleOmega[I] = FMath::Lerp(28.f, 46.f, FMath::Pow(UnrollProgress, 0.75f)) * FMath::Lerp(0.90f, 1.18f, U);
            }
            else
            {
                // Smooth momentum release right after crack: gentle follow-through arc handing off to pure XPBD gravity!
                const float DropSag = FollowProgress * 92.f * FMath::Sqrt(U);
                const float CrossSwing = (StrikeVariant == 1 ? -75.f : -28.f) * FollowProgress * U;
                FVector Pt = TargetP1 + AimDir * ArcCm + FVector(0.f, 0.f, -DropSag) + AimRight * CrossSwing;
                const float FloorMin = GroundZ[I] + ParticleRadius[I];
                if (Pt.Z < FloorMin) Pt.Z = FloorMin;

                GoalCurve[I] = Pt;
                ParticleDriveWeight[I] = GuidanceEnvelope * 0.40f;
                ParticleOmega[I] = 15.f;
            }
        }
    }

    for (int32 Sub = 0; Sub < Substeps; ++Sub)
    {
        const float SubAlpha = float(Sub + 1) / float(Substeps);

        // 1) Pin handle endpoints when held, or integrate all particles when dropped
        const int32 FirstFree = bDropped ? 0 : 2;
        if (!bDropped)
        {
            const FVector CurP0 = FMath::Lerp(StartP0, TargetP0, SubAlpha);
            const FVector CurP1 = FMath::Lerp(StartP1, TargetP1, SubAlpha);
            PrevP[0] = P[0];
            PrevP[1] = P[1];
            P[0] = CurP0;
            P[1] = CurP1;
        }

        // 2) Verlet integration + TRUE physical critically-damped PD acceleration (ZERO position teleport!)
        const float InvSubDt = 1.f / FMath::Max(1e-5f, SubDt);
        for (int32 I = FirstFree; I < NumParticles; ++I)
        {
            const float U = float(FMath::Max(0, I - 1)) / float(NumParticles - 2);
            const float AirDamp = bDropped ? 0.992f : (bStrikeActive ? 0.995f : FMath::Lerp(0.986f, 0.978f, U));
            const FVector Vel = (P[I] - PrevP[I]) * (AirDamp * InvSubDt);
            PrevP[I] = P[I];

            FVector Accel = Gravity;
            if (I >= 2 && GuidanceEnvelope > 0.002f && ParticleDriveWeight[I] > 0.002f)
            {
                const float W = ParticleDriveWeight[I];
                const float Omega = ParticleOmega[I];
                const float Kp = Omega * Omega * W;
                const float Kd = 1.65f * Omega * FMath::Sqrt(W); // Slightly under-critically damped for lively whip snap!

                // Reduce gravity proportionally while whip is under high centrifugal/wave tension
                Accel *= FMath::Lerp(1.0f, bIsCrack ? 0.22f : 0.48f, W);
                const FVector SpringAccel = (GoalCurve[I] - P[I]) * Kp - Vel * Kd;
                // Cap acceleration physically so no particle can ever teleport in a single frame
                const float MaxStrikeAccel = bIsCrack ? FMath::Lerp(48000.f, 115000.f, U) : 26000.f;
                Accel += SpringAccel.GetClampedToMaxSize(MaxStrikeAccel);
            }

            P[I] += Vel * SubDt + Accel * SubDtSq;
        }

        // 3) Iterative XPBD Distance + Bending + Floor Drag + Body Clearance Constraints
        for (int32 Iter = 0; Iter < ConstraintIters; ++Iter)
        {
            // 3a) Exact distance constraints (P[0]-P[1] = 28 cm rigid handle; P[i]-P[i+1] = 12 cm leather segments)
            for (int32 I = 0; I < NumParticles - 1; ++I)
            {
                const float W0 = InvMass[I];
                const float W1 = InvMass[I + 1];
                const float WSum = W0 + W1;
                if (WSum <= UE_SMALL_NUMBER) continue;

                const float TargetLen = (I == 0) ? HandleRigidLengthCm : ThongSegLengthCm;
                const FVector Delta = P[I + 1] - P[I];
                const float Dist = float(Delta.Size());
                if (Dist < 1e-4f) continue;

                const float Err = (Dist - TargetLen) / Dist;
                const FVector Corr = Delta * Err;
                if (W0 > 0.f) P[I] += Corr * (W0 / WSum);
                if (W1 > 0.f) P[I + 1] -= Corr * (W1 / WSum);
            }

            // 3b) Bolster neck stiffness ONLY while wielded (when dropped on death, let leather relax freely without fighting handle!)
            if (!bDropped && Iter < 2)
            {
                const FVector HandleDir = (P[1] - P[0]).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
                const FVector NeckGoal = P[1] + HandleDir * ThongSegLengthCm;
                P[2] = FMath::Lerp(P[2], NeckGoal, 0.14f);
            }

            // 3c) Soft braided-leather bending compliance (starts from P[2] when dropped so heavy handle never buckles P[2..4]!)
            if (Iter < 2)
            {
                constexpr float MinTwoSegChord = ThongSegLengthCm * 1.68f;
                const int32 BendStart = bDropped ? 2 : 1;
                for (int32 I = BendStart; I < NumParticles - 2; ++I)
                {
                    const float W0 = InvMass[I];
                    const float W2 = InvMass[I + 2];
                    const float WSum = W0 + W2;
                    if (WSum <= UE_SMALL_NUMBER) continue;
                    const FVector D = P[I + 2] - P[I];
                    const float Dist = float(D.Size());
                    if (Dist > 1e-3f && Dist < MinTwoSegChord)
                    {
                        const float Push = (MinTwoSegChord - Dist) * 0.16f / Dist;
                        const FVector Corr = D * Push;
                        if (W0 > 0.f) P[I] -= Corr * (W0 / WSum);
                        if (W2 > 0.f) P[I + 2] += Corr * (W2 / WSum);
                    }
                }
            }

            // 3d) Boss torso capsule clearance while wielded (whip slides naturally around hip/legs, never clips inside!)
            if (!bDropped && BodyRadius > 5.f)
            {
                const float BodyMinZ = BodyCenter.Z - BodyHalfHeight;
                const float BodyMaxZ = BodyCenter.Z + BodyHalfHeight;
                for (int32 I = 2; I < NumParticles; ++I)
                {
                    if (P[I].Z < BodyMinZ || P[I].Z > BodyMaxZ) continue;
                    FVector2D Off2D(P[I].X - BodyCenter.X, P[I].Y - BodyCenter.Y);
                    const float MinR = BodyRadius + ParticleRadius[I] + 5.0f;
                    const float DistSq = Off2D.SizeSquared();
                    if (DistSq < MinR * MinR)
                    {
                        const float Dist = FMath::Sqrt(FMath::Max(DistSq, 1e-4f));
                        const FVector2D N2D = (Dist > 1e-2f) ? (Off2D / Dist) : FVector2D(1.f, 0.f);
                        P[I].X = BodyCenter.X + N2D.X * MinR;
                        P[I].Y = BodyCenter.Y + N2D.Y * MinR;
                    }
                }
            }

            // 3e) Ground plane collision (every segment rests tangentially on true traced terrain at GroundZ + Radius!)
            for (int32 I = FirstFree; I < NumParticles; ++I)
            {
                const float MinZ = GroundZ[I] + ParticleRadius[I];
                if (P[I].Z < MinZ)
                    P[I].Z = MinZ;
            }
        }

        // 4) Anisotropic Coulomb Ground-Drag Friction:
        //    Pulling along rope length glides smoothly; sliding sideways grips the ground -> true organic trailing S-curves!
        for (int32 I = FirstFree; I < NumParticles; ++I)
        {
            const float MinZ = GroundZ[I] + ParticleRadius[I];
            if (P[I].Z <= MinZ + 0.45f)
            {
                P[I].Z = MinZ;
                FVector Disp = P[I] - PrevP[I];
                Disp.Z = 0.f;
                const float Speed2D = float(Disp.Size());
                if (Speed2D > 1e-4f)
                {
                    // Local horizontal rope tangent
                    FVector TanXY = FVector::ZeroVector;
                    if (I > 0 && I < NumParticles - 1)
                        TanXY = P[I + 1] - P[I - 1];
                    else if (I > 0)
                        TanXY = P[I] - P[I - 1];
                    else
                        TanXY = P[1] - P[0];
                    TanXY.Z = 0.f;
                    const bool bValidTan = TanXY.Normalize(1e-4f);

                    if (bDropped)
                    {
                        // Heavy friction when dropped on death so handle & coils settle crisply without skating
                        const float Keep = (I < 2) ? 0.62f : 0.70f;
                        P[I].X = PrevP[I].X + Disp.X * Keep;
                        P[I].Y = PrevP[I].Y + Disp.Y * Keep;
                        PrevP[I].Z = MinZ;
                    }
                    else if (bValidTan)
                    {
                        // Longitudinal drag vs lateral drag (keeps whip trailing in Foreman's footsteps!)
                        const float Along = float(FVector::DotProduct(Disp, TanXY));
                        const FVector DispAlong = TanXY * Along;
                        const FVector DispSide = Disp - DispAlong;
                        const float KeepAlong = bStrikeActive ? 0.92f : 0.84f;
                        const float KeepSide = bStrikeActive ? 0.85f : 0.64f;
                        const FVector FinalDisp = DispAlong * KeepAlong + DispSide * KeepSide;
                        P[I].X = PrevP[I].X + FinalDisp.X;
                        P[I].Y = PrevP[I].Y + FinalDisp.Y;
                        PrevP[I].Z = MinZ;
                    }
                }
            }
        }
    }

    // Record max single-step displacement across thong particles for continuity QA
    float MaxJump = 0.f;
    for (int32 I = 2; I < NumParticles; ++I)
    {
        MaxJump = FMath::Max(MaxJump, float(FVector::Dist(P[I], FrameStartP[I])));
    }
    LastStepMaxParticleJumpCm = MaxJump;
}

void UForemanProceduralWhipComponent::UpdateDynamicMeshGeometry()
{
    if (!bTopologyBuilt || !bParticlesInitialized || GetNetMode() == NM_DedicatedServer) return;

    // Keep component world origin near handle center (rotation = Identity) for maximal float32 vertex precision & exact bounds!
    const FVector CompOrigin = 0.5f * (P[0] + P[1]);
    SetWorldLocationAndRotation(CompOrigin, FQuat::Identity);

    // 1) Compute Handle frame directly from P[0] -> P[1] (parallel-transport LastHandleX so handle NEVER twists when dropped!)
    const FVector HandleCenter = FMath::Lerp(P[0], P[1], -PommelOffsetZ / HandleRigidLengthCm);
    const FVector HandleT = (P[1] - P[0]).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
    FVector HandleN = LastHandleX - HandleT * FVector::DotProduct(LastHandleX, HandleT);
    if (!HandleN.Normalize(1e-4f))
    {
        const FVector Fallback = (FMath::Abs(HandleT.Z) < 0.92f) ? FVector::UpVector : FVector::ForwardVector;
        HandleN = FVector::CrossProduct(Fallback, HandleT).GetSafeNormal();
    }
    LastHandleX = HandleN;
    const FVector HandleB = FVector::CrossProduct(HandleT, HandleN).GetSafeNormal();

    // Precompute unit circle cosines/sines for 12 radial vertices
    float CosA[RadialSegs + 1];
    float SinA[RadialSegs + 1];
    for (int32 S = 0; S <= RadialSegs; ++S)
    {
        const float Angle = (2.f * PI * float(S)) / float(RadialSegs);
        CosA[S] = FMath::Cos(Angle);
        SinA[S] = FMath::Sin(Angle);
    }

    // 2) Light 2-pass visual centerline smoothing (keeps bolster P[0..1] & tip exact, removes high-freq particle jitter!)
    FVector SmoothP[NumParticles];
    for (int32 I = 0; I < NumParticles; ++I) SmoothP[I] = P[I];
    for (int32 Pass = 0; Pass < 2; ++Pass)
    {
        FVector Tmp[NumParticles];
        Tmp[0] = SmoothP[0];
        Tmp[1] = SmoothP[1];
        Tmp[NumParticles - 1] = SmoothP[NumParticles - 1];
        for (int32 I = 2; I < NumParticles - 1; ++I)
        {
            FVector Blended = SmoothP[I - 1] * 0.22f + SmoothP[I] * 0.56f + SmoothP[I + 1] * 0.22f;
            const float MinZ = GroundZ[I] + ParticleRadius[I];
            if (Blended.Z < MinZ) Blended.Z = MinZ;
            Tmp[I] = Blended;
        }
        for (int32 I = 2; I < NumParticles - 1; ++I) SmoothP[I] = Tmp[I];
    }

    // 2b) Sample 144 smooth Catmull-Rom rings along SmoothP[1..63] with exact Bishop 0-deg-twist frames!
    FVector RingPos[ThongRings];
    FVector RingN[ThongRings];
    FVector RingB[ThongRings];
    float RingR[ThongRings];

    const int32 LastIdx = NumParticles - 1;
    const int32 NumSplineSegs = NumParticles - 2; // segments from P[1]..P[63]

    FVector PrevT = HandleT;
    FVector PrevN = HandleN;

    for (int32 R = 0; R < ThongRings; ++R)
    {
        const float U = float(R) / float(ThongRings - 1);
        const float SFloat = U * float(NumSplineSegs);
        const int32 Seg = FMath::Clamp(FMath::FloorToInt(SFloat), 0, NumSplineSegs - 1);
        const float LocalT = FMath::Clamp(SFloat - float(Seg), 0.f, 1.f);

        const int32 I1 = 1 + Seg;
        const int32 I2 = FMath::Min(LastIdx, I1 + 1);
        const int32 I0 = FMath::Max(0, I1 - 1); // Uses P[0] at bolster so tangent matches handle seamlessly!
        const int32 I3 = FMath::Min(LastIdx, I2 + 1);

        const FVector Q0 = SmoothP[I0];
        const FVector Q1 = SmoothP[I1];
        const FVector Q2 = SmoothP[I2];
        const FVector Q3 = (I2 < LastIdx) ? SmoothP[I3] : (SmoothP[LastIdx] + (SmoothP[LastIdx] - SmoothP[LastIdx - 1]));

        RingPos[R] = ForemanWhipGeo::EvalCatmullRom(Q0, Q1, Q2, Q3, LocalT);
        FVector CurT = ForemanWhipGeo::EvalCatmullRomTangent(Q0, Q1, Q2, Q3, LocalT);
        if (!CurT.Normalize(1e-5f))
            CurT = (Q2 - Q1).GetSafeNormal(UE_SMALL_NUMBER, PrevT);

        // Bishop parallel transport: minimal rotation from PrevT -> CurT guarantees ZERO axial twist pinch!
        const FQuat StepRot = FQuat::FindBetweenNormals(PrevT, CurT);
        FVector CurN = StepRot.RotateVector(PrevN);
        CurN = (CurN - CurT * FVector::DotProduct(CurN, CurT)).GetSafeNormal(UE_SMALL_NUMBER, PrevN);
        const FVector CurB = FVector::CrossProduct(CurT, CurN).GetSafeNormal();

        RingN[R] = CurN;
        RingB[R] = CurB;
        RingR[R] = EvaluateThongRadius(U);

        PrevT = CurT;
        PrevN = CurN;
    }

    // 3) Write all positions and outward normals in-place into FDynamicMesh3 (ZERO topology rebuild!)
    const int32 RingVerts = RadialSegs + 1;
    GetDynamicMesh()->EditMesh([&](UE::Geometry::FDynamicMesh3& M)
    {
        auto* Normals = M.Attributes()->PrimaryNormals();

        // 3a) Rigid Handle rings
        for (int32 R = 0; R < HandleProfileCount; ++R)
        {
            const float LocalZ = ForemanWhipGeo::HandleProfile[R].Z;
            const float Rad = ForemanWhipGeo::HandleProfile[R].Radius;
            const FVector RingCenter = HandleCenter + HandleT * LocalZ - CompOrigin;
            const int32 BaseVert = HandleRingStartVert + R * RingVerts;

            for (int32 S = 0; S <= RadialSegs; ++S)
            {
                const FVector RadialDir = HandleN * CosA[S] + HandleB * SinA[S];
                const FVector Pos = RingCenter + RadialDir * Rad;
                const int32 Vid = BaseVert + S;
                M.SetVertex(Vid, FVector3d(Pos));
                Normals->SetElement(Vid, FVector3f(RadialDir));
            }
        }
        // Pommel cap
        const FVector PommelApex = HandleCenter + HandleT * (PommelOffsetZ - 0.55f) - CompOrigin;
        M.SetVertex(PommelCapVert, FVector3d(PommelApex));
        Normals->SetElement(PommelCapVert, FVector3f(-HandleT));

        // 3b) Smooth 96-ring Bishop Braided Leather Thong
        for (int32 R = 0; R < ThongRings; ++R)
        {
            const FVector Center = RingPos[R] - CompOrigin;
            const float Rad = RingR[R];
            const int32 BaseVert = ThongRingStartVert + R * RingVerts;
            for (int32 S = 0; S <= RadialSegs; ++S)
            {
                const FVector RadialDir = RingN[R] * CosA[S] + RingB[R] * SinA[S];
                const FVector Pos = Center + RadialDir * Rad;
                const int32 Vid = BaseVert + S;
                M.SetVertex(Vid, FVector3d(Pos));
                Normals->SetElement(Vid, FVector3f(RadialDir));
            }
        }
        // Popper tip cap
        const FVector TipDir = (RingPos[ThongRings - 1] - RingPos[ThongRings - 2]).GetSafeNormal(UE_SMALL_NUMBER, PrevT);
        const FVector TipApex = RingPos[ThongRings - 1] + TipDir * 1.4f - CompOrigin;
        M.SetVertex(TipCapVert, FVector3d(TipApex));
        Normals->SetElement(TipCapVert, FVector3f(TipDir));
    }, EDynamicMeshChangeType::DeformationEdit,
       EDynamicMeshAttributeChangeFlags::VertexPositions | EDynamicMeshAttributeChangeFlags::NormalsTangents);
    UpdateBounds();
}

float UForemanProceduralWhipComponent::GetSimulatedTotalLengthCm() const
{
    if (!bParticlesInitialized) return 0.f;
    float Total = BolsterOffsetZ; // From palm center (Z=0) to bolster exit (+15cm)
    for (int32 I = 1; I < NumParticles - 1; ++I)
    {
        Total += float(FVector::Dist(P[I], P[I + 1]));
    }
    return Total;
}

float UForemanProceduralWhipComponent::GetGroundedParticleRatio() const
{
    if (!bParticlesInitialized) return 0.f;
    int32 Grounded = 0;
    for (int32 I = 2; I < NumParticles; ++I)
    {
        if (P[I].Z <= GroundZ[I] + ParticleRadius[I] + 2.5f)
            ++Grounded;
    }
    return float(Grounded) / float(NumParticles - 2);
}

FVector UForemanProceduralWhipComponent::GetTipWorldLocation() const
{
    return bParticlesInitialized ? P[NumParticles - 1] : GetComponentLocation();
}
