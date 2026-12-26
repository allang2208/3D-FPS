#include "ColdSteelWorldInteraction.h"
#include "../Monsters/ChestSerpentElite.h"
#include "Components/StaticMeshComponent.h"
#include "../Building/ApartmentDeviceControl.h"
#include "Engine/World.h"
#include "Engine/GameInstance.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/Pawn.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Building/VoxelBuildPrefabActor.h"
#include "../Building/VoxelBuildWorld.h"
#include "../Building/SmeltingSystem.h"
#include "../Building/ColdSteelDoorInteraction.h"
#include "../Building/ColdSteelDoor.h"
#include "../Movement/FPSDoorPushComponent.h"
#include "../Building/ColdSteelWindow.h"
#include "../Building/ColdSteelContactDoor.h"
#include "../Building/ColdSteelKeyDoor.h"
#include "../Building/ColdSteelDragDoor.h"
#include "../FPSGAMECharacter.h"
#include "../Building/ColdSteelFountain.h"
#include "../Survival/FPSSurvivalComponent.h"
#include "../Items/FPSPotionUseComponent.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "ColdSteelStatusModel.h"
#include "../Building/ColdSteelCampfire.h"
#include "../NPC/VillageTavernChef.h"
#include "Kismet/GameplayStatics.h"
#include "ColdSteelWarehouseChest.h"
#include "ColdSteelSceneContainer.h"
#include "ColdSteelPickup.h"
#include "../Weapons/Bow/BowArrow.h"
#include "ColdSteelDungeonLoot.h"
#include "../Dungeons/DungeonRunSubsystem.h"
#include "../Dungeons/DungeonRandomEventNode.h"
#include "../Dungeons/MineCavernBoleteCluster.h"
#include "../Production/ProductionResource.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "../FPSGAMEPlayerController.h"
#include "ColdSteelHUDWidget.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "Animation/AnimSequence.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonSerializer.h"
#include "TimerManager.h"

