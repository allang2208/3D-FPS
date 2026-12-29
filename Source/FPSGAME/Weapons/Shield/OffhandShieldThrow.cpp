#include "OffhandShieldComponent.h"
#include "OffhandShieldAssets.h"
#include "AvengerShieldProjectile.h"
#include "ShieldAudioSubsystem.h"
#include "../MeleeGuardComponent.h"
#include "ShieldThrowTargeting.h"
#include "../Staff/StaffWeaponComponent.h"
#include "../Kukri/KukriArmsMeshComponent.h"
#include "../../FPSGAMECharacter.h"
#include "../../FPSGAMEPlayerController.h"
#include "../../Combat/CombatStatusFormula.h"
#include "../../Dungeons/WardBreakableGlass.h"
#include "../../Monsters/BoundCongregateCaptureComponent.h"
#include "../../Monsters/FPSCombatHealthComponent.h"
#include "../../Movement/HorseRiderComponent.h"
#include "../../Movement/PlayerGuardBreakComponent.h"
#include "../../Movement/StableRidingHorse.h"
#include "../../Multiplayer/ColdSteelPlayerState.h"
#include "../../Skills/FPSMagicPreview.h"
#include "../../Skills/LightningHasteSpeed.h"
#include "../../Skills/ShieldThrowTypes.h"
#include "../../UI/ColdSteelStatusModel.h"
#include "Camera/CameraComponent.h"
#include "Components/LineBatchComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"

namespace
{
void DrawPreviewRing(ULineBatchComponent* Lines, const FVector& Center, const FVector& Normal,
    float RadiusCM, const FLinearColor& Color, float Thickness, int32 Segments, bool bDashed)
{
    if (!Lines || RadiusCM <= 1.f || Segments < 6) return;
    FVector X, Y;
    Normal.GetSafeNormal(SMALL_NUMBER, FVector::UpVector).FindBestAxisVectors(X, Y);
    for (int32 I = 0; I < Segments; ++I)
    {
        if (bDashed && (I & 1) != 0) continue;
        const float A = (2.f * PI * float(I)) / float(Segments);
        const float B = (2.f * PI * float(I + 1)) / float(Segments);
        Lines->DrawLine(
            Center + (X * FMath::Cos(A) + Y * FMath::Sin(A)) * RadiusCM,
            Center + (X * FMath::Cos(B) + Y * FMath::Sin(B)) * RadiusCM,
            Color, 0, Thickness, 0.f);
    }
}
}

bool UOffhandShieldComponent::IsShieldAbsentFromHand() const
{
    if (ThrowPhase == EShieldThrowPhase::InFlight) return true;
    if (ThrowPhase == EShieldThrowPhase::Throwing) return bThrowReleased || ThrowAge >= ShieldThrow::ThrowReleaseSeconds;
    if (ThrowPhase == EShieldThrowPhase::Catching) return ThrowCatchAge < ShieldThrow::CatchContactSeconds;
    return false;
}

FString UOffhandShieldComponent::ShieldThrowStatusText() const
{
    if (!bEquipped) return TEXT("需装备盾牌");
    if (IsShieldThrowActive()) return TEXT("飞盾飞行中");
    const auto* ActiveModel = Model.Get();
    if (!ActiveModel && GetOwner() && GetOwner()->GetGameInstance())
        ActiveModel = GetOwner()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (!ActiveModel || !ActiveModel->IsSkillLearned(ShieldThrow::SkillId)) return TEXT("未习得");
    if (ActiveModel->ShieldThrowCooldown() > 0.f) return TEXT("冷却中");
    const auto Cast = ActiveModel->ShieldThrowStats();
    if (!ActiveModel->CanSpendStamina(Cast.StaminaCost)) return TEXT("体力不足");
    return FString();
}

void UOffhandShieldComponent::GetShieldThrowCameraMotion(FVector& OutLoc, FRotator& OutRot, float& OutFOV) const
{
    OutLoc = FVector::ZeroVector;
    OutRot = FRotator::ZeroRotator;
    OutFOV = 0.f;
    if (ThrowPhase == EShieldThrowPhase::Throwing)
    {
        ShieldThrow::SampleThrowCamera(ThrowAge, OutLoc, OutRot, OutFOV);
    }
    else if (ThrowPhase == EShieldThrowPhase::Catching)
    {
        ShieldThrow::SampleCatchCamera(ThrowCatchAge, OutLoc, OutRot, OutFOV);
    }
    const float ImpactDur = ThrowRemoteImpactStrength > 1.25f ? 0.185f : 0.115f;
    if (ThrowRemoteImpactAge >= 0.f && ThrowRemoteImpactAge < ImpactDur && ThrowRemoteImpactStrength > 0.f)
    {
        ShieldThrow::AddRemoteHitCamera(ThrowRemoteImpactAge, ThrowRemoteImpactStrength, OutLoc, OutRot, OutFOV);
    }
}

