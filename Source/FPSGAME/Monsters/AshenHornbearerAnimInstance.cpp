#include "AshenHornbearerAnimInstance.h"

#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNode_TransitionPoseEvaluator.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "AnimationRuntime.h"
#include "AnimNodes/AnimNode_SequenceEvaluator.h"
#include "BoneContainer.h"
#include "BonePose.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "UObject/Package.h"

namespace
{
constexpr TCHAR AshenIdlePath[]      = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_Idle.A_AshenHornbearer_Idle");
constexpr TCHAR AshenWalkPath[]      = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_Walk.A_AshenHornbearer_Walk");
constexpr TCHAR AshenRunPath[]       = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_Run.A_AshenHornbearer_Run");
constexpr TCHAR AshenHitReactPath[]  = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_HitReact.A_AshenHornbearer_HitReact");
constexpr TCHAR AshenStunPath[]      = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_Stun.A_AshenHornbearer_Stun");
constexpr TCHAR AshenKnockdownPath[] = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_Knockdown.A_AshenHornbearer_Knockdown");
constexpr TCHAR AshenDownLoopPath[]  = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_DownLoop.A_AshenHornbearer_DownLoop");
constexpr TCHAR AshenGetUpPath[]        = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_GetUp.A_AshenHornbearer_GetUp");
constexpr TCHAR AshenChargeStartPath[]  = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_ChargeStart.A_AshenHornbearer_ChargeStart");
constexpr TCHAR AshenChargeLoopPath[]   = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_ChargeLoop.A_AshenHornbearer_ChargeLoop");
constexpr TCHAR AshenChargeImpactPath[]     = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_ChargeImpact.A_AshenHornbearer_ChargeImpact");
constexpr TCHAR AshenMeleeDoubleStompPath[] = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_MeleeDoubleStomp.A_AshenHornbearer_MeleeDoubleStomp");
constexpr TCHAR AshenBrazierFireCastPath[]  = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_BrazierFireCast.A_AshenHornbearer_BrazierFireCast");
constexpr TCHAR AshenSpinHindKickPath[]     = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_SpinHindKick.A_AshenHornbearer_SpinHindKick");
constexpr TCHAR AshenDeathPath[]            = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_Death.A_AshenHornbearer_Death");

static const TCHAR* GRibbonChainPrefixes[UAshenHornbearerAnimInstance::NumRibbonChains] = {
	TEXT("ribbon_l_outer_a"),
	TEXT("ribbon_l_outer_b"),
	TEXT("ribbon_l_inner"),
	TEXT("ribbon_r_outer_a"),
	TEXT("ribbon_r_outer_b"),
	TEXT("ribbon_r_inner"),
};

static constexpr float GRibbonChainPhase[UAshenHornbearerAnimInstance::NumRibbonChains] = {
	0.00f, 1.15f, 2.05f, 0.55f, 1.70f, 2.60f
};

static constexpr float GRibbonDefaultSegLen[UAshenHornbearerAnimInstance::NumRibbonChains] = {
	19.2f, 15.2f, 12.0f, 19.6f, 14.8f, 11.6f
};

bool IsStagLocomotionState(EAshenHornbearerAnimState S)
{
	return S == EAshenHornbearerAnimState::Idle
		|| S == EAshenHornbearerAnimState::Walk
		|| S == EAshenHornbearerAnimState::Run;
}

bool IsStagLoopingPrimaryState(EAshenHornbearerAnimState S)
{
	return S == EAshenHornbearerAnimState::Stun
		|| S == EAshenHornbearerAnimState::DownLoop
		|| S == EAshenHornbearerAnimState::ChargeLoop;
}

float SafeStagClipLength(const UAnimSequence* Seq, float Fallback = 1.0f)
{
	return (Seq && Seq->GetPlayLength() > 0.05f) ? Seq->GetPlayLength() : Fallback;
}

UAnimSequence* TryLoadStagClip(const TCHAR* AssetPath)
{
	const FString Pkg = FPackageName::ObjectPathToPackageName(FString(AssetPath));
	if (!FPackageName::DoesPackageExist(Pkg))
	{
		return nullptr;
	}
	return LoadObject<UAnimSequence>(nullptr, AssetPath);
}

struct FAshenHornbearerEvalNode : FAnimNode_Base
{
	static constexpr int32 NumChains = UAshenHornbearerAnimInstance::NumRibbonChains;
	static constexpr int32 NumSegs   = UAshenHornbearerAnimInstance::SegmentsPerRibbon;

	FAnimNode_SequenceEvaluator_Standalone PrimaryEval;
	FAnimNode_SequenceEvaluator_Standalone IdleEval;
	FAnimNode_SequenceEvaluator_Standalone WalkEval;
	FAnimNode_SequenceEvaluator_Standalone RunEval;
	FAnimNode_TransitionPoseEvaluator HistoryPoses[2];

	TArray<FPerBoneBlendWeight> BlendWeightsA;
	TArray<FPerBoneBlendWeight> BlendWeightsB;
	TArray<FPerBoneBlendWeight> FadeWeights;

	FCompactPoseBoneIndex PelvisIdx{ INDEX_NONE };
	FCompactPoseBoneIndex Neck02Idx{ INDEX_NONE };
	FCompactPoseBoneIndex HeadIdx{ INDEX_NONE };
	FCompactPoseBoneIndex RibbonBoneIdx[NumChains][NumSegs];
	FVector RibbonLocalAxis[NumChains][NumSegs];

	int32 LastHistorySlot = 0;
	int32 CachedBoneCount = 0;
	bool bHasHistory = false;
	uint32 SeenTransitionSerial = 0;
	float FadeDuration = 0.f;
	float FadeElapsed = 0.f;
	float PendingFadeSeconds = 0.f;

