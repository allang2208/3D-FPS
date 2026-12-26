#include "WeaponEquipCameraAuditCommandlet.h"
#include "WeaponActionCameraComponent.h"
#include "RuneSwordComponent.h"
#include "RuneSwordMeshComponent.h"
#include "../Production/ProductionToolComponent.h"
#include "../Production/ProductionToolMeshComponent.h"
#include "FPSGunplayAnimInstance.h"
#include "WeaponGripProfile.h"
#include "RSH12WeaponAssets.h"
#include "Kukri/OffhandKukriComponent.h"
#include "Kukri/KukriWeaponComponent.h"
#include "Kukri/KukriArmsMeshComponent.h"
#include "ModularSwordVisual.h"
#include "Kukri/OffhandBladeDraw.h"
#include "Kukri/KukriRhythm.h"
#include "Kukri/KukriDrawRhythm.h"
#include "Kukri/HatchetPairRhythm.h"
#include "Kukri/OffhandAxeQuickMotion.h"
#include "Kukri/GhostScytheMistCaptureCommandlet.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/TextureCube.h"
#include "Engine/TextureRenderTarget2D.h"
#include "ImageUtils.h"
#include "RenderingThread.h"
#include "../FPSGAMECharacter.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "M4TacticalSprintComponent.h"
#include "Camera/CameraTypes.h"
#include "HAL/IConsoleManager.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Containers/Ticker.h"
#include "Serialization/JsonSerializer.h"
#if WITH_EDITOR
#include "AssetCompilingManager.h"
#endif

