#pragma once
#include "CoreMinimal.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "VoxelBuildTypes.generated.h"

// An invalid Volume identifies the original world-aligned voxel lattice.
USTRUCT()
struct FVoxelBuildKey
{
    GENERATED_BODY()
    UPROPERTY() FGuid Volume;
    UPROPERTY() FIntVector Cell=FIntVector::ZeroValue;
    bool operator==(const FVoxelBuildKey& Other) const {return Volume==Other.Volume&&Cell==Other.Cell;}
    friend uint32 GetTypeHash(const FVoxelBuildKey& Key){return HashCombine(GetTypeHash(Key.Volume),GetTypeHash(Key.Cell));}
};

USTRUCT()
struct FVoxelSavedCell
{
    GENERATED_BODY()
    UPROPERTY() FIntVector Position=FIntVector::ZeroValue;
    UPROPERTY() FName Material;
};

USTRUCT()
struct FVoxelFreeVolume
{
    GENERATED_BODY()
    UPROPERTY() FGuid Id;
    UPROPERTY() FVector Origin=FVector::ZeroVector;
    UPROPERTY() TMap<FIntVector,FName> Cells;
};

struct FVoxelEditCell
{
    FIntVector Position;
    FName Before;
    FName After;
    FGuid Volume;
    // 2026-10-15 屋顶楔形格：0=整格立方体；非 0=按 VoxelCut 编码的对角切割（放置/撤销前后各一份）。
    uint8 ShapeBefore=0;
    uint8 ShapeAfter=0;
};

/** 楔形格切割编码（2026-10-15，调研定案：占位场加对角切割平面，而非换网格资产）。
 *  bit0-1 方向（屋顶面朝哪边爬高）：1=+X 2=-X 3=+Y 4=-Y（0 保留=整格立方体——
 *  方向必须 1 起编，否则 +X 45° 的编码与"无切割"冲突）；bit2-3 坡型：
 *  0=45°整格（0→20cm）；1=26.57°下半格（0→10）；2=26.57°上半格（10→20）；
 *  3=帐篷双切（2026-10-16 屋脊压条）：同时被两侧 45° 面切出屋脊帽断面，
 *  Dir 1/2=脊线沿 Y（z<=min(lx,20-lx)），Dir 3/4=脊线沿 X（z<=min(ly,20-ly)）。
 *  同一坡刷的对角格序列用一致的切割后，各格的实心半格恰好拼成一张连续斜面
 *  （45°: lz<=lx 跨格即 z=x 平面；26°: 下格 lz<=.5lx + 上格 lz<=10+.5lx 拼成 z=x/2 平面）。
 *  切割只进渲染场与凸碰撞。2026-10-19 第三轮（用户指定一层薄壳）：45° 坡只放坡面
 *  顶格（1×5=5 格，2×5=10 格），下方不填实心楼梯；同向 pattern0 楔形顶格沿坡向
 *  只共棱，支撑图补一条名义 20×20 cm 的共面坡棱接缝承重。单层切割在台阶处存在
 *  固有可见缝隙；26°/山墙/金字塔仍走"实心支撑 + 顶格切割"。 */
