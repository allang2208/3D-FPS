#include "FPSThrowableComponent.h"
#include "ThrowableTypes.h"
#include "XM108ExplosionFX.h"
#include "XM108FragProjectile.h"

#include "../../FPSGAMECharacter.h"
#include "../../FPSGAMEPlayerController.h"
#include "../../Combat/FPSAttackQuery.h"
#include "../../Combat/RangedAttackQuery.h"
#include "../../Items/FPSPotionUseComponent.h"
#include "../../Fishing/FishingComponent.h"
#include "../../Monsters/FPSCombatHealthComponent.h"
#include "../../Monsters/MonsterCombatComponent.h"
#include "../../Movement/HorseRiderComponent.h"
#include "../../Multiplayer/ColdSteelAuthorityContext.h"
#include "../../Multiplayer/ColdSteelPlayerState.h"
#include "../../Skills/FPSMagicPreview.h"
#include "../../UI/ColdSteelHUDWidget.h"
#include "../../UI/ColdSteelInventoryTypes.h"
#include "../../UI/ColdSteelStatusModel.h"
#include "../../WorldGeneration/VillageOilCarry.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/LineBatchComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace
{
constexpr float StowLowerSeconds       = 0.13f;
constexpr float StowRaiseSeconds       = 0.16f;
constexpr float TapQuickThrowThreshold = 0.24f;
constexpr float AimPreviewShowDelay    = 0.15f;
constexpr float EarlyReleaseMinPinTime = 0.56f;
constexpr float PinStrainStartTime     = 0.308f; // Syncs S_XM108_PinPull's 0.140s scrape->snap peak to exact t=0.448s break-free!
constexpr float PinBreakFreeWallTime   = 0.448f; // Exact wall time where MapPinPullClipTime hits DrawPinDetachTime (0.400s)!

const FVector BaseArmsRelLocation(0.f, 0.f, 4.5f);
const FRotator BaseArmsRelRotation(0.f, 90.f, 0.f);

/**
 * C1-continuous monotonic COD tactile pin-pull time warp ("卡肉蓄力 -> 保险栓弹脱"):
 * - [0.000, 0.3435]: 1.00x crisp raise & finger hook engagement
 * - [0.3435, 0.3675]: rapid resistance bite (1.00x -> 0.20x) as bent steel cotter pin legs lock against bore
 * - [0.3675, 0.4220]: 54.5 ms heavy 0.20x resistance hitch ("卡肉吃劲" tension peak)
 * - [0.4220, 0.4480]: explosive snap-free burst (0.20x -> 2.20x), landing EXACTLY at clip=0.4000s @ t=0.4480s
 * - [0.4480, 0.5280]: kinetic follow-through whip (2.20x -> 1.00x), landing EXACTLY at clip=0.5280s @ t=0.5280s
 * - [0.5280, end]: 1.00x exact sync (zero drift on DrawPinPullDuration, QuickThrowRelease, or QuickThrow handoff!).
 */
float MapPinPullClipTime(float StateT)
{
	struct FKnot { float T; float V; };
	static constexpr FKnot Knots[] = {
		{ 0.2800f, 1.00f },
		{ 0.3435f, 1.00f },
		{ 0.3675f, 0.20f },
		{ 0.4220f, 0.20f },
		{ 0.4480f, 2.20f },
		{ 0.5280f, 1.00f },
	};
	constexpr int32 NumKnots = UE_ARRAY_COUNT(Knots);
	if (StateT <= Knots[0].T) return StateT;

	float ClipT = Knots[0].T;
	for (int32 I = 0; I < NumKnots - 1; ++I)
	{
		const float A = Knots[I].T;
		const float B = Knots[I + 1].T;
		const float Va = Knots[I].V;
		const float Vb = Knots[I + 1].V;
		const float L = B - A;
		if (StateT <= B)
		{
			const float U = FMath::Clamp((StateT - A) / L, 0.f, 1.f);
			const float Integral = L * (0.5f * (Va + Vb) * U + 0.5f * (Va - Vb) * FMath::Sin(PI * U) / PI);
			return ClipT + Integral;
		}
		ClipT += 0.5f * (Va + Vb) * L;
	}
	return ClipT + (StateT - Knots[NumKnots - 1].T);
}

// The authored cancel reverses the draw with 1 - smoothstep(u). Match
// the currently sampled draw frame, including its resistance time warp.
float CancelTimeFromPull(float DrawClipTime)
{
	const float Progress = FMath::Clamp(DrawClipTime / ThrowableAssets::DrawPinPullDuration, 0.f, 1.f);
	return ThrowableAssets::CancelDuration * (0.5f - FMath::Sin(FMath::Asin(2.f * Progress - 1.f) / 3.f));
}

// A single small tension pulse, with zero slope at both ends. Keep it below
// the sampling limit even at 30 fps. The authored arms already supply the pull.
float PinTensionPulse(float U)
{
	const float Envelope = FMath::Square(FMath::Sin(PI * U));
	return Envelope * FMath::Sin(2.f * PI * U);
}

void EvaluatePinPullViewmodelKinetics(float StateT, FVector& OutCamOff, FRotator& OutCamTilt)
{
	OutCamOff = FVector::ZeroVector;
	OutCamTilt = FRotator::ZeroRotator;
	if (StateT <= PinStrainStartTime || StateT >= EarlyReleaseMinPinTime) return;

	const float Load = FMath::SmoothStep(PinStrainStartTime, PinBreakFreeWallTime, StateT);
	const float EaseOff = FMath::SmoothStep(PinBreakFreeWallTime, PinBreakFreeWallTime + 0.075f, StateT);
	const float Pulse = PinTensionPulse(FMath::Min(1.f, (StateT - PinStrainStartTime) / (PinBreakFreeWallTime - PinStrainStartTime)));
	const float Brace = Load * (1.f - EaseOff) + 0.065f * Pulse;
	// Return to neutral before the earliest release transition. No residual
	// camera-space offset to drop when the player lets go during the pull.
	const float Kick = FMath::SmoothStep(PinBreakFreeWallTime, PinBreakFreeWallTime + 0.048f, StateT)
		* (1.f - FMath::SmoothStep(PinBreakFreeWallTime + 0.048f, EarlyReleaseMinPinTime, StateT));
	OutCamOff = FVector(-0.42f, 0.24f, -0.16f) * Brace + FVector(0.28f, 0.44f, 0.26f) * Kick;
	OutCamTilt = FRotator(0.42f, 0.28f, -0.92f) * Brace + FRotator(-0.50f, 0.33f, 0.88f) * Kick;
}

enum class EThirdPersonThrowEvent : uint8
{
	BeginDraw       = 0,
	Release         = 1,
	Cancel          = 2,
	HandheldEquip   = 3,
	HandheldHolster = 4,
};

const FColdSteelItem* FindFirstOwnedThrowable(const UColdSteelStatusModel& Model, const FString& PreferredDef = FString())
{
	const FColdSteelItem* BagMatch = nullptr;
	const FColdSteelItem* CompMatch = nullptr;
	for (const FColdSteelItem& Item : Model.Snapshot().Items)
	{
		if (!ThrowableAssets::IsThrowableDefinition(Item.Definition)) continue;
		if (!PreferredDef.IsEmpty() && Item.Definition != PreferredDef) continue;
		if (Item.Count <= 0) continue;
		if (Item.Place == 0)
		{
			BagMatch = &Item;
			break;
		}
		if (Item.Place == ColdSteelInventory::ColdSteelCompartment::Place && !CompMatch)
		{
			CompMatch = &Item;
		}
	}
	return BagMatch ? BagMatch : CompMatch;
}

void DrawPreviewRing(
	ULineBatchComponent* Lines,
	const FVector& ImpactPoint,
	const FVector& ImpactNormal,
	float RadiusCm,
	const FLinearColor& Color,
	float Thickness,
	bool bDrawCross)
{
	if (!Lines) return;
	const FVector N = ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	FVector X, Y;
	N.FindBestAxisVectors(X, Y);
	const FVector Center = ImpactPoint + N * 2.5f;
	constexpr int32 Segments = 24;
	for (int32 I = 0; I < Segments; ++I)
	{
		const float A = (2.f * PI * I) / Segments;
		const float B = (2.f * PI * (I + 1)) / Segments;
		Lines->DrawLine(
			Center + (X * FMath::Cos(A) + Y * FMath::Sin(A)) * RadiusCm,
			Center + (X * FMath::Cos(B) + Y * FMath::Sin(B)) * RadiusCm,
			Color, 0, Thickness, 0.f);
	}
	if (bDrawCross)
	{
		const float Arm = RadiusCm * 0.42f;
		Lines->DrawLine(Center - X * Arm, Center + X * Arm, Color, 0, Thickness * 0.85f, 0.f);
		Lines->DrawLine(Center - Y * Arm, Center + Y * Arm, Color, 0, Thickness * 0.85f, 0.f);
	}
}
} // namespace

// ============================================================================
// COD-Style 2-Stage Tactical Pin-Pull Camera Shakes (Client Local Owner Only)
// ============================================================================

UThrowablePinStrainCameraShake::UThrowablePinStrainCameraShake(const FObjectInitializer& Initializer)
	: Super(Initializer)
{
	bSingleInstance = true;
	SetRootShakePattern(CreateDefaultSubobject<UThrowablePinStrainShakePattern>(TEXT("ThrowablePinStrainPattern")));
}

void UThrowablePinStrainShakePattern::GetShakePatternInfoImpl(FCameraShakeInfo& Info) const
{
	Info.Duration = FCameraShakeDuration(0.15f);
	Info.BlendIn = 0.02f;
	Info.BlendOut = 0.02f;
}

void UThrowablePinStrainShakePattern::UpdateShakePatternImpl(
	const FCameraShakePatternUpdateParams& Params,
	FCameraShakePatternUpdateResult& Result)
{
	Age += Params.DeltaTime;
	const float U = FMath::Clamp(Age / 0.15f, 0.f, 1.f);
	const float Ramp = FMath::SmoothStep(0.f, 0.70f, U) * (1.f - FMath::SmoothStep(0.70f, 1.f, U));
	Result.Rotation = FRotator(0.085f, 0.045f, -0.16f) * Ramp;
	Result.Location = FVector(-0.08f, 0.025f, -0.035f) * Ramp;
	Result.FOV = -0.12f * Ramp;
}

UThrowablePinPullCameraShake::UThrowablePinPullCameraShake(const FObjectInitializer& Initializer)
	: Super(Initializer)
{
	bSingleInstance = false;
	SetRootShakePattern(CreateDefaultSubobject<UThrowablePinPullShakePattern>(TEXT("ThrowablePinPullSnapPattern")));
}

void UThrowablePinPullShakePattern::GetShakePatternInfoImpl(FCameraShakeInfo& Info) const
{
	Info.Duration = FCameraShakeDuration(0.28f);
	Info.BlendIn = 0.004f;
	Info.BlendOut = 0.09f;
}

void UThrowablePinPullShakePattern::UpdateShakePatternImpl(
	const FCameraShakePatternUpdateParams& Params,
	FCameraShakePatternUpdateResult& Result)
{
	Age += Params.DeltaTime;
	const float Snap = FMath::SmoothStep(0.f, 0.055f, Age) * (1.f - FMath::SmoothStep(0.055f, 0.25f, Age));
	Result.Rotation = FRotator(-0.26f, -0.21f, 0.42f) * Snap;
	Result.Location = FVector(-0.12f, -0.10f, -0.07f) * Snap;
	Result.FOV = 0.18f * Snap;
}

// ============================================================================
// UThrowableArmsMeshComponent (Smooth Local-Space Bone Crossfade + Rigid Grip-Lock)
// ============================================================================

void UThrowableArmsMeshComponent::CacheGripBones()
{
	USkeletalMesh* Mesh = GetSkeletalMeshAsset();
	if (!Mesh || CachedGripMesh.Get() == Mesh) return;
	CachedGripMesh = Mesh;
	const FReferenceSkeleton& Ref = Mesh->GetRefSkeleton();
	HandRBoneIndex = Ref.FindBoneIndex(TEXT("hand_r"));
	WeaponBoneIndex = Ref.FindBoneIndex(TEXT("WPN_root"));
	// Discard stale blend snapshot if ModularOutfit swapped the arms skeletal mesh mid-transition
	if (BlendFromLocal.Num() != Ref.GetNum())
	{
		ClearPoseBlend();
	}
}

void UThrowableArmsMeshComponent::CapturePoseBlend(float DurationSeconds)
{
	CacheGripBones();
	const USkeletalMesh* Mesh = GetSkeletalMeshAsset();
	const TArray<FTransform>& Pose = GetComponentSpaceTransforms();
	if (!Mesh || Pose.Num() != Mesh->GetRefSkeleton().GetNum())
	{
		ClearPoseBlend();
		return;
	}
	const FReferenceSkeleton& Ref = Mesh->GetRefSkeleton();
	BlendFromLocal.SetNum(Pose.Num());
	for (int32 I = 0; I < Pose.Num(); ++I)
	{
		const int32 Parent = Ref.GetParentIndex(I);
		BlendFromLocal[I] = (Parent >= 0) ? Pose[I].GetRelativeTransform(Pose[Parent]) : Pose[I];
	}
	BlendElapsed = 0.f;
	BlendDuration = FMath::Max(0.01f, DurationSeconds);
}

void UThrowableArmsMeshComponent::AdvancePoseBlend(float DeltaSeconds)
{
	if (BlendDuration <= 0.f) return;
	BlendElapsed += FMath::Max(0.f, DeltaSeconds);
	if (BlendElapsed >= BlendDuration)
	{
		ClearPoseBlend();
	}
}

void UThrowableArmsMeshComponent::ClearPoseBlend()
{
	BlendFromLocal.Reset();
	BlendElapsed = 0.f;
	BlendDuration = 0.f;
}

