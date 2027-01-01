#include "FPSPlayerBodyComponent.h"
#include "FPSBodyPistolMotion.h"
#include "../Weapons/PolymerMagazine.h"
#include "../Weapons/WeaponBipodDeploymentComponent.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../FPSGAMECharacter.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Weapons/RuneSwordComponent.h"
#include "../Weapons/Bow/BowWeaponComponent.h"
#include "../Weapons/Staff/StaffWeaponComponent.h"
#include "../Weapons/Staff/StaffPrimaryAttackMotion.h"
#include "../Weapons/Spellbook/SpellbookComponent.h"
#include "../Weapons/RuneSwordGuardTuning.h"
#include "../Weapons/RuneSwordOverheadRhythm.h"
#include "../Weapons/PistolDualWieldComponent.h"
#include "../Production/ProductionToolComponent.h"
#include "../Production/ProductionPickaxeImpactMotion.h"
#include "../Movement/FPSCharacterMovementComponent.h"
#include "../Movement/FPSTraversalComponent.h"
#include "../Skills/FPSFireballComponent.h"
#include "../Skills/FPSAbsoluteZeroComponent.h"
#include "../Skills/BowHeldMagicVisual.h"
#include "../Skills/FPSQuickCombatComponent.h"
#include "../Weapons/DualPistolQuickCombatMotion.h"
#include "../Weapons/Unarmed/FPSUnarmedIdleComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "Engine/GameInstance.h"

namespace
{
void BodyEquipmentIdentity(const AFPSGAMECharacter& Pawn,FFPSBodyState& State)
{
    const auto* Profile=Pawn.IsLocallyControlled()
        ? Pawn.GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : Pawn.GetNetShadowProfile();
    if(!Profile)return;
    const auto* Main=Profile->ActiveProductionTool();
    if(!Main)Main=Profile->Equipped();
    State.WeaponInstance=Main?Main->InstanceId:FString();
    const auto* Held=Profile->Equipped();
    const auto* Off=Held&&!Profile->ActiveProductionTool()?Profile->Equipped(Held->Cell==6?8:11):nullptr;
    State.OffhandInstance=Off?Off->InstanceId:FString();
}
}

