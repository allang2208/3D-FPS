#include "GuardPoseLibrary.h"
#include "MeshDescription.h"
#include "StaticMeshAttributes.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Rendering/SkeletalMeshModel.h"
#include "Rendering/SkeletalMeshLODModel.h"

#include "Misc/FileHelper.h"
#include "SkeletalMeshTypes.h"
#include "Engine/SkeletalMeshLODSettings.h"

// Remap the paired head/shoulder envelope to imported positions, including split UV corners.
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
        if(P.ContainsNaN()||Q.ContainsNaN()||Q.Size()>2.25)return -11;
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
    if(Hits.Num()<ByPoint.Num()*.965f)return -12;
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

int32 UGuardPoseLibrary::CleanSurface(UObject* Obj, int32 Lod,const FString& Patch,USkeletalMeshLODSettings* Policy)
{
    if(!Obj || !Obj->GetPathName().StartsWith(TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/")))return -1;
    USkeletalMesh* Sk=Cast<USkeletalMesh>(Obj);
    UStaticMesh* Sm=Cast<UStaticMesh>(Obj);
    if(!Sk && !Sm)return -2;
    const bool Protected=Sk&&Sk->GetMeshClothingAssets().Num();
    if(Protected&&(!Sk->GetPathName().Contains(TEXT("/FacingR1/"))||Policy||!Patch.IsEmpty()))return -3;
    auto* Mesh=Sk?Sk->GetMeshDescription(Lod):Sm->GetMeshDescription(Lod);
    if(!Mesh)return -4;
    TUniquePtr<FScopedSkeletalMeshPostEditChange> Scope;
    if(Sk)Scope=MakeUnique<FScopedSkeletalMeshPostEditChange>(Sk,true,true);
    if(Sk)Sk->ModifyMeshDescription(Lod);
    else Sm->ModifyMeshDescription(Lod);
    const int32 Fit=ApplyFit(*Mesh,Patch);
    if(Fit<0)return Fit;
    FStaticMeshAttributes A(*Mesh);
    auto P=A.GetVertexPositions();
    auto N=A.GetVertexInstanceNormals();
    auto Tx=A.GetVertexInstanceTangents();
    auto W=A.GetVertexInstanceBinormalSigns();
    TArray<FTriangleID> Bad;
    TMap<FVertexInstanceID,FVector3d> Repair;
    int32 Updates=0;
    for(FTriangleID T:Mesh->Triangles().GetElementIDs())
    {
        if(Protected){
            const FName Face=A.GetPolygonGroupMaterialSlotNames()[Mesh->GetTrianglePolygonGroup(T)];
            if(Face!=TEXT("Lining")&&Face!=TEXT("OS_TaupeWaistcoat"))continue;
        }
        const auto V=Mesh->GetTriangleVertices(T);
        const FVector3d B=FVector3d(P[V[2]])-FVector3d(P[V[0]]);
        const FVector3d C=FVector3d(P[V[1]])-FVector3d(P[V[0]]);
        const FVector3d Normal=B.Cross(C);
        if(Normal.SizeSquared()<1.e-14 || Normal.ContainsNaN()){Bad.Add(T);continue;}
        for(FVertexInstanceID ID:Mesh->GetTriangleVertexInstances(T))
        {
            if(N[ID].SizeSquared()<.8f || N[ID].ContainsNaN())
                Repair.FindOrAdd(ID,FVector3d::ZeroVector)+=Normal;
        }
    }
    for(const auto& Pair:Repair)
    {
        FVector3f D=FVector3f(Pair.Value.GetSafeNormal(1.e-19));
        if(D.IsNearlyZero())continue;
        auto ID=Pair.Key;
        N[ID]=D;
        auto X=Tx[ID]-D*D.Dot(Tx[ID]);
        if(!X.Normalize()||X.ContainsNaN()){FVector3f Y;D.FindBestAxisVectors(X,Y);}
        Tx[ID]=X;
        if(FMath::Abs(W[ID])<.5f)W[ID]=1.f;
        ++Updates;
    }
    if(Bad.Num()){
        Mesh->DeleteTriangles(Bad);
        FElementIDRemappings Remap;
        Mesh->Compact(Remap);
    }
    if(Bad.Num()+Updates+Fit){
        if(Sk){if(!Sk->CommitMeshDescription(Lod))return -5;}
        else Sm->CommitMeshDescription(Lod);
        if(Sm)Sm->PostEditChange();
    }
    if(Sk&&Policy){
        if(Sk->GetLODNum()!=3)return -8;
        Sk->SetLODSettings(Policy);
        Policy->SetLODSettingsToMesh(Sk);
        for(int32 Index=1;Index<3;++Index)Sk->GetLODInfo(Index)->bHasBeenSimplified=true;
    }
    UE_LOG(LogTemp,Display,TEXT("WARD_CLEAN %s LOD%d removed=%d normals=%d fitted=%d"),*Obj->GetName(),Lod,Bad.Num(),Updates,Fit);
    return Updates+Bad.Num()+Fit;
}
void UGuardPoseLibrary::FreeBatch()
{
    if(IsRunningCommandlet()){
        FlushAsyncLoading();
        CollectGarbage(RF_NoFlags,true);
    }
}




// A hand-made distance level is preferable to spending almost the entire far budget on individual stitches.
int32 UGuardPoseLibrary::TailorDistance(USkeletalMesh* Gear,bool Gloves,float Rise,float WaistZ)
{
    if(!Gear||!Gear->GetPathName().StartsWith(TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/")))return -1;
    if(Gear->GetLODNum()!=3||Gear->GetMeshClothingAssets().Num())return -2;
    FScopedSkeletalMeshPostEditChange Scope(Gear,true,true);
    int32 Count=0;
    if(Gloves)
    {
        // Generic filter also serves the field trousers and boots whose tiny thread geometry
        // survives automatic edge locking at the expense of the main shell.
        const bool Trousers=WaistZ==-1.f;
        const bool Boots=WaistZ==-2.f;
        const int32 ThreadSlot=Trousers?4:Boots?7:5;
        auto& Model=Gear->GetImportedModel()->LODModels[1];
        TUniquePtr<FSkeletalMeshLODModel> Mid(FSkeletalMeshLODModel::CreateCopy(&Model));
        // Repack before conversion. The imported description contains split UV seams and stale adjacency.
        TArray<uint32> Keep;
        int32 ThreadFaces=0;
        for(auto& Sec:Mid->Sections){

            const uint32 Start=Sec.BaseIndex;
            Sec.BaseIndex=Keep.Num();
            if(Sec.MaterialIndex==ThreadSlot){
                ThreadFaces+=Sec.NumTriangles;
                Sec.NumTriangles=0;
            }else{
                Keep.Append(Mid->IndexBuffer.GetData()+Start,Sec.NumTriangles*3);
            }
        }
        if(ThreadFaces<32)return -3;
        Mid->IndexBuffer=MoveTemp(Keep);
        FMeshDescription New;
        Mid->GetMeshDescription(Gear,1,New);
        FStaticMeshAttributes Attr(New);
        auto Slots=Attr.GetPolygonGroupMaterialSlotNames();
        TArray<FTriangleID> Bad;
        int32 Knit=0;
        for(const auto T:New.Triangles().GetElementIDs()){
            const FName Slot=Slots[New.GetTrianglePolygonGroup(T)];
            if(Slot==Gear->GetMaterials()[ThreadSlot].MaterialSlotName) Bad.Add(T);
            if(Slot==Gear->GetMaterials()[0].MaterialSlotName)++Knit;
        }
        if(Bad.Num()!=0||Knit<100)return -3;
        Count=ThreadFaces;
        Gear->SetLODSettings(nullptr);
        auto* Info=Gear->GetLODInfo(2);
        Info->bHasBeenSimplified=false;
        Info->LODMaterialMap.Reset();
        Info->ReductionSettings.BaseLOD=2;
        Info->ReductionSettings.NumOfTrianglesPercentage=1.f;
        Info->ReductionSettings.NumOfVertPercentage=1.f;
        Info->ReductionSettings.MaxDeviationPercentage=0.f;
        if(!Gear->CreateMeshDescription(2,MoveTemp(New))||!Gear->CommitMeshDescription(2))return -4;
    }
    else
    {
        // Leave the lateral seam and back of the belt untouched, turn the centre front under the cuirass.
        for(int32 L=0;L<3;++L){
            FMeshDescription* M=Gear->GetMeshDescription(L);
            if(!M && L>0 && Gear->GetLODInfo(L)->bHasBeenSimplified)continue;
            if(!M)return -5;
            Gear->ModifyMeshDescription(L);
            FStaticMeshAttributes Attr(*M);
            auto P=Attr.GetVertexPositions();auto Normals=Attr.GetVertexInstanceNormals();auto Tangents=Attr.GetVertexInstanceTangents();
            auto Move=[&](const FVector3f& V){
                float Falloff=FMath::SmoothStep(0.f,1.f,(V.Z-WaistZ+6.f)/5.7f) * FMath::SmoothStep(0.f,1.f,(V.Y-2.f)/5.f) * FMath::SmoothStep(0.f,1.f,(11.f-FMath::Abs(V.X))/6.5f);
                return V+Falloff*FVector3f(0.f,-.44f,Rise);
            };
            for(auto V:M->Vertices().GetElementIDs()){
                const FVector3f A=P[V];
                auto Q=Move(A);if((Q-A).Size()<.0001f)continue;
                FVector3f U=Move(A+FVector3f(.02f,0,0))-Move(A-FVector3f(.02f,0,0));
                FVector3f B=Move(A+FVector3f(0,.02f,0))-Move(A-FVector3f(0,.02f,0));
                FVector3f H=Move(A+FVector3f(0,0,.02f))-Move(A-FVector3f(0,0,.02f));
                for(auto ID:M->GetVertexVertexInstanceIDs(V)){
                    const FVector3f N=Normals[ID], T=Tangents[ID];
                    Normals[ID]=(N.X*B.Cross(H)+N.Y*H.Cross(U)+N.Z*U.Cross(B)).GetSafeNormal(1.e-14f);
                    Tangents[ID]=(T.X*U+T.Y*B+T.Z*H).GetSafeNormal(1.e-14f);
                }
                P[V]=Q;++Count;
            }
            if(!Gear->CommitMeshDescription(L))return -6;
        }
    }
    return Count;
}




#include "SkeletalMeshAttributes.h"
#include "BoneWeights.h"

int32 UGuardPoseLibrary::ClothSections(USkeletalMesh* Gear)
{
    if(!Gear||!Gear->GetImportedModel())return -1;
    int32 Count=0;
    for(const auto& L:Gear->GetImportedModel()->LODModels)
        for(auto& Sec:L.Sections)if(Sec.HasClothingData())++Count;
    return Count;
}

// Only change rest positions and weights of existing vertices. No section/triangle renumbering on Chaos pieces.
int32 UGuardPoseLibrary::TailorRobe(USkeletalMesh* Gear,bool Blue,bool Kaitlin)
{
    if(!Gear||!Gear->GetPathName().StartsWith(TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/")))return -1;
    const auto& Ref=Gear->GetRefSkeleton();
    TArray<FTransform> Pose=Ref.GetRefBonePose();
    for(int32 Index=1;Index<Pose.Num();++Index)Pose[Index]*=Pose[Ref.GetParentIndex(Index)];
    const int32 H=Ref.FindBoneIndex(TEXT("pelvis")),N=Ref.FindBoneIndex(TEXT("neck_01"));
    const int32 TL=Ref.FindBoneIndex(TEXT("thigh_l")),TR=Ref.FindBoneIndex(TEXT("thigh_r"));
    const int32 CL=Ref.FindBoneIndex(TEXT("calf_l")),CR=Ref.FindBoneIndex(TEXT("calf_r"));
    if(FMath::Min3(H,N,TL)<0 || FMath::Min3(TR,CL,CR)<0)return -2;
    const auto Neck=FVector3f(Pose[N].GetTranslation());
    const auto Waist=FVector3f(Pose[H].GetTranslation());
    const float Knee=Pose[CL].GetTranslation().Z;
    const float Hip=Pose[TL].GetTranslation().Z;
    FScopedSkeletalMeshPostEditChange Scope(Gear,true,true);
    int32 Changed=0;
    auto S=[](float A,float B,float X){return FMath::SmoothStep(A,B,X);};
    for(int32 L=0;L<Gear->GetLODNum();++L){
        if(L>0&&Gear->GetLODInfo(L)->bHasBeenSimplified)continue;
        FMeshDescription* Mesh=Gear->GetMeshDescription(L);
        if(!Mesh){if(L==0)return -3;continue;}
        Gear->ModifyMeshDescription(L);
        FSkeletalMeshAttributes A(*Mesh);
        auto P=A.GetVertexPositions(); auto Skin=A.GetVertexSkinWeights();
        auto Slots=A.GetPolygonGroupMaterialSlotNames();
        TSet<FVertexID> Skirt;
        for(auto T:Mesh->Triangles().GetElementIDs()){
            const auto ID=Mesh->GetTrianglePolygonGroup(T);
            FName Slot=Slots[ID];
            if(Slot==TEXT("RobeSkirt")||Slot==TEXT("RobeSimulationProxy")){
                for(auto V:Mesh->GetTriangleVertices(T))Skirt.Add(V);
            }
        }
        if(Blue&&L==0&&Skirt.Num()<100)return -4;
        for(auto V:Mesh->Vertices().GetElementIDs()){
            FVector3f Pt=P[V];
            if(Blue&&Skirt.Contains(V)&&Pt.Z<99.0f){
                const float Z=Pt.Z;
                const float Hem=1.f-S(Knee-26.f,Knee+4.f,Z);
                const float Half=10.f+5.6f*Hem;
                const float Left=S(-Half,Half,Pt.X);
                const float Center=1.f-S(0.f,11.f+Hem*2.f,FMath::Abs(Pt.X));
                const float Leg=FMath::Pow(1.f-S(Hip-10.f,96.5f,Z),.7f)*(.98f-(.052f+.081f*Hem)*Center);
                const float Calf=(1.f-S(Knee-16.f,Knee+5.f,Z))*(.64f-.14f*Center);
                TArray<UE::AnimationCore::FBoneWeight> Weights;
                auto Add=[&](int32 Id,float Weight){if(Weight>.00005f)Weights.Emplace(Id,Weight);};
                if(Leg>0.f){
                    Add(H,1.f-Leg);
                    Add(TL,Leg*(1.f-Calf)*Left);Add(TR,Leg*(1.f-Calf)*(1.f-Left));
                    Add(CL,Leg*Calf*Left);Add(CR,Leg*Calf*(1.f-Left));
                    Skin.Set(V,Weights);
                }
                // Ease tapers at the waist seam, and at the existing embroidered lower border.
                float Ease=S(16.f,47.f,Z)*(1.f-S(86.f,100.f,Z));
                Pt.X+=(Pt.X-Waist.X)*Ease*(Kaitlin?.119f:.091f);
                Pt.Y+=(Pt.Y-Waist.Y)*Ease*(Kaitlin?.185f:.155f);
                P[V]=Pt;
                ++Changed;
            }
            const auto D=Pt-Neck;
            const float R=FMath::Sqrt(D.X*D.X+D.Y*D.Y);
            if(R<.1f||R>14.5f||D.Z<-7.5f||D.Z>6.f)continue;
            const float Shell=S(2.f,4.f,R)*(1.f-S(8.5f,14.5f,R))*S(-7.5f,-2.f,D.Z)*(1.f-S(3.7f,6.f,D.Z));
            const float Extend=(Blue?(Kaitlin?1.16f:.54f):.59f)*Shell;
            Pt+=FVector3f(D.X/R,D.Y/R,.39f)*Extend;
            P[V]=Pt;
            ++Changed;
        }
        if(!Gear->CommitMeshDescription(L))return -5;
    }
    return Changed;
}









// Imported fabric stitch corners may be smaller than Mikk's tolerance. Preserve the authored UV split and tangent sign.
int32 UGuardPoseLibrary::NormalFrame(USkeletalMesh* Gear,int32 Level)
{
    if(!Gear)return -1;
    const bool LastBlue=Gear->GetPathName().Contains(TEXT("/Wardrobe20261226/FinishR5/Blue/"));
    if(!LastBlue&&(!Gear->GetPathName().Contains(TEXT("/Wardrobe20261226/NormalsR3/"))||Gear->GetMeshClothingAssets().Num()))return -1;
    auto* Mesh=Gear->GetMeshDescription(Level);
    if(!Mesh)return -2;
    FScopedSkeletalMeshPostEditChange Scope(Gear,true,true);
    Gear->ModifyMeshDescription(Level);
    auto* Info=Gear->GetLODInfo(Level);
    auto& Settings=Info->BuildSettings;
    Settings.bRecomputeNormals=false;
    Settings.bRecomputeTangents=false;
    Settings.bUseMikkTSpace=false;
    Settings.bComputeWeightedNormals=false;
    Settings.bUseHighPrecisionTangentBasis=true;
    FStaticMeshAttributes A(*Mesh);
    auto P=A.GetVertexPositions();auto N=A.GetVertexInstanceNormals();
    auto T=A.GetVertexInstanceTangents();auto W=A.GetVertexInstanceBinormalSigns();auto UV=A.GetVertexInstanceUVs();
    int32 Fixed=0;
    for(auto Face:Mesh->Triangles().GetElementIDs()){
        auto V=Mesh->GetTriangleVertices(Face);
        auto Ids=Mesh->GetTriangleVertexInstances(Face);
        FVector3d D1=FVector3d(P[V[1]])-FVector3d(P[V[0]]);
        FVector3d D2=FVector3d(P[V[2]])-FVector3d(P[V[0]]);
        auto FN=FVector3f(D2.Cross(D1).GetSafeNormal(1.e-24));
        if(FN.IsNearlyZero())continue;
        FVector2d A0(UV.Get(Ids[0],0)),B0(UV.Get(Ids[1],0)),C0(UV.Get(Ids[2],0));
        B0-=A0;C0-=A0;
        const double Det=B0.X*C0.Y-B0.Y*C0.X;
        const FVector3f FT=FVector3f(((D1*C0.Y-D2*B0.Y)*(Det<0.?-1.:1.)).GetSafeNormal(1.e-25));
        for(auto I:Ids){
            auto Z=N[I];
            if(Z.ContainsNaN()||Z.SizeSquared()<.25f){Z=FN;++Fixed;}
            Z.Normalize();
            FVector3f X=T[I];
            X-=Z*Z.Dot(X);
            if(X.ContainsNaN()||!X.Normalize()){
                X=FT-Z*Z.Dot(FT);
                if(!X.Normalize()){FVector3f Y;Z.FindBestAxisVectors(X,Y);}
            }
            N[I]=Z;T[I]=X;
            W[I]=FMath::Abs(W[I])>.5f?FMath::Sign(W[I]):(Det>0.?-1.f:1.f);
        }
    }
    if(!Gear->CommitMeshDescription(Level))return -3;
    return Fixed;
}


int32 UGuardPoseLibrary::ReinforceSleeve(USkeletalMesh* Gear,FName MaterialName,bool LeftArm,bool RightArm)
{
    if(!Gear || !(Gear->GetPathName().Contains(TEXT("/Wardrobe20261226/InsetR4/")) || Gear->GetPathName().Contains(TEXT("/Wardrobe20261226/LevelsR5/Wear/SK_Final_Wool_"))))return -1;
    FScopedSkeletalMeshPostEditChange Scope(Gear,true,true);
    const auto& Ref=Gear->GetRefSkeleton();
    TArray<FTransform> J=Ref.GetRefBonePose();
    for(int32 I=1;I<J.Num();++I)J[I]*=J[Ref.GetParentIndex(I)];
    int32 Count=0;
    for(int32 L=0;L<Gear->GetLODNum();++L){
        if(L>0&&Gear->GetLODInfo(L)->bHasBeenSimplified)continue;
        FMeshDescription* Mesh=Gear->GetMeshDescription(L);
        if(!Mesh){if(L==0)return -2;continue;}
        Gear->ModifyMeshDescription(L);
        FSkeletalMeshAttributes Attr(*Mesh);
        auto Names=Attr.GetPolygonGroupMaterialSlotNames();
        int32 Group=-1;
        for(FPolygonGroupID G:Mesh->PolygonGroups().GetElementIDs())
            if(Names[G]==MaterialName)Group=G.GetValue();
        if(Group<0)return -3;
        auto P=Attr.GetVertexPositions();auto N=Attr.GetVertexInstanceNormals();auto T=Attr.GetVertexInstanceTangents();
        auto UV=Attr.GetVertexInstanceUVs();auto W=Attr.GetVertexInstanceBinormalSigns();auto C=Attr.GetVertexInstanceColors();
        auto Skin=Attr.GetVertexSkinWeights();
        for(int32 Side=0;Side<2;++Side){
            if((Side==0&&!LeftArm)||(Side==1&&!RightArm))continue;
            const int32 Arm=Ref.FindBoneIndex(Side==0?TEXT("lowerarm_l"):TEXT("lowerarm_r"));
            const int32 Hand=Ref.FindBoneIndex(Side==0?TEXT("hand_l"):TEXT("hand_r"));
            if(Arm<0||Hand<0)return -4;
            const FVector3f A(J[Arm].GetTranslation()),B(J[Hand].GetTranslation());
            const FVector3f Z=(B-A).GetSafeNormal();
            FVector3f X,Y;
            Z.FindBestAxisVectors(X,Y);
            Y=Z.Cross(X);
            const int32 Sides=20-4*L;
            const float Depth[]={-1.7f,-.65f,1.6f,5.4f,9.2f,14.5f,19.f,(B-A).Size()-2.6f,(B-A).Size()-.2f,(B-A).Size()+.72f};
            const float Radius[]={1.55f,2.75f,3.05f,3.17f,3.04f,2.49f,2.05f,1.84f,1.65f,1.21f};
            auto Add=[&](FVector3f Pos,FVector3f Normal,FVector3f Tangent,FVector2f Tex){
                FVertexID V=Mesh->CreateVertex();P[V]=Pos;
                TArray<UE::AnimationCore::FBoneWeight> Pair;
                Pair.Emplace(Arm,1.f);
                Skin.Set(V,Pair);
                auto VI=Mesh->CreateVertexInstance(V);
                N[VI]=Normal;T[VI]=Tangent;W[VI]=1.f;UV.Set(VI,0,Tex);
                if(C.IsValid())C[VI]=FVector4f(1.f,1.f,1.f,1.f);
                return VI;
            };
            auto Face=[&](FVertexInstanceID I,FVertexInstanceID K,FVertexInstanceID H){
                const FVertexInstanceID Corners[]={I,K,H};
                Mesh->CreateTriangle(FPolygonGroupID(Group),MakeArrayView(Corners));++Count;
            };
            TArray<FVertexInstanceID> Rings;
            for(int32 Ring=0;Ring<10;++Ring){
                for(int32 M=0;M<=Sides;++M){
                    float Theta=2.f*PI*float(M%Sides)/Sides;
                    const FVector3f R=X*FMath::Cos(Theta)+Y*FMath::Sin(Theta);
                    const int32 I=Rings.Add(Add(A+Z*Depth[Ring]+R*Radius[Ring],R,Z.Cross(R),FVector2f(float(M)/Sides,Depth[Ring]/16.f)));
                    if(Ring>0&&M>0){
                        Face(Rings[I-Sides-2],Rings[I],Rings[I-Sides-1]);
                        Face(Rings[I-Sides-2],Rings[I-1],Rings[I]);
                    }
                }
            }
            for(int32 End=0;End<2;++End){
                const int32 R=9*End;
                auto V=Add(A+Z*(Depth[R]+(End?.30f:-.30f)),End?Z:-Z,X,FVector2f(.5f,Depth[R]/16.f+(End?.02f:-.02f)));
                for(int32 M=0;M<Sides;++M){
                    int32 I=R*(Sides+1)+M;
                    Face(V,Rings[I+End],Rings[I+1-End]);
                }
            }
        }
        if(!Gear->CommitMeshDescription(L))return -5;
    }
    return Count;
}



int32 UGuardPoseLibrary::CopyAuthoredLevels(USkeletalMesh* Gear,USkeletalMesh* From)
{
    if(!Gear||!From||!Gear->GetPathName().Contains(TEXT("/Wardrobe20261226/LevelsR5/"))||Gear->GetSkeleton()!=From->GetSkeleton())return -1;
    if(Gear->GetLODNum()!=3||From->GetLODNum()!=3)return -2;
    FScopedSkeletalMeshPostEditChange Scope(Gear,true,true);
    Gear->SetLODSettings(nullptr);
    int32 Faces=0;
    for(int32 L=1;L<=2;++L){
        auto& Source=From->GetImportedModel()->LODModels[L];
        if(Source.HasClothData())return -3;
        FMeshDescription Level;
        Source.GetMeshDescription(From,L,Level);
        Faces+=Level.Triangles().Num();
        auto* Info=Gear->GetLODInfo(L);
        Info->bHasBeenSimplified=false;
        Info->LODMaterialMap.Reset();
        Info->ReductionSettings.BaseLOD=L;
        Info->ReductionSettings.NumOfTrianglesPercentage=1.f;
        Info->ReductionSettings.NumOfVertPercentage=1.f;
        Info->ReductionSettings.MaxDeviationPercentage=0.f;
        Info->BuildSettings.bRecomputeNormals=false;
        Info->BuildSettings.bRecomputeTangents=false;
        Info->BuildSettings.bUseMikkTSpace=false;
        Info->BuildSettings.bUseHighPrecisionTangentBasis=true;
        if(!Gear->CreateMeshDescription(L,MoveTemp(Level))||!Gear->CommitMeshDescription(L))return -4;
    }
    return Faces;
}



int32 UGuardPoseLibrary::RepairDistanceFans(USkeletalMesh* Gear,USkeletalMesh* Source)
{
    if(!Gear||!Source||!Gear->GetPathName().Contains(TEXT("/Wardrobe20261226/FinishR5/Edge/"))||Gear->GetSkeleton()!=Source->GetSkeleton())return -1;
    FScopedSkeletalMeshPostEditChange Scope(Gear,true,true);
    Gear->SetLODSettings(nullptr);
    int32 Removed=0;
    for(int32 L=1;L<3;++L){
        const auto& Prior=Source->GetImportedModel()->LODModels[L];
        if(Prior.HasClothData())return -2;
        TUniquePtr<FSkeletalMeshLODModel> Mid(FSkeletalMeshLODModel::CreateCopy(&Prior));
        TArray<uint32> Good;
        for(auto& Sec:Mid->Sections){
            const uint32 First=Sec.BaseIndex;
            const uint32 Total=Sec.NumTriangles;
            Sec.BaseIndex=Good.Num();
            Sec.NumTriangles=0;
            for(uint32 F=0;F<Total;++F){
                const auto* Id=Mid->IndexBuffer.GetData()+First+3*F;
                auto Pos=[&](int32 C){return FVector3d(Sec.SoftVertices[Id[C]-Sec.BaseVertexIndex].Position);};
                if((Pos(1)-Pos(0)).Cross(Pos(2)-Pos(0)).SizeSquared()<1.e-14){++Removed;continue;}
                Good.Append(Id,3);++Sec.NumTriangles;
            }
        }
        Mid->IndexBuffer=MoveTemp(Good);
        FMeshDescription M;
        Mid->GetMeshDescription(Gear,L,M);
        auto* Info=Gear->GetLODInfo(L);
        Info->bHasBeenSimplified=false;
        Info->LODMaterialMap.Reset();
        Info->ReductionSettings.BaseLOD=L;
        Info->ReductionSettings.NumOfTrianglesPercentage=1.f;
        Info->ReductionSettings.NumOfVertPercentage=1.f;
        Info->ReductionSettings.MaxDeviationPercentage=0.f;
        Info->BuildSettings.bRecomputeNormals=false;
        Info->BuildSettings.bRecomputeTangents=false;
        Info->BuildSettings.bUseMikkTSpace=false;
        Info->BuildSettings.bUseHighPrecisionTangentBasis=true;
        if(!Gear->CreateMeshDescription(L,MoveTemp(M))||!Gear->CommitMeshDescription(L))return -3;
    }
    return Removed;
}