void UThrowableArmsMeshComponent::FinalizeBoneTransform()
{
	CacheGripBones();
	if (const USkeletalMesh* Mesh = GetSkeletalMeshAsset())
	{
		TArray<FTransform>& Pose = GetEditableComponentSpaceTransforms();
		const FReferenceSkeleton& Ref = Mesh->GetRefSkeleton();
		if (Pose.Num() == Ref.GetNum())
		{
			if (BlendDuration > 0.f && BlendFromLocal.Num() == Pose.Num())
			{
				const float X = FMath::Clamp(BlendElapsed / FMath::Max(0.01f, BlendDuration), 0.f, 1.f);
				const float Alpha = X * X * X * (X * (X * 6.f - 15.f) + 10.f);

				TArray<FTransform> CurLocal;
				CurLocal.SetNumUninitialized(Pose.Num());
				for (int32 I = 0; I < Pose.Num(); ++I)
				{
					const int32 Parent = Ref.GetParentIndex(I);
					CurLocal[I] = (Parent >= 0) ? Pose[I].GetRelativeTransform(Pose[Parent]) : Pose[I];
				}
				for (int32 I = 0; I < Pose.Num(); ++I)
				{
					const FTransform Blended(
						FQuat::Slerp(BlendFromLocal[I].GetRotation(), CurLocal[I].GetRotation(), Alpha),
						FMath::Lerp(BlendFromLocal[I].GetLocation(), CurLocal[I].GetLocation(), Alpha),
						FMath::Lerp(BlendFromLocal[I].GetScale3D(), CurLocal[I].GetScale3D(), Alpha));
					const int32 Parent = Ref.GetParentIndex(I);
					Pose[I] = (Parent >= 0) ? (Blended * Pose[Parent]) : Blended;
				}
			}

			// Rigid hand_r -> WPN_root grip-lock (same principle as UKukriArmsMeshComponent):
			// WPN_root is parented under root -> ik_hand_gun rather than hand_r, so without re-imposing
			// the exact authored palm seat after sampling & crossfading, separate-chain compression and
			// transition interpolation cause XM-108 to float or swim inside the right hand.
			if (bLockWeaponToHand
				&& Pose.IsValidIndex(HandRBoneIndex)
				&& Pose.IsValidIndex(WeaponBoneIndex))
			{
				const FVector HandScale = Pose[HandRBoneIndex].GetScale3D();
				const FVector InvScale(
					FMath::IsNearlyZero(HandScale.X) ? 0.01f : (1.f / HandScale.X),
					FMath::IsNearlyZero(HandScale.Y) ? 0.01f : (1.f / HandScale.Y),
					FMath::IsNearlyZero(HandScale.Z) ? 0.01f : (1.f / HandScale.Z));
				const FTransform HandToWeapon(
					ThrowableAssets::FragHandRelativeRotation.GetNormalized(),
					ThrowableAssets::FragHandRelativeLocation * InvScale,
					FVector::OneVector);
				Pose[WeaponBoneIndex] = HandToWeapon * Pose[HandRBoneIndex];
			}
		}
	}
	Super::FinalizeBoneTransform();
}

// ============================================================================
// UFPSThrowableComponent
// ============================================================================

UFPSThrowableComponent::UFPSThrowableComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false;
	PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
	SetIsReplicatedByDefault(true);
}

void UFPSThrowableComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UFPSThrowableComponent, bRepHandheldVisual);
	DOREPLIFETIME(UFPSThrowableComponent, RepHandheldKind);
	DOREPLIFETIME(UFPSThrowableComponent, bRepThrowActive);
}

void UFPSThrowableComponent::BeginPlay()
{
	Super::BeginPlay();
	AddTickPrerequisiteActor(GetOwner());
	if (auto* Fish = GetOwner()->FindComponentByClass<UFishingComponent>())
	{
		AddTickPrerequisiteComponent(Fish);
	}

	// Dedicated server only handles authority reservation, inventory consumption & projectile spawn — zero visual assets!
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}

	// Async preload 1P animations (V13 throw + V14 handheld locomotion), XM-108 meshes, VFX, and audio
	TArray<FSoftObjectPath> Paths;
	ThrowableAssets::GatherAssetPaths(Paths, true);
	AssetLoadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
		Paths,
		FStreamableDelegate::CreateWeakLambda(this, [this]()
		{
			EnsureVisualAssetsLoaded();
			if (bRepHandheldVisual != 0 || bRepThrowActive != 0)
			{
				OnRep_RemoteVisualState();
			}
		}));

	if (bRepHandheldVisual != 0 || bRepThrowActive != 0)
	{
		OnRep_RemoteVisualState();
	}
}

void UFPSThrowableComponent::EndPlay(const EEndPlayReason::Type Reason)
{
	Cancel(true);
	ClearTrajectoryPreview();
	if (TrajectoryLines)
	{
		TrajectoryLines->DestroyComponent();
		TrajectoryLines = nullptr;
	}
	if (RemoteHeldMesh)
	{
		RemoteHeldMesh->DestroyComponent();
		RemoteHeldMesh = nullptr;
	}
	AssetLoadHandle.Reset();
	Super::EndPlay(Reason);
}

bool UFPSThrowableComponent::BlocksWeaponAttack(const AActor* Pawn)
{
	const auto* Comp = Pawn ? Pawn->FindComponentByClass<UFPSThrowableComponent>() : nullptr;
	return Comp && Comp->IsActive();
}

bool UFPSThrowableComponent::IsStowingEquipment(const AActor* Pawn)
{
	const auto* Comp = Pawn ? Pawn->FindComponentByClass<UFPSThrowableComponent>() : nullptr;
	return Comp && (Comp->IsActive() || Comp->bRepHandheldVisual != 0 || Comp->bRepThrowActive != 0);
}

bool UFPSThrowableComponent::IsBlockingOtherHandActions(const AActor* Pawn)
{
	const auto* Comp = Pawn ? Pawn->FindComponentByClass<UFPSThrowableComponent>() : nullptr;
	if (!Comp || !Comp->IsActive()) return false;
	// Peaceful handheld idle/draw/holster yields freely to skills, magic, potions, and other hand actions!
	if (Comp->IsHandheldIdle() || Comp->State == EThrowableState::HeldHolstering || Comp->State == EThrowableState::RestoringWeapon)
	{
		return false;
	}
	return true;
}

bool UFPSThrowableComponent::DropHandheldForOtherAction(AActor* Pawn)
{
	auto* Comp = Pawn ? Pawn->FindComponentByClass<UFPSThrowableComponent>() : nullptr;
	if (!Comp) return false;
	if (Comp->IsHandheldIdle() || Comp->State == EThrowableState::HeldHolstering || Comp->State == EThrowableState::RestoringWeapon)
	{
		if (Comp->bHandheldMode)
		{
			Comp->bHandheldMode = false;
			Comp->bPendingEquipHandheld = false;
			Comp->ServerSetHandheldVisual(false, Comp->ActiveThrowableKind);
		}
		Comp->FinishAndReset();
		return true;
	}
	return false;
}

bool UFPSThrowableComponent::BlocksSprint(const AActor* Pawn)
{
	const auto* Comp = Pawn ? Pawn->FindComponentByClass<UFPSThrowableComponent>() : nullptr;
	return Comp && Comp->IsPinPullOrThrowing();
}

bool UFPSThrowableComponent::IsPinPullOrThrowing() const
{
	return State == EThrowableState::DrawingPin
		|| State == EThrowableState::Cooking
		|| State == EThrowableState::Releasing
		|| State == EThrowableState::QuickThrowing
		|| State == EThrowableState::Cancelling;
}

float UFPSThrowableComponent::GetCookRemainingSeconds() const
{
	if (!IsCooking()) return -1.f;
	return FMath::Max(0.f, ActiveFuseDuration - CookElapsed);
}

bool UFPSThrowableComponent::GetFuseCountdown(float& OutRemainingSeconds, float& OutTotalSeconds) const
{
	if (!bPinDetached || bProjectileReleased) return false;
	if (State != EThrowableState::DrawingPin && State != EThrowableState::Cooking && State != EThrowableState::Releasing)
	{
		return false;
	}
	OutTotalSeconds = FMath::Max(0.1f, ActiveFuseDuration);
	OutRemainingSeconds = FMath::Clamp(ActiveFuseDuration - CookElapsed, 0.f, OutTotalSeconds);
	return true;
}

bool UFPSThrowableComponent::EnsureVisualAssetsLoaded()
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return false;

	if (!AnimDrawPinPull)   AnimDrawPinPull   = LoadObject<UAnimSequence>(nullptr, ThrowableAssets::AnimFragDrawPinPull);
	if (!AnimCookIdle)      AnimCookIdle      = LoadObject<UAnimSequence>(nullptr, ThrowableAssets::AnimFragCookIdle);
	if (!AnimRelease)       AnimRelease       = LoadObject<UAnimSequence>(nullptr, ThrowableAssets::AnimFragRelease);
	if (!AnimQuickThrow)    AnimQuickThrow    = LoadObject<UAnimSequence>(nullptr, ThrowableAssets::AnimFragQuickThrow);
	if (!AnimCancel)        AnimCancel        = LoadObject<UAnimSequence>(nullptr, ThrowableAssets::AnimFragCancel);
	if (!AnimHeldDraw)      AnimHeldDraw      = LoadObject<UAnimSequence>(nullptr, ThrowableAssets::AnimFragHeldDraw);
	if (!AnimHeldIdle)      AnimHeldIdle      = LoadObject<UAnimSequence>(nullptr, ThrowableAssets::AnimFragHeldIdle);
	if (!AnimHeldWalk)      AnimHeldWalk      = LoadObject<UAnimSequence>(nullptr, ThrowableAssets::AnimFragHeldWalk);
	if (!AnimHeldSprint)    AnimHeldSprint    = LoadObject<UAnimSequence>(nullptr, ThrowableAssets::AnimFragHeldSprint);
	if (!AnimHeldHolster)   AnimHeldHolster   = LoadObject<UAnimSequence>(nullptr, ThrowableAssets::AnimFragHeldHolster);
	if (!MeshFull)              MeshFull              = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshXM108Full);
	if (!MeshBody)              MeshBody              = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshXM108Body);
	if (!MeshSpoon)             MeshSpoon             = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshXM108Spoon);
	if (!MeshPinRing)           MeshPinRing           = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshXM108PinRing);
	if (!MeshPinRingFinger)     MeshPinRingFinger     = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshXM108PinRingFinger);
	if (!MeshM440Full)          MeshM440Full          = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshM440Full);
	if (!MeshM440Body)          MeshM440Body          = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshM440Body);
	if (!MeshM440Spoon)         MeshM440Spoon         = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshM440Spoon);
	if (!MeshM440PinRing)       MeshM440PinRing       = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshM440PinRing);
	if (!MeshM440PinRingFinger) MeshM440PinRingFinger = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshM440PinRingFinger);
	if (!MeshM84XFull)          MeshM84XFull          = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshM84XFull);
	if (!MeshM84XBody)          MeshM84XBody          = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshM84XBody);
	if (!MeshM84XSpoon)         MeshM84XSpoon         = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshM84XSpoon);
	if (!MeshM84XPinRing)       MeshM84XPinRing       = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshM84XPinRing);
	if (!MeshM84XPinRingFinger) MeshM84XPinRingFinger = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshM84XPinRingFinger);
	if (!SoundPinPull)          SoundPinPull          = LoadObject<USoundBase>(nullptr, ThrowableAssets::SoundPinPull);
	if (!SoundSpoonPing)        SoundSpoonPing        = LoadObject<USoundBase>(nullptr, ThrowableAssets::SoundSpoonPing);
	if (!SoundThrowWhoosh)      SoundThrowWhoosh      = LoadObject<USoundBase>(nullptr, ThrowableAssets::SoundThrowWhoosh);

	return AnimDrawPinPull && AnimCookIdle && AnimRelease && AnimQuickThrow && AnimCancel
		&& AnimHeldDraw && AnimHeldIdle && AnimHeldWalk && AnimHeldSprint && AnimHeldHolster && (MeshBody || MeshM440Body || MeshM84XBody);
}

