#include "ColdSteelEnhancementWidget.h"
#include "ColdSteelTextToolTip.h"
#include "ColdSteelInventoryWidget.h"
#include "../Building/EnhancementWorldView.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "SColdSteelArcaneSeal.h"
#include "ColdSteelWeaponText.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelWorkbenchTheme.h"
#include "GunsmithUIStyle.h"
#include "ColdSteelWeaponIcons.h"
#include "M4GunsmithWidget.h"
#include "../FPSGAMEPlayerController.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/GunsmithOptionText.h"
#include "../Weapons/WeaponStatEvaluation.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Weapons/Kukri/KukriEnchantment.h"
#include "../Weapons/AzureDragonReach.h"
#include "../Weapons/Bow/BowStats.h"
#include "../Production/ProductionToolEnhance.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Engine/Texture2D.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Images/SImage.h"
#include "Styling/CoreStyle.h"
#include "HAL/PlatformTime.h"
#include "ImageUtils.h"
#include "Misc/Paths.h"
using namespace ColdSteelInventory;

const FSlateBrush* UColdSteelEnhancementWidget::MaterialIcon(const FString& Definition)
{
    if(auto* Brush=MaterialBrushes.Find(Definition))return Brush->Get();
    if(!PendingIcons.Contains(Definition))PendingIcons.Add(Definition);
    return FCoreStyle::Get().GetBrush("NoBrush");
}
void UColdSteelEnhancementWidget::ImportMaterialIcon(const FString& Definition)
{
    TSharedPtr<FSlateBrush> Brush;
    const auto Item=Profile()->CreateItem(Definition);FString File=Text(Item,TEXT("ue_icon"));
    if(File.IsEmpty())File=TEXT("Icons/")+Definition+TEXT(".png");
    if(!File.IsEmpty())if(auto* Texture=ColdSteelWorkbenchTheme::LoadIcon(this,File))
    {
        Brush=MakeShared<FSlateBrush>();Brush->SetResourceObject(Texture);
        Brush->ImageSize=FVector2D(Texture->GetSizeX(),Texture->GetSizeY());Brush->DrawAs=ESlateBrushDrawType::Image;
        MaterialTextures.Add(Definition,Texture);
    }
    if(!Brush)Brush=MakeShared<FSlateBrush>(); // 缺图/坏图缓存为空画刷，与图鉴口径一致不再重试
    MaterialBrushes.Add(Definition,Brush);
    const bool bReady=Brush->DrawAs==ESlateBrushDrawType::Image;
    if(auto* Entries=PendingIconImages.Find(Definition))
        for(auto& Entry:*Entries)if(auto Image=Entry.Pin()){Image->SetImage(Brush.Get());Image->SetVisibility(bReady?EVisibility::HitTestInvisible:EVisibility::Collapsed);}
    if(auto* Tiles=PendingIconTiles.Find(Definition))
        for(auto& Entry:*Tiles)if(auto Tile=Entry.Pin())Tile->SetVisibility(bReady?EVisibility::Collapsed:EVisibility::HitTestInvisible);
    PendingIconImages.Remove(Definition);PendingIconTiles.Remove(Definition);
    if(auto* Drag=ActiveBenchDrag.Get();Drag&&Drag->Item.Definition==Definition)RefreshBenchDragVisual();
}
UColdSteelEnhancementSystem* UColdSteelEnhancementWidget::System()const{return GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>();}
UColdSteelStatusModel* UColdSteelEnhancementWidget::Profile()const{return GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();}

