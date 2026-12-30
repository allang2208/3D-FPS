#include "FPSCombatHealthComponent.h"
#include "MonsterComboContact.h"
#include "DrownedNunLord.h"
#include "PriestessGuardLord.h"
#include "../Movement/HorseRiderComponent.h"
#include "../Movement/StableRidingHorse.h"
#include "../Weapons/EagleTalonGuardComponent.h"
#include "UnknownHumanoid.h"
#include "UnknownSpellCombat.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Weapons/StarMarrowComponent.h"
#include "../Weapons/RuneSwordComponent.h"
#include "../Skills/FPSIceArmorComponent.h"
#include "../Skills/FPSFireMagicComponent.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Weapons/Spellbook/SpellbookComponent.h"
#include "../Weapons/JingangRuneComponent.h"
#include "../Weapons/AKMGunShieldComponent.h"
#include "../Weapons/QBZ191HeatComponent.h"
#include "../Weapons/A762AmethystComponent.h"
#include "../Weapons/M16DawnVerdictComponent.h"
#include "../Weapons/M16AstralOrreryComponent.h"
#include "../Weapons/AKMFireLanceRotorComponent.h"
#include "../Weapons/AKMFireLanceKineticComponent.h"
#include "../Survival/FPSSurvivalComponent.h"
#include "Net/UnrealNetwork.h"
#include "../Combat/CoreCombatFormula.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Characters/FPSPlayerDeathMotion.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "HandBrainMonster.h"
#include "M10HowlDamage.h"
#include "LoadbearerPulseDamage.h"
#include "RootCrownMineDamage.h"
#include "MantisM27AttackDamage.h"
#include "M09ResonanceDamage.h"
#include "PoisonMaggotMonster.h"
#include "PoisonMaggotProjectile.h"
#include "../Skills/CorrosivePusDamage.h"
#include "../Skills/LightningDamage.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Dungeons/MineCavernDungeonGenerator.h"
#include "../Dungeons/DungeonRoomSubsystem.h"
#include "EngineUtils.h"
#include "../WorldGeneration/NewPlayerTutorialSubsystem.h"
#include "Engine/GameInstance.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/GameStateBase.h"
#include "Camera/PlayerCameraManager.h"
#include "TimerManager.h"
#include "../Movement/EntityBodyContact.h"
#include "../Movement/FPSCharacterMovementComponent.h"
#include "../Movement/FPSFurnitureRestComponent.h"
#include "../Movement/PlayerKnockdownComponent.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Skills/FPSAbsoluteZeroComponent.h"
#include "BoundCongregateCaptureComponent.h"
#include "FleshHandMonster.h"
#include "MonsterCombatComponent.h"
#include "SymbioticHeartGrabComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "HAL/IConsoleManager.h"

namespace UnifiedFallbackKnockbackTuning
{
    static TAutoConsoleVariable<int32> CVarUnifiedFallbackKnockback(
        TEXT("fps.Combat.UnifiedFallbackKnockback"), 1,
        TEXT("Apply unified light knockback to attacks lacking existing knockback/knockdown (0=Off, 1=On)."),
        ECVF_Default);

    constexpr float PushDurationSec   = 0.16f;
    constexpr float AntiSpamCooldown  = 0.18f;
    constexpr float MeleeBaseDistCm   = 54.f;
    constexpr float MeleeRatioScaleCm = 56.f;
    constexpr float MeleeMaxDistCm    = 86.f;
    constexpr float RangedBaseDistCm  = 36.f;
    constexpr float RangedRatioScale  = 38.f;
    constexpr float RangedMaxDistCm   = 58.f;
}

UFPSCombatHealthComponent::UFPSCombatHealthComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
}

bool UFPSCombatHealthComponent::IsDialogueInvulnerable() const
{
    if (DialogueInvulnUntil <= 0.0) return false;
    const UWorld* World = GetWorld();
    if (!World) return false;
    const AGameStateBase* GS = World->GetGameState();
    const double Now = GS ? GS->GetServerWorldTimeSeconds() : World->GetTimeSeconds();
    return Now < DialogueInvulnUntil;
}

void UFPSCombatHealthComponent::SetDialogueInvulnerable(float SafetyTimeoutSeconds)
{
    AActor* Owner = GetOwner();
    UWorld* World = GetWorld();
    if (!Owner || !Owner->HasAuthority() || !World) return;
    const AGameStateBase* GS = World->GetGameState();
    const double Now = GS ? GS->GetServerWorldTimeSeconds() : World->GetTimeSeconds();
    const double TargetUntil = Now + FMath::Clamp(static_cast<double>(SafetyTimeoutSeconds), 5.0, 90.0);
    DialogueInvulnUntil = FMath::Max(DialogueInvulnUntil, TargetUntil);
    // Cleanse lingering poison & transient DoTs so Witch venom cannot kill during or right after forced dialogue.
    if (auto* Poison = Owner->FindComponentByClass<UMaggotPoisonComponent>()) Poison->ClearPoison();
    if (auto* Status = Owner->FindComponentByClass<UCombatStatusFormula>()) Status->PurgeTransient();
    Owner->ForceNetUpdate();
}

void UFPSCombatHealthComponent::ClearDialogueInvulnerable()
{
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority()) return;
    if (DialogueInvulnUntil > 0.0)
    {
        DialogueInvulnUntil = -1.0;
        Owner->ForceNetUpdate();
    }
}

bool UFPSCombatHealthComponent::IsInvulnerable() const
{
    if (IsDialogueInvulnerable()) return true;
    const auto* Character=Cast<ACharacter>(GetOwner());
    if (UDevelopmentTuningSubsystem::IsPlayerOptionEnabled(Character, EDevelopmentTuningOption::Invincible)) return true;
    const auto* Move=Character?Cast<UFPSCharacterMovementComponent>(Character->GetCharacterMovement()):nullptr;
    return Move && Move->IsDodging();
}

void UFPSCombatHealthComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UFPSCombatHealthComponent, Health);
    DOREPLIFETIME(UFPSCombatHealthComponent, MaxHealth);
    DOREPLIFETIME(UFPSCombatHealthComponent, DeathStartedAt);
    DOREPLIFETIME(UFPSCombatHealthComponent, bDeathFromCrouch);
    DOREPLIFETIME(UFPSCombatHealthComponent, DialogueInvulnUntil);
}
void UFPSCombatHealthComponent::OnRep_Health()
{
    UE_LOG(LogTemp, Verbose, TEXT("MPTEST Health replicated: %s -> %.1f (dead=%d)"), *GetNameSafe(GetOwner()), Health, IsDead() ? 1 : 0);
    // 联机：服务端判死的本地 pawn 停止本地移动预测——否则死亡窗口内客户端继续走动，
    // 与服务端副本位置硬发散，直到 Respawn 换 pawn 才收束。重生销毁本 pawn，无需恢复。
    if(IsDead())ApplyPlayerDeath();
}
void UFPSCombatHealthComponent::ApplyPlayerDeath()
{
    auto* Character=Cast<ACharacter>(GetOwner());
    if(!Character||bDeathApplied)return;
    bDeathApplied=true;
    PendingUnifiedPush.bPending=false;
    UnifiedPushDistance=0.f;
    if(UEntityContactSubsystem* ContactSub=GetWorld()?GetWorld()->GetSubsystem<UEntityContactSubsystem>():nullptr)
        ContactSub->UnregisterEntity(Character);
    if(auto* Eagle=Character->FindComponentByClass<UEagleTalonGuardComponent>())Eagle->ClearCharge();
    if(auto* Sword=Character->FindComponentByClass<URuneSwordComponent>())Sword->ClearRingChainProgress();
    if(auto* GunShield=Character->FindComponentByClass<UAKMGunShieldComponent>())GunShield->HandleOwnerDeath();
    if(auto* Amethyst=Character->FindComponentByClass<UA762AmethystComponent>())Amethyst->HandleOwnerDeath();
    if(auto* Dawn=Character->FindComponentByClass<UM16DawnVerdictComponent>())Dawn->HandleOwnerDeath();
    if(auto* Astral=Character->FindComponentByClass<UM16AstralOrreryComponent>())Astral->HandleOwnerDeath();
    if(auto* FLRotor=Character->FindComponentByClass<UAKMFireLanceRotorComponent>())FLRotor->HandleOwnerDeath();
    if(auto* FLKinetic=Character->FindComponentByClass<UAKMFireLanceKineticComponent>())FLKinetic->HandleOwnerDeath();
    if(auto* SpiralHeat=Character->FindComponentByClass<UQBZ191HeatComponent>())SpiralHeat->HandleOwnerDeath();
    // Use the existing priority cancellation path without reapplying a profile
    // snapshot: a stale health snapshot must not revive a confirmed death.
    if(auto* FPS=Cast<AFPSGAMECharacter>(Character))FPS->InterruptActionsForPriority(true);
    if(auto* PC=Cast<APlayerController>(Character->GetController()))Character->DisableInput(PC);
    if(auto* Move=Character->GetCharacterMovement())
    {Move->StopMovementImmediately();Move->DisableMovement();}
    // CameraManager still calls CalcCamera. The body component/mesh tick
    // independently, so the death pose and camera continue after gameplay stops.
    Character->SetActorTickEnabled(false);
}
void UFPSCombatHealthComponent::BeginPlay()
{
    Super::BeginPlay();
    SetIsReplicated(true); // M3: 血量/上限走服务器权威复制（拥有者 actor 本身可复制）
    // Initial replication can precede BeginPlay on a newly opened actor channel.
    // Preserve the server's wounded/dead health on late observers.
    if(GetOwner()->HasAuthority())Health = MaxHealth;
    GetOwner()->OnTakeAnyDamage.AddDynamic(this, &UFPSCombatHealthComponent::OnDamage);
    // 联机权威端才录制位姿历史——rewind 命中校验的唯一消费者是服务端。
    if (GetOwner() && GetOwner()->HasAuthority() && GetWorld() && GetWorld()->GetNetMode() != NM_Standalone)
    {
        bRecordLagPoses = true;
        LagPoseAccum = 0.f;
        SetComponentTickInterval(LagPoseInterval);
        SetComponentTickEnabled(true);
        RecordLagPose();
    }
}

void UFPSCombatHealthComponent::TickComponent(float DeltaTime, ELevelTick TickType,
    FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    if (UnifiedPushDistance > 0.f)
    {
        TickUnifiedKnockback(DeltaTime);
    }
    if (bRecordLagPoses && GetOwner() && GetOwner()->HasAuthority())
    {
        if (UnifiedPushDistance > 0.f)
        {
            LagPoseAccum += DeltaTime;
            if (LagPoseAccum >= LagPoseInterval)
            {
                LagPoseAccum = 0.f;
                RecordLagPose();
            }
        }
        else
        {
            RecordLagPose();
        }
    }
}

void UFPSCombatHealthComponent::RecordLagPose()
{
    AActor* Owner = GetOwner();
    UWorld* World = GetWorld();
    if (!Owner || !World) return;
    FFPSLagPose Pose;
    Pose.Time = World->GetTimeSeconds();
    FVector Top = Owner->GetActorLocation();
    if (const UCapsuleComponent* Capsule = Owner->FindComponentByClass<UCapsuleComponent>())
    {
        Pose.Center = Capsule->GetComponentLocation();
        Top = Pose.Center + FVector(0.f, 0.f, Capsule->GetScaledCapsuleHalfHeight());
    }
    else Pose.Center = Top;
    // 骨骼网格有 head 槽位时取更准的爆头参考点（怪物通用；玩家胶囊顶也够）。
    if (const USkeletalMeshComponent* Mesh = Owner->FindComponentByClass<USkeletalMeshComponent>())
        if (Mesh->DoesSocketExist(TEXT("head"))) Top = Mesh->GetSocketLocation(TEXT("head"));
    Pose.Top = Top;
    if (LagPoses.Num() >= MaxLagPoseEntries) LagPoses.RemoveAt(0, 1, EAllowShrinking::No);
    LagPoses.Add(Pose);
}

bool UFPSCombatHealthComponent::GetLagPose(double ServerTime, FVector& OutCenter, FVector& OutTop) const
{
    if (LagPoses.IsEmpty()) return false;
    if (ServerTime <= LagPoses[0].Time)
    {
        OutCenter = LagPoses[0].Center; OutTop = LagPoses[0].Top; return true;
    }
    if (ServerTime >= LagPoses.Last().Time)
    {
        OutCenter = LagPoses.Last().Center; OutTop = LagPoses.Last().Top; return true;
    }
    for (int32 i = 1; i < LagPoses.Num(); ++i)
    {
        if (LagPoses[i].Time >= ServerTime)
        {
            const FFPSLagPose& A = LagPoses[i - 1];
            const FFPSLagPose& B = LagPoses[i];
            const float T = static_cast<float>((ServerTime - A.Time) / FMath::Max(UE_DOUBLE_SMALL_NUMBER, B.Time - A.Time));
            OutCenter = FMath::Lerp(A.Center, B.Center, T);
            OutTop = FMath::Lerp(A.Top, B.Top, T);
            return true;
        }
    }
    return false;
}

