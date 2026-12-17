#pragma once

#include "CoreMinimal.h"
#include "UObject/SoftObjectPath.h"

enum class EThrowableKind : uint8
{
	Frag       = 0,
	Incendiary = 1,
	Stun       = 2,
};

namespace ThrowableAssets
{
	inline constexpr const TCHAR* XM108ItemId = TEXT("ue_xm108_frag_grenade");
	inline constexpr const TCHAR* M440ItemId  = TEXT("ue_m440_incendiary_grenade");
	inline constexpr const TCHAR* M84XItemId  = TEXT("ue_m84x_stun_grenade");

	// 1P Shared Arms Rig (inherits ModularOutfit "FrostArms" gloves/sleeves/bare skin automatically!)
	inline constexpr const TCHAR* ArmsMeshPath = TEXT("/Game/Weapons/FrostCrystalSword20260915/Modules20260915/SK_FrostSword_Arms.SK_FrostSword_Arms");

	// 1P 120fps V13/V15/V16 Shared Archetype-A Grenade Animations (COD Quick-Throw + Handheld Locomotion)
	inline constexpr const TCHAR* AnimFragDrawPinPull = TEXT("/Game/Weapons/Throwables/Animations/A_Throw_Frag_DrawPinPull.A_Throw_Frag_DrawPinPull");
	inline constexpr const TCHAR* AnimFragCookIdle    = TEXT("/Game/Weapons/Throwables/Animations/A_Throw_Frag_CookIdle.A_Throw_Frag_CookIdle");
	inline constexpr const TCHAR* AnimFragRelease     = TEXT("/Game/Weapons/Throwables/Animations/A_Throw_Frag_Release.A_Throw_Frag_Release");
	inline constexpr const TCHAR* AnimFragQuickThrow  = TEXT("/Game/Weapons/Throwables/Animations/A_Throw_Frag_QuickThrow.A_Throw_Frag_QuickThrow");
	inline constexpr const TCHAR* AnimFragCancel      = TEXT("/Game/Weapons/Throwables/Animations/A_Throw_Frag_Cancel.A_Throw_Frag_Cancel");
	inline constexpr const TCHAR* AnimFragHeldDraw    = TEXT("/Game/Weapons/Throwables/Animations/A_Throw_Frag_HeldDraw.A_Throw_Frag_HeldDraw");
	inline constexpr const TCHAR* AnimFragHeldIdle    = TEXT("/Game/Weapons/Throwables/Animations/A_Throw_Frag_HeldIdle.A_Throw_Frag_HeldIdle");
	inline constexpr const TCHAR* AnimFragHeldWalk    = TEXT("/Game/Weapons/Throwables/Animations/A_Throw_Frag_HeldWalk.A_Throw_Frag_HeldWalk");
	inline constexpr const TCHAR* AnimFragHeldSprint  = TEXT("/Game/Weapons/Throwables/Animations/A_Throw_Frag_HeldSprint.A_Throw_Frag_HeldSprint");
	inline constexpr const TCHAR* AnimFragHeldHolster = TEXT("/Game/Weapons/Throwables/Animations/A_Throw_Frag_HeldHolster.A_Throw_Frag_HeldHolster");

	// XM-108 Modular Static Meshes (Non-Nanite 3-LODs on Full & Body)
	inline constexpr const TCHAR* MeshXM108Full            = TEXT("/Game/Weapons/Throwables/XM108Frag/SM_XM108_Frag_Full.SM_XM108_Frag_Full");
	inline constexpr const TCHAR* MeshXM108Body            = TEXT("/Game/Weapons/Throwables/XM108Frag/SM_XM108_Frag_Body.SM_XM108_Frag_Body");
	inline constexpr const TCHAR* MeshXM108Spoon           = TEXT("/Game/Weapons/Throwables/XM108Frag/SM_XM108_Frag_Spoon.SM_XM108_Frag_Spoon");
	inline constexpr const TCHAR* MeshXM108PinRing         = TEXT("/Game/Weapons/Throwables/XM108Frag/SM_XM108_Frag_PinRing.SM_XM108_Frag_PinRing");
	inline constexpr const TCHAR* MeshXM108PinRingFinger   = TEXT("/Game/Weapons/Throwables/XM108Frag/SM_XM108_Frag_PinRing_FingerPivot.SM_XM108_Frag_PinRing_FingerPivot");

