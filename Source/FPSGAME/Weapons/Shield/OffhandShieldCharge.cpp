#include "OffhandShieldComponent.h"
#include "OffhandShieldAssets.h"
#include "ShieldAudioSubsystem.h"
#include "ShieldImpactFXSubsystem.h"
#include "../MeleeGuardComponent.h"
#include "../FPSMeleeLightningComponent.h"
#include "../../FPSGAMECharacter.h"
#include "../../Characters/FPSPlayerBodyComponent.h"
#include "../../Dungeons/WardBreakableGlass.h"
#include "../../Monsters/MonsterCombatComponent.h"
#include "../../Monsters/MonsterCoreStats.h"
#include "../../Monsters/FPSCombatHealthComponent.h"
#include "../../Monsters/BoundCongregateCaptureComponent.h"
#include "../../Movement/FPSCharacterMovementComponent.h"
#include "../../Movement/FPSMeleeMoveRequest.h"
#include "../../Movement/PlayerGuardBreakComponent.h"
#include "../../Combat/CombatStatusFormula.h"
#include "../../Multiplayer/ColdSteelPlayerState.h"
#include "../../Skills/ColdSteelSkillRules.h"
#include "../../Skills/IceWallLandingCameraShake.h"
#include "../../Skills/LightningHasteSpeed.h"
#include "../../Skills/MagicOcclusion.h"
#include "../../Skills/MeleeToughnessTuning.h"
#include "../../Skills/ShieldChargeTypes.h"
#include "../../UI/ColdSteelStatusModel.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"

namespace
{
bool IsSolidWallBlockerForShieldCharge(const AActor* Actor)
{
    if (!Actor) return false;
    // Village defense walls & gates inherit APawn with BlockAll masonry; treat them as solid walls.
    if (Actor->ActorHasTag(TEXT("VillageDefense"))) return true;
    if (Actor->IsA<ACharacter>() || Actor->FindComponentByClass<UMonsterCombatComponent>() != nullptr) return false;
    if (Actor->IsA<APawn>())
    {
        if (const auto* RootPrim = Cast<UPrimitiveComponent>(Actor->GetRootComponent()))
            return RootPrim->GetCollisionObjectType() != ECC_Pawn;
        return false;
    }
    return true;
}

bool IsBossOrLordActor(const AActor* Actor)
{
    if (!Actor) return false;
    FMonsterCoreStats Stats;
    return MonsterCoreStats::Get(Actor, Stats)
        && (Stats.Rank == EMonsterRank::Boss || Stats.Rank == EMonsterRank::Lord);
}

bool ResolveShieldChargeTarget(UWorld* World, AFPSGAMECharacter* Pawn, const FVector& SegStart, const FVector& SegEnd,
    const FVector& ChargeDir2D, float HalfWidthCM, AActor* Target, const FCollisionQueryParams& OcclusionQuery,
    FHitResult& OutHit, float& OutAlongDist)
{
    if (!World || !Pawn || !IsValid(Target) || Target == Pawn) return false;
    if (Target->ActorHasTag(TEXT("Friendly"))) return false;
    auto* Combat = Target->FindComponentByClass<UMonsterCombatComponent>();
    if (!Combat || Combat->IsDead() || !UFPSMeleeLightningComponent::IsEnemy(Target, Pawn)) return false;

    const FVector TargetLoc = Target->GetActorLocation();
    float TargetRadius = 34.f;
    float TargetHalfHeight = 88.f;
    if (const auto* Cap = Target->FindComponentByClass<UCapsuleComponent>())
    {
        TargetRadius = Cap->GetScaledCapsuleRadius();
        TargetHalfHeight = Cap->GetScaledCapsuleHalfHeight();
    }

    // Extend sweep slightly behind start (-15 cm) and ahead of capsule (+48 cm leading iron-boss face)
    // so point-blank enemies and wide Boss/Lord capsules pressed flush against the buckler never slip past.
    const FVector A2D = FVector(SegStart.X, SegStart.Y, 0.f) - ChargeDir2D * 15.f;
    const FVector B2D = FVector(SegEnd.X, SegEnd.Y, 0.f) + ChargeDir2D * 48.f;
    const FVector P2D(TargetLoc.X, TargetLoc.Y, 0.f);
    const FVector Seg = B2D - A2D;
    const float SegLenSq = Seg.SizeSquared();
    const float T = SegLenSq > SMALL_NUMBER ? FMath::Clamp(FVector::DotProduct(P2D - A2D, Seg) / SegLenSq, 0.f, 1.f) : 0.f;
    const FVector Closest = A2D + Seg * T;
    const float LateralDist = FVector::Dist2D(P2D, Closest);
    if (LateralDist > HalfWidthCM + TargetRadius) return false;

    const float SegZAtClosest = static_cast<float>(FMath::Lerp(SegStart.Z, SegEnd.Z, static_cast<double>(T)));
    const float DZ = TargetLoc.Z - SegZAtClosest;
    if (DZ + TargetHalfHeight < ShieldCharge::VerticalMinOffsetCM
        || DZ - TargetHalfHeight > ShieldCharge::VerticalMaxOffsetCM)
        return false;

    // Must be in front of or abreast of the launch point.
    const float Along = FVector::DotProduct(P2D - FVector(SegStart.X, SegStart.Y, 0.f), ChargeDir2D);
    if (Along < -(TargetRadius + 24.f)) return false;

    const FVector ProbeOrigin(Closest.X, Closest.Y, SegZAtClosest + 44.f);
    if (!MagicOcclusion::HasExposure(World, Target, ProbeOrigin, OcclusionQuery, Pawn)) return false;

    const FVector ImpactDir = (P2D - Closest).SizeSquared() > 4.f
        ? ((P2D - Closest).GetSafeNormal2D() * 0.35f + ChargeDir2D * 0.65f).GetSafeNormal2D()
        : ChargeDir2D;
    const FVector ImpactPoint = TargetLoc - ImpactDir * FMath::Min(FVector::Dist2D(TargetLoc, ProbeOrigin), TargetRadius);
    OutHit = FHitResult(Target, Target->FindComponentByClass<UPrimitiveComponent>(), ImpactPoint, -ImpactDir);
    OutHit.bBlockingHit = true;
    OutHit.Location = ImpactPoint;
    OutHit.TraceStart = ProbeOrigin;
    OutHit.TraceEnd = TargetLoc;
    OutAlongDist = Along;
    return true;
}

FVector ComputeShieldChargePartingDirection(const FVector& PlayerLoc, const FVector& TargetLoc, const FVector& ChargeDir2D)
{
    const FVector Right2D = FVector::CrossProduct(FVector::UpVector, ChargeDir2D).GetSafeNormal2D();
    const FVector Rel2D(TargetLoc.X - PlayerLoc.X, TargetLoc.Y - PlayerLoc.Y, 0.f);
    const float SideProj = FVector::DotProduct(Rel2D, Right2D);
    const float SideSign = FMath::Abs(SideProj) > 6.f ? FMath::Sign(SideProj) : 1.f;
    // Forward-dominant bull-rush impact + subtle outward parting angle so plowed enemies clear the lane cleanly.
    return (ChargeDir2D * 0.92f + Right2D * (0.28f * SideSign)).GetSafeNormal2D(SMALL_NUMBER, ChargeDir2D);
}
}

bool UOffhandShieldComponent::IsShieldChargeMovementLocked() const
{
    return bChargeActive && ChargeAge < ShieldCharge::MoveLockEndSeconds;
}

bool UOffhandShieldComponent::IsShieldChargeBracing() const
{
    // Active from frame 0 through kinetic arrest end (zero vulnerability gap on cast start!).
    return bChargeActive && ChargeAge >= 0.f && ChargeAge <= ShieldCharge::ArrestEndSeconds;
}

float UOffhandShieldComponent::GetShieldChargeDamageReduction() const
{
    return IsShieldChargeBracing() ? FMath::Clamp(ChargeDamageReduction, 0.f, 1.f) : 0.f;
}

float UOffhandShieldComponent::GetShieldChargeGuardHalfAngleDegrees() const
{
    return IsShieldChargeBracing() ? FMath::Clamp(ChargeGuardHalfAngleDegrees, 70.f, 180.f) : 70.f;
}

bool UOffhandShieldComponent::IsShieldChargeSlowImmune() const
{
    return IsShieldChargeBracing() && bChargeSlowImmune;
}

void UOffhandShieldComponent::NotifyShieldChargeBlockedHit(bool bFullImmune)
{
    if (!bChargeActive) return;
    ChargeBlockRecoilAge = 0.f;
    UWorld* World = GetWorld();
    if (auto* ShieldAudio = World ? World->GetSubsystem<UShieldAudioSubsystem>() : nullptr)
    {
        const AActor* OwnerActor = GetOwner();
        ShieldAudio->PlayCue(OwnerActor, EShieldAudioCue::ParryTrigger,
            OwnerActor ? OwnerActor->GetActorLocation() : FVector::ZeroVector,
            false, bFullImmune ? 1.0f : 0.82f, bFullImmune ? 1.02f : 0.96f);
    }
}

void UOffhandShieldComponent::HandleAuthoritativeShieldChargeBlock(const AActor* Attacker)
{
    if (!bChargeActive || ChargeCastSnapshot.CounterShockMaxStacks <= 0) return;
    auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Pawn || !Pawn->HasAuthority()) return;
    if (ChargeCounterStacks >= ChargeCastSnapshot.CounterShockMaxStacks) return;

    ++ChargeCounterStacks;
    UColdSteelStatusModel* ActiveModel = Model.Get();
    if (!ActiveModel && Pawn->GetGameInstance())
        ActiveModel = Pawn->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (ActiveModel)
    {
        ExecuteAuthoritativeShieldChargeCounterShock(Pawn, ActiveModel, Pawn->GetActorLocation(), ChargeCastSnapshot, true);
    }
}

