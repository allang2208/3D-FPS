// Only linked in a private measuring build. Capture the effective, unrounded solver inputs.
static const bool Capture=FParse::Param(FCommandLine::Get(),TEXT("ArmOfficialAudit"));
if(Capture&&C.IsVisible()&&!C.bHiddenInGame)
{
    static TMap<FString,TUniquePtr<FArchive>> Streams;
    static const FString Out=[]{
        FString Root,Role;
        FParse::Value(FCommandLine::Get(),TEXT("ArmOut="),Root);
        FParse::Value(FCommandLine::Get(),TEXT("ArmRole="),Role);
        return Root/Role;
    }();
    const auto Hash=FMD5::HashAnsiString(*Asset->GetOutermost()->GetName()).ToLower();
    auto& Writer=Streams.FindOrAdd(Hash);
    if(!Writer)Writer.Reset(IFileManager::Get().CreateFileWriter(*(Out/(Hash+TEXT(".rig")))));
    if(Writer){
        int32 Frame=int32(GFrameCounter),Mask=int32(Hidden);
        *Writer<<Frame<<Mask;
        Writer->Serialize(Skin.GetData(),Skin.Num()*sizeof(ArmFold::Matrix));
        for(const auto& Channel:Def.Channels)
        {
            float Value=Channel.bJoint?PoseCurves.FindRef(Channel.Name):C.GetMorphTarget(Channel.Name);
            *Writer<<Value;
        }
        if(Frame%32==0)Writer->Flush();
    }
}
