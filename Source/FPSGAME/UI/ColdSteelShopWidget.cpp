#include "ColdSteelShopWidget.h"
#include "ColdSteelTextToolTip.h"
#include "SColdSteelHorseMarket.h"
#include "Components/NativeWidgetHost.h"
#include "ColdSteelHUDWidget.h"
#include "ColdSteelInventoryWidget.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelWorkbenchTheme.h"
#include "ColdSteelUIAudio.h"
#include "Blueprint/WidgetTree.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "Components/BackgroundBlur.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Components/EditableTextBox.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/ScrollBox.h"
#include "ColdSteelScrollBar.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Engine/GameInstance.h"
#include "String/LexFromString.h"
#include "Widgets/Layout/SDPIScaler.h"
using namespace ColdSteelInventory;

namespace
{
UTextBlock* ShopText(UWidgetTree* Tree,const FString& Caption,float Pixels=14,bool Bold=false)
{
    auto* T=Tree->ConstructWidget<UTextBlock>();T->SetText(FText::FromString(Caption));
    T->SetFont(ColdSteelWorkbenchTheme::WorkbenchFont(Pixels,1.f,false,Bold));T->SetColorAndOpacity(ColdSteelUI::TextPrimary);
    T->SetAutoWrapText(false);T->SetVisibility(ESlateVisibility::HitTestInvisible);return T;
}
void ShopSet(UTextBlock* Text,const FString& Value)
{const auto T=FText::FromString(Value);if(!Text->GetText().EqualTo(T))Text->SetText(T);}
UButton* ShopButton(UWidgetTree* Tree,const FString& Caption)
{
    auto* B=Tree->ConstructWidget<UButton>();ColdSteelWorkbenchTheme::DisableButtonFocus(B);B->SetStyle(ColdSteelUI::ButtonStyle());B->SetContent(ShopText(Tree,Caption,13.5f,true));
    Cast<UButtonSlot>(B->GetContent()->Slot)->SetPadding(FMargin(10,8));return B;
}
UBorder* ShopSurface(UWidgetTree* Tree)
{
    auto* B=Tree->ConstructWidget<UBorder>();B->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::Content,8,ColdSteelUI::Border,1));
    B->SetPadding(FMargin(12));return B;
}
UEditableTextBox* QuantityBox(UWidgetTree* Tree, FEditableTextBoxStyle& PersistentStyle)
{
    auto* Q=Tree->ConstructWidget<UEditableTextBox>();Q->SetText(FText::FromString(TEXT("1")));
    FEditableTextBoxStyle Edit=Q->GetWidgetStyle();Edit.SetFont(ColdSteelUI::NumberFont(10.5f));
    Edit.TextStyle.SetColorAndOpacity(ColdSteelUI::TextPrimary);Edit.SetBackgroundColor(FLinearColor::White);
    Edit.SetForegroundColor(ColdSteelUI::TextPrimary);Edit.SetFocusedForegroundColor(ColdSteelUI::TextPrimary);
    Edit.SetBackgroundImageNormal(ColdSteelUI::RoundedBrush(ColdSteelUI::Content,5,ColdSteelUI::Border,1));
    Edit.SetBackgroundImageHovered(ColdSteelUI::RoundedBrush(ColdSteelUI::Content,5,ColdSteelUI::HUDGold,1));
    Edit.SetBackgroundImageFocused(ColdSteelUI::RoundedBrush(ColdSteelUI::Content,5,ColdSteelUI::HUDGold,1));
    PersistentStyle=Edit;Q->SetWidgetStyle(PersistentStyle);Q->SetSelectAllTextWhenFocused(true);return Q;
}
int64 ReadQuantity(const UEditableTextBox* Box)
{
    int64 Count=0;const FString Input=Box->GetText().ToString().TrimStartAndEnd();
    if(Input.IsNumeric()&&!Input.Contains(TEXT(".")))LexTryParseString(Count,*Input);return Count;
}
}

void UColdSteelShopWidget::BuildHorseMarket(UVerticalBox* Body)
{
    HorseMarket=WidgetTree->ConstructWidget<UNativeWidgetHost>();
    auto* MarketSlot=Body->AddChildToVerticalBox(HorseMarket);
    MarketSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    MarketSlot->SetPadding(FMargin(8,8));
    HorseMarket->SetVisibility(ESlateVisibility::Collapsed);
}

