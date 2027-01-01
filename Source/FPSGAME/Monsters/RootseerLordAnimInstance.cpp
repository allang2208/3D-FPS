#include "RootseerLordAnimInstance.h"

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
#include "Materials/MaterialInstanceDynamic.h"

namespace
{
constexpr TCHAR RootseerIdlePath[]        = TEXT("/Game/Monsters/RootseerLord/Animations/A_RootseerLord_Idle.A_RootseerLord_Idle");
constexpr TCHAR RootseerDriftWalkPath[]   = TEXT("/Game/Monsters/RootseerLord/Animations/A_RootseerLord_DriftWalk.A_RootseerLord_DriftWalk");
constexpr TCHAR RootseerDriftChasePath[]  = TEXT("/Game/Monsters/RootseerLord/Animations/A_RootseerLord_DriftChase.A_RootseerLord_DriftChase");
constexpr TCHAR RootseerAlertAwakenPath[] = TEXT("/Game/Monsters/RootseerLord/Animations/A_RootseerLord_AlertAwaken.A_RootseerLord_AlertAwaken");
constexpr TCHAR RootseerHitReactPath[]    = TEXT("/Game/Monsters/RootseerLord/Animations/A_RootseerLord_HitReact.A_RootseerLord_HitReact");
constexpr TCHAR RootseerStunLoopPath[]    = TEXT("/Game/Monsters/RootseerLord/Animations/A_RootseerLord_StunLoop.A_RootseerLord_StunLoop");
constexpr TCHAR RootseerDeathPath[]       = TEXT("/Game/Monsters/RootseerLord/Animations/A_RootseerLord_Death.A_RootseerLord_Death");

bool IsRootseerLocomotionState(ERootseerLordAnimState S)
{
	return S == ERootseerLordAnimState::Idle
		|| S == ERootseerLordAnimState::DriftWalk
		|| S == ERootseerLordAnimState::DriftChase;
}

float SafeClipLength(const UAnimSequence* Seq, float Fallback = 1.0f)
{
	return (Seq && Seq->GetPlayLength() > 0.05f) ? Seq->GetPlayLength() : Fallback;
}

struct FRootseerLordEvalNode : FAnimNode_Base
{
	FAnimNode_SequenceEvaluator_Standalone PrimaryEval;
	FAnimNode_SequenceEvaluator_Standalone IdleEval;
	FAnimNode_SequenceEvaluator_Standalone WalkEval;
	FAnimNode_SequenceEvaluator_Standalone ChaseEval;
	FAnimNode_TransitionPoseEvaluator HistoryPoses[2];

	TArray<FPerBoneBlendWeight> BlendWeightsA;
	TArray<FPerBoneBlendWeight> BlendWeightsB;
	TArray<FPerBoneBlendWeight> FadeWeights;

	FCompactPoseBoneIndex BodyHoverIdx{ INDEX_NONE };
	FCompactPoseBoneIndex TrunkMidIdx{ INDEX_NONE };
	FCompactPoseBoneIndex TrunkUpperIdx{ INDEX_NONE };
	FCompactPoseBoneIndex BrowHoodIdx{ INDEX_NONE };
	FCompactPoseBoneIndex EyeSocketIdx{ INDEX_NONE };
	FCompactPoseBoneIndex EyeBallIdx{ INDEX_NONE };
	FCompactPoseBoneIndex BranchBaseIdx[5];
	FCompactPoseBoneIndex BranchTipIdx[5];
	FCompactPoseBoneIndex RootChainBaseIdx[6];
	FCompactPoseBoneIndex RootChainTipIdx[6];

	int32 LastHistorySlot = 0;
	int32 CachedBoneCount = 0;
	bool bHasHistory = false;
	uint32 SeenTransitionSerial = 0;
	float FadeDuration = 0.f;
	float FadeElapsed = 0.f;
	float PendingFadeSeconds = 0.f;

	ERootseerLordAnimState CurState = ERootseerLordAnimState::Idle;
	float MoveAlpha = 0.f;
	float ChaseAlpha = 0.f;
	float BankRollDeg = 0.f;
	float EyeGazeYawDeg = 0.f;
	float EyeGazePitchDeg = 0.f;
	float LaserChargeAlpha = 0.f;
	float LaserFireAlpha = 0.f;
	float LaserPulseBeat = 0.f;
	float LaserShakeClock = 0.f;
	float SporeShakeAlpha = 0.f;
	float SporeBurstPulse = 0.f;
	float SporeShakeClock = 0.f;
	float SummonCastAlpha = 0.f;
	float SummonCastClock = 0.f;
	float RootedTreeAlpha = 0.f;
	float RootedUpperYawDeg = 0.f;
	float RootedSapRegenAlpha = 0.f;
	float RootedTreeClock = 0.f;
	float RootedTurnDrive = 0.f;
	float RootedCastPhase = 0.f;
	bool bReferenceRootMotion = false;
	bool bProceduralActive = true;

	FRootseerLordEvalNode()
	{
		for (auto* Eval : { &PrimaryEval, &IdleEval, &WalkEval, &ChaseEval })
		{
			Eval->SetShouldLoop(false);
			Eval->SetTeleportToExplicitTime(true);
		}
		for (auto& H : HistoryPoses)
		{
			H.DataSource = EEvaluatorDataSource::EDS_SourcePose;
			H.EvaluatorMode = EEvaluatorMode::EM_Standard;
		}
		for (auto& Idx : BranchBaseIdx)
		{
			Idx = FCompactPoseBoneIndex(INDEX_NONE);
		}
		for (auto& Idx : BranchTipIdx)
		{
			Idx = FCompactPoseBoneIndex(INDEX_NONE);
		}
		for (auto& Idx : RootChainBaseIdx)
		{
			Idx = FCompactPoseBoneIndex(INDEX_NONE);
		}
		for (auto& Idx : RootChainTipIdx)
		{
			Idx = FCompactPoseBoneIndex(INDEX_NONE);
		}
	}