	// M-440 Incendiary / Thermite Modular Static Meshes (Non-Nanite 3-LODs on Full & Body)
	inline constexpr const TCHAR* MeshM440Full             = TEXT("/Game/Weapons/Throwables/M440Incendiary/SM_M440_Incendiary_Full.SM_M440_Incendiary_Full");
	inline constexpr const TCHAR* MeshM440Body             = TEXT("/Game/Weapons/Throwables/M440Incendiary/SM_M440_Incendiary_Body.SM_M440_Incendiary_Body");
	inline constexpr const TCHAR* MeshM440Spoon            = TEXT("/Game/Weapons/Throwables/M440Incendiary/SM_M440_Incendiary_Spoon.SM_M440_Incendiary_Spoon");
	inline constexpr const TCHAR* MeshM440PinRing          = TEXT("/Game/Weapons/Throwables/M440Incendiary/SM_M440_Incendiary_PinRing.SM_M440_Incendiary_PinRing");
	inline constexpr const TCHAR* MeshM440PinRingFinger    = TEXT("/Game/Weapons/Throwables/M440Incendiary/SM_M440_Incendiary_PinRing_FingerPivot.SM_M440_Incendiary_PinRing_FingerPivot");

	// M-84X Tactical Stun Grenade (震撼弹) Modular Static Meshes (Non-Nanite 3-LODs on Full & Body)
	inline constexpr const TCHAR* MeshM84XFull             = TEXT("/Game/Weapons/Throwables/M84XStun/SM_M84X_Stun_Full.SM_M84X_Stun_Full");
	inline constexpr const TCHAR* MeshM84XBody             = TEXT("/Game/Weapons/Throwables/M84XStun/SM_M84X_Stun_Body.SM_M84X_Stun_Body");
	inline constexpr const TCHAR* MeshM84XSpoon            = TEXT("/Game/Weapons/Throwables/M84XStun/SM_M84X_Stun_Spoon.SM_M84X_Stun_Spoon");
	inline constexpr const TCHAR* MeshM84XPinRing          = TEXT("/Game/Weapons/Throwables/M84XStun/SM_M84X_Stun_PinRing.SM_M84X_Stun_PinRing");
	inline constexpr const TCHAR* MeshM84XPinRingFinger    = TEXT("/Game/Weapons/Throwables/M84XStun/SM_M84X_Stun_PinRing_FingerPivot.SM_M84X_Stun_PinRing_FingerPivot");

	// AAA Explosion & Thermite VFX Assets (Custom SM6 Shockwave / Smoke / Molten Pool / Spark Droplets)
	inline constexpr const TCHAR* MeshShockRingDisc   = TEXT("/Game/Weapons/Throwables/VFX/SM_XM108_ShockRingDisc.SM_XM108_ShockRingDisc");
	inline constexpr const TCHAR* MeshShockDome       = TEXT("/Game/Weapons/Throwables/VFX/SM_XM108_ShockDome.SM_XM108_ShockDome");
	inline constexpr const TCHAR* MeshSmokePlume      = TEXT("/Game/Weapons/Throwables/VFX/SM_XM108_SmokePlumeMesh.SM_XM108_SmokePlumeMesh");
	inline constexpr const TCHAR* MeshDebrisChunk     = TEXT("/Game/Weapons/Throwables/VFX/SM_XM108_DebrisChunk.SM_XM108_DebrisChunk");
	inline constexpr const TCHAR* MeshM440MoltenDisc  = TEXT("/Game/Weapons/Throwables/VFX/SM_M440_MoltenDisc.SM_M440_MoltenDisc");
	inline constexpr const TCHAR* MeshM440SparkShard  = TEXT("/Game/Weapons/Throwables/VFX/SM_M440_SparkShard.SM_M440_SparkShard");