	// Synced GameThread -> EvalThread inputs
	EAshenHornbearerAnimState CurState = EAshenHornbearerAnimState::Idle;
	float MoveAlpha = 0.f;
	float RunAlpha = 0.f;
	float GazeYawDeg = 0.f;
	float GazePitchDeg = 0.f;
	float TurnLeanRollDeg = 0.f;
	bool bProceduralActive = true;
	bool bRibbonPhysicsValid = false;
	float RibbonPhysicsBlend = 0.f;
	FVector RibbonTargetDirCS[NumChains][NumSegs];

	FAshenHornbearerEvalNode()
	{
		for (auto* Eval : { &PrimaryEval, &IdleEval, &WalkEval, &RunEval })
		{
			Eval->SetShouldLoop(false);
			Eval->SetTeleportToExplicitTime(true);
		}
		for (auto& H : HistoryPoses)
		{
			H.DataSource = EEvaluatorDataSource::EDS_SourcePose;
			H.EvaluatorMode = EEvaluatorMode::EM_Standard;
		}
		for (int32 c = 0; c < NumChains; ++c)
		{
			for (int32 s = 0; s < NumSegs; ++s)
			{
				RibbonBoneIdx[c][s] = FCompactPoseBoneIndex(INDEX_NONE);
				RibbonLocalAxis[c][s] = FVector(0.f, 1.f, 0.f);
				RibbonTargetDirCS[c][s] = FVector(0.f, 0.f, -1.f);
			}
		}
	}

