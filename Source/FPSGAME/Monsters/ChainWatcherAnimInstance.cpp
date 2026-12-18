#include "ChainWatcherAnimInstance.h"

#include "MonsterSurfaceGroundingNode.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNodeSpaceConversions.h"
#include "Animation/AnimNode_TransitionPoseEvaluator.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "AnimationRuntime.h"
#include "AnimNodes/AnimNode_PoseSnapshot.h"
#include "AnimNodes/AnimNode_SequenceEvaluator.h"
#include "BoneContainer.h"
#include "BonePose.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "UObject/Package.h"

namespace
{
constexpr TCHAR ChainWatcherIdleAnimPath[]       = TEXT("/Game/Monsters/ChainWatcher/Animations/A_ChainWatcher_Idle.A_ChainWatcher_Idle");
constexpr TCHAR ChainWatcherWalkAnimPath[]       = TEXT("/Game/Monsters/ChainWatcher/Animations/A_ChainWatcher_Walk.A_ChainWatcher_Walk");
constexpr TCHAR ChainWatcherChaseAnimPath[]      = TEXT("/Game/Monsters/ChainWatcher/Animations/A_ChainWatcher_Chase.A_ChainWatcher_Chase");
constexpr TCHAR ChainWatcherHitAnimPath[]        = TEXT("/Game/Monsters/ChainWatcher/Animations/A_ChainWatcher_Hit.A_ChainWatcher_Hit");
constexpr TCHAR ChainWatcherDeathAnimPath[]      = TEXT("/Game/Monsters/ChainWatcher/Animations/A_ChainWatcher_Death.A_ChainWatcher_Death");
constexpr TCHAR ChainWatcherLanternWhipAnimPath[]= TEXT("/Game/Monsters/ChainWatcher/Animations/A_ChainWatcher_AttackLanternWhip.A_ChainWatcher_AttackLanternWhip");
constexpr TCHAR ChainWatcherEyeBeamAnimPath[]    = TEXT("/Game/Monsters/ChainWatcher/Animations/A_ChainWatcher_AttackEyeBeam.A_ChainWatcher_AttackEyeBeam");
constexpr TCHAR ChainWatcherGroundSlamAnimPath[] = TEXT("/Game/Monsters/ChainWatcher/Animations/A_ChainWatcher_AttackGroundSlam.A_ChainWatcher_AttackGroundSlam");

bool IsChainWatcherLocomotionState(EChainWatcherAnimState S)
{
	return S == EChainWatcherAnimState::Idle
		|| S == EChainWatcherAnimState::Walk
		|| S == EChainWatcherAnimState::Chase;
}

float SafeCWClipLength(const UAnimSequence* Seq, float Fallback = 1.0f)
{
	return (Seq && Seq->GetPlayLength() > 0.05f) ? Seq->GetPlayLength() : Fallback;
}

UAnimSequence* TryLoadOptionalClip(const TCHAR* AssetPath)
{
	// Avoid noisy load warnings before Colab clips are imported into /Game/Monsters/ChainWatcher/Animations/
	const FString PackageName = FPackageName::ObjectPathToPackageName(FString(AssetPath));
	if (!FPackageName::DoesPackageExist(PackageName))
	{
		return nullptr;
	}
	return LoadObject<UAnimSequence>(nullptr, AssetPath);
}

/** Stage 1 (Local Space): Evaluates locomotion/combat/death clips + crossfades BEFORE terrain foot-grounding IK. */
struct FChainWatcherBaseEvalNode : FAnimNode_Base
{
	FAnimNode_SequenceEvaluator_Standalone PrimaryEval;
	FAnimNode_SequenceEvaluator_Standalone IdleEval;
	FAnimNode_SequenceEvaluator_Standalone WalkEval;
	FAnimNode_SequenceEvaluator_Standalone ChaseEval;
	FAnimNode_PoseSnapshot SnapshotNode;
	FAnimNode_TransitionPoseEvaluator HistoryPoses[2];

	TArray<FPerBoneBlendWeight> BlendWeightsA;
	TArray<FPerBoneBlendWeight> BlendWeightsB;
	TArray<FPerBoneBlendWeight> FadeWeights;

	int32 LastHistorySlot = 0;
	int32 CachedBoneCount = 0;
	bool bHasHistory = false;
	uint32 SeenTransitionSerial = 0;
	float FadeDuration = 0.f;
	float FadeElapsed = 0.f;

	EChainWatcherAnimState CurState = EChainWatcherAnimState::Idle;
	bool bHoldingSnapshot = false;
	float MoveAlpha = 0.f;
	float ChaseAlpha = 0.f;

