#include "KukriWeaponComponent.h"
#include "KukriArmsMeshComponent.h"
#include "KukriGuardMotion.h"
#include "KukriRhythm.h"
#include "../MeleeGuardComponent.h"
#include "Animation/AnimSequence.h"

namespace
{
FName ResolveKukriGuardFallback(const TMap<FName,TObjectPtr<UAnimSequence>>& Animations,FName Clip)
{
    if(Animations.FindRef(Clip))return Clip;
    if(Clip==KukriGuardMotion::DualGuard)return KukriGuardMotion::SingleGuard;
    if(Clip==KukriGuardMotion::DualGuardHit)return KukriGuardMotion::SingleGuardHit;
    if(Clip==KukriGuardMotion::DualGuardBreak)return KukriGuardMotion::SingleGuardBreak;
    return Clip;
}
}

bool UKukriWeaponComponent::IsGuardActive() const
{
    const auto* Guard=UMeleeGuardComponent::Find(GetOwner());
    return Guard&&Guard->IsKukriGuard()&&Guard->IsGuardPoseActive();
}

bool UKukriWeaponComponent::IsBusy() const
{
    return IsAttackBusy()||IsGuardActive();
}

bool UKukriWeaponComponent::CanPresentGuard() const
{
    return IsEquipped()&&Viewmodel!=nullptr&&CanPresent();
}

bool UKukriWeaponComponent::CanUseGuardPresentation() const
{
    return IsEquipped()&&Viewmodel!=nullptr&&CanUse();
}

bool UKukriWeaponComponent::CanQueueGuard() const
{
    if(!IsEquipped()||!Viewmodel||!CanUse())return false;
    if(bEquipping||bDashAttack||bQuickCombat||bUppercut||bHeavyAttack||bWhirlwind||bShadowStep)return false;
    return Animations.FindRef(IsDual()?KukriGuardMotion::DualGuard:KukriGuardMotion::SingleGuard)!=nullptr
        ||Animations.FindRef(KukriGuardMotion::SingleGuard)!=nullptr;
}

bool UKukriWeaponComponent::CanStartGuard() const
{
    return CanQueueGuard()&&!bAttacking&&!bHeavyCharging;
}

void UKukriWeaponComponent::PrepareGuard()
{
    bQueued=false;
    DashSprintSeconds=0.f;
    if(bHeavyCharging)
    {
        CancelHeavyCharge(true);
        bHeavyAuto=bHeavyFull=false;
    }
}

const UAnimSequence* UKukriWeaponComponent::GuardAnimation(FName Clip) const
{
    return Animations.FindRef(ResolveKukriGuardFallback(Animations,Clip));
}

float UKukriWeaponComponent::GuardClipLength(FName Clip,float Fallback) const
{
    const auto* Anim=GuardAnimation(Clip);
    return Anim?FMath::Max(.01f,Anim->GetPlayLength()):Fallback;
}

void UKukriWeaponComponent::CaptureGuardBlend(float Seconds)
{
    if(Viewmodel&&Seconds>0.f)Viewmodel->CaptureEntry(Seconds);
}

void UKukriWeaponComponent::EnterGuardPresentation(FName Clip,float Age,bool bBreak)
{
    if(!Viewmodel)return;
    ReadyRunPhase=0;
    StopRift();
    const FName UseClip=ResolveKukriGuardFallback(Animations,Clip);
    if(!Animations.FindRef(UseClip))return;
    const float Blend=bBreak?.04f:(CurrentClip==UseClip?0.f:.08f);
    SetClip(UseClip,false,Blend);
    Elapsed=FMath::Clamp(Age,0.f,GuardClipLength(UseClip,Age));
    SamplePose(Elapsed);
}

void UKukriWeaponComponent::SampleGuardPresentation(FName Clip,float Age)
{
    if(!Viewmodel)return;
    const FName UseClip=ResolveKukriGuardFallback(Animations,Clip);
    if(CurrentClip!=UseClip)
    {
        EnterGuardPresentation(UseClip,Age,UseClip==KukriGuardMotion::SingleGuardBreak||UseClip==KukriGuardMotion::DualGuardBreak);
        return;
    }
    Elapsed=FMath::Clamp(Age,0.f,GuardClipLength(CurrentClip,Age));
    SamplePose(Elapsed);
}

void UKukriWeaponComponent::ExitGuardPresentation(float BlendSeconds)
{
    if(!IsEquipped()||!Viewmodel||!Animations.Num()||IsAttackBusy())return;
    SetClip(LocomotionClip(),true,BlendSeconds>=0.f?BlendSeconds:KukriRhythm::EntryBlendSeconds);
}
