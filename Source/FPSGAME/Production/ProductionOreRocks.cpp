#include "ProductionOreRocks.h"
#include "Engine/StaticMesh.h"

int32 ProductionOreRocks::Shape(uint32 Seed)
{
    // Independent of the mineral-selection bits; stable across cell reloads.
    FRandomStream Random(int32(Seed^0x61c88647U));
    return int32(Random.GetUnsignedInt()%ShapeCount);
}

FSoftObjectPath ProductionOreRocks::Mesh(const FString& Definition,int32 Form)
{
    const TCHAR* Mineral=Definition==TEXT("stone")?TEXT("Stone"):
        Definition==TEXT("iron_ore")?TEXT("Iron"):
        Definition==TEXT("copper_ore")?TEXT("Copper"):
        Definition==TEXT("silver_ore")?TEXT("Silver"):
        Definition==TEXT("platinum_ore")?TEXT("Platinum"):
        Definition==TEXT("gold_ore")?TEXT("Gold"):nullptr;
    if(!Mineral)return FSoftObjectPath();
    const FString Name=FString::Printf(TEXT("SM_LS_Rock_0%dA_%s"),FMath::Clamp(Form,0,ShapeCount-1),Mineral);
    return FSoftObjectPath(FString::Printf(TEXT("/Game/WorldGeneration/TemperateHills/OreRocks/%s.%s"),*Name,*Name));
}

const TArray<FSoftObjectPath>& ProductionOreRocks::AllMeshes()
{
    static const TArray<FSoftObjectPath> Paths=[]
    {
        TArray<FSoftObjectPath> Result;
        for(const FString Ore:{TEXT("stone"),TEXT("iron_ore"),TEXT("copper_ore"),TEXT("silver_ore"),TEXT("platinum_ore"),TEXT("gold_ore")})
            for(int32 Form=0;Form<ShapeCount;++Form)Result.Add(Mesh(Ore,Form));
        return Result;
    }();
    return Paths;
}

FSoftObjectPath ProductionOreRocks::CavernHostMaterial()
{
    return FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/OreRocks/MI_OreHost_Cavern.MI_OreHost_Cavern"));
}

bool ProductionOreRocks::ParseMineralFromMesh(const UStaticMesh* InMesh,FString& OutMineral)
{
    OutMineral.Reset();
    if(!InMesh)return false;
    const FString Name=InMesh->GetName();
    if(Name==TEXT("SM_SM_SulfurOreVein_V2")||Name==TEXT("SM_SM_SulfurCrystalCluster_V2"))
    {
        OutMineral=TEXT("sulfurOre");
        return true;
    }
    if(!Name.StartsWith(TEXT("SM_LS_Rock_0")))return false;
    if(Name.EndsWith(TEXT("_Stone")))return true;
    if(Name.EndsWith(TEXT("_Iron"))){OutMineral=TEXT("iron_ore");return true;}
    if(Name.EndsWith(TEXT("_Copper"))){OutMineral=TEXT("copper_ore");return true;}
    if(Name.EndsWith(TEXT("_Silver"))){OutMineral=TEXT("silver_ore");return true;}
    if(Name.EndsWith(TEXT("_Platinum"))){OutMineral=TEXT("platinum_ore");return true;}
    if(Name.EndsWith(TEXT("_Gold"))){OutMineral=TEXT("gold_ore");return true;}
    return false;
}

ProductionOreRocks::EShoreRock ProductionOreRocks::ShoreRock(const UStaticMesh* Mesh)
{
    if(!Mesh)return EShoreRock::None;
    const FName Name=Mesh->GetFName();
    EShoreRock Kind=EShoreRock::None;
    if(Name==TEXT("veqhehl_tier_2") || Name==TEXT("ulldfii_tier_2") || Name==TEXT("wfstchwaw_tier_2") ||
       Name==TEXT("venjcjyqx_tier_2") || Name==TEXT("vd4iecjva_tier_2"))Kind=EShoreRock::Boulder;
    else if(Name==TEXT("wepoefs_tier_2"))Kind=EShoreRock::Shelf;
    else if(Name==TEXT("vgincgwmw_tier_2"))Kind=EShoreRock::Cobble;
    if(Kind!=EShoreRock::None && Mesh->GetOutermost()->GetName().StartsWith(
        TEXT("/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/")))return Kind;
    return EShoreRock::None;
}

