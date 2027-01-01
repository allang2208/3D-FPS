#include "VillageSearchlight.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "HillsTavernSite.h"
#include "VillagePresentationView.h"
#include "TownEnergy.h"
#include "../Skills/IlluminationMarkComponent.h"
#include "VillageSiegeEngine.h"
#include "VillageSiegeUpgrades.h"
#include "TemperateHillsWorld.h"
#include "../Building/VoxelBuildPrefabActor.h"
#include "Components/SpotLightComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Materials/MaterialInterface.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "TimerManager.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"

namespace VillageLamp
{
    constexpr double Pivot = 36.4;
    constexpr double Lens = 20.8;
    constexpr double PitchLimit = 82.;
    constexpr int32 MaxSightChecks = 48;
    constexpr float BaseIntensity = 14.f;
    const FSoftObjectPath ConeMesh(TEXT("/Game/WorldGeneration/TemperateHills/ShopLighting/SM_VillageLightCone.SM_VillageLightCone"));
    const FSoftObjectPath ConeMaterial(TEXT("/Game/WorldGeneration/TemperateHills/HighVillageDefense/Searchlight12/M_SL12_Beam.M_SL12_Beam"));
    constexpr int32 Shift = (VillageSiegeUpgrades::SearchlightBaseIdx - VillageSiegeUpgrades::CoreCount) * VillageSiegeUpgrades::BitsPerStat;
    const FSoftObjectPath Flash(TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/NS_FireballImpactRealistic.NS_FireballImpactRealistic"));
    const FSoftObjectPath Impact(TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/S_FireballImpactLayered.S_FireballImpactLayered"));
}

FSoftObjectPath AVillageSearchlight::MeshAsset(const TCHAR* Part)
{
    return FSoftObjectPath(FString::Printf(TEXT("/Game/WorldGeneration/TemperateHills/HighVillageDefense/Searchlight12/SM_SL12_%s.SM_SL12_%s"),Part,Part));
}

AVillageSearchlight::AVillageSearchlight()
{
    PrimaryActorTick.bCanEverTick=true;
    PrimaryActorTick.bStartWithTickEnabled=false;
    SetNetUpdateFrequency(6.f);
    SetMinNetUpdateFrequency(2.f);
    Masonry->ComponentTags.Remove(TEXT("Traversal.FixedStructure"));
    Masonry->ComponentTags.Remove(TEXT("HillsVillagePerimeter"));
    bMasonryAffectsNavigation=false;
    Masonry->SetCanEverAffectNavigation(false);
    Yoke=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PanCarrier"));
    Head=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("LampHead"));
    Yoke->SetupAttachment(RootComponent);
    Head->SetupAttachment(Yoke);
    Head->SetRelativeLocation(FVector(0,0,VillageLamp::Pivot));
    for(UStaticMeshComponent* Part:{Yoke.Get(),Head.Get()})
    {
        Part->SetMobility(EComponentMobility::Movable);
        Part->SetCollisionProfileName(TEXT("BlockAllDynamic"));
        Part->SetGenerateOverlapEvents(false);
        Part->SetCanEverAffectNavigation(false);
        Part->SetReceivesDecals(false);
        Part->SetAffectDistanceFieldLighting(false);
        Part->SetVisibleInRayTracing(false);
    }
}

void AVillageSearchlight::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AVillageSearchlight,Aim);
    DOREPLIFETIME(AVillageSearchlight,LampRanks);
    DOREPLIFETIME(AVillageSearchlight,GridFeed);
}

