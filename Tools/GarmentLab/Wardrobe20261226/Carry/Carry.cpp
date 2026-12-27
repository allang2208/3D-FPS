#include "GuardPoseLibrary.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Rendering/SkeletalMeshModel.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "Misc/FileHelper.h"
#include "Serialization/BufferArchive.h"
#include "Serialization/MemoryReader.h"
void UGuardPoseLibrary::FreeBatch()
{
    if(IsRunningCommandlet()){FlushAsyncLoading();CollectGarbage(RF_NoFlags,true);}
}
bool UGuardPoseLibrary::Mask(USkeletalMesh* Mesh, const FString& Dest)
{
    if(!Mesh||!Mesh->GetImportedModel())return false;
    FBufferArchive Raw;
    for(auto& Level:Mesh->GetImportedModel()->LODModels)
        for(auto& Section:Level.Sections)
            for(auto& V:Section.SoftVertices) Raw<<V.Color;
    return FFileHelper::SaveArrayToFile(Raw,*Dest);
}


#include "MeshDescription.h"
#include "SkeletalMeshTypes.h"
#include "StaticMeshAttributes.h"
#include "SkeletalMeshAttributes.h"
#include "StaticMeshResources.h"
#include "StaticMeshCompiler.h"
#include "Engine/SkinnedAssetCommon.h"

static bool IsOwn(const UObject* O)
{
    if(!O||!IsRunningCommandlet())return false;
    const FString P=O->GetPathName();
    return P.StartsWith(TEXT("/Game/Characters/BackpackFit20261024/Contact27/")) ||
        P.StartsWith(TEXT("/Game/Characters/ModularOutfit20260924/BeltAtelier20261216/Contact27/")) ||
        P.StartsWith(TEXT("/Game/Characters/BackpackFit20261024/Carry20261226/")) ||
        P.StartsWith(TEXT("/Game/Characters/ModularOutfit20260924/BeltAtelier20261216/Carry20261226/"));
}

static int32 ApplyFit(FMeshDescription& M, const FString& Patch)
{
    if(Patch.IsEmpty())return 0;
    TArray<uint8> Raw;
    if(!FFileHelper::LoadFileToArray(Raw,*Patch) || Raw.Num()==0 || Raw.Num()%24!=0)return -10;
    auto Key=[](const FVector3f& P){return FIntVector(FMath::RoundToInt(P.X*1000),FMath::RoundToInt(P.Y*1000),FMath::RoundToInt(P.Z*1000));};
    TMap<FIntVector,FVector3f> ByPoint;
    for(int32 I=0;I<Raw.Num();I+=24){
        FVector3f P, Q;
        FMemory::Memcpy(&P,Raw.GetData()+I,12);
        FMemory::Memcpy(&Q,Raw.GetData()+I+12,12);
        if(P.ContainsNaN()||Q.ContainsNaN()||Q.Size()>15.5)return -11;
        ByPoint.Add(Key(P),Q);
    }
    FStaticMeshAttributes A(M);
    auto P=A.GetVertexPositions();auto N=A.GetVertexInstanceNormals();auto TX=A.GetVertexInstanceTangents();
    TMap<FVertexID,FVector3f> Delta;
    TSet<FIntVector> Hits;
    for(auto Id:M.Vertices().GetElementIDs()){
        const auto K=Key(P[Id]);
        if(auto* D=ByPoint.Find(K)){Delta.Add(Id,*D);Hits.Add(K);}
    }
    if(Hits.Num()<ByPoint.Num()*.96f)return -12;
    TMap<FVertexInstanceID,TPair<FVector3f,FVector3f>> Faces;
    for(auto T:M.Triangles().GetElementIDs()){
        const auto V=M.GetTriangleVertices(T);
        if(!Delta.Contains(V[0])&&!Delta.Contains(V[1])&&!Delta.Contains(V[2]))continue;
        auto NewPos=[&](FVertexID ID){return P[ID]+Delta.FindRef(ID);};
        auto A0=(P[V[1]]-P[V[0]]).Cross(P[V[2]]-P[V[0]]);
        auto A1=(NewPos(V[1])-NewPos(V[0])).Cross(NewPos(V[2])-NewPos(V[0]));
        if(A0.SizeSquared()<1e-14 || A1.SizeSquared()<1e-14)continue;
        for(auto I:M.GetTriangleVertexInstances(T)){
            auto& Sum=Faces.FindOrAdd(I,TPair<FVector3f,FVector3f>(FVector3f::ZeroVector,FVector3f::ZeroVector));
            Sum.Key+=A0;
            Sum.Value+=A1;
        }
    }
    for(auto& Pair:Faces){
        auto& F=Pair.Value;
        if(F.Key.Normalize()&&F.Value.Normalize()){
            const auto Rot=FQuat4f::FindBetweenNormals(F.Key,F.Value);
            N[Pair.Key]=Rot.RotateVector(N[Pair.Key]);
            TX[Pair.Key]=Rot.RotateVector(TX[Pair.Key]);
        }
    }
    for(auto& Pair:Delta)P[Pair.Key]+=Pair.Value;
    return Delta.Num();
}


