#include "ForestEntryReplacementIndex.h"
#include "ForestVillageRegion.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Misc/SecureHash.h"
#include "HAL/IConsoleManager.h"

namespace ForestEntryTable
{
static TAutoConsoleVariable<int32> UseIndex(TEXT("fps.Hills.BakedReplacements"),1,
    TEXT("Use the authored trail replacement table on matching live data (0 uses the original scan)."));
struct FEntry
{
    const TCHAR* Mesh;
    int32 Count;
    const TCHAR* BufferHash;
    double Pose[10];
    int32 Offset;
    int32 Removed;
};
#include "ForestEntryReplacements.inl"

struct FTreeRule { FIntPoint Cell; float X,Y; };
static_assert(sizeof(FTreeRule)==16 && sizeof(FIntPoint)==8);
static_assert(sizeof(FInstancedStaticMeshInstanceData)==16*sizeof(double));
bool Before(const FIntPoint& A,const FIntPoint& B)
{
    return A.X!=B.X ? A.X<B.X : A.Y<B.Y;
}
template<typename T>
FString Digest(const TArray<T>& Rows)
{
    return FSHA1::HashBuffer(Rows.GetData(),uint64(Rows.Num())*sizeof(T)).ToString();
}

bool SamePose(const FTransform& Transform,const double (&Pose)[10])
{
    const FQuat Q=Transform.GetRotation();
    const FVector P=Transform.GetTranslation(),S=Transform.GetScale3D();
    return Q.X==Pose[0] && Q.Y==Pose[1] && Q.Z==Pose[2] && Q.W==Pose[3] &&
        P.X==Pose[4] && P.Y==Pose[5] && P.Z==Pose[6] &&
        S.X==Pose[7] && S.Y==Pose[8] && S.Z==Pose[9];
}
}

FForestEntryReplacementIndex::FForestEntryReplacementIndex(const AForestVillageRegion& Region)
{
    using namespace ForestEntryTable;
    if(UseIndex.GetValueOnGameThread()==0)return;
    TArray<FTreeRule> Sites;
    Sites.Reserve(Region.HarvestTreeSites.Num());
    for(const auto& Item:Region.HarvestTreeSites)
        Sites.Add({Item.Key,Item.Value.X,Item.Value.Y});
    Sites.Sort([](const FTreeRule& A,const FTreeRule& B){return Before(A.Cell,B.Cell);});
    TreeRulesMatch=Digest(Sites).Equals(TreeRules,ESearchCase::IgnoreCase);
    TArray<FIntPoint> Rocks=Region.ReplacedStudyRocks.Array();
    Rocks.Sort(Before);
    RockRulesMatch=Digest(Rocks).Equals(RockRules,ESearchCase::IgnoreCase);
}

bool FForestEntryReplacementIndex::Find(const UInstancedStaticMeshComponent& Part,bool Tree,TArray<int32>& Out)
{
    using namespace ForestEntryTable;
    const UStaticMesh* Mesh=Part.GetStaticMesh();
    if(!Mesh || !(Tree?TreeRulesMatch:RockRulesMatch))return false;
    const int32 Count=Part.GetInstanceCount();
    if(Count!=Part.PerInstanceSMData.Num())return false;
    const FString MeshName=Mesh->GetName();
    FString Hash;
    for(const FEntry& Entry:Entries)
    {
        if(Count!=Entry.Count || MeshName!=Entry.Mesh || !SamePose(Part.GetComponentTransform(),Entry.Pose))continue;
        if(Hash.IsEmpty())
        {
            // The bake fingerprints the same 16 doubles per instance in serialized row order.
            // One contiguous hash covers removals, same-count reorderings and in-place edits.
            Hash=FSHA1::HashBuffer(Part.PerInstanceSMData.GetData(),
                uint64(Count)*sizeof(FInstancedStaticMeshInstanceData)).ToString();
        }
        if(!Hash.Equals(Entry.BufferHash,ESearchCase::IgnoreCase))continue;
        if(Entry.Offset<0 || Entry.Removed<0 || int64(Entry.Offset)+Entry.Removed>UE_ARRAY_COUNT(Indices))return false;
        int32 Previous=Count;
        for(int32 I=0;I<Entry.Removed;++I)
        {
            const int32 Id=Indices[Entry.Offset+I];
            if(Id<0 || Id>=Previous)return false;
            Previous=Id;
        }
        if(Entry.Removed)Out.Append(Indices+Entry.Offset,Entry.Removed);
        return true;
    }
    return false;
}
