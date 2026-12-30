#include "BelltailTrail.h"
#include "BelltailSerpentLord.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"

namespace BelltailJoins
{
	using M = EBelltailMove;
	struct FTiming
	{
		float Front;
		float Rear;
	};

	// All times in real seconds. Tail contact and fang samples remain untouched.
	// The back half can still be settling on a neck-only bite or a shriek.
	FTiming Timing(M From, M To, bool bExtended)
	{
		const bool Travel = From==M::Slither || From==M::IdleToSlither || From==M::SlitherToIdle;
		const bool Heavy = Belltail::IsHeavyStrike(From) || From==M::TailDrum || From==M::SonicShriek;
		const bool Guard = Travel || From==M::Awaken || From==M::Idle || From==M::FangBite || From==M::StunToIdle ||
			From==M::HitReact || From==M::Pushback || From==M::Stun_WeakpointOpen || (Heavy && !bExtended);
		// A control effect can interrupt an airborne hammer. Let the rear resolve
		// separately even if the requested reaction is shorter than a full return.
		if (Heavy && bExtended)
		{
			if (To==M::HitReact) return {.066f,.39f};
			if (To==M::Pushback || To==M::IdleToStun) return {.113f,.42f};
			if (To==M::Death) return {.145f,.47f};
			if (To==M::Stun_WeakpointOpen && From==M::TailDrum) return {.145f,.38f};
			if (To==M::Idle) return {.195f,.485f};
		}
		if (From==M::FangBite && bExtended && To==M::Idle) return {.176f,.285f};
		switch (To)
		{
		case M::Slither:
			return From==M::IdleToSlither ? FTiming{.082f,.14f} : FTiming{.18f,.34f};
		case M::SlitherToIdle: return {.185f,.395f};
		case M::IdleToSlither: return Guard ? FTiming{.135f,.21f} : FTiming{.24f,.55f};
		case M::FangBite: return Guard ? FTiming{.105f,.31f} : FTiming{.16f,.43f};
		// Match the attack's own loading curve. Give the far end longer to
		// relinquish the last pursuit wave, before any active strike sample.
		case M::CoilLunge: return Guard ? FTiming{.11f,.265f} : FTiming{.175f,.40f};
		case M::TailHammerSweep: return Guard ? FTiming{.13f,.255f} : FTiming{.225f,.36f};
		case M::TailGroundSlam: return Guard ? FTiming{.175f,.35f} : FTiming{.275f,.50f};
		case M::SonicShriek: return Guard ? FTiming{.15f,.35f} : FTiming{.205f,.47f};
		case M::TailDrum: return Guard ? FTiming{.16f,.27f} : FTiming{.20f,.33f};
		case M::HitReact: return {.052f,.205f};
		case M::Pushback: return {.089f,.28f};
		case M::Stun_WeakpointOpen: return {.133f,.29f};
		case M::IdleToStun: return {.096f,.24f};
		case M::Stun: return From==M::IdleToStun ? FTiming{.067f,.12f} : FTiming{.15f,.275f};
		case M::StunToIdle: return {.145f,.29f};
		case M::Death: return {.117f,.33f};
		case M::Idle:
			if (From==M::Awaken) return {.105f,.18f};
			if (From==M::HitReact || From==M::Pushback) return {.165f,.295f};
			if (From==M::StunToIdle || From==M::Stun_WeakpointOpen) return {.115f,.19f};
			if (From==M::SlitherToIdle || From==M::FangBite || Heavy) return {.095f,.15f};
			return Guard ? FTiming{.16f,.31f} : FTiming{.275f,.61f};
		default: return {.12f,.19f};
		}
	}
}

