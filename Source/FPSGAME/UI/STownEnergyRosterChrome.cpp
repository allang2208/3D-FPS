#include "STownEnergyRoster.h"
#include "STownEnergyRosterStyle.h"
#include "ColdSteelScrollBar.h"
#include "../NPC/ChapelDialogueComponent.h"
#include "../WorldGeneration/ChapelShrine.h"
#include "../WorldGeneration/TownEnergy.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
int32 CountActiveShops(int32 ShopMask)
{
    int32 Count = 0;
    for (int32 I = 0; I < TownEnergy::Gate; ++I)
    {
        if (ShopMask & (1 << I)) ++Count;
    }
    return Count;
}
}

TSharedRef<SWidget> STownEnergyRoster::Summary()
{
    using namespace TownRoster;
    const auto* Owner = Talk.Get();
    const auto* Core = Owner ? Owner->EnergySpeaker() : nullptr;
    const int32 TierNow = FMath::Max(1, CoreTier);
    const int32 CapNow = Capacity(TierNow);
    const int32 Fixed = Grid.bOffline ? 0 : Grid.Fixed();
    const int32 Avail = Grid.bOffline ? 0 : Grid.Available();
    const int32 Used = Grid.bOffline ? 0 : FMath::Max(0, Avail - Free);
    const int32 TotalDraw = Fixed + Used;
    const int32 ActiveShops = CountActiveShops(Grid.Shops);
    const float LifeFrac = CoreMaxLife > 0 ? float(CoreLife) / float(CoreMaxLife) : 0.f;
    const float ShopFrac = CapNow > 0 ? float(Fixed) / float(CapNow) : 0.f;
    const float DefFrac = CapNow > 0 ? float(Used) / float(CapNow) : 0.f;
    const bool bDamaged = CoreLife < CoreMaxLife;
    const bool bCanUpgrade = !Busy() && !Grid.bOffline && TierNow < Cap;
    const bool bCanRepair = !Busy() && bDamaged;

    // 1. Crystal Core Telemetry Card
    auto CrystalVisual = SNew(SBox).WidthOverride(54.f).HeightOverride(bShort ? 56.f : 64.f)
        .Clipping(EWidgetClipping::ClipToBounds);
    if (Art[7].Texture.IsValid())
    {
        auto Img = SNew(SImage).Image(&Art[7].Brush);
        Img->SetRenderOpacity(Grid.bOffline ? 0.36f : 1.f);
        CrystalVisual->SetContent(SNew(SScaleBox).Stretch(EStretch::ScaleToFill)[Img]);
    }
    else
    {
        CrystalVisual->SetContent(SNew(SBorder).BorderImage(&Paper().InsetPlain)
            .HAlign(HAlign_Center).VAlign(VAlign_Center)[Label(TEXT("魔晶"), 12.f, HUDGoldLight, true)]);
    }
    auto CrystalThumb = SNew(SBorder).BorderImage(Grid.bOffline ? &Paper().CoreDead : &Paper().CoreFrame).Padding(1.f)
        [
            SNew(SOverlay)
            + SOverlay::Slot()[CrystalVisual]
            + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Bottom).Padding(2.f)
            [
                SNew(SBorder).BorderImage(&Paper().BadgeOver).Padding(FMargin(4.f, 1.f))
                [MonoLabel(FString::Printf(TEXT("Lv.%d"), TierNow), 10.5f, Grid.bOffline ? Danger : HUDGoldLight, true)]
            ]
        ];

    const FLinearColor HealthFill = Grid.bOffline ? Danger : LifeFrac < 0.35f ? Warning : Health;
    const FLinearColor HealthTip = Grid.bOffline ? FLinearColor(1.f, 0.52f, 0.56f, 1.f) : FLinearColor(0.95f, 0.72f, 0.75f, 1.f);
    const FLinearColor DefFill = Dirty() ? Success : HUDGold;
    const FLinearColor DefTip = Dirty() ? FLinearColor(0.68f, 0.96f, 0.85f, 1.f) : HUDGoldLight;

    auto CoreMeters = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()
        [
            Pair(Label(TEXT("魔晶生命"), 12.f, TextSecondary, true),
                MonoLabel(FString::Printf(TEXT("%d / %d"), CoreLife, CoreMaxLife), 12.5f,
                    Grid.bOffline ? Danger : bDamaged ? Warning : TextPrimary, true))
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(0.f, 4.f, 0.f, 7.f)
        [
            SNew(SColdSteelEnergyBar).Height(8.f).FirstFrac(LifeFrac)
            .FirstColor(HealthFill).FirstTip(HealthTip)
        ]
        + SVerticalBox::Slot().AutoHeight()
        [
            Pair(Label(TEXT("总能耗 (商铺+城防)"), 12.f, TextSecondary, true),
                MonoLabel(FString::Printf(TEXT("%d / %d 点"), TotalDraw, CapNow), 12.5f,
                    Grid.bOffline ? TextTertiary : HUDGoldLight, true))
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(0.f, 4.f, 0.f, 0.f)
        [
            SNew(SColdSteelEnergyBar).Height(8.f)
            .FirstFrac(ShopFrac).SecondFrac(DefFrac)
            .FirstColor(FLinearColor::FromSRGBColor(FColor(126, 134, 146, 255)))
            .FirstTip(FLinearColor::FromSRGBColor(FColor(186, 194, 206, 255)))
            .SecondColor(DefFill).SecondTip(DefTip)
        ];

    auto CoreButtons = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()
        [
            Button(TierNow >= Cap ? TEXT("已满级") : TEXT("升级"),
                [this] { Notice.Reset(); bWarning = false; Show(EPopup::Upgrade); },
                bCanUpgrade, bCanUpgrade && !Grid.bOffline, FString(), false, bShort ? 26.f : 28.f)
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(0.f, 5.f, 0.f, 0.f)
        [
            Button(Grid.bOffline ? TEXT("修复魔晶") : bDamaged ? TEXT("修复") : TEXT("完好"),
                [this] { Notice.Reset(); bWarning = false; Show(EPopup::Repair); },
                bCanRepair, bCanRepair && !Grid.bOffline, FString(), Grid.bOffline, bShort ? 26.f : 28.f)
        ];

    auto CrystalCard = SNew(SBorder).BorderImage(&Paper().Card).Padding(FMargin(11.f, bShort ? 7.f : 9.f))
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 11.f, 0.f)[CrystalThumb]
            + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)[CoreMeters]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(11.f, 0.f, 0.f, 0.f)
            [SNew(SBox).WidthOverride(84.f)[CoreButtons]]
        ];

    // 2. Clickable Shops Card
    auto ShopsCard = Click(
        SNew(SBox).Padding(FMargin(12.f, bShort ? 7.f : 9.f))
        [
            SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()
            [
                Pair(Label(TEXT("商铺固定用能"), 12.f, TextSecondary, true),
                    SNew(SBorder).BorderImage(&Paper().GoldPill).Padding(FMargin(6.f, 1.f))
                    [Label(FString::Printf(TEXT("%d 处明细 ›"), ActiveShops), 11.f, HUDGoldLight, true)])
            ]
            + SVerticalBox::Slot().AutoHeight().Padding(0.f, 4.f, 0.f, 2.f)
            [
                MonoLabel(Grid.bOffline ? TEXT("已停电") : Points(Fixed), 20.f,
                    Grid.bOffline ? Danger : TextPrimary, true)
            ]
            + SVerticalBox::Slot().AutoHeight()
            [
                Label(Grid.bOffline ? TEXT("修复魔晶后自动复电") : TEXT("优先保留，不可手动停用"),
                    11.5f, TextTertiary)
            ]
        ], [this] { Show(EPopup::Shops); }, true, &Paper().ClickCard);

    // 3. Defense Quota Card (colored by Event Timeline ramp: 0% Red -> 33% Yellow -> 66% Blue -> 100% Green based on remaining available ratio)
    const float AvailPct = (Grid.bOffline || Avail <= 0) ? 0.f : FMath::Clamp(float(Free) / float(Avail) * 100.f, 0.f, 100.f);
    const FLinearColor QuotaAccent = ColdSteelNpcDialogueTheme::SuccessRateTierColor(AvailPct);
    const FLinearColor QuotaTip(
        FMath::Lerp(QuotaAccent.R, 1.f, 0.35f),
        FMath::Lerp(QuotaAccent.G, 1.f, 0.35f),
        FMath::Lerp(QuotaAccent.B, 1.f, 0.35f), 1.f);
    DefenseCardBrush = EventRampCardBrush(AvailPct);

    auto DefenseCard = SNew(SBorder).BorderImage(&DefenseCardBrush).Padding(FMargin(12.f, bShort ? 7.f : 9.f))
        [
            SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()
            [
                Pair(Label(TEXT("城防用能配额"), 12.f, TextPrimary, true),
                    MonoLabel(Grid.bOffline ? TEXT("停机 0%")
                        : FString::Printf(TEXT("可用 %d%% · %s"), FMath::RoundToInt(AvailPct), Grid.bManual ? TEXT("手动") : TEXT("自动")),
                        11.5f, QuotaAccent, true))
            ]
            + SVerticalBox::Slot().AutoHeight().Padding(0.f, 3.f, 0.f, 4.f)
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Bottom)
                [MonoLabel(FString::FromInt(Used), 20.f, Grid.bOffline ? Danger : TextPrimary, true)]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Bottom).Padding(4.f, 0.f, 0.f, 2.f)
                [MonoLabel(FString::Printf(TEXT("/ %d 点"), Avail), 13.f, QuotaAccent, true)]
            ]
            + SVerticalBox::Slot().AutoHeight().Padding(0.f, 0.f, 0.f, 4.f)
            [
                SNew(SColdSteelEnergyBar).Height(4.f)
                .FirstFrac(AvailPct / 100.f).FirstColor(QuotaAccent).FirstTip(QuotaTip)
            ]
            + SVerticalBox::Slot().AutoHeight()
            [
                Label(Grid.bOffline ? TEXT("城防武器与闸门断电")
                    : FString::Printf(TEXT("共 %d 台设施 · %d 台供电"), Order.Num(), PoweredCount),
                    11.5f, TextSecondary)
            ]
        ];

    // 4. Free Energy Focus Well (Cold Steel green background card; crimson only on offline / negative deficit)
    const bool bFreeDanger = Grid.bOffline || Free < 0;
    const bool bHasReleased = !bFreeDanger && Dirty() && Released > 0;
    const FLinearColor GreenTitle = FLinearColor::FromSRGBColor(FColor(172, 236, 205, 255));
    const FLinearColor GreenValue = FLinearColor::FromSRGBColor(FColor(112, 242, 170, 255));
    const FLinearColor GreenZero  = FLinearColor::FromSRGBColor(FColor(214, 236, 224, 255));
    const FLinearColor GreenSub   = FLinearColor::FromSRGBColor(FColor(180, 214, 196, 255));
    const FString FreeHint = Grid.bOffline ? TEXT("请先修复魔晶恢复供能")
        : Free < 0 ? TEXT("已超出配额，请停用部分设施")
        : bHasReleased ? FString::Printf(TEXT("草稿释放 %d 点，待分配 %d 点"), Released, Assigned)
        : (WaitingCount > 0 && TierNow < Cap) ? TEXT("升级魔晶可立即增加 +20 点")
        : Free > 0 ? TEXT("可直接启用右侧待供电设施")
        : TEXT("当前容量已满载分配");

    auto FreeTopRight = Dirty() && !bFreeDanger
        ? StaticCastSharedRef<SWidget>(SNew(SBorder).BorderImage(&Paper().OkPill).Padding(FMargin(6.f, 1.f))
            [MonoLabel(FString::Printf(TEXT("+%d / -%d"), Released, Assigned), 10.5f, GreenValue, true)])
        : StaticCastSharedRef<SWidget>(SNew(SBorder).BorderImage(bFreeDanger ? &Paper().DangerPill : &Paper().OkPill).Padding(FMargin(6.f, 1.f))
            [Label(TierNow < Cap ? TEXT("升级 +20") : TEXT("满级"), 11.f, bFreeDanger ? Danger : GreenTitle, true)]);

    auto FreeCard = SNew(SBorder)
        .BorderImage(bFreeDanger ? &Paper().CoreDead : bHasReleased ? &Paper().FreeGreenActive : &Paper().FreeGreen)
        .Padding(FMargin(12.f, bShort ? 7.f : 9.f))
        [
            SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()[Pair(Label(TEXT("可分配余量"), 12.f, bFreeDanger ? Danger : GreenTitle, true), FreeTopRight)]
            + SVerticalBox::Slot().AutoHeight().Padding(0.f, 4.f, 0.f, 2.f)
            [
                MonoLabel(Points(Free), 21.f,
                    bFreeDanger ? Danger : Free > 0 ? GreenValue : GreenZero, true)
            ]
            + SVerticalBox::Slot().AutoHeight()[Label(FreeHint, 11.5f, bFreeDanger ? Danger : GreenSub)]
        ];

    const float Gap = 9.f;
    return SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.62f)[CrystalCard]
        + SHorizontalBox::Slot().FillWidth(0.88f).Padding(Gap, 0.f, 0.f, 0.f)[ShopsCard]
        + SHorizontalBox::Slot().FillWidth(0.88f).Padding(Gap, 0.f, 0.f, 0.f)[DefenseCard]
        + SHorizontalBox::Slot().FillWidth(0.96f).Padding(Gap, 0.f, 0.f, 0.f)[FreeCard];
}

