#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Tickable.h"
#include "CookingTabletopTypes.h"
#include "CraftingSystem.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "CookingSystem.generated.h"

class UColdSteelStatusModel;
class UCookingWorkbenchVisualComponent;

struct FCookingStageZone
{
    FString Label;
    float Speed = 0.85f;
    float TargetCenter = 0.50f;
    float PerfectWidth = 0.12f;
    float GoodWidth = 0.30f;
};

struct FCookingRecipeStep
{
    FString Action;       // "chop", "heat", "add", "toss", "simmer", "plate"
    FString Item;         // for "chop" / "add"
    int32 Count = 1;      // for "add"
    int32 TargetCuts = 0; // for "chop" (1-click-1-chop cut-count judgment!)
    int32 TargetHeat = 2; // for "heat"
    int32 TargetTosses = 0; // for "toss"
    float Duration = 0.f; // for "simmer"
    FString Label;
};

struct FCookingBuffPreview
{
    FName BuffId;
    FString DisplayName;
    FName StatKey;
    float Magnitude = 0.f;
    float DurationSeconds = 600.f;
};

struct FCookingRecipeInput
{
    FString Item;          // Canonical item def OR group key (e.g. "any_vegetable")
    int64 Count = 1;
    FString DisplayName;   // Optional custom label (e.g. "任意蔬菜（胡萝卜/土豆/番茄）")
    TArray<FString> AnyOf; // Optional interchangeable concrete item defs (deducted atomically!)

    bool IsGroup() const { return !AnyOf.IsEmpty(); }
};

struct FCookingRecipe
{
    FName Id;
    FString Name;
    ECookingMethod Method = ECookingMethod::StirFry;
    FString MethodLabel;
    FString Output;
    int32 OutputCount = 1;
    int32 Tier = 1;
    FString Difficulty;
    int32 RequiredChefLevel = 1;
    int32 UnlockCostSouls = 0;
    bool bUnlockedByDefault = false;
    float TargetTempMin = 155.f;
    float TargetTempMax = 210.f;
    int32 TargetTosses = 8;
    float CookSeconds = 10.f;
    // SimmerStew timed window parameters (golden window -> 100% timing score, <MinPlate rejected, >=MaxOvercook fails!)
    float IdealTimeMin = 12.f;
    float IdealTimeMax = 16.f;
    float MinPlateTime = 8.f;
    float MaxOvercookTime = 24.f;
    FString Description;
    FString ManualSummary; // Concise culinary flavor intro for 《主厨手记》 (falls back to dish item desc / Description)
    TArray<FCookingRecipeInput> Inputs;
    TArray<FCookingRecipeStep> Steps;
    TArray<FCookingStageZone> StageZones;
    TArray<FCookingBuffPreview> Buffs;
};

struct FCookingSettings
{
    int32 Stages = 3;
    TArray<FString> StageNames;
    int32 RefinedScoreMin = 60;
    int32 ExquisiteScoreMin = 85;
    float QualityBuffMultipliers[3] = {1.0f, 1.15f, 1.30f};
    float QualityHungerMultipliers[3] = {1.0f, 1.10f, 1.20f};
    int32 XpPerQuality[3] = {15, 26, 40};
    int32 XpPerChefLevel = 100;
    int32 MaxChefLevel = 10;
    float SweetSpotBonusPerLevel = 0.025f;
    float DefaultBuffDurationSeconds = 600.f;
};

enum class ECookingPhase : uint8
{
    Idle,
    Preview,
    ActiveTabletop,
    PlatingAnim,
    PendingNetwork,
    Complete
};

/**
 * Physical 3D Tabletop Cooking Workbench subsystem (inspired by Potion Workbench):
 * - Divides recipes into two distinct interactive culinary methods:
 *     1. StirFry (爆炒): forged-iron wok with live shake/toss parabolic food flipping + oil/seasoning order + wok-hei heat.
 *     2. SimmerStew (煮炖): copper stewpot with seasoning additions + steady simmer heat control + stirring.
 * - Preserves data-driven Content/ColdSteelData/cooking-recipes.json, Cooking Life Skill XP,
 *   Normal/Refined/Exquisite quality tiers, 600s coexisting ActiveDishBuffs, and server-authoritative RPC settlement.
 */
