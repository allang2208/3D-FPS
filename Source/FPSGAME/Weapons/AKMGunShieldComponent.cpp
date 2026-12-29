#include "AKMGunShieldComponent.h"
#include "AKMBodyExterior.h"
#include "AKMRedRidge.h"
#include "GunsmithSystem.h"
#include "TacticalDeviceVariants.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Monsters/BlueCrystalResearcherAttacks.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/PoisonMaggotMonster.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Skills/ColdSteelSpellFeedback.h"
#include "../Skills/FireMagicArea.h"
#include "../Skills/HolyLightTargets.h"
#include "../Skills/IceSpikeDamage.h"
#include "../Survival/FPSSurvivalComponent.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace
{
    const FName GunShieldArcTag(TEXT("AKMGunShieldArc"));
    const FName TransientFXTag(TEXT("WeaponTransientFX"));
    // Match AKMRedRidge.cpp:19 (`BlackFalconTag = TEXT("AKM.BlackFalcon")`) so 1P/3P BF_Crystal
    // dynamically pulses with ShieldCharge and turns crimson red on DangerRed in live gameplay!
    const FName BlackFalconExteriorTag(TEXT("AKM.BlackFalcon"));
    const FName CrystalSlotName(TEXT("BF_Crystal"));

    // Fraction of the active shield's own capacity recovered per second.
    constexpr float RechargeRate(bool bSecondary, bool bAfterBreak)
    {
        const float Rate = bAfterBreak ? AKMGunShield::BreakRegenPercentPerSecond : AKMGunShield::RegenPercentPerSecond;
        return bSecondary ? Rate * .75f : Rate;
    }

    USoundAttenuation* GetGunShieldAttenuation(float FalloffCM)
    {
        static TMap<int32, TWeakObjectPtr<USoundAttenuation>> Cache;
        const int32 Key = FMath::Max(400, FMath::RoundToInt(FalloffCM / 100.f) * 100);
        if (auto* Found = Cache.Find(Key); Found && Found->IsValid())
        {
            return Found->Get();
        }
        USoundAttenuation* Atten = NewObject<USoundAttenuation>(GetTransientPackage());
        Atten->Attenuation.bAttenuate = true;
        Atten->Attenuation.bSpatialize = true;
        Atten->Attenuation.FalloffDistance = float(Key);
        Atten->AddToRoot();
        Cache.Add(Key, Atten);
        return Atten;
    }

    UStaticMeshComponent* FindShieldGenerator(USkeletalMeshComponent* Host)
    {
        if (!IsValid(Host)) return nullptr;
        for (USceneComponent* Child : Host->GetAttachChildren())
        {
            auto* Part = Cast<UStaticMeshComponent>(Child);
            if (IsValid(Part) && Part->ComponentHasTag(SecondaryShield::DeviceTag) && Part->GetStaticMesh())
                return Part;
        }
        return nullptr;
    }

    void UpdateGenerator(FAKMGunShieldVisualSlot& Slot, UStaticMeshComponent* Part, float Charge, float Danger)
    {
        if (!IsValid(Part))
        {
            Slot.Generator.Reset();
            Slot.GeneratorMID = nullptr;
            return;
        }
        // The equipment and weather systems may replace material overrides in place.
        if (Part != Slot.Generator.Get() || !Slot.GeneratorMID || Part->GetMaterial(0) != Slot.GeneratorMID)
        {
            Slot.Generator = Part;
            Slot.GeneratorMID = Part->CreateDynamicMaterialInstance(0);
            Slot.LastGeneratorCharge = Slot.LastGeneratorDanger = -1.f;
        }
        if (!Slot.GeneratorMID) return;
        if (!FMath::IsNearlyEqual(Charge, Slot.LastGeneratorCharge, .001f))
        {
            Slot.GeneratorMID->SetScalarParameterValue(TEXT("ShieldCharge"), Charge);
            Slot.LastGeneratorCharge = Charge;
        }
        if (!FMath::IsNearlyEqual(Danger, Slot.LastGeneratorDanger, .001f))
        {
            Slot.GeneratorMID->SetScalarParameterValue(TEXT("DangerRed"), Danger);
            Slot.LastGeneratorDanger = Danger;
        }
    }

    struct FGunShieldSources
    {
        bool bChassis = false;
        bool bGenerator = false;

        bool IsEquipped() const { return bChassis || bGenerator; }
        bool IsSecondaryOnly() const { return bGenerator && !bChassis; }
        float DurabilityScale() const { return (bChassis ? 1.f : 0.f) + (bGenerator ? .5f : 0.f); }
    };

    FGunShieldSources ResolveGunShield(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith)
    {
        if (!Gunsmith || !SecondaryShield::Supports(Item.Definition)) return {};
        const auto Parts = Gunsmith->Installed(Item);
        FGunShieldSources Sources;
        Sources.bChassis = Item.Definition == AKMRedRidge::Weapon
            && Parts.FindRef(AKMRedRidge::Slot) == AKMBlackFalcon::Id;
        // Either tactical slot contributes once, including legacy duplicate loadouts.
        Sources.bGenerator = Parts.FindRef(TacticalDeviceVariants::PrimarySlot) == SecondaryShield::Id
            || Parts.FindRef(TacticalDeviceVariants::SecondarySlot) == SecondaryShield::Id;
        return Sources;
    }

    UStaticMeshComponent* FindBlackFalconExteriorChild(USkeletalMeshComponent* Host)
    {
        if (!Host) return nullptr;
        for (USceneComponent* Child : Host->GetAttachChildren())
        {
            if (auto* SM = Cast<UStaticMeshComponent>(Child); IsValid(SM)
                && (SM->ComponentHasTag(BlackFalconExteriorTag)
                    || (SM->GetStaticMesh() && SM->GetStaticMesh()->GetPathName() == AKMBlackFalcon::MeshPath)))
            {
                return SM;
            }
        }
        return nullptr;
    }
}

bool AKMGunShield::InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith)
{
    return ResolveGunShield(Item, Gunsmith).IsEquipped();
}

UAKMGunShieldComponent::UAKMGunShieldComponent()
{
    SetIsReplicatedByDefault(true);
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
}

void UAKMGunShieldComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UAKMGunShieldComponent, State);
}

double UAKMGunShieldComponent::ServerClock() const
{
    const UWorld* W = GetWorld();
    const AGameStateBase* GS = W ? W->GetGameState() : nullptr;
    return GS ? GS->GetServerWorldTimeSeconds() : (W ? W->GetTimeSeconds() : 0.0);
}

const UColdSteelStatusModel* UAKMGunShieldComponent::ResolveAuthorityProfile() const
{
    if (Profile.IsValid()) return Profile.Get();
    if (const auto* Pawn = Cast<APawn>(GetOwner()))
    {
        if (const auto* Auth = ColdSteelAuthority::ForPawn(Pawn)) return Auth;
    }
    return nullptr;
}

const UAKMGunShieldComponent* UAKMGunShieldComponent::From(const UColdSteelStatusModel* Model)
{
    const APawn* Pawn = Model ? Model->RuntimePawn() : nullptr;
    return Pawn ? Pawn->FindComponentByClass<UAKMGunShieldComponent>() : nullptr;
}

float UAKMGunShieldComponent::GetBreakLockoutRemaining() const
{
    if (!State.bBroken) return 0.f;
    return FMath::Max(0.f, float(State.BreakRecoveryEndTime - ServerClock()));
}

float UAKMGunShieldComponent::GetBreakLockoutFraction() const
{
    if (!State.bBroken) return 0.f;
    const float Rem = GetBreakLockoutRemaining();
    if (Rem > 0.f)
    {
        return FMath::Clamp(1.f - Rem / AKMGunShield::BreakLockoutSeconds, 0.f, 1.f);
    }
    return FMath::Clamp(GetDurabilityRatio() / AKMGunShield::BreakRedeployThreshold, 0.f, 1.f);
}

