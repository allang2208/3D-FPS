#include "TavernChefAnimInstance.h"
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

namespace TavernChefAnim
{
constexpr float ActionFadeInSec = 0.42f;
constexpr float ActionFadeOutSec = 0.44f;
constexpr float InterruptFadeSec = 0.28f;
constexpr float WalkBlendInRate = 4.2f;
constexpr float WalkBlendOutRate = 3.8f;
constexpr float ReturnToRestDelaySec = 1.1f;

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

struct FTavernChefAnimProxy final : public FAnimInstanceProxy
{
	explicit FTavernChefAnimProxy(UAnimInstance* InOwner) : FAnimInstanceProxy(InOwner) {}

	// Thread-safe snapshots populated strictly on Game Thread in PreUpdate, read in parallel Evaluate.
	const UAnimSequence* SnapIdle = nullptr;
	const UAnimSequence* SnapAction = nullptr;
	const UAnimSequence* SnapStroll = nullptr;
	float SnapIdleTime = 0.f;
	float SnapActionTime = 0.f;
	float SnapActionAlpha = 0.f;
	float SnapStrollTime = 0.f;
	float SnapWalkAlpha = 0.f;

	bool bInitializedTime = false;
	bool bSyncedWithGameState = false;

	// Persistent playback state
	float IdleTime = 0.f;
	float StrollTime = 0.f;
	float CurrentWalkAlpha = 0.f;
	float CurrentActionAlpha = 0.f;
	int32 CurrentActionIdx = INDEX_NONE;
	float CurrentActionTime = 0.f;

	// Foot-planted conversation turn & head/neck gaze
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

	static const UAnimSequence* ResolveActionClip(const UTavernChefAnimInstance* Anim, int32 Idx)
	{
		if (!Anim) return nullptr;
		if (Idx == 0) return Anim->ArmsCrossedClip.Get();
		if (Idx == 1) return Anim->ApproveNodClip.Get();
		return nullptr;
	}

