#include "STownEnergyRoster.h"
#include "STownEnergyRosterStyle.h"
#include "../WorldGeneration/TownEnergy.h"
#include "Engine/Texture2D.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SSpacer.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

TSharedRef<SWidget> STownEnergyRoster::Photo(int32 Index, float Width, float Height)
{
    const auto& Row = Grid.Rows[Index];
    const int32 G = TownRoster::SafeGroup(Row.Group);
    const int32 SlotId = G == TownEnergy::Siege && Row.bStone ? 6 : G - TownEnergy::Gate;
    const auto& Data = Art[SlotId];
    auto Box = SNew(SBox).WidthOverride(Width).HeightOverride(Height).Clipping(EWidgetClipping::ClipToBounds);
    if (Data.Texture.IsValid())
    {
        Box->SetContent(SNew(SScaleBox).Stretch(Width < 100.f ? EStretch::ScaleToFill : EStretch::ScaleToFit)
            [SNew(SImage).Image(&Data.Brush)]);
    }
    else
    {
        Box->SetContent(SNew(SBorder).BorderImage(&TownRoster::Paper().InsetPlain)
            .HAlign(HAlign_Center).VAlign(VAlign_Center)
            [TownRoster::Label(TownEnergy::Name(G), 12.f, ColdSteelUI::TextSecondary)]);
    }
    return Box;
}

TSharedRef<SWidget> STownEnergyRoster::Switch(int32 Index)
{
    using namespace TownRoster;
    const bool On = !Grid.bOffline && Draft.Feeds[Index] == Supplied;
    const int32 Cost = Units[SafeGroup(Grid.Rows[Index].Group)];
    const bool Was = !Grid.bOffline && Grid.Rows[Index].Feed == Supplied;
    const FString Charge = On != Was ? FString::Printf(TEXT("%d→%d点"), Was ? Cost : 0, On ? Cost : 0) : Points(Cost);
    return Click(
        SNew(SBox).WidthOverride(64.f).HeightOverride(58.f).HAlign(HAlign_Center).VAlign(VAlign_Center)
        [
            SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
            [
                SNew(SBox).WidthOverride(38.f).HeightOverride(19.f)
                [
                    SNew(SBorder).BorderImage(On ? &Paper().PillOn : &Paper().PillOff).Padding(2.5f)
                    .HAlign(On ? HAlign_Right : HAlign_Left)
                    [SNew(SBox).WidthOverride(14.f)[SNew(SBorder).BorderImage(On ? &Paper().DotOn : &Paper().DotOff)]]
                ]
            ]
            + SVerticalBox::Slot().AutoHeight().Padding(0.f, 6.f, 0.f, 0.f).HAlign(HAlign_Center)
            [MonoLabel(Charge, 11.5f, Changed(Index) ? HUDGoldLight : TextSecondary, true)]
        ], [this, Index] { Toggle(Index); }, Editable());
}

TSharedRef<SWidget> STownEnergyRoster::Action(int32 Index)
{
    using namespace TownRoster;
    const bool On = !Grid.bOffline && Draft.Feeds[Index] == Supplied;
    const int32 Cost = Units[SafeGroup(Grid.Rows[Index].Group)];
    const FString Caption = Grid.bOffline ? TEXT("魔晶损毁 · 供电已停止")
        : On ? FString::Printf(TEXT("停用此设施 · 释放 %d 点"), Cost)
        : Cost <= Free ? FString::Printf(TEXT("启用此设施 · 分配 %d 点"), Cost)
        : FString::Printf(TEXT("缺电 %d 点 · 需先释放能源"), Cost - Free);
    return Button(Caption, [this, Index] { Toggle(Index); }, Editable() && (On || Cost <= Free), !On && Cost <= Free);
}

TSharedRef<SWidget> STownEnergyRoster::Tile(int32 Index)
{
    using namespace TownRoster;
    const auto& Row = Grid.Rows[Index];
    const int32 Cost = Units[SafeGroup(Row.Group)];
    const bool Muted = Draft.Feeds[Index] == Disabled || Grid.bOffline;
    const bool bRevised = Changed(Index);
    const bool bSel = Selected == Index;
    const bool bShortHere = !Grid.bOffline && Draft.Feeds[Index] == Waiting && Cost > Free;

    auto ThumbImg = Photo(Index, Cols == 3 ? 68.f : 74.f, 52.f);
    ThumbImg->SetRenderOpacity(Muted ? 0.48f : 1.f);
    auto ThumbSlot = SNew(SOverlay)
        + SOverlay::Slot()
        [
            Click(SNew(SBorder).BorderImage(&Paper().InsetPlain).Padding(0)[ThumbImg],
                [this, Index] { Select(Index, false); })
        ]
        + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(2.f)
        [
            Click(
                SNew(SBox).WidthOverride(20.f).HeightOverride(18.f).HAlign(HAlign_Center).VAlign(VAlign_Center)
                [Label(TEXT("◎"), 11.f, HUDGoldLight, true)],
                [this, Index] { Select(Index, false); Show(EPopup::Survey); },
                !Busy(), &Paper().SurveyCta)
        ];

    auto StatusRow = SNew(SHorizontalBox)
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
        [
            SNew(SBox).WidthOverride(6.f).HeightOverride(6.f)
            [SNew(SBorder).Padding(0).BorderImage(&Paper().Dot).BorderBackgroundColor(Tint(Index))]
        ]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(5.f, 0.f, 0.f, 0.f)
        [Label(Status(Index), 11.5f, Tint(Index), true)];
    if (bShortHere)
    {
        StatusRow->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(5.f, 0.f, 0.f, 0.f)
            [MonoLabel(FString::Printf(TEXT("差%d点"), Cost - Free), 11.f, Warning, true)];
    }

    auto NameBlock = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
            [Label(BaseTitle(Row), 13.5f, Muted ? TextSecondary : TextPrimary, true)]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(5.f, 0.f, 0.f, 0.f)
            [MonoLabel(SerialText(Row), 12.f, Muted ? TextTertiary : HUDGoldLight, true)]
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(0.f, 3.f)[MonoLabel(Coords(Row), 11.f, TextSecondary, false)]
        + SVerticalBox::Slot().AutoHeight()[StatusRow];

    auto InnerRow = SNew(SHorizontalBox);
    if (bRevised)
    {
        InnerRow->AddSlot().AutoWidth().Padding(0.f, 2.f, 6.f, 2.f)
            [SNew(SBox).WidthOverride(3.f)[Rule(HUDGold)]];
    }
    InnerRow->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 8.f, 0.f)[ThumbSlot];
    InnerRow->AddSlot().FillWidth(1.f).VAlign(VAlign_Center)
        [Click(NameBlock, [this, Index] { Select(Index, false); })];
    InnerRow->AddSlot().AutoWidth().VAlign(VAlign_Center)[Switch(Index)];

    auto Card = SNew(SBorder).Padding(FMargin(bRevised ? 4.f : 7.f, 6.f, 6.f, 6.f))
        .BorderImage(bSel ? &Paper().Selected : bRevised ? &Paper().Revised : &Paper().Item)
        [InnerRow];
    if (bSel) SelectedTile = Card;
    return Card;
}

