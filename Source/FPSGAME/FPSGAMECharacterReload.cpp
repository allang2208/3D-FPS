#include "FPSGAMECharacter.h"
#include "Characters/FPSPlayerBodyComponent.h"
#include "FPSGAMEPlayerController.h"
#include "UI/ColdSteelStatusModel.h"
#include "Weapons/DanWesson715WeaponAssets.h"
#include "Weapons/RevolverCaseSubsystem.h"
#include "Components/SkeletalMeshComponent.h"
#include "Weapons/RSH12WeaponAssets.h"
#include "Weapons/G18WeaponAssets.h"
#include "Weapons/FPSGunplayAnimInstance.h"
#include "Weapons/LMG201WeaponAssets.h"
#include "Weapons/M249SideMagazine.h"
#include "Weapons/PistolDualWieldComponent.h"
#include "Weapons/AKMFireLanceKineticComponent.h"
#include "Monsters/FPSCombatHealthComponent.h"
#include "Animation/AnimSequence.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Multiplayer/ColdSteelPlayerState.h"

bool AFPSGAMECharacter::NeedsReloadCycle() const
{
    const auto* Profile=NetShadowProfile?NetShadowProfile.Get():GetGameInstance()?GetGameInstance()->GetSubsystem<UColdSteelStatusModel>():nullptr;
    const auto* Item=Profile?Profile->FindItem(ActiveInventoryWeapon):nullptr;
    return Item && WeaponReloadStages::NeedsCycle(*Item);
}

void AFPSGAMECharacter::NotifyCowboyReload()
{
    if(const UWorld* World=GetWorld())CowboyReloadHintUntil=World->GetTimeSeconds()+2.0;
}

float AFPSGAMECharacter::GetCowboyReloadHintOpacity() const
{
    const UWorld* World=GetWorld();
    return World?FMath::Clamp(float((CowboyReloadHintUntil-World->GetTimeSeconds())/.3),0.f,1.f):0.f;
}

void AFPSGAMECharacter::TryCowboyReload()
{
    if(GetNetMode()==NM_Client)return;
    if(HasAuthority()&&!IsLocallyControlled())
    {if(auto* PS=GetPlayerState<AColdSteelPlayerState>())PS->PistolCowboyReload();return;}
    if(DualPistols && DualPistols->IsActive())
    {
        DualPistols->TryCowboyReload();
        return;
    }
    if(!bInventoryWeaponReady || !IsPistolWeapon())return;
    auto* Profile=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    const FString WeaponId=ActiveInventoryWeapon;
    if(!Profile || Profile->ReloadCowboyPistol(WeaponId,MagazineCapacity)<=0)return;
    // Publish ammo first: a failed save or an empty pouch must leave any ongoing
    // reload untouched. Successful publication already refreshed the counters.
    InterruptReload();
    bRevolverReloadAfterFire=bReloadAfterCasting=false;
    PendingAmmoType.Reset();PendingAmmoWeapon.Reset();
    auto* Sound=bUseDanWesson715?MagOutSound.Get():MagInsertSound.Get();
    PlaySound2D(Sound,.8f);
    if(auto* Body=FindComponentByClass<UFPSPlayerBodyComponent>())Body->ReportGunMechanical(0,Sound,.8f);
}

