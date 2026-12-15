#pragma once

#include "CoreMinimal.h"
#include "M16WeaponAssets.h"

class UGunsmithSystem;
class USkeletalMesh;
class USkeletalMeshComponent;
struct FColdSteelItem;

namespace M16AstralOrrery
{
    inline constexpr const TCHAR* Weapon = M16WeaponAssets::Definition;
    inline constexpr const TCHAR* Slot = TEXT("body");
    inline constexpr const TCHAR* Id = TEXT("m16a2_astral_orrery_system");
    inline constexpr const TCHAR* FactoryMeshPath = M16WeaponAssets::MeshPath;
    inline constexpr const TCHAR* MeshPath = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/SK_M16_AstralOrrery_Manny.SK_M16_AstralOrrery_Manny");

    // ── Modular Pivot-at-Origin Rotating Gyroscope Rings, Detachable Star-Sapphire Orb Core & Trails ──
    inline constexpr const TCHAR* OrbCoreMeshPath    = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Rings/SM_M16Astral_OrbCore.SM_M16Astral_OrbCore");
    inline constexpr const TCHAR* Ring1MeshPath      = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Rings/SM_M16Astral_Ring1_InnerGold.SM_M16Astral_Ring1_InnerGold");
    inline constexpr const TCHAR* Ring2MeshPath      = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Rings/SM_M16Astral_Ring2_MidPlatinum.SM_M16Astral_Ring2_MidPlatinum");
    inline constexpr const TCHAR* Ring3MeshPath      = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Rings/SM_M16Astral_Ring3_OuterHalo.SM_M16Astral_Ring3_OuterHalo");
    inline constexpr const TCHAR* TrailInnerMeshPath = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Rings/SM_M16Astral_SpinTrail_Inner.SM_M16Astral_SpinTrail_Inner");
    inline constexpr const TCHAR* TrailMidMeshPath   = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Rings/SM_M16Astral_SpinTrail_Mid.SM_M16Astral_SpinTrail_Mid");

    // ── 「星陨核心」专属核心弹药（背包 1×1、最大堆叠 100、不进弹药带） ──
    inline constexpr const TCHAR* CoreAmmoId            = TEXT("astral_orrery_core");
    inline constexpr const TCHAR* CoreAmmoWorldMeshPath = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Rings/SM_M16Astral_CoreAmmo.SM_M16Astral_CoreAmmo");

    // ── 3A Blue Plasma Cannon & Energy Explosion VFX Assets (Non-Nanite, SM6 + HWRT Zero-Error) ──
    inline constexpr const TCHAR* PlasmaBeamMeshPath    = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/VFX/Meshes/SM_M16Astral_PlasmaBeam.SM_M16Astral_PlasmaBeam");
    inline constexpr const TCHAR* MuzzleChargeMeshPath  = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/VFX/Meshes/SM_M16Astral_MuzzleCharge.SM_M16Astral_MuzzleCharge");
    inline constexpr const TCHAR* BlastCoreMeshPath     = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/VFX/Meshes/SM_M16Astral_BlastCore.SM_M16Astral_BlastCore");
    inline constexpr const TCHAR* BlastDomeMeshPath     = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/VFX/Meshes/SM_M16Astral_BlastDome.SM_M16Astral_BlastDome");
    inline constexpr const TCHAR* BlastRingMeshPath     = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/VFX/Meshes/SM_M16Astral_BlastRing.SM_M16Astral_BlastRing");
    inline constexpr const TCHAR* BlastArcsMeshPath     = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/VFX/Meshes/SM_M16Astral_BlastArcs.SM_M16Astral_BlastArcs");
    inline constexpr const TCHAR* BlastScorchMeshPath   = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/VFX/Meshes/SM_M16Astral_BlastScorch.SM_M16Astral_BlastScorch");
    inline constexpr const TCHAR* CoreVentPlumeMeshPath = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/VFX/Meshes/SM_M16Astral_CoreVentPlume.SM_M16Astral_CoreVentPlume");