void AVillageSearchlight::BeginPlay()
{
    Super::BeginPlay();
    if(!GetWorld()->IsGameWorld())return;
    if(GetNetMode()!=NM_DedicatedServer)
    {
        BurstLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(
            TArray<FSoftObjectPath>{VillageLamp::Flash,VillageLamp::Impact});
        Beam=NewObject<USpotLightComponent>(this,TEXT("SearchBeam"));
        AddInstanceComponent(Beam);
        Beam->SetupAttachment(Head);
        Beam->SetMobility(EComponentMobility::Movable);
        Beam->SetRelativeLocation(FVector(VillageLamp::Lens,0,0));
        Beam->SetLightColor(FLinearColor(.91f,.95f,1.f));
        Beam->SetIntensityUnits(ELightUnits::Unitless);
        Beam->SetUseInverseSquaredFalloff(false);
        // Narrow long-throw lamp: keep the far third useful, then fade to zero at the stated reach.
        Beam->SetLightFalloffExponent(1.35f);
        Beam->SetOuterConeAngle(VillageSiegeUpgrades::LightHalfAngle);
        Beam->SetInnerConeAngle(23.f);
        Beam->SetSourceRadius(7.f);
        Beam->SetSoftSourceRadius(10.f);
        Beam->SetInverseExposureBlend(.90f);
        Beam->SetSpecularScale(.12f);
        Beam->SetVolumetricScatteringIntensity(0.f);
        Beam->SetCastVolumetricShadow(false);
        Beam->SetAffectTranslucentLighting(false);
        Beam->SetCastShadows(true);
        Beam->SetMaxDrawDistance(13000.f);
        Beam->SetMaxDistanceFadeRange(1800.f);
        Beam->SetVisibility(false);
        Beam->RegisterComponent();
        ShaftLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(
            TArray<FSoftObjectPath>{VillageLamp::ConeMesh,VillageLamp::ConeMaterial},
            FStreamableDelegate::CreateUObject(this,&AVillageSearchlight::CreateShaft));
    }
    ApplyHealth();
}

void AVillageSearchlight::CreateShaft()
{
    if(!Beam || Shaft || bDisconnected || IsActorBeingDestroyed() || GetNetMode()==NM_DedicatedServer)return;
    auto* Mesh=Cast<UStaticMesh>(VillageLamp::ConeMesh.ResolveObject());
    auto* Material=Cast<UMaterialInterface>(VillageLamp::ConeMaterial.ResolveObject());
    if(!Mesh || !Material)return;
    Shaft=NewObject<UInstancedStaticMeshComponent>(this,TEXT("SearchlightShaft"));
    AddInstanceComponent(Shaft);
    Shaft->SetupAttachment(Head);
    Shaft->SetMobility(EComponentMobility::Movable);
    Shaft->SetStaticMesh(Mesh);
    Shaft->SetMaterial(0,Material);
    Shaft->SetNumCustomDataFloats(3);
    Shaft->SetCastShadow(false);
    Shaft->bAffectDynamicIndirectLighting=false;
    Shaft->bAffectDistanceFieldLighting=false;
    Shaft->SetVisibleInRayTracing(false);
    Shaft->SetReceivesDecals(false);
    Shaft->SetGenerateOverlapEvents(false);
    Shaft->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Shaft->SetCanEverAffectNavigation(false);
    Shaft->SetCullDistances(8000,10600);
    Shaft->SetRelativeLocation(FVector(VillageLamp::Lens,0,0));
    Shaft->SetRelativeRotation(FQuat::FindBetweenNormals(-FVector::UpVector,FVector::ForwardVector));
    Shaft->SetVisibility(false);
    Shaft->RegisterComponent();
    // Both soft layers use a single instanced draw. The source cone points down local -Z.
    for(int32 I=0;I<2;++I)
    {
        const float Slope=FMath::Tan(FMath::DegreesToRadians(I==0?VillageSiegeUpgrades::LightHalfAngle:13.f));
        const int32 Slot=Shaft->AddInstance(FTransform(FQuat::Identity,FVector::ZeroVector,FVector(Slope,Slope,1.)));
        Shaft->SetCustomDataValue(Slot,1,I==0?.24f:.58f,false);
        Shaft->SetCustomDataValue(Slot,2,I==0?2.3f:2.7f,false);
    }
    OnRep_LampRanks();
}

