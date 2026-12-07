#include "MonsterCombatComponent.h"
#include "NurseZombie.h"
#include "FatZombieAnimInstance.h"
#include "../Combat/CombatStatusFormula.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"

DEFINE_LOG_CATEGORY_STATIC(LogMonsterStunState,Log,All);

float UMonsterCombatComponent::StunSecondsRemaining() const
{
    if(!GetWorld())return 0.f;
    const double Now=GetOwner()->HasAuthority()?double(GetWorld()->GetTimeSeconds()):FPlatformTime::Seconds();
    return float(FMath::Max(0.,ExplicitStunUntil-Now));
}

void UMonsterCombatComponent::RegisterExplicitStun(float Seconds)
{
    if(Seconds>0.f && GetWorld())
        ExplicitStunUntil=FMath::Max(ExplicitStunUntil,double(GetWorld()->GetTimeSeconds())+Seconds);
    NetStunSeconds=StunSecondsRemaining();
    NetStunEndsAt=ToughnessClock()+NetStunSeconds;
    bStunned=StunSecondsRemaining()>0.f;
}

void UMonsterCombatComponent::OnRep_StunEnd()
{
    if(GetWorld()&&NetStunEndsAt!=ObservedStunServerEnd)
    {
        ObservedStunServerEnd=NetStunEndsAt;
        // Initial clock convergence can place the estimated server time before
        // the proc itself. Never display more than the authoritative duration.
        const double Remaining=FMath::Clamp(NetStunEndsAt-ToughnessClock(),0.,double(NetStunSeconds));
        ExplicitStunUntil=FPlatformTime::Seconds()+Remaining;
    }
    const float Remaining=StunSecondsRemaining();
    bStunned=Remaining>0.f;
    UE_LOG(LogMonsterStunState,Verbose,TEXT("%s end=%.4f clock=%.4f remaining=%.4f wall=%.4f"),
        *GetNameSafe(GetOwner()),NetStunEndsAt,ToughnessClock(),Remaining,FPlatformTime::Seconds());
}

bool UMonsterCombatComponent::IsImmobileReaction() const
{
    const auto* Status=SwayStatus.Get();
    return Status && (Status->IsFrozen() || Status->IsPetrified());
}

FSoftObjectPath UMonsterCombatComponent::DefaultStunAnimationPath(const FString& Role)
{
    const FString Name=TEXT("A_")+Role+TEXT("_Dizzy");
    return FSoftObjectPath(TEXT("/Game/Monsters/HumanoidStun/")+Role+TEXT("/")+Name+TEXT(".")+Name);
}

void UMonsterCombatComponent::LoadHumanoidStun()
{
    const auto* N=Cast<ANurseZombie>(GetOwner());
    if(!N || !N->GetMesh()->GetSkeletalMeshAsset())return;
    if(N->ActorHasTag(TEXT("Witch")) && !N->ActorHasTag(TEXT("WitchRebuilt")))return;
    const FString Role=N->ActorHasTag(TEXT("WitchRebuilt"))?TEXT("Witch"):
        N->ActorHasTag(TEXT("Mutant3"))?TEXT("Mutant3"):N->ActorHasTag(TEXT("FatZombie"))?TEXT("FatZombie"):TEXT("Nurse");
    if(!DizzyClip)
    {
        const FSoftObjectPath Path=DefaultStunAnimationPath(Role);
        DizzyClip=Cast<UAnimSequence>(Path.ResolveObject());
        // Prepared areas retain this asset before actors enter play. Preserve
        // the fallback for standalone subjects without an area preparation step.
        if(!DizzyClip)DizzyClip=LoadObject<UAnimSequence>(nullptr,*Path.ToString());
    }
    if(DizzyClip && DizzyClip->GetSkeleton()!=N->GetMesh()->GetSkeletalMeshAsset()->GetSkeleton())DizzyClip=nullptr;
}

void UMonsterCombatComponent::ClearHumanoidStun()
{
    bSwayArmed=bPlayingSway=bLeavingSway=false;
    SwayTime=SwayBlendTime=0.f;
}