UCLASS()
class FPSGAME_API UColdSteelCookingSystem : public UGameInstanceSubsystem, public FTickableGameObject
{
    GENERATED_BODY()
public:
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void Deinitialize() override;
    virtual void Tick(float DeltaTime) override;
    virtual bool IsTickable() const override
    {
        return !IsTemplate() && (Phase == ECookingPhase::ActiveTabletop || Phase == ECookingPhase::PlatingAnim);
    }
    virtual bool IsTickableWhenPaused() const override { return false; }
    virtual UWorld* GetTickableGameObjectWorld() const override { return GetWorld(); }
    virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UColdSteelCookingSystem, STATGROUP_Tickables); }

    const TArray<FCookingRecipe>& Recipes() const { return RecipeCatalog; }
    const FCookingSettings& Settings() const { return Rules; }
    const FCookingRecipe* FindRecipe(FName Id) const;
    const FCookingRecipe* CurrentRecipe() const { return FindRecipe(SelectedRecipe); }

    /** Canonical localized stat name derived directly from StatKey (no invented buff aliases). */
    static FString StatEffectDisplayName(FName StatKey);
    /** Formats a live dish buff effect directly from StatKey and Magnitude (e.g. "体力上限 +12%"). */
    static FString FormatBuffEffectText(FName StatKey, float Magnitude);

    bool OpenSession(AActor* Station);
    void CloseSession();
    void BindVisual(UCookingWorkbenchVisualComponent* InVisual);
    AActor* Station() const { return BoundStation.Get(); }

    bool SelectRecipe(FName RecipeId);
    FName SelectedRecipeId() const { return SelectedRecipe; }

    // Cooking Life Skill progression & recipe unlock queries
    int32 ChefLevelFor(const UColdSteelStatusModel* Model) const;
    int32 ChefXpFor(const UColdSteelStatusModel* Model) const;
    int32 ChefLevelProgressXp(const UColdSteelStatusModel* Model) const;
    int32 ChefNextLevelXp(const UColdSteelStatusModel* Model) const;
    bool IsRecipeUnlocked(const UColdSteelStatusModel* Model, FName RecipeId) const;

    /** True when cooking / pantry checks at WorldLocation are inside town (Village/Hub -> global warehouse + bag). */
    static bool IsLocationInTownSupplyZone(const UWorld* World, const FVector& WorldLocation, const AActor* OptionalStation = nullptr);
    bool CanUseWarehouseSupply(const AActor* ContextActor = nullptr) const;

    int64 FreshIngredientCount(const UColdSteelStatusModel* Model, const FString& Def) const;
    int64 FreshIngredientCount(const UColdSteelStatusModel* Model, const FString& Def, bool bIncludeWarehouse) const;
    int64 FreshWarehouseIngredientCount(const UColdSteelStatusModel* Model, const FString& Def) const;
    int64 FreshInputCount(const UColdSteelStatusModel* Model, const FCookingRecipeInput& In) const;
    int64 FreshInputCount(const UColdSteelStatusModel* Model, const FCookingRecipeInput& In, bool bIncludeWarehouse) const;
    int64 FreshWarehouseInputCount(const UColdSteelStatusModel* Model, const FCookingRecipeInput& In) const;
    FString ResolveVisualItemForInput(const UColdSteelStatusModel* Model, const FCookingRecipeInput& In) const;
    FString ResolveVisualItemForInput(const UColdSteelStatusModel* Model, const FCookingRecipeInput& In, bool bIncludeWarehouse) const;
    FString InputDisplayName(const UColdSteelStatusModel* Model, const FCookingRecipeInput& In) const;
    bool CanCook(const UColdSteelStatusModel* Model, FName RecipeId, FString& OutReason) const;
    bool CanCook(const UColdSteelStatusModel* Model, FName RecipeId, FString& OutReason, bool bIncludeWarehouse) const;

    // 3D Tabletop Physical Interaction API
    bool StartCooking(bool bPractice);
    void ResetToPreview();
    bool RequestUnlockRecipe(FName RecipeId, FString& OutReason);

    bool SetHeatLevel(int32 Level);
    bool AdjustHeat(int32 Delta);
    void HandleWindowDeactivated();
    /** Enter/exit vertical overhead carving-board prep sub-view (triggered by clicking SM_CookingKnife). */
    bool EnterCuttingBoardMode();
    bool ExitCuttingBoardMode();
    bool IsInCuttingBoardMode() const { return bCuttingBoardMode; }
    /** Deliver ONE single interactive knife chop onto the clicked raw ingredient (strict cut-count judgment!). */
    bool StrikeChopOnIngredient(int32 InputIndex);
    /** Legacy helper kept for compatibility: enters cutting board or strikes next pending ingredient. */
    bool ChopNextPendingIngredient();
    bool ChopIngredient(int32 InputIndex);
    /** Single-click adds the ENTIRE recipe portion of this ingredient/seasoning (strictly validates chop & step order!). */
    bool AddIngredientUnit(int32 InputIndex, bool bAddAll = true);
    bool TriggerWokToss();
    bool RequestPlateDish();

    // Live Tabletop Telemetry for 3D Visuals & Cold-Steel HUD
    ECookingPhase CurrentPhase() const { return Phase; }
    bool IsPracticeMode() const { return bPracticeMode; }
    int32 CurrentHeatLevel() const { return HeatLevel; }
    float CurrentPanTempC() const { return PanTempC; }
    float CurrentCookProgress() const { return CookProgress; }
    float CurrentSimmerElapsedSeconds() const { return SimmerElapsedSeconds; }
    bool IsSimmerTimerActive() const { return bSimmerTimerActive; }
    /** 0=未起炖, 1=熬煮中(<MinPlate), 2=可出锅/偏早([MinPlate,IdealMin)), 3=黄金窗口([IdealMin,IdealMax]), 4=超时偏老(>IdealMax) */
    int32 CurrentSimmerTimingState() const;
    float ComputeTimingScore01() const;
    float ComputeHeatControlScore01() const;
    int32 CurrentTossCount() const { return TossCount; }
    float CurrentTossImpulse() const { return TossImpulse; }
    float CurrentScorchRatio() const { return FMath::Clamp(ScorchAccum / 8.0f, 0.f, 1.f); }
    float CurrentEvennessScore() const { return EvennessScore; }
    bool HasOilInPan() const { return bOilInPan; }
    bool HasAnyFoodInPan() const;
    bool AreAllIngredientsAdded() const;
    bool IsInputChoppable(int32 InputIndex) const;
    bool IsInputChopped(int32 InputIndex) const;
    int32 InputCutCount(int32 InputIndex) const;
    int32 InputTargetCuts(int32 InputIndex) const;
    bool AreAllChoppableInputsChopped() const;
    int32 NextPendingChopInputIndex() const;
    int32 ActiveChopInputIndex() const { return ChopTimer > 0.f ? ChopIngredientIdx : INDEX_NONE; }
    int32 CurrentChopStrokeIndex() const { return LastChopStrokeIndex; }
    float CurrentChopProgress() const { return (ChopTimer > 0.f && ChopDuration > 0.01f) ? FMath::Clamp(1.f - ChopTimer / ChopDuration, 0.f, 1.f) : 0.f; }
    bool IsChopBusy() const { return ChopTimer > 0.06f; }
    bool HasChopVisualSwapped(int32 InputIndex) const;
    int32 AddedIngredientCount(int32 InputIndex) const;
    float AddedIngredientFraction() const;
    int32 CurrentTransferIndex() const { return TransferTimer > 0.f ? TransferIngredientIdx : INDEX_NONE; }
    float CurrentTransferProgress() const { return (TransferTimer > 0.f && TransferDuration > 0.01f) ? FMath::Clamp(1.f - TransferTimer / TransferDuration, 0.f, 1.f) : 0.f; }
    bool IsTransferBusy() const { return TransferTimer > 0.30f; }
    bool HasTransferReachedPourApex() const { return TransferTimer <= 0.f || CurrentTransferProgress() >= 0.48f; }
    float CurrentPlatingRemaining() const { return PlatingTimer; }
    int32 CurrentMistakePenalty() const { return MistakePenalty; }
    int32 CurrentMistakeCount() const { return MistakeCount; }
    static constexpr int32 FailPenaltyThreshold = 60;
    bool LastRunFailed() const { return bRunFailed; }
    int32 CurrentStepIndex() const;
    bool IsStepDone(int32 StepIdx) const;
    bool CanPlateDish() const;
    int32 ComputeLiveScorePreview() const;

    int32 LastFinalScore() const { return FinalScore; }
    int32 LastQualityTier() const { return LastQuality; }
    const FString& StatusMessage() const { return LastMessage; }
    bool LastSucceeded() const { return bLastSuccess; }

    // Network callback from AColdSteelPlayerState::ClientCookingResult (strict Sequence validation!)
    void HandleNetworkCookingResult(uint32 Sequence, bool bSuccess, int32 QualityTier, int32 NewXp, const FString& Message);

    // Authoritative server/standalone transaction helpers
    bool ExecuteAuthoritativeCook(UColdSteelStatusModel* Operator, FName RecipeId, int32 InFinalScore,
        int32& OutQualityTier, int32& OutNewXp, FString& OutMessage, const AActor* Station = nullptr) const;
    bool ExecuteAuthoritativeUnlock(UColdSteelStatusModel* Operator, FName RecipeId, FString& OutMessage) const;

    static const TCHAR* QualityTierName(int32 Tier);
    static const TCHAR* HeatLevelName(int32 Level);
    int32 QualityTierForScore(int32 Score) const;

