// A mesh can have fewer sections in its old reduced topology. UE indexes
// LODMaterialMap by section, not by the source material slot.
static bool ReconcileMaterials(USkeletalMesh* Mesh,const FString& Key,const FString& Dir,bool Repair)
{
    const auto* R=Mesh->GetResourceForRendering();
    if(!R||R->LODRenderData.IsEmpty())return false;
    const auto& Mats=Mesh->GetMaterials();
    auto Skin=[&](int32 M){return Mats.IsValidIndex(M)&&Mats[M].MaterialInterface&&
        Mats[M].MaterialInterface->GetPathName().Contains(TEXT("/BareSkinV10/"));};
    FString Stats;
    bool Touched=false;
    for(int32 L=0;L<R->LODRenderData.Num();++L)
    {
        auto* Info=Mesh->GetLODInfo(L);if(!Info)return false;
        auto& Map=Info->LODMaterialMap;
        const auto& Sections=R->LODRenderData[L].RenderSections;
        const int32 OldNum=Map.Num();
        int32 Conflicts=0,Overrides=0,Invalid=0,NumSkin=0;
        FString Slots;
        for(int32 I=0;I<Sections.Num();++I)
        {
            const int32 Raw=Sections[I].MaterialIndex;
            if(!Mats.IsValidIndex(Raw))return false;
            const int32 Override=Map.IsValidIndex(I)?Map[I]:INDEX_NONE;
            const int32 Final=Mats.IsValidIndex(Override)?Override:Raw;
            Slots+=FString::Printf(TEXT(" %d/%d"),Raw,Override);
            Invalid+=Override!=INDEX_NONE&&!Mats.IsValidIndex(Override);
            Overrides+=Final!=Raw;
            NumSkin+=Skin(Raw);
            Conflicts+=Final!=Raw&&(Skin(Final)||Skin(Raw))&&Mats[Raw].MaterialInterface!=Mats[Final].MaterialInterface;
        }
        // Reset only a generated LOD with an actual stale skin assignment.
        // Preserve explicitly authored maps and non-skin overrides elsewhere.
        bool Fix=Repair&&L>0&&Info->bHasBeenSimplified&&(Conflicts>0||Invalid>0);
        if(Fix){Map.Reset();Touched=true;}
        Stats+=FString::Printf(TEXT("%s,%d,%d,%d,%d,%d,%d,%d,%d,%d,%s\n"),*Key,L,Sections.Num(),OldNum,NumSkin,Overrides,Conflicts,Invalid,int32(Fix),int32(Info->bHasBeenSimplified),*Slots);
    }
    if(!FFileHelper::SaveStringToFile(Stats,*(Dir/TEXT("materials.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM,&IFileManager::Get(),FILEWRITE_Append))return false;
    if(!Touched)return true;
    IFileManager::Get().MakeDirectory(*(Dir/TEXT("assets")),true);
    FSavePackageArgs Options;Options.TopLevelFlags=RF_Public|RF_Standalone;Options.SaveFlags=SAVE_NoError;
    return UPackage::SavePackage(Mesh->GetOutermost(),Mesh,*(Dir/TEXT("assets")/(Key+TEXT(".uasset"))),Options);
}
