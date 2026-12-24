#include "OffhandShieldComponent.h"
#include "OffhandShieldAssets.h"
#include "ShieldAudioSubsystem.h"
#include "ShieldImpactFXSubsystem.h"
#include "../MeleeGuardComponent.h"
#include "../FPSImpactFXSubsystem.h"
#include "../FPSMeleeLightningComponent.h"
#include "../../FPSGAMECharacter.h"
#include "../../Dungeons/WardBreakableGlass.h"
#include "../../Monsters/MonsterCombatComponent.h"
#include "../../Monsters/FPSCombatHealthComponent.h"
#include "../../Monsters/BoundCongregateCaptureComponent.h"
#include "../../Monsters/BellowSacProjectile.h"
#include "../../Monsters/M08AirCannonProjectile.h"
#include "../../Monsters/M14MucusProjectile.h"
#include "../../Monsters/PoisonMaggotProjectile.h"
#include "../../Monsters/RootCrownNeedleProjectile.h"
#include "../../Monsters/WitchProjectile.h"
#include "../../Movement/PlayerGuardBreakComponent.h"
#include "../../Combat/CombatStatusFormula.h"
#include "../../Multiplayer/ColdSteelPlayerState.h"
#include "../../Skills/ColdSteelSkillRules.h"
#include "../../Skills/LightningHasteSpeed.h"
#include "../../Skills/MagicOcclusion.h"
#include "../../Skills/MeleeToughnessTuning.h"
#include "../../Skills/ShieldSlamTypes.h"
#include "../../Skills/ShieldChargeTypes.h"
#include "../../UI/ColdSteelStatusModel.h"
#include "Components/CapsuleComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"

namespace
{
bool ResolveShieldSlamFanTarget(UWorld* World, AFPSGAMECharacter* Pawn, const FVector& Origin, const FVector& Forward2D,
    float RangeCM, float HalfAngleDeg, AActor* Target, const FCollisionQueryParams& OcclusionQuery, FHitResult& OutHit)
{
    if (!World || !Pawn || !IsValid(Target) || Target == Pawn) return false;
    if (Target->ActorHasTag(TEXT("Friendly"))) return false;
    auto* Combat = Target->FindComponentByClass<UMonsterCombatComponent>();
    if (!Combat || Combat->IsDead() || !UFPSMeleeLightningComponent::IsEnemy(Target, Pawn)) return false;

    const FVector TargetLoc = Target->GetActorLocation();
    float TargetRadius = 32.f;
    float TargetHalfHeight = 88.f;
    if (const auto* Cap = Target->FindComponentByClass<UCapsuleComponent>())
    {
        TargetRadius = Cap->GetScaledCapsuleRadius();
        TargetHalfHeight = Cap->GetScaledCapsuleHalfHeight();
    }

    const float DZ = TargetLoc.Z - Origin.Z;
    if (DZ + TargetHalfHeight < ShieldSlam::VerticalMinOffsetCM || DZ - TargetHalfHeight > ShieldSlam::VerticalMaxOffsetCM)
        return false;

    const FVector Delta2D(TargetLoc.X - Origin.X, TargetLoc.Y - Origin.Y, 0.f);
    const float Dist2D = Delta2D.Size();
    if (Dist2D > RangeCM + TargetRadius) return false;

    // Close-range body-overlap grace (< 95 cm + radius) ensures enemies hugging right beside
    // the swinging buckler arc are never missed by narrow cone edges.
    if (Dist2D > 95.f + TargetRadius)
    {
        const FVector Dir2D = Delta2D / FMath::Max(1.f, Dist2D);
        const float CosHalf = FMath::Cos(FMath::DegreesToRadians(HalfAngleDeg));
        if (FVector::DotProduct(Forward2D, Dir2D) < CosHalf) return false;
    }

    // Shared area-skill occlusion: hollow barriers (railings/fences) never block, solid walls do.
    if (!MagicOcclusion::HasExposure(World, Target, Origin, OcclusionQuery, Pawn)) return false;

    const FVector ImpactDir = Dist2D > 1.f ? (Delta2D / Dist2D) : Forward2D;
    const FVector ImpactPoint = TargetLoc - ImpactDir * FMath::Min(Dist2D, TargetRadius);
    OutHit = FHitResult(Target, Target->FindComponentByClass<UPrimitiveComponent>(), ImpactPoint, -ImpactDir);
    OutHit.bBlockingHit = true;
    OutHit.Location = ImpactPoint;
    OutHit.TraceStart = Origin;
    OutHit.TraceEnd = TargetLoc;
    return true;
}
template<typename TProjectile>
void ShatterHostileProjectilesOfType(UWorld* World, const FVector& Origin, const FVector& Forward2D,
    float MaxRangeCM, float CosHalf, int32& InOutShattered)
{
    TArray<AActor*> ToDestroy;
    for (TActorIterator<TProjectile> It(World); It; ++It)
    {
        AActor* Proj = *It;
        if (!IsValid(Proj) || Proj->IsActorBeingDestroyed()) continue;
        const FVector ProjLoc = Proj->GetActorLocation();
        const float DZ = ProjLoc.Z - Origin.Z;
        if (DZ < ShieldSlam::VerticalMinOffsetCM || DZ > ShieldSlam::VerticalMaxOffsetCM) continue;
        const FVector Delta2D(ProjLoc.X - Origin.X, ProjLoc.Y - Origin.Y, 0.f);
        const float Dist = Delta2D.Size();
        if (Dist <= MaxRangeCM && (Dist <= 95.f || FVector::DotProduct(Forward2D, Delta2D / FMath::Max(1.f, Dist)) >= CosHalf))
        {
            ToDestroy.Add(Proj);
        }
    }
    for (AActor* Proj : ToDestroy)
    {
        if (IsValid(Proj))
        {
            Proj->Destroy();
            ++InOutShattered;
        }
    }
}
}

bool UOffhandShieldComponent::IsShieldSlamBracing() const
{
    return bSlamActive && SlamAge >= 0.f && SlamAge <= 0.40f && SlamCastSnapshot.CastFrontalDamageReduction > 0.f;
}

float UOffhandShieldComponent::GetShieldSlamCastDamageReduction() const
{
    return IsShieldSlamBracing() ? FMath::Clamp(SlamCastSnapshot.CastFrontalDamageReduction, 0.f, 0.9f) : 0.f;
}