private:
    void LoadCatalog();
    void RecordStepMistake(int32 PenaltyPts, const FString& Reason);
    void TriggerCookingFailure(const FString& Reason);
    void FinalizeRun();
    void NotifyRecipeUnlockedToast(UColdSteelStatusModel* Model, FName RecipeId) const;
    UColdSteelStatusModel* LocalModel() const;

    TArray<FCookingRecipe> RecipeCatalog;
    FCookingSettings Rules;

    TWeakObjectPtr<AActor> BoundStation;
    TWeakObjectPtr<UCookingWorkbenchVisualComponent> Visual;
    FName SelectedRecipe;
    ECookingPhase Phase = ECookingPhase::Idle;
    bool bPracticeMode = false;

    // Live physical cooking simulation state
    int32 HeatLevel = 0;          // 0=Off, 1=Low, 2=Med, 3=High
    float PanTempC = 28.f;
    bool bCuttingBoardMode = false;
    TArray<int32> CutCounts;
    TArray<int32> TargetCutCounts;
    TArray<int32> AddedCounts;
    int32 ChopIngredientIdx = INDEX_NONE;
    int32 LastChopStrokeIndex = 0;
    float ChopTimer = 0.f;
    float ChopDuration = 0.28f;
    bool bOilInPan = false;
    bool bOilBeforeMeatBonus = false;
    bool bHasAddedMeat = false;
    int32 TossCount = 0;
    float TossImpulse = 0.f;
    float TossCooldown = 0.f;
    float SinceLastToss = 0.f;
    float CookProgress = 0.f;
    float SimmerElapsedSeconds = 0.f;
    bool bSimmerTimerActive = false;
    bool bAnnouncedGoldenWindow = false;
    bool bAnnouncedOverdueWindow = false;
    float IdealHeatSeconds = 0.f;
    float ActiveCookSeconds = 0.f;
    float EvennessScore = 92.f;
    float ScorchAccum = 0.f;
    int32 MistakePenalty = 0;
    int32 MistakeCount = 0;
    bool bRunFailed = false;
    int32 TransferIngredientIdx = INDEX_NONE;
    float TransferTimer = 0.f;
    float TransferDuration = 1.45f;
    float PlatingTimer = 0.f;

    int32 FinalScore = 0;
    int32 LastQuality = 0;
    bool bLastSuccess = true;
    FString LastMessage;
    uint32 PendingCookSerial = 0;
    TMap<uint32, FName> PendingUnlockRecipes;
};
