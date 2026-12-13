#include "SOutpostUpgradePanel.h"
#include "ColdSteelMarketCardStyle.h"
#include "ColdSteelScrollBar.h"
#include "ColdSteelUIStyle.h"
#include "SHorseMarketPlate.h"
#include "../NPC/ChapelDialogueComponent.h"
#include "Brushes/SlateNoResource.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SSpacer.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
using namespace ColdSteelUI;
using namespace VillageOutpostUpgrades;

FText OText(const FString& S) { return FText::FromString(S); }

FSlateFontInfo OFont(float Px, ETextWeight Weight = ETextWeight::Regular)
{
    return TextFont(Px * 0.75f, Weight);
}

// Match SSiegeWorkshopMarket (城防升级栏) brushes pixel-for-pixel.
const FSlateBrush& PillDarkBrush()
{
    static const FSlateBrush B = RoundedBrush(Gray(15, 212), 4.f, FLinearColor(222.f / 255.f, 222.f / 255.f, 222.f / 255.f, 0.24f), 1.f);
    return B;
}
const FSlateBrush& PillGoldBrush()
{
    static const FSlateBrush B = RoundedBrush(FLinearColor::FromSRGBColor(FColor(26, 21, 14, 228)), 4.f, HUDGold, 1.f);
    return B;
}
const FSlateBrush& PillMutedBrush()
{
    static const FSlateBrush B = RoundedBrush(Gray(22, 220), 4.f, Gray(222, 30), 1.f);
    return B;
}
const FSlateBrush& StripNormalBrush()
{
    static const FSlateBrush B = RoundedBrush(Gray(13, 188), 5.f, Gray(222, 22), 1.f);
    return B;
}
const FSlateBrush& OfferNormalBrush()
{
    static const FSlateBrush B = RoundedBrush(Gray(255, 9), 6.f, Gray(222, 24), 1.f);
    return B;
}
const FSlateBrush& OfferSelectedBrush()
{
    static const FSlateBrush B = RoundedBrush(FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, 0.08f), 6.f, FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, 0.74f), 1.3f);
    return B;
}
const FSlateBrush& OfferMaxedBrush()
{
    static const FSlateBrush B = RoundedBrush(FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, 0.11f), 6.f, FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, 0.44f), 1.f);
    return B;
}
const FSlateBrush& IconWellBrush(bool bHighlight)
{
    static const FSlateBrush On = RoundedBrush(FLinearColor::FromSRGBColor(FColor(24, 22, 18, 236)), 6.f, FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, 0.56f), 1.f);
    static const FSlateBrush Off = RoundedBrush(Gray(16, 228), 6.f, Gray(222, 28), 1.f);
    return bHighlight ? On : Off;
}
const FSlateBrush& PipEmptyBrush() { static const FSlateBrush B = RoundedBrush(Gray(255, 26), 1.5f, Gray(255, 58), 0.7f); return B; }
const FSlateBrush& PipMidBrush() { static const FSlateBrush B = RoundedBrush(MountStamina, 1.5f, MountStamina, 0.f); return B; }
const FSlateBrush& PipGoldBrush() { static const FSlateBrush B = RoundedBrush(HUDGoldLight, 1.5f, HUDGoldLight, 0.f); return B; }
const FSlateBrush& TrackDoneBrush() { static const FSlateBrush B = RoundedBrush(Enhanced, 1.5f, FLinearColor::Transparent, 0.f); return B; }
const FSlateBrush& TrackFullBrush() { static const FSlateBrush B = RoundedBrush(HUDGoldLight, 1.5f, FLinearColor::Transparent, 0.f); return B; }
const FSlateBrush& TrackNextBrush()
{
    static const FSlateBrush B = RoundedBrush(FLinearColor(HUDGoldLight.R, HUDGoldLight.G, HUDGoldLight.B, 0.34f), 1.5f, FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, 0.88f), 0.8f);
    return B;
}
const FSlateBrush& TrackIdleBrush() { static const FSlateBrush B = RoundedBrush(Gray(255, 22), 1.5f, FLinearColor::Transparent, 0.f); return B; }
const FSlateBrush& RuleBrush() { static const FSlateBrush B = RoundedBrush(Gray(222, 22), 0.f, FLinearColor::Transparent, 0.f); return B; }
const FSlateBrush& GoldBarBrush() { static const FSlateBrush B = RoundedBrush(HUDGold, 1.f, FLinearColor::Transparent, 0.f); return B; }

const FButtonStyle& TransparentRowButtonStyle()
{
    static const FButtonStyle Style = []
    {
        FButtonStyle S = FCoreStyle::Get().GetWidgetStyle<FButtonStyle>("NoBorder");
        S.SetNormal(FSlateNoResource())
         .SetHovered(RoundedBrush(Gray(255, 7), 6.f, FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, 0.34f), 1.f))
         .SetPressed(RoundedBrush(Gray(255, 13), 6.f, HUDGold, 1.2f))
         .SetNormalPadding(FMargin(0))
         .SetPressedPadding(FMargin(0));
        return S;
    }();
    return Style;
}
}

