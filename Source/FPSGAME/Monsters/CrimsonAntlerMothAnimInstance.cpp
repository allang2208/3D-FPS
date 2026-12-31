#include "CrimsonAntlerMothAnimInstance.h"
#include "CrimsonAntlerMoth.h"

#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNode_TransitionPoseEvaluator.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "AnimationRuntime.h"
#include "AnimNodes/AnimNode_SequenceEvaluator.h"
#include "BoneContainer.h"
#include "BonePose.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "UObject/Package.h"

namespace
{
constexpr TCHAR MothIdlePath[]             = TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_Idle.AS_CrimsonAntlerMoth_Idle");
constexpr TCHAR MothFlyForwardPath[]       = TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_FlyForward.AS_CrimsonAntlerMoth_FlyForward");
constexpr TCHAR MothHitPath[]              = TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_Hit.AS_CrimsonAntlerMoth_Hit");
constexpr TCHAR MothStunPath[]             = TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_Stun.AS_CrimsonAntlerMoth_Stun");
constexpr TCHAR MothKnockdownPath[]        = TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_Knockdown.AS_CrimsonAntlerMoth_Knockdown");
constexpr TCHAR MothDownedLoopPath[]       = TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_DownedLoop.AS_CrimsonAntlerMoth_DownedLoop");
constexpr TCHAR MothKnockdownRecoverPath[] = TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_KnockdownRecover.AS_CrimsonAntlerMoth_KnockdownRecover");
constexpr TCHAR MothAttackDivePath[]       = TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_Attack_Dive.AS_CrimsonAntlerMoth_Attack_Dive");
constexpr TCHAR MothAttackWingGustPath[]   = TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_Attack_WingGust.AS_CrimsonAntlerMoth_Attack_WingGust");
constexpr TCHAR MothSkillLullabyPath[]     = TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_Skill_Lullaby.AS_CrimsonAntlerMoth_Skill_Lullaby");
constexpr TCHAR MothAttackAntlerRamPath[]  = TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_Attack_AntlerRam.AS_CrimsonAntlerMoth_Attack_AntlerRam");
constexpr TCHAR MothAttackMeleeSweepPath[] = TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_Attack_MeleeSweep.AS_CrimsonAntlerMoth_Attack_MeleeSweep");
constexpr TCHAR MothDeathPath[]            = TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_Death.AS_CrimsonAntlerMoth_Death");

bool IsMothLocomotionState(ECrimsonAntlerMothAnimState S)
{
	return S == ECrimsonAntlerMothAnimState::Idle || S == ECrimsonAntlerMothAnimState::FlyForward;
}

bool IsMothLoopingPrimaryState(ECrimsonAntlerMothAnimState S)
{
	return S == ECrimsonAntlerMothAnimState::Stun || S == ECrimsonAntlerMothAnimState::DownedLoop;
}

float ComputeMothHoverWeight(ECrimsonAntlerMothAnimState InState, float ClipAge)
{
	using S = ECrimsonAntlerMothAnimState;
	switch (InState)
	{
	case S::DownedLoop:
		return 0.f;
	case S::Knockdown:
		// Smoothly drop airborne hover lift to 0 by floor impact (f29 = 29/60 s)
		return 1.f - FMath::SmoothStep(0.05f, 29.f / 60.f, ClipAge);
	case S::KnockdownRecover:
		// Stay flush while pushing off the ground, then climb back smoothly to doubled hover height
		return FMath::SmoothStep(20.f / 60.f, 60.f / 60.f, ClipAge);
	case S::Death:
		// Drop cleanly to 0 by crash impact (f36 = 36/60 s); downed death starts >=0.60s -> already 0
		return 1.f - FMath::SmoothStep(0.05f, 36.f / 60.f, ClipAge);
	case S::AttackAntlerRam:
		// Dip smoothly into player chest height during the horn ram, then lift back to hover altitude
		return 1.f - 0.55f * FMath::SmoothStep(0.18f, 0.40f, ClipAge) * (1.f - FMath::SmoothStep(0.56f, 0.95f, ClipAge));
	case S::AttackMeleeSweep:
		// Slight low sweep dip so 3x wing blades slice cleanly across player torso height
		return 1.f - 0.40f * FMath::SmoothStep(0.15f, 0.34f, ClipAge) * (1.f - FMath::SmoothStep(0.84f, 1.22f, ClipAge));
	case S::AttackDive:
		// Hold full doubled altitude through the f20 climb crest, then swoop low for the f39 rake before flaring back up
		return 1.f - 0.75f * FMath::SmoothStep(0.38f, 0.58f, ClipAge) * (1.f - FMath::SmoothStep(0.74f, 1.12f, ClipAge));
	default:
		return 1.f;
	}
}

float SafeMothClipLength(const UAnimSequence* Seq, float Fallback = 1.0f)
{
	return (Seq && Seq->GetPlayLength() > 0.05f) ? Seq->GetPlayLength() : Fallback;
}

UAnimSequence* TryLoadMothClip(const TCHAR* AssetPath)
{
	const FString Pkg = FPackageName::ObjectPathToPackageName(FString(AssetPath));
	if (!FPackageName::DoesPackageExist(Pkg))
	{
		return nullptr;
	}
	return LoadObject<UAnimSequence>(nullptr, AssetPath);
}

struct FCrimsonAntlerMothEvalNode : FAnimNode_Base
{
	FAnimNode_SequenceEvaluator_Standalone PrimaryEval;
	FAnimNode_SequenceEvaluator_Standalone IdleEval;
	FAnimNode_SequenceEvaluator_Standalone FlyEval;
	FAnimNode_TransitionPoseEvaluator HistoryPoses[2];