FString UOffhandShieldComponent::ShieldChargeStatusText() const
{
    if (!bEquipped) return TEXT("需装备盾牌");
    if (IsShieldThrowActive()) return TEXT("盾牌未归手");
    const auto* ActiveModel = Model.Get();
    if (!ActiveModel && GetOwner() && GetOwner()->GetGameInstance())
        ActiveModel = GetOwner()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (!ActiveModel || !ActiveModel->IsSkillLearned(ShieldCharge::SkillId)) return TEXT("未习得");
    if (ActiveModel->ShieldChargeCooldown() > 0.f) return TEXT("冷却中");
    const auto Cast = ActiveModel->ShieldChargeStats();
    if (!ActiveModel->CanSpendStamina(Cast.StaminaCost)) return TEXT("体力不足");
    return FString();
}

void UOffhandShieldComponent::GetShieldChargeCameraMotion(FVector& OutLoc, FRotator& OutRot, float& OutFOV) const
{
    OutLoc = FVector::ZeroVector;
    OutRot = FRotator::ZeroRotator;
    OutFOV = 0.f;
    if (!bChargeActive) return;
    ShieldCharge::SampleCamera(ChargeAge, ChargeImpactAge, ChargeImpactStrength, bChargeArrestImpact,
        ChargeMissBrakeAge, OutLoc, OutRot, OutFOV, ChargeHitStopDuration);
}

void UOffhandShieldComponent::PlayShieldChargeAudio(uint8 CueKind, const FVector& CuePos, int32 HitCount) const
{
    UWorld* World = GetWorld();
    auto* ShieldAudio = World ? World->GetSubsystem<UShieldAudioSubsystem>() : nullptr;
    if (!ShieldAudio) return;

    const AActor* OwnerActor = GetOwner();
    if (CueKind == 5)
    {
        // Prepared Guard-Brace stage (0.00-0.20 s): muffled heavy gear & shield lock across chest.
        ShieldAudio->PlayCue(OwnerActor, EShieldAudioCue::GuardBrace, CuePos, true, 0.90f, 1.0f);
        return;
    }
    if (CueKind == 0)
    {
        // Explosive boot-stomp & low rush launch air.
        ShieldAudio->PlayCue(OwnerActor, EShieldAudioCue::ChargeLaunch, CuePos, true, 1.0f, 1.0f);
        return;
    }
    if (CueKind == 1)
    {
        // Normal / Elite plow-through body ram (escalates cleanly with stacked targets).
        const float Gain = FMath::Lerp(1.0f, 1.18f, FMath::Clamp(float(HitCount - 1) / 3.f, 0.f, 1.f));
        ShieldAudio->PlayCue(OwnerActor, EShieldAudioCue::ChargeImpact, CuePos, false, Gain, 1.0f);
        return;
    }
    if (CueKind == 2)
    {
        // Boss / Lord hard arrest slam.
        ShieldAudio->PlayCue(OwnerActor, EShieldAudioCue::WallBossStop, CuePos, false, 1.12f, 0.98f);
        return;
    }
    if (CueKind == 4)
    {
        // Terminal gravel skid brake stop.
        ShieldAudio->PlayCue(OwnerActor, EShieldAudioCue::ChargeBrake, CuePos, true, 0.95f, 1.0f);
        return;
    }
    // CueKind == 3: solid wall arrest slam.
    ShieldAudio->PlayCue(OwnerActor, EShieldAudioCue::WallBossStop, CuePos, false, 1.0f, 1.0f);
}

bool UOffhandShieldComponent::BeginShieldCharge()
{
    auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Pawn || !bEquipped || bChargeActive || bSlamActive || IsShieldThrowActive() || !CanOperateLeftHand()) return false;
    if (!Animations.Contains(OffhandShieldAssets::ClipCharge)) return false;

    auto* Move = Cast<UFPSCharacterMovementComponent>(Pawn->GetCharacterMovement());
    if (!Move || !Move->IsMovingOnGround() || Move->IsDodging()) return false;

    UColdSteelStatusModel* ActiveModel = Model.Get();
    if (!ActiveModel && Pawn->GetGameInstance())
        ActiveModel = Pawn->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (!ActiveModel || !ActiveModel->IsSkillLearned(ShieldCharge::SkillId))
    {
        if (ActiveModel) ActiveModel->PostNotice(TEXT("尚未习得盾牌冲撞"), TEXT("按 P 打开技能树，在盾牌系学习"));
        return false;
    }
    if (ActiveModel->ShieldChargeCooldown() > 0.f) return false;
    if (UBoundCongregateCaptureComponent::IsCaptured(Pawn)) return false;
    if (const auto* Broken = Pawn->FindComponentByClass<UPlayerGuardBreakComponent>(); Broken && Broken->IsActive()) return false;
    if (const auto* Status = Pawn->FindComponentByClass<UCombatStatusFormula>(); Status && Status->BlocksMovement()) return false;
    if (const auto* Health = Pawn->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead()) return false;
    if (Pawn->IsCastBlockingLeftHandAction()) return false;
    if (!Pawn->CanStartQuickCombatPriority()) return false;

    const FShieldChargeCast ChargeCast = ActiveModel->ShieldChargeStats();
    if (!ActiveModel->CanSpendStamina(ChargeCast.StaminaCost))
    {
        ActiveModel->PostNotice(TEXT("体力不足"), FString::Printf(TEXT("盾牌冲撞需要 %.0f 点体力"), ChargeCast.StaminaCost));
        return false;
    }

    const FTransform Aim = Pawn->GetMeleeAimTransform();
    const FVector Forward = Aim.GetUnitAxis(EAxis::X).GetSafeNormal2D(SMALL_NUMBER, Pawn->GetActorForwardVector().GetSafeNormal2D());
    if (Forward.IsNearlyZero()) return false;

    const bool bAuthority = Pawn->HasAuthority();
    uint32 Serial = 0;
    if (bAuthority)
    {
        if (!ActiveModel->CommitShieldChargeCast(ChargeCast)) return false;
    }
    else
    {
        auto* PS = Pawn->GetPlayerState<AColdSteelPlayerState>();
        if (!PS) return false;
        Serial = PS->RequestShieldCharge(ShieldInstance, Pawn->GetActorLocation(), Forward);
        if (!Serial) return false;
        Move->BeginMeleeLungeRequest(EFPSMeleeMove::ShieldCharge, Forward);
    }

    Pawn->InterruptActionsForPriority(false);
    Pawn->StopMovementForMeleeSkill();

    bEquipping = false;
    bAttackYielding = false;
    bGuardPresentation = false;
    bChargeActive = true;
    bChargeUsedClientRPC = !bAuthority;
    bChargePrepFXDone = false;
    bChargeRushStarted = false;
    bChargeDepenetrated = false;
    bChargeArrested = false;
    bChargeArrestImpact = false;
    bChargeClientBrakeSent = false;
    ChargeWakeSlot = INDEX_NONE;
    ChargeSerial = Serial;
    ChargeAge = 0.f;
    ChargeDistanceTarget = ChargeCast.ChargeDistanceCM;
    ChargeDistanceMoved = 0.f;
    ChargeHitWidthCM = ChargeCast.HitWidthCM;
    ChargeDamageReduction = FMath::Clamp(ChargeCast.FrontalDamageReduction, 0.f, 1.f);
    ChargeGuardHalfAngleDegrees = FMath::Clamp(ChargeCast.GuardHalfAngleDegrees, 70.f, 180.f);
    bChargeSlowImmune = ChargeCast.bSlowImmuneDuringCharge;
    bChargeEarthshatterFired = false;
    bChargePendingAirEarthshatter = false;
    ChargeAirEarthshatterRemaining = 0.f;
    ChargeAirEarthshatterCounterStacks = 0;
    bChargeMomentumGranted = false;
    ChargeCounterStacks = 0;
    ChargeRefluxUsed = 0;
    ChargeCastSnapshot = ChargeCast;
    ChargeImpactAge = -1.f;
    ChargeImpactStrength = 0.f;
    ChargeHitStopRemaining = 0.f;
    ChargeHitStopDuration = 0.f;
    ChargeMissBrakeAge = -1.f;
    ChargeBlockRecoilAge = -1.f;
    ChargeHitCount = 0;
    ChargeKillCount = 0;
    ChargeDirection = Forward;
    ChargePrevLocation = Pawn->GetActorLocation();
    ChargeHitTargets.Reset();
    ChargeCarriedTargets.Reset();

    SetClip(OffhandShieldAssets::ClipCharge, false, 0.025f);
    // Play crisp shield-brace set sound at frame 0; bull-rush launch roar + air burst fire at BraceSeconds (0.20 s)!
    PlayShieldChargeAudio(5, Pawn->GetActorLocation(), 0);
    Pawn->RefreshQuickCombatCamera();
    return true;
}

void UOffhandShieldComponent::CancelShieldCharge()
{
    if (!bChargeActive) return;
    FinishShieldCharge(true);
}

