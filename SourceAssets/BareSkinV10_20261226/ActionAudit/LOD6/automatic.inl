// Offscreen distance sweeps. No forced LOD, including on the leader.
// Advance the isolated preview scene's frame number so that the render thread
// can consume its previous frame's measured screen size.
static bool DistanceSweep(const FString& Dir,const FString& Key,UWorld* World,
    USceneCaptureComponent2D* Capture,USkeletalMeshComponent* Rig,USkeletalMeshComponent* Part,
    UFPSArmJointCorrectiveComponent* Control,const FVector& Eye,const FRotator& View)
{
    const auto* Mesh=Part->GetSkeletalMeshAsset();
    Rig->SetForcedLOD(0);Part->SetForcedLOD(0);
    if(Part!=Rig)Capture->ShowOnlyComponent(Rig);
    TArray<float> Samples;
    for(const auto* Comp:{Rig,Part})
    {
        const auto* Asset=Comp->GetSkeletalMeshAsset();
        if(!Asset)return false;
        for(int32 L=1;L<Asset->GetLODNum();++L)
        {
            const auto* Info=Asset->GetLODInfo(L);
            Samples.AddUnique(Info->ScreenSize.Default);
        }
    }
    Samples.Sort([](float A,float B){return A>B;});
    const int32 N=Samples.Num();if(!N)return false;
    TArray<float> Diameters;
    Diameters.Add(0.f);
    for(int32 I=0;I<N;++I)
    {
        const float Upper=Samples[I];
        const float Lower=I+1<N?Samples[I+1]:0.f;
        Diameters.Add((Upper+Lower)*.5f);
    }
    for(int32 I=N-1;I>=0;--I)
    {
        const float Back=Diameters[I];
        Diameters.Add(Back);
    }
    FString Rows;
    for(int32 J=0;J<Diameters.Num();++J)
    {
        const float Size=Diameters[J];
        const float ScreenScale=448.f/320.f/FMath::Tan(FMath::DegreesToRadians(.5f*Capture->FOVAngle));
        const auto Bounds=Rig->Bounds;
        const double Dist=Size>0?Bounds.SphereRadius*ScreenScale/Size:0.;
        Capture->SetWorldLocationAndRotation(Size>0?Bounds.Origin-View.Vector()*Dist:Eye,View);
        int32 Drawn=-1,Desired=-1,Leader=-1;
        float Factor=0;
        for(int32 Pass=0;Pass<5;++Pass)
        {
            World->Scene->IncrementFrameNumber();
            Rig->UpdateLODStatus();
            if(Part!=Rig)Part->UpdateLODStatus();
            Rig->TickAnimation(0.f,false);Rig->RefreshBoneTransforms();
            if(Part!=Rig)Part->UpdateFollowerComponent();
            Control->AuditApply();
            Rig->MarkRenderDynamicDataDirty();Part->MarkRenderDynamicDataDirty();
            World->SendAllEndOfFrameUpdates();
            Capture->CaptureScene();FlushRenderingCommands();
        }
        auto* MO=Part->GetMeshObject();auto* Driver=Rig->GetMeshObject();if(!MO||!Driver)return false;
        ENQUEUE_RENDER_COMMAND(ReadAutoLOD)([MO,Driver,&Drawn,&Desired,&Factor,&Leader](FRHICommandListImmediate&){
            Drawn=MO->GetLOD();Desired=MO->MinDesiredLODLevel;Factor=MO->MaxDistanceFactor;Leader=Driver->GetLOD();
        });
        FlushRenderingCommands();
        Rows+=FString::Printf(TEXT("%s,%d,%d,%.6f,%.6f,%.4f,%d,%d,%d,%d,%d,%d\n"),*Key,J,Mesh->GetLODNum(),Size,Factor,Dist,Desired,Drawn,Part->GetPredictedLODLevel(),Leader,Part->GetForcedLOD(),Rig->GetForcedLOD());
    }
    return FFileHelper::SaveStringToFile(Rows,*(Dir/TEXT("distance.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM,&IFileManager::Get(),FILEWRITE_Append);
}