void UOffhandShieldComponent::PlayShieldThrowAudio(uint8 CueKind, const FVector& CuePos) const
{
    UWorld* World = GetWorld();
    auto* ShieldAudio = World ? World->GetSubsystem<UShieldAudioSubsystem>() : nullptr;
    if (!ShieldAudio) return;
    const AActor* OwnerActor = GetOwner();
    switch (CueKind)
    {
    case 0: // Backswing / release fling whoosh
        ShieldAudio->PlayCue(OwnerActor, EShieldAudioCue::Whoosh, CuePos, true, 1.0f, 1.04f);
        break;
    case 1: // Heavy catch slam into palm
        ShieldAudio->PlayCue(OwnerActor, EShieldAudioCue::GuardBrace, CuePos, true, 1.0f, 0.94f);
        ShieldAudio->PlayCue(OwnerActor, EShieldAudioCue::BashHit, CuePos, true, 0.62f, 0.88f);
        break;
    default:
        break;
    }
}

bool UOffhandShieldComponent::GetShieldThrowCatchWorldTransform(FTransform& OutTransform) const
{
    const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Pawn) return false;

    // Prefer exact live 1P camera-space catch intercept anchor matching A_Shield_ThrowCatch @ 133.3 ms:
    //   rel/cat camera-space center = (+50.0, -3.5, -20.5) cm, near-level boss (+0.32, -0.20, +0.93).
    const bool bLocalView = Pawn->IsLocallyControlled() && GetNetMode() != NM_DedicatedServer;
    if (bLocalView && Arms && Arms->GetSkeletalMeshAsset() && ThrowPhase == EShieldThrowPhase::Catching && ThrowCatchAge >= 0.06f)
    {
        FTransform HandFrame = Arms->GetSocketTransform(TEXT("hand_l"), RTS_World);
        HandFrame.SetScale3D(FVector::OneVector);
        OutTransform = OffhandShieldAssets::ShieldInHandL() * HandFrame;
        return true;
    }

    const FVector Eye = bLocalView && Pawn->FirstPersonCamera
        ? Pawn->FirstPersonCamera->GetComponentLocation()
        : Pawn->GetPawnViewLocation();
    const FQuat ViewQ = bLocalView && Pawn->FirstPersonCamera
        ? Pawn->FirstPersonCamera->GetComponentQuat()
        : Pawn->GetBaseAimRotation().Quaternion();
    const FVector CatchPos = Eye + ViewQ.RotateVector(FVector(50.0f, -3.5f, -20.5f));
    // Construct shield world orientation where local +X (front boss) aligns to camera (+0.32, -0.20, +0.93)
    const FVector DesiredBossWorld = ViewQ.RotateVector(FVector(0.32f, -0.20f, 0.93f)).GetSafeNormal();
    const FVector DesiredUpWorld = ViewQ.RotateVector(FVector(-0.92f, 0.08f, 0.38f)).GetSafeNormal();
    const FQuat CatchRot = FRotationMatrix::MakeFromXZ(DesiredBossWorld, DesiredUpWorld).ToQuat();
    OutTransform = FTransform(CatchRot, CatchPos, FVector::OneVector);
    return true;
}

bool UOffhandShieldComponent::CanStartThrowAimPreview(bool bPostNotices) const
{
    const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Pawn || !Pawn->IsLocallyControlled() || !bEquipped || IsShieldThrowActive() || bSlamActive || bChargeActive || !CanOperateLeftHand())
        return false;
    if (!Animations.Contains(OffhandShieldAssets::ClipThrow) || !Animations.Contains(OffhandShieldAssets::ClipThrowCatch))
        return false;

    UColdSteelStatusModel* ActiveModel = Model.Get();
    if (!ActiveModel && Pawn->GetGameInstance())
        ActiveModel = Pawn->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (!ActiveModel || !ActiveModel->IsSkillLearned(ShieldThrow::SkillId))
    {
        if (bPostNotices && ActiveModel)
            ActiveModel->PostNotice(TEXT("尚未习得复仇飞盾"), TEXT("按 T 打开技能树，在盾牌系学习"));
        return false;
    }

    const auto* Health = Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
    const auto* Status = Pawn->FindComponentByClass<UCombatStatusFormula>();
    const auto* Broken = Pawn->FindComponentByClass<UPlayerGuardBreakComponent>();
    const auto* PC = Cast<APlayerController>(Pawn->GetController());
    if ((Health && Health->IsDead()) || (Status && Status->BlocksMovement()) || (Broken && Broken->IsActive())
        || UHorseRiderComponent::UsesSaddleHands(Pawn) || UBoundCongregateCaptureComponent::IsCaptured(Pawn)
        || Pawn->IsTraversing() || Pawn->IsDodging() || Pawn->IsSliding()
        || Pawn->IsCastBlockingLeftHandAction()
        || Pawn->IsOffhandReloadActive()
        || !PC || PC->bShowMouseCursor || AFPSGAMEPlayerController::BlocksOngoingActions(PC))
    {
        return false;
    }

    if (ActiveModel->ShieldThrowCooldown() > 0.f)
    {
        if (bPostNotices)
            ActiveModel->PostNotice(TEXT("复仇飞盾冷却中"), FString::Printf(TEXT("剩余 %.1f 秒"), ActiveModel->ShieldThrowCooldown()));
        return false;
    }

    const FShieldThrowCast Cast = ActiveModel->ShieldThrowStats();
    if (!ActiveModel->CanSpendStamina(Cast.StaminaCost))
    {
        if (bPostNotices)
            ActiveModel->PostNotice(TEXT("体力不足"), FString::Printf(TEXT("复仇飞盾需要 %.0f 点体力"), Cast.StaminaCost));
        return false;
    }
    return true;
}

