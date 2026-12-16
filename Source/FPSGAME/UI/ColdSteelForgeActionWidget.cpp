#include "ColdSteelForgeActionWidget.h"
#include "ColdSteelUIStyle.h"
#include "GunsmithUIStyle.h"
#include "../Building/ForgingSystem.h"
#include "../Tasks/BlacksmithApprenticeship.h"
#include "ColdSteelStatusModel.h"
#include "Engine/GameInstance.h"
#include "Blueprint/WidgetTree.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "Components/BackgroundBlur.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Border.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/ProgressBar.h"
#include "Components/SizeBox.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/TextBlock.h"

UTextBlock* UColdSteelForgeActionWidget::Text(const FString& Caption,float Pixels,bool bNumeric)
{
    auto* Label=WidgetTree->ConstructWidget<UTextBlock>();
    Label->SetText(FText::FromString(Caption));Label->SetAutoWrapText(false);
    Label->SetColorAndOpacity(ColdSteelUI::TextPrimary);
    Labels.Add({Label,Pixels,bNumeric});return Label;
}

void UColdSteelForgeActionWidget::NativeOnInitialized()
{
    Super::NativeOnInitialized();SetVisibility(ESlateVisibility::HitTestInvisible);
    auto* Root=WidgetTree->ConstructWidget<UCanvasPanel>();WidgetTree->RootWidget=Root;
    PanelSize=WidgetTree->ConstructWidget<USizeBox>();
    auto* PanelSlot=Root->AddChildToCanvas(PanelSize);
    PanelSlot->SetAnchors(FAnchors(.5f,1.f));PanelSlot->SetAlignment(FVector2D(.5f,1.f));PanelSlot->SetAutoSize(true);
    Panel=WidgetTree->ConstructWidget<UBorder>();PanelSize->SetContent(Panel);
    auto* Layers=WidgetTree->ConstructWidget<UOverlay>();Panel->SetContent(Layers);
    Blur=WidgetTree->ConstructWidget<UBackgroundBlur>();
    auto* BlurSlot=Layers->AddChildToOverlay(Blur);BlurSlot->SetHorizontalAlignment(HAlign_Fill);BlurSlot->SetVerticalAlignment(VAlign_Fill);
    Content=WidgetTree->ConstructWidget<UBorder>();
    auto* ContentSlot=Layers->AddChildToOverlay(Content);ContentSlot->SetHorizontalAlignment(HAlign_Fill);ContentSlot->SetVerticalAlignment(VAlign_Fill);
    auto* Stack=WidgetTree->ConstructWidget<UVerticalBox>();Content->SetContent(Stack);
    Heading=Text(TEXT("锻造 · 准备落锤"),16);HeadingSlot=Stack->AddChildToVerticalBox(Heading);
    auto* Metrics=WidgetTree->ConstructWidget<UHorizontalBox>();Stack->AddChildToVerticalBox(Metrics);
    auto Metric=[&](const FString& Caption,UTextBlock*& Label)
    {
        auto* Card=WidgetTree->ConstructWidget<UBorder>();Cards.Add(Card);
        auto* CardSlot=Metrics->AddChildToHorizontalBox(Card);CardSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));CardSlots.Add(CardSlot);
        auto* Column=WidgetTree->ConstructWidget<UVerticalBox>();Card->SetContent(Column);
        Label=Text(Caption,12);Label->SetColorAndOpacity(ColdSteelUI::TextTertiary);Column->AddChildToVerticalBox(Label);
        auto* Value=Text(TEXT("—"),16,true);Column->AddChildToVerticalBox(Value);return Value;
    };
    UTextBlock* Label=nullptr;TimeValue=Metric(TEXT("当前光圈"),Label);TimeLabel=Label;
    HitsValue=Metric(TEXT("有效命中"),Label);QualityValue=Metric(TEXT("锻造伤害加成"),Label);
    BonusBreakdown=Text(TEXT(""),14);BonusBreakdown->SetColorAndOpacity(ColdSteelUI::TextSecondary);
    BonusSlot=Stack->AddChildToVerticalBox(BonusBreakdown);
    TimerSize=WidgetTree->ConstructWidget<USizeBox>();Timer=WidgetTree->ConstructWidget<UProgressBar>();TimerSize->SetContent(Timer);
    Timer->SetFillColorAndOpacity(ColdSteelUI::Accent);TimerSlot=Stack->AddChildToVerticalBox(TimerSize);
    Hint=Text(TEXT("光圈逐渐缩小 · 对准后左键落锤 · 回锤后等待下一处 · Esc 结算返回"),12);Hint->SetAutoWrapText(true);
    Hint->SetColorAndOpacity(ColdSteelUI::TextSecondary);HintSlot=Stack->AddChildToVerticalBox(Hint);
    UpdateLayout();
}

