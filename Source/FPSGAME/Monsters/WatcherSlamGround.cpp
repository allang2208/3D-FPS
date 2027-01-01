#include "WatcherSlamGround.h"

#include "Components/DynamicMeshComponent.h"
#include "Components/SkinnedMeshComponent.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "DynamicMesh/DynamicMeshAttributeSet.h"
#include "Engine/World.h"
#include "FPSCombatHealthComponent.h"
#include "GameFramework/Pawn.h"

namespace WatcherSlamGround
{
namespace
{
struct FSupport
{
    FVector Point = FVector::ZeroVector;
    FVector Normal = FVector::UpVector;
    bool bValid = false;
};

struct FFloorSampler
{
    UWorld* World;
    FCollisionQueryParams Query;
    FCollisionObjectQueryParams Objects;
    TArray<FHitResult> Hits;
    const UPrimitiveComponent* LastFloor = nullptr;

    FFloorSampler(UWorld* InWorld, const AActor* Ignore)
        : World(InWorld), Query(SCENE_QUERY_STAT(WatcherSlamFloor), true, Ignore)
    {
        Objects.AddObjectTypesToQuery(ECC_WorldStatic);
        Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    }

    bool IsFloor(const FHitResult& Hit) const
    {
        const UPrimitiveComponent* Component = Hit.GetComponent();
        if (!Component || Hit.bStartPenetrating || Hit.ImpactNormal.Z < 0.68) return false;
        if (Component == LastFloor) return true;
        if (Component->IsA<USkinnedMeshComponent>() || Component->IsSimulatingPhysics()
            || Component->GetCollisionResponseToChannel(ECC_Pawn) != ECR_Block) return false;
        const auto IsUnit = [](const AActor* Actor)
        {
            return Actor && (Actor->IsA<APawn>() || Actor->FindComponentByClass<UFPSCombatHealthComponent>());
        };
        const AActor* Actor = Component->GetOwner();
        for (int32 I = 0; Actor && I < 6; ++I, Actor = Actor->GetOwner())
            if (IsUnit(Actor)) return false;
        Actor = Component->GetOwner();
        for (int32 I = 0; Actor && I < 6; ++I, Actor = Actor->GetAttachParentActor())
            if (IsUnit(Actor)) return false;
        return true;
    }

