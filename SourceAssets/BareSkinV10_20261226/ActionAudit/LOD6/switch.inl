#include "FPSArmJointCorrectiveComponent.h"
#include "FPSHandFoldCorrection.h"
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
#include "SkeletalRenderPublic.h"
#include "SceneInterface.h"
#include "automatic.inl"
static int32 SwitchViews(const FString& Dir,const TArray<FString>& Inputs,bool Repair,bool Auto)
{
    IFileManager::Get().MakeDirectory(*(Dir/TEXT("shots")),true);
    FString Failure;
    auto Studio=FColdSteelPreviewScene::TryCreate(FPreviewScene::ConstructionValues().SetEditor(false)
        .SetCreatePhysicsScene(false).SetTransactional(false).SetForceMipsResident(false)
        .SetLightBrightness(3.f).SetSkyBrightness(1.f),Failure);
    if(!Studio)return 31;
    UWorld* World=Studio->GetWorld();World->SetShouldTick(false);
    Studio->SetSkyCubemap(LoadObject<UTextureCube>(nullptr,TEXT("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")));
    Studio->DirectionalLight->SetCastShadows(false);
    auto* Fill=NewObject<UDirectionalLightComponent>();Fill->SetIntensity(1.4f);Fill->SetCastShadows(false);
    Studio->AddComponent(Fill,FTransform(FRotator(-10,140,0)));
    TStrongObjectPtr<UTextureRenderTarget2D> Target(NewObject<UTextureRenderTarget2D>());
    Target->RenderTargetFormat=RTF_RGBA8_SRGB;Target->InitAutoFormat(448,320);Target->UpdateResourceImmediate(true);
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


    FString Results;
    int32 Processed=0;
    for(const FString& Row:Inputs)
    {
        TArray<FString> Tokens;Row.ParseIntoArrayWS(Tokens);if(Tokens.Num()!=7)return 33;
        const auto Obj=[](const FString& P){return P+TEXT(".")+FPaths::GetCleanFilename(P);};
        auto* Mesh=LoadObject<USkeletalMesh>(nullptr,*Obj(Tokens[1]));
        auto* Driver=LoadObject<USkeletalMesh>(nullptr,*Obj(Tokens[6]));
        auto* Anim=Tokens[2]==TEXT("-")?nullptr:LoadObject<UAnimSequence>(nullptr,*Obj(Tokens[2]));
        if(!Mesh||!Driver||(!Anim&&Tokens[2]!=TEXT("-")))return 34;
        FAssetCompilingManager::Get().FinishAllCompilation();
        if(!ReconcileMaterials(Mesh,Tokens[0],Dir,Repair))return 69;
        APawn* Owner=World->SpawnActor<APawn>();
        auto* Rig=NewObject<USkeletalMeshComponent>(Owner);Owner->AddInstanceComponent(Rig);
        Rig->SetCollisionEnabled(ECollisionEnabled::NoCollision);Rig->SetCastShadow(false);Rig->SetVisibleInRayTracing(false);
        Rig->SetSkeletalMesh(Driver);Rig->SetForcedLOD(1);Rig->RegisterComponent();Rig->SetBoundsScale(2.f);
        Rig->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        if(Anim){
            Rig->SetAnimationMode(EAnimationMode::AnimationSingleNode);
            Rig->PlayAnimation(Anim,false);Rig->SetPlayRate(0.f);
            const float At=FCString::Atof(*Tokens[3]);
            Rig->SetPosition(At<0?-At*Anim->GetPlayLength():At,false);
        }
        USkeletalMeshComponent* Part=Rig;
        if(Driver!=Mesh)
        {
            Part=NewObject<USkeletalMeshComponent>(Owner);Owner->AddInstanceComponent(Part);
            Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Part->SetCastShadow(false);Part->SetVisibleInRayTracing(false);
            Part->SetSkeletalMesh(Mesh);Part->SetupAttachment(Rig);Part->SetLeaderPoseComponent(Rig);
            Part->bUseAttachParentBound=true;Part->RegisterComponent();Part->SetComponentTickEnabled(false);
        }
        auto* Control=NewObject<UFPSArmJointCorrectiveComponent>(Owner);Owner->AddInstanceComponent(Control);Control->RegisterComponent();
        Capture->ClearShowOnlyComponents();Capture->ShowOnlyComponent(Part);
        Rig->TickAnimation(0.f,false);Rig->RefreshBoneTransforms();
        if(GShaderCompilingManager)GShaderCompilingManager->FinishAllCompilation();
        FAssetCompilingManager::Get().FinishAllCompilation();
        const auto Bone=[Rig](const FString& Name){return Rig->GetSocketLocation(FName(*Name));};
        const FString S=TEXT("_")+Tokens[4];
        const FVector Hand=Bone(TEXT("hand")+S),Middle=Bone(TEXT("middle_01")+S);
        const FVector Axis=(Middle-Hand).GetSafeNormal();
        const FVector Across=(Bone(TEXT("index_01")+S)-Bone(TEXT("pinky_01")+S)).GetSafeNormal();
        const FVector Back=(Axis^Across).GetSafeNormal()*(Tokens[4]==TEXT("r")?-1.:1.);
        const FVector Center=Hand+Axis*FCString::Atof(*Tokens[5]),Eye=Center+(Back+Across*.26-Axis*.22).GetSafeNormal()*37.;
        const FRotator View=FRotationMatrix::MakeFromXZ(Center-Eye,Across).Rotator();
        UE_LOG(LogTemp,Display,TEXT("LOD6 BOUNDS %s hand=%s rig=%s part=%s axis=%.3f spread=%.3f"),*Tokens[0],*Hand.ToString(),*Rig->Bounds.Origin.ToString(),*Part->Bounds.Origin.ToString(),(Middle-Hand).Size(),Across.Size());
        Capture->FOVAngle=47.f;Capture->SetWorldLocationAndRotation(Eye,View);

        Studio->DirectionalLight->SetWorldRotation(View.RotateVector(FVector(1,.62,-.74)).Rotation());
        Fill->SetWorldRotation(View.RotateVector(FVector(.55,-.8,.24)).Rotation());
        if(Auto)
        {
            if(!DistanceSweep(Dir,Tokens[0],World,Capture.Get(),Rig,Part,Control,Eye,View))return 37;
            Capture->ClearShowOnlyComponents();Owner->Destroy();FlushRenderingCommands();
            UE_LOG(LogTemp,Display,TEXT("LOD6 AUTO %d/%d %s"),++Processed,Inputs.Num(),*Tokens[0]);
            if(Processed%4==0)CollectGarbage(RF_NoFlags);
            continue;
        }
        int32 Max=Mesh->GetLODNum()-1;
        TArray<int32> Seq;
        for(int32 L=0;L<=Max;++L)Seq.Add(L);
        for(int32 L=Max-1;L>=0;--L)Seq.Add(L);
        Seq.Add(-1);
        for(int32 Idx=0;Idx<Seq.Num();++Idx)
        {
            int32 L=Seq[Idx];
            Rig->SetForcedLOD(FMath::Min(L+1,Driver->GetLODNum()));
            if(Part!=Rig)Part->SetForcedLOD(L+1);
            const int32 Passes=(Idx==0?5:3);
            int32 RT=-1;
            for(int32 Tick=0;Tick<Passes;++Tick)
            {
                Rig->UpdateLODStatus();
                if(Part!=Rig)Part->UpdateLODStatus();
                Rig->TickAnimation(0.f,false);Rig->RefreshBoneTransforms();
                if(Part!=Rig)Part->UpdateFollowerComponent();
                Control->AuditApply();
                Rig->MarkRenderDynamicDataDirty();Part->MarkRenderDynamicDataDirty();
                World->SendAllEndOfFrameUpdates();
                Capture->CaptureScene();FlushRenderingCommands();
                if(Idx==0&&Tick==0)FPlatformProcess::Sleep(.004f);
            }
            if(auto* MO=Part->GetMeshObject()){
                ENQUEUE_RENDER_COMMAND(Lod6Inspect)([MO,&RT](FRHICommandListImmediate&){RT=MO->GetLOD();});
                FlushRenderingCommands();
            }
            TArray<FColor> Pixels;
            if(!Target->GameThread_GetRenderTargetResource()->ReadPixels(Pixels))return 35;
            int32 Seen=0;
            for(auto& P:Pixels){P.A=255;Seen+=int32(FMath::Max3(P.R,P.G,P.B)>18);}
            TArray64<uint8> PNG;FImageUtils::PNGCompressImageArray(448,320,Pixels,PNG);
            if(!FFileHelper::SaveArrayToFile(PNG,*(Dir/TEXT("shots")/(Tokens[0]+FString::Printf(TEXT("_%d.png"),Idx)))))return 36;
            const auto H=Bone(TEXT("hand")+S),Mid=Bone(TEXT("middle_01")+S);
            const auto A=Part->GetSocketLocation(FName(*(TEXT("hand")+S)));
            Results+=FString::Printf(TEXT("%s,%d,%d,%d,%d,%d,%d,%d,%d,%.7f,%.7f,%.7f\n"),*Tokens[0],Idx,L,Max+1,
                Rig->GetPredictedLODLevel(),Part->GetPredictedLODLevel(),RT,Seen,Control->AuditExternalWeights(),(H-Hand).Size(),(Mid-Middle).Size(),(H-A).Size());
        }
        Capture->ClearShowOnlyComponents();Owner->Destroy();FlushRenderingCommands();
        FFileHelper::SaveStringToFile(Results,*(Dir/TEXT("poses.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM, &IFileManager::Get(),FILEWRITE_Append);
        Results.Reset();
        UE_LOG(LogTemp,Display,TEXT("LOD6 TRANS %d/%d %s"),++Processed,Inputs.Num(),*Tokens[0]);
        if(Processed%4==0)CollectGarbage(RF_NoFlags);
    }
    return 0;
}
