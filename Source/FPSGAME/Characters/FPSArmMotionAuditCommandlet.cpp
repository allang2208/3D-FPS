#include "FPSArmMotionAuditCommandlet.h"
#if WITH_EDITOR
#include "Animation/AnimData/IAnimationDataModel.h"
#include "Engine/SkeletalMesh.h"
#include "Animation/MorphTarget.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Rendering/SkeletalMeshLODRenderData.h"
#include "Rendering/SkinWeightVertexBuffer.h"
#include "Materials/MaterialInterface.h"
#include "Animation/AnimSequence.h"
#include "Animation/Skeleton.h"
#include "Serialization/BufferArchive.h"
#include "Misc/FileHelper.h"
#include "AssetCompilingManager.h"
#include "HAL/FileManager.h"

namespace FPSArmMotion
{
struct FRigPoint { int32 ID; FVector3f P; int32 J[12]; float W[12]; };
static_assert(sizeof(FRigPoint)==112);
static bool Surface(const FString& Path,const FString& Dest)
{
    USkeletalMesh* Mesh=LoadObject<USkeletalMesh>(nullptr,*(Path+TEXT(".")+FPaths::GetCleanFilename(Path)));
    if(!Mesh)return false;
    FAssetCompilingManager::Get().FinishAllCompilation();
    const auto* Render=Mesh->GetResourceForRendering();
    if(!Render||Render->LODRenderData.IsEmpty())return false;
    const auto& L=Render->LODRenderData[0];
    const auto* Skin=L.GetSkinWeightVertexBuffer();
    auto* IB=L.MultiSizeIndexContainer.GetIndexBuffer();
    if(!Skin||!IB||!Skin->GetNeedsCPUAccess()||Skin->GetMaxBoneInfluences()>12)return false;
    FBufferArchive Data;int32 Count=L.GetNumVertices(),Sections=L.RenderSections.Num();Data<<Count<<Sections;
    TArray<FRigPoint> Points;TArray<int32> Indices;TSet<uint32> Selected;
    for(const auto& S:L.RenderSections)
    {
        const auto& Slot=Mesh->GetMaterials()[S.MaterialIndex];
        int32 Mat=S.MaterialIndex,First=S.BaseVertexIndex,Size=S.NumVertices;
        bool Keep=Slot.MaterialInterface&&Slot.MaterialInterface->GetPathName().Contains(TEXT("/BareSkinV10/"));
        int32 Visible=Keep?1:0;
        Data<<Mat<<First<<Size<<Visible;
        if(!Keep)continue;
        for(uint32 I=S.BaseVertexIndex;I<S.BaseVertexIndex+S.NumVertices;I++)
        {
            FRigPoint V{};V.ID=I;V.P=L.StaticVertexBuffers.PositionVertexBuffer.VertexPosition(I);
            float Sum=0;int32 Idx=0;
            for(uint32 J=0;J<Skin->GetMaxBoneInfluences();J++)
                if(const uint16 Weight=Skin->GetBoneWeight(I,J))
                {
                    const int32 Local=Skin->GetBoneIndex(I,J);
                    if(!S.BoneMap.IsValidIndex(Local))return false;
                    V.J[Idx]=S.BoneMap[Local];V.W[Idx++]=Weight;Sum+=Weight;
                }
            if(Sum<=0)return false;
            for(float& W:V.W)W/=Sum;
            Points.Add(V);Selected.Add(I);
        }
        for(uint32 I=S.BaseIndex;I<S.BaseIndex+S.NumTriangles*3;I++)Indices.Add(IB->Get(I));
    }
    if(Points.IsEmpty()||Indices.IsEmpty())return false;
    Count=Points.Num();Data<<Count;Data.Serialize(Points.GetData(),Count*sizeof(FRigPoint));Data<<Indices;
    Count=Mesh->GetMorphTargets().Num();Data<<Count;
    for(UMorphTarget* Target:Mesh->GetMorphTargets())
    {
        FString Name=Target->GetName();Data<<Name;
        const auto D=Target->GetMorphTargetDeltas(0);
        int32 Num=0;for(auto& Delta:D)if(Selected.Contains(Delta.SourceIdx))++Num;
        Data<<Num;
        for(auto& Delta:D)if(Selected.Contains(Delta.SourceIdx))
        {
            int32 ID=Delta.SourceIdx;auto V=Delta.PositionDelta;
            Data<<ID<<V.X<<V.Y<<V.Z;
        }
    }
    return FFileHelper::SaveArrayToFile(Data,*Dest);
}
static bool Capture(const FString& Path,const FString& Dest)
{
    auto* Seq=LoadObject<UAnimSequence>(nullptr,*(Path+TEXT(".")+FPaths::GetCleanFilename(Path)));
    if(!Seq || !Seq->GetSkeleton())return false;
    const IAnimationDataModel* Model=Seq->GetDataModel();
    if(!Model)return false;
    FBufferArchive Out;
    FString Skel=Seq->GetSkeleton()->GetPathName(),Object=Seq->GetPathName();
    TArray<FName> Names;
    Model->GetBoneTrackNames(Names);
    int32 Num=Model->GetNumberOfKeys(),Tracks=Names.Num();
    FFrameRate Rate=Model->GetFrameRate();
    float Length=Seq->GetPlayLength();int32 Additive=static_cast<int32>(Seq->AdditiveAnimType);
    Out<<Object<<Skel<<Num<<Rate.Numerator<<Rate.Denominator<<Length<<Additive<<Tracks;
    if(Num<1||Rate.Numerator<=0||Rate.Denominator<=0)return false;
    TArray<FTransform> Keys;
    for(const FName Name:Names)
    {
        FString Label=Name.ToString();Keys.Reset();
        Model->GetBoneTrackTransforms(Name,Keys);
        int32 Count=Keys.Num();
        if(Count!=1&&Count!=Num)
        {
            Keys.Reset(Num);
            for(int32 I=0;I<Num;++I)Keys.Add(Model->GetBoneTrackTransform(Name,FFrameNumber(I)));
            Count=Num;
        }
        bool Same=true;
        for(int32 I=1;I<Count&&Same;++I)Same=Keys[I].Equals(Keys[0],0.);
        if(Same)Count=1;
        Out<<Label<<Count;
        for(int32 I=0;I<Count;++I)
        {
            const FTransform& X=Keys[I];
            if(X.ContainsNaN())return false;
            const FVector3f P(X.GetTranslation()),S(X.GetScale3D());const FQuat4f Q(X.GetRotation());
            float V[10]={P.X,P.Y,P.Z,Q.X,Q.Y,Q.Z,Q.W,S.X,S.Y,S.Z};
            Out.Serialize(V,sizeof(V));
        }
    }
    return FFileHelper::SaveArrayToFile(Out,*Dest);
}
}
#endif

