#include "AstralEclipseVisualReview.h"
#if WITH_EDITOR
#include "AstralEclipseRune.h"
#include "KukriRiftRibbons.h"
#include "../GunsmithSystem.h"
#include "../ModularSwordVisual.h"
#include "../../Combat/AstralCrystalMarkComponent.h"
#include "../../Monsters/WolfMonster.h"
#include "../../Multiplayer/ColdSteelPlayerState.h"
#include "../../Skills/ColdSteelSkillRules.h"
#include "../../Skills/ColdSteelSkillTypes.h"
#include "../../UI/ColdSteelStatusModel.h"
#include "../../UI/ColdSteelUIStyle.h"
#include "../../UI/M4GunsmithWidget.h"
#include "../../UI/StatusEffectsComponent.h"
#include "../../UI/StatusEffectsHUD.h"
#include "../../FPSGAMECharacter.h"
#include "AssetCompilingManager.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Containers/Ticker.h"
#include "Dom/JsonObject.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "DynamicMesh/DynamicMeshAttributeSet.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/LocalPlayer.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Engine/TextureCube.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/Actor.h"
#include "GameFramework/PlayerController.h"
#include "ImageUtils.h"
#include "Interfaces/ISlateRHIRendererModule.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Misc/ScopeExit.h"
#include "Modules/ModuleManager.h"
#include "RenderingThread.h"
#include "Serialization/JsonSerializer.h"
#include "Slate/WidgetRenderer.h"
#include "Sound/SoundBase.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Layout/SBorder.h"

namespace
{
struct FShotStat
{
    int32 Width=0,Height=0,NonBgPixels=0;
    double MeanLuma=0.;
};

FShotStat SavePixelsPNG(const FString& FilePath,int32 Width,int32 Height,const TArray<FColor>& Pixels,const FColor& Bg=FColor(14,16,20,255))
{
    FShotStat Stat{Width,Height,0,0.};
    if(Pixels.Num()==Width*Height)
    {
        double SumLuma=0.;
        for(const FColor& P:Pixels)
        {
            SumLuma+=(0.2126*P.R+0.7152*P.G+0.0722*P.B)/255.0;
            if(FMath::Abs(int32(P.R)-Bg.R)+FMath::Abs(int32(P.G)-Bg.G)+FMath::Abs(int32(P.B)-Bg.B)>14)
                ++Stat.NonBgPixels;
        }
        Stat.MeanLuma=SumLuma/double(Pixels.Num());
        TArray64<uint8> PNG;
        FImageUtils::PNGCompressImageArray(Width,Height,Pixels,PNG);
        FFileHelper::SaveArrayToFile(PNG,*FilePath);
    }
    return Stat;
}

FShotStat CaptureWidgetPNG(FWidgetRenderer& Renderer,const TSharedRef<SWidget>& Widget,int32 Width,int32 Height,int32 WarmFrames,const FString& OutFile)
{
    const FVector2D Size(Width,Height);
    TStrongObjectPtr<UTextureRenderTarget2D> Target(FWidgetRenderer::CreateTargetFor(Size,TF_Bilinear,false));
    if(!Target.IsValid())return {};
    for(int32 I=0;I<WarmFrames;++I)
    {
        FTSTicker::GetCoreTicker().Tick(1.f/30.f);
        Renderer.DrawWidget(Target.Get(),Widget,Size,1.f/30.f);
        FlushRenderingCommands();
    }
    TArray<FColor> Pixels;
    FReadSurfaceDataFlags Read(RCM_UNorm);
    Read.SetLinearToGamma(false);
    Target->GameThread_GetRenderTargetResource()->ReadPixels(Pixels,Read);
    return SavePixelsPNG(OutFile,Width,Height,Pixels,FColor(10,12,16,255));
}

FShotStat CaptureScenePNG(UWorld* World,USceneCaptureComponent2D* Cam,UTextureRenderTarget2D* RT,int32 Width,int32 Height,const FString& OutFile)
{
    FAssetCompilingManager::Get().FinishAllCompilation();
    World->SendAllEndOfFrameUpdates();
    for(int32 I=0;I<3;++I)
    {
        Cam->CaptureScene();
        FlushRenderingCommands();
    }
    TArray<FColor> Pixels;
    RT->GameThread_GetRenderTargetResource()->ReadPixels(Pixels);
    return SavePixelsPNG(OutFile,Width,Height,Pixels);
}

FColdSteelItem MakeDaggerItem(UColdSteelStatusModel* Host,const TCHAR* BladeId,const TCHAR* RuneId)
{
    FColdSteelItem Item=Host->CreateItem(AstralEclipseRune::WeaponDef);
    Item.Place=1;
    Item.Cell=6;
    TSharedPtr<FJsonObject> Root;
    FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data),Root);
    if(!Root)Root=MakeShared<FJsonObject>();
    TSharedPtr<FJsonObject> PartsObj=MakeShared<FJsonObject>();
    PartsObj->SetStringField(TEXT("blade_1"),BladeId);
    PartsObj->SetStringField(AstralEclipseRune::Slot,RuneId);
    Root->SetObjectField(TEXT("gunsmith_parts"),PartsObj);
    Item.Data.Reset();
    FJsonSerializer::Serialize(Root.ToSharedRef(),TJsonWriterFactory<>::Create(&Item.Data));
    return Item;
}
}
#endif

