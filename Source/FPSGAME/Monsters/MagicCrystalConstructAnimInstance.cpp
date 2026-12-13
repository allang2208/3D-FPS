#include "MagicCrystalConstructAnimInstance.h"

#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNode_TransitionPoseEvaluator.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "AnimationRuntime.h"
#include "AnimNodes/AnimNode_SequenceEvaluator.h"
#include "BoneContainer.h"
#include "BonePose.h"

namespace
{
bool IsConstructLocomotion(ECrystalConstructAnimState InState)
{
	return InState == ECrystalConstructAnimState::Idle || InState == ECrystalConstructAnimState::Move;
}

struct FConstructEvalNode : FAnimNode_Base
{
	FAnimNode_SequenceEvaluator_Standalone PrimaryEval;
	FAnimNode_SequenceEvaluator_Standalone IdleEval;
	FAnimNode_SequenceEvaluator_Standalone MoveEval;
	FAnimNode_TransitionPoseEvaluator HistoryPoses[2];

	TArray<FPerBoneBlendWeight> LocoWeights;
	TArray<FPerBoneBlendWeight> FadeWeights;

	int32 LastHistorySlot = 0;
	int32 CachedBoneCount = 0;
	bool bHasHistory = false;
	uint32 SeenTransitionSerial = 0;
	float FadeDuration = 0.f;
	float FadeElapsed = 0.f;

	float MoveAlpha = 0.f;
	ECrystalConstructAnimState CurState = ECrystalConstructAnimState::Idle;
	float PendingFadeSeconds = 0.f;

	FConstructEvalNode()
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
		for (auto& H : HistoryPoses) H.Initialize_AnyThread(Context);
	}

	virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& Context) override
	{
		FAnimNode_Base::CacheBones_AnyThread(Context);
		PrimaryEval.CacheBones_AnyThread(Context);
		IdleEval.CacheBones_AnyThread(Context);
		MoveEval.CacheBones_AnyThread(Context);
		for (auto& H : HistoryPoses) H.CacheBones_AnyThread(Context);

		const FBoneContainer& Bones = Context.AnimInstanceProxy->GetRequiredBones();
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
		const bool bLoco = IsConstructLocomotion(CurState);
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

		// Smooth mesh-space crossfade across combat state transitions (LOD-safe!)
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
	}
};

struct FConstructAnimProxy : FAnimInstanceProxy
{
	FConstructEvalNode RootNode;

	explicit FConstructAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

	virtual FAnimNode_Base* GetCustomRootNode() override { return &RootNode; }
	virtual void GetCustomNodes(TArray<FAnimNode_Base*>& Nodes) override { Nodes.Add(&RootNode); }

	virtual void PreUpdate(UAnimInstance* Instance, float DeltaSeconds) override
	{
		FAnimInstanceProxy::PreUpdate(Instance, DeltaSeconds);
		const auto* Data = CastChecked<UMagicCrystalConstructAnimInstance>(Instance);
		RootNode.PrimaryEval.SetSequence(Data->PrimaryClip);
		RootNode.PrimaryEval.SetExplicitTime(Data->PrimaryTime);
		RootNode.IdleEval.SetSequence(Data->IdleClip);
		RootNode.IdleEval.SetExplicitTime(Data->IdleTime);
		RootNode.MoveEval.SetSequence(Data->MoveClip);
		RootNode.MoveEval.SetExplicitTime(Data->MoveTime);
		RootNode.MoveAlpha = Data->MoveAlpha;
		RootNode.CurState = Data->State;

		if (Data->TransitionSerial != RootNode.SeenTransitionSerial)
		{
			RootNode.SeenTransitionSerial = Data->TransitionSerial;
			RootNode.PendingFadeSeconds = Data->RequestedBlendSeconds;
		}
	}
};
} // namespace

UMagicCrystalConstructAnimInstance::UMagicCrystalConstructAnimInstance() = default;

void UMagicCrystalConstructAnimInstance::SetAnimInputs(
	ECrystalConstructAnimState InState,
	UAnimSequence* InPrimaryClip,
	float InPrimaryTime,
	UAnimSequence* InIdleClip,
	float InIdleTime,
	UAnimSequence* InMoveClip,
	float InMoveTime,
	float InMoveAlpha,
	float InBlendSeconds,
	uint32 InActionSerial)
{
	const bool bWasLoco = IsConstructLocomotion(State);
	const bool bNowLoco = IsConstructLocomotion(InState);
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
	IdleClip = InIdleClip;
	IdleTime = InIdleTime;
	MoveClip = InMoveClip;
	MoveTime = InMoveTime;
	MoveAlpha = FMath::Clamp(InMoveAlpha, 0.f, 1.f);
}

FAnimInstanceProxy* UMagicCrystalConstructAnimInstance::CreateAnimInstanceProxy()
{
	return new FConstructAnimProxy(this);
}

void UMagicCrystalConstructAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy)
{
	delete static_cast<FConstructAnimProxy*>(Proxy);
}
