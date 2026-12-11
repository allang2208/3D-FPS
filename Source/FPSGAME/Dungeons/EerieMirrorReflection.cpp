#include "EerieMirrorReflection.h"

#include "../Characters/FPSModularOutfitComponent.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Weapons/TacticalDeviceComponent.h"
#include "Camera/CameraComponent.h"
#include "Components/MeshComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerState.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace
{
static int32 GEerieMirrorLiveReflection = 1;
static FAutoConsoleVariableRef CVarEerieMirrorLiveReflection(
	TEXT("fps.Dungeon.EerieMirrorLive"),
	GEerieMirrorLiveReflection,
	TEXT("1 = enable proximity-gated low-cost blurred player silhouette reflection on Eerie Floor Mirror (default), 0 = static antique glass fallback."),
	ECVF_Default);

// Tall aspect-matched depth RT (160x256 RTF_R16f = ~80 KB VRAM, depth-only ShowOnly player capture)
constexpr int32 EerieMirrorRTWidth = 160;
constexpr int32 EerieMirrorRTHeight = 256;
constexpr float EerieMirrorActivateDistCm = 400.0f;
constexpr float EerieMirrorDeactivateDistCm = 460.0f;
constexpr float EerieMirrorActiveTickSec = 0.083f;  // ~12 Hz while gazing at mirror (slight lag enhances eerie mood)
constexpr float EerieMirrorIdleTickSec = 0.35f;     // ~2.8 Hz when inside same room / looking away
constexpr float EerieMirrorFarIdleTickSec = 0.75f;  // ~1.3 Hz when >20 m away
constexpr double EerieMirrorFarDistCm = 2000.0;
constexpr double EerieMirrorIdleReleaseSec = 15.0;
constexpr double EerieMirrorRemotePlayerDistCm = 650.0;
}

UEerieMirrorReflectionComponent::UEerieMirrorReflectionComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
	PrimaryComponentTick.TickInterval = EerieMirrorIdleTickSec;
	PrimaryComponentTick.bStartWithTickEnabled = false;
	PrimaryComponentTick.bAllowTickOnDedicatedServer = false;
}

void UEerieMirrorReflectionComponent::ConfigureMirrorGlass(
	UStaticMeshComponent* InGlassMesh,
	const FVector& InLocalCenter,
	const FVector& InLocalNormal,
	float InWidthCm,
	float InHeightCm)
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		bMirrorEnabled = false;
		SetComponentTickEnabled(false);
		return;
	}

	if (GlassMesh.Get() != InGlassMesh)
	{
		DeactivateLiveView();
		LiveGlassMID = nullptr;
		RestingGlassMaterial = nullptr;
		GlassMesh = InGlassMesh;
		LastGlassTransform = FTransform::Identity;
	}

	LocalCenter = InLocalCenter;
	LocalNormal = InLocalNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
	WidthCm = FMath::Max(1.0f, InWidthCm);
	HeightCm = FMath::Max(1.0f, InHeightCm);

	if (IsValid(InGlassMesh))
	{
		UMaterialInterface* CurrentMat = InGlassMesh->GetMaterial(0);
		if (CurrentMat && CurrentMat != LiveGlassMID)
		{
			RestingGlassMaterial = CurrentMat;
		}
	}

	SetComponentTickEnabled(bMirrorEnabled && GlassMesh.IsValid());
}

void UEerieMirrorReflectionComponent::SetMirrorEnabled(bool bInEnabled)
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		bMirrorEnabled = false;
		SetComponentTickEnabled(false);
		return;
	}

	bMirrorEnabled = bInEnabled;
	if (!bMirrorEnabled)
	{
		ReleaseCaptureResources();
		SetComponentTickEnabled(false);
		return;
	}

	SetComponentTickEnabled(GlassMesh.IsValid());
}

