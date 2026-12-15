#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../FPSGAMECharacter.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "ColdSteelSpellCrafting.h"
#include "../Weapons/Staff/StaffPendantEffects.h"
#include "../Weapons/HK416SilentHunterPulseComponent.h"
#include "Engine/GameInstance.h"

void UColdSteelStatusModel::NotifyMagicReleased(FName SkillId)
{
    auto* Pawn=RuntimePawn();
    if(Pawn&&Pawn->HasAuthority())
        UHK416SilentHunterPulseComponent::NotifyOffensiveActionForActor(Pawn);
    const auto* Item=Equipped();
    if(!Pawn||!Pawn->HasAuthority()||ActiveProductionTool()||!Item)return;
    const auto* Health=Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
    if(Health&&Health->IsDead())return;
    UGameInstance* GI=Pawn->GetGameInstance();
    if(!GI)return;
    if(Item->Definition==TEXT("ue_rune_sword"))
    {
        const auto* Gunsmith=GI->GetSubsystem<UGunsmithSystem>();
        if(!Gunsmith||Gunsmith->Installed(*Item).FindRef(TEXT("blade_2"))!=TEXT("silver_glow_rune"))return;
        UCombatStatusFormula::GetOrAdd(Pawn)->GrantMagicInspiration();
        OnChanged.Broadcast();
        return;
    }
    if(ColdSteelInventory::Text(*Item,TEXT("weaponType"))!=TEXT("staff"))return;
    auto* E=GI->GetSubsystem<UColdSteelEnhancementSystem>();
    if(!E)return;
    auto* Status=UCombatStatusFormula::GetOrAdd(Pawn);
    if(!Status||!Status->TryConsumeCrownReleaseDebounce(.04))return;
    bool bChanged=false;
    if(const double ArcPerStack=E->CraftEffect(*Item,TEXT("crownArcStridePerStack"));ArcPerStack>0.)
    {
        const int32 MaxStacks=FMath::Max(1,FMath::RoundToInt(E->CraftEffect(*Item,TEXT("crownArcStrideMaxStacks"),5.)));
        const float Seconds=FMath::Max(.5f,float(E->CraftEffect(*Item,TEXT("crownArcStrideSeconds"),5.)));
        Status->AddCrownArcStride(float(ArcPerStack),Seconds,MaxStacks);
        bChanged=true;
    }
    if(const double LeafWardRed=E->CraftEffect(*Item,TEXT("crownLeafWardReduction"));LeafWardRed>0.)
    {
        const float Seconds=FMath::Max(.5f,float(E->CraftEffect(*Item,TEXT("crownLeafWardSeconds"),4.)));
        Status->AddCrownLeafWard(float(LeafWardRed),Seconds);
        bChanged=true;
    }
    if(E->CraftEffect(*Item,TEXT("chainSpellDamagePercent"))>0.)
    {
        const int32 MaxStacks=FMath::Max(1,FMath::RoundToInt(E->CraftEffect(*Item,TEXT("crownChainMaxStacks"),5.)));
        const float Seconds=FMath::Max(.5f,float(E->CraftEffect(*Item,TEXT("crownChainSeconds"),6.)));
        Status->AddChainSpell(MaxStacks,Seconds);
        bChanged=true;
    }
    ColdSteelStaffPendant::OnSpellReleased(this,Pawn,*Item,SkillId);
    if(bChanged)OnChanged.Broadcast();
}
void UColdSteelStatusModel::ArmStaffCrownManaRefund(float PaidMana)
{
    auto* Pawn=RuntimePawn();
    if(!Pawn||!Pawn->HasAuthority())return;
    auto* Status=UCombatStatusFormula::GetOrAdd(Pawn);
    if(!Status)return;
    Status->ClearCrownManaRefund();
    if(PaidMana<=0.f||HasInfiniteMana()||ActiveProductionTool())return;
    const auto* Item=Equipped();
    if(!Item||ColdSteelInventory::Text(*Item,TEXT("weaponType"))!=TEXT("staff"))return;
    if(auto* GI=Pawn->GetGameInstance())
        if(auto* E=GI->GetSubsystem<UColdSteelEnhancementSystem>())
            if(const double Ratio=E->CraftEffect(*Item,TEXT("crownManaRefundRatio"));Ratio>0.)
                Status->ArmCrownManaRefund(float(double(PaidMana)*Ratio));
}
void UColdSteelStatusModel::ClearStaffCrownManaRefund()
{
    if(auto* Pawn=RuntimePawn();Pawn&&Pawn->HasAuthority())
        if(auto* Status=Pawn->FindComponentByClass<UCombatStatusFormula>())
            Status->ClearCrownManaRefund();
}
float UColdSteelStatusModel::MagicInspirationAttackSpeedMultiplier() const
{
    const auto* Pawn=RuntimePawn();
    const auto* Status=Pawn?Pawn->FindComponentByClass<UCombatStatusFormula>():nullptr;
    return Status?Status->MagicInspirationAttackSpeed():1.f;
}
void ColdSteelSpellCrafting::TryTriggerCrownManaRefund(AActor* Caster)
{
    auto* Pawn=Cast<APawn>(Caster);
    if(!Pawn&&Caster)Pawn=Caster->GetInstigator();
    if(!Pawn||!Pawn->HasAuthority()||!Pawn->IsPlayerControlled())return;
    auto* Status=Pawn->FindComponentByClass<UCombatStatusFormula>();
    if(!Status)return;
    const float Refund=Status->ConsumeCrownManaRefund();
    if(Refund<=0.f)return;
    UColdSteelStatusModel* Model=ColdSteelAuthority::ForPawn(Pawn);
    if(!Model&&Pawn->IsLocallyControlled())
        if(auto* GI=Pawn->GetGameInstance())
            Model=GI->GetSubsystem<UColdSteelStatusModel>();
    if(Model&&!Model->HasInfiniteMana())
        Model->RestoreMagicCrystalResources(Pawn,0.f,Refund);
}