void UFPSThrowableComponent::BuildFirstPersonRig()
{
	if (ThrowableArms || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
	auto* Camera = GetOwner() ? GetOwner()->FindComponentByClass<UCameraComponent>() : nullptr;
	if (!Camera) return;

	USkeletalMesh* ArmsAsset = LoadObject<USkeletalMesh>(nullptr, ThrowableAssets::ArmsMeshPath);
	if (!ArmsAsset) return;

	ThrowableArms = NewObject<UThrowableArmsMeshComponent>(GetOwner(), TEXT("ThrowableFirstPersonArms"));
	GetOwner()->AddInstanceComponent(ThrowableArms);
	ThrowableArms->SetupAttachment(Camera);
	ThrowableArms->SetRelativeLocation(BaseArmsRelLocation);
	ThrowableArms->SetRelativeRotation(BaseArmsRelRotation);
	ThrowableArms->SetSkeletalMesh(ArmsAsset);
	ThrowableArms->SetAnimationMode(EAnimationMode::AnimationSingleNode);
	ThrowableArms->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	ThrowableArms->SetGenerateOverlapEvents(false);
	ThrowableArms->SetCanEverAffectNavigation(false);
	ThrowableArms->SetCastShadow(false);
	ThrowableArms->SetOnlyOwnerSee(true);
	ThrowableArms->bReceivesDecals = false;
	ThrowableArms->SetVisibleInRayTracing(false);
	ThrowableArms->bAffectDistanceFieldLighting = false;
	ThrowableArms->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	// Inherit ModularOutfit "FrostArms" gloves/sleeves/bare skin seamlessly!
	ThrowableArms->ComponentTags.AddUnique(TEXT("PreloadModularOutfit"));
	ThrowableArms->SetVisibility(false, true);
	ThrowableArms->RegisterComponent();
	// Single clock: UFPSThrowableComponent drives all clip sampling in TG_PostUpdateWork; mesh never ticks itself!
	ThrowableArms->SetComponentTickEnabled(false);

	auto MakePart = [&](const TCHAR* CompName, USceneComponent* Parent, FName SocketName, const FVector& RelLoc, const FQuat& RelRot, const FVector& RelScale) -> UStaticMeshComponent*
	{
		auto* Part = NewObject<UStaticMeshComponent>(GetOwner(), CompName);
		GetOwner()->AddInstanceComponent(Part);
		Part->SetupAttachment(Parent, SocketName);
		Part->SetMobility(EComponentMobility::Movable);
		Part->SetRelativeTransform(FTransform(RelRot, RelLoc, RelScale));
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetGenerateOverlapEvents(false);
		Part->SetCanEverAffectNavigation(false);
		Part->SetCastShadow(false);
		Part->SetOnlyOwnerSee(true);
		Part->bReceivesDecals = false;
		Part->SetVisibleInRayTracing(false);
		Part->bAffectDistanceFieldLighting = false;
		Part->SetVisibility(false);
		Part->RegisterComponent();
		return Part;
	};

	// WPN_root & index_03_l carry SK_FrostSword_Arms' 100x import scale -> 0.01f gives exact 1.0x world scale (matching KukriEquipment.cpp)!
	HeldBody = MakePart(TEXT("ThrowableHeldBody"), ThrowableArms, TEXT("WPN_root"),
		FVector::ZeroVector, FQuat::Identity, FVector(0.01f));
	// Spoon and PinRing sit cleanly at Body origin (identical CAD origin!) until detachment
	HeldSpoon = MakePart(TEXT("ThrowableHeldSpoon"), HeldBody, NAME_None, FVector::ZeroVector, FQuat::Identity, FVector::OneVector);
	HeldPinRingOnBody = MakePart(TEXT("ThrowableHeldPinRing"), HeldBody, NAME_None, FVector::ZeroVector, FQuat::Identity, FVector::OneVector);
	// Detached PinRing rides left index finger tip smoothly from pin_detach -> pin_clear!
	HeldPinRingOnFinger = MakePart(TEXT("ThrowableHeldPinFinger"), ThrowableArms, TEXT("index_03_l"),
		FVector(0.008f, 0.002f, 0.f), FQuat::Identity, FVector(0.01f));

	if (MeshBody) HeldBody->SetStaticMesh(MeshBody);
	if (MeshSpoon) HeldSpoon->SetStaticMesh(MeshSpoon);
	if (MeshPinRing) HeldPinRingOnBody->SetStaticMesh(MeshPinRing);
	if (MeshPinRingFinger) HeldPinRingOnFinger->SetStaticMesh(MeshPinRingFinger);
}

void UFPSThrowableComponent::ApplyVisualsForDefinition(const FString& Definition)
{
	const EThrowableKind Kind = ThrowableAssets::GetThrowableKind(Definition);
	ActiveThrowableKind = static_cast<uint8>(Kind);

	UStaticMesh* WantBody      = MeshBody;
	UStaticMesh* WantSpoon     = MeshSpoon;
	UStaticMesh* WantPin       = MeshPinRing;
	UStaticMesh* WantPinFinger = MeshPinRingFinger;
	if (Kind == EThrowableKind::Incendiary)
	{
		if (MeshM440Body)          WantBody      = MeshM440Body;
		if (MeshM440Spoon)         WantSpoon     = MeshM440Spoon;
		if (MeshM440PinRing)       WantPin       = MeshM440PinRing;
		if (MeshM440PinRingFinger) WantPinFinger = MeshM440PinRingFinger;
	}
	else if (Kind == EThrowableKind::Stun)
	{
		if (MeshM84XBody)          WantBody      = MeshM84XBody;
		if (MeshM84XSpoon)         WantSpoon     = MeshM84XSpoon;
		if (MeshM84XPinRing)       WantPin       = MeshM84XPinRing;
		if (MeshM84XPinRingFinger) WantPinFinger = MeshM84XPinRingFinger;
	}

	if (HeldBody && WantBody && HeldBody->GetStaticMesh() != WantBody)
	{
		HeldBody->SetStaticMesh(WantBody);
	}
	if (HeldSpoon && WantSpoon && HeldSpoon->GetStaticMesh() != WantSpoon)
	{
		HeldSpoon->SetStaticMesh(WantSpoon);
	}
	if (HeldPinRingOnBody && WantPin && HeldPinRingOnBody->GetStaticMesh() != WantPin)
	{
		HeldPinRingOnBody->SetStaticMesh(WantPin);
	}
	if (HeldPinRingOnFinger && WantPinFinger && HeldPinRingOnFinger->GetStaticMesh() != WantPinFinger)
	{
		HeldPinRingOnFinger->SetStaticMesh(WantPinFinger);
	}
}

void UFPSThrowableComponent::BeginEquipmentStow()
{
	RestoreEquipment();
	auto* Camera = GetOwner() ? GetOwner()->FindComponentByClass<UCameraComponent>() : nullptr;
	if (!Camera) return;

	if (!EquipmentPivot)
	{
		EquipmentPivot = NewObject<USceneComponent>(GetOwner(), TEXT("ThrowableEquipmentStow"));
		GetOwner()->AddInstanceComponent(EquipmentPivot);
		EquipmentPivot->SetupAttachment(Camera);
		EquipmentPivot->RegisterComponent();
	}

	TInlineComponentArray<UPrimitiveComponent*> Parts(GetOwner());
	for (UPrimitiveComponent* Part : Parts)
	{
		if (!Part || !Part->bOnlyOwnerSee) continue;
		if (Part == ThrowableArms || Part == HeldBody || Part == HeldSpoon || Part == HeldPinRingOnBody || Part == HeldPinRingOnFinger)
			continue;
		USceneComponent* Root = Part;
		while (Root->GetAttachParent() && Root->GetAttachParent() != Camera)
			Root = Root->GetAttachParent();
		if (Root == Camera || Root->GetAttachParent() != Camera || Root == EquipmentPivot || Root == ThrowableArms)
			continue;
		if (EquipmentRoots.ContainsByPredicate([Root](const FEquipmentRoot& E) { return E.Root.Get() == Root; }))
			continue;

		FEquipmentRoot Entry;
		Entry.Root = Root;
		Entry.Parent = Camera;
		Entry.Socket = Root->GetAttachSocketName();
		EquipmentRoots.Add(Entry);
		Root->AttachToComponent(EquipmentPivot, FAttachmentTransformRules::KeepRelativeTransform);
	}
}

void UFPSThrowableComponent::BeginEquipmentFrame()
{
	if (EquipmentPivot && !EquipmentRoots.IsEmpty())
	{
		EquipmentPivot->SetRelativeTransform(FTransform::Identity);
	}
}

void UFPSThrowableComponent::RestoreEquipment()
{
	BeginEquipmentFrame();
	for (const FEquipmentRoot& Entry : EquipmentRoots)
	{
		if (Entry.Root.IsValid() && Entry.Parent.IsValid() && Entry.Root->GetAttachParent() == EquipmentPivot)
		{
			Entry.Root->AttachToComponent(Entry.Parent.Get(), FAttachmentTransformRules::KeepRelativeTransform, Entry.Socket);
		}
	}
	EquipmentRoots.Reset();
}

void UFPSThrowableComponent::UpdateEquipmentStowVisual(float Weight)
{
	if (!EquipmentPivot) return;
	const float W = FMath::Clamp(Weight, 0.f, 1.f);
	const float Smooth = W * W * (3.f - 2.f * W);
	EquipmentPivot->SetRelativeLocation(FVector(-18.f, 0.f, -145.f) * Smooth);
	EquipmentPivot->SetRelativeScale3D(FVector(Smooth >= 0.995f ? 0.0001f : 1.f));
}

bool UFPSThrowableComponent::CanStartThrowableAction(bool bCloseInventoryIfOpen) const
{
	auto* Player = Cast<AFPSGAMECharacter>(GetOwner());
	if (!Player || !Player->IsLocallyControlled()) return false;
	if (UVillageOilCarry::IsBlockingWeaponActions(Player)) return false;
	const auto* Health = Player->FindComponentByClass<UFPSCombatHealthComponent>();
	if (!Health || Health->IsDead()) return false;
	if (Player->IsTraversing() || Player->IsDodging() || Player->IsSliding()) return false;
	if (UFPSPotionUseComponent::BlocksWeaponAttack(Player)) return false;
	if (const auto* Fish = Player->FindComponentByClass<UFishingComponent>(); Fish && (Fish->IsActivelyFishing() || Fish->IsEquipping())) return false;

	if (auto* PC = Cast<AFPSGAMEPlayerController>(Player->GetController()))
	{
		if (bCloseInventoryIfOpen && PC->GetColdSteelHUD() && PC->GetColdSteelHUD()->IsInventoryOpen())
		{
			PC->GetColdSteelHUD()->ToggleInventory();
		}
		if (AFPSGAMEPlayerController::BlocksOngoingActions(PC)) return false;
	}
	return true;
}

bool UFPSThrowableComponent::EquipHandheld(const FString& ItemId, const FString& Definition)
{
	// Closing the backpack clears UColdSteelInventoryWidget::Selected, which may be ItemId's
	// caller-owned reference storage. Copy both strings before touching the HUD!
	const FString PendingItemId = ItemId;
	const FString PendingDef = Definition;
	if (!ThrowableAssets::IsThrowableDefinition(PendingDef)) return false;

	auto* Player = Cast<AFPSGAMECharacter>(GetOwner());
	auto* Model = GetWorld() && GetWorld()->GetGameInstance() ? GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr;
	if (!Player || !Player->IsLocallyControlled() || !Model) return false;

	const FColdSteelItem* Item = Model->FindItem(PendingItemId);
	if (!Item || Item->Count <= 0 || !ThrowableAssets::IsThrowableDefinition(Item->Definition))
		return false;

	// If already holding handheld grenade cleanly, refresh item ID/mesh (supports switching XM-108 <-> M-440!) & close backpack
	if (IsHandheldIdle())
	{
		if (auto* PC = Cast<AFPSGAMEPlayerController>(Player->GetController()))
		{
			if (PC->GetColdSteelHUD() && PC->GetColdSteelHUD()->IsInventoryOpen())
			{
				PC->GetColdSteelHUD()->ToggleInventory();
			}
		}
		LocalItemId = PendingItemId;
		LocalDefinition = PendingDef;
		ApplyVisualsForDefinition(LocalDefinition);
		ActiveFuseDuration = ThrowableAssets::GetFuseSeconds(ThrowableAssets::GetThrowableKind(LocalDefinition));
		ServerSetHandheldVisual(true, ActiveThrowableKind);
		return true;
	}

	if (IsActive()) return false;
	if (!CanStartThrowableAction(true)) return false;

	const EThrowableKind PendingKind = ThrowableAssets::GetThrowableKind(PendingDef);
	if (!EnsureVisualAssetsLoaded())
	{
		Model->PostNotice(ThrowableAssets::GetDisplayName(PendingKind), TEXT("投掷物资源加载中，请稍候"));
		return false;
	}
	BuildFirstPersonRig();
	if (!ThrowableArms || !HeldBody) return false;

	Player->PrepareForConsumableUse();

	LocalItemId = PendingItemId;
	LocalDefinition = PendingDef;
	ApplyVisualsForDefinition(LocalDefinition);
	const FColdSteelItem* CurEquipped = Model->Equipped();
	HandheldEquippedWeaponId = CurEquipped ? CurEquipped->InstanceId : FString();
	HandheldEquippedWeaponSlot = Model->Snapshot().ActiveWeaponSlot;
	bHandheldMode = true;
	bPendingEquipHandheld = true;
	ActiveQuickSlot = INDEX_NONE;
	bInputHeld = false;
	bPrimaryHoldActive = false;
	bQuickThrowRequested = false;
	bPinDetached = false;
	bPinCleared = false;
	bProjectileReleased = false;
	CookElapsed = 0.f;
	InputHoldElapsed = 0.f;
	ActiveFuseDuration = ThrowableAssets::GetFuseSeconds(PendingKind);
	LastDisplayedCookDeci = -1;
	InventoryVerifyTimer = 0.f;
	ResetHandheldInertia();

	BeginEquipmentStow();
	StowWeight = 0.f;

	ServerSetHandheldVisual(true, ActiveThrowableKind);
	EnterState(EThrowableState::LoweringWeapon);
	SetComponentTickEnabled(true);
	return true;
}

bool UFPSThrowableComponent::HolsterHandheld(bool bInstant)
{
	if (!bHandheldMode || State == EThrowableState::Idle) return false;
	// Never interrupt a live released/cooking grenade via scroll wheel — only safe handheld states!
	if (IsPinPullOrThrowing()) return false;
	if (!bInstant && State == EThrowableState::HeldHolstering) return true;

	ClearTrajectoryPreview();
	bHandheldMode = false;
	bPendingEquipHandheld = false;
	ServerSetHandheldVisual(false, ActiveThrowableKind);

	if (bInstant || State == EThrowableState::LoweringWeapon || State == EThrowableState::RestoringWeapon)
	{
		FinishAndReset();
		return true;
	}

	EnterState(EThrowableState::HeldHolstering, 0.08f);
	return true;
}

bool UFPSThrowableComponent::OnQuickSlotPressed(int32 QuickIndex, const FString& ItemId, const FString& Definition)
{
	if (!ThrowableAssets::IsThrowableDefinition(Definition)) return false;

	// If already holding a throwable in hand, swap visual if needed and throw straight from hand without double-stowing!
	if (State == EThrowableState::HeldReady)
	{
		LocalItemId = ItemId;
		LocalDefinition = Definition;
		ApplyVisualsForDefinition(LocalDefinition);
		return BeginThrowFromHandheld(QuickIndex, false);
	}
	if (IsActive()) return true;

	return BeginLocalThrow(ItemId, Definition, true, QuickIndex, false);
}

bool UFPSThrowableComponent::OnQuickSlotReleased(int32 QuickIndex)
{
	if (!IsActive() || bPrimaryHoldActive || ActiveQuickSlot != QuickIndex) return false;
	bInputHeld = false;
	ClearTrajectoryPreview();

	if (State == EThrowableState::LoweringWeapon || State == EThrowableState::DrawingPin)
	{
		if (!bPinDetached && InputHoldElapsed < TapQuickThrowThreshold)
		{
			bQuickThrowRequested = true;
		}
		else
		{
			bQuickThrowRequested = false;
		}
	}
	else if (State == EThrowableState::Cooking)
	{
		EnterState(EThrowableState::Releasing, 0.08f);
	}
	return true;
}

bool UFPSThrowableComponent::BeginThrowFromHandheld(int32 TriggerQuickSlot, bool bFromPrimaryMouse)
{
	auto* Player = Cast<AFPSGAMECharacter>(GetOwner());
	auto* Model = GetWorld() && GetWorld()->GetGameInstance() ? GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr;
	if (!Player || !Player->IsLocallyControlled() || !Model) return false;
	if (State != EThrowableState::HeldReady) return false;
	if (!CanStartThrowableAction(false)) return false;

	// Verify item still exists (or resolve another stack of the same throwable definition seamlessly)
	const FColdSteelItem* Item = Model->FindItem(LocalItemId);
	if (!Item || Item->Count <= 0 || !ThrowableAssets::IsThrowableDefinition(Item->Definition))
	{
		Item = FindFirstOwnedThrowable(*Model, LocalDefinition);
		if (!Item)
		{
			HolsterHandheld(false);
			return false;
		}
		LocalItemId = Item->InstanceId;
		LocalDefinition = Item->Definition;
	}
	ApplyVisualsForDefinition(LocalDefinition);

	ActiveQuickSlot = TriggerQuickSlot;
	bPrimaryHoldActive = bFromPrimaryMouse;
	bInputHeld = true;
	bQuickThrowRequested = false;
	bPinDetached = false;
	bPinCleared = false;
	bProjectileReleased = false;
	CookElapsed = 0.f;
	InputHoldElapsed = 0.f;
	ActiveFuseDuration = ThrowableAssets::GetFuseSeconds(ThrowableAssets::GetThrowableKind(LocalDefinition));
	LastDisplayedCookDeci = -1;

	ServerBeginThrow(LocalItemId, FName(*LocalDefinition));
	// Grenade is already raised at chest height in HeldReady: skip off-screen bottom draw (0..0.115s) and
	// crossfade directly into the raised pin-grab approach so the hand never plunges downward before pulling!
	EnterState(EThrowableState::DrawingPin, 0.16f, 0.115f);
	return true;
}

bool UFPSThrowableComponent::BeginLocalThrow(
	const FString& ItemId,
	const FString& Definition,
	bool bHoldToCook,
	int32 TriggerQuickSlot,
	bool bFromPrimaryMouse)
{
	const FString PendingItemId = ItemId;
	const FString PendingDef = Definition;
	auto* Player = Cast<AFPSGAMECharacter>(GetOwner());
	auto* Model = GetWorld() && GetWorld()->GetGameInstance() ? GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr;
	if (!Player || !Player->IsLocallyControlled() || !Model) return false;

	if (IsActive()) return true;
	const FColdSteelItem* Item = Model->FindItem(PendingItemId);
	if (!Item || Item->Count <= 0 || !ThrowableAssets::IsThrowableDefinition(Item->Definition))
		return false;

	if (!CanStartThrowableAction(true)) return false;

	const EThrowableKind PendingKind = ThrowableAssets::GetThrowableKind(PendingDef);
	if (!EnsureVisualAssetsLoaded())
	{
		Model->PostNotice(ThrowableAssets::GetDisplayName(PendingKind), TEXT("投掷物资源加载中，请稍候"));
		return false;
	}
	BuildFirstPersonRig();
	if (!ThrowableArms || !HeldBody) return false;

	Player->PrepareForConsumableUse();

	LocalItemId = PendingItemId;
	LocalDefinition = PendingDef;
	ApplyVisualsForDefinition(LocalDefinition);
	bHandheldMode = false;
	bPendingEquipHandheld = false;
	ActiveQuickSlot = TriggerQuickSlot;
	bPrimaryHoldActive = bFromPrimaryMouse;
	bInputHeld = bHoldToCook;
	bQuickThrowRequested = !bHoldToCook;
	bPinDetached = false;
	bPinCleared = false;
	bProjectileReleased = false;
	CookElapsed = 0.f;
	InputHoldElapsed = 0.f;
	ActiveFuseDuration = ThrowableAssets::GetFuseSeconds(PendingKind);
	LastDisplayedCookDeci = -1;
	ResetHandheldInertia();

	BeginEquipmentStow();
	StowWeight = 0.f;

	ServerBeginThrow(LocalItemId, FName(*LocalDefinition));
	EnterState(EThrowableState::LoweringWeapon);
	SetComponentTickEnabled(true);
	return true;
}

bool UFPSThrowableComponent::HandlePrimaryPress()
{
	if (!IsActive()) return false;
	bOwnsPrimaryRelease = true;

	// Handheld Ready: LMB starts pin-pull (quick tap = QuickThrow, hold = Red Trajectory Aim & Release!)
	if (State == EThrowableState::HeldReady)
	{
		BeginThrowFromHandheld(INDEX_NONE, true);
		return true;
	}

	// QuickBar aiming/cooking: clicking LMB releases/quick-throws immediately!
	if (!bPrimaryHoldActive)
	{
		if (State == EThrowableState::Cooking)
		{
			bInputHeld = false;
			ClearTrajectoryPreview();
			EnterState(EThrowableState::Releasing, 0.08f);
		}
		else if (State == EThrowableState::DrawingPin || State == EThrowableState::LoweringWeapon)
		{
			bInputHeld = false;
			bQuickThrowRequested = true;
			ClearTrajectoryPreview();
		}
	}
	return true;
}

bool UFPSThrowableComponent::HandlePrimaryRelease()
{
	const bool bConsumed = bOwnsPrimaryRelease;
	bOwnsPrimaryRelease = false;

	if (bPrimaryHoldActive && IsActive())
	{
		bPrimaryHoldActive = false;
		bInputHeld = false;
		ClearTrajectoryPreview();

		if (State == EThrowableState::DrawingPin)
		{
			if (!bPinDetached && InputHoldElapsed < TapQuickThrowThreshold)
			{
				// Quick click while holding grenade -> immediate fast QuickThrow!
				bQuickThrowRequested = true;
			}
			else
			{
				bQuickThrowRequested = false;
			}
		}
		else if (State == EThrowableState::Cooking)
		{
			EnterState(EThrowableState::Releasing, 0.08f);
		}
	}
	return bConsumed;
}

bool UFPSThrowableComponent::HandleSecondaryPress()
{
	if (!IsActive()) return false;

	// While peacefully holding grenade in hand, consume RMB so stowed weapon doesn't ADS underneath
	if (State == EThrowableState::HeldReady || State == EThrowableState::HeldDrawing || State == EThrowableState::HeldHolstering)
	{
		return true;
	}

	if (State == EThrowableState::LoweringWeapon && !bPendingEquipHandheld)
	{
		ClearTrajectoryPreview();
		ServerCancelThrow();
		EnterState(EThrowableState::RestoringWeapon);
		return true;
	}

	if (State == EThrowableState::DrawingPin || State == EThrowableState::Cooking)
	{
		// COD MW/BO6 style: Right-Click re-inserts pin & cancels safely without losing grenade!
		bInputHeld = false;
		bPrimaryHoldActive = false;
		ClearTrajectoryPreview();
		ServerCancelThrow();
		EnterState(EThrowableState::Cancelling, 0.12f);
		return true;
	}
	return true;
}

void UFPSThrowableComponent::SetArmsClip(UAnimSequence* Seq, bool bLoop, float StartTimeSec, float BlendSeconds)
{
	if (!ThrowableArms || !Seq) return;
	// BlendSeconds > 0: capture new crossfade; == 0: clear blend; < 0: preserve active crossfade seamlessly!
	if (BlendSeconds > 0.f && ThrowableArms->IsVisible() && ActiveArmsClip != nullptr)
	{
		ThrowableArms->CapturePoseBlend(BlendSeconds);
	}
	else if (BlendSeconds == 0.f)
	{
		ThrowableArms->ClearPoseBlend();
	}

	ActiveArmsClip = Seq;
	bActiveArmsLoop = bLoop;
	const float Len = FMath::Max(0.01f, Seq->GetPlayLength());
	ActiveArmsClipTime = bLoop ? FMath::Fmod(FMath::Max(0.f, StartTimeSec), Len) : FMath::Clamp(StartTimeSec, 0.f, Len);

	ThrowableArms->SetVisibility(true, false);
	ThrowableArms->SetComponentTickEnabled(false);
	ThrowableArms->PlayAnimation(Seq, bLoop);
	ThrowableArms->SetPlayRate(0.f);
	SampleArmsPose(ActiveArmsClipTime);
}

void UFPSThrowableComponent::SampleArmsPose(float ClipTimeSec)
{
	if (!ThrowableArms || !ActiveArmsClip) return;
	const float Len = FMath::Max(0.01f, ActiveArmsClip->GetPlayLength());
	ActiveArmsClipTime = bActiveArmsLoop
		? FMath::Fmod(FMath::Fmod(ClipTimeSec, Len) + Len, Len)
		: FMath::Clamp(ClipTimeSec, 0.f, Len);
	ThrowableArms->SetPosition(ActiveArmsClipTime, false);
	ThrowableArms->TickAnimation(0.f, false);
	ThrowableArms->RefreshBoneTransforms();
	// Immediately push updated WPN_root / index_03_l socket transforms to HeldBody & children (0-frame lag!)
	ThrowableArms->UpdateChildTransforms(EUpdateTransformFlags::None, ETeleportType::TeleportPhysics);
}

void UFPSThrowableComponent::UpdateHandheldLocomotion(float DeltaTime)
{
	const auto* Player = Cast<AFPSGAMECharacter>(GetOwner());
	if (!Player || !ThrowableArms) return;

	const auto* Move = Player->GetCharacterMovement();
	const bool bGrounded = !Move || Move->IsMovingOnGround();
	const float Speed2D = Player->GetVelocity().Size2D();

	// Use separate enter/exit speeds so a small velocity correction at the
	// boundary doesn't keep restarting the crossfade.
	const bool bWasSprinting = CurrentHeldLoco == EThrowableHeldLocomotion::Sprint;
	const bool bWasMoving = CurrentHeldLoco != EThrowableHeldLocomotion::Idle;
	EThrowableHeldLocomotion TargetLoco = EThrowableHeldLocomotion::Idle;
	if (bGrounded && Player->IsSprinting() && Speed2D > (bWasSprinting ? 245.f : 280.f))
	{
		TargetLoco = EThrowableHeldLocomotion::Sprint;
	}
	else if (bGrounded && Speed2D > (bWasMoving ? 22.f : 35.f))
	{
		TargetLoco = EThrowableHeldLocomotion::Walk;
	}

	float Rate = 1.f;
	if (TargetLoco == EThrowableHeldLocomotion::Sprint)
	{
		Rate = FMath::Clamp(Speed2D / ThrowableAssets::HeldSprintRefSpeed, 0.78f, 1.15f);
	}
	else if (TargetLoco == EThrowableHeldLocomotion::Walk)
	{
		Rate = FMath::Clamp(Speed2D / ThrowableAssets::HeldWalkRefSpeed, 0.65f, 1.20f);
		if (Player->bIsCrouched) Rate *= 0.85f;
	}

	if (TargetLoco != CurrentHeldLoco || !ActiveArmsClip)
	{
		const bool bSprintTransition = bWasSprinting || TargetLoco == EThrowableHeldLocomotion::Sprint;
		UAnimSequence* WantSeq = AnimHeldIdle;
		if (TargetLoco == EThrowableHeldLocomotion::Sprint && AnimHeldSprint) WantSeq = AnimHeldSprint;
		else if (TargetLoco == EThrowableHeldLocomotion::Walk && AnimHeldWalk) WantSeq = AnimHeldWalk;
		// Walk and sprint both contain two steps. Preserve foot phase, never
		// interpret an idle breath as part of the stride.
		float StartTime = 0.f;
		if (bWasMoving && ActiveArmsClip && WantSeq && WantSeq != AnimHeldIdle)
		{
			const float Phase = ActiveArmsClipTime / FMath::Max(0.01f, ActiveArmsClip->GetPlayLength());
			StartTime = Phase * WantSeq->GetPlayLength();
		}
		CurrentHeldLoco = TargetLoco;
		HeldGaitRate = Rate;
		SetArmsClip(WantSeq, true, StartTime, bSprintTransition ? 0.18f : 0.15f);
		return;
	}

	HeldGaitRate = FMath::Lerp(HeldGaitRate, Rate, 1.f - FMath::Exp(-10.f * DeltaTime));
	SampleArmsPose(ActiveArmsClipTime + DeltaTime * HeldGaitRate);
}

void UFPSThrowableComponent::ResetHandheldInertia()
{
	bWasGrounded = true;
	PrevVerticalVel = 0.f;
	LandDipOffset = 0.f;
	LandDipVel = 0.f;
	SmoothedSwayOffset = FVector::ZeroVector;
	SmoothedSwayRot = FRotator::ZeroRotator;
	bHasLastControlRot = false;
	if (ThrowableArms)
	{
		ThrowableArms->SetRelativeLocation(BaseArmsRelLocation);
		ThrowableArms->SetRelativeRotation(BaseArmsRelRotation);
	}
}

void UFPSThrowableComponent::UpdateHandheldInertia(float DeltaTime)
{
	const auto* Player = Cast<AFPSGAMECharacter>(GetOwner());
	if (!Player || !ThrowableArms || !ThrowableArms->IsVisible()) return;

	const bool bAllowFullInertia = (State == EThrowableState::HeldReady || State == EThrowableState::HeldDrawing);
	const bool bAllowCookSubtleBob = (State == EThrowableState::Cooking);

	FVector TargetOff = FVector::ZeroVector;
	FRotator TargetRot = FRotator::ZeroRotator;

	if (bAllowFullInertia || bAllowCookSubtleBob)
	{
		const auto* Move = Player->GetCharacterMovement();
		const bool bGrounded = !Move || Move->IsMovingOnGround();
		const FVector Vel = Player->GetVelocity();

		// Landing dip spring & airborne float
		if (bGrounded && !bWasGrounded && PrevVerticalVel < -140.f)
		{
			const float Impact = FMath::Clamp(-PrevVerticalVel / 520.f, 0.25f, 1.0f);
			LandDipVel -= Impact * (bAllowFullInertia ? 22.f : 9.f);
		}
		bWasGrounded = bGrounded;
		PrevVerticalVel = Vel.Z;

		const float AirTargetZ = bGrounded ? 0.f : FMath::Clamp(-Vel.Z * 0.0045f, -1.8f, 1.4f);
		// Closed form of a critically damped spring. A long frame must not
		// turn a landing impulse into alternating up/down wrist corrections.
		constexpr float Omega = 12.f;
		const float RelativeZ = LandDipOffset - AirTargetZ;
		const float Drift = (LandDipVel + Omega * RelativeZ) * DeltaTime;
		const float Decay = FMath::Exp(-Omega * DeltaTime);
		LandDipOffset = AirTargetZ + (RelativeZ + Drift) * Decay;
		LandDipVel = (LandDipVel - Omega * Drift) * Decay;

		// Strafe tilt & lateral shift in camera space
		const FVector LocalVel = Player->GetActorTransform().InverseTransformVectorNoScale(Vel);
		const float StrafeNorm = FMath::Clamp(LocalVel.Y / 380.f, -1.f, 1.f);
		const float SwayScale = bAllowFullInertia ? 1.f : 0.30f;

		TargetOff.Y = -StrafeNorm * 0.88f * SwayScale;
		TargetOff.Z = LandDipOffset * SwayScale;
		TargetRot.Roll = -StrafeNorm * 1.75f * SwayScale;

		// Subtle mouse look inertia lag
		const FRotator CtrlRot = Player->GetControlRotation();
		if (bHasLastControlRot && DeltaTime > UE_KINDA_SMALL_NUMBER)
		{
			const FRotator DeltaRot = (CtrlRot - LastControlRot).GetNormalized();
			const float YawRate = FMath::Clamp(DeltaRot.Yaw / DeltaTime, -220.f, 220.f);
			const float PitchRate = FMath::Clamp(DeltaRot.Pitch / DeltaTime, -220.f, 220.f);
			TargetOff.Y += FMath::Clamp(-YawRate * 0.0055f, -1.2f, 1.2f) * SwayScale;
			TargetOff.Z += FMath::Clamp(-PitchRate * 0.0045f, -1.0f, 1.0f) * SwayScale;
			TargetRot.Yaw += FMath::Clamp(-YawRate * 0.011f, -2.2f, 2.2f) * SwayScale;
			TargetRot.Pitch += FMath::Clamp(PitchRate * 0.009f, -1.8f, 1.8f) * SwayScale;
		}
		LastControlRot = CtrlRot;
		bHasLastControlRot = true;
	}
	else
	{
		bHasLastControlRot = false;
	}

	const float Follow = 1.f - FMath::Exp(-(bAllowFullInertia ? 9.f : 10.f) * DeltaTime);
	SmoothedSwayOffset = FMath::Lerp(SmoothedSwayOffset, TargetOff, Follow);
	SmoothedSwayRot = FMath::Lerp(SmoothedSwayRot, TargetRot, Follow);

	// Layer COD pin-pull tactile resistance tremor & break-free counter-recoil directly in Camera space!
	FVector PinCamOff = FVector::ZeroVector;
	FRotator PinCamTilt = FRotator::ZeroRotator;
	if (State == EThrowableState::DrawingPin || State == EThrowableState::QuickThrowing)
	{
		EvaluatePinPullViewmodelKinetics(StateElapsed, PinCamOff, PinCamTilt);
	}

	const FQuat FinalQ = PinCamTilt.Quaternion() * (BaseArmsRelRotation + SmoothedSwayRot).Quaternion();
	ThrowableArms->SetRelativeLocationAndRotation(BaseArmsRelLocation + SmoothedSwayOffset + PinCamOff, FinalQ);
}

void UFPSThrowableComponent::EnterState(EThrowableState NewState, float BlendSeconds, float StartClipTimeSec)
{
	// An interrupted pull can still be under load. Include the current rig
	// offset in the decay instead of dropping it on the first cancel frame.
	if (State == EThrowableState::DrawingPin && NewState == EThrowableState::Cancelling && ThrowableArms)
	{
		SmoothedSwayOffset = ThrowableArms->GetRelativeLocation() - BaseArmsRelLocation;
		SmoothedSwayRot = (ThrowableArms->GetRelativeRotation() - BaseArmsRelRotation).GetNormalized();
	}
	State = NewState;
	StateElapsed = FMath::Max(0.f, StartClipTimeSec);

	if (ThrowableArms)
	{
		// Lock XM-108 rigidly to hand_r across every visible held/aim/cook/cancel state until projectile release
		ThrowableArms->SetWeaponGripLock(true);
	}

	switch (NewState)
	{
	case EThrowableState::LoweringWeapon:
		ClearTrajectoryPreview();
		if (ThrowableArms)
		{
			ThrowableArms->ClearPoseBlend();
			ThrowableArms->SetVisibility(false, true);
		}
		break;

	case EThrowableState::HeldDrawing:
		ClearTrajectoryPreview();
		bPinStrainStarted = false;
		bPinDetached = false;
		bPinCleared = false;
		bProjectileReleased = false;
		bPendingEquipHandheld = false;
		if (HeldBody) HeldBody->SetVisibility(true);
		if (HeldSpoon) HeldSpoon->SetVisibility(true);
		if (HeldPinRingOnBody)
		{
			HeldPinRingOnBody->SetRelativeLocation(FVector::ZeroVector);
			HeldPinRingOnBody->SetVisibility(true);
		}
		if (HeldPinRingOnFinger) HeldPinRingOnFinger->SetVisibility(false);
		SetArmsClip(AnimHeldDraw, false, 0.f, BlendSeconds);
		break;

	case EThrowableState::HeldReady:
		ClearTrajectoryPreview();
		bPinStrainStarted = false;
		bPinDetached = false;
		bPinCleared = false;
		bProjectileReleased = false;
		bInputHeld = false;
		bPrimaryHoldActive = false;
		bQuickThrowRequested = false;
		ActiveQuickSlot = INDEX_NONE;
		CookElapsed = 0.f;
		InputHoldElapsed = 0.f;
		LastDisplayedCookDeci = -1;
		if (HeldBody) HeldBody->SetVisibility(true);
		if (HeldSpoon) HeldSpoon->SetVisibility(true);
		if (HeldPinRingOnBody)
		{
			HeldPinRingOnBody->SetRelativeLocation(FVector::ZeroVector);
			HeldPinRingOnBody->SetVisibility(true);
		}
		if (HeldPinRingOnFinger) HeldPinRingOnFinger->SetVisibility(false);
		CurrentHeldLoco = EThrowableHeldLocomotion::Idle;
		HeldGaitRate = 1.f;
		if (ActiveArmsClip != AnimHeldIdle)
		{
			SetArmsClip(AnimHeldIdle, true, 0.f, BlendSeconds);
		}
		break;

	case EThrowableState::HeldHolstering:
		ClearTrajectoryPreview();
		bPinStrainStarted = false;
		if (HeldBody) HeldBody->SetVisibility(true);
		if (HeldSpoon) HeldSpoon->SetVisibility(true);
		if (HeldPinRingOnBody)
		{
			HeldPinRingOnBody->SetRelativeLocation(FVector::ZeroVector);
			HeldPinRingOnBody->SetVisibility(true);
		}
		if (HeldPinRingOnFinger) HeldPinRingOnFinger->SetVisibility(false);
		SetArmsClip(AnimHeldHolster, false, 0.f, BlendSeconds);
		break;

	case EThrowableState::DrawingPin:
		bPinStrainStarted = false;
		bPinDetached = false;
		bPinCleared = false;
		if (HeldBody) HeldBody->SetVisibility(true);
		if (HeldSpoon) HeldSpoon->SetVisibility(true);
		if (HeldPinRingOnBody)
		{
			HeldPinRingOnBody->SetRelativeLocation(FVector::ZeroVector);
			HeldPinRingOnBody->SetVisibility(true);
		}
		if (HeldPinRingOnFinger) HeldPinRingOnFinger->SetVisibility(false);
		SetArmsClip(AnimDrawPinPull, false, MapPinPullClipTime(StateElapsed), BlendSeconds);
		break;

	case EThrowableState::QuickThrowing:
		ClearTrajectoryPreview();
		if (StateElapsed < PinStrainStartTime) bPinStrainStarted = false;
		if (HeldBody) HeldBody->SetVisibility(true);
		if (HeldSpoon) HeldSpoon->SetVisibility(true);
		if (HeldPinRingOnBody)
		{
			if (bPinDetached) HeldPinRingOnBody->SetRelativeLocation(FVector::ZeroVector);
			HeldPinRingOnBody->SetVisibility(!bPinDetached);
		}
		if (HeldPinRingOnFinger) HeldPinRingOnFinger->SetVisibility(bPinDetached && !bPinCleared);
		SetArmsClip(AnimQuickThrow, false, MapPinPullClipTime(StateElapsed), BlendSeconds);
		break;

	case EThrowableState::Cooking:
		if (HeldBody) HeldBody->SetVisibility(true);
		if (HeldSpoon) HeldSpoon->SetVisibility(true);
		if (HeldPinRingOnBody) HeldPinRingOnBody->SetVisibility(false);
		if (HeldPinRingOnFinger) HeldPinRingOnFinger->SetVisibility(false);
		SetArmsClip(AnimCookIdle, true, 0.f, BlendSeconds);
		break;

	case EThrowableState::Releasing:
		ClearTrajectoryPreview();
		bProjectileReleased = false;
		if (HeldBody) HeldBody->SetVisibility(true);
		if (HeldSpoon) HeldSpoon->SetVisibility(true);
		if (HeldPinRingOnBody) HeldPinRingOnBody->SetVisibility(false);
		if (HeldPinRingOnFinger) HeldPinRingOnFinger->SetVisibility(false);
		SetArmsClip(AnimRelease, false, 0.f, BlendSeconds);
		break;

	case EThrowableState::Cancelling:
		ClearTrajectoryPreview();
		bPinStrainStarted = false;
		if (HeldBody) HeldBody->SetVisibility(true);
		if (HeldSpoon) HeldSpoon->SetVisibility(true);
		if (HeldPinRingOnBody)
		{
			HeldPinRingOnBody->SetRelativeLocation(FVector::ZeroVector);
			HeldPinRingOnBody->SetVisibility(!bPinDetached);
		}
		if (HeldPinRingOnFinger) HeldPinRingOnFinger->SetVisibility(bPinDetached);
		if (bHandheldMode && !bPinDetached)
		{
			// The pin is still seated. Relax back to the carry pose directly.
			SetArmsClip(AnimHeldIdle, true, 0.f, 0.18f);
			break;
		}
		CancelEntryClipTime = (ActiveArmsClip == AnimDrawPinPull) ? CancelTimeFromPull(ActiveArmsClipTime) : 0.f;
		if (bPinDetached)
		{
			CancelEntryClipTime = FMath::Min(CancelEntryClipTime, ThrowableAssets::CancelPinReseat);
		}
		SetArmsClip(AnimCancel, false, CancelEntryClipTime, BlendSeconds);
		break;

	case EThrowableState::RestoringWeapon:
		ClearTrajectoryPreview();
		if (ThrowableArms)
		{
			ThrowableArms->ClearPoseBlend();
			ThrowableArms->SetVisibility(false, true);
			ThrowableArms->SetComponentTickEnabled(false);
		}
		ActiveArmsClip = nullptr;
		if (ThrowableArms) ThrowableArms->SetWeaponGripLock(false);
	if (HeldBody) HeldBody->SetVisibility(false);
		if (HeldSpoon) HeldSpoon->SetVisibility(false);
		if (HeldPinRingOnBody) HeldPinRingOnBody->SetVisibility(false);
		if (HeldPinRingOnFinger) HeldPinRingOnFinger->SetVisibility(false);
		break;

	case EThrowableState::Idle:
	default:
		FinishAndReset();
		break;
	}
}

void UFPSThrowableComponent::UpdateGrenadePartsForState(float ClipTime)
{
	if (State == EThrowableState::DrawingPin || State == EThrowableState::QuickThrowing)
	{
		const float DetachT = (State == EThrowableState::QuickThrowing)
			? ThrowableAssets::QuickThrowPinDetach
			: ThrowableAssets::DrawPinDetachTime;
		const float ClearT = (State == EThrowableState::QuickThrowing)
			? (ThrowableAssets::QuickThrowPinDetach + 0.14f)
			: ThrowableAssets::DrawPinClearTime;

		// Stage-A: Finger hooks steel pull-ring and starts fighting the bent cotter pin (t = 0.308s).
		// Starts S_XM108_PinPull here so its 0.00..0.14s steel scrape plays during the resistance hitch
		// and its loud 0.140s metallic SNAP peak lands at EXACT t = 0.448s (ClipTime = 0.400s)!
		if (!bPinStrainStarted && !bPinDetached && StateElapsed >= PinStrainStartTime)
		{
			bPinStrainStarted = true;
			PlayLocalSound(SoundPinPull, 1.08f, FMath::FRandRange(0.97f, 1.03f));
			PlayLocalCameraShake(UThrowablePinStrainCameraShake::StaticClass(), 1.0f);
		}

		// All three meshes share the same bore axis (+Y out in UE body
		// space). The index finger crosses Y=0 during the pull.
		if (!bPinDetached && HeldPinRingOnBody && StateElapsed >= PinStrainStartTime)
		{
			const float Creep = FMath::SmoothStep(PinStrainStartTime, PinBreakFreeWallTime, StateElapsed);
			HeldPinRingOnBody->SetRelativeLocation(FVector(0.f, 0.55f * Creep, 0.f));
		}

		// Stage-B: Break-free POP! Cotter pin snaps out of fuse borehole at EXACT ClipTime >= 0.400s (t = 0.448s)!
		if (!bPinDetached && ClipTime >= DetachT)
		{
			bPinDetached = true;
			if (HeldPinRingOnBody)
			{
				HeldPinRingOnBody->SetRelativeLocation(FVector::ZeroVector);
				HeldPinRingOnBody->SetVisibility(false);
			}
			if (HeldPinRingOnFinger) HeldPinRingOnFinger->SetVisibility(true);
			if (!bPinStrainStarted)
			{
				bPinStrainStarted = true;
				PlayLocalSound(SoundPinPull, 1.08f, FMath::FRandRange(0.97f, 1.03f));
			}
			// Subtle high-metallic steel ring snap accent right on detachment + crisp COD break-free screen shake!
			PlayLocalSound(SoundSpoonPing, 0.22f, FMath::FRandRange(1.50f, 1.62f));
			PlayLocalCameraShake(UThrowablePinPullCameraShake::StaticClass(), 1.0f);
		}
		if (bPinDetached && !bPinCleared && ClipTime >= ClearT)
		{
			bPinCleared = true;
			SpawnLocalDetachedPinRing();
			if (HeldPinRingOnFinger) HeldPinRingOnFinger->SetVisibility(false);
		}
	}
	else if (State == EThrowableState::Cancelling)
	{
		if (bPinDetached && ClipTime >= ThrowableAssets::CancelPinReseat)
		{
			bPinDetached = false;
			if (HeldPinRingOnFinger) HeldPinRingOnFinger->SetVisibility(false);
			if (HeldPinRingOnBody)
			{
				HeldPinRingOnBody->SetRelativeLocation(FVector::ZeroVector);
				HeldPinRingOnBody->SetVisibility(true);
			}
			PlayLocalSound(SoundPinPull, 0.65f, 1.18f);
		}
	}
}

bool UFPSThrowableComponent::ComputeThrowLaunch(
	bool bOvercookedInHand,
	FVector& OutSpawnPos,
	FVector& OutAimDir,
	FVector& OutLaunchVel) const
{
	const auto* Player = Cast<AFPSGAMECharacter>(GetOwner());
	const auto* Camera = Player ? Player->FindComponentByClass<UCameraComponent>() : nullptr;
	UWorld* World = GetWorld();
	if (!Player || !Camera || !World) return false;

	OutAimDir = Camera->GetForwardVector().GetSafeNormal();
	const FVector EyePos = Camera->GetComponentLocation();
	OutSpawnPos = bOvercookedInHand
		? (EyePos + OutAimDir * 24.f)
		: (EyePos + OutAimDir * 44.f + Camera->GetRightVector() * 11.f - Camera->GetUpVector() * 6.f);

	// Keep preview and authoritative wall-check identical (ECC_Visibility + SkipFriendly/mount/attached parts)
	FHitResult WallCheck;
	FFPSAttackQuery WallQuery(SCENE_QUERY_STAT(XM108ThrowWallCheck), false, Player);
	if (RangedAttackQuery::LineTraceSingle(World, Player, WallCheck, EyePos, OutSpawnPos, ECC_Visibility, WallQuery))
	{
		OutSpawnPos = WallCheck.ImpactPoint + WallCheck.ImpactNormal * 6.f;
	}

	OutLaunchVel = bOvercookedInHand
		? FVector::ZeroVector
		: (OutAimDir * ThrowableAssets::ThrowSpeedCmPerSec
			+ FVector(0.f, 0.f, ThrowableAssets::ThrowUpBoostCmPerSec)
			+ Player->GetVelocity() * ThrowableAssets::ThrowPawnVelInherit);
	return true;
}

bool UFPSThrowableComponent::ShouldShowTrajectoryPreview() const
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return false;
	const auto* Player = Cast<AFPSGAMECharacter>(GetOwner());
	if (!Player || !Player->IsLocallyControlled()) return false;
	if (!bInputHeld || bQuickThrowRequested) return false;

	if (State == EThrowableState::Cooking) return true;
	if (State == EThrowableState::DrawingPin && InputHoldElapsed >= AimPreviewShowDelay) return true;
	return false;
}

