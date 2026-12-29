// Editor-only branch of BlueCuffReview. Keep the production tick and the
// presentation bindings intact. No screenshot, asset write or readback here.
if(!GRHIGlobals.SupportsTimestampRenderQueries)return 25;
if(Sleeves[1]->GetCustomPrimitiveData().Data.Num()!=36)return 26;
UE_LOG(LogTemp,Display,TEXT("CUFF_COST %s 0 vs 3 %dx%d step=%.7f shader=%s"),
    *Name,W,H,Step,*Masters[1]);

struct FCuffInstance
{
    USkeletalMeshComponent* Source=nullptr;
    USkeletalMeshComponent* Garment[2]={};
    FFPSOutfitSecondaryMotion Drivers[2];
};
TArray<FCuffInstance> Grid;
FString RawTimes=TEXT("scene,count,run,frame,first,stock_us,r3_us,stock_gpu_us,r3_gpu_us,repeat_gpu_us\n");
const FString ResultFile=Dir/TEXT("stock-vs-r3.csv");
auto SaveTimes=[&]()
{
    return FFileHelper::SaveStringToFile(RawTimes,*ResultFile,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
};
auto MeasureGpu=[&]()
{
    FRenderQueryRHIRef T0,T1;
    Mark(T0);
    Cam->CaptureScene();
    Mark(T1);
    FlushRenderingCommands();
    uint64 Begin=0,End=0;
    if(!T0||!T1||!RHIGetRenderQueryResult(T0,Begin,true)||!RHIGetRenderQueryResult(T1,End,true)||End<=Begin)
        return int64(-1);
    return int64(End-Begin);
};

struct FTrial { const TCHAR* Label; int32 Count; bool Close; bool Hidden; };
const FTrial Trials[]={
    {TEXT("view"),1,false,false},
    {TEXT("detail"),1,true,false},
    {TEXT("grid4"),4,false,false},
    {TEXT("grid16"),16,false,false},
    {TEXT("hidden16"),16,false,true}
};
int32 Passes=4;
FParse::Value(*Params,TEXT("CuffRounds="),Passes);
Passes=FMath::Clamp(Passes,2,8);
if(Passes%2)++Passes;

for(const auto& Trial:Trials)
{
    const bool Many=Trial.Count>1;
    // Independent owners, components, MIDs and time histories. This is a
    // synthetic load, not 16 complete player characters. Only sleeves draw.
    while(Many&&Grid.Num()<Trial.Count)
    {
        auto& Unit=Grid.AddDefaulted_GetRef();
        AActor* Owner=World->SpawnActor<AActor>();
        if(!Owner)return 27;
        Unit.Source=Part(WeaponMesh,nullptr,Owner);
        Unit.Source->SetAnimationMode(EAnimationMode::AnimationSingleNode);
        Unit.Source->PlayAnimation(Clip,false);Unit.Source->SetPlayRate(0);
        Unit.Garment[0]=Part(SleeveMesh,Unit.Source,Owner);
        Unit.Garment[1]=Part(NewMesh,Unit.Source,Owner);
        if(!FFPSBlueMageCuff::Bind(*Unit.Garment[1],Masters))return 28;
        for(int32 I=0;I<2;++I)Unit.Drivers[I].Initialize(Unit.Source,Unit.Garment[I],true,I?3:0);
    }
    if(Many)
    {
        const int32 Dim=Trial.Count==4?2:4;
        for(int32 J=0;J<Grid.Num();++J)
        {
            const int32 Row=J/Dim,Col=J%Dim;
            const FVector Center(0.,(Col-(Dim-1)*.5)*121.,150.+(Row-(Dim-1)*.5)*88.);
            Grid[J].Source->SetWorldLocation(Center);
            for(int32 I=0;I<2;++I)Grid[J].Garment[I]->SetVisibility(!Trial.Hidden);
        }
        Cam->SetWorldLocationAndRotation(FVector(-168.,0.,128.),FRotator::ZeroRotator);
        Cam->FOVAngle=124.f;
        Cam->CustomNearClippingPlane=1.f;
    }
    auto AdvancePose=[&](int32 F)
    {
        Pose(F);
        if(!Many){View(Trial.Close);return;}
        for(int32 J=0;J<Grid.Num();++J)
            Animate(Grid[J].Source,(F+J*11)%(Frames+1));
    };
    auto TickBatch=[&](int32 Variant)
    {
        if(!Many)Motion[Variant].Tick(Step);
        else for(auto& Unit:Grid)Unit.Drivers[Variant].Tick(Step);
    };
    auto Choose=[&](int32 Variant)
    {
        if(!Many){Select(Variant,Trial.Close);return;}
        Cam->ClearShowOnlyComponents();
        for(auto& Unit:Grid)Cam->ShowOnlyComponent(Unit.Garment[Variant]);
    };
    // Run zero exercises the same animation, command stream, and materials.
    // Timed passes alternate order at every pose and reverse on the next run.
    for(int32 Run=0;Run<=Passes;++Run)
    {
        AdvancePose(0);
        if(Many)
        {
            for(auto& Unit:Grid)for(auto& Driver:Unit.Drivers)Driver.Tick(.2f);
        }
        else for(auto& Driver:Motion)Driver.Tick(.2f);
        for(int32 N=0;N<54;++N){TickBatch(0);TickBatch(1);}
        World->SendAllEndOfFrameUpdates();FlushRenderingCommands();
        if(Many&&!Trial.Hidden)
        {
            for(auto& Unit:Grid)if(Unit.Garment[1]->GetCustomPrimitiveData().Data.Num()!=36)return 29;
        }
        const int32 EndFrame=Run?Frames:FMath::Min(23,Frames);
        for(int32 F=0;F<=EndFrame;++F)
        {
            AdvancePose(F);
            const int32 First=(Run+F)%2;
            double Cpu[2]={};int64 Gpu[2]={-1,-1};
            for(int32 Order=0;Order<2;++Order)
            {
                const int32 I=Order^First;
                const uint64 Start=FPlatformTime::Cycles64();
                TickBatch(I);
                Cpu[I]=FPlatformTime::ToSeconds64(FPlatformTime::Cycles64()-Start)*1.e6;
            }
            World->SendAllEndOfFrameUpdates();FlushRenderingCommands();
            int64 Repeat=-1;
            if(!Trial.Hidden)
            {
                for(int32 Order=0;Order<2;++Order)
                {
                    const int32 I=Order^First;
                    Choose(I);
                    Gpu[I]=MeasureGpu();
                }
                // Repeat unchanged second draw on a quarter of the poses as
                // a control for timestamp/submission jitter, not a third version.
                if(F%4==0)Repeat=MeasureGpu();
            }
            if(Run)RawTimes+=FString::Printf(TEXT("%s,%d,%d,%d,%d,%.5f,%.5f,%lld,%lld,%lld\n"),
                Trial.Label,Trial.Count,Run,F,First,Cpu[0],Cpu[1],Gpu[0],Gpu[1],Repeat);
        }
    }
    if(!SaveTimes())return 30;
    UE_LOG(LogTemp,Display,TEXT("CUFF_COST_COMPLETE %s %s pairs=%d"),*Name,Trial.Label,Passes*(Frames+1));
}