FString UOffhandShieldComponent::ShieldSlamStatusText() const
{
    if (!bEquipped) return TEXT("需装备盾牌");
    if (IsShieldThrowActive()) return TEXT("盾牌未归手");
    const auto* ActiveModel = Model.Get();
    if (!ActiveModel && GetOwner() && GetOwner()->GetGameInstance())
        ActiveModel = GetOwner()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (!ActiveModel || !ActiveModel->IsSkillLearned(ShieldSlam::SkillId)) return TEXT("未习得");
    if (ActiveModel->ShieldSlamCooldown() > 0.f) return TEXT("冷却中");
    const auto Cast = ActiveModel->ShieldSlamStats();
    if (!ActiveModel->CanSpendStamina(Cast.StaminaCost)) return TEXT("体力不足");
    return FString();
}

void UOffhandShieldComponent::GetShieldSlamCameraMotion(FVector& OutLoc, FRotator& OutRot, float& OutFOV) const
{
    OutLoc = FVector::ZeroVector;
    OutRot = FRotator::ZeroRotator;
    OutFOV = 0.f;
    if (!bSlamActive) return;
    ShieldSlam::SampleCamera(SlamAge, SlamImpactAge, SlamImpactStrength, SlamMissApexAge, OutLoc, OutRot, OutFOV, SlamHitStopDuration);
}

void UOffhandShieldComponent::PlayShieldSlamAudio(bool bImpact, const FVector& CuePos, bool bWorldOnly, int32 HitCount) const
{
    UWorld* World = GetWorld();
    auto* ShieldAudio = World ? World->GetSubsystem<UShieldAudioSubsystem>() : nullptr;
    if (!ShieldAudio) return;

    const AActor* OwnerActor = GetOwner();
    if (!bImpact)
    {
        // Crisp muffled shield sweep (slightly fuller pitch for heavy slam; zero 0.50x pitch-stretch distortion).
        ShieldAudio->PlayCue(OwnerActor, EShieldAudioCue::Whoosh, CuePos, true,
            bWorldOnly ? 0.85f : 1.0f, bWorldOnly ? 0.90f : 0.95f);
        return;
    }
    if (bWorldOnly)
    {
        ShieldAudio->PlayCue(OwnerActor, EShieldAudioCue::WallBossStop, CuePos, false, 0.95f, 1.0f);
        return;
    }
    const float CrowdGain = FMath::Lerp(1.0f, 1.18f, FMath::Clamp(float(HitCount - 1) / 3.f, 0.f, 1.f));
    ShieldAudio->PlayCue(OwnerActor, EShieldAudioCue::BashHit, CuePos, false, CrowdGain, 0.96f);
}

bool UOffhandShieldComponent::BeginShieldSlam()
{
    auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Pawn || !bEquipped || bSlamActive || IsShieldThrowActive() || !CanOperateLeftHand()) return false;
    // Allow crisp combo-cancel from Shield Charge post-rush arrest/brake straight into Shield Slam (especially Core B).
    if (bChargeActive)
    {
        if (!bChargeArrested && ChargeAge < ShieldCharge::RushEndSeconds) return false;
    }
    if (!Animations.Contains(OffhandShieldAssets::ClipSlam)) return false;

    UColdSteelStatusModel* ActiveModel = Model.Get();
    if (!ActiveModel && Pawn->GetGameInstance())
        ActiveModel = Pawn->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (!ActiveModel || !ActiveModel->IsSkillLearned(ShieldSlam::SkillId))
    {
        if (ActiveModel) ActiveModel->PostNotice(TEXT("尚未习得盾牌猛击"), TEXT("按 P 打开技能树，在盾牌系学习"));
        return false;
    }
    if (ActiveModel->ShieldSlamCooldown() > 0.f) return false;
    if (UBoundCongregateCaptureComponent::IsCaptured(Pawn)) return false;
    if (const auto* Broken = Pawn->FindComponentByClass<UPlayerGuardBreakComponent>(); Broken && Broken->IsActive()) return false;
    if (const auto* Status = Pawn->FindComponentByClass<UCombatStatusFormula>(); Status && Status->BlocksMovement()) return false;
    if (const auto* Health = Pawn->FindComponentByClass<UFPSCombatHealthComponent>(); Health && Health->IsDead()) return false;
    if (Pawn->IsCastBlockingLeftHandAction()) return false;
    if (!Pawn->CanStartQuickCombatPriority()) return false;

    const FShieldSlamCast Cast = ActiveModel->ShieldSlamStats();
    if (!ActiveModel->CanSpendStamina(Cast.StaminaCost))
    {
        ActiveModel->PostNotice(TEXT("体力不足"), FString::Printf(TEXT("盾牌猛击需要 %.0f 点体力"), Cast.StaminaCost));
        return false;
    }

    const bool bAuthority = Pawn->HasAuthority();
    if (bAuthority)
    {
        if (!ActiveModel->CommitShieldSlamCast(Cast)) return false;
    }

    if (bChargeActive)
    {
        FinishShieldCharge(false);
    }

    Pawn->InterruptActionsForPriority(false);
    Pawn->ExitSprintForWeapon();
    bEquipping = false;
    bAttackYielding = false;
    bGuardPresentation = false;
    bSlamActive = true;
    bSlamSweepFXDone = false;
    bSlamContactDone = false;
    bSlamUsedClientRPC = !bAuthority;
    SlamCastSnapshot = Cast;
    SlamFanSlot = INDEX_NONE;
    SlamAge = 0.f;
    SlamImpactAge = -1.f;
    SlamImpactStrength = 0.f;
    SlamHitStopRemaining = 0.f;
    SlamHitStopDuration = 0.f;
    SlamMissApexAge = -1.f;

    SetClip(OffhandShieldAssets::ClipSlam, false, 0.014f);
    PlayShieldSlamAudio(false, Pawn->GetActorLocation(), false);
    Pawn->RefreshQuickCombatCamera();
    return true;
}

void UOffhandShieldComponent::CancelShieldSlam()
{
    if (!bSlamActive) return;
    bSlamActive = false;
    bSlamSweepFXDone = false;
    bSlamContactDone = false;
    bSlamUsedClientRPC = false;
    SlamFanSlot = INDEX_NONE;
    SlamAge = 0.f;
    SlamImpactAge = -1.f;
    SlamImpactStrength = 0.f;
    SlamHitStopRemaining = 0.f;
    SlamHitStopDuration = 0.f;
    SlamMissApexAge = -1.f;
}

