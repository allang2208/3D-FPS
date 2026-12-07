#include "MeleeGuardComponent.h"
#include "RuneSwordComponent.h"
#include "RuneSwordMeshComponent.h"
#include "RuneSwordGuardTuning.h"
#include "ShieldStats.h"
#include "MeleeWeaponStats.h"
#include "PojunGrip.h"
#include "WoodenTorchItem.h"
#include "TangDaoGuardComponent.h"
#include "EagleTalonGuardComponent.h"
#include "PanChiGuardComponent.h"
#include "Kukri/KukriWeaponComponent.h"
#include "Kukri/KukriArmsMeshComponent.h"
#include "Kukri/KukriGuardMotion.h"
#include "Shield/OffhandShieldComponent.h"
#include "Shield/OffhandShieldAssets.h"
#include "Shield/ShieldAudioSubsystem.h"
#include "Staff/StaffWeaponComponent.h"
#include "Spellbook/SpellbookComponent.h"
#include "../Production/ProductionToolComponent.h"
#include "../Production/WarhammerGuardMotion.h"
#include "../FPSGAMECharacter.h"
#include "../FPSGAMEPlayerController.h"
#include "../Characters/FPSComponentVisibility.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Skills/LightningHasteSpeed.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/CorrosivePusDamage.h"
#include "../Skills/FireballDamage.h"
#include "../Skills/FireMagicDamage.h"
#include "../Skills/IceSpikeDamage.h"
#include "../Skills/LightningDamage.h"
#include "../Skills/HolyLightDamage.h"
#include "../Skills/AbsoluteZeroDamage.h"
#include "../Skills/MagicArrowRainDamage.h"
#include "RuneOrbBladeDamage.h"
#include "../Survival/FPSSurvivalTypes.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Movement/PlayerGuardBreakComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/PoisonMaggotMonster.h"
#include "../Monsters/BoundCongregateCaptureComponent.h"
#include "../Monsters/WildlifeAnimal.h"
#include "../Skills/ColdSteelSpellFeedback.h"
#include "../Skills/HolyLightTargets.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/ProjectileMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"

namespace
{
bool IsSwordBreathingClip(const UAnimSequenceBase* Clip)
{
    return Clip && Clip->GetPlayLength()>=RuneSwordGuardTuning::ViewHoldStartSeconds+RuneSwordGuardTuning::ViewBreathSeconds-.02f;
}
float SwordGuardHoldStart(const UAnimSequenceBase* Clip)
{
    if(IsSwordBreathingClip(Clip))return RuneSwordGuardTuning::ViewHoldStartSeconds;
    return Clip?FMath::Min(Clip->GetPlayLength(),RuneSwordGuardTuning::RaiseSeconds):RuneSwordGuardTuning::RaiseSeconds;
}
float AdvanceSwordGuardView(const UAnimSequenceBase* Clip,float Time,float Delta,float Speed)
{
    const float Hold=SwordGuardHoldStart(Clip);
    if(!IsSwordBreathingClip(Clip))return FMath::Min(Hold,Time+Delta*Speed);
    Time+=Time<Hold?Delta*Speed:Delta;
    const float Length=Clip->GetPlayLength();
    while(Time>=Length)Time-=RuneSwordGuardTuning::ViewBreathSeconds;
    return Time;
}
bool IsExplicitUnblockableDamage(const UDamageType* Type,bool bShieldGuard=false)
{
    if(!Type)return false;
    // Always unblockable (even with a shield): true/direct damage, survival, shatter, and continuous DoTs / ground hazards
    // (poison, corrosive pus, burn DoT, mine gas, hot oil, witch ground poison pool, M10 poison gas).
    if(Type->IsA<UCombatDirectDamage>()
        || Type->IsA<UMaggotPoisonDamage>()
        || Type->IsA<UCorrosivePusDamage>()
        || Type->IsA<UFPSSurvivalDamage>()
        || Type->IsA<UAbsoluteZeroShatterDamage>())
        return true;
    // Offhand shields can front-block active magic attacks (fireball, ice spike, lightning, furnace breath,
    // witch bolt, psychic/howl, M09 resonance, spells), whereas non-shield weapon guards still reject elemental spells.
    if(bShieldGuard && ColdSteelShield::IsGuardableActiveMagicAttack(Type))
        return false;
    return Type->IsA<UStatusMagicDamage>()
        || Type->IsA<UFireballDamage>()
        || Type->IsA<UFireMagicDamage>()
        || Type->IsA<UIceSpikeDamage>()
        || Type->IsA<ULightningDamage>()
        || Type->IsA<UHolyLightDamage>()
        || Type->IsA<UMagicArrowRainDamage>()
        || Type->IsA<URuneOrbBladeDamage>();
}
/**
 * 近战伤害判定（统一口径）：排除直接/持续环境伤害、所有魔法伤害与所有投射物/远程攻击后，
 * 其余物理攻击（UEnemyMeleeDamage 及其子类、近战削韧类型、无投射物组件的默认伤害）均判定为近战伤害。
 */
bool IsGuardMeleeAttack(const UDamageType* Type,const AActor* Causer)
{
    if(IsExplicitUnblockableDamage(Type,false))return false;
    if(CombatFormulaRuntime::IsMagic(Type))return false;
    if(Type && (Type->IsA<UEnemyRangedDamage>() || Type->IsA<UWildlifeGunDamage>()))return false;
    if(Causer && Causer->FindComponentByClass<UProjectileMovementComponent>())return false;
    if(const auto* WeaponHit=CombatFormulaRuntime::ActiveWeaponHit;WeaponHit && !WeaponHit->bMelee)return false;
    return true;
}
bool IsParryableMeleeDamage(const UDamageType* Type,const AActor* Causer)
{
    return IsGuardMeleeAttack(Type,Causer);
}
void ApplyShieldGuardMeleeReflect(AFPSGAMECharacter* Pawn,const UColdSteelStatusModel* Profile,AActor* Source,float IncomingDamage)
{
    if(!Pawn || !Pawn->HasAuthority() || !Profile || IncomingDamage<=0.f)return;
    if(!IsValid(Source) || Source==Pawn || Source->IsActorBeingDestroyed())return;
    const double ReflectRatio=ColdSteelShield::ActiveGuardMeleeReflectRatio(Profile);
    if(ReflectRatio<=0.)return;
    static thread_local bool bInShieldGuardReflect=false;
    if(bInShieldGuardReflect)return;
    TGuardValue<bool> ReflectGuard(bInShieldGuardReflect,true);
    if(HolyLightTargets::IsFriendly(Source) || RangedAttackQuery::IsFriendlyUnit(Pawn,Source))return;
    auto* Combat=Source->FindComponentByClass<UMonsterCombatComponent>();
    if(Combat && Combat->IsDead())return;
    if(!Combat)
    {
        if(const auto* TargetHP=Source->FindComponentByClass<UFPSCombatHealthComponent>();TargetHP && TargetHP->IsDead())return;
    }
    const float ReflectDamage=FMath::Max(1.f,FMath::RoundToFloat(IncomingDamage*float(ReflectRatio)));
    const float Applied=UGameplayStatics::ApplyDamage(Source,ReflectDamage,Pawn->GetController(),Pawn,UCombatDirectDamage::StaticClass());
    if(Applied>0.f)
    {
        if(Combat)ColdSteelSpellFeedback::NotifyHit(Pawn,Source,Applied,*Combat,false,false);
        else Pawn->NotifyConfirmedWeaponHit(Source,Applied,nullptr);
    }
}
}

UMeleeGuardComponent::UMeleeGuardComponent()
{
    SetIsReplicatedByDefault(true);
    PrimaryComponentTick.bCanEverTick=true;
    PrimaryComponentTick.TickGroup=TG_PostPhysics;
}

UMeleeGuardComponent* UMeleeGuardComponent::Find(const AActor* Owner)
{
    return Owner?Owner->FindComponentByClass<UMeleeGuardComponent>():nullptr;
}

void UMeleeGuardComponent::BeginPlay()
{
    Super::BeginPlay();
    auto* Pawn=Cast<AFPSGAMECharacter>(GetOwner());
    Character=Pawn;
    auto* World=GetWorld();
    auto* GI=World?World->GetGameInstance():nullptr;
    if(!Pawn||!GI||(World->WorldType!=EWorldType::Game&&World->WorldType!=EWorldType::PIE))
    {SetComponentTickEnabled(false);return;}
    EnsureAudioLoaded();
    if(Pawn->IsLocallyControlled())RefreshEquipment(GI->GetSubsystem<UColdSteelStatusModel>());
    else if(Pawn->HasAuthority())RefreshEquipment(Pawn->GetNetShadowProfile());
}

void UMeleeGuardComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    ClearGuard();
    Super::EndPlay(Reason);
}

void UMeleeGuardComponent::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick)
{
    Super::TickComponent(Delta,Type,Tick);
    if(!Character.IsValid())return;
    if(!Character->IsLocallyControlled())
    {
        TickNetworkGuard();
        return;
    }
    if(GuardHitstopRemaining>0.f)GuardHitstopRemaining=FMath::Max(0.f,GuardHitstopRemaining-Delta);
}

float UMeleeGuardComponent::GuardRaiseSeconds() const
{
    if(ActiveHost==EMeleeGuardHost::Warhammer)return WarhammerGuard::EnterSeconds;
    return RuneSwordGuardTuning::RaiseSeconds;
}