	FChainWatcherBaseEvalNode()
	{
		for (auto* Eval : { &PrimaryEval, &IdleEval, &WalkEval, &ChaseEval })
		{
			Eval->SetShouldLoop(false);
			Eval->SetTeleportToExplicitTime(true);
		}
		SnapshotNode.Mode = ESnapshotSourceMode::SnapshotPin;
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
		WalkEval.Initialize_AnyThread(Context);
		ChaseEval.Initialize_AnyThread(Context);
		SnapshotNode.Initialize_AnyThread(Context);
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
		ChaseEval.CacheBones_AnyThread(Context);
		SnapshotNode.CacheBones_AnyThread(Context);
		for (auto& H : HistoryPoses)
		{
			H.CacheBones_AnyThread(Context);
		}

		const FBoneContainer& Bones = Context.AnimInstanceProxy->GetRequiredBones();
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
		if (bHoldingSnapshot)
		{
			SnapshotNode.Update_AnyThread(Context);
			return;
		}
		PrimaryEval.Update_AnyThread(Context);
		IdleEval.Update_AnyThread(Context);
		WalkEval.Update_AnyThread(Context);
		ChaseEval.Update_AnyThread(Context);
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

	virtual void Evaluate_AnyThread(FPoseContext& Output) override
	{
		if (bHoldingSnapshot && SnapshotNode.Snapshot.bIsValid)
		{
			SnapshotNode.Evaluate_AnyThread(Output);
			return;
		}

		// 1) Evaluate base AnimSequence state machine (or RefPose gracefully before clips exist)
		if (IsChainWatcherLocomotionState(CurState))
		{
			if (IdleEval.GetSequence())
			{
				IdleEval.Evaluate_AnyThread(Output);
			}
			else
			{
				Output.ResetToRefPose();
			}

			if (MoveAlpha > 0.01f && (WalkEval.GetSequence() || ChaseEval.GetSequence()))
			{
				FPoseContext MovePose(Output);
				if (WalkEval.GetSequence())
				{
					WalkEval.Evaluate_AnyThread(MovePose);
				}
				else
				{
					MovePose.ResetToRefPose();
				}

				if (ChaseAlpha > 0.01f && ChaseEval.GetSequence())
				{
					FPoseContext ChasePose(Output);
					ChaseEval.Evaluate_AnyThread(ChasePose);
					BlendTwoPoses(MovePose, ChasePose, ChaseAlpha, BlendWeightsA);
				}
				BlendTwoPoses(Output, MovePose, MoveAlpha, BlendWeightsB);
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

		// 2) Smooth crossfade from cached pre-grounding pose on state change (never double-stacks IK!)
		if (bHasHistory && FadeDuration > 0.01f && FadeElapsed < FadeDuration)
		{
			const float Alpha = FMath::SmoothStep(0.f, 1.f, FMath::Clamp(FadeElapsed / FadeDuration, 0.f, 1.f));
			FPoseContext PrevPose(Output);
			HistoryPoses[LastHistorySlot].Evaluate_AnyThread(PrevPose);
			BlendTwoPoses(PrevPose, Output, Alpha, FadeWeights);
			Output = PrevPose;
		}

		// 3) Record clean uncorrected local history pose for next state crossfade
		const int32 WriteSlot = 1 - LastHistorySlot;
		HistoryPoses[WriteSlot].CachePose(Output);
		LastHistorySlot = WriteSlot;
		bHasHistory = true;
	}
};

/** Stage 3 (Component Space): Runs AFTER FMonsterSurfaceGroundingNode to overlay breathing, eyeball gaze, laser shake & 6-lantern pendulums. */
struct FChainWatcherProceduralOverlayNode : FAnimNode_Base
{
	static constexpr int32 NChains = UChainWatcherAnimInstance::NumLanternChains;

	FComponentSpacePoseLink ComponentPose;

	// Cached anatomical component-space basis derived directly from RefSkeleton!
	FVector CompUp      = FVector::UpVector;
	FVector CompForward = FVector(0.f, 1.f, 0.f);
	FVector CompLeft    = FVector(-1.f, 0.f, 0.f);

	// Cached compact bone indices
	FCompactPoseBoneIndex Spine02Idx{ INDEX_NONE };
	FCompactPoseBoneIndex Spine04Idx{ INDEX_NONE };
	FCompactPoseBoneIndex HeadIdx{ INDEX_NONE };
	FCompactPoseBoneIndex EyeballCoreIdx{ INDEX_NONE };
	FCompactPoseBoneIndex WristChain01Idx{ INDEX_NONE };
	FCompactPoseBoneIndex WristChain02Idx{ INDEX_NONE };
	FCompactPoseBoneIndex LanternChainAIdx[NChains];
	FCompactPoseBoneIndex LanternChainBIdx[NChains];
	FCompactPoseBoneIndex LanternBodyIdx[NChains];

	EChainWatcherAnimState CurState = EChainWatcherAnimState::Idle;
	bool bHoldingSnapshot = false;
	bool bHasAnyLocomotionClip = false;
	bool bProceduralActive = true;
	float ChainPhysicsAlpha = 1.f;
	float BreathClockSec = 0.f;
	float BreathAmp = 1.f;
	float EyeGazeYawDeg = 0.f;
	float EyeGazePitchDeg = 0.f;
	float LaserChargeAlpha = 0.f;
	float LaserFireAlpha = 0.f;
	float LaserPulseBeat = 0.f;
	float LaserShakeClock = 0.f;
	float LanternPitchDeg[NChains] = {};
	float LanternRollDeg[NChains]  = {};
	float LanternTipLagPitchDeg[NChains] = {};
	float LanternTipLagRollDeg[NChains]  = {};
	float LanternTwistDeg[NChains] = {};
	float WristChainPitchDeg = 0.f;
	float WristChainRollDeg  = 0.f;

	FChainWatcherProceduralOverlayNode()
	{
		for (int32 I = 0; I < NChains; ++I)
		{
			LanternChainAIdx[I] = FCompactPoseBoneIndex(INDEX_NONE);
			LanternChainBIdx[I] = FCompactPoseBoneIndex(INDEX_NONE);
			LanternBodyIdx[I]   = FCompactPoseBoneIndex(INDEX_NONE);
		}
	}

	virtual void Initialize_AnyThread(const FAnimationInitializeContext& Context) override
	{
		FAnimNode_Base::Initialize_AnyThread(Context);
		ComponentPose.Initialize(Context);
	}

	virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& Context) override
	{
		FAnimNode_Base::CacheBones_AnyThread(Context);
		ComponentPose.CacheBones(Context);

		const FBoneContainer& Bones = Context.AnimInstanceProxy->GetRequiredBones();
		auto ResolveBone = [&](const TCHAR* Name) -> FCompactPoseBoneIndex
		{
			return Bones.GetCompactPoseIndexFromSkeletonIndex(Bones.GetPoseBoneIndexForBoneName(FName(Name)));
		};

		Spine02Idx      = ResolveBone(TEXT("spine_02"));
		Spine04Idx      = ResolveBone(TEXT("spine_04"));
		HeadIdx         = ResolveBone(TEXT("head"));
		EyeballCoreIdx  = ResolveBone(TEXT("eyeball_core"));
		WristChain01Idx = ResolveBone(TEXT("wrist_chain_l_01"));
		WristChain02Idx = ResolveBone(TEXT("wrist_chain_l_02"));

		static const TCHAR* ChainANames[NChains] = {
			TEXT("lantern_chain_01_a"), TEXT("lantern_chain_02_a"), TEXT("lantern_chain_03_a"),
			TEXT("lantern_chain_04_a"), TEXT("lantern_chain_05_a"), TEXT("lantern_chain_06_a"),
		};
		static const TCHAR* ChainBNames[NChains] = {
			TEXT("lantern_chain_01_b"), TEXT("lantern_chain_02_b"), TEXT("lantern_chain_03_b"),
			TEXT("lantern_chain_04_b"), TEXT("lantern_chain_05_b"), TEXT("lantern_chain_06_b"),
		};
		static const TCHAR* LanternNames[NChains] = {
			TEXT("lantern_01"), TEXT("lantern_02"), TEXT("lantern_03"),
			TEXT("lantern_04"), TEXT("lantern_05"), TEXT("lantern_06"),
		};
		for (int32 I = 0; I < NChains; ++I)
		{
			LanternChainAIdx[I] = ResolveBone(ChainANames[I]);
			LanternChainBIdx[I] = ResolveBone(ChainBNames[I]);
			LanternBodyIdx[I]   = ResolveBone(LanternNames[I]);
		}

		const FReferenceSkeleton& Ref = Bones.GetReferenceSkeleton();
		const TArray<FTransform>& LocalRef = Ref.GetRefBonePose();
		if (LocalRef.Num() > 0)
		{
			TArray<FTransform> CompRef = LocalRef;
			for (int32 I = 0; I < CompRef.Num(); ++I)
			{
				const int32 ParentIdx = Ref.GetParentIndex(I);
				if (ParentIdx >= 0)
				{
					CompRef[I] *= CompRef[ParentIdx];
				}
			}
			auto RefPos = [&](const TCHAR* Name, FVector& OutPos) -> bool
			{
				const int32 Idx = Ref.FindBoneIndex(Name);
				if (Idx != INDEX_NONE && CompRef.IsValidIndex(Idx))
				{
					OutPos = CompRef[Idx].GetLocation();
					return true;
				}
				return false;
			};

			FVector PelvisP, Spine5P, ArmLP, ArmRP, FootLP, BallLP;
			if (RefPos(TEXT("pelvis"), PelvisP) && RefPos(TEXT("spine_05"), Spine5P))
			{
				CompUp = (Spine5P - PelvisP).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
			}
			FVector AcrossL = FVector(-1.f, 0.f, 0.f);
			if (RefPos(TEXT("upperarm_l"), ArmLP) && RefPos(TEXT("upperarm_r"), ArmRP))
			{
				AcrossL = (ArmLP - ArmRP).GetSafeNormal(UE_SMALL_NUMBER, AcrossL);
			}
			if (RefPos(TEXT("foot_l"), FootLP) && RefPos(TEXT("ball_l"), BallLP))
			{
				CompForward = (BallLP - FootLP).GetSafeNormal2D();
			}
			if (CompForward.IsNearlyZero())
			{
				CompForward = FVector::CrossProduct(CompUp, AcrossL).GetSafeNormal(UE_SMALL_NUMBER, FVector(0.f, 1.f, 0.f));
			}
			CompLeft = FVector::CrossProduct(CompForward, CompUp).GetSafeNormal(UE_SMALL_NUMBER, AcrossL);
			if (FVector::DotProduct(CompLeft, AcrossL) < 0.0)
			{
				CompLeft = -CompLeft;
			}
			CompForward = FVector::CrossProduct(CompUp, CompLeft).GetSafeNormal(UE_SMALL_NUMBER, CompForward);
		}
	}

	virtual void Update_AnyThread(const FAnimationUpdateContext& Context) override
	{
		FAnimNode_Base::Update_AnyThread(Context);
		ComponentPose.Update(Context);
	}

	static void ApplyCompSpaceDeltaRotation(
		FCSPose<FCompactPose>& CSPose,
		const FCompactPoseBoneIndex BoneIdx,
		const FQuat& CompDeltaRot)
	{
		if (BoneIdx == INDEX_NONE || CompDeltaRot.IsIdentity(1e-5f)) return;
		FTransform BoneCS = CSPose.GetComponentSpaceTransform(BoneIdx);
		BoneCS.SetRotation((CompDeltaRot * BoneCS.GetRotation()).GetNormalized());
		CSPose.SetComponentSpaceTransform(BoneIdx, BoneCS);
	}

	virtual void EvaluateComponentSpace_AnyThread(FComponentSpacePoseContext& Output) override
	{
		ComponentPose.EvaluateComponentSpace(Output);
		if (bHoldingSnapshot || !bProceduralActive || CurState == EChainWatcherAnimState::Death)
		{
			return;
		}

		FCSPose<FCompactPose>& CSPose = Output.Pose;
		const FVector CompRight = -CompLeft;

		// 1) Organic hunched breathing (muted smoothly during authored CustomAttack clips!)
		const float BreathScale = (bHasAnyLocomotionClip ? 0.35f : 1.0f) * ChainPhysicsAlpha;
		const float BreathSin = FMath::Sin(BreathClockSec * 1.85f) * BreathScale * BreathAmp;
		const float BreathSway = FMath::Sin(BreathClockSec * 0.92f) * BreathScale * BreathAmp;
		if (ChainPhysicsAlpha > 0.01f && Spine02Idx != INDEX_NONE)
		{
			const FQuat QSpine2 = FQuat(CompRight, FMath::DegreesToRadians(BreathSin * 2.2f))
				* FQuat(CompForward, FMath::DegreesToRadians(BreathSway * 1.4f));
			ApplyCompSpaceDeltaRotation(CSPose, Spine02Idx, QSpine2);
		}
		if (ChainPhysicsAlpha > 0.01f && Spine04Idx != INDEX_NONE)
		{
			const FQuat QSpine4 = FQuat(CompRight, FMath::DegreesToRadians(BreathSin * 2.6f));
			ApplyCompSpaceDeltaRotation(CSPose, Spine04Idx, QSpine4);
		}
		if (HeadIdx != INDEX_NONE && !bHasAnyLocomotionClip)
		{
			const FQuat QHead = FQuat(CompUp, FMath::DegreesToRadians(EyeGazeYawDeg * 0.35f + BreathSway * 2.0f))
				* FQuat(CompRight, FMath::DegreesToRadians(EyeGazePitchDeg * 0.28f - BreathSin * 1.8f));
			ApplyCompSpaceDeltaRotation(CSPose, HeadIdx, QHead);
		}

		// 2) Predatory Giant Eyeball Gaze Tracking + Laser Recoil Tremor
		const float LaserEnergy = FMath::Max(LaserChargeAlpha * LaserChargeAlpha, LaserFireAlpha);
		if (LaserEnergy > 0.01f)
		{
			const float ShakeAmp = (LaserChargeAlpha * LaserChargeAlpha * 1.45f)
				+ (LaserFireAlpha * (1.25f + 1.35f * LaserPulseBeat));
			const float PitchVib = FMath::Sin(LaserShakeClock * 52.f) * ShakeAmp;
			const float YawVib   = FMath::Cos(LaserShakeClock * 43.f + 0.8f) * ShakeAmp * 0.85f;
			const float BackKick = -LaserFireAlpha * (2.6f + 1.8f * LaserPulseBeat);
			if (Spine04Idx != INDEX_NONE)
			{
				ApplyCompSpaceDeltaRotation(CSPose, Spine04Idx,
					FQuat(CompRight, FMath::DegreesToRadians(BackKick * 0.45f + PitchVib * 0.30f)));
			}
			if (HeadIdx != INDEX_NONE)
			{
				ApplyCompSpaceDeltaRotation(CSPose, HeadIdx,
					FQuat(CompUp, FMath::DegreesToRadians(YawVib * 0.55f))
					* FQuat(CompRight, FMath::DegreesToRadians(BackKick * 0.55f + PitchVib * 0.65f)));
			}
		}
		if (EyeballCoreIdx != INDEX_NONE)
		{
			const float EyeScale = (CurState == EChainWatcherAnimState::CustomAttack) ? 0.72f : 1.0f;
			const float EyeJitterY = (LaserEnergy > 0.01f) ? FMath::Sin(LaserShakeClock * 68.f) * LaserEnergy * 1.8f : 0.f;
			const float EyeJitterP = (LaserEnergy > 0.01f) ? FMath::Cos(LaserShakeClock * 59.f) * LaserEnergy * 1.5f : 0.f;
			const FQuat QEye = FQuat(CompUp, FMath::DegreesToRadians(EyeGazeYawDeg * EyeScale + EyeJitterY))
				* FQuat(CompRight, FMath::DegreesToRadians(EyeGazePitchDeg * EyeScale + EyeJitterP));
			ApplyCompSpaceDeltaRotation(CSPose, EyeballCoreIdx, QEye);
		}

		// 3) Procedural 6-lantern & wrist-chain spring pendulums (muted during baked 480Hz Attack/Hit clips)
		if (ChainPhysicsAlpha > 0.01f)
		{
			if (WristChain01Idx != INDEX_NONE)
			{
				const FQuat QWrist1 = FQuat(CompRight, FMath::DegreesToRadians(WristChainPitchDeg * 0.65f * ChainPhysicsAlpha))
					* FQuat(CompForward, FMath::DegreesToRadians(WristChainRollDeg * 0.65f * ChainPhysicsAlpha));
				ApplyCompSpaceDeltaRotation(CSPose, WristChain01Idx, QWrist1);
			}
			if (WristChain02Idx != INDEX_NONE)
			{
				const FQuat QWrist2 = FQuat(CompRight, FMath::DegreesToRadians(WristChainPitchDeg * 0.55f * ChainPhysicsAlpha))
					* FQuat(CompForward, FMath::DegreesToRadians(WristChainRollDeg * 0.55f * ChainPhysicsAlpha));
				ApplyCompSpaceDeltaRotation(CSPose, WristChain02Idx, QWrist2);
			}

			for (int32 I = 0; I < NChains; ++I)
			{
				const float Pitch = LanternPitchDeg[I] * ChainPhysicsAlpha;
				const float Roll  = LanternRollDeg[I] * ChainPhysicsAlpha;
				const float LagP  = LanternTipLagPitchDeg[I] * ChainPhysicsAlpha;
				const float LagR  = LanternTipLagRollDeg[I] * ChainPhysicsAlpha;
				const float Twist = LanternTwistDeg[I] * ChainPhysicsAlpha;

				if (LanternChainAIdx[I] != INDEX_NONE)
				{
					const FQuat QA = FQuat(CompRight, FMath::DegreesToRadians(Pitch * 0.45f))
						* FQuat(CompForward, FMath::DegreesToRadians(Roll * 0.45f));
					ApplyCompSpaceDeltaRotation(CSPose, LanternChainAIdx[I], QA);
				}
				if (LanternChainBIdx[I] != INDEX_NONE)
				{
					const FQuat QB = FQuat(CompRight, FMath::DegreesToRadians(Pitch * 0.55f + LagP * 0.35f))
						* FQuat(CompForward, FMath::DegreesToRadians(Roll * 0.55f + LagR * 0.35f));
					ApplyCompSpaceDeltaRotation(CSPose, LanternChainBIdx[I], QB);
				}
				if (LanternBodyIdx[I] != INDEX_NONE)
				{
					const FQuat QL = FQuat(CompRight, FMath::DegreesToRadians(LagP * 0.50f))
						* FQuat(CompForward, FMath::DegreesToRadians(LagR * 0.50f))
						* FQuat(CompUp, FMath::DegreesToRadians(Twist));
					ApplyCompSpaceDeltaRotation(CSPose, LanternBodyIdx[I], QL);
				}
			}
		}
	}
};

struct FChainWatcherAnimProxy : FAnimInstanceProxy
{
	FChainWatcherBaseEvalNode BaseEval;
	FAnimNode_ConvertLocalToComponentSpace ToComponent;
	FMonsterSurfaceGroundingNode SurfaceGround;
	FChainWatcherProceduralOverlayNode Procedural;
	FAnimNode_ConvertComponentToLocalSpace ToLocal;

	explicit FChainWatcherAnimProxy(UAnimInstance* Instance)
		: FAnimInstanceProxy(Instance)
		, SurfaceGround(Instance)
	{
		ToComponent.LocalPose.SetLinkNode(&BaseEval);
		SurfaceGround.ComponentPose.SetLinkNode(&ToComponent);
		Procedural.ComponentPose.SetLinkNode(&SurfaceGround);
		ToLocal.ComponentPose.SetLinkNode(&Procedural);
	}

	virtual FAnimNode_Base* GetCustomRootNode() override { return &ToLocal; }
	virtual void GetCustomNodes(TArray<FAnimNode_Base*>& Nodes) override
	{
		// SnapshotNode has HasPreUpdate()==true and requires FAnimInstanceProxy::PreUpdate to populate TargetBoneNames.
		Nodes.Append({ &BaseEval, &BaseEval.SnapshotNode, &ToComponent, &SurfaceGround, &Procedural, &ToLocal });
	}

	virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override
	{
		const UChainWatcherAnimInstance* CW = Cast<UChainWatcherAnimInstance>(InAnimInstance);
		if (CW && CW->bHoldingSnapshot)
		{
			BaseEval.SnapshotNode.Snapshot = CW->HeldSnapshot;
		}
		FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);
		if (!CW) return;

		// Prepare project-standard bipedal terrain foot-grounding IK (auto-disabled on DS, Death, Controlled, Snapshot)
		const ACharacter* OwnerChar = CW->bHoldingSnapshot ? nullptr : Cast<ACharacter>(InAnimInstance->TryGetPawnOwner());
		SurfaceGround.Prepare(OwnerChar, DeltaSeconds);

		BaseEval.bHoldingSnapshot = CW->bHoldingSnapshot;
		Procedural.bHoldingSnapshot = CW->bHoldingSnapshot;
		if (CW->bHoldingSnapshot)
		{
			return;
		}

		if (CW->bHoldingClipTime)
		{
			BaseEval.FadeElapsed = BaseEval.FadeDuration;
		}
		else if (CW->TransitionSerial != BaseEval.SeenTransitionSerial)
		{
			BaseEval.SeenTransitionSerial = CW->TransitionSerial;
			BaseEval.FadeDuration = FMath::Clamp(CW->RequestedBlendSeconds, 0.f, 0.6f);
			BaseEval.FadeElapsed = 0.f;
		}

		BaseEval.CurState = CW->State;
		BaseEval.MoveAlpha = CW->MoveAlpha;
		BaseEval.ChaseAlpha = CW->ChaseAlpha;

		BaseEval.PrimaryEval.SetSequence(CW->PrimaryClip);
		BaseEval.PrimaryEval.SetExplicitTime(CW->PrimaryTime);
		BaseEval.IdleEval.SetSequence(CW->IdleClip);
		BaseEval.IdleEval.SetExplicitTime(CW->IdleTime);
		BaseEval.WalkEval.SetSequence(CW->WalkClip);
		BaseEval.WalkEval.SetExplicitTime(CW->WalkTime);
		BaseEval.ChaseEval.SetSequence(CW->ChaseClip);
		BaseEval.ChaseEval.SetExplicitTime(CW->ChaseTime);

		Procedural.CurState = CW->State;
		Procedural.bHasAnyLocomotionClip = (CW->IdleClip != nullptr || CW->WalkClip != nullptr || CW->ChaseClip != nullptr);
		Procedural.ChainPhysicsAlpha = CW->ChainPhysicsAlpha;
		Procedural.BreathClockSec = CW->BreathClockSec;
		Procedural.BreathAmp = CW->BreathAmp;
		Procedural.EyeGazeYawDeg = CW->EyeGazeYawDeg;
		Procedural.EyeGazePitchDeg = CW->EyeGazePitchDeg;
		Procedural.LaserChargeAlpha = CW->LaserChargeAlpha;
		Procedural.LaserFireAlpha = CW->LaserFireAlpha;
		Procedural.LaserPulseBeat = CW->LaserPulseBeat;
		Procedural.LaserShakeClock = CW->LaserShakeClock;
		Procedural.WristChainPitchDeg = CW->WristChainPitchDeg;
		Procedural.WristChainRollDeg  = CW->WristChainRollDeg;
		Procedural.bProceduralActive = CW->bProceduralActive;
		for (int32 I = 0; I < UChainWatcherAnimInstance::NumLanternChains; ++I)
		{
			Procedural.LanternPitchDeg[I]       = CW->LanternPitchDeg[I];
			Procedural.LanternRollDeg[I]        = CW->LanternRollDeg[I];
			Procedural.LanternTipLagPitchDeg[I] = CW->LanternTipLagPitchDeg[I];
			Procedural.LanternTipLagRollDeg[I]  = CW->LanternTipLagRollDeg[I];
			Procedural.LanternTwistDeg[I]       = CW->LanternTwistDeg[I];
		}
	}
};
} // namespace

UChainWatcherAnimInstance::UChainWatcherAnimInstance()
{
}

FAnimInstanceProxy* UChainWatcherAnimInstance::CreateAnimInstanceProxy()
{
	return new FChainWatcherAnimProxy(this);
}

void UChainWatcherAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy)
{
	delete InProxy;
}

