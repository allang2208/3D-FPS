#include "SymbioticHeartAnimInstance.h"

#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNode_TransitionPoseEvaluator.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "AnimationRuntime.h"
#include "AnimNodes/AnimNode_SequenceEvaluator.h"
#include "BoneContainer.h"
#include "BonePose.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace
{
constexpr TCHAR SymbioticIdleAnimPath[]      = TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_Idle.A_SymbioticHeart_Idle");
constexpr TCHAR SymbioticWalkAnimPath[]      = TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_Walk.A_SymbioticHeart_Walk");
constexpr TCHAR SymbioticHitReactAnimPath[]  = TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_HitReact.A_SymbioticHeart_HitReact");
constexpr TCHAR SymbioticStunLoopAnimPath[]  = TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_StunLoop.A_SymbioticHeart_StunLoop");
constexpr TCHAR SymbioticKnockdownAnimPath[]     = TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_Knockdown.A_SymbioticHeart_Knockdown");
constexpr TCHAR SymbioticGetUpAnimPath[]         = TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_GetUp.A_SymbioticHeart_GetUp");
constexpr TCHAR SymbioticGrabChargeAnimPath[]    = TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_GrabCharge.A_SymbioticHeart_GrabCharge");
constexpr TCHAR SymbioticGrabWhiffAnimPath[]     = TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_GrabWhiff.A_SymbioticHeart_GrabWhiff");
constexpr TCHAR SymbioticGrabHoldThrowAnimPath[] = TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_GrabHoldThrow.A_SymbioticHeart_GrabHoldThrow");
constexpr TCHAR SymbioticRitualSwayAnimPath[]    = TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_RitualSway.A_SymbioticHeart_RitualSway");
constexpr TCHAR SymbioticKickAttackAnimPath[]    = TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_KickAttack.A_SymbioticHeart_KickAttack");
constexpr TCHAR SymbioticDeathAnimPath[]         = TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_Death.A_SymbioticHeart_Death");

bool IsSymbioticLocomotion(ESymbioticHeartAnimState InState)
{
	return InState == ESymbioticHeartAnimState::Idle || InState == ESymbioticHeartAnimState::Move;
}

float ComputePhysiologicalLubDub(float ClockSec, float Bpm)
{
	const float Period = 60.f / FMath::Clamp(Bpm, 30.f, 170.f);
	const float Ph = FMath::Fmod(FMath::Max(0.f, ClockSec), Period) / Period;
	const float D1 = (Ph - 0.14f) / 0.052f;
	const float D2 = (Ph - 0.34f) / 0.044f;
	const float Lub = FMath::Exp(-(D1 * D1));
	const float Dub = 0.62f * FMath::Exp(-(D2 * D2));
	return FMath::Clamp(Lub + Dub, 0.f, 1.f);
}

struct FSymbioticHeartEvalNode : FAnimNode_Base
{
	FAnimNode_SequenceEvaluator_Standalone PrimaryEval;
	FAnimNode_SequenceEvaluator_Standalone IdleEval;
	FAnimNode_SequenceEvaluator_Standalone MoveEval;
	FAnimNode_TransitionPoseEvaluator HistoryPoses[2];

	TArray<FPerBoneBlendWeight> LocoWeights;
	TArray<FPerBoneBlendWeight> FadeWeights;

	FCompactPoseBoneIndex HeartBoneIdx{ INDEX_NONE };
	FCompactPoseBoneIndex RibLeftBoneIdx{ INDEX_NONE };
	FCompactPoseBoneIndex RibRightBoneIdx{ INDEX_NONE };

	int32 LastHistorySlot = 0;
	int32 CachedBoneCount = 0;
	bool bHasHistory = false;
	uint32 SeenTransitionSerial = 0;
	float FadeDuration = 0.f;
	float FadeElapsed = 0.f;

	float MoveAlpha = 0.f;
	ESymbioticHeartAnimState CurState = ESymbioticHeartAnimState::Idle;
	float PendingFadeSeconds = 0.f;

	// Always-on procedural cardiac overlay state (replicated per-frame from PreUpdate)
	float HeartClockSec = 0.f;
	float HeartBpm = USymbioticHeartAnimInstance::DefaultHeartbeatBpm;
	float HeartAmpScale = 1.0f;
	bool bHeartActive = true;

	FSymbioticHeartEvalNode()
	{
		for (auto* Eval : { &PrimaryEval, &IdleEval, &MoveEval })
		{
			Eval->SetShouldLoop(false);
			Eval->SetTeleportToExplicitTime(true);
		}
		for (auto& H : HistoryPoses)
		{
			H.DataSource = EEvaluatorDataSource::EDS_SourcePose;
			H.EvaluatorMode = EEvaluatorMode::EM_Standard;
		}
	}

	virtual void Initialize_AnyThread(const FAnimationInitializeContext& Context) override
	{
		FAnimNode_Base::Initialize_AnyThread(Context);
		PrimaryEval.Initialize_AnyThread(Context);
		IdleEval.Initialize_AnyThread(Context);
		MoveEval.Initialize_AnyThread(Context);
		for (auto& H : HistoryPoses)
		{
			H.Initialize_AnyThread(Context);
		}
	}

	virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& Context) override
	{
		FAnimNode_Base::CacheBones_AnyThread(Context);
		PrimaryEval.CacheBones_AnyThread(Context);
		IdleEval.CacheBones_AnyThread(Context);
		MoveEval.CacheBones_AnyThread(Context);
		for (auto& H : HistoryPoses)
		{
			H.CacheBones_AnyThread(Context);
		}

		const FBoneContainer& Bones = Context.AnimInstanceProxy->GetRequiredBones();
		HeartBoneIdx    = Bones.GetCompactPoseIndexFromSkeletonIndex(Bones.GetPoseBoneIndexForBoneName(FName(TEXT("heart_core"))));
		RibLeftBoneIdx  = Bones.GetCompactPoseIndexFromSkeletonIndex(Bones.GetPoseBoneIndexForBoneName(FName(TEXT("rib_jaw_l"))));
		RibRightBoneIdx = Bones.GetCompactPoseIndexFromSkeletonIndex(Bones.GetPoseBoneIndexForBoneName(FName(TEXT("rib_jaw_r"))));

		const int32 NumBones = Bones.GetCompactPoseNumBones();
		if (NumBones != CachedBoneCount)
		{
			CachedBoneCount = NumBones;
			bHasHistory = false;
			FadeElapsed = FadeDuration;
			LocoWeights.SetNum(NumBones);
			FadeWeights.SetNum(NumBones);
			for (int32 I = 0; I < NumBones; ++I)
			{
				LocoWeights[I].SourceIndex = 0;
				LocoWeights[I].BlendWeight = 0.f;
				FadeWeights[I].SourceIndex = 0;
				FadeWeights[I].BlendWeight = 0.f;
			}
		}
	}

	virtual void Update_AnyThread(const FAnimationUpdateContext& Context) override
	{
		FAnimNode_Base::Update_AnyThread(Context);
		if (FadeElapsed < FadeDuration)
		{
			FadeElapsed += Context.GetDeltaTime();
		}
		PrimaryEval.Update_AnyThread(Context);
		IdleEval.Update_AnyThread(Context);
		MoveEval.Update_AnyThread(Context);
	}

	virtual void Evaluate_AnyThread(FPoseContext& Output) override
	{
		const bool bLoco = IsSymbioticLocomotion(CurState);
		if (bLoco)
		{
			if (IdleEval.GetSequence())
			{
				IdleEval.Evaluate_AnyThread(Output);
			}
			else
			{
				Output.ResetToRefPose();
			}

			if (MoveAlpha > 0.01f && MoveEval.GetSequence())
			{
				FPoseContext MovePose(Output);
				MoveEval.Evaluate_AnyThread(MovePose);
				if (MoveAlpha >= 0.99f)
				{
					Output = MovePose;
				}
				else if (MovePose.Pose.GetNumBones() == Output.Pose.GetNumBones())
				{
					FPoseContext IdleCopy(Output);
					IdleCopy = Output;
					FAnimationPoseData OutData(Output);
					const int32 N = LocoWeights.Num();
					for (int32 I = 0; I < N; ++I)
					{
						LocoWeights[I].SourceIndex = 0;
						LocoWeights[I].BlendWeight = MoveAlpha;
					}
					FAnimationRuntime::BlendPosesPerBoneFilter(
						IdleCopy.Pose, MakeArrayView(&MovePose.Pose, 1),
						IdleCopy.Curve, MakeArrayView(&MovePose.Curve, 1),
						IdleCopy.CustomAttributes, MakeArrayView(&MovePose.CustomAttributes, 1),
						OutData, LocoWeights,
						FAnimationRuntime::EBlendPosesPerBoneFilterFlags::MeshSpaceRotation,
						ECurveBlendOption::UseBasePose);
				}
			}
		}
		else if (PrimaryEval.GetSequence())
		{
			PrimaryEval.Evaluate_AnyThread(Output);
		}
		else if (IdleEval.GetSequence())
		{
			IdleEval.Evaluate_AnyThread(Output);
		}
		else
		{
			Output.ResetToRefPose();
		}

		// LOD-safe mesh-space crossfade across state transitions (Idle/Walk <-> HitReact/Stun/Knockdown/GetUp)
		if (PendingFadeSeconds > 0.f)
		{
			LastHistorySlot = 1 - LastHistorySlot;
			FadeDuration = bHasHistory ? PendingFadeSeconds : 0.f;
			FadeElapsed = 0.f;
			PendingFadeSeconds = 0.f;
		}
		if (bHasHistory && FadeElapsed < FadeDuration && FadeDuration > 0.005f
			&& Output.Pose.GetNumBones() == CachedBoneCount)
		{
			FPoseContext PrevPose(Output);
			HistoryPoses[1 - LastHistorySlot].Evaluate_AnyThread(PrevPose);
			const float OldWeight = 1.f - FMath::SmoothStep(0.f, FadeDuration, FadeElapsed);
			if (OldWeight > 0.005f && PrevPose.Pose.GetNumBones() == Output.Pose.GetNumBones())
			{
				FPoseContext CurCopy(Output);
				CurCopy = Output;
				FAnimationPoseData OutData(Output);
				const int32 N = FadeWeights.Num();
				for (int32 I = 0; I < N; ++I)
				{
					FadeWeights[I].SourceIndex = 0;
					FadeWeights[I].BlendWeight = OldWeight;
				}
				FAnimationRuntime::BlendPosesPerBoneFilter(
					CurCopy.Pose, MakeArrayView(&PrevPose.Pose, 1),
					CurCopy.Curve, MakeArrayView(&PrevPose.Curve, 1),
					CurCopy.CustomAttributes, MakeArrayView(&PrevPose.CustomAttributes, 1),
					OutData, FadeWeights,
					FAnimationRuntime::EBlendPosesPerBoneFilterFlags::MeshSpaceRotation,
					ECurveBlendOption::UseBasePose);
			}
		}

		HistoryPoses[LastHistorySlot].CachePose(Output);
		bHasHistory = true;

		// ALWAYS-ON PROCEDURAL CARDIAC HEARTBEAT OVERLAY (runs post-blend across ALL states & holds!)
		// Guarantees the exposed heart & ribcage NEVER freeze or pause beating while alive.
		if (bHeartActive && HeartBoneIdx.IsValid() && Output.Pose.IsValidIndex(HeartBoneIdx))
		{
			const float Beat = ComputePhysiologicalLubDub(HeartClockSec, HeartBpm);
			const float Amp = FMath::Clamp(HeartAmpScale, 0.25f, 1.8f);
			const float ScaleXY = 1.f + 0.175f * Amp * Beat;
			const float ScaleZ  = 1.f + 0.190f * Amp * Beat;

			FTransform& HeartTf = Output.Pose[HeartBoneIdx];
			HeartTf.SetScale3D(FVector(ScaleXY, ScaleZ, ScaleXY));
			// Subtle forward systole throb along bone forward axis
			HeartTf.AddToTranslation(FVector(0.f, 1.45f * Amp * Beat, 0.f));

			const float RibFlareRad = FMath::DegreesToRadians(2.6f * Amp * Beat);
			if (RibLeftBoneIdx.IsValid() && Output.Pose.IsValidIndex(RibLeftBoneIdx))
			{
				FTransform& RibL = Output.Pose[RibLeftBoneIdx];
				RibL.SetRotation((RibL.GetRotation() * FQuat(FVector::UpVector, -RibFlareRad)).GetNormalized());
			}
			if (RibRightBoneIdx.IsValid() && Output.Pose.IsValidIndex(RibRightBoneIdx))
			{
				FTransform& RibR = Output.Pose[RibRightBoneIdx];
				RibR.SetRotation((RibR.GetRotation() * FQuat(FVector::UpVector, RibFlareRad)).GetNormalized());
			}
		}
		else if (!bHeartActive && HeartBoneIdx.IsValid() && Output.Pose.IsValidIndex(HeartBoneIdx))
		{
			// On death, settle heart_core cleanly back to neutral scale (no frozen swollen state).
			Output.Pose[HeartBoneIdx].SetScale3D(FVector::OneVector);
		}
	}
};

