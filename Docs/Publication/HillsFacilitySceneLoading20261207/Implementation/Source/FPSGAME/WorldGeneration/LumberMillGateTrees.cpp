#include "LumberMillOperationsSubsystem.h"
#include "ForestVillageRegion.h"
#include "TemperateHillsWorld.h"
#include "../Tasks/LumberMillQuestTypes.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "InstancedStaticMeshDelegates.h"
#include "Hash/xxhash.h"
#include "PCGVolume.h"

namespace LumberTreeScan
{
    bool IsStandingTreeMesh(const UStaticMesh* SM)
    {
        if (!SM) return false;
        const FString Name = SM->GetName();
        if (Name.Contains(TEXT("Stump")) || Name.Contains(TEXT("Log")) || Name.Contains(TEXT("Branch")) ||
            Name.Contains(TEXT("Grass")) || Name.Contains(TEXT("Plant")) || Name.Contains(TEXT("Weed")))
        {
            return false;
        }
        return Name.Contains(TEXT("Hornbeam")) || Name.Contains(TEXT("Hazel")) ||
               Name.Contains(TEXT("Beech")) || Name.Contains(TEXT("Poplar")) || Name.Contains(TEXT("Tree"));
    }

    bool IsInsideCompoundFence(double LocalX, double LocalY)
    {
        return (FMath::Abs(LocalX) < 1620.0 && LocalY > -1260.0 && LocalY < 1300.0);
    }
}

namespace
{
struct FGateTreeRef
{
    TWeakObjectPtr<UInstancedStaticMeshComponent> Component;
    int32 Index;
    bool ReadStanding(FTransform& Out) const
    {
        const auto* Part=Component.Get();
        return Part && Part->IsRegistered() && Part->IsVisible() && LumberTreeScan::IsStandingTreeMesh(Part->GetStaticMesh()) &&
            Part->GetInstanceTransform(Index,Out,true) && Out.GetScale3D().GetMin()>=.55;
    }
    bool Near(const FVector& Target) const
    {
        FTransform Out;
        return ReadStanding(Out) && FVector::DistSquared2D(Out.GetLocation(),Target)<=FMath::Square(90.);
    }
};
}

// Owned by this world's authority subsystem and created on first actual work assignment.
class FLumberGateTrees
{
public:
    explicit FLumberGateTrees(UWorld& InWorld):World(&InWorld)
    {
        Added=FWorldDelegates::LevelAddedToWorld.AddRaw(this,&FLumberGateTrees::LevelsChanged);
        Removed=FWorldDelegates::LevelRemovedFromWorld.AddRaw(this,&FLumberGateTrees::LevelsChanged);
        Spawned=InWorld.AddOnActorSpawnedHandler(FOnActorSpawned::FDelegate::CreateRaw(this,&FLumberGateTrees::ActorAdded));
        Changed=FInstancedStaticMeshDelegates::OnInstanceIndexUpdated.AddRaw(this,&FLumberGateTrees::IndicesChanged);
    }
    ~FLumberGateTrees()
    {
        FWorldDelegates::LevelAddedToWorld.Remove(Added);
        FWorldDelegates::LevelRemovedFromWorld.Remove(Removed);
        FInstancedStaticMeshDelegates::OnInstanceIndexUpdated.Remove(Changed);
        if(auto* W=World.Get())W->RemoveOnActorSpawnedHandler(Spawned);
    }

