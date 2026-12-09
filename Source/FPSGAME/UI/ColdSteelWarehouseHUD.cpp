#include "ColdSteelHUDWidget.h"
#include "ColdSteelWorkbenchWidget.h"
#include "ColdSteelFlourMillingWidget.h"
#include "ColdSteelSmeltingWidget.h"
#include "ColdSteelItemTooltip.h"
#include "ColdSteelWarehouseWidget.h"
#include "ColdSteelWarehouseChest.h"
#include "ColdSteelStatusModel.h"
#include "Blueprint/WidgetTree.h"
#include "Blueprint/WidgetBlueprintLibrary.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Button.h"
#include "Components/Border.h"
#include "Components/ScrollBox.h"
#include "Components/SizeBox.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/TextBlock.h"
#include "ColdSteelUIStyle.h"
#include "GameFramework/PlayerController.h"
#include "Engine/GameInstance.h"
#include "Framework/Application/SlateApplication.h"
void UColdSteelHUDWidget::BuildWarehouse(UCanvasPanel* Root)
{
    WarehouseWidget=CreateWidget<UColdSteelWarehouseWidget>(GetOwningPlayer());WarehouseWidget->Configure(this);
    WarehouseSlot=Root->AddChildToCanvas(WarehouseWidget);WarehouseSlot->SetAnchors(FAnchors(0,0,0,1));WarehouseSlot->SetAlignment(FVector2D::ZeroVector);WarehouseSlot->SetOffsets(FMargin(ReferenceUnits(12),ReferenceUnits(12),ReferenceUnits(720),ReferenceUnits(12)));WarehouseSlot->SetZOrder(42);WarehouseWidget->SetVisibility(ESlateVisibility::Collapsed);
}
void UColdSteelHUDWidget::OpenWarehouse(AColdSteelWarehouseChest* Chest)
{
    if(!Chest||!Chest->CanInteract(GetOwningPlayerPawn()))return;
    if(bWarehouseOpen)return;
    WarehouseChest=Chest;SetInventoryTab(false);SetInventoryOpen(true);
    auto* M=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();M->GrantStartingArmory();if(!M->IsAudit())M->GrantEnhancementMaterials();M->bWarehouseOpen=true;
    // 储物会话：由被交互的 Actor 决定面板绑定的容器（默认主仓库；储物箱传独立键+容量+档位标题）。
    // 上面的新手军械/强化补给始终落在主仓库，先于会话开启。
    const FString Caption=Chest->GetStorageCaption().IsEmpty()?FString(TEXT("仓库")):Chest->GetStorageCaption();
    M->BeginStorageSession(Chest->GetStorageKey(),Chest->GetStoragePages(),Caption);
    bWarehouseOpen=true;WarehouseStart=WarehouseMotion;WarehouseElapsed=0;
    WarehouseWidget->SetTitle(Caption);WarehouseWidget->SetLootSession(false);WarehouseWidget->ResetPage();WarehouseWidget->SetVisibility(ESlateVisibility::Visible);WarehouseWidget->SetKeyboardFocus();Chest->SetOpen(true);
}
void UColdSteelHUDWidget::OpenChestLootStorage(AActor* Anchor,const FString& ContainerKey,int32 Pages,const FString& Caption)
{
    // 地牢宝箱战利品面板：与 OpenWarehouse 同一套面板/规则/动效，差异只有三处——
    // 不做新手军械与强化补给发放（那是主仓库的一次性补给）、不播宝箱开合动画（开启动画已由
    // OpenTreasureChest 播完）、离开判据按锚点 Actor 的 240cm 距离（与仓库 InteractionRadius 同值）。
    if(!Anchor||ContainerKey.IsEmpty())return;
    if(bWarehouseOpen)return;
    WarehouseChest.Reset();WarehouseAnchor=Anchor;SetInventoryTab(false);SetInventoryOpen(true);
    auto* M=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();M->bWarehouseOpen=true;
    M->BeginStorageSession(ContainerKey,Pages,Caption);
    bWarehouseOpen=true;WarehouseStart=WarehouseMotion;WarehouseElapsed=0;
    WarehouseWidget->SetTitle(Caption);WarehouseWidget->SetLootSession(true);WarehouseWidget->ResetPage();WarehouseWidget->SetVisibility(ESlateVisibility::Visible);WarehouseWidget->SetKeyboardFocus();
}
void UColdSteelHUDWidget::CloseWarehouse()
{
    HideItemTooltip(true);
    if(!bWarehouseOpen)return;
    HideWarehouseDetails();
    WarehouseWidget->CancelInteraction();
    FSlateApplication::Get().CancelDragDrop();bWarehouseOpen=false;
    WarehouseAnchor.Reset();
    auto* M=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();M->bWarehouseOpen=false;M->EndStorageSession(); // 关闭即回到主仓库口径
    WarehouseStart=WarehouseMotion;WarehouseElapsed=0;WarehouseWidget->SetVisibility(ESlateVisibility::HitTestInvisible);
    if(bInventoryOpen&&CloseButton)CloseButton->SetKeyboardFocus();
}
void UColdSteelHUDWidget::ShowWarehouseDetails(UWidget* Details)
{
    if(!bWarehouseOpen||!Details)return;HideWarehouseDetails();
    auto* Root=Cast<UCanvasPanel>(WidgetTree->RootWidget);if(!Root)return;
    WarehouseDetails=MakeSurface(ColdSteelUI::Tooltip,12,ColdSteelUI::Border);WarehouseDetails->SetPadding(FMargin(ReferenceUnits(8)));
    auto* Stack=WidgetTree->ConstructWidget<UVerticalBox>();WarehouseDetails->SetContent(Stack);
    auto* Close=WidgetTree->ConstructWidget<UButton>();Close->SetContent(MakeReferenceText(TEXT("关闭详情 ×"),14,ColdSteelUI::TextPrimary));Close->OnClicked.AddDynamic(this,&ThisClass::HideWarehouseDetails);Stack->AddChildToVerticalBox(Close)->SetHorizontalAlignment(HAlign_Right);
    auto* Vertical=WidgetTree->ConstructWidget<UScrollBox>();Stack->AddChildToVerticalBox(Vertical)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    auto* Horizontal=WidgetTree->ConstructWidget<UScrollBox>();Horizontal->SetOrientation(Orient_Horizontal);Horizontal->SetAlwaysShowScrollbar(true);Vertical->AddChild(Horizontal);
    auto* Min=WidgetTree->ConstructWidget<USizeBox>();Min->SetMinDesiredWidth(ReferenceUnits(460));Min->SetContent(Details);Horizontal->AddChild(Min);
    auto* DetailSlot=Root->AddChildToCanvas(WarehouseDetails);DetailSlot->SetZOrder(150);DetailSlot->SetAnchors(FAnchors(.5f,.5f));DetailSlot->SetAlignment(FVector2D(.5f,.5f));
    int32 W,H;GetOwningPlayer()->GetViewportSize(W,H);DetailSlot->SetSize(FVector2D(ReferenceUnits(FMath::Min(760,W-32)),ReferenceUnits(FMath::Min(430,H-32))));
}
void UColdSteelHUDWidget::HideWarehouseDetails(){if(WarehouseDetails){WarehouseDetails->RemoveFromParent();WarehouseDetails=nullptr;}}
void UColdSteelHUDWidget::TickWarehouse(const FGeometry& G,float Delta)
{
    if(!WarehouseWidget)return;
    if(bWarehouseOpen)
    {
        if(WarehouseChest.IsValid())
        {
            if(!WarehouseChest->IsWithinReach(GetOwningPlayerPawn()))CloseWarehouse();
        }
        else if(WarehouseAnchor.IsValid())
        {
            // 战利品面板：与仓库同值 240cm 距离判据，离开即关（AColdSteelWarehouseChest::IsWithinReach 同口径）。
            const auto* Pawn=GetOwningPlayerPawn();
            if(!Pawn||Pawn->GetNetMode()==NM_Client
                ||FVector::Dist(Pawn->GetActorLocation(),WarehouseAnchor->GetActorLocation()+FVector(0,0,70))>240.f)
                CloseWarehouse();
        }
        else CloseWarehouse();
    }
    WarehouseElapsed=FMath::Min(.3f,WarehouseElapsed+Delta);
    const float T=WarehouseElapsed/.3f;
    auto Bezier=[](float X,float A,float B){float Low=0,High=1,U=0;for(int N=0;N<16;++N){U=(Low+High)*.5f;float V=3*(1-U)*(1-U)*U*A+3*(1-U)*U*U*B+U*U*U;if(V<X)Low=U;else High=U;}return 3*(1-U)*U*U+U*U*U;};
    WarehouseMotion=FMath::Lerp(WarehouseStart,bWarehouseOpen?1.f:0.f,Bezier(T,.4f,.2f));
    const float Scale=ColdSteelUI::PixelScale(this);
    WarehouseWidget->SetRenderTranslation(FVector2D(-(1-WarehouseMotion)*(InventoryWidth+12)/Scale,0));WarehouseWidget->SetRenderOpacity(WarehouseMotion);
    if(!bWarehouseOpen&&T>=1){WarehouseWidget->SetVisibility(ESlateVisibility::Collapsed);if(WarehouseChest.IsValid())WarehouseChest->SetOpen(false);WarehouseChest.Reset();WarehouseAnchor.Reset();}
}
bool UColdSteelHUDWidget::HandleInventoryOutsideClick(FVector2D Position)
{
    if(QuickBarDropIndex(Position)>=0)return false;
    if(PanelNavigation&&PanelNavigation->IsVisible()&&PanelNavigation->GetCachedGeometry().IsUnderLocation(Position))return false;
    if(bInventoryOpen&&!UWidgetBlueprintLibrary::IsDragDropping()){
        const bool InBag=InventoryPanel&&InventoryPanel->GetCachedGeometry().IsUnderLocation(Position);
        const bool InWarehouse=bWarehouseOpen&&WarehouseWidget&&WarehouseWidget->GetCachedGeometry().IsUnderLocation(Position);
        // 冶炼面板与背包同生命周期：点在它上面不算"屏外点击"，不能把两块一起关掉。
        const bool InSmelting=bSmeltingOpen&&SmeltingWidget&&SmeltingWidget->GetCachedGeometry().IsUnderLocation(Position);
        const auto* AlchemyOwner=Cast<AFPSGAMEPlayerController>(GetOwningPlayer());
        const bool InAlchemy=bAlchemyManagement&&AlchemyOwner&&AlchemyOwner->IsAlchemyPanelUnderLocation(Position);
        const bool InCooking=bCookingManagement&&AlchemyOwner&&AlchemyOwner->IsCookingPanelUnderLocation(Position);
        const bool InWorkbench=bWorkbenchOpen&&WorkbenchWidget&&WorkbenchWidget->IsVisible()&&WorkbenchWidget->GetCachedGeometry().IsUnderLocation(Position);
        const bool InFlourMill=bWorkbenchOpen&&bFlourMillPanel&&FlourMillingWidget&&FlourMillingWidget->IsVisible()&&FlourMillingWidget->GetCachedGeometry().IsUnderLocation(Position);
        const bool InDetails=WarehouseDetails&&WarehouseDetails->GetCachedGeometry().IsUnderLocation(Position);
        const auto Inside=[&](UWidget* W){return W&&W->IsVisible()&&W->GetCachedGeometry().IsUnderLocation(Position);};
        const bool InTooltip=Inside(ItemTooltip)||Inside(StatusTooltip)||Inside(EquipmentTooltip);
        if(!InBag&&!InWarehouse&&!InAlchemy&&!InCooking&&!InSmelting&&!InWorkbench&&!InFlourMill&&!InDetails&&!InTooltip){SetInventoryOpen(false);return true;}
    }
    return false;
}
FReply UColdSteelHUDWidget::NativeOnPreviewMouseButtonDown(const FGeometry& G,const FPointerEvent& E)
{
    if(E.GetEffectingButton()==EKeys::LeftMouseButton&&HandleInventoryOutsideClick(E.GetScreenSpacePosition()))return FReply::Handled();
    return Super::NativeOnPreviewMouseButtonDown(G,E);
}

FReply UColdSteelHUDWidget::NativeOnMouseButtonDown(const FGeometry& G,const FPointerEvent& E){return Super::NativeOnMouseButtonDown(G,E);}
