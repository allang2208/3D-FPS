#include "RiverPilotFXSubsystem.h"
#include "../Dungeons/HedgeBriarCourt.h"
#include "../Water/ClearwaterSamples.h"
#include "../Water/ClearwaterRain.h"
#include "../Water/GardenWeather.h"
#include "FluidPresentationSubsystem.h"
#include "ForestVillageRegion.h"
#include "TemperateHillsWorld.h"
#include "WaterImpactFootprints.h"
#include "Components/StaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/AudioComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/Level.h"
#include "GameFramework/WorldSettings.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundAttenuation.h"
#include "HAL/IConsoleManager.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "../Water/ClearwaterWaterlines.inl"

namespace RiverBulletSplashFX
{
    static TAutoConsoleVariable<float> BulletSplashScale(TEXT("fps.Water.BulletSplash"),1.f,
        TEXT("Photorealistic bullet-on-water splash intensity multiplier (0-2; zero overhead on dedicated server)."));
    static bool IsDedicatedServer(const UWorld* World)
    {
        return !World || World->GetNetMode()==NM_DedicatedServer || IsRunningDedicatedServer();
    }
}

bool URiverPilotFXSubsystem::DoesSupportWorldType(EWorldType::Type Type) const
{return Type==EWorldType::Game||Type==EWorldType::PIE;}

void URiverPilotFXSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
    Super::OnWorldBeginPlay(InWorld);
    if(RiverBulletSplashFX::IsDedicatedServer(&InWorld))return;
    BeginNativeOptics();
    LastBudgetTime=InWorld.GetTimeSeconds();
    SteamLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(SteamTemplate.ToSoftObjectPath(),
        FStreamableDelegate::CreateWeakLambda(this,[this](){PrepareSteamPool();SteamLoad.Reset();}));
    for(ULevel* Level:InWorld.GetLevels())RegisterLevelWater(Level,&InWorld);
    LevelAddedHandle=FWorldDelegates::LevelAddedToWorld.AddUObject(this,&URiverPilotFXSubsystem::RegisterLevelWater);
    FWorldDelegates::LevelRemovedFromWorld.AddUObject(this,&URiverPilotFXSubsystem::UnregisterLevelWater);
    SplashLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(ImpactTemplate.ToSoftObjectPath(),
        FStreamableDelegate::CreateWeakLambda(this,[this](){PrepareSplashPool(ImpactTemplate.Get());SplashLoad.Reset();}));
    TArray<FSoftObjectPath> AudioPaths;
    for(int32 I=0;I<SplashVoiceSlots;++I)AudioPaths.Add(SplashSoundTemplates[I].ToSoftObjectPath());
    SplashAudioLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(AudioPaths,
        FStreamableDelegate::CreateWeakLambda(this,[this](){PrepareSplashAudio();SplashAudioLoad.Reset();}));
}

void URiverPilotFXSubsystem::RegisterLevelWater(ULevel* Level,UWorld* World)
{
    if(World!=GetWorld()||!Level||RiverBulletSplashFX::IsDedicatedServer(World))return;
    const bool bGarden=GardenWeather::IsMaze(World)&&GardenWeather::Enabled(World);
    // Once at level arrival, never a world scan on fire or Tick.
    for(AActor* Actor:Level->Actors)if(IsValid(Actor))
    {
        RegisterNativeWaterLight(Actor);
        TInlineComponentArray<UStaticMeshComponent*> Meshes(Actor);
        for(auto* Mesh:Meshes)
        {
            if(bGarden)GardenWeather::Apply(Mesh);
            RegisterWaterSurface(Mesh);
        }
    }
}

void URiverPilotFXSubsystem::UnregisterLevelWater(ULevel* Level,UWorld* World)
{
    if(World!=GetWorld())return;
    StaticSurfaces.RemoveAll([Level](const FRegisteredWaterSurface& Surface)
    {
        const auto* Component=Surface.Component.Get();
        const auto* Owner=Component?Component->GetOwner():nullptr;
        return !Level||!Owner||Owner->GetLevel()==Level;
    });
}

