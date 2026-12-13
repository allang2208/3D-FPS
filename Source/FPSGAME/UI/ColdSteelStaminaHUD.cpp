#include "ColdSteelHUDWidget.h"
#include "../FPSGAMEPlayerController.h"
#include "../WorldGeneration/VillageSiegeControl.h"
#include "../Movement/HorseRiderComponent.h"
#include "../Movement/StableRidingHorse.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelResourceMeter.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelVitalsSlate.h"
#include "Blueprint/WidgetTree.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/GridPanel.h"
#include "Components/GridSlot.h"
#include "Components/NativeWidgetHost.h"
#include "Components/SizeBox.h"
#include "Components/ScaleBox.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/TextBlock.h"
#include "Components/ProgressBar.h"
#include "Engine/GameInstance.h"
#include "GameFramework/Pawn.h"
#include "../Weapons/RuneSwordComponent.h"
#include "../Weapons/Kukri/KukriWeaponComponent.h"
#include "../Weapons/Kukri/KukriDecisiveComponent.h"
#include "../Production/ProductionToolComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Weapons/WeaponBipodDeploymentComponent.h"
#include "../Weapons/AKMGunShieldComponent.h"
#include "../Skills/FPSElectricMagicComponent.h"
#include "../Monsters/BoundCongregateCaptureComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"

namespace
{
FString FormatStamina(float Current,float Maximum)
{
    return FString::Printf(TEXT("%.1f / %.0f"),Current,Maximum);
}
}