	virtual void Initialize_AnyThread(const FAnimationInitializeContext& Context) override
	{
		FAnimNode_Base::Initialize_AnyThread(Context);
		PrimaryEval.Initialize_AnyThread(Context);
		IdleEval.Initialize_AnyThread(Context);
		WalkEval.Initialize_AnyThread(Context);
		ChaseEval.Initialize_AnyThread(Context);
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
		for (auto& H : HistoryPoses)
		{
			H.CacheBones_AnyThread(Context);
		}

		const FBoneContainer& Bones = Context.AnimInstanceProxy->GetRequiredBones();
		auto ResolveBone = [&](const TCHAR* Name) -> FCompactPoseBoneIndex
		{
			return Bones.GetCompactPoseIndexFromSkeletonIndex(Bones.GetPoseBoneIndexForBoneName(FName(Name)));
		};
		BodyHoverIdx  = ResolveBone(TEXT("body_hover"));
		TrunkMidIdx   = ResolveBone(TEXT("trunk_mid"));
		TrunkUpperIdx = ResolveBone(TEXT("trunk_upper"));
		BrowHoodIdx   = ResolveBone(TEXT("brow_hood"));
		EyeSocketIdx  = ResolveBone(TEXT("eye_socket"));
		EyeBallIdx    = ResolveBone(TEXT("eye_ball"));

		static const TCHAR* BranchBaseNames[5] = {
			TEXT("branch_l_outer_01"), TEXT("branch_l_upper_01"), TEXT("branch_center_01"),
			TEXT("branch_r_upper_01"), TEXT("branch_r_outer_01")
		};
		static const TCHAR* BranchTipNames[5] = {
			TEXT("branch_l_outer_02"), TEXT("branch_l_upper_02"), TEXT("branch_center_02"),
			TEXT("branch_r_upper_02"), TEXT("branch_r_outer_02")
		};
		for (int32 i = 0; i < 5; ++i)
		{
			BranchBaseIdx[i] = ResolveBone(BranchBaseNames[i]);
			BranchTipIdx[i]  = ResolveBone(BranchTipNames[i]);
		}

		static const TCHAR* RootBaseNames[6] = {
			TEXT("root_front_l_01"), TEXT("root_side_l_01"), TEXT("root_back_l_01"),
			TEXT("root_front_r_01"), TEXT("root_side_r_01"), TEXT("root_back_r_01")
		};
		static const TCHAR* RootTipNames[6] = {
			TEXT("root_front_l_02"), TEXT("root_side_l_02"), TEXT("root_back_l_02"),
			TEXT("root_front_r_02"), TEXT("root_side_r_02"), TEXT("root_back_r_02")
		};
		for (int32 i = 0; i < 6; ++i)
		{
			RootChainBaseIdx[i] = ResolveBone(RootBaseNames[i]);
			RootChainTipIdx[i]  = ResolveBone(RootTipNames[i]);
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

	// Solve in the parent space of body_hover. In the saved V10 skeleton
	// negative Y in this frame is world up. The six hanging chains keep
	// their original authored tuck, including its shape at full growth.
	void ApplyWaistSupport(FPoseContext& Output, float Plant, const FVector& Descent)
	{
		if (!Output.Pose.IsValidIndex(BodyHoverIdx) || !Output.Pose.IsValidIndex(TrunkMidIdx)) return;
		FTransform& Hover = Output.Pose[BodyHoverIdx];
		FTransform& Mid = Output.Pose[TrunkMidIdx];
		const FTransform& RestH = Output.Pose.GetRefPose(BodyHoverIdx);
		const FTransform& RestM = Output.Pose.GetRefPose(TrunkMidIdx);
		const FQuat Base = RestH.GetRotation() * RestM.GetRotation();
		const FQuat Raw = (Hover.GetRotation() * Mid.GetRotation() * Base.Inverse()).GetNormalized();
		const FVector Up(0, -1, 0);
		const FQuat Heading(Up, FMath::DegreesToRadians(RootedUpperYawDeg));

		// Extract swing before aim. A turn is rigid; the planted trunk never
		// attempts to wind a full turn into the root material or the skin.
		FQuat Swing, Twist;
		Raw.ToSwingTwist(Up, Swing, Twist);
		if (Swing.W < 0.) Swing = -Swing;
		const double Bend = Swing.GetAngle();
		// Soft knee preserves breathing and small reactions. Large hit and stun
		// motion continues through the upper trunk, brow and branch chains.
		const double Knee = FMath::DegreesToRadians(2.0);
		const double Span = FMath::DegreesToRadians(3.0);
		const double Supported = Bend <= Knee ? Bend : Knee + Span * FMath::Tanh((Bend-Knee)/Span);
		const FQuat Lean = Bend > 1.e-6 ? FQuat::Slerp(FQuat::Identity, Swing, Supported/Bend) : FQuat::Identity;
		const FQuat Local = FQuat::Slerp(Raw, Lean, Plant).GetNormalized();
		const FQuat Remaining = (Base.Inverse() * Local.Inverse() * Raw * Base).GetNormalized();

		// Lock the actual joint, not the floating control at eye height.
		Hover.BlendWith(RestH, Plant);
		Hover.AddToTranslation(Plant * Descent);
		Mid.SetTranslation(FMath::Lerp(Mid.GetTranslation(), RestM.GetTranslation(), Plant));
		Mid.SetRotation((Hover.GetRotation().Inverse() * Heading * Local * Base).GetNormalized());

		if (TrunkUpperIdx.IsValid() && Output.Pose.IsValidIndex(TrunkUpperIdx))
		{
			FTransform& Upper = Output.Pose[TrunkUpperIdx];
			const double Carry = CurState == ERootseerLordAnimState::Death ? .26 : .68;
			const float Cast = FMath::Sin(2.f * PI * RootedCastPhase);
			const FQuat CastBow(FVector(1,0,0), FMath::DegreesToRadians(5.f * Cast * Plant));
			const FQuat Delay(FVector(0,1,0), FMath::DegreesToRadians(2.8f * RootedTurnDrive * Plant));
			Upper.SetRotation((FQuat::Slerp(FQuat::Identity, Remaining, Carry)
				* CastBow * Delay * Upper.GetRotation()).GetNormalized());
			for (const auto Bone : BranchTipIdx)
			{
				if (!Bone.IsValid() || !Output.Pose.IsValidIndex(Bone)) continue;
				FTransform& Tip = Output.Pose[Bone];
				Tip.SetRotation((Tip.GetRotation() * Delay).GetNormalized());
			}
		}
	}

	virtual void Evaluate_AnyThread(FPoseContext& Output) override
	{
		if (IsRootseerLocomotionState(CurState))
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
					if (ChaseAlpha > 0.01f && ChaseEval.GetSequence())
					{
						FPoseContext ChasePose(Output);
						ChaseEval.Evaluate_AnyThread(ChasePose);
						BlendTwoPoses(MovePose, ChasePose, ChaseAlpha, BlendWeightsB);
					}
				}
				else
				{
					ChaseEval.Evaluate_AnyThread(MovePose);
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

		// LOD-safe mesh-space crossfade across state transitions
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
			BlendTwoPoses(Output, PrevPose, OldWeight, FadeWeights);
		}

		HistoryPoses[LastHistorySlot].CachePose(Output);
		bHasHistory = true;

		// Phase 2 Rooted Tree Form Articulation (V9 True Top-Down Growth & Seamless Waist Integration):
		// Kept active even in Death state (without living tremor shudder) so dying in Phase 2 NEVER snaps +56 cm upward
		// into mid-air or twists back to RootedBaseYaw during the 20s corpse animation!
		const float RawAlpha = FMath::Clamp(RootedTreeAlpha, 0.f, 1.f);
		const float RCurve = FMath::SmoothStep(0.f, 1.f, RawAlpha);
		const float Plant = bReferenceRootMotion ? 0.f : FMath::SmoothStep(.015f, .16f, RawAlpha);
		FVector Descent = FVector::ZeroVector;
		if (RCurve > 0.005f)
		{
			// Complete main descent slightly ahead of final outer rootlet creep so roots erupt from waist -> pierce floor -> spread!
			const float DropCurve = bReferenceRootMotion ? FMath::SmoothStep(0.f, .58f, RawAlpha)
				: URootseerLordAnimInstance::RootTouchdown(RawAlpha);
			const float LandingSettle = bProceduralActive
				? FMath::Sin(FMath::Clamp((RawAlpha - 0.42f) / 0.36f, 0.f, 1.f) * PI) * 2.8f
				: 0.f;
			const float RootingTremorEnv = bProceduralActive ? FMath::Sin(FMath::Clamp(RawAlpha, 0.f, 1.f) * PI) : 0.f;
			if (BodyHoverIdx.IsValid() && Output.Pose.IsValidIndex(BodyHoverIdx))
			{
				// Verified root-parent bone space: +Y moves DOWN toward ground (-Z world)!
				const float GroundDrop = 56.0f * DropCurve + LandingSettle;
				const float ShudderX = FMath::Sin(RootedTreeClock * 29.0f) * 1.4f * RootingTremorEnv;
				const float ShudderZ = FMath::Cos(RootedTreeClock * 23.0f) * 1.1f * RootingTremorEnv;
				FTransform& HovTf = Output.Pose[BodyHoverIdx];
				Descent = FVector(ShudderX, GroundDrop, ShudderZ);
				HovTf.AddToTranslation(Descent);
			}

			// Leave the V10 rest shape, attachment points and original growth curve intact.
			// Fade out the floating roots' secondary whip once the static fan takes the load.
			static const float RootTuckPitch[6] = {  12.f,   2.f, -12.f,  12.f,   2.f, -12.f };
			static const float RootTuckRoll[6]  = {  10.f,  14.f,  10.f, -10.f, -14.f, -10.f };
			const float TuckRadial = FMath::Lerp(1.0f, 0.44f, RCurve);
			const float TuckLenY   = FMath::Lerp(1.0f, 0.72f, RCurve);
			for (int32 i = 0; i < 6; ++i)
			{
				if (RootChainBaseIdx[i].IsValid() && Output.Pose.IsValidIndex(RootChainBaseIdx[i]))
				{
					FTransform& Rb = Output.Pose[RootChainBaseIdx[i]];
					if (Plant > 0.f) Rb.BlendWith(Output.Pose.GetRefPose(RootChainBaseIdx[i]), Plant);
					const FQuat TuckQ = (
						FQuat(FVector(1.f, 0.f, 0.f), FMath::DegreesToRadians(RootTuckPitch[i] * RCurve)) *
						FQuat(FVector(0.f, 0.f, 1.f), FMath::DegreesToRadians(RootTuckRoll[i] * RCurve))
					).GetNormalized();
					Rb.SetRotation((Rb.GetRotation() * TuckQ).GetNormalized());
					Rb.SetScale3D(Rb.GetScale3D() * FVector(TuckRadial, TuckLenY, TuckRadial));
				}
				if (RootChainTipIdx[i].IsValid() && Output.Pose.IsValidIndex(RootChainTipIdx[i]))
				{
					FTransform& Rt = Output.Pose[RootChainTipIdx[i]];
					if (Plant > 0.f) Rt.BlendWith(Output.Pose.GetRefPose(RootChainTipIdx[i]), Plant);
					Rt.SetScale3D(Rt.GetScale3D() * FVector(TuckRadial, TuckLenY, TuckRadial));
				}
			}

#if WITH_EDITOR
			if (bReferenceRootMotion && TrunkMidIdx.IsValid() && Output.Pose.IsValidIndex(TrunkMidIdx))
			{
				const float OriginalAngle = FMath::UnwindDegrees(RootedUpperYawDeg) * RCurve;
				if (FMath::Abs(OriginalAngle) > .05f)
				{
					FTransform& M = Output.Pose[TrunkMidIdx];
					M.SetRotation((M.GetRotation() * FQuat(FVector(0,1,0), -FMath::DegreesToRadians(OriginalAngle))).GetNormalized());
				}
			}
#endif
		}

		// Procedural living overlays: lateral drift bank + Magic Eye gaze + skills!
		if (bProceduralActive)
		{
			const float RootedAnchorDamp = 1.f - 0.92f * RCurve;

			if (RCurve < 0.5f && FMath::Abs(BankRollDeg) > 0.05f && BodyHoverIdx.IsValid() && Output.Pose.IsValidIndex(BodyHoverIdx))
			{
				// body_hover bone points +Z (local Y = +Z, local Z = forward/back, local X = right)
				const FQuat BankQ(FVector(0.f, 0.f, 1.f), FMath::DegreesToRadians(BankRollDeg));
				FTransform& HoverTf = Output.Pose[BodyHoverIdx];
				HoverTf.SetRotation((HoverTf.GetRotation() * BankQ).GetNormalized());

				// Subtle opposing lateral inertia swing on lower hanging roots during drift turns.
				// Note: root_*_01 local Z points -Y in UE component space (opposite body_hover's +Y forward),
				// so +BankRollDeg around root local Z creates true opposing world roll lag!
				const FQuat RootLagQ(FVector(0.f, 0.f, 1.f), FMath::DegreesToRadians(BankRollDeg * 0.65f));
				for (int32 i = 0; i < 6; ++i)
				{
					if (RootChainBaseIdx[i].IsValid() && Output.Pose.IsValidIndex(RootChainBaseIdx[i]))
					{
						FTransform& Rt = Output.Pose[RootChainBaseIdx[i]];
						Rt.SetRotation((Rt.GetRotation() * RootLagQ).GetNormalized());
					}
				}
			}

			if ((FMath::Abs(EyeGazeYawDeg) > 0.05f || FMath::Abs(EyeGazePitchDeg) > 0.05f)
				&& EyeBallIdx.IsValid() && Output.Pose.IsValidIndex(EyeBallIdx))
			{
				// Verified via UE ref-pose bone basis: eye_ball local X=(-1,0,0), Y=(0,-1,0) [back], Z=(0,0,1) [up].
				// Forward gaze is -local_Y: +Z rotates -local_Y toward +local_X (Actor +Y Right = +Yaw),
				// while -X rotates -local_Y toward +local_Z (Actor +Z Up = +Pitch)!
				const FQuat GazeQ = (
					FQuat(FVector(0.f, 0.f, 1.f), FMath::DegreesToRadians(EyeGazeYawDeg)) *
					FQuat(FVector(1.f, 0.f, 0.f), FMath::DegreesToRadians(-EyeGazePitchDeg))
				).GetNormalized();
				FTransform& EyeTf = Output.Pose[EyeBallIdx];
				EyeTf.SetRotation((EyeTf.GetRotation() * GazeQ).GetNormalized());
			}

			// Procedural Laser Charge Brace & 3.0s Continuous Recoil Structural Tremor (organic multi-harmonic shake!)
			const float Chg = FMath::Clamp(LaserChargeAlpha, 0.f, 1.f);
			const float Fir = FMath::Clamp(LaserFireAlpha, 0.f, 1.f);
			if (Chg > 0.005f || Fir > 0.005f)
			{
				const float T = LaserShakeClock;
				const float Beat = FMath::Clamp(LaserPulseBeat, 0.f, 1.f);
				const float ChgSq = Chg * Chg;

				// Multi-frequency incommensurate oscillators for visceral living-timber shudder (zero robotic sine look)
				const float VibA = FMath::Sin(T * 43.0f) * 0.55f + FMath::Sin(T * 71.3f + 1.1f) * 0.45f;
				const float VibB = FMath::Cos(T * 37.7f + 0.6f) * 0.52f + FMath::Sin(T * 63.1f + 2.3f) * 0.48f;
				const float VibC = FMath::Sin(T * 29.4f + 1.9f) * 0.50f + FMath::Cos(T * 54.8f + 0.4f) * 0.50f;

				auto ApplyLocalRot = [&](FCompactPoseBoneIndex Idx, float PitchDeg, float YawDeg, float RollDeg)
				{
					if (!Idx.IsValid() || !Output.Pose.IsValidIndex(Idx)) return;
					const FQuat Q = (
						FQuat(FVector(1.f, 0.f, 0.f), FMath::DegreesToRadians(PitchDeg)) *
						FQuat(FVector(0.f, 1.f, 0.f), FMath::DegreesToRadians(YawDeg)) *
						FQuat(FVector(0.f, 0.f, 1.f), FMath::DegreesToRadians(RollDeg))
					).GetNormalized();
					FTransform& Tf = Output.Pose[Idx];
					Tf.SetRotation((Tf.GetRotation() * Q).GetNormalized());
				};

				// 1) Master floating hull (`body_hover` in `root` parent bone space, verified by UE D3D12 bone audit:
				//    -Y = World Up (+Z), -Z = Actor Backward (-X), X = Lateral):
				//    Charge lifts +16 cm upward with building pressure tremor; Fire recoils -14.5 cm backward + 0.25s kicks!
				//    (Damped by RootedAnchorDamp when rooted in Phase 2 so buried lower roots stay anchored in the ground!)
				if (BodyHoverIdx.IsValid() && Output.Pose.IsValidIndex(BodyHoverIdx))
				{
					const float LiftUp   = (Chg * 16.0f + Fir * (7.5f + 2.6f * VibB)) * RootedAnchorDamp;
					const float RecoilBk = (Fir * (14.5f + 5.8f * Beat + 2.4f * VibA) + ChgSq * 3.5f) * RootedAnchorDamp;
					const float LatJit   = (ChgSq * 1.35f + Fir * (2.65f + 1.35f * Beat)) * VibC * RootedAnchorDamp;
					FTransform& HovTf = Output.Pose[BodyHoverIdx];
					HovTf.SetTranslation(HovTf.GetTranslation() + FVector(LatJit, -LiftUp, -RecoilBk));

					const float PitchDeg = (-(Chg * 3.2f + Fir * (5.2f + 2.4f * Beat)) + (ChgSq * 1.4f + Fir * (2.8f + 1.4f * Beat)) * VibA) * RootedAnchorDamp;
					const float YawDeg   = ((ChgSq * 1.2f + Fir * (2.2f + 1.1f * Beat)) * VibC) * RootedAnchorDamp;
					const float RollDeg  = ((ChgSq * 1.6f + Fir * (3.1f + 1.5f * Beat)) * VibB) * RootedAnchorDamp;
					ApplyLocalRot(BodyHoverIdx, PitchDeg, YawDeg, RollDeg);
				}

				// 2) Heavy gnarled trunk (`trunk_mid` & `trunk_upper`) straining backward against continuous beam thrust!
				ApplyLocalRot(TrunkMidIdx,
					-(Chg * 3.4f + Fir * (6.2f + 2.5f * Beat)) + (ChgSq * 1.2f + Fir * 2.4f) * VibB,
					(ChgSq * 1.1f + Fir * 2.1f) * VibA,
					(ChgSq * 1.0f + Fir * 2.3f) * VibC);
				ApplyLocalRot(TrunkUpperIdx,
					-(Chg * 4.5f + Fir * (5.4f + 2.8f * Beat)) - (ChgSq * 1.4f + Fir * 2.6f) * VibA,
					-(ChgSq * 1.3f + Fir * 2.4f) * VibC,
					-(ChgSq * 1.2f + Fir * 2.2f) * VibB);

				// 3) Brow hood opens wide exposing the blazing eye, vibrating intensely
				ApplyLocalRot(BrowHoodIdx,
					(Chg * 8.5f + Fir * (11.0f + 2.5f * Beat)) + (ChgSq * 1.5f + Fir * 2.4f) * VibA,
					0.f,
					(ChgSq * 1.0f + Fir * 1.8f) * VibB);

				// 4) Eye socket absorbs laser pulse kickback (-2.5 cm recoil + micro-tremor)
				if (EyeSocketIdx.IsValid() && Output.Pose.IsValidIndex(EyeSocketIdx))
				{
					FTransform& SockTf = Output.Pose[EyeSocketIdx];
					const float EyeKick = Fir * (2.6f * Beat + 0.85f * VibA);
					SockTf.SetTranslation(SockTf.GetTranslation() + FVector(0.f, EyeKick, 0.f));
					ApplyLocalRot(EyeSocketIdx,
						(ChgSq * 0.9f + Fir * 1.5f) * VibB,
						0.f,
						(ChgSq * 0.9f + Fir * 1.5f) * VibC);
				}

				// 5) All 5 Crown Antler Branch Chains: flare & vibrate out-of-phase as purple energy drains out,
				//    then whip backward with resonant multi-frequency shudder throughout the 3s laser!
				static const float BranchSide[5] = { -1.f, -0.55f, 0.f, 0.55f, 1.f };
				for (int32 i = 0; i < 5; ++i)
				{
					const float Ph = float(i) * 1.618034f * 3.2f;
					const float bVib1 = FMath::Sin(T * (38.f + float(i) * 5.7f) + Ph);
					const float bVib2 = FMath::Cos(T * (57.f + float(i) * 7.1f) + Ph * 1.4f);
					const float Flare = BranchSide[i] * (Chg * 7.5f + Fir * 9.5f);
					const float SweepBack = -(Chg * 3.5f + Fir * (9.0f + 3.2f * Beat));
					const float BaseAmp = ChgSq * 3.2f + Fir * (4.8f + 2.6f * Beat);
					const float TipAmp  = ChgSq * 4.8f + Fir * (6.8f + 3.5f * Beat);
					ApplyLocalRot(BranchBaseIdx[i], SweepBack * 0.55f + BaseAmp * bVib1, 0.f, Flare * 0.55f + BaseAmp * 0.65f * bVib2);
					ApplyLocalRot(BranchTipIdx[i],  SweepBack * 0.45f + TipAmp * bVib2,  0.f, Flare * 0.45f + TipAmp * 0.70f * bVib1);
				}

				// 6) All 6 Hanging Root Curtains: splayed outward during charge updraft & whipped backward during laser recoil!
				if (RootedAnchorDamp > 0.15f)
				{
					for (int32 i = 0; i < 6; ++i)
					{
						const float Ph = float(i) * 2.13f;
						const float rVib = FMath::Sin(T * (31.f + float(i) * 4.3f) + Ph) * 0.6f
						                 + FMath::Cos(T * (49.f + float(i) * 6.1f) + Ph) * 0.4f;
						const float Trail = (Fir * (9.5f + 3.0f * Beat) + Chg * 3.0f) * RootedAnchorDamp;
						const float Amp = (ChgSq * 3.6f + Fir * (5.2f + 2.4f * Beat)) * RootedAnchorDamp;
						ApplyLocalRot(RootChainBaseIdx[i], Trail + Amp * rVib, 0.f, Amp * 0.65f * FMath::Cos(T * 27.f + Ph));
					}
				}
			}

			// Procedural Skill 2 Vigorous Left-Right Canopy Shaking (「左右抖动释放紫色孢子尘」)
			const float SpShk = FMath::Clamp(SporeShakeAlpha, 0.f, 1.f);
			const float SpBur = FMath::Clamp(SporeBurstPulse, 0.f, 1.f);
			if (SpShk > 0.005f || SpBur > 0.005f)
			{
				const float ST = SporeShakeClock;
				// Multi-harmonic ~2.55 Hz vigorous left-right sway + 7.6 Hz woody rattle ripple
				const float SwayMain  = FMath::Sin(ST * 16.0f);
				const float SwayLag   = FMath::Sin(ST * 16.0f - 0.85f);
				const float SwayQuick = FMath::Sin(ST * 48.0f + 0.7f) * 0.55f + FMath::Cos(ST * 31.4f + 1.3f) * 0.45f;
				const float Heave     = FMath::Abs(SwayMain);

				auto ApplySporeRot = [&](FCompactPoseBoneIndex Idx, float PitchDeg, float YawDeg, float RollDeg)
				{
					if (!Idx.IsValid() || !Output.Pose.IsValidIndex(Idx)) return;
					const FQuat Q = (
						FQuat(FVector(1.f, 0.f, 0.f), FMath::DegreesToRadians(PitchDeg)) *
						FQuat(FVector(0.f, 1.f, 0.f), FMath::DegreesToRadians(YawDeg)) *
						FQuat(FVector(0.f, 0.f, 1.f), FMath::DegreesToRadians(RollDeg))
					).GetNormalized();
					FTransform& Tf = Output.Pose[Idx];
					Tf.SetRotation((Tf.GetRotation() * Q).GetNormalized());
				};

				// 1) Master hull (`body_hover` in `root` parent bone space: X = Lateral Left/Right, -Y = World Up, -Z = Back):
				//    Pronounced +-24 cm left-right lateral sway + +-14.5 deg lateral rock + buoyant heave (anchored when rooted!)
				if (BodyHoverIdx.IsValid() && Output.Pose.IsValidIndex(BodyHoverIdx))
				{
					const float LatSwing = SpShk * (24.0f * SwayMain + 4.2f * SwayQuick) * RootedAnchorDamp;
					const float UpLift   = (SpShk * (11.0f + 6.5f * Heave) + SpBur * 15.0f) * RootedAnchorDamp;
					const float FwdJit   = SpShk * (3.2f * FMath::Cos(ST * 32.0f)) * RootedAnchorDamp;
					FTransform& HovTf = Output.Pose[BodyHoverIdx];
					HovTf.SetTranslation(HovTf.GetTranslation() + FVector(LatSwing, -UpLift, FwdJit));

					ApplySporeRot(BodyHoverIdx,
						(-SpShk * (3.5f + 2.5f * Heave) - SpBur * 6.5f) * RootedAnchorDamp,
						SpShk * (11.5f * FMath::Cos(ST * 16.0f) + 2.2f * SwayQuick) * RootedAnchorDamp,
						SpShk * (14.5f * SwayMain + 2.8f * SwayQuick) * RootedAnchorDamp);
				}

				// 2) Gnarled trunk twists & rocks side-to-side amplifying canopy rattle
				ApplySporeRot(TrunkMidIdx,
					-SpBur * 4.5f + SpShk * 2.2f * SwayQuick,
					SpShk * (10.5f * SwayMain + 2.5f * SwayQuick),
					SpShk * (11.0f * SwayMain + 2.4f * SwayQuick));
				ApplySporeRot(TrunkUpperIdx,
					-SpBur * 5.5f - SpShk * 2.5f * SwayQuick,
					SpShk * (12.5f * SwayLag + 3.0f * SwayQuick),
					SpShk * (13.5f * SwayLag + 3.2f * SwayQuick));

				// 3) Brow hood shakes side-to-side & opens wide during spore release
				ApplySporeRot(BrowHoodIdx,
					SpShk * 6.0f + SpBur * 10.0f + SpShk * 2.2f * SwayQuick,
					0.f,
					SpShk * (8.5f * SwayMain));

				// 4) All 5 Crown Antlers whip vigorously left-right, rattling purple spore clouds off the canopy!
				static const float SporeSideBias[5] = { -1.f, -0.55f, 0.f, 0.55f, 1.f };
				for (int32 i = 0; i < 5; ++i)
				{
					const float Ph = float(i) * 0.42f;
					const float bSway = FMath::Sin(ST * 16.0f - 0.55f - Ph);
					const float bVib  = FMath::Sin(ST * (42.f + float(i) * 5.3f) + Ph * 2.1f);
					const float BurstFlare = SporeSideBias[i] * SpBur * 16.5f;
					ApplySporeRot(BranchBaseIdx[i],
						SpShk * (4.5f * bVib) - SpBur * 5.5f,
						SpShk * (8.5f * bSway),
						SpShk * (17.5f * bSway + 4.0f * bVib) + BurstFlare * 0.55f);
					ApplySporeRot(BranchTipIdx[i],
						SpShk * (6.5f * bVib) - SpBur * 6.5f,
						SpShk * (11.0f * bSway),
						SpShk * (25.0f * bSway + 6.0f * bVib) + BurstFlare * 0.45f);
				}

				// 5) All 6 Hanging Root Curtains lash side-to-side with lagging pendulum inertia!
				if (RootedAnchorDamp > 0.15f)
				{
					for (int32 i = 0; i < 6; ++i)
					{
						const float Ph = float(i) * 0.55f;
						const float rSway = FMath::Sin(ST * 16.0f - 1.15f - Ph);
						const float rVib  = FMath::Cos(ST * (34.f + float(i) * 4.7f) + Ph);
						ApplySporeRot(RootChainBaseIdx[i],
							(SpShk * (6.5f + 5.0f * rVib) + SpBur * 12.0f) * RootedAnchorDamp,
							0.f,
							SpShk * (21.5f * rSway + 4.5f * rVib) * RootedAnchorDamp);
					}
				}
			}

			// Procedural Skill 3 Ceremonial Levitation & Antler Spread (「召唤双魔眼」)
			const float SumA = FMath::Clamp(SummonCastAlpha, 0.f, 1.f);
			if (SumA > 0.005f)
			{
				const float CT = SummonCastClock;
				const float Hum = FMath::Sin(CT * 18.0f) * 0.55f + FMath::Cos(CT * 31.0f + 0.9f) * 0.45f;
				auto ApplySumRot = [&](FCompactPoseBoneIndex Idx, float PitchDeg, float YawDeg, float RollDeg)
				{
					if (!Idx.IsValid() || !Output.Pose.IsValidIndex(Idx)) return;
					const FQuat Q = (
						FQuat(FVector(1.f, 0.f, 0.f), FMath::DegreesToRadians(PitchDeg)) *
						FQuat(FVector(0.f, 1.f, 0.f), FMath::DegreesToRadians(YawDeg)) *
						FQuat(FVector(0.f, 0.f, 1.f), FMath::DegreesToRadians(RollDeg))
					).GetNormalized();
					FTransform& Tf = Output.Pose[Idx];
					Tf.SetRotation((Tf.GetRotation() * Q).GetNormalized());
				};

				// Majestic +22 cm arcane levitation surge & slight proud arch back (anchored when rooted!)
				if (BodyHoverIdx.IsValid() && Output.Pose.IsValidIndex(BodyHoverIdx))
				{
					FTransform& HovTf = Output.Pose[BodyHoverIdx];
					HovTf.SetTranslation(HovTf.GetTranslation() + FVector(
						SumA * 1.4f * Hum * RootedAnchorDamp,
						-(SumA * (22.0f + 3.0f * FMath::Sin(CT * 7.5f)) * RootedAnchorDamp),
						-SumA * 4.0f * RootedAnchorDamp));
					ApplySumRot(BodyHoverIdx, -SumA * 4.5f * RootedAnchorDamp, SumA * 1.2f * Hum * RootedAnchorDamp, SumA * 1.6f * Hum * RootedAnchorDamp);
				}
				ApplySumRot(TrunkMidIdx,   -SumA * 4.0f, 0.f, 0.f);
				ApplySumRot(TrunkUpperIdx, -SumA * 5.0f, 0.f, 0.f);
				ApplySumRot(BrowHoodIdx,    SumA * 12.0f + SumA * 1.8f * Hum, 0.f, 0.f);

				// Crown antlers spread symmetrically outward channeling purple energy into both flanking eye vortexes!
				static const float SumSide[5] = { -1.f, -0.58f, 0.f, 0.58f, 1.f };
				for (int32 i = 0; i < 5; ++i)
				{
					const float Flare = SumSide[i] * SumA * 15.5f;
					const float Vib = FMath::Sin(CT * (26.f + float(i) * 4.2f)) * SumA * 2.2f;
					ApplySumRot(BranchBaseIdx[i], -SumA * 5.0f + Vib, 0.f, Flare * 0.58f);
					ApplySumRot(BranchTipIdx[i],  -SumA * 4.0f - Vib, 0.f, Flare * 0.48f);
				}
				if (RootedAnchorDamp > 0.15f)
				{
					for (int32 i = 0; i < 6; ++i)
					{
						ApplySumRot(RootChainBaseIdx[i], (SumA * 7.5f + SumA * 2.5f * FMath::Sin(CT * 14.f + float(i))) * RootedAnchorDamp, 0.f, 0.f);
					}
				}
			}
		}

		if (!bReferenceRootMotion && (RawAlpha > 0.f || !FMath::IsNearlyZero(RootedUpperYawDeg)))
			ApplyWaistSupport(Output, Plant, Descent);
	}
};

struct FRootseerLordAnimProxy : FAnimInstanceProxy
{
	FRootseerLordEvalNode RootNode;