void URiverPilotFXSubsystem::RegisterWaterSurface(UStaticMeshComponent* Component)
{
    if(!Component||GetWorld()->GetNetMode()==NM_DedicatedServer)return;
    const UStaticMesh* Mesh=Component->GetStaticMesh();
    if(!Mesh)return;
    const bool bFont=Mesh->GetFName()==TEXT("SM_HM_A32_CloisterFont");
    const bool bBriar=Mesh->GetFName()==TEXT("SM_BC1_StillWater");
    const int32 Slot=bFont?2:0;
    TSharedPtr<FWaterImpactFootprint> Owned;
    if(bFont || bBriar)
    {
        if(!ClearwaterRain::Active(GetWorld()))return;
        const double PlaneZ=bBriar?HedgeBriarCourt::WaterZ:134.5;
        const double Radius=bBriar?HedgeBriarCourt::WaterRadius:47.;
        // V12 source water disc, slot 2, cloned as A32. Match the actual eight
        // sides, not the stone rim. Both static and seeded batches use local cm.
        auto* Instances=Cast<UInstancedStaticMeshComponent>(Component);
        const int32 Count=Instances?Instances->GetInstanceCount():1;
        if(Count==0)return;
        Owned=MakeShared<FWaterImpactFootprint>();
        Owned->MeshPath=Mesh->GetPathName();
        Owned->StrengthScale=.35f;
        for(int32 Index=0;Index<Count;++Index)
        {
            FTransform T=FTransform::Identity;
            if(Instances&&!Instances->GetInstanceTransform(Index,T,false))continue;
            auto& P=Owned->Patches.AddDefaulted_GetRef();
            P.Z=T.TransformPosition(FVector(0.,0.,PlaneZ)).Z;
            for(int32 K=0;K<8;++K)
            {
                const double A=UE_PI*(.125+.25*K);
                const FVector2D Q(T.TransformPosition(FVector(Radius*FMath::Cos(A),Radius*FMath::Sin(A),PlaneZ)));
                P.Polygon.Add(Q);
                P.Bounds+=Q;
            }
        }
    }
    const auto* Shape=Owned.IsValid()?Owned.Get():FindWaterImpactFootprint(Mesh);
    if(!Shape)
    {
        Shape=AdditionalWaterline(Mesh);
        if(!Shape||!ClearwaterRain::Active(GetWorld()))return;
    }
    StaticSurfaces.RemoveAll([](const FRegisteredWaterSurface& S){return !S.Component.IsValid();});
    for(auto& S:StaticSurfaces)
    {
        if(S.Component.Get()!=Component)continue;
        if(S.Material.IsValid()&&S.Material.Get()==Component->GetMaterial(Slot))
        {
            if(Owned){S.OwnedShape=Owned;S.Footprint=Owned.Get();}
            return;
        }
    }
    // A material assigned after BeginPlay (notably the boss gothic skin)
    // invalidates the old registration even though the mesh is unchanged.
    UnregisterWaterSurface(Component);
    ClearwaterRain::Apply(Component,Slot);
    if(auto* Material=Component->CreateDynamicMaterialInstance(Slot))
    {
        Material->SetScalarParameterValue(TEXT("WaterImpactEnabled"),1.f);
        for(int32 I=0;I<RippleSlots;++I)
            Material->SetVectorParameterValue(FName(*FString::Printf(TEXT("WaterHit%d"),I)),FLinearColor(0,0,-10000,0));
        const float ImmersionDepth=Shape->MeshPath.Contains(TEXT("RomanFountain"))?120.f:
            Shape->MeshPath.EndsWith(TEXT(".SM_HM_A40_Pool"))?34.f:
            Shape->MeshPath.EndsWith(TEXT(".SM_HM_A40_Bowl"))?18.f:
            Shape->MeshPath.Contains(TEXT("ShallowPuddles"))?2.f:0.f;
        StaticSurfaces.Add({Component,Material,Shape,ImmersionDepth,Owned});
    }
}

UMaterialInstanceDynamic* URiverPilotFXSubsystem::GetWaterSurfaceMaterial(const UStaticMeshComponent* Component) const
{
    for (const auto& Surface : StaticSurfaces)
        if (Surface.Component.Get() == Component) return Surface.Material.Get();
    return nullptr;
}

void URiverPilotFXSubsystem::SubmitSurfaceImpact(UStaticMeshComponent* Component, const FVector& Position, float Strength)
{
    for (const auto& Surface : StaticSurfaces)
    {
        if (Surface.Component.Get() != Component || !Surface.Material.IsValid()) continue;
        FFluidWaterContact Contact;
        Contact.Position = Position;
        Contact.Normal = Component->GetUpVector();
        Contact.Material = Surface.Material;
        Contact.Scale = Surface.Footprint->StrengthScale;
        Contact.Static = true;
        EmitWater(Contact, FMath::Clamp(Strength, 0.f, 2.f), FVector::ZeroVector, true);
        return;
    }
}

void URiverPilotFXSubsystem::UnregisterWaterSurface(UStaticMeshComponent* Component)
{
    StaticSurfaces.RemoveAll([Component](const FRegisteredWaterSurface& S){return !S.Component.IsValid()||S.Component.Get()==Component;});
}

bool URiverPilotFXSubsystem::IsWaterSurfaceRegistered(const UStaticMeshComponent* Component) const
{
    if(!Component)return false;
    for(const auto& Surface:StaticSurfaces)if(Surface.Component.Get()==const_cast<UStaticMeshComponent*>(Component))return true;
    return false;
}

void URiverPilotFXSubsystem::PrepareSplashPool(UNiagaraSystem* Splash)
{
    if(!Splash||!SplashPool.IsEmpty()||RiverBulletSplashFX::IsDedicatedServer(GetWorld()))return;
    // World-owned: removing a river/fountain must not destroy another water body's active hit.
    auto* Owner=GetWorld()->GetWorldSettings();
    for(int32 I=0;I<SplashSlots;++I)
    {
        auto* FX=NewObject<UNiagaraComponent>(Owner,NAME_None,RF_Transient);
        Owner->AddInstanceComponent(FX);
        FX->SetAutoActivate(false);FX->SetAutoDestroy(false);FX->SetAsset(Splash);
        FX->SetCastShadow(false);FX->SetCanEverAffectNavigation(false);
        FX->bReceivesDecals=false;FX->bVisibleInRayTracing=false;
        FX->bAffectDynamicIndirectLighting=false;FX->bAffectDistanceFieldLighting=false;
        FX->RegisterComponent();SplashPool.Add(FX);
    }
}

