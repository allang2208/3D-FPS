#include "BelltailShriek.h"
#include "BelltailSerpentLord.h"
#include "FPSCombatHealthComponent.h"
#include "../FPSGAMEPlayerController.h"
#include "../PostProcessShaderGuardSubsystem.h"
#include "Camera/CameraComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace BelltailShriek
{
	constexpr TCHAR SurfacePath[] = TEXT("/Game/Monsters/BelltailSerpent/Shriek/V5/SM_BT5_Throat.SM_BT5_Throat");
	constexpr TCHAR ImpactPath[] = TEXT("/Game/Monsters/BelltailSerpent/Shriek/RoarR1/M_BT_RoarImpact.M_BT_RoarImpact");
	constexpr TCHAR FrontPath[] = TEXT("/Game/Monsters/BelltailSerpent/Shriek/V5/SM_BT5_RoarCrest.SM_BT5_RoarCrest");
	constexpr TCHAR BreathPath[] = TEXT("/Game/Monsters/BelltailSerpent/Shriek/V5/M_BT5_Throat.M_BT5_Throat");
	constexpr float ImpactSeconds = .31f;
	static TAutoConsoleVariable<float> Blur(TEXT("fps.Belltail.ShriekBlur"), 1.f,
		TEXT("Local shriek impact blur, 0 (off) to 1. Does not affect the world wave or damage."));


	static void Visible(USceneComponent* Part,bool bOn)
	{
		if (Part && Part->IsVisible()!=bOn) Part->SetVisibility(bOn);
	}
}

void ABelltailSerpentLord::GatherShriekPaths(TArray<FSoftObjectPath>& Out)
{
	using namespace BelltailShriek;
	for (const TCHAR* Path : {SurfacePath,ImpactPath,FrontPath,BreathPath})
		Out.AddUnique(FSoftObjectPath(Path));
}

void ABelltailSerpentLord::PrepareShriek()
{
	using namespace BelltailShriek;
	if (ShriekSurface || GetNetMode()==NM_DedicatedServer || IsRunningDedicatedServer()) return;
	ShriekImpact=Cast<UMaterialInterface>(FSoftObjectPath(ImpactPath).ResolveObject());
	auto* MouthMesh=Cast<UStaticMesh>(FSoftObjectPath(SurfacePath).ResolveObject());
	auto* Mist=Cast<UMaterialInterface>(FSoftObjectPath(BreathPath).ResolveObject());
	auto* Arc=Cast<UStaticMesh>(FSoftObjectPath(FrontPath).ResolveObject());
	if (!MouthMesh || !Mist || !Arc || !Arc->GetMaterial(0)) return;

	// No particles, materials or actors are allocated per pulse. The travelling
	// sheets are world locked; only the short stream follows the rendered mouth.
	auto Surface=[this](UStaticMesh* Geometry, bool bAbsolute)
	{
		auto* C=NewObject<UStaticMeshComponent>(this,NAME_None,RF_Transient);
		C->SetupAttachment(GetMesh());
		C->SetAbsolute(bAbsolute,bAbsolute,bAbsolute);
		C->SetStaticMesh(Geometry);
		C->SetGenerateOverlapEvents(false);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		C->SetCastShadow(false);
		C->SetReceivesDecals(false);
		C->SetVisibleInRayTracing(false);
		C->bAffectDistanceFieldLighting=false;
		C->SetCullDistance(5700.f);
		C->SetBoundsScale(1.36f);
		C->SetVisibility(false);
		C->RegisterComponent();
		return C;
	};
	ShriekSurface=Surface(MouthMesh,false);
	ShriekSurface->SetMaterial(0,Mist);
	ShriekWave=ShriekSurface->CreateDynamicMaterialInstance(0);
	for (int32 I=0; I<Count; ++I)
	{
		auto* C=Surface(Arc,true);
		RoarFronts.Add(C);
		RoarMaterials.Add(C->CreateDynamicMaterialInstance(0));
	}
	ThroatLight=NewObject<UPointLightComponent>(this,NAME_None,RF_Transient);
	ThroatLight->SetupAttachment(GetMesh(),TEXT("throat_core"));
	ThroatLight->SetMobility(EComponentMobility::Movable);
	ThroatLight->SetCastShadows(false);
	ThroatLight->SetCastVolumetricShadow(false);
	ThroatLight->SetVolumetricScatteringIntensity(0.f);
	ThroatLight->SetUseInverseSquaredFalloff(false);
	ThroatLight->SetIntensityUnits(ELightUnits::Unitless);
	ThroatLight->SetLightFalloffExponent(4.f);
	ThroatLight->SetInverseExposureBlend(.78f);
	ThroatLight->SetSourceRadius(16.f);
	ThroatLight->SetSpecularScale(.33f);
	ThroatLight->SetAttenuationRadius(196.f);
	ThroatLight->MaxDrawDistance=3650.f;
	ThroatLight->MaxDistanceFadeRange=650.f;
	ThroatLight->SetIntensity(0.f);
	ThroatLight->SetVisibility(false);
	ThroatLight->RegisterComponent();
}