	explicit FRootseerLordAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

	virtual FAnimNode_Base* GetCustomRootNode() override { return &RootNode; }
	virtual void GetCustomNodes(TArray<FAnimNode_Base*>& Nodes) override { Nodes.Add(&RootNode); }

	virtual void PreUpdate(UAnimInstance* Instance, float DeltaSeconds) override
	{
		FAnimInstanceProxy::PreUpdate(Instance, DeltaSeconds);
		const auto* Data = CastChecked<URootseerLordAnimInstance>(Instance);
		RootNode.PrimaryEval.SetSequence(Data->PrimaryClip);
		RootNode.PrimaryEval.SetExplicitTime(Data->PrimaryTime);
		RootNode.IdleEval.SetSequence(Data->IdleClip);
		RootNode.IdleEval.SetExplicitTime(Data->IdleTime);
		RootNode.WalkEval.SetSequence(Data->DriftWalkClip);
		RootNode.WalkEval.SetExplicitTime(Data->WalkTime);
		RootNode.ChaseEval.SetSequence(Data->DriftChaseClip);
		RootNode.ChaseEval.SetExplicitTime(Data->ChaseTime);

		RootNode.CurState = Data->State;
		RootNode.MoveAlpha = Data->MoveAlpha;
		RootNode.ChaseAlpha = Data->ChaseAlpha;
		RootNode.BankRollDeg = Data->BankRollDeg;
		RootNode.EyeGazeYawDeg = Data->EyeGazeYawDeg;
		RootNode.EyeGazePitchDeg = Data->EyeGazePitchDeg;
		RootNode.LaserChargeAlpha = Data->LaserChargeAlpha;
		RootNode.LaserFireAlpha = Data->LaserFireAlpha;
		RootNode.LaserPulseBeat = Data->LaserPulseBeat;
		RootNode.LaserShakeClock = Data->LaserShakeClock;
		RootNode.SporeShakeAlpha = Data->SporeShakeAlpha;
		RootNode.SporeBurstPulse = Data->SporeBurstPulse;
		RootNode.SporeShakeClock = Data->SporeShakeClock;
		RootNode.SummonCastAlpha = Data->SummonCastAlpha;
		RootNode.SummonCastClock = Data->SummonCastClock;
		RootNode.RootedTreeAlpha = Data->RootedTreeAlpha;
		RootNode.RootedUpperYawDeg = Data->RootedUpperYawDeg;
		RootNode.RootedSapRegenAlpha = Data->RootedSapRegenAlpha;
		RootNode.RootedTreeClock = Data->RootedTreeClock;
		RootNode.RootedTurnDrive = Data->RootedTurnDrive;
		RootNode.RootedCastPhase = Data->RootedCastPhase;
#if WITH_EDITOR
		RootNode.bReferenceRootMotion = Data->bReferenceRootMotion;
#endif
		RootNode.bProceduralActive = Data->bProceduralActive;

		if (Data->TransitionSerial != RootNode.SeenTransitionSerial)
		{
			RootNode.SeenTransitionSerial = Data->TransitionSerial;
			RootNode.PendingFadeSeconds = Data->RequestedBlendSeconds;
		}
	}
};
} // namespace

URootseerLordAnimInstance::URootseerLordAnimInstance() = default;

FAnimInstanceProxy* URootseerLordAnimInstance::CreateAnimInstanceProxy()
{
	return new FRootseerLordAnimProxy(this);
}

void URootseerLordAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy)
{
	delete InProxy;
}