float UFPSCombatHealthComponent::DamageAfterArmor(float Damage,const UDamageType* Type,AActor* Attacker) const
{
    const auto* AttackerStatus=UCombatStatusFormula::ForDamageSource(Attacker);
    const bool Charged=Attacker!=GetOwner()&&UStarMarrowComponent::ChargesDamage(Attacker);
    if(Type&&Type->IsA<UCombatDirectDamage>()&&!Charged)return Damage*(AttackerStatus?AttackerStatus->WeaknessDamageMultiplier():1.f);
    const bool bMagic=CombatFormulaRuntime::IsMagic(Type)||Charged;
    if(Charged)Damage*=UStarMarrowComponent::DamageMultiplier;
    const auto* Status=GetOwner()->FindComponentByClass<UCombatStatusFormula>();
    // An unbound guest must never borrow the host's armor or tribute effects.
    auto* Model=ColdSteelAuthority::ForPawn(Cast<APawn>(GetOwner()));
    const auto* Unknown=Cast<AUnknownHumanoid>(Attacker);
    const auto* Snapshot=Unknown?UnknownSpell::ActiveWeapon:nullptr;
    float WeaponMagic=0.f;
    if(Model && Unknown && !bMagic && Type && (Type->IsA<UEnemyMeleeDamage>() || Type->IsA<UEnemyRangedDamage>()))
    {
        const float MagicShare=Damage*(Snapshot?Snapshot->MagicFraction:Unknown->WeaponMagicFraction());
        Damage-=MagicShare;
        WeaponMagic=CoreCombatFormula::Defense(MagicShare,Model->Derived(TEXT("mdef")),true,Snapshot?Snapshot->MagicPenetration:Unknown->Penetration(true),Status?Status->MagicShred():0);
        if(Status)WeaponMagic=FMath::FloorToFloat(FMath::FloorToFloat(WeaponMagic*Status->MagicVulnerabilityMultiplier())*Status->PetrifiedMagicMultiplier());
    }
    if(Model&&!(Type&&Type->IsA<UMaggotPoisonDamage>())) // 旧口径：蛆毒直接结算，不过防御
        Damage=CoreCombatFormula::Defense(Damage,Model->Derived(bMagic?TEXT("mdef"):TEXT("def")),bMagic,Snapshot?(bMagic?Snapshot->MagicPenetration:Snapshot->PhysicalPenetration):Unknown?(bMagic&&CombatFormulaRuntime::ActiveMagicHit?CombatFormulaRuntime::ActiveMagicHit->Penetration:Unknown->Penetration(bMagic)):0,Status?Status->MagicShred():0,Status?Status->CorrosionMultiplier():1);
    // 旧链顺序：魔法易伤→石化→感电→无人机易伤→献祭怪物攻击削弱→冻结→来源减伤→标记→圣佑→金刚石上限。
    if(bMagic&&Status)Damage=FMath::FloorToFloat(Damage*Status->MagicVulnerabilityMultiplier());
    if(CombatFormulaRuntime::IsFire(Type)&&Status)Damage=FMath::FloorToFloat(Damage*Status->FireVulnerabilityMultiplier());
    if(bMagic&&Status)Damage=FMath::FloorToFloat(Damage*Status->PetrifiedMagicMultiplier());
    if(Type&&Type->IsA<ULightningDamage>()&&Status)Damage=FMath::FloorToFloat(Damage*Status->ElectricMultiplier());
    if(WeaponMagic>0.f && Status && Status->FrozenRemaining()>0)
    {
        Damage=FMath::FloorToFloat(Damage*1.5f);
    }
    Damage+=WeaponMagic;
    if(Status)Damage=FMath::FloorToFloat(Damage*Status->DroneDamageMultiplier(Attacker));
    if(Model)if(const auto* AttackerPawn=Cast<APawn>(Attacker);Attacker&&(!AttackerPawn||!AttackerPawn->IsPlayerControlled()))
        Damage=FMath::FloorToFloat(Damage*Model->TributeEffect(TEXT("monsterAtkDownPercent"))); // 旧口径：仅敌方来源攻击触发削弱
    if(WeaponMagic<=0.f&&!bMagic&&Status&&Status->FrozenRemaining()>0)Damage=FMath::FloorToFloat(Damage*1.5f);
    if(AttackerStatus)Damage=FMath::FloorToFloat(Damage*AttackerStatus->OutgoingDamageMultiplier());
    if(Status)Damage=FMath::FloorToFloat(Damage*Status->MarkedMultiplier());
    if(Status)Damage=FMath::FloorToFloat(Damage*Status->FinalMultiplier());
    if(Model)if(const double CapRatio=Model->TributeSpecial(TEXT("surviveCapPercent"));CapRatio>0)
        Damage=FMath::Min(Damage,FMath::Max(1.f,FMath::FloorToFloat(MaxHealth*float(CapRatio)/100.f))); // 金刚石：单次承伤封顶
    return Damage;
}