	virtual void Initialize_AnyThread(const FAnimationInitializeContext& Context) override
	{
		FAnimNode_Base::Initialize_AnyThread(Context);
		PrimaryEval.Initialize_AnyThread(Context);
		IdleEval.Initialize_AnyThread(Context);
		WalkEval.Initialize_AnyThread(Context);
		RunEval.Initialize_AnyThread(Context);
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
		WalkEval.CacheBones_AnyThread(Context);
		RunEval.CacheBones_AnyThread(Context);
		for (auto& H : HistoryPoses)
		{
			H.CacheBones_AnyThread(Context);
		}

		const FBoneContainer& Bones = Context.AnimInstanceProxy->GetRequiredBones();
		auto ResolveBone = [&](const FName Name) -> FCompactPoseBoneIndex
		{
			return Bones.GetCompactPoseIndexFromSkeletonIndex(Bones.GetPoseBoneIndexForBoneName(Name));
		};

		PelvisIdx = ResolveBone(TEXT("pelvis"));
		Neck02Idx = ResolveBone(TEXT("neck_02"));
		HeadIdx   = ResolveBone(TEXT("head"));

		const FReferenceSkeleton& RefSkel = Bones.GetReferenceSkeleton();
		const TArray<FTransform>& RefPose = RefSkel.GetRefBonePose();
		for (int32 c = 0; c < NumChains; ++c)
		{
			FVector FallbackAxis(0.f, 1.f, 0.f);
			for (int32 s = 0; s < NumSegs; ++s)
			{
				const FName BName(*FString::Printf(TEXT("%s_%02d"), GRibbonChainPrefixes[c], s + 1));
				RibbonBoneIdx[c][s] = ResolveBone(BName);
				if (s + 1 < NumSegs)
				{
					const FName NextName(*FString::Printf(TEXT("%s_%02d"), GRibbonChainPrefixes[c], s + 2));
					const int32 NextRefIdx = RefSkel.FindBoneIndex(NextName);
					if (NextRefIdx != INDEX_NONE && RefPose.IsValidIndex(NextRefIdx))
					{
						const FVector ChildLoc = RefPose[NextRefIdx].GetLocation();
						if (ChildLoc.SizeSquared() > 1e-4f)
						{
							FallbackAxis = ChildLoc.GetSafeNormal();
						}
					}
				}
				RibbonLocalAxis[c][s] = FallbackAxis;
			}
		}

		const int32 NumBones = Bones.GetCompactPoseNumBones();
		if (NumBones != CachedBoneCount)
		{
			CachedBoneCount = NumBones;
			bHasHistory = false;
			FadeElapsed = FadeDuration;
			auto ResizeW = [NumBones](TArray<FPerBoneBlendWeight>& Arr)
			{
				Arr.SetNum(NumBones);
				for (int32 I = 0; I < NumBones; ++I)
				{
					Arr[I].SourceIndex = 0;
					Arr[I].BlendWeight = 0.f;
				}
			};
			ResizeW(BlendWeightsA);
			ResizeW(BlendWeightsB);
			ResizeW(FadeWeights);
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
		WalkEval.Update_AnyThread(Context);
		RunEval.Update_AnyThread(Context);
	}

	static void BlendTwoPoses(FPoseContext& BaseOut, FPoseContext& AddIn, float Alpha, TArray<FPerBoneBlendWeight>& ScratchWeights)
	{
		if (Alpha <= 0.005f || AddIn.Pose.GetNumBones() != BaseOut.Pose.GetNumBones()) return;
		if (Alpha >= 0.995f)
		{
			BaseOut = AddIn;
			return;
		}
		FPoseContext BaseCopy(BaseOut);
		BaseCopy = BaseOut;
		FAnimationPoseData OutData(BaseOut);
		const int32 N = ScratchWeights.Num();
		for (int32 I = 0; I < N; ++I)
		{
			ScratchWeights[I].SourceIndex = 0;
			ScratchWeights[I].BlendWeight = Alpha;
		}
		FAnimationRuntime::BlendPosesPerBoneFilter(
			BaseCopy.Pose, MakeArrayView(&AddIn.Pose, 1),
			BaseCopy.Curve, MakeArrayView(&AddIn.Curve, 1),
			BaseCopy.CustomAttributes, MakeArrayView(&AddIn.CustomAttributes, 1),
			OutData, ScratchWeights,
			FAnimationRuntime::EBlendPosesPerBoneFilterFlags::MeshSpaceRotation,
			ECurveBlendOption::UseBasePose);
	}

	static void ApplyComponentSpaceDelta(FCSPose<FCompactPose>& CSPose, FCompactPoseBoneIndex Idx, const FQuat& DeltaCS)
	{
		if (Idx == INDEX_NONE || !CSPose.GetPose().IsValidIndex(Idx)) return;
		FTransform T = CSPose.GetComponentSpaceTransform(Idx);
		T.SetRotation((DeltaCS * T.GetRotation()).GetNormalized());
		CSPose.SetComponentSpaceTransform(Idx, T);
	}

	virtual void Evaluate_AnyThread(FPoseContext& Output) override
	{
		if (IsStagLocomotionState(CurState))
		{
			if (IdleEval.GetSequence())
			{
				IdleEval.Evaluate_AnyThread(Output);
			}
			else
			{
				Output.ResetToRefPose();
			}

			if (MoveAlpha > 0.01f && (WalkEval.GetSequence() || RunEval.GetSequence()))
			{
				FPoseContext MovePose(Output);
				if (WalkEval.GetSequence())
				{
					WalkEval.Evaluate_AnyThread(MovePose);
					if (RunAlpha > 0.01f && RunEval.GetSequence())
					{
						FPoseContext RunPose(Output);
						RunEval.Evaluate_AnyThread(RunPose);
						BlendTwoPoses(MovePose, RunPose, RunAlpha, BlendWeightsB);
					}
				}
				else
				{
					RunEval.Evaluate_AnyThread(MovePose);
				}
				BlendTwoPoses(Output, MovePose, MoveAlpha, BlendWeightsA);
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

		// LOD-safe mesh-space crossfade on state transitions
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
			const float T = FMath::Clamp(FadeElapsed / FadeDuration, 0.f, 1.f);
			const float SmoothT = T * T * (3.f - 2.f * T);
			FPoseContext PrevPose(Output);
			HistoryPoses[LastHistorySlot].Evaluate_AnyThread(PrevPose);
			if (PrevPose.Pose.GetNumBones() == Output.Pose.GetNumBones())
			{
				BlendTwoPoses(Output, PrevPose, 1.f - SmoothT, FadeWeights);
			}
		}

		// Store clean base pose snapshot BEFORE procedural wind overlay so crossfade transitions stay clean
		const int32 SaveSlot = 1 - LastHistorySlot;
		if (Output.Pose.GetNumBones() == CachedBoneCount)
		{
			HistoryPoses[SaveSlot].CachePose(Output);
			bHasHistory = true;
		}

		if (!bProceduralActive)
		{
			return;
		}

		// Keep procedural Gaze & TurnLean active while smoothly decaying to 0 during attacks (zero 1-frame head/body pop!)
		const bool bHasGazeOrLean = (CurState != EAshenHornbearerAnimState::Death)
			&& (FMath::Abs(GazeYawDeg) > 0.1f || FMath::Abs(GazePitchDeg) > 0.1f || FMath::Abs(TurnLeanRollDeg) > 0.1f);
		const bool bApplyRibbons = bRibbonPhysicsValid && RibbonPhysicsBlend > 0.01f;
		if (!bHasGazeOrLean && !bApplyRibbons)
		{
			return;
		}

		// Convert to Component Space for clean world-aligned gaze, turn banking & 6x5 Verlet red ribbon physics!
		FCSPose<FCompactPose> CSPose;
		CSPose.InitPose(Output.Pose);

		if (bHasGazeOrLean)
		{
			// Mesh faces +Y in Component Space (Blender -Y -> UE +Y), +X is Right, +Z is Up
			if (FMath::Abs(TurnLeanRollDeg) > 0.1f)
			{
				ApplyComponentSpaceDelta(CSPose, PelvisIdx, FQuat(FVector(0.f, 1.f, 0.f), FMath::DegreesToRadians(TurnLeanRollDeg)));
			}
			const FQuat NeckQ = FQuat(FVector(0.f, 0.f, 1.f), FMath::DegreesToRadians(GazeYawDeg * 0.45f))
				* FQuat(FVector(1.f, 0.f, 0.f), FMath::DegreesToRadians(GazePitchDeg * 0.45f));
			const FQuat HeadQ = FQuat(FVector(0.f, 0.f, 1.f), FMath::DegreesToRadians(GazeYawDeg * 0.55f))
				* FQuat(FVector(1.f, 0.f, 0.f), FMath::DegreesToRadians(GazePitchDeg * 0.55f));
			ApplyComponentSpaceDelta(CSPose, Neck02Idx, NeckQ);
			ApplyComponentSpaceDelta(CSPose, HeadIdx,   HeadQ);
		}

		// Real-time 6x5 Antler Red Silk Ribbon Verlet Physics Overlay (parent -> child order so segments chain smoothly!)
		if (bApplyRibbons)
		{
			const float Alpha = FMath::Clamp(RibbonPhysicsBlend, 0.f, 1.f);
			for (int32 c = 0; c < NumChains; ++c)
			{
				for (int32 s = 0; s < NumSegs; ++s)
				{
					const FCompactPoseBoneIndex Idx = RibbonBoneIdx[c][s];
					if (Idx == INDEX_NONE || !CSPose.GetPose().IsValidIndex(Idx)) continue;

					FTransform BoneT = CSPose.GetComponentSpaceTransform(Idx);
					const FVector CurDirCS = BoneT.TransformVectorNoScale(RibbonLocalAxis[c][s]).GetSafeNormal();
					const FVector TgtDirCS = RibbonTargetDirCS[c][s].GetSafeNormal();
					if (CurDirCS.IsNearlyZero() || TgtDirCS.IsNearlyZero()) continue;

					const FQuat FullDelta = FQuat::FindBetweenNormals(CurDirCS, TgtDirCS);
					const FQuat BlendedDelta = (Alpha >= 0.995f)
						? FullDelta
						: FQuat::FastLerp(FQuat::Identity, FullDelta, Alpha).GetNormalized();
					BoneT.SetRotation((BlendedDelta * BoneT.GetRotation()).GetNormalized());
					CSPose.SetComponentSpaceTransform(Idx, BoneT);
				}
			}
		}

		FCSPose<FCompactPose>::ConvertComponentPosesToLocalPoses(MoveTemp(CSPose), Output.Pose);
	}
};

struct FAshenHornbearerAnimProxy : FAnimInstanceProxy
{
	FAshenHornbearerEvalNode EvalNode;

	explicit FAshenHornbearerAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

	virtual FAnimNode_Base* GetCustomRootNode() override { return &EvalNode; }
	virtual void GetCustomNodes(TArray<FAnimNode_Base*>& OutNodes) override
	{
		OutNodes.Add(&EvalNode);
	}

	virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override
	{
		FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);
		const auto* Owner = Cast<UAshenHornbearerAnimInstance>(InAnimInstance);
		if (!Owner) return;

		EvalNode.CurState = Owner->State;
		EvalNode.MoveAlpha = Owner->MoveAlpha;
		EvalNode.RunAlpha = Owner->RunAlpha;
		EvalNode.GazeYawDeg = Owner->GazeYawDeg;
		EvalNode.GazePitchDeg = Owner->GazePitchDeg;
		EvalNode.TurnLeanRollDeg = Owner->TurnLeanRollDeg;
		EvalNode.bProceduralActive = Owner->bProceduralActive && !Owner->bControlFrozen;
		EvalNode.bRibbonPhysicsValid = Owner->bRibbonPhysicsValid;
		EvalNode.RibbonPhysicsBlend = Owner->RibbonPhysicsBlend;

		if (Owner->bRibbonPhysicsValid)
		{
			for (int32 c = 0; c < UAshenHornbearerAnimInstance::NumRibbonChains; ++c)
			{
				for (int32 s = 0; s < UAshenHornbearerAnimInstance::SegmentsPerRibbon; ++s)
				{
					EvalNode.RibbonTargetDirCS[c][s] = Owner->RibbonTargetDirCS[c][s];
				}
			}
		}

		EvalNode.IdleEval.SetSequence(Owner->IdleClip);
		EvalNode.IdleEval.SetExplicitTime(Owner->IdleTime);
		EvalNode.WalkEval.SetSequence(Owner->WalkClip);
		EvalNode.WalkEval.SetExplicitTime(Owner->WalkTime);
		EvalNode.RunEval.SetSequence(Owner->RunClip);
		EvalNode.RunEval.SetExplicitTime(Owner->RunTime);
		EvalNode.PrimaryEval.SetSequence(Owner->PrimaryClip);
		EvalNode.PrimaryEval.SetExplicitTime(Owner->PrimaryTime);

		if (Owner->TransitionSerial != EvalNode.SeenTransitionSerial)
		{
			EvalNode.SeenTransitionSerial = Owner->TransitionSerial;
			EvalNode.PendingFadeSeconds = Owner->RequestedBlendSeconds;
		}
	}
};
} // namespace

UAshenHornbearerAnimInstance::UAshenHornbearerAnimInstance()
{
	for (int32 c = 0; c < NumRibbonChains; ++c)
	{
		CachedRibbonRootBoneIdx[c] = INDEX_NONE;
		for (int32 s = 0; s < SegmentsPerRibbon; ++s)
		{
			RibbonTargetDirCS[c][s] = FVector(0.f, 0.f, -1.f);
			RibbonChains[c].SegLen[s] = GRibbonDefaultSegLen[c];
		}
	}
}

FAnimInstanceProxy* UAshenHornbearerAnimInstance::CreateAnimInstanceProxy()
{
	return new FAshenHornbearerAnimProxy(this);
}

void UAshenHornbearerAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy)
{
	delete static_cast<FAshenHornbearerAnimProxy*>(InProxy);
}