void URootseerLordAnimInstance::EnsureDefaultClipsLoaded()
{
	auto LoadClip = [](TObjectPtr<UAnimSequence>& Slot, const TCHAR* Path)
	{
		if (!Slot)
		{
			Slot = Cast<UAnimSequence>(StaticLoadObject(UAnimSequence::StaticClass(), nullptr, Path));
		}
	};
	LoadClip(IdleClip,        RootseerIdlePath);
	LoadClip(DriftWalkClip,   RootseerDriftWalkPath);
	LoadClip(DriftChaseClip,  RootseerDriftChasePath);
	LoadClip(AlertAwakenClip, RootseerAlertAwakenPath);
	LoadClip(HitReactClip,    RootseerHitReactPath);
	LoadClip(StunLoopClip,    RootseerStunLoopPath);
	LoadClip(DeathClip,       RootseerDeathPath);
}

UAnimSequence* URootseerLordAnimInstance::ResolveClipForState(ERootseerLordAnimState InState) const
{
	switch (InState)
	{
	case ERootseerLordAnimState::Idle:        return IdleClip;
	case ERootseerLordAnimState::DriftWalk:   return DriftWalkClip;
	case ERootseerLordAnimState::DriftChase:  return DriftChaseClip;
	case ERootseerLordAnimState::AlertAwaken: return AlertAwakenClip;
	case ERootseerLordAnimState::HitReact:    return HitReactClip;
	case ERootseerLordAnimState::StunLoop:    return StunLoopClip;
	case ERootseerLordAnimState::Death:       return DeathClip;
	case ERootseerLordAnimState::CustomSkill: return IdleClip.Get();
	}
	return IdleClip;
}