void SOutpostUpgradePanel::Construct(const FArguments& InArgs)
{
    Conversation = InArgs._Conversation;
    ActiveOutpost = InArgs._SelectedOutpost;
    ActiveTrack = InArgs._SelectedTrack;
    Query = InArgs._SearchQuery;
    GetBrush = InArgs._GetBrush;
    OnSelectOutpost = InArgs._OnSelectOutpost;
    OnSelectTrack = InArgs._OnSelectTrack;
    OnUpgradeTrack = InArgs._OnUpgradeTrack;

    const auto* Conv = Conversation.Get();
    const uint64 Ranks = Conv ? Conv->OutpostUpgradeRanks() : uint64(0);
    const uint64 RanksExt = Conv ? Conv->OutpostUpgradeRanksExt() : uint64(0);
    const int64 Souls = Conv ? Conv->WorkshopBalance() : int64(0);
    const bool bPending = Conv && Conv->IsPending();
    const bool bLumberRepaired = Conv && Conv->LumberMillQuestState().bRepaired;
    const bool bQuarryRepaired = Conv && Conv->QuarryQuestState().bRepaired;
    const bool bIronMineRepaired = Conv && Conv->IronMineQuestState().bRepaired;
    const bool bWitchHutOccupied = Conv && Conv->BuildingRepaired(TEXT("witch_hut_outpost"));
    const bool bObservatoryUnlocked = Conv && (Conv->ScientistRescueQuestState().bScientistRescued || Conv->ScientistRescueQuestState().IsCompleted());
    const bool bHunterLodgeRepaired = bLumberRepaired;
    const bool bActiveRepaired = (ActiveOutpost == EOutpost::HunterLodge) ? bHunterLodgeRepaired
        : ((ActiveOutpost == EOutpost::IronMine) ? bIronMineRepaired
            : ((ActiveOutpost == EOutpost::Observatory) ? bObservatoryUnlocked
                : ((ActiveOutpost == EOutpost::WitchHut) ? bWitchHutOccupied
                    : ((ActiveOutpost == EOutpost::Quarry) ? bQuarryRepaired : bLumberRepaired))));

    static const FScrollBoxStyle ScrollStyle = FScrollBoxStyle()
        .SetTopShadowBrush(FSlateNoResource()).SetBottomShadowBrush(FSlateNoResource())
        .SetLeftShadowBrush(FSlateNoResource()).SetRightShadowBrush(FSlateNoResource());

    const int32 BaseTrack = OutpostBaseTrack(ActiveOutpost);

    auto OffersList = SNew(SVerticalBox);
    for (int32 I = 0; I < TracksPerOutpost; ++I)
    {
        OffersList->AddSlot().AutoHeight().Padding(0, I == 0 ? 0.f : 8.f, 0, 0)
            [BuildTrackOfferRow(BaseTrack + I, Ranks, RanksExt, Souls, bActiveRepaired, bPending)];
    }

    auto Body = SNew(SVerticalBox)
        // 1) Row 1: 3 Resource Supply Camps (Lumber Mill / White Cliffs Quarry / Redridge Iron Mine)
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 7)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1).Padding(0, 0, 4, 0)
            [BuildCampCard(EOutpost::LumberMill, Ranks, RanksExt, bLumberRepaired, 122.f)]
            + SHorizontalBox::Slot().FillWidth(1).Padding(4, 0, 4, 0)
            [BuildCampCard(EOutpost::Quarry, Ranks, RanksExt, bQuarryRepaired, 122.f)]
            + SHorizontalBox::Slot().FillWidth(1).Padding(4, 0, 0, 0)
            [BuildCampCard(EOutpost::IronMine, Ranks, RanksExt, bIronMineRepaired, 122.f)]
        ]
        // 1b) Row 2: 3 Specialty & Research Outposts (Witch's Hut / Mountain Observatory / Hilltop Hunting Lodge)
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1).Padding(0, 0, 4, 0)
            [BuildCampCard(EOutpost::WitchHut, Ranks, RanksExt, bWitchHutOccupied, 114.f)]
            + SHorizontalBox::Slot().FillWidth(1).Padding(4, 0, 4, 0)
            [BuildCampCard(EOutpost::Observatory, Ranks, RanksExt, bObservatoryUnlocked, 114.f)]
            + SHorizontalBox::Slot().FillWidth(1).Padding(4, 0, 0, 0)
            [BuildCampCard(EOutpost::HunterLodge, Ranks, RanksExt, bHunterLodgeRepaired, 114.f)]
        ]
        // 2) 4-Column Compact Telemetry Strip + Gold Soul Pill
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 12)
        [BuildSummaryStrip(Ranks, RanksExt, Souls, bActiveRepaired)]
        // 3) Siege-style Section Divider
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 7, 0)
            [SNew(SBox).WidthOverride(2.5f).HeightOverride(12.f)[SNew(SImage).Image(&GoldBarBrush())]]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
            [
                SNew(STextBlock)
                .Text(OText(ActiveOutpost == EOutpost::HunterLodge ? TEXT("山顶狩猎小屋 · 强化项目")
                    : (ActiveOutpost == EOutpost::IronMine ? TEXT("赤岭铁矿场 · 强化项目")
                        : (ActiveOutpost == EOutpost::Observatory ? TEXT("山顶天文台 · 强化项目")
                            : (ActiveOutpost == EOutpost::WitchHut ? TEXT("林间研究站 · 强化项目")
                                : (ActiveOutpost == EOutpost::Quarry ? TEXT("白崖采石场 · 强化项目") : TEXT("林道伐木场 · 强化项目")))))))
                .Font(OFont(14.f, ETextWeight::SemiBold))
                .ColorAndOpacity(HUDGoldLight)
            ]
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center).Padding(10, 0, 10, 0)
            [SNew(SBox).HeightOverride(1.f)[SNew(SImage).Image(&RuleBrush())]]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
            [
                SNew(STextBlock)
                .Text(OText(TEXT("当前 → 下一级 · 点击查看全阶")))
                .Font(OFont(11.5f))
                .ColorAndOpacity(TextTertiary)
            ]
        ]
        // 4) 4 Horizontal Siege-style Offer Rows with Bespoke Icons + Inline Upgrade Buttons
        + SVerticalBox::Slot().AutoHeight()
        [OffersList];

    ChildSlot
    [
        SNew(SBox).Padding(FMargin(18, 12, 18, 14))
        [
            ApplyGoldScroll(
                SNew(SScrollBox)
                .Style(&ScrollStyle)
                .ScrollBarAlwaysVisible(false)
                + SScrollBox::Slot()
                [Body])
        ]
    ];
}

