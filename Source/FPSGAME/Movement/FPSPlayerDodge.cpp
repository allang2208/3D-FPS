#include "../FPSGAMECharacter.h"
#include "../Weapons/Kukri/HatchetCharmComponent.h"
#include "../Skills/LightningHasteSpeed.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "FPSCharacterMovementComponent.h"
#include "FPSTraversalComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/PoisonMaggotMonster.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/ShieldChargeTypes.h"
#include "../Weapons/ShieldStats.h"
#include "../Skills/FPSAbsoluteZeroComponent.h"
#include "../Skills/FPSElectricMagicComponent.h"
#include "../Skills/FPSFireMagicComponent.h"
#include "../Skills/FPSIceArmorComponent.h"
#include "../Skills/FPSSanctuaryDomainComponent.h"
#include "../Skills/FPSLightningHasteComponent.h"
#include "../Weapons/RuneSwordComponent.h"
#include "../Fishing/FishingComponent.h"
#include "../Weapons/MeleeGuardComponent.h"
#include "../Weapons/TangDaoGuardComponent.h"
#include "../Weapons/PanChiGuardComponent.h"
#include "../Weapons/AKMGunShieldComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/GameInstance.h"
#include "GameFramework/ProjectileMovementComponent.h"

bool AFPSGAMECharacter::IsDodging() const
{
    const auto* Movement=Cast<UFPSCharacterMovementComponent>(GetCharacterMovement());
    return Movement && Movement->IsDodging();
}

bool AFPSGAMECharacter::TryDodge()
{
    const FRotationMatrix Basis(FRotator(0.f,GetViewRotation().Yaw,0.f));
    FVector Direction=Basis.GetUnitAxis(EAxis::X)*MoveInput.Y+Basis.GetUnitAxis(EAxis::Y)*MoveInput.X;
    if(Direction.IsNearlyZero())Direction=Basis.GetUnitAxis(EAxis::X);
    return TryDodgeInDirection(Direction);
}

bool AFPSGAMECharacter::TryDodgeInDirection(const FVector& Direction)
{
    if(Direction.ContainsNaN()||Direction.GetSafeNormal2D().IsNearlyZero())return false;
    if(IsMeleeSkillMovementLocked())return false;
    if(const auto* Fish=FindComponentByClass<UFishingComponent>();Fish&&Fish->IsMovementLockedByFishing())return false;
    if(const auto* Guard=UMeleeGuardComponent::Find(this);Guard&&Guard->IsGuarding())return false;
    auto* Movement=Cast<UFPSCharacterMovementComponent>(GetCharacterMovement());
    const auto* PC=Cast<APlayerController>(Controller);
    const auto* Health=FindComponentByClass<UFPSCombatHealthComponent>();
    if (!Movement || !PC || PC->IsMoveInputIgnored() || PC->bShowMouseCursor ||
        IsTraversing() || Traversal->IsCameraRecovering() || bIsSliding || IsDodging() ||
        (Health && Health->IsDead())) return false;
    // 联机：远端玩家的闪避消耗查影子档案（服务端副本上没有本机 GI 单例语义）。
    auto* Profile=GetNetShadowProfile();
    if(HasAuthority()&&!IsLocallyControlled()&&!Profile)return false;
    if(!Profile)Profile=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if(HatchetCharms)HatchetCharms->Configure(Profile);
    const float Cost=Profile?Profile->DodgeStaminaCost():0;
    if(Profile&&!Profile->CanSpendStamina(Cost)){Profile->SpendStamina(Cost);return false;}
    const float Distance=DodgeDistance+(Profile?Profile->DodgeEffect().DodgeDistanceCM:0.f)+LightningHaste::DodgeDistanceBonusCM(this);
    if (!Movement->StartDodge(Direction,Distance,DodgeDuration/LightningHaste::ActionSpeed(this))) return false;
    if(Profile&&!Profile->SpendStamina(Cost)){Movement->CancelDodge();return false;}
    if(HatchetCharms)HatchetCharms->SpendStep();
    if(HasAuthority())if(auto* Haste=GetLightningHaste())Haste->OnDodgeStarted(GetActorLocation(),Direction,Distance);
    if(GetLocalRole()==ROLE_AutonomousProxy)Movement->QueueDodgeRequest(Direction);
    bDodgeMeleeRewarded=bDodgeRangedRewarded=false;
    ExitSprintForWeapon();
    JumpBufferRemaining=0.f;
    StopJumping();
    Traversal->SetJumpHeld(false);
    if(Profile)Profile->TrainDodge(Profile->DodgeDefinition().UseExperience);
    return true;
}