namespace
{
    const FName TreasureOpeningTag(TEXT("DungeonTreasure.Opening"));
    const FName TreasureOpenedTag(TEXT("DungeonTreasure.Opened"));
}
void ColdSteelWorldInteraction::GetReachViewPoint(const APlayerController* PC,FVector& Eye,FRotator& View)
{
    PC->GetPlayerViewPoint(Eye,View);
    if(const APawn* Pawn=PC->GetPawn())
        if(const auto* Body=Pawn->FindComponentByClass<UFPSPlayerBodyComponent>()) Body->ApplyInteractionView(Eye,View);
}
AActor* ColdSteelWorldInteraction::TraceTarget(const APlayerController* PC,float Reach)
{
    if(!IsValid(PC)||!PC->GetPawn()||PC->bShowMouseCursor)return nullptr;
    FVector Eye;FRotator View;GetReachViewPoint(PC,Eye,View);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ColdSteelUse),false,PC->GetPawn());
    TArray<FHitResult> Hits;
    // Includes arrow overlap shapes up to the first blocking surface. Arrows
    // stay nonblocking to combat traces; walls still limit interaction reach.
    PC->GetWorld()->LineTraceMultiByChannel(Hits,Eye,Eye+View.Vector()*Reach,ECC_Visibility,Query);
    for (const FHitResult& Hit : Hits)
    {
        if(const auto* Serpent=Cast<AChestSerpentElite>(Hit.GetActor());Serpent&&Serpent->IsDisguised()
            && Hit.GetComponent()==Serpent->DisguiseChest.Get())return Hit.GetActor();
        if (const auto* Arrow = Cast<ABowArrow>(Hit.GetActor()); Arrow && Arrow->CanRecover())
            return Hit.GetActor();
        if (Hit.bBlockingHit)
        {
            AActor* Target=Hit.GetActor();
            // 客户端只放行服务器权威的原生门族（E 走 pawn 上的 DoorPush RPC 枢纽）；
            // 直接用同一个 IsNativeDoor 口径，避免新增门子类时这条白名单漏项。
            return PC->GetNetMode()!=NM_Client||UFPSDoorPushComponent::IsNativeDoor(Target)
                ||Cast<AColdSteelCampfire>(Target)||Cast<AColdSteelFountain>(Target)||Cast<AColdSteelPickup>(Target)
                ||Cast<AColdSteelWarehouseChest>(Target)||Cast<AColdSteelSceneContainer>(Target)||Cast<ADungeonRandomEventNode>(Target)||Cast<AMineCavernBoleteCluster>(Target)||IsTreasureChest(Target)||IsExpeditionAltar(Target)
                ||Cast<AVoxelBuildPrefabActor>(Target)||Cast<AApartmentDeviceControl>(Target)||Cast<AVillageTavernChef>(Target)
                ||(UDungeonRunSubsystem::Get(PC->GetWorld())&&UDungeonRunSubsystem::Get(PC->GetWorld())->IsShrine(Target))?Target:nullptr;
        }
    }
    FHitResult EventHit;
    if(PC->GetWorld()->LineTraceSingleByChannel(EventHit,Eye,Eye+View.Vector()*ADungeonRandomEventNode::EventInteractReachCm,ECC_Visibility,Query)
        && Cast<ADungeonRandomEventNode>(EventHit.GetActor()))
    {
        return EventHit.GetActor();
    }
    // Low-profile wild cavern mushroom clusters (2.9 m reach): allow crisp targeting when looking down beside rocks/stalagmites.
    FHitResult BoleteHit;
    if(PC->GetWorld()->LineTraceSingleByChannel(BoleteHit,Eye,Eye+View.Vector()*AMineCavernBoleteCluster::InteractReachCm,ECC_Visibility,Query))
    {
        if(auto* Bolete=Cast<AMineCavernBoleteCluster>(BoleteHit.GetActor()); Bolete && Bolete->CanHarvest())
        {
            return Bolete;
        }
    }
    return nullptr;
}
bool ColdSteelWorldInteraction::IsFocused(const APawn* Pawn,const AActor* Target,float Reach)
{
    return IsValid(Pawn)&&IsValid(Target)&&Pawn->GetWorld()==Target->GetWorld()&&TraceTarget(Cast<APlayerController>(Pawn->GetController()),Reach)==Target;
}
bool ColdSteelWorldInteraction::HasPickupLineOfSight(const UWorld* World,const APawn* Pawn,const FVector& Eye,const AActor* Target,const FVector& Position)
{
    if(!World||!Pawn)return false;
    auto RayClear = [&](const FVector& Goal) -> bool
    {
        const double TotalDist=FVector::Dist(Eye,Goal);
        if(TotalDist<=14.)return true;
        FCollisionQueryParams Query(SCENE_QUERY_STAT(ColdSteelPickupLOS),false,Pawn);
        if(Target)Query.AddIgnoredActor(Target);
        TArray<FHitResult> Hits;
        World->LineTraceMultiByChannel(Hits,Eye,Goal,ECC_Visibility,Query);
        for(const FHitResult& Hit:Hits)
        {
            if(!Hit.bBlockingHit)continue;
            AActor* HitActor=Hit.GetActor();
            if(!HitActor||HitActor==Target||HitActor==Pawn)continue;
            // Stacked pickups and lodged arrows must never occlude items underneath them in a loot pile.
            if(HitActor->IsA<AColdSteelPickup>()||HitActor->IsA<ABowArrow>())continue;
            // Ignore the immediate floor/table surface resting directly beneath the item.
            if(double(Hit.Distance)>=TotalDist-12.)continue;
            return false;
        }
        return true;
    };
    return RayClear(Position+FVector(0.,0.,8.)) || RayClear(Position+FVector(0.,0.,18.));
}
bool ColdSteelWorldInteraction::CanInteractWithPickup(const APawn* Pawn,const AActor* Target,const FVector& TargetPosition)
{
    if(!IsValid(Pawn)||!IsValid(Target))return false;
    const UWorld* World=Pawn->GetWorld();
    if(!World||World!=Target->GetWorld())return false;
    const APlayerController* PC=Cast<APlayerController>(Pawn->GetController());
    if(!IsValid(PC))return false;
    if(FVector::DistSquared(Pawn->GetActorLocation(),TargetPosition)>FMath::Square(PickupMaxPawnReachCm))return false;
    FVector Eye;FRotator View;GetReachViewPoint(PC,Eye,View);
    const FVector Delta=TargetPosition-Eye;
    const double EyeDist=Delta.Size();
    if(EyeDist>PickupServerEyeReachCm)return false;
    if(EyeDist>12.)
    {
        const FVector Dir=View.Vector();
        const double Dot=FVector::DotProduct(Dir,Delta/EyeDist);
        if(Dot<FMath::Cos(FMath::DegreesToRadians(PickupServerMaxAngleDeg)))return false;
    }
    return HasPickupLineOfSight(World,Pawn,Eye,Target,TargetPosition);
}
void ColdSteelWorldInteraction::FindPickupCandidates(const APlayerController* PC,TArray<FPickupCandidate>& OutCandidates,AActor* DirectHitPickup)
{
    OutCandidates.Reset();
    if(!IsValid(PC)||!PC->GetPawn()||PC->bShowMouseCursor)return;
    const APawn* Pawn=PC->GetPawn();
    const UWorld* World=PC->GetWorld();
    if(!World||UHorseRiderComponent::IsRiding(Pawn))return;

    FVector Eye;FRotator View;GetReachViewPoint(PC,Eye,View);
    const FVector Dir=View.Vector();
    const FVector PawnPos=Pawn->GetActorLocation();
    const double MaxPawnSq=FMath::Square(PickupMaxPawnReachCm);
    const double MaxEyeSq=FMath::Square(PickupEyeReachCm);
    const double CosStd=FMath::Cos(FMath::DegreesToRadians(PickupConeHalfAngleDeg));
    const double CosClose=FMath::Cos(FMath::DegreesToRadians(PickupCloseHalfAngleDeg));
    const double CosCluster=FMath::Cos(FMath::DegreesToRadians(PickupClusterMaxAngleDeg));

    struct FPoolEntry
    {
        AActor* Actor=nullptr;
        FVector Pos=FVector::ZeroVector;
        float EyeDist=0.f;
        float AngleDeg=0.f;
        float PerpCm=0.f;
        bool bDirect=false;
        bool bInCone=false;
    };
    TArray<FPoolEntry> Nearby;

    auto ConsiderActor = [&](AActor* Actor,const FVector& Pos)
    {
        if(!IsValid(Actor))return;
        if(FVector::DistSquared(PawnPos,Pos)>MaxPawnSq)return;
        const FVector Delta=Pos-Eye;
        const double DistSq=Delta.SizeSquared();
        if(DistSq>MaxEyeSq)return;
        const double Dist=FMath::Sqrt(DistSq);
        const bool bDirect=(Actor==DirectHitPickup);
        double Dot=1.;
        double Perp=0.;
        if(Dist>1e-3)
        {
            const double Along=FVector::DotProduct(Delta,Dir);
            if(!bDirect && Along<=0.)return;
            Dot=FMath::Clamp(Along/Dist,-1.,1.);
            if(!bDirect && Dot<CosCluster)return;
            const FVector Closest=Dir*FMath::Max(0.,Along);
            Perp=(Delta-Closest).Size();
        }
        const float AngleDeg=float(FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(Dot,-1.,1.))));
        const bool bStdCone=(Dot>=CosStd && Perp<=PickupConeMaxPerpCm);
        const bool bCloseCone=(Dist<=PickupCloseReachCm && Dot>=CosClose && Perp<=PickupCloseMaxPerpCm);
        Nearby.Add({Actor,Pos,float(Dist),AngleDeg,float(Perp),bDirect,bDirect||bStdCone||bCloseCone});
    };

    for(TActorIterator<AColdSteelPickup> It(World);It;++It)
    {
        AColdSteelPickup* P=*It;
        if(P && P->IsCollectibleActor())ConsiderActor(P,P->GetActorLocation());
    }
    for(TActorIterator<ABowArrow> It(World);It;++It)
    {
        ABowArrow* A=*It;
        if(A && A->CanRecover())ConsiderActor(A,A->GetActorLocation());
    }
    if(Nearby.IsEmpty())return;

    // Phase 1: Keep all cone/direct candidates that have clear line-of-sight.
    auto MakeCandidate = [](const FPoolEntry& E) -> FPickupCandidate
    {
        FPickupCandidate C;
        C.Actor=E.Actor;
        C.Position=E.Pos;
        C.DistanceCm=E.EyeDist;
        C.AngularDeg=E.AngleDeg;
        C.RayDistCm=E.PerpCm;
        C.bDirectHit=E.bDirect;
        C.Score=E.PerpCm + E.AngleDeg*2.2f + E.EyeDist*0.08f;
        return C;
    };

    TSet<AActor*> Added;
    for(const FPoolEntry& E:Nearby)
    {
        if(!E.bInCone)continue;
        if(!HasPickupLineOfSight(World,Pawn,Eye,E.Actor,E.Pos))continue;
        OutCandidates.Add(MakeCandidate(E));
        Added.Add(E.Actor);
    }
    if(OutCandidates.IsEmpty())return;

    auto SortPredicate = [](const FPickupCandidate& A,const FPickupCandidate& B)
    {
        if(A.bDirectHit!=B.bDirectHit)return A.bDirectHit;
        if(!FMath::IsNearlyEqual(A.Score,B.Score,0.25f))return A.Score<B.Score;
        return A.Actor->GetUniqueID()<B.Actor->GetUniqueID();
    };
    OutCandidates.Sort(SortPredicate);

    // Phase 2: Pull tight pile neighbors around the primary targeted item so clustered drops
    // appear together stably in the wheel selector without flickering on small mouse movements.
    const FVector AnchorPos=OutCandidates[0].Position;
    const double ClusterSq=FMath::Square(PickupClusterRadiusCm);
    bool bAddedCluster=false;
    for(const FPoolEntry& E:Nearby)
    {
        if(Added.Contains(E.Actor))continue;
        if(FVector::DistSquared(E.Pos,AnchorPos)>ClusterSq)continue;
        if(!HasPickupLineOfSight(World,Pawn,Eye,E.Actor,E.Pos))continue;
        OutCandidates.Add(MakeCandidate(E));
        Added.Add(E.Actor);
        bAddedCluster=true;
    }
    if(bAddedCluster)OutCandidates.Sort(SortPredicate);
}
AActor* ColdSteelWorldInteraction::ResolvePrimaryPickup(const APlayerController* PC)
{
    AActor* Direct=TraceTarget(PC);
    if(Direct && !Direct->IsA<AColdSteelPickup>() && !Direct->IsA<ABowArrow>())Direct=nullptr;
    TArray<FPickupCandidate> Candidates;
    FindPickupCandidates(PC,Candidates,Direct);
    return Candidates.IsEmpty()?nullptr:Candidates[0].Actor;
}
bool ColdSteelWorldInteraction::CanReachPickup(const UWorld* World,const APawn* Pawn,const AActor* Target,const FVector& Position)
{
    if(!World||!Pawn)return false;
    const auto* Capsule=Pawn->FindComponentByClass<UCapsuleComponent>();
    const float HalfHeight=Capsule?Capsule->GetScaledCapsuleHalfHeight():88.f;
    const FVector Feet=Pawn->GetActorLocation()-FVector(0,0,HalfHeight);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(SharedAreaPickup),false,Pawn);
    if(Target)Query.AddIgnoredActor(Target);
    TArray<FHitResult> Hits;
    World->LineTraceMultiByChannel(Hits,Feet+FVector(0,0,HalfHeight*.6f),Position+FVector(0,0,10),ECC_Visibility,Query);
    for(const auto& Hit:Hits)if(Hit.GetActor()&&Hit.ImpactPoint.Z-Feet.Z>40.f)return false;
    return true;
}
AColdSteelSceneContainer* ColdSteelWorldInteraction::FocusedSceneContainer(const APlayerController* PC)
{
    if(!IsValid(PC)||!PC->GetPawn()||PC->bShowMouseCursor)return nullptr;
    if(auto* Exact=Cast<AColdSteelSceneContainer>(TraceTarget(PC)))return Exact;
    FVector Eye;FRotator View;GetReachViewPoint(PC,Eye,View);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ColdSteelContainerFocus),false,PC->GetPawn());
    FHitResult Hit;
    // A narrow aim corridor catches open shelving gaps and the immediate rim.
    // First blocking surface wins; furniture behind a wall never receives focus.
    if(!PC->GetWorld()->SweepSingleByChannel(Hit,Eye,Eye+View.Vector()*250.f,FQuat::Identity,
        ECC_Visibility,FCollisionShape::MakeSphere(18.f),Query))return nullptr;
    auto* Container=Cast<AColdSteelSceneContainer>(Hit.GetActor());
    if(Container&&FVector::Dist(PC->GetPawn()->GetActorLocation(),Container->GetActorLocation()+FVector(0,0,70))<=240.f)
        return Container;
    return nullptr;
}