int32 UFPSArmMotionAuditCommandlet::Main(const FString& Params)
{
#if WITH_EDITOR
    FString Phase,Group;
    if(!FParse::Value(*Params,TEXT("Phase="),Phase)||!FParse::Value(*Params,TEXT("Group="),Group))return 2;
    const FString D=FPaths::ProjectDir()/TEXT("Work/BareSkinV10_20261226/ActionAudit");
    if(Phase==TEXT("runtime"))
    {
        extern int32 FPSRunArmProbe(const FString& Dir);
        return FPSRunArmProbe(D);
    }
    if(Phase==TEXT("wire"))
    {
        TArray<FString> Models;
        if(!FFileHelper::LoadFileToStringArray(Models,*(FPaths::ProjectDir()/TEXT("Work/BareSkinV10_20261226/main.txt"))))return 7;
        IFileManager::Get().MakeDirectory(*(D/TEXT("lod")),true);
        int32 Total=0,Fail=0;
        for(const auto& Row:Models)
        {
            FString Key,PK;if(!Row.Split(TEXT(" "),&Key,&PK)||Key.Len()!=12||Key.Contains(TEXT("/"))||Key.Contains(TEXT("\\")))return 8;
            if(!FPSArmMotion::Surface(PK,D/TEXT("lod")/(Key+TEXT(".bin"))))
            {UE_LOG(LogTemp,Warning,TEXT("V10AUDIT geometry missing %s"),*PK);++Fail;}
            if(++Total%6==0)CollectGarbage(RF_NoFlags);
        }
        UE_LOG(LogTemp,Display,TEXT("V10AUDIT render surfaces %d failed %d"),Total,Fail);return Fail?9:0;
    }
    if(Phase!=TEXT("extract"))return 3;
    IFileManager::Get().MakeDirectory(*(D/TEXT("raw")),true);
    TArray<FString> Rows;
    if(!FFileHelper::LoadFileToStringArray(Rows,*(D/(Group+TEXT(".txt"))))||Rows.IsEmpty())return 4;
    int32 Count=0,Fail=0;
    for(const FString& Row:Rows)
    {
        FString Key,Path;
        if(!Row.Split(TEXT(" "),&Key,&Path)||!Path.StartsWith(TEXT("/Game/"))||Key.Len()!=12||!FChar::IsHexDigit(Key[0])||Key.Contains(TEXT("/"))||Key.Contains(TEXT("\\")))return 5;
        const FString File=D/TEXT("raw")/(Key+TEXT(".bin"));
        if(!FPSArmMotion::Capture(Path,File))
        {
            UE_LOG(LogTemp,Warning,TEXT("V10AUDIT load failed %s"),*Path);
            ++Fail;
        }
        if(++Count%60==0)
        {
            UE_LOG(LogTemp,Display,TEXT("V10AUDIT %d of %d"),Count,Rows.Num());
            FAssetCompilingManager::Get().FinishAllCompilation();
            CollectGarbage(RF_NoFlags);
        }
    }
    UE_LOG(LogTemp,Display,TEXT("V10AUDIT read %d failures %d"),Count,Fail);
    return Fail?6:0;
#else
    return 1;
#endif
}