bool UEerieMirrorReflectionComponent::EnsureCaptureResources()
{
	if (SilhouetteRT && IsValid(CaptureComp))
	{
		return false;
	}
	AActor* Owner = GetOwner();
	if (!IsValid(Owner) || !GetWorld())
	{
		return false;
	}

	if (!SilhouetteRT)
	{
		SilhouetteRT = NewObject<UTextureRenderTarget2D>(this, TEXT("EerieMirrorSilhouetteRT"), RF_Transient);
		SilhouetteRT->RenderTargetFormat = RTF_R16f;
		// Huge depth clear value (> MaxDepth) so untouched background pixels are guaranteed empty
		SilhouetteRT->ClearColor = FLinearColor(65000.0f, 0.0f, 0.0f, 1.0f);
		SilhouetteRT->bAutoGenerateMips = false;
		SilhouetteRT->AddressX = TA_Clamp;
		SilhouetteRT->AddressY = TA_Clamp;
		SilhouetteRT->InitAutoFormat(EerieMirrorRTWidth, EerieMirrorRTHeight);
		SilhouetteRT->UpdateResourceImmediate(true);
	}

	if (!IsValid(CaptureComp))
	{
		CaptureComp = NewObject<USceneCaptureComponent2D>(Owner, TEXT("EerieMirrorSilhouetteCapture"), RF_Transient);
		Owner->AddInstanceComponent(CaptureComp);
		CaptureComp->SetupAttachment(Owner->GetRootComponent());
		CaptureComp->SetMobility(EComponentMobility::Movable);
		CaptureComp->TextureTarget = SilhouetteRT;
		// Depth-only ShowOnly player capture: zero lighting, zero shadows, zero Lumen, zero room geometry!
		CaptureComp->CaptureSource = ESceneCaptureSource::SCS_SceneDepth;
		CaptureComp->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
		CaptureComp->bCaptureEveryFrame = false;
		CaptureComp->bCaptureOnMovement = false;
		CaptureComp->bAlwaysPersistRenderingState = false;
		CaptureComp->MaxViewDistanceOverride = 1400.0f;
		CaptureComp->FOVAngle = 60.0f;

		CaptureComp->ShowFlags.SetLighting(false);
		CaptureComp->ShowFlags.SetDynamicShadows(false);
		CaptureComp->ShowFlags.SetLumenGlobalIllumination(false);
		CaptureComp->ShowFlags.SetLumenReflections(false);
		CaptureComp->ShowFlags.SetDistanceFieldAO(false);
		CaptureComp->ShowFlags.SetScreenSpaceReflections(false);
		CaptureComp->ShowFlags.SetContactShadows(false);
		CaptureComp->ShowFlags.SetAtmosphere(false);
		CaptureComp->ShowFlags.SetFog(false);
		CaptureComp->ShowFlags.SetVolumetricFog(false);
		CaptureComp->ShowFlags.SetCloud(false);
		CaptureComp->ShowFlags.SetMotionBlur(false);
		CaptureComp->ShowFlags.SetBloom(false);
		CaptureComp->ShowFlags.SetAntiAliasing(false);
		CaptureComp->ShowFlags.SetTemporalAA(false);
		CaptureComp->ShowFlags.SetEyeAdaptation(false);
		CaptureComp->ShowFlags.SetLensFlares(false);
		CaptureComp->ShowFlags.SetAmbientOcclusion(false);
		CaptureComp->ShowFlags.SetDecals(false);
		CaptureComp->ShowFlags.SetParticles(false);
		CaptureComp->ShowFlags.SetLandscape(false);
		CaptureComp->ShowFlags.SetInstancedFoliage(false);
		CaptureComp->ShowFlags.SetInstancedGrass(false);
		CaptureComp->ShowFlags.SetLocalExposure(false);
		CaptureComp->ShowFlags.SetVolumetricLightmap(false);
		CaptureComp->ShowFlags.SetPostProcessing(false);
		// Keep HairStrands enabled so player's Groom hairstyle silhouette appears in the mirror
		CaptureComp->ShowFlags.SetHair(true);

		CaptureComp->PostProcessSettings.bOverride_DynamicGlobalIlluminationMethod = true;
		CaptureComp->PostProcessSettings.DynamicGlobalIlluminationMethod = EDynamicGlobalIlluminationMethod::None;
		CaptureComp->PostProcessSettings.bOverride_ReflectionMethod = true;
		CaptureComp->PostProcessSettings.ReflectionMethod = EReflectionMethod::None;
		CaptureComp->RegisterComponent();
	}

	return true;
}

