#pragma once

#include "CoreMinimal.h"
#include "FishingTypes.generated.h"

UENUM(BlueprintType)
enum class EFishingPhase : uint8
{
    Inactive     = 0, // Fishing rod not actively equipped
    Ready        = 1, // Rod held in 1P/3P, ready to charge cast
    ChargingCast = 2, // Holding LMB to charge throw distance & preview water landing
    Casting      = 3, // Whipping rod forward, bobber airborne along gravity parabola
    WaitingBite  = 4, // Bobber floating on water; live ecosystem fish investigating/nibbling
    BiteWindow   = 5, // Bobber plunged under! Player has ~1.15s to strike (first 0.35s = golden crit)
    Fighting     = 6, // Scheme A: directional counter-pull + tension management + AirLeap QTE
    CatchReveal  = 7, // Fish lifted from water playing LandFlop in front of player + trophy card
    FailRecover  = 8, // Line snapped or fish escaped; tip recoil & smooth return to Ready
};

UENUM(BlueprintType)
enum class EFishFightBehavior : uint8
{
    BurstRun  = 0, // Fish surging left/right/away (HookStruggle anim, high tension risk!)
    TiredRest = 1, // Fish exhausted & rolling slightly (TiredFloat anim, prime reel window!)
    AirLeap   = 2, // Mid/large fish breaching airborne (AirLeap anim + Space/RMB QTE window!)
};

UENUM(BlueprintType)
enum class EFishRarity : uint8
{
    Common = 0, // 溪流银鳟 (1x3)
    Fine   = 1, // 翠影湖鳟 (1x3)
    Trophy = 2, // 翠影湖巨鳟鱼王 (1x3)
};

namespace FishingCatalog
{
    // Default orientation for all fresh catches and cured fish. Manual inventory rotation is preserved.
    inline constexpr int32 GridWidth = 1;
    inline constexpr int32 GridHeight = 3;
}

struct FFishSpeciesSpec
{
    FName SpeciesId;
    FString ItemDefinition;
    FString DisplayName;
    FString HabitatLabel;
    FString IconRelPath;
    EFishRarity Rarity = EFishRarity::Common;
    int32 GridW = FishingCatalog::GridWidth;
    int32 GridH = FishingCatalog::GridHeight;
    float MinLengthCm = 32.f;
    float MaxLengthCm = 46.f;
    float MinWeightKg = 0.65f;
    float MaxWeightKg = 1.65f;
    float MeshScaleMin = 0.80f;
    float MeshScaleMax = 1.02f;
    float BaseStamina = 100.f;
    float PullStrength = 1.0f;
    float LeapChance = 0.35f;
    FLinearColor TintColor = FLinearColor::White;
};

/** Compact replicated fishing state so teammates in multiplayer see the angler's bending rod, taut line, bobber & thrashing fish. */
USTRUCT()
struct FFishingNetState
{
    GENERATED_BODY()

    UPROPERTY() EFishingPhase Phase = EFishingPhase::Inactive;
    UPROPERTY() EFishFightBehavior FightBehavior = EFishFightBehavior::BurstRun;
    UPROPERTY() uint8 SpeciesIndex = 0;
    UPROPERTY() uint8 Flags = 0; // bit0=bReeling, bit1=bCounterAligned, bit2=bPerfectStrike, bit3=bQTEActive, bit4=escape, bit5=approaching
    UPROPERTY() FVector_NetQuantize10 BobberPos = FVector::ZeroVector;
    UPROPERTY() FVector_NetQuantize10 FishPos = FVector::ZeroVector;
    UPROPERTY() float FishYawDeg = 0.f;
    UPROPERTY() float Tension01 = 0.f;
    UPROPERTY() float RodBendPitchDeg = 0.f;
    UPROPERTY() float RodBendYawDeg = 0.f;
    UPROPERTY() float ReelSpinRateDegS = 0.f;
    UPROPERTY() float FishScale = 1.f;
    // Compact presentation clock. Do not replicate hand transforms or increase snapshot rate.
    UPROPERTY() uint16 MotionCentis = 0;
    UPROPERTY() uint8 CastPower = 0;
    UPROPERTY() int8 FlickCentis = 0;
    UPROPERTY() uint8 SpoolPhase = 0;
    UPROPERTY() uint8 FishPitchByte = 0;
    UPROPERTY() uint8 FishRollByte = 0;
    UPROPERTY() uint8 RecoveryCentis = 112;
};

/** Lightweight local HUD snapshot read by SFishingHUDWidget at 60fps with zero heap churn. */
struct FFishingHUDState
{
    EFishingPhase Phase = EFishingPhase::Inactive;
    EFishFightBehavior FightBehavior = EFishFightBehavior::BurstRun;

    bool bAimingValidWater = false;
    float AimWaterDepthM = 0.f;
    float CastCharge01 = 0.f;
    float CastRangeM = 0.f;
    FString WaterZoneName;

    // Waiting / Bite
    bool bFishInvestigating = false;
    float BiteWindowRemaining01 = 0.f;
    bool bInGoldenStrikeWindow = false;