	inline constexpr const TCHAR* MatBlastFireball    = TEXT("/Game/Weapons/Throwables/VFX/M_XM108_BlastFireball.M_XM108_BlastFireball");
	inline constexpr const TCHAR* MatShockwaveDome    = TEXT("/Game/Weapons/Throwables/VFX/M_XM108_ShockwaveDome.M_XM108_ShockwaveDome");
	inline constexpr const TCHAR* MatGroundMistRing   = TEXT("/Game/Weapons/Throwables/VFX/M_XM108_GroundMistRing.M_XM108_GroundMistRing");
	inline constexpr const TCHAR* MatBillowSmoke      = TEXT("/Game/Weapons/Throwables/VFX/M_XM108_BillowSmoke.M_XM108_BillowSmoke");
	inline constexpr const TCHAR* MatDebrisChunk      = TEXT("/Game/Weapons/Throwables/VFX/M_XM108_DebrisChunk.M_XM108_DebrisChunk");
	inline constexpr const TCHAR* MatM440MoltenPool   = TEXT("/Game/Weapons/Throwables/VFX/M_M440_MoltenPool.M_M440_MoltenPool");
	inline constexpr const TCHAR* MatM440MoltenDecal  = TEXT("/Game/Weapons/Throwables/VFX/M_M440_MoltenDecal.M_M440_MoltenDecal");
	inline constexpr const TCHAR* MatM440SparkShard   = TEXT("/Game/Weapons/Throwables/VFX/M_M440_ThermiteSpark.M_M440_ThermiteSpark");
	inline constexpr const TCHAR* MatM84XFlashStar    = TEXT("/Game/Weapons/Throwables/VFX/M_M84X_FlashStar.M_M84X_FlashStar");

	// Shared Project Niagara, Heat-Refraction, Scorch & Attenuation Layers
	inline constexpr const TCHAR* NiagaraExplosion    = TEXT("/Game/NiagaraExamples/FX_Explosions/NS_Explosion_Medium.NS_Explosion_Medium");
	inline constexpr const TCHAR* NiagaraDirtBurst    = TEXT("/Game/NiagaraExamples/FX_Explosions/NS_Dirt_Explosion_Medium.NS_Dirt_Explosion_Medium");
	inline constexpr const TCHAR* NiagaraSparkBurst   = TEXT("/Game/NiagaraExamples/FX_Sparks/NS_Spark_Burst.NS_Spark_Burst");
	inline constexpr const TCHAR* NiagaraGroundFire   = TEXT("/Game/Skills/FireMagic20260921/MeteorCataclysmR8/NS_MeteorGroundFireR8.NS_MeteorGroundFireR8");
	inline constexpr const TCHAR* MatHeatShockwave    = TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/M_FireballHeatShockwave.M_FireballHeatShockwave");
	inline constexpr const TCHAR* MatMeteorScorch     = TEXT("/Game/Skills/FireMagic20260921/MeteorCataclysmR8/M_MeteorScorchR8.M_MeteorScorchR8");
	inline constexpr const TCHAR* SoundAttenFire      = TEXT("/Game/Skills/FireMagic20260921/ATT_FireMagic.ATT_FireMagic");

	// 48kHz / 24-bit Tactical Grenade & Thermite Audio
	inline constexpr const TCHAR* SoundPinPull        = TEXT("/Game/Weapons/Throwables/Audio/S_XM108_PinPull.S_XM108_PinPull");
	inline constexpr const TCHAR* SoundSpoonPing      = TEXT("/Game/Weapons/Throwables/Audio/S_XM108_SpoonPing.S_XM108_SpoonPing");
	inline constexpr const TCHAR* SoundBounce         = TEXT("/Game/Weapons/Throwables/Audio/S_XM108_Bounce.S_XM108_Bounce");
	inline constexpr const TCHAR* SoundThrowWhoosh    = TEXT("/Game/Weapons/Throwables/Audio/S_XM108_ThrowWhoosh.S_XM108_ThrowWhoosh");
	inline constexpr const TCHAR* SoundBlastCrack     = TEXT("/Game/Weapons/Throwables/Audio/S_XM108_BlastCrack.S_XM108_BlastCrack");
	inline constexpr const TCHAR* SoundBlastSubLayer  = TEXT("/Game/Skills/FireMagic20260921/MeteorImpactWeightV5/S_MeteorImpact.S_MeteorImpact");
	inline constexpr const TCHAR* SoundThermiteIgnite = TEXT("/Game/Weapons/Throwables/Audio/S_M440_ThermiteIgnite.S_M440_ThermiteIgnite");
	inline constexpr const TCHAR* SoundFireZoneLoop   = TEXT("/Game/Weapons/Throwables/Audio/S_M440_FireZoneLoop.S_M440_FireZoneLoop");
	inline constexpr const TCHAR* SoundStunDetonate   = TEXT("/Game/Weapons/Throwables/Audio/S_M84X_StunDetonate.S_M84X_StunDetonate");
	inline constexpr const TCHAR* SoundTinnitusRing   = TEXT("/Game/Weapons/Throwables/Audio/S_M84X_TinnitusRing.S_M84X_TinnitusRing");