    FSupport Next(const FSupport& From, const FVector& XY)
    {
        const FVector Delta(XY.X - From.Point.X, XY.Y - From.Point.Y, 0);
        const double PredictedZ = From.Point.Z - (Delta | From.Normal) / FMath::Max(0.68, From.Normal.Z);
        const FVector Predicted(XY.X, XY.Y, PredictedZ);
        const double Reach = FMath::Clamp(Delta.Size2D() * .65, 12., 46.);
        const FVector Offset(0, 0, Reach);
        Hits.Reset();
        World->LineTraceMultiByObjectType(Hits, Predicted + Offset, Predicted - Offset, Objects, Query);
        FSupport Best{Predicted, From.Normal, false};
        double BestScore = TNumericLimits<double>::Max();
        for (const FHitResult& Hit : Hits)
        {
            if (!IsFloor(Hit)) continue;
            // Integrate both slopes. Parallel horizontal faces at different heights are not a ramp.
            const FVector N = Hit.ImpactNormal;
            const double BackZ = From.Point.Z - (Delta | N) / N.Z;
            const double Error = FMath::Abs(Hit.ImpactPoint.Z - .5 * (PredictedZ + BackZ));
            if (Error > FMath::Clamp(Delta.Size2D() * .14, 5., 10.)) continue;
            const double Score = Error + .25 * FMath::Abs(Hit.ImpactPoint.Z - PredictedZ);
            if (Score < BestScore)
            {
                Best = {Hit.ImpactPoint, N, true};
                LastFloor = Hit.GetComponent();
                BestScore = Score;
            }
        }
        return Best;
    }
};
}

void FindContact(UWorld* World, const AActor* Caster, const FVector& Feet, FVector& Contact, FVector& Normal)
{
    FFloorSampler Floor(World, Caster);
    FSupport Last = Floor.Next({Feet, FVector::UpVector, false}, Feet);
    const int32 Steps = FMath::Clamp(FMath::CeilToInt(FVector::Dist2D(Feet, Contact) / 42.), 1, 8);
    for (int32 I = 1; I <= Steps; ++I)
    {
        // Preserve the attack XY even if an obstacle obscures a sample. Only a real
        // support may supply a new height, never an extrapolated point on a shelf.
        const FSupport S = Floor.Next(Last, FMath::Lerp(Feet, Contact, double(I)/Steps));
        if (S.bValid) Last = S;
    }
    Contact.Z = Last.Point.Z;
    Normal = Last.Normal;
}

bool Project(UWorld* World, const AActor* Ignore, const FVector& Center, const FVector& Normal,
    float Radius, bool bImpact, UDynamicMeshComponent* Surface)
{
    using namespace UE::Geometry;
    if (!World || !Surface) return false;
    constexpr int32 Sectors = 56;
    constexpr int32 Rows = 9;
    constexpr double Lift = 1.4;
    FFloorSampler Floor(World, Ignore);
    TArray<FSupport> Samples;
    Samples.SetNum(Rows * Sectors);
    const FSupport Anchor = Floor.Next({Center, Normal, false}, Center);
    const double MaxR = Radius * (bImpact ? 1.12 : 1.);
    for (int32 C = 0; C < Sectors; ++C)
    {
        const double Angle = UE_TWO_PI * C / Sectors;
        const FVector Dir(FMath::Cos(Angle), FMath::Sin(Angle), 0);
        FSupport Last = Anchor;
        Samples[C] = Anchor;
        for (int32 R = 1; R < Rows; ++R)
        {
            const FVector XY = Center + Dir * (MaxR * R / (Rows - 1));
            FSupport& S = Samples[R * Sectors + C];
            S = Floor.Next(Last, XY);
            if (S.bValid) Last = S;
        }
    }

    FDynamicMesh3 Mesh;
    Mesh.EnableAttributes();
    auto* UV = Mesh.Attributes()->PrimaryUV();
    auto* Normals = Mesh.Attributes()->PrimaryNormals();
    constexpr int32 Stride = Sectors + 1;
    const auto Sample = [&Samples](int32 Id) -> const FSupport&
    {
        return Samples[(Id / Stride) * Sectors + (Id % Stride) % Sectors];
    };
    for (int32 R = 0; R < Rows; ++R)
    {
        for (int32 C = 0; C <= Sectors; ++C)
        {
            const FSupport& S = Sample(R * Stride + C);
            const FVector Local = S.Point - Center;
            Mesh.AppendVertex(Local + FVector(0, 0, Lift));
            Normals->AppendElement(FVector3f(S.Normal));
            UV->AppendElement(bImpact ? FVector2f(float(Local.X / Radius), float(Local.Y / Radius))
                : FVector2f(float(C) / Sectors, float(R) / (Rows - 1)));
        }
    }
    const auto Connected = [](const FSupport& A, const FSupport& B)
    {
        const FVector D = A.Point - B.Point;
        return (A.Normal | B.Normal) > .58 && FMath::Abs(D | (A.Normal + B.Normal).GetSafeNormal()) < 10.;
    };
    const auto Add = [&](int32 I, int32 J, int32 K)
    {
        const FSupport& A = Sample(I);
        const FSupport& B = Sample(J);
        const FSupport& C = Sample(K);
        if (!A.bValid || !B.bValid || !C.bValid || !Connected(A, B) || !Connected(B, C) || !Connected(C, A)) return;
        const int32 T = Mesh.AppendTriangle(I, J, K);
        if (T < 0) return;
        const FIndex3i Tri(I, J, K);
        UV->SetTriangle(T, Tri);
        Normals->SetTriangle(T, Tri);
    };
    for (int32 R = 0; R < Rows - 1; ++R)
    {
        for (int32 C = 0; C < Sectors; ++C)
        {
            const int32 A = R * Stride + C;
            if (R) Add(A, A + 1, A + Stride + 1);
            Add(A, A + Stride + 1, A + Stride);
        }
    }
    const bool bVisible = Mesh.TriangleCount() > 0;
    Surface->SetWorldTransform(FTransform(FQuat::Identity, Center));
    Surface->SetMesh(MoveTemp(Mesh));
    Surface->SetVisibility(bVisible);
    return bVisible;
}
}
