#include "WeaponStatEvaluation.h"
#include "FirearmReloadFactors.h"
#include "WeaponSpeedEnchantments.h"
#include "Bow/BowStats.h"
#include "ShieldStats.h"
#include "../Skills/LightningHasteSpeed.h"
#include "Super90WeaponAssets.h"
#include "TubeShotgunAssets.h"
#include "WeaponDamagePanel.h"
#include "HK416SilentHunter.h"
#include "HK416SilentHunterPulseComponent.h"
#include "Bow/BowDamageTuning.h"
#include "Bow/BowCadenceComponent.h"
#include "A762AmethystComponent.h"
#include "GunsmithSystem.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../FPSGAMECharacter.h"
#include "Engine/GameInstance.h"
#include "Kismet/GameplayStatics.h"
#include "UObject/UnrealType.h"

namespace
{
    bool CanPairFirearmWithActiveShield(const FColdSteelItem* Item,const UColdSteelStatusModel* Model)
    {
        if(!Model||!Model->ActiveShield())return false;
        if(!Item)return true;
        return ColdSteelInventory::IsDualPistol(*Item)
            || (!ColdSteelInventory::Flag(*Item,TEXT("isTwoHanded"))&&!ColdSteelInventory::IsBow(*Item));
    }
}

void ColdSteelWeaponStats::ApplyFirearmEquipmentHandling(FGunsmithStats& Stats,const UColdSteelStatusModel* Model,const FColdSteelItem* Item)
{
    if(!Model)return;
    // Equipment and full-set bonuses add within one layer, after weapon attachments.
    double Stability=1.+Model->EquipmentBonus(TEXT("firearmStabilityPercent"))+Model->SetEffect(TEXT("firearmStabilityPercent"));
    double Recoil=FMath::Max(0.,1.+Model->EquipmentBonus(TEXT("firearmRecoilPercent"))+Model->SetEffect(TEXT("firearmRecoilPercent")));
    if(CanPairFirearmWithActiveShield(Item,Model))
    {
        Stability+=ColdSteelShield::ActiveFirearmStabilityBonus(Model);
        Recoil*=ColdSteelShield::ActiveFirearmRecoilMultiplier(Model);
    }
    if(const auto* Am=Item?UA762AmethystComponent::ForItem(Model,*Item):UA762AmethystComponent::From(Model))
    {
        Stability+=Am->StabilityBonus();
        Recoil*=Am->RecoilMultiplier();
    }
    Stats.Handling=Stats.Handling.WithStabilityMultiplier(FMath::Max(0.1,Stability));
    Stats.Handling.MultiplyRecoil(Recoil);
    Stats.Recoil=Stats.Handling.RecoilIndex;
    Stats.Shake=Stats.Handling.ShakeIndex;
}

double ColdSteelWeaponStats::Damage(const FColdSteelItem& Item,const UColdSteelStatusModel* Model,double Base)
{return DamageParts(Item,Model,Base).Total();}

FWeaponDamageParts ColdSteelWeaponStats::DamageParts(const FColdSteelItem& Item,const UColdSteelStatusModel* Model,const FGunsmithStats& Firearm)
{
    auto Parts=DamageParts(Item,Model,Firearm.Damage);
    double PhysicalScale=Firearm.FirearmPhysicalDamageMultiplier;
    // The HK416 formula uses INT/WIS, never Derived(atk). Apply the emergence
    // bonus once, after rounding and only to this equipped body's physical channels.
    if (Model && Item.Definition==HK416SilentHunter::Weapon)
    {
        const auto* Active=Model->ActiveFirearm();
        const auto* Hunter=UHK416SilentHunterPulseComponent::From(Model);
        if (Active && Active->InstanceId==Item.InstanceId && Hunter && Hunter->IsEmergenceActive()
            && HK416SilentHunter::InstalledOnItem(Item,Model->GetGameInstance()->GetSubsystem<UGunsmithSystem>()))
            PhysicalScale*=HK416SilentHunter::EmergenceAttackMultiplier;
    }
    Parts.BasePhysical*=PhysicalScale;
    Parts.AddedPhysical*=PhysicalScale;
    // Bonus damage copies only the final physical channels. The hit resolver
    // mitigates AddedMagic separately and applies the common shot scale once.
    Parts.AddedMagic+=(Parts.BasePhysical+Parts.AddedPhysical)*Firearm.FirearmMagicFromPhysical;
    return Parts.Scaled(Firearm.FirearmShotDamageMultiplier);
}

