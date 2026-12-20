    TArray<FString> Files;

    FFileHelper::LoadFileToStringArray(Files,*(Root/TEXT("paths.txt")));
    FString Rows=TEXT("path\tclass\tnanite\tsource\tlods\tcollision\tsimple\tconvex\tslots\tinvalid\ttranslucent\tnoUsage\tmaterials\tanimation\n");
    int Missing=0;
    for (auto Path:Files)
    {
        Path.TrimStartAndEndInline();
        if (Path.IsEmpty()) continue;
        UObject* Obj=LoadObject<UObject>(nullptr,*(Path+TEXT(".")+FPaths::GetCleanFilename(Path)));
        if (!Obj) {++Missing;UE_LOG(LogTemp,Display,TEXT("FISHCHECK missing %s"),*Path);continue;}
        FAssetCompilingManager::Get().FinishAllCompilation();
        int Nan=-1,Src=0,Col=-1,Simple=0,Convex=0,Slots=0,Bad=0,Trans=0,NoUsage=0;
        FString Lods,Materials,Animation;
        auto AddMat=[&](UMaterialInterface* Mat){
            ++Slots;
            if(!Mat || !Mat->GetMaterial()){++Bad;return;}
            if(Mat->GetBlendMode()!=BLEND_Opaque && Mat->GetBlendMode()!=BLEND_Masked)++Trans;
            if(!Mat->GetMaterial()->GetUsageByFlag(MATUSAGE_Nanite))++NoUsage;
            Materials+=Mat->GetPathName()+TEXT(";");
        };
        if (auto* SM=Cast<UStaticMesh>(Obj))
        {
            Nan=SM->GetNaniteSettings().bEnabled?1:0;
            if(Nan)Src=SM->GetNumNaniteTriangles();
            for(int i=0;i<SM->GetNumLODs();++i) Lods+=FString::FromInt(SM->GetNumTriangles(i))+TEXT("/");
            if(auto* B=SM->GetBodySetup()){Col=int32(B->CollisionTraceFlag);Simple=B->AggGeom.GetElementCount();Convex=B->AggGeom.ConvexElems.Num();}
            for(auto& Mat:SM->GetStaticMaterials())AddMat(Mat.MaterialInterface);
        }
        if(auto* SK=Cast<USkeletalMesh>(Obj))
        {
            Nan=SK->GetNaniteSettings().bEnabled?1:0;
            if(auto* RD=SK->GetResourceForRendering())
                for(auto& LD:RD->LODRenderData)Lods+=FString::FromInt(LD.GetTotalFaces())+TEXT("/");
            for(auto& Mat:SK->GetMaterials())AddMat(Mat.MaterialInterface);
            Animation=GetPathNameSafe(SK->GetSkeleton());
        }
        if(auto* A=Cast<UAnimSequence>(Obj))
        {
            Animation=GetPathNameSafe(A->GetSkeleton())+FString::Printf(TEXT(" %.4f"),A->GetPlayLength());
            if(!A->GetSkeleton() || A->GetPlayLength()<=0.f)++Missing;
        }
        Rows+=FString::Printf(TEXT("%s\t%s\t%d\t%d\t%s\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%s\t%s\n"),*Path,*Obj->GetClass()->GetName(),Nan,Src,*Lods,Col,Simple,Convex,Slots,Bad,Trans,NoUsage,*Materials,*Animation);
        Missing+=Bad;
    }
    FFileHelper::SaveStringToFile(Rows,*(Root/TEXT("assets.tsv")));
    Check(Files.Num()>=118 && !Missing,FString::Printf(TEXT("packages animations and mesh slots %d, faults %d"),Files.Num(),Missing));
