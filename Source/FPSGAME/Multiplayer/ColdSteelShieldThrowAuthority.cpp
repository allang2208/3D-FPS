#include "ColdSteelPlayerState.h"
#include "../FPSGAMECharacter.h"
#include "../Weapons/Shield/AvengerShieldProjectile.h"
#include "../Weapons/Shield/ShieldThrowTargeting.h"
#include "../Weapons/Shield/OffhandShieldComponent.h"
#include "../Weapons/MeleeGuardComponent.h"
#include "../Movement/PlayerGuardBreakComponent.h"
#include "../Movement/HorseRiderComponent.h"
#include "../Movement/StableRidingHorse.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/BoundCongregateCaptureComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Skills/LightningHasteSpeed.h"
#include "../Skills/ShieldThrowTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Camera/CameraComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"

uint32 AColdSteelPlayerState::RequestShieldThrow(const FString& ShieldId, const FVector& AimOrigin, const FVector& AimDir)
{
    if (HasAuthority() || !GetPawn() || ShieldId.IsEmpty()) return 0;
    if (!++ShieldThrowSequence) ++ShieldThrowSequence;
    ServerShieldThrow(ShieldThrowSequence, GetPawn(), ShieldId, AimOrigin, AimDir.GetSafeNormal(SMALL_NUMBER, FVector::ForwardVector));
    return ShieldThrowSequence;
}

bool AColdSteelPlayerState::IsServerShieldThrowActive(const APawn* Pawn) const
{
    if (!HasAuthority() || !ShieldThrowActiveSequence || !Pawn || ShieldThrowPawn.Get() != Pawn)
        return false;
    if (bShieldThrowSpawned && !ServerShieldThrowProjectile.IsValid())
        return false;
    return GetWorld() && GetWorld()->GetTimeSeconds() < ShieldThrowTimeoutAt;
}

bool AColdSteelPlayerState::OwnsServerShieldThrow(const AAvengerShieldProjectile* Projectile, const APawn* Pawn) const
{
    return Projectile && Pawn == GetPawn() && IsServerShieldThrowActive(Pawn)
        && ServerShieldThrowProjectile.Get() == Projectile && ShadowModel && ShadowModel == ShieldThrowRewardModel;
}

void AColdSteelPlayerState::SendShieldThrowEvent(const AAvengerShieldProjectile* Projectile, uint8 Kind,
    const FVector& Pos, int32 Hits, int32 Kills)
{
    if (OwnsServerShieldThrow(Projectile, GetPawn()))
        ClientShieldThrowEvent(ShieldThrowActiveSequence, GetPawn(), Kind, Pos, Hits, Kills);
}

void AColdSteelPlayerState::SyncShieldThrowReturnRewards(float PistolReloadFraction)
{
    if (!HasAuthority() || !ShadowModel || ShadowModel != ShieldThrowRewardModel
        || !ShieldThrowActiveSequence || ShieldThrowPawn.Get() != GetPawn()) return;
    auto* Pawn = Cast<AFPSGAMECharacter>(GetPawn());
    if (!Pawn || Pawn->IsLocallyControlled()) return;
    if (PistolReloadFraction > 0.f)
    {
        // As for a regular server reload, publish the pouch debit and magazine
        // credit together. A shield catch must not trigger the slide reload cue.
        const auto Before = ShadowModel->Current.AmmoPouch;
        if (ShadowModel->TopOffShieldThrowPistolMagazine(PistolReloadFraction) > 0)
        {
            RecordPistolPouchChange(Before);
            RefreshPistolAmmoCounters(Pawn, ShadowModel, true);
            SendPistolAmmo(false);
        }
    }
    const auto* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
    const double Clock = GS ? GS->GetServerWorldTimeSeconds() : (GetWorld() ? GetWorld()->GetTimeSeconds() : 0.);
    const auto State = ShadowModel->Snapshot();
    const uint32 Seq = ShieldThrowActiveSequence;
    if (Seq)
    {
        ClientShieldThrowResult(Seq, Pawn, true, State.UppercutStaminaSpent,
            State.ShieldThrowCooldown, State.ShieldThrowCooldownDuration,
            State.ShieldSlamCooldown, State.ShieldSlamCooldownDuration,
            State.ShieldChargeCooldown, State.ShieldChargeCooldownDuration,
            State.OathStaminaRestored, State.MartialCooldownRevision, Clock);
    }
    bServerDirty = true;
}