void UAKMGunShieldComponent::Configure(const UColdSteelStatusModel* InProfile)
{
    Profile = InProfile;
    const FColdSteelItem* Item = InProfile && !InProfile->ActiveProductionTool() ? InProfile->ActiveFirearm() : nullptr;
    const UGunsmithSystem* Gunsmith = InProfile && InProfile->GetGameInstance()
        ? InProfile->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr;

    FString NextInstance;
    const FGunShieldSources Sources = Item ? ResolveGunShield(*Item, Gunsmith) : FGunShieldSources{};
    if (Item && Sources.IsEquipped())
    {
        NextInstance = Item->InstanceId;
    }

    const bool bChanged = (NextInstance != EquippedInstance);
    if (bChanged)
    {
        // ADS belongs to the gun the client was aiming with. A late release
        // for the old item must never close the replacement item's shield.
        if (bLastSentADS && GetOwner() && !GetOwner()->HasAuthority() && !EquippedInstance.IsEmpty())
            ServerSetADSState(EquippedInstance, false);
        bLastSentADS = false;
        bLocalPredictedDeploy = false;
        bServerADSHeld = false;
    }
    EquippedInstance = NextInstance;

    if (GetOwner() && GetOwner()->HasAuthority())
    {
        const bool bNowEquipped = !EquippedInstance.IsEmpty();
        bool bDirty = false;

        if (State.bEquipped != bNowEquipped)
        {
            State.bEquipped = bNowEquipped;
            bDirty = true;
        }

        if (bNowEquipped)
        {
            // Refit on the same instance also updates capacity. A combined shield
            // uses the chassis recharge, single arc and single break pulse.
            const bool bSecondary = Sources.IsSecondaryOnly();
            AuthorityDurabilityScale = Sources.DurabilityScale();
            if (State.bSecondary != bSecondary)
            {
                bWorldMeshesDirty = true;
                bDirty = true;
            }
            if (State.Instance != EquippedInstance)
            {
                const double Now = ServerClock();
                for (auto It = StowedShields.CreateIterator(); It; ++It)
                {
                    if (!InProfile || !InProfile->FindItem(It.Key())) It.RemoveCurrent();
                }
                if (!State.Instance.IsEmpty() && InProfile && InProfile->FindItem(State.Instance))
                    StowedShields.Emplace(State.Instance, TPair<double, FAKMGunShieldState>(Now, State));
                // Store the outgoing shield's actual type before adopting the new one.
                State.bSecondary = bSecondary;
                State.Instance = EquippedInstance;
                State.bBroken = false;
                State.bDeployed = false;
                State.bRegenerating = false;
                State.DangerRedByte = 0;
                State.LastHitServerTime = -100.0;
                State.BreakRecoveryEndTime = 0.0;
                State.MaxHP = 0.f;
                HitStress = 0.f;
                AuthorityDangerRed = 0.f;
                RefreshMaxDurabilityFromSpirit(true);
                if (const auto* Stowed = StowedShields.Find(EquippedInstance))
                {
                    const FAKMGunShieldState& Old = Stowed->Value;
                    State.LastHitServerTime = Old.LastHitServerTime;
                    State.BreakRecoveryEndTime = Old.BreakRecoveryEndTime;
                    State.bBroken = Old.bBroken;
                    float Ratio = Old.CurrentHP / FMath::Max(1.f, Old.MaxHP);
                    double Start = Stowed->Key;
                    if (State.bBroken)
                    {
                        Start = FMath::Max(Start, Old.BreakRecoveryEndTime);
                        const float ToUnlock = FMath::Max(0.f, AKMGunShield::BreakRedeployThreshold - Ratio);
                        const float BrokenRate = RechargeRate(Old.bSecondary, true);
                        const double Recharge = FMath::Clamp(Now - Start, 0.0, double(ToUnlock / BrokenRate));
                        Ratio += float(Recharge) * BrokenRate;
                        Start += Recharge;
                        State.bBroken = Ratio + KINDA_SMALL_NUMBER < AKMGunShield::BreakRedeployThreshold;
                    }
                    if (!State.bBroken)
                    {
                        Start = FMath::Max(Start, Old.LastHitServerTime + AKMGunShield::RegenDelaySeconds);
                        Ratio += float(FMath::Max(0.0, Now - Start)) * RechargeRate(Old.bSecondary, false);
                    }
                    State.CurrentHP = FMath::Clamp(Ratio, 0.f, 1.f) * State.MaxHP;
                    StowedShields.Remove(EquippedInstance);
                }
                bDirty = true;
            }
            else
            {
                State.bSecondary = bSecondary;
                RefreshMaxDurabilityFromSpirit(false);
            }
        }
        else
        {
            if (State.bDeployed)
            {
                State.bDeployed = false;
                bDirty = true;
            }
            bServerADSHeld = false;
            // Preserve durability across quick tool/weapon swaps while the same chassis rifle remains owned.
            if (!State.Instance.IsEmpty())
            {
                const FColdSteelItem* Owned = InProfile ? InProfile->FindItem(State.Instance) : nullptr;
                const bool bStillOwned = Owned && AKMGunShield::InstalledOnItem(*Owned, Gunsmith);
                if (!bStillOwned)
                {
                    State.Instance.Reset();
                    State.CurrentHP = 0.f;
                    State.bBroken = false;
                    State.bRegenerating = false;
                    State.DangerRedByte = 0;
                    HitStress = 0.f;
                    AuthorityDangerRed = 0.f;
                    bDirty = true;
                }
            }
        }

        if (bDirty)
        {
            GetOwner()->ForceNetUpdate();
        }
    }

    if (bChanged)
    {
        bWorldMeshesDirty = true;
        if (!EquippedInstance.IsEmpty() && GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer())
        {
            // Preload shield meshes/material/audio at equip time so the first ADS/fire never hitches.
            LazyLoadAssets();
        }
        if (EquippedInstance.IsEmpty() && !bAuditForceDeploy)
        {
            DeployAlpha = 0.f;
            HideAllVisuals();
        }
    }

    const bool bStowedRecharge = GetOwner() && GetOwner()->HasAuthority() && !State.Instance.IsEmpty() && State.CurrentHP < State.MaxHP;
    const bool bShouldTick = State.bEquipped || bStowedRecharge || DeployAlpha > 0.005f || bAuditForceDeploy;
    SetComponentTickEnabled(bShouldTick);
}

void UAKMGunShieldComponent::NotifyWorldWeaponChanged()
{
    bWorldMeshesDirty = true;
    // Drop stale world slot entries whose hosts were destroyed
    for (int32 i = ThirdPersonVisuals.Num() - 1; i >= 0; --i)
    {
        if (!ThirdPersonVisuals[i].HostMesh.IsValid())
        {
            if (IsValid(ThirdPersonVisuals[i].ShieldComp))
            {
                ThirdPersonVisuals[i].ShieldComp->DestroyComponent();
            }
            ThirdPersonVisuals.RemoveAtSwap(i);
        }
    }
    if (State.bEquipped || DeployAlpha > 0.005f || bAuditForceDeploy)
    {
        SetComponentTickEnabled(true);
    }
}

void UAKMGunShieldComponent::HandleOwnerDeath()
{
    bLocalPredictedDeploy = false;
    bLastSentADS = false;
    bServerADSHeld = false;
    DeployAlpha = 0.f;
    HitFlashAlpha = 0.f;
    DisplayedDangerRed = 0.f;
    HitStress = 0.f;
    AuthorityDangerRed = 0.f;
    HideAllVisuals();
    if (GetOwner() && GetOwner()->HasAuthority())
    {
        if (State.bDeployed || State.bRegenerating || State.DangerRedByte != 0)
        {
            State.bDeployed = false;
            State.bRegenerating = false;
            State.DangerRedByte = 0;
            GetOwner()->ForceNetUpdate();
        }
    }
}

