#include "FPSHelmetVisorWidget.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Movement/FPSFurnitureRestComponent.h"
#include "../Weapons/PhysicalScopeView.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/MeshComponent.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Rendering/DrawElements.h"
#include "SceneView.h"

namespace
{
TAutoConsoleVariable<float> CVarHelmetInteriorBrightness(TEXT("fps.Helmet.InteriorBrightness"),.38f,
    TEXT("Legacy texture helmet interior linear tint, 0..1. Does not dim the eye opening."),ECVF_Default);
TAutoConsoleVariable<float> CVarHelmetMotion(TEXT("fps.Helmet.Motion"),1.f,
    TEXT("Helmet interior response to the rendered camera feedback, 0..1."),ECVF_Default);
TAutoConsoleVariable<float> CVarHelmetOpacity(TEXT("fps.Helmet.Opacity"),1.f,
    TEXT("Overall first-person closed-helmet visor opacity multiplier, 0..1 (0 disables)."),ECVF_Default);
TAutoConsoleVariable<float> CVarHelmetScopeFade(TEXT("fps.Helmet.ScopeFade"),0.f,
    TEXT("Fade-out strength while aiming through high-magnification scopes (0 = keep solid helmet with live ocular cutout, 1 = full fade-out)."),ECVF_Default);
TAutoConsoleVariable<float> CVarHelmetScopeCutout(TEXT("fps.Helmet.ScopeCutout"),1.f,
    TEXT("Live pixel-accurate ocular-tube cutout when aiming through high-magnification scopes (1 = enabled, 0 = raw slit)."),ECVF_Default);
TAutoConsoleVariable<float> CVarHelmetAdsFade(TEXT("fps.Helmet.AdsFade"),.25f,
    TEXT("Subtle fade-out strength during ordinary gun/bow ADS (iron/holo/unscoped bow), 0..1."),ECVF_Default);
TAutoConsoleVariable<float> CVarHelmetVents(TEXT("fps.Helmet.Vents"),1.f,
    TEXT("Lower faceplate breathing-vent hint multiplier, 0..1 (0 hides vents)."),ECVF_Default);

bool ComputeLiveScopeRelief(const APlayerController* PC,const AFPSGAMECharacter* Character,
    float Aspect,FVector2D& OutCenterUV,FVector2D& OutRadiiVH)
{
    if(!PC||!Character)return false;
    FPhysicalScopeView Optic;
    if(Character->GetPhysicalScopeView(Optic)&&Optic.Mesh)
    {
        auto* Local=PC->GetLocalPlayer();
        FSceneViewProjectionData Projection;
        if(Local&&Local->ViewportClient&&Local->ViewportClient->Viewport&&
           Local->GetProjectionData(Local->ViewportClient->Viewport,Projection))
        {
            const FIntRect ViewRect=Projection.GetConstrainedViewRect();
            if(ViewRect.Width()>0&&ViewRect.Height()>0)
            {
                const FMatrix VP=Projection.ComputeViewProjectionMatrix();
                const FVector2D ScreenCenter(ViewRect.Min.X+ViewRect.Width()*.5,ViewRect.Min.Y+ViewRect.Height()*.5);
                const auto* CameraManager=PC->PlayerCameraManager.Get();
                const FMinimalViewInfo* POV=CameraManager?&CameraManager->GetCameraCacheView():nullptr;
                const double FPCorrection=POV&&POV->bUseFirstPersonParameters&&
                    Optic.Mesh->FirstPersonPrimitiveType==EFirstPersonPrimitiveType::FirstPerson
                    ?POV->CalculateFirstPersonFOVCorrectionFactor():1.;
                const bool bPaintedEyepiece=Optic.Style==EPhysicalScopeStyle::PSO||Optic.Style==EPhysicalScopeStyle::SVDFactory;
                const float PSORadialScale=bPaintedEyepiece?1.266f:1.f;
                const FVector2D VisibleRadius=Optic.Radius*PSORadialScale;
                const FVector GlassOffset=bPaintedEyepiece?-Optic.Forward*(3.69*Optic.Radius.X/1.56):FVector::ZeroVector;
                const FVector CenterWorld=Optic.Center+GlassOffset;

                auto ProjectUV=[&](const FVector& WorldPt,FVector2D& UV) -> bool
                {
                    FVector2D Pixel;
                    if(!FSceneView::ProjectWorldToScreen(WorldPt,ViewRect,VP,Pixel))return false;
                    const FVector2D Corrected=ScreenCenter+(Pixel-ScreenCenter)*FPCorrection;
                    UV.X=(Corrected.X-ViewRect.Min.X)/double(ViewRect.Width());
                    UV.Y=(Corrected.Y-ViewRect.Min.Y)/double(ViewRect.Height());
                    return true;
                };

                FVector2D CenterUV,RightUV,UpUV;
                if(ProjectUV(CenterWorld,CenterUV)&&
                   ProjectUV(CenterWorld+Optic.Right*VisibleRadius.X,RightUV)&&
                   ProjectUV(CenterWorld+Optic.Up*VisibleRadius.Y,UpUV))
                {
                    const float Rx=float(FVector2D((RightUV.X-CenterUV.X)*Aspect,RightUV.Y-CenterUV.Y).Size());
                    const float Ry=float(FVector2D((UpUV.X-CenterUV.X)*Aspect,UpUV.Y-CenterUV.Y).Size());
                    // Seat relief across the dark metal scope bezel (+0.010 cushion):
                    // 100% clear glass & reticle + silky S-curve optical defocus transition!
                    OutCenterUV=FVector2D(FMath::Clamp(CenterUV.X,.15,.85),FMath::Clamp(CenterUV.Y,.15,.85));
                    OutRadiiVH=FVector2D(FMath::Clamp(Rx+.010f,.06f,.52f),FMath::Clamp(Ry+.010f,.06f,.48f));
                    return true;
                }
            }
        }
    }
    // Single-camera performance mode (fps.Scope.Mode 1) or fallback: centered relief sized to optic family.
    const float ApertureFrac=Character->HasBowScope()?.80f
        :Character->IsM24Weapon()?.68f
        :Character->HasThermalScope()?.54f
        :Character->HasPSO1Scope()?.58f
        :.54f;
    const float R=ApertureFrac*.46f;
    OutCenterUV=FVector2D(.5,.5);
    OutRadiiVH=FVector2D(R,R);
    return true;
}
}

