#include "RuneSwordComponent.h"
#include "RuneSwordGuardTuning.h"
#include "MeleeGuardComponent.h"
#include "PojunGrip.h"
#include "../UI/ColdSteelStatusModel.h"

const FColdSteelItem* URuneSwordComponent::GuardItem(const UColdSteelStatusModel* Profile) const
{
    if(!Profile)return nullptr;
    const auto* Tool=Profile->ActiveProductionTool();
    return Tool&&PojunGrip::UsesHammerMotion(*Tool)?Tool:Profile->Equipped();
}

void URuneSwordComponent::RefreshToolGuardEquipment(UColdSteelStatusModel* Profile)
{
    if(auto* Guard=UMeleeGuardComponent::Find(GetOwner()))Guard->RefreshEquipment(Profile);
}

float URuneSwordComponent::GuardRaiseSeconds() const
{
    const auto* Guard=UMeleeGuardComponent::Find(GetOwner());
    return Guard?Guard->GuardRaiseSeconds():RuneSwordGuardTuning::RaiseSeconds;
}

void URuneSwordComponent::CancelToolGuard()
{
    if(auto* Guard=UMeleeGuardComponent::Find(GetOwner()))Guard->CancelForHost(EMeleeGuardHost::Warhammer);
}

bool URuneSwordComponent::GetToolGuardPose(FName& Clip,float& Seconds,float& Age) const
{
    const auto* Guard=UMeleeGuardComponent::Find(GetOwner());
    return Guard&&Guard->GetToolGuardPose(Clip,Seconds,Age);
}

void URuneSwordComponent::AdvanceToolGuard(float Delta)
{
    if(auto* Guard=UMeleeGuardComponent::Find(GetOwner()))Guard->AdvanceToolGuard(Delta);
}
