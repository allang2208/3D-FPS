#pragma once

#include "CoreMinimal.h"

namespace SmithHammerTiming
{
    constexpr int32 ComboCount = 3;
    // Authoritative V21 clip clock (1.75s @ 120 Hz, contact at 0.97s) mapped to brisk master-smith cadence.
    constexpr float ClipLength = 1.75f;
    constexpr float AuthoredContact = .97f;
    constexpr float Swing = .58f;
    constexpr float Contact = .70f;
    constexpr float End = 1.32f;
    constexpr float PostComboCooldown = .45f;
    constexpr float HeadRadius = 14.f;

    inline int32 SafeStage(int32 Stage) { return FMath::Clamp(Stage, 0, ComboCount - 1); }

    // Real-time age at which an active swing chains seamlessly into the next combo stage:
    // Stage 0 -> Stage 1 at clip 1.064s (2.87 cm handoff); Stage 1 -> Stage 2 at clip 1.334s (2.20 cm handoff).
    inline float ChainAge(int32 Stage)
    {
        return Stage == 0 ? .78f : Stage == 1 ? .99f : End;
    }

    inline float DamageMultiplier(int32 Stage)
    {
        return SafeStage(Stage) == 2 ? 1.25f : 1.f;
    }

    inline float StanceYaw(int32 Stage)
    {
        const int32 S = SafeStage(Stage);
        return S == 0 ? 62.f : S == 1 ? 0.f : 18.f;
    }

    struct FHeadKey { FVector Head; FVector Spine; };

    // Equipped steel warhammer head centre and spine_01 in actor axes (cm from feet, Mesh RestYaw = -90 deg),
    // sampled from J_Hammer_V21_Slash1..3 at frames 110..124 (0.9167s .. 1.0333s, 1/60s step).
    inline const FHeadKey Slash1HeadKeys[] = {
        {{-55.35f,  57.30f,  71.40f}, {-3.71f, -9.34f, 69.15f}},
        {{-19.28f,  45.19f,  43.55f}, {-3.56f, -9.78f, 72.39f}},
        {{ 15.18f,   6.57f,  39.43f}, {-3.15f, -9.93f, 75.53f}},
        {{ 31.75f, -37.21f,  59.89f}, {-2.31f, -9.73f, 78.27f}},
        {{ 35.81f, -67.16f,  90.73f}, {-0.99f, -9.54f, 81.08f}},
        {{ 25.94f, -86.30f, 125.31f}, { 0.75f, -9.49f, 84.07f}},
        {{  4.20f, -93.11f, 151.94f}, { 2.70f, -9.62f, 87.01f}},
        {{-11.68f, -91.17f, 166.89f}, { 4.36f, -9.98f, 89.12f}}
    };

    inline const FHeadKey Slash2HeadKeys[] = {
        {{ 36.41f, -88.30f, 140.56f}, { 4.14f,  7.87f, 71.86f}},
        {{ 54.46f, -93.53f, 113.42f}, { 3.44f,  6.94f, 73.67f}},
        {{ 88.00f, -73.40f, 100.08f}, { 2.71f,  5.66f, 75.96f}},
        {{112.94f, -36.35f, 108.19f}, { 2.04f,  4.06f, 78.60f}},
        {{118.61f,   5.56f, 135.37f}, { 1.73f,  2.52f, 81.30f}},
        {{107.50f,  27.94f, 161.73f}, { 1.71f,  1.36f, 83.64f}},
        {{ 85.24f,  22.93f, 191.07f}, { 1.96f,  0.60f, 85.60f}},
        {{ 64.20f,  24.35f, 206.92f}, { 2.25f,  0.03f, 87.33f}}
    };

    inline const FHeadKey Slash3HeadKeys[] = {
        {{-24.16f,  45.79f, 171.86f}, {-5.07f, -1.17f, 81.04f}},
        {{  5.40f,  58.72f, 164.64f}, {-4.97f, -0.70f, 81.79f}},
        {{ 43.95f,  55.74f, 153.44f}, {-4.44f, -0.09f, 83.34f}},
        {{ 82.62f,  26.07f, 137.44f}, {-3.33f,  0.63f, 85.25f}},
        {{ 95.99f, -31.84f, 115.34f}, {-1.27f,  1.28f, 84.70f}},
        {{ 68.60f, -85.41f, 107.85f}, { 1.00f,  1.77f, 83.16f}},
        {{ 17.79f, -111.82f, 105.87f}, { 3.31f,  2.08f, 80.94f}},
        {{-25.68f, -108.68f, 107.48f}, { 5.38f,  2.28f, 78.65f}}
    };

    inline TConstArrayView<FHeadKey> HeadKeys(int32 Stage)
    {
        const int32 S = SafeStage(Stage);
        return S == 0 ? MakeArrayView(Slash1HeadKeys) : S == 1 ? MakeArrayView(Slash2HeadKeys) : MakeArrayView(Slash3HeadKeys);
    }

    inline FVector AimAxis(int32 Stage)
    {
        return FVector::RightVector.RotateAngleAxis(-StanceYaw(Stage), FVector::UpVector);
    }

    constexpr float FirstHeadTime = 110.f / 120.f;
    constexpr float HeadKeyStep = 2.f / 120.f;
    constexpr float LastHeadTime = 124.f / 120.f;

    inline float SampleClip(float Age)
    {
        if (Age <= 0.f) return 0.f;
        if (Age <= Contact)
            return FMath::CubicInterp(0.f, Contact * 1.45f, AuthoredContact, Contact * 1.15f,
                FMath::Clamp(Age / Contact, 0.f, 1.f));
        const float Post = End - Contact;
        return FMath::CubicInterp(AuthoredContact, Post * 1.15f, ClipLength, Post * 1.10f,
            FMath::Clamp((Age - Contact) / Post, 0.f, 1.f));
    }
}
