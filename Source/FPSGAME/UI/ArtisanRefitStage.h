#pragma once

#include "CoreMinimal.h"
#include "UObject/StrongObjectPtr.h"

class FPreviewScene;
enum class EGunsmithModificationTier : uint8;
class UStaticMeshComponent;
class UM4GunsmithWidget;
class SWidget;
struct FSlateBrush;

// A widget owns one stage across item switches. All panels belong to its transient
// FPreviewScene, never to the character, level or inventory preview.
class FArtisanRefitStage
{
public:
    struct FCard
    {
        FString Key,Label,Part,Note;
        FName SwordTag,ShieldTag,PreviewTag,AnchorSocket,OriginTag;
        enum class ESource : uint8 { Estimate, Model, Component, Pivot, Socket };
        ESource Source=ESource::Estimate;
        TWeakObjectPtr<class UStaticMesh> SampledAsset;
        FVector LocalSample=FVector::ZeroVector;
        TSharedPtr<FSlateBrush> Icon;
        int32 Count=0;
        EGunsmithModificationTier Tier{};
        bool bPending=false,bLit=false,bDirty=true,bVisible=false,bNeedsRecipe=false;
        UStaticMeshComponent* Plane=nullptr;
        FVector Anchor=FVector::ZeroVector;
        // Pin is the unmodified projection. Only the bend and the separate
        // shortcut on a crowded menu may be displaced by routing.
        FVector2D Pin=FVector2D::ZeroVector,Port=FVector2D::ZeroVector;
        FVector2D Bend=FVector2D::ZeroVector,Shortcut=FVector2D::ZeroVector;
        bool bShowPin=false;
        int32 VerticalPort=0;
        FVector2D Quad[4]{};
        FVector2D Center=FVector2D::ZeroVector;
        int32 Side=0;
    };