void UColdSteelEnhancementWidget::NativeConstruct()
{
    Super::NativeConstruct();
    if(!ProfileHandle.IsValid())ProfileHandle=Profile()->OnChanged.AddUObject(this,&ThisClass::Refresh);
    if(!IconHandle.IsValid())IconHandle=GetGameInstance()->GetSubsystem<UColdSteelWeaponIcons>()->OnReady.AddUObject(this,&ThisClass::OnWeaponIconReady);
    if(!NetworkHandle.IsValid())NetworkHandle=System()->OnNetworkResult.AddUObject(this,&ThisClass::OnNetworkResult);
    Refresh();
}
void UColdSteelEnhancementWidget::NativeDestruct()
{
    bClosing=true;++BackgroundRequest;PressedBenchItem={};PlacementRequestId.Reset();
    if(auto* Drag=ActiveBenchDrag.Get())Drag->ReleaseVisual();ActiveBenchDrag.Reset();
    if(WorldView.IsValid())WorldView->SetItemHovered(false);
    System()->OnNetworkResult.Remove(NetworkHandle);NetworkHandle.Reset();
    Profile()->OnChanged.Remove(ProfileHandle);ProfileHandle.Reset();
    GetGameInstance()->GetSubsystem<UColdSteelWeaponIcons>()->OnReady.Remove(IconHandle);IconHandle.Reset();
    if(WorkbenchPreview)WorkbenchPreview->CloseStandalonePreview();PreviewSurface.Reset();RitualSeal.Reset();
    Super::NativeDestruct();
}
void UColdSteelEnhancementWidget::NativeTick(const FGeometry& Geometry,float Delta)
{
    Super::NativeTick(Geometry,Delta);UpdateResponsiveLayout();
    if(bWorldMode&&(!WorldView.IsValid()||!WorldView->IsOpen()))
    {if(auto* PC=Cast<AFPSGAMEPlayerController>(GetOwningPlayer()))PC->CloseEnhancement();return;}
    if(!bWorldMode&&WorkbenchPreview)WorkbenchPreview->TickStandalonePreview(Delta,PreviewSurface);
    if(FlashOverlay&&FlashUntil>=0)
    {
        const double Remain=FlashUntil-FPlatformTime::Seconds();
        if(Remain<=0){FlashUntil=-1;FlashOverlay->SetVisibility(EVisibility::Collapsed);if(RitualSeal)RitualSeal->SetPulse(-1);}
        else
        {
            const float Progress=1.f-FMath::Clamp(float(Remain/.9),0.f,1.f);
            FlashOverlay->SetVisibility(EVisibility::HitTestInvisible);
            FlashOverlay->SetColorAndOpacity(FLinearColor(1,1,1,(1-Progress)*.45f));
            if(RitualSeal)RitualSeal->SetPulse(Progress);
        }
    }
    // 限时图标泵：每帧最多花 4ms 补目录小图，避免打开面板时被成批 PNG 解码卡住首帧。
    if(!PendingIcons.IsEmpty())
    {
        const double Until=FPlatformTime::Seconds()+.004;bool Imported=false;
        while(!PendingIcons.IsEmpty()&&FPlatformTime::Seconds()<Until)
        {
            const FString Definition=PendingIcons[0];PendingIcons.RemoveAt(0);
            ImportMaterialIcon(Definition);Imported=true;
            if(const auto* I=System()->BenchItem();I&&I->Definition==Definition&&(!WorkbenchPreview||!WorkbenchPreview->HasWorkbenchCapture()))
                if(auto* Brush=MaterialBrushes.Find(Definition))WeaponBrush=**Brush;
        }
        if(Imported)if(auto Slate=GetCachedWidget();Slate.IsValid())Slate->Invalidate(EInvalidateWidgetReason::Paint);
    }
}
void UColdSteelEnhancementWidget::OnWeaponIconReady(const FString& Recipe)
{
    if (!IsVisible()) return;
    auto* Icons = GetGameInstance()->GetSubsystem<UColdSteelWeaponIcons>();
    if(auto* Drag=ActiveBenchDrag.Get();Drag&&Icons->Key(Drag->Item)==Recipe)RefreshBenchDragVisual();
    for (const auto& Pair : ItemImages)
        if (const auto* Item = Profile()->FindItem(Pair.Key); Item && Icons->Supports(*Item) && Icons->Key(*Item) == Recipe)
        {
            const auto* Brush = Icons->Find(*Item);
            Pair.Value->SetImage(Brush ? Brush : MaterialIcon(Item->Definition));
        }
}
void UColdSteelEnhancementWidget::RefreshIcons()
{
    auto* Icons=GetGameInstance()->GetSubsystem<UColdSteelWeaponIcons>();
    for(const auto& Pair:ItemImages)if(const auto* Item=Profile()->FindItem(Pair.Key))
    {
        const auto* Brush=Icons->Supports(*Item)?Icons->Find(*Item):nullptr;Pair.Value->SetImage(Brush?Brush:MaterialIcon(Item->Definition));
    }
}
void UColdSteelEnhancementWidget::SelectItem(const FString& Id)
{
    if(System()->Pending())return;
    PressedBenchItem={};if(WorldView.IsValid())WorldView->SetItemHovered(false);
    const auto* Stored=System()->BenchItem();
    if(Stored&&!Id.IsEmpty()&&Stored->InstanceId==Id){Refresh();return;}
    bProcessingRequest=false;FlashUntil=-1;if(RitualSeal)RitualSeal->SetPulse(-1);if(FlashOverlay)FlashOverlay->SetVisibility(EVisibility::Collapsed);
    // Retain only this explicit transfer intent, not a generic profile refresh.
    PlacementRequestId=Id;
    bLastApplySucceeded=System()->Transfer(Id,Message);
    if(System()->Pending())bLastApplySucceeded=false;
    if(OverviewScroll)OverviewScroll->ScrollToStart();Refresh();
    if(!System()->Pending())
    {
        const FString PlacedId=MoveTemp(PlacementRequestId);PlacementRequestId.Reset();
        // Listen-server receipts may have already consumed this ID synchronously.
        if(bLastApplySucceeded&&!PlacedId.IsEmpty()&&WorldView.IsValid())WorldView->PlayPlacement(PlacedId);
    }
}
void UColdSteelEnhancementWidget::SelectTab(bool Enchant)
{
    if(System()->Pending())return;
    bEnchant=Enchant;Message.Empty();FlashUntil=-1;if(RitualSeal)RitualSeal->SetPulse(-1);if(FlashOverlay)FlashOverlay->SetVisibility(EVisibility::Collapsed);
    if(OptionScroll)OptionScroll->ScrollToStart();if(OverviewScroll)OverviewScroll->ScrollToStart();Refresh();
}
void UColdSteelEnhancementWidget::SelectScroll(const FString& Id){if(System()->Pending())return;ScrollId=Id;Message.Empty();Refresh();}
void UColdSteelEnhancementWidget::SetScrollFilter(int32 Filter)
{
    ScrollFilter=Filter;Message.Empty();
    if(OptionScroll)OptionScroll->ScrollToStart();Refresh();
}
bool UColdSteelEnhancementWidget::Confirm()
{
    const double Now=FPlatformTime::Seconds();if(Now-LastConfirm<.4)return false;LastConfirm=Now;
    if(System()->Pending())return false;
    if(bWorldMode&&(!WorldView.IsValid()||!WorldView->IsSessionValid()))return false;
    const auto Requested=Preview;bProcessingRequest=true;
    bLastApplySucceeded=System()->Apply(Requested,Message);
    if(System()->Pending()){bLastApplySucceeded=false;Message=TEXT("正在等待服务器处理…");Refresh();return true;}
    // A listen host completes RequestInventoryAction synchronously and its
    // receipt has already refreshed/flashed/played the ritual. Remote clients
    // complete later through the same receipt. Only standalone owns this path.
    if(GetWorld()->GetNetMode()!=NM_Standalone)
    {
        if(bProcessingRequest){bProcessingRequest=false;Refresh();}
        return bLastApplySucceeded;
    }
    bProcessingRequest=false;
    if(bLastApplySucceeded)
    {
        FlashUntil=Now+.9;
        if(Requested.ScrollId.IsEmpty())Message=FString::Printf(TEXT("强化完成  +%d → +%d"),int32(Number(Requested.Before,TEXT("enhanceLevel"))),int32(Number(Requested.After,TEXT("enhanceLevel"))));
        else if(const auto* Scroll=System()->Scroll(Requested.ScrollId))Message=TEXT("附魔完成 · ")+Scroll->Name;
    }
    Refresh();
    if(bLastApplySucceeded&&WorldView.IsValid())WorldView->PlayRitual(!Requested.ScrollId.IsEmpty());
    return bLastApplySucceeded;
}
FReply UColdSteelEnhancementWidget::NativeOnKeyDown(const FGeometry& G,const FKeyEvent& E)
{
    if(E.GetKey()==EKeys::Escape||E.GetKey()==EKeys::K){CastChecked<AFPSGAMEPlayerController>(GetOwningPlayer())->CloseEnhancement();return FReply::Handled();}
    return Super::NativeOnKeyDown(G,E);
}