struct FSymbioticHeartAnimProxy : FAnimInstanceProxy
{
	FSymbioticHeartEvalNode RootNode;

	explicit FSymbioticHeartAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

	virtual FAnimNode_Base* GetCustomRootNode() override { return &RootNode; }
	virtual void GetCustomNodes(TArray<FAnimNode_Base*>& Nodes) override { Nodes.Add(&RootNode); }

	virtual void PreUpdate(UAnimInstance* Instance, float DeltaSeconds) override
	{
		FAnimInstanceProxy::PreUpdate(Instance, DeltaSeconds);
		const auto* Data = CastChecked<USymbioticHeartAnimInstance>(Instance);
		RootNode.PrimaryEval.SetSequence(Data->PrimaryClip);
		RootNode.PrimaryEval.SetExplicitTime(Data->PrimaryTime);
		RootNode.IdleEval.SetSequence(Data->IdleClip);
		RootNode.IdleEval.SetExplicitTime(Data->IdleTime);
		RootNode.MoveEval.SetSequence(Data->WalkClip);
		RootNode.MoveEval.SetExplicitTime(Data->MoveTime);
		RootNode.MoveAlpha = Data->MoveAlpha;
		RootNode.CurState = Data->State;

		RootNode.HeartClockSec = Data->HeartbeatClockSec;
		RootNode.HeartBpm = Data->EffectiveHeartbeatBpm;
		RootNode.HeartAmpScale = Data->HeartbeatAmpScale;
		RootNode.bHeartActive = Data->bHeartbeatActive;

		if (Data->TransitionSerial != RootNode.SeenTransitionSerial)
		{
			RootNode.SeenTransitionSerial = Data->TransitionSerial;
			RootNode.PendingFadeSeconds = Data->RequestedBlendSeconds;
		}
	}
};
} // namespace

