    // Review-only editor shim. No clock changes, gameplay logic or asset saves in the source project.
    static FAutoConsoleCommandWithWorldAndArgs Take(TEXT("fisher.SampleDock"),TEXT("Sample resident at seconds and delta"),
        FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args,UWorld* W)
    {
        if (!IsRunningCommandlet() || !W || W->IsGameWorld() || Args.Num()<2) return;
        static TWeakObjectPtr<AFishingCabinFisher> Subject;
        AFishingCabinFisher* NPC=Subject.Get();
        if (!NPC || NPC->GetWorld()!=W)
        {
            FActorSpawnParameters Params;
            Params.ObjectFlags|=RF_Transient;
            Params.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
            const FTransform Cabin(FRotator(0.,116.,0.),FVector(-29750.,50570.,-615.));
            const FVector Dock=Cabin.TransformPosition(FVector(1680.,0.,-60.));
            NPC=W->SpawnActor<AFishingCabinFisher>(Dock+FVector(0,0,88),FRotator(0,116,0),Params);
            if (!NPC) return;
            Subject=NPC;
            NPC->HorseId=FGuid(4,3,2,1);
            NPC->Travel.Task=EFisherTask::Fishing;
            NPC->Travel.Feet=Dock;
            NPC->Travel.Hooves=FVector(-29355.,49880.,-615.);
            NPC->Travel.Facing=FRotator::CompressAxisToShort(116.);
            NPC->Travel.Duration=900.f;
            NPC->ApplyTransforms(0.f);
            NPC->StartLoad();
            if (NPC->Residency) NPC->Residency->WaitUntilComplete();
            NPC->Bind();
            if (!NPC->bResident) {UE_LOG(LogTemp,Error,TEXT("DOCKFILM bind failed"));return;}
            NPC->bClose=true;
            NPC->NextPresence=1.e9;
            NPC->Body->SetVisibility(true,true);
            NPC->Body->SetUpdateAnimationInEditor(true);
            NPC->Head->SetUpdateAnimationInEditor(true);
            NPC->Horse->SetVisibility(false,true);
            NPC->SetActorHiddenInGame(false);
            FPSWorkerHeadAppearance::SetWorkerHeadVisibility(NPC->Head,NPC->Grooms,true,false);
            UE_LOG(LogTemp,Display,TEXT("DOCKFILM ready %s"),*Dock.ToString());
        }
        if (!NPC->bResident) return;
        const float T=FCString::Atof(*Args[0]);
        const float Dt=FCString::Atof(*Args[1]);
        NPC->Travel.Since=NPC->Clock()-T;
        NPC->Present(Dt);
        for (USkeletalMeshComponent* Part:{NPC->Body.Get(),NPC->Head.Get()})
        {
            Part->TickAnimation(Dt,false);
            Part->RefreshBoneTransforms();
            Part->RefreshFollowerComponents();
            Part->UpdateComponentToWorld();
            Part->MarkRenderDynamicDataDirty();
        }
        NPC->Clothing->UpdateComponentToWorld();
        NPC->Clothing->MarkRenderDynamicDataDirty();
        FPSWorkerHeadAppearance::NotifyWorkerHeadMoved(NPC->Head,NPC->Grooms);
        if (Args.Num()>2 && Args[2]==TEXT("rig"))
        {
            static TArray<uint8> Stream;
            USkeletalMeshComponent* Pole=NPC->Fishing->GetWorldRodMeshComponent();
            if(!Pole)return;
            const auto Root=NPC->Body->GetComponentTransform();
            auto Emit=[&](const FTransform& Bone)
            {
                const auto& P=Bone.GetLocation();
                const auto& Q=Bone.GetRotation();
                const double Data[]={P.X,P.Y,P.Z,Q.X,Q.Y,Q.Z,Q.W};
                Stream.Append(reinterpret_cast<const uint8*>(Data),sizeof(Data));
            };
            for (const auto& Bone:NPC->Body->GetComponentSpaceTransforms()) Emit(Bone);
            const FTransform PoleToBody=Pole->GetComponentTransform().GetRelativeTransform(Root);
            Emit(PoleToBody);
            for(const auto& Bone:Pole->GetComponentSpaceTransforms()) Emit(Bone*PoleToBody);
            if (Args.Num()>3)
            {
                const FString Folder=FPaths::ProjectSavedDir();
                FString Keys;
                for (const auto* Part:{NPC->Body.Get(),Pole})
                {
                    if (Part==Pole) Keys+=TEXT("@pole\n");
                    for(int32 Index=0;Index<Part->GetNumBones();++Index)Keys+=Part->GetBoneName(Index).ToString()+TEXT("\n");
                }
                FFileHelper::SaveStringToFile(Keys,*(Folder/TEXT("parts.txt")));
                FFileHelper::SaveArrayToFile(Stream,*(Folder/TEXT("pose.bin")));
                UE_LOG(LogTemp,Display,TEXT("DOCKFILM Pose bytes %d"),Stream.Num());
                Stream.Reset();
            }
        }
        else if (Args.Num()>2)
        {
            auto* Rod=NPC->Fishing->GetWorldRodMeshComponent();
            UE_LOG(LogTemp,Display,TEXT("DOCKFILM t=%.2f wrist=%s tip=%s"),T,
                *NPC->Body->GetSocketLocation(TEXT("hand_r")).ToString(),
                Rod ? *Rod->GetSocketLocation(TEXT("rod_tip")).ToString():TEXT("absent"));
        }
    }));
