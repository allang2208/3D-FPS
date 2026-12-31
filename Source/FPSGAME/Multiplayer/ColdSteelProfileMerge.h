#pragma once
#include "../UI/ColdSteelInventoryTypes.h"
#include "../Skills/ColdSteelSkillTree.h"

namespace ColdSteelProfileMerge
{
    inline bool IsCampPayment(const FString& Key)
    {
        return Key.StartsWith(TEXT("CampRepair_")) || Key.StartsWith(TEXT("OutpostUpg_"));
    }

    // Two independent inventory changes can have the same numeric revision.
    // At a tie, only a receipt for this exact revision may force a village
    // payment through the merge. Old receipts must not undo later inventory work.
    inline bool MissingDefenseReceipt(const FColdSteelProfile& Paid,const FColdSteelProfile& Other)
    {
        const int64 Revision=Paid.CampfireInventoryRevision;
        if(Revision<=0 || Revision!=Other.CampfireInventoryRevision || Paid.NetworkProfileId!=Other.NetworkProfileId)return false;
        for(const auto& Receipt:Paid.CampfireWorldReceipts)
            if(Receipt.Value==Revision && (Receipt.Key.StartsWith(TEXT("VillageDefenses_")) || IsCampPayment(Receipt.Key))
                && Other.CampfireWorldReceipts.FindRef(Receipt.Key)<Revision)return true;
        return false;
    }


    template<typename T> inline void Progress(int32& Level,T& XP,int32 OtherLevel,T OtherXP)
    {
        if(OtherLevel>Level){Level=OtherLevel;XP=OtherXP;}
        else if(OtherLevel==Level)XP=FMath::Max(XP,OtherXP);
    }

    inline int64 AttributeTotal(const FColdSteelProfile& P)
    {
        int64 Total=0;
        for(const auto& Pair:P.Attributes)Total+=Pair.Value;
        return Total;
    }

    inline void Progression(FColdSteelProfile& Into,const FColdSteelProfile& Other)
    {
        // Allocation moves one point from Points to Attributes. Their sum is
        // unchanged by spending, so an old mirror cannot refund that spend.
        // Both peers merge the same cumulative entitlement, not deltas per upload.
        const int64 Entitlement=FMath::Max(int64(Into.Points)+AttributeTotal(Into),int64(Other.Points)+AttributeTotal(Other));
        for(const auto& Pair:Other.Attributes)
            Into.Attributes.FindOrAdd(Pair.Key)=FMath::Max(Into.Attributes.FindRef(Pair.Key),Pair.Value);
        Into.Points=int32(FMath::Clamp<int64>(Entitlement-AttributeTotal(Into),0,1000000));
        Progress(Into.Level,Into.Experience,Other.Level,Other.Experience);
        Into.Kills=FMath::Max(Into.Kills,Other.Kills);
        for(const auto& Pair:Other.Skills)
        {
            auto& Skill=Into.Skills.FindOrAdd(Pair.Key);
            Progress(Skill.Level,Skill.Experience,Pair.Value.Level,Pair.Value.Experience);
        }
        for(FName RecipeId:Other.UnlockedCookingRecipes)Into.UnlockedCookingRecipes.AddUnique(RecipeId);
        // Learning is monotonic like levels: union the learned lists. A version-0 profile counts
        // every tree skill as learned. Specialization ranks are not merged (reset may lower them);
        // the owner's upload stays authoritative and the host sanitizes it.
        if(Into.SkillTreeVersion<1)return;
        if(Other.SkillTreeVersion<1){for(const auto& Node:ColdSteelSkillTree::Get().Nodes)Into.LearnedSkills.AddUnique(Node.Id);return;}
        for(FName Id:Other.LearnedSkills)Into.LearnedSkills.AddUnique(Id);
    }

    inline void OfferingUsage(FColdSteelProfile& Into,const FColdSteelProfile& Other)
    {
        for(auto& Buff:Into.FormulaBuffs)if(Buff.bTribute)
            if(const auto* Previous=Other.FormulaBuffs.FindByPredicate([&](const auto& B)
                {return B.bTribute&&B.Id==Buff.Id&&B.OfferingId==Buff.OfferingId;}))
            {
                Buff.bPeachUsed|=Previous->bPeachUsed;
                Buff.bMoonshadowUsed|=Previous->bMoonshadowUsed;
                Buff.RemainingSeconds=FMath::Min(Buff.RemainingSeconds,Previous->RemainingSeconds);
            }
    }
}
