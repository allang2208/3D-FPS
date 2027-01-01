#include "ProductionHarvestSubsystem.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "ProductionObservers.h"
#include "ProductionHarvestAssets.h"
#include "ProductionBreakEffect.h"
#include "ProductionResource.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelPickup.h"
#include "../WorldGeneration/TemperateHillsWorld.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/GameInstance.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"
#include "GameFramework/Pawn.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"

bool UProductionHarvestSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
    const auto* World=Cast<UWorld>(Outer);
    return Super::ShouldCreateSubsystem(Outer)&&World&&(World->WorldType==EWorldType::Game||World->WorldType==EWorldType::PIE);
}
TStatId UProductionHarvestSubsystem::GetStatId() const
{ RETURN_QUICK_DECLARE_CYCLE_STAT(UProductionHarvestSubsystem,STATGROUP_Tickables); }
void UProductionHarvestSubsystem::Prepare(bool Wood)
{
    auto& Handle=Wood?WoodLoad:StoneLoad;
    if (!Handle) Handle=UAssetManager::GetStreamableManager().RequestAsyncLoad(ProductionHarvestAssets::LoadSet(Wood));
}
namespace
{
bool CanPlayRockAudio(const UWorld* World)
{
    if(!World || World->bIsTearingDown || World->GetNetMode()==NM_DedicatedServer || IsRunningDedicatedServer())return false;
    const UGameInstance* GI=World->GetGameInstance();
    return !GI || !GI->IsDedicatedServerInstance();
}

void PlayLoadedRockSound(UWorld* World,const FVector& At,const FSoftObjectPath& Path)
{
    if(auto* Sound=Cast<USoundBase>(Path.ResolveObject()))
        ColdSteelSpatialAudio::PlayAtLocation(World, Sound, At, EColdSteelAudioTier::IntimateFoley, .8f);
    else
        UE_LOG(LogTemp,Warning,TEXT("Harvest rock audio unavailable: %s"),*Path.ToString());
}
}

void UProductionHarvestSubsystem::PrepareRockAudio()
{
    if(RockAudioLoad || !CanPlayRockAudio(GetWorld()))return;
    RockAudioLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(
        ProductionHarvestAssets::RockSoundSet(),
        FStreamableDelegate::CreateUObject(this,&UProductionHarvestSubsystem::OnRockAudioReady),
        FStreamableManager::AsyncLoadHighPriority);
}

void UProductionHarvestSubsystem::PlaySurfaceRockSound(const FVector& At,uint32 EventSeed,bool bDepleted)
{
    UWorld* World=GetWorld();
    if(!CanPlayRockAudio(World))return;
    const FSoftObjectPath Path=ProductionHarvestAssets::RockSound(bDepleted,EventSeed);
    if(!bRockAudioReady)
    {
        // Also covers an early multicast that beats the first local hills tick.
        PrepareRockAudio();
        if(RockAudioLoad && !bRockAudioReady)
        {
            PendingRockSounds.Emplace(At,Path);
            return;
        }
    }
    PlayLoadedRockSound(World,At,Path);
}

void UProductionHarvestSubsystem::OnRockAudioReady()
{
    bRockAudioReady=true;
    auto Queued=MoveTemp(PendingRockSounds);
    UWorld* World=GetWorld();
    if(!CanPlayRockAudio(World))return;
    for(const auto& Event:Queued)PlayLoadedRockSound(World,Event.Key,Event.Value);
}
bool UProductionHarvestSubsystem::Ready(bool Wood) const
{
    const auto& Handle=Wood?WoodLoad:StoneLoad;
    if(!Handle||!Handle->HasLoadCompleted())return false;
    if(Wood)
        for(const auto& Path:ProductionHarvestAssets::LoadSet(true))if(!Path.ResolveObject())return false;
    return ProductionHarvestAssets::PickupMesh(Wood?TEXT("wood"):TEXT("stone")).ResolveObject()!=nullptr;
}
void UProductionHarvestSubsystem::PrepareFall(const FProductionResource& Resource)
{
    const int32 Variant=ProductionHarvestAssets::TreeVariant(Resource.Mesh);
    if(Variant==INDEX_NONE)return;
    Prepare(true);
    if(!FallLoads[Variant])FallLoads[Variant]=UAssetManager::GetStreamableManager().RequestAsyncLoad(ProductionHarvestAssets::FallingMesh(Variant));
}
bool UProductionHarvestSubsystem::ReadyFall(const FProductionResource& Resource) const
{
    const int32 Variant=ProductionHarvestAssets::TreeVariant(Resource.Mesh);
    return Variant!=INDEX_NONE&&FallLoads[Variant]&&FallLoads[Variant]->HasLoadCompleted()&&
        ProductionHarvestAssets::FallingMesh(Variant).ResolveObject()!=nullptr;
}
void UProductionHarvestSubsystem::ReleasePreparedFall(const FProductionResource& Resource)
{
    const int32 Variant=ProductionHarvestAssets::TreeVariant(Resource.Mesh);
    if(Variant!=INDEX_NONE&&FallLoads[Variant])
    {FallLoads[Variant]->ReleaseHandle();FallLoads[Variant].Reset();}
}
void UProductionHarvestSubsystem::ShowStumpAtCut(const FProductionResource& Resource)
{
    Hills=Resource.World;bStumpsDirty=true;
    RemoveGrowingTree(Resource.CandidateId);
    const auto* Pawn=UGameplayStatics::GetPlayerPawn(this,0);
    // Run before removing the standing tree and spawning the upper section,
    // in the same game-thread operation instead of waiting for the stream tick.
    UpdateStumps(Pawn?Pawn->GetActorLocation():Resource.Transform.GetLocation(),GetWorld()->GetTimeSeconds());
}