	TArray<FPerBoneBlendWeight> BlendWeights;
	TArray<FPerBoneBlendWeight> FadeWeights;

	FCompactPoseBoneIndex ThoraxIdx{ INDEX_NONE };
	FCompactPoseBoneIndex HeadIdx{ INDEX_NONE };
	FCompactPoseBoneIndex RootIdx{ INDEX_NONE };
	FQuat GroundTilt = FQuat::Identity;
	FVector LandingOffset = FVector::ZeroVector;
	float GroundWeight = 0.f;

	int32 LastHistorySlot = 0;
	int32 CachedBoneCount = 0;
	bool bHasHistory = false;
	uint32 SeenTransitionSerial = 0;
	float FadeDuration = 0.f;
	float FadeElapsed = 0.f;
	float PendingFadeSeconds = 0.f;

	// Synced GameThread -> EvalThread inputs
	ECrimsonAntlerMothAnimState CurState = ECrimsonAntlerMothAnimState::Idle;
	float FlyAlpha = 0.f;
	float GazeYawDeg = 0.f;
	float GazePitchDeg = 0.f;
	float TurnBankRollDeg = 0.f;
	bool bProceduralActive = true;

	FCrimsonAntlerMothEvalNode()
	{
		for (auto* Eval : { &PrimaryEval, &IdleEval, &FlyEval })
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
		FlyEval.Initialize_AnyThread(Context);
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
		FlyEval.CacheBones_AnyThread(Context);
		for (auto& H : HistoryPoses)
		{
			H.CacheBones_AnyThread(Context);
		}

		const FBoneContainer& Bones = Context.AnimInstanceProxy->GetRequiredBones();
		auto ResolveBone = [&](const FName Name) -> FCompactPoseBoneIndex
		{
			return Bones.GetCompactPoseIndexFromSkeletonIndex(Bones.GetPoseBoneIndexForBoneName(Name));
		};

		RootIdx = ResolveBone(TEXT("root"));
		ThoraxIdx = ResolveBone(TEXT("thorax"));
		HeadIdx   = ResolveBone(TEXT("head"));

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
			ResizeW(BlendWeights);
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
		FlyEval.Update_AnyThread(Context);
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

	static void ApplyComponentSpaceRotationOverlay(
		FCSPose<FCompactPose>& CSPose,
		const FCompactPoseBoneIndex BoneIdx,
		const FQuat& DeltaCS)
	{
		if (!BoneIdx.IsValid() || DeltaCS.IsIdentity(1e-5f)) return;
		FTransform BoneCS = CSPose.GetComponentSpaceTransform(BoneIdx);
		BoneCS.SetRotation((DeltaCS * BoneCS.GetRotation()).GetNormalized());
		CSPose.SetComponentSpaceTransform(BoneIdx, BoneCS);
	}

	virtual void Evaluate_AnyThread(FPoseContext& Output) override
	{
		if (IsMothLocomotionState(CurState) && IdleEval.GetSequence())
		{
			IdleEval.Evaluate_AnyThread(Output);
			if (FlyAlpha > 0.01f && FlyEval.GetSequence())
			{
				FPoseContext FlyPose(Output);
				FlyEval.Evaluate_AnyThread(FlyPose);
				BlendTwoPoses(Output, FlyPose, FlyAlpha, BlendWeights);
			}
		}
		else if (PrimaryEval.GetSequence())
		{
			PrimaryEval.Evaluate_AnyThread(Output);
		}
		else
		{
			Output.ResetToRefPose();
		}

		// Subtle procedural yaw-turn wing bank & head gaze during hovering/flight (mesh forward = +X, up = +Z!)
		if (bProceduralActive && IsMothLocomotionState(CurState))
		{
			const bool bHasGaze = FMath::Abs(GazeYawDeg) > 0.25f || FMath::Abs(GazePitchDeg) > 0.25f;
			const bool bHasBank = FMath::Abs(TurnBankRollDeg) > 0.25f;
			if (bHasGaze || bHasBank)
			{
				FCSPose<FCompactPose> CSPose;
				CSPose.InitPose(Output.Pose);
				if (bHasBank && ThoraxIdx.IsValid())
				{
					// Mesh faces +X -> roll around +X banks wings naturally into turns
					const FQuat BankQ = FQuat(FVector::ForwardVector, FMath::DegreesToRadians(TurnBankRollDeg));
					ApplyComponentSpaceRotationOverlay(CSPose, ThoraxIdx, BankQ);
				}
				if (bHasGaze && HeadIdx.IsValid())
				{
					const FQuat YawQ   = FQuat(FVector::UpVector,    FMath::DegreesToRadians(GazeYawDeg));
					const FQuat PitchQ = FQuat(FVector::RightVector, FMath::DegreesToRadians(GazePitchDeg));
					ApplyComponentSpaceRotationOverlay(CSPose, HeadIdx, (YawQ * PitchQ).GetNormalized());
				}
				FCSPose<FCompactPose>::ConvertComponentPosesToLocalPosesSafe(CSPose, Output.Pose);
			}
		}

		// The authored floor is in mesh space. Bank about the contact plane,
		// not about the insect's centre (which would lever the body off a hill).
		if (RootIdx.IsValid() && (GroundWeight > 0.f || !LandingOffset.IsNearlyZero()))
		{
			FCSPose<FCompactPose> CS;
			CS.InitPose(Output.Pose);
			FTransform Root = CS.GetComponentSpaceTransform(RootIdx);
			const FQuat Tilt = FQuat::Slerp(FQuat::Identity, GroundTilt, GroundWeight);
			const FVector Pivot(0., 0., -58.2);
			Root.SetTranslation(Pivot + Tilt.RotateVector(Root.GetTranslation()-Pivot) + LandingOffset);
			Root.SetRotation((Tilt * Root.GetRotation()).GetNormalized());
			CS.SetComponentSpaceTransform(RootIdx, Root);
			FCSPose<FCompactPose>::ConvertComponentPosesToLocalPosesSafe(CS, Output.Pose);
		}

		// LOD-safe crossfade from captured transition snapshot
		if (PendingFadeSeconds > 0.f)
		{
			LastHistorySlot = 1 - LastHistorySlot;
			FadeDuration = bHasHistory ? PendingFadeSeconds : 0.f;
			FadeElapsed = 0.f;
			PendingFadeSeconds = 0.f;
		}
		if (bHasHistory && FadeDuration > 0.005f && FadeElapsed < FadeDuration
			&& Output.Pose.GetNumBones() == CachedBoneCount)
		{
			const float T = FMath::Clamp(FadeElapsed / FadeDuration, 0.f, 1.f);
			const float SmoothT = T * T * (3.f - 2.f * T);
			const float PrevWeight = 1.f - SmoothT;
			if (PrevWeight > 0.005f)
			{
				FPoseContext PrevPose(Output);
				HistoryPoses[LastHistorySlot].Evaluate_AnyThread(PrevPose);
				if (PrevPose.Pose.GetNumBones() == Output.Pose.GetNumBones())
				{
					BlendTwoPoses(Output, PrevPose, PrevWeight, FadeWeights);
				}
			}
		}

		// Record blended output into alternating history buffer so rapid transitions never snap
		const int32 SaveSlot = 1 - LastHistorySlot;
		if (Output.Pose.GetNumBones() == CachedBoneCount)
		{
			HistoryPoses[SaveSlot].CachePose(Output);
			bHasHistory = true;
		}
	}
};

struct FCrimsonAntlerMothAnimProxy : FAnimInstanceProxy
{
	FCrimsonAntlerMothEvalNode EvalNode;
	FVector PreviousVelocity = FVector::ZeroVector;
	FVector FollowThrough = FVector::ZeroVector;
	float FloorHeight = 0.f;
	bool bSampledFloor = false;