void URiverPilotFXSubsystem::BindRiver(ATemperateHillsWorld* River,TemperateRiver::FPlanPtr Plan,
    UMaterialInterface* Material,UNiagaraSystem* Splash)
{
    if(OwnerRiver.Get()==River&&WaterMID)return;
    if(OwnerRiver.IsValid())UnbindRiver(OwnerRiver.Get());
    if(!River||!Plan||Plan->Points.Num()<2||!Material||!Splash||GetWorld()->GetNetMode()==NM_DedicatedServer)return;
    OwnerRiver=River;RiverPlan=MoveTemp(Plan);
    WaterMID=UMaterialInstanceDynamic::Create(ClearwaterRain::Select(GetWorld(),Material),this);
    WaterMID->SetScalarParameterValue(TEXT("WaterImpactEnabled"),1.f);
    for(int32 I=0;I<RippleSlots;++I)
        WaterMID->SetVectorParameterValue(FName(*FString::Printf(TEXT("WaterHit%d"),I)),FLinearColor(0,0,-10000,0));
    PrepareSplashPool(Splash);
    UE_LOG(LogTemp,Display,TEXT("WATER_IMPACTS full river seed=%d length_m=%.0f splash=%s"),
        River->Seed,RiverPlan->Points.Last().Distance/100.,*Splash->GetPathName());
}

UMaterialInterface* URiverPilotFXSubsystem::GetRiverMaterial() const{return WaterMID.Get();}
void URiverPilotFXSubsystem::BindForestWater(ATemperateHillsWorld* River,TemperateForestWater::FPlanPtr Plan,UMaterialInterface* Material)
{
    if(!River || (OwnerRiver.IsValid() && River!=OwnerRiver.Get()))return;
    if(!OwnerRiver.IsValid())
    {
        if(!River->IsForestVillage() || !Plan || !Material)return;
        OwnerRiver=River;
    }
    ForestWaterPlan=Plan;
    if(!ForestWaterMID&&Material)
    {
        ForestWaterMID=UMaterialInstanceDynamic::Create(ClearwaterRain::Select(GetWorld(),Material),this);
        ForestWaterMID->SetScalarParameterValue(TEXT("WaterImpactEnabled"),1.f);
        for(int32 I=0;I<RippleSlots;++I)ForestWaterMID->SetVectorParameterValue(
            FName(*FString::Printf(TEXT("WaterHit%d"),I)),FLinearColor(0,0,-10000,0));
    }
}
UMaterialInterface* URiverPilotFXSubsystem::GetForestWaterMaterial() const{return ForestWaterMID.Get();}

void URiverPilotFXSubsystem::BindForestRiverLake(ATemperateHillsWorld* River,AForestVillageRegion* Region,
    UMaterialInterface* Material,UNiagaraSystem* Splash)
{
    if(!River||!Region||(!Region->HasRiverLake()&&!Region->HasPlainsPonds())||!Material||GetWorld()->GetNetMode()==NM_DedicatedServer)return;
    if(!OwnerRiver.IsValid()) OwnerRiver=River;
    ForestRiverLakeRegion=Region;
    if(!WaterMID)
    {
        // Preserve one shared hit/wake MID across the creek, lake and plains pools.
        auto* Selected=ClearwaterRain::Select(GetWorld(),Material);
        if(Region->HasRiverLake()&&Selected==Material) Selected=ClearwaterSamples::Surface(TEXT("M_CW2_Stream"),Material);
        WaterMID=UMaterialInstanceDynamic::Create(Selected,this);
        WaterMID->SetScalarParameterValue(TEXT("WaterImpactEnabled"),1.f);
        for(int32 I=0;I<RippleSlots;++I)
            WaterMID->SetVectorParameterValue(FName(*FString::Printf(TEXT("WaterHit%d"),I)),FLinearColor(0,0,-10000,0));
    }
    if(Splash) PrepareSplashPool(Splash);
    UE_LOG(LogTemp,Display,TEXT("WATER_IMPACTS forest river-lake bound (mat=%s)"),*Material->GetPathName());
}

bool URiverPilotFXSubsystem::FindStaticCrossing(const FVector& Start,const FVector& End,FVector& Position,
    FVector& Normal,UMaterialInstanceDynamic*& Material,float& Scale) const
{
    double Best=2.;
    const FBox TraceBounds(Start.ComponentMin(End),Start.ComponentMax(End));
    for(const auto& Surface:StaticSurfaces)
    {
        const auto* Component=Surface.Component.Get();
        if(!Component||!Surface.Material.IsValid()||!Component->IsRegistered()||!Component->IsVisible()
            ||Component->GetOwner()->IsHidden())continue;
        if(!Component->Bounds.GetBox().ExpandBy(4.).Intersect(TraceBounds))continue;
        const FTransform& Transform=Component->GetComponentTransform();
        const FVector A=Transform.InverseTransformPosition(Start),B=Transform.InverseTransformPosition(End);
        if(B.Z>=A.Z-KINDA_SMALL_NUMBER)continue;
        for(const auto& Patch:Surface.Footprint->Patches)
        {
            const double T=(Patch.Z-A.Z)/(B.Z-A.Z);
            if(T<0||T>1||T>=Best)continue;
            const FVector2D P(FMath::Lerp(A,B,T));
            if(!Patch.Bounds.IsInsideOrOn(P))continue;
            bool Inside=false;
            for(int32 I=0,J=Patch.Polygon.Num()-1;I<Patch.Polygon.Num();J=I++)
            {
                const FVector2D& V=Patch.Polygon[I];const FVector2D& W=Patch.Polygon[J];
                if((V.Y>P.Y)!=(W.Y>P.Y)&&P.X<(W.X-V.X)*(P.Y-V.Y)/(W.Y-V.Y)+V.X)Inside=!Inside;
            }
            if(!Inside)continue;
            Best=T;Position=FMath::Lerp(Start,End,T);
            Normal=Transform.TransformVectorNoScale(FVector::UpVector).GetSafeNormal();
            Material=Surface.Material.Get();Scale=Surface.Footprint->StrengthScale;
        }
    }
    return Best<=1.;
}

