#include "../UI/ColdSteelStatusModel.h"
#include "BasicScrollEffects.h"
#include "PriestessGuardArmor.h"
#include "../Skills/LightningHasteSpeed.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../Building/WoodworkingQuality.h"
#include "../UI/StatusEffectsComponent.h"
#include "../FPSGAMECharacter.h"
#include "Engine/GameInstance.h"
#include "Misc/DateTime.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"
#include "CoreCombatFormula.h"
#include "../Weapons/Bow/BowStats.h"
#include "CombatItemFormula.h"
#include "EquipmentMaintenance.h"
#include "../Weapons/Spellbook/SpellbookComponent.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Weapons/Spellbook/SpellbookFocusMana.h"
#include "../Weapons/A762AmethystComponent.h"
#include "../Weapons/HK416SilentHunterPulseComponent.h"
#include "../Dungeons/DungeonRunSubsystem.h"
namespace
{
using FFormulaBonusJson=TSharedPtr<const FJsonObject>;
FFormulaBonusJson Read(const FColdSteelItem* I){return I?CombatItemFormula::ReadOnly(*I):nullptr;}
FFormulaBonusJson Obj(FFormulaBonusJson O,const TCHAR* K){const TSharedPtr<FJsonObject>* V=nullptr;return O&&O->TryGetObjectField(K,V)?*V:nullptr;}
double Num(FFormulaBonusJson O,const TCHAR* K,double Default=0){double V=Default;if(O)O->TryGetNumberField(K,V);return V;}
double Now(){return FDateTime::UtcNow().ToUnixTimestamp();}
bool ModernTacticalComplete(const UColdSteelStatusModel& Model)
{
    for(const int32 Slot:{1,3,7,13,15})
    {
        const auto Data=Read(Model.Equipped(Slot));FString Set;
        if(!Data||!Data->TryGetStringField(TEXT("armorSet"),Set)||Set!=TEXT("modern_tactical"))return false;
    }
    return true;
}
bool HeavyTacticalComplete(const UColdSteelStatusModel& Model)
{
    for(const int32 Slot:{1,3,7,13,15})
    {
        const auto Data=Read(Model.Equipped(Slot));FString Set;
        if(!Data||!Data->TryGetStringField(TEXT("armorSet"),Set)||Set!=TEXT("heavy_tactical"))return false;
    }
    return true;
}
bool WorkwearComplete(const UColdSteelStatusModel& Model)
{
    for(const int32 Slot:{1,3,7,13,15})
    {
        const auto Data=Read(Model.Equipped(Slot));FString Set;
        if(!Data||!Data->TryGetStringField(TEXT("armorSet"),Set)||Set!=TEXT("workwear"))return false;
    }
    return true;
}
}
FString UColdSteelStatusModel::ArmorSet()const
{
    FString Set;
    for(int32 Slot:{1,7,13}){const auto* I=Equipped(Slot);if(!I)return {};FString Id;const auto Data=CombatItemFormula::ReadOnly(*I);if(Data)Data->TryGetStringField(TEXT("armorSet"),Id);if(Id.IsEmpty()||(!Set.IsEmpty()&&Id!=Set))return {};Set=Id;}
    return Set;
}
bool UColdSteelStatusModel::BlueMageSetComplete()const
{
    // The common 3-piece check covers helmet/armor/boots; the blue mage set also needs gloves and pants.
    if(ArmorSet()!=TEXT("blue_mage"))return false;
    for(int32 Slot:{3,15})
    {
        const auto* I=Equipped(Slot);if(!I)return false;
        FString Id;const auto Data=CombatItemFormula::ReadOnly(*I);
        if(Data)Data->TryGetStringField(TEXT("armorSet"),Id);
        if(Id!=TEXT("blue_mage"))return false;
    }
    return true;
}
bool UColdSteelStatusModel::SteelChainmailSetComplete()const
{
    // Heavy set: the common 3-piece check covers helmet/armor/boots, plus gloves and pants.
    if(ArmorSet()!=TEXT("steel_chainmail"))return false;
    for(int32 Slot:{3,15})
    {
        const auto* I=Equipped(Slot);if(!I)return false;
        FString Id;const auto Data=CombatItemFormula::ReadOnly(*I);
        if(Data)Data->TryGetStringField(TEXT("armorSet"),Id);
        if(Id!=TEXT("steel_chainmail"))return false;
    }
    return true;
}
bool UColdSteelStatusModel::KnightPlateSetComplete()const
{
    // Top-tier heavy plate set: helmet/armor/boots plus gauntlets and leg armor.
    if(ArmorSet()!=TEXT("knight_plate"))return false;
    for(int32 Slot:{3,15})
    {
        const auto* I=Equipped(Slot);if(!I)return false;
        FString Id;const auto Data=CombatItemFormula::ReadOnly(*I);
        if(Data)Data->TryGetStringField(TEXT("armorSet"),Id);
        if(Id!=TEXT("knight_plate"))return false;
    }
    return true;
}
bool UColdSteelStatusModel::ArcaneTemplarSetComplete()const
{
    // Hybrid heavy plate-robe set: helmet/armor/boots plus gauntlets and leg armor.
    if(ArmorSet()!=TEXT("arcane_templar"))return false;
    for(int32 Slot:{3,15})
    {
        const auto* I=Equipped(Slot);if(!I)return false;
        FString Id;const auto Data=CombatItemFormula::ReadOnly(*I);
        if(Data)Data->TryGetStringField(TEXT("armorSet"),Id);
        if(Id!=TEXT("arcane_templar"))return false;
    }
    return true;
}
bool UColdSteelStatusModel::RangerFieldSetComplete()const
{
    // Light field set: the common 3-piece check covers helmet/armor/boots, plus gloves and pants.
    if(ArmorSet()!=TEXT("ranger_field"))return false;
    for(int32 Slot:{3,15})
    {
        const auto* I=Equipped(Slot);if(!I)return false;
        FString Id;const auto Data=CombatItemFormula::ReadOnly(*I);
        if(Data)Data->TryGetStringField(TEXT("armorSet"),Id);
        if(Id!=TEXT("ranger_field"))return false;
    }
    return true;
}
bool UColdSteelStatusModel::St6TacticalSetComplete()const
{
    // Firearm-handling set: the common 3-piece check covers helmet/armor/boots,
    // plus gloves and pants. Helmet is a data-only placeholder for now, so this
    // stays false until a real helmet exists; nothing in SetEffect fires before that.
    if(ArmorSet()!=TEXT("st6_tactical"))return false;
    for(int32 Slot:{3,15})
    {
        const auto* I=Equipped(Slot);if(!I)return false;
        FString Id;const auto Data=CombatItemFormula::ReadOnly(*I);
        if(Data)Data->TryGetStringField(TEXT("armorSet"),Id);
        if(Id!=TEXT("st6_tactical"))return false;
    }
    return true;
}
double ColdSteelBasicScrolls::ActiveSpellCooldownBonus(const UColdSteelStatusModel& Model)
{
    if(Model.ActiveProductionTool())return 0.;
    double Bonus=0.;
    if(const auto* Staff=Model.Equipped();Staff&&ColdSteelInventory::IsStaff(*Staff))
        Bonus+=FMath::Clamp(Effect(*Staff,CooldownKey),-.24,0.);
    // ActiveSpellbook also excludes an offhand locked by a two-handed weapon.
    if(const auto* Book=Model.ActiveSpellbook())
        Bonus+=FMath::Clamp(Effect(*Book,CooldownKey),-.24,0.);
    return Bonus;
}