	void UpdateLanding(const UCrimsonAntlerMothAnimInstance& Inst, float Age)
	{
		using S = ECrimsonAntlerMothAnimState;
		const AActor* Owner = Inst.GetOwningActor();
		const USkeletalMeshComponent* Mesh = Inst.GetSkelMeshComponent();
		EvalNode.LandingOffset = FVector::ZeroVector;
		EvalNode.GroundWeight = 0.f;
		if (!Owner || !Mesh || !Owner->GetWorld()) return;

		const auto* Moth = Cast<ACrimsonAntlerMoth>(Owner);
		const float HoverLiftMeshZ = Moth ? Moth->GetAirborneHoverLiftMeshCm() : MothStroke::AirborneHoverLiftMeshCm;
		const float HoverWeight = ComputeMothHoverWeight(Inst.State, Age);
		const float HoverOffsetZ = HoverLiftMeshZ * HoverWeight;
		EvalNode.LandingOffset.Z = HoverOffsetZ;

		const FTransform& Frame = Mesh->GetComponentTransform();
		const float MeshScale = FMath::Max(0.25f, float(Frame.GetScale3D().X));
		const bool bDeath = Inst.State == S::Death;
		const bool bKnockdown = Inst.State == S::Knockdown;
		const bool bRecover = Inst.State == S::KnockdownRecover;
		const bool bDown = Inst.State == S::DownedLoop;
		if (!bDeath) PreviousVelocity = Owner->GetVelocity();
		if (!bDeath && !bKnockdown && !bRecover && !bDown)
		{
			bSampledFloor = false;
			FollowThrough = FVector::ZeroVector;
			return;
		}
		if (Inst.TransitionSerial != EvalNode.SeenTransitionSerial)
		{
			bSampledFloor = false;
			// A lethal hit disables CharacterMovement immediately. Retain the
			// incoming horizontal momentum visually (converted into mesh-local units), without moving the capsule.
			FollowThrough = (bDeath && Age < .18f)
				? (Frame.InverseTransformVectorNoScale(PreviousVelocity).GetClampedToMaxSize2D(260.) / MeshScale)
				: FVector::ZeroVector;
			FollowThrough.Z = 0.;
		}
		if (bDeath && Age < .58f)
		{
			const float T = Age / .58f;
			EvalNode.LandingOffset = FollowThrough * (Age * (1.f-T) * (1.f-T));
			EvalNode.LandingOffset.Z = HoverOffsetZ;
		}
		const float Weight = bDown ? 1.f : bRecover ? 1.f-FMath::SmoothStep(.20f,.51f,Age)
			: bDeath ? FMath::SmoothStep(.22f,.60f,Age) : FMath::SmoothStep(.25f,29.f/60.f,Age);
		if (Weight <= 0.f) return;
		if (!bSampledFloor)
		{
			bSampledFloor = true;
			FloorHeight = 0.f;
			EvalNode.GroundTilt = FQuat::Identity;
			FHitResult Hit;
			const FVector Start = Owner->GetActorLocation();
			const UCapsuleComponent* Cap = Cast<ACharacter>(Owner) ? Cast<ACharacter>(Owner)->GetCapsuleComponent() : nullptr;
			const float HalfH = Cap ? Cap->GetScaledCapsuleHalfHeight() : MothStroke::CapsuleHalfHeight;
			const double TraceDepth = bDeath ? double(HalfH + 380.f) : double(HalfH + 140.f);
			FCollisionQueryParams Params(SCENE_QUERY_STAT(MothLanding), false, Owner);
			FCollisionObjectQueryParams Objects(ECC_WorldStatic);
			Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
			if (Owner->GetWorld()->LineTraceSingleByObjectType(Hit, Start, Start-FVector(0,0, TraceDepth), Objects, Params)
				&& Hit.ImpactNormal.Z >= .65 && !Hit.bStartPenetrating)
			{
				const FVector Up = Frame.InverseTransformVectorNoScale(Hit.ImpactNormal).GetSafeNormal();
				EvalNode.GroundTilt = FQuat::FindBetweenNormals(FVector::UpVector,Up);
				FloorHeight = FMath::Clamp(float(Frame.InverseTransformPosition(Hit.ImpactPoint).Z)+58.3f,
					bDeath ? -120.f : -24.f, 24.f);
			}
		}
		EvalNode.LandingOffset.Z = HoverOffsetZ + FloorHeight * Weight;
		EvalNode.GroundWeight = Weight;
	}