void AFPSGAMECharacter::InitializeReloadStages(bool CycleOnly)
{
    if(GetNetMode()==NM_Client)
    {
        auto* PS=GetPlayerState<AColdSteelPlayerState>();
        if(!PS || ((IsPistolWeapon() || PS->UsesMagazineAuthority(ActiveInventoryWeapon)) &&
            !PS->RequestPistolReload(ActiveInventoryWeapon,PendingAmmoType))){InterruptReload();return;}
    }
    ReloadStages=WeaponReloadStages::ForWeapon(ActiveInventoryWeaponDefinition,bPendingEmptyReload,
        bDrumInstalled,bRevolverSingleReload,RevolverReloadCount);
    if(bUseDanWesson715)
    {
        using namespace DanWesson715WeaponAssets;
        if(!bRevolverSingleReload)
            ReloadStages={SpeedCODSeat,SpeedCODCycleBegin,SpeedCODClose};
        else
            ReloadStages={
                SingleCODSeatTime(RevolverReloadCount,0,bPendingEmptyReload),
                SingleCODCycleBegin(RevolverReloadCount,bPendingEmptyReload),
                SingleCODCloseLock(RevolverReloadCount,bPendingEmptyReload)};
    }
    if(IsG18Weapon() && ActiveActionAnimation)
        ReloadStages=G18WeaponAssets::Contacts(bPendingEmptyReload,ActiveActionAnimation->GetPlayLength()).Stages;
    if(HasLMG201ClothBox())ReloadStages={LMG201WeaponAssets::ClothEventTime(LMG201WeaponAssets::ClothBoxSeat,bPendingEmptyReload),
        LMG201WeaponAssets::ClothEventTime(LMG201WeaponAssets::ClothBoxSeat,bPendingEmptyReload),
        LMG201WeaponAssets::ClothEventTime(LMG201WeaponAssets::ClothCoverClose,bPendingEmptyReload)};
    if(HasM249SideMagazine())ReloadStages=bPendingEmptyReload
        ? FWeaponReloadStages{M249SideMagazine::EmptyInsert,M249SideMagazine::CycleBegin,M249SideMagazine::ChargeClosed}
        : FWeaponReloadStages{M249SideMagazine::Insert,M249SideMagazine::Insert,M249SideMagazine::Insert};
    bReloadCycleOnly=CycleOnly;
    bReloadAmmoCommitted=CycleOnly;
    ReloadResumeElapsed=0.f;
    if(!bUsingM4Infima && !UsesMW19RifleMotion() && !HasLMG201ClothBox() && bPendingEmptyReload && MechanicalCueTimes.Num()>=5)
    {
        // The installed AKM/A762 clips pull at 314 and release at 344 (120 Hz).
        // Keep these audible when resuming at frame 270 instead of replaying
        // the obsolete early charge cues from the original source table.
        MechanicalCueTimes[3]=ReloadRuntimeTime(314.f/120.f);
        MechanicalCueTimes[4]=ReloadRuntimeTime(344.f/120.f);
    }
    if(!CycleOnly)return;
    // Retain the complete source/runtime mapping, including the nonlinear drum
    // clock. Only move its origin; ammo, sounds and camera consume that same clock.
    ReloadResumeElapsed=ReloadRuntimeTime(ReloadStages.CycleBegin);
    WeaponActionStartedAt-=ReloadResumeElapsed;
    WeaponStateElapsed=ActionElapsed=ReloadResumeElapsed;
    RevolverReloadCommitted=RevolverReloadCount;
    bRevolverCasesCleared=true;
    const float CueClock=(bUsingM4Infima||UsesMW19RifleMotion()||HasLMG201ClothBox())?ReloadStages.CycleBegin:ReloadResumeElapsed;
    while(NextMechanicalCue<MechanicalCueTimes.Num() && MechanicalCueTimes[NextMechanicalCue]<CueClock)
        ++NextMechanicalCue;
}

