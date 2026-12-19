#pragma once

// Native M1911-family reload source seconds (ordinary and empty share the
// insertion keys). Use the owning hand's source clock, never clip percentages.
namespace FPSBodyPistolMagazineTiming
{
inline constexpr float Withdraw=.25f,Release=.3167f,Appear=.78f,Seat=1.05f;
// Begin the free hand's approach before the magazine appears. This preparation
// does not alter release/appearance/seating or the gameplay reload clock.
inline constexpr float HandArrive=.55f,HandRelease=1.20f;

struct FContacts
{
    float WithdrawTime, ReleaseTime, AppearTime, SeatTime, ReachTime, LetGoTime;
};
// X13 keeps its own source time even on an independent hand. Both the body
// wrist solver and magazine presentation must use the same magazine variant.
FContacts X13(bool bEmpty,float SourceLength);

// First-person master frame numbers. Paired pistols keep their independent one-handed clock.
inline FContacts ForPose(bool bDE50Single, bool bEmpty, bool bNightjarSingle=false)
{
    if (bNightjarSingle)
    {
        if (bEmpty) return {.25f,.40f,.94f,88.f/60.f,.72f,1.69f};
        return {.22f,22.f/60.f,1.f,94.f/60.f,.74f,1.80f};
    }
    if (!bDE50Single) return {Withdraw,Release,Appear,Seat,HandArrive,HandRelease};
    if (bEmpty) return {30.f/180.f, 42.f/180.f, 146.f/180.f, 186.f/180.f, 108.f/180.f, 199.f/180.f};
    return {102.f/180.f, 126.f/180.f, 179.f/180.f, 222.f/180.f, 125.f/180.f, 250.f/180.f};
}
}
