#include "ColdSteelGunAssemblyWidget.h"
#include "../Items/EquipmentPlans.h"
#include "ColdSteelTextToolTip.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "ColdSteelGunRecipeOptionWidget.h"
#include "DevelopmentItemPicker.h"
#include "ColdSteelForgeBoard.h"
#include "ColdSteelHUDWidget.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelWorkbenchTheme.h"
#include "ColdSteelUIAudio.h"
#include "ColdSteelCraftingResultStyle.h"
#include "ColdSteelItemTooltipData.h"
#include "../Weapons/GunsmithSystem.h"
#include "GunsmithUIStyle.h"
#include "../Building/GunAssemblySystem.h"
#include "../Building/CraftingSystem.h"
#include "../Building/VoxelBuildWorld.h"
#include "Engine/GameInstance.h"
#include "Engine/Texture2D.h"
#include "Blueprint/WidgetTree.h"
#include "Components/BackgroundBlur.h"
#include "Components/Border.h"
#include "Components/BorderSlot.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Components/GridPanel.h"
#include "Components/GridSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/ProgressBar.h"
#include "Components/ScrollBox.h"
#include "ColdSteelScrollBar.h"
#include "Components/SizeBox.h"
#include "Components/SizeBoxSlot.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/WidgetSwitcher.h"
#include "Components/WrapBox.h"
#include "ImageUtils.h"
#include "Misc/Paths.h"
#include "Styling/SlateTypes.h"