    void Gather(const FBox2D& Area,TArray<FGateTreeRef>& Out)
    {
        Out.Reset();
        if(SourcesDirty)
        {
            Sources.Reset();
            if(auto* W=World.Get())
            {
                for(TActorIterator<APCGVolume> It(W);It;++It)Sources.Emplace(*It);
                for(TActorIterator<AForestVillageRegion> It(W);It;++It)Sources.Emplace(*It);
            }
            SourcesDirty=false;
        }
        for(const auto& Source:Sources)
        {
            auto* Actor=Source.Get();
            if(!Actor)continue;
            for(auto* Part:TInlineComponentArray<UInstancedStaticMeshComponent*>(Actor))
            {
                if(!IsValid(Part) || !Part->IsRegistered() || !Part->IsVisible() ||
                    !LumberTreeScan::IsStandingTreeMesh(Part->GetStaticMesh()))continue;
                GatherComponent(*Part,Area,Out);
            }
        }
    }
    void GatherNorth()
    {
        Gather(NorthArea(),North);
        NorthParts.Reset();
        for(const auto& Ref:North)NorthParts.Add(Ref.Component);
    }
    void Remember(const FGateTreeRef& Ref)
    {
        North.Add(Ref);NorthParts.Add(Ref.Component);
    }
    TArray<FGateTreeRef> North;

private:
    struct FLocalIds
    {
        int32 Count=INDEX_NONE;
        uint64 BufferHash=0;
        FTransform Pose=FTransform::Identity;
        TArray<int32> Ids;
    };
    static FBox2D NorthArea()
    {
        const FVector P=LumberMillQuest::CompoundOrigin;
        // Exact site bounds plus the 90 cm live verification tolerance.
        return FBox2D(FVector2D(P.X-1990.,P.Y+1230.),FVector2D(P.X+1990.,P.Y+3190.));
    }
    void GatherComponent(UInstancedStaticMeshComponent& Part,const FBox2D& Area,TArray<FGateTreeRef>& Out)
    {
        auto* Hism=Cast<UHierarchicalInstancedStaticMeshComponent>(&Part);
        const int32 Count=Part.GetInstanceCount();
        if(!Count)return;
        // A tree bound containing its pivot can be queried conservatively with the original XY search.
        // Keep an exact origin fallback for offset pivots, plain ISMs and unfinished cluster trees.
        if(Hism && Hism->IsTreeFullyBuilt() && !Hism->IsAsyncBuilding() && Hism->NumBuiltInstances==Count && Hism->NumBuiltRenderInstances==Count &&
            Part.GetStaticMesh()->GetBounds().GetBox().IsInsideOrOn(FVector::ZeroVector))
        {
            const FBox Bounds=Part.Bounds.GetBox();
            if(!Area.Intersect(FBox2D(FVector2D(Bounds.Min),FVector2D(Bounds.Max))))return;
            const FBox Query(FVector(Area.Min,Bounds.Min.Z-1.),FVector(Area.Max,Bounds.Max.Z+1.));
            auto Indices=Hism->GetInstancesOverlappingBox(Query,true);
            Indices.Sort(); // Preserve authored instance order for equal-distance candidates.
            for(int32 Id:Indices)Out.Add({&Part,Id});
            return;
        }
        const auto& ToWorld=Part.GetComponentTransform();
        const FBox2D NorthBox=NorthArea();
        if(NorthBox.IsInsideOrOn(Area.Min) && NorthBox.IsInsideOrOn(Area.Max))
        {
            // A plain ISM has no spatial tree. Index its gate pivots once and
            // catch in-place transforms as well as engine index notifications.
            auto& Cached=LocalIds.FindOrAdd(&Part);
            const auto& Rows=Part.PerInstanceSMData;
            const uint64 Hash=FXxHash64::HashBuffer(Rows.GetData(),uint64(Rows.Num())*sizeof(FInstancedStaticMeshInstanceData)).Hash;
            if(Cached.Count!=Rows.Num() || Cached.BufferHash!=Hash || !Cached.Pose.Equals(ToWorld,0.))
            {
                Cached.Ids.Reset();
                for(int32 Id=0;Id<Rows.Num();++Id)
                    if(NorthBox.IsInsideOrOn(FVector2D(ToWorld.TransformPosition(Rows[Id].Transform.GetOrigin()))))Cached.Ids.Add(Id);
                Cached.Count=Rows.Num();Cached.BufferHash=Hash;Cached.Pose=ToWorld;
            }
            for(int32 Id:Cached.Ids)Out.Add({&Part,Id});
            return;
        }
        for(int32 Id=0;Id<Part.PerInstanceSMData.Num();++Id)
        {
            const FVector P=ToWorld.TransformPosition(Part.PerInstanceSMData[Id].Transform.GetOrigin());
            if(Area.IsInsideOrOn(FVector2D(P)))Out.Add({&Part,Id});
        }
    }
    void LevelsChanged(ULevel*,UWorld* W)
    {
        if(W==World.Get()){SourcesDirty=true;North.Reset();NorthParts.Reset();LocalIds.Reset();}
    }
    void ActorAdded(AActor* Actor)
    {
        if(Actor && (Actor->IsA<APCGVolume>() || Actor->IsA<AForestVillageRegion>()))SourcesDirty=true;
    }
    void IndicesChanged(UInstancedStaticMeshComponent* Part,TArrayView<const FInstancedStaticMeshDelegates::FInstanceIndexUpdateData>)
    {
        if(!Part)return;
        LocalIds.Remove(Part);
        if(!NorthParts.Remove(Part))return;
        North.RemoveAll([Part](const FGateTreeRef& Ref){return !Ref.Component.IsValid() || Ref.Component.Get()==Part;});
    }
    TWeakObjectPtr<UWorld> World;
    TArray<TWeakObjectPtr<AActor>> Sources;
    TSet<TWeakObjectPtr<UInstancedStaticMeshComponent>> NorthParts;
    TMap<TWeakObjectPtr<UInstancedStaticMeshComponent>,FLocalIds> LocalIds;
    FDelegateHandle Added,Removed,Spawned,Changed;
    bool SourcesDirty=true;
};