static void PrepareBasis(FMeshDescription& M)
{
    FStaticMeshAttributes A(M);
    auto P=A.GetVertexPositions();
    auto N=A.GetVertexInstanceNormals();
    auto Tx=A.GetVertexInstanceTangents();
    auto W=A.GetVertexInstanceBinormalSigns();
    auto UV=A.GetVertexInstanceUVs();
    for(auto F:M.Triangles().GetElementIDs()){
        auto V=M.GetTriangleVertices(F);auto Id=M.GetTriangleVertexInstances(F);
        FVector3d B=FVector3d(P[V[1]])-FVector3d(P[V[0]]),C=FVector3d(P[V[2]])-FVector3d(P[V[0]]);
        auto Fn=FVector3f(C.Cross(B).GetSafeNormal(1.e-25));
        if(Fn.IsNearlyZero())continue;
        FVector2d D(UV.Get(Id[0],0)),E(UV.Get(Id[1],0)),H(UV.Get(Id[2],0)); E-=D;H-=D;
        const double Det=E.X*H.Y-E.Y*H.X;
        FVector3f Ft=FVector3f(((B*H.Y-C*E.Y)*(Det<0.?-1.:1.)).GetSafeNormal(1.e-26));
        for(auto I:Id){
            FVector3f Z=N[I],X=Tx[I];
            if(Z.ContainsNaN()||!Z.Normalize())Z=Fn;
            X-=Z*Z.Dot(X);
            if(X.ContainsNaN()||!X.Normalize()){
                X=Ft-Z*Z.Dot(Ft);
                if(!X.Normalize()){FVector3f Y;Z.FindBestAxisVectors(X,Y);}
            }
            N[I]=Z;Tx[I]=X;
            W[I]=FMath::Abs(W[I])>.5f?FMath::Sign(W[I]):(Det>0.?-1.f:1.f);
        }
    }
}


// Subdivide only long, unsupported spans called out by the per-LOD repair recipe.
// Reuse endpoints across adjacent faces, preserving corner normals, UV seams and normalized bone weights.
static FSoftSkinVertex SplitCarryEdge(const FSoftSkinVertex& A, const FSoftSkinVertex& B)
{
    FSoftSkinVertex V=A;
    V.Position=(A.Position+B.Position)*.5f;
    for(int32 K=0;K<MAX_TEXCOORDS;++K)V.UVs[K]=(A.UVs[K]+B.UVs[K])*.5f;
    V.TangentX=(A.TangentX+B.TangentX).GetSafeNormal(1e-10f,A.TangentX);
    V.TangentY=(A.TangentY+B.TangentY).GetSafeNormal(1e-10f,A.TangentY);
    V.TangentZ=FVector4f((FVector3f(A.TangentZ)+FVector3f(B.TangentZ)).GetSafeNormal(1e-10f,FVector3f(A.TangentZ)),A.TangentZ.W);
    V.Color=FColor((A.Color.R+B.Color.R+1)/2,(A.Color.G+B.Color.G+1)/2,(A.Color.B+B.Color.B+1)/2,(A.Color.A+B.Color.A+1)/2);
    TMap<uint16,int32> Ws;
    for(auto* End:{&A,&B})for(int32 K=0;K<MAX_TOTAL_INFLUENCES;++K){
        if(End->InfluenceWeights[K])Ws.FindOrAdd(End->InfluenceBones[K])+=End->InfluenceWeights[K];
    }
    Ws.ValueSort([](int32 X,int32 Y){return X>Y;});
    FMemory::Memzero(V.InfluenceBones);FMemory::Memzero(V.InfluenceWeights);
    int32 Slot=0,Total=0;
    for(auto Pair:Ws){
        if(Slot==MAX_TOTAL_INFLUENCES)break;
        V.InfluenceBones[Slot]=Pair.Key; V.InfluenceWeights[Slot]=Pair.Value/2;
        Total+=V.InfluenceWeights[Slot++];
    }
    V.InfluenceWeights[0]+=65535-Total;
    return V;
}