void UOffhandShieldComponent::FinishShieldCharge(bool bCancelled)
{
    if (!bChargeActive) return;
    auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    if (Pawn && bChargeRushStarted && !bChargeDepenetrated)
    {
        if (auto* Move = Cast<UFPSCharacterMovementComponent>(Pawn->GetCharacterMovement()))
        {
            Move->ApplyShieldChargeStep(ChargeDirection, 0.f, true, false);
        }
        bChargeDepenetrated = true;
    }

    if (Pawn && Pawn->HasAuthority())
    {
        if (ChargeCarriedTargets.Num() > 0)
        {
            ChargeKillCount += ReleaseAuthoritativeShieldChargeCarry(Pawn, ChargeDirection, ChargeCarriedTargets,
                ChargeCastSnapshot.EarthshatterCarryKnockdownSeconds, false, bCancelled);
        }
        UColdSteelStatusModel* ActiveModel = Model.Get();
        if (!ActiveModel && Pawn->GetGameInstance())
            ActiveModel = Pawn->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
        // Path 2 Col 0 (铁壁余势): grant post-charge steel ward & light-stagger poise when the charge ran.
        if ((bChargeRushStarted || !bCancelled) && ChargeCastSnapshot.PostWardSeconds > 0.f && ChargeCastSnapshot.PostWardDamageReduction > 0.f)
        {
            if (auto* WardStatus = UCombatStatusFormula::GetOrAdd(Pawn))
                WardStatus->AddShieldChargeWard(ChargeCastSnapshot.PostWardDamageReduction, ChargeCastSnapshot.PostWardSeconds);
        }
        if (ActiveModel) ActiveModel->TrainShieldCharge(ChargeHitCount, ChargeKillCount);
    }
    else if (Pawn && bChargeUsedClientRPC && ChargeSerial != 0)
    {
        if (auto* PS = Pawn->GetPlayerState<AColdSteelPlayerState>())
            PS->FinishShieldCharge(ChargeSerial, bCancelled ? 1 : 0);
    }

    if (ChargeWakeSlot != INDEX_NONE)
    {
        if (UWorld* World = GetWorld())
            if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
                ShieldFX->EndShieldChargeWake(ChargeWakeSlot, bChargeArrested || bCancelled);
        ChargeWakeSlot = INDEX_NONE;
    }

    bChargeActive = false;
    bChargeUsedClientRPC = false;
    bChargePrepFXDone = false;
    bChargeRushStarted = false;
    bChargeDepenetrated = false;
    bChargeArrested = false;
    bChargeArrestImpact = false;
    bChargeClientBrakeSent = false;
    bChargeSlowImmune = false;
    bChargeEarthshatterFired = false;
    bChargeMomentumGranted = false;
    ChargeSerial = 0;
    ChargeAge = 0.f;
    ChargeDistanceMoved = 0.f;
    ChargeDamageReduction = 0.35f;
    ChargeGuardHalfAngleDegrees = 70.f;
    ChargeCounterStacks = 0;
    ChargeRefluxUsed = 0;
    ChargeCastSnapshot = FShieldChargeCast();
    ChargeImpactAge = -1.f;
    ChargeImpactStrength = 0.f;
    ChargeHitStopRemaining = 0.f;
    ChargeHitStopDuration = 0.f;
    ChargeMissBrakeAge = -1.f;
    ChargeBlockRecoilAge = -1.f;
    ChargeHitCount = 0;
    ChargeKillCount = 0;
    ChargeHitTargets.Reset();
    ChargeCarriedTargets.Reset();

    if (!bCancelled && bEquipped && Animations.Contains(OffhandShieldAssets::ClipIdle))
        SetClip(OffhandShieldAssets::ClipIdle, true, 0.050f);
}

void UOffhandShieldComponent::NotifyShieldChargeServerResult(bool bAccepted, bool bArrested, int32 HitCount, const FVector& CuePos)
{
    if (!bChargeActive) return;
    if (!bAccepted)
    {
        FinishShieldCharge(true);
        return;
    }
    if (bArrested && !bChargeArrested)
    {
        bChargeArrested = true;
        bChargeArrestImpact = true;
        // Lock directly onto exact full-extension ram peak (0.358 s) so post-hitstop settles cleanly into brake.
        ChargeAge = FMath::Max(ChargeAge, ShieldCharge::RamPeakSeconds);
        ChargeImpactAge = 0.f;
        ChargeImpactStrength = 1.40f;
        ChargeHitStopDuration = ShieldCharge::HitStopArrestSeconds;
        ChargeHitStopRemaining = FMath::Max(ChargeHitStopRemaining, ChargeHitStopDuration);
        auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
        UWorld* World = GetWorld();
        if (ChargeCastSnapshot.bEarthshatterCore && !bChargeEarthshatterFired && Pawn && World)
        {
            bChargeEarthshatterFired = true;
            const FVector SlamPos = Pawn->GetActorLocation();
            if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
            {
                const float HalfH = Pawn->GetCapsuleComponent() ? Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 88.f;
                ShieldFX->EmitShieldChargeEarthshatter(SlamPos, SlamPos.Z - HalfH,
                    ChargeCastSnapshot.EarthshatterArrestRadiusCM, true, Pawn->FirstPersonCamera);
            }
            if (auto* ShieldAudio = World->GetSubsystem<UShieldAudioSubsystem>())
            {
                ShieldAudio->PlayCue(Pawn, EShieldAudioCue::Shockwave, SlamPos, false, 1.12f, 0.97f);
            }
        }
        else if (!bChargeEarthshatterFired)
        {
            PlayShieldChargeAudio(2, CuePos, FMath::Max(1, HitCount));
        }
        if (Pawn)
            Pawn->RefreshQuickCombatCamera();
    }
}