namespace ColdSteelAssemblyPresentation
{
void SetText(UTextBlock* Widget,const FString& Value)
{if(Widget&&Widget->GetText().ToString()!=Value)Widget->SetText(FText::FromString(Value));}
using ColdSteelCraftingResultStyle::SetBonus;
using ColdSteelCraftingResultStyle::ScoreColor;
}
void UColdSteelGunChipProxy::Clicked()
{
    if(auto* Owner=Panel.Get())Owner->HandleMetalChipClicked(Index);
}
void UColdSteelGunAssemblyWidget::OpenStation()
{
    SeenPlanRevision=INDEX_NONE;
    Notice.Reset();AmmoNotice.Reset();bMaterialsDirty=true;bAmmoDirty=true;SelectedRecipe=System->Recipe().Id;
    if(System->Job().bFinished)
    {
        bAmmoPage=false;ManufacturingPages->SetActiveWidgetIndex(1);ManufacturingActions->SetActiveWidgetIndex(1);
        Scroll->ScrollToStart();UpdateManufacturingNavigation();
    }
    if(!bAmmoPage)LoadMold();Refresh();
}
bool UColdSteelGunAssemblyWidget::CanInteract() const
{return bInputReady&&Model&&!Model->IsCampfireInventoryPending();}
void UColdSteelGunAssemblyWidget::SetInputReady(bool bReady)
{
    if(bInputReady==bReady)return;
    bInputReady=bReady;bAmmoDirty=true;
    if(!bReady){RecipeChoice->CloseMenu();AmmoChoice->CloseMenu();}
    AmmoPageButton->SetIsEnabled(bReady);GunPageButton->SetIsEnabled(bReady);Refresh();
}
void UColdSteelGunAssemblyWidget::LoadMold()
{
    if(!System||!Model)return;
    const FString Icon=ColdSteelInventory::Text(Model->CreateItem(System->Recipe().Output),TEXT("ue_icon"));
    if(Icon==LoadedMold)return;LoadedMold=Icon;
    MoldTexture=ColdSteelWorkbenchTheme::LoadIcon(this,Icon);
    if(Board)Board->Configure(nullptr,MoldTexture);
}
void UColdSteelGunAssemblyWidget::Refresh()
{
    using ColdSteelAssemblyPresentation::SetText;
    const bool Pending=Model&&Model->IsCampfireInventoryPending();
    if(Pending!=bTransactionPending)
    {
        bTransactionPending=Pending;bMaterialsDirty=bAmmoDirty=true;
        if(Pending){RecipeChoice->CloseMenu();AmmoChoice->CloseMenu();}
    }
    AmmoPageButton->SetIsEnabled(CanInteract());GunPageButton->SetIsEnabled(CanInteract());
    if(bAmmoPage){RefreshAmmoCard();return;}
    if(!System||!Model||!ActionButton)return;
    const int32 PlanRevision=EquipmentPlans::PickerRevision(Model);
    if(SeenPlanRevision!=PlanRevision)
    {
        SeenPlanRevision=PlanRevision;
        TArray<FColdSteelCatalogEntry> RecipeOptions;
        for(const auto& Recipe:System->Catalog())
        {
            if(!EquipmentPlans::Knows(Model,Recipe.Id))continue;
            const auto Item=Model->CreateItem(Recipe.Output);FColdSteelCatalogEntry Entry;
            Entry.Definition=Recipe.Id.ToString();Entry.Name=ColdSteelInventory::Text(Item,TEXT("name"));
            Entry.Group=ColdSteelInventory::Text(Item,TEXT("weaponTypeTag"));if(Entry.Group.IsEmpty())Entry.Group=TEXT("其他枪械");
            // Keep the three learned cards in the same group and order as the folio.
            if(Entry.Group.Contains(TEXT("狙击")))Entry.Group=TEXT("狙击步枪");
            Entry.GroupOrder=Entry.Group==TEXT("手枪")?0:Entry.Group==TEXT("左轮手枪")?1:Entry.Group==TEXT("突击步枪")?2:
                Entry.Group==TEXT("霰弹枪")?3:Entry.Group==TEXT("狙击步枪")?4:Entry.Group==TEXT("轻机枪")?5:6;
            RecipeOptions.Add(MoveTemp(Entry));
        }
        RecipeOptions.StableSort([](const auto& A,const auto& B){return A.GroupOrder==B.GroupOrder?A.Group<B.Group:A.GroupOrder<B.GroupOrder;});
        VisiblePlans.Reset();
        for(const auto& Option:RecipeOptions)VisiblePlans.Add(FName(*Option.Definition));
        RecipeChoice->SetOptions(RecipeOptions,System->Recipe().Id.ToString(),true);
        bMaterialsDirty=true;
    }
    const auto& R=System->Recipe();const auto& J=System->Job();const bool Paid=!J.Id.IsEmpty();
    const bool Free=Paid?J.bMaterialsWaived:UDevelopmentTuningSubsystem::IsFreeCrafting(Model);
    if(SelectedRecipe!=R.Id)
    {
        const bool FirstLearned=SelectedRecipe.IsNone()&&!R.Id.IsNone()&&!Paid;
        SelectedRecipe=R.Id;bMaterialsDirty=true;LoadMold();
        if(FirstLearned&&HUD)HUD->SelectGunAssemblyRecipe(R.Id);
    }
    if(bMaterialsDirty)
    {
        bMaterialsDirty=false;RefreshProductPreview();
        const int32 Index=VisiblePlans.IndexOfByKey(R.Id);
        RecipeChoice->SetSelectedOption(R.Id.ToString());
        const int32 MetalIndex=System->Metals().IndexOfByPredicate([this](const auto& M){return M.Item==System->Metal();});
        if(MetalChoice->GetSelectedIndex()!=MetalIndex)MetalChoice->SetSelectedIndex(MetalIndex);
        SetText(RecipeTitle,Paid?System->ProductName():R.Id.IsNone()?FString(EquipmentPlans::NoneKnown):FString::Printf(TEXT("%d / %d · %s"),Index+1,VisiblePlans.Num(),*System->ProductName()));
        TArray<FColdSteelCraftingInput> Inputs;if(!Paid)System->InputsFor(Inputs);
        if(Paid){Inputs.Reset();TMap<FString,int64> PaidMaterials;System->GetPaidMaterials(PaidMaterials);for(const auto& Pair:PaidMaterials)Inputs.Add({Pair.Key,Pair.Value});Inputs.Sort([](const auto& A,const auto& B){return A.Item<B.Item;});}
        const bool bInTown=ColdSteelWorkbenchTheme::IsInTownSupply(this);
        if(SupplyPill&&SupplyPillLabel)
        {
            ColdSteelWorkbenchTheme::UpdateSupplyPill(SupplyPill,SupplyPillLabel,bInTown,FMath::Max(.1f,Scale));
        }
        EnsureMaterialRows(Inputs.Num());
        SetText(Materials,Free?TEXT("免材料制作"):Paid?TEXT("本轮已投入材料"):TEXT("所需材料"));
        SetText(MaterialQuantityHeader.Get(),Paid?TEXT("已投入"):Free?TEXT("库存 / 本次消耗"):TEXT("库存 / 需要"));
        SetText(MaterialSource.Get(),Free?TEXT("本轮不扣材料 · 免费工件废弃不返料"):Paid?TEXT("本工件材料已支付 · 继续操作不重复扣除"):ColdSteelWorkbenchTheme::MaterialSourceCaption(bInTown));
        for(int32 I=0;I<MaterialRows.Num();++I)
        {
            auto& Row=MaterialRows[I];const bool Visible=Inputs.IsValidIndex(I);
            for(UWidget* W:{static_cast<UWidget*>(Row.Name.Get()),static_cast<UWidget*>(Row.Amount.Get()),static_cast<UWidget*>(Row.State.Get())})W->SetVisibility(Visible?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
            if(!Visible)continue;
            const auto& Cost=Inputs[I];const int64 Owned=Paid?Cost.Count:Model->CountMaterial(Cost.Item);
            SetText(Row.Name.Get(),ColdSteelInventory::Text(Model->CreateItem(Cost.Item),TEXT("name")));
            SetText(Row.Owned.Get(),FString::Printf(TEXT("%lld"),Owned));SetText(Row.Required.Get(),FString::Printf(TEXT("%lld"),Free?int64(0):Cost.Count));
            Row.Owned->SetColorAndOpacity(Free||Owned>=Cost.Count?ColdSteelUI::Success:ColdSteelUI::Danger);
            Row.Separator->SetVisibility(Paid?ESlateVisibility::Collapsed:ESlateVisibility::HitTestInvisible);
            Row.Required->SetVisibility(Paid?ESlateVisibility::Collapsed:ESlateVisibility::HitTestInvisible);
            SetText(Row.State.Get(),Free?TEXT("免消耗"):Paid?TEXT("已投入"):Owned>=Cost.Count?TEXT("充足"):TEXT("不足"));
        }
        TArray<FColdSteelCraftingInput> Refund;FString RefundReason;
        bCanDiscard=System->GetDiscardRefund(Refund,RefundReason);
        if(bCanDiscard&&RefundReason.IsEmpty())
        {
            TArray<FString> Returned;
            for(const auto& In:Refund)Returned.Add(FString::Printf(TEXT("%s × %lld"),*ColdSteelInventory::Text(Model->CreateItem(In.Item),TEXT("name")),In.Count));
            RefundReason=J.bMaterialsWaived?TEXT("本轮免材料制作 · 废弃不返料"):Returned.IsEmpty()?TEXT("废弃返还：无（各项材料折半不足 1 个）")
                :TEXT("废弃返还至背包：")+FString::Join(Returned,TEXT("、"));
        }
        SetText(RefundPreview,RefundReason);
    }
    const bool Active=HUD&&HUD->IsGunAssembly();
    RefundPreview->SetVisibility(Paid&&!Active?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
    const float Duration=Paid?J.CalibrationDuration:R.CalibrationDuration;
    const float CalibrationProgress=J.CalibrationVersion>=GunAssemblyCalibration::FirstRoundsVersion?J.CalibrationTime:J.CalibrationSeconds;
    SetText(Stage,J.bFinished?TEXT("交付成品 · ")+System->QualityName(J.Quality):!Paid?TEXT("准备组装"):System->Assembled()?TEXT("五组跟随校准"):TEXT("组件装配"));
    SetText(Stats,FString::Printf(TEXT("%d / %d    ·    %.1f / %.1f 秒    ·    "),System->InstalledCount(),Paid?J.PartCount:R.Parts.Num(),CalibrationProgress,Duration));
    SetText(ScoreValue,J.bFinished?FString::Printf(TEXT("%.0f 分"),J.Quality):TEXT("待完成"));
    const FLinearColor QualityColor=ColdSteelAssemblyPresentation::ScoreColor(J.Quality);
    Stage->SetColorAndOpacity(J.bFinished?QualityColor:ColdSteelUI::TextPrimary);
    ScoreValue->SetColorAndOpacity(J.bFinished?QualityColor:ColdSteelUI::TextTertiary);
    FString Parts;
    for(int32 I=0;I<R.Parts.Num();++I){if(!Parts.IsEmpty())Parts+=TEXT("   ·   ");Parts+=(System->Installed(I)?TEXT("✓ "):TEXT("○ "))+R.Parts[I].Name;}
    SetText(PartsLabel,Parts);
    StatLegend->SetVisibility(Paid?ESlateVisibility::Collapsed:ESlateVisibility::HitTestInvisible);
    BonusBreakdownRow->SetVisibility(Paid?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
    if(Paid)
    {
        const double Material=System->MaterialBonus(),Assembly=ColdSteelAssemblyQuality::SkillBonus(System->Score());
        ColdSteelAssemblyPresentation::SetBonus(DamageBonusValue,TEXT("伤害"),Material+Assembly);
        ColdSteelAssemblyPresentation::SetBonus(MaterialBonusValue,TEXT("材质"),Material);
        ColdSteelAssemblyPresentation::SetBonus(AssemblyBonusValue,TEXT("装配"),Assembly);
    }
    else SetText(StatLegend,FString::Printf(TEXT("材质保底 +%.2f%% → 满分伤害 +%.2f%%"),System->MaterialBonus()*100,(System->MaterialBonus()+ColdSteelAssemblyQuality::MaxSkillBonus)*100));
    if(MasteryBar)
    {
        const float Base01=0.72f;
        const float MatB=float(System->MaterialBonus());
        const float Floor01=Base01+FMath::Clamp(MatB/0.25f,0.f,1.f)*0.28f;
        const float Ceil01=J.bFinished
            ?(Base01+FMath::Clamp((MatB+float(ColdSteelAssemblyQuality::SkillBonus(System->Score())))/0.25f,0.f,1.f)*0.28f)
            :(Base01+FMath::Clamp((MatB+float(ColdSteelAssemblyQuality::MaxSkillBonus))/0.25f,0.f,1.f)*0.28f);
        MasteryBar->SetValues(Base01,Floor01,Ceil01,FMath::Max(.1f,Scale));
    }
    UpdateMetalChipStates();
    Timer->SetFillColorAndOpacity(J.bFinished?QualityColor:ColdSteelWorkbenchTheme::AccentSteelBlue);
    Timer->SetPercent(J.bFinished?1.f:Paid?(System->InstalledCount()+CalibrationProgress/FMath::Max(.01f,Duration))/FMath::Max(1,J.PartCount+1):0.f);
    FString Why;const bool Can=J.bFinished||(HUD&&HUD->CanStartGunAssembly(Why)&&(Paid?System->CanResume(Why):System->CanStart(Why)));
    ActionButton->SetIsEnabled(CanInteract()&&Can);
    ColdSteelWorkbenchTheme::SyncPrimaryButtonInk(ActionButton,ActionLabel);
    DiscardButton->SetIsEnabled(CanInteract()&&Paid&&!Active&&bCanDiscard);
    RecipeChoice->SetIsEnabled(CanInteract()&&!Paid&&VisiblePlans.Num()>1);
    MetalChoice->SetIsEnabled(CanInteract()&&!Paid&&System->Metals().Num()>1);
    SetText(DiscardLabel,J.bFinished?TEXT("废弃成品"):TEXT("取消工件"));
    SetText(ActionLabel,J.bFinished?TEXT("领取成品"):Paid?TEXT("继续组装"):Free?TEXT("免材料开始组装"):TEXT("投入材料并开始"));
    SetText(Status,Pending?TEXT("等待服务器确认…"):!Notice.IsEmpty()?Notice:!Can?Why:J.bFinished?(Free?TEXT("可领取成品或直接废弃；本轮免材料，废弃不返料。"):TEXT("领取成品，或废弃返还一半材料；背包需有足够空间。")):Paid?TEXT("离开保留工件与进度 · 可随时继续或取消"):Free?TEXT("免材料制作 · 完成组装与校准后领取 · 成品不附带弹药"):TEXT("每轮制作一把 · 成品不附带弹药"));
}
void UColdSteelGunAssemblyWidget::HandleAction()
{
    if(!CanInteract()||bAmmoPage||!System||!HUD)return;
    Notice.Reset();
    if(System->Job().bFinished)
    {if(System->Claim(Notice))HUD->SelectGunAssemblyRecipe(System->Recipe().Id);}
    else HUD->StartGunAssembly(Notice);
    bMaterialsDirty=true;Refresh();
}
void UColdSteelGunAssemblyWidget::HandleDiscard()
{
    if(!CanInteract()||bAmmoPage||!System||!HUD||HUD->IsGunAssembly())return;
    Notice.Reset();
    if(System->Discard(Notice)&&GetWorld()->GetNetMode()!=NM_Client)HUD->SelectGunAssemblyRecipe(System->Recipe().Id);
    bMaterialsDirty=true;SetKeyboardFocus();Refresh();
}
void UColdSteelGunAssemblyWidget::HandleClose(){if(HUD)HUD->CloseWorkbench();}
void UColdSteelGunAssemblyWidget::HandleRulesToggle()
{
    bRulesExpanded=!bRulesExpanded;
    if(InstructionsCard)InstructionsCard->SetVisibility(bRulesExpanded?ESlateVisibility::Visible:ESlateVisibility::Collapsed);
    if(RulesButtonLabel)RulesButtonLabel->SetText(FText::FromString(ColdSteelWorkbenchTheme::RulesButtonCaption(bRulesExpanded)));
    ColdSteelUIAudio::Play(this,ColdSteelUIAudio::ECue::Button);
}
void UColdSteelGunAssemblyWidget::HandleMetalChipClicked(int32 Index)
{
    if(!System||!CanInteract()||bAmmoPage||!System->Job().Id.IsEmpty())return;
    if(System->Metals().IsValidIndex(Index)&&System->SelectMetal(System->Metals()[Index].Item))Notice.Reset();
    ColdSteelUIAudio::Play(this,ColdSteelUIAudio::ECue::Slot);
    bMaterialsDirty=true;Refresh();SetKeyboardFocus();
}
void UColdSteelGunAssemblyWidget::RebuildMetalChips()
{
    if(!System||!Model||!MetalChipsBox)return;
    const float S=FMath::Max(.1f,Scale>0.f?Scale:1.f);
    ChipProxies.Reset();MetalChips.Reset();MetalChipsBox->ClearChildren();
    MetalChipsBox->SetColumnFill(0,1.f);
    const int32 Count=System->Metals().Num();
    for(int32 I=0;I<Count;++I)
    {
        const auto& M=System->Metals()[I];
        const FString ItemId=M.Item.ToString();
        const FColdSteelItem Preview=Model->CreateItem(ItemId);
        const FString Name=ColdSteelInventory::Text(Preview,TEXT("name"));
        const FString RelIcon=ColdSteelInventory::Text(Preview,TEXT("ue_icon"));
        auto* Btn=WidgetTree->ConstructWidget<UButton>();ColdSteelWorkbenchTheme::DisableButtonFocus(Btn);
        ColdSteelWorkbenchTheme::StyleButton(Btn,S,ColdSteelWorkbenchTheme::EButtonKind::ChipIdle,ColdSteelWorkbenchTheme::AccentSteelBlue);
        auto* Proxy=NewObject<UColdSteelGunChipProxy>(this);Proxy->Panel=this;Proxy->Index=I;ChipProxies.Add(Proxy);
        Btn->OnClicked.AddDynamic(Proxy,&UColdSteelGunChipProxy::Clicked);
        auto* BoxSz=WidgetTree->ConstructWidget<USizeBox>();BoxSz->SetMinDesiredHeight(54.f/S);BoxSz->SetContent(Btn);
        auto* Row=WidgetTree->ConstructWidget<UHorizontalBox>();Btn->SetContent(Row);
        if(auto* SlotB=Cast<UButtonSlot>(Row->Slot)){SlotB->SetPadding(FMargin(14.f/S,8.f/S));SlotB->SetHorizontalAlignment(HAlign_Fill);SlotB->SetVerticalAlignment(VAlign_Center);}
        UTexture2D* Tex=ColdSteelWorkbenchTheme::LoadIcon(this,RelIcon);
        UImage* IconImg=nullptr;
        USizeBox* IconSz=ColdSteelWorkbenchTheme::BuildNaturalIcon(WidgetTree,Tex,54.f,27.f,S,IconImg,true);
        if(!Tex)IconSz->SetVisibility(ESlateVisibility::Collapsed);
        if(auto* IS=Row->AddChildToHorizontalBox(IconSz)){IS->SetVerticalAlignment(VAlign_Center);IS->SetPadding(FMargin(0,0,14.f/S,0));}
        auto* Col=WidgetTree->ConstructWidget<UVerticalBox>();
        if(auto* CS=Row->AddChildToHorizontalBox(Col)){CS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));CS->SetVerticalAlignment(VAlign_Center);CS->SetPadding(FMargin(0,0,12.f/S,0));}
        auto* NameLbl=WidgetTree->ConstructWidget<UTextBlock>();NameLbl->SetText(FText::FromString(Name.IsEmpty()?ItemId:Name));NameLbl->SetFont(ColdSteelWorkbenchTheme::WorkbenchFont(14.f,S,false,true));NameLbl->SetVisibility(ESlateVisibility::HitTestInvisible);
        auto* BonusLbl=WidgetTree->ConstructWidget<UTextBlock>();BonusLbl->SetText(FText::FromString(FString::Printf(TEXT("伤害保底 +%.0f%%"),M.Bonus*100.)));BonusLbl->SetFont(ColdSteelWorkbenchTheme::WorkbenchFont(12.5f,S,true,true));BonusLbl->SetVisibility(ESlateVisibility::HitTestInvisible);
        Col->AddChildToVerticalBox(NameLbl);
        Col->AddChildToVerticalBox(BonusLbl)->SetPadding(FMargin(0,2.f/S,0,0));
        auto* CntLbl=WidgetTree->ConstructWidget<UTextBlock>();CntLbl->SetText(FText::FromString(TEXT("库存 0")));CntLbl->SetFont(ColdSteelWorkbenchTheme::WorkbenchFont(13.f,S,true,false));CntLbl->SetJustification(ETextJustify::Right);CntLbl->SetVisibility(ESlateVisibility::HitTestInvisible);
        if(auto* CS=Row->AddChildToHorizontalBox(CntLbl)){CS->SetVerticalAlignment(VAlign_Center);CS->SetHorizontalAlignment(HAlign_Right);}
        if(auto* GS=MetalChipsBox->AddChildToGrid(BoxSz,I,0))
        {
            GS->SetHorizontalAlignment(HAlign_Fill);GS->SetVerticalAlignment(VAlign_Fill);
            GS->SetPadding(FMargin(0.f,I==0?0.f:6.f/S,0.f,0.f));
        }
        MetalChips.Add({Btn,BoxSz,IconSz,IconImg,NameLbl,BonusLbl,CntLbl,I,ItemId});
    }
    UpdateMetalChipStates();
}
void UColdSteelGunAssemblyWidget::UpdateMetalChipStates()
{
    if(!System||!Model)return;
    const float S=FMath::Max(.1f,Scale>0.f?Scale:1.f);
    const bool bCanSwitch=CanInteract()&&System->Job().Id.IsEmpty()&&System->Metals().Num()>1;
    const FName Cur=System->Metal();
    for(auto& Chip:MetalChips)
    {
        auto* Btn=Chip.Button.Get();if(!Btn)continue;
        const bool bSel=FName(*Chip.ItemId)==Cur;
        const int64 Owned=Model->CountMaterial(Chip.ItemId);
        ColdSteelWorkbenchTheme::StyleButton(Btn,S,bSel?ColdSteelWorkbenchTheme::EButtonKind::ChipSelected:ColdSteelWorkbenchTheme::EButtonKind::ChipIdle,ColdSteelWorkbenchTheme::AccentSteelBlue);
        Btn->SetIsEnabled(bCanSwitch);
        if(auto* N=Chip.NameText.Get()){N->SetFont(ColdSteelWorkbenchTheme::WorkbenchFont(14.f,S,false,true));N->SetColorAndOpacity(bSel?FLinearColor::FromSRGBColor(FColor(186,232,255,255)):ColdSteelUI::TextPrimary);}
        if(auto* B=Chip.BonusText.Get()){B->SetFont(ColdSteelWorkbenchTheme::WorkbenchFont(12.5f,S,true,true));B->SetColorAndOpacity(ColdSteelUI::ItemTooltipPositive);}
        if(auto* C=Chip.CountText.Get()){C->SetFont(ColdSteelWorkbenchTheme::WorkbenchFont(13.f,S,true,false));const FString Txt=FString::Printf(TEXT("库存 %lld"),Owned);if(C->GetText().ToString()!=Txt)C->SetText(FText::FromString(Txt));C->SetColorAndOpacity(Owned>0?ColdSteelUI::TextSecondary:ColdSteelUI::Danger);}
    }
}
void UColdSteelGunAssemblyWidget::HandleMetalSelected(FString Option,ESelectInfo::Type SelectionType)
{
    if(SelectionType==ESelectInfo::Direct||!System)return;
    const int32 Index=MetalChoice->GetSelectedIndex();
    if(CanInteract()&&!bAmmoPage&&System->Metals().IsValidIndex(Index)&&System->SelectMetal(System->Metals()[Index].Item))Notice.Reset();
    bMaterialsDirty=true;Refresh();SetKeyboardFocus();
}
void UColdSteelGunAssemblyWidget::HandleRecipeSelected(const FString& RecipeId)
{
    if(!System)return;
    if(CanInteract()&&!bAmmoPage&&HUD&&HUD->SelectGunAssemblyRecipe(FName(*RecipeId)))Notice.Reset();
    else RecipeChoice->SetSelectedOption(System->Recipe().Id.ToString());
    bMaterialsDirty=true;LoadMold();Refresh();
}
FReply UColdSteelGunAssemblyWidget::NativeOnMouseButtonDown(const FGeometry& Geometry,const FPointerEvent& Event)
{return FReply::Handled();}

UTextBlock* UColdSteelGunAssemblyWidget::Text(const FString& Caption,float Pixels,bool bNumeric,bool bMedium)
{
    auto* T=WidgetTree->ConstructWidget<UTextBlock>();T->SetText(FText::FromString(Caption));T->SetAutoWrapText(false);
    const float FontScale=Scale>0?Scale:1.f;
    T->SetFont(ColdSteelWorkbenchTheme::WorkbenchFont(Pixels,FontScale,bNumeric,bMedium));
    T->SetColorAndOpacity(ColdSteelUI::TextPrimary);Labels.Add({T,Pixels,bNumeric,bMedium});return T;
}

UButton* UColdSteelGunAssemblyWidget::Button(const FString& Caption,UTextBlock*& Label)
{
    auto* B=WidgetTree->ConstructWidget<UButton>();ColdSteelWorkbenchTheme::DisableButtonFocus(B);Label=Text(Caption,13.5f,false,true);Label->SetJustification(ETextJustify::Center);
    Label->SetAutoWrapText(false);Label->SetWrapTextAt(0);
    B->SetContent(Label);
    auto* LabelSlot=Cast<UButtonSlot>(Label->Slot);LabelSlot->SetHorizontalAlignment(HAlign_Fill);LabelSlot->SetVerticalAlignment(VAlign_Center);
    Buttons.Add(B);return B;
}

void UColdSteelGunAssemblyWidget::Space(UVerticalBoxSlot* RowSlot,FMargin RowPadding)
{RowSpacings.Add({RowSlot,RowPadding});}

UVerticalBox* UColdSteelGunAssemblyWidget::Card(UVerticalBox* Parent)
{
    auto* Border=WidgetTree->ConstructWidget<UBorder>();Cards.Add(Border);
    Space(Parent->AddChildToVerticalBox(Border),FMargin(0,0,0,8));
    auto* Column=WidgetTree->ConstructWidget<UVerticalBox>();Border->SetContent(Column);return Column;
}

void UColdSteelGunAssemblyWidget::AddMaterialCell(UWidget* Widget,int32 Row,int32 Column)
{
    auto* CellSlot=MaterialGrid->AddChildToGrid(Widget,Row,Column);
    CellSlot->SetHorizontalAlignment(Column==0?HAlign_Fill:HAlign_Right);
    CellSlot->SetVerticalAlignment(VAlign_Center);
    const float CellScale=Scale>0?Scale:1.f;
    CellSlot->SetPadding(FMargin(Column==0?0.f:12.f/CellScale,4.f/CellScale,0,4.f/CellScale));
    MaterialCellSlots.Add(CellSlot);
}

void UColdSteelGunAssemblyWidget::EnsureMaterialRows(int32 Count)
{
    while(MaterialRows.Num()<Count)
    {
        FMaterialRow Row;
        auto* Name=Text(TEXT(""),14);Row.Name=Name;
        auto* Amount=WidgetTree->ConstructWidget<UHorizontalBox>();Row.Amount=Amount;
        auto* Owned=Text(TEXT(""),14,true);Row.Owned=Owned;
        auto* Separator=Text(TEXT(" / "),14,true);Row.Separator=Separator;
        auto* Required=Text(TEXT(""),14,true);Row.Required=Required;
        Separator->SetColorAndOpacity(ColdSteelUI::TextSecondary);
        Required->SetColorAndOpacity(ColdSteelUI::TextSecondary);
        for(auto* Number:{Owned,Separator,Required})
        {
            Number->SetAutoWrapText(false);Number->SetJustification(ETextJustify::Right);
            Amount->AddChildToHorizontalBox(Number)->SetVerticalAlignment(VAlign_Center);
        }
        auto* State=Text(TEXT(""),14);Row.State=State;
        State->SetAutoWrapText(false);State->SetJustification(ETextJustify::Right);
        const int32 GridRow=MaterialRows.Num()+2;
        AddMaterialCell(Name,GridRow,0);AddMaterialCell(Amount,GridRow,1);AddMaterialCell(State,GridRow,2);
        Name->SetVisibility(ESlateVisibility::Collapsed);Amount->SetVisibility(ESlateVisibility::Collapsed);State->SetVisibility(ESlateVisibility::Collapsed);
        MaterialRows.Add(Row);
    }
}

void UColdSteelGunAssemblyWidget::NativeOnInitialized()
{
    Super::NativeOnInitialized();SetIsFocusable(true);
    Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();System=GetGameInstance()->GetSubsystem<UGunAssemblySystem>();
    Crafting=GetGameInstance()->GetSubsystem<UColdSteelCraftingSystem>();
    SelectedRecipe=NAME_None;
    Shell=WidgetTree->ConstructWidget<UBorder>();Shell->SetHorizontalAlignment(HAlign_Fill);Shell->SetVerticalAlignment(VAlign_Fill);WidgetTree->RootWidget=Shell;
    auto* Layers=WidgetTree->ConstructWidget<UOverlay>();Shell->SetContent(Layers);
    Blur=WidgetTree->ConstructWidget<UBackgroundBlur>();auto* BlurSlot=Layers->AddChildToOverlay(Blur);BlurSlot->SetHorizontalAlignment(HAlign_Fill);BlurSlot->SetVerticalAlignment(VAlign_Fill);
    Blur->SetVisibility(ESlateVisibility::HitTestInvisible);
    auto* Tint=WidgetTree->ConstructWidget<UBorder>();TintSurface=Tint;Tint->SetBrush(ColdSteelWorkbenchTheme::ShellBrush(1.f));Tint->SetPadding(0);
    Tint->SetHorizontalAlignment(HAlign_Fill);Tint->SetVerticalAlignment(VAlign_Fill);
    auto* TintSlot=Layers->AddChildToOverlay(Tint);TintSlot->SetHorizontalAlignment(HAlign_Fill);TintSlot->SetVerticalAlignment(VAlign_Fill);
    Chrome=WidgetTree->ConstructWidget<UColdSteelWorkbenchChrome>();
    Chrome->Configure(ColdSteelWorkbenchTheme::AccentSteelBlue,1.f);
    auto* ChromeSlot=Layers->AddChildToOverlay(Chrome);ChromeSlot->SetHorizontalAlignment(HAlign_Fill);ChromeSlot->SetVerticalAlignment(VAlign_Fill);
    auto* Stack=WidgetTree->ConstructWidget<UVerticalBox>();Tint->SetContent(Stack);
    Header=WidgetTree->ConstructWidget<UBorder>();Header->SetBrush(ColdSteelWorkbenchTheme::HeaderBrush(1.f));Stack->AddChildToVerticalBox(Header);
    auto* Head=WidgetTree->ConstructWidget<UHorizontalBox>();Header->SetContent(Head);
    UBorder* OutBadgeBorder=nullptr;UTextBlock* OutBadgeGlyph=nullptr;
    BadgeSize=ColdSteelWorkbenchTheme::BuildCraftBadge(WidgetTree,TEXT("枪"),ColdSteelWorkbenchTheme::AccentSteelBlue,ColdSteelWorkbenchTheme::AccentSteelBlueBg,FLinearColor::FromSRGBColor(FColor(186,232,255,255)),1.f,OutBadgeBorder,OutBadgeGlyph);
    BadgeBorder=OutBadgeBorder;BadgeGlyph=OutBadgeGlyph;
    if(auto* BS=Head->AddChildToHorizontalBox(BadgeSize)){BS->SetVerticalAlignment(VAlign_Center);BS->SetPadding(FMargin(0,0,10,0));}
    auto* TitleStack=WidgetTree->ConstructWidget<UVerticalBox>();
    TitleStack->SetClipping(EWidgetClipping::ClipToBounds);
    auto* TitleSlot=Head->AddChildToHorizontalBox(TitleStack);TitleSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));TitleSlot->SetVerticalAlignment(VAlign_Center);TitleSlot->SetPadding(FMargin(0,0,6,0));
    auto* Title=Text(TEXT("制作·枪械工作台"),17.5f,false,true);Title->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
    TitleStack->AddChildToVerticalBox(Title);
    UTextBlock* OutSupplyLabel=nullptr;
    SupplyPill=ColdSteelWorkbenchTheme::BuildPill(WidgetTree,ColdSteelWorkbenchTheme::SupplyBadgeText(false),ColdSteelWorkbenchTheme::SurfaceInset,ColdSteelWorkbenchTheme::CardBorder,ColdSteelUI::TextSecondary,1.f,OutSupplyLabel,10.5f,true);
    SupplyPillLabel=OutSupplyLabel;
    if(auto* SS=TitleStack->AddChildToVerticalBox(SupplyPill)){SS->SetHorizontalAlignment(HAlign_Left);SS->SetPadding(FMargin(0,3,0,0));}
    UTextBlock* OutRulesLabel=nullptr;RulesButton=Button(ColdSteelWorkbenchTheme::RulesButtonCaption(false),OutRulesLabel);RulesButtonLabel=OutRulesLabel;
    RulesButtonLabel->SetColorAndOpacity(ColdSteelWorkbenchTheme::AccentSteelBlue);
    RulesButton->OnClicked.AddDynamic(this,&ThisClass::HandleRulesToggle);
    RulesSize=WidgetTree->ConstructWidget<USizeBox>();RulesSize->SetContent(RulesButton);ButtonSizes.Add(RulesSize);
    if(auto* RS=Head->AddChildToHorizontalBox(RulesSize)){RS->SetVerticalAlignment(VAlign_Center);RS->SetPadding(FMargin(6,0,6,0));}
    UTextBlock* CloseLabel=nullptr;CloseButton=Button(ColdSteelWorkbenchTheme::EscCloseCaption(),CloseLabel);CloseButton->OnClicked.AddDynamic(this,&ThisClass::HandleClose);
    CloseSize=WidgetTree->ConstructWidget<USizeBox>();CloseSize->SetContent(CloseButton);ButtonSizes.Add(CloseSize);Head->AddChildToHorizontalBox(CloseSize)->SetVerticalAlignment(VAlign_Center);
    BuildManufacturingNavigation(Stack);
    Scroll=WidgetTree->ConstructWidget<UColdSteelScrollBox>();Scroll->SetConsumeMouseWheel(EConsumeMouseWheel::Always);ColdSteelUI::ConfigureGoldScrollBox(Scroll,6/Scale);Stack->AddChildToVerticalBox(Scroll)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    Body=WidgetTree->ConstructWidget<UBorder>();Body->SetBrushColor(FLinearColor::Transparent);Scroll->AddChild(Body);
    ManufacturingPages=WidgetTree->ConstructWidget<UWidgetSwitcher>();Body->SetContent(ManufacturingPages);
    auto* AmmoContent=WidgetTree->ConstructWidget<UVerticalBox>();ManufacturingPages->AddChild(AmmoContent);
    auto* Content=WidgetTree->ConstructWidget<UVerticalBox>();ManufacturingPages->AddChild(Content);
    ManufacturingPages->SetActiveWidgetIndex(bAmmoPage?0:1);
    auto* RecipeCard=Card(Content);
    auto* RecipeCaption=Text(TEXT("枪械配方"),12);RecipeCaption->SetColorAndOpacity(ColdSteelUI::TextTertiary);Space(RecipeCard->AddChildToVerticalBox(RecipeCaption),FMargin(0,0,0,4));
    RecipeTitle=Text(TEXT("请选择枪械配方"),15,false,true);Space(RecipeCard->AddChildToVerticalBox(RecipeTitle),FMargin(0,0,0,8));
    RecipeChoice=WidgetTree->ConstructWidget<UDevelopmentItemPicker>();
    RecipeChoice->SetPhysicalFontSizes(true);
    RecipeChoice->OnSelectionChanged.AddDynamic(this,&ThisClass::HandleRecipeSelected);
    ColdSteelToolTip::Set(*RecipeChoice, FText::FromString(TEXT("按枪械类别选择配方；当前工件领取或取消后可以更换。")));
    auto* ChoiceSize=WidgetTree->ConstructWidget<USizeBox>();ChoiceSize->SetContent(RecipeChoice);ButtonSizes.Add(ChoiceSize);
    Space(RecipeCard->AddChildToVerticalBox(ChoiceSize),FMargin(0,0,0,8));
    auto* MetalCaption=Text(TEXT("金属胚料 · 选择主材决定伤害保底"),12.5f,false,true);MetalCaption->SetColorAndOpacity(ColdSteelWorkbenchTheme::AccentSteelBlue);
    Space(RecipeCard->AddChildToVerticalBox(MetalCaption),FMargin(0,2,0,6));
    MetalChoice=WidgetTree->ConstructWidget<UComboBoxString>();
    PRAGMA_DISABLE_DEPRECATION_WARNINGS
    MetalChoice->ForegroundColor=FSlateColor(ColdSteelUI::TextPrimary);
    PRAGMA_ENABLE_DEPRECATION_WARNINGS
    MetalChoice->OnGenerateWidgetEvent.BindDynamic(this,&ThisClass::GenerateRecipeOption);
    for(const auto& Metal:System->Metals())MetalChoice->AddOption(FString::Printf(TEXT("%s · 保底 +%.0f%%"),
        *ColdSteelInventory::Text(Model->CreateItem(Metal.Item.ToString()),TEXT("name")),Metal.Bonus*100));
    MetalChoice->OnSelectionChanged.AddDynamic(this,&ThisClass::HandleMetalSelected);
    ColdSteelToolTip::Set(*MetalChoice, FText::FromString(TEXT("开始时锁定所选金属和保底；装配与校准最高再增加 15% 伤害。")));
    auto* MetalSize=WidgetTree->ConstructWidget<USizeBox>();MetalSize->SetContent(MetalChoice);MetalSize->SetVisibility(ESlateVisibility::Collapsed);ButtonSizes.Add(MetalSize);
    RecipeCard->AddChildToVerticalBox(MetalSize);
    MetalChipsBox=WidgetTree->ConstructWidget<UGridPanel>();
    MetalChipsBox->SetColumnFill(0,1.f);
    Space(RecipeCard->AddChildToVerticalBox(MetalChipsBox),FMargin(0,0,0,10));
    RebuildMetalChips();
    Space(RecipeCard->AddChildToVerticalBox(ColdSteelWorkbenchTheme::BuildDivider(WidgetTree,1.f,Dividers,0.72f)),FMargin(0,0,0,10));
    auto* MatHeadRow=WidgetTree->ConstructWidget<UHorizontalBox>();
    Space(RecipeCard->AddChildToVerticalBox(MatHeadRow),FMargin(0,0,0,6));
    Materials=Text(TEXT("所需材料"),14,false,true);
    if(auto* TS=MatHeadRow->AddChildToHorizontalBox(Materials)){TS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));TS->SetVerticalAlignment(VAlign_Center);}
    auto* Source=Text(ColdSteelWorkbenchTheme::MaterialSourceCaption(false),11.5f);Source->SetColorAndOpacity(ColdSteelUI::TextTertiary);Source->SetJustification(ETextJustify::Right);Source->SetAutoWrapText(false);MaterialSource=Source;
    if(auto* SS=MatHeadRow->AddChildToHorizontalBox(Source)){SS->SetVerticalAlignment(VAlign_Center);SS->SetHorizontalAlignment(HAlign_Right);}
    auto* MatFrame=ColdSteelWorkbenchTheme::BuildInsetFrame(WidgetTree,1.f,InsetFrames,FMargin(12.f,8.f),0.72f,1.f);
    RecipeCard->AddChildToVerticalBox(MatFrame);
    auto* Grid=WidgetTree->ConstructWidget<UGridPanel>();MaterialGrid=Grid;Grid->SetColumnFill(0,1.f);MatFrame->SetContent(Grid);
    auto* NameHeader=Text(TEXT("材料"),12);auto* QuantityHeader=Text(TEXT("库存 / 需要"),12);auto* StateHeader=Text(TEXT("状态"),12);
    MaterialQuantityHeader=QuantityHeader;
    for(auto* Label:{NameHeader,QuantityHeader,StateHeader}){Label->SetColorAndOpacity(ColdSteelUI::TextSecondary);Label->SetAutoWrapText(false);}
    AddMaterialCell(NameHeader,0,0);AddMaterialCell(QuantityHeader,0,1);AddMaterialCell(StateHeader,0,2);
    if(auto* TblDivSlot=Grid->AddChildToGrid(ColdSteelWorkbenchTheme::BuildDivider(WidgetTree,1.f,Dividers,0.55f),1,0))
    {TblDivSlot->SetColumnSpan(3);TblDivSlot->SetHorizontalAlignment(HAlign_Fill);TblDivSlot->SetVerticalAlignment(VAlign_Center);TblDivSlot->SetPadding(FMargin(0.f,3.f,0.f,4.f));}
    int32 MaterialRowCount=0;
    for(const auto& Recipe:System->Catalog())MaterialRowCount=FMath::Max(MaterialRowCount,Recipe.Inputs.Num()+1);
    EnsureMaterialRows(MaterialRowCount);
    auto* StateCard=Card(Content);
    Stage=Text(TEXT("准备组装"),15,false,true);Space(StateCard->AddChildToVerticalBox(Stage),FMargin(0,0,0,8));
    Space(StateCard->AddChildToVerticalBox(ColdSteelWorkbenchTheme::BuildDivider(WidgetTree,1.f,Dividers,0.68f)),FMargin(0,0,0,8));
    auto* MetricsFrame=ColdSteelWorkbenchTheme::BuildInsetFrame(WidgetTree,1.f,InsetFrames,FMargin(10.f,8.f),0.62f,0.92f);
    Space(StateCard->AddChildToVerticalBox(MetricsFrame),FMargin(0,0,0,8));
    auto* MetricsCol=WidgetTree->ConstructWidget<UVerticalBox>();MetricsFrame->SetContent(MetricsCol);
    auto* StatsRow=WidgetTree->ConstructWidget<UHorizontalBox>();Space(MetricsCol->AddChildToVerticalBox(StatsRow),FMargin(0,0,0,4));
    Stats=Text(TEXT(""),16,true);StatsRow->AddChildToHorizontalBox(Stats)->SetVerticalAlignment(VAlign_Center);
    ScoreValue=Text(TEXT("待完成"),16,true);StatsRow->AddChildToHorizontalBox(ScoreValue)->SetVerticalAlignment(VAlign_Center);
    StatLegend=Text(TEXT("已装组件   /   校准进度   /   工艺评分"),12);StatLegend->SetColorAndOpacity(ColdSteelUI::TextTertiary);MetricsCol->AddChildToVerticalBox(StatLegend);
    BonusBreakdownRow=WidgetTree->ConstructWidget<UWrapBox>();MetricsCol->AddChildToVerticalBox(BonusBreakdownRow);
    DamageBonusValue=Text(TEXT(""),12);MaterialBonusValue=Text(TEXT(""),12);AssemblyBonusValue=Text(TEXT(""),12);
    for(UTextBlock* Value:{DamageBonusValue.Get(),MaterialBonusValue.Get(),AssemblyBonusValue.Get()})BonusBreakdownRow->AddChildToWrapBox(Value);
    PartsLabel=Text(TEXT(""),12);PartsLabel->SetAutoWrapText(true);PartsLabel->SetColorAndOpacity(ColdSteelUI::TextSecondary);Space(StateCard->AddChildToVerticalBox(PartsLabel),FMargin(0,0,0,0));
    RefundPreview=Text(TEXT(""),12);RefundPreview->SetAutoWrapText(true);RefundPreview->SetColorAndOpacity(ColdSteelUI::TextSecondary);Space(StateCard->AddChildToVerticalBox(RefundPreview),FMargin(0,8,0,0));
    MasteryBar=WidgetTree->ConstructWidget<UColdSteelWorkbenchStatBar>();
    Space(StateCard->AddChildToVerticalBox(MasteryBar),FMargin(0,8,0,0));
    Timer=WidgetTree->ConstructWidget<UProgressBar>();Timer->SetFillColorAndOpacity(ColdSteelWorkbenchTheme::AccentSteelBlue);
    TimerSize=WidgetTree->ConstructWidget<USizeBox>();TimerSize->SetContent(Timer);Space(StateCard->AddChildToVerticalBox(TimerSize),FMargin(0,8,0,0));
    auto* PreviewCaption=Text(TEXT("成品预览 · 枪械参数"),14,false,true);Space(Content->AddChildToVerticalBox(PreviewCaption),FMargin(0,4,0,8));
    BoardSize=WidgetTree->ConstructWidget<USizeBox>();
    auto* PreviewColumns=WidgetTree->ConstructWidget<UHorizontalBox>();BoardSize->SetContent(PreviewColumns);
    Space(Content->AddChildToVerticalBox(BoardSize),FMargin(0,0,0,8));
    Board=WidgetTree->ConstructWidget<UColdSteelForgeBoard>();
    PreviewColumns->AddChildToHorizontalBox(Board)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    auto* Parameters=WidgetTree->ConstructWidget<UBorder>();Cards.Add(Parameters);
    PreviewParameterSlot=PreviewColumns->AddChildToHorizontalBox(Parameters);
    PreviewParameterSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    auto* ParameterScroll=WidgetTree->ConstructWidget<UColdSteelScrollBox>();ColdSteelUI::ConfigureGoldScrollBox(ParameterScroll,6/Scale);Parameters->SetContent(ParameterScroll);
    auto* ParameterContent=WidgetTree->ConstructWidget<UVerticalBox>();ParameterScroll->AddChild(ParameterContent);
    PreviewName=Text(TEXT("—"),15,false,true);Space(ParameterContent->AddChildToVerticalBox(PreviewName),FMargin(0,0,0,4));
    PreviewStage=Text(TEXT("配方基础参数 · 未计装配品质"),12);PreviewStage->SetColorAndOpacity(ColdSteelUI::TextSecondary);
    Space(ParameterContent->AddChildToVerticalBox(PreviewStage),FMargin(0,0,0,8));
    Space(ParameterContent->AddChildToVerticalBox(ColdSteelWorkbenchTheme::BuildDivider(WidgetTree,1.f,Dividers,0.65f)),FMargin(0,0,0,8));
    PreviewParameterGrid=WidgetTree->ConstructWidget<UGridPanel>();PreviewParameterGrid->SetColumnFill(0,1.f);
    ParameterContent->AddChildToVerticalBox(PreviewParameterGrid);
    PreviewScope=Text(TEXT(""),12);PreviewScope->SetAutoWrapText(true);PreviewScope->SetColorAndOpacity(ColdSteelUI::TextTertiary);
    Space(ParameterContent->AddChildToVerticalBox(PreviewScope),FMargin(0,12,0,0));
    auto* Instructions=Card(Content);
    InstructionsCard=Cards.Last().Get();
    if(InstructionsCard)InstructionsCard->SetVisibility(ESlateVisibility::Collapsed);
    Space(Instructions->AddChildToVerticalBox(Text(TEXT("操作说明"),16,false,true)),FMargin(0,0,0,8));
    auto* DragHelp=Text(TEXT("按住左键拿取组件，对准明亮安装圈；长按 Q / E 连续旋转，滚轮微调，松开左键安装。"),14);DragHelp->SetAutoWrapText(true);Space(Instructions->AddChildToVerticalBox(DragHelp),FMargin(0,0,0,8));
    auto* Help=Text(TEXT("Tab 选择下一件 · 长按 Q / E 旋转 · 滚轮微调 · 右键放回\n装好后校准 34 秒：准备 1 秒，5 组各跟随 5 秒，组间休息 2 秒。按住左键跟随变径圆圈；出圈或松开仍计时。结束自动进入交付，Esc 保存并返回。\n废弃返还一半实际材料，逐项向下取整；免材料工件不返料。"),12);Help->SetAutoWrapText(true);
    Help->SetColorAndOpacity(ColdSteelUI::TextSecondary);Instructions->AddChildToVerticalBox(Help);
    Footer=WidgetTree->ConstructWidget<UBorder>();Footer->SetBrush(ColdSteelWorkbenchTheme::FooterBrush(1.f));Stack->AddChildToVerticalBox(Footer);
    ManufacturingActions=WidgetTree->ConstructWidget<UWidgetSwitcher>();Footer->SetContent(ManufacturingActions);
    auto* AmmoFoot=WidgetTree->ConstructWidget<UVerticalBox>();ManufacturingActions->AddChild(AmmoFoot);
    BuildAmmoCard(AmmoContent,AmmoFoot);
    auto* Foot=WidgetTree->ConstructWidget<UVerticalBox>();ManufacturingActions->AddChild(Foot);
    ManufacturingActions->SetActiveWidgetIndex(bAmmoPage?0:1);
    Status=Text(TEXT(""),14);Status->SetAutoWrapText(true);Status->SetColorAndOpacity(ColdSteelUI::TextSecondary);Space(Foot->AddChildToVerticalBox(Status),FMargin(0,0,0,8));
    auto* Actions=WidgetTree->ConstructWidget<UHorizontalBox>();Foot->AddChildToVerticalBox(Actions);
    UTextBlock* NewActionLabel=nullptr;ActionButton=Button(TEXT("开始组装"),NewActionLabel);ActionLabel=NewActionLabel;ActionButton->OnClicked.AddDynamic(this,&ThisClass::HandleAction);
    auto* ActionSize=WidgetTree->ConstructWidget<USizeBox>();ActionSize->SetContent(ActionButton);ButtonSizes.Add(ActionSize);Actions->AddChildToHorizontalBox(ActionSize)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    UTextBlock* NewDiscardLabel=nullptr;DiscardButton=Button(TEXT("取消工件"),NewDiscardLabel);DiscardLabel=NewDiscardLabel;DiscardButton->OnClicked.AddDynamic(this,&ThisClass::HandleDiscard);
    ColdSteelToolTip::Set(*DiscardButton, FText::FromString(TEXT("取消工件或废弃未领取成品，按上方预览返还一半实际投入材料；免材料工件不返料。背包放不下返料时保留工件。")));
    auto* DiscardSize=WidgetTree->ConstructWidget<USizeBox>();DiscardSize->SetContent(DiscardButton);ButtonSizes.Add(DiscardSize);DiscardActionSlot=Actions->AddChildToHorizontalBox(DiscardSize);DiscardActionSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    UpdateScale();LoadMold();Refresh();
}