USymbioticHeartAnimInstance::USymbioticHeartAnimInstance() = default;

void USymbioticHeartAnimInstance::EnsureDefaultClipsLoaded()
{
	auto LoadSeq = [](TObjectPtr<UAnimSequence>& Slot, const TCHAR* Path)
	{
		if (!Slot)
		{
			Slot = Cast<UAnimSequence>(StaticLoadObject(UAnimSequence::StaticClass(), nullptr, Path));
		}
	};
	LoadSeq(IdleClip,      SymbioticIdleAnimPath);
	LoadSeq(WalkClip,      SymbioticWalkAnimPath);
	LoadSeq(HitReactClip,  SymbioticHitReactAnimPath);
	LoadSeq(StunLoopClip,  SymbioticStunLoopAnimPath);
	LoadSeq(KnockdownClip,     SymbioticKnockdownAnimPath);
	LoadSeq(GetUpClip,         SymbioticGetUpAnimPath);
	LoadSeq(GrabChargeClip,    SymbioticGrabChargeAnimPath);
	LoadSeq(GrabWhiffClip,     SymbioticGrabWhiffAnimPath);
	LoadSeq(GrabHoldThrowClip, SymbioticGrabHoldThrowAnimPath);
	LoadSeq(RitualSwayClip,    SymbioticRitualSwayAnimPath);
	LoadSeq(KickAttackClip,    SymbioticKickAttackAnimPath);
	LoadSeq(DeathClip,         SymbioticDeathAnimPath);
}

