#pragma once
#include "CoreMinimal.h"

class USkeletalMesh;
class USkeletalMeshComponent;
struct FComponentSpacePoseContext;

// Proxy-owned world-space necklace. Rigid ring bones are leaves, never combat bodies.
struct FSerpentIron
{
    static constexpr int32 Count = 23;
    static constexpr int32 Drivers = 5;
    void Prepare(USkeletalMeshComponent* Mesh, float Dt);
    void Apply(FComponentSpacePoseContext& Output);
private:
    TWeakObjectPtr<USkeletalMesh> Bound;
    FTransform Frame = FTransform::Identity;
    FTransform RefDrivers[Drivers], RefLinks[Count];
    int32 DriverIds[Drivers]{}, LinkIds[Count]{};
    FVector GuideNormals[Count], RestTangents[Count];
    double Pitch[Count-1]{};
    FVector Points[Count], Speeds[Count], LastAnchors[Count];
    float Seconds=0.f;
    bool Ready=false, Active=false, Initialized=false;
    void Bind(const USkeletalMesh& Mesh);
    void Advance(const FVector* Targets, const FVector* Normals);
};
