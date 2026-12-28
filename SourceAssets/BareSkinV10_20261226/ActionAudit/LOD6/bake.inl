static bool Imported(USkeletalMesh* M,const FString& K,int32 Level,const FString& Root)
{
    auto* Source=M->GetMeshDescription(Level);if(!Source)return false;
    FMeshDescription MD(*Source);
    FSkeletalMeshAttributes Attr(MD);
    TArray<uint8> Bytes;
    if(!FFileHelper::LoadFileToArray(Bytes,*(Root/TEXT("project")/(K+FString::Printf(TEXT("_%d.bin"),Level)))))return false;
    FMemoryReader Ar(Bytes,true);
    int32 NV,NC;Ar<<NV<<NC;
    if(NV<1||NV>100000||NC<1||NC>256)return false;
    auto P=Attr.GetVertexPositions();auto SlotNames=Attr.GetPolygonGroupMaterialSlotNames();
    TSet<FVertexID> Vertices;
    for(auto T:MD.Triangles().GetElementIDs())
    {
        FName Name=SlotNames[MD.GetTrianglePolygonGroup(T)];
        auto* S=M->GetMaterials().FindByPredicate([&](const auto& Mat){return Mat.ImportedMaterialSlotName==Name||Mat.MaterialSlotName==Name;});
        if(S&&S->MaterialInterface&&S->MaterialInterface->GetPathName().Contains(TEXT("/BareSkinV10/")))
            for(auto VI:MD.GetTriangleVertexInstances(T))Vertices.Add(MD.GetVertexInstanceVertex(VI));
    }
    if(!Vertices.Num())return false;
    TMap<FVector3f,int32> Lookup;
    TArray<FVector3f> X;X.SetNum(NV);Ar.Serialize(X.GetData(),NV*sizeof(FVector3f));
    for(int32 I=0;I<NV;++I)Lookup.Add(X[I],I);
    TMap<FVertexID,int32> IDs;
    for(auto V:Vertices)
    {
        if(const int32* I=Lookup.Find(P[V]))IDs.Add(V,*I);
        else
        {
            auto Nearby=X.IndexOfByPredicate([&](const FVector3f& Y){return Y.Equals(P[V],.00002f);});
            if(Nearby==INDEX_NONE)return false;
            IDs.Add(V,Nearby);
        }
    }
    for(int32 I=0;I<NC;++I)
    {
        int32 Size=0;Ar<<Size;if(Size<4||Size>128)return false;
        ANSICHAR Text[129]={};Ar.Serialize(Text,Size);
        FString Name=ANSI_TO_TCHAR(Text);if(!Name.StartsWith(TEXT("JC_")))return false;
        const FName Channel(*Name);
        if(!M->FindMorphTarget(Channel))return false;
        if(!Attr.GetMorphTargetNames().Contains(Channel)&&!Attr.RegisterMorphTargetAttribute(Channel,false))return false;
        auto Delta=Attr.GetVertexMorphPositionDelta(Channel);
        Ar.Serialize(X.GetData(),NV*sizeof(FVector3f));if(Ar.IsError())return false;
        for(const auto& Pair:IDs)
        {
            const auto D=X[Pair.Value];if(D.ContainsNaN()||D.Size()>10.f)return false;
            Delta[Pair.Key]=D;
        }
    }
    if(Ar.Tell()!=Ar.TotalSize())return false;
    M->CreateMeshDescription(Level,MoveTemp(MD));
    USkeletalMesh::FCommitMeshDescriptionParams Params;Params.bForceUpdate=true;
    return M->CommitMeshDescription(Level,Params);
}
// Only isolated package copies are saved. Inputs in the shared project are never resaved in place.
static bool Bake(USkeletalMesh* M,const FString& K,const FString& Out,const FString& Root)
{
    auto* Source=M->GetMeshDescription(0);if(!Source)return false;
    TArray<FName> Names;
    for(UMorphTarget* Shape:M->GetMorphTargets())Names.Add(Shape->GetFName());
    TArray<FString> PrecisionBase;
    FFileHelper::LoadFileToStringArray(PrecisionBase,*(Root/TEXT("basePrecision.txt")));
    if(PrecisionBase.Contains(K))M->GetLODInfo(0)->BuildSettings.bUseFullPrecisionUVs=true;
    const bool Add=M->GetLODNum()==1;
    if(Add)
    {
        const FSkeletalMeshBuildSettings Build=M->GetLODInfo(0)->BuildSettings;
        // Allocate each imported-model entry through UE's own reduction pipeline.
        // Merely appending two LODInfo records allows the workers to request an
        // as-yet nonexistent intermediate LOD during the parallel build.
        for(int32 N=2;N<=3;++N){
            if(!USkeletalMeshEditorSubsystem::RegenerateLOD(M,N,false,false))return false;
            FAssetCompilingManager::Get().FinishAllCompilation();
            if(M->GetLODNum()!=N||M->GetImportedModel()->LODModels.Num()!=N)return false;
        }
        for(int32 I=1;I<3;++I)
        {
            auto& Info=*M->GetLODInfo(I);Info.BuildSettings=Build;
            Info.ScreenSize.Default=I==1?.18f:.075f;Info.LODHysteresis=.015f;
            auto& R=Info.ReductionSettings;R.BaseLOD=0;R.TerminationCriterion=SMTC_NumOfTriangles;
            R.NumOfTrianglesPercentage=I==1?.55f:.25f;R.MaxBonesPerVertex=8;
            R.bRecalcNormals=false;R.bEnforceBoneBoundaries=true;R.bLockEdges=true;R.bLockColorBounaries=true;
            Info.bHasBeenSimplified=true;
        }
    }
    const int32 Levels=M->GetLODNum();
    const auto& Mats=M->GetMaterials();
    TMap<int32,int32> Needles;
    if(auto* RD=M->GetResourceForRendering()){
        auto& L=RD->LODRenderData[0];auto& VB=L.StaticVertexBuffers.StaticMeshVertexBuffer;
        auto* IB=L.MultiSizeIndexContainer.GetIndexBuffer();
        for(const auto& S:L.RenderSections){
            if(S.NumTriangles!=1||S.NumVertices!=3)continue;
            auto A=VB.GetVertexUV(IB->Get(S.BaseIndex),0);
            auto B=VB.GetVertexUV(IB->Get(S.BaseIndex+1),0);
            auto C=VB.GetVertexUV(IB->Get(S.BaseIndex+2),0);
            if(A==B&&A==C)Needles.Add(S.MaterialIndex,0);
        }
    }
    if(Needles.Num()){
        FMeshDescription MD(*Source);
        FSkeletalMeshAttributes Attr(MD);
        auto UV=Attr.GetVertexInstanceUVs();
        auto Slots=Attr.GetPolygonGroupMaterialSlotNames();
        for(const FTriangleID T:MD.Triangles().GetElementIDs())
        {
            auto Group=MD.GetTrianglePolygonGroup(T);FName N=Slots[Group];
            int32 Id=Mats.IndexOfByPredicate([&](const auto& X){return X.ImportedMaterialSlotName==N;});
            if(Id<0)Id=Mats.IndexOfByPredicate([&](const auto& X){return X.MaterialSlotName==N;});
            auto* Hit=Needles.Find(Id);if(!Hit)continue;
            if(Mats[Id].MaterialInterface&&Mats[Id].MaterialInterface->GetPathName().Contains(TEXT("BareSkin")))return false;
            auto VI=MD.GetTriangleVertexInstances(T);
            const auto Origin=UV.Get(VI[0],0);
            if(*Hit||!Origin.Equals(UV.Get(VI[1],0),.000001f)||!Origin.Equals(UV.Get(VI[2],0),.000001f))return false;
            // A tiny, full-rank UV island survives half-precision quantization, stays inside [0,1]
            // and retains the original centroid away from the atlas edge.
            constexpr float D=.001953125f;
            const FVector2f C(FMath::Clamp(Origin.X,D,1.f-2.f*D),FMath::Clamp(Origin.Y,D,1.f-2.f*D));
            UV.Set(VI[0],0,C+FVector2f(-D,-D));
            UV.Set(VI[1],0,C+FVector2f(2*D,-D));
            UV.Set(VI[2],0,C+FVector2f(-D,2*D));
            ++(*Hit);
            UE_LOG(LogTemp,Display,TEXT("LOD6 UV %s %s"),*K,*N.ToString());
        }
        for(auto& Pair:Needles)if(Pair.Value!=1)return false;
        M->CreateMeshDescription(0,MoveTemp(MD));
        USkeletalMesh::FCommitMeshDescriptionParams Params;Params.bForceUpdate=true;
        if(!M->CommitMeshDescription(0,Params))return false;
    }
    for(int32 L=1;L<Levels;++L)
    {
        auto& Info=*M->GetLODInfo(L);
        if(!Info.bHasBeenSimplified)
        {
            if(!Imported(M,K,L,Root))return false;
        }
        else Info.ReductionSettings.bRemapMorphTargets=!Names.IsEmpty();
        Info.BuildSettings.MorphThresholdPosition=.00001f;
        Info.BuildSettings.bUseFullPrecisionUVs=true;
        if(Info.LODHysteresis==0.f)Info.LODHysteresis=FMath::Min(.012f,Info.ScreenSize.Default*.08f);
    }
    M->InvalidateDeriveDataCacheGUID();
    M->Build();
    FAssetCompilingManager::Get().FinishAllCompilation();
    if(M->GetLODNum()!=Levels)return false;
    // A small elbow patch may be reduced out of existence on a mixed weapon/arm mesh.
    // Preserve every wrist/elbow channel by refining that tier only, with a cap
    // strictly below the previous tier. Never change the switch distance.
    auto FlatUV=[M](int32 L){
        const auto& Render=M->GetResourceForRendering()->LODRenderData[L];
        auto* IB=Render.MultiSizeIndexContainer.GetIndexBuffer();
        auto& VB=Render.StaticVertexBuffers.StaticMeshVertexBuffer;
        for(const auto& S:Render.RenderSections)
        {
            auto* Mat=M->GetMaterials()[S.MaterialIndex].MaterialInterface.Get();
            if(!Mat||!Mat->GetPathName().Contains(TEXT("/BareSkinV10/")))continue;
            for(uint32 I=S.BaseIndex;I<S.BaseIndex+3*S.NumTriangles;I+=3){
                const FVector2f P=VB.GetVertexUV(IB->Get(I),0);
                auto U=VB.GetVertexUV(IB->Get(I+1),0)-P,V=VB.GetVertexUV(IB->Get(I+2),0)-P;
                if(FMath::Abs(double(U.X)*V.Y-double(U.Y)*V.X)<1.e-12)return true;
            }
        }
        return false;
    };
    for(int32 L=1;L<Levels;++L)
    {
        if(!M->GetLODInfo(L)->bHasBeenSimplified)continue;
        for(int32 Retry=0;Retry<=4;++Retry)
        {
            bool Missing=false;
            for(UMorphTarget* Morph:M->GetMorphTargets())
            {
                const auto N=Morph->GetName();
                if(!N.StartsWith(TEXT("JC_Elbow"))&&!N.StartsWith(TEXT("JC_Wrist")))continue;
                if(Morph->GetMorphTargetDeltas(0).Num()>10&&Morph->GetMorphTargetDeltas(L).IsEmpty())Missing=true;
            }
            const bool Flat=FlatUV(L);
            if(!Missing&&!Flat)break;
            if(Retry==4)return false;
            auto& R=M->GetLODInfo(L)->ReductionSettings;
            const float Before=R.NumOfTrianglesPercentage;
            const float Previous=L>1?M->GetLODInfo(L-1)->ReductionSettings.NumOfTrianglesPercentage:1.f;
            R.NumOfTrianglesPercentage=FMath::Min(Previous*.9f,Before*(Missing?1.70f:1.27f));
            if(R.NumOfTrianglesPercentage<=Before)return false;
            UE_LOG(LogTemp,Display,TEXT("LOD6 protect UV and joint %s level %d %.5f -> %.5f"),*K,L,Before,R.NumOfTrianglesPercentage);
            M->InvalidateDeriveDataCacheGUID();M->Build();
            FAssetCompilingManager::Get().FinishAllCompilation();
        }
    }
    for(FName N:Names)if(!M->FindMorphTarget(N))return false;
    IFileManager::Get().MakeDirectory(*(Out/TEXT("assets")),true);
    FSavePackageArgs Save;Save.TopLevelFlags=RF_Public|RF_Standalone;Save.SaveFlags=SAVE_NoError;
    return UPackage::SavePackage(M->GetOutermost(),M,*(Out/TEXT("assets")/(K+TEXT(".uasset"))),Save);
}