bool URiverPilotFXSubsystem::FindWaterCrossing(const FVector& Start,const FVector& End,FFluidWaterContact& Contact) const
{
    Contact=FFluidWaterContact();double Along=0;
    FVector Position=End,Normal=FVector::UpVector;UMaterialInstanceDynamic* Material=nullptr;float Scale=1;
    if(OwnerRiver.IsValid()&&WaterMID&&RiverPlan&&RiverPlan->IntersectWaterSegment(Start,End,
        0.,RiverPlan->Points.Last().Distance,Position,Normal,Along)
        &&OwnerRiver->Height(Position.X,Position.Y)<Position.Z-1.)Material=WaterMID;
    if(ForestRiverLakeRegion.IsValid()&&WaterMID)
    {
        FVector RLPos,RLNorm;
        if(ForestRiverLakeRegion->IntersectRiverLakeSegment(Start,Material?Position:End,RLPos,RLNorm))
        {Position=RLPos;Normal=RLNorm;Material=WaterMID;Scale=1.f;}
    }
    if(ForestWaterPlan&&ForestWaterMID&&OwnerRiver.IsValid())
    {
        FVector PoolPoint;
        if(ForestWaterPlan->IntersectSegment(Start,Material?Position:End,PoolPoint)
            &&OwnerRiver->Height(PoolPoint.X,PoolPoint.Y)<PoolPoint.Z-1)
        {Position=PoolPoint;Normal=FVector::UpVector;Material=ForestWaterMID;Scale=.55f;}
    }
    const FVector WaterEnd=Material?Position:End;
    Contact.Static=FindStaticCrossing(Start,WaterEnd,Position,Normal,Material,Scale);
    Contact.Position=Position;Contact.Normal=Normal;Contact.Material=Material;Contact.Scale=Scale;
    return Material!=nullptr;
}

bool URiverPilotFXSubsystem::SampleWater(const FVector& Feet,float MaxDepth,FFluidWaterContact& Contact) const
{
    if(!FindWaterCrossing(Feet+FVector(0,0,MaxDepth),Feet-FVector(0,0,2),Contact))return false;
    Contact.Depth=FMath::Max(0.f,float(Contact.Position.Z-Feet.Z));
    return true;
}

void URiverPilotFXSubsystem::PrepareSplashAudio()
{
    UWorld* World=GetWorld();
    if(RiverBulletSplashFX::IsDedicatedServer(World))return;
    if(SplashSounds.IsEmpty())
    {
        for(int32 I=0;I<SplashVoiceSlots;++I)
            if(USoundBase* S=SplashSoundTemplates[I].Get())SplashSounds.Add(S);
    }
    if(!SplashVoices.IsEmpty()||SplashSounds.IsEmpty())return;
    auto* Owner=World->GetWorldSettings();
    if(!Owner)return;
    FSoundAttenuationSettings Attenuation;
    Attenuation.bAttenuate=true;
    Attenuation.bSpatialize=true;
    Attenuation.AttenuationShapeExtents=FVector(140.f);
    Attenuation.FalloffDistance=4200.f;
    Attenuation.bEnableOcclusion=false;
    for(int32 I=0;I<SplashVoiceSlots;++I)
    {
        auto* Voice=NewObject<UAudioComponent>(Owner,NAME_None,RF_Transient);
        Owner->AddInstanceComponent(Voice);
        Voice->bAutoDestroy=false;
        Voice->SetAutoActivate(false);
        Voice->bOverrideAttenuation=true;
        Voice->SetAttenuationOverrides(Attenuation);
        Voice->RegisterComponent();
        SplashVoices.Add(Voice);
    }
}