void AColdSteelPlayerState::NotifyServerShieldThrowEnded(const AAvengerShieldProjectile* Projectile, bool bCancelled)
{
    if (!HasAuthority() || !ShieldThrowActiveSequence || !Projectile
        || ServerShieldThrowProjectile.Get(true) != Projectile)
        return;
    if (bCancelled && ShieldThrowPawn.IsValid())
        ClientShieldThrowEvent(ShieldThrowActiveSequence, ShieldThrowPawn.Get(), 6, FVector::ZeroVector, 0, 0);
    bServerDirty = true;
    ShieldThrowActiveSequence = 0;
    bShieldThrowSpawned = false;
    ShieldThrowReleaseAt = 0.;
    ShieldThrowTimeoutAt = 0.;
    ShieldThrowPawn.Reset();
    ShieldThrowRewardModel = nullptr;
    ShieldThrowItemId.Reset();
    ShieldThrowMeshPath.Reset();
    ServerShieldThrowProjectile.Reset();
}

void AColdSteelPlayerState::ClearServerShieldThrow(bool bDestroyProjectile)
{
    if (bDestroyProjectile)
    {
        if (AAvengerShieldProjectile* Proj = ServerShieldThrowProjectile.Get(); IsValid(Proj) && Proj->HasAuthority())
        {
            Proj->CancelSilently();
        }
    }
    // If no projectile was spawned (or it already vanished), there is no cancellation callback.
    if (ShieldThrowActiveSequence && ShieldThrowPawn.IsValid())
        ClientShieldThrowEvent(ShieldThrowActiveSequence, ShieldThrowPawn.Get(), 6, FVector::ZeroVector, 0, 0);
    ShieldThrowActiveSequence = 0;
    bShieldThrowSpawned = false;
    ShieldThrowReleaseAt = 0.;
    ShieldThrowTimeoutAt = 0.;
    ShieldThrowPawn.Reset();
    ShieldThrowRewardModel = nullptr;
    ShieldThrowItemId.Reset();
    ShieldThrowMeshPath.Reset();
    ServerShieldThrowProjectile.Reset();
}

void AColdSteelPlayerState::TickShieldThrow()
{
    if (!HasAuthority() || !ShieldThrowActiveSequence) return;
    UWorld* World = GetWorld();
    if (!World) return;

    auto* Pawn = Cast<AFPSGAMECharacter>(ShieldThrowPawn.Get());
    const auto* Health = Pawn ? Pawn->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
    const FColdSteelItem* ActiveShield = ShadowModel ? ShadowModel->ActiveShield() : nullptr;
    const double Now = World->GetTimeSeconds();

    if (!Pawn || Pawn != GetPawn() || !ShadowModel || ShadowModel != ShieldThrowRewardModel
        || Pawn->GetNetShadowProfile() != ShadowModel || ShadowModel->RuntimePawn() != Pawn
        || !Health || Health->IsDead()
        || !ActiveShield || ActiveShield->InstanceId != ShieldThrowItemId
        || Now >= ShieldThrowTimeoutAt)
    {
        ClearServerShieldThrow(true);
        return;
    }

    if (!bShieldThrowSpawned && Now >= ShieldThrowReleaseAt)
    {
        bShieldThrowSpawned = true;
        const FVector ServerEye = Pawn->GetPawnViewLocation();
        FVector AimOrigin = ServerEye;
        if (FVector::DistSquared(ServerEye, ShieldThrowAimOrigin) <= FMath::Square(150.f))
        {
            // Preserve the reported eye only on the same side of solid cover.
            const FVector SafeEye = ShieldThrowTargeting::SafeLaunch(World, Pawn, ServerEye, ShieldThrowAimOrigin);
            if (SafeEye.Equals(ShieldThrowAimOrigin, 0.1f)) AimOrigin = ShieldThrowAimOrigin;
        }
        const FVector AimDir = ShieldThrowAimDir.GetSafeNormal(SMALL_NUMBER, Pawn->GetControlRotation().Vector());
        const FQuat ViewQ = FRotationMatrix::MakeFromX(AimDir).ToQuat();
        const AActor* RiderMount = UHorseRiderComponent::MountOf(Pawn);
        const FVector SpawnLoc = ShieldThrowTargeting::SafeLaunch(World, Pawn, AimOrigin,
            AimOrigin + ViewQ.RotateVector(FVector(50.f, -3.5f, -20.5f)));
        const FVector DesiredBoss = ViewQ.RotateVector(FVector(0.32f, -0.20f, 0.93f)).GetSafeNormal();
        const FVector DesiredUp = ViewQ.RotateVector(FVector(-0.92f, 0.08f, 0.38f)).GetSafeNormal();
        const FQuat SpawnRot = FRotationMatrix::MakeFromXZ(DesiredBoss, DesiredUp).ToQuat();
        const FTransform SpawnTf(SpawnRot, SpawnLoc, FVector::OneVector);

        FVector AimTarget = AimOrigin + AimDir * ServerShieldThrowCast.RangeCM;
        FCollisionQueryParams AimQuery(SCENE_QUERY_STAT(ServerShieldThrowCrosshair), true, Pawn);
        if (RiderMount) AimQuery.AddIgnoredActor(RiderMount);
        FHitResult AimHit;
        if (World->LineTraceSingleByChannel(AimHit, AimOrigin, AimTarget, ECC_Visibility, AimQuery) && AimHit.Distance > 160.f)
        {
            AimTarget = AimHit.ImpactPoint;
        }
        const FVector LaunchDir = (AimTarget - SpawnLoc).GetSafeNormal(SMALL_NUMBER, AimDir);

        FActorSpawnParameters Params;
        Params.Owner = Pawn;
        Params.Instigator = Pawn;
        Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        if (AAvengerShieldProjectile* Proj = World->SpawnActor<AAvengerShieldProjectile>(
            AAvengerShieldProjectile::StaticClass(), SpawnTf, Params))
        {
            Proj->InitializeThrow(Pawn, ShadowModel, ServerShieldThrowCast, SpawnTf, LaunchDir, ShieldThrowMeshPath);
            ServerShieldThrowProjectile = Proj;
        }
        else
        {
            ClearServerShieldThrow(false);
        }
        return;
    }

    if (bShieldThrowSpawned && !ServerShieldThrowProjectile.IsValid())
    {
        ClearServerShieldThrow(false);
    }
}