static bool SweepGrenadeSolidStep(
	UWorld* World,
	const APawn* Shooter,
	const AActor* IgnoreActor,
	const FVector& Start,
	const FVector& End,
	float RadiusCm,
	FHitResult& OutHit)
{
	if (!World) return false;
	FFPSAttackQuery Query(SCENE_QUERY_STAT(XM108PreviewBallistics), false, Shooter ? static_cast<const AActor*>(Shooter) : IgnoreActor);
	if (IgnoreActor) Query.AddIgnoredActor(IgnoreActor);
	const FCollisionShape Sphere = FCollisionShape::MakeSphere(RadiusCm);
	// Match FPSMagicPreview::SweepSegment (ECC_Visibility + RangedAttackQuery):
	// ignores all Trigger/OverlapAllDynamic volumes, detached pull-rings/spoons, owner-only 1P meshes,
	// player mount/attached gear, friendlies, and dead monster corpses so arcs never stop in mid-air!
	for (int32 Pass = 0; Pass < 8; ++Pass)
	{
		FHitResult Hit;
		const bool bBlocked = Shooter
			? RangedAttackQuery::SweepSingle(World, Shooter, Hit, Start, End, FQuat::Identity, ECC_Visibility, Sphere, Query)
			: World->SweepSingleByChannel(Hit, Start, End, FQuat::Identity, ECC_Visibility, Sphere, Query);
		if (!bBlocked) return false;

		const AActor* HitActor = Hit.GetActor();
		const UPrimitiveComponent* HitComp = Hit.GetComponent();
		const bool bSkipComp = HitComp && HitComp->bOnlyOwnerSee;
		const bool bSkipTransient = HitActor && (HitActor->IsA<AXM108DetachedPart>() || HitActor->IsA<AXM108FragProjectile>());
		const auto* Monster = IsValid(HitActor) ? HitActor->FindComponentByClass<UMonsterCombatComponent>() : nullptr;
		const bool bSkipDead = Monster && Monster->IsDead();
		if (bSkipComp || bSkipTransient || bSkipDead)
		{
			if (HitComp) Query.AddIgnoredComponent(HitComp);
			if (HitActor && (bSkipTransient || bSkipDead)) Query.AddIgnoredActor(HitActor);
			continue;
		}
		OutHit = Hit;
		return true;
	}
	return false;
}