bool ProductionOreRocks::CanMineShore(const UStaticMesh& Mesh,const FTransform& Pose)
{
    const FVector Size=Mesh.GetBoundingBox().GetSize()*Pose.GetScale3D().GetAbs();
    return FMath::Max(Size.X,Size.Y)>=ShoreMinSpanCm;
}

FVector ProductionOreRocks::HarvestSize(const UStaticMesh& Mesh,const FTransform& Pose)
{
    const FBox Box=Mesh.GetBoundingBox();
    FVector Size=Box.GetSize();
    if(HasEmbeddedRoot(Mesh))Size.Z=Box.Max.Z;
    return Size*Pose.GetScale3D().GetAbs();
}

int32 ProductionOreRocks::StoneYield(const FVector& Size)
{
    const double SpanXY=FMath::Max(Size.X,Size.Y);
    if(Size.Z>=145. || SpanXY>=225.)return 5;
    if(Size.Z>=95. || SpanXY>=155.)return 4;
    return 3;
}

FString ProductionOreRocks::DisplayNameForOre(const FString& OreDefinition)
{
    if(OreDefinition==TEXT("iron_ore"))return TEXT("含铁岩块");
    if(OreDefinition==TEXT("copper_ore"))return TEXT("含铜岩块");
    if(OreDefinition==TEXT("sulfurOre"))return TEXT("硫磺矿脉");
    if(OreDefinition==TEXT("silver_ore"))return TEXT("含银岩块");
    if(OreDefinition==TEXT("platinum_ore"))return TEXT("含铂岩块");
    if(OreDefinition==TEXT("gold_ore"))return TEXT("含金岩块");
    if(OreDefinition==TEXT("magic_crystal_ore"))return TEXT("魔晶矿脉");
    return TEXT("石块");
}

namespace
{
    FVector DampOutcropNormal(const FVector& RawNormal,double FollowWeight,double MaxTiltDeg)
    {
        const FVector Up=RawNormal.GetSafeNormal();
        if(Up.Z<=0.05)return FVector::UpVector;
        FVector Blended=FMath::Lerp(FVector::UpVector,Up,FollowWeight).GetSafeNormal();
        const double CosMax=FMath::Cos(FMath::DegreesToRadians(MaxTiltDeg));
        if(Blended.Z<CosMax)
        {
            FVector Horiz(Blended.X,Blended.Y,0.0);
            if(Horiz.Normalize())
            {
                const double SinMax=FMath::Sin(FMath::DegreesToRadians(MaxTiltDeg));
                Blended=FVector(Horiz.X*SinMax,Horiz.Y*SinMax,CosMax).GetSafeNormal();
            }
            else
            {
                Blended=FVector::UpVector;
            }
        }
        return Blended;
    }
}

bool ProductionOreRocks::HasEmbeddedRoot(const UStaticMesh& Rock)
{
    FString Unused;
    const FBox Box=Rock.GetBoundingBox();
    return Box.Min.Z<=-10.0 && Box.Max.Z>15.0 && ParseMineralFromMesh(&Rock,Unused);
}

FTransform ProductionOreRocks::Placement(const UStaticMesh& Rock,uint32 Seed,
    const FVector& Ground,const FVector& Normal,bool River)
{
    return PlacementWithTier(Rock,Seed,Ground,Normal,River,false);
}

