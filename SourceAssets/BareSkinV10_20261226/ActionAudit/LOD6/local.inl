// Shared reduction policies are reapplied by PostLoad. Keep the source policy intact
// and embed its current settings on just the meshes whose intended values differ.
static bool PreserveLocalLOD(USkeletalMesh* M,const FString& Key,const FString& Root,const FString& Out)
{
    auto* Shared=M->GetLODSettings();
    if(!Shared)return false;
    const FString Old=Shared->GetPathName();
    TArray<FString> Goals;
    if(!FFileHelper::LoadFileToStringArray(Goals,*(Root/TEXT("goals.txt"))))return false;
    const int32 Levels=M->GetLODNum();
    TArray<FSkeletalMeshLODInfo> Saved;
    for(int32 L=0;L<Levels;++L)Saved.Add(*M->GetLODInfo(L));
    M->SetLODSettings(nullptr);
    if(M->GetLODNum()!=Levels||M->GetLODSettings())return false;
    for(int32 L=0;L<Levels;++L)*M->GetLODInfo(L)=Saved[L];
    int32 Changed=0;
    for(auto& Line:Goals)
    {
        TArray<FString> Tokens;Line.ParseIntoArrayWS(Tokens);if(Tokens.Num()!=6)return false;
        if(Tokens[0]!=Key)continue;
        int32 L=FCString::Atoi(*Tokens[1]);if(L<=0||L>=Levels)return false;
        auto& Info=*M->GetLODInfo(L);
        if(!Info.bHasBeenSimplified||!FMath::IsNearlyEqual(Info.ScreenSize.Default,FCString::Atof(*Tokens[5])))return false;
        Info.ReductionSettings.NumOfTrianglesPercentage=FCString::Atof(*Tokens[2]);
        Info.LODHysteresis=FCString::Atof(*Tokens[3]);
        Info.ReductionSettings.bRemapMorphTargets=FCString::Atoi(*Tokens[4])!=0;
        ++Changed;
    }
    if(Changed!=Levels-1)return false;
    UE_LOG(LogTemp,Display,TEXT("LOD6 LOCAL %s from %s"),*Key,*Old);
    M->InvalidateDeriveDataCacheGUID();M->Build();
    FAssetCompilingManager::Get().FinishAllCompilation();
    if(M->GetLODNum()!=Levels||M->GetLODSettings())return false;
    IFileManager::Get().MakeDirectory(*(Out/TEXT("assets")),true);
    FSavePackageArgs Save;Save.TopLevelFlags=RF_Public|RF_Standalone;Save.SaveFlags=SAVE_NoError;
    return UPackage::SavePackage(M->GetOutermost(),M,*(Out/TEXT("assets")/(Key+TEXT(".uasset"))),Save);
}