void UOffhandShieldComponent::SetThrowAimPreview(bool bActive)
{
    if (!bActive)
    {
        bThrowAimPreview = false;
        FPSMagicPreview::Clear(ThrowAimPreviewLines);
        return;
    }
    if (bThrowAimPreview) return;
    if (!CanStartThrowAimPreview(true)) return;
    bThrowAimPreview = true;
    RefreshThrowAimPreview();
}

void UOffhandShieldComponent::ReleaseThrowAimPreview()
{
    if (!bThrowAimPreview) return;
    SetThrowAimPreview(false);
    BeginShieldThrow();
}

void UOffhandShieldComponent::RefreshThrowAimPreview()
{
    if (!bThrowAimPreview) return;
    if (!CanStartThrowAimPreview(false))
    {
        SetThrowAimPreview(false);
        return;
    }
    auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    UWorld* World = GetWorld();
    UColdSteelStatusModel* ActiveModel = Model.Get();
    if (!ActiveModel && Pawn && Pawn->GetGameInstance())
        ActiveModel = Pawn->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (!Pawn || !World || !ActiveModel)
    {
        SetThrowAimPreview(false);
        return;
    }

    const FShieldThrowCast Cast = ActiveModel->ShieldThrowStats();
    const FVector Eye = Pawn->FirstPersonCamera
        ? Pawn->FirstPersonCamera->GetComponentLocation()
        : (Pawn->GetActorLocation() + FVector(0.f, 0.f, 54.f));
    const FQuat ViewQ = Pawn->FirstPersonCamera
        ? Pawn->FirstPersonCamera->GetComponentQuat()
        : Pawn->GetActorQuat();
    const FVector CamFwd = Pawn->FirstPersonCamera
        ? Pawn->FirstPersonCamera->GetForwardVector()
        : Pawn->GetActorForwardVector();

    // Match the exact release position & wall-pullback guard used by LaunchShieldThrowProjectile & server authority.
    const AActor* RiderMount = UHorseRiderComponent::MountOf(Pawn);
    const FVector LaunchStart = ShieldThrowTargeting::SafeLaunch(World, Pawn, Eye,
        Eye + ViewQ.RotateVector(FVector(50.0f, -3.5f, -20.5f)));

    FVector AimTarget = Eye + CamFwd * Cast.RangeCM;
    {
        FCollisionQueryParams AimQuery(SCENE_QUERY_STAT(ShieldThrowPreviewCrosshair), true, Pawn);
        if (RiderMount) AimQuery.AddIgnoredActor(RiderMount);
        FHitResult AimHit;
        if (World->LineTraceSingleByChannel(AimHit, Eye, AimTarget, ECC_Visibility, AimQuery) && AimHit.Distance > 160.f)
        {
            AimTarget = AimHit.ImpactPoint;
        }
    }
    const FVector LaunchDir = (AimTarget - LaunchStart).GetSafeNormal(SMALL_NUMBER, CamFwd);
    const FVector RangeEnd = LaunchStart + LaunchDir * Cast.RangeCM;

    // 1. Outbound straight hard-surface & enemy sweep matching AAvengerShieldProjectile::TickAuthorityFlight().
    FHitResult WallHit;
    bool bHitWall = false;
    {
        FCollisionQueryParams WallQuery(SCENE_QUERY_STAT(ShieldThrowPreviewWall), true, Pawn);
        if (RiderMount) WallQuery.AddIgnoredActor(RiderMount);
        FCollisionObjectQueryParams WallObj;
        WallObj.AddObjectTypesToQuery(ECC_WorldStatic);
        WallObj.AddObjectTypesToQuery(ECC_WorldDynamic);
        TArray<FHitResult> WallHits;
        World->SweepMultiByObjectType(WallHits, LaunchStart, RangeEnd, FQuat::Identity, WallObj,
            FCollisionShape::MakeSphere(10.f), WallQuery);
        for (const FHitResult& WH : WallHits)
        {
            AActor* HitAct = WH.GetActor();
            if (!HitAct || HitAct == Pawn || HitAct == RiderMount) continue;
            if (UWardBreakableGlass::IntactPane(HitAct)) continue;
            if (!ShieldThrowTargeting::CanBankOn(WH)) continue;
            WallHit = WH;
            bHitWall = true;
            break;
        }
    }

    FHitResult FirstContact;
    FVector FirstEnemyPt = RangeEnd;
    AActor* FirstEnemy = ShieldThrowTargeting::FirstEnemy(World, Pawn, LaunchStart, RangeEnd,
        bHitWall ? &WallHit : nullptr, FirstContact, FirstEnemyPt);

    if (!ThrowAimPreviewLines)
    {
        ThrowAimPreviewLines = NewObject<ULineBatchComponent>(Pawn, TEXT("ShieldThrowAimPreviewLines"));
        Pawn->AddInstanceComponent(ThrowAimPreviewLines);
        ThrowAimPreviewLines->RegisterComponent();
    }
    FPSMagicPreview::BeginRefresh(ThrowAimPreviewLines, Pawn);
    const FLinearColor PrimaryRed = FPSMagicPreview::LineColor();
    const FLinearColor RicochetRed(1.0f, 0.28f, 0.10f, 0.86f);

    ShieldThrowTargeting::FVisited Visited;
    AActor* Departing = FirstEnemy;
    int32 PredictedHits = 0;
    bool bBankPreview = false;
    FVector ChainFrom = RangeEnd;
    FVector LastTargetPt = FVector::ZeroVector;

    if (FirstEnemy)
    {
        const TArray<FVector> PrimaryPath = { LaunchStart, FirstEnemyPt };
        FPSMagicPreview::DrawPath(ThrowAimPreviewLines, PrimaryPath, 2.4f, 0.35f, true, &PrimaryRed);
        DrawPreviewRing(ThrowAimPreviewLines, FirstEnemyPt, (Eye - FirstEnemyPt).GetSafeNormal(), 16.f, PrimaryRed, 2.2f, 20, false);
        Visited.Add(FirstEnemy);
        PredictedHits = 1;
        ChainFrom = FirstEnemyPt;
        LastTargetPt = FirstEnemyPt;
    }
    else if (bHitWall)
    {
        const FVector SafeNormal = WallHit.ImpactNormal.GetSafeNormal(SMALL_NUMBER, -LaunchDir);
        const FVector SafeImpact = (WallHit.bStartPenetrating || WallHit.ImpactPoint.IsNearlyZero())
            ? RangeEnd : FVector(WallHit.ImpactPoint);
        const TArray<FVector> PrimaryPath = { LaunchStart, SafeImpact };
        FPSMagicPreview::DrawPath(ThrowAimPreviewLines, PrimaryPath, 2.4f, 0.35f, true, &PrimaryRed);
        DrawPreviewRing(ThrowAimPreviewLines, SafeImpact + SafeNormal * 2.5f, SafeNormal, 18.f, PrimaryRed, 2.4f, 22, false);

        const FVector BounceOrigin = SafeImpact + SafeNormal * 16.f;
        if (AActor* BankTarget = ShieldThrowTargeting::NextEnemy(World, Pawn, BounceOrigin, Cast.WallBankSearchRadiusCM, Visited, false))
        {
            Departing = BankTarget;
            const FVector BankPt = ShieldThrowTargeting::Chest(BankTarget);
            const TArray<FVector> BankPath = { BounceOrigin, BankPt };
            FPSMagicPreview::DrawPath(ThrowAimPreviewLines, BankPath, 2.0f, 0.72f, true, &RicochetRed);
            DrawPreviewRing(ThrowAimPreviewLines, BankPt, (Eye - BankPt).GetSafeNormal(), 15.f, RicochetRed, 2.0f, 18, false);
            Visited.Add(BankTarget);
            PredictedHits = 1;
            bBankPreview = true;
            ChainFrom = BankPt;
            LastTargetPt = BankPt;
        }
    }
    else
    {
        const TArray<FVector> PrimaryPath = { LaunchStart, RangeEnd };
        FPSMagicPreview::DrawPath(ThrowAimPreviewLines, PrimaryPath, 2.4f, 0.35f, true, &PrimaryRed);
        DrawPreviewRing(ThrowAimPreviewLines, RangeEnd, -LaunchDir, 14.f,
            FLinearColor(PrimaryRed.R, PrimaryRed.G, PrimaryRed.B, 0.72f), 1.8f, 18, true);
    }

    // 2. Preview subsequent ricochet hops up to MaxTargets in standard form (no repeat/surface-rebound preview clutter).
    while (PredictedHits > 0 && PredictedHits < Cast.MaxTargets)
    {
        AActor* NextEnemy = ShieldThrowTargeting::NextEnemy(World, Pawn, ChainFrom, Cast.RicochetRadiusCM,
            Visited, false, Departing);
        if (!NextEnemy) break;
        Departing = NextEnemy;
        const FVector NextPt = ShieldThrowTargeting::Chest(NextEnemy);
        const TArray<FVector> HopPath = { ChainFrom, NextPt };
        FPSMagicPreview::DrawPath(ThrowAimPreviewLines, HopPath, 1.8f, 0.70f, true, &RicochetRed);
        DrawPreviewRing(ThrowAimPreviewLines, NextPt, (Eye - NextPt).GetSafeNormal(), 13.f, RicochetRed, 1.8f, 16, false);
        Visited.Add(NextEnemy);
        ++PredictedHits;
        ChainFrom = NextPt;
        LastTargetPt = NextPt;
    }

    // 3. Core A (裁决震环): display ground blast-radius indicator ring under the predicted final target!
    if (Cast.bJudgmentVortexCore && PredictedHits > 0 && !LastTargetPt.IsZero())
    {
        const float VortexR = bBankPreview ? Cast.BankVortexRadiusCM : Cast.VortexRadiusCM;
        FVector GroundCenter = LastTargetPt - FVector(0.f, 0.f, 82.f);
        FVector GroundNorm = FVector::UpVector;
        FHitResult FloorHit;
        FCollisionQueryParams FloorQ(SCENE_QUERY_STAT(ShieldThrowPreviewVortexFloor), false, Pawn);
        for (const auto& Ign : Visited) FloorQ.AddIgnoredActor(Ign.Get());
        if (World->LineTraceSingleByChannel(FloorHit, LastTargetPt + FVector(0.f, 0.f, 20.f),
                LastTargetPt - FVector(0.f, 0.f, 260.f), ECC_Visibility, FloorQ)
            && FloorHit.bBlockingHit && FloorHit.ImpactNormal.Z > 0.45f)
        {
            GroundCenter = FloorHit.ImpactPoint;
            GroundNorm = FloorHit.ImpactNormal;
        }
        const FLinearColor VortexColor = bBankPreview
            ? FLinearColor(1.0f, 0.56f, 0.12f, 0.85f)
            : FLinearColor(1.0f, 0.24f, 0.12f, 0.78f);
        DrawPreviewRing(ThrowAimPreviewLines, GroundCenter + GroundNorm * 5.f, GroundNorm, VortexR, VortexColor, 2.0f, 36, true);
    }
}