    inline constexpr const TCHAR* PlasmaBeamMatPath     = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/VFX/Materials/M_M16Astral_PlasmaBeam.M_M16Astral_PlasmaBeam");
    inline constexpr const TCHAR* MuzzleChargeMatPath   = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/VFX/Materials/M_M16Astral_MuzzleCharge.M_M16Astral_MuzzleCharge");
    inline constexpr const TCHAR* BlastCoreMatPath      = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/VFX/Materials/M_M16Astral_BlastCore.M_M16Astral_BlastCore");
    inline constexpr const TCHAR* BlastDomeMatPath      = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/VFX/Materials/M_M16Astral_BlastDome.M_M16Astral_BlastDome");
    inline constexpr const TCHAR* BlastRingMatPath      = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/VFX/Materials/M_M16Astral_BlastRing.M_M16Astral_BlastRing");
    inline constexpr const TCHAR* BlastArcsMatPath      = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/VFX/Materials/M_M16Astral_BlastArcs.M_M16Astral_BlastArcs");
    inline constexpr const TCHAR* BlastScorchMatPath    = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/VFX/Materials/M_M16Astral_BlastScorch.M_M16Astral_BlastScorch");
    inline constexpr const TCHAR* CoreVentPlumeMatPath  = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/VFX/Materials/M_M16Astral_CoreVentPlume.M_M16Astral_CoreVentPlume");
    inline constexpr const TCHAR* PlasmaExplosionNiagaraPath = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/VFX/NS_M16Astral_PlasmaExplosion.NS_M16Astral_PlasmaExplosion");

    // ── Cosmic-Energy 48kHz/24-bit Audio Suite (1P Stereo + 3P Spatial Mono _3D + Attenuation) ──
    inline constexpr const TCHAR* PlasmaAttenuationPath    = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Audio/ATT_M16Astral_Plasma_3D.ATT_M16Astral_Plasma_3D");
    inline constexpr const TCHAR* PlasmaConcurrencyPath    = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Audio/CON_M16Astral_Plasma.CON_M16Astral_Plasma");
    inline constexpr const TCHAR* ChargeStartSoundPath     = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Audio/SW_M16Astral_Charge_Start.SW_M16Astral_Charge_Start");
    inline constexpr const TCHAR* ChargeMidSoundPath       = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Audio/SW_M16Astral_Charge_Mid.SW_M16Astral_Charge_Mid");
    inline constexpr const TCHAR* ChargeEndSoundPath       = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Audio/SW_M16Astral_Charge_End.SW_M16Astral_Charge_End");
    inline constexpr const TCHAR* ChargeStart3DSoundPath   = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Audio/SW_M16Astral_Charge_Start_3D.SW_M16Astral_Charge_Start_3D");
    inline constexpr const TCHAR* ChargeMid3DSoundPath     = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Audio/SW_M16Astral_Charge_Mid_3D.SW_M16Astral_Charge_Mid_3D");
    inline constexpr const TCHAR* ChargeEnd3DSoundPath     = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Audio/SW_M16Astral_Charge_End_3D.SW_M16Astral_Charge_End_3D");
    inline constexpr const TCHAR* DischargeFireSoundPath   = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Audio/SW_M16Astral_DischargeFire.SW_M16Astral_DischargeFire");
    inline constexpr const TCHAR* DischargeFire3DSoundPath = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Audio/SW_M16Astral_DischargeFire_3D.SW_M16Astral_DischargeFire_3D");
    inline constexpr const TCHAR* PlasmaBlastSoundPath     = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Audio/SW_M16Astral_PlasmaBlast.SW_M16Astral_PlasmaBlast");
    inline constexpr const TCHAR* PlasmaBlast3DSoundPath   = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Audio/SW_M16Astral_PlasmaBlast_3D.SW_M16Astral_PlasmaBlast_3D");
    inline constexpr const TCHAR* CoreEjectSoundPath       = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Audio/SW_M16Astral_CoreEject.SW_M16Astral_CoreEject");
    inline constexpr const TCHAR* CoreEject3DSoundPath     = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Audio/SW_M16Astral_CoreEject_3D.SW_M16Astral_CoreEject_3D");
    inline constexpr const TCHAR* CoreInsertSoundPath      = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Audio/SW_M16Astral_CoreInsert.SW_M16Astral_CoreInsert");
    inline constexpr const TCHAR* CoreInsert3DSoundPath    = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Audio/SW_M16Astral_CoreInsert_3D.SW_M16Astral_CoreInsert_3D");
    inline constexpr const TCHAR* CoreIgniteSoundPath      = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Audio/SW_M16Astral_CoreIgnite.SW_M16Astral_CoreIgnite");
    inline constexpr const TCHAR* CoreIgnite3DSoundPath    = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Audio/SW_M16Astral_CoreIgnite_3D.SW_M16Astral_CoreIgnite_3D");