FWeaponDamageParts ColdSteelWeaponStats::DamageParts(const FColdSteelItem& Item,const UColdSteelStatusModel* Model,double Base)
{
    double ShotDamage=1.,PhysicalDamage=1.;
    if(Model&&ColdSteelInventory::IsBow(Item))
        if(const auto* G=Model->GetGameInstance()->GetSubsystem<UGunsmithSystem>())
        {
            const auto Mods=G->Calculate(Item.Definition,G->Installed(Item)).Bow;
            Base*=Mods.Damage;ShotDamage=Mods.ShotDamage;PhysicalDamage=Mods.PhysicalDamage;
        }
    const float Attack=Model?Model->Derived(TEXT("atk")):0;
    const auto* Enhancement=Model?Model->GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>():nullptr;
    auto Parts=ColdSteelWeaponDamage::Evaluate(Item,Model,Enhancement?Enhancement->ProcessedDamage(Item,Base,Attack,-1,Model):Base+Attack*ColdSteelBow::DamageCoefficientScale(Item)).Scaled(ShotDamage);
    if(const auto* Cadence=UBowCadenceComponent::ForItem(Model,Item))PhysicalDamage*=Cadence->PhysicalMultiplier();
    if(const auto* Am=UA762AmethystComponent::ForItem(Model,Item))PhysicalDamage*=Am->PhysicalDamageMultiplier();
    Parts.BasePhysical*=PhysicalDamage;Parts.AddedPhysical*=PhysicalDamage;
    if(Model && Item.Definition==TEXT("bow_frontier_compound"))
    {
        const auto* Selected=ColdSteelBow::AuroraRiser(Model,&Item);
        const auto* Equipped=ColdSteelBow::AuroraRiser(Model,Model->ActiveBow());
        // Compare the selected riser with the active one even in an uncommitted preview.
        const double PreviewRatio=(Selected?Selected->Bow.MagicDamage:1.)/(Equipped?Equipped->Bow.MagicDamage:1.);
        Parts.AddedMagic*=PreviewRatio;
        if(Selected)
        {
            const double Magic=(1.+Model->SetEffect(TEXT("magicDamage")))*PreviewRatio;
            Parts.BaseMagic+=Parts.BasePhysical*Magic;
            Parts.AddedMagic+=Parts.AddedPhysical*Magic;
            Parts.BasePhysical=Parts.AddedPhysical=0.;
        }
    }
    return Parts;
}
double ColdSteelWeaponStats::BowDrawSpeedBonus(const FColdSteelItem* Item,const UColdSteelStatusModel* Model)
{
    if(!Item||!Model||!ColdSteelInventory::IsBow(*Item))return 0.;
    double Bonus=Model->EquipmentBonus(TEXT("bowDrawSpeed"))+Model->DexterousHandsEffect().BowDrawSpeed;
    if(const auto* Cadence=UBowCadenceComponent::ForItem(Model,*Item))Bonus+=Cadence->SpeedBonus();
    if(const auto* G=Model->GetGameInstance()->GetSubsystem<UGunsmithSystem>())
        Bonus+=G->Calculate(Item->Definition,G->Installed(*Item)).Bow.DrawSpeedBonus;
    if(const auto* Enhancement=Model->GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>())
        Bonus+=Enhancement->Effect(*Item,TEXT("bowDrawSpeedBonus"));
    return Bonus;
}
bool ColdSteelWeaponStats::IsLongGun(const FString& Definition)
{
    return Definition == TEXT("ue_m4a1") || Definition == TEXT("ue_akm") || Definition == TEXT("ue_qbz191")
        || Definition == TEXT("ue_ash12") || Definition == TEXT("ue_m16a2") || Definition == TEXT("ue_a762")
        || Definition == TEXT("ue_hk416")
        || Definition == TEXT("ue_m249") || Definition == TEXT("ue_pkm_lowpoly") || Definition == TEXT("ue_lmg201")
        || Definition == TEXT("ue_super90") || Definition == OverUnder725::Id || Definition == TEXT("ue_m870") || Definition == TEXT("ue_saiga12k")
        || Definition == TEXT("ue_svd") || Definition == TEXT("ue_svch") || Definition == TEXT("ue_m24");
}

