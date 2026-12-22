#include "MonsterRagdollPhysics.h"
#include "HumanoidRagdollBudget.h"
#include "MonsterCorpseMeshComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterAIController.h"
#include "Animation/AnimSequence.h"
#include "Animation/PoseSnapshot.h"
#include "Animation/Skeleton.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HAL/IConsoleManager.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Physics/PhysicsInterfaceCore.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/ConstraintDrives.h"
#include "PhysicsEngine/ConstraintInstance.h"
#include "PhysicsEngine/SkeletalBodySetup.h"

namespace
{
TAutoConsoleVariable<int32> CVarRagdollMuscleDecay(
    TEXT("fps.Monster.RagdollMuscleDecay"), 1,
    TEXT("Scheme C native Chaos decaying SLERP muscle-tone ragdoll (1=ON, 0=Legacy limp A/B compare)."),
    ECVF_Default);

TAutoConsoleVariable<float> CVarRagdollMuscleDecaySeconds(
    TEXT("fps.Monster.RagdollMuscleDecaySeconds"), 0.48f,
    TEXT("Duration (seconds) for active SLERP muscle stiffness to decay from 100% to 0%."),
    ECVF_Default);

TAutoConsoleVariable<float> CVarRagdollMuscleStiffnessScale(
    TEXT("fps.Monster.RagdollMuscleStiffnessScale"), 1.0f,
    TEXT("Global multiplier on Scheme C initial SLERP muscle stiffness."),
    ECVF_Default);

TAutoConsoleVariable<float> CVarRagdollPassiveDampingScale(
    TEXT("fps.Monster.RagdollPassiveDampingScale"), 1.0f,
    TEXT("Global multiplier on Scheme C passive tendon SLERP velocity damping."),
    ECVF_Default);

enum class EMuscleJointTier : uint8 { Core, Proximal, Distal };

EMuscleJointTier ClassifyJointTier(FName ChildBoneName)
{
    const FString S = ChildBoneName.ToString().ToLower();
    if (S.Contains(TEXT("spine")) || S == TEXT("hips") || S == TEXT("pelvis") || S.Contains(TEXT("chest")) || S.Contains(TEXT("torso")))
        return EMuscleJointTier::Core;
    if (S.Contains(TEXT("upleg")) || S.Contains(TEXT("thigh")) || S.Contains(TEXT("upperarm")) ||
        S.Contains(TEXT("shoulder")) || S.Contains(TEXT("clavicle")) ||
        S.Contains(TEXT("front_upper")) || S.Contains(TEXT("front_scapula")) ||
        S == TEXT("leftarm") || S == TEXT("rightarm"))
        return EMuscleJointTier::Proximal;
    return EMuscleJointTier::Distal;
}

float AnatomicalMassWeight(FName BoneName)
{
    const FString S = BoneName.ToString().ToLower();
    if (S.Contains(TEXT("root"))) return 1.5f;
    if (S == TEXT("pelvis") || S == TEXT("hips")) return 16.f;
    if (S == TEXT("chest")) return 15.f;
    if (S.Contains(TEXT("spine"))) return 11.f;
    if (S.Contains(TEXT("head"))) return 5.5f;
    if (S.Contains(TEXT("antler")) || S.Contains(TEXT("brazier"))) return 4.2f;
    if (S.Contains(TEXT("medallion"))) return 1.6f;
    if (S.Contains(TEXT("neck"))) return 2.4f;
    if (S.Contains(TEXT("thigh")) || S.Contains(TEXT("upleg")) || S.Contains(TEXT("front_upper"))) return 8.0f;
    if (S.Contains(TEXT("upperarm"))) return 5.5f;
    if (S.Contains(TEXT("calf")) || S.Contains(TEXT("shin")) || S.EndsWith(TEXT("leg"))) return 4.2f;
    if (S.Contains(TEXT("cannon")) || S.Contains(TEXT("hock"))) return 2.4f;
    if (S.Contains(TEXT("hand"))) return 1.4f;
    if (S.Contains(TEXT("tail"))) return 1.1f;
    if (S.Contains(TEXT("foot")) || S.Contains(TEXT("hoof"))) return 2.0f;
    if (S.Contains(TEXT("lowerarm")) || S.Contains(TEXT("forearm"))) return 3.2f;
    return 3.8f;
}

bool IsJointLockedOrContainer(const FConstraintInstance* Joint, FName ContainerBone)
{
    if (!Joint) return true;
    if (!ContainerBone.IsNone() && (Joint->ConstraintBone1 == ContainerBone || Joint->ConstraintBone2 == ContainerBone))
        return true;
    return Joint->GetAngularSwing1Motion() == ACM_Locked
        || Joint->GetAngularSwing2Motion() == ACM_Locked
        || Joint->GetAngularTwistMotion() == ACM_Locked;
}

FTransform SampleClipBoneComponentSpace(const UAnimSequence* Clip, FName BoneName, float TimeSeconds)
{
    FTransform Out = FTransform::Identity;
    if (!Clip || !Clip->GetSkeleton()) return Out;
    const FReferenceSkeleton& Ref = Clip->GetSkeleton()->GetReferenceSkeleton();
    const FAnimExtractContext ExtractCtx(static_cast<double>(TimeSeconds), false);
    for (int32 Idx = Ref.FindBoneIndex(BoneName); Idx != INDEX_NONE; Idx = Ref.GetParentIndex(Idx))
    {
        FTransform Local;
        Clip->GetBoneTransform(Local, FSkeletonPoseBoneIndex(Idx), ExtractCtx, false);
        Out *= Local;
    }
    return Out;
}
} // namespace

