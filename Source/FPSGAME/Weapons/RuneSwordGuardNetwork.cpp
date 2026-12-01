#include "RuneSwordComponent.h"
#include "RuneSwordGuardTuning.h"
#include "MeleeGuardComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Engine/World.h"

bool URuneSwordComponent::CanMaintainNetworkGuard() const
{
    // Authority checks live in UMeleeGuardComponent.
    const auto* Guard=UMeleeGuardComponent::Find(GetOwner());
    return Guard&&Guard->IsGuardWeaponEquipped();
}

void URuneSwordComponent::SendGuardIntent(bool Raised)
{
    if(auto* Guard=UMeleeGuardComponent::Find(GetOwner()))
    {
        if(Raised)Guard->BeginGuard();else Guard->ReleaseGuard();
    }
}

void URuneSwordComponent::ServerSetSwordGuard_Implementation(const FString& Weapon,bool Raised,uint32 IntentSerial)
{
    if(auto* Guard=UMeleeGuardComponent::Find(GetOwner()))
    {
        if(NetworkGuardLoweredAt!=Guard->GetNetworkGuardLoweredAt())Guard->ForceAuditNetworkLoweredAt(NetworkGuardLoweredAt);
        Guard->HandleServerGuardIntent(Weapon,Raised,IntentSerial);
    }
}

void URuneSwordComponent::TickNetworkGuard()
{
    if(auto* Guard=UMeleeGuardComponent::Find(GetOwner()))Guard->TickNetworkGuard();
}

void URuneSwordComponent::PresentGuardBreak()
{
    if(auto* Guard=UMeleeGuardComponent::Find(GetOwner()))Guard->PresentGuardBreak();
}

void URuneSwordComponent::ClientSwordGuardResult_Implementation(const FString& Weapon,uint8 Outcome,float StaminaSpent,double ServerAt,uint32 IntentSerial)
{
    auto* Pawn=Character.Get();
    if(!Pawn||!Pawn->IsLocallyControlled()||Pawn->HasAuthority())return;
    ReceiveGuardResult(Weapon,Outcome,StaminaSpent,ServerAt,IntentSerial);
}

void URuneSwordComponent::ReceiveGuardResult(const FString& Weapon,uint8 Outcome,float StaminaSpent,double ServerAt,uint32 IntentSerial)
{
    if(auto* Guard=UMeleeGuardComponent::Find(GetOwner()))
    {
        // Support legacy audit fixtures that write GuardIntentSerial / ToolGuard* directly on URuneSwordComponent.
        if(GuardIntentSerial!=Guard->GetGuardIntentSerial())Guard->ForceAuditIntentSerial(GuardIntentSerial);
        if(bGuardBreakPose||!ToolGuardClip.IsNone())
            Guard->ForceAuditToolPose(ToolGuardClip,ToolGuardAge,GuardPoseTime,bGuardBreakPose);
        Guard->ReceiveGuardResult(Weapon,Outcome,StaminaSpent,ServerAt,IntentSerial);
    }
}

bool URuneSwordComponent::ClaimNetworkClovenAttack(uint32 Serial)
{
    auto* Pawn=Character.Get();auto* Model=ColdSteelAuthority::ForPawn(Pawn);
    const auto* Item=Model?Model->Equipped():nullptr;
    if(!Pawn||!Pawn->HasAuthority()||!Serial||!Item||Item->InstanceId!=InstanceId
        ||Item->Definition!=TEXT("ue_highland_claymore")||Model->ActiveProductionTool())return false;
    const double Now=GetWorld()->GetTimeSeconds();
    if(Serial==ConsumedClovenSerial)return ClovenAttackWeapon==InstanceId&&Now<ClovenAttackUntil;
    if(ClovenReadyUntil<=0.||Now>=ClovenReadyUntil)return false;
    ClovenReadyUntil=0.;ConsumedClovenSerial=Serial;ClovenAttackWeapon=InstanceId;ClovenAttackUntil=Now+3.;
    return true;
}

void URuneSwordComponent::ServerBeginClovenAttack_Implementation(const FString& Weapon,uint32 Serial)
{
    if(Weapon==InstanceId)ClaimNetworkClovenAttack(Serial);
}

bool URuneSwordComponent::ApplyNetworkClovenAttack(FColdSteelSkillShot& Shot)
{
    auto* Pawn=Character.Get();
    if(!Pawn||!Pawn->HasAuthority()||Shot.AttackMeta!=RuneSwordGuardTuning::ClovenAttackMeta||!ClaimNetworkClovenAttack(Shot.GuardAttackSerial))return false;
    const auto Mods=ColdSteelMelee::EquippedModifiers(ColdSteelAuthority::ForPawn(Pawn));
    if(Mods.ClovenSeconds<=0)return false;
    Shot.DamagePanel.BasePhysical*=Mods.ClovenPhysical;
    Shot.DamagePanel.AddedPhysical*=Mods.ClovenPhysical;
    Shot.ToughnessDamageMultiplier*=Mods.ClovenToughness;
    return true;
}
