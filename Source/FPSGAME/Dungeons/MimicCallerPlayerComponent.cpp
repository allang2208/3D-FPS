#include "MimicCallerPlayerComponent.h"
#include "../Audio/ColdSteelSpatialAudio.h"

#include "MimicCallerAssets.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Movement/FPSCharacterMovementComponent.h"
#include "../Weapons/MeleeGuardComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Sound/AudioSettings.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundClass.h"
#include "Sound/SoundMix.h"

namespace MimicCallerPlayerRuntime
{
TMap<TObjectKey<AActor>, TWeakObjectPtr<UMimicCallerPlayerComponent>>& Registry()
{
	static TMap<TObjectKey<AActor>, TWeakObjectPtr<UMimicCallerPlayerComponent>> Map;
	return Map;
}

constexpr float CautiousSpeedMultiplier = 0.55f;
constexpr float CautiousCameraDropCm = 14.f;
constexpr float CautiousFovDeg = -5.f;
constexpr float DreadDurationSec = 1.45f;
constexpr int32 HallucinationEyeCount = 38;

USoundBase* LoadSoundWithFallback(const TCHAR* Primary, const TCHAR* Fallback)
{
	if (Primary)
	{
		if (USoundBase* S = Cast<USoundBase>(StaticLoadObject(USoundBase::StaticClass(), nullptr, Primary, nullptr, LOAD_NoWarn | LOAD_Quiet)))
		{
			return S;
		}
	}
	return Fallback ? Cast<USoundBase>(StaticLoadObject(USoundBase::StaticClass(), nullptr, Fallback, nullptr, LOAD_NoWarn | LOAD_Quiet)) : nullptr;
}
}

UMimicCallerPlayerComponent::UMimicCallerPlayerComponent()
{
	SetIsReplicatedByDefault(true);
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false;
	PrimaryComponentTick.TickGroup = TG_PrePhysics;
}

void UMimicCallerPlayerComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UMimicCallerPlayerComponent, bCautiousWalk);
	DOREPLIFETIME_CONDITION(UMimicCallerPlayerComponent, ThreatLocation, COND_OwnerOnly);
}

void UMimicCallerPlayerComponent::OnRegister()
{
	Super::OnRegister();
	if (AActor* Owner = GetOwner())
	{
		MimicCallerPlayerRuntime::Registry().Add(Owner, this);
	}
}

void UMimicCallerPlayerComponent::OnUnregister()
{
	if (AActor* Owner = GetOwner())
	{
		if (const auto* Found = MimicCallerPlayerRuntime::Registry().Find(Owner); Found && Found->Get() == this)
		{
			MimicCallerPlayerRuntime::Registry().Remove(Owner);
		}
	}
	Super::OnUnregister();
}

void UMimicCallerPlayerComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	StopPalpitationLocal();
	ClearHallucinationLocal();
	Super::EndPlay(EndPlayReason);
}

UMimicCallerPlayerComponent* UMimicCallerPlayerComponent::GetOrCreate(AActor* Owner)
{
	if (!Owner)
	{
		return nullptr;
	}
	if (UMimicCallerPlayerComponent* Found = Find(Owner))
	{
		return Found;
	}
	if (!Owner->HasAuthority())
	{
		return nullptr;
	}
	UMimicCallerPlayerComponent* Created = NewObject<UMimicCallerPlayerComponent>(Owner);
	Owner->AddInstanceComponent(Created);
	Created->RegisterComponent();
	return Created;
}

UMimicCallerPlayerComponent* UMimicCallerPlayerComponent::Find(const AActor* Owner)
{
	if (!Owner)
	{
		return nullptr;
	}
	const auto* Found = MimicCallerPlayerRuntime::Registry().Find(Owner);
	return Found ? Found->Get() : nullptr;
}

float UMimicCallerPlayerComponent::MoveSpeedMultiplier(const AActor* Owner)
{
	const UMimicCallerPlayerComponent* Comp = Find(Owner);
	return (Comp && Comp->bCautiousWalk) ? MimicCallerPlayerRuntime::CautiousSpeedMultiplier : 1.f;
}

bool UMimicCallerPlayerComponent::BlocksSprint(const AActor* Owner)
{
	const UMimicCallerPlayerComponent* Comp = Find(Owner);
	return Comp && Comp->bCautiousWalk;
}