	static const APlayerController* FindAmbientKitchenGuest(
		const USkeletalMeshComponent& Body,
		float RadiusCm)
	{
		const UWorld* World = Body.GetWorld();
		const AActor* Owner = Body.GetOwner();
		if (!World || !Owner) return nullptr;

		const FVector ChefLoc = Owner->GetActorLocation();
		const FVector ChefFwd = Owner->GetActorForwardVector();
		const float RadiusSq = FMath::Square(RadiusCm);

		for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
		{
			const APlayerController* PC = It->Get();
			if (!IsValid(PC) || !PC->IsLocalController()) continue;
			const APawn* Pawn = PC->GetPawn();
			if (!IsValid(Pawn)) continue;

			const FVector Delta = Pawn->GetActorLocation() - ChefLoc;
			if (FMath::Abs(Delta.Z) > 155.0) continue;
			const double DistSq2D = Delta.SizeSquared2D();
			if (DistSq2D > RadiusSq || DistSq2D < 100.0) continue;

			const FVector Dir2D = FVector(Delta.X, Delta.Y, 0.0).GetSafeNormal();
			if (FVector::DotProduct(Dir2D, FVector(ChefFwd.X, ChefFwd.Y, 0.0).GetSafeNormal()) > 0.15)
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

	void AdvanceTurnFrame(USkeletalMeshComponent& Body, const APlayerController* Viewer, bool bAllowReturnToRest, float DeltaSeconds)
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
			else if (bAllowReturnToRest)
			{
				const float RestDelta = FMath::Abs(FMath::FindDeltaAngleDegrees(Body.GetRelativeRotation().Yaw, FResidentConversationFacing::RestYaw));
				if (RestDelta >= 3.f)
				{
					PostConversationIdleSec += FMath::Max(DeltaSeconds, 0.f);
					if (PostConversationIdleSec >= ReturnToRestDelaySec)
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

		auto* Anim = CastChecked<UTavernChefAnimInstance>(InAnimInstance);
		USkeletalMeshComponent* Body = Anim->GetSkelMeshComponent();
		const UAnimSequence* Idle = Anim->IdleClip.Get();
		const UAnimSequence* Stroll = Anim->StrollClip.Get();
		SnapIdle = Idle;
		SnapStroll = Stroll;

		if (!Idle || !Body)
		{
			SnapAction = nullptr;
			SnapActionAlpha = 0.f;
			SnapWalkAlpha = 0.f;
			return;
		}

		const float IdleLen = Idle->GetPlayLength();
		const float StrollLen = Stroll ? Stroll->GetPlayLength() : 0.f;
		bool bHasGSTime = false;
		const double ServerTime = GetSyncWorldTime(Body->GetWorld(), &bHasGSTime);

		// Deterministic preview override for headless D3D12 multi-frame visual QA
		if (Anim->bPreviewOverride)
		{
			Duration = 0.f;
			SnapWalkAlpha = 0.f;
			SnapAction = nullptr;
			SnapActionAlpha = 0.f;
			SnapIdleTime = 0.f;
			SnapStrollTime = 0.f;
			if (Anim->PreviewClipIndex == 0 || Anim->PreviewClipIndex == 1)
			{
				if (const UAnimSequence* ActClip = ResolveActionClip(Anim, Anim->PreviewClipIndex))
				{
					const float CLen = FMath::Max(ActClip->GetPlayLength(), 0.01f);
					SnapAction = ActClip;
					SnapActionTime = FMath::Clamp(Anim->PreviewTimeSeconds, 0.f, CLen);
					SnapActionAlpha = 1.f;
				}
			}
			else if (Anim->PreviewClipIndex == 2 && Stroll && StrollLen > 0.01f)
			{
				SnapStrollTime = FMath::Fmod(FMath::Max(Anim->PreviewTimeSeconds, 0.f), StrollLen);
				SnapWalkAlpha = 1.f;
			}
			else if (IdleLen > 0.01f)
			{
				SnapIdleTime = FMath::Fmod(FMath::Max(Anim->PreviewTimeSeconds, 0.f), IdleLen);
			}
			return;
		}

		const APlayerController* ConvViewer = Anim->ConversationPlayer.Get();
		const bool bInConversation = ConvViewer && ConvViewer->IsLocalController() && ConvViewer->GetPawn() && ConvViewer->GetWorld() == Body->GetWorld();

		// Consume wake-from-sleep resync request OR late-arriving GameState server time on remote clients.
		const bool bWakeResync = Anim->bNeedsClockResync;
		Anim->bNeedsClockResync = false;
		const bool bFirstGSTime = (!bSyncedWithGameState && bHasGSTime);
		if (bHasGSTime)
		{
			bSyncedWithGameState = true;
		}

		if ((!bInitializedTime || bWakeResync || bFirstGSTime) && IdleLen > 0.f)
		{
			IdleTime = static_cast<float>(FMath::Fmod(FMath::Max(ServerTime, 0.0), static_cast<double>(IdleLen)));
			if (StrollLen > 0.f)
			{
				StrollTime = static_cast<float>(FMath::Fmod(FMath::Max(ServerTime * 0.62, 0.0), static_cast<double>(StrollLen)));
			}
			bInitializedTime = true;
		}
		else if (IdleLen > 0.f)
		{
			IdleTime = FMath::Fmod(IdleTime + FMath::Max(DeltaSeconds, 0.f), IdleLen);
		}

		if (bWakeResync && !bInConversation)
		{
			Duration = 0.f;
			PostConversationIdleSec = 0.f;
			Body->SetRelativeRotation(FRotator(0., FResidentConversationFacing::RestYaw, 0.));
		}

		const float RestDeltaDeg = FMath::Abs(FMath::FindDeltaAngleDegrees(Body->GetRelativeRotation().Yaw, FResidentConversationFacing::RestYaw));
		Anim->bBodyTurnedForConversation = (RestDeltaDeg >= 3.f || Duration > 0.f);

		// Walk blend & speed-matched stride clock (0.00 cm/s foot slide!)
		const float GoalWalkAlpha = (!bInConversation && Stroll && !Anim->bBodyTurnedForConversation)
			? FMath::Clamp(Anim->TargetWalkAlpha, 0.f, 1.f)
			: 0.f;
		if (bWakeResync && !bInConversation)
		{
			CurrentWalkAlpha = GoalWalkAlpha;
		}
		else
		{
			const float Rate = (GoalWalkAlpha >= CurrentWalkAlpha) ? WalkBlendInRate : WalkBlendOutRate;
			CurrentWalkAlpha = FMath::FInterpConstantTo(CurrentWalkAlpha, GoalWalkAlpha, FMath::Max(DeltaSeconds, 0.f), Rate);
		}
		if (Stroll && StrollLen > 0.01f && CurrentWalkAlpha > ZERO_ANIMWEIGHT_THRESH)
		{
			const float SpeedCmS = FMath::Clamp(Anim->TargetWalkSpeedCmS, 28.f, 180.f);
			const float PlayRate = SpeedCmS / UTavernChefAnimInstance::NaturalStrollSpeedCmS;
			StrollTime = FMath::Fmod(StrollTime + FMath::Max(DeltaSeconds, 0.f) * PlayRate, StrollLen);
		}

		// Station actions (ArmsCrossedLook / ApproveNod) driven cleanly when standing still & not conversing
		int32 WantedIdx = INDEX_NONE;
		float WantedTime = 0.f;
		float WantedAlpha = 0.f;
		const bool bCanPlayStationAction = !bInConversation && Duration <= 0.f && RestDeltaDeg < 6.f && CurrentWalkAlpha < 0.08f;
		if (bCanPlayStationAction && Anim->DesiredActionIndex != INDEX_NONE && Anim->DesiredActionAlpha > ZERO_ANIMWEIGHT_THRESH)
		{
			if (const UAnimSequence* CandClip = ResolveActionClip(Anim, Anim->DesiredActionIndex))
			{
				const float CLen = CandClip->GetPlayLength();
				if (CLen > 0.2f)
				{
					WantedIdx = Anim->DesiredActionIndex;
					WantedTime = FMath::Clamp(Anim->DesiredActionTime, 0.f, CLen);
					const float InW = FMath::Clamp(WantedTime / ActionFadeInSec, 0.f, 1.f);
					const float OutW = FMath::Clamp((CLen - WantedTime) / ActionFadeOutSec, 0.f, 1.f);
					WantedAlpha = FMath::Min(Anim->DesiredActionAlpha, FMath::Min(InW, OutW));
				}
			}
		}

		if (bWakeResync && !bInConversation)
		{
			CurrentActionIdx = WantedIdx;
			CurrentActionTime = WantedTime;
			CurrentActionAlpha = WantedAlpha;
		}
		else if (WantedIdx != INDEX_NONE)
		{
			if (CurrentActionIdx != WantedIdx)
			{
				if (CurrentActionAlpha <= 0.01f)
				{
					CurrentActionIdx = WantedIdx;
					CurrentActionTime = WantedTime;
					CurrentActionAlpha = FMath::FInterpConstantTo(CurrentActionAlpha, WantedAlpha, DeltaSeconds, 1.f / ActionFadeInSec);
				}
				else
				{
					CurrentActionAlpha = FMath::FInterpConstantTo(CurrentActionAlpha, 0.f, DeltaSeconds, 1.f / InterruptFadeSec);
				}
			}
			else
			{
				CurrentActionTime = WantedTime;
				const float Rate = (WantedAlpha < CurrentActionAlpha) ? (1.f / ActionFadeOutSec) : (1.f / InterruptFadeSec);
				CurrentActionAlpha = FMath::FInterpConstantTo(CurrentActionAlpha, WantedAlpha, DeltaSeconds, Rate);
			}
		}
		else
		{
			if (const UAnimSequence* PrevClip = ResolveActionClip(Anim, CurrentActionIdx))
			{
				CurrentActionTime = FMath::Min(CurrentActionTime + FMath::Max(DeltaSeconds, 0.f), PrevClip->GetPlayLength());
			}
			CurrentActionAlpha = FMath::FInterpConstantTo(CurrentActionAlpha, 0.f, DeltaSeconds, 1.f / InterruptFadeSec);
			if (CurrentActionAlpha <= KINDA_SMALL_NUMBER)
			{
				CurrentActionIdx = INDEX_NONE;
				CurrentActionAlpha = 0.f;
			}
		}

		SnapIdleTime = IdleTime;
		SnapStrollTime = StrollTime;
		SnapWalkAlpha = FMath::Clamp(CurrentWalkAlpha, 0.f, 1.f);
		SnapAction = ResolveActionClip(Anim, CurrentActionIdx);
		SnapActionTime = CurrentActionTime;
		SnapActionAlpha = SnapAction ? FMath::Clamp(CurrentActionAlpha, 0.f, 1.f) : 0.f;

		// Foot-planted conversation turn (pauses patrol walk while talking, returns cleanly to RestYaw afterward)
		AdvanceTurnFrame(*Body, bInConversation ? ConvViewer : nullptr, !bInConversation && SnapActionAlpha <= 0.05f && SnapWalkAlpha <= 0.05f, DeltaSeconds);

		// Re-evaluate post-turn status so AVillageTavernChef knows immediately when Body has squared back to RestYaw
		const float PostRestDelta = FMath::Abs(FMath::FindDeltaAngleDegrees(Body->GetRelativeRotation().Yaw, FResidentConversationFacing::RestYaw));
		Anim->bBodyTurnedForConversation = (PostRestDelta >= 3.f || Duration > 0.f);

		// Gaze: full tracking in conversation; soft ambient kitchen glance when standing idle (yields during stroll & head-scan!)
		const APlayerController* GazeViewer = nullptr;
		if (bInConversation)
		{
			GazeViewer = ConvViewer;
		}
		else if (SnapWalkAlpha < 0.1f && SnapActionAlpha < 0.15f)
		{
			GazeViewer = FindAmbientKitchenGuest(*Body, Anim->AmbientGazeRadiusCm);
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

		// Layer 1: Stationary Chef action (ArmsCrossedLook or ApproveNod)
		if (SnapAction && SnapActionAlpha > ZERO_ANIMWEIGHT_THRESH)
		{
			const float SmoothAct = FMath::SmoothStep(0.f, 1.f, SnapActionAlpha);
			if (SmoothAct >= 1.f - ZERO_ANIMWEIGHT_THRESH)
			{
				SnapAction->GetAnimationPose(BaseData, FAnimExtractContext(static_cast<double>(SnapActionTime), false));
			}
			else
			{
				FPoseContext ActCtx(Output);
				FAnimationPoseData ActData(ActCtx);
				SnapAction->GetAnimationPose(ActData, FAnimExtractContext(static_cast<double>(SnapActionTime), false));
				FAnimationRuntime::BlendTwoPosesTogetherInPlace(BaseData, ActData, 1.f - SmoothAct);
			}
		}

		// Layer 2: Kitchen inspection stroll (optical-mocap loop)
		if (SnapStroll && SnapWalkAlpha > ZERO_ANIMWEIGHT_THRESH)
		{
			const float SmoothWalk = FMath::SmoothStep(0.f, 1.f, SnapWalkAlpha);
			if (SmoothWalk >= 1.f - ZERO_ANIMWEIGHT_THRESH)
			{
				SnapStroll->GetAnimationPose(BaseData, FAnimExtractContext(static_cast<double>(SnapStrollTime), false));
			}
			else
			{
				FPoseContext WalkCtx(Output);
				FAnimationPoseData WalkData(WalkCtx);
				SnapStroll->GetAnimationPose(WalkData, FAnimExtractContext(static_cast<double>(SnapStrollTime), false));
				FAnimationRuntime::BlendTwoPosesTogetherInPlace(BaseData, WalkData, 1.f - SmoothWalk);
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
} // namespace TavernChefAnim

void UTavernChefAnimInstance::SetClips(
	UAnimSequence* InIdle,
	UAnimSequence* InArmsCrossed,
	UAnimSequence* InApproveNod,
	UAnimSequence* InStroll)
{
	IdleClip = InIdle;
	ArmsCrossedClip = InArmsCrossed;
	ApproveNodClip = InApproveNod;
	StrollClip = InStroll;
}

void UTavernChefAnimInstance::SetPatrolMotion(
	float InWalkAlpha,
	float InWalkSpeedCmS,
	int32 InActionIndex,
	float InActionTime,
	float InActionAlpha)
{
	TargetWalkAlpha = InWalkAlpha;
	TargetWalkSpeedCmS = InWalkSpeedCmS;
	DesiredActionIndex = InActionIndex;
	DesiredActionTime = InActionTime;
	DesiredActionAlpha = InActionAlpha;
}

void UTavernChefAnimInstance::ResyncToServerClock()
{
	bNeedsClockResync = true;
}

void UTavernChefAnimInstance::SetPreviewPose(int32 InClipIndex, float InTimeSeconds)
{
	bPreviewOverride = true;
	PreviewClipIndex = InClipIndex;
	PreviewTimeSeconds = InTimeSeconds;
}

void UTavernChefAnimInstance::ClearPreviewPose()
{
	bPreviewOverride = false;
	PreviewClipIndex = -1;
	PreviewTimeSeconds = 0.f;
}

FAnimInstanceProxy* UTavernChefAnimInstance::CreateAnimInstanceProxy()
{
	return new TavernChefAnim::FTavernChefAnimProxy(this);
}