void UOffhandShieldComponent::AdvanceShieldCharge(float Delta)
{
    if (!bChargeActive) return;
    auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    auto* Move = Pawn ? Cast<UFPSCharacterMovementComponent>(Pawn->GetCharacterMovement()) : nullptr;
    const auto* Health = Pawn ? Pawn->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
    const auto* Status = Pawn ? Pawn->FindComponentByClass<UCombatStatusFormula>() : nullptr;
    if (!Pawn || !Move || !bEquipped || !CanOperateLeftHand()
        || (Health && Health->IsDead())
        || UBoundCongregateCaptureComponent::IsCaptured(Pawn)
        || (Status && Status->BlocksMovement()))
    {
        FinishShieldCharge(true);
        return;
    }

    const float SafeDelta = FMath::Max(0.f, Delta);
    if (ChargeImpactAge >= 0.f)
        ChargeImpactAge += SafeDelta;
    if (ChargeMissBrakeAge >= 0.f)
        ChargeMissBrakeAge += SafeDelta;
    if (ChargeBlockRecoilAge >= 0.f)
        ChargeBlockRecoilAge += SafeDelta;

    // Freeze action clock & world surge cleanly during hitstop while axial recoil/camera crunch stay live!
    if (ChargeHitStopRemaining > 0.f)
    {
        ChargeHitStopRemaining = FMath::Max(0.f, ChargeHitStopRemaining - SafeDelta);
        return;
    }

    const float Speed = LightningHaste::ActionSpeed(Pawn);
    const float PrevAge = ChargeAge;
    // Scale rush-phase clock by sqrt(Distance/600) so higher-level longer charges (4.5m -> 11m -> 15m)
    // run cleanly longer and build higher peak speed under linear acceleration without warping.
    const bool bInActiveRush = !bChargeArrested && ChargeAge >= ShieldCharge::BraceSeconds && ChargeAge < ShieldCharge::RushEndSeconds;
    const float RushScale = bInActiveRush ? ShieldCharge::RushDurationScale(ChargeDistanceTarget) : 1.f;
    ChargeAge += (SafeDelta * Speed) / FMath::Max(0.5f, RushScale);

    UWorld* World = GetWorld();
    // Stage A (0.00-0.20 s guard-brace prep): grounded low rear-boot foot-plant scuff right as weight sinks into crouch.
    if (!bChargePrepFXDone && ChargeAge >= 0.065f)
    {
        bChargePrepFXDone = true;
        if (World)
        {
            if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
            {
                const float HalfH = Pawn->GetCapsuleComponent() ? Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 88.f;
                const FVector Loc = Pawn->GetActorLocation();
                ShieldFX->EmitShieldChargePrep(Loc, ChargeDirection, Loc.Z - HalfH, Pawn->FirstPersonCamera);
            }
        }
    }

    if (!bChargeArrested && ChargeAge >= ShieldCharge::BraceSeconds && PrevAge < ShieldCharge::RushEndSeconds)
    {
        if (!bChargeRushStarted)
        {
            bChargeRushStarted = true;
            PlayShieldChargeAudio(0, Pawn->GetActorLocation(), 0);
            if (World)
            {
                if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
                {
                    const float HalfH = Pawn->GetCapsuleComponent() ? Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 88.f;
                    const auto* Body = Pawn->FindComponentByClass<UFPSPlayerBodyComponent>();
                    const bool bLocalFP = !(Body && Body->IsThirdPersonViewEnabled());
                    ChargeWakeSlot = ShieldFX->BeginShieldChargeWake(Pawn, ChargeDirection, HalfH, Pawn->FirstPersonCamera, bLocalFP);
                }
            }
        }
        const float SampleAge = FMath::Min(ChargeAge, ShieldCharge::RushEndSeconds);
        const float RushU = FMath::Clamp((SampleAge - ShieldCharge::BraceSeconds) / FMath::Max(0.01f, ShieldCharge::RushEndSeconds - ShieldCharge::BraceSeconds), 0.f, 1.f);
        if (ChargeWakeSlot != INDEX_NONE && World)
        {
            if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
                ShieldFX->UpdateShieldChargeWake(ChargeWakeSlot, 0.12f + 0.88f * RushU);
        }
        const float TargetDist = ChargeDistanceTarget * ShieldCharge::RushDistanceAlpha(SampleAge);
        const float DeltaDist = FMath::Max(0.f, TargetDist - ChargeDistanceMoved);

        const FVector SegStart = Pawn->GetActorLocation();
        float Accepted = 0.f;
        if (DeltaDist > 0.1f)
        {
            const FVector Moved = Move->ApplyShieldChargeStep(ChargeDirection, DeltaDist, false, false);
            Accepted = FMath::Max(0.f, FVector::DotProduct(Moved, ChargeDirection));
            ChargeDistanceMoved += Accepted;
            if (bChargeUsedClientRPC && !Pawn->HasAuthority() && Accepted > 0.f)
                Move->RecordMeleeLungeStep(Accepted);
        }
        const FVector SegEnd = Pawn->GetActorLocation();

        // Sweep leading-buckler corridor [SegStart - 15 cm -> SegEnd + 48 cm] for enemies & breakable glass.
        if (World)
        {
            const FVector Mid = (SegStart + SegEnd) * 0.5f + ChargeDirection * 18.f;
            const float HalfSeg = FVector::Dist2D(SegStart, SegEnd) * 0.5f + 48.f;
            const float HalfWidth = ChargeHitWidthCM * 0.5f;
            const float SearchRadius = HalfSeg + HalfWidth + 95.f;
            TArray<FOverlapResult> Overlaps;
            FCollisionQueryParams OverlapQuery(SCENE_QUERY_STAT(ShieldChargeCorridor), false, Pawn);
            FCollisionObjectQueryParams ObjParams;
            ObjParams.AddObjectTypesToQuery(ECC_Pawn);
            ObjParams.AddObjectTypesToQuery(ECC_WorldDynamic);
            ObjParams.AddObjectTypesToQuery(ECC_PhysicsBody);
            World->OverlapMultiByObjectType(Overlaps, Mid, FQuat::Identity, ObjParams,
                FCollisionShape::MakeSphere(SearchRadius), OverlapQuery);

            struct FChargeCandidate
            {
                AActor* Actor = nullptr;
                FHitResult Hit;
                float Along = 0.f;
            };
            TArray<FChargeCandidate, TInlineAllocator<8>> Candidates;
            FCollisionQueryParams OcclusionQuery(SCENE_QUERY_STAT(ShieldChargeOcclusion), true, Pawn);
            // Carried / already-plowed monsters right in front of the shield must never occlude foes or Bosses behind them.
            for (const TWeakObjectPtr<AActor>& Weak : ChargeCarriedTargets)
                if (AActor* Ign = Weak.Get(); IsValid(Ign)) OcclusionQuery.AddIgnoredActor(Ign);
            for (const TWeakObjectPtr<AActor>& Weak : ChargeHitTargets)
                if (AActor* Ign = Weak.Get(); IsValid(Ign) && !Ign->ActorHasTag(TEXT("VillageDefense")))
                    OcclusionQuery.AddIgnoredActor(Ign);
            TSet<AActor*> FrameSeen;

            for (const FOverlapResult& Ov : Overlaps)
            {
                AActor* Target = Ov.GetActor();
                if (!IsValid(Target) || Target == Pawn || FrameSeen.Contains(Target)) continue;
                FrameSeen.Add(Target);

                if (UWardBreakableGlass* Pane = UWardBreakableGlass::IntactPane(Target))
                {
                    const FVector GlassPos = UWardBreakableGlass::TargetPoint(Target);
                    if (FVector::Dist2D(GlassPos, Mid) <= HalfSeg + HalfWidth + 28.f)
                        Pane->BreakAt(GlassPos, ChargeDirection);
                    continue;
                }

                if (ChargeHitTargets.Contains(Target)) continue;
                FHitResult Hit;
                float Along = 0.f;
                if (ResolveShieldChargeTarget(World, Pawn, SegStart, SegEnd, ChargeDirection, HalfWidth, Target, OcclusionQuery, Hit, Along))
                {
                    Candidates.Add({ Target, Hit, Along });
                }
            }

            Candidates.Sort([](const FChargeCandidate& A, const FChargeCandidate& B) { return A.Along < B.Along; });

            UColdSteelStatusModel* ActiveModel = Model.Get();
            if (!ActiveModel && Pawn->GetGameInstance())
                ActiveModel = Pawn->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
            const FShieldChargeCast& ChargeCast = ChargeCastSnapshot;

            int32 FramePlowHits = 0;
            FVector LastPlowCuePos = SegEnd;

            for (const FChargeCandidate& Cand : Candidates)
            {
                ChargeHitTargets.Add(Cand.Actor);
                if (Pawn->HasAuthority() && ActiveModel)
                {
                    bool bKilled = false;
                    bool bBossArrest = false;
                    if (ExecuteAuthoritativeShieldChargeContact(Pawn, ActiveModel, Cand.Actor, SegEnd, ChargeDirection,
                        ChargeCast, bKilled, bBossArrest, true, ChargeCounterStacks, &ChargeCarriedTargets))
                    {
                        if (ColdSteelSkills::IsMasteryTrainingTarget(Pawn, Cand.Actor))
                        {
                            ++ChargeHitCount;
                            if (bKilled) ++ChargeKillCount;
                        }
                        // Path 3 Col 1 (破阵回涌): hit=1 trigger, kill=2 triggers (capped per cast).
                        if (ChargeCast.RefluxMaxTriggers > 0 && ChargeRefluxUsed < ChargeCast.RefluxMaxTriggers)
                        {
                            const int32 Gain = FMath::Min(bKilled ? 2 : 1, ChargeCast.RefluxMaxTriggers - ChargeRefluxUsed);
                            if (Gain > 0)
                            {
                                ChargeRefluxUsed += Gain;
                                ActiveModel->ApplyShieldChargeReflux(
                                    ChargeCast.RefluxCooldownRefund * float(Gain),
                                    ChargeCast.RefluxStaminaRefund * float(Gain));
                            }
                        }
                        // Core B (战阵连击): first valid hit grants 4s 破阵乘胜 & resets Shield Slam cooldown.
                        if (ChargeCast.bVanguardComboCore && !bChargeMomentumGranted)
                        {
                            bChargeMomentumGranted = true;
                            if (auto* ComboStatus = UCombatStatusFormula::GetOrAdd(Pawn))
                            {
                                ComboStatus->AddShieldChargeMomentum(ChargeCast.MomentumSeconds,
                                    ChargeCast.MomentumDamageBonus, ChargeCast.MomentumToughnessBonus,
                                    ChargeCast.MomentumAttackSpeedBonus);
                            }
                            ActiveModel->ResetShieldSlamCooldown();
                        }
                        if (bBossArrest)
                        {
                            bChargeArrested = true;
                            bChargeArrestImpact = true;
                            // Snap straight to exact full-extension ram peak (0.358 s) -> zero post-hitstop forward shove!
                            ChargeAge = FMath::Max(ChargeAge, ShieldCharge::RamPeakSeconds);
                            ChargeImpactAge = 0.f;
                            ChargeImpactStrength = 1.40f;
                            ChargeHitStopDuration = ShieldCharge::HitStopArrestSeconds;
                            ChargeHitStopRemaining = ChargeHitStopDuration;
                            // Core A (撼地终结): Boss/Lord/immovable arrest unleashes upgraded seismic slam + forced knockdown!
                            bool bBossEarthshatterHere = false;
                            if (ChargeCast.bEarthshatterCore && !bChargeEarthshatterFired)
                            {
                                bChargeEarthshatterFired = true;
                                bBossEarthshatterHere = true;
                                int32 WaveKills = 0;
                                const int32 WaveHits = ExecuteAuthoritativeShieldChargeEarthshatter(
                                    Pawn, ActiveModel, SegEnd, ChargeCast, true, ChargeCounterStacks, WaveKills, true, &ChargeCarriedTargets);
                                ChargeHitCount += WaveHits;
                                ChargeKillCount += WaveKills;
                                ChargeKillCount += ReleaseAuthoritativeShieldChargeCarry(
                                    Pawn, ChargeDirection, ChargeCarriedTargets,
                                    ChargeCast.EarthshatterArrestCarryKnockdownSeconds, true, false);
                            }
                            if (!bBossEarthshatterHere)
                            {
                                PlayShieldChargeAudio(2, Cand.Hit.ImpactPoint, FMath::Max(1, ChargeHitCount));
                            }
                            Pawn->RefreshQuickCombatCamera();
                            FramePlowHits = 0; // Arrest audio supersedes plow cue on this tick.
                            break;
                        }
                        else
                        {
                            ++FramePlowHits;
                            LastPlowCuePos = Cand.Hit.ImpactPoint;
                        }
                    }
                }
                else if (bChargeUsedClientRPC && ChargeSerial != 0)
                {
                    if (auto* PS = Pawn->GetPlayerState<AColdSteelPlayerState>())
                        PS->ReportShieldChargeHit(ChargeSerial, Cand.Actor, SegEnd, ChargeDirection);

                    const bool bBossPredict = IsShieldChargeArrestTarget(Cand.Actor);
                    if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
                    {
                        const FVector PartDir = ComputeShieldChargePartingDirection(SegEnd, Cand.Actor->GetActorLocation(), ChargeDirection);
                        ShieldFX->EmitShieldBashImpact(Cand.Hit, PartDir, false, bBossPredict ? 1.35f : 1.12f, Pawn->FirstPersonCamera);
                    }
                    ++ChargeHitCount;
                    if (bBossPredict)
                    {
                        bChargeArrested = true;
                        bChargeArrestImpact = true;
                        ChargeAge = FMath::Max(ChargeAge, ShieldCharge::RamPeakSeconds);
                        ChargeImpactAge = 0.f;
                        ChargeImpactStrength = 1.40f;
                        ChargeHitStopDuration = ShieldCharge::HitStopArrestSeconds;
                        ChargeHitStopRemaining = ChargeHitStopDuration;
                        if (ChargeCastSnapshot.bEarthshatterCore && !bChargeEarthshatterFired)
                        {
                            bChargeEarthshatterFired = true;
                            if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
                            {
                                const float HalfH = Pawn->GetCapsuleComponent() ? Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 88.f;
                                ShieldFX->EmitShieldChargeEarthshatter(SegEnd, SegEnd.Z - HalfH,
                                    ChargeCastSnapshot.EarthshatterArrestRadiusCM, true, Pawn->FirstPersonCamera);
                            }
                            if (auto* ShieldAudio = World->GetSubsystem<UShieldAudioSubsystem>())
                            {
                                ShieldAudio->PlayCue(Pawn, EShieldAudioCue::Shockwave, SegEnd, false, 1.12f, 0.97f);
                            }
                        }
                        else
                        {
                            PlayShieldChargeAudio(2, Cand.Hit.ImpactPoint, ChargeHitCount);
                        }
                        Pawn->RefreshQuickCombatCamera();
                        FramePlowHits = 0;
                        break;
                    }
                    else
                    {
                        ++FramePlowHits;
                        LastPlowCuePos = Cand.Hit.ImpactPoint;
                    }
                }
            }

            // Emit single deduplicated crowd-scaled plow hitstop + camera punch + audio per frame (prevents clipping!).
            if (FramePlowHits > 0 && !bChargeArrested)
            {
                const int32 TotalHits = FMath::Max(1, ChargeHitCount);
                bChargeArrestImpact = false;
                ChargeImpactAge = 0.f;
                ChargeImpactStrength = ShieldCharge::ImpactScaleForPlow(TotalHits);
                ChargeHitStopDuration = ShieldCharge::HitStopForPlow(TotalHits);
                ChargeHitStopRemaining = FMath::Max(ChargeHitStopRemaining, ChargeHitStopDuration);
                PlayShieldChargeAudio(1, LastPlowCuePos, TotalHits);
                Pawn->RefreshQuickCombatCamera();
            }

            // Solid wall / pillar / VillageDefense hard-arrest detection (ignores carried/bystander monsters in front of the shield).
            if (!bChargeArrested && DeltaDist >= 6.f && Accepted < DeltaDist * 0.35f)
            {
                FHitResult WallHit;
                const FVector TraceStart = SegEnd + FVector(0.f, 0.f, 20.f);
                const bool bHitSolidWall = TraceShieldChargeSolidWall(World, Pawn, TraceStart, ChargeDirection, 92.f, WallHit);
                const FVector WallN2D = bHitSolidWall ? WallHit.ImpactNormal.GetSafeNormal2D() : FVector::ZeroVector;
                const bool bHeadOnWall = bHitSolidWall && (WallN2D.IsNearlyZero() || FVector::DotProduct(ChargeDirection, -WallN2D) >= 0.65f);
                if (bHeadOnWall)
                {
                    bChargeArrested = true;
                    bChargeArrestImpact = true;
                    ChargeAge = FMath::Max(ChargeAge, ShieldCharge::RamPeakSeconds);
                    ChargeImpactAge = 0.f;
                    ChargeImpactStrength = 1.18f;
                    ChargeHitStopDuration = ShieldCharge::HitStopWallSeconds;
                    ChargeHitStopRemaining = ChargeHitStopDuration;
                    if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
                        ShieldFX->EmitShieldBashImpact(WallHit, ChargeDirection, true, 1.28f, Pawn->FirstPersonCamera);
                    // Notify authority of solid wall arrest for BOTH Earthshatter and non-Earthshatter charges.
                    if (!Pawn->HasAuthority() && bChargeUsedClientRPC && ChargeSerial != 0)
                    {
                        if (auto* PS = Pawn->GetPlayerState<AColdSteelPlayerState>())
                            PS->ReportShieldChargeWallArrest(ChargeSerial, SegEnd);
                    }
                    // Core A (撼地终结): solid wall arrest fires upgraded Earthshatter shockwave!
                    bool bWallEarthshatterHere = false;
                    if (ChargeCastSnapshot.bEarthshatterCore && !bChargeEarthshatterFired)
                    {
                        bChargeEarthshatterFired = true;
                        bWallEarthshatterHere = true;
                        if (Pawn->HasAuthority() && ActiveModel)
                        {
                            int32 WaveKills = 0;
                            const int32 WaveHits = ExecuteAuthoritativeShieldChargeEarthshatter(
                                Pawn, ActiveModel, SegEnd, ChargeCastSnapshot, true, ChargeCounterStacks, WaveKills, true, &ChargeCarriedTargets);
                            ChargeHitCount += WaveHits;
                            ChargeKillCount += WaveKills;
                            ChargeKillCount += ReleaseAuthoritativeShieldChargeCarry(
                                Pawn, ChargeDirection, ChargeCarriedTargets,
                                ChargeCastSnapshot.EarthshatterArrestCarryKnockdownSeconds, true, false);
                        }
                        else if (bChargeUsedClientRPC && ChargeSerial != 0)
                        {
                            if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
                            {
                                const float HalfH = Pawn->GetCapsuleComponent() ? Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 88.f;
                                ShieldFX->EmitShieldChargeEarthshatter(SegEnd, SegEnd.Z - HalfH,
                                    ChargeCastSnapshot.EarthshatterArrestRadiusCM, true, Pawn->FirstPersonCamera);
                            }
                            if (auto* ShieldAudio = World->GetSubsystem<UShieldAudioSubsystem>())
                            {
                                ShieldAudio->PlayCue(Pawn, EShieldAudioCue::Shockwave, SegEnd, false, 1.12f, 0.97f);
                            }
                        }
                    }
                    if (!bWallEarthshatterHere)
                    {
                        PlayShieldChargeAudio(3, WallHit.ImpactPoint, 1);
                        if (Pawn->HasAuthority())
                            UMeleeGuardComponent::BroadcastShieldCombatEvent(Pawn, 2, WallHit.ImpactPoint, ChargeDirection, 1.28f, true);
                    }
                    Pawn->RefreshQuickCombatCamera();
                }
            }
        }
        if (!bChargeArrested && Pawn->HasAuthority() && ChargeCastSnapshot.bEarthshatterCore && ChargeCarriedTargets.Num() > 0)
        {
            ChargeKillCount += AdvanceAuthoritativeShieldChargeCarry(Pawn, ChargeDirection, ChargeCarriedTargets, SafeDelta,
                ChargeCastSnapshot.EarthshatterCarryKnockdownSeconds, ChargeCastSnapshot.EarthshatterArrestCarryKnockdownSeconds);
        }
        ChargePrevLocation = SegEnd;
    }

    // Open-air terminal boot-plant brake accent right as unobstructed rush finishes at RamPeakSeconds (0.620 s).
    if (!bChargeArrested && ChargeMissBrakeAge < 0.f && ChargeAge >= ShieldCharge::RushEndSeconds)
    {
        ChargeMissBrakeAge = 0.f;
        if (!Pawn->HasAuthority() && bChargeUsedClientRPC && ChargeSerial != 0 && !bChargeClientBrakeSent)
        {
            bChargeClientBrakeSent = true;
            if (auto* PS = Pawn->GetPlayerState<AColdSteelPlayerState>())
                PS->FinishShieldCharge(ChargeSerial, 2);
        }
        // Core A (撼地终结): fire immediately if grounded; if airborne off a ledge/wall, arm landing dive-slam (2.5 s timeout).
        if (ChargeCastSnapshot.bEarthshatterCore && !bChargeEarthshatterFired)
        {
            bChargeEarthshatterFired = true;
            if (Move->IsFalling())
            {
                if (Pawn->HasAuthority() && ChargeCarriedTargets.Num() > 0)
                {
                    ChargeKillCount += ReleaseAuthoritativeShieldChargeCarry(Pawn, ChargeDirection, ChargeCarriedTargets,
                        ChargeCastSnapshot.EarthshatterCarryKnockdownSeconds, false, false);
                }
                bChargePendingAirEarthshatter = true;
                ChargeAirEarthshatterRemaining = 2.5f;
                ChargeAirEarthshatterCounterStacks = ChargeCounterStacks;
                ChargeAirEarthshatterCast = ChargeCastSnapshot;
            }
            else
            {
                const FVector SlamOrigin = Pawn->GetActorLocation();
                if (Pawn->HasAuthority())
                {
                    UColdSteelStatusModel* ActiveModel = Model.Get();
                    if (!ActiveModel && Pawn->GetGameInstance())
                        ActiveModel = Pawn->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
                    if (ActiveModel)
                    {
                        int32 WaveKills = 0;
                        const int32 WaveHits = ExecuteAuthoritativeShieldChargeEarthshatter(
                            Pawn, ActiveModel, SlamOrigin, ChargeCastSnapshot, false, ChargeCounterStacks, WaveKills, true, &ChargeCarriedTargets);
                        ChargeHitCount += WaveHits;
                        ChargeKillCount += WaveKills;
                    }
                    if (ChargeCarriedTargets.Num() > 0)
                    {
                        ChargeKillCount += ReleaseAuthoritativeShieldChargeCarry(Pawn, ChargeDirection, ChargeCarriedTargets,
                            ChargeCastSnapshot.EarthshatterCarryKnockdownSeconds, false, false);
                    }
                }
                else
                {
                    if (auto* ShieldFX = World ? World->GetSubsystem<UShieldImpactFXSubsystem>() : nullptr)
                    {
                        const float HalfH = Pawn->GetCapsuleComponent() ? Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 88.f;
                        ShieldFX->EmitShieldChargeEarthshatter(SlamOrigin, SlamOrigin.Z - HalfH,
                            ChargeCastSnapshot.EarthshatterRadiusCM, false, Pawn->FirstPersonCamera);
                    }
                    if (auto* ShieldAudio = World ? World->GetSubsystem<UShieldAudioSubsystem>() : nullptr)
                    {
                        ShieldAudio->PlayCue(Pawn, EShieldAudioCue::Shockwave, SlamOrigin, false, 1.0f, 1.0f);
                    }
                }
                ChargeImpactAge = 0.f;
                ChargeImpactStrength = 1.15f;
                ChargeHitStopDuration = 0.085f;
                Pawn->RefreshQuickCombatCamera();
            }
        }
        else if (ChargeHitCount == 0 && Move->IsMovingOnGround())
            PlayShieldChargeAudio(4, Pawn->GetActorLocation(), 0);
    }

    // Run safe post-dash capsule depenetration & aerodynamic wake tear-off / skid-brake dust right when active rush ends.
    if (bChargeRushStarted && !bChargeDepenetrated && (bChargeArrested || ChargeAge >= ShieldCharge::RushEndSeconds))
    {
        if (ChargeWakeSlot != INDEX_NONE && World)
        {
            if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
                ShieldFX->EndShieldChargeWake(ChargeWakeSlot, bChargeArrested);
            ChargeWakeSlot = INDEX_NONE;
        }
        Move->ApplyShieldChargeStep(ChargeDirection, 0.f, true, !bChargeArrested && Move->IsFalling());
        bChargeDepenetrated = true;
    }

    if (ChargeAge >= ShieldCharge::LengthSeconds)
    {
        FinishShieldCharge(false);
    }
}