void SOutpostUpgradePanel::Tick(const FGeometry& AllottedGeometry, double InCurrentTime, float InDeltaTime)
{
    SCompoundWidget::Tick(AllottedGeometry, InCurrentTime, InDeltaTime);
    for (int32 I = 0; I < OutpostCount; ++I)
    {
        if (!CampButtons[I] || !CampPlates[I]) continue;
        const bool bIsSel = (I == static_cast<int32>(ActiveOutpost));
        const bool bOpen = bIsSel || CampButtons[I]->IsHovered();
        const float Next = FMath::Clamp(CampReveals[I] + InDeltaTime * (bOpen ? 5.f : -5.f), 0.f, 1.f);
        if (!FMath::IsNearlyEqual(Next, CampReveals[I], 0.0001f))
        {
            CampReveals[I] = Next;
            CampPlates[I]->SetReveal(EaseSmooth(Next));
        }
    }
}

TSharedRef<SWidget> SOutpostUpgradePanel::BuildCampCard(EOutpost Outpost, uint64 Ranks, uint64 RanksExt, bool bRepaired, float CardHeight)
{
    const int32 SlotIdx = static_cast<int32>(Outpost);
    const bool bSelected = (Outpost == ActiveOutpost);
    const bool bQuarry = (Outpost == EOutpost::Quarry);
    const bool bWitch = (Outpost == EOutpost::WitchHut);
    const bool bObservatory = (Outpost == EOutpost::Observatory);
    const bool bIronMine = (Outpost == EOutpost::IronMine);
    const bool bHunterLodge = (Outpost == EOutpost::HunterLodge);
    const int32 BaseTrack = OutpostBaseTrack(Outpost);
    const int32 TotalLv = OutpostTotalRankSplit(Ranks, RanksExt, Outpost);
    const int32 MaxLv = OutpostMaxTotalRank(Outpost);

    const FName PlateKey = bHunterLodge ? FName(TEXT("plate_hunterlodge"))
        : (bIronMine ? FName(TEXT("plate_ironmine"))
            : (bObservatory ? FName(TEXT("plate_observatory"))
                : (bWitch ? FName(TEXT("plate_witchhut"))
                    : (bQuarry ? FName(TEXT("plate_quarry")) : FName(TEXT("plate_lumber"))))));
    const FSlateBrush* PlateBrush = GetBrush ? GetBrush(PlateKey) : nullptr;

    auto PipsRow = SNew(SHorizontalBox);
    for (int32 P = 0; P < TracksPerOutpost; ++P)
    {
        const int32 R = RankSplit(Ranks, RanksExt, BaseTrack + P);
        const int32 Cap = MaxRank(BaseTrack + P);
        const FSlateBrush* Pip = (R >= Cap) ? &PipGoldBrush() : (R > 0 ? &PipMidBrush() : &PipEmptyBrush());
        PipsRow->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(P == 0 ? 0.f : 2.5f, 0, 0, 0)
            [SNew(SBox).WidthOverride(4.5f).HeightOverride(4.5f)[SNew(SImage).Image(Pip)]];
    }

    const FString Name = bHunterLodge ? TEXT("山顶狩猎小屋")
        : (bIronMine ? TEXT("赤岭铁矿场")
            : (bObservatory ? TEXT("山顶天文台")
                : (bWitch ? TEXT("林间研究站") : (bQuarry ? TEXT("白崖采石场") : TEXT("林道伐木场")))));
    const FString Subtitle = bRepaired
        ? (bHunterLodge ? TEXT("16:45 搭车 · 鲜肉 / 皮革 / 鲜蔬 / 暴击")
            : (bIronMine ? TEXT("15:50 发车 · 铁矿 / 精锭 / 稀矿")
                : (bObservatory ? TEXT("18:00 结算 · 灵魂 / 天象预报 / 副产")
                    : (bWitch ? TEXT("16:45 搭车 · 草药 / 药水 / 粉尘 / 卷轴")
                        : (bQuarry ? TEXT("15:30 发车 · 石料 / 矿脉 / 建材") : TEXT("16:45 发车 · 木材 / 木芯 / 建材"))))))
        : (bHunterLodge ? TEXT("待完成主线「收复伐木场」贯通运木马车")
            : (bIronMine ? TEXT("待完成「重夺赤岭铁矿场」")
                : (bObservatory ? TEXT("待完成「拯救科学家」")
                    : (bWitch ? TEXT("待占领「女巫小屋」") : (bQuarry ? TEXT("待完成「重建采石场」") : TEXT("待完成主线「收复伐木场」"))))));
    const FString StateText = !bRepaired
        ? (bHunterLodge ? TEXT("待通车") : (bObservatory ? TEXT("未解救") : (bWitch ? TEXT("未占领") : TEXT("未修复"))))
        : (bSelected ? TEXT("★ 检视") : TEXT("运行中"));
    const FSlateBrush* StatePill = !bRepaired ? &PillMutedBrush() : (bSelected ? &PillGoldBrush() : &PillDarkBrush());
    const FLinearColor StateColor = !bRepaired ? TextTertiary : (bSelected ? HUDGoldLight : TextSecondary);

    CampReveals[SlotIdx] = bSelected ? 1.f : 0.f;

    SAssignNew(CampButtons[SlotIdx], SButton)
        .ButtonStyle(&ColdSteelMarketCard::CardFrame(bSelected))
        .ContentPadding(1)
        .HAlign(HAlign_Fill)
        .VAlign(VAlign_Fill)
        .OnClicked_Lambda([this, Outpost]
        {
            if (OnSelectOutpost) OnSelectOutpost(Outpost);
            return FReply::Handled();
        })
        [
            SNew(SBox).HeightOverride(CardHeight).Clipping(EWidgetClipping::ClipToBounds)
            .Visibility(EVisibility::HitTestInvisible)
            [
                SNew(SOverlay)
                // Portrait Diorama Plate (matching SSiegeWorkshopMarket::MakeFacilityCard)
                + SOverlay::Slot()
                [
                    SAssignNew(CampPlates[SlotIdx], SHorseMarketPlate)
                    .Sharp(PlateBrush)
                    .PreferredHeight(CardHeight)
                    .CornerRadius(5.f)
                    .ShowScrim(true)
                    .CornerBrackets(false)
                    .PortraitFocus(FVector2f(0.50f, 0.50f))
                ]
                // Top Row: State Pill (Left) + Total Lv & 4 Track Pips (Right)
                + SOverlay::Slot().VAlign(VAlign_Top).Padding(8, 7)
                [
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                    [
                        SNew(SBorder).BorderImage(StatePill).Padding(FMargin(7, 2))
                        [SNew(STextBlock).Text(OText(StateText)).Font(OFont(11.f, ETextWeight::SemiBold)).ColorAndOpacity(StateColor)]
                    ]
                    + SHorizontalBox::Slot().FillWidth(1)[SNew(SSpacer)]
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                    [
                        SNew(SBorder).BorderImage(&PillDarkBrush()).Padding(FMargin(7, 2))
                        [
                            SNew(SHorizontalBox)
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 5, 0)
                            [
                                SNew(STextBlock)
                                .Text(OText(FString::Printf(TEXT("%d/%d"), TotalLv, MaxLv)))
                                .Font(OFont(11.f, ETextWeight::SemiBold))
                                .ColorAndOpacity(TotalLv >= MaxLv ? HUDGoldLight : TextPrimary)
                            ]
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[PipsRow]
                        ]
                    ]
                ]
                // Bottom Row: Crisp Shadowed Title + Concise 1-Line Subtitle
                + SOverlay::Slot().VAlign(VAlign_Bottom).Padding(10, 0, 10, 7)
                [
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight()
                    [
                        SNew(STextBlock)
                        .Text(OText(Name))
                        .Font(OFont(16.f, ETextWeight::SemiBold))
                        .ColorAndOpacity(FLinearColor(0.96f, 0.96f, 0.97f, 1.f))
                        .ShadowOffset(FVector2D(0, 1.5f))
                        .ShadowColorAndOpacity(FLinearColor(0, 0, 0, 0.90f))
                        .OverflowPolicy(ETextOverflowPolicy::Ellipsis)
                    ]
                    + SVerticalBox::Slot().AutoHeight().Padding(0, 1, 0, 0)
                    [
                        SNew(STextBlock)
                        .Text(OText(Subtitle))
                        .Font(OFont(11.5f))
                        .ColorAndOpacity(FLinearColor(0.80f, 0.80f, 0.83f, 1.f))
                        .ShadowOffset(FVector2D(0, 1.f))
                        .ShadowColorAndOpacity(FLinearColor(0, 0, 0, 0.92f))
                        .OverflowPolicy(ETextOverflowPolicy::Ellipsis)
                    ]
                ]
            ]
        ];

    if (CampPlates[SlotIdx])
    {
        CampPlates[SlotIdx]->SetSelected(bSelected);
        CampPlates[SlotIdx]->SetMuted(!bRepaired);
        CampPlates[SlotIdx]->SetReveal(bSelected ? 1.f : 0.f);
    }

    return CampButtons[SlotIdx].ToSharedRef();
}