void AVillageSearchlight::RefreshShaft()
{
    if(!Shaft || !Beam || !Beam->IsVisible() || !CanShine())
    {
        if(Shaft)Shaft->SetVisibility(false);
        GetWorldTimerManager().ClearTimer(ShaftTimer);
        return;
    }
    const FVector Origin=Beam->GetComponentLocation();
    const float Reach=FMath::Min(1800.f,.30f*Beam->AttenuationRadius);
    // The cosmetic shaft is culled at 106 m. Keep the timer alive so returning
    // viewers immediately recover clipping. Gameplay and the spotlight stay independent.
    const double Distance=VillagePresentationView::BudgetDistance(*GetWorld(),Origin,Reach);
    if(Distance>13000.+Reach)return;
    const bool bWantBeamShadow = !UHillsTavernSite::IsLocalViewerStrictlyInsideTavern(GetWorld());
    if (Beam->CastShadows != bWantBeamShadow)
    {
        Beam->SetCastShadows(bWantBeamShadow);
    }
    if(Distance>10600.+Reach)return;
    FCollisionQueryParams Q(SCENE_QUERY_STAT(LampShaftClip),false,this);
    if(const auto* Carrier=GetAttachParentActor())Q.AddIgnoredActor(Carrier);
    FHitResult Hit;
    const bool Blocked=GetWorld()->LineTraceSingleByChannel(Hit,Origin,Origin+Beam->GetForwardVector()*Reach,ECC_Visibility,Q);
    const float Length=Blocked?Hit.Distance:Reach;
    if(FMath::Abs(Length-DisplayShaftLength)>4.f || (Length>35.f)!=(DisplayShaftLength>35.f))
    {
        DisplayShaftLength=Length;
        Shaft->SetRelativeScale3D(FVector(FMath::Max(Length,1.f)*.01f));
    }
    Shaft->SetVisibility(Length>35.f);
}

void AVillageSearchlight::UpdateLightOutput()
{
    if(!Beam)return;
    const bool bShow=CanShine() && Head->GetStaticMesh()!=nullptr;
    Beam->SetVisibility(bShow);
    if(!bShow)
    {
        GetWorldTimerManager().ClearTimer(ShaftTimer);
        if(Shaft)Shaft->SetVisibility(false);
    }
    else if(Shaft)
    {
        RefreshShaft();
        if(!GetWorldTimerManager().IsTimerActive(ShaftTimer))
            GetWorldTimerManager().SetTimer(ShaftTimer,this,&AVillageSearchlight::RefreshShaft,.12f,true);
    }
}

void AVillageSearchlight::SetGridPower(bool bSupplied)
{
    if(!HasAuthority() || bDisconnected || IsActorBeingDestroyed())return;
    const uint8 Next=bSupplied?1:2;
    if(GridFeed==Next)
    {
        const bool bOn=CanShine();
        if(bOn!=GetWorldTimerManager().IsTimerActive(ScanTimer) ||
           bOn!=GetWorldTimerManager().IsTimerActive(MarkTimer))ApplyHealth();
        return;
    }
    FlushNetDormancy();
    GridFeed=Next;
    OnRep_GridFeed();
    ForceNetUpdate();
    UE_LOG(LogTemp,Display,TEXT("VILLAGE_SEARCHLIGHT id=%d power=%d scan=%d mark=%d"),
        SectionId,bSupplied,GetWorldTimerManager().IsTimerActive(ScanTimer),GetWorldTimerManager().IsTimerActive(MarkTimer));
}

void AVillageSearchlight::OnRep_GridFeed()
{
    if(HasActorBegunPlay() || IsActorBeginningPlay())ApplyHealth();
}

void AVillageSearchlight::OnRep_Setup()
{
    if(MeshPath.IsNull())return;
    const TArray<FSoftObjectPath> Assets{MeshPath,MeshAsset(TEXT("Yoke")),MeshAsset(TEXT("Head"))};
    if(Assets[0].ResolveObject() && Assets[1].ResolveObject() && Assets[2].ResolveObject())
        AssignParts();
    else if(!AssemblyLoad.IsValid())
        AssemblyLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(Assets,
            FStreamableDelegate::CreateUObject(this,&AVillageSearchlight::AssignParts));
}