void URiverPilotFXSubsystem::PlayBulletWaterSound(const FVector& Position,float Strength,float Scale,double Now)
{
    if(SplashSounds.IsEmpty()||SplashVoices.IsEmpty()||Now-LastSplashSoundTime<.045)return;
    int32 Slot=INDEX_NONE;
    for(int32 I=0;I<SplashVoiceSlots;++I)
        if(SplashVoiceUntil[I]<=Now&&SplashVoices[I]&&!SplashVoices[I]->IsPlaying()){Slot=I;break;}
    if(Slot==INDEX_NONE)return;
    const bool bDeep=(Strength*Scale)>=.65f&&SplashSounds.Num()>=4;
    const int32 Base=bDeep?2:0;
    const int32 Span=FMath::Min(2,SplashSounds.Num()-Base);
    int32 Variant=Base+(Span>1?FMath::RandRange(0,Span-1):0);
    if(Variant==LastSplashSoundVariant&&Span>1)Variant=Base+((Variant-Base+1)%Span);
    USoundBase* Sound=SplashSounds.IsValidIndex(Variant)?SplashSounds[Variant].Get():SplashSounds[0].Get();
    if(!Sound)return;
    auto* Voice=SplashVoices[Slot].Get();
    Voice->SetSound(Sound);
    Voice->SetWorldLocation(Position);
    Voice->SetVolumeMultiplier(FMath::Clamp(.36f+Strength*Scale*.32f,.25f,.76f));
    // Crisp, snappy ballistic entry crack/plop pitch (higher & lighter on shallow puddles).
    Voice->SetPitchMultiplier(bDeep?FMath::FRandRange(1.14f,1.34f):FMath::FRandRange(1.30f,1.52f));
    Voice->Play();
    SplashVoiceUntil[Slot]=Now+.42;
    LastSplashSoundVariant=Variant;
    LastSplashSoundTime=Now;
}

bool URiverPilotFXSubsystem::TryBulletCrossing(const FVector& Start,const FVector& End,float SpeedCM)
{
    FFluidWaterContact Contact;if(!FindWaterCrossing(Start,End,Contact))return false;
    const float UserScale=FMath::Clamp(RiverBulletSplashFX::BulletSplashScale.GetValueOnGameThread(),0.f,2.f);
    const FVector Direction=(End-Start).GetSafeNormal();
    const float Incidence=FMath::Clamp(float(-FVector::DotProduct(Direction,Contact.Normal)),0.f,1.f);
    const FVector Horiz=FVector::VectorPlaneProject(Direction,Contact.Normal).GetSafeNormal();
    // Shallow grazing bullets kick a realistic forward rooster-tail spray; steep shots rise into a tall Worthington jet.
    const FVector ObliqueFlow=Horiz*FMath::Lerp(165.f,32.f,Incidence)+Contact.Normal*18.f;
    const float Strength=FMath::Clamp(SpeedCM/35000.f,.82f,1.30f)*FMath::Lerp(.88f,1.16f,Incidence)*UserScale;
    EmitWater(Contact,UserScale>.01f?FMath::Max(.82f,Strength):.18f,ObliqueFlow,true,1.f,UserScale>.01f);
    return true;
}

void URiverPilotFXSubsystem::EmitBulletSplashFallback(const FVector& Position,const FVector& Normal,const FVector& Incoming,float SpeedCM)
{
    UWorld* World=GetWorld();
    if(RiverBulletSplashFX::IsDedicatedServer(World))return;
    const float UserScale=FMath::Clamp(RiverBulletSplashFX::BulletSplashScale.GetValueOnGameThread(),0.f,2.f);
    if(UserScale<=.01f)return;
    const double Now=World->GetTimeSeconds();
    // Deduplicate against registered water crossings so rivers/Clearwater/fountains never double-spawn.
    for(const auto& Recent:RecentWaterHits)
        if(Now-Recent.Time<.065&&FVector::DistSquared(Recent.Position,Position)<1024.f)return;
    FFluidWaterContact Contact;
    Contact.Position=Position;
    Contact.Normal=Normal.GetSafeNormal(SMALL_NUMBER,FVector::UpVector);
    Contact.Scale=.85f;
    Contact.Static=true;
    const FVector Dir=Incoming.GetSafeNormal(SMALL_NUMBER,-Contact.Normal);
    const float Incidence=FMath::Clamp(float(-FVector::DotProduct(Dir,Contact.Normal)),0.f,1.f);
    const FVector Horiz=FVector::VectorPlaneProject(Dir,Contact.Normal).GetSafeNormal();
    const FVector ObliqueFlow=Horiz*FMath::Lerp(155.f,30.f,Incidence)+Contact.Normal*16.f;
    const float Strength=FMath::Clamp(SpeedCM/35000.f,.82f,1.25f)*FMath::Lerp(.88f,1.14f,Incidence)*UserScale;
    EmitWater(Contact,FMath::Max(.82f,Strength),ObliqueFlow,true,1.f,true);
}