void UColdSteelForgeActionWidget::UpdateLayout()
{
    const float NewScale=FMath::Max(.1f,ColdSteelUI::PixelScale(this));
    const float NewWidth=FMath::Min(600.f,FMath::Max(1.f,float(UWidgetLayoutLibrary::GetViewportSize(this).X)-24.f));
    if(FMath::IsNearlyEqual(Scale,NewScale,.001f)&&FMath::IsNearlyEqual(Width,NewWidth,.5f))return;
    Scale=NewScale;Width=NewWidth;PanelSize->SetWidthOverride(Width/Scale);
    if(auto* Position=Cast<UCanvasPanelSlot>(PanelSize->Slot))Position->SetPosition(FVector2D(0,-124/Scale));
    for(const auto& L:Labels)if(auto* Label=L.Widget.Get())Label->SetFont(L.Numeric?GunsmithUI::NumberFont(L.Pixels/Scale):GunsmithUI::TextFont(L.Pixels/Scale));
    Panel->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent,ColdSteelUI::PanelRadius/Scale,ColdSteelUI::Border,1/Scale));Panel->SetPadding(1/Scale);
    Content->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::GlassTint,ColdSteelUI::PanelRadius/Scale,FLinearColor::Transparent,0));Content->SetPadding(12/Scale);
    Blur->SetBlurStrength(ColdSteelUI::GlassBlurStrength);Blur->SetBlurRadius(ColdSteelUI::GlassBlurRadius);
    Blur->SetCornerRadius(FVector4(10,10,10,10)/Scale);Blur->SetLowQualityFallbackBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::GlassFallback,10/Scale));
    for(const auto& C:Cards)if(auto* Card=C.Get())
    {
        Card->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::StatusCard,ColdSteelUI::CardRadius/Scale,ColdSteelUI::Border,1/Scale));
        Card->SetPadding(FMargin(10/Scale,6/Scale));
    }
    for(int32 I=0;I<CardSlots.Num();++I)if(auto* CardSlot=CardSlots[I].Get())CardSlot->SetPadding(FMargin(I?4/Scale:0,0,0,0));
    HeadingSlot->SetPadding(FMargin(0,0,0,8/Scale));TimerSlot->SetPadding(FMargin(0,8/Scale,0,0));HintSlot->SetPadding(FMargin(0,8/Scale,0,0));
    BonusSlot->SetPadding(FMargin(0,8/Scale,0,0));
    TimerSize->SetHeightOverride(3/Scale);
    FProgressBarStyle Progress;
    Progress.SetBackgroundImage(ColdSteelUI::RoundedBrush(ColdSteelUI::Gray(45),1.5f/Scale,FLinearColor::Transparent,0));
    Progress.SetFillImage(ColdSteelUI::RoundedBrush(FLinearColor::White,1.5f/Scale,FLinearColor::Transparent,0));Timer->SetWidgetStyle(Progress);
}