void FBelltailTrail::PrepareTransition(ABelltailSerpentLord& Snake, float Dt)
{
	using M = EBelltailMove;
	bValidPose = Snake.bReady && Snake.bPresented && Snake.GetMesh()->GetSkeletalMeshAsset() &&
		Snake.PresentedSerial == Snake.Motion.Serial;
	if (!bValidPose) return;
	Move = Snake.Motion.Move;
	SampleSerial = Snake.Motion.Serial;
	Age = Snake.VisualAge;
	Stamp = Snake.GetWorld()->GetTimeSeconds();
	// Body yaw is authoritative. Drive only the first six cervical joints
	// from its angular velocity and fade the lead before a bite can lock.
	const double Yaw = Snake.GetMesh()->GetComponentRotation().Yaw;
	const double Delta = FMath::FindDeltaAngleDegrees(Heading,Yaw);
	Heading = Yaw;
	const bool Free = Move==M::Idle || Move==M::IdleToSlither || Move==M::SlitherToIdle || Move==M::Slither;
	const bool Reset = EvaluatedAt<0. || Stamp-EvaluatedAt>.25 || FMath::Abs(Delta)>80.;
	if (Reset)
	{
		Look=Bank=Follow=0.;
		Path.Reset();
	}
	if (Dt>UE_SMALL_NUMBER)
	{
		const double YawRate = Free && !Reset ? FMath::Clamp(Delta/Dt,-390.,390.) : 0.;
		const double Desired = FMath::DegreesToRadians(FMath::Clamp(YawRate*.049,-11.,11.));
		Look = FMath::Lerp(Look,Desired,1.-FMath::Exp(-19.*Dt));
		Bank = FMath::Lerp(Bank,-.53*Look,1.-FMath::Exp(-9.*Dt));
		Follow = FMath::Lerp(Follow,Free?1.:0.,1.-FMath::Exp(-17.*Dt));
	}
	if (!Free && Age>=.235f) Look=Bank=Follow=0.;
}

