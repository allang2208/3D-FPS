#include "GardenWeather.h"
#include "../WeatherSurfaceComponent.h"
#include "../FPSWeatherManager.h"
#include "../Dungeons/HedgeMazeDungeonGenerator.h"
#include "../Dungeons/DungeonRoomSubsystem.h"
#include "../WorldGeneration/RiverPilotFXSubsystem.h"
#include "../WorldGeneration/WeatherRainGust.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/StaticMeshComponent.h"
#include "Components/DecalComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/World.h"
#include "Engine/StaticMesh.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "EngineUtils.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "Kismet/GameplayStatics.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"

namespace GardenWeather
{
UMaterialInterface* Skin(UWorld* World,UMaterialInterface* Original)
{
    if(!Original||!Enabled(World)||Original->IsA<UMaterialInstanceDynamic>())return Original;
    static const TMap<FString,FString> Variants={
        {TEXT("/Game/Dungeons/HedgeMaze/Materials/M_HM_V6_FlagstoneRelief.M_HM_V6_FlagstoneRelief"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_V6_FlagstoneRelief.M_GW_HM_V6_FlagstoneRelief")},
        {TEXT("/Game/Dungeons/HedgeMaze/PlanA41/Materials/M_HM_A41_StoneCourt.M_HM_A41_StoneCourt"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_A41_StoneCourt.M_GW_HM_A41_StoneCourt")},
        {TEXT("/Game/Dungeons/HedgeMaze/Materials/M_HM_CampMudGround.M_HM_CampMudGround"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_CampMudGround.M_GW_HM_CampMudGround")},
        {TEXT("/Game/Dungeons/HedgeMaze/PlanA53/Materials/M_HM_A53_Spray.M_HM_A53_Spray"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_A53_Spray.M_GW_HM_A53_Spray")},
        {TEXT("/Game/Dungeons/HedgeMaze/PlanA53/Materials/M_HM_A53_Crown.M_HM_A53_Crown"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_A53_Crown.M_GW_HM_A53_Crown")},
        {TEXT("/Game/Dungeons/HedgeMaze/PlanA52/Materials/M_HM_A52_Runner.M_HM_A52_Runner"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_A52_Runner.M_GW_HM_A52_Runner")},
        {TEXT("/Game/Dungeons/HedgeMaze/PlanA52/Materials/M_HM_A52_Climber.M_HM_A52_Climber"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_A52_Climber.M_GW_HM_A52_Climber")},
        {TEXT("/Game/Dungeons/HedgeMaze/PlanA22/Materials/M_HM_A22_Ivy.M_HM_A22_Ivy"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_A22_Ivy.M_GW_HM_A22_Ivy")},
        {TEXT("/Game/Dungeons/HedgeMaze/Materials/M_HM_V10_GothicHangingIvy.M_HM_V10_GothicHangingIvy"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_V10_GothicHangingIvy.M_GW_HM_V10_GothicHangingIvy")},
        {TEXT("/Game/Dungeons/HedgeMaze/PlanA42/Materials/M_HM_A42_Broadleaf.M_HM_A42_Broadleaf"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_A42_Broadleaf.M_GW_HM_A42_Broadleaf")},
        {TEXT("/Game/Dungeons/HedgeMaze/PlanA22/Materials/M_HM_A22_Windfall.M_HM_A22_Windfall"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_A22_Windfall.M_GW_HM_A22_Windfall")},
        {TEXT("/Game/Fluids/ClearwaterV2/M_CW2_Drift.M_CW2_Drift"),TEXT("/Game/Fluids/GardenWeather/M_GW_CW2_Drift.M_GW_CW2_Drift")},
        {TEXT("/Game/Dungeons/HedgeMaze/PlanA41/Materials/M_HM_A41_Leaves.M_HM_A41_Leaves"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_A41_Leaves.M_GW_HM_A41_Leaves")},
        {TEXT("/Game/Dungeons/HedgeMaze/Materials/M_HM_V8_GothicStoneV32.M_HM_V8_GothicStoneV32"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_V8_GothicStoneV32.M_GW_HM_V8_GothicStoneV32")},
        {TEXT("/Game/Dungeons/HedgeMaze/Materials/M_HM_V8_RuneTabletV32.M_HM_V8_RuneTabletV32"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_V8_RuneTabletV32.M_GW_HM_V8_RuneTabletV32")},
        {TEXT("/Game/Dungeons/HedgeMaze/Materials/M_HM_V9_TympanumReliefV32.M_HM_V9_TympanumReliefV32"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_V9_TympanumReliefV32.M_GW_HM_V9_TympanumReliefV32")},
        {TEXT("/Game/Dungeons/HedgeMaze/Materials/M_HM_V8_PillarLancetV32.M_HM_V8_PillarLancetV32"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_V8_PillarLancetV32.M_GW_HM_V8_PillarLancetV32")},
        {TEXT("/Game/Dungeons/HedgeMaze/PlanA22/Materials/M_HM_A22_Ashlar.M_HM_A22_Ashlar"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_A22_Ashlar.M_GW_HM_A22_Ashlar")},
        {TEXT("/Game/Dungeons/HedgeMaze/PlanA22/Materials/M_HM_A22_Lancet.M_HM_A22_Lancet"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_A22_Lancet.M_GW_HM_A22_Lancet")},
        {TEXT("/Game/Dungeons/HedgeMaze/PlanA47/Materials/M_HM_A47_Sundial.M_HM_A47_Sundial"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_A47_Sundial.M_GW_HM_A47_Sundial")},
        {TEXT("/Game/Dungeons/HedgeMaze/Materials/M_HM_V15_GothicFountainStone.M_HM_V15_GothicFountainStone"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_V15_GothicFountainStone.M_GW_HM_V15_GothicFountainStone")},
        {TEXT("/Game/Dungeons/HedgeMaze/PlanA32/Materials/M_HM_A32_Pavilion.M_HM_A32_Pavilion"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_A32_Pavilion.M_GW_HM_A32_Pavilion")},
        {TEXT("/Game/Dungeons/HedgeMaze/PlanA35/Materials/M_HM_A35_CutLimestone.M_HM_A35_CutLimestone"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_A35_CutLimestone.M_GW_HM_A35_CutLimestone")},
        {TEXT("/Game/Dungeons/HedgeMaze/Materials/MI_HM_T1_OssuarySarcophagus.MI_HM_T1_OssuarySarcophagus"),TEXT("/Game/Fluids/GardenWeather/MI_GW_HM_T1_OssuarySarcophagus.MI_GW_HM_T1_OssuarySarcophagus")},
        {TEXT("/Game/Dungeons/HedgeMaze/Materials/MI_HM_T1_OssuaryGateWall.MI_HM_T1_OssuaryGateWall"),TEXT("/Game/Fluids/GardenWeather/MI_GW_HM_T1_OssuaryGateWall.MI_GW_HM_T1_OssuaryGateWall")},
        {TEXT("/Game/Dungeons/HedgeMaze/PlanA33/M_HM_A33_CourtStone.M_HM_A33_CourtStone"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_A33_CourtStone.M_GW_HM_A33_CourtStone")},
        {TEXT("/Game/Dungeons/HedgeMaze/HiddenPassage/Materials/M_HM_HP_SentinelPortal.M_HM_HP_SentinelPortal"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_HP_SentinelPortal.M_GW_HM_HP_SentinelPortal")},
        {TEXT("/Game/Dungeons/HedgeMaze/HiddenPassage/Materials/M_HM_HP_CryptWallV32.M_HM_HP_CryptWallV32"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_HP_CryptWallV32.M_GW_HM_HP_CryptWallV32")},
        {TEXT("/Game/Dungeons/HedgeMaze/PlanA41/Materials/M_HM_A41_Tideline.M_HM_A41_Tideline"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_A41_Tideline.M_GW_HM_A41_Tideline")},
        {TEXT("/Game/Fluids/ClearwaterV2/M_CW2_Stone.M_CW2_Stone"),TEXT("/Game/Fluids/GardenWeather/M_GW_CW2_Stone.M_GW_CW2_Stone")},
        {TEXT("/Game/Dungeons/HedgeMaze/PlanA28/Materials/M_HM_A28_DryLeaf.M_HM_A28_DryLeaf"),TEXT("/Game/Fluids/GardenWeather/M_GW_HM_A28_DryLeaf.M_GW_HM_A28_DryLeaf")},
    };
    if(const auto* Path=Variants.Find(Original->GetPathName()))
        if(auto* Derived=LoadObject<UMaterialInterface>(nullptr,**Path))return Derived;
    return Original;
}
void Apply(UStaticMeshComponent* C)
{
    if(!C||!C->GetStaticMesh()||!IsMaze(C->GetWorld())||!Enabled(C->GetWorld()))return;
    const FString Package=C->GetStaticMesh()->GetOutermost()->GetName();
    if(!Package.StartsWith(TEXT("/Game/Dungeons/HedgeMaze/"))&&!Package.StartsWith(TEXT("/Game/Fluids/ClearwaterV2/")))return;
    if(Package.Contains(TEXT("/HiddenPassage/"))&&!Package.Contains(TEXT("SentinelPortalFrame")))return;
    const int32 Slots=C->GetNumMaterials();
    for(int32 I=0;I<Slots;++I)
    {
        auto* Original=C->GetMaterial(I);
        auto* Derived=Skin(C->GetWorld(),Original);
        if(Original!=Derived&&Derived)
        {
            C->SetMaterial(I,Derived);
            const FString Name=Derived->GetName();
            if(Name.Contains(TEXT("Spray"))||Name.Contains(TEXT("Crown"))||Name.Contains(TEXT("Runner"))||
               Name.Contains(TEXT("Climber"))||Name.Contains(TEXT("DryLeaf"))||Name.Contains(TEXT("Ivy"))||
               Name.Contains(TEXT("Broadleaf"))||Name.Contains(TEXT("Drift"))||Name.Contains(TEXT("Leaves")))
                C->bEvaluateWorldPositionOffset=true;
        }
    }
}
bool IsMaze(const UWorld* World)
{
    return World && World->GetMapName().Contains(TEXT("L_HedgeMaze_Subject"));
}
bool Enabled(const UWorld* World)
{
    static const bool bEnabled=!FParse::Param(FCommandLine::Get(),TEXT("GWLegacy"));
    return bEnabled&&World&&World->IsGameWorld()&&World->GetNetMode()!=NM_DedicatedServer
        &&!World->GetMapName().Contains(TEXT("GodSpace"));
}
bool Outdoors(const UWorld* World)
{
    if(!Enabled(World))return false;
    return IsMaze(World)||!UDungeonRoomSubsystem::IsDungeonPawn(UGameplayStatics::GetPlayerPawn(World,0));
}
float Permeability(const UPrimitiveComponent* Component)
{
    if(!Component)return 0.f;
    if(Component->ComponentHasTag(TEXT("RainOpen")))return 1.f;
    if(Component->ComponentHasTag(TEXT("RainCanopy")))return .42f;
    const auto* S=Cast<UStaticMeshComponent>(Component);
    const UStaticMesh* Mesh=S?S->GetStaticMesh():nullptr;
    if(!Mesh)return 0.f;
    const FString Name=Mesh->GetName();
    if(Name.Contains(TEXT("VineArch"))||Name.Contains(TEXT("Hedge"))||Name.Contains(TEXT("Yew")))return .48f;
    if(Name.Contains(TEXT("Tree"))||Name.Contains(TEXT("Birch"))||Name.Contains(TEXT("Oak"))||
        Name.Contains(TEXT("Pine"))||Name.Contains(TEXT("Maple"))||Name.Contains(TEXT("Spruce"))||
        Name.Contains(TEXT("Canopy"))||Name.Contains(TEXT("Beech")))return .36f;
    return 0.f;
}

static const FSoftObjectPath DripFX(TEXT("/Game/Weather/NaturalV2/NS_Natural_RoofDrips.NS_Natural_RoofDrips"));
static const FSoftObjectPath SplashFX(TEXT("/Game/Weather/NaturalV2/NS_Natural_SurfaceSplashes.NS_Natural_SurfaceSplashes"));
static const FSoftObjectPath SeepFX(TEXT("/Game/Weather/RainVisibility/M_SparsePuddles.M_SparsePuddles"));
static const FName SpawnPins[]={TEXT("User.Spawn Rate"),TEXT("User.CPU Spawn Rate")};
static void Spray(AActor* Owner,TWeakObjectPtr<UNiagaraComponent>& Saved,const FSoftObjectPath& Path,
                  const FVector& Where,float Rate,float Strength)
{
    UNiagaraComponent* Part=Saved.Get();
    if(Rate<=.01f)
    {
        if(Part&&Part->IsActive()){Part->SetVariableFloat(TEXT("User.SpawnRate"),0.f);Part->Deactivate();}
        return;
    }
    if(!Part)
    {
        auto* System=Cast<UNiagaraSystem>(Path.ResolveObject());if(!System)return;
        Part=NewObject<UNiagaraComponent>(Owner,NAME_None,RF_Transient);
        Part->SetAutoActivate(false);Part->SetAutoDestroy(false);Part->SetAsset(System);
        Part->SetAbsolute(true,true,true);Part->SetCastShadow(false);
        Part->SetWorldLocation(Where);Part->RegisterComponent();Saved=Part;
    }
    if(FVector::DistSquared(Where,Part->GetComponentLocation())>FMath::Square(65.))Part->DeactivateImmediate();
    Part->SetWorldLocation(Where);
    Part->SetVariableFloat(TEXT("User.SpawnRate"),Rate);
    Part->SetVariableFloat(TEXT("User.RainIntensity"),Strength);
    if(!Part->IsActive())Part->Activate(true);
}
}

void FGardenWeatherField::Refresh(UWorld* World,const FVector& Player,double Now)
{
    if(Now-LastScan<.45&&FVector::DistSquared2D(LastView,Player)<FMath::Square(335.))return;
    LastScan=Now;LastView=Player;Covers.Reset();
    if(!GardenWeather::IsMaze(World))return;
    if(!Generator.IsValid())
    {
        TActorIterator<AHedgeMazeDungeonGenerator> It(World);
        if(It)Generator=*It;
    }
    if(!Generator.IsValid())return;
    // Vine arches have no collision. Use the placed meshes' transforms and bounds.
    for(const FName Name:{FName(TEXT("HISM_VineArch")),FName(TEXT("HISM_OssuaryPavilion"))})
    {
        auto* C=FindObject<UInstancedStaticMeshComponent>(Generator.Get(),*Name.ToString());
        if(!C||!C->GetStaticMesh()||!C->IsRegistered())continue;
        const bool Arch=Name==TEXT("HISM_VineArch");
        FBox Box=C->GetStaticMesh()->GetBoundingBox();
        for(int32 I:C->GetInstancesOverlappingSphere(Player,1750.f,true))
        {
            FTransform X;
            if(!C->GetInstanceTransform(I,X,true))continue;
            const FVector Ext=Box.GetExtent();
            X.SetLocation(X.TransformPosition(Box.GetCenter()));
            Covers.Add({X,FVector(Arch?FMath::Max(Ext.X,83.):Ext.X*.91,Ext.Y*.93,Ext.Z),Arch?.49f:0.f});
        }
    }
}
TSharedRef<FGardenWeatherField> FGardenWeatherField::Create()
{
    return MakeShared<FGardenWeatherField>();
}

float FGardenWeatherField::OpenAt(const FVector& Point) const
{
    float Open=1.f;
    for(const auto& Roof:Covers)
    {
        const FVector V=Roof.Transform.InverseTransformPosition(Point).GetAbs();
        if(V.X<Roof.Extent.X&&V.Y<Roof.Extent.Y&&V.Z<Roof.Extent.Z+80.)
            Open=FMath::Min(Open,Roof.Open);
    }
    return Open;
}
void FGardenWeatherField::RestoreRates()
{
    for(int32 I=0;I<2;++I)
    {
        if(auto* Part=RainSystem.Get())
        {
            bool bValid=false;
            const float Current=Part->GetVariableFloat(GardenWeather::SpawnPins[I],bValid);
            if(bValid&&NativeRate[I]>=0.f&&FMath::IsNearlyEqual(Current,WrittenRate[I]))
                Part->SetVariableFloat(GardenWeather::SpawnPins[I],NativeRate[I]);
        }
        NativeRate[I]=WrittenRate[I]=-1.f;
    }
    RainSystem.Reset();
}
void FGardenWeatherField::RainBudget(AActor* Source,float Scale,double Now)
{
    if(RainSystem.IsValid()&&(RainSystem->GetOwner()!=Source||!RainSystem->GetAsset()||
        RainSystem->GetAsset()->GetFName()!=TEXT("Rain")))RestoreRates();
    if(!Source)return;
    if(!RainSystem.IsValid()&&Now>=NextRainLookup)
    {
        NextRainLookup=Now+1.;
        TInlineComponentArray<UNiagaraComponent*> Systems(Source);
        for(auto* Part:Systems)
        {
            if(Part&&Part->GetAsset()&&Part->GetAsset()->GetPathName()==TEXT("/Game/UltraDynamicSky/Particles/Rain.Rain"))
            {
                RainSystem=Part;
                for(int32 I=0;I<2;++I)NativeRate[I]=WrittenRate[I]=-1.f;
                break;
            }
        }
    }
    if(!RainSystem.IsValid())return;
    // UDW owns its weather preset. Scale only the local system inputs, always
    // relative to the last external value rather than multiplying a previous write.
    for(int32 I=0;I<2;++I)
    {
        bool bValid=false;
        const FName Name=GardenWeather::SpawnPins[I];
        const float Current=RainSystem->GetVariableFloat(Name,bValid);
        if(!bValid||!FMath::IsFinite(Current)||Current<0.f)continue;
        if(NativeRate[I]<0.f||!FMath::IsNearlyEqual(Current,WrittenRate[I]))NativeRate[I]=Current;
        WrittenRate[I]=NativeRate[I]*Scale;
        if(!FMath::IsNearlyEqual(Current,WrittenRate[I]))RainSystem->SetVariableFloat(Name,WrittenRate[I]);
    }
}
void FGardenWeatherField::Stop()
{
    for(auto& D:Drops)if(auto* Part=D.Get())Part->DeactivateImmediate();
    for(auto& S:Splashes)if(auto* Part=S.Get())Part->DeactivateImmediate();
    for(auto& S:Seep)if(S.IsValid())S->SetVisibility(false);
    bReady=false;bDormant=true;
}

void FGardenWeatherField::Update(UWeatherSurfaceComponent& Owner,float Dt,int32 Quality,float Rain,float Wet)
{
    using namespace GardenWeather;
    UWorld* World=Owner.GetWorld();
    auto* Host=Owner.GetOwner();
    if(!World||!Host)return;
    const bool Maze=IsMaze(World);
    auto* View=UGameplayStatics::GetPlayerCameraManager(World,0);
    APawn* Pawn=UGameplayStatics::GetPlayerPawn(World,0);
    const double Now=World->GetTimeSeconds();
    const auto* Weather=Cast<AFPSWeatherManager>(Host);
    const float Uncovered=Weather?Weather->GetRainExposure():1.f;
    const float SpawnScale=Quality==0?0.f:Quality==1?.42f:Quality==2?.82f:1.f;
    RainBudget(Owner.PrecipitationSource.Get(),SpawnScale*(.22f+.78f*Uncovered),Now);
    auto* MPC=static_cast<UMaterialParameterCollectionInstance*>(nullptr);
    if(Maze)
    {
        if(!Parameters.IsValid())
            Parameters=FindObject<UMaterialParameterCollection>(nullptr,TEXT("/Game/Fluids/GardenWeather/MPC_GW_Local.MPC_GW_Local"));
        if(Parameters.IsValid())MPC=World->GetParameterCollectionInstance(Parameters.Get());
    }
    auto Set=[MPC](FName Key,const FVector& V)
    {
        if(MPC)MPC->SetVectorParameterValue(Key,FLinearColor(float(V.X),float(V.Y),float(V.Z),0.f));
    };
    if(!View||!Pawn||Quality==0)
    {
        if(!bDormant)
        {
            Stop();
            Set(TEXT("GWControl"),FVector::ZeroVector);
            Set(TEXT("GWAir"),FVector::ZeroVector);
        }
        return;
    }
    bDormant=false;
    const FVector Eye=View->GetCameraLocation();
    FVector Sole=Pawn->GetActorLocation();
    Sole.Z-=Pawn->GetSimpleCollisionHalfHeight();
    const float Power=Quality==1?FMath::Min(.45f,Rain*.72f):Quality==2?.92f*Rain:Rain;
    const bool WetSurface=Wet>.01f||Power>.012f;
    if(!WetSurface&&!Maze)
    {
        Stop();return;
    }
    if(Maze)
    {
        Refresh(World,Eye,Now);
        FVector Wind=Weather?Weather->GetWeatherWind():FVector::ZeroVector;
        Wind.Z=0;
        const float Gust=WeatherRainGust::Magnitude(float(WeatherRainGust::SampleTime(*World)));
        FVector Dir=Wind.GetSafeNormal2D();
        if(Dir.IsNearlyZero())Dir=FVector(.83,-.56,0.);
        const double Force=FMath::Clamp(Wind.Size()/610.+Power*(.15+Gust/290.)+.09,0.,1.);
        Set(TEXT("GWAir"),FVector(Dir.X,Dir.Y,Force));
        Set(TEXT("GWControl"),FVector(Power,Wet,Quality));
    }
    if(WetSurface&&!Assets)
    {
        TArray<FSoftObjectPath> Paths={DripFX,SplashFX,SeepFX};
        Assets=UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths,FStreamableDelegate());
    }
    FCollisionQueryParams Params(SCENE_QUERY_STAT(GardenRain),false,Host);
    Params.AddIgnoredActor(Pawn);
    auto Trace=[&](FHitResult& Hit,const FVector& A,const FVector& B)
    {
        return World->LineTraceSingleByChannel(Hit,A,B,ECC_Visibility,Params);
    };
    auto Cover=[&](const FVector& P)
    {
        FHitResult Hit;
        const bool Block=Trace(Hit,P+FVector(0.,0.,42.),P+FVector(0.,0.,2800.));
        return FMath::Min(OpenAt(P),Block?Permeability(Hit.GetComponent()):1.f);
    };
    const bool Reset=!bReady||FVector::DistSquared(Sole,LastShoe)>FMath::Square(1150.);
    if(Reset)
    {
        Stop();bReady=true;bDormant=false;
        Start=FIntPoint(MAX_int32,MAX_int32);
        Times[0]=Times[1]=-500.f;LastShoe=Sole;LastMove=Now;
        Set(TEXT("GWSteps"),FVector(-500.,-500.,0.));
        Set(TEXT("GWDripTime"),FVector(-500.,-500.,0.));
    }
    // Reuse unchanged cells when crossing lattice lines. Never recalculate
    // a whole courtyard on a teleport. 3-5 new roof queries per 100 ms.
    if(MPC&&WetSurface)
    {
        const FIntPoint NewStart(FMath::RoundToInt(Sole.X/200.)-4,FMath::RoundToInt(Sole.Y/200.)-4);
        if(Start!=NewStart)
        {
            uint8 Next[81];
            for(int32 I=0;I<81;++I)
            {
                const FIntPoint Cell=NewStart+FIntPoint(I%9,I/9);
                const FIntPoint Offset=Start.X==MAX_int32?FIntPoint(-1,-1):Cell-Start;
                Next[I]=Offset.X>=0&&Offset.X<9&&Offset.Y>=0&&Offset.Y<9?Cells[Offset.Y*9+Offset.X]:uint8(255);
            }
            Start=NewStart;
            FMemory::Memcpy(Cells,Next);
        }
        const int32 Budget=Quality==3?5:Quality==2?3:1;
        for(int32 K=0;K<Budget;++K)
        {
            int32 Best=INDEX_NONE,Distance=999;
            for(int32 I=0;I<81;++I)
            {
                if(Cells[I]!=255)continue;
                const int32 R=FMath::Square(I%9-4)+FMath::Square(I/9-4);
                if(R<Distance){Best=I;Distance=R;}
            }
            if(Best==INDEX_NONE)
            {
                if(K>0)break;
                Best=Sample++%81;
            }
            const FVector P((Start.X+Best%9)*200.,(Start.Y+Best/9)*200.,Sole.Z);
            Cells[Best]=uint8(FMath::RoundToInt(3.f*Cover(P)));
        }
        Set(TEXT("GWOrigin"),FVector((Start.X+4)*200.,(Start.Y+4)*200.,Sole.Z));
        static const FName Names[]={TEXT("GWRows0"),TEXT("GWRows1"),TEXT("GWRows2")};
        for(int32 G=0;G<3;++G)
        {
            FVector Data=FVector::ZeroVector;
            for(int32 Y=0;Y<3;++Y)
            {
                int32 Row=0;
                for(int32 X=0;X<9;++X)Row|=(Cells[(G*3+Y)*9+X]&3)<<(2*X);
                Data[Y]=Row;
            }
            Set(Names[G],Data);
        }
    }
    const auto* Character=Cast<ACharacter>(Pawn);
    const bool Grounded=Character&&Character->GetCharacterMovement()&&Character->GetCharacterMovement()->IsMovingOnGround();
    if(Grounded&&FVector::DistSquared2D(Sole,LastShoe)>FMath::Square(74.)&&Now-LastMove>.17)
    {
        LastShoe=Sole;LastMove=Now;
        FHitResult Hit;
        const FVector P=Sole+Pawn->GetActorRightVector()*(Foot?-9.:9.);
        if(Trace(Hit,P+FVector(0,0,33),P-FVector(0,0,52))&&Hit.ImpactNormal.Z>.7)
        {
            Set(Foot?TEXT("GWFootB"):TEXT("GWFootA"),Hit.ImpactPoint);
            Times[Foot]=float(Now);
            Set(TEXT("GWSteps"),FVector(Times[0],Times[1],Foot));
            const float Open=WetSurface?Cover(Hit.ImpactPoint):0.f;
            // A water crossing already owns its own splash and locally solved waves.
            FFluidWaterContact Water;
            auto* FX=World->GetSubsystem<URiverPilotFXSubsystem>();
            if(Quality>=2&&Wet>.43f&&Open>.42f&&(!FX||!FX->SampleWater(Sole,95.f,Water)))
                Spray(Host,Splashes[Foot],SplashFX,Hit.ImpactPoint+Hit.ImpactNormal*2.,Quality==3?19.f:10.f,Wet*Open);
            Foot^=1;
        }
    }
    if(Now-LastMove>.21||Wet<.25f||Quality<2)
        for(auto& S:Splashes)Spray(Host,S,SplashFX,Sole,0.f,0.f);
    else Spray(Host,Splashes[Foot],SplashFX,Sole,0.f,0.f);

    // One sector per update. Pick a nearby roof/leaf edge, then slide off it
    // toward the lower ground. Each of the four retained emitters expires independently.
    // Outside the maze two short-lived projected patches are shared by all
    // eaves. The maze itself uses the relief material and receives no decal.
    for(int32 K=0;K<2;++K)if(Seep[K].IsValid()&&SeepMaterial[K].IsValid())
    {
        const float Amount=Wet*float(FMath::Clamp((26.-(Now-(K?DripB:DripA)))/18.,0.,1.));
        Seep[K]->SetVisibility(Amount>.015f&&Quality>=2);
        SeepMaterial[K]->SetScalarParameterValue(TEXT("Wetness"),Amount);
        SeepMaterial[K]->SetScalarParameterValue(TEXT("Rain"),Power);
    }
    if(Power<.01f&&Now-LastDrip>3.5)
    {
        for(auto& D:Drops)Spray(Host,D,DripFX,Sole,0.f,0.f);
        return;
    }
    if(Power>.02f)LastDrip=Now;
    const int32 Slot=Cursor%4;
    const FVector Direction=FRotator(0.,Slot*90.+(Cursor/4%9)*40.,0.).Vector();
    ++Cursor;
    const int32 Allowed=Quality==3?4:Quality==2?2:0;
    for(int32 I=Allowed;I<4;++I)Spray(Host,Drops[I],DripFX,Sole,0.f,0.f);
    if(Slot>=Allowed)return;
    const float Intensity=FMath::Max(Power,Wet*.18f*float(FMath::Clamp(1.-(Now-LastDrip)/3.5,0.,1.)));
    const FVector Up(0.,0.,1.);
    FVector A=Eye+Direction*145.,B=Eye+Direction*504.;
    FHitResult Roof,Outer;
    auto Down=[&](const FVector& Pos,FHitResult& Hit){return Trace(Hit,Pos+Up*1300.,Pos-Up*580.);};
    bool HaveA=Down(A,Roof),HaveB=Down(B,Outer);
    if(HaveA&&HaveB&&Outer.ImpactPoint.Z>Roof.ImpactPoint.Z){Swap(A,B);Swap(Roof,Outer);}
    bool Lip=HaveA&&HaveB&&Roof.ImpactPoint.Z>Eye.Z+42.&&Outer.ImpactPoint.Z<Roof.ImpactPoint.Z-105.;
    FVector Drop=Eye;
    if(Lip)
    {
        for(int32 I=0;I<4;++I)
        {
            FVector Mid=(A+B)*.5;FHitResult Edge;
            if(Down(Mid,Edge)&&Edge.ImpactPoint.Z>Roof.ImpactPoint.Z-88.)A=Mid;
            else B=Mid;
        }
        Drop=FVector(B.X,B.Y,Roof.ImpactPoint.Z-6.);
    }
    // Leaf tips and vaults without query geometry are resolved from the placed canopy.
    if(!Lip&&Maze)
    {
        for(const auto& CoverBox:Covers)
        {
            const FVector Ext=CoverBox.Extent;
            FVector Q=CoverBox.Transform.InverseTransformPosition(Eye);
            Q.Y=FMath::Clamp(Q.Y,-Ext.Y*.86,Ext.Y*.86);
            Q.X=FMath::Sign(Q.X+.01)*(Ext.X+9.);
            Q.Z=CoverBox.Open>.1f?Ext.Z*.59:Ext.Z*.13;
            const FVector Tip=CoverBox.Transform.TransformPosition(Q);
            if(FVector::DistSquared(Eye,Tip)<FMath::Square(626.)&&Tip.Z>Eye.Z+32.){Drop=Tip;Lip=true;break;}
        }
    }
    if(Lip)
    {
        FHitResult Land;
        Lip=Trace(Land,Drop-Up*4.,Drop-Up*1670.)&&Land.ImpactNormal.Z>.63&&Land.ImpactPoint.Z<Drop.Z-70.;
        if(Lip)
        {
            const int32 Bank=Slot&1;
            Contact[Bank]=Land.ImpactPoint;
            if(!Maze&&Land.ImpactNormal.Z>.88)
            {
                if(!Seep[Bank].IsValid())
                {
                    if(auto* Src=Cast<UMaterialInterface>(SeepFX.ResolveObject()))
                    {
                        auto* Decal=NewObject<UDecalComponent>(Host,NAME_None,RF_Transient);
                        auto* Mat=UMaterialInstanceDynamic::Create(Src,Decal);
                        Decal->SetAbsolute(true,true,true);
                        Decal->DecalSize=FVector(5.,98.,115.);
                        Decal->SetDecalMaterial(Mat);Decal->SetFadeScreenSize(.005f);
                        Decal->SetVisibility(false);Decal->RegisterComponent();
                        Seep[Bank]=Decal;SeepMaterial[Bank]=Mat;
                    }
                }
                if(auto* D=Seep[Bank].Get())
                {
                    D->SetWorldLocationAndRotation(Land.ImpactPoint+Land.ImpactNormal,FRotationMatrix::MakeFromX(-Land.ImpactNormal).Rotator());
                    if(auto* Mat=SeepMaterial[Bank].Get())
                    {
                        Mat->SetVectorParameterValue(TEXT("StepPosition"),FLinearColor(Land.ImpactPoint.X,Land.ImpactPoint.Y,0.f));
                        Mat->SetScalarParameterValue(TEXT("StepTime"),float(Now));
                    }
                }
            }
            Set(Bank?TEXT("GWRunoffB"):TEXT("GWRunoff"),Contact[Bank]);
            if(Bank==0)DripA=float(Now);else DripB=float(Now);
            Set(TEXT("GWDripTime"),FVector(DripA,DripB,0.));
        }
    }
    Spray(Host,Drops[Slot],DripFX,Drop,Lip?Intensity*(Quality==3?16.f:10.f):0.f,Intensity);
}