void USymbioticHeartAnimInstance::NativeInitializeAnimation()
{
	Super::NativeInitializeAnimation();
	EnsureDefaultClipsLoaded();
	State = ESymbioticHeartAnimState::Idle;
	PrimaryClip = IdleClip;
	PrimaryTime = 0.f;
	IdleTime = 0.f;
	MoveTime = 0.f;
	MoveAlpha = 0.f;
	HeartbeatClockSec = 0.f;
	EffectiveHeartbeatBpm = DefaultHeartbeatBpm;
	HeartbeatAmpScale = 1.0f;
	bHeartbeatActive = true;
	HeartbeatMIDs.Reset();
	LastPushedBpm = -1.f;
	LastPushedActive = -1;
}

void USymbioticHeartAnimInstance::TransitionToState(
	ESymbioticHeartAnimState NewState,
	UAnimSequence* NewClip,
	float BlendSeconds,
	bool bForceRetrigger)
{
	const bool bWasLoco = IsSymbioticLocomotion(State);
	const bool bNowLoco = IsSymbioticLocomotion(NewState);
	if (bForceRetrigger || State != NewState || PrimaryClip != NewClip)
	{
		if (!bWasLoco || !bNowLoco)
		{
			RequestedBlendSeconds = FMath::Clamp(BlendSeconds, 0.05f, 0.35f);
			++TransitionSerial;
		}
		State = NewState;
		PrimaryClip = NewClip;
		PrimaryTime = 0.f;
	}
}

void USymbioticHeartAnimInstance::SetMoveSpeed(float SpeedCmPerSec)
{
	CurrentMoveSpeedCms = FMath::Max(0.f, SpeedCmPerSec);
}

void USymbioticHeartAnimInstance::TriggerHitReact()
{
	EnsureDefaultClipsLoaded();
	if (State == ESymbioticHeartAnimState::Death
		|| State == ESymbioticHeartAnimState::Knockdown
		|| State == ESymbioticHeartAnimState::GetUp
		|| State == ESymbioticHeartAnimState::StunLoop)
	{
		return;
	}
	bExternallyDriven = false;
	TransitionToState(ESymbioticHeartAnimState::HitReact, HitReactClip, 0.07f, /*bForceRetrigger=*/true);
}

void USymbioticHeartAnimInstance::SetStunned(bool bInStunned)
{
	EnsureDefaultClipsLoaded();
	if (State == ESymbioticHeartAnimState::Death)
	{
		return;
	}
	bStunned = bInStunned;
	bExternallyDriven = false;
	if (bStunned)
	{
		if (State != ESymbioticHeartAnimState::Knockdown && State != ESymbioticHeartAnimState::GetUp)
		{
			TransitionToState(ESymbioticHeartAnimState::StunLoop, StunLoopClip, 0.16f);
		}
	}
	else if (State == ESymbioticHeartAnimState::StunLoop)
	{
		const ESymbioticHeartAnimState Next = (MoveAlpha > 0.1f) ? ESymbioticHeartAnimState::Move : ESymbioticHeartAnimState::Idle;
		TransitionToState(Next, IdleClip, 0.20f);
	}
}

void USymbioticHeartAnimInstance::TriggerKnockdown(float InHoldDownSeconds)
{
	EnsureDefaultClipsLoaded();
	if (State == ESymbioticHeartAnimState::Death)
	{
		return;
	}
	bExternallyDriven = false;
	KnockdownHoldRemaining = FMath::Max(0.f, InHoldDownSeconds);
	TransitionToState(ESymbioticHeartAnimState::Knockdown, KnockdownClip, 0.08f, /*bForceRetrigger=*/true);
}