void UOffhandShieldComponent::NotifyShieldSlamServerHits(int32 HitCount)
{
    if (!bSlamActive || HitCount <= 0) return;
    SlamImpactAge = 0.f;
    SlamImpactStrength = ShieldSlam::ImpactScaleFor(HitCount);
    SlamHitStopDuration = ShieldSlam::HitStopFor(1.f, HitCount);
    SlamHitStopRemaining = FMath::Max(SlamHitStopRemaining, SlamHitStopDuration);
    SlamMissApexAge = -1.f;
    if (UWorld* World = GetWorld())
    {
        if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
            ShieldFX->NotifyShieldSlamImpact(SlamFanSlot, HitCount);
    }
    if (auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner()))
    {
        PlayShieldSlamAudio(true, Pawn->GetActorLocation() + Pawn->GetActorForwardVector() * 110.f, false, HitCount);
        Pawn->RefreshQuickCombatCamera();
    }
}

void UOffhandShieldComponent::AdvanceShieldSlam(float Delta)
{
    if (!bSlamActive) return;
    auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Pawn || !bEquipped || !CanOperateLeftHand())
    {
        CancelShieldSlam();
        return;
    }

    const float SafeDelta = FMath::Max(0.f, Delta);
    if (SlamImpactAge >= 0.f)
        SlamImpactAge += SafeDelta;
    if (SlamMissApexAge >= 0.f)
        SlamMissApexAge += SafeDelta;

    if (SlamHitStopRemaining > 0.f)
    {
        SlamHitStopRemaining = FMath::Max(0.f, SlamHitStopRemaining - SafeDelta);
        return;
    }

    const float Speed = LightningHaste::ActionSpeed(Pawn);
    SlamAge += SafeDelta * Speed;

    // Launch swept 120-deg optical air-refraction arc + staggered ground dust wake right as the outward whip begins (72 ms).
    if (!bSlamSweepFXDone && SlamAge >= ShieldSlam::WindupSeconds)
    {
        bSlamSweepFXDone = true;
        if (UWorld* World = GetWorld())
        {
            if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
            {
                const FTransform Aim = Pawn->GetMeleeAimTransform();
                const FVector Forward = Aim.GetUnitAxis(EAxis::X).GetSafeNormal2D(SMALL_NUMBER, Pawn->GetActorForwardVector().GetSafeNormal2D());
                const FVector Origin = Pawn->GetActorLocation() + FVector(0.f, 0.f, 48.f);
                const FShieldSlamCast& SlamCast = SlamCastSnapshot;
                SlamFanSlot = ShieldFX->EmitShieldSlamSweep(
                    Origin + Forward * 18.f, Forward, SlamCast.RangeCM, SlamCast.FanHalfAngleDegrees,
                    Pawn->FirstPersonCamera, true);
            }
        }
    }

    if (!bSlamContactDone && SlamAge >= ShieldSlam::ContactSeconds)
    {
        bSlamContactDone = true;
        TriggerShieldSlamContact();
    }

    if (SlamImpactStrength <= 0.f && SlamMissApexAge < 0.f && SlamAge >= ShieldSlam::ApexSeconds)
    {
        SlamMissApexAge = 0.f;
    }

    if (SlamAge >= ShieldSlam::LengthSeconds)
    {
        bSlamActive = false;
        bSlamSweepFXDone = false;
        bSlamContactDone = false;
        bSlamUsedClientRPC = false;
        SlamFanSlot = INDEX_NONE;
        SlamAge = 0.f;
        SlamImpactAge = -1.f;
        SlamImpactStrength = 0.f;
        SlamHitStopRemaining = 0.f;
        SlamHitStopDuration = 0.f;
        SlamMissApexAge = -1.f;
        if (Animations.Contains(OffhandShieldAssets::ClipIdle))
            SetClip(OffhandShieldAssets::ClipIdle, true, 0.05f);
    }
}

void UOffhandShieldComponent::AdvanceShieldSlamAftershock(float Delta)
{
    if (!bSlamAftershockPending) return;
    auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    const auto* Health = Pawn ? Pawn->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
    if (!Pawn || !Pawn->HasAuthority() || (Health && Health->IsDead()))
    {
        bSlamAftershockPending = false;
        return;
    }
    SlamAftershockRemaining -= FMath::Max(0.f, Delta);
    if (SlamAftershockRemaining > 0.f) return;

    bSlamAftershockPending = false;
    UColdSteelStatusModel* ActiveModel = Model.Get();
    if (!ActiveModel && Pawn->GetGameInstance())
        ActiveModel = Pawn->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (!ActiveModel) return;

    int32 WaveKills = 0;
    const FVector NowOrigin = Pawn->GetActorLocation();
    const int32 WaveHits = ExecuteAuthoritativeShieldSlamAftershock(Pawn, ActiveModel, NowOrigin, SlamCastSnapshot, WaveKills, true);
    if (WaveHits > 0 || WaveKills > 0)
        ActiveModel->TrainShieldSlam(WaveHits, WaveKills);
}