void UAshenHornbearerAnimInstance::EnsureDefaultClipsLoaded()
{
	if (bDefaultClipsSearched) return;
	bDefaultClipsSearched = true;
	if (!IdleClip)      IdleClip      = TryLoadStagClip(AshenIdlePath);
	if (!WalkClip)      WalkClip      = TryLoadStagClip(AshenWalkPath);
	if (!ChargeLoopClip) ChargeLoopClip = TryLoadStagClip(AshenChargeLoopPath);
	// Direct user-approved reuse of ChargeLoop gallop for normal Chase Run (zero stiff run clip!)
	if (!RunClip)       RunClip       = ChargeLoopClip ? ChargeLoopClip.Get() : TryLoadStagClip(AshenRunPath);
	if (!HitReactClip)  HitReactClip  = TryLoadStagClip(AshenHitReactPath);
	if (!StunClip)      StunClip      = TryLoadStagClip(AshenStunPath);
	if (!KnockdownClip) KnockdownClip = TryLoadStagClip(AshenKnockdownPath);
	if (!DownLoopClip)  DownLoopClip  = TryLoadStagClip(AshenDownLoopPath);
	if (!GetUpClip)        GetUpClip        = TryLoadStagClip(AshenGetUpPath);
	if (!ChargeStartClip)  ChargeStartClip  = TryLoadStagClip(AshenChargeStartPath);
	if (!ChargeImpactClip)     ChargeImpactClip     = TryLoadStagClip(AshenChargeImpactPath);
	if (!MeleeDoubleStompClip) MeleeDoubleStompClip = TryLoadStagClip(AshenMeleeDoubleStompPath);
	if (!BrazierFireCastClip)  BrazierFireCastClip  = TryLoadStagClip(AshenBrazierFireCastPath);
	if (!SpinHindKickClip)     SpinHindKickClip     = TryLoadStagClip(AshenSpinHindKickPath);
	if (!DeathClip)            DeathClip            = TryLoadStagClip(AshenDeathPath);
}

