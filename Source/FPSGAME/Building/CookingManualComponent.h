#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "CookingManualView.h"
#include "CookingManualComponent.generated.h"

class UStaticMeshComponent;
class UBookLeafComponent;
class UMaterialInstanceDynamic;
class UTextureRenderTarget2D;
class UColdSteelCookingBookWidget;
class FWidgetRenderer;
struct FStreamableHandle;

/**
 * Client-only 3D Cooking Manual scene component powering the interactive flipbook reader.
 * Uses bespoke Cooking Manual 2K leather/gold-leaf cover, hammered bronze hardware,
 * woven herringbone silk bookmarks (目录 / 末页), and 3-leaf animated parchment turning.
 * Never created or rendered on NM_DedicatedServer.
 */
UCLASS()
class FPSGAME_API UCookingManualComponent : public USceneComponent
{
    GENERATED_BODY()
public:
    void Initialize(UWorld* WidgetWorld);
    void SetOpen(bool Open);
    void SetView(const FCookingManualView& View, bool Animate = true, int32 Direction = 0);
    void SetBookmarkState(int32 Hovered, int32 Pressed, bool AtFirst, bool AtLast);
    void RefreshRestingLeaves();
    bool Advance(float Delta);
    bool Ready() const { return bReady; }
    bool Failed() const { return bLoadFinished && !bReady; }
    bool Turning() const { return bTurning; }
    bool BeginPageDrag(const FCookingManualView& View, int32 Direction);
    void DragPage(float Progress);
    void ReleasePage(bool Commit);
    const TArray<TObjectPtr<UStaticMeshComponent>>& Meshes() const { return Parts; }
    const TArray<TObjectPtr<UBookLeafComponent>>& Pages() const { return Leaves; }
    virtual void OnComponentDestroyed(bool DestroyingHierarchy) override;

private:
    friend class UCookingManualFlowAuditCommandlet;
    void Loaded();
    void DrawSpread();
    bool PrepareDetailArt();
    void ReleaseDetailArt();
    void FinishTurn(bool Commit = true);
    void PoseLeaf(float Progress);
    void BindFace(int32 Leaf, bool Front, int32 Target, int32 Side);
    void PlaceLeaf(int32 Leaf, float Turn, float Layer = 0.f, float CurlDirection = 1.f, float Peel = 0.f);
    bool AdvanceFeedback(float Delta);

    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Parts;
    UPROPERTY(Transient) TArray<TObjectPtr<UBookLeafComponent>> Leaves;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> PaperMaterials;
    UPROPERTY(Transient) TArray<TObjectPtr<UTextureRenderTarget2D>> PageTargets;
    UPROPERTY(Transient) TObjectPtr<UColdSteelCookingBookWidget> PageWidget;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> BookmarkMaterials;

    TWeakObjectPtr<UWorld> ContextWorld;
    TSharedPtr<FStreamableHandle> Loading;
    TMap<FSoftObjectPath,TSharedPtr<FStreamableHandle>> DetailWindow;
    bool bWaitingForArt=false;
    float DeferredDrag=0.f;
    FWidgetRenderer* Renderer = nullptr;
    FCookingManualView PendingView, DisplayedView;
    int32 CurrentTarget = 0;
    int32 LeftLeaf = 0, RightLeaf = 1, SpareLeaf = 2;
    int32 TurningLeaf = INDEX_NONE, UnderLeaf = INDEX_NONE, StationaryLeaf = INDEX_NONE;
    bool bHasView = false, bHasDisplayedView = false;
    int32 HoveredBookmark = INDEX_NONE, PressedBookmark = INDEX_NONE;
    bool bFirstPage = false, bLastPage = false;
    float BookmarkLift[2] = {0.f, 0.f};
    float BookmarkFade[2] = {1.f, 1.f};
    float CornerPeel = 0.f;
    bool bReady = false, bLoadFinished = false, bOpen = false, bTurning = false, bArtWarmed = false;
    bool bForward = true, bPageDrag = false, bCommitTurn = true;
    float TurnTime = 0.f, TurnProgress = 0.f, TurnStart = 0.f, TurnDuration = 0.72f;
};