bool AFPSGAMECharacter::AdvanceReloadStages()
{
    if(IsTubeShotgunWeapon())return AdvanceSuper90Reload();
    auto* Profile=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if(!Profile || !ActiveActionAnimation){InterruptReload();return false;}
    const float Source=ReloadSourceTime(WeaponStateElapsed);
    if(UsesBasiliskMotion() && !bReloadCycleOnly && IsLocallyControlled() && !HasOffhandPistol() &&
       GunplayAnimation && AKMViewmodel && AKMViewmodel->IsRegistered())
    {
        const float At=RevolverCases::ReleaseTime(!bRevolverSingleReload,bPendingEmptyReload);
        auto* Cases=GetWorld()->GetSubsystem<URevolverCaseSubsystem>();
        if(Cases && Source+1.e-6f>=At && Cases->IsArmed(this))
        {
            // Sample the actual extraction pose, before the animation's old
            // flight or the ammo receipt hides the individual case sockets.
            auto& Pose=*GunplayAnimation;
            const auto OldClip=Pose.ActionClip;
            const float OldTime=Pose.ActionTime,OldAlpha=Pose.ActionAlpha;
            const int32 OldCases=Pose.RevolverCartridges;
            Pose.ActionClip=ActiveActionAnimation;
            Pose.ActionAlpha=1.f;Pose.ActionTime=At;
            Pose.RevolverCartridges=MagazineCapacity;
            AKMViewmodel->TickAnimation(0.f,false);
            AKMViewmodel->RefreshBoneTransforms();
            Cases->ReleaseSingle(this,AKMViewmodel,FMath::Max(0.f,WeaponStateElapsed-ReloadRuntimeTime(At)));
            Pose.ActionClip=OldClip;Pose.ActionTime=OldTime;
            Pose.ActionAlpha=OldAlpha;Pose.RevolverCartridges=OldCases;
        }
    }
    const auto* AmmoPS=GetNetMode()==NM_Client?GetPlayerState<AColdSteelPlayerState>():nullptr;
    if(GetNetMode()==NM_Client && (!AmmoPS || IsPistolWeapon() || AmmoPS->UsesMagazineAuthority(ActiveInventoryWeapon)))
    {
        if(bUseDanWesson715&&bRevolverSingleReload)
            while(RevolverReloadCommitted<RevolverReloadCount&&Source+1.e-6f>=DanWesson715WeaponAssets::SingleCODSeatTime(RevolverReloadCount,RevolverReloadCommitted,bPendingEmptyReload))
            {++RevolverReloadCommitted;bReloadAmmoCommitted=true;PendingAmmoType.Reset();PendingAmmoWeapon.Reset();}
        else if(Source+1.e-6f>=ReloadStages.Insert)
        {bReloadAmmoCommitted=true;PendingAmmoType.Reset();PendingAmmoWeapon.Reset();}
        BeginOffhandReloadReturnIfReady(Source);return true;
    }
    if(bUseDanWesson715 && !bReloadCycleOnly)
    {
        if(!bRevolverCasesCleared && PendingAmmoType.IsEmpty())
        {
            const float At = !bRevolverSingleReload
                ? DanWesson715WeaponAssets::SpeedCODCaseClear
                : DanWesson715WeaponAssets::SingleCODCaseRelease(bPendingEmptyReload);
            if(Source+1.e-6f>=At)
            {
                if(!Profile->ClearRevolverSpentCases(!bRevolverSingleReload)){InterruptReload();return false;}
                bRevolverCasesCleared=true;
            }
        }
        if(bRevolverSingleReload)
        {
            while(RevolverReloadCommitted<RevolverReloadCount && Source+1.e-6f>=DanWesson715WeaponAssets::SingleCODSeatTime(RevolverReloadCount,RevolverReloadCommitted,bPendingEmptyReload))
            {
                const bool Last=RevolverReloadCommitted+1==RevolverReloadCount;
                const bool Switching=!PendingAmmoType.IsEmpty();
                const bool Inserted=Switching
                    ? Profile->CommitAmmoSwitch(PendingAmmoWeapon,PendingAmmoType,MagazineCapacity,true,1,Last)
                    : Profile->ConsumeAmmo(1,Last,true,true)==1;
                if(!Inserted){InterruptReload();return false;}
                PendingAmmoType.Reset();PendingAmmoWeapon.Reset();
                bRevolverCasesCleared=true;
                bReloadAmmoCommitted=true;
                ++RevolverReloadCommitted;
            }
        }
    }
    if(!bReloadAmmoCommitted && !(bUseDanWesson715 && bRevolverSingleReload) && Source+1.e-6f>=ReloadStages.Insert)
    {
        const int32 PendingCycle=HasLMG201ClothBox()?2:bPendingEmptyReload || bUseDanWesson715 ? 1
            : (ActiveInventoryWeaponDefinition==TEXT("ue_pkm_lowpoly") || (ActiveInventoryWeaponDefinition==TEXT("ue_m249") && !HasM249SideMagazine())) ? 2 : 0;
        const bool Inserted=!PendingAmmoType.IsEmpty()
            ? Profile->CommitAmmoSwitch(PendingAmmoWeapon,PendingAmmoType,MagazineCapacity,PendingCycle)
            : Profile->ConsumeAmmo(MagazineCapacity-MagazineAmmo,true,false,PendingCycle)>0;
        if(!Inserted){InterruptReload();return false;}
        bReloadAmmoCommitted=true;
        PendingAmmoType.Reset();PendingAmmoWeapon.Reset();
    }
    if(bReloadAmmoCommitted && Source+1.e-6f>=ReloadStages.Ready && NeedsReloadCycle())
        if(!Profile->CompleteWeaponReloadCycle(ActiveInventoryWeapon)){InterruptReload();return false;}
    BeginOffhandReloadReturnIfReady(Source);
    return true;
}