void UFPSCombatHealthComponent::OnDamage(AActor* Actor, float Damage, const UDamageType* Type, AController* Instigator, AActor* Causer)
{
    if (!Actor->HasAuthority() || IsDead() || Damage <= 0.f) return;
    // Forced dialogue / rescue scene protection blocks ALL damage types (including Witch poison & direct/true damage)
    // and is strictly time-bounded on the server so it can never get stuck on.
    if (IsDialogueInvulnerable())
    {
        if (AcceptedDamageReceipt) *AcceptedDamageReceipt = 0.f;
        return;
    }
    const bool bSurvivalLoss=Type&&Type->IsA<UFPSSurvivalDamage>();
    auto* Model=ColdSteelAuthority::ForPawn(Cast<APawn>(Actor));
    // 月影庇护：参战（首次受击）触发短暂无敌，窗口内全部承伤无效（旧 moonstone special）。
    if(Model&&!bSurvivalLoss)
    {
        if(Model->IsMoonshadowActive())return;
        const double A=Model->TryActivateMoonshadow();
        if(A>0&&Model->IsMoonshadowActive())
        {
            UE_LOG(LogTemp, Display, TEXT("MOONSHADOW_INVULN until=%.2f"), A);
            return;
        }
    }
    if(bSurvivalLoss?UDevelopmentTuningSubsystem::IsPlayerOptionEnabled(Cast<APawn>(Actor),EDevelopmentTuningOption::Invincible):
        IsInvulnerable() && (!(Type&&Type->IsA<UCombatDirectDamage>())||UDevelopmentTuningSubsystem::IsPlayerOptionEnabled(Cast<APawn>(Actor),EDevelopmentTuningOption::Invincible)))return;
    AActor* Attacker=Causer?Causer:(Instigator?Instigator->GetPawn():nullptr);
    if(!Actor->IsA<AFPSGAMECharacter>())Damage=DamageAfterArmor(Damage,Type,Attacker);
    if(!bSurvivalLoss&&Damage>0.f)
        if(auto* Status=Actor->FindComponentByClass<UCombatStatusFormula>())
        {
            Damage=Status->AbsorbHolyAegis(Damage);
            if(Damage>0.f)Damage=Status->AbsorbShieldSlamAegis(Damage);
            if(Damage<=0.f){if(AcceptedDamageReceipt)*AcceptedDamageReceipt=0.f;return;}
        }
    if(!bSurvivalLoss&&Damage>0.f)
        if(auto* Ice=Actor->FindComponentByClass<UFPSIceArmorComponent>())
        {
            Damage=Ice->AbsorbFrostShield(Damage,Instigator&&Instigator->GetPawn()?Instigator->GetPawn():Attacker,Type);
            if(Damage<=0.f){if(AcceptedDamageReceipt)*AcceptedDamageReceipt=0.f;return;}
        }
    // Active New Player Tutorial protection: keep real hit feedback & HP drop, but never let a newcomer die mid-onboarding.
    float MinTutorialHealth = 0.f;
    if (Actor->IsA<AFPSGAMECharacter>() && UNewPlayerTutorialSubsystem::IsTutorialActive(GetWorld()))
    {
        MinTutorialHealth = FMath::Max(1.f, FMath::CeilToFloat(MaxHealth * 0.15f));
    }
    const float ClampedHealth = FMath::Max(MinTutorialHealth, Health - Damage);
    const float AcceptedDamage = FMath::Max(0.f, Health - ClampedHealth);
    if (AcceptedDamageReceipt) *AcceptedDamageReceipt = AcceptedDamage;
    Health = ClampedHealth;
    #if WITH_EDITOR
        if (IsRunningCommandlet() && FParse::Param(FCommandLine::Get(), TEXT("LiveMelee")) && Actor->IsA<AFPSGAMECharacter>())
        {
            UE_LOG(LogTemp, Display, TEXT("LIVE_DAMAGE source=%s kind=%s accepted=%.2f"),
                *GetNameSafe(Attacker), *GetNameSafe(Type), AcceptedDamage);
        }
    #endif
    if(!bSurvivalLoss && AcceptedDamage>0.f)
        if(auto* Mount=UHorseRiderComponent::MountOf(Actor))Mount->ShareRiderHealthLoss(AcceptedDamage);
    if(!bSurvivalLoss)if(auto* Ice=Actor->FindComponentByClass<UFPSIceArmorComponent>())
        Ice->ObserveAcceptedDamage(Instigator&&Instigator->GetPawn()?Instigator->GetPawn():Attacker,Type,AcceptedDamage);
    if(!bSurvivalLoss)if(auto* Fire=Actor->FindComponentByClass<UFPSFireMagicComponent>())
        Fire->ObserveArmorAcceptedDamage(Instigator&&Instigator->GetPawn()?Instigator->GetPawn():Attacker,Type,AcceptedDamage);
    // Only accepted damage interrupts focus; dodge, guard and immunity have
    // already rejected their hits. Hunger/dehydration are not weapon impacts.
    if(!bSurvivalLoss)if(auto* Book=Actor->FindComponentByClass<USpellbookComponent>())Book->InterruptFocusFromDamage();
    if(auto* Rune=Actor->FindComponentByClass<UJingangRuneComponent>())Rune->ObserveHealth();
    if(!IsDead()&&!bSurvivalLoss&&!(Type&&Type->IsA<UMaggotPoisonDamage>()))
        if(auto* Body=Actor->FindComponentByClass<UFPSPlayerBodyComponent>())
            Body->RecordAcceptedHit(Instigator&&Instigator->GetPawn()?Instigator->GetPawn():Attacker,Damage,MaxHealth);
    if (!IsDead() && !bSurvivalLoss && AcceptedDamage > 0.f)
    {
        AActor* PushSource = (Instigator && Instigator->GetPawn()) ? static_cast<AActor*>(Instigator->GetPawn()) : Attacker;
        QueueUnifiedFallbackKnockback(PushSource, AcceptedDamage, Type);
    }
    // One roll per accepted M27 blade/landing hit. DoT ticks use a different
    // damage type, so they cannot proc themselves or refresh the cripple.
    if(Type&&Type->IsA<UMantisM27MeleeDamage>()&&Damage>0.f&&!IsDead())
        if(const auto* Pawn=Cast<APawn>(Actor);Pawn&&Pawn->IsPlayerControlled())
            if(auto* Status=UCombatStatusFormula::GetOrAdd(Actor);Status&&!Status->IsImmune())
            {
                const bool bPounce=Type->IsA<UMantisM27PounceDamage>();
                const bool bBleeding=FMath::FRand()<UMantisM27MeleeDamage::BleedChance;
                if(bPounce)Status->AddCripple(UMantisM27PounceDamage::CrippleSeconds);
                if(bBleeding)Status->AddBleeding(Attacker,1);
                if(!Pawn->IsLocallyControlled()&&(bPounce||bBleeding))
                    ClientApplyM27HitStatus(Attacker,bPounce,bBleeding,GetWorld()->GetTimeSeconds());
            }
    if(Type&&Type->IsA<URootCrownMineDamage>()&&!IsDead())
    {
        // This accepted-damage path excludes dodge, invulnerability and lethal hits.
        // The player's existing status replica carries the deadline, slow strength
        // and the cripple HUD label; no RPC on the short-lived mine is needed.
        if(auto* Status=UCombatStatusFormula::GetOrAdd(Actor))Status->AddCripple(URootCrownMineDamage::CrippleSeconds);
    }
    if(Type&&Type->IsA<ULoadbearerPulseDamage>())
    {
        if(AcceptedDamage>0.f)
            if(auto* Survival=Actor->FindComponentByClass<UFPSSurvivalComponent>())
                Survival->ApplySanityDamage(ULoadbearerPulseDamage::SanityLoss);
    }
    else if(Type&&Type->IsA<UM10HowlDamage>())
    {
        // Exactly five SAN per accepted pulse; replaces the attacker's generic
        // SAN loss, and cannot fire on a dodged/immune hit rejected above.
        if(auto* Survival=Actor->FindComponentByClass<UFPSSurvivalComponent>())Survival->ApplySanityDamage(UM10HowlDamage::SanityLoss);
        if(!IsDead())if(auto* Status=UCombatStatusFormula::GetOrAdd(Actor);Status&&!Status->IsImmune())
        {
            Status->AddCripple(UM10HowlDamage::CrippleSeconds);
            if(const auto* Pawn=Cast<APawn>(Actor);Pawn&&Pawn->IsPlayerControlled()&&!Pawn->IsLocallyControlled())
                ClientApplyM10HowlCripple(GetWorld()->GetTimeSeconds()+UM10HowlDamage::CrippleSeconds);
        }
    }
    else if(Type&&Type->IsA<UM09ResonanceDamage>())
    {
        // A fixed two SAN replaces generic monster SAN loss for this accepted hit.
        // Dodge, invulnerability and rejected damage have already returned above.
        if(auto* Survival=Actor->FindComponentByClass<UFPSSurvivalComponent>())Survival->ApplySanityDamage(UM09ResonanceDamage::SanityLoss);
        if(!IsDead())if(auto* Status=UCombatStatusFormula::GetOrAdd(Actor))Status->AddSlow(.45f,.15f);
    }
    else if(!bSurvivalLoss)if(auto* Survival=Actor->FindComponentByClass<UFPSSurvivalComponent>())Survival->ApplySanityAttack(Attacker);
    UE_LOG(LogTemp, Display, TEXT("PLAYER_DAMAGE amount=%.1f health=%.1f"), Damage, Health);
    ACharacter* Character = Cast<ACharacter>(Actor);
    APlayerController* PC = Character ? Cast<APlayerController>(Character->GetController()) : nullptr;
    if (IsDead() && Character && PC)
    {
        // 蟠桃续命：一次生命机会，原地以复活比例站起并清算中毒/控制（旧 _reviveInPlace），不走重生换 pawn。
        double ReviveRatio=0;
        if(Model&&Model->ConsumePeachRevive(ReviveRatio))
        {
            Health=FMath::Max(1.f,FMath::FloorToFloat(MaxHealth*(ReviveRatio>0?ReviveRatio:.3f)));
            if(auto* Survival=Actor->FindComponentByClass<UFPSSurvivalComponent>())
            {
                auto State=Survival->GetState();
                State.Hunger=State.Hydration=State.Sanity=60.f;
                Survival->RestoreState(State);
            }
            if(auto* Poison=Actor->FindComponentByClass<UMaggotPoisonComponent>())Poison->ClearPoison();
            if(auto* S=Actor->FindComponentByClass<UCombatStatusFormula>())S->PurgeTransient();
            UE_LOG(LogTemp, Display, TEXT("PEACH_REVIVE hp=%.0f ratio=%.2f"), Health, ReviveRatio);
            Actor->ForceNetUpdate();ClientDamageFeedback(Health);ClientPeachRevive();
            if(Model&&Model->RuntimePawn()==Actor)Model->SyncRuntime();
            return;
        }
        const auto* GS=GetWorld()->GetGameState();
        DeathStartedAt=GS?GS->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds();
        bDeathFromCrouch=Character->bIsCrouched;
        if(const auto* FPS=Cast<AFPSGAMECharacter>(Character))bDeathFromCrouch|=FPS->IsSliding();
        ApplyPlayerDeath();
        Actor->ForceNetUpdate();
        GetWorld()->GetTimerManager().SetTimer(RespawnTimer, this, &UFPSCombatHealthComponent::Respawn, FPSPlayerDeathMotion::RespawnSeconds, false);
    }
    // Logout may destroy the pawn before PlayerState's next runtime sampling.
    // Keep the authority profile's final vitals current at the accepted hit.
    if(Model&&Model->RuntimePawn()==Actor)Model->SyncRuntime();
    if(PC)ClientDamageFeedback(Health);
    if(IsDead())ColdSteelSkills::NotifyKillByOwner(GetWorld()->GetGameInstance(),Instigator,Actor);
}

