#include "FPSGAMECharacter.h"
#include "Items/FPSPotionUseComponent.h"
#include "Weapons/Throwables/FPSThrowableComponent.h"
#include "FPSGAMEPlayerController.h"
#include "UI/ColdSteelAmmoWheel.h"
#include "UI/ColdSteelMagicWheel.h"
#include "UI/ColdSteelStatusModel.h"
#include "Weapons/PistolDualWieldComponent.h"
#include "Weapons/Bow/BowWeaponComponent.h"
#include "Monsters/FPSCombatHealthComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerInput.h"
#include "InputCoreTypes.h"
#include "Skills/FPSIceWallComponent.h"
#include "Skills/FPSElementalArrowComponent.h"

bool AFPSGAMECharacter::IsElementArrowWheelOpen() const
{const auto* E=FindComponentByClass<UFPSElementalArrowComponent>();return E&&E->IsWheelOpen();}

namespace
{
    /**
     * Turn/LookUp 收到的是经过轴灵敏度缩放后的鼠标轴值。DefaultInput.ini 里
     * MouseX/MouseY 的 Sensitivity 是 0.07，所以 1 个屏幕像素只产生 0.07 轴值；
     * 轮盘按像素定义手感，必须在输入层还原。灵敏度从玩家输入配置读取而不是写死，
     * 改轴配置之后轮盘不必跟着改；读不到时才退回引擎默认 0.07。
     */
    float MouseAxisToScreenPixels(const APlayerController* PC)
    {
        FInputAxisProperties Properties;
        const float Sensitivity = (PC && PC->PlayerInput &&
            PC->PlayerInput->GetAxisProperties(EKeys::MouseX, Properties) &&
            Properties.Sensitivity > KINDA_SMALL_NUMBER) ? Properties.Sensitivity : 0.07f;
        return 1.f / Sensitivity;
    }
}

