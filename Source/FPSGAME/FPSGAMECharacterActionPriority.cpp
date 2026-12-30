#include "FPSGAMECharacter.h"
#include "Items/FPSPotionUseComponent.h"
#include "Weapons/Throwables/FPSThrowableComponent.h"
#include "FPSGAMEPlayerController.h"
#include "UI/ColdSteelStatusModel.h"
#include "Skills/FPSFireballComponent.h"
#include "Skills/FPSQuickCombatComponent.h"
#include "Weapons/FPSGunplayAnimInstance.h"
#include "Weapons/PistolDualWieldComponent.h"
#include "Weapons/WeaponBipodDeploymentComponent.h"
#include "Weapons/RuneSwordComponent.h"
#include "Weapons/Shield/OffhandShieldComponent.h"
#include "Weapons/MeleeGuardComponent.h"
#include "Weapons/Bow/BowWeaponComponent.h"
#include "Weapons/Staff/StaffWeaponComponent.h"
#include "Weapons/Kukri/KukriWeaponComponent.h"
#include "Weapons/Spellbook/SpellbookComponent.h"
#include "Weapons/Unarmed/FPSUnarmedIdleComponent.h"
#include "Weapons/RuneOrbBladesComponent.h"
#include "Weapons/M16AstralOrreryComponent.h"
#include "Weapons/AKMFireLanceKineticComponent.h"
#include "Production/ProductionToolComponent.h"
#include "Fishing/FishingComponent.h"
#include "Movement/FPSTraversalComponent.h"
#include "Movement/FPSDoorPushComponent.h"
#include "Movement/FPSCharacterMovementComponent.h"
#include "Movement/PlayerGuardBreakComponent.h"
#include "Monsters/FPSCombatHealthComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"

void AFPSGAMECharacter::InterruptWeaponInspection()
{
    if(WeaponState!=EAKMWeaponState::Inspecting)return;
    // 星陨仪轨过热球核替换借用 Inspecting 状态机，属必播后摇动作，不可被右键/F/G/检视打断（切枪/受击/死亡走 ResetActionsForPriority）。
    if(const auto* Astral=FindComponentByClass<UM16AstralOrreryComponent>();Astral&&Astral->IsCoreSwapActive())return;
    // FinishWeaponAction advances the shot deadline to the original clip end.
    // An interrupted inspect must release its pose and input gate immediately.
    StopMechanicalAudio();
    WeaponState=EAKMWeaponState::Idle;
    WeaponStateElapsed=WeaponStateDuration=ActionElapsed=ActionDuration=0.f;
    ActiveActionAnimation=nullptr;
    ActionStartPosition=0.f;ActionPlayRate=1.f;
    M4ActionFramingAlpha=0.f;
    if(GunplayAnimation)
    {
        GunplayAnimation->ActionClip=nullptr;
        GunplayAnimation->ActionTime=GunplayAnimation->ActionAlpha=0.f;
    }
    SetAimingState(bAimHeld);
    ResumeWeaponPose();
}

bool AFPSGAMECharacter::IsSwitchingWeapon() const
{
    if(WeaponState==EAKMWeaponState::Equipping)return true;
    if(HasOffhandPistol() && DualPistols->IsEquipping())return true;
    if(RuneSword && RuneSword->IsEquipped() && RuneSword->IsEquipping())return true;
    if(Bow && Bow->IsEquipped() && Bow->GetStage()==EBowStage::Equip)return true;
    if(Staff && Staff->IsEquipping())return true;
    if(const auto* Kukri=FindComponentByClass<UKukriWeaponComponent>();Kukri && Kukri->IsEquipped() && Kukri->IsEquipping())return true;
    const auto* Tool=FindComponentByClass<UProductionToolComponent>();
    if(Tool && Tool->IsEquipped() && Tool->IsEquipping())return true;
    const auto* Fish=FindComponentByClass<UFishingComponent>();
    return Fish && Fish->IsEquipping();
}