float UMeleeGuardComponent::StatScale() const
{
    return ActiveHost==EMeleeGuardHost::KukriSingle?RuneSwordGuardTuning::SingleHandStatScale:1.f;
}

float UMeleeGuardComponent::BlockStaminaMultiplier() const
{
    if(ActiveHost==EMeleeGuardHost::KukriSingle)return RuneSwordGuardTuning::SingleHandBlockStaminaMultiplier;
    if(IsShieldGuard())return ActiveShieldStaminaMultiplier;
    return 1.f;
}

float UMeleeGuardComponent::ParryWindowMultiplier() const
{
    return IsShieldGuard()?ActiveShieldParryMultiplier:1.f;
}

float UMeleeGuardComponent::GuardMoveSpeedMultiplier() const
{
    const float ShieldMul=IsShieldGuard()?FMath::Clamp(ActiveShieldMoveSpeedMultiplier,0.5f,2.0f):1.f;
    return FMath::Clamp(RuneSwordGuardTuning::MoveMultiplier*ShieldMul,0.20f,1.00f);
}

float UMeleeGuardComponent::GuardRaiseSpeedMultiplier() const
{
    return IsShieldGuard()?FMath::Clamp(ActiveShieldRaiseSpeedMultiplier,0.5f,2.5f):1.f;
}

const FColdSteelItem* UMeleeGuardComponent::ResolveGuardItem(const UColdSteelStatusModel* Profile,EMeleeGuardHost& OutHost,FString& OutOffhandId) const
{
    OutHost=EMeleeGuardHost::None;
    OutOffhandId.Reset();
    if(!Profile)return nullptr;
    if(const auto* Tool=Profile->ActiveProductionTool())
    {
        if(PojunGrip::UsesHammerMotion(*Tool))
        {
            OutHost=EMeleeGuardHost::Warhammer;
            return Tool;
        }
        return nullptr;
    }
    if(const auto* Main=Profile->Equipped())
    {
        if(ColdSteelInventory::IsTwoHandedSword(*Main))
        {
            OutHost=EMeleeGuardHost::TwoHandedSword;
            return Main;
        }
        const int32 MainSlot=Profile->Snapshot().ActiveWeaponSlot;
        const auto* Off=Profile->Equipped(MainSlot==6?8:11);
        if(ColdSteelInventory::UsesKukriMoveset(*Main))
        {
            if(Off)
            {
                if(ColdSteelInventory::UsesKukriMoveset(*Off)&&Off->InstanceId!=Main->InstanceId)
                {
                    OutHost=EMeleeGuardHost::KukriDual;
                    OutOffhandId=Off->InstanceId;
                    return Main;
                }
                // Offhand shield pairs with one-handed melee: full baseline guard + shield stamina/parry modifiers.
                if(ColdSteelInventory::IsShield(*Off))
                {
                    OutHost=EMeleeGuardHost::KukriShield;
                    OutOffhandId=Off->InstanceId;
                    return Main;
                }
                // Offhand spellbook explicitly allows single-hand right guard; offhand pistol/torch/staff keep their own RMB.
                if(ColdSteelInventory::IsAlchemySpellbook(*Off))
                {
                    OutHost=EMeleeGuardHost::KukriSingle;
                    return Main;
                }
                return nullptr;
            }
            OutHost=EMeleeGuardHost::KukriSingle;
            return Main;
        }
        // Staff + Offhand Shield or Main-hand Torch + Offhand Shield: RMB guards with the offhand shield.
        if(Off&&ColdSteelInventory::IsShield(*Off)&&(ColdSteelInventory::IsStaff(*Main)||ColdSteelInventory::IsWoodenTorch(*Main)))
        {
            OutHost=EMeleeGuardHost::Shield;
            OutOffhandId=Off->InstanceId;
            return Off;
        }
        // Main-hand Pistol + Offhand Shield: RMB enters shield-braced ADS with simultaneous active shield guard DR/parry.
        if(Off&&ColdSteelInventory::IsShield(*Off)&&(ColdSteelInventory::IsDualPistol(*Main)||ColdSteelInventory::Text(*Main,TEXT("weaponType"))==TEXT("pistol")))
        {
            OutHost=EMeleeGuardHost::PistolShield;
            OutOffhandId=Off->InstanceId;
            return Off;
        }
        return nullptr;
    }
    // Empty main hand + lone offhand kukri/hatchet -> single-hand mirrored left guard.
    if(const auto* Lone=Profile->ActiveKukriWeapon();Lone&&ColdSteelInventory::UsesKukriMoveset(*Lone))
    {
        OutHost=EMeleeGuardHost::KukriSingle;
        return Lone;
    }
    // Empty main hand + lone offhand shield -> dedicated offhand shield guard.
    if(const auto* LoneShield=Profile->ActiveShield())
    {
        OutHost=EMeleeGuardHost::Shield;
        OutOffhandId=LoneShield->InstanceId;
        return LoneShield;
    }
    return nullptr;
}

void UMeleeGuardComponent::RefreshEquipment(UColdSteelStatusModel* Profile)
{
    if(!Character.IsValid()||(!Character->HasAuthority()&&!Character->IsLocallyControlled()))return;
    EMeleeGuardHost NextHost=EMeleeGuardHost::None;
    FString NextOffhand;
    const FColdSteelItem* Item=ResolveGuardItem(Profile,NextHost,NextOffhand);
    const FString NextId=Item?Item->InstanceId:FString();
    if(NextHost!=ActiveHost||NextId!=ActiveWeaponInstance||NextOffhand!=DualOffhandInstance)
    {
        ClearGuard();
        ActiveHost=NextHost;
        ActiveWeaponInstance=NextId;
        DualOffhandInstance=NextOffhand;
    }
    ActiveModifiers=FMeleeModifiers{};
    ActiveShieldStaminaMultiplier=1.f;
    ActiveShieldParryMultiplier=1.f;
    ActiveShieldMoveSpeedMultiplier=1.f;
    ActiveShieldRaiseSpeedMultiplier=1.f;
    if(Item&&Profile)
    {
        if(ActiveHost!=EMeleeGuardHost::Shield&&ActiveHost!=EMeleeGuardHost::PistolShield)
            ActiveModifiers=ColdSteelMelee::Evaluate(*Item,Profile).Modifiers;
        if(ActiveHost==EMeleeGuardHost::KukriDual&&!DualOffhandInstance.IsEmpty())
        {
            const int32 MainSlot=Profile->Snapshot().ActiveWeaponSlot;
            if(const auto* Off=Profile->Equipped(MainSlot==6?8:11);Off&&Off->InstanceId==DualOffhandInstance)
            {
                const auto OffMods=ColdSteelMelee::Evaluate(*Off,Profile).Modifiers;
                ActiveModifiers.BlockReduction=(ActiveModifiers.BlockReduction+OffMods.BlockReduction)*.5;
                ActiveModifiers.BlockStamina=(ActiveModifiers.BlockStamina+OffMods.BlockStamina)*.5;
                ActiveModifiers.ParryWindow=(ActiveModifiers.ParryWindow+OffMods.ParryWindow)*.5;
            }
        }
        else if(IsShieldGuard())
        {
            if(Profile->ActiveShield())
            {
                ActiveShieldStaminaMultiplier=static_cast<float>(ColdSteelShield::ActiveGuardStaminaMultiplier(Profile));
                ActiveShieldParryMultiplier=static_cast<float>(ColdSteelShield::ActiveParryWindowMultiplier(Profile));
                ActiveShieldMoveSpeedMultiplier=static_cast<float>(ColdSteelShield::ActiveGuardMoveSpeedMultiplier(Profile));
                ActiveShieldRaiseSpeedMultiplier=static_cast<float>(ColdSteelShield::ActiveGuardRaiseSpeedMultiplier(Profile));
            }
        }
    }
    SyncRuneSwordMirrors();
}

void UMeleeGuardComponent::SyncRuneSwordMirrors() const
{
    auto* Sword=Character.IsValid()?Character->FindComponentByClass<URuneSwordComponent>():nullptr;
    if(!Sword)return;
    // Only two-handed sword and warhammer share legacy URuneSwordComponent guard mirrors.
    // Never mirror shield/kukri/pistol-shield guard flags onto RuneSword, or RuneSword->IsBusy()
    // will falsely mark non-sword weapons (e.g. Pistol+Shield braced ADS) as busy and interrupt them.
    const bool bMirrorSwordOrTool=ActiveHost==EMeleeGuardHost::TwoHandedSword||ActiveHost==EMeleeGuardHost::Warhammer;
    Sword->bGuardHeld=bMirrorSwordOrTool&&bGuardHeld;
    Sword->bGuarding=bMirrorSwordOrTool&&bGuarding;
    Sword->bReturningGuard=bMirrorSwordOrTool&&bReturningGuard;
    Sword->bGuardReacting=bMirrorSwordOrTool&&bGuardReacting;
    Sword->bGuardBreakPose=bMirrorSwordOrTool&&bGuardBreakPose;
    Sword->bNetworkGuardParried=bMirrorSwordOrTool&&bNetworkGuardParried;
    Sword->GuardPoseTime=bMirrorSwordOrTool?GuardPoseTime:0.f;
    Sword->GuardReactionRate=bMirrorSwordOrTool?GuardReactionRate:1.f;
    Sword->GuardStartedAt=bMirrorSwordOrTool?GuardStartedAt:-100.;
    Sword->GuardReleasedAt=bMirrorSwordOrTool?GuardReleasedAt:-100.;
    Sword->GuardFeedbackAt=bMirrorSwordOrTool?GuardFeedbackAt:-100.;
    Sword->GuardFeedbackStrength=bMirrorSwordOrTool?GuardFeedbackStrength:0.f;
    Sword->NetworkGuardRaisedAt=bMirrorSwordOrTool?NetworkGuardRaisedAt:-100.;
    Sword->NetworkGuardLoweredAt=bMirrorSwordOrTool?NetworkGuardLoweredAt:-100.;
    Sword->GuardIntentSerial=bMirrorSwordOrTool?GuardIntentSerial:0u;
    Sword->ServerGuardIntentSerial=bMirrorSwordOrTool?ServerGuardIntentSerial:0u;
    Sword->ToolGuardInstance=ActiveHost==EMeleeGuardHost::Warhammer?ActiveWeaponInstance:FString();
    Sword->ToolGuardClip=ActiveHost==EMeleeGuardHost::Warhammer?ToolGuardClip:NAME_None;
    Sword->ToolGuardAge=ActiveHost==EMeleeGuardHost::Warhammer?ToolGuardAge:0.f;
    if(ActiveHost==EMeleeGuardHost::Warhammer)Sword->ToolGuardModifiers=ActiveModifiers;
}