void AVillageSearchlight::AssignParts()
{
    Masonry->SetStaticMesh(Cast<UStaticMesh>(MeshPath.ResolveObject()));
    Yoke->SetStaticMesh(Cast<UStaticMesh>(MeshAsset(TEXT("Yoke")).ResolveObject()));
    Head->SetStaticMesh(Cast<UStaticMesh>(MeshAsset(TEXT("Head")).ResolveObject()));
    ApplyHealth();
}

bool AVillageSearchlight::CanShine() const
{
    return !bDisconnected && Health>0.f && !ActorHasTag(TEXT("VoxelDetached")) && !IsActorBeingDestroyed() && TownEnergy::Powered(this);
}

bool AVillageSearchlight::IsMounted() const
{
    const auto* Carrier=Cast<AVoxelBuildPrefabActor>(GetAttachParentActor());
    return CanShine() && (!Carrier || !Carrier->IsFalling());
}

void AVillageSearchlight::ApplyHealth()
{
    Super::ApplyHealth();
    // A repaired light queues for a fresh slot instead of displacing another live lamp.
    if(HasAuthority() && Health<=0.f && GridFeed!=0)GridFeed=2;
    const bool bOn=CanShine();
    if(Head && Head->GetStaticMesh())
    {
        const int32 Emitter=Head->GetMaterialIndex(TEXT("SL12_Emitter"));
        const int32 Black=Head->GetMaterialIndex(TEXT("SL12_Black"));
        if(Emitter!=INDEX_NONE && Black!=INDEX_NONE)
            Head->SetMaterial(Emitter,bOn?nullptr:Head->GetStaticMesh()->GetMaterial(Black));
    }
    if(!bOn && (Health<=0.f||bDisconnected))Masonry->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    for(UStaticMeshComponent* Part:{Yoke.Get(),Head.Get()})
    {
        Part->SetVisibility(Health>0.f);
        Part->SetCollisionEnabled(Health>0.f && !bDisconnected?ECollisionEnabled::QueryAndPhysics:ECollisionEnabled::NoCollision);
    }
    if(!bOn)
    {
        ClearLightMarks();
        GetWorldTimerManager().ClearTimer(ScanTimer);
        SetActorTickEnabled(false);
        UpdateLightOutput();
        if(HasAuthority())Aim=FRotator::ZeroRotator;
        Shown=FRotator::ZeroRotator;
        Yoke->SetRelativeRotation(FRotator::ZeroRotator);
        Head->SetRelativeRotation(FRotator::ZeroRotator);
        return;
    }
    if(HasAuthority() && GetWorld()->IsGameWorld() && (HasActorBegunPlay() || IsActorBeginningPlay()))
    {
        if(!GetWorldTimerManager().IsTimerActive(ScanTimer))
            GetWorldTimerManager().SetTimer(ScanTimer,this,&AVillageSearchlight::Scan,.35f,true,.05f+.01f*(SectionId%30));
        if(!GetWorldTimerManager().IsTimerActive(MarkTimer))
            GetWorldTimerManager().SetTimer(MarkTimer,this,&AVillageSearchlight::RefreshLightMarks,.1f,true,.01f+.01f*(SectionId%10));
    }
    OnRep_LampRanks();
    OnRep_Aim();
}

void AVillageSearchlight::DetachPower()
{
    bDisconnected=true;
    ClearLightMarks();
    GetWorldTimerManager().ClearTimer(ScanTimer);
    SetActorTickEnabled(false);
    UpdateLightOutput();
}

void AVillageSearchlight::EndPlay(const EEndPlayReason::Type Reason)
{
    DetachPower();
    AssemblyLoad.Reset();
    BurstLoad.Reset();
    if(ShaftLoad)ShaftLoad->CancelHandle();
    ShaftLoad.Reset();
    Super::EndPlay(Reason);
}

double AVillageSearchlight::LightValue(int32 Stat) const
{
    using namespace VillageSiegeUpgrades;
    const FRanks Ranks{0,uint64(LampRanks)<<VillageLamp::Shift};
    return Installed(Ranks,Searchlight,Stat);
}