void UOffhandShieldComponent::TriggerShieldSlamContact()
{
    auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    UWorld* World = GetWorld();
    if (!Pawn || !World) return;

    const FTransform Aim = Pawn->GetMeleeAimTransform();
    const FVector Forward = Aim.GetUnitAxis(EAxis::X).GetSafeNormal2D(SMALL_NUMBER, Pawn->GetActorForwardVector().GetSafeNormal2D());
    const FVector Origin = Pawn->GetActorLocation() + FVector(0.f, 0.f, 45.f);

    UColdSteelStatusModel* ActiveModel = Model.Get();
    if (!ActiveModel && Pawn->GetGameInstance())
        ActiveModel = Pawn->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (!ActiveModel) return;

    const FShieldSlamCast& SlamCast = SlamCastSnapshot;

    // Fallback if a large single frame skipped past WindupSeconds straight into ContactSeconds.
    if (!bSlamSweepFXDone)
    {
        bSlamSweepFXDone = true;
        if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
        {
            SlamFanSlot = ShieldFX->EmitShieldSlamSweep(
                Origin + Forward * 18.f, Forward, SlamCast.RangeCM, SlamCast.FanHalfAngleDegrees,
                Pawn->FirstPersonCamera, true);
        }
    }

    if (bSlamUsedClientRPC && !Pawn->HasAuthority())
    {
        // Remote client: request server-authoritative commit + fan AOE knockback & settlement.
        if (auto* PS = Pawn->GetPlayerState<AColdSteelPlayerState>())
            PS->RequestShieldSlam(ShieldInstance, Origin, Forward);
        if (SlamCast.bGaleBlastCore)
        {
            if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
            {
                const float HalfH = Pawn->GetCapsuleComponent() ? Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 88.f;
                ShieldFX->EmitShieldChargeBurst(Origin + Forward * 50.f, Forward, Pawn->GetActorLocation().Z - HalfH, Pawn->FirstPersonCamera, true);
            }
            if (auto* ShieldAudio = World->GetSubsystem<UShieldAudioSubsystem>())
                ShieldAudio->PlayCue(Pawn, EShieldAudioCue::Shockwave, Origin + Forward * 50.f, false, 1.0f, 1.0f);
        }
        // Lightweight client-predicted wall impact feedback when slamming directly into solid scenery.
        FHitResult ClientWallHit;
        FCollisionQueryParams ClientWallQuery(SCENE_QUERY_STAT(ShieldSlamWallClient), false, Pawn);
        if (World->LineTraceSingleByChannel(ClientWallHit, Origin, Origin + Forward * FMath::Min(170.f, SlamCast.RangeCM * 0.55f), ECC_Visibility, ClientWallQuery)
            && ClientWallHit.bBlockingHit && ClientWallHit.GetActor()
            && !Cast<APawn>(ClientWallHit.GetActor())
            && !ClientWallHit.GetActor()->FindComponentByClass<UMonsterCombatComponent>())
        {
            SlamImpactAge = 0.f;
            SlamImpactStrength = 0.82f;
            SlamHitStopDuration = ShieldSlam::HitStopWallSeconds;
            SlamHitStopRemaining = SlamHitStopDuration;
            SlamMissApexAge = -1.f;
            if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
                ShieldFX->EmitShieldBashImpact(ClientWallHit, Forward, true, 1.05f, Pawn->FirstPersonCamera);
            PlayShieldSlamAudio(true, ClientWallHit.ImpactPoint, true, 1);
            Pawn->RefreshQuickCombatCamera();
        }
        return;
    }

    int32 Kills = 0;
    const int32 Hits = ExecuteAuthoritativeShieldSlamFan(Pawn, ActiveModel, Origin, Forward, SlamCast, Kills, true);
    ActiveModel->TrainShieldSlam(Hits, Kills);
    // Core B (铁壁反杀): schedule 0.28s delayed 360-deg Bastion Aftershock!
    if (SlamCast.bBastionCounterCore && SlamCast.AftershockDelaySeconds > 0.f)
    {
        bSlamAftershockPending = true;
        SlamAftershockRemaining = SlamCast.AftershockDelaySeconds;
        SlamAftershockOrigin = Pawn->GetActorLocation();
    }

    if (Hits > 0)
    {
        SlamImpactAge = 0.f;
        SlamImpactStrength = ShieldSlam::ImpactScaleFor(Hits);
        SlamHitStopDuration = ShieldSlam::HitStopFor(1.f, Hits);
        SlamHitStopRemaining = SlamHitStopDuration;
        SlamMissApexAge = -1.f;
        if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
            ShieldFX->NotifyShieldSlamImpact(SlamFanSlot, Hits);
        PlayShieldSlamAudio(true, Origin + Forward * 120.f, false, Hits);
        Pawn->RefreshQuickCombatCamera();
        return;
    }

    // Air or solid wall feedback when no enemy stood in the fan.
    FHitResult WallHit;
    FCollisionQueryParams WallQuery(SCENE_QUERY_STAT(ShieldSlamWall), false, Pawn);
    if (World->LineTraceSingleByChannel(WallHit, Origin, Origin + Forward * FMath::Min(170.f, SlamCast.RangeCM * 0.55f), ECC_Visibility, WallQuery)
        && WallHit.bBlockingHit && WallHit.GetActor() && !Cast<APawn>(WallHit.GetActor())
        && !WallHit.GetActor()->FindComponentByClass<UMonsterCombatComponent>())
    {
        SlamImpactAge = 0.f;
        SlamImpactStrength = 0.82f;
        SlamHitStopDuration = ShieldSlam::HitStopWallSeconds;
        SlamHitStopRemaining = SlamHitStopDuration;
        SlamMissApexAge = -1.f;
        if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
        {
            ShieldFX->EmitShieldBashImpact(WallHit, Forward, true, 1.05f, Pawn->FirstPersonCamera);
        }
        PlayShieldSlamAudio(true, WallHit.ImpactPoint, true, 1);
        UMeleeGuardComponent::BroadcastShieldCombatEvent(Pawn, 2, WallHit.ImpactPoint, Forward, 1.05f, true);
        Pawn->RefreshQuickCombatCamera();
    }
    else
    {
        // Open-air sweep air-shear roar at contact peak so empty swings still sound hefty & crisp.
        PlayShieldSlamAudio(false, Origin + Forward * 95.f, true, 0);
    }
}

