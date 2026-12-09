#include "CookingManualComponent.h"
#include "AlchemyManualGeometry.h"
#include "BookLeafComponent.h"
#include "CookingManualArtwork.h"
#include "../UI/ColdSteelCookingBookWidget.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/Texture2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Slate/WidgetRenderer.h"
#include "Widgets/Layout/SDPIScaler.h"

namespace
{
FSoftObjectPath CookManualAsset(const TCHAR* Kind, const TCHAR* Name)
{
    return FSoftObjectPath(FString::Printf(
        TEXT("/Game/Building/CookingManual20261208/%s/%s.%s"), Kind, Name, Name));
}

const TCHAR* CookManualMeshes[] = {
    TEXT("SM_CookingManual_Binding"),
    TEXT("SM_CookingManual_Closed"),
    TEXT("SM_CookingManual_Bookmarks"),
};
const TCHAR* CookFeedbackMaterials[] = {
    TEXT("M_CookingManual_RibbonInteractive"),
    TEXT("M_CookingManual_ClaspInteractive"),
};
const FSoftObjectPath CookPaperMatPath(TEXT("/Game/Building/CookingManual20261208/Materials/M_CookingManual_Paper.M_CookingManual_Paper"));
const FSoftObjectPath CookPageEdgesMatPath(TEXT("/Game/Building/CookingManual20261208/Materials/M_CookingManual_PageEdges.M_CookingManual_PageEdges"));
const FSoftObjectPath SharedLeafTemplate(TEXT("/Game/Building/PotionWorkbench20261015/ManualV9/Meshes/SK_BookLeafTemplate.SK_BookLeafTemplate"));

constexpr float CookTurnSeconds = 0.72f;
constexpr float CookLeafSeparation = 0.045f;
constexpr float CookLeafClearance = 0.08f;
} // namespace

void UCookingManualComponent::Initialize(UWorld* WidgetWorld)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    ContextWorld = WidgetWorld;

    TArray<FSoftObjectPath> Assets;
    for (const TCHAR* Name : CookManualMeshes) Assets.Add(CookManualAsset(TEXT("Meshes"), Name));
    for (const TCHAR* Name : CookFeedbackMaterials) Assets.Add(CookManualAsset(TEXT("Materials"), Name));
    Assets.Add(CookPaperMatPath);
    Assets.Add(CookPageEdgesMatPath);
    Assets.Add(SharedLeafTemplate);
    CookingManualArtwork::Gather(Assets);

    Loading = UAssetManager::GetStreamableManager().RequestAsyncLoad(
        Assets, FStreamableDelegate::CreateUObject(this, &ThisClass::Loaded));
}