void UColdSteelForgeActionWidget::Refresh(const UColdSteelForgingSystem* System,bool Finishing,bool Feedback,bool Hit)
{
    if(!Heading||!System)return;UpdateLayout();
    const double Time=System->Elapsed();const int32 Hits=System->Job().Hits;
    const bool Swing=System->StrikeInProgress(),Waiting=System->TargetIndex()==INDEX_NONE;
    auto Set=[](UTextBlock* T,const FString& S){if(T->GetText().ToString()!=S)T->SetText(FText::FromString(S));};
    const auto& Job=System->Job();
    if(Job.Id.IsEmpty())
    {
        Set(Heading,TEXT("锻造 · 等待材料确认"));Set(TimeLabel,TEXT("准备中"));Set(TimeValue,TEXT("—"));
        Set(HitsValue,TEXT("00 / 20"));Set(QualityValue,TEXT("—"));
        Set(BonusBreakdown,TEXT("材料确认后显示本轮保底加成"));Set(Hint,TEXT("正在接收锻造工件"));
        Timer->SetPercent(0);return;
    }
    Set(Heading,Finishing?TEXT("淬火 · 冷却工件"):Time<0?TEXT("准备 · 等待落锤"):Swing?TEXT("落锤 · 当前热区已锁定")
        :Feedback?(Hit?TEXT("落点准确 · 回锤中"):TEXT("未命中 · 回锤中")):Waiting?TEXT("间歇 · 等待下一处热区")
        :FString::Printf(TEXT("锻打 · 第 %d / %d 处热区"),System->ResolvedTargets()+1,System->TargetCount));
    Set(TimeLabel,Finishing?TEXT("正在冷却"):Time<0?TEXT("准备倒计时"):Swing?TEXT("落锤接触"):Waiting?TEXT("间歇倒计时"):TEXT("光圈剩余"));
    Set(TimeValue,Finishing?TEXT("—"):FString::Printf(TEXT("%.1f s"),System->PhaseRemaining()));
    Set(HitsValue,FString::Printf(TEXT("%02d / 20"),Hits));
    const bool Legacy=Job.QualityVersion<ColdSteelForgeQuality::Version;
    const double Percent=(System->Multiplier(Job)-1)*100;Set(QualityValue,FString::Printf(TEXT("%+.2f%%"),Percent));
    Set(BonusBreakdown,Legacy?TEXT("旧工件 · 沿用原品质结算"):
        FString::Printf(TEXT("%s保底 +%.0f%%  ·  命中提升 +%.2f%% / %.0f%%"),*Job.MaterialName,Job.MaterialBonus*100,
            ColdSteelForgeQuality::HitBonus(Hits)*100,ColdSteelForgeQuality::MaxHitBonus*100));
    QualityValue->SetColorAndOpacity(Percent>0?ColdSteelUI::Success:Percent<0?ColdSteelUI::Danger:ColdSteelUI::TextPrimary);
    Heading->SetColorAndOpacity(Feedback&&!Finishing?(Hit?ColdSteelUI::Success:ColdSteelUI::Warning):ColdSteelUI::TextPrimary);
    Timer->SetPercent(float(System->ResolvedTargets())/System->TargetCount);
    const auto* ProfileModel=GetGameInstance()?GetGameInstance()->GetSubsystem<UColdSteelStatusModel>():nullptr;
    const bool Lesson=Job.Recipe==BlacksmithApprenticeship::TargetRecipe&&BlacksmithApprenticeship::GuideActive(ProfileModel)&&
        BlacksmithApprenticeship::LessonStep(ProfileModel->ProfileView())>=3;
    Hint->SetColorAndOpacity(Lesson?ColdSteelUI::HUDGoldLight:ColdSteelUI::TextSecondary);
    if(Lesson)
    {
        const bool Worked=Job.bHammeredBlank||Hits>0;
        const TCHAR* Guide=Finishing?(Worked?TEXT("冷却完成后返回铸造台，点击「领取成品」。"):
            TEXT("本次没有敲到剑坯，需要重新开炉练习。")):
            Time<0?TEXT("倒计时后移动白圈，对准蓝色光圈，单击鼠标左键。"):
            Swing?TEXT("落锤中，等回锤后再找下一处蓝圈。"):
            Feedback?(Hit?TEXT("命中！每次有效命中增加 0.75% 锻造加成。"):TEXT("未命中蓝圈，不扣保底。等下一处光圈出现。")):
            Waiting?TEXT("等待下一处蓝色光圈。"):
            Worked?TEXT("白圈对准蓝圈后按左键，继续提高锻造加成。"):TEXT("白圈对准蓝圈后按左键，至少亲手敲到一次剑坯。");
        Set(Hint,FString(TEXT("打铁修炼 4/5 · "))+Guide);
    }
    else Set(Hint,Finishing?TEXT("正在冷却工件，完成后返回铸造台。"):TEXT("对准光圈左键落锤 · 命中 +0.75% · 失误不扣保底 · Esc 按当前加成结算"));
}