AColdSteelSceneContainer* ColdSteelWorldInteraction::UpdateSceneContainerHighlight(const APlayerController* PC,bool bAllowed)
{
    // Standalone local HUD owns the single focus. No actor idle ticks or world scans.
    static TWeakObjectPtr<const APlayerController> Owner;
    static TWeakObjectPtr<AColdSteelSceneContainer> Previous;
    static double LastUpdate=-1.;
    const double Now=IsValid(PC)&&PC->GetWorld()?PC->GetWorld()->GetTimeSeconds():0.;
    if(Owner.Get()!=PC||!bAllowed||Now<LastUpdate)
    {
        if(Previous.IsValid())Previous->SetViewHighlighted(false);
        Previous.Reset();Owner=PC;LastUpdate=-1.;
    }
    if(!bAllowed)return nullptr;
    if(LastUpdate>=0.&&Now-LastUpdate<.06)return Previous.Get();
    LastUpdate=Now;
    auto* Next=FocusedSceneContainer(PC);
    if(Next!=Previous.Get())
    {
        if(Previous.IsValid())Previous->SetViewHighlighted(false);
        Previous=Next;
        if(Next)Next->SetViewHighlighted(true);
    }
    return Next;
}
bool ColdSteelWorldInteraction::IsExpeditionAltar(const AActor* Target)
{
    static const FName AltarTag(TEXT("ColdSteel.ExpeditionAltar"));
    return IsValid(Target) && Target->ActorHasTag(AltarTag);
}