void UCookingManualComponent::Loaded()
{
    bLoadFinished = true;
    if (!IsRegistered() || !ContextWorld.IsValid() || ContextWorld->bIsTearingDown) return;

    for (const TCHAR* Name : CookManualMeshes)
    {
        if (!CookManualAsset(TEXT("Meshes"), Name).ResolveObject()) return;
    }
    for (const TCHAR* Name : CookFeedbackMaterials)
    {
        if (!CookManualAsset(TEXT("Materials"), Name).ResolveObject()) return;
    }
    auto* PaperMaster = Cast<UMaterialInterface>(CookPaperMatPath.ResolveObject());
    auto* EdgeMaster = Cast<UMaterialInterface>(CookPageEdgesMatPath.ResolveObject());
    auto* Template = Cast<USkeletalMesh>(SharedLeafTemplate.ResolveObject());
    if (!PaperMaster || !Template) return;

    for (const TCHAR* Name : CookManualMeshes)
    {
        auto* Part = NewObject<UStaticMeshComponent>(this);
        Part->SetStaticMesh(Cast<UStaticMesh>(CookManualAsset(TEXT("Meshes"), Name).ResolveObject()));
        Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Part->SetGenerateOverlapEvents(false);
        Part->SetCanEverAffectNavigation(false);
        Part->SetMobility(EComponentMobility::Movable);
        Part->SetVisibleInRayTracing(false);
        Part->bAffectDistanceFieldLighting = false;
        Part->bReceivesDecals = false;
        if (FCString::Strcmp(Name, TEXT("SM_CookingManual_Bookmarks")) == 0)
        {
            Part->SetCastShadow(false);
            Part->bCastContactShadow = false;
        }
        Part->SetupAttachment(this);
        Part->RegisterComponentWithWorld(GetWorld());
        Parts.Add(Part);
    }

    for (int32 I = 0; I < 3; ++I)
    {
        auto* Leaf = NewObject<UBookLeafComponent>(this);
        Leaves.Add(Leaf);
        Leaf->SetupAttachment(this);
        Leaf->SetVisibility(false);
        Leaf->SetCastShadow(false);
        Leaf->bCastDynamicShadow = false;
        Leaf->bCastStaticShadow = false;
        Leaf->bCastContactShadow = false;
        Leaf->bAffectDynamicIndirectLighting = false;
        Leaf->bAffectDistanceFieldLighting = false;
        if (!Leaf->InitializeTemplate(Template)) return;

        // Assign custom paper & edge materials BEFORE registering the skeletal component so
        // the initial FSkeletalMeshSceneProxy is created once with final materials (no immediate
        // MarkRenderStateDirty race against Frame-0 posed bone transforms).
        if (EdgeMaster)
        {
            const int32 EdgeIdx = Leaf->GetMaterialIndex(TEXT("M_BookPages"));
            if (EdgeIdx >= 0) Leaf->SetMaterial(EdgeIdx, EdgeMaster);
        }
        for (const TCHAR* Slot : {TEXT("RecipeLeft"), TEXT("RecipeRight")})
        {
            const int32 Index = Leaf->GetMaterialIndex(Slot);
            if (Index < 0) return;
            auto* Material = Leaf->CreateDynamicMaterialInstance(Index, PaperMaster);
            if (!Material) return;
            PaperMaterials.Add(Material);
        }
        Leaf->RegisterComponentWithWorld(GetWorld());
    }

    if (Parts.IsValidIndex(2) && Parts[2])
    {
        const int32 RibIdx = Parts[2]->GetMaterialIndex(TEXT("ManualRibbonV6"));
        const int32 ClsIdx = Parts[2]->GetMaterialIndex(TEXT("ManualClaspV6"));
        if (RibIdx >= 0)
        {
            BookmarkMaterials.Add(Parts[2]->CreateDynamicMaterialInstance(
                RibIdx, Cast<UMaterialInterface>(CookManualAsset(TEXT("Materials"), CookFeedbackMaterials[0]).ResolveObject())));
        }
        if (ClsIdx >= 0)
        {
            BookmarkMaterials.Add(Parts[2]->CreateDynamicMaterialInstance(
                ClsIdx, Cast<UMaterialInterface>(CookManualAsset(TEXT("Materials"), CookFeedbackMaterials[1]).ResolveObject())));
        }
    }

    bReady = true;
    SetOpen(bOpen);
}

void UCookingManualComponent::SetOpen(bool Open)
{
    bOpen = Open;
    if (!bReady) return;
    Parts[0]->SetVisibility(Open);
    Parts[1]->SetVisibility(!Open);
    Parts[2]->SetVisibility(Open);

    if (Open && bHasView && !bHasDisplayedView)
    {
        DrawSpread();
    }
    if (!Open)
    {
        FinishTurn(bCommitTurn);
        for (auto Leaf : Leaves) Leaf->SetVisibility(false);
        for (auto Material : PaperMaterials) Material->SetTextureParameterValue(TEXT("PageTexture"), nullptr);
        for (auto Target : PageTargets) if (Target) Target->ReleaseResource();
        PageTargets.Reset();
        PageWidget = nullptr;
        DisplayedView = FCookingManualView();
        bHasDisplayedView = false;
        CurrentTarget = 0;
        if (Renderer)
        {
            BeginCleanup(Renderer);
            Renderer = nullptr;
        }
    }
}

