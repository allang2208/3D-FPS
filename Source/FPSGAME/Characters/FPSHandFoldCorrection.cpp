#include "FPSHandFoldCorrection.h"
#include "FPSArmSurfaceSolve.h"
#include "Animation/MorphTarget.h"
#include "Async/Async.h"
#include "Components/ExternalMorphSet.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "HAL/IConsoleManager.h"
#include "Misc/FileHelper.h"
#include "Misc/SecureHash.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "RenderingThread.h"
#include "Serialization/MemoryReader.h"
#if WITH_EDITOR
#include "HAL/FileManager.h"
#include "Misc/CoreDelegates.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#endif

namespace
{
using namespace ArmFold;
#if WITH_EDITOR
#include "FPSHandSurfaceMetrics.inl"
#endif
constexpr int32 HandSetID=0x4A430A01;
TAutoConsoleVariable<int32> CVarFoldGuard(TEXT("fps.Arms.FoldGuard"),1,
    TEXT("Local first-person LOD0 only: correct residual folds after all animation layers."));
struct FChannel
{
    FName Name;
    bool bJoint=false;
    TArray<Link> Changes;
};
struct FSlice {int32 Slot,First,Size,Skin;};
struct FGuardInput
{
    int32 VertexCount=0;
    TArray<FSlice> Sections;
    TArray<FString> JointNames;
    Topology Surface;
    TArray<Joint> Influences;
    TArray<int32> Ends;
    TArray<FChannel> Channels;
    TArray<FIntPoint> RenderMap;
    template<class T>static bool ReadArray(FArchive& Ar,T& Values,int32 Max)
    {
        int32 N=0;Ar<<N;
        const int64 Size=int64(N)*sizeof(Values[0]);
        if(Ar.IsError()||N<0||N>Max||Size>Ar.TotalSize()-Ar.Tell())return false;
        if constexpr (requires {Values.SetNumUninitialized(N);})Values.SetNumUninitialized(N);
        else Values.resize(N);
        if(N>0)Ar.Serialize(&Values[0],Size);
        return !Ar.IsError();
    }
    static bool ReadString(FArchive& Ar,FString& Text)
    {
        int32 N=0;Ar<<N;
        if(N<=0||N>255||Ar.TotalSize()-Ar.Tell()<N)return false;
        ANSICHAR Str[256]={};Ar.Serialize(Str,N);Text=ANSI_TO_TCHAR(Str);return !Ar.IsError();
    }
    bool Read(const FString& File,const FString& Expected)
    {
        TArray<uint8> Bytes;
        if(!FFileHelper::LoadFileToArray(Bytes,*File,FILEREAD_Silent))return false;
        FMemoryReader In(Bytes,true);
        uint32 Format=0;In<<Format;
        FString Saved;
        if(Format!=0x31474641||!ReadString(In,Saved)||Saved!=Expected)return false;
        In<<VertexCount;
        if(VertexCount<1||!ReadArray(In,Sections,4096))return false;
        int32 Count=0;In<<Count;
        if(Count<=0||Count>512)return false;
        for(int I=0;I<Count;++I)if(!ReadString(In,JointNames.AddDefaulted_GetRef()))return false;
        auto& T=Surface;
        In<<T.groups<<T.outputs;
        if(T.groups<1||T.groups>40000||T.outputs<1||T.outputs>T.groups)return false;
        if(!ReadArray(In,T.rest,50000)||!ReadArray(In,T.weld,50000)||!ReadArray(In,T.tri,60000)
            ||!ReadArray(In,Influences,600000)||!ReadArray(In,Ends,50000)||!ReadArray(In,RenderMap,50000))return false;
        int N=int(T.rest.size());
        if(N<1||N!=int(T.weld.size())||Ends.Num()!=N||Ends.Last()!=Influences.Num())return false;
        for(int i=0;i<N;++i)if(T.weld[i]<0||T.weld[i]>=T.groups||Ends[i]<=(i?Ends[i-1]:0)||Ends[i]>Influences.Num())return false;
        for(const Face& A:T.tri)for(int V:A.v)if(V<0||V>=N)return false;
        for(const Joint& J:Influences)if(!JointNames.IsValidIndex(J.bone)||!(J.weight>0&&J.weight<=1.001f))return false;
        for(FIntPoint Pair:RenderMap)if(Pair.X<0||Pair.X>=T.outputs||Pair.Y<0||Pair.Y>=VertexCount)return false;
        In<<Count;
        if(Count<0||Count>1024)return false;
        for(int I=0;I<Count;++I)
        {
            auto& C=Channels.AddDefaulted_GetRef();FString Name;
            if(!ReadString(In,Name)||!ReadArray(In,C.Changes,N))return false;
            C.Name=FName(*Name);C.bJoint=Name.StartsWith(TEXT("JC_"));
            for(const auto& D:C.Changes)if(D.point<0||D.point>=N)return false;
        }
        if(In.IsError()||In.Tell()!=In.TotalSize())return false;
        T.index();return true;
    }
};
struct FDeleteOnRenderThread
{
    void operator()(FExternalMorphSet* Set)const
    {
        if(IsInRenderingThread()){Set->MorphBuffers.ReleaseResource();delete Set;}
        else
        {
            ENQUEUE_RENDER_COMMAND(ReleaseFPSArmBasis)([Set](FRHICommandListImmediate&){Set->MorphBuffers.ReleaseResource();delete Set;});
        }
    }
};
}
struct FFPSHandFoldCorrection::FState
{
    TWeakObjectPtr<USkeletalMeshComponent> Mesh;
    TWeakObjectPtr<USkeletalMesh> Asset;
    TSharedPtr<FExternalMorphSet> Bank;
    TFuture<TSharedPtr<FGuardInput>> Pending;
    TSharedPtr<FGuardInput> Input;
    ArmFold::Work Solver;
    TArray<int32> Bones;
    TArray<int32> SkinSlots;
    int32 Wrists[2]={INDEX_NONE,INDEX_NONE};
    TArray<ArmFold::Matrix> Skin;
    bool bRegistered=false,bFailed=false;
    int32 Active=0;
    bool Bind(USkeletalMeshComponent& C)
    {
        USkeletalMesh* M=Asset.Get();
        if(!M||!Input)return false;
        auto& Def=*Input;const auto* Render=M->GetResourceForRendering();
        if(!Render||Render->LODRenderData.IsEmpty())return false;
        const auto& L=Render->LODRenderData[0];
        if(int32(L.GetNumVertices())!=Def.VertexCount||L.RenderSections.Num()!=Def.Sections.Num())return false;
        for(int32 I=0;I<Def.Sections.Num();++I)
        {
            const auto& S=L.RenderSections[I];const auto& V=Def.Sections[I];
            if(S.MaterialIndex!=V.Slot||int32(S.BaseVertexIndex)!=V.First||int32(S.NumVertices)!=V.Size)return false;
            if(V.Skin)SkinSlots.AddUnique(V.Slot);
        }
        for(auto& N:Def.JointNames)
        {
            int32 J=M->GetRefSkeleton().FindBoneIndex(FName(*N));
            if(J==INDEX_NONE)return false;
            Bones.Add(J);
        }
        Wrists[0]=M->GetRefSkeleton().FindBoneIndex(TEXT("hand_l"));
        Wrists[1]=M->GetRefSkeleton().FindBoneIndex(TEXT("hand_r"));
        Skin.SetNum(Bones.Num());
        const int32 N=3*Def.Surface.outputs;
        TArray<FMorphTargetLODModel> Models;Models.SetNum(N);
        TArray<const FMorphTargetLODModel*> Pointers;Pointers.Reserve(N);
        for(auto& Row:Models){Row.NumBaseMeshVerts=Def.VertexCount;Pointers.Add(&Row);}
        for(auto Pair:Def.RenderMap)
        {
            int32 Section=Def.Sections.IndexOfByPredicate([&](const FSlice& S){return S.Skin&&Pair.Y>=S.First&&Pair.Y<S.First+S.Size;});
            if(Section==INDEX_NONE)return false;
            for(int Axis=0;Axis<3;Axis++)
            {
                auto& Row=Models[3*Pair.X+Axis];
                FMorphTargetDelta D{};D.SourceIdx=Pair.Y;D.PositionDelta=FVector3f::ZeroVector;
                D.PositionDelta[Axis]=.5f;D.TangentZDelta=FVector3f::ZeroVector;
                Row.Vertices.Add(D);Row.SectionIndices.AddUnique(Section);Row.NumVertices++;
            }
        }
        for(auto& Row:Models)if(!Row.NumVertices)return false;
        Bank=MakeShareable(new FExternalMorphSet,FDeleteOnRenderThread{});
        Bank->Name=TEXT("FirstPersonHandSurface");
        Bank->MorphBuffers.InitMorphResourcesStreaming(GMaxRHIShaderPlatform,L.RenderSections,Pointers,Def.VertexCount,.001f);
        if(int(Bank->MorphBuffers.GetNumMorphs())!=N||!Bank->MorphBuffers.GetNumBatches())return false;
        BeginInitResource(&Bank->MorphBuffers);
        Solver.init(Def.Surface);
        return true;
    }
    FExternalMorphSetWeights* Weights(USkeletalMeshComponent& C)
    {
        if(!C.IsValidExternalMorphSetLODIndex(0))C.ResizeExternalMorphTargetSets();
        if(!C.IsValidExternalMorphSetLODIndex(0))return nullptr;
        if(!C.HasExternalMorphSet(0,HandSetID))
        {
            C.AddExternalMorphSet(0,HandSetID,Bank);
            C.RefreshExternalMorphTargetWeights(false);
            bRegistered=true;
        }
        if(C.GetExternalMorphSets(0).FindRef(HandSetID)!=Bank)return nullptr;
        auto* Result=C.GetExternalMorphWeights(0).MorphSets.Find(HandSetID);
        return Result&&Result->Weights.Num()==Input->Surface.outputs*3?Result:nullptr;
    }
    void Zero(USkeletalMeshComponent& C)
    {
        if(Active&&bRegistered&&C.IsValidExternalMorphSetLODIndex(0)&&C.GetExternalMorphSets(0).FindRef(HandSetID)==Bank)
        {
            auto& W=C.GetExternalMorphWeights(0);
            if(auto* V=W.MorphSets.Find(HandSetID))V->ZeroWeights();
            W.UpdateNumActiveMorphTargets();C.MarkRenderDynamicDataDirty();
        }
        Active=0;
    }
    void Solve(USkeletalMeshComponent& C,USkeletalMeshComponent& Source,const TMap<FName,float>& PoseCurves)
    {
        using namespace ArmFold;
        const auto& Inv=Asset->GetRefBasesInvMatrix();
        const auto& Transforms=Source.GetComponentSpaceTransforms();
        const auto& Map=C.GetLeaderBoneMap();
        unsigned Hidden=0;
        for(int32 Side=0;Side<2;++Side)
        {
            const int32 J=Wrists[Side];
            const int32 K=&Source==&C?J:(Map.IsValidIndex(J)?Map[J]:INDEX_NONE);
            if(Transforms.IsValidIndex(K)&&Transforms[K].GetScale3D().IsNearlyZero())
                Hidden|=1u<<Side;
        }
        for(int32 I=0;I<Bones.Num();++I)
        {
            const int32 J=Bones[I];
            const int32 K=&Source==&C?J:(Map.IsValidIndex(J)?Map[J]:INDEX_NONE);
            if(!Transforms.IsValidIndex(K)||!Inv.IsValidIndex(J)||Transforms[K].ContainsNaN()){Zero(C);return;}
            const FMatrix44f M=Inv[J]*FMatrix44f(Transforms[K].ToMatrixWithScale());
            auto Row=[&](int r)->Point{return {M.M[r][0],M.M[r][1],M.M[r][2]};};
            Skin[I]={{Row(0),Row(1),Row(2)},Row(3)};
        }
        auto& Def=*Input;auto& G=Def.Surface;auto& W=Solver;
        W.pos=G.rest;
        for(const auto& Ch:Def.Channels)
        {
            const float Weight=Ch.bJoint?PoseCurves.FindRef(Ch.Name):C.GetMorphTarget(Ch.Name);
            if(FMath::Abs(Weight)<.0001f)continue;
            for(const auto& d:Ch.Changes)W.pos[d.point]=W.pos[d.point]+Point{d.x,d.y,d.z}*Weight;
        }
        int32 IM=0;
        for(int32 I=0;I<Def.Ends.Num();++I)
        {
            const Point P=W.pos[I];Point Sum{};Basis B{};
            const bool CanMove=G.weld[I]<G.outputs;
            for(;IM<Def.Ends[I];++IM)
            {
                const auto J=Def.Influences[IM];const auto& M=Skin[J.bone];
                Sum=Sum+(M.origin+M.axes.rotate(P))*J.weight;
                if(CanMove){B.x=B.x+M.axes.x*J.weight;B.y=B.y+M.axes.y*J.weight;B.z=B.z+M.axes.z*J.weight;}
            }
            W.x[I]=W.pos[I]=Sum;W.linear[I]=B;
        }
#if WITH_EDITOR
        const bool bMeasureGeometry=MeasureHandGeometry();
        const double StartGeometry=bMeasureGeometry?FPlatformTime::Seconds():0.;
#endif
        const int Projected=W.solve(G,96,Hidden);
#if WITH_EDITOR
        if(bMeasureGeometry)WriteSurfaceStats(C,G,W,Hidden,StartGeometry,Projected);
#endif
        if(!Projected){Zero(C);return;}
        auto* Data=Weights(C);if(!Data)return;
        Data->ActiveWeightThreshold=.0001f;
        for(int32 I=0;I<G.outputs;++I)
        {
            const auto Val=W.delta[I]*2.f;
            Data->Weights[3*I]=Val.x;Data->Weights[3*I+1]=Val.y;Data->Weights[3*I+2]=Val.z;
        }
        C.GetExternalMorphWeights(0).UpdateNumActiveMorphTargets();
        Active=Data->NumActiveMorphTargets;
        C.MarkRenderDynamicDataDirty();
    }
};
TSharedPtr<FFPSHandFoldCorrection> FFPSHandFoldCorrection::Request(USkeletalMeshComponent* C)
{
    if(!IsValid(C)||!C->GetSkeletalMeshAsset()||IsRunningDedicatedServer()||!FApp::CanEverRender())return {};
    auto Out=MakeShared<FFPSHandFoldCorrection>();
    Out->State=MakeShared<FState>();
    auto& S=*Out->State;
    S.Mesh=C;S.Asset=C->GetSkeletalMeshAsset();
    const FString Path=S.Asset->GetOutermost()->GetName();
    const FString Root=FPaths::ProjectContentDir()/TEXT("ColdSteelData/FirstPersonArms/V10");
    const FString File=Root/(FMD5::HashAnsiString(*Path).ToLower()+TEXT(".bin"));
    S.Pending=Async(EAsyncExecution::ThreadPool,[File,Path]()->TSharedPtr<FGuardInput>
    {
        auto Data=MakeShared<FGuardInput>();
        return Data->Read(File,Path)?TSharedPtr<FGuardInput>(Data):TSharedPtr<FGuardInput>();
    });
    return Out;
}
FFPSHandFoldCorrection::~FFPSHandFoldCorrection()
{
    if(!State||!State->bRegistered)return;
    auto* C=State->Mesh.Get();
    if(C&&C->IsValidExternalMorphSetLODIndex(0)&&C->GetExternalMorphSets(0).FindRef(HandSetID)==State->Bank)
    {
        State->Zero(*C);
        C->RemoveExternalMorphSet(0,HandSetID);
        C->RefreshExternalMorphTargetWeights(false);
    }
}
void FFPSHandFoldCorrection::Clear()
{
    if(State&&State->Mesh.IsValid())State->Zero(*State->Mesh.Get());
}
bool FFPSHandFoldCorrection::IsFor(const USkeletalMeshComponent* C)const
{
    return C&&State&&State->Mesh.Get()==C&&State->Asset.Get()==C->GetSkeletalMeshAsset();
}
void FFPSHandFoldCorrection::Apply(USkeletalMeshComponent* Source,const TMap<FName,float>& PoseCurves)
{
    if(!State||State->bFailed)return;
    auto& S=*State;auto* C=S.Mesh.Get();
    if(!IsFor(C)||!Source||!C->IsRegistered()||!C->IsVisible()||C->bHiddenInGame||
       C->GetPredictedLODLevel()!=0||CVarFoldGuard.GetValueOnGameThread()==0){Clear();return;}
    if(!S.Input)
    {
        if(!S.Pending.IsReady())return;
        S.Input=S.Pending.Get();
        if(!S.Input||!S.Bind(*C)){S.bFailed=true;return;}
    }
    // A sleeve/glove follower may be drawing skin while the source only
    // draws its weapon. Keep the source pose for the follower, not its offsets.
    if(!S.SkinSlots.ContainsByPredicate([C](int32 Slot){return C->IsMaterialSectionShown(Slot,0);}))
    {Clear();return;}
    if(S.Bank->MorphBuffers.IsRHIInitialized())S.Solve(*C,*Source,PoseCurves);
}
#if WITH_EDITOR
bool FFPSHandFoldCorrection::Ready() const{return State&&State->Bank&&State->Bank->MorphBuffers.IsRHIInitialized();}
int32 FFPSHandFoldCorrection::ActiveCount()const{return State?State->Active:0;}
void FFPSHandFoldCorrection::ApplyProbe(int32 Group,float Value)
{
    if(!Ready())return;
    auto& S=*State;auto* C=S.Mesh.Get();if(!C)return;
    auto* Data=S.Weights(*C);if(!Data)return;
    for(int I=0;I<Data->Weights.Num();++I)Data->Weights[I]=(I%3==Group)?Value:0;
    C->GetExternalMorphWeights(0).UpdateNumActiveMorphTargets();
    S.Active=Data->NumActiveMorphTargets;
    C->MarkRenderDynamicDataDirty();
}
#endif