namespace MonsterRagdollPhysics
{
bool IsMuscleDecayEnabled()
{
    return CVarRagdollMuscleDecay.GetValueOnGameThread() != 0;
}

EMonsterRagdollHitZone ClassifyHitZone(FName HitBoneName)
{
    if (HitBoneName.IsNone()) return EMonsterRagdollHitZone::Default;
    const FString S = HitBoneName.ToString().ToLower();
    if (S.Contains(TEXT("head")) || S.Contains(TEXT("neck")) || S.Contains(TEXT("helmet")) || S.Contains(TEXT("lantern")))
        return EMonsterRagdollHitZone::Head;
    if (S.Contains(TEXT("leg")) || S.Contains(TEXT("thigh")) || S.Contains(TEXT("calf")) ||
        S.Contains(TEXT("foot")) || S.Contains(TEXT("toe")))
        return EMonsterRagdollHitZone::LowerBody;
    if (S.StartsWith(TEXT("left")) || S.EndsWith(TEXT("_l")))
        return EMonsterRagdollHitZone::LeftFlank;
    if (S.StartsWith(TEXT("right")) || S.EndsWith(TEXT("_r")))
        return EMonsterRagdollHitZone::RightFlank;
    return EMonsterRagdollHitZone::Default;
}

FMonsterRagdollTuningProfile MakeMinerCorpseProfile(float TotalMassKg)
{
    FMonsterRagdollTuningProfile P;
    P.bEnableMuscleDecay = IsMuscleDecayEnabled();
    P.bMinerAnatomicalLimits = true;
    P.bWitchRobeLimits = false;
    P.TotalMassKg = FMath::Clamp(TotalMassKg, 45.f, 260.f);
    // Heavy hunched hulks (Foreman 185kg / SupportBeamBrute 170kg) use shorter, softer core hold so
    // forward-leaning death handoffs uncurl flat onto the ground instead of locking into a hunched ball.
    const bool bHeavyHulk = P.TotalMassKg >= 140.f;
    P.LinearDamping = bHeavyHulk ? 0.78f : 0.72f;
    P.TorsoAngularDamping = bHeavyHulk ? 2.8f : 2.6f;
    P.LimbAngularDamping = bHeavyHulk ? 2.2f : 2.0f;
    P.MaxAngularVelocityRad = bHeavyHulk ? 6.8f : 7.5f;
    P.MaxDepenetrationVelocity = 58.f;
    P.PositionSolverIterations = 20;
    P.VelocitySolverIterations = 10;
    const float BaseDecay = FMath::Clamp(CVarRagdollMuscleDecaySeconds.GetValueOnGameThread(), 0.12f, 1.25f);
    P.MuscleDecaySeconds = bHeavyHulk ? FMath::Min(BaseDecay, 0.28f) : BaseDecay;
    P.PassiveDampFadeStart = P.MuscleDecaySeconds + 0.12f;
    P.PassiveDampFadeEnd = P.MuscleDecaySeconds + 0.85f;
    P.CoreStiffness = bHeavyHulk ? 62.f : 115.f;
    P.CoreDamping = bHeavyHulk ? 16.f : 23.f;
    P.ProximalStiffness = bHeavyHulk ? 42.f : 68.f;
    P.ProximalDamping = bHeavyHulk ? 13.f : 16.f;
    P.DistalStiffness = bHeavyHulk ? 28.f : 40.f;
    P.DistalDamping = 12.f;
    P.PassiveTendonDamping = bHeavyHulk ? 5.5f : 6.0f;
    P.ResidualFloorDamping = 4.5f;
    P.LinearProjectionAlpha = 0.25f;
    P.AngularProjectionAlpha = 0.22f;
    P.LinearProjectionToleranceCm = 1.8f;
    P.AngularProjectionToleranceDeg = 10.f;
    return P;
}

FMonsterRagdollTuningProfile MakeHumanoidCorpseProfile(float TotalMassKg, bool bWitchRobe)
{
    FMonsterRagdollTuningProfile P = MakeMinerCorpseProfile(TotalMassKg);
    P.bMinerAnatomicalLimits = false;
    P.bWitchRobeLimits = bWitchRobe;
    if (bWitchRobe)
    {
        // Witch robe corpse drapes gently with lighter distal tone and slightly faster decay.
        P.CoreStiffness = 90.f;
        P.CoreDamping = 20.f;
        P.ProximalStiffness = 52.f;
        P.DistalStiffness = 30.f;
        P.MuscleDecaySeconds = FMath::Min(P.MuscleDecaySeconds, 0.38f);
        P.PassiveDampFadeStart = P.MuscleDecaySeconds + 0.10f;
        P.PassiveDampFadeEnd = P.MuscleDecaySeconds + 0.75f;
    }
    return P;
}

FMonsterRagdollTuningProfile MakeResearcherCorpseProfile()
{
    FMonsterRagdollTuningProfile P = MakeHumanoidCorpseProfile(68.f, false);
    P.LinearDamping = 0.62f;
    P.TorsoAngularDamping = 2.3f;
    P.LimbAngularDamping = 1.85f;
    P.MaxAngularVelocityRad = 7.5f;
    P.MaxDepenetrationVelocity = 85.f;
    P.MuscleDecaySeconds = FMath::Min(P.MuscleDecaySeconds, 0.42f);
    P.PassiveDampFadeStart = P.MuscleDecaySeconds + 0.12f;
    P.PassiveDampFadeEnd = P.MuscleDecaySeconds + 0.80f;
    P.CoreStiffness = 105.f;
    P.CoreDamping = 21.f;
    P.ProximalStiffness = 62.f;
    P.ProximalDamping = 15.f;
    P.DistalStiffness = 36.f;
    P.DistalDamping = 11.f;
    P.PassiveTendonDamping = 5.8f;
    P.ResidualFloorDamping = 4.2f;
    P.LinearProjectionAlpha = 0.22f;
    P.AngularProjectionAlpha = 0.22f;
    P.LinearProjectionToleranceCm = 2.0f;
    P.AngularProjectionToleranceDeg = 10.f;
    return P;
}

FMonsterRagdollTuningProfile MakeKnightCorpseProfile()
{
    FMonsterRagdollTuningProfile P = MakeHumanoidCorpseProfile(110.f, false);
    P.LinearDamping = 0.68f;
    P.TorsoAngularDamping = 2.6f;
    P.LimbAngularDamping = 2.0f;
    P.MaxAngularVelocityRad = 7.5f;
    P.MaxDepenetrationVelocity = 85.f;
    P.MuscleDecaySeconds = FMath::Min(P.MuscleDecaySeconds, 0.45f);
    P.PassiveDampFadeStart = P.MuscleDecaySeconds + 0.12f;
    P.PassiveDampFadeEnd = P.MuscleDecaySeconds + 0.85f;
    P.CoreStiffness = 115.f;
    P.CoreDamping = 23.f;
    P.ProximalStiffness = 68.f;
    P.ProximalDamping = 16.f;
    P.DistalStiffness = 40.f;
    P.DistalDamping = 12.f;
    P.PassiveTendonDamping = 6.2f;
    P.ResidualFloorDamping = 4.5f;
    P.LinearProjectionAlpha = 0.22f;
    P.AngularProjectionAlpha = 0.22f;
    P.LinearProjectionToleranceCm = 2.0f;
    P.AngularProjectionToleranceDeg = 10.f;
    return P;
}

FMonsterRagdollTuningProfile MakeJuggernautCorpseProfile()
{
    FMonsterRagdollTuningProfile P = MakeHumanoidCorpseProfile(450.f, false);
    // Standing 500 kg iron colossus needs crisp overturning fall before heavy iron rest damping engages.
    P.LinearDamping = 0.24f;
    P.TorsoAngularDamping = 0.90f;
    P.LimbAngularDamping = 0.80f;
    P.MaxAngularVelocityRad = 6.5f;
    P.MaxDepenetrationVelocity = 70.f;
    P.MuscleDecaySeconds = FMath::Min(P.MuscleDecaySeconds, 0.28f);
    P.PassiveDampFadeStart = P.MuscleDecaySeconds + 0.12f;
    P.PassiveDampFadeEnd = P.MuscleDecaySeconds + 0.85f;
    P.CoreStiffness = 58.f;
    P.CoreDamping = 14.f;
    P.ProximalStiffness = 42.f;
    P.ProximalDamping = 12.f;
    P.DistalStiffness = 28.f;
    P.DistalDamping = 9.f;
    P.PassiveTendonDamping = 2.8f;
    P.ResidualFloorDamping = 2.4f;
    P.LinearProjectionAlpha = 0.35f;
    // Keep AngularProjectionAlpha=0 for Juggernaut: its corpse PA authors soft shoulder/elbow limits (42/38 deg)
    // that must yield under 500 kg boiler weight instead of turning the iron arms into rigid push-up crutches!
    P.AngularProjectionAlpha = 0.0f;
    P.LinearProjectionToleranceCm = 1.8f;
    P.AngularProjectionToleranceDeg = 180.f;
    return P;
}

FMonsterRagdollTuningProfile MakeQuadrupedLordCorpseProfile(float TotalMassKg)
{
    FMonsterRagdollTuningProfile P = MakeHumanoidCorpseProfile(FMath::Clamp(TotalMassKg, 120.f, 360.f), false);
    // Monumental quadruped Lord (240 kg AshenHornbearer): weighty overturning collapse that settles FLUSH onto ground/slopes.
    // Keep AngularProjectionAlpha=0 so the 4 long quadruped legs yield naturally under 240 kg gravity instead of locking
    // into rigid push-up crutches that float the ribcage above terrain!
    P.TotalMassKg = FMath::Clamp(TotalMassKg, 120.f, 360.f);
    P.LinearDamping = 0.28f;
    P.TorsoAngularDamping = 1.15f;
    P.LimbAngularDamping = 0.95f;
    P.MaxAngularVelocityRad = 6.8f;
    P.MaxDepenetrationVelocity = 64.f;
    P.PositionSolverIterations = 20;
    P.VelocitySolverIterations = 10;
    const float BaseDecay = FMath::Clamp(CVarRagdollMuscleDecaySeconds.GetValueOnGameThread(), 0.12f, 1.25f);
    P.MuscleDecaySeconds = FMath::Min(BaseDecay, 0.24f);
    P.PassiveDampFadeStart = P.MuscleDecaySeconds + 0.10f;
    P.PassiveDampFadeEnd = P.MuscleDecaySeconds + 0.75f;
    P.CoreStiffness = 48.f;
    P.CoreDamping = 13.f;
    P.ProximalStiffness = 30.f;
    P.ProximalDamping = 10.f;
    P.DistalStiffness = 18.f;
    P.DistalDamping = 8.f;
    P.PassiveTendonDamping = 3.2f;
    P.ResidualFloorDamping = 2.4f;
    P.LinearProjectionAlpha = 0.28f;
    P.AngularProjectionAlpha = 0.0f;
    P.LinearProjectionToleranceCm = 1.8f;
    P.AngularProjectionToleranceDeg = 180.f;
    return P;
}

FMonsterRagdollTuningProfile MakeCanineCorpseProfile(float TotalMassKg)
{
    FMonsterRagdollTuningProfile P = MakeQuadrupedLordCorpseProfile(FMath::Clamp(TotalMassKg, 28.f, 110.f));
    // Athletic 52 kg Forest Wolf: crisp living collapse -> rapid 0.18s muscle-tone decay -> 100% gravity limp drape onto ground/slopes!
    P.TotalMassKg = FMath::Clamp(TotalMassKg, 28.f, 110.f);
    P.LinearDamping = 0.24f;
    P.TorsoAngularDamping = 0.85f;
    P.LimbAngularDamping = 0.62f;
    P.MaxAngularVelocityRad = 7.0f;
    P.MaxDepenetrationVelocity = 58.f;
    const float BaseDecay = FMath::Clamp(CVarRagdollMuscleDecaySeconds.GetValueOnGameThread(), 0.12f, 1.25f);
    P.MuscleDecaySeconds = FMath::Min(BaseDecay, 0.18f);
    P.PassiveDampFadeStart = P.MuscleDecaySeconds + 0.08f;
    P.PassiveDampFadeEnd = P.MuscleDecaySeconds + 0.65f;
    P.CoreStiffness = 38.f;
    P.CoreDamping = 9.f;
    P.ProximalStiffness = 22.f;
    P.ProximalDamping = 7.f;
    P.DistalStiffness = 12.f;
    P.DistalDamping = 5.f;
    P.PassiveTendonDamping = 2.0f;
    P.ResidualFloorDamping = 1.6f;
    P.LinearProjectionAlpha = 0.28f;
    P.AngularProjectionAlpha = 0.0f;
    P.LinearProjectionToleranceCm = 1.6f;
    P.AngularProjectionToleranceDeg = 180.f;
    return P;
}

UPhysicalMaterial* GetDeadWeightPhysicalMaterial()
{
    static TWeakObjectPtr<UPhysicalMaterial> CachedMat;
    if (UPhysicalMaterial* Existing = CachedMat.Get())
        return Existing;

    UPhysicalMaterial* Mat = NewObject<UPhysicalMaterial>(GetTransientPackage(), NAME_None, RF_Transient);
    if (!Mat) return nullptr;
    Mat->AddToRoot();
    // Dead-weight contact: high floor grip, near-zero bounce, prompt Chaos sleep.
    Mat->Friction = 0.85f;
    Mat->StaticFriction = 0.92f;
    Mat->bOverrideFrictionCombineMode = true;
    Mat->FrictionCombineMode = EFrictionCombineMode::Max;
    Mat->Restitution = 0.02f;
    Mat->bOverrideRestitutionCombineMode = true;
    Mat->RestitutionCombineMode = EFrictionCombineMode::Min;
    Mat->SleepLinearVelocityThreshold = 8.f;
    Mat->SleepAngularVelocityThreshold = 0.25f;
    Mat->SleepCounterThreshold = 6;
    CachedMat = Mat;
    return Mat;
}

void ApplyCorpsePhysicsTuning(USkeletalMeshComponent* Mesh, FName AnchorBone,
    const FMonsterRagdollTuningProfile& Profile, FMonsterMuscleDecayState& OutDecayState)
{
    OutDecayState = FMonsterMuscleDecayState{};
    if (!Mesh) return;

    const FName Container = ContainerRoot(Mesh, AnchorBone);
    float WeightSum = 0.f;
    for (const FBodyInstance* Body : Mesh->Bodies)
    {
        if (Body && Body->BodySetup.IsValid())
            WeightSum += AnatomicalMassWeight(Body->BodySetup->BoneName);
    }

    UPhysicalMaterial* DeadWeightMat = GetDeadWeightPhysicalMaterial();
    for (FBodyInstance* Body : Mesh->Bodies)
    {
        if (!Body || !Body->BodySetup.IsValid()) continue;
        const FName Bone = Body->BodySetup->BoneName;
        const FString Lower = Bone.ToString().ToLower();
        const bool bTorso = (Bone == AnchorBone) || Lower.Contains(TEXT("spine")) || Lower == TEXT("hips") || Lower == TEXT("pelvis");

        Body->SetMassOverride(Profile.TotalMassKg * AnatomicalMassWeight(Bone) / FMath::Max(1.f, WeightSum), true);
        if (DeadWeightMat && Bone != Container)
        {
            Body->SetPhysMaterialOverride(DeadWeightMat);
        }
        Body->LinearDamping = Profile.LinearDamping;
        Body->AngularDamping = bTorso ? Profile.TorsoAngularDamping : Profile.LimbAngularDamping;
        Body->UpdateDampingProperties();
        Body->SetMaxAngularVelocityInRadians(Profile.MaxAngularVelocityRad, false);
        Body->SetMaxDepenetrationVelocity(Profile.MaxDepenetrationVelocity);
        Body->SetPositionSolverIterationCount(Profile.PositionSolverIterations);
        Body->SetVelocitySolverIterationCount(Profile.VelocitySolverIterations);
        Body->SetUseCCD(Bone != Container);
    }

    const float StiffScale = FMath::Clamp(CVarRagdollMuscleStiffnessScale.GetValueOnGameThread(), 0.f, 3.f);
    const float DampScale = FMath::Clamp(CVarRagdollPassiveDampingScale.GetValueOnGameThread(), 0.1f, 3.f);

    OutDecayState.ContainerBone = Container;
    OutDecayState.DecaySeconds = FMath::Max(0.05f, Profile.MuscleDecaySeconds);
    OutDecayState.PassiveFadeStart = FMath::Max(OutDecayState.DecaySeconds, Profile.PassiveDampFadeStart);
    OutDecayState.PassiveFadeEnd = FMath::Max(OutDecayState.PassiveFadeStart + 0.15f, Profile.PassiveDampFadeEnd);
    OutDecayState.CoreStiffness = Profile.CoreStiffness * StiffScale;
    OutDecayState.CoreDamping = Profile.CoreDamping * DampScale;
    OutDecayState.ProximalStiffness = Profile.ProximalStiffness * StiffScale;
    OutDecayState.ProximalDamping = Profile.ProximalDamping * DampScale;
    OutDecayState.DistalStiffness = Profile.DistalStiffness * StiffScale;
    OutDecayState.DistalDamping = Profile.DistalDamping * DampScale;
    OutDecayState.PassiveTendonDamping = Profile.PassiveTendonDamping * DampScale;
    OutDecayState.ResidualFloorDamping = Profile.ResidualFloorDamping * DampScale;
    OutDecayState.bEnabled = Profile.bEnableMuscleDecay;

    for (FConstraintInstance* Joint : Mesh->Constraints)
    {
        if (!Joint) continue;
        const FString ChildLower = Joint->ConstraintBone1.ToString().ToLower();
        const bool bLockedOrContainer = IsJointLockedOrContainer(Joint, Container);

        // Apply safe anatomical corpse limits BEFORE projection & SLERP drive setup.
        if (!bLockedOrContainer)
        {
            if (Profile.bWitchRobeLimits)
            {
                if (ChildLower.StartsWith(TEXT("spine")))
                {
                    Joint->SetAngularSwing1Limit(ACM_Limited, 36.f);
                    Joint->SetAngularSwing2Limit(ACM_Limited, 30.f);
                    Joint->SetAngularTwistLimit(ACM_Limited, 22.f);
                }
                else if (ChildLower.StartsWith(TEXT("upperarm")))
                {
                    Joint->SetAngularSwing1Limit(ACM_Limited, 88.f);
                    Joint->SetAngularSwing2Limit(ACM_Limited, 68.f);
                    Joint->SetAngularTwistLimit(ACM_Limited, 50.f);
                }
                else if (ChildLower.StartsWith(TEXT("lowerarm")))
                {
                    Joint->SetAngularSwing1Limit(ACM_Limited, 102.f);
                    Joint->SetAngularSwing2Limit(ACM_Limited, 12.f);
                    Joint->SetAngularTwistLimit(ACM_Limited, 20.f);
                }
                else if (ChildLower.StartsWith(TEXT("hand")))
                {
                    Joint->SetAngularSwing1Limit(ACM_Limited, 32.f);
                    Joint->SetAngularSwing2Limit(ACM_Limited, 26.f);
                    Joint->SetAngularTwistLimit(ACM_Limited, 22.f);
                }
            }
            else if (Profile.bMinerAnatomicalLimits)
            {
                // Preserve human anatomy: NEVER widen 3 spine segments to 96° accordion folds
                // or widen hips past backward hyperextension (-44°) or dislocate shoulders behind back!
                // One-way knees (LeftLeg/RightLeg) and elbows (ForeArm) keep their exact asymmetric PhysicsAsset hinges.
                if (ChildLower.StartsWith(TEXT("spine")))
                {
                    Joint->SetAngularSwing1Limit(ACM_Limited, 20.f);
                    Joint->SetAngularSwing2Limit(ACM_Limited, 15.f);
                    Joint->SetAngularTwistLimit(ACM_Limited, 12.f);
                }
                else if (ChildLower == TEXT("leftarm") || ChildLower == TEXT("rightarm"))
                {
                    Joint->SetAngularSwing1Limit(ACM_Limited, 68.f);
                    Joint->SetAngularSwing2Limit(ACM_Limited, 48.f);
                    Joint->SetAngularTwistLimit(ACM_Limited, 32.f);
                }
                else if (ChildLower.Contains(TEXT("upleg")))
                {
                    Joint->SetAngularSwing1Limit(ACM_Limited, 52.f);
                    Joint->SetAngularSwing2Limit(ACM_Limited, 24.f);
                    Joint->SetAngularTwistLimit(ACM_Limited, 18.f);
                }
            }
        }

        // Enable BOTH linear & angular Chaos projection so limbs stay sewn AND never blow through one-way hinges!
        Joint->SetProjectionParams(
            true,
            Profile.LinearProjectionAlpha,
            bLockedOrContainer ? 0.f : Profile.AngularProjectionAlpha,
            Profile.LinearProjectionToleranceCm,
            bLockedOrContainer ? 180.f : Profile.AngularProjectionToleranceDeg);
        Joint->SetShockPropagationParams(false, 0.f);

        Joint->SetOrientationDriveTwistAndSwing(false, false);
        Joint->SetAngularVelocityDriveTwistAndSwing(false, false);
        Joint->SetLinearPositionDrive(false, false, false);
        Joint->SetLinearVelocityDrive(false, false, false);

        if (bLockedOrContainer || !Profile.bEnableMuscleDecay)
        {
            Joint->SetOrientationDriveSLERP(false);
            Joint->SetAngularVelocityDriveSLERP(false);
            continue;
        }

        // Clamp drive target strictly inside anatomical limits (UE 5.8 native Chaos guard against limit/motor fighting!).
        Joint->ProfileInstance.AngularDrive.LimitViolationResponse = EAngularDriveLimitViolationResponse::ClampExact;
        Joint->SetAngularDriveMode(EAngularDriveMode::SLERP);
        Joint->SetAngularDriveAccelerationMode(true);
        Joint->SetOrientationDriveSLERP(true);
        Joint->SetAngularVelocityDriveSLERP(true);
        Joint->SetAngularVelocityTarget(FVector::ZeroVector);

        const EMuscleJointTier Tier = ClassifyJointTier(Joint->ConstraintBone1);
        float InitStiff = OutDecayState.DistalStiffness;
        float InitDamp = OutDecayState.DistalDamping;
        if (Tier == EMuscleJointTier::Core)
        {
            InitStiff = OutDecayState.CoreStiffness;
            InitDamp = OutDecayState.CoreDamping;
        }
        else if (Tier == EMuscleJointTier::Proximal)
        {
            InitStiff = OutDecayState.ProximalStiffness;
            InitDamp = OutDecayState.ProximalDamping;
        }
        Joint->SetAngularDriveParams(InitStiff, InitDamp, 0.f);
    }
}

void ApplyJointMuscleDecayOnly(USkeletalMeshComponent* Mesh, FName AnchorBone,
    const FMonsterRagdollTuningProfile& Profile, FMonsterMuscleDecayState& OutDecayState,
    bool bDisableLegLinearProjection, TFunctionRef<bool(FName)> ShouldDriveChildBone)
{
    OutDecayState = FMonsterMuscleDecayState{};
    if (!Mesh) return;

    const FName Container = ContainerRoot(Mesh, AnchorBone);
    const float StiffScale = FMath::Clamp(CVarRagdollMuscleStiffnessScale.GetValueOnGameThread(), 0.f, 3.f);
    const float DampScale = FMath::Clamp(CVarRagdollPassiveDampingScale.GetValueOnGameThread(), 0.1f, 3.f);

    OutDecayState.ContainerBone = Container;
    OutDecayState.DecaySeconds = FMath::Max(0.05f, Profile.MuscleDecaySeconds);
    OutDecayState.PassiveFadeStart = FMath::Max(OutDecayState.DecaySeconds, Profile.PassiveDampFadeStart);
    OutDecayState.PassiveFadeEnd = FMath::Max(OutDecayState.PassiveFadeStart + 0.15f, Profile.PassiveDampFadeEnd);
    OutDecayState.CoreStiffness = Profile.CoreStiffness * StiffScale;
    OutDecayState.CoreDamping = Profile.CoreDamping * DampScale;
    OutDecayState.ProximalStiffness = Profile.ProximalStiffness * StiffScale;
    OutDecayState.ProximalDamping = Profile.ProximalDamping * DampScale;
    OutDecayState.DistalStiffness = Profile.DistalStiffness * StiffScale;
    OutDecayState.DistalDamping = Profile.DistalDamping * DampScale;
    OutDecayState.PassiveTendonDamping = Profile.PassiveTendonDamping * DampScale;
    OutDecayState.ResidualFloorDamping = Profile.ResidualFloorDamping * DampScale;
    OutDecayState.bEnabled = Profile.bEnableMuscleDecay;

    for (FConstraintInstance* Joint : Mesh->Constraints)
    {
        if (!Joint) continue;
        const FName ChildBone = Joint->ConstraintBone1;
        const FString ChildLower = ChildBone.ToString().ToLower();
        const bool bLockedOrContainer = IsJointLockedOrContainer(Joint, Container);
        const bool bDrive = !bLockedOrContainer && Profile.bEnableMuscleDecay && ShouldDriveChildBone(ChildBone);

        const bool bLegJoint = ChildLower.StartsWith(TEXT("thigh")) || ChildLower.StartsWith(TEXT("calf")) ||
            ChildLower.StartsWith(TEXT("foot")) || ChildLower.Contains(TEXT("upleg")) || ChildLower.EndsWith(TEXT("leg"));
        const float LinAlpha = (bDisableLegLinearProjection && bLegJoint) ? 0.f : Profile.LinearProjectionAlpha;
        const float AngAlpha = bLockedOrContainer ? 0.f : Profile.AngularProjectionAlpha;
        if (LinAlpha > 0.f || AngAlpha > 0.f)
        {
            Joint->SetProjectionParams(true, LinAlpha, AngAlpha,
                LinAlpha > 0.f ? Profile.LinearProjectionToleranceCm : 100.f,
                AngAlpha > 0.f ? Profile.AngularProjectionToleranceDeg : 180.f);
        }
        else
        {
            Joint->DisableProjection();
        }
        Joint->SetShockPropagationParams(false, 0.f);

        Joint->SetOrientationDriveTwistAndSwing(false, false);
        Joint->SetAngularVelocityDriveTwistAndSwing(false, false);
        Joint->SetLinearPositionDrive(false, false, false);
        Joint->SetLinearVelocityDrive(false, false, false);

        if (!bDrive)
        {
            Joint->SetOrientationDriveSLERP(false);
            Joint->SetAngularVelocityDriveSLERP(false);
            continue;
        }

        // Preserve sane spine limits on MetaHuman/5-spine rigs so torso never jackknifes 150-325 deg!
        if (ChildLower.StartsWith(TEXT("spine")))
        {
            Joint->SetAngularSwing1Limit(ACM_Limited, FMath::Min(Joint->GetAngularSwing1Limit(), 22.f));
            Joint->SetAngularSwing2Limit(ACM_Limited, FMath::Min(Joint->GetAngularSwing2Limit(), 16.f));
            Joint->SetAngularTwistLimit(ACM_Limited, FMath::Min(Joint->GetAngularTwistLimit(), 14.f));
        }

        Joint->ProfileInstance.AngularDrive.LimitViolationResponse = EAngularDriveLimitViolationResponse::ClampExact;
        Joint->SetAngularDriveMode(EAngularDriveMode::SLERP);
        Joint->SetAngularDriveAccelerationMode(true);
        Joint->SetOrientationDriveSLERP(true);
        Joint->SetAngularVelocityDriveSLERP(true);
        Joint->SetAngularVelocityTarget(FVector::ZeroVector);

        const EMuscleJointTier Tier = ClassifyJointTier(ChildBone);
        float InitStiff = OutDecayState.DistalStiffness;
        float InitDamp = OutDecayState.DistalDamping;
        if (Tier == EMuscleJointTier::Core)
        {
            InitStiff = OutDecayState.CoreStiffness;
            InitDamp = OutDecayState.CoreDamping;
        }
        else if (Tier == EMuscleJointTier::Proximal)
        {
            InitStiff = OutDecayState.ProximalStiffness;
            InitDamp = OutDecayState.ProximalDamping;
        }
        Joint->SetAngularDriveParams(InitStiff, InitDamp, 0.f);
    }
}

void CaptureHandoffDriveTargets(USkeletalMeshComponent* Mesh, const FMonsterMuscleDecayState& DecayState)
{
    if (!Mesh || !DecayState.bEnabled) return;
    // Engine-native exact constraint-frame orientation target capture from current evaluated SpaceBases.
    // Skips ContainerRoot / locked joints automatically because their orientation drive is disabled.
    Mesh->UpdateRBJointMotors();
}

void UpdateMuscleDecay(USkeletalMeshComponent* Mesh, FMonsterMuscleDecayState& DecayState, float DeltaSeconds)
{
    if (!Mesh || !DecayState.bEnabled || DecayState.bDecayComplete || DeltaSeconds <= 0.f) return;

    DecayState.ElapsedSeconds += DeltaSeconds;
    const float Elapsed = DecayState.ElapsedSeconds;

    if (Elapsed < DecayState.DecaySeconds)
    {
        const float U = FMath::Clamp(Elapsed / DecayState.DecaySeconds, 0.f, 1.f);
        const float StiffAlpha = FMath::Pow(1.f - U, 2.4f);
        const float DampAlpha = FMath::Lerp(1.f, 0.30f, FMath::SmoothStep(0.f, 1.f, U));

        for (FConstraintInstance* Joint : Mesh->Constraints)
        {
            if (IsJointLockedOrContainer(Joint, DecayState.ContainerBone)) continue;
            if (!Joint->IsAngularOrientationDriveEnabled() && !Joint->IsAngularVelocityDriveEnabled()) continue;
            const EMuscleJointTier Tier = ClassifyJointTier(Joint->ConstraintBone1);
            float BaseStiff = DecayState.DistalStiffness;
            float BaseDamp = DecayState.DistalDamping;
            if (Tier == EMuscleJointTier::Core)
            {
                BaseStiff = DecayState.CoreStiffness;
                BaseDamp = DecayState.CoreDamping;
            }
            else if (Tier == EMuscleJointTier::Proximal)
            {
                BaseStiff = DecayState.ProximalStiffness;
                BaseDamp = DecayState.ProximalDamping;
            }
            const float CurStiff = BaseStiff * StiffAlpha;
            const float CurDamp = FMath::Max(DecayState.PassiveTendonDamping, BaseDamp * DampAlpha);
            Joint->SetAngularDriveParams(CurStiff, CurDamp, 0.f);
        }
        return;
    }

    // Phase 2: Orientation stiffness has reached zero -> disable orientation drive completely so 100% gravity
    // drapes the corpse flat onto floors/stairs/slopes. Once landed (Elapsed > PassiveFadeStart), keep smooth
    // velocity-only tendon damping (6.0 -> 4.5 -> 8.5 settle brake) so resting contact micro-chatter dies cleanly!
    const bool bFirstZeroFrame = !DecayState.bOrientationDisabled;
    DecayState.bOrientationDisabled = true;

    const float FadeSpan = FMath::Max(0.1f, DecayState.PassiveFadeEnd - DecayState.PassiveFadeStart);
    const float V = FMath::Clamp((Elapsed - DecayState.PassiveFadeStart) / FadeSpan, 0.f, 1.f);
    // Gentle dip mid-drape (lets limbs finish settling on slopes), then subtle velocity-only settle brake.
    const float PassiveDamp = (V < 0.5f)
        ? FMath::Lerp(DecayState.PassiveTendonDamping, DecayState.ResidualFloorDamping, V * 2.f)
        : FMath::Lerp(DecayState.ResidualFloorDamping, FMath::Max(DecayState.PassiveTendonDamping * 1.35f, 8.5f), (V - 0.5f) * 2.f);

    for (FConstraintInstance* Joint : Mesh->Constraints)
    {
        if (IsJointLockedOrContainer(Joint, DecayState.ContainerBone)) continue;
        if (!Joint->IsAngularOrientationDriveEnabled() && !Joint->IsAngularVelocityDriveEnabled()) continue;
        if (bFirstZeroFrame)
        {
            Joint->SetOrientationDriveSLERP(false);
            Joint->SetAngularVelocityDriveSLERP(true);
            Joint->SetAngularVelocityTarget(FVector::ZeroVector);
        }
        Joint->SetAngularDriveParams(0.f, PassiveDamp, 0.f);
    }

    if (Elapsed >= DecayState.PassiveFadeEnd)
    {
        DecayState.bDecayComplete = true;
    }
}

void RetireCorpseTicks(USkeletalMeshComponent* Mesh)
{
    if (!Mesh) return;
    // Keep URO disabled on non-ticking frozen corpses (zero steady-state cost) so
    // UHumanoidRagdollBudget::UpdateFrozenLODs can never skip a LOD-change pose eval.
    Mesh->bEnableUpdateRateOptimizations = false;
    Mesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Mesh->SuspendClothingSimulation();
    Mesh->bPerBoneMotionBlur=false;
    Mesh->SetComponentTickEnabled(false);
    auto* Owner = Mesh->GetOwner();
    Owner->SetActorTickEnabled(false);
    if (auto* Combat = Owner->FindComponentByClass<UMonsterCombatComponent>())
        Combat->SetComponentTickEnabled(false);
    if (auto* Character = Cast<ACharacter>(Owner))
    {
        Character->GetCharacterMovement()->DisableMovement();
        Character->GetCharacterMovement()->SetComponentTickEnabled(false);
        if (auto* AI = Cast<AMonsterAIController>(Character->GetController())) AI->UpdateKnowledge();
    }
    if (auto* Budget = Mesh->GetWorld()->GetSubsystem<UHumanoidRagdollBudget>())
        Budget->RegisterFrozenMesh(Mesh);
    if (auto* Body = Cast<UMonsterCorpseMeshComponent>(Mesh))
        Body->BeginFrozenShadowCaching();
}

void PrepareMeshForRagdoll(USkeletalMeshComponent* Mesh)
{
    if (!Mesh) return;
    Mesh->bEnableUpdateRateOptimizations = false;
    Mesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Mesh->bNoSkeletonUpdate = false;
}

void ForceEvaluatePose(USkeletalMeshComponent* Mesh)
{
    if (!Mesh) return;
    Mesh->bEnableUpdateRateOptimizations = false;
    Mesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Mesh->bNoSkeletonUpdate = false;
    Mesh->bPauseAnims = false;
    Mesh->TickAnimation(0.f, false);
    Mesh->RefreshBoneTransforms();
}

bool ReadBody(const USkeletalMeshComponent* Mesh, FName Bone, FMonsterRagdollBodyState& Out)
{
    const FBodyInstance* Body = Mesh ? Mesh->GetBodyInstance(Bone) : nullptr;
    if (!Body || !Body->IsValidBodyInstance() || !Body->IsInstanceSimulatingPhysics()) return false;
    // Read one coherent physics state, independent of animation ticking and URO.
    return FPhysicsCommand::ExecuteRead(Body->GetPhysicsActorHandle(), [&Out](const FPhysicsActorHandle& Handle)
    {
        Out.WorldTransform = FPhysicsInterface::GetTransform_AssumesLocked(Handle, true);
        Out.LinearVelocity = FPhysicsInterface::GetLinearVelocity_AssumesLocked(Handle);
        Out.AngularVelocity = FPhysicsInterface::GetAngularVelocity_AssumesLocked(Handle);
    });
}

FTransform BoneWorldTransform(const USkeletalMeshComponent* Mesh, FName Bone)
{
    FMonsterRagdollBodyState Body;
    if (ReadBody(Mesh, Bone, Body)) return Body.WorldTransform;
    // Frozen snapshots and the budget's animated fallback have no dynamic body.
    return Mesh ? Mesh->GetSocketTransform(Bone) : FTransform::Identity;
}

FName ContainerRoot(const USkeletalMeshComponent* Mesh, FName AnchorBone)
{
    if (!Mesh || !Mesh->GetSkeletalMeshAsset()) return NAME_None;
    const auto& Ref = Mesh->GetSkeletalMeshAsset()->GetRefSkeleton();
    if (Ref.GetNum() == 0) return NAME_None;
    const FName Root = Ref.GetBoneName(0);
    if (Root == AnchorBone || !Mesh->GetBodyInstance(Root)) return NAME_None;
    // Only a top-level physical helper connected directly to the anchor qualifies.
    // A pelvis-first skeleton has no helper; anatomical joints keep their asset frames.
    for (const FConstraintInstance* Joint : Mesh->Constraints)
        if (Joint && ((Joint->ConstraintBone1 == AnchorBone && Joint->ConstraintBone2 == Root) ||
            (Joint->ConstraintBone2 == AnchorBone && Joint->ConstraintBone1 == Root))) return Root;
    return NAME_None;
}

void AlignContainerRoot(USkeletalMeshComponent* Mesh, FName AnchorBone)
{
    const FName Root = ContainerRoot(Mesh, AnchorBone);
    if (Root.IsNone()) return;
    for (FConstraintInstance* Joint : Mesh->Constraints)
    {
        if (!Joint || !((Joint->ConstraintBone1 == AnchorBone && Joint->ConstraintBone2 == Root) ||
            (Joint->ConstraintBone2 == AnchorBone && Joint->ConstraintBone1 == Root))) continue;
        const auto* Child = Mesh->GetBodyInstance(Joint->ConstraintBone1);
        const auto* Parent = Mesh->GetBodyInstance(Joint->ConstraintBone2);
        if (!Child || !Parent || !Child->IsValidBodyInstance() || !Parent->IsValidBodyInstance()) continue;
        FTransform ChildWorld = Child->GetUnrealWorldTransform(false, true);
        FTransform ParentWorld = Parent->GetUnrealWorldTransform(false, true);
        ChildWorld.RemoveScaling(); ParentWorld.RemoveScaling();
        // Live frames are rigid-body centimetres, including rigs with a scaled root.
        Joint->SetRefFrame(EConstraintFrame::Frame1, FTransform::Identity);
        Joint->SetRefFrame(EConstraintFrame::Frame2, ChildWorld.GetRelativeTransform(ParentWorld));
        Joint->SetLinearXLimit(LCM_Locked, 0.f); Joint->SetLinearYLimit(LCM_Locked, 0.f);
        Joint->SetLinearZLimit(LCM_Locked, 0.f);
        Joint->SetAngularSwing1Limit(ACM_Locked, 0.f); Joint->SetAngularSwing2Limit(ACM_Locked, 0.f);
        Joint->SetAngularTwistLimit(ACM_Locked, 0.f); Joint->SetDisableCollision(true);
    }
    if (auto* Body = Mesh->GetBodyInstance(Root); Body && Body->BodySetup.IsValid())
    {
        // Keep the helper body and its locked joint alive. In UE 5.8,
        // FBodyInstance::SetCollisionEnabled(NoCollision) recreates the entire
        // skeletal physics state, discarding the alignment above and invalidating
        // pointers held by the caller's body/constraint iteration.
        const auto* Setup = Cast<USkeletalBodySetup>(Body->GetBodySetup());
        const int32 ShapeCount = Setup ? Setup->AggGeom.GetElementCount() : 0;
        for (int32 ShapeIndex = 0; ShapeIndex < ShapeCount; ++ShapeIndex)
            Body->SetShapeCollisionEnabled(ShapeIndex, ECollisionEnabled::NoCollision, false);
        Body->UpdatePhysicsFilterData();
    }
}

void BeginHandoff(USkeletalMeshComponent* Mesh, FName AnchorBone, const FVector& LinearVelocity,
    const FVector& AngularVelocity, FMonsterRagdollHandoff& Handoff)
{
    Handoff = FMonsterRagdollHandoff{};
    if (!Mesh) return;
    const auto* Anchor = Mesh->GetBodyInstance(AnchorBone);
    const FVector Pivot = Anchor && Anchor->IsValidBodyInstance() ? Anchor->GetCOMPosition() :
        BoneWorldTransform(Mesh, AnchorBone).GetLocation();
    for (FBodyInstance* Body : Mesh->Bodies)
    {
        if (!Body || !Body->IsInstanceSimulatingPhysics()) continue;
        Body->ClearForces(); Body->ClearTorques();
        // One rigid motion at each COM avoids independent limb kicks fighting joints.
        const FVector Velocity = LinearVelocity + FVector::CrossProduct(AngularVelocity, Body->GetCOMPosition() - Pivot);
        Body->SetLinearVelocity(Velocity, false);
        Body->SetAngularVelocityInRadians(AngularVelocity, false);
        Handoff.SpeedLimit = FMath::Max(Handoff.SpeedLimit, static_cast<float>(Velocity.Size()));
    }
    Handoff.FramesRemaining = 8;
    Mesh->WakeAllRigidBodies();
}

void BeginPerBoneHandoff(USkeletalMeshComponent* Mesh, FName AnchorBone, UAnimSequence* Clip, float ClipTime,
    const FVector& AnchorLinearVelocity, const FVector& AnchorAngularVelocity,
    EMonsterRagdollHitZone HitZone, FMonsterRagdollHandoff& Handoff)
{
    Handoff = FMonsterRagdollHandoff{};
    if (!Mesh) return;

    const FName Container = ContainerRoot(Mesh, AnchorBone);
    const auto* Anchor = Mesh->GetBodyInstance(AnchorBone);
    const FVector Pivot = (Anchor && Anchor->IsValidBodyInstance())
        ? Anchor->GetCOMPosition()
        : BoneWorldTransform(Mesh, AnchorBone).GetLocation();

    const bool bSampleClip = (Clip != nullptr) && (Clip->GetSkeleton() != nullptr) && (ClipTime > 0.005f);
    const float SampleBefore = bSampleClip ? FMath::Max(0.f, ClipTime - 1.f / 30.f) : 0.f;
    const float SampleDt = bSampleClip ? FMath::Max(0.004f, ClipTime - SampleBefore) : 1.f;
    const FTransform MeshWorld = Mesh->GetComponentTransform();
    const FQuat MeshRot = MeshWorld.GetRotation();

    FVector AnchorClipLin = FVector::ZeroVector;
    FVector AnchorClipAng = FVector::ZeroVector;
    if (bSampleClip)
    {
        const FTransform A0 = SampleClipBoneComponentSpace(Clip, AnchorBone, SampleBefore);
        const FTransform A1 = SampleClipBoneComponentSpace(Clip, AnchorBone, ClipTime);
        AnchorClipLin = MeshWorld.TransformVector((A1.GetLocation() - A0.GetLocation()) / SampleDt);
        const FQuat DeltaQ = (A1.GetRotation() * A0.GetRotation().Inverse()).GetNormalized();
        AnchorClipAng = MeshRot.RotateVector(DeltaQ.ToRotationVector() / SampleDt);
    }

    FVector PushDir2D = FVector(AnchorLinearVelocity.X, AnchorLinearVelocity.Y, 0.0).GetSafeNormal();
    if (PushDir2D.IsNearlyZero() && Mesh->GetOwner())
        PushDir2D = (-Mesh->GetOwner()->GetActorForwardVector()).GetSafeNormal2D();
    if (PushDir2D.IsNearlyZero())
        PushDir2D = FVector::BackwardVector;

    // Subtle flank spin for side shots so shoulders twist naturally during collapse.
    FVector BaseAngular = AnchorAngularVelocity;
    if (HitZone == EMonsterRagdollHitZone::LeftFlank)
        BaseAngular += FVector(0.f, 0.f, -1.25f);
    else if (HitZone == EMonsterRagdollHitZone::RightFlank)
        BaseAngular += FVector(0.f, 0.f, 1.25f);

    for (FBodyInstance* Body : Mesh->Bodies)
    {
        if (!Body || !Body->IsInstanceSimulatingPhysics()) continue;
        Body->ClearForces();
        Body->ClearTorques();

        const FName BoneName = Body->BodySetup.IsValid() ? Body->BodySetup->BoneName : NAME_None;
        const FVector Arm = Body->GetCOMPosition() - Pivot;
        FVector FinalLin = AnchorLinearVelocity + FVector::CrossProduct(BaseAngular, Arm);
        FVector FinalAng = BaseAngular;

        // Container helper tracks pelvis rigid velocity strictly so the locked root joint never fights.
        if (BoneName != Container && !BoneName.IsNone())
        {
            if (bSampleClip)
            {
                const FTransform B0 = SampleClipBoneComponentSpace(Clip, BoneName, SampleBefore);
                const FTransform B1 = SampleClipBoneComponentSpace(Clip, BoneName, ClipTime);
                const FVector BoneClipLin = MeshWorld.TransformVector((B1.GetLocation() - B0.GetLocation()) / SampleDt);
                FVector RelLin = (BoneClipLin - AnchorClipLin).GetClampedToMaxSize(145.f);
                RelLin.Z = FMath::Clamp(RelLin.Z, -145.f, 40.f);
                FinalLin += RelLin * 0.38f;

                const FQuat DeltaQ = (B1.GetRotation() * B0.GetRotation().Inverse()).GetNormalized();
                const FVector BoneClipAng = MeshRot.RotateVector(DeltaQ.ToRotationVector() / SampleDt);
                const FVector RelAng = (BoneClipAng - AnchorClipAng).GetClampedToMaxSize(3.5f);
                FinalAng += RelAng * 0.35f;
            }

            // Localized hit-zone momentum so headshots snap head/chest and leg shots sweep legs out.
            if (HitZone != EMonsterRagdollHitZone::Default)
            {
                const FString Lower = BoneName.ToString().ToLower();
                if (HitZone == EMonsterRagdollHitZone::Head)
                {
                    if (Lower.Contains(TEXT("head")) || Lower.Contains(TEXT("neck")))
                        FinalLin += PushDir2D * 85.f;
                    else if (Lower == TEXT("spine") || Lower == TEXT("spine01"))
                        FinalLin += PushDir2D * 45.f;
                }
                else if (HitZone == EMonsterRagdollHitZone::LowerBody)
                {
                    if (Lower.Contains(TEXT("upleg")) || Lower.Contains(TEXT("thigh")) || Lower.EndsWith(TEXT("leg")))
                        FinalLin += PushDir2D * 80.f;
                }
                else if (HitZone == EMonsterRagdollHitZone::LeftFlank && Lower.StartsWith(TEXT("left")))
                {
                    FinalLin += PushDir2D * 45.f;
                }
                else if (HitZone == EMonsterRagdollHitZone::RightFlank && Lower.StartsWith(TEXT("right")))
                {
                    FinalLin += PushDir2D * 45.f;
                }
            }
        }

        FinalLin = FinalLin.GetClampedToMaxSize(460.f);
        FinalLin.Z = FMath::Min(FinalLin.Z, 45.0);
        FinalAng = FinalAng.GetClampedToMaxSize(6.5f);

        Body->SetLinearVelocity(FinalLin, false);
        Body->SetAngularVelocityInRadians(FinalAng, false);
        Handoff.SpeedLimit = FMath::Max(Handoff.SpeedLimit, static_cast<float>(FinalLin.Size()));
    }

    Handoff.FramesRemaining = 8;
    Mesh->WakeAllRigidBodies();
}

void LimitHandoffSpeed(USkeletalMeshComponent* Mesh, FMonsterRagdollHandoff& Handoff, float DeltaSeconds)
{
    if (!Mesh || Handoff.FramesRemaining <= 0) return;
    Handoff.ElapsedSeconds += FMath::Max(0.f, DeltaSeconds);
    // Retain intended launch/rotation and gravity instead of capping a legitimate fall.
    const float Gravity = Mesh->GetWorld() ? FMath::Abs(Mesh->GetWorld()->GetGravityZ()) : 980.f;
    const float Limit = Handoff.SpeedLimit + Gravity * Handoff.ElapsedSeconds;
    for (FBodyInstance* Body : Mesh->Bodies)
    {
        if (!Body || !Body->IsInstanceSimulatingPhysics()) continue;
        FPhysicsCommand::ExecuteWrite(Body->GetPhysicsActorHandle(), [Limit](const FPhysicsActorHandle& Handle)
        {
            const FVector Velocity = FPhysicsInterface::GetLinearVelocity_AssumesLocked(Handle);
            if (Velocity.SizeSquared() > FMath::Square(Limit))
                FPhysicsInterface::SetLinearVelocity_AssumesLocked(Handle, Velocity.GetClampedToMaxSize(Limit));
        });
    }
    --Handoff.FramesRemaining;
}

bool IsSettled(const USkeletalMeshComponent* Mesh, float LinearSpeed, float AngularSpeed)
{
    if (!Mesh) return false;
    bool bHasSimulatingBody = false;
    for (const FBodyInstance* Body : Mesh->Bodies)
    {
        if (!Body || !Body->IsInstanceSimulatingPhysics()) continue;
        bool bDistalTip = false;
        if (Body->BodySetup.IsValid())
        {
            const FString Lower = Body->BodySetup->BoneName.ToString().ToLower();
            // Skip invisible no-collision container root helpers (tiny inertia causes harmless micro-jitter).
            if (Lower.EndsWith(TEXT("root")) || Lower == TEXT("armature")) continue;
            bDistalTip = Lower.Contains(TEXT("hand")) || Lower.Contains(TEXT("foot")) || Lower.Contains(TEXT("toe")) || Lower == TEXT("neck");
        }
        bHasSimulatingBody = true;
        const float LinLim = bDistalTip ? (LinearSpeed * 1.45f) : LinearSpeed;
        const float AngLim = bDistalTip ? (AngularSpeed * 2.4f) : AngularSpeed;
        bool bSlow = false;
        FPhysicsCommand::ExecuteRead(Body->GetPhysicsActorHandle(), [&](const FPhysicsActorHandle& Handle)
        {
            bSlow = FPhysicsInterface::GetLinearVelocity_AssumesLocked(Handle).SizeSquared() <= FMath::Square(LinLim) &&
                FPhysicsInterface::GetAngularVelocity_AssumesLocked(Handle).SizeSquared() <= FMath::Square(AngLim);
        });
        if (!bSlow) return false;
    }
    return bHasSimulatingBody;
}

bool FindGround(const USkeletalMeshComponent* Mesh, FName AnchorBone, FHitResult& Out)
{
    if (!Mesh || !Mesh->GetWorld()) return false;
    const FVector At = BoneWorldTransform(Mesh, AnchorBone).GetLocation();
    float Reach = 65.f;
    if (const auto* Body = Mesh->GetBodyInstance(AnchorBone); Body && Body->IsInstanceSimulatingPhysics())
    {
        const FBox Bounds = Body->GetBodyBounds();
        if (Bounds.IsValid) Reach = FMath::Max(Reach, static_cast<float>(At.Z - Bounds.Min.Z + 15.f));
    }
    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_WorldStatic); Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    return Mesh->GetWorld()->LineTraceSingleByObjectType(Out, At + FVector(0, 0, 15),
        At - FVector(0, 0, Reach + 35.f), Objects,
        FCollisionQueryParams(SCENE_QUERY_STAT(MonsterRagdollGround), false, Mesh->GetOwner())) &&
        Out.ImpactNormal.Z > .35f && At.Z - Out.ImpactPoint.Z <= Reach;
}