bool ColdSteelWorldInteraction::IsBlessingFountain(const AActor* Target)
{
    return IsValid(Target)&&Cast<AColdSteelFountain>(Target)
        &&UGameplayStatics::GetCurrentLevelName(Target,true)==TEXT("DayNight_Lighting");
}

bool ColdSteelWorldInteraction::DrinkFromFountain(const APlayerController* PC,AActor* Target)
{
    // The existing use trace enforces cursor mode, walls and eye reach. Never use actor-centre distance:
    // the basin itself is almost ten metres wide and is approached at its rim.
    if(!IsBlessingFountain(Target)||TraceTarget(PC)!=Target)return false;
    APawn* Pawn=PC->GetPawn();
    if(!Pawn)return false;
    if(!Pawn->HasAuthority())
    {
        auto* State=Pawn->GetPlayerState<AColdSteelPlayerState>();
        return State&&State->RequestInventoryAction(EColdSteelInventoryAction::Fountain,FString(),Target);
    }
    auto* Survival=Pawn->FindComponentByClass<UFPSSurvivalComponent>();
    if(!Survival||!Survival->DrinkBlessedWater())return false;
    if(auto* Consumable=Pawn->FindComponentByClass<UFPSPotionUseComponent>())Consumable->PlayHydrationAudio();
    if(auto* Game=PC->GetGameInstance())if(auto* Profile=Game->GetSubsystem<UColdSteelStatusModel>())
    {
        // SaveNow captures the live resources and blessing before publishing the profile.
        Profile->SaveNow();
        Profile->PostNotice(TEXT("清泉赐福"),TEXT("缺水度已补满 · 12 分钟内饥饿、缺水消耗减慢 10%"),TEXT("💧"));
    }
    return true;
}

