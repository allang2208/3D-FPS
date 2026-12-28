#include "ColdSteelStatusModel.h"
#include "../Skills/FPSIceArmorComponent.h"
#include "../Skills/LightningHasteSpeed.h"
#include "../Weapons/JingangRuneComponent.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/QBZ191VentComponent.h"
#include "../Production/RuneboundHammerTuning.h"
#include "ColdSteelEnhancementSystem.h"
#include "Engine/GameInstance.h"
#include "../Combat/CoreCombatFormula.h"
#include "Dom/JsonObject.h"
#include "../Combat/CombatItemFormula.h"
#include "../Combat/ResourceCostFormula.h"
#include "Serialization/JsonSerializer.h"
#include "../FPSGAMECharacter.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Combat/CombatStatusFormula.h"
float UColdSteelStatusModel::BerserkAttackSpeedMultiplier() const
{
    const auto* Status=CurrentPawn.IsValid()?CurrentPawn->FindComponentByClass<UCombatStatusFormula>():nullptr;
    return Status?Status->BerserkAttackSpeed():1.f;
}
UColdSteelStatusModel::FStatCacheKey UColdSteelStatusModel::MakeStatCacheKey() const
{
    FStatCacheKey Key;
    Key.Version = StatCacheVersion;
    Key.Generation = Current.Generation;
    Key.Level = Current.Level;
    Key.ActiveWeaponSlot = Current.ActiveWeaponSlot;
    Key.ItemCount = Current.Items.Num();
    Key.InfectionStage = static_cast<int32>(Current.Infection.Stage());
    Key.bSanityDepleted = Current.Survival.IsSanityDepleted();
    return Key;
}
void UColdSteelStatusModel::EnsureStatCacheFresh() const
{
    const FStatCacheKey NowKey = MakeStatCacheKey();
    if (!(CachedStatKey == NowKey))
    {
        CachedStatKey = NowKey;
        CachedEquipmentBonusMap.Reset();
        CachedMaxHp = -1.0;
        CachedMaxMp = -1.0;
        CachedRawMpRegen = -1.0;
        CachedRawStaminaRegen = -1.0;
    }
}
double UColdSteelStatusModel::EquipmentBonus(FName Key) const
{
    EnsureStatCacheFresh();
    if (const double* Cached = CachedEquipmentBonusMap.Find(Key)) return *Cached;
    const double Val = EquipmentBonusFor(Current, Key);
    CachedEquipmentBonusMap.Add(Key, Val);
    return Val;
}
double UColdSteelStatusModel::EquipmentBonusFor(const FColdSteelProfile& State,FName Key)
{
    double Sum=0,CostProduct=1;const FString Name=Key==TEXT("intt")?TEXT("int"):Key.ToString();
    const bool MultiplicativeCost=Key==TEXT("meleeStaminaCost")||Key==TEXT("magicCostPercent");
    static const FString BonusFields[3]={TEXT("bonusStats"),TEXT("bonusPerEnhance"),TEXT("_enchantEffects")};
    for(const auto& Item:State.Items)if(Item.Place==1)
    {
        if(ColdSteelInventory::IsShield(Item)&&(!State.ActiveProductionTool.IsEmpty()||Item.Cell!=(State.ActiveWeaponSlot==6?8:11)||ColdSteelInventory::Locked(State.Items,Item.Cell)))continue;
        const auto O=CombatItemFormula::ReadOnly(Item);if(!O)continue;
        const double L=CombatItemFormula::EquipmentEnhancementLevel(O);
        const double Scales[3]={1.,L,1.};
        double ItemBonus=0;
        for(int32 Fi=0;Fi<3;++Fi)
        {const TSharedPtr<FJsonObject>* B=nullptr;double V=0;if(O->TryGetObjectField(BonusFields[Fi],B)&&(*B)->TryGetNumberField(Name,V))ItemBonus+=V*Scales[Fi];}
        Sum+=ItemBonus;
        // Base, enhancement and enchantment add within one item. Different
        // items multiply remaining cost; each item can reduce at most 50%.
        if(MultiplicativeCost)CostProduct*=ColdSteelResourceCost::EquipmentMultiplier(ItemBonus);
    }
    // Preserve the signed bonus contract used by cost readers: 1 + bonus.
    return MultiplicativeCost?CostProduct-1.:Sum;
}
double UColdSteelStatusModel::ADSTimeMultiplier() const
{
    // 开镜耗时是既有的武器属性（配件 ads_percent 同语义）：负值缩短时间。
    // 套装效果（ST6 战术套）走同一口径叠加，浮窗与实机读这里，不另算一份。
    const double Factor=1.+EquipmentBonus(TEXT("adsPercent"))+SetEffect(TEXT("adsPercent"));
    return FMath::IsFinite(Factor)?FMath::Max(0.,Factor):1.;
}
double UColdSteelStatusModel::ResourceMaximum(const FColdSteelProfile& State,bool Mana)
{
    auto Raw=[&](FName Key){return (State.Attributes.FindRef(Key)+EquipmentBonusFor(State,Key))*State.Infection.AttributeMultiplier()*State.Survival.AttributeMultiplier()*RuneboundHammer::AttributeMultiplier(State,Key);};
    const double Base=100+(State.Level-1)*10+(Mana?Raw(TEXT("wis"))*10+Raw(TEXT("intt"))*5:Raw(TEXT("con"))*10);
    const double Percent=EquipmentBonusFor(State,Mana?TEXT("maxMpPercent"):TEXT("maxHpPercent"));
    return Base*FMath::Max(0.,1.+Percent)+EquipmentBonusFor(State,Mana?TEXT("maxMp"):TEXT("maxHp"));
}
double UColdSteelStatusModel::Attribute(FName Key) const
{
    if(Key==TEXT("int"))Key=TEXT("intt");
    const double Base=Attributes.FindRef(Key)+EquipmentBonus(Key)
        +(Key==TEXT("str")?MasteryEffect(TEXT("machineGunMastery")).Strength+MasteryEffect(TEXT("heavyStrike")).Strength+MasteryEffect(TEXT("swordUppercut")).Strength+MasteryEffect(TEXT("whirlwind")).Strength:0)
        +(Key==TEXT("con")?MasteryEffect(TEXT("shotgunMastery")).Constitution:0)
        +(Key==TEXT("wis")?RifleEffect().Wisdom:0)
        +(Key==TEXT("dex")?DexterousHandsEffect().Dexterity+PistolEffect().Dexterity+MasteryEffect(TEXT("bowMastery")).Dexterity:0)
        +(Key==TEXT("luck")?CriticalStrikeEffect().Luck:0);
    return Base*EffectiveAttributeMultiplier()*RuneboundHammer::AttributeMultiplier(Current,Key);
}
double UColdSteelStatusModel::EffectiveAttributeMultiplier() const
{return InfectionAttributeMultiplier()*Current.Survival.AttributeMultiplier();}

