#pragma once

#include "CoreMinimal.h"
#include "LightningTypes.h"
#include "Components/SplineComponent.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"

// NS_LightningChain's bolt silhouette and material controls on a moving blade.
// Local space is essential: the attachment root is the pawn, not this spline.
namespace BladeLightningMagic
{
    constexpr float Brightness=50.f;
    constexpr int32 OrbitCount=3;

    // One visual style across the entire enchantment. Equipment supplies
    // distances and surface contacts only. No per-item tuning or extra draws.
    namespace Fine
    {
        constexpr float MainScale=.91f;
        constexpr float ForkScale=.84f;
        constexpr float HairScale=.78f;
        constexpr float MinLife=.17f,MaxLife=.30f;
        constexpr float ReuseBendChance=.34f;
        constexpr float SingleFlashChance=.27f;
        constexpr float MainRoughness=.185f,ForkRoughness=.245f,JumpRoughness=.145f;
        constexpr float DetailDecay=.82f;

        // A few sharp offsets among many smaller ones, rather than an even
        // sawtooth. The distribution stays symmetric around the parent line.
        inline float Bend(float SignedOffset)
        {
            return SignedOffset*(.52f+.55f*FMath::Abs(SignedOffset));
        }
    }

    inline void BuildBolt(USplineComponent& Path,FRandomStream& Random,float FromX,float ToX,
        float Radius,float Phase,float Sweep)
    {
        const FLightningCast Spell{};
        const int32 Segments=FMath::Max(2,Spell.Segments);
        const float Length=FMath::Sqrt(FMath::Square(ToX-FromX)+FMath::Square(Radius*Sweep));
        Path.ClearSplinePoints(false);
        for(int32 I=0;I<=Segments;++I)
        {
            // The same fixed, end-pinned lightning as InitializeArc, with its
            // baseline bent along the V3 sweep instead of a target-to-target line.
            const float T=float(I)/Segments;
            const float Angle=Phase+Sweep*T;
            const FVector Radial(0,FMath::Cos(Angle),FMath::Sin(Angle));
            const FVector Along(ToX-FromX,-Radius*Sweep*Radial.Z,Radius*Sweep*Radial.Y);
            const FVector Side=FVector::CrossProduct(Along,Radial).GetSafeNormal();
            const float Amp=(I==0||I==Segments)?0.f:FMath::Min(.12f,Spell.Jitter)*Length*FMath::Sin(PI*T);
            const float Out=FMath::Max(Radius*.74f,Radius+Fine::Bend(Random.FRandRange(-1.f,1.f))*Amp);
            const FVector P=FVector(FMath::Lerp(FromX,ToX,T),0,0)+Radial*Out+Side*Fine::Bend(Random.FRandRange(-1.f,1.f))*Amp;
            Path.AddSplinePoint(P,ESplineCoordinateSpace::Local,false);
            Path.SetSplinePointType(I,ESplinePointType::Linear,false);
        }
        Path.UpdateSpline();
    }

    inline void Bind(UNiagaraComponent& FX,UNiagaraSystem* System,USplineComponent& Path,
        const USceneComponent& Anchor,float Width,bool bDetail)
    {
        FX.SetAsset(System);
        FX.SetForceSolo(true);
        FX.SetOnlyOwnerSee(true);
        if(const auto* Mesh=Cast<UPrimitiveComponent>(Anchor.GetAttachParent()))
            FX.SetFirstPersonPrimitiveType(Mesh->FirstPersonPrimitiveType);
        FX.SetTickBehavior(ENiagaraTickBehavior::UsePrereqs);
        FX.SetVariableObject(TEXT("User.BladeSpline"),&Path);
        FX.SetVariableFloat(TEXT("User.Progress"),1.f);
        FX.SetVariableFloat(TEXT("User._Width"),8.f*Width*(bDetail?Fine::MainScale:Fine::ForkScale));
        FX.SetVariableFloat(TEXT("User._Brightness"),Brightness);
        FX.SetVariableFloat(TEXT("User._ColorHue"),0.f);
        FX.SetVariableFloat(TEXT("User.Jitter"),0.f);
        FX.SetVariableFloat(TEXT("User._DetailSpeed"),.0013f);
        FX.SetVariableFloat(TEXT("User.MainPowerSpeed"),8.f);
        FX.SetVariableFloat(TEXT("User._DetailSpeedOffset"),6.f);
        FX.SetVariableBool(TEXT("User.AddDetail"),bDetail);
        FX.SetVariableBool(TEXT("User.AddMainPower"),true);
    }

    inline void Strike(UNiagaraComponent& FX,const USplineComponent& Path)
    {
        const FBox Bounds=Path.CalcBounds(FTransform::Identity).GetBox().ExpandBy(32.f);
        FX.SetSystemFixedBounds(Bounds);
        FX.SetEmitterFixedBounds(TEXT("Detail"),Bounds);
        FX.Activate(true);
    }

    inline FTransform Orbit(float Age,float Length,int32 I)
    {
        const float Phase=I*2.f*PI/3.f;
        const float Along=.15f+.70f*FMath::Frac(Age*(.19f+.027f*I)+I/3.f);
        const float Spin=Phase+Age*(I==1?-2.4f:1.9f)+.28f*FMath::Sin(Age*9.f+Phase);
        const FQuat Rotation=FQuat(FVector::ForwardVector,Spin)
            *FQuat(FVector::RightVector,.23f*FMath::Sin(Age*2.f+Phase));
        return FTransform(Rotation,FVector(Length*Along,0,0));
    }
}