bool UMimicCallerPlayerComponent::IsLocalPresentation() const
{
	const APawn* Pawn = Cast<APawn>(GetOwner());
	return Pawn && Pawn->IsLocallyControlled() && GetNetMode() != NM_DedicatedServer;
}

void UMimicCallerPlayerComponent::RefreshOwnerSpeedLimits() const
{
	if (const ACharacter* Char = Cast<ACharacter>(GetOwner()))
	{
		if (auto* Move = Cast<UFPSCharacterMovementComponent>(Char->GetCharacterMovement()))
		{
			if (bCautiousWalk)
			{
				Move->bWantsToSprint = false;
			}
		}
	}
}

void UMimicCallerPlayerComponent::SetCautiousWalk(bool bEnable, const FVector& InThreatLocation)
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}
	ThreatLocation = InThreatLocation;
	if (bCautiousWalk == bEnable)
	{
		return;
	}
	bCautiousWalk = bEnable;
	RefreshOwnerSpeedLimits();
	GetOwner()->ForceNetUpdate();
	RefreshTickState();
}

void UMimicCallerPlayerComponent::OnRep_CautiousWalk()
{
	RefreshOwnerSpeedLimits();
	RefreshTickState();
}

void UMimicCallerPlayerComponent::RefreshTickState()
{
	const bool bNeedsTick = IsLocalPresentation()
		&& (bCautiousWalk || CautiousAlpha > 0.001f || DreadAge >= 0.f || ClangKick > 0.001f
			|| PalpitationRemaining > 0.f || HallucinationAge >= 0.f);
	SetComponentTickEnabled(bNeedsTick);
}

void UMimicCallerPlayerComponent::ClientPlayDreadApproach_Implementation(FVector_NetQuantize ThreatPoint)
{
	if (!IsLocalPresentation())
	{
		return;
	}
	ThreatLocation = ThreatPoint;
	DreadAge = 0.f;
	RefreshTickState();
}

void UMimicCallerPlayerComponent::ClientPlayParryClang_Implementation(FVector_NetQuantize ImpactPoint)
{
	if (!IsLocalPresentation())
	{
		return;
	}
	ClangKick = 1.f;
	if (UMeleeGuardComponent* Guard = UMeleeGuardComponent::Find(GetOwner()))
	{
		Guard->GuardFeedback(/*bParried=*/true);
	}
	if (USoundBase* Clang = MimicCallerPlayerRuntime::LoadSoundWithFallback(nullptr, MimicCallerAssets::ParryClangFallback))
	{
		ColdSteelSpatialAudio::PlayAtLocation(this, Clang, ImpactPoint, EColdSteelAudioTier::IntimateFoley, 1.15f, 0.92f);
	}
	RefreshTickState();
}

void UMimicCallerPlayerComponent::ClientPlayPalpitation_Implementation(float DurationSeconds)
{
	if (!IsLocalPresentation())
	{
		return;
	}
	StartPalpitationLocal(FMath::Max(1.f, DurationSeconds));
	RefreshTickState();
}