TSharedRef<SWidget> STownEnergyRoster::Detail()
{
    using namespace TownRoster;
    if (!Grid.Rows.IsValidIndex(Selected))
    {
        return SNew(SBorder).BorderImage(&Paper().Card).Padding(16.f)
            [Label(TEXT("未选择设施"), 15.f, TextSecondary, true)];
    }
    const auto& Row = Grid.Rows[Selected];
    const int32 Cost = Units[SafeGroup(Row.Group)];
    const bool bOn = !Grid.bOffline && Draft.Feeds[Selected] == Supplied;
    const bool bShortHere = !Grid.bOffline && !bOn && Cost > Free;
    const FSlateBrush* PillBg = Grid.bOffline ? &Paper().DangerPill
        : bOn ? &Paper().OkPill
        : Draft.Feeds[Selected] == Disabled ? &Paper().MutedPill : &Paper().WarnPill;

    const float HeroW = bShort ? 314.f : 342.f;
    const float HeroH = bShort ? 104.f : 140.f;

    auto Box = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(13.f, bShort ? 7.f : 10.f))
        [
            Pair(Label(TEXT("当前设施"), 14.5f, TextPrimary, true),
                StatusPill(Changed(Selected) ? Status(Selected) + TEXT(" · 未应用") : Status(Selected), PillBg, Tint(Selected)))
        ]
        + SVerticalBox::Slot().AutoHeight()
        [
            Click(
                SNew(SOverlay)
                + SOverlay::Slot()
                [
                    SNew(SBorder).BorderImage(&Paper().InsetPlain).Padding(0.f).HAlign(HAlign_Center)
                    [Photo(Selected, HeroW, HeroH)]
                ]
                + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(8.f)
                [
                    SNew(SBorder).BorderImage(&Paper().BadgeOver).Padding(FMargin(7.f, 3.f))
                    [
                        MonoLabel(FString::Printf(TEXT("%s · #%s"), Sides[SafeSide(Row.Side)], *SerialText(Row)),
                            11.5f, TextPrimary, true)
                    ]
                ]
                + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(8.f)
                [
                    SNew(SBorder).BorderImage(&Paper().SurveyCta.Normal).Padding(FMargin(9.f, 4.f))
                    [Label(TEXT("◎ 实景俯视"), 12.f, HUDGoldLight, true)]
                ],
                [this] { Show(EPopup::Survey); }, !Busy())
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(13.f, bShort ? 7.f : 10.f, 13.f, 0.f))
        [
            Pair(
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[Label(BaseTitle(Row), 16.f, TextPrimary, true)]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(6.f, 0.f, 0.f, 0.f)
                [MonoLabel(SerialText(Row), 14.f, HUDGoldLight, true)],
                MonoLabel(TEXT("单耗 ") + Points(Cost), 13.5f, HUDGoldLight, true))
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(13.f, 4.f, 13.f, 0.f))
        [
            Pair(MonoLabel(Coords(Row), 12.5f, TextSecondary, false),
                Label(Sides[SafeSide(Row.Side)], 12.f, TextTertiary))
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(FMargin(13.f, bShort ? 7.f : 10.f, 13.f, bShortHere ? 6.f : (bShort ? 8.f : 11.f)))
        [Action(Selected)];

    if (bShortHere)
    {
        int32 SuggestIdx = INDEX_NONE;
        int32 SuggestScore = -1;
        for (int32 I : Order)
        {
            if (Draft.Feeds[I] != Supplied) continue;
            const int32 G = SafeGroup(Grid.Rows[I].Group);
            const int32 Score = Units[G] * 10 + (G == Gate ? 0 : 100);
            if (Score > SuggestScore) { SuggestScore = Score; SuggestIdx = I; }
        }
        auto HelperRow = SNew(SHorizontalBox);
        if (SuggestIdx != INDEX_NONE)
        {
            const int32 ReleasePts = Units[SafeGroup(Grid.Rows[SuggestIdx].Group)];
            HelperRow->AddSlot().FillWidth(1.f)
            [
                Button(FString::Printf(TEXT("可释放 %s (+%d)"), *BaseTitle(Grid.Rows[SuggestIdx]), ReleasePts),
                    [this, SuggestIdx] { Select(SuggestIdx, true); }, !Busy(), false, FString(), false, 27.f)
            ];
        }
        if (CoreTier < Cap)
        {
            HelperRow->AddSlot().AutoWidth().Padding(SuggestIdx != INDEX_NONE ? 6.f : 0.f, 0.f, 0.f, 0.f)
            [
                Button(TEXT("升级 +20"), [this] { Show(EPopup::Upgrade); }, !Busy(), true, FString(), false, 27.f)
            ];
        }
        Box->AddSlot().AutoHeight().Padding(FMargin(13.f, 0.f, 13.f, bShort ? 8.f : 10.f))[HelperRow];
    }

    return SNew(SBorder).BorderImage(&Paper().Card).Padding(1.f)[Box];
}