void UProductionHarvestSubsystem::InvalidateStumps(const FProductionResource& Resource)
{
    Hills=Resource.World;bStumpsDirty=true;
    // 不 RemoveGrowingTree：劈桩只是收走桩，同一候选点的幼树照常生长。
}
bool UProductionHarvestSubsystem::IsDropReady(const FString& Id) const
{const double* Time=VisibleAfter.Find(Id);return !Time||GetWorld()->GetTimeSeconds()>=*Time;}
void UProductionHarvestSubsystem::DelayDrops(const TArray<FString>& Ids,float Delay)
{
    const double Time=GetWorld()->GetTimeSeconds()+Delay;
    for(const auto& Id:Ids) VisibleAfter.Add(Id,Time);
    ScanCountdown=0;
}
void UProductionHarvestSubsystem::Burst(bool Wood,const FVector& At,uint32 Seed,bool Landing)
{
    if(!Wood){BurstRock(At,Seed,false);return;}
    if(!GetWorld()||GetWorld()->GetNetMode()==NM_DedicatedServer)return;
    Effects.RemoveAll([](const auto& E){return !E.IsValid();});
    if(Effects.Num()>=2)return;
    FActorSpawnParameters Spawn;Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if(auto* Effect=GetWorld()->SpawnActor<AProductionBreakEffect>(At,FRotator::ZeroRotator,Spawn))
    { Effect->Start(true,Seed,Landing);Effects.Add(Effect); }
}
void UProductionHarvestSubsystem::BurstRock(const FVector& At,uint32 Seed,bool bMinorChip,FVector ContactOffset,float RadiusCm)
{
    if(!GetWorld()||GetWorld()->GetNetMode()==NM_DedicatedServer)return;
    Effects.RemoveAll([](const auto& E){return !E.IsValid();});
    while(Effects.Num()>=2)
    {
        if(bMinorChip)return;
        if(AProductionBreakEffect* Oldest=Effects[0].Get())Oldest->Destroy();
        Effects.RemoveAt(0);
    }
    FActorSpawnParameters Spawn;Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if(auto* Effect=GetWorld()->SpawnActor<AProductionBreakEffect>(At,FRotator::ZeroRotator,Spawn))
    { Effect->StartRockShatter(Seed,bMinorChip,ContactOffset,RadiusCm);Effects.Add(Effect); }
}
void UProductionHarvestSubsystem::BurstCrystal(const FVector& At,uint32 Seed,bool bMinorChip)
{
    if(!GetWorld()||GetWorld()->GetNetMode()==NM_DedicatedServer)return;
    Effects.RemoveAll([](const auto& E){return !E.IsValid();});
    // Keep at most 2 concurrent lightweight crystal ISM bursts; recycle oldest on full shatter so fresh breaks always play crisply.
    while(Effects.Num()>=2)
    {
        if(bMinorChip)return;
        if(AProductionBreakEffect* Oldest=Effects[0].Get())Oldest->Destroy();
        Effects.RemoveAt(0);
    }
    FActorSpawnParameters Spawn;Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if(auto* Effect=GetWorld()->SpawnActor<AProductionBreakEffect>(At,FRotator::ZeroRotator,Spawn))
    { Effect->StartCrystalShatter(Seed,bMinorChip);Effects.Add(Effect); }
}
void UProductionHarvestSubsystem::Tick(float Delta)
{

    ScanCountdown-=Delta;if(ScanCountdown>0)return;ScanCountdown=.2f;
    auto* Profile=GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    auto* Pawn=UGameplayStatics::GetPlayerPawn(this,0);
    if(!Profile||!Pawn)return;
    if(!Hills.IsValid())for(TActorIterator<ATemperateHillsWorld> It(GetWorld());It;++It){Hills=*It;break;}
    if(Hills.IsValid()&&!RockAudioLoad)PrepareRockAudio();
    if(!Hills.IsValid()||!Hills->bReady)return;
    const auto WorldId=Hills->WorldId;
    const FVector Eye=Pawn->GetActorLocation();
    const double Now=GetWorld()->GetTimeSeconds();
    UpdateStumps(Eye,Now);
    UpdateGrowingTrees(Eye,Now);
    if(GetWorld()->GetNetMode()!=NM_Standalone)return;
    for(auto It=VisibleAfter.CreateIterator();It;++It)if(It.Value()<=Now)It.RemoveCurrent();
    struct FCandidate {FString Id;double Distance;};
    TArray<FCandidate> Candidates;
    const FString Map=UGameplayStatics::GetCurrentLevelName(this,true);
    for(const auto& Item:Profile->Items())
    {
        if(Item.Place!=2||Item.HarvestWorldId!=WorldId||Item.Map!=Map||VisibleAfter.Contains(Item.InstanceId))continue;
        const double Distance=FVector::DistSquared(Eye,Item.Position);
        if(Distance<FMath::Square(6400.))Candidates.Add({Item.InstanceId,Distance});
    }
    Candidates.Sort([](const auto& A,const auto& B){return A.Distance<B.Distance;});
    if(Candidates.Num()>40)Candidates.SetNum(40);
    TSet<FString> Wanted;for(const auto& C:Candidates)Wanted.Add(C.Id);
    int32 Removed=0;bool Synced=false;
    for(auto It=Pickups.CreateIterator();It;++It)
    {
        if(It.Value().IsValid()&&Wanted.Contains(It.Key()))continue;
        if(!Synced){Profile->SyncRuntime();Synced=true;}
        if(auto* Pickup=It.Value().Get())Pickup->Destroy();
        It.RemoveCurrent();if(++Removed>=2)break;
    }
    if(Pickups.Num()>=40)return;
    // At most one component/physics assembly per 0.2 s, nearest items first.
    for(const auto& Candidate:Candidates)
    {
        if(Pickups.Contains(Candidate.Id))continue;
        const auto* Item=Profile->FindItem(Candidate.Id);if(!Item)continue;
        if(ProductionHarvestAssets::IsMaterial(Item->Definition))
        {
            const bool Wood=Item->Definition==TEXT("wood");Prepare(Wood);if(!Ready(Wood))continue;
        }
        FActorSpawnParameters Spawn;Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        if(auto* Pickup=GetWorld()->SpawnActor<AColdSteelPickup>(Item->Position,Item->WorldRotation,Spawn))
        {Pickup->InitializeItem(*Item);Pickups.Add(Candidate.Id,Pickup);}
        break;
    }
}
void UProductionHarvestSubsystem::Deinitialize()
{
    if(RockAudioLoad)RockAudioLoad->CancelHandle();
    RockAudioLoad.Reset();
    PendingRockSounds.Empty();
    bRockAudioReady=false;
    if(GetWorld()&&GetWorld()->GetGameInstance())
        if(auto* Profile=GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>())Profile->SyncRuntime();
    for(auto& Pair:Pickups)if(auto* Pickup=Pair.Value.Get())Pickup->Destroy();
    Pickups.Empty();VisibleAfter.Empty();Effects.Empty();
    ClearGrowingTrees();
    for(auto& Component:Stumps)if(Component)Component->DestroyComponent();Stumps.Empty();
    if(StumpTrunks){StumpTrunks->DestroyComponent();StumpTrunks=nullptr;}
    if(WoodLoad)WoodLoad->CancelHandle();if(StoneLoad)StoneLoad->CancelHandle();
    WoodLoad.Reset();StoneLoad.Reset();
    for(auto& Handle:FallLoads){if(Handle)Handle->CancelHandle();Handle.Reset();}
    Super::Deinitialize();
}

