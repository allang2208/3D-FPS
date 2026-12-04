#include "TavernKeeperAnimInstance.h"
#include "ResidentConversation.h"
#include "ResidentGaze.h"

#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "AnimationRuntime.h"
#include "BonePose.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "TwoBoneIK.h"

namespace TavernKeeperAnim
{
constexpr double CycleDurationSec = 14.0;
constexpr float ActionFadeInSec = 0.45f;
constexpr float ActionFadeOutSec = 0.48f;
constexpr float InterruptFadeSec = 0.32f;
constexpr float ReturnToCounterDelaySec = 2.2f;

FORCEINLINE uint32 HashCycle(int64 CycleIndex)
{
	uint64 X = static_cast<uint64>(CycleIndex) + 0x9E3779B97F4A7C15ULL;
	X = (X ^ (X >> 30)) * 0xBF58476D1CE4E5B9ULL;
	X = (X ^ (X >> 27)) * 0x94D049BB133111EBULL;
	return static_cast<uint32>(X ^ (X >> 31));
}

FORCEINLINE int32 PickClipForCycle(int64 CycleIndex, int32 NumClips)
{
	if (NumClips <= 0) return INDEX_NONE;
	if (NumClips == 1) return 0;

	// Deterministic non-repeating selection: avoid back-to-back repeats across adjacent cycles.
	const int32 Base = static_cast<int32>(HashCycle(CycleIndex) % static_cast<uint32>(NumClips));
	if (CycleIndex <= 0) return Base;
	const int32 Prev = static_cast<int32>(HashCycle(CycleIndex - 1) % static_cast<uint32>(NumClips));
	if (Base != Prev) return Base;
	return (Base + 1 + static_cast<int32>((HashCycle(CycleIndex ^ 0x5A5A5A5ALL) >> 8) % static_cast<uint32>(NumClips - 1))) % NumClips;
}

FORCEINLINE double PickStartOffsetSec(int64 CycleIndex)
{
	// Spread start times organically in [2.0s .. 7.4s] inside each 14s cycle so idle gaps vary ~6s..13s.
	const uint32 Bucket = (HashCycle(CycleIndex * 31 + 7) >> 4) % 55u;
	return 2.0 + static_cast<double>(Bucket) * 0.1;
}

struct FFootstep
{
	float Angle = 0.f;
	float Lift = 0.f;

	void Swing(float Time, float Begin, float End, float From, float To)
	{
		const float T = FMath::Clamp((Time - Begin) / (End - Begin), 0.f, 1.f);
		Angle = FMath::Lerp(From, To, FMath::SmoothStep(0.f, 1.f, T));
		Lift = FMath::Square(FMath::Sin(PI * T)) * FMath::GetMappedRangeValueClamped(
			FVector2D(0., 90.), FVector2D(0., 7.), FMath::Abs(To - From));
	}
};

struct FTavernKeeperAnimProxy final : public FAnimInstanceProxy
{
	explicit FTavernKeeperAnimProxy(UAnimInstance* InOwner) : FAnimInstanceProxy(InOwner) {}

	// Value snapshots populated strictly on the Game Thread inside PreUpdate (safe for parallel Evaluate).
	const UAnimSequence* SnapIdle = nullptr;
	const UAnimSequence* SnapAction = nullptr;
	float SnapIdleTime = 0.f;
	float SnapActionTime = 0.f;
	float SnapActionAlpha = 0.f;
	bool bInitializedTime = false;
	bool bSyncedWithGameState = false;

	// Internal persistent playback state
	float IdleTime = 0.f;
	float ActionBlendAlpha = 0.f;
	int32 CurrentActionIdx = INDEX_NONE;
	float CurrentActionTime = 0.f;

	// Foot-planted conversation turn, post-chat counter realignment & head/neck gaze
	float StartYaw = 0.f;
	float Angle = 0.f;
	float Elapsed = 0.f;
	float Duration = 0.f;
	float BodyTravel = 0.f;
	float PostConversationIdleSec = 0.f;
	FFootstep Step[2];
	FResidentGaze Gaze;

	static double GetSyncWorldTime(const UWorld* World, bool* OutHasGameStateTime = nullptr)
	{
		if (OutHasGameStateTime) *OutHasGameStateTime = false;
		if (!World) return 0.0;
		if (const AGameStateBase* GS = World->GetGameState())
		{
			const double T = GS->GetServerWorldTimeSeconds();
			if (OutHasGameStateTime && T > 0.0)
			{
				*OutHasGameStateTime = true;
			}
			return T;
		}
		return World->GetTimeSeconds();
	}