void UMeleeGuardComponent::ForceAuditToolPose(FName Clip,float Age,float PoseSeconds,bool bBreak)
{
    ToolGuardClip=Clip;
    ToolGuardAge=Age;
    GuardPoseTime=PoseSeconds;
    bGuardBreakPose=bBreak;
    SyncRuneSwordMirrors();
}

bool UMeleeGuardComponent::CanStartGuardLocally() const
{
    auto* Pawn=Character.Get();
    if(!Pawn||!IsGuardWeaponEquipped())return false;
    if(Pawn->IsCastBlockingLeftHandAction()||Pawn->IsDodging()||Pawn->IsSliding())return false;
    if(const auto* Book=Pawn->FindComponentByClass<USpellbookComponent>();Book&&Book->IsFocusActive())return false;
    if(const auto* Broken=Pawn->FindComponentByClass<UPlayerGuardBreakComponent>();Broken&&Broken->IsActive())return false;
    if(ActiveHost==EMeleeGuardHost::TwoHandedSword)
    {
        const auto* Sword=Pawn->FindComponentByClass<URuneSwordComponent>();
        return Sword&&Sword->IsEquipped()&&Sword->CanUse()&&Sword->Animations.FindRef(TEXT("Guard"))
            &&!Sword->bChainSlash&&!Sword->bChainSlashPending&&!Sword->bUppercut&&!Sword->bWhirlwind
            &&!Sword->bDashAttack&&!Sword->bAttacking&&!Sword->bEquipping&&!Sword->bInspecting
            &&!Sword->bCharging&&!Sword->bReturningCharge&&!Sword->bKnockdownPose;
    }
    if(ActiveHost==EMeleeGuardHost::Warhammer)
    {
        const auto* Tool=Pawn->FindComponentByClass<UProductionToolComponent>();
        return Tool&&Tool->CanStartGuard();
    }
    if(IsKukriGuard())
    {
        const auto* Kukri=Pawn->FindComponentByClass<UKukriWeaponComponent>();
        return Kukri&&Kukri->CanStartGuard();
    }
    if(IsShieldGuard())
    {
        const auto* Shield=UOffhandShieldComponent::Find(Pawn);
        if(!Shield||!Shield->CanStartGuard())return false;
        if(ActiveHost==EMeleeGuardHost::KukriShield)
        {
            if(const auto* Kukri=Pawn->FindComponentByClass<UKukriWeaponComponent>();Kukri&&(Kukri->IsAttackBusy()||Kukri->IsHeavyCharging()))return false;
        }
        if(const auto* Staff=Pawn->FindComponentByClass<UStaffWeaponComponent>();Staff&&Staff->IsEquipped()&&(Staff->IsPrimaryAttacking()||Staff->IsQuickCombatActive()))return false;
        return true;
    }
    return false;
}

bool UMeleeGuardComponent::CanMaintainNetworkGuard() const
{
    const auto* Pawn=Character.Get();
    const auto* Model=ColdSteelAuthority::ForPawn(Pawn);
    if(!Pawn||!Model||!IsGuardWeaponEquipped())return false;
    EMeleeGuardHost ResolvedHost=EMeleeGuardHost::None;
    FString ResolvedOffhand;
    const auto* Item=ResolveGuardItem(Model,ResolvedHost,ResolvedOffhand);
    if(!Item||ResolvedHost!=ActiveHost||Item->InstanceId!=ActiveWeaponInstance||ResolvedOffhand!=DualOffhandInstance)return false;
    const auto* Health=Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
    const auto* Broken=Pawn->FindComponentByClass<UPlayerGuardBreakComponent>();
    const auto* Sword=Pawn->FindComponentByClass<URuneSwordComponent>();
    const auto* Tool=Pawn->FindComponentByClass<UProductionToolComponent>();
    const auto* Kukri=Pawn->FindComponentByClass<UKukriWeaponComponent>();
    const auto* Shield=UOffhandShieldComponent::Find(Pawn);
    const auto* Book=Pawn->FindComponentByClass<USpellbookComponent>();
    const auto* PS=Pawn->GetPlayerState<AColdSteelPlayerState>();
    const bool SwordBusy=Sword&&(Sword->bChainSlash||Sword->bChainSlashPending
        ||(Pawn->IsLocallyControlled()&&(Sword->bAttacking||Sword->bUppercut||Sword->bWhirlwind||Sword->bCharging||Sword->bReturningCharge||Sword->bEquipping)));
    const bool ToolBusy=ActiveHost==EMeleeGuardHost::Warhammer&&Tool&&Tool->HasAuthorityAttackInFlight();
    const bool KukriBusy=(IsKukriGuard()||ActiveHost==EMeleeGuardHost::KukriShield)&&Kukri&&(Kukri->IsHeavyCharging()||(Pawn->IsLocallyControlled()&&Kukri->IsAttackBusy()));
    const bool NetAttackBusy=PS&&(PS->IsQuickCombatExecuting(Pawn)||PS->HasGenericMeleeBusy(Pawn)
        ||PS->IsSwordWhirlwindExecuting(Pawn)||PS->IsSwordUppercutExecuting(Pawn)
        ||PS->IsShadowStepExecuting(Pawn)||PS->IsKukriAttackExecuting(Pawn)
        ||(IsShieldGuard()&&PS->IsServerShieldThrowActive(Pawn)));
    const bool HostUsable=ActiveHost==EMeleeGuardHost::TwoHandedSword?(Sword&&Sword->CanUse())
        :ActiveHost==EMeleeGuardHost::Warhammer?(Tool&&Tool->CanUse())
        :IsShieldGuard()?(Shield&&Shield->CanUseGuardPresentation())
        :(Kukri&&Kukri->CanUseGuardPresentation());
    return !SwordBusy&&!ToolBusy&&!KukriBusy&&!NetAttackBusy
        &&!(IsShieldGuard()&&Pawn->IsShieldThrowBlockingLeftHand())
        &&!(Book&&Book->IsFocusActive())
        &&Health&&!Health->IsDead()&&!(Broken&&Broken->IsActive())
        &&!UBoundCongregateCaptureComponent::IsCaptured(Pawn)&&!Pawn->IsTraversing()
        &&!Pawn->IsDodging()&&!Pawn->IsSliding()&&!Pawn->IsCastBlockingLeftHandAction()
        &&(!Pawn->IsLocallyControlled()||HostUsable);
}

void UMeleeGuardComponent::BeginGuard()
{
    auto* Pawn=Character.Get();
    if(!Pawn||!IsGuardWeaponEquipped())return;
    // Pressing RMB defense immediately breaks any sustained/pending spell cast.
    if(Pawn->HasInterruptibleSpellCast())Pawn->InterruptActiveSpellCasts();
    if(ActiveHost==EMeleeGuardHost::Warhammer)
    {
        auto* Tool=Pawn->FindComponentByClass<UProductionToolComponent>();
        if(!Tool||!Tool->CanQueueGuard())return;
        Tool->PrepareGuard();
        bGuardHeld=true;
        TryBeginGuard();
        return;
    }
    if(ActiveHost==EMeleeGuardHost::TwoHandedSword)
    {
        auto* Sword=Pawn->FindComponentByClass<URuneSwordComponent>();
        if(!Sword||Sword->bChainSlash||Sword->bUppercut||Sword->bWhirlwind||Sword->bDashAttack)return;
        if(!Sword->IsEquipped()||!Sword->CanUse()||!Sword->Animations.FindRef(TEXT("Guard")))return;
        if(Sword->bInspecting)Sword->CancelAction();
        bGuardHeld=true;Sword->bQueuedAttack=false;Sword->RingPrimaryDownAt=-1.;
        if(Sword->bCharging)Sword->ReturnFromCharge();
        TryBeginGuard();
        return;
    }
    if(IsKukriGuard())
    {
        auto* Kukri=Pawn->FindComponentByClass<UKukriWeaponComponent>();
        if(!Kukri||!Kukri->CanQueueGuard())return;
        Kukri->PrepareGuard();
        bGuardHeld=true;
        TryBeginGuard();
        return;
    }
    if(IsShieldGuard())
    {
        auto* Shield=UOffhandShieldComponent::Find(Pawn);
        if(!Shield||!Shield->CanQueueGuard())return;
        if(ActiveHost==EMeleeGuardHost::KukriShield)
            if(auto* Kukri=Pawn->FindComponentByClass<UKukriWeaponComponent>())Kukri->PrepareGuard();
        Shield->PrepareGuard();
        bGuardHeld=true;
        TryBeginGuard();
    }
}

