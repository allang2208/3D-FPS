// Isolated native first-person pose capture. No render, disk save slot or player profile.
#if WITH_EDITOR
if(FParse::Param(*Params,TEXT("SmartFeed")) && !bRealSaveForensic)
{
    const bool MatrixOnly=FParse::Param(*Params,TEXT("PulseMatrix"));
    FString Table=TEXT("primary,offhand,hand,frames,with_pose,phase_regressions,ready,retained,mag,port,passed\n");
    int32 Rows=0;
    TArray<double> LoadUsec;
    const bool bInitial=FParse::Param(*Params,TEXT("SourcePose"));
    FString Foregrip;FParse::Value(*Params,TEXT("Grip="),Foregrip);
    float CancelAt=.58f;FParse::Value(*Params,TEXT("CancelAt="),CancelAt);
    const bool bExtended=FParse::Param(*Params,TEXT("Variants"));
    const bool bSweep=FParse::Param(*Params,TEXT("FeedSweep"));
    const bool bCancelTest=FParse::Param(*Params,TEXT("CancelFeed"));
    const bool bAimTest=FParse::Param(*Params,TEXT("FromADS"));
    const TCHAR* GripOptions[]={TEXT("vertical_foregrip"),TEXT("canted_foregrip"),TEXT("tactical_vertical_foregrip"),TEXT("prism_handstop"),TEXT("angled_foregrip")};
    int32 Hz=100;
    FParse::Value(*Params,TEXT("FeedHz="),Hz);
    Hz=FMath::Clamp(Hz,30,200);
    const float Dt=1.f/Hz;
    struct FEntry { const TCHAR *Name,*Id,*Receiver; };
    static const FEntry Hosts[]={
        {TEXT("pulse"),TEXT("ue_g18"),TEXT("g18_pulse18")},
        {TEXT("g18"),TEXT("ue_g18"),TEXT("")},
        {TEXT("n9"),TEXT("ue_m1911"),TEXT("")},
        {TEXT("viper"),TEXT("ue_pit_viper2011"),TEXT("")},
        {TEXT("de"),TEXT("ue_desert_eagle"),TEXT("")},
        {TEXT("dw"),TEXT("ue_dan_wesson715"),TEXT("")},
        {TEXT("rsh"),TEXT("ue_rsh12"),TEXT("")},
        {TEXT("split"),TEXT("ue_m1911"),TEXT("m1911_split_bolt")},
        {TEXT("deadeye"),TEXT("ue_m1911"),TEXT("m1911_deadeye_bounty")},
        {TEXT("venom"),TEXT("ue_pit_viper2011"),TEXT("pit_viper_venom_bite")},
        {TEXT("vector"),TEXT("ue_pit_viper2011"),TEXT("pit_viper_vector_calibration")},
        {TEXT("ferro"),TEXT("ue_desert_eagle"),TEXT("de50_ferro_mkiv")},
        {TEXT("pyre"),TEXT("ue_desert_eagle"),TEXT("de50_sovereign_pyre")}
    };
    FString Only;FParse::Value(*Params,TEXT("Cases="),Only);
    TArray<FString> Select;Only.ReplaceInline(TEXT("+"),TEXT(","));Only.ParseIntoArray(Select,TEXT(","));
    int32 Failures=0;
    auto SaveStatic=[&](UStaticMesh* Mesh)
    {
        if(!Mesh||!Mesh->GetRenderData())return;
        const FString File=OutDir/(Mesh->GetName()+TEXT(".geom"));
        if(FPaths::FileExists(File))return;
        const auto& L=Mesh->GetRenderData()->LODResources[0];
        const auto& Vert=L.VertexBuffers.PositionVertexBuffer;
        TArray<uint8> Stream;FMemoryWriter W(Stream);
        int32 N=Vert.GetNumVertices(),K=L.IndexBuffer.GetNumIndices();W<<N<<K;
        for(int32 J=0;J<N;++J){auto V=Vert.VertexPosition(J);W<<V;}
        for(int32 J=0;J<K;++J){uint32 I=L.IndexBuffer.GetIndex(J);W<<I;}
        if(!FFileHelper::SaveArrayToFile(Stream,*File))++Failures;
    };
    if(!MatrixOnly)for(const TCHAR* File:{G18Feed::Rim,G18Feed::Lamp,G18Feed::Round,G18Feed::Lid,G18Feed::Carrier})
        SaveStatic(LoadObject<UStaticMesh>(nullptr,File));
    for(int32 K=0;K<UE_ARRAY_COUNT(Hosts);++K)
    for(int32 Case=0;Case<(MatrixOnly?9:(bSweep?17:4));++Case)
    {
        const auto& Entry=Hosts[K];const FString Key(Entry.Name);
        if(MatrixOnly)
        {
            if(K>6 && K!=11)continue;
        }
        else if((K>=7&&!bExtended)||(Case>=2&&K>=7)||(Case>=7 && K!=6))continue;
        const int32 Peer=MatrixOnly && Case?(Case==8?11:Case-1):K;
        const int32 Mode=MatrixOnly?(Case?2:0):Case<4?Case:Case>=7?(Case-7)%2:0;
        const bool bInterruption=!MatrixOnly && (bCancelTest || Case==5 || Case==6);
        const bool bFromADS=!MatrixOnly && (bAimTest || Case==4);
        const float InterruptTime=Case==6?.80f:CancelAt;
        const FString Attachment=!MatrixOnly && Case>=7?FString(GripOptions[(Case-7)/2]):Foregrip;
        const FString Tag=MatrixOnly?Key+TEXT("_")+FString(Case?Hosts[Peer].Name:TEXT("solo")):
            Key+(Case==4?TEXT("_Aim"):Case==5?TEXT("_Break"):Case==6?TEXT("_Seat"):
            Case>=7?TEXT("_")+Attachment+(Mode==1?TEXT("_L"):TEXT("_R")):
            FString(Mode==0?TEXT("_R"):Mode==1?TEXT("_L"):Mode==2?TEXT("_D"):TEXT("_S")));
        if(Select.Num() && !Select.Contains(Tag))continue;
        if(Mode==3&&!bExtended)continue;
        if(Mode==1&&(Key==TEXT("ferro")||Key==TEXT("pyre")))continue;
        Pawn->FireReleased();Pawn->AimReleased();
        auto Seed=Model->Snapshot();
        Seed.Items.Reset();Seed.ActiveWeaponSlot=6;Seed.ActiveProductionTool.Reset();Seed.DungeonRun={};
        for(int32 Side=0;Side<2;++Side)
        {
            if((Mode==0||Mode==3)&&Side)continue;
            if(Mode==1&&!Side)continue;
            const auto& Host=Hosts[Side?Peer:K];
            auto Item=Model->CreateItem(Host.Id);
            Item.Place=1;Item.Cell=Side?8:6;Item.Magazine=4;Item.VirtualMagazineAmmo=4;
            TSharedPtr<FJsonObject> Data;
            if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data),Data)||!Data)Data=MakeShared<FJsonObject>();
            auto Parts=MakeShared<FJsonObject>();
            if(*Host.Receiver)Parts->SetStringField(TEXT("body"),Host.Receiver);
            Parts->SetStringField(TEXT("tactical"),SmartMarkerLauncher::Id);
            if(Mode==3)
            {
                Parts->SetStringField(TEXT("muzzle"),K==6?TEXT("rsh12_heavy_suppressor"):K==5?TEXT("multi_caliber_suppressor"):TEXT("vex_30m_heavy"));
                if(K==6)Parts->SetStringField(TEXT("underbarrel"),TEXT("vertical_foregrip"));
            }
            if(!Attachment.IsEmpty() && K==6)Parts->SetStringField(TEXT("underbarrel"),Attachment);
            Data->SetObjectField(TEXT("gunsmith_parts"),Parts);Data->SetNumberField(TEXT("gunsmith_version"),1);
            Item.Data.Reset();FJsonSerializer::Serialize(Data.ToSharedRef(),TJsonWriterFactory<>::Create(&Item.Data));
            Item.LoadedAmmoType=Model->AmmoDefinitionFor(Item);
            Seed.AmmoPouch.Add(Item.LoadedAmmoType,80);Seed.Items.Add(Item);
        }
        auto Ammo=Model->CreateItem(TEXT("g18_pulse_marker"));
        Ammo.Place=0;Ammo.Cell=0;Ammo.Count=20;Seed.Items.Add(Ammo);
        if(!Model->CommitState(Seed)){++Failures;UE_LOG(LogTemp,Error,TEXT("FEED seed %s"),*Tag);continue;}
        FlushAsyncLoading();FAssetCompilingManager::Get().FinishAllCompilation();
        auto Step=[&](float D)
        {
            StepReal(D);
            if(Pawn->Hunt->IsComponentTickEnabled())Pawn->Hunt->TickComponent(D,LEVELTICK_All,nullptr);
            if(Pawn->HasOffhandPistol())
                if(auto* Other=Pawn->DualPistols->Hand(1).Mesh.Get())
                {
                    Other->TickAnimation(D,false);Other->RefreshBoneTransforms();Other->UpdateChildTransforms();
                }
        };
        for(int32 J=0;J<165;++J)Step(1.f/60.f);
        if(bFromADS){Pawn->AimPressed();for(int32 J=0;J<50;++J)Step(1.f/60.f);}
        USkeletalMeshComponent* Rigs[2]={Mode==1?nullptr:Pawn->AKMViewmodel.Get(),Mode==1||Mode==2?Pawn->DualPistols->Hand(1).Mesh.Get():nullptr};
        if((Mode!=1&&!Rigs[0])||((Mode==1||Mode==2)&&!Rigs[1])){++Failures;UE_LOG(LogTemp,Error,TEXT("FEED rig %s"),*Tag);continue;}
        TArray<uint8> Streams[2];FMemoryWriter A(Streams[0]),B(Streams[1]);
        auto Matrix=[](FMemoryWriter& W,const FMatrix& X)
        {
            for(int32 Axis=0;Axis<3;++Axis)for(int32 I=0;I<4;++I){float V=X.M[I][Axis];W<<V;}
        };
        auto PartName=[](UStaticMeshComponent* P){return GetNameSafe(P->GetStaticMesh());};
        auto Record=[&](int32 Side,int32 Frame)
        {
            auto* Rig=Rigs[Side];if(!Rig)return;
            auto* Mesh=Rig->GetSkeletalMeshAsset();
            auto* Port=SmartMarkerLauncher::On(Rig);
            auto& W=Side?B:A;
            if(!Mesh||!Port)return;
            const auto& Ref=Mesh->GetRefSkeleton();
            const auto& L=Mesh->GetResourceForRendering()->LODRenderData[0];
            const auto* WT=Rig->GetSkinWeightBuffer(0);
            const FTransform Eye=Pawn->FirstPersonCamera->GetComponentTransform();
            const FTransform Gun=Rig->GetSocketTransform(TEXT("WPN_root"));
            if(Frame==0)
            {
                FString Info=Mesh->GetPathName()+TEXT("\n");
                int32 N=Ref.GetNum(),V=L.GetNumVertices(),Num=L.MultiSizeIndexContainer.GetIndexBuffer()->Num(),Influences=WT->GetMaxBoneInfluences();
                W<<N<<V<<Num<<Influences;
                for(int32 I=0;I<N;++I)
                {
                    Info+=FString::Printf(TEXT("bone %s %d\n"),*Ref.GetBoneName(I).ToString(),Ref.GetParentIndex(I));
                    Matrix(W,FMatrix(Mesh->GetRefBasesInvMatrix()[I]));
                }
                const auto& PV=L.StaticVertexBuffers.PositionVertexBuffer;
                TArray<uint16> Skin;Skin.SetNumZeroed(V*Influences*2);
                for(const auto& S:L.RenderSections)
                {
                    const int32 M=S.MaterialIndex;
                    Info+=FString::Printf(TEXT("part %s %d %d %d\n"),*Mesh->GetMaterials()[M].MaterialSlotName.ToString(),S.BaseIndex,S.NumTriangles,Rig->IsMaterialSectionShown(M,0)?1:0);
                    for(uint32 J=S.BaseVertexIndex;J<S.BaseVertexIndex+S.NumVertices;++J)
                    for(int32 I=0;I<Influences;++I)
                    {
                        const uint16 Weight=WT->GetBoneWeight(J,I);
                        if(!Weight)continue;
                        const int32 SlotIndex=WT->GetBoneIndex(J,I);
                        if(!S.BoneMap.IsValidIndex(SlotIndex))continue;
                        Skin[(J*Influences+I)*2]=S.BoneMap[SlotIndex];Skin[(J*Influences+I)*2+1]=Weight;
                    }
                }
                for(int32 J=0;J<V;++J){auto Point=PV.VertexPosition(J);W<<Point;}
                W.Serialize(Skin.GetData(),Skin.Num()*sizeof(uint16));
                for(int32 I=0;I<Num;++I){uint32 Idx=L.MultiSizeIndexContainer.GetIndexBuffer()->Get(I);W<<Idx;}
                for(USceneComponent* Child:Rig->GetAttachChildren())
                {
                    auto* MeshPart=Cast<UStaticMeshComponent>(Child);
                    if(!MeshPart||!MeshPart->GetStaticMesh()||!MeshPart->IsVisible()||MeshPart->bHiddenInGame)continue;
                    SaveStatic(MeshPart->GetStaticMesh());
                    Info+=TEXT("add ")+PartName(MeshPart)+TEXT("\n");
                    Matrix(W,MeshPart->GetComponentTransform().GetRelativeTransform(Gun).ToMatrixWithScale());
                }
                FFileHelper::SaveStringToFile(Info,*(OutDir/(Tag+FString::FromInt(Side)+TEXT(".txt"))),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
            }
            FG18AmmoView View;
            const bool Active=Pawn->Hunt->ReadFeed(Side,View);
            float T=Frame<=0?0.f:(Frame-1)*Dt;
            int32 Loaded=Active?int32(View.Chamber):-1;W<<T<<Loaded<<View.Progress;
            for(int32 I=0;I<Ref.GetNum();++I)
                Matrix(W,Rig->GetBoneTransform(I).GetRelativeTransform(Eye).ToMatrixWithScale());
            Matrix(W,Port->GetComponentTransform().GetRelativeTransform(Eye).ToMatrixWithScale());
            for(const TCHAR* Id:{TEXT("SM_P18_Tracker"),TEXT("SM_P18_PortCollar"),TEXT("SM_P18_Carrier")})
            {
                FMatrix X=FMatrix::Identity;
                for(USceneComponent* Child:Port->GetAttachChildren())
                    if(auto* P=Cast<UStaticMeshComponent>(Child);P && PartName(P)==Id && P->IsVisible() && !P->bHiddenInGame)
                        X=P->GetComponentTransform().GetRelativeTransform(Eye).ToMatrixWithScale();
                Matrix(W,X);
            }
        };
        if(!MatrixOnly)for(int32 I=0;I<2;++I)Record(I,0);
        bool Triggered=true;
        for(int32 I=0;I<2;++I)if(Rigs[I])Triggered&=Pawn->Hunt->Toggle(I);
        // The offhand RSh12 finishes after 1.755s plus the stagger.
        const float Window=Mode==2?FMath::Max(PairedMarkerReload::Timing(PairedMarkerReload::Style(Entry.Id),0).Ready,
            PairedMarkerReload::Timing(PairedMarkerReload::Style(Hosts[Peer].Id),1).Ready+G18Feed::Stagger)+.22f:1.44f;
        const int32 Frames=FMath::CeilToInt(Hz*FMath::Max(1.44f,Window));
        if(MatrixOnly)
        {
            int32 Samples[2]={},Errors[2]={};
            float Prev[2]={};
            for(int32 Frame=0;Frame<Frames;++Frame)
            {
                Step(Dt);
                const double T0=FPlatformTime::Seconds();
                for(int32 J=0;J<2;++J)if(Rigs[J])
                {
                    FG18AmmoView V;
                    if(!Pawn->Hunt->ReadFeed(J,V) || !FMath::IsFinite(V.Progress) ||
                        V.Progress<Prev[J] || V.Progress>1.f)++Errors[J];
                    Prev[J]=V.Progress;
                    FG18LoadPose Pose;
                    if(Pawn->Hunt->ReadLoadPose(Rigs[J],Pose) && Pose.Weight>0.f &&
                        (Mode==2?(Pose.PairedReload && Pose.Sequence && Pose.PairMoving):Pose.Native.IsSet()))++Samples[J];
                }
                LoadUsec.Add((FPlatformTime::Seconds()-T0)*1.e6);
            }
            for(int32 J=0;J<2;++J)if(Rigs[J])
            {
                FG18AmmoView V;
                const bool Installed=SmartMarkerLauncher::On(Rigs[J])!=nullptr;
                const bool Seated=Pawn->Hunt->ReadFeed(J,V) && V.Chamber==1 && V.Progress==1.f && !V.Loading;
                Pawn->Hunt->Toggle(J);Pawn->Hunt->Toggle(J);
                FG18AmmoView Again;
                const bool Kept=Pawn->Hunt->ReadFeed(J,Again) && Again.Chamber==1 && !Again.Loading;
                const auto* Item=Model->Equipped(J?8:6);
                const int32 Mag=Item?int32(Item->Magazine):-1;
                const bool Good=Triggered && Installed && Seated && Kept && Mag==4 && !Errors[J] && Samples[J]>Hz/3;
                Table+=FString::Printf(TEXT("%s,%s,%d,%d,%d,%d,%d,%d,%d,%d,%d\n"),Entry.Name,Case?Hosts[Peer].Name:TEXT("solo"),
                    J,Frames,Samples[J],Errors[J],Seated,Kept,Mag,Installed,Good);
                ++Rows;
                if(!Good)++Failures;
                Pawn->Hunt->Toggle(J);
            }
            continue;
        }
        for(int32 I=1;I<=Frames;++I)
        {
            if(I>1)Step(Dt);
            if(bInterruption && I==int32(InterruptTime*Hz))for(int J=0;J<2;++J)if(Rigs[J])Pawn->Hunt->Toggle(J);
            for(int J=0;J<2;++J)Record(J,I);
        }
        bool Ok=Triggered;
        for(int32 I=0;I<2;++I)if(Rigs[I])
        {
            FG18AmmoView V;
            const bool Ready=Pawn->Hunt->ReadFeed(I,V) && V.Chamber==1 && !V.Loading;
            Ok&=(!Streams[I].IsEmpty() && (Ready||bInterruption));
            Ok&=FFileHelper::SaveArrayToFile(Streams[I],*(OutDir/(Tag+FString::FromInt(I)+TEXT(".bin"))));
            if(!bInterruption)Pawn->Hunt->Toggle(I);
        }
        UE_LOG(LogTemp,Display,TEXT("P18_MOTION %s %s source=%d frames=%d"),*Tag,Ok?TEXT("ready"):TEXT("FAILED"),bInitial,Frames);
        if(!Ok)++Failures;
    }
    if(MatrixOnly)
    {
        if(!FFileHelper::SaveStringToFile(Table,*(OutDir/TEXT("feeds.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))++Failures;
        if(!Select.Num() && Rows!=136)++Failures;
        int32 ArcErrors=0;
        double MinDelta=1.e9;
        for(int32 N=0;N<1024;++N)
        {
            const FVector Normal=(N%2)?FVector::UpVector:FVector::ZeroVector;
            FVector Bends[6];
            for(int32 J=0;J<6;++J)
            {
                Bends[J]=G18PulseArc::Offset(FVector(2000,0,0),N%4<2,uint16(N),J,6,Normal);
                if(Bends[J].ContainsNaN() || (N%2 && Bends[J].Z<=0.))++ArcErrors;
                for(int32 M=0;M<J;++M)MinDelta=FMath::Min(MinDelta,FVector::Dist(Bends[J],Bends[M]));
            }
        }
        if(ArcErrors || MinDelta<=.01)++Failures;
        LoadUsec.Sort();
        const FString Summary=FString::Printf(TEXT("rows=%d failures=%d hz=%d samples=%d query_p95_us=%.4f arc_errors=%d arc_min_delta_cm=%.4f"),
            Rows,Failures,Hz,LoadUsec.Num(),LoadUsec.IsEmpty()?0.:LoadUsec[LoadUsec.Num()*95/100],ArcErrors,MinDelta);
        UE_LOG(LogTemp,Display,TEXT("PULSE_MATRIX %s"),*Summary);
        FFileHelper::SaveStringToFile(Summary,*(OutDir/TEXT("matrix.txt")));
    }
    if(Pawn->HasActorBegunPlay())Pawn->EndPlay(EEndPlayReason::Quit);
    GI->Shutdown();GEngine->DestroyWorldContext(World);World->DestroyWorld(false);GI->RemoveFromRoot();
    FCommandLine::Set(*Original);
    return Failures?1:0;
}
#endif
