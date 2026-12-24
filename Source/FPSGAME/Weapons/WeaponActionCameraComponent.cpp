#include "WeaponActionCameraComponent.h"
#include "SprintCameraMotion.h"
#include "Camera/CameraComponent.h"
#include "Super90LoaderCameraReference.h"
#include "Super90LoaderAudioReference.h"
#include "Super90ReleaseTiming.h"
#include "HAL/IConsoleManager.h"

// Live strength dial for the reload/equip camera layer. The pose keys below stay
// the authored source motion; this only scales the offsets handed to the camera.
// Shot feedback has its own dial (fps.Camera.Shake).
static TAutoConsoleVariable<float> ActionShakeScale(TEXT("fps.Camera.ActionShake"),1.f,
    TEXT("Multiplier on the reload/equip camera shake. 1 = authored base."));

namespace WeaponActionCamera
{
struct FPose
{
    FVector Angles = FVector::ZeroVector; // Pitch, yaw, roll in degrees.
    FVector Position = FVector::ZeroVector; // Forward, right, up in centimetres.
};

struct FKey
{
    float Time;
    FVector Angles;
    FVector Position;
};

template <SIZE_T N>
FPose Curve(const FKey (&Keys)[N], float Time)
{
    for (SIZE_T I = 1; I < N; ++I)
    {
        if (Time <= Keys[I].Time)
        {
            const float Alpha = FMath::SmoothStep(Keys[I - 1].Time, Keys[I].Time, Time);
            return {FMath::Lerp(Keys[I - 1].Angles, Keys[I].Angles, Alpha),
                FMath::Lerp(Keys[I - 1].Position, Keys[I].Position, Alpha)};
        }
    }
    return {Keys[N - 1].Angles, Keys[N - 1].Position};
}

inline FPose CurveView(TConstArrayView<FKey> Keys, float Time)
{
    if (Keys.IsEmpty()) return {};
    for (int32 I = 1; I < Keys.Num(); ++I)
    {
        if (Time <= Keys[I].Time)
        {
            const float Alpha = FMath::SmoothStep(Keys[I - 1].Time, Keys[I].Time, Time);
            return {FMath::Lerp(Keys[I - 1].Angles, Keys[I].Angles, Alpha),
                FMath::Lerp(Keys[I - 1].Position, Keys[I].Position, Alpha)};
        }
    }
    return {Keys.Last().Angles, Keys.Last().Position};
}

void Impact(FPose& Pose, float Time, float Contact, float Duration,
    const FVector& Angles, const FVector& Position)
{
    const float Age = (Time - Contact) / Duration;
    if (Age <= 0.f || Age >= 1.f) return;
    // Give the contact time to register: push, briefly hold its weight, then
    // counter-swing and settle. Sample the source clock without accumulating.
    const float Times[] = {0.f, .23f, .37f, .72f, 1.f};
    const float Values[] = {0.f, 1.f, .82f, -.24f, 0.f};
    float Wave = 0.f;
    for (int32 I = 1; I < UE_ARRAY_COUNT(Times); ++I)
        if (Age <= Times[I])
        {
            Wave = FMath::Lerp(Values[I - 1], Values[I], FMath::SmoothStep(Times[I - 1], Times[I], Age));
            break;
        }
    Pose.Angles += Angles * Wave;
    Pose.Position += Position * Wave;
}

void Reload(float Time, float End, TConstArrayView<float> Contacts,
    bool bEmpty, bool bDrum, bool bAsh12, FPose& Follow, FPose& Impacts)
{
    if (Contacts.Num() < (bEmpty ? (bAsh12 ? 5 : 4) : 3)) return;
    // These are the same source seconds that trigger mechanical audio. The
    // caller has already applied the drum's nonlinear source-time mapping.
    const float Out = Contacts[0], Insert = Contacts[1], Seat = Contacts[2];
    const float Lift = bDrum ? .7f : 1.f;
    if (bAsh12)
    {
        // Reference: the receiver rolls independently of the background.
        // Keep reload roll at zero; show weight through pitch and short travel.
        // These source values still pass through the project's shared gains.
        if (bEmpty)
        {
            const float Pull = Contacts[3], Release = Contacts[4];
            const FKey Keys[] = {
                {0.f, {}, {}},
                {Out - .12f, {.25f, .05f, 0.f}, {-.10f, 0.f, -.10f}},
                {Out + .08f, {-.20f, -.12f, 0.f}, {.10f, -.12f, -.20f}},
                {Out + .38f, {}, {}},
                {Insert - .16f, {.14f, .08f, 0.f}, {-.08f, .05f, -.08f}},
                {Insert + .05f, {-.18f, .04f, 0.f}, {-.10f, .05f, .10f}},
                {Seat + .15f, {.60f, .10f, 0.f}, {-.12f, 0.f, .10f}},
                // The reference raises the view as the right hand reaches
                // over the receiver, then settles after letting go of the handle.
                {Pull - .06f, {1.90f, .20f, 0.f}, {-.24f, -.10f, .12f}},
                {Release, {2.10f, .12f, 0.f}, {-.30f, -.08f, .15f}},
                {Release + .18f, {.45f, -.08f, 0.f}, {.05f, .02f, -.05f}},
                {FMath::Min(Release + .44f, End - .02f), {}, {}},
                {End, {}, {}}
            };
            Follow = Curve(Keys, Time);
            Impact(Impacts, Time, Pull, Release - Pull,
                {.35f, -.06f, 0.f}, {-.18f, .02f, .04f});
            Impact(Impacts, Time, Release, FMath::Min(.34f, End - Release),
                {-1.25f, .14f, 0.f}, {.25f, .03f, -.16f});
        }
        else
        {
            // Same magazine beats, then a direct return without the charge lift.
            const FKey Keys[] = {
                {0.f, {}, {}},
                {Out - .12f, {.25f, .05f, 0.f}, {-.10f, 0.f, -.10f}},
                {Out + .08f, {-.20f, -.12f, 0.f}, {.10f, -.12f, -.20f}},
                {Out + .38f, {}, {}},
                {Insert - .16f, {.14f, .08f, 0.f}, {-.08f, .05f, -.08f}},
                {Insert + .05f, {-.18f, .04f, 0.f}, {-.10f, .05f, .10f}},
                {Seat + .08f, {.20f, -.06f, 0.f}, {-.10f, 0.f, .08f}},
                {FMath::Min(Seat + .35f, End - .02f), {}, {}},
                {End, {}, {}}
            };
            Follow = Curve(Keys, Time);
        }
        // Let each contact recover before the next. The magazine retrieval
        // interval is quiet; seating and bolt release have separate rebounds.
        Impact(Impacts, Time, Out, .34f, {-.55f, .12f, 0.f}, {.12f, -.10f, -.10f});
        Impact(Impacts, Time, Insert, .20f, {-.35f, -.08f, 0.f}, {-.10f, .04f, .16f});
        Impact(Impacts, Time, Seat, FMath::Min(.32f, End - Seat), {1.10f, .06f, 0.f}, {-.24f, 0.f, .20f});
        return;
    }
    if (bEmpty)
    {
        const float Bolt = Contacts[3];
        const FKey Keys[] = {
            {0.f, {}, {}},
            {Out - .12f, {-.45f, -.20f, -.75f}, {-.18f, -.10f, -.12f}},
            {Out + .14f, {-.90f, .55f, 2.60f * Lift}, {.30f, -.45f, -.28f}},
            {Out + .40f, {-.32f, .30f, .85f}, {-.12f, -.20f, -.14f}},
            {Insert - .10f, {-.65f, -.20f, -.70f}, {-.22f, .12f, -.24f}},
            {Insert + .07f, {-.28f, .18f, .85f}, {-.30f, .14f, .18f}},
            {Seat + .12f, {.70f, .12f, -.65f}, {-.38f, 0.f, .32f}},
            {Bolt - .24f, {.85f, -.40f, -1.10f}, {-.40f, .16f, .22f}},
            {Bolt + .12f, {-.85f, .30f, .90f}, {.14f, -.12f, -.20f}},
            {FMath::Min(Bolt + .34f, End - .02f), {-.16f, .06f, .20f}, {}},
            {End, {}, {}}
        };
        Follow = Curve(Keys, Time);
        Impact(Impacts, Time, Bolt, FMath::Min(.48f, End - Bolt), {-2.30f, .40f, 1.40f}, {-.70f, .10f, -.30f});
    }
    else
    {
        const FKey Keys[] = {
            {0.f, {}, {}},
            {Out - .12f, {-.45f, -.20f, -.75f}, {-.18f, -.10f, -.12f}},
            {Out + .14f, {-.90f, .55f, 2.60f * Lift}, {.30f, -.45f, -.28f}},
            {Out + .40f, {-.32f, .30f, .85f}, {-.12f, -.20f, -.14f}},
            {Insert - .10f, {-.65f, -.20f, -.70f}, {-.22f, .12f, -.24f}},
            {Insert + .07f, {-.28f, .18f, .85f}, {-.30f, .14f, .18f}},
            {Seat + .12f, {.70f, .12f, -.65f}, {-.38f, 0.f, .32f}},
            {Seat + .36f, {-.14f, .04f, .14f}, {}},
            {End, {}, {}}
        };
        Follow = Curve(Keys, Time);
    }
    Impact(Impacts, Time, Out, bDrum ? .65f : .55f,
        {-1.f, .55f, bDrum ? 2.20f : 2.80f}, {.30f, -.45f, -.25f});
    Impact(Impacts, Time, Insert, .36f, {-.70f, -.24f, -1.f}, {-.35f, .14f, .50f});
    Impact(Impacts, Time, Seat, FMath::Min(.48f, End - Seat),
        {bDrum ? 2.40f : 2.f, .15f, -1.25f}, {-.65f, 0.f, .55f});
}

void ReloadPKM(float Time, float End, TConstArrayView<float> Contacts,
    bool bEmpty, FPose& Follow, FPose& Impacts, bool bChargeTail = true)
{
    // The 201 cloth box shares this belt-box profile without a charging tail:
    // {open, [belt lift,] box out, box insert, belt seat, cover close}.
    if (Contacts.Num() < (bEmpty ? (bChargeTail ? 9 : 5) : 6)) return;
    // PKM's audio queue omits the old-belt lift when empty. Consume its source
    // seconds directly so Reload16's cut and gameplay reload speed stay shared.
    const int32 BoxIndex = bEmpty ? 1 : 2;
    const float Open = Contacts[0], Out = Contacts[BoxIndex];
    const float Insert = Contacts[BoxIndex + 1], BeltSeat = Contacts[BoxIndex + 2];
    const float Close = Contacts[BoxIndex + 3];
    // Reuse M4's actual normal-reload follow and impulses at full strength:
    // magazine out -> box out, insert -> box insert, seat -> cover latch.
    // Empty PKM adds its own two-contact charge below, not M4's bolt slap.
    const float M4Contacts[] = {Out, Insert, Close};
    Reload(Time, End, MakeArrayView(M4Contacts), false, false, false, Follow, Impacts);
    Impact(Impacts, Time, Open, .34f, {.55f, -.12f, 0.f}, {-.12f, -.10f, .10f});
    if (!bEmpty)
        Impact(Impacts, Time, Contacts[1], .26f, {.35f, -.08f, 0.f}, {0.f, -.10f, .08f});
    Impact(Impacts, Time, BeltSeat, .20f, {-.35f, .08f, 0.f}, {.10f, .04f, -.16f});
    if (bEmpty && bChargeTail)
    {
        const float Pull = Contacts[5], Rear = Contacts[6];
        const float Push = Contacts[7], Front = Contacts[8];
        const FKey ChargeKeys[] = {
            {0.f, {}, {}},
            {Pull - .20f, {}, {}},
            {Pull, {.35f, .04f, 0.f}, {-.05f, -.02f, .03f}},
            {Rear, {2.10f, .12f, 0.f}, {-.30f, -.08f, .15f}},
            {Push, {2.10f, .12f, 0.f}, {-.30f, -.08f, .15f}},
            {Front, {-.75f, -.08f, 0.f}, {.16f, .03f, -.08f}},
            {Front + .18f, {.15f, .02f, 0.f}, {-.03f, 0.f, .02f}},
            {FMath::Min(Front + .44f, End - .02f), {}, {}},
            {End, {}, {}}
        };
        const FPose Charge = Curve(ChargeKeys, Time);
        Follow.Angles += Charge.Angles;
        Follow.Position += Charge.Position;
        // Keep the ASH-12-sized feedback, but follow Charge34's two deliberate
        // directions: rear stop, held push forward, then the front-stop click.
        Impact(Impacts, Time, Rear, Push - Rear,
            {.35f, -.06f, 0.f}, {-.18f, .02f, .04f});
        Impact(Impacts, Time, Front, FMath::Min(.34f, End - Front),
            {-1.25f, .14f, 0.f}, {.25f, .03f, -.16f});
    }
}

void EquipRSH12ForegripDraw(float Time, float End, FPose& Follow, FPose& Impacts)
{
    // Non-linear COD-style low-ready draw for foregrip-equipped RSh-12 (0.6667 s source clock).
    // Note: UWeaponActionCameraComponent::Apply scales equip Follow/Impacts by Strength*FollowScale (~5.6x),
    // so source keys are authored in pre-gain units to deliver ~1.1-1.5 deg crisp tactile punch!
    const float Scale = End > 0.01f ? (End / (120.f / 180.f)) : 1.f;
    const float Catch = 0.215f * Scale;
    const FKey Keys[] = {
        {0.f, {}, {}},
        {0.065f * Scale, {.06f, -.03f, -.09f}, {-.03f, -.02f, -.03f}},
        {0.165f * Scale, {.16f, -.06f, -.14f}, {-.07f, -.02f, .05f}},
        {Catch, {-.18f, .09f, .22f}, {.06f, .04f, -.07f}},
        {0.345f * Scale, {-.09f, .04f, .07f}, {.03f, .01f, -.03f}},
        {0.490f * Scale, {.03f, -.01f, -.03f}, {0.f, 0.f, .01f}},
        {0.600f * Scale, {}, {}},
        {End, {}, {}}
    };
    Follow = Curve(Keys, Time);
    // Crisp 13.5 Hz damped mechanical catch shiver locked to foregrip palm impact at t = 0.215 s.
    const float Dt = Time - Catch;
    if (Dt > 0.f && Dt < 0.26f)
    {
        const float Rise = FMath::SmoothStep(0.f, 0.010f, Dt);
        const float Taper = 1.f - FMath::SmoothStep(0.17f, 0.26f, Dt);
        const float Wave = Rise * Taper * FMath::Exp(-21.f * Dt) * FMath::Sin(2.f * PI * 13.5f * Dt);
        Follow.Angles.X += -0.075f * Wave;
        Follow.Angles.Z += 0.105f * Wave;
        Follow.Position.Z += -0.018f * Wave;
    }
    Impact(Impacts, Time, Catch, FMath::Min(0.20f * Scale, FMath::Max(0.01f, End - Catch)),
        {-.09f, .045f, .11f}, {.04f, .02f, -.04f});
}

void EquipPKM(float Time, float End, FPose& Follow, FPose& Impacts)
{
    // EquipCharge31: open left hand catches at .39 s; the .90 s clip lowers
    // into support at .64 s and settles by .86 s. These are soft support-hand
    // contacts, not bolt releases. Keep the source beats, with a quiet head
    // follow instead of the old M4 charge impulses (also used by M249).
    const float ClockScale = End / .90f;
    const FKey Keys[] = {
        {0.f, {}, {}},
        {.16f * ClockScale, {-.07f, -.03f, -.10f}, {-.03f, 0.f, -.025f}},
        {.30f * ClockScale, {.13f, -.055f, -.16f}, {-.08f, .015f, .035f}},
        {.39f * ClockScale, {.22f, -.07f, -.20f}, {-.12f, .02f, .055f}},
        {.64f * ClockScale, {-.12f, .04f, .10f}, {.02f, -.015f, -.025f}},
        {.77f * ClockScale, {-.035f, .008f, .025f}, {}},
        {.86f * ClockScale, {}, {}},
        {End, {}, {}}
    };
    Follow = Curve(Keys, Time);
    Impact(Impacts, Time, .39f * ClockScale, .22f * ClockScale,
        {.10f, -.025f, -.07f}, {-.055f, 0.f, .018f});
    Impact(Impacts, Time, .64f * ClockScale, .26f * ClockScale,
        {-.15f, .025f, .08f}, {.045f, 0.f, -.04f});
}

void ReloadRSH12(float Time, float End, TConstArrayView<float> Contacts,
    bool bEmpty, FPose& Follow, FPose& Impacts)
{
    if (Contacts.Num() < 3) return;
    const float Open = Contacts[0], Eject = Contacts[1], Close = Contacts[2];
    // COD-style revolver reload camera weight & anticipation (shared by DW715 & RSh-12):
    // open wind-up/counter-roll, palm-eject downward shock brace, and close wrist-flick slam settle.
    TArray<FKey, TInlineAllocator<14>> Keys;
    Keys.Add({0.f, {}, {}});
    Keys.Add({FMath::Max(0.02f, Open - .14f), {-.14f, -.08f, -.22f}, {-.03f, .03f, .02f}});
    Keys.Add({Open - .025f, {.28f, .16f, .52f}, {-.06f, -.08f, .06f}});
    Keys.Add({Open + .08f, {-.12f, -.06f, -.16f}, {.03f, .03f, -.04f}});
    Keys.Add({Open + .26f, {}, {}});
    if (bEmpty && Eject > Open + .28f && Eject < Close - .24f)
    {
        Keys.Add({Eject - .12f, {.22f, -.04f, -.10f}, {-.03f, .02f, .05f}});
        Keys.Add({Eject + .02f, {-.72f, .10f, .36f}, {.08f, -.05f, -.18f}});
        Keys.Add({Eject + .16f, {.16f, -.03f, -.08f}, {-.02f, .01f, .04f}});
        Keys.Add({FMath::Min(Close - .20f, Eject + .34f), {}, {}});
    }
    if (Close - .14f > Keys.Last().Time + .02f)
    {
        Keys.Add({Close - .14f, {.18f, .10f, .32f}, {-.04f, -.05f, .04f}});
        Keys.Add({Close + .02f, {-.64f, -.24f, -.78f}, {.10f, .09f, -.14f}});
        Keys.Add({FMath::Min(End - .04f, Close + .16f), {.14f, .06f, .18f}, {-.02f, -.02f, .03f}});
    }
    Keys.Add({End, {}, {}});
    Follow = CurveView(Keys, Time);
    Impact(Impacts, Time, Open - .02f, .24f,
        {-.24f, .14f, .36f}, {.06f, -.09f, -.06f});
    if (bEmpty)
        Impact(Impacts, Time, Eject, .22f,
            {-.34f, -.06f, .18f}, {-.06f, .04f, -.10f});
    Impact(Impacts, Time, Close, FMath::Min(.26f, End - Close),
        {.32f, -.14f, -.42f}, {-.06f, .07f, .08f});
}

void ReloadRevolverSpeedCOD(float Time, float End, TConstArrayView<float> Contacts, FPose& Follow, FPose& Impacts)
{
    if (Contacts.Num() < 5) return;
    const float Open = Contacts[0], Eject = Contacts[1], Seat = Contacts[2], CloseBegin = Contacts[3], CloseLock = Contacts[4];
    // Approved V5 COD speedloader + explosive down-right whip close 1P camera tug (shared by DW715 & RSh-12).
    // Keys are direct degrees (Pitch/Yaw/Roll) and cm (Fwd/Right/Up), softly saturated by BoundReload.
    const FKey Keys[] = {
        {0.f, {}, {}},
        {FMath::Max(0.05f, Open - .12f), {-.35f, -.25f, -.60f}, {-.08f, -.10f, .08f}},
        {Open + .04f, {.95f, -.75f, -1.45f}, {-.15f, -.24f, .22f}},
        {Open + .22f, {.15f, -.15f, -.25f}, {0.f, -.05f, .04f}},
        {Eject - .14f, {1.35f, .25f, .45f}, {-.22f, .08f, .28f}},
        {Eject + .04f, {-1.35f, -.35f, -.95f}, {.24f, -.18f, -.42f}},
        {Eject + .24f, {.10f, 0.f, 0.f}, {}},
        {Seat - .34f, {-.45f, -.30f, -.45f}, {.25f, -.12f, -.12f}},
        {Seat - .06f, {-.25f, -.15f, -.25f}, {.18f, -.08f, -.08f}},
        {Seat + .04f, {-1.45f, .45f, .95f}, {.42f, .18f, -.36f}},
        {Seat + .20f, {.20f, -.10f, -.15f}, {-.04f, -.04f, .06f}},
        {CloseBegin + .01f, {.10f, -.10f, -.20f}, {0.f, -.04f, .04f}},
        {CloseBegin + .09f, {1.15f, -.95f, -1.65f}, {-.20f, -.30f, .34f}},
        {CloseBegin + .20f, {-2.65f, 1.85f, 3.60f}, {.48f, .62f, -.68f}},
        {CloseBegin + .31f, {.72f, -.42f, -.95f}, {-.10f, -.14f, .18f}},
        {CloseBegin + .45f, {-.18f, .10f, .22f}, {.03f, .04f, -.05f}},
        {FMath::Min(End - .06f, CloseBegin + .62f), {}, {}},
        {End, {}, {}}
    };
    Follow = Curve(Keys, Time);
    // Crisp high-frequency metallic click & lock-stop rebound layered right into Follow so StandardReload carries it cleanly.
    const auto DampedRing = [](float Dt, float Amp, float FreqHz, float Damp) -> float
    {
        if (Dt <= 0.f || Dt > 0.30f) return 0.f;
        const float Rise = FMath::SmoothStep(0.f, .012f, Dt);
        return Amp * Rise * FMath::Exp(-Damp * Dt) * FMath::Sin(2.f * PI * FreqHz * Dt);
    };
    Follow.Angles.X += DampedRing(Time - Seat, -.55f, 11.f, 22.f) + DampedRing(Time - CloseLock, .85f, 12.5f, 21.f);
    Follow.Angles.Z += DampedRing(Time - CloseLock, -1.10f, 12.f, 20.f);
    Follow.Position.Z += DampedRing(Time - CloseLock, -.16f, 12.f, 22.f);
    Impact(Impacts, Time, CloseLock, FMath::Min(.24f, End - CloseLock),
        {.60f, -.35f, -.80f}, {-.08f, .10f, .12f});
}

void ReloadRevolverSingleCOD(float Time, float End, TConstArrayView<float> Contacts, FPose& Follow, FPose& Impacts)
{
    // Contacts layout: [0]=Open, [1]=Eject, [2]=CloseBegin, [3]=CloseLock, [4]=bEmpty(0/1), [5..]=SeatTimes[0..Count-1]
    if (Contacts.Num() < 6) return;
    const float Open = Contacts[0], Eject = Contacts[1], CloseBegin = Contacts[2], CloseLock = Contacts[3];
    const bool bEmpty = Contacts[4] > 0.5f;
    const int32 SeatCount = Contacts.Num() - 5;

    TArray<FKey, TInlineAllocator<48>> Keys;
    auto PushKey = [&Keys, End](float T, FVector Ang, FVector Pos)
    {
        const float Clamped = FMath::Clamp(T, 0.f, End);
        if (Keys.Num() > 0 && Clamped <= Keys.Last().Time + 0.015f)
        {
            if (Clamped >= End - 1e-4f) Keys.Last() = {End, Ang, Pos};
            return;
        }
        Keys.Add({Clamped, Ang, Pos});
    };

    PushKey(0.f, {}, {});
    PushKey(FMath::Max(0.05f, Open - .10f), {-.30f, -.20f, -.55f}, {-.06f, -.08f, .06f});
    PushKey(Open + .04f, {.85f, -.65f, -1.30f}, {-.14f, -.22f, .20f});
    PushKey(Open + .20f, {.12f, -.12f, -.20f}, {0.f, -.04f, .04f});
    if (bEmpty)
    {
        PushKey(Eject - .14f, {1.25f, .22f, .42f}, {-.20f, .08f, .26f});
        PushKey(Eject + .04f, {-1.25f, -.32f, -.88f}, {.22f, -.16f, -.38f});
        PushKey(Eject + .22f, {.08f, 0.f, 0.f}, {});
    }
    else
    {
        PushKey(Eject - .10f, {.85f, .16f, .32f}, {-.14f, .06f, .18f});
        PushKey(Eject + .06f, {-.76f, -.20f, -.56f}, {.14f, -.11f, -.22f});
        PushKey(Eject + .18f, {.05f, 0.f, 0.f}, {});
    }
    for (int32 I = 0; I < SeatCount; ++I)
    {
        const float TS = Contacts[5 + I];
        const float V = (I == SeatCount - 1 ? 1.16f : 1.0f) * (1.0f + 0.08f * FMath::Sin(I * 1.9f));
        PushKey(TS - .22f, {.28f * V, -.18f * V, -.34f * V}, {-.05f, -.06f, .06f});
        PushKey(TS - .05f, {-.12f * V, -.06f * V, -.14f * V}, {.07f, -.03f, -.03f});
        PushKey(TS + .035f, {-1.05f * V, .32f * V, .70f * V}, {.24f, .12f, -.22f});
        PushKey(TS + .14f, {.12f * V, -.05f * V, -.10f * V}, {-.02f, -.02f, .03f});
    }
    // Approved V5 explosive down-right whip close 1P camera tug!
    PushKey(CloseBegin + .01f, {.10f, -.10f, -.20f}, {0.f, -.04f, .04f});
    PushKey(CloseBegin + .09f, {1.15f, -.95f, -1.65f}, {-.20f, -.30f, .34f});
    PushKey(CloseBegin + .20f, {-2.65f, 1.85f, 3.60f}, {.48f, .62f, -.68f});
    PushKey(CloseBegin + .31f, {.72f, -.42f, -.95f}, {-.10f, -.14f, .18f});
    PushKey(CloseBegin + .45f, {-.18f, .10f, .22f}, {.03f, .04f, -.05f});
    PushKey(FMath::Min(End - .05f, CloseBegin + .62f), {}, {});
    PushKey(End, {}, {});

    // Evaluate piecewise smooth Hermite over Keys (matches Curve() cleanly)
    Follow = {};
    if (Keys.Num() >= 2)
    {
        const float ClampedT = FMath::Clamp(Time, Keys[0].Time, Keys.Last().Time);
        for (int32 K = 0; K + 1 < Keys.Num(); ++K)
        {
            if (ClampedT <= Keys[K + 1].Time || K + 2 == Keys.Num())
            {
                const float Alpha = FMath::SmoothStep(Keys[K].Time, Keys[K + 1].Time, ClampedT);
                Follow.Angles = FMath::Lerp(Keys[K].Angles, Keys[K + 1].Angles, Alpha);
                Follow.Position = FMath::Lerp(Keys[K].Position, Keys[K + 1].Position, Alpha);
                break;
            }
        }
    }

    const auto DampedRing = [](float Dt, float Amp, float FreqHz, float Damp) -> float
    {
        if (Dt <= 0.f || Dt > 0.30f) return 0.f;
        const float Rise = FMath::SmoothStep(0.f, .012f, Dt);
        return Amp * Rise * FMath::Exp(-Damp * Dt) * FMath::Sin(2.f * PI * FreqHz * Dt);
    };
    for (int32 I = 0; I < SeatCount; ++I)
    {
        const float V = (I == SeatCount - 1 ? 1.18f : 1.0f);
        Follow.Angles.X += DampedRing(Time - Contacts[5 + I], -.38f * V, 12.5f, 23.f);
    }
    Follow.Angles.X += DampedRing(Time - CloseLock, .85f, 12.5f, 21.f);
    Follow.Angles.Z += DampedRing(Time - CloseLock, -1.10f, 12.f, 20.f);
    Follow.Position.Z += DampedRing(Time - CloseLock, -.16f, 12.f, 22.f);
    Impact(Impacts, Time, CloseLock, FMath::Min(.24f, End - CloseLock),
        {.60f, -.35f, -.80f}, {-.08f, .10f, .12f});
}

void Equip(float Time, float End, FPose& Follow, FPose& Impacts)
{
    // Current M4WrapGrip source: handle begins moving at frame 15, reaches its
    // rear stop at 18 and returns closed at 22 (60 fps, 38-frame source clip).
    const FKey Keys[] = {
        {0.f, {}, {}},
        {9.f / 60.f, {-.32f, -.18f, -.55f}, {-.12f, 0.f, -.10f}},
        {15.f / 60.f, {.65f, -.32f, -.90f}, {-.35f, .08f, .18f}},
        {18.f / 60.f, {1.25f, -.40f, -1.10f}, {-.65f, .12f, .28f}},
        {22.f / 60.f, {-.75f, .24f, .65f}, {.10f, -.08f, -.12f}},
        {31.f / 60.f, {-.14f, .04f, .14f}, {}},
        {End, {}, {}}
    };
    Follow = Curve(Keys, Time);
    Impact(Impacts, Time, 18.f / 60.f, .22f, {1.20f, -.30f, -.85f}, {-.48f, 0.f, .12f});
    Impact(Impacts, Time, 22.f / 60.f, .26f, {-2.25f, .32f, 1.20f}, {.38f, 0.f, -.38f});
}

template <SIZE_T N>
FVector Super90Reference(const FVector3f (&Keys)[N], float Time)
{
    const float Frame = FMath::Clamp(Time * 60.f, 0.f, static_cast<float>(N - 1));
    const int32 A = FMath::FloorToInt(Frame), B = FMath::Min(A + 1, static_cast<int32>(N - 1));
    return FVector(FMath::Lerp(Keys[A], Keys[B], Frame - A));
}

void Super90Loader(float Time, float End, bool bEmpty, bool bCycle, float HorizontalFOV,
    TConstArrayView<float> Contacts, FPose& Follow, FPose& Impacts)
{
    // Keep the measured background framing at its recorded amplitude. Contact
    // feedback below uses the same strength path as the other long guns.
    using namespace Super90LoaderCameraReference;
    FVector Screen = FVector::ZeroVector;
    if (!bCycle)
    {
        Screen = bEmpty ? Super90Reference(Empty, Time) : Super90Reference(Normal, Time);
        if (bEmpty && Time > Super90ReleaseTiming::Withdrawal)
        {
            // The authored button press replaces the old overhand camera sweep.
            const float T = FMath::Clamp((Time - Super90ReleaseTiming::Withdrawal)
                / (Super90ReleaseTiming::Press - Super90ReleaseTiming::Withdrawal), 0.f, 1.f);
            Screen = Super90Reference(Empty, Super90ReleaseTiming::Withdrawal) * (1.f - T*T*(3.f-2.f*T));
        }
    }
    const float TanHalfFOV = FMath::Tan(FMath::DegreesToRadians(HorizontalFOV * .5f));
    Follow.Angles = FVector(
        FMath::RadiansToDegrees(FMath::Atan(2.f * Screen.Y * TanHalfFOV)),
        -FMath::RadiansToDegrees(FMath::Atan(2.f * Screen.X * TanHalfFOV)), -Screen.Z);
    // A monocular background track does not identify world-space travel.
    Follow.Position = FVector::ZeroVector;

    // R22 replaces R21's tiny baked contact overlay with ASH-12 / PKM-sized
    // impulses. Reuse their push/hold/counter-swing envelope and shared gain;
    // do not amplify the broad reference track or change the animation clock.
    using namespace Super90LoaderAudioReference;
    const float ResponseTime = Time - 1.4f / 60.f;
    const float ResponseEnd = End - 1.4f / 60.f;
    if (!bCycle)
    {
        const float Dock = Cues[1].Frame / 60.f;
        const float Drive = Cues[2].Frame / 60.f;
        const float Seat = Cues[3].Frame / 60.f;
        // ASH-12 magazine contact, a half-strength push resistance beat, then
        // its full seating response (1.10 degrees before the shared gain).
        Impact(Impacts, ResponseTime, Dock, .20f,
            {-.35f, -.08f, 0.f}, {-.10f, .04f, .16f});
        Impact(Impacts, ResponseTime, Drive, .16f,
            {-.175f, -.04f, 0.f}, {-.05f, .02f, .08f});
        Impact(Impacts, ResponseTime, Seat, FMath::Min(.32f, ResponseEnd - Seat),
            {1.10f, .06f, 0.f}, {-.24f, 0.f, .20f});
    }
    if (bEmpty)
    {
        // The caller's closure contact is authoritative (M870 closes its pump
        // later than the SUPER90 button press); fall back to the SUPER90 frames.
        const float Release = Contacts.Num() > 2 ? Contacts[2]
            : bCycle ? Super90ReleaseTiming::CycleClosed : Super90ReleaseTiming::Closed;
        // A short closure beat accompanies the press, with no preceding pull.
        Impact(Impacts, ResponseTime, Release, FMath::Min(.22f, ResponseEnd - Release),
            {-.45f, .05f, 0.f}, {.10f, .01f, -.06f});
    }
}

void ReloadM249Side(float Time,float End,TConstArrayView<float> Contacts,bool Empty,FPose& Follow,FPose& Impacts)
{
    // Side magazines have three feed contacts followed by four independent
    // charging-handle contacts. Keep RC1 as the sole contact impulse owner.
    Reload(Time,End,Contacts,false,false,false,Follow,Impacts);
    if(!Empty || Contacts.Num()<7)return;
    const float Pull=Contacts[3],Rear=Contacts[4],Push=Contacts[5],Closed=Contacts[6];
    const FKey Keys[] = {
        {0.f,{},{}},
        {Pull-.18f,{},{}},
        {Pull,{.35f,-.08f,-.12f},{-.08f,.02f,.04f}},
        {Rear,{1.65f,-.16f,-.30f},{-.28f,.06f,.12f}},
        {Push,{1.45f,-.12f,-.22f},{-.24f,.04f,.10f}},
        {Closed,{-.60f,.10f,.16f},{.15f,-.02f,-.07f}},
        {Closed+.16f,{.12f,-.02f,-.03f},{-.03f,0.f,.015f}},
        {FMath::Min(Closed+.40f,End-.02f),{},{}},
        {End,{},{}}
    };
    const FPose Charge=Curve(Keys,Time);
    Follow.Angles+=Charge.Angles;Follow.Position+=Charge.Position;
}

void Authored(EM4CameraAction Action,float Time,float End,TConstArrayView<float> Contacts,float FOV,FPose& Follow,FPose& Impacts)
{
    if(Action==EM4CameraAction::None)return;
    if(Action==EM4CameraAction::Super90Loader||Action==EM4CameraAction::Super90LoaderEmpty||Action==EM4CameraAction::Super90LoaderCycle)
        Super90Loader(Time,End,Action!=EM4CameraAction::Super90Loader,Action==EM4CameraAction::Super90LoaderCycle,FOV,Contacts,Follow,Impacts);
    else if(Action==EM4CameraAction::RSH12SpeedCOD)
        ReloadRevolverSpeedCOD(Time,End,Contacts,Follow,Impacts);
    else if(Action==EM4CameraAction::RSH12SingleCOD)
        ReloadRevolverSingleCOD(Time,End,Contacts,Follow,Impacts);
    else if(Action==EM4CameraAction::RSH12ForegripDraw)
        EquipRSH12ForegripDraw(Time,End,Follow,Impacts);
    else if(Action==EM4CameraAction::RSH12Reload||Action==EM4CameraAction::RSH12ReloadEmpty)
        ReloadRSH12(Time,End,Contacts,Action==EM4CameraAction::RSH12ReloadEmpty,Follow,Impacts);
    else if(Action==EM4CameraAction::M249SideReload||Action==EM4CameraAction::M249SideReloadEmpty)
        ReloadM249Side(Time,End,Contacts,Action==EM4CameraAction::M249SideReloadEmpty,Follow,Impacts);
    else if(Action==EM4CameraAction::PKMEquip)EquipPKM(Time,End,Follow,Impacts);
    else if(Action==EM4CameraAction::PKMReload||Action==EM4CameraAction::PKMReloadEmpty)
        ReloadPKM(Time,End,Contacts,Action==EM4CameraAction::PKMReloadEmpty,Follow,Impacts);
    else if(Action==EM4CameraAction::LMG201ClothReload||Action==EM4CameraAction::LMG201ClothReloadEmpty)
        ReloadPKM(Time,End,Contacts,Action==EM4CameraAction::LMG201ClothReloadEmpty,Follow,Impacts,false);
    else if(Action==EM4CameraAction::EquipCharge)Equip(Time,End,Follow,Impacts);
    else Reload(Time,End,Contacts,
        Action==EM4CameraAction::ReloadEmpty||Action==EM4CameraAction::DrumReloadEmpty||Action==EM4CameraAction::Ash12ReloadEmpty,
        Action==EM4CameraAction::DrumReload||Action==EM4CameraAction::DrumReloadEmpty,
        Action==EM4CameraAction::Ash12Reload||Action==EM4CameraAction::Ash12ReloadEmpty,Follow,Impacts);
}

FPose StandardReload(const FWeaponReloadCameraTrack& Track,float FOV)
{
    FPose Follow,IgnoredImpacts,Contacts;
    Authored(Track.FollowAction,Track.Time,Track.End,Track.FollowContacts,FOV,Follow,IgnoredImpacts);
    const bool Reference=Track.FollowAction==EM4CameraAction::Super90Loader||Track.FollowAction==EM4CameraAction::Super90LoaderEmpty;
    const bool DirectSpeedCOD=Track.FollowAction==EM4CameraAction::RSH12SpeedCOD
        || Track.FollowAction==EM4CameraAction::RSH12SingleCOD;
    const float FollowGain=Reference?1.f/.45f:(DirectSpeedCOD?1.f:WeaponReloadCamera::FollowScale);
    Follow.Angles*=FollowGain*Track.FollowScale;Follow.Position*=FollowGain*Track.FollowScale;
    for(const auto& Contact:Track.Contacts)
    {
        // M4A1/HK416 BoltSlap is driven directly on FirstPersonCamera + AKMViewmodel by
        // M4HK416BoltSlapPresentation so the viewmodel rides the camera frame with zero
        // AdditiveOffset axis cancellation; skip the competing AdditiveOffset pulse here.
        if(Contact.Kind==EReloadCameraContact::BoltSlap)
            continue;
        const auto Beat=WeaponReloadCamera::Beat(Contact.Kind);
        Impact(Contacts,Track.Time,Contact.Time,FMath::Min(Beat.Seconds,Track.End-Contact.Time),
            Beat.Angles*Track.ContactScale,Beat.Position*Track.ContactScale);
        if(Track.FollowAction==EM4CameraAction::None)
        {
            // Gentle preparation/settling around real contact, quiet while retrieving.
            const float FollowWeight=FMath::SmoothStep(Contact.Time-.12f,Contact.Time,Track.Time)
                *(1.f-FMath::SmoothStep(Contact.Time,Contact.Time+.16f,Track.Time));
            Follow.Angles-=Beat.Angles*(.16f*FollowWeight);
            Follow.Position-=Beat.Position*(.16f*FollowWeight);
        }
    }
    const float Envelope=FMath::SmoothStep(Track.Begin,Track.Begin+.06f,Track.Time)
        *(1.f-FMath::SmoothStep(FMath::Max(Track.Begin,Track.End-.08f),Track.End,Track.Time));
    FPose Result{(Follow.Angles+Contacts.Angles)*Track.FamilyScale*Envelope,
        (Follow.Position+Contacts.Position)*Track.FamilyScale*Envelope};
    // A mirrored left hand uses the same contact strength and timing.
    if(Track.Hand==1){Result.Angles.Y*=-1.f;Result.Angles.Z*=-1.f;Result.Position.Y*=-1.f;}
    return Result;
}

void BoundReload(FVector& Angles,FVector& Position)
{
    // Smooth saturation preserves small pulses and avoids sharp clipped corners.
    for(int32 I=0;I<3;++I)
    {
        const double Limit=WeaponReloadCamera::AngleLimit[I];
        Angles[I]=Angles[I]/FMath::Sqrt(1.+FMath::Square(Angles[I]/Limit));
    }
    Position/=FMath::Sqrt(1.+Position.SizeSquared()/FMath::Square(WeaponReloadCamera::TravelLimit));
}
}
UWeaponActionCameraComponent::UWeaponActionCameraComponent()
{
    PrimaryComponentTick.bCanEverTick = false;
}