void UAKMGunShieldComponent::RefreshMaxDurabilityFromSpirit(bool bForceFillIfFresh)
{
    if (!GetOwner() || !GetOwner()->HasAuthority()) return;
    const UColdSteelStatusModel* Model = ResolveAuthorityProfile();
    const float Spirit = Model ? float(Model->Attribute(TEXT("wis"))) : 10.f;
    const float NewMax = AKMGunShield::ComputeMaxDurability(Spirit) * AuthorityDurabilityScale;

    if (bForceFillIfFresh || State.MaxHP <= 0.f)
    {
        State.MaxHP = NewMax;
        State.CurrentHP = NewMax;
        return;
    }

    if (!FMath::IsNearlyEqual(State.MaxHP, NewMax, 0.5f))
    {
        const float Ratio = FMath::Clamp(State.CurrentHP / FMath::Max(1.f, State.MaxHP), 0.f, 1.f);
        State.MaxHP = NewMax;
        State.CurrentHP = State.bBroken ? FMath::Clamp(State.CurrentHP, 0.f, NewMax) : FMath::Clamp(FMath::RoundToFloat(NewMax * Ratio), 0.f, NewMax);
        GetOwner()->ForceNetUpdate();
    }
}

bool UAKMGunShieldComponent::ComputeLocalWantsDeploy() const
{
    if (bAuditForceDeploy) return true;
    const auto* Character = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Character || !State.bEquipped || State.bBroken || State.CurrentHP <= 0.f
        || State.Instance != EquippedInstance) return false;
    if (const auto* Health = Character->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead()) return false;
    if (!Character->IsAiming() && Character->GetWeaponADSFactor() < 0.25f) return false;
    if (Character->IsReloading() || Character->IsSprinting() || Character->IsTraversing() || Character->IsDodging()) return false;
    return true;
}

void UAKMGunShieldComponent::ServerSetADSState_Implementation(const FString& Instance, bool bInWantsDeploy)
{
    if (!State.bEquipped || Instance.IsEmpty() || Instance != State.Instance || Instance != EquippedInstance) return;
    bServerADSHeld = bInWantsDeploy && !State.bBroken && State.CurrentHP > 0.f;
    const auto* Character = Cast<AFPSGAMECharacter>(GetOwner());
    const auto* Health = GetOwner() ? GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
    const bool bActionBlocked = !Character || (Health && Health->IsDead())
        || Character->IsReloading() || Character->IsSprinting() || Character->IsTraversing() || Character->IsDodging();
    const bool bCanDeploy = !bActionBlocked && State.bEquipped && !State.bBroken && State.CurrentHP > 0.f && bServerADSHeld;
    if (State.bDeployed != bCanDeploy)
    {
        State.bDeployed = bCanDeploy;
        if (GetOwner()) GetOwner()->ForceNetUpdate();
    }
}

void UAKMGunShieldComponent::OnRep_State()
{
    // The equipment recipe and replicated state can arrive in either order.
    if (!State.bEquipped || State.Instance != EquippedInstance || State.bBroken)
    {
        bLastSentADS = false;
        bLocalPredictedDeploy = false;
    }
    const double Now = ServerClock();
    if (State.BreakBurstRevision != PresentedBreakRevision) bLastSentADS = false;

    if (State.bEquipped != bLastRepEquipped || State.bSecondary != bSecondaryVisual)
    {
        bLastRepEquipped = State.bEquipped;
        bWorldMeshesDirty = true;
    }

    // Late-join & relevancy re-entry guard: suppress phantom hit/shatter VFX/SFX from events >1.0s old.
    if (State.HitFlashRevision != PresentedHitRevision)
    {
        PresentedHitRevision = State.HitFlashRevision;
        const bool bStaleHit = !State.bEquipped || State.LastHitServerTime < 0.0
            || FMath::Abs(Now - State.LastHitServerTime) > 1.0;
        if (!bStaleHit)
        {
            PlayLocalHitFX();
        }
    }
    if (State.BreakBurstRevision != PresentedBreakRevision)
    {
        PresentedBreakRevision = State.BreakBurstRevision;
        const double BreakStartedAt = State.BreakRecoveryEndTime - AKMGunShield::BreakLockoutSeconds;
        const bool bStaleBreak = !State.bEquipped || State.BreakRecoveryEndTime <= 0.0
            || FMath::Abs(Now - BreakStartedAt) > 1.0;
        if (!bStaleBreak)
        {
            PlayLocalBreakFX(FVector(State.LastBreakOrigin));
        }
    }
    const bool bShouldTick = State.bEquipped || State.bDeployed || DeployAlpha > 0.005f || HitFlashAlpha > 0.005f || bAuditForceDeploy;
    PrimaryComponentTick.TickInterval = 0.f;
    SetComponentTickEnabled(bShouldTick);
}

float UAKMGunShieldComponent::AbsorbFrontAttack(
    float IncomingDamage,
    const FDamageEvent& DamageEvent,
    AController* EventInstigator,
    AActor* DamageCauser,
    const UDamageType* Type)
{
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority() || IncomingDamage <= 0.f) return IncomingDamage;
    if (!State.bEquipped || !State.bDeployed || State.bBroken || State.CurrentHP <= 0.f) return IncomingDamage;

    // Exclude internal survival/DoT/direct-self ticks; block ALL incoming hostile physical/ranged/magic/AoE attacks.
    if (Type && (Type->IsA<UFPSSurvivalDamage>() || Type->IsA<UMaggotPoisonDamage>() || Type->IsA<UCombatDirectDamage>()))
    {
        return IncomingDamage;
    }

    const auto* Character = Cast<AFPSGAMECharacter>(Owner);
    if (!Character) return IncomingDamage;
    if (const auto* Health = Character->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead())
    {
        return IncomingDamage;
    }

    // Determine player horizontal aiming forward vector
    FVector AimForward2D = Character->GetControlRotation().Vector().GetSafeNormal2D();
    if (AimForward2D.IsNearlyZero())
    {
        AimForward2D = Character->GetBaseAimRotation().Vector().GetSafeNormal2D();
    }
    if (AimForward2D.IsNearlyZero())
    {
        AimForward2D = Character->GetActorForwardVector().GetSafeNormal2D();
    }

    // Resolve horizontal vector pointing FROM player TOWARD the incoming attack origin
    const FVector OwnerLoc = Character->GetActorLocation();
    FVector ToSource2D = FVector::ZeroVector;
    bool bHasDirection = false;

    if (DamageEvent.IsOfType(FPointDamageEvent::ClassID))
    {
        const auto& Pt = static_cast<const FPointDamageEvent&>(DamageEvent);
        if (!Pt.ShotDirection.GetSafeNormal2D().IsNearlyZero())
        {
            ToSource2D = (-Pt.ShotDirection).GetSafeNormal2D();
            bHasDirection = true;
        }
        else if (!Pt.HitInfo.TraceStart.IsZero())
        {
            ToSource2D = (Pt.HitInfo.TraceStart - OwnerLoc).GetSafeNormal2D();
            bHasDirection = !ToSource2D.IsNearlyZero();
        }
    }
    else if (DamageEvent.IsOfType(FRadialDamageEvent::ClassID))
    {
        const auto& Rad = static_cast<const FRadialDamageEvent&>(DamageEvent);
        ToSource2D = (Rad.Origin - OwnerLoc).GetSafeNormal2D();
        bHasDirection = !ToSource2D.IsNearlyZero();
    }

    if (!bHasDirection)
    {
        const AActor* Src = (DamageCauser && DamageCauser != Owner)
            ? DamageCauser
            : ((EventInstigator && EventInstigator->GetPawn() && EventInstigator->GetPawn() != Owner)
                ? EventInstigator->GetPawn() : nullptr);
        if (Src)
        {
            ToSource2D = (Src->GetActorLocation() - OwnerLoc).GetSafeNormal2D();
            bHasDirection = !ToSource2D.IsNearlyZero();
        }
    }

    // Exact front 180-degree hemisphere check (Dot >= 0 => +/- 90 degrees from aim direction)
    if (bHasDirection && FVector::DotProduct(AimForward2D, ToSource2D) < 0.0f)
    {
        return IncomingDamage;
    }

    // Block and absorb up to remaining Gun Shield durability!
    const double Now = ServerClock();
    const float Absorbed = FMath::Min(State.CurrentHP, IncomingDamage);
    State.CurrentHP = FMath::Max(0.f, State.CurrentHP - Absorbed);
    const float Leftover = FMath::Max(0.f, IncomingDamage - Absorbed);
    State.LastHitServerTime = Now;
    State.bRegenerating = false;
    ++State.HitFlashRevision;

    // Accumulate sustained-fire stress so repeated impacts turn shield + HUD warning crimson red!
    const float HitFrac = Absorbed / FMath::Max(1.f, State.MaxHP);
    HitStress = FMath::Min(1.f, HitStress + FMath::Clamp(HitFrac * 1.45f, 0.28f, 0.58f));

    if (Owner->GetNetMode() != NM_DedicatedServer)
    {
        PresentedHitRevision = State.HitFlashRevision;
        PlayLocalHitFX();
    }

    if (State.CurrentHP <= 0.01f)
    {
        State.CurrentHP = 0.f;
        State.bBroken = true;
        State.bDeployed = false;
        bServerADSHeld = false;
        State.BreakRecoveryEndTime = Now + AKMGunShield::BreakLockoutSeconds;
        HitStress = 1.f;
        AuthorityDangerRed = 1.f;
        State.DangerRedByte = 255;
        HandleShieldBreak();
    }
    else
    {
        UpdateAuthorityDangerRed(0.f, true);
    }

    Owner->ForceNetUpdate();
    return Leftover;
}

