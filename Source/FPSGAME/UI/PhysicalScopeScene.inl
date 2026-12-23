// Included by LPVOScopeWidget.cpp. One owner-local capture for guns and Peakwatch.
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Weapons/PhysicalScopeView.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/StaticMesh.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/LocalPlayer.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "SceneView.h"
#include "UObject/StrongObjectPtr.h"

namespace PhysicalScopeScene
{
// Registered only while the view actually replaces slots. Lookup follows the mesh
// across unpossess/rejoin until its original surfaces have been restored.
static TArray<const FPhysicalScopeScene*> BoundScenes;
static TAutoConsoleVariable<int32> Resolution(TEXT("fps.Scope.CaptureResolution"),640,
    TEXT("Owner-local ADS capture resolution ceiling, 256..1536 (default 640). Peakwatch allows +128 (up to 1024) for its larger aperture."));
static TAutoConsoleVariable<float> ResolutionScale(TEXT("fps.Scope.ResolutionScale"),1.0f,
    TEXT("Scale applied to the projected ocular pixel diameter (0.40..1.50, default 1.0, automatically aligned with r.ScreenPercentage)."));
static TAutoConsoleVariable<int32> Shadows(TEXT("fps.Scope.Shadows"),1,
    TEXT("1 = render dynamic shadows inside physical scope PiP capture (default), 0 = disable PiP dynamic shadows for maximum FPS."));
static TAutoConsoleVariable<int32> GlobalIllumination(TEXT("fps.Scope.GI"),1,
    TEXT("1 = lean software Lumen GI & reflections inside optical PiP capture so dark/shadowed areas match the main camera (default), 0 = disable PiP GI for maximum FPS. Thermal always skips GI."));
static TAutoConsoleVariable<float> LODDistanceFactor(TEXT("fps.Scope.LODDistanceFactor"),1.0f,
    TEXT("LOD distance multiplier inside physical scope capture (default 1.0 = matches main camera; avoid >1.5 because UE scales light screen-size culling by LODDistanceFactor^2)."));
static TAutoConsoleVariable<float> MaxViewDistanceCm(TEXT("fps.Scope.MaxViewDistanceCm"),0.f,
    TEXT("Optional primitive draw-distance override (cm) inside physical scope capture. <= 0 keeps world view distance intact."));
static TAutoConsoleVariable<int32> UpdateInterval(TEXT("fps.Scope.UpdateInterval"),1,
    TEXT("Capture every Nth tick while settled in physical scope ADS (1..3, default 1 = every frame)."));
static const FSoftObjectPath LensPath(TEXT("/Game/Weapons/SharedPhysicalOptics20261030/M_PhysicalScopeLens.M_PhysicalScopeLens"));
static const FSoftObjectPath PeakwatchLensPath(TEXT("/Game/Weapons/SharedPhysicalOptics20261030/M_PeakwatchVariableLens.M_PeakwatchVariableLens"));
static const FSoftObjectPath HidePath(TEXT("/Game/Weapons/SharedPhysicalOptics20261030/M_PhysicalScopeHideReticle.M_PhysicalScopeHideReticle"));
static UObject* MeshAsset(const UMeshComponent* Mesh)
{
    if(auto* Static=Cast<UStaticMeshComponent>(Mesh))return Static->GetStaticMesh();
    if(auto* Skin=Cast<USkeletalMeshComponent>(Mesh))return Skin->GetSkeletalMeshAsset();
    return nullptr;
}
}