void FBelltailTrail::Apply(FComponentSpacePoseContext& Output)
{
	if (!bValidPose) return;
	auto& Pose = Output.Pose;
	const auto& Bones = Pose.GetPose().GetBoneContainer();
	const int32 Num = Pose.GetPose().GetNumBones();
	const bool Rebind = Bones.GetSerialNumber()!=BoneSerial || Joints.Num()!=Num;
	if (Rebind)
	{
		BoneSerial = Bones.GetSerialNumber();
		Joints.Reset(Num);
		Joints.AddDefaulted(Num);
		// Explicit mesh indices survive compact-pose remapping and lower LODs.
		for (int32 I=0; I<Indices.Num(); ++I)
		{
			const auto Key = Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Indices[I]));
			if (Key.GetInt()==INDEX_NONE) continue;
			auto& J = Joints[Key.GetInt()];
			J.Rear = FMath::SmoothStep(-2.f,16.f,float(I+1));
		}
		for (int32 I=0; I<Cervical.Num(); ++I)
		{
			if (Cervical[I]==INDEX_NONE) continue;
			const auto Key=Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Cervical[I]));
			if (Key.GetInt()==INDEX_NONE) continue;
			constexpr float Weights[]={.08f,.14f,.18f,.23f,.22f,.15f};
			Joints[Key.GetInt()].Neck=Weights[I];
		}
	}
	const float Dt = float(Stamp-EvaluatedAt);
	const bool Fresh = Rebind || EvaluatedAt<0. || Dt<0.f || Dt>.25f;
	const bool Change = SampleSerial!=EvaluatedSerial || PreviousMove!=Move;
	if (Fresh)
	{
		FrontTime = RearTime = PriorDt = 0.f;
	}
	else if (Change)
	{
		const auto Timing = BelltailJoins::Timing(PreviousMove,Move,bHeavyExtended);
		FrontTime = Timing.Front;
		RearTime = Timing.Rear;
		// Start from the last displayed pose on an ordinary delayed packet, but
		// compress the remaining fade instead of delaying a gameplay marker.
		// Reserve part of the fade for late packets. Starting in the last
		// millisecond of a short reaction used to collapse its blend to one tick.
		StartAge = FMath::Clamp(Age-Dt,0.f,FMath::Min(.14f,.52f*FrontTime));
	}
	const float Elapsed = FMath::Max(0.f,Age-StartAge);
	const float Carry = Elapsed*FMath::Exp(-Elapsed/.067f);
	const bool bAdvance = Fresh || Change || Dt>UE_SMALL_NUMBER;
	// Collect locals before writing any parent transform.
	for (const FCompactPoseBoneIndex Key : Pose.GetPose().ForEachBoneIndex())
		Joints[Key.GetInt()].Sample = Pose.GetLocalSpaceTransform(Key);

	const bool bWrite = Age<RearTime || (FMath::Abs(Look)+FMath::Abs(Bank))*Follow>.0001;
	for (const FCompactPoseBoneIndex Key : Pose.GetPose().ForEachBoneIndex())
	{
		auto& J = Joints[Key.GetInt()];
		if (Change && !Fresh)
		{
			J.Source = J.Last;
			J.Drift = J.Spin = FVector::ZeroVector;
			if (PriorDt>.001f && PriorDt<.11f)
			{
				FQuat Delta = J.Last.GetRotation()*J.Older.GetRotation().Inverse();
				if (Delta.W<0.) Delta = Delta * -1.;
				J.Spin = (Delta.ToRotationVector()/PriorDt).GetClampedToMaxSize(2.4);
				J.Drift = ((J.Last.GetLocation()-J.Older.GetLocation())/PriorDt).GetClampedToMaxSize(210.);
				J.Drift.Z = FMath::Clamp(J.Drift.Z,-28.,28.);
			}
		}
		FTransform Local = J.Sample;
		if (bWrite)
		{
			const auto Parent = Bones.GetParentBoneIndex(Key);
			const FTransform ParentPose = Parent==INDEX_NONE ? FTransform::Identity : Pose.GetComponentSpaceTransform(Parent);
			if (J.Neck>0.f && Follow>0.)
			{
				const FVector Up = ParentPose.InverseTransformVectorNoScale(FVector::UpVector);
				const FVector Forward = ParentPose.InverseTransformVectorNoScale(FVector::RightVector);
				const double Share=Follow*J.Neck;
				Local.SetRotation((FQuat(Up,Look*Share)*FQuat(Forward,Bank*Share)*Local.GetRotation()).GetNormalized());
			}
			const float End = FMath::Lerp(FrontTime,RearTime,J.Rear);
			if (Age<End)
			{
				// A stop must not align the entire tail to the straight-ahead
				// first sample. Distal links begin to relax after the collar.
				const float Delay = FMath::Min(.073f,(End-StartAge)*.21f)*J.Rear;
				const float Alpha = FMath::SmoothStep(StartAge+Delay,End,Age);
				const FQuat Continued = FQuat::MakeFromRotationVector(J.Spin*Carry)*J.Source.GetRotation();
				Local.SetRotation(FQuat::Slerp(Continued,Local.GetRotation(),Alpha).GetNormalized());
				Local.SetLocation(FMath::Lerp(J.Source.GetLocation()+J.Drift*Carry,Local.GetLocation(),Alpha));
			}
			Pose.SetComponentSpaceTransform(Key,Local*ParentPose);
		}
		if (bAdvance)
		{
			J.Older = Fresh ? Local : J.Last;
			J.Last = Local;
		}
	}
	// Apply once, after the local-space join. Cached locals do not contain
	// the previous path offset, so a flip back to travel cannot double it.
	ApplyPath(Output);
	if (bAdvance) PriorDt = Fresh ? 0.f : Dt;
	EvaluatedAt = Stamp;
	EvaluatedSerial = SampleSerial;
	PreviousMove = Move;
	bHeavyExtended = Move==EBelltailMove::FangBite ? Age<.85f :
		(Belltail::IsHeavyStrike(Move) || Move==EBelltailMove::TailDrum ||
		Move==EBelltailMove::SonicShriek) && Weight<.95f;
}