void UMeleeGuardComponent::TryBeginGuard()
{
    if(!bGuardHeld||bGuarding||bGuardBreakPose||bGuardReacting||!CanStartGuardLocally())return;
    auto* Pawn=Character.Get();
    auto* Profile=GetWorld()&&GetWorld()->GetGameInstance()?GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>():nullptr;
    if(!Profile||Profile->Stamina()<=0.f)return;
    const double Now=GetWorld()->GetTimeSeconds();
    const float ReGuardCooldown=(RuneSwordGuardTuning::RaiseSeconds+RuneSwordGuardTuning::LowerSeconds)/GuardRaiseSpeedMultiplier();
    if(Now-GuardReleasedAt<ReGuardCooldown)return;

    const bool bWasReturning=bReturningGuard;
    const float Entry=bWasReturning?GuardPoseTime:0.f;
    bGuarding=true;bReturningGuard=false;GuardStartedAt=Now;bNetworkGuardParried=false;ParryChainGraceUntil=-100.;
    SendGuardIntent(true);
    Profile->DelayStaminaRecovery();

    if(ActiveHost==EMeleeGuardHost::Warhammer)
    {
        GuardPoseTime=Entry;ToolGuardAge=Entry;ToolGuardClip=TEXT("GuardEnter");
        SyncRuneSwordMirrors();
        return;
    }
    if(ActiveHost==EMeleeGuardHost::TwoHandedSword)
    {
        auto* Sword=Pawn->FindComponentByClass<URuneSwordComponent>();
        if(!Sword)return;
        const float ViewEntry=bWasReturning&&Sword->CurrentClip==TEXT("Guard")
            ?FMath::Min(Sword->Elapsed,SwordGuardHoldStart(Sword->CurrentAnimation)):0.f;
        GuardPoseTime=Entry;
        Sword->StopRift();
        Sword->SetClip(TEXT("Guard"),false);
        Sword->Elapsed=ViewEntry;
        Sword->SamplePose(ViewEntry);
        Sword->Viewmodel->SetRelativeLocation(FVector::ZeroVector);
        Sword->Viewmodel->SetRelativeRotation(FRotator(0,90,0));
        SyncRuneSwordMirrors();
        return;
    }
    if(IsKukriGuard())
    {
        auto* Kukri=Pawn->FindComponentByClass<UKukriWeaponComponent>();
        bDualKukriPose=ActiveHost==EMeleeGuardHost::KukriDual;
        const FName WantClip=KukriGuardClipName();
        const float ViewEntry=KukriGuardClip==WantClip?FMath::Min(KukriGuardAge,KukriGuardMotion::HoldStartSeconds):0.f;
        GuardPoseTime=Entry;
        KukriGuardClip=WantClip;
        KukriGuardAge=ViewEntry;
        if(Kukri)Kukri->EnterGuardPresentation(WantClip,ViewEntry);
        SyncRuneSwordMirrors();
        return;
    }
    if(IsShieldGuard())
    {
        auto* Shield=UOffhandShieldComponent::Find(Pawn);
        const FName WantClip=Shield?Shield->GuardClipForHost(IsPistolShieldGuard(),false):OffhandShieldAssets::ClipGuard;
        const float LiveHold=(Shield&&Shield->CurrentClipName()==WantClip)
            ?FMath::Min(Shield->CurrentClipElapsed(),OffhandShieldAssets::GuardHoldStartSeconds):0.f;
        const float ViewEntry=FMath::Max(
            ShieldGuardClip==WantClip?FMath::Min(ShieldGuardAge,OffhandShieldAssets::GuardHoldStartSeconds):0.f,
            LiveHold);
        GuardPoseTime=FMath::Max(Entry,RuneSwordGuardTuning::RaiseSeconds*(ViewEntry/FMath::Max(0.01f,OffhandShieldAssets::GuardHoldStartSeconds)));
        ShieldGuardClip=WantClip;
        ShieldGuardAge=ViewEntry;
        if(Shield)Shield->EnterGuardPresentation(WantClip,ViewEntry,false);
        SyncRuneSwordMirrors();
    }
}

void UMeleeGuardComponent::ReleaseGuard()
{
    const bool bHadIntent=bGuardHeld||bGuarding;
    const bool bWasGuarding=bGuarding;
    bGuardHeld=false;
    if(bHadIntent)SendGuardIntent(false);
    // P0-4 fix: only record raise/lower cooldown when guard was actually raised.
    if(!bWasGuarding){SyncRuneSwordMirrors();return;}
    GuardReleasedAt=GetWorld()?GetWorld()->GetTimeSeconds():0.;
    bGuarding=false;bReturningGuard=true;
    if(ActiveHost==EMeleeGuardHost::TwoHandedSword&&Character.IsValid())
    {
        if(auto* Sword=Character->FindComponentByClass<URuneSwordComponent>())
        {
            const bool bMidReaction=bGuardReacting&&Sword->CurrentClip==TEXT("GuardHit");
            if(bMidReaction||(!bGuardReacting&&Sword->CurrentClip==TEXT("Guard")&&Sword->Elapsed>SwordGuardHoldStart(Sword->CurrentAnimation)))
            {
                if(auto* Arms=Cast<URuneSwordMeshComponent>(Sword->Viewmodel))Arms->CaptureLocomotionEntry(.12f);
                if(bMidReaction){bGuardReacting=false;Sword->SetClip(TEXT("Guard"),false);GuardPoseTime=RuneSwordGuardTuning::RaiseSeconds;}
                Sword->Elapsed=SwordGuardHoldStart(Sword->CurrentAnimation);
            }
        }
    }
    else if(ActiveHost==EMeleeGuardHost::Warhammer)
    {
        bGuardReacting=false;
        if(ToolGuardClip!=TEXT("GuardEnter")){ToolGuardAge=0.f;ToolGuardClip=TEXT("GuardExit");}
    }
    else if(IsKukriGuard()&&Character.IsValid())
    {
        auto* Kukri=Character->FindComponentByClass<UKukriWeaponComponent>();
        const FName GuardClip=KukriGuardClipName();
        const bool bMidReaction=bGuardReacting;
        bGuardReacting=false;
        if(Kukri)
        {
            if(bMidReaction||KukriGuardAge>KukriGuardMotion::HoldStartSeconds)
            {
                Kukri->CaptureGuardBlend(.10f);
                KukriGuardClip=GuardClip;
                KukriGuardAge=KukriGuardMotion::HoldStartSeconds;
                GuardPoseTime=RuneSwordGuardTuning::RaiseSeconds;
                Kukri->EnterGuardPresentation(GuardClip,KukriGuardAge,false);
            }
        }
    }
    else if(IsShieldGuard()&&Character.IsValid())
    {
        auto* Shield=UOffhandShieldComponent::Find(Character.Get());
        const bool bMidReaction=bGuardReacting;
        bGuardReacting=false;
        if(Shield)
        {
            if(bMidReaction||ShieldGuardAge>OffhandShieldAssets::GuardHoldStartSeconds)
            {
                Shield->CaptureGuardBlend(.10f);
                ShieldGuardClip=Shield->GuardClipForHost(IsPistolShieldGuard(),false);
                ShieldGuardAge=OffhandShieldAssets::GuardHoldStartSeconds;
                GuardPoseTime=RuneSwordGuardTuning::RaiseSeconds;
                Shield->EnterGuardPresentation(ShieldGuardClip,ShieldGuardAge,false);
            }
        }
    }
    if(auto* Profile=GetWorld()&&GetWorld()->GetGameInstance()?GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>():nullptr)
        Profile->DelayStaminaRecovery();
    SyncRuneSwordMirrors();
}

void UMeleeGuardComponent::ClearGuard()
{
    if(bGuardHeld||bGuarding)SendGuardIntent(false);
    const bool bWasKukriPose=IsKukriGuard()&&(bGuarding||bReturningGuard||bGuardReacting||bGuardBreakPose);
    const bool bWasShieldPose=IsShieldGuard()&&(bGuarding||bReturningGuard||bGuardReacting||bGuardBreakPose);
    bGuardHeld=bGuarding=bReturningGuard=bGuardReacting=bGuardBreakPose=bNetworkGuardParried=false;
    GuardPoseTime=0.f;GuardFeedbackStrength=0.f;GuardFeedbackAt=-100.;GuardHitstopRemaining=0.f;ParryChainGraceUntil=-100.;
    ToolGuardClip=NAME_None;ToolGuardAge=0.f;
    KukriGuardClip=NAME_None;KukriGuardAge=0.f;
    ShieldGuardClip=NAME_None;ShieldGuardAge=0.f;
    if(bWasKukriPose&&Character.IsValid())
        if(auto* Kukri=Character->FindComponentByClass<UKukriWeaponComponent>())Kukri->ExitGuardPresentation();
    if(bWasShieldPose&&Character.IsValid())
        if(auto* Shield=UOffhandShieldComponent::Find(Character.Get()))Shield->ExitGuardPresentation();
    SyncRuneSwordMirrors();
}

void UMeleeGuardComponent::CancelForHost(EMeleeGuardHost TargetHost)
{
    if(ActiveHost==TargetHost)ClearGuard();
}