TSharedRef<SWidget> STownEnergyRoster::Ledger()
{
    using namespace TownRoster;
    const auto* Owner = Talk.Get();
    const auto* Core = Owner ? Owner->EnergySpeaker() : nullptr;
    const bool bNeedsBlock = Core && RequiresCrystalBlockRepair(*Core);
    const int32 RepairPrice = bNeedsBlock ? 0 : RepairCost(CoreTier, Core ? Core->Durability : float(CoreLife));

    auto Items = SNew(SScrollBox);
    ColdSteelUI::ApplyGoldScroll(Items);

    if (Grid.bOffline)
    {
        Items->AddSlot().Padding(FMargin(2.f, 4.f, 4.f, 8.f))
        [
            SNew(SBorder).BorderImage(&Paper().DangerPill).Padding(FMargin(12.f, 10.f))
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()[Label(TEXT("魔晶损毁 · 城镇断电"), 14.5f, Danger, true)]
                + SVerticalBox::Slot().AutoHeight().Padding(0.f, 6.f, 0.f, 10.f)
                [Label(bNeedsBlock
                    ? TEXT("金色悬浮魔晶已倒伏损毁。需先前往西侧城门外（罗盘 W 方向）解救工坊工匠·劳伦斯取回「金色高能魔晶块」，再回教堂向修女交差解锁「修复水晶」。")
                    : TEXT("全部营业商铺、城镇照明与城防设施已停止供电。火把仍可正常使用。"),
                    12.5f, TextPrimary, false, true, 1.35f)]
                + SVerticalBox::Slot().AutoHeight()
                [
                    Button(bNeedsBlock
                        ? FString::Printf(TEXT("需先向修女交差（魔晶块 %lld / 1）"), PlayerCrystalBlocks)
                        : FString::Printf(TEXT("原地修复魔晶（%d 灵魂）"), RepairPrice),
                        [this] { Notice.Reset(); bWarning = false; Show(EPopup::Repair); },
                        !Busy(), false, FString(), true, 34.f)
                ]
            ]
        ];
        return SNew(SBorder).BorderImage(&Paper().Card).Padding(FMargin(11.f, 9.f))[Items];
    }

    auto AddSectionHeader = [&](const FString& Caption, int32 Count, const FLinearColor& BadgeColor)
    {
        Items->AddSlot().Padding(FMargin(2.f, 3.f, 4.f, 7.f))
        [
            Pair(Label(Caption, 14.f, TextPrimary, true),
                MonoLabel(FString::Printf(TEXT("%d 项"), Count), 12.f, BadgeColor, true))
        ];
    };

    auto AddEntry = [&](int32 Index, bool bOffer)
    {
        const auto& Row = Grid.Rows[Index];
        const int32 Cost = Units[SafeGroup(Row.Group)];
        const int32 Diff = Cost * (int32(Draft.Feeds[Index] == Supplied) - int32(Row.Feed == Supplied));
        auto RowBox = SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
            [
                Click(
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight()
                    [
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[Label(BaseTitle(Row), 13.f, TextPrimary, true)]
                        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(5.f, 0.f, 0.f, 0.f)
                        [MonoLabel(SerialText(Row), 11.5f, HUDGoldLight, true)]
                    ]
                    + SVerticalBox::Slot().AutoHeight().Padding(0.f, 2.f, 0.f, 0.f)
                    [MonoLabel(FString::Printf(TEXT("%s · %s"), Sides[SafeSide(Row.Side)], *Coords(Row)), 11.f, TextSecondary, false)],
                    [this, Index] { Select(Index, true); })
            ];
        if (bOffer)
        {
            if (Free >= Cost)
            {
                RowBox->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(6.f, 0.f, 0.f, 0.f)
                [
                    Button(FString::Printf(TEXT("分配 %d点"), Cost), [this, Index] { Toggle(Index); },
                        Editable(), true, FString(), false, 26.f)
                ];
            }
            else
            {
                RowBox->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(6.f, 0.f, 0.f, 0.f)
                [
                    SNew(SBorder).BorderImage(&Paper().WarnPill).Padding(FMargin(7.f, 3.f))
                    [MonoLabel(FString::Printf(TEXT("缺 %d 点"), Cost - Free), 11.5f, Warning, true)]
                ];
            }
        }
        else
        {
            const FSlateBrush* Pill = Diff < 0 ? &Paper().OkPill : &Paper().GoldPill;
            const FLinearColor Color = Diff < 0 ? Success : HUDGoldLight;
            RowBox->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(6.f, 0.f, 0.f, 0.f)
            [
                SNew(SBorder).BorderImage(Pill).Padding(FMargin(7.f, 3.f))
                [MonoLabel(FString::Printf(TEXT("%+d 点"), Diff), 12.f, Color, true)]
            ];
        }
        Items->AddSlot()[Line()];
        Items->AddSlot().Padding(FMargin(2.f, 5.f, 4.f, 5.f))[RowBox];
    };

    if (DeltaCount > 0)
    {
        AddSectionHeader(TEXT("本次调整"), DeltaCount, HUDGoldLight);
        for (int32 I : Order) if (Changed(I)) AddEntry(I, false);
        if (WaitingCount > 0) Items->AddSlot().Padding(0.f, 6.f)[Line()];
    }

    if (WaitingCount > 0)
    {
        AddSectionHeader(TEXT("待供电队列"), WaitingCount, Warning);
        TArray<int32> Affordable, ShortList;
        for (int32 I : Order)
        {
            if (Draft.Feeds[I] != Waiting) continue;
            if (Units[SafeGroup(Grid.Rows[I].Group)] <= Free) Affordable.Add(I);
            else ShortList.Add(I);
        }
        for (int32 I : Affordable) AddEntry(I, true);
        for (int32 I : ShortList) AddEntry(I, true);
    }

    if (DeltaCount == 0 && WaitingCount == 0)
    {
        AddSectionHeader(TEXT("调度账本"), 0, TextTertiary);
        Items->AddSlot()[Line()];
        Items->AddSlot().Padding(FMargin(2.f, 10.f, 4.f, 4.f))
        [
            Label(Grid.bManual
                ? TEXT("手动模式运行中：新建设施将进入待供电队列，已停用设施保持关闭。")
                : TEXT("自动模式运行中：当前全部设施均已按容量自动供电。停用任意设施可释放能源。"),
                12.5f, TextSecondary, false, true, 1.35f)
        ];
    }
    else
    {
        Items->AddSlot().Padding(FMargin(2.f, 8.f, 4.f, 2.f))
        [
            Label(Dirty() ? TEXT("提示：点击底部「应用分配」前不会改变实际供电。")
                : TEXT("可先停用低优先级设施腾出能源，或点击左上角直接升级魔晶。"),
                11.5f, TextTertiary, false, true, 1.3f)
        ];
    }

    return SNew(SBorder).BorderImage(&Paper().Card).Padding(FMargin(11.f, 9.f))[Items];
}