void AColdSteelPlayerState::ServerShieldThrow_Implementation(uint32 Sequence, APawn* ActionPawn,
    const FString& ShieldId, FVector_NetQuantize AimOrigin, FVector_NetQuantizeNormal AimDir)
{
    if (!HasAuthority()) return;
    if (!Sequence || static_cast<int32>(Sequence - ShieldThrowReceivedSequence) <= 0) return;
    ShieldThrowReceivedSequence = Sequence;
    TickShieldThrow();

    auto* Pawn = Cast<AFPSGAMECharacter>(GetPawn());
    const auto* Health = Pawn ? Pawn->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
    const auto* Status = Pawn ? Pawn->FindComponentByClass<UCombatStatusFormula>() : nullptr;
    auto* Guard = UMeleeGuardComponent::Find(Pawn);
    const auto* Broken = Pawn ? Pawn->FindComponentByClass<UPlayerGuardBreakComponent>() : nullptr;
    const auto* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
    const double Clock = GS ? GS->GetServerWorldTimeSeconds() : (GetWorld() ? GetWorld()->GetTimeSeconds() : 0.);

    const auto Reply = [&](bool Accepted)
    {
        const auto State = ShadowModel ? ShadowModel->Snapshot() : FColdSteelProfile();
        ClientShieldThrowResult(Sequence, ActionPawn, Accepted, State.UppercutStaminaSpent,
            State.ShieldThrowCooldown, State.ShieldThrowCooldownDuration,
            State.ShieldSlamCooldown, State.ShieldSlamCooldownDuration,
            State.ShieldChargeCooldown, State.ShieldChargeCooldownDuration,
            State.OathStaminaRestored, State.MartialCooldownRevision, Clock);
    };

    const FColdSteelItem* ActiveShield = ShadowModel ? ShadowModel->ActiveShield() : nullptr;
    const bool bHoldingStaff = ShadowModel && ShadowModel->HasEquippedStaff();
    const bool bLeftSpellBusy = !bHoldingStaff && (!PendingCastSkill.IsNone() || (Pawn && Pawn->IsCastBlockingLeftHandAction()));
    const bool bPistolReloading = [&]()
    {
        for (const auto& Pair : PistolReloads)
            if (Pair.Value.Active && Pair.Value.Pawn.Get() == Pawn) return true;
        return false;
    }();
    if (IsServerShieldThrowActive(Pawn) || ShieldChargeActiveSequence
        || !Pawn || Pawn != ActionPawn || !ShadowModel
        || Pawn->GetNetShadowProfile() != ShadowModel || ShadowModel->RuntimePawn() != Pawn
        || AimOrigin.ContainsNaN() || AimDir.ContainsNaN() || AimDir.IsNearlyZero()
        || !ActiveShield || ActiveShield->InstanceId != ShieldId
        || !Health || Health->IsDead() || ShadowModel->ActiveProductionTool()
        || UHorseRiderComponent::UsesSaddleHands(Pawn) || Pawn->IsTraversing() || Pawn->IsDodging() || Pawn->IsSliding()
        || HasAuthorityConsumableReservation(Pawn) || bLeftSpellBusy || bPistolReloading
        || UBoundCongregateCaptureComponent::IsCaptured(Pawn)
        || (Status && Status->BlocksMovement())
        || (Broken && Broken->IsActive()))
    {
        Reply(false);
        return;
    }

    const FString MeshPath = ColdSteelInventory::Text(*ActiveShield, TEXT("world_mesh"));
    const FShieldThrowCast Cast = ShadowModel->ShieldThrowStats();
    if (!ShadowModel->CommitShieldThrowCast(Cast))
    {
        Reply(false);
        return;
    }

    if (Guard && Guard->IsShieldGuard())
        Guard->ClearGuard();

    const float Rate = FMath::Max(0.05f, LightningHaste::ActionSpeed(Pawn));
    const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.;
    ShieldThrowActiveSequence = Sequence;
    ShieldThrowPawn = Pawn;
    ShieldThrowRewardModel = ShadowModel;
    ShieldThrowItemId = ShieldId;
    ShieldThrowMeshPath = MeshPath;
    ServerShieldThrowCast = Cast;
    ShieldThrowAimOrigin = FVector(AimOrigin);
    ShieldThrowAimDir = FVector(AimDir).GetSafeNormal(SMALL_NUMBER, Pawn->GetControlRotation().Vector());
    ShieldThrowReleaseAt = Now + double(ShieldThrow::ThrowReleaseSeconds) / double(Rate);
    ShieldThrowTimeoutAt = ShieldThrowReleaseAt + double(ShieldThrow::MaxFlightSeconds) + 1.0;
    bShieldThrowSpawned = false;
    ServerShieldThrowProjectile.Reset();
    bServerDirty = true;

    Reply(true);
}