	static const APlayerController* FindAmbientGuest(
		const USkeletalMeshComponent& Body,
		float RadiusCm)
	{
		const UWorld* World = Body.GetWorld();
		const AActor* Owner = Body.GetOwner();
		if (!World || !Owner) return nullptr;

		const FVector KeeperLoc = Owner->GetActorLocation();
		const FVector KeeperFwd = Owner->GetActorForwardVector(); // Points out across the bar counter into the taproom
		const float RadiusSq = FMath::Square(RadiusCm);

		for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
		{
			const APlayerController* PC = It->Get();
			if (!IsValid(PC) || !PC->IsLocalController()) continue;
			const APawn* Pawn = PC->GetPawn();
			if (!IsValid(Pawn)) continue;

			const FVector Delta = Pawn->GetActorLocation() - KeeperLoc;
			if (FMath::Abs(Delta.Z) > 165.0) continue;
			const double DistSq2D = Delta.SizeSquared2D();
			if (DistSq2D > RadiusSq || DistSq2D < 100.0) continue;

			const FVector Dir2D = FVector(Delta.X, Delta.Y, 0.0).GetSafeNormal();
			if (FVector::DotProduct(Dir2D, FVector(KeeperFwd.X, KeeperFwd.Y, 0.0).GetSafeNormal()) > 0.12)
			{
				return PC;
			}
		}
		return nullptr;
	}

	void BeginFootPlantedTurn(const USkeletalMeshComponent& Body, float GoalYaw)
	{
		StartYaw = Body.GetRelativeRotation().Yaw;
		Angle = FMath::FindDeltaAngleDegrees(StartYaw, GoalYaw);
		if (FMath::Abs(Angle) < 3.f)
		{
			Angle = 0.f;
			return;
		}
		Duration = FMath::GetMappedRangeValueClamped(FVector2D(0., 180.), FVector2D(.17, .46), FMath::Abs(Angle));
		Elapsed = 0.f;
	}

	void AdvanceTurnFrame(USkeletalMeshComponent& Body, const APlayerController* Viewer, bool bAllowReturnToCounter, float DeltaSeconds)
	{
		if (Duration <= 0.f)
		{
			const APawn* Pawn = Viewer && Viewer->IsLocalController() && Viewer->GetWorld() == Body.GetWorld()
				? Viewer->GetPawn() : nullptr;
			if (Pawn && Body.GetOwner())
			{
				PostConversationIdleSec = 0.f;
				const FVector Towards = Pawn->GetActorLocation() - Body.GetComponentLocation();
				if (Towards.SizeSquared2D() <= UE_KINDA_SMALL_NUMBER) return;
				const FVector ParentDirection = Body.GetAttachParent()
					? Body.GetAttachParent()->GetSocketTransform(Body.GetAttachSocketName()).InverseTransformVectorNoScale(Towards)
					: Towards;
				const float Goal = ParentDirection.Rotation().Yaw - 90.f;
				BeginFootPlantedTurn(Body, Goal);
				if (Duration <= 0.f) return;
			}
			else if (bAllowReturnToCounter)
			{
				const float RestDelta = FMath::Abs(FMath::FindDeltaAngleDegrees(Body.GetRelativeRotation().Yaw, FResidentConversationFacing::RestYaw));
				if (RestDelta >= 3.f)
				{
					PostConversationIdleSec += FMath::Max(DeltaSeconds, 0.f);
					if (PostConversationIdleSec >= ReturnToCounterDelaySec)
					{
						BeginFootPlantedTurn(Body, FResidentConversationFacing::RestYaw);
						PostConversationIdleSec = 0.f;
					}
				}
				else
				{
					PostConversationIdleSec = 0.f;
				}
				if (Duration <= 0.f) return;
			}
			else
			{
				return;
			}
		}
		Elapsed += FMath::Max(DeltaSeconds, 0.f);
		const float T = FMath::Min(Elapsed / Duration, 1.f);
		BodyTravel = Angle * FMath::SmoothStep(0.f, 1.f, T);
		Body.SetRelativeRotation(FRotator(0., StartYaw + BodyTravel, 0.));
		if (T >= 1.f)
		{
			Duration = 0.f;
			return;
		}

		const int32 Lead = Angle > 0.f ? 0 : 1;
		if (FMath::Abs(Angle) > 88.f)
		{
			if (T < .5f) Step[Lead].Swing(T, 0.f, .30f, 0.f, Angle * .5f);
			else Step[Lead].Swing(T, .70f, 1.f, Angle * .5f, Angle);
			Step[1 - Lead].Swing(T, .30f, .70f, 0.f, Angle);
		}
		else
		{
			Step[Lead].Swing(T, 0.f, .5f, 0.f, Angle);
			Step[1 - Lead].Swing(T, .5f, 1.f, 0.f, Angle);
		}
	}

	virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override
	{
		FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);

		auto* Anim = CastChecked<UTavernKeeperAnimInstance>(InAnimInstance);
		USkeletalMeshComponent* Body = Anim->GetSkelMeshComponent();
		const UAnimSequence* Idle = Anim->IdleClip.Get();
		SnapIdle = Idle;

		if (!Idle || !Body)
		{
			SnapAction = nullptr;
			SnapActionAlpha = 0.f;
			return;
		}

		const float IdleLen = Idle->GetPlayLength();
		bool bHasGSTime = false;
		const double ServerTime = GetSyncWorldTime(Body->GetWorld(), &bHasGSTime);

		// Deterministic preview mode (for headless D3D12 verification across all 5 clips)
		if (Anim->bPreviewOverride)
		{
			if (Anim->PreviewClipIndex >= 0 && Anim->RandomClips.IsValidIndex(Anim->PreviewClipIndex) && Anim->RandomClips[Anim->PreviewClipIndex])
			{
				const UAnimSequence* Clip = Anim->RandomClips[Anim->PreviewClipIndex].Get();
				const float CLen = FMath::Max(Clip->GetPlayLength(), 0.01f);
				SnapAction = Clip;
				SnapActionTime = FMath::Clamp(Anim->PreviewTimeSeconds, 0.f, CLen);
				SnapActionAlpha = 1.f;
				SnapIdleTime = 0.f;
			}
			else
			{
				SnapAction = nullptr;
				SnapActionAlpha = 0.f;
				SnapIdleTime = IdleLen > 0.f ? FMath::Fmod(FMath::Max(Anim->PreviewTimeSeconds, 0.f), IdleLen) : 0.f;
			}
			return;
		}

		const APlayerController* ConvViewer = Anim->ConversationPlayer.Get();
		const bool bInConversation = ConvViewer && ConvViewer->IsLocalController() && ConvViewer->GetPawn() && ConvViewer->GetWorld() == Body->GetWorld();

		// Consume wake-from-sleep resync request OR late-arriving replicated GameState clock on remote clients.
		const bool bWakeResync = Anim->bNeedsClockResync;
		Anim->bNeedsClockResync = false;
		const bool bFirstGSTime = (!bSyncedWithGameState && bHasGSTime);
		if (bHasGSTime)
		{
			bSyncedWithGameState = true;
		}

		// Keep base Idle synchronized with live server time (eliminates remote-client clock drift & wake-up jump).
		if ((!bInitializedTime || bWakeResync || bFirstGSTime) && IdleLen > 0.f)
		{
			IdleTime = static_cast<float>(FMath::Fmod(FMath::Max(ServerTime, 0.0), static_cast<double>(IdleLen)));
			bInitializedTime = true;
		}
		else if (IdleLen > 0.f)
		{
			IdleTime = FMath::Fmod(IdleTime + FMath::Max(DeltaSeconds, 0.f), IdleLen);
		}

		// When waking from invisible off-floor sleep outside conversation, quietly square back to bar counter.
		if (bWakeResync && !bInConversation)
		{
			Duration = 0.f;
			PostConversationIdleSec = 0.f;
			Body->SetRelativeRotation(FRotator(0., FResidentConversationFacing::RestYaw, 0.));
		}

		// Evaluate deterministic server-clock random action window
		float DesiredAlpha = 0.f;
		int32 DesiredIdx = INDEX_NONE;
		float DesiredTime = 0.f;
		const int32 NumRandom = Anim->RandomClips.Num();
		const bool bFacingCounterSquarely = FMath::Abs(FMath::FindDeltaAngleDegrees(Body->GetRelativeRotation().Yaw, FResidentConversationFacing::RestYaw)) < 6.f;