void UMimicCallerPlayerComponent::ClientPlayHallucination_Implementation(FVector_NetQuantize LookTarget, float DurationSeconds)
{
	if (!IsLocalPresentation())
	{
		return;
	}
	if (!CachedHealth.IsValid() && GetOwner())
	{
		CachedHealth = GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();
	}
	if (CachedHealth.IsValid() && CachedHealth->IsDead())
	{
		return;
	}
	HallucinationTarget = LookTarget;
	HallucinationDuration = FMath::Max(0.8f, DurationSeconds);
	HallucinationAge = 0.f;
	if (APawn* Pawn = Cast<APawn>(GetOwner()))
	{
		if (APlayerController* PC = Cast<APlayerController>(Pawn->GetController()))
		{
			if (!bInputLockedByHallucination)
			{
				PC->SetIgnoreLookInput(true);
				PC->SetIgnoreMoveInput(true);
				HallucinationLockedPC = PC;
				bInputLockedByHallucination = true;
			}
		}
	}
	// 低 SAN 幻觉低语：随机抽取 #1/#2（原候选 #2/#4）主副叠层混合播放，营造四面八方低语环绕感。
	constexpr int32 WhisperCount = UE_ARRAY_COUNT(MimicCallerAssets::Whisper);
	const int32 FirstIdx = FMath::RandRange(0, WhisperCount - 1);
	const int32 SecondIdx = (FirstIdx + 1) % WhisperCount;
	USoundBase* WhisperA = MimicCallerPlayerRuntime::LoadSoundWithFallback(MimicCallerAssets::Whisper[FirstIdx], MimicCallerAssets::WhisperFallback);
	USoundBase* WhisperB = MimicCallerPlayerRuntime::LoadSoundWithFallback(MimicCallerAssets::Whisper[SecondIdx], nullptr);
	if (WhisperA)
	{
		if (!WhisperAudio)
		{
			WhisperAudio = UGameplayStatics::CreateSound2D(this, WhisperA, 0.85f, 0.96f, 0.f, nullptr, false, false);
		}
		else
		{
			WhisperAudio->SetSound(WhisperA);
		}
		if (WhisperAudio)
		{
			WhisperAudio->SetPitchMultiplier(FMath::FRandRange(0.93f, 0.99f));
			WhisperAudio->FadeIn(0.30f, 0.85f);
		}
	}
	if (WhisperB)
	{
		if (!WhisperAudioLayerB)
		{
			WhisperAudioLayerB = UGameplayStatics::CreateSound2D(this, WhisperB, 0.65f, 1.04f, 0.45f, nullptr, false, false);
		}
		else
		{
			WhisperAudioLayerB->SetSound(WhisperB);
		}
		if (WhisperAudioLayerB)
		{
			WhisperAudioLayerB->SetPitchMultiplier(FMath::FRandRange(1.02f, 1.07f));
			WhisperAudioLayerB->FadeIn(0.45f, 0.65f, 0.45f);
		}
	}
	SpawnHallucinationEyesLocal();
	StartPalpitationLocal(HallucinationDuration + 6.f);
	RefreshTickState();
}

void UMimicCallerPlayerComponent::StartPalpitationLocal(float DurationSeconds)
{
	PalpitationDuration = FMath::Max(PalpitationRemaining, DurationSeconds);
	PalpitationRemaining = PalpitationDuration;

	if (!HeartbeatSoundClass)
	{
		// Private class outside the master hierarchy so the heartbeat is never muffled by the palpitation low-pass.
		HeartbeatSoundClass = NewObject<USoundClass>(this, TEXT("MimicCallerHeartbeatClass"));
	}
	if (!HeartbeatAudio)
	{
		if (USoundBase* Beat = MimicCallerPlayerRuntime::LoadSoundWithFallback(MimicCallerAssets::Heartbeat, MimicCallerAssets::HeartbeatFallback))
		{
			HeartbeatAudio = UGameplayStatics::CreateSound2D(this, Beat, 1.f, 1.f, 0.f, nullptr, false, false);
			if (HeartbeatAudio)
			{
				HeartbeatAudio->SoundClassOverride = HeartbeatSoundClass;
			}
		}
	}
	if (HeartbeatAudio && !HeartbeatAudio->IsPlaying())
	{
		HeartbeatAudio->FadeIn(0.6f, 1.f);
	}

	if (!PalpitationMix)
	{
		PalpitationMix = NewObject<USoundMix>(this, TEXT("MimicCallerPalpitationMix"));
		PalpitationMix->FadeInTime = 0.8f;
		PalpitationMix->FadeOutTime = 2.2f;
		PalpitationMix->Duration = -1.f;
		USoundClass* Master = Cast<USoundClass>(GetDefault<UAudioSettings>()->DefaultSoundClassName.TryLoad());
		if (Master)
		{
			FSoundClassAdjuster Adjuster;
			Adjuster.SoundClassObject = Master;
			Adjuster.VolumeAdjuster = 0.5f;
			Adjuster.PitchAdjuster = 1.f;
			Adjuster.LowPassFilterFrequency = 850.f;
			Adjuster.bApplyToChildren = true;
			PalpitationMix->SoundClassEffects.Add(Adjuster);
		}
	}
	if (!bPalpitationMixPushed)
	{
		UGameplayStatics::PushSoundMixModifier(this, PalpitationMix);
		bPalpitationMixPushed = true;
	}
}