void UFPSCombatHealthComponent::ApplySurvivalDamage(float Amount)
{
    if(GetOwner()&&FMath::IsFinite(Amount)&&Amount>0.f)
        OnDamage(GetOwner(),Amount,GetDefault<UFPSSurvivalDamage>(),nullptr,nullptr);
}

float UFPSCombatHealthComponent::ApplyTrueDamage(float Amount, AActor* Source)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||IsDead()||!FMath::IsFinite(Amount)||Amount<=0.f)return 0.f;
    float Accepted=0.f;
    float* PreviousReceipt=AcceptedDamageReceipt;
    AcceptedDamageReceipt=&Accepted;
    // UFPSSurvivalDamage bypasses armor, Holy/Shield/Frost aegis, and Moonshadow invulnerability
    // while preserving Invincible dev option, Peach Revive, death/respawn, HUD sync, and red hit flash.
    OnDamage(GetOwner(),Amount,GetDefault<UFPSSurvivalDamage>(),nullptr,Source);
    AcceptedDamageReceipt=PreviousReceipt;
    if(Accepted>0.f && !IsDead())
    {
        if(auto* Body=GetOwner()->FindComponentByClass<UFPSPlayerBodyComponent>())
            Body->RecordAcceptedHit(Source,Accepted,MaxHealth);
    }
    return Accepted;
}

void UFPSCombatHealthComponent::KillFromAbyssFall(AActor* Source)
{
    AActor* Actor = GetOwner();
    if (!Actor || !Actor->HasAuthority() || IsDead()) return;
    Health = 0.f;
    ACharacter* Character = Cast<ACharacter>(Actor);
    APlayerController* PC = Character ? Cast<APlayerController>(Character->GetController()) : nullptr;
    if (Character && PC)
    {
        const auto* GS = GetWorld()->GetGameState();
        DeathStartedAt = GS ? GS->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
        bDeathFromCrouch = Character->bIsCrouched;
        if (const auto* FPS = Cast<AFPSGAMECharacter>(Character)) bDeathFromCrouch |= FPS->IsSliding();
        ApplyPlayerDeath();
        Actor->ForceNetUpdate();
        ClientAbyssDeathFeedback();
        GetWorld()->GetTimerManager().SetTimer(RespawnTimer, this, &UFPSCombatHealthComponent::Respawn, FPSPlayerDeathMotion::RespawnSeconds, false);
    }
    if (auto* Model = ColdSteelAuthority::ForPawn(Cast<APawn>(Actor)); Model && Model->RuntimePawn() == Actor)
    {
        Model->SyncRuntime();
    }
    UE_LOG(LogTemp, Display, TEXT("PLAYER_ABYSS_KILL owner=%s source=%s"), *Actor->GetName(), Source ? *Source->GetName() : TEXT("None"));
}

