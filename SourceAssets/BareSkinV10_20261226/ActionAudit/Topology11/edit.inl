// A plan selects existing corners, retaining all corner attributes, slots and source skin weights.
static bool Apply(USkeletalMesh* M,const FString& Stem)
{
    const int32 Levels=M->GetLODNum();FString K=M->GetName();
    TArray<FName> Names;
    TSet<FName> Active[4];
    for(UMorphTarget* MT:M->GetMorphTargets()){
        Names.Add(MT->GetFName());
        for(int L=0;L<4;++L)if(MT->GetMorphTargetDeltas(L).Num()>0)Active[L].Add(MT->GetFName());
    }
    TArray<uint8> Bytes;
    if(!FFileHelper::LoadFileToArray(Bytes,*(Stem+TEXT(".plan")))||Bytes.Num()==0||Bytes.Num()%16)return false;
    auto* SourceMD=M->GetMeshDescription(0);if(!SourceMD)return false;
    const int32 OriginalTris=SourceMD->Triangles().Num();
    {
        FMeshDescription MD(*SourceMD);
        FSkeletalMeshAttributes A(MD);auto G=A.GetPolygonGroupMaterialSlotNames();
        // A source polygon can contain several triangles. Replace the whole polygon
        // when any of its triangles changes. Each new wedge must belong to only one face.
        TArray<FPolygonID> Old;
        TArray<int32> Plan;
        Plan.Init(-1,SourceMD->Triangles().GetArraySize());
        const int32* Data=reinterpret_cast<const int32*>(Bytes.GetData());
        int32 Removed=0;
        for(int I=0;I<Bytes.Num()/4;I+=4){
            const FTriangleID Tri(Data[I]);
            if(!SourceMD->IsTriangleValid(Tri)||Plan[Data[I]]!=-1)return false;
            Plan[Data[I]]=I;
        }
        A.UnregisterImportPointIndexAttribute();
        auto UV=A.GetVertexInstanceUVs();auto N=A.GetVertexInstanceNormals();
        auto C=A.GetVertexInstanceColors();auto Tan=A.GetVertexInstanceTangents();
        auto Sign=A.GetVertexInstanceBinormalSigns();
        TArray<TVertexInstanceAttributesRef<FVector3f>> MorphNormals;
        for(FName Channel:A.GetMorphTargetNames()){
            auto Delta=A.GetVertexInstanceMorphNormalDelta(Channel);
            if(Delta.IsValid())MorphNormals.Add(Delta);
        }
        int32 Multi=0;
        for(auto Poly:SourceMD->Polygons().GetElementIDs()){
            const auto Ts=SourceMD->GetPolygonTriangles(Poly);
            bool Touch=false;
            for(auto T:Ts)if(Plan[T.GetValue()]>=0)Touch=true;
            if(!Touch)continue;
            if(Ts.Num()>1)++Multi;
            Old.Add(Poly);
            for(auto Tri:Ts){
                auto PG=SourceMD->GetTrianglePolygonGroup(Tri);
                if(SlotOf(M,G[PG])<0)return false;
                const int32 I=Plan[Tri.GetValue()];
                if(I>=0&&Data[I+1]<0){++Removed;continue;}
                auto Prev=SourceMD->GetTriangleVertexInstances(Tri);
                FVertexInstanceID VI[3];
                for(int32 J=0;J<3;++J){
                    const auto X=I>=0?FVertexInstanceID(Data[I+1+J]):Prev[J];
                    if(!SourceMD->IsVertexInstanceValid(X))return false;
                    auto Y=MD.CreateVertexInstance(SourceMD->GetVertexInstanceVertex(X));
                    VI[J]=Y;N[Y]=N[X];Tan[Y]=Tan[X];Sign[Y]=Sign[X];
                    if(C.IsValid())C[Y]=C[X];
                    for(int32 Ch=0;Ch<UV.GetNumChannels();++Ch)UV.Set(Y,Ch,UV.Get(X,Ch));
                    for(auto& Delta:MorphNormals)Delta[Y]=Delta[X];
                }
                MD.CreateTriangle(PG,MakeArrayView(VI));
            }
        }
        UE_LOG(LogTemp,Display,TEXT("TOPO edit %s %d removed %d rewired %d multi %d"),*K,OriginalTris,Removed,Bytes.Num()/16-Removed,Multi);
        MD.DeletePolygons(Old);
        FElementIDRemappings Remap;MD.Compact(Remap);
        if(MD.Triangles().Num()!=OriginalTris-Removed||MD.PolygonGroups().Num()!=SourceMD->PolygonGroups().Num())return false;
        M->CreateMeshDescription(0,MoveTemp(MD));
        USkeletalMesh::FCommitMeshDescriptionParams Params;Params.bForceUpdate=true;
        if(!M->CommitMeshDescription(0,Params))return false;
    }
    // Keep a local reduction ratio for the tier with sparse finger pose deltas.
    if(K.Contains(TEXT("EclipseX"))){
        if(M->GetLODSettings()){
            TArray<FSkeletalMeshLODInfo> Local;
            for(int32 I=0;I<4;I++)Local.Add(*M->GetLODInfo(I));
            M->SetLODSettings(nullptr);
            if(M->GetLODNum()!=4)return false;
            for(int32 I=0;I<4;I++)*M->GetLODInfo(I)=Local[I];
        }
        M->GetLODInfo(2)->ReductionSettings.NumOfTrianglesPercentage=.153f;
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
                if(Active[L].Contains(Morph->GetFName())&&Morph->GetMorphTargetDeltas(L).IsEmpty())Missing=true;
            }
            const bool Flat=FlatUV(L);
            if(!Missing&&!Flat)break;
            if(Retry==4)return false;
            auto& R=M->GetLODInfo(L)->ReductionSettings;
            const float Before=R.NumOfTrianglesPercentage;
            const float Previous=L>1?M->GetLODInfo(L-1)->ReductionSettings.NumOfTrianglesPercentage:1.f;
            R.NumOfTrianglesPercentage=FMath::Min(Previous*.9f,Before*(Missing?1.175f:1.15f));
            if(R.NumOfTrianglesPercentage<=Before)return false;
            UE_LOG(LogTemp,Display,TEXT("LOD6 protect UV and joint %s level %d %.5f -> %.5f"),*K,L,Before,R.NumOfTrianglesPercentage);
            M->InvalidateDeriveDataCacheGUID();M->Build();
            FAssetCompilingManager::Get().FinishAllCompilation();
        }
    }
    for(FName N:Names)if(!M->FindMorphTarget(N))return false;

    FSavePackageArgs Save;Save.TopLevelFlags=RF_Public|RF_Standalone;Save.SaveFlags=SAVE_NoError;
    return UPackage::SavePackage(M->GetOutermost(),M,*(Stem+TEXT(".uasset")),Save);
}