void UColdSteelGunAssemblyWidget::NativeConstruct()
{
    Super::NativeConstruct();if(Model&&!ChangedHandle.IsValid())ChangedHandle=Model->OnChanged.AddWeakLambda(this,[this]{bMaterialsDirty=true;bAmmoDirty=true;});
    if(System&&!AssemblyResultHandle.IsValid())AssemblyResultHandle=System->OnNetworkResult.AddWeakLambda(this,[this](const FString& Mode,bool Success,const FString& Reason)
    {
        Notice=Reason;bMaterialsDirty=bAmmoDirty=true;
        if(HUD&&(Mode==TEXT("assembly.start")||Mode==TEXT("assembly.resume")))HUD->GunAssemblyStartFinished(Success);
        if(Success&&HUD&&(Mode==TEXT("assembly.claim")||Mode==TEXT("assembly.discard")))HUD->SelectGunAssemblyRecipe(System->Recipe().Id);
        Refresh();
    });
    if(Crafting&&!AmmoResultHandle.IsValid())AmmoResultHandle=Crafting->OnNetworkResult.AddWeakLambda(this,[this](FName Recipe,bool Success,const FString& Reason)
    {
        if(!Crafting->IsAmmoRecipe(Recipe))return;
        AmmoNotice=Reason;bAmmoDirty=bMaterialsDirty=true;Refresh();
    });
}

