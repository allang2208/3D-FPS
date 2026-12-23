#include "ColdSteelWeaponText.h"
#include "M4GunsmithWidget.h"
#include "ColdSteelStatusModel.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/ModularSwordVisual.h"
#include "../Production/ProductionToolStats.h"
#include "../Production/ProductionToolAppearance.h"
#include "../Production/ProductionToolEnhance.h"
#include "../Production/ProductionResource.h"
#include "../Production/ProductionTreeHealth.h"
#include "Engine/GameInstance.h"
#include "Components/StaticMeshComponent.h"

/**
 * 采集工具工作台（伐木斧、矿镐）。
 *
 * 布局、图标与独立预览沿用近战工作台那套结构（`IsStandaloneWorkbench`），
 * 但数值口径走工具自己的评估入口，不套用剑类连击／格挡／精通行。
 */
bool UM4GunsmithWidget::IsToolWorkbench() const
{
    return Model()->IsTool(Model()->Definition());
}

bool UM4GunsmithWidget::IsStandaloneWorkbench() const
{
    return IsStaffWorkbench()||IsMeleeWorkbench()||IsToolWorkbench()||IsBowWorkbench()||IsShieldWorkbench();
}

void UM4GunsmithWidget::AppendToolOverview(const FColdSteelItem& Item)
{
    const auto* Profile=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    const auto Parts=bCompareFactory?FGunsmithParts():Model()->Installed(Item);
    const auto Before=ColdSteelTool::Evaluate(Item,Profile,&Parts);
    const auto After=ColdSteelTool::Evaluate(Item,Profile,&ComparisonParts());
    auto Row=[this](const TCHAR* Name,double Base,double Final,int32 Digits,const TCHAR* Unit,bool Lower=false)
    {
        const double Delta=Final-Base;const bool Same=FMath::Abs(Delta)<.00001;
        Overview.Add({Name,FString::Printf(TEXT("%.*f%s"),Digits,Base,Unit),FString::Printf(TEXT("%.*f%s"),Digits,Final,Unit),
            Same?TEXT("—"):FString::Printf(TEXT("%+.*f%s"),Digits,Delta,Unit),Same?0:((Delta>0)!=Lower?1:-1)});
    };
    Overview.Add({TEXT("采集"),TEXT(""),TEXT(""),TEXT(""),0});
    Row(ColdSteelWeaponText::HarvestYieldMultiplier,Before.HarvestYield,After.HarvestYield,2,TEXT("×"));
    Row(ColdSteelWeaponText::HarvestDamage,ProductionTreeHealth::StrikeDamage(Before),
        ProductionTreeHealth::StrikeDamage(After),1,TEXT(" / 挥"));
    Row(ColdSteelWeaponText::HarvestDistance,Before.HarvestReachCM/100,After.HarvestReachCM/100,2,TEXT(" m"));
    Row(ColdSteelWeaponText::HarvestRadius,Before.HarvestRadiusCM,After.HarvestRadiusCM,0,TEXT(" cm"));
    Row(ColdSteelWeaponText::BonusHarvestChance,Before.BonusHarvestChance*100,After.BonusHarvestChance*100,0,TEXT("%"));
    // 每次挥动只扣一次体力，采集与自卫共用，因此只列一行。
    Row(ColdSteelWeaponText::StaminaCost,Before.StaminaCost,After.StaminaCost,2,TEXT(""),true);
    Overview.Add({TEXT("战斗"),TEXT(""),TEXT(""),TEXT(""),0});
    Row(ColdSteelWeaponText::TotalDamage,Before.Damage.Total(),After.Damage.Total(),2,TEXT(""));
    Row(ColdSteelWeaponText::BasePhysical,Before.Damage.BasePhysical,After.Damage.BasePhysical,2,TEXT(""));
    Row(ColdSteelWeaponText::AddedPhysical,Before.Damage.AddedPhysical,After.Damage.AddedPhysical,2,TEXT(""));
    Row(ColdSteelWeaponText::AddedMagic,Before.Damage.AddedMagic,After.Damage.AddedMagic,2,TEXT(""));
    Row(ColdSteelWeaponText::CriticalChance,Before.CriticalChanceAdd,After.CriticalChanceAdd,0,TEXT("%"));
    Row(ColdSteelWeaponText::ToughnessMultiplier,Before.ToughnessDamage,After.ToughnessDamage,2,TEXT("×"));
    Row(ColdSteelWeaponText::AttackInterval,Before.SwingSeconds*1000,After.SwingSeconds*1000,0,TEXT(" ms"),true);
    Row(TEXT("接触时刻"),Before.ContactSeconds,After.ContactSeconds,2,TEXT(" s"),true);
    Row(ColdSteelWeaponText::AttackDistance,Before.CombatReachCM/100,After.CombatReachCM/100,2,TEXT(" m"));
    if(ColdSteelToolEnhance::Supports(Item))
    {
        const FString MaterialName=ColdSteelToolEnhance::LevelName(Item);
        if(!MaterialName.IsEmpty())
            Overview.Add({TEXT("金属外观"),MaterialName,MaterialName,TEXT("—"),0});
    }
    Overview.Add({TEXT("握持"),TEXT("双手 · 占用副手"),TEXT("双手 · 占用副手"),TEXT("—"),0});
}