int32 UWeaponEquipCameraAuditCommandlet::Main(const FString& Params)
{
    if(FParse::Param(*Params,TEXT("ChainSlashQA")))
    {
#include "ChainSlashAudit.inl"
    }
    if(FParse::Param(*Params,TEXT("WhirlwindRhythmQA")))
    {
#include "WhirlwindRhythmAudit.inl"
    }
    if(FParse::Param(*Params,TEXT("TwoHandedMeleeCombatQA")))
    {
#include "TwoHandedMeleeCombatAudit.inl"
    }
    if(FParse::Param(*Params,TEXT("OneHandedMeleeEquipQA")))
    {
#include "Kukri/OneHandedMeleeEquipAudit.inl"
    }
    if(FParse::Param(*Params,TEXT("PistolOffhandEquipQA")))
    {
#include "Kukri/PistolOffhandEquipAudit.inl"
    }
    if(FParse::Param(*Params,TEXT("RSH12EquipAudit")))
    {
        const FString OrigCmd=FCommandLine::Get(), AuditSlot=TEXT("RSH12EquipAudit_")+FGuid::NewGuid().ToString(EGuidFormats::Digits);
        FCommandLine::Set(*(TEXT("RSH12EquipAudit -ColdSteelProfile=")+AuditSlot));
        auto* GI=NewObject<UGameInstance>(GEngine);GI->AddToRoot();GI->InitializeStandalone(TEXT("RSH12EquipAuditWorld"));
        auto* World=GI->GetWorld();auto* Model=GI->GetSubsystem<UColdSteelStatusModel>();
        if(!World||!Model){return 2;}
        auto* Pawn=World->SpawnActor<AFPSGAMECharacter>();auto* PC=World->SpawnActor<APlayerController>();
        PC->SetAsLocalPlayerController();PC->Possess(Pawn);
        auto* Local=NewObject<ULocalPlayer>(GEngine);GI->AddLocalPlayer(Local,FPlatformUserId::CreateFromInternalId(0));PC->SetPlayer(Local);
        Pawn->FirstPersonCamera->Activate(true);Pawn->GetCharacterMovement()->SetMovementMode(MOVE_None);
        Pawn->bWasGrounded=false;Pawn->CameraMotionScale=.45f;
        if(auto* C=IConsoleManager::Get().FindConsoleVariable(TEXT("fps.body.AsyncPreload")))C->Set(0,ECVF_SetByCode);
        Pawn->DispatchBeginPlay();Model->AttachPawn(Pawn);
        Pawn->SetActorTickEnabled(false);Pawn->GetCharacterMovement()->SetComponentTickEnabled(false);
#if WITH_EDITOR
        FAssetCompilingManager::Get().FinishAllCompilation();
#endif
        auto Step=[&](float Dt)
        {
            ++GFrameCounter;World->Tick(LEVELTICK_TimeOnly,Dt);
            Pawn->UpdateWeaponState(Dt);Pawn->UpdateWeaponFeedback(Dt);Pawn->UpdateCamera(Dt);
            Pawn->UpdateViewmodel(Dt);Pawn->UpdateActionPose(Dt);
            if(Pawn->AKMViewmodel){Pawn->AKMViewmodel->TickAnimation(Dt,false);Pawn->AKMViewmodel->RefreshBoneTransforms();}
        };
        auto BoneCS=[&](const TCHAR* Name)->FVector
        {
            if(!Pawn->AKMViewmodel)return FVector::ZeroVector;
            const int32 Idx=Pawn->AKMViewmodel->GetBoneIndex(FName(Name));
            if(Idx==INDEX_NONE)return FVector::ZeroVector;
            return Pawn->AKMViewmodel->GetBoneTransform(Idx,FTransform::Identity).GetLocation();
        };
        struct FCaseSpec{const TCHAR* Name;const TCHAR* Foregrip;bool bQuickdraw;float HitchDt;};
        const FCaseSpec Specs[]={
            {TEXT("user_tactvert_quickdraw_60fps"),TEXT("tactical_vertical_foregrip"),true,0.f},
            {TEXT("user_tactvert_quickdraw_hitch180ms"),TEXT("tactical_vertical_foregrip"),true,0.180f},
            {TEXT("user_tactvert_quickdraw_hitch260ms"),TEXT("tactical_vertical_foregrip"),true,0.260f},
            {TEXT("tactvert_noquickdraw_60fps"),TEXT("tactical_vertical_foregrip"),false,0.f},
            {TEXT("tactvert_noquickdraw_hitch260ms"),TEXT("tactical_vertical_foregrip"),false,0.260f},
            {TEXT("vertical_60fps"),TEXT("vertical_foregrip"),false,0.f},
            {TEXT("angled_60fps"),TEXT("angled_foregrip"),false,0.f},
            {TEXT("canted_60fps"),TEXT("canted_foregrip"),false,0.f},
            {TEXT("prism_60fps"),TEXT("prism_handstop"),false,0.f},
            {TEXT("bare_no_foregrip_60fps"),TEXT("false"),false,0.f},
        };
        int32 FailCount=0;
        for(const FCaseSpec& S : Specs)
        {
            auto Seed=Model->Snapshot();Seed.Items.Reset();Seed.ActiveWeaponSlot=6;Seed.ActiveProductionTool.Reset();
            auto QBZ=Model->CreateItem(TEXT("ue_qbz191"));QBZ.Place=1;QBZ.Cell=6;QBZ.Magazine=30;Seed.Items.Add(QBZ);
            auto RSH=Model->CreateItem(TEXT("ue_rsh12"));RSH.Place=1;RSH.Cell=9;RSH.Magazine=5;
            {
                TSharedPtr<FJsonObject> Data;
                FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(RSH.Data),Data);
                if(!Data)Data=MakeShared<FJsonObject>();
                auto Parts=MakeShared<FJsonObject>();
                if(FCString::Strcmp(S.Foregrip,TEXT("false"))!=0)Parts->SetStringField(TEXT("underbarrel"),S.Foregrip);
                if(S.bQuickdraw)Parts->SetStringField(TEXT("grip_body"),TEXT("rsh12_quickdraw_grip"));
                Parts->SetStringField(TEXT("optic"),TEXT("rsh12_tactical_square_sight"));
                Parts->SetStringField(TEXT("reargrip"),TEXT("pistol_grip_quickdot"));
                Parts->SetStringField(TEXT("reload_device"),TEXT("rsh12_speedloader_5"));
                Parts->SetStringField(TEXT("tactical"),TEXT("blessed_laser"));
                Data->SetObjectField(TEXT("gunsmith_parts"),Parts);
                RSH.Data.Reset();
                FJsonSerializer::Serialize(Data.ToSharedRef(),TJsonWriterFactory<>::Create(&RSH.Data));
            }
            Seed.Items.Add(RSH);
            Model->CommitState(Seed);
            for(int32 I=0;I<30;++I)Step(1.f/60.f);
            // Perform weapon switch QBZ -> RSH-12 (exact gameplay path)
            const double T0=FPlatformTime::Seconds();
            const bool bCycled=Model->CycleWeapon();
            const double SwapMs=(FPlatformTime::Seconds()-T0)*1000.0;
            const FString F0Profile=Pawn->GunplayAnimation&&Pawn->GunplayAnimation->GripProfile?Pawn->GunplayAnimation->GripProfile->GetName():TEXT("NULL");
            const FString F0Clip=Pawn->GunplayAnimation&&Pawn->GunplayAnimation->ActionClip?Pawn->GunplayAnimation->ActionClip->GetName():TEXT("NULL");
            const float F0Alpha=Pawn->GunplayAnimation?Pawn->GunplayAnimation->ActionAlpha:-1.f;
            const FVector F0Gun=BoneCS(TEXT("WPN_root"));
            const FVector F0HL=BoneCS(TEXT("hand_l"));
            const FVector F0IKL=BoneCS(TEXT("ik_hand_l"));
            // Also check RequiredBones for ik_hand_l
            bool bIKLeftValid=false;
            if(Pawn->GunplayAnimation)
            {
                const auto& Req=Pawn->GunplayAnimation->GetRequiredBones();
                bIKLeftValid=Req.GetCompactPoseIndexFromSkeletonIndex(Req.GetReferenceSkeleton().FindBoneIndex(TEXT("ik_hand_l"))).IsValid();
            }
            UE_LOG(LogTemp,Display,TEXT("RSH12_AUDIT_START case=%s cycled=%d swap_ms=%.1f has_fg=%d fg_clip=%s eq_clip=%s act_clip=%s rate=%.2f state_dur=%.4f act_dur=%.4f f0_prof=%s f0_clip=%s f0_alpha=%.3f f0_gunZ=%.2f f0_hlZ=%.2f f0_iklZ=%.2f ik_req=%d"),
                S.Name,bCycled?1:0,SwapMs,Pawn->HasRSH12Foregrip()?1:0,
                *GetNameSafe(Pawn->RSH12ForegripDrawAnimation),*GetNameSafe(Pawn->EquipAnimation),*GetNameSafe(Pawn->ActiveActionAnimation),
                Pawn->FirearmEquipRate,Pawn->WeaponStateDuration,Pawn->ActionDuration,
                *F0Profile,*F0Clip,F0Alpha,F0Gun.Z,F0HL.Z,F0IKL.Z,bIKLeftValid?1:0);
            TArray<float> GunZHist;
            TArray<float> HLZHist;
            TArray<int32> StateHist;
            TArray<float> ElapsedHist;
            TArray<float> AlphaHist;
            GunZHist.Add(F0Gun.Z);HLZHist.Add(F0HL.Z);StateHist.Add((int32)Pawn->WeaponState);ElapsedHist.Add(0.f);AlphaHist.Add(F0Alpha);
            // Also simulate real gameplay path where Frame 0 Tick runs with dt=0 at T_swap before Frame 1's hitch dt!
            Pawn->UpdateWeaponState(0.f);
            for(int32 F=1;F<=55;++F)
            {
                const float Dt=(F==1 && S.HitchDt>0.f)?S.HitchDt:(1.f/60.f);
                Step(Dt);
                const FVector G=BoneCS(TEXT("WPN_root"));
                const FVector HL=BoneCS(TEXT("hand_l"));
                const FVector IKL=BoneCS(TEXT("ik_hand_l"));
                GunZHist.Add(G.Z);HLZHist.Add(HL.Z);StateHist.Add((int32)Pawn->WeaponState);ElapsedHist.Add(Pawn->WeaponStateElapsed);
                AlphaHist.Add(Pawn->GunplayAnimation?Pawn->GunplayAnimation->ActionAlpha:0.f);
                if(F==1||F==2||F==4||F==8||F==12||F==18||F==24||F==35)
                {
                    const FString PName=Pawn->GunplayAnimation&&Pawn->GunplayAnimation->GripProfile?Pawn->GunplayAnimation->GripProfile->GetName():TEXT("NULL");
                    UE_LOG(LogTemp,Display,TEXT("  frame=%02d dt=%.3f st=%d elap=%.4f actT=%.4f alpha=%.3f prof=%s gunZ=%.2f hlZ=%.2f iklZ=%.2f"),
                        F,Dt,(int32)Pawn->WeaponState,Pawn->WeaponStateElapsed,
                        Pawn->GunplayAnimation?Pawn->GunplayAnimation->ActionTime:0.f,
                        Pawn->GunplayAnimation?Pawn->GunplayAnimation->ActionAlpha:0.f,
                        *PName,G.Z,HL.Z,IKL.Z);
                }
            }
            const float IdleZ=GunZHist.Last();
            const float IdleHLZ=HLZHist.Last();
            int32 RaisingFrames=0;float MinDZ=0.f;float MinHLDZ=0.f;
            for(int32 F=1;F<GunZHist.Num();++F)
            {
                const float dZ=GunZHist[F]-IdleZ;
                MinDZ=FMath::Min(MinDZ,dZ);
                MinHLDZ=FMath::Min(MinHLDZ,HLZHist[F]-IdleHLZ);
                if(dZ<-1.5f)++RaisingFrames;
            }
            const bool bForegripExpected=FCString::Strcmp(S.Foregrip,TEXT("false"))!=0;
            const int32 MinExpectedFrames=S.bQuickdraw?6:11;
            const bool bOk=bForegripExpected
                ? (F0Profile!=TEXT("NULL") && RaisingFrames>=MinExpectedFrames && (GunZHist[1]-IdleZ)<-18.f && MinHLDZ<-30.f && StateHist.Last()==(int32)EAKMWeaponState::Idle)
                : (F0Profile==TEXT("DA_RSH12_base") && RaisingFrames>=10);
            if(!bOk)++FailCount;
            UE_LOG(LogTemp,Display,TEXT("RSH12_AUDIT_SUMMARY case=%s ok=%d idleZ=%.2f f0_dZ=%.2f f1_dZ=%.2f min_postF0_dZ=%.2f min_hl_dZ=%.2f raising_frames=%d f0_prof=%s"),
                S.Name,bOk?1:0,IdleZ,GunZHist[0]-IdleZ,GunZHist[1]-IdleZ,MinDZ,MinHLDZ,RaisingFrames,*F0Profile);
        }
        if(Pawn->HasActorBegunPlay())Pawn->EndPlay(EEndPlayReason::Quit);
        GI->Shutdown();GEngine->DestroyWorldContext(World);World->DestroyWorld(false);GI->RemoveFromRoot();FCommandLine::Set(*OrigCmd);
        UE_LOG(LogTemp,Display,TEXT("RSH12_AUDIT_DONE failures=%d"),FailCount);
        return FailCount?1:0;
    }