void USymbioticHeartAnimInstance::RequestGetUp()
{
	EnsureDefaultClipsLoaded();
	if (State == ESymbioticHeartAnimState::Death)
	{
		return;
	}
	bExternallyDriven = false;
	if (State == ESymbioticHeartAnimState::Knockdown)
	{
		KnockdownHoldRemaining = 0.f;
		TransitionToState(ESymbioticHeartAnimState::GetUp, GetUpClip, 0.08f);
	}
}

void USymbioticHeartAnimInstance::TriggerGrabCharge()
{
	EnsureDefaultClipsLoaded();
	if (State == ESymbioticHeartAnimState::Death)
	{
		return;
	}
	bExternallyDriven = false;
	GrabChargePhaseHint = 1;
	TransitionToState(ESymbioticHeartAnimState::GrabCharge, GrabChargeClip, 0.10f, /*bForceRetrigger=*/true);
}

void USymbioticHeartAnimInstance::EnterGrabHoldThrow()
{
	EnsureDefaultClipsLoaded();
	if (State == ESymbioticHeartAnimState::Death)
	{
		return;
	}
	bExternallyDriven = false;
	GrabChargePhaseHint = 0;
	// Smooth 0.16 s crossfade from Snatch clasp -> Hold/Lift stance (matches C0/C1 baked pose handoff!)
	TransitionToState(ESymbioticHeartAnimState::GrabHoldThrow, GrabHoldThrowClip, 0.16f, /*bForceRetrigger=*/true);
}

void USymbioticHeartAnimInstance::EnterGrabWhiff()
{
	EnsureDefaultClipsLoaded();
	if (State == ESymbioticHeartAnimState::Death)
	{
		return;
	}
	bExternallyDriven = false;
	GrabChargePhaseHint = 0;
	TransitionToState(ESymbioticHeartAnimState::GrabWhiff, GrabWhiffClip, 0.10f, /*bForceRetrigger=*/true);
}

void USymbioticHeartAnimInstance::CancelGrabToLocomotion()
{
	EnsureDefaultClipsLoaded();
	if (State == ESymbioticHeartAnimState::Death)
	{
		return;
	}
	bExternallyDriven = false;
	GrabChargePhaseHint = 0;
	if (IsInGrabSequence())
	{
		const ESymbioticHeartAnimState Next = (MoveAlpha > 0.12f) ? ESymbioticHeartAnimState::Move : ESymbioticHeartAnimState::Idle;
		TransitionToState(Next, (Next == ESymbioticHeartAnimState::Move) ? WalkClip : IdleClip, 0.16f);
	}
}

void USymbioticHeartAnimInstance::SetGrabChargePhaseHint(uint8 InPhaseHint)
{
	GrabChargePhaseHint = InPhaseHint;
	if (State == ESymbioticHeartAnimState::GrabCharge && InPhaseHint == 3 && PrimaryTime < 1.24f)
	{
		// Exact synchronization with faster 104f/1.733s GrabCharge: jump straight to explosive clasp @ 1.24 s!
		PrimaryTime = 1.24f;
	}
}

void USymbioticHeartAnimInstance::EnterRitualSway(bool bInHeartResonanceMode)
{
	EnsureDefaultClipsLoaded();
	if (State == ESymbioticHeartAnimState::Death)
	{
		return;
	}
	bExternallyDriven = false;
	GrabChargePhaseHint = 0;
	const ESymbioticHeartAnimState TargetState = bInHeartResonanceMode
		? ESymbioticHeartAnimState::HeartResonance
		: ESymbioticHeartAnimState::RitualSway;
	TransitionToState(TargetState, RitualSwayClip, 0.14f, /*bForceRetrigger=*/true);
}

void USymbioticHeartAnimInstance::ExitSkillToLocomotion(float BlendSeconds)
{
	EnsureDefaultClipsLoaded();
	if (State == ESymbioticHeartAnimState::Death)
	{
		return;
	}
	bExternallyDriven = false;
	GrabChargePhaseHint = 0;
	const ESymbioticHeartAnimState Next = bStunned
		? ESymbioticHeartAnimState::StunLoop
		: ((MoveAlpha > 0.12f) ? ESymbioticHeartAnimState::Move : ESymbioticHeartAnimState::Idle);
	UAnimSequence* NextClip = (Next == ESymbioticHeartAnimState::StunLoop)
		? StunLoopClip
		: ((Next == ESymbioticHeartAnimState::Move) ? WalkClip : IdleClip);
	TransitionToState(Next, NextClip, BlendSeconds);
}

void USymbioticHeartAnimInstance::TriggerKickAttack()
{
	EnsureDefaultClipsLoaded();
	if (State == ESymbioticHeartAnimState::Death)
	{
		return;
	}
	bExternallyDriven = false;
	GrabChargePhaseHint = 0;
	TransitionToState(ESymbioticHeartAnimState::KickAttack, KickAttackClip, 0.10f, /*bForceRetrigger=*/true);
}