FFPSBodyState UFPSPlayerBodyComponent::SampleLocalState() const
{
    const auto* Pawn=Character.Get();FFPSBodyState State;
    const float Now=ServerClock(),LocalNow=GetWorld()->GetTimeSeconds();
    const auto Timed=[&](EFPSBodyAction Action,float SourceAge,float SourceLength,float Rate=1.f)
    {
        State.Action=Action;State.bHasActionProgress=true;
        State.ActionDuration=SourceLength/FMath::Max(.01f,Rate);
        State.ActionProgressRate=SourceLength>SMALL_NUMBER?Rate/SourceLength:0.f;
        State.ActionStartedAt=Now-SourceAge/FMath::Max(.01f,Rate);
        State.ActionProgress=FMath::Clamp(SourceAge/FMath::Max(.01f,SourceLength),0.f,1.f);
    };
    State.Weapon=FName(*Pawn->ActiveInventoryWeaponDefinition);
    BodyEquipmentIdentity(*Pawn,State);
    State.Family=Pawn->HasInventoryWeapon()?(Pawn->IsPistolWeapon()?TEXT("Pistol"):TEXT("Rifle")):TEXT("Unarmed");
    State.bAiming=Pawn->IsAiming();State.bSprinting=Pawn->IsSprinting();
    State.bCrouched=Pawn->bIsCrouched;State.bSliding=Pawn->IsSliding();State.bDual=Pawn->IsDualWieldingPistols();
    State.bOffhandPistol=Pawn->HasOffhandPistol();
    State.OffhandReloadPhase=uint8(Pawn->GetOffhandReloadPhase());
    State.OffhandReloadLowerWeight=Pawn->GetOffhandReloadLowerWeight();
    State.OffhandReloadProgress=Pawn->GetOffhandReloadProgress();State.OffhandReloadProgressRate=Pawn->GetOffhandReloadProgressRate();
    State.bOffhandReloadReturnFromReload=Pawn->IsOffhandReturningFromReload();
    State.AimPitch=FMath::RoundToFloat(FRotator::NormalizeAxis(Pawn->GetBaseAimRotation().Pitch));
    State.LastShotAt=Pawn->LastShotWorldTime>=0.?Now-(LocalNow-Pawn->LastShotWorldTime):-100.f;
    if(Pawn->HasInventoryWeapon())
    {
        EFPSBodyAction Action=EFPSBodyAction::None;
        switch(Pawn->WeaponState)
        {
        case EAKMWeaponState::Equipping:Action=EFPSBodyAction::Equip;break;
        case EAKMWeaponState::Reloading:Action=EFPSBodyAction::Reload;break;
        case EAKMWeaponState::ReloadingEmpty:Action=EFPSBodyAction::ReloadEmpty;break;
        case EAKMWeaponState::Inspecting:Action=EFPSBodyAction::Inspect;break;
        default:break;
        }
        if(Action!=EFPSBodyAction::None)Timed(Action,Pawn->WeaponStateElapsed,Pawn->WeaponStateDuration);
    }
    // Long guns do not use the revolver cylinder state. Reuse only the
    // right-hand presentation byte, never a replicated gameplay ammo field.
    if(PolymerMagazine::SupportsName(State.Weapon)&&PolymerMagazine::IsOption(Pawn->MagazineAttachmentId))
        State.RightHand.LiveRounds=static_cast<uint8>(FMath::Clamp(Pawn->MagazineAmmo,0,PolymerMagazine::MaxVisible));
    if(FPSBodyPistolMotion::IsRightSingle(State))
    {
        // Reuse the existing per-hand presentation packet for the primary
        // single too. Its library reload samples the same mechanical clock;
        // this carries no new ammo transaction or gameplay ownership.
        auto& Hand=State.RightHand;Hand.LastShotAt=State.LastShotAt;
        Hand.bReloading=State.Action==EFPSBodyAction::Reload||State.Action==EFPSBodyAction::ReloadEmpty;
        Hand.bEquipping=State.Action==EFPSBodyAction::Equip;
        Hand.Progress=State.ActionProgress;Hand.ProgressRate=State.ActionProgressRate;
        Hand.ReloadSourceLength=Hand.bReloading&&Pawn->ActiveActionAnimation?Pawn->ActiveActionAnimation->GetPlayLength():0.f;
        // Reload identity belongs to the action's actual start, not to its
        // current playback sample. A held/paused source frame must not become
        // a new reliable transition every frame or re-arm dropped magazines.
        Hand.ReloadStartedAt=Hand.bReloading?Now-float(LocalNow-Pawn->WeaponActionStartedAt):-100.f;
        Hand.bRevolver=State.Weapon==TEXT("ue_dan_wesson715")||State.Weapon==TEXT("ue_rsh12");
        Hand.bSpeedloaderReload=Hand.bRevolver&&!Pawn->bRevolverSingleReload;
        Hand.ReloadStart=FMath::Clamp(Pawn->RevolverReloadStartLive,0,6);
        Hand.ReloadCount=FMath::Clamp(Pawn->RevolverReloadCount,0,6);
        const int32 RoundLimit = (!Hand.bRevolver && State.Weapon==TEXT("ue_m1911")) ? 10 : 6;
        Hand.LiveRounds=FMath::Clamp(Pawn->MagazineAmmo,0,RoundLimit);Hand.Cartridges=FMath::Clamp(Pawn->RevolverCaseCount,0,6);
    }
    if(State.bOffhandPistol&&Pawn->DualPistols)
    {
        if(State.bDual)State.Family=TEXT("Pistol");
        for(int32 I=State.bDual?0:1;I<2;++I)
        {
            const auto& Hand=Pawn->DualPistols->Hand(I);
            auto& BodyHand=I==0?State.RightHand:State.LeftHand;
            BodyHand.LastShotAt=Now-static_cast<float>(LocalNow-Hand.LastShot);
            BodyHand.bReloading=Hand.Reloading;
            BodyHand.bEquipping=Hand.Action&&(Hand.Action==Hand.Clips.FindRef(TEXT("equip"))||
                Hand.Action==Hand.Clips.FindRef(TEXT("equip_empty"))||
                Hand.Action==Hand.Clips.FindRef(TEXT("equip_first"))||
                Hand.Action==Hand.Clips.FindRef(TEXT("equip_first_empty")));
            BodyHand.Progress=Hand.Action?FMath::Clamp(Hand.ActionTime/FMath::Max(.01f,Hand.Action->GetPlayLength()),0.f,1.f):0.f;
            BodyHand.ProgressRate=Hand.Action?Hand.ActionRate/FMath::Max(.01f,Hand.Action->GetPlayLength()):0.f;
            BodyHand.ReloadSourceLength=Hand.Reloading?Hand.SourceLength:0.f;
            BodyHand.ReloadStartedAt=Hand.Reloading?Now-static_cast<float>(LocalNow-Hand.ActionStarted):-100.f;
            if(State.bDual&&Hand.Reloading&&bHasLocalPresentation&&PreviousLocalPresentation.bDual)
            {
                // Server time is periodically corrected on the owning client.
                // Convert a reload's start once, then keep that epoch while the
                // same hand continues it. Never infer time from the warped clip.
                const auto& Prev=PreviousLocalPresentation;
                const auto& Old=I?Prev.LeftHand:Prev.RightHand;
                const FString& Id=I?State.OffhandInstance:State.WeaponInstance;
                const bool NewAction=Hand.ActionStarted>=GetWorld()->GetTimeSeconds()-GetWorld()->GetDeltaSeconds();
                if(!NewAction&&Old.bReloading&&!Id.IsEmpty()&&Id==Hand.Item.InstanceId&&
                    Id==(I?Prev.OffhandInstance:Prev.WeaponInstance)&&
                    Old.bSpeedloaderReload==Hand.ReloadSpeedloader&&Old.bRevolver==Hand.Revolver&&
                    FMath::IsNearlyEqual(Old.ReloadSourceLength,BodyHand.ReloadSourceLength)&&
                    BodyHand.Progress+UE_KINDA_SMALL_NUMBER>=Old.Progress)
                    BodyHand.ReloadStartedAt=Old.ReloadStartedAt;
            }
            BodyHand.bRevolver=Hand.Revolver;
            BodyHand.bSpeedloaderReload=Hand.ReloadSpeedloader;
            BodyHand.bDiscardReloadRounds=Hand.ReloadSpeedloader||!Hand.PendingAmmoType.IsEmpty();
            BodyHand.ReloadStart=FMath::Clamp(Hand.ReloadStart,0,6);BodyHand.ReloadCount=FMath::Clamp(Hand.ReloadCount,0,6);
            const int32 HandRoundLimit = (!Hand.Revolver && Hand.Item.Definition==TEXT("ue_m1911")) ? 10 : 6;
            BodyHand.LiveRounds=FMath::Clamp(Hand.Rounds,0,HandRoundLimit);BodyHand.Cartridges=FMath::Clamp(Hand.Cases,0,6);
            State.LastShotAt=FMath::Max(State.LastShotAt,BodyHand.LastShotAt);
        }
        // Dual equipment, reload and idle never borrow the single-pistol
        // two-hand upper layer. Each hand above publishes its own clock.
        if(State.Action==EFPSBodyAction::Reload||State.Action==EFPSBodyAction::ReloadEmpty||
            (State.bDual&&(State.Action==EFPSBodyAction::Equip||State.Action==EFPSBodyAction::Inspect)))State.Action=EFPSBodyAction::None;
    }
    if(const auto* Sword=Pawn->FindComponentByClass<URuneSwordComponent>();Sword&&Sword->IsEquipped())
    {
        State.Family=TEXT("Melee");State.Action=EFPSBodyAction::None;State.ActionVariant=Sword->CurrentClip;
        const float Length=Sword->CurrentAnimation?Sword->CurrentAnimation->GetPlayLength():1.f;
        if(Sword->bWhirlwind)
        {
            const auto& W=Sword->WhirlwindTuning;const float End=W.ReadySeconds+W.SpinSeconds+W.RecoverSeconds;
            Timed(EFPSBodyAction::Whirlwind,Sword->Elapsed,End);
            State.ContactFraction=W.ReadySeconds/End;State.ReleaseFraction=(W.ReadySeconds+W.SpinSeconds)/End;
        }
        else if(Sword->bUppercut)
        {Timed(EFPSBodyAction::HeavyStrike,Sword->Elapsed,Length);State.ActionVariant=TEXT("Uppercut");}
        else if(Sword->bGuardBreakPose)Timed(EFPSBodyAction::GuardBreak,Sword->Elapsed,Length);
        else if(Sword->bGuardReacting)Timed(EFPSBodyAction::GuardHit,Sword->Elapsed,Length,Sword->GuardReactionRate);
        else if(Sword->bGuarding||Sword->bReturningGuard)
        {
            Timed(EFPSBodyAction::Guard,Sword->GuardPoseTime,RuneSwordGuardTuning::RaiseSeconds);
            State.ActionWeight=State.ActionProgress;
        }
        else if(Sword->bCharging||Sword->bReturningCharge)
        {
            Timed(EFPSBodyAction::Charge,Sword->Elapsed,RuneSwordHeavyRhythm::ChargeSeconds);
            if(Sword->bReturningCharge)
            {
                State.ActionProgress=FMath::Clamp(Sword->CancelChargeFrom/RuneSwordHeavyRhythm::ChargeSeconds,0.f,1.f);
                State.ActionWeight=1.f-FMath::SmoothStep(0.f,Sword->CancelChargeDuration,Sword->CancelChargeAge);
            }
        }
        else if(Sword->bAttacking)
        {
            const auto Action=Sword->bPommelAttack?EFPSBodyAction::Pommel:Sword->bThrustAttack?EFPSBodyAction::Thrust:
                (Sword->bHeavyAttack||Sword->bOverheadAttack?EFPSBodyAction::HeavyStrike:EFPSBodyAction::Strike);
            // The sword executor ends at CurrentAnimation length and compares
            // contact against Elapsed before sampling its authored pose.
            Timed(Action,Sword->Elapsed,Length,Sword->SwingRate);
            State.ContactFraction=Sword->ContactStart/Length;State.ReleaseFraction=Sword->ContactEnd/Length;
            if(Sword->bDashAttack||(Sword->bOverheadAttack&&(Sword->SwingSkills.AttackMeta&0x0F)==3))
            {
                State.ActionVariant=TEXT("DashOverhead");
                State.ActionEntryFraction=FMath::Clamp((Sword->ContactStart-RuneSwordOverheadRhythm::DashWindupSeconds)/Length,0.f,State.ContactFraction);
            }
        }
        else if(Sword->bEquipping)Timed(EFPSBodyAction::Equip,Sword->Elapsed,Length);
        else if(Sword->bInspecting)Timed(EFPSBodyAction::Inspect,Sword->Elapsed,Length);
    }
    // Azure Dragon claws, also after the sword is put away or on death (their dissolve plays on).
    if(Pawn->RuneSword)
        Pawn->RuneSword->SampleAzureDragonNet(State.AzureFlags,State.AzureSourceLength,State.AzureEntryTime,State.AzureChargeStartedAt,Now);
    if(const auto* Bow=Pawn->FindComponentByClass<UBowWeaponComponent>();Bow&&Bow->IsEquipped())SampleBowState(*Bow,State);
    if(const auto* Staff=Pawn->FindComponentByClass<UStaffWeaponComponent>();Staff&&Staff->IsEquipped())
    {
        State.Family=TEXT("Staff");State.Action=EFPSBodyAction::None;
        if(Staff->IsEquipping())Timed(EFPSBodyAction::Equip,Staff->EquipAge,.35f);
        else if(Staff->IsPrimaryAttacking())
        {
            Timed(EFPSBodyAction::Strike,Staff->Age,Staff->Duration);
            State.ContactFraction=StaffPrimaryAttackMotion::ContactTime;State.ReleaseFraction=StaffPrimaryAttackMotion::StrikeEnd;
        }
    }
    if(const auto* Tool=Pawn->FindComponentByClass<UProductionToolComponent>();Tool&&Tool->IsEquipped())
    {
        State.Family=TEXT("Tool");State.Weapon=FName(*Tool->Kind);State.ActionVariant=State.Weapon;State.Action=EFPSBodyAction::None;
        if(Tool->EquipElapsed>=0.f)
        {
            UAnimSequence* Clip=Tool->Motions.FindRef(TEXT("Equip"));
            Timed(EFPSBodyAction::Equip,Tool->EquipElapsed,Clip?Clip->GetPlayLength():.6f);
        }
        else if(Tool->Elapsed>=0.f)
        {
            Timed(EFPSBodyAction::HeavyStrike,Tool->Elapsed*Tool->RateScale,Tool->SwingSeconds,Tool->RateScale);
            State.ContactFraction=Tool->ContactSeconds/FMath::Max(.01f,Tool->SwingSeconds);
            if(Tool->bHitConfirmed)
            {
                const float Recover=Tool->Kind==TEXT("axe")?Tool->AxeMotion.HitRecoverSeconds:
                    Tool->Kind==TEXT("pickaxe")?ProductionPickaxeImpact::HitRecoverSeconds:Tool->SwingSeconds-Tool->ContactSeconds;
                Timed(EFPSBodyAction::ToolRecover,Tool->Elapsed*Tool->RateScale-Tool->ContactSeconds,Recover,Tool->RateScale);
            }
        }
    }
    if(const auto* Bash=Pawn->FindComponentByClass<UFPSQuickCombatComponent>();Bash&&Bash->IsOccupyingLeftHand())
    {
        Timed(EFPSBodyAction::GunBash,Bash->GetActionAge(),Bash->GetSourceLength());
        State.ContactFraction=Bash->GetContactFraction();
        State.ActionVariant=State.Family==TEXT("Rifle")?TEXT("RifleBash"):TEXT("PistolBash");
        if(State.bDual)State.ActionVariant=DualPistolQuickCombatMotion::StrikingHand(Bash->GetActionSerial())==1?TEXT("PistolBashLeft"):TEXT("PistolBashRight");
        if(Bash->GetStyle()==EQuickCombatStyle::UnarmedPunch)
        {
            State.Family=TEXT("Unarmed");
            const auto* Hands=Pawn->FindComponentByClass<UFPSUnarmedIdleComponent>();
            State.ActionVariant=Hands&&Hands->GetPunchSide()==0?TEXT("PunchLeft"):TEXT("PunchRight");
        }
        if(Bash->GetStyle()==EQuickCombatStyle::SpellbookPush)State.ActionVariant=TEXT("SpellbookPush");
    }
    // IsCastingWithLeftHand intentionally includes gun bash for input arbitration.
    // Both staff and left-palm presentation read the actual gesture clock.
    // Physical left-hand occupancy intentionally excludes staff gestures.
    if(const auto* FireballMagic=Pawn->FindComponentByClass<UFPSFireballComponent>();FireballMagic&&FireballMagic->IsGestureActive()&&!FireballMagic->IsBowHandTransferActive())
    {
        State.Action=EFPSBodyAction::Cast;State.bHasActionProgress=true;State.ActionDuration=0.f;
        State.ActionProgress=FireballMagic->HandPhaseFraction();State.ReleaseFraction=FireballMagic->HandReleaseFraction();
        if(FireballMagic->IsStaffCasting())State.ContactFraction=StaffCastMotion::ContactSeconds/StaffCastMotion::SwingSeconds;
        switch(FireballMagic->GetHandPhase())
        {
        case EFireballHandPhase::Raising:State.ActionVariant=TEXT("Gather");break;
        case EFireballHandPhase::ReadyingRelease:State.ActionVariant=TEXT("Ready");break;
        case EFireballHandPhase::Releasing:State.ActionVariant=TEXT("Release");break;
        case EFireballHandPhase::Recovering:State.ActionVariant=TEXT("Recover");break;
        default:State.ActionVariant=TEXT("Hold");break;
        }
    }
    // Dedicated third-person & multiplayer observer vertical lift -> ground-slam staff pose for Absolute Zero.
    if(const auto* AbsoluteZero=Pawn->FindComponentByClass<UFPSAbsoluteZeroComponent>();AbsoluteZero&&AbsoluteZero->IsChanneling())
    {
        const float Alpha=AbsoluteZero->ChannelAlpha();
        State.Action=EFPSBodyAction::Cast;State.bHasActionProgress=true;State.ActionDuration=0.f;
        State.ContactFraction=StaffCastMotion::ContactSeconds/StaffCastMotion::SwingSeconds;
        if(Alpha<StaffCastMotion::AbsoluteZeroSlamStart)
        {
            State.ActionVariant=TEXT("Gather");
            State.ActionProgress=FMath::Clamp(Alpha/StaffCastMotion::AbsoluteZeroSlamStart,0.f,1.f);
            State.ReleaseFraction=0.f;
        }
        else
        {
            State.ActionVariant=TEXT("Release");
            State.ActionProgress=FMath::Clamp((Alpha-StaffCastMotion::AbsoluteZeroSlamStart)/FMath::Max(.01f,1.f-StaffCastMotion::AbsoluteZeroSlamStart),0.f,1.f);
            State.ReleaseFraction=State.ActionProgress;
        }
    }
    if(State.bSliding)
    {
        State.Motion=EFPSBodyMotion::Slide;
        State.MotionProgress=FMath::Clamp(Pawn->SlideAge/FMath::Max(.1f,Pawn->SlideMaximumTime),0.f,1.f);
        const FVector V=Pawn->GetActorQuat().UnrotateVector(Pawn->GetVelocity()).GetSafeNormal2D();
        State.MotionDirection=V.IsNearlyZero()?FVector(0,1,0):FVector(-V.Y,V.X,0);
    }
    if(const auto* Move=Cast<UFPSCharacterMovementComponent>(Pawn->GetCharacterMovement());Move&&Move->IsDodging())
    {
        State.Motion=EFPSBodyMotion::Dodge;State.MotionProgress=Move->GetDodgeProgress();
        const FVector D=Pawn->GetActorQuat().UnrotateVector(Move->GetDodgeDirection());
        State.MotionDirection=FVector(-D.Y,D.X,0);
    }
    if(const auto* Traversal=Pawn->FindComponentByClass<UFPSTraversalComponent>();Traversal&&Traversal->IsExecutingTraversal())
    {
        const auto& Target=Traversal->LastJumpTarget;
        State.Motion=Target.Action==EFPSTraversalAction::Vault?EFPSBodyMotion::Vault:EFPSBodyMotion::Mantle;
        State.ActionVariant=State.Motion==EFPSBodyMotion::Vault?(Target.bReleaseIntoFall?TEXT("VaultFall"):TEXT("Vault")):
            Target.Probe.Height>GetDefault<UFPSTraversalSettings>()->VaultMaxHeight?TEXT("Climb"):TEXT("Mantle");
        const FVector Facing=Pawn->GetActorQuat().UnrotateVector(-Target.WallNormal).GetSafeNormal2D();
        State.MotionDirection=FVector(-Facing.Y,Facing.X,0.f);
        State.MotionProgress=Traversal->GetPresentationProgress();State.MotionContact=Traversal->GetContactFraction();
        State.MotionRelease=Traversal->GetReleaseFraction();State.Action=EFPSBodyAction::Traverse;
        State.MotionHandContact=Traversal->GetHandContactWeight();
        State.ActionProgress=State.MotionProgress;State.bHasActionProgress=true;
        const FVector Across=FVector::CrossProduct(FVector::UpVector,-Target.WallNormal).GetSafeNormal();
        State.RightHandhold=Target.FrontEdge+Across*22.f;State.LeftHandhold=Target.FrontEdge-Across*22.f;
        if(Target.Handholds.Num()>=2)
        {
            State.RightHandhold=Target.Handholds[0].Position;State.LeftHandhold=Target.Handholds[1].Position;
            if(FVector::DotProduct(State.RightHandhold-State.LeftHandhold,Across)<0.f)Swap(State.RightHandhold,State.LeftHandhold);
        }
        State.bHasHandholds=true;
    }
    if(const auto* Health=Pawn->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())
    {State.Action=EFPSBodyAction::Dead;State.ActionDuration=0.f;State.bHasActionProgress=false;State.Motion=EFPSBodyMotion::Ground;}
    return State;
}