void UCookingManualComponent::SetView(const FCookingManualView& View, bool Animate, int32 Direction)
{
    if (bHasView && PendingView.SamePage(View) && bHasDisplayedView && (!bTurning || bCommitTurn)) return;
    FinishTurn(bCommitTurn);
    PendingView = View;
    bHasView = true;
    bForward = (Direction != 0) ? (Direction > 0) : (View.Spread > DisplayedView.Spread);
    bTurning = Animate && bHasDisplayedView && !DisplayedView.SamePage(View) && !PageTargets.IsEmpty();
    TurnTime = TurnStart = TurnProgress = 0.f;
    TurnDuration = CookTurnSeconds;
    bPageDrag = false;
    bCommitTurn = true;
    if (bReady) DrawSpread();
}

void UCookingManualComponent::DrawSpread()
{
    if (!bReady || !ContextWorld.IsValid() || ContextWorld->bIsTearingDown || !bOpen) return;
    if (!PageWidget) PageWidget = CreateWidget<UColdSteelCookingBookWidget>(ContextWorld.Get());
    if (!PageWidget) return;
    if (!Renderer) Renderer = new FWidgetRenderer(true, true);
    if (PageTargets.IsEmpty())
    {
        for (int32 I = 0; I < 2; ++I)
        {
            // 3072x2304 (1.5x native vector calligraphy + lossless 1024/512 illustrations) with hardware Trilinear Mipmaps!
            auto* RT = FWidgetRenderer::CreateTargetFor(FVector2D(3072.f, 2304.f), TF_Trilinear, true);
            if (RT)
            {
                RT->ClearColor = FLinearColor::FromSRGBColor(FColor(225, 206, 174));
                RT->bAutoGenerateMips = true;
                RT->MipsSamplerFilter = TF_Trilinear;
                RT->UpdateResourceImmediate(true);
            }
            PageTargets.Add(RT);
        }
    }

    // Ensure uncompressed 3K parchment & lossless illustrations have finished async compilation / RHI upload once BEFORE Frame-0 draw!
    if (!bArtWarmed)
    {
        TArray<FSoftObjectPath> ArtPaths;
        CookingManualArtwork::Gather(ArtPaths);
        for (const FSoftObjectPath& ArtPath : ArtPaths)
        {
            if (auto* Tex = Cast<UTexture2D>(ArtPath.ResolveObject()))
            {
#if WITH_EDITOR
                Tex->BlockOnAnyAsyncBuild();
#endif
                Tex->WaitForStreaming();
            }
        }
        bArtWarmed = true;
    }

    const int32 Next = 1 - CurrentTarget;
    Leaves[SpareLeaf]->SetVisibility(false);
    PageWidget->Configure(PendingView);
    const TSharedRef<SWidget> ScaledPage = SNew(SDPIScaler).DPIScale(1.5f)[ PageWidget->TakeWidget() ];
    Renderer->DrawWidget(PageTargets[Next], ScaledPage, FVector2D(3072.f, 2304.f), 0.f);

    if (bTurning)
    {
        TurningLeaf = bForward ? RightLeaf : LeftLeaf;
        StationaryLeaf = bForward ? LeftLeaf : RightLeaf;
        UnderLeaf = SpareLeaf;
        BindFace(TurningLeaf, !bForward, Next, bForward ? 0 : 1);
        BindFace(UnderLeaf, bForward, Next, bForward ? 1 : 0);
        Leaves[UnderLeaf]->SetVisibility(true);
        PoseLeaf(0.f);
    }
    else
    {
        BindFace(LeftLeaf, false, Next, 0);
        BindFace(RightLeaf, true, Next, 1);
        Leaves[LeftLeaf]->SetVisibility(true);
        Leaves[RightLeaf]->SetVisibility(true);
        PlaceLeaf(LeftLeaf, 1.f);
        PlaceLeaf(RightLeaf, 0.f);
        CurrentTarget = Next;
        DisplayedView = PendingView;
        bHasDisplayedView = true;
    }
}