		if (!bInConversation && Duration <= 0.f && bFacingCounterSquarely && NumRandom > 0)
		{
			const int64 CycleIdx = FMath::FloorToInt64(FMath::Max(ServerTime, 0.0) / CycleDurationSec);
			const double CycleLocal = FMath::Max(ServerTime, 0.0) - static_cast<double>(CycleIdx) * CycleDurationSec;
			const double StartOffset = PickStartOffsetSec(CycleIdx);
			const int32 CandIdx = PickClipForCycle(CycleIdx, NumRandom);

			if (Anim->RandomClips.IsValidIndex(CandIdx) && Anim->RandomClips[CandIdx])
			{
				const float ClipLen = Anim->RandomClips[CandIdx]->GetPlayLength();
				const double LocalActionTime = CycleLocal - StartOffset;
				if (ClipLen > 0.2f && LocalActionTime >= 0.0 && LocalActionTime <= static_cast<double>(ClipLen))
				{
					DesiredIdx = CandIdx;
					DesiredTime = static_cast<float>(LocalActionTime);
					const float InW = FMath::Clamp(DesiredTime / ActionFadeInSec, 0.f, 1.f);
					const float OutW = FMath::Clamp((ClipLen - DesiredTime) / ActionFadeOutSec, 0.f, 1.f);
					DesiredAlpha = FMath::Min(InW, OutW);
				}
			}
		}

		if (bWakeResync && !bInConversation)
		{
			// Silent instant alignment on wake-up from off-floor sleep so stale 20-second-old poses never ghost in!
			CurrentActionIdx = DesiredIdx;
			CurrentActionTime = DesiredTime;
			ActionBlendAlpha = DesiredAlpha;
		}
		else if (DesiredIdx != INDEX_NONE)
		{
			if (CurrentActionIdx != DesiredIdx)
			{
				// Switching to a new cycle action: only swap once fully faded back into Idle (zero pop!)
				if (ActionBlendAlpha <= 0.01f)
				{
					CurrentActionIdx = DesiredIdx;
					CurrentActionTime = DesiredTime;
					ActionBlendAlpha = FMath::FInterpConstantTo(ActionBlendAlpha, DesiredAlpha, DeltaSeconds, 1.f / ActionFadeInSec);
				}
				else
				{
					ActionBlendAlpha = FMath::FInterpConstantTo(ActionBlendAlpha, 0.f, DeltaSeconds, 1.f / InterruptFadeSec);
				}
			}
			else
			{
				CurrentActionTime = DesiredTime;
				const float Rate = (DesiredAlpha < ActionBlendAlpha) ? (1.f / ActionFadeOutSec) : (1.f / InterruptFadeSec);
				ActionBlendAlpha = FMath::FInterpConstantTo(ActionBlendAlpha, DesiredAlpha, DeltaSeconds, Rate);
			}
		}
		else
		{
			// Outside action window, turning, or interrupted by conversation -> gently cross-fade back to Idle
			if (CurrentActionIdx != INDEX_NONE && Anim->RandomClips.IsValidIndex(CurrentActionIdx) && Anim->RandomClips[CurrentActionIdx])
			{
				const float ClipLen = Anim->RandomClips[CurrentActionIdx]->GetPlayLength();
				CurrentActionTime = FMath::Min(CurrentActionTime + FMath::Max(DeltaSeconds, 0.f), ClipLen);
			}
			ActionBlendAlpha = FMath::FInterpConstantTo(ActionBlendAlpha, 0.f, DeltaSeconds, 1.f / InterruptFadeSec);
			if (ActionBlendAlpha <= KINDA_SMALL_NUMBER)
			{
				CurrentActionIdx = INDEX_NONE;
				ActionBlendAlpha = 0.f;
			}
		}

		SnapIdleTime = IdleTime;
		SnapAction = (CurrentActionIdx != INDEX_NONE && Anim->RandomClips.IsValidIndex(CurrentActionIdx))
			? Anim->RandomClips[CurrentActionIdx].Get()
			: nullptr;
		SnapActionTime = CurrentActionTime;
		SnapActionAlpha = SnapAction ? FMath::Clamp(ActionBlendAlpha, 0.f, 1.f) : 0.f;

