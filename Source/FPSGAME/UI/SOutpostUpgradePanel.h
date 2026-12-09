#pragma once

#include "CoreMinimal.h"
#include "Widgets/SCompoundWidget.h"
#include "../WorldGeneration/VillageOutpostUpgrades.h"

class SButton;
class SHorseMarketPlate;
class UChapelDialogueComponent;

/**
 * Cold Steel Outpost Upgrade workspace embedded inside the Nun's Village Construction screen
 * when the "外围据点" tab is selected (Scheme A).
 * Follows the Siege Workshop Market (城防升级栏) visual design language:
 *   - Top 2 portrait diorama camp cards (SHorseMarketPlate + gold frame + micro-pips + smooth hover zoom)
 *   - 4-column compact telemetry summary strip + Gold Soul Balance pill
 *   - 4 horizontal Siege-style upgrade offer rows with bespoke 256x256 RGBA icons,
 *     "Current -> Next" progression, segmented level tracks, and direct inline upgrade buttons
 */
class SOutpostUpgradePanel : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SOutpostUpgradePanel)
        : _SelectedOutpost(VillageOutpostUpgrades::EOutpost::LumberMill)
        , _SelectedTrack(0)
    {}
        SLATE_ARGUMENT(TWeakObjectPtr<UChapelDialogueComponent>, Conversation)
        SLATE_ARGUMENT(VillageOutpostUpgrades::EOutpost, SelectedOutpost)
        SLATE_ARGUMENT(int32, SelectedTrack)
        SLATE_ARGUMENT(FString, SearchQuery)
        SLATE_ARGUMENT(TFunction<const FSlateBrush*(FName)>, GetBrush)
        SLATE_ARGUMENT(TFunction<void(VillageOutpostUpgrades::EOutpost)>, OnSelectOutpost)
        SLATE_ARGUMENT(TFunction<void(int32)>, OnSelectTrack)
        SLATE_ARGUMENT(TFunction<void(int32, int32)>, OnUpgradeTrack)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs);
    virtual void Tick(const FGeometry& AllottedGeometry, double InCurrentTime, float InDeltaTime) override;

private:
    TWeakObjectPtr<UChapelDialogueComponent> Conversation;
    VillageOutpostUpgrades::EOutpost ActiveOutpost = VillageOutpostUpgrades::EOutpost::LumberMill;
    int32 ActiveTrack = 0;
    FString Query;
    TFunction<const FSlateBrush*(FName)> GetBrush;
    TFunction<void(VillageOutpostUpgrades::EOutpost)> OnSelectOutpost;
    TFunction<void(int32)> OnSelectTrack;
    TFunction<void(int32, int32)> OnUpgradeTrack;

    TSharedPtr<SButton> CampButtons[VillageOutpostUpgrades::OutpostCount];
    TSharedPtr<SHorseMarketPlate> CampPlates[VillageOutpostUpgrades::OutpostCount];
    float CampReveals[VillageOutpostUpgrades::OutpostCount] = { 0.f, 0.f, 0.f, 0.f, 0.f, 0.f };

    TSharedRef<SWidget> BuildCampCard(VillageOutpostUpgrades::EOutpost Outpost, uint64 Ranks, uint64 RanksExt, bool bRepaired, float CardHeight);
    TSharedRef<SWidget> BuildSummaryStrip(uint64 Ranks, uint64 RanksExt, int64 Souls, bool bRepaired);
    TSharedRef<SWidget> BuildTrackOfferRow(int32 TrackIdx, uint64 Ranks, uint64 RanksExt, int64 Souls, bool bRepaired, bool bPending);
};