TSharedRef<SWidget> SOutpostUpgradePanel::BuildSummaryStrip(uint64 Ranks, uint64 RanksExt, int64 Souls, bool bRepaired)
{
    const bool bQuarry = (ActiveOutpost == EOutpost::Quarry);
    const bool bWitch = (ActiveOutpost == EOutpost::WitchHut);
    const bool bObservatory = (ActiveOutpost == EOutpost::Observatory);
    const bool bIronMine = (ActiveOutpost == EOutpost::IronMine);
    const bool bHunterLodge = (ActiveOutpost == EOutpost::HunterLodge);
    const bool bSharedLumberWagon = bWitch || bHunterLodge;

    auto MakeCell = [](const FString& Key, const FString& Val, const FLinearColor& ValCol)
    {
        return SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 5, 0)
            [SNew(STextBlock).Text(OText(Key)).Font(OFont(12.f)).ColorAndOpacity(TextTertiary)]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
            [SNew(STextBlock).Text(OText(Val)).Font(OFont(12.5f, ETextWeight::SemiBold)).ColorAndOpacity(ValCol)];
    };

    if (bObservatory)
    {
        const int32 SoulRank = Rank(Ranks, static_cast<int32>(ETrack::ObservatorySouls));
        const int32 BaseSouls = DailyObservatoryBaseSouls(Ranks);
        const int32 ForecastRank = ObservatoryForecastRank(Ranks);
        const int32 ArcanaRank = Rank(Ranks, static_cast<int32>(ETrack::ObservatoryArcana));
        const int32 ChimeRank = Rank(Ranks, static_cast<int32>(ETrack::ObservatoryChime));
        const FString ForecastVal = ForecastRank >= 3 ? TEXT("5日+夜袭")
            : (ForecastRank == 2 ? TEXT("3日多事件") : (ForecastRank == 1 ? TEXT("24小时") : TEXT("近况30分")));
        const FString CritVal = ChimeRank >= 2 ? TEXT("45%×2.0")
            : (ChimeRank == 1 ? TEXT("30%×1.5") : TEXT("未解锁"));
        const FString ArcanaVal = ArcanaRank > 0
            ? FString::Printf(TEXT("Lv.%d 入仓"), ArcanaRank) : TEXT("未解锁");

        return SNew(SBorder)
            .BorderImage(&StripNormalBrush())
            .Padding(FMargin(10, 6, 10, 6))
            [
                SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1).HAlign(HAlign_Center).VAlign(VAlign_Center)
                [MakeCell(TEXT("日产"), FString::Printf(TEXT("+%d 灵魂"), BaseSouls), SoulRank > 0 ? HUDGoldLight : TextPrimary)]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(4, 0)[SNew(SBox).WidthOverride(1.f).HeightOverride(11.f)[SNew(SImage).Image(&RuleBrush())]]
                + SHorizontalBox::Slot().FillWidth(1.20f).HAlign(HAlign_Center).VAlign(VAlign_Center)
                [MakeCell(TEXT("预报"), bRepaired ? ForecastVal : TEXT("待解救"), !bRepaired ? TextTertiary : (ForecastRank > 0 ? HUDGoldLight : TextPrimary))]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(4, 0)[SNew(SBox).WidthOverride(1.f).HeightOverride(11.f)[SNew(SImage).Image(&RuleBrush())]]
                + SHorizontalBox::Slot().FillWidth(1.00f).HAlign(HAlign_Center).VAlign(VAlign_Center)
                [MakeCell(TEXT("暴击"), CritVal, ChimeRank > 0 ? HUDGoldLight : TextTertiary)]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(4, 0)[SNew(SBox).WidthOverride(1.f).HeightOverride(11.f)[SNew(SImage).Image(&RuleBrush())]]
                + SHorizontalBox::Slot().FillWidth(1.00f).HAlign(HAlign_Center).VAlign(VAlign_Center)
                [MakeCell(TEXT("副产"), ArcanaVal, ArcanaRank > 0 ? HUDGoldLight : TextTertiary)]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8, 0, 0, 0)
                [
                    SNew(SBorder).BorderImage(&PillGoldBrush()).Padding(FMargin(10, 2))
                    [
                        SNew(STextBlock)
                        .Text(OText(FString::Printf(TEXT("✦ %s 灵魂"), *FText::AsNumber(Souls).ToString())))
                        .Font(OFont(12.5f, ETextWeight::SemiBold))
                        .ColorAndOpacity(HUDGoldLight)
                    ]
                ]
            ];
    }

    const int32 ScaleRank = RankSplit(Ranks, RanksExt, OutpostBaseTrack(ActiveOutpost));
    const int32 ConvoyRank = bIronMine
        ? RankExt(RanksExt, static_cast<int32>(ETrack::IronMineConvoy))
        : Rank(Ranks, bQuarry ? 7 : 3);
    const int32 BaseQuota = bIronMine ? DailyIronOreQuota(RanksExt)
        : (bWitch ? DailyHerbEachQuota(Ranks) : (bQuarry ? DailyStoneQuota(Ranks) : DailyWoodQuota(Ranks)));
    const FString EtaStr = OutpostEtaText(ActiveOutpost, ConvoyRank);
    const float Tempo = WorkerActionRateScaleSplit(Ranks, RanksExt, ActiveOutpost);
    const bool bRescue = HasEmergencyConvoySplit(Ranks, RanksExt, bSharedLumberWagon ? EOutpost::LumberMill : ActiveOutpost);

    const FString DailyVal = bHunterLodge
        ? FString::Printf(TEXT("肉×%d/排×%d"), DailyHunterMeatChunkQuota(RanksExt), DailyHunterLargeSteakQuota(RanksExt))
        : (bIronMine
            ? FString::Printf(TEXT("铁矿×%d"), BaseQuota)
            : (bWitch ? FString::Printf(TEXT("药材各×%d"), BaseQuota)
                : (bQuarry ? FString::Printf(TEXT("石×%d"), BaseQuota) : FString::Printf(TEXT("木×%d"), BaseQuota))));
    const TCHAR* DepartStr = bIronMine ? TEXT("15:50") : (bQuarry ? TEXT("15:30") : TEXT("16:45"));

    return SNew(SBorder)
        .BorderImage(&StripNormalBrush())
        .Padding(FMargin(10, 6, 10, 6))
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1).HAlign(HAlign_Center).VAlign(VAlign_Center)
            [MakeCell(TEXT("日产"), DailyVal, ScaleRank > 0 ? HUDGoldLight : TextPrimary)]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(4, 0)[SNew(SBox).WidthOverride(1.f).HeightOverride(11.f)[SNew(SImage).Image(&RuleBrush())]]
            + SHorizontalBox::Slot().FillWidth(1.25f).HAlign(HAlign_Center).VAlign(VAlign_Center)
            [MakeCell(bSharedLumberWagon ? TEXT("搭车") : TEXT("抵城"),
                bRepaired ? FString::Printf(TEXT("%s→%s"), DepartStr, *EtaStr)
                    : (bHunterLodge ? TEXT("待通车") : (bWitch ? TEXT("待占领") : TEXT("待修复"))),
                !bRepaired ? TextTertiary : (ConvoyRank > 0 ? HUDGoldLight : TextPrimary))]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(4, 0)[SNew(SBox).WidthOverride(1.f).HeightOverride(11.f)[SNew(SImage).Image(&RuleBrush())]]
            + SHorizontalBox::Slot().FillWidth(0.95f).HAlign(HAlign_Center).VAlign(VAlign_Center)
            [MakeCell(TEXT("节拍"), FString::Printf(TEXT("%.2f×"), Tempo), Tempo > 1.001f ? HUDGoldLight : TextPrimary)]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(4, 0)[SNew(SBox).WidthOverride(1.f).HeightOverride(11.f)[SNew(SImage).Image(&RuleBrush())]]
            + SHorizontalBox::Slot().FillWidth(1.05f).HAlign(HAlign_Center).VAlign(VAlign_Center)
            [MakeCell(TEXT("补发"), bRescue ? TEXT("午前70%") : TEXT("未解锁"), bRescue ? HUDGoldLight : TextTertiary)]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8, 0, 0, 0)
            [
                SNew(SBorder).BorderImage(&PillGoldBrush()).Padding(FMargin(10, 2))
                [
                    SNew(STextBlock)
                    .Text(OText(FString::Printf(TEXT("✦ %s 灵魂"), *FText::AsNumber(Souls).ToString())))
                    .Font(OFont(12.5f, ETextWeight::SemiBold))
                    .ColorAndOpacity(HUDGoldLight)
                ]
            ]
        ];
}

