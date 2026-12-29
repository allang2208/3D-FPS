// Read-only opt-in comparison of JumpSmoothing01 and 02. Everything lives
// in the commandlet preview world. No shared meshes/configs are modified.
if(!GRHIGlobals.SupportsTimestampRenderQueries)return 50;
auto* HemMode=IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Outfit.OwnerHemJump"));
auto* SoftMode=IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Outfit.SoftRobeCuffJump"));
auto* BlueMode=IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Outfit.BlueMageCuffJump"));
if(!HemMode||!SoftMode||!BlueMode)return 51;
BlueMode->Set(1,ECVF_SetByCode);
auto* Wearer=World->SpawnActor<ADefaultPawn>();
auto* PC=World->SpawnActor<APlayerController>();
if(!Wearer||!PC)return 52;
PC->SetAsLocalPlayerController();
PC->Possess(Wearer);
if(Wearer->GetController()!=PC){Wearer->PossessedBy(PC);PC->SetPawn(Wearer);}
if(!PC->PlayerCameraManager)PC->PlayerCameraManager=World->SpawnActor<APlayerCameraManager>();
UE_LOG(LogTemp,Display,TEXT("TOGETHER_CAMERA local=%d controller=%d manager=%d"),
    int32(Wearer->IsLocallyControlled()),int32(Wearer->GetController()==PC),int32(PC->PlayerCameraManager!=nullptr));