bool UOffhandShieldComponent::BeginShieldThrow()
{
    SetThrowAimPreview(false);
    auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    if (!Pawn || !bEquipped || IsShieldThrowActive() || bSlamActive || bChargeActive || !CanOperateLeftHand()) return false;
    if (!Animations.Contains(OffhandShieldAssets::ClipThrow) || !Animations.Contains(OffhandShieldAssets::ClipThrowCatch))
        return false;

    UColdSteelStatusModel* ActiveModel = Model.Get();
    if (!ActiveModel && Pawn->GetGameInstance())
        ActiveModel = Pawn->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (!ActiveModel || !ActiveModel->IsSkillLearned(ShieldThrow::SkillId))
    {
        if (ActiveModel) ActiveModel->PostNotice(TEXT("尚未习得复仇飞盾"), TEXT("按 T 打开技能树，在盾牌系学习"));
        return false;
    }

    const auto* Health = Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
    const auto* Status = Pawn->FindComponentByClass<UCombatStatusFormula>();
    const auto* Broken = Pawn->FindComponentByClass<UPlayerGuardBreakComponent>();
    const auto* PC = Cast<APlayerController>(Pawn->GetController());
    if ((Health && Health->IsDead()) || (Status && Status->BlocksMovement()) || (Broken && Broken->IsActive())
        || UHorseRiderComponent::UsesSaddleHands(Pawn) || UBoundCongregateCaptureComponent::IsCaptured(Pawn)
        || Pawn->IsTraversing() || Pawn->IsDodging() || Pawn->IsSliding()
        || Pawn->IsCastBlockingLeftHandAction()
        || Pawn->IsOffhandReloadActive()
        || (PC && AFPSGAMEPlayerController::BlocksOngoingActions(PC)))
    {
        return false;
    }

    if (ActiveModel->ShieldThrowCooldown() > 0.f)
    {
        ActiveModel->PostNotice(TEXT("复仇飞盾冷却中"), FString::Printf(TEXT("剩余 %.1f 秒"), ActiveModel->ShieldThrowCooldown()));
        return false;
    }

    const FShieldThrowCast Cast = ActiveModel->ShieldThrowStats();
    if (!ActiveModel->CanSpendStamina(Cast.StaminaCost))
    {
        ActiveModel->PostNotice(TEXT("体力不足"), FString::Printf(TEXT("复仇飞盾需要 %.0f 点体力"), Cast.StaminaCost));
        return false;
    }

    // Clear active shield guard cleanly before throwing; do NOT interrupt right-hand weapons or right-hand staff casts!
    if (auto* Guard = UMeleeGuardComponent::Find(Pawn); Guard && Guard->IsShieldGuard())
        Guard->ClearGuard();
    if (!(Pawn->Staff && Pawn->Staff->IsEquipped()))
        Pawn->InterruptActiveSpellCasts();

    const bool bIsClient = Pawn->GetNetMode() == NM_Client;
    if (bIsClient)
    {
        auto* PS = Pawn->GetPlayerState<AColdSteelPlayerState>();
        if (!PS) return false;
        const FVector AimOrigin = Pawn->FirstPersonCamera
            ? Pawn->FirstPersonCamera->GetComponentLocation()
            : (Pawn->GetActorLocation() + FVector(0.f, 0.f, 54.f));
        const FVector AimDir = Pawn->FirstPersonCamera
            ? Pawn->FirstPersonCamera->GetForwardVector()
            : Pawn->GetActorForwardVector();
        if (!PS->RequestShieldThrow(ShieldInstance, AimOrigin, AimDir))
            return false;
        bThrowUsedClientRPC = true;
    }
    else
    {
        if (!ActiveModel->CommitShieldThrowCast(Cast))
            return false;
        bThrowUsedClientRPC = false;
    }

    bEquipping = false;
    bAttackYielding = false;
    bGuardPresentation = false;
    ThrowCastSnapshot = Cast;
    ThrowPhase = EShieldThrowPhase::Throwing;
    bThrowReleased = false;
    bThrowCatchSlamAudioDone = false;
    ThrowAge = 0.f;
    ThrowFlightElapsed = 0.f;
    ThrowCatchAge = 0.f;
    ThrowRemoteImpactAge = -1.f;
    ThrowRemoteImpactStrength = 0.f;
    ActiveThrownShield.Reset();

    SetClip(OffhandShieldAssets::ClipThrow, false, 0.030f);
    PlayShieldThrowAudio(0, Pawn->GetActorLocation());
    UpdateVisibility();
    return true;
}