void UMeleeGuardComponent::PresentGuardBreak()
{
    if(!Character.IsValid()||!Character->IsLocallyControlled()||!IsGuardWeaponEquipped())return;
    auto* Sword=Character->FindComponentByClass<URuneSwordComponent>();
    if(ActiveHost==EMeleeGuardHost::TwoHandedSword&&Sword&&Sword->bKnockdownPose)return;
    bGuarding=bGuardHeld=bGuardReacting=bReturningGuard=false;
    bGuardBreakPose=true;
    GuardFeedbackAt=GetWorld()?GetWorld()->GetTimeSeconds():0.;
    GuardFeedbackStrength=1.8f;
    EnsureAudioLoaded();
    if(IsShieldGuard())
    {
        if(UWorld* World=GetWorld())
            if(auto* ShieldAudio=World->GetSubsystem<UShieldAudioSubsystem>())
                ShieldAudio->PlayCue(Character.Get(),EShieldAudioCue::GuardBreak,
                    Character.IsValid()?Character->GetActorLocation():FVector::ZeroVector,false,1.02f,1.0f);
    }
    else
    {
        PlayLocalGuardSound(false);
    }
    if(ActiveHost==EMeleeGuardHost::Warhammer)
    {
        ToolGuardClip=TEXT("GuardBreak");ToolGuardAge=0.f;
    }
    else if(ActiveHost==EMeleeGuardHost::TwoHandedSword&&Sword)
    {
        Sword->SetClip(Sword->Animations.FindRef(TEXT("GuardBreak"))?TEXT("GuardBreak"):TEXT("Idle"),false);
    }
    else if(IsKukriGuard())
    {
        bDualKukriPose=ActiveHost==EMeleeGuardHost::KukriDual;
        KukriGuardClip=KukriGuardBreakClipName();
        KukriGuardAge=0.f;
        if(auto* Kukri=Character->FindComponentByClass<UKukriWeaponComponent>())
            Kukri->EnterGuardPresentation(KukriGuardClip,0.f,true);
    }
    else if(IsShieldGuard())
    {
        if(IsPistolShieldGuard())
            Character->InterruptAimForGuardBreak();
        ShieldGuardClip=OffhandShieldAssets::ClipGuardBreak;
        ShieldGuardAge=0.f;
        if(auto* Shield=UOffhandShieldComponent::Find(Character.Get()))
            Shield->EnterGuardPresentation(ShieldGuardClip,0.f,true);
    }
    SyncRuneSwordMirrors();
}

// --------------------------------------------------------------------------- Sword Presentation Tick
bool UMeleeGuardComponent::TickSwordGuard(float Delta)
{
    auto* Sword=ActiveHost==EMeleeGuardHost::TwoHandedSword&&Character.IsValid()?Character->FindComponentByClass<URuneSwordComponent>():nullptr;
    if(!Sword)return false;
    if(bGuarding&&(Character->IsCastBlockingLeftHandAction()||Character->IsDodging()||Character->IsSliding()))
    {Sword->CancelAction();return true;}
    TryBeginGuard();
    const float StepDelta=ConsumeHitstop(Delta);
    if(bGuardReacting)
    {
        if(Sword->CurrentAnimation)
        {
            Sword->Elapsed=FMath::Min(Sword->CurrentAnimation->GetPlayLength(),Sword->Elapsed+StepDelta*GuardReactionRate);
            Sword->SamplePose(Sword->Elapsed);
            if(Sword->Elapsed>=Sword->CurrentAnimation->GetPlayLength())
            {
                bGuardReacting=false;Sword->SetClip(TEXT("Guard"),false);
                GuardPoseTime=RuneSwordGuardTuning::RaiseSeconds;
                Sword->Elapsed=SwordGuardHoldStart(Sword->CurrentAnimation);
                Sword->SamplePose(Sword->Elapsed);
            }
        }
        SyncRuneSwordMirrors();
        return true;
    }
    const float Speed=LightningHaste::ActionSpeed(GetOwner())*GuardRaiseSpeedMultiplier();
    if(bGuarding)
    {
        GuardPoseTime=FMath::Min(RuneSwordGuardTuning::RaiseSeconds,GuardPoseTime+StepDelta*Speed);
        Sword->Elapsed=AdvanceSwordGuardView(Sword->CurrentAnimation,Sword->Elapsed,StepDelta,Speed);
        Sword->SamplePose(Sword->Elapsed);
        SyncRuneSwordMirrors();
        return true;
    }
    if(bReturningGuard)
    {
        GuardPoseTime=FMath::Max(0.f,GuardPoseTime-StepDelta*Speed*RuneSwordGuardTuning::RaiseSeconds/RuneSwordGuardTuning::LowerSeconds);
        const float Hold=SwordGuardHoldStart(Sword->CurrentAnimation);
        Sword->Elapsed=FMath::Max(0.f,FMath::Min(Sword->Elapsed,Hold)-StepDelta*Speed*Hold/RuneSwordGuardTuning::LowerSeconds);
        Sword->SamplePose(Sword->Elapsed);
        if(Sword->Elapsed<=0.f){bReturningGuard=false;GuardPoseTime=0.f;Sword->SetClip(TEXT("Idle"),true);}
        SyncRuneSwordMirrors();
        return true;
    }
    return false;
}

bool UMeleeGuardComponent::TickSwordGuardBreak(float Delta)
{
    auto* Pawn=Character.Get();
    auto* Sword=ActiveHost==EMeleeGuardHost::TwoHandedSword&&bGuardBreakPose&&Pawn?Pawn->FindComponentByClass<URuneSwordComponent>():nullptr;
    if(!Sword)return false;
    auto* PC=Cast<APlayerController>(Pawn->GetController());
    const auto* Health=Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
    if(!Sword->CanPresent()||AFPSGAMEPlayerController::BlocksActionContinuation(PC)||(Health&&Health->IsDead()))
    {Sword->CancelAction();return false;}
    FPSComponentVisibility::SetVisibilityTree(Sword->Viewmodel,true);
    if(Sword->CurrentAnimation){Sword->Elapsed=FMath::Min(Sword->CurrentAnimation->GetPlayLength(),Sword->Elapsed+Delta);Sword->SamplePose(Sword->Elapsed);}
    const auto* Broken=Pawn->FindComponentByClass<UPlayerGuardBreakComponent>();
    if(!Broken||!Broken->IsActive())
    {
        bGuardBreakPose=false;Sword->SetClip(TEXT("Idle"),true);
        if(auto* Arms=Cast<URuneSwordMeshComponent>(Sword->Viewmodel))Arms->CaptureLocomotionEntry(.32f);
        SyncRuneSwordMirrors();
    }
    return true;
}

// --------------------------------------------------------------------------- Warhammer Presentation Tick
bool UMeleeGuardComponent::GetToolGuardPose(FName& Clip,float& Seconds,float& Age) const
{
    if(ActiveHost!=EMeleeGuardHost::Warhammer||!IsGuardPoseActive()||ToolGuardClip.IsNone())return false;
    Clip=ToolGuardClip;Age=ToolGuardAge;
    Seconds=Clip==TEXT("GuardHold")?FMath::Fmod(ToolGuardAge,WarhammerGuard::HoldSeconds):ToolGuardAge;
    return true;
}

void UMeleeGuardComponent::AdvanceToolGuard(float Delta)
{
    if(ActiveHost!=EMeleeGuardHost::Warhammer||!Character.IsValid())return;
    const auto* Tool=Character->FindComponentByClass<UProductionToolComponent>();
    if(!Tool||!Tool->CanPresent()){ClearGuard();return;}
    if(bGuardBreakPose)
    {
        ToolGuardAge=FMath::Min(WarhammerGuard::BreakSeconds,ToolGuardAge+Delta);
        const auto* Broken=Character->FindComponentByClass<UPlayerGuardBreakComponent>();
        if(!Broken||!Broken->IsActive()){bGuardBreakPose=false;ToolGuardClip=NAME_None;}
        SyncRuneSwordMirrors();
        return;
    }
    if(!Tool->CanUse()||Character->IsCastBlockingLeftHandAction()||Character->IsDodging()||Character->IsSliding())
    {ClearGuard();return;}
    TryBeginGuard();
    const float StepDelta=ConsumeHitstop(Delta);
    if(bGuardReacting)
    {
        ToolGuardAge=FMath::Min(WarhammerGuard::HitSeconds,ToolGuardAge+StepDelta*GuardReactionRate);
        if(ToolGuardAge>=WarhammerGuard::HitSeconds)
        {bGuardReacting=false;ToolGuardClip=TEXT("GuardHold");ToolGuardAge=0.f;}
        SyncRuneSwordMirrors();
        return;
    }
    const float Speed=LightningHaste::ActionSpeed(GetOwner())*GuardRaiseSpeedMultiplier();
    if(bGuarding)
    {
        ToolGuardAge+=StepDelta*Speed;
        if(ToolGuardClip==TEXT("GuardEnter"))
        {
            GuardPoseTime=FMath::Min(WarhammerGuard::EnterSeconds,ToolGuardAge);
            if(ToolGuardAge>=WarhammerGuard::EnterSeconds)
            {ToolGuardAge-=WarhammerGuard::EnterSeconds;ToolGuardClip=TEXT("GuardHold");}
        }
        SyncRuneSwordMirrors();
        return;
    }
    if(bReturningGuard)
    {
        if(ToolGuardClip==TEXT("GuardEnter"))
        {
            ToolGuardAge=FMath::Max(0.f,ToolGuardAge-StepDelta*Speed*WarhammerGuard::EnterSeconds/WarhammerGuard::ExitSeconds);
            GuardPoseTime=ToolGuardAge;
            if(ToolGuardAge<=0.f){bReturningGuard=false;ToolGuardClip=NAME_None;}
        }
        else
        {
            ToolGuardAge=FMath::Min(WarhammerGuard::ExitSeconds,ToolGuardAge+StepDelta*Speed);
            GuardPoseTime=WarhammerGuard::EnterSeconds*(1.f-ToolGuardAge/WarhammerGuard::ExitSeconds);
            if(ToolGuardAge>=WarhammerGuard::ExitSeconds){bReturningGuard=false;ToolGuardClip=NAME_None;}
        }
        SyncRuneSwordMirrors();
    }
}