void UEerieMirrorReflectionComponent::SetActiveMirrorBody(UFPSPlayerBodyComponent* Body)
{
	UFPSPlayerBodyComponent* Prev = ActiveMirrorBody.Get();
	if (Prev == Body)
	{
		return;
	}
	if (IsValid(Prev))
	{
		if (AActor* PrevOwner = Prev->GetOwner())
		{
			if (UFPSModularOutfitComponent* Outfit = PrevOwner->FindComponentByClass<UFPSModularOutfitComponent>())
			{
				RemoveTickPrerequisiteComponent(Outfit);
			}
		}
		Prev->SetRoomMirrorSource(this, false);
	}
	ActiveMirrorBody = Body;
	if (IsValid(Body))
	{
		if (AActor* CurOwner = Body->GetOwner())
		{
			if (UFPSModularOutfitComponent* Outfit = CurOwner->FindComponentByClass<UFPSModularOutfitComponent>())
			{
				AddTickPrerequisiteComponent(Outfit);
			}
		}
		Body->SetRoomMirrorSource(this, true);
	}
}

void UEerieMirrorReflectionComponent::CollectPlayerSilhouettePrimitives(UWorld* World, APawn* LocalPawn, const FVector& MirrorCenter)
{
	if (!IsValid(CaptureComp))
	{
		return;
	}
	CaptureComp->ShowOnlyComponents.Reset();
	if (!World)
	{
		return;
	}

	auto IsAttachedToCamera = [](const USceneComponent* Comp) -> bool
	{
		const USceneComponent* Parent = Comp ? Comp->GetAttachParent() : nullptr;
		while (Parent)
		{
			if (Parent->IsA<UCameraComponent>())
			{
				return true;
			}
			Parent = Parent->GetAttachParent();
		}
		return false;
	};

	TSet<const UPrimitiveComponent*> ExcludedPrims;
	auto AddPawnThirdPersonPrims = [&](APawn* Pawn)
	{
		if (!IsValid(Pawn))
		{
			return;
		}
		ExcludedPrims.Reset();
		const UFPSPlayerBodyComponent* BodyComp = Pawn->FindComponentByClass<UFPSPlayerBodyComponent>();
		const bool bPawnInThirdPerson = BodyComp && BodyComp->IsThirdPersonViewEnabled();

		if (!bPawnInThirdPerson)
		{
			TInlineComponentArray<UTacticalDeviceComponent*> Devices(Pawn);
			TArray<UPrimitiveComponent*> LaserPrims;
			for (const UTacticalDeviceComponent* Device : Devices)
			{
				if (IsValid(Device))
				{
					LaserPrims.Reset();
					Device->CollectFirstPersonEffectPrimitives(LaserPrims);
					for (UPrimitiveComponent* LP : LaserPrims)
					{
						if (IsValid(LP))
						{
							ExcludedPrims.Add(LP);
						}
					}
				}
			}
		}

		Pawn->ForEachComponent<UPrimitiveComponent>(false, [&](UPrimitiveComponent* Prim)
		{
			if (!IsValid(Prim) || !Prim->IsRegistered() || !Prim->IsVisible() || Prim->bHiddenInGame)
			{
				return;
			}
			if (ExcludedPrims.Contains(Prim))
			{
				return;
			}
			// Exclude all 1P viewmodel primitives, non-renderable collision shapes, and owner-only helpers
			const bool bIsFirstPersonOrHelper =
				Prim->bOnlyOwnerSee
				|| Prim->bHiddenInSceneCapture
				|| Prim->FirstPersonPrimitiveType == EFirstPersonPrimitiveType::FirstPerson
				|| Prim->ComponentHasTag(TEXT("FirstPersonLowerBody"))
				|| Prim->ComponentHasTag(TEXT("SharedOwnerBody"))
				|| Prim->ComponentHasTag(TEXT("Warehouse.SkipOutline"))
				|| IsAttachedToCamera(Prim);
			if (bIsFirstPersonOrHelper)
			{
				return;
			}
			// Only include actual rendered geometry (skeletal/static/groom meshes)
			if (Prim->IsA<UMeshComponent>() || Prim->GetClass()->GetName().Contains(TEXT("Groom")))
			{
				CaptureComp->ShowOnlyComponents.Add(Prim);
			}
		});
	};

	if (IsValid(LocalPawn))
	{
		AddPawnThirdPersonPrims(LocalPawn);
	}

	// Include any nearby multiplayer teammates standing in front of the mirror too (O(Players), no world scan)
	if (const AGameStateBase* GS = World->GetGameState())
	{
		const double MaxDistSq = FMath::Square(EerieMirrorRemotePlayerDistCm);
		for (const APlayerState* PS : GS->PlayerArray)
		{
			APawn* RemotePawn = IsValid(PS) ? PS->GetPawn() : nullptr;
			if (IsValid(RemotePawn) && RemotePawn != LocalPawn
				&& FVector::DistSquared(RemotePawn->GetActorLocation(), MirrorCenter) <= MaxDistSq)
			{
				AddPawnThirdPersonPrims(RemotePawn);
			}
		}
	}
}