void UMimicCallerPlayerComponent::StopPalpitationLocal()
{
	PalpitationRemaining = 0.f;
	if (bPalpitationMixPushed && PalpitationMix)
	{
		UGameplayStatics::PopSoundMixModifier(this, PalpitationMix);
	}
	bPalpitationMixPushed = false;
	if (HeartbeatAudio)
	{
		HeartbeatAudio->FadeOut(1.6f, 0.f);
	}
}

void UMimicCallerPlayerComponent::SpawnHallucinationEyesLocal()
{
	APawn* Pawn = Cast<APawn>(GetOwner());
	UWorld* World = GetWorld();
	if (!Pawn || !World)
	{
		return;
	}
	UStaticMesh* EyeMesh = Cast<UStaticMesh>(StaticLoadObject(UStaticMesh::StaticClass(), nullptr, MimicCallerAssets::HallucinationEyesMesh, nullptr, LOAD_NoWarn | LOAD_Quiet));
	UMaterialInterface* EyeMat = Cast<UMaterialInterface>(StaticLoadObject(UMaterialInterface::StaticClass(), nullptr, MimicCallerAssets::HallucinationEyesMaterial, nullptr, LOAD_NoWarn | LOAD_Quiet));
	if (!EyeMesh)
	{
		return;
	}
	if (!EyesISM)
	{
		EyesISM = NewObject<UInstancedStaticMeshComponent>(Pawn, NAME_None, RF_Transient);
		EyesISM->SetUsingAbsoluteLocation(true);
		EyesISM->SetUsingAbsoluteRotation(true);
		EyesISM->SetUsingAbsoluteScale(true);
		EyesISM->SetMobility(EComponentMobility::Movable);
		EyesISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		EyesISM->SetGenerateOverlapEvents(false);
		EyesISM->SetCanEverAffectNavigation(false);
		EyesISM->SetCastShadow(false);
		EyesISM->SetVisibleInRayTracing(false);
		EyesISM->bAffectDistanceFieldLighting = false;
		EyesISM->bReceivesDecals = false;
		EyesISM->SetCullDistance(2500.f);
		EyesISM->SetStaticMesh(EyeMesh);
		EyesISM->ComponentTags.Add(TEXT("Warehouse.SkipOutline"));
		EyesISM->SetupAttachment(Pawn->GetRootComponent());
		EyesISM->RegisterComponent();
		if (EyeMat)
		{
			EyesMID = UMaterialInstanceDynamic::Create(EyeMat, EyesISM);
			EyesISM->SetMaterial(0, EyesMID);
		}
	}
	EyesISM->ClearInstances();

	FVector CamLoc = Pawn->GetPawnViewLocation();
	if (const APlayerController* PC = Cast<APlayerController>(Pawn->GetController()); PC && PC->PlayerCameraManager)
	{
		CamLoc = PC->PlayerCameraManager->GetCameraLocation();
	}
	const FVector Look = (HallucinationTarget - CamLoc).GetSafeNormal2D();
	const float BaseYaw = Look.IsNearlyZero() ? Pawn->GetActorRotation().Yaw + 180.f : Look.Rotation().Yaw;
	FRandomStream Rng(static_cast<int32>(GetTypeHash(Pawn->GetUniqueID()) ^ static_cast<uint32>(World->GetTimeSeconds() * 1000.0)));
	FCollisionQueryParams Q(SCENE_QUERY_STAT(MimicCallerHallucinationEyes), false, Pawn);
	TArray<FTransform> Instances;
	for (int32 i = 0; i < MimicCallerPlayerRuntime::HallucinationEyeCount; ++i)
	{
		const float Yaw = BaseYaw + Rng.FRandRange(-68.f, 68.f);
		const float Pitch = Rng.FRandRange(-14.f, 22.f);
		const FVector Dir = FRotator(Pitch, Yaw, 0.f).Vector();
		const float Reach = Rng.FRandRange(650.f, 1550.f);
		FVector P = CamLoc + Dir * Reach;
		FHitResult Hit;
		if (World->LineTraceSingleByChannel(Hit, CamLoc, CamLoc + Dir * 1700.f, ECC_Visibility, Q))
		{
			if (Hit.Distance < 320.f)
			{
				continue;
			}
			P = Hit.ImpactPoint + Hit.ImpactNormal * 18.f;
		}
		const FRotator Face = (CamLoc - P).Rotation();
		const float Scale = Rng.FRandRange(0.75f, 1.45f);
		Instances.Add(FTransform(Face, P, FVector(Scale)));
	}
	EyesISM->AddInstances(Instances, false, /*bWorldSpace=*/true);
	if (EyesMID)
	{
		EyesMID->SetScalarParameterValue(TEXT("Opacity"), 0.f);
	}
}