void UOffhandShieldComponent::AdvanceShieldChargePendingEarthshatter(float Delta)
{
    if (!bChargePendingAirEarthshatter) return;
    auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    auto* Move = Pawn ? Cast<UFPSCharacterMovementComponent>(Pawn->GetCharacterMovement()) : nullptr;
    const auto* Health = Pawn ? Pawn->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
    if (!Pawn || !Move || (Health && Health->IsDead()) || UBoundCongregateCaptureComponent::IsCaptured(Pawn))
    {
        bChargePendingAirEarthshatter = false;
        ChargeAirEarthshatterRemaining = 0.f;
        return;
    }

    if (Move->IsMovingOnGround())
    {
        bChargePendingAirEarthshatter = false;
        ChargeAirEarthshatterRemaining = 0.f;
        UWorld* World = GetWorld();
        const FVector SlamOrigin = Pawn->GetActorLocation();
        if (Pawn->HasAuthority())
        {
            UColdSteelStatusModel* ActiveModel = Model.Get();
            if (!ActiveModel && Pawn->GetGameInstance())
                ActiveModel = Pawn->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
            if (ActiveModel)
            {
                int32 WaveKills = 0;
                const int32 WaveHits = ExecuteAuthoritativeShieldChargeEarthshatter(
                    Pawn, ActiveModel, SlamOrigin, ChargeAirEarthshatterCast, false,
                    ChargeAirEarthshatterCounterStacks, WaveKills, true);
                if (bChargeActive)
                {
                    ChargeHitCount += WaveHits;
                    ChargeKillCount += WaveKills;
                }
                else if (WaveHits > 0 || WaveKills > 0)
                {
                    ActiveModel->TrainShieldCharge(WaveHits, WaveKills);
                }
            }
        }
        else if (World)
        {
            if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
            {
                const float HalfH = Pawn->GetCapsuleComponent() ? Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 88.f;
                ShieldFX->EmitShieldChargeEarthshatter(SlamOrigin, SlamOrigin.Z - HalfH,
                    ChargeAirEarthshatterCast.EarthshatterRadiusCM, false, Pawn->FirstPersonCamera);
            }
            if (auto* ShieldAudio = World->GetSubsystem<UShieldAudioSubsystem>())
            {
                ShieldAudio->PlayCue(Pawn, EShieldAudioCue::Shockwave, SlamOrigin, false, 1.0f, 1.0f);
            }
        }

        if (bChargeActive)
        {
            ChargeImpactAge = 0.f;
            ChargeImpactStrength = 1.18f;
            ChargeHitStopDuration = 0.085f;
            Pawn->RefreshQuickCombatCamera();
        }
        else if (auto* PC = Cast<APlayerController>(Pawn->GetController()); PC && PC->IsLocalController() && PC->PlayerCameraManager)
        {
            const auto* Setting = IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Camera.Shake"));
            const float UserScale = Setting ? FMath::Max(0.f, Setting->GetFloat()) : 1.f;
            if (UserScale > 0.f)
                PC->PlayerCameraManager->StartCameraShake(UIceWallLandingCameraShake::StaticClass(), 0.55f * UserScale);
        }
        return;
    }

    ChargeAirEarthshatterRemaining -= FMath::Max(0.f, Delta);
    if (ChargeAirEarthshatterRemaining <= 0.f)
    {
        bChargePendingAirEarthshatter = false;
        ChargeAirEarthshatterRemaining = 0.f;
    }
}