void UColdSteelShopWidget::RefreshHorseMarket(const UColdSteelStatusModel& Status)
{
    auto Panel=StaticCastSharedPtr<SColdSteelHorseMarket>(HorseMarket->GetContent());
    if(!Panel)
    {
        SAssignNew(Panel,SColdSteelHorseMarket)
            .OnSelect(FSimpleDelegate::CreateWeakLambda(this,[this]{if(HUD)HUD->PlayButtonClick();}))
            .OnDetails(SColdSteelHorseMarket::FOpenHorse::CreateWeakLambda(this,[this](FGuid Id)
            {
                if(HUD)HUD->PlayButtonClick();
                if(HUD && Model && Model->IsStableShop())HUD->OpenMarketMountDetails(Id);
            }));
        HorseMarket->SetContent(Panel.ToSharedRef());
    }
    Panel->SetStock(Model->HorseOffers(),Status.ProfileView().MountRoster,Model->HorseMarketDay(),
                    Status.SoulBalance(),Model->IsTradePending());
}

void UColdSteelShopWidget::NativeOnInitialized()
{
    Super::NativeOnInitialized();SetIsFocusable(false);
    Model=GetGameInstance()->GetSubsystem<UColdSteelShopModel>();
    auto* Root=WidgetTree->ConstructWidget<UOverlay>();WidgetTree->RootWidget=Root;
    // Same one-pixel shell, 60px header and full-height drawer as the warehouse.
    auto* Shell=ShopSurface(WidgetTree);Shell->SetPadding(FMargin(1));
    Shell->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent,10,ColdSteelUI::Border,1));
    // UOverlaySlot defaults to Left/Top: without Fill the drawer collapses to
    // header/button desired size and both Fill grid rows receive zero height.
    auto* ShellSlot=Root->AddChildToOverlay(Shell);
    ShellSlot->SetHorizontalAlignment(HAlign_Fill);ShellSlot->SetVerticalAlignment(VAlign_Fill);
    Shell->SetHorizontalAlignment(HAlign_Fill);Shell->SetVerticalAlignment(VAlign_Fill);
    auto* Blur=WidgetTree->ConstructWidget<UBackgroundBlur>();Blur->SetBlurStrength(ColdSteelUI::GlassBlurStrength);
    Blur->SetOverrideAutoRadiusCalculation(true);Blur->SetBlurRadius(ColdSteelUI::GlassBlurRadius);Blur->SetCornerRadius(FVector4(10));
    Blur->SetLowQualityFallbackBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::GlassFallback,10));Shell->SetContent(Blur);
    auto* Surface=ShopSurface(WidgetTree);Surface->SetPadding(FMargin(0));
    Surface->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::GlassTint,ColdSteelUI::PanelRadius));Blur->SetContent(Surface);
    auto* Body=WidgetTree->ConstructWidget<UVerticalBox>();Surface->SetContent(Body);
    auto* HeaderSurface=ShopSurface(WidgetTree);HeaderSurface->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::HeaderTint,ColdSteelUI::PanelRadius));
    HeaderSurface->SetPadding(FMargin(18,12));Body->AddChildToVerticalBox(HeaderSurface);
    auto* HeaderSize=WidgetTree->ConstructWidget<USizeBox>();HeaderSize->SetHeightOverride(36);HeaderSurface->SetContent(HeaderSize);
    auto* Header=WidgetTree->ConstructWidget<UHorizontalBox>();HeaderSize->SetContent(Header);
    ShopTitle=ShopText(WidgetTree,TEXT("商店"),20,true);
    auto* TitleSlot=Header->AddChildToHorizontalBox(ShopTitle);
    TitleSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));TitleSlot->SetVerticalAlignment(VAlign_Center);
    Balance=ShopText(WidgetTree,TEXT(""),12,true);Balance->SetColorAndOpacity(ColdSteelUI::HUDGoldLight);
    auto* BalanceSlot=Header->AddChildToHorizontalBox(Balance);BalanceSlot->SetVerticalAlignment(VAlign_Center);BalanceSlot->SetPadding(FMargin(0,0,12,0));
    auto* CloseButton=ShopButton(WidgetTree,TEXT("关闭 · O"));CloseButton->OnClicked.AddDynamic(this,&ThisClass::Close);Header->AddChildToHorizontalBox(CloseButton);

    BuildHorseMarket(Body);
    auto AddSection=[&](bool Sale)
    {
        auto* Area=WidgetTree->ConstructWidget<UBorder>();Area->SetBrushColor(FLinearColor::Transparent);Area->SetPadding(FMargin(0));
        // Equal Fill weights keep the two spatial grids the same size.
        auto* AreaSlot=Body->AddChildToVerticalBox(Area);AreaSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
        AreaSlot->SetHorizontalAlignment(HAlign_Fill);AreaSlot->SetVerticalAlignment(VAlign_Fill);
        Area->SetHorizontalAlignment(HAlign_Fill);Area->SetVerticalAlignment(VAlign_Fill);
        auto* Section=WidgetTree->ConstructWidget<UVerticalBox>();Area->SetContent(Section);
        if(!Sale)
        {
            auto* CategoryBarSize=WidgetTree->ConstructWidget<USizeBox>();CategoryBarSize->SetHeightOverride(32.f);
            Section->AddChildToVerticalBox(CategoryBarSize)->SetPadding(FMargin(12,8,12,2));
            auto* CategoryBar=WidgetTree->ConstructWidget<UHorizontalBox>();CategoryBarSize->SetContent(CategoryBar);
            const TCHAR* CategoryTooltips[ColdSteelShopCatalog::CategoryCount]={
                TEXT("装备：武器、生产工具、防具饰品、魔法书与马具"),
                TEXT("设计图：通用特殊改造设计图及各类制作图纸"),
                TEXT("制造材料：强化材料、炼药原料、裁缝面料与厨房调料"),
                TEXT("消耗品：生命与魔力药水、餐食及饮品"),
                TEXT("其他：典籍手记及其他杂项商品")
            };
            BuyCategoryButtons.Reset(ColdSteelShopCatalog::CategoryCount);
            BuyCategoryLabels.Reset(ColdSteelShopCatalog::CategoryCount);
            for(int32 I=0;I<ColdSteelShopCatalog::CategoryCount;++I)
            {
                const auto Cat=static_cast<EColdSteelShopCategory>(I);
                auto* TabBtn=WidgetTree->ConstructWidget<UButton>();
                ColdSteelWorkbenchTheme::DisableButtonFocus(TabBtn);
                auto* TabLabel=ShopText(WidgetTree,ColdSteelShopCatalog::CategoryLabel(Cat),12.f,true);
                TabLabel->SetJustification(ETextJustify::Center);
                TabBtn->SetContent(TabLabel);
                if(auto* BtnSlot=Cast<UButtonSlot>(TabLabel->Slot))BtnSlot->SetPadding(FMargin(4,3));
                ColdSteelToolTip::Set(*TabBtn,FText::FromString(CategoryTooltips[I]));
                auto* TabSlot=CategoryBar->AddChildToHorizontalBox(TabBtn);
                TabSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
                TabSlot->SetHorizontalAlignment(HAlign_Fill);
                TabSlot->SetVerticalAlignment(VAlign_Fill);
                TabSlot->SetPadding(FMargin(I==0?0.f:3.f,0.f,I==ColdSteelShopCatalog::CategoryCount-1?0.f:3.f,0.f));
                BuyCategoryButtons.Add(TabBtn);
                BuyCategoryLabels.Add(TabLabel);
            }
            BuyCategoryButtons[0]->OnClicked.AddDynamic(this,&ThisClass::SelectCategoryEquipment);
            BuyCategoryButtons[1]->OnClicked.AddDynamic(this,&ThisClass::SelectCategoryBlueprint);
            BuyCategoryButtons[2]->OnClicked.AddDynamic(this,&ThisClass::SelectCategoryMaterial);
            BuyCategoryButtons[3]->OnClicked.AddDynamic(this,&ThisClass::SelectCategoryConsumable);
            BuyCategoryButtons[4]->OnClicked.AddDynamic(this,&ThisClass::SelectCategoryOther);
            RefreshCategoryTabs();
        }
        auto* Heading=WidgetTree->ConstructWidget<UHorizontalBox>();
        Section->AddChildToVerticalBox(Heading)->SetPadding(FMargin(12,6,12,6));
        auto* TitleText=ShopText(WidgetTree,Sale?TEXT("待售物品"):TEXT("购买物品"),16,true);
        if(Sale)SaleSectionTitle=TitleText;
        auto* Title=Heading->AddChildToHorizontalBox(TitleText);
        Title->SetSize(FSlateChildSize(ESlateSizeRule::Fill));Title->SetVerticalAlignment(VAlign_Center);
        auto* Previous=ShopButton(WidgetTree,TEXT("上一页"));Heading->AddChildToHorizontalBox(Previous);
        auto* PageText=ShopText(WidgetTree,TEXT("1 / 1"),12);PageText->SetJustification(ETextJustify::Center);
        auto* PageSize=WidgetTree->ConstructWidget<USizeBox>();PageSize->SetMinDesiredWidth(76);PageSize->SetContent(PageText);
        auto* PageSlot=Heading->AddChildToHorizontalBox(PageSize);PageSlot->SetVerticalAlignment(VAlign_Center);
        auto* Next=ShopButton(WidgetTree,TEXT("下一页"));Heading->AddChildToHorizontalBox(Next);
        auto* Grid=CreateWidget<UColdSteelShopGrid>(GetOwningPlayer());Grid->Configure(this,Sale);
        auto* GridSlot=Section->AddChildToVerticalBox(Grid);GridSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
        GridSlot->SetHorizontalAlignment(HAlign_Fill);GridSlot->SetVerticalAlignment(VAlign_Fill);
        auto* Actions=WidgetTree->ConstructWidget<UHorizontalBox>();Section->AddChildToVerticalBox(Actions)->SetPadding(FMargin(12,6,12,8));
        auto* Info=ShopText(WidgetTree,TEXT(""),12);Info->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
        auto* InfoSlot=Actions->AddChildToHorizontalBox(Info);InfoSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));InfoSlot->SetVerticalAlignment(VAlign_Center);
        auto* QuantityLabel=Actions->AddChildToHorizontalBox(ShopText(WidgetTree,TEXT("数量"),12));QuantityLabel->SetPadding(FMargin(6,0));QuantityLabel->SetVerticalAlignment(VAlign_Center);
        auto* Quantity=QuantityBox(WidgetTree, QuantityStyle);auto* QuantitySize=WidgetTree->ConstructWidget<USizeBox>();
        QuantitySize->SetWidthOverride(58);QuantitySize->SetHeightOverride(32);QuantitySize->SetContent(Quantity);
        Actions->AddChildToHorizontalBox(QuantitySize)->SetPadding(FMargin(0,0,8,0));
        auto* Action=ShopButton(WidgetTree,Sale?TEXT("移出"):TEXT("购买"));Actions->AddChildToHorizontalBox(Action);
        if(Sale)
        {
            SaleArea=Area;SaleGrid=Grid;SaleInfo=Info;SaleQuantity=Quantity;SaleAction=Action;
            SalePrevious=Previous;SaleNext=Next;SalePage=PageText;
            Previous->OnClicked.AddDynamic(this,&ThisClass::PreviousSalePage);Next->OnClicked.AddDynamic(this,&ThisClass::NextSalePage);
            Action->OnClicked.AddDynamic(this,&ThisClass::RemoveSelected);Quantity->OnTextCommitted.AddDynamic(this,&ThisClass::SaleQuantityCommitted);
        }
        else
        {
            BuyArea=Area;BuyGrid=Grid;BuyInfo=Info;BuyQuantity=Quantity;BuyAction=Action;
            BuyPrevious=Previous;BuyNext=Next;BuyPage=PageText;
            Previous->OnClicked.AddDynamic(this,&ThisClass::PreviousBuyPage);Next->OnClicked.AddDynamic(this,&ThisClass::NextBuyPage);
            Action->OnClicked.AddDynamic(this,&ThisClass::BuySelected);
        }
    };
    AddSection(false);
    auto* Divider=WidgetTree->ConstructWidget<UBorder>();Divider->SetBrushColor(ColdSteelUI::Border);Divider->SetPadding(FMargin(0));
    SaleDivider=WidgetTree->ConstructWidget<USizeBox>();SaleDivider->SetHeightOverride(1);SaleDivider->SetContent(Divider);
    Body->AddChildToVerticalBox(SaleDivider)->SetPadding(FMargin(12,0));
    AddSection(true);
    SaleFooter=WidgetTree->ConstructWidget<UHorizontalBox>();Body->AddChildToVerticalBox(SaleFooter)->SetPadding(FMargin(12,8,12,4));
    Total=ShopText(WidgetTree,TEXT(""),14,true);Total->SetColorAndOpacity(ColdSteelUI::HUDGoldLight);Total->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
    auto* TotalSlot=SaleFooter->AddChildToHorizontalBox(Total);TotalSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));TotalSlot->SetVerticalAlignment(VAlign_Center);
    auto* ClearButton=ShopButton(WidgetTree,TEXT("清空"));ClearButton->OnClicked.AddDynamic(this,&ThisClass::Clear);
    SaleFooter->AddChildToHorizontalBox(ClearButton)->SetPadding(FMargin(8,0));
    SellButton=ShopButton(WidgetTree,TEXT("确认出售…"));SellButton->OnClicked.AddDynamic(this,&ThisClass::RequestSell);SaleFooter->AddChildToHorizontalBox(SellButton);
    Message=ShopText(WidgetTree,TEXT(""),12);Message->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
    auto* MessageSize=WidgetTree->ConstructWidget<USizeBox>();MessageSize->SetHeightOverride(18);MessageSize->SetContent(Message);
    Body->AddChildToVerticalBox(MessageSize)->SetPadding(FMargin(12,0,12,8));

    Confirmation=WidgetTree->ConstructWidget<UBorder>();Confirmation->SetBrushColor(FLinearColor(0,0,0,.72f));Confirmation->SetPadding(FMargin(20));
    Confirmation->SetHorizontalAlignment(HAlign_Fill);Confirmation->SetVerticalAlignment(VAlign_Center);
    auto* ConfirmationSlot=Root->AddChildToOverlay(Confirmation);
    ConfirmationSlot->SetHorizontalAlignment(HAlign_Fill);ConfirmationSlot->SetVerticalAlignment(VAlign_Fill);
    Confirmation->SetVisibility(ESlateVisibility::Collapsed);
    ConfirmationCard=WidgetTree->ConstructWidget<USizeBox>();ConfirmationCard->SetHeightOverride(360);Confirmation->SetContent(ConfirmationCard);
    auto* ConfirmSurface=ShopSurface(WidgetTree);ConfirmSurface->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::GlassTint,10,ColdSteelUI::HUDGold,1));ConfirmationCard->SetContent(ConfirmSurface);
    auto* ConfirmBody=WidgetTree->ConstructWidget<UVerticalBox>();ConfirmSurface->SetContent(ConfirmBody);
    ConfirmBody->AddChildToVerticalBox(ShopText(WidgetTree,TEXT("确认出售这些物品？"),16,true));
    auto* ConfirmScroll=WidgetTree->ConstructWidget<UColdSteelScrollBox>();ConfirmScroll->SetAllowOverscroll(false);ColdSteelUI::ConfigureGoldScrollBox(ConfirmScroll,5.5f);
    ConfirmBody->AddChildToVerticalBox(ConfirmScroll)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    ConfirmationSummary=ShopText(WidgetTree,TEXT(""));ConfirmationSummary->SetAutoWrapText(true);ConfirmScroll->AddChild(ConfirmationSummary);
    ConfirmationTotal=ShopText(WidgetTree,TEXT(""),16,true);ConfirmationTotal->SetColorAndOpacity(ColdSteelUI::HUDGoldLight);
    ConfirmBody->AddChildToVerticalBox(ConfirmationTotal)->SetPadding(FMargin(0,14,0,14));
    auto* ConfirmActions=WidgetTree->ConstructWidget<UHorizontalBox>();ConfirmBody->AddChildToVerticalBox(ConfirmActions);
    CancelButton=ShopButton(WidgetTree,TEXT("返回修改"));CancelButton->OnClicked.AddDynamic(this,&ThisClass::CancelSell);
    auto* CancelSlot=ConfirmActions->AddChildToHorizontalBox(CancelButton);CancelSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));CancelSlot->SetPadding(FMargin(0,0,8,0));
    auto* Final=ShopButton(WidgetTree,TEXT("出售并获得灵魂"));Final->OnClicked.AddDynamic(this,&ThisClass::ConfirmSell);
    ConfirmActions->AddChildToHorizontalBox(Final)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
}
TSharedRef<SWidget> UColdSteelShopWidget::RebuildWidget()
{return SNew(SDPIScaler).DPIScale_Lambda([this]{return 1.f/FMath::Max(.1f,UWidgetLayoutLibrary::GetViewportScale(this));})[Super::RebuildWidget()];}
void UColdSteelShopWidget::Configure(UColdSteelHUDWidget* Owner){HUD=Owner;}
void UColdSteelShopWidget::NativeConstruct(){Super::NativeConstruct();if(Model&&!Changed.IsValid())Changed=Model->OnChanged.AddUObject(this,&ThisClass::Refresh);Refresh();}
void UColdSteelShopWidget::NativeDestruct(){if(Model&&Changed.IsValid())Model->OnChanged.Remove(Changed);Changed.Reset();Super::NativeDestruct();}
void UColdSteelShopWidget::ResetSession()
{
    CancelConfirmation();
    FString Title=TEXT("商店");
    if(Model->HasResidentMenu())Title=Model->MerchantName();
    else if(Model->IsArtisanShop())Title=Model->MerchantName()+TEXT("商店");
    ShopSet(ShopTitle,Title);
    if(SaleSectionTitle)ShopSet(SaleSectionTitle,Model->SaleSectionTitle());
    const bool bPurchaseOnly=Model->IsPurchaseOnly();
    if(auto Panel=StaticCastSharedPtr<SColdSteelHorseMarket>(HorseMarket->GetContent()))Panel->ResetSelection();
    const bool Stable=Model->IsStableShop();
    HorseMarket->SetVisibility(Stable?ESlateVisibility::SelfHitTestInvisible:ESlateVisibility::Collapsed);
    BuyArea->SetVisibility(Stable?ESlateVisibility::Collapsed:ESlateVisibility::SelfHitTestInvisible);
    SaleArea->SetVisibility(bPurchaseOnly?ESlateVisibility::Collapsed:ESlateVisibility::Visible);
    SaleDivider->SetVisibility(bPurchaseOnly?ESlateVisibility::Collapsed:ESlateVisibility::HitTestInvisible);
    SaleFooter->SetVisibility(bPurchaseOnly?ESlateVisibility::Collapsed:ESlateVisibility::SelfHitTestInvisible);
    BuyGrid->ResetPage();SaleGrid->ResetPage();
    ActiveBuyCategory=EColdSteelShopCategory::Equipment;
    bUserPickedBuyCategory=false;
    for(int32 I=0;I<ColdSteelShopCatalog::CategoryCount;++I)BuyCategoryCounts[I]=0;
    BuyQuantity->SetText(FText::FromString(TEXT("1")));
    Refresh();
}
void UColdSteelShopWidget::Refresh()
{
    if(!Model||!Model->IsOpen())return;
    const auto* Status=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    ShopSet(Balance,FString::Printf(TEXT("灵魂  %lld"),Status->SoulBalance()));
    if(Model->IsStableShop())
    {
        RefreshHorseMarket(*Status);
        ShopSet(Message,Model->ResultMessage());ColdSteelToolTip::Set(*Message, FText::FromString(Model->ResultMessage()));
        return;
    }
    for(int32 I=0;I<ColdSteelShopCatalog::CategoryCount;++I)BuyCategoryCounts[I]=0;
    for(const auto& Item:Model->Stock())
    {
        const int32 CatIdx=static_cast<int32>(ColdSteelShopCatalog::CategoryOf(Item));
        if(CatIdx>=0&&CatIdx<ColdSteelShopCatalog::CategoryCount)++BuyCategoryCounts[CatIdx];
    }
    if(!bUserPickedBuyCategory&&BuyCategoryCounts[static_cast<int32>(ActiveBuyCategory)]==0)
    {
        for(int32 I=0;I<ColdSteelShopCatalog::CategoryCount;++I)
        {
            if(BuyCategoryCounts[I]>0){ActiveBuyCategory=static_cast<EColdSteelShopCategory>(I);break;}
        }
    }
    RefreshCategoryTabs();
    TArray<FColdSteelShopSaleLine> Stock,Sale;
    for(const auto& Item:Model->Stock())
    {
        if(ColdSteelShopCatalog::CategoryOf(Item)==ActiveBuyCategory)
            Stock.Add({Item,1,Model->BuyPrice(Item.Definition)});
    }
    for(const auto& Selection:Model->Selection())if(const auto* Item=Status->FindItem(Selection.Id))Sale.Add({*Item,Selection.Count,Model->SellPrice(*Item)});
    BuyGrid->SetItems(Stock);SaleGrid->SetItems(Sale);
    FColdSteelShopQuote Quote;const bool Valid=Model->QuoteSale(Quote);
    const FString Income=FString::Printf(TEXT("预计获得  %lld 灵魂"),Valid?Quote.Total:0);
    ShopSet(Total,Income);ColdSteelToolTip::Set(*Total, FText::FromString(Income));SellButton->SetIsEnabled(Valid);
    ShopSet(Message,Model->ResultMessage());ColdSteelToolTip::Set(*Message, FText::FromString(Model->ResultMessage()));
}
FString UColdSteelShopWidget::BuyEmptyHint() const
{
    if(Model&&!Model->Stock().IsEmpty())
        return ColdSteelShopCatalog::CategoryEmptyHint(ActiveBuyCategory);
    return TEXT("暂无可购买的物品");
}
void UColdSteelShopWidget::RefreshCategoryTabs()
{
    constexpr float Radius=6.f;
    FButtonStyle ActiveStyle;
    ActiveStyle.SetNormal(ColdSteelUI::RoundedBrush(ColdSteelWorkbenchTheme::AccentGoldBg,Radius,ColdSteelUI::HUDGold,1.2f));
    ActiveStyle.SetHovered(ColdSteelUI::RoundedBrush(ColdSteelUI::Gray(66,232),Radius,ColdSteelUI::HUDGoldLight,1.2f));
    ActiveStyle.SetPressed(ColdSteelUI::RoundedBrush(ColdSteelUI::Gray(42,240),Radius,ColdSteelUI::HUDGold,1.2f));

    FButtonStyle IdleStyle;
    IdleStyle.SetNormal(ColdSteelUI::RoundedBrush(ColdSteelUI::Gray(30,190),Radius,ColdSteelUI::Border,1.f));
    IdleStyle.SetHovered(ColdSteelUI::RoundedBrush(ColdSteelUI::Gray(52,220),Radius,ColdSteelUI::TextPrimary,1.f));
    IdleStyle.SetPressed(ColdSteelUI::RoundedBrush(ColdSteelUI::Gray(22,225),Radius,ColdSteelUI::Border,1.f));

    FButtonStyle EmptyStyle;
    EmptyStyle.SetNormal(ColdSteelUI::RoundedBrush(ColdSteelUI::Gray(18,125),Radius,ColdSteelWorkbenchTheme::SubtleBorder,1.f));
    EmptyStyle.SetHovered(ColdSteelUI::RoundedBrush(ColdSteelUI::Gray(34,175),Radius,ColdSteelUI::Border,1.f));
    EmptyStyle.SetPressed(ColdSteelUI::RoundedBrush(ColdSteelUI::Gray(16,195),Radius,ColdSteelWorkbenchTheme::SubtleBorder,1.f));

    for(int32 I=0;I<BuyCategoryButtons.Num();++I)
    {
        auto* Btn=BuyCategoryButtons[I].Get();
        auto* Lbl=BuyCategoryLabels.IsValidIndex(I)?BuyCategoryLabels[I].Get():nullptr;
        if(!Btn||!Lbl)continue;
        const auto Cat=static_cast<EColdSteelShopCategory>(I);
        const bool bActive=(Cat==ActiveBuyCategory);
        const int32 Count=BuyCategoryCounts[I];
        Btn->SetStyle(bActive?ActiveStyle:(Count>0?IdleStyle:EmptyStyle));
        const FString Caption=Count>0
            ?FString::Printf(TEXT("%s %d"),ColdSteelShopCatalog::CategoryLabel(Cat),Count)
            :FString(ColdSteelShopCatalog::CategoryLabel(Cat));
        ShopSet(Lbl,Caption);
        Lbl->SetColorAndOpacity(bActive?ColdSteelUI::HUDGoldLight:(Count>0?ColdSteelUI::TextPrimary:ColdSteelUI::TextSecondary));
    }
}
void UColdSteelShopWidget::SelectBuyCategory(EColdSteelShopCategory Category,bool bUserAction)
{
    if(IsConfirming())return;
    if(bUserAction)
    {
        bUserPickedBuyCategory=true;
    }
    if(ActiveBuyCategory!=Category)
    {
        ActiveBuyCategory=Category;
        if(HUD)HUD->HideItemTooltip(true,BuyGrid);
        if(BuyGrid)BuyGrid->ResetPage();
        if(BuyQuantity)BuyQuantity->SetText(FText::FromString(TEXT("1")));
    }
    Refresh();
}
void UColdSteelShopWidget::SelectCategoryEquipment(){SelectBuyCategory(EColdSteelShopCategory::Equipment,true);}
void UColdSteelShopWidget::SelectCategoryBlueprint(){SelectBuyCategory(EColdSteelShopCategory::Blueprint,true);}
void UColdSteelShopWidget::SelectCategoryMaterial(){SelectBuyCategory(EColdSteelShopCategory::Material,true);}
void UColdSteelShopWidget::SelectCategoryConsumable(){SelectBuyCategory(EColdSteelShopCategory::Consumable,true);}
void UColdSteelShopWidget::SelectCategoryOther(){SelectBuyCategory(EColdSteelShopCategory::Other,true);}
void UColdSteelShopWidget::GridChanged(bool Sale,bool ResetQuantity)
{
    auto* Grid=Sale?SaleGrid.Get():BuyGrid.Get();if(!Grid)return;
    auto* Info=Sale?SaleInfo.Get():BuyInfo.Get();auto* Quantity=Sale?SaleQuantity.Get():BuyQuantity.Get();
    auto* Action=Sale?SaleAction.Get():BuyAction.Get();
    FString Description;
    const auto* Line=Grid->SelectedLine(&Description);
    if(!Line)Description=Sale?(Model?Model->SaleInfoHint():FString(TEXT("拖入或右键背包物品加入待售"))):FString(TEXT("选择商品购买，右键购买 1 件"));
    ShopSet(Info,Description);Action->SetIsEnabled(Line!=nullptr);
    const bool bSingleBuy = !Sale && Line && Model && Model->SellsSingleItem(Line->Item);
    Quantity->SetIsEnabled(Line && (Sale || !bSingleBuy));
    if(ResetQuantity||bSingleBuy||(Sale&&!Quantity->HasKeyboardFocus()))Quantity->SetText(FText::FromString(FString::Printf(TEXT("%lld"),Line&&Sale?Line->Count:1)));
    ShopSet(Sale?SalePage.Get():BuyPage.Get(),FString::Printf(TEXT("%d / %d"),Grid->PageNumber(),Grid->PageCount()));
    (Sale?SalePrevious.Get():BuyPrevious.Get())->SetIsEnabled(Grid->PageNumber()>1);
    (Sale?SaleNext.Get():BuyNext.Get())->SetIsEnabled(Grid->PageNumber()<Grid->PageCount());
}
void UColdSteelShopWidget::ActivateGridItem(bool Sale){if(Sale)RemoveSelected();else BuySelected();}
void UColdSteelShopWidget::BuySelected()
{
    if(IsConfirming())return;const auto* Line=BuyGrid->SelectedLine();if(!Line)return;
    // Copy the key before Buy publishes OnChanged and repacks the grid.
    const FString StockItemId=Line->Item.InstanceId;
    const int64 Count=Model->SellsSingleItem(Line->Item)?1:ReadQuantity(BuyQuantity);
    Model->Buy(StockItemId,Count>=1&&Count<=99?int32(Count):0);
}
void UColdSteelShopWidget::RemoveSelected()
{
    if(IsConfirming())return;if(const auto* Line=SaleGrid->SelectedLine()){const FString Id=Line->Item.InstanceId;Model->RemoveFromSale(Id);}
}
void UColdSteelShopWidget::SaleQuantityCommitted(const FText&,ETextCommit::Type)
{
    if(IsConfirming())return;if(const auto* Line=SaleGrid->SelectedLine())
    {const FString Id=Line->Item.InstanceId;Model->SetSaleCount(Id,ReadQuantity(SaleQuantity));GridChanged(true,true);}
}
void UColdSteelShopWidget::PreviousBuyPage(){BuyGrid->TurnPage(-1);}
void UColdSteelShopWidget::NextBuyPage(){BuyGrid->TurnPage(1);}
void UColdSteelShopWidget::PreviousSalePage(){SaleGrid->TurnPage(-1);}
void UColdSteelShopWidget::NextSalePage(){SaleGrid->TurnPage(1);}
FReply UColdSteelShopWidget::NativeOnMouseWheel(const FGeometry& G,const FPointerEvent& E)
{
    if(IsConfirming())return FReply::Handled();
    if(Model && Model->IsStableShop())return Super::NativeOnMouseWheel(G,E);
    const int32 Direction=E.GetWheelDelta()>0?-1:E.GetWheelDelta()<0?1:0;
    if(BuyArea->GetCachedGeometry().IsUnderLocation(E.GetScreenSpacePosition())){BuyGrid->TurnPage(Direction,true);return FReply::Handled();}
    if(!Model->IsPurchaseOnly()&&SaleArea->GetCachedGeometry().IsUnderLocation(E.GetScreenSpacePosition())){SaleGrid->TurnPage(Direction,true);return FReply::Handled();}
    return Super::NativeOnMouseWheel(G,E);
}
void UColdSteelShopWidget::Close(){if(HUD&&HUD->IsShopOpen())HUD->ToggleShop();}
void UColdSteelShopWidget::Clear(){CancelConfirmation();Model->ClearSale();}
bool UColdSteelShopWidget::AddToSale(const FString& Id)
{
    if(IsConfirming()||!Model||Model->IsPurchaseOnly()||!Model->AddToSale(Id))return false;
    SaleGrid->SelectKey(Id,true);return true;
}
bool UColdSteelShopWidget::IsConfirming()const{return Confirmation&&Confirmation->GetVisibility()!=ESlateVisibility::Collapsed;}
bool UColdSteelShopWidget::ConfirmationContains(FVector2D P)const{return IsConfirming()&&ConfirmationCard->GetCachedGeometry().IsUnderLocation(P);}
void UColdSteelShopWidget::CancelConfirmation(){if(Confirmation)Confirmation->SetVisibility(ESlateVisibility::Collapsed);PendingQuote={};}
void UColdSteelShopWidget::CancelSell(){CancelConfirmation();}
void UColdSteelShopWidget::RequestSell()
{
    if(HUD)HUD->HideItemTooltip(true);if(!Model->QuoteSale(PendingQuote))return;
    FString Summary;
    for(const auto& Line:PendingQuote.Lines)Summary+=FString::Printf(TEXT("%s × %lld    %lld 灵魂\n"),*Text(Line.Item,TEXT("name")),Line.Count,Line.Count*Line.UnitPrice);
    ShopSet(ConfirmationSummary,Summary);ShopSet(ConfirmationTotal,FString::Printf(TEXT("合计获得  %lld 灵魂"),PendingQuote.Total));
    Confirmation->SetVisibility(ESlateVisibility::Visible);
}
void UColdSteelShopWidget::ConfirmSell(){const auto Quote=PendingQuote;CancelConfirmation();Model->ConfirmSale(Quote);}
bool UColdSteelShopWidget::HandleItemDrop(UColdSteelItemDrag* Drag,FVector2D Position)
{
    if(!Drag||!GetCachedGeometry().IsUnderLocation(Position))return false;
    const auto* Status=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if(!Model->IsPurchaseOnly()&&!IsConfirming()&&SaleArea->GetCachedGeometry().IsUnderLocation(Position)&&Drag->IsCurrent(Status)){ColdSteelUIAudio::Play(this,ColdSteelUIAudio::ECue::SlotDrop);AddToSale(Drag->ItemId);}
    return true; // Never let a drop over the shop fall through to world-drop.
}
bool UColdSteelShopWidget::NativeOnDragOver(const FGeometry&,const FDragDropEvent&,UDragDropOperation* Op){return Cast<UColdSteelItemDrag>(Op)!=nullptr;}
bool UColdSteelShopWidget::NativeOnDrop(const FGeometry&,const FDragDropEvent& E,UDragDropOperation* Op){return HandleItemDrop(Cast<UColdSteelItemDrag>(Op),E.GetScreenSpacePosition());}