void UM4GunsmithWidget::SetStandaloneToolItem(const FColdSteelItem& Item,int32 LevelOverride)
{
    const int32 EffectiveLevel=LevelOverride>=0?LevelOverride:ColdSteelToolEnhance::Level(Item);
    if(ColdSteelModularSword::Supports(Item))
    {
        const bool Draft=Model()->IsOpen()&&Model()->Instance()==Item.InstanceId;
        const FGunsmithParts* ActiveDraft=Draft?&Model()->Draft():nullptr;
        const FString ModKey=Item.InstanceId+TEXT("|toolmod|")+ColdSteelModularSword::Key(Item,ActiveDraft)+FString::Printf(TEXT("|lv%d"),EffectiveLevel);
        const bool Created=!StandaloneMelee||!StandaloneKey.StartsWith(Item.InstanceId+TEXT("|toolmod|"));
        if(Created)
        {
            CloseStandalonePreview();InitializePreview();if(!Capture)return;
            StandaloneMelee=NewObject<UStaticMeshComponent>(GetTransientPackage(),NAME_None,RF_Transient);
            StandaloneMelee->SetCollisionEnabled(ECollisionEnabled::NoCollision);StandaloneMelee->SetForcedLodModel(1);
            Studio->AddComponent(StandaloneMelee,FTransform::Identity);
        }
        if(!ColdSteelModularSword::Apply(StandaloneMelee,Item,ActiveDraft))return;
        ProductionToolAppearance::ApplyLevel(StandaloneMelee,Item,LevelOverride);
        if(StandaloneKey!=ModKey){StandaloneKey=ModKey;bPreviewStreamingDirty=true;PreviewMotion=1.f;}
        if(Created)SetSidePreview(true);
        return;
    }
    // 工具没有 world_mesh：工作台直接展示 production_tools.json 的 tool_mesh，
    // 与掉落物、第一人称视模同源，沿用近战独立预览的正交取景与轨道旋转。
    const FString Path=ColdSteelInventory::Text(Item,TEXT("tool_mesh"));
    const FString Key=Item.InstanceId+TEXT("|tool|")+Path+FString::Printf(TEXT("|lv%d"),EffectiveLevel);
    if(StandaloneMelee&&StandaloneKey==Key)return;
    CloseStandalonePreview();
    auto* Asset=Path.IsEmpty()?nullptr:LoadObject<UStaticMesh>(nullptr,*Path);
    if(!Asset)return;
    InitializePreview();if(!Capture)return;
    StandaloneMelee=NewObject<UStaticMeshComponent>(GetTransientPackage(),NAME_None,RF_Transient);
    StandaloneMelee->SetStaticMesh(Asset);StandaloneMelee->SetForcedLodModel(1);
    StandaloneMelee->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    // 网格设好之后再按等级换金属槽材质；资产未拆槽／未制作时保持现状，不报错。
    ProductionToolAppearance::ApplyLevel(StandaloneMelee,Item,LevelOverride);
    Studio->AddComponent(StandaloneMelee,FTransform::Identity);
    StandaloneKey=Key;bPreviewStreamingDirty=true;SetSidePreview(true);
}