// --------------------------------------------------------------------------- Kukri / Hatchet Presentation Tick
FName UMeleeGuardComponent::KukriGuardClipName() const
{ return bDualKukriPose?KukriGuardMotion::DualGuard:KukriGuardMotion::SingleGuard; }
FName UMeleeGuardComponent::KukriGuardHitClipName() const
{ return bDualKukriPose?KukriGuardMotion::DualGuardHit:KukriGuardMotion::SingleGuardHit; }
FName UMeleeGuardComponent::KukriGuardBreakClipName() const
{ return bDualKukriPose?KukriGuardMotion::DualGuardBreak:KukriGuardMotion::SingleGuardBreak; }

bool UMeleeGuardComponent::GetKukriGuardPose(FName& Clip,float& Seconds,float& Age) const
{
    if(!IsKukriGuard()||!IsGuardPoseActive()||KukriGuardClip.IsNone())return false;
    Clip=KukriGuardClip;Seconds=KukriGuardAge;Age=KukriGuardAge;
    return true;
}

bool UMeleeGuardComponent::TickKukriGuardBreak(float Delta)
{
    if(!IsKukriGuard()||!bGuardBreakPose||!Character.IsValid())return false;
    auto* Pawn=Character.Get();
    auto* Kukri=Pawn->FindComponentByClass<UKukriWeaponComponent>();
    auto* PC=Cast<APlayerController>(Pawn->GetController());
    const auto* Health=Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
    if(!Kukri||!Kukri->CanPresentGuard()||AFPSGAMEPlayerController::BlocksActionContinuation(PC)||(Health&&Health->IsDead()))
    {ClearGuard();return false;}
    KukriGuardAge=FMath::Min(KukriGuardMotion::BreakSeconds,KukriGuardAge+Delta);
    Kukri->SampleGuardPresentation(KukriGuardClip,KukriGuardAge);
    const auto* Broken=Pawn->FindComponentByClass<UPlayerGuardBreakComponent>();
    if(!Broken||!Broken->IsActive())
    {
        bGuardBreakPose=false;KukriGuardClip=NAME_None;KukriGuardAge=0.f;
        Kukri->ExitGuardPresentation(.28f);
        SyncRuneSwordMirrors();
    }
    return true;
}

bool UMeleeGuardComponent::TickKukriGuard(float Delta)
{
    if(!IsKukriGuard()||!Character.IsValid())return false;
    auto* Kukri=Character->FindComponentByClass<UKukriWeaponComponent>();
    if(!Kukri)return false;
    if(bGuarding&&(Character->IsCastBlockingLeftHandAction()||Character->IsShieldThrowBlockingLeftHand()||Character->IsDodging()||Character->IsSliding()))
    {ClearGuard();return true;}
    TryBeginGuard();
    const float StepDelta=ConsumeHitstop(Delta);
    if(bGuardReacting)
    {
        const float HitLen=Kukri->GuardClipLength(KukriGuardClip,bDualKukriPose?KukriGuardMotion::DualHitSeconds:KukriGuardMotion::HitSeconds);
        KukriGuardAge=FMath::Min(HitLen,KukriGuardAge+StepDelta*GuardReactionRate);
        Kukri->SampleGuardPresentation(KukriGuardClip,KukriGuardAge);
        if(KukriGuardAge>=HitLen)
        {
            bGuardReacting=false;
            KukriGuardClip=KukriGuardClipName();
            GuardPoseTime=RuneSwordGuardTuning::RaiseSeconds;
            KukriGuardAge=KukriGuardMotion::HoldStartSeconds;
            Kukri->EnterGuardPresentation(KukriGuardClip,KukriGuardAge,false);
        }
        SyncRuneSwordMirrors();
        return true;
    }
    const float Speed=LightningHaste::ActionSpeed(GetOwner())*GuardRaiseSpeedMultiplier();
    if(bGuarding)
    {
        GuardPoseTime=FMath::Min(RuneSwordGuardTuning::RaiseSeconds,GuardPoseTime+StepDelta*Speed);
        KukriGuardAge=KukriGuardMotion::AdvanceView(Kukri->GuardAnimation(KukriGuardClip),KukriGuardAge,StepDelta,Speed);
        Kukri->SampleGuardPresentation(KukriGuardClip,KukriGuardAge);
        SyncRuneSwordMirrors();
        return true;
    }
    if(bReturningGuard)
    {
        GuardPoseTime=FMath::Max(0.f,GuardPoseTime-StepDelta*Speed*RuneSwordGuardTuning::RaiseSeconds/RuneSwordGuardTuning::LowerSeconds);
        const float Hold=KukriGuardMotion::HoldStartSeconds;
        KukriGuardAge=FMath::Max(0.f,FMath::Min(KukriGuardAge,Hold)-StepDelta*Speed*Hold/RuneSwordGuardTuning::LowerSeconds);
        Kukri->SampleGuardPresentation(KukriGuardClip,KukriGuardAge);
        if(KukriGuardAge<=0.f)
        {
            bReturningGuard=false;GuardPoseTime=0.f;KukriGuardClip=NAME_None;KukriGuardAge=0.f;
            Kukri->ExitGuardPresentation(.08f);
        }
        SyncRuneSwordMirrors();
        return true;
    }
    return false;
}

// --------------------------------------------------------------------------- Offhand Shield Presentation Tick
bool UMeleeGuardComponent::GetShieldGuardPose(FName& Clip,float& Seconds,float& Age) const
{
    if(!IsShieldGuard()||!IsGuardPoseActive()||ShieldGuardClip.IsNone())return false;
    Clip=ShieldGuardClip;Seconds=ShieldGuardAge;Age=ShieldGuardAge;
    return true;
}

bool UMeleeGuardComponent::TickShieldGuardBreak(float Delta)
{
    if(!IsShieldGuard()||!bGuardBreakPose||!Character.IsValid())return false;
    auto* Pawn=Character.Get();
    auto* Shield=UOffhandShieldComponent::Find(Pawn);
    auto* PC=Cast<APlayerController>(Pawn->GetController());
    const auto* Health=Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
    if(!Shield||!Shield->CanPresentGuard()||AFPSGAMEPlayerController::BlocksActionContinuation(PC)||(Health&&Health->IsDead()))
    {ClearGuard();return false;}
    ShieldGuardAge=FMath::Min(OffhandShieldAssets::GuardBreakSeconds,ShieldGuardAge+Delta);
    Shield->SampleGuardPresentation(ShieldGuardClip,ShieldGuardAge);
    const auto* Broken=Pawn->FindComponentByClass<UPlayerGuardBreakComponent>();
    if(!Broken||!Broken->IsActive())
    {
        bGuardBreakPose=false;ShieldGuardClip=NAME_None;ShieldGuardAge=0.f;
        Shield->ExitGuardPresentation(.28f);
        SyncRuneSwordMirrors();
    }
    return true;
}

bool UMeleeGuardComponent::TickShieldGuard(float Delta)
{
    if(!IsShieldGuard()||!Character.IsValid())return false;
    auto* Shield=UOffhandShieldComponent::Find(Character.Get());
    if(!Shield)return false;
    if(bGuarding&&(Character->IsCastBlockingLeftHandAction()||Character->IsShieldThrowBlockingLeftHand()||Character->IsDodging()||Character->IsSliding()))
    {ClearGuard();return true;}
    if(IsPistolShieldGuard()&&(bGuarding||bGuardHeld)&&!Character->IsAiming())
    {ReleaseGuard();}
    TryBeginGuard();
    const float StepDelta=ConsumeHitstop(Delta);
    if(bGuardReacting)
    {
        const float HitLen=Shield->GuardClipLength(ShieldGuardClip,OffhandShieldAssets::GuardHitSeconds);
        ShieldGuardAge=FMath::Min(HitLen,ShieldGuardAge+StepDelta*GuardReactionRate);
        Shield->SampleGuardPresentation(ShieldGuardClip,ShieldGuardAge);
        if(ShieldGuardAge>=HitLen)
        {
            bGuardReacting=false;
            ShieldGuardClip=Shield->GuardClipForHost(IsPistolShieldGuard(),false);
            GuardPoseTime=RuneSwordGuardTuning::RaiseSeconds;
            ShieldGuardAge=OffhandShieldAssets::GuardHoldStartSeconds;
            Shield->EnterGuardPresentation(ShieldGuardClip,ShieldGuardAge,false);
        }
        SyncRuneSwordMirrors();
        return true;
    }
    const float Speed=LightningHaste::ActionSpeed(GetOwner())*GuardRaiseSpeedMultiplier();
    if(bGuarding)
    {
        GuardPoseTime=FMath::Min(RuneSwordGuardTuning::RaiseSeconds,GuardPoseTime+StepDelta*Speed);
        ShieldGuardAge=OffhandShieldAssets::AdvanceGuardView(Shield->GuardAnimation(ShieldGuardClip),ShieldGuardAge,StepDelta,Speed);
        Shield->SampleGuardPresentation(ShieldGuardClip,ShieldGuardAge);
        SyncRuneSwordMirrors();
        return true;
    }
    if(bReturningGuard)
    {
        GuardPoseTime=FMath::Max(0.f,GuardPoseTime-StepDelta*Speed*RuneSwordGuardTuning::RaiseSeconds/RuneSwordGuardTuning::LowerSeconds);
        const float Hold=OffhandShieldAssets::GuardHoldStartSeconds;
        ShieldGuardAge=FMath::Max(0.f,FMath::Min(ShieldGuardAge,Hold)-StepDelta*Speed*Hold/RuneSwordGuardTuning::LowerSeconds);
        Shield->SampleGuardPresentation(ShieldGuardClip,ShieldGuardAge);
        if(ShieldGuardAge<=0.f)
        {
            bReturningGuard=false;GuardPoseTime=0.f;ShieldGuardClip=NAME_None;ShieldGuardAge=0.f;
            Shield->ExitGuardPresentation(.08f);
        }
        SyncRuneSwordMirrors();
        return true;
    }
    return false;
}