    TArray<FCard> Cards;
    FString Instance,Hovered,Pressed,OpenSlot;
    TWeakPtr<SWidget> WireLayer;
    TWeakPtr<SWidget> PointerLayer;
    TWeakObjectPtr<UM4GunsmithWidget> Owner;
    FVector2D SurfaceSize=FVector2D::ZeroVector;
    int32 Page=0,Pages=1;
    bool bPicker=false,bDetails=false,bSpin=true,bCompact=false;
    bool bDragging=false;
    // Snapshot presentation values on equipment/profile changes. Layout and
    // paint only consume these values, never a freshly priced work order.
    FString Hero,Location,Wallet,Forecast,PendingCaption,Trial,Current,SelectedId,InstalledId;
    // Only the comparison and description read this copy. No order, actor or save uses it.
    FString InspectId;
    TMap<FString,FString> InspectParts;
    bool Inspecting() const {return !InspectId.IsEmpty();}
    void EndInspection();
    FString OrderCaption,Summary,Notice;
    FString InspectorTotal,InspectorBalance;
    int32 Pending=0,Choices=0,EligibleCount=0;
    struct FChoice
    {
        FString Id;
        int32 Rank;
        TSharedRef<SWidget> Tile;
    };
    TArray<FChoice> AvailableChoices;
    bool bTierRow=false;
    static constexpr float TierBarHeight=36.f;
    float TierSpace() const {return bTierRow?TierBarHeight+5.f:0.f;}
    int32 ChangeCount=0;
    bool DenseStats() const {return AvailableHeight<595&&ChangeCount>=3;}
    bool bAffordable=true,bTight=false,bShort=false,bOnlyOrder=false;
    bool bDebugQuick=false;
    bool bWaitingForReply=false;
    TWeakPtr<SWidget> DeskRoot;
    TWeakPtr<SWidget> ConfirmControl,UndoControl;
    int32 LastCapacity=0;
    bool bRevealSelection=false;
    float AvailableWidth=1280.f,AvailableHeight=720.f;
    // Physical Slate pixels in the preview, shared by the 3D projector and the
    // clipped interactive layers. Only the reveal rectangles change height.
    struct FFlyout
    {
        float X=0,Y=0,W=0,H=0,Progress=0;
        float Shown() const {return FMath::SmoothStep(0.f,1.f,Progress);}
    };
    enum class EPanel : uint8 { Choices, Introduction, Comparison };
    // Shared preview and panel geometry, in local pixels.
    static constexpr float PairedClearance=17.f;
    static constexpr float InfoPadX=16.f;
    float IntroTextWidth() const
    {
        // Both insets, the shadow, the scroll rail and a small text gutter.
        return FMath::Max(120.f,Intro.W-2*InfoPadX-2.f-8.f-4.f);
    }
    FFlyout Menu,Intro,Inspector;
    TMap<FString,TWeakPtr<FSlateBrush>> ChoiceIcons;
    uint64 FlyoutFrame=MAX_uint64;
    FString PresentedSlot;
    float SlotY=.32f,HeaderY=0,HeaderH=0,RowH=52;
    bool bRise=false,bSingle=false;
    TWeakPtr<SWidget> MenuLayer,IntroLayer,InspectorLayer;
    void UpdateFlyouts(float Delta,const FVector2D& Size);
    TSharedRef<SWidget> FloatingLayer(EPanel Panel,TSharedRef<SWidget> Body);
    bool Paired() const {return !bPicker&&!bOnlyOrder&&!PresentedSlot.IsEmpty()&&Inspector.Progress>0;}
    float InspectorLeft() const {return Paired()?Intro.X:Inspector.X;}
    bool MenuVisible() const {return !bPicker&&!PresentedSlot.IsEmpty()&&(!bSingle||Inspector.Progress<=0);}
    bool Floating() const {return !bPicker&&(MenuVisible()||Inspector.Progress>0);}
    void CloseMenu();
    void UpdateBounds();
    void RefreshBill();
    TSharedRef<SWidget> BuildHeader(TSharedRef<SWidget> Back);
    TSharedRef<SWidget> BuildDesk(TSharedRef<SWidget> Preview,TSharedRef<SWidget> Table);
    TSharedRef<SWidget> BuildTray();
    TSharedRef<SWidget> BuildChoice(const FString& SlotKey,const FString& Id,const FString& Title,const FString& Help,EGunsmithModificationTier Tier,
        const TArray<TPair<FString,int32>>& Facts,TSharedRef<SWidget> Icon);
    void RebuildTierRow();
    void ArrangeChoices();
    static FLinearColor TierFace(EGunsmithModificationTier Tier,bool Hover=false);
    void ReopenOrder();
    void ShowDetails();
    TSharedRef<SWidget> BuildIntroduction();
    TSharedRef<SWidget> BuildInspector(TSharedRef<SWidget> Stats);
    void AddStat(const struct FGunsmithOverviewRow& Row,const FString& Hint,int32 Index,int32 Changed);
    float Phase=0.f;
    double WallSeconds=0.;
    float WireRepaintAccumulator=0.f;
    int32 NextTextureRequest=0;
    double BaseWidth=0;
    bool bLayoutDirty=true,bReverse=false;
    bool IsEditing() const {return !OpenSlot.IsEmpty();}
    bool Locked() const {return !Hovered.IsEmpty()||!Pressed.IsEmpty();}
    void ClearHits();
    void SetDragging(bool bActive);
    void Detach();
    void Select(const FString& Slot);
    void BindCopy(class UMeshComponent& Source,class UMeshComponent& Copy) const;
    int32 Hit(const FVector2D& Cursor) const;
    bool Capture(UM4GunsmithWidget& UI,const FBox& LightBounds);
    static constexpr double CornerRadius=10.;
    static constexpr double CardDepth=11.;

private:
    friend class UArtisanStageReviewCommandlet;
    FPreviewScene* Scene=nullptr;
    TArray<UStaticMeshComponent*> Shell;
    TSharedPtr<class FArtisanRefitWall> Relief;
    TArray<UStaticMeshComponent*> Panels;
    TMap<EGunsmithModificationTier,TStrongObjectPtr<class UTexture2D>> TierFaces;
    UTexture2D* CardFace(EGunsmithModificationTier Tier);
    UStaticMeshComponent* MakePlane(class UStaticMesh* Mesh,class UMaterialInterface* Parent,class UTexture* Texture);
    bool CreateRoom(FPreviewScene& Studio);
    void PositionRoom(const FTransform& Camera,double Distance,double Aspect,double Elevation);
    void PrepareCardBody(class UMaterialInterface* Parent);
    void SetCardFinish(FCard& Card,bool bSelected);
    void LocateAnchors(UM4GunsmithWidget& UI,const FTransform& Camera,const FBox& Bounds);
    void ProjectMenu(const FTransform& Camera,double Distance,double Focal);
    void RouteLeaders();
    void Layout(UM4GunsmithWidget& UI,const FTransform& Camera,double Distance,double Focal);
};