void UColdSteelHUDWidget::BuildStamina(UCanvasPanel* Root)
{
    auto* Tracks=WidgetTree->ConstructWidget<UGridPanel>();
    Tracks->SetVisibility(ESlateVisibility::HitTestInvisible);
    Tracks->SetColumnFill(0,0.f);
    Tracks->SetColumnFill(1,1.f);
    Tracks->SetRowFill(1,1.f);
    StaminaSlot=Root->AddChildToCanvas(Tracks);
    StaminaSlot->SetAnchors(FAnchors(.5f,1));StaminaSlot->SetAlignment(FVector2D(.5f,1));StaminaSlot->SetZOrder(29);

    // Plate-less stamina tracks (user rule 2026-11-29: no background container).
    // Column 0: shadowed vector glyph, Column 1: flexible sculpted meter, Column 2: numeric readout.
    const auto AddTrack=[&](int32 Row,const TCHAR* GlyphName,EColdSteelVitalsGlyphKind GlyphKind,
        TObjectPtr<USizeBox>& TrackSize,TObjectPtr<UColdSteelResourceMeter>& Meter,TObjectPtr<UTextBlock>& Value)
    {
        auto* GlyphSize=WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(),GlyphName);
        auto* GlyphHost=WidgetTree->ConstructWidget<UNativeWidgetHost>();
        GlyphHost->SetContent(SNew(SColdSteelVitalsGlyph).Kind(GlyphKind));
        GlyphSize->SetContent(GlyphHost);
        auto* GlyphSlot=Tracks->AddChildToGrid(GlyphSize,Row,0);
        GlyphSlot->SetHorizontalAlignment(HAlign_Center);
        GlyphSlot->SetVerticalAlignment(VAlign_Center);

        TrackSize=WidgetTree->ConstructWidget<USizeBox>();
        auto* TrackSlot=Tracks->AddChildToGrid(TrackSize,Row,1);
        TrackSlot->SetHorizontalAlignment(HAlign_Fill);
        TrackSlot->SetVerticalAlignment(VAlign_Center);
        Meter=WidgetTree->ConstructWidget<UColdSteelResourceMeter>();
        TrackSize->SetContent(Meter);

        Value=WidgetTree->ConstructWidget<UTextBlock>();
        Value->SetJustification(ETextJustify::Right);
        Value->SetAutoWrapText(false);
        Value->SetShadowOffset(FVector2D(1,1));
        Value->SetShadowColorAndOpacity(FLinearColor(0,0,0,.85f));
        auto* NumberSlot=Tracks->AddChildToGrid(Value,Row,2);
        NumberSlot->SetHorizontalAlignment(HAlign_Right);
        NumberSlot->SetVerticalAlignment(VAlign_Center);
    };
    AddTrack(0,TEXT("MountStaminaGlyphSize"),EColdSteelVitalsGlyphKind::MountStamina,MountStaminaMeterSize,MountStaminaMeter,MountStaminaText);
    AddTrack(1,TEXT("PlayerStaminaGlyphSize"),EColdSteelVitalsGlyphKind::Stamina,StaminaMeterSize,StaminaMeter,StaminaValue);
    if(auto* MountGlyph=Cast<USizeBox>(WidgetTree->FindWidget(TEXT("MountStaminaGlyphSize"))))
        MountGlyph->SetVisibility(ESlateVisibility::Collapsed);
    MountStaminaMeterSize->SetVisibility(ESlateVisibility::Collapsed);
    MountStaminaText->SetVisibility(ESlateVisibility::Collapsed);
    DisplayedStaminaMount.Reset();
    StaminaLayoutScale=0.f;

    // Plate-less AKM Legendary Magic-Crystal Gun Shield energy bar (anchored directly above StaminaSlot).
    GunShieldBarGrid=WidgetTree->ConstructWidget<UGridPanel>();
    GunShieldBarGrid->SetVisibility(ESlateVisibility::Collapsed);
    GunShieldBarGrid->SetColumnFill(0,0.f);
    GunShieldBarGrid->SetColumnFill(1,1.f);
    GunShieldBarGrid->SetColumnFill(2,0.f);
    GunShieldBarGrid->SetRowFill(0,1.f);
    GunShieldSlot=Root->AddChildToCanvas(GunShieldBarGrid);
    GunShieldSlot->SetAnchors(FAnchors(.5f,1));GunShieldSlot->SetAlignment(FVector2D(.5f,1));GunShieldSlot->SetZOrder(29);
    {
        GunShieldGlyphSize=WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(),TEXT("GunShieldGlyphSize"));
        auto* GlyphHost=WidgetTree->ConstructWidget<UNativeWidgetHost>();
        GunShieldGlyphWidget=SNew(SColdSteelVitalsGlyph).Kind(EColdSteelVitalsGlyphKind::GunShield);
        GlyphHost->SetContent(GunShieldGlyphWidget.ToSharedRef());
        GunShieldGlyphSize->SetContent(GlyphHost);
        auto* GSlot=GunShieldBarGrid->AddChildToGrid(GunShieldGlyphSize,0,0);
        GSlot->SetHorizontalAlignment(HAlign_Center);GSlot->SetVerticalAlignment(VAlign_Center);

        GunShieldMeterSize=WidgetTree->ConstructWidget<USizeBox>();
        auto* TSlot=GunShieldBarGrid->AddChildToGrid(GunShieldMeterSize,0,1);
        TSlot->SetHorizontalAlignment(HAlign_Fill);TSlot->SetVerticalAlignment(VAlign_Center);
        GunShieldMeter=WidgetTree->ConstructWidget<UColdSteelResourceMeter>();
        GunShieldMeter->SetSemanticGhostTrail(true);
        GunShieldMeter->SetShieldRatio(0.f);
        GunShieldMeterSize->SetContent(GunShieldMeter);

        GunShieldValueText=WidgetTree->ConstructWidget<UTextBlock>();
        GunShieldValueText->SetJustification(ETextJustify::Right);
        GunShieldValueText->SetAutoWrapText(false);
        GunShieldValueText->SetShadowOffset(FVector2D(1,1));
        GunShieldValueText->SetShadowColorAndOpacity(FLinearColor(0,0,0,.85f));
        auto* NSlot=GunShieldBarGrid->AddChildToGrid(GunShieldValueText,0,2);
        NSlot->SetHorizontalAlignment(HAlign_Right);NSlot->SetVerticalAlignment(VAlign_Center);
    }
    DisplayedGunShield=FIntPoint(-1,-1);
    DisplayedGunShieldMode=-1;

    auto* Hints=WidgetTree->ConstructWidget<UVerticalBox>();Hints->SetVisibility(ESlateVisibility::HitTestInvisible);
    BottomHintsSlot=Root->AddChildToCanvas(Hints);
    BottomHintsSlot->SetAnchors(FAnchors(.5f,1));BottomHintsSlot->SetAlignment(FVector2D(.5f,1));BottomHintsSlot->SetZOrder(29);
    BottomHintRows.Reset();
    const auto AddHint=[&]()
    {
        auto* Height=WidgetTree->ConstructWidget<USizeBox>();
        Hints->AddChildToVerticalBox(Height)->SetHorizontalAlignment(HAlign_Fill);BottomHintRows.Add(Height);
        auto* Fit=WidgetTree->ConstructWidget<UScaleBox>();Fit->SetStretch(EStretch::ScaleToFit);Fit->SetStretchDirection(EStretchDirection::DownOnly);Height->SetContent(Fit);
        auto* Text=WidgetTree->ConstructWidget<UTextBlock>();Fit->SetContent(Text);
        Text->SetJustification(ETextJustify::Center);Text->SetAutoWrapText(false);
        Text->SetShadowOffset(FVector2D(1,1));Text->SetShadowColorAndOpacity(FLinearColor(0,0,0,.8f));
        Text->SetVisibility(ESlateVisibility::Collapsed);Height->SetVisibility(ESlateVisibility::Collapsed);return Text;
    };
    // Fixed top-to-bottom order. Collapsed rows relinquish their space; the container grows upward.
    CaptureEscapeHint=AddHint();DecisiveMainHint=AddHint();DecisiveOffhandHint=AddHint();DashAttackReadyText=AddHint();
    DisplayedMountStamina=FIntPoint(-1,-1);
    CaptureEscapeHint->SetColorAndOpacity(ColdSteelUI::Warning);
    DisplayedCaptureEscapeHits=INDEX_NONE;
    UpdateStaminaLayout(GetCachedGeometry());RefreshStamina();
}
void UColdSteelHUDWidget::UpdateStaminaLayout(const FGeometry& Geometry)
{
    if(!StaminaSlot)return;
    const float S=ColdSteelUI::PixelScale(this);
    FVector2D View=Geometry.GetLocalSize();if(View.X<100)View=UWidgetLayoutLibrary::GetViewportSize(this)/S;
    if(View.X<100)return;
    const float HotbarHeight=HotbarCanvasSlot?HotbarCanvasSlot->GetSize().Y:66/S;
    const float Bottom=HotbarCanvasSlot?-HotbarCanvasSlot->GetPosition().Y:12/S;
    const FVector2D StaminaPos(0,-Bottom-FMath::Max(HotbarHeight,66/S)-10/S);
    if(!StaminaSlot->GetPosition().Equals(StaminaPos,.05f))StaminaSlot->SetPosition(StaminaPos);
    const auto* HintPawn=GetOwningPlayerPawn();
    const auto* HintHealth=HintPawn?HintPawn->FindComponentByClass<UFPSCombatHealthComponent>():nullptr;
    const bool ShowCombatHints=HintPawn&&!(HintHealth&&HintHealth->IsDead())&&!bInventoryOpen&&!bExternalDrawerOpen;
    if(DashAttackReadyText)
    {
        // Share the existing action hint row; read actual deployment state,
        // without running support traces or a second progress timer in the HUD.
        auto* Pawn=GetOwningPlayerPawn();const auto* Character=Cast<AFPSGAMECharacter>(Pawn);
        const auto* Bipod=Character?Character->BipodDeployment.Get():nullptr;
        const auto State=Bipod?Bipod->GetDeploymentState():EWeaponBipodDeploymentState::Unavailable;
        FString ActionHint;bool Complete=false;float PreparationProgress=0.f;
        const float CowboyHintOpacity=Character?Character->GetCowboyReloadHintOpacity():0.f;
        const auto* Electric=Pawn?Pawn->FindComponentByClass<UFPSElectricMagicComponent>():nullptr;
        const bool bChargingLance=Electric&&Electric->IsCharging();
        const auto* PC=GetOwningPlayer<AFPSGAMEPlayerController>();
        const auto* Siege=PC?PC->GetSiegeControl():nullptr;
        const auto* Station=Siege?Siege->OperatedStation():nullptr;
        if(Station)
        {
            if(Station->GetReloadProgress(PreparationProgress))
            {
                Complete=PreparationProgress>=1.f;
                ActionHint=Complete?FString::Printf(TEXT("%s完成"),Station->ReloadActionName()):
                    FString::Printf(TEXT("%s  %d%%"),Station->ReloadActionName(),FMath::FloorToInt(PreparationProgress*100.f));
            }
        }
        else if(bChargingLance)
        {
            const float Over=Electric->LanceOverchargeFraction();
            if(Over>0.f)
            {
                PreparationProgress=Over;Complete=Over>=1.f;
                const int32 Pct=FMath::RoundToInt(Electric->LanceOverchargeDamageMultiplier()*100.f);
                ActionHint=Complete?FString::Printf(TEXT("过充完毕  %d%%（穿墙·强晕）"),Pct):FString::Printf(TEXT("雷枪过充  %d%%"),Pct);
            }
            else
            {
                PreparationProgress=Electric->LanceChargeFraction();Complete=PreparationProgress>=1.f;
                ActionHint=Complete?(Electric->HasOverchargeCore()?TEXT("满充就绪 · 继续蓄力过充"):TEXT("已充能完毕")):FString::Printf(TEXT("雷枪充能  %d%%"),FMath::FloorToInt(PreparationProgress*100.f));
            }
        }
        else if(CowboyHintOpacity>0.f)
        {
            ActionHint=TEXT("已自动换弹");Complete=true;PreparationProgress=1.f;
        }
        else if(State==EWeaponBipodDeploymentState::Deploying || State==EWeaponBipodDeploymentState::Deployed)
        {
            Complete=State==EWeaponBipodDeploymentState::Deployed;
            PreparationProgress=Complete?1.f:FMath::Clamp(Bipod->GetDeploymentBlend(),0.f,1.f);
            const int32 Percent=FMath::Clamp(FMath::FloorToInt(Bipod->GetDeploymentBlend()*100.f),0,99);
            ActionHint=Complete?TEXT("已部署脚架"):FString::Printf(TEXT("部署脚架  %d%%"),Percent);
        }
        else
        {
            const auto* Sword=Pawn?Pawn->FindComponentByClass<URuneSwordComponent>():nullptr;
            const auto* Tool=Pawn?Pawn->FindComponentByClass<UProductionToolComponent>():nullptr;
            const auto* HeavyKukri=Pawn?Pawn->FindComponentByClass<UKukriWeaponComponent>():nullptr;
            const float Charge=FMath::Clamp(Tool&&Tool->IsEquipped()?Tool->HeavyChargeFraction():
                HeavyKukri&&HeavyKukri->IsEquipped()?HeavyKukri->HeavyChargeFraction():Sword?Sword->HeavyChargeFraction():0.f,0.f,1.f);
            if(Charge>0.f)
            {
                Complete=Charge>=1.f;PreparationProgress=Charge;
                const int32 Percent=FMath::Clamp(FMath::FloorToInt(Charge*100.f),0,99);
                ActionHint=Complete?TEXT("重击蓄力完成 · 100%")
                    :FString::Printf(TEXT("重击蓄力  %d%%"),Percent);
            }
            else
            {
                const auto* Kukri=Pawn?Pawn->FindComponentByClass<UKukriWeaponComponent>():nullptr;
                const float Ready=Tool&&Tool->IsEquipped()?Tool->DashReadyFraction():
                    Kukri&&Kukri->IsEquipped()?Kukri->DashReadyFraction():Sword?Sword->DashReadyFraction():0.f;
                Complete=Ready>=1.f;PreparationProgress=FMath::Clamp(Ready,0.f,1.f);
                if(Ready>0.f)
                    ActionHint=Complete
                        ?(Character&&Character->IsSprinting()?TEXT("冲刺攻击就绪 · 左键"):TEXT("冲刺攻击就绪 · 保持 Shift"))
                        :FString::Printf(TEXT("冲刺攻击准备  %.0f%%"),Ready*100.f);
            }
        }
        const ESlateVisibility DashVis=!ShowCombatHints||ActionHint.IsEmpty()?ESlateVisibility::Collapsed:ESlateVisibility::HitTestInvisible;
        if(DashAttackReadyText->GetVisibility()!=DashVis)DashAttackReadyText->SetVisibility(DashVis);
        if(DashVis!=ESlateVisibility::Collapsed)
        {
            const float DashAlpha=!Station&&!bChargingLance&&CowboyHintOpacity>0.f?CowboyHintOpacity:1.f;
            if(!FMath::IsNearlyEqual(DashAttackReadyText->GetRenderOpacity(),DashAlpha,1e-3f))DashAttackReadyText->SetRenderOpacity(DashAlpha);
            const FText Hint=FText::FromString(ActionHint);
            if(!DashAttackReadyText->GetText().EqualTo(Hint))DashAttackReadyText->SetText(Hint);
            // Shared readiness ramp: red -> yellow -> blue -> green at equal progress intervals.
            const FLinearColor DashColor=ColdSteelUI::ActionProgressColor(PreparationProgress);
            if(!DashAttackReadyText->GetColorAndOpacity().GetSpecifiedColor().Equals(DashColor,1e-3f))DashAttackReadyText->SetColorAndOpacity(DashColor);
        }
    }
    const auto* Pendant=HintPawn?HintPawn->FindComponentByClass<UKukriDecisiveComponent>():nullptr;
    for(int32 Hand=0;Hand<2;++Hand)
    {
        auto* Text=Hand==0?DecisiveMainHint.Get():DecisiveOffhandHint.Get();if(!Text)continue;
        float Progress=0.f;
        const bool Show=ShowCombatHints&&Pendant&&Pendant->PreparationForHand(Hand!=0,Progress);
        const ESlateVisibility ShowVis=Show?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed;
        if(Text->GetVisibility()!=ShowVis)Text->SetVisibility(ShowVis);
        if(!Show)continue;
        const TCHAR* HandName=Hand==0?TEXT("主手"):TEXT("副手");
        const FText Hint=FText::FromString(Progress>=1.f
            ?FString::Printf(TEXT("%s · 藏锋就绪 · 一决待发"),HandName)
            :FString::Printf(TEXT("%s · 藏锋蓄势  %d%%"),HandName,FMath::Clamp(FMath::FloorToInt(Progress*100.f),0,99)));
        if(!Text->GetText().EqualTo(Hint))Text->SetText(Hint);
        const FLinearColor DecisiveColor=FMath::Lerp(FLinearColor(.25f,.75f,.85f),FLinearColor(.3f,.56f,1.f),Progress);
        if(!Text->GetColorAndOpacity().GetSpecifiedColor().Equals(DecisiveColor,1e-3f))Text->SetColorAndOpacity(DecisiveColor);
    }
    if(CaptureEscapeHint)
    {
        const auto* Pawn=GetOwningPlayerPawn();
        const auto* Capture=Pawn?Pawn->FindComponentByClass<UBoundCongregateCaptureComponent>():nullptr;
        const bool Show=ShowCombatHints&&Capture&&Capture->IsHeld();
        const ESlateVisibility CaptureVis=Show?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed;
        if(CaptureEscapeHint->GetVisibility()!=CaptureVis)CaptureEscapeHint->SetVisibility(CaptureVis);
        if(Show)
        {
            const int32 Hits=Capture->GetEscapeHits();
            DisplayedCaptureEscapeHits=Hits;
            const FText Hint=FText::Format(NSLOCTEXT("ColdSteelHUD","TentacleEscapeHintV30",
                "缠绕 · F 挣脱 {0}/{1} · 射击触手 {2}/{3}"),FText::AsNumber(Hits),
                FText::AsNumber(UBoundCongregateCaptureComponent::RequiredEscapeHits),
                FText::AsNumber(FMath::CeilToInt(Capture->GetTentacleHealth())),
                FText::AsNumber(FMath::CeilToInt(Capture->GetTentacleMaxHealth())));
            if(!CaptureEscapeHint->GetText().EqualTo(Hint))CaptureEscapeHint->SetText(Hint);
        }
        else DisplayedCaptureEscapeHits=INDEX_NONE;
    }
    auto* Mount=ShowCombatHints?UHorseRiderComponent::MountOf(HintPawn):nullptr;
    const bool ShowMount=Mount!=nullptr;
    if(ShowMount!=(MountStaminaMeterSize->GetVisibility()!=ESlateVisibility::Collapsed))
    {
        const auto MountRowVisibility=ShowMount?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed;
        if(auto* MountGlyph=Cast<USizeBox>(WidgetTree->FindWidget(TEXT("MountStaminaGlyphSize"))))
            MountGlyph->SetVisibility(MountRowVisibility);
        MountStaminaMeterSize->SetVisibility(MountRowVisibility);
        MountStaminaText->SetVisibility(MountRowVisibility);
        CastChecked<UGridPanel>(MountStaminaText->GetParent())->SetRowFill(0,ShowMount?1.f:0.f);
        DisplayedMountStamina=FIntPoint(-1,-1);
    }
    if(Mount)
    {
        if(DisplayedStaminaMount.Get()!=Mount || DisplayedMountStamina.X<0)
        {
            MountStaminaMeter->ResetAnimation();
            DisplayedStaminaMount=Mount;
        }
        const float Current=Mount->GetStamina(),Maximum=Mount->GetMaximumStamina();
        const float Ratio=Current/FMath::Max(1.f,Maximum);
        MountStaminaMeter->SetSemanticValue(Ratio,ColdSteelUI::MountStamina,ColdSteelUI::MountStaminaDeep,false);
        const FIntPoint Numbers(FMath::RoundToInt(Current*10.f),FMath::RoundToInt(Maximum));
        if(DisplayedMountStamina!=Numbers)
        {
            DisplayedMountStamina=Numbers;
            MountStaminaText->SetText(FText::FromString(FormatStamina(Current,Maximum)));
        }
        const FLinearColor& NumberColor=Ratio<=.25f?ColdSteelUI::Warning:ColdSteelUI::TextPrimary;
        if(MountStaminaText->GetColorAndOpacity().GetSpecifiedColor()!=NumberColor)
            MountStaminaText->SetColorAndOpacity(NumberColor);
    }
    const UTextBlock* HintTexts[]={CaptureEscapeHint.Get(),DecisiveMainHint.Get(),DecisiveOffhandHint.Get(),DashAttackReadyText.Get()};
    int32 VisibleRows=0;
    for(int32 I=0;I<BottomHintRows.Num();++I)
    {
        auto* Row=BottomHintRows[I].Get();
        const bool Visible=HintTexts[I]&&HintTexts[I]->GetVisibility()!=ESlateVisibility::Collapsed;
        const ESlateVisibility RowVis=Visible?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed;
        if(Row->GetVisibility()!=RowVis)Row->SetVisibility(RowVis);
        VisibleRows+=Visible?1:0;
    }
    const float TrackHeight=22.f/S;
    const FVector2D TracksSize(FMath::Min(360.f/S,FMath::Max(1.f,View.X-24/S)),TrackHeight*(ShowMount?2.f:1.f));
    if(StaminaSlot->GetSize()!=TracksSize)StaminaSlot->SetSize(TracksSize);

    // AKM Legendary Magic-Crystal Gun Shield bottom energy bar (sits cleanly above StaminaSlot)
    const auto* GunShield=HintPawn?HintPawn->FindComponentByClass<UAKMGunShieldComponent>():nullptr;
    const bool ShowGunShield=ShowCombatHints&&!bMinigameHUDHidden&&GunShield&&GunShield->IsEquipped()&&GunShieldBarGrid&&GunShieldSlot;
    float ExtraShieldStackHeight=0.f;
    if(GunShieldBarGrid&&GunShieldSlot)
    {
        const ESlateVisibility ShieldVis=ShowGunShield?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed;
        if(GunShieldBarGrid->GetVisibility()!=ShieldVis)
        {
            GunShieldBarGrid->SetVisibility(ShieldVis);
            if(ShowGunShield&&GunShieldMeter)GunShieldMeter->ResetAnimation();
            DisplayedGunShield=FIntPoint(-1,-1);
            DisplayedGunShieldMode=-1;
        }
        if(ShowGunShield&&GunShieldMeter&&GunShieldValueText)
        {
            // Match Stamina bar's exact sleek proportions (360px wide x 11px tall sculpted bar)
            const float ShieldHeight=22.f/S;
            const float ShieldGap=5.f/S;
            ExtraShieldStackHeight=ShieldHeight+ShieldGap;
            const FVector2D ShieldSize(TracksSize.X,ShieldHeight);
            const FVector2D ShieldPos=StaminaSlot->GetPosition()-FVector2D(0,TracksSize.Y+ShieldGap);
            if(!GunShieldSlot->GetPosition().Equals(ShieldPos,.05f))GunShieldSlot->SetPosition(ShieldPos);
            if(!GunShieldSlot->GetSize().Equals(ShieldSize,.05f))GunShieldSlot->SetSize(ShieldSize);

            const float CurHP=GunShield->GetCurrentHP();
            const float MaxHP=GunShield->GetMaxHP();
            const float Ratio=GunShield->GetDurabilityRatio();
            const bool bBroken=GunShield->IsBroken();
            const bool bDeployed=GunShield->IsDeployed();
            const bool bRegen=GunShield->IsRegenerating();
            const float LockoutRem=GunShield->GetBreakLockoutRemaining();
            const float DangerRed=FMath::Clamp(GunShield->GetDangerRedAlpha(),0.f,1.f);
            const bool bCriticalRed=GunShield->IsCriticalRed();

            GunShieldMeter->SetMaxPoints(MaxHP);
            GunShieldMeter->SetShieldRatio(0.f);
            int32 Mode=0;
            FLinearColor FillCol,DeepCol,TextCol,GlyphCol;
            float TargetOpacity=0.82f;

            // Synchronized color palette: sci-fi sapphire cyan -> urgent crimson red (mirrors 1P/3P Gun Shield!)
            const FLinearColor SafeFill=bDeployed
                ?FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("42CCFFFF")))
                :FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("2E9CE6FF")));
            const FLinearColor SafeDeep=bDeployed
                ?FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("0E4E99FF")))
                :FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("0C386BFF")));
            const FLinearColor SafeText=bDeployed
                ?FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("E6F7FFFF")))
                :ColdSteelUI::TextPrimary;
            const FLinearColor SafeGlyph=bDeployed
                ?FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("6EDBFFFF")))
                :FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("48B2EEFF")));

            const FLinearColor CritFill=FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("FF3B3BFF")));
            const FLinearColor CritDeep=FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("8C1018FF")));
            const FLinearColor CritText=FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("FF6B6BFF")));
            const FLinearColor CritGlyph=FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("FF4545FF")));

            if(bBroken&&LockoutRem>0.05f)
            {
                Mode=1;
                FillCol=FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("D9303BFF")));
                DeepCol=FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("6E0E17FF")));
                TextCol=CritText;
                GlyphCol=CritGlyph;
                GunShieldMeter->SetSemanticValue(GunShield->GetBreakLockoutFraction(),FillCol,DeepCol,false);
                GunShieldMeter->SetCriticalAlert(true);
                TargetOpacity=1.0f;
            }
            else if(bBroken)
            {
                Mode=2;
                // Post-lockout recharge toward 25% redeploy: crimson -> ice blue as charge recovers
                const float RecFrac=FMath::Clamp(Ratio/AKMGunShield::BreakRedeployThreshold,0.f,1.f);
                FillCol=FMath::Lerp(CritFill,FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("55B4F8FF"))),RecFrac*0.75f);
                DeepCol=FMath::Lerp(CritDeep,FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("184680FF"))),RecFrac*0.75f);
                TextCol=FMath::Lerp(CritText,FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("B8E2FFFF"))),RecFrac*0.75f);
                GlyphCol=FMath::Lerp(CritGlyph,FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("6EC8FFFF"))),RecFrac*0.75f);
                GunShieldMeter->SetSemanticValue(Ratio,FillCol,DeepCol,false);
                GunShieldMeter->SetCriticalAlert(RecFrac<0.75f);
                TargetOpacity=1.0f;
            }
            else
            {
                Mode=bCriticalRed?4:(bDeployed?3:(bRegen?5:6));
                FillCol=FMath::Lerp(SafeFill,CritFill,DangerRed);
                DeepCol=FMath::Lerp(SafeDeep,CritDeep,DangerRed);
                TextCol=FMath::Lerp(SafeText,CritText,FMath::Clamp(DangerRed*1.15f,0.f,1.f));
                GlyphCol=FMath::Lerp(SafeGlyph,CritGlyph,DangerRed);
                GunShieldMeter->SetSemanticValue(Ratio,FillCol,DeepCol,false);
                GunShieldMeter->SetCriticalAlert(bCriticalRed);
                TargetOpacity=(bDeployed||bRegen||bCriticalRed||Ratio<0.995f)?1.0f:0.80f;
            }

            if(!FMath::IsNearlyEqual(GunShieldBarGrid->GetRenderOpacity(),TargetOpacity,0.01f))
                GunShieldBarGrid->SetRenderOpacity(TargetOpacity);
            if(GunShieldGlyphWidget)GunShieldGlyphWidget->SetTintColor(GlyphCol);
            if(!GunShieldValueText->GetColorAndOpacity().GetSpecifiedColor().Equals(TextCol,0.004f))
                GunShieldValueText->SetColorAndOpacity(TextCol);

            // Stamina-matched compact numeric readout so column width aligns crisply with Player Stamina below
            const FIntPoint Key=(Mode==1)
                ?FIntPoint(FMath::CeilToInt(LockoutRem*10.f),FMath::RoundToInt(MaxHP))
                :FIntPoint(FMath::RoundToInt(CurHP),FMath::RoundToInt(MaxHP));
            if(DisplayedGunShield!=Key||DisplayedGunShieldMode!=Mode)
            {
                DisplayedGunShield=Key;
                DisplayedGunShieldMode=Mode;
                FString Label;
                if(Mode==1)Label=FString::Printf(TEXT("充能 %.1fs"),LockoutRem);
                else Label=FString::Printf(TEXT("%d / %d"),Key.X,Key.Y);
                GunShieldValueText->SetText(FText::FromString(Label));
            }
        }
    }

    if(BottomHintsSlot)
    {
        const FVector2D HintsPos=StaminaSlot->GetPosition()-FVector2D(0,TracksSize.Y+ExtraShieldStackHeight+3.f/S);
        if(!BottomHintsSlot->GetPosition().Equals(HintsPos,.05f))BottomHintsSlot->SetPosition(HintsPos);
        const FVector2D HintsSize(FMath::Min(600.f/S,FMath::Max(1.f,View.X-24/S)),VisibleRows*28/S);
        if(!BottomHintsSlot->GetSize().Equals(HintsSize,.05f))BottomHintsSlot->SetSize(HintsSize);
    }
    if(StaminaLayoutView.Equals(View,.1f)&&FMath::IsNearlyEqual(S,StaminaLayoutScale,.0001f))return;
    StaminaLayoutView=View;StaminaLayoutScale=S;
    const auto HintFont=ColdSteelUI::TextFont(16*.75f/S);
    for(auto* HintText:{DashAttackReadyText.Get(),DecisiveMainHint.Get(),DecisiveOffhandHint.Get()})
        if(HintText)HintText->SetFont(HintFont);
    if(CaptureEscapeHint)CaptureEscapeHint->SetFont(ColdSteelUI::TextFont(18*.75f/S));
    for(USizeBox* Row:BottomHintRows)
        if(Row){Row->SetHeightOverride(22/S);Cast<UVerticalBoxSlot>(Row->Slot)->SetPadding(FMargin(0,0,0,6/S));}
    const auto NumberFont=ColdSteelUI::NumberFont(16*.75f/S);
    for(auto* Value:{StaminaValue.Get(),MountStaminaText.Get(),GunShieldValueText.Get()})
    {
        if(!Value)continue;
        Value->SetFont(NumberFont);
        CastChecked<UGridSlot>(Value->Slot)->SetPadding(FMargin(10/S,0,0,0));
    }
    for(const TCHAR* GlyphName:{TEXT("MountStaminaGlyphSize"),TEXT("PlayerStaminaGlyphSize"),TEXT("GunShieldGlyphSize")})
    {
        if(auto* GSize=Cast<USizeBox>(WidgetTree->FindWidget(GlyphName)))
        {
            GSize->SetWidthOverride(13.f/S);
            GSize->SetHeightOverride(13.f/S);
            if(auto* GSlot=Cast<UGridSlot>(GSize->Slot))GSlot->SetPadding(FMargin(0,0,7.f/S,0));
        }
    }
    if(StaminaMeterSize)StaminaMeterSize->SetHeightOverride(11/S);
    if(MountStaminaMeterSize)MountStaminaMeterSize->SetHeightOverride(10/S);
    if(GunShieldMeterSize)GunShieldMeterSize->SetHeightOverride(11/S);
}
void UColdSteelHUDWidget::RefreshStamina()
{
    if(!StatusModel&&GetGameInstance())StatusModel=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if(!StaminaMeter||!StatusModel)return;
    const float Current=StatusModel->Stamina(),Max=StatusModel->MaxStamina(),Ratio=Current/FMath::Max(1.f,Max);
    StaminaMeter->SetStaminaValue(Ratio);
    const FString Value=FormatStamina(Current,Max);
    const FText Text=FText::FromString(Value);if(!StaminaValue->GetText().EqualTo(Text))StaminaValue->SetText(Text);
    StaminaValue->SetColorAndOpacity(Ratio<=.25f?ColdSteelUI::Warning:ColdSteelUI::TextPrimary);
    SetCharacterValue(TEXT("stamina"),Value);SetAnimatedBarValue(StaminaSheetBar,Ratio);
    if(StatusStaminaMeter){StatusStaminaMeter->SetMaxPoints(Max);StatusStaminaMeter->SetStaminaValue(Ratio);}
}