void AVillageSearchlight::OnRep_LampRanks()
{
    if(!Beam)return;
    Beam->SetAttenuationRadius(float(LightValue(VillageSiegeUpgrades::LightReach)));
    const float Output=float(LightValue(VillageSiegeUpgrades::LightOutput));
    Beam->SetIntensity(VillageLamp::BaseIntensity*Output);
    if(Shaft)
    {
        Shaft->SetCustomDataValue(0,0,.16f*Output,false);
        Shaft->SetCustomDataValue(1,0,.22f*Output,true);
    }
    UpdateLightOutput();
}

void AVillageSearchlight::Scan()
{
    if(!HasAuthority() || !IsMounted())return;
    const auto* Hills=Cast<ATemperateHillsWorld>(GetOwner());
    const uint32 NextRanks=Hills?uint32(Hills->GetAllSiegeRanks().High>>VillageLamp::Shift):LampRanks;
    const bool bChanged=NextRanks!=LampRanks;
    if(bChanged)
    {
        FlushNetDormancy();
        LampRanks=NextRanks;
        OnRep_LampRanks();
    }
    const FRotator Goal=SelectCone(LightValue(VillageSiegeUpgrades::LightReach));
    const bool bTurn=!Aim.Equals(Goal,Goal.IsZero()?.001:.65);
    if(bTurn)
    {
        if(!bChanged)FlushNetDormancy();
        Aim=Goal;
        OnRep_Aim();
    }
    else if(!IsActorTickEnabled() && !Shown.Equals(Aim,.005))OnRep_Aim();
    if(bTurn || bChanged)ForceNetUpdate();
}

void AVillageSearchlight::ClearLightMarks()
{
    GetWorldTimerManager().ClearTimer(MarkTimer);
    for(const auto& Weak:Illuminated)
        if(APawn* Unit=Weak.Get())UIlluminationMarkComponent::SetSearchlight(Unit,this,0);
    Illuminated.Reset();
    LitNow.Reset();
}

void AVillageSearchlight::RefreshLightMarks()
{
    if(!HasAuthority())return;
    if(!IsMounted())
    {
        for(const auto& Weak:Illuminated)
            if(APawn* Unit=Weak.Get())UIlluminationMarkComponent::SetSearchlight(Unit,this,0);
        Illuminated.Reset();
        return;
    }

    // Use the actual lamp during pan, tilt and idle. Aim is only the desired orientation.
    // Dedicated servers have the articulated meshes but no USpotLightComponent.
    const FVector Axis=Head->GetForwardVector();
    const FVector Origin=Head->GetComponentLocation()+Axis*VillageLamp::Lens;
    const double ReachSquared=FMath::Square(LightValue(VillageSiegeUpgrades::LightReach));
    const double CosSquared=FMath::Square(FMath::Cos(FMath::DegreesToRadians(double(VillageSiegeUpgrades::LightHalfAngle))));
    const uint8 Percent=uint8(FMath::RoundToInt(LightValue(VillageSiegeUpgrades::LightMark)*100.));
    FCollisionQueryParams Sight(SCENE_QUERY_STAT(SearchlightMark),false,this);
    if(const auto* Carrier=GetAttachParentActor())Sight.AddIgnoredActor(Carrier);
    LitNow.Reset();
    // The aiming budget only chooses the direction. All monsters in the lit volume qualify.
    TArray<APawn*,TInlineAllocator<32>> InBeam;
    for(const auto& Weak:AVillageSiegeEngine::CachedThreatPawns(GetWorld()))
    {
        APawn* Unit=Weak.Get();
        if(!Unit)continue;
        const FVector Point=Unit->GetActorLocation();
        const FVector Delta=Point-Origin;
        const double DistanceSquared=Delta.SizeSquared();
        const double Forward=FVector::DotProduct(Delta,Axis);
        if(Forward<=0. || DistanceSquared>ReachSquared || Forward*Forward<DistanceSquared*CosSquared)continue;
        if(!AVillageSiegeEngine::IsThreatUnit(Unit,this))continue;
        InBeam.Add(Unit);
        Sight.AddIgnoredActor(Unit);
    }
    // Match SelectCone: other targets do not hide the back row. Walls and terrain still block the beam.
    for(APawn* Unit:InBeam)
    {
        if(!IsValid(Unit) || GetWorld()->LineTraceTestByChannel(Origin,Unit->GetActorLocation(),ECC_Visibility,Sight))continue;
        if(UIlluminationMarkComponent::SetSearchlight(Unit,this,Percent))LitNow.Add(Unit);
    }
    for(const auto& Weak:Illuminated)
        if(!LitNow.Contains(Weak))
            if(APawn* Unit=Weak.Get())UIlluminationMarkComponent::SetSearchlight(Unit,this,0);
    Swap(Illuminated,LitNow);
}