int32 UOffhandShieldComponent::ExecuteAuthoritativeShieldSlamFan(AFPSGAMECharacter* Pawn, UColdSteelStatusModel* Profile,
    const FVector& Origin, const FVector& Forward, const FShieldSlamCast& Cast, int32& OutKills, bool bPlayLocalFX)
{
    OutKills = 0;
    if (!Pawn || !Profile || !Pawn->HasAuthority()) return 0;
    UWorld* World = Pawn->GetWorld();
    if (!World) return 0;

    const FVector Forward2D = Forward.GetSafeNormal2D(SMALL_NUMBER, Pawn->GetActorForwardVector().GetSafeNormal2D());
    const float MaxRangeCM = Cast.bGaleBlastCore ? FMath::Max(Cast.RangeCM, Cast.GaleWaveRangeCM) : Cast.RangeCM;
    const float SearchRadius = MaxRangeCM + 120.f;
    TArray<FOverlapResult> Overlaps;
    FCollisionQueryParams OverlapQuery(SCENE_QUERY_STAT(ShieldSlamFan), false, Pawn);
    FCollisionObjectQueryParams ObjParams;
    ObjParams.AddObjectTypesToQuery(ECC_Pawn);
    ObjParams.AddObjectTypesToQuery(ECC_WorldDynamic);
    ObjParams.AddObjectTypesToQuery(ECC_PhysicsBody);
    World->OverlapMultiByObjectType(Overlaps, Origin, FQuat::Identity, ObjParams, FCollisionShape::MakeSphere(SearchRadius), OverlapQuery);

    FCollisionQueryParams OcclusionQuery(SCENE_QUERY_STAT(ShieldSlamOcclusion), true, Pawn);
    TSet<AActor*> Seen;
    int32 HitCount = 0;
    int32 RefluxUsed = 0;
    int32 ShatteredProjectiles = 0;
    int32 WakeFXCount = 0;
    const FColdSteelItem* ShieldItem = Profile->ActiveShield();
    const float CosHalf = FMath::Cos(FMath::DegreesToRadians(Cast.FanHalfAngleDegrees));
    const auto* PawnHP = Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
    const float PlayerMaxHP = (PawnHP && PawnHP->MaxHealth > 1.f) ? PawnHP->MaxHealth : 200.f;

    // Core B (铁壁反杀): activate 5s bastion guard buff immediately on swing contact!
    if (Cast.bBastionCounterCore && Cast.BastionSeconds > 0.f)
    {
        if (auto* SelfStatus = UCombatStatusFormula::GetOrAdd(Pawn))
        {
            SelfStatus->AddShieldSlamBastion(Cast.BastionSeconds, Cast.BastionGuardStaminaReduction, Cast.BastionParryWindowBonus);
        }
    }

    // Core A (气浪重锤): emit forward compressed air bow-wave visual & shatter hostile projectiles inside the 8.0m frontal wave cone!
    // Monster projectiles use trace-driven NoCollision ticks, so scan exact projectile classes directly.
    if (Cast.bGaleBlastCore)
    {
        if (bPlayLocalFX)
        {
            if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
            {
                const float HalfH = Pawn->GetCapsuleComponent() ? Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 88.f;
                ShieldFX->EmitShieldChargeBurst(Origin + Forward2D * 50.f, Forward2D, Pawn->GetActorLocation().Z - HalfH,
                    Pawn->FirstPersonCamera, true);
            }
            if (auto* ShieldAudio = World->GetSubsystem<UShieldAudioSubsystem>())
                ShieldAudio->PlayCue(Pawn, EShieldAudioCue::Shockwave, Origin + Forward2D * 50.f, false, 1.0f, 1.0f);
        }
        UMeleeGuardComponent::BroadcastShieldCombatEvent(Pawn, 5, Origin + Forward2D * 50.f, Forward2D, MaxRangeCM, true);
        ShatterHostileProjectilesOfType<ABellowSacProjectile>(World, Origin, Forward2D, MaxRangeCM, CosHalf, ShatteredProjectiles);
        ShatterHostileProjectilesOfType<AM08AirCannonProjectile>(World, Origin, Forward2D, MaxRangeCM, CosHalf, ShatteredProjectiles);
        ShatterHostileProjectilesOfType<AM14MucusProjectile>(World, Origin, Forward2D, MaxRangeCM, CosHalf, ShatteredProjectiles);
        ShatterHostileProjectilesOfType<APoisonMaggotProjectile>(World, Origin, Forward2D, MaxRangeCM, CosHalf, ShatteredProjectiles);
        ShatterHostileProjectilesOfType<ARootCrownNeedleProjectile>(World, Origin, Forward2D, MaxRangeCM, CosHalf, ShatteredProjectiles);
        ShatterHostileProjectilesOfType<AWitchProjectile>(World, Origin, Forward2D, MaxRangeCM, CosHalf, ShatteredProjectiles);
    }

    for (const FOverlapResult& Ov : Overlaps)
    {
        AActor* Target = Ov.GetActor();
        if (!IsValid(Target) || Target == Pawn || Seen.Contains(Target)) continue;
        Seen.Add(Target);

        // Breakable dungeon glass inside the frontal cone shatters cleanly too.
        if (UWardBreakableGlass* Pane = UWardBreakableGlass::IntactPane(Target))
        {
            const FVector GlassPos = UWardBreakableGlass::TargetPoint(Target);
            const FVector Delta2D(GlassPos.X - Origin.X, GlassPos.Y - Origin.Y, 0.f);
            if (Delta2D.Size() <= MaxRangeCM
                && FVector::DotProduct(Forward2D, Delta2D.GetSafeNormal()) >= CosHalf)
            {
                Pane->BreakAt(GlassPos, Forward2D);
            }
            continue;
        }

        FHitResult Hit;
        if (!ResolveShieldSlamFanTarget(World, Pawn, Origin, Forward2D, MaxRangeCM, Cast.FanHalfAngleDegrees, Target, OcclusionQuery, Hit))
            continue;

        auto* Combat = Target->FindComponentByClass<UMonsterCombatComponent>();
        if (!Combat || Combat->IsDead()) continue;

        float TargetRadius = 32.f;
        if (const auto* Cap = Target->FindComponentByClass<UCapsuleComponent>())
            TargetRadius = Cap->GetScaledCapsuleRadius();
        const float Dist2D = FVector::Dist2D(Target->GetActorLocation(), Origin);
        const bool bFarWaveHit = Cast.bGaleBlastCore && (Dist2D > Cast.RangeCM + TargetRadius);
        const bool bWasBroken = Combat->IsToughnessBroken();

        float HitDamage = bFarWaveHit ? FMath::RoundToFloat(Cast.Damage * Cast.GaleWaveDamageRatio) : Cast.Damage;
        const float HitToughness = bFarWaveHit ? Cast.GaleWaveToughness : Cast.ToughnessDamage;
        const float HitKnockback = bFarWaveHit ? Cast.GaleWaveKnockbackCM : Cast.KnockbackCM;
        // Core A (气浪重锤): near-zone toughness-broken foes take +45% execution damage!
        if (Cast.bGaleBlastCore && !bFarWaveHit && bWasBroken && Cast.BrokenExecuteBonus > 0.f)
        {
            HitDamage = FMath::RoundToFloat(HitDamage * (1.f + Cast.BrokenExecuteBonus));
        }

        const float ToughnessMul = FMath::Max(0.1f, HitToughness / FMath::Max(1.f, MeleeToughness::ShieldSlamBase));
        FColdSteelSkillShot Shot = ColdSteelSkills::Snapshot(Pawn, ShieldItem, false);
        Shot.MasteryId = NAME_None;
        Shot.bRifle = false;
        Shot.bPistol = false;
        Shot.bMelee = true;
        Shot.bMeleeStrike = true;
        Shot.WeakpointPercent = 0.f;
        Shot.AttackForm = EMonsterAttackForm::Blunt;
        Shot.AttackMeta = ShieldSlam::AttackMeta;
        Shot.ToughnessDamageMultiplier = ToughnessMul;

        const FVector PushDir = (Target->GetActorLocation() - Pawn->GetActorLocation()).GetSafeNormal2D(SMALL_NUMBER, Forward2D);
        FWeaponDamageResult DamageResult;
        const float Applied = ColdSteelSkills::ApplyHit(Pawn, Hit, HitDamage, PushDir, Shot, &DamageResult);
        const bool bKilled = Combat->IsDead();
        const bool bTrainTarget = ColdSteelSkills::IsMasteryTrainingTarget(Pawn, Target);
        if (Applied > 0.f || bKilled)
        {
            if (bTrainTarget)
            {
                ++HitCount;
                if (bKilled) ++OutKills;
            }
            Pawn->NotifyConfirmedWeaponHit(Target, Applied, &DamageResult, false);

            // Path 2 Col 0 (磐石护盾): build temporary steel Aegis shield per enemy hit!
            if (Cast.AegisDefenseMultiplier > 0.f && Cast.AegisMaxHpCapRatio > 0.f && Cast.AegisSeconds > 0.f)
            {
                const float AddShield = FMath::Max(8.f, Cast.ShieldPhysicalDefense * Cast.AegisDefenseMultiplier);
                if (auto* SelfStatus = UCombatStatusFormula::GetOrAdd(Pawn))
                    SelfStatus->AddShieldSlamAegis(AddShield, PlayerMaxHP * Cast.AegisMaxHpCapRatio, Cast.AegisSeconds);
            }

            // Path 3 Col 1 (横扫回涌): hit=1 trigger, kill=2 triggers (capped at 5) -> refunds stamina & shortens Slam + Charge CD!
            if (Cast.RefluxMaxTriggers > 0 && RefluxUsed < Cast.RefluxMaxTriggers)
            {
                const int32 Gain = FMath::Min(bKilled ? 2 : 1, Cast.RefluxMaxTriggers - RefluxUsed);
                if (Gain > 0)
                {
                    RefluxUsed += Gain;
                    Profile->ApplyShieldSlamReflux(
                        Cast.RefluxCooldownRefund * float(Gain),
                        Cast.RefluxCooldownRefund * float(Gain),
                        Cast.RefluxStaminaRefund * float(Gain));
                }
            }

            if (!bKilled)
            {
                // Shield gunsmith modification: optional slam bleed trigger when configured on a shield part
                if (Cast.ModBleedChance > 0.f && Cast.ModBleedStacks > 0
                    && (Cast.ModBleedChance >= 1.f - KINDA_SMALL_NUMBER || FMath::FRand() < Cast.ModBleedChance))
                {
                    if (auto* TargetStatus = UCombatStatusFormula::GetOrAdd(Target))
                        TargetStatus->AddBleedingHit(Pawn, Cast.ModBleedStacks, Hit, Cast.ModBleedDurationSeconds);
                }
                // Path 1 Col 1 (震骨碎阵): Armor Corrosion + wall-slam shock receipt!
                if (Cast.ArmorCorrosionStacks > 0)
                {
                    if (auto* TargetStatus = UCombatStatusFormula::GetOrAdd(Target))
                        TargetStatus->AddArmorCorrosion(Cast.ArmorCorrosionStacks);
                }
                if (Cast.WallSlamBonusRatio > 0.f)
                {
                    Combat->ArmShieldChargeWallSlam(Pawn, HitDamage * Cast.WallSlamBonusRatio, Cast.WallSlamBonusStunSeconds);
                }

                // Core A (气浪重锤): near-zone toughness-broken enemies are forcibly launched!
                if (Cast.bGaleBlastCore && !bFarWaveHit && (bWasBroken || Combat->IsToughnessBroken()) && Combat->CanReceiveLaunchOrKnockdown())
                {
                    Combat->ReceiveForcedLaunch(Pawn, PushDir * 300.f + FVector(0.f, 0.f, 440.f), FMath::Max(1.2f, Cast.StunSeconds));
                }
                else if (Cast.StunSeconds > 0.f)
                {
                    Combat->ReceiveDirectedStun(Pawn, Cast.StunSeconds, PushDir, HitKnockback);
                }
                else
                {
                    Combat->ReceiveMeleeKnockback(Pawn, HitKnockback);
                }
            }
            if (bPlayLocalFX)
            {
                if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
                {
                    ShieldFX->EmitShieldBashImpact(Hit, PushDir, false, bFarWaveHit ? 1.05f : 1.15f, Pawn->FirstPersonCamera);
                    if (!bKilled && HitKnockback < 120.f && WakeFXCount < 4)
                    {
                        ShieldFX->EmitKnockbackWake(Target, PushDir, HitKnockback, Pawn->FirstPersonCamera);
                        ++WakeFXCount;
                    }
                }
            }
        }
    }

    if (HitCount > 0)
    {
        const float Scale = FMath::Lerp(1.0f, 1.25f, FMath::Clamp(float(HitCount - 1) / 3.f, 0.f, 1.f));
        UMeleeGuardComponent::BroadcastShieldCombatEvent(Pawn, 0, Origin + Forward2D * 110.f, Forward2D, Scale, true);
    }

    // Path 3 Col 1 (横扫回涌): hitting >= 3 foes grants 4s swift stride move speed burst!
    if (Cast.SwiftMinHits > 0 && HitCount >= Cast.SwiftMinHits && Cast.SwiftMoveSpeedBonus > 0.f && Cast.SwiftSeconds > 0.f)
    {
        if (auto* SelfStatus = UCombatStatusFormula::GetOrAdd(Pawn))
            SelfStatus->AddShieldSlamSwiftStride(Cast.SwiftSeconds, Cast.SwiftMoveSpeedBonus);
    }

    UE_LOG(LogTemp, Log, TEXT("[ShieldSlam] 扇形横扫 范围=%.0fcm(最远=%.0fcm) 角度=%.0f° 击退=%.0fcm 命中=%d 击杀=%d 碎弹=%d"),
        Cast.RangeCM, MaxRangeCM, Cast.FanHalfAngleDegrees * 2.f, Cast.KnockbackCM, HitCount, OutKills, ShatteredProjectiles);
    return HitCount;
}