void UColdSteelStatusModel::SetSurvivalState(const FFPSSurvivalState& State,AActor* Source)
{
    if(!Source||Source!=CurrentPawn.Get())return;
    const bool WasDepleted=Current.Survival.IsSanityDepleted();
    Current.Survival=State;bTrainingDirty=true;++StatCacheVersion;
    if(WasDepleted==Current.Survival.IsSanityDepleted())return;
    // Derived penalties never overwrite the allocated or equipped attributes.
    if(auto* Health=Source->FindComponentByClass<UFPSCombatHealthComponent>())
    {
        Health->MaxHealth=Derived(TEXT("maxHp"));
        Health->Health=FMath::Min(Health->Health,Health->MaxHealth);Current.Health=Health->Health;
    }
    Current.Mana=FMath::Min(Current.Mana,Derived(TEXT("maxMp")));
    const float Before=Current.Stamina;
    Current.Stamina=FMath::Min(Current.Stamina,MaxStamina());
    if(Before!=Current.Stamina)OnStaminaChanged.Broadcast();
    OnChanged.Broadcast();
}
void UColdSteelStatusModel::SetInfectionState(const FInfectionState& State,bool bStageChanged)
{
    Current.Infection=State;++StatCacheVersion;
    bTrainingDirty=true; // Use the existing coalesced autosave; no per-tick disk writes.
    if(!bStageChanged)return;
    if(CurrentPawn.IsValid())if(auto* Health=CurrentPawn->FindComponentByClass<UFPSCombatHealthComponent>())
    {
        Health->MaxHealth=Derived(TEXT("maxHp"));
        Health->Health=FMath::Min(Health->Health,Health->MaxHealth);
        Current.Health=Health->Health;
    }
    Current.Mana=FMath::Min(Current.Mana,Derived(TEXT("maxMp")));
    OnChanged.Broadcast();
}
bool UColdSteelStatusModel::AllocateAttribute(FName Key)
{
    SyncRuntime(); auto Next=Snapshot(); int32* Value=Next.Attributes.Find(Key);
    if (!Value || Next.Points <= 0 || *Value >= 1000000) return false;
    ++*Value; --Next.Points; return CommitState(Next);
}
void UColdSteelStatusModel::GrantAttributePoints(int32 Amount)
{
    if (Amount <= 0) return;
    SyncRuntime(); auto Next=Snapshot(); Next.Points=static_cast<int32>(FMath::Min<int64>(int64(Next.Points)+Amount,1000000)); CommitState(Next);
}
float UColdSteelStatusModel::Derived(FName Key) const
{
    // These branches depend only on raw resources, not the full combat-stat tree.
    if (Key == TEXT("maxStamina")) return MaxStamina();
    if (Key == TEXT("maxHp"))
    {
        EnsureStatCacheFresh();
        if (CachedMaxHp < 0.0) CachedMaxHp = ResourceMaximum(Current, false);
        const double DungeonMaxHpPct = DungeonEffect(TEXT("maxHpPercent"));
        return float(FMath::Max(1.0, FMath::FloorToDouble(CachedMaxHp * FMath::Max(0.1, 1.0 + DungeonMaxHpPct / 100.0))));
    }
    if (Key == TEXT("maxMp"))
    {
        EnsureStatCacheFresh();
        if (CachedMaxMp < 0.0) CachedMaxMp = ResourceMaximum(Current, true);
        return float(CachedMaxMp);
    }
    if (Key == TEXT("hpRegen"))
    {
        const double BaseRegen = (1+TributeEffect(TEXT("hpRegenFlat"))+DungeonEffect(TEXT("hpRegenFlat")))*TributeEffect(TEXT("hpRegenPercent"))*(1.+DungeonEffect(TEXT("hpRegenPercent"))/100.)*(1.+ActiveMountAura().PlayerHealthRegenBonus);
        const double MaxHpPctPerSec = DungeonEffect(TEXT("hpRegenMaxHpPercent"));
        return float(BaseRegen + (MaxHpPctPerSec != 0. ? Derived(TEXT("maxHp")) * (MaxHpPctPerSec / 100.) : 0.));
    }
    if (Key == TEXT("mpRegen") || Key == TEXT("staminaRegen"))
    {
        EnsureStatCacheFresh();
        if (CachedRawMpRegen < 0.0 || CachedRawStaminaRegen < 0.0)
        {
            auto Total=[&](FName AttrKey){return Attribute(AttrKey);};
            const CoreCombatFormula::Attributes A{Total(TEXT("str")),Total(TEXT("dex")),Total(TEXT("intt")),
                Total(TEXT("con")),Total(TEXT("wis")),Total(TEXT("luck"))};
            const double AttributeScale=EffectiveAttributeMultiplier();
            auto Raw=A;
            Raw.Str-=(MasteryEffect(TEXT("machineGunMastery")).Strength+MasteryEffect(TEXT("heavyStrike")).Strength+MasteryEffect(TEXT("swordUppercut")).Strength+MasteryEffect(TEXT("whirlwind")).Strength)*AttributeScale;
            Raw.Con-=MasteryEffect(TEXT("shotgunMastery")).Constitution*AttributeScale;
            Raw.Dex-=(DexterousHandsEffect().Dexterity+PistolEffect().Dexterity+MasteryEffect(TEXT("bowMastery")).Dexterity)*AttributeScale;
            Raw.Wis-=RifleEffect().Wisdom*AttributeScale*RuneboundHammer::AttributeMultiplier(Current,TEXT("wis"));
            Raw.Luck-=CriticalStrikeEffect().Luck*AttributeScale;
            const auto Resources=CoreCombatFormula::Player(Raw,Level);
            CachedRawMpRegen=Resources.MpRegen;
            CachedRawStaminaRegen=Resources.StaminaRegen;
        }
        if (Key == TEXT("mpRegen"))
            return float((CachedRawMpRegen + TributeEffect(TEXT("mpRegenFlat")) + DungeonEffect(TEXT("mpRegenFlat")))*(1.+SetEffect(TEXT("mpRegenPercent")))*TributeEffect(TEXT("mpRegenPercent"))*(1+DungeonEffect(TEXT("mpRegenPercent"))/100.)*(1.+ActiveMountAura().PlayerManaRegenBonus));
        return float(CachedRawStaminaRegen*SetEffect(Key)*TributeEffect(TEXT("staminaRegenPercent"))*(1+DungeonEffect(TEXT("staminaRegenPercent"))/100.)*LightningHaste::StaminaRegenMultiplier(RuntimePawn()));
    }
    auto Total=[&](FName Key){return Attribute(Key);};
    const CoreCombatFormula::Attributes A{Total(TEXT("str")),Total(TEXT("dex")),Total(TEXT("intt")),
        Total(TEXT("con")),Total(TEXT("wis")),Total(TEXT("luck"))};
    const auto S=CoreCombatFormula::Player(A,Level);
    const double AttributeScale=EffectiveAttributeMultiplier();
    auto Raw=A;Raw.Str-=(MasteryEffect(TEXT("machineGunMastery")).Strength+MasteryEffect(TEXT("heavyStrike")).Strength+MasteryEffect(TEXT("swordUppercut")).Strength+MasteryEffect(TEXT("whirlwind")).Strength)*AttributeScale;Raw.Con-=MasteryEffect(TEXT("shotgunMastery")).Constitution*AttributeScale;Raw.Dex-=(DexterousHandsEffect().Dexterity+PistolEffect().Dexterity+MasteryEffect(TEXT("bowMastery")).Dexterity)*AttributeScale;Raw.Wis-=RifleEffect().Wisdom*AttributeScale*RuneboundHammer::AttributeMultiplier(Current,TEXT("wis"));Raw.Luck-=CriticalStrikeEffect().Luck*AttributeScale;
    const auto Resources=CoreCombatFormula::Player(Raw,Level);
    const auto* Jingang=(Key==TEXT("def")||Key==TEXT("mdef")||Key==TEXT("aspd"))?UJingangRuneComponent::From(this):nullptr;
    const float JingangDefense=Jingang?Jingang->DefenseMultiplier():1.f;
    const auto* IceArmor=(Key==TEXT("def")||Key==TEXT("mdef"))&&RuntimePawn()?RuntimePawn()->FindComponentByClass<UFPSIceArmorComponent>():nullptr;
    const float IceDefense=IceArmor?IceArmor->DefenseBonus(Key==TEXT("mdef")):0.f;
    if (Key == TEXT("atk"))
    {
        const auto Melee=ColdSteelMelee::EquippedModifiers(this);
        double FirearmAtkMul=1.;
        if(const auto* Firearm=ActiveProductionTool()?nullptr:ActiveFirearm())
            if(const auto* G=GetGameInstance()?GetGameInstance()->GetSubsystem<UGunsmithSystem>():nullptr)
            {
                const auto Parts=G->Installed(*Firearm);
                FirearmAtkMul=G->Calculate(Firearm->Definition,Parts).FirearmPhysicalAttackMultiplier;
                // QBZ uses INT/WIS rather than Derived(atk) in its weapon formula.
                // Live character ATK and the shot's physical channels are separate.
                if(UQBZ191VentComponent::Selected(Firearm->Definition,Parts))
                    if(auto* Pawn=RuntimePawn())
                        if(const auto* Vent=Pawn->FindComponentByClass<UQBZ191VentComponent>())
                            FirearmAtkMul*=1.+UQBZ191VentComponent::BonusPerStack*Vent->StacksFor(Firearm->InstanceId);
            }
        const double Attack=AdjustCombatStat(Key,S.Atk+CoreCombatFormula::Round(EquipmentBonus(Key)))*RuneboundHammer::AttackMultiplier(Current,Key);
        return (Attack+Melee.PhysicalAttackAdd)*Melee.PhysicalAttackMultiplier*FirearmAtkMul;
    }
    const auto IsDefenseItemActive=[&](const FColdSteelItem& Item)
    {
        if(Item.Place!=1)return false;
        if(!ColdSteelInventory::IsShield(Item))return true;
        return !ActiveProductionTool()&&Item.Cell==(Current.ActiveWeaponSlot==6?8:11)&&!ColdSteelInventory::Locked(Current.Items,Item.Cell);
    };
    const double ShieldDefMul=1.+ShieldDefenseBonusRatio();
    if (Key == TEXT("def")) {float Equipment=0;if(auto* E=GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>())for(const auto& Item:Current.Items)if(IsDefenseItemActive(Item)){const double D=E->Defense(Item);Equipment+=float(ColdSteelInventory::IsShield(Item)?FMath::FloorToDouble(D*ShieldDefMul):D);}double Value=S.Def+Equipment;if(const auto* I=Equipped())if(auto* E=GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>())Value=std::floor(Value*(1+E->CraftEffect(*I,TEXT("defensePercent"))));return (AdjustCombatStat(Key,Value)*JingangDefense+IceDefense)*ColdSteelMelee::EquippedModifiers(this).PhysicalDefenseMultiplier;}
    if (Key == TEXT("matk")) return AdjustCombatStat(Key,S.Matk+CoreCombatFormula::Round(EquipmentBonus(Key))+EquipmentMagicAttack())*RuneboundHammer::AttackMultiplier(Current,Key);
    if (Key == TEXT("mdef")) {float Equipment=0;if(auto* E=GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>())for(const auto& Item:Current.Items)if(IsDefenseItemActive(Item)){const double D=E->MagicDefense(Item);Equipment+=float(ColdSteelInventory::IsShield(Item)?FMath::FloorToDouble(D*ShieldDefMul):D);}return AdjustCombatStat(Key,S.Mdef+Equipment)*JingangDefense+IceDefense;}
    if (Key == TEXT("critRes")) return S.CritRes+CoreCombatFormula::Round(EquipmentBonus(Key))+SetEffect(TEXT("critRes"));
    if (Key == TEXT("crit")) return AdjustCombatStat(Key,S.Crit+CoreCombatFormula::Round(EquipmentBonus(Key)))+ColdSteelMelee::EquippedModifiers(this).CriticalChanceAdd+LightningHaste::CritChanceBonus(RuntimePawn());
    if (Key == TEXT("speed")) return std::floor(S.Speed*CombatMoveMultiplier());
    if (Key == TEXT("mpRegen")) return Resources.MpRegen*TributeEffect(TEXT("mpRegenPercent"))*(1+DungeonEffect(TEXT("mpRegenPercent"))/100.)*(1.+ActiveMountAura().PlayerManaRegenBonus);
    if (Key == TEXT("aspd")) return S.AttackSpeed*(1.+EquipmentBonus(TEXT("meleeAttackSpeed")))*BerserkAttackSpeedMultiplier()*MagicInspirationAttackSpeedMultiplier()*(Jingang?Jingang->AttackSpeedMultiplier():1.f);
    if (Key == TEXT("staminaRegen")) return Resources.StaminaRegen*SetEffect(Key)*TributeEffect(TEXT("staminaRegenPercent"))*(1+DungeonEffect(TEXT("staminaRegenPercent"))/100.)*LightningHaste::StaminaRegenMultiplier(RuntimePawn());
    return 0;
}