struct FPhysicalScopeScene
{
    TWeakObjectPtr<APlayerController> Controller;
    TWeakObjectPtr<AFPSGAMECharacter> CapturedPawn;
    TWeakObjectPtr<AFPSGAMECharacter> CachedBodyPawn;
    TWeakObjectPtr<UFPSPlayerBodyComponent> CachedBody;
    TWeakObjectPtr<UMeshComponent> BoundOptic;
    TWeakObjectPtr<UObject> BoundAsset;
    TWeakObjectPtr<UMaterialInterface> BoundThermalMaterial;
    TStrongObjectPtr<UMaterialInterface> OriginalGlass,OriginalReticle,HiddenReticle;
    TStrongObjectPtr<UMaterialInstanceDynamic> DefaultLens,PeakwatchLens;
    UMaterialInstanceDynamic* Lens=nullptr;
    TStrongObjectPtr<USceneCaptureComponent2D> Capture;
    TStrongObjectPtr<UTextureRenderTarget2D> Target;
    TSharedPtr<FStreamableHandle> MaterialLoad;
    FDelegateHandle UpdateHandle;
    int32 GlassSlot=INDEX_NONE,ReticleSlot=INDEX_NONE;
    uint32 CaptureFrameCounter=0;
    float LastCapturePower=0.f;
    bool bLoadFinished=false,bWasActive=false,bThermalBlendableBound=false;
    int8 AppliedLightingMode=-1;