void UAKMGunShieldComponent::HandleShieldBreak()
{
    auto* Character = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Character || !Character->HasAuthority()) return;

    const float HalfH = Character->GetCapsuleComponent() ? Character->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 88.f;
    const FVector GroundOrigin = Character->GetActorLocation() - FVector(0.f, 0.f, FMath::Max(0.f, HalfH - 6.f));
    const bool bShockwave = !State.bSecondary;
    if (bShockwave)
    {
        TriggerBreakShockwave(Character, GroundOrigin);
    }

    // Both versions still drop the visor and play the crystal shatter.
    State.LastBreakOrigin = GroundOrigin;
    State.bLastBreakHadShockwave = bShockwave;
    ++State.BreakBurstRevision;
    if (Character->GetNetMode() != NM_DedicatedServer)
    {
        PresentedBreakRevision = State.BreakBurstRevision;
        PlayLocalBreakFX(GroundOrigin);
    }
}

void UAKMGunShieldComponent::TriggerBreakShockwave(AFPSGAMECharacter* Character, const FVector& GroundOrigin)
{
    const UColdSteelStatusModel* Model = ResolveAuthorityProfile();
    const float Spirit = Model ? float(Model->Attribute(TEXT("wis"))) : 10.f;
    const float MagicAtk = Model ? Model->Derived(TEXT("matk")) : 15.f;
    const float CritChance = Model ? Model->Derived(TEXT("crit")) : 5.f;
    const float CritBonus = Model ? float(Model->CriticalStrikeEffect().CriticalDamageBonus) : 0.5f;
    const float MagicBonus = Model ? float(Model->SetEffect(TEXT("magicDamage"))) : 0.f;

    const float BlastDamage = AKMGunShield::ComputeShatterDamage(Spirit, MagicAtk);

    // Hostile-only radial sapphire crystal shockwave (zero friendly fire, respects solid cover occlusion)
    const TArray<AActor*> Targets = FireMagic::GroundTargets(Character, GroundOrigin, FVector::UpVector, AKMGunShield::ShatterRadiusCM);
    for (AActor* Target : Targets)
    {
        if (!IsValid(Target) || Target == Character) continue;
        auto* Combat = Target->FindComponentByClass<UMonsterCombatComponent>();
        if (!Combat || Combat->IsDead() || HolyLightTargets::IsFriendly(Target) || RangedAttackQuery::IsFriendlyUnit(Character, Target))
        {
            continue;
        }

        bool bCrit = false;
        const CombatFormulaRuntime::MagicHit MagicCtx{CritChance, CritBonus, 0.f, MagicBonus, &bCrit, false};
        TGuardValue<const CombatFormulaRuntime::MagicHit*> MagicScope(CombatFormulaRuntime::ActiveMagicHit, &MagicCtx);

        auto Deal = [&]()
        {
            return UGameplayStatics::ApplyDamage(
                Target, BlastDamage, Character->GetController(), Character, UIceSpikeDamage::StaticClass());
        };
        const float Applied = Combat->ApplyHitWithToughnessScale(1.f, Deal, -1.f, AKMGunShield::ShatterToughnessDamage);
        if (Applied > 0.f)
        {
            ColdSteelSpellFeedback::NotifyHit(Character, Target, Applied, *Combat, bCrit, true, EStaffSpellElement::Ice);
            if (!Combat->IsDead())
            {
                if (auto* Status = UCombatStatusFormula::GetOrAdd(Target))
                {
                    Status->AddSlow(AKMGunShield::ShatterSlowSeconds, AKMGunShield::ShatterSlowStrength);
                }
                if (auto* VictimChar = Cast<ACharacter>(Target); VictimChar && !Target->ActorHasTag(TEXT("KnockdownImmune")))
                {
                    FVector Push = (Target->GetActorLocation() - Character->GetActorLocation()).GetSafeNormal2D();
                    if (Push.IsNearlyZero()) Push = Character->GetActorForwardVector().GetSafeNormal2D();
                    VictimChar->LaunchCharacter(Push * AKMGunShield::ShatterKnockbackSpeed + FVector(0.f, 0.f, 165.f), false, false);
                }
            }
        }
    }

    UE_LOG(LogTemp, Display, TEXT("AKM_GUNSHIELD_SHATTER owner=%s spirit=%.1f dmg=%.1f targets=%d"),
        *GetNameSafe(Character), Spirit, BlastDamage, Targets.Num());
}

void UAKMGunShieldComponent::LazyLoadAssets()
{
    if (bAssetsLoaded || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
    bAssetsLoaded = true;
    FirstPersonShieldMeshAsset = LoadObject<UStaticMesh>(nullptr, AKMGunShield::FirstPersonShieldMeshPath);
    ShieldMeshAsset = LoadObject<UStaticMesh>(nullptr, AKMGunShield::ShieldMeshPath);
    ShieldMaterialAsset = LoadObject<UMaterialInterface>(nullptr,
        State.bSecondary ? SecondaryShield::Arc : AKMGunShield::ShieldMaterialPath);
    BlockSoundAsset = LoadObject<USoundBase>(nullptr, AKMGunShield::BlockSoundPath);
    DeploySoundAsset = LoadObject<USoundBase>(nullptr, AKMGunShield::DeploySoundPath);
    BreakShatterSoundAsset = LoadObject<USoundBase>(nullptr, AKMGunShield::BreakShatterSoundPath);
    BreakPulseSoundAsset = State.bSecondary ? nullptr : LoadObject<USoundBase>(nullptr, AKMGunShield::BreakPulseSoundPath);
}

void UAKMGunShieldComponent::PlayLocalHitFX()
{
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer() || !GetOwner()) return;
    LazyLoadAssets();
    HitFlashAlpha = 1.f;
    if (BlockSoundAsset)
    {
        UGameplayStatics::PlaySoundAtLocation(
            this, BlockSoundAsset, GetOwner()->GetActorLocation() + FVector(0.f, 0.f, 120.f),
            0.78f, FMath::FRandRange(1.16f, 1.32f), 0.f, GetGunShieldAttenuation(1800.f));
    }
}

