#include "ColdSteelDetailRules.h"
#include "ColdSteelItemTooltip.h"
#include "Components/TextBlock.h"

// Widget bindings refer to model indices, so replacing the item snapshot cannot leave dangling row pointers.
void UColdSteelItemTooltip::BindDetailValue(const FColdSteelTooltipRow& Row,UTextBlock* Text,EValueFormat Format)
{
    const auto& Index=BuildingRows.FindChecked(&Row);
    FRowView View;
    View.Card=Index.X;View.Row=Index.Y;View.Value=Text;View.Tone=Row.Tone;View.Format=Format;
    RowViews.Add(View);
}

namespace
{
using FRow=FColdSteelTooltipRow;
bool SameRowLayout(const FRow& A,const FRow& B,bool Summary)
{
    if(A==B)return true;
    if(A.FieldId!=B.FieldId || A.Label!=B.Label || A.Tone!=B.Tone || A.bSection!=B.bSection ||
       A.bStacked!=B.bStacked || A.bContinuation!=B.bContinuation || A.bDashedAfter!=B.bDashedAfter ||
       A.bPreview!=B.bPreview || A.bInlineStatModifier!=B.bInlineStatModifier ||
       A.Value.IsEmpty()!=B.Value.IsEmpty() || A.CompactValue.IsEmpty()!=B.CompactValue.IsEmpty() ||
       A.ShowsEffectArrow()!=B.ShowsEffectArrow())return false;
    // Section labels and the enchantment prefix are also used as page headings.
    if(A.bSection || A.FieldId==ColdSteelDetail::Fields::Affix.Id)return A.Value==B.Value;
    if(A.FieldId==ColdSteelDetail::Fields::EquipSlot.Id && (A.Value==TEXT("武器槽"))!=(B.Value==TEXT("武器槽")))return false;
    if(A.bStacked && A.Value.Contains(TEXT("L"),ESearchCase::CaseSensitive)!=B.Value.Contains(TEXT("L"),ESearchCase::CaseSensitive))return false;
    if(Summary)
    {
        auto Large=[](const FString& S){return S.Len()<=12 && S.GetCharArray().ContainsByPredicate([](TCHAR C){return FChar::IsDigit(C);});};
        if(Large(A.Value)!=Large(B.Value))return false;
    }
    return true;
}
bool SameRows(const TArray<FRow>& A,const TArray<FRow>& B,bool Summary=false)
{
    if(A.Num()!=B.Num())return false;
    for(int32 I=0;I<A.Num();++I)if(!SameRowLayout(A[I],B[I],Summary))return false;
    return true;
}
}
bool UColdSteelItemTooltip::CanPatchDetailValues(const FColdSteelTooltipContent& Next) const
{
    const auto& Old=Presentation;
    if(DetailPage==EDetailPage::Lore)return Old.Description==Next.Description;
    if(Old.DetailKind!=Next.DetailKind || Old.Cards.Num()!=Next.Cards.Num() ||
       Old.HasLifetimeBar()!=Next.HasLifetimeBar() || Old.bTorchFuel!=Next.bTorchFuel ||
       Old.bHasSet!=Next.bHasSet || Old.Set.Name!=Next.Set.Name || Old.Set.bComplete!=Next.Set.bComplete ||
       Old.ComparisonTitle!=Next.ComparisonTitle || !SameRows(Old.Set.Bonuses,Next.Set.Bonuses) ||
       !SameRows(Old.Summary,Next.Summary,true) || !SameRows(Old.Comparison,Next.Comparison))return false;
    if(DetailPage==EDetailPage::Parameters && Old.Traits!=Next.Traits)return false;
    for(int32 I=0;I<Old.Cards.Num();++I)
        if(Old.Cards[I].Title!=Next.Cards[I].Title || Old.Cards[I].Role!=Next.Cards[I].Role || !SameRows(Old.Cards[I].Rows,Next.Cards[I].Rows))return false;

    // Parameters omit rows already shown in the summary. Rebuild if an equality boundary is crossed.
    if(DetailPage==EDetailPage::Parameters && !Old.Cards.IsEmpty())
    {
        const auto& Before=Old.Cards.Last().Rows;
        const auto& After=Next.Cards.Last().Rows;
        for(int32 I=0;I<Old.Summary.Num();++I)
        {
            const auto& S=Old.Summary[I];
            for(int32 J=0;J<I;++J)
                if(ColdSteelDetail::SameField(S,Old.Summary[J]) &&
                   (S.Value==Old.Summary[J].Value)!=(Next.Summary[I].Value==Next.Summary[J].Value))return false;
            for(int32 J=0;J<Before.Num();++J)
                if(ColdSteelDetail::SameField(S,Before[J]) &&
                   (S.Value==Before[J].Value)!=(Next.Summary[I].Value==After[J].Value))return false;
        }
    }
    return true;
}