void UMimicCallerPlayerComponent::ClearHallucinationLocal()
{
	HallucinationAge = -1.f;
	if (EyesISM)
	{
		EyesISM->ClearInstances();
		EyesISM->DestroyComponent();
		EyesISM = nullptr;
		EyesMID = nullptr;
	}
	if (WhisperAudio)
	{
		WhisperAudio->FadeOut(0.8f, 0.f);
	}
	if (WhisperAudioLayerB)
	{
		WhisperAudioLayerB->FadeOut(0.85f, 0.f);
	}
	if (bInputLockedByHallucination)
	{
		APlayerController* PC = HallucinationLockedPC.Get();
		if (!PC)
		{
			if (APawn* Pawn = Cast<APawn>(GetOwner()))
			{
				PC = Cast<APlayerController>(Pawn->GetController());
			}
		}
		if (PC)
		{
			PC->SetIgnoreLookInput(false);
			PC->SetIgnoreMoveInput(false);
		}
		HallucinationLockedPC.Reset();
		bInputLockedByHallucination = false;
	}
}

void UMimicCallerPlayerComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	if (!IsLocalPresentation())
	{
		if (HallucinationAge >= 0.f || bInputLockedByHallucination)
		{
			ClearHallucinationLocal();
		}
		if (PalpitationRemaining > 0.f || bPalpitationMixPushed)
		{
			StopPalpitationLocal();
		}
		SetComponentTickEnabled(false);
		return;
	}
	if (!CachedHealth.IsValid() && GetOwner())
	{
		CachedHealth = GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();
	}
	if (CachedHealth.IsValid() && CachedHealth->IsDead())
	{
		if (HallucinationAge >= 0.f || bInputLockedByHallucination)
		{
			ClearHallucinationLocal();
		}
		if (PalpitationRemaining > 0.f || bPalpitationMixPushed)
		{
			StopPalpitationLocal();
		}
	}
	const float Dt = FMath::Clamp(DeltaTime, 0.f, 0.1f);
	PresentationTime += Dt;
	CautiousAlpha = FMath::FInterpTo(CautiousAlpha, bCautiousWalk ? 1.f : 0.f, Dt, bCautiousWalk ? 3.2f : 4.5f);
	if (!bCautiousWalk && CautiousAlpha < 0.002f)
	{
		CautiousAlpha = 0.f;
	}
	if (DreadAge >= 0.f)
	{
		DreadAge += Dt;
		if (DreadAge > MimicCallerPlayerRuntime::DreadDurationSec)
		{
			DreadAge = -1.f;
		}
	}
	ClangKick = FMath::FInterpTo(ClangKick, 0.f, Dt, 6.5f);

	if (PalpitationRemaining > 0.f)
	{
		PalpitationRemaining -= Dt;
		if (HeartbeatAudio && !HeartbeatAudio->IsPlaying() && PalpitationRemaining > 1.0f)
		{
			HeartbeatAudio->Play();
		}
		if (PalpitationRemaining <= 0.f)
		{
			StopPalpitationLocal();
		}
	}

	if (HallucinationAge >= 0.f)
	{
		HallucinationAge += Dt;
		APawn* Pawn = Cast<APawn>(GetOwner());
		APlayerController* PC = Pawn ? Cast<APlayerController>(Pawn->GetController()) : nullptr;
		if (PC && HallucinationAge < 0.85f)
		{
			// 角色回头看了一眼：forced, eased look-back toward the grotto darkness.
			const FVector CamLoc = PC->PlayerCameraManager ? PC->PlayerCameraManager->GetCameraLocation() : Pawn->GetPawnViewLocation();
			FRotator Desired = (HallucinationTarget - CamLoc).Rotation();
			Desired.Pitch = FMath::Clamp(FRotator::NormalizeAxis(Desired.Pitch), -8.f, 10.f);
			const FRotator Current = PC->GetControlRotation();
			PC->SetControlRotation(FMath::RInterpTo(Current, FRotator(Desired.Pitch, Desired.Yaw, 0.f), Dt, 7.5f));
		}
		if (EyesMID)
		{
			const float FadeIn = FMath::Clamp((HallucinationAge - 0.45f) / 0.35f, 0.f, 1.f);
			const float FadeOut = FMath::Clamp((HallucinationDuration - HallucinationAge) / 0.45f, 0.f, 1.f);
			const float Flicker = 0.82f + 0.18f * FMath::Sin(PresentationTime * 23.f) * FMath::Sin(PresentationTime * 7.3f);
			EyesMID->SetScalarParameterValue(TEXT("Opacity"), FadeIn * FadeOut * Flicker);
			EyesMID->SetScalarParameterValue(TEXT("Flicker"), Flicker);
		}
		if (HallucinationAge >= HallucinationDuration)
		{
			ClearHallucinationLocal();
		}
	}

	RefreshTickState();
}