	// V15 Unified 1P hand_r -> WPN_root rigid palm-grip transform (verified <= 0.0005 cm across all 10 Frag clips!)
	inline const FVector FragHandRelativeLocation(-8.5216f, 4.3650f, 1.6940f);
	inline const FVector FragHandRelativeLocationRig(-0.085216f, 0.043650f, 0.016940f);
	inline const FQuat   FragHandRelativeRotation(0.126094f, -0.189849f, -0.854487f, 0.466808f);

	// V13/V16 Exact Frag Event Timestamps (seconds, 120fps authored)
	inline constexpr float DrawPinPullDuration  = 0.8333f;
	inline constexpr float DrawPinGrabTime      = 0.300f;
	inline constexpr float DrawPinDetachTime    = 0.400f;
	inline constexpr float DrawPinClearTime     = 0.500f;

	inline constexpr float ReleaseDuration      = 0.6333f;
	inline constexpr float ReleaseThrowTime     = 0.300f;
	inline constexpr float ReleaseHandsClear    = 0.567f;

	inline constexpr float QuickThrowDuration   = 1.1333f;
	inline constexpr float QuickThrowPinGrab    = 0.300f;
	inline constexpr float QuickThrowPinDetach  = 0.400f;
	inline constexpr float QuickThrowRelease    = 0.833f;
	inline constexpr float QuickThrowHandsClear = 1.100f;

	inline constexpr float CancelDuration       = 0.500f;
	inline constexpr float CancelPinReseat      = 0.250f;

	// V14/V15 Handheld Locomotion Timings & Reference Speeds
	inline constexpr float HeldDrawDuration     = 0.500f;
	inline constexpr float HeldHolsterDuration  = 0.300f;
	inline constexpr float HeldWalkRefSpeed     = 337.5f;
	inline constexpr float HeldSprintRefSpeed   = 525.0f;

	// XM-108 Frag Tactical Gameplay & Shared Ballistics Specs (Magic Damage: Spirit Primary + Agility Secondary; synced with items.json)
	inline constexpr float DefaultFuseSeconds           = 3.50f;
	inline constexpr float DefaultBlastRadiusCm         = 680.f;
	inline constexpr float DamageBase                   = 120.f;  // Base Magic Damage
	inline constexpr float DamageSpiritScale            = 9.0f;   // 精神 (wis) 主成长系数
	inline constexpr float DamageAgilityScale           = 4.0f;   // 敏捷 (dex) 副成长系数
	inline constexpr float PlayerDamageRatio            = 0.45f;  // 对玩家波及伤害倍率（按受击玩家魔防结算）
	inline constexpr float DefaultCenterDamage          = 250.f;  // Fallback baseline (Wis=10, Dex=10 -> 120 + 90 + 40)
	inline constexpr float DefaultEdgeScale             = 0.28f;
	inline constexpr float DefaultPlayerCenterDamage    = 112.f;  // Fallback baseline (floor(250 * 0.45))
	inline constexpr float DefaultMonsterKnockbackSpeed = 620.f;  // Monster horizontal blast impulse (cm/s)
	inline constexpr float DefaultMonsterKnockbackLift  = 240.f;  // Monster vertical lift (cm/s)
	inline constexpr float DefaultPlayerKnockbackSpeed  = 540.f;  // Player horizontal blast knockback (cm/s)
	inline constexpr float DefaultPlayerKnockbackLift   = 260.f;  // Player vertical lift (cm/s)
	inline constexpr float DefaultKnockbackEdgeScale    = 0.35f;  // Edge knockback floor at 6.8 m
	inline constexpr float DefaultRagdollImpulse        = 1650.f; // Radial impulse on killed monster ragdolls
	inline constexpr float ThrowSpeedCmPerSec           = 1580.f;
	inline constexpr float ThrowUpBoostCmPerSec         = 240.f;
	inline constexpr float ThrowPawnVelInherit          = 0.35f;
	inline constexpr float GravityCmPerSec2             = 1120.f;
	inline constexpr float ProjectileRadiusCm           = 4.6f;

