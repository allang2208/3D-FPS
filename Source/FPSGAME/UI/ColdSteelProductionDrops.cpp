#include "ColdSteelStatusModel.h"
#include "../FPSGAMECharacter.h"
#include "../Dungeons/DungeonRoomSubsystem.h"
#include "../Dungeons/MineCavernOreCluster.h"
#include "../Production/ProductionResource.h"
#include "../Development/DevelopmentEnvironmentObject.h"
#include "../Production/ProductionHarvestAssets.h"
#include "../Production/ProductionToolEnhance.h"
#include "../Production/ProductionToolStats.h"
#include "../Production/ProductionTreeFallPlan.h"
#include "../WorldGeneration/TemperateHillsWorld.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"

bool UColdSteelStatusModel::StageProductionDrops(FColdSteelProfile& State,const FProductionResource& Target,TArray<FString>& Ids,const FProductionToolStats& ToolStats)
{
    auto* World = Target.World.Get();
    const auto* DevelopmentObject = Target.DevelopmentObject.Get();
    const auto* CavernCluster = Target.CavernCluster.Get();
    if (!DevelopmentObject && !CavernCluster && (!World || !World->WorldId.IsValid())) return false;
    FVector Forward=Target.Direction;Forward.Z=0;if(!Forward.Normalize())Forward=FVector::ForwardVector;
    const FVector Side=FVector::CrossProduct(FVector::UpVector,Forward);
    // 树桩（bStump）没有倒树轴向：不做倒树计划，掉落像岩块那样绕目标散落。
    const bool bTreeFall=Target.Layer==0&&!Target.bStump;
    const FProductionTreeFallPlan Fall=bTreeFall?FProductionTreeFallPlan::Make(Target):FProductionTreeFallPlan();
    const FVector FallenAxis=FQuat(Fall.Axis,FMath::DegreesToRadians(Fall.LandingAngle)).RotateVector(FVector::UpVector);
    FRandomStream Random(Target.Seed);int32 Index=0;
    TArray<FString> RewardDefinitions;Target.Rewards.GetKeys(RewardDefinitions);RewardDefinitions.Sort();
    // 矿镐与伐木斧幸运挂饰（2026-12-20）：触发额外产出概率时，为对应主采集物额外 +1 个（含矿岩脉给对应矿石 +1，纯石块给石头 +1，伐木给木材 +1），不整份翻倍。
    const bool bSingleExtraTool=ToolStats.bPickaxe||ToolStats.bAxe;
    const bool bBonusTriggered=ToolStats.BonusHarvestChance>0.&&FMath::FRand()<float(ToolStats.BonusHarvestChance);
    FString PrimarySingleReward;
    if(bSingleExtraTool&&bBonusTriggered)
    {
        for(const auto& Definition:RewardDefinitions)
            if(Definition!=TEXT("stone")&&Definition!=TEXT("stone_material")){PrimarySingleReward=Definition;break;}
        if(PrimarySingleReward.IsEmpty()&&!RewardDefinitions.IsEmpty())PrimarySingleReward=RewardDefinitions[0];
    }
    auto PlaceGroundDrop=[&](FColdSteelItem& Item,FVector Position,float ZLift,float YawSpread)->bool
    {
        FVector Normal=FVector::UpVector;
        if (DevelopmentObject)
        {
            FHitResult Floor;
            if (!DevelopmentObject->FindGround(Position, Floor)
                && !DevelopmentObject->FindGround(Target.Transform.GetLocation(), Floor))
            { Message=TEXT("附近没有可放置掉落物的地面"); return false; }
            Position = Floor.ImpactPoint;
            Normal = Floor.ImpactNormal;
            StampProductionDrop(Item);
        }
        else if (CavernCluster)
        {
            FHitResult Floor;
            FCollisionQueryParams TraceParams(SCENE_QUERY_STAT(CavernOreDropGround), true, CavernCluster);
            const UWorld* Scene = GetWorld();
            const bool bHit = Scene && (
                Scene->LineTraceSingleByChannel(Floor, Position + FVector(0,0,160), Position - FVector(0,0,260), ECC_Visibility, TraceParams) ||
                Scene->LineTraceSingleByChannel(Floor, Target.Transform.GetLocation() + FVector(0,0,160), Target.Transform.GetLocation() - FVector(0,0,260), ECC_Visibility, TraceParams));
            if (bHit)
            {
                Position = Floor.ImpactPoint;
                Normal = Floor.ImpactNormal;
            }
            else
            {
                Position = Target.Transform.GetLocation();
                Normal = FVector::UpVector;
            }
            Item.HarvestWorldId.Invalidate();
        }
        else
        {
            Normal=World->SurfaceNormal(Position.X,Position.Y);
            if(Normal.Z<.65f){Position=Target.Transform.GetLocation()+Side*(Index*35);Normal=World->SurfaceNormal(Position.X,Position.Y);}
            Position.Z=World->Height(Position.X,Position.Y);
            Item.HarvestWorldId=World->WorldId;
        }
        Position.Z += ZLift;
        const float Yaw=Forward.Rotation().Yaw+Random.FRandRange(-YawSpread,YawSpread);
        Item.WorldRotation=(FQuat::FindBetweenNormals(FVector::UpVector,Normal)*FRotator(0,Yaw,0).Quaternion()).Rotator();
        Item.Place=2;Item.Cell=-1;Item.Position=Position;
        Item.Map=RuntimePawn()?UDungeonRoomSubsystem::LogicalMap(RuntimePawn()):UGameplayStatics::GetCurrentLevelName(this,true);
        if (Item.HarvestWorldId.IsValid() || GetWorld()->GetNetMode()!=NM_Standalone) Ids.Add(Item.InstanceId);
        State.Items.Add(MoveTemp(Item));++Index;
        return true;
    };
    // 一份完整收获：产出倍率作用在出厂数量上，木材仍按根散落、石材／矿石仍是一个堆叠拾取物。
    auto StageSet=[&](bool bApplySingleBonus)
    {
        for(const auto& Definition:RewardDefinitions)
        {
            const int64 Extra=(bApplySingleBonus&&Definition==PrimarySingleReward)?1:0;
            const int64 Amount=ColdSteelTool::Yield(Target.Rewards[Definition],ToolStats)+Extra;
            // Four short logs; stone/ore stacks stay small without multiplying physics by count.
            const int32 Pieces=Definition==TEXT("wood")?int32(Amount):1;
            for(int32 N=0;N<Pieces;++N)
            {
                auto Item=CreateItem(Definition,Definition==TEXT("wood")?1:Amount);
                if(Item.Data.IsEmpty()){Message=TEXT("材料目录缺失，原资源保留");return false;}
                Item.bFreshMinedIron = (World || CavernCluster) && !DevelopmentObject && Target.Layer==1 && Definition==TEXT("iron_ore");
                FVector Position=Target.Transform.GetLocation();
                if(bTreeFall)Position=Fall.Pivot+FallenAxis*(90+Index*95)+Side*Random.FRandRange(-22,22);
                else Position+=FVector(Random.FRandRange(-65,65),Random.FRandRange(-65,65),0);
                // New logs are authored along local +X, with complete end caps.
                const float YawSpread=bTreeFall?9.f:(Target.bStump?40.f:180.f);
                if(!PlaceGroundDrop(Item,Position,bTreeFall?28.f:45.f,YawSpread))return false;
            }
        }
        return true;
    };
    if(!StageSet(bSingleExtraTool&&bBonusTriggered))return false;
    // 非矿镐/伐木斧工具沿用原有整份额外产出规则。
    if(!bSingleExtraTool&&bBonusTriggered&&!StageSet(false))return false;
    // 伐木斧两段式高级木芯掉落（2026-12-20）：仅砍倒完整树木（!bStump）时判定；
    // 先按强化等级判总掉率，再按阶级权重抽取木芯，若佩戴幸运挂饰则有机会再追加 +1 块同款木芯。
    if(ToolStats.bAxe&&bTreeFall)
    {
        int32 CoreCount=0;
        const FString CoreDef=ColdSteelToolEnhance::RollWoodCoreDrop(
            TEXT("tool_axe"),ToolStats.EnhanceLevel,ToolStats.BonusHarvestChance,CoreCount);
        if(!CoreDef.IsEmpty()&&CoreCount>0)
        {
            for(int32 C=0;C<CoreCount;++C)
            {
                auto CoreItem=CreateItem(CoreDef,1);
                if(CoreItem.Data.IsEmpty())break;
                const FVector CorePos=Fall.Pivot+FallenAxis*(105+C*48)+Side*(C==0?38.f:-38.f);
                if(!PlaceGroundDrop(CoreItem,CorePos,16.f,35.f))return false;
            }
        }
    }
    if(State.Items.Num()>10000){Message=TEXT("地面物品已达存档上限，请先拾取部分材料");return false;}
    return true;
}
void UColdSteelStatusModel::StampProductionDrop(FColdSteelItem& Item) const
{
    Item.HarvestWorldId.Invalidate();
    if(!ProductionHarvestAssets::IsMaterial(Item.Definition))return;
    for(TActorIterator<ATemperateHillsWorld> It(GetWorld());It;++It)
        if(It->WorldId.IsValid()){Item.HarvestWorldId=It->WorldId;break;}
}