void URiverPilotFXSubsystem::EmitWater(const FFluidWaterContact& Contact,float Strength,const FVector& Flow,bool bImportant,float Spread,bool bBallistic)
{
    UWorld* World=GetWorld();
    if(RiverBulletSplashFX::IsDedicatedServer(World))return;
    auto* Material=Contact.Material.Get();
    if(!Material&&!bBallistic)return;
    const double Now=World->GetTimeSeconds();
    const FVector& Position=Contact.Position;
    const float Scale=Contact.Scale;
    if(bBallistic)
    {
        // Coalesce overlapping shotgun pellets / high-RPM water impacts within 16 cm & 45 ms to keep GPU fill-rate silky.
        for(const auto& Recent:RecentWaterHits)
            if(Now-Recent.Time<.045&&FVector::DistSquared(Recent.Position,Position)<256.f)return;
        RecentWaterHits[RecentWaterCursor]={Position,Now};
        RecentWaterCursor=(RecentWaterCursor+1)%UE_ARRAY_COUNT(RecentWaterHits);
    }
    Tokens=FMath::Min(8.f,Tokens+float(FMath::Max(0.,Now-LastBudgetTime))*34.f);LastBudgetTime=Now;
    if(Tokens<(bImportant?1.f:3.f))return;
    --Tokens;
    if(Material)
    {
        ExcitePatch(Contact,Strength,Spread*13.f);
        const FName HitName(*FString::Printf(TEXT("WaterHit%d"),RippleCursor));
        if(auto* Previous=RippleOwners[RippleCursor].Get())
            Previous->SetVectorParameterValue(HitName,FLinearColor(0,0,-10000,0));
        Material->SetVectorParameterValue(HitName,FLinearColor(Position.X,Position.Y,Now,Strength*Scale));
        Material->SetVectorParameterValue(FName(*FString::Printf(TEXT("WaterHitMeta%d"),RippleCursor)),
            FLinearColor(Position.Z,Strength*Scale,Scale*Spread,Contact.Static?12.f:0.f));
        RippleOwners[RippleCursor]=Material;RippleCursor=(RippleCursor+1)%RippleSlots;
    }
    if(bBallistic)PlayBulletWaterSound(Position,Strength,Scale,Now);
    auto* Budget=World->GetSubsystem<UFluidPresentationSubsystem>();
    const int32 Granted=Budget?Budget->AllocateDetail(Position,8,bImportant):8;
    if(Granted==0||SplashPool.IsEmpty())return; // Low-cost surface rings & audio survive when splash detail is exhausted.
    UNiagaraComponent* Picked=nullptr;
    for(int32 I=0;I<SplashPool.Num();++I)
    {
        const int32 Idx=(SplashCursor+I)%SplashPool.Num();
        if(SplashPool[Idx]&&!SplashPool[Idx]->IsActive())
        {
            Picked=SplashPool[Idx].Get();
            SplashCursor=(Idx+1)%SplashPool.Num();
            break;
        }
    }
    if(!Picked&&bBallistic&&SplashPool[SplashCursor])
    {
        // Under intense automatic fire, recycle the oldest slot so the newest shot right in view stays responsive.
        Picked=SplashPool[SplashCursor].Get();
        SplashCursor=(SplashCursor+1)%SplashPool.Num();
    }
    if(Picked)
    {
        Picked->SetWorldLocationAndRotation(Position+Contact.Normal*1.5,FRotator::ZeroRotator);
        Picked->SetVariableFloat(TEXT("User.Strength"),Strength*Scale);
        Picked->SetVariableVec3(TEXT("User.Flow"),Flow*Scale);
        Picked->SetVariableFloat(TEXT("User.DetailReduction"),1.f-float(Granted)/8.f);
        Picked->SetVariableFloat(TEXT("User.Ballistic"),bBallistic?1.f:0.f);
        Picked->Activate(true);
    }
}

void URiverPilotFXSubsystem::CharacterWater(const FFluidWaterContact& Contact,const FVector& Velocity,float LandingSpeed,bool bPlayer)
{
    const float Speed=Velocity.Size2D();
    const float DepthScale=FMath::Lerp(.52f,1.05f,FMath::Clamp(Contact.Depth/65.f,0.f,1.f));
    const float Strength=LandingSpeed>0?FMath::Clamp(LandingSpeed/500.f,.9f,1.75f)
        :FMath::Lerp(.34f,.85f,FMath::Clamp(Speed/650.f,0.f,1.f))*DepthScale;
    EmitWater(Contact,Strength,Velocity.GetClampedToMaxSize(650.f)*.07f+FVector(0,0,LandingSpeed>0?32:10),bPlayer);
}

void URiverPilotFXSubsystem::PrepareSteamPool()
{
    auto* Asset=SteamTemplate.Get();if(!Asset||!SteamPool.IsEmpty()||RiverBulletSplashFX::IsDedicatedServer(GetWorld()))return;
    auto* Owner=GetWorld()->GetWorldSettings();
    for(int32 I=0;I<6;++I)
    {
        auto* FX=NewObject<UNiagaraComponent>(Owner,NAME_None,RF_Transient);Owner->AddInstanceComponent(FX);
        FX->SetAutoActivate(false);FX->SetAutoDestroy(false);FX->SetAsset(Asset);FX->SetCastShadow(false);
        FX->SetCanEverAffectNavigation(false);
        FX->bReceivesDecals=false;FX->bVisibleInRayTracing=false;
        FX->bAffectDynamicIndirectLighting=false;FX->bAffectDistanceFieldLighting=false;
        FX->RegisterComponent();SteamPool.Add(FX);
    }
}