void ABelltailSerpentLord::HideShriek()
{
	if (!bShowingRoar) return;
	bShowingRoar=false;
	BelltailShriek::Visible(ShriekSurface,false);
	BelltailShriek::Visible(ThroatLight,false);
	for (const auto& C : RoarFronts)
		BelltailShriek::Visible(C,false);
}

void ABelltailSerpentLord::PresentShriek(float Frame)
{
	using namespace BelltailShriek;
	if (Frame<6.f || Frame>=End+2.f || IsMonsterDead())
	{
		HideShriek();
		return;
	}
	bShowingRoar=true;
	const float Draw=FMath::SmoothStep(6.f,24.f,Frame);
	const float Open=FMath::SmoothStep(26.f,float(First),Frame);
	const float Rest=1.f-FMath::SmoothStep(70.f,84.f,Frame);
	float Accent=0.f;
	for (const int32 At : Launch)
	{
		const float Delta=Frame-At;
		Accent=FMath::Max(Accent,FMath::Exp(-.5f*FMath::Square(Delta/(Delta<0.f ? 1.6f : 3.4f))));
	}
	if (ThroatLight)
	{
		const FLinearColor Hue=FMath::Lerp(FLinearColor(.084f,.75f,.62f),FLinearColor(1.f,.39f,.075f),Open);
		ThroatLight->SetLightColor(Hue);
		ThroatLight->SetIntensity((2.52f*Draw+4.6f*Accent)*Rest);
		Visible(ThroatLight,Rest>.002f);
	}

	static const FName BreathParam(TEXT("Breath")), MotionParam(TEXT("Motion")),
		OriginParam(TEXT("Origin")), BoundsParam(TEXT("Bounds"));
	if (Frame>=Begin && Frame<84.f && ShriekWave)
	{
		const int32 I=FMath::FloorToInt(Frame);
		const FMouth& A=BelltailShriek::Pose(I);
		const FMouth& B=BelltailShriek::Pose(I+1);
		const float T=Frame-I;
		const auto Point=[](const FMouth& M){return FVector(M.Forward,M.Right,M.Height);};
		const FVector Lip=FMath::Lerp(Point(A),Point(B),T);
		const double Yaw=FMath::Lerp(double(A.Yaw),double(B.Yaw),double(T));
		// Follow the jaw on the draw, straighten the exhaled jet into the
		// horizontal fan. Its travelling part is world locked at release.
		const float Pitch=FMath::Lerp(A.Pitch,B.Pitch,T)*(1.f-.91f*Open);
		const FRotator Rotation(Pitch,Yaw+90.,0.);
		const float Pull=FMath::SmoothStep(float(Begin),24.f,Frame);
		const float Length=FMath::Lerp(113.f-56.f*Pull,85.f+57.f*Accent,Open);
		const float Gain=Rest*FMath::Lerp(.89f*Pull,.46f+.54f*Accent,Open);
		const float Flux=Frame<First ? (First-Frame)*.48f : (Frame-First)*.87f;
		ShriekSurface->SetRelativeTransform(FTransform(Rotation,FVector(-Lip.Y,Lip.X,Lip.Z),
			FVector(.01*Length,.0082*Length,.0089*Length)));
		ShriekWave->SetVectorParameterValue(BreathParam,FLinearColor(Flux,Gain,Open,Accent));
		Visible(ShriekSurface,true);
	}
	else Visible(ShriekSurface,false);

	const bool Anchored=Roar.Serial==Motion.Serial && Roar.Started==Motion.Start;
	const FRotator Facing(0,FRotator::DecompressAxisFromShort(Roar.Yaw),0);
	const float MaxRange=Reach(nullptr,EMove::SonicShriek,false);
	const FLinearColor Origin(float(Roar.Feet.X),float(Roar.Feet.Y),float(Roar.Feet.Z),MaxRange);
	const FLinearColor Bounds(float(Roar.RoomMin.X),float(Roar.RoomMin.Y),float(Roar.RoomMax.X),float(Roar.RoomMax.Y));
	for (int32 I=0; I<RoarFronts.Num(); ++I)
	{
		auto* C=RoarFronts[I].Get();
		auto* MID=RoarMaterials[I].Get();
		const float Age=Frame-Launch[I];
		if (!Anchored || !MID || Age<0.f || Age>=FlightFrames+2.f)
		{
			Visible(C,false);
			continue;
		}
		const FMouth& Jaw=BelltailShriek::Pose(Launch[I]);
		const FVector Lip=FVector(Roar.Feet)+Facing.RotateVector(FVector(Jaw.Forward,Jaw.Right,Jaw.Height));
		const float R=Radius(Age);
		const float Scale=R*.01f;
		const float Progress=FMath::Clamp(Age/FlightFrames,0.f,1.f);
		const float Width=FMath::Min(Jaw.Height*.01f,.18f+R*.0036f);
		const float Intensity=(I==0 || I==Count-1 ? 1.f : .89f)*
			(.34f+.66f*FMath::SmoothStep(0.f,2.6f,Age))*(1.f-FMath::SmoothStep(18.f,23.f,Age));
		MID->SetVectorParameterValue(MotionParam,FLinearColor(Progress,Intensity,float(I),Age/(60.f*Rate)));
		MID->SetVectorParameterValue(OriginParam,Origin);
		MID->SetVectorParameterValue(BoundsParam,Bounds);
		C->SetWorldTransform(FTransform(FRotator(0,Facing.Yaw+Jaw.Yaw,0),Lip,FVector(Scale,Scale,Width)));
		Visible(C,true);
	}
}

