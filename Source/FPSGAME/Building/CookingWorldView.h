#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "CookingWorldView.generated.h"

class UCameraComponent;
class UStaticMeshComponent;

/**
 * Client-only transient first-person tabletop camera framing SM_CookingWorkbench_V2
 * (both Tavern kitchen and any player-built cooking_workbench).
 * - Applies M_AlchemyHoverOutline so hovered 3D cooking utensils/seasonings get the crisp golden Cold-Steel rim.
 * - Uses APlayerController::HiddenActors (strictly local FSceneView render-only exclusion!) to suppress local
 *   camera occlusion by the player's own pawn and any nearby wandering NPCs/characters (e.g. Tavern Chef Barnaby
 *   or villagers/teammates near a player-built bench) WITHOUT modifying actor hidden state, collision, AI, or
 *   other multiplayer clients' interactions.
 * - Never spawned on NM_DedicatedServer.
 */
UCLASS(Transient, NotBlueprintable)
class FPSGAME_API ACookingWorldView : public AActor
{
    GENERATED_BODY()
public:
    ACookingWorldView();

    bool Prepare(APlayerController* Player, UStaticMeshComponent* StationMesh);
    void Enter();
    void Leave();
    /** Smoothly swings the tabletop camera to/from vertical overhead carving-board prep view! */
    void SetCuttingBoardView(bool bEnabled);
    bool IsCuttingBoardView() const { return bCuttingBoardView; }

    virtual void Tick(float DeltaTime) override;

protected:
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
    void UpdateCameraOcclusionHiding();
    void ClearCameraOcclusionHiding();
    void RestorePlayer();

    TWeakObjectPtr<APlayerController> PC;
    TWeakObjectPtr<UStaticMeshComponent> BenchMesh;
    TWeakObjectPtr<AActor> PreviousView;
    TWeakObjectPtr<APawn> WorkingPawn;
    TSet<TWeakObjectPtr<AActor>> LocallyHiddenActors;
    float OcclusionScanAccum = 0.f;
    float CuttingViewBlend = 0.f;
    bool bCuttingBoardView = false;
    bool bEntered = false;

    UPROPERTY(VisibleAnywhere)
    TObjectPtr<UCameraComponent> Camera;
};
