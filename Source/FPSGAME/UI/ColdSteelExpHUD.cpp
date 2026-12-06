#include "ColdSteelHUDWidget.h"
#include "ColdSteelResourceMeter.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelVitalsSlate.h"
#include "Blueprint/UserWidget.h"
#include "Blueprint/WidgetTree.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/NativeWidgetHost.h"
#include "Components/ProgressBar.h"
#include "Components/TextBlock.h"
#include "Engine/GameInstance.h"
#include "Styling/SlateTypes.h"

// 底部经验条（2026-11-28 微雕流光升级）：贴底全宽 6px 暗金微雕渐变 + 10% 细刻度 + 推进锋线辉光；
// 同源同步驱动左下角等级徽章内嵌 4px 微经验条与经验百分比。
void UColdSteelHUDWidget::BuildExpBar(UCanvasPanel* Root)
{
    if (!Root) return;
    BottomExpHost = WidgetTree->ConstructWidget<UNativeWidgetHost>(UNativeWidgetHost::StaticClass(), TEXT("BottomExpHost"));
    BottomExpHost->SetVisibility(ESlateVisibility::HitTestInvisible);
    BottomExpStrip = SNew(SColdSteelExpStrip).bFullWidthBottom(true);
    BottomExpHost->SetContent(BottomExpStrip.ToSharedRef());

    UCanvasPanelSlot* ExpSlot = Root->AddChildToCanvas(BottomExpHost);
    const float BarHeight = 6.f / ColdSteelUI::PixelScale(this);
    ExpSlot->SetAnchors(FAnchors(0.f, 1.f, 1.f, 1.f));
    ExpSlot->SetOffsets(FMargin(0.f, -BarHeight, 0.f, BarHeight));
    ExpSlot->SetZOrder(26);
    RefreshExpBar();
}

void UColdSteelHUDWidget::RefreshExpBar()
{
    if (!StatusModel && GetGameInstance()) StatusModel = GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (!StatusModel) return;
    const int64 Need = StatusModel->MaxExperience();
    const int64 Have = StatusModel->Experience();
    const float Percent = Need > 0
        ? FMath::Clamp(static_cast<float>(static_cast<double>(Have) / static_cast<double>(Need)), 0.f, 1.f)
        : 0.f;
    const bool bSnap = ExperienceBarLevel == INDEX_NONE;
    const bool bLevelUp = !bSnap && StatusModel->Level > ExperienceBarLevel;
    ExperienceBarLevel = StatusModel->Level;

    if (BottomExpStrip.IsValid())
    {
        BottomExpStrip->SetProgress(Percent, bLevelUp, bSnap);
    }
    if (TopLevelExpStrip.IsValid())
    {
        TopLevelExpStrip->SetProgress(Percent, bLevelUp, bSnap);
    }
    if (TopLevelExpText)
    {
        const int32 PctInt = FMath::Clamp(FMath::FloorToInt(Percent * 100.f + 0.001f), 0, 99);
        if (PctInt != CachedTopExpPercent)
        {
            CachedTopExpPercent = PctInt;
            TopLevelExpText->SetText(FText::FromString(FString::Printf(TEXT("%d%%"), PctInt)));
        }
    }
    if (StatusLevelExpStrip.IsValid())
    {
        StatusLevelExpStrip->SetProgress(Percent, bLevelUp, bSnap);
    }
    if (StatusLevelExpPct)
    {
        const int32 PctInt = FMath::Clamp(FMath::FloorToInt(Percent * 100.f + 0.001f), 0, 99);
        const FText PctText = FText::FromString(FString::Printf(TEXT("%d%%"), PctInt));
        if (!StatusLevelExpPct->GetText().EqualTo(PctText)) StatusLevelExpPct->SetText(PctText);
    }
    if (StatusExpMeter)
    {
        StatusExpMeter->SetSemanticValue(Percent, ColdSteelUI::HUDGold, ColdSteelUI::HUDGoldDim, false);
    }
    if (ExperienceBar)
    {
        SetAnimatedBarValue(ExperienceBar, Percent, bLevelUp);
    }
    SetAnimatedBarValue(ExperienceSheetBar, Percent, bLevelUp);
}