bool ColdSteelWorldInteraction::IsTreasureChest(const AActor* Target)
{
    return IsValid(Target)&&Target->ActorHasTag(TEXT("DungeonTreasureChest"));
}

bool ColdSteelWorldInteraction::IsTreasureChestActivated(const AActor* Target)
{
    return IsTreasureChest(Target)&&(Target->ActorHasTag(TreasureOpeningTag)||Target->ActorHasTag(TreasureOpenedTag));
}

FString ColdSteelWorldInteraction::TreasureChestPrompt(const AActor* Target)
{
    if(!IsTreasureChest(Target))return FString();
    if(Target->ActorHasTag(TEXT("DungeonReward.Locked")))return TEXT("最终宝箱 · 击败首领后解锁");
    if(Target->ActorHasTag(TEXT("DungeonFinalTreasure")))
    {
        if(Target->ActorHasTag(TreasureOpeningTag))return TEXT("最终宝箱 · 开启中");
        if(Target->ActorHasTag(TreasureOpenedTag))return TEXT("最终宝箱 · 打开战利品");
        return TEXT("最终宝箱 · 开启");
    }
    if(Target->ActorHasTag(TreasureOpeningTag))return TEXT("探险宝箱 · 开启中");
    if(Target->ActorHasTag(TreasureOpenedTag))return TEXT("探险宝箱 · 打开战利品");
    return TEXT("探险宝箱 · 开启");
}

bool ColdSteelWorldInteraction::IsSmeltingFurnace(const AActor* Target)
{
    // 高炉是普通静态构件（调色板 `blast_furnace`，无逻辑件）：命中 Actor 就是占位记录本身。
    // 落体件（BeginFall 后）已不在构件记录里，不再可交互——与门对 `VoxelDetached` 的免疫同一口径。
    const auto* Piece=Cast<AVoxelBuildPrefabActor>(Target);
    if(const auto* Fire=Cast<AColdSteelCampfire>(Target))return Fire->IsAvailable();
    return Piece&&(Piece->PrefabId()==VoxelSmeltingFurnaceId||Piece->PrefabId()==VoxelCastingStationId
        ||Piece->PrefabId()==FName(TEXT("campfire")))&&!Piece->IsFalling();
}

bool ColdSteelWorldInteraction::IsForgingStation(const AActor* Target)
{
    const auto* Piece=Cast<AVoxelBuildPrefabActor>(Target);
    return Piece&&Piece->PrefabId()==VoxelCastingStationId&&!Piece->IsFalling();
}

FString ColdSteelWorldInteraction::SmeltingFurnacePrompt(const AActor* Target)
{
    const auto* Piece=Cast<AVoxelBuildPrefabActor>(Target);
    if(const auto* Fire=Cast<AColdSteelCampfire>(Target))
        return TEXT("篝火 · 共享添柴 / 烧烤");
    if(!IsSmeltingFurnace(Target))return FString();
    const auto* World=Piece?Cast<AVoxelBuildWorld>(Piece->GetOwner()):nullptr;
    FIntVector Cell=Piece->AnchorCell();
    const bool bTable=Piece->PrefabId()==VoxelCastingStationId;
    if(bTable&&(!World||!World->FindCastingFurnace(Cell,Cell)))
        return TEXT("铸造台 · 在附近高炉投料后使用");
    if(World)if(const FVoxelSmeltingJob* Job=World->FindSmelting(Cell))
    {
        (void)Job;   // 任务存在性判定；状态读取走系统的 (World,Cell) 口径
        auto* Game=World->GetWorld()?World->GetWorld()->GetGameInstance():nullptr;
        auto* System=Game?Game->GetSubsystem<UColdSteelSmeltingSystem>():nullptr;
        if(Job->bCasting)
        {
            const int64 Stored=UColdSteelSmeltingSystem::CastingStored(*Job);
            if(Stored>=UColdSteelSmeltingSystem::CastingCapacity)return TEXT("成品架已满 · 领取后继续冶炼");
            return FString::Printf(TEXT("%s · 成品 %lld / 60 · 打开队列"),bTable?TEXT("铸造台"):TEXT("冶炼高炉"),Stored);
        }
        if(System&&System->IsDone(World,Cell))return TEXT("冶炼高炉 · 取出矿锭");
        if(System&&System->IsBurning(World,Cell))return TEXT("冶炼高炉 · 冶炼中");
        return TEXT("冶炼高炉 · 等待燃料");   // 停炉：有任务、未烧完、火已熄
    }
    return TEXT("冶炼高炉 · 打开冶炼面板");
}