void USymbioticHeartAnimInstance::TriggerDeath()
{
	EnsureDefaultClipsLoaded();
	bExternallyDriven = false;
	bStunned = false;
	GrabChargePhaseHint = 0;
	TransitionToState(ESymbioticHeartAnimState::Death, DeathClip, 0.08f, /*bForceRetrigger=*/true);
}

void USymbioticHeartAnimInstance::SetHeartbeatState(bool bInActive, float InBpmOverride)
{
	bHeartbeatActive = bInActive;
	CustomBpmOverride = InBpmOverride;
}

void USymbioticHeartAnimInstance::SetAnimInputs(
	ESymbioticHeartAnimState InState,
	UAnimSequence* InPrimaryClip,
	float InPrimaryTime,
	float InIdleTime,
	float InMoveTime,
	float InMoveAlpha,
	float InBlendSeconds,
	uint32 InActionSerial)
{
	EnsureDefaultClipsLoaded();
	bExternallyDriven = true;
	const bool bWasLoco = IsSymbioticLocomotion(State);
	const bool bNowLoco = IsSymbioticLocomotion(InState);
	const bool bSerialChanged = (!bNowLoco && InActionSerial != LastActionSerial);
	const bool bShouldCrossfade = (!bWasLoco || !bNowLoco) && (State != InState || PrimaryClip != InPrimaryClip || bSerialChanged);
	if (bShouldCrossfade)
	{
		RequestedBlendSeconds = FMath::Clamp(InBlendSeconds, 0.05f, 0.35f);
		++TransitionSerial;
	}
	LastActionSerial = InActionSerial;
	State = InState;
	PrimaryClip = InPrimaryClip;
	PrimaryTime = InPrimaryTime;
	IdleTime = InIdleTime;
	MoveTime = InMoveTime;
	MoveAlpha = FMath::Clamp(InMoveAlpha, 0.f, 1.f);
}

