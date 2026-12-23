#include "M4GunsmithWidget.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelWeaponText.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/RuneSwordGuardTuning.h"
#include "../Weapons/ShieldStats.h"
#include "../Weapons/Shield/ModularShieldVisual.h"
#include "../Weapons/Shield/OffhandShieldAssets.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"

/**
 * 副手盾牌铁匠改造台预览与数值总览。
 *
 * 3D 预览默认以正面略偏 3/4 视角展示盾芯、橡木盾面与包边，支持鼠标 360° 拖动查看背面握柄与绑带；
 * 四槽（盾芯 / 盾牌包边 / 绑带护手 / 木面材质）均接入模块化组件装配。
 */
bool UM4GunsmithWidget::IsShieldWorkbench() const
{
    return Model()->IsShield(Model()->Definition());
}

void UM4GunsmithWidget::AppendShieldOverview(const FColdSteelItem& Item)
{
    const auto* Profile = GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    const auto BeforeParts = bCompareFactory ? FGunsmithParts() : Model()->Installed(Item);
    const auto Before = ColdSteelShield::Evaluate(Item, Profile, &BeforeParts);
    const auto After = ColdSteelShield::Evaluate(Item, Profile, &Model()->Draft());

    auto Row = [this](const TCHAR* Name, double Base, double Final, int32 Digits, const TCHAR* Unit, bool Lower = false)
    {
        const double Delta = Final - Base;
        const bool Same = FMath::Abs(Delta) < .00001;
        Overview.Add({ Name, FString::Printf(TEXT("%.*f%s"), Digits, Base, Unit),
            FString::Printf(TEXT("%.*f%s"), Digits, Final, Unit),
            Same ? TEXT("—") : FString::Printf(TEXT("%+.*f%s"), Digits, Delta, Unit),
            Same ? 0 : ((Delta > 0) != Lower ? 1 : -1) });
    };

    Row(ColdSteelWeaponText::PhysicalDefense, Before.PhysicalDefense, After.PhysicalDefense, 0, TEXT(""));
    if (Before.MagicDefense > 0. || After.MagicDefense > 0. || Before.BaseMagicDefense > 0.)
        Row(ColdSteelWeaponText::MagicDefense, Before.MagicDefense, After.MagicDefense, 0, TEXT(""));
    Row(ColdSteelWeaponText::ShieldGuardStamina, Before.GuardStaminaDeltaRatio() * 100., After.GuardStaminaDeltaRatio() * 100., 0, TEXT("%"), true);
    Row(ColdSteelWeaponText::BlockStaminaCost, RuneSwordGuardTuning::BlockStamina * Before.GuardStaminaMultiplier,
        RuneSwordGuardTuning::BlockStamina * After.GuardStaminaMultiplier, 1, TEXT(""), true);
    Row(ColdSteelWeaponText::ShieldParryWindow, Before.ParryWindowDeltaRatio() * 100., After.ParryWindowDeltaRatio() * 100., 0, TEXT("%"));
    Row(ColdSteelWeaponText::ParrySeconds, RuneSwordGuardTuning::ParrySeconds * Before.ParryWindowMultiplier,
        RuneSwordGuardTuning::ParrySeconds * After.ParryWindowMultiplier, 3, TEXT(" s"));
    if (!FMath::IsNearlyEqual(Before.ParryStunMultiplier, 1.) || !FMath::IsNearlyEqual(After.ParryStunMultiplier, 1.))
        Row(ColdSteelWeaponText::ParryStunSeconds, RuneSwordGuardTuning::ParryStunSeconds * Before.ParryStunMultiplier,
            RuneSwordGuardTuning::ParryStunSeconds * After.ParryStunMultiplier, 2, TEXT(" s"));
    const double BaseBlockRed = (1. - RuneSwordGuardTuning::DamageTakenRatio) * 100.;
    Row(ColdSteelWeaponText::ShieldBlockReduction, FMath::Clamp(BaseBlockRed + Before.Modifiers.BlockReductionAdd * 100., 0., 95.),
        FMath::Clamp(BaseBlockRed + After.Modifiers.BlockReductionAdd * 100., 0., 95.), 0, TEXT("%"));
    if (Before.Modifiers.RangedDamageReduction > 0. || After.Modifiers.RangedDamageReduction > 0.)
        Row(TEXT("远程伤害减免"), Before.Modifiers.RangedDamageReduction * 100., After.Modifiers.RangedDamageReduction * 100., 0, TEXT("%"));
    if (Before.Modifiers.PhysicalDamageReduction > 0. || After.Modifiers.PhysicalDamageReduction > 0.)
        Row(TEXT("物理伤害减免"), Before.Modifiers.PhysicalDamageReduction * 100., After.Modifiers.PhysicalDamageReduction * 100., 0, TEXT("%"));
    if (Before.Modifiers.MagicDamageReduction > 0. || After.Modifiers.MagicDamageReduction > 0.)
        Row(TEXT("魔法伤害减免"), Before.Modifiers.MagicDamageReduction * 100., After.Modifiers.MagicDamageReduction * 100., 0, TEXT("%"));
    if (!FMath::IsNearlyEqual(Before.Modifiers.GuardRangedStamina, 1.) || !FMath::IsNearlyEqual(After.Modifiers.GuardRangedStamina, 1.))
        Row(ColdSteelWeaponText::ShieldRangedStamina, (Before.Modifiers.GuardRangedStamina - 1.) * 100., (After.Modifiers.GuardRangedStamina - 1.) * 100., 0, TEXT("%"), true);
    if (!FMath::IsNearlyEqual(Before.Modifiers.GuardMagicStamina, 1.) || !FMath::IsNearlyEqual(After.Modifiers.GuardMagicStamina, 1.))
        Row(ColdSteelWeaponText::ShieldMagicStamina, (Before.Modifiers.GuardMagicStamina - 1.) * 100., (After.Modifiers.GuardMagicStamina - 1.) * 100., 0, TEXT("%"), true);
    if (!FMath::IsNearlyEqual(Before.Modifiers.GuardMoveSpeed, 1.) || !FMath::IsNearlyEqual(After.Modifiers.GuardMoveSpeed, 1.))
        Row(ColdSteelWeaponText::ShieldGuardMoveSpeed, FMath::Clamp(RuneSwordGuardTuning::MoveMultiplier * Before.Modifiers.GuardMoveSpeed, 0.2, 1.0) * 100.,
            FMath::Clamp(RuneSwordGuardTuning::MoveMultiplier * After.Modifiers.GuardMoveSpeed, 0.2, 1.0) * 100., 0, TEXT("%"));
    if (!FMath::IsNearlyEqual(Before.Modifiers.GuardRaiseSpeed, 1.) || !FMath::IsNearlyEqual(After.Modifiers.GuardRaiseSpeed, 1.))
    {
        Row(ColdSteelWeaponText::ShieldGuardRaiseSpeed, (Before.Modifiers.GuardRaiseSpeed - 1.) * 100., (After.Modifiers.GuardRaiseSpeed - 1.) * 100., 0, TEXT("%"));
        Row(TEXT("举盾耗时"), RuneSwordGuardTuning::RaiseSeconds / FMath::Clamp(Before.Modifiers.GuardRaiseSpeed, 0.5, 2.5),
            RuneSwordGuardTuning::RaiseSeconds / FMath::Clamp(After.Modifiers.GuardRaiseSpeed, 0.5, 2.5), 3, TEXT(" s"), true);
    }
    if (!FMath::IsNearlyEqual(Before.Modifiers.ShieldThrowCooldown, 1.) || !FMath::IsNearlyEqual(After.Modifiers.ShieldThrowCooldown, 1.))
        Row(ColdSteelWeaponText::ShieldThrowCooldown, Before.Modifiers.ShieldThrowCooldown, After.Modifiers.ShieldThrowCooldown, 2, TEXT("×"), true);
    if (!FMath::IsNearlyEqual(Before.Modifiers.FirearmRecoil, 1.) || !FMath::IsNearlyEqual(After.Modifiers.FirearmRecoil, 1.))
        Row(TEXT("主手持枪后坐力"), (Before.Modifiers.FirearmRecoil - 1.) * 100., (After.Modifiers.FirearmRecoil - 1.) * 100., 0, TEXT("%"), true);
    if (!FMath::IsNearlyZero(Before.Modifiers.FirearmStabilityBonus) || !FMath::IsNearlyZero(After.Modifiers.FirearmStabilityBonus))
        Row(TEXT("主手持枪稳定性"), Before.Modifiers.FirearmStabilityBonus * 100., After.Modifiers.FirearmStabilityBonus * 100., 0, TEXT("%"));
    if (!FMath::IsNearlyEqual(Before.Modifiers.FirearmReloadSpeed, 1.) || !FMath::IsNearlyEqual(After.Modifiers.FirearmReloadSpeed, 1.))
        Row(TEXT("主手持枪换弹速度"), (Before.Modifiers.FirearmReloadSpeed - 1.) * 100., (After.Modifiers.FirearmReloadSpeed - 1.) * 100., 0, TEXT("%"));
    if (!FMath::IsNearlyEqual(Before.Modifiers.SkillDamage, 1.) || !FMath::IsNearlyEqual(After.Modifiers.SkillDamage, 1.))
        Row(ColdSteelWeaponText::ShieldSkillDamage, Before.Modifiers.SkillDamage, After.Modifiers.SkillDamage, 2, TEXT("×"));
    if (!FMath::IsNearlyEqual(Before.Modifiers.NonThrowSkillDamage, 1.) || !FMath::IsNearlyEqual(After.Modifiers.NonThrowSkillDamage, 1.))
        Row(ColdSteelWeaponText::ShieldCloseSkillDamage, Before.Modifiers.NonThrowSkillDamage, After.Modifiers.NonThrowSkillDamage, 2, TEXT("×"));
    if (Before.Modifiers.GuardMeleeReflectRatio > 0. || After.Modifiers.GuardMeleeReflectRatio > 0.)
        Row(ColdSteelWeaponText::ShieldMeleeReflect, Before.Modifiers.GuardMeleeReflectRatio * 100., After.Modifiers.GuardMeleeReflectRatio * 100., 0, TEXT("%"));
    if (!FMath::IsNearlyEqual(Before.Modifiers.ActionStamina, 1.) || !FMath::IsNearlyEqual(After.Modifiers.ActionStamina, 1.))
        Row(ColdSteelWeaponText::AllActionStamina, (Before.Modifiers.ActionStamina - 1.) * 100., (After.Modifiers.ActionStamina - 1.) * 100., 0, TEXT("%"), true);
    if (!FMath::IsNearlyEqual(Before.Modifiers.MartialCooldown, 1.) || !FMath::IsNearlyEqual(After.Modifiers.MartialCooldown, 1.))
        Row(ColdSteelWeaponText::AllMartialCooldown, Before.Modifiers.MartialCooldown, After.Modifiers.MartialCooldown, 2, TEXT("×"), true);
    if (!FMath::IsNearlyEqual(Before.Modifiers.SlamDamage, 1.) || !FMath::IsNearlyEqual(After.Modifiers.SlamDamage, 1.))
        Row(TEXT("盾牌猛击伤害倍率"), Before.Modifiers.SlamDamage, After.Modifiers.SlamDamage, 2, TEXT("×"));
    if (!FMath::IsNearlyEqual(Before.Modifiers.ThrowDamage, 1.) || !FMath::IsNearlyEqual(After.Modifiers.ThrowDamage, 1.))
        Row(TEXT("复仇飞盾伤害倍率"), Before.Modifiers.ThrowDamage, After.Modifiers.ThrowDamage, 2, TEXT("×"));
    if (Before.Modifiers.ThrowBleedChance > 0. || After.Modifiers.ThrowBleedChance > 0.)
    {
        auto FmtThrowBleed = [](const FShieldModifiers& M) -> FString
        {
            return (M.ThrowBleedChance > 0. && M.ThrowBleedStacks > 0)
                ? FString::Printf(TEXT("%.0f%% · %d 层 / %.0f s"), M.ThrowBleedChance * 100., M.ThrowBleedStacks, M.ThrowBleedSeconds > 0. ? M.ThrowBleedSeconds : 5.)
                : TEXT("无");
        };
        const bool bChanged = !FMath::IsNearlyEqual(Before.Modifiers.ThrowBleedChance, After.Modifiers.ThrowBleedChance)
            || Before.Modifiers.ThrowBleedStacks != After.Modifiers.ThrowBleedStacks;
        const int32 Trend = !bChanged ? 0 : (After.Modifiers.ThrowBleedChance > Before.Modifiers.ThrowBleedChance ? 1 : -1);
        Overview.Add({ TEXT("飞盾流血触发"), FmtThrowBleed(Before.Modifiers), FmtThrowBleed(After.Modifiers),
            bChanged ? (Trend > 0 ? TEXT("新增") : TEXT("移除")) : TEXT("—"), Trend });
    }
    if (Before.Modifiers.SlamBleedChance > 0. || After.Modifiers.SlamBleedChance > 0.)
    {
        auto FmtBleed = [](const FShieldModifiers& M) -> FString
        {
            return (M.SlamBleedChance > 0. && M.SlamBleedStacks > 0)
                ? FString::Printf(TEXT("%.0f%% · %d 层 / %.0f s"), M.SlamBleedChance * 100., M.SlamBleedStacks, M.SlamBleedSeconds > 0. ? M.SlamBleedSeconds : 5.)
                : TEXT("无");
        };
        const bool bChanged = !FMath::IsNearlyEqual(Before.Modifiers.SlamBleedChance, After.Modifiers.SlamBleedChance)
            || Before.Modifiers.SlamBleedStacks != After.Modifiers.SlamBleedStacks;
        const int32 Trend = !bChanged ? 0 : (After.Modifiers.SlamBleedChance > Before.Modifiers.SlamBleedChance ? 1 : -1);
        Overview.Add({ TEXT("猛击流血触发"), FmtBleed(Before.Modifiers), FmtBleed(After.Modifiers),
            bChanged ? (Trend > 0 ? TEXT("新增") : TEXT("移除")) : TEXT("—"), Trend });
    }
    if (Before.Modifiers.BashBleedChance > 0. || After.Modifiers.BashBleedChance > 0.)
    {
        auto FmtBashBleed = [](const FShieldModifiers& M) -> FString
        {
            return (M.BashBleedChance > 0. && M.BashBleedStacks > 0)
                ? FString::Printf(TEXT("%.0f%% · %d 层 / %.0f s"), M.BashBleedChance * 100., M.BashBleedStacks, M.BashBleedSeconds > 0. ? M.BashBleedSeconds : 5.)
                : TEXT("无");
        };
        const bool bChanged = !FMath::IsNearlyEqual(Before.Modifiers.BashBleedChance, After.Modifiers.BashBleedChance)
            || Before.Modifiers.BashBleedStacks != After.Modifiers.BashBleedStacks;
        const int32 Trend = !bChanged ? 0 : (After.Modifiers.BashBleedChance > Before.Modifiers.BashBleedChance ? 1 : -1);
        Overview.Add({ TEXT("盾击流血触发"), FmtBashBleed(Before.Modifiers), FmtBashBleed(After.Modifiers),
            bChanged ? (Trend > 0 ? TEXT("新增") : TEXT("移除")) : TEXT("—"), Trend });
    }
    if (!FMath::IsNearlyEqual(Before.Modifiers.BashKnockback, 1.) || !FMath::IsNearlyEqual(After.Modifiers.BashKnockback, 1.))
        Row(TEXT("盾击击退倍率"), Before.Modifiers.BashKnockback, After.Modifiers.BashKnockback, 2, TEXT("×"));
    if (!FMath::IsNearlyEqual(Before.Modifiers.SkillCooldown, 1.) || !FMath::IsNearlyEqual(After.Modifiers.SkillCooldown, 1.))
        Row(ColdSteelWeaponText::ShieldSkillCooldown, Before.Modifiers.SkillCooldown, After.Modifiers.SkillCooldown, 2, TEXT("×"), true);

    const FString EnhText = FString::Printf(TEXT("+%d / +%d"), After.EnhanceLevel, After.MaxEnhanceLevel);
    Overview.Add({ TEXT("强化等级"), EnhText, EnhText, TEXT("—"), 0 });
    Overview.Add({ TEXT("握持"), TEXT("副手 · 当前武器组生效"), TEXT("副手 · 当前武器组生效"), TEXT("—"), 0 });
}