void UAKMGunShieldComponent::PlayLocalBreakFX(const FVector& Origin)
{
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer() || !GetWorld()) return;
    LazyLoadAssets();
    HitFlashAlpha = 0.f;
    DeployAlpha = 0.f;
    HideAllVisuals();

    const FVector SoundLoc = Origin + FVector(0.f, 0.f, 110.f);
    if (BreakShatterSoundAsset)
    {
        UGameplayStatics::PlaySoundAtLocation(
            this, BreakShatterSoundAsset, SoundLoc, 1.05f, FMath::FRandRange(0.96f, 1.04f), 0.f, GetGunShieldAttenuation(2600.f));
    }
    if (!State.bLastBreakHadShockwave) return;
    if (!BreakPulseSoundAsset)
        BreakPulseSoundAsset = LoadObject<USoundBase>(nullptr, AKMGunShield::BreakPulseSoundPath);
    if (BreakPulseSoundAsset)
    {
        UGameplayStatics::PlaySoundAtLocation(
            this, BreakPulseSoundAsset, SoundLoc, 0.92f, FMath::FRandRange(1.02f, 1.08f), 0.f, GetGunShieldAttenuation(2600.f));
    }

    FActorSpawnParameters SP;
    SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if (auto* VFX = GetWorld()->SpawnActor<ABlueCrystalPulseBurstVFX>(Origin, FRotator::ZeroRotator, SP))
    {
        VFX->LaunchPulseBurst(Origin, AKMGunShield::ShatterRadiusCM, 1.02f);
    }
}

bool UAKMGunShieldComponent::UpdateAuthorityDangerRed(float DeltaTime, bool bSnapUp)
{
    if (DeltaTime > 0.f)
    {
        HitStress = FMath::Max(0.f, HitStress - DeltaTime * 0.34f);
    }

    const float Ratio = FMath::Clamp(State.CurrentHP / FMath::Max(1.f, State.MaxHP), 0.f, 1.f);
    // Shift red smoothly below 50% HP (full red <= 26% HP) OR under sustained incoming fire
    const float LowHpRed = FMath::GetMappedRangeValueClamped(FVector2D(0.50f, 0.26f), FVector2D(0.f, 1.f), Ratio);
    const float SustainedRed = (Ratio <= 0.72f)
        ? FMath::GetMappedRangeValueClamped(FVector2D(0.36f, 0.78f), FVector2D(0.f, 1.f), HitStress)
        : FMath::GetMappedRangeValueClamped(FVector2D(0.56f, 0.90f), FVector2D(0.f, 0.85f), HitStress);
    const float TargetDanger = !State.bEquipped ? 0.f : State.bBroken ? 1.f : FMath::Max(LowHpRed, SustainedRed);

    if (bSnapUp && TargetDanger > AuthorityDangerRed)
    {
        AuthorityDangerRed = TargetDanger;
    }
    else if (DeltaTime > 0.f)
    {
        const float Rate = (TargetDanger > AuthorityDangerRed) ? 10.f : 3.2f;
        AuthorityDangerRed = FMath::FInterpTo(AuthorityDangerRed, TargetDanger, DeltaTime, Rate);
    }

    const uint8 QuantDanger = uint8(FMath::Clamp(FMath::RoundToInt(AuthorityDangerRed * 255.f), 0, 255));
    const bool bCrossEdge = (QuantDanger == 0 || QuantDanger == 255) && QuantDanger != State.DangerRedByte;
    if (FMath::Abs(int32(QuantDanger) - int32(State.DangerRedByte)) >= 6 || bCrossEdge)
    {
        State.DangerRedByte = QuantDanger;
        return true;
    }
    return false;
}

void UAKMGunShieldComponent::TickAuthority(float DeltaTime)
{
    AActor* Owner = GetOwner();
    if (!Owner || !Owner->HasAuthority()) return;

    const auto* Character = Cast<AFPSGAMECharacter>(Owner);
    const auto* Health = Owner->FindComponentByClass<UFPSCombatHealthComponent>();
    const bool bDead = Health && Health->IsDead();

    // Periodically sync MaxDurability with Spirit (wis) changes (attribute points, equipment, buffs)
    SpiritRefreshAccum += DeltaTime;
    if (SpiritRefreshAccum >= 0.45f)
    {
        SpiritRefreshAccum = 0.f;
        if (State.bEquipped) RefreshMaxDurabilityFromSpirit(false);
    }

    // Sync server deployment flag (listen host / standalone / QA bot reads local ADS directly)
    if (Character && (Character->IsLocallyControlled() || bAuditForceDeploy))
    {
        bServerADSHeld = ComputeLocalWantsDeploy();
    }

    const bool bActionBlocked = !Character || bDead
        || Character->IsReloading() || Character->IsSprinting() || Character->IsTraversing() || Character->IsDodging();
    const bool bCanDeploy = !bActionBlocked && State.bEquipped && !State.bBroken && State.CurrentHP > 0.f && bServerADSHeld;
    bool bNetDirty = false;
    if (State.bDeployed != bCanDeploy)
    {
        State.bDeployed = bCanDeploy;
        bNetDirty = true;
    }

    // Out-of-combat slow recovery & shatter lockout recharge
    if (!bDead && !State.Instance.IsEmpty() && State.MaxHP > 0.f && State.CurrentHP < State.MaxHP)
    {
        const double Now = ServerClock();
        const bool bShouldRegen = State.bBroken
            ? Now >= State.BreakRecoveryEndTime
            : Now - State.LastHitServerTime >= AKMGunShield::RegenDelaySeconds;
        const float RatePerSec = State.MaxHP * RechargeRate(State.bSecondary, State.bBroken);

        if (State.bRegenerating != bShouldRegen)
        {
            State.bRegenerating = bShouldRegen;
            bNetDirty = true;
        }

        if (bShouldRegen && RatePerSec > 0.f)
        {
            State.CurrentHP = FMath::Min(State.MaxHP, State.CurrentHP + RatePerSec * DeltaTime);
            // Unlock shattered shield once recovered past threshold (25% MaxHP)
            if (State.bBroken && (State.CurrentHP / FMath::Max(1.f, State.MaxHP)) >= AKMGunShield::BreakRedeployThreshold)
            {
                State.bBroken = false;
                bNetDirty = true;
            }
            if (State.CurrentHP >= State.MaxHP - 0.05f)
            {
                State.CurrentHP = State.MaxHP;
                State.bRegenerating = false;
                bNetDirty = true;
            }
            NetRegenSyncAccum += DeltaTime;
            if (NetRegenSyncAccum >= 0.15f)
            {
                NetRegenSyncAccum = 0.f;
                bNetDirty = true;
            }
        }
    }
    else if (State.bRegenerating)
    {
        State.bRegenerating = false;
        bNetDirty = true;
    }

    if (UpdateAuthorityDangerRed(DeltaTime, false))
    {
        bNetDirty = true;
    }

    if (bNetDirty)
    {
        Owner->ForceNetUpdate();
    }
}

void UAKMGunShieldComponent::RefreshCachedWorldMeshes()
{
    CachedWorldMeshes.Reset();
    bWorldMeshesDirty = false;
    AActor* Owner = GetOwner();
    if (!Owner) return;

    const auto* Character = Cast<AFPSGAMECharacter>(Owner);
    const USkeletalMeshComponent* ViewMesh = Character ? Character->AKMViewmodel.Get() : nullptr;

    TInlineComponentArray<USkeletalMeshComponent*> Skels(Owner);
    for (USkeletalMeshComponent* Sk : Skels)
    {
        if (!IsValid(Sk) || Sk == ViewMesh) continue;
        if (State.bSecondary ? FindShieldGenerator(Sk) != nullptr : AKMBlackFalcon::InstalledOn(Sk))
        {
            CachedWorldMeshes.Add(Sk);
        }
    }
}