void UFPSCombatHealthComponent::ClientApplyM10HowlCripple_Implementation(double ServerExpiresAt)
{
    if(!GetOwner()||GetOwner()->HasAuthority()||IsDead())return;
    const auto* GS=GetWorld()->GetGameState();
    const float Remaining=GS?FMath::Clamp(float(ServerExpiresAt-GS->GetServerWorldTimeSeconds()),0.f,UM10HowlDamage::CrippleSeconds):UM10HowlDamage::CrippleSeconds;
    if(Remaining>0.f)UCombatStatusFormula::GetOrAdd(GetOwner())->AddCripple(Remaining);
}

void UFPSCombatHealthComponent::ClientApplyM27HitStatus_Implementation(AActor* Source, bool bPounce, bool bBleeding, double ServerHitAt)
{
    if(!GetOwner()||GetOwner()->HasAuthority()||IsDead())return;
    auto* Status=UCombatStatusFormula::GetOrAdd(GetOwner());
    const auto* GS=GetWorld()->GetGameState();
    const float Age=GS?FMath::Max(0.f,float(GS->GetServerWorldTimeSeconds()-ServerHitAt)):0.f;
    if(bPounce)Status->AddCripple(FMath::Max(0.f,UMantisM27PounceDamage::CrippleSeconds-Age));
    // The server owns the chance roll and damage; the owning client mirrors
    // the existing status clock/HUD, without a second random roll.
    if(bBleeding)Status->AddBleeding(Source,1);
}

void UFPSCombatHealthComponent::QueueUnifiedFallbackKnockback(AActor* Attacker, float AcceptedDamage, const UDamageType* Type)
{
    const auto* Nun=IsValid(Attacker)?Cast<ADrownedNunLord>(Attacker):nullptr;
    const auto* Guard=IsValid(Attacker) && Type && Type->IsA<UEnemyMeleeDamage>() ? Cast<APriestessGuardLord>(Attacker) : nullptr;
    const float SpecifiedDistance=Nun ? Nun->CurrentAttackPush() : Guard ? Guard->CurrentAttackPush() : 0.f;
    if (SpecifiedDistance<=0.f && UnifiedFallbackKnockbackTuning::CVarUnifiedFallbackKnockback.GetValueOnAnyThread() <= 0) return;
    ACharacter* OwnerChar = Cast<ACharacter>(GetOwner());
    UWorld* World = GetWorld();
    if (!OwnerChar || !OwnerChar->HasAuthority() || !World || IsDead() || AcceptedDamage <= 0.f) return;
    if (!IsValid(Attacker) || Attacker == OwnerChar) return;

    // Strictly exclude DoT / ground hazards / survival / poison ticks (never knock players around on passive ticks!).
    if (Type)
    {
        // A seal holds its victim in place. The hand sweep supplies a separate,
        // tangential impact source, including client prediction and wall clipping.
        if (Type->IsA<UMonsterComboContact>()) return;
        if (Type->IsA<UHandBrainSealDamage>() || Type->IsA<UHandBrainSweepDamage>()) return;
        if (Type->IsA<UFPSSurvivalDamage>()
            || Type->IsA<UMaggotPoisonDamage>()
            || Type->IsA<UStatusMagicDamage>()
            || Type->IsA<UCombatDirectDamage>()
            || Type->IsA<UCorrosivePusDamage>())
        {
            return;
        }
    }
    const bool bIsMelee  = Type && Type->IsA<UEnemyMeleeDamage>();
    const bool bIsRanged = Type && (Type->IsA<UEnemyRangedDamage>() || Type->IsA<ULightningDamage>());
    const bool bHostileActor = Attacker->FindComponentByClass<UMonsterCombatComponent>() != nullptr || Attacker->IsA<APawn>();
    if (!bIsMelee && !bIsRanged && !bHostileActor) return;

    FVector Away = (OwnerChar->GetActorLocation() - Attacker->GetActorLocation()).GetSafeNormal2D();
    if (Away.IsNearlyZero()) Away = -OwnerChar->GetActorForwardVector().GetSafeNormal2D();
    if (Away.IsNearlyZero()) Away = FVector::ForwardVector;

    const float Ratio = FMath::Clamp(AcceptedDamage / FMath::Max(1.f, MaxHealth), 0.f, 1.f);
    const float DistCm = SpecifiedDistance>0.f ? SpecifiedDistance : bIsMelee
        ? FMath::Clamp(UnifiedFallbackKnockbackTuning::MeleeBaseDistCm + Ratio * UnifiedFallbackKnockbackTuning::MeleeRatioScaleCm,
            UnifiedFallbackKnockbackTuning::MeleeBaseDistCm, UnifiedFallbackKnockbackTuning::MeleeMaxDistCm)
        : FMath::Clamp(UnifiedFallbackKnockbackTuning::RangedBaseDistCm + Ratio * UnifiedFallbackKnockbackTuning::RangedRatioScale,
            UnifiedFallbackKnockbackTuning::RangedBaseDistCm, UnifiedFallbackKnockbackTuning::RangedMaxDistCm);

    if (!PendingUnifiedPush.bPending)
    {
        const auto* Body = OwnerChar->FindComponentByClass<UFPSPlayerBodyComponent>();
        const auto* Move = OwnerChar->GetCharacterMovement();
        PendingUnifiedPush.bPending = true;
        PendingUnifiedPush.Direction = Away;
        PendingUnifiedPush.DistanceCm = DistCm;
        PendingUnifiedPush.PrePushSerial = Body ? Body->GetKnockbackSerial() : 0u;
        PendingUnifiedPush.PreVelocity = Move ? Move->Velocity : FVector::ZeroVector;
        PendingUnifiedPush.bPreFalling = Move && Move->IsFalling();
    }
    else if (DistCm > PendingUnifiedPush.DistanceCm)
    {
        PendingUnifiedPush.Direction = Away;
        PendingUnifiedPush.DistanceCm = DistCm;
    }

    if (!bUnifiedFlushScheduled)
    {
        bUnifiedFlushScheduled = true;
        World->GetTimerManager().SetTimerForNextTick(this, &UFPSCombatHealthComponent::FlushPendingUnifiedKnockback);
    }
}