// --------------------------------------------------------------------------- Network Intent & Receipts
void UMeleeGuardComponent::SendGuardIntent(bool Raised)
{
    const auto* Pawn=Character.Get();
    if(!Pawn||!Pawn->IsLocallyControlled())return;
    if(Raised){++GuardIntentSerial;if(!GuardIntentSerial)++GuardIntentSerial;}
    if(!Pawn->HasAuthority())ServerSetGuard(ActiveWeaponInstance,Raised,GuardIntentSerial);
}

void UMeleeGuardComponent::ServerSetGuard_Implementation(const FString& Weapon,bool Raised,uint32 IntentSerial)
{
    HandleServerGuardIntent(Weapon,Raised,IntentSerial);
}

void UMeleeGuardComponent::HandleServerGuardIntent(const FString& Weapon,bool Raised,uint32 IntentSerial)
{
    auto* Pawn=Character.Get();
    if(!Pawn||!Pawn->HasAuthority()||Pawn->IsLocallyControlled())return;
    if(!IntentSerial||static_cast<int32>(IntentSerial-ServerGuardIntentSerial)<0)return;
    if(Raised&&IntentSerial==ServerGuardIntentSerial)return;
    if(Weapon!=ActiveWeaponInstance)
    {
        if(Raised)ClientGuardResult(Weapon,3,0.f,GetWorld()->GetTimeSeconds(),IntentSerial);
        return;
    }
    if(Raised&&bGuarding){ServerGuardIntentSerial=IntentSerial;SyncRuneSwordMirrors();return;}
    if(!Raised&&IntentSerial!=ServerGuardIntentSerial)return;
    const double Now=GetWorld()->GetTimeSeconds();
    if(Raised)ServerGuardIntentSerial=IntentSerial;
    auto* Model=ColdSteelAuthority::ForPawn(Pawn);
    if(!Raised)
    {
        NetworkGuardLoweredAt=Now;bNetworkGuardParried=false;ParryChainGraceUntil=-100.;
        bGuardHeld=bGuarding=false;
        if(Model)Model->DelayStaminaRecovery();
        SyncRuneSwordMirrors();
        return;
    }
    const float ReGuardCooldown=(RuneSwordGuardTuning::RaiseSeconds+RuneSwordGuardTuning::LowerSeconds)/GuardRaiseSpeedMultiplier();
    if(Now-NetworkGuardLoweredAt<ReGuardCooldown)
    {bGuardHeld=bGuarding=false;SyncRuneSwordMirrors();ClientGuardResult(Weapon,3,0.f,Now,IntentSerial);return;}
    if(!CanMaintainNetworkGuard()||!Model||Model->Stamina()<=0.f)
    {bGuardHeld=bGuarding=false;SyncRuneSwordMirrors();ClientGuardResult(Weapon,3,0.f,Now,IntentSerial);return;}
    if(!bGuarding)GuardStartedAt=Now;
    NetworkGuardRaisedAt=Now;bNetworkGuardParried=false;ParryChainGraceUntil=-100.;
    bGuardHeld=bGuarding=true;
    Model->DelayStaminaRecovery();
    SyncRuneSwordMirrors();
}

void UMeleeGuardComponent::TickNetworkGuard()
{
    if(GetOwner()&&GetOwner()->HasAuthority()&&bGuarding&&!CanMaintainNetworkGuard())
    {
        const double Now=GetWorld()->GetTimeSeconds();
        NetworkGuardLoweredAt=Now;bNetworkGuardParried=false;ParryChainGraceUntil=-100.;
        bGuardHeld=bGuarding=false;
        SyncRuneSwordMirrors();
        ClientGuardResult(ActiveWeaponInstance,3,0.f,Now,ServerGuardIntentSerial);
    }
}

void UMeleeGuardComponent::ClientGuardResult_Implementation(const FString& Weapon,uint8 Outcome,float StaminaSpent,double ServerAt,uint32 IntentSerial)
{
    auto* Pawn=Character.Get();
    if(!Pawn||!Pawn->IsLocallyControlled()||Pawn->HasAuthority())return;
    ReceiveGuardResult(Weapon,Outcome,StaminaSpent,ServerAt,IntentSerial);
}

void UMeleeGuardComponent::ReceiveGuardResult(const FString& Weapon,uint8 Outcome,float StaminaSpent,double ServerAt,uint32 IntentSerial)
{
    auto* Pawn=Character.Get();
    if(!Pawn)return;
    if(auto* Model=ColdSteelAuthority::ForPawn(Pawn);Model&&StaminaSpent>0.f)
    {
        Model->SpendStamina(FMath::Min(Model->Stamina(),StaminaSpent));
        // P1-6 fix: delay client stamina regen on block to stay aligned with server.
        Model->DelayStaminaRecovery();
    }
    if(Weapon!=ActiveWeaponInstance||IntentSerial!=GuardIntentSerial)return;
    if(Outcome==3){ReleaseGuard();return;}
    // P1-5 fix: replicated guard-break owns break pose; clear held flags silently without
    // polluting GuardReleasedAt or resending ServerSetGuard(false).
    if(Outcome==2)
    {
        bGuarding=bGuardHeld=bGuardReacting=false;
        if(IsPistolShieldGuard())
            Pawn->InterruptAimForGuardBreak();
        SyncRuneSwordMirrors();
        return;
    }
    GuardFeedback(Outcome==1);
    if(Outcome!=1)return;
    const auto* GS=GetWorld()->GetGameState();
    const double Age=FMath::Max(0.,(GS?GS->GetServerWorldTimeSeconds():ServerAt)-ServerAt);
    if(ActiveHost==EMeleeGuardHost::TwoHandedSword&&ActiveModifiers.ClovenSeconds>Age)
        if(auto* Sword=Character->FindComponentByClass<URuneSwordComponent>())
        {
            Sword->ClovenGrantedAt=GetWorld()->GetTimeSeconds()-Age;
            Sword->ClovenReadyUntil=Sword->ClovenGrantedAt+ActiveModifiers.ClovenSeconds;
        }
    if(ActiveModifiers.RiposteSeconds>Age)
        UCombatStatusFormula::GetOrAdd(Pawn)->GrantRiposteGuard(ActiveModifiers.RiposteSeconds-Age,ActiveModifiers.RiposteSpeed,ActiveModifiers.RiposteStamina);
}