double UColdSteelStatusModel::SetEffect(FName Key)const
{
    const FString S=ArmorSet();
    if(S==TEXT("priestess_guard") && PriestessGuardArmor::Pieces(*this)==5)
    {
        if(Key==TEXT("defense"))return PriestessGuardArmor::DefensePercent / 100.;
        if(Key==TEXT("debuffDuration"))return 1. - PriestessGuardArmor::DebuffReductionPercent / 100.;
    }
    if(S==TEXT("modern_tactical")&&ModernTacticalComplete(*this))
    {
        if(Key==TEXT("defense"))return .12;
        if(Key==TEXT("firearmRecoilPercent"))return -.08;
        if(Key==TEXT("firearmStabilityPercent"))return .10;
        if(Key==TEXT("adsPercent"))return -.05;
    }
    if(S==TEXT("heavy_tactical")&&HeavyTacticalComplete(*this))
    {
        if(Key==TEXT("defense"))return .15;
        if(Key==TEXT("firearmRecoilPercent"))return -.10;
        if(Key==TEXT("firearmStabilityPercent"))return .12;
    }
    if(Key==TEXT("actionStaminaCost"))return ((S==TEXT("workwear")&&WorkwearComplete(*this))||ArcaneTemplarSetComplete())?.85:1.;
    if(Key==TEXT("debuffDuration"))return KnightPlateSetComplete()?.75:(HeavyTacticalComplete(*this)?.85:1.);
    if(Key==TEXT("critRes"))return KnightPlateSetComplete()?25.:(HeavyTacticalComplete(*this)?16.:(ArcaneTemplarSetComplete()?15.:0.));
    if(Key==TEXT("survivalConsumption"))return S==TEXT("workwear")&&WorkwearComplete(*this)?.75:1.;
    if(Key==TEXT("speed")&&S==TEXT("workwear"))return WorkwearComplete(*this)?1.10:1.;
    if(Key==TEXT("speed"))
    {if(S==TEXT("light")||S==TEXT("holy"))return 1.10;if(S==TEXT("flowing"))return 1.15;if(S==TEXT("heavy"))return .85;if(S==TEXT("zhenyue")||S==TEXT("oracle"))return .88;if(S==TEXT("stellar"))return 1.08;if(S==TEXT("tiangang"))return .90;return 1;}
    if(Key==TEXT("cooldown"))
    {
        double Reduction=0.;
        if(S==TEXT("robe"))Reduction=.12;
        else if(S==TEXT("eclipse"))Reduction=.18;
        else if(S==TEXT("lunar"))Reduction=.22;
        else if(S==TEXT("oracle_robe"))Reduction=.28;
        // magicCooldownPercent follows bonusStats sign: negative = shorter cooldown.
        const double Equipment=FMath::Max(.1,1.+EquipmentBonus(TEXT("magicCooldownPercent"))+ColdSteelBasicScrolls::ActiveSpellCooldownBonus(*this));
        const double DungeonMagicCd=FMath::Max(.2,1.+DungeonEffect(TEXT("magicCooldownPercent"))/100.);
        return 1.-(1.-Reduction)*Equipment*double(FoodMagicCooldownMultiplier())*DungeonMagicCd;
    }
    if(Key==TEXT("magicDamage"))
    {
        double Armor=1.;
        if(S==TEXT("robe"))Armor=1.18;
        else if(S==TEXT("eclipse"))Armor=1.25;
        else if(S==TEXT("lunar"))Armor=1.30;
        else if(S==TEXT("oracle_robe"))Armor=1.35;
        const auto* Aurora=ColdSteelBow::AuroraRiser(this,ActiveBow());
        const double DungeonMagicDmg=FMath::Max(.1,1.+DungeonEffect(TEXT("magicDamagePercent"))/100.);
        return Armor*(Aurora?Aurora->Bow.MagicDamage:1.)*double(FoodMagicDamageMultiplier())*DungeonMagicDmg-1.;
    }
    if(Key==TEXT("atk")){if(S==TEXT("stellar"))return .10;if(S==TEXT("holy"))return .15;}
    if(Key==TEXT("crit")){if(RangerFieldSetComplete())return 10;if(S==TEXT("stellar"))return 15;if(S==TEXT("holy"))return 20;}
    if(Key==TEXT("critDamage"))return RangerFieldSetComplete()?.25:0;
    if(Key==TEXT("staminaRegen"))return S==TEXT("flowing")?1.12:1;
    if(Key==TEXT("castRange"))return BlueMageSetComplete()?.50:0;
    if(Key==TEXT("magicAttack"))return BlueMageSetComplete()?.10:0;
    if(Key==TEXT("defense"))return SteelChainmailSetComplete()?.15:(RangerFieldSetComplete()?.05:0);
    // ST6 战术套：枪械手感三件套，全部走既有消费端，不新造字段。
    // 换弹/开镜为「速度」语义（正值更快、负值更快），奔跑体力为消耗（负值更省）。
    if(Key==TEXT("reloadSpeed"))return St6TacticalSetComplete()?.15:0;
    if(Key==TEXT("adsPercent"))return St6TacticalSetComplete()?-.10:0;
    if(Key==TEXT("sprintStaminaCost"))return St6TacticalSetComplete()?-.15:0;
    return 0;
}
float UColdSteelStatusModel::DebuffDurationMultiplier()const
{
    return float(FMath::Clamp(SetEffect(TEXT("debuffDuration")),.1,1.));
}
double UColdSteelStatusModel::TributeEffect(FName Key)const
{
    const bool Flat=Key.ToString().EndsWith(TEXT("Flat"));double Total=Flat?0:1;
    for(const auto& B:Current.FormulaBuffs)if(B.bTribute&&B.RemainingSeconds>0)if(const auto* V=B.Effects.Find(Key)){if(Flat)Total+=*V;else Total*=1+*V/100.;}
    return Total;
}
double UColdSteelStatusModel::TributeSpecial(FName Key)const
{
    double Best=0;
    for(const auto& B:Current.FormulaBuffs)if(B.bTribute&&B.RemainingSeconds>0)if(const auto* V=B.Specials.Find(Key))Best=FMath::Max(Best,double(*V));
    return Best;
}
bool UColdSteelStatusModel::ConsumePeachRevive(double& OutRatio)
{
    OutRatio=0;
    for(auto& B:Current.FormulaBuffs)
    {
        if(!B.bTribute||B.RemainingSeconds<=0||B.bPeachUsed)continue;
        const double V=B.Effects.FindRef(TEXT("revivePercent"));
        if(V>1){B.bPeachUsed=true;bTrainingDirty=true;TrainingFlushAccumulator=0.f;OutRatio=FMath::Clamp(V/100.,.01,.99);OnChanged.Broadcast();return true;} // 旧口径：revivePercent 为百分数（30→30%），缺省兜底由调用方处理
    }
    return false;
}
double UColdSteelStatusModel::TryActivateMoonshadow()
{
    const double Now=GetWorld()?GetWorld()->GetTimeSeconds():0;
    if(Now<MoonshadowUntil)return MoonshadowUntil;
    for(auto& B:Current.FormulaBuffs)
    {
        if(!B.bTribute||B.RemainingSeconds<=0||B.bMoonshadowUsed)continue;
        const double Ms=B.Specials.FindRef(TEXT("moonshadowDuration"));
        if(Ms>0){B.bMoonshadowUsed=true;bTrainingDirty=true;TrainingFlushAccumulator=0.f;MoonshadowUntil=Now+Ms/1000.;OnChanged.Broadcast();return MoonshadowUntil;}
    }
    return 0;
}
bool UColdSteelStatusModel::IsMoonshadowActive()const
{
    const double Now=GetWorld()?GetWorld()->GetTimeSeconds():0;
    return Now<MoonshadowUntil;
}
void UColdSteelStatusModel::SyncTributeTiles()
{
    // 旧 SPECIAL_BUFFS 键→卡片映射；effects 走聚合倍率>1，special 走原值>0。
    static const TPair<FName,FName> EffectTiles[]={ // {tribute effect key, tile type}
        {TEXT("expPercent"),TEXT("tributeSnowLotus")},{TEXT("killMpHealPercent"),TEXT("tributeGinseng")},{TEXT("revivePercent"),TEXT("tributePeach")}};
    static const TPair<FName,FName> SpecialTiles[]={ // {tribute special key, tile type}
        {TEXT("surviveCapPercent"),TEXT("tributeDiamond")},{TEXT("moonshadowDuration"),TEXT("tributeMoonstone")},
        {TEXT("oreUpgrade"),TEXT("tributePhilosopher")},{TEXT("friendlyLifestealPercent"),TEXT("tributeBloodVine")},
        {TEXT("friendlyAura"),TEXT("tributeWolfBanner")},{TEXT("recruitCountMul"),TEXT("tributeJadeTwins")},
        {TEXT("productionResourcePercent"),TEXT("tributeAstrolabe")}};
    TSet<FName> Active;
    for(const auto& P:EffectTiles)if(TributeEffect(P.Key)>1)Active.Add(P.Value);
    for(const auto& P:SpecialTiles)if(TributeSpecial(P.Key)>0)Active.Add(P.Value);
    auto* Pawn=CurrentPawn.Get();
    if(auto* Display=IsValid(Pawn)?UStatusEffectsComponent::GetOrCreate(Pawn):nullptr)
    {
        for(const auto& Old:PublishedTributeTiles)if(!Active.Contains(Old))Display->Remove(Old);
        for(const auto& Type:Active)if(!PublishedTributeTiles.Contains(Type))Display->SetPersistent(Type,TEXT("跟随献祭倒计时"));
    }
    PublishedTributeTiles=MoveTemp(Active);
}
double UColdSteelStatusModel::DungeonEffect(FName Key)const
{
    const auto* Run=UDungeonRunSubsystem::Get(GetWorld());
    double Total=Run?Run->ShrineEffect(Key,RuntimePawn()):0.;
    for(const auto& B:Current.FormulaBuffs)if(!B.bTribute&&(B.Battles>0||B.RemainingSeconds>0.f))Total+=B.Effects.FindRef(Key);return Total;
}
double UColdSteelStatusModel::AdjustCombatStat(FName Key,double Value)const
{
    if(Key==TEXT("atk"))Value=std::floor(Value*(1+SetEffect(TEXT("atk")))*double(UHK416SilentHunterPulseComponent::AttackMultiplierFor(this)));
    if(Key==TEXT("crit"))
    {
        Value+=SetEffect(TEXT("crit"))+DungeonEffect(TEXT("critChanceFlat"))+FoodCritRateBonusPercent();
        if(const auto* Am=UA762AmethystComponent::From(this))Value+=Am->CritRateBonusPercent();
    }
    if(Key==TEXT("matk"))
    {
        const double WeaponMagicAttack=ColdSteelMelee::EquippedModifiers(this).MagicAttack;
        Value=std::floor(Value*(1.+EquipmentBonus(TEXT("magicAttackPercent"))+SetEffect(TEXT("magicAttack")))*WeaponMagicAttack*double(UHK416SilentHunterPulseComponent::AttackMultiplierFor(this)));
    }
    if(Key==TEXT("def"))Value=std::floor(Value*(1+SetEffect(TEXT("defense"))));
    const FName Percent(*(Key.ToString()+TEXT("Percent")));
    if(Key==TEXT("atk")||Key==TEXT("matk")||Key==TEXT("def")||Key==TEXT("mdef"))Value=std::floor(Value*FMath::Max(.1,1.+DungeonEffect(Percent)/100.));
    if(Key==TEXT("atk")||Key==TEXT("matk")||Key==TEXT("def")||Key==TEXT("mdef")||Key==TEXT("crit"))Value=std::floor(Value*TributeEffect(Percent));
    return Value;
}
double UColdSteelStatusModel::MagicRangeMultiplier()const
{
    return FMath::Max(.1,1.+EquipmentBonus(TEXT("castRangePercent"))+SetEffect(TEXT("castRange")));
}
double UColdSteelStatusModel::ItemMagicAttack(const FColdSteelItem& Item)const
{
    const FString Type=ColdSteelInventory::Text(Item,TEXT("weaponType"));
    if(Type!=TEXT("staff")&&Type!=TEXT("spellbook"))return 0;
    const auto ItemData=Read(&Item);
    const auto F=Obj(ItemData,TEXT("matkFormula"));if(!F)return 0;
    const double L=ColdSteelInventory::Number(Item,TEXT("enhanceLevel"));
    const double Base=CoreCombatFormula::Round(Num(F,TEXT("base"))+L*Num(F,TEXT("enhanceBase"))+Attribute(TEXT("intt"))*(Num(F,TEXT("intMul"))+L*Num(F,TEXT("enhanceIntMul")))+Attribute(TEXT("wis"))*(Num(F,TEXT("wisMul"))+L*Num(F,TEXT("enhanceWisMul"))));
    const double Quality=ColdSteelWoodQuality::Multiplier(Item,ColdSteelWoodQuality::EChannel::MagicAttack);
    return CoreCombatFormula::Round(Base*Quality*ColdSteelMaintenance::Multiplier(ItemData));
}
const FColdSteelItem* UColdSteelStatusModel::ActiveSpellbook()const
{
    if(ActiveProductionTool())return nullptr;
    const int32 Slot=Current.ActiveWeaponSlot==6?8:11;
    if(ColdSteelInventory::Locked(Current.Items,Slot))return nullptr;
    const auto* Book=Equipped(Slot);
    return Book&&Book->Definition==TEXT("ue_alchemy_spellbook")?Book:nullptr;
}
const FColdSteelItem* UColdSteelStatusModel::ActiveShield()const
{
    if(ActiveProductionTool())return nullptr;
    const int32 Slot=Current.ActiveWeaponSlot==6?8:11;
    if(ColdSteelInventory::Locked(Current.Items,Slot))return nullptr;
    const auto* Shield=Equipped(Slot);
    return Shield&&ColdSteelInventory::IsShield(*Shield)?Shield:nullptr;
}
double UColdSteelStatusModel::EquipmentMagicAttack()const
{
    const auto* Main=Equipped();const auto* Book=ActiveSpellbook();
    return (Main?ItemMagicAttack(*Main):0)+(Book?ItemMagicAttack(*Book):0);
}
void UColdSteelStatusModel::ApplySpellCastSpeed(float& CastSpeed)const
{
    CastSpeed*=LightningHaste::ActionSpeed(RuntimePawn());
    CastSpeed*=float(FMath::Max(.1,1.+EquipmentBonus(TEXT("castSpeedPercent"))));
    const auto* Book=ActiveSpellbook();if(!Book)return;
    const auto* Pawn=RuntimePawn();
    const auto* Focus=Pawn?Pawn->FindComponentByClass<USpellbookComponent>():nullptr;
    if(!Focus||!Focus->IsFocusEmpowered())return;
    const auto Effects=Obj(Read(Book),TEXT("focusEffects"));
    CastSpeed*=float(Num(Effects,TEXT("castSpeedMultiplier"),1));
}
float UColdSteelStatusModel::SpellbookFocusMovementMultiplier()const
{
    return float(Num(Obj(Read(ActiveSpellbook()),TEXT("focusEffects")),TEXT("movementMultiplier"),.67));
}
bool UColdSteelStatusModel::ApplySpellbookFocusBreak()
{
    const auto* Book=ActiveSpellbook();if(!Book||HasInfiniteMana())return true;
    const float Fraction=float(Num(Obj(Read(Book),TEXT("focusEffects")),TEXT("interruptMaxManaFraction"),.25));
    // This is a loss, not a cast cost: no affordability gate or focus discount.
    SpellbookFocusMana::Merge(Current,Current.SpellbookFocusManaLoss+Derived(TEXT("maxMp"))*Fraction);
    // Publish the loss immediately and use the existing combat autosave queue;
    // never perform synchronous slot writes or re-equip during the hit reaction.
    bTrainingDirty=true;TrainingFlushAccumulator=0.f;
    OnChanged.Broadcast();return true;
}
void UColdSteelStatusModel::ReconcileSpellbookFocusManaLoss(double Total)
{
    if(!FMath::IsFinite(Total)||Total<=Current.SpellbookFocusManaLoss)return;
    SpellbookFocusMana::Merge(Current,Total);
    bTrainingDirty=true;TrainingFlushAccumulator=0.f;
    OnChanged.Broadcast();
}
float UColdSteelStatusModel::CombatMoveMultiplier()const
{
    const float AmMove=[&](){const auto* Am=UA762AmethystComponent::From(this);return Am?Am->MoveSpeedMultiplier():1.f;}();
    return SetEffect(TEXT("speed"))*FMath::Max(.5,1+DungeonEffect(TEXT("moveSpeedPercent"))/100.)*TributeEffect(TEXT("moveSpeedPercent"))*FMath::Max(.5,1.+EquipmentBonus(ColdSteelBasicScrolls::MoveKey))*AmMove;
}
bool UColdSteelStatusModel::OfferTribute(const FString& Id)
{
    SyncRuntime();auto P=Snapshot();const int32 Index=P.Items.IndexOfByPredicate([&](const auto& I){return I.InstanceId==Id&&(I.Place==0||I.Place==ColdSteelInventory::ColdSteelCompartment::Place)&&I.Count>0;});if(Index<0)return false;
    auto& I=P.Items[Index];if(ColdSteelInventory::Text(I,TEXT("category"))!=TEXT("tribute"))return false;
    const auto E=Obj(Read(&I),TEXT("effects"));if(!E)return false;
    FColdSteelFormulaBuff Buff;Buff.OfferingId=FGuid::NewGuid();Buff.Id=FName(*I.Definition);Buff.bTribute=true;Buff.RemainingSeconds=1800;Buff.Rarity=ColdSteelInventory::Text(I,TEXT("rarity"));
    for(const auto& V:E->Values)if(V.Value->Type==EJson::Number)Buff.Effects.Add(FName(*V.Key),V.Value->AsNumber());
    // 旧 tribute 的 special 块同样随献祭携带（布尔按 1 记），由机制端（金刚石/月影/血藤等）消费。
    if(const auto S=Obj(Read(&I),TEXT("special")))for(const auto& V:S->Values)
    {if(V.Value->Type==EJson::Number)Buff.Specials.Add(FName(*V.Key),V.Value->AsNumber());
     else if(V.Value->Type==EJson::Boolean)Buff.Specials.Add(FName(*V.Key),V.Value->AsBool()?1.f:0.f);}
    P.FormulaBuffs.RemoveAll([&](const auto& B){return B.bTribute&&(B.Rarity==Buff.Rarity||B.RemainingSeconds<=0);});P.FormulaBuffs.Add(Buff);
    if(--I.Count<=0)P.Items.RemoveAt(Index);return CommitState(P);
}
bool UColdSteelStatusModel::ApplyDungeonFormulaBuff(FName Id,const TMap<FName,float>& Effects,int32 Battles)
{
    if(Id.IsNone()||Battles<=0)return false;
    SyncRuntime();auto P=Snapshot();P.FormulaBuffs.RemoveAll([&](const auto& B){return !B.bTribute&&B.Id==Id;});
    FColdSteelFormulaBuff B;B.Id=Id;B.Effects=Effects;B.Battles=Battles;B.RemainingSeconds=0.f;P.FormulaBuffs.Add(B);
    if(!CommitState(P))return false;
    SyncDungeonBattleTiles();return true;
}
void UColdSteelStatusModel::StageDungeonBuff(FColdSteelProfile& State,FName Id,const TMap<FName,float>& Effects,float Seconds,int32 Checks)
{
    State.FormulaBuffs.RemoveAll([&](const auto& B){return !B.bTribute&&B.Id==Id;});
    FColdSteelFormulaBuff B;B.Id=Id;B.Effects=Effects;B.Battles=0;B.EventChecks=Checks;B.RemainingSeconds=Seconds;B.bTribute=false;
    State.FormulaBuffs.Add(MoveTemp(B));
}
bool UColdSteelStatusModel::ApplyDungeonTimedBuff(FName Id,const TMap<FName,float>& Effects,float DurationSeconds)
{
    if(Id.IsNone()||DurationSeconds<=0.f)return false;
    SyncRuntime();auto P=Snapshot();StageDungeonBuff(P,Id,Effects,DurationSeconds,0);
    if(!CommitState(MoveTemp(P)))return false;
    SyncDungeonBattleTiles();return true;
}
bool UColdSteelStatusModel::ApplyDungeonEventCheckBuff(FName Id,const TMap<FName,float>& Effects,int32 CheckCharges)
{
    if(Id.IsNone()||CheckCharges<=0)return false;
    SyncRuntime();auto P=Snapshot();StageDungeonBuff(P,Id,Effects,0.f,CheckCharges);
    if(!CommitState(MoveTemp(P)))return false;
    SyncDungeonBattleTiles();return true;
}
double UColdSteelStatusModel::ConsumableEventCheckBonusPct() const
{
    double Bonus=0.0;
    for(const auto& B:Current.FormulaBuffs)
        if(!B.bTribute&&B.EventChecks>0)
            Bonus+=static_cast<double>(B.Effects.FindRef(TEXT("eventCheckRateBonusPct")));
    return FMath::Max(0.0,Bonus);
}
double UColdSteelStatusModel::PersistentEventCheckBonusPct() const
{
    return FMath::Max(0.0,DungeonEffect(TEXT("eventCheckRateBonusPct")));
}
double UColdSteelStatusModel::EventCheckSuccessBonusPct() const
{
    return ConsumableEventCheckBonusPct()+PersistentEventCheckBonusPct();
}
int32 UColdSteelStatusModel::EventCheckBonusCharges() const
{
    int32 Best=0;
    for(const auto& B:Current.FormulaBuffs)
        if(!B.bTribute&&B.EventChecks>0&&B.Effects.FindRef(TEXT("eventCheckRateBonusPct"))>0.f)
            Best=FMath::Max(Best,B.EventChecks);
    return Best;
}
bool UColdSteelStatusModel::StageDungeonCheckCharge(FColdSteelProfile& P)
{
    bool bConsumed=false;
    for(auto& B:P.FormulaBuffs)
    {
        if(!B.bTribute&&B.EventChecks>0&&B.Effects.FindRef(TEXT("eventCheckRateBonusPct"))>0.f)
        {
            --B.EventChecks;
            bConsumed=true;
        }
    }
    if(!bConsumed)return false;
    P.FormulaBuffs.RemoveAll([](const auto& B){return !B.bTribute&&B.Battles<=0&&B.EventChecks<=0&&B.RemainingSeconds<=0.f;});
    return true;
}
bool UColdSteelStatusModel::ConsumeDungeonEventCheckCharge()
{
    SyncRuntime();auto P=Snapshot();
    if(!StageDungeonCheckCharge(P)||!CommitState(MoveTemp(P)))return false;
    SyncDungeonBattleTiles();return true;
}
bool UColdSteelStatusModel::ApplyDungeonEventBuff(FName Id)
{
    // 旧 _applyTemporaryBuff（dungeon-event-definitions.js:1901-1935）：参数以事件目录为准，默认 3 场。
    static TMap<FName,TPair<TMap<FName,float>,int32>> Catalog;
    if(Catalog.IsEmpty())
    {
        FString Text;TSharedPtr<FJsonObject> Json;
        if(FFileHelper::LoadFileToString(Text,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/dungeon_event_buffs.json")))
            &&FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Json))
            for(const auto& Pair:Json->Values)
            {
                const TSharedPtr<FJsonObject>* V=nullptr;
                if(!Pair.Value->TryGetObject(V))continue;
                TMap<FName,float> Effects;double Battles=3;
                if(const TSharedPtr<FJsonObject>* F=nullptr;(*V)->TryGetObjectField(TEXT("effects"),F))
                    for(const auto& Field:(*F)->Values)if(Field.Value->Type==EJson::Number)Effects.Add(FName(*Field.Key),Field.Value->AsNumber());
                (*V)->TryGetNumberField(TEXT("battles"),Battles);
                Catalog.Add(FName(*Pair.Key),{MoveTemp(Effects),FMath::Max(1,FMath::RoundToInt(Battles))});
            }
    }
    const auto* E=Catalog.Find(Id);
    return E?ApplyDungeonFormulaBuff(Id,E->Key,E->Value):false;
}
bool UColdSteelStatusModel::CompleteDungeonFormulaBattle()
{
    SyncRuntime();auto P=Snapshot();for(auto& B:P.FormulaBuffs)if(!B.bTribute&&B.Battles>0)--B.Battles;
    P.FormulaBuffs.RemoveAll([](const auto& B){return !B.bTribute&&B.Battles<=0&&B.EventChecks<=0&&B.RemainingSeconds<=0.f;});
    if(!CommitState(P))return false;
    SyncDungeonBattleTiles();return true;
}
void UColdSteelStatusModel::SyncDungeonBattleTiles()
{
    // 旧 2.34/2.45：地牢事件 buff 以自身 ID 作卡片 type，按场次（>0 编码）、事件次数（100000+N 编码）或限时秒数（负值编码）展示；
    // 目录门（HasType）确保 dungeon_relay 等无目录条目 ID 不渲染 "?" 卡；diff 发布避免逐帧广播。
    constexpr int32 EventCheckEncodeBase = 100000;
    TMap<FName,int32> Active;
    TMap<FName,float> ActiveTimedSec;
    for(const auto& B:Current.FormulaBuffs)
    {
        if(B.bTribute||B.Id.IsNone()||!UStatusEffectsComponent::HasType(B.Id))continue;
        if(B.EventChecks>0)
        {
            Active.FindOrAdd(B.Id)=FMath::Max(Active.FindRef(B.Id),EventCheckEncodeBase+B.EventChecks);
        }
        else if(B.Battles>0)
        {
            Active.FindOrAdd(B.Id)=FMath::Max(Active.FindRef(B.Id),B.Battles);
        }
        else if(B.RemainingSeconds>0.f)
        {
            float& Best=ActiveTimedSec.FindOrAdd(B.Id);
            Best=FMath::Max(Best,B.RemainingSeconds);
            if(Active.FindRef(B.Id)<=0)
            {
                Active.FindOrAdd(B.Id)=-FMath::Max(1,FMath::CeilToInt(Best));
            }
        }
    }
    auto* Pawn=CurrentPawn.Get();
    if(auto* Display=IsValid(Pawn)?UStatusEffectsComponent::GetOrCreate(Pawn):nullptr)
    {
        for(const auto& Pair:PublishedDungeonTiles)if(!Active.Contains(Pair.Key))Display->Remove(Pair.Key);
        for(const auto& Pair:Active)
        {
            const int32* Prev=PublishedDungeonTiles.Find(Pair.Key);
            if(Pair.Value>=EventCheckEncodeBase)
            {
                const int32 Charges=Pair.Value-EventCheckEncodeBase;
                if(!Prev||*Prev!=Pair.Value)Display->SetPersistent(Pair.Key,FString::Printf(TEXT("剩%d次"),Charges),Charges);
            }
            else if(Pair.Value>0)
            {
                if(!Prev||*Prev!=Pair.Value)Display->SetBattles(Pair.Key,Pair.Value);
            }
            else
            {
                const float Seconds=ActiveTimedSec.FindRef(Pair.Key);
                const bool bNeedsPush=!Prev||*Prev>=0||Seconds>float(-(*Prev))+2.f;
                if(bNeedsPush&&Seconds>0.f)Display->SetTimed(Pair.Key,Seconds);
            }
        }
    }
    PublishedDungeonTiles=MoveTemp(Active);
}

void UColdSteelStatusModel::TickFormulaBuffs(float Delta)
{
    for(auto& B:Current.FormulaBuffs)if(B.bTribute||(B.Battles<=0&&B.EventChecks<=0&&B.RemainingSeconds>0.f))B.RemainingSeconds-=Delta;
    if(Current.FormulaBuffs.RemoveAll([](const auto& B){return B.bTribute?(B.RemainingSeconds<=0.f):(B.Battles<=0&&B.EventChecks<=0&&B.RemainingSeconds<=0.f);})>0){SyncRuntime();ApplyToPawn();}
    SyncTributeTiles();
    SyncDungeonBattleTiles();
}