void URootseerLordAnimInstance::NativeInitializeAnimation()
{
	Super::NativeInitializeAnimation();
	EnsureDefaultClipsLoaded();
	State = ERootseerLordAnimState::Idle;
	PrimaryClip = IdleClip;
	PrimaryTime = 0.f;
	IdleTime = 0.f;
	WalkTime = 0.f;
	ChaseTime = 0.f;
	MoveAlpha = 0.f;
	ChaseAlpha = 0.f;
	BankRollDeg = 0.f;
	EyeGazeYawDeg = 0.f;
	EyeGazePitchDeg = 0.f;
	LaserChargeAlpha = 0.f;
	LaserFireAlpha = 0.f;
	LaserPulseBeat = 0.f;
	LaserShakeClock = 0.f;
	SporeShakeAlpha = 0.f;
	SporeBurstPulse = 0.f;
	SporeShakeClock = 0.f;
	SummonCastAlpha = 0.f;
	SummonCastClock = 0.f;
	RootedTreeAlpha = 0.f;
	RootedUpperYawDeg = 0.f;
	RootedSapRegenAlpha = 0.f;
	RootedTreeClock = 0.f;
	RootedTurnDrive = RootedCastPhase = 0.f;
	bProceduralActive = true;
	bControlFrozen = false;
	GlowClockSec = 0.f;
	LastPushedEyeGlow = -1.f;
	LastPushedMycelium = -1.f;
	BodyMID = nullptr;
	bBodyMIDResolved = false;
}