FFPSBodyState UFPSPlayerBodyComponent::SampleRemoteAuthorityState() const
{
    const auto* Pawn=Character.Get();FFPSBodyState State;
    const float Now=ServerClock();
    // 服务端可信事实：装备路径（影子档案 ApplyColdSteelProfile 已在服务端远端 pawn 上装好组件）。
    State.Weapon=FName(*Pawn->ActiveInventoryWeaponDefinition);
    BodyEquipmentIdentity(*Pawn,State);
    State.Family=Pawn->HasInventoryWeapon()?(Pawn->IsPistolWeapon()?TEXT("Pistol"):TEXT("Rifle")):TEXT("Unarmed");
    if(const auto* Sword=Pawn->FindComponentByClass<URuneSwordComponent>();Sword&&Sword->IsEquipped())State.Family=TEXT("Melee");
    if(const auto* Bow=Pawn->FindComponentByClass<UBowWeaponComponent>();Bow&&Bow->IsEquipped()){State.Family=TEXT("Bow");State.Weapon=*Bow->Definition();}
    if(const auto* Staff=Pawn->FindComponentByClass<UStaffWeaponComponent>();Staff&&Staff->IsEquipped())State.Family=TEXT("Staff");
    if(const auto* Tool=Pawn->FindComponentByClass<UProductionToolComponent>();Tool&&Tool->IsEquipped())
    {State.Family=TEXT("Tool");State.Weapon=FName(*Tool->Kind);State.ActionVariant=State.Weapon;}
    // CMC 意图位：随 SavedMove 压缩标志到达服务端（联机重构后不再走独立 RPC）。
    if(const auto* Move=Cast<UFPSCharacterMovementComponent>(Pawn->GetCharacterMovement()))
    {State.bSprinting=Move->bWantsToSprint;State.bAiming=Move->bWantsToAim;}
    State.bCrouched=Pawn->bIsCrouched;State.bSliding=Pawn->IsSliding(); // 服务端按 flag 走完整滑铲物理，IsSliding() 即权威值
    State.bDual=Pawn->IsDualWieldingPistols();
    if(State.bDual)State.Family=TEXT("Pistol");
    State.bOffhandPistol=Pawn->HasOffhandPistol();
    // GetBaseAimRotation on a remote PlayerController reads its camera cache.
    // Engine client-camera RPCs are movement-gated, so looking around while
    // stationary can leave that cache stale. CMC owns the current control aim.
    const FRotator Aim=Pawn->GetController()?Pawn->GetControlRotation():Pawn->GetBaseAimRotation();
    State.AimPitch=FMath::RoundToFloat(FRotator::NormalizeAxis(Aim.Pitch));
    State.AimYaw=FRotator::NormalizeAxis(Aim.Yaw-Pawn->GetActorRotation().Yaw);
    // 开火戳：服务端已接受的命中时刻 / 客户端开火上报（unreliable，偶发丢包只影响枪响姿势）。
    if(const auto* PS=Pawn->GetPlayerState<AColdSteelPlayerState>())
        State.LastShotAt=PS->LastValidatedShotAt;
    // Cosmetic samples have a lease: a lost end packet or disconnected owner
    // cannot leave a permanent casting/traversal pose. Gameplay is not read from it.
    if(bHasReportedPresentation&&Now-LastPresentationReceivedAt<.6f)
    {
        const auto& R=ReportedPresentation;
        const bool SameWeapon=R.Weapon==State.Weapon&&R.Family==State.Family
            &&R.WeaponInstance==State.WeaponInstance&&R.OffhandInstance==State.OffhandInstance
            &&R.bDual==State.bDual&&R.bOffhandPistol==State.bOffhandPistol;
        if(SameWeapon)
        {
        State.Contacts=R.Contacts;
        State.Lasers=R.Lasers;
        State.Action=R.Action;State.ActionVariant=R.ActionVariant;
        State.ActionStartedAt=R.ActionStartedAt;State.ActionDuration=R.ActionDuration;State.ActionEntryFraction=R.ActionEntryFraction;
        State.bHasActionProgress=R.bHasActionProgress;State.ActionProgress=R.ActionProgress;
        State.ActionWeight=R.ActionWeight;State.ContactFraction=R.ContactFraction;State.ReleaseFraction=R.ReleaseFraction;
        State.ConsumeHands=R.ConsumeHands;State.ConsumeStowWeight=R.ConsumeStowWeight;
        State.bConsumeWeaponsHidden=R.bConsumeWeaponsHidden;
        State.OffhandReloadPhase=R.OffhandReloadPhase;State.OffhandReloadLowerWeight=R.OffhandReloadLowerWeight;
        State.OffhandReloadProgress=R.OffhandReloadProgress;State.OffhandReloadProgressRate=R.OffhandReloadProgressRate;
        State.bOffhandReloadReturnFromReload=R.bOffhandReloadReturnFromReload;
        State.RightHand=R.RightHand;State.LeftHand=R.LeftHand;
        State.ActionProgressRate=R.ActionProgressRate;
        // Keep one cosmetic shot clock. Mixing the server receipt time with
        // the owner's fire time can present one shot as two separate kicks.
        State.LastShotAt=R.LastShotAt;
        }
        // Azure Dragon claws are cosmetic (sanitized on receipt). Not gated on the held weapon: a
        // weapon switch or death plays their dissolve on the other players' screens too.
        State.AzureFlags=R.AzureFlags;State.AzureSourceLength=R.AzureSourceLength;
        State.AzureEntryTime=R.AzureEntryTime;State.AzureChargeStartedAt=R.AzureChargeStartedAt;
        State.PresentationSampledAt=R.PresentationSampledAt;
        if(SameWeapon&&State.Family==TEXT("Bow"))
        {
            State.BowClip=R.BowClip;State.BowClipTime=R.BowClipTime;State.BowClipRate=R.BowClipRate;
            State.BowClipLength=R.BowClipLength;State.bBowClipLooping=R.bBowClipLooping;
            State.BowNock=R.BowNock;State.bBowArrow=R.bBowArrow;State.bBowTakingArrow=R.bBowTakingArrow;State.BowSeat=R.BowSeat;
            State.BowStringContact=R.BowStringContact;State.bBowCarryAxis=R.bBowCarryAxis;
            State.BowCastTransfer=R.BowCastTransfer;State.BowCastTransferRate=R.BowCastTransferRate;
            State.bBowTwoHandConsume=R.bBowTwoHandConsume;State.BowStowWeight=R.BowStowWeight;State.BowStowRate=R.BowStowRate;
        }
        // Movement poses below come from the action actually running on authority.
        if(State.Action==EFPSBodyAction::Traverse){State.Action=EFPSBodyAction::None;State.bHasActionProgress=false;}
    }
    if(State.Contacts.Channel==TEXT("Bipod")&&(!Pawn->BipodDeployment||!Pawn->BipodDeployment->BlocksMovement()))
        State.Contacts=FFPSBodyMotionSample();
    if(const auto* Book=Pawn->FindComponentByClass<USpellbookComponent>();!Book||!Book->IsFocusActive())
    {State.Contacts.FloatingBook=false;State.Contacts.BookPose.Reset();}
    // Sliding and dodge movement remain authoritative; only their animation is derived here.
    if(State.bSliding)
    {
        State.bHasHandholds=false;State.MotionHandContact=0.f;
        State.Motion=EFPSBodyMotion::Slide;State.MotionSampledAt=Now;
        State.MotionProgress=FMath::Clamp(Pawn->SlideAge/FMath::Max(.1f,Pawn->SlideMaximumTime),0.f,1.f);
        State.MotionProgressRate=1.f/FMath::Max(.1f,Pawn->SlideMaximumTime);
        const FVector V=Pawn->GetActorQuat().UnrotateVector(Pawn->GetVelocity()).GetSafeNormal2D();
        State.MotionDirection=V.IsNearlyZero()?FVector(0,1,0):FVector(-V.Y,V.X,0);
    }
    if(const auto* Move=Cast<UFPSCharacterMovementComponent>(Pawn->GetCharacterMovement());Move&&Move->IsDodging())
    {
        State.Motion=EFPSBodyMotion::Dodge;State.MotionSampledAt=Now;
        State.MotionProgress=Move->GetDodgeProgress();
        State.MotionProgressRate=1.f/FMath::Max(.01f,Pawn->DodgeDuration);
        const FVector D=Pawn->GetActorQuat().UnrotateVector(Move->GetDodgeDirection());
        State.MotionDirection=FVector(-D.Y,D.X,0);
    }
    if(const auto* Traversal=Pawn->FindComponentByClass<UFPSTraversalComponent>();Traversal&&Traversal->IsExecutingTraversal())
    {
        const auto Authoritative=SampleLocalState();
        State.Action=EFPSBodyAction::Traverse;State.ActionVariant=Authoritative.ActionVariant;
        State.Motion=Authoritative.Motion;State.MotionProgress=Authoritative.MotionProgress;
        State.MotionSampledAt=Now;State.MotionProgressRate=Traversal->GetProgressRate();
        State.MotionContact=Authoritative.MotionContact;State.MotionRelease=Authoritative.MotionRelease;
        State.MotionHandContact=Authoritative.MotionHandContact;State.MotionDirection=Authoritative.MotionDirection;
        State.bHasHandholds=Authoritative.bHasHandholds;State.RightHandhold=Authoritative.RightHandhold;State.LeftHandhold=Authoritative.LeftHandhold;
        State.bHasActionProgress=true;State.ActionProgress=State.MotionProgress;
        State.PresentationSampledAt=Now;State.ActionProgressRate=State.MotionProgressRate;
        State.Contacts=FFPSBodyMotionSample();
    }
    if(const auto* Health=Pawn->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())
    {
        State.Action=EFPSBodyAction::Dead;State.ActionDuration=0.f;State.bHasActionProgress=false;State.Motion=EFPSBodyMotion::Ground;
        State.ActionStartedAt=ReplicatedState.Action==EFPSBodyAction::Dead?ReplicatedState.ActionStartedAt:Now;
        State.Contacts=FFPSBodyMotionSample();
    }
    // CMC may deliver a priority movement interruption before the owner's
    // cosmetic end packet. Do not show food or a stowed weapon through it.
    if(State.Action==EFPSBodyAction::Consume&&(State.Motion==EFPSBodyMotion::Dodge||State.Motion==EFPSBodyMotion::Slide))
    {
        State.Action=EFPSBodyAction::None;State.bHasActionProgress=false;State.ActionProgressRate=0.f;
        State.Contacts=FFPSBodyMotionSample();
    }
    if(State.Action!=EFPSBodyAction::Consume)
    {State.ConsumeHands=0;State.ConsumeStowWeight=0.f;State.bConsumeWeaponsHidden=false;}
    if(State.Action==EFPSBodyAction::Dead||State.Action==EFPSBodyAction::Traverse)
    {State.OffhandReloadPhase=0;State.OffhandReloadLowerWeight=0.f;State.OffhandReloadProgress=State.OffhandReloadProgressRate=0.f;State.bOffhandReloadReturnFromReload=false;}
    // The owner's packet supplies the pose; only the server selects its magic kind.
    const bool bRemoteFullDraw=State.Family==TEXT("Bow")&&(State.BowClip==TEXT("Hold")
        ||(State.BowClip==TEXT("Draw")&&State.BowClipLength>.01f&&State.BowClipTime>=State.BowClipLength-.03f));
    State.BowMagic=State.Family==TEXT("Bow")?UBowHeldMagicVisual::KindFor(Pawn,bRemoteFullDraw):0;
    return State;
}

