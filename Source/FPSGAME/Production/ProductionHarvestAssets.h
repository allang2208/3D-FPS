#pragma once
#include "CoreMinimal.h"

namespace ProductionHarvestAssets
{
    // Stable harvest variants: black poplar A-D, then beech A-D.
    inline constexpr int32 TreeVariantCount=8;
    bool IsMaterial(const FString& Definition);
    /** Shared six-tier ingot family used by pickup and furnace presentation. */
    bool IsSmeltingIngot(const FString& Definition);
    FSoftObjectPath PickupMesh(const FString& Definition,int32 Variant=0);
    /** 2026-09-24 冶炼材料建模：矿石=强化石网格×分矿种色调材质、锭=铸锭网格×金属色材质；
     *  返回该定义的材质覆写路径（无覆写＝用网格自带材质）。 */
    FSoftObjectPath PickupMaterial(const FString& Definition);
    /** 需要走图标捕获通道的生产材料。木材除外：它的目录图由
     *  Tools/HarvestTimber/render_wood_log_icon.py 从原木网格离线渲染成 1x2 竖幅，
     *  而捕获画布按 320 px/格推导时会被 256 px 下限钳宽，反而对不上格子比例。 */
    bool IsIconSubject(const FString& Definition);
    int32 TreeVariant(const FSoftObjectPath& Tree);
    FSoftObjectPath Stump(int32 Variant=0);
    FSoftObjectPath FallingMesh(int32 Variant);
    FSoftObjectPath CutProfile(int32 Variant);
    /** 切口封盖面（从重制网格按切口材质提取的单片小网格），补在倒下的树断口上。 */
    FSoftObjectPath CutCap(int32 Variant);
    FSoftObjectPath FallingMaterial(int32 Slot,int32 Variant=0);
    FSoftObjectPath TreeSound(bool Landing);
    FSoftObjectPath Destruction(bool Wood);
    FSoftObjectPath Leaves();
    FSoftObjectPath Debris();
    FSoftObjectPath RockPowder();
    FSoftObjectPath RockSound(bool bDepleted,uint32 EventSeed);
    TArray<FSoftObjectPath> RockSoundSet();
    FSoftObjectPath AxeChopSound(uint32 TakeIndex);
    TArray<FSoftObjectPath> AxeChopSoundSet();
    FSoftObjectPath CrystalDebrisMesh();
    FSoftObjectPath CrystalShardMesh();
    FSoftObjectPath CrystalDebrisMaterial();
    FSoftObjectPath CrystalShardMaterial();
    FSoftObjectPath CrystalImpactSound();
    FSoftObjectPath CrystalShatterSound();
    FSoftObjectPath CrystalShatterMist();
    TArray<FSoftObjectPath> LoadSet(bool Wood);
}