static void SimulateAndDrawBallisticPreview(
	UWorld* World,
	AActor* OwnerActor,
	const AActor* IgnoreActor,
	TObjectPtr<ULineBatchComponent>& Lines,
	FVector Pos,
	FVector Vel,
	float CookRemainingSeconds,
	bool bImpactDetonate = false)
{
	if (!World || !OwnerActor) return;

	constexpr float StepDt = FPSMagicPreview::StepSeconds; // 1/60s exact fixed step
	constexpr float GravityCm = ThrowableAssets::GravityCmPerSec2;
	constexpr float RadiusCm = ThrowableAssets::ProjectileRadiusCm;
	const APawn* ShooterPawn = Cast<APawn>(IgnoreActor ? IgnoreActor : OwnerActor);

	TArray<FVector> PrimaryPoints;
	PrimaryPoints.Reserve(164);
	PrimaryPoints.Add(Pos);

	bool bFirstHit = false;
	FVector FirstHitPoint = FVector::ZeroVector;
	FVector FirstHitNormal = FVector::UpVector;
	FVector PostBouncePos = FVector::ZeroVector;
	FVector PostBounceVel = FVector::ZeroVector;

	for (int32 Step = 0; Step < 160; ++Step)
	{
		Vel.Z -= GravityCm * StepDt;
		const FVector Next = Pos + Vel * StepDt;

		FHitResult Hit;
		if (SweepGrenadeSolidStep(World, ShooterPawn, IgnoreActor, Pos, Next, RadiusCm, Hit))
		{
			bFirstHit = true;
			FirstHitNormal = Hit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
			FirstHitPoint = Hit.ImpactPoint;
			PrimaryPoints.Add(Hit.Location);

			if (!bImpactDetonate)
			{
				const bool bHitPawn = Hit.GetActor() && Hit.GetActor()->IsA<APawn>();
				const float Restitution = bHitPawn ? 0.25f : (FirstHitNormal.Z >= 0.65f ? 0.36f : 0.48f);
				const float Friction = (FirstHitNormal.Z >= 0.65f) ? 0.64f : 0.80f;
				const FVector Vn = FirstHitNormal * FVector::DotProduct(Vel, FirstHitNormal);
				const FVector Vt = Vel - Vn;
				PostBouncePos = Hit.Location + FirstHitNormal * 0.45f;
				PostBounceVel = Vt * Friction - Vn * Restitution;
			}
			break;
		}
		Pos = Next;
		PrimaryPoints.Add(Pos);
	}

	TArray<FVector> BouncePoints;
	bool bSecondHit = false;
	FVector SecondHitPoint = FVector::ZeroVector;
	FVector SecondHitNormal = FVector::UpVector;
	if (!bImpactDetonate && bFirstHit && PostBounceVel.SizeSquared() > FMath::Square(110.f))
	{
		BouncePoints.Reserve(40);
		FVector BPos = PostBouncePos;
		FVector BVel = PostBounceVel;
		BouncePoints.Add(BPos);
		for (int32 Step = 0; Step < 36; ++Step)
		{
			BVel.Z -= GravityCm * StepDt;
			const FVector Next = BPos + BVel * StepDt;
			FHitResult Hit;
			if (SweepGrenadeSolidStep(World, ShooterPawn, IgnoreActor, BPos, Next, RadiusCm, Hit))
			{
				bSecondHit = true;
				SecondHitPoint = Hit.ImpactPoint;
				SecondHitNormal = Hit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
				BouncePoints.Add(Hit.Location);
				break;
			}
			BPos = Next;
			BouncePoints.Add(BPos);
		}
	}

	FPSMagicPreview::BeginRefresh(Lines, OwnerActor);
	const FLinearColor MainRed = FPSMagicPreview::LineColor();
	FPSMagicPreview::DrawPath(Lines, PrimaryPoints, 2.4f, 0.35f, true, &MainRed);

	if (bFirstHit)
	{
		const float Pulse = (CookRemainingSeconds > 0.f && CookRemainingSeconds < 1.2f)
			? (1.f + 0.16f * FMath::Sin(World->GetTimeSeconds() * 20.f))
			: 1.f;
		DrawPreviewRing(Lines, FirstHitPoint, FirstHitNormal, 22.f * Pulse, MainRed, 2.4f, true);
		if (bImpactDetonate)
		{
			const FLinearColor OuterFlameRed(1.0f, 0.34f, 0.08f, 0.72f);
			DrawPreviewRing(Lines, FirstHitPoint, FirstHitNormal, 38.f * Pulse, OuterFlameRed, 1.8f, false);
		}
	}

	if (BouncePoints.Num() >= 2)
	{
		const FLinearColor BounceRed(0.95f, 0.20f, 0.12f, 0.52f);
		FPSMagicPreview::DrawPath(Lines, BouncePoints, 1.6f, 0.50f, true, &BounceRed);
		if (bSecondHit)
		{
			DrawPreviewRing(Lines, SecondHitPoint, SecondHitNormal, 13.f, BounceRed, 1.6f, false);
		}
	}
}