void UChainWatcherAnimInstance::EnsureDefaultClipsLoaded()
{
	if (bDefaultClipsSearched) return;
	bDefaultClipsSearched = true;

	if (!IdleClip)  IdleClip  = TryLoadOptionalClip(ChainWatcherIdleAnimPath);
	if (!WalkClip)  WalkClip  = TryLoadOptionalClip(ChainWatcherWalkAnimPath);
	if (!ChaseClip) ChaseClip = TryLoadOptionalClip(ChainWatcherChaseAnimPath);
	if (!HitClip)   HitClip   = TryLoadOptionalClip(ChainWatcherHitAnimPath);
	if (!DeathClip) DeathClip = TryLoadOptionalClip(ChainWatcherDeathAnimPath);
	if (!AttackLanternWhipClip) AttackLanternWhipClip = TryLoadOptionalClip(ChainWatcherLanternWhipAnimPath);
	if (!AttackEyeBeamClip)     AttackEyeBeamClip     = TryLoadOptionalClip(ChainWatcherEyeBeamAnimPath);
	if (!AttackGroundSlamClip)  AttackGroundSlamClip  = TryLoadOptionalClip(ChainWatcherGroundSlamAnimPath);
}

UAnimSequence* UChainWatcherAnimInstance::ResolveClipForState(EChainWatcherAnimState InState) const
{
	switch (InState)
	{
	case EChainWatcherAnimState::Idle:         return IdleClip.Get();
	case EChainWatcherAnimState::Walk:         return WalkClip.Get();
	case EChainWatcherAnimState::Chase:        return ChaseClip.Get();
	case EChainWatcherAnimState::HitReact:     return HitClip.Get();
	case EChainWatcherAnimState::Stagger:      return HitClip.Get();
	case EChainWatcherAnimState::CustomAttack: return AttackLanternWhipClip.Get();
	case EChainWatcherAnimState::Death:        return DeathClip.Get();
	default:                                   return PrimaryClip.Get();
	}
}