void UAKMGunShieldComponent::EnsureFirstPersonVisor(AFPSGAMECharacter* Character)
{
    if (!IsValid(Character)) return;
    UCameraComponent* Cam = Character->FirstPersonCamera.Get();
    if (!IsValid(Cam)) return;
    LazyLoadAssets();
    if (!FirstPersonShieldMeshAsset || !ShieldMaterialAsset) return;

    if (FirstPersonVisual.VisorParent.Get() != Cam || !IsValid(FirstPersonVisual.ShieldComp))
    {
        if (IsValid(FirstPersonVisual.ShieldComp))
        {
            FirstPersonVisual.ShieldComp->DestroyComponent();
        }
        FirstPersonVisual.VisorParent = Cam;
        FirstPersonVisual.bFirstPerson = true;
        FirstPersonVisual.ShieldMID = nullptr;

        UStaticMeshComponent* Comp = NewObject<UStaticMeshComponent>(Character, NAME_None, RF_Transient);
        Comp->SetupAttachment(Cam);
        Comp->ComponentTags.Add(TransientFXTag);
        Comp->ComponentTags.Add(GunShieldArcTag);
        Comp->SetStaticMesh(FirstPersonShieldMeshAsset);
        Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Comp->SetGenerateOverlapEvents(false);
        Comp->SetCanEverAffectNavigation(false);
        Comp->SetCastShadow(false);
        Comp->SetVisibleInRayTracing(false);
        Comp->bAffectDynamicIndirectLighting = false;
        Comp->bAffectDistanceFieldLighting = false;
        Comp->bReceivesDecals = false;
        Comp->SetBoundsScale(4.0f);
        Comp->SetTranslucentSortPriority(10);
        Comp->SetOnlyOwnerSee(true);
        Comp->SetOwnerNoSee(false);
        Comp->SetFirstPersonPrimitiveType(EFirstPersonPrimitiveType::None);
        Comp->RegisterComponent();
        Comp->SetRelativeTransform(FTransform::Identity);

        FirstPersonVisual.ShieldMID = Comp->CreateDynamicMaterialInstance(0, ShieldMaterialAsset);
        if (FirstPersonVisual.ShieldMID)
        {
            FirstPersonVisual.ShieldMID->SetScalarParameterValue(TEXT("IsFirstPerson"), 1.f);
            FirstPersonVisual.ShieldMID->SetScalarParameterValue(TEXT("DeployAlpha"), 0.f);
            FirstPersonVisual.ShieldMID->SetScalarParameterValue(TEXT("DangerRed"), 0.f);
        }
        Comp->SetVisibility(false);
        Comp->SetHiddenInGame(true);
        FirstPersonVisual.ShieldComp = Comp;
    }
}

void UAKMGunShieldComponent::UpdateFirstPersonCrystalSlot(USkeletalMeshComponent* ViewMesh, float CrystalCharge, float DangerRed)
{
    if (!IsValid(ViewMesh)) return;
    UStaticMeshComponent* Ext = FindBlackFalconExteriorChild(ViewMesh);
    if (Ext && FirstPersonVisual.CrystalExteriorComp.Get() != Ext)
    {
        FirstPersonVisual.CrystalExteriorComp = Ext;
        FirstPersonVisual.CrystalMID = nullptr;
        FirstPersonVisual.LastCrystalCharge = -1.f;
        FirstPersonVisual.LastCrystalDangerRed = -1.f;
        const int32 CrystalIdx = Ext->GetMaterialIndex(CrystalSlotName);
        if (CrystalIdx != INDEX_NONE)
        {
            FirstPersonVisual.CrystalMID = Ext->CreateAndSetMaterialInstanceDynamic(CrystalIdx);
        }
    }
    if (FirstPersonVisual.CrystalMID && FirstPersonVisual.CrystalExteriorComp.IsValid())
    {
        if (FMath::Abs(CrystalCharge - FirstPersonVisual.LastCrystalCharge) > 1e-3f)
        {
            FirstPersonVisual.CrystalMID->SetScalarParameterValue(TEXT("ShieldCharge"), CrystalCharge);
            FirstPersonVisual.LastCrystalCharge = CrystalCharge;
        }
        if (FMath::Abs(DangerRed - FirstPersonVisual.LastCrystalDangerRed) > 1e-3f)
        {
            FirstPersonVisual.CrystalMID->SetScalarParameterValue(TEXT("DangerRed"), DangerRed);
            FirstPersonVisual.LastCrystalDangerRed = DangerRed;
        }
    }
}

void UAKMGunShieldComponent::EnsureVisualForHost(USkeletalMeshComponent* Host, bool bFirstPerson, FAKMGunShieldVisualSlot& Slot)
{
    if (!IsValid(Host)) return;
    LazyLoadAssets();
    if (!ShieldMeshAsset || !ShieldMaterialAsset) return;

    if (Slot.HostMesh.Get() != Host || !IsValid(Slot.ShieldComp))
    {
        if (IsValid(Slot.ShieldComp))
        {
            Slot.ShieldComp->DestroyComponent();
        }
        Slot.HostMesh = Host;
        Slot.bFirstPerson = bFirstPerson;
        Slot.ShieldMID = nullptr;
        Slot.CrystalMID = nullptr;
        Slot.CrystalExteriorComp.Reset();

        UStaticMeshComponent* Comp = NewObject<UStaticMeshComponent>(Host->GetOwner(), NAME_None, RF_Transient);
        // The SD-01 arc uses its emitter sockets in absolute space. The
        // break-action receiver has no WPN_root and its barrel articulates.
        Comp->SetupAttachment(Host, State.bSecondary ? NAME_None : FName(TEXT("WPN_root")));
        Comp->ComponentTags.Add(TransientFXTag);
        Comp->ComponentTags.Add(GunShieldArcTag);
        Comp->SetStaticMesh(ShieldMeshAsset);
        Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Comp->SetGenerateOverlapEvents(false);
        Comp->SetCanEverAffectNavigation(false);
        Comp->SetCastShadow(false);
        Comp->SetVisibleInRayTracing(false);
        Comp->bAffectDynamicIndirectLighting = false;
        Comp->bAffectDistanceFieldLighting = false;
        Comp->bReceivesDecals = false;
        Comp->SetCullDistance(5000.f);
        Comp->SetOnlyOwnerSee(Host->bOnlyOwnerSee);
        Comp->SetOwnerNoSee(Host->bOwnerNoSee);
        Comp->SetFirstPersonPrimitiveType(Host->FirstPersonPrimitiveType);
        Comp->RegisterComponent();

        // Exact WPN_root scale neutralization matching AKMBodyExterior::Apply
        const FVector RootScale = State.bSecondary ? FVector::OneVector :
            Host->GetSocketTransform(TEXT("WPN_root"), RTS_Component).GetScale3D();
        Comp->SetRelativeTransform(FTransform(
            FQuat::Identity, FVector::ZeroVector, FTransform::GetSafeScaleReciprocal(RootScale)));

        Slot.ShieldMID = Comp->CreateDynamicMaterialInstance(0, ShieldMaterialAsset);
        if (State.bSecondary)
        {
            // Hosts have different root scales and barrel axes. Drive the arc
            // from the actual installed pair of sockets in world centimetres.
            Comp->SetAbsolute(true, true, true);
            Comp->SetWorldScale3D(FVector::OneVector);
        }
        if (Slot.ShieldMID)
        {
            Slot.ShieldMID->SetScalarParameterValue(TEXT("IsFirstPerson"), bFirstPerson ? 1.f : 0.f);
            Slot.ShieldMID->SetScalarParameterValue(TEXT("DeployAlpha"), 0.f);
        }
        Comp->SetVisibility(false);
        Comp->SetHiddenInGame(true);
        Slot.ShieldComp = Comp;
    }

    // Bind dynamic crystal conduit MID on the attached R6 exterior so the rifle's blue crystals pulse with the shield
    UStaticMeshComponent* Ext = FindBlackFalconExteriorChild(Host);
    if (Ext && Slot.CrystalExteriorComp.Get() != Ext)
    {
        Slot.CrystalExteriorComp = Ext;
        Slot.CrystalMID = nullptr;
        const int32 CrystalIdx = Ext->GetMaterialIndex(CrystalSlotName);
        if (CrystalIdx != INDEX_NONE)
        {
            Slot.CrystalMID = Ext->CreateAndSetMaterialInstanceDynamic(CrystalIdx);
        }
    }
}