bool ColdSteelWorldInteraction::IsAlchemyBench(const AActor* Target)
{
    const auto* Piece=Cast<AVoxelBuildPrefabActor>(Target);
    return Piece&&Piece->PrefabId()==FName(TEXT("potion_workbench"))&&!Piece->IsFalling();
}

bool ColdSteelWorldInteraction::IsWoodworkingBench(const AActor* Target)
{
    const auto* Piece=Cast<AVoxelBuildPrefabActor>(Target);
    return Piece&&Piece->PrefabId()==VoxelWoodworkingBenchId&&!Piece->IsFalling();
}

bool ColdSteelWorldInteraction::IsCookingBench(const AActor* Target)
{
    const auto* Piece=Cast<AVoxelBuildPrefabActor>(Target);
    return Piece&&Piece->PrefabId()==VoxelCookingBenchId&&!Piece->IsFalling();
}

bool ColdSteelWorldInteraction::IsWorkbench(const AActor* Target)
{
    // 工作台与高炉同一口径：普通静态构件（调色板 `workbench_table`，无逻辑件），
    // 命中 Actor 就是占位记录本身；落体件不再可交互。
    const auto* Piece=Cast<AVoxelBuildPrefabActor>(Target);
    return Piece&&(Piece->PrefabId()==VoxelWorkbenchId||Piece->PrefabId()==VoxelGunWorkbenchId||Piece->PrefabId()==VoxelIncineratorId)&&!Piece->IsFalling();
}

FString ColdSteelWorldInteraction::WorkbenchPrompt(const AActor* Target)
{
    if(!IsWorkbench(Target))return FString();
    const auto* Piece=Cast<AVoxelBuildPrefabActor>(Target);
    if(Piece->PrefabId()==VoxelIncineratorId)return TEXT("焚化炉 · 打开销毁面板");
    return Piece->PrefabId()==VoxelGunWorkbenchId?TEXT("枪械工作台 · 打开拼装界面"):TEXT("工作台 · 打开制作面板");
}

namespace
{
    /** 已开启宝箱的战利品面板：与仓库宝箱同款 UI，绑定 DungeonChest.<领取键> 容器（一页）。
     *  开启动画结束与重复按 E 两条路共用；无运行上下文时静默不打开。 */
    void OpenChestLootPanel(const APlayerController* PC,AActor* Chest)
    {
        const auto* Impl=Cast<AFPSGAMEPlayerController>(PC);
        auto* HUD=Impl?Impl->GetColdSteelHUD():nullptr;
        if(!HUD||!Chest)return;
        const FString Key=FColdSteelDungeonLoot::ChestStorageKey(Chest);
        if(Key.IsEmpty())return;
        HUD->OpenChestLootStorage(Chest,Key,1,TEXT("宝箱战利品"));
    }
}