void USymbioticHeartAnimInstance::SyncMaterialHeartbeatParams()
{
	const UWorld* World = GetWorld();
	if (!World || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	USkeletalMeshComponent* MeshComp = GetSkelMeshComponent();
	if (!MeshComp)
	{
		return;
	}

	const int32 ActiveInt = bHeartbeatActive ? 1 : 0;
	if (ActiveInt == LastPushedActive && FMath::IsNearlyEqual(EffectiveHeartbeatBpm, LastPushedBpm, 0.5f))
	{
		return;
	}

	const int32 NumMats = MeshComp->GetNumMaterials();
	if (HeartbeatMIDs.Num() != NumMats)
	{
		HeartbeatMIDs.Reset();
		HeartbeatMIDs.Reserve(NumMats);
		for (int32 i = 0; i < NumMats; ++i)
		{
			UMaterialInstanceDynamic* Mid = Cast<UMaterialInstanceDynamic>(MeshComp->GetMaterial(i));
			if (!Mid)
			{
				if (UMaterialInterface* BaseMat = MeshComp->GetMaterial(i))
				{
					Mid = MeshComp->CreateDynamicMaterialInstance(i, BaseMat);
				}
			}
			HeartbeatMIDs.Add(Mid);
		}
	}

	for (UMaterialInstanceDynamic* Mid : HeartbeatMIDs)
	{
		if (IsValid(Mid))
		{
			Mid->SetScalarParameterValue(TEXT("HeartbeatActive"), bHeartbeatActive ? 1.0f : 0.0f);
			Mid->SetScalarParameterValue(TEXT("HeartbeatBpm"), EffectiveHeartbeatBpm);
		}
	}
	LastPushedActive = ActiveInt;
	LastPushedBpm = EffectiveHeartbeatBpm;
}

void USymbioticHeartAnimInstance::NativeUpdateAnimation(float DeltaSeconds)
{
	Super::NativeUpdateAnimation(DeltaSeconds);
	EnsureDefaultClipsLoaded();

	const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.1f);

	// Advance always-on cardiac clock unconditionally while alive!
	if (bHeartbeatActive)
	{
		float StateBpm = DefaultHeartbeatBpm;
		float StateAmp = 1.0f;
		if (State == ESymbioticHeartAnimState::HeartResonance)
		{
			StateBpm = HeartResonanceHeartbeatBpm;
			StateAmp = 1.75f;
		}
		else if (State == ESymbioticHeartAnimState::GrabHoldThrow)
		{
			StateBpm = GrabDrainHeartbeatBpm;
			StateAmp = 1.50f;
		}
		else if (State == ESymbioticHeartAnimState::RitualSway)
		{
			StateBpm = RitualMeteorHeartbeatBpm;
			StateAmp = 1.40f;
		}
		else if (State == ESymbioticHeartAnimState::GrabCharge || State == ESymbioticHeartAnimState::GrabWhiff)
		{
			StateBpm = GrabChargeHeartbeatBpm;
			StateAmp = 1.30f;
		}
		else if (State == ESymbioticHeartAnimState::KickAttack)
		{
			StateBpm = KickHeartbeatBpm;
			StateAmp = 1.25f;
		}
		else if (State == ESymbioticHeartAnimState::HitReact
			|| State == ESymbioticHeartAnimState::StunLoop
			|| State == ESymbioticHeartAnimState::Knockdown
			|| State == ESymbioticHeartAnimState::GetUp)
		{
			StateBpm = StressedHeartbeatBpm;
			StateAmp = 1.25f;
		}
		else if (State == ESymbioticHeartAnimState::Death)
		{
			StateBpm = 148.0f;
			StateAmp = 1.65f;
		}
		const float TargetBpm = (CustomBpmOverride > 10.f) ? CustomBpmOverride : StateBpm;
		EffectiveHeartbeatBpm = FMath::FInterpTo(EffectiveHeartbeatBpm, TargetBpm, Dt, 6.0f);
		HeartbeatAmpScale = StateAmp;
		HeartbeatClockSec += Dt;
	}

	// Autonomous state-machine stepping when not externally clock-driven by a Boss controller
	if (!bExternallyDriven)
	{
		if (const APawn* OwnerPawn = TryGetPawnOwner())
		{
			const float Vel2D = OwnerPawn->GetVelocity().Size2D();
			if (Vel2D > 1.f || CurrentMoveSpeedCms <= 0.1f)
			{
				CurrentMoveSpeedCms = Vel2D;
			}
		}

		const float TargetMoveAlpha = FMath::Clamp(CurrentMoveSpeedCms / AnimationWalkSpeedCms, 0.f, 1.f);
		MoveAlpha = FMath::FInterpTo(MoveAlpha, TargetMoveAlpha, Dt, 8.f);

		const float IdleLen = IdleClip ? FMath::Max(0.1f, IdleClip->GetPlayLength()) : 2.90f;
		const float WalkLen = WalkClip ? FMath::Max(0.1f, WalkClip->GetPlayLength()) : 1.9333f;
		IdleTime = FMath::Fmod(IdleTime + Dt, IdleLen);

		// Speed-matched walk clock (zero foot sliding!)
		const float WalkPlayRate = FMath::Clamp(CurrentMoveSpeedCms / AnimationWalkSpeedCms, 0.55f, 2.45f);
		MoveTime = FMath::Fmod(MoveTime + Dt * WalkPlayRate, WalkLen);

		switch (State)
		{
		case ESymbioticHeartAnimState::Idle:
		case ESymbioticHeartAnimState::Move:
			if (bStunned)
			{
				TransitionToState(ESymbioticHeartAnimState::StunLoop, StunLoopClip, 0.16f);
			}
			else
			{
				State = (MoveAlpha > 0.12f) ? ESymbioticHeartAnimState::Move : ESymbioticHeartAnimState::Idle;
				PrimaryClip = (State == ESymbioticHeartAnimState::Move) ? WalkClip : IdleClip;
			}
			break;

		case ESymbioticHeartAnimState::HitReact:
		{
			const float Len = HitReactClip ? FMath::Max(0.1f, HitReactClip->GetPlayLength()) : 0.60f;
			PrimaryTime += Dt;
			if (PrimaryTime >= Len)
			{
				const ESymbioticHeartAnimState Next = bStunned
					? ESymbioticHeartAnimState::StunLoop
					: ((MoveAlpha > 0.12f) ? ESymbioticHeartAnimState::Move : ESymbioticHeartAnimState::Idle);
				TransitionToState(Next, (Next == ESymbioticHeartAnimState::StunLoop) ? StunLoopClip : IdleClip, 0.15f);
			}
			break;
		}

		case ESymbioticHeartAnimState::StunLoop:
		{
			const float Len = StunLoopClip ? FMath::Max(0.1f, StunLoopClip->GetPlayLength()) : 1.9333f;
			PrimaryTime = FMath::Fmod(PrimaryTime + Dt, Len);
			if (!bStunned)
			{
				const ESymbioticHeartAnimState Next = (MoveAlpha > 0.12f) ? ESymbioticHeartAnimState::Move : ESymbioticHeartAnimState::Idle;
				TransitionToState(Next, IdleClip, 0.20f);
			}
			break;
		}

		case ESymbioticHeartAnimState::Knockdown:
		{
			const float Len = KnockdownClip ? FMath::Max(0.1f, KnockdownClip->GetPlayLength()) : 1.35f;
			if (PrimaryTime < Len)
			{
				PrimaryTime = FMath::Min(Len, PrimaryTime + Dt);
			}
			else
			{
				KnockdownHoldRemaining -= Dt;
				if (KnockdownHoldRemaining <= 0.f)
				{
					TransitionToState(ESymbioticHeartAnimState::GetUp, GetUpClip, 0.08f);
				}
			}
			break;
		}

		case ESymbioticHeartAnimState::GetUp:
		{
			const float Len = GetUpClip ? FMath::Max(0.1f, GetUpClip->GetPlayLength()) : 1.9333f;
			PrimaryTime += Dt;
			if (PrimaryTime >= Len)
			{
				const ESymbioticHeartAnimState Next = bStunned
					? ESymbioticHeartAnimState::StunLoop
					: ((MoveAlpha > 0.12f) ? ESymbioticHeartAnimState::Move : ESymbioticHeartAnimState::Idle);
				TransitionToState(Next, (Next == ESymbioticHeartAnimState::StunLoop) ? StunLoopClip : IdleClip, 0.14f);
			}
			break;
		}

		case ESymbioticHeartAnimState::GrabCharge:
		{
			const float Len = GrabChargeClip ? FMath::Max(0.1f, GrabChargeClip->GetPlayLength()) : 1.7333f;
			// Slightly accelerated stride cadence (1.18x) during Charging to visually match +30% 835..1015 cm/s rush!
			const float Rate = (GrabChargePhaseHint == 2) ? 1.18f : 1.0f;
			PrimaryTime += Dt * Rate;
			if (GrabChargePhaseHint == 2 && PrimaryTime >= 1.23f)
			{
				PrimaryTime = 0.64f + FMath::Fmod(PrimaryTime - 0.64f, 0.59f);
			}
			else if (GrabChargePhaseHint == 1 && PrimaryTime >= 0.62f)
			{
				PrimaryTime = 0.62f;
			}
			else if (PrimaryTime >= Len)
			{
				TransitionToState(ESymbioticHeartAnimState::GrabWhiff, GrabWhiffClip, 0.10f);
			}
			break;
		}

		case ESymbioticHeartAnimState::GrabWhiff:
		{
			const float Len = GrabWhiffClip ? FMath::Max(0.1f, GrabWhiffClip->GetPlayLength()) : 1.00f;
			PrimaryTime += Dt;
			if (PrimaryTime >= Len)
			{
				const ESymbioticHeartAnimState Next = bStunned
					? ESymbioticHeartAnimState::StunLoop
					: ((MoveAlpha > 0.12f) ? ESymbioticHeartAnimState::Move : ESymbioticHeartAnimState::Idle);
				TransitionToState(Next, (Next == ESymbioticHeartAnimState::StunLoop) ? StunLoopClip : IdleClip, 0.16f);
			}
			break;
		}

		case ESymbioticHeartAnimState::GrabHoldThrow:
		{
			const float Len = GrabHoldThrowClip ? FMath::Max(0.1f, GrabHoldThrowClip->GetPlayLength()) : 3.20f;
			PrimaryTime += Dt;
			if (PrimaryTime >= Len)
			{
				const ESymbioticHeartAnimState Next = bStunned
					? ESymbioticHeartAnimState::StunLoop
					: ((MoveAlpha > 0.12f) ? ESymbioticHeartAnimState::Move : ESymbioticHeartAnimState::Idle);
				TransitionToState(Next, (Next == ESymbioticHeartAnimState::StunLoop) ? StunLoopClip : IdleClip, 0.16f);
			}
			break;
		}

		case ESymbioticHeartAnimState::RitualSway:
		case ESymbioticHeartAnimState::HeartResonance:
		{
			// Seamless loop for BOTH Crystal Meteor (104 BPM) & Heart Resonance (142 BPM — reuses exact RitualSway clip!)
			const float Len = RitualSwayClip ? FMath::Max(0.1f, RitualSwayClip->GetPlayLength()) : 1.9333f;
			PrimaryTime = FMath::Fmod(PrimaryTime + Dt, Len);
			break;
		}

		case ESymbioticHeartAnimState::KickAttack:
		{
			const float Len = KickAttackClip ? FMath::Max(0.1f, KickAttackClip->GetPlayLength()) : 1.20f;
			PrimaryTime += Dt;
			if (PrimaryTime >= Len)
			{
				const ESymbioticHeartAnimState Next = bStunned
					? ESymbioticHeartAnimState::StunLoop
					: ((MoveAlpha > 0.12f) ? ESymbioticHeartAnimState::Move : ESymbioticHeartAnimState::Idle);
				TransitionToState(Next, (Next == ESymbioticHeartAnimState::StunLoop) ? StunLoopClip : IdleClip, 0.14f);
			}
			break;
		}

		case ESymbioticHeartAnimState::Death:
		{
			const float Len = DeathClip ? FMath::Max(0.1f, DeathClip->GetPlayLength()) : 2.40f;
			PrimaryTime = FMath::Min(Len, PrimaryTime + Dt);
			// Extinguish heartbeat & emissive pulse forever at the exact cardiac rupture moment (t = 0.72 s)!
			if (PrimaryTime >= DeathCardiacRuptureSeconds && bHeartbeatActive)
			{
				bHeartbeatActive = false;
			}
			break;
		}
		}
	}

	SyncMaterialHeartbeatParams();
}

FAnimInstanceProxy* USymbioticHeartAnimInstance::CreateAnimInstanceProxy()
{
	return new FSymbioticHeartAnimProxy(this);
}

void USymbioticHeartAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy)
{
	delete static_cast<FSymbioticHeartAnimProxy*>(Proxy);
}