void UChainWatcherAnimInstance::NativeInitializeAnimation()
{
	Super::NativeInitializeAnimation();
	EnsureDefaultClipsLoaded();
	PrimaryClip = IdleClip;
	bHasPrevKinematics = false;
}

void UChainWatcherAnimInstance::TransitionToState(
	EChainWatcherAnimState NewState,
	UAnimSequence* OverrideClip,
	float BlendSeconds,
	float StartTime)
{
	EnsureDefaultClipsLoaded();
	bHoldingSnapshot = false;
	bHoldingClipTime = false;
	bExternalCombatClock = (NewState == EChainWatcherAnimState::CustomAttack);
	State = NewState;
	PrimaryClip = OverrideClip ? OverrideClip : ResolveClipForState(NewState);
	PrimaryTime = FMath::Max(0.f, StartTime);
	RequestedBlendSeconds = FMath::Clamp(BlendSeconds, 0.f, 0.6f);
	++TransitionSerial;
}

void UChainWatcherAnimInstance::UpdateLocomotionMetrics(
	float EffectiveSpeed2D,
	float YawRateDegPerSec,
	bool bChaseIntent,
	float DeltaSeconds)
{
	CachedSpeed2D = FMath::Max(0.f, EffectiveSpeed2D);
	CachedYawRateDeg = YawRateDegPerSec;
	if (!IsChainWatcherLocomotionState(State) || bHoldingSnapshot || bHoldingClipTime) return;

	const float TargetMove = FMath::Clamp(EffectiveSpeed2D / 45.f, 0.f, 1.f);
	const float TargetChase = bChaseIntent
		? FMath::Clamp((EffectiveSpeed2D - 155.f) / 130.f, 0.f, 1.f)
		: 0.f;

	const float InterpRate = (DeltaSeconds > 0.f) ? 9.5f : 999.f;
	MoveAlpha  = (DeltaSeconds > 0.f) ? FMath::FInterpTo(MoveAlpha, TargetMove, DeltaSeconds, InterpRate) : TargetMove;
	ChaseAlpha = (DeltaSeconds > 0.f) ? FMath::FInterpTo(ChaseAlpha, TargetChase, DeltaSeconds, 8.0f) : TargetChase;

	if (TargetMove < 0.08f)
	{
		State = EChainWatcherAnimState::Idle;
	}
	else if (TargetChase > 0.45f)
	{
		State = EChainWatcherAnimState::Chase;
	}
	else
	{
		State = EChainWatcherAnimState::Walk;
	}
}