bool AFPSGAMECharacter::CanStartQuickCombatPriority() const
{
    if(UFPSPotionUseComponent::BlocksWeaponAttack(this))return false;
    if(UFPSThrowableComponent::IsBlockingOtherHandActions(this))return false;
    if(IsOffhandReloadTransition())return false;
    if(const auto* Fish=FindComponentByClass<UFishingComponent>();Fish&&(Fish->IsActivelyFishing()||Fish->IsEquipping()))return false;
    if(Spellbook&&Spellbook->IsFocusActive())return false;
    if(IsDoorPushActive() || IsSwitchingWeapon() || bResolvingActionInterrupt || !IsLocallyControlled())return false;
    if(AFPSGAMEPlayerController::BlocksOngoingActions(Cast<APlayerController>(GetController())))return false;
    if(const auto* Health=FindComponentByClass<UFPSCombatHealthComponent>();Health && Health->IsDead())return false;
    if(const auto* Broken=FindComponentByClass<UPlayerGuardBreakComponent>();Broken && Broken->IsActive())return false;
    if(const auto* Guard=UMeleeGuardComponent::Find(this);Guard && Guard->IsGuardBreakActive())return false;
    if(QuickCombatPistol && QuickCombatPistol->IsOccupyingLeftHand())return false;
    if(RuneSword && RuneSword->IsQuickCombatActive())return false;
    const auto* Kukri=FindComponentByClass<UKukriWeaponComponent>();
    if(Kukri && Kukri->IsQuickCombatActive())return false;
    if(const auto* Shield=UOffhandShieldComponent::Find(this);Shield&&(Shield->IsShieldSlamActive()||Shield->IsShieldChargeActive()||Shield->IsShieldThrowActive()))return false;
    return bInventoryWeaponReady || HasOffhandSpellbook() || HasOffhandShield() || (RuneSword && RuneSword->IsEquipped()) || (Bow && Bow->IsEquipped()) || (Staff && Staff->IsEquipped())
        || (Kukri && Kukri->IsEquipped());
}