	explicit FCrimsonAntlerMothAnimProxy(UAnimInstance* Instance)
		: FAnimInstanceProxy(Instance)
	{
	}

	virtual FAnimNode_Base* GetCustomRootNode() override { return &EvalNode; }
	virtual void GetCustomNodes(TArray<FAnimNode_Base*>& OutNodes) override
	{
		OutNodes.Add(&EvalNode);
	}

	virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override
	{
		FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);
		const UCrimsonAntlerMothAnimInstance* Inst = Cast<UCrimsonAntlerMothAnimInstance>(InAnimInstance);
		if (!Inst) return;

		EvalNode.CurState = Inst->State;
		EvalNode.FlyAlpha = Inst->FlyAlpha;
		EvalNode.GazeYawDeg = Inst->GazeYawDeg;
		EvalNode.GazePitchDeg = Inst->GazePitchDeg;
		EvalNode.TurnBankRollDeg = Inst->TurnBankRollDeg;
		EvalNode.bProceduralActive = Inst->bProceduralActive;

		EvalNode.IdleEval.SetSequence(Inst->IdleClip);
		EvalNode.IdleEval.SetExplicitTime(Inst->IdleTime);
		EvalNode.FlyEval.SetSequence(Inst->FlyForwardClip);
		EvalNode.FlyEval.SetExplicitTime(Inst->FlyTime);
		EvalNode.PrimaryEval.SetSequence(Inst->PrimaryClip);
		// StateElapsed remains current when offscreen pose evaluation is culled.
		// A returning client must not restart a fall or lag behind the hit clock.
		float Cursor = Inst->PrimaryTime;
		if (const auto* Moth = Cast<ACrimsonAntlerMoth>(Inst->GetOwningActor()))
		{
			const float Length = Inst->GetStateClipLength(Inst->State);
			Cursor = IsMothLoopingPrimaryState(Inst->State) ? FMath::Fmod(Moth->MotionAge(),Length)
				: FMath::Clamp(Moth->MotionAge(),0.f,Length-.001f);
		}
		EvalNode.PrimaryEval.SetExplicitTime(Cursor);
		UpdateLanding(*Inst,Cursor);