void UChainWatcherAnimInstance::SetGazeTargetWorld(bool bHasTarget, const FVector& WorldPoint)
{
	bHasGazeTarget = bHasTarget;
	GazeTargetWorld = WorldPoint;
}

void UChainWatcherAnimInstance::HoldClipAtTime(float Seconds)
{
	bHoldingSnapshot = false;
	bHoldingClipTime = true;
	PrimaryTime = FMath::Max(0.f, Seconds);
}

void UChainWatcherAnimInstance::SetCombatTime(float Seconds)
{
	if (bHoldingSnapshot || bHoldingClipTime) return;
	bExternalCombatClock = true;
	const float PrimLen = SafeCWClipLength(PrimaryClip, 2.2f);
	PrimaryTime = FMath::Clamp(Seconds, 0.f, FMath::Max(0.f, PrimLen - 0.005f));
}

void UChainWatcherAnimInstance::SetLaserShakeState(float InChargeAlpha, float InFireAlpha, float InPulseBeat, float InClockSec)
{
	LaserChargeAlpha = FMath::Clamp(InChargeAlpha, 0.f, 1.f);
	LaserFireAlpha   = FMath::Clamp(InFireAlpha, 0.f, 1.f);
	LaserPulseBeat   = FMath::Clamp(InPulseBeat, 0.f, 1.f);
	LaserShakeClock  = InClockSec;
}