void UCookingManualComponent::FinishTurn(bool Commit)
{
    if (!bTurning) return;
    PoseLeaf(Commit ? 1.f : 0.f);
    bTurning = bPageDrag = false;
    if (!bReady || PageTargets.Num() != 2) return;
    if (Commit)
    {
        CurrentTarget = 1 - CurrentTarget;
        DisplayedView = PendingView;
        bHasDisplayedView = true;
        LeftLeaf = bForward ? TurningLeaf : UnderLeaf;
        RightLeaf = bForward ? UnderLeaf : TurningLeaf;
        SpareLeaf = StationaryLeaf;
    }
    else
    {
        PendingView = DisplayedView;
    }
    if (Leaves.IsValidIndex(SpareLeaf)) Leaves[SpareLeaf]->SetVisibility(false);
    TurningLeaf = UnderLeaf = StationaryLeaf = INDEX_NONE;
}

void UCookingManualComponent::BindFace(int32 Leaf, bool Front, int32 Target, int32 Side)
{
    auto* Material = PaperMaterials[Leaf * 2 + (Front ? 1 : 0)].Get();
    Material->SetTextureParameterValue(TEXT("PageTexture"), PageTargets[Target]);
    Material->SetVectorParameterValue(TEXT("PageOffset"), FLinearColor(Side * 0.5f, 0.f, 0.f, 1.f));
}

void UCookingManualComponent::PlaceLeaf(int32 Leaf, float Turn, float Layer, float CurlDirection, float Peel)
{
    Leaves[Leaf]->SetRelativeLocation(FVector(0.f, 0.f, AlchemyManualGeometry::LeafHeight + CookLeafClearance + Layer));
    Leaves[Leaf]->SetPagePose(Turn, CurlDirection, Peel);
}

void UCookingManualComponent::PoseLeaf(float Progress)
{
    TurnProgress = FMath::Clamp(Progress, 0.f, 1.f);
    if (!Leaves.IsValidIndex(TurningLeaf)) return;
    const float Stack = FMath::SmoothStep(0.18f, 0.84f, TurnProgress);
    PlaceLeaf(TurningLeaf, bForward ? TurnProgress : 1.f - TurnProgress, 0.f, bForward ? 1.f : -1.f, CornerPeel);
    PlaceLeaf(StationaryLeaf, bForward ? 1.f : 0.f, -CookLeafSeparation * Stack);
    PlaceLeaf(UnderLeaf, bForward ? 0.f : 1.f, -CookLeafSeparation * (1.f - Stack));
}

bool UCookingManualComponent::BeginPageDrag(const FCookingManualView& View, int32 Direction)
{
    if (!bReady || bTurning || DisplayedView.SamePage(View)) return false;
    SetView(View, true, Direction);
    bPageDrag = bTurning;
    return bPageDrag;
}

void UCookingManualComponent::DragPage(float Progress)
{
    if (bPageDrag) PoseLeaf(Progress);
}

void UCookingManualComponent::ReleasePage(bool Commit)
{
    if (!bPageDrag) return;
    bPageDrag = false;
    bCommitTurn = Commit;
    TurnStart = TurnProgress;
    TurnTime = 0.f;
    TurnDuration = 0.18f + 0.34f * FMath::Abs((Commit ? 1.f : 0.f) - TurnStart);
}