		if (Inst->TransitionSerial != EvalNode.SeenTransitionSerial)
		{
			EvalNode.SeenTransitionSerial = Inst->TransitionSerial;
			EvalNode.PendingFadeSeconds = Inst->RequestedBlendSeconds;
			if (Inst->RequestedBlendSeconds <= 0.f) EvalNode.FadeDuration = EvalNode.FadeElapsed = 0.f;
		}
	}
};
} // namespace

UCrimsonAntlerMothAnimInstance::UCrimsonAntlerMothAnimInstance()
{
}

FAnimInstanceProxy* UCrimsonAntlerMothAnimInstance::CreateAnimInstanceProxy()
{
	return new FCrimsonAntlerMothAnimProxy(this);
}

void UCrimsonAntlerMothAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy)
{
	delete InProxy;
}

void UCrimsonAntlerMothAnimInstance::EnsureDefaultClipsLoaded()
{
	if (bDefaultClipsSearched) return;
	bDefaultClipsSearched = true;

	if (!IdleClip)             IdleClip             = TryLoadMothClip(MothIdlePath);
	if (!FlyForwardClip)       FlyForwardClip       = TryLoadMothClip(MothFlyForwardPath);
	if (!HitClip)              HitClip              = TryLoadMothClip(MothHitPath);
	if (!StunClip)             StunClip             = TryLoadMothClip(MothStunPath);
	if (!KnockdownClip)        KnockdownClip        = TryLoadMothClip(MothKnockdownPath);
	if (!DownedLoopClip)       DownedLoopClip       = TryLoadMothClip(MothDownedLoopPath);
	if (!KnockdownRecoverClip) KnockdownRecoverClip = TryLoadMothClip(MothKnockdownRecoverPath);
	if (!AttackDiveClip)       AttackDiveClip       = TryLoadMothClip(MothAttackDivePath);
	if (!AttackWingGustClip)   AttackWingGustClip   = TryLoadMothClip(MothAttackWingGustPath);
	if (!SkillLullabyClip)     SkillLullabyClip     = TryLoadMothClip(MothSkillLullabyPath);
	if (!AttackAntlerRamClip)  AttackAntlerRamClip  = TryLoadMothClip(MothAttackAntlerRamPath);
	if (!AttackMeleeSweepClip) AttackMeleeSweepClip = TryLoadMothClip(MothAttackMeleeSweepPath);
	if (!DeathClip)            DeathClip            = TryLoadMothClip(MothDeathPath);
}

