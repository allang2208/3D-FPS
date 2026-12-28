#include "source.inl"
#include "edit.inl"
}
int32 UFPSArmMotionAuditCommandlet::Main(const FString& Params)
{
    if(CheckDefaults(Params)!=0)return 28;
    FString Root,Mode;
    if(!FParse::Value(*Params,TEXT("LodMode="),Mode)||!FParse::Value(*Params,TEXT("LodOut="),Root))return 9;
    TArray<FString> List;
    if(!FFileHelper::LoadFileToStringArray(List,*(Root/TEXT("tasks.txt"))))return 10;
    for(FString Line:List){
        FString Key,Pkg;if(!Line.Split(TEXT(" "),&Key,&Pkg))return 11;
        FString Stem=Root/Key;
        auto* M=LoadObject<USkeletalMesh>(nullptr,*(Pkg+TEXT(".")+FPaths::GetCleanFilename(Pkg)));
        FAssetCompilingManager::Get().FinishAllCompilation();
        if(!M||M->GetLODNum()!=4||M->GetOutermost()->GetName()!=Pkg)return 12;
        UE_LOG(LogTemp,Display,TEXT("TOPO processing %s %s"),*Key,*Mode);
        if(Key==TEXT("rose")&&Mode==TEXT("build")){
            if(!HandLods::Read(M,Stem+TEXT(".before"),true))return 20;
        }
        if(Mode==TEXT("source")){
            if(!WeaponTopo::Source(M,Stem))return 13;
        }else if(Mode==TEXT("build")){
            if(!WeaponTopo::Apply(M,Stem))return 14;
        }else if(Mode!=TEXT("read"))return 15;
        if(!HandLods::Read(M,Stem+TEXT(".skin"),false))return 16;
        if(Key==TEXT("rose")&&Mode==TEXT("build")){
            if(!HandLods::Read(M,Stem+TEXT(".after"),true))return 21;
        }
        UE_LOG(LogTemp,Display,TEXT("TOPO done %s"),*Key);
        CollectGarbage(RF_NoFlags);
    }
    return 0;
}