void UMimicCallerPlayerComponent::GetCameraMotion(FVector& OutLocalOffset, FRotator& OutRotation, float& OutFOV) const
{
	OutLocalOffset = FVector::ZeroVector;
	OutRotation = FRotator::ZeroRotator;
	OutFOV = 0.f;
	if (!IsLocalPresentation())
	{
		return;
	}
	const float T = PresentationTime;
	// 警戒步行：压低重心、收窄视野、缓慢呼吸起伏。
	if (CautiousAlpha > 0.f)
	{
		OutLocalOffset.Z -= MimicCallerPlayerRuntime::CautiousCameraDropCm * CautiousAlpha;
		OutLocalOffset.X += 2.5f * CautiousAlpha;
		OutRotation.Pitch += 0.35f * FMath::Sin(T * 1.35f) * CautiousAlpha;
		OutRotation.Roll += 0.55f * FMath::Sin(T * 0.82f + 0.6f) * CautiousAlpha;
		OutFOV += MimicCallerPlayerRuntime::CautiousFovDeg * CautiousAlpha;
	}
	// 循声逼近：镜头略微拉近并微晃。
	if (DreadAge >= 0.f)
	{
		const float D = MimicCallerPlayerRuntime::DreadDurationSec;
		const float Env = FMath::Sin(FMath::Clamp(DreadAge / D, 0.f, 1.f) * PI);
		OutFOV -= 8.5f * Env;
		OutRotation.Pitch += 0.7f * Env * FMath::PerlinNoise1D(T * 9.f + 3.1f);
		OutRotation.Yaw += 0.6f * Env * FMath::PerlinNoise1D(T * 8.f + 17.f);
		OutRotation.Roll += 0.9f * Env * FMath::PerlinNoise1D(T * 6.f + 41.f);
	}
	if (ClangKick > 0.001f)
	{
		OutRotation.Pitch += 2.6f * ClangKick;
		OutRotation.Roll += 1.2f * ClangKick * FMath::Sin(T * 31.f);
		OutLocalOffset.X -= 3.f * ClangKick;
	}
	if (PalpitationRemaining > 0.f)
	{
		const float Fade = FMath::Clamp(PalpitationRemaining / 2.f, 0.f, 1.f);
		const float Beat = FMath::Pow(FMath::Max(0.f, FMath::Sin(T * 7.4f)), 8.f);
		OutFOV += 0.8f * Beat * Fade;
	}
	if (HallucinationAge >= 0.f)
	{
		const float Env = FMath::Clamp(HallucinationAge / 0.5f, 0.f, 1.f) * FMath::Clamp((HallucinationDuration - HallucinationAge) / 0.6f, 0.f, 1.f);
		OutFOV += 4.f * Env;
		OutRotation.Roll += 2.4f * Env * FMath::Sin(T * 2.3f);
		OutRotation.Pitch += 0.9f * Env * FMath::PerlinNoise1D(T * 11.f + 7.f);
		OutLocalOffset.Z -= 6.f * Env;
	}
}