TSharedRef<SWidget> SOutpostUpgradePanel::BuildTrackOfferRow(int32 TrackIdx, uint64 Ranks, uint64 RanksExt, int64 Souls, bool bRepaired, bool bPending)
{
    const int32 CurRank = RankSplit(Ranks, RanksExt, TrackIdx);
    const int32 Cap = MaxRank(TrackIdx);
    const bool bMaxed = CurRank >= Cap;
    const int32 Cost = Price(TrackIdx, CurRank);
    const bool bAffordable = bRepaired && !bMaxed && Souls >= Cost;
    const bool bCanUpgrade = bAffordable && !bPending;
    const bool bSelected = (TrackIdx == ActiveTrack);

    const FString Title = TrackTitle(TrackIdx);
    const FString Cat = TrackCategory(TrackIdx);
    const FString CurVal = TrackValueShort(TrackIdx, CurRank);
    const FString NextVal = bMaxed ? FString() : TrackValueShort(TrackIdx, CurRank + 1);
    const FString DeltaStr = TrackCompactDelta(TrackIdx, CurRank);

    bool bDimBySearch = false;
    if (!Query.IsEmpty())
    {
        const FString Combined = Title + Cat + CurVal + NextVal + TrackShortDesc(TrackIdx);
        bDimBySearch = !Combined.Contains(Query);
    }

    const FName IconKey(*FString::Printf(TEXT("track_%d"), TrackIdx));
    const FSlateBrush* IconBrush = GetBrush ? GetBrush(IconKey) : nullptr;
    TSharedRef<SWidget> IconWidget = IconBrush
        ? StaticCastSharedRef<SWidget>(SNew(SImage).Image(IconBrush))
        : StaticCastSharedRef<SWidget>(SNew(STextBlock).Text(OText(TrackGlyph(TrackIdx))).Font(OFont(20.f, ETextWeight::Bold)).ColorAndOpacity(HUDGoldLight));

    // Segmented level bar matching SSiegeWorkshopMarket::MakeOffer
    auto LevelTrack = SNew(SHorizontalBox);
    const float Gap = Cap > 4 ? 3.f : 4.f;
    for (int32 N = 0; N < Cap; ++N)
    {
        const FSlateBrush* SegBrush =
            (N < CurRank) ? (bMaxed ? &TrackFullBrush() : &TrackDoneBrush())
            : (!bMaxed && bRepaired && N == CurRank) ? &TrackNextBrush()
            : &TrackIdleBrush();
        LevelTrack->AddSlot().FillWidth(1).Padding(0, 0, (N + 1 == Cap) ? 0.f : Gap, 0)
            [SNew(SBox).HeightOverride(4.f)[SNew(SBorder).BorderImage(SegBrush)]];
    }

    const bool bObservatoryTrack = IsObservatoryTrack(TrackIdx);
    const bool bHunterTrack = IsHunterLodgeTrack(TrackIdx);
    const FString CostText = bMaxed ? FString()
        : !bRepaired ? (bHunterTrack ? TEXT("待伐木场通车") : (bObservatoryTrack ? TEXT("待解救科学家") : TEXT("待修复营地")))
        : bAffordable ? FString::Printf(TEXT("✦ %d 灵魂"), Cost)
        : FString::Printf(TEXT("✦ %d · 缺 %lld"), Cost, static_cast<long long>(Cost - Souls));
    const FLinearColor CostColor = !bRepaired ? TextTertiary : (bPending ? HUDGoldLight : (bAffordable ? TextSecondary : Danger));

    const FSlateBrush* CardBg = bSelected ? &OfferSelectedBrush() : (bMaxed ? &OfferMaxedBrush() : &OfferNormalBrush());

    // Build right-hand action column (inline direct Upgrade button just like Siege Workshop)
    TSharedRef<SWidget> RightCol = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right)
        [
            bMaxed
                ? StaticCastSharedRef<SWidget>(
                    SNew(SBorder).BorderImage(&PillGoldBrush()).Padding(FMargin(10, 4))
                    [SNew(STextBlock).Text(OText(TEXT("✓ 已满级"))).Font(OFont(12.5f, ETextWeight::SemiBold)).ColorAndOpacity(HUDGoldLight)])
                : StaticCastSharedRef<SWidget>(
                    SNew(SBox).MinDesiredWidth(84.f).HeightOverride(28.f)
                    [
                        SNew(SButton)
                        .ButtonStyle(&ColdSteelMarketCard::PurchaseStyle())
                        .IsEnabled(bCanUpgrade)
                        .HAlign(HAlign_Center).VAlign(VAlign_Center)
                        .ContentPadding(FMargin(10, 0))
                        .OnClicked_Lambda([this, TrackIdx, CurRank]
                        {
                            if (OnSelectTrack) OnSelectTrack(TrackIdx);
                            if (OnUpgradeTrack) OnUpgradeTrack(TrackIdx, CurRank);
                            return FReply::Handled();
                        })
                        [
                            SNew(STextBlock)
                            .Text(OText(bPending ? TEXT("结算中…") : !bRepaired ? (bHunterTrack ? TEXT("待通车") : (bObservatoryTrack ? TEXT("待解救") : TEXT("待修复"))) : TEXT("升级")))
                            .Font(OFont(13.f, ETextWeight::SemiBold))
                            .ColorAndOpacity(bCanUpgrade ? HUDGoldLight : TextTertiary)
                        ]
                    ])
        ]
        + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right).Padding(0, 4, 0, 0)
        [
            SNew(STextBlock)
            .Text(OText(CostText))
            .Font(OFont(11.5f))
            .ColorAndOpacity(CostColor)
            .Visibility(bMaxed ? EVisibility::Collapsed : EVisibility::HitTestInvisible)
        ];

    return SNew(SBorder)
        .BorderImage(CardBg)
        .Padding(FMargin(12, 9, 12, 9))
        .ColorAndOpacity(FLinearColor(1.f, 1.f, 1.f, bDimBySearch ? 0.35f : 1.f))
        [
            SNew(SHorizontalBox)
            // Clickable left+center area selects this track for the right-hand full-tier roadmap detail panel
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center).Padding(0, 0, 12, 0)
            [
                SNew(SButton)
                .ButtonStyle(&TransparentRowButtonStyle())
                .ContentPadding(FMargin(0))
                .OnClicked_Lambda([this, TrackIdx]
                {
                    if (OnSelectTrack) OnSelectTrack(TrackIdx);
                    return FReply::Handled();
                })
                [
                    SNew(SHorizontalBox)
                    // 54x54 Framed Bespoke RGBA Icon
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 12, 0)
                    [
                        SNew(SBox).WidthOverride(56.f).HeightOverride(56.f)
                        [
                            SNew(SBorder)
                            .BorderImage(&IconWellBrush(bSelected || CurRank > 0))
                            .Padding(FMargin(4))
                            .HAlign(HAlign_Center).VAlign(VAlign_Center)
                            [SNew(SBox).WidthOverride(48.f).HeightOverride(48.f)[IconWidget]]
                        ]
                    ]
                    // Center Progression Stack (Siege-style Title + Tier, Current -> Next + Delta, Segmented Bar)
                    + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
                    [
                        SNew(SVerticalBox)
                        // Line 1: Title + Rank + Category
                        + SVerticalBox::Slot().AutoHeight()
                        [
                            SNew(SHorizontalBox)
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                            [
                                SNew(STextBlock)
                                .Text(OText(Title))
                                .Font(OFont(14.5f, ETextWeight::SemiBold))
                                .ColorAndOpacity(bMaxed ? FLinearColor::FromSRGBColor(FColor(239, 228, 202)) : (bSelected ? HUDGoldLight : TextPrimary))
                            ]
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8, 1, 0, 0)
                            [
                                SNew(STextBlock)
                                .Text(OText(FString::Printf(TEXT("%d/%d 级"), CurRank, Cap)))
                                .Font(OFont(12.f, ETextWeight::SemiBold))
                                .ColorAndOpacity(bMaxed ? HUDGoldLight : (CurRank > 0 ? HUDGold : TextTertiary))
                            ]
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8, 1, 0, 0)
                            [
                                SNew(SBorder).BorderImage(&PillMutedBrush()).Padding(FMargin(6, 0.5f))
                                [SNew(STextBlock).Text(OText(Cat)).Font(OFont(10.5f)).ColorAndOpacity(TextTertiary)]
                            ]
                        ]
                        // Line 2: Current -> Next + Green Delta
                        + SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 0)
                        [
                            SNew(SHorizontalBox)
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                            [
                                SNew(STextBlock)
                                .Text(OText(CurVal))
                                .Font(OFont(14.f))
                                .ColorAndOpacity(bMaxed ? HUDGoldLight : (CurRank > 0 ? TextPrimary : TextTertiary))
                            ]
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                            [
                                SNew(STextBlock)
                                .Text(OText(TEXT("  →  ")))
                                .Font(OFont(12.5f))
                                .ColorAndOpacity(TextTertiary)
                                .Visibility(bMaxed ? EVisibility::Collapsed : EVisibility::HitTestInvisible)
                            ]
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                            [
                                SNew(STextBlock)
                                .Text(OText(NextVal))
                                .Font(OFont(14.5f, ETextWeight::SemiBold))
                                .ColorAndOpacity(HUDGoldLight)
                                .Visibility(bMaxed ? EVisibility::Collapsed : EVisibility::HitTestInvisible)
                            ]
                            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center).Padding(8, 1, 0, 0)
                            [
                                SNew(STextBlock)
                                .Text(OText(DeltaStr))
                                .Font(OFont(11.5f, ETextWeight::SemiBold))
                                .ColorAndOpacity(bMaxed ? HUDGoldLight : Success)
                                .OverflowPolicy(ETextOverflowPolicy::Ellipsis)
                            ]
                        ]
                        // Line 3: Segmented Level Bar
                        + SVerticalBox::Slot().AutoHeight().Padding(0, 7, 0, 0)
                        [LevelTrack]
                    ]
                ]
            ]
            // Right Action Column (Inline Upgrade Button + Soul Cost)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
            [RightCol]
        ];
}