static bool RepairCarrySpans(FSkeletalMeshLODModel& Model,FMemoryReader& In)
{
    TArray<uint32> NewTri;
    TArray<int32> Import;
    int32 NextVertex=0, MaxSource=Model.MaxImportVertex;
    for(auto& S:Model.Sections){
        int32 NewCount=0,FaceCount=0;
        In<<NewCount<<FaceCount;
        if(NewCount<0||NewCount>100000||FaceCount<0||FaceCount>int32(S.NumTriangles)+200000)return false;
        for(int32 I=0;I<S.NumVertices;++I){
            const int32 Id=S.BaseVertexIndex+I;
            Import.Add(Model.MeshToImportVertexMap.IsValidIndex(Id)?Model.MeshToImportVertexMap[Id]:++MaxSource);
        }
        for(int32 I=0;I<NewCount;++I){
            int32 A,B;In<<A<<B;
            if(!S.SoftVertices.IsValidIndex(A)||!S.SoftVertices.IsValidIndex(B))return false;
            S.SoftVertices.Add(SplitCarryEdge(S.SoftVertices[A],S.SoftVertices[B]));
            Import.Add(++MaxSource);
        }
        int32 OldStart=S.BaseIndex,OldFirst=S.BaseVertexIndex;
        S.BaseIndex=NewTri.Num();S.BaseVertexIndex=NextVertex;
        S.NumVertices=S.SoftVertices.Num();
        if(FaceCount>0){
            S.NumTriangles=FaceCount;
            for(int32 I=0;I<3*FaceCount;++I){
                int32 J;In<<J;
                if(!S.SoftVertices.IsValidIndex(J))return false;
                NewTri.Add(J+NextVertex);
            }
        }else{
            for(uint32 I=0;I<S.NumTriangles*3;++I)NewTri.Add(Model.IndexBuffer[OldStart+I]-OldFirst+NextVertex);
        }
        NextVertex+=S.NumVertices;
    }
    Model.NumVertices=NextVertex;Model.MeshToImportVertexMap=MoveTemp(Import);
    Model.MaxImportVertex=MaxSource;Model.IndexBuffer=MoveTemp(NewTri);
    return !In.IsError();
}