void UColdSteelGunAssemblyWidget::NativeDestruct()
{
    if(Model&&ChangedHandle.IsValid()){Model->OnChanged.Remove(ChangedHandle);ChangedHandle.Reset();}
    if(System&&AssemblyResultHandle.IsValid()){System->OnNetworkResult.Remove(AssemblyResultHandle);AssemblyResultHandle.Reset();}
    if(Crafting&&AmmoResultHandle.IsValid()){Crafting->OnNetworkResult.Remove(AmmoResultHandle);AmmoResultHandle.Reset();}
    if(RecipeChoice)RecipeChoice->CloseMenu();if(AmmoChoice)AmmoChoice->CloseMenu();
    Super::NativeDestruct();
}

void UColdSteelGunAssemblyWidget::RefreshProductPreview()
{
    using ColdSteelAssemblyPresentation::SetText;
    const auto* Recipe=&System->Recipe();
    const auto& Job=System->Job();
    const bool HasJob=!Job.Id.IsEmpty();
    FColdSteelItem Item=HasJob?Job.Item:Recipe?Model->CreateItem(Recipe->Output):FColdSteelItem{};
    if(HasJob)ColdSteelAssemblyQuality::Apply(Item,Job);
    else if(const auto* Metal=System->FindMetal(System->Metal()))
    {
        FColdSteelGunAssemblyJob Preview;Preview.QualityVersion=ColdSteelAssemblyQuality::Version;
        Preview.Metal=Metal->Item;Preview.MaterialBonus=Metal->Bonus;
        Preview.MaterialName=ColdSteelInventory::Text(Model->CreateItem(Metal->Item.ToString()),TEXT("name"));
        ColdSteelAssemblyQuality::Apply(Item,Preview);
    }
    const auto Data=Item.Data.IsEmpty()?FColdSteelTooltipContent{}:
        BuildColdSteelItemTooltip(Item,Model,GetGameInstance()->GetSubsystem<UGunsmithSystem>());
    SetText(PreviewName,Data.Name.IsEmpty()?TEXT("暂无成品参数"):Data.Name);
    SetText(PreviewStage,HasJob?(Job.bFinished?TEXT("成品实际参数 · 已计工艺伤害"):TEXT("当前工件参数 · 已计工艺伤害")):TEXT("材质保底参数 · 未计装配提升"));
    SetText(PreviewScope,Data.ValueScope);
    while(PreviewRows.Num()<Data.Summary.Num())
    {
        const int32 Index=PreviewRows.Num();
        auto* Name=Text(TEXT(""),14);Name->SetColorAndOpacity(ColdSteelUI::TextSecondary);
        auto* Value=Text(TEXT(""),14,true);Value->SetJustification(ETextJustify::Right);
        const float S=FMath::Max(.1f,Scale);
        for(int32 Column=0;Column<2;++Column)
        {
            auto* ParameterCellSlot=PreviewParameterGrid->AddChildToGrid(Column==0?Name:Value,Index,Column);
            ParameterCellSlot->SetVerticalAlignment(VAlign_Center);ParameterCellSlot->SetHorizontalAlignment(HAlign_Fill);
            ParameterCellSlot->SetPadding(FMargin(Column==0?0.f:12.f/S,6.f/S,0,6.f/S));PreviewCellSlots.Add(ParameterCellSlot);
        }
        PreviewRows.Add({Name,Value});
    }
    for(int32 Index=0;Index<PreviewRows.Num();++Index)
    {
        const auto& Row=PreviewRows[Index];const bool Visible=Data.Summary.IsValidIndex(Index);
        Row.Name->SetVisibility(Visible?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
        Row.Value->SetVisibility(Visible?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
        if(Visible){SetText(Row.Name.Get(),Data.Summary[Index].Label);SetText(Row.Value.Get(),Data.Summary[Index].Value);}
    }
}

void UColdSteelGunAssemblyWidget::UpdateScale()
{
    const float NewScale=ColdSteelUI::PixelScale(this);if(FMath::IsNearlyEqual(Scale,NewScale,.001f))return;Scale=FMath::Max(.1f,NewScale);
    BonusBreakdownRow->SetInnerSlotPadding(FVector2D(12/Scale,4/Scale));
    for(const auto& L:Labels)if(auto* T=L.Widget.Get())T->SetFont(ColdSteelWorkbenchTheme::WorkbenchFont(L.Pixels,Scale,L.Numeric,L.Medium));
    for(const auto& Option:RecipeOptionWidgets)if(auto* Widget=Option.Get())Widget->SetPixelScale(Scale);
    for(const auto& W:Buttons)if(auto* B=W.Get())
    {
        using namespace ColdSteelWorkbenchTheme;
        EButtonKind Kind=EButtonKind::Neutral;
        if(B==ActionButton||B==AmmoAction)Kind=EButtonKind::PrimaryAccent;
        else if(B==DiscardButton)Kind=EButtonKind::Secondary;
        else if(B==CloseButton)Kind=EButtonKind::CloseEsc;
        else if(B==RulesButton)Kind=EButtonKind::RulesPill;
        else if(B==AmmoBatch1||B==AmmoBatch5||B==AmmoBatch10||B==AmmoMax)Kind=EButtonKind::ChipIdle;
        StyleButton(B,Scale,Kind,AccentSteelBlue);
        const bool bHeaderBtn=(B==CloseButton||B==RulesButton);
        if(auto* ButtonSlot=Cast<UButtonSlot>(B->GetContent()->Slot))ButtonSlot->SetPadding(FMargin((bHeaderBtn?6:10)/Scale,4/Scale));
    }
    ColdSteelWorkbenchTheme::SyncPrimaryButtonInk(ActionButton,ActionLabel);
    ColdSteelWorkbenchTheme::SyncPrimaryButtonInk(AmmoAction,AmmoActionLabel);
    if(RulesButtonLabel)RulesButtonLabel->SetColorAndOpacity(ColdSteelWorkbenchTheme::AccentSteelBlue);
    for(const auto& W:ButtonSizes)if(auto* S=W.Get())S->SetHeightOverride(ColdSteelUI::ActionHeight/Scale);
    if(CloseSize){CloseSize->SetWidthOverride(78/Scale);CloseSize->SetHeightOverride(32/Scale);}
    if(RulesSize){RulesSize->SetWidthOverride(64/Scale);RulesSize->SetHeightOverride(32/Scale);}
    ColdSteelWorkbenchTheme::UpdateCraftBadge(BadgeSize,BadgeBorder,BadgeGlyph,ColdSteelWorkbenchTheme::AccentSteelBlue,ColdSteelWorkbenchTheme::AccentSteelBlueBg,FLinearColor::FromSRGBColor(FColor(186,232,255,255)),Scale);
    if(SupplyPill&&SupplyPillLabel)ColdSteelWorkbenchTheme::UpdateSupplyPill(SupplyPill,SupplyPillLabel,ColdSteelWorkbenchTheme::IsInTownSupply(this),Scale);
    if(MetalChipsBox)
    {
        for(UWidget* Child:MetalChipsBox->GetAllChildren())
        {
            if(auto* GS=Cast<UGridSlot>(Child->Slot))
            {
                GS->SetPadding(FMargin(0.f,GS->GetRow()==0?0.f:6.f/Scale,0.f,0.f));
            }
        }
        for(const auto& Chip:MetalChips)
        {
            if(auto* Sz=Chip.BoxSize.Get())Sz->SetMinDesiredHeight(54.f/Scale);
            if(auto* IS=Chip.IconSize.Get())
            {
                const UTexture2D* Tex=Chip.Icon.IsValid()?Cast<UTexture2D>(Chip.Icon->GetBrush().GetResourceObject()):nullptr;
                ColdSteelWorkbenchTheme::ResizeNaturalIcon(IS,Tex,54.f,27.f,Scale,true);
            }
        }
    }
    DiscardActionSlot->SetPadding(FMargin(ColdSteelUI::ActionGap/Scale,0,0,0));
    RecipeChoice->SetPixelScale(Scale);AmmoChoice->SetPixelScale(Scale);
    auto ComboStyle=MetalChoice->GetWidgetStyle();auto ComboButton=ComboStyle.ComboButtonStyle;
    ComboButton.SetButtonStyle(ColdSteelUI::ButtonStyle(Scale));
    ComboButton.SetMenuBorderBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::Gray(25,252),ColdSteelUI::CardRadius/Scale,ColdSteelUI::Border,1/Scale));
    ComboButton.SetDownArrowImage(ColdSteelWorkbenchTheme::DownArrowBrush(Scale));
    ComboButton.SetDownArrowPadding(FMargin(4/Scale,0,0,0));ComboButton.SetShadowOffset(FVector2D::ZeroVector);
    ComboStyle.SetComboButtonStyle(ComboButton);
    auto ItemStyle=MetalChoice->GetItemStyle();
    ItemStyle.SetEvenRowBackgroundBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::Content,ColdSteelUI::ButtonRadius/Scale));
    ItemStyle.SetOddRowBackgroundBrush(ItemStyle.EvenRowBackgroundBrush);
    ItemStyle.SetEvenRowBackgroundHoveredBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::ButtonHover,ColdSteelUI::ButtonRadius/Scale));
    ItemStyle.SetOddRowBackgroundHoveredBrush(ItemStyle.EvenRowBackgroundHoveredBrush);
    ItemStyle.SetActiveBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::ButtonHover,ColdSteelUI::ButtonRadius/Scale,ColdSteelUI::Accent,1/Scale));
    ItemStyle.SetInactiveBrush(ItemStyle.ActiveBrush);
    for(auto* Choice:{MetalChoice.Get()})if(Choice)
    {
        Choice->SetWidgetStyle(ComboStyle);Choice->SetItemStyle(ItemStyle);
        Choice->SetContentPadding(FMargin(22/Scale,4/Scale,10/Scale,4/Scale));Choice->SetMaxListHeight(240/Scale);
    }
    // Symmetric padding keeps the two visible halves equally wide.
    if(auto* LeftSlot=Cast<UHorizontalBoxSlot>(Board->Slot))LeftSlot->SetPadding(FMargin(0,0,4/Scale,0));
    PreviewParameterSlot->SetPadding(FMargin(4/Scale,0,0,0));
    for(const auto& PreviewCell:PreviewCellSlots)if(auto* S=PreviewCell.Get())
        S->SetPadding(FMargin(S->GetColumn()==0?0.f:12.f/Scale,6.f/Scale,0,6.f/Scale));
    for(const auto& C:Cards)if(auto* Border=C.Get()){Border->SetBrush(ColdSteelWorkbenchTheme::CardBrush(Scale,false,ColdSteelWorkbenchTheme::AccentSteelBlue));Border->SetPadding(12/Scale);}
    for(const auto& Row:RowSpacings)if(auto* RowSlot=Row.Slot.Get())RowSlot->SetPadding(Row.Padding*(1.f/Scale));
    for(const auto& MaterialCell:MaterialCellSlots)if(auto* CellSlot=MaterialCell.Get())
        CellSlot->SetPadding(FMargin(CellSlot->GetColumn()==0?0.f:12.f/Scale,4.f/Scale,0,4.f/Scale));
    ColdSteelWorkbenchTheme::UpdateDividers(Dividers,Scale);
    ColdSteelWorkbenchTheme::UpdateInsetFrames(InsetFrames,Scale);
    Scroll->SetScrollbarThickness(FVector2D(6/Scale,6/Scale));Scroll->SetScrollbarPadding(FMargin(4/Scale,0,0,0));
    TimerSize->SetHeightOverride(3/Scale);
    FProgressBarStyle Progress;Progress.SetBackgroundImage(ColdSteelUI::RoundedBrush(ColdSteelUI::Gray(45),1.5f/Scale,FLinearColor::Transparent,0));
    Progress.SetFillImage(ColdSteelUI::RoundedBrush(FLinearColor::White,1.5f/Scale,FLinearColor::Transparent,0));Timer->SetWidgetStyle(Progress);
    Shell->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent,0.f,FLinearColor::Transparent,0.f));Shell->SetPadding(0.f);
    if(TintSurface)TintSurface->SetBrush(ColdSteelWorkbenchTheme::ShellBrush(Scale));
    if(Chrome)Chrome->Configure(ColdSteelWorkbenchTheme::AccentSteelBlue,Scale);
    ColdSteelWorkbenchTheme::DisableRedundantBlur(Blur);
    Header->SetBrush(ColdSteelWorkbenchTheme::HeaderBrush(Scale));Header->SetPadding(FMargin(16/Scale,12/Scale));Body->SetPadding(12/Scale);
    Footer->SetBrush(ColdSteelWorkbenchTheme::FooterBrush(Scale));Footer->SetPadding(12/Scale);
    UpdateMetalChipStates();
    UpdateManufacturingNavigation();
}