void UColdSteelEnhancementWidget::Refresh()
{
    if(!Rail||!Inspector||!Options||!ProjectSummary||!Costs||GetVisibility()==ESlateVisibility::Collapsed)return;
    auto* P=Profile();auto* E=System();auto* G=GetGameInstance()->GetSubsystem<UGunsmithSystem>();
    auto* Icons=GetGameInstance()->GetSubsystem<UColdSteelWeaponIcons>();
    ItemImages.Reset();Rail->ClearChildren();Inspector->ClearChildren();Options->ClearChildren();ProjectSummary->ClearChildren();Costs->ClearChildren();
    // Only the authoritative escrow owns the displayed weapon. Never mirror a
    // still-equipped instance or optimistically switch before the save receipt.
    const auto* I=E->BenchItem();
    ItemId=I?I->InstanceId:FString();
    if(I&&bWorldMode){GetGameInstance()->GetSubsystem<UColdSteelWeaponIcons>()->Request(*I);MaterialIcon(I->Definition);}
    auto Image=[&](const FString& Definition,float Size,const FString& Mark=FString())->TSharedRef<SWidget>{
        const FSlateBrush* Brush=MaterialIcon(Definition);
        const bool bPending=!MaterialBrushes.Contains(Definition); // 缓存未命中=已入泵队列；解析为缺图的空画刷不再登记
        auto ItemImage=SNew(SImage).Image(Brush);
        auto Tile=SNew(SBorder).BorderImage(&RowBrush).HAlign(HAlign_Center).VAlign(VAlign_Center)
            [Label(Mark,Size>=48?20:12,ColdSteelUI::TextSecondary)];
        // 未就绪时亮字牌（金/空），泵导入完成后按 Definition 回填这一份图标。
        const bool HasImage=Brush&&Brush->DrawAs==ESlateBrushDrawType::Image;
        ItemImage->SetVisibility(HasImage?EVisibility::HitTestInvisible:EVisibility::Collapsed);
        Tile->SetVisibility(!HasImage&&!Mark.IsEmpty()?EVisibility::HitTestInvisible:EVisibility::Collapsed);
        if(bPending)
        {
            PendingIconImages.FindOrAdd(Definition).Add(ItemImage);
            if(!Mark.IsEmpty())PendingIconTiles.FindOrAdd(Definition).Add(Tile);
        }
        return SNew(SBox).WidthOverride(Size).HeightOverride(Size)
            [SNew(SOverlay)
                +SOverlay::Slot()[Tile]
                +SOverlay::Slot()[SNew(SScaleBox).Stretch(EStretch::ScaleToFit)[ItemImage]]];
    };
    int32 ItemCount=0,EligibleCount=0;
    if(!bWorldMode)for(const auto& Candidate:P->Items())if(E->Supports(Candidate))
    {
        ++EligibleCount;const FString Id=Candidate.InstanceId,Name=Text(Candidate,TEXT("name"));
        if(!EquipmentSearch.IsEmpty()&&!Name.Contains(EquipmentSearch,ESearchCase::IgnoreCase))continue;
        ++ItemCount;
        const FString VariantKey=G?UColdSteelWeaponIcons::CatalogVariantIcon(Candidate.Definition,G->Installed(Candidate)):FString();
        const FString FallbackKey=VariantKey.IsEmpty()?Candidate.Definition:VariantKey;
        const auto* Brush=MaterialIcon(FallbackKey);
        if(Icons->Supports(Candidate)){Icons->Request(Candidate);if(const auto* Live=Icons->Find(Candidate))Brush=Live;}
        auto ItemImage=SNew(SImage).Image(Brush);ItemImages.Add(Id,ItemImage);
        if(!MaterialBrushes.Contains(FallbackKey))PendingIconImages.FindOrAdd(FallbackKey).Add(ItemImage);
        const FString Location=Candidate.Place==1?TEXT("已装备"):TEXT("背包");
        Rail->AddSlot().AutoHeight().Padding(0,0,0,6)
            [SNew(SBox).MinDesiredHeight(76)[SNew(SButton).ButtonStyle(Id==ItemId?&SelectedStyle:&Normal).IsFocusable(false).ContentPadding(8)
                .ToolTip(ColdSteelToolTip::Make(FText::FromString(Name+TEXT(" · ")+Location))).OnClicked_Lambda([this,Id](){SelectItem(Id);return FReply::Handled();})
                [SNew(SHorizontalBox)
                    +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[SNew(SBox).WidthOverride(48).HeightOverride(48)[SNew(SScaleBox).Stretch(EStretch::ScaleToFit)[ItemImage]]]
                    +SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center).Padding(8,0,0,0)
                        [SNew(SVerticalBox)
                            +SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Text(FText::FromString(Name)).Font(ColdSteelWorkbenchTheme::WorkbenchFont(14.f,1.f,false,true))
                                .ColorAndOpacity(ColdSteelUI::TextPrimary).OverflowPolicy(ETextOverflowPolicy::Ellipsis)]
                            +SVerticalBox::Slot().AutoHeight().Padding(0,4,0,0)[Label(Location,12,ColdSteelUI::TextSecondary)]
                            +SVerticalBox::Slot().AutoHeight().Padding(0,4,0,0)[SNew(STextBlock)
                                .Text(FText::FromString(FString::Printf(TEXT("+%d"),int32(Number(Candidate,TEXT("enhanceLevel"))))))
                                .Font(GunsmithUI::NumberFont(12)).ColorAndOpacity(ColdSteelUI::CornerEnhanced)]]]]];
    }
    DirectoryCount->SetText(FText::FromString(FString::Printf(TEXT("%d / %d"),ItemCount,EligibleCount)));
    if(!ItemCount)Rail->AddSlot().AutoHeight()[Label(EligibleCount?TEXT("没有匹配的装备"):TEXT("暂无可加工装备"),14,ColdSteelUI::TextTertiary)];
    EnhanceControl->SetButtonStyle(bEnchant?&Normal:&SelectedStyle);EnchantControl->SetButtonStyle(bEnchant?&SelectedStyle:&Normal);
    CurrentCompare->SetButtonStyle(bCompareBase?&Normal:&SelectedStyle);BaseCompare->SetButtonStyle(bCompareBase?&SelectedStyle:&Normal);
    const auto* EnhPC=Cast<AFPSGAMEPlayerController>(GetOwningPlayer());
    const AActor* Station=EnhPC?EnhPC->GetEnhancementStation():nullptr;
    const bool bWarehouseScrolls=E->CanUseWarehouseScrolls(Station);
    TArray<const FColdSteelEnchantOption*> HeldScrolls;
    const auto MatchesFilter=[this](const FColdSteelEnchantOption& Option){return ScrollFilter==0||(ScrollFilter==1&&Option.Slot==TEXT("prefix"))||(ScrollFilter==2&&Option.Slot==TEXT("suffix"));};
    int32 AllHeldScrolls=0;
    if(bEnchant)for(const auto& Option:E->Scrolls())if(E->ScrollCount(Option.Item,Station)>0){++AllHeldScrolls;if(MatchesFilter(Option))HeldScrolls.Add(&Option);}
    ScrollFilters->SetVisibility(bEnchant?EVisibility::Visible:EVisibility::Collapsed);
    for(int32 N=0;N<3;++N)ScrollFilterControls[N]->SetButtonStyle(N==ScrollFilter?&SelectedStyle:&Normal);
    const int64 DustHave=bEnchant?P->CountMaterial(TEXT("magic_dust")):0;
    if(bEnchant)
    {
        const auto* Selected=E->Scroll(ScrollId);
        if(!I||!Selected||!MatchesFilter(*Selected)||E->ScrollCount(Selected->Item,Station)<=0||!E->CanEnchant(*I,*Selected))
        {
            ScrollId.Empty();
            if(I)for(const auto* Option:HeldScrolls)if(E->CanEnchant(*I,*Option)){ScrollId=Option->Id;break;}
        }
    }
    Preview=E->Quote(ItemId,bEnchant?(ScrollId.IsEmpty()?TEXT("__none"):ScrollId):TEXT(""),Station);
    const bool bCanEnchantItem=I&&E->CanEverEnchant(*I);
    const FString EmptyScrollReason=AllHeldScrolls?TEXT("此分类暂无附魔卷轴"):(bWarehouseScrolls?TEXT("背包与仓库中暂无附魔卷轴"):TEXT("背包中暂无附魔卷轴"));
    if(bEnchant&&I&&ScrollId.IsEmpty())Preview.Reason=!bCanEnchantItem?TEXT("该装备不支持词缀附魔"):(HeldScrolls.IsEmpty()?EmptyScrollReason:(bWarehouseScrolls?TEXT("持有卷轴与该装备不兼容"):TEXT("背包中的卷轴与该装备不兼容")));
    if(RitualSeal)RitualSeal->SetRitualState(bEnchant,Preview.Valid);
    const auto RitualTone=bEnchant?ColdSteelUI::CornerEnchanted:ColdSteelUI::CornerEnhanced;
    OperationBadge->SetText(FText::FromString(bEnchant?TEXT("符文铭刻 / 附魔"):TEXT("灵魂淬炼 / 强化")));
    OperationBadge->SetColorAndOpacity(RitualTone);
    LevelBadge->SetColorAndOpacity(ColdSteelUI::CornerEnhanced);
    if(bWorldMode){if(WorldView.IsValid())WorldView->SetItem(ItemId);}
    else if(I&&Icons->Supports(*I))WorkbenchPreview->SetStandaloneItem(*I);else WorkbenchPreview->CloseStandalonePreview();
    WeaponBrush=I?*MaterialIcon(I->Definition):*FCoreStyle::Get().GetBrush("NoBrush");
    ResetViewControl->SetEnabled(WorkbenchPreview->HasWorkbenchCapture());AimViewControl->SetEnabled(WorkbenchPreview->CanAimPreview());
    AimViewControl->SetVisibility(WorkbenchPreview->CanAimPreview()?EVisibility::Visible:EVisibility::Collapsed);
    const FString Title=I?Text(*I,TEXT("name")):TEXT("请选择装备");
    ItemTitle->SetText(FText::FromString(Title));ColdSteelToolTip::Set(*ItemTitle, FText::FromString(Title));
    ItemLevel->SetText(FText::FromString(I?TEXT("工作台暂存 · 已从背包／装备栏移出"):(bWorldMode?TEXT("右键背包或装备栏中的装备／采集工具放入，或拖至中央魔法阵"):TEXT("从左侧放入装备"))));
    const int32 CurrentEnhanceLv=I?FMath::Max(0,int32(Number(*I,TEXT("enhanceLevel")))):0;
    const int32 MaxEnhanceLv=I?E->MaxLevel(*I):0;
    const bool bEnchantOnly=I&&MaxEnhanceLv==0;
    const bool bEnhanceMaxed=I&&CurrentEnhanceLv>=MaxEnhanceLv;
    LevelBadge->SetText(FText::FromString(bEnchantOnly?TEXT("仅附魔"):I?FString::Printf(TEXT("+%d"),CurrentEnhanceLv):TEXT("")));
    LevelMax->SetText(FText::FromString(I&&!bEnchantOnly?FString::Printf(TEXT("/ %d"),MaxEnhanceLv):TEXT("")));
    SoulChip->SetText(FText::AsNumber(P->CountMaterial(TEXT("souls"))));
    StoneChip->SetText(FText::AsNumber(P->CountMaterial(TEXT("enhancement_stone"))));
    DustChip->SetText(FText::AsNumber(P->CountMaterial(TEXT("magic_dust"))));
    if(LevelTrackHost)LevelTrackHost->SetVisibility(I&&!bEnchantOnly?EVisibility::Visible:EVisibility::Collapsed);
    if(LevelTrack)
    {
        LevelTrack->ClearChildren();
        const bool bToolMat=I&&ColdSteelToolEnhance::Supports(*I);
        if(I)for(int32 N=0;N<MaxEnhanceLv;++N)
        {
            const FSlateBrush* SegBrush=N<CurrentEnhanceLv?&TrackDone:(!bEnchant&&N==CurrentEnhanceLv?&TrackNext:&TrackIdle);
            const TCHAR* StateTag=N<CurrentEnhanceLv?TEXT("已达成"):(N==CurrentEnhanceLv?TEXT("下一级"):TEXT("未达成"));
            const FString MatName=bToolMat?ColdSteelToolEnhance::LevelName(*I,N+1):FString();
            const FString SegTip=MatName.IsEmpty()
                ? FString::Printf(TEXT("+%d（%s）"),N+1,StateTag)
                : FString::Printf(TEXT("+%d · %s（%s）"),N+1,*MatName,StateTag);
            LevelTrack->AddSlot().FillWidth(1).Padding(0,0,N+1<MaxEnhanceLv?3:0,0)[SNew(SBox).HeightOverride(4)
                [SNew(SBorder).BorderImage(SegBrush).ToolTip(ColdSteelToolTip::Make(FText::FromString(SegTip)))]];
        }
    }
    if(ToolMaterialHost&&ToolMaterialTrack)
    {
        const bool bToolMat=I&&ColdSteelToolEnhance::Supports(*I);
        ToolMaterialHost->SetVisibility(bToolMat?EVisibility::Visible:EVisibility::Collapsed);
        if(bToolMat)
        {
            const FString CurMat=ColdSteelToolEnhance::LevelName(*I,CurrentEnhanceLv);
            const FString NextMat=bEnhanceMaxed?FString():ColdSteelToolEnhance::LevelName(*I,CurrentEnhanceLv+1);
            const FString TrackCaption=bEnhanceMaxed
                ? FString::Printf(TEXT("金属外观：%s（已达最高外观）"),*CurMat)
                : FString::Printf(TEXT("金属外观：%s  →  +%d 解锁「%s」"),*CurMat,CurrentEnhanceLv+1,*NextMat);
            ToolMaterialTrack->SetText(FText::FromString(TrackCaption));
            ToolMaterialTrack->SetColorAndOpacity(bEnhanceMaxed?ColdSteelUI::Success:ColdSteelUI::TextSecondary);
            const FString LadderTip=I->Definition==TEXT("tool_pickaxe")
                ? TEXT("强化阶梯：+0 石头 → +1 铁 → +2 铜 → +3 银 → +4 铂金 → +5 金（越级采高阶矿脉按跨档数逐步减半，魔晶矿全镐 100%）")
                : TEXT("强化阶梯：+0 石头 → +1 铁 → +2 铜 → +3 银 → +4 铂金 → +5 金（砍倒完整树木两段判定高级木芯：总掉率 0%→6%→9%→12%→15%→18%，逐级解锁并提升高阶权重）");
            ColdSteelToolTip::Set(*ToolMaterialTrack,FText::FromString(LadderTip));
        }
    }
    if(AffixRowHost)AffixRowHost->SetVisibility(bCanEnchantItem?EVisibility::Visible:EVisibility::Collapsed);
    if(AffixRow)
    {
        AffixRow->ClearChildren();
        if(bCanEnchantItem)
        {
            const TCHAR* Slots[]={TEXT("prefix"),TEXT("suffix")};const TCHAR* Names[]={TEXT("前缀"),TEXT("后缀")};
            for(int32 S=0;S<2;++S)
            {
                const FString Affix=E->Affix(*I,Slots[S]);
                AffixRow->AddSlot().FillWidth(1).Padding(S?4:0,0,S?0:4,0)
                    [SNew(SBorder).BorderImage(&RowBrush).Padding(7,5)[SNew(SHorizontalBox)
                        +SHorizontalBox::Slot().AutoWidth().Padding(0,0,8,0)[Label(Names[S],12,ColdSteelUI::TextTertiary)]
                        +SHorizontalBox::Slot().FillWidth(1)[Label(Affix.IsEmpty()?TEXT("未铭刻"):Affix,12,Affix.IsEmpty()?ColdSteelUI::TextTertiary:ColdSteelUI::CornerEnchanted)]]];
            }
        }
    }
    auto Summary=[&](const FString& Text,int32 Size=14,FLinearColor Tone=ColdSteelUI::TextSecondary){
        ProjectSummary->AddSlot().AutoHeight().Padding(0,0,0,6)[SNew(STextBlock).Text(FText::FromString(Text))
            .Font(ColdSteelWorkbenchTheme::WorkbenchFont(float(Size),1.f,false,Size>=15)).ColorAndOpacity(Tone).AutoWrapText(true)
            .ToolTip(ColdSteelToolTip::Make(FText::FromString(Text)))];
    };
    if(I)
    {
        const auto& After=Preview.After.InstanceId.IsEmpty()?*I:Preview.After;
        if(bEnchant)
        {
            if(const auto* Option=E->Scroll(ScrollId))
            {
                const FString SlotLabel=Option->Slot==TEXT("prefix")?TEXT("前缀"):TEXT("后缀"),Old=E->Affix(*I,*Option->Slot);
                Summary(TEXT("当前")+SlotLabel+TEXT("：")+(Old.IsEmpty()?TEXT("无"):Old));
                Summary(TEXT("附魔后：")+Option->Name,14,ColdSteelUI::CornerEnchanted);
                // 按「短标题｜标准说明」结构化分段展示，与物品浮窗 100% 同源同构
                if(Option->Description.Contains(TEXT("｜")))
                {
                    FString Remaining=Option->Description;
                    while(!Remaining.IsEmpty())
                    {
                        int32 PipePos=Remaining.Find(TEXT("｜"));
                        if(PipePos==INDEX_NONE){Summary(Remaining.TrimStartAndEnd(),12,ColdSteelUI::TextSecondary);break;}
                        int32 TitleStart=PipePos;
                        while(TitleStart>0&&Remaining[TitleStart-1]!=TEXT(' ')&&Remaining[TitleStart-1]!=TEXT('。')&&Remaining[TitleStart-1]!=TEXT('\n'))--TitleStart;
                        if(TitleStart>0){const FString Lead=Remaining.Left(TitleStart).TrimStartAndEnd();if(!Lead.IsEmpty())Summary(Lead,12,ColdSteelUI::TextSecondary);Remaining=Remaining.Mid(TitleStart);PipePos-=TitleStart;}
                        int32 NextPipe=Remaining.Find(TEXT("｜"),ESearchCase::CaseSensitive,ESearchDir::FromStart,PipePos+1);
                        FString Clause;
                        if(NextPipe==INDEX_NONE){Clause=Remaining.TrimStartAndEnd();Remaining.Empty();}
                        else{int32 Cut=NextPipe;while(Cut>PipePos+1&&Remaining[Cut-1]!=TEXT(' ')&&Remaining[Cut-1]!=TEXT('。')&&Remaining[Cut-1]!=TEXT('\n'))--Cut;Clause=Remaining.Left(Cut).TrimStartAndEnd();Remaining=Remaining.Mid(Cut).TrimStartAndEnd();}
                        FString CTitle,CBody;
                        if(ColdSteelGunsmithText::SplitSpecialEffect(Clause,CTitle,CBody))
                        {
                            Summary(TEXT("◆ ")+CTitle,12,ColdSteelUI::Success);
                            Summary(CBody,12,ColdSteelUI::TextSecondary);
                        }
                        else Summary(Clause,12,ColdSteelUI::TextSecondary);
                    }
                }
                else Summary(Option->Description,12,ColdSteelUI::TextSecondary);
                // 仅补充依赖当前武器/角色实时算出的实战数值（不重复复述上方静态规则）
                const double TurboStart=E->Effect(After,TEXT("turboRampStartMul")),TurboPeak=E->Effect(After,TEXT("turboRampPeakMul")),TurboSeconds=E->Effect(After,TEXT("turboRampSeconds"));
                if(TurboStart>0.&&TurboPeak>0.&&TurboSeconds>0.&&G->Weapon(I->Definition))
                {
                    const double BaseInterval=ColdSteelWeaponStats::Interval(I,P,G->CalculateItem(*I,G->Installed(*I)).Interval);
                    if(BaseInterval>0.)Summary(FString::Printf(TEXT("本枪实算：持续开火 %.1f s · 射速 %.0f → %.0f 发/分"),TurboSeconds,60./(BaseInterval*TurboStart),60./(BaseInterval*TurboPeak)),12,ColdSteelUI::Success);
                }
                const double ConvergenceScale=E->Effect(After,TEXT("convergenceDamageScale"));
                if(E->Effect(After,TEXT("convergenceShot"))>0.&&ConvergenceScale>0.&&G->Weapon(I->Definition))
                {
                    const auto Stats=G->CalculateItem(*I,G->Installed(*I));
                    const double PerShot=ColdSteelWeaponStats::DamageParts(*I,P,Stats).Total();
                    if(PerShot>0.&&Stats.Capacity>0)
                        Summary(FString::Printf(TEXT("本枪实算：打空 %d 发弹匣 · 合计 %.0f → 聚合 %.0f 伤害"),Stats.Capacity,PerShot*Stats.Capacity,PerShot*Stats.Capacity*ConvergenceScale),12,ColdSteelUI::Success);
                }
                const int32 ElectricFloor=int32(E->Effect(After,TEXT("electrifiedMinLevel")));
                if(E->Effect(After,TEXT("electrifiedMelee"))>0.&&ElectricFloor>0&&P)
                {
                    const int32 Lv=FMath::Max(ElectricFloor,P->LightningProgress().Level);
                    const auto Spell=P->LightningStats(Lv);
                    Summary(FString::Printf(TEXT("当前实算：闪电 Lv.%d · 伤害 %.0f · 逐跳衰减 %.0f%%"),Lv,Spell.Damage,Spell.ChainDecay*100.),12,ColdSteelUI::Success);
                }
                Summary(TEXT("同位置词缀替换，另一位置保留"),12,ColdSteelUI::TextTertiary);
            }
            else Summary(Preview.Reason);
        }
        else
        {
            if(bEnchantOnly)Summary(TEXT("该装备仅支持附魔，请切换到附魔页。"),14,ColdSteelUI::CornerEnchanted);
            else if(bEnhanceMaxed)
            {
                Summary(FString::Printf(TEXT("已达强化上限（+%d / %d）"),CurrentEnhanceLv,MaxEnhanceLv),16,ColdSteelUI::CornerEnhanced);
                if(ColdSteelToolEnhance::Supports(*I))
                {
                    const FString CurMat=ColdSteelToolEnhance::LevelName(*I,CurrentEnhanceLv);
                    if(!CurMat.IsEmpty())
                        Summary(FString::Printf(TEXT("当前金属外观：%s（最高档位）"),*CurMat),13,ColdSteelUI::Success);
                }
            }
            else
            {
                Summary(FString::Printf(TEXT("强化等级 +%d → +%d"),CurrentEnhanceLv,int32(Number(After,TEXT("enhanceLevel")))),16,ColdSteelUI::TextPrimary);
                if(ColdSteelToolEnhance::Supports(*I))
                {
                    const FString OldMat=ColdSteelToolEnhance::LevelName(*I);
                    const FString NewMat=ColdSteelToolEnhance::LevelName(After);
                    if(!OldMat.IsEmpty()&&!NewMat.IsEmpty()&&OldMat!=NewMat)
                        Summary(FString::Printf(TEXT("金属外观：%s → %s"),*OldMat,*NewMat),13,ColdSteelUI::Success);
                }
                Summary(TEXT("确认后消耗材料并保存"),12,ColdSteelUI::TextTertiary);
            }
        }
        BuildStatComparison(*I,After);
    }
    else
    {
        Summary(TEXT("请选择一件可加工装备"));
        Inspector->AddSlot().AutoHeight().Padding(4,12)[Label(TEXT("选择后显示当前与加工后的属性"),14,ColdSteelUI::TextTertiary)];
    }

    for(const auto& Cost:Preview.Costs)
    {
        const bool Enough=Cost.Have>=Cost.Need;
        const FString Holding=Enough?FString::Printf(TEXT("库存 %lld"),Cost.Have):
            FString::Printf(TEXT("库存 %lld · 缺 %lld"),Cost.Have,Cost.Need-Cost.Have);
        Costs->AddSlot().AutoHeight().Padding(0,3)[SNew(SHorizontalBox)
            +SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
                [Label(Cost.Name+FString::Printf(TEXT(" × %lld"),Cost.Need),14,ColdSteelUI::TextPrimary)]
            +SHorizontalBox::Slot().AutoWidth().Padding(8,0,0,0).VAlign(VAlign_Center)
                [Label(Holding,12,Enough?ColdSteelUI::TextTertiary:ColdSteelUI::Danger,true)]];
    }
    if(Preview.Costs.IsEmpty())Costs->AddSlot().AutoHeight()
        [Label(I?Preview.Reason:TEXT("放入装备后显示所需材料"),12,ColdSteelUI::TextTertiary)];

    if(bEnchant)
    {
        for(const auto* Held:HeldScrolls)
        {
            const auto& Option=*Held;
            const FString Id=Option.Id;const bool Compatible=I&&E->CanEnchant(*I,Option);
            const bool Applied=I&&E->Affix(*I,*Option.Slot)==Option.Name,Selected=Id==ScrollId;
            const int64 Have=E->ScrollCount(Option.Item,Station);
            const TCHAR* ScrollSourceLabel=bWarehouseScrolls?TEXT("持有"):TEXT("背包");
            const FString State=!Compatible?TEXT("不兼容"):Applied?TEXT("已铭刻"):DustHave<Option.Dust?TEXT("粉尘不足"):Selected?TEXT("已选 · 待铭刻"):TEXT("可选择");
            const FString Hint=Option.Name+TEXT("\n")+Option.Description+FString::Printf(TEXT("\n卷轴需要 1 / %s %lld\n魔法粉尘需要 %lld\n%s"),bWarehouseScrolls?TEXT("背包+仓库持有"):TEXT("背包持有"),Have,Option.Dust,*State);
            Options->AddSlot().AutoWidth().Padding(0,0,10,0)[SNew(SBox).WidthOverride(280).HeightOverride(154)
                [SNew(SButton).ButtonStyle(Selected?&SelectedStyle:&Normal).IsFocusable(false).ContentPadding(12).IsEnabled(Compatible)
                    .ToolTip(ColdSteelToolTip::Make(FText::FromString(Hint))).OnClicked_Lambda([this,Id](){SelectScroll(Id);return FReply::Handled();})
                    [SNew(SVerticalBox)
                        +SVerticalBox::Slot().AutoHeight()[SNew(SHorizontalBox)
                            +SHorizontalBox::Slot().AutoWidth().Padding(0,0,10,0)[Image(Option.Item,48)]
                            +SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[SNew(SVerticalBox)
                                +SVerticalBox::Slot().AutoHeight()[SNew(STextBlock).Text(FText::FromString(Option.Name)).Font(ColdSteelWorkbenchTheme::WorkbenchFont(14.f,1.f,false,true))
                                    .ColorAndOpacity(ColdSteelUI::TextPrimary).OverflowPolicy(ETextOverflowPolicy::Ellipsis)]
                                +SVerticalBox::Slot().AutoHeight().Padding(0,4,0,0)[Label(Option.Slot==TEXT("prefix")?TEXT("前缀卷轴"):TEXT("后缀卷轴"),12,ColdSteelUI::TextTertiary)]]]
                        +SVerticalBox::Slot().AutoHeight().Padding(0,6,0,0)[SNew(SBox).HeightOverride(44).Clipping(EWidgetClipping::ClipToBounds)
                            [SNew(STextBlock).Text(FText::FromString(Option.Description)).Font(GunsmithUI::TextFont(14))
                                .ColorAndOpacity(ColdSteelUI::TextSecondary).AutoWrapText(true).ToolTip(ColdSteelToolTip::Make(FText::FromString(Option.Description)))]]
                        +SVerticalBox::Slot().FillHeight(1).VAlign(VAlign_Bottom)[SNew(SHorizontalBox)
                            +SHorizontalBox::Slot().FillWidth(1)[Label(State,12,Selected?ColdSteelUI::Accent:ColdSteelUI::TextTertiary)]
                            +SHorizontalBox::Slot().AutoWidth().Padding(0,0,6,0)[Label(TEXT("尘"),12,ColdSteelUI::TextTertiary)]
                            +SHorizontalBox::Slot().AutoWidth().Padding(0,0,10,0)[Label(FString::Printf(TEXT("%lld"),Option.Dust),12,DustHave>=Option.Dust?ColdSteelUI::TextSecondary:ColdSteelUI::Warning,true)]
                            +SHorizontalBox::Slot().AutoWidth().Padding(0,0,6,0)[Label(ScrollSourceLabel,12,ColdSteelUI::TextTertiary)]
                            +SHorizontalBox::Slot().AutoWidth()[Label(FString::Printf(TEXT("%lld"),Have),12,Have?ColdSteelUI::TextSecondary:ColdSteelUI::Warning,true)]]]]];
        }
    }
    if(bEnchant&&HeldScrolls.IsEmpty())
        Options->AddSlot().AutoWidth()[SNew(SBox).WidthOverride(280).HeightOverride(154)
            [SNew(SBorder).BorderImage(&RowBrush).Padding(16).VAlign(VAlign_Center)
                [Label(EmptyScrollReason,14,ColdSteelUI::TextSecondary)]]];

    const FString ConfirmLabel=bEnchant?TEXT("确认附魔"):bEnchantOnly?TEXT("仅限附魔"):(bEnhanceMaxed?TEXT("已满级"):(I&&Preview.Valid?FString::Printf(TEXT("强化至 +%d"),int32(Number(Preview.After,TEXT("enhanceLevel")))):TEXT("确认强化")));
    ConfirmText->SetText(FText::FromString(ConfirmLabel));ColdSteelToolTip::Set(*ConfirmControl, FText::FromString(ConfirmLabel+TEXT(" · ")+Preview.Reason));ConfirmControl->SetEnabled(Preview.Valid&&!System()->Pending());
    Footer->SetText(FText::FromString(Message.IsEmpty()?Preview.Reason:Message));
    ColdSteelToolTip::Set(*Footer, FText::FromString(Message.IsEmpty()?Preview.Reason:Message));
    Footer->SetColorAndOpacity(Message.IsEmpty()?(Preview.Valid?ColdSteelUI::TextSecondary:ColdSteelUI::Warning):(bLastApplySucceeded?ColdSteelUI::Success:ColdSteelUI::Warning));
    FString Outcome=I?Preview.Reason:TEXT("放入装备，唤醒法阵");
    if(I&&!Preview.After.InstanceId.IsEmpty())
    {
        if(!bEnchant)Outcome=bEnchantOnly?TEXT("该装备仅支持附魔"):bEnhanceMaxed?TEXT("已达到强化上限"):FString::Printf(TEXT("淬炼预览  +%d → +%d"),CurrentEnhanceLv,int32(Number(Preview.After,TEXT("enhanceLevel"))));
        else if(const auto* Scroll=E->Scroll(ScrollId))Outcome=(Scroll->Slot==TEXT("prefix")?TEXT("前缀铭刻 · "):TEXT("后缀铭刻 · "))+Scroll->Name;
    }
    if(!Message.IsEmpty()&&(I||bLastApplySucceeded))Outcome=Message;
    OutcomeText->SetText(FText::FromString(Outcome));ColdSteelToolTip::Set(*OutcomeText, FText::FromString(Outcome));
    OutcomeText->SetColorAndOpacity(!Message.IsEmpty()&&bLastApplySucceeded?ColdSteelUI::Success:RitualTone);
    if(auto Slate=GetCachedWidget();Slate.IsValid())Slate->Invalidate(EInvalidateWidgetReason::Paint);
}