void AFPSGAMECharacter::InterruptReload()
{
    if(GetNetMode()==NM_Client)
        if(auto* PS=GetPlayerState<AColdSteelPlayerState>())PS->CancelPistolReload(ActiveInventoryWeapon);
    ReturnOffhandAfterReload();
    if(IsOffhandReloadTransition())
    {PendingAmmoType.Reset();PendingAmmoWeapon.Reset();bReloadAfterCasting=bRevolverReloadAfterFire=false;}
    if(IsTubeShotgunWeapon()&&GetNetMode()==NM_Client)
        if(auto* PS=GetPlayerState<AColdSteelPlayerState>())PS->CancelSuper90Reload(false);
    if(WeaponState!=EAKMWeaponState::Reloading && WeaponState!=EAKMWeaponState::ReloadingEmpty)return;
    StopMechanicalAudio();
    WeaponStateDuration=FMath::Max(0.f,float(GetWorld()->GetTimeSeconds()-WeaponActionStartedAt));
    FinishWeaponAction();
    ActiveActionAnimation=nullptr;ActionElapsed=ActionDuration=0.f;
    if(GunplayAnimation)GunplayAnimation->ActionAlpha=0.f;
    bPendingEmptyReload=false;
}

void AFPSGAMECharacter::ServicePendingReloadCycle()
{
    if(IsM24Weapon()&&bM24DeferReloadTail)return; // An interrupted reload resumes on R/fire, not on draw.
    if(GetNetMode()==NM_Client)
        if(const auto* PS=GetPlayerState<AColdSteelPlayerState>();PS&&PS->IsPistolReloadPending(ActiveInventoryWeapon))return;
    if(IsTubeShotgunWeapon()&&GetNetMode()==NM_Client)
        if(const auto* PS=GetPlayerState<AColdSteelPlayerState>();PS&&PS->IsSuper90ReloadPending())return;
    if(IsDualWieldingPistols() || !bInventoryWeaponReady || IsWeaponBusy() || IsChoosingAmmo()
        || IsCastBlockingLeftHandAction() || IsShieldThrowBlockingLeftHand() || !NeedsReloadCycle())return;
    if(const auto* FL=FindComponentByClass<UAKMFireLanceKineticComponent>(); FL && (FL->IsJetChargeActive() || FL->IsLanceThrustPresenting()))return;
    if(AFPSGAMEPlayerController::BlocksOngoingActions(Cast<APlayerController>(GetController())))return;
    if(const auto* Health=FindComponentByClass<UFPSCombatHealthComponent>();Health && Health->IsDead())return;
    ReloadPressed();
}