bool FindSupport(const USkeletalMeshComponent* Mesh, FHitResult& Out)
{
    if (!Mesh || !Mesh->GetWorld()) return false;
    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_WorldStatic); Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    const FCollisionQueryParams Query(SCENE_QUERY_STAT(MonsterRagdollSupport), false, Mesh->GetOwner());
    for (const FBodyInstance* Body : Mesh->Bodies)
    {
        if (!Body || !Body->IsInstanceSimulatingPhysics() || Body->GetCollisionEnabled() == ECollisionEnabled::NoCollision) continue;
        const FBox Bounds = Body->GetBodyBounds();
        if (!Bounds.IsValid) continue;
        const FVector Bottom(Bounds.GetCenter().X, Bounds.GetCenter().Y, Bounds.Min.Z);
        // Rotated capsules/convex bodies have AABB Min.Z slightly below the true contact plane;
        // start the trace high enough to avoid starting inside the floor while still rejecting airborne bodies.
        if (Mesh->GetWorld()->LineTraceSingleByObjectType(Out, Bottom + FVector(0, 0, 18),
            Bottom - FVector(0, 0, 10), Objects, Query) && Out.ImpactNormal.Z > .5f &&
            (Bottom.Z - Out.ImpactPoint.Z) <= 6.f && (Out.ImpactPoint.Z - Bottom.Z) <= 16.f) return true;
    }
    return false;
}