void UFPSHelmetVisorWidget::Configure(UFPSPlayerBodyComponent* Body,UObject* Surface)
{
    Source=Body;
    Camera=Body->GetOwner()->FindComponentByClass<UCameraComponent>();
    bMotionInitialized=false;
    Motion=MotionVelocity=FVector::ZeroVector;
    TurnVelocity=FVector2D::ZeroVector;
    bMaskParametersInitialized=false;
    LastScopeCenter=FVector(-1.,-1.,-1.);
    LastScopeRadii=FVector2D(-1.,-1.);
    LastMaskOpacity=LastMaskExpand=LastMaskVentScale=-1.f;
    BaseVentStrength=0.f;
    bHasVentStrengthParam=false;
    if(auto* Material=Cast<UMaterialInterface>(Surface))
    {
        bHasVentStrengthParam=Material->GetScalarParameterValue(FMaterialParameterInfo(TEXT("VentStrength")),BaseVentStrength);
        Visor.SetResourceObject(UMaterialInstanceDynamic::Create(Material,this));
    }
    else
        Visor.SetResourceObject(Surface);
    Visor.DrawAs=ESlateBrushDrawType::Image;
    if(const auto* Texture=Cast<UTexture2D>(Surface))
        Visor.ImageSize=FVector2D(Texture->GetSizeX(),Texture->GetSizeY());
    else
        Visor.ImageSize=FVector2D(1024,1024);
    SetVisibility(ESlateVisibility::HitTestInvisible);
    // The view mode can change without inventory changing. No per-frame asset
    // lookup, JSON parsing, or component creation is needed to paint this layer.
    ForceVolatile(true);
}