void UOffhandShieldComponent::CancelShieldThrow(bool bDestroyProjectile)
{
    SetThrowAimPreview(false);
    if (bDestroyProjectile)
    {
        if (AAvengerShieldProjectile* Proj = ActiveThrownShield.Get(); IsValid(Proj) && Proj->HasAuthority())
        {
            Proj->CancelSilently();
        }
    }
    ActiveThrownShield.Reset();
    if (ThrowPhase == EShieldThrowPhase::Inactive) return;

    ThrowPhase = EShieldThrowPhase::Inactive;
    bThrowReleased = false;
    bThrowUsedClientRPC = false;
    bThrowCatchSlamAudioDone = false;
    ThrowAge = 0.f;
    ThrowFlightElapsed = 0.f;
    ThrowCatchAge = 0.f;
    ThrowRemoteImpactAge = -1.f;
    ThrowRemoteImpactStrength = 0.f;

    if (bEquipped && Animations.Contains(OffhandShieldAssets::ClipIdle))
    {
        SetClip(OffhandShieldAssets::ClipIdle, true, 0.08f);
    }
    UpdateVisibility();
}

void UOffhandShieldComponent::LaunchShieldThrowProjectile()
{
    if (bThrowReleased) return;
    bThrowReleased = true;

    auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    UWorld* World = GetWorld();
    if (!Pawn || !World) return;

    // On remote NM_Client, the authoritative server spawns the replicated projectile so there are no duplicate shields!
    if (bThrowUsedClientRPC || !Pawn->HasAuthority())
    {
        UpdateVisibility();
        return;
    }

    // Sample exact 300 ms release frame before reading world transform -> 0.0000 cm / 0.0000 deg launch seam!
    if (CurrentClip == OffhandShieldAssets::ClipThrow && CurrentAnimation)
    {
        SamplePose(ShieldThrow::ThrowReleaseSeconds);
    }
    FTransform SpawnTf;
    if (ShieldMesh && ShieldMesh->GetStaticMesh())
    {
        SpawnTf = ShieldMesh->GetComponentTransform();
        SpawnTf.SetScale3D(FVector::OneVector);
    }
    else
    {
        GetShieldThrowCatchWorldTransform(SpawnTf);
    }

    const FVector Eye = Pawn->FirstPersonCamera
        ? Pawn->FirstPersonCamera->GetComponentLocation()
        : (Pawn->GetActorLocation() + FVector(0.f, 0.f, 54.f));
    const FVector CamFwd = Pawn->FirstPersonCamera
        ? Pawn->FirstPersonCamera->GetForwardVector()
        : Pawn->GetActorForwardVector();

    // Prevent hugging a solid wall from spawning the flying buckler on the far side of the wall.
    const AActor* RiderMount = UHorseRiderComponent::MountOf(Pawn);
    SpawnTf.SetLocation(ShieldThrowTargeting::SafeLaunch(World, Pawn, Eye, SpawnTf.GetLocation()));

    // Converge straight onto the player's crosshair aim target (so straight-out flight never feels offset from crosshair!)
    FVector AimTarget = Eye + CamFwd * ThrowCastSnapshot.RangeCM;
    FCollisionQueryParams AimQuery(SCENE_QUERY_STAT(ShieldThrowCrosshair), true, Pawn);
    if (RiderMount) AimQuery.AddIgnoredActor(RiderMount);
    FHitResult AimHit;
    if (World->LineTraceSingleByChannel(AimHit, Eye, AimTarget, ECC_Visibility, AimQuery) && AimHit.Distance > 160.f)
    {
        AimTarget = AimHit.ImpactPoint;
    }
    const FVector LaunchDir = (AimTarget - SpawnTf.GetLocation()).GetSafeNormal(SMALL_NUMBER, CamFwd);

    FActorSpawnParameters Params;
    Params.Owner = Pawn;
    Params.Instigator = Pawn;
    Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if (AAvengerShieldProjectile* Proj = World->SpawnActor<AAvengerShieldProjectile>(
        AAvengerShieldProjectile::StaticClass(), SpawnTf, Params))
    {
        UColdSteelStatusModel* ActiveModel = Model.Get();
        if (!ActiveModel && Pawn->GetGameInstance())
            ActiveModel = Pawn->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
        Proj->InitializeThrow(Pawn, ActiveModel, ThrowCastSnapshot, SpawnTf, LaunchDir, ShieldMeshPath);
        ActiveThrownShield = Proj;
    }
    else
    {
        NotifyShieldThrowProjectileReturned(nullptr, 0, 0);
    }
    UpdateVisibility();
}

