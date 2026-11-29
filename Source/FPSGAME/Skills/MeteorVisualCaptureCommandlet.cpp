#include "MeteorVisualCaptureCommandlet.h"
#if WITH_EDITOR
#include "FPSMeteorStrike.h"
#include "MeteorAssets.h"
#include "AssetCompilingManager.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/TextureCube.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/TextureRenderTargetVolume.h"
#include "Engine/World.h"
#include "FXSystem.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/WorldSettings.h"
#include "ImageUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "MaterialShared.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "NiagaraComponent.h"
#include "NiagaraComputeExecutionContext.h"
#include "NiagaraDataInterfaceRenderTargetVolume.h"
#include "NiagaraEmitterInstance.h"
#include "NiagaraGpuComputeDispatchInterface.h"
#include "NiagaraSystem.h"
#include "NiagaraSystemInstance.h"
#include "NiagaraSystemInstanceController.h"
#include "NiagaraWorldManager.h"
#include "HAL/IConsoleManager.h"
#include "PrimitiveSceneProxy.h"
#include "RHIGPUReadback.h"
#include "RenderingThread.h"
#include "SceneInterface.h"
#include "TextureResource.h"
#endif

int32 UMeteorVisualCaptureCommandlet::Main(const FString& Params)
{
#if WITH_EDITOR
    FString Out=FPaths::ProjectSavedDir()/TEXT("MeteorVisualReview");
    FParse::Value(*Params,TEXT("Out="),Out);
    IFileManager::Get().MakeDirectory(*Out,true);
    FMath::RandInit(11214);
    TArray<UObject*> Loaded;
    for(const TCHAR* Path:MeteorSpellAssets::Visuals)
    {
        UObject* Asset=FSoftObjectPath(Path).TryLoad();
        if(!Asset){UE_LOG(LogTemp,Error,TEXT("METEOR_CAPTURE missing %s"),Path);return 2;}
        Loaded.Add(Asset);Asset->AddToRoot();
        if(auto* System=Cast<UNiagaraSystem>(Asset))
        {System->RequestCompile(false);System->WaitForCompilationComplete();}
    }
    FAssetCompilingManager::Get().FinishAllCompilation();
    if(FParse::Param(*Params,TEXT("Dragon")))
    {
        auto* DragonSys=Cast<UNiagaraSystem>(FSoftObjectPath(TEXT("/Game/Skills/DragonBreath20261013/Range2x20261019/NS_DragonVolume.NS_DragonVolume")).TryLoad());
        if(!DragonSys){UE_LOG(LogTemp,Error,TEXT("DRAGON_CAPTURE missing NS_DragonVolume"));return 2;}
        DragonSys->AddToRoot();DragonSys->RequestCompile(false);DragonSys->WaitForCompilationComplete();
        FAssetCompilingManager::Get().FinishAllCompilation();
        auto Settings=UWorld::InitializationValues().AllowAudioPlayback(false).CreatePhysicsScene(true)
            .RequiresHitProxies(false).CreateNavigation(false).CreateAISystem(false)
            .ShouldSimulatePhysics(false).SetTransactional(false);
        UWorld* World=UWorld::CreateWorld(EWorldType::GamePreview,false,TEXT("DragonVisualReview"),nullptr,true,ERHIFeatureLevel::Num,&Settings);
        World->FXSystem=FFXSystemInterface::Create(World->GetFeatureLevel(),World->Scene);
        World->Scene->SetFXSystem(World->FXSystem.Get());
        World->InitializeActorsForPlay(FURL());
        FlushRenderingCommands();
        if(!FNiagaraGpuComputeDispatchInterface::Get(World))return 3;
        auto* Floor=World->SpawnActor<AStaticMeshActor>();
        Floor->GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
        Floor->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube")));
        Floor->SetActorLocation(FVector(350,0,-25));Floor->SetActorScale3D(FVector(120,120,.5));
        Floor->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
        auto* Owner=World->SpawnActor<AActor>();
        auto* Light=NewObject<UDirectionalLightComponent>(Owner);Owner->AddInstanceComponent(Light);
        Light->SetMobility(EComponentMobility::Movable);
        Light->SetIntensity(10);Light->SetWorldRotation(FRotator(-42,35,0));Light->RegisterComponent();
        auto* Sky=NewObject<USkyLightComponent>(Owner);Owner->AddInstanceComponent(Sky);
        Sky->SourceType=SLS_SpecifiedCubemap;
        Sky->SetCubemap(LoadObject<UTextureCube>(nullptr,TEXT("/Engine/MapTemplates/Sky/DaylightAmbientCubemap.DaylightAmbientCubemap")));
        Sky->SetIntensity(1.1f);Sky->SetMobility(EComponentMobility::Movable);Sky->RegisterComponent();
        USkyLightComponent::UpdateSkyCaptureContents(World);
        auto* ScaleMarker=World->SpawnActor<AStaticMeshActor>();
        ScaleMarker->GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
        ScaleMarker->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube")));
        ScaleMarker->SetActorLocation(FVector(520,180,90));ScaleMarker->SetActorScale3D(FVector(.4,.4,1.8));
        ScaleMarker->SetActorEnableCollision(false);
        constexpr int32 W=960,H=540;
        auto* RT=NewObject<UTextureRenderTarget2D>();RT->AddToRoot();RT->RenderTargetFormat=RTF_RGBA8;
        RT->ClearColor=FLinearColor(.04f,.055f,.075f,1);RT->InitAutoFormat(W,H);RT->UpdateResourceImmediate(true);
        auto* Camera=NewObject<USceneCaptureComponent2D>(Owner);Owner->AddInstanceComponent(Camera);
        Camera->bAlwaysPersistRenderingState=true;
        Camera->bCaptureEveryFrame=Camera->bCaptureOnMovement=false;
        Camera->ShowFlagSettings.Add({TEXT("HeterogeneousVolumes"),true});
        Camera->RegisterComponent();
        Camera->TextureTarget=RT;Camera->CaptureSource=SCS_FinalColorLDR;Camera->FOVAngle=60;
        Camera->ShowFlags.SetTemporalAA(false);Camera->ShowFlags.SetAntiAliasing(false);Camera->ShowFlags.SetMotionBlur(false);
        Camera->ShowFlags.SetAtmosphere(false);Camera->ShowFlags.SetFog(false);
        Camera->ShowFlags.SetHeterogeneousVolumes(true);
        if(auto* CVar=IConsoleManager::Get().FindConsoleVariable(TEXT("r.HeterogeneousVolumes")))CVar->Set(1,ECVF_SetByCode);
        if(auto* CVar=IConsoleManager::Get().FindConsoleVariable(TEXT("r.HeterogeneousVolumes.DownsampleFactor")))CVar->Set(1,ECVF_SetByCode);
        Camera->PostProcessSettings.bOverride_AutoExposureMethod=true;Camera->PostProcessSettings.AutoExposureMethod=AEM_Manual;
        Camera->PostProcessSettings.bOverride_AutoExposureApplyPhysicalCameraExposure=true;Camera->PostProcessSettings.AutoExposureApplyPhysicalCameraExposure=false;
        Camera->PostProcessSettings.bOverride_AutoExposureBias=true;Camera->PostProcessSettings.AutoExposureBias=1.5f;
        Camera->PostProcessSettings.bOverride_BloomIntensity=true;Camera->PostProcessSettings.BloomIntensity=.45f;
        Camera->PostProcessSettings.AmbientCubemap=Sky->Cubemap;
        Camera->PostProcessSettings.bOverride_AmbientCubemapIntensity=true;Camera->PostProcessSettings.AmbientCubemapIntensity=.8f;
        World->BeginPlay();World->GetWorldSettings()->NotifyBeginPlay();World->GetWorldSettings()->NotifyMatchStarted();
        auto* DragonActor=World->SpawnActor<AActor>();
        auto* FX=NewObject<UNiagaraComponent>(DragonActor);DragonActor->AddInstanceComponent(FX);DragonActor->SetRootComponent(FX);
        FX->SetAutoActivate(false);FX->SetAsset(DragonSys);FX->SetCastShadow(false);FX->SetAllowScalability(false);
        FX->SetVisibility(true);
        FX->RegisterComponent();
        const float Range=750.f;
        const FVector Origin(0,0,155);
        const FVector Domain(Range*1.2f+160.f,Range*1.55f+160.f,Range*.65f+200.f);
        const int32 Res=128;
        DragonActor->SetActorLocationAndRotation(Origin+FVector(Range*.46f,0,0),FRotator::ZeroRotator);
        FX->SetWorldLocationAndRotation(Origin+FVector(Range*.46f,0,0),FRotator::ZeroRotator);
        FX->SetVariableVec3(TEXT("User.WorldSpaceSize"),Domain);
        FX->SetVariableInt(TEXT("User.ResolutionMaxAxis"),Res);
        FX->SetVariableFloat(TEXT("User.CellSize"),float(Domain.GetMax())/Res);
        FX->SetVariableBool(TEXT("User.DrawBounds"),false);
        FX->SetVariableFloat(TEXT("User.Range"),Range);
        FX->SetVariableFloat(TEXT("User.HalfAngle"),FMath::DegreesToRadians(45.f));
        FX->SetVariableFloat(TEXT("User.Strength"),1.f);
        FX->SetVariableFloat(TEXT("User.EmissionScale"),1.f);
        FX->SetVariablePosition(TEXT("User.Origin"),Origin);
        FX->SetVariableVec3(TEXT("User.Forward"),FVector(1,0,0));
        FX->SetVariableVec3(TEXT("User.Side"),FVector(0,1,0));
        FX->SetVariableVec3(TEXT("User.Up"),FVector(0,0,1));
        for(int32 I=0;I<9;++I)
        {
            FX->SetVariableFloat(*FString::Printf(TEXT("User.Ray%d"),I),Range);
            FX->SetVariableVec3(*FString::Printf(TEXT("User.HitNormal%d"),I),FVector(-1,0,0));
        }
        const FVector Bounds=Domain*.5f+FVector(64.f);
        FX->SetSystemFixedBounds(FBox(-Bounds,Bounds));
        FX->Activate(true);
        Camera->SetWorldLocationAndRotation(FVector(360,-760,260),(FVector(340,0,165)-FVector(360,-760,260)).Rotation());
        // Warm up GPU interfaces and force compilation of live Niagara dynamic/MIC volume shaders.
        for(int32 Warm=0;Warm<4;++Warm)
        {
            ++GFrameCounter;World->Tick(LEVELTICK_All,1.f/60);
            FNiagaraWorldManager::Get(World)->FlushComputeAndDeferredQueues(true);
            World->SendAllEndOfFrameUpdates();
            if(auto* Dispatch=FNiagaraGpuComputeDispatchInterface::Get(World))Dispatch->FlushAndWait_GameThread();
            FAssetCompilingManager::Get().FinishAllCompilation();
            Camera->CaptureScene();FlushRenderingCommands();
        }
        FX->ResetSystem();
        auto Snap=[&](const FString& Tag,const FVector& Eye,const FVector& LookAt,float Bias,float SkyI,const FLinearColor& Bg)
        {
            RT->ClearColor=Bg;
            Sky->SetIntensity(SkyI);
            Camera->PostProcessSettings.AutoExposureBias=Bias;
            Camera->PostProcessSettings.AmbientCubemapIntensity=SkyI;
            Camera->SetWorldLocationAndRotation(Eye,(LookAt-Eye).Rotation());
            Camera->CaptureScene();FlushRenderingCommands();
            TArray<FColor> Pixels;
            if(!RT->GameThread_GetRenderTargetResource()->ReadPixels(Pixels)||Pixels.Num()!=W*H)return false;
            for(FColor& Pixel:Pixels)Pixel.A=255;
            TArray64<uint8> PNG;FImageUtils::PNGCompressImageArray(W,H,Pixels,PNG);
            return FFileHelper::SaveArrayToFile(PNG,*(Out/Tag+TEXT(".png")));
        };
        int32 Saved=0;
        for(int32 Frame=0;Frame<=105;++Frame)
        {
            FX->SetVariablePosition(TEXT("User.Origin"),Origin);
            FX->SetVariableVec3(TEXT("User.Forward"),FVector(1,0,0));
            FX->SetVariableVec3(TEXT("User.Side"),FVector(0,1,0));
            FX->SetVariableVec3(TEXT("User.Up"),FVector(0,0,1));
            FX->SetVariableFloat(TEXT("User.Strength"),Frame<82?1.f:FMath::Clamp(1.f-(Frame-82)/39.f,0.f,1.f));
            FX->SetVariableFloat(TEXT("User.EmissionScale"),Frame<82?1.f:0.f);
            if(const auto Inst=FX->GetSystemInstanceController())Inst->SetLastRenderTime(World->GetTimeSeconds());
            ++GFrameCounter;World->Tick(LEVELTICK_All,1.f/60);
            FNiagaraWorldManager::Get(World)->FlushComputeAndDeferredQueues(true);
            World->SendAllEndOfFrameUpdates();
            if(auto* Dispatch=FNiagaraGpuComputeDispatchInterface::Get(World))Dispatch->FlushAndWait_GameThread();
            Camera->CaptureScene();FlushRenderingCommands();
            if(Frame==48)
            {
                const auto Inst=FX->GetSystemInstanceController();
                TArray<UMaterialInterface*> UsedMats;FX->GetUsedMaterials(UsedMats);
                bool bMatReady=!UsedMats.IsEmpty();
                for(auto* M:UsedMats)
                {
                    const auto* ResM=M?M->GetMaterialResource(World->Scene->GetShaderPlatform()):nullptr;
                    const auto* SM=ResM?ResM->GetGameThreadShaderMap():nullptr;
                    bMatReady&=SM&&SM->IsValidForRendering()&&ResM->IsCompilationFinished();
                }
                double MaxD=0,MaxT=0;int32 HotV=0;FIntVector GridSz=FIntVector::ZeroValue;
                if(Inst&&Inst->GetSystemInstance_Unsafe())
                {
                    for(const auto& Em:Inst->GetSystemInstance_Unsafe()->GetEmitters())
                        if(auto* GPU=Em->GetGPUContext())
                            for(auto* DI:GPU->GetDataInterfaces())
                                if(auto* Vol=Cast<UNiagaraDataInterfaceRenderTargetVolume>(DI))
                                {
                                    auto* VD=static_cast<FRenderTargetVolumeRWInstanceData_GameThread*>(Inst->GetSystemInstance_Unsafe()->FindDataInterfaceInstanceData(Vol));
                                    if(!VD||!VD->TargetTexture)continue;
                                    auto* Rsc=VD->TargetTexture->GameThread_GetRenderTargetResource();
                                    FRHITexture* Tex=Rsc?Rsc->GetRenderTargetTexture():nullptr;if(!Tex)continue;
                                    GridSz=VD->Size;TArray<FLinearColor> Vox;
                                    ENQUEUE_RENDER_COMMAND(ReadDragonDiag)([Tex,GridSz,&Vox](FRHICommandListImmediate& Cmd)
                                    {
                                        const auto Fmt=Tex->GetFormat();const int32 PB=GPixelFormats[Fmt].BlockBytes;
                                        FRHIGPUTextureReadback RB(TEXT("DragonDiag"));RB.EnqueueCopy(Cmd,Tex,FIntVector::ZeroValue,0,GridSz);
                                        Cmd.SubmitAndBlockUntilGPUIdle(true);
                                        int32 Pitch=0,H=0;const uint8* B=static_cast<const uint8*>(RB.Lock(Pitch,&H));
                                        if(B)
                                        {
                                            Vox.SetNumUninitialized(GridSz.X*GridSz.Y*GridSz.Z);
                                            for(int32 Z=0;Z<GridSz.Z;++Z)for(int32 Y=0;Y<GridSz.Y;++Y)for(int32 X=0;X<GridSz.X;++X)
                                            {
                                                const uint8* P=B+((Z*H+Y)*Pitch+X)*PB;FLinearColor V(0,0,0,0);
                                                if(Fmt==PF_G16R16F){V.R=reinterpret_cast<const FFloat16*>(P)[0];V.G=reinterpret_cast<const FFloat16*>(P)[1];}
                                                else if(Fmt==PF_FloatRGBA)V=reinterpret_cast<const FFloat16Color*>(P)->GetFloats();
                                                else if(Fmt==PF_A32B32G32R32F)V=*reinterpret_cast<const FLinearColor*>(P);
                                                else if(Fmt==PF_G32R32F){V.R=reinterpret_cast<const float*>(P)[0];V.G=reinterpret_cast<const float*>(P)[1];}
                                                Vox[(Z*GridSz.Y+Y)*GridSz.X+X]=V;
                                            }
                                        }
                                        RB.Unlock();
                                    });
                                    FlushRenderingCommands();
                                    for(const FLinearColor& V:Vox){MaxD=FMath::Max(MaxD,double(V.R));MaxT=FMath::Max(MaxT,double(V.G));if(V.G>.35f)++HotV;}
                                }
                }
                const auto* Proxy=FX->GetSceneProxy();
                UE_LOG(LogTemp,Display,TEXT("DRAGON_CAPTURE_DIAG frame=48 active=%d di=%d age=%.3f matReady=%d usedMats=%d proxyHV=%d hvShow=%d grid=%s maxD=%.3f maxT=%.3f hotV=%d"),
                    FX->IsActive(),Inst?Inst->GetAreDataInterfacesInitialized():0,Inst?Inst->GetAge():-1.f,
                    bMatReady?1:0,UsedMats.Num(),Proxy?(Proxy->IsHeterogeneousVolume()?1:0):-1,
                    Camera->ShowFlags.HeterogeneousVolumes?1:0,*GridSz.ToString(),MaxD,MaxT,HotV);
            }
            if(Frame==22||Frame==48||Frame==74||Frame==96)
            {
                Saved+=Snap(FString::Printf(TEXT("side_twilight_%03d"),Frame),FVector(360,-760,260),FVector(340,0,165),1.8f,.65f,FLinearColor(.025f,.03f,.04f,1));
                Saved+=Snap(FString::Printf(TEXT("side_day_%03d"),Frame),FVector(360,-760,260),FVector(340,0,165),.2f,1.5f,FLinearColor(.18f,.25f,.34f,1));
                Saved+=Snap(FString::Printf(TEXT("fpv_%03d"),Frame),FVector(-120,-65,195),FVector(460,0,155),1.2f,.95f,FLinearColor(.04f,.055f,.075f,1));
                Saved+=Snap(FString::Printf(TEXT("top34_%03d"),Frame),FVector(210,-520,560),FVector(350,0,140),1.4f,.85f,FLinearColor(.03f,.04f,.055f,1));
            }
        }
        UE_LOG(LogTemp,Display,TEXT("DRAGON_CAPTURE saved=%d out=%s"),Saved,*Out);
        FX->DeactivateImmediate();FlushRenderingCommands();World->DestroyWorld(false);FlushRenderingCommands();
        RT->RemoveFromRoot();DragonSys->RemoveFromRoot();
        return Saved==16?0:5;
    }
    auto Settings=UWorld::InitializationValues().AllowAudioPlayback(false).CreatePhysicsScene(true)
        .RequiresHitProxies(false).CreateNavigation(false).CreateAISystem(false)
        .ShouldSimulatePhysics(false).SetTransactional(false);
    UWorld* World=UWorld::CreateWorld(EWorldType::GamePreview,false,TEXT("MeteorVisualReview"),nullptr,true,ERHIFeatureLevel::Num,&Settings);
    World->FXSystem=FFXSystemInterface::Create(World->GetFeatureLevel(),World->Scene);
    World->Scene->SetFXSystem(World->FXSystem.Get());
    World->InitializeActorsForPlay(FURL());
    FlushRenderingCommands();
    if(!FNiagaraGpuComputeDispatchInterface::Get(World))return 3;
    auto* Floor=World->SpawnActor<AStaticMeshActor>();
    Floor->GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
    Floor->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube")));
    Floor->SetActorLocation(FVector(0,0,-25));Floor->SetActorScale3D(FVector(100,100,.5));
    Floor->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
    auto* Owner=World->SpawnActor<AActor>();
    auto* Light=NewObject<UDirectionalLightComponent>(Owner);Owner->AddInstanceComponent(Light);
    Light->SetMobility(EComponentMobility::Movable);
    Light->SetIntensity(12);Light->SetWorldRotation(FRotator(-42,25,0));Light->RegisterComponent();
    auto* Sky=NewObject<USkyLightComponent>(Owner);Owner->AddInstanceComponent(Sky);
    Sky->SourceType=SLS_SpecifiedCubemap;
    Sky->SetCubemap(LoadObject<UTextureCube>(nullptr,TEXT("/Engine/MapTemplates/Sky/DaylightAmbientCubemap.DaylightAmbientCubemap")));
    Sky->SetIntensity(.7f);Sky->SetMobility(EComponentMobility::Movable);Sky->RegisterComponent();
    USkyLightComponent::UpdateSkyCaptureContents(World);
    auto* ScaleMarker=World->SpawnActor<AStaticMeshActor>();
    ScaleMarker->GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
    ScaleMarker->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube")));
    ScaleMarker->SetActorLocation(FVector(-600,0,90));ScaleMarker->SetActorScale3D(FVector(.4,.4,1.8));
    ScaleMarker->SetActorEnableCollision(false);
    constexpr int32 W=960,H=540;
    auto* RT=NewObject<UTextureRenderTarget2D>();RT->AddToRoot();RT->RenderTargetFormat=RTF_RGBA8;
    RT->ClearColor=FLinearColor(.025f,.03f,.04f,1);RT->InitAutoFormat(W,H);RT->UpdateResourceImmediate(true);
    auto* Camera=NewObject<USceneCaptureComponent2D>(Owner);Owner->AddInstanceComponent(Camera);Camera->RegisterComponent();
    Camera->TextureTarget=RT;Camera->CaptureSource=SCS_FinalColorLDR;Camera->FOVAngle=62;
    Camera->bCaptureEveryFrame=Camera->bCaptureOnMovement=false;
    FVector Eye(900,-1200,430);FParse::Value(*Params,TEXT("EyeZ="),Eye.Z);
    Camera->SetWorldLocationAndRotation(Eye,(FVector(0,0,260)-Eye).Rotation());
    Camera->ShowFlags.SetTemporalAA(false);Camera->ShowFlags.SetAntiAliasing(false);Camera->ShowFlags.SetMotionBlur(false);
    Camera->ShowFlags.SetAtmosphere(false);Camera->ShowFlags.SetFog(false);
    Camera->PostProcessSettings.bOverride_AutoExposureMethod=true;Camera->PostProcessSettings.AutoExposureMethod=AEM_Manual;
    Camera->PostProcessSettings.bOverride_AutoExposureApplyPhysicalCameraExposure=true;Camera->PostProcessSettings.AutoExposureApplyPhysicalCameraExposure=false;
    Camera->PostProcessSettings.bOverride_AutoExposureBias=true;Camera->PostProcessSettings.AutoExposureBias=2.f;
    Camera->PostProcessSettings.bOverride_BloomIntensity=true;Camera->PostProcessSettings.BloomIntensity=.35f;
    Camera->PostProcessSettings.AmbientCubemap=Sky->Cubemap;
    Camera->PostProcessSettings.bOverride_AmbientCubemapIntensity=true;Camera->PostProcessSettings.AmbientCubemapIntensity=.7f;
    FAssetCompilingManager::Get().FinishAllCompilation();
    World->BeginPlay();
    // This preview world deliberately has no game mode/profile. UWorld::BeginPlay
    // alone never dispatches actor BeginPlay without a game mode's StartPlay.
    World->GetWorldSettings()->NotifyBeginPlay();
    World->GetWorldSettings()->NotifyMatchStarted();
    auto Step=[&]()
    {
        ++GFrameCounter;World->Tick(LEVELTICK_All,1.f/60);
        FNiagaraWorldManager::Get(World)->FlushComputeAndDeferredQueues(true);
        World->SendAllEndOfFrameUpdates();
        if(auto* Dispatch=FNiagaraGpuComputeDispatchInterface::Get(World))Dispatch->FlushAndWait_GameThread();
        Camera->CaptureScene();FlushRenderingCommands();
    };
    for(int32 I=0;I<12;++I)Step();
    APawn* Caster=World->SpawnActor<APawn>();
    AFPSMeteorStrike* Meteor=World->SpawnActor<AFPSMeteorStrike>();
    FFireMagicCast Cast;Cast.Radius=652.5f;Cast.AuraRadius=558.f;Cast.Duration=6.f;
    Cast.FallSeconds=.65f;Cast.TickSeconds=.5f;
    // No combatants, game instance, profile or save subsystem. Production actor
    // still owns all presentation timing, rock breakup, impact spawn and low fire.
    Meteor->InitializeStrike(Caster,Cast,FVector::ZeroVector,FVector::UpVector);
    FString Report=FString::Printf(TEXT("actor=AFPSMeteorStrike\nimpact=%s\nwidth=%d\nheight=%d\nfps=60\nfall_seconds=.65\n"),MeteorSpellAssets::Impact,W,H);
    int32 Saved=0;bool SawImpact=false;
    for(int32 Frame=0;Frame<180;++Frame)
    {
        Step();
        TArray<FColor> Pixels;
        if(!RT->GameThread_GetRenderTargetResource()->ReadPixels(Pixels)||Pixels.Num()!=W*H)return 4;
        for(FColor& Pixel:Pixels)Pixel.A=255;
        TArray64<uint8> PNG;FImageUtils::PNGCompressImageArray(W,H,Pixels,PNG);
        const FString File=Out/FString::Printf(TEXT("frame-%04d.png"),Frame);
        if(FFileHelper::SaveArrayToFile(PNG,*File))++Saved;
        if(Frame==44||Frame==59||Frame==89)
        {
            Report+=FString::Printf(TEXT("frame=%d world_time=%.3f begun_play=%d actor_begun_play=%d\n"),Frame,World->GetTimeSeconds(),World->HasBegunPlay(),Meteor->HasActorBegunPlay());
            for(TObjectIterator<UNiagaraComponent> It;It;++It)
                if(It->GetWorld()==World&&It->GetAsset()&&It->GetAsset()->GetName().Contains(TEXT("Meteor")))
                {
                    SawImpact|=It->GetAsset()->GetName().Contains(TEXT("Impact"))||It->GetAsset()->GetName().Contains(TEXT("Pressure"));
                    Report+=FString::Printf(TEXT("frame=%d component=%s system=%s active=%d\n"),Frame,*It->GetName(),*It->GetAsset()->GetName(),It->IsActive());
                }
        }
    }
    Report+=FString::Printf(TEXT("saved_frames=%d\n"),Saved);
    FFileHelper::SaveStringToFile(Report,*(Out/TEXT("capture.txt")));
    UE_LOG(LogTemp,Display,TEXT("METEOR_CAPTURE %s"),*Report);
    Meteor->FinishForRemoval();FlushRenderingCommands();World->DestroyWorld(false);FlushRenderingCommands();
    RT->RemoveFromRoot();for(UObject* Asset:Loaded)Asset->RemoveFromRoot();
    return Saved==180&&SawImpact?0:5;
#else
    return 1;
#endif
}