void URootseerLordAnimInstance::TransitionToState(
	ERootseerLordAnimState NewState,
	UAnimSequence* OverrideClip,
	float BlendSeconds,
	float StartTime)
{
	EnsureDefaultClipsLoaded();
	UAnimSequence* Resolved = OverrideClip ? OverrideClip : ResolveClipForState(NewState);
	if (State == NewState && PrimaryClip == Resolved && IsRootseerLocomotionState(NewState))
	{
		return;
	}
	State = NewState;
	PrimaryClip = Resolved;
	PrimaryTime = FMath::Max(0.f, StartTime);
	RequestedBlendSeconds = FMath::Clamp(BlendSeconds, 0.f, 0.45f);
	++TransitionSerial;
}

void URootseerLordAnimInstance::UpdateLocomotionMetrics(
	float EffectiveSpeed2D,
	float YawRateDegPerSec,
	bool bChaseIntent,
	float DeltaSeconds)
{
	const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.1f);
	const float TargetMoveAlpha = FMath::Clamp((EffectiveSpeed2D - 18.f) / 145.f, 0.f, 1.f);
	const float TargetChaseAlpha = bChaseIntent
		? FMath::Clamp((EffectiveSpeed2D - 205.f) / 165.f, 0.f, 1.f)
		: 0.f;

	MoveAlpha  = FMath::FInterpTo(MoveAlpha,  TargetMoveAlpha,  Dt, 5.5f);
	ChaseAlpha = FMath::FInterpTo(ChaseAlpha, TargetChaseAlpha, Dt, 4.8f);

	// Smooth turn bank roll (+-14 deg) proportional to yaw turn rate & speed
	const float SpeedFactor = FMath::Clamp(EffectiveSpeed2D / 260.f, 0.25f, 1.15f);
	const float TargetBank = FMath::Clamp(-YawRateDegPerSec * 0.085f * SpeedFactor, -14.f, 14.f);
	BankRollDeg = FMath::FInterpTo(BankRollDeg, (State == ERootseerLordAnimState::Death) ? 0.f : TargetBank, Dt, 5.0f);

	// Advance locomotion clocks matched to actual displacement speed
	if (!bControlFrozen && State != ERootseerLordAnimState::Death)
	{
		const float WalkRate  = FMath::Clamp(EffectiveSpeed2D / RefDriftWalkSpeedCms,  0.65f, 1.45f);
		const float ChaseRate = FMath::Clamp(EffectiveSpeed2D / RefDriftChaseSpeedCms, 0.72f, 1.40f);
		WalkTime  = FMath::Fmod(WalkTime  + Dt * WalkRate,  SafeClipLength(DriftWalkClip,  2.0f));
		ChaseTime = FMath::Fmod(ChaseTime + Dt * ChaseRate, SafeClipLength(DriftChaseClip, 1.4f));
	}
}