UAnimSequence* UAshenHornbearerAnimInstance::ResolveClipForState(EAshenHornbearerAnimState InState) const
{
	switch (InState)
	{
	case EAshenHornbearerAnimState::Idle:         return IdleClip;
	case EAshenHornbearerAnimState::Walk:         return WalkClip ? WalkClip : IdleClip;
	case EAshenHornbearerAnimState::Run:          return ChargeLoopClip ? ChargeLoopClip : (RunClip ? RunClip : (WalkClip ? WalkClip : IdleClip));
	case EAshenHornbearerAnimState::HitReact:     return HitReactClip ? HitReactClip : IdleClip;
	case EAshenHornbearerAnimState::Stun:         return StunClip ? StunClip : IdleClip;
	case EAshenHornbearerAnimState::Knockdown:    return KnockdownClip ? KnockdownClip : DeathClip;
	case EAshenHornbearerAnimState::DownLoop:     return DownLoopClip ? DownLoopClip : KnockdownClip;
	case EAshenHornbearerAnimState::GetUp:        return GetUpClip ? GetUpClip : IdleClip;
	case EAshenHornbearerAnimState::ChargeStart:  return ChargeStartClip ? ChargeStartClip : (RunClip ? RunClip : IdleClip);
	case EAshenHornbearerAnimState::ChargeLoop:   return ChargeLoopClip ? ChargeLoopClip : (RunClip ? RunClip : IdleClip);
	case EAshenHornbearerAnimState::ChargeImpact:     return ChargeImpactClip ? ChargeImpactClip : IdleClip;
	case EAshenHornbearerAnimState::MeleeDoubleStomp: return MeleeDoubleStompClip ? MeleeDoubleStompClip : IdleClip;
	case EAshenHornbearerAnimState::BrazierFireCast:  return BrazierFireCastClip ? BrazierFireCastClip : IdleClip;
	case EAshenHornbearerAnimState::SpinHindKick:     return SpinHindKickClip ? SpinHindKickClip : IdleClip;
	case EAshenHornbearerAnimState::Death:            return DeathClip;
	default:                                      return PrimaryClip ? PrimaryClip : IdleClip;
	}
}

float UAshenHornbearerAnimInstance::GetStateClipLength(EAshenHornbearerAnimState InState) const
{
	const UAnimSequence* Seq = ResolveClipForState(InState);
	switch (InState)
	{
	case EAshenHornbearerAnimState::HitReact:     return SafeStagClipLength(Seq, 0.68f);
	case EAshenHornbearerAnimState::Stun:         return SafeStagClipLength(Seq, 2.40f);
	case EAshenHornbearerAnimState::Knockdown:    return SafeStagClipLength(Seq, 1.15f);
	case EAshenHornbearerAnimState::DownLoop:     return SafeStagClipLength(Seq, 1.80f);
	case EAshenHornbearerAnimState::GetUp:        return SafeStagClipLength(Seq, 1.50f);
	case EAshenHornbearerAnimState::ChargeStart:  return SafeStagClipLength(Seq, 1.00f);
	case EAshenHornbearerAnimState::ChargeLoop:   return SafeStagClipLength(Seq, 0.567f);
	case EAshenHornbearerAnimState::ChargeImpact:     return SafeStagClipLength(Seq, 1.15f);
	case EAshenHornbearerAnimState::MeleeDoubleStomp: return SafeStagClipLength(Seq, 1.50f);
	case EAshenHornbearerAnimState::BrazierFireCast:  return SafeStagClipLength(Seq, 2.50f);
	case EAshenHornbearerAnimState::SpinHindKick:     return SafeStagClipLength(Seq, 1.85f);
	case EAshenHornbearerAnimState::Death:            return SafeStagClipLength(Seq, 2.10f);
	default:                                      return SafeStagClipLength(Seq, 1.00f);
	}
}

void UAshenHornbearerAnimInstance::NativeInitializeAnimation()
{
	Super::NativeInitializeAnimation();
	EnsureDefaultClipsLoaded();
	PrimaryClip = ResolveClipForState(State);
	bHasPrevActorPos = false;
	bRibbonRootBonesCached = false;
	for (int32 c = 0; c < NumRibbonChains; ++c)
	{
		CachedRibbonRootBoneIdx[c] = INDEX_NONE;
		RibbonChains[c].bInitialized = false;
	}
}

void UAshenHornbearerAnimInstance::TransitionToState(
	EAshenHornbearerAnimState NewState,
	UAnimSequence* OverrideClip,
	float BlendSeconds,
	float StartTime)
{
	EnsureDefaultClipsLoaded();
	const EAshenHornbearerAnimState PrevState = State;
	const bool bWasLoco = IsStagLocomotionState(PrevState);
	const bool bNowLoco = IsStagLocomotionState(NewState);
	const bool bSameState = (PrevState == NewState) && (!OverrideClip || OverrideClip == PrimaryClip);

	State = NewState;
	PrimaryClip = OverrideClip ? OverrideClip : ResolveClipForState(NewState);
	PrimaryTime = FMath::Max(0.f, StartTime);

	// NEVER fire a frozen-snapshot crossfade between Idle/Walk/Run — MoveAlpha & RunAlpha already blend locomotion continuously!
	if (bWasLoco && bNowLoco && !OverrideClip)
	{
		return;
	}

	// Preserve exact ChargeLoop stride phase when returning directly from ChargeLoop -> Run/Chase!
	if (PrevState == EAshenHornbearerAnimState::ChargeLoop && bNowLoco && RunClip && RunClip == ChargeLoopClip)
	{
		RunTime = PrimaryTime;
	}

	if (!bSameState
		|| NewState == EAshenHornbearerAnimState::HitReact
		|| NewState == EAshenHornbearerAnimState::Knockdown
		|| NewState == EAshenHornbearerAnimState::MeleeDoubleStomp
		|| NewState == EAshenHornbearerAnimState::BrazierFireCast
		|| NewState == EAshenHornbearerAnimState::SpinHindKick)
	{
		RequestedBlendSeconds = FMath::Clamp(BlendSeconds, 0.05f, 0.35f);
		++TransitionSerial;
	}
}