FRotator AVillageSearchlight::SelectCone(double Range)
{
    const FVector Origin=GetActorLocation()+GetActorUpVector()*VillageLamp::Pivot;
    const FQuat Mount=GetActorQuat();
    FCollisionQueryParams Sight(SCENE_QUERY_STAT(SearchlightSight),false,this);
    if(const auto* Carrier=GetAttachParentActor())Sight.AddIgnoredActor(Carrier);
    TArray<FVector,TInlineAllocator<48>> Points;
    for(const auto& Weak:AVillageSiegeEngine::CachedThreatPawns(GetWorld()))
    {
        APawn* Unit=Weak.Get();
        if(!Unit || FVector::DistSquared(Origin,Unit->GetActorLocation())>FMath::Square(Range+VillageLamp::Lens)
            || !AVillageSiegeEngine::IsThreatUnit(Unit,this))continue;
        Sight.AddIgnoredActor(Unit); // Keep the back row of a pack in the population count.
        Points.Add(Unit->GetActorLocation());
    }
    if(Points.IsEmpty())return FRotator::ZeroRotator;
    struct FSample { FVector Direction; double Cutoff; };
    TArray<FSample,TInlineAllocator<48>> Seen;
    const double Half=FMath::DegreesToRadians(double(VillageSiegeUpgrades::LightHalfAngle));
    const int32 Samples=FMath::Min(Points.Num(),VillageLamp::MaxSightChecks);
    // Evenly sample the whole set during large raids, rotating the offset each refresh.
    for(int32 J=0;J<Samples;++J)
    {
        const FVector& P=Points[(ScanCursor+J*Points.Num()/Samples)%Points.Num()];
        const FVector Local=Mount.UnrotateVector(P-Origin);
        const double Distance=Local.Size();
        if(Distance<=VillageLamp::Lens || GetWorld()->LineTraceTestByChannel(Origin,P,ECC_Visibility,Sight))continue;
        // Offset the cone apex to the glass, rather than widening the beam on nearby targets.
        const double Angle=Half-FMath::Asin(VillageLamp::Lens*FMath::Sin(Half)/Distance);
        Seen.Add({Local/Distance,FMath::Cos(Angle)});
    }
    ScanCursor=Points.Num()>Samples?(ScanCursor+1)%Points.Num():0;
    if(Seen.IsEmpty())return FRotator::ZeroRotator;

    const FVector Previous=Aim.Vector();
    FRotator Best=FRotator::ZeroRotator;
    int32 BestCount=0;
    double BestQuality=-1.;
    auto Consider=[&](const FVector& Axis)
    {
        if(Axis.IsNearlyZero())return;
        FRotator Candidate=Axis.Rotation();
        Candidate.Pitch=FMath::Clamp(Candidate.Pitch,-VillageLamp::PitchLimit,VillageLamp::PitchLimit);
        const FVector Direction=Candidate.Vector();
        int32 Count=0;
        double Quality=.025*FVector::DotProduct(Direction,Previous);
        for(const FSample& Unit:Seen)
        {
            const double Align=FVector::DotProduct(Direction,Unit.Direction);
            if(Align>=Unit.Cutoff){++Count;Quality+=Align;}
        }
        if(Count>BestCount || (Count==BestCount && Count>0 && Quality>BestQuality))
        {
            BestCount=Count;
            BestQuality=Quality;
            Best=Candidate;
        }
    };
    Consider(Previous);
    for(const FSample& Seed:Seen)
    {
        Consider(Seed.Direction);
        FVector Core=FVector::ZeroVector, Wide=FVector::ZeroVector;
        for(const FSample& Other:Seen)
        {
            const double Alignment=FVector::DotProduct(Seed.Direction,Other.Direction);
            if(Alignment>=Other.Cutoff)Core+=Other.Direction;
            if(Alignment>=.5)Wide+=Other.Direction;
        }
        // A mean direction can light both edges even if no enemy stands at the centre.
        Consider(Core);
        Consider(Wide);
    }
    return Best;
}

