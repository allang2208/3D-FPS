#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "CookingTabletopTypes.h"
#include "CookingWorkbenchVisualComponent.generated.h"

class UStaticMesh;
class UStaticMeshComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class USoundBase;
class UColdSteelCookingSystem;

/**
 * Client-only transient 3D tabletop presentation component attached to a Cooking Workbench while in session.
 * Swaps the dressed static bench mesh for SM_CookingWorkbench_V2_CleanStage and drives real-time physical props:
 * - StirFry mode: forged-iron wok with live wrist shake & toss animation, spatula sweep, oil sheen,
 *   and up to 14 parabolic-flying 3D pork slices & tomato wedges that caramelize from raw to seared!
 * - SimmerStew mode: hammered copper stewpot with lifting lid, rippling rising broth, and bobbing stew pieces!
 * - 4 real recipe ingredient/seasoning props with arcing carry-and-pour transfer animations,
 *   rotating forged-iron stove damper lever, dynamic glowing burner, rising steam puffs, and plated hero dish.
 * Never created or ticked on NM_DedicatedServer.
 */
UCLASS(Transient)
class FPSGAME_API UCookingWorkbenchVisualComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UCookingWorkbenchVisualComponent();

    bool BeginTabletop(UStaticMeshComponent* InStationMesh, UColdSteelCookingSystem* InCooking);
    void EndTabletop();
    void RefreshRecipeProps();

    /** Plays a tactile SFX cue at the burner/tabletop position (pour, toss, heat, plate). */
    void PlayCue(FName CueName);
    /** Launches physical parabolic toss trajectories on every active piece inside the wok! */
    void TriggerPhysicalToss();
    /** Triggers a gentle stir swirl in SimmerStew mode. */
    void TriggerStewStir();

    FCookingTableHit TraceTabletop(const FVector& RayOrigin, const FVector& RayDirection) const;
    void SetHoverTarget(const FCookingTableHit& Hit, bool bActionable);

    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    struct FTossedFoodPiece
    {
        TWeakObjectPtr<UStaticMeshComponent> Comp;
        TWeakObjectPtr<UMaterialInstanceDynamic> Mid;
        bool bActive = false;
        bool bIsEgg = false;
        bool bIsTomato = false;
        bool bIsVeggie = false;
        bool bIsDumpling = false;
        FVector RestLocal = FVector::ZeroVector;
        FRotator RestRot = FRotator::ZeroRotator;
        FVector AirStart = FVector::ZeroVector;
        FVector AirVel = FVector::ZeroVector;
        FRotator SpinRate = FRotator::ZeroRotator;
        float AirTime = 0.f;
        float AirDuration = 0.f;
        float BobPhase = 0.f;
    };

    UStaticMeshComponent* SpawnPropComp(const TCHAR* Name, UStaticMesh* Mesh, const FVector& RelLoc, const FRotator& RelRot = FRotator::ZeroRotator, const FVector& RelScale = FVector::OneVector, bool bInteractive = false);
    void SyncWokPiecesWithRecipe();
    void UpdateHoverHighlight();
    void UpdateHoverProxies();
    void UpdateSteamPuffs(float DeltaTime, float Heat01, float TossBoost);
    void DestroyAllProps();

    TWeakObjectPtr<UStaticMeshComponent> OriginalMesh;
    TWeakObjectPtr<UColdSteelCookingSystem> Cooking;
    FName ConfiguredRecipeId;
    bool bActive = false;

    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> StageBody;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> BurnerGlow;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> BurnerMid;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> HeatDialBase;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> HeatLever;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> KnifeComp;

    // StirFry cookware
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> WokComp;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> SpatulaComp;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> OilFilmComp;

    // SimmerStew cookware (clay casserole pot + vented lid + broth + physical brass/glass hourglass timer!)
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> StewPotComp;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> StewLidComp;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> BrothComp;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> BrothMid;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> HourglassFrameComp;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> HourglassSandUpperComp;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> HourglassSandLowerComp;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> HourglassStreamComp;

    // Plating dish (empty plate -> plated hero dish upon completion!)
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> PlateComp;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> FinishedDishComp;

    // Interactive 3D leather-bound Cooking Manual resting on the front-right oak deck!
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> ManualComp;

    // Interactive tabletop ingredient & seasoning slots (0..3) + 4 chopped board preview pieces per slot!
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> IngredientComps;
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> ChoppedBoardComps;
    TArray<FTransform> IngredientRestTransforms;
    TArray<FVector> IngredientSlotTopPoints;
    TArray<bool> IngredientIsLiquidOrSpice;
    TArray<bool> IngredientIsDirectDeck;

    // Alchemy-exact invisible CustomDepthStencil=229 proxies for vivid emerald-green hover silhouette on all props (incl. glass!)
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> HoverProxies;
    TArray<TWeakObjectPtr<UStaticMeshComponent>> HoverSources;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> HoverOpaqueMat;

    // Up to 14 live 3D food pieces inside the wok / stewpot!
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> FoodPieceComps;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> FoodPieceMids;
    TArray<FTossedFoodPiece> FoodPieces;

    // Rising steam / wok-hei sizzle puffs
    UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> SteamISM;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> SteamMid;
    TArray<float> SteamAges;

    // Cached meshes & cues
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> MeatPieceMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> EggPieceMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> TomatoPieceMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> VeggiePieceMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> DumplingPieceMesh;
    UPROPERTY(Transient) TMap<FName, TObjectPtr<USoundBase>> Cues;

    FCookingTableHit CurrentHover;
    bool bHoverActionable = false;
    float VisualTime = 0.f;
    float StirAnimTimer = 0.f;
    float LidOpenBlend = 0.f;
    bool bWasSimmerTimerActive = false;
    float HourglassFlipTimer = 0.f;
    float SmoothedLeverYaw = 0.f;
    FVector SmoothedKnifePos = CookingTabletop::ChefKnifeRest;
    FQuat SmoothedKnifeRot = FQuat::Identity;
    bool bKnifePoseInit = false;
    int32 LastSyncedMeatCount = 0;
    int32 LastSyncedEggCount = 0;
    int32 LastSyncedTomatoCount = 0;
    int32 LastSyncedVeggieCount = 0;
    int32 LastSyncedDumplingCount = 0;
};
