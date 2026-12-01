#include "RuneSwordComponent.h"
#include "MeleeGuardComponent.h"
#include "RuneSwordGuardTuning.h"
#include "../FPSGAMECharacter.h"

namespace
{
UMeleeGuardComponent* FindGuard(const AActor* Owner)
{
    return UMeleeGuardComponent::Find(Owner);
}
}

bool URuneSwordComponent::IsGuarding() const
{
    const auto* Guard=FindGuard(GetOwner());
    return Guard?Guard->IsGuarding():bGuarding;
}

bool URuneSwordComponent::IsGuardWeaponEquipped() const
{
    const auto* Guard=FindGuard(GetOwner());
    return Guard?Guard->IsGuardWeaponEquipped():(IsEquipped()||!ToolGuardInstance.IsEmpty());
}

bool URuneSwordComponent::IsToolGuardPoseActive() const
{
    const auto* Guard=FindGuard(GetOwner());
    return Guard?Guard->IsPoseActiveFor(EMeleeGuardHost::Warhammer):(!ToolGuardInstance.IsEmpty()&&(bGuarding||bReturningGuard||bGuardReacting||bGuardBreakPose));
}

bool URuneSwordComponent::IsToolGuardBreakActive() const
{
    const auto* Guard=FindGuard(GetOwner());
    return Guard?Guard->IsBreakActiveFor(EMeleeGuardHost::Warhammer):(!ToolGuardInstance.IsEmpty()&&bGuardBreakPose);
}

bool URuneSwordComponent::IsToolGuardRequested() const
{
    const auto* Guard=FindGuard(GetOwner());
    return Guard?Guard->IsRequestedFor(EMeleeGuardHost::Warhammer):(!ToolGuardInstance.IsEmpty()&&(bGuardHeld||IsToolGuardPoseActive()));
}

void URuneSwordComponent::BeginGuard()
{
    if(auto* Guard=FindGuard(GetOwner()))Guard->BeginGuard();
}

void URuneSwordComponent::TryBeginGuard()
{
    // Handled inside UMeleeGuardComponent::TickSwordGuard / AdvanceToolGuard.
}

void URuneSwordComponent::ReleaseGuard()
{
    if(auto* Guard=FindGuard(GetOwner()))Guard->ReleaseGuard();
}

void URuneSwordComponent::ClearGuard()
{
    if(auto* Guard=FindGuard(GetOwner()))Guard->ClearGuard();
}

bool URuneSwordComponent::TickGuard(float Delta)
{
    if(auto* Guard=FindGuard(GetOwner()))return Guard->TickSwordGuard(Delta);
    return false;
}

bool URuneSwordComponent::TickGuardBreak(float Delta)
{
    if(auto* Guard=FindGuard(GetOwner()))return Guard->TickSwordGuardBreak(Delta);
    return false;
}

void URuneSwordComponent::GuardFeedback(bool Parried)
{
    if(auto* Guard=FindGuard(GetOwner()))Guard->GuardFeedback(Parried);
}

float URuneSwordComponent::ResolveGuardDamage(float IncomingDamage,const UDamageType* Type,AController* Instigator,AActor* Causer)
{
    if(auto* Guard=FindGuard(GetOwner()))
    {
        // Support legacy audit fixtures that backdate GuardStartedAt directly on URuneSwordComponent.
        if(GuardStartedAt!=Guard->GetGuardStartedAt())Guard->ForceAuditGuardStartedAt(GuardStartedAt);
        return Guard->ResolveGuardDamage(IncomingDamage,Type,Instigator,Causer);
    }
    return IncomingDamage;
}

bool URuneSwordComponent::GetGuardCameraMotion(FVector& Location,FRotator& Rotation) const
{
    if(const auto* Guard=FindGuard(GetOwner()))
        if(Guard->IsSwordGuard()||Guard->IsToolGuard())
            return Guard->GetGuardCameraMotion(Location,Rotation);
    return false;
}
