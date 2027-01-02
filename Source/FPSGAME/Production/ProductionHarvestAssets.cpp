#include "ProductionHarvestAssets.h"
#include "../WorldGeneration/EastRiverRoad.h"
#include "../WorldGeneration/ForestStaticTreeHarvest.h"

namespace ProductionHarvestAssets
{
bool IsMaterial(const FString& Definition)
{
    return Definition==TEXT("wood")||Definition==TEXT("stone")||Definition==TEXT("stone_material")||Definition==TEXT("iron_ore")||
        Definition==TEXT("copper_ore")||Definition==TEXT("silver_ore")||Definition==TEXT("platinum_ore")||Definition==TEXT("gold_ore")||
        Definition==TEXT("magic_crystal_ore")||
        Definition==TEXT("leadOre")||Definition==TEXT("sulfurOre")||Definition==TEXT("sulfurCake")||Definition==TEXT("tungstenOre")||
        IsSmeltingIngot(Definition); // 金属锭、硫磺饼与弹药原矿共用落地物理、拾取与稀有度表现。
}
/** Explicit ore and ingot families; new ingots can carry their own authored geometry. */
static bool IsSmeltingOre(const FString& D){return D==TEXT("iron_ore")||D==TEXT("copper_ore")||D==TEXT("silver_ore")||D==TEXT("platinum_ore")||D==TEXT("gold_ore")||D==TEXT("magic_crystal_ore")||D==TEXT("leadOre")||D==TEXT("sulfurOre")||D==TEXT("tungstenOre");}
bool IsSmeltingIngot(const FString& D){return D==TEXT("ironIngot")||D==TEXT("copperIngot")||D==TEXT("steelIngot")||D==TEXT("silverIngot")||D==TEXT("platinumIngot")||D==TEXT("goldIngot")||D==TEXT("magicCrystalIngot");}
FSoftObjectPath PickupMesh(const FString& Definition,int32 Variant)
{
    if(Definition==TEXT("stone_material"))
        return FSoftObjectPath(TEXT("/Game/Items/StoneMaterial20261219/SM_StoneMaterial.SM_StoneMaterial"));
    if(Definition==TEXT("steelIngot"))
        return FSoftObjectPath(TEXT("/Game/Items/CraftingMaterialTiers20261026/SM_Ingot_Steel.SM_Ingot_Steel"));
    if(Definition==TEXT("platinumIngot"))
        return FSoftObjectPath(TEXT("/Game/Items/CraftingMaterialTiers20261026/SM_Ingot_Platinum.SM_Ingot_Platinum"));
    if(Definition==TEXT("magic_crystal_ore"))
        return FSoftObjectPath(TEXT("/Game/Items/Smelting/Ore/SM_MagicCrystalOre.SM_MagicCrystalOre"));
    if(Definition==TEXT("sulfurCake"))
        return FSoftObjectPath(TEXT("/Game/Items/Smelting/Ingot/SM_SulfurCake.SM_SulfurCake"));
    if(Definition==TEXT("wood"))
    {
        (void)Variant;
        return FSoftObjectPath(TEXT("/Game/Items/HarvestTimber/SM_PoplarLog_Solid_A.SM_PoplarLog_Solid_A"));
    }
    if(IsSmeltingOre(Definition))   // 矿石借用强化石晶体网格（用户 2026-09-24 定案），材质按矿种覆写
        return FSoftObjectPath(TEXT("/Game/Items/EnhancementMaterials/enhancement_stone/SM_enhancement_stone.SM_enhancement_stone"));
    if(IsSmeltingIngot(Definition)) // 金属锭＝Blender 铸造块（SM_Ingot 由 Tools/Smelting 管线产出）
        return FSoftObjectPath(TEXT("/Game/Items/Smelting/Ingot/SM_Ingot.SM_Ingot"));
    return FSoftObjectPath(TEXT("/Game/RuralAustralia/StaticMeshes/Rocks/Rock_S_02/SM_Rock_S_02.SM_Rock_S_02"));
}
FSoftObjectPath PickupMaterial(const FString& Definition)
{
    if(Definition==TEXT("steelIngot"))
        return FSoftObjectPath(TEXT("/Game/Items/CraftingMaterialTiers20261026/MI_Ingot_Steel.MI_Ingot_Steel"));
    if(Definition==TEXT("platinumIngot"))
        return FSoftObjectPath(TEXT("/Game/Items/CraftingMaterialTiers20261026/MI_Ingot_Platinum.MI_Ingot_Platinum"));
    if(Definition==TEXT("sulfurCake"))
        return FSoftObjectPath(TEXT("/Game/Items/Smelting/Ingot/MI_sulfurCake.MI_sulfurCake"));
    if(IsSmeltingIngot(Definition))
        return FSoftObjectPath(FString::Printf(TEXT("/Game/Items/Smelting/Ingot/MI_%s.MI_%s"),*Definition,*Definition));
    if(IsSmeltingOre(Definition))
        return FSoftObjectPath(FString::Printf(TEXT("/Game/Items/Smelting/Ore/MI_%s.MI_%s"),*Definition,*Definition));
    return FSoftObjectPath();
}
bool IsIconSubject(const FString& Definition)
{
    // 木材已有离线渲染的 1x2 竖幅目录图，全部金属锭已统一为 2x1 俯视角离线 AgX PNG
    // （Tools/Smelting/render_unified_ingot_icons_v2.py），不再进入运行时 3D SceneCapture 通道，
    // 彻底消除背包格子与工作台出现两套图标的问题；其余矿石/石块仍按 1x1 方格规则处理。
    return IsMaterial(Definition)&&!IsSmeltingIngot(Definition)&&Definition!=TEXT("wood")
        &&Definition!=TEXT("platinum_ore")&&Definition!=TEXT("magic_crystal_ore")
        &&Definition!=TEXT("leadOre")&&Definition!=TEXT("sulfurOre")&&Definition!=TEXT("sulfurCake")&&Definition!=TEXT("tungstenOre");
}
int32 TreeVariant(const FSoftObjectPath& Tree)
{
    const int32 RoadForm=EastRiverRoad::CanopyForm(Tree);
    if(RoadForm!=INDEX_NONE)return 4+RoadForm; // Shared broadleaf cut profiles and stump fittings.
    for(int32 Index=0;Index<4;++Index)
    {
        if(Tree.GetAssetName()==FString::Printf(TEXT("SK_BlackPoplarPCG_%c"),TEXT('A')+Index))return Index;
        if(Tree.GetAssetName()==FString::Printf(TEXT("SK_Beech_%c"),TEXT('A')+Index))return 4+Index;
    }
    return INDEX_NONE;
}
static FSoftObjectPath BeechPart(const TCHAR* Prefix,int32 Variant)
{
    const FString Name=FString::Printf(TEXT("%s_%c"),Prefix,TEXT('A')+Variant-4);
    return FSoftObjectPath(FString::Printf(TEXT("/Game/Items/HarvestTimber/Beech/%s.%s"),*Name,*Name));
}
FSoftObjectPath Stump(int32 Variant)
{
    if(Variant>=4&&Variant<TreeVariantCount)return BeechPart(TEXT("SM_CutStump"),Variant);
    const TCHAR Letter=TEXT('A')+FMath::Clamp(Variant,0,3);
    return FSoftObjectPath(FString::Printf(TEXT("/Game/Items/HarvestTimber/SM_CutStump_%c.SM_CutStump_%c"),Letter,Letter));
}
FSoftObjectPath FallingMesh(int32 Variant)
{
    if(Variant>=4&&Variant<TreeVariantCount)return BeechPart(TEXT("SK_CutUpper"),Variant);
    const TCHAR Letter=TEXT('A')+FMath::Clamp(Variant,0,3);
    return FSoftObjectPath(FString::Printf(TEXT("/Game/Items/HarvestTimber/SK_CutUpper_%c.SK_CutUpper_%c"),Letter,Letter));
}
FSoftObjectPath CutProfile(int32 Variant)
{
    if(Variant>=4&&Variant<TreeVariantCount)return BeechPart(TEXT("DA_TreeCut"),Variant);
    const TCHAR Letter=TEXT('A')+FMath::Clamp(Variant,0,3);
    return FSoftObjectPath(FString::Printf(TEXT("/Game/Items/HarvestTimber/DA_TreeCut_%c.DA_TreeCut_%c"),Letter,Letter));
}
FSoftObjectPath CutCap(int32 Variant)
{
    if(Variant>=4&&Variant<TreeVariantCount)return BeechPart(TEXT("SM_CutCap"),Variant);
    // 2026-09-26 用户反馈"倒下的树断面中空"：封盖网格由
    // Tools/Production/build_tree_cut_caps.py 从 SM_CutUpper_* 按切口材质提取（单槽 M_FallingCutEnd，
    // 顶点在树本地坐标、切面 Z=42），贴在倒树断口上闭合。
    const TCHAR Letter=TEXT('A')+FMath::Clamp(Variant,0,3);
    return FSoftObjectPath(FString::Printf(TEXT("/Game/Items/HarvestTimber/SM_CutCap_%c.SM_CutCap_%c"),Letter,Letter));
}
FSoftObjectPath FallingMaterial(int32 Slot,int32 Variant)
{
    if(Variant>=4&&Variant<TreeVariantCount&&Slot<2)
        return FSoftObjectPath(Slot==0?
            TEXT("/Game/Items/HarvestTimber/Beech/MI_FallingBeech_Bark.MI_FallingBeech_Bark"):
            TEXT("/Game/Items/HarvestTimber/Beech/MI_FallingBeech_Foliage.MI_FallingBeech_Foliage"));
    // 2026-09-26 三角碎片修复后的默认口径：倒树上半段用原树网格，切口靠 material-space 遮罩，
    // 因此槽 0/1 指向上一代那套带 `step(H,P.z)` 的 M_FallingPoplar 实例（使用标志齐全）。
    // 槽 2 仍是重制路径的断面材质，供 fps.Harvest.TreeFallUseSourceMesh 0 时对照使用。
    if(Slot==2)return FSoftObjectPath(TEXT("/Game/Items/HarvestTimber/M_FallingCutEnd.M_FallingCutEnd"));
    return FSoftObjectPath(Slot==0?TEXT("/Game/Items/HarvestTimber/MI_FallingPoplar_Bark.MI_FallingPoplar_Bark"):
        TEXT("/Game/Items/HarvestTimber/MI_FallingPoplar_Foliage.MI_FallingPoplar_Foliage"));
}
FSoftObjectPath TreeSound(bool Landing)
{
    return FSoftObjectPath(Landing?TEXT("/Game/Items/HarvestTimber/S_TreeLanding.S_TreeLanding"):
        TEXT("/Game/Items/HarvestTimber/S_TreeCrack.S_TreeCrack"));
}
FSoftObjectPath Destruction(bool Wood)
{
    return FSoftObjectPath(Wood?
        TEXT("/Game/Realistic_Starter_VFX_Pack_Vol2/Particles/Destruction/P_Destruction_Wood.P_Destruction_Wood"):
        TEXT("/Game/Realistic_Starter_VFX_Pack_Vol2/Particles/Destruction/P_Destruction_Concrete.P_Destruction_Concrete"));
}
FSoftObjectPath Leaves(){return FSoftObjectPath(TEXT("/Game/RuralAustralia/Effects/FallingLeaves/FX_FallingLeaves.FX_FallingLeaves"));}
FSoftObjectPath Debris(){return FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/WhiteCliffs/Meshes/Fractures/SM_QuarryChip04.SM_QuarryChip04"));}
FSoftObjectPath RockPowder(){return FSoftObjectPath(TEXT("/Game/Items/ProductionTools/StoneBreakDust/M_StonePowder.M_StonePowder"));}
static const TArray<FSoftObjectPath>& RockSounds(bool bDepleted)
{
    static const TArray<FSoftObjectPath> Hits={
        FSoftObjectPath(TEXT("/Game/Items/ProductionTools/StoneBreakDust/Audio/SW_Stone_Hit_B.SW_Stone_Hit_B")),
        FSoftObjectPath(TEXT("/Game/Items/ProductionTools/StoneBreakDust/Audio/SW_Stone_Hit_C.SW_Stone_Hit_C"))};
    static const TArray<FSoftObjectPath> Breaks={
        FSoftObjectPath(TEXT("/Game/Items/ProductionTools/StoneBreakDust/Audio/SW_Stone_Break_A.SW_Stone_Break_A")),
        FSoftObjectPath(TEXT("/Game/Items/ProductionTools/StoneBreakDust/Audio/SW_Stone_Break_B.SW_Stone_Break_B")),
        FSoftObjectPath(TEXT("/Game/Items/ProductionTools/StoneBreakDust/Audio/SW_Stone_Break_C.SW_Stone_Break_C")),
        FSoftObjectPath(TEXT("/Game/Items/ProductionTools/StoneBreakDust/Audio/SW_Stone_Break_D.SW_Stone_Break_D"))};
    return bDepleted?Breaks:Hits;
}
FSoftObjectPath RockSound(bool bDepleted,uint32 EventSeed)
{
    const auto& Pool=RockSounds(bDepleted);
    // The shared event seed gives all listeners the same take independent of local VFX budgets.
    FRandomStream Stream(int32(EventSeed^0xa53d914bu));
    return Pool[Stream.RandHelper(Pool.Num())];
}
TArray<FSoftObjectPath> RockSoundSet()
{
    TArray<FSoftObjectPath> Paths=RockSounds(false);
    Paths.Append(RockSounds(true));
    return Paths;
}
static const TArray<FSoftObjectPath>& AxeChopSoundsPool()
{
    static const TArray<FSoftObjectPath> Takes={
        FSoftObjectPath(TEXT("/Game/Items/ProductionTools/AxeChopAudio20270102/SW_Axe_ChopWood_01.SW_Axe_ChopWood_01")),
        FSoftObjectPath(TEXT("/Game/Items/ProductionTools/AxeChopAudio20270102/SW_Axe_ChopWood_02.SW_Axe_ChopWood_02")),
        FSoftObjectPath(TEXT("/Game/Items/ProductionTools/AxeChopAudio20270102/SW_Axe_ChopWood_03.SW_Axe_ChopWood_03")),
        FSoftObjectPath(TEXT("/Game/Items/ProductionTools/AxeChopAudio20270102/SW_Axe_ChopWood_04.SW_Axe_ChopWood_04"))};
    return Takes;
}
FSoftObjectPath AxeChopSound(uint32 TakeIndex)
{
    const auto& Pool=AxeChopSoundsPool();
    return Pool[TakeIndex % uint32(Pool.Num())];
}
TArray<FSoftObjectPath> AxeChopSoundSet()
{
    return AxeChopSoundsPool();
}
FSoftObjectPath CrystalDebrisMesh(){return FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Props/SM_BlueCrystalSpider_Debris.SM_BlueCrystalSpider_Debris"));}
FSoftObjectPath CrystalShardMesh(){return FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Props/SM_BlueCrystalSpider_Shard.SM_BlueCrystalSpider_Shard"));}
FSoftObjectPath CrystalDebrisMaterial(){return FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/MI_BlueCrystalSpider_CrystalDebris.MI_BlueCrystalSpider_CrystalDebris"));}
FSoftObjectPath CrystalShardMaterial(){return FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/MI_BlueCrystalSpider_CrystalShard.MI_BlueCrystalSpider_CrystalShard"));}
FSoftObjectPath CrystalImpactSound(){return FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Audio/S_OreSpider_CrystalImpact.S_OreSpider_CrystalImpact"));}
FSoftObjectPath CrystalShatterSound(){return FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Audio/S_OreSpider_DeathShatter.S_OreSpider_DeathShatter"));}
FSoftObjectPath CrystalShatterMist(){return FSoftObjectPath(TEXT("/Game/Fluids/FluidPolish20260924/NS_IceImpactMist.NS_IceImpactMist"));}
TArray<FSoftObjectPath> LoadSet(bool Wood)
{
    TArray<FSoftObjectPath> Paths={PickupMesh(Wood?TEXT("wood"):TEXT("stone")),Wood?Destruction(true):RockPowder(),Wood?Leaves():Debris(),
        FSoftObjectPath(TEXT("/Game/Items/LootFX/M_LootBeam.M_LootBeam")),
        FSoftObjectPath(TEXT("/Game/Items/LootFX/M_LootCenter.M_LootCenter")),
        FSoftObjectPath(TEXT("/Engine/BasicShapes/Plane.Plane"))};
    if(Wood)
    {
        Paths.Append({FallingMaterial(0),FallingMaterial(1),FallingMaterial(2),TreeSound(false),TreeSound(true)});
        Paths.Append(AxeChopSoundSet());
        // 重制路径（fps.Harvest.TreeFallUseSourceMesh 0）对照用：它用网格自带的槽材质。
        Paths.Append({FSoftObjectPath(TEXT("/Game/Items/HarvestTimber/MI_CutUpper_Bark.MI_CutUpper_Bark")),
            FSoftObjectPath(TEXT("/Game/Items/HarvestTimber/MI_CutUpper_Foliage.MI_CutUpper_Foliage"))});
        Paths.Append({FallingMaterial(0,4),FallingMaterial(1,4)});
        for(int32 Variant=0;Variant<TreeVariantCount;++Variant)Paths.Append({Stump(Variant),CutProfile(Variant),CutCap(Variant)});
        ForestStaticTreeHarvest::AppendStumpPreloadPaths(Paths);
    }
    else
    {
        // 矿石晶体网格、魔晶矿与五种矿石材质以及蓝晶碎裂特效/音效一并预载，避免首次采集卡顿或灰材质。
        Paths.AddUnique(PickupMesh(TEXT("iron_ore")));
        Paths.AddUnique(PickupMesh(TEXT("magic_crystal_ore")));
        Paths.AddUnique(PickupMesh(TEXT("sulfurCake")));
        for(const TCHAR* Ore:{TEXT("iron_ore"),TEXT("copper_ore"),TEXT("silver_ore"),TEXT("platinum_ore"),TEXT("gold_ore"),TEXT("magic_crystal_ore"),TEXT("leadOre"),TEXT("sulfurOre"),TEXT("sulfurCake"),TEXT("tungstenOre")})
            if(const FSoftObjectPath Mat=PickupMaterial(Ore);Mat.IsValid())Paths.AddUnique(Mat);
        Paths.AddUnique(CrystalDebrisMesh());
        Paths.AddUnique(CrystalShardMesh());
        Paths.AddUnique(CrystalDebrisMaterial());
        Paths.AddUnique(CrystalShardMaterial());
        Paths.AddUnique(CrystalImpactSound());
        Paths.AddUnique(CrystalShatterSound());
        Paths.AddUnique(CrystalShatterMist());
    }
    return Paths;
}
}