void RelaxJointDrives(USkeletalMeshComponent* Mesh)
{
    if (!Mesh) return;
    for (FConstraintInstance* Joint : Mesh->Constraints)
    {
        if (!Joint) continue;
        // Preserve anatomical frames and limits. A dead body has no motor
        // trying to keep its cast/attack pose or stop its gravity-driven rotation.
        Joint->SetOrientationDriveTwistAndSwing(false, false);
        Joint->SetOrientationDriveSLERP(false);
        Joint->SetAngularVelocityDriveTwistAndSwing(false, false);
        Joint->SetAngularVelocityDriveSLERP(false);
        Joint->SetLinearPositionDrive(false, false, false);
        Joint->SetLinearVelocityDrive(false, false, false);
    }
}

void GroundAnimatedPose(USkeletalMeshComponent* Mesh)
{
    if (!Mesh || !Mesh->GetWorld() || Mesh->IsSimulatingPhysics()) return;
    Mesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Mesh->UpdateKinematicBonesToAnim(Mesh->GetComponentSpaceTransforms(), ETeleportType::TeleportPhysics,
        false, EAllowKinematicDeferral::DisallowDeferral);
    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_WorldStatic); Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    const FCollisionQueryParams Query(SCENE_QUERY_STAT(MonsterAnimatedCorpseGround), false, Mesh->GetOwner());
    double Gap = TNumericLimits<double>::Max();
    for (const FBodyInstance* Body : Mesh->Bodies)
    {
        if (!Body || !Body->IsValidBodyInstance() || Body->GetCollisionEnabled() == ECollisionEnabled::NoCollision) continue;
        if (Body->BodySetup.IsValid())
        {
            const FString Name = Body->BodySetup->BoneName.ToString().ToLower();
            // The budget fallback has not run AlignContainerRoot/TunePhysics.
            // Its tiny unskinned helper must not hold the visible corpse up.
            if (Name.EndsWith(TEXT("root")) || Name == TEXT("armature")) continue;
        }
        const FBox Bounds = Body->GetBodyBounds();
        if (!Bounds.IsValid) continue;
        const FVector Bottom(Bounds.GetCenter().X, Bounds.GetCenter().Y, Bounds.Min.Z);
        FHitResult Floor;
        if (Mesh->GetWorld()->LineTraceSingleByObjectType(Floor, Bottom + FVector(0, 0, 25),
            Bottom - FVector(0, 0, 100), Objects, Query) && Floor.ImpactNormal.Z > .5f)
            Gap = FMath::Min(Gap, Bottom.Z - Floor.ImpactPoint.Z - .5);
    }
    if (Gap != TNumericLimits<double>::Max())
        Mesh->AddWorldOffset(FVector(0, 0, FMath::Clamp(-Gap, -80., 20.)), false, nullptr, ETeleportType::TeleportPhysics);
}

