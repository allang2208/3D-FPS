#include "ColdSteelDetailRules.h"
#include "ColdSteelItemTooltip.h"
#include "Components/TextBlock.h"

// Widget bindings refer to model indices, so replacing the item snapshot cannot leave dangling row pointers.
void UColdSteelItemTooltip::BindDetailValue(const FColdSteelTooltipRow& Row,UTextBlock* Text,EValueFormat Format)
{
    if(const FIntPoint* Index=BuildingRows.Find(&Row))
    {
        FRowView View;
        View.Card=Index->X;View.Row=Index->Y;View.Value=Text;View.Tone=Row.Tone;View.Format=Format;
        RowViews.Add(View);
    }
}

namespace
{
using FRow=FColdSteelTooltipRow;
bool SameRowLayout(const FRow& A,const FRow& B)
{
    if(A==B)return true;
    if(A.FieldId!=B.FieldId || A.Label!=B.Label || A.Tone!=B.Tone || A.bSection!=B.bSection ||
       A.bStacked!=B.bStacked || A.bContinuation!=B.bContinuation || A.bDashedAfter!=B.bDashedAfter ||
       A.bPreview!=B.bPreview || A.bInlineStatModifier!=B.bInlineStatModifier ||
       A.bHasBar!=B.bHasBar || A.BarStyle!=B.BarStyle || A.bBarLowerBetter!=B.bBarLowerBetter ||
       A.Value.IsEmpty()!=B.Value.IsEmpty() || A.CompactValue.IsEmpty()!=B.CompactValue.IsEmpty())
        return false;
    if(A.bSection || A.FieldId==ColdSteelDetail::Fields::Affix.Id)return A.Value==B.Value;
    if(A.bStacked && A.Value.Contains(TEXT("L"),ESearchCase::CaseSensitive)!=B.Value.Contains(TEXT("L"),ESearchCase::CaseSensitive))return false;
    return true;
}
bool SameRows(const TArray<FRow>& A,const TArray<FRow>& B)
{
    if(A.Num()!=B.Num())return false;
    for(int32 I=0;I<A.Num();++I)if(!SameRowLayout(A[I],B[I]))return false;
    return true;
}
}

bool UColdSteelItemTooltip::CanPatchDetailValues(const FColdSteelTooltipContent& Next) const
{
    const auto& Old=Presentation;
    if(Old.DetailKind==ColdSteelDetail::EKind::Throwable && Old.Summary!=Next.Summary)
        return false;
    if(Old.DetailKind!=Next.DetailKind || Old.bDualWingEquipment!=Next.bDualWingEquipment ||
       Old.Cards.Num()!=Next.Cards.Num() || Old.HasLifetimeBar()!=Next.HasLifetimeBar() ||
       Old.bTorchFuel!=Next.bTorchFuel || Old.bHasSet!=Next.bHasSet ||
       Old.Set.Name!=Next.Set.Name || Old.Set.bComplete!=Next.Set.bComplete ||
       Old.Set.Pieces!=Next.Set.Pieces ||
       Old.ComparisonTitle!=Next.ComparisonTitle || Old.Description!=Next.Description ||
       Old.Traits!=Next.Traits || Old.HoverHighlights!=Next.HoverHighlights ||
       Old.BenchmarkLabel!=Next.BenchmarkLabel || Old.BenchmarkRefLabel!=Next.BenchmarkRefLabel ||
       Old.ModInstalledCount!=Next.ModInstalledCount || Old.ModTotalSlots!=Next.ModTotalSlots ||
       Old.InstalledMods!=Next.InstalledMods || Old.bHasEnchantment!=Next.bHasEnchantment ||
       Old.EnchantDetails!=Next.EnchantDetails ||
       !SameRows(Old.Set.Bonuses,Next.Set.Bonuses) ||
       !SameRows(Old.Summary,Next.Summary) ||
       !SameRows(Old.SummaryPreview,Next.SummaryPreview) ||
       !SameRows(Old.Comparison,Next.Comparison))
        return false;

    for(int32 I=0;I<Old.Cards.Num();++I)
        if(Old.Cards[I].Title!=Next.Cards[I].Title || Old.Cards[I].Role!=Next.Cards[I].Role || !SameRows(Old.Cards[I].Rows,Next.Cards[I].Rows))
            return false;

    return true;
}