int32 UFPSHelmetVisorWidget::NativePaint(const FPaintArgs& Args,const FGeometry& Geometry,
    const FSlateRect& Clip,FSlateWindowElementList& Elements,int32 Layer,
    const FWidgetStyle& Style,bool Enabled) const
{
    const int32 Result=Super::NativePaint(Args,Geometry,Clip,Elements,Layer,Style,Enabled);
    const auto* PC=GetOwningPlayer();
    if(!Source.IsValid()||!PC||PC->GetPawn()!=Source->GetOwner()||
       PC->GetViewTarget()!=Source->GetOwner()||!Source->ShouldShowHelmetVisor())
    {bMotionInitialized=false;return Result;}

    const auto* Character=Cast<AFPSGAMECharacter>(Source->GetOwner());
    const float GlobalOpacity=FMath::Clamp(CVarHelmetOpacity.GetValueOnGameThread(),0.f,1.f);
    const float ScopeFade=FMath::Clamp(CVarHelmetScopeFade.GetValueOnGameThread(),0.f,1.f);
    const float AdsFade=FMath::Clamp(CVarHelmetAdsFade.GetValueOnGameThread(),0.f,1.f);
    const float ScopeAlpha=Character?FMath::Clamp(Character->GetScopePresentationAlpha(),0.f,1.f):0.f;
    const float AdsAlpha=Character?FMath::Clamp(Character->GetCameraADSFactor(),0.f,1.f):0.f;
    // Ordinary ADS subtly softens by AdsFade; High-Mag Scope ADS smoothly transitions to
    // ScopeFade (default 0.0 -> 100% solid opaque closed helmet with live ocular cutout!).
    const float AimFade=FMath::Lerp(AdsAlpha*AdsFade,ScopeFade,ScopeAlpha);
    const float EffectiveOpacity=GlobalOpacity*(1.f-AimFade);
    if(EffectiveOpacity<=.002f)
    {bMotionInitialized=false;return Result;}
    const float OpeningExpand=FMath::Lerp(AdsAlpha*AdsFade*.065f,.010f,ScopeAlpha);

    const FVector2D Size=Geometry.GetLocalSize();
    if(Size.X<=0.||Size.Y<=0.)return Result;
    FVector2D Shift=FVector2D::ZeroVector;
    float Roll=0.f;
    const UWorld* World=GetWorld();
    if(const auto* Eye=Camera.Get();Eye&&PC->PlayerCameraManager&&World)
    {
        // Read the final view after component bob/recoil, action-camera
        // additive offsets, body reactions and PlayerCameraManager shakes.
        // Separate camera feedback from aim; aim speed contributes only the
        // small inertial response below.
        const FMinimalViewInfo& View=PC->PlayerCameraManager->GetCameraCacheView();
        const FQuat Aim=PC->GetControlRotation().Quaternion();
        const FRotator Feedback=(Aim.Inverse()*View.Rotation.Quaternion()).Rotator();
        const FVector Relative=Eye->GetRelativeLocation();
        const double Now=World->GetTimeSeconds();
        float MotionDelta=0.f;
        if(!bMotionInitialized||Now<LastMotionTime||Now-LastMotionTime>.2)
        {
            RestCameraLocation=Relative;
            PreviousAim=Aim;
            TurnVelocity=FVector2D::ZeroVector;
            Motion=MotionVelocity=FVector::ZeroVector;
            bMotionInitialized=true;
        }
        else if(Now>LastMotionTime)
        {
            MotionDelta=float(Now-LastMotionTime);
            const FRotator Turn=(PreviousAim.Inverse()*Aim).Rotator();
            TurnVelocity=FVector2D(Turn.Yaw,Turn.Pitch)/MotionDelta;
            PreviousAim=Aim;
            // Track slow posture changes, retaining the actual walking and
            // landing displacement without including the actor's world travel.
            RestCameraLocation=FMath::Lerp(RestCameraLocation,Relative,
                1.f-FMath::Exp(-3.f*MotionDelta));
        }
        LastMotionTime=Now;
        const bool bResting=UFPSFurnitureRestComponent::IsResting(Source->GetOwner());
        const auto* Parent=Eye->GetAttachParent();
        const FTransform Frame=Parent?Parent->GetComponentTransform():FTransform::Identity;
        const FVector Travel=bResting?FVector::ZeroVector:Aim.UnrotateVector(
            Frame.TransformVectorNoScale(Relative-RestCameraLocation)+
            View.Location-Eye->GetComponentLocation());
        // Calm inertial sway smoothly during ordinary ADS (0.45x) and lock steady during scope ADS (0.20x).
        const float SwayScale=FMath::Lerp(FMath::Lerp(1.f,.45f,AdsAlpha),.20f,ScopeAlpha);
        const float Strength=FMath::Clamp(CVarHelmetMotion.GetValueOnGameThread(),0.f,1.f)*SwayScale;
        const FVector Target(
            FMath::Clamp(-Feedback.Yaw*.0015-Travel.Y*.0012-TurnVelocity.X*.00002,-.012,.012)*Strength,
            FMath::Clamp(Feedback.Pitch*.002+Travel.Z*.002+TurnVelocity.Y*.00002,-.02,.02)*Strength,
            FMath::DegreesToRadians(FMath::Clamp(-Feedback.Roll*.22,-.9,.9))*Strength);
        if(Strength<=0.f)Motion=MotionVelocity=FVector::ZeroVector;
        else if(MotionDelta>0.f)
        {
            // Closed-form critically damped response: short inertial follow
            // and a quiet return, advanced only once per world frame.
            constexpr float Frequency=2.f*UE_PI*7.f;
            const FVector Error=Motion-Target;
            const FVector Joint=MotionVelocity+Frequency*Error;
            const float Decay=FMath::Exp(-Frequency*MotionDelta);
            Motion=Target+(Error+Joint*MotionDelta)*Decay;
            MotionVelocity=(MotionVelocity-Frequency*Joint*MotionDelta)*Decay;
            Motion.X=FMath::Clamp(Motion.X,-.012,.012);
            Motion.Y=FMath::Clamp(Motion.Y,-.02,.02);
            Motion.Z=FMath::Clamp(Motion.Z,-FMath::DegreesToRadians(.9),FMath::DegreesToRadians(.9));
        }
        Shift=FVector2D(Motion.X*Size.X,Motion.Y*Size.Y);
        Roll=float(Motion.Z);
    }
    if(auto* Mask=Cast<UMaterialInstanceDynamic>(Visor.GetResourceObject()))
    {
        // The procedural frame fills the viewport. Its opacity evaluates the
        // shifted opening directly, including custom helmet contours, vents and live scope relief.
        const float Aspect=float(Size.X/Size.Y);
        if(!bMaskParametersInitialized||!LastMaskMotion.Equals(Motion,.000001))
        {
            Mask->SetVectorParameterValue(TEXT("HelmetMotion"),FLinearColor(Motion.X,Motion.Y,Motion.Z,0));
            LastMaskMotion=Motion;
        }
        if(!bMaskParametersInitialized||!FMath::IsNearlyEqual(Aspect,LastMaskAspect))
        {
            Mask->SetScalarParameterValue(TEXT("HelmetAspect"),Aspect);
            LastMaskAspect=Aspect;
        }
        if(!bMaskParametersInitialized||!FMath::IsNearlyEqual(EffectiveOpacity,LastMaskOpacity,.001f))
        {
            Mask->SetScalarParameterValue(TEXT("Opacity"),EffectiveOpacity);
            LastMaskOpacity=EffectiveOpacity;
        }
        if(!bMaskParametersInitialized||!FMath::IsNearlyEqual(OpeningExpand,LastMaskExpand,.0005f))
        {
            Mask->SetScalarParameterValue(TEXT("OpeningExpand"),OpeningExpand);
            LastMaskExpand=OpeningExpand;
        }
        FVector ScopeCenterParam(.5,.5,0.);
        FVector2D ScopeRadiiParam(0.,0.);
        const float CutoutWeight=FMath::Clamp(CVarHelmetScopeCutout.GetValueOnGameThread(),0.f,1.f);
        if(ScopeAlpha>.001f&&CutoutWeight>.001f)
        {
            FVector2D CenterUV,RadiiVH;
            if(ComputeLiveScopeRelief(PC,Character,Aspect,CenterUV,RadiiVH))
            {
                ScopeCenterParam=FVector(CenterUV.X,CenterUV.Y,ScopeAlpha*CutoutWeight);
                ScopeRadiiParam=RadiiVH;
            }
        }
        if(!bMaskParametersInitialized||!LastScopeCenter.Equals(ScopeCenterParam,.0005))
        {
            Mask->SetVectorParameterValue(TEXT("ScopeCenter"),FLinearColor(ScopeCenterParam.X,ScopeCenterParam.Y,ScopeCenterParam.Z,0.f));
            LastScopeCenter=ScopeCenterParam;
        }
        if(!bMaskParametersInitialized||!LastScopeRadii.Equals(ScopeRadiiParam,.0005))
        {
            Mask->SetVectorParameterValue(TEXT("ScopeRadii"),FLinearColor(ScopeRadiiParam.X,ScopeRadiiParam.Y,0.f,0.f));
            LastScopeRadii=ScopeRadiiParam;
        }
        if(bHasVentStrengthParam)
        {
            const float VentScale=FMath::Clamp(CVarHelmetVents.GetValueOnGameThread(),0.f,1.f);
            if(!bMaskParametersInitialized||!FMath::IsNearlyEqual(VentScale,LastMaskVentScale,.001f))
            {
                Mask->SetScalarParameterValue(TEXT("VentStrength"),BaseVentStrength*VentScale);
                LastMaskVentScale=VentScale;
            }
        }
        bMaskParametersInitialized=true;
        FSlateDrawElement::MakeBox(Elements,Result+1,
            Geometry.ToPaintGeometry(Size,FSlateLayoutTransform()),
            &Visor,ESlateDrawEffect::None,FLinearColor::White);
        return Result+1;
    }
    // Extend the clamped border texels beyond the viewport. UV and geometry
    // grow together, so the approved eye opening keeps its original size.
    const float BorderExtension=.04f+.5f*FMath::Sin(FMath::DegreesToRadians(.9f))*
        float(FMath::Max(Size.X/Size.Y,Size.Y/Size.X));
    FSlateBrush DrawVisor=Visor;
    DrawVisor.SetUVRegion(FBox2f(FVector2f(-BorderExtension,-BorderExtension),FVector2f(1+BorderExtension,1+BorderExtension)));
    const FVector2D DrawSize=Size*(1+2*BorderExtension);
    const FVector2D Origin=-Size*BorderExtension+Shift;
    const float Brightness=FMath::Clamp(CVarHelmetInteriorBrightness.GetValueOnGameThread(),0.f,1.f);
    FSlateDrawElement::MakeBox(Elements,Result+1,
        Geometry.ToPaintGeometry(DrawSize,FSlateLayoutTransform(Origin),
            FSlateRenderTransform(FQuat2D(Roll)),FVector2D(.5,.5)),
        &DrawVisor,ESlateDrawEffect::None,FLinearColor(Brightness,Brightness,Brightness,EffectiveOpacity));
    return Result+1;
}