void UAKMGunShieldComponent::PushVisualParameters(
    FAKMGunShieldVisualSlot& Slot,
    float Alpha,
    float Integrity,
    float HitFlash,
    float RegenPulse,
    float DangerRed,
    float CrystalCharge)
{
    USkeletalMeshComponent* Host = Slot.HostMesh.Get();
    if (!IsValid(Host)) return;

    if (IsValid(Slot.ShieldComp))
    {
        const bool bHostVisible = Host->IsVisible() && !Host->bHiddenInGame;
        bool bShow = bHostVisible && Alpha > 0.005f;
        if (State.bSecondary && bShow)
        {
            const UStaticMeshComponent* Module = Slot.Generator.Get();
            bShow = IsValid(Module) && Module->IsVisible() && !Module->bHiddenInGame;
            if (bShow)
            {
                const FVector Eye = Module->GetSocketLocation(TEXT("Emitter"));
                const FVector Axis = (Module->GetSocketLocation(TEXT("AimGuide")) - Eye).GetSafeNormal();
                bShow = !Axis.IsNearlyZero();
                if (bShow)
                {
                    // The R6 arc crest is 40.2 cm along its local +Y.
                    Slot.ShieldComp->SetWorldLocationAndRotation(Eye - Axis * 30.2f,
                        FRotationMatrix::MakeFromYZ(Axis, FVector::UpVector).ToQuat());
                }
            }
        }
        if (Slot.ShieldComp->bOnlyOwnerSee != Host->bOnlyOwnerSee)
        {
            Slot.ShieldComp->SetOnlyOwnerSee(Host->bOnlyOwnerSee);
        }
        if (Slot.ShieldComp->bOwnerNoSee != Host->bOwnerNoSee)
        {
            Slot.ShieldComp->SetOwnerNoSee(Host->bOwnerNoSee);
        }
        if (Slot.ShieldComp->FirstPersonPrimitiveType != Host->FirstPersonPrimitiveType)
        {
            Slot.ShieldComp->SetFirstPersonPrimitiveType(Host->FirstPersonPrimitiveType);
        }
        if (Slot.ShieldComp->IsVisible() != bShow)
        {
            Slot.ShieldComp->SetVisibility(bShow);
        }
        if (Slot.ShieldComp->bHiddenInGame == bShow)
        {
            Slot.ShieldComp->SetHiddenInGame(!bShow);
        }
        if (bShow && Slot.ShieldMID)
        {
            if (FMath::Abs(Alpha - Slot.LastAlpha) > 1e-3f) { Slot.ShieldMID->SetScalarParameterValue(TEXT("DeployAlpha"), Alpha); Slot.LastAlpha = Alpha; }
            if (FMath::Abs(Integrity - Slot.LastIntegrity) > 1e-3f) { Slot.ShieldMID->SetScalarParameterValue(TEXT("Integrity"), Integrity); Slot.LastIntegrity = Integrity; }
            if (FMath::Abs(HitFlash - Slot.LastHitFlash) > 1e-3f) { Slot.ShieldMID->SetScalarParameterValue(TEXT("HitFlash"), HitFlash); Slot.LastHitFlash = HitFlash; }
            if (FMath::Abs(RegenPulse - Slot.LastRegenPulse) > 1e-3f) { Slot.ShieldMID->SetScalarParameterValue(TEXT("RegenPulse"), RegenPulse); Slot.LastRegenPulse = RegenPulse; }
            if (FMath::Abs(DangerRed - Slot.LastDangerRed) > 1e-3f) { Slot.ShieldMID->SetScalarParameterValue(TEXT("DangerRed"), DangerRed); Slot.LastDangerRed = DangerRed; }
        }
    }

    if (Slot.CrystalMID && Slot.CrystalExteriorComp.IsValid())
    {
        if (FMath::Abs(CrystalCharge - Slot.LastCrystalCharge) > 1e-3f)
        {
            Slot.CrystalMID->SetScalarParameterValue(TEXT("ShieldCharge"), CrystalCharge);
            Slot.LastCrystalCharge = CrystalCharge;
        }
        if (FMath::Abs(DangerRed - Slot.LastCrystalDangerRed) > 1e-3f)
        {
            Slot.CrystalMID->SetScalarParameterValue(TEXT("DangerRed"), DangerRed);
            Slot.LastCrystalDangerRed = DangerRed;
        }
    }
}

void UAKMGunShieldComponent::HideAllVisuals()
{
    auto HideSlot = [](FAKMGunShieldVisualSlot& Slot)
    {
        if (IsValid(Slot.ShieldComp))
        {
            Slot.ShieldComp->SetVisibility(false);
            Slot.ShieldComp->SetHiddenInGame(true);
        }
    };
    HideSlot(FirstPersonVisual);
    for (FAKMGunShieldVisualSlot& Slot : ThirdPersonVisuals)
    {
        HideSlot(Slot);
    }
}

void UAKMGunShieldComponent::DestroyAllVisuals()
{
    if (IsValid(FirstPersonVisual.ShieldComp))
    {
        FirstPersonVisual.ShieldComp->DestroyComponent();
    }
    FirstPersonVisual = FAKMGunShieldVisualSlot{};

    for (FAKMGunShieldVisualSlot& Slot : ThirdPersonVisuals)
    {
        if (IsValid(Slot.ShieldComp))
        {
            Slot.ShieldComp->DestroyComponent();
        }
    }
    ThirdPersonVisuals.Reset();
    CachedWorldMeshes.Reset();
}

