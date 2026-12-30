#include "ColdSteelGunAssemblyWidget.h"
#include "ColdSteelAmmoPresentation.h"
#include "DevelopmentItemPicker.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "ColdSteelHUDWidget.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelWorkbenchTheme.h"
#include "../Building/CraftingSystem.h"
#include "../Building/GunAssemblySystem.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/GridPanel.h"
#include "Components/GridSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"

void UColdSteelGunAssemblyWidget::BuildAmmoCard(UVerticalBox* Parent,UVerticalBox* ActionParent)
{
    auto* Column=Card(Parent);
    Space(Column->AddChildToVerticalBox(Text(TEXT("弹药制造"),15,false,true)),FMargin(0,0,0,8));
    auto* Description=Text(TEXT("选择弹药后直接制作；常规弹药存入弹药袋，特殊核心弹药存入背包。"),12);
    Description->SetColorAndOpacity(ColdSteelUI::TextSecondary);Space(Column->AddChildToVerticalBox(Description),FMargin(0,0,0,8));
    AmmoChoice=WidgetTree->ConstructWidget<UDevelopmentItemPicker>();
    AmmoChoice->SetPhysicalFontSizes(true);
    TArray<FColdSteelCatalogEntry> Options;
    int32 MaxRows=0;
    if(Crafting&&Model)for(const auto& Recipe:Crafting->AmmoCatalog())
    {
        if(const auto* Type=Model->AmmoType(Recipe.Output))
        {
            if(!Type->Enabled)continue;
            AmmoRecipeIds.Add(Recipe.Id);FColdSteelCatalogEntry Entry;
            Entry.Definition=Recipe.Id.ToString();Entry.Name=Type->Name+(Type->TierName.IsEmpty()?FString():TEXT(" · ")+Type->TierName);
            Entry.Group=Type->GroupName;Entry.GroupOrder=Type->Order;
            Options.Add(MoveTemp(Entry));
            MaxRows=FMath::Max(MaxRows,Recipe.Inputs.Num());
            continue;
        }
        const FColdSteelItem Preview=Model->CreateItem(Recipe.Output);
        if(Preview.Data.IsEmpty())continue;
        AmmoRecipeIds.Add(Recipe.Id);FColdSteelCatalogEntry Entry;
        Entry.Definition=Recipe.Id.ToString();
        const FString Name=ColdSteelInventory::Text(Preview,TEXT("name"));
        Entry.Name=Name.IsEmpty()?Recipe.Output:Name;
        Entry.Group=TEXT("特殊核心弹药");Entry.GroupOrder=99;
        Options.Add(MoveTemp(Entry));
        MaxRows=FMath::Max(MaxRows,Recipe.Inputs.Num());
    }
    Options.StableSort([](const auto& A,const auto& B){return A.GroupOrder<B.GroupOrder;});
    if(!Options.IsEmpty())SelectedAmmoRecipe=FName(*Options[0].Definition);
    AmmoChoice->SetOptions(Options,SelectedAmmoRecipe.ToString(),true);
    AmmoChoice->OnSelectionChanged.AddDynamic(this,&ThisClass::HandleAmmoSelected);
    auto* ChoiceSize=WidgetTree->ConstructWidget<USizeBox>();ChoiceSize->SetContent(AmmoChoice);ButtonSizes.Add(ChoiceSize);
    Space(Column->AddChildToVerticalBox(ChoiceSize),FMargin(0,0,0,10));
    auto* InfoFrame=ColdSteelWorkbenchTheme::BuildInsetFrame(WidgetTree,1.f,InsetFrames,FMargin(10.f,8.f),0.60f,0.90f);
    Space(Column->AddChildToVerticalBox(InfoFrame),FMargin(0,0,0,10));
    auto* InfoCol=WidgetTree->ConstructWidget<UVerticalBox>();InfoFrame->SetContent(InfoCol);
    AmmoDescription=Text(TEXT(""),14);AmmoDescription->SetAutoWrapText(true);
    Space(InfoCol->AddChildToVerticalBox(AmmoDescription),FMargin(0,0,0,6));
    AmmoEffects=Text(TEXT(""),14);AmmoEffects->SetAutoWrapText(true);AmmoEffects->SetColorAndOpacity(ColdSteelUI::Success);
    Space(InfoCol->AddChildToVerticalBox(AmmoEffects),FMargin(0,0,0,6));
    AmmoCompatibility=Text(TEXT(""),12);AmmoCompatibility->SetAutoWrapText(true);AmmoCompatibility->SetColorAndOpacity(ColdSteelUI::TextSecondary);
    InfoCol->AddChildToVerticalBox(AmmoCompatibility);
    // The assembly catalog and ammo compatibility map are immutable for this session.
    for(const auto& Recipe:System->Catalog())
    {
        const auto Item=Model->CreateItem(Recipe.Output);const FString Group=Model->AmmoGroupFor(Item);
        if(Group.IsEmpty())continue;
        FString& Names=AmmoCompatibleWeapons.FindOrAdd(Group);if(!Names.IsEmpty())Names+=TEXT("、");
        Names+=ColdSteelInventory::Text(Item,TEXT("name"));
    }
    auto* StockFrame=ColdSteelWorkbenchTheme::BuildInsetFrame(WidgetTree,1.f,InsetFrames,FMargin(10.f,8.f),0.62f,0.92f);
    Space(Column->AddChildToVerticalBox(StockFrame),FMargin(0,0,0,10));
    auto* StockCol=WidgetTree->ConstructWidget<UVerticalBox>();StockFrame->SetContent(StockCol);
    AmmoStock=Text(TEXT(""),16,true);Space(StockCol->AddChildToVerticalBox(AmmoStock),FMargin(0,0,0,4));
    AmmoStock->SetAutoWrapText(true);
    AmmoCapacity=Text(TEXT(""),12);AmmoCapacity->SetColorAndOpacity(ColdSteelUI::TextSecondary);
    StockCol->AddChildToVerticalBox(AmmoCapacity);
    const float CurScale=FMath::Max(.1f,ColdSteelUI::PixelScale(this));
    auto* BatchRow=WidgetTree->ConstructWidget<UHorizontalBox>();
    Space(Column->AddChildToVerticalBox(BatchRow),FMargin(0,0,0,12));
    auto AddStepButton=[&](const TCHAR* Label,float WidthPx)
    {
        UTextBlock* Caption=nullptr;auto* Entry=Button(Label,Caption);
        auto* Size=WidgetTree->ConstructWidget<USizeBox>();Size->SetWidthOverride(WidthPx/CurScale);Size->SetContent(Entry);ButtonSizes.Add(Size);
        auto* Slot=BatchRow->AddChildToHorizontalBox(Size);Slot->SetVerticalAlignment(VAlign_Center);
        return Entry;
    };
    AmmoMinus=AddStepButton(TEXT("−"),36.f);AmmoMinus->OnClicked.AddDynamic(this,&ThisClass::HandleAmmoMinus);
    auto* BatchTextBox=WidgetTree->ConstructWidget<USizeBox>();BatchTextBox->SetMinDesiredWidth(56.f/CurScale);
    AmmoBatchText=Text(TEXT("1 份"),14,true);AmmoBatchText->SetJustification(ETextJustify::Center);BatchTextBox->SetContent(AmmoBatchText);
    if(auto* BatchSlot=BatchRow->AddChildToHorizontalBox(BatchTextBox))
    {   BatchSlot->SetVerticalAlignment(VAlign_Center);BatchSlot->SetPadding(FMargin(4.f/CurScale,0.f));   }
    AmmoPlus=AddStepButton(TEXT("+"),36.f);AmmoPlus->OnClicked.AddDynamic(this,&ThisClass::HandleAmmoPlus);

    auto AddQuickButton=[&](const TCHAR* Label,bool bFirst)
    {
        UTextBlock* Caption=nullptr;auto* Entry=Button(Label,Caption);
        auto* Size=WidgetTree->ConstructWidget<USizeBox>();Size->SetContent(Entry);ButtonSizes.Add(Size);
        auto* Slot=BatchRow->AddChildToHorizontalBox(Size);Slot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
        Slot->SetVerticalAlignment(VAlign_Center);
        Slot->SetPadding(FMargin((bFirst?8.f:4.f)/CurScale,0.f,0.f,0.f));
        return Entry;
    };
    AmmoBatch1=AddQuickButton(TEXT("×1"),true);AmmoBatch1->OnClicked.AddDynamic(this,&ThisClass::HandleAmmoBatch1);
    AmmoBatch5=AddQuickButton(TEXT("×5"),false);AmmoBatch5->OnClicked.AddDynamic(this,&ThisClass::HandleAmmoBatch5);
    AmmoBatch10=AddQuickButton(TEXT("×10"),false);AmmoBatch10->OnClicked.AddDynamic(this,&ThisClass::HandleAmmoBatch10);
    AmmoMax=AddQuickButton(TEXT("最大"),false);AmmoMax->OnClicked.AddDynamic(this,&ThisClass::HandleAmmoMax);
    Space(Column->AddChildToVerticalBox(ColdSteelWorkbenchTheme::BuildDivider(WidgetTree,1.f,Dividers,0.72f)),FMargin(0,0,0,10));
    auto* AmmoMatHead=WidgetTree->ConstructWidget<UHorizontalBox>();
    Space(Column->AddChildToVerticalBox(AmmoMatHead),FMargin(0,0,0,6));
    auto* AmmoMatTitle=Text(TEXT("所需材料"),14,false,true);
    if(auto* TS=AmmoMatHead->AddChildToHorizontalBox(AmmoMatTitle)){TS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));TS->SetVerticalAlignment(VAlign_Center);}
    auto* Source=Text(ColdSteelWorkbenchTheme::MaterialSourceCaption(false),11.5f);Source->SetColorAndOpacity(ColdSteelUI::TextTertiary);Source->SetJustification(ETextJustify::Right);Source->SetAutoWrapText(false);AmmoMaterialSource=Source;
    if(auto* SS=AmmoMatHead->AddChildToHorizontalBox(Source)){SS->SetVerticalAlignment(VAlign_Center);SS->SetHorizontalAlignment(HAlign_Right);}
    auto* AmmoMatFrame=ColdSteelWorkbenchTheme::BuildInsetFrame(WidgetTree,1.f,InsetFrames,FMargin(12.f,8.f),0.72f,1.f);
    Column->AddChildToVerticalBox(AmmoMatFrame);
    auto* Grid=WidgetTree->ConstructWidget<UGridPanel>();Grid->SetColumnFill(0,1.f);
    AmmoMatFrame->SetContent(Grid);
    auto Cell=[&](UWidget* Widget,int32 Row,int32 Col)
    {
        auto* Slot=Grid->AddChildToGrid(Widget,Row,Col);Slot->SetHorizontalAlignment(Col==0?HAlign_Fill:HAlign_Right);Slot->SetVerticalAlignment(VAlign_Center);
        Slot->SetPadding(FMargin(Col==0?0.f:12.f/FMath::Max(.1f,Scale),4.f/FMath::Max(.1f,Scale),0,4.f/FMath::Max(.1f,Scale)));MaterialCellSlots.Add(Slot);
    };
    const TCHAR* Headers[]={TEXT("材料"),TEXT("库存 / 需要"),TEXT("状态")};
    for(int32 I=0;I<3;++I){auto* Label=Text(Headers[I],12);Label->SetColorAndOpacity(ColdSteelUI::TextSecondary);Cell(Label,0,I);if(I==1)AmmoMaterialQuantityHeader=Label;}
    if(auto* TblDivSlot=Grid->AddChildToGrid(ColdSteelWorkbenchTheme::BuildDivider(WidgetTree,1.f,Dividers,0.55f),1,0))
    {TblDivSlot->SetColumnSpan(3);TblDivSlot->SetHorizontalAlignment(HAlign_Fill);TblDivSlot->SetVerticalAlignment(VAlign_Center);TblDivSlot->SetPadding(FMargin(0.f,3.f,0.f,4.f));}
    for(int32 I=0;I<MaxRows;++I)
    {
        FMaterialRow Row;auto* Name=Text(TEXT(""),14);Row.Name=Name;
        auto* Amount=WidgetTree->ConstructWidget<UHorizontalBox>();Row.Amount=Amount;
        auto* Owned=Text(TEXT(""),14,true);Row.Owned=Owned;
        auto* Separator=Text(TEXT(" / "),14,true);Row.Separator=Separator;
        auto* Required=Text(TEXT(""),14,true);Row.Required=Required;
        Separator->SetColorAndOpacity(ColdSteelUI::TextSecondary);Required->SetColorAndOpacity(ColdSteelUI::TextSecondary);
        for(auto* Number:{Owned,Separator,Required}){Number->SetAutoWrapText(false);Amount->AddChildToHorizontalBox(Number)->SetVerticalAlignment(VAlign_Center);}
        auto* State=Text(TEXT(""),14);Row.State=State;State->SetAutoWrapText(false);
        Cell(Name,I+2,0);Cell(Amount,I+2,1);Cell(State,I+2,2);AmmoMaterialRows.Add(Row);
    }
    UTextBlock* Caption=nullptr;AmmoAction=Button(TEXT("制作弹药"),Caption);AmmoActionLabel=Caption;
    AmmoAction->OnClicked.AddDynamic(this,&ThisClass::HandleAmmoCraft);
    auto* ActionSize=WidgetTree->ConstructWidget<USizeBox>();ActionSize->SetContent(AmmoAction);ButtonSizes.Add(ActionSize);
    AmmoStatus=Text(TEXT(""),14);AmmoStatus->SetAutoWrapText(true);AmmoStatus->SetColorAndOpacity(ColdSteelUI::TextSecondary);
    Space(ActionParent->AddChildToVerticalBox(AmmoStatus),FMargin(0,0,0,8));
    ActionParent->AddChildToVerticalBox(ActionSize);
}