void UFPSCombatHealthComponent::FlushPendingUnifiedKnockback()
{
    bUnifiedFlushScheduled = false;
    if (!PendingUnifiedPush.bPending) return;
    const FPendingUnifiedKnockback Req = PendingUnifiedPush;
    PendingUnifiedPush.bPending = false;

    ACharacter* OwnerChar = Cast<ACharacter>(GetOwner());
    UWorld* World = GetWorld();
    if (!OwnerChar || !OwnerChar->HasAuthority() || !World || IsDead()) return;
    if (CombatControl::IsImmune(OwnerChar) || OwnerChar->ActorHasTag(TEXT("KnockbackImmune"))) return;
    if (UHorseRiderComponent::IsRiding(OwnerChar) || UFPSFurnitureRestComponent::IsResting(OwnerChar)) return;
    if (const auto* FPSChar = Cast<AFPSGAMECharacter>(OwnerChar); FPSChar && FPSChar->IsTraversing()) return;

    // ── STRICT SKIP RULE: attacks that already applied Knockdown / Grab / Capture / Knockback are SKIPPED! ──
    if (UPlayerKnockdownComponent::IsKnockedDownOrPending(OwnerChar)) return;
    if (USymbioticHeartGrabVictimComponent::IsGrabbed(OwnerChar) || UBoundCongregateCaptureComponent::IsCaptured(OwnerChar)) return;
    if (UFleshHandPushComponent::IsActiveOn(OwnerChar)) return;

    UFPSPlayerBodyComponent* Body = OwnerChar->FindComponentByClass<UFPSPlayerBodyComponent>();
    if (Body && Body->GetKnockbackSerial() != Req.PrePushSerial) return;

    if (const UCharacterMovementComponent* Move = OwnerChar->GetCharacterMovement())
    {
        if (Move->MovementMode == MOVE_None || Move->IsSwimming() || Move->IsFlying()) return;
        if (Move->PendingLaunchVelocity.SizeSquared() > 25.f) return;
        if (!Req.bPreFalling && Move->IsFalling()) return;
        const FVector DeltaVel = Move->Velocity - Req.PreVelocity;
        if (DeltaVel.Z > 75.f || FVector::DotProduct(FVector(DeltaVel.X, DeltaVel.Y, 0.f), Req.Direction) > 110.f)
        {
            return;
        }
    }

    const double Now = World->GetTimeSeconds();
    if (Now - LastUnifiedKnockbackAt < UnifiedFallbackKnockbackTuning::AntiSpamCooldown) return;

    float EffectiveDist = Req.DistanceCm;
    const auto* AZ = OwnerChar->FindComponentByClass<UFPSAbsoluteZeroComponent>();
    const auto* Fire = OwnerChar->FindComponentByClass<UFPSFireMagicComponent>();
    if ((AZ && AZ->HasLightStaggerResistance()) || (Fire && Fire->HasDragonLightStaggerResistance()))
    {
        EffectiveDist *= 0.35f;
    }
    if (EffectiveDist < 12.f) return;

    LastUnifiedKnockbackAt = Now;
    ++UnifiedFallbackKnockbackCount;
    const float Dur = UnifiedFallbackKnockbackTuning::PushDurationSec;
    StartUnifiedKnockbackLocal(Req.Direction, EffectiveDist, Dur);
    if (Body)
    {
        Body->RecordKnockback(Req.Direction, EffectiveDist, Dur);
    }
    if (APlayerController* PC = Cast<APlayerController>(OwnerChar->GetController()); PC && !OwnerChar->IsLocallyControlled())
    {
        ClientApplyUnifiedKnockback(Req.Direction, EffectiveDist, Dur);
    }
}

void UFPSCombatHealthComponent::ClientApplyUnifiedKnockback_Implementation(FVector_NetQuantizeNormal PushDirection, float DistanceCm, float DurationSeconds)
{
    ACharacter* OwnerChar = Cast<ACharacter>(GetOwner());
    if (!OwnerChar || OwnerChar->HasAuthority() || !OwnerChar->IsLocallyControlled() || IsDead()) return;
    if (UPlayerKnockdownComponent::IsKnockedDownOrPending(OwnerChar) || UHorseRiderComponent::IsRiding(OwnerChar)) return;
    StartUnifiedKnockbackLocal(FVector(PushDirection).GetSafeNormal2D(), FMath::Clamp(DistanceCm, 0.f, 120.f), FMath::Clamp(DurationSeconds, 0.08f, 0.35f));
}

void UFPSCombatHealthComponent::StartUnifiedKnockbackLocal(const FVector& Direction, float DistanceCm, float DurationSeconds)
{
    const FVector Dir2D = Direction.GetSafeNormal2D();
    if (Dir2D.IsNearlyZero() || DistanceCm <= 1.f) return;
    UnifiedPushDir = Dir2D;
    UnifiedPushDistance = DistanceCm;
    UnifiedPushAge = 0.f;
    UnifiedPushDuration = FMath::Clamp(DurationSeconds, 0.08f, 0.35f);
    SetComponentTickInterval(0.f);
    SetComponentTickEnabled(true);
}