FTransform ProductionOreRocks::PlacementWithTier(const UStaticMesh& Rock,uint32 Seed,
    const FVector& Ground,const FVector& Normal,bool River,bool bHeroPillar)
{
    FRandomStream Random(int32(Seed^0xb5297a4dU));
    double Width = 0.0;
    FVector Proportion;
    double MaxExposedHeight = 145.0;
    if (bHeroPillar)
    {
        // Landmark hero mineral monolith: 2.35–2.75 m broad grounded base, towering 1.95–2.25 m above grass & shrubs!
        Width = Random.FRandRange(235.f, 275.f);
        if (River) Width *= 0.92;
        Proportion = FVector(Random.FRandRange(.94f, 1.06f), Random.FRandRange(.94f, 1.06f), 1.0);
        MaxExposedHeight = Random.FRandRange(195.f, 225.f);
    }
    else
    {
        // Substantial companion outcrop: 1.38–1.82 m groundline span, 1.12–1.42 m crown height above meadow grass.
        const double Tier = Random.FRand();
        Width = Tier < .35 ? Random.FRandRange(138.f, 158.f) : Random.FRandRange(158.f, 182.f);
        if (River) Width *= 0.88;
        Proportion = FVector(Random.FRandRange(.92f, 1.08f), Random.FRandRange(.92f, 1.08f), 1.0);
        MaxExposedHeight = Tier < .35 ? Random.FRandRange(108.f, 124.f) : Random.FRandRange(124.f, 142.f);
    }
    const FBox Box=Rock.GetBoundingBox();
    const bool bRooted=HasEmbeddedRoot(Rock);
    const FVector Size=Box.GetSize()*Proportion;
    // V2.4 rooted outcrops flare +15% horizontally underground; compute horizontal and vertical scale cleanly
    // so wide boulders reach true landmark spire height (capped <= 1.52x aspect stretch so geometry stays crisp!).
    const double GroundlineHoriz=FMath::Max(1.,FMath::Max(Size.X,Size.Y)*(bRooted?.88:1.0));
    const double ExposedHeight=bRooted?FMath::Max(1.,Box.Max.Z):FMath::Max(1.,Size.Z);
    const double ScaleXY=Width/GroundlineHoriz;
    const double TargetScaleZ=MaxExposedHeight/ExposedHeight;
    const double MaxStretch=bHeroPillar?1.52:1.36;
    const double ScaleZ=bRooted?FMath::Clamp(TargetScaleZ,ScaleXY*0.92,ScaleXY*MaxStretch):FMath::Min(ScaleXY,145./ExposedHeight);
    // The placement solver normalizes by the imported bounds. Restore the same 25% gain
    // across all 1.25x upgraded rooted stone & metal ore veins (stone, iron, copper, silver, gold).
    FString Ore;
    const bool bScaledOutcrop=bRooted && ParseMineralFromMesh(&Rock,Ore);
    const FVector Scale3D=FVector(Proportion.X*ScaleXY,Proportion.Y*ScaleXY,ScaleZ)*
        (bScaledOutcrop ? GraniteImportScale : 1.);
    // Rooted bedrock outcrops emerge mostly vertically (30% damped slope follow, <=10 deg tilt) so their underground flared root absorbs the slope cleanly!
    const FVector Up=bRooted?DampOutcropNormal(Normal,0.30,10.0):Normal.GetSafeNormal();
    const FQuat Rotation=FQuat(Up,Random.FRandRange(0.f,2.f*PI))*FQuat::FindBetweenNormals(FVector::UpVector,Up);
    if(bRooted)
    {
        // Pivot Z=0 is already the designed groundline collar with -36 cm solid flared root underneath; sink collar 8..14 cm into ground.
        const double ExtraBurial=bHeroPillar?(River?14.0:10.0):(River?11.0:8.0);
        return FTransform(Rotation,Ground-FVector(0,0,ExtraBurial),Scale3D);
    }
    const double Burial=FMath::Clamp(Size.Z*ScaleZ*(River?.22:.16),6.,25.);
    // Align the mesh's actual local bottom with the tangent ground plane.
    // Offset only Z, retaining XY for mining's stable candidate lookup.
    const double Lift=(Box.Min.Z*Scale3D.Z+Burial)/FMath::Max(.1,Up.Z);
    return FTransform(Rotation,Ground-FVector(0,0,Lift),Scale3D);
}