void UOffhandShieldComponent::NotifyShieldThrowRemoteImpact(float Strength)
{
    ThrowRemoteImpactAge = 0.f;
    ThrowRemoteImpactStrength = FMath::Clamp(Strength, 0.4f, 2.0f);
}

void UOffhandShieldComponent::BeginShieldThrowCatchFromProjectile(AAvengerShieldProjectile* Projectile)
{
    if (ThrowPhase == EShieldThrowPhase::Inactive || ThrowPhase == EShieldThrowPhase::Catching) return;
    if (Projectile && ActiveThrownShield.IsValid() && ActiveThrownShield.Get() != Projectile) return;

    ThrowPhase = EShieldThrowPhase::Catching;
    ThrowCatchAge = 0.f;
    bThrowCatchSlamAudioDone = false;
    if (Animations.Contains(OffhandShieldAssets::ClipThrowCatch))
    {
        SetClip(OffhandShieldAssets::ClipThrowCatch, false, 0.025f);
    }
    UpdateVisibility();
}

void UOffhandShieldComponent::NotifyShieldThrowProjectileReturned(AAvengerShieldProjectile* Projectile, int32 HitCount, int32 KillCount)
{
    if (Projectile && ActiveThrownShield.IsValid() && ActiveThrownShield.Get() != Projectile) return;
    ActiveThrownShield.Reset();
    if (ThrowPhase == EShieldThrowPhase::Inactive) return;

    // Ensure the shield visibly snaps into the palm at exact CatchContactSeconds even if projectile arrived early!
    if (ThrowPhase != EShieldThrowPhase::Catching)
    {
        ThrowPhase = EShieldThrowPhase::Catching;
        ThrowCatchAge = ShieldThrow::CatchContactSeconds;
        if (Animations.Contains(OffhandShieldAssets::ClipThrowCatch))
        {
            SetClip(OffhandShieldAssets::ClipThrowCatch, false, 0.02f);
        }
    }
    else if (ThrowCatchAge < ShieldThrow::CatchContactSeconds)
    {
        ThrowCatchAge = ShieldThrow::CatchContactSeconds;
    }

    if (!bThrowCatchSlamAudioDone)
    {
        bThrowCatchSlamAudioDone = true;
        if (const AActor* OwnerActor = GetOwner())
        {
            PlayShieldThrowAudio(1, OwnerActor->GetActorLocation());
        }
    }
    UpdateVisibility();
}