UAnimSequence* UCrimsonAntlerMothAnimInstance::ResolveClipForState(ECrimsonAntlerMothAnimState InState) const
{
	switch (InState)
	{
	case ECrimsonAntlerMothAnimState::Idle:             return IdleClip.Get();
	case ECrimsonAntlerMothAnimState::FlyForward:       return FlyForwardClip ? FlyForwardClip.Get() : IdleClip.Get();
	case ECrimsonAntlerMothAnimState::Hit:              return HitClip ? HitClip.Get() : IdleClip.Get();
	case ECrimsonAntlerMothAnimState::Stun:             return StunClip ? StunClip.Get() : IdleClip.Get();
	case ECrimsonAntlerMothAnimState::Knockdown:        return KnockdownClip ? KnockdownClip.Get() : DeathClip.Get();
	case ECrimsonAntlerMothAnimState::DownedLoop:       return DownedLoopClip ? DownedLoopClip.Get() : KnockdownClip.Get();
	case ECrimsonAntlerMothAnimState::KnockdownRecover: return KnockdownRecoverClip ? KnockdownRecoverClip.Get() : IdleClip.Get();
	case ECrimsonAntlerMothAnimState::AttackDive:       return AttackDiveClip ? AttackDiveClip.Get() : IdleClip.Get();
	case ECrimsonAntlerMothAnimState::AttackWingGust:   return AttackWingGustClip ? AttackWingGustClip.Get() : IdleClip.Get();
	case ECrimsonAntlerMothAnimState::SkillLullaby:     return SkillLullabyClip ? SkillLullabyClip.Get() : IdleClip.Get();
	case ECrimsonAntlerMothAnimState::AttackAntlerRam:  return AttackAntlerRamClip ? AttackAntlerRamClip.Get() : IdleClip.Get();
	case ECrimsonAntlerMothAnimState::AttackMeleeSweep: return AttackMeleeSweepClip ? AttackMeleeSweepClip.Get() : IdleClip.Get();
	case ECrimsonAntlerMothAnimState::Death:            return DeathClip ? DeathClip.Get() : KnockdownClip.Get();
	default:                                            return IdleClip.Get();
	}
}

