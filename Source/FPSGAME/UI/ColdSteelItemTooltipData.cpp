#include "ColdSteelItemTooltipData.h"
#include "../Weapons/WoodenTorchItem.h"
#include "ColdSteelConsumablePresentation.h"
#include "../Building/ForgingQuality.h"
#include "../Building/ForgingSystem.h"
#include "../Building/GunAssemblyQuality.h"
#include "ColdSteelFoodPresentation.h"
#include "../Items/FoodSpoilage.h"
#include "ColdSteelItemRarity.h"
#include "../Building/WoodworkingQuality.h"
#include "../Building/WoodworkingSystem.h"
#include "ColdSteelWeaponText.h"
#include "ColdSteelStaffModificationUI.h"
#include "../Combat/CombatItemFormula.h"
#include "ColdSteelStatusModel.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "ColdSteelEnhancementSystem.h"
#include "Engine/GameInstance.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/FullAutoTrigger.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Weapons/Kukri/KukriEnchantment.h"
#include "../Production/RuneboundHammerTuning.h"
#include "../Production/ThunderHammerTuning.h"
#include "../Production/WarhammerCombat.h"
#include "../Weapons/PojunGrip.h"
#include "../Weapons/ModularSwordVisual.h"
#include "../Weapons/WeaponStatEvaluation.h"
#include "../Weapons/Bow/BowStats.h"
#include "../Weapons/RuneSwordRhythm.h"
#include "../Weapons/RuneSwordThrustRhythm.h"
#include "../Weapons/RuneSwordCombatTuning.h"
#include "../Weapons/RuneSwordGuardTuning.h"
#include "../Weapons/ShieldStats.h"
#include "../Weapons/AzureDragonReach.h"
#include "../Production/ProductionToolStats.h"
#include "../Production/ProductionToolEnhance.h"
#include "../Production/ProductionResource.h"
#include "../Production/ProductionTreeHealth.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonSerializer.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "UObject/UnrealType.h"

#include "ColdSteelTooltipFormatPrivate.h"
#include "ColdSteelOneHandedGuardTooltip.h"
using namespace ColdSteelTooltipPrivate;
namespace DF = ColdSteelDetail::Fields;