void UEerieMirrorReflectionComponent::DeactivateLiveView()
{
	if (bLiveActive)
	{
		if (UStaticMeshComponent* Mesh = GlassMesh.Get())
		{
			if (LiveGlassMID)
			{
				LiveGlassMID->SetScalarParameterValue(TEXT("LiveAlpha"), 0.0f);
			}
			if (RestingGlassMaterial && Mesh->GetMaterial(0) == LiveGlassMID)
			{
				Mesh->SetMaterial(0, RestingGlassMaterial);
			}
		}
		bLiveActive = false;
	}
	SetActiveMirrorBody(nullptr);
}

void UEerieMirrorReflectionComponent::ReleaseCaptureResources()
{
	DeactivateLiveView();
	if (LiveGlassMID)
	{
		LiveGlassMID->SetTextureParameterValue(TEXT("MirrorRT"), nullptr);
	}
	if (IsValid(CaptureComp))
	{
		CaptureComp->ShowOnlyComponents.Reset();
		CaptureComp->TextureTarget = nullptr;
		CaptureComp->DestroyComponent();
		CaptureComp = nullptr;
	}
	if (SilhouetteRT)
	{
		SilhouetteRT->ReleaseResource();
		SilhouetteRT = nullptr;
	}
}

void UEerieMirrorReflectionComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

	if (!bMirrorEnabled || GEerieMirrorLiveReflection == 0 || !GlassMesh.IsValid()
		|| GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		if (SilhouetteRT || ActiveMirrorBody.IsValid() || bLiveActive)
		{
			ReleaseCaptureResources();
		}
		return;
	}

	UWorld* World = GetWorld();
	UStaticMeshComponent* Mesh = GlassMesh.Get();
	if (!World || !IsValid(Mesh) || !Mesh->IsVisible() || Mesh->bHiddenInGame || (GetOwner() && GetOwner()->IsHidden()))
	{
		if (bLiveActive || ActiveMirrorBody.IsValid())
		{
			DeactivateLiveView();
		}
		return;
	}

	APlayerController* PC = nullptr;
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		APlayerController* Cand = It->Get();
		if (IsValid(Cand) && Cand->IsLocalController())
		{
			PC = Cand;
			break;
		}
	}
	if (!PC)
	{
		if (SilhouetteRT || ActiveMirrorBody.IsValid() || bLiveActive)
		{
			ReleaseCaptureResources();
		}
		return;
	}

	FVector EyeLoc = FVector::ZeroVector;
	FRotator EyeRot = FRotator::ZeroRotator;
	PC->GetPlayerViewPoint(EyeLoc, EyeRot);
	const double Now = World->GetTimeSeconds();

	const FTransform& GlassTf = Mesh->GetComponentTransform();
	const FVector Center = GlassTf.TransformPosition(LocalCenter);
	const FVector Normal = GlassTf.TransformVectorNoScale(LocalNormal).GetSafeNormal();
	const FVector ToEye = EyeLoc - Center;
	const double DistSq = ToEye.SizeSquared();
	const float MaxDist = bLiveActive ? EerieMirrorDeactivateDistCm : EerieMirrorActivateDistCm;

	bool bCanCapture = false;
	if (DistSq <= FMath::Square(MaxDist) && DistSq >= 100.0 && Mesh->WasRecentlyRendered(0.30f))
	{
		const double FrontDist = FVector::DotProduct(ToEye, Normal);
		if (FrontDist >= 12.0 && FMath::Abs(ToEye.Z) <= 185.0)
		{
			const FVector ToMirrorDir = (-ToEye).GetSafeNormal();
			const double Facing = FVector::DotProduct(EyeRot.Vector(), ToMirrorDir);
			if (Facing >= 0.20)
			{
				FCollisionQueryParams Query(SCENE_QUERY_STAT(EerieMirrorLOS), false);
				if (const APawn* ViewerPawn = PC->GetPawn())
				{
					Query.AddIgnoredActor(ViewerPawn);
				}
				if (AActor* OwnerActor = GetOwner())
				{
					Query.AddIgnoredActor(OwnerActor);
				}
				FHitResult Hit;
				const FVector Probe = Center + Normal * 5.0;
				if (!World->LineTraceSingleByChannel(Hit, EyeLoc, Probe, ECC_Visibility, Query))
				{
					bCanCapture = true;
				}
			}
		}
	}

	if (!bCanCapture)
	{
		if (bLiveActive || ActiveMirrorBody.IsValid())
		{
			DeactivateLiveView();
		}
		if (SilhouetteRT && (Now - LastActiveTimeSec) >= EerieMirrorIdleReleaseSec)
		{
			ReleaseCaptureResources();
		}
		const float IdleInterval = (DistSq > FMath::Square(EerieMirrorFarDistCm)) ? EerieMirrorFarIdleTickSec : EerieMirrorIdleTickSec;
		if (!FMath::IsNearlyEqual(PrimaryComponentTick.TickInterval, IdleInterval))
		{
			SetComponentTickInterval(IdleInterval);
		}
		return;
	}

	if (!FMath::IsNearlyEqual(PrimaryComponentTick.TickInterval, EerieMirrorActiveTickSec))
	{
		SetComponentTickInterval(EerieMirrorActiveTickSec);
	}

	APawn* LocalPawn = PC->GetPawn();
	UFPSPlayerBodyComponent* LocalBody = IsValid(LocalPawn) ? LocalPawn->FindComponentByClass<UFPSPlayerBodyComponent>() : nullptr;
	if (LocalBody != ActiveMirrorBody.Get())
	{
		DeactivateLiveView();
		SetActiveMirrorBody(LocalBody);
		// Let suspended 3P CopyPose / outfit followers evaluate 1 frame before capturing
		if (LocalBody)
		{
			return;
		}
	}

	const bool bResourcesCreated = EnsureCaptureResources();
	if (!IsValid(CaptureComp) || !SilhouetteRT)
	{
		return;
	}
	LastActiveTimeSec = Now;

	const bool bJustActivated = !bLiveActive;
	if (bJustActivated)
	{
		if (!LiveGlassMID)
		{
			UMaterialInterface* ParentMat = RestingGlassMaterial ? RestingGlassMaterial.Get() : Mesh->GetMaterial(0);
			if (!ParentMat)
			{
				return;
			}
			RestingGlassMaterial = ParentMat;
			LiveGlassMID = UMaterialInstanceDynamic::Create(ParentMat, this);
		}
		if (!LiveGlassMID)
		{
			return;
		}
		Mesh->SetMaterial(0, LiveGlassMID);
		LiveGlassMID->SetScalarParameterValue(TEXT("LiveAlpha"), 1.0f);
		bLiveActive = true;
	}

	const FVector Scale = Mesh->GetComponentScale().GetAbs();
	const double WorldW = WidthCm * Scale.Y;
	const double WorldH = HeightCm * Scale.Z;
	if (WorldW <= UE_SMALL_NUMBER || WorldH <= UE_SMALL_NUMBER)
	{
		DeactivateLiveView();
		return;
	}

	// Identical off-axis planar reflection math as UTavernMirrorReflectionComponent
	const FVector CaptureRight = FVector::CrossProduct(FVector::UpVector, Normal).GetSafeNormal();
	const FVector CaptureUp = FVector::CrossProduct(Normal, CaptureRight);

	if (bJustActivated || bResourcesCreated || !GlassTf.Equals(LastGlassTransform))
	{
		LastGlassTransform = GlassTf;
		LiveGlassMID->SetTextureParameterValue(TEXT("MirrorRT"), SilhouetteRT);
		LiveGlassMID->SetVectorParameterValue(TEXT("MirrorCenter"), FLinearColor(Center.X, Center.Y, Center.Z, 1.0f));
		LiveGlassMID->SetVectorParameterValue(TEXT("MirrorRight"), FLinearColor(-CaptureRight.X, -CaptureRight.Y, -CaptureRight.Z, 0.0f));
		LiveGlassMID->SetVectorParameterValue(TEXT("MirrorSize"), FLinearColor(WorldW, WorldH, 0.0f, 1.0f));
	}

	const double EyeDistance = FMath::Max(15.0, FVector::DotProduct(EyeLoc - Center, Normal));
	const FVector VirtualEye = EyeLoc - (2.0 * EyeDistance) * Normal;
	const double RefDepthCm = 2.0 * EyeDistance;
	const double MaxDepthCm = FMath::Clamp(RefDepthCm + 420.0, 520.0, 1600.0);

	LiveGlassMID->SetScalarParameterValue(TEXT("RefDepth"), static_cast<float>(RefDepthCm));
	LiveGlassMID->SetScalarParameterValue(TEXT("MaxDepth"), static_cast<float>(MaxDepthCm));

	CaptureComp->MaxViewDistanceOverride = static_cast<float>(MaxDepthCm + 120.0);
	const FVector EyeToCenter = Center - VirtualEye;
	const double CenterX = FVector::DotProduct(EyeToCenter, CaptureRight);
	const double CenterY = FVector::DotProduct(EyeToCenter, CaptureUp);

	CaptureComp->bUseCustomProjectionMatrix = true;
	CaptureComp->CustomProjectionMatrix = FMatrix(
		FPlane(2.0 * EyeDistance / WorldW, 0.0, 0.0, 0.0),
		FPlane(0.0, 2.0 * EyeDistance / WorldH, 0.0, 0.0),
		FPlane(-2.0 * CenterX / WorldW, -2.0 * CenterY / WorldH, 0.0, 1.0),
		FPlane(0.0, 0.0, EyeDistance, 0.0));
	CaptureComp->bOverride_CustomNearClippingPlane = true;
	CaptureComp->CustomNearClippingPlane = static_cast<float>(EyeDistance);

	const double Aspect = static_cast<double>(SilhouetteRT->SizeX) / static_cast<double>(SilhouetteRT->SizeY);
	const double HalfX = (FMath::Abs(CenterX) + 0.5 * WorldW) / EyeDistance;
	const double HalfY = (FMath::Abs(CenterY) + 0.5 * WorldH) / EyeDistance;
	const double HalfTangent = FMath::Max(HalfX / FMath::Min(1.0, Aspect), HalfY * FMath::Max(1.0, Aspect));
	CaptureComp->FOVAngle = static_cast<float>(FMath::RadiansToDegrees(2.0 * FMath::Atan(HalfTangent)));
	CaptureComp->SetWorldLocationAndRotation(VirtualEye, Normal.Rotation());

	CollectPlayerSilhouettePrimitives(World, LocalPawn, Center);
	if (!CaptureComp->ShowOnlyComponents.IsEmpty())
	{
		CaptureComp->CaptureScene();
	}
}

void UEerieMirrorReflectionComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	ReleaseCaptureResources();
	Super::EndPlay(EndPlayReason);
}

void UEerieMirrorReflectionComponent::OnComponentDestroyed(bool bDestroyingHierarchy)
{
	if (CaptureComp || SilhouetteRT || ActiveMirrorBody.IsValid() || bLiveActive)
	{
		ReleaseCaptureResources();
	}
	Super::OnComponentDestroyed(bDestroyingHierarchy);
}