	// M-440 Incendiary / Thermite Tactical Gameplay Specs (Fire Magic Burst + 7.0s Blazing Fire-Zone DoT; synced with items.json)
	inline constexpr float IncendiaryFuseSeconds        = 2.80f;  // Snappy tactical fuse (still fully cookable)
	inline constexpr float IncendiaryRadiusCm           = 460.f;  // 4.6 m blazing molten thermite fire sea
	inline constexpr float IncendiaryBurnDuration       = 7.00f;  // 7.0 s persistent area denial burn
	inline constexpr float IncendiaryTickInterval       = 0.50f;  // 14 authoritative burn ticks (0.5s cadence)
	inline constexpr float IncendiaryBurstBase          = 60.f;   // Initial thermite ignition flash Magic Damage base
	inline constexpr float IncendiaryBurstSpiritScale   = 4.5f;   // 精神 (wis) 主成长系数（引爆）
	inline constexpr float IncendiaryBurstAgilityScale  = 2.0f;   // 敏捷 (dex) 副成长系数（引爆）
	inline constexpr float IncendiaryTickBase           = 28.f;   // Per-0.5s burn tick Magic Damage base (56 DPS base)
	inline constexpr float IncendiaryTickSpiritScale    = 2.4f;   // 精神 (wis) 主成长系数（每 0.5s，即 +4.8 DPS/点）
	inline constexpr float IncendiaryTickAgilityScale   = 1.1f;   // 敏捷 (dex) 副成长系数（每 0.5s，即 +2.2 DPS/点）
	inline constexpr float IncendiaryPlayerDamageRatio  = 0.38f;  // 玩家步入火海/引爆波及倍率（魔防结算，无无限硬直）
	inline constexpr float IncendiaryEdgeScale          = 0.55f;  // 火焰区边缘仍保持 55% 灼烧伤害
	inline constexpr float IncendiaryIceWallMultiplier  = 2.50f;  // 铝热高温对冰墙造成 2.5 倍熔融伤害

	// M-84X Stun Grenade (震撼弹) Tactical Gameplay Specs (3.0s Base Stun, +1.0s = 4.0s on EMonsterTrait::Humanoid; synced with items.json)
	inline constexpr float StunFuseSeconds              = 1.80f;  // Fast tactical stun fuse (1.8s, bankable around corners!)
	inline constexpr float StunRadiusCm                 = 720.f;  // 7.2 m blinding flash & 180 dB concussion shockwave
	inline constexpr float StunBaseSeconds              = 3.00f;  // 眩晕目标 3.0 秒
	inline constexpr float StunHumanoidBonusSeconds     = 1.00f;  // 类人标签怪物额外 +1.0 秒（总计 4.0 秒）

	inline bool IsThrowableDefinition(const FString& Definition)
	{
		return Definition == XM108ItemId || Definition == M440ItemId || Definition == M84XItemId;
	}

	inline EThrowableKind GetThrowableKind(const FString& Definition)
	{
		if (Definition == M440ItemId) return EThrowableKind::Incendiary;
		if (Definition == M84XItemId) return EThrowableKind::Stun;
		return EThrowableKind::Frag;
	}

	inline const TCHAR* GetDisplayName(EThrowableKind Kind)
	{
		switch (Kind)
		{
		case EThrowableKind::Incendiary: return TEXT("M-440 铝热燃烧弹");
		case EThrowableKind::Stun:       return TEXT("M-84X 震撼弹");
		default:                         return TEXT("XM-108 破片手榴弹");
		}
	}

	inline float GetFuseSeconds(EThrowableKind Kind)
	{
		switch (Kind)
		{
		case EThrowableKind::Incendiary: return IncendiaryFuseSeconds;
		case EThrowableKind::Stun:       return StunFuseSeconds;
		default:                         return DefaultFuseSeconds;
		}
	}

