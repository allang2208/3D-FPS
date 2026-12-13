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
	/** Hard floor: no check ever drops below 10% (2026-12-11 tuning pass, was 5%). */
	double MinSuccessRate = 10.0;
	/** Hard ceiling: no check ever reaches 100%; 99% keeps a narrative 1% chance of failure (was 95%). */
	double MaxSuccessRate = 99.0;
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
	double ConsumableCheckBonusPct = 0.0;
	double PersistentCheckBonusPct = 0.0;
	double EventBuffBonusPct = 0.0;
	double FinalRatePct = 20.0;
};

/** Authoritative result of a rolled attribute check. */
struct FDungeonAttributeCheckResult
{
	FDungeonAttributeCheckPreview Preview;
	double RollPct = 0.0;
	bool bSuccess = false;
};

/** Parsed header extracted from DungeonAttributeCheck::FormatResultLine for standardized dialogue check banners. */
struct FDungeonParsedCheckHeader
{
	bool bSuccess = false;
	EDungeonCheckAttribute Attribute = EDungeonCheckAttribute::None;
	FString AttrName;
	int32 AttrPoints = 0;
	FString BonusNote;
	double FinalRatePct = 0.0;
	double RollPct = 0.0;
};

namespace DungeonAttributeCheck
{
	/** Maps enum to UColdSteelStatusModel::Attribute() FName key ("str"|"dex"|"intt"|"con"|"wis"|"luck"). */
	FPSGAME_API FName GetAttributeKey(EDungeonCheckAttribute Attr);

	/** Localized Chinese display name for UI option tags & result banners. */
	FPSGAME_API FString GetAttributeDisplayName(EDungeonCheckAttribute Attr);

	/** Reverse lookup from Chinese attribute name ("力量"|"敏捷"|"智力"|"体质"|"精神"|"幸运") to enum. */
	FPSGAME_API EDungeonCheckAttribute ParseAttributeDisplayName(const FString& Name);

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

	/** Authoritative roll on mutable player model: applies active event-check buffs (e.g. mirrorInsight +15%) and consumes 1 charge. */
	FPSGAME_API FDungeonAttributeCheckResult ExecuteRoll(
		UColdSteelStatusModel* Model,
		EDungeonCheckAttribute Attr,
		double BaseRate,
		FRandomStream& Rng,
		const FDungeonAttributeCheckConfig& Config = FDungeonAttributeCheckConfig());

	/** Formats concise trailing tag for Cold Steel choice buttons, e.g. "力量检定 · 68%" or with risk suffix. */
	FPSGAME_API FString FormatChoiceTag(const FDungeonAttributeCheckPreview& Preview, const FString& ExtraHint = FString());

	/** Formats result summary line for dialogue resolution card, e.g. "【检定成功】力量检定（28点 → 68.0% 成功率，掷出 31.4）". */
	FPSGAME_API FString FormatResultLine(const FDungeonAttributeCheckResult& Result);

	/** Splits a leading FormatResultLine header from ResultNarrative so UI can render a dedicated colored check banner. */
	FPSGAME_API bool TryParseResultLine(
		const FString& InNarrative,
		FDungeonParsedCheckHeader& OutHeader,
		FString& OutRemainingBody);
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

	/** Renders the dialogue pilot, optionally checking all event cards instead of recording pulse frames. */
	UFUNCTION(BlueprintCallable, Category = "Dungeon Event|QA")
	static FString CaptureSupplyPilePilotQA(const FString& OutputDir, const FString& OptionalBackdropPng = TEXT(""), bool bAllEventCards = false);

	/** Audits Mine Cavern War-Fog fixes + gamedev room scouting + RevealNodesByDepth and renders live Slate GPU M-map PNGs. */
	UFUNCTION(BlueprintCallable, Category = "Dungeon Event|QA")
	static FString CaptureMineCavernMapQA(const FString& OutputDir);

	/** Renders a 78-frame live Slate GPU sequence (20 FPS) of the Mine Cavern Map golden room-contour exploration pulse for GIF review. */
	UFUNCTION(BlueprintCallable, Category = "Dungeon Event|QA")
	static FString CaptureMineScoutPulseGifFrames(const FString& OutputDir);
};