float AFPSGAMECharacter::DodgePresentationWeight() const
{
    const auto* Movement=Cast<UFPSCharacterMovementComponent>(GetCharacterMovement());
    return Movement && Movement->IsDodging() ? FMath::Sin(PI*Movement->GetDodgeProgress()) : 0.f;
}

float AFPSGAMECharacter::TakeDamage(float DamageAmount, const FDamageEvent& DamageEvent,
    AController* EventInstigator, AActor* DamageCauser)
{
    if(!HasAuthority())return 0.f;
    // A joining guest's pawn can exist before its profile upload is accepted.
    // Wait for its own armor/resources instead of damaging a temporary default life.
    if(IsPlayerControlled()&&!IsLocallyControlled()&&!ColdSteelAuthority::ForPawn(this))return 0.f;
    const bool DebugInvincible=UDevelopmentTuningSubsystem::IsPlayerOptionEnabled(this,EDevelopmentTuningOption::Invincible);
    // Retain guard/parry reactions under the existing invincibility option,
    // as in gamedev; the health result still remains zero.
    auto* Guard=UMeleeGuardComponent::Find(this);
    if(DebugInvincible && !(Guard && Guard->IsGuarding()))return 0.f;
    // Reject before point/radial/any-damage events and their feedback are emitted.
    const bool Direct=DamageEvent.DamageTypeClass&&DamageEvent.DamageTypeClass->IsChildOf(UCombatDirectDamage::StaticClass());
    if (IsDodging()&&!Direct)
    {
        const auto* Type=DamageEvent.DamageTypeClass?DamageEvent.DamageTypeClass->GetDefaultObject<UDamageType>():nullptr;
        AActor* Source=EventInstigator?EventInstigator->GetPawn():DamageCauser;
        if((!Source||!Source->FindComponentByClass<UMonsterCombatComponent>())&&DamageCauser)
        {
            if(auto* AttackPawn=DamageCauser->GetInstigator())Source=AttackPawn;
            else if(auto* AttackOwner=DamageCauser->GetOwner())Source=AttackOwner;
        }
        const auto* Enemy=Source?Source->FindComponentByClass<UMonsterCombatComponent>():nullptr;
        const bool Eligible=DamageAmount>0&&Enemy&&!Enemy->IsDead()&&!Source->ActorHasTag(TEXT("Summoned"))&&!Source->ActorHasTag(TEXT("NoSkillTraining"))&&!(Type&&Type->IsA<UMaggotPoisonDamage>());
        const bool Melee=Type&&Type->IsA<UEnemyMeleeDamage>();
        const bool Ranged=!Melee&&((Type&&Type->IsA<UEnemyRangedDamage>())||DamageEvent.IsOfType(FPointDamageEvent::ClassID)||(DamageCauser&&DamageCauser->FindComponentByClass<UProjectileMovementComponent>()));
        // Actual hostile contact during dodge, not pressing dodge in empty space.
        if(DamageAmount>0.f&&Enemy&&!Enemy->IsDead()&&!Source->ActorHasTag(TEXT("Summoned"))
            &&!(Type&&Type->IsA<UMaggotPoisonDamage>())&&(Melee||Ranged))
        {
            if(auto* Guard=FindComponentByClass<UTangDaoGuardComponent>())Guard->GrantPhoenix();
            if(auto* Haste=GetLightningHaste())Haste->ObserveDodgedAttack(Source);
        }
        if(Eligible&&((Melee&&!bDodgeMeleeRewarded)||(Ranged&&!bDodgeRangedRewarded)))
        {
            // 联机：远端玩家的闪避奖励记到影子档案，不是主机 GI 单例。
            auto* Profile=ColdSteelAuthority::ForPawn(this);
            if(Profile)
            {
                if(Melee)bDodgeMeleeRewarded=true;else bDodgeRangedRewarded=true;
                Profile->TrainDodge(Melee?Profile->DodgeDefinition().MeleeDodgeExperience:Profile->DodgeDefinition().RangedDodgeExperience);
            }
        }
        return 0.f;
    }
    if(DamageAmount<=0.f)return 0.f;
    auto* Health=FindComponentByClass<UFPSCombatHealthComponent>();
    if(Health && Health->IsDead())return 0.f;
    const auto* Type=DamageEvent.DamageTypeClass?DamageEvent.DamageTypeClass->GetDefaultObject<UDamageType>():nullptr;
    AActor* Attacker=EventInstigator?EventInstigator->GetPawn():DamageCauser;
    if(Health)DamageAmount=Health->DamageAfterArmor(DamageAmount,Type,Attacker);
    if(!Direct && DamageAmount>0.f)
    {
        if(const auto* ShieldProfile=ColdSteelAuthority::ForPawn(this))
        {
            if(ColdSteelShield::IsRangedIncomingAttack(Type,DamageCauser))
            {
                const double RangedDR=ColdSteelShield::ActiveRangedDamageReduction(ShieldProfile);
                if(RangedDR>0.)DamageAmount*=static_cast<float>(1.-RangedDR);
            }
            if(ColdSteelShield::IsPhysicalIncomingAttack(Type,Attacker,this))
            {
                const double PhysicalDR=ColdSteelShield::ActivePhysicalDamageReduction(ShieldProfile);
                if(PhysicalDR>0.)DamageAmount*=static_cast<float>(1.-PhysicalDR);
            }
            if(ColdSteelShield::IsMagicIncomingAttack(Type,Attacker,this))
            {
                const double MagicDR=ColdSteelShield::ActiveMagicDamageReduction(ShieldProfile);
                if(MagicDR>0.)DamageAmount*=static_cast<float>(1.-MagicDR);
            }
        }
    }
    if(!Direct)
    {
        if(auto* GunShield=FindComponentByClass<UAKMGunShieldComponent>(); GunShield && DamageAmount>0.f)
        {
            DamageAmount=GunShield->AbsorbFrontAttack(DamageAmount,DamageEvent,EventInstigator,DamageCauser,Type);
            if(DamageAmount<=0.f)return 0.f;
        }
        if(Guard&&Guard->IsGuarding())DamageAmount=Guard->ResolveGuardDamage(DamageAmount,Type,EventInstigator,DamageCauser);
        auto* Shield=UOffhandShieldComponent::Find(this);
        auto* PS=GetPlayerState<AColdSteelPlayerState>();
        const bool bLocalChargeBrace=Shield&&Shield->IsShieldChargeBracing();
        const bool bServerChargeBrace=!bLocalChargeBrace&&PS&&PS->IsShieldChargeBracing(this);
        if(bLocalChargeBrace||bServerChargeBrace)
        {
            const AActor* Src=Attacker?Attacker:DamageCauser;
            bool bFrontal=true;
            if(Src&&Src!=this)
            {
                const FVector ToSrc=(Src->GetActorLocation()-GetActorLocation()).GetSafeNormal2D();
                if(!ToSrc.IsNearlyZero())
                {
                    const FVector Fwd=bLocalChargeBrace
                        ?Shield->GetShieldChargeDirection()
                        :(PS?PS->GetShieldChargeDirection(this):GetActorForwardVector().GetSafeNormal2D());
                    const float HalfAngle=bLocalChargeBrace
                        ?Shield->GetShieldChargeGuardHalfAngleDegrees()
                        :(PS?PS->GetShieldChargeGuardHalfAngleDegrees(this):70.f);
                    const float CosThreshold=FMath::Cos(FMath::DegreesToRadians(FMath::Clamp(HalfAngle,10.f,180.f)));
                    bFrontal=FVector::DotProduct(Fwd.GetSafeNormal2D(SMALL_NUMBER,GetActorForwardVector().GetSafeNormal2D()),ToSrc)>=CosThreshold;
                }
            }
            if(bFrontal)
            {
                const float Reduction=FMath::Clamp(
                    bLocalChargeBrace?Shield->GetShieldChargeDamageReduction():(PS?PS->GetShieldChargeDamageReduction(this):0.f),
                    0.f,1.f);
                DamageAmount*=(1.f-Reduction);
                if(Reduction>0.f)
                {
                    if(bLocalChargeBrace&&Shield)
                    {
                        Shield->NotifyShieldChargeBlockedHit(Reduction>=0.999f);
                        if(HasAuthority())
                        {
                            UMeleeGuardComponent::BroadcastShieldCombatEvent(this,9,GetActorLocation(),GetActorForwardVector().GetSafeNormal2D(),Reduction>=0.999f?1.f:0.f,true);
                            Shield->HandleAuthoritativeShieldChargeBlock(Src);
                        }
                    }
                    else if(bServerChargeBrace&&PS&&HasAuthority())
                    {
                        UMeleeGuardComponent::BroadcastShieldCombatEvent(this,9,GetActorLocation(),GetActorForwardVector().GetSafeNormal2D(),Reduction>=0.999f?1.f:0.f,false);
                        PS->HandleServerShieldChargeBlock(Src);
                    }
                }
            }
        }
        // Shield Slam Path 2 Col 0 (磐石护盾): cast-time frontal damage reduction (30%/50%/70%) during active sweep!
        const bool bLocalSlamBrace=Shield&&Shield->IsShieldSlamBracing();
        const bool bServerSlamBrace=!bLocalSlamBrace&&PS&&PS->IsShieldSlamBracing(this);
        if((bLocalSlamBrace||bServerSlamBrace)&&DamageAmount>0.f)
        {
            const AActor* Src=Attacker?Attacker:DamageCauser;
            bool bFrontal=true;
            if(Src&&Src!=this)
            {
                const FVector ToSrc=(Src->GetActorLocation()-GetActorLocation()).GetSafeNormal2D();
                if(!ToSrc.IsNearlyZero())
                {
                    const FVector Fwd=GetActorForwardVector().GetSafeNormal2D();
                    bFrontal=FVector::DotProduct(Fwd,ToSrc)>=0.34f;
                }
            }
            if(bFrontal)
            {
                const float SlamDR=FMath::Clamp(
                    bLocalSlamBrace?Shield->GetShieldSlamCastDamageReduction():(PS?PS->GetShieldSlamCastDamageReduction(this):0.f),
                    0.f,0.9f);
                DamageAmount*=(1.f-SlamDR);
            }
        }
    }
    // Independent multiplier after existing armor, status and block reductions.
    if(const auto* TangGuard=FindComponentByClass<UTangDaoGuardComponent>())DamageAmount*=TangGuard->DamageTakenMultiplier();
    if(const auto* Nova=FindComponentByClass<UFPSAbsoluteZeroComponent>())DamageAmount*=Nova->ChannelDamageTakenMultiplier();
    if(const auto* Electric=FindComponentByClass<UFPSElectricMagicComponent>())
        DamageAmount*=Electric->LanceChargeDamageTakenMultiplier()*Electric->StormStrideDamageTakenMultiplier();
    if(const auto* Fire=FindComponentByClass<UFPSFireMagicComponent>())
        DamageAmount*=Fire->DragonBreathDamageTakenMultiplier()*Fire->FlameArmorDamageTakenMultiplier();
    if(const auto* Ice=FindComponentByClass<UFPSIceArmorComponent>())DamageAmount*=Ice->DamageTakenMultiplier();
    if(const auto* Sanctuary=FindComponentByClass<UFPSSanctuaryDomainComponent>())DamageAmount*=Sanctuary->DamageTakenMultiplier();
    if(const auto* Haste=GetLightningHaste())DamageAmount*=Haste->DamageTakenMultiplier();
    if(const auto* CoverStatus=FindComponentByClass<UCombatStatusFormula>())
        DamageAmount*=CoverStatus->IceWallCoverDamageMultiplier()*CoverStatus->FrostBastionDamageMultiplier()*CoverStatus->ThunderJudgmentWardDamageMultiplier()*CoverStatus->ShieldChargeWardDamageMultiplier()*CoverStatus->ShieldThrowFlightDamageMultiplier()*CoverStatus->CrownLeafWardDamageMultiplier();
    if(DebugInvincible)return 0.f;
    // A parry returns zero to the attack caller before damage events or its
    // on-hit status effects are emitted. Armor has already been applied once.
    if(DamageAmount<=0.f)return 0.f;
    if(!Health)return Super::TakeDamage(DamageAmount,DamageEvent,EventInstigator,DamageCauser);
    // OnTakeAnyDamage can reject a hit (e.g. moonshadow) after engine dispatch.
    // Report accepted damage so hostile spells cannot apply on-hit effects to it.
    float AcceptedDamage=0.f;
    TGuardValue<float*> Receipt(Health->AcceptedDamageReceipt,&AcceptedDamage);
    Super::TakeDamage(DamageAmount,DamageEvent,EventInstigator,DamageCauser);
    return AcceptedDamage;
}