void UFPSPlayerBodyComponent::PresentRemoteAzureDragon()
{
    // Another player's Azure Dragon claws, rebuilt on this machine from the replicated presentation
    // (the sword executor itself does not run for remote pawns on clients).
    if(GetNetMode()==NM_DedicatedServer||!Character.IsValid()||!Character->RuneSword)return;
    const auto& S=DisplayState;
    const float Length=S.AzureSourceLength;
    Character->RuneSword->PresentAzureDragonRemote(S.AzureFlags,S.ActionProgress*Length,S.ContactFraction*Length,
        S.ReleaseFraction*Length,S.AzureEntryTime,ServerClock()-S.AzureChargeStartedAt);
}

void UFPSPlayerBodyComponent::ServerRecordAction(EFPSBodyAction Action,FName Variant,float Duration)
{
    if(!GetOwner()->HasAuthority())return;
    // This legacy server event must not consume the client's sequence numbers.
    ReportedPresentation=SampleRemoteAuthorityState();
    ReportedPresentation.Action=Action;ReportedPresentation.ActionVariant=Variant;
    ReportedPresentation.ActionStartedAt=ReportedPresentation.PresentationSampledAt=ServerClock();
    ReportedPresentation.ActionDuration=FMath::Clamp(Duration,0.f,60.f);
    ReportedPresentation.bHasActionProgress=false;ReportedPresentation.ActionProgressRate=0.f;
    LastPresentationReceivedAt=ServerClock();bHasReportedPresentation=true;
    DisplayState=SampleRemoteAuthorityState();ReplicatedState=DisplayState;
    GetOwner()->ForceNetUpdate();
}