	inline float GetBlastRadiusCm(EThrowableKind Kind)
	{
		switch (Kind)
		{
		case EThrowableKind::Incendiary: return IncendiaryRadiusCm;
		case EThrowableKind::Stun:       return StunRadiusCm;
		default:                         return DefaultBlastRadiusCm;
		}
	}

	inline float ComputeMagicCenterDamage(double SpiritWis, double AgilityDex)
	{
		const double Wis = FMath::Max(0.0, SpiritWis);
		const double Dex = FMath::Max(0.0, AgilityDex);
		return FMath::FloorToFloat(static_cast<float>(DamageBase + Wis * DamageSpiritScale + Dex * DamageAgilityScale));
	}

	inline float ComputePlayerMagicCenterDamage(float CenterMagicDamage)
	{
		return FMath::FloorToFloat(FMath::Max(1.f, CenterMagicDamage * PlayerDamageRatio));
	}

	inline float ComputeIncendiaryBurstDamage(double SpiritWis, double AgilityDex)
	{
		const double Wis = FMath::Max(0.0, SpiritWis);
		const double Dex = FMath::Max(0.0, AgilityDex);
		return FMath::FloorToFloat(static_cast<float>(IncendiaryBurstBase + Wis * IncendiaryBurstSpiritScale + Dex * IncendiaryBurstAgilityScale));
	}

	inline float ComputeIncendiaryTickDamage(double SpiritWis, double AgilityDex)
	{
		const double Wis = FMath::Max(0.0, SpiritWis);
		const double Dex = FMath::Max(0.0, AgilityDex);
		return FMath::FloorToFloat(static_cast<float>(IncendiaryTickBase + Wis * IncendiaryTickSpiritScale + Dex * IncendiaryTickAgilityScale));
	}

	inline float ComputeIncendiaryPlayerDamage(float MagicDamage)
	{
		return FMath::FloorToFloat(FMath::Max(1.f, MagicDamage * IncendiaryPlayerDamageRatio));
	}

	inline void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true)
	{
		Out.AddUnique(FSoftObjectPath(MeshXM108Body));
		Out.AddUnique(FSoftObjectPath(MeshM440Body));
		Out.AddUnique(FSoftObjectPath(MeshM84XBody));
		if (!bIncludeVisuals) return;
		const TCHAR* Paths[] = {
			ArmsMeshPath,
			AnimFragDrawPinPull, AnimFragCookIdle, AnimFragRelease, AnimFragQuickThrow, AnimFragCancel,
			AnimFragHeldDraw, AnimFragHeldIdle, AnimFragHeldWalk, AnimFragHeldSprint, AnimFragHeldHolster,
			MeshXM108Full, MeshXM108Body, MeshXM108Spoon, MeshXM108PinRing, MeshXM108PinRingFinger,
			MeshM440Full, MeshM440Body, MeshM440Spoon, MeshM440PinRing, MeshM440PinRingFinger,
			MeshM84XFull, MeshM84XBody, MeshM84XSpoon, MeshM84XPinRing, MeshM84XPinRingFinger,
			MeshShockRingDisc, MeshShockDome, MeshSmokePlume, MeshDebrisChunk, MeshM440MoltenDisc, MeshM440SparkShard,
			MatBlastFireball, MatShockwaveDome, MatGroundMistRing, MatBillowSmoke, MatDebrisChunk, MatM440MoltenPool, MatM440MoltenDecal, MatM440SparkShard, MatM84XFlashStar,
			NiagaraExplosion, NiagaraDirtBurst, NiagaraSparkBurst, NiagaraGroundFire, MatHeatShockwave, MatMeteorScorch, SoundAttenFire,
			SoundPinPull, SoundSpoonPing, SoundBounce, SoundThrowWhoosh, SoundBlastCrack, SoundBlastSubLayer,
			SoundThermiteIgnite, SoundFireZoneLoop, SoundStunDetonate, SoundTinnitusRing,
		};
		for (const TCHAR* P : Paths)
		{
			Out.AddUnique(FSoftObjectPath(P));
		}
	}
}