if(!Wearer->IsLocallyControlled()||!PC->PlayerCameraManager||Wearer->GetController()!=PC)return 53;
auto* Manager=PC->PlayerCameraManager.Get();
if(!FFPSOwnerRobeDrape::MaterialPath().TryLoad())return 54;
Cam->ShowFlags.SetTemporalAA(true);
const FString Results=Dir/TEXT("combined.csv");
FString Csv=TEXT("item,body,hz,down,run,frame,phase,version,first,cuff,control,prepare,solve,write,coverage,detail,gpu,repeat,particles,panels,channels,blend,point_x,point_y,point_z\n");
auto SaveCombined=[&]()
{
    return FFileHelper::SaveStringToFile(Csv,*Results,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
};
auto GPUTime=[&]() -> int64
{
    FRenderQueryRHIRef Start,End;
    Mark(Start);
    Cam->CaptureScene();
    Mark(End);
    FlushRenderingCommands();
    uint64 A=0,B=0;
    return Start&&End&&RHIGetRenderQueryResult(Start,A,true)&&RHIGetRenderQueryResult(End,B,true)&&B>A?int64(B-A):-1;
};
auto Micro=[](uint64 A,uint64 B){return FPlatformTime::ToSeconds64(B-A)*1.e6;};
struct FViewSample
{
    TArray<FVector3f> CPUSkin;
    TArray<FMatrix44f> RefToLocal;
    UViewClothTimingMesh* Skirt=nullptr;
    USkeletalMeshComponent* Sleeve=nullptr;
    FFPSOutfitSecondaryMotion Cuffs;
    FFPSOwnerHemJump Control;
    FFPSRobeHemEnvelope Envelope;
    int32 Interactors=0;
};
const TCHAR* Labels[]={TEXT("blue_mage_robe"),TEXT("archmage_robe"),TEXT("observatory_scholar_robe"),
                       TEXT("arcane_templar_cuirass"),TEXT("priestess_guard_cuirass")};
const bool Counter=FParse::Param(*Params,TEXT("ClothCounter"));
FString PanelVersion;
const bool Panels=FParse::Value(*Params,TEXT("PanelCompare="),PanelVersion);
if(Panels&&(!PanelVersion.StartsWith(TEXT("R"))||!PanelVersion.Mid(1).IsNumeric()))return 90;
FString PanelTimes=TEXT("garment,action,run,frame,version,skin_us,vertices\n");
const bool Ablate=FParse::Param(*Params,TEXT("HemBreakdown"));
const bool CandidateRun=FParse::Param(*Params,TEXT("HemCandidate"));
const bool Compare=FParse::Param(*Params,TEXT("HemCompare"));
const bool StudyOwner=CandidateRun||Compare;
FString SavedCut=TEXT("Cover42");
FParse::Value(*Params,TEXT("HemCut="),SavedCut);
if(StudyOwner&&HemStudy::CandidatePath(SavedCut).IsEmpty())return 66;
TArray<FString> Studies={FString()};
if(Ablate)Studies={TEXT("same"),TEXT("noCCD"),TEXT("noSelf"),TEXT("noBodies"),TEXT("noUpper"),TEXT("oneStep"),TEXT("halfIter")};
if(CandidateRun)Studies={TEXT("same"),TEXT("Cover42"),TEXT("Cover48"),TEXT("Cover54")};
const bool WaistTrial=Compare&&SavedCut==TEXT("Cover46");
if(Compare)
{
    Studies={SavedCut};
    if(WaistTrial)Studies.Add(TEXT("same"));
}
struct FTrialRate{int32 Hz;bool Down;bool Same=false;const TCHAR* Action=nullptr;};
TArray<FTrialRate> Trials={{60,true},{60,false},{30,true},{120,true},{144,true}};
if(Counter)Trials={{60,true,true},{60,true},{60,false}};
if(Ablate)Trials={{60,true}};
if(StudyOwner)
{
    Trials={{60,true},{60,true,false,TEXT("Rifle.Walk.Fwd")},{60,true,false,TEXT("Unarmed.Walk.Fwd")},
        {60,true,false,TEXT("Crouch.Walk.Fwd")},{60,true,false,TEXT("JumpRun")}};
    if(Compare){Trials.Add({30,true});Trials.Add({120,true});Trials.Add({144,true});}
}
if(Panels)
{
    Studies={TEXT("BlueOwner"),TEXT("BlueWorld"),TEXT("GuardOwner"),TEXT("GuardWorld")};
    Trials={{60,true},{60,true,false,TEXT("Rifle.Walk.Fwd")},{60,true,false,TEXT("Crouch.Walk.Fwd")},{60,true,false,TEXT("JumpRun")}};
}
int32 Rounds=4;
FParse::Value(*Params,TEXT("ClothRounds="),Rounds);
Rounds=FMath::Clamp(Rounds,2,10);
const bool Mini=FParse::Param(*Params,TEXT("ClothPilot"));
const bool SkipGpu=FParse::Param(*Params,TEXT("ClothCpuOnly"));
const bool PanelControls=Panels&&SkipGpu&&FParse::Param(*Params,TEXT("PanelControl"));
UE_LOG(LogTemp,Display,TEXT("TOGETHER_BEGIN %dx%d arm=%s clip=%s rounds=%d"),W,H,*ArmPath,*AnimPath,Rounds);
for(int32 Pass=0;Pass<(PanelControls?2:1);++Pass)
for(const FString& Study:Studies)
for(int32 Kind=0;Kind<((Ablate||StudyOwner)?1:Counter?3:5);++Kind)for(int32 BodyIndex=StudyOwner?1:0;BodyIndex<2;++BodyIndex)
{
    if(Panels&&(BodyIndex!=1||Kind!=(Study.StartsWith(TEXT("Blue"))?0:4)))continue;
    const bool Outside=Panels&&Study.EndsWith(TEXT("World"));
    const TCHAR* Label=(Ablate||StudyOwner||Panels)?*Study:Labels[Kind];
    const TCHAR* BodyName=BodyIndex?TEXT("Kaitlin"):TEXT("Jason");
    const FString Id=FString(TEXT("ue_"))+Labels[Kind];
    const auto Catalog=BodyIndex?Config->GetObjectField(TEXT("body_variants"))->GetObjectField(TEXT("kaitlin")):Config;
    const auto Outfit=Catalog->GetObjectField(TEXT("items"))->GetObjectField(Id);
    const FString SkirtPath=Panels?KaitlinPanel::OriginalGarment(Study):StudyOwner?FString(HemStudy::Legacy):Outfit->GetObjectField(Outside?TEXT("rig_meshes"):TEXT("owner_body_meshes"))->GetStringField(BodyName);
    const auto* Style=FFPSRobeCuffStyle::Find(FName(*Id));
    const auto Original=Outfit->GetObjectField(TEXT("rig_meshes"))->GetStringField(TEXT("M4"));
    const FString ArmMeshPath=Style?FFPSBlueMageCuff::TailoredPath(Original,Style):Original;
    UE_LOG(LogTemp,Display,TEXT("TOGETHER_LOAD %s %s %s %s"),Label,BodyName,*SkirtPath,*ArmMeshPath);
    auto* CoatMesh=LoadObject<USkeletalMesh>(nullptr,*SkirtPath);
    const bool Released=Compare&&Study==SavedCut;
    auto* Alternate=Released?LoadObject<USkeletalMesh>(nullptr,*HemStudy::CandidatePath(SavedCut)):CoatMesh;
    if(Panels)
    {
        const FString NewPath=TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/PanelRetopo/")+PanelVersion+TEXT("/SK_Panel_")+Study+TEXT("_")+PanelVersion;
        Alternate=Pass==1?CoatMesh:LoadObject<USkeletalMesh>(nullptr,*NewPath);
        if(!Alternate||(Pass==0&&Alternate==CoatMesh))return 91;
        UE_LOG(LogTemp,Display,TEXT("PANEL_PAIR %s %s %s"),Pass==1?TEXT("AA"):TEXT("AB"),*SkirtPath,*Alternate->GetPathName());
    }
    if(Released)
    {
        FAssetCompilingManager::Get().FinishAllCompilation();
        if(!HemStudy::Verify(CoatMesh,Alternate))return 67;
        HemStudy::Describe(Alternate,TEXT("released"));
    }
    auto* CuffMesh=LoadObject<USkeletalMesh>(nullptr,*ArmMeshPath);
    if(!CoatMesh||!CuffMesh||CoatMesh->GetMeshClothingAssets().IsEmpty())return 55;
    if(Study==TEXT("same"))
    {
        HemStudy::Describe(CoatMesh,TEXT("owner"));
        const FString Other=Outfit->GetObjectField(TEXT("rig_meshes"))->GetStringField(BodyName);
        if(auto* WorldRobe=LoadObject<USkeletalMesh>(nullptr,*Other))HemStudy::Describe(WorldRobe,TEXT("world"));
    }
    TArray<FString> Surfaces;
    if(Style)FFPSBlueMageCuff::AddMaterials(Surfaces,3,Style);
    for(const auto& Path:Surfaces)if(!LoadObject<UMaterialInterface>(nullptr,*Path))return 56;
    FAssetCompilingManager::Get().FinishAllCompilation();
    const auto& Ref=CoatMesh->GetRefSkeleton();
    const auto& Local=Ref.GetRefBonePose();
    const int32 ThighL=Ref.FindBoneIndex(TEXT("thigh_l")),ThighR=Ref.FindBoneIndex(TEXT("thigh_r"));
    const int32 CalfL=Ref.FindBoneIndex(TEXT("calf_l")),CalfR=Ref.FindBoneIndex(TEXT("calf_r"));
    if(ThighL<0||ThighR<0||CalfL<0||CalfR<0)return 57;
    FViewSample Pair[2];
    for(auto& Unit:Pair)
    {
        const bool bSecond=(&Unit==&Pair[1]);
        HemStudy::FScopedPreview Candidate(CoatMesh,!Compare&&!Panels&&bSecond?Study:FString());
        if(!Candidate.bValid)return 68;
        auto* Worn=bSecond?Alternate:CoatMesh;
        Rig->SetWorldTransform(PoseSpace);
        Unit.Sleeve=Part(CuffMesh,Rig);
        if(Style&&!Outside)
        {
            if(!FFPSBlueMageCuff::Bind(*Unit.Sleeve,Surfaces,Style))return 58;
            Unit.Cuffs.Initialize(Rig,Unit.Sleeve,true,3,Style);
        }
        auto* BodyPart=NewObject<UViewClothTimingMesh>(Wearer,NAME_None,RF_Transient);
        Unit.Skirt=BodyPart;
        Wearer->AddInstanceComponent(BodyPart);
        BodyPart->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        BodyPart->SetSkeletalMeshAsset(Worn);
        BodyPart->SetForcedLOD(1);
        BodyPart->SetCastShadow(false);
        BodyPart->SetDisablePostProcessBlueprint(true);
        BodyPart->SetBoundsScale(1.25f);
        BodyPart->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        Studio->AddComponent(BodyPart,FTransform(FRotator(0,-90,0)));
        BodyPart->SetComponentSpaceTransformsDoubleBuffering(false);
        BodyPart->RefreshBoneTransforms();
        auto& Sims=BodyPart->GetClothingSimulationInstances();
        const auto& Assets=Worn->GetMeshClothingAssets();
        if(Sims.IsEmpty())
        {
            auto* Factory=UClothingSimulationFactory::GetClothingSimulationFactory(Assets[0]);
            if(!Factory)return 59;
            FClothingSimulationInstance::FFactoryAssetGroup Group(Factory,Assets.Num());
            for(int32 K=0;K<Assets.Num();++K)Group.AddClothingAsset(Assets[K],K);
            Sims.Emplace(BodyPart,Group);
        }
        BodyPart->ResumeClothingSimulation();
        BodyPart->ClothBlendWeight=1.f;
        for(const auto& Asset:Worn->GetMeshClothingAssets())
        {
            auto* Driver=BodyPart->GetClothingSimulationInteractor(Asset->GetFName());
            const bool Bound=Driver&&Driver->GetClothingInteractor(Asset->GetFName());
            Unit.Interactors+=int32(Bound);
            UE_LOG(LogTemp,Display,TEXT("TOGETHER_CLOTH %s interactor=%d"),*Asset->GetName(),int32(Bound));
        }
        if(Style&&!Outside)
        {
            Unit.Envelope.Initialize(BodyPart);
            if(!Unit.Envelope.bReady)return 60;
            if(Kind==0&&!Outside)
            {
                FFPSOwnerRobeDrape::Attach(Unit.Envelope);
                if(!Unit.Envelope.OwnerDetail)return 61;
            }
        }
        UE_LOG(LogTemp,Display,TEXT("TOGETHER_BOUND %s %s sims=%d suspended=%d interactors=%d detail=%d"),
            Label,BodyName,Sims.Num(),int32(BodyPart->IsClothingSimulationSuspended()),Unit.Interactors,int32(Unit.Envelope.OwnerDetail.IsValid()));
    }
    if(GShaderCompilingManager)GShaderCompilingManager->FinishAllCompilation();
    UTexture::ForceUpdateTextureStreaming();IStreamingManager::Get().StreamAllResources(0.f);
    World->SendAllEndOfFrameUpdates();FlushRenderingCommands();
    auto Display=[&](FViewSample& Unit,bool WithArm=true,bool WithSkirt=true)
    {
        Cam->ClearShowOnlyComponents();
        if(!Outside){Cam->ShowOnlyComponent(Rig);Cam->ShowOnlyComponent(Skin);}
        if(WithArm&&!Outside)Cam->ShowOnlyComponent(Unit.Sleeve);
        if(WithSkirt)Cam->ShowOnlyComponent(Unit.Skirt);
    };
    for(const auto& Trial:Trials)
    {
        if(WaistTrial&&!Released&&(!Trial.Action||
            (FCString::Strcmp(Trial.Action,TEXT("Crouch.Walk.Fwd"))!=0&&FCString::Strcmp(Trial.Action,TEXT("Rifle.Walk.Fwd"))!=0)))continue;
        if(Mini&&(Trial.Hz!=60||!Trial.Down))continue;
        FString TrialLabel=Trial.Action?Study+TEXT("_")+Trial.Action:FString(Label);
        if(PanelControls)TrialLabel=FString(Pass==1?TEXT("AA_"):TEXT("AB_"))+TrialLabel;
        TUniquePtr<FArchive> Writer;
        if(StudyOwner||Panels)
        {
            Writer.Reset(IFileManager::Get().CreateFileWriter(*(Dir/(TrialLabel+FString::Printf(TEXT("_%d.bin"),Trial.Hz)))));
            if(!Writer)return 69;
        }
        USkeletalMeshComponent* BodyPose=nullptr;
        UAnimSequence* BodyAnim=nullptr;
        if(Trial.Action)
        {
            FString Text;FObj Player;
            if(!FFileHelper::LoadFileToString(Text,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/player_body.json")))||
                !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Player))return 70;
            const FString ActionPath=Player->GetObjectField(TEXT("body_variants"))->GetObjectField(TEXT("kaitlin"))
                ->GetObjectField(TEXT("clips"))->GetStringField(Trial.Action);
            BodyAnim=LoadObject<UAnimSequence>(nullptr,*ActionPath);
            if(!BodyAnim)return 71;
            BodyPose=NewObject<USkeletalMeshComponent>(Wearer);
            Wearer->AddInstanceComponent(BodyPose);
            BodyPose->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            BodyPose->SetSkeletalMeshAsset(CoatMesh);
            BodyPose->SetDisablePostProcessBlueprint(true);
            BodyPose->bDisableClothSimulation=true;
            BodyPose->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
            Studio->AddComponent(BodyPose,FTransform::Identity);
            BodyPose->SetAnimationMode(EAnimationMode::AnimationSingleNode);
            BodyPose->PlayAnimation(BodyAnim,false);
            BodyPose->SetPlayRate(0.f);
            UE_LOG(LogTemp,Display,TEXT("HEM_ANIM %s %.5f"),*ActionPath,BodyAnim->GetPlayLength());
        }
        const float Dt=1.f/Trial.Hz;
        const int32 Count=Mini?Trial.Hz:Trial.Hz*3/2;
        const int32 Warm=Mini?18:Trial.Hz/2;
        const bool Draw=!Ablate&&!CandidateRun&&!Counter&&!SkipGpu&&Trial.Hz==60&&Trial.Down&&(!Trial.Action||Panels);
        const float Tilt=Trial.Down?-64.f:(Counter?15.f:0.f);
        const FQuat Aim=FRotator(Tilt,0,0).Quaternion();
        for(auto& Unit:Pair)
        {
            // HardResetSimulation reloads solver parameters from the asset.
            // Keep transient configuration trials in force for this reload.
            const bool bReload=Ablate&&(&Unit==&Pair[1])&&Study!=TEXT("noBodies")&&Study!=TEXT("noUpper");
            HemStudy::FScopedPreview SolverSettings(CoatMesh,bReload?Study:FString());
            Unit.Control={};
            if(Style&&!Outside)Unit.Cuffs.Tick(.2f);
            for(auto& Sim:Unit.Skirt->GetClothingSimulationInstances())
            {
                Sim.FillContextAndPrepareTick(Unit.Skirt,Dt,false);
                Sim.HardResetSimulation();
            }
        }
        for(int32 N=-Warm;N<Count*(Mini?1:Rounds);++N)
        {
            const int32 Run=N<0?-1:N/Count;
            const int32 Frame=N<0?N:N%Count;
            const double Time=FMath::Max(0,N)*double(Dt);
            const double J=Trial.Action&&!TrialLabel.EndsWith(TEXT("JumpRun"))?-1.:Frame*double(Dt)-.40;
            const double Rise=FMath::Max(0.,650.*J-999.6*J*J);
            const double VZ=Rise>0.?650.-1999.2*J:0.;
            const TCHAR* Phase=J<=0.?TEXT("stride"):J<.16?TEXT("takeoff"):Rise>0.?TEXT("air"):J<.84?TEXT("land"):TEXT("recover");
            const FVector Root(Time*155.,0,Rise);
            Wearer->SetActorLocation(Root);
            if(auto* Move=Wearer->GetMovementComponent())Move->Velocity=FVector(155.,0,VZ);
            const FVector Eye=Root+FVector(11,0,160);
            FMinimalViewInfo POV;POV.Rotation=FRotator(Tilt-15.f,2,0);POV.Location=Eye;POV.FOV=96;
            if(Outside)
            {
                const FVector Offset=TrialLabel.Contains(TEXT("Crouch"))?FVector(-233,101,98):FVector(246,-64,107);
                POV.Location=Root+Offset;
                POV.Rotation=(FVector(0,0,TrialLabel.Contains(TEXT("Crouch"))?78.:96.)-Offset).Rotation();
                POV.FOV=49.f;
            }
            Manager->SetCameraCachePOV(POV);
            Cam->SetWorldLocationAndRotation(POV.Location,POV.Rotation);Cam->FOVAngle=POV.FOV;
            Rig->SetWorldTransform(FTransform(Aim*PoseSpace.GetRotation(),Eye-Aim.RotateVector(FVector(-7,2,7))));
            ++GFrameCounter;World->TimeSeconds+=Dt;World->DeltaTimeSeconds=Dt;
            ENQUEUE_RENDER_COMMAND(ViewClothFrame)([](FRHICommandListImmediate&){++GFrameNumberRenderThread;});
            Animate(Rig,FMath::RoundToInt(FMath::Clamp(J,0.,double(Clip->GetPlayLength()))/Step));
            TArray<FTransform> Bones=Local;
            const double Stride=FMath::Sin(Time*2.*UE_PI*1.3333)*.24;
            for(int32 B=0;B<Bones.Num();++B)
            {
                const int32 P=Ref.GetParentIndex(B);
                if(P!=INDEX_NONE)Bones[B]*=Bones[P];
                if(B==ThighL||B==ThighR||B==CalfL||B==CalfR)
                {
                    const double Swing=(B==ThighL||B==CalfL)?Stride:-Stride;
                    const double Angle=(B==ThighL||B==ThighR)?Swing+.0025*Rise:-FMath::Max(0.,Swing)-.004*Rise;
                    Bones[B].SetRotation(FQuat(FVector::ForwardVector,Angle)*Bones[B].GetRotation());
                }
            }
            if(BodyPose)
            {
                const float Position=TrialLabel.EndsWith(TEXT("JumpRun"))?FMath::Clamp(float(J),0.f,BodyAnim->GetPlayLength()):
                    FMath::Fmod(float(Time),BodyAnim->GetPlayLength());
                BodyPose->SetPosition(Position,false);BodyPose->TickAnimation(0,false);BodyPose->RefreshBoneTransforms();
                Bones=BodyPose->GetComponentSpaceTransforms();
                if(Bones.Num()!=Local.Num())return 72;
            }
            const int32 First=(N+Warm+FMath::Max(0,Run))&1;
            for(int32 Order=0;Order<2;++Order)
            {
                const int32 V=First^Order;
                // Counter run first compares two instances of the earlier release,
                // then swaps the physical instances used for the A/B comparison.
                const int32 Treatment=(Ablate||StudyOwner||Panels)?1:Trial.Same?0:V;
                auto& Unit=Pair[Counter?1-V:V];
                auto* Skirt=Unit.Skirt;
                SoftMode->Set(Treatment,ECVF_SetByCode);
                HemMode->Set(Treatment,ECVF_SetByCode);
                if(HemMode->GetInt()!=Treatment||SoftMode->GetInt()!=Treatment||BlueMode->GetInt()!=1)return 62;
                Skirt->SetWorldLocation(Root);
                Skirt->GetEditableComponentSpaceTransforms()=Bones;
                Skirt->FinalizeBoneTransform();
                Skirt->ResetClothTeleportMode();
                auto& Sims=Skirt->GetClothingSimulationInstances();
                const uint64 A=FPlatformTime::Cycles64();
                if(Style&&!Outside)Unit.Cuffs.Tick(Dt);
                const uint64 B=FPlatformTime::Cycles64();
                if(Treatment&&!Outside)Unit.Control.Update(*Skirt,Dt);
                const uint64 C=FPlatformTime::Cycles64();
                for(auto& Sim:Sims)
                {
                    Sim.FillContextAndPrepareTick(Skirt,Dt,false);
                    Sim.SyncClothingInteractor();
                }
                const uint64 D=FPlatformTime::Cycles64();
                for(auto& Sim:Sims)Sim.Simulate();
                const uint64 E=FPlatformTime::Cycles64();
                Skirt->WriteTimingPose();
                const uint64 F=FPlatformTime::Cycles64();
                if(Style&&!Outside)Unit.Envelope.Update(false,Dt);
                const uint64 G=FPlatformTime::Cycles64();
                if(Unit.Envelope.OwnerDetail)Unit.Envelope.OwnerDetail->Update(Unit.Envelope,Dt);
                const uint64 Last=FPlatformTime::Cycles64();
                Skirt->MarkRenderDynamicDataDirty();
                Skirt->ForceMotionVector();
                const auto& Cloth=Skirt->GetCurrentClothingData_AnyThread();
                const bool Multi=WaistTrial&&Trial.Action;
                if(Panels&&(PanelControls?Run>=0:Run==0))
                {
                    if(!Cloth.Contains(0)||!PanelSnapshot(*Writer,*CoatMesh,Bones,Cloth[0],N,V))return 93;
                }
                else if(!Panels&&Writer&&(Multi?Run>=0:Run==0)&&(!Cloth.Contains(0)||!HemStudy::Snapshot(*Writer,*CoatMesh,Bones,Cloth[0],N,V)))return 73;
                int32 Particles=0;
                FVector Point=FVector::ZeroVector;
                for(const auto& Entry:Cloth)
                {
                    const auto& Pos=Entry.Value.Positions;
                    Particles+=Pos.Num();
                    if(Entry.Key==0)for(int32 I=0;I<Pos.Num();I+=17)Point+=FVector(Pos[I]);
                }
                float Blend=0.f;
                if(Unit.Envelope.OwnerDetail)
                {
                    auto* Mat=Cast<UMaterialInstanceDynamic>(Skirt->GetMaterial(Skirt->GetMaterialIndex(TEXT("RobeSkirt"))));
                    FLinearColor P=FLinearColor::Transparent;
                    if(Mat)Mat->GetVectorParameterValue(FMaterialParameterInfo(TEXT("OwnerSkirtPose")),P);
                    Blend=P.A;
                }
                const int32 Channels=Unit.Sleeve->GetCustomPrimitiveData().Data.Num();
                if(N==0)
                {
                    if(Ablate||StudyOwner||Panels)if(auto* Solver=Skirt->GetClothingSimulationInteractor())
                        UE_LOG(LogTemp,Display,TEXT("HEM_ACTUAL %s %s v=%d dynamic=%d fixed=%d steps=%d iter=%d"),
                            Label,BodyName,V,Solver->GetNumDynamicParticles(),Solver->GetNumKinematicParticles(),Solver->GetNumSubsteps(),Solver->GetNumIterations());
                    UE_LOG(LogTemp,Display,TEXT("TOGETHER_LIVE %s %s %d down=%d particles=%d cpd=%d blend=%.3f local=%d"),
                        Label,BodyName,Trial.Hz,int32(Trial.Down),Particles,Channels,Blend,int32(Wearer->IsLocallyControlled()));
                    if(!Particles||(Style&&!Outside&&Channels!=36)||(Kind==0&&!Outside&&Trial.Down&&Blend<.75f))return 63;
                }
                int64 Gpu=-1,Repeat=-1;
                if(Draw&&(N<0||Frame%2==0))
                {
                    World->SendAllEndOfFrameUpdates();FlushRenderingCommands();
                    Display(Unit);
                    Cam->bCameraCutThisFrame=true;
                    Gpu=GPUTime();
                    if(Order==1&&N>=0&&Frame%8==0)
                    {
                        Cam->bCameraCutThisFrame=true;
                        Repeat=GPUTime();
                    }
                    if(Panels&&Run==0&&(Frame==0||Frame==30||Frame==58))
                    {
                        const FString Stem=Dir/(TrialLabel+FString::Printf(TEXT("_%02d_%d.png"),Frame,V));
                        if(!PanelImage(*Target,Stem,W,H))return 94;
                    }
                    if(!Panels&&N==-3&&Order==1)
                    {
                        // Check pixel coverage separately, outside all samples.
                        auto Read=[&](bool Arms,bool Hem,TArray<FColor>& Image)
                        {
                            Display(Unit,Arms,Hem);
                            Cam->bCameraCutThisFrame=true;
                            Cam->CaptureScene();FlushRenderingCommands();
                            return Target->GameThread_GetRenderTargetResource()->ReadPixels(Image)&&Image.Num()==W*H;
                        };
                        TArray<FColor> Full,NoSleeves,NoHem;
                        if(!Read(true,true,Full)||!Read(false,true,NoSleeves)||!Read(true,false,NoHem))return 64;
                        auto Changed=[&](const TArray<FColor>& Other)
                        {
                            int32 Total=0;
                            for(int32 I=0;I<Full.Num();++I)
                            {
                                auto X=Full[I],Y=Other[I];
                                if(FMath::Abs(int32(X.R)-Y.R)+FMath::Abs(int32(X.G)-Y.G)+FMath::Abs(int32(X.B)-Y.B)>40)++Total;
                            }
                            return Total;
                        };
                        UE_LOG(LogTemp,Display,TEXT("TOGETHER_PIXELS %s %s sleeve=%d garment=%d"),Label,BodyName,Changed(NoSleeves),Changed(NoHem));
                    }
                }
                if(Panels&&!PanelControls&&N%6==0)
                {
                    const auto& Lod=Skirt->GetSkeletalMeshAsset()->GetResourceForRendering()->LODRenderData[0];
                    Skirt->CacheRefToLocalMatrices(Unit.RefToLocal);
                    const uint64 Start=FPlatformTime::Cycles64();
                    USkinnedMeshComponent::ComputeSkinnedPositions(Skirt,Unit.CPUSkin,Unit.RefToLocal,Lod,Lod.SkinWeightVertexBuffer);
                    const double Cost=Micro(Start,FPlatformTime::Cycles64());
                    if(N>=0)PanelTimes+=FString::Printf(TEXT("%s,%s,%d,%d,%d,%.4f,%d\n"),Label,*TrialLabel,Run,Frame,V,Cost,Unit.CPUSkin.Num());
                }
                if(N>=0)Csv+=FString::Printf(TEXT("%s,%s,%d,%d,%d,%d,%s,%d,%d,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%lld,%lld,%d,%d,%d,%.5f,%.5f,%.5f,%.5f\n"),
                    *TrialLabel,BodyName,Trial.Hz,Trial.Same?2:int32(Trial.Down),Run,Frame,Phase,V,int32(Order==0),
                    Style&&!Outside?Micro(A,B):0.,Treatment&&!Outside?Micro(B,C):0.,Micro(C,D),Micro(D,E),Micro(E,F),Style&&!Outside?Micro(F,G):0.,
                    Unit.Envelope.OwnerDetail?Micro(G,Last):0.,Gpu,Repeat,Particles,Unit.Interactors,Channels,Blend,Point.X,Point.Y,Point.Z);
            }
            World->SendAllEndOfFrameUpdates();
            if(N%8==0)FlushRenderingCommands();
        }
        if(BodyPose){Studio->RemoveComponent(BodyPose);BodyPose->DestroyComponent();}
        if(Writer&&!Writer->Close())return 73;
        if(StudyOwner&&!SaveCombined())return 65;
    }
    if(!SaveCombined())return 65;
    if(Panels&&!PanelControls&&!FFileHelper::SaveStringToFile(PanelTimes,*(Dir/TEXT("cpu-skin.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))return 95;
    UE_LOG(LogTemp,Display,TEXT("TOGETHER_DONE %s %s"),Label,BodyName);
    Cam->ClearShowOnlyComponents();
    for(auto& Unit:Pair)
    {
        Unit.Skirt->GetClothingSimulationInstances().Reset();
        Studio->RemoveComponent(Unit.Skirt);
        Studio->RemoveComponent(Unit.Sleeve);
        Unit.Sleeve->DestroyComponent();
        Unit.Skirt->DestroyComponent();
    }
    FlushRenderingCommands();
}
SoftMode->Set(1,ECVF_SetByCode);HemMode->Set(1,ECVF_SetByCode);
PC->UnPossess();PC->Destroy();Wearer->Destroy();
UE_LOG(LogTemp,Display,TEXT("TOGETHER_COMPLETE %s"),*Results);