int32 RunAstralEclipseVisualReview(const FString& Params)
{
#if !WITH_EDITOR
    return 1;
#else
    FString OutDir=TEXT("F:/FPSGAMEData/ArtReviews/CrystalDaggerAstralEclipse_20261208/VisualReviewUE5");
    FParse::Value(*Params,TEXT("Out="),OutDir);
    IFileManager::Get().MakeDirectory(*OutDir,true);

    if(!FSlateApplication::IsInitialized())
    {
        auto& Module=FModuleManager::LoadModuleChecked<ISlateRHIRendererModule>(TEXT("SlateRHIRenderer"));
        FSlateApplication::InitializeAsStandaloneApplication(Module.CreateSlateRHIRenderer());
    }
    FSlateApplication::Get().SetApplicationScale(1.f);

    // Preload all Astral Eclipse Relief3D & VFX assets synchronously so async handles resolve deterministically.
    for(const TCHAR* MP:{
        AstralEclipseRune::ClusterSMesh,AstralEclipseRune::ClusterMMesh,AstralEclipseRune::CrownLMesh,
        AstralEclipseRune::CrescentRingMesh,AstralEclipseRune::ShardNeedleMesh,AstralEclipseRune::ShockRingMesh})
    {
        LoadObject<UStaticMesh>(nullptr,MP);
    }
    for(const TCHAR* MP:{
        AstralEclipseRune::CrystalMarkMaterial,AstralEclipseRune::CrescentRingMaterial,AstralEclipseRune::SlashRiftMaterial,
        AstralEclipseRune::BladeMotesMaterial,AstralEclipseRune::ShatterWaveMaterial,AstralEclipseRune::PrismNeedleMaterial,
        TEXT("/Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/Relief3D/Materials/M_AstralRelief_Platinum.M_AstralRelief_Platinum"),
        TEXT("/Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/Relief3D/Materials/M_AstralRelief_IndigoEnamel.M_AstralRelief_IndigoEnamel"),
        TEXT("/Game/Weapons/CrystalDagger20261206/LegendaryAstralEclipse/Relief3D/Materials/M_AstralRelief_StarGem.M_AstralRelief_StarGem")})
    {
        LoadObject<UMaterialInterface>(nullptr,MP);
    }
    LoadObject<USoundBase>(nullptr,AstralEclipseRune::ImpactSound);

    const FString Original=FCommandLine::Get();
    const FString Slot=TEXT("AstralEclipseVisualReview_")+FGuid::NewGuid().ToString(EGuidFormats::Digits);
    FCommandLine::Set(*(TEXT("AstralEclipseVisualReview -ColdSteelProfile=")+Slot));
    auto* GI=NewObject<UGameInstance>(GEngine);
    GI->AddToRoot();
    GI->InitializeStandalone(TEXT("AstralEclipseVisualReview"));
    UWorld* World=GI->GetWorld();
    auto* Host=GI->GetSubsystem<UColdSteelStatusModel>();
    auto* Gunsmith=GI->GetSubsystem<UGunsmithSystem>();
    ON_SCOPE_EXIT
    {
        GI->Shutdown();
        if(World){GEngine->DestroyWorldContext(World);World->DestroyWorld(false);}
        GI->RemoveFromRoot();
        FCommandLine::Set(*Original);
    };
    if(!World||!Host||!Gunsmith)return 2;
    World->TimeSeconds=10.;

    auto Seed=Host->Snapshot();
    Seed.Items.Reset();
    Seed.ActiveWeaponSlot=6;
    Seed.Souls=5000;
    for(auto& Entry:Seed.Skills)Entry.Value.Level=1;
    FColdSteelItem Dagger=MakeDaggerItem(Host,TEXT("factory"),AstralEclipseRune::Id);
    Seed.Items={Dagger};

    auto* Model=Host->CreateShadowModel(Seed);
    if(!Model)return 3;
    Host->AdoptNetMirror(Seed);
    auto* PC=World->SpawnActor<APlayerController>();
    auto* Local=NewObject<ULocalPlayer>(GEngine);
    GI->AddLocalPlayer(Local,FPlatformUserId::CreateFromInternalId(0));
    PC->SetPlayer(Local);
    Local->PlayerController=PC;
    PC->SetAsLocalPlayerController();
    if(World->GetNumPlayerControllers()==0)World->AddController(PC);
    auto* PS=World->SpawnActor<AColdSteelPlayerState>();
    FActorSpawnParameters Spawn;
    Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Pawn=World->SpawnActor<AFPSGAMECharacter>(FVector(3500,0,500),FRotator::ZeroRotator,Spawn);
    PC->SetPlayerState(PS);PS->SetOwner(PC);PC->Possess(Pawn);Pawn->SetPlayerState(PS);
    PS->ShadowModel=Model;Pawn->NetShadowProfile=Model;Model->AttachPawn(Pawn);

    auto ShotsJson=MakeShared<FJsonObject>();
    auto RecordShot=[&](const FString& Key,const FShotStat& S,const TCHAR* Extra=TEXT(""))
    {
        auto Obj=MakeShared<FJsonObject>();
        Obj->SetNumberField(TEXT("width"),S.Width);
        Obj->SetNumberField(TEXT("height"),S.Height);
        Obj->SetNumberField(TEXT("non_bg_pixels"),S.NonBgPixels);
        Obj->SetNumberField(TEXT("mean_luma"),S.MeanLuma);
        if(Extra&&Extra[0])Obj->SetStringField(TEXT("detail"),Extra);
        ShotsJson->SetObjectField(Key,Obj);
        UE_LOG(LogTemp,Display,TEXT("VISUAL_REVIEW shot=%s size=%dx%d non_bg=%d luma=%.3f %s"),
            *Key,S.Width,S.Height,S.NonBgPixels,S.MeanLuma,Extra?Extra:TEXT(""));
    };

    // ------------------------------------------------------------------
    // 1 & 2. Live ColdSteel Gunsmith Workbench UI (Factory + Swift w/ 3D Relief + BladeMotes)
    // ------------------------------------------------------------------
    FWidgetRenderer Renderer(true,true);
    const FSlateBrush BackBrush=ColdSteelUI::RoundedBrush(FLinearColor(0.02f,0.025f,0.035f,1.f),0.f);
    if(Gunsmith->Begin(Dagger.InstanceId))
    {
        auto* Widget=CreateWidget<UM4GunsmithWidget>(PC);
        if(Widget)
        {
            TSharedRef<SWidget> UIRoot=SNew(SBorder).BorderImage(&BackBrush).Padding(0)[Widget->TakeWidget()];
            Widget->Construct();
            Widget->SelectCategory(TEXT("blade_2"));
            Widget->ChooseOption(TEXT("blade_2"),AstralEclipseRune::Id);
            const FShotStat S1=CaptureWidgetPNG(Renderer,UIRoot,1920,1080,24,OutDir/TEXT("01_ui_gunsmith_astral_eclipse.png"));
            RecordShot(TEXT("01_ui_gunsmith_astral_eclipse"),S1,TEXT("Blacksmith Factory+AstralEclipse"));

            Widget->SelectCategory(TEXT("blade_1"));
            Widget->ChooseOption(TEXT("blade_1"),TEXT("swift_blade"));
            Widget->SelectCategory(TEXT("blade_2"));
            Widget->ChooseOption(TEXT("blade_2"),AstralEclipseRune::Id);
            const FShotStat S2=CaptureWidgetPNG(Renderer,UIRoot,1920,1080,24,OutDir/TEXT("02_ui_gunsmith_swift_blade.png"));
            RecordShot(TEXT("02_ui_gunsmith_swift_blade"),S2,TEXT("Blacksmith Swift+AstralEclipse"));
            Widget->RemoveFromParent();
        }
        Gunsmith->Close();
    }

    // ------------------------------------------------------------------
    // 3. StatusEffectsHUD with lunarCrystal 5 stacks + Tooltip
    // ------------------------------------------------------------------
    {
        UStatusEffectsComponent::GetOrCreate(Pawn)->SetTimed(AstralEclipseRune::StatusEffectType,8.f,5);
        auto* HUD=CreateWidget<UStatusEffectsHUD>(PC);
        if(HUD)
        {
            TSharedRef<SWidget> HUDRoot=SNew(SBorder).BorderImage(&BackBrush).Padding(16)[HUD->TakeWidget()];
            HUD->Construct();
            const bool bPrevCursor=PC->bShowMouseCursor;
            PC->bShowMouseCursor=true;
            HUD->BindPawn(Pawn);
            HUD->Refresh();
            // Warm 2 frames first so Root/Tiles obtain valid CachedGeometry for ShowTip/PositionTip.
            CaptureWidgetPNG(Renderer,HUDRoot,960,460,2,OutDir/TEXT("03_ui_status_hud_lunar_crystal.png"));
            if(auto* Tile=HUD->TileFor(AstralEclipseRune::StatusEffectType))
                HUD->ShowTip(Tile);
            const FShotStat S3=CaptureWidgetPNG(Renderer,HUDRoot,960,460,3,OutDir/TEXT("03_ui_status_hud_lunar_crystal.png"));
            RecordShot(TEXT("03_ui_status_hud_lunar_crystal"),S3,TEXT("lunarCrystal 5 stacks + tooltip"));
            PC->bShowMouseCursor=bPrevCursor;
            HUD->RemoveFromParent();
        }
        UStatusEffectsComponent::GetOrCreate(Pawn)->Remove(AstralEclipseRune::StatusEffectType);
    }

    // ------------------------------------------------------------------
    // 4-9. Dedicated Headless D3D12 SM6 World Captures (3D Relief + VFX)
    // ------------------------------------------------------------------
    constexpr int32 CamW=1280,CamH=720;
    auto* RT=NewObject<UTextureRenderTarget2D>();
    RT->RenderTargetFormat=RTF_RGBA8;
    RT->ClearColor=FLinearColor(0.014f,0.016f,0.020f,1.f);
    RT->InitAutoFormat(CamW,CamH);
    RT->UpdateResourceImmediate(true);

    AActor* Rig=World->SpawnActor<AActor>(FVector::ZeroVector,FRotator::ZeroRotator,Spawn);
    auto* RootScene=NewObject<USceneComponent>(Rig);
    Rig->SetRootComponent(RootScene);Rig->AddInstanceComponent(RootScene);RootScene->RegisterComponent();

    auto* KeyLight=NewObject<UDirectionalLightComponent>(Rig);
    Rig->AddInstanceComponent(KeyLight);KeyLight->SetIntensity(4.5f);
    KeyLight->SetWorldRotation(FRotator(-32.f,35.f,0.f));KeyLight->RegisterComponent();

    auto* RimLight=NewObject<UDirectionalLightComponent>(Rig);
    Rig->AddInstanceComponent(RimLight);RimLight->SetIntensity(2.8f);RimLight->SetCastShadows(false);
    RimLight->SetLightColor(FLinearColor(0.75f,0.86f,1.0f));
    RimLight->SetWorldRotation(FRotator(18.f,-145.f,0.f));RimLight->RegisterComponent();

    auto* Sky=NewObject<USkyLightComponent>(Rig);
    Rig->AddInstanceComponent(Sky);Sky->SourceType=SLS_SpecifiedCubemap;
    Sky->SetCubemap(LoadObject<UTextureCube>(nullptr,TEXT("/Engine/MapTemplates/Sky/DaylightAmbientCubemap.DaylightAmbientCubemap")));
    Sky->SetIntensity(1.35f);Sky->SetMobility(EComponentMobility::Movable);Sky->RegisterComponent();
    USkyLightComponent::UpdateSkyCaptureContents(World);FlushRenderingCommands();

    auto* Cam=NewObject<USceneCaptureComponent2D>(Rig);
    Rig->AddInstanceComponent(Cam);Cam->RegisterComponent();
    Cam->TextureTarget=RT;
    Cam->CaptureSource=SCS_FinalColorLDR;
    Cam->PrimitiveRenderMode=ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
    Cam->bCaptureEveryFrame=Cam->bCaptureOnMovement=false;
    Cam->ShowFlags.SetTemporalAA(false);Cam->ShowFlags.SetAntiAliasing(true);Cam->ShowFlags.SetMotionBlur(false);
    Cam->ShowFlags.SetAtmosphere(false);Cam->ShowFlags.SetFog(false);Cam->ShowFlags.SetBloom(true);
    Cam->PostProcessSettings.bOverride_AutoExposureMethod=true;Cam->PostProcessSettings.AutoExposureMethod=AEM_Manual;
    Cam->PostProcessSettings.bOverride_AutoExposureApplyPhysicalCameraExposure=true;Cam->PostProcessSettings.AutoExposureApplyPhysicalCameraExposure=false;
    Cam->PostProcessSettings.bOverride_AutoExposureBias=true;Cam->PostProcessSettings.AutoExposureBias=0.25f;
    Cam->PostProcessSettings.bOverride_BloomIntensity=true;Cam->PostProcessSettings.BloomIntensity=0.38f;
    Cam->PostProcessSettings.AmbientCubemap=LoadObject<UTextureCube>(nullptr,TEXT("/Engine/MapTemplates/Sky/DaylightAmbientCubemap.DaylightAmbientCubemap"));
    Cam->PostProcessSettings.bOverride_AmbientCubemapIntensity=true;Cam->PostProcessSettings.AmbientCubemapIntensity=0.9f;

    auto SetupStageLight=[&](AActor* HostActor)
    {
        Cam->ShowOnlyComponents.Reset();
        TInlineComponentArray<UPrimitiveComponent*> Prims;
        HostActor->GetComponents(Prims);
        for(auto* P:Prims)if(P&&P->IsVisible())Cam->ShowOnlyComponent(P);
    };
    auto AimCam=[&](const FVector& Pos,const FVector& Target,float Fov)
    {
        Cam->FOVAngle=Fov;
        Cam->SetWorldLocationAndRotation(Pos,(Target-Pos).Rotation());
    };

    // 4 & 5. Factory Relief3D Full + 4x Oblique Macro + BladeMotes
    {
        AActor* StageA=World->SpawnActor<AActor>(FVector::ZeroVector,FRotator::ZeroRotator,Spawn);
        auto* Blade=NewObject<UStaticMeshComponent>(StageA);
        StageA->SetRootComponent(Blade);StageA->AddInstanceComponent(Blade);
        Blade->SetMobility(EComponentMobility::Movable);
        Blade->SetWorldLocation(FVector(0,0,500));
        Blade->RegisterComponent();
        ColdSteelModularSword::Apply(Blade,MakeDaggerItem(Host,TEXT("factory"),AstralEclipseRune::Id));
        for(int32 F=0;F<25;++F){++GFrameCounter;World->Tick(LEVELTICK_All,1.f/60.f);}
        SetupStageLight(StageA);

        AimCam(FVector(1.f,-76.f,514.5f),FVector(1.f,0.f,514.5f),26.f);
        const FShotStat S4=CaptureScenePNG(World,Cam,RT,CamW,CamH,OutDir/TEXT("04_ue5_relief3d_factory_full.png"));
        const auto* Motes=AstralEclipseRune::FindBladeMotes(Blade);
        const int32 MotesCount=Motes?Cast<UInstancedStaticMeshComponent>(Motes)->GetInstanceCount():0;
        RecordShot(TEXT("04_ue5_relief3d_factory_full"),S4,*FString::Printf(TEXT("motes=%d children=%d pos=%s"),MotesCount,Blade->GetAttachChildren().Num(),*Blade->GetComponentLocation().ToString()));

        // 4x Oblique Close-up centered on Z=15.05cm star medallion
        AimCam(FVector(7.2f,-21.5f,521.5f),FVector(0.f,0.f,515.f),16.f);
        const FShotStat S5=CaptureScenePNG(World,Cam,RT,CamW,CamH,OutDir/TEXT("05_ue5_relief3d_macro_oblique.png"));
        RecordShot(TEXT("05_ue5_relief3d_macro_oblique"),S5,TEXT("4x oblique UE5 SM6 macro"));
        ColdSteelModularSword::Clear(Blade);
        StageA->Destroy();
    }

    // 6. Side-by-side Swift + CrystalStrata full Relief3D
    {
        AActor* StageB=World->SpawnActor<AActor>(FVector::ZeroVector,FRotator::ZeroRotator,Spawn);
        auto* Pivot=NewObject<USceneComponent>(StageB);StageB->SetRootComponent(Pivot);StageB->AddInstanceComponent(Pivot);
        Pivot->SetWorldLocation(FVector(0,0,500));Pivot->RegisterComponent();
        auto* BladeL=NewObject<UStaticMeshComponent>(StageB);BladeL->SetMobility(EComponentMobility::Movable);StageB->AddInstanceComponent(BladeL);
        BladeL->SetupAttachment(Pivot);BladeL->SetRelativeLocation(FVector(-6.2f,0,0));BladeL->RegisterComponent();
        ColdSteelModularSword::Apply(BladeL,MakeDaggerItem(Host,TEXT("swift_blade"),AstralEclipseRune::Id));

        auto* BladeR=NewObject<UStaticMeshComponent>(StageB);BladeR->SetMobility(EComponentMobility::Movable);StageB->AddInstanceComponent(BladeR);
        BladeR->SetupAttachment(Pivot);BladeR->SetRelativeLocation(FVector(6.2f,0,0));BladeR->RegisterComponent();
        ColdSteelModularSword::Apply(BladeR,MakeDaggerItem(Host,TEXT("crystal_strata_blade"),AstralEclipseRune::Id));

        for(int32 F=0;F<10;++F){++GFrameCounter;World->Tick(LEVELTICK_All,1.f/60.f);}
        SetupStageLight(StageB);
        AimCam(FVector(0.f,-78.f,514.5f),FVector(0.f,0.f,514.5f),28.f);
        const FShotStat S6=CaptureScenePNG(World,Cam,RT,CamW,CamH,OutDir/TEXT("06_ue5_relief3d_swift_and_strata.png"));
        RecordShot(TEXT("06_ue5_relief3d_swift_and_strata"),S6,TEXT("Swift + CrystalStrata"));
        ColdSteelModularSword::Clear(BladeL);ColdSteelModularSword::Clear(BladeR);
        StageB->Destroy();
    }

    // 7. M_AstralSlashRift on real KukriRiftRibbons::Sweep DynamicMesh
    {
        using namespace UE::Geometry;
        AActor* StageR=World->SpawnActor<AActor>(FVector::ZeroVector,FRotator::ZeroRotator,Spawn);
        auto* RiftComp=NewObject<UDynamicMeshComponent>(StageR);
        StageR->SetRootComponent(RiftComp);StageR->AddInstanceComponent(RiftComp);
        RiftComp->SetMobility(EComponentMobility::Movable);RiftComp->SetCastShadow(false);

        FDynamicMesh3 Mesh;Mesh.EnableAttributes();
        FDynamicMeshUVOverlay* UV=Mesh.Attributes()->PrimaryUV();
        FDynamicMeshNormalOverlay* Normals=Mesh.Attributes()->PrimaryNormals();
        constexpr int32 N=KukriRiftRibbons::Stations;
        const int32 Base=Mesh.MaxVertexID();
        for(int32 S=0;S<N;++S)for(int32 E=0;E<2;++E)
        {
            const float* P=KukriRiftRibbons::Sweep[S][E];
            Mesh.AppendVertex(FVector3d(P[0],P[1],P[2]));
            UV->AppendElement(FVector2f(float(S)/(N-1),float(E)));
            Normals->AppendElement(FVector3f(0.f,0.f,1.f));
        }
        for(int32 S=0;S<N-1;++S)
        {
            const int32 A=Base+S*2;
            for(const FIndex3i T:{FIndex3i(A,A+2,A+1),FIndex3i(A+1,A+2,A+3)})
            {const int32 Id=Mesh.AppendTriangle(T);UV->SetTriangle(Id,T);Normals->SetTriangle(Id,T);}
        }
        RiftComp->SetMesh(MoveTemp(Mesh));
        if(auto* RiftMat=LoadObject<UMaterialInterface>(nullptr,AstralEclipseRune::SlashRiftMaterial))
        {
            auto* MID=UMaterialInstanceDynamic::Create(RiftMat,StageR);
            MID->SetScalarParameterValue(TEXT("SweepProgress"),0.82f);
            MID->SetScalarParameterValue(TEXT("RiftFade"),1.0f);
            MID->SetScalarParameterValue(TEXT("RiftStrength"),1.0f);
            RiftComp->SetMaterial(0,MID);
        }
        RiftComp->SetWorldLocation(FVector(0,0,500));
        RiftComp->RegisterComponent();
        SetupStageLight(StageR);
        AimCam(FVector(4.f,-35.f,650.f),FVector(4.f,-52.f,504.f),52.f);
        const FShotStat S7=CaptureScenePNG(World,Cam,RT,CamW,CamH,OutDir/TEXT("07_ue5_vfx_slash_rift.png"));
        RecordShot(TEXT("07_ue5_vfx_slash_rift"),S7,TEXT("Sweep ribbon MID Sweep=0.82"));
        StageR->Destroy();
    }

    // 8. Live AWolfMonster Mark Stages (1 / 3 / 5 stacks -> ClusterS, ClusterM, CrownL + CrescentRing)
    UClass* WolfClass=LoadClass<AWolfMonster>(nullptr,TEXT("/Game/Monsters/Wolf/BP_WolfMonster.BP_WolfMonster_C"));
    if(!WolfClass)WolfClass=AWolfMonster::StaticClass();
    auto CountActorVFX=[&](const TArray<AWolfMonster*>& Actors)
    {
        int32 StaticComps=0;
        for(auto* W:Actors)if(W)
        {
            TInlineComponentArray<UStaticMeshComponent*> SMs;W->GetComponents(SMs);
            for(auto* S:SMs)if(S&&S->IsVisible()&&S->GetStaticMesh())++StaticComps;
        }
        return StaticComps;
    };
    {
        TArray<AWolfMonster*> Wolves;
        const float Ys[]={-135.f,0.f,135.f};
        const int32 StackCounts[]={1,3,5};
        for(int32 I=0;I<3;++I)
        {
            auto* W=World->SpawnActor<AWolfMonster>(WolfClass,FVector(0.f,Ys[I],500.f),FRotator(0.f,180.f,0.f),Spawn);
            W->MaxHealth=W->Health=50000.f;
            if(auto* Move=W->GetCharacterMovement()){Move->GravityScale=0.f;Move->Velocity=FVector::ZeroVector;}
            UAstralCrystalMarkComponent::GetOrAdd(W)->AddRefractedStacks(StackCounts[I]);
            Wolves.Add(W);
        }
        FlushAsyncLoading();
        for(int32 F=0;F<18;++F){++GFrameCounter;FTSTicker::GetCoreTicker().Tick(1.f/60.f);World->Tick(LEVELTICK_All,1.f/60.f);}
        Cam->ShowOnlyComponents.Reset();
        for(auto* W:Wolves)
        {
            TInlineComponentArray<UPrimitiveComponent*> Prims;W->GetComponents(Prims);
            for(auto* P:Prims)if(P&&P->IsVisible())Cam->ShowOnlyComponent(P);
        }
        AimCam(FVector(-500.f,0.f,635.f),FVector(0.f,0.f,535.f),50.f);
        const FShotStat S8=CaptureScenePNG(World,Cam,RT,CamW,CamH,OutDir/TEXT("08_ue5_vfx_mark_stages.png"));
        RecordShot(TEXT("08_ue5_vfx_mark_stages"),S8,*FString::Printf(TEXT("Wolves 1/3/5 vfx_meshes=%d"),CountActorVFX(Wolves)));
        for(auto* W:Wolves)W->Destroy();
    }

    // 9. Live 6-stack Auto-Detonation ShockRing + Shards + Prism Refraction Beams
    {
        auto* Center=World->SpawnActor<AWolfMonster>(WolfClass,FVector(1200.f,0.f,500.f),FRotator::ZeroRotator,Spawn);
        Center->MaxHealth=Center->Health=50000.f;
        if(auto* Move=Center->GetCharacterMovement()){Move->GravityScale=0.f;Move->Velocity=FVector::ZeroVector;}
        TArray<AWolfMonster*> Targets{Center};
        const FVector Offsets[]={
            FVector(-120.f,-195.f,0.f),
            FVector(-120.f,195.f,0.f),
            FVector(175.f,-155.f,0.f),
            FVector(175.f,155.f,0.f),
        };
        for(const FVector& O:Offsets)
        {
            auto* W=World->SpawnActor<AWolfMonster>(WolfClass,FVector(1200.f,0.f,500.f)+O,FRotator::ZeroRotator,Spawn);
            W->MaxHealth=W->Health=50000.f;
            if(auto* Move=W->GetCharacterMovement()){Move->GravityScale=0.f;Move->Velocity=FVector::ZeroVector;}
            Targets.Add(W);
        }
        UAstralCrystalMarkComponent::GetOrAdd(Center)->AddRefractedStacks(5);
        FlushAsyncLoading();
        for(int32 F=0;F<6;++F){++GFrameCounter;FTSTicker::GetCoreTicker().Tick(1.f/60.f);World->Tick(LEVELTICK_All,1.f/60.f);}
        auto Shot=ColdSteelSkills::Snapshot(Pawn,&Dagger);
        Shot.bMelee=true;Shot.bRicochet=false;Shot.CriticalChance=0.f;Shot.DamagePanel={100.,0.,0.,0.};
        Shot.AttackMeta=1;Shot.MasteryAttackSerial=9901;
        FHitResult Hit(Center,nullptr,Center->GetActorLocation()+FVector(0,0,42.f),FVector::BackwardVector);
        UAstralCrystalMarkComponent::OnAstralHit(Center,Pawn,Model,Shot,Hit,false,FVector::ForwardVector);
        FlushAsyncLoading();
        for(int32 F=0;F<6;++F){++GFrameCounter;FTSTicker::GetCoreTicker().Tick(1.f/60.f);World->Tick(LEVELTICK_All,1.f/60.f);}
        Cam->ShowOnlyComponents.Reset();
        for(auto* W:Targets)
        {
            TInlineComponentArray<UPrimitiveComponent*> Prims;W->GetComponents(Prims);
            for(auto* P:Prims)if(P&&P->IsVisible())Cam->ShowOnlyComponent(P);
        }
        AimCam(FVector(740.f,-400.f,810.f),FVector(1200.f,0.f,535.f),54.f);
        const FShotStat S9=CaptureScenePNG(World,Cam,RT,CamW,CamH,OutDir/TEXT("09_ue5_vfx_detonation_refraction.png"));
        RecordShot(TEXT("09_ue5_vfx_detonation_refraction"),S9,*FString::Printf(TEXT("Burst+Refract vfx_meshes=%d"),CountActorVFX(Targets)));
        for(auto* W:Targets)W->Destroy();
    }

    auto Summary=MakeShared<FJsonObject>();
    Summary->SetBoolField(TEXT("complete"),true);
    Summary->SetStringField(TEXT("output_dir"),OutDir);
    Summary->SetObjectField(TEXT("shots"),ShotsJson);
    FString OutJson;
    FJsonSerializer::Serialize(Summary,TJsonWriterFactory<>::Create(&OutJson));
    FFileHelper::SaveStringToFile(OutJson,*(OutDir/TEXT("review_summary.json")));
    return 0;
#endif
}