void URootseerLordAnimInstance::SetGazeTargetWorld(bool bHasTarget, const FVector& WorldPoint)
{
	bHasGazeTarget = bHasTarget;
	GazeTargetWorld = WorldPoint;
}

void URootseerLordAnimInstance::SetLaserShakeState(float InChargeAlpha, float InFireAlpha, float InPulseBeat, float InClockSec)
{
	LaserChargeAlpha = FMath::Clamp(InChargeAlpha, 0.f, 1.f);
	LaserFireAlpha = FMath::Clamp(InFireAlpha, 0.f, 1.f);
	LaserPulseBeat = FMath::Clamp(InPulseBeat, 0.f, 1.f);
	LaserShakeClock = InClockSec;
}

void URootseerLordAnimInstance::SetSporeShakeState(float InShakeAlpha, float InBurstPulse, float InClockSec)
{
	SporeShakeAlpha = FMath::Clamp(InShakeAlpha, 0.f, 1.f);
	SporeBurstPulse = FMath::Clamp(InBurstPulse, 0.f, 1.f);
	SporeShakeClock = InClockSec;
}

void URootseerLordAnimInstance::SetSummonCastState(float InSummonAlpha, float InClockSec)
{
	SummonCastAlpha = FMath::Clamp(InSummonAlpha, 0.f, 1.f);
	SummonCastClock = InClockSec;
}

void URootseerLordAnimInstance::BindHangingMaterial(UMaterialInstanceDynamic* Instance)
{
	if (!Instance || BodyMID == Instance || !GetSkelMeshComponent()) return;
	if (BodyMID) Instance->CopyInterpParameters(BodyMID);
	GetSkelMeshComponent()->SetMaterial(0, Instance);
	BodyMID = Instance;
	bBodyMIDResolved = true;
	LastPushedEyeGlow = LastPushedMycelium = -1.f;
}

void URootseerLordAnimInstance::SetRootedTreeState(float InRootedAlpha, float InUpperYawOffsetDeg, float InSapRegenAlpha, float InClockSec)
{
	RootedTreeAlpha = FMath::Clamp(InRootedAlpha, 0.f, 1.f);
	RootedUpperYawDeg = FMath::UnwindDegrees(InUpperYawOffsetDeg);
	RootedSapRegenAlpha = FMath::Clamp(InSapRegenAlpha, 0.f, 1.f);
	RootedTreeClock = InClockSec;
}

void URootseerLordAnimInstance::NativeUpdateAnimation(float DeltaSeconds)
{
	Super::NativeUpdateAnimation(DeltaSeconds);
	EnsureDefaultClipsLoaded();

	const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.1f);
	if (bControlFrozen)
	{
		bProceduralActive = false;
		return;
	}

	IdleTime = FMath::Fmod(IdleTime + Dt, SafeClipLength(IdleClip, 3.2f));

	if (!IsRootseerLocomotionState(State))
	{
		const float Len = SafeClipLength(PrimaryClip, 1.0f);
		if (State == ERootseerLordAnimState::StunLoop || State == ERootseerLordAnimState::CustomSkill)
		{
			PrimaryTime = FMath::Fmod(PrimaryTime + Dt, Len);
		}
		else
		{
			PrimaryTime = FMath::Min(PrimaryTime + Dt, Len);
		}
	}

	const bool bAllowGaze = (State == ERootseerLordAnimState::Idle
		|| State == ERootseerLordAnimState::DriftWalk
		|| State == ERootseerLordAnimState::DriftChase
		|| State == ERootseerLordAnimState::AlertAwaken
		|| State == ERootseerLordAnimState::CustomSkill);
	bProceduralActive = (State != ERootseerLordAnimState::Death);

	// Compute clamped local Magic Eye gaze toward combat target!
	float DesiredYaw = 0.f;
	float DesiredPitch = 0.f;
	if (bAllowGaze && bHasGazeTarget)
	{
		if (const USkeletalMeshComponent* SkelComp = GetSkelMeshComponent())
		{
			if (const AActor* Owner = SkelComp->GetOwner())
			{
				const FVector EyeOrigin = SkelComp->DoesSocketExist(TEXT("eye_ball"))
					? SkelComp->GetSocketLocation(TEXT("eye_ball"))
					: (Owner->GetActorLocation() + FVector(0.f, 0.f, 28.f));
				// When rooted in Phase 2, compute residual eyeball gaze relative to the rotated upper torso frame!
				const FRotator UpperFrameRot(0.f, Owner->GetActorRotation().Yaw + RootedUpperYawDeg, 0.f);
				const FVector LocalDir = UpperFrameRot.UnrotateVector((GazeTargetWorld - EyeOrigin).GetSafeNormal());
				DesiredYaw   = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(LocalDir.Y, FMath::Max(0.25f, LocalDir.X))), -22.f, 22.f);
				DesiredPitch = FMath::Clamp(FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(LocalDir.Z, -0.95f, 0.95f))), -15.f, 15.f);
			}
		}
	}
	EyeGazeYawDeg   = FMath::FInterpTo(EyeGazeYawDeg,   DesiredYaw,   Dt, 7.5f);
	EyeGazePitchDeg = FMath::FInterpTo(EyeGazePitchDeg, DesiredPitch, Dt, 7.5f);

	UpdateMaterialGlow(Dt);
}