int32 UGuardPoseLibrary::CarrySkin(USkeletalMesh* Source,USkeletalMesh* Dest,const FString& File)
{
    if(!IsOwn(Dest)||!Source||Source==Dest||Source->GetSkeleton()!=Dest->GetSkeleton())return -1;
    if(Source->GetMeshClothingAssets().Num()||Source->GetMorphTargets().Num())return -2;
    FScopedSkeletalMeshPostEditChange Scope(Dest,true,true);
    TArray<uint8> Buffer;
    if(!File.IsEmpty()&&!FFileHelper::LoadFileToArray(Buffer,*File))return -3;
    TArray<uint8> Spans;
    if(!File.IsEmpty() && FPaths::FileExists(File+TEXT(".split")) && !FFileHelper::LoadFileToArray(Spans,*(File+TEXT(".split"))))return -21;
    TArray<uint8> FitWeights;
    if(!File.IsEmpty() && FPaths::FileExists(File+TEXT(".skin"))){
        if(!FFileHelper::LoadFileToArray(FitWeights,*(File+TEXT(".skin")))||FitWeights.Num()%36)return -25;
    }
    FMemoryReader Skin(FitWeights);
    FMemoryReader Split(Spans);
    int64 Cursor=0;
    int32 Removed=0;
    Dest->SetLODSettings(nullptr);
    if(Source->GetLODNum()!=Dest->GetLODNum())return -4;
    for(int32 L=0;L<Source->GetLODNum();++L){
        auto& Original=Source->GetImportedModel()->LODModels[L];
        TUniquePtr<FSkeletalMeshLODModel> Copy(FSkeletalMeshLODModel::CreateCopy(&Original));
        if(Spans.Num()&&!RepairCarrySpans(*Copy,Split))return -22;
        // The legacy mountain backpack's generated LOD contains conflicting point IDs.
        // Preserve its soft vertices and corner normals and rebuild the point domain from these corners.
        if(L>0 && File.EndsWith(TEXT(".corners"))){
            Copy->MeshToImportVertexMap.SetNum(Copy->NumVertices);
            for(uint32 I=0;I<Copy->NumVertices;++I)Copy->MeshToImportVertexMap[I]=I;
            Copy->MaxImportVertex=static_cast<int32>(Copy->NumVertices)-1;
        }
        TArray<uint32> Tri;
        for(auto& Sec:Copy->Sections){
            TArray<FVector3f> Old; Old.Reserve(Sec.NumVertices);
            for(auto& V:Sec.SoftVertices){
                Old.Add(V.Position);
                if(FitWeights.Num()){
                    int32 Entries; Skin<<Entries;
                    if(Entries<0||Entries>8)return -26;
                    if(Entries){
                        Sec.MaxBoneInfluences=FMath::Max(Sec.MaxBoneInfluences,Entries);
                        FMemory::Memzero(V.InfluenceBones);
                        FMemory::Memzero(V.InfluenceWeights);
                    }
                    int32 Total=0;
                    for(int32 B=0;B<8;++B){
                        uint16 Joint,Amount;Skin<<Joint<<Amount;
                        if(B>=Entries)continue;
                        if(Joint>=Source->GetRefSkeleton().GetNum())return -27;
                        V.InfluenceBones[B]=Sec.BoneMap.AddUnique(Joint);
                        V.InfluenceWeights[B]=Amount; Total+=Amount;
                    }
                    if(Entries&&Total!=65535)return -28;
                }
                if(Buffer.Num()){
                    if(Cursor+12>Buffer.Num())return -5;
                    FVector3f D;
                    FMemory::Memcpy(&D,Buffer.GetData()+Cursor,12); Cursor+=12;
                    if(D.ContainsNaN()||D.Size()>16.f)return -6;
                    V.Position+=D;
                }
            }
            const uint32 Total=Sec.NumTriangles;const uint32 First=Sec.BaseIndex;
            Sec.BaseIndex=Tri.Num();Sec.NumTriangles=0;
            TArray<FVector3f> A,B;
            A.Init(FVector3f::ZeroVector,Sec.NumVertices);B.Init(FVector3f::ZeroVector,Sec.NumVertices);
            for(uint32 T=0;T<Total;++T){
                const uint32* Id=Copy->IndexBuffer.GetData()+First+3*T;
                const int32 I=Id[0]-Sec.BaseVertexIndex,J=Id[1]-Sec.BaseVertexIndex,K=Id[2]-Sec.BaseVertexIndex;
                FVector3d X(Sec.SoftVertices[I].Position),Y(Sec.SoftVertices[J].Position),Z(Sec.SoftVertices[K].Position);
                FVector3d Face=(Z-X).Cross(Y-X);
                FVector3f Prev=(Old[K]-Old[I]).Cross(Old[J]-Old[I]);
                if(Face.SizeSquared()<1.01e-14 || Prev.SizeSquared()<1.01e-14f){++Removed;continue;}
                for(int32 P:{I,J,K}){A[P]+=Prev;B[P]+=FVector3f(Face);}
                Tri.Append(Id,3);++Sec.NumTriangles;
            }
            for(int32 I=0;I<Sec.NumVertices;++I){
                auto& V=Sec.SoftVertices[I];
                FVector3f Current(V.TangentZ);
                if(A[I].Normalize(1.e-20f)&&B[I].Normalize(1.e-20f)){
                    const auto Rot=FQuat4f::FindBetweenNormals(A[I],B[I]);
                    Current=Rot.RotateVector(Current);
                    V.TangentX=Rot.RotateVector(V.TangentX);V.TangentY=Rot.RotateVector(V.TangentY);
                }
                if(!Current.Normalize())Current=B[I];
                V.TangentZ=FVector4f(Current,V.TangentZ.W);
            }
        }
        Copy->IndexBuffer=MoveTemp(Tri);
        FMeshDescription New;
        Copy->GetMeshDescription(Source,L,New);
        PrepareBasis(New);
        auto* Info=Dest->GetLODInfo(L);
        Info->bHasBeenSimplified=false;Info->LODMaterialMap.Reset();
        Info->ReductionSettings.BaseLOD=L;
        Info->ReductionSettings.NumOfTrianglesPercentage=1.f;
        Info->ReductionSettings.NumOfVertPercentage=1.f;
        Info->ReductionSettings.MaxDeviationPercentage=0.f;
        Info->BuildSettings.bRecomputeNormals=false;Info->BuildSettings.bRecomputeTangents=false;
        Info->BuildSettings.bUseMikkTSpace=false;Info->BuildSettings.bUseHighPrecisionTangentBasis=true;
        Info->BuildSettings.bRemoveDegenerates=false;
        if(!Dest->CreateMeshDescription(L,MoveTemp(New))||!Dest->CommitMeshDescription(L))return -7;
    }
    if(Skin.IsError()||Skin.Tell()!=FitWeights.Num())return -29;
    if(Cursor!=Buffer.Num()||Split.Tell()!=Spans.Num())return -8;
    return Removed;
}

