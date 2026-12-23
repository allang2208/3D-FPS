#pragma once
#include "CoreMinimal.h"
#include "UObject/WeakObjectPtr.h"

class ALoadbearerLord;
class USkeletalMesh;
struct FComponentSpacePoseContext;

// Kept on the animation proxy. World queries only run in Prepare, never on the evaluator.
struct FLoadbearerChain
{
    static constexpr int32 Links=5;
    void Prepare(ALoadbearerLord& Actor,float Dt);
    void Apply(FComponentSpacePoseContext& Output);

private:
    static constexpr int32 BodyCount=9;
    TWeakObjectPtr<USkeletalMesh> Bound;
    FTransform Frame=FTransform::Identity;
    int32 LinkIds[Links]{},BodyIds[BodyCount]{};
    int32 ApronTop=INDEX_NONE,ApronHem=INDEX_NONE;
    FVector HemSamples[4]{};
    double ApronAngle=0.;
    void SupportApron(FComponentSpacePoseContext& Output);
    FVector LocalAxes[Links]{};
    FVector Points[Links+1]{},Velocity[Links+1]{};
    FVector Ground=FVector::ZeroVector,Normal=FVector::UpVector;
    double Length[Links]{};
    float Delta=0.f,ProbeDelay=0.f;
    bool bValid=false,bLive=false,bInitialized=false,bFloor=false;
    void Bind(USkeletalMesh* Mesh);
};