    // Scheme A 4-Direction Fighting
    float Tension01 = 0.f;
    float FishStamina01 = 1.f;
    float DistanceToShoreM = 0.f;
    float InitialDistanceM = 12.f;
    float FishSwimDirSign = 0.f;           // Legacy horizontal sign (-1 Left, +1 Right)
    float RecommendedPullSign = 0.f;       // Legacy horizontal pull sign (-1 Left, +1 Right)
    float PlayerPullInput = 0.f;           // Legacy smoothed horizontal pull
    FVector2D FishLungeDir2D = FVector2D::ZeroVector;         // (X: -1 Left/+1 Right, Y: -1 DeepDive/+1 SurfaceRush)
    FVector2D RecommendedPullDir2D = FVector2D::ZeroVector;   // Required counter-pull opposite to FishLungeDir2D
    FVector2D PlayerPullInput2D = FVector2D::ZeroVector;      // Live 2D counter-pull from WASD + 2D Mouse
    bool bCounterPullMatched = false;
    bool bWrongPullDirection = false;
    bool bFishRecoveringStamina = false;
    float WrongPullEscape01 = 0.f;         // [0..1] sustained wrong-direction escape meter
    float TiredWindowRemaining01 = 0.f;    // [0..1] exhausted safe reeling window progress
    bool bReeling = false;
    bool bAirLeapQTEActive = false;
    float AirLeapQTERemaining01 = 0.f;

    // Transient feedback banners (Perfect Strike / QTE Success / Fail reason)
    FString CalloutText;
    FLinearColor CalloutColor = FLinearColor(0.95f, 0.84f, 0.48f, 1.f);
    float CalloutAlpha = 0.f;

    // Catch Trophy Reveal Card
    bool bShowCatchCard = false;
    float CatchCardAlpha = 0.f;
    FString CaughtName;
    FString CaughtHabitat;
    FString CaughtIconRelPath;
    EFishRarity CaughtRarity = EFishRarity::Common;
    float CaughtLengthCm = 0.f;
    float CaughtWeightKg = 0.f;
    int32 CaughtGridW = FishingCatalog::GridWidth;
    int32 CaughtGridH = FishingCatalog::GridHeight;
    bool bAddedToBackpack = true;
    bool bPerfectStrikeBonus = false;
};

namespace FishingCatalog
{
    inline const TArray<FFishSpeciesSpec>& AllSpecies()
    {
        static const TArray<FFishSpeciesSpec> Specs = {
            {
                FName(TEXT("fish_stream_trout")),
                TEXT("fish_stream_trout"),
                TEXT("溪流银鳟"),
                TEXT("东溪清潭 / 浅湾"),
                TEXT("Icons/Fishing/fish_stream_trout.png"),
                EFishRarity::Common,
                GridWidth, GridHeight,
                30.f, 44.f,
                0.55f, 1.45f,
                0.78f, 0.96f,
                80.f, 0.85f, 0.25f,
                FLinearColor(0.95f, 0.99f, 1.04f, 1.f)
            },
            {
                FName(TEXT("fish_lake_trout")),
                TEXT("fish_lake_trout"),
                TEXT("翠影湖鳟"),
                TEXT("翠影湖中深水域"),
                TEXT("Icons/Fishing/fish_lake_trout.png"),
                EFishRarity::Fine,
                GridWidth, GridHeight,
                46.f, 64.f,
                1.60f, 3.80f,
                0.98f, 1.18f,
                122.f, 1.12f, 0.65f,
                FLinearColor(0.84f, 1.04f, 0.92f, 1.f)
            },
            {
                FName(TEXT("fish_king_trout")),
                TEXT("fish_king_trout"),
                TEXT("翠影湖巨鳟鱼王"),
                TEXT("翠影湖深水主槽"),
                TEXT("Icons/Fishing/fish_king_trout.png"),
                EFishRarity::Trophy,
                GridWidth, GridHeight,
                68.f, 94.f,
                4.20f, 8.90f,
                1.24f, 1.52f,
                172.f, 1.42f, 0.95f,
                FLinearColor(1.16f, 0.96f, 0.70f, 1.f)
            }
        };
        return Specs;
    }

    inline const FFishSpeciesSpec& GetSpecies(uint8 Index)
    {
        const auto& List = AllSpecies();
        return List[FMath::Clamp<int32>(Index, 0, List.Num() - 1)];
    }

    /** Rolls realistic species according to sampled water depth, current speed, and rain/storm weather bonus! */
    inline uint8 RollSpeciesIndex(float WaterDepthCm, float StreamSpeedCmS, float RainIntensity01, FRandomStream& Rng, float KingChanceBonus=0.f)
    {
        // Rain/storm brings deeper trophy lake trout closer to surface feeding!
        const float RainBonus = FMath::Clamp(RainIntensity01, 0.f, 1.f) * 0.14f;
        float WKing = 0.04f + RainBonus;
        float WLake = 0.30f;
        float WStream = 0.66f;

        if (StreamSpeedCmS > 18.f && WaterDepthCm < 120.f)
        {
            // Fast East Stream pool: rich silver stream trout, occasional fine lake trout
            WStream = 0.74f;
            WLake   = 0.22f;
            WKing   = 0.04f + RainBonus * 0.5f;
        }
        else if (WaterDepthCm >= 240.f)
        {
            // Deep Emerald Lake trench: prime territory for Fine Lake Trout & Trophy King Trout!
            WStream = 0.20f;
            WLake   = 0.52f;
            WKing   = 0.28f + RainBonus;
        }
        else if (WaterDepthCm >= 130.f)
        {
            // Mid-lake shelf
            WStream = 0.38f;
            WLake   = 0.48f;
            WKing   = 0.14f + RainBonus;
        }

        const float Total = WStream + WLake + WKing;
        // Add percentage points to the normalized final chance, retaining the two ordinary species' ratio.
        if (KingChanceBonus>0.f && WaterDepthCm>=240.f)
        {
            const float K=FMath::Min(1.f,WKing/Total+FMath::Min(.05f,KingChanceBonus));
            const float Roll01=Rng.FRand();
            if (Roll01>=1.f-K) return 2;
            return Roll01<(1.f-K)*WStream/(WStream+WLake) ? 0:1;
        }
        const float Roll = Rng.FRandRange(0.f, Total);
        if (Roll < WStream) return 0;
        if (Roll < WStream + WLake) return 1;
        return 2;
    }
}