int32 UOffhandShieldComponent::ExecuteAuthoritativeShieldSlamAftershock(AFPSGAMECharacter* Pawn, UColdSteelStatusModel* Profile,
    const FVector& Origin, const FShieldSlamCast& Cast, int32& OutKills, bool bPlayLocalFX)
{
    OutKills = 0;
    if (!Pawn || !Profile || !Pawn->HasAuthority() || !Cast.bBastionCounterCore) return 0;
    UWorld* World = Pawn->GetWorld();
    if (!World) return 0;

    // Core B (铁壁反杀): top up 磐石钢护 shield to full cap on 360-deg Bastion Aftershock!
    if (const auto* PawnHP = Pawn->FindComponentByClass<UFPSCombatHealthComponent>())
    {
        const float MaxHP = FMath::Max(100.f, PawnHP->MaxHealth);
        const float CapRatio = FMath::Max(0.20f, Cast.AegisMaxHpCapRatio);
        const float Duration = FMath::Max(6.0f, Cast.AegisSeconds);
        const float FullCap = MaxHP * CapRatio;
        if (auto* SelfStatus = UCombatStatusFormula::GetOrAdd(Pawn))
            SelfStatus->AddShieldSlamAegis(FullCap, FullCap, Duration);
    }

    const float RadiusCM = FMath::Max(260.f, Cast.AftershockRadiusCM);
    const float WaveDamage = FMath::RoundToFloat(Cast.Damage * Cast.AftershockDamageRatio);
    const float ToughnessMul = FMath::Max(0.1f, Cast.AftershockToughness / FMath::Max(1.f, MeleeToughness::ShieldSlamBase));

    TArray<FOverlapResult> Overlaps;
    FCollisionQueryParams OverlapQuery(SCENE_QUERY_STAT(ShieldSlamAftershock), false, Pawn);
    FCollisionObjectQueryParams ObjParams;
    ObjParams.AddObjectTypesToQuery(ECC_Pawn);
    ObjParams.AddObjectTypesToQuery(ECC_WorldDynamic);
    World->OverlapMultiByObjectType(Overlaps, Origin, FQuat::Identity, ObjParams, FCollisionShape::MakeSphere(RadiusCM + 80.f), OverlapQuery);

    FCollisionQueryParams OcclusionQuery(SCENE_QUERY_STAT(ShieldSlamAftershockOcc), true, Pawn);
    TSet<AActor*> Seen;
    int32 HitCount = 0;
    const FColdSteelItem* ShieldItem = Profile->ActiveShield();
    const FVector ProbeOrigin = Origin + FVector(0.f, 0.f, 44.f);

    for (const FOverlapResult& Ov : Overlaps)
    {
        AActor* Target = Ov.GetActor();
        if (!IsValid(Target) || Target == Pawn || Seen.Contains(Target) || Target->ActorHasTag(TEXT("Friendly"))) continue;
        Seen.Add(Target);
        auto* Combat = Target->FindComponentByClass<UMonsterCombatComponent>();
        if (!Combat || Combat->IsDead() || !UFPSMeleeLightningComponent::IsEnemy(Target, Pawn)) continue;
        float TargetRadius = 34.f;
        if (const auto* Cap = Target->FindComponentByClass<UCapsuleComponent>()) TargetRadius = Cap->GetScaledCapsuleRadius();
        const FVector TargetLoc = Target->GetActorLocation();
        if (FVector::Dist2D(TargetLoc, Origin) > RadiusCM + TargetRadius || FMath::Abs(TargetLoc.Z - Origin.Z) > 220.f) continue;
        if (!MagicOcclusion::HasExposure(World, Target, ProbeOrigin, OcclusionQuery, Pawn)) continue;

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
        Shot.AttackMeta = ShieldSlam::AttackMeta;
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
            if (Cast.AftershockWeaknessStacks > 0)
            {
                if (auto* TargetStatus = UCombatStatusFormula::GetOrAdd(Target))
                    TargetStatus->AddWeakness(Cast.AftershockWeaknessStacks);
            }
            if (Cast.ArmorCorrosionStacks > 0)
            {
                if (auto* TargetStatus = UCombatStatusFormula::GetOrAdd(Target))
                    TargetStatus->AddArmorCorrosion(Cast.ArmorCorrosionStacks);
            }
            Combat->ReceiveDirectedKnockback(Pawn, PushDir, FMath::Max(160.f, Cast.KnockbackCM * 0.65f));
        }
    }

    if (bPlayLocalFX)
    {
        if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
        {
            const float HalfH = Pawn->GetCapsuleComponent() ? Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 88.f;
            ShieldFX->EmitShieldChargeEarthshatter(Origin, Origin.Z - HalfH, RadiusCM, false, Pawn->FirstPersonCamera);
        }
        if (auto* ShieldAudio = World->GetSubsystem<UShieldAudioSubsystem>())
            ShieldAudio->PlayCue(Pawn, EShieldAudioCue::Shockwave, Origin, false, 1.02f, 0.98f);
    }
    UMeleeGuardComponent::BroadcastShieldCombatEvent(Pawn, 6, Origin,
        Pawn->GetActorForwardVector().GetSafeNormal2D(), RadiusCM, bPlayLocalFX);

    UE_LOG(LogTemp, Log, TEXT("[ShieldSlam] 铁壁回震 半径=%.0fcm 伤害=%.1f 削韧=%.0f 命中=%d 击杀=%d"),
        RadiusCM, WaveDamage, Cast.AftershockToughness, HitCount, OutKills);
    return HitCount;
}

