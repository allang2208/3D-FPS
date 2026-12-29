#pragma once

#include "CoreMinimal.h"

class USkeletalMeshComponent;
class UMaterialInterface;

/** Immutable first-person binding. Ratios are relative to the original
 *  blue cloth. All three cloth layers share one response per hand. */
struct FFPSRobeCuffStyle
{
    FName Item;
    const TCHAR* SourceFolder;
    const TCHAR* OriginalPrefix;
    const TCHAR* MeshPrefix;
    const TCHAR* SurfacePrefix;
    float Compliance;
    float ReturnRate;
    float SpeedRetention;
    float Shortening;
    float Torsion;
    static const FFPSRobeCuffStyle* Find(FName ItemId);
    static const FFPSRobeCuffStyle& Blue();
    int32 RequestedVersion() const;
};

/** Reduced cloth model in the moving reference frame of each view arm.
 *  One fixed ring and four moving rings. R3 adds longitudinal travel
 *  and wrist torsion to the existing radial contacts and cuff pendulum.
 */
class FFPSBlueMageCuff
{
public:
    explicit FFPSBlueMageCuff(int32 Version,const FFPSRobeCuffStyle* Cut=nullptr)
        :Style(Cut?*Cut:FFPSRobeCuffStyle::Blue()),bSoft(Version>=2),bDraped(Version==3){}
    static int32 Revision();
    static FString TailoredPath(const FString& Original,const FFPSRobeCuffStyle* Cut=nullptr);
    static void AddMaterials(TArray<FString>& Paths,int32 Version=1,const FFPSRobeCuffStyle* Cut=nullptr);
    static bool Bind(USkeletalMeshComponent& Shirt, const TArray<FString>& Paths,const FFPSRobeCuffStyle* Cut=nullptr);
    void Reset(USkeletalMeshComponent& Shirt);
    void Advance(int32 Side, const FTransform& Elbow, const FVector& Axis, float ArmLength,
        const FVector& Acceleration, float AxialForce, float Delta, float Strength, bool bRestart,
        const FVector& PalmDirection,const FQuat& WristRotation,float JumpWeight=0.f);
    float Channel(int32 Index) const {return Fold[Index];}
    bool HasDrape() const {return bDraped;}
    const FLinearColor& Wave(int32 Index) const {return Waves[Index];}
    void Write(USkeletalMeshComponent& Shirt);

private:
    static constexpr int32 Segments=16;
    static constexpr int32 Rings=5;
    static constexpr int32 Count=Rings*Segments;
    // Only the two rings projected into the material need display history.
    struct FVisibleRings
    {
        float Mid[Segments],Tip[Segments];
        void Capture(const float* Field)
        {
            FMemory::Memcpy(Mid,Field+2*Segments,sizeof(Mid));
            FMemory::Memcpy(Tip,Field+4*Segments,sizeof(Tip));
        }
        void Blend(const float* Field,const FVisibleRings& Prior,float PriorWeight)
        {
            for(int32 I=0;I<Segments;++I)
            {
                Mid[I]=FMath::Lerp(Field[2*Segments+I],Prior.Mid[I],PriorWeight);
                Tip[I]=FMath::Lerp(Field[4*Segments+I],Prior.Tip[I],PriorWeight);
            }
        }
    };
    struct FState
    {
        float Offset[Count]={};
        float Speed[Count]={};
        float Draw[Count]={};
        float DrawSpeed[Count]={};
        FQuat LastWrist=FQuat::Identity;
        float TurnInput=0.f;
        float Twist=0.f;
        float TwistSpeed=0.f;
        FVector Reference=FVector::ZeroVector;
        FVector3f Gather=FVector3f::ZeroVector;
        FVector3f GatherSpeed=FVector3f::ZeroVector;
        float Remaining=0.f;
        FVisibleRings PriorOffset{},PriorDraw{};
        float PriorTwist=0.f;
        bool bHavePriorStep=false;
        bool bValid=false;
    };
    FState Arms[2];
    const FFPSRobeCuffStyle& Style;
    bool bSoft=false;
    bool bDraped=false;
    FLinearColor Waves[4]={FLinearColor::Transparent,FLinearColor::Transparent,
        FLinearColor::Transparent,FLinearColor::Transparent};
    float Fold[12]={};
    // 8 paired floats per arm per frame, then four frame/scale pairs.
    float Data[36]={};
    float Sent[36]={};
    void AdvanceDraw(FState& State,float ForceU,float ForceV,float Compression);
    void Step(FState& State, float ForceU, float ForceV, float Compression);
};