void UColdSteelGunAssemblyWidget::NativeTick(const FGeometry& Geometry,float DeltaTime)
{
    Super::NativeTick(Geometry,DeltaTime);UpdateScale();
    if(!bAmmoPage)
    {
        const float Height=FMath::Clamp(float(Geometry.GetLocalSize().Y)*Scale-600.f,200.f,420.f)/Scale;
        if(!FMath::IsNearlyEqual(Height,BoardHeight,.5f)){BoardHeight=Height;BoardSize->SetHeightOverride(Height);}
    }
    RefreshClock+=DeltaTime;
    if(RefreshClock>=.05f){RefreshClock=0;Refresh();}
}

UWidget* UColdSteelGunAssemblyWidget::GenerateRecipeOption(FString Option)
{
    // UComboBoxString retains only TakeWidget(), not the generated UObject.
    // A UUserWidget supplies SObjectWidget's GC reference for both selected content and menu rows.
    auto* Widget=CreateWidget<UColdSteelGunRecipeOptionWidget>(this);
    if(!Widget)return nullptr;
    Widget->Configure(Option,ColdSteelUI::PixelScale(this));
    RecipeOptionWidgets.RemoveAll([](const auto& Entry){return !Entry.IsValid();});
    RecipeOptionWidgets.Add(Widget);
    return Widget;
}