bool UOffhandShieldComponent::IsShieldChargeArrestTarget(const AActor* Target)
{
    if (!IsValid(Target)) return false;
    if (IsBossOrLordActor(Target)) return true;
    if (const auto* Combat = Target->FindComponentByClass<UMonsterCombatComponent>())
    {
        return !Combat->IsDead() && Combat->IsShieldChargeImmovable();
    }
    return false;
}

bool UOffhandShieldComponent::TraceShieldChargeSolidWall(UWorld* World, const AFPSGAMECharacter* Pawn,
    const FVector& TraceStart, const FVector& Dir, float TraceDistCM, FHitResult& OutWallHit)
{
    OutWallHit = FHitResult();
    if (!World || !Pawn || TraceDistCM <= 0.f) return false;
    const FVector SafeDir = Dir.GetSafeNormal2D(SMALL_NUMBER, Pawn->GetActorForwardVector().GetSafeNormal2D());
    if (SafeDir.IsNearlyZero()) return false;

    FCollisionQueryParams WallQuery(SCENE_QUERY_STAT(ShieldChargeWall), false, Pawn);
    // Carried & nearby enemy skeletal meshes block ECC_Visibility; ignore non-VillageDefense characters/monsters
    // so a carried enemy pressed against a wall never hides the solid wall behind it.
    TArray<FOverlapResult> PawnOverlaps;
    FCollisionQueryParams OverlapQ(SCENE_QUERY_STAT(ShieldChargeWallIgnorePawns), false, Pawn);
    FCollisionObjectQueryParams PawnObj;
    PawnObj.AddObjectTypesToQuery(ECC_Pawn);
    const FVector Mid = TraceStart + SafeDir * (TraceDistCM * 0.5f);
    if (World->OverlapMultiByObjectType(PawnOverlaps, Mid, FQuat::Identity, PawnObj,
        FCollisionShape::MakeSphere(TraceDistCM + 90.f), OverlapQ))
    {
        for (const FOverlapResult& Ov : PawnOverlaps)
        {
            AActor* Act = Ov.GetActor();
            if (!IsValid(Act) || Act == Pawn || Act->ActorHasTag(TEXT("VillageDefense"))) continue;
            if (Act->IsA<ACharacter>() || Act->FindComponentByClass<UMonsterCombatComponent>() != nullptr)
            {
                WallQuery.AddIgnoredActor(Act);
            }
        }
    }

    const auto* Move = Pawn->GetCharacterMovement();
    return World->LineTraceSingleByChannel(OutWallHit, TraceStart, TraceStart + SafeDir * TraceDistCM, ECC_Visibility, WallQuery)
        && OutWallHit.bBlockingHit
        && IsSolidWallBlockerForShieldCharge(OutWallHit.GetActor())
        && (!Move || !Move->IsWalkable(OutWallHit));
}

int32 UOffhandShieldComponent::AdvanceAuthoritativeShieldChargeCarry(AFPSGAMECharacter* Pawn, const FVector& ChargeDir,
    TArray<TWeakObjectPtr<AActor>>& CarriedTargets, float Delta, float NormalDownSeconds, float ArrestDownSeconds)
{
    if (!Pawn || !Pawn->HasAuthority() || CarriedTargets.Num() <= 0) return 0;

    static constexpr float SlotForward[5] = { 92.f, 100.f, 100.f, 112.f, 112.f };
    static constexpr float SlotLateral[5] = { 0.f, -48.f, 48.f, -92.f, 92.f };

    const FVector Forward2D = ChargeDir.GetSafeNormal2D(SMALL_NUMBER, Pawn->GetActorForwardVector().GetSafeNormal2D());
    const FVector Right2D = FVector::CrossProduct(FVector::UpVector, Forward2D).GetSafeNormal2D();
    const FVector PawnLoc = Pawn->GetActorLocation();

    TArray<AActor*> IgnoreList;
    IgnoreList.Reserve(CarriedTargets.Num());
    for (const TWeakObjectPtr<AActor>& Weak : CarriedTargets)
    {
        if (AActor* Actor = Weak.Get(); IsValid(Actor))
            IgnoreList.Add(Actor);
    }

    int32 SnagKills = 0;
    for (int32 i = 0; i < CarriedTargets.Num(); )
    {
        AActor* Target = CarriedTargets[i].Get();
        auto* Combat = IsValid(Target) ? Target->FindComponentByClass<UMonsterCombatComponent>() : nullptr;
        if (!Combat || Combat->IsDead() || Combat->IsKnockedDown() || Combat->IsShieldChargeImmovable())
        {
            CarriedTargets.RemoveAt(i);
            continue;
        }

        float TargetRadius = 34.f;
        if (const auto* Cap = Target->FindComponentByClass<UCapsuleComponent>())
            TargetRadius = Cap->GetScaledCapsuleRadius();

        float FwdOff = 92.f;
        float LatOff = 0.f;
        if (i < 5)
        {
            FwdOff = SlotForward[i];
            LatOff = SlotLateral[i];
        }
        else
        {
            const int32 Extra = i - 5;
            FwdOff = 124.f + float(Extra / 2) * 20.f;
            LatOff = ((Extra % 2) == 0 ? -1.f : 1.f) * (64.f + float(Extra / 2) * 38.f);
        }

        const FVector DesiredSlot(
            PawnLoc.X + Forward2D.X * (FwdOff + 0.55f * TargetRadius) + Right2D.X * LatOff,
            PawnLoc.Y + Forward2D.Y * (FwdOff + 0.55f * TargetRadius) + Right2D.Y * LatOff,
            Target->GetActorLocation().Z);

        bool bSlammedWall = false;
        if (!Combat->StepShieldChargeCarry(Pawn, DesiredSlot, Forward2D, IgnoreList, Delta, bSlammedWall))
        {
            const bool bWasAlive = !Combat->IsDead();
            if (bWasAlive)
            {
                const float DownSec = bSlammedWall ? ArrestDownSeconds : NormalDownSeconds;
                Combat->FinishShieldChargeCarryKnockdown(Pawn, Forward2D, DownSec, bSlammedWall, false);
                if (Combat->IsDead() && ColdSteelSkills::IsMasteryTrainingTarget(Pawn, Target))
                    ++SnagKills;
            }
            CarriedTargets.RemoveAt(i);
            continue;
        }
        ++i;
    }
    return SnagKills;
}

int32 UOffhandShieldComponent::ReleaseAuthoritativeShieldChargeCarry(AFPSGAMECharacter* Pawn, const FVector& ChargeDir,
    TArray<TWeakObjectPtr<AActor>>& CarriedTargets, float DownSeconds, bool bArrestSlam, bool bCancelled)
{
    if (CarriedTargets.Num() <= 0) return 0;
    if (Pawn && !Pawn->HasAuthority())
    {
        CarriedTargets.Reset();
        return 0;
    }

    const FVector Forward2D = ChargeDir.GetSafeNormal2D(SMALL_NUMBER,
        Pawn ? Pawn->GetActorForwardVector().GetSafeNormal2D() : FVector::ForwardVector);
    int32 ReleaseKills = 0;

    for (const TWeakObjectPtr<AActor>& Weak : CarriedTargets)
    {
        AActor* Target = Weak.Get();
        auto* Combat = IsValid(Target) ? Target->FindComponentByClass<UMonsterCombatComponent>() : nullptr;
        if (!Combat || Combat->IsDead()) continue;
        if (!Target->HasAuthority()) continue;

        Combat->FinishShieldChargeCarryKnockdown(Pawn, Forward2D, DownSeconds, bArrestSlam, bCancelled);
        if (Combat->IsDead() && Pawn && ColdSteelSkills::IsMasteryTrainingTarget(Pawn, Target))
        {
            ++ReleaseKills;
        }
    }
    CarriedTargets.Reset();
    return ReleaseKills;
}