    // ── Custom 1P 60fps Core + Concentric Rings Replacement Animation ──
    inline constexpr const TCHAR* CoreSwapAnimPath = TEXT("/Game/Weapons/M16A2/AstralOrrery_20261215/Animations/A_M16_Astral_CoreSwap.A_M16_Astral_CoreSwap");

    // Exact Star-Sapphire Core Center in UE WPN_root bone-local units (WPN_root carries 100x scale:
    // 1.0 unit = 100 cm; +Y forward along barrel, +Z up). Matches Blender (-0.00004, -0.1720, +0.0935) m.
    inline const FVector CoreCenterInWpnRoot(-0.00004, 0.1720, 0.0935);

    // Relative scale when attaching cm-authored modular ring StaticMeshes to 100x-scaled WPN_root.
    inline constexpr float RingAttachScale = 0.01f;

    // External muzzle attachment forward shift (cm) so suppressors/brakes seat flush on the
    // compensator-free V4 flush square muzzle crown (Y=78.50 cm vs factory mount bone Y=74.79 cm).
    inline constexpr float MuzzleForwardOffsetCM = 3.70f;

    // Bottom single Picatinny tactical rail seat height (cm) matching M16DawnVerdict underside rail.
    inline constexpr double BottomRailFaceZCM = 5.65;

    // ── 「星陨五联齐射」5-Round Quincunx Volley & Distance-Staged Spread Parameters ──
    inline constexpr int32 VolleyBulletCount = 5;
    // Synchronized volley inter-shot recovery (seconds).
    inline constexpr float VolleyRecoverySeconds = 0.40f;
    // Half-side of the tight square formation inside 50 m (4.5 cm -> 9.0 cm x 9.0 cm crisp quincunx).
    inline constexpr float SquareHalfOffsetCM = 4.5f;
    // Strictly ZERO added spread within 50 m (5000 cm); progressive spread begins smoothly past 50 m.
    inline constexpr float ZeroSpreadRangeCM = 5000.0f;
    // Post-50 m progressive outward expansion: Offset(excess) = Linear * excess + Quad * excess^2 / 10000.
    // Corner square side: 9.0 cm (0..50 m) -> ~23.7 cm (70 m) -> ~53.2 cm (100 m) -> ~122 cm (150 m).
    inline constexpr float PostSpreadLinearRate = 0.0045f;
    inline constexpr float PostSpreadQuadRate = 0.0035f;
    // Center bullet post-50 m micro-dispersion scale relative to corner expansion.
    inline constexpr float CenterPostSpreadScale = 0.32f;

    // ── 「星陨超载电浆炮」Hold-to-Charge (NO Fire-Mode Switch!), Recoil, CoreSwap & INT/WIS Magic Blast ──
    // Quick tap (< TapVolleyMaxHoldSeconds) fires standard 5-round Quincunx Volley.
    // Holding LMB past ChargeStartDelaySeconds starts the 1.50 s zero-ammo plasma charge!
    inline constexpr float ChargeStartDelaySeconds   = 0.14f;
    inline constexpr float TapVolleyMaxHoldSeconds   = 0.22f;
    inline constexpr float PlasmaChargeDuration      = 1.50f;
    inline constexpr float ServerChargeTolerance     = 1.28f;
    inline constexpr float ServerMinDischargeGap     = 1.80f;
    inline constexpr float ChargeMidTriggerSec       = 0.330f;
    inline constexpr float ChargeEndTriggerSec       = 1.180f;
    inline constexpr float DischargeRecoilDuration   = 0.46f;
    inline constexpr float MuzzleBurstDuration       = 0.28f;
    inline constexpr float PlasmaRangeCM             = 22000.0f; // 220 m instant ionized plasma cannon ray