void UFPSThrowableComponent::DrawPreviewArcForQA(AActor* HostActor, FVector StartPos, FVector LaunchVel)
{
	if (!HostActor || !HostActor->GetWorld()) return;
	TObjectPtr<ULineBatchComponent> QALines = HostActor->FindComponentByClass<ULineBatchComponent>();
	SimulateAndDrawBallisticPreview(HostActor->GetWorld(), HostActor, HostActor, QALines, StartPos, LaunchVel, 2.5f);
}

void UFPSThrowableComponent::UpdateTrajectoryPreview()
{
	if (!ShouldShowTrajectoryPreview())
	{
		ClearTrajectoryPreview();
		return;
	}

	const auto* Player = Cast<AFPSGAMECharacter>(GetOwner());
	UWorld* World = GetWorld();
	if (!Player || !World) return;

	FVector Pos, AimDir, Vel;
	if (!ComputeThrowLaunch(false, Pos, AimDir, Vel)) return;

	const bool bImpactDetonate = (static_cast<EThrowableKind>(ActiveThrowableKind) == EThrowableKind::Incendiary);
	SimulateAndDrawBallisticPreview(World, GetOwner(), Player, TrajectoryLines, Pos, Vel, GetCookRemainingSeconds(), bImpactDetonate);
}

void UFPSThrowableComponent::ClearTrajectoryPreview()
{
	FPSMagicPreview::Clear(TrajectoryLines);
}