bool UOffhandShieldComponent::ExecuteAuthoritativeShieldChargeContact(AFPSGAMECharacter* Pawn, UColdSteelStatusModel* Profile,
    AActor* Target, const FVector& Origin, const FVector& ChargeDir, const FShieldChargeCast& Cast,
    bool& OutKilled, bool& OutBossArrest, bool bPlayLocalFX, int32 CounterStacks,
    TArray<TWeakObjectPtr<AActor>>* InOutCarriedTargets)
{
    OutKilled = false;
    OutBossArrest = false;
    if (!Pawn || !Profile || !IsValid(Target) || Target == Pawn || !Pawn->HasAuthority()) return false;
    if (Target->ActorHasTag(TEXT("Friendly"))) return false;
    auto* Combat = Target->FindComponentByClass<UMonsterCombatComponent>();
    if (!Combat || Combat->IsDead() || !UFPSMeleeLightningComponent::IsEnemy(Target, Pawn)) return false;

    UWorld* World = Pawn->GetWorld();
    const FVector Forward2D = ChargeDir.GetSafeNormal2D(SMALL_NUMBER, Pawn->GetActorForwardVector().GetSafeNormal2D());
    const FVector TargetLoc = Target->GetActorLocation();
    const FVector PartingDir = ComputeShieldChargePartingDirection(Origin, TargetLoc, Forward2D);
    OutBossArrest = IsShieldChargeArrestTarget(Target);

    float TargetRadius = 34.f;
    if (const auto* Cap = Target->FindComponentByClass<UCapsuleComponent>())
        TargetRadius = Cap->GetScaledCapsuleRadius();
    const FVector ImpactPoint = TargetLoc - PartingDir * FMath::Min(FVector::Dist2D(TargetLoc, Origin), TargetRadius);
    FHitResult Hit(Target, Target->FindComponentByClass<UPrimitiveComponent>(), ImpactPoint, -PartingDir);
    Hit.bBlockingHit = true;
    Hit.Location = ImpactPoint;
    Hit.TraceStart = Origin + FVector(0.f, 0.f, 44.f);
    Hit.TraceEnd = TargetLoc;

    const float CounterMul = 1.f + float(FMath::Clamp(CounterStacks, 0, FMath::Max(0, Cast.CounterShockMaxStacks))) * Cast.CounterShockDamageBonusPerStack;
    float EffectiveDamage = Cast.Damage * CounterMul;
    float EffectiveStun = Cast.StunSeconds;
    // Path 1 Col 1 (碎甲重震): Boss/Lord arrest immediately detonates bonus shock damage & extra stun!
    if (OutBossArrest && Cast.ArrestWallBonusDamageRatio > 0.f)
    {
        EffectiveDamage *= (1.f + Cast.ArrestWallBonusDamageRatio);
        EffectiveStun += Cast.ArrestWallBonusStunSeconds;
    }

    const FColdSteelItem* ShieldItem = Profile->ActiveShield();
    const float ToughnessMul = FMath::Max(0.1f, Cast.ToughnessDamage / FMath::Max(1.f, MeleeToughness::ShieldChargeBase));
    FColdSteelSkillShot Shot = ColdSteelSkills::Snapshot(Pawn, ShieldItem, false);
    Shot.MasteryId = NAME_None; // TrainShieldCharge settles both shieldCharge & shieldMastery cleanly once per cast.
    Shot.bRifle = false;
    Shot.bPistol = false;
    Shot.bMelee = true;
    Shot.bMeleeStrike = true;
    Shot.WeakpointPercent = 0.f;
    Shot.AttackForm = EMonsterAttackForm::Blunt;
    Shot.AttackMeta = ShieldCharge::AttackMeta;
    Shot.ToughnessDamageMultiplier = ToughnessMul;

    FWeaponDamageResult DamageResult;
    const float Applied = ColdSteelSkills::ApplyHit(Pawn, Hit, EffectiveDamage, PartingDir, Shot, &DamageResult);
    OutKilled = Combat->IsDead();
    if (Applied <= 0.f && !OutKilled) return false;

    Pawn->NotifyConfirmedWeaponHit(Target, Applied, &DamageResult, false);
    if (!OutKilled)
    {
        // Path 1 Col 1 (碎甲重震): inflict Physical Vulnerability + Critical Vulnerability & arm wall-slam shock burst!
        if (Cast.PhysicalVulnerabilityBonus > 0.f || Cast.CritVulnerabilityStacks > 0)
        {
            if (auto* TargetStatus = UCombatStatusFormula::GetOrAdd(Target))
            {
                if (Cast.PhysicalVulnerabilityBonus > 0.f && Cast.PhysicalVulnerabilitySeconds > 0.f)
                    TargetStatus->AddPhysicalVulnerability(Cast.PhysicalVulnerabilityBonus, Cast.PhysicalVulnerabilitySeconds);
                if (Cast.CritVulnerabilityStacks > 0)
                    TargetStatus->AddCriticalVulnerability(Cast.CritVulnerabilityStacks);
            }
        }
        if (!OutBossArrest && Cast.ArrestWallBonusDamageRatio > 0.f)
        {
            Combat->ArmShieldChargeWallSlam(Pawn, Cast.Damage * CounterMul * Cast.ArrestWallBonusDamageRatio, Cast.ArrestWallBonusStunSeconds);
        }
        const bool bCapturedForCarry = Cast.bEarthshatterCore && !OutBossArrest
            && InOutCarriedTargets
            && Cast.EarthshatterMaxCarryTargets > 0
            && InOutCarriedTargets->Num() < Cast.EarthshatterMaxCarryTargets
            && Combat->CanBeShieldChargeCarried()
            && !InOutCarriedTargets->Contains(Target);
        if (bCapturedForCarry)
        {
            InOutCarriedTargets->Add(Target);
            // Zero parting shove: lock straight into rolling frontal carry stagger until terminal slam!
            Combat->ReceiveDirectedStun(Pawn, 0.45f, Forward2D, 0.f);
        }
        else
        {
            // Stun + directional forward/outward parting knockback through the unified terrain-aware impulse engine.
            Combat->ReceiveDirectedStun(Pawn, EffectiveStun, PartingDir, Cast.KnockbackCM);
        }
    }

    if (bPlayLocalFX && World)
    {
        if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
        {
            ShieldFX->EmitShieldBashImpact(Hit, PartingDir, false, OutBossArrest ? 1.35f : 1.12f, Pawn->FirstPersonCamera);
        }
    }
    if (!OutBossArrest)
    {
        UMeleeGuardComponent::BroadcastShieldCombatEvent(Pawn, 1, ImpactPoint, PartingDir, 1.12f, true);
    }
    else if (!Cast.bEarthshatterCore)
    {
        UMeleeGuardComponent::BroadcastShieldCombatEvent(Pawn, 2, ImpactPoint, PartingDir, 1.35f, true);
    }

    UE_LOG(LogTemp, Log, TEXT("[ShieldCharge] 撞击 目标=%s 伤害=%.1f 眩晕=%.2fs 击退=%.0fcm 减伤=%.0f%% 反震=%d 领主阻停=%d 击杀=%d"),
        *Target->GetName(), Applied, EffectiveStun, Cast.KnockbackCM, Cast.FrontalDamageReduction * 100.f, CounterStacks, OutBossArrest ? 1 : 0, OutKilled ? 1 : 0);
    return true;
}