void UAshenHornbearerAnimInstance::UpdateLocomotionMetrics(
	float EffectiveSpeed2D,
	float YawRateDegPerSec,
	bool bChaseIntent,
	float DeltaSeconds)
{
	CachedSpeed2D = FMath::Max(0.f, EffectiveSpeed2D);
	CachedYawRateDeg = YawRateDegPerSec;

	const bool bInLoco = IsStagLocomotionState(State);
	const float TargetMove = bInLoco ? FMath::Clamp((CachedSpeed2D - 10.f) / 95.f, 0.f, 1.f)
		: ((State == EAshenHornbearerAnimState::ChargeLoop) ? 1.f : 0.f);
	const float TargetRun = bInLoco
		? (bChaseIntent
			? FMath::Clamp((CachedSpeed2D - 165.f) / 165.f, 0.f, 1.f)
			: FMath::Clamp((CachedSpeed2D - 270.f) / 170.f, 0.f, 1.f))
		: ((State == EAshenHornbearerAnimState::ChargeLoop) ? 1.f : 0.f);

	const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.1f);
	MoveAlpha = FMath::FInterpTo(MoveAlpha, TargetMove, Dt, bInLoco ? 9.5f : 5.0f);
	RunAlpha  = FMath::FInterpTo(RunAlpha,  TargetRun,  Dt, bInLoco ? 7.5f : 5.0f);

	const float TargetLean = bInLoco
		? FMath::Clamp(-YawRateDegPerSec * 0.065f * MoveAlpha, -8.5f, 8.5f)
		: 0.f;
	TurnLeanRollDeg = FMath::FInterpTo(TurnLeanRollDeg, TargetLean, Dt, bInLoco ? 7.5f : 10.0f);

	if (bInLoco)
	{
		if (MoveAlpha < 0.08f)       State = EAshenHornbearerAnimState::Idle;
		else if (RunAlpha > 0.45f)   State = EAshenHornbearerAnimState::Run;
		else                         State = EAshenHornbearerAnimState::Walk;
	}
}

void UAshenHornbearerAnimInstance::SetGazeTargetWorld(bool bHasTarget, const FVector& WorldPoint)
{
	bHasGazeTarget = bHasTarget;
	GazeTargetWorld = WorldPoint;
}

void UAshenHornbearerAnimInstance::NativeUpdateAnimation(float DeltaSeconds)
{
	Super::NativeUpdateAnimation(DeltaSeconds);
	EnsureDefaultClipsLoaded();

	const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.08f);
	if (bControlFrozen)
	{
		return;
	}

	// Advance playback clocks (Run directly reuses ChargeLoop at 0.80x chase cadence so 480 cm/s stride stays weighted & fluid!)
	const float IdleLen = SafeStagClipLength(IdleClip, 4.00f);
	const float WalkLen = SafeStagClipLength(WalkClip, 1.40f);
	const float RunLen  = SafeStagClipLength(RunClip,  0.567f);

	IdleTime = FMath::Fmod(IdleTime + Dt, IdleLen);
	const float WalkRate = FMath::Clamp(CachedSpeed2D / RefWalkSpeedCms, 0.65f, 1.45f);
	const float RunRate  = FMath::Clamp((CachedSpeed2D / RefRunSpeedCms) * 0.80f, 0.64f, 1.18f);
	WalkTime = FMath::Fmod(WalkTime + Dt * WalkRate, WalkLen);
	RunTime  = FMath::Fmod(RunTime  + Dt * RunRate,  RunLen);

	if (!IsStagLocomotionState(State))
	{
		const float PrimLen = GetStateClipLength(State);
		const float PrimRate = (State == EAshenHornbearerAnimState::ChargeLoop && CachedSpeed2D > 120.f)
			? FMath::Clamp(CachedSpeed2D / RefChargeSpeedCms, 0.82f, 1.30f)
			: 1.0f;
		if (IsStagLoopingPrimaryState(State))
		{
			PrimaryTime = FMath::Fmod(PrimaryTime + Dt * PrimRate, PrimLen);
			if (State == EAshenHornbearerAnimState::ChargeLoop)
			{
				RunTime = PrimaryTime;
			}
		}
		else
		{
			PrimaryTime = FMath::Min(PrimaryTime + Dt * PrimRate, FMath::Max(0.f, PrimLen - 0.002f));
		}
	}

	// Skip ALL procedural gaze & ribbon Verlet physics on Dedicated Server & Dedicated Server PIE (0.00 ms server cost!)
	const UWorld* World = GetWorld();
	const UGameInstance* GI = World ? World->GetGameInstance() : nullptr;
	const bool bDedicatedServer = IsRunningDedicatedServer()
		|| (World && World->GetNetMode() == NM_DedicatedServer)
		|| (GI && GI->IsDedicatedServerInstance());
	if (bDedicatedServer)
	{
		bProceduralActive = false;
		bRibbonPhysicsValid = false;
		return;
	}
	bProceduralActive = true;

	// Subtle noble target gaze tracking while standing or moving
	float TargetGazeYaw = 0.f;
	float TargetGazePitch = 0.f;
	if (bHasGazeTarget && IsStagLocomotionState(State))
	{
		if (const AActor* OwnerActor = GetOwningActor())
		{
			const FVector EyePos = OwnerActor->GetActorLocation() + FVector(0.f, 0.f, 102.f) + OwnerActor->GetActorForwardVector() * 110.f;
			const FVector ToTgt = (GazeTargetWorld - EyePos);
			if (ToTgt.SizeSquared() > FMath::Square(80.f))
			{
				const FRotator LocalLook = OwnerActor->GetActorTransform().InverseTransformRotation(ToTgt.ToOrientationQuat()).Rotator();
				TargetGazeYaw   = FMath::Clamp(LocalLook.Yaw,   -18.f, 18.f);
				TargetGazePitch = FMath::Clamp(LocalLook.Pitch, -10.f, 10.f);
			}
		}
	}
	const float GazeRate = IsStagLocomotionState(State) ? 5.5f : 10.0f;
	GazeYawDeg   = FMath::FInterpTo(GazeYawDeg,   TargetGazeYaw,   Dt, GazeRate);
	GazePitchDeg = FMath::FInterpTo(GazePitchDeg, TargetGazePitch, Dt, GazeRate);

	StepRibbonVerletPhysics(Dt);
}

