#include "ClearwaterRain.h"
#include "ClearwaterSamples.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace ClearwaterRain
{
bool Active(const UWorld* World)
{
    static const bool bRollout=!FParse::Param(FCommandLine::Get(),TEXT("CWSamplesOnly"));
    if (!World||!bRollout||!ClearwaterSamples::Enabled()||World->GetNetMode()==NM_DedicatedServer||!World->IsGameWorld())return false;
    return !World->GetMapName().Contains(TEXT("GodSpace"));
}

// Only replace these exact saved packages, never a shared master on a different asset.
// Keep the original on a missing package. Existing dynamic instances belong to their caller.
UMaterialInterface* Select(const UWorld* World, UMaterialInterface* Original)
{
    if (!Original||!Active(World)||Original->IsA<UMaterialInstanceDynamic>())return Original;
    static const TMap<FString,FString> Paths={
        {TEXT("/Game/Fluids/RiverPilot20260923/M_RiverPilot.M_RiverPilot"),TEXT("/Game/Fluids/ClearwaterV2Rain/M_CWR_Stream.M_CWR_Stream")},
        {TEXT("/Game/Fluids/ClearwaterV2/M_CW2_Stream.M_CW2_Stream"),TEXT("/Game/Fluids/ClearwaterV2Rain/M_CWR_Stream.M_CWR_Stream")},
        {TEXT("/Game/Fluids/ClearwaterV2/MI_CW2_Spring.MI_CW2_Spring"),TEXT("/Game/Fluids/ClearwaterV2Rain/MI_CWR_Spring.MI_CWR_Spring")},
        {TEXT("/Game/Fluids/ClearwaterV2/MI_CW2_Cup.MI_CW2_Cup"),TEXT("/Game/Fluids/ClearwaterV2Rain/MI_CWR_Cup.MI_CWR_Cup")},
        {TEXT("/Game/WorldGeneration/TemperateHills/WetForest/M_ForestPond.M_ForestPond"),TEXT("/Game/Fluids/ClearwaterV2Rain/M_CWR_Pond.M_CWR_Pond")},
        {TEXT("/Game/Dungeons/HedgeMaze/PlanA32/Materials/MI_HM_A32_ClearwaterFont.MI_HM_A32_ClearwaterFont"),TEXT("/Game/Fluids/ClearwaterV2Rain/MI_CWR_Basin.MI_CWR_Basin")},
        {TEXT("/Game/Props/RomanFountain20260917/Materials/M_FountainWaveWaterV3.M_FountainWaveWaterV3"),TEXT("/Game/Fluids/ClearwaterV2Rain/M_CWR_Fountain.M_CWR_Fountain")},
        {TEXT("/Game/Dungeons/HedgeMaze/Materials/MI_HM_V15_GothicFountainWater.MI_HM_V15_GothicFountainWater"),TEXT("/Game/Fluids/ClearwaterV2Rain/MI_CWR_Gothic.MI_CWR_Gothic")},
        {TEXT("/Game/Props/RomanFountain20260917/Materials/MIC_FountainWaveWater.MIC_FountainWaveWater"),TEXT("/Game/Fluids/ClearwaterV2Rain/MI_CWR_Roman.MI_CWR_Roman")},
        {TEXT("/Game/Clearwater/MI_ClearwaterWater.MI_ClearwaterWater"),TEXT("/Game/Fluids/ClearwaterV2Rain/MI_CWR_Clear.MI_CWR_Clear")},
        {TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R4_SinkholeGrotto/Materials/MI_CAV_R4_SubterraneanLake.MI_CAV_R4_SubterraneanLake"),TEXT("/Game/Fluids/ClearwaterV2Rain/MI_CWR_Lake.MI_CWR_Lake")},
        {TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/MI_CAV_M16_PumpTroughWater.MI_CAV_M16_PumpTroughWater"),TEXT("/Game/Fluids/ClearwaterV2Rain/MI_CWR_Trough.MI_CWR_Trough")},
        {TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/MI_CAV_M16_FlowingCanalWater.MI_CAV_M16_FlowingCanalWater"),TEXT("/Game/Fluids/ClearwaterV2Rain/MI_CWR_Canal.MI_CWR_Canal")},
        {TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/MI_CAV_BrookFlow_Transverse.MI_CAV_BrookFlow_Transverse"),TEXT("/Game/Fluids/ClearwaterV2Rain/MI_CWR_Brook.MI_CWR_Brook")},
        {TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/MI_CAV_BrookFlow_Terrace.MI_CAV_BrookFlow_Terrace"),TEXT("/Game/Fluids/ClearwaterV2Rain/MI_CWR_Terrace.MI_CWR_Terrace")},
        {TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/ThemeRooms/Materials/MI_CAV_T4_TailraceWater.MI_CAV_T4_TailraceWater"),TEXT("/Game/Fluids/ClearwaterV2Rain/MI_CWR_Tailrace.MI_CWR_Tailrace")},
        {TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R12_MineBossArena/Materials/MI_CAV_R12_BossMoatWater.MI_CAV_R12_BossMoatWater"),TEXT("/Game/Fluids/ClearwaterV2Rain/MI_CWR_Moat.MI_CWR_Moat")},
        {TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/ThemeRooms/Materials/MI_CAV_T2_DrippingPuddleWater.MI_CAV_T2_DrippingPuddleWater"),TEXT("/Game/Fluids/ClearwaterV2Rain/MI_CWR_Drips.MI_CWR_Drips")},
        {TEXT("/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/M_CarpenterWashWater.M_CarpenterWashWater"),TEXT("/Game/Fluids/ClearwaterV2Rain/M_CWR_Wash.M_CWR_Wash")},
        {TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/ThemeRooms/Materials/M_CAV_T4_WaterfallCataract.M_CAV_T4_WaterfallCataract"),TEXT("/Game/Fluids/ClearwaterV2Rain/M_CWR_Falls.M_CWR_Falls")},
        {TEXT("/Game/Props/RomanFountain20260917/OverflowV8/M_FountainOverflowNearV8.M_FountainOverflowNearV8"),TEXT("/Game/Fluids/ClearwaterV2Rain/M_CWR_Overflow.M_CWR_Overflow")},
        {TEXT("/Game/Props/RomanFountain20260917/OverflowV8/M_FountainOverflowFarV8.M_FountainOverflowFarV8"),TEXT("/Game/Fluids/ClearwaterV2Rain/M_CWR_Sheet.M_CWR_Sheet")},
        {TEXT("/Game/Dungeons/AtmosphereV2/GateWater/Materials/M_Dungeon_ShallowPuddle.M_Dungeon_ShallowPuddle"),TEXT("/Game/Fluids/ClearwaterV2Rain/M_CWR_Puddle.M_CWR_Puddle")},
        {TEXT("/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_CAV_KarstSpringWater.M_CAV_KarstSpringWater"),TEXT("/Game/Fluids/ClearwaterV2Rain/M_CWR_Karst.M_CWR_Karst")},
    };
    if (const auto* Target=Paths.Find(Original->GetPathName()))
    {
        if(auto* Loaded=LoadObject<UMaterialInterface>(nullptr,**Target))return Loaded;
    }
    return Original;
}
void Apply(UStaticMeshComponent* Component, int32 Slot)
{
    if(!Component||!Component->GetStaticMesh()||Slot<0||Slot>=Component->GetNumMaterials())return;
    auto* Source=Component->GetMaterial(Slot);
    auto* Target=Select(Component->GetWorld(),Source);
    if(Target&&Target!=Source) Component->SetMaterial(Slot,Target);
}

bool HasPatch(FName Material)
{
    static const TSet<FName> Supported={
        TEXT("M_CWR_Stream"),TEXT("M_CWR_Spring"),TEXT("M_CWR_Cup"),TEXT("M_CWR_Fountain"),
        TEXT("M_CWR_Pond"),TEXT("M_CWR_Puddle"),TEXT("M_CWR_Clear"),TEXT("M_CWR_Wash"),TEXT("M_CWR_Basin"),
        TEXT("M_CWR_Lake"),TEXT("M_CWR_Canal"),TEXT("M_CWR_Drips"),TEXT("M_CWR_Karst")
    };
    return Supported.Contains(Material);
}
}