void UFPSCombatHealthComponent::TickUnifiedKnockback(float DeltaTime)
{
    ACharacter* OwnerChar = Cast<ACharacter>(GetOwner());
    UCharacterMovementComponent* Move = OwnerChar ? OwnerChar->GetCharacterMovement() : nullptr;
    UWorld* World = GetWorld();
    auto FinishPush = [&]()
    {
        UnifiedPushDistance = 0.f;
        UnifiedPushAge = 0.f;
        SetComponentTickInterval(bRecordLagPoses ? LagPoseInterval : 0.f);
        SetComponentTickEnabled(bRecordLagPoses);
    };

    if (!OwnerChar || !Move || !Move->UpdatedComponent || !World || IsDead()
        || CombatControl::IsImmune(OwnerChar)
        || UHorseRiderComponent::IsRiding(OwnerChar)
        || UPlayerKnockdownComponent::IsKnockedDownOrPending(OwnerChar)
        || USymbioticHeartGrabVictimComponent::IsGrabbed(OwnerChar)
        || UBoundCongregateCaptureComponent::IsCaptured(OwnerChar)
        || Move->MovementMode == MOVE_None)
    {
        FinishPush();
        return;
    }

    const float SafeDur = FMath::Max(0.08f, UnifiedPushDuration);
    const float U0 = FMath::Clamp(UnifiedPushAge / SafeDur, 0.f, 1.f);
    UnifiedPushAge = FMath::Min(SafeDur, UnifiedPushAge + FMath::Clamp(DeltaTime, 0.f, 0.05f));
    const float U1 = FMath::Clamp(UnifiedPushAge / SafeDur, 0.f, 1.f);
    const float Rem0 = (1.f - U0) * (1.f - U0) * (1.f - U0);
    const float Rem1 = (1.f - U1) * (1.f - U1) * (1.f - U1);
    const float StepDist = UnifiedPushDistance * (Rem0 - Rem1);

    if (StepDist > 0.05f)
    {
        FVector Step2D = UnifiedPushDir * StepDist;
        if (Move->IsMovingOnGround())
        {
            const UCapsuleComponent* Cap = OwnerChar->GetCapsuleComponent();
            const float HalfH = Cap ? Cap->GetScaledCapsuleHalfHeight() : 88.f;
            const FVector Probe = OwnerChar->GetActorLocation() + Step2D + FVector(0.f, 0.f, 35.f);
            FHitResult FloorHit;
            FCollisionQueryParams FloorQ(SCENE_QUERY_STAT(UnifiedKnockbackFloor), false, OwnerChar);
            FCollisionObjectQueryParams HardFloor;
            HardFloor.AddObjectTypesToQuery(ECC_WorldStatic);
            HardFloor.AddObjectTypesToQuery(ECC_WorldDynamic);
            if (!World->LineTraceSingleByObjectType(FloorHit, Probe, Probe - FVector(0.f, 0.f, HalfH + 72.f), HardFloor, FloorQ)
                || !Move->IsWalkable(FloorHit))
            {
                FinishPush();
                return;
            }
        }

        FVector MoveDelta = Step2D;
        if (Move->IsMovingOnGround() && Move->CurrentFloor.IsWalkableFloor())
        {
            const FVector N = Move->CurrentFloor.HitResult.ImpactNormal;
            if (N.Z > 0.25f && N.Z < 0.9995f)
            {
                const float SlopeZ = -(Step2D.X * N.X + Step2D.Y * N.Y) / N.Z;
                if (SlopeZ > 0.f) MoveDelta.Z = FMath::Min(SlopeZ, 12.f);
            }
        }

        FHitResult Hit;
        Move->SafeMoveUpdatedComponent(MoveDelta, OwnerChar->GetActorQuat(), /*bSweep=*/true, Hit);
        if (Hit.bBlockingHit && Hit.Time < 0.98f)
        {
            FVector Slide = FVector::VectorPlaneProject(Step2D * (1.f - Hit.Time), Hit.Normal);
            Slide.Z = 0.f;
            if (Slide.SizeSquared2D() > 0.04f)
            {
                FHitResult SlideHit;
                Move->SafeMoveUpdatedComponent(Slide, OwnerChar->GetActorQuat(), true, SlideHit);
            }
        }
        Move->bForceNextFloorCheck = true;
    }

    if (UnifiedPushAge >= SafeDur)
    {
        FinishPush();
    }
}

void UFPSCombatHealthComponent::ClientDamageFeedback_Implementation(float RemainingHealth)
{
    const auto* Pawn=Cast<APawn>(GetOwner());
    auto* PC=Pawn?Cast<APlayerController>(Pawn->GetController()):nullptr;
    if(!PC||!PC->IsLocalController())return;
    if(PC->PlayerCameraManager)PC->PlayerCameraManager->StartCameraFade(.3f,0.f,.3f,FLinearColor(.6f,0,0),false,false);
    if(GEngine)GEngine->AddOnScreenDebugMessage(91401,3.f,FColor::Red,
        FString::Printf(TEXT("生命 %.0f / %.0f%s"),RemainingHealth,MaxHealth,RemainingHealth<=0?TEXT(" · 正在复活…"):TEXT("")));
}

void UFPSCombatHealthComponent::ClientAbyssDeathFeedback_Implementation()
{
    const auto* Pawn = Cast<APawn>(GetOwner());
    auto* PC = Pawn ? Cast<APlayerController>(Pawn->GetController()) : nullptr;
    if (!PC || !PC->IsLocalController()) return;
    if (PC->PlayerCameraManager) PC->PlayerCameraManager->StartCameraFade(0.55f, 0.f, 0.65f, FLinearColor(0.08f, 0.f, 0.f), false, false);
    if (GEngine) GEngine->AddOnScreenDebugMessage(91401, 4.f, FColor::Red, TEXT("坠入深渊 · 即将于营地女神像前复活…"));
}

void UFPSCombatHealthComponent::ClientPeachRevive_Implementation()
{
    const auto* Pawn=Cast<APawn>(GetOwner());if(!Pawn||!Pawn->IsLocallyControlled())return;
    if(auto* Model=ColdSteelAuthority::ForPawn(Pawn))Model->PostNotice(TEXT("蟠桃续命"),TEXT("已原地复活"));
}

void UFPSCombatHealthComponent::Respawn()
{
    APawn* Pawn = Cast<APawn>(GetOwner());
    AController* Controller = Pawn ? Pawn->GetController() : nullptr;
    AGameModeBase* Mode = GetWorld()->GetAuthGameMode();
    if (!Pawn || !Controller || !Mode) return;
    // Checkpoint paid work while its original authority pawn still exists.
    if(auto* State=Pawn->GetPlayerState<AColdSteelPlayerState>())State->CloseStationSessions();
    // Capture the final dead state before destroying the old pawn. The new
    // attachment then performs the normal health/stamina/survival reset once.
    if(auto* Model=ColdSteelAuthority::ForPawn(Pawn))Model->SyncRuntime();
    // In random dungeon (L_QuarryCavern_Subject), EVERY death respawns the player in front of the R8 Goddess Statue!
    // In Hills+Cavern coexistence mode, only players currently inside the streamed Cavern respawn at the R8 Goddess Statue.
    if (UWorld* World = GetWorld(); World && (!UDungeonRoomSubsystem::Supports(World) || UDungeonRoomSubsystem::IsDungeonPawn(Pawn)))
    {
        for (TActorIterator<AMineCavernDungeonGenerator> It(World); It; ++It)
        {
            if (IsValid(*It))
            {
                It->MarkControllerForGoddessRespawn(Controller);
                break;
            }
        }
    }
    Controller->UnPossess();
    Pawn->Destroy();
    Mode->RestartPlayer(Controller);
}

void UFPSCombatHealthComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    PendingUnifiedPush.bPending = false;
    bUnifiedFlushScheduled = false;
    UnifiedPushDistance = 0.f;
    if (RespawnTimer.IsValid())
    {
        if (UWorld* World = GetWorld(); World && !World->bIsTearingDown)
        {
            World->GetTimerManager().ClearTimer(RespawnTimer);
        }
    }
    Super::EndPlay(Reason);
}
