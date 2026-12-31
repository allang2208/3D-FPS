#include "ColdSteelEnhancementSystem.h"
#include "../FPSGAMECharacter.h"
#include "../FPSGAMEPlayerController.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "../Weapons/Kukri/KukriEnchantment.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Building/CookingSystem.h"
#include "../Building/ForgingQuality.h"
#include "../Building/GunAssemblyQuality.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelCurrency.h"
#include "ColdSteelItemReadCache.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/WoodenTorchItem.h"
#include "../Weapons/ShieldStats.h"
#include "../Weapons/Bow/BowDamageTuning.h"
#include "../Production/ProductionToolEnhance.h"
#include "Engine/GameInstance.h"
#include "Serialization/JsonSerializer.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "../Combat/CoreCombatFormula.h"
#include "../Combat/EquipmentMaintenance.h"
#include "ColdSteelItemRarity.h"
#include "../Combat/CombatItemFormula.h"

namespace
{
using J=TSharedPtr<FJsonObject>;
J Read(const FString& S){J O;FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(S),O);return O;}
J Obj(J O,const TCHAR* Key){const J* V=nullptr;return O&&O->TryGetObjectField(Key,V)?*V:nullptr;}
TSharedPtr<const FJsonObject> ReadObj(TSharedPtr<const FJsonObject> O,const TCHAR* Key)
{const J* V=nullptr;return O&&O->TryGetObjectField(Key,V)?*V:nullptr;}
double Num(TSharedPtr<const FJsonObject> O,const TCHAR* Key,double D=0){double V;return O&&O->TryGetNumberField(Key,V)?V:D;}
FString Str(TSharedPtr<const FJsonObject> O,const TCHAR* Key){FString V;if(O)O->TryGetStringField(Key,V);return V;}
bool HasDefenseFormula(const TSharedPtr<const FJsonObject>& Data)
{
    const auto Defense=ReadObj(Data,TEXT("defense"));
    if(!Defense||!ColdSteelItemRarity::IsEquipment(*Data))return false;
    for(const TCHAR* Field:{TEXT("base"),TEXT("perEnhance"),TEXT("enhanceCurve"),
        TEXT("magicBase"),TEXT("magicPerEnhance"),TEXT("magicEnhanceCurve")})
        if(Num(Defense,Field)>0.)return true;
    return false;
}
void Write(FColdSteelItem& I,J O){FJsonSerializer::Serialize(O.ToSharedRef(),TJsonWriterFactory<TCHAR,TCondensedJsonPrintPolicy<TCHAR>>::Create(&I.Data));}
}
void UColdSteelEnhancementSystem::Initialize(FSubsystemCollectionBase& C)
{
    Super::Initialize(C);C.InitializeDependency<UColdSteelStatusModel>();C.InitializeDependency<UGunsmithSystem>();
    FString FormulaText;
    if(FFileHelper::LoadFileToString(FormulaText,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/combat-weapon-formulas.json"))))WeaponFormulas=Read(FormulaText);
    FString S;if(!FFileHelper::LoadFileToString(S,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/enhancement.json"))))return;
    const auto Root=Read(S);if(!Root)return;
    WeaponMax=Num(Root,TEXT("maxWeaponLevel"),15);ArmorMax=Num(Root,TEXT("maxArmorLevel"),10);
    BaseSouls=Num(Root,TEXT("baseSouls"),Num(Root,TEXT("baseGold"),100));Growth=Num(Root,TEXT("soulGrowth"),Num(Root,TEXT("goldGrowth"),1.5));Stones=Num(Root,TEXT("stones"),1);StoneBase=int64(Num(Root,TEXT("stoneBase"),2));StonePerLevel=int64(Num(Root,TEXT("stonePerLevel"),2));Increase=Num(Root,TEXT("weaponIncreasePerLevel"),.05);
    const TArray<TSharedPtr<FJsonValue>>* List=nullptr;if(!Root->TryGetArrayField(TEXT("scrolls"),List))return;
    for(const auto& V:*List){const auto O=V->AsObject();if(!O)continue;Options.Add({Str(O,TEXT("id")),Str(O,TEXT("item")),Str(O,TEXT("name")),Str(O,TEXT("slot")),Str(O,TEXT("restriction")),Str(O,TEXT("description")),int64(Num(O,TEXT("dust"))),Obj(O,TEXT("effects"))});}
    Ready=WeaponMax>0&&WeaponMax<=100&&ArmorMax>0&&BaseSouls>0&&Growth>=1&&Growth<=2&&Increase>0&&Increase<=1&&StoneBase>=0&&StonePerLevel>=0&&(StoneBase+StonePerLevel)>0;
}
bool UColdSteelEnhancementSystem::Supports(const FColdSteelItem& I)const
{
    if(!Ready||I.Count!=1||(I.Place!=0&&I.Place!=1&&I.Place!=ColdSteelInventory::ColdSteelCompartment::Place))return false;
    if(ColdSteelInventory::IsMeleeWeapon(I)||ColdSteelInventory::IsShield(I)||ColdSteelInventory::Text(I,TEXT("weaponType"))==TEXT("staff")||I.Definition==TEXT("ue_alchemy_spellbook")||ColdSteelInventory::IsBow(I)||GetGameInstance()->GetSubsystem<UGunsmithSystem>()->Weapon(I.Definition))return true;
    const auto Data=CombatItemFormula::ReadOnly(I);
    return Num(ReadObj(Data,TEXT("enhancement")),TEXT("maxLevel"))>0
        ||Num(ReadObj(Data,TEXT("defense")),TEXT("perEnhance"))>0
        ||HasDefenseFormula(Data);
}
bool UColdSteelEnhancementSystem::CanEnchant(const FColdSteelItem& I,const FColdSteelEnchantOption& O)const
{
    // 采集工具（斧/镐/铲）支持奥术强化（上限 +5），不参与武器词缀附魔。
    if(ColdSteelInventory::IsEquippedProductionTool(I))return false;
    if(O.Restriction==TEXT("boots"))
        return Supports(I)&&ColdSteelInventory::Text(I,TEXT("category"))==TEXT("equipment")
            &&ColdSteelInventory::Text(I,TEXT("equipSlot"))==TEXT("boots");
    if(O.Restriction==TEXT("staffOrSpellbook"))
        return Supports(I)&&(ColdSteelInventory::IsStaff(I)||ColdSteelInventory::IsAlchemySpellbook(I));
    if(O.Restriction==TEXT("firearmOrBow")&&ColdSteelInventory::IsBow(I))return Supports(I);
    if(O.Restriction==TEXT("weaponOrEquipment"))
    {
        if(!Supports(I))return false;
        if(ColdSteelInventory::IsShield(I)||ColdSteelInventory::IsMeleeWeapon(I)||
           ColdSteelInventory::IsBow(I)||ColdSteelInventory::IsStaff(I)||ColdSteelInventory::IsAlchemySpellbook(I))
            return true;
        const auto* Gunsmith=GetGameInstance()->GetSubsystem<UGunsmithSystem>();
        return (Gunsmith&&Gunsmith->Weapon(I.Definition)&&!Gunsmith->IsTool(I.Definition))||
            HasDefenseFormula(CombatItemFormula::ReadOnly(I));
    }
    if(O.Restriction==TEXT("oneHandedBlade"))return Supports(I)&&KukriEnchantment::Supports(I);
    if(O.Restriction==TEXT("sword"))return Supports(I)&&GetGameInstance()->GetSubsystem<UGunsmithSystem>()->IsMelee(I.Definition);
    if(O.Restriction==TEXT("melee"))return Supports(I)&&ColdSteelInventory::IsMeleeWeapon(I);
    if(O.Restriction==TEXT("meleeOrBow"))return Supports(I)&&(ColdSteelInventory::IsMeleeWeapon(I)||ColdSteelInventory::IsBow(I));
    if(ColdSteelInventory::Text(I,TEXT("weaponType"))==TEXT("staff"))return Supports(I)&&O.Restriction==TEXT("weapon");
    if(!Supports(I)||!GetGameInstance()->GetSubsystem<UGunsmithSystem>()->Weapon(I.Definition))return false;
    // 类别键只对同类武器成立：机枪卷轴不能落到步枪；枪械通用与无限制词缀沿用原口径。
    if(O.Restriction==TEXT("sniper"))return ColdSteelInventory::Text(I,TEXT("weaponType"))==TEXT("sniper");
    if(O.Restriction==TEXT("machineGun"))return ColdSteelInventory::Text(I,TEXT("weaponType"))==TEXT("machineGun");
    if(O.Restriction==TEXT("pistol"))return ColdSteelInventory::Text(I,TEXT("weaponType"))==TEXT("pistol");
    if(O.Restriction==TEXT("revolver"))return ColdSteelInventory::Text(I,TEXT("weaponType"))==TEXT("pistol")
        &&ColdSteelInventory::Text(I,TEXT("weaponTypeTag"))==TEXT("左轮手枪");
    if(O.Restriction==TEXT("firearm")||O.Restriction==TEXT("firearmOrBow"))
    {
        const auto* G=GetGameInstance()->GetSubsystem<UGunsmithSystem>();
        return !G->IsMelee(I.Definition)&&!G->IsTool(I.Definition)&&!G->IsShield(I.Definition)&&!G->IsStaff(I.Definition)&&!G->IsBow(I.Definition);
    }
    return O.Restriction==TEXT("weapon");
}
bool UColdSteelEnhancementSystem::CanEverEnchant(const FColdSteelItem& I)const
{
    if(!Affix(I,TEXT("prefix")).IsEmpty()||!Affix(I,TEXT("suffix")).IsEmpty())return true;
    for(const auto& Option:Options)if(CanEnchant(I,Option))return true;
    return false;
}
const FColdSteelEnchantOption* UColdSteelEnhancementSystem::Scroll(const FString& Id)const{return Options.FindByPredicate([&](const auto& O){return O.Id==Id;});}
int32 UColdSteelEnhancementSystem::MaxLevel(const FColdSteelItem& I)const
{
    const auto Data=CombatItemFormula::ReadOnly(I);
    const int32 ItemMax=int32(Num(ReadObj(Data,TEXT("enhancement")),TEXT("maxLevel")));
    if(ItemMax>0)return FMath::Clamp(ItemMax,1,100);
    if(ColdSteelInventory::IsEquippedProductionTool(I))return ColdSteelToolEnhance::MaxLevel();
    if(ColdSteelInventory::IsMeleeWeapon(I)||ColdSteelInventory::IsShield(I)||ColdSteelInventory::IsStaff(I)||
       ColdSteelInventory::IsAlchemySpellbook(I)||ColdSteelInventory::IsBow(I)||
       GetGameInstance()->GetSubsystem<UGunsmithSystem>()->Weapon(I.Definition))return WeaponMax;
    // Flat-defense clothing may receive a prefix at L=0. Do not unlock paid
    // upgrade levels on garments that were never assigned a growth curve.
    const auto D=ReadObj(Data,TEXT("defense"));
    if(HasDefenseFormula(Data)&&Num(D,TEXT("perEnhance"))<=0.&&Num(D,TEXT("enhanceCurve"))<=0.&&
       Num(D,TEXT("magicPerEnhance"))<=0.&&Num(D,TEXT("magicEnhanceCurve"))<=0.)return 0;
    return ArmorMax;
}
double UColdSteelEnhancementSystem::Effect(const FColdSteelItem& I,const TCHAR* Key,double Default)const
{
    const auto Data=ColdSteelItemData::Read(I.Data);
    const TSharedPtr<FJsonObject>* Field=nullptr;
    const auto O=Data&&Data->TryGetObjectField(TEXT("_enchantEffects"),Field)?*Field:nullptr;
    // Original sharp instances stored +50% in both the prefix and the merged snapshot.
    // Keep comparison previews with processing removed at zero and preserve suffix bonuses.
    if(O&&FCString::Strcmp(Key,TEXT("critRate"))==0&&O->HasField(Key))
    {
        const auto Enchant=ReadObj(Data,TEXT("_enchantData"));
        if(Str(ReadObj(Enchant,TEXT("prefix")),TEXT("id"))==TEXT("sharp"))
        {
            const auto* Rule=Scroll(TEXT("sharp"));
            if(Rule&&Rule->Effects)
                return Num(Rule->Effects,Key)+Num(ReadObj(ReadObj(Enchant,TEXT("suffix")),TEXT("effects")),Key);
        }
    }
    // Balance changes apply to existing Azure Dragon instances without rewriting
    // saves. The active catalog owns charge/duration, not the old item snapshot.
    if(O&&(FCString::Strcmp(Key,TEXT("azureDragonHitsToSummon"))==0||
        FCString::Strcmp(Key,TEXT("azureDragonActiveSeconds"))==0))
    {
        bool AzureDragon=false;
        if(O->TryGetBoolField(TEXT("azureDragonClaw"),AzureDragon)&&AzureDragon)
        {
            const auto* Rule=Scroll(TEXT("azureDragon"));
            return Num(Rule?Rule->Effects:nullptr,Key,Default);
        }
    }
    const auto V=O?O->TryGetField(Key):nullptr;
    if(V&&V->Type==EJson::Boolean)return V->AsBool()?1:0;
    return Num(O,Key,Default);
}
double UColdSteelEnhancementSystem::CraftEffect(const FColdSteelItem& I,const TCHAR* Key,double Default)const
{
    const auto Data=ColdSteelItemData::Read(I.Data);
    const TSharedPtr<FJsonObject>* Field=nullptr;
    return Num(Data&&Data->TryGetObjectField(TEXT("_craftEffects"),Field)?*Field:nullptr,Key,Default);
}
TSharedPtr<const FJsonObject> UColdSteelEnhancementSystem::AttackFormula(const FColdSteelItem& I)const
{
    // Existing torches use the same physical attack curve as newly equipped ones.
    if(ColdSteelInventory::IsWoodenTorch(I))
        if(const auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>())
            if(const FString* Staff=Model->ItemDefinitions().Find(TEXT("ue_apprentice_staff")))
                return ReadObj(ColdSteelItemData::Read(*Staff),TEXT("attackFormula"));
    if(const auto Formula=Obj(WeaponFormulas,*I.Definition))return Formula;
    return ReadObj(CombatItemFormula::ReadOnly(I),TEXT("attackFormula"));
}
double UColdSteelEnhancementSystem::AttackFormulaAttribute(const FColdSteelItem& I,FName Key,const UColdSteelStatusModel* Profile)const
{
    if(Key==TEXT("int"))Key=TEXT("intt");
    const auto* P=Profile?Profile:GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    // Match raw allocated + equipment attributes used by the original weapon formulas.
    // 加工预览的 I 尚未提交；替换当前实例的附魔属性贡献，不重加已装备的 +15 力量。
    const auto* Published=P->FindItem(I.InstanceId);
    const FString EnchantKey=Key==TEXT("intt")?TEXT("int"):Key.ToString();
    const double EnchantDelta=Effect(I,*EnchantKey)-(Published&&Published->Place==1?Effect(*Published,*EnchantKey):0.);
    return (double(P->Attributes.FindRef(Key))+P->EquipmentBonus(Key)+EnchantDelta+(Key==TEXT("str")&&(P->WeaponMastery(&I)==TEXT("swordMastery")||P->WeaponMastery(&I)==TEXT("oneHandedMastery"))?P->MasteryEffect(TEXT("heavyStrike")).Strength:0))*P->EffectiveAttributeMultiplier();
}
double UColdSteelEnhancementSystem::ProcessedDamage(const FColdSteelItem& I,double Base,double Attack,double MeleeDamageMultiplier,const UColdSteelStatusModel* Profile,bool bItemOnly)const
{
    // A mounted firearm has no wearer. Never fall back to the listen host's attributes.
    const auto* P=bItemOnly?nullptr:(Profile?Profile:GetGameInstance()->GetSubsystem<UColdSteelStatusModel>());
    if(bItemOnly)Attack=0.;
    const double Forge=ColdSteelForgeQuality::Multiplier(I)*ColdSteelAssemblyQuality::Multiplier(I);
    const auto* Gunsmith=GetGameInstance()->GetSubsystem<UGunsmithSystem>();
    const double MeleeMultiplier=ColdSteelInventory::IsMeleeWeapon(I)?
        (MeleeDamageMultiplier>=0?MeleeDamageMultiplier:(Gunsmith?(Gunsmith->IsTool(I.Definition)?Gunsmith->Calculate(I.Definition,Gunsmith->Installed(I)).Tool.Damage:Gunsmith->Calculate(I.Definition,Gunsmith->Installed(I)).Melee.Damage):1)):1;
    const double L=FMath::Clamp(ColdSteelInventory::Number(I,TEXT("enhanceLevel")),0.,double(MaxLevel(I)));
    if(const auto Formula=AttackFormula(I))
    {
        std::vector<CoreCombatFormula::WeaponTerm> Terms;
        for(const auto& V:Formula->GetArrayField(TEXT("attrs")))
        {
            const auto T=V->AsObject();const FName Key(*Str(T,TEXT("key")));
            Terms.push_back({P?AttackFormulaAttribute(I,Key,P):0.,Num(T,TEXT("base")),Num(T,TEXT("perEnhance"))});
        }
        const double FormulaBase=ColdSteelBow::AdjustFormulaBase(I,Num(Formula,TEXT("base")),Base);
        double Result=CoreCombatFormula::Weapon(FormulaBase,Num(Formula,TEXT("enhanceFlat")),L,Terms);
        // Keep current gunsmith part ratios while replacing the obsolete native damage baseline.
        if(const auto* W=GetGameInstance()->GetSubsystem<UGunsmithSystem>()->Weapon(I.Definition))
            Result=CoreCombatFormula::Round(Result*Base/W->Base.Damage);
        // Blade damage scales the weapon formula before crafting, mastery and enchantment bonuses.
        // Apply maintenance once to the whole level-scaled item formula,
        // before mastery, bonus damage channels, skills and hit multipliers.
        Result=CoreCombatFormula::Round(Result*MeleeMultiplier*Forge)*ColdSteelMaintenance::Multiplier(I);
        Result=CoreCombatFormula::Round(Result*(1+CraftEffect(I,TEXT("damagePercent"))));
        if(P)Result=P->AdditionalWeaponDamage(I,Result);
        if(P&&ColdSteelInventory::HasMeleeCategory(I))
            Result=CoreCombatFormula::Round(Result*FMath::Max(0.,1.+P->EquipmentBonus(TEXT("meleeDamagePercent"))));
        return CoreCombatFormula::Round(Result*(1+Effect(I,TEXT("damagePercent"))));
    }
    const double AttackScale=ColdSteelInventory::IsBow(I)?
        FMath::Max(0.,ColdSteelInventory::Number(I,TEXT("bow_damage_coefficient_scale"),1.5)):1.;
    double Result=(Base*MeleeMultiplier*(1+L*Increase)+Attack*AttackScale)*Forge*ColdSteelMaintenance::Multiplier(I);
    if(P&&(ColdSteelInventory::IsBow(I)||ColdSteelSkills::IsMeleeMastery(P->WeaponMastery(&I))))
    {
        Result=CoreCombatFormula::Round(Result*(1+CraftEffect(I,TEXT("damagePercent"))));
        Result=P->AdditionalWeaponDamage(I,Result);
    }
    const double MeleeScale=P&&ColdSteelInventory::HasMeleeCategory(I)
        ?FMath::Max(0.,1.+P->EquipmentBonus(TEXT("meleeDamagePercent"))):1.;
    return Result*(1+FMath::Clamp(Effect(I,TEXT("damagePercent")),0.,10.))*MeleeScale;
}
double UColdSteelEnhancementSystem::Defense(const FColdSteelItem& I)const
{
    if(ColdSteelInventory::IsShield(I))
        if(const auto* Model=GetGameInstance()?GetGameInstance()->GetSubsystem<UColdSteelStatusModel>():nullptr)
            return ColdSteelShield::Evaluate(I,Model).PhysicalDefense;
    return ColdSteelShield::PhysicalDefense(I,MaxLevel(I));
}
/**
 * 装备魔法防御：与物理防御同一份 `defense` 块，读 `magicBase` / `magicPerEnhance` / `magicEnhanceCurve`。
 * 未声明这两项的装备返回 0，因此旧存档与其它套装行为不变；盾牌等自带 enhancement.maxLevel 时按自身上限封顶。
 */
double UColdSteelEnhancementSystem::MagicDefense(const FColdSteelItem& I)const
{
    if(ColdSteelInventory::IsShield(I))
        if(const auto* Model=GetGameInstance()?GetGameInstance()->GetSubsystem<UColdSteelStatusModel>():nullptr)
            return ColdSteelShield::Evaluate(I,Model).MagicDefense;
    return ColdSteelShield::MagicDefense(I,MaxLevel(I));
}
FString UColdSteelEnhancementSystem::Affix(const FColdSteelItem& I,const TCHAR* Slot)const
{
    const auto Entry=ReadObj(ReadObj(ColdSteelItemData::Read(I.Data),TEXT("_enchantData")),Slot);
    if(Str(Entry,TEXT("id"))==TEXT("sharp"))
        if(const auto* Rule=Scroll(TEXT("sharp")))return Rule->Name;
    return Str(Entry,TEXT("name"));
}
int64 UColdSteelEnhancementSystem::BackpackScrollCount(const FString& Definition)const
{
    int64 Count=0;
    for(const auto& Item:ColdSteelAuthority::Model(this)->Items())
        if((Item.Place==0||Item.Place==ColdSteelInventory::ColdSteelCompartment::Place)&&Item.Definition==Definition&&Item.Count>0)Count+=Item.Count;
    return Count;
}
bool UColdSteelEnhancementSystem::CanUseWarehouseScrolls(const AActor* Station)const
{
    const AActor* Ref=Station;
    if(!Ref)
    {
        if(const auto* P=ColdSteelAuthority::Model(this))Ref=P->RuntimePawn();
        if(!Ref)
            if(const auto* PC=Cast<AFPSGAMEPlayerController>(UGameplayStatics::GetPlayerController(this,0)))
                Ref=PC->GetEnhancementStation()?PC->GetEnhancementStation():static_cast<const AActor*>(PC->GetPawn());
    }
    const UWorld* World=Ref?Ref->GetWorld():GetWorld();
    if(!World||!Ref)return false;
    return UColdSteelCookingSystem::IsLocationInTownSupplyZone(World,Ref->GetActorLocation(),Ref);
}
int64 UColdSteelEnhancementSystem::ScrollCount(const FString& Definition,const AActor* Station)const
{
    if(CanUseWarehouseScrolls(Station))
        if(const auto* P=ColdSteelAuthority::Model(this))return P->CountMaterial(Definition);
    return BackpackScrollCount(Definition);
}
int64 UColdSteelEnhancementSystem::StoneCostForLevel(int32 TargetLevel)const
{
    const int64 LevelN=FMath::Max<int64>(1,int64(TargetLevel));
    return FMath::Max<int64>(1,StoneBase+StonePerLevel*LevelN);
}
FColdSteelEnhanceQuote UColdSteelEnhancementSystem::Quote(const FString& Id,const FString& ScrollId,const AActor* Station)const
{
    auto* P=ColdSteelAuthority::Model(this);FColdSteelEnhanceQuote Q;Q.ItemId=Id;Q.ScrollId=ScrollId;Q.Revision=P->Snapshot().Generation;
    Q.Reason=TEXT("请先将装备放入工作台");const auto* I=BenchItem();if(!I||I->InstanceId!=Id||!Supports(*I))return Q;
    Q.Before=*I;Q.After=*I;auto Data=Read(I->Data);if(!Data)return Q;
    auto Cost=[&](const FString& Def,int64 Need,bool BackpackOnly=false){Q.Costs.Add({Def,ColdSteelCurrency::IsCurrency(Def)?FString(TEXT("灵魂")):ColdSteelInventory::Text(P->CreateItem(Def),TEXT("name")),Need,BackpackOnly?BackpackScrollCount(Def):P->CountMaterial(Def),BackpackOnly});};
    if(ScrollId.IsEmpty())
    {
        const int32 Level=ColdSteelInventory::Number(*I,TEXT("enhanceLevel"));
        const int32 LevelLimit=MaxLevel(*I);
        if(LevelLimit==0){Q.Reason=TEXT("该装备仅支持附魔");return Q;}
        if(Level<0||Level>=LevelLimit){Q.Reason=TEXT("已达到强化上限");return Q;}
        const int32 TargetLevel=Level+1;
        int64 StoneNeed=StoneCostForLevel(TargetLevel);
        int64 SoulNeed=int64(FMath::FloorToDouble(BaseSouls*FMath::Pow(Growth,Level)));
        ColdSteelToolEnhance::CustomCostForLevel(*I,TargetLevel,StoneNeed,SoulNeed);
        Cost(TEXT("enhancement_stone"),StoneNeed);Cost(ColdSteelCurrency::Definition,SoulNeed);
        Data->SetNumberField(TEXT("enhanceLevel"),TargetLevel);
    }
    else
    {
        const auto* O=Scroll(ScrollId);if(!O||!CanEnchant(*I,*O)){Q.Reason=TEXT("卷轴与该装备不兼容");return Q;}
        auto Enchant=Obj(Data,TEXT("_enchantData"));if(!Enchant)Enchant=MakeShared<FJsonObject>();
        if(Str(Obj(Enchant,*O->Slot),TEXT("id"))==O->Id){Q.Reason=TEXT("已拥有相同词缀");return Q;}
        Cost(O->Item,1,!CanUseWarehouseScrolls(Station));Cost(TEXT("magic_dust"),O->Dust);
        auto AffixData=MakeShared<FJsonObject>();AffixData->SetStringField(TEXT("id"),O->Id);AffixData->SetStringField(TEXT("name"),O->Name);AffixData->SetObjectField(TEXT("effects"),O->Effects);
        Enchant->SetObjectField(O->Slot,AffixData);Data->SetObjectField(TEXT("_enchantData"),Enchant);
        // Rebuild from the two surviving slots. Replacing a suffix removes its previous effects.
        auto Effects=MakeShared<FJsonObject>();
        for(const TCHAR* Slot:{TEXT("prefix"),TEXT("suffix")})if(auto A=Obj(Enchant,Slot)){
            const FString EntryId=Str(A,TEXT("id"));
            if(EntryId==TEXT("sharp"))
            {
                if(const auto* Current=Scroll(EntryId);Current&&Current->Effects)
                {
                    A->SetStringField(TEXT("name"),Current->Name);
                    A->SetObjectField(TEXT("effects"),Current->Effects);
                }
            }
            auto E=Obj(A,TEXT("effects"));if(!E)if(const auto* Existing=Scroll(EntryId))E=Existing->Effects;
            if(E)for(const auto& Pair:E->Values){const FString Key(*Pair.Key);if(Pair.Value->Type==EJson::Number){const bool Mul=Key==TEXT("attackIntervalMul")||Key==ColdSteelMaintenance::EffectKey;Effects->SetNumberField(Key,Mul?Num(Effects,*Key,1)*Pair.Value->AsNumber():Num(Effects,*Key)+Pair.Value->AsNumber());}else Effects->SetField(Key,Pair.Value);}
        }
        Data->SetObjectField(TEXT("_enchantEffects"),Effects);Data->SetBoolField(TEXT("_isEnchanted"),true);
    }
    Write(Q.After,Data);Q.Valid=true;Q.Reason=TEXT("材料充足");
    for(const auto& C:Q.Costs)if(C.Have<C.Need){Q.Valid=false;Q.Reason=TEXT("材料不足：")+C.Name;break;}
    return Q;
}
bool UColdSteelEnhancementSystem::Apply(const FColdSteelEnhanceQuote& Expected,FString& Message)
{
    if(Pending()){Message=TEXT("操作正在处理，请等待服务器确认");return false;}
    auto* PC=Cast<AFPSGAMEPlayerController>(UGameplayStatics::GetPlayerController(this,0));
    if(!PC||!PC->IsEnhancementSessionValid())
    {Message=TEXT("请靠近有效的奥术工作台后操作");return false;}
    auto* P=ColdSteelAuthority::Model(this);
    if(!P||Expected.Revision!=P->Snapshot().Generation)
    {Message=TEXT("物品或材料已变化，请重新确认");return false;}
    if(GetWorld()->GetNetMode()!=NM_Standalone)
    {
        auto* PS=PC->GetPlayerState<AColdSteelPlayerState>();
        FColdSteelInventoryRequest R;R.Action=EColdSteelInventoryAction::Workstation;
        R.Mode=TEXT("enhancement.apply");R.Item=Expected.ItemId;
        R.Definition=FName(*Expected.ScrollId);R.Target=PC->GetEnhancementStation();
        R.Count=int64(ColdSteelInventory::Number(Expected.Before,TEXT("enhanceLevel")));
        bNetworkPending=true;LastNetworkMessage.Reset();
        const bool Sent=PS&&PS->RequestInventoryAction(R);
        if(!Sent)bNetworkPending=false;
        Message=!Sent?TEXT("背包正在同步，请稍后重试"):bNetworkPending?TEXT("已提交，等待服务器确认"):LastNetworkMessage;
        return Sent&&(bNetworkPending||bLastNetworkSuccess);
    }
    return ApplyAuthority(Expected,Message,PC->GetEnhancementStation());
}
bool UColdSteelEnhancementSystem::ApplyAuthority(const FColdSteelEnhanceQuote& Expected,FString& Message,const AActor* Station)
{
    if(!GetWorld()||GetWorld()->GetNetMode()==NM_Client){Message=TEXT("等待服务器确认");return false;}
    auto* P=ColdSteelAuthority::Model(this);
    if(Expected.Revision!=P->Snapshot().Generation){Message=TEXT("物品或材料已变化，请重新确认");return false;}
    P->SyncRuntime();const auto Q=Quote(Expected.ItemId,Expected.ScrollId,Station);if(!Q.Valid){Message=Q.Reason;return false;}
    auto Next=P->Snapshot();auto* I=&Next.EnhancementItem;if(I->InstanceId!=Q.ItemId)return false;
    // Only processing JSON changes: identity, cells, ammo, cooldown, attachments stay intact.
    I->Data=Q.After.Data;
    for(const auto& C:Q.Costs){if(ColdSteelCurrency::IsCurrency(C.Definition)){if(!ColdSteelCurrency::Debit(Next,C.Need)){Message=TEXT("灵魂不足");return false;}continue;}int64 Left=C.Need;for(int32 Place:{0,5,4}){if(C.BackpackOnly&&Place!=0&&Place!=ColdSteelInventory::ColdSteelCompartment::Place)continue;for(auto& M:Next.Items)if(M.Place==Place&&(Place!=4||M.Container.IsEmpty())&&M.Definition==C.Definition&&Left>0){const int64 Used=FMath::Min(Left,M.Count);M.Count-=Used;Left-=Used;}}if(Left){Message=TEXT("材料已变化");return false;}}
    Next.Items.RemoveAll([](const auto& V){return V.Count<=0;});
    if(!P->CommitEnhancementState(MoveTemp(Next))){Message=P->ResultMessage();return false;}Message=Q.ScrollId.IsEmpty()?TEXT("强化成功，已保存"):TEXT("附魔成功，已保存");return true;
}


bool UColdSteelEnhancementSystem::Pending() const
{
    const auto* P=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    return bNetworkPending&&P&&P->IsCampfireInventoryPending();
}
void UColdSteelEnhancementSystem::NetworkFinished(bool Success,const FString& Message)
{
    bNetworkPending=false;bLastNetworkSuccess=Success;LastNetworkMessage=Message;
    OnNetworkResult.Broadcast(Success,Message);
}


void UColdSteelEnhancementSystem::PreserveAuthoritative(TArray<FColdSteelItem>& Incoming,const TArray<FColdSteelItem>& Authority)
{
    TMap<FString,const FColdSteelItem*> ById;ById.Reserve(Authority.Num());
    for(const auto& Item:Authority)ById.Add(Item.InstanceId,&Item);
    for(auto& Item:Incoming)
    {
        const auto* Found=ById.Find(Item.InstanceId);if(!Found||Item.Definition!=(**Found).Definition)continue;
        const auto Before=ColdSteelItemData::Read((**Found).Data),After=ColdSteelItemData::Read(Item.Data);
        if(!Before||!After)continue;
        TSharedPtr<FJsonObject> Editable;
        for(const TCHAR* Key:{TEXT("enhanceLevel"),TEXT("_enchantData"),TEXT("_enchantEffects"),TEXT("_isEnchanted")})
        {
            const auto Trusted=Before->TryGetField(Key),Uploaded=After->TryGetField(Key);
            if((!Trusted&&!Uploaded)||(Trusted&&Uploaded&&FJsonValue::CompareEqual(*Trusted,*Uploaded)))continue;
            if(!Editable)Editable=Read(Item.Data);
            if(!Editable)break;
            if(Trusted)Editable->SetField(Key,Trusted);else Editable->RemoveField(Key);
        }
        if(Editable)Write(Item,Editable);
    }
}