float UCrimsonAntlerMothAnimInstance::GetStateClipLength(ECrimsonAntlerMothAnimState InState) const
{
	switch (InState)
	{
	case ECrimsonAntlerMothAnimState::Idle:             return SafeMothClipLength(IdleClip, 1.60f);
	case ECrimsonAntlerMothAnimState::FlyForward:       return SafeMothClipLength(FlyForwardClip, 1.20f);
	case ECrimsonAntlerMothAnimState::Hit:              return SafeMothClipLength(HitClip, 0.60f);
	case ECrimsonAntlerMothAnimState::Stun:             return SafeMothClipLength(StunClip, 1.60f);
	case ECrimsonAntlerMothAnimState::Knockdown:        return SafeMothClipLength(KnockdownClip, 1.20f);
	case ECrimsonAntlerMothAnimState::DownedLoop:       return SafeMothClipLength(DownedLoopClip, 1.60f);
	case ECrimsonAntlerMothAnimState::KnockdownRecover: return SafeMothClipLength(KnockdownRecoverClip, 1.40f);
	case ECrimsonAntlerMothAnimState::AttackDive:       return SafeMothClipLength(AttackDiveClip, 1.30f);
	case ECrimsonAntlerMothAnimState::AttackWingGust:   return SafeMothClipLength(AttackWingGustClip, 1.40f);
	case ECrimsonAntlerMothAnimState::SkillLullaby:     return SafeMothClipLength(SkillLullabyClip, 2.00f);
	case ECrimsonAntlerMothAnimState::AttackAntlerRam:  return SafeMothClipLength(AttackAntlerRamClip, 1.20f);
	case ECrimsonAntlerMothAnimState::AttackMeleeSweep: return SafeMothClipLength(AttackMeleeSweepClip, 1.40f);
	case ECrimsonAntlerMothAnimState::Death:            return SafeMothClipLength(DeathClip, 2.00f);
	default:                                            return 1.20f;
	}
}

void UCrimsonAntlerMothAnimInstance::NativeInitializeAnimation()
{
	Super::NativeInitializeAnimation();
	EnsureDefaultClipsLoaded();
	PrimaryClip = ResolveClipForState(State);
}

void UCrimsonAntlerMothAnimInstance::TransitionToState(ECrimsonAntlerMothAnimState NewState, float BlendSeconds, float StartTime)
{
	EnsureDefaultClipsLoaded();
	const bool bBothLoco = IsMothLocomotionState(State) && IsMothLocomotionState(NewState);
	State = NewState;
	PrimaryClip = ResolveClipForState(NewState);
	if (!bBothLoco)
	{
		PrimaryTime = FMath::Max(0.f, StartTime);
		RequestedBlendSeconds = FMath::Clamp(BlendSeconds, 0.f, 0.45f);
		++TransitionSerial;
	}
}

void UCrimsonAntlerMothAnimInstance::UpdateLocomotionMetrics(float EffectiveSpeed2D, float YawRateDegPerSec, bool bChaseIntent, float DeltaSeconds)
{
	CachedSpeed2D = FMath::Max(0.f, EffectiveSpeed2D);
	CachedYawRateDeg = FMath::Clamp(YawRateDegPerSec, -540.f, 540.f);
	const float TargetFlyAlpha = FMath::Clamp((CachedSpeed2D - 40.f) / 220.f, 0.f, 1.f);
	const float InterpSpeed = (TargetFlyAlpha > FlyAlpha) ? 6.5f : 4.8f;
	FlyAlpha = FMath::FInterpTo(FlyAlpha, bChaseIntent ? FMath::Max(TargetFlyAlpha, CachedSpeed2D > 28.f ? 0.25f : 0.f) : TargetFlyAlpha, DeltaSeconds, InterpSpeed);
}

void UCrimsonAntlerMothAnimInstance::SetGazeTargetWorld(bool bHasTarget, const FVector& WorldPoint)
{
	bHasGazeTarget = bHasTarget;
	GazeTargetWorld = WorldPoint;
}

