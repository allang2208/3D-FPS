#include "BelltailShriek.h"
#include "BelltailSerpentLord.h"
#include "FPSCombatHealthComponent.h"
#include "../FPSGAMEPlayerController.h"
#include "../PostProcessShaderGuardSubsystem.h"
#include "Camera/CameraComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace BelltailShriek
{
	constexpr TCHAR SurfacePath[] = TEXT("/Game/Monsters/BelltailSerpent/Shriek/SM_Belltail_Shriek.SM_Belltail_Shriek");
	constexpr TCHAR ImpactPath[] = TEXT("/Game/Monsters/BelltailSerpent/Shriek/M_Belltail_ShriekImpact.M_Belltail_ShriekImpact");
	constexpr float ImpactSeconds = .36f;
	static TAutoConsoleVariable<float> Blur(TEXT("fps.Belltail.ShriekBlur"), 1.f,
		TEXT("Local shriek impact blur, 0 (off) to 1. Does not affect the world wave or damage."));

	// F18..33, before the damaging sweep. Coordinates use the same lip
	// landmarks as the active frames, sampled from the V3 authoring rig.
	constexpr FMouth Charge[] = {
		{67,8,0,212},{66,8,0,212},{66,8,0,212},{66,8,0,212},
		{66,8,0,213},{66,8,0,213},{66,8,0,212},{66,8,0,212},
		{68,9,0,212},{73,9,0,212},{83,9,0,210},{113,10,0,199},
		{156,11,0,176},{203,12,0,144},{250,14,0,109},{275,15,0,81}};
	constexpr int32 Begin = First - int32(UE_ARRAY_COUNT(Charge));

	const FMouth& Pose(int32 Frame)
	{
		return Frame < First ? Charge[Frame - Begin] : Mouth[FMath::Min(Frame, Last) - First];
	}

	// The attack is clipped by a circle around the actor, not the mouth.
	// Fit the longer of the two outside rays, including the mesh's curved rim.
	double Length(const FVector& Origin, const FVector& Axis, double Reach)
	{
		const double Along = Origin | Axis;
		const double Side = FMath::Abs(Origin.X*Axis.Y - Origin.Y*Axis.X);
		const double Slope = FMath::Tan(FMath::DegreesToRadians(28.));
		const double A = 1. + Slope*Slope;
		const double B = Along + Side*Slope;
		const double C = Reach*Reach - Origin.SizeSquared2D();
		const double Edge = (FMath::Sqrt(FMath::Max(0., B*B + A*C)) - B) / A;
		return FMath::Max(0., FMath::Min(Reach - Origin.Size2D(), Edge / .945));
	}
}

void ABelltailSerpentLord::GatherShriekPaths(TArray<FSoftObjectPath>& Out)
{
	Out.AddUnique(FSoftObjectPath(BelltailShriek::SurfacePath));
	Out.AddUnique(FSoftObjectPath(BelltailShriek::ImpactPath));
}

void ABelltailSerpentLord::PrepareShriek()
{
	ShriekImpact = Cast<UMaterialInterface>(FSoftObjectPath(BelltailShriek::ImpactPath).ResolveObject());
	auto* WaveMesh = Cast<UStaticMesh>(FSoftObjectPath(BelltailShriek::SurfacePath).ResolveObject());
	if (!WaveMesh || !WaveMesh->GetMaterial(0)) return;
	// Keep one non-replicated surface for all waves. Attaching to the
	// rendered mesh also carries the simulated proxy's smoothing offset.
	ShriekSurface = NewObject<UStaticMeshComponent>(this, TEXT("ShriekSurface"), RF_Transient);
	ShriekSurface->SetupAttachment(GetMesh());
	ShriekSurface->SetStaticMesh(WaveMesh);
	ShriekSurface->SetGenerateOverlapEvents(false);
	ShriekSurface->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	ShriekSurface->SetCanEverAffectNavigation(false);
	ShriekSurface->SetCastShadow(false);
	ShriekSurface->SetReceivesDecals(false);
	ShriekSurface->SetVisibleInRayTracing(false);
	ShriekSurface->bAffectDistanceFieldLighting = false;
	ShriekSurface->SetCullDistance(5200.f);
	ShriekSurface->SetVisibility(false);
	ShriekSurface->RegisterComponent();
	ShriekWave = ShriekSurface->CreateDynamicMaterialInstance(0);
}

void ABelltailSerpentLord::PresentShriek(float Frame)
{
	using namespace BelltailShriek;
	if (Frame < Begin || Frame >= Last + 4.f || IsMonsterDead())
	{
		if (ShriekSurface->IsVisible()) ShriekSurface->SetVisibility(false);
		return;
	}
	const int32 I = FMath::FloorToInt(Frame);
	const auto& A = Pose(I);
	const auto& B = Pose(I+1);
	const float T = Frame - I;
	const auto Point = [](const FMouth& M) { return FVector(M.Forward, M.Right, M.Height); };
	const FVector Lip = FMath::Lerp(Point(A), Point(B), T);
	const double Yaw = FMath::Lerp(double(A.Yaw), double(B.Yaw), double(T));
	const bool bCharge = Frame < First;
	const float Windup = (Frame - Begin) / float(First - Begin);
	const float Time = (Frame - First) / 60.f;
	const float Phase = bCharge ? (1.f - Windup) * 1.6f : Time * 6.4f;
	const float Gain = bCharge ? .69f * FMath::SmoothStep(0.f, .65f, Windup)
		: 1.f - FMath::SmoothStep(float(Last), Last + 4.f, Frame);
	const double Distance = bCharge ? FMath::Lerp(117., 62., double(Windup))
		: BelltailShriek::Length(Lip, FRotator(0, Yaw, 0).Vector(), Reach(nullptr, EMove::SonicShriek, false));
	// Mesh-local +Y faces forward. Feed the interpolated 60 Hz pose directly
	// so the render tick never has to read last frame's animated sockets.
	const double Pitch = bCharge ? 15. * (1. - FMath::SmoothStep(27.f, 33.f, Frame)) : 0.;
	const FRotator Rotation(Pitch, Yaw + 90., 0.);
	const FVector Position(-Lip.Y, Lip.X, Lip.Z);
	ShriekSurface->SetRelativeTransform(FTransform(Rotation, Position, FVector(Distance * .01)));
	ShriekWave->SetVectorParameterValue(TEXT("Pressure"), FLinearColor(Phase, Gain, bCharge ? 1.f : 0.f, 0.f));
	if (!ShriekSurface->IsVisible()) ShriekSurface->SetVisibility(true);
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
