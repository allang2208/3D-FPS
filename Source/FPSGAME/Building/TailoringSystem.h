#pragma once
#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Tickable.h"
#include "CraftingSystem.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../Items/TacticalPlans.h"
#include "TailoringSystem.generated.h"

struct FTailoringFabric
{
    FName Id;
    FString Name;
    double Bonus = 0.0;
    FLinearColor Tint = FLinearColor(0.75f, 0.70f, 0.60f, 1.0f);
    FSoftObjectPath Material;
};

struct FTailoringChoice
{
    FName Id;
    FString Name;
    double Bonus=0.;
};

struct FTailoringRecipe
{
    FName Id;
    FString Output;
    FString Name;
    FString Slot;
    FString ArmorSet;
    FString SetName;
    FString Difficulty;
    int32 Tier = 1;
    double TimeSeconds = 60.0;
    double Tolerance = 0.022;
    int32 LiningDefense = 0;
    int32 MetalCount=0, LeatherCount=0;
    TacticalPlans::FWeights Weights;
    bool IsBackpack() const {return Slot==TEXT("backpack");}
    bool UsesLeather() const {return LeatherCount>0;}
    bool UsesMetal() const {return MetalCount>0;}
    FString PatternType;
    /** Exact normalized [x0, y0, w, h] mapping of the garment's real icon PNG onto the [0..1]^2 cloth canvas. */
    FVector4d IconBox = FVector4d(0.08, 0.08, 0.84, 0.84);
    TArray<FVector2D> Outline;
    TArray<FColdSteelCraftingInput> Inputs;
};

struct FTailoringSettings
{
    double RequiredCoverage = 0.85;
    double AutoCompleteCoverage = 0.97;
    double MinimumPassScore = 55.0;
    double MaxStrayRatio = 0.28;
    int32 UndoLimit = 2;
    double PrecisionWeight = 0.72;
    double CoverageWeight = 0.15;
    double SmoothnessWeight = 0.13;
    double SpeedWeight = 0.00;
};

struct FTailoringStrokePoint
{
    FVector2D Pos = FVector2D::ZeroVector;
    float Error = 0.f;
    /** 0 = perfect (emerald-white), 1 = fair (amber-gold), 2 = stray (crimson). */
    uint8 Band = 0;
};

struct FTailoringStroke
{
    TArray<FTailoringStrokePoint> Points;
};

struct FTailoringBin
{
    FVector2D Pos = FVector2D::ZeroVector;
    float BestError = 1.f;
    bool bCovered = false;
};

enum class ETailoringPhase : uint8
{
    Idle,
    Preview,
    Cutting,
    Complete,
    Failed,
    Claimed
};

/**
 * Tailoring workbench crafting subsystem: owns the 57-garment catalog, 6 tiered fabrics,
 * real-time white-dashed chalk-line tracing/cutting evaluation, and atomic inventory settlement.
 */