void STownEnergyRoster::BuildPopup()
{
    using namespace TownRoster;
    const bool Open = Popup != EPopup::None;
    const bool Survey = Popup == EPopup::Survey;
    Backdrop->SetBorderBackgroundColor(Survey ? FLinearColor::Transparent : FLinearColor::White);
    Body->SetVisibility(Survey ? EVisibility::Hidden : Open ? EVisibility::HitTestInvisible : EVisibility::SelfHitTestInvisible);
    PopupHost->SetVisibility(Open ? EVisibility::Visible : EVisibility::Collapsed);
    if (!Open) { PopupHost->SetContent(SNullWidget::NullWidget); return; }
    if (Survey) { PopupHost->SetContent(SurveyControls()); return; }

    auto ContentBox = SNew(SVerticalBox);
    auto Add = [&](TSharedRef<SWidget> Widget, float PadY = 5.f)
    {
        ContentBox->AddSlot().AutoHeight().Padding(0.f, PadY)[Widget];
    };
    auto Dismiss = [this] { if (!Busy()) Show(EPopup::None); };
    ColdSteelNpcDialogueTheme::EDialogueAccent ChromeAccent = ColdSteelNpcDialogueTheme::EDialogueAccent::Gold;
    float ModalWidth = 520.f;

    if (Popup == EPopup::Shops)
    {
        ModalWidth = 540.f;
        const int32 ActiveShops = CountActiveShops(Grid.Shops);
        Add(Pair(Label(TEXT("营业场所 · 固定用能"), 18.f, TextPrimary, true),
            Button(TEXT("关闭"), Dismiss, true, false, TEXT("Esc"), false, 30.f)), 3.f);
        Add(Label(FString::Printf(TEXT("共 %d 处商铺营业中，固定优先保留 %d 点能源，不可手动停用。"),
            ActiveShops, Grid.Fixed()), 13.f, TextSecondary), 3.f);
        Add(Line(), 4.f);
        auto ShopsList = SNew(SScrollBox);
        ColdSteelUI::ApplyGoldScroll(ShopsList);
        for (int32 I = 0; I < Gate; ++I)
        {
            const bool bPresent = (Grid.Shops & (1 << I)) != 0;
            const bool bFed = bPresent && !Grid.bOffline;
            auto Pips = SNew(SHorizontalBox);
            for (int32 P = 0; P < 8; ++P)
            {
                const FSlateBrush* PipBrush = P >= Units[I] ? &Paper().PipEmpty
                    : bFed ? &Paper().PipGold : bPresent ? &Paper().PipDanger : &Paper().PipEmpty;
                Pips->AddSlot().AutoWidth().Padding(1.5f, 0.f)
                    [SNew(SBox).WidthOverride(10.f).HeightOverride(7.f)[SNew(SBorder).BorderImage(PipBrush)]];
            }
            auto Row = SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
                [Label(TownEnergy::Name(I), 13.5f, bFed ? TextPrimary : TextTertiary, bFed)]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(10.f, 0.f)[Pips]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                [
                    SNew(SBox).WidthOverride(56.f).HAlign(HAlign_Right)
                    [
                        MonoLabel(bFed ? Points(Units[I]) : bPresent ? FString(TEXT("停电")) : FString(TEXT("未营业")),
                            13.f, bFed ? HUDGoldLight : bPresent ? Danger : TextTertiary, true)
                    ]
                ];
            ShopsList->AddSlot().Padding(FMargin(4.f, 5.f))[Row];
            if (I + 1 < Gate) ShopsList->AddSlot()[Line()];
        }
        Add(SNew(SBox).MaxDesiredHeight(390.f)[ShopsList], 4.f);
    }
    else if (Popup == EPopup::Upgrade)
    {
        const int32 L = FMath::Max(1, CoreTier);
        const bool bMaxed = L >= Cap;
        const int32 NeedIngots = bMaxed ? 0 : Ingots(L);
        const int32 NeedSouls = bMaxed ? 0 : Price(L);
        const bool bHasIngots = PlayerIngots >= NeedIngots;
        const bool bHasSouls = PlayerSouls >= NeedSouls;
        const bool bCanConfirm = !Busy() && !Grid.bOffline && !bMaxed && bHasIngots && bHasSouls;

        Add(Pair(
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[Label(TEXT("升级能源魔晶"), 18.f, TextPrimary, true)]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(10.f, 0.f, 0.f, 0.f)
            [
                SNew(SBorder).BorderImage(&Paper().GoldPill).Padding(FMargin(7.f, 2.f))
                [MonoLabel(bMaxed ? FString::Printf(TEXT("Lv.%d 满级"), L) : FString::Printf(TEXT("Lv.%d → Lv.%d"), L, L + 1),
                    12.f, HUDGoldLight, true)]
            ],
            Button(TEXT("取消"), Dismiss, !Busy(), false, TEXT("Esc"), false, 30.f)), 3.f);
        Add(Line(), 4.f);

        if (!bMaxed)
        {
            auto MakeStatCard = [&](const FString& Caption, int32 Before, int32 After, const FString& Delta) -> TSharedRef<SWidget>
            {
                return SNew(SBorder).BorderImage(&Paper().CardSub).Padding(FMargin(12.f, 9.f))
                [
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight()[Label(Caption, 12.f, TextSecondary, true)]
                    + SVerticalBox::Slot().AutoHeight().Padding(0.f, 4.f, 0.f, 2.f)
                    [MonoLabel(FString::Printf(TEXT("%d → %d"), Before, After), 18.f, HUDGoldLight, true)]
                    + SVerticalBox::Slot().AutoHeight()[MonoLabel(Delta, 11.5f, Success, true)]
                ];
            };
            Add(SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1.f)[MakeStatCard(TEXT("最大能源容量"), Capacity(L), Capacity(L + 1), TEXT("+20 点配额"))]
                + SHorizontalBox::Slot().FillWidth(1.f).Padding(10.f, 0.f, 0.f, 0.f)
                [MakeStatCard(TEXT("魔晶最大生命"), MaxLife(L), MaxLife(L + 1), FString::Printf(TEXT("+%d 生命上限"), LifeStep))], 4.f);

            Add(SNew(SBorder).BorderImage(&Paper().InsetPlain).Padding(FMargin(12.f, 10.f))
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()
                [
                    Pair(Label(TEXT("高密度魔晶锭"), 13.5f, TextPrimary, true),
                        MonoLabel(FString::Printf(TEXT("%lld / %d"), PlayerIngots, NeedIngots), 14.f,
                            bHasIngots ? Success : Danger, true))
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(0.f, 7.f)[Line()]
                + SVerticalBox::Slot().AutoHeight()
                [
                    Pair(Label(TEXT("灵魂余额"), 13.5f, TextPrimary, true),
                        MonoLabel(FString::Printf(TEXT("%lld / %d"), PlayerSouls, NeedSouls), 14.f,
                            bHasSouls ? Success : Danger, true))
                ]
            ], 4.f);
        }

        Add(Label(FString::Printf(TEXT("每块魔晶矿可在高炉炼成一锭。升级增加 %d 生命，保留原有损伤。"), LifeStep), 12.5f, TextSecondary, false, true, 1.35f), 3.f);
        if (Dirty())
        {
            Add(Label(TEXT("提示：当前有未应用的草稿分配，升级刷新容量后草稿将同步重置。"), 12.f, Warning, true, true, 1.3f), 2.f);
        }
        if (bWarning && !Notice.IsEmpty())
        {
            Add(Label(Notice, 13.f, Danger, true, true, 1.3f), 2.f);
        }
        Add(SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1.f)[Button(TEXT("取消"), Dismiss, !Busy())]
            + SHorizontalBox::Slot().FillWidth(1.35f).Padding(10.f, 0.f, 0.f, 0.f)
            [
                Button(bBuyingCore ? TEXT("正在结算…") : bMaxed ? TEXT("已满级")
                    : FString::Printf(TEXT("确认升级至 Lv.%d"), L + 1),
                    [this] { StartCorePurchase(true); }, bCanConfirm, true)
            ], 6.f);
    }
    else if (Popup == EPopup::Repair)
    {
        if (Grid.bOffline) ChromeAccent = ColdSteelNpcDialogueTheme::EDialogueAccent::Crimson;
        const auto* Owner = Talk.Get();
        const auto* Core = Owner ? Owner->EnergySpeaker() : nullptr;
        const bool bNeedsBlock = Core && RequiresCrystalBlockRepair(*Core);
        const float ExactDurability = Core ? Core->Durability : float(CoreLife);
        const int32 MissingLife = FMath::Max(0, CoreMaxLife - CoreLife);
        const int32 NeedSouls = bNeedsBlock ? 0 : RepairCost(CoreTier, ExactDurability);
        const bool bHasBlock = PlayerCrystalBlocks >= 1;
        const bool bHasSouls = PlayerSouls >= NeedSouls;
        const bool bCanConfirm = !Busy() && !bNeedsBlock && MissingLife > 0 && bHasSouls;
        const float LifeFrac = CoreMaxLife > 0 ? float(CoreLife) / float(CoreMaxLife) : 0.f;

        Add(Pair(
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[Label(TEXT("修复能源魔晶"), 18.f, TextPrimary, true)]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(10.f, 0.f, 0.f, 0.f)
            [
                StatusPill(Grid.bOffline ? TEXT("魔晶已损毁") : MissingLife > 0 ? TEXT("耐久受损") : TEXT("状态完好"),
                    Grid.bOffline ? &Paper().DangerPill : MissingLife > 0 ? &Paper().WarnPill : &Paper().OkPill,
                    Grid.bOffline ? Danger : MissingLife > 0 ? Warning : Success)
            ],
            Button(TEXT("取消"), Dismiss, !Busy(), false, TEXT("Esc"), false, 30.f)), 3.f);
        Add(Line(), 4.f);

        Add(SNew(SBorder).BorderImage(&Paper().CardSub).Padding(FMargin(12.f, 10.f))
        [
            SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()
            [
                Pair(Label(TEXT("当前生命 → 修复后"), 12.5f, TextSecondary, true),
                    MonoLabel(FString::Printf(TEXT("%d / %d  (+%d)"), CoreLife, CoreMaxLife, MissingLife),
                        13.5f, Grid.bOffline ? Danger : HUDGoldLight, true))
            ]
            + SVerticalBox::Slot().AutoHeight().Padding(0.f, 6.f, 0.f, 0.f)
            [
                SNew(SColdSteelEnergyBar).Height(10.f).FirstFrac(LifeFrac)
                .FirstColor(Grid.bOffline ? Danger : Health)
            ]
        ], 4.f);

        Add(SNew(SBorder).BorderImage(&Paper().InsetPlain).Padding(FMargin(12.f, 10.f))
        [
            bNeedsBlock
                ? Pair(Label(TEXT("首次唤醒材料（无需灵魂）"), 13.5f, TextPrimary, true),
                    MonoLabel(FString::Printf(TEXT("金色高能魔晶块  %lld / 1"), PlayerCrystalBlocks), 14.5f,
                        bHasBlock ? Success : Danger, true))
                : Pair(Label(TEXT("修复费用（仅消耗灵魂）"), 13.5f, TextPrimary, true),
                    MonoLabel(FString::Printf(TEXT("%lld / %d"), PlayerSouls, NeedSouls), 14.5f,
                        bHasSouls ? Success : Danger, true))
        ], 4.f);

        Add(Label(bNeedsBlock
            ? (bHasBlock
                ? TEXT("你已带着「金色高能魔晶块」。请先返回教堂向修女交差，打开村庄建设面板并解锁首个科技点「修复水晶」以唤醒魔晶。")
                : TEXT("魔晶核心在「通道崩溃」的震荡中碎裂倒伏。请先前往西侧城门外（罗盘 W 方向）解救被围攻的工坊工匠·劳伦斯，取回「金色高能魔晶块」后向修女交差。"))
            : Grid.bOffline
            ? TEXT("修复至满生命后，全部商铺、城镇照明与已配置城防将立即恢复供电。")
            : TEXT("按缺损比例仅消耗灵魂，立即补满当前等级耐久上限。"),
            12.5f, TextSecondary, false, true, 1.35f), 3.f);
        if (bWarning && !Notice.IsEmpty())
        {
            Add(Label(Notice, 13.f, Danger, true, true, 1.3f), 2.f);
        }
        const FString RepairCta = bBuyingCore ? TEXT("正在修复…")
            : bNeedsBlock ? (bHasBlock ? TEXT("请先向修女交差解锁「修复水晶」") : TEXT("请先前往西侧城门外解救劳伦斯"))
            : FString::Printf(TEXT("支付 %d 灵魂并修复"), NeedSouls);
        Add(SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1.f)[Button(TEXT("取消"), Dismiss, !Busy())]
            + SHorizontalBox::Slot().FillWidth(1.35f).Padding(10.f, 0.f, 0.f, 0.f)
            [
                Button(RepairCta, [this] { StartCorePurchase(false); }, bCanConfirm, !Grid.bOffline, FString(), Grid.bOffline)
            ], 6.f);
    }
    else
    {
        const bool bIsGate = Popup == EPopup::Gates;
        if (bIsGate) ChromeAccent = ColdSteelNpcDialogueTheme::EDialogueAccent::Crimson;
        Add(Label(bIsGate ? TEXT("停用城门供电确认") : TEXT("放弃未应用的调整？"), 18.f, TextPrimary, true), 3.f);
        Add(Line(), 4.f);
        if (bIsGate)
        {
            auto Gates = SNew(SScrollBox);
            ColdSteelUI::ApplyGoldScroll(Gates);
            for (int32 I : Order)
            {
                if (Grid.Rows[I].Group == Gate && Grid.Rows[I].Feed == Supplied && Changed(I))
                {
                    Gates->AddSlot().Padding(FMargin(2.f, 4.f))
                    [
                        Pair(Label(Title(Grid.Rows[I]), 13.5f, Warning, true),
                            MonoLabel(Coords(Grid.Rows[I]), 12.5f, Warning, false))
                    ];
                }
            }
            Add(SNew(SBox).MaxDesiredHeight(220.f)[Gates], 3.f);
        }
        Add(Label(bIsGate
            ? TEXT("以上城门断电后将应急开启。确认同时应用本次所有能源调整吗？")
            : TEXT("返回后将保留上一次生效的供电方案，丢弃本次草稿修改。"),
            13.f, TextSecondary, false, true, 1.35f), 4.f);
        Add(SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1.f)[Button(TEXT("继续编辑"), Dismiss)]
            + SHorizontalBox::Slot().FillWidth(1.f).Padding(10.f, 0.f, 0.f, 0.f)
            [
                Button(bIsGate ? TEXT("确认应用") : TEXT("放弃修改"), [this, bIsGate]
                {
                    if (bIsGate) Apply(true);
                    else OnBack.ExecuteIfBound();
                }, true, !bIsGate, FString(), bIsGate)
            ], 6.f);
    }

    auto ModalCard = ColdSteelNpcDialogueTheme::MakeCardChrome(
        SNew(SBox).Padding(FMargin(20.f, 14.f))[ContentBox], ChromeAccent);

    PopupHost->SetContent(
        SNew(SBorder).BorderImage(&Paper().Shade).HAlign(HAlign_Center).VAlign(VAlign_Center)
        [SNew(SBox).WidthOverride(ModalWidth)[ModalCard]]);
}