int32 UOffhandShieldComponent::ExecuteAuthoritativeShieldSlamParryWave(AFPSGAMECharacter* Pawn, UColdSteelStatusModel* Profile,
    const FVector& Origin, const FVector& Forward, const FShieldSlamCast& Cast, bool bPlayLocalFX)
{
    if (!Pawn || !Profile || !Pawn->HasAuthority() || !Cast.bBastionCounterCore) return 0;
    UWorld* World = Pawn->GetWorld();
    if (!World) return 0;

    const FVector Forward2D = Forward.GetSafeNormal2D(SMALL_NUMBER, Pawn->GetActorForwardVector().GetSafeNormal2D());
    const float RadiusCM = FMath::Max(200.f, Cast.ParryWaveRadiusCM);
    const float WaveDamage = FMath::RoundToFloat(Cast.Damage * Cast.ParryWaveDamageRatio);
    const float ToughnessMul = FMath::Max(0.1f, Cast.ParryWaveToughness / FMath::Max(1.f, MeleeToughness::ShieldSlamBase));

    TArray<FOverlapResult> Overlaps;
    FCollisionQueryParams OverlapQuery(SCENE_QUERY_STAT(ShieldSlamParryWave), false, Pawn);
    FCollisionObjectQueryParams ObjParams;
    ObjParams.AddObjectTypesToQuery(ECC_Pawn);
    World->OverlapMultiByObjectType(Overlaps, Origin, FQuat::Identity, ObjParams, FCollisionShape::MakeSphere(RadiusCM + 80.f), OverlapQuery);

    FCollisionQueryParams OcclusionQuery(SCENE_QUERY_STAT(ShieldSlamParryWaveOcc), true, Pawn);
    TSet<AActor*> Seen;
    int32 HitCount = 0;
    const FColdSteelItem* ShieldItem = Profile->ActiveShield();
    const FVector ProbeOrigin = Origin + FVector(0.f, 0.f, 44.f);

    for (const FOverlapResult& Ov : Overlaps)
    {
        AActor* Target = Ov.GetActor();
        if (!IsValid(Target) || Target == Pawn || Seen.Contains(Target)) continue;
        Seen.Add(Target);
        FHitResult Hit;
        if (!ResolveShieldSlamFanTarget(World, Pawn, ProbeOrigin, Forward2D, RadiusCM, 70.f, Target, OcclusionQuery, Hit))
            continue;
        auto* Combat = Target->FindComponentByClass<UMonsterCombatComponent>();
        if (!Combat || Combat->IsDead()) continue;

        const FVector PushDir = (Target->GetActorLocation() - Origin).GetSafeNormal2D(SMALL_NUMBER, Forward2D);
        FColdSteelSkillShot Shot = ColdSteelSkills::Snapshot(Pawn, ShieldItem, false);
        Shot.MasteryId = NAME_None;
        Shot.bRifle = false;
        Shot.bPistol = false;
        Shot.bMelee = true;
        Shot.bMeleeStrike = true;
        Shot.WeakpointPercent = 0.f;
        Shot.AttackForm = EMonsterAttackForm::Blunt;
        Shot.AttackMeta = ShieldSlam::AttackMeta;
        Shot.ToughnessDamageMultiplier = ToughnessMul;

        FWeaponDamageResult DamageResult;
        const float Applied = ColdSteelSkills::ApplyHit(Pawn, Hit, WaveDamage, PushDir, Shot, &DamageResult);
        const bool bKilled = Combat->IsDead();
        if (Applied <= 0.f && !bKilled) continue;

        ++HitCount;
        Pawn->NotifyConfirmedWeaponHit(Target, Applied, &DamageResult, false);
        if (!bKilled)
            Combat->ReceiveDirectedKnockback(Pawn, PushDir, Cast.ParryWaveKnockbackCM);
    }

    if (bPlayLocalFX)
    {
        if (auto* ShieldFX = World->GetSubsystem<UShieldImpactFXSubsystem>())
        {
            ShieldFX->EmitShieldSlamSweep(ProbeOrigin + Forward2D * 18.f, Forward2D, RadiusCM, 70.f, Pawn->FirstPersonCamera, true);
        }
        if (auto* ShieldAudio = World->GetSubsystem<UShieldAudioSubsystem>())
            ShieldAudio->PlayCue(Pawn, EShieldAudioCue::Shockwave, ProbeOrigin + Forward2D * 18.f, false, 0.92f, 1.02f);
    }
    UMeleeGuardComponent::BroadcastShieldCombatEvent(Pawn, 7, ProbeOrigin + Forward2D * 18.f, Forward2D, RadiusCM, bPlayLocalFX);

    UE_LOG(LogTemp, Log, TEXT("[ShieldSlam] 招架反击盾波 半径=%.0fcm 伤害=%.1f 命中=%d"), RadiusCM, WaveDamage, HitCount);
    return HitCount;
}

