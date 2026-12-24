#include "LoadbearerLord.h"
#include "LoadbearerResonator.h"
#include "TimerManager.h"
#include "HumanoidRagdollBudget.h"
#include "MonsterCorpsePoseAnimInstance.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"

int32 ALoadbearerLord::SimulatedBodyCount() const
{
    return bBudget && GetMesh() ? GetMesh()->Bodies.Num() : 0;
}

bool ALoadbearerLord::CanReleaseCorpseBudget() const
{
    return bSimulating && SimSeconds>=1.25f && StableSeconds>=.50f;
}

void ALoadbearerLord::FreezeForBudget()
{
    if(CanReleaseCorpseBudget())FreezeCorpse();
}

void ALoadbearerLord::StartCorpse(UAnimSequence* Clip,float At)
{
    auto* M=GetMesh();
    auto* PA=M->GetPhysicsAsset();
    if(!PA || PA->FindBodyIndex(TEXT("pelvis"))==INDEX_NONE || PA->ConstraintSetup.IsEmpty()) return;
    if(auto* Budget=GetWorld()->GetSubsystem<UHumanoidRagdollBudget>())
    {
        if(!Budget->Acquire(this,PA->SkeletalBodySetups.Num(),true)) return;
        bBudget=true;
    }
    MonsterRagdollPhysics::PrepareMeshForRagdoll(M);
    M->SetForcedLOD(1);
    MonsterRagdollPhysics::ForceEvaluatePose(M);
    M->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
    M->SetCollisionProfileName(TEXT("Ragdoll"));
    M->SetCollisionObjectType(ECC_Pawn);
    M->SetCollisionResponseToAllChannels(ECR_Ignore);
    M->SetCollisionResponseToChannel(ECC_WorldStatic,ECR_Block);
    M->SetCollisionResponseToChannel(ECC_WorldDynamic,ECR_Block);
    M->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    M->UpdateKinematicBonesToAnim(M->GetComponentSpaceTransforms(),ETeleportType::TeleportPhysics,false,
        EAllowKinematicDeferral::DisallowDeferral);
    MonsterRagdollPhysics::AlignContainerRoot(M,TEXT("pelvis"));
    if(auto* Root=M->GetBodyInstance(TEXT("root")); Root && Root->IsValidBodyInstance())
    {
        Root->SetShapeCollisionEnabled(0,ECollisionEnabled::NoCollision,false);
        Root->UpdatePhysicsFilterData();
    }
    auto Tuning=MonsterRagdollPhysics::MakeHumanoidCorpseProfile(260.f);
    Tuning.TotalMassKg=Motion.bUnbound ? 271.f : 360.f;
    Tuning.MuscleDecaySeconds=.24f;
    Tuning.CoreStiffness=49.f;
    Tuning.TorsoAngularDamping=2.35f;
    Tuning.LimbAngularDamping=1.85f;
    Tuning.ResidualFloorDamping=2.5f;
    Decay = FMonsterMuscleDecayState{};
    Decay.HitZone = static_cast<EMonsterRagdollHitZone>(Motion.DeathZone);
    MonsterRagdollPhysics::ApplyCorpsePhysicsTuning(M,TEXT("pelvis"),Tuning,Decay);
    MonsterRagdollPhysics::EnablePoweredRagdollDrive(M,Decay);
    M->KinematicBonesUpdateType=EKinematicBonesUpdateToPhysics::SkipSimulatingBones;
    M->SetEnableGravity(true);
    M->SetAllBodiesSimulatePhysics(true);
    M->SetSimulatePhysics(true);
    M->SetAllBodiesPhysicsBlendWeight(1.f);
    if(Decay.bEnabled) MonsterRagdollPhysics::CaptureHandoffDriveTargets(M,Decay);
    if(!M->IsSimulatingPhysics(TEXT("pelvis")))
    {
        M->SetSimulatePhysics(false);
        M->SetAllBodiesSimulatePhysics(false);
        M->SetAllBodiesPhysicsBlendWeight(0.f);
        M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        ReleaseBudget();
        return;
    }
    const FVector Inertia=Motion.DeathMomentum;
    const FVector Fall=Inertia.GetSafeNormal2D(UE_SMALL_NUMBER,-GetActorForwardVector());
    const FVector Spin=FVector::CrossProduct(FVector::UpVector,Fall)*(Motion.bUnbound ? 1.45 : 1.10);
    MonsterRagdollPhysics::BeginPerBoneHandoff(M,TEXT("pelvis"),Clip,At,
        Inertia,Spin,static_cast<EMonsterRagdollHitZone>(Motion.DeathZone),Handoff);
    bSimulating=true;
}