void UProductionHarvestSubsystem::UpdateStumps(const FVector& Eye,double Now)
{
    if(Now<NextStumpRefresh&&!bStumpsDirty)return;
    NextStumpRefresh=Now+1;
    const FIntPoint Cell(FMath::FloorToInt(Eye.X/800),FMath::FloorToInt(Eye.Y/800));
    // Growth changes the stump while the player stands still as well.
    Prepare(true);
    // Small source-matched stumps for each registered poplar and beech form.
    for(int32 Variant=0;Variant<ProductionHarvestAssets::TreeVariantCount;++Variant)
        if(!ProductionHarvestAssets::Stump(Variant).ResolveObject())return;
    if(Stumps.IsEmpty())
    {
        for(int32 Variant=0;Variant<ProductionHarvestAssets::TreeVariantCount;++Variant)
        {
            auto* Component=NewObject<UInstancedStaticMeshComponent>(Hills.Get(),FName(*FString::Printf(TEXT("OriginalStumps_%d"),Variant)));
            Hills->AddInstanceComponent(Component);
            Component->SetStaticMesh(Cast<UStaticMesh>(ProductionHarvestAssets::Stump(Variant).ResolveObject()));
            Component->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Component->SetCanEverAffectNavigation(false);Component->SetCullDistances(5200,6400);
            Component->SetMobility(EComponentMobility::Movable);Component->RegisterComponent();Stumps.Add(Component);
        }
    }
    const auto Observers=ProductionObservers::Gather(GetWorld(),Eye);
    TArray<FTemperatePlacement> Places;TSet<uint64> Seen;
    for(const auto& View:Observers){TArray<FTemperatePlacement> Near;Hills->GetHarvestedStumps(FBox(View-FVector(6400,6400,50000),View+FVector(6400,6400,50000)),Near);
        for(const auto& P:Near)if(!Seen.Contains(P.CandidateId)){Seen.Add(P.CandidateId);Places.Add(P);}}
    Places.RemoveAll([&](const auto& P){return ProductionHarvestAssets::TreeVariant(P.Mesh)==INDEX_NONE||ProductionObservers::Distance(Observers,P.Transform.GetLocation())>FMath::Square(6400.f);});
    Places.Sort([&](const auto& A,const auto& B){return ProductionObservers::Distance(Observers,A.Transform.GetLocation())<ProductionObservers::Distance(Observers,B.Transform.GetLocation());});
    if(Places.Num()>64*Observers.Num())Places.SetNum(64*Observers.Num());
    TArray<FTransform> Groups[ProductionHarvestAssets::TreeVariantCount];
    for(const auto& Place:Places)Groups[ProductionHarvestAssets::TreeVariant(Place.Mesh)].Add(Place.Transform);
    for(int32 Variant=0;Variant<ProductionHarvestAssets::TreeVariantCount;++Variant)
    {Stumps[Variant]->ClearInstances();Stumps[Variant]->AddInstances(Groups[Variant],false,true,false);}
    UpdateStumpTrunks(Places);
    StumpCell=Cell;bStumpsDirty=false;
}