void UAshenHornbearerAnimInstance::StepRibbonVerletPhysics(float DeltaSeconds)
{
	USkeletalMeshComponent* SkelComp = GetSkelMeshComponent();
	const AActor* OwnerActor = GetOwningActor();
	if (!SkelComp || !OwnerActor || DeltaSeconds <= KINDA_SMALL_NUMBER)
	{
		bRibbonPhysicsValid = false;
		return;
	}

	WindClockSec += DeltaSeconds;

	const FTransform CompToWorld = SkelComp->GetComponentTransform();
	const FVector ActorPos = OwnerActor->GetActorLocation();
	FVector ActorVel = FVector::ZeroVector;
	bool bTeleported = false;
	if (bHasPrevActorPos)
	{
		const FVector DeltaPos = ActorPos - PrevActorPos;
		if (DeltaPos.SizeSquared() > FMath::Square(150.f))
		{
			bTeleported = true;
		}
		else
		{
			ActorVel = DeltaPos / FMath::Max(DeltaSeconds, 0.001f);
		}
	}
	PrevActorPos = ActorPos;
	bHasPrevActorPos = true;

	// R10 Heavy Ceremonial Brocade Banners: slow majestic wind billow, strong weighted gravity (-2800..-3700),
	// high internal silk damping (9.8), velocity cap & downward-cone ceiling so ribbons NEVER twitch wildly above the antlers!
	const float WindAngle = 0.55f * FMath::Sin(WindClockSec * 0.24f) + 0.30f * FMath::Cos(WindClockSec * 0.13f);
	const float WindGust  = 95.f + 45.f * FMath::Sin(WindClockSec * 0.85f) + 25.f * FMath::Cos(WindClockSec * 1.45f);
	const FVector AmbientWind(FMath::Cos(WindAngle) * WindGust, FMath::Sin(WindAngle) * WindGust, 0.f);

	// Grounded aerodynamic slipstream (trails heavily behind horns during ChargeRush without flipping skyward!)
	const FVector Slipstream = -ActorVel.GetClampedToMaxSize(950.f) * 0.72f;
	const float FloorClampZ = GroundFloorZ + 3.0f;

	// Gently relax ribbon wind during terminal death repose so fallen banners rest peacefully on earth
	const bool bDeadCalm = (State == EAshenHornbearerAnimState::Death && PrimaryTime > 1.45f);
	const bool bSpinHeavy = (State == EAshenHornbearerAnimState::SpinHindKick);
	const float WindScale = bDeadCalm ? 0.18f : 1.0f;
	const bool bHighSpeedMove = (CachedSpeed2D > 420.f || State == EAshenHornbearerAnimState::ChargeLoop);

	constexpr int32 Substeps = 4;
	const float SubDt = DeltaSeconds / float(Substeps);
	const float SubDtSq = SubDt * SubDt;
	// Heavy over-damped brocade silk air drag (eliminates high-frequency jitter & frantic snapping!)
	const float Drag = FMath::Exp((bDeadCalm ? -12.0f : -9.8f) * SubDt);
	const float MaxParticleStep = (bSpinHeavy ? 190.f : (bHighSpeedMove ? 340.f : 230.f)) * SubDt;
	const float MaxUpwardDirZ = bSpinHeavy ? -0.45f : (bHighSpeedMove ? 0.16f : 0.06f);

	if (!bRibbonRootBonesCached)
	{
		bool bResolvedAny = false;
		for (int32 c = 0; c < NumRibbonChains; ++c)
		{
			const FName RootBoneName(*FString::Printf(TEXT("%s_01"), GRibbonChainPrefixes[c]));
			CachedRibbonRootBoneIdx[c] = SkelComp->GetBoneIndex(RootBoneName);
			if (CachedRibbonRootBoneIdx[c] != INDEX_NONE) bResolvedAny = true;
		}
		if (bResolvedAny)
		{
			bRibbonRootBonesCached = true;
		}
	}

	bool bAnyValid = false;
	for (int32 c = 0; c < NumRibbonChains; ++c)
	{
		const int32 RootBoneIdx = CachedRibbonRootBoneIdx[c];
		if (RootBoneIdx == INDEX_NONE) continue;

		const FTransform AnchorWorldT = SkelComp->GetBoneTransform(RootBoneIdx, CompToWorld);
		const FVector AnchorW = AnchorWorldT.GetLocation();

		FRibbonVerletChain& Ch = RibbonChains[c];

		// Measure true segment lengths once from skeleton when initialized
		if (!Ch.bInitialized || bTeleported || FVector::DistSquared(Ch.Pos[0], AnchorW) > FMath::Square(150.f))
		{
			FVector PrevPt = AnchorW;
			Ch.Pos[0] = AnchorW;
			Ch.Prev[0] = AnchorW;
			for (int32 s = 0; s < SegmentsPerRibbon; ++s)
			{
				const FName NextName(*FString::Printf(TEXT("%s_%02d"), GRibbonChainPrefixes[c], s + 2));
				const int32 NextIdx = (s + 1 < SegmentsPerRibbon) ? SkelComp->GetBoneIndex(NextName) : INDEX_NONE;
				float Len = GRibbonDefaultSegLen[c];
				FVector NextPt = PrevPt + FVector(0.f, 0.f, -Len);
				if (NextIdx != INDEX_NONE)
				{
					NextPt = SkelComp->GetBoneTransform(NextIdx, CompToWorld).GetLocation();
					const float Measured = FVector::Dist(PrevPt, NextPt);
					if (Measured > 2.f && Measured < 60.f)
					{
						Len = Measured;
					}
				}
				Ch.SegLen[s] = Len;
				Ch.Pos[s + 1] = NextPt;
				Ch.Prev[s + 1] = NextPt;
				PrevPt = NextPt;
			}
			Ch.bInitialized = true;
		}

		const float Ph = GRibbonChainPhase[c];
		const FVector AnchorStart = Ch.Pos[0];
		const FVector SubAnchorDelta = (AnchorW - AnchorStart) / float(Substeps);

		for (int32 sub = 0; sub < Substeps; ++sub)
		{
			const float Alpha = float(sub + 1) / float(Substeps);
			const FVector PinPos = FMath::Lerp(AnchorStart, AnchorW, Alpha);
			Ch.Pos[0] = PinPos;
			Ch.Prev[0] = PinPos;

			const float SimT = WindClockSec - DeltaSeconds + SubDt * float(sub + 1);
			for (int32 k = 1; k <= SegmentsPerRibbon; ++k)
			{
				const float Frac = float(k) / float(SegmentsPerRibbon);
				const FVector Cur = Ch.Pos[k];
				FVector Vel;
				if (bSpinHeavy)
				{
					// High-angular-speed 360 deg spin: damp & cap velocity relative to spinning antler anchor
					// so heavy ceremonial banners sweep gracefully downward/outward instead of trailing flat horizontal!
					const float Carry = 0.76f - 0.14f * Frac;
					FVector VelRel = (Cur - Ch.Prev[k] - SubAnchorDelta) * Drag;
					const float RelSq = VelRel.SizeSquared();
					if (RelSq > MaxParticleStep * MaxParticleStep)
					{
						VelRel *= (MaxParticleStep / FMath::Sqrt(RelSq));
					}
					Vel = SubAnchorDelta * Carry + VelRel;
				}
				else
				{
					Vel = (Cur - Ch.Prev[k]) * Drag;
					const float VelSq = Vel.SizeSquared();
					if (VelSq > MaxParticleStep * MaxParticleStep)
					{
						Vel *= (MaxParticleStep / FMath::Sqrt(VelSq));
					}
				}

				// Slow, stately low-frequency banner sway (no rapid high-frequency flutter!)
				const float Wave1 = FMath::Sin(SimT * 1.9f - Frac * 2.4f + Ph);
				const float Wave2 = FMath::Cos(SimT * 3.1f - Frac * 3.6f + Ph * 1.4f);
				const FVector Flutter(
					62.f * WindScale * (0.30f + 0.70f * Frac) * (0.68f * Wave1 + 0.32f * Wave2),
					50.f * WindScale * (0.30f + 0.70f * Frac) * (0.58f * Wave2 + 0.42f * Wave1),
					6.f  * WindScale * Frac * FMath::Sin(SimT * 2.1f - Frac * 2.0f + Ph)
				);

				// Progressive heavy gold-trimmed banner gravity (-2800..-3700 cm/s^2, extra weighty on 360 spin!)
				const FVector HeavyGravity(0.f, 0.f, bSpinHeavy ? (-3600.f - 1100.f * Frac) : (-2800.f - 900.f * Frac));
				const FVector Acc = HeavyGravity + (AmbientWind * WindScale + Slipstream) * (0.35f + 0.65f * Frac) + Flutter;
				FVector Next = Cur + Vel + Acc * SubDtSq;

				// Ground-plane drape clamp (heavy banners settle calmly across floor on Knockdown / Death!)
				if (Next.Z < FloorClampZ)
				{
					Next.Z = FloorClampZ;
					Next.X = FMath::Lerp(Next.X, Cur.X, 0.45f);
					Next.Y = FMath::Lerp(Next.Y, Cur.Y, 0.45f);
				}
				Ch.Prev[k] = Cur;
				Ch.Pos[k]  = Next;
			}

			// Distance constraints + heavy downward-cone ceiling (prevents ribbons ever flipping crazily above antlers!)
			for (int32 iter = 0; iter < 4; ++iter)
			{
				Ch.Pos[0] = PinPos;
				for (int32 k = 1; k <= SegmentsPerRibbon; ++k)
				{
					const FVector Delta = Ch.Pos[k] - Ch.Pos[k - 1];
					const float Len = Delta.Size();
					if (Len > KINDA_SMALL_NUMBER)
					{
						FVector Dir = Delta / Len;
						if (Ch.Pos[k - 1].Z > (FloorClampZ + 18.f) && Dir.Z > MaxUpwardDirZ)
						{
							Dir.Z = MaxUpwardDirZ;
							Dir = Dir.GetSafeNormal();
						}
						Ch.Pos[k] = Ch.Pos[k - 1] + Dir * Ch.SegLen[k - 1];
					}
					if (Ch.Pos[k].Z < FloorClampZ)
					{
						Ch.Pos[k].Z = FloorClampZ;
					}
				}
			}
		}

		// Store solved segment directions in Component Space for Evaluate_AnyThread
		for (int32 s = 0; s < SegmentsPerRibbon; ++s)
		{
			const FVector DirWorld = (Ch.Pos[s + 1] - Ch.Pos[s]).GetSafeNormal();
			RibbonTargetDirCS[c][s] = CompToWorld.InverseTransformVectorNoScale(DirWorld).GetSafeNormal();
		}
		bAnyValid = true;
	}

	bRibbonPhysicsValid = bAnyValid;
	// Smooth ramp-in on first 0.25s after spawn so ribbons never pop on frame 1
	RibbonPhysicsBlend = bAnyValid ? FMath::FInterpTo(RibbonPhysicsBlend, 1.0f, DeltaSeconds, 8.0f) : 0.f;
}