void AFPSGAMECharacter::ReloadInputPressed()
{
    if(UFPSPotionUseComponent::BlocksWeaponAttack(this))return;
    if(UFPSThrowableComponent::IsBlockingOtherHandActions(this))return;
    UFPSThrowableComponent::DropHandheldForOtherAction(this);
    InterruptWeaponInspection();
    if(bReloadInputHeld||IsAmmoWheelOpen())return;
    const auto* PC=Cast<APlayerController>(Controller);
    if(!PC||PC->bShowMouseCursor||AFPSGAMEPlayerController::BlocksOngoingActions(PC))return;
    auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    auto* IceWall=FindComponentByClass<UFPSIceWallComponent>();
    if(Model&&Model->HasEquippedStaff())
    {
        // Allow short-tap R to toggle prepared IceWall height even during the 0.50s post-gather hand recovery,
        // while still holding R (>=0.30s) to open the MagicWheel cleanly!
        const bool bIceWallReady=IceWall&&IceWall->IsPrepared();
        if(IsSwitchingWeapon()||IsTraversing()||IsWeaponBusy()||(!bIceWallReady&&IsSpellGestureBlocking()))return;
        bSelectingMagic=true;bReloadInputHeld=true;ReloadInputStarted=GetWorld()->GetTimeSeconds();
        AmmoSelectionWeapon=Model->Equipped()->InstanceId;return;
    }
    if(IceWall&&IceWall->ToggleShape())return;
    const auto* Gun=Model?Model->ActiveFirearm():nullptr;
    if(Model&&DualPistols&&DualPistols->IsOffhandOnly())Gun=Model->FindItem(DualPistols->Hand(1).Item.InstanceId);
    const auto* Off=Model&&IsDualWieldingPistols()?Model->Equipped(Gun&&Gun->Cell==6?8:11):nullptr;
    const bool bBow = Bow && Bow->IsEquipped() && Model && Model->ActiveBow();
    // R while drawing deliberately lets the string down; the arrow stays reserved.
    if(bBow && Bow->IsDrawing()){Bow->CancelAction(false);return;}
    if(!Gun||(!bInventoryWeaponReady&&!HasOffhandPistol()&&!bBow)||(bBow&&Bow->IsBusy()))return;
    // A reload on one hand must not swallow R for the other hand. In this
    // state R requests reloads directly; the ammo wheel stays unavailable.
    if(HasOffhandPistol()&&DualPistols->IsReloading()){ReloadPressed();return;}
    if(IsShieldThrowBlockingLeftHand())
    {
        if(Model)Model->PostNotice(TEXT("盾牌未归手"), TEXT("飞盾归手前暂不可换弹"));
        return;
    }
    if(Model->CompatibleAmmo(*Gun).Num()<=1&&(!Off||Model->CompatibleAmmo(*Off).Num()<=1)){ReloadPressed();return;}
    if(IsWeaponBusy()||IsCastBlockingLeftHandAction()||IsShieldThrowBlockingLeftHand()||IsTraversing())return;
    bReloadInputHeld=true;ReloadInputStarted=GetWorld()->GetTimeSeconds();AmmoSelectionWeapon=Gun->InstanceId;
}
void AFPSGAMECharacter::UpdateAmmoSelection()
{
    if(IsElementArrowWheelOpen())return; // The elemental ability owns this wheel and its cancellation.
    if(!IsChoosingAmmo())return;
    const auto* PC=Cast<APlayerController>(Controller);
    const auto* Health=FindComponentByClass<UFPSCombatHealthComponent>();
    auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    const bool Focused=!FSlateApplication::IsInitialized()||FSlateApplication::Get().IsActive();
    if(bSelectingMagic)
    {
        const auto* IceWall=FindComponentByClass<UFPSIceWallComponent>();
        const bool bIceWallReady=IceWall&&IceWall->IsPrepared();
        if(!PC||PC->bShowMouseCursor||AFPSGAMEPlayerController::BlocksOngoingActions(PC)||!Focused||
            (Health&&Health->IsDead())||IsTraversing()||IsSwitchingWeapon()||IsWeaponBusy()||(!bIceWallReady&&IsSpellGestureBlocking())||
            !Model||!Model->HasEquippedStaff()||Model->Equipped()->InstanceId!=AmmoSelectionWeapon)
        {CancelAmmoSelection();return;}
        if(bReloadInputHeld&&!MagicWheel&&GetWorld()->GetTimeSeconds()-ReloadInputStarted>=.30)
        {
            if(IsSpellGestureBlocking())return;
            // The wheel consumes shortcut key-up events as well as mouse buttons.
            // Clear both input sources before taking ownership so a Q/E/X preview cannot stick.
            Model->CancelSpellAimPreview();
            // Busy guards already exclude attacks. FireReleased also cancels spellbook focus;
            // selecting a staff spell must keep that independent offhand state and its bonuses.
            AimReleased();if(DualPistols)DualPistols->CancelInputs();
            MagicWheel=CreateWidget<UColdSteelMagicWheel>(Cast<APlayerController>(Controller));
            if(MagicWheel){MagicWheel->Configure(nullptr);MagicWheel->AddToViewport(45);}
            else CancelAmmoSelection();
        }
        return;
    }
    if(!PC||PC->bShowMouseCursor||AFPSGAMEPlayerController::BlocksOngoingActions(PC)||!Focused||
        (Health&&Health->IsDead())||IsTraversing()||IsWeaponBusy()||IsCastBlockingLeftHandAction()||IsShieldThrowBlockingLeftHand()||
        (Bow&&Bow->IsEquipped()&&Bow->IsBusy())||
        !Model||(!Model->ActiveFirearm()&&!HasOffhandPistol())||(Model->ActiveFirearm()&&Model->ActiveFirearm()->InstanceId!=AmmoSelectionWeapon
            && !(HasOffhandPistol()&&DualPistols->Hand(1).Item.InstanceId==AmmoSelectionWeapon)))
    {CancelAmmoSelection();return;}
    if(bReloadInputHeld&&!AmmoWheel&&GetWorld()->GetTimeSeconds()-ReloadInputStarted>=.30)
    {
        FireReleased();AimReleased();if(DualPistols)DualPistols->CancelInputs();
        AmmoWheel=CreateWidget<UColdSteelAmmoWheel>(Cast<APlayerController>(Controller));
        if(AmmoWheel)
        {
            // 双持手枪：左右两个圆盘同时弹出（左副手、右主手），复用步枪那套圆盘；
            // 两盘共用一根自由指针，鼠标移到哪个盘里就改哪只手的弹种，不需要再点键选手。
            if(IsDualWieldingPistols())AmmoWheel->OpenForDualPistols(DualPistols->Hand(0).Item.InstanceId,DualPistols->Hand(1).Item.InstanceId);
            else AmmoWheel->OpenForWeapon(AmmoSelectionWeapon);
            AmmoWheel->AddToViewport(45);
            // 两把枪都取不到物品时没有盘可画，直接当作取消。
            if(!AmmoWheel->HasDiscs())CancelAmmoSelection();
        }
        else CancelAmmoSelection();
    }
}
void AFPSGAMECharacter::MoveAmmoPointer(FVector2D Delta)
{
    if(auto* E=FindComponentByClass<UFPSElementalArrowComponent>())E->MovePointer(Delta*MouseAxisToScreenPixels(Cast<APlayerController>(Controller)));
    // 轴值 → 屏幕像素；轮盘内部再按 fps.AmmoWheel.PixelsPerRadius 换算成半径比例。
    // MouseY 的 Scale=-1 已体现在传入值里，这里只换算单位，不翻转方向。
    if(AmmoWheel)AmmoWheel->MovePointer(Delta*MouseAxisToScreenPixels(Cast<APlayerController>(Controller)));
    if(MagicWheel)MagicWheel->MovePointer(Delta*MouseAxisToScreenPixels(Cast<APlayerController>(Controller)));
}
void AFPSGAMECharacter::ReloadInputReleased()
{
    if(bSelectingMagic)
    {
        const bool WasOpen=MagicWheel!=nullptr;
        const int32 Target=MagicWheel?MagicWheel->SelectedSlot():INDEX_NONE;
        const bool CommitSelection=MagicWheel&&(Target>=0||MagicWheel->ClearsSelection());
        auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
        const bool SameStaff=Model&&Model->HasEquippedStaff()&&Model->Equipped()->InstanceId==AmmoSelectionWeapon;
        CancelAmmoSelection();
        if(!SameStaff)return;
        if(WasOpen){if(CommitSelection)Model->SelectMagic(Target);}
        else if(auto* IceWall=FindComponentByClass<UFPSIceWallComponent>();!IceWall||!IceWall->ToggleShape())ReloadPressed();
        return;
    }
    if(AmmoWheel)
    {
        const FString Id=AmmoWheel->WeaponId(),Target=AmmoWheel->SelectedAmmo();
        CancelAmmoSelection();if(!Target.IsEmpty())StartAmmoSwitch(Id,Target);
        return;
    }
    if(bReloadInputHeld){CancelAmmoSelection();ReloadPressed();}
}
void AFPSGAMECharacter::CancelAmmoSelection()
{
    if(auto* E=FindComponentByClass<UFPSElementalArrowComponent>())E->CancelSelection();
    bReloadInputHeld=false;bSelectingMagic=false;AmmoSelectionWeapon.Reset();LookInput=FVector2D::ZeroVector;
    if(AmmoWheel){AmmoWheel->RemoveFromParent();AmmoWheel=nullptr;}
    if(MagicWheel){MagicWheel->RemoveFromParent();MagicWheel=nullptr;}
}
bool AFPSGAMECharacter::StartAmmoSwitch(const FString& WeaponId,const FString& Target)
{
    auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    const auto* PC=Cast<APlayerController>(Controller);
    const bool bBow = Bow && Bow->IsEquipped() && Model && Model->ActiveBow();
    if((!bInventoryWeaponReady&&!HasOffhandPistol()&&!bBow)||!Model||!Model->CanSwitchAmmo(WeaponId,Target)||!PC||
        AFPSGAMEPlayerController::BlocksOngoingActions(PC)||IsWeaponBusy()||IsCastBlockingLeftHandAction()||IsShieldThrowBlockingLeftHand()||IsTraversing())return false;
    if(bBow)
        return Model->ActiveBow()->InstanceId==WeaponId && Bow->SwitchArrow(Target);
    if(HasOffhandPistol())return DualPistols->SwitchAmmo(WeaponId,Target);
    if(ActiveInventoryWeapon!=WeaponId)return false;
    PendingAmmoType=Target;PendingAmmoWeapon=WeaponId;
    FireReleased();ReloadPressed();
    if(!IsReloading()&&!IsOffhandReloadActive()){PendingAmmoType.Reset();PendingAmmoWeapon.Reset();return false;}
    return true;
}