void UProductionHarvestSubsystem::UpdateStumpTrunks(const TArray<FTemperatePlacement>& Places)
{
    // 树桩碰撞（2026-09-28 用户要求桩可继续劈）：与渲染同一份表、同一节拍重建。
    // 每个未劈的桩一个 50 cm 见方的矮隐形盒（复用 TrunkCollisionMesh＝100 cm 立方，
    // 以 0.5 倍缩放落地），组件打 HarvestStump 标签供 ResolveProductionResource 分流；
    // 已劈开的桩在 GetHarvestedStumps 里就被 TreeStumpScale=0 过滤，不会进这份表。
    if(Places.IsEmpty()||!Hills.IsValid()||!Hills->Assets||!Hills->Assets->TrunkCollisionMesh.IsValid())
    {
        if(StumpTrunks)StumpTrunks->ClearInstances();
        return;
    }
    if(!StumpTrunks)
    {
        StumpTrunks=NewObject<UInstancedStaticMeshComponent>(Hills.Get(),TEXT("HarvestStumpTrunks"));
        Hills->AddInstanceComponent(StumpTrunks);
        StumpTrunks->SetupAttachment(Hills->GetRootComponent());
        StumpTrunks->SetMobility(EComponentMobility::Movable);
        StumpTrunks->SetStaticMesh(Hills->Assets->TrunkCollisionMesh.Get());
        StumpTrunks->SetCollisionProfileName(TEXT("BlockAll"));
        StumpTrunks->SetVisibility(false);StumpTrunks->SetCastShadow(false);
        StumpTrunks->SetCanEverAffectNavigation(false);
        StumpTrunks->ComponentTags.Add(TEXT("HarvestStump"));
        StumpTrunks->RegisterComponent();
    }
    TArray<FTransform> Trunks;
    Trunks.Reserve(Places.Num());
    for(const auto& Place:Places)
    {
        const double S=Place.Transform.GetScale3D().X;
        Trunks.Emplace(Place.Transform.GetRotation(),
            Place.Transform.GetLocation()+FVector(0,0,25*S),FVector(.5*S,.5*S,.5*S));
    }
    StumpTrunks->ClearInstances();
    StumpTrunks->AddInstances(Trunks,false,true,false);
}
