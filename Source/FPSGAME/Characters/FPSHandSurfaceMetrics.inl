// Only call from the editor's isolated action replay. No frame data in game builds.
static bool MeasureHandGeometry()
{
    static const bool Enabled=FParse::Param(FCommandLine::Get(),TEXT("ArmOfficialAudit"))
        &&FParse::Param(FCommandLine::Get(),TEXT("ArmSurfaceStats"))
        &&FParse::Param(FCommandLine::Get(),TEXT("Multiprocess"));
    return Enabled;
}
static void WriteSurfaceStats(USkeletalMeshComponent& C, const Topology& G,const Work& W,unsigned Hidden,
    double Start,int Passes)
{
    const double Micros=(FPlatformTime::Seconds()-Start)*1.e6;
    FString FaceList;
    // The reference and post samples share the final animated skinned pose.
    // Respect the exact external coefficient threshold and hidden-arm mask.
    auto Q=W.x;
    std::vector<Point> Normals(G.groups);
    float MaxDepth=0.f,MaxTravel=0.f;
    int32 Worst=-1;
    auto Measure=[&](bool Corrected,int32& Wrist){
        std::fill(Normals.begin(),Normals.end(),Point{});
        if(Corrected){
            for(int j=0;j<int(Q.size());++j)if(G.weld[j]<G.outputs){
                auto V=W.delta[G.weld[j]];
                auto Kept=[](float f){return FMath::Abs(f)<.00005f?0.f:f;};
                Q[j]=Q[j]+W.linear[j].rotate({Kept(V.x),Kept(V.y),Kept(V.z)});
                MaxTravel=FMath::Max(MaxTravel,V.sq());
            }
        }
        for(const auto& F:G.tri){
            auto N=Work::face(F,Q.data());
            for(int j:F.v)Normals[G.weld[j]]=Normals[G.weld[j]]+N;
        }
        for(auto& N:Normals)N=N.unit();
        int32 Total=0;
        for(int i=0;i<int(G.tri.size());++i){
            const auto& F=G.tri[i];if(!Work::enabled(F.region,Hidden))continue;
            const auto Guide=Normals[G.weld[F.v[0]]]+Normals[G.weld[F.v[1]]]+Normals[G.weld[F.v[2]]];
            const auto N=Work::face(F,Q.data());
            if(N.dot(Guide)>=0.f)continue;
            ++Total;Wrist+=FMath::Abs(F.region)==2;
            if(Corrected){
                if(!FaceList.IsEmpty())FaceList.AppendChar(TEXT('|'));
                FaceList.AppendInt(i);
                auto A=Q[F.v[0]],B=Q[F.v[1]],D=Q[F.v[2]];
                float Longest=FMath::Sqrt(FMath::Max3((A-B).sq(),(A-D).sq(),(B-D).sq()));
                float Depth=-10.f*N.dot(Guide.unit())/FMath::Max(1.e-10f,Longest);
                if(Depth>MaxDepth){MaxDepth=Depth;Worst=i;}
            }
        }
        return Total;
    };
    int32 W0=0,W1=0;
    const int32 Initial=Measure(false,W0),Final=Measure(true,W1);
    // Only used by isolated editor peers. A synchronous Flush every 60 frames
    // was being measured as solver work. A normal full run uses less than 1 MiB.
    // Keep the complete trace in a bounded buffer and save it on clean exit.
    static FString Output;
    static TArray<uint8> Bytes;
    static bool bFailed=false;
    if(bFailed)return;
    if(Output.IsEmpty()){
        FString Role;
        if(!FParse::Value(FCommandLine::Get(),TEXT("ArmRole="),Role)||
            (Role!=TEXT("host")&&Role!=TEXT("guest")&&Role!=TEXT("rejoin")))return;
        const FString Root=FPaths::GetPath(FPaths::GetPath(FPaths::ConvertRelativePathToFull(FPaths::GetProjectFilePath())));
        if(!Root.Contains(TEXT("/Work/BareSkinV10_20261226/ActionAudit/Live/Official/")))return;
        Output=Root/(Role+TEXT(".geometry"));
        Bytes.Reserve(1024*1024);
        FCoreDelegates::OnEnginePreExit.AddLambda([](){
            if(bFailed||!FFileHelper::SaveArrayToFile(Bytes,*Output))
            {
                UE_LOG(LogTemp,Error,TEXT("ARM_SURFACE_TRACE_FAILED %s"),*Output);
                return;
            }
            UE_LOG(LogTemp,Display,TEXT("ARM_SURFACE_TRACE_SAVED bytes=%d"),Bytes.Num());
        });
    }
    auto Line=FString::Printf(TEXT("%llu,%s,%u,%d,%d,%d,%d,%.8f,%d,%.6f,%.3f,%d,%s\n"),
        static_cast<unsigned long long>(GFrameCounter),*C.GetSkeletalMeshAsset()->GetName(),Hidden,
        Initial,Final,W0,W1,MaxDepth,Worst,10.f*FMath::Sqrt(MaxTravel),Micros,Passes,*FaceList);
    FTCHARToUTF8 Utf(*Line);
    if(Utf.Length()>16*1024*1024-Bytes.Num())
    {
        bFailed=true;
        UE_LOG(LogTemp,Error,TEXT("ARM_SURFACE_TRACE_OVERFLOW %s"),*Output);
        return;
    }
    Bytes.Append(reinterpret_cast<const uint8*>(Utf.Get()),Utf.Length());
}