    explicit FPhysicalScopeScene(APlayerController* PC):Controller(PC)
    {
        MaterialLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(
            TArray<FSoftObjectPath>{PhysicalScopeScene::LensPath,PhysicalScopeScene::PeakwatchLensPath,PhysicalScopeScene::HidePath});
        UpdateHandle=FWorldDelegates::OnWorldPostActorTick.AddRaw(this,&FPhysicalScopeScene::Update);
    }
    ~FPhysicalScopeScene()
    {
        FWorldDelegates::OnWorldPostActorTick.Remove(UpdateHandle);Release();
        if(MaterialLoad.IsValid())MaterialLoad->CancelHandle();
    }
    void RestoreGlass()
    {
        if(auto* Pawn=CapturedPawn.Get())
            Pawn->SyncPhysicalScopeBezelAperture(FVector2D(0.5,0.5),FVector2D::ZeroVector,0.f,false);
        if(auto* Optic=BoundOptic.Get();Optic&&PhysicalScopeScene::MeshAsset(Optic)==BoundAsset.Get())
        {
            if(GlassSlot!=INDEX_NONE&&Optic->GetMaterial(GlassSlot)==Lens)Optic->SetMaterial(GlassSlot,OriginalGlass.Get());
            if(ReticleSlot!=INDEX_NONE&&Optic->GetMaterial(ReticleSlot)==HiddenReticle.Get())Optic->SetMaterial(ReticleSlot,OriginalReticle.Get());
        }
        if(GlassSlot!=INDEX_NONE)PhysicalScopeScene::BoundScenes.RemoveSingleSwap(this);
        BoundOptic.Reset();BoundAsset.Reset();OriginalGlass.Reset();OriginalReticle.Reset();
        GlassSlot=ReticleSlot=INDEX_NONE;bWasActive=false;LastCapturePower=0.f;
    }
    void Release()
    {
        RestoreGlass();
        if(Capture.IsValid())Capture->DestroyComponent();
        if(DefaultLens.IsValid())DefaultLens->SetTextureParameterValue(TEXT("ScopeScene"),nullptr);
        if(PeakwatchLens.IsValid())PeakwatchLens->SetTextureParameterValue(TEXT("ScopeScene"),nullptr);
        Lens=nullptr;
        Capture.Reset();Target.Reset();CapturedPawn.Reset();
        CachedBodyPawn.Reset();CachedBody.Reset();
        BoundThermalMaterial.Reset();bThermalBlendableBound=false;AppliedLightingMode=-1;
    }
    void Update(UWorld* World,ELevelTick TickType,float Delta)
    {
        auto* PC=Controller.Get();if(!PC||PC->GetWorld()!=World)return;
        if(!bLoadFinished&&MaterialLoad.IsValid()&&MaterialLoad->HasLoadCompleted())
        {
            bLoadFinished=true;
            if(auto* Source=Cast<UMaterialInterface>(PhysicalScopeScene::LensPath.ResolveObject()))
                DefaultLens.Reset(UMaterialInstanceDynamic::Create(Source,GetTransientPackage()));
            if(auto* Source=Cast<UMaterialInterface>(PhysicalScopeScene::PeakwatchLensPath.ResolveObject()))
                PeakwatchLens.Reset(UMaterialInstanceDynamic::Create(Source,GetTransientPackage()));
            HiddenReticle.Reset(Cast<UMaterialInterface>(PhysicalScopeScene::HidePath.ResolveObject()));
            if(!DefaultLens.IsValid()||!PeakwatchLens.IsValid()||!HiddenReticle.IsValid())UE_LOG(LogTemp,Error,TEXT("Physical scope materials could not be loaded"));
        }
        auto* Pawn=Cast<AFPSGAMECharacter>(PC->GetPawn());
        if(!Pawn||!PC->IsLocalController()||AFPSGAMECharacter::IsScopePerformanceMode())
        {if(Capture.IsValid()||BoundOptic.IsValid())Release();return;}
        if(Capture.IsValid()&&CapturedPawn.Get()!=Pawn)Release();
        // Pool Capture & Target across weapon switches on the same pawn so re-equipping
        // a scoped weapon does not destroy/recreate the RT and flush the render thread.
        if(!Pawn->UsesPhysicalScope())
        {RestoreGlass();return;}
        if(CachedBodyPawn.Get()!=Pawn)
        {
            CachedBodyPawn=Pawn;
            CachedBody=Pawn->FindComponentByClass<UFPSPlayerBodyComponent>();
        }
        const auto* Body=CachedBody.Get();
        const float Alpha=Pawn->GetScopePresentationAlpha();
        auto* Camera=Pawn->FirstPersonCamera.Get();FPhysicalScopeView Optic;
        if(!Camera||!HiddenReticle.IsValid()||PC->bShowMouseCursor||PC->GetViewTarget()!=Pawn
            ||Pawn->IsAmmoWheelOpen()||(Body&&Body->IsThirdPersonViewEnabled())||Alpha<=.001f
            ||!Pawn->GetPhysicalScopeView(Optic))
        {RestoreGlass();return;}
        const bool Peakwatch=Optic.Style==EPhysicalScopeStyle::Peakwatch;
        auto* SelectedLens=Peakwatch?PeakwatchLens.Get():DefaultLens.Get();
        if(SelectedLens!=Lens){RestoreGlass();Lens=SelectedLens;}
        if(!Lens)return;
        const bool Thermal=Optic.Style==EPhysicalScopeStyle::Thermal;
        auto* ThermalMaterial=Thermal?Pawn->GetPhysicalThermalMaterial():nullptr;
        if(Thermal&&!ThermalMaterial){RestoreGlass();return;}
        auto* Local=PC->GetLocalPlayer();FSceneViewProjectionData Projection;
        if(!Local||!Local->ViewportClient||!Local->ViewportClient->Viewport
            ||!Local->GetProjectionData(Local->ViewportClient->Viewport,Projection))
        {RestoreGlass();return;}
        const FIntRect View=Projection.GetConstrainedViewRect();
        const float MainFocal=float(Projection.ProjectionMatrix.M[0][0])*View.Width()*.5f;
        if(View.Width()<=0||View.Height()<=0||MainFocal<=0.f){RestoreGlass();return;}
        const FMatrix VP=Projection.ComputeViewProjectionMatrix();
        const FVector2D ScreenCenter(View.Min.X+View.Width()*.5,View.Min.Y+View.Height()*.5);
        // First-person geometry can use its own projection. Account for that
        // without changing its pose, scale, near-plane or camera settings.
        const auto* CameraManager=PC->PlayerCameraManager.Get();
        const FMinimalViewInfo* POV=CameraManager?&CameraManager->GetCameraCacheView():nullptr;
        const double FPCorrection=POV&&POV->bUseFirstPersonParameters&&Optic.Mesh->FirstPersonPrimitiveType==EFirstPersonPrimitiveType::FirstPerson
            ?POV->CalculateFirstPersonFOVCorrectionFactor():1.;
        // Upgraded 72-segment PSO ocular eyecup has a smooth rolled velvet matte rubber lip
        // (outer R=2.153 cm, inner R=1.975 cm / Ø39.5 mm, peak at -3.822 cm) with a wide-bore
        // recessed retaining groove (R=2.045 cm) behind the lip. Seat the 72-segment rear glass
        // 1.32 mm inside the rolled mouth (-3.69 cm) and expand to R=1.997 cm (PSORadialScale=1.280)
        // so its rim tucks light-tight behind the 1.78 mm circular rubber lip with >2.7 mm open
        // clearance behind every pixel (DepthFade=1.000 everywhere, zero facets, zero poke-out!).
        const bool PaintedEyepiece=Optic.Style==EPhysicalScopeStyle::PSO||Optic.Style==EPhysicalScopeStyle::SVDFactory;
        const float PSORadialScale=PaintedEyepiece?1.280f:1.f;
        const FVector2D VisibleRadius=Optic.Radius*(PaintedEyepiece?1.266f:1.f);
        const FVector GlassOffset=PaintedEyepiece?-Optic.Forward*(3.69*Optic.Radius.X/1.56):FVector::ZeroVector;
        double Radius=16.;
        for(int X:{-1,1})for(int Y:{-1,1})
        {
            FVector2D Pixel;
            const FVector Edge=Optic.Center+GlassOffset+(Optic.Right*(X*VisibleRadius.X)+Optic.Up*(Y*VisibleRadius.Y))*Optic.CaptureRadiusScale;
            if(!FSceneView::ProjectWorldToScreen(Edge,View,VP,Pixel)){RestoreGlass();return;}
            const FVector2D Offset=(Pixel-ScreenCenter)*FPCorrection;
            Radius=FMath::Max(Radius,FMath::Max(FMath::Abs(Offset.X),FMath::Abs(Offset.Y)));
        }
        // Project exact optical glass center and inner glass-to-bezel radius (before RT safety padding
        // and without LPVO housing CaptureRadiusScale inflation) so M_ScopePeripheralOptics softens
        // ONLY the 3D metal bezel ring & outer peripheral field with zero interior reticle blur.
        {
            const FVector GlassCenter=Optic.Center+GlassOffset;
            FVector2D CenterPx,PxR,PxU;
            bool bApValid=!Peakwatch
                && FSceneView::ProjectWorldToScreen(GlassCenter,View,VP,CenterPx)
                && FSceneView::ProjectWorldToScreen(GlassCenter+Optic.Right*VisibleRadius.X,View,VP,PxR)
                && FSceneView::ProjectWorldToScreen(GlassCenter+Optic.Up*VisibleRadius.Y,View,VP,PxU);
            if(bApValid)
            {
                const FVector2D CenteredPx=ScreenCenter+(CenterPx-ScreenCenter)*FPCorrection;
                const double RadXPx=FMath::Max(8.0,((PxR-CenterPx)*FPCorrection).Size());
                const double RadYPx=FMath::Max(8.0,((PxU-CenterPx)*FPCorrection).Size());
                const FVector2D CenterUV((CenteredPx.X-View.Min.X)/FMath::Max(1,View.Width()),
                                         (CenteredPx.Y-View.Min.Y)/FMath::Max(1,View.Height()));
                const FVector2D RadiusUV(RadXPx/FMath::Max(1,View.Width()),
                                         RadYPx/FMath::Max(1,View.Height()));
                Pawn->SyncPhysicalScopeBezelAperture(CenterUV,RadiusUV,Alpha,true);
            }
            else
            {
                Pawn->SyncPhysicalScopeBezelAperture(FVector2D(0.5,0.5),FVector2D::ZeroVector,0.f,false);
            }
        }
        Radius*=1.08;
        const float DisplayPower=Pawn->GetPhysicalScopeMagnification();
        // Magnification changes the captured scene. The etching is on the glass.
        const float TanHalfFOV=float(Radius)/(MainFocal*DisplayPower);
        if(BoundOptic.Get()!=Optic.Mesh||BoundAsset.Get()!=PhysicalScopeScene::MeshAsset(Optic.Mesh)
            ||GlassSlot!=Optic.Glass||ReticleSlot!=Optic.OriginalReticle||Optic.Mesh->GetMaterial(Optic.Glass)!=Lens
            ||(ReticleSlot!=INDEX_NONE&&Optic.Mesh->GetMaterial(ReticleSlot)!=HiddenReticle.Get()))
        {
            RestoreGlass();BoundOptic=Optic.Mesh;BoundAsset=PhysicalScopeScene::MeshAsset(Optic.Mesh);
            GlassSlot=Optic.Glass;ReticleSlot=Optic.OriginalReticle;
            PhysicalScopeScene::BoundScenes.Add(this);
            OriginalGlass.Reset(Optic.Mesh->GetMaterial(GlassSlot));
            if(ReticleSlot!=INDEX_NONE)OriginalReticle.Reset(Optic.Mesh->GetMaterial(ReticleSlot));
        }
        // Size the capture to each optic's settled screen aperture and active render scale
        // (stable across sway/ADS/zoom so ResizeTarget never thrashes while aiming).
        static const auto* ScreenPctCVar=IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage"));
        const float MainScreenPct=ScreenPctCVar?FMath::Clamp(ScreenPctCVar->GetFloat()*.01f,.70f,1.f):1.f;
        const float ResScale=FMath::Clamp(PhysicalScopeScene::ResolutionScale.GetValueOnGameThread(),.40f,1.50f);
        const float ApertureFrac=Peakwatch?.80f
            :Optic.Style==EPhysicalScopeStyle::M24?.68f
            :Optic.Style==EPhysicalScopeStyle::Thermal?.62f
            :PaintedEyepiece?.58f
            :(Optic.Style==EPhysicalScopeStyle::LPVO||Optic.Style==EPhysicalScopeStyle::KV
                ||Optic.Style==EPhysicalScopeStyle::SVChKV)?.54f
            :.48f;
        const int32 BaseSize=FMath::Clamp(PhysicalScopeScene::Resolution.GetValueOnGameThread(),256,1536);
        const int32 MaxSize=Peakwatch?FMath::Min(1024,BaseSize+128):BaseSize;
        const int32 MinSize=ResScale<.70f?256:384;
        const int32 ShortSide=FMath::Min(View.Width(),View.Height());
        const int32 DesiredPx=FMath::RoundToInt(float(ShortSide)*ApertureFrac*MainScreenPct*ResScale);
        const int32 ViewBudget=64*FMath::DivideAndRoundUp(FMath::Max(64,DesiredPx),64);
        const int32 Size=FMath::Clamp(ViewBudget,MinSize,FMath::Max(MinSize,MaxSize));
        if(!Capture.IsValid())
        {
            Target.Reset(NewObject<UTextureRenderTarget2D>(GetTransientPackage(),NAME_None,RF_Transient));
            Target->ClearColor=FLinearColor::Black;
            Target->bAutoGenerateMips=false;Target->AddressX=TA_Clamp;Target->AddressY=TA_Clamp;
            // Keep full FP16 (PF_FloatRGBA, 10-bit mantissa per channel) so un-pre-exposed
            // SCS_SceneColorHDRNoAlpha dark shadow values survive main-camera AutoExposure/LocalExposure
            // without R11G11B10_FLOAT dark-end quantization/crushing. InitCustomFormat stays async.
            Target->InitCustomFormat(Size,Size,PF_FloatRGBA,true);
            Capture.Reset(NewObject<USceneCaptureComponent2D>(Pawn,NAME_None,RF_Transient));
            Capture->bCaptureEveryFrame=false;Capture->bCaptureOnMovement=false;
            Capture->bAlwaysPersistRenderingState=true;Capture->TextureTarget=Target.Get();
            Capture->bMainViewFamily=true;Capture->bInheritMainViewCameraPostProcessSettings=true;
            Capture->bMainViewCamera=false;Capture->bMainViewResolution=false;
            // Keep HWRT disabled on the secondary view so Scope Lumen uses lightweight software SDF
            // tracing without building a second HWRT TLAS.
            Capture->bUseRayTracingIfEnabled=false;
            // Trim pure post-process & non-essential secondary passes while preserving lighting parity
            // (Lumen GI/reflections, VolumetricFog, IES light profiles, LightFunctions, AO).
            Capture->ShowFlags.SetDistanceFieldAO(false);
            Capture->ShowFlags.SetScreenSpaceReflections(false);
            Capture->ShowFlags.SetContactShadows(false);
            Capture->ShowFlags.SetHeterogeneousVolumes(false);
            Capture->ShowFlags.SetCloud(false);
            Capture->ShowFlags.SetHair(false);
            Capture->ShowFlags.SetVolumetricLightmap(false);
            Capture->ShowFlags.SetSubsurfaceScattering(false);
            Capture->ShowFlags.SetRayTracedDistanceFieldShadows(false);
            Capture->ShowFlags.SetCapsuleShadows(false);
            Capture->ShowFlags.SetMotionBlur(false);
            Capture->ShowFlags.SetDepthOfField(false);
            Capture->ShowFlags.SetScreenPercentage(false);
            Capture->ShowFlags.SetTemporalAA(false);
            Capture->ShowFlags.SetAntiAliasing(false);
            Capture->ShowFlags.SetLocalExposure(false);
            Capture->ShowFlags.SetLensFlares(false);
            Capture->ShowFlags.SetBloom(false);
            Capture->ShowFlags.SetEyeAdaptation(false);
            Capture->PostProcessSettings=FPostProcessSettings();
            Capture->PostProcessBlendWeight=1.f;
            bThermalBlendableBound=false;BoundThermalMaterial.Reset();AppliedLightingMode=-1;
            Capture->HiddenActors.Add(Pawn);Capture->RegisterComponentWithWorld(World);CapturedPawn=Pawn;
        }
        if(Target->SizeX!=Size){Target->ResizeTarget(Size,Size);bWasActive=false;}
        if(!bWasActive)Lens->SetTextureParameterValue(TEXT("ScopeScene"),Target.Get());
        // Mode 2 = Optical + Lean Software Lumen GI/Reflections (matches dark/shadowed main view);
        // Mode 1 = Optical without GI (fps.Scope.GI=0); Mode 0 = Thermal (BaseColor/Normal/Depth, skips GI/Fog).
        const bool bWantScopeGI=!Thermal&&(PhysicalScopeScene::GlobalIllumination.GetValueOnGameThread()!=0);
        const int8 DesiredLightingMode=Thermal?0:(bWantScopeGI?2:1);
        if(DesiredLightingMode!=AppliedLightingMode)
        {
            AppliedLightingMode=DesiredLightingMode;
            Capture->bInheritMainViewCameraPostProcessSettings=!Thermal;
            Capture->ShowFlags.SetLumenGlobalIllumination(bWantScopeGI);
            Capture->ShowFlags.SetLumenReflections(bWantScopeGI);
            Capture->ShowFlags.SetVolumetricFog(!Thermal);
            Capture->ShowFlags.SetAmbientOcclusion(!Thermal);
            Capture->ShowFlags.SetTexturedLightProfiles(!Thermal);
            Capture->ShowFlags.SetLightFunctions(!Thermal);
            FPostProcessSettings& PP=Capture->PostProcessSettings;
            PP.bOverride_DynamicGlobalIlluminationMethod=true;
            PP.DynamicGlobalIlluminationMethod=bWantScopeGI?EDynamicGlobalIlluminationMethod::Lumen:EDynamicGlobalIlluminationMethod::None;
            PP.bOverride_ReflectionMethod=true;
            PP.ReflectionMethod=bWantScopeGI?EReflectionMethod::Lumen:EReflectionMethod::None;
            PP.bOverride_LumenSurfaceCacheResolution=bWantScopeGI;
            PP.LumenSurfaceCacheResolution=0.5f;
            PP.bOverride_LumenSceneLightingQuality=bWantScopeGI;
            PP.LumenSceneLightingQuality=0.25f;
            PP.bOverride_LumenSceneDetail=bWantScopeGI;
            PP.LumenSceneDetail=0.5f;
            PP.bOverride_LumenSceneViewDistance=bWantScopeGI;
            PP.LumenSceneViewDistance=12000.f;
            PP.bOverride_LumenFinalGatherQuality=bWantScopeGI;
            PP.LumenFinalGatherQuality=0.5f;
            PP.bOverride_LumenFinalGatherScreenTraces=bWantScopeGI;
            PP.LumenFinalGatherScreenTraces=1;
            PP.bOverride_LumenMaxTraceDistance=bWantScopeGI;
            PP.LumenMaxTraceDistance=8000.f;
            PP.bOverride_LumenReflectionQuality=bWantScopeGI;
            PP.LumenReflectionQuality=0.25f;
            PP.bOverride_LumenReflectionsScreenTraces=bWantScopeGI;
            PP.LumenReflectionsScreenTraces=1;
            PP.bOverride_LumenFrontLayerTranslucencyReflections=bWantScopeGI;
            PP.LumenFrontLayerTranslucencyReflections=0;
            PP.bOverride_LumenMaxRoughnessToTraceReflections=bWantScopeGI;
            PP.LumenMaxRoughnessToTraceReflections=0.35f;
            PP.bOverride_LumenMaxReflectionBounces=bWantScopeGI;
            PP.LumenMaxReflectionBounces=1;
            PP.bOverride_LumenMaxRefractionBounces=bWantScopeGI;
            PP.LumenMaxRefractionBounces=0;
            PP.bOverride_MotionBlurAmount=true;
            PP.MotionBlurAmount=0.f;
            PP.bOverride_BloomIntensity=true;
            PP.BloomIntensity=0.f;
            PP.bOverride_AmbientOcclusionIntensity=!bWantScopeGI;
            PP.AmbientOcclusionIntensity=0.f;
        }
        Capture->ShowFlags.SetDynamicShadows(PhysicalScopeScene::Shadows.GetValueOnGameThread()!=0);
        // Default 1.0 matches the main camera so UE's LODDistanceFactor^2 light screen-size culling
        // never extinguishes torches/lamps/interior lights inside high-magnification scopes.
        const float OverrideLOD=PhysicalScopeScene::LODDistanceFactor.GetValueOnGameThread();
        Capture->LODDistanceFactor=OverrideLOD>0.f?FMath::Clamp(OverrideLOD,.5f,4.f):1.f;
        Capture->MaxViewDistanceOverride=FMath::Max(0.f,PhysicalScopeScene::MaxViewDistanceCm.GetValueOnGameThread());
        // Ordinary optics stay scene-linear. The thermal pass runs only in this
        // capture, whose final HDR output also remains linear for the mesh lens.
        Capture->CaptureSource=Thermal?SCS_FinalColorHDR:SCS_SceneColorHDRNoAlpha;
        Capture->FOVAngle=FMath::RadiansToDegrees(2.f*FMath::Atan(TanHalfFOV));
        // Use the same view (including camera modifiers) as the glass projection.
        const FMatrix ViewToWorld=Projection.ViewRotationMatrix.GetTransposed();
        const FRotator Rotation=FRotationMatrix::MakeFromXZ(ViewToWorld.TransformVector(FVector::UpVector),
            ViewToWorld.TransformVector(FVector::RightVector)).Rotator();
        Capture->SetWorldLocationAndRotation(Projection.ViewOrigin,Rotation);
        if(Thermal!=bThermalBlendableBound||(Thermal&&BoundThermalMaterial.Get()!=ThermalMaterial))
        {
            Capture->PostProcessSettings.WeightedBlendables.Array.Reset();
            if(Thermal&&ThermalMaterial)Capture->PostProcessSettings.AddBlendable(ThermalMaterial,1.f);
            bThermalBlendableBound=Thermal;
            BoundThermalMaterial=Thermal?ThermalMaterial:nullptr;
        }
        const int32 Interval=FMath::Clamp(PhysicalScopeScene::UpdateInterval.GetValueOnGameThread(),1,3);
        const bool bZoomChanged=!FMath::IsNearlyEqual(LastCapturePower,DisplayPower,.01f);
        const bool bShouldCapture=!bWasActive||bZoomChanged||Interval<=1||(CaptureFrameCounter%uint32(Interval))==0;
        ++CaptureFrameCounter;
        if(bShouldCapture)
        {
            LastCapturePower=DisplayPower;
            Capture->bCameraCutThisFrame=!bWasActive;
            Capture->CaptureSceneDeferred();
        }
        // Store the capture FOV alongside its screen scale for the coverage readback.
        Lens->SetVectorParameterValue(TEXT("ScreenToLens"),FLinearColor(View.Width()/(2.f*Radius),View.Height()/(2.f*Radius),TanHalfFOV,0));
        // The animated mesh supplies each fragment's local position, including during
        // the M24 bolt cycle. These two planes express it in rear-glass radii.
        const FTransform& Mount=Optic.Mesh->GetComponentTransform();
        const FVector LocalCenter=Mount.InverseTransformPosition(Optic.Center);
        const double GlassRadius=FMath::Max(UE_SMALL_NUMBER,FMath::Min(Optic.Radius.X,Optic.Radius.Y));
        const auto EtchPlane=[&](const FVector& Axis)
        {
            const FVector Coeff=Mount.InverseTransformVectorNoScale(Axis)*Mount.GetScale3D()/GlassRadius;
            return FLinearColor(Coeff.X,Coeff.Y,Coeff.Z,-FVector::DotProduct(LocalCenter,Coeff));
        };
        Lens->SetVectorParameterValue(TEXT("ReticlePlaneU"),EtchPlane(Optic.Right));
        Lens->SetVectorParameterValue(TEXT("ReticlePlaneV"),EtchPlane(-Optic.Up));
        Lens->SetVectorParameterValue(TEXT("LensCenter"),FLinearColor(Optic.Center.X,Optic.Center.Y,Optic.Center.Z));
        Lens->SetVectorParameterValue(TEXT("LensForward"),FLinearColor(Optic.Forward.X,Optic.Forward.Y,Optic.Forward.Z));
        if(!Peakwatch)
            Lens->SetVectorParameterValue(TEXT("EyepieceOffset"),FLinearColor(GlassOffset.X,GlassOffset.Y,GlassOffset.Z,PaintedEyepiece?(PSORadialScale-1.f):0.f));
        Lens->SetScalarParameterValue(TEXT("RearDepth"),Optic.RearDepth);
        Lens->SetScalarParameterValue(TEXT("ReticleStyle"),static_cast<float>(Optic.Style));
        Lens->SetVectorParameterValue(TEXT("BowDrawState"),Optic.BowDrawState);
        Lens->SetScalarParameterValue(TEXT("BowRelease"),Optic.BowRelease);
        if(!Peakwatch)
            Lens->SetVectorParameterValue(TEXT("EyeboxDynamics"),Pawn->GetScopeEyeboxDynamics());
        // Alpha also gates binding. Once the bow glass is in view, a translucent
        // crossfade would show the unmagnified world through its magnified image.
        Lens->SetScalarParameterValue(TEXT("LensBlend"),Peakwatch?1.f:Alpha);
        if(Optic.Mesh->GetMaterial(GlassSlot)!=Lens)Optic.Mesh->SetMaterial(GlassSlot,Lens);
        if(ReticleSlot!=INDEX_NONE&&Optic.Mesh->GetMaterial(ReticleSlot)!=HiddenReticle.Get())Optic.Mesh->SetMaterial(ReticleSlot,HiddenReticle.Get());
        bWasActive=true;
    }
};

UMaterialInterface* PhysicalScopeMaterials::ForWorldEquipment(const UMeshComponent* Mesh,int32 Slot,UMaterialInterface* Current)
{
    for(const auto* Scene:PhysicalScopeScene::BoundScenes)
    {
        if(Scene->BoundOptic.Get()!=Mesh||PhysicalScopeScene::MeshAsset(Mesh)!=Scene->BoundAsset.Get())continue;
        if(Slot==Scene->GlassSlot&&Current==Scene->Lens)return Scene->OriginalGlass.Get();
        if(Slot==Scene->ReticleSlot&&Current==Scene->HiddenReticle.Get())return Scene->OriginalReticle.Get();
    }
    return Current;
}
