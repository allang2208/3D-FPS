#include "ColdSteelHUDWidget.h"
#include "ColdSteelResourceMeter.h"
#include "../FPSGAMECharacter.h"
#include "Components/ProgressBar.h"
#include "HAL/PlatformTime.h"

void UColdSteelHUDWidget::SetAnimatedBarValue(UProgressBar* Bar, float Ratio, bool bLevelUp)
{
    if (!Bar) return;
    const double Now = FPlatformTime::Seconds();
    auto& Transition = ResourceBarTransitions.FindOrAdd(TWeakObjectPtr<UProgressBar>(Bar));
    Transition.SetTarget(Ratio, Now, false, bLevelUp);
    const float Display = Transition.ValueAt(Now);
    if (Bar->GetPercent() != Display) Bar->SetPercent(Display);
}

void UColdSteelHUDWidget::TickResourceBarAnimations()
{
    const double Now = FPlatformTime::Seconds();
    auto* Pawn = GetOwningPlayerPawn();
    if (ResourceMeterPawn.Get() != Pawn)
    {
        ResourceMeterPawn = Pawn;
        ResourceBarTransitions.Reset();
        ExperienceBarLevel = INDEX_NONE;
        for (auto* Meter : {TopHealthMeter.Get(), TopManaMeter.Get(), StaminaMeter.Get()})
            if (Meter) Meter->ResetAnimation();
        for (const auto& Meter : SurvivalMeters) if (Meter) Meter->ResetAnimation();
        RefreshTopVitals();
        RefreshStamina();
        RefreshExpBar();
    }

    // Only interpolate the handful of already-bound bars. No gameplay queries per bar.
    for (auto It = ResourceBarTransitions.CreateIterator(); It; ++It)
    {
        auto* Bar = It.Key().Get();
        if (!Bar) { It.RemoveCurrent(); continue; }
        const float Display = It.Value().ValueAt(Now);
        if (Bar->GetPercent() != Display) Bar->SetPercent(Display);
    }

    FMonsterHitFeedback Hit;
    const auto* Character = Cast<AFPSGAMECharacter>(Pawn);
    if (Character && ReadHUDTarget(*Character, Hit))
    {
        const bool bNewTarget = HUDMeterTarget != Hit.Target;
        const float HealthRatio = Hit.MaxHealth > 0.f
            ? FMath::Clamp(Hit.Health / Hit.MaxHealth, 0.f, 1.f)
            : 0.f;
        const float ShieldRatio = (Hit.MaxHealth > 0.f && Hit.Shield > 0.f)
            ? FMath::Clamp(Hit.Shield / Hit.MaxHealth, 0.f, 1.f)
            : 0.f;
        float ToughRatio = 0.f;
        if (Hit.ToughnessThreshold > 0.f)
        {
            if (Hit.ToughnessPhase == EMonsterToughnessPhase::Broken)
            {
                const float BrokenDur = Hit.ToughnessPhaseDuration > 0.01f ? Hit.ToughnessPhaseDuration : 3.f;
                ToughRatio = FMath::Clamp(Hit.ToughnessPhaseRemaining / BrokenDur, 0.f, 1.f);
            }
            else
            {
                ToughRatio = FMath::Clamp(Hit.Toughness / Hit.ToughnessThreshold, 0.f, 1.f);
            }
        }

        if (bNewTarget)
        {
            HUDMeterTarget = Hit.Target;
            HUDTargetHealthTransition.SetTarget(HealthRatio, Now, true);
            HUDTargetShieldTransition.SetTarget(ShieldRatio, Now, true);
            HUDTargetToughnessTransition.SetTarget(ToughRatio, Now, true);

            // Bootstrap a crisp trailing damage ghost even on the very first un-previewed hit.
            if (!Hit.bAimPreview && !Hit.bFriendly && Hit.Damage > 0.f && Hit.MaxHealth > 0.f)
            {
                const float PreHitRatio = FMath::Clamp((Hit.Health + Hit.Damage) / Hit.MaxHealth, HealthRatio, 1.f);
                HUDTargetHealthGhost.SetTarget(PreHitRatio, PreHitRatio, Now, true);
                HUDTargetHealthGhost.SetTarget(HealthRatio, PreHitRatio, Now, false);
                HUDTargetHealthFlashAt = Now;
            }
            else
            {
                HUDTargetHealthGhost.SetTarget(HealthRatio, HealthRatio, Now, true);
                HUDTargetHealthFlashAt = -10.0;
            }

            HUDTargetToughnessGhost.SetTarget(ToughRatio, ToughRatio, Now, true);
            HUDTargetToughnessFlashAt = (!Hit.bAimPreview && Hit.ToughnessPhase == EMonsterToughnessPhase::Broken) ? Now : -10.0;
        }
        else
        {
            const bool bPromotedFromPreview = bHUDTargetWasAimPreview && !Hit.bAimPreview;
            const bool bPhaseChanged = Hit.ToughnessPhase != HUDTargetLastToughnessPhase;

            HUDTargetHealthTransition.SetTarget(HealthRatio, Now, false);
            HUDTargetShieldTransition.SetTarget(ShieldRatio, Now, false);
            HUDTargetHealthGhost.SetTarget(HealthRatio, HUDTargetLastHealthRatio, Now, Hit.bAimPreview);
            if (!Hit.bAimPreview && (HealthRatio < HUDTargetLastHealthRatio - 0.002f || (bPromotedFromPreview && Hit.Damage > 0.f)))
            {
                HUDTargetHealthFlashAt = Now;
            }

            HUDTargetToughnessTransition.SetTarget(ToughRatio, Now, bPhaseChanged);
            if (Hit.ToughnessPhase == EMonsterToughnessPhase::Guarded && !Hit.bAimPreview)
            {
                HUDTargetToughnessGhost.SetTarget(ToughRatio, HUDTargetLastToughnessRatio, Now, bPhaseChanged);
                if (!bPhaseChanged && ToughRatio < HUDTargetLastToughnessRatio - 0.005f)
                {
                    HUDTargetToughnessFlashAt = Now;
                }
            }
            else
            {
                HUDTargetToughnessGhost.SetTarget(ToughRatio, ToughRatio, Now, true);
                if (!Hit.bAimPreview && bPhaseChanged && Hit.ToughnessPhase == EMonsterToughnessPhase::Broken)
                {
                    HUDTargetToughnessFlashAt = Now;
                }
            }
        }

        HUDTargetLastHealthRatio = HealthRatio;
        HUDTargetLastToughnessRatio = ToughRatio;
        HUDTargetLastToughnessPhase = Hit.ToughnessPhase;
        bHUDTargetWasAimPreview = Hit.bAimPreview;
    }
    else
    {
        HUDMeterTarget.Reset();
        HUDTargetHealthTransition = FColdSteelMeterTransition{};
        HUDTargetShieldTransition = FColdSteelMeterTransition{};
        HUDTargetToughnessTransition = FColdSteelMeterTransition{};
        HUDTargetHealthGhost = FColdSteelGhostTransition{};
        HUDTargetToughnessGhost = FColdSteelGhostTransition{};
        HUDTargetHealthFlashAt = -10.0;
        HUDTargetToughnessFlashAt = -10.0;
        HUDTargetLastHealthRatio = 1.f;
        HUDTargetLastToughnessRatio = 1.f;
        HUDTargetLastToughnessPhase = EMonsterToughnessPhase::Legacy;
        bHUDTargetWasAimPreview = false;
    }
}