void UOffhandShieldComponent::NotifyShieldThrowServerResult(bool bAccepted)
{
    if (!bAccepted && IsShieldThrowActive())
    {
        CancelShieldThrow(false);
    }
}

void UOffhandShieldComponent::HandleShieldThrowServerEvent(uint8 EventKind, const FVector& WorldPos, int32 HitCount, int32 KillCount)
{
    switch (EventKind)
    {
    case 1: // Enemy hit confirmation
        NotifyShieldThrowRemoteImpact(1.0f);
        break;
    case 2: // Hard-surface bank-shot bounce
        NotifyShieldThrowRemoteImpact(0.65f);
        break;
    case 3: // Returning projectile reached catch ETA -> start open-palm catch reach!
        BeginShieldThrowCatchFromProjectile(nullptr);
        break;
    case 4: // Returning projectile reached hand!
        NotifyShieldThrowProjectileReturned(nullptr, HitCount, KillCount);
        break;
    case 5: // Core A Judgment Vortex shockwave detonation camera punch
        NotifyShieldThrowRemoteImpact(HitCount > 0 ? 1.85f : 1.55f);
        break;
    case 6: // Cancelled on authority. Do not play catch effects or grant catch bonuses.
        CancelShieldThrow(false);
        break;
    default:
        break;
    }
}