		// Foot-planted conversation turn + gentle return to bar counter (RestYaw) after chat ends
		AdvanceTurnFrame(*Body, bInConversation ? ConvViewer : nullptr, !bInConversation && SnapActionAlpha <= 0.05f, DeltaSeconds);

		// Gaze: full tracking in conversation; soft ambient glance at approaching bar guests unless listening to the Bard!
		const bool bListeningToBard = (CurrentActionIdx == Anim->ListenBardClipIndex) && (SnapActionAlpha > 0.2f);
		const APlayerController* GazeViewer = nullptr;
		if (bInConversation)
		{
			GazeViewer = ConvViewer;
		}
		else if (!bListeningToBard)
		{
			GazeViewer = FindAmbientGuest(*Body, Anim->AmbientGazeRadiusCm);
		}
		Gaze.UpdateTarget(*Body, GazeViewer, DeltaSeconds);
	}

	virtual bool Evaluate(FPoseContext& Output) override
	{
		if (!SnapIdle)
		{
			Output.ResetToRefPose();
			return true;
		}

		FAnimationPoseData BaseData(Output);
		SnapIdle->GetAnimationPose(BaseData, FAnimExtractContext(static_cast<double>(SnapIdleTime), false));

		if (SnapAction && SnapActionAlpha > ZERO_ANIMWEIGHT_THRESH)
		{
			const float SmoothAlpha = FMath::SmoothStep(0.f, 1.f, SnapActionAlpha);
			if (SmoothAlpha >= 1.f - ZERO_ANIMWEIGHT_THRESH)
			{
				SnapAction->GetAnimationPose(BaseData, FAnimExtractContext(static_cast<double>(SnapActionTime), false));
			}
			else
			{
				FPoseContext ActionCtx(Output);
				FAnimationPoseData ActionData(ActionCtx);
				SnapAction->GetAnimationPose(ActionData, FAnimExtractContext(static_cast<double>(SnapActionTime), false));
				// BlendTwoPosesTogetherInPlace(PoseA, PoseB, WeightOfPoseA)
				FAnimationRuntime::BlendTwoPosesTogetherInPlace(BaseData, ActionData, 1.f - SmoothAlpha);
			}
		}

		if (Duration > 0.f)
		{
			ApplyFootsteps(Output);
		}
		Gaze.Apply(Output);
		return true;
	}