bool ColdSteelWorldInteraction::OpenTreasureChest(const APlayerController* PC,AActor* Target)
{
    // TraceTarget also enforces standalone mode, cursor state, occlusion and 2.5 m eye reach.
    if(!IsTreasureChest(Target)||TraceTarget(PC)!=Target)return false;
    if(PC->GetNetMode()!=NM_Standalone)
    {
        auto* PS=PC->GetPlayerState<AColdSteelPlayerState>();
        return PS&&PS->RequestInventoryAction(EColdSteelInventoryAction::ContainerOpen,FString(),Target);
    }
    if(Target->ActorHasTag(TreasureOpeningTag))return false;
    if(Target->ActorHasTag(TreasureOpenedTag)){OpenChestLootPanel(PC,Target);return true;} // 重复按 E＝重开面板
    if(Target->ActorHasTag(TEXT("DungeonReward.Locked")))return false;
    auto* Mesh=Target->FindComponentByClass<USkeletalMeshComponent>();
    if(!Mesh||!Mesh->GetSkeletalMeshAsset())return false;
    FString JSON,Path;
    TSharedPtr<FJsonObject> Config;
    if(!FFileHelper::LoadFileToString(JSON,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/treasure_chest_assets.json")))
        ||!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(JSON),Config)||!Config.IsValid()
        ||!Config->TryGetStringField(TEXT("opening"),Path))return false;
    auto* Clip=LoadObject<UAnimSequence>(nullptr,*Path);
    if(!Clip||Clip->GetPlayLength()<=0.f)
    {
        UE_LOG(LogTemp,Warning,TEXT("TreasureChest: opening clip unavailable: %s"),*Path);
        return false;
    }

    Target->Tags.AddUnique(TreasureOpeningTag);
    Mesh->SetMobility(EComponentMobility::Movable);
    Mesh->ComponentTags.Remove(TEXT("DungeonClosedPoseFrozen"));
    Mesh->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Mesh->bEnableUpdateRateOptimizations=false;
    Mesh->SetComponentTickEnabled(true);
    Mesh->PlayAnimation(Clip,false);
    Mesh->SetPlayRate(1.f);
    Mesh->SetPosition(0.f,false);
    Mesh->TickAnimation(0.f,false);
    Mesh->RefreshBoneTransforms();

    const float Duration=Clip->GetPlayLength();
    const TWeakObjectPtr<USkeletalMeshComponent> WeakMesh=Mesh;
    TWeakObjectPtr<const APlayerController> WeakPC=PC;
    FTimerHandle FinishTimer;
    Target->GetWorldTimerManager().SetTimer(FinishTimer,FTimerDelegate::CreateWeakLambda(Target,[Target,WeakMesh,WeakPC,Duration]()
    {
        if(auto* ChestMesh=WeakMesh.Get())
        {
            // Evaluate the last frame before freezing; looking away must not leave a half-open lid.
            ChestMesh->SetPosition(Duration,false);
            ChestMesh->SetPlayRate(0.f);
            ChestMesh->TickAnimation(0.f,false);
            ChestMesh->RefreshBoneTransforms();
            ChestMesh->SetComponentTickEnabled(false);
            ChestMesh->ComponentTags.AddUnique(TEXT("DungeonOpenPoseFrozen"));
        }
        Target->Tags.Remove(TreasureOpeningTag);
        Target->Tags.AddUnique(TreasureOpenedTag);
        // 2026-10-02 仓库式取物：roll 写进宝箱容器（不直接发放、不播报），成功后弹出仓库同款面板。
        FString StorageKey;
        if(!FColdSteelDungeonLoot::StoreFromChest(Target,StorageKey))
            Target->Tags.Remove(TreasureOpenedTag); // 写入失败＝未领取，保持可重试
        else if(!StorageKey.IsEmpty())
            OpenChestLootPanel(WeakPC.Get(),Target);
    }),Duration,false);
    return true;
}