void AFPSGAMEPlayerController::ClientBelltailShriekImpact_Implementation(
	ABelltailSerpentLord* Source, APawn* Victim, double ServerTime)
{
	if (IsLocalController() && IsValid(Source) && IsValid(Victim) && GetPawn() == Victim && GetViewTarget() == Victim)
		Source->ShowShriekImpact(Victim, ServerTime);
}

void ABelltailSerpentLord::ShowShriekImpact(APawn* Victim, double ServerTime)
{
	using namespace BelltailShriek;
	if (ServerTime<Motion.Start || Clock()-ServerTime>=ImpactSeconds) return;
	// The victim-only RPC already established the local view. Blur is optional.
	PlayShriekContact(ServerTime);
	if (!ShriekImpact || IsMonsterDead() || !IsActorTickEnabled() || Blur.GetValueOnGameThread() <= 0.f ||
		GetNetMode() == NM_DedicatedServer || Clock() - ServerTime >= ImpactSeconds) return;
	TInlineComponentArray<UCameraComponent*> Cameras(Victim);
	for (UCameraComponent* Camera : Cameras)
	{
		if (!Camera->IsActive()) continue;
		for (auto& View : ShriekViews)
		{
			if (View.Camera == Camera)
			{
				View.Start = FMath::Max(View.Start, ServerTime);
				return;
			}
		}
		auto* Layer = UMaterialInstanceDynamic::Create(ShriekImpact, this);
		if (!Layer) return;
		// The camera owns the blendable until removal; keep weak references
		// here so switching pawns cannot retain the old camera.
		UFPSPostProcessShaderGuardSubsystem::SetCameraBlendable(GetWorld(), Camera, Layer, 1.f);
		ShriekViews.Add(FShriekView{Camera, Layer, ServerTime});
		return;
	}
}

void ABelltailSerpentLord::UpdateShriekViews(bool bStop)
{
	using namespace BelltailShriek;
	if (ShriekViews.IsEmpty()) return;
	const double Now = bStop ? 0. : Clock();
	const float Scale = FMath::Clamp(Blur.GetValueOnGameThread(), 0.f, 1.f);
	for (int32 I = ShriekViews.Num() - 1; I >= 0; --I)
	{
		auto& View = ShriekViews[I];
		auto* Camera = View.Camera.Get();
		auto* Layer = View.Layer.Get();
		auto* Victim = Camera ? Cast<APawn>(Camera->GetOwner()) : nullptr;
		auto* PC = Victim ? Cast<APlayerController>(Victim->GetController()) : nullptr;
		const auto* HealthState = Victim ? Victim->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
		const float Age = FMath::Max(0.f, float(Now - View.Start));
		if (bStop || !Layer || !PC || !PC->IsLocalController() || PC->GetViewTarget() != Victim ||
			!Camera->IsActive() || (HealthState && HealthState->IsDead()) || Age >= ImpactSeconds || Scale <= 0.f)
		{
			UFPSPostProcessShaderGuardSubsystem::RemoveCameraBlendable(GetWorld(), Camera, Layer);
			ShriekViews.RemoveAtSwap(I, 1, EAllowShrinking::No);
			continue;
		}
		const float T = Age / ImpactSeconds;
		const float Envelope = FMath::SmoothStep(0.f, .09f, T) * (1.f - FMath::SmoothStep(.12f, 1.f, T));
		Layer->SetVectorParameterValue(TEXT("Impact"), FLinearColor(Scale * Envelope, T, 0.f, 0.f));
	}
}
