#include "BlueCuffReviewCommandlet.h"

#if WITH_EDITOR
#include "BlueCuffReviewFrame.h"
#include "BlueCuffReviewClock.h"
#include "../Characters/FPSOutfitSecondaryMotion.h"
#include "../Characters/FPSBlueMageCuff.h"
#include "../UI/ColdSteelPreviewScene.h"
#include "../Weapons/M4A1MW19Assets.h"
#include "Animation/AnimSequence.h"
#include "AssetCompilingManager.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkeletalMeshComponent.h"
#include "ContentStreaming.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/TextureCube.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "ImageUtils.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "MaterialShared.h"
#include "HAL/IConsoleManager.h"
#include "Misc/FileHelper.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "RenderingThread.h"
#include "RHICommandList.h"
#include "Serialization/JsonSerializer.h"
#include "ShaderCompiler.h"
#include "UObject/StrongObjectPtr.h"

namespace SoftClothInventory { int32 Run(const TSharedPtr<FJsonObject>& Config,const FString& Folder); }
namespace KaitlinPanel { int32 Run(const FString& Mode,const FString& Params); }
namespace BlueSleeveReview
{

static void Hide(USkeletalMeshComponent* Part,int32 Slot)
{
    const auto* Data=Part->GetSkeletalMeshAsset()->GetResourceForRendering();
    if(!Data||Data->LODRenderData.IsEmpty())return;
    const auto& Sections=Data->LODRenderData[0].RenderSections;
    for(int32 I=0;I<Sections.Num();++I)
        if(Sections[I].MaterialIndex==Slot)Part->ShowMaterialSection(Slot,I,false,0);
}

static int32 Take(bool Sword,const FObj& Config,const FString& Params,const FString& Output)
{
    const bool Together=FParse::Param(*Params,TEXT("ViewClothCost"));
    const bool JumpProbe=Together||FParse::Param(*Params,TEXT("CuffJumpProbe"));
    const FString Name=JumpProbe?TEXT("jump"):(Sword?TEXT("swing"):TEXT("reload"));
    const FString Dir=Output/Name;
    IFileManager::Get().MakeDirectory(*Dir,true);
    const bool Quick=FParse::Param(*Params,TEXT("Scout"));
    const bool PerfOnly=FParse::Param(*Params,TEXT("PerfOnly"));
    const bool ImagesOnly=FParse::Param(*Params,TEXT("ImagesOnly"));
    const bool bCompareR2=FParse::Param(*Params,TEXT("CuffR2"));
    const bool bCostR3=FParse::Param(*Params,TEXT("CuffPerfR3"));
    if(JumpProbe&&(!bCostR3||Sword))return 31;
    if(bCostR3&&(!PerfOnly||ImagesOnly||Quick||bCompareR2))return 24;
    const bool HideWeapon=FParse::Param(*Params,TEXT("HideWeapon"));
    const bool Recreate=FParse::Param(*Params,TEXT("Recreate"));
    const int32 W=1920,H=1080;
    const FString Weapon=Sword?
        TEXT("/Game/Weapons/AzureRunesword20260913/SK_AzureRunesword_Manny.SK_AzureRunesword_Manny"):
        TEXT("/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416.SK_M4_FoldingSights_HK416");
    const FString AnimPath=Sword?FString(TEXT("/Game/Weapons/AzureRunesword20260913/A_RuneSword_Slash1")):
        M4A1MW19Assets::AnimationPath(TEXT("ue_m4a1"),JumpProbe?TEXT("jump"):TEXT("reload"));
    const auto Profile=Config->GetObjectField(TEXT("profiles"))->GetObjectField(Weapon);
    const auto Robe=Config->GetObjectField(TEXT("items"))->GetObjectField(TEXT("ue_blue_mage_robe"));
    const FString ArmPath=Profile->GetStringField(TEXT("native_bare_skin"));
    const FString ShirtPath=Robe->GetObjectField(TEXT("rig_meshes"))->GetStringField(Profile->GetStringField(TEXT("rig_profile")));
    FString Failure;
    auto Studio=FColdSteelPreviewScene::TryCreate(FPreviewScene::ConstructionValues().SetEditor(false)
        .SetCreatePhysicsScene(false).SetTransactional(false).SetForceMipsResident(true)
        .SetLightBrightness(2.15f).SetSkyBrightness(.85f),Failure);
    if(!Studio){UE_LOG(LogTemp,Error,TEXT("%s"),*Failure);return 10;}
    UWorld* World=Studio->GetWorld();
    World->SetShouldTick(false);
    Studio->SetSkyCubemap(LoadObject<UTextureCube>(nullptr,TEXT("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")));
    Studio->SetLightDirection(FRotator(-49,122,0));
    auto Light=[&](FRotator Rot,float Intensity,FLinearColor Color)
    {
        auto* Lamp=NewObject<UDirectionalLightComponent>(GetTransientPackage());
        Lamp->SetIntensity(Intensity);Lamp->SetLightColor(Color);Lamp->SetCastShadows(false);
        Studio->AddComponent(Lamp,FTransform(Rot));
    };
    Light(FRotator(-20,-56,0),1.65f,FLinearColor(1.f,.925f,.83f));
    Light(FRotator(-26,-158,0),2.15f,FLinearColor(.74f,.84f,1.f));
    Light(FRotator(19,38,0),.84f,FLinearColor(.82f,.91f,1.f));

    AActor* Host=World->SpawnActor<AActor>();
    auto* Clip=LoadObject<UAnimSequence>(nullptr,*AnimPath);
    auto* WeaponMesh=LoadObject<USkeletalMesh>(nullptr,*Weapon);
    auto* SkinMesh=LoadObject<USkeletalMesh>(nullptr,*ArmPath);
    auto* SleeveMesh=LoadObject<USkeletalMesh>(nullptr,*ShirtPath);
    if(!Clip||!WeaponMesh||!SkinMesh||!SleeveMesh)return 11;
    USkeletalMesh* NewMesh=SleeveMesh;
    TArray<FString> Earlier;
    if(bCompareR2||bCostR3)
    {
        const FString NewPath=FFPSBlueMageCuff::TailoredPath(ShirtPath);
        if(ShirtPath==NewPath)return 20;
        NewMesh=LoadObject<USkeletalMesh>(nullptr,*NewPath);
        if(!NewMesh)return 21;
        if(bCompareR2)FFPSBlueMageCuff::AddMaterials(Earlier,1);
        for(const auto& Path:Earlier)if(!LoadObject<UMaterialInterface>(nullptr,*Path))return 22;
        UE_LOG(LogTemp,Display,TEXT("BLUE_R2_TAKE %s vs %s"),*ShirtPath,*NewPath);
    }
    const int32 Revision=bCostR3?3:(bCompareR2?2:1);
    TArray<FString> Masters;FFPSBlueMageCuff::AddMaterials(Masters,Revision);
    for(const auto& Path:Masters)if(!LoadObject<UMaterialInterface>(nullptr,*Path))return 12;
    FAssetCompilingManager::Get().FinishAllCompilation();
    const FTransform PoseSpace(FRotator(0,90,0),FVector(0,0,150));
    auto Part=[&](USkeletalMesh* Mesh,USkeletalMeshComponent* Leader,AActor* Instance=nullptr)
    {
        AActor* PartHost=Instance?Instance:Host;
        auto* C=NewObject<USkeletalMeshComponent>(PartHost);
        PartHost->AddInstanceComponent(C);
        if(!Leader)PartHost->SetRootComponent(C);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetSkeletalMeshAsset(Mesh);C->SetForcedLOD(1);C->SetBoundsScale(3.f);
        C->SetCastShadow(false);C->SetReceivesDecals(false);
        C->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        Studio->AddComponent(C,PoseSpace);
        if(Leader)
        {
            C->AttachToComponent(Leader,FAttachmentTransformRules::SnapToTargetIncludingScale);
            C->SetLeaderPoseComponent(Leader,true);
        }
        C->SetTextureForceResidentFlag(true);C->PrestreamTextures(120.f,true);
        return C;
    };
    auto* Rig=Part(WeaponMesh,nullptr);
    auto* Skin=Part(SkinMesh,Rig);
    USkeletalMeshComponent* Sleeves[2]={Part(SleeveMesh,Rig),Part(NewMesh,Rig)};
    if(bCompareR2&&!FFPSBlueMageCuff::Bind(*Sleeves[0],Earlier))return 23;
    if(!FFPSBlueMageCuff::Bind(*Sleeves[1],Masters))return 13;
    for(const auto& Slot:Profile->GetArrayField(TEXT("hide_source_materials")))Hide(Rig,int32(Slot->AsNumber()));
    const auto Wrists=Robe->GetObjectField(TEXT("bare_wrist_materials"));
    int32 Wrist=Skin->GetMaterialIndex(TEXT("WristUnderlapSkin"));
    if(Wrists->HasField(ArmPath))
    {
        const auto Entry=Wrists->GetObjectField(ArmPath);
        Wrist=int32(Entry->GetNumberField(TEXT("slot")));
        auto* Mat=LoadObject<UMaterialInterface>(nullptr,*Entry->GetStringField(TEXT("material")));
        if(!Mat)return 14;
        Skin->SetMaterial(Wrist,Mat);
    }
    for(const auto& Slot:Robe->GetArrayField(TEXT("covers")))if(int32(Slot->AsNumber())!=Wrist)Hide(Skin,int32(Slot->AsNumber()));
    if(Profile->HasField(TEXT("base_hide_materials")))for(const auto& Slot:Profile->GetArrayField(TEXT("base_hide_materials")))Hide(Skin,int32(Slot->AsNumber()));

    FFPSOutfitSecondaryMotion Motion[2];
    Motion[0].Initialize(Rig,Sleeves[0],true,bCompareR2?1:0);
    Motion[1].Initialize(Rig,Sleeves[1],true,Revision);
    Rig->SetAnimationMode(EAnimationMode::AnimationSingleNode);
    Rig->PlayAnimation(Clip,false);Rig->SetPlayRate(0);
    const int32 Frames=FMath::CeilToInt(Clip->GetPlayLength()/Step);
    UE_LOG(LogTemp,Display,TEXT("BLUE_TAKE %s steps=%d asset=%s clip=%s"),*Name,Frames,*ShirtPath,*AnimPath);
    auto Animate=[&](USkeletalMeshComponent* Leader,int32 I)
    {
        Leader->SetPosition(FMath::Min(I*Step,Clip->GetPlayLength()),false);
        Leader->TickAnimation(0,false);Leader->RefreshBoneTransforms();
        Leader->UpdateComponentToWorld();Leader->ForceMotionVector();Leader->MarkRenderDynamicDataDirty();
        for(const auto& Weak:Leader->GetFollowerPoseComponents())
        {
            if(auto* C=Weak.Get())
            {
                C->UpdateFollowerComponent();C->ForceMotionVector();
                C->MarkRenderDynamicDataDirty();C->UpdateBounds();
                if(Recreate)C->MarkRenderStateDirty();
            }
        }
    };

    auto Pose=[&](int32 I)
    {
        ++GFrameCounter;
        World->TimeSeconds+=Step;World->DeltaTimeSeconds=Step;
        ENQUEUE_RENDER_COMMAND(CuffFrame)([](FRHICommandListImmediate&){++GFrameNumberRenderThread;});
        Animate(Rig,I);
    };

    TStrongObjectPtr<USceneCaptureComponent2D> Cam(NewObject<USceneCaptureComponent2D>(GetTransientPackage()));
    TStrongObjectPtr<UTextureRenderTarget2D> Target(NewObject<UTextureRenderTarget2D>(GetTransientPackage()));
    Target->RenderTargetFormat=RTF_RGBA8_SRGB;Target->ClearColor=FLinearColor(.04f,.047f,.059f,1);
    Target->InitAutoFormat(W,H);Target->UpdateResourceImmediate(true);
    Cam->TextureTarget=Target.Get();Cam->CaptureSource=SCS_FinalColorLDR;
    Cam->PrimitiveRenderMode=ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
    Cam->bCaptureEveryFrame=false;Cam->bCaptureOnMovement=false;Cam->bAlwaysPersistRenderingState=true;
    Cam->ShowFlags.SetAtmosphere(false);Cam->ShowFlags.SetFog(false);Cam->ShowFlags.SetVolumetricFog(false);
    Cam->ShowFlags.SetMotionBlur(false);Cam->ShowFlags.SetBloom(false);Cam->ShowFlags.SetTemporalAA(false);
    Cam->ShowFlags.SetAntiAliasing(true);Cam->ShowFlags.SetLighting(true);Cam->ShowFlags.SetMaterials(true);
    Cam->bOverride_CustomNearClippingPlane=true;Cam->CustomNearClippingPlane=.5f;
    float Exposure=.35f;FParse::Value(*Params,TEXT("EV="),Exposure);
    auto& PP=Cam->PostProcessSettings;
    PP.bOverride_AutoExposureMethod=true;PP.AutoExposureMethod=AEM_Manual;
    PP.bOverride_AutoExposureApplyPhysicalCameraExposure=true;PP.AutoExposureApplyPhysicalCameraExposure=false;
    PP.bOverride_AutoExposureBias=true;PP.AutoExposureBias=Exposure;
    PP.bOverride_FilmGrainIntensity=true;PP.FilmGrainIntensity=0;
    PP.bOverride_VignetteIntensity=true;PP.VignetteIntensity=0;
    Studio->AddComponent(Cam.Get(),FTransform::Identity);
    Pose(0);
    FAssetCompilingManager::Get().FinishAllCompilation();
    if(GShaderCompilingManager)GShaderCompilingManager->FinishAllCompilation();
    Studio->UpdateCaptureContents();
    World->SendAllEndOfFrameUpdates();FlushRenderingCommands();
    UTexture::ForceUpdateTextureStreaming();IStreamingManager::Get().StreamAllResources(0.f);
    const FName Hand= Sword?TEXT("hand_r"):TEXT("hand_l");
    const FName Elbow=Sword?TEXT("lowerarm_r"):TEXT("lowerarm_l");
    if(Rig->GetBoneIndex(Hand)<0||Rig->GetBoneIndex(Elbow)<0)return 15;
    float Reach=10.f,Side=16.f,Top=12.f,Macro=39.f;
    float EyeX=0.f,EyeY=-7.f,EyeZ=7.f,Pitch=0.f,Yaw=0.f,Fov=98.f;
    FParse::Value(*Params,TEXT("Reach="),Reach);FParse::Value(*Params,TEXT("Side="),Side);
    FParse::Value(*Params,TEXT("Top="),Top);FParse::Value(*Params,TEXT("Macro="),Macro);
    FParse::Value(*Params,TEXT("EyeX="),EyeX);FParse::Value(*Params,TEXT("EyeY="),EyeY);
    FParse::Value(*Params,TEXT("EyeZ="),EyeZ);FParse::Value(*Params,TEXT("Pitch="),Pitch);
    FParse::Value(*Params,TEXT("Yaw="),Yaw);FParse::Value(*Params,TEXT("Fov="),Fov);
    auto View=[&](bool Close)
    {
        if(!Close)
        {
            Cam->CustomNearClippingPlane=.8f;
            Cam->SetWorldLocationAndRotation(FVector(EyeX,EyeY,150+EyeZ),FRotator(Pitch,Yaw,0));
            Cam->FOVAngle=Fov;
            return;
        }
        const FVector HPos=Rig->GetSocketLocation(Hand);
        const FVector Axis=(HPos-Rig->GetSocketLocation(Elbow)).GetSafeNormal();
        const FVector Lateral=FVector::CrossProduct(Axis,FVector::UpVector).GetSafeNormal();
        const FVector Up=FVector::CrossProduct(Lateral,Axis).GetSafeNormal();
        const FVector Aim=HPos-3.6*Axis;
        const FVector Eye=Aim+Axis*Reach+Lateral*(Sword?-Side:Side)+Up*Top;
        Cam->CustomNearClippingPlane=float((Eye-Aim).Size())*.55f;
        const FVector Forward=(Aim-Eye).GetSafeNormal();
        // Keep the forearm across the frame during the stroke. Both versions
        // reuse this exact transform. Only the corresponding wrist drives it.
        Cam->SetWorldLocationAndRotation(Eye,FRotationMatrix::MakeFromXY(Forward,Axis*(Sword?-1.:1.)).ToQuat());
        Cam->FOVAngle=Macro;
    };
    auto Select=[&](int32 I,bool Close)
    {
        Cam->ClearShowOnlyComponents();
        if(!(Close||HideWeapon))Cam->ShowOnlyComponent(Rig);
        Cam->ShowOnlyComponent(Skin);Cam->ShowOnlyComponent(Sleeves[I]);
    };
    auto Settle=[&]()
    {
        Pose(0);
        for(auto& Solver:Motion){Solver.Tick(0.2f);for(int32 N=0;N<75;++N)Solver.Tick(Step);}
        World->SendAllEndOfFrameUpdates();FlushRenderingCommands();
    };
    Settle();
    View(false);
    FReviewFrame Frame{Config,Params,Name,Dir,ArmPath,AnimPath,Studio.Get(),World,Host,
        Clip,WeaponMesh,SleeveMesh,NewMesh,Rig,Skin,Sleeves,Motion,Masters,PoseSpace,
        Cam.Get(),Target.Get(),W,H,Frames,Hand,Part,Animate,Pose,View,Select,Settle};
    if(Together)
    {
        if (const int32 Result=Frame.RunClothTiming()) return Result;
        Cam->TextureTarget=nullptr;Cam->ClearShowOnlyComponents();
        FlushRenderingCommands();
        return 0;
    }
    for(int32 I=0;I<6;++I){Select(I%2,false);Cam->CaptureScene();FlushRenderingCommands();}
    if(GShaderCompilingManager)GShaderCompilingManager->FinishAllCompilation();
    if(JumpProbe)
    {
        if (const int32 Result=Frame.RunJumpProbe()) return Result;
        Cam->TextureTarget=nullptr;Cam->ClearShowOnlyComponents();
        FlushRenderingCommands();
        return 0;
    }
    if(!PerfOnly)
    {
        FString Record=TEXT("step,seconds,hand_x,hand_y,hand_z,elbow_x,elbow_y,elbow_z,cpd\n");
        for(int32 F=0;F<=Frames;++F)
        {
            Pose(F);
            for(auto& Solver:Motion)Solver.Tick(Step);
            const FVector A=Rig->GetSocketLocation(Hand),B=Rig->GetSocketLocation(Elbow);
            Record+=FString::Printf(TEXT("%d,%.6f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%d\n"),F,F*Step,A.X,A.Y,A.Z,B.X,B.Y,B.Z,Sleeves[1]->GetCustomPrimitiveData().Data.Num());
            if(Quick?(F%FMath::Max(Frames/6,1)!=0&&F!=Frames):(F%2!=0&&F!=Frames))continue;
            World->SendAllEndOfFrameUpdates();FlushRenderingCommands();
            for(int32 Close=0;Close<2;++Close)
            {
                View(Close!=0);
                for(int32 I=0;I<2;++I)
                {
                    Select(I,Close!=0);Cam->CaptureScene();FlushRenderingCommands();
                    TArray<FColor> Pixels;
                    if(!Target->GameThread_GetRenderTargetResource()->ReadPixels(Pixels))return 16;
                    const FString Stem=FString::Printf(TEXT("%s_%d_%04d"),Close?TEXT("detail"):TEXT("view"),I,F);
                    if(Quick)
                    {
                        for(auto& Px:Pixels)Px.A=255;
                        TArray64<uint8> PNG;FImageUtils::PNGCompressImageArray(W,H,Pixels,PNG);
                        if(!FFileHelper::SaveArrayToFile(PNG,*(Dir/(Stem+TEXT(".png")))))return 17;
                    }
                    else
                    {
                        TArrayView<const uint8> Bytes(reinterpret_cast<const uint8*>(Pixels.GetData()),Pixels.Num()*4);
                        if(!FFileHelper::SaveArrayToFile(Bytes,*(Dir/(Stem+TEXT(".bgra")))))return 18;
                    }
                }
            }
        }
        FFileHelper::SaveStringToFile(Record,*(Dir/TEXT("pose.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
    }

    if(bCostR3)
    {
        if (const int32 Result=Frame.RunCost()) return Result;
    }
    else if(!Quick&&!ImagesOnly)
    {
        FString Times=TEXT("run,frame,version,view,cpu_us,gpu_us\n");
        const bool Timestamps=GRHIGlobals.SupportsTimestampRenderQueries;
        // Pair every pose, reverse the order regularly, separate from readback.
        // One warmup then two measured passes per view, one simulated 60 Hz step.
        for(int32 Run=0;Run<6;++Run)
        {
            const bool Close=Run%2==1;
            Settle();
            for(int32 F=0;F<=Frames;++F)
            {
                Pose(F);View(Close);
                double Cpu[2];
                for(int32 Pass=0;Pass<2;++Pass)
                {
                    const int32 I=(F+Pass+Run/2)%2;
                    const uint64 Start=FPlatformTime::Cycles64();
                    Motion[I].Tick(Step);
                    Cpu[I]=FPlatformTime::ToSeconds64(FPlatformTime::Cycles64()-Start)*1.e6;
                }
                World->SendAllEndOfFrameUpdates();FlushRenderingCommands();
                if(Run<2&&F>14)break;
                for(int32 Pass=0;Pass<2;++Pass)
                {
                    const int32 I=(F+Pass+Run/2)%2;
                    Select(I,Close);
                    FRenderQueryRHIRef Before,After;
                    if(Timestamps)Mark(Before);
                    Cam->CaptureScene();
                    if(Timestamps)Mark(After);
                    FlushRenderingCommands();
                    uint64 T0=0,T1=0;
                    const bool Ok=Before&&After&&RHIGetRenderQueryResult(Before,T0,true)
                        &&RHIGetRenderQueryResult(After,T1,true)&&T1>T0;
                    if(Run>=2)Times+=FString::Printf(TEXT("%d,%d,%d,%s,%.4f,%lld\n"),
                        Run/2,F,I,Close?TEXT("detail"):TEXT("view"),Cpu[I],Ok?int64(T1-T0):int64(-1));
                }
            }
        }
        if(!FFileHelper::SaveStringToFile(Times,*(Dir/TEXT("timing.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))return 19;
    }
    Cam->TextureTarget=nullptr;Cam->ClearShowOnlyComponents();
    FlushRenderingCommands();
    UE_LOG(LogTemp,Display,TEXT("BLUE_COMPLETE %s"),*Name);
    return 0;
}
}
#endif

int32 UBlueCuffReviewCommandlet::Main(const FString& Params)
{
#if WITH_EDITOR
    FString PanelMode;
    if(FParse::Value(*Params,TEXT("KaitlinPanel="),PanelMode))return KaitlinPanel::Run(PanelMode,Params);
    FString BuildHem;
    if(FParse::Value(*Params,TEXT("BuildKaitlinHem="),BuildHem))
        return BlueSleeveReview::PublishHem(BuildHem);
    FString Folder;
    if(!FParse::Value(*Params,TEXT("CuffDir="),Folder)||Folder.Contains(TEXT(".."))||Folder.Contains(TEXT("/"))||Folder.Contains(TEXT("\\")))return 1;
    const bool bCompareR2=FParse::Param(*Params,TEXT("CuffR2"));
    const FString Output=FPaths::ProjectDir()/(FParse::Param(*Params,TEXT("CuffPerfR3"))?TEXT("Work/BlueMageCuffR3"):
        (bCompareR2?TEXT("Work/BlueMageCuffR2"):TEXT("Work/BlueMageCuffR1")))/Folder;
    FString Raw;
    if(!FFileHelper::LoadFileToString(Raw,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/modular_outfits.json"))))return 2;
    TSharedPtr<FJsonObject> Config;
    if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Raw),Config)||!Config)return 3;
    if(FParse::Param(*Params,TEXT("SoftClothInventory")))return SoftClothInventory::Run(Config,Folder);
    if(!FParse::Param(*Params,TEXT("SwingOnly")))
        if(const int32 Result=BlueSleeveReview::Take(false,Config,Params,Output))return Result;
    if(!FParse::Param(*Params,TEXT("ReloadOnly"))&&!FParse::Param(*Params,TEXT("CuffJumpProbe")))
    {
        if(const int32 Result=BlueSleeveReview::Take(true,Config,Params,Output))return Result;
        if(bCompareR2&&FParse::Param(*Params,TEXT("ReverseWrist")))
        {
            // Same clip and physics clock. Only the synchronized closeup
            // changes side, so the far arm cannot hide the crossing.
            return BlueSleeveReview::Take(true,Config,FString(TEXT("-Side=-17 -Reach=-2 -Top=16 "))+Params,Output/TEXT("reverse"));
        }
    }
    return 0;
#else
    return 4;
#endif
}