void UChainWatcherAnimInstance::HoldSnapshot(const FPoseSnapshot& Pose)
{
	HeldSnapshot = Pose;
	bHoldingSnapshot = Pose.bIsValid;
	bHoldingClipTime = false;
	bProceduralActive = false;
}

void UChainWatcherAnimInstance::StepProceduralPhysics(float DeltaSeconds)
{
	const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.05f);
	if (Dt <= UE_SMALL_NUMBER) return;

	BreathClockSec += Dt;
	BreathAmp = (State == EChainWatcherAnimState::Stagger) ? 1.45f : (State == EChainWatcherAnimState::Chase ? 1.25f : 1.0f);

	const AActor* Owner = GetOwningActor();
	if (!Owner) return;

	const bool bBakedChainPhysicsClip =
		(State == EChainWatcherAnimState::CustomAttack)
		|| (State == EChainWatcherAnimState::HitReact)
		|| (State == EChainWatcherAnimState::Stagger);
	const float DesiredChainAlpha = bBakedChainPhysicsClip ? 0.f : 1.f;
	const float ChainBlendSpeed = (DesiredChainAlpha < ChainPhysicsAlpha) ? 14.f : 5.5f;
	ChainPhysicsAlpha = FMath::FInterpTo(ChainPhysicsAlpha, DesiredChainAlpha, Dt, ChainBlendSpeed);

	// 1) Measure real linear acceleration & turn rate in Owner local space for physically reactive chain sway
	const FVector CurVel = Owner->GetVelocity();
	const float CurYaw = Owner->GetActorRotation().Yaw;
	FVector LocalAccel = FVector::ZeroVector;
	float YawRate = CachedYawRateDeg;
	if (bHasPrevKinematics)
	{
		const FVector WorldAccel = (CurVel - PrevWorldVelocity) / Dt;
		LocalAccel = Owner->GetActorTransform().InverseTransformVectorNoScale(WorldAccel);
		const float MeasuredYawRate = FMath::FindDeltaAngleDegrees(PrevActorYawDeg, CurYaw) / Dt;
		if (FMath::Abs(YawRate) < 1.f) YawRate = MeasuredYawRate;
	}
	PrevWorldVelocity = CurVel;
	PrevActorYawDeg = CurYaw;
	bHasPrevKinematics = true;

	const float FwdAccel   = FMath::Clamp(LocalAccel.X, -900.f, 900.f);
	const float RightAccel = FMath::Clamp(LocalAccel.Y, -900.f, 900.f);
	const float TurnForce  = FMath::Clamp(YawRate, -260.f, 260.f);

	// Colossal 170 kg overdamped cast-iron wrecking-ball damping (V3.4: 2x heavier again -> true overdamped Zeta 1.04..1.18, slow Omega 1.45..2.10, ZERO bounce!)
	static constexpr float Omega[NumLanternChains] = { 2.10f, 2.00f, 2.05f, 1.75f, 1.65f, 1.45f };
	static constexpr float Zeta[NumLanternChains]  = { 1.15f, 1.12f, 1.18f, 1.08f, 1.10f, 1.04f };
	static constexpr float Gain[NumLanternChains]  = { 0.72f, 0.78f, 0.75f, 0.90f, 0.94f, 1.02f };

	for (int32 I = 0; I < NumLanternChains; ++I)
	{
		const float W = Omega[I];
		const float Z = Zeta[I];
		const float G = Gain[I];

		// Pure external gameplay acceleration / braking / cornering turn impulse layered heavily atop baked 480Hz overdamped sway
		const float TargetPitch = FMath::Clamp((-FwdAccel * 0.0065f) * G, -6.f, 8.f);
		const float TargetRoll  = FMath::Clamp((-RightAccel * 0.0055f + TurnForce * 0.017f) * G, -3.f, 8.f);
		const float TargetTwist = FMath::Clamp((TurnForce * 0.016f) * G, -6.f, 6.f);

		const float AccP = W * W * (TargetPitch - LanternPitchDeg[I]) - 2.f * Z * W * LanternPitchVel[I];
		LanternPitchVel[I] += AccP * Dt;
		LanternPitchDeg[I] = FMath::Clamp(LanternPitchDeg[I] + LanternPitchVel[I] * Dt, -7.f, 9.f);

		const float AccR = W * W * (TargetRoll - LanternRollDeg[I]) - 2.f * Z * W * LanternRollVel[I];
		LanternRollVel[I] += AccR * Dt;
		LanternRollDeg[I] = FMath::Clamp(LanternRollDeg[I] + LanternRollVel[I] * Dt, -3.f, 9.f);

		const float AccT = (W * 0.60f) * (W * 0.60f) * (TargetTwist - LanternTwistDeg[I]) - 2.f * 1.05f * (W * 0.60f) * LanternTwistVel[I];
		LanternTwistVel[I] += AccT * Dt;
		LanternTwistDeg[I] = FMath::Clamp(LanternTwistDeg[I] + LanternTwistVel[I] * Dt, -7.f, 7.f);

		LanternTipLagPitchDeg[I] = FMath::FInterpTo(LanternTipLagPitchDeg[I], FMath::Clamp(-LanternPitchVel[I] * 0.05f, -4.f, 4.f), Dt, 4.0f);
		LanternTipLagRollDeg[I]  = FMath::FInterpTo(LanternTipLagRollDeg[I],  FMath::Clamp(-LanternRollVel[I]  * 0.04f, -3.f, 4.f), Dt, 4.0f);
	}

	// 2) Left Wrist Broken Chain (matching overdamped heavy wrought-iron weight!)
	{
		const float W = 2.5f;
		const float Z = 1.05f;
		const float TargetP = FMath::Clamp(-FwdAccel * 0.008f, -8.f, 8.f);
		const float TargetR = FMath::Clamp(-RightAccel * 0.007f - TurnForce * 0.018f, -8.f, 8.f);
		WristPitchVel += (W * W * (TargetP - WristChainPitchDeg) - 2.f * Z * W * WristPitchVel) * Dt;
		WristChainPitchDeg = FMath::Clamp(WristChainPitchDeg + WristPitchVel * Dt, -9.f, 9.f);
		WristRollVel += (W * W * (TargetR - WristChainRollDeg) - 2.f * Z * W * WristRollVel) * Dt;
		WristChainRollDeg = FMath::Clamp(WristChainRollDeg + WristRollVel * Dt, -8.f, 8.f);
	}

	// 3) Predatory Giant Eyeball Gaze Tracking (eyeball_core)
	float DesiredEyeYaw = FMath::Sin(BreathClockSec * 0.65f) * 5.5f + FMath::Sin(BreathClockSec * 2.1f) * 1.8f;
	float DesiredEyePitch = FMath::Cos(BreathClockSec * 0.48f) * 2.8f;
	if (bHasGazeTarget)
	{
		const FVector EyeWorld = Owner->GetActorLocation() + FVector(0.f, 0.f, 115.f);
		const FVector LocalDir = Owner->GetActorTransform().InverseTransformVectorNoScale((GazeTargetWorld - EyeWorld).GetSafeNormal());
		const float RawYaw   = FMath::RadiansToDegrees(FMath::Atan2(LocalDir.Y, FMath::Max(0.15f, float(LocalDir.X))));
		const float RawPitch = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(float(LocalDir.Z), -0.95f, 0.95f)));
		DesiredEyeYaw   = FMath::Clamp(RawYaw, -18.f, 18.f);
		DesiredEyePitch = FMath::Clamp(RawPitch, -12.f, 12.f);
	}
	EyeGazeYawDeg   = FMath::FInterpTo(EyeGazeYawDeg,   DesiredEyeYaw,   Dt, 7.5f);
	EyeGazePitchDeg = FMath::FInterpTo(EyeGazePitchDeg, DesiredEyePitch, Dt, 7.5f);
}