// --------------------------------------------------------------------------- Authoritative Damage Resolution
float UMeleeGuardComponent::ResolveGuardDamage(float IncomingDamage,const UDamageType* Type,AController* Instigator,AActor* Causer)
{
    if(IncomingDamage<=0.f||!bGuarding)return IncomingDamage;
    auto* Pawn=Character.Get();
    auto* Profile=ColdSteelAuthority::ForPawn(Pawn);
    EMeleeGuardHost ResolvedHost=EMeleeGuardHost::None;
    FString ResolvedOffhand;
    const auto* Item=ResolveGuardItem(Profile,ResolvedHost,ResolvedOffhand);
    if(!Pawn||!Pawn->HasAuthority()||!CanMaintainNetworkGuard()||!Item||ResolvedHost!=ActiveHost||Item->InstanceId!=ActiveWeaponInstance)
    {
        if(ActiveHost==EMeleeGuardHost::TwoHandedSword&&Pawn)
        {
            if(auto* Sword=Pawn->FindComponentByClass<URuneSwordComponent>())Sword->CancelAction();
            else ClearGuard();
        }
        else ClearGuard();
        return IncomingDamage;
    }
    // P0-2 / Shield Magic Guard: reject unblockable damage types (direct, survival, status/ground DoTs);
    // offhand shields may front-block active magic attacks (still non-parryable), while weapon guards keep rejecting spells.
    if(IsExplicitUnblockableDamage(Type,IsShieldGuard()))return IncomingDamage;

    AActor* Source=Instigator?Instigator->GetPawn():Causer;
    if(Causer&&(!Source||Source==Causer))
    {
        if(auto* SourcePawn=Causer->GetInstigator())Source=SourcePawn;
        else if(auto* SourceOwner=Causer->GetOwner();SourceOwner&&SourceOwner!=Pawn)Source=SourceOwner;
    }

    const FRotator AimRot=Pawn->GetController()?Pawn->GetControlRotation():Pawn->GetBaseAimRotation();
    const FVector Facing=FRotationMatrix(FRotator(0,AimRot.Yaw,0)).GetUnitAxis(EAxis::X);
    const FVector Toward=(IsValid(Source)&&Source!=Pawn)?(Source->GetActorLocation()-Pawn->GetActorLocation()).GetSafeNormal2D():FVector::ZeroVector;
    const bool bHasSourceDir=IsValid(Source)&&Source!=Pawn&&!Toward.IsNearlyZero();
    const float FacingDot=bHasSourceDir?FVector::DotProduct(Facing,Toward):1.f;

    // P2: Front-sector block check (110 deg half-angle) prevents blocking backstabs.
    if(bHasSourceDir&&FacingDot<FMath::Cos(FMath::DegreesToRadians(RuneSwordGuardTuning::BlockHalfAngleDegrees)))
        return IncomingDamage;

    const double Now=GetWorld()->GetTimeSeconds();
    const float Scale=StatScale();
    const bool bIsMeleeAttack=IsGuardMeleeAttack(Type,Causer);
    const bool bCanParry=bIsMeleeAttack&&bHasSourceDir
        &&FacingDot>=FMath::Cos(FMath::DegreesToRadians(RuneSwordGuardTuning::ParryHalfAngleDegrees));
    if(bCanParry)
    {
        // P2: Bounded RTT compensation (<= 0.12 s) for remote clients.
        float RttGrace=0.f;
        if(!Pawn->IsLocallyControlled())
            if(const auto* PS=Pawn->GetPlayerState<APlayerState>())
                RttGrace=FMath::Clamp(PS->GetPingInMilliseconds()*.0005f,0.f,RuneSwordGuardTuning::MaxRttCompensationSeconds);
        double ShieldParry=IsShieldGuard()?ColdSteelShield::ActiveParryWindowMultiplier(Profile):1.;
        if(IsShieldGuard())
            if(const auto* GuardStatus=Pawn->FindComponentByClass<UCombatStatusFormula>())
                ShieldParry*=double(GuardStatus->ShieldSlamBastionParryMultiplier());
        const double ParryWindow=RuneSwordGuardTuning::ParrySeconds*Scale*ActiveModifiers.ParryWindow*ShieldParry+RttGrace;
        const bool bInitialParry=!bNetworkGuardParried&&(Now-GuardStartedAt<=ParryWindow);
        const bool bChainParry=bNetworkGuardParried&&(Now<=ParryChainGraceUntil);
        if(bInitialParry||bChainParry)
        {
            if(bInitialParry)
            {
                bNetworkGuardParried=true;
                ParryChainGraceUntil=Now+RuneSwordGuardTuning::ParryChainGraceSeconds;
                if(auto* Eagle=Pawn->FindComponentByClass<UEagleTalonGuardComponent>())Eagle->Defended(Item->InstanceId,Source,true);
                if(auto* Tang=Pawn->FindComponentByClass<UTangDaoGuardComponent>())Tang->GrantDragon();
                if(auto* PanChi=Pawn->FindComponentByClass<UPanChiGuardComponent>())PanChi->ConfirmGuard(true);
                if(ActiveHost==EMeleeGuardHost::TwoHandedSword)
                    if(auto* Sword=Pawn->FindComponentByClass<URuneSwordComponent>())Sword->GrantClovenCounter();
                if(ActiveModifiers.RiposteSeconds>0)
                    UCombatStatusFormula::GetOrAdd(Pawn)->GrantRiposteGuard(ActiveModifiers.RiposteSeconds,ActiveModifiers.RiposteSpeed,ActiveModifiers.RiposteStamina);
            }
            if(bIsMeleeAttack&&IsValid(Source)&&!Source->ActorHasTag(TEXT("ParryImmune")))
                if(auto* Combat=Source->FindComponentByClass<UMonsterCombatComponent>())
                {
                    const double ShieldParryStun=IsShieldGuard()?ColdSteelShield::ActiveParryStunMultiplier(Profile):1.;
                    const float ParryStunSeconds=static_cast<float>(RuneSwordGuardTuning::ParryStunSeconds*Scale*ShieldParryStun);
                    Combat->ReceiveParry(Pawn,ParryStunSeconds,RuneSwordGuardTuning::ParryKnockbackCM*Scale);
                }
            BroadcastGuardClash(true,Source);
            if(IsShieldGuard()&&Profile)
            {
                if(ColdSteelSkills::IsMasteryTrainingTarget(Pawn,Source))
                    Profile->TrainShieldMastery(8);
                if(auto* FPSPawn=Cast<AFPSGAMECharacter>(Pawn))
                {
                    UOffhandShieldComponent::HandleAuthoritativeShieldGuardEvent(FPSPawn,Profile,true,Source);
                    if(bIsMeleeAttack)
                        ApplyShieldGuardMeleeReflect(FPSPawn,Profile,Source,IncomingDamage);
                }
            }
            if(Pawn->IsLocallyControlled())GuardFeedback(true);
            else ClientGuardResult(ActiveWeaponInstance,1,0.f,Now,ServerGuardIntentSerial);
            SyncRuneSwordMirrors();
            return 0.f;
        }
    }

    double ShieldStamina=IsShieldGuard()?ColdSteelShield::ActiveGuardStaminaMultiplier(Profile):1.;
    if(IsShieldGuard()&&ColdSteelShield::IsRangedIncomingAttack(Type,Causer))
        ShieldStamina*=ColdSteelShield::ActiveGuardRangedStaminaMultiplier(Profile);
    if(IsShieldGuard()&&ColdSteelShield::IsMagicIncomingAttack(Type,Source,Pawn))
        ShieldStamina*=ColdSteelShield::ActiveGuardMagicStaminaMultiplier(Profile);
    if(IsShieldGuard())
        if(const auto* GuardStatus=Pawn->FindComponentByClass<UCombatStatusFormula>())
            ShieldStamina*=double(GuardStatus->ShieldSlamBastionStaminaMultiplier());
    const double BaseStaminaMul=ActiveHost==EMeleeGuardHost::KukriSingle?double(RuneSwordGuardTuning::SingleHandBlockStaminaMultiplier):1.;
    const float BlockCost=static_cast<float>(ColdSteelMelee::BlockStamina(ActiveModifiers,Profile)*BaseStaminaMul*ShieldStamina);
    const float Available=Profile->Stamina();
    const float Spent=FMath::Min(Available,BlockCost);
    const bool Broken=Available<BlockCost;
    Profile->SpendStamina(Spent);
    BroadcastGuardClash(false,Source);

    if(!Broken)
    {
        if(IsShieldGuard()&&Profile)
        {
            if(ColdSteelSkills::IsMasteryTrainingTarget(Pawn,Source))
                Profile->TrainShieldMastery(3);
            if(auto* FPSPawn=Cast<AFPSGAMECharacter>(Pawn))
                UOffhandShieldComponent::HandleAuthoritativeShieldGuardEvent(FPSPawn,Profile,false,Source);
        }
        if(Pawn->IsLocallyControlled())GuardFeedback(false);
        if(auto* Eagle=Pawn->FindComponentByClass<UEagleTalonGuardComponent>())Eagle->Defended(ActiveWeaponInstance,Source,false);
        if(auto* PanChi=Pawn->FindComponentByClass<UPanChiGuardComponent>())PanChi->ConfirmGuard(false);
    }
    else
    {
        bGuarding=bGuardHeld=bNetworkGuardParried=false;
        NetworkGuardLoweredAt=Now;ParryChainGraceUntil=-100.;
        auto* Stun=Pawn->FindComponentByClass<UPlayerGuardBreakComponent>();
        if(!Stun){Stun=NewObject<UPlayerGuardBreakComponent>(Pawn);Pawn->AddInstanceComponent(Stun);Stun->RegisterComponent();}
        // P1-5 fix: UPlayerGuardBreakComponent::Apply owns PresentGuardBreak (once for local owner,
        // and skipped cleanly under control immunity). Do not invoke PresentGuardBreak a second time here.
        Stun->Apply(RuneSwordGuardTuning::BreakStunSeconds*UCombatStatusFormula::DebuffDurationMultiplier(Pawn));
    }
    if(IsShieldGuard()&&Profile&&bIsMeleeAttack)
        if(auto* FPSPawn=Cast<AFPSGAMECharacter>(Pawn))
            ApplyShieldGuardMeleeReflect(FPSPawn,Profile,Source,IncomingDamage);
    if(!Pawn->IsLocallyControlled())ClientGuardResult(ActiveWeaponInstance,Broken?2:0,Spent,Now,ServerGuardIntentSerial);
    SyncRuneSwordMirrors();

    // P2: Guard-breaking hit scales block reduction proportionally by stamina fraction spent (Spent / BlockCost).
    const double ShieldReductionAdd=(IsShieldGuard()&&Profile)?ColdSteelShield::ActiveBlockReductionAdd(Profile):0.;
    const double BaseReduction=FMath::Clamp((1.-RuneSwordGuardTuning::DamageTakenRatio)*Scale*ActiveModifiers.BlockReduction+ShieldReductionAdd,0.,0.95);
    const double BreakScale=(Broken&&BlockCost>UE_SMALL_NUMBER)?FMath::Clamp(double(Spent/BlockCost),0.,1.):1.;
    const double Reduction=FMath::Clamp(BaseReduction*BreakScale,0.,0.95);
    return IncomingDamage*(1.-Reduction);
}