void AVillageSearchlight::OnRep_Aim()
{
    SetActorTickEnabled(CanShine() && !Shown.Equals(Aim,.005));
}

void AVillageSearchlight::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if(!CanShine()){SetActorTickEnabled(false);return;}
    const double Step=LightValue(VillageSiegeUpgrades::LightTraverse)*DeltaSeconds;
    auto Advance=[Step](double From,double To)
    {
        return FRotator::NormalizeAxis(From+FMath::Clamp(FRotator::NormalizeAxis(To-From),-Step,Step));
    };
    Shown.Yaw=Advance(Shown.Yaw,Aim.Yaw);
    Shown.Pitch=Advance(Shown.Pitch,Aim.Pitch);
    Yoke->SetRelativeRotation(FRotator(0,Shown.Yaw,0));
    Head->SetRelativeRotation(FRotator(Shown.Pitch,0,0));
    if(Shown.Equals(Aim,.005))SetActorTickEnabled(false);
}

FVector AVillageSearchlight::TargetPoint(const FVector& From) const
{
    return Head->GetComponentLocation();
}

float AVillageSearchlight::TakeDamage(float Amount,const FDamageEvent& Event,AController* Source,AActor* Causer)
{
    if(!HasAuthority() || Health<=0.f || bDisconnected || ActorHasTag(TEXT("VoxelDetached")))return 0.f;
    const auto* Hills=Cast<ATemperateHillsWorld>(GetOwner());
    const double Reduction=Hills?VillageSiegeUpgrades::Installed(Hills->GetAllSiegeRanks(),
        VillageSiegeUpgrades::Searchlight,VillageSiegeUpgrades::LightArmor):0.;
    return Super::TakeDamage(Amount*float(1.-Reduction),Event,Source,Causer);
}

bool AVillageSearchlight::IsRepairSiteClear() const
{
    return Super::IsRepairSiteClear() && IsRepairMeshClear(Yoke,Yoke->GetComponentTransform())
        && IsRepairMeshClear(Head,Head->GetComponentTransform());
}

void AVillageSearchlight::PresentCollapse(const FVector&,int32,float)
{
    if(GetNetMode()==NM_DedicatedServer)return;
    const FVector Pos=Head->GetComponentLocation();
    if(Beam)Beam->SetVisibility(false);
    if(Shaft)Shaft->SetVisibility(false);
    if(auto* FX=Cast<UNiagaraSystem>(VillageLamp::Flash.ResolveObject()))
    {
        if(auto* Puff=UNiagaraFunctionLibrary::SpawnSystemAtLocation(this,FX,Pos,FRotator::ZeroRotator,
            FVector(.32),true,false,ENCPoolMethod::AutoRelease))
        {
            Puff->SetVariableFloat(TEXT("User.SurfaceHit"),1.f);
            Puff->SetVariableVec3(TEXT("User.LocalUp"),FVector::UpVector);
            Puff->SetVariableFloat(TEXT("User.ImpactGrowth"),-.48f);
            Puff->Activate(true);
        }
    }
    if(auto* Sound=Cast<USoundBase>(VillageLamp::Impact.ResolveObject()))
        ColdSteelSpatialAudio::PlayAtLocation(this, Sound, Pos, EColdSteelAudioTier::HeavyDefense, .45f, 1.16f);
}