void UM4GunsmithWidget::SetStandaloneShieldItem(const FColdSteelItem& Item)
{
    const bool bDraft = Model()->IsOpen() && Model()->Instance() == Item.InstanceId;
    const FGunsmithParts* ActiveDraft = bDraft ? &Model()->Draft() : nullptr;

    if (ColdSteelModularShield::Supports(Item))
    {
        const FString Key = Item.InstanceId + TEXT("|shield|") + ColdSteelModularShield::Key(Item, ActiveDraft, false);
        const bool bCreated = !StandaloneMelee || !StandaloneMelee->ComponentHasTag(TEXT("ShieldAssembly")) || !StandaloneKey.StartsWith(Item.InstanceId + TEXT("|shield|"));
        if (bCreated)
        {
            CloseStandalonePreview();
            InitializePreview();
            if (!Capture) return;
            StandaloneMelee = NewObject<UStaticMeshComponent>(GetTransientPackage(), NAME_None, RF_Transient);
            StandaloneMelee->ComponentTags.Add(TEXT("ShieldAssembly"));
            StandaloneMelee->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            StandaloneMelee->SetForcedLodModel(1);
            Studio->AddComponent(StandaloneMelee, FTransform::Identity);
        }
        if (ColdSteelModularShield::Apply(StandaloneMelee, Item, ActiveDraft, false))
        {
            if (StandaloneKey != Key)
            {
                StandaloneKey = Key;
                bPreviewStreamingDirty = true;
                PreviewMotion = 1.f;
            }
            if (bCreated) SetSidePreview(true);
            return;
        }
    }

    // Fallback to unified mesh when modular assets have not yet been imported.
    FString Path = ColdSteelInventory::Text(Item, TEXT("world_mesh"));
    if (Path.IsEmpty()) Path = OffhandShieldAssets::BucklerMesh;
    const FString Key = Item.InstanceId + TEXT("|shield_fallback|") + Path;
    if (StandaloneMelee && StandaloneKey == Key) return;
    CloseStandalonePreview();
    auto* Asset = LoadObject<UStaticMesh>(nullptr, *Path);
    if (!Asset) return;
    InitializePreview();
    if (!Capture) return;
    StandaloneMelee = NewObject<UStaticMeshComponent>(GetTransientPackage(), NAME_None, RF_Transient);
    StandaloneMelee->ComponentTags.Add(TEXT("ShieldAssembly"));
    StandaloneMelee->SetStaticMesh(Asset);
    StandaloneMelee->SetForcedLodModel(1);
    StandaloneMelee->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Studio->AddComponent(StandaloneMelee, FTransform::Identity);
    StandaloneKey = Key;
    bPreviewStreamingDirty = true;
    SetSidePreview(true);
}