int32 RunCrystalDaggerUniversalVisualReview(const FString& Params)
{
#if !WITH_EDITOR
    return 1;
#else
    FString OutDir=TEXT("F:/FPSGAMEData/ArtReviews/CrystalDaggerUniversalRelief_20261209/VisualReviewUE5");
    FParse::Value(*Params,TEXT("Out="),OutDir);
    IFileManager::Get().MakeDirectory(*OutDir,true);

    if(!FSlateApplication::IsInitialized())
    {
        auto& Module=FModuleManager::LoadModuleChecked<ISlateRHIRendererModule>(TEXT("SlateRHIRenderer"));
        FSlateApplication::InitializeAsStandaloneApplication(Module.CreateSlateRHIRenderer());
    }
    FSlateApplication::Get().SetApplicationScale(1.f);

    // Preload 3 shared SM6 Relief3D materials + all 18 universal StaticMeshes synchronously
    for(const TCHAR* MP:{
        TEXT("/Game/Weapons/CrystalDagger20261206/CommonRunes/Relief3D/Materials/M_CrystalRuneRelief_Metal.M_CrystalRuneRelief_Metal"),
        TEXT("/Game/Weapons/CrystalDagger20261206/CommonRunes/Relief3D/Materials/M_CrystalRuneRelief_Bed.M_CrystalRuneRelief_Bed"),
        TEXT("/Game/Weapons/CrystalDagger20261206/CommonRunes/Relief3D/Materials/M_CrystalRuneRelief_Emissive.M_CrystalRuneRelief_Emissive")})
    {
        LoadObject<UMaterialInterface>(nullptr,MP);
    }
    for(const TCHAR* RTag:{TEXT("Wing"),TEXT("Knot"),TEXT("Peaks")})
    {
        for(const TCHAR* VTag:{TEXT("Factory"),TEXT("Swift"),TEXT("HeavyBack"),TEXT("FoldedBalanced"),TEXT("CrescentRecurve"),TEXT("CrystalStrata")})
        {
            const FString MeshPath=FString::Printf(
                TEXT("/Game/Weapons/CrystalDagger20261206/CommonRunes/Relief3D/SM_CrystalDagger_Rune%s_%s.SM_CrystalDagger_Rune%s_%s"),
                RTag,VTag,RTag,VTag);
            LoadObject<UStaticMesh>(nullptr,*MeshPath);
        }
    }

    const FString Original=FCommandLine::Get();
    const FString Slot=TEXT("CrystalUniversalVisualReview_")+FGuid::NewGuid().ToString(EGuidFormats::Digits);
    FCommandLine::Set(*(TEXT("CrystalUniversalVisualReview -ColdSteelProfile=")+Slot));
    auto* GI=NewObject<UGameInstance>(GEngine);
    GI->AddToRoot();
    GI->InitializeStandalone(TEXT("CrystalUniversalVisualReview"));
    UWorld* World=GI->GetWorld();
    auto* Host=GI->GetSubsystem<UColdSteelStatusModel>();
    auto* Gunsmith=GI->GetSubsystem<UGunsmithSystem>();
    ON_SCOPE_EXIT
    {
        GI->Shutdown();
        if(World){GEngine->DestroyWorldContext(World);World->DestroyWorld(false);}
        GI->RemoveFromRoot();
        FCommandLine::Set(*Original);
    };
    if(!World||!Host||!Gunsmith)return 2;
    World->TimeSeconds=10.;

    auto Seed=Host->Snapshot();
    Seed.Items.Reset();
    Seed.ActiveWeaponSlot=6;
    Seed.Souls=5000;
    for(auto& Entry:Seed.Skills)Entry.Value.Level=1;
    FColdSteelItem Dagger=MakeDaggerItem(Host,TEXT("swift_blade"),TEXT("knife_mark_wing"));
    Seed.Items={Dagger};

    auto* Model=Host->CreateShadowModel(Seed);
    if(!Model)return 3;
    Host->AdoptNetMirror(Seed);
    auto* PC=World->SpawnActor<APlayerController>();
    auto* Local=NewObject<ULocalPlayer>(GEngine);
    GI->AddLocalPlayer(Local,FPlatformUserId::CreateFromInternalId(0));
    PC->SetPlayer(Local);
    Local->PlayerController=PC;
    PC->SetAsLocalPlayerController();
    if(World->GetNumPlayerControllers()==0)World->AddController(PC);
    auto* PS=World->SpawnActor<AColdSteelPlayerState>();
    FActorSpawnParameters Spawn;
    Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Pawn=World->SpawnActor<AFPSGAMECharacter>(FVector(3500,0,500),FRotator::ZeroRotator,Spawn);
    PC->SetPlayerState(PS);PS->SetOwner(PC);PC->Possess(Pawn);Pawn->SetPlayerState(PS);
    PS->ShadowModel=Model;Pawn->NetShadowProfile=Model;Model->AttachPawn(Pawn);

    auto ShotsJson=MakeShared<FJsonObject>();
    auto RecordShot=[&](const FString& Key,const FShotStat& S,const TCHAR* Extra=TEXT(""))
    {
        auto Obj=MakeShared<FJsonObject>();
        Obj->SetNumberField(TEXT("width"),S.Width);
        Obj->SetNumberField(TEXT("height"),S.Height);
        Obj->SetNumberField(TEXT("non_bg_pixels"),S.NonBgPixels);
        Obj->SetNumberField(TEXT("mean_luma"),S.MeanLuma);
        if(Extra&&Extra[0])Obj->SetStringField(TEXT("detail"),Extra);
        ShotsJson->SetObjectField(Key,Obj);
        UE_LOG(LogTemp,Display,TEXT("UNIV_VISUAL_REVIEW shot=%s size=%dx%d non_bg=%d luma=%.3f %s"),
            *Key,S.Width,S.Height,S.NonBgPixels,S.MeanLuma,Extra?Extra:TEXT(""));
    };

    // 1-3. Blacksmith Gunsmith Workbench UI (Common Wing/Swift, Knot/FoldedBalanced, Peaks/HeavyBack)
    FWidgetRenderer Renderer(true,true);
    const FSlateBrush BackBrush=ColdSteelUI::RoundedBrush(FLinearColor(0.02f,0.025f,0.035f,1.f),0.f);
    if(Gunsmith->Begin(Dagger.InstanceId))
    {
        auto* Widget=CreateWidget<UM4GunsmithWidget>(PC);
        if(Widget)
        {
            TSharedRef<SWidget> UIRoot=SNew(SBorder).BorderImage(&BackBrush).Padding(0)[Widget->TakeWidget()];
            Widget->Construct();
            Widget->SelectCategory(TEXT("blade_2"));

            Widget->SelectCategory(TEXT("blade_1"));Widget->ChooseOption(TEXT("blade_1"),TEXT("swift_blade"));
            Widget->SelectCategory(TEXT("blade_2"));Widget->ChooseOption(TEXT("blade_2"),TEXT("knife_mark_wing"));
            RecordShot(TEXT("01_ui_gunsmith_wing_swift"),CaptureWidgetPNG(Renderer,UIRoot,1920,1080,24,OutDir/TEXT("01_ui_gunsmith_wing_swift.png")),TEXT("Blacksmith Swift+Wing"));

            Widget->SelectCategory(TEXT("blade_1"));Widget->ChooseOption(TEXT("blade_1"),TEXT("folded_balanced_blade"));
            Widget->SelectCategory(TEXT("blade_2"));Widget->ChooseOption(TEXT("blade_2"),TEXT("knife_mark_knot"));
            RecordShot(TEXT("02_ui_gunsmith_knot_folded"),CaptureWidgetPNG(Renderer,UIRoot,1920,1080,24,OutDir/TEXT("02_ui_gunsmith_knot_folded.png")),TEXT("Blacksmith FoldedBalanced+Knot"));

            Widget->SelectCategory(TEXT("blade_1"));Widget->ChooseOption(TEXT("blade_1"),TEXT("heavy_back_blade"));
            Widget->SelectCategory(TEXT("blade_2"));Widget->ChooseOption(TEXT("blade_2"),TEXT("knife_mark_peaks"));
            RecordShot(TEXT("03_ui_gunsmith_peaks_heavy"),CaptureWidgetPNG(Renderer,UIRoot,1920,1080,24,OutDir/TEXT("03_ui_gunsmith_peaks_heavy.png")),TEXT("Blacksmith HeavyBack+Peaks"));
            Widget->RemoveFromParent();
        }
        Gunsmith->Close();
    }

    // 4-9. D3D12 SM6 SceneCaptureStage (Trios + 4x Oblique Macros)
    constexpr int32 CamW=1280,CamH=720;
    auto* RT=NewObject<UTextureRenderTarget2D>();
    RT->RenderTargetFormat=RTF_RGBA8;
    RT->ClearColor=FLinearColor(0.014f,0.016f,0.020f,1.f);
    RT->InitAutoFormat(CamW,CamH);
    RT->UpdateResourceImmediate(true);

    AActor* Rig=World->SpawnActor<AActor>(FVector::ZeroVector,FRotator::ZeroRotator,Spawn);
    auto* RootScene=NewObject<USceneComponent>(Rig);
    Rig->SetRootComponent(RootScene);Rig->AddInstanceComponent(RootScene);RootScene->RegisterComponent();

    auto* KeyLight=NewObject<UDirectionalLightComponent>(Rig);
    Rig->AddInstanceComponent(KeyLight);KeyLight->SetIntensity(4.5f);
    KeyLight->SetWorldRotation(FRotator(-32.f,35.f,0.f));KeyLight->RegisterComponent();

    auto* RimLight=NewObject<UDirectionalLightComponent>(Rig);
    Rig->AddInstanceComponent(RimLight);RimLight->SetIntensity(2.8f);RimLight->SetCastShadows(false);
    RimLight->SetLightColor(FLinearColor(0.75f,0.86f,1.0f));
    RimLight->SetWorldRotation(FRotator(18.f,-145.f,0.f));RimLight->RegisterComponent();

    auto* Sky=NewObject<USkyLightComponent>(Rig);
    Rig->AddInstanceComponent(Sky);Sky->SourceType=SLS_SpecifiedCubemap;
    Sky->SetCubemap(LoadObject<UTextureCube>(nullptr,TEXT("/Engine/MapTemplates/Sky/DaylightAmbientCubemap.DaylightAmbientCubemap")));
    Sky->SetIntensity(1.35f);Sky->SetMobility(EComponentMobility::Movable);Sky->RegisterComponent();
    USkyLightComponent::UpdateSkyCaptureContents(World);FlushRenderingCommands();

    auto* Cam=NewObject<USceneCaptureComponent2D>(Rig);
    Rig->AddInstanceComponent(Cam);Cam->RegisterComponent();
    Cam->TextureTarget=RT;Cam->CaptureSource=SCS_FinalColorLDR;
    Cam->PrimitiveRenderMode=ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
    Cam->bCaptureEveryFrame=Cam->bCaptureOnMovement=false;
    Cam->ShowFlags.SetTemporalAA(false);Cam->ShowFlags.SetAntiAliasing(true);Cam->ShowFlags.SetMotionBlur(false);
    Cam->ShowFlags.SetAtmosphere(false);Cam->ShowFlags.SetFog(false);Cam->ShowFlags.SetBloom(true);
    Cam->PostProcessSettings.bOverride_AutoExposureMethod=true;Cam->PostProcessSettings.AutoExposureMethod=AEM_Manual;
    Cam->PostProcessSettings.bOverride_AutoExposureApplyPhysicalCameraExposure=true;Cam->PostProcessSettings.AutoExposureApplyPhysicalCameraExposure=false;
    Cam->PostProcessSettings.bOverride_AutoExposureBias=true;Cam->PostProcessSettings.AutoExposureBias=0.25f;
    Cam->PostProcessSettings.bOverride_BloomIntensity=true;Cam->PostProcessSettings.BloomIntensity=0.38f;
    Cam->PostProcessSettings.AmbientCubemap=LoadObject<UTextureCube>(nullptr,TEXT("/Engine/MapTemplates/Sky/DaylightAmbientCubemap.DaylightAmbientCubemap"));
    Cam->PostProcessSettings.bOverride_AmbientCubemapIntensity=true;Cam->PostProcessSettings.AmbientCubemapIntensity=0.9f;

    auto SetupShowList=[&](AActor* HostActor)
    {
        Cam->ShowOnlyComponents.Reset();
        TInlineComponentArray<UPrimitiveComponent*> Prims;
        HostActor->GetComponents(Prims);
        for(auto* P:Prims)if(P&&P->IsVisible())Cam->ShowOnlyComponent(P);
    };
    auto CaptureTrio=[&](const TCHAR* Key,const TCHAR* RuneId,const TCHAR* B0,const TCHAR* B1,const TCHAR* B2,const TCHAR* Detail)
    {
        AActor* Stage=World->SpawnActor<AActor>(FVector::ZeroVector,FRotator::ZeroRotator,Spawn);
        auto* Pivot=NewObject<USceneComponent>(Stage);Stage->SetRootComponent(Pivot);Stage->AddInstanceComponent(Pivot);
        Pivot->SetWorldLocation(FVector(0,0,500));Pivot->RegisterComponent();
        TArray<UStaticMeshComponent*> Blades;
        const TCHAR* Bids[]={B0,B1,B2};
        const float Xs[]={-9.5f,0.f,9.5f};
        for(int32 I=0;I<3;++I)
        {
            auto* SM=NewObject<UStaticMeshComponent>(Stage);SM->SetMobility(EComponentMobility::Movable);Stage->AddInstanceComponent(SM);
            SM->SetupAttachment(Pivot);SM->SetRelativeLocation(FVector(Xs[I],0,0));SM->RegisterComponent();
            ColdSteelModularSword::Apply(SM,MakeDaggerItem(Host,Bids[I],RuneId));
            Blades.Add(SM);
        }
        for(int32 F=0;F<10;++F){++GFrameCounter;World->Tick(LEVELTICK_All,1.f/60.f);}
        SetupShowList(Stage);
        Cam->FOVAngle=28.f;
        Cam->SetWorldLocationAndRotation(FVector(0.f,-84.f,515.f),(FVector(0.f,0.f,515.f)-FVector(0.f,-84.f,515.f)).Rotation());
        RecordShot(Key,CaptureScenePNG(World,Cam,RT,CamW,CamH,OutDir/(FString(Key)+TEXT(".png"))),Detail);
        for(auto* B:Blades)ColdSteelModularSword::Clear(B);
        Stage->Destroy();
    };
    auto CaptureMacro4x=[&](const TCHAR* Key,const TCHAR* BladeId,const TCHAR* RuneId,float TargetZ,const TCHAR* Detail)
    {
        AActor* Stage=World->SpawnActor<AActor>(FVector::ZeroVector,FRotator::ZeroRotator,Spawn);
        auto* SM=NewObject<UStaticMeshComponent>(Stage);Stage->SetRootComponent(SM);Stage->AddInstanceComponent(SM);
        SM->SetMobility(EComponentMobility::Movable);SM->SetWorldLocation(FVector(0,0,500));SM->RegisterComponent();
        ColdSteelModularSword::Apply(SM,MakeDaggerItem(Host,BladeId,RuneId));
        for(int32 F=0;F<10;++F){++GFrameCounter;World->Tick(LEVELTICK_All,1.f/60.f);}
        SetupShowList(Stage);
        const FVector Eye(7.2f,-21.5f,500.f+TargetZ+6.5f);
        const FVector Tgt(0.f,0.f,500.f+TargetZ);
        Cam->FOVAngle=16.f;
        Cam->SetWorldLocationAndRotation(Eye,(Tgt-Eye).Rotation());
        RecordShot(Key,CaptureScenePNG(World,Cam,RT,CamW,CamH,OutDir/(FString(Key)+TEXT(".png"))),Detail);
        ColdSteelModularSword::Clear(SM);
        Stage->Destroy();
    };

    CaptureTrio(TEXT("04_ue5_trio_wing_blades"),TEXT("knife_mark_wing"),TEXT("factory"),TEXT("swift_blade"),TEXT("crescent_recurve_blade"),TEXT("Wing: Factory + Swift + Crescent"));
    CaptureTrio(TEXT("05_ue5_trio_knot_blades"),TEXT("knife_mark_knot"),TEXT("factory"),TEXT("folded_balanced_blade"),TEXT("swift_blade"),TEXT("Knot: Factory + Folded + Swift"));
    CaptureTrio(TEXT("06_ue5_trio_peaks_blades"),TEXT("knife_mark_peaks"),TEXT("factory"),TEXT("heavy_back_blade"),TEXT("crystal_strata_blade"),TEXT("Peaks: Factory + HeavyBack + CrystalStrata"));

    CaptureMacro4x(TEXT("07_ue5_macro4x_wing_swift"),TEXT("swift_blade"),TEXT("knife_mark_wing"),15.2f,TEXT("4x macro Wing+Swift"));
    CaptureMacro4x(TEXT("08_ue5_macro4x_knot_folded"),TEXT("folded_balanced_blade"),TEXT("knife_mark_knot"),16.0f,TEXT("4x macro Knot+FoldedBalanced"));
    CaptureMacro4x(TEXT("09_ue5_macro4x_peaks_heavy"),TEXT("heavy_back_blade"),TEXT("knife_mark_peaks"),16.2f,TEXT("4x macro Peaks+HeavyBack"));

    auto Summary=MakeShared<FJsonObject>();
    Summary->SetBoolField(TEXT("complete"),true);
    Summary->SetStringField(TEXT("output_dir"),OutDir);
    Summary->SetObjectField(TEXT("shots"),ShotsJson);
    FString OutJson;
    FJsonSerializer::Serialize(Summary,TJsonWriterFactory<>::Create(&OutJson));
    FFileHelper::SaveStringToFile(OutJson,*(OutDir/TEXT("review_summary.json")));
    return 0;
#endif
}