ColdSteelWeaponStats::FFlight ColdSteelWeaponStats::Flight(const FGunsmithStats& Stats,float AmmoRange,float TraceDistance)
{
    const float Effective=FMath::Max(1.f,float(Stats.Range*100.));
    return {float(Stats.Speed*100.),Effective*AmmoRange,FMath::Max(TraceDistance,Effective*3.f)*AmmoRange};
}

double ColdSteelWeaponStats::ItemIntervalMultiplier(const FColdSteelItem& Item,const UColdSteelEnhancementSystem* Enhancement)
{
    return Enhancement?Enhancement->Effect(Item,TEXT("attackIntervalMul"),1):1.;
}

namespace
{
    ColdSteelWeaponStats::FItemReloadBonuses ResolveItemReloadBonuses(
        const FColdSteelItem& Item, const UColdSteelEnhancementSystem* Enhancement)
    {
        ColdSteelWeaponStats::FItemReloadBonuses Out;
        if(!Enhancement)return Out;
        // Legacy affix and craft fields are multipliers. Convert each back to
        // a signed bonus before adding this weapon's Nimble increment.
        const double Legacy=FMath::Max(.05,Enhancement->Effect(Item,TEXT("reloadSpeedPercent"),1))-1.;
        const double Nimble=ColdSteelSpeedEnchants::Factor(Item,Enhancement,ColdSteelSpeedEnchants::ReloadKey)-1.;
        Out.Enchantment=Legacy+Nimble;
        Out.Craft=FMath::Max(.05,Enhancement->CraftEffect(Item,TEXT("reloadSpeedPercent"),1))-1.;
        return Out;
    }
}

double ColdSteelWeaponStats::ItemReloadSpeed(const FColdSteelItem& Item,const UColdSteelEnhancementSystem* Enhancement)
{
    return FMath::Max(.05,1.+ResolveItemReloadBonuses(Item,Enhancement).Sum());
}

double ColdSteelWeaponStats::Interval(const FColdSteelItem* Item,const UColdSteelStatusModel* Model,double Base)
{
    const bool bSuper90=Item&&TubeShotgunAssets::Supports(Item->Definition);
    if(!Model)return bSuper90?FMath::Max(TubeShotgunAssets::MinimumInterval(Item->Definition),Base):Base;
    // Firearms are catalog-tuned: the character's attack rate no longer shortens
    // the fire interval (2026-09-17). Melee keeps its own dex-based attack rate.
    // Only item and skill sources still modify the interval here.
    float Result=Base;
    if(Item&&ColdSteelInventory::IsBow(*Item))
    {
        // Dexterous Hands, modification, equipment and this bow's enchantment share one speed sum.
        // Nocking and arrow velocity keep their independent clocks.
        Result/=FMath::Max(0.05,1.+BowDrawSpeedBonus(Item,Model));
        Result/=LightningHaste::ActionSpeed(Model->RuntimePawn());
    }
    if(Item)if(const auto* Enhancement=Model->GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>())
        Result*=ItemIntervalMultiplier(*Item,Enhancement);
    if(Item&&Model->WeaponMastery(Item)==TEXT("bowMastery"))Result*=1-Model->MasteryEffect(TEXT("bowMastery")).CooldownReduction;
    if(Item)if(const auto* Am=UA762AmethystComponent::ForItem(Model,*Item))Result/=FMath::Max(0.1f,Am->FireRateMultiplier());
    return bSuper90?FMath::Max(TubeShotgunAssets::MinimumInterval(Item->Definition),double(Result)):Result;
}
double ColdSteelWeaponStats::FirearmADS(const UColdSteelStatusModel* Model,double Base)
{
    const double Seconds=Base*(Model?Model->ADSTimeMultiplier():1.);
    return FMath::Max(.05,double(FWeaponHandling::NonNegative(Seconds,.24f)));
}