ColdSteelWorldInteraction::FInteractionHint ColdSteelWorldInteraction::ResolveInteractionHint(const AActor* Target,APawn* Viewer,EHighGateUse GateUse)
{
    // 准星统一小浮窗的唯一文案来源（2026-09-24 用户指令：一切 E 交互走小浮窗，模型上方不再挂名牌）。
    // 分派顺序与 PlayerController 的 E 键处理一致：先特异后泛化；空文本＝不显示浮窗。
    FInteractionHint Hint;
    if(!IsValid(Target))return Hint;
    if(const auto* Control=Cast<AApartmentDeviceControl>(Target)){Hint.Text=Control->GetPrompt();return Hint;}
    if(IsExpeditionAltar(Target)){Hint.Text=TEXT("祭坛 · 打开出征面板");return Hint;}
    if(IsBlessingFountain(Target)){Hint.Text=TEXT("喷泉 · 补满水分并获得 12 分钟赐福");return Hint;}
    if(const auto* Run=UDungeonRunSubsystem::Get(Target->GetWorld());Run&&Run->IsShrine(Target))
    {Hint.Text=Run->ShrinePrompt();Hint.bAction=Run->CanClaimShrine();return Hint;}
    if(const auto* EventNode=Cast<ADungeonRandomEventNode>(Target))
    {
        const APlayerController* ViewerPC = Viewer ? Cast<APlayerController>(Viewer->GetController()) : nullptr;
        const bool bCanAct = EventNode->CanInteract(ViewerPC);
        Hint.Title = EventNode->GetDisplayName();
        Hint.Text = EventNode->GetInteractVerb(bCanAct);
        if (bCanAct) Hint.ActionMeta = TEXT("随机事件");
        Hint.bAction = bCanAct;
        return Hint;
    }
    if(const auto* Serpent=Cast<AChestSerpentElite>(Target); Serpent && Serpent->IsDisguised())
    {
        Hint.Title=TEXT("宝箱");
        Hint.Text=TEXT("开启");
        Hint.bAction=true;
        return Hint;
    }
    if(const auto* Cluster=Cast<AMineCavernBoleteCluster>(Target))
    {
        const bool bCanAct = Cluster->CanHarvest();
        Hint.Title = Cluster->GetClusterTitle();
        Hint.Text = bCanAct ? Cluster->GetHarvestActionText() : FString();
        Hint.ActionMeta = bCanAct ? Cluster->GetHarvestActionMeta() : FString();
        Hint.bAction = bCanAct;
        return Hint;
    }
    if(IsTreasureChest(Target))
    {
        Hint.Text=TreasureChestPrompt(Target);
        // 已开启的宝箱保持可交互：E 重开战利品面板（2026-10-02 仓库式取物）。
        Hint.bAction=!Target->ActorHasTag(TreasureOpeningTag)&&!Target->ActorHasTag(FName(TEXT("DungeonReward.Locked")));
        return Hint;
    }
    if(const auto* Container=Cast<AColdSteelSceneContainer>(Target))
    {Hint.Text=Container->GetPromptLabel();Hint.bAction=!Container->IsOpening();return Hint;}
    if(const auto* Chest=Cast<AColdSteelWarehouseChest>(Target)){Hint.Text=Chest->GetPromptLabel();return Hint;}
    if(const auto* Pickup=Cast<AColdSteelPickup>(Target)){Hint.Text=Pickup->GetPromptText();return Hint;}
    if(const auto* Arrow=Cast<ABowArrow>(Target)){Hint.Text=Arrow->RecoveryPrompt();Hint.bAction=Arrow->CanRecover();return Hint;}
    if(IsForgingStation(Target)){Hint.Text=TEXT("铸造台 · 锻造 / 冶炼领锭");return Hint;}
    if(Cast<AColdSteelCampfire>(Target))
    {Hint.Text=SmeltingFurnacePrompt(Target);Hint.bAction=CastChecked<AColdSteelCampfire>(Target)->IsAvailable();return Hint;}
    if(IsSmeltingFurnace(Target)){Hint.Text=SmeltingFurnacePrompt(Target);return Hint;}
    if(IsAlchemyBench(Target)){Hint.Text=TEXT("药水工作台 · 魔法药水炼制");return Hint;}
    if(IsWoodworkingBench(Target)){Hint.Text=TEXT("木工工作台 · 打开加工界面");return Hint;}
    if(IsCookingBench(Target)){Hint.Text=TEXT("厨台 · 进入烹饪界面");return Hint;}
    if(Cast<AVillageTavernChef>(Target)){Hint.Text=TEXT("与主厨巴纳比交谈");return Hint;}
    if(IsWorkbench(Target)){Hint.Text=WorkbenchPrompt(Target);return Hint;}
    if(UColdSteelDoorInteraction::IsDoor(Target))
    {
        // 按门种给提示：锁况/拖拽/铁门的语义不同，其余原生门与包门统一“开／关”。
        if(const auto* KeyDoor=Cast<AColdSteelKeyDoor>(Target))
        {
            bool bHasKey=false;
            if(KeyDoor->IsLocked())
                if(const auto* PC=Target->GetWorld()?Target->GetWorld()->GetFirstPlayerController():nullptr)
                    if(const auto* Player=Cast<AFPSGAMECharacter>(PC->GetPawn()))
                        bHasKey=Player->HasDoorKey(KeyDoor->GetKeyId());
            Hint.Text=KeyDoor->IsLocked()?(bHasKey?TEXT("键门 · 用钥匙解锁"):TEXT("键门 · 上锁（需要钥匙）")):TEXT("键门 · 开／关");
            return Hint;
        }
        if(Target->IsA<AColdSteelDragDoor>()){Hint.Text=TEXT("拖拽门 · 按住拖动，松手停住");return Hint;}
        if(Target->IsA<AColdSteelContactDoor>()){Hint.Text=TEXT("铁门 · 直接撞开");return Hint;}
        Hint.Text=TEXT("门 · 开／关");return Hint;
    }
    return Hint;
}

ColdSteelWorldInteraction::FOreFocusTarget ColdSteelWorldInteraction::TraceFocusedOreVein(const APlayerController* PC, float Reach)
{
    FOreFocusTarget Out;
    if (!IsValid(PC) || !PC->GetPawn() || PC->bShowMouseCursor) return Out;
    UWorld* World = PC->GetWorld();
    if (!World) return Out;
    FVector Eye;
    FRotator View;
    GetReachViewPoint(PC, Eye, View);
    const FVector End = Eye + View.Vector() * FMath::Max(120.f, Reach);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ColdSteelOreFocusTrace), true, PC->GetPawn());
    Query.bReturnFaceIndex = false;
    FHitResult Hit;
    if (!World->LineTraceSingleByChannel(Hit, Eye, End, ECC_Visibility, Query)) return Out;
    if (!Hit.GetActor() || !Hit.GetComponent()) return Out;

    FProductionResource Resource;
    FString Reason;
    if (!FProductionResource::ResolveHit(World, Hit, Resource, Reason)) return Out;
    if (Resource.Layer != 1 || Resource.RequiredTool != TEXT("pickaxe")) return Out;

    Out.Actor = Hit.GetActor();
    Out.DisplayName = Resource.Name.IsEmpty() ? TEXT("矿脉") : Resource.Name;
    if (const auto* ISM = Cast<UInstancedStaticMeshComponent>(Hit.GetComponent()))
    {
        FTransform InstanceTf;
        if (ISM->GetStaticMesh() && ISM->GetInstanceTransform(Hit.Item, InstanceTf, true))
        {
            Out.InstanceMesh = ISM->GetStaticMesh();
            Out.InstanceTransform = InstanceTf;
            return Out;
        }
        return {};
    }
    if (auto* SMC = Cast<UStaticMeshComponent>(Hit.GetComponent()))
    {
        Out.Component = SMC;
        return Out;
    }
    return {};
}