#if WITH_EDITOR
    if(FParse::Param(*Params,TEXT("HydraulicMotion")))return RunHydraulicMotion(Params);
#endif
    if(FParse::Param(*Params,TEXT("M249Wrist")))return RunM249WristReview(Params);
    if(FParse::Param(*Params,TEXT("BoltSlapQA")))return RunBoltSlapReview(Params);
    FString Out=FPaths::ProjectDir()/TEXT("SourceAssets/LMGEquipCamera20261110/Review.json");
    FParse::Value(*Params,TEXT("Out="),Out);
    auto Report=MakeShared<FJsonObject>();TArray<TSharedPtr<FJsonValue>> Cases;int32 Failures=0;
    const auto Record=[&](const TCHAR* Name,bool Passed,double Rotation,double Travel,double Clock=0.)
    {
        auto C=MakeShared<FJsonObject>();C->SetStringField(TEXT("case"),Name);C->SetBoolField(TEXT("passed"),Passed);
        C->SetNumberField(TEXT("max_angle_deg"),Rotation);C->SetNumberField(TEXT("max_travel_cm"),Travel);
        C->SetNumberField(TEXT("max_clock_error_s"),Clock);Cases.Add(MakeShared<FJsonValueObject>(C));Failures+=!Passed;
        UE_LOG(LogTemp,Display,TEXT("EQUIP_CAMERA %s %s angle=%.5f travel=%.5f clock=%.6f"),Passed?TEXT("PASS"):TEXT("FAIL"),Name,Rotation,Travel,Clock);
    };
    const auto Read=[](UCameraComponent* Camera)
    {FTransform T;float FOV;Camera->GetAdditiveOffset(T,FOV);return T;};
    const auto Angle=[](const FTransform& T)
    {return FMath::RadiansToDegrees(T.GetRotation().AngularDistance(FQuat::Identity));};
    auto* Camera=NewObject<UCameraComponent>();auto* Layer=NewObject<UWeaponActionCameraComponent>();
    // Actual compositor, including rapid same-clip restart and a switch to 201
    // (which intentionally contributes no authored equip camera curve).
    for(bool Restart:{false,true})
    {
        Layer->Apply(*Camera,EM4CameraAction::PKMEquip,.47f,.9f,{},.45f,{},1.f/60.f);
        const auto Before=Read(Camera);Layer->BeginEquipTransition();
        Layer->Apply(*Camera,Restart?EM4CameraAction::PKMEquip:EM4CameraAction::None,0,.9f,{},.45f,{},0.f);
        const bool Continuous=Read(Camera).Equals(Before,.00001f);
        for(int32 Frame=0;Frame<20;++Frame)Layer->Apply(*Camera,EM4CameraAction::None,0,0,{},.45f,{},1.f/60.f);
        const auto End=Read(Camera);
        Record(Restart?TEXT("restart_same_equip"):TEXT("interrupt_into_201"),Continuous&&End.Equals(FTransform::Identity,.00001f),Angle(Before),Before.GetLocation().Size());
    }
    for(int32 Frame=0;Frame<90;++Frame)Layer->UpdateSprint(1.f/60.f,true,true,1.f,1.f);
    Layer->Apply(*Camera,EM4CameraAction::None,0,0,{},.45f,{},0);
    const auto Sprint=Read(Camera);Layer->UpdateSprint(0,false,false,0,0);
    Layer->Apply(*Camera,EM4CameraAction::None,0,0,{},.45f,{},0);
    const bool SprintContinuous=Read(Camera).Equals(Sprint,.00001f);
    for(int32 Frame=0;Frame<40;++Frame){Layer->UpdateSprint(1.f/60.f,false,false,0,0);Layer->Apply(*Camera,EM4CameraAction::None,0,0,{},.45f,{},1.f/60.f);}
    Record(TEXT("sprint_switch_return"),SprintContinuous&&Read(Camera).Equals(FTransform::Identity,.00001f),Angle(Sprint),Sprint.GetLocation().Size());

    const FString Original=FCommandLine::Get(),Slot=TEXT("WeaponEquipCameraAudit_")+FGuid::NewGuid().ToString(EGuidFormats::Digits);
    FCommandLine::Set(*(TEXT("WeaponEquipCameraAudit -ColdSteelProfile=")+Slot));
    auto* GI=NewObject<UGameInstance>(GEngine);GI->AddToRoot();GI->InitializeStandalone(TEXT("WeaponEquipCameraAuditWorld"));
    auto* World=GI->GetWorld();auto* Model=GI->GetSubsystem<UColdSteelStatusModel>();
    if(!World||!Model||!Model->IsAudit()||Model->ProfileSlot()!=TEXT("ColdSteel_")+Slot)return 2;
    auto* Pawn=World->SpawnActor<AFPSGAMECharacter>();auto* PC=World->SpawnActor<APlayerController>();
    PC->SetAsLocalPlayerController();PC->Possess(Pawn);
    auto* Local=NewObject<ULocalPlayer>(GEngine);GI->AddLocalPlayer(Local,FPlatformUserId::CreateFromInternalId(0));PC->SetPlayer(Local);
    Pawn->FirstPersonCamera->Activate(true);Pawn->GetCharacterMovement()->SetMovementMode(MOVE_None);
    Pawn->bWasGrounded=false;Pawn->CameraMotionScale=.45f;
    for(const TCHAR* Definition:{TEXT("ue_lmg201"),TEXT("ue_pkm_lowpoly"),TEXT("ue_m249")})
    {
        auto Seed=Model->Snapshot();Seed.Items.Reset();Seed.ActiveWeaponSlot=6;Seed.ActiveProductionTool.Reset();
        auto Item=Model->CreateItem(Definition);Item.Place=1;Item.Cell=6;Item.Magazine=30;Seed.Items.Add(Item);
        if(!Model->CommitState(Seed))return 2;
        Pawn->ActiveInventoryWeapon=Item.InstanceId;Pawn->ActiveInventoryWeaponDefinition=Definition;Pawn->bInventoryWeaponReady=true;
        Pawn->bUseM4Infima=Pawn->bUseQBZ191=Pawn->bUseASH12=Pawn->bUseM16=Pawn->bUseM1911=Pawn->bUseDanWesson715=false;
        Pawn->InitializeWeaponVisuals();
#if WITH_EDITOR
        FAssetCompilingManager::Get().FinishAllCompilation();
#endif
        if(!Pawn->EquipAnimation||!Pawn->GunplayAnimation)return 3;
        // Haste, slow handling, low/high frame rate and a 120 ms hitch. Also
        // sample the event frame with elapsed=0 and a large pre-input delta.
        for(float EquipRate:{.75f,1.f,2.5f,4.f})for(int32 FPS:{30,60,144,0})
        {
            for(int32 Frame=0;Frame<20;++Frame)Pawn->UpdateCamera(1.f/60.f);
            Pawn->FirearmEquipRate=EquipRate;Pawn->StartEquipCharge();Pawn->UpdateActionPose(.12f);
            double ClockError=FMath::Abs(Pawn->ActionElapsed-Pawn->WeaponStateElapsed),MaxAngle=0,MaxTravel=0;
            bool Finite=true;float Time=0;int32 Frame=0;const FRotator Aim=PC->GetControlRotation();
            while(Time<Pawn->EquipAnimation->GetPlayLength()/EquipRate+.5f)
            {
                const float Dt=FPS>0?1.f/FPS:(Frame%11==3?.12f:1.f/90.f);
                ++Frame;Time+=Dt;++GFrameCounter;World->Tick(LEVELTICK_TimeOnly,Dt);
                Pawn->UpdateWeaponState(Dt);Pawn->UpdateActionPose(Dt);Pawn->UpdateCamera(Dt);
                if(Pawn->WeaponState==EAKMWeaponState::Equipping)ClockError=FMath::Max(ClockError,double(FMath::Abs(Pawn->ActionElapsed-Pawn->WeaponStateElapsed)));
                const auto T=Read(Pawn->FirstPersonCamera);Finite&=!T.ContainsNaN();
                MaxAngle=FMath::Max(MaxAngle,Angle(T));MaxTravel=FMath::Max(MaxTravel,T.GetLocation().Size());
            }
            const bool Ended=Pawn->WeaponState==EAKMWeaponState::Idle&&Read(Pawn->FirstPersonCamera).Equals(FTransform::Identity,.0001f);
            const bool Passed=Finite&&Ended&&ClockError<.0001&&MaxAngle<1.f&&MaxTravel<.55f&&PC->GetControlRotation().Equals(Aim,.0001f);
            Record(*FString::Printf(TEXT("%s_rate_%.2f_fps_%d"),Definition,EquipRate,FPS),Passed,MaxAngle,MaxTravel,ClockError);
        }
    }
    if(FParse::Param(*Params,TEXT("Transitions")))
    {
#include "WeaponEquipTransitionAudit.inl"
    }
    Report->SetArrayField(TEXT("cases"),Cases);Report->SetNumberField(TEXT("failures"),Failures);
    Report->SetStringField(TEXT("scope"),TEXT("Native local equip clock/compositor with isolated audit profile; no rendering or network session. Optional full POV transition cases recorded separately."));
    FString Text;FJsonSerializer::Serialize(Report,TJsonWriterFactory<>::Create(&Text));
    IFileManager::Get().MakeDirectory(*FPaths::GetPath(Out),true);FFileHelper::SaveStringToFile(Text,*Out);
    // The transition fixture dispatches BeginPlay manually in a non-playing
    // commandlet world. End its components while their world still exists.
    // RouteEndPlay skips actors that did not pass InitializeActorsForPlay;
    // pair the explicit DispatchBeginPlay with EndPlay here instead.
    if(Pawn->HasActorBegunPlay())Pawn->EndPlay(EEndPlayReason::Quit);
    GI->Shutdown();GEngine->DestroyWorldContext(World);World->DestroyWorld(false);GI->RemoveFromRoot();FCommandLine::Set(*Original);
    return Failures?1:0;
}

#include "HK416HydraulicMotionAudit.inl"
