#include "FPSGAMECharacter.h"
#include "Weapons/RuneSwordComponent.h"
#include "Weapons/WoodenTorchComponent.h"
#include "Weapons/Bow/BowWeaponComponent.h"
#include "Weapons/Bow/BowArmsMeshComponent.h"
#include "Weapons/Staff/StaffWeaponComponent.h"
#include "Weapons/Staff/StaffOffhandMeleeComponent.h"
#include "Weapons/Spellbook/SpellbookComponent.h"
#include "Weapons/Shield/OffhandShieldComponent.h"
#include "Weapons/Kukri/OffhandKukriComponent.h"
#include "Weapons/Kukri/KukriWeaponComponent.h"
#include "Weapons/Kukri/KukriArmsMeshComponent.h"
#include "Weapons/Unarmed/FPSUnarmedIdleComponent.h"
#include "Weapons/PistolDualWieldComponent.h"
#include "Items/FPSPotionUseComponent.h"
#include "Production/ProductionToolComponent.h"
#include "Fishing/FishingComponent.h"

bool AFPSGAMECharacter::CanBeginConsumableUse() const
{
    if(IsShieldThrowBlockingLeftHand())return false;
    if(Staff&&Staff->IsPairedTorchSwing())return false;
    if(Staff&&Staff->IsQuickCombatActive())
        if(const auto* Torch=FindComponentByClass<UWoodenTorchComponent>();Torch&&Torch->UsesQuickAttack())return false;
    if(IsOffhandReloadActive())
        if(const auto* Torch=FindComponentByClass<UWoodenTorchComponent>();Torch&&Torch->HoldsLeft())return false;
    if(IsDodging() || IsSliding() || IsChoosingAmmo())return false;
    if(IsResolvingActionInterrupt() || IsTraversing() || IsCastBlockingLeftHandAction() || IsSpellGestureBlocking())return false;
    if(const auto* Use=FindComponentByClass<UFPSPotionUseComponent>();Use&&Use->IsReturningBow())return false;
    if(HasOffhandPistol() && (DualPistols->HandBusy(0) || DualPistols->HandBusy(1)))return false;
    if(const auto* Pair=FindComponentByClass<UStaffOffhandMeleeComponent>();Pair&&Pair->IsEquipped()&&Pair->IsActionPresentationActive())return false;
    // Only the equipped family owns this gate. The inactive firearm clock/ADS
    // and a menu-hidden staff must not lock a sword, tool or empty hand.
    if(RuneSword && RuneSword->IsEquipped())return RuneSword->CanReleaseSupportHand();
    if(const auto* Blade=FindComponentByClass<UKukriWeaponComponent>();Blade&&Blade->IsEquipped())return !Blade->IsBusy();
    if(const auto* Tool=FindComponentByClass<UProductionToolComponent>();Tool && Tool->IsEquipped())
    {
        if(Tool->IsFishingRodEquipped())
        {
            const auto* Fish=FindComponentByClass<UFishingComponent>();
            return !(Fish&&(Fish->IsActivelyFishing()||Fish->IsEquipping()));
        }
        return !Tool->IsBusy();
    }
    if(Bow && Bow->IsEquipped())
    {
        if(Bow->CastTransfer()>0.f)return false; // complete the previous hand's recovery first
        switch(Bow->GetStage())
        {
        case EBowStage::Stowed: case EBowStage::Ready: case EBowStage::DrawEntry:
        case EBowStage::Drawing: case EBowStage::Holding: case EBowStage::LetDown:return true;
        default:return false; // equip, nock, release/recovery and melee keep their clock
        }
    }
    if(Staff && Staff->HasMeleeMoveset())return !Staff->IsBusy();
    if(HasOffhandPistol())return true; // the offhand controller owns both pistol clocks
    if(!bInventoryWeaponReady)return true;
    // Single firearms can be in Idle while their trigger or recoil clip is still active.
    const bool PlayingShot = ActiveActionAnimation && ActionElapsed < ActionDuration &&
        (ActiveActionAnimation == FireAnimation || ActiveActionAnimation == AimFireAnimation ||
         ActiveActionAnimation == PistolFireLastAnimation || ActiveActionAnimation == PistolAimFireLastAnimation);
    if(bFireHeld || bPistolShotPending || BurstShotsRemaining > 0 || PlayingShot)return false;
    return WeaponState==EAKMWeaponState::Idle || WeaponState==EAKMWeaponState::Inspecting;
}

void AFPSGAMECharacter::PrepareForConsumableUse()
{
    InterruptWeaponInspection();
    if(Spellbook)Spellbook->CancelFocus();
    // Clearing intent is essential: holding RMB must not reacquire ADS next tick.
    bAimHeld=false;SetAimingState(false);
    if(RuneSword && RuneSword->IsEquipped() && (RuneSword->IsBusy() || RuneSword->IsInspecting()))
        RuneSword->CancelAction(); // eligibility admitted only guard/return/inspect
    if(Bow && Bow->IsEquipped()&&!Bow->BeginCastHandoff())Bow->CancelAction(); // shared support transfer; retain the nocked arrow
    if(auto* Fish=FindComponentByClass<UFishingComponent>();Fish&&Fish->IsActivelyFishing())Fish->CancelFishing(true);
}

USkeletalMeshComponent* AFPSGAMECharacter::ConsumableHands() const
{
    if(const auto* Torch=FindComponentByClass<UWoodenTorchComponent>();Torch&&Torch->HoldsLeft())return Torch->HandForMotion(1);
    if(const auto* Pair=FindComponentByClass<UStaffOffhandMeleeComponent>();Pair&&Pair->IsEquipped())return Pair->ArmsMesh();
    if(HasOffhandSpellbook())return Spellbook->ArmsMesh();
    if(const auto* Shield=UOffhandShieldComponent::Find(this);Shield&&Shield->IsEquipped())return Shield->ArmsMesh();
    if(const auto* OffhandKukri=FindComponentByClass<UOffhandKukriComponent>();OffhandKukri&&OffhandKukri->IsEquipped())return OffhandKukri->ArmsMesh();
    if(HasOffhandPistol())return DualPistols->Hand(1).Mesh.Get();
    if(const auto* Blade=FindComponentByClass<UKukriWeaponComponent>();Blade&&Blade->IsEquipped())return Blade->ArmsMesh();
    if(RuneSword && RuneSword->IsEquipped())return RuneSword->ArmsMesh();
    if(const auto* Tool=FindComponentByClass<UProductionToolComponent>();Tool && Tool->IsEquipped())return Tool->ArmsMesh();
    if(Bow && Bow->IsEquipped())return Bow->ArmsMesh();
    if(Staff && Staff->HasMeleeMoveset())return Staff->ArmsMesh();
    if(UnarmedIdle && UnarmedIdle->IsEquipped())return UnarmedIdle->ArmsMesh();
    return bInventoryWeaponReady ? AKMViewmodel.Get() : nullptr;
}