void UFPSThrowableComponent::PlayLocalSound(USoundBase* Sound, float Volume, float Pitch)
{
	if (!Sound || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
	UGameplayStatics::PlaySound2D(this, Sound, Volume, Pitch);
}

void UFPSThrowableComponent::PlayLocalCameraShake(TSubclassOf<UCameraShakeBase> ShakeClass, float Scale) const
{
	if (!ShakeClass || Scale <= 0.f || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
	const auto* Player = Cast<AFPSGAMECharacter>(GetOwner());
	if (!Player || !Player->IsLocallyControlled()) return;
	if (APlayerController* PC = Cast<APlayerController>(Player->GetController()); PC && PC->PlayerCameraManager)
	{
		PC->PlayerCameraManager->StartCameraShake(ShakeClass, Scale);
	}
}

void UFPSThrowableComponent::SpawnLocalDetachedSpoon()
{
	const EThrowableKind Kind = static_cast<EThrowableKind>(ActiveThrowableKind);
	UStaticMesh* SpoonAsset = MeshSpoon;
	if (Kind == EThrowableKind::Incendiary && MeshM440Spoon) SpoonAsset = MeshM440Spoon;
	else if (Kind == EThrowableKind::Stun && MeshM84XSpoon)  SpoonAsset = MeshM84XSpoon;
	if (!HeldSpoon || !SpoonAsset || !GetOwner()) return;
	const auto* Camera = GetOwner()->FindComponentByClass<UCameraComponent>();
	if (!Camera) return;
	const FTransform SpoonTF = HeldSpoon->GetComponentTransform();
	const FVector Vel = GetOwner()->GetVelocity()
		+ Camera->GetComponentTransform().TransformVectorNoScale(FVector(240.f, 165.f, 195.f));
	AXM108DetachedPart::SpawnLocal(GetWorld(), SpoonAsset, SpoonTF, Vel, FVector(520.f, -860.f, 410.f), 3.6f);
}

void UFPSThrowableComponent::SpawnLocalDetachedPinRing()
{
	const EThrowableKind Kind = static_cast<EThrowableKind>(ActiveThrowableKind);
	UStaticMesh* PinAsset = MeshPinRing;
	if (Kind == EThrowableKind::Incendiary && MeshM440PinRing) PinAsset = MeshM440PinRing;
	else if (Kind == EThrowableKind::Stun && MeshM84XPinRing)  PinAsset = MeshM84XPinRing;
	if (!HeldPinRingOnFinger || !PinAsset || !GetOwner()) return;
	const auto* Camera = GetOwner()->FindComponentByClass<UCameraComponent>();
	if (!Camera) return;
	const FTransform RingTF = HeldPinRingOnFinger->GetComponentTransform();
	const FVector Vel = GetOwner()->GetVelocity()
		+ Camera->GetComponentTransform().TransformVectorNoScale(FVector(45.f, -135.f, -45.f));
	AXM108DetachedPart::SpawnLocal(GetWorld(), PinAsset, RingTF, Vel, FVector(340.f, 480.f, -260.f), 3.2f);
}

void UFPSThrowableComponent::TriggerReleaseProjectile(bool bOvercookedInHand)
{
	if (bProjectileReleased) return;
	bProjectileReleased = true;
	ClearTrajectoryPreview();

	if (!bOvercookedInHand)
	{
		SpawnLocalDetachedSpoon();
		PlayLocalSound(SoundThrowWhoosh, 0.90f, FMath::FRandRange(0.95f, 1.06f));
		PlayLocalSound(SoundSpoonPing, 0.95f, FMath::FRandRange(0.96f, 1.05f));
	}

	if (ThrowableArms) ThrowableArms->SetWeaponGripLock(false);
	if (HeldBody) HeldBody->SetVisibility(false);
	if (HeldSpoon) HeldSpoon->SetVisibility(false);
	if (HeldPinRingOnBody) HeldPinRingOnBody->SetVisibility(false);
	if (HeldPinRingOnFinger) HeldPinRingOnFinger->SetVisibility(false);

	FVector SpawnPos, AimDir, LaunchVel;
	if (!ComputeThrowLaunch(bOvercookedInHand, SpawnPos, AimDir, LaunchVel)) return;

	const float Cooked = bOvercookedInHand ? ActiveFuseDuration : FMath::Clamp(CookElapsed, 0.f, ActiveFuseDuration - 0.05f);
	ServerReleaseThrow(SpawnPos, AimDir, Cooked, bOvercookedInHand);
}

void UFPSThrowableComponent::CompleteAfterThrow()
{
	if (bHandheldMode)
	{
		// Check if another grenade of the SAME type remains in inventory -> smoothly raise next one into HeldReady!
		auto* Model = GetWorld() && GetWorld()->GetGameInstance() ? GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr;
		if (Model)
		{
			const FColdSteelItem* NextItem = Model->FindItem(LocalItemId);
			if (!NextItem || NextItem->Count <= 0 || NextItem->Definition != LocalDefinition)
			{
				NextItem = FindFirstOwnedThrowable(*Model, LocalDefinition);
			}
			if (NextItem && NextItem->Count > 0)
			{
				LocalItemId = NextItem->InstanceId;
				LocalDefinition = NextItem->Definition;
				ApplyVisualsForDefinition(LocalDefinition);
				ActiveFuseDuration = ThrowableAssets::GetFuseSeconds(ThrowableAssets::GetThrowableKind(LocalDefinition));
				ServerSetHandheldVisual(true, ActiveThrowableKind);
				EnterState(EThrowableState::HeldDrawing, 0.08f);
				return;
			}
		}
		// Out of this throwable -> smoothly restore previous weapon!
		bHandheldMode = false;
		ServerSetHandheldVisual(false, ActiveThrowableKind);
	}
	EnterState(EThrowableState::RestoringWeapon);
}

void UFPSThrowableComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

	if (RemoteProxyTimer > 0.f)
	{
		UpdateThirdPersonProxy(DeltaTime);
	}

	// Server-authoritative death martyrdom & stale-reservation safety watchdog (Dedicated Server + Listen Server!)
	if (bServerThrowActive && GetOwner() && GetOwner()->HasAuthority())
	{
		const auto* ServerHealth = GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();
		if (!ServerHealth || ServerHealth->IsDead())
		{
			HandleOwnerDeathAuthority();
		}
		else if (GetWorld() && ServerReservedAt > 0.0)
		{
			const float ServerFuse = ThrowableAssets::GetFuseSeconds(ThrowableAssets::GetThrowableKind(ServerReservedDef.ToString()));
			const double HeldAge = GetWorld()->GetTimeSeconds() - ServerReservedAt;
			if (HeldAge > double(StowLowerSeconds + ThrowableAssets::DrawPinPullDuration + ServerFuse + 1.5f))
			{
				ExecuteServerRelease(GetOwner()->GetActorLocation() + FVector(0.f, 0.f, 60.f), GetOwner()->GetActorForwardVector(), ServerFuse, true);
			}
		}
	}

	if (State == EThrowableState::Idle)
	{
		if (RemoteProxyTimer <= 0.f && !bServerThrowActive) SetComponentTickEnabled(false);
		return;
	}

	auto* Player = Cast<AFPSGAMECharacter>(GetOwner());
	const auto* Health = Player ? Player->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
	if (!Player || !Health || Health->IsDead())
	{
		Cancel(true);
		return;
	}

	// Reactive safety net: if ANY hand-occupying action (magic/skill/potion/oil/saddle/traversal) starts while
	// holding an unpinned grenade in idle stance, drop the grenade immediately and restore normal equipment!
	if (IsHandheldIdle())
	{
		const bool bHandOccupied =
			UVillageOilCarry::IsBlockingWeaponActions(Player)
			|| UFPSPotionUseComponent::BlocksWeaponAttack(Player)
			|| UHorseRiderComponent::UsesSaddleHands(Player)
			|| Player->IsTraversing()
			|| Player->IsCastingWithLeftHand()
			|| Player->IsSpellGestureBlocking();
		if (bHandOccupied)
		{
			HolsterHandheld(true);
			return;
		}
		if (auto* Model = GetWorld() && GetWorld()->GetGameInstance() ? GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr)
		{
			const FColdSteelItem* CurEquipped = Model->Equipped();
			const FString CurEquippedId = CurEquipped ? CurEquipped->InstanceId : FString();
			const int32 CurSlot = Model->Snapshot().ActiveWeaponSlot;
			if (CurEquippedId != HandheldEquippedWeaponId || CurSlot != HandheldEquippedWeaponSlot || !Model->Snapshot().ActiveProductionTool.IsEmpty())
			{
				HolsterHandheld(true);
				return;
			}
		}
	}

	StateElapsed += DeltaTime;
	if (bInputHeld)
	{
		InputHoldElapsed += DeltaTime;
	}

	if (ThrowableArms)
	{
		ThrowableArms->AdvancePoseBlend(DeltaTime);
	}

	// Live fuse countdown begins the instant the safety pin is pulled (rendered under crosshair ONLY, never in top notice bar!)
	if (bPinDetached && (State == EThrowableState::DrawingPin || State == EThrowableState::Cooking || State == EThrowableState::Releasing))
	{
		CookElapsed += DeltaTime;
		if (CookElapsed >= ActiveFuseDuration && !bProjectileReleased)
		{
			TriggerReleaseProjectile(true);
			CompleteAfterThrow();
			return;
		}
	}

	switch (State)
	{
	case EThrowableState::LoweringWeapon:
		StowWeight = FMath::Clamp(StateElapsed / StowLowerSeconds, 0.f, 1.f);
		UpdateEquipmentStowVisual(StowWeight);
		if (StowWeight >= 1.f)
		{
			if (bPendingEquipHandheld)
			{
				EnterState(EThrowableState::HeldDrawing);
			}
			else if (bQuickThrowRequested)
			{
				EnterState(EThrowableState::QuickThrowing);
			}
			else
			{
				EnterState(EThrowableState::DrawingPin);
			}
		}
		break;

	case EThrowableState::HeldDrawing:
		UpdateEquipmentStowVisual(1.f);
		UpdateHandheldInertia(DeltaTime);
		SampleArmsPose(StateElapsed);
		if (StateElapsed >= ThrowableAssets::HeldDrawDuration)
		{
			EnterState(EThrowableState::HeldReady, 0.05f);
		}
		break;

	case EThrowableState::HeldReady:
		UpdateEquipmentStowVisual(1.f);
		UpdateHandheldInertia(DeltaTime);
		UpdateHandheldLocomotion(DeltaTime);
		// Periodically ensure grenade still exists in inventory (handles dropping last grenade from bag)
		InventoryVerifyTimer += DeltaTime;
		if (InventoryVerifyTimer >= 0.35f)
		{
			InventoryVerifyTimer = 0.f;
			if (auto* Model = GetWorld() && GetWorld()->GetGameInstance() ? GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr)
			{
				const FColdSteelItem* Item = Model->FindItem(LocalItemId);
				if (!Item || Item->Count <= 0 || Item->Definition != LocalDefinition)
				{
					Item = FindFirstOwnedThrowable(*Model, LocalDefinition);
					if (Item)
					{
						LocalItemId = Item->InstanceId;
						LocalDefinition = Item->Definition;
						ApplyVisualsForDefinition(LocalDefinition);
					}
					else
					{
						HolsterHandheld(false);
					}
				}
			}
		}
		break;

	case EThrowableState::HeldHolstering:
		UpdateEquipmentStowVisual(1.f);
		UpdateHandheldInertia(DeltaTime);
		SampleArmsPose(StateElapsed);
		if (StateElapsed >= ThrowableAssets::HeldHolsterDuration)
		{
			EnterState(EThrowableState::RestoringWeapon);
		}
		break;

	case EThrowableState::DrawingPin:
	{
		const float MappedClipT = MapPinPullClipTime(StateElapsed);
		UpdateEquipmentStowVisual(1.f);
		UpdateHandheldInertia(DeltaTime);
		SampleArmsPose(MappedClipT);
		UpdateGrenadePartsForState(MappedClipT);
		UpdateTrajectoryPreview();

		// Seamless tap-to-QuickThrow handoff! DrawPinPull and QuickThrow are 100% bit-identical across 0..0.50s:
		// swap clip with BlendSeconds=-1.f so any active HeldReady->DrawingPin crossfade finishes with ZERO snap!
		if (bQuickThrowRequested && StateElapsed <= 0.48f)
		{
			const float KeepT = StateElapsed;
			ClearTrajectoryPreview();
			State = EThrowableState::QuickThrowing;
			StateElapsed = KeepT;
			SetArmsClip(AnimQuickThrow, false, MapPinPullClipTime(KeepT), -1.f);
			break;
		}
		// If player held past tap threshold (saw red line) then released during DrawPinPull, throw right after pin clears!
		if (!bInputHeld && bPinCleared && StateElapsed >= EarlyReleaseMinPinTime)
		{
			EnterState(EThrowableState::Releasing, 0.12f);
			break;
		}
		if (StateElapsed >= ThrowableAssets::DrawPinPullDuration)
		{
			if (bInputHeld)
			{
				EnterState(EThrowableState::Cooking, 0.08f);
			}
			else
			{
				EnterState(EThrowableState::Releasing, 0.08f);
			}
		}
		break;
	}

	case EThrowableState::Cooking:
		UpdateEquipmentStowVisual(1.f);
		UpdateHandheldInertia(DeltaTime);
		SampleArmsPose(ActiveArmsClipTime + DeltaTime);
		UpdateTrajectoryPreview();
		if (!bInputHeld)
		{
			EnterState(EThrowableState::Releasing, 0.08f);
		}
		break;

	case EThrowableState::Releasing:
		UpdateEquipmentStowVisual(1.f);
		UpdateHandheldInertia(DeltaTime);
		SampleArmsPose(StateElapsed);
		if (!bProjectileReleased && StateElapsed >= ThrowableAssets::ReleaseThrowTime)
		{
			TriggerReleaseProjectile(false);
		}
		if (StateElapsed >= ThrowableAssets::ReleaseDuration)
		{
			CompleteAfterThrow();
		}
		break;

	case EThrowableState::QuickThrowing:
	{
		const float MappedClipT = MapPinPullClipTime(StateElapsed);
		UpdateEquipmentStowVisual(1.f);
		UpdateHandheldInertia(DeltaTime);
		SampleArmsPose(MappedClipT);
		UpdateGrenadePartsForState(MappedClipT);
		if (!bProjectileReleased && StateElapsed >= ThrowableAssets::QuickThrowRelease)
		{
			TriggerReleaseProjectile(false);
		}
		if (StateElapsed >= ThrowableAssets::QuickThrowDuration)
		{
			CompleteAfterThrow();
		}
		break;
	}

	case EThrowableState::Cancelling:
	{
		UpdateEquipmentStowVisual(1.f);
		UpdateHandheldInertia(DeltaTime);
		if (ActiveArmsClip == AnimHeldIdle)
		{
			SampleArmsPose(ActiveArmsClipTime + DeltaTime);
		}
		else if (bHandheldMode && StateElapsed >= 0.32f)
		{
			// Skip the quick-slot holster tail when the grenade stays equipped.
			SetArmsClip(AnimHeldIdle, true, 0.f, 0.16f);
		}
		else
		{
			// Fit just the remaining motion to the original event clock.
			const float SyncTime = CancelEntryClipTime <= ThrowableAssets::CancelPinReseat
				? ThrowableAssets::CancelPinReseat : ThrowableAssets::CancelDuration;
			const float Remaining = FMath::Max(0.f, 1.f - StateElapsed / SyncTime);
			SampleArmsPose(StateElapsed + CancelEntryClipTime * Remaining);
		}
		UpdateGrenadePartsForState(StateElapsed);
		if (StateElapsed >= ThrowableAssets::CancelDuration)
		{
			if (auto* Model = GetWorld() && GetWorld()->GetGameInstance() ? GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr)
			{
				Model->PostNotice(ThrowableAssets::GetDisplayName(static_cast<EThrowableKind>(ActiveThrowableKind)), TEXT("已重新插回拉环，取消投掷"));
			}
			if (bHandheldMode)
			{
				ServerSetHandheldVisual(true, ActiveThrowableKind);
				EnterState(EThrowableState::HeldReady, 0.16f);
			}
			else
			{
				EnterState(EThrowableState::RestoringWeapon);
			}
		}
		break;
	}

	case EThrowableState::RestoringWeapon:
		StowWeight = FMath::Clamp(1.f - StateElapsed / StowRaiseSeconds, 0.f, 1.f);
		UpdateEquipmentStowVisual(StowWeight);
		if (StowWeight <= 0.f)
		{
			EnterState(EThrowableState::Idle);
		}
		break;

	default:
		break;
	}
}

void UFPSThrowableComponent::Cancel(bool bInstant)
{
	if (!IsActive()) return;
	ClearTrajectoryPreview();

	if (!bProjectileReleased && IsPinPullOrThrowing())
	{
		ServerCancelThrow();
	}
	if (bHandheldMode)
	{
		bHandheldMode = false;
		bPendingEquipHandheld = false;
		ServerSetHandheldVisual(false, ActiveThrowableKind);
	}

	if (bInstant || State == EThrowableState::RestoringWeapon)
	{
		FinishAndReset();
	}
	else
	{
		EnterState(EThrowableState::RestoringWeapon);
	}
}

void UFPSThrowableComponent::FinishAndReset()
{
	ClearTrajectoryPreview();
	if (ThrowableArms)
	{
		ThrowableArms->ClearPoseBlend();
		ThrowableArms->SetVisibility(false, true);
		ThrowableArms->SetComponentTickEnabled(false);
		ThrowableArms->SetRelativeLocation(BaseArmsRelLocation);
		ThrowableArms->SetRelativeRotation(BaseArmsRelRotation);
	}
	ActiveArmsClip = nullptr;
	ActiveArmsClipTime = 0.f;
	if (ThrowableArms) ThrowableArms->SetWeaponGripLock(false);
	if (HeldBody) HeldBody->SetVisibility(false);
	if (HeldSpoon) HeldSpoon->SetVisibility(false);
	if (HeldPinRingOnBody)
	{
		HeldPinRingOnBody->SetRelativeLocation(FVector::ZeroVector);
		HeldPinRingOnBody->SetVisibility(false);
	}
	if (HeldPinRingOnFinger) HeldPinRingOnFinger->SetVisibility(false);

	RestoreEquipment();
	State = EThrowableState::Idle;
	bHandheldMode = false;
	bPendingEquipHandheld = false;
	CurrentHeldLoco = EThrowableHeldLocomotion::Idle;
	StateElapsed = 0.f;
	StowWeight = 0.f;
	CookElapsed = 0.f;
	InputHoldElapsed = 0.f;
	bInputHeld = false;
	bPrimaryHoldActive = false;
	bQuickThrowRequested = false;
	bPinStrainStarted = false;
	bPinDetached = false;
	bPinCleared = false;
	bProjectileReleased = false;
	bOwnsPrimaryRelease = false;
	ActiveQuickSlot = INDEX_NONE;
	LastDisplayedCookDeci = -1;
	LocalItemId.Reset();
	LocalDefinition.Reset();
	HandheldEquippedWeaponId.Reset();
	HandheldEquippedWeaponSlot = INDEX_NONE;
	ResetHandheldInertia();

	if (RemoteProxyTimer <= 0.f && !bServerThrowActive)
	{
		SetComponentTickEnabled(false);
	}
}

// ============================================================================
// Server-Authoritative Multiplayer RPCs & Inventory Consumption
// ============================================================================

void UFPSThrowableComponent::ServerSetHandheldVisual_Implementation(bool bEquipped, uint8 InKind)
{
	APawn* OwnerPawn = Cast<APawn>(GetOwner());
	if (!OwnerPawn || !OwnerPawn->HasAuthority()) return;
	const uint8 SafeKind = (InKind <= static_cast<uint8>(EThrowableKind::Stun))
		? InKind
		: static_cast<uint8>(EThrowableKind::Frag);
	const uint8 NewEquipped = bEquipped ? 1 : 0;
	if (bRepHandheldVisual == NewEquipped && (!bEquipped || RepHandheldKind == SafeKind)) return;
	bRepHandheldVisual = NewEquipped;
	RepHandheldKind = SafeKind;
	OwnerPawn->ForceNetUpdate();
	MulticastThirdPersonThrow(
		static_cast<uint8>(bEquipped ? EThirdPersonThrowEvent::HandheldEquip : EThirdPersonThrowEvent::HandheldHolster),
		SafeKind);
}

void UFPSThrowableComponent::ServerBeginThrow_Implementation(const FString& ItemId, FName Definition)
{
	APawn* OwnerPawn = Cast<APawn>(GetOwner());
	if (!OwnerPawn || !OwnerPawn->HasAuthority()) return;
	if (bServerThrowActive) return;
	if (ItemId.IsEmpty() || ItemId.Len() > 128) return;

	const FString DefStr = Definition.ToString();
	if (!ThrowableAssets::IsThrowableDefinition(DefStr)) return;

	const auto* Health = OwnerPawn->FindComponentByClass<UFPSCombatHealthComponent>();
	if (!Health || Health->IsDead()) return;

	UColdSteelStatusModel* Model = ColdSteelAuthority::ForPawn(OwnerPawn);
	if (!Model) return;
	const FColdSteelItem* Item = Model->FindItem(ItemId);
	if (!Item || Item->Count <= 0 || Item->Definition != DefStr) return;
	if (Item->Place != 0 && Item->Place != ColdSteelInventory::ColdSteelCompartment::Place) return;

	ServerReservedItemId = ItemId;
	ServerReservedDef = Definition;
	ServerReservedAt = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	bServerThrowActive = true;
	const uint8 KindByte = static_cast<uint8>(ThrowableAssets::GetThrowableKind(DefStr));
	RepHandheldKind = KindByte;
	bRepThrowActive = 1;
	SetComponentTickEnabled(true);
	OwnerPawn->ForceNetUpdate();

	MulticastThirdPersonThrow(static_cast<uint8>(EThirdPersonThrowEvent::BeginDraw), KindByte);
}

void UFPSThrowableComponent::ServerCancelThrow_Implementation()
{
	APawn* OwnerPawn = Cast<APawn>(GetOwner());
	if (!OwnerPawn || !OwnerPawn->HasAuthority()) return;
	if (!bServerThrowActive) return;

	const uint8 KindByte = static_cast<uint8>(ThrowableAssets::GetThrowableKind(ServerReservedDef.ToString()));
	bServerThrowActive = false;
	bRepThrowActive = 0;
	ServerReservedItemId.Reset();
	ServerReservedDef = NAME_None;
	ServerReservedAt = -1.0;
	OwnerPawn->ForceNetUpdate();

	MulticastThirdPersonThrow(static_cast<uint8>(EThirdPersonThrowEvent::Cancel), KindByte);
}

void UFPSThrowableComponent::ServerReleaseThrow_Implementation(
	FVector_NetQuantize SpawnPos,
	FVector_NetQuantizeNormal AimDir,
	float CookedSeconds,
	bool bOvercookedInHand)
{
	APawn* OwnerPawn = Cast<APawn>(GetOwner());
	if (!OwnerPawn || !OwnerPawn->HasAuthority()) return;
	const FVector RawPos(SpawnPos);
	const FVector RawDir(AimDir);
	const FVector SafePos = RawPos.ContainsNaN() ? OwnerPawn->GetPawnViewLocation() : RawPos;
	const FVector SafeDir = (RawDir.ContainsNaN() || RawDir.IsNearlyZero()) ? OwnerPawn->GetActorForwardVector() : RawDir;
	const float SafeCooked = FMath::IsFinite(CookedSeconds) ? CookedSeconds : 0.f;
	ExecuteServerRelease(SafePos, SafeDir, SafeCooked, bOvercookedInHand, false);
}

void UFPSThrowableComponent::HandleOwnerDeathAuthority()
{
	APawn* OwnerPawn = Cast<APawn>(GetOwner());
	if (!OwnerPawn || !OwnerPawn->HasAuthority()) return;

	if (bRepHandheldVisual != 0)
	{
		bRepHandheldVisual = 0;
		MulticastThirdPersonThrow(static_cast<uint8>(EThirdPersonThrowEvent::HandheldHolster), RepHandheldKind);
	}

	if (!bServerThrowActive)
	{
		OwnerPawn->ForceNetUpdate();
		return;
	}

	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	const float HeldDur = float(Now - ServerReservedAt);
	const float ServerFuse = ThrowableAssets::GetFuseSeconds(ThrowableAssets::GetThrowableKind(ServerReservedDef.ToString()));
	if (HeldDur >= PinBreakFreeWallTime)
	{
		const float Cooked = FMath::Clamp(HeldDur - PinBreakFreeWallTime, 0.f, ServerFuse - 0.15f);
		ExecuteServerRelease(OwnerPawn->GetActorLocation() + FVector(0.f, 0.f, 35.f), OwnerPawn->GetActorForwardVector(), Cooked, false, true);
	}
	else
	{
		bServerThrowActive = false;
		bRepThrowActive = 0;
		ServerReservedItemId.Reset();
		ServerReservedDef = NAME_None;
		ServerReservedAt = -1.0;
		OwnerPawn->ForceNetUpdate();
	}
}

void UFPSThrowableComponent::ExecuteServerRelease(
	const FVector& SpawnPos,
	const FVector& AimDir,
	float CookedSeconds,
	bool bOvercookedInHand,
	bool bMartyrdomDrop)
{
	APawn* OwnerPawn = Cast<APawn>(GetOwner());
	UWorld* World = GetWorld();
	if (!OwnerPawn || !World || !OwnerPawn->HasAuthority() || !bServerThrowActive) return;

	const FString ItemId = ServerReservedItemId;
	const EThrowableKind Kind = ThrowableAssets::GetThrowableKind(ServerReservedDef.ToString());
	const bool bIncendiary = (Kind == EThrowableKind::Incendiary);

	bServerThrowActive = false;
	bRepThrowActive = 0;
	ServerReservedItemId.Reset();
	ServerReservedDef = NAME_None;
	ServerReservedAt = -1.0;
	OwnerPawn->ForceNetUpdate();

	UColdSteelStatusModel* Model = ColdSteelAuthority::ForPawn(OwnerPawn);
	if (!Model) return;
	ColdSteelAuthority::FScope Scope(Model);
	if (!Model->ConsumeThrowableItem(ItemId))
	{
		return;
	}
	// CRITICAL MP SYNC: Immediately force-mirror updated inventory revision to remote guest clients
	// so QuickBar/backpack reflects consumption with zero 2s lag and prevents ghost re-draws!
	if (!OwnerPawn->IsLocallyControlled())
	{
		if (auto* PS = OwnerPawn->GetPlayerState<AColdSteelPlayerState>())
		{
			PS->NotifyWarehouseUpgradeCommitted();
		}
	}

	// Anti-cheat clamp spawn origin within 120 cm of pawn eye position
	const FVector EyePos = OwnerPawn->GetPawnViewLocation();
	FVector SafeSpawn = SpawnPos.ContainsNaN() ? EyePos : SpawnPos;
	const FVector Dir = (AimDir.ContainsNaN() || AimDir.IsNearlyZero())
		? OwnerPawn->GetActorForwardVector().GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector)
		: AimDir.GetSafeNormal(UE_SMALL_NUMBER, OwnerPawn->GetActorForwardVector());
	if (!bMartyrdomDrop && FVector::DistSquared(SafeSpawn, EyePos) > FMath::Square(120.f))
	{
		SafeSpawn = EyePos + Dir * 42.f;
	}
	FHitResult WallCheck;
	FFPSAttackQuery WallQuery(SCENE_QUERY_STAT(XM108ThrowWallCheck), false, OwnerPawn);
	if (!bMartyrdomDrop && RangedAttackQuery::LineTraceSingle(World, OwnerPawn, WallCheck, EyePos, SafeSpawn, ECC_Visibility, WallQuery))
	{
		SafeSpawn = WallCheck.ImpactPoint + WallCheck.ImpactNormal * 6.f;
	}

	const FVector LaunchVel = bOvercookedInHand
		? FVector::ZeroVector
		: (bMartyrdomDrop
			? (OwnerPawn->GetVelocity() * 0.25f + FVector(0.f, 0.f, 65.f))
			: (Dir * ThrowableAssets::ThrowSpeedCmPerSec
				+ FVector(0.f, 0.f, ThrowableAssets::ThrowUpBoostCmPerSec)
				+ OwnerPawn->GetVelocity() * ThrowableAssets::ThrowPawnVelInherit));

	const float TotalFuse = ThrowableAssets::GetFuseSeconds(Kind);
	const float RemainingFuse = bOvercookedInHand
		? 0.04f
		: FMath::Clamp(TotalFuse - FMath::Clamp(CookedSeconds, 0.f, TotalFuse), 0.08f, TotalFuse);

	FActorSpawnParameters Params;
	Params.Owner = OwnerPawn;
	Params.Instigator = OwnerPawn;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	// Compute authoritative parameters at throw release (Frag/Incendiary: Spirit primary + Agility secondary; Stun: non-lethal CC!)
	const bool bStun = (Kind == EThrowableKind::Stun);
	const double SpiritWis = Model->Attribute(TEXT("wis"));
	const double AgilityDex = Model->Attribute(TEXT("dex"));
	const float RadiusCm = ThrowableAssets::GetBlastRadiusCm(Kind);
	const float CenterOrBurstDmg = bStun
		? 0.f
		: (bIncendiary
			? ThrowableAssets::ComputeIncendiaryBurstDamage(SpiritWis, AgilityDex)
			: ThrowableAssets::ComputeMagicCenterDamage(SpiritWis, AgilityDex));
	const float EdgeScale = bStun
		? 1.f
		: (bIncendiary ? ThrowableAssets::IncendiaryEdgeScale : ThrowableAssets::DefaultEdgeScale);
	const float BurnDur = bIncendiary ? ThrowableAssets::IncendiaryBurnDuration : 0.f;
	const float BurnTickDmg = bIncendiary ? ThrowableAssets::ComputeIncendiaryTickDamage(SpiritWis, AgilityDex) : 0.f;

	if (auto* Proj = World->SpawnActor<AXM108FragProjectile>(AXM108FragProjectile::StaticClass(), SafeSpawn, Dir.Rotation(), Params))
	{
		Proj->LaunchAuthoritative(
			OwnerPawn,
			SafeSpawn,
			LaunchVel,
			RemainingFuse,
			RadiusCm,
			CenterOrBurstDmg,
			EdgeScale,
			Kind,
			BurnDur,
			BurnTickDmg,
			ThrowableAssets::IncendiaryTickInterval);
	}

	MulticastThirdPersonThrow(static_cast<uint8>(EThirdPersonThrowEvent::Release), static_cast<uint8>(Kind));
}

