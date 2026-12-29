// Included only in the WITH_EDITOR, opt-in jump investigation. No package
// changes. All A/B overrides affect this transient preview's MIDs only.
const auto* AA=IConsoleManager::Get().FindConsoleVariable(TEXT("r.AntiAliasingMethod"));
const auto* Velocity=IConsoleManager::Get().FindConsoleVariable(TEXT("r.VelocityOutputPass"));
UE_LOG(LogTemp,Display,TEXT("CUFF_JUMP clip=%s hz=%.4f duration=%.4f AA=%d velocity=%d"),
    *AnimPath,Clip->GetSamplingFrameRate().AsDecimal(),Clip->GetPlayLength(),AA?AA->GetInt():-1,Velocity?Velocity->GetInt():-1);
TArray<UMaterialInstanceDynamic*> Parts;
for(int32 Slot=0;Slot<Sleeves[1]->GetNumMaterials();++Slot)
    if(auto* MID=Cast<UMaterialInstanceDynamic>(Sleeves[1]->GetMaterial(Slot)))Parts.AddUnique(MID);
if(Parts.Num()!=3||Sleeves[1]->GetCustomPrimitiveData().Data.Num()!=36)return 32;
const FName PreviousNames[]={TEXT("CuffAnchorPreviousLeft"),TEXT("CuffAnchorPreviousRight")};
const auto* JumpMode=IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Outfit.BlueMageCuffJump"));
const bool bRuntimePriorOrigin=JumpMode&&JumpMode->GetInt()!=0;
UE_LOG(LogTemp,Display,TEXT("CUFF_JUMP BlueMageCuffJump=%d, *_alt uses previous origin"),int32(bRuntimePriorOrigin));
auto ReadVector=[&](FName Parameter)
{
    FLinearColor Value=FLinearColor::Transparent;
    Parts[0]->GetVectorParameterValue(FMaterialParameterInfo(Parameter),Value);
    return Value;
};
auto SaveText=[&](const FString& Text,const TCHAR* Filename)
{
    return FFileHelper::SaveStringToFile(Text,*(Dir/Filename),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
};

// A pure vertical co-translation makes a useful zero-velocity control in
// screen space. Keep relative geometry and illumination fixed, even the
// previous CPD sample. Only the previous wrist reference is varied.
struct FJumpCase
{
    const TCHAR* Label;
    bool Temporal;
    bool Travel;
    bool Simulate;
    bool PlayClip;
    bool PriorOrigin;
};
const FJumpCase Cases[]={
    {TEXT("static"),true,false,false,false,false},
    {TEXT("translate"),true,true,false,false,false},
    {TEXT("translate_alt"),true,true,false,false,true},
    {TEXT("translate_noaa"),false,true,false,false,false},
    {TEXT("gravity"),true,true,true,false,false},
    {TEXT("gravity_alt"),true,true,true,false,true},
    {TEXT("clip"),true,true,true,true,false},
    {TEXT("clip_alt"),true,true,true,true,true},
    {TEXT("clip_noaa"),false,true,true,true,false}
};
FString Samples=TEXT("camera,case,frame,delta_z_cm,hand_x,hand_y,hand_z,lag_x,lag_y,lag_z,prev_anchor_z,cpu_us,blue_pixels,blue_change,blue_edges,skin_pixels,skin_change,skin_edges\n");
auto IsBlue=[](FColor Color){return Color.B>64&&int32(Color.B)>int32(Color.R)*2&&Color.B>Color.G+30;};
auto IsSkin=[](FColor Color){return Color.R>96&&Color.G>40&&Color.R>Color.B+12;};
for(int32 Close=0;Close<=1;++Close)
{
    for(const auto& Test:Cases)
    {
        Rig->SetWorldTransform(PoseSpace);
        Settle();
        Select(1,Close!=0);
        Cam->ShowFlags.SetAntiAliasing(Test.Temporal);
        Cam->ShowFlags.SetTemporalAA(Test.Temporal);
        Cam->ShowFlags.SetMotionBlur(false);
        Cam->bCameraCutThisFrame=true;
        FLinearColor Initial[2]={ReadVector(PreviousNames[0]),ReadVector(PreviousNames[1])};
        // Preserve Takeoff01's A/B convention regardless of the runtime default.
        const bool bOverrideOrigin=Test.Simulate&&Test.PriorOrigin!=bRuntimePriorOrigin;
        TArray<FColor> Prior;
        double LastZ=0.;
        for(int32 Frame=-20;Frame<=25;++Frame)
        {
            const double T=FMath::Max(0,Frame)*double(Step);
            const double Z=Test.Travel?FMath::Max(0.,650.*T-0.5*980.*2.04*T*T):0.;
            const double DZ=Z-LastZ;
            LastZ=Z;
            const FVector Shift(0,0,Z);
            Rig->SetWorldLocation(PoseSpace.GetLocation()+Shift);
            Pose(Test.PlayClip?FMath::Clamp(Frame,0,Frames):0);
            View(Close!=0);
            if(!Close)Cam->SetWorldLocation(Cam->GetComponentLocation()+Shift);
            const uint64 TickStart=FPlatformTime::Cycles64();
            if(Test.Simulate)Motion[1].Tick(Step);
            const double CpuUs=FPlatformTime::ToSeconds64(FPlatformTime::Cycles64()-TickStart)*1.e6;
            FLinearColor RuntimeAnchor[2];
            if(!Test.Simulate||bOverrideOrigin)for(int32 S=0;S<2;++S)
            {
                RuntimeAnchor[S]=Test.Simulate?ReadVector(PreviousNames[S]):Initial[S];
                FLinearColor Anchor=RuntimeAnchor[S];
                if(Test.Simulate)Anchor.B+=Test.PriorOrigin?float(DZ):-float(DZ);
                else if(!Test.PriorOrigin)Anchor.B-=float(DZ);
                for(auto* PartMID:Parts)PartMID->SetVectorParameterValue(PreviousNames[S],Anchor);
            }
            World->SendAllEndOfFrameUpdates();FlushRenderingCommands();
            Cam->CaptureScene();FlushRenderingCommands();
            Cam->bCameraCutThisFrame=false;
            const float PrevZ=ReadVector(PreviousNames[0]).B;
            // Restore before the next Tick, which may skip unchanged MID writes.
            if(bOverrideOrigin)for(int32 S=0;S<2;++S)
                for(auto* PartMID:Parts)PartMID->SetVectorParameterValue(PreviousNames[S],RuntimeAnchor[S]);
            if(Frame<-1)continue;
            TArray<FColor> Pixels;
            if(!Target->GameThread_GetRenderTargetResource()->ReadPixels(Pixels)||Pixels.Num()!=W*H)return 33;
            if(!Prior.IsEmpty())
            {
                int32 Count[2]={};
                double Change[2]={},Edge[2]={};
                for(int32 Y=2;Y<H-2;++Y)for(int32 X=2;X<W-2;++X)
                {
                    const int32 K=Y*W+X;
                    const FColor C=Pixels[K];
                    const int32 Group=IsBlue(C)?0:(IsSkin(C)?1:-1);
                    if(Group<0)continue;
                    const FColor Prev=Prior[K];
                    const int32 Value=int32(C.G)*2+C.R+C.B;
                    const FColor Next=Pixels[K+1],Down=Pixels[K+W];
                    ++Count[Group];
                    Change[Group]+=FMath::Abs(Value-(2*int32(Prev.G)+Prev.R+Prev.B))*.25;
                    Edge[Group]+=0.125*(FMath::Abs(Value-(2*int32(Down.G)+Down.R+Down.B))
                        +FMath::Abs(Value-(2*int32(Next.G)+Next.R+Next.B)));
                }
                const FVector Local=Rig->GetSocketLocation(Hand)-Host->GetActorLocation();
                const auto Lag=ReadVector(TEXT("CuffLagLeft"));
                Samples+=FString::Printf(TEXT("%s,%s,%d,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.4f,%d,%.6f,%.6f,%d,%.6f,%.6f\n"),
                    Close?TEXT("detail"):TEXT("view"),Test.Label,Frame,DZ,Local.X,Local.Y,Local.Z,Lag.R,Lag.G,Lag.B,PrevZ,CpuUs,
                    Count[0],Change[0]/FMath::Max(Count[0],1),Edge[0]/FMath::Max(Count[0],1),
                    Count[1],Change[1]/FMath::Max(Count[1],1),Edge[1]/FMath::Max(Count[1],1));
            }
            Prior=MoveTemp(Pixels);
        }
        if(!SaveText(Samples,TEXT("takeoff.csv")))return 34;
        UE_LOG(LogTemp,Display,TEXT("CUFF_JUMP case=%s close=%d"),Test.Label,Close);
    }
}

// Measure the marginal cost of two more fixed solver steps. Do not change
// the real timestep, compliance, renderer, or any shipping console setting.
FString Costs=TEXT("trial,steps,us_for_both_arms\n");
for(int32 Trial=0;Trial<12;++Trial)for(int32 Order=0;Order<2;++Order)
{
    const int32 NumSteps=((Trial+Order)%2==0)?2:4;
    FFPSBlueMageCuff Sample(3);
    const float Dt=NumSteps/120.f;
    double Start=0.;
    for(int32 N=-64;N<512;++N)
    {
        if(N==0)Start=FPlatformTime::Seconds();
        const float P=float(N)*0.14f;
        const FVector Drive(0.,180.*FMath::Sin(P),-165.-380.*FMath::Cos(P));
        for(int32 S=0;S<2;++S)
            Sample.Advance(S,FTransform::Identity,FVector::ForwardVector,27.3f,Drive,80.f*FMath::Sin(P),
                Dt,1.f,N==-64,FVector(.96,.28,0),FQuat::Identity);
    }
    const double Us=(FPlatformTime::Seconds()-Start)*1.e6/512.;
    Costs+=FString::Printf(TEXT("%d,%d,%.5f\n"),Trial,NumSteps,Us);
}
if(!SaveText(Costs,TEXT("steps.csv")))return 35;

// Inspect the actual cooked-for-editor vertex expressions, retaining just
// the position references to disambiguate current vs previous actor space.
FString Expressions;
for(const FString& Ref:Masters)
{
    auto* Base=Cast<UMaterialInterface>(FSoftObjectPath(Ref).ResolveObject());
    auto* MatResource=Base?Base->GetMaterialResource(GMaxRHIShaderPlatform):nullptr;
    FString Generated;
    const bool bReady=MatResource&&MatResource->GetMaterialExpressionSource(Generated);
    Expressions+=FString::Printf(TEXT("%s ready=%d length=%d\n"),*Ref,bReady,Generated.Len());
    TArray<FString> SourceLines;
    Generated.ParseIntoArrayLines(SourceLines);
    for(const auto& Line:SourceLines)
        if(Line.Contains(TEXT("ActorWorldPosition"))||Line.Contains(TEXT("GetPreviousWorldPosition"))||
            Line.Contains(TEXT("PreviousWorldPositionOffset"))||Line.Contains(TEXT("ActorTranslatedWorldPosition")))
            Expressions+=Line.Left(1024)+TEXT("\n");
}
if(!SaveText(Expressions,TEXT("position-references.txt")))return 36;
UE_LOG(LogTemp,Display,TEXT("CUFF_JUMP_DONE %s"),*Dir);