namespace VoxelCut
{
    inline constexpr uint8 DirMask=0x03,PatternShift=2;
    // 值域 1..15（0 保留给"整格"）：+X 45° 编码为 1，任何真实切割都不与立方体冲突。
    inline uint8 Make(uint8 Dir,uint8 Pattern){return uint8(1+(((Dir-1)&DirMask)|(Pattern<<PatternShift)));}
    inline uint8 Dir(uint8 Cut){return uint8((((Cut-1)&DirMask))+1);}
    inline uint8 Pattern(uint8 Cut){return uint8((Cut-1)>>PatternShift);}
    /** 格内局部坐标（cm，0..20）判定实心侧。Cut=0 恒实心。 */
    inline bool Solid(uint8 Cut,double LX,double LY,double LZ)
    {
        if(!Cut)return true;
        double Rise,Base;
        switch(Pattern(Cut))
        {
        case 1:Rise=.5;Base=0.;break;              // 26° 下半格：0→10
        case 2:Rise=.5;Base=10.;break;             // 26° 上半格：10→20
        default:Rise=1.;Base=0.;break;             // 45°：0→20
        }
        if(Pattern(Cut)==3)   // 帐篷（屋脊帽）：两侧 45° 面同时切，格中心 10cm 高的脊线
            return Dir(Cut)<=2?LZ<=FMath::Min(LX,20.-LX):LZ<=FMath::Min(LY,20.-LY);
        switch(Dir(Cut))
        {
        case 1:return LZ<=Base+Rise*LX;            // +X 爬高
        case 2:return LZ<=Base+Rise*(20.-LX);      // -X
        case 3:return LZ<=Base+Rise*LY;            // +Y
        default:return LZ<=Base+Rise*(20.-LY);     // -Y
        }
    }
    /** 楔形凸包顶点（格局部 cm）：8 个立方角点，实心侧保留原角，空侧沿 Z 投影到切割面。
     *  45° 得 6 点（四底角+斜脊两角），26° 梯形得 8 点。Cut=0 回退整格盒。 */
    inline void Corners(uint8 Cut,TArray<FVector>& Out)
    {
        Out.Reset(8);
        if(!Cut){Out.Append({FVector(0,0,0),FVector(20,0,0),FVector(20,20,0),FVector(0,20,0),FVector(0,0,20),FVector(20,0,20),FVector(20,20,20),FVector(0,20,20)});return;}
        if(Pattern(Cut)==3)
        {
            // 帐篷凸包：四底角 + 脊线两端（格中心 z=10）。脊线沿 Y 或沿 X。
            const bool bAlongY=Dir(Cut)<=2;
            Out.Append({FVector(0,0,0),FVector(20,0,0),FVector(20,20,0),FVector(0,20,0)});
            if(bAlongY){Out.Append({FVector(10,0,10),FVector(10,20,10)});}
            else{Out.Append({FVector(0,10,10),FVector(20,10,10)});}
            return;
        }
        for(int32 I=0;I<8;++I)
        {
            const double LX=(I&1)?20.:0.,LY=(I&2)?20.:0.,LZ=(I&4)?20.:0.;
            if(Solid(Cut,LX,LY,LZ)){Out.Add(FVector(LX,LY,LZ));continue;}
            double Rise,Base;
            switch(Pattern(Cut)){case 1:Rise=.5;Base=0.;break;case 2:Rise=.5;Base=10.;break;default:Rise=1.;Base=0.;}
            double PlaneZ;const double D=Dir(Cut);
            if(D==1)PlaneZ=Base+Rise*LX;else if(D==2)PlaneZ=Base+Rise*(20.-LX);
            else if(D==3)PlaneZ=Base+Rise*LY;else PlaneZ=Base+Rise*(20.-LY);
            Out.Add(FVector(LX,LY,FMath::Clamp(PlaneZ,0.,20.)));
        }
    }
}

USTRUCT()
struct FVoxelBrokenBond
{
    GENERATED_BODY()
    UPROPERTY() FVoxelBuildKey A;
    UPROPERTY() FVoxelBuildKey B;
    bool operator==(const FVoxelBrokenBond& O) const {return (A==O.A&&B==O.B)||(A==O.B&&B==O.A);}
    friend uint32 GetTypeHash(const FVoxelBrokenBond& B){return GetTypeHash(B.A)^GetTypeHash(B.B);}
};

USTRUCT()
struct FVoxelDebrisCell
{
    GENERATED_BODY()
    UPROPERTY() FVoxelBuildKey Key;
    UPROPERTY() FVector Min=FVector::ZeroVector;
    UPROPERTY() FName Material;
    UPROPERTY() float Damage=0;
};

USTRUCT()
struct FVoxelFragmentSave
{
    GENERATED_BODY()
    UPROPERTY() FGuid Id;
    UPROPERTY() FTransform Transform;
    UPROPERTY() TArray<FVoxelDebrisCell> Cells;
    UPROPERTY() TSet<FVoxelBrokenBond> BrokenBonds;
    UPROPERTY() FVector Velocity=FVector::ZeroVector;
    UPROPERTY() FVector AngularVelocity=FVector::ZeroVector;
    UPROPERTY() bool bSleeping=false;
};

/** Native wall interval left beside a replacement gate, in the wall's original X coordinates. */
struct FVillageGateCut
{
    FGuid PlacedId;
    int32 Section=INDEX_NONE;
    FVector2D Remaining=FVector2D::ZeroVector;
};

// Cell is the minimum grid corner. Footprint already includes the quarter turn.
struct FVoxelBuildPrefabInstance
{
    FName Id;
    FGuid InstanceId; // v11: stable placed-piece identity; new placements never reuse a retired container.
    FIntVector Cell=FIntVector::ZeroValue;
    int32 Yaw=0;
    FIntVector Footprint=FIntVector(1,1,1);
    // Exact village pose for sockets and ground turns. Legacy quarter-turn records leave it unset.
    TOptional<FTransform> WallDockPose;
    TArray<FVillageGateCut> GateCuts;
};

/** 可冶炼构件的调色板稳定 ID（Docs/Gameplay/blast-furnace-model-20260923.md）。
 *  归属放数据而不是散落的字符串比较：交互白名单、拆除退回与面板都引用这一个键。 */
inline const FName VoxelSmeltingFurnaceId(TEXT("blast_furnace"));
inline const FName VoxelCastingStationId(TEXT("casting_station"));

struct FVoxelCastingOrder
{
    FName Recipe;
    int64 Batch=1;
    TArray<FColdSteelItem> Ingredients;
    bool bMaterialsWaived=false;
};
struct FVoxelCastingProduct
{
    FString Item;
    int64 Count=0;
    FColdSteelItem Payload;
};

/** 工作台构件的调色板稳定 ID（SourceAssets/WorkbenchBuildable20260924，面板规划
 *  Docs/UI/workbench-panel-plan-20260924.md）：E 交互与制作面板引用这一个键。 */