void ALoadbearerLord::UpdateCorpse(float Dt)
{
    auto* M=GetMesh();
    SimSeconds+=Dt;
    if(Audio)CorpseAudio(Dt);
    MonsterRagdollPhysics::AdvancePoweredDeathAnim(M,Decay,Dt);
    MonsterRagdollPhysics::LimitHandoffSpeed(M,Handoff,Dt);
    const bool bTorsoOnFloor = MonsterRagdollPhysics::IsTorsoGroundedForDecay(M,TEXT("pelvis"),Decay,44.f);
    MonsterRagdollPhysics::UpdateMuscleDecay(M,Decay,Dt,bTorsoOnFloor);
    if(SimSeconds<.7f)return;
    if(!Decay.bDecayComplete && SimSeconds>1.6f)
    {
        MonsterRagdollPhysics::RelaxJointDrives(M);
        Decay.bDecayComplete=true;
    }
    // A fixed time limit used to capture moving bodies in mid-air. Wait
    // for sustained support at a collision volume, including on stairs.
    FHitResult Floor;
    const bool Stable=MonsterRagdollPhysics::IsSettled(M,10.f,.25f) &&
        MonsterRagdollPhysics::FindSupport(M,Floor);
    StableSeconds=Stable ? StableSeconds+FMath::Min(Dt,.1f) : 0.f;
    if(CanReleaseCorpseBudget())FreezeCorpse();
}

void ALoadbearerLord::FreezeCorpse()
{
    if(!bSimulating || bCorpseFrozen)return;
    auto* M=GetMesh();
    FPoseSnapshot Pose;
    MonsterRagdollPhysics::CapturePose(M,Pose);
    if(!Pose.bIsValid)return;
    if(Audio)CorpseAudio(0.f,true);
    M->PutAllRigidBodiesToSleep();
    M->SetSimulatePhysics(false);
    M->SetAllBodiesSimulatePhysics(false);
    M->SetAllBodiesPhysicsBlendWeight(0.f);
    M->bUpdateJointsFromAnimation = false;
    M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    M->SetAnimInstanceClass(UMonsterCorpsePoseAnimInstance::StaticClass());
    if(auto* Frozen=Cast<UMonsterCorpsePoseAnimInstance>(M->GetAnimInstance()))Frozen->HoldPose(Pose);
    MonsterRagdollPhysics::ForceEvaluatePose(M);
    bSimulating=false;
    bCorpseFrozen=true;
    ReleaseBudget();
    MonsterRagdollPhysics::RetireCorpseTicks(M);
    SetActorTickEnabled(false);
}

void ALoadbearerLord::SettleAnimatedCorpse()
{
    if(bCorpseFrozen || bSimulating)return;
    auto* M=GetMesh();
    // Late observers and exhausted budgets still need floor placement.
    // Bring an airborne death into range of the anatomical surface solver.
    M->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
    M->SetForcedLOD(1);
    M->KinematicBonesUpdateType=EKinematicBonesUpdateToPhysics::SkipSimulatingBones;
    MonsterRagdollPhysics::ForceEvaluatePose(M);
    const FVector At=M->GetSocketLocation(TEXT("pelvis"));
    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_WorldStatic);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    FCollisionQueryParams Q(SCENE_QUERY_STAT(LoadbearerCorpseFloor),false,this);
    FHitResult Floor;
    if(GetWorld()->LineTraceSingleByObjectType(Floor,At+FVector::UpVector*25.,
        At-FVector::UpVector*5000.,Objects,Q) && Floor.ImpactNormal.Z>.45 &&
        M->GetComponentLocation().Z>Floor.ImpactPoint.Z+50.)
        M->AddWorldOffset(FVector::UpVector*(Floor.ImpactPoint.Z-M->GetComponentLocation().Z),
            false,nullptr,ETeleportType::TeleportPhysics);
    MonsterRagdollPhysics::GroundAnimatedPose(M);
    if(Audio)CorpseAudio(0.f,true);
    M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    bCorpseFrozen=true;
    MonsterRagdollPhysics::RetireCorpseTicks(M);
    SetActorTickEnabled(false);
}

void ALoadbearerLord::ReleaseBudget()
{
    if(!bBudget) return;
    if(auto* World=GetWorld())
        if(auto* Budget=World->GetSubsystem<UHumanoidRagdollBudget>()) Budget->Release(this);
    bBudget=false;
}

void ALoadbearerLord::EndPlay(const EEndPlayReason::Type Reason)
{
    if(bChanging)SetChangeProtection(false);
    StopAudio();
    if(DragPoseHandle.IsValid() && GetMesh())
        GetMesh()->UnregisterOnBoneTransformsFinalizedDelegate(DragPoseHandle);
    if(HasAuthority() && (Resonator || bStoneGuardDisplayed))StopResonance();
    SyncControlTags(false);
    GetWorldTimerManager().ClearTimer(HideGroovesTimer);
    GetWorldTimerManager().ClearTimer(LandTimer);
    ReleaseBudget();
    Super::EndPlay(Reason);
}
