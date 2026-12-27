#pragma once

#include "CoreMinimal.h"

class UAnimSequence;
struct FWeaponHandling;

// One independent instance per visible rig. Only the game thread reads a
// sequence or handling data. The animation worker receives a rigid delta.
namespace GunplayRecoil
{
struct FTrack;
struct FLongProfile;

struct FDelta
{
    FVector Shift=FVector::ZeroVector;   // component cm at the animated gun root
    FQuat Turn=FQuat::Identity;
    bool Active=false;
};

struct FImpulse
{
    const FTrack* Track=nullptr;
    const FLongProfile* LongGun=nullptr;
    float FillScale=1.f;
    float Gain=1.f;
    float Recovery=1.f;
    float Length=0.f;
    float Rate=1.f;
};

class FPlayer
{
public:
    bool Begin(UAnimSequence* Clip,const FWeaponHandling& Handling,float Modifier,float PlayRate,double Now,
        const FString& Definition=FString());
    bool BeginLong(const FString& Definition,UAnimSequence* Clip,const FWeaponHandling& Handling,
        float Modifier,float PlayRate,double Now,float FillScale);
    bool IsLong() const { return Current.LongGun!=nullptr; }
    void SetOptics(float Weight,float Zoom,float Convergence);
    void UpdateLong(const FString& Definition,UAnimSequence* Action,float ClipTime,float Alpha,
        float Aim,double Now,float Dt,float& SettledAxialCM);
    FDelta InAction,AfterBlend;
    bool Matches(const UAnimSequence* Clip) const;
    bool Continues(const UAnimSequence* Clip) const {return Previous.Track&&Matches(Clip);}
    FDelta Sample(UAnimSequence* Clip,float ClipTime,float Alpha);
    void Reset();
private:
    TWeakObjectPtr<UAnimSequence> Sequence;
    FImpulse Current,Previous;
    double Started=0.;
    float PriorAge=0.f;
    float OpticWeight=0.f,ZoomT=0.f,OpticConvergence=1.f;
    void Start(const FTrack* Track,UAnimSequence* Clip,const FWeaponHandling& Handling,
        float Modifier,float PlayRate,double Now,const FLongProfile* LongGun);
};
}