UCLASS()
class FPSGAME_API UColdSteelTailoringSystem : public UGameInstanceSubsystem, public FTickableGameObject
{
    GENERATED_BODY()
public:
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void Deinitialize() override;
    virtual void Tick(float DeltaTime) override;
    virtual bool IsTickable() const override { return !IsTemplate() && Phase == ETailoringPhase::Cutting; }
    virtual bool IsTickableWhenPaused() const override { return false; }
    virtual UWorld* GetTickableGameObjectWorld() const override { return GetWorld(); }
    virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UColdSteelTailoringSystem, STATGROUP_Tickables); }

    const TArray<FTailoringRecipe>& Recipes() const { return RecipeCatalog; }
    const TArray<FTailoringFabric>& Fabrics() const { return FabricCatalog; }
    const FTailoringSettings& Settings() const { return Rules; }

    const FTailoringRecipe* FindRecipe(FName Id) const;
    const FTailoringFabric* FindFabric(FName Id) const;
    const FTailoringRecipe* CurrentRecipe() const { return FindRecipe(SelectedRecipe); }
    const FTailoringFabric* CurrentFabric() const { return FindFabric(SelectedFabric); }

    bool OpenSession(AActor* Station);
    void CloseSession();
    void SetStation(AActor* Station) { BoundStation = Station; }
    AActor* Station() const { return BoundStation.Get(); }

    bool SelectRecipe(FName RecipeId);
    bool SelectFabric(FName FabricId);
    const TArray<FTailoringChoice>& Metals() const {return MetalOptions;}
    const TArray<FTailoringChoice>& Leathers() const {return LeatherOptions;}
    const FTailoringChoice* CurrentMetal() const;
    const FTailoringChoice* CurrentLeather() const;
    double FabricContribution(const FTailoringFabric& Fabric) const;
    double MetalContribution(const FTailoringChoice& Metal) const;
    double LeatherContribution(const FTailoringChoice& Leather) const;
    bool SelectMetal(int32 Index);
    bool SelectLeather(int32 Index);
    bool StampProduct(FColdSteelItem& Item,double Score,double Precision,double Coverage) const;
    bool InputsFor(TArray<FColdSteelCraftingInput>& OutInputs) const;
    bool GetPaidMaterials(TArray<FColdSteelCraftingInput>& OutPaid) const;
    bool GetDiscardRefund(TArray<FColdSteelCraftingInput>& OutRefund, FString& OutReason) const;
    bool CanStart(bool bPractice, FString& OutReason) const;
    bool StartCutting(bool bPractice);
    bool ExecuteOrder(const struct FColdSteelInventoryRequest& Request,class UColdSteelStatusModel* Status,FString& Reason);
    void OrderReply(const FString& Mode,bool Applied,const FString& NoticeText,bool SamePawn);
    bool OrderPending() const {return !PendingMode.IsEmpty();}
    bool AcceptImportedOrder(const FColdSteelProfile& Profile) const;

    // Interactive chalk-line tracing API (normalized [0..1]x[0..1] pattern canvas coordinates)
    void BeginStroke(FVector2D NormPos);
    void AddStrokePoint(FVector2D NormPos);
    void EndStroke();
    bool UndoStroke();
    bool FinishCutting();
    bool AbortCutting();
    bool ClaimProduct();
    bool DiscardProduct();
    void ResetToPreview();

    ETailoringPhase State() const { return Phase; }
    bool IsPractice() const { return bPracticeMode; }
    bool IsFreeCrafting() const;
    bool IsWaivedActive() const { return bPaidActive && bMaterialsWaived; }
    bool IsCutting() const { return Phase == ETailoringPhase::Cutting; }
    bool HasReachedPassCoverage() const { return LiveCoverage >= Rules.RequiredCoverage; }
    bool HasUnclaimedProduct() const { return Phase == ETailoringPhase::Complete && !bPracticeMode && bPaidActive; }

    const TArray<FTailoringStroke>& Strokes() const { return CutStrokes; }
    const TArray<FTailoringBin>& Bins() const { return TargetBins; }
    int32 UndosRemaining() const { return FMath::Max(0, Rules.UndoLimit - UndosUsed); }

    double ElapsedSeconds() const { return Elapsed; }
    double RemainingSeconds() const;
    double Coverage() const { return LiveCoverage; }
    double Precision() const { return LivePrecision; }
    double Smoothness() const { return LiveSmoothness; }
    double StrayRatio() const { return CachedTotalPts > 0 ? double(CachedStrayPts) / double(CachedTotalPts) : 0.0; }
    bool IsOverStrayLimit() const { return StrayRatio() > Rules.MaxStrayRatio; }
    double MatchScore() const { return LiveScore; }
    double MaterialBonus() const;
    double SkillBonus() const;
    double TotalMultiplier() const;
    const FString& Notice() const { return StatusNotice; }
    const FColdSteelItem& PreviewProduct() const { return PendingProduct; }

private:
    class UColdSteelStatusModel* Model() const;
    bool LoadFabrics();
    void LoadTacticalChoices();
    bool LoadRecipes();
    void RebuildTargetBins();
    double DistanceToOutline(FVector2D Point, int32* OutNearestBin = nullptr) const;
    void RecordSamplePoint(FVector2D NormPos);
    void UpdateScoresFromCounters();
    void RecomputeMetricsFromStrokes();
    void EvaluateFinal(bool bTimedOut);
    bool SubmitOrder(const FString& Mode);
    bool RestoreOrder(const FColdSteelTailoringJob& Job);
    bool SelectOrder(const FColdSteelTailoringJob& Job, bool bResume=false);
    FString SelectionNotice(const FString& Material) const;
    FColdSteelItem BuildOrderProduct(UColdSteelStatusModel* Status,const FColdSteelTailoringJob& Job) const;
    FString PendingMode;
    FGuid OrderTicket;
    bool bAwaitingRetry=false;
    double OrderBonus=0.;

    FTailoringSettings Rules;
    TArray<FTailoringFabric> FabricCatalog;
    TArray<FTailoringChoice> MetalOptions,LeatherOptions;
    int32 MetalIndex=0, LeatherIndex=0;
    TArray<FTailoringRecipe> RecipeCatalog;

    FName SelectedRecipe;
    FName SelectedFabric;
    ETailoringPhase Phase = ETailoringPhase::Idle;
    bool bPracticeMode = false;
    bool bPaidActive = false;
    bool bMaterialsWaived = false;
    bool bStrokeActive = false;
    TWeakObjectPtr<AActor> BoundStation;

    TArray<FColdSteelCraftingInput> PaidMaterials;
    FColdSteelItem PendingProduct;

    TArray<FTailoringBin> TargetBins;
    TArray<FTailoringStroke> CutStrokes;
    double OutlinePerimeter = 1.0;
    int32 CachedTotalPts = 0;
    int32 CachedStrayPts = 0;
    double CachedErrNormSum = 0.0;
    int32 CachedCoveredCount = 0;
    double CachedBinPrecSum = 0.0;
    double CachedDrawnLength = 0.0;
    int32 UndosUsed = 0;
    double Elapsed = 0.0;
    double LiveCoverage = 0.0;
    double LivePrecision = 1.0;
    double LiveSmoothness = 1.0;
    double LiveScore = 0.0;
    FString StatusNotice;
};