inline const FName VoxelWorkbenchId(TEXT("workbench_table"));
inline const FName VoxelGunWorkbenchId(TEXT("gun_workbench_table"));
inline const FName VoxelWoodworkingBenchId(TEXT("woodworking_bench"));
inline const FName VoxelTailoringBenchId(TEXT("tailoring_workbench"));
inline const FName VoxelCookingBenchId(TEXT("cooking_workbench"));
inline const FName VoxelIncineratorId(TEXT("incinerator"));

// VBX v5（只读兼容）：纯挂钟冶炼任务——今天引入 v5 后当天就升级成燃料模型，
// 老档按"挂钟全额补进度"迁移进 v6（见 AVoxelBuildWorld::Initialize）。
struct FVoxelSmeltingJobV5
{
    FIntVector Cell=FIntVector::ZeroValue;
    FName Recipe;
    int64 StartTicks=0;
};

// One in-progress ore→ingot smelting job on a placed furnace, keyed by the prefab's anchor
// cell. v6 model: ProgressSeconds accumulates only while the furnace burns; BurnStartTicks is
// the UTC start of the current burning segment (FDateTime::UtcNow().GetTicks()), 0 = stoked
// out / finished. Wall-clock segments keep counting while the game is closed, but fuel caps
// how much of a segment actually burns (settle in UColdSteelSmeltingSystem).
// v7 adds BatchCount: the job covers N×(input→output) of one recipe in one furnace, total
// time = recipe seconds × N ÷ 炉等级速度倍率（老档读入默认 1，行为与 v6 完全一致）。
struct FVoxelSmeltingJob
{
    FIntVector Cell=FIntVector::ZeroValue;
    FName Recipe;
    double ProgressSeconds=0;
    int64 BurnStartTicks=0;
    int64 BatchCount=1;
    // VBX v10: one furnace owns one nearby casting station; the receiver is a bounded buffer.
    bool bCasting=false;
    FIntVector StationCell=FIntVector::ZeroValue;
    int64 ProducedBatches=0;
    TArray<FVoxelCastingOrder> Queue;
    TArray<FVoxelCastingProduct> Products;
    int32 ActionSerial=0;
    int64 CastSerial=0;
    FName LastCastRecipe;
    int64 LastCastTicks=0;
    // v13 appended escrow extension; legacy v10-v12 binary records stay intact.
    int32 FoodEscrowVersion=0;
    TArray<FColdSteelItem> Ingredients;
    FGuid FoodClockId;
    double FoodSampleDay=0.;
    int64 FoodUtcTicks=0;
    // v14: retain campfire payment provenance across save/load and F6 toggles.
    bool bMaterialsWaived=false;
};

// Per-furnace stored fuel (seconds), independent of the job: it survives collect and can be
// topped up before starting a batch. Refunded as wood on teardown (floor(fuel/SecondsPerUnit)).
// v7 also carries the furnace upgrade level (1..VoxelFurnaceMaxLevel)：升级只加速这座炉。
// v8 adds FireStartTicks：空闲火种段起点。2026-09-24 用户截图定稿语义——炉内有存料就随挂钟
// 持续燃烧（没矿也烧，烧完即熄）；任务在烧时由任务段扣料，火种戳只跟挂钟钉住不重复扣。
// v9 adds FuelLevel/BatchLevel：升级从单轴变三轴（2026-09-24 用户"添加最大燃料槽的升级、
// 每次冶炼矿石数升级"）——Level=冶炼速度（+25%/级），FuelLevel=燃料仓上限（10 分钟×等级，
// 封顶 Lv6=60 分钟），BatchLevel=每次投料上限（5×级）。三轴独立、同成本曲线（10×当前级 铁锭）；
// 各轴封顶见 VoxelFurnaceAxisMax（速度/批量 Lv5，燃料仓 Lv6——用户 2026-09-24 数值调参定档）。
struct FVoxelFurnaceFuel
{
    FIntVector Cell=FIntVector::ZeroValue;
    double FuelSeconds=0;
    int32 Level=1;
    int64 FireStartTicks=0;
    int32 FuelLevel=1;
    int32 BatchLevel=1;
};

/** 高炉升级上限（VBX v7）：每级 +25% 冶炼速度，Lv5=+100%。 */
inline constexpr int32 VoxelFurnaceMaxLevel=5;
/** 三轴升级（VBX v9）的轴号：速度（+25%/级）/燃料仓（+10 分钟/级）/每次投料（5×级）。 */
inline constexpr int32 VoxelFurnaceAxisSpeed=0,VoxelFurnaceAxisFuelCapacity=1,VoxelFurnaceAxisBatch=2;
/** 各轴封顶（2026-09-24 数值调参）：燃料仓 5 次升级＝6 档（Lv6=60 分钟）；速度/批量仍 5 档。 */
inline constexpr int32 VoxelFurnaceAxisMax(int32 Axis)
{   return Axis==VoxelFurnaceAxisFuelCapacity?6:VoxelFurnaceMaxLevel;   }