void CapturePose(USkeletalMeshComponent* Mesh, FPoseSnapshot& Out)
{
    if (!Mesh || !Mesh->GetSkeletalMeshAsset()) { Out.Reset(); return; }
    Mesh->SnapshotPose(Out);
    const auto& Ref = Mesh->GetSkeletalMeshAsset()->GetRefSkeleton();
    TArray<FTransform> WorldPose;
    WorldPose.SetNum(Out.LocalTransforms.Num());
    for (int32 Index = 0; Index < Out.LocalTransforms.Num(); ++Index)
    {
        const int32 Parent = Ref.GetParentIndex(Index);
        const FTransform ParentWorld = Parent == INDEX_NONE ? Mesh->GetComponentTransform() : WorldPose[Parent];
        WorldPose[Index] = Out.LocalTransforms[Index] * ParentWorld;
        FMonsterRagdollBodyState Physical;
        if (ReadBody(Mesh, Out.BoneNames[Index], Physical))
        {
            // Physics has rigid unit scale. Retain the skeletal scale chain (e.g. Slag's
            // root x100), while using current body translation/rotation in world space.
            WorldPose[Index].SetLocation(Physical.WorldTransform.GetLocation());
            WorldPose[Index].SetRotation(Physical.WorldTransform.GetRotation());
            Out.LocalTransforms[Index] = WorldPose[Index].GetRelativeTransform(ParentWorld);
        }
    }
}

void RebasePose(FPoseSnapshot& Pose, const FTransform& OldMeshWorld, const FTransform& NewMeshWorld)
{
    if (Pose.bIsValid && !Pose.LocalTransforms.IsEmpty())
        Pose.LocalTransforms[0] = Pose.LocalTransforms[0] * OldMeshWorld * NewMeshWorld.Inverse();
}
}