    // High Magic Damage (INT Primary, WIS Secondary + MATK, +8%/enhance level, +15% innate magic pen) & 3.8 m Blue Plasma Energy Explosion
    inline constexpr float PlasmaBlastRadiusCM          = 380.0f;
    inline constexpr double PlasmaBaseFlatDamage        = 220.0;
    inline constexpr double PlasmaMatkScale             = 2.80;
    inline constexpr double PlasmaIntScale              = 7.50;
    inline constexpr double PlasmaWisScale              = 3.50;
    inline constexpr double PlasmaEnhanceScalePerLevel  = 0.08;
    inline constexpr double PlasmaInnateMagicPen        = 0.15;
    inline constexpr float PlasmaOuterSplashRatio    = 0.65f;
    inline constexpr float PlasmaBeamTotalDuration   = 1.10f;
    inline constexpr float PlasmaBlastTotalDuration  = 1.90f;

    // CoreSwap V3 animation sync timestamps (synchronized with coreswap_anim_receipt.json, V3_PalmCenter_ForcefulSlap, 121f @ 60fps = 2.000s, BVHTree 0-overlap verified)
    inline constexpr float CoreSwapDefaultDuration   = 2.0000f;
    inline constexpr float CoreSwapDetachTimeSec     = 0.4000f; // F024: palm-center grasp lock & brisk wrist-flick unlock pop
    inline constexpr float CoreSwapHiddenSwapTimeSec = 0.9000f; // F054: 100% off-screen below frustum -> swap to fresh sapphire core
    inline constexpr float CoreSwapAttachTimeSec     = 1.4167f; // F085: explosive 100 ms (236 cm/s) forceful palm-slap impact & magnetic seat
    inline constexpr float CoreSwapIgniteTimeSec     = 1.5167f; // F091: fresh sapphire core ignition & elastic palm peel
    // Exact hand_l-relative palm-hollow Core+Rings attach offset & quaternion verified at 0.0016 mm round-trip precision (+5.39 mm palm kiss clearance)
    inline const FVector CoreHandLocalPosCM(7.4, -5.6, -0.3);
    inline const FVector CoreHandLocalPosBoneUnit(0.074, -0.056, -0.003);
    inline const FQuat CoreHandLocalQuat(0.573484, 0.749367, 0.262864, 0.201167);

    // Component tag applied to 1P dynamic ring/VFX meshes so FPSPlayerBodyEquipment skips copying frozen
    // duplicates onto 3P while UpdateGunsmithCapture & Pickups still include them cleanly.
    inline const FName DynamicRingTag(TEXT("AstralOrreryDynamicRing"));

    /** Quincunx pattern in camera-aligned (Right, Up) normalized coordinates:
     *  0: Center (0,0), 1..4: Four corners of a square (-1,+1), (+1,+1), (-1,-1), (+1,-1).
     *  Ordering ensures partial magazines (<5 rounds) remain centered and symmetric. */
    inline FVector2D QuincunxOffset(int32 BulletIndex)
    {
        switch (BulletIndex)
        {
        case 0:  return FVector2D( 0.0,  0.0);
        case 1:  return FVector2D(-1.0,  1.0);
        case 2:  return FVector2D( 1.0,  1.0);
        case 3:  return FVector2D(-1.0, -1.0);
        case 4:  return FVector2D( 1.0, -1.0);
        default: return FVector2D::ZeroVector;
        }
    }

    bool MatchesMesh(const USkeletalMesh* Mesh);
    bool InstalledOn(const USkeletalMeshComponent* Host);
    bool IsInstalledParts(const FString& Definition, const TMap<FString, FString>& Parts);
    bool InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith);
}