bool URiverPilotFXSubsystem::TryFireCrossing(const FVector& Start,const FVector& End,float Radius,bool bMeteor)
{
    FFluidWaterContact Contact;if(!FindWaterCrossing(Start,End,Contact))return false;
    const float Size=FMath::Clamp(Radius/210.375f,.6f,2.f);
    EmitWater(Contact,(bMeteor?1.9f:1.4f)*Size,FVector(0,0,bMeteor?85:55),true,(bMeteor?1.65f:1.2f)*Size);
    for(auto& FX:SteamPool)if(FX&&!FX->IsActive())
    {
        FX->SetWorldLocationAndRotation(Contact.Position+Contact.Normal*8,FRotationMatrix::MakeFromZ(Contact.Normal).Rotator());
        FX->SetWorldScale3D(FVector(Size));
        FX->SetVariableVec3(TEXT("User.LocalUp"),FX->GetComponentTransform().InverseTransformVectorNoScale(FVector::UpVector));
        FX->SetVariableFloat(TEXT("User.ImpactGrowth"),Size-1);
        FX->SetVariableFloat(TEXT("User.SurfaceHit"),1);
        FX->SetVariableFloat(TEXT("User.SteamCount"),bMeteor?6.f:4.f);
        if(auto* Budget=GetWorld()->GetSubsystem<UFluidPresentationSubsystem>())Budget->ConfigureSmoke(FX,bMeteor?6:4,true);
        FX->Activate(true);break;
    }
    return true;
}

bool URiverPilotFXSubsystem::IsSubmergedRiverbed(const FHitResult& Hit) const
{
    if(const auto* StaticComp=Cast<UStaticMeshComponent>(Hit.GetComponent()))
        if(IsWaterSurfaceRegistered(StaticComp))return true;
    if(RiverPlan&&OwnerRiver.IsValid())
    {
        const auto Sample=RiverPlan->Sample(Hit.ImpactPoint.X,Hit.ImpactPoint.Y);
        if(Sample.Distance<Sample.HalfWidth&&Hit.ImpactPoint.Z<Sample.WaterZ-0.5)return true;
    }
    if(const auto* Region=ForestRiverLakeRegion.Get())
    {
        FForestRiverLakeSample S;
        if(Region->SampleRiverLake(Hit.ImpactPoint.X,Hit.ImpactPoint.Y,S)&&Hit.ImpactPoint.Z<S.WaterZCm-0.5f)return true;
    }
    if(ForestWaterPlan&&OwnerRiver.IsValid())
    {
        FVector PoolPoint;
        if(ForestWaterPlan->IntersectSegment(Hit.ImpactPoint+FVector(0,0,220.),Hit.ImpactPoint-FVector(0,0,2.),PoolPoint)
            &&Hit.ImpactPoint.Z<=PoolPoint.Z+1.0)
            return true;
    }
    // Check registered static water surfaces (Clearwater lakes, fountains, dungeon puddles, pools)
    // directly above the impact point using each surface's actual immersion depth so submerged
    // basin floors and rocks never emit dry sparks, dust, or bullet-hole decals.
    for(const auto& Surface:StaticSurfaces)
    {
        const auto* Component=Surface.Component.Get();
        if(!Component||!Surface.Footprint||!Component->IsRegistered()||!Component->IsVisible()
            ||(Component->GetOwner()&&Component->GetOwner()->IsHidden()))continue;
        const double CheckHeight=FMath::Max(Surface.ImmersionDepthCm>0.f?double(Surface.ImmersionDepthCm)+12.:350.,12.);
        const FBox CompBox=Component->Bounds.GetBox();
        if(Hit.ImpactPoint.X<CompBox.Min.X-4.||Hit.ImpactPoint.X>CompBox.Max.X+4.
            ||Hit.ImpactPoint.Y<CompBox.Min.Y-4.||Hit.ImpactPoint.Y>CompBox.Max.Y+4.)continue;
        if(Hit.ImpactPoint.Z>CompBox.Max.Z+4.||Hit.ImpactPoint.Z<CompBox.Min.Z-CheckHeight)continue;
        const FTransform& Transform=Component->GetComponentTransform();
        const FVector A=Transform.InverseTransformPosition(Hit.ImpactPoint+FVector(0,0,CheckHeight));
        const FVector B=Transform.InverseTransformPosition(Hit.ImpactPoint-FVector(0,0,2.));
        if(B.Z>=A.Z-KINDA_SMALL_NUMBER)continue;
        for(const auto& Patch:Surface.Footprint->Patches)
        {
            const double T=(Patch.Z-A.Z)/(B.Z-A.Z);
            if(T<0.||T>1.)continue;
            const FVector2D P(FMath::Lerp(A,B,T));
            if(!Patch.Bounds.IsInsideOrOn(P))continue;
            bool Inside=false;
            for(int32 I=0,J=Patch.Polygon.Num()-1;I<Patch.Polygon.Num();J=I++)
            {
                const FVector2D& V=Patch.Polygon[I];const FVector2D& W=Patch.Polygon[J];
                if((V.Y>P.Y)!=(W.Y>P.Y)&&P.X<(W.X-V.X)*(P.Y-V.Y)/(W.Y-V.Y)+V.X)Inside=!Inside;
            }
            if(Inside)return true;
        }
    }
    return false;
}

void URiverPilotFXSubsystem::UnbindRiver(ATemperateHillsWorld* River)
{
    if(River&&River!=OwnerRiver.Get())return;
    WaterMID=nullptr;RiverPlan.Reset();OwnerRiver.Reset();
    ForestRiverLakeRegion.Reset();
    ForestWaterMID=nullptr;ForestWaterPlan.Reset();
}