void URootseerLordAnimInstance::UpdateMaterialGlow(float DeltaSeconds)
{
	USkeletalMeshComponent* SkelComp = GetSkelMeshComponent();
	if (!SkelComp) return;
	const UWorld* World = SkelComp->GetWorld();
	if (!World || World->GetNetMode() == NM_DedicatedServer) return;

	if (!bBodyMIDResolved)
	{
		bBodyMIDResolved = true;
		if (SkelComp->GetNumMaterials() > 0)
		{
			BodyMID = SkelComp->CreateDynamicMaterialInstance(0);
		}
	}
	if (!BodyMID) return;

	GlowClockSec += DeltaSeconds;
	float TargetEyeGlow = 1.15f + 0.22f * FMath::Sin(GlowClockSec * 2.4f);
	float TargetMycelium = 0.72f + 0.18f * FMath::Sin(GlowClockSec * 1.9f + 0.8f);

	switch (State)
	{
	case ERootseerLordAnimState::DriftChase:
		TargetEyeGlow  = 1.85f + 0.35f * FMath::Sin(GlowClockSec * 5.2f);
		TargetMycelium = 1.05f + 0.25f * FMath::Sin(GlowClockSec * 4.0f);
		break;
	case ERootseerLordAnimState::AlertAwaken:
		TargetEyeGlow  = 2.65f + 0.45f * FMath::Sin(GlowClockSec * 8.5f);
		TargetMycelium = 1.40f + 0.30f * FMath::Sin(GlowClockSec * 6.0f);
		break;
	case ERootseerLordAnimState::CustomSkill:
	{
		// Branch mycelium blazes violently during Charge siphon, then channels maximum overload into the Magic Eye during 3s Laser Fire!
		if (LaserFireAlpha > 0.02f)
		{
			const float Flick = 0.88f + 0.12f * FMath::Sin(GlowClockSec * 42.f);
			TargetEyeGlow  = (4.35f + 1.55f * LaserPulseBeat) * Flick * LaserFireAlpha + 1.35f * (1.f - LaserFireAlpha);
			TargetMycelium = (2.15f + 0.72f * LaserPulseBeat) * Flick * LaserFireAlpha + 0.85f * (1.f - LaserFireAlpha);
		}
		else if (LaserChargeAlpha > 0.02f)
		{
			const float Surge = LaserChargeAlpha * LaserChargeAlpha;
			const float Flick = 0.85f + 0.15f * FMath::Sin(GlowClockSec * 28.f);
			TargetMycelium = (1.35f + 2.65f * Surge) * Flick;
			TargetEyeGlow  = (1.95f + 2.55f * Surge) * Flick;
		}
		else if (SporeShakeAlpha > 0.02f || SporeBurstPulse > 0.02f)
		{
			const float Flick = 0.86f + 0.14f * FMath::Sin(GlowClockSec * 30.f);
			TargetMycelium = (1.65f + 2.35f * SporeShakeAlpha + 1.45f * SporeBurstPulse) * Flick;
			TargetEyeGlow  = (1.85f + 1.35f * SporeShakeAlpha + 1.65f * SporeBurstPulse) * Flick;
		}
		else if (SummonCastAlpha > 0.02f)
		{
			const float Flick = 0.88f + 0.12f * FMath::Sin(GlowClockSec * 24.f);
			TargetMycelium = (1.80f + 2.45f * SummonCastAlpha) * Flick;
			TargetEyeGlow  = (2.25f + 2.15f * SummonCastAlpha) * Flick;
		}
		else
		{
			TargetEyeGlow  = 2.35f + 0.35f * FMath::Sin(GlowClockSec * 8.5f);
			TargetMycelium = 1.25f + 0.25f * FMath::Sin(GlowClockSec * 6.0f);
		}
		break;
	}
	case ERootseerLordAnimState::HitReact:
	case ERootseerLordAnimState::StunLoop:
		TargetEyeGlow  = 0.55f + 0.35f * FMath::Abs(FMath::Sin(GlowClockSec * 14.0f));
		TargetMycelium = 0.35f + 0.15f * FMath::Sin(GlowClockSec * 9.0f);
		break;
	case ERootseerLordAnimState::Death:
	{
		// Stage 1 [0..0.48s]: Violent arcane rupture overload surge -> [0.48..1.22s]: sputtering gravity drop -> [>=1.22s]: extinguished on slam!
		if (PrimaryTime < 0.48f)
		{
			const float Spike = 1.f - (PrimaryTime / 0.48f);
			const float Flicker = 0.78f + 0.22f * FMath::Sin(PrimaryTime * 38.f);
			TargetEyeGlow  = (1.65f + 1.85f * Spike) * Flicker;
			TargetMycelium = (1.10f + 0.90f * Spike) * Flicker;
		}
		else if (PrimaryTime < 1.24f)
		{
			const float FallU = (PrimaryTime - 0.48f) / 0.76f;
			const float Sputter = 0.45f + 0.55f * FMath::Abs(FMath::Sin(PrimaryTime * 22.f));
			TargetEyeGlow  = 1.35f * (1.f - FallU) * Sputter;
			TargetMycelium = 0.85f * (1.f - FallU) * Sputter;
		}
		else
		{
			TargetEyeGlow  = 0.0f;
			TargetMycelium = 0.0f;
		}
		break;
	}
	default:
		break;
	}

	if (RootedSapRegenAlpha > 0.02f && State != ERootseerLordAnimState::Death)
	{
		// Rhythmic sap-regeneration mycelium surge while rooted & healing (2%/s -> 0.5%/s)
		TargetMycelium += (0.55f + 0.45f * FMath::Sin(GlowClockSec * 4.5f)) * RootedSapRegenAlpha;
	}

	if (FMath::Abs(TargetEyeGlow - LastPushedEyeGlow) > 0.008f)
	{
		LastPushedEyeGlow = TargetEyeGlow;
		BodyMID->SetScalarParameterValue(TEXT("EyeGlowIntensity"), TargetEyeGlow);
	}
	if (FMath::Abs(TargetMycelium - LastPushedMycelium) > 0.008f)
	{
		LastPushedMycelium = TargetMycelium;
		BodyMID->SetScalarParameterValue(TEXT("MyceliumPulse"), TargetMycelium);
	}
}