double ColdSteelWeaponStats::DexterityReloadBonus(double EffectiveDexterity)
{
    return FMath::Max(0.,EffectiveDexterity)*DexReloadSpeedPerPoint;
}

namespace
{
    ColdSteelWeaponStats::FFirearmReloadFactors ResolveFirearmReloadFactors(
        const FColdSteelItem* Item,const UColdSteelStatusModel* Model)
    {
        ColdSteelWeaponStats::FFirearmReloadFactors Out;
        if(!Model)return Out;
        Out.Dexterity=ColdSteelWeaponStats::DexterityReloadBonus(Model->Attribute(TEXT("dex")));
        Out.Skills=ColdSteelWeaponStats::ReloadSkillBonuses(*Model);
        Out.EquipmentBonus=Model->EquipmentBonus(TEXT("reloadSpeed"));
        Out.SetBonus=Model->SetEffect(TEXT("reloadSpeed"));
        if(CanPairFirearmWithActiveShield(Item,Model))
            Out.Shield=ColdSteelShield::ActiveFirearmReloadSpeedMultiplier(Model)-1.;
        if(Item)
        {
            if(const auto* Am=UA762AmethystComponent::ForItem(Model,*Item))
                Out.Amethyst=double(Am->ReloadSpeedMultiplier())-1.;
            if(const auto* GI=Model->GetGameInstance())
                Out.Weapon=ResolveItemReloadBonuses(*Item,GI->GetSubsystem<UColdSteelEnhancementSystem>());
        }
        return Out;
    }
}

ColdSteelWeaponStats::FFirearmReloadFactors ColdSteelWeaponStats::ActiveReloadFactors(const UColdSteelStatusModel* Model)
{
    const auto* Gun=Model&&!Model->ActiveProductionTool()?Model->ActiveFirearm():nullptr;
    if(Gun)
    {
        const auto* GI=Model->GetGameInstance();
        const auto* G=GI?GI->GetSubsystem<UGunsmithSystem>():nullptr;
        if(!G||!G->Weapon(Gun->Definition)||G->IsMelee(Gun->Definition)||G->IsTool(Gun->Definition)
            ||G->IsShield(Gun->Definition)||G->IsStaff(Gun->Definition)||G->IsBow(Gun->Definition))Gun=nullptr;
    }
    return ResolveFirearmReloadFactors(Gun,Model);
}

double ColdSteelWeaponStats::Reload(const FColdSteelItem* Item,const UColdSteelStatusModel* Model,double Base)
{
    if(!Model)return Base;
    const double Seconds=Base/ResolveFirearmReloadFactors(Item,Model).Total();
    return FMath::Max(.01,double(FWeaponHandling::NonNegative(Seconds,1.f)));
}
FString ColdSteelWeaponStats::AmmoName(const FString& Definition)
{
    static const TMap<FString,FString> Names={{TEXT("ammo_556"),TEXT("5.56 mm")},{TEXT("ammo_762"),TEXT("7.62x39mm")},{TEXT("ammo_pkm_762x54r"),TEXT("7.62x54R mm")},
        {TEXT("ammo_58"),TEXT("5.8 mm")},{TEXT("ammo_9mm"),TEXT("9 mm")},{TEXT("ammo_45acp"),TEXT(".45 ACP")},
        {TEXT("ammo_12g"),TEXT("12 gauge")},{TEXT("ammo_357"),TEXT(".357 MAG")},{TEXT("ammo_127"),TEXT("12.7 mm")}};
    const auto* Name=Names.Find(Definition);
    return Name?*Name:Definition.IsEmpty()?FString():TEXT("未知口径");
}