bool ULumberMillOperationsSubsystem::FindNearbyStandingTree(FVector& OutTreePos, float& OutTrunkRadius)
{
    UWorld* World = GetWorld();
    if (!World) return false;

    struct FTreeCand
    {
        FVector Pos;
        float Radius;
        double ScoreDist;
    };
    TArray<FTreeCand> Candidates;

    const FVector Origin = LumberMillQuest::CompoundOrigin;
    const FVector GateOuter = MillLocalToWorld(0.0, 1560.0, 0.0);

    if(!GateTrees)GateTrees=MakeShared<FLumberGateTrees>(*World);
    GateTrees->GatherNorth();
    for(const FGateTreeRef& Ref:GateTrees->North)
    {
        FTransform Tf;
        if(!Ref.ReadStanding(Tf))continue;
        const FVector Scale=Tf.GetScale3D();
        const FVector Pos=Tf.GetLocation();
        const double LX=Pos.X-Origin.X,LY=Pos.Y-Origin.Y;
        if(LumberTreeScan::IsInsideCompoundFence(LX,LY) || LY<1320. || LY>3100. || FMath::Abs(LX)>1900.)continue;
        const double GroundZ=Hills.IsValid()?Hills->Height(Pos.X,Pos.Y):Pos.Z;
        if(FMath::Abs(GroundZ-Origin.Z)>380.)continue;
        const double DistFromGate=FVector::Dist2D(Pos,GateOuter);
        if(DistFromGate<260. || DistFromGate>2400.)continue;
        Candidates.Add({FVector(Pos.X,Pos.Y,GroundZ),FMath::Clamp(float(24.*Scale.X),18.f,44.f),DistFromGate});
    }

    if (Candidates.IsEmpty()) return false;

    Candidates.Sort([](const FTreeCand& A, const FTreeCand& B) { return A.ScoreDist < B.ScoreDist; });
    const int32 PoolCount = FMath::Min(Candidates.Num(), 4);
    const FTreeCand& Pick = Candidates[NextTreePickIndex % PoolCount];

    OutTreePos = Pick.Pos;
    OutTrunkRadius = Pick.Radius;

    // Refine exact trunk bark radius with a horizontal world-static trace at chest height (+105 cm) if tree has collision!
    FVector Approach = (Pick.Pos - GateOuter);
    Approach.Z = 0.0;
    Approach = Approach.GetSafeNormal();
    if (!Approach.IsNearlyZero())
    {
        FHitResult Hit;
        FCollisionQueryParams QueryParams(SCENE_QUERY_STAT(LumberTreeProbe), false);
        const FVector TraceStart = Pick.Pos - Approach * 150.0 + FVector(0.0, 0.0, 105.0);
        const FVector TraceEnd = Pick.Pos + Approach * 20.0 + FVector(0.0, 0.0, 105.0);
        if (World->LineTraceSingleByChannel(Hit, TraceStart, TraceEnd, ECC_WorldStatic, QueryParams))
        {
            const float MeasuredR = FVector::Dist2D(Hit.ImpactPoint, Pick.Pos);
            if (MeasuredR >= 12.f && MeasuredR <= 60.f)
            {
                OutTrunkRadius = MeasuredR;
            }
        }
    }
    return true;
}

bool ULumberMillOperationsSubsystem::VerifyStandingTreeNearby(const FVector& WorkerPos,const FVector& ExpectedTreePos)
{
    auto* W=GetWorld();
    if(!W || FVector::DistSquared2D(WorkerPos,ExpectedTreePos)>FMath::Square(175.))return false;
    if(!GateTrees)GateTrees=MakeShared<FLumberGateTrees>(*W);
    auto Matches=[&](const FGateTreeRef& Ref){return Ref.Near(ExpectedTreePos);};
    if(GateTrees->North.ContainsByPredicate(Matches))return true;
    // Removal, regrowth, reordering, or a component replaced since the worker chose its target.
    const FVector2D XY(ExpectedTreePos),Radius(90.,90.);
    TArray<FGateTreeRef> Nearby;
    GateTrees->Gather(FBox2D(XY-Radius,XY+Radius),Nearby);
    if(const FGateTreeRef* Found=Nearby.FindByPredicate(Matches))
    {
        GateTrees->Remember(*Found);
        return true;
    }
    return false;
}