void UWeaponActionCameraComponent::ResetSprint()
{
    SprintBlend = SprintPhase = 0.f;
}

void UWeaponActionCameraComponent::UpdateSprint(float DeltaSeconds, bool bEnabled,
    bool bRequested, float StridePhase, float MovementWeight)
{
    if (!bEnabled)
    {
        // Switching retires the sprint pose immediately, but dropping its eye
        // offset in one frame makes the next weapon (including 201) lurch.
        // Hold the outgoing phase and release only the rendered amplitude.
        SprintBlend *= FMath::Exp(-18.f * FMath::Max(DeltaSeconds, 0.f));
        if (SprintBlend < .0001f) ResetSprint();
        return;
    }
    const float Target = bRequested ? FMath::Clamp(MovementWeight, 0.f, 1.f) : 0.f;
    const float Rate = Target > SprintBlend ? 9.f : 6.f;
    SprintBlend = FMath::Lerp(SprintBlend, Target,
        1.f - FMath::Exp(-Rate * FMath::Max(DeltaSeconds, 0.f)));
    // The footstep clock continues through walk/run reversals. Fade amplitude
    // without restarting the wave when sprint is pressed or released.
    SprintPhase = StridePhase;
}

float UWeaponActionCameraComponent::EquipFieldOfView(float CurrentFOV, float TargetFOV, float DeltaSeconds)
{
    if (bEquipTransitionPending)
    {
        // ADS belongs to the outgoing weapon; its pose can retire immediately,
        // but the rendered FOV must leave the actual last view continuously.
        // A second switch captures the in-flight FOV instead of the old target.
        EquipFOVStart = CurrentFOV;
        EquipFOVAge = 0.f;
    }
    else EquipFOVAge = FMath::Min(EquipFOVSeconds, EquipFOVAge + FMath::Max(0.f, DeltaSeconds));
    const float Result = FMath::Lerp(EquipFOVStart, TargetFOV, FMath::SmoothStep(0.f, EquipFOVSeconds, EquipFOVAge));
    return Result;
}