void AColdSteelPlayerState::ClientShieldThrowResult_Implementation(uint32 Sequence, APawn* ActionPawn, bool Accepted,
    double TotalSpent, float Cooldown, float Duration, float SlamCooldown, float SlamDuration,
    float ChargeCooldown, float ChargeDuration, double OathStaminaRestored, int64 Revision, double ServerAt)
{
    if (HasAuthority() || !Sequence || static_cast<int32>(Sequence - ShieldThrowReceiptSequence) < 0) return;
    auto* Pawn = Cast<AFPSGAMECharacter>(GetPawn());
    if (!Pawn || Pawn != ActionPawn || !Pawn->IsLocallyControlled()) return;
    ShieldThrowReceiptSequence = Sequence;
    auto* Model = GetGameInstance() ? GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr;
    if (Model)
    {
        Model->ApplyShieldThrowReceipt(Accepted ? TotalSpent : 0., Cooldown, Duration, Revision, ServerAt);
        if (Accepted)
        {
            Model->ApplyShieldSlamReceipt(0., SlamCooldown, SlamDuration, Revision, ServerAt);
            Model->ApplyShieldChargeReceipt(0., ChargeCooldown, ChargeDuration, Revision, ServerAt);
            if (OathStaminaRestored > 0.)
                Model->ApplyOathRefundReceipt(OathStaminaRestored);
        }
    }
    auto* Shield = UOffhandShieldComponent::Find(Pawn);
    if (!Accepted && Sequence == ShieldThrowSequence)
    {
        if (Shield && Shield->IsShieldThrowActive()) Shield->NotifyShieldThrowServerResult(false);
        if (Model) Model->PostNotice(TEXT("复仇飞盾未执行"), TEXT("服务器体力、冷却或盾牌状态不满足条件"));
    }
}

void AColdSteelPlayerState::ClientShieldThrowEvent_Implementation(uint32 Sequence, APawn* ActionPawn,
    uint8 EventKind, FVector_NetQuantize WorldPos, int32 HitCount, int32 KillCount)
{
    if (HasAuthority() || !Sequence || Sequence != ShieldThrowSequence || ActionPawn != GetPawn()) return;
    auto* Pawn = Cast<AFPSGAMECharacter>(GetPawn());
    if (!Pawn || !Pawn->IsLocallyControlled()) return;
    if (auto* Shield = UOffhandShieldComponent::Find(Pawn))
    {
        Shield->HandleShieldThrowServerEvent(EventKind, FVector(WorldPos), HitCount, KillCount);
    }
}