void UAKMGunShieldComponent::UpdatePresentation(float DeltaTime)
{
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
    if (bSecondaryVisual != State.bSecondary)
    {
        DestroyAllVisuals();
        bSecondaryVisual = State.bSecondary;
        bAssetsLoaded = false;
        bWorldMeshesDirty = true;
    }
    auto* Character = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Character) return;

    const bool bTargetDeploy = bAuditForceDeploy
        ? true
        : (Character->IsLocallyControlled() ? bLocalPredictedDeploy : State.bDeployed);

    // Smooth responsive ADS unfurl (~0.19s in, ~0.12s out)
    const float Speed = bTargetDeploy ? 5.6f : 8.5f;
    DeployAlpha = FMath::FInterpConstantTo(DeployAlpha, bTargetDeploy ? 1.f : 0.f, DeltaTime, Speed);
    HitFlashAlpha = bAuditForceDeploy ? AuditHitFlash : FMath::Max(0.f, HitFlashAlpha - DeltaTime * 3.4f);
    const float TargetRegen = State.bRegenerating ? 1.f : 0.f;
    RegenGlowAlpha = FMath::FInterpTo(RegenGlowAlpha, TargetRegen, DeltaTime, 6.f);

    const float TargetDangerRed = bAuditForceDeploy ? AuditDangerRed : (float(State.DangerRedByte) / 255.f);
    DisplayedDangerRed = bAuditForceDeploy
        ? AuditDangerRed
        : FMath::FInterpTo(DisplayedDangerRed, TargetDangerRed, DeltaTime, (TargetDangerRed > DisplayedDangerRed) ? 12.f : 4.5f);

    // Subtle crisp crystalline chime on ADS deploy edge (local owner only, non-spammy)
    if (Character->IsLocallyControlled() && !bAuditForceDeploy)
    {
        if (bTargetDeploy && !bWasDeployedAudio)
        {
            LazyLoadAssets();
            if (DeploySoundAsset)
            {
                UGameplayStatics::PlaySound2D(this, DeploySoundAsset, 0.24f, 1.38f);
            }
        }
        bWasDeployedAudio = bTargetDeploy;
    }

    const float Integrity = bAuditForceDeploy ? AuditIntegrity : GetDurabilityRatio();
    const float DangerRed = GetDangerRedAlpha();
    const float CrystalCharge = State.bBroken
        ? 0.28f
        : (FMath::Lerp(0.95f, 1.65f, DeployAlpha) + HitFlashAlpha * 0.85f + DangerRed * 0.40f);

    // 1P Full-Screen Camera Visor (edge-to-edge on FirstPersonCamera; hidden in F6 3P view!)
    USkeletalMeshComponent* ViewMesh = Character->AKMViewmodel.Get();
    const bool bHasBlackFalconView = IsValid(ViewMesh) && AKMBlackFalcon::InstalledOn(ViewMesh);
    UStaticMeshComponent* Generator = FindShieldGenerator(ViewMesh);
    UpdateGenerator(FirstPersonVisual, Generator, Integrity, DangerRed);
    const bool bHasShieldView = State.bSecondary ? IsValid(Generator) : bHasBlackFalconView;
    const auto* BodyComp = Character->FindComponentByClass<UFPSPlayerBodyComponent>();
    const bool bInThirdPersonView = BodyComp && BodyComp->IsThirdPersonViewEnabled();

    if (bHasBlackFalconView)
    {
        UpdateFirstPersonCrystalSlot(ViewMesh, CrystalCharge, DangerRed);
    }

    const bool bCanShow1PVisor = (Character->IsLocallyControlled() || bAuditForceDeploy)
        && !bInThirdPersonView
        && (bHasShieldView || bAuditForceDeploy)
        && DeployAlpha > 0.005f
        && (!IsValid(ViewMesh) || (ViewMesh->IsVisible() && !ViewMesh->bHiddenInGame) || bAuditForceDeploy);

    if (bCanShow1PVisor)
    {
        EnsureFirstPersonVisor(Character);
        if (IsValid(FirstPersonVisual.ShieldComp))
        {
            if (!FirstPersonVisual.ShieldComp->IsVisible()) FirstPersonVisual.ShieldComp->SetVisibility(true);
            if (FirstPersonVisual.ShieldComp->bHiddenInGame) FirstPersonVisual.ShieldComp->SetHiddenInGame(false);
            if (FirstPersonVisual.ShieldMID)
            {
                if (FMath::Abs(DeployAlpha - FirstPersonVisual.LastAlpha) > 1e-3f) { FirstPersonVisual.ShieldMID->SetScalarParameterValue(TEXT("DeployAlpha"), DeployAlpha); FirstPersonVisual.LastAlpha = DeployAlpha; }
                if (FMath::Abs(Integrity - FirstPersonVisual.LastIntegrity) > 1e-3f) { FirstPersonVisual.ShieldMID->SetScalarParameterValue(TEXT("Integrity"), Integrity); FirstPersonVisual.LastIntegrity = Integrity; }
                if (FMath::Abs(HitFlashAlpha - FirstPersonVisual.LastHitFlash) > 1e-3f) { FirstPersonVisual.ShieldMID->SetScalarParameterValue(TEXT("HitFlash"), HitFlashAlpha); FirstPersonVisual.LastHitFlash = HitFlashAlpha; }
                if (FMath::Abs(RegenGlowAlpha - FirstPersonVisual.LastRegenPulse) > 1e-3f) { FirstPersonVisual.ShieldMID->SetScalarParameterValue(TEXT("RegenPulse"), RegenGlowAlpha); FirstPersonVisual.LastRegenPulse = RegenGlowAlpha; }
                if (FMath::Abs(DangerRed - FirstPersonVisual.LastDangerRed) > 1e-3f) { FirstPersonVisual.ShieldMID->SetScalarParameterValue(TEXT("DangerRed"), DangerRed); FirstPersonVisual.LastDangerRed = DangerRed; }
            }
        }
    }
    else if (IsValid(FirstPersonVisual.ShieldComp))
    {
        if (FirstPersonVisual.ShieldComp->IsVisible()) FirstPersonVisual.ShieldComp->SetVisibility(false);
        if (!FirstPersonVisual.ShieldComp->bHiddenInGame) FirstPersonVisual.ShieldComp->SetHiddenInGame(true);
    }

    // 3P / Multiplayer World Weapon visuals — only rescan when dirty or missing while equipped
    const float NowSec = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;
    if (bWorldMeshesDirty || (CachedWorldMeshes.IsEmpty() && State.bEquipped && NowSec >= NextWorldMeshScanTime))
    {
        RefreshCachedWorldMeshes();
        NextWorldMeshScanTime = NowSec + 0.85f;
    }

    for (int32 i = ThirdPersonVisuals.Num() - 1; i >= 0; --i)
    {
        USkeletalMeshComponent* H = ThirdPersonVisuals[i].HostMesh.Get();
        if (!IsValid(H) || (State.bSecondary ? !FindShieldGenerator(H) : !AKMBlackFalcon::InstalledOn(H)))
        {
            if (IsValid(ThirdPersonVisuals[i].ShieldComp))
            {
                ThirdPersonVisuals[i].ShieldComp->DestroyComponent();
            }
            ThirdPersonVisuals.RemoveAtSwap(i);
        }
    }

    for (const TWeakObjectPtr<USkeletalMeshComponent>& WeakHost : CachedWorldMeshes)
    {
        USkeletalMeshComponent* Host = WeakHost.Get();
        if (!IsValid(Host)) continue;
        FAKMGunShieldVisualSlot* Found = nullptr;
        for (FAKMGunShieldVisualSlot& Entry : ThirdPersonVisuals)
        {
            if (Entry.HostMesh.Get() == Host)
            {
                Found = &Entry;
                break;
            }
        }
        if (!Found)
        {
            Found = &ThirdPersonVisuals.AddDefaulted_GetRef();
        }
        UStaticMeshComponent* WorldGenerator = FindShieldGenerator(Host);
        if (State.bSecondary && !WorldGenerator) { bWorldMeshesDirty = true; continue; }
        EnsureVisualForHost(Host, false, *Found);
        UpdateGenerator(*Found, WorldGenerator, Integrity, DangerRed);
        PushVisualParameters(*Found, DeployAlpha, Integrity, HitFlashAlpha, RegenGlowAlpha, DangerRed, CrystalCharge);
    }
}

void UAKMGunShieldComponent::SetAuditForceDeploy(bool bEnable, float InIntegrity, float InHitFlash, float InDangerRed)
{
    bAuditForceDeploy = bEnable;
    AuditIntegrity = FMath::Clamp(InIntegrity, 0.f, 1.f);
    AuditHitFlash = FMath::Clamp(InHitFlash, 0.f, 1.f);
    AuditDangerRed = FMath::Clamp(InDangerRed, 0.f, 1.f);
    if (bEnable)
    {
        DeployAlpha = 1.f;
        HitFlashAlpha = AuditHitFlash;
        DisplayedDangerRed = AuditDangerRed;
        SetComponentTickEnabled(true);
        UpdatePresentation(0.016f);
    }
    else
    {
        DeployAlpha = 0.f;
        DisplayedDangerRed = 0.f;
        HideAllVisuals();
    }
}

void UAKMGunShieldComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    AActor* Owner = GetOwner();
    if (!Owner) return;

    const auto* Character = Cast<AFPSGAMECharacter>(Owner);
    if (Character && Character->IsLocallyControlled())
    {
        const bool bWants = ComputeLocalWantsDeploy();
        bLocalPredictedDeploy = bWants;
        if (bWants != bLastSentADS)
        {
            bLastSentADS = bWants;
            if (Owner->HasAuthority())
            {
                bServerADSHeld = bWants;
            }
            else
            {
                ServerSetADSState(EquippedInstance, bWants);
            }
        }
    }

    if (Owner->HasAuthority())
    {
        TickAuthority(DeltaTime);
    }

    UpdatePresentation(DeltaTime);

    const bool bStowedRecharging = Owner->HasAuthority() && !State.Instance.IsEmpty()
        && State.CurrentHP < State.MaxHP && State.MaxHP > 0.f;
    if (!State.bEquipped && !bStowedRecharging && DeployAlpha <= 0.005f && HitFlashAlpha <= 0.005f
        && DisplayedDangerRed <= 0.005f && HitStress <= 0.005f && State.DangerRedByte == 0 && !bAuditForceDeploy)
    {
        SetComponentTickEnabled(false);
    }
    else
    {
        const bool bNeedsFullRate = bAuditForceDeploy || State.bDeployed || bLocalPredictedDeploy
            || DeployAlpha > 0.005f || HitFlashAlpha > 0.005f || State.bRegenerating || State.bBroken
            || HitStress > 0.005f || DisplayedDangerRed > 0.005f || (Character && Character->IsLocallyControlled() && State.bEquipped);
        const bool bDedicated = (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer());
        PrimaryComponentTick.TickInterval = (bDedicated && !State.bBroken && !State.bRegenerating && HitStress <= 0.005f)
            ? 0.20f : (bNeedsFullRate ? 0.f : 0.25f);
    }
}

void UAKMGunShieldComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    DestroyAllVisuals();
    Super::EndPlay(EndPlayReason);
}
