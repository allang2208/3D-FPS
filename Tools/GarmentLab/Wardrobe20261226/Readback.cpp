#include "GuardPoseLibrary.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Rendering/SkeletalMeshModel.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "StaticMeshResources.h"
#include "Misc/FileHelper.h"
#include "Serialization/BufferArchive.h"

bool UGuardPoseLibrary::DumpWear(UObject* Obj, const FString& Out)
{
    FBufferArchive Raw;
    auto I=[&](int32 V){Raw<<V;};
    auto F=[&](float V){Raw<<V;};
    auto V3=[&](const auto& V){F(V.X);F(V.Y);F(V.Z);};
    auto Vert=[&](const auto& P,const auto& N,const auto& UV){
        V3(P);V3(N);F(UV.X);F(UV.Y);
    };
    I(2601);
    if(auto* Skin=Cast<USkeletalMesh>(Obj))
    {
        const auto* Model=Skin->GetImportedModel();
        const auto* RD=Skin->GetResourceForRendering();
        if(!Model||!RD)return false;
        const auto& Ref=Skin->GetRefSkeleton();
        I(Ref.GetRawBoneNum());
        for(int32 B=0;B<Ref.GetRawBoneNum();++B){
            FTCHARToUTF8 Name(*Ref.GetBoneName(B).ToString());
            I(Name.Length());Raw.Serialize((void*)Name.Get(),Name.Length());
            I(Ref.GetParentIndex(B));
            FTransform X=Ref.GetRawRefBonePose()[B];
            for(int32 P=Ref.GetParentIndex(B);P>=0;P=Ref.GetParentIndex(P)) X*=Ref.GetRawRefBonePose()[P];
            V3(X.GetTranslation());V3(X.GetRotation());F(X.GetRotation().W);V3(X.GetScale3D());
        }
        I(Model->LODModels.Num());
        for(int32 L=0;L<Model->LODModels.Num();++L){
            const auto& M=Model->LODModels[L];
            const auto* Info=Skin->GetLODInfo(L);
            F(Info?Info->ScreenSize.Default:-1.f);
            I(RD->LODRenderData.IsValidIndex(L)?RD->LODRenderData[L].GetTotalFaces():-1);
            I(M.NumTexCoords);I(M.NumVertices);I(M.IndexBuffer.Num());I(M.Sections.Num());
            for(const auto& S:M.Sections){
                I(S.MaterialIndex);I(S.BaseIndex);I(S.NumTriangles);I(S.BaseVertexIndex);I(S.NumVertices);I(S.bDisabled?1:0);
            }
            int32 Id=0;
            for(const auto& S:M.Sections){
                if((int32)S.BaseVertexIndex!=Id || S.SoftVertices.Num()!=S.NumVertices)return false;
                for(const auto& V:S.SoftVertices){
                    Vert(V.Position,V.TangentZ,V.UVs[0]); ++Id;
                }
            }
            Raw.Serialize((void*)M.IndexBuffer.GetData(),M.IndexBuffer.Num()*4);
            const int64 Start=Raw.Tell();I(0);
            int32 N=0;Id=0;
            for(const auto& S:M.Sections){
                for(const auto& V:S.SoftVertices){
                    for(int32 B=0;B<MAX_TOTAL_INFLUENCES;++B)if(V.InfluenceWeights[B]){
                        if(!S.BoneMap.IsValidIndex(V.InfluenceBones[B]))return false;
                        I(Id);I(S.BoneMap[V.InfluenceBones[B]]);F(V.InfluenceWeights[B]/65535.f);++N;
                    }
                    ++Id;
                }
            }
            FMemory::Memcpy(Raw.GetData()+Start,&N,4);
        }
    }
    else if(auto* SM=Cast<UStaticMesh>(Obj))
    {
        const auto* RD=SM->GetRenderData();
        if(!RD)return false;
        I(0);I(RD->LODResources.Num());
        for(int32 L=0;L<RD->LODResources.Num();++L){
            const auto& M=RD->LODResources[L];
            const auto& B=M.VertexBuffers;
            const auto& T=B.StaticMeshVertexBuffer;
            F(RD->ScreenSize[L].Default);I(M.GetNumTriangles());
            I(T.GetNumTexCoords());I(M.GetNumVertices());I(M.IndexBuffer.GetNumIndices());I(M.Sections.Num());
            for(const auto& S:M.Sections){
                I(S.MaterialIndex);I(S.FirstIndex);I(S.NumTriangles);I(S.MinVertexIndex);I(S.MaxVertexIndex-S.MinVertexIndex+1);I(0);
            }
            for(int32 J=0;J<M.GetNumVertices();++J)
                Vert(B.PositionVertexBuffer.VertexPosition(J),T.VertexTangentZ(J),T.GetNumTexCoords()?T.GetVertexUV(J,0):FVector2f::ZeroVector);
            for(int32 J=0;J<M.IndexBuffer.GetNumIndices();++J)I(M.IndexBuffer.GetIndex(J));
            I(0);
        }
    }
    else return false;
    return FFileHelper::SaveArrayToFile(Raw,*Out);
}