int32 UOffhandShieldComponent::ExecuteAuthoritativeShieldChargeEarthshatter(AFPSGAMECharacter* Pawn, UColdSteelStatusModel* Profile,
    const FVector& Origin, const FShieldChargeCast& Cast, bool bArrestUpgraded, int32 CounterStacks,
    int32& OutKills, bool bPlayLocalFX, const TArray<TWeakObjectPtr<AActor>>* CarriedTargets)
{
    OutKills = 0;
    if (!Pawn || !Profile || !Pawn->HasAuthority() || !Cast.bEarthshatterCore) return 0;
    UWorld* World = Pawn->GetWorld();
    if (!World) return 0;

    TSet<AActor*> CarriedSet;
    if (CarriedTargets)
    {
        for (const TWeakObjectPtr<AActor>& Weak : *CarriedTargets)
        {
            AActor* Carried = Weak.Get();
            if (!IsValid(Carried)) continue;
            if (const auto* C = Carried->FindComponentByClass<UMonsterCombatComponent>(); C && !C->IsDead())
                CarriedSet.Add(Carried);
        }
    }

    const float RadiusCM = bArrestUpgraded ? Cast.EarthshatterArrestRadiusCM : Cast.EarthshatterRadiusCM;
    const float DamageRatio = bArrestUpgraded ? Cast.EarthshatterArrestDamageRatio : Cast.EarthshatterDamageRatio;
    const float WaveToughness = bArrestUpgraded ? Cast.EarthshatterArrestToughness : Cast.EarthshatterToughness;
    const float WaveStun = bArrestUpgraded ? Cast.EarthshatterArrestStunSeconds : Cast.EarthshatterStunSeconds;
    const float WaveKnockback = bArrestUpgraded ? Cast.EarthshatterArrestKnockbackCM : Cast.EarthshatterKnockbackCM;
    const float CounterMul = 1.f + float(FMath::Clamp(CounterStacks, 0, FMath::Max(0, Cast.CounterShockMaxStacks))) * Cast.CounterShockDamageBonusPerStack;
    const int32 CarryArrestStacks = (bArrestUpgraded && Cast.EarthshatterCarryArrestBonusPerTarget > 0.f)
        ? FMath::Min(CarriedSet.Num(), FMath::Max(0, Cast.EarthshatterCarryArrestBonusMaxStacks))
        : 0;
    const float CarryArrestMul = 1.f + float(CarryArrestStacks) * Cast.EarthshatterCarryArrestBonusPerTarget;
    const float WaveDamage = FMath::RoundToFloat(Cast.Damage * DamageRatio * CounterMul * CarryArrestMul);

    TArray<FOverlapResult> Overlaps;
    FCollisionQueryParams OverlapQuery(SCENE_QUERY_STAT(ShieldChargeEarthshatter), false, Pawn);
    FCollisionObjectQueryParams ObjParams;
    ObjParams.AddObjectTypesToQuery(ECC_Pawn);
    ObjParams.AddObjectTypesToQuery(ECC_WorldDynamic);
    ObjParams.AddObjectTypesToQuery(ECC_PhysicsBody);
    World->OverlapMultiByObjectType(Overlaps, Origin, FQuat::Identity, ObjParams, FCollisionShape::MakeSphere(RadiusCM + 80.f), OverlapQuery);

    FCollisionQueryParams OcclusionQuery(SCENE_QUERY_STAT(ShieldChargeEarthshatterOcc), true, Pawn);
    for (AActor* Carried : CarriedSet)
        if (IsValid(Carried)) OcclusionQuery.AddIgnoredActor(Carried);
    TSet<AActor*> Seen;
    int32 HitCount = 0;
    const FColdSteelItem* ShieldItem = Profile->ActiveShield();
    const float ToughnessMul = FMath::Max(0.1f, WaveToughness / FMath::Max(1.f, MeleeToughness::ShieldChargeBase));
    const FVector ProbeOrigin = Origin + FVector(0.f, 0.f, 44.f);

    for (const FOverlapResult& Ov : Overlaps)
    {
        AActor* Target = Ov.GetActor();
        if (!IsValid(Target) || Target == Pawn || Seen.Contains(Target)) continue;
        Seen.Add(Target);

        if (UWardBreakableGlass* Pane = UWardBreakableGlass::IntactPane(Target))
        {
            const FVector GlassPos = UWardBreakableGlass::TargetPoint(Target);
            if (FVector::Dist2D(GlassPos, Origin) <= RadiusCM)
                Pane->BreakAt(GlassPos, (GlassPos - Origin).GetSafeNormal2D(SMALL_NUMBER, FVector::ForwardVector));
            continue;
        }

        if (Target->ActorHasTag(TEXT("Friendly"))) continue;
        auto* Combat = Target->FindComponentByClass<UMonsterCombatComponent>();
        if (!Combat || Combat->IsDead() || !UFPSMeleeLightningComponent::IsEnemy(Target, Pawn)) continue;

        float TargetRadius = 34.f;
        if (const auto* Cap = Target->FindComponentByClass<UCapsuleComponent>())
            TargetRadius = Cap->GetScaledCapsuleRadius();
        const bool bIsCarried = CarriedSet.Contains(Target);
        const FVector TargetLoc = Target->GetActorLocation();
        if (!bIsCarried && FVector::Dist2D(TargetLoc, Origin) > RadiusCM + TargetRadius) continue;
        if (!bIsCarried && FMath::Abs(TargetLoc.Z - Origin.Z) > 220.f) continue;
        if (!bIsCarried && !MagicOcclusion::HasExposure(World, Target, ProbeOrigin, OcclusionQuery, Pawn)) continue;

        const FVector PushDir = (TargetLoc - Origin).GetSafeNormal2D(SMALL_NUMBER, Pawn->GetActorForwardVector().GetSafeNormal2D());
        const FVector ImpactPoint = TargetLoc - PushDir * FMath::Min(FVector::Dist2D(TargetLoc, Origin), TargetRadius);
        FHitResult Hit(Target, Target->FindComponentByClass<UPrimitiveComponent>(), ImpactPoint, -PushDir);
        Hit.bBlockingHit = true;
        Hit.Location = ImpactPoint;
        Hit.TraceStart = ProbeOrigin;
        Hit.TraceEnd = TargetLoc;

        FColdSteelSkillShot Shot = ColdSteelSkills::Snapshot(Pawn, ShieldItem, false);
        Shot.MasteryId = NAME_None;
        Shot.bRifle = false;
        Shot.bPistol = false;
        Shot.bMelee = true;
        Shot.bMeleeStrike = true;
        Shot.WeakpointPercent = 0.f;
        Shot.AttackForm = EMonsterAttackForm::Blunt;
        Shot.AttackMeta = ShieldCharge::AttackMeta;
        Shot.ToughnessDamageMultiplier = ToughnessMul;

        FWeaponDamageResult DamageResult;
        const float Applied = ColdSteelSkills::ApplyHit(Pawn, Hit, WaveDamage, PushDir, Shot, &DamageResult);
        const bool bKilled = Combat->IsDead();
        if (Applied <= 0.f && !bKilled) continue;

        Pawn->NotifyConfirmedWeaponHit(Target, Applied, &DamageResult, false);
        if (ColdSteelSkills::IsMasteryTrainingTarget(Pawn, Target))
        {
            ++HitCount;
            if (bKilled) ++OutKills;
        }
        if (!bKilled)
        {
            if (Cast.PhysicalVulnerabilityBonus > 0.f || Cast.CritVulnerabilityStacks > 0)
            {
                if (auto* TargetStatus = UCombatStatusFormula::GetOrAdd(Target))
                {
                    if (Cast.PhysicalVulnerabilityBonus > 0.f && Cast.PhysicalVulnerabilitySeconds > 0.f)
                        TargetStatus->AddPhysicalVulnerability(Cast.PhysicalVulnerabilityBonus, Cast.PhysicalVulnerabilitySeconds);
                    if (Cast.CritVulnerabilityStacks > 0)
                        TargetStatus->AddCriticalVulnerability(Cast.CritVulnerabilityStacks);
                }
            }
            if (!bIsCarried)
            {
                if (bArrestUpgraded && Combat->CanReceiveLaunchOrKnockdown())
                {
                    Combat->ReceiveForcedLaunch(Pawn, PushDir * 320.f + FVector(0.f, 0.f, 420.f), WaveStun);
                }
                else
                {
                    Combat->ReceiveDirectedStun(Pawn, WaveStun, PushDir, WaveKnockback);
                }
            }
        }
    }

    if (bPlayLocalFX)
    {
        if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
        {
            const float HalfH = Pawn->GetCapsuleComponent() ? Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 88.f;
            ShieldFX->EmitShieldChargeEarthshatter(Origin, Origin.Z - HalfH, RadiusCM, bArrestUpgraded, Pawn->FirstPersonCamera);
        }
        if (auto* ShieldAudio = World->GetSubsystem<UShieldAudioSubsystem>())
        {
            ShieldAudio->PlayCue(Pawn, EShieldAudioCue::Shockwave, Origin, false,
                bArrestUpgraded ? 1.12f : 1.0f, bArrestUpgraded ? 0.97f : 1.0f);
        }
    }
    UMeleeGuardComponent::BroadcastShieldCombatEvent(Pawn, bArrestUpgraded ? 4 : 3, Origin,
        Pawn->GetActorForwardVector().GetSafeNormal2D(), RadiusCM, true);

    UE_LOG(LogTemp, Log, TEXT("[ShieldCharge] 撼地终结 强化=%d 裹挟=%d(增伤层=%d) 半径=%.0fcm 伤害=%.1f 削韧=%.0f 命中=%d 击杀=%d"),
        bArrestUpgraded ? 1 : 0, CarriedSet.Num(), CarryArrestStacks, RadiusCM, WaveDamage, WaveToughness, HitCount, OutKills);
    return HitCount;
}

void UOffhandShieldComponent::ExecuteAuthoritativeShieldChargeCounterShock(AFPSGAMECharacter* Pawn, UColdSteelStatusModel* Profile,
    const FVector& Origin, const FShieldChargeCast& Cast, bool bPlayLocalFX)
{
    if (!Pawn || !Profile || !Pawn->HasAuthority() || Cast.CounterShockRadiusCM <= 0.f) return;
    UWorld* World = Pawn->GetWorld();
    if (!World) return;

    if (Cast.CounterShockStaminaRefund > 0.f)
    {
        Profile->RestoreShieldChargeStamina(Cast.CounterShockStaminaRefund);
    }

    TArray<FOverlapResult> Overlaps;
    FCollisionQueryParams OverlapQuery(SCENE_QUERY_STAT(ShieldChargeCounterShock), false, Pawn);
    FCollisionObjectQueryParams ObjParams;
    ObjParams.AddObjectTypesToQuery(ECC_Pawn);
    World->OverlapMultiByObjectType(Overlaps, Origin, FQuat::Identity, ObjParams,
        FCollisionShape::MakeSphere(Cast.CounterShockRadiusCM + 60.f), OverlapQuery);

    TSet<AActor*> Seen;
    for (const FOverlapResult& Ov : Overlaps)
    {
        AActor* Target = Ov.GetActor();
        if (!IsValid(Target) || Target == Pawn || Seen.Contains(Target) || Target->ActorHasTag(TEXT("Friendly"))) continue;
        Seen.Add(Target);
        auto* Combat = Target->FindComponentByClass<UMonsterCombatComponent>();
        if (!Combat || Combat->IsDead() || !UFPSMeleeLightningComponent::IsEnemy(Target, Pawn)) continue;
        float TargetRadius = 34.f;
        if (const auto* Cap = Target->FindComponentByClass<UCapsuleComponent>()) TargetRadius = Cap->GetScaledCapsuleRadius();
        if (FVector::Dist2D(Target->GetActorLocation(), Origin) > Cast.CounterShockRadiusCM + TargetRadius) continue;
        if (Cast.CounterShockWeaknessStacks > 0)
        {
            if (auto* TargetStatus = UCombatStatusFormula::GetOrAdd(Target))
                TargetStatus->AddWeakness(Cast.CounterShockWeaknessStacks);
        }
    }

    if (bPlayLocalFX)
    {
        if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
            ShieldFX->EmitShieldChargeCounterShock(Origin + FVector(0.f, 0.f, 44.f), Cast.CounterShockRadiusCM, Pawn->FirstPersonCamera);
        if (auto* ShieldAudio = World->GetSubsystem<UShieldAudioSubsystem>())
            ShieldAudio->PlayCue(Pawn, EShieldAudioCue::Shockwave, Origin + FVector(0.f, 0.f, 44.f), false, 0.90f, 1.02f);
    }
    UMeleeGuardComponent::BroadcastShieldCombatEvent(Pawn, 8, Origin + FVector(0.f, 0.f, 44.f),
        Pawn->GetActorForwardVector().GetSafeNormal2D(), Cast.CounterShockRadiusCM, bPlayLocalFX);
}