void AFPSGAMECharacter::InterruptActionsForPriority(bool bWeaponSwitch)
{
    ReleaseThermalPresentation();
    if(bResolvingActionInterrupt)return;
    if(BipodDeployment)BipodDeployment->Release(true);
    auto* Profile=GetGameInstance()?GetGameInstance()->GetSubsystem<UColdSteelStatusModel>():nullptr;
    // A successful equipment transaction has already published the NEW item.
    // Never sync the outgoing gun's counters into that newly equipped instance.
    if(Profile && !bWeaponSwitch)Profile->SyncRuntime();
    {
        TGuardValue<bool> Resolving(bResolvingActionInterrupt,true);
        CancelOffhandReload();
        PreserveInterruptedM870Pump();
        if(DoorPush)DoorPush->Cancel();
        if(auto* Potion=FindComponentByClass<UFPSPotionUseComponent>())Potion->Cancel();
        if(auto* Throwable=FindComponentByClass<UFPSThrowableComponent>())Throwable->Cancel(true);
        if(auto* Magic=FindComponentByClass<UFPSFireballComponent>())Magic->InterruptForPriority();
        if(QuickCombatPistol)QuickCombatPistol->Cancel();
        if(auto* Shield=UOffhandShieldComponent::Find(this)){Shield->SetThrowAimPreview(false);Shield->CancelShieldSlam();Shield->CancelShieldCharge();}
        // Cancel the draw before FireReleased: priority interrupts never loose an arrow.
        if(Bow && Bow->IsEquipped())Bow->CancelAction();
        if(Staff && Staff->IsEquipped())Staff->CancelAction();
        if(Spellbook)Spellbook->CancelFocus();
        if(auto* Unarmed=FindComponentByClass<UFPSUnarmedIdleComponent>())Unarmed->CancelAttack();
        if(auto* Kukri=FindComponentByClass<UKukriWeaponComponent>();Kukri && Kukri->IsBusy())Kukri->CancelAction();
        if(RuneSword && (RuneSword->IsBusy() || RuneSword->IsInspecting()))RuneSword->CancelAction();
        if(auto* Guard=UMeleeGuardComponent::Find(this))Guard->ClearGuard();
        if(bWeaponSwitch && RuneOrbBlades)RuneOrbBlades->EndOrbit();
        if(auto* Tool=FindComponentByClass<UProductionToolComponent>())Tool->CancelUse();
        if(auto* Fish=FindComponentByClass<UFishingComponent>();Fish&&Fish->IsActivelyFishing())Fish->CancelFishing(true);
        if(Traversal && IsTraversing())Traversal->Cancel();
        if(auto* Movement=Cast<UFPSCharacterMovementComponent>(GetCharacterMovement()))Movement->CancelDodge();
        if(bIsSliding)StopSlide(false);
        InterruptReload();
        if(auto* Astral=FindComponentByClass<UM16AstralOrreryComponent>())Astral->CancelAllActions();
        if(auto* FLKinetic=FindComponentByClass<UAKMFireLanceKineticComponent>())FLKinetic->CancelThrustPresentation();
        if(HasOffhandPistol())DualPistols->InterruptActions();
        CancelAmmoSelection();
        if(IsLocallyControlled()&&Profile)Profile->CancelSpellAimPreview();
        FireReleased();AimReleased();
        bReloadAfterCasting=bRevolverReloadAfterFire=bPistolShotPending=false;
        bPendingEmptyReload=bReloadAmmoCommitted=bReloadCycleOnly=false;
        ReloadResumeElapsed=0.f;
        PendingAmmoType.Reset();PendingAmmoWeapon.Reset();
        StopMechanicalAudio();
        WeaponState=EAKMWeaponState::Idle;
        bMW19MeleeHitSwitched=false;
        WeaponStateElapsed=WeaponStateDuration=ActionElapsed=ActionDuration=0.f;
        ActiveActionAnimation=nullptr;M4ActionFramingAlpha=0.f;
        if(GunplayAnimation)GunplayAnimation->ActionAlpha=0.f;
    }
    // Refund/cooldown transactions deliberately defer nested presentation refresh.
    // Equipment changes are refreshed by their caller after all cancellations.
    if(Profile && !bWeaponSwitch)ApplyColdSteelProfile(Profile);
}

void AFPSGAMECharacter::PrepareWeaponForFireLanceCharge()
{
    // Foot/air Jet-Lance Charge takes immediate 1P skeletal ownership (A_AKM_MW19_firelance_miss / _hit).
    // Release pre-existing held fire/ADS and cleanly clear interruptible upper-body firearm actions
    // (reload, draw, inspect, fire-mode flick, quick-combat, or leftover fire tail) so UpdateActionPose
    // never cancels the thrust on frame 0; a fresh LMB/RMB click mid-dash still fires/aims immediately.
    FireReleased();
    AimReleased();
    InterruptWeaponInspection();
    CancelRifleFireSelectorPresentation(false);
    if (IsReloading())
        InterruptReload();
    if (WeaponState == EAKMWeaponState::Equipping && bInventoryWeaponReady)
    {
        StopMechanicalAudio();
        WeaponStateDuration = WeaponStateElapsed;
        FinishWeaponAction();
    }
    else if (WeaponState == EAKMWeaponState::QuickCombat)
    {
        if (QuickCombatPistol) QuickCombatPistol->Cancel();
        StopMechanicalAudio();
        WeaponState = EAKMWeaponState::Idle;
        WeaponStateElapsed = WeaponStateDuration = 0.f;
        bMW19MeleeHitSwitched = false;
        MechanicalCueTimes.Reset();
        MechanicalCueSounds.Reset();
        MechanicalCueGains.Reset();
        NextMechanicalCue = 0;
    }
    if (WeaponState == EAKMWeaponState::Idle)
    {
        ActiveActionAnimation = nullptr;
        ActionElapsed = ActionDuration = 0.f;
        M4ActionFramingAlpha = 0.f;
    }
    MW19AdsTransitionAge = -1.f;
}