void UOffhandShieldComponent::AdvanceShieldThrow(float Delta)
{
    if (ThrowRemoteImpactAge >= 0.f)
    {
        const float MaxDur = ThrowRemoteImpactStrength > 1.25f ? 0.195f : 0.120f;
        ThrowRemoteImpactAge += FMath::Max(0.f, Delta);
        if (ThrowRemoteImpactAge >= MaxDur)
        {
            ThrowRemoteImpactAge = -1.f;
            ThrowRemoteImpactStrength = 0.f;
        }
    }

    if (ThrowPhase == EShieldThrowPhase::Inactive) return;

    const auto* Pawn = Cast<AFPSGAMECharacter>(GetOwner());
    const auto* Health = Pawn ? Pawn->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
    if (!bEquipped || !Pawn || (Health && Health->IsDead()))
    {
        CancelShieldThrow(true);
        return;
    }

    const float Speed = FMath::Max(0.25f, LightningHaste::ActionSpeed(Pawn));
    const float SafeDelta = FMath::Max(0.f, Delta);

    if (ThrowPhase == EShieldThrowPhase::Throwing)
    {
        ThrowAge += SafeDelta * Speed;
        if (!bThrowReleased && ThrowAge >= ShieldThrow::ThrowReleaseSeconds)
        {
            LaunchShieldThrowProjectile();
        }
        if (ThrowAge >= ShieldThrow::ThrowLengthSeconds)
        {
            ThrowAge = ShieldThrow::ThrowLengthSeconds;
            ThrowPhase = EShieldThrowPhase::InFlight;
            ThrowFlightElapsed = 0.f;
        }
        return;
    }

    if (ThrowPhase == EShieldThrowPhase::InFlight)
    {
        ThrowFlightElapsed += SafeDelta;
        // Failsafe: if server/authority projectile vanished or max flight expired, safely recover back to hand!
        const bool bAuthorityMissing = !bThrowUsedClientRPC && Pawn->HasAuthority() && !ActiveThrownShield.IsValid();
        if (bAuthorityMissing || ThrowFlightElapsed >= ShieldThrow::MaxFlightSeconds + 0.5f)
        {
            NotifyShieldThrowProjectileReturned(nullptr, 0, 0);
        }
        return;
    }

    // Catching phase
    ThrowCatchAge += SafeDelta * Speed;
    if (!bThrowCatchSlamAudioDone && ThrowCatchAge >= ShieldThrow::CatchContactSeconds)
    {
        bThrowCatchSlamAudioDone = true;
        PlayShieldThrowAudio(1, Pawn->GetActorLocation());
        UpdateVisibility();
    }
    if (ThrowCatchAge >= ShieldThrow::CatchLengthSeconds)
    {
        ThrowPhase = EShieldThrowPhase::Inactive;
        bThrowReleased = false;
        bThrowUsedClientRPC = false;
        bThrowCatchSlamAudioDone = false;
        ThrowAge = 0.f;
        ThrowFlightElapsed = 0.f;
        ThrowCatchAge = 0.f;
        ActiveThrownShield.Reset();
        if (Animations.Contains(OffhandShieldAssets::ClipIdle))
        {
            SetClip(OffhandShieldAssets::ClipIdle, true, 0.06f);
        }
        UpdateVisibility();
    }
}