float UCrimsonAntlerMothAnimInstance::WingCyclesPerSecond(float IdleLength, float FlyLength) const
{
	const float FlyRate = FMath::Clamp((0.76f + (CachedSpeed2D / RefFlySpeedCms) * 0.44f) * LocomotionWingRateScale, 0.52f, 0.96f);
	return FMath::Lerp(LocomotionWingRateScale / IdleLength, FlyRate / FlyLength, FlyAlpha);
}

void UCrimsonAntlerMothAnimInstance::NativeUpdateAnimation(float DeltaSeconds)
{
	Super::NativeUpdateAnimation(DeltaSeconds);
	EnsureDefaultClipsLoaded();

	const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.1f);
	const AActor* OwnerActor = GetOwningActor();
	const bool bDedicated = (OwnerActor && OwnerActor->GetNetMode() == NM_DedicatedServer)
		|| IsRunningDedicatedServer()
		|| (OwnerActor && OwnerActor->GetGameInstance() && OwnerActor->GetGameInstance()->IsDedicatedServerInstance());
	bProceduralActive = !bDedicated && !bControlFrozen;

	if (bControlFrozen)
	{
		return;
	}

	const float IdleLen = SafeMothClipLength(IdleClip, 1.5833f);
	const float FlyLen  = SafeMothClipLength(FlyForwardClip, 1.1833f);
	// Allometric giant wingbeat frequency: 5.7m wingspan flaps slower & heavier than 1.9m moth, scaling cleanly with chase speed.

	// Both loops contain four strokes. Mixing independent clocks can cancel
	// opposite wing strokes halfway through acceleration and looks like gliding.
	const float PhaseRate = WingCyclesPerSecond(IdleLen, FlyLen);
	const float Phase = FMath::Fmod(IdleTime/IdleLen + Dt*PhaseRate, 1.f);
	IdleTime = Phase*IdleLen;
	FlyTime = Phase*FlyLen;

	if (!IsMothLocomotionState(State))
	{
		const float PrimLen = GetStateClipLength(State);
		const float ActRate = MothStroke::ActionPlayRate;
		if (IsMothLoopingPrimaryState(State))
		{
			PrimaryTime = FMath::Fmod(PrimaryTime + Dt * ActRate, PrimLen);
		}
		else
		{
			PrimaryTime = FMath::Min(PrimaryTime + Dt * ActRate, FMath::Max(0.f, PrimLen - 0.001f));
		}
	}

	if (!bProceduralActive || !OwnerActor)
	{
		GazeYawDeg = 0.f;
		GazePitchDeg = 0.f;
		TurnBankRollDeg = 0.f;
		return;
	}

	// Weighty aerodynamic wing bank proportional to yaw turn rate & flight speed
	const float SpeedFactor = FMath::Clamp(CachedSpeed2D / 320.f, 0.15f, 1.f);
	const float DesiredBank = FMath::Clamp(CachedYawRateDeg * 0.085f * SpeedFactor, -18.f, 18.f);
	TurnBankRollDeg = FMath::FInterpTo(TurnBankRollDeg, DesiredBank, Dt, 5.2f);

	float DesiredGazeYaw = 0.f;
	float DesiredGazePitch = 0.f;
	if (bHasGazeTarget && IsMothLocomotionState(State))
	{
		const FVector EyeLoc = OwnerActor->GetActorLocation() + FVector(0.f, 0.f, 130.f);
		const FVector LocalDir = OwnerActor->GetActorTransform().InverseTransformVectorNoScale((GazeTargetWorld - EyeLoc).GetSafeNormal());
		const FRotator LocalRot = LocalDir.Rotation();
		if (FMath::Abs(LocalRot.Yaw) < 75.f)
		{
			DesiredGazeYaw = FMath::Clamp(float(LocalRot.Yaw) * 0.35f, -18.f, 18.f);
			DesiredGazePitch = FMath::Clamp(float(LocalRot.Pitch) * 0.30f, -12.f, 12.f);
		}
	}
	GazeYawDeg   = FMath::FInterpTo(GazeYawDeg,   DesiredGazeYaw,   Dt, 5.5f);
	GazePitchDeg = FMath::FInterpTo(GazePitchDeg, DesiredGazePitch, Dt, 5.5f);
}
