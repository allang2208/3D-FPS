// Included inside the WITH_EDITOR BlueSleeveReview namespace. Config ablations
// are confined to constructing the second preview instance. No package save.
namespace HemStudy
{
static void Describe(const USkeletalMesh* Mesh,const TCHAR* Role)
{
    for(auto* Asset:Mesh->GetMeshClothingAssets())
    {
        const auto* Cloth=Cast<UClothingAssetCommon>(Asset);
        if(!Cloth||Cloth->LodData.IsEmpty())continue;
        const auto* C=Cloth->GetClothConfig<UChaosClothConfig>();
        const auto* S=Cloth->GetClothConfig<UChaosClothSharedSimConfig>();
        if(!C||!S)continue;
        const auto& Phys=Cloth->LodData[0].PhysicalMeshData;
        UE_LOG(LogTemp,Display,TEXT("HEM_SPEC %s %s count=%d fixed=%d tris=%d selfset=%d iter=%d max=%d sub=%d spheres=%d radius=%.3f self=%d ccd=%d bend=%d thickness=%.4f density=%.3f damping=%.4f local=%.3f ref=%d"),
            Role,*Mesh->GetName(),Phys.Vertices.Num(),Phys.NumFixedVerts,Phys.Indices.Num()/3,Phys.SelfCollisionVertexSet.Num(),S->IterationCount,
            S->MaxIterationCount,S->SubdivisionCount,int32(C->bUseSelfCollisionSpheres),C->SelfCollisionSphereRadius,int32(C->bUseSelfCollisions),
            int32(C->bUseCCD),int32(C->bUseBendingElements),C->CollisionThickness,C->Density,C->DampingCoefficient,C->LocalDampingCoefficient,Cloth->ReferenceBoneIndex);
        if(const UPhysicsAsset* PhysAsset=Cloth->PhysicsAsset.Get())
        {
            for(const auto& Setup:PhysAsset->SkeletalBodySetups)
            {
                if(!Setup)continue;
                const auto& G=Setup->AggGeom;
                UE_LOG(LogTemp,Display,TEXT("HEM_BODY %s %s spheres=%d capsules=%d tapered=%d boxes=%d convex=%d"),
                    Role,*Setup->BoneName.ToString(),G.SphereElems.Num(),G.SphylElems.Num(),G.TaperedCapsuleElems.Num(),G.BoxElems.Num(),G.ConvexElems.Num());
            }
        }
    }
}

// Build a conservative cover in the SAME bone frame. A capsule is the convex
// hull of two endpoint balls, so containment of both balls covers the full
// original shape for any pose of that bone, including intermediate CCD poses.
static bool Cover(const TArray<FKSphylElem>& In,TArray<FKSphylElem>& Out)
{
    if(In.IsEmpty())return false;
    if(In.Num()==1){Out.Add(In[0]);return true;}
    struct FBall{FVector Center;double Radius;};
    TArray<FBall> Balls;
    for(const auto& C:In)
    {
        const FVector D=C.Rotation.RotateVector(FVector::UpVector)*(.5*C.Length);
        Balls.Add({C.Center-D,C.Radius});Balls.Add({C.Center+D,C.Radius});
    }
    // Search axes along the section centres and extremities. For each, fit
    // a minimal enclosing circle to projected balls then shorten its axis
    // until an endpoint on each side would cease to fit.
    double Best=DBL_MAX;
    FKSphylElem Result;
    auto Attempt=[&](const FVector& A,const FVector& B)
    {
        const FVector Axis=(B-A).GetSafeNormal();
        if(Axis.IsNearlyZero())return;
        FVector U,V;Axis.FindBestAxisVectors(U,V);
        FVector Center=A;
        auto Required=[&](FVector X)
        {
            double R=0.;
            for(const auto& Ball:Balls)R=FMath::Max(R,Ball.Radius+FVector::VectorPlaneProject(Ball.Center-X,Axis).Size());
            return R;
        };
        double Radius=Required(Center);
        for(double H=8.;H>.00001;H*=.5)
            for(int32 Pass=0;Pass<5;++Pass)
            {
                const FVector Base=Center;
                for(const auto& Offset:{U,-U,V,-V,U+V,U-V,-U+V,-U-V})
                {
                    const double R=Required(Base+H*Offset);
                    if(R<Radius){Radius=R;Center=Base+H*Offset;}
                }
            }
        double Lo=DBL_MAX,Hi=-DBL_MAX;
        for(const auto& Ball:Balls)
        {
            const FVector Delta=Ball.Center-Center;
            const double T=Delta.Dot(Axis);
            const double Slack=FMath::Sqrt(FMath::Max(0.,FMath::Square(Radius-Ball.Radius)-(Delta-T*Axis).SizeSquared()));
            Lo=FMath::Min(Lo,T+Slack);
            Hi=FMath::Max(Hi,T-Slack);
        }
        const double Length=FMath::Max(0.,Hi-Lo);
        const double Volume=Radius*Radius*(Length+4.*Radius/3.);
        if(Volume<Best)
        {
            Best=Volume;
            Result=In[0];
            Result.Center=Center+Axis*((Lo+Hi)*.5);
            Result.Rotation=FRotationMatrix::MakeFromZ(Axis).Rotator();
            Result.Length=float(Length);
            Result.Radius=float(Radius+.001);
        }
    };
    for(int32 I=0;I<Balls.Num();++I)for(int32 J=0;J<I;++J)Attempt(Balls[I].Center,Balls[J].Center);
    for(int32 I=0;I<In.Num();++I)for(int32 J=0;J<I;++J)Attempt(In[I].Center,In[J].Center);
    if(Best==DBL_MAX)return false;
    const FVector Half=Result.Rotation.RotateVector(FVector::UpVector)*(.5*Result.Length);
    for(const auto& Ball:Balls)
        if(FMath::PointDistToSegment(Ball.Center,Result.Center-Half,Result.Center+Half)+Ball.Radius>Result.Radius)return false;
    Out.Add(Result);
    return true;
}

static bool Fit(UPhysicsAsset& Physics,const FString& Cut)
{
    const bool PreserveWaist=Cut==TEXT("Cover46");
    const bool PreserveHands=Cut==TEXT("Cover48")||Cut==TEXT("Cover54");
    const bool PreserveForearms=Cut==TEXT("Cover54");
    int32 OldCount=0,NewCount=0;
    for(USkeletalBodySetup* Body:Physics.SkeletalBodySetups)
    {
        auto& Shapes=Body->AggGeom.SphylElems;
        const FString Bone=Body->BoneName.ToString();
        // The spine_02 stack touches the high part of the skirt in crouch.
        // Keep its six native spheres in the shipping cut.
        const bool Spine=(!PreserveWaist&&Bone==TEXT("spine_02"))||Bone==TEXT("spine_04");
        const bool Upper=Bone==TEXT("upperarm_l")||Bone==TEXT("upperarm_r");
        const bool Lower=Bone==TEXT("lowerarm_l")||Bone==TEXT("lowerarm_r");
        const bool Hand=Bone==TEXT("hand_l")||Bone==TEXT("hand_r");
        OldCount+=Shapes.Num();
        if(Spine||Upper||(Lower&&!PreserveForearms)||(Hand&&!PreserveHands))
        {
            if(Shapes.Num()!=(Spine?6:Upper?3:4))return false;
            TArray<FKSphylElem> Fitted;
            if(Spine)
            {
                // Each of the three sections consists of a left/right pair.
                for(int32 K=0;K<2;++K)
                    if(!Cover({Shapes[K],Shapes[K+2],Shapes[K+4]},Fitted))return false;
            }
            else if(!Cover(Shapes,Fitted))return false;
            UE_LOG(LogTemp,Display,TEXT("HEM_FIT %s %d -> %d radius=%.4f length=%.4f"),
                *Bone,Shapes.Num(),Fitted.Num(),Fitted[0].Radius,Fitted[0].Length);
            Shapes=MoveTemp(Fitted);
        }
        NewCount+=Shapes.Num();
    }
    UE_LOG(LogTemp,Display,TEXT("HEM_CAPSULES old=%d new=%d"),OldCount,NewCount);
    return OldCount==66&&NewCount==42+(PreserveHands?6:0)+(PreserveForearms?6:0)+(PreserveWaist?4:0);
}

static const TCHAR* Legacy=TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/Contact27/Hip02/SK_Blue_Kaitlin_owner.SK_Blue_Kaitlin_owner");
static const TCHAR* Folder=TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/KaitlinHem01/");
static FString CandidatePath(const FString& Cut)
{
    if(Cut!=TEXT("Cover42")&&Cut!=TEXT("Cover46")&&Cut!=TEXT("Cover48")&&Cut!=TEXT("Cover54"))return FString();
    const FString Name=TEXT("SK_Blue_Kaitlin_Owner_")+Cut;
    return FString(Folder)+Name+TEXT(".")+Name;
}

static int32 Publish(const FString& Cut)
{
    const FString Path=CandidatePath(Cut);
    if(Path.IsEmpty())return 74;
    const FString Package=FPackageName::ObjectPathToPackageName(Path);
    const FString File=FPackageName::LongPackageNameToFilename(Package,FPackageName::GetAssetPackageExtension());
    if(FPackageName::DoesPackageExist(Package)||IFileManager::Get().FileExists(*File))return 75;
    auto* Mesh=LoadObject<USkeletalMesh>(nullptr,Legacy);
    if(!Mesh||Mesh->GetMeshClothingAssets().Num()!=1)return 76;
    FAssetCompilingManager::Get().FinishAllCompilation();
    UPackage* Pkg=CreatePackage(*Package);
    Pkg->FullyLoad();
    auto* Copy=DuplicateObject<USkeletalMesh>(Mesh,Pkg,FName(*FPackageName::GetShortName(Package)));
    if(!Copy||Copy->GetMeshClothingAssets().Num()!=1)return 77;
    Copy->SetFlags(RF_Public|RF_Standalone);
    FAssetCompilingManager::Get().FinishAllCompilation();
    auto* Cloth=Cast<UClothingAssetCommon>(Copy->GetMeshClothingAssets()[0]);
    if(!Cloth||Cloth->GetOutermost()!=Pkg||!Cloth->PhysicsAsset||Cloth->LodData.IsEmpty()||
        Cloth->LodData[0].PhysicalMeshData.Vertices.Num()!=1920)return 78;
    auto* Physics=DuplicateObject<UPhysicsAsset>(Cloth->PhysicsAsset.Get(),Copy,TEXT("KaitlinSkirtBodyCover"));
    if(!Physics||Physics->GetOutermost()!=Pkg)return 79;
    for(const auto& Setup:Physics->SkeletalBodySetups)if(!Setup||Setup->GetOutermost()!=Pkg)return 80;
    Physics->SetPreviewMesh(Copy,false);
    if(!Fit(*Physics,Cut))return 81;
    Cloth->PhysicsAsset=Physics;
    Physics->UpdateBodySetupIndexMap();
    IFileManager::Get().MakeDirectory(*FPaths::GetPath(File),true);
    FSavePackageArgs Save;
    Save.TopLevelFlags=RF_Public|RF_Standalone;
    Save.SaveFlags=SAVE_NoError;
    if(!UPackage::SavePackage(Pkg,Copy,*File,Save))return 82;
    UE_LOG(LogTemp,Display,TEXT("HEM_SAVED %s"),*Path);
    return 0;
}

static bool Verify(const USkeletalMesh* MeshA,const USkeletalMesh* MeshB)
{
    if(!MeshA||!MeshB||MeshA==MeshB||MeshA->GetSkeleton()!=MeshB->GetSkeleton()||
        MeshA->GetMaterials().Num()!=MeshB->GetMaterials().Num()||
        MeshA->GetMeshClothingAssets().Num()!=1||MeshB->GetMeshClothingAssets().Num()!=1)return false;
    for(int32 I=0;I<MeshA->GetMaterials().Num();++I)
    {
        const auto& A=MeshA->GetMaterials()[I];const auto& B=MeshB->GetMaterials()[I];
        if(A.MaterialSlotName!=B.MaterialSlotName||A.MaterialInterface!=B.MaterialInterface)return false;
    }
    const auto *RA=MeshA->GetResourceForRendering(),*RB=MeshB->GetResourceForRendering();
    if(!RA||!RB||RA->LODRenderData.Num()!=RB->LODRenderData.Num())return false;
    for(int32 Lod=0;Lod<RA->LODRenderData.Num();++Lod)
    {
        const auto& A=RA->LODRenderData[Lod];const auto& B=RB->LODRenderData[Lod];
        if(A.GetNumVertices()!=B.GetNumVertices()||A.RenderSections.Num()!=B.RenderSections.Num())return false;
        for(int32 S=0;S<A.RenderSections.Num();++S)
        {
            const auto& L=A.RenderSections[S];const auto& R=B.RenderSections[S];
            if(L.NumTriangles!=R.NumTriangles||L.MaterialIndex!=R.MaterialIndex||
                L.CorrespondClothAssetIndex!=R.CorrespondClothAssetIndex)return false;
        }
        UE_LOG(LogTemp,Display,TEXT("HEM_RENDER lod=%d vertices=%d sections=%d"),Lod,A.GetNumVertices(),A.RenderSections.Num());
    }
    const auto* Old=Cast<UClothingAssetCommon>(MeshA->GetMeshClothingAssets()[0]);
    const auto* New=Cast<UClothingAssetCommon>(MeshB->GetMeshClothingAssets()[0]);
    if(!Old||!New||Old==New||!Old->PhysicsAsset||!New->PhysicsAsset||
        Old->LodData.IsEmpty()||New->LodData.IsEmpty()||New->GetOutermost()!=MeshB->GetOutermost()||
        New->PhysicsAsset->GetOutermost()!=MeshB->GetOutermost())return false;
    const auto& A=Old->LodData[0].PhysicalMeshData;
    const auto& B=New->LodData[0].PhysicalMeshData;
    if(A.Vertices!=B.Vertices||A.Indices!=B.Indices||A.Normals!=B.Normals||A.WeightMaps.Num()!=B.WeightMaps.Num()||
        A.BoneData.Num()!=B.BoneData.Num()||A.SelfCollisionVertexSet.Num()!=B.SelfCollisionVertexSet.Num())return false;
    for(const auto V:A.SelfCollisionVertexSet)if(!B.SelfCollisionVertexSet.Contains(V))return false;
    for(const auto& Entry:A.WeightMaps)
    {
        const auto* Target=B.WeightMaps.Find(Entry.Key);
        if(!Target||Entry.Value.Num()!=Target->Num())return false;
        for(int32 I=0;I<Target->Num();++I)if(Entry.Value[I]!=(*Target)[I])return false;
    }
    for(int32 I=0;I<A.BoneData.Num();++I)
    {
        const auto& X=A.BoneData[I];const auto& Y=B.BoneData[I];
        if(X.NumInfluences!=Y.NumInfluences)return false;
        for(int32 J=0;J<X.NumInfluences;++J)
            if(X.BoneIndices[J]!=Y.BoneIndices[J]||X.BoneWeights[J]!=Y.BoneWeights[J])return false;
    }
    int32 Kept=0,Count=0;
    for(const auto& Setup:Old->PhysicsAsset->SkeletalBodySetups)
    {
        const int32 Idx=New->PhysicsAsset->FindBodyIndex(Setup->BoneName);
        if(Idx==INDEX_NONE)return false;
        const auto& Shapes=New->PhysicsAsset->SkeletalBodySetups[Idx]->AggGeom.SphylElems;
        if(MeshB->GetName().EndsWith(TEXT("Cover46")))
        {
            const FString Bone=Setup->BoneName.ToString();
            if(Bone==TEXT("spine_02")||Bone==TEXT("pelvis")||Bone.StartsWith(TEXT("thigh_"))||
               Bone.StartsWith(TEXT("calf_"))||Bone.StartsWith(TEXT("foot_")))
            {
                const auto& Prior=Setup->AggGeom.SphylElems;
                if(Prior.Num()!=Shapes.Num())return false;
                for(int32 I=0;I<Prior.Num();++I)
                    if(Prior[I].Center!=Shapes[I].Center||Prior[I].Rotation!=Shapes[I].Rotation||
                        Prior[I].Radius!=Shapes[I].Radius||Prior[I].Length!=Shapes[I].Length)return false;
                UE_LOG(LogTemp,Display,TEXT("HEM_IDENTICAL %s count=%d"),*Bone,Prior.Num());
            }
        }
        Count+=Shapes.Num();
        for(const auto& Before:Setup->AggGeom.SphylElems)
        {
            const FVector D=Before.Rotation.RotateVector(FVector::UpVector)*(.5*Before.Length);
            bool Inside=false;
            for(const auto& After:Shapes)
            {
                const FVector Half=After.Rotation.RotateVector(FVector::UpVector)*(.5*After.Length);
                const FVector P=After.Center-Half,Q=After.Center+Half;
                const double Distance=FMath::Max(FMath::PointDistToSegment(Before.Center-D,P,Q),
                    FMath::PointDistToSegment(Before.Center+D,P,Q));
                if(Distance+Before.Radius<=After.Radius+.000001){Inside=true;break;}
            }
            if(!Inside)return false;
            ++Kept;
        }
    }
    UE_LOG(LogTemp,Display,TEXT("HEM_COVERED original=%d new=%d simVerts=%d material_slots=%d"),Kept,Count,A.Vertices.Num(),MeshA->GetMaterials().Num());
    return Kept==66&&Count<Kept;
}

static bool Snapshot(FArchive& Writer,const USkeletalMesh& OldMesh,const TArray<FTransform>& Bones,
    const FClothSimulData& Frame,int32 Sequence,int32 Side)
{
    const auto* Old=CastChecked<UClothingAssetCommon>(OldMesh.GetMeshClothingAssets()[0]);
    if(Frame.Positions.Num()!=1920||!Old->PhysicsAsset)return false;
    TArray<FVector3f> Samples;
    Samples.Reserve(1920);
    for(const auto& P:Frame.Positions)Samples.Add(FVector3f(Frame.ComponentRelativeTransform.TransformPosition(FVector(P))));
    Writer<<Sequence<<Side;
    Writer.Serialize(Samples.GetData(),1920*sizeof(FVector3f));
    int32 Num=0;
    for(const auto& Body:Old->PhysicsAsset->SkeletalBodySetups)
    {
        const auto& Bone=Bones[OldMesh.GetRefSkeleton().FindBoneIndex(Body->BoneName)];
        for(const auto& C:Body->AggGeom.SphylElems)
        {
            const FVector Half=C.Rotation.RotateVector(FVector::UpVector)*(C.Length*.5);
            FVector3f A(Bone.TransformPosition(C.Center-Half)),B(Bone.TransformPosition(C.Center+Half));
            float Radius=float(C.Radius*Bone.GetScale3D().GetAbsMax());
            Writer.Serialize(&A,sizeof(A));Writer.Serialize(&B,sizeof(B));Writer<<Radius;
            ++Num;
        }
    }
    return Num==66&&!Writer.IsError();
}

struct FScopedPreview
{
    UClothingAssetCommon* Cloth=nullptr;
    UChaosClothConfig* C=nullptr;
    UChaosClothSharedSimConfig* S=nullptr;
    UPhysicsAsset* Original=nullptr;
    bool CCD=false,Spheres=false,Self=false;
    int32 Steps=0,Iterations=0;
    bool bValid=true;
    FScopedPreview(USkeletalMesh* Mesh,const FString& Test)
    {
        if(Test.IsEmpty())return;
        Cloth=CastChecked<UClothingAssetCommon>(Mesh->GetMeshClothingAssets()[0]);
        C=Cloth->GetClothConfig<UChaosClothConfig>();
        S=Cloth->GetClothConfig<UChaosClothSharedSimConfig>();
        Original=Cloth->PhysicsAsset.Get();
        CCD=C->bUseCCD;Spheres=C->bUseSelfCollisionSpheres;Self=C->bUseSelfCollisions;
        Steps=S->SubdivisionCount;Iterations=S->IterationCount;
        if(Test.StartsWith(TEXT("Cover"))&&Original)
        {
            auto* Copy=DuplicateObject<UPhysicsAsset>(Original,GetTransientPackage());
            for(const auto& Setup:Copy->SkeletalBodySetups)if(Setup->GetOutermost()!=GetTransientPackage()){bValid=false;return;}
            if(!Fit(*Copy,Test)){bValid=false;return;}
            Cloth->PhysicsAsset=Copy;
        }
        if(Test==TEXT("noCCD"))C->bUseCCD=false;
        if(Test==TEXT("noSelf")){C->bUseSelfCollisionSpheres=false;C->bUseSelfCollisions=false;}
        if(Test==TEXT("noBodies"))Cloth->PhysicsAsset=nullptr;
        if(Test==TEXT("noUpper")&&Original)
        {
            auto* Copy=DuplicateObject<UPhysicsAsset>(Original,GetTransientPackage());
            Copy->SkeletalBodySetups.RemoveAll([](const USkeletalBodySetup* Body)
            {
                const FString Bone=Body->BoneName.ToString();
                return Bone.StartsWith(TEXT("upperarm"))||Bone.StartsWith(TEXT("clavicle"))||Bone.StartsWith(TEXT("spine_04"));
            });
            Copy->UpdateBodySetupIndexMap();
            Cloth->PhysicsAsset=Copy;
        }
        if(Test==TEXT("oneStep"))S->SubdivisionCount=1;
        if(Test==TEXT("halfIter"))S->IterationCount=FMath::Max(1,Iterations/2);
    }
    ~FScopedPreview()
    {
        if(!Cloth)return;
        C->bUseCCD=CCD;C->bUseSelfCollisionSpheres=Spheres;C->bUseSelfCollisions=Self;
        S->SubdivisionCount=Steps;S->IterationCount=Iterations;
        Cloth->PhysicsAsset=Original;
    }
};
}