// ============================================================================
// 3P Remote Presentation (Non-Local Clients Only — Dedicated Server Skips!)
// ============================================================================

void UFPSThrowableComponent::RefreshRemoteHeldMesh(bool bShow, EThrowableKind Kind)
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
	const auto* OwnerPawn = Cast<AFPSGAMECharacter>(GetOwner());
	if (!OwnerPawn || OwnerPawn->IsLocallyControlled()) return;

	if (!bShow)
	{
		if (RemoteHeldMesh) RemoteHeldMesh->SetVisibility(false);
		return;
	}

	EnsureVisualAssetsLoaded();
	USkeletalMeshComponent* BodyMesh = OwnerPawn->GetMesh();
	if (!BodyMesh) return;
	if (!RemoteHeldMesh)
	{
		RemoteHeldMesh = NewObject<UStaticMeshComponent>(GetOwner(), TEXT("ThrowableRemoteProxyMesh"));
		GetOwner()->AddInstanceComponent(RemoteHeldMesh);
		RemoteHeldMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		RemoteHeldMesh->SetCanEverAffectNavigation(false);
		RemoteHeldMesh->SetCastShadow(false);
		RemoteHeldMesh->SetOwnerNoSee(true);
		RemoteHeldMesh->SetVisibleInRayTracing(false);
		RemoteHeldMesh->bAffectDistanceFieldLighting = false;
		RemoteHeldMesh->bReceivesDecals = false;
		RemoteHeldMesh->bUseAttachParentBound = false;
		RemoteHeldMesh->SetCullDistance(4500.f);
		RemoteHeldMesh->RegisterComponent();
	}
	UStaticMesh* WantFull = MeshFull;
	if (Kind == EThrowableKind::Incendiary && MeshM440Full) WantFull = MeshM440Full;
	else if (Kind == EThrowableKind::Stun && MeshM84XFull)  WantFull = MeshM84XFull;
	if (WantFull) RemoteHeldMesh->SetStaticMesh(WantFull);
	const FName AttachSocket = BodyMesh->DoesSocketExist(TEXT("hand_r")) ? FName(TEXT("hand_r")) : NAME_None;
	RemoteHeldMesh->AttachToComponent(BodyMesh, FAttachmentTransformRules::SnapToTargetNotIncludingScale, AttachSocket);
	RemoteHeldMesh->SetRelativeLocation(FVector(4.f, 4.f, 0.f));
	RemoteHeldMesh->SetVisibility(true);
}

void UFPSThrowableComponent::OnRep_RemoteVisualState()
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
	const auto* OwnerPawn = Cast<AFPSGAMECharacter>(GetOwner());
	if (!OwnerPawn || OwnerPawn->IsLocallyControlled()) return;

	bRemotePersistentHold = (bRepHandheldVisual != 0);
	const bool bShouldShow = bRemotePersistentHold || (bRepThrowActive != 0);
	RefreshRemoteHeldMesh(bShouldShow, static_cast<EThrowableKind>(RepHandheldKind));
	if (bRepThrowActive != 0 && RemoteProxyTimer <= 0.f)
	{
		RemoteProxyTimer = 4.2f;
		SetComponentTickEnabled(true);
	}
	else if (!bShouldShow)
	{
		RemoteProxyTimer = 0.f;
	}
}

void UFPSThrowableComponent::MulticastThirdPersonThrow_Implementation(uint8 EventKind, uint8 InKind)
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
	const auto* OwnerPawn = Cast<AFPSGAMECharacter>(GetOwner());
	if (!OwnerPawn || OwnerPawn->IsLocallyControlled()) return;

	const EThrowableKind Kind = static_cast<EThrowableKind>(InKind);
	USoundAttenuation* FoleyAtten = ThrowableAudio::GetFoleyAttenuation();

	const EThirdPersonThrowEvent Ev = static_cast<EThirdPersonThrowEvent>(EventKind);
	if (Ev == EThirdPersonThrowEvent::HandheldEquip)
	{
		bRemotePersistentHold = true;
		RemoteProxyTimer = 0.f;
		RefreshRemoteHeldMesh(true, Kind);
	}
	else if (Ev == EThirdPersonThrowEvent::HandheldHolster)
	{
		bRemotePersistentHold = false;
		RemoteProxyTimer = 0.f;
		RefreshRemoteHeldMesh(false, Kind);
	}
	else if (Ev == EThirdPersonThrowEvent::BeginDraw)
	{
		RefreshRemoteHeldMesh(true, Kind);
		RemoteProxyTimer = 4.2f;
		SetComponentTickEnabled(true);
		if (SoundPinPull)
		{
			UGameplayStatics::PlaySoundAtLocation(this, SoundPinPull, OwnerPawn->GetActorLocation() + FVector(0.f, 0.f, 120.f), 0.65f, 1.f, 0.f, FoleyAtten);
		}
	}
	else if (Ev == EThirdPersonThrowEvent::Release)
	{
		bRemotePersistentHold = false;
		RemoteProxyTimer = 0.f;
		RefreshRemoteHeldMesh(false, Kind);
		if (SoundThrowWhoosh)
		{
			UGameplayStatics::PlaySoundAtLocation(this, SoundThrowWhoosh, OwnerPawn->GetActorLocation() + FVector(0.f, 0.f, 130.f), 0.78f, 1.f, 0.f, FoleyAtten);
		}
		if (SoundSpoonPing)
		{
			UGameplayStatics::PlaySoundAtLocation(this, SoundSpoonPing, OwnerPawn->GetActorLocation() + FVector(0.f, 0.f, 130.f), 0.72f, 1.f, 0.f, FoleyAtten);
		}
	}
	else if (Ev == EThirdPersonThrowEvent::Cancel)
	{
		RemoteProxyTimer = 0.f;
		if (!bRemotePersistentHold)
		{
			RefreshRemoteHeldMesh(false, Kind);
		}
	}
}

void UFPSThrowableComponent::UpdateThirdPersonProxy(float DeltaTime)
{
	RemoteProxyTimer -= DeltaTime;
	if (RemoteProxyTimer <= 0.f)
	{
		RemoteProxyTimer = 0.f;
		if (RemoteHeldMesh && !bRemotePersistentHold)
		{
			RemoteHeldMesh->SetVisibility(false);
		}
	}
}