int32 UGuardPoseLibrary::CarryStatic(UStaticMesh* Dest,const FString& File)
{
    if(!IsOwn(Dest))return -1;
    auto* M=Dest->GetMeshDescription(0);
    if(!M)return -2;
    Dest->ModifyMeshDescription(0);
    int32 Changes=ApplyFit(*M,File);
    if(Changes<0)return Changes;
    FStaticMeshAttributes Attr(*M);auto P=Attr.GetVertexPositions();
    TArray<FTriangleID> Remove;
    for(auto Id:M->Triangles().GetElementIDs()){
        auto I=M->GetTriangleVertices(Id);
        FVector3d A(P[I[0]]),B(P[I[1]]),C(P[I[2]]);
        if((B-A).Cross(C-A).SizeSquared()<1.21e-14 || (P[I[1]]-P[I[0]]).Cross(P[I[2]]-P[I[0]]).SizeSquared()<1.21e-14f)Remove.Add(Id);
    }
    if(Remove.Num()){
        M->DeleteTriangles(Remove);FElementIDRemappings Map;M->Compact(Map);
    }
    PrepareBasis(*M);
    auto& Settings=Dest->GetSourceModel(0).BuildSettings;
    Settings.bRecomputeTangents=false;Settings.bRecomputeNormals=false;
    Settings.bUseHighPrecisionTangentBasis=true;
    Dest->CommitMeshDescription(0);if(File.IsEmpty())Dest->PostEditChange();
    return Changes+Remove.Num();
}
void UGuardPoseLibrary::BakeCargo(const TArray<UStaticMesh*>& Models)
{
    if(!Models.Num()||Models.Num()>6)return;
    for(auto* M:Models){
        if(!IsOwn(M))return;
        M->SetNumSourceModels(4);
        M->SetAutoComputeLODScreenSize(false);
        constexpr float Screen[4]={1.f,.38f,.16f,.063f};
        constexpr float Factor[4]={1.f,.326f,.417f,.375f};
        for(int32 L=0;L<4;++L){
            auto& SM=M->GetSourceModel(L);
            SM.ScreenSize.Default=Screen[L];
            SM.ReductionSettings.BaseLODModel=FMath::Max(0,L-1);
            SM.ReductionSettings.PercentTriangles=Factor[L];
            SM.ReductionSettings.PercentVertices=1.f;
            SM.ReductionSettings.MaxDeviation=0.f;
            if(L>0)SM.BuildSettings=M->GetSourceModel(0).BuildSettings;
        }
    }
    UStaticMesh::BatchBuild(Models,true);
    FStaticMeshCompilingManager::Get().FinishCompilation(Models);
}
