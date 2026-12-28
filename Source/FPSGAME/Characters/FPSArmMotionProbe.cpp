#include "CoreMinimal.h"
#if WITH_EDITOR
#include "FPSArmJointCorrectiveComponent.h"
#include "FPSHandFoldCorrection.h"
#include "../Building/ForgeArmsMeshComponent.h"
#include "../WorldGeneration/VillageOilArmsMeshComponent.h"
#include "../UI/ColdSteelPreviewScene.h"
#include "Math/RotationMatrix.h"
#include "Animation/AnimSequence.h"
#include "Animation/MorphTarget.h"
#include "AssetCompilingManager.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExternalMorphSet.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/TextureCube.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "ImageUtils.h"
#include "Misc/FileHelper.h"
#include "RenderingThread.h"
#include "ShaderCompiler.h"
#include "UObject/StrongObjectPtr.h"

int32 FPSRunArmProbe(const FString& Dir)
{
    TArray<FString> Inputs;
    if(!FFileHelper::LoadFileToStringArray(Inputs,*(Dir/TEXT("cases.txt"))))return 30;
    IFileManager::Get().MakeDirectory(*(Dir/TEXT("shots")),true);
    FString Failure;
    auto Studio=FColdSteelPreviewScene::TryCreate(FPreviewScene::ConstructionValues().SetEditor(false)
        .SetCreatePhysicsScene(false).SetTransactional(false).SetForceMipsResident(true)
        .SetLightBrightness(3.f).SetSkyBrightness(1.f),Failure);
    if(!Studio)return 31;
    UWorld* World=Studio->GetWorld();World->SetShouldTick(false);
    Studio->SetSkyCubemap(LoadObject<UTextureCube>(nullptr,TEXT("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")));
    Studio->DirectionalLight->SetCastShadows(false);
    auto* Fill=NewObject<UDirectionalLightComponent>();Fill->SetIntensity(1.4f);Fill->SetCastShadows(false);
    Studio->AddComponent(Fill,FTransform(FRotator(-10,140,0)));
    TStrongObjectPtr<UTextureRenderTarget2D> Target(NewObject<UTextureRenderTarget2D>());
    Target->RenderTargetFormat=RTF_RGBA8_SRGB;Target->InitAutoFormat(960,540);Target->UpdateResourceImmediate(true);
    TStrongObjectPtr<USceneCaptureComponent2D> Capture(NewObject<USceneCaptureComponent2D>());
    Capture->TextureTarget=Target.Get();Capture->CaptureSource=SCS_FinalColorLDR;
    Capture->PrimitiveRenderMode=ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
    Capture->bCaptureEveryFrame=false;Capture->bCaptureOnMovement=false;Capture->bAlwaysPersistRenderingState=true;
    Capture->ShowFlags.SetAtmosphere(false);Capture->ShowFlags.SetFog(false);Capture->ShowFlags.SetVolumetricFog(false);
    Capture->ShowFlags.SetMotionBlur(false);Capture->ShowFlags.SetBloom(false);Capture->ShowFlags.SetTemporalAA(false);
    Capture->bOverride_CustomNearClippingPlane=true;Capture->CustomNearClippingPlane=1.f;
    auto& PP=Capture->PostProcessSettings;PP.bOverride_AutoExposureMethod=true;PP.AutoExposureMethod=AEM_Manual;
    PP.bOverride_AutoExposureApplyPhysicalCameraExposure=true;PP.AutoExposureApplyPhysicalCameraExposure=false;
    PP.bOverride_AutoExposureBias=true;PP.AutoExposureBias=.15f;
    PP.bOverride_DynamicGlobalIlluminationMethod=true;PP.DynamicGlobalIlluminationMethod=EDynamicGlobalIlluminationMethod::None;
    PP.bOverride_ReflectionMethod=true;PP.ReflectionMethod=EReflectionMethod::None;
    PP.bOverride_AmbientOcclusionIntensity=true;PP.AmbientOcclusionIntensity=0.f;
    PP.bOverride_VignetteIntensity=true;PP.VignetteIntensity=0.f;
    PP.bOverride_FilmGrainIntensity=true;PP.FilmGrainIntensity=0.f;
    Studio->AddComponent(Capture.Get(),FTransform::Identity);

    APawn* Owner=World->SpawnActor<APawn>();
    auto* Rig=NewObject<USkeletalMeshComponent>(Owner);Owner->AddInstanceComponent(Rig);
    Rig->SetCollisionEnabled(ECollisionEnabled::NoCollision);Rig->SetCastShadow(false);Rig->SetVisibleInRayTracing(false);
    Rig->SetForcedLOD(1);Rig->RegisterComponent();Rig->SetBoundsScale(10.f);
    auto* Control=NewObject<UFPSArmJointCorrectiveComponent>(Owner);Owner->AddInstanceComponent(Control);Control->RegisterComponent();
    FString Results;
    auto Render=[&](const FString& Name)
    {
        for(int I=0;I<3;++I)
        {
            World->SendAllEndOfFrameUpdates();Capture->CaptureScene();FlushRenderingCommands();
        }
        TArray<FColor> Pixels;if(!Target->GameThread_GetRenderTargetResource()->ReadPixels(Pixels))return false;
        for(auto& P:Pixels)P.A=255;
        TArray64<uint8> PNG;FImageUtils::PNGCompressImageArray(960,540,Pixels,PNG);
        return FFileHelper::SaveArrayToFile(PNG,*(Dir/TEXT("shots")/(Name+TEXT(".png"))));
    };
    auto* Toggle=IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Arms.FoldGuard"));
    if(!Toggle)return 43;
    for(auto& Row:Inputs)
    {
        TArray<FString> Tokens;Row.ParseIntoArrayWS(Tokens);if(Tokens.Num()!=6)return 33;
        const auto Obj=[](const FString& P){return P+TEXT(".")+FPaths::GetCleanFilename(P);};
        auto* Mesh=LoadObject<USkeletalMesh>(nullptr,*Obj(Tokens[1]));
        auto* Anim=LoadObject<UAnimSequence>(nullptr,*Obj(Tokens[2]));
        if(!Mesh||!Anim)return 34;
        FAssetCompilingManager::Get().FinishAllCompilation();
        Rig->SetSkeletalMesh(Mesh);Rig->SetAnimationMode(EAnimationMode::AnimationSingleNode);
        Rig->PlayAnimation(Anim,false);Rig->SetPlayRate(0.f);
        Rig->SetPosition(FCString::Atof(*Tokens[3]),false);
        Rig->TickAnimation(0.f,false);Rig->RefreshBoneTransforms();
        Capture->ClearShowOnlyComponents();Capture->ShowOnlyComponent(Rig);
        const auto Bone=[Rig](const FString& Name){return Rig->GetSocketLocation(FName(*Name));};
        const FString S=TEXT("_")+Tokens[4];
        const FVector Hand=Bone(TEXT("hand")+S),Middle=Bone(TEXT("middle_01")+S);
        const FVector Axis=(Middle-Hand).GetSafeNormal();
        const FVector Across=(Bone(TEXT("index_01")+S)-Bone(TEXT("pinky_01")+S)).GetSafeNormal();
        const FVector Back=(Axis^Across).GetSafeNormal()*(Tokens[4]==TEXT("r")?-1.:1.);
        const FVector Center=Hand+Axis*FCString::Atof(*Tokens[5]),Eye=Center+(Back+Across*.26-Axis*.22).GetSafeNormal()*31.;
        const FRotator View=FRotationMatrix::MakeFromXZ(Center-Eye,Across).Rotator();
        Capture->FOVAngle=42.f;Capture->SetWorldLocationAndRotation(Eye,View);
        // Keep frontal and side lighting constant in hand space across weapons.
        Studio->DirectionalLight->SetWorldRotation(View.RotateVector(FVector(1,.62,-.74)).Rotation());
        Fill->SetWorldRotation(View.RotateVector(FVector(.55,-.8,.24)).Rotation());
        Toggle->Set(0,ECVF_SetByCode);Control->AuditApply();
        if(GShaderCompilingManager)GShaderCompilingManager->FinishAllCompilation();
        FAssetCompilingManager::Get().FinishAllCompilation();
        if(!Render(Tokens[0]+TEXT("_before")))return 35;
        if(!Render(Tokens[0]+TEXT("_control")))return 37;
        Toggle->Set(1,ECVF_SetByCode);
        for(int I=0;I<100;++I)
        {
            Control->AuditApply();FlushRenderingCommands();
            if(Control->AuditExternalWeights()>0)break;
            FPlatformProcess::Sleep(.002f);
        }
        if(!Render(Tokens[0]+TEXT("_after")))return 36;
        const int NumBanks=Rig->IsValidExternalMorphSetLODIndex(0)?Rig->GetExternalMorphWeights(0).MorphSets.Num():0;
        int32 Active=Control->AuditExternalWeights(),JC=0;
        for(const auto& It:Rig->ActiveMorphTargets)
            if(It.Key&&It.Key->GetName().StartsWith(TEXT("JC_")))++JC;
        const double Start=FPlatformTime::Seconds();
        for(int I=0;I<120;++I)Control->AuditApply();
        const double MS=(FPlatformTime::Seconds()-Start)*1000./120.;
        Results+=FString::Printf(TEXT("%s jc=%d active=%d sets=%d ms=%.5f\n"),*Tokens[0],JC,Active,NumBanks,MS);
        UE_LOG(LogTemp,Display,TEXT("V10AUDIT tested %s jc=%d active=%d sets=%d ms=%.5f"),*Tokens[0],JC,Active,NumBanks,MS);
        FFileHelper::SaveStringToFile(Results,*(Dir/TEXT("probe.txt")));
    }
    // Independent station owner and a modular follower: exercise the manual-pose path,
    // which never calls an animation blueprint. Do not write any player state.
    auto* StationOwner=World->SpawnActor<AActor>();
    auto* Arms=NewObject<UForgeArmsMeshComponent>(StationOwner);
    StationOwner->AddInstanceComponent(Arms);Arms->RegisterComponent();Arms->SetComponentTickEnabled(false);
    Arms->SetCollisionEnabled(ECollisionEnabled::NoCollision);Arms->SetCastShadow(false);Arms->SetVisibleInRayTracing(false);
    auto* Base=LoadObject<USkeletalMesh>(nullptr,TEXT("/Game/Characters/ModularOutfit20260924/BarePalmV7/M4/SK_M4_BareArmsV7.SK_M4_BareArmsV7"));
    auto* Skin=LoadObject<USkeletalMesh>(nullptr,TEXT("/Game/Characters/ModularOutfit20260924/KaitlinPlayer20261023/ViewSkin/SK_KaitlinView_M4_2d7cb8abb4.SK_KaitlinView_M4_2d7cb8abb4"));
    if(!Base||!Skin)return 47;
    FAssetCompilingManager::Get().FinishAllCompilation();
    Arms->SetSkinnedAssetAndUpdate(Base,true);
    auto* Follower=NewObject<USkeletalMeshComponent>(StationOwner);
    StationOwner->AddInstanceComponent(Follower);Follower->SetSkeletalMeshAsset(Skin);
    Follower->SetupAttachment(Arms);Follower->SetLeaderPoseComponent(Arms);
    Follower->RegisterComponent();Follower->SetComponentTickEnabled(false);
    const auto& Ref=Base->GetRefSkeleton();
    auto Frames=Ref.GetRefBonePose();TArray<int32> Bounds;
    const int32 Hand=Ref.FindBoneIndex(TEXT("hand_l"));
    if(Hand<0)return 48;
    for(int32 I=0;I<Frames.Num();++I)
    {
        if(I==Hand)Frames[I].SetRotation((FQuat(FVector::UpVector,.42)*Frames[I].GetRotation()).GetNormalized());
        int32 Parent=Ref.GetParentIndex(I);if(Parent>=0)Frames[I]*=Frames[Parent];
        if(I==Hand||Ref.BoneIsChildOf(I,Hand))Bounds.Add(I);
    }
    Arms->CommitStationPose(Frames,Bounds);Arms->CommitStationPose(Frames,Bounds);
    const auto& Live=Arms->GetComponentSpaceTransforms();
    const bool Same=Live.IsValidIndex(Hand)&&Frames[Hand].Equals(Live[Hand],.001);
    const bool Both=Arms->ActiveMorphTargets.Num()&&Follower->ActiveMorphTargets.Num();
    Results+=FString::Printf(TEXT("station pose=%d jc=%d follower=%d\n"),Same,Arms->ActiveMorphTargets.Num(),Follower->ActiveMorphTargets.Num());
    FFileHelper::SaveStringToFile(Results,*(Dir/TEXT("probe.txt")));
    Follower->DestroyComponent();Arms->DestroyComponent();StationOwner->Destroy();
    Control->DestroyComponent();Rig->DestroyComponent();Owner->Destroy();FlushRenderingCommands();
    if(!Same||!Both)return 49;

    // A separate, optional inventory exercises the GPU buffers on every mapped asset,
    // including followers that are never played as standalone animation sources.
    TArray<FString> Banks;
    if(FFileHelper::LoadFileToStringArray(Banks,*(Dir/TEXT("banks.txt"))))
    {
        auto* Stand=World->SpawnActor<AActor>();
        auto* Part=NewObject<USkeletalMeshComponent>(Stand);
        Stand->AddInstanceComponent(Part);Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Part->SetVisibleInRayTracing(false);Part->SetCastShadow(false);
        Part->SetForcedLOD(1);Part->RegisterComponent();Part->SetComponentTickEnabled(false);
        FString Report;
        int32 Read=0,Fail=0;
        for(const FString& Path:Banks)
        {
            auto* M=LoadObject<USkeletalMesh>(nullptr,*(Path+TEXT(".")+FPaths::GetCleanFilename(Path)));
            if(!M)return 50;
            FAssetCompilingManager::Get().FinishAllCompilation();
            Part->SetSkeletalMeshAsset(M);Part->RefreshBoneTransforms();
            auto Test=FFPSHandFoldCorrection::Request(Part);
            for(int I=0;Test&&!Test->Ready()&&I<500;++I)
            {
                Test->Apply(Part,{});FlushRenderingCommands();
                if(!Test->Ready())FPlatformProcess::Sleep(.002f);
            }
            int32 Axes=0;bool bCleared=false;
            if(Test&&Test->Ready())
            {
                Test->ApplyProbe(0,.002f);Axes=Test->ActiveCount();
                World->SendAllEndOfFrameUpdates();FlushRenderingCommands();
                Test->Clear();bCleared=Test->ActiveCount()==0;
            }
            Test.Reset();
            const bool bDetached=!Part->IsValidExternalMorphSetLODIndex(0)||Part->GetExternalMorphSets(0).Num()==0;
            Report+=FString::Printf(TEXT("%s %d %d %d\n"),*Path,Axes,bCleared,bDetached);
            if(!Axes||!bCleared||!bDetached)++Fail;
            Part->SetSkeletalMeshAsset(nullptr);
            if(++Read%8==0)
            {
                FFileHelper::SaveStringToFile(Report,*(Dir/TEXT("bindings.txt")));
                FlushRenderingCommands();CollectGarbage(RF_NoFlags);
            }
        }
        Part->DestroyComponent();Stand->Destroy();FlushRenderingCommands();
        FFileHelper::SaveStringToFile(Report,*(Dir/TEXT("bindings.txt")));
        UE_LOG(LogTemp,Display,TEXT("V10AUDIT mapped surfaces %d failures %d"),Read,Fail);
        if(Fail)return 51;
    }
    return 0;
}
#endif