bool UCookingManualComponent::Advance(float Delta)
{
    if (!bReady) return false;
    const bool Feedback = AdvanceFeedback(Delta);
    if (!bTurning) return Feedback;
    if (bPageDrag) return true;
    TurnTime += Delta;
    const float Alpha = FMath::SmoothStep(0.f, 1.f, FMath::Clamp(TurnTime / TurnDuration, 0.f, 1.f));
    PoseLeaf(FMath::Lerp(TurnStart, bCommitTurn ? 1.f : 0.f, Alpha));
    if (TurnTime >= TurnDuration) FinishTurn(bCommitTurn);
    return true;
}

void UCookingManualComponent::RefreshRestingLeaves()
{
    if (!bReady || !bOpen || bTurning) return;
    if (Leaves.IsValidIndex(LeftLeaf) && Leaves[LeftLeaf] && Leaves[LeftLeaf]->IsVisible())
    {
        PlaceLeaf(LeftLeaf, 1.f);
    }
    if (Leaves.IsValidIndex(RightLeaf) && Leaves[RightLeaf] && Leaves[RightLeaf]->IsVisible())
    {
        PlaceLeaf(RightLeaf, 0.f);
    }
}

void UCookingManualComponent::SetBookmarkState(int32 Hovered, int32 Pressed, bool AtFirst, bool AtLast)
{
    HoveredBookmark = Hovered;
    PressedBookmark = Pressed;
    bFirstPage = AtFirst;
    bLastPage = AtLast;
}

bool UCookingManualComponent::AdvanceFeedback(float Delta)
{
    bool Dirty = false;
    for (int32 I = 0; I < 2; ++I)
    {
        const bool AtEnd = (I == 0) ? bFirstPage : bLastPage;
        const float Lift = (PressedBookmark == I) ? 0.f : (HoveredBookmark == I ? (AtEnd ? 0.035f : 0.14f) : 0.f);
        const float Fade = AtEnd ? 0.65f : 1.f;
        const float NewLift = FMath::FInterpConstantTo(BookmarkLift[I], Lift, Delta, 0.9f);
        const float NewFade = FMath::FInterpConstantTo(BookmarkFade[I], Fade, Delta, 3.f);
        if (NewLift == BookmarkLift[I] && NewFade == BookmarkFade[I]) continue;
        BookmarkLift[I] = NewLift;
        BookmarkFade[I] = NewFade;
        Dirty = true;
        for (auto Material : BookmarkMaterials)
        {
            if (!Material) continue;
            Material->SetScalarParameterValue(I == 0 ? TEXT("BookmarkLiftLeft") : TEXT("BookmarkLiftRight"), NewLift);
            Material->SetScalarParameterValue(I == 0 ? TEXT("BookmarkFadeLeft") : TEXT("BookmarkFadeRight"), NewFade);
        }
    }
    const float NewPeel = FMath::FInterpConstantTo(CornerPeel, bPageDrag ? 0.22f : 0.f, Delta, 2.f);
    if (NewPeel != CornerPeel)
    {
        CornerPeel = NewPeel;
        if (bTurning) PoseLeaf(TurnProgress);
        Dirty = true;
    }
    return Dirty;
}

void UCookingManualComponent::OnComponentDestroyed(bool DestroyingHierarchy)
{
    bReady = bOpen = bTurning = bPageDrag = false;
    bHasView = bHasDisplayedView = false;
    ContextWorld.Reset();
    if (Loading) Loading->CancelHandle();
    Loading.Reset();
    for (auto Part : Parts) if (Part) Part->DestroyComponent();
    Parts.Reset();
    for (auto Leaf : Leaves) if (Leaf) Leaf->DestroyComponent();
    Leaves.Reset();
    for (auto Target : PageTargets) if (Target) Target->ReleaseResource();
    PaperMaterials.Reset();
    BookmarkMaterials.Reset();
    PageTargets.Reset();
    PageWidget = nullptr;
    if (Renderer)
    {
        BeginCleanup(Renderer);
        Renderer = nullptr;
    }
    Super::OnComponentDestroyed(DestroyingHierarchy);
}
