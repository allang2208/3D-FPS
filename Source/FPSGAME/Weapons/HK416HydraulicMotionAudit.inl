// Explicit offscreen check of the equipped game mesh. Never writes a material parameter.
#include "WeaponEquipCameraAuditCommandlet.h"
#if WITH_EDITOR
#include "HK416HeavyHydraulic.h"
#include "Animation/MorphTarget.h"
#include "HK416HeavyHydraulicComponent.h"
#include "FPSGunplayAnimInstance.h"
#include "../FPSGAMECharacter.h"
#include "../UI/ColdSteelStatusModel.h"
#include "AssetCompilingManager.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/LocalPlayer.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/TextureCube.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "ImageUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/ScopeExit.h"
#include "RenderingThread.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Rendering/SkinWeightVertexBuffer.h"
#include "Serialization/JsonSerializer.h"

int32 UWeaponEquipCameraAuditCommandlet::RunHydraulicMotion(const FString& Params)
{
    FString Dir;
    if (!FParse::Value(*Params,TEXT("Out="),Dir) || Dir.IsEmpty() || !FApp::CanEverRender()) return 2;
    IFileManager::Get().MakeDirectory(*Dir,true);
    const FString Original=FCommandLine::Get();
    const FString Slot=TEXT("WeaponEquipCameraAudit_")+FGuid::NewGuid().ToString(EGuidFormats::Digits);
    FCommandLine::Set(*(TEXT("WeaponEquipCameraAudit -ColdSteelProfile=")+Slot));
    auto* GI=NewObject<UGameInstance>(GEngine);
    GI->AddToRoot();
    GI->InitializeStandalone(TEXT("HydraulicMotionQA"));
    auto* World=GI->GetWorld();
    auto* Model=GI->GetSubsystem<UColdSteelStatusModel>();
    AFPSGAMECharacter* Pawn=nullptr;
    ON_SCOPE_EXIT
    {
        if (Pawn && Pawn->HasActorBegunPlay()) Pawn->EndPlay(EEndPlayReason::Quit);
        GI->Shutdown();
        if (World) { GEngine->DestroyWorldContext(World); World->DestroyWorld(false); }
        GI->RemoveFromRoot();
        FCommandLine::Set(*Original);
    };
    if (!World || !Model || !Model->IsAudit() || Model->ProfileSlot()!=TEXT("ColdSteel_")+Slot) return 3;
    World->InitializeActorsForPlay(FURL());
    Pawn=World->SpawnActor<AFPSGAMECharacter>(FVector(0,0,96),FRotator::ZeroRotator);
    auto* PC=World->SpawnActor<APlayerController>();
    if (!Pawn || !PC) return 4;
    PC->SetAsLocalPlayerController();
    PC->Possess(Pawn);
    auto* Local=NewObject<ULocalPlayer>(GEngine);
    GI->AddLocalPlayer(Local,FPlatformUserId::CreateFromInternalId(0));
    PC->SetPlayer(Local);
    if (!PC->PlayerCameraManager)
    {
        PC->PlayerCameraManager=World->SpawnActor<APlayerCameraManager>();
        PC->PlayerCameraManager->InitializeFor(PC);
    }
    PC->SetViewTarget(Pawn);
    PC->SetControlRotation(FRotator::ZeroRotator);
    // The empty commandlet world has no default viewmodel yet. Supply the base
    // mesh for the initial generic effects socket lookup, before equipping the item.
    if (!Pawn->AKMViewmodel->GetSkeletalMeshAsset())
        Pawn->AKMViewmodel->SetSkeletalMeshAsset(LoadObject<USkeletalMesh>(nullptr,HK416HeavyHydraulic::FactoryMeshPath));
    if (!Pawn->HasActorBegunPlay()) Pawn->DispatchBeginPlay();
    Model->AttachPawn(Pawn);
    Pawn->FirstPersonCamera->Activate(true);
    Pawn->GetCharacterMovement()->SetMovementMode(MOVE_None);
    Pawn->GetCharacterMovement()->SetComponentTickEnabled(false);
    Pawn->bWasGrounded=false;
    auto* Hyd=Pawn->FindComponentByClass<UHK416HeavyHydraulicComponent>();
    auto* VM=Pawn->AKMViewmodel.Get();
    if (!Hyd || !VM) return 5;
    auto Seed=Model->Snapshot();
    Seed.Items.Reset(); Seed.ActiveWeaponSlot=6; Seed.ActiveProductionTool.Reset();
    auto Item=Model->CreateItem(HK416HeavyHydraulic::Weapon);
    Item.Place=1; Item.Cell=6; Item.Magazine=60;
    TSharedPtr<FJsonObject> Data;
    FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data),Data);
    if (!Data) Data=MakeShared<FJsonObject>();
    auto Parts=MakeShared<FJsonObject>();
    Parts->SetStringField(TEXT("body"),HK416HeavyHydraulic::Id);
    Parts->SetStringField(TEXT("magazine"),TEXT("large_drum"));
    FString Optic;
    if (FParse::Value(*Params,TEXT("ReviewOptic="),Optic) && !Optic.IsEmpty())
        Parts->SetStringField(TEXT("optic"),Optic);
    Data->SetObjectField(TEXT("gunsmith_parts"),Parts);
    Item.Data.Reset();
    FJsonSerializer::Serialize(Data.ToSharedRef(),TJsonWriterFactory<>::Create(&Item.Data));
    Seed.Items.Add(Item);
    Model->CommitState(Seed);
    FlushAsyncLoading();
    FAssetCompilingManager::Get().FinishAllCompilation();
    constexpr float Dt=1.f/120.f;
    const bool Sequence=FParse::Param(*Params,TEXT("IdleGIF"));
    const bool Manual=FParse::Param(*Params,TEXT("ManualStep"));
    auto Step=[&](int32 Count)
    {
        for (int32 i=0;i<Count;++i)
        {
            ++GFrameCounter;
            if (!Manual) World->Tick(LEVELTICK_All,Dt);
            else
            {
                World->Tick(LEVELTICK_TimeOnly,Dt);
                Pawn->Tick(Dt);
                VM->TickAnimation(Dt,false);
                VM->RefreshBoneTransforms();
                VM->UpdateChildTransforms();
                if (Hyd->IsComponentTickEnabled()) static_cast<UActorComponent*>(Hyd)->TickComponent(Dt,LEVELTICK_All,nullptr);
                PC->PlayerCameraManager->UpdateCamera(Dt);
            }
        }
    };
    Step(240);
    auto* SK=VM->GetSkeletalMeshAsset();
    const int32 Piston=VM->GetMaterialIndex(TEXT("M_HK416_HeavyHydraulic_Pistons"));
    UE_LOG(LogTemp,Display,TEXT("HH_TEST mesh=%s slot=%d material=%s equipped=%d local=%d shown=%d busy=%d ammo=%d registered=%d manual=%d"),
        *GetPathNameSafe(SK),Piston,*GetPathNameSafe(Piston>=0?VM->GetMaterial(Piston):nullptr),Hyd->IsEquipped(),
        Pawn->IsLocallyControlled(),VM->IsVisible(),Pawn->IsWeaponBusy(),int(Pawn->MagazineAmmo),
        Hyd->PrimaryComponentTick.IsTickFunctionRegistered(),Manual);
    if (!SK || Piston==INDEX_NONE || !HK416HeavyHydraulic::InstalledOn(VM)) return 6;

    if (FParse::Param(*Params,TEXT("ADSPathOnly")))
    {
        // Sample the final component and animated root separately. No camera
        // captures, pose substitutions or clock overrides in this branch.
        FString Path=TEXT("case,frame,ads,pose_alpha,action,component_y,component_z,root_x,root_y,root_z,fov\n");
        bool bValid=true;
        for (int32 Case=0; Case<3; ++Case)
        {
            Pawn->AimPressed();
            Step(85);
            if (Case==1) { Pawn->FireShot(); Step(3); }
            bValid &= Pawn->GetWeaponADSFactor()>.98f;
            const auto LogPose=[&](int32 Frame)
            {
                const FVector LocalPos=VM->GetRelativeLocation();
                const FVector Visual=Pawn->FirstPersonCamera->GetComponentTransform().InverseTransformPosition(
                    VM->GetSocketLocation(TEXT("WPN_root")));
                Path+=FString::Printf(TEXT("%d,%d,%.6f,%.6f,%.6f,%.5f,%.5f,%.5f,%.5f,%.5f,%.4f\n"),
                    Case,Frame,Pawn->GetWeaponADSFactor(),Pawn->GunplayAnimation?Pawn->GunplayAnimation->AimAlpha:-1.f,
                    Pawn->GunplayAnimation?Pawn->GunplayAnimation->ActionAlpha:-1.f,
                    LocalPos.Y,LocalPos.Z,Visual.X,Visual.Y,Visual.Z,Pawn->FirstPersonCamera->FieldOfView);
            };
            LogPose(0);
            Pawn->AimReleased();
            for (int32 N=1;N<=120;++N)
            {
                if(Case==2 && N==10)Pawn->AimPressed();
                if(Case==2 && N==18)Pawn->AimReleased();
                Step(1);
                LogPose(N);
            }
            bValid &= Pawn->GetWeaponADSFactor()<.001f;
        }
        if (!FFileHelper::SaveStringToFile(Path,*(Dir/TEXT("ads.csv")))) return 6;
        UE_LOG(LogTemp,Display,TEXT("HH_ADS recorded exit, action handoff, and reversal: endpoints=%d"),bValid);
        return bValid?0:8;
    }
    const auto& Ref=SK->GetRefSkeleton();
    FTransform RootRef=FTransform::Identity;
    for (int32 i=Ref.FindBoneIndex(TEXT("WPN_root"));i!=INDEX_NONE;i=Ref.GetParentIndex(i))
        RootRef=RootRef*Ref.GetRefBonePose()[i];
    const FVector Front=RootRef.InverseTransformVectorNoScale(FVector(0,-1,0));
    UE_LOG(LogTemp,Display,TEXT("HH_TEST AXIS forward in root=%s ref_s=%s live_s=%s"),
        *Front.ToString(),*RootRef.GetScale3D().ToString(),*VM->GetSocketTransform(TEXT("WPN_root")).GetScale3D().ToString());
    auto* Stage=World->SpawnActor<AActor>();
    auto* Cap=NewObject<USceneCaptureComponent2D>(Stage);
    Stage->SetRootComponent(Cap);
    auto* RT=NewObject<UTextureRenderTarget2D>(Cap);
    RT->RenderTargetFormat=RTF_RGBA8_SRGB;
    RT->InitAutoFormat(1280,600); RT->UpdateResourceImmediate(true);
    Cap->TextureTarget=RT; Cap->CaptureSource=ESceneCaptureSource::SCS_FinalColorLDR;
    Cap->bCaptureEveryFrame=false; Cap->bCaptureOnMovement=false;
    Cap->ShowFlags.SetMotionBlur(false); Cap->ShowFlags.SetTemporalAA(false);
    Cap->PrimitiveRenderMode=ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
    Cap->ShowOnlyComponent(VM);
    auto& PP=Cap->PostProcessSettings;
    PP.bOverride_AutoExposureMethod=true; PP.AutoExposureMethod=AEM_Manual;
    PP.bOverride_AutoExposureApplyPhysicalCameraExposure=true; PP.AutoExposureApplyPhysicalCameraExposure=false;
    PP.bOverride_AutoExposureBias=true; PP.AutoExposureBias=0.f;
    PP.bOverride_BloomIntensity=true; PP.BloomIntensity=.12f;
    PP.AmbientCubemap=LoadObject<UTextureCube>(nullptr,TEXT("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"));
    PP.bOverride_AmbientCubemapIntensity=true; PP.AmbientCubemapIntensity=1.f;
    Cap->RegisterComponent();
    for (float Yaw:{-28.f,126.f})
    {
        auto* Sun=NewObject<UDirectionalLightComponent>(Stage);
        Stage->AddInstanceComponent(Sun);Sun->SetWorldRotation(FRotator(-40.f,Yaw,0.f));
        Sun->SetIntensity(5.5f); Sun->SetCastShadows(false); Sun->RegisterComponent();
    }
    FAssetCompilingManager::Get().FinishAllCompilation();
    FlushRenderingCommands();
    int32 Angle=0;
    auto Capture=[&](const FString& Label,bool Eye)
    {
        const bool OwnerOnly=VM->bOnlyOwnerSee;
        VM->SetOnlyOwnerSee(false);
        if (Eye)
        {
            FMinimalViewInfo View;
            Pawn->CalcCamera(Dt,View);
            Cap->SetWorldLocationAndRotation(View.Location,View.Rotation);
            Cap->FOVAngle=View.FOV;
        }
        else
        {
            // Follow the animated root to remove whole-model recoil from the close-up.
            const auto Root=VM->GetSocketTransform(TEXT("WPN_root"));
            const FVector Pivot=Sequence ? FVector(Angle==2?7.64:2.57,-42.13,-2.31) : FVector(2.55,-43.62,-.55);
            const FVector Aim=Root.TransformPosition(RootRef.InverseTransformPosition(Pivot));
            const FVector Right=Root.TransformVectorNoScale(RootRef.InverseTransformVectorNoScale(FVector(.996195,0,.087156))).GetSafeNormal();
            const FVector Up=Root.TransformVectorNoScale(RootRef.InverseTransformVectorNoScale(FVector(-.087156,0,.996195))).GetSafeNormal();
            const FVector Along=Root.TransformVectorNoScale(Front);
            const FVector EyeOffset= !Sequence ? -Right*37.+Up*3. :
                Angle==2 ? Right*40.+Up*7.-Along*8. :
                Angle==1 ? -Right*35.+Up*22.+Along*10. : -Right*40.+Up*1.5;
            const FVector Cam=Aim+EyeOffset*(Root.GetScale3D().GetAbsMax()/RootRef.GetScale3D().GetAbsMax());
            Cap->SetWorldLocationAndRotation(Cam,FRotationMatrix::MakeFromXZ(Aim-Cam,Up).Rotator());
            Cap->FOVAngle=Sequence ? 30.f : 27.f;
        }
        World->SendAllEndOfFrameUpdates();
        Cap->CaptureScene(); FlushRenderingCommands();
        TArray<FColor> Pixels;
        FReadSurfaceDataFlags Flags(RCM_UNorm,CubeFace_MAX);Flags.SetLinearToGamma(false);
        const bool Ok=RT->GameThread_GetRenderTargetResource()->ReadPixels(Pixels,Flags);
        VM->SetOnlyOwnerSee(OwnerOnly);
        if (!Ok || Pixels.Num()!=RT->SizeX*RT->SizeY) return false;
        for (auto& Pixel:Pixels) Pixel.A=255;
        TArray64<uint8> Bytes;
        FImageUtils::PNGCompressImageArray(RT->SizeX,RT->SizeY,TArrayView64<const FColor>(Pixels),Bytes);
        return FFileHelper::SaveArrayToFile(Bytes,*(Dir/(Label+TEXT(".png"))));
    };

    FString Csv=TEXT("stage,frame,shot,stack,heavy,tick,upper_cm,lower_cm,upper_x,upper_y,upper_z,lower_x,lower_y,lower_z,pressure,phase,flash,visible,lod,upper_projection_along_visual,lower_projection_along_visual\n");
    // Read LOD0 in the captured player's component space, never from a proxy mesh.
    const auto& LOD=SK->GetResourceForRendering()->LODRenderData[0];
    const int32 Hand=VM->GetMaterialIndex(TEXT("M_HK416_Manny_Skin_Hand"));
    auto SaveHand=[&](const FString& Name)
    {
        auto* Weights=VM->GetSkinWeightBuffer(0);
        if (!Weights || Hand==INDEX_NONE) return;
        const FTransform Frame=VM->GetSocketTransform(TEXT("WPN_root"),RTS_Component);
        TArray<FMatrix44f> Matrices;
        VM->GetCurrentRefToLocalMatrices(Matrices,0);
        TArray<FVector3f> Points;
        for (const auto& Sect:LOD.RenderSections)
        {
            if (int32(Sect.MaterialIndex)!=Hand) continue;
            for(uint32 V=Sect.BaseVertexIndex;V<Sect.BaseVertexIndex+Sect.NumVertices;++V)
            {
                const FVector Pt(USkinnedMeshComponent::GetSkinnedVertexPosition(VM,V,LOD,*Weights,Matrices));
                Points.Add(FVector3f(RootRef.TransformPosition(Frame.InverseTransformPosition(Pt))));
            }
        }
        if (!Points.IsEmpty())
            FFileHelper::SaveArrayToFile(TArrayView64<const uint8>(reinterpret_cast<const uint8*>(Points.GetData()),
                int64(Points.Num())*sizeof(FVector3f)),*(Dir/(Name+TEXT(".hand"))));
    };
    if (Sequence)
    {
        const auto& VB=LOD.StaticVertexBuffers;
        TArray<FVector4f> Groups;
        for (const auto& Sect:LOD.RenderSections)
        {
            if (int32(Sect.MaterialIndex)!=Piston) continue;
            for(uint32 V=Sect.BaseVertexIndex;V<Sect.BaseVertexIndex+Sect.NumVertices;++V)
            {
                if(V>=VB.ColorVertexBuffer.GetNumVertices()) continue;
                const auto Col=VB.ColorVertexBuffer.VertexColor(V);
                const FVector3f Pos=VB.PositionVertexBuffer.VertexPosition(V);
                Groups.Emplace(Pos.X,Pos.Y,Pos.Z,float(Col.A+256*Col.G+65536*Col.B));
            }
        }
        if(!Groups.IsEmpty())
            FFileHelper::SaveArrayToFile(TArrayView64<const uint8>(reinterpret_cast<const uint8*>(Groups.GetData()),
                int64(Groups.Num())*sizeof(FVector4f)),*(Dir/TEXT("groups.f32")));
        UE_LOG(LogTemp,Display,TEXT("HH_TEST LOD0 movers=%d hand=%d drawn=%d"),Groups.Num(),Hand,
            Hand!=INDEX_NONE && VM->IsMaterialSectionShown(Hand,0));
    }
    // Sample the real bind-space displacement of each witness band, including
    // the two top sliders. Zero legacy material parameters alone prove nothing.
    int32 SlideIndex=INDEX_NONE;
    const UMorphTarget* Slide=SK->FindMorphTargetAndIndex(TEXT("HH_ForeAft"),SlideIndex);
    FVector UpperDelta=FVector::ZeroVector,LowerDelta=FVector::ZeroVector;
    bool bPass=true;
    bool bDirection=true;
    bool bVisible=true;
    if (Slide)
    {
        const auto& Colors=LOD.StaticVertexBuffers.ColorVertexBuffer;
        for (auto It=Slide->GetDeltaIteratorForLOD(0);!It.AtEnd();++It)
        {
            if (It->SourceIdx>=Colors.GetNumVertices()) { bDirection=false; continue; }
            const auto C=Colors.VertexColor(It->SourceIdx);
            const FVector D(It->PositionDelta);
            if (FMath::Abs(D.X)>.001 || FMath::Abs(D.Z)>.001) bDirection=false;
            if (C.A!=0) continue;
            FVector& Row=C.G>127?UpperDelta:LowerDelta;
            if (D.Y<=0 || (!Row.IsZero() && !Row.Equals(D,.001))) bDirection=false;
            Row=D;
        }
        bDirection &= UpperDelta.Y>0 && LowerDelta.Y>0;
    }
    auto Sample=[&](const TCHAR* Label,int32 Frame,bool Render)
    {
        auto* Mid=Cast<UMaterialInstanceDynamic>(VM->GetMaterial(Piston));
        auto Read=[&](const TCHAR* Key)
        {
            FLinearColor Value=FLinearColor::Black;
            if (Mid) Mid->GetVectorParameterValue(FMaterialParameterInfo(FName(Key)),Value);
            return Value;
        };
        auto Hi=Read(TEXT("PistonWorldOffset")),Lo=Read(TEXT("PistonLowerOffset")),Pulse=Read(TEXT("HydraulicPulse"));
        FVector U(Hi.R,Hi.G,Hi.B),L(Lo.R,Lo.G,Lo.B);
        const FTransform LiveRoot=VM->GetSocketTransform(TEXT("WPN_root"));
        const FVector Forward=LiveRoot.TransformVectorNoScale(Front);
        if (Slide)
        {
            const int32* ActiveIndex=VM->ActiveMorphTargets.Find(Slide);
            const float Weight=ActiveIndex && *ActiveIndex==SlideIndex && VM->MorphTargetWeights.IsValidIndex(SlideIndex)
                ? VM->MorphTargetWeights[SlideIndex] : 0.f;
            if (!U.IsNearlyZero() || !L.IsNearlyZero()) bDirection=false;
            U=LiveRoot.TransformVector(RootRef.InverseTransformVector(UpperDelta*Weight));
            L=LiveRoot.TransformVector(RootRef.InverseTransformVector(LowerDelta*Weight));
        }
        // A positive scalar alone does not prove the stroke is aimed at the
        // housing. Check both rows in the moving root frame as well.
        // Both V10 pins must agree, and no transverse displacement may be
        // introduced by idle, the impact envelope, or a change of view.
        if (!U.Equals(L,.0005) || U.Dot(Forward)>.0005 ||
            FVector::CrossProduct(U,Forward).Size()>.001) bDirection=false;
        bVisible &= Mid!=nullptr && VM->IsVisible() && VM->IsMaterialSectionShown(Piston,0);
        Csv+=FString::Printf(TEXT("%s,%d,%d,%d,%d,%d,%.5f,%.5f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.4f,%.4f,%.4f,%d,%d,%.5f,%.5f\n"),
            Label,Frame,int(Pawn->ShotsFired),Hyd->StabilizeStacks(),Hyd->IsHeavyPierceActive(),Hyd->IsComponentTickEnabled(),
            U.Size(),L.Size(),U.X,U.Y,U.Z,L.X,L.Y,L.Z,Pulse.R,Pulse.G,Pulse.B,
            VM->IsVisible() && VM->IsMaterialSectionShown(Piston,0),VM->GetPredictedLODLevel(),U.Dot(Forward),L.Dot(Forward));
        if (Render)
        {
            const FString Name=FString::Printf(TEXT("%s_%02d"),Label,Frame);
            UE_LOG(LogTemp,Display,TEXT("HH_TEST %s shots=%d stacks=%d mode=%d offset=%.3f/%.3f phase=%.3f mid=%d"),
                *Name,int(Pawn->ShotsFired),Hyd->StabilizeStacks(),Hyd->IsHeavyPierceActive(),U.Size(),L.Size(),Pulse.G,Mid!=nullptr);
            bPass &= Capture(Name,false);
            if (Sequence)
            {
                SaveHand(Name);
                if (Frame%4==0 || Frame==2 || Frame==3)
                {
                    Angle=1; bPass &= Capture(Name+TEXT("_oblique"),false);
                    Angle=2; bPass &= Capture(Name+TEXT("_reverse"),false);
                    Angle=0;
                }
            }
            if (Frame==0 || Frame==4 || (Sequence && (FCString::Strcmp(Label,TEXT("rest"))==0 || Frame<=12)))
                bPass &= Capture(Name+TEXT("_eye"),true);
            FFileHelper::SaveStringToFile(Csv,*(Dir/TEXT("motion.csv")));
        }
        return FVector2D(U.Size(),L.Size());
    };
    auto Shoot=[&]()
    {
        const int32 Count=int(Pawn->ShotsFired);
        Pawn->FireShot();
        if (int(Pawn->ShotsFired)!=Count+1)
        {
            UE_LOG(LogTemp,Warning,TEXT("HH_TEST no event at %d busy=%d ammo=%d"),Count,Pawn->IsWeaponBusy(),int(Pawn->MagazineAmmo));
            return false;
        }
        return true;
    };
    auto RecordShot=[&](const TCHAR* Label,double ExpectedPeak,double ExpectedEnd)
    {
        if (!Shoot()) return false;
        double PeakU=0,PeakL=0;
        FVector2D End=FVector2D::ZeroVector;
        for (int32 Index=0;Index<27;++Index)
        {
            Step(1);
            const FVector2D Current=Sample(Label,Index,Sequence||Index<=12||Index==16||Index==20||Index==26);
            // At 150 ms the normal impulse has parked, but idle has not faded back in.
            // Both full-stack impulse curves are parked by 150 ms.
            if (Index==18) End=Current;
            PeakU=FMath::Max(PeakU,Current.X); PeakL=FMath::Max(PeakL,Current.Y);
        }
        return FMath::Abs(PeakU-ExpectedPeak)<.09 && FMath::Abs(PeakL-ExpectedPeak)<.09
            && FMath::Abs(End.X-ExpectedEnd)<.015 && FMath::Abs(End.Y-ExpectedEnd)<.015;
    };
    if (Sequence)
    {
        // 25 samples at 25 Hz = exactly one idle cycle, rounded to the nearest game tick.
        int32 Prev=0;
        double MinU=100,MaxU=0,MinL=100,MaxL=0,Drift=0;
        for (int32 K=0;K<25;++K)
        {
            const int32 Tick=FMath::RoundToInt(K*120.f/25.f);
            Step(Tick-Prev); Prev=Tick;
            const FVector2D Value=Sample(TEXT("rest"),K,true);
            MinU=FMath::Min(MinU,Value.X);MaxU=FMath::Max(MaxU,Value.X);
            MinL=FMath::Min(MinL,Value.Y);MaxL=FMath::Max(MaxL,Value.Y);
            Drift=FMath::Max(Drift,FMath::Abs(Value.X-Value.Y));
        }
        const bool Good=MaxU-MinU>1.70 && MaxL-MinL>1.70 && Drift<.01 && Hyd->StabilizeStacks()==0;
        bPass &= Good;
        UE_LOG(LogTemp,Display,TEXT("HH_TEST IDLE %s upper=%.3f..%.3f lower=%.3f..%.3f drift=%.6f"),
            Good?TEXT("PASS"):TEXT("FAIL"),MinU,MaxU,MinL,MaxL,Drift);
    }
    Sample(TEXT("idle"),0,true);
    bPass &= RecordShot(TEXT("first"),2.4,0.);
    for (int32 i=2;i<30;++i)
    {
        if (!Shoot()) { bPass=false;break; }
        Step(1);
        Sample(TEXT("build"),i,false);
        Step(15);
    }
    bPass &= RecordShot(TEXT("six"),3.9,0.);
    bPass &= Hyd->StabilizeStacks()==6;
    if (Sequence)
    {
        int32 Prev=26;
        for (int32 K=6;K<52;++K)
        {
            const int32 Tick=FMath::RoundToInt(K*120.f/25.f);
            Step(Tick-Prev); Prev=Tick;
            Sample(TEXT("resume"),K,true);
        }
    }
    bPass &= Hyd->ActivateHeavyPierceAuthority();
    Step(30);
    Sample(TEXT("prime"),0,true);
    bPass &= RecordShot(TEXT("heavy"),4.25,.42);
    FFileHelper::SaveStringToFile(Csv,*(Dir/TEXT("motion.csv")));
    UE_LOG(LogTemp,Display,TEXT("HH_TEST COMPLETE measured_envelopes=%s"),bPass?TEXT("PASS"):TEXT("FAIL"));
    UE_LOG(LogTemp,Display,TEXT("HH_TEST DIRECTION=%s VISIBLE=%d"),bDirection?TEXT("PASS"):TEXT("FAIL"),bVisible);
    return bPass && bVisible && bDirection ? 0 : 7;
}
#endif