void STownEnergyRoster::ListRows()
{
    using namespace TownRoster;
    const float Offset = Shelf->GetScrollOffset();
    SelectedTile.Reset();
    Shelf->ClearChildren();
    TArray<int32> Display[4];
    int32 Totals[4] = {}, PoweredBySide[4] = {};
    int32 ShownTotal = 0;

    for (int32 I : Order)
    {
        const auto& Row = Grid.Rows[I];
        const int32 Side = SafeSide(Row.Side);
        const int32 Grp = SafeGroup(Row.Group);
        ++Totals[Side];
        if (!Grid.bOffline && Draft.Feeds[I] == Supplied) ++PoweredBySide[Side];
        if (ZoneFilter >= 0 && Side != ZoneFilter) continue;
        if (GroupFilter >= 0 && Grp != GroupFilter) continue;
        if ((Filter == 1 && (Grid.bOffline || Draft.Feeds[I] != Supplied)) ||
            (Filter == 2 && (Grid.bOffline || Draft.Feeds[I] != Waiting)) ||
            (Filter == 3 && Draft.Feeds[I] != Disabled) ||
            (Filter == 4 && !Changed(I)) || !Matches(Row)) continue;
        Display[Side].Add(I);
        ++ShownTotal;
    }

    if (ShownTotal == 0)
    {
        const FString Empty = !Grid.Revision ? TEXT("正在同步城防名册…")
            : Order.IsEmpty() ? TEXT("暂无可供电的城防设施")
            : !Query.IsEmpty() ? TEXT("未找到匹配的设施")
            : Filter == 4 ? TEXT("本次还没有调整")
            : Filter == 2 ? TEXT("没有待供电的设施")
            : Filter == 3 ? TEXT("没有已停用的设施")
            : Filter == 1 ? TEXT("当前没有供电中的设施")
            : TEXT("当前筛选条件下暂无设施");
        Shelf->AddSlot().HAlign(HAlign_Center).Padding(12.f, 48.f)[Label(Empty, 15.f, TextSecondary)];
        Shelf->SetScrollOffset(0.f);
        return;
    }

    bool bFirstZone = true;
    for (int32 Side = 0; Side < 4; ++Side)
    {
        if (Display[Side].IsEmpty()) continue;
        const FString SideCount = Display[Side].Num() == Totals[Side]
            ? FString::Printf(TEXT("%d / %d 供电"), PoweredBySide[Side], Totals[Side])
            : FString::Printf(TEXT("显示 %d  ·  %d / %d 供电"), Display[Side].Num(), PoweredBySide[Side], Totals[Side]);

        Shelf->AddSlot().Padding(FMargin(2.f, bFirstZone ? 2.f : 12.f, 4.f, 8.f))
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
            [SNew(SBox).WidthOverride(3.f).HeightOverride(14.f)[Rule(HUDGold)]]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8.f, 0.f, 10.f, 0.f)
            [Label(Sides[Side], 15.f, TextPrimary, true)]
            + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)[Line()]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(10.f, 0.f, 0.f, 0.f)
            [MonoLabel(SideCount, 12.f, TextSecondary, false)]
        ];
        bFirstZone = false;

        const int32 PerRow = FMath::Max(1, Cols);
        for (int32 Start = 0; Start < Display[Side].Num(); Start += PerRow)
        {
            auto RowBox = SNew(SHorizontalBox);
            for (int32 C = 0; C < PerRow; ++C)
            {
                const FMargin Pad(C == 0 ? 0.f : 4.f, 0.f, C == PerRow - 1 ? 4.f : 4.f, 7.f);
                const int32 Pos = Start + C;
                if (Pos < Display[Side].Num())
                    RowBox->AddSlot().FillWidth(1.f).Padding(Pad)[Tile(Display[Side][Pos])];
                else
                    RowBox->AddSlot().FillWidth(1.f).Padding(Pad)[SNew(SSpacer)];
            }
            Shelf->AddSlot()[RowBox];
        }
    }
    Shelf->SetScrollOffset(Offset);
}
