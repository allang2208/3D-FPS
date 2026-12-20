#include "ProductionTreeHealth.h"
#include "ProductionResource.h"
#include "ProductionToolStats.h"
#include "ProductionHarvestAssets.h"
#include "HAL/IConsoleManager.h"

namespace
{
    /**
     * 树种基础生命（A、B、C、D）。标定参考：1 级未加点角色手持出厂伐木斧
     * （武器公式 ≈12 ＋ 角色物攻 ≈10 ＝ 22/挥）砍 A 树 3 挥、D 树 5 挥，
     * 与旧的「三次有效命中」手感接近；尺寸系数与改造再在其上浮动。
     */
    // Retain poplar balance; beech A/B are mature, C/D younger forms.
    constexpr double BaseHealthByVariant[ProductionHarvestAssets::TreeVariantCount]={60.,72.,84.,96.,84.,96.,60.,48.};
    /** 候选点缩放区间（`ATemperateHillsWorld::TreeCandidate`）与对应的生命系数区间。 */
    constexpr double PlacementScaleMin=.68,PlacementScaleMax=1.08;
    constexpr double SizeHealthMin=.85,SizeHealthMax=1.25;

    // 调平衡用：不必重编译即可整体缩放树木生命值。1 ＝ 出厂。
    static TAutoConsoleVariable<float> TreeHealthScale(
        TEXT("fps.Harvest.TreeHealthScale"),1.f,
        TEXT("树木生命值整体倍率（1 = 出厂）。只影响砍树需要的挥砍数，不改产出与掉落。"));
    // 岩块同款调平衡倍率（2026-09-30 岩块 HP 化）。
    static TAutoConsoleVariable<float> RockHealthScaleCVar(
        TEXT("fps.Harvest.RockHealthScale"),1.f,
        TEXT("岩块生命值整体倍率（1 = 出厂）。只影响采矿需要的挥击数，不改产出与掉落。"));
    // A one-metre reference cube, excluding the underground collar.
    constexpr double RockBaseHealth=60.;
}

double ProductionTreeHealth::BaseHealth(int32 Variant)
{
    return BaseHealthByVariant[Variant>=0&&Variant<ProductionHarvestAssets::TreeVariantCount?Variant:0];
}

double ProductionTreeHealth::HealthScale()
{
    return FMath::Clamp(double(TreeHealthScale.GetValueOnGameThread()),.05,100.);
}

double ProductionTreeHealth::MaxHealth(const FProductionResource& Resource)
{
    // Unknown variants use the original A-tree health; poplar and beech are explicit above.
    double Health=BaseHealth(ProductionHarvestAssets::TreeVariant(Resource.Mesh));
    const double Size=FMath::Abs(Resource.Transform.GetScale3D().Z);
    const double T=FMath::Clamp((Size-PlacementScaleMin)/(PlacementScaleMax-PlacementScaleMin),0.,1.);
    Health*=FMath::Lerp(SizeHealthMin,SizeHealthMax,T);
    return FMath::Max(1.,Health*HealthScale());
}

double ProductionTreeHealth::StumpMaxHealth(const FProductionResource& Resource)
{
    return FMath::Max(1.,MaxHealth(Resource)*.5);
}

double ProductionTreeHealth::RockMaxHealth()
{
    return FMath::Max(1.,RockBaseHealth*RockHealthScale());
}

double ProductionTreeHealth::RockMaxHealthForOre(const FString& OreDefinition)
{
    double Base=RockBaseHealth;
    if(OreDefinition==TEXT("iron_ore")||OreDefinition==TEXT("copper_ore"))Base=75.;
    else if(OreDefinition==TEXT("silver_ore"))Base=95.;
    else if(OreDefinition==TEXT("gold_ore"))Base=115.;
    else if(OreDefinition==TEXT("magic_crystal_ore"))Base=120.;
    return FMath::Max(1.,Base*RockHealthScale());
}

double ProductionTreeHealth::RockHealthForSize(const FVector& Size,const FString& OreDefinition)
{
    // A long thin ledge should not cost as much work as a solid block of the same span.
    const double Diameter=FMath::Pow(FMath::Max(1.,Size.X*Size.Y*Size.Z),1./3.);
    const double EffectiveCm=.35*Size.GetMax()+.65*Diameter;
    const double StoneHP=FMath::Clamp(20.+.40*EffectiveCm,36.,180.);
    return FMath::Max(1.,FMath::RoundToDouble(StoneHP*RockMaxHealthForOre(OreDefinition)/RockBaseHealth));
}

double ProductionTreeHealth::RockHealthScale()
{
    return FMath::Clamp(double(RockHealthScaleCVar.GetValueOnGameThread()),.05,100.);
}

double ProductionTreeHealth::HitCountDamageMultiplier(int32 HitsAdd)
{
    const int32 Factory=FMath::Max(1,FProductionResource::RequiredHits);
    return double(Factory)/double(FMath::Max(1,Factory+HitsAdd));
}
double ProductionTreeHealth::StrikeDamage(const FProductionToolStats& Stats)
{
    // Attack, upgrades and enchants are already included in the final panel.
    const double Factor=HitCountDamageMultiplier(Stats.HarvestHitsAdd);
    if(Stats.bPickaxe)
    {
        const auto& D=Stats.Damage;
        const double Physical=FMath::Max(0.,D.BasePhysical+D.AddedPhysical);
        const double Magic=FMath::Max(0.,D.BaseMagic+D.AddedMagic);
        return FMath::Max(1.,FMath::RoundToDouble((8.+.8*Physical+.4*Magic)*Factor));
    }
    return FMath::Max(1.,Stats.Damage.Total()*Factor);
}

int32 ProductionTreeHealth::SwingsToFell(double RemainingHealth,double Damage)
{
    if(RemainingHealth<=0.)return 0;
    return FMath::Max(1,FMath::CeilToInt(RemainingHealth/FMath::Max(1e-6,Damage)));
}