	void ApplyFootsteps(FPoseContext& Output)
	{
		const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
		const auto Compact = [&Bones](FName Name)
		{
			const int32 Index = Bones.GetPoseBoneIndexForBoneName(Name);
			return Index == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE) : Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Index));
		};
		static const FName PelvisName(TEXT("pelvis")), RightFoot(TEXT("foot_r")), LeftFoot(TEXT("foot_l"));
		const FCompactPoseBoneIndex Pelvis = Compact(PelvisName);
		const FCompactPoseBoneIndex Feet[] = { Compact(RightFoot), Compact(LeftFoot) };
		if (Pelvis == INDEX_NONE || Feet[0] == INDEX_NONE || Feet[1] == INDEX_NONE) return;

		FCSPose<FCompactPose> Pose;
		Pose.InitPose(Output.Pose);
		FTransform Target[2];
		FVector KneeDirection[2];
		FCompactPoseBoneIndex Thigh[2], Calf[2];
		for (int32 I = 0; I < 2; ++I)
		{
			Calf[I] = Bones.GetParentBoneIndex(Feet[I]);
			if (Calf[I] == INDEX_NONE) return;
			Thigh[I] = Bones.GetParentBoneIndex(Calf[I]);
			if (Thigh[I] == INDEX_NONE) return;
			const FTransform& Ankle = Pose.GetComponentSpaceTransform(Feet[I]);
			const FVector Hip = Pose.GetComponentSpaceTransform(Thigh[I]).GetLocation();
			const FVector Knee = Pose.GetComponentSpaceTransform(Calf[I]).GetLocation();
			const FVector Axis = (Ankle.GetLocation() - Hip).GetSafeNormal();
			const float LocalYaw = Step[I].Angle - BodyTravel;
			const FQuat FootTurn(FVector::UpVector, FMath::DegreesToRadians(LocalYaw));
			Target[I] = Ankle;
			Target[I].SetRotation((FootTurn * Ankle.GetRotation()).GetNormalized());
			Target[I].SetLocation(FootTurn.RotateVector(Ankle.GetLocation()) + FVector(0., 0., Step[I].Lift));
			FVector Bend = FVector::VectorPlaneProject(Knee - Hip, Axis);
			if (!Bend.Normalize()) Bend = FVector::RightVector;
			KneeDirection[I] = FQuat(FVector::UpVector, FMath::DegreesToRadians(.4f * LocalYaw)).RotateVector(Bend);
		}

		const int32 Planted = Step[0].Lift > Step[1].Lift ? 1 : 0;
		const float Weight = FMath::Max(Step[0].Lift, Step[1].Lift) / 7.f;
		FTransform Hips = Pose.GetComponentSpaceTransform(Pelvis);
		const FVector ToSupport = (Target[Planted].GetLocation() - Hips.GetLocation()).GetSafeNormal2D();
		FVector Shift = Weight * (1.8f * ToSupport - FVector(0., 0., 1.0));
		for (int32 I = 0; I < 2; ++I)
		{
			const FVector H = Pose.GetComponentSpaceTransform(Thigh[I]).GetLocation();
			const FVector K = Pose.GetComponentSpaceTransform(Calf[I]).GetLocation();
			const FVector F = Pose.GetComponentSpaceTransform(Feet[I]).GetLocation();
			const double Reach = FMath::Max(FVector::Distance(H, F), .995 * (FVector::Distance(H, K) + FVector::Distance(K, F)));
			const FVector Span = H + Shift - Target[I].GetLocation();
			const double Height = FMath::Sqrt(FMath::Max(0., Reach * Reach - Span.SizeSquared2D()));
			Shift.Z -= FMath::Max(0., Span.Z - Height);
		}
		Hips.AddToTranslation(Shift);
		TArray<FBoneTransform, TInlineAllocator<1>> PelvicChange;
		PelvicChange.Emplace(Pelvis, Hips);
		Pose.LocalBlendCSBoneTransforms(PelvicChange, 1.f);
		for (int32 I = 0; I < 2; ++I)
		{
			FTransform Hip = Pose.GetComponentSpaceTransform(Thigh[I]);
			FTransform Knee = Pose.GetComponentSpaceTransform(Calf[I]);
			FTransform Ankle = Pose.GetComponentSpaceTransform(Feet[I]);
			const FVector Pole = Hip.GetLocation() + KneeDirection[I] * 80.;
			AnimationCore::SolveTwoBoneIK(Hip, Knee, Ankle, Pole, Target[I].GetLocation(), false, 1., 1.);
			Ankle.SetRotation(Target[I].GetRotation());
			TArray<FBoneTransform, TInlineAllocator<3>> Leg;
			Leg.Emplace(Thigh[I], Hip);
			Leg.Emplace(Calf[I], Knee);
			Leg.Emplace(Feet[I], Ankle);
			Pose.LocalBlendCSBoneTransforms(Leg, 1.f);
		}
		FCSPose<FCompactPose>::ConvertComponentPosesToLocalPosesSafe(Pose, Output.Pose);
	}
};
} // namespace TavernKeeperAnim

void UTavernKeeperAnimInstance::SetClips(UAnimSequence* InIdle, const TArray<UAnimSequence*>& InRandomClips, int32 InListenBardIndex)
{
	IdleClip = InIdle;
	RandomClips.Reset(InRandomClips.Num());
	for (UAnimSequence* Clip : InRandomClips)
	{
		if (Clip)
		{
			RandomClips.Add(Clip);
		}
	}
	ListenBardClipIndex = InListenBardIndex;
}

void UTavernKeeperAnimInstance::ResyncToServerClock()
{
	bNeedsClockResync = true;
}

void UTavernKeeperAnimInstance::SetPreviewPose(int32 InClipIndex, float InTimeSeconds)
{
	bPreviewOverride = true;
	PreviewClipIndex = InClipIndex;
	PreviewTimeSeconds = InTimeSeconds;
}

void UTavernKeeperAnimInstance::ClearPreviewPose()
{
	bPreviewOverride = false;
	PreviewClipIndex = -1;
	PreviewTimeSeconds = 0.f;
}

FAnimInstanceProxy* UTavernKeeperAnimInstance::CreateAnimInstanceProxy()
{
	return new TavernKeeperAnim::FTavernKeeperAnimProxy(this);
}