void UColdSteelGunAssemblyWidget::RefreshAmmoCard()
{
    if(!bAmmoDirty||!AmmoAction||!Model||!Crafting)return;bAmmoDirty=false;
    auto Set=[](UTextBlock* Label,const FString& Value){if(Label&&Label->GetText().ToString()!=Value)Label->SetText(FText::FromString(Value));};
    const auto* R=Crafting->Find(SelectedAmmoRecipe);
    const auto* Type=R?Model->AmmoType(R->Output):nullptr;
    const FColdSteelItem NonPouchItem=(R&&!Type)?Model->CreateItem(R->Output):FColdSteelItem();
    const bool bNonPouchAmmo=R&&!Type&&!NonPouchItem.Data.IsEmpty();
    const bool Available=R&&((Type&&Type->Enabled)||bNonPouchAmmo);
    const bool Free=UDevelopmentTuningSubsystem::IsFreeCrafting(Model);
    const bool bInTown=ColdSteelWorkbenchTheme::IsInTownSupply(this);
    if(SupplyPill&&SupplyPillLabel)
    {
        ColdSteelWorkbenchTheme::UpdateSupplyPill(SupplyPill,SupplyPillLabel,bInTown,FMath::Max(.1f,Scale));
    }
    Set(AmmoMaterialQuantityHeader.Get(),Free?TEXT("库存 / 本次消耗"):TEXT("库存 / 需要"));
    Set(AmmoMaterialSource.Get(),Free?TEXT("免材料制作 · 不扣背包或仓库材料"):ColdSteelWorkbenchTheme::MaterialSourceCaption(bInTown));
    AmmoChoice->SetIsEnabled(CanInteract()&&!AmmoRecipeIds.IsEmpty());
    AmmoMaxBatch=Available?Crafting->MaxCraftable(Model,*R):0;
    AmmoBatch=FMath::Clamp<int64>(AmmoBatch,1,FMath::Max<int64>(1,AmmoMaxBatch));
    Set(AmmoBatchText,FString::Printf(TEXT("%lld 份"),AmmoBatch));
    Set(AmmoCapacity,FString::Printf(TEXT("当前最多可制作 %lld 份 · 单次上限 99 份"),AmmoMaxBatch));
    AmmoMinus->SetIsEnabled(CanInteract()&&Available&&AmmoBatch>1);
    AmmoPlus->SetIsEnabled(CanInteract()&&Available&&AmmoBatch<AmmoMaxBatch);
    if(AmmoBatch1)AmmoBatch1->SetIsEnabled(CanInteract()&&Available&&AmmoMaxBatch>=1);
    if(AmmoBatch5)AmmoBatch5->SetIsEnabled(CanInteract()&&Available&&AmmoMaxBatch>=5);
    if(AmmoBatch10)AmmoBatch10->SetIsEnabled(CanInteract()&&Available&&AmmoMaxBatch>=10);
    AmmoMax->SetIsEnabled(CanInteract()&&Available&&AmmoMaxBatch>0&&AmmoBatch!=AmmoMaxBatch);
    FString Reason;
    bool Can=Available;
    for(int32 I=0;I<AmmoMaterialRows.Num();++I)
    {
        const auto& Row=AmmoMaterialRows[I];const bool Show=Available&&R->Inputs.IsValidIndex(I);
        for(UWidget* W:{static_cast<UWidget*>(Row.Name.Get()),static_cast<UWidget*>(Row.Amount.Get()),static_cast<UWidget*>(Row.State.Get())})W->SetVisibility(Show?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
        if(!Show)continue;
        const auto& Cost=R->Inputs[I];const int64 Have=Model->CountMaterial(Cost.Item),Need=Cost.Count*AmmoBatch;
        const FString Name=ColdSteelInventory::Text(Model->CreateItem(Cost.Item),TEXT("name"));
        Set(Row.Name.Get(),Name);Set(Row.Owned.Get(),FString::Printf(TEXT("%lld"),Have));Set(Row.Required.Get(),FString::Printf(TEXT("%lld"),Free?int64(0):Need));
        Row.Owned->SetColorAndOpacity(Free||Have>=Need?ColdSteelUI::Success:ColdSteelUI::Danger);
        Set(Row.State.Get(),Free?TEXT("免消耗"):Have>=Need?TEXT("充足"):TEXT("不足"));
    }
    if(Available)
    {
        if(Type)
        {
            const int64 Have=Model->PouchCount(R->Output);
            Can=Crafting->CanCraft(*R,AmmoBatch,Reason);
            Set(AmmoStock,FString::Printf(TEXT("弹药袋 %lld 发 · 每次制作 %lld 发"),Have,R->OutputCount));
            Set(AmmoActionLabel,FString::Printf(TEXT("制作 %lld 发"),R->OutputCount*AmmoBatch));
            Set(AmmoDescription,Type->Description);
            FString Effects=FString::Printf(TEXT("伤害倍率 ×%.2f · 物理护甲忽略 %.0f%%"),Type->DamageMultiplier,Type->PhysicalArmorPenetration*100.f);
            if(Type->ProjectileCount>0)Effects+=FString::Printf(TEXT("\n%s · 射程倍率 ×%.2f"),*ColdSteelAmmo::CountText(*Type),Type->RangeMultiplier);
            Set(AmmoEffects,Effects);
            const FString Names=AmmoCompatibleWeapons.FindRef(Type->Group);
            Set(AmmoCompatibility,TEXT("适配枪械：")+(Names.IsEmpty()?FString(TEXT("暂无已接入枪械")):Names));
        }
        else
        {
            int64 BagHave=0;
            for(const FColdSteelItem& It:Model->Items())
                if(It.Definition==R->Output&&(It.Place==0||It.Place==ColdSteelInventory::ColdSteelCompartment::Place)&&It.Count>0)
                    BagHave+=It.Count;
            const FString Unit=ColdSteelInventory::Text(NonPouchItem,TEXT("inventory_unit"));
            const FString UnitLabel=Unit.IsEmpty()?TEXT("个"):Unit;
            Can=Crafting->CanCraft(*R,AmmoBatch,Reason);
            Set(AmmoStock,FString::Printf(TEXT("随身背包 %lld %s · 每次制作 %lld %s（占背包 1×1 · 堆叠 100 · 不进弹药带）"),
                BagHave,*UnitLabel,R->OutputCount,*UnitLabel));
            Set(AmmoActionLabel,FString::Printf(TEXT("制作 %lld %s"),R->OutputCount*AmmoBatch,*UnitLabel));
            Set(AmmoDescription,ColdSteelInventory::Text(NonPouchItem,TEXT("desc")));
            if(R->Output==TEXT("g18_pulse_marker"))
            {
                Set(AmmoEffects,TEXT("标记 10 秒 · 敌人受到伤害 +15% · 追踪弹可暴击\n硬表面可标记着弹点。发射后切回原开火模式。"));
                Set(AmmoCompatibility,TEXT("适配挂件　智能标记子弹发射器（仅限手枪）"));
            }
            else if(R->Output==TEXT("astral_orrery_core"))
            {
                Set(AmmoEffects,TEXT("星陨电浆炮专用充能核心 · 长按 1.5s 发射消耗 1 枚（不消耗枪膛 5.56mm 子弹）\n高额智/精电浆爆炸（随武器强化成长 · 自带 15% 魔穿 · 直击要害必暴击）"));
                Set(AmmoCompatibility,TEXT("适配枪械：M16A2（星陨仪轨 · 精密星图枪身系统）"));
            }
            else
            {
                Set(AmmoEffects,TEXT("特殊弹药 · 成品存入随身背包，不进入弹药带"));
                Set(AmmoCompatibility,TEXT("适配枪械：特殊改造枪械"));
            }
        }
    }
    else{Set(AmmoStock,TEXT("暂无可制作弹药"));Set(AmmoActionLabel,TEXT("制作弹药"));Set(AmmoDescription,TEXT(""));Set(AmmoEffects,TEXT(""));Set(AmmoCompatibility,TEXT(""));Reason=TEXT("弹药配方未就绪");}
    AmmoAction->SetIsEnabled(CanInteract()&&Can&&AmmoMaxBatch>0);
    ColdSteelWorkbenchTheme::SyncPrimaryButtonInk(AmmoAction,AmmoActionLabel);
    Set(AmmoStatus,bTransactionPending?TEXT("等待服务器确认制作结果…"):!AmmoNotice.IsEmpty()?AmmoNotice:!Reason.IsEmpty()?Reason:Free?TEXT("免材料制作 · 点击即可制作"):TEXT("材料充足 · 点击即可制作"));
}
void UColdSteelGunAssemblyWidget::HandleAmmoSelected(const FString& RecipeId)
{
    const FName Id(*RecipeId);
    if(!CanInteract()||!bAmmoPage||!AmmoRecipeIds.Contains(Id)){AmmoChoice->SetSelectedOption(SelectedAmmoRecipe.ToString());return;}
    SelectedAmmoRecipe=Id;AmmoBatch=1;AmmoNotice.Reset();bAmmoDirty=true;RefreshAmmoCard();
}
void UColdSteelGunAssemblyWidget::HandleAmmoCraft()
{
    if(!CanInteract()||!bAmmoPage||!HUD||!HUD->IsWorkbenchOpen()||!HUD->GunAssemblyStation()||!Crafting||!Model)return;
    const auto* R=Crafting->Find(SelectedAmmoRecipe);if(!R)return;
    AmmoNotice.Reset();
    Crafting->Craft(R->Id,AmmoBatch,AmmoNotice,HUD->GunAssemblyStation());
    bAmmoDirty=true;bMaterialsDirty=true;Refresh();
}
void UColdSteelGunAssemblyWidget::SetAmmoBatch(int64 Batch)
{
    if(!CanInteract()||!bAmmoPage)return;
    AmmoBatch=FMath::Clamp<int64>(Batch,1,FMath::Max<int64>(1,AmmoMaxBatch));
    AmmoNotice.Reset();bAmmoDirty=true;RefreshAmmoCard();
}
void UColdSteelGunAssemblyWidget::HandleAmmoMinus(){SetAmmoBatch(AmmoBatch-1);}
void UColdSteelGunAssemblyWidget::HandleAmmoPlus(){SetAmmoBatch(AmmoBatch+1);}
void UColdSteelGunAssemblyWidget::HandleAmmoMax(){SetAmmoBatch(AmmoMaxBatch);}
void UColdSteelGunAssemblyWidget::HandleAmmoBatch1(){SetAmmoBatch(1);}
void UColdSteelGunAssemblyWidget::HandleAmmoBatch5(){SetAmmoBatch(5);}
void UColdSteelGunAssemblyWidget::HandleAmmoBatch10(){SetAmmoBatch(10);}