bool UMonsterCombatComponent::BeginHumanoidStun(float Duration)
{
    // 弹反保留 0.20 s 干脆的弹开后仰，随即切入 DizzyClip 眩晕摇晃；原 0.45 s 会把 0.5–1.0 s 弹反挤成纯硬直表现。
    SwayEntrySeconds=bParryReaction?.20f:.14f;
    // Adding stun/freeze/petrify invokes BeginReaction, so refresh here rather
    // than scanning the actor's component array on every presentation frame.
    SwayStatus=GetOwner()->FindComponentByClass<UCombatStatusFormula>();
    const bool bImmobilePose=IsImmobileReaction();
    const float StunRemaining=StunSecondsRemaining();
    const bool bEligible=bStunned && DizzyClip && FMath::Min(Duration,StunRemaining)>=SwayEntrySeconds+.3f;
    if(bPlayingSway && bStunned && !bImmobilePose && !bParryReaction)
    {
        // Refresh control without restarting the impact or the loop's phase.
        if(bLeavingSway && StunRemaining>.22f){PlayHumanoidStunClip(DizzyClip,.12f);bLeavingSway=false;}
        bSwayArmed=true;
        return true;
    }
    ClearHumanoidStun();
    bSwayArmed=bEligible;
    return false;
}

void UMonsterCombatComponent::PlayHumanoidStunClip(UAnimSequence* Clip,float BlendSeconds)
{
    auto* N=Cast<ANurseZombie>(GetOwner());
    if(!N || !Clip)return;
    auto* Mesh=N->GetMesh();
    FPoseSnapshot Pose;Mesh->SnapshotPose(Pose);
    // Fat/Mutant/Witch already derive from this player; keep their native class.
    // Nurse's ordinary state presentation restores its single-node player later.
    auto* Animation=Cast<UFatZombieAnimInstance>(Mesh->GetAnimInstance());
    if(!Animation)
    {
        Mesh->SetAnimInstanceClass(UFatZombieAnimInstance::StaticClass());
        Animation=Cast<UFatZombieAnimInstance>(Mesh->GetAnimInstance());
    }
    if(Animation)
    {
        Animation->RecoverFromSnapshot(Clip,Pose,BlendSeconds);
        Animation->SetControlledBlendTime(0.f);
    }
    SwayBlendTime=0.f;
}

bool UMonsterCombatComponent::UpdateHumanoidStun(float Elapsed,float Remaining)
{
    auto* N=Cast<ANurseZombie>(GetOwner());
    // bNetReacting 是远端镜像态：类内 State 不复制，镜像期间等价于 Stagger。
    if(!bSwayArmed || !N || (N->State!=ENurseState::Stagger&&!bNetReacting) || !DizzyClip)return false;
    if(IsImmobileReaction())
    {
        if(bPlayingSway)
        {
            bPlayingSway=bLeavingSway=false;
            SwayTime=SwayBlendTime=0.f;
            N->StartHitPresentation(HitClip,FMath::Max(.01f,Remaining));
        }
        return false;
    }
    if(!bPlayingSway)
    {
        if(!bStunned){bSwayArmed=false;return false;}
        if(Elapsed<SwayEntrySeconds)return false;
        PlayHumanoidStunClip(DizzyClip,.16f);
        bPlayingSway=true;SwayTime=0.f;
    }
    // A later toughness break may outlast the stun. Stop swaying at the actual
    // stun expiry, then breathe in idle while the remaining physical lock ends.
    Remaining=FMath::Min(Remaining,StunSecondsRemaining());
    if(!bLeavingSway && Remaining<=.22f && N->IdleClip)
    {
        PlayHumanoidStunClip(N->IdleClip,FMath::Max(.01f,Remaining));
        bLeavingSway=true;
    }
    if(auto* Animation=Cast<UFatZombieAnimInstance>(N->GetMesh()->GetAnimInstance()))
    {
        // Sample looping time explicitly: this is presentation, not a second
        // stun/attack timer, and it never changes the collision capsule.
        const float Time=bLeavingSway?FMath::Fmod(SwayBlendTime,FMath::Max(.01f,N->IdleClip->GetPlayLength())):
            FMath::Fmod(SwayTime*FMath::Clamp(DizzyPlayRate,.25f,2.f),FMath::Max(.01f,DizzyClip->GetPlayLength()));
        Animation->SetCombatTime(Time);
        Animation->SetControlledBlendTime(SwayBlendTime);
    }
    return true;
}