namespace
{
FString Value(const TSharedPtr<FJsonValue>& V){if(!V)return TEXT("");if(V->Type==EJson::String)return V->AsString();if(V->Type==EJson::Number)return N(V->AsNumber());if(V->Type==EJson::Boolean)return V->AsBool()?TEXT("是"):TEXT("否");return TEXT("");}
void DamageRows(FColdSteelTooltipCard& C,const FWeaponDamageParts& D)
{
    Row(C,DF::Damage,N(D.Total()));
    Row(C,DF::BasePhysical,N(D.BasePhysical));
    if(D.AddedPhysical>0)Row(C,DF::AddedPhysical,N(D.AddedPhysical));
    if(D.AddedMagic>0)Row(C,DF::AddedMagic,N(D.AddedMagic));
}
void Section(FColdSteelTooltipCard& C,const FString& Label,FName Id=NAME_None){auto& R=C.Rows.Add_GetRef({Label,TEXT(""),0,true});R.FieldId=Id;}
// 附魔说明用整行宽行：标签折进内容前缘（标签：内容），文字从最左开始，尽量一行读完。
// 分类与槽位的英文键必须在目录值域内全部有中文名；新增 category／equipSlot
// 先在这里补映射，否则浮窗会把内部标识原样显示（浮窗标准第二节）。
FString Category(const FString& K){static const TMap<FString,FString> M={{TEXT("weapon_ranged"),TEXT("远程武器")},{TEXT("weapon_bow"),TEXT("远程武器")},{TEXT("weapon_melee"),TEXT("近战武器")},{TEXT("weapon_magic"),TEXT("魔法武器")},{TEXT("weapon_shield"),TEXT("盾牌")},{TEXT("magic_book"),TEXT("魔法书")},{TEXT("weapon"),TEXT("武器")},{TEXT("tool"),TEXT("生产工具")},{TEXT("armor"),TEXT("防具")},{TEXT("equipment"),TEXT("装备")},{TEXT("accessory"),TEXT("饰品")},{TEXT("consumable"),TEXT("消耗品")},{TEXT("material"),TEXT("材料")},{TEXT("ammo"),TEXT("弹药")},{TEXT("enhancement"),TEXT("强化道具")},{TEXT("tribute"),TEXT("贡品")},{TEXT("currency"),TEXT("货币")},{TEXT("gold"),TEXT("灵魂")}};const auto* V=M.Find(K);return V?*V:K;}
FString EquipSlotLabel(const FString& K){static const TMap<FString,FString> M={{TEXT("weapon"),TEXT("武器槽")},{TEXT("offhand"),TEXT("副手槽")},{TEXT("armor"),TEXT("防具槽")},{TEXT("helmet"),TEXT("头部槽")},{TEXT("gloves"),TEXT("手套槽")},{TEXT("pants"),TEXT("裤子槽")},{TEXT("boots"),TEXT("鞋靴槽")},{TEXT("backpack"),TEXT("背包装备槽")}};const auto* V=M.Find(K);return V?*V:K;}
void Delta(FColdSteelTooltipCard& C,const FString& Label,double V,const TCHAR* Unit,bool Lower=false)
{
    if(FMath::Abs(V)>.00001)
        Row(C,Label,Signed(V,FCString::Strcmp(Unit,TEXT("ms"))==0?TEXT(" ms"):Unit),(V>0)!=Lower?1:-1);
}
// 附魔只存攻击间隔倍率；玩家口径用射速倍率表达，1/3 与 2 倍都读得懂。
FString RateMultiplier(double IntervalMultiplier){return IntervalMultiplier>1.?FString::Printf(TEXT("1/%s"),*N(IntervalMultiplier)):N(1./IntervalMultiplier);}
J Reference(){static J Root;static bool Loaded=false;if(!Loaded){Loaded=true;FString Text;if(FFileHelper::LoadFileToString(Text,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/tooltip-reference.json"))))FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Root);}return Root;}
}

void RefreshColdSteelFoodTooltip(const FColdSteelItem& I,UColdSteelStatusModel* Model,FColdSteelTooltipContent& Out)
{
    if(Out.bTorchFuel)
    {
        const double Remaining=ColdSteelInventory::TorchFuelRemaining(I);
        const int32 Rate=Model?Model->TorchBurnRate(I):1;
        const int32 Seconds=FMath::CeilToInt(Remaining/Rate);
        Out.FoodProgress=ColdSteelFoodUI::Progress(Remaining,ColdSteelInventory::TorchFuelSeconds);
        for(auto& R:Out.Summary)if(R.Label==TEXT("剩余燃时"))
        {
            R.Value=FString::Printf(TEXT("%02d:%02d"),Seconds/60,Seconds%60);
            if(Rate>1)R.Value+=FString::Printf(TEXT("  ×%d"),Rate);
            break;
        }
        return;
    }
    if(Out.FoodLifetimeDays<=0)return;
    const double Remaining=Model?Model->FoodRemainingDays(I):Out.FoodLifetimeDays;
    Out.FoodProgress=ColdSteelFoodUI::Progress(Remaining,Out.FoodLifetimeDays);
    FString Value;int32 Tone=0;
    ColdSteelConsumable::FormatFreshness(Remaining,Out.FoodLifetimeDays,Value,Tone);
    const auto RefreshRows=[&](TArray<FColdSteelTooltipRow>& Rows)
    {
        for(auto& Row:Rows)if(!Row.bSection&&Row.Label==TEXT("新鲜度"))
        {Row.Value=Value;Row.Tone=Tone;}
    };
    RefreshRows(Out.Summary);
    for(auto& Card:Out.Cards)RefreshRows(Card.Rows);
}

FColdSteelTooltipContent BuildColdSteelItemTooltip(const FColdSteelItem& I,UColdSteelStatusModel* Model,UGunsmithSystem* G,const FString& Location)
{
    FColdSteelTooltipContent Out;TArray<FColdSteelTooltipRow> ForgeSummary;J O;
    O=CombatItemFormula::Read(I);if(!O)return Out;
    Out.Name=String(O,TEXT("name"),I.Definition);Out.Type=String(O,TEXT("type"),Category(String(O,TEXT("category"))));
    if(ColdSteelInventory::IsBow(I))Out.Type=String(O,TEXT("weaponTypeTag"),TEXT("弓"));
    else if(ColdSteelInventory::IsShield(I))Out.Type=String(O,TEXT("weaponTypeTag"),TEXT("盾牌"));
    else if(ColdSteelInventory::IsOneHandedMelee(I))Out.Type=String(O,TEXT("weaponTypeTag"),TEXT("单手近战"));
    Out.bEquipment=ColdSteelItemRarity::IsEquipment(*O);
    Out.Rarity=Out.bEquipment?FString():String(O,TEXT("rarity"),TEXT("common"));Out.Level=Number(O,TEXT("level"));Out.Icon=ColdSteelInventory::Text(I,TEXT("ue_icon"));Out.Description=String(O,TEXT("desc"));
    const int32 Enhance=Number(O,TEXT("enhanceLevel"));if(Enhance>0)Out.Enhancement=FString::Printf(TEXT("已强化 +%d"),Enhance);
    // 采集工具的「强化」是外观档位（独立字段 tool_enhance_level），与武器「已强化 +N」
    // 同一位置口径但不同措辞：这里写档位与材质名，不进武器的数值语义。铁铲无目录等级。
    // 只有斧／镐认这个字段（IsEquippedProductionTool），其余物品不显示这一行。
    if(ColdSteelInventory::IsEquippedProductionTool(I))
    {
        const int32 ToolLevel=ColdSteelToolEnhance::Level(I);
        const FString MaterialName=ColdSteelToolEnhance::LevelName(ToolLevel);
        Out.Enhancement=FString::Printf(TEXT("强化 Lv.%d"),ToolLevel)+(MaterialName.IsEmpty()?FString():TEXT(" · ")+MaterialName);
    }
    else if(Out.bEquipment) Out.EnhancementLevel=Enhance;

    const double InnateInt=Number(O,TEXT("innate_erosion_intelligence")),InnateWis=Number(O,TEXT("innate_erosion_wisdom"));
    if(InnateInt>0||InnateWis>0)
    {
        auto& C=Out.Cards.AddDefaulted_GetRef();C.Title=TEXT("武器自带效果 · 侵蚀");C.MinimumWidth=460;
        Note(C,TEXT(""),TEXT("近战命中附加魔法伤害，受智力和精神影响。"));
    }

    ForgeSummary=ColdSteelTooltipPrivate::AppendCraftQuality(I,Model,O,Out);
    const J Enchant=Object(O,TEXT("_enchantData"));const J EE=Object(O,TEXT("_enchantEffects"));
    if(Enchant&&(Object(Enchant,TEXT("prefix"))||Object(Enchant,TEXT("suffix")))){
        auto& C=Out.Cards.AddDefaulted_GetRef();C.Role=FColdSteelTooltipCard::ERole::Enchantment;C.Title=TEXT("附魔效果");C.MinimumWidth=300;
        FString Name=String(Object(Enchant,TEXT("prefix")),TEXT("name"));
        const FString Suffix=String(Object(Enchant,TEXT("suffix")),TEXT("name"));if(!Suffix.IsEmpty()){if(!Name.IsEmpty())Name+=TEXT(" · ");Name+=Suffix;}
        Row(C,DF::Affix,Name);
        if(EE){Delta(C,TEXT("伤害"),Number(EE,TEXT("damagePercent"))*100,TEXT("%"));
            Delta(C,TEXT("物理伤害"),Number(EE,TEXT("bloodWolfPhysicalBonus"))*100,TEXT("%"));
            Delta(C,TEXT("暴击率"),Number(EE,TEXT("frostHawkCriticalChanceAdd")),TEXT("%"));
            if(KukriEnchantment::Supports(I))
                for(const TCHAR* Id:{TEXT("bloodWolf"),TEXT("frostHawk")})
                {
                    bool Enabled=false;
                    if(!EE->TryGetBoolField(Id,Enabled)||!Enabled)continue;
                    const auto* Rules=Model?Model->GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>():nullptr;
                    if(const auto* Rule=Rules?Rules->Scroll(Id):nullptr)
                    {Section(C,Rule->Name);Note(C,TEXT("效果"),Rule->Description);}
                }
            if(EE->HasField(TEXT("attackIntervalMul")))Row(C,DF::AttackInterval,TEXT("×")+N(Number(EE,TEXT("attackIntervalMul"))),Number(EE,TEXT("attackIntervalMul"))<1?1:-1);
            Delta(C,TEXT("暴击率"),Number(EE,TEXT("critRate"))*100,TEXT("%"));Delta(C,TEXT("穿透目标"),Number(EE,TEXT("piercingBonus")),TEXT("个"));
            Delta(C,TEXT("力量"),Number(EE,TEXT("str")),TEXT("点"));
            Delta(C,TEXT("精神"),Number(EE,TEXT("wis")),TEXT("点"));
            bool Calm=false;EE->TryGetBoolField(TEXT("calmFirearm"),Calm);
            if(Calm)
            {
                Section(C,TEXT("沉着冷静"));
                Note(C,TEXT("每层"),TEXT("稳定 +")+N(Number(EE,TEXT("composureStabilityPerStack"))*100.)+TEXT("% · 后坐 −")+N(Number(EE,TEXT("composureRecoilReductionPerStack"))*100.)+TEXT("% · 上限 ")+N(Number(EE,TEXT("composureMaxStacks")))+TEXT(" 层"),1);
                Note(C,TEXT("规则"),TEXT("暴击 +1 层；")+N(Number(EE,TEXT("composureSeconds")))+TEXT(" 秒内再暴击加层刷新，到期清空"));
            }
            if(ColdSteelInventory::IsBow(I))
            {
                if(const double DrawBonus=Number(EE,TEXT("bowDrawSpeedBonus"));DrawBonus!=0.)
                    Note(C,TEXT("拉弓速度"),Signed(DrawBonus*100.,TEXT("%"))+TEXT(" · 与同类相加，耗时 ÷(1+总和)"),1);
            }
            else if(const double ChargeBonus=Number(EE,TEXT("heavyChargeSpeedBonus"));ChargeBonus!=0.)
                Note(C,TEXT("重击蓄力速度"),Signed(ChargeBonus*100.,TEXT("%"))+TEXT(" · 与改造件相加，蓄力 ÷(1+总和)"),1);
            bool Poison=false;if(EE->TryGetBoolField(TEXT("poisonOnHit"),Poison)&&Poison)Row(C,DF::Special,TEXT("攻击叠加中毒"),1);
            const double TurboStart=Number(EE,TEXT("turboRampStartMul")),TurboPeak=Number(EE,TEXT("turboRampPeakMul")),TurboSeconds=Number(EE,TEXT("turboRampSeconds"));
            if(TurboStart>0.&&TurboPeak>0.&&TurboSeconds>0.)
                Note(C,TEXT("射速倍率"),RateMultiplier(TurboStart)+TEXT(" → ")+RateMultiplier(TurboPeak)+TEXT(" 倍 · ")+N(TurboSeconds)+TEXT(" 秒加速，停火复位"),1);
            bool ConvergenceShot=false;EE->TryGetBoolField(TEXT("convergenceShot"),ConvergenceShot);
            bool Cowboy=false;EE->TryGetBoolField(TEXT("cowboyReload"),Cowboy);
            bool BigBlind=false;EE->TryGetBoolField(TEXT("bigBlind"),BigBlind);
            bool AzureDragon=false;EE->TryGetBoolField(TEXT("azureDragonClaw"),AzureDragon);
            if(AzureDragon)
            {
                const auto* DragonRules=Model?Model->GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>():nullptr;
                const double Required=FMath::Max(1.,DragonRules?DragonRules->Effect(I,TEXT("azureDragonHitsToSummon"),9.):9.);
                const double ActiveSeconds=DragonRules?DragonRules->Effect(I,TEXT("azureDragonActiveSeconds"),30.):30.;
                Section(C,TEXT("苍龙"));
                Note(C,TEXT("蓄能"),FString::Printf(TEXT("命中 %.0f 次积满 → 激活 %.0f 秒 · 同一挥击只充 1 次"),Required,ActiveSeconds),1);
                Note(C,TEXT("伤害"),FString::Printf(TEXT("物理 ×%g · 另结算物攻 %g%% 魔法伤害（独立魔防）"),Number(EE,TEXT("azureDragonPhysicalMultiplier"),2.),Number(EE,TEXT("azureDragonMagicAttackScale"),1.)*100.),1);
                Note(C,TEXT("范围"),FString::Printf(TEXT("斩击·重击·上挑延伸至龙爪尖 ~%.1f 米，保留墙体遮挡"),AzureDragonReach::ClawReachCM/100.));
                Note(C,TEXT("加距"),FString::Printf(TEXT("突刺·冲刺·旋风·快速近战距离 +%g%%"),(Number(EE,TEXT("azureDragonReachMultiplier"),1.5)-1.)*100.),1);
                Note(C,TEXT("规则"),TEXT("停攻保留；换武器·移除附魔·死亡清空"));
                Note(C,TEXT("激活期"),TEXT("能量条随剩余时间燃烧，不再蓄能或刷新"));
            }
            bool Dealer=false;EE->TryGetBoolField(TEXT("dealerPoker"),Dealer);
            if(Dealer)
            {
                Section(C,TEXT("庄家牌局"));
                Note(C,TEXT("抽牌"),TEXT("每轮 2 底牌；左轮命中抽一张公共牌，同手不重复"));
                Note(C,TEXT("结算"),TEXT("第 5 次命中取 7 张最佳结算并开新一手；暴击优先凑同花顺"));
                Note(C,TEXT("牌型"),FString::Printf(TEXT("高×%g · 对×%g · 两对×%g · 三条×%g · 顺×%g · 花×%g · 葫×%g · 四×%g · 花顺×%g"),
                    Number(EE,TEXT("dealerHighCard")),Number(EE,TEXT("dealerPair")),Number(EE,TEXT("dealerTwoPair")),Number(EE,TEXT("dealerThree")),
                    Number(EE,TEXT("dealerStraight")),Number(EE,TEXT("dealerFlush")),Number(EE,TEXT("dealerFullHouse")),Number(EE,TEXT("dealerFour")),Number(EE,TEXT("dealerStraightFlush"))),1);
            }
            if(BigBlind)
            {
                Section(C,TEXT("大盲注"));
                Note(C,TEXT("每层暴伤"),TEXT("+")+N(Number(EE,TEXT("wagerCriticalBonusPerStack")))+TEXT(" · 上限 ")+N(Number(EE,TEXT("wagerMaxStacks")))+TEXT(" 层"),1);
                Note(C,TEXT("规则"),TEXT("命中 +1 层，暴击新增计入该击；仅本枪暴击消耗全层"));
                Note(C,TEXT("持续"),N(Number(EE,TEXT("wagerSeconds")))+TEXT(" 秒 · 命中刷新到期清空；枪口脉冲金光"));
            }
            bool Berserk=false;EE->TryGetBoolField(TEXT("berserkMelee"),Berserk);
            const double BerserkSpeed=Number(EE,TEXT("berserkSpeedPerStack")),BerserkPeriod=Number(EE,TEXT("berserkDecaySeconds"));
            const int32 BerserkLimit=int32(Number(EE,TEXT("berserkMaxStacks")));
            if(Berserk&&BerserkSpeed>0.&&BerserkPeriod>0.&&BerserkLimit>0)
            {
                Section(C,TEXT("狂暴"));
                Note(C,TEXT("每层攻速"),TEXT("+")+N(BerserkSpeed*100.)+TEXT("% · 上限 ")+FString::FromInt(BerserkLimit)+TEXT(" 层（+")+N(BerserkSpeed*BerserkLimit*100.)+TEXT("%）"),1);
                Note(C,TEXT("规则"),TEXT("命中 +1 层（普攻·快近·旋风·特殊攻击均计）；每 ")+N(BerserkPeriod)+TEXT(" 秒 −1 层，命中不刷新"));
            }
            if(Cowboy)
            {
                Section(C,TEXT("牛仔补弹"));
                Note(C,TEXT("滑铲"),TEXT("0.25 秒后瞬间补满本枪弹匣，扣弹药袋对应弹药"),1);
                Note(C,TEXT("规则"),TEXT("每次滑铲仅一次；无弹药或满弹匣不触发；双持仅附魔枪生效；仅声效无动画"));
            }
            bool RiftSlash=false;EE->TryGetBoolField(TEXT("riftSlash"),RiftSlash);
            if(RiftSlash)
            {
                Section(C,TEXT("裂空剑气"));
                Note(C,TEXT("剑气"),TEXT("蓄满重击挥出弧形剑气 · 射程 ")+N(Number(EE,TEXT("riftSlashRangeM")))+TEXT(" 米"),1);
                Note(C,TEXT("伤害"),N(Number(EE,TEXT("riftSlashDamageScale"))*100.)+TEXT("% 本次重击，继承类型与穿透"),1);
                Note(C,TEXT("规则"),TEXT("穿透敌人各命中一次，遇墙消散；未蓄满不触发；不耗蓝不连锁"));
            }
            bool Shatter=false;EE->TryGetBoolField(TEXT("shatterBullet"),Shatter);
            bool Electrified=false;EE->TryGetBoolField(TEXT("electrifiedMelee"),Electrified);
            const double ElectricRadius=Number(EE,TEXT("electrifiedRadiusM"));
            const int32 ElectricFloor=int32(Number(EE,TEXT("electrifiedMinLevel")));
            if(Electrified&&ElectricRadius>0.&&ElectricFloor>0)
            {
                const int32 Level=FMath::Max(ElectricFloor,Model?Model->LightningProgress().Level:0);
                Section(C,TEXT("雷电"));
                Note(C,TEXT("放电"),TEXT("命中 25% · 击杀 100% → ")+N(ElectricRadius)+TEXT(" 米内随机敌人"),1);
                Note(C,TEXT("连锁"),TEXT("闪电击杀对 ")+N(ElectricRadius)+TEXT(" 米内全敌，可继续连锁"));
                if(Model){const auto Spell=Model->LightningStats(Level);
                    Note(C,TEXT("伤害"),N(Spell.Damage)+TEXT(" · 逐跳衰减 ")+N(Spell.ChainDecay*100.)+TEXT("% · Lv.")+FString::FromInt(Level),1);}
                else Note(C,TEXT("闪电等级"),TEXT("Lv.")+FString::FromInt(Level));
                Note(C,TEXT("规则"),TEXT("同轮不重复命中；受墙遮挡；不耗蓝不占冷却；刃部环绕紫电"));
            }
            const double ShatterRadius=Number(EE,TEXT("shatterRadiusM")),ShatterScale=Number(EE,TEXT("shatterDamageScale"));
            if(Shatter&&ShatterRadius>0.&&ShatterScale>0.)
            {
                Section(C,TEXT("碎裂弹"));
                Note(C,TEXT("弹射"),N(ShatterRadius)+TEXT(" 米内随机敌人 · 击杀时全敌各一颗"),1);
                Note(C,TEXT("规则"),N(ShatterScale*100.)+TEXT("% 原命中伤害，继承类型与暴击；仅一次不连锁；受墙遮挡"));
            }
            const double ConvergenceScale=Number(EE,TEXT("convergenceDamageScale"));
            if(ConvergenceShot&&ConvergenceScale>0.)
                Note(C,TEXT("聚合射击"),TEXT("一次打空弹匣，按消耗发数合计的 ")+N(ConvergenceScale*100.)+TEXT("% 结算，类型沿用"),1);}
    }
    const auto* Weapon=G?G->Weapon(I.Definition):nullptr;const FGunsmithParts Parts=G&&G->ModifiableWeapon(I.Definition)?G->Installed(I):FGunsmithParts();
    bool Installed=false;for(const auto& P:Parts)if(G->Option(I.Definition,P.Key,P.Value))Installed=true;
    const J Craft=Object(O,TEXT("_craftData")),CE=Object(O,TEXT("_craftEffects"));
    const bool bStaffFactoryFx=G&&G->IsStaff(I.Definition)&&CE&&!CE->Values.IsEmpty();
    if(Installed||(Craft&&!Craft->Values.IsEmpty())||bStaffFactoryFx){
        auto& C=Out.Cards.AddDefaulted_GetRef();C.Role=FColdSteelTooltipCard::ERole::Modification;C.Title=TEXT("改造项目");C.MinimumWidth=600;
        if(Installed||bStaffFactoryFx){for(const auto& Slot:G->Slots(I.Definition)){
            const FString* Id=Parts.Find(Slot);
            const FGunsmithOption* P=Id?G->Option(I.Definition,Slot,*Id):nullptr;
            const bool bUsingFactory=(!P&&G->IsStaff(I.Definition));
            if(bUsingFactory){
                P=G->Option(I.Definition,Slot,TEXT("false"));
                if(!P||(P->Effects.IsEmpty()&&P->SpecialEffects.IsEmpty()))P=nullptr;
            }
            if(!P)continue;
                Section(C,P->Name);
                if(G->IsStaff(I.Definition))
                {
                    if(bUsingFactory)
                    {
                        for(const auto& E:P->Effects)
                        {
                            if(E.Key.IsEmpty())continue;
                            Row(C,TEXT(""),E.Key,E.Value);
                            C.Rows.Last().bInlineStatModifier=true;
                        }
                    }
                    else
                    {
                        const auto Part=ColdSteelStaffUI::Part(Slot,*Id);
                        const auto Effects=Object(Part,TEXT("effects"));
                        for(const auto& Field:ColdSteelStaffUI::Fields)
                            Delta(C,Field.Label,Number(Effects,Field.Key)*Field.Scale,Field.Unit,Field.bLowerBetter);
                    }
                    for(const auto& Effect:P->SpecialEffects)
                    {
                        FString Title,Body;
                        if(Effect.Split(TEXT("｜"),&Title,&Body)){Section(C,Title);Note(C,TEXT(""),Body);}
                        else Note(C,TEXT(""),Effect);
                    }
                }
                else if(P->Effects.IsEmpty())
                {
                    if(P->SpecialEffects.IsEmpty()||(!ColdSteelInventory::IsTwoHandedSword(I)&&!ColdSteelInventory::IsTwoHandedBlunt(I)))
                        Row(C,TEXT(""),P->Description);
                }
                else for(const auto& E:P->Effects)
                {
                    if(E.Key.IsEmpty())continue;
                    Row(C,TEXT(""),E.Key,E.Value);
                    C.Rows.Last().bInlineStatModifier=true;
                }
                if(!G->IsStaff(I.Definition))for(const auto& Effect:P->SpecialEffects)
                {
                    FString Title,Body;
                    if(Effect.Split(TEXT("｜"),&Title,&Body)){Section(C,Title);Note(C,TEXT(""),Body);}
                    else Note(C,TEXT(""),Effect);
                }
                C.Rows.Last().bDashedAfter=true;}
            const auto S=G->CalculateItem(I,Parts),B=G->CalculateItem(I,{});Section(C,TEXT("合计改造数值"),TEXT("section:mod_total"));
            if(G->IsStaff(I.Definition))
            {
                const auto Resolved=ColdSteelStaff::Resolve(I,&Parts);
                const auto Effects=Object(CombatItemFormula::Read(Resolved),TEXT("_craftEffects"));
                for(const auto& Field:ColdSteelStaffUI::Fields)
                    Delta(C,Field.Label,Number(Effects,Field.Key)*Field.Scale,Field.Unit,Field.bLowerBetter);
                Row(C,TEXT("杖冠"),ColdSteelStaffUI::Crown(Parts).Text);
            }
            else if(G->IsTool(I.Definition))
            {
                // 行名与 tool-gunsmith.json 的 effects 措辞一致；采集与自卫分两段列出。
                Delta(C,ColdSteelWeaponText::HarvestYieldMultiplier,(S.Tool.HarvestYield-1)*100,TEXT("%"));
                Delta(C,TEXT("采集伤害"),(ProductionTreeHealth::HitCountDamageMultiplier(S.Tool.HarvestHitsAdd)-1)*100,TEXT("%"));
                Delta(C,TEXT("采集距离"),(S.Tool.HarvestReach-1)*100,TEXT("%"));
                Delta(C,ColdSteelWeaponText::HarvestRadius,S.Tool.HarvestRadiusAddCM,TEXT(" cm"));
                Delta(C,TEXT("额外产出几率"),S.Tool.BonusHarvestChance*100,TEXT("%"));
                Delta(C,ColdSteelWeaponText::BaseDamageModifier,(S.Tool.Damage-1)*100,TEXT("%"));
                Delta(C,ColdSteelWeaponText::AttackSpeed,(S.Tool.AttackSpeed-1)*100,TEXT("%"));
                Delta(C,ColdSteelWeaponText::StaminaCost,(S.Tool.Stamina-1)*100,TEXT("%"),true);
                Delta(C,ColdSteelWeaponText::AttackDistance,(S.Tool.CombatReach-1)*100,TEXT("%"));
                Delta(C,ColdSteelWeaponText::ToughnessMultiplier,(S.Tool.ToughnessDamage-1)*100,TEXT("%"));
                Delta(C,TEXT("暴击率"),S.Tool.CriticalChanceAdd,TEXT("%"));
            }
            else if(G->IsShield(I.Definition))
            {
                Delta(C,TEXT("物理防御"),(S.Shield.PhysicalDefense-1)*100,TEXT("%"));
                Delta(C,TEXT("物理防御值"),S.Shield.PhysicalDefenseAdd,TEXT(""));
                Delta(C,TEXT("魔法防御"),(S.Shield.MagicDefense-1)*100,TEXT("%"));
                Delta(C,TEXT("魔法防御值"),S.Shield.MagicDefenseAdd,TEXT(""));
                Delta(C,ColdSteelWeaponText::ShieldGuardStamina,(S.Shield.GuardStamina-1)*100,TEXT("%"),true);
                Delta(C,ColdSteelWeaponText::ShieldParryWindow,(S.Shield.ParryWindow-1)*100,TEXT("%"));
                Delta(C,TEXT("弹反眩晕时间"),(S.Shield.ParryStun-1)*100,TEXT("%"));
                Delta(C,TEXT("防御时伤害减免"),S.Shield.BlockReductionAdd*100,TEXT("%"));
                Delta(C,TEXT("远程伤害减免"),S.Shield.RangedDamageReduction*100,TEXT("%"));
                Delta(C,TEXT("物理伤害减免"),S.Shield.PhysicalDamageReduction*100,TEXT("%"));
                Delta(C,TEXT("魔法伤害减免"),S.Shield.MagicDamageReduction*100,TEXT("%"));
                Delta(C,TEXT("防御远程攻击时体力消耗"),(S.Shield.GuardRangedStamina-1)*100,TEXT("%"),true);
                Delta(C,TEXT("防御魔法攻击时体力消耗"),(S.Shield.GuardMagicStamina-1)*100,TEXT("%"),true);
                Delta(C,TEXT("防御时移动速度"),(S.Shield.GuardMoveSpeed-1)*100,TEXT("%"));
                Delta(C,TEXT("举盾与收盾速度"),(S.Shield.GuardRaiseSpeed-1)*100,TEXT("%"));
                Delta(C,TEXT("盾系武技伤害"),(S.Shield.SkillDamage-1)*100,TEXT("%"));
                Delta(C,TEXT("非飞盾盾系武技伤害"),(S.Shield.NonThrowSkillDamage-1)*100,TEXT("%"));
                Delta(C,TEXT("防御时返还近战伤害"),S.Shield.GuardMeleeReflectRatio*100,TEXT("%"));
                Delta(C,TEXT("所有动作体力消耗"),(S.Shield.ActionStamina-1)*100,TEXT("%"),true);
                Delta(C,TEXT("所有武技冷却时间"),(S.Shield.MartialCooldown-1)*100,TEXT("%"),true);
                Delta(C,TEXT("盾牌猛击伤害"),(S.Shield.SlamDamage-1)*100,TEXT("%"));
                Delta(C,TEXT("复仇飞盾伤害"),(S.Shield.ThrowDamage-1)*100,TEXT("%"));
                if(S.Shield.ThrowBleedChance>0.&&S.Shield.ThrowBleedStacks>0)
                {
                    Row(C,TEXT("飞盾流血"),FString::Printf(TEXT("%.0f%% 几率施加 %d 层 · %.0f s"),
                        S.Shield.ThrowBleedChance*100.,S.Shield.ThrowBleedStacks,S.Shield.ThrowBleedSeconds>0.?S.Shield.ThrowBleedSeconds:5.),1);
                    C.Rows.Last().bInlineStatModifier=true;
                }
                if(S.Shield.SlamBleedChance>0.&&S.Shield.SlamBleedStacks>0)
                {
                    Row(C,TEXT("猛击流血"),FString::Printf(TEXT("%.0f%% 几率施加 %d 层 · %.0f s"),
                        S.Shield.SlamBleedChance*100.,S.Shield.SlamBleedStacks,S.Shield.SlamBleedSeconds>0.?S.Shield.SlamBleedSeconds:5.),1);
                    C.Rows.Last().bInlineStatModifier=true;
                }
                if(S.Shield.BashBleedChance>0.&&S.Shield.BashBleedStacks>0)
                {
                    Row(C,TEXT("盾击流血"),FString::Printf(TEXT("%.0f%% 几率施加 %d 层 · %.0f s"),
                        S.Shield.BashBleedChance*100.,S.Shield.BashBleedStacks,S.Shield.BashBleedSeconds>0.?S.Shield.BashBleedSeconds:5.),1);
                    C.Rows.Last().bInlineStatModifier=true;
                }
                Delta(C,TEXT("盾击击退"),(S.Shield.BashKnockback-1)*100,TEXT("%"));
                Delta(C,TEXT("盾系武技冷却时间"),(S.Shield.SkillCooldown-1)*100,TEXT("%"),true);
                Delta(C,TEXT("复仇飞盾冷却时间"),(S.Shield.ShieldThrowCooldown-1)*100,TEXT("%"),true);
                Delta(C,TEXT("主手持枪后坐力"),(S.Shield.FirearmRecoil-1)*100,TEXT("%"),true);
                Delta(C,TEXT("主手持枪稳定性"),S.Shield.FirearmStabilityBonus*100,TEXT("%"));
                Delta(C,TEXT("主手持枪换弹速度"),(S.Shield.FirearmReloadSpeed-1)*100,TEXT("%"));
            }
            else if(G->IsBow(I.Definition))
            {
                Delta(C,ColdSteelWeaponText::BaseDamageModifier,(S.Bow.Damage-1)*100,TEXT("%"));
                Delta(C,ColdSteelWeaponText::TotalDamage,(S.Bow.ShotDamage-1)*100,TEXT("%"));
                Delta(C,TEXT("物理伤害"),(S.Bow.PhysicalDamage-1)*100,TEXT("%"));
                Delta(C,ColdSteelWeaponText::EffectiveRange,(S.Bow.Range-1)*100,TEXT("%"));
                Delta(C,ColdSteelWeaponText::CriticalBonus,S.Bow.CriticalDamageBonus*100,TEXT("%"));
                Delta(C,TEXT("拉弓速度"),S.Bow.DrawSpeedBonus*100,TEXT("%"));
                Delta(C,ColdSteelWeaponText::RhythmWindow,S.Bow.RhythmWindowBonus*100,TEXT("%"));
                Delta(C,ColdSteelWeaponText::DrawTime,(S.Bow.Draw-1)*100,TEXT("%"),true);
                Delta(C,ColdSteelWeaponText::NockTime,(S.Bow.Nock-1)*100,TEXT("%"),true);
                Delta(C,TEXT("玩家魔法伤害"),(S.Bow.MagicDamage-1)*100,TEXT("%"));
                Delta(C,TEXT("玩家魔法消耗"),(S.Bow.ManaCost-1)*100,TEXT("%"),true);
                Delta(C,ColdSteelWeaponText::ProjectileSpeed,(S.Bow.Speed-1)*100,TEXT("%"));
                Delta(C,ColdSteelWeaponText::StaminaCost,(S.Bow.Stamina-1)*100,TEXT("%"),true);
                Delta(C,ColdSteelWeaponText::BowChargeStamina,(S.Bow.ChargeStamina-1)*100,TEXT("%"),true);
                Delta(C,ColdSteelWeaponText::Sway,(S.Bow.Sway-1)*100,TEXT("%"),true);
                Delta(C,ColdSteelWeaponText::HipSpreadMultiplier,(S.Bow.Spread-1)*100,TEXT("%"),true);
                Delta(C,ColdSteelWeaponText::ADS,(S.Bow.ADS-1)*100,TEXT("%"),true);
            }
            else if(G->IsMelee(I.Definition))
            {
                Delta(C,TEXT("暴击率"),S.Melee.CriticalChanceAdd+S.Melee.MeleeCriticalChanceAdd,TEXT("%"));
                Delta(C,TEXT("暴击伤害"),S.Melee.MeleeCriticalDamageBonus*100.,TEXT("%"));
                Delta(C,TEXT("物理伤害"),(S.Melee.PhysicalDamage-1)*100,TEXT("%"));
                Delta(C,TEXT("物理攻击力"),S.Melee.PhysicalAttackAdd,TEXT(""));
                Delta(C,ColdSteelWeaponText::BaseDamageModifier,(S.Melee.Damage-1)*100,TEXT("%"));
                Delta(C,TEXT("全部近战攻击伤害"),(S.Melee.AllAttackDamage-1)*100,TEXT("%"));
                Delta(C,TEXT("所有技能冷却"),(S.Melee.SkillCooldown-1)*100,TEXT("%"),true);
                Delta(C,TEXT("武技冷却时间"),(S.Melee.MartialCooldown-1)*100,TEXT("%"),true);
                Delta(C,TEXT("魔法技能冷却时间"),(S.Melee.MagicCooldown-1)*100,TEXT("%"),true);
                Delta(C,TEXT("魔法伤害"),(S.Melee.MagicDamage-1)*100,TEXT("%"));
                Delta(C,ColdSteelWeaponText::MagicCostMultiplier,(S.Melee.MagicCost-1)*100,TEXT("%"),true);
                Delta(C,TEXT("重击蓄力速度"),S.Melee.HeavyChargeSpeedBonus*100.,TEXT("%"));
                Delta(C,TEXT("攻击造成击退"),(S.Melee.Knockback-1)*100,TEXT("%"));
                Delta(C,TEXT("快速近战击退距离"),(S.Melee.QuickCombatKnockback-1)*100,TEXT("%"));
                Delta(C,TEXT("快速近战韧性伤害"),(S.Melee.QuickCombatToughness-1)*100,TEXT("%"));
                if(S.Melee.QuickCombatBleedChance>0)Row(C,ColdSteelWeaponText::QuickCombatBleed,N(S.Melee.QuickCombatBleedChance*100)+TEXT("% 概率施加1层"),1);
                if(S.Melee.QuickCombatTigerRoarSeconds>0)
                {
                    Note(C,TEXT("虎啸"),TEXT("命中使冲击·利器·钝器韧性抵抗归零 · 承受韧性 +")+N(S.Melee.QuickCombatTigerRoarToughnessBonus*100)+TEXT("%"),1);
                    Note(C,TEXT("持续"),N(S.Melee.QuickCombatTigerRoarSeconds)+TEXT(" 秒 · 重复命中刷新，不叠加"));
                }
                if(S.Melee.bQuickCombatAOE)Row(C,ColdSteelWeaponText::QuickCombatHitMode,TEXT("范围多目标 · 判定范围不变"),1);
                if(S.Melee.QuickCombatPhysicalVulnerabilitySeconds>0)
                {
                    Note(C,TEXT("物理易伤"),TEXT("命中后目标受物理伤害 +")+N(S.Melee.QuickCombatPhysicalVulnerabilityBonus*100)+TEXT("%"),1);
                    Note(C,TEXT("持续"),N(S.Melee.QuickCombatPhysicalVulnerabilitySeconds)+TEXT(" 秒 · 重复命中刷新，不叠加"));
                }
                Delta(C,ColdSteelInventory::IsTwoHandedBlunt(I)?TEXT("战锤命中魔法易伤"):ColdSteelWeaponText::RuneVulnerability,S.Melee.RuneVulnerability*100,TEXT("%"));
                Delta(C,ColdSteelWeaponText::CooldownReducePerHit,S.Melee.CooldownReduceSecondsPerHit,TEXT(" s"));
                Delta(C,ColdSteelWeaponText::AttackSpeed,(S.Melee.AttackSpeed-1)*100,TEXT("%"));
                Delta(C,TEXT("精神"),(RuneboundHammer::AttributeMultiplier(I,TEXT("wis"))-1.)*100,TEXT("%"));
                Delta(C,TEXT("智力"),(RuneboundHammer::AttributeMultiplier(I,TEXT("intt"))-1.)*100,TEXT("%"));
                Delta(C,ColdSteelWeaponText::AttackDistance,(S.Melee.Range-1)*100,TEXT("%"));
                Delta(C,ColdSteelWeaponText::StaminaCost,(S.Melee.Stamina-1)*100,TEXT("%"),true);
                Delta(C,TEXT("造成硬直时间"),(S.Melee.HitReaction-1)*100,TEXT("%"));
                Delta(C,ColdSteelWeaponText::ToughnessMultiplier,(S.Melee.ToughnessDamage-1)*100,TEXT("%"));
                Delta(C,TEXT("物理防御穿透"),S.Melee.PhysicalArmorPenetration*100,TEXT("%"));
                Delta(C,TEXT("格挡减伤"),(S.Melee.BlockReduction-1)*100,TEXT("%"));
                Delta(C,TEXT("弹反判定时间"),(S.Melee.ParryWindow-1)*100,TEXT("%"));
                if(S.Melee.ClovenSeconds>0)
                {
                    Row(C,TEXT("成功弹反"),TEXT("承锋·瞬重斩 · ")+N(S.Melee.ClovenSeconds)+TEXT(" s"),1);
                    Delta(C,ColdSteelWeaponText::ClovenPhysicalDamage,(S.Melee.ClovenPhysical-1)*100,TEXT("%"));
                    Delta(C,ColdSteelWeaponText::ClovenToughnessDamage,(S.Melee.ClovenToughness-1)*100,TEXT("%"));
                }
            }
            else {
            Delta(C,TEXT("子弹伤害"),(S.FirearmShotDamageMultiplier-1.)*100.,TEXT("%"));
            Delta(C,TEXT("子弹物理伤害"),(S.FirearmPhysicalDamageMultiplier-1.)*100.,TEXT("%"));
            Delta(C,TEXT("物理攻击力"),(S.FirearmPhysicalAttackMultiplier-1.)*100.,TEXT("%"));
            Delta(C,TEXT("物理护甲穿透"),S.FirearmArmorPenetration*100.,TEXT("%"));
            Delta(C,ColdSteelWeaponText::CriticalBonus,S.FirearmCriticalDamageBonus*100.,TEXT("%"));
            Delta(C,ColdSteelWeaponText::BaseDamageModifier,S.Damage-B.Damage,TEXT(""));Delta(C,ColdSteelWeaponText::Capacity,S.Capacity-B.Capacity,TEXT("发"));
            Delta(C,ColdSteelWeaponText::ADS,(S.ADS-B.ADS)*1000,TEXT("ms"),true);Delta(C,TEXT("射击间隔"),(S.Interval-B.Interval)*1000,TEXT("ms"),true);
            Delta(C,ColdSteelWeaponText::EquipSpeedBonus,(S.EquipSpeedBonus-B.EquipSpeedBonus)*100.,TEXT("%"));
            Delta(C,ColdSteelWeaponText::Reload,(S.Reload-B.Reload)*1000,TEXT("ms"),true);Delta(C,ColdSteelWeaponText::EmptyReload,(S.EmptyReload-B.EmptyReload)*1000,TEXT("ms"),true);
            Delta(C,ColdSteelWeaponText::RecoilIndex,S.Recoil-B.Recoil,TEXT(""),true);Delta(C,ColdSteelWeaponText::Stability,S.Handling.Stability-B.Handling.Stability,TEXT(""));
            Delta(C,TEXT("枪械稳定性·回稳90%"),S.Handling.ADSRecoveryMilliseconds()-B.Handling.ADSRecoveryMilliseconds(),TEXT("ms"),true);
            if(B.Spread>0)Delta(C,TEXT("腰射散布"),(S.Spread/B.Spread-1)*100,TEXT("%"),true);
            Delta(C,TEXT("弹丸散布"),(G->PelletSpreadMultiplier(I.Definition,Parts)-1)*100,TEXT("%"),true);
            Delta(C,TEXT("射程"),S.Range-B.Range,TEXT("m"));Delta(C,ColdSteelWeaponText::ProjectileSpeed,S.Speed-B.Speed,TEXT("m/s"));}}
        if(Craft&&!(Installed&&G->IsStaff(I.Definition))){const auto Config=Object(Object(Reference(),TEXT("craft")),*I.Definition);const auto Options=Object(Config,TEXT("options"));
            for(const auto& P:Craft->Values){const TArray<TSharedPtr<FJsonValue>>* List=nullptr;if(!Options||!Options->TryGetArrayField(FString(*P.Key),List))continue;
                for(const auto& V:*List){const auto Option=V->AsObject();if(String(Option,TEXT("id"))==Value(P.Value)){Section(C,String(Option,TEXT("name")));Row(C,TEXT(""),String(Option,TEXT("desc")));C.Rows.Last().bDashedAfter=true;break;}}}}
        if(CE&&!CE->Values.IsEmpty()&&!(Installed&&G->IsStaff(I.Definition))){
            Section(C,TEXT("合计改造数值"),TEXT("section:mod_total"));
            struct FEffect{const TCHAR* Key;const TCHAR* Label;const TCHAR* Unit;double Scale;bool Lower;};
            const FEffect Effects[]={{TEXT("damagePercent"),TEXT("伤害"),TEXT("%"),100,false},{TEXT("piercingBonus"),TEXT("穿透目标"),TEXT("个"),1,false},{TEXT("critChancePercent"),TEXT("暴击率"),TEXT("%"),100,false},{TEXT("rangeDelta"),TEXT("攻击距离"),TEXT("px"),1,false},{TEXT("projectileSpeedPercent"),ColdSteelWeaponText::ProjectileSpeed,TEXT("%"),100,false},{TEXT("moveSpeedPercent"),TEXT("移速"),TEXT("%"),100,false},{TEXT("attackIntervalDelta"),ColdSteelWeaponText::AttackInterval,TEXT("ms"),1,true},{TEXT("magazineDelta"),ColdSteelWeaponText::Capacity,TEXT("发"),1,false},{TEXT("magazinePercent"),ColdSteelWeaponText::Capacity,TEXT("%"),100,false},{TEXT("reloadTimeDelta"),TEXT("换弹耗时"),TEXT("ms"),1,true},{TEXT("maxSpreadAngleDelta"),TEXT("最大散布"),TEXT("°"),1,true},{TEXT("defensePercent"),TEXT("防御"),TEXT("%"),100,false},{TEXT("staminaCostDelta"),ColdSteelWeaponText::StaminaCost,TEXT(""),1,true},{TEXT("knockbackDelta"),TEXT("击退距离"),TEXT("px"),1,false}};
            for(const auto& E:Effects)Delta(C,E.Label,Number(CE,E.Key)*E.Scale,E.Unit,E.Lower);
        }
    }
    auto& Main=Out.Cards.AddDefaulted_GetRef();Main.MinimumWidth=460;
    const TArray<TSharedPtr<FJsonValue>>* Stats=nullptr;
    FGunsmithStats S;if(Weapon){S=G->CalculateItem(I,Parts);ColdSteelWeaponStats::ApplyFirearmEquipmentHandling(S,Model,&I);}
    const bool bConsumable=ColdSteelConsumable::IsConsumable(O.Get());
    if(!bConsumable&&O->TryGetArrayField(TEXT("stats"),Stats))for(const auto& V:*Stats){const auto St=V->AsObject();const FString Label=String(St,TEXT("name"),String(St,TEXT("label")));FString Val=St->HasField(TEXT("value"))?Value(St->Values[TEXT("value")]):TEXT("");
        // 枪/剑/杖的攻防展示走下面的计算行，目录 stats 里的静态行（含转轮的
        // 弹巢容量）是创建时快照，会与实算的武器总伤害、装备魔攻重复或冲突。
        const bool bStaff=ColdSteelInventory::Text(I,TEXT("weaponType"))==TEXT("staff");
        if((Weapon||ColdSteelInventory::IsTwoHandedSword(I)||bStaff)&&Label==TEXT("物理攻击"))continue;
        if(bStaff&&Label==TEXT("魔法攻击"))continue;
        if(Weapon&&(Label==ColdSteelWeaponText::Capacity||Label==TEXT("弹巢容量")))continue;
        bool Positive=false;St->TryGetBoolField(TEXT("pos"),Positive);if(!Label.IsEmpty())Row(Main,Label,Val,Positive?1:0);}
    if(bConsumable)
    {
        // 食物／饮料／药水的数值与效果统一走 ColdSteelConsumable：简略浮窗读同一份行序。
        TArray<ColdSteelConsumable::FRow> ConsumableRows;
        ColdSteelConsumable::BuildDetailRows(I,Model,O.Get(),ConsumableRows);
        for(const auto& R:ConsumableRows)
        {
            if(R.bSection)Section(Main,R.Label);
            else if(R.Label.IsEmpty())Note(Main,TEXT(""),R.Value,R.Tone);
            else Row(Main,R.Label,R.Value,R.Tone);
        }
    }
    Section(Main,TEXT("物品信息"),TEXT("section:item_info"));Row(Main,DF::ItemType,Category(String(O,TEXT("category"))));
    const FString WeaponType=String(O,TEXT("weaponTypeTag"),String(O,TEXT("weaponType")));
    const FString WeaponTypeLabel=WeaponType==TEXT("spellbook")?TEXT("魔法书"):WeaponType==TEXT("shield")?TEXT("盾牌"):WeaponType;
    Row(Main,DF::WeaponType,WeaponTypeLabel);Row(Main,DF::EquipSlot,EquipSlotLabel(String(O,TEXT("equipSlot"))));
    if(ColdSteelInventory::IsShield(I))
        Note(Main,TEXT("握持"),TEXT("仅限副手槽 · 当前武器组激活时生效；主手装备双手武器时不可并用"));
    const J Defense=Object(O,TEXT("defense"));
    const bool HammerMotion=PojunGrip::UsesHammerMotion(I);
    if(!HammerMotion&&ColdSteelInventory::IsTwoHandedSword(I)){
        Section(Main,ColdSteelWeaponText::CombatParameters);AppendColdSteelTooltipAttackFormula(I,Model,Number(O,TEXT("melee_damage"),55),Main);
        const auto Melee=ColdSteelMelee::Evaluate(I,Model);
        const bool OverheadFinisher=ColdSteelModularSword::UsesOverheadFinisher(I);
        const bool RisingDragon=ColdSteelModularSword::UsesRisingDragonFinisher(I);
        DamageRows(Main,Melee.DamageParts);
        Row(Main,TEXT("快速近战伤害倍率"),N(Melee.QuickCombat.DamageMultiplier)+TEXT("×"));
        Row(Main,TEXT("快速近战伤害"),N(Melee.QuickCombat.Damage));
        Row(Main,TEXT("快速近战击退距离"),N(Melee.QuickCombat.KnockbackCM)+TEXT(" cm"));
        if(Melee.Modifiers.AllAttackKnockback!=1.)Note(Main,TEXT("全部攻击击退"),N(Melee.Modifiers.AllAttackKnockback)+TEXT("× · 含快速近战、旋风、冲刺斩"));
        if(Melee.Modifiers.AllAttackDamage!=1.)Note(Main,TEXT("全部近战伤害"),N(Melee.Modifiers.AllAttackDamage)+TEXT("× · 含属性、附加与快速近战"));
        Row(Main,TEXT("快速近战韧性伤害倍率"),N(Melee.QuickCombat.ToughnessMultiplier)+TEXT("×"));
        if(Melee.QuickCombat.BleedChance>0)Row(Main,TEXT("快速近战流血"),N(Melee.QuickCombat.BleedChance*100)+TEXT("% 概率施加1层"));
        Row(Main,TEXT("快速近战命中方式"),Melee.QuickCombat.bAreaHit?TEXT("范围多目标 · 判定范围不变"):TEXT("单目标"));
        Row(Main,TEXT("三连击第二段伤害"),N(Melee.ComboSecondDamage));
        Row(Main,TEXT("三连击第三段伤害"),N(Melee.ComboThirdDamage));
        if(!FMath::IsNearlyEqual(Melee.Modifiers.ComboThirdToughness,1.))Row(Main,RisingDragon?TEXT("第三段升龙韧性伤害倍率"):OverheadFinisher?TEXT("第三段竖劈韧性伤害倍率"):TEXT("第三段突刺韧性伤害倍率"),N(Melee.Modifiers.ThirdThrustToughnessMultiplier())+TEXT("×"));
        if(Melee.Modifiers.SkillCooldown!=1)Row(Main,TEXT("所有技能冷却倍率"),N(Melee.Modifiers.SkillCooldown)+TEXT("×"));
        if(Melee.Modifiers.MartialCooldown!=1)Row(Main,TEXT("武技冷却倍率"),N(Melee.Modifiers.MartialCooldown)+TEXT("×"));
        if(Melee.Modifiers.MagicCooldown!=1)Row(Main,TEXT("魔法技能冷却倍率"),N(Melee.Modifiers.MagicCooldown)+TEXT("×"));
        if(Melee.Modifiers.MagicDamage!=1)Row(Main,TEXT("魔法伤害倍率"),N(Melee.Modifiers.MagicDamage)+TEXT("×"));
        if(Melee.Modifiers.CooldownReduceSecondsPerHit>0)Row(Main,ColdSteelWeaponText::CooldownReducePerHit,N(.5f+Melee.Modifiers.CooldownReduceSecondsPerHit)+TEXT(" s / 挥"));
        if(Melee.Modifiers.RuneVulnerability>0)Row(Main,ColdSteelWeaponText::RuneVulnerability,N(Melee.Modifiers.RuneVulnerability*100)+TEXT("% · ")+N(Melee.Modifiers.RuneVulnerabilitySeconds)+TEXT(" s"));
        Row(Main,DF::AttackInterval,N(FMath::RoundToInt(Melee.AttackSeconds*1000))+DF::AttackInterval.Unit);
        Row(Main,TEXT("重击蓄力速度加成"),N(Melee.HeavyChargeSpeedBonus*100.)+TEXT("%"));
        Row(Main,TEXT("重击蓄力时间"),N(Melee.HeavyChargeSeconds)+TEXT(" s"));
        Row(Main,RisingDragon?TEXT("升龙时间"):OverheadFinisher?TEXT("竖劈时间"):TEXT("突刺时间"),N(Melee.ThrustSeconds)+TEXT(" s"));
        if(OverheadFinisher)Row(Main,TEXT("第三段命中区域"),TEXT("前方矩形"));
        if(RisingDragon)Row(Main,TEXT("第三段效果"),TEXT("升龙 · 准备时间减半 · 强制击飞"));
        Row(Main,DF::AttackDistance,N(Melee.ThrustReach/100)+DF::AttackDistance.Unit);
        Row(Main,DF::SlashReach,N(Melee.SlashReach/100)+DF::SlashReach.Unit);
        Row(Main,ColdSteelWeaponText::StaminaCost,N(Melee.AttackStamina));
        Row(Main,TEXT("命中硬直时间倍率"),N(Melee.Modifiers.HitReaction)+TEXT("×"));
        if(!FMath::IsNearlyEqual(Melee.Modifiers.ToughnessDamage,1.))Row(Main,ColdSteelWeaponText::ToughnessMultiplier,N(Melee.Modifiers.ToughnessDamage)+TEXT("×"));
        if(Melee.Modifiers.PhysicalArmorPenetration>0)Row(Main,TEXT("改造物理防御穿透"),N(Melee.Modifiers.PhysicalArmorPenetration*100)+TEXT("%"));
        Row(Main,DF::BlockReduction,N(Melee.BlockReduction*100)+DF::BlockReduction.Unit);
        if(Melee.Modifiers.DamageTaken!=1)Row(Main,TEXT("所受伤害倍率（乘法叠加）"),N(Melee.Modifiers.DamageTaken)+TEXT("×"));
        if(Melee.Modifiers.DodgeStamina!=1)Row(Main,TEXT("闪避体力消耗倍率"),N(Melee.Modifiers.DodgeStamina)+TEXT("×"));
        if(Melee.Modifiers.SprintStamina!=1)Row(Main,TEXT("奔跑体力消耗倍率"),N(Melee.Modifiers.SprintStamina)+TEXT("×"));
        if(Melee.Modifiers.DragonSeconds>0)
        {
            Row(Main,TEXT("成功弹反 · 龙威"),N(Melee.Modifiers.DragonSeconds)+TEXT(" s · 冷却 ")+N(Melee.Modifiers.DragonCooldown)+TEXT(" s"));
            Note(Main,TEXT("龙威"),TEXT("下次刀刃命中伤害 ×")+N(Melee.Modifiers.DragonDamage)+TEXT(" · 基础削韧 +")+N(Melee.Modifiers.DragonToughness));
            Note(Main,TEXT("规则"),TEXT("只增强首个敌人；挥空不消耗，切换清除；不含快近·剑气·持续伤害"));
        }
        if(Melee.Modifiers.PhoenixSeconds>0)
        {
            Row(Main,TEXT("闪避躲过攻击 · 凤舞"),N(Melee.Modifiers.PhoenixSeconds)+TEXT(" s · 冷却 ")+N(Melee.Modifiers.PhoenixCooldown)+TEXT(" s"));
            Row(Main,TEXT("凤舞攻击速度"),TEXT("×")+N(Melee.Modifiers.PhoenixSpeed));
            Note(Main,TEXT("凤舞回血"),TEXT("刀刃命中前 ")+N(Melee.Modifiers.PhoenixHealHits)+TEXT(" 次，各恢复生命上限 ")+N(Melee.Modifiers.PhoenixHealRatio*100)+TEXT("%"));
            Note(Main,TEXT("规则"),TEXT("每次出手只回血一次；空闪不触发，切换清除；不含快近·剑气·持续伤害"));
        }
        Row(Main,TEXT("弹反判定时间"),N(Melee.ParrySeconds)+TEXT(" s"));
        if(Melee.Modifiers.RiposteSeconds>0)Row(Main,TEXT("成功弹反"),TEXT("反击激励 · ")+N(Melee.Modifiers.RiposteSeconds)+TEXT(" s"));
        if(Melee.Modifiers.ClovenSeconds>0)
        {
            Row(Main,TEXT("成功弹反"),TEXT("承锋·瞬重斩 · ")+N(Melee.Modifiers.ClovenSeconds)+TEXT(" s"));
            Row(Main,ColdSteelWeaponText::ClovenPhysicalDamage,TEXT("+")+N((Melee.Modifiers.ClovenPhysical-1)*100)+TEXT("%"));
            Row(Main,ColdSteelWeaponText::ClovenToughnessDamage,TEXT("+")+N((Melee.Modifiers.ClovenToughness-1)*100)+TEXT("%"));
        }
        Row(Main,DF::BlockStaminaCost,N(Melee.BlockStamina));
        Row(Main,TEXT("握持"),TEXT("双手 · 占用副手槽"));
    }else if(HammerMotion){
        const auto Blunt=ColdSteelTool::Evaluate(I,Model);
        Section(Main,ColdSteelWeaponText::CombatParameters);
        AppendColdSteelTooltipAttackFormula(I,Model,Number(O,TEXT("melee_damage"),55),Main);
        if(PojunGrip::Installed(I))DamageRows(Main,Blunt.Damage);
        else Row(Main,DF::Damage,N(Blunt.Damage.Total()));
        Row(Main,DF::AttackInterval,N(FMath::RoundToInt(Blunt.SwingSeconds*1000))+DF::AttackInterval.Unit);
        Row(Main,DF::AttackDistance,N(Blunt.CombatReachCM/100)+DF::AttackDistance.Unit);
        Row(Main,ColdSteelWeaponText::StaminaCost,N(Blunt.StaminaCost));
        if(I.Definition==ThunderHammer::Definition)
        {
            Row(Main,TEXT("蓄满重击·天雷"),TEXT("落点范围物理重击 + ")+N(ThunderHammer::MagicAttackScale*100)+TEXT("% 魔攻"));
            Row(Main,TEXT("天雷半径"),N(ThunderHammer::RadiusCM/100)+TEXT(" m"));
            Row(Main,TEXT("天雷眩晕"),N(ThunderHammer::StunSeconds)+TEXT(" s · 普通敌人或破韧目标"));
        }
        if(!FMath::IsNearlyEqual(Blunt.HeavyReleaseStaminaCost,Blunt.StaminaCost))
            Row(Main,TEXT("重击出手体力消耗"),N(Blunt.HeavyReleaseStaminaCost));
        if(!FMath::IsNearlyEqual(Blunt.ToughnessDamage,1.))Row(Main,ColdSteelWeaponText::ToughnessMultiplier,N(Blunt.ToughnessDamage)+TEXT("×"));
        if(!FMath::IsNearlyZero(Blunt.HeavyChargeSpeedBonus))Row(Main,TEXT("重击蓄力速度加成"),N(Blunt.HeavyChargeSpeedBonus*100.)+TEXT("%"));
        if(G){const auto Rune=G->Calculate(I.Definition,Parts).Melee;
            if(Rune.PhysicalArmorPenetration>0.)Row(Main,TEXT("改造物理防御穿透"),N(Rune.PhysicalArmorPenetration*100.)+TEXT("%"));
            if(Rune.SkillCooldown!=1)Row(Main,TEXT("所有技能冷却倍率"),N(Rune.SkillCooldown)+TEXT("×"));
            if(Rune.MartialCooldown!=1)Row(Main,TEXT("武技冷却倍率"),N(Rune.MartialCooldown)+TEXT("×"));}
        if(PojunGrip::Installed(I))
        {
            const bool Chixiao=PojunGrip::Attack(I,true,false,0)==PojunGrip::EAttack::Chixiao;
            const bool Zhufeng=PojunGrip::Attack(I,false,true,2)==PojunGrip::EAttack::Zhufeng;
            Row(Main,TEXT("动作模组"),TEXT("双手锤"));
            Row(Main,TEXT("普攻第三段"),PojunGrip::Attack(I,false,false,2)==PojunGrip::EAttack::Tengyun?TEXT("上挑"):TEXT("竖劈"));
            if(Chixiao)Row(Main,TEXT("赤霄满蓄重击"),TEXT("普攻首段斜劈 → 上挑"));
            if(Zhufeng)Row(Main,TEXT("逐风冲刺攻击"),TEXT("向前旋风一周"));
            Row(Main,TEXT("重击蓄力时间"),N(Blunt.HeavyChargeSeconds)+TEXT(" s"));
            if(Model&&G)
            {
                const auto Mods=G->Calculate(I.Definition,Parts).Melee;
                Row(Main,TEXT("快速近战距离"),N(Model->QuickCombatStats(-1,&Mods,&I).RangeCM/100.)+TEXT(" m"));
                Row(Main,Chixiao?TEXT("冲刺震波半径"):TEXT("重击震波半径"),N(WarhammerCombat::ShockwaveRadius(I,Model)/100.)+TEXT(" m"));
            }
        }
        else Row(Main,TEXT("命中类型"),TEXT("钝击"));
        Row(Main,TEXT("握持"),TEXT("双手 · 占用副手槽"));
        // Native hammer mechanisms use the same catalog-backed 特殊性质 section
        // as swords; do not duplicate combo multipliers in the parameter card.
    }else if(ColdSteelInventory::IsWoodenTorch(I)){
        Row(Main,TEXT("握持"),TEXT("主手或副手 · 可双持"));
    }else if(ColdSteelInventory::IsOneHandedMelee(I)){
        // 单手刀（尼泊尔弯刀）：不进改造目录，但武器浮窗仍按近战口径给出
        // 直接属性，不给未实现的暴击／格挡字段。距离取 BaseReach——弯刀组件
        // 直接用 BaseReach 判定，剑类的 SlashReach（×2）不适用。
        const auto Melee=ColdSteelMelee::Evaluate(I,Model);
        Section(Main,ColdSteelWeaponText::CombatParameters);
        AppendColdSteelTooltipAttackFormula(I,Model,Number(O,TEXT("melee_damage"),30),Main);
        DamageRows(Main,Melee.DamageParts);
        Row(Main,DF::AttackInterval,N(FMath::RoundToInt(Melee.AttackSeconds*1000))+DF::AttackInterval.Unit);
        Row(Main,DF::AttackDistance,N(Melee.BaseReach/100)+DF::AttackDistance.Unit);
        Row(Main,ColdSteelWeaponText::StaminaCost,N(Melee.AttackStamina));
        Row(Main,TEXT("命中类型"),TEXT("斩击"));
        ColdSteelOneHandedGuardTooltip::Append(Main,I,Model,Melee);
        Row(Main,TEXT("握持"),TEXT("单手 · 可另持副手"));
    }else if(ColdSteelInventory::IsEquippedProductionTool(I)){
        const bool bPickaxe=I.Definition==TEXT("tool_pickaxe");
        // Same 近战参数 layout as the swords: formula, then total/base/added damage, then
        // interval, stamina, reach and grip; tool-only harvest numbers move to their own section.
        // 改造后的实值走工具评估入口：提示栏、工作台与实战读同一份结果，不各自换算。
        const auto Tool=ColdSteelTool::Evaluate(I,Model);
        Section(Main,ColdSteelWeaponText::CombatParameters);
        const double Base=Number(O,TEXT("melee_damage"),bPickaxe?10:12);
        AppendColdSteelTooltipAttackFormula(I,Model,Base,Main);
        DamageRows(Main,Tool.Damage);
        if(Tool.CriticalChanceAdd>0)Row(Main,TEXT("暴击率"),TEXT("+")+N(Tool.CriticalChanceAdd)+TEXT("%"));
        if(!FMath::IsNearlyEqual(Tool.ToughnessDamage,1.))Row(Main,ColdSteelWeaponText::ToughnessMultiplier,N(Tool.ToughnessDamage)+TEXT("×"));
        Row(Main,DF::AttackInterval,N(FMath::RoundToInt(Tool.SwingSeconds*1000))+DF::AttackInterval.Unit);
        Row(Main,DF::AttackDistance,N(Tool.CombatReachCM/100)+DF::AttackDistance.Unit);
        Row(Main,ColdSteelWeaponText::StaminaCost,N(Tool.StaminaCost));
        Row(Main,TEXT("握持"),TEXT("双手 · 占用同组主手与副手槽"));
        Section(Main,TEXT("采集参数"));
        Note(Main,TEXT("装备"),TEXT("背包右键 / 拖入主手武器槽；G / 滚轮切换"));
        Row(Main,ColdSteelWeaponText::HarvestDistance,N(Tool.HarvestReachCM/100)+TEXT(" m"));
        if(Tool.HarvestRadiusCM>0)Row(Main,ColdSteelWeaponText::HarvestRadius,N(Tool.HarvestRadiusCM)+TEXT(" cm"));
        if(!FMath::IsNearlyEqual(Tool.HarvestYield,1.))Row(Main,TEXT("采集产出倍率"),N(Tool.HarvestYield)+TEXT("×"));
        if(Tool.BonusHarvestChance>0)Row(Main,TEXT("额外产出几率"),N(Tool.BonusHarvestChance*100)+TEXT("%"));
        if(bPickaxe)
        {
            Row(Main,TEXT("采矿伤害"),N(ProductionTreeHealth::StrikeDamage(Tool))+TEXT(" / 挥"));
            Note(Main,TEXT("采集规则"),TEXT("岩石有生命值，按采矿伤害扣血归零才碎；伤害随属性与改造提升"));
        }
        else
        {
            // 树木像怪物一样有生命值：一次挥砍按伐木伤害扣血，归零才倒。
            Row(Main,TEXT("伐木伤害"),N(ProductionTreeHealth::StrikeDamage(Tool))+TEXT(" / 挥"));
            // Actual swings depend on the target tree's species, size and remaining health.
            // The hit-modifier baseline is not an actual "standard tree" swing count.
            Note(Main,TEXT("采集规则"),TEXT("树木有生命值，按伐木伤害扣血归零才倒；挥砍数随伤害与命中改造变化"));
        }
    }else if(I.Definition==TEXT("tool_shovel")){
        // 铁铲 2026-10-17 起与斧／镐同权进主手武器槽：挖/填规则单独成段。数值取目录 dig
        // 块（展示口径），与 TemperateHills 挖填实现的 20 cm 层、2 泥土同源。
        Section(Main,TEXT("采集参数"));
        Row(Main,TEXT("装备方式"),TEXT("右键装备到主手 · 滚轮/G 切换"));
        const auto Dig=Object(O,TEXT("dig"));
        const auto D=[&](const TCHAR* Key,double Def){return Dig?Number(Dig,Key,Def):Def;};
        const double Layer=D(TEXT("layer_cm"),20),Soil=D(TEXT("soil_per_layer"),2),Footprint=D(TEXT("footprint_cm"),240);
        Row(Main,TEXT("单层范围"),N(Footprint)+TEXT(" × ")+N(Footprint)+TEXT(" cm（对齐 ")+N(Layer)+TEXT(" cm 网格）"));
        Row(Main,TEXT("左键挖掘"),TEXT("每击挖低 ")+N(Layer)+TEXT(" cm · 获得 ")+N(Soil)+TEXT(" 个泥土"));
        Row(Main,TEXT("右键回填"),TEXT("每层抬高 ")+N(Layer)+TEXT(" cm · 消耗 ")+N(Soil)+TEXT(" 个泥土"));
        Row(Main,TEXT("回填上限"),TEXT("生成地面以上 ")+N(D(TEXT("rise_limit_cm"),100)/100)+TEXT(" m"));
        Row(Main,TEXT("挖掘下限"),TEXT("生成地面以下 ")+N(D(TEXT("drop_limit_cm"),400)/100)+TEXT(" m"));
    }else if(ColdSteelInventory::IsBow(I)){
        Section(Main,ColdSteelWeaponText::CombatParameters);
        const auto Bow=ColdSteelBow::Evaluate(I,Model);const auto& BowDamage=Bow.Damage;
        const double Base=Number(O,TEXT("full_damage"),69)*(G?G->Calculate(I.Definition,Parts).Bow.Damage:1.);
        AppendColdSteelTooltipAttackFormula(I,Model,Base,Main);
        DamageRows(Main,BowDamage);
        if(const double CritBonus=Bow.CriticalDamageBonus;CritBonus>0)
            Row(Main,DF::CriticalBonus,TEXT("+")+N(CritBonus*100)+DF::CriticalBonus.Unit);
        Row(Main,DF::DrawTime,N(Bow.Draw)+DF::DrawTime.Unit);
        Row(Main,TEXT("拉弓速度加成"),N(Bow.DrawSpeedBonus*100.)+TEXT("%"));
        Row(Main,DF::NockTime,N(Bow.Nock)+DF::NockTime.Unit);
        Row(Main,DF::ProjectileSpeed,N(Bow.Speed)+DF::ProjectileSpeed.Unit);
        Row(Main,DF::EffectiveRange,N(Bow.Range)+DF::EffectiveRange.Unit);
        Row(Main,ColdSteelWeaponText::StaminaCost,N(Bow.Stamina));
        Row(Main,DF::BowChargeStamina,N(Bow.ChargeStamina)+DF::BowChargeStamina.Unit);
        Row(Main,ColdSteelWeaponText::Sway,N(Bow.Sway));
        Row(Main,ColdSteelWeaponText::HipSpreadAngle,N(FMath::RadiansToDegrees(FMath::Atan(Bow.Spread)))+TEXT("°"));
        Row(Main,DF::ADS,N(FMath::RoundToInt(Bow.ADS*1000*(Model?Model->ADSTimeMultiplier():1.)))+DF::ADS.Unit);
        if(Model)
        {
            Row(Main,DF::Ammo,Model->AmmoLabel(Model->AmmoDefinitionFor(I)));
            Note(Main,ColdSteelWeaponText::AmmoEffect,Model->AmmoEffectSummary(Model->AmmoDefinitionFor(I)));
            Row(Main,DF::AmmoAdjustedDamage,N(BowDamage.Total()*Model->AmmoDamageMultiplier(I)));
        }
        Note(Main,TEXT("握持"),TEXT("双手 · 占用副手槽"));
    }else if(ColdSteelInventory::IsShield(I)){
        const FShieldStats Shield=ColdSteelShield::Evaluate(I,Model);
        Section(Main,TEXT("盾牌防御与强化"));
        Main.Rows.Add(FColdSteelTooltipRow::Metric(FName(DF::Defense.Id),ColdSteelWeaponText::PhysicalDefense,N(Shield.PhysicalDefense)));
        Row(Main,DF::BasePhysicalDefense,N(Shield.BasePhysicalDefense));
        if(Shield.MagicDefense>0.||Shield.BaseMagicDefense>0.)
        {
            Main.Rows.Add(FColdSteelTooltipRow::Metric(FName(DF::MagicDefense.Id),ColdSteelWeaponText::MagicDefense,N(Shield.MagicDefense)));
            Row(Main,DF::BaseMagicDefense,N(Shield.BaseMagicDefense));
        }
        Row(Main,DF::EnhancementLimit,TEXT("+")+FString::FromInt(Shield.MaxEnhanceLevel));
        {
            auto& R=Main.Rows.AddDefaulted_GetRef();
            R.FieldId=FName(DF::PhysicalDefenseFormula.Id);R.Label=DF::PhysicalDefenseFormula.Label;
            R.Value=ColdSteelShield::FormatPhysicalFormula(Shield);R.bStacked=true;
        }
        if(Shield.BaseMagicDefense>0.||Shield.MagicPerEnhance>0.||Shield.MagicEnhanceCurve>0.)
        {
            auto& R=Main.Rows.AddDefaulted_GetRef();
            R.FieldId=FName(DF::MagicDefenseFormula.Id);R.Label=DF::MagicDefenseFormula.Label;
            R.Value=ColdSteelShield::FormatMagicFormula(Shield);R.bStacked=true;
        }
        // 悬停缩略仅走 Summary + SummaryPreview（见 Docs/UI/shield-tooltip-summary-standard-20261206.md）；
        // 主卡完整承载「防御」分组实值与「持盾特性」明细，供固定详情战斗参数与其他消费者使用。
        Section(Main,TEXT("持盾特性"));
        const double ShieldStamina=RuneSwordGuardTuning::BlockStamina*Shield.GuardStaminaMultiplier*(Model?Model->SetEffect(TEXT("actionStaminaCost")):1.);
        const double ShieldParry=RuneSwordGuardTuning::ParrySeconds*Shield.ParryWindowMultiplier;
        const double ShieldMovePct=FMath::Clamp(RuneSwordGuardTuning::MoveMultiplier*Shield.Modifiers.GuardMoveSpeed,0.2,1.0)*100.;
        Row(Main,DF::ShieldBlockReduction,N(FMath::Clamp((1.-RuneSwordGuardTuning::DamageTakenRatio)+Shield.Modifiers.BlockReductionAdd,0.,0.95)*100.)+DF::ShieldBlockReduction.Unit);
        Row(Main,DF::ShieldBlockStamina,N(ShieldStamina));
        Row(Main,DF::ShieldParrySeconds,ColdSteelOneHandedGuardTooltip::FormatSeconds(ShieldParry)+DF::ShieldParrySeconds.Unit);
        Row(Main,DF::ShieldGuardMoveSpeed,FString::Printf(TEXT("%.0f%%"),ShieldMovePct));
        Delta(Main,DF::ShieldGuardStamina.Label,Shield.GuardStaminaDeltaRatio()*100.,DF::ShieldGuardStamina.Unit,true);
        if(!Main.Rows.IsEmpty()&&Main.Rows.Last().Label==DF::ShieldGuardStamina.Label)Main.Rows.Last().FieldId=FName(DF::ShieldGuardStamina.Id);
        Delta(Main,DF::ShieldParryWindow.Label,Shield.ParryWindowDeltaRatio()*100.,DF::ShieldParryWindow.Unit,false);
        if(!Main.Rows.IsEmpty()&&Main.Rows.Last().Label==DF::ShieldParryWindow.Label)Main.Rows.Last().FieldId=FName(DF::ShieldParryWindow.Id);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.GuardRaiseSpeed,1.))
        {
            Delta(Main,DF::ShieldGuardRaiseSpeed.Label,(Shield.Modifiers.GuardRaiseSpeed-1.)*100.,DF::ShieldGuardRaiseSpeed.Unit,false);
            if(!Main.Rows.IsEmpty()&&Main.Rows.Last().Label==DF::ShieldGuardRaiseSpeed.Label)Main.Rows.Last().FieldId=FName(DF::ShieldGuardRaiseSpeed.Id);
        }
        if(!FMath::IsNearlyEqual(Shield.ParryStunMultiplier,1.))
            Row(Main,DF::ShieldParryStunSeconds,FString::Printf(TEXT("%.2f s"),RuneSwordGuardTuning::ParryStunSeconds*Shield.ParryStunMultiplier),Shield.ParryStunMultiplier>1.?1:-1);
        if(Shield.Modifiers.PhysicalDamageReduction>0.)
            Row(Main,TEXT("物理伤害减免"),N(Shield.Modifiers.PhysicalDamageReduction*100.)+TEXT("%"),1);
        if(Shield.Modifiers.MagicDamageReduction>0.)
            Row(Main,TEXT("魔法伤害减免"),N(Shield.Modifiers.MagicDamageReduction*100.)+TEXT("%"),1);
        if(Shield.Modifiers.RangedDamageReduction>0.)
            Row(Main,TEXT("远程伤害减免"),N(Shield.Modifiers.RangedDamageReduction*100.)+TEXT("%"),1);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.GuardRangedStamina,1.))
            Delta(Main,TEXT("防御远程攻击时体力消耗"),(Shield.Modifiers.GuardRangedStamina-1.)*100.,TEXT("%"),true);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.GuardMagicStamina,1.))
            Delta(Main,TEXT("防御魔法攻击时体力消耗"),(Shield.Modifiers.GuardMagicStamina-1.)*100.,TEXT("%"),true);
        if(Shield.Modifiers.GuardMeleeReflectRatio>0.)
            Row(Main,TEXT("防御时返还近战伤害"),N(Shield.Modifiers.GuardMeleeReflectRatio*100.)+TEXT("%"),1);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.SkillDamage,1.))
            Delta(Main,TEXT("盾系武技伤害"),(Shield.Modifiers.SkillDamage-1.)*100.,TEXT("%"),false);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.NonThrowSkillDamage,1.))
            Delta(Main,TEXT("非飞盾盾系武技伤害"),(Shield.Modifiers.NonThrowSkillDamage-1.)*100.,TEXT("%"),false);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.SlamDamage,1.))
            Delta(Main,TEXT("盾牌猛击伤害"),(Shield.Modifiers.SlamDamage-1.)*100.,TEXT("%"),false);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.ThrowDamage,1.))
            Delta(Main,TEXT("复仇飞盾伤害"),(Shield.Modifiers.ThrowDamage-1.)*100.,TEXT("%"),false);
        if(Shield.Modifiers.ThrowBleedChance>0.&&Shield.Modifiers.ThrowBleedStacks>0)
        {
            Row(Main,TEXT("飞盾流血"),FString::Printf(TEXT("%.0f%% 几率施加 %d 层 · %.0f s"),
                Shield.Modifiers.ThrowBleedChance*100.,Shield.Modifiers.ThrowBleedStacks,
                Shield.Modifiers.ThrowBleedSeconds>0.?Shield.Modifiers.ThrowBleedSeconds:5.),1);
            Main.Rows.Last().bInlineStatModifier=true;
        }
        if(Shield.Modifiers.SlamBleedChance>0.&&Shield.Modifiers.SlamBleedStacks>0)
        {
            Row(Main,TEXT("猛击流血"),FString::Printf(TEXT("%.0f%% 几率施加 %d 层 · %.0f s"),
                Shield.Modifiers.SlamBleedChance*100.,Shield.Modifiers.SlamBleedStacks,
                Shield.Modifiers.SlamBleedSeconds>0.?Shield.Modifiers.SlamBleedSeconds:5.),1);
            Main.Rows.Last().bInlineStatModifier=true;
        }
        if(Shield.Modifiers.BashBleedChance>0.&&Shield.Modifiers.BashBleedStacks>0)
        {
            Row(Main,TEXT("盾击流血"),FString::Printf(TEXT("%.0f%% 几率施加 %d 层 · %.0f s"),
                Shield.Modifiers.BashBleedChance*100.,Shield.Modifiers.BashBleedStacks,
                Shield.Modifiers.BashBleedSeconds>0.?Shield.Modifiers.BashBleedSeconds:5.),1);
            Main.Rows.Last().bInlineStatModifier=true;
        }
        if(!FMath::IsNearlyEqual(Shield.Modifiers.BashKnockback,1.))
            Delta(Main,TEXT("盾击击退"),(Shield.Modifiers.BashKnockback-1.)*100.,TEXT("%"),false);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.ActionStamina,1.))
            Delta(Main,TEXT("所有动作体力消耗"),(Shield.Modifiers.ActionStamina-1.)*100.,TEXT("%"),true);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.MartialCooldown,1.))
            Delta(Main,TEXT("所有武技冷却时间"),(Shield.Modifiers.MartialCooldown-1.)*100.,TEXT("%"),true);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.SkillCooldown,1.))
            Delta(Main,TEXT("盾系武技冷却时间"),(Shield.Modifiers.SkillCooldown-1.)*100.,TEXT("%"),true);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.ShieldThrowCooldown,1.))
            Delta(Main,TEXT("复仇飞盾冷却时间"),(Shield.Modifiers.ShieldThrowCooldown-1.)*100.,TEXT("%"),true);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.FirearmRecoil,1.))
            Delta(Main,TEXT("主手持枪后坐力"),(Shield.Modifiers.FirearmRecoil-1.)*100.,TEXT("%"),true);
        if(!FMath::IsNearlyZero(Shield.Modifiers.FirearmStabilityBonus))
            Delta(Main,TEXT("主手持枪稳定性"),Shield.Modifiers.FirearmStabilityBonus*100.,TEXT("%"),false);
        if(!FMath::IsNearlyEqual(Shield.Modifiers.FirearmReloadSpeed,1.))
            Delta(Main,TEXT("主手持枪换弹速度"),(Shield.Modifiers.FirearmReloadSpeed-1.)*100.,TEXT("%"),false);
        if(Shield.Modifiers.bNotchedRim)
            Row(Main,TEXT("ADS 凹槽架枪"),TEXT("瞄准时自动架入凹槽中心 · 快降盾换弹"),1);
    }else if(I.Definition==TEXT("ue_alchemy_spellbook")){
        Section(Main,TEXT("魔攻与强化"));AppendColdSteelTooltipMagicFormula(I,Model,Main);
        if(const auto* Enhancement=Model?Model->GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>():nullptr)
            Row(Main,DF::EnhancementLimit,TEXT("+")+FString::FromInt(Enhancement->MaxLevel(I)));
        if(const auto Focus=Object(O,TEXT("focusEffects")))
        {
            const int32 PreviewStart=Main.Rows.Num();
            Section(Main,ColdSteelWeaponText::Focus);
            Note(Main,TEXT(""),TEXT("搭配法杖，右键进入专注；完全展开书本后获得施法增益。"));
            const double Speed=(Number(Focus,TEXT("castSpeedMultiplier"),1)-1)*100;
            const double Cost=(Number(Focus,TEXT("manaCostMultiplier"),1)-1)*100;
            Delta(Main,ColdSteelWeaponText::CastSpeed,Speed,TEXT("%"));
            Delta(Main,ColdSteelWeaponText::ManaCost,Cost,TEXT("%"),true);
            Delta(Main,TEXT("移动速度"),(Number(Focus,TEXT("movementMultiplier"),.67)-1)*100,TEXT("%"));
            Note(Main,TEXT(""),TEXT("进入专注即减速；专注及收书期间无法快速近战。"));
            Note(Main,TEXT(""),FString::Printf(TEXT("受击打断专注，损失最大魔法值的 %s%%（最低扣至 0）。"),*N(Number(Focus,TEXT("interruptMaxManaFraction"),.25)*100)));
            Note(Main,TEXT(""),TEXT("开始合书、切换装备或专注中断时增益与减速结束；主动收书不扣除魔法值。"));
            for(int32 Index=PreviewStart;Index<Main.Rows.Num();++Index)Main.Rows[Index].bPreview=true;
        }
    }else if(ColdSteelInventory::Text(I,TEXT("weaponType"))==TEXT("staff")){
        Section(Main,ColdSteelWeaponText::CombatParameters);AppendColdSteelTooltipAttackFormula(I,Model,3,Main);
        DamageRows(Main,ColdSteelWeaponStats::DamageParts(I,Model,3));
        Row(Main,DF::AttackInterval,N(FMath::RoundToInt(ColdSteelWeaponStats::Interval(&I,Model,.5)*1000))+DF::AttackInterval.Unit);
        AppendColdSteelTooltipMagicFormula(I,Model,Main);
        Note(Main,TEXT("握持"),TEXT("单手主手；左键挥杖，技能快捷键施法"));
    }else if(Weapon){Section(Main,ColdSteelWeaponText::CombatParameters);AppendColdSteelTooltipAttackFormula(I,Model,S.Damage,Main);
        if(S.bSemiAutoOnly)Row(Main,TEXT("射击模式"),TEXT("半自动（锁定）"));
        else if(FullAutoTrigger::Installed(I.Definition,Parts))
            Row(Main,TEXT("射击模式"),FullAutoTrigger::Automatic(I,true)?TEXT("全自动（可切换半自动）"):TEXT("半自动（可切换全自动）"));
        const auto DamageParts=ColdSteelWeaponStats::DamageParts(I,Model,S);
        DamageRows(Main,DamageParts);
        Row(Main,DF::Rounds,FString::Printf(TEXT("%d / %d 发"),I.Magazine,S.Capacity));Row(Main,DF::Ammo,Model?Model->AmmoLabel(Model->AmmoDefinitionFor(I)):ColdSteelWeaponStats::AmmoName(Weapon->Ammo));
        if(Model)
        {
            Row(Main,DF::AmmoEffect,Model->AmmoEffectSummary(Model->AmmoDefinitionFor(I)));
            Row(Main,DF::AmmoAdjustedDamage,N(DamageParts.Total()*Model->AmmoDamageMultiplier(I)));
        }
        Row(Main,S.BurstCount>1?DF::BurstInterval:DF::AttackInterval,N(FMath::RoundToInt(ColdSteelWeaponStats::Interval(&I,Model,S.Interval)*1000))+TEXT(" ms"));
        const double FireInterval=ColdSteelWeaponStats::Interval(&I,Model,S.Interval);
        Row(Main,S.BurstCount>1?DF::BurstRate:DF::Rate,FireInterval>0?N(60./FireInterval)+TEXT(" 发/分"):TEXT("—"));
        // 涡轮增压：理论射速是不开火的静态值，实战读数是起步与峰值两档。
        const double TurboStart=Number(EE,TEXT("turboRampStartMul")),TurboPeak=Number(EE,TEXT("turboRampPeakMul")),TurboSeconds=Number(EE,TEXT("turboRampSeconds"));
        if(FireInterval>0.&&TurboStart>0.&&TurboPeak>0.&&TurboSeconds>0.)
        {
            Row(Main,TEXT("起步射速"),N(60./(FireInterval*TurboStart))+TEXT(" 发/分"));
            Row(Main,TEXT("峰值射速"),N(60./(FireInterval*TurboPeak))+TEXT(" 发/分"));
        }
        // 汇聚：单发按满匣口径聚合，面板给出可直接对照的整匣数字。
        // 无附魔物品（如改造台的产品预览）没有 _enchantEffects，EE 为空，必须先判空再读布尔键。
        bool ConvergenceShot=false;if(EE)EE->TryGetBoolField(TEXT("convergenceShot"),ConvergenceShot);
        const double ConvergenceScale=Number(EE,TEXT("convergenceDamageScale"));
        if(ConvergenceShot&&ConvergenceScale>0.&&S.Capacity>0&&DamageParts.Total()>0.)
        {
            const double MagazineTotal=DamageParts.Total()*S.Capacity;
            Note(Main,TEXT("满匣聚合"),N(MagazineTotal*ConvergenceScale)+TEXT("（")+FString::FromInt(S.Capacity)+TEXT(" 发合计 ")+N(MagazineTotal)+TEXT("）"));
            Note(Main,TEXT("射击模式"),TEXT("一次打空弹匣，伤害类型沿用原枪械"));
        }
        if(S.BurstCount>1)
        {
            const double BurstDelay=ColdSteelWeaponStats::Interval(&I,Model,S.BurstDelay);
            const double Cycle=(S.BurstCount-1)*FireInterval+FMath::Max(FireInterval,BurstDelay);
            Note(Main,TEXT("开火模式"),FString::Printf(TEXT("%d 连发 · 每组重新扣动扳机"),S.BurstCount));
            Row(Main,TEXT("连发组末发后间隔"),N(FMath::RoundToInt(BurstDelay*1000))+TEXT(" ms"));
            Row(Main,TEXT("含组间隔理论射速"),N(60.*S.BurstCount/Cycle)+TEXT(" 发/分"));
        }
        Row(Main,DF::Reload,N(ColdSteelWeaponStats::Reload(&I,Model,S.Reload))+DF::Reload.Unit);Row(Main,DF::EmptyReload,N(ColdSteelWeaponStats::Reload(&I,Model,S.EmptyReload))+DF::EmptyReload.Unit);
        Row(Main,DF::ADS,N(FMath::RoundToInt(S.ADS*1000*(Model?Model->ADSTimeMultiplier():1.)))+DF::ADS.Unit);Row(Main,DF::RecoilIndex,N(S.Recoil));Row(Main,DF::Stability,N(S.Handling.Stability)+DF::Stability.Unit);
        if(!FMath::IsNearlyZero(S.EquipSpeedBonus))Row(Main,ColdSteelWeaponText::EquipSpeedBonus,N(S.EquipSpeedBonus*100.)+TEXT("%"));
        Row(Main,DF::FirstJump,FString::Printf(TEXT("%.3f°"),S.Handling.FirstShotDegrees()));
        Row(Main,DF::FollowJump,FString::Printf(TEXT("%.3f°"),S.Handling.MaxVerticalDegrees()));
        Row(Main,DF::ADSFirst,FString::Printf(TEXT("%.3f°"),S.Handling.FirstHorizontalDegrees()));
        Row(Main,DF::ADSLimit,FString::Printf(TEXT("%.3f°"),S.Handling.MaxHorizontalDegrees()));
        Row(Main,DF::Recovery,N(FMath::RoundToInt(S.Handling.ADSRecoveryMilliseconds()))+DF::Recovery.Unit);
        Row(Main,DF::EffectiveRange,N(S.Range*(Model?Model->AmmoRangeMultiplier(I):1.f))+DF::EffectiveRange.Unit);
        Row(Main,DF::ProjectileSpeed,S.Speed<=0?TEXT("即时命中"):N(S.Speed)+DF::ProjectileSpeed.Unit);
        Row(Main,DF::HipSpreadMultiplier,N(S.Spread)+DF::HipSpreadMultiplier.Unit);
        // 稳定型武器的两个专属系数（1 = 参考枪），只在偏离参考值时显示。
        if(S.Handling.SpreadGrowthScale<0.999f)Row(Main,DF::SpreadGrowth,N(S.Handling.SpreadGrowthScale*100)+DF::SpreadGrowth.Unit);
        if(S.Handling.RecoilLoadScale<0.999f)Row(Main,DF::MobileRecoil,N(S.Handling.RecoilLoadScale*100)+DF::MobileRecoil.Unit);
        if(Weapon->Ammo==TEXT("ammo_12g"))
            Row(Main,DF::PelletSpreadMultiplier,N(G->PelletSpreadMultiplier(I.Definition,Parts))+DF::PelletSpreadMultiplier.Unit);
        if(const double CritBonus=ColdSteelInventory::Number(I,TEXT("critDamageBonus"))+S.FirearmCriticalDamageBonus;CritBonus>0)
            Row(Main,DF::CriticalBonus,TEXT("+")+N(CritBonus*100)+DF::CriticalBonus.Unit);
        // 武器自带护甲穿透（物品定义 innate_armor_penetration）：与弹种穿透分开显示，
        // 结算时按「改造 + 附魔 + 自带 + 弹种」相加后 clamp 到 100%。
        if(const double InnatePenetration=ColdSteelInventory::Number(I,TEXT("innate_armor_penetration"))+S.FirearmArmorPenetration;InnatePenetration>0)
            Row(Main,TEXT("护甲穿透"),N(FMath::Min(InnatePenetration,1.)*100)+TEXT("% 物理防御"));
        // 要害伤害：物品自带（innate_weakpoint_percent）与步枪精通合并显示；机枪没有精通要害项。
        double Weakpoint=ColdSteelInventory::Number(I,TEXT("innate_weakpoint_percent"));
        if(Model&&ColdSteelSkills::IsRifle(&I))Weakpoint+=Model->RifleEffect().WeakpointPercent;
        if(Weakpoint>0)Row(Main,TEXT("要害伤害"),TEXT("+")+N(Weakpoint*100)+TEXT("%"));
    }
    if(String(O,TEXT("equipSlot"))==TEXT("backpack"))
    {
        // The tooltip and the actual grids share the same catalog authority,
        // including an old saved item being previewed outside its equipment slot.
        auto PreviewBag=I;PreviewBag.Place=1;PreviewBag.Cell=14;
        const double Extra=(ColdSteelInventory::BagRows({PreviewBag})-4)*18;
        const auto Grid=ColdSteelInventory::CompartmentGridOf(I);
        const int32 Cols=Grid.X,Rows=Grid.Y,Compartment=Cols*Rows;
        if(Extra>0||Compartment>0)
        {
            Section(Main,TEXT("背包容积"));
            if(Extra>0)Row(Main,TEXT("主背包扩容"),TEXT("+")+N(Extra)+TEXT(" 格 · 扩容 ")+N(Extra/18)+TEXT(" 行"));
            if(Compartment>0)Row(Main,TEXT("独立夹层"),FString::Printf(TEXT("%d×%d · 共 %d 格"),Cols,Rows,Cols*Rows));
        }
    }
    if(Defense&&!ColdSteelInventory::IsShield(I)){Section(Main,TEXT("防御参数"));const double Base=Number(Defense,TEXT("base")),Per=Number(Defense,TEXT("perEnhance"));const auto* E=Model?Model->GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>():nullptr;Row(Main,DF::Defense,N(E?E->Defense(I):Base+Enhance*Per));Row(Main,TEXT("防御基础"),N(Base));Row(Main,DF::DefenseGrowth,N(Per));
        // 魔法防御：只有声明了 magicBase / magicPerEnhance 的装备才出这两行（法师套）。
        const double MagicBase=Number(Defense,TEXT("magicBase")),MagicPer=Number(Defense,TEXT("magicPerEnhance"));
        if(MagicBase>0.||MagicPer>0.){Row(Main,DF::MagicDefense,N(E?E->MagicDefense(I):MagicBase+Enhance*MagicPer));Row(Main,TEXT("魔法防御基础"),N(MagicBase));Row(Main,DF::MagicDefenseGrowth,N(MagicPer));}
        if(Defense->HasField(TEXT("damageReduction")))Row(Main,TEXT("防御减伤"),N(Number(Defense,TEXT("damageReduction"))*100)+TEXT("%"));if(Defense->HasField(TEXT("staminaCost")))Row(Main,TEXT("防御受击体力"),N(Number(Defense,TEXT("staminaCost"))));}
    const J BonusGrowth=Object(O,TEXT("bonusPerEnhance"));
    const double BonusLevel=CombatItemFormula::EquipmentEnhancementLevel(O);
    const J Bonuses=Object(O,TEXT("bonusStats"));if(Bonuses&&!Bonuses->Values.IsEmpty()){
        Section(Main,TEXT("属性加成"));const TMap<FString,FString> Names={{TEXT("str"),TEXT("力量")},{TEXT("dex"),TEXT("敏捷")},{TEXT("int"),TEXT("智力")},{TEXT("con"),TEXT("体质")},{TEXT("wis"),TEXT("精神")},{TEXT("luck"),TEXT("幸运")},{TEXT("atk"),TEXT("物理攻击")},{TEXT("matk"),TEXT("魔法攻击")},{TEXT("crit"),TEXT("暴击率")},{TEXT("critDamageBonus"),TEXT("暴击伤害")},{TEXT("critRes"),TEXT("暴击抵抗")},{TEXT("stunResist"),TEXT("眩晕抵抗")},{TEXT("meleeDamagePercent"),TEXT("近战物理攻击")},{TEXT("maxHp"),TEXT("最大生命")},{TEXT("maxHpPercent"),TEXT("最大生命")},{TEXT("maxMp"),TEXT("最大魔法")},{TEXT("meleeAttackSpeed"),TEXT("近战攻击速度")},{TEXT("meleeStaminaCost"),TEXT("近战体力消耗")},{TEXT("moveSpeedPercent"),TEXT("移动速度")},{TEXT("reloadSpeed"),TEXT("换弹速度")},{TEXT("firearmRecoilPercent"),TEXT("枪械后坐力")},{TEXT("firearmStabilityPercent"),TEXT("枪械稳定性")},{TEXT("bowNockSpeed"),TEXT("搭箭速度")},{TEXT("bowDrawSpeed"),TEXT("拉弓速度")},{TEXT("adsPercent"),TEXT("ADS 瞄准时间")},{TEXT("sprintStaminaCost"),TEXT("奔跑体力消耗")},{TEXT("magicAttackPercent"),TEXT("魔法攻击力")},{TEXT("castRangePercent"),TEXT("施法距离")},{TEXT("castSpeedPercent"),TEXT("施法速度")},{TEXT("magicCooldownPercent"),TEXT("魔法冷却")},{TEXT("magicCostPercent"),TEXT("魔法消耗")}};
        for(const auto& P:Bonuses->Values){FString Key(*P.Key);if(const auto* Label=Names.Find(Key)){const bool Percent=Key==TEXT("crit")||Key==TEXT("critDamageBonus")||Key==TEXT("critRes")||Key==TEXT("stunResist")||Key==TEXT("meleeAttackSpeed")||Key==TEXT("meleeStaminaCost")||Key==TEXT("maxHpPercent")||Key==TEXT("meleeDamagePercent")||Key==TEXT("moveSpeedPercent")||Key==TEXT("reloadSpeed")||Key==TEXT("firearmRecoilPercent")||Key==TEXT("firearmStabilityPercent")||Key==TEXT("bowNockSpeed")||Key==TEXT("bowDrawSpeed")||Key==TEXT("adsPercent")||Key==TEXT("sprintStaminaCost")||Key==TEXT("magicAttackPercent")||Key==TEXT("castRangePercent")||Key==TEXT("castSpeedPercent")||Key==TEXT("magicCooldownPercent")||Key==TEXT("magicCostPercent");const bool PointPercent=Key==TEXT("crit")||Key==TEXT("critRes")||Key==TEXT("stunResist");const bool Lower=Key==TEXT("firearmRecoilPercent")||Key==TEXT("meleeStaminaCost")||Key==TEXT("adsPercent")||Key==TEXT("sprintStaminaCost")||Key==TEXT("magicCooldownPercent")||Key==TEXT("magicCostPercent");const double PerLevel=Number(BonusGrowth,*Key),Scale=Percent&&!PointPercent?100.:1.;
            Delta(Main,*Label,(P.Value->AsNumber()+PerLevel*BonusLevel)*Scale,Percent?TEXT("%"):TEXT(""),Lower);
            if(PerLevel!=0){Row(Main,TEXT("基础")+*Label,Signed(P.Value->AsNumber()*Scale,Percent?TEXT("%"):TEXT("")));Main.Rows.Add(FColdSteelTooltipRow::Metric(FName(*(TEXT("growth:")+Key)),TEXT("每级强化")+*Label,Signed(PerLevel*Scale,Percent?TEXT("%"):TEXT(""))));}
        }}
        const double Limit=Number(Object(O,TEXT("enhancement")),TEXT("maxLevel"));
        if(Limit>0)Row(Main,TEXT("强化上限"),FString::Printf(TEXT("+%d"),int32(Limit)));
    }
    // 套装效果段：摘要区（AddSetBlock）已按 2.24 条给出件数与逐项属性。
    // 主卡在这里早于摘要完成，所以先算一次并存进 Out.Set：
    // 摘要随后直接复用这份结果（Owned 只数一遍），同时避免
    // 「套装效果」段与摘要套装块在 F1 详情里出现两遍。
    if(O->HasField(TEXT("armorSet")))
    {
        Out.bHasSet=ResolveColdSteelTooltipSet(I,Model,Out.Set);
        if(!Out.bHasSet)
        {
            Section(Main,TEXT("套装效果"));
            FString Bonus=String(O,TEXT("setBonusDesc"));
            if(Bonus.IsEmpty())Bonus=String(Object(O,TEXT("setBonuses")),*String(O,TEXT("armorSet")));
            Note(Main,TEXT(""),Bonus);
        }
    }
    if(auto Special=Object(O,TEXT("specialAttack"))){Section(Main,TEXT("特殊攻击"));Row(Main,TEXT("伤害类型"),String(Special,TEXT("damageType")));Note(Main,TEXT("公式"),String(Special,TEXT("damageFormula")));for(const auto& F:TArray<TPair<FString,FString>>{{TEXT("duration"),TEXT("持续时间")},{TEXT("cooldown"),TEXT("冷却时间")}})if(Special->HasField(F.Key))Row(Main,F.Value,N(Number(Special,*F.Key))+TEXT("秒"));}



    if(I.Count>1)Row(Main,TEXT("堆叠数量"),FString::Printf(TEXT("%lld / %lld"),I.Count,I.StackMax));
    if(I.Place==4)Note(Main,TEXT("取出方式"),TEXT("右键 / 双击 / Enter / 拖入背包"));
    // 武器特殊性质取自枪匠目录，而不是物品实例快照：目录每次读盘解析，
    // 所以新增或修改 traits 不必走存档迁移就能生效（文案 desc 则需要迁移）。
    // 用 ModifiableWeapon 而不是 Weapon：后者只覆盖枪械，近战在 MeleeWeapons 里。
    if(const auto* Definition=G?G->ModifiableWeapon(I.Definition):nullptr)
    {
        if(Definition->Source.IsValid())
        {
            const TArray<TSharedPtr<FJsonValue>>* List=nullptr;
            if(Definition->Source->TryGetArrayField(TEXT("traits"),List)&&List)
            {
                for(const auto& Entry:*List)
                {
                    const J Trait=Entry->AsObject();
                    if(!Trait)continue;
                    FColdSteelTooltipTrait TraitRow;
                    TraitRow.Icon=String(Trait,TEXT("icon"),TEXT("neutral"));
                    TraitRow.Text=String(Trait,TEXT("text"));
                    if(!TraitRow.Text.IsEmpty())Out.Traits.Add(MoveTemp(TraitRow));
                }
            }
        }
    }
    Out.FoodLifetimeDays=ColdSteelFood::LifetimeDays(I);
    if(Out.FoodLifetimeDays>0)
    {
        RefreshColdSteelFoodTooltip(I,Model,Out);
    }
    Out.Location=Location;
    CompleteColdSteelTooltipSummary(I,Model,G,Out);
    if(ColdSteelInventory::IsWoodenTorch(I))
    {
        Out.bTorchFuel=true;
        Out.Summary.Add(FColdSteelTooltipRow::Metric(FName(DF::Fuel.Id),DF::Fuel.Label,FString()));
        RefreshColdSteelFoodTooltip(I,Model,Out);
    }
    if(!ForgeSummary.IsEmpty())
    {
        Out.Summary.Append(MoveTemp(ForgeSummary));
        Out.ValueScope+=TEXT(" 工艺修正已计入当前属性，无需再次相乘。");
    }
    if(Out.bEquipment)
    {
        auto AssignLegacyFields=[](TArray<FColdSteelTooltipRow>& Rows)
        {
            for(auto& R:Rows)if(R.FieldId.IsNone() && !R.bSection && !R.Label.IsEmpty())
                R.FieldId=ColdSteelDetail::LegacyFieldId(R.Label);
        };
        AssignLegacyFields(Out.Summary);
        for(auto& Card:Out.Cards)AssignLegacyFields(Card.Rows);
    }
    return Out;
}
