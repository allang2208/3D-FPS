#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "DungeonAttributeCheck.generated.h"

class UColdSteelStatusModel;

/** Six RPG character attributes aligned 1:1 with legacy attribute-check-system.js & UColdSteelStatusModel. */
UENUM(BlueprintType)
enum class EDungeonCheckAttribute : uint8
{
	None = 0,
	Strength = 1,     // str  -> 力量
	Agility = 2,      // dex  -> 敏捷
	Intelligence = 3, // intt -> 智力
	Constitution = 4, // con  -> 体质
	Spirit = 5,       // wis  -> 精神
	Luck = 6          // luck -> 幸运
};

/** Tuning parameters for the C1-continuous exponential soft-bound rate curve (F-CHECK-RATE). */
struct FDungeonAttributeCheckConfig
{
	double BaseSuccessRate = 20.0;
	double AttrMultiplier = 1.0;
	double MinSuccessRate = 5.0;
	double MaxSuccessRate = 95.0;
	double SoftMinStart = 20.0;
	double SoftMaxStart = 80.0;
};

/** Stateless preview of an attribute check (shared by dialogue button UI and authoritative server roll). */
struct FDungeonAttributeCheckPreview
{
	EDungeonCheckAttribute Attribute = EDungeonCheckAttribute::None;
	double AttrValue = 0.0;
	double BaseRate = 20.0;
	double RawRate = 20.0;
	double FinalRatePct = 20.0;
};

/** Authoritative result of a rolled attribute check. */
struct FDungeonAttributeCheckResult
{
	FDungeonAttributeCheckPreview Preview;
	double RollPct = 0.0;
	bool bSuccess = false;
};

namespace DungeonAttributeCheck
{
	/** Maps enum to UColdSteelStatusModel::Attribute() FName key ("str"|"dex"|"intt"|"con"|"wis"|"luck"). */
	FPSGAME_API FName GetAttributeKey(EDungeonCheckAttribute Attr);

	/** Localized Chinese display name for UI option tags & result banners. */
	FPSGAME_API FString GetAttributeDisplayName(EDungeonCheckAttribute Attr);

	/** Exact legacy F-CHECK-RATE C1-continuous exponential soft-bound curve clamped to [Min, Max]. */
	FPSGAME_API double ApplySoftBounds(double RawRate, const FDungeonAttributeCheckConfig& Config = FDungeonAttributeCheckConfig());

	/** Computes success probability without consuming RNG; safe on both client UI and authoritative server. */
	FPSGAME_API FDungeonAttributeCheckPreview EvaluatePreview(
		const UColdSteelStatusModel* Model,
		EDungeonCheckAttribute Attr,
		double BaseRate,
		const FDungeonAttributeCheckConfig& Config = FDungeonAttributeCheckConfig());

	/** Authoritative roll using deterministic FRandomStream (success iff RollPct < FinalRatePct). */
	FPSGAME_API FDungeonAttributeCheckResult ExecuteRoll(
		const UColdSteelStatusModel* Model,
		EDungeonCheckAttribute Attr,
		double BaseRate,
		FRandomStream& Rng,
		const FDungeonAttributeCheckConfig& Config = FDungeonAttributeCheckConfig());

	/** Formats concise trailing tag for Cold Steel choice buttons, e.g. "力量检定 · 68%" or with risk suffix. */
	FPSGAME_API FString FormatChoiceTag(const FDungeonAttributeCheckPreview& Preview, const FString& ExtraHint = FString());

	/** Formats result summary line for dialogue resolution card, e.g. "【成功】力量检定（28点 → 68.0%，掷出 31.4）". */
	FPSGAME_API FString FormatResultLine(const FDungeonAttributeCheckResult& Result);
}

/** Exposes deterministic self-test hooks for headless Python QA verification of check math & two-pool distribution. */
UCLASS()
class FPSGAME_API UDungeonEventSystemTools : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** Runs math verification for F-CHECK-RATE soft bounds + 1000-seed 30/70 two-pool router and returns JSON summary. */
	UFUNCTION(BlueprintCallable, Category = "Dungeon Event|QA")
	static FString RunAttributeCheckAndPoolSelfTest();

	/** Renders real Slate GPU previews of Dungeon Event & NPC dialogues across 1080p & 720p PIE and audits zero button overflow. */
	UFUNCTION(BlueprintCallable, Category = "Dungeon Event|QA")
	static FString CaptureDialogueLayoutQA(const FString& OutputDir, const FString& OptionalBackdropPng = TEXT(""));

	/** Audits Mine Cavern War-Fog fixes + gamedev room scouting + RevealNodesByDepth and renders live Slate GPU M-map PNGs. */
	UFUNCTION(BlueprintCallable, Category = "Dungeon Event|QA")
	static FString CaptureMineCavernMapQA(const FString& OutputDir);

	/** Renders a 78-frame live Slate GPU sequence (20 FPS) of the Mine Cavern Map golden room-contour exploration pulse for GIF review. */
	UFUNCTION(BlueprintCallable, Category = "Dungeon Event|QA")
	static FString CaptureMineScoutPulseGifFrames(const FString& OutputDir);
};