void UM4GunsmithWidget::SyncStandaloneShieldPreview()
{
    if (!Capture || !StandaloneMelee || !StandaloneMelee->GetStaticMesh()) return;
    const auto* Item = GetGameInstance()->GetSubsystem<UColdSteelStatusModel>()->FindItem(Model()->Instance());
    if (Item && Model()->IsOpen() && StandaloneKey.StartsWith(Item->InstanceId + TEXT("|shield")))
    {
        SetStandaloneShieldItem(*Item);
    }

    const FBox Bounds = ColdSteelModularShield::LocalBounds(StandaloneMelee);
    // Shield local +X faces front boss, +Z is up. Rotate 158 deg yaw + 6 deg pitch so the viewer
    // immediately sees the front iron boss, oak planks & bevel depth (matching catalog icon framing),
    // while dragging orbits smoothly 360 deg around to inspect the rear grip & forearm strap.
    const FQuat Base = FRotator(6.f, 158.f, 0.f).Quaternion();
    const FQuat Turn(FVector::UpVector, FMath::DegreesToRadians(PreviewOrbit.X));
    const FQuat Tilt(FVector::RightVector, FMath::DegreesToRadians(PreviewOrbit.Y));
    const FQuat FinalRot = (Turn * Tilt * Base).GetNormalized();
    StandaloneMelee->SetWorldTransform(FTransform(FinalRot, FVector(500.f, 0.f, 0.f) - FinalRot.RotateVector(Bounds.GetCenter())));

    Capture->ShowOnlyComponents.Reset();
    for (auto* Part : ColdSteelModularShield::Components(StandaloneMelee))
        Capture->ShowOnlyComponent(Part);

    Capture->SetWorldTransform(FTransform::Identity);
    Capture->ProjectionType = ECameraProjectionMode::Orthographic;
    const float Aspect = float(PreviewTarget->SizeX) / FMath::Max(1, PreviewTarget->SizeY);
    const float Diameter = float(FMath::Max3(Bounds.GetSize().X, Bounds.GetSize().Y, Bounds.GetSize().Z));
    Capture->OrthoWidth = FMath::Max(36.f, FMath::Max(Diameter / .66f, Diameter * Aspect / .66f)) / PreviewZoom;
    const FVector2D Pan = EffectivePreviewPan();
    StandaloneMelee->SetWorldTransform(FTransform(FinalRot,
        FVector(500.f, float(Pan.X * Capture->OrthoWidth), -float(Pan.Y * (Capture->OrthoWidth / Aspect))) - FinalRot.RotateVector(Bounds.GetCenter())));
    Capture->bAutoCalculateOrthoPlanes = false;
    Capture->bUseCustomProjectionMatrix = true;
    const float Far = FMath::Max(2000.f, Diameter + 600.f);
    Capture->CustomProjectionMatrix = FReversedZOrthoMatrix(Capture->OrthoWidth * .5f, Capture->OrthoWidth * .5f / Aspect, 1.f / Far, -.1f);
    Studio->DirectionalLight->SetWorldRotation(FRotator(-34, -48, 0));
    StudioFill->SetWorldRotation(FRotator(-16, 145, 0));
}