void URiverPilotFXSubsystem::Deinitialize()
{
    LocalPatch.Reset();
    EndNativeOptics();
    FWorldDelegates::LevelAddedToWorld.Remove(LevelAddedHandle);
    FWorldDelegates::LevelRemovedFromWorld.RemoveAll(this);
    if(SplashLoad){SplashLoad->CancelHandle();SplashLoad.Reset();}
    if(SplashAudioLoad){SplashAudioLoad->CancelHandle();SplashAudioLoad.Reset();}
    if(SteamLoad){SteamLoad->CancelHandle();SteamLoad.Reset();}
    for(auto& Voice:SplashVoices)if(Voice)
    {
        Voice->Stop();
        if(auto* Owner=Voice->GetOwner())Owner->RemoveInstanceComponent(Voice);
        Voice->DestroyComponent();
    }
    SplashVoices.Reset();
    SplashSounds.Reset();
    for(auto& FX:SteamPool)if(FX)
    {
        FX->DeactivateImmediate();
        if(auto* Owner=FX->GetOwner())Owner->RemoveInstanceComponent(FX);
        FX->DestroyComponent();
    }
    SteamPool.Reset();
    UnbindRiver(nullptr);StaticSurfaces.Reset();
    for(auto& Owner:RippleOwners)Owner.Reset();
    for(auto& FX:SplashPool)if(FX)
    {
        FX->DeactivateImmediate();
        if(auto* Owner=FX->GetOwner())Owner->RemoveInstanceComponent(FX);
        FX->DestroyComponent();
    }
    SplashPool.Reset();Super::Deinitialize();
}

void URiverPilotFXSubsystem::UpdateWake(AActor* Owner,const FFluidWaterContact& Contact,const FVector& Velocity,float Width)
{
    auto* Material=Contact.Material.Get();const float Speed=Velocity.Size2D();
    if(!Owner||!Material||Speed<55.f||Contact.Depth<3.f)return;
    const double Now=GetWorld()->GetTimeSeconds();
    // Slot zero is local. On a listen server IsPlayerControlled() includes
    // all remote players too, so require both predicates.
    const auto* Pawn=Cast<APawn>(Owner);
    const bool Player=Pawn&&Pawn->IsPlayerControlled()&&Pawn->IsLocallyControlled();
    int32 Slot=Player?0:1;
    if(!Player)
    {
        for(int32 I=1;I<4;++I)
        {
            if(Wakes[I].Owner.Get()==Owner){Slot=I;break;}
            if(Wakes[I].Time<Wakes[Slot].Time)Slot=I;
        }
        if(Wakes[Slot].Owner.Get()!=Owner&&Now-Wakes[Slot].Time<.24)return;
    }
    auto& Wake=Wakes[Slot];if(Wake.Owner.Get()==Owner&&Now-Wake.Time<.10)return;
    const FName MotionName(*FString::Printf(TEXT("WaterWakeMotion%d"),Slot));
    if(auto* Old=Wake.Material.Get();Old&&Old!=Material)Old->SetVectorParameterValue(MotionName,FLinearColor(1,0,0,-10000));
    const FVector Direction=Velocity.GetSafeNormal2D();
    Material->SetVectorParameterValue(FName(*FString::Printf(TEXT("WaterWake%d"),Slot)),
        FLinearColor(Contact.Position.X,Contact.Position.Y,Contact.Position.Z,FMath::Clamp(Width,12.f,100.f)*Contact.Scale));
    Material->SetVectorParameterValue(MotionName,FLinearColor(Direction.X,Direction.Y,FMath::Clamp(Speed/650.f,.08f,1.f),Now));
    if(Player&&Now-LastWakeImpulse>.066)
    {
        ExcitePatch(Contact,FMath::Min(.7f,Speed/800.f),Width*.5f);
        LastWakeImpulse=Now;
    }
    Wake.Owner=Owner;Wake.Material=Material;Wake.Time=Now;
}

bool URiverPilotFXSubsystem::BodyWater(const FVector& Previous,const FVector& Position,const FVector& Velocity,const FVector& Extent,float Mass)
{
    if(Mass<2.f||Velocity.Z> -60.f||Extent.GetMax()<12)return false;
    FFluidWaterContact Contact;if(!FindWaterCrossing(Previous,Position,Contact))return false;
    const float Radius=FMath::Clamp(float(FMath::Sqrt(Extent.X*Extent.Y)),12.f,180.f);
    const float Energy=FMath::Clamp(FMath::Sqrt(Mass/20.f)*FMath::Abs(float(Velocity.Z))/400.f,.45f,2.f);
    EmitWater(Contact,Energy,Velocity*.045f+FVector(0,0,35),true,FMath::Clamp(Radius/35.f,.7f,3.f));
    if(Radius>40.f)
    {
        const FVector Side=FVector::CrossProduct(Contact.Normal,Velocity.GetSafeNormal2D(UE_SMALL_NUMBER,FVector::ForwardVector)).GetSafeNormal();
        for(int32 Sign=-1;Sign<=1;Sign+=2)
        {
            FFluidWaterContact Edge;
            if(SampleWater(Contact.Position+Side*(Radius*.5f*Sign)-FVector(0,0,2),40,Edge))
                EmitWater(Edge,Energy*.7f,Velocity*.03f+FVector(0,0,25),false,FMath::Clamp(Radius/50.f,.6f,2.f));
        }
    }
    return true;
}