void UWeaponActionCameraComponent::Apply(UCameraComponent& Camera, EM4CameraAction Action,
    float SourceSeconds, float SourceDuration, TConstArrayView<float> ContactSeconds,
    float CameraMotionWeight,TConstArrayView<FWeaponReloadCameraTrack> ReloadTracks,float DeltaSeconds)
{
    // Rebuild this layer once per camera update; never add onto last frame.
    // No other FPSGAME system currently owns CameraComponent's additive offset.
    Camera.ClearAdditiveOffset();
    const float Weight = FMath::Clamp(Strength, 0.f, 4.f) * FMath::Max(0.f, CameraMotionWeight)
        * FMath::Max(0.f, ActionShakeScale.GetValueOnGameThread());

    const bool bSuper90Reference = Action == EM4CameraAction::Super90Loader
        || Action == EM4CameraAction::Super90LoaderEmpty || Action == EM4CameraAction::Super90LoaderCycle;
    WeaponActionCamera::FPose Follow, Impacts;
    if (ReloadTracks.IsEmpty() && Action != EM4CameraAction::None && Weight > 0.f && SourceDuration > 0.f)
    {
        const float Time = FMath::Clamp(SourceSeconds, 0.f, SourceDuration);
        WeaponActionCamera::Authored(Action,Time,SourceDuration,ContactSeconds,Camera.FieldOfView,Follow,Impacts);
    }

    // Only the recorded Super90 background follow is normalized. Its contact
    // impulses use the same ImpactScale and master gain as the other weapons.
    const float FollowScale = bSuper90Reference ? 1.f / (2.8f * .45f) : FMath::Clamp(FollowStrength, 0.f, 2.f);
    const float ImpactScale = FMath::Clamp(ImpactStrength, 0.f, 2.f);
    FVector Angles = (Follow.Angles * FollowScale + Impacts.Angles * ImpactScale) * Weight;
    FVector Position = (Follow.Position * FollowScale + Impacts.Position * ImpactScale) * Weight;
    const bool bEquip = Action == EM4CameraAction::PKMEquip || Action == EM4CameraAction::EquipCharge
        || Action == EM4CameraAction::RSH12ForegripDraw;
    const bool bEquipHandoff = bEquipTransitionPending || (bEquipWasActive && (!bEquip || SourceSeconds < PreviousEquipSource));
    if (bEquipHandoff)
    {
        // Keep the last rendered equip pose at the handoff, even when the
        // same clip restarts. Blend its difference from the incoming pose out
        // on a real-time clock; source rate changes must not replay contacts.
        EquipReturnAngles = EquipAngles - (bEquip ? Angles : FVector::ZeroVector);
        EquipReturnPosition = EquipPosition - (bEquip ? Position : FVector::ZeroVector);
        EquipReturnAge = 0.f;
    }
    else EquipReturnAge = FMath::Min(EquipReturnSeconds, EquipReturnAge + FMath::Max(0.f, DeltaSeconds));
    const float EquipPresence = 1.f - FMath::SmoothStep(0.f, EquipReturnSeconds, EquipReturnAge);
    const FVector ReturnAngles = EquipReturnAngles * EquipPresence;
    const FVector ReturnPosition = EquipReturnPosition * EquipPresence;
    EquipAngles = (bEquip ? Angles : FVector::ZeroVector) + ReturnAngles;
    EquipPosition = (bEquip ? Position : FVector::ZeroVector) + ReturnPosition;
    Angles += ReturnAngles; Position += ReturnPosition;
    bEquipWasActive = bEquip; PreviousEquipSource = SourceSeconds; bEquipTransitionPending = false;
    FVector ReloadSumAngles=FVector::ZeroVector,ReloadSumPosition=FVector::ZeroVector;
    float ContributingHands=0.f;
    for(int32 Side=0;Side<2;++Side)
    {
        const FWeaponReloadCameraTrack* Track=nullptr;
        for(const auto& Candidate:ReloadTracks)if(Candidate.Hand==Side){Track=&Candidate;break;}
        float Presence=1.f;
        if(Track)
        {
            const auto Pose=WeaponActionCamera::StandardReload(*Track,Camera.FieldOfView);
            ReloadAngles[Side]=Pose.Angles;ReloadPosition[Side]=Pose.Position;
            ReloadReturnAge[Side]=0.f;bReloadWasActive[Side]=true;
        }
        else
        {
            // Cancel/switch/interrupt eases the last offset out in real time;
            // do not restart a source clip or replay any completed contact.
            if(bReloadWasActive[Side]){ReloadReturnAge[Side]=0.f;bReloadWasActive[Side]=false;}
            ReloadReturnAge[Side]=FMath::Min(WeaponReloadCamera::CancelSeconds,ReloadReturnAge[Side]+FMath::Max(0.f,DeltaSeconds));
            Presence=1.f-FMath::SmoothStep(0.f,WeaponReloadCamera::CancelSeconds,ReloadReturnAge[Side]);
        }
        ContributingHands+=Presence;
        ReloadSumAngles+=ReloadAngles[Side]*Presence;ReloadSumPosition+=ReloadPosition[Side]*Presence;
    }
    // Two simultaneous equal contacts peak at 1.25x one hand, before the shared
    // ceiling. Opposite-handed yaw/roll can naturally cancel each other.
    const float OverlapScale=1.f/(1.f+.6f*FMath::Max(0.f,ContributingHands-1.f));
    const float ReloadGain=FMath::Clamp(ReloadStrength,0.f,2.f)*FMath::Max(0.f,ActionShakeScale.GetValueOnGameThread());
    ReloadSumAngles*=OverlapScale*ReloadGain;ReloadSumPosition*=OverlapScale*ReloadGain;
    WeaponActionCamera::BoundReload(ReloadSumAngles,ReloadSumPosition);
    Angles+=ReloadSumAngles*FMath::Max(0.f,CameraMotionWeight);
    Position+=ReloadSumPosition*FMath::Max(0.f,CameraMotionWeight);
    // Do not halve SprintStrength/SprintCameraWeight: that would bring the old
    // bob back into the crossfade and undo part of the requested reduction.
    const float RunWeight = SprintBlend * FMath::Clamp(SprintStrength, 0.f, 3.f) * CameraMotionWeight * SprintCameraMotion::AmplitudeScale;
    const float Side = FMath::Cos(SprintPhase);
    const float Step = FMath::Cos(2.f * SprintPhase);
    // A broad stride plus a rounded footfall pulse, with its mean removed so
    // repeated steps do not bias camera height or pitch.
    const float Contact = FMath::Pow(FMath::Max(0.f, Step), 3.f) - 2.f / (3.f * PI);
    Angles += FVector(-SprintAnglesDegrees.X * (Step + .28f * Contact),
        SprintAnglesDegrees.Y * FMath::Sin(SprintPhase), SprintAnglesDegrees.Z * Side) * RunWeight;
    Position += FVector(-SprintTravelCM.X * Step, SprintTravelCM.Y * Side,
        -SprintTravelCM.Z * (Step + .25f * Contact)) * RunWeight;
    const FRotator Rotation(Angles.X, Angles.Y, Angles.Z);
    // GetCameraView applies this after reading the component transform, leaving
    // ControlRotation, sight sockets and shot traces untouched by this layer.
    Camera.AddAdditiveOffset(FTransform(Rotation.Quaternion(), Position), 0.f);
}