void UChainWatcherAnimInstance::NativeUpdateAnimation(float DeltaSeconds)
{
	Super::NativeUpdateAnimation(DeltaSeconds);
	EnsureDefaultClipsLoaded();

	if (const UWorld* World = GetWorld())
	{
		if (World->GetNetMode() == NM_DedicatedServer)
		{
			bProceduralActive = false;
			return;
		}
	}

	if (bHoldingSnapshot)
	{
		bProceduralActive = false;
		return;
	}

	if (bControlFrozen)
	{
		bProceduralActive = false;
		return;
	}

	bProceduralActive = (State != EChainWatcherAnimState::Death);

	// Advance locomotion & one-shot playback clocks cleanly
	if (!bHoldingClipTime && DeltaSeconds > 0.f)
	{
		const float IdleLen  = SafeCWClipLength(IdleClip, 4.0f);
		const float WalkLen  = SafeCWClipLength(WalkClip, 4.0f);
		const float ChaseLen = SafeCWClipLength(ChaseClip, 3.2f);

		IdleTime = FMath::Fmod(IdleTime + DeltaSeconds, IdleLen);

		const float WalkRate  = FMath::Clamp(CachedSpeed2D / RefWalkSpeedCms,  0.55f, 1.65f);
		const float ChaseRate = FMath::Clamp(CachedSpeed2D / RefChaseSpeedCms, 0.65f, 1.55f);
		WalkTime  = FMath::Fmod(WalkTime  + DeltaSeconds * WalkRate,  WalkLen);
		ChaseTime = FMath::Fmod(ChaseTime + DeltaSeconds * ChaseRate, ChaseLen);

		if (!IsChainWatcherLocomotionState(State) && !bExternalCombatClock)
		{
			const float PrimLen = SafeCWClipLength(PrimaryClip, 1.5f);
			if (State == EChainWatcherAnimState::Stagger)
			{
				PrimaryTime = FMath::Fmod(PrimaryTime + DeltaSeconds, PrimLen);
			}
			else
			{
				PrimaryTime = FMath::Min(PrimaryTime + DeltaSeconds, FMath::Max(0.f, PrimLen - 0.005f));
			}
		}
	}

	if (bProceduralActive)
	{
		StepProceduralPhysics(DeltaSeconds);
	}
}