void UOffhandShieldComponent::HandleAuthoritativeShieldGuardEvent(AFPSGAMECharacter* Pawn, UColdSteelStatusModel* Profile,
    bool bParried, AActor* Attacker)
{
    if (!Pawn || !Profile || !Pawn->HasAuthority() || !Profile->IsSkillLearned(ShieldSlam::SkillId)) return;
    // Use base specialized ShieldSlam stats (excluding transient runtime counter bonuses) for guard-triggered effects.
    const FShieldSlamCast Cast = Profile->ShieldSlamStats(Profile->MasteryProgress(ShieldSlam::SkillId).Level, true);

    if (!bParried)
    {
        // Path 2 Col 1 (招架瞬扫): normal shield block trims Shield Slam cooldown by 1.0 / 1.8 s.
        if (Cast.BlockCooldownRefund > 0.f)
            Profile->ApplyShieldSlamReflux(Cast.BlockCooldownRefund, 0.f, 0.f);
        return;
    }

    // Path 2 Col 1 (招架瞬扫): perfect shield parry slashes Shield Slam CD (3.5 / 7.0 s) & grants 4s 格挡反扫!
    if (Cast.ParryCooldownRefund > 0.f)
        Profile->ApplyShieldSlamReflux(Cast.ParryCooldownRefund, 0.f, 0.f);
    if (Cast.ParryCounterSeconds > 0.f && (Cast.ParryCounterDamageBonus > 0.f || Cast.ParryCounterToughnessBonus > 0.f))
    {
        if (auto* SelfStatus = UCombatStatusFormula::GetOrAdd(Pawn))
            SelfStatus->AddShieldSlamParryCounter(Cast.ParryCounterSeconds, Cast.ParryCounterDamageBonus, Cast.ParryCounterToughnessBonus);
    }

    // Core B (铁壁反杀): while 5s Bastion is active, every perfect shield parry auto-fires a 3.2m retaliatory shield wave!
    if (Cast.bBastionCounterCore)
    {
        if (const auto* SelfStatus = Pawn->FindComponentByClass<UCombatStatusFormula>(); SelfStatus && SelfStatus->HasShieldSlamBastion())
        {
            const FVector Fwd = Attacker
                ? (Attacker->GetActorLocation() - Pawn->GetActorLocation()).GetSafeNormal2D(SMALL_NUMBER, Pawn->GetActorForwardVector().GetSafeNormal2D())
                : Pawn->GetActorForwardVector().GetSafeNormal2D();
            ExecuteAuthoritativeShieldSlamParryWave(Pawn, Profile, Pawn->GetActorLocation(), Fwd, Cast, Pawn->IsLocallyControlled());
        }
    }
}