FTransform ProductionOreRocks::PlacementWithExactSize(const UStaticMesh& Rock,uint32 Seed,
    const FVector& Ground,const FVector& Normal,double TargetWidthCm,double TargetHeightCm)
{
    FRandomStream Random(int32(Seed^0x3c6ef372U));
    const FBox Box=Rock.GetBoundingBox();
    const bool bRooted=HasEmbeddedRoot(Rock);
    const FVector RawSize=Box.GetSize();
    const double MaxXY=FMath::Max(1.,FMath::Max(RawSize.X,RawSize.Y));
    const double ExposedH=bRooted?FMath::Max(1.,Box.Max.Z):FMath::Max(1.,RawSize.Z);
    const double ScaleXY=FMath::Max(0.15,TargetWidthCm/MaxXY);
    const double ScaleZ=FMath::Clamp(TargetHeightCm/ExposedH,ScaleXY*0.72,ScaleXY*1.28);
    const FVector Scale3D(ScaleXY,ScaleXY,ScaleZ);
    const FVector Up=bRooted?DampOutcropNormal(Normal,0.25,8.0):Normal.GetSafeNormal();
    const FQuat Rotation=FQuat(Up,Random.FRandRange(0.f,2.f*PI))*FQuat::FindBetweenNormals(FVector::UpVector,Up);
    if(bRooted)
    {
        return FTransform(Rotation,Ground-FVector(0,0,8.0),Scale3D);
    }
    const double Burial=FMath::Clamp(ExposedH*ScaleZ*0.16,6.,18.);
    const double Lift=(Box.Min.Z*Scale3D.Z+Burial)/FMath::Max(.1,Up.Z);
    return FTransform(Rotation,Ground-FVector(0,0,Lift),Scale3D);
}

bool ProductionOreRocks::FitToSurface(const UStaticMesh& Rock,FTransform& Placement,
    TFunctionRef<bool(const FVector&,double&)> Sample,double BurialCm,double MaxReliefCm)
{
    const FBox Box=Rock.GetBoundingBox();
    const bool bRooted=HasEmbeddedRoot(Rock);
    const FVector Center=Box.GetCenter(),Extent=Box.GetExtent();
    const FVector Origin=Placement.GetLocation();
    const double ProbeLocalZ=bRooted?0.0:Box.Min.Z;
    const double FootprintFrac=bRooted?0.74:0.85;
    double Low=DBL_MAX,High=-DBL_MAX;
    for(int32 Y=-1;Y<=1;++Y)for(int32 X=-1;X<=1;++X)
    {
        const FVector Offset=Placement.TransformVector(FVector(
            Center.X+X*Extent.X*FootprintFrac,Center.Y+Y*Extent.Y*FootprintFrac,ProbeLocalZ));
        double GroundZ=0;
        if(!Sample(Origin+Offset,GroundZ)||!FMath::IsFinite(GroundZ))return false;
        const double Support=GroundZ-Offset.Z;
        Low=FMath::Min(Low,Support);High=FMath::Max(High,Support);
    }
    // A rock cannot bridge a step/hollow: all bottom probes must remain close
    // to the same plane. Bury towards the lowest support instead of balancing
    // the whole mesh on its highest corner, which leaves the other side in air.
    if(High-Low>MaxReliefCm)return false;
    const double EffectiveBurial=bRooted?FMath::Clamp(BurialCm,6.0,14.0):BurialCm;
    Placement.SetLocation(FVector(Origin.X,Origin.Y,Low-EffectiveBurial));
    return true;
}
