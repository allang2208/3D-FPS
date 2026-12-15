#pragma once

#include "CoreMinimal.h"
#include "M16WeaponAssets.h"

class UGunsmithSystem;
class USkeletalMesh;
class USkeletalMeshComponent;
struct FColdSteelItem;

namespace M16DawnVerdict
{
    inline constexpr const TCHAR* Weapon = M16WeaponAssets::Definition;
    inline constexpr const TCHAR* Slot = TEXT("body");
    inline constexpr const TCHAR* Id = TEXT("m16a2_dawn_verdict_system");
    inline constexpr const TCHAR* FactoryMeshPath = M16WeaponAssets::MeshPath;
    inline constexpr const TCHAR* MeshPath = TEXT("/Game/Weapons/M16A2/DawnVerdict_20261214/SK_M16_DawnVerdict_Manny.SK_M16_DawnVerdict_Manny");

    // ── 「圣律共鸣」与「圣辉净化波」核心玩法参数 ──
    inline constexpr int32 MaxCadenceStacks = 5;
    inline constexpr int32 RequiredBurstHits = 3;
    inline constexpr float StackDecaySeconds = 5.0f;
    inline constexpr float CritDamageBonusPerStack = 0.05f;
    inline constexpr float BurstDelayReductionPerStack = 0.10f;
    inline constexpr float WaveRadiusCM = 350.0f;
    inline constexpr float WaveHealRatio = 0.25f;
    inline constexpr float WaveCooldownSeconds = 10.0f;

    // 圣辉净化波魔法伤害公式（智力为主、精神为辅，2:1 属性权重 + 魔攻，随武器强化每级 +8%，自带 15% 魔穿）
    inline constexpr double WaveBaseFlatDamage = 75.0;
    inline constexpr double WaveMatkScale = 1.15;
    inline constexpr double WaveIntScale = 4.20;
    inline constexpr double WaveWisScale = 2.10;
    inline constexpr double WaveEnhanceScalePerLevel = 0.08;
    inline constexpr double WaveInnateMagicPen = 0.15;

    // 状态栏图标类型（注册在 Content/ColdSteelData/status_effects.json）
    inline constexpr const TCHAR* StatusSacredCadence = TEXT("sacredCadence");
    inline constexpr const TCHAR* StatusSacredCadenceCooldown = TEXT("sacredCadenceCooldown");

    // AAA 3.5 m 「圣辉净化波」专属 VFX 与音频资产路径（位于 AlwaysCook 目录内）
    inline constexpr const TCHAR* WaveDomeMeshPath      = TEXT("/Game/Weapons/M16A2/DawnVerdict_20261214/VFX/Meshes/SM_M16Dawn_WaveDome.SM_M16Dawn_WaveDome");
    inline constexpr const TCHAR* WaveSigilMeshPath     = TEXT("/Game/Weapons/M16A2/DawnVerdict_20261214/VFX/Meshes/SM_M16Dawn_WaveSigil.SM_M16Dawn_WaveSigil");
    inline constexpr const TCHAR* WaveShockRingMeshPath = TEXT("/Game/Weapons/M16A2/DawnVerdict_20261214/VFX/Meshes/SM_M16Dawn_WaveShockRing.SM_M16Dawn_WaveShockRing");
    inline constexpr const TCHAR* WaveCurtainMeshPath   = TEXT("/Game/Weapons/M16A2/DawnVerdict_20261214/VFX/Meshes/SM_M16Dawn_WaveCurtain.SM_M16Dawn_WaveCurtain");
    inline constexpr const TCHAR* WaveCoreMeshPath      = TEXT("/Game/Weapons/M16A2/DawnVerdict_20261214/VFX/Meshes/SM_M16Dawn_WaveCore.SM_M16Dawn_WaveCore");
    inline constexpr const TCHAR* HealHaloMeshPath      = TEXT("/Game/Weapons/M16A2/DawnVerdict_20261214/VFX/Meshes/SM_M16Dawn_HealHalo.SM_M16Dawn_HealHalo");
    inline constexpr const TCHAR* VentRadianceMeshPath  = TEXT("/Game/Weapons/M16A2/DawnVerdict_20261214/VFX/Meshes/SM_M16Dawn_VentRadiance.SM_M16Dawn_VentRadiance");

    inline constexpr const TCHAR* WaveDomeMatPath      = TEXT("/Game/Weapons/M16A2/DawnVerdict_20261214/VFX/Materials/M_M16Dawn_WaveDome.M_M16Dawn_WaveDome");
    inline constexpr const TCHAR* WaveSigilMatPath     = TEXT("/Game/Weapons/M16A2/DawnVerdict_20261214/VFX/Materials/M_M16Dawn_WaveSigil.M_M16Dawn_WaveSigil");
    inline constexpr const TCHAR* WaveShockRingMatPath = TEXT("/Game/Weapons/M16A2/DawnVerdict_20261214/VFX/Materials/M_M16Dawn_WaveShockRing.M_M16Dawn_WaveShockRing");
    inline constexpr const TCHAR* WaveCurtainMatPath   = TEXT("/Game/Weapons/M16A2/DawnVerdict_20261214/VFX/Materials/M_M16Dawn_WaveCurtain.M_M16Dawn_WaveCurtain");
    inline constexpr const TCHAR* WaveCoreMatPath      = TEXT("/Game/Weapons/M16A2/DawnVerdict_20261214/VFX/Materials/M_M16Dawn_WaveCore.M_M16Dawn_WaveCore");
    inline constexpr const TCHAR* HealHaloMatPath      = TEXT("/Game/Weapons/M16A2/DawnVerdict_20261214/VFX/Materials/M_M16Dawn_HealHalo.M_M16Dawn_HealHalo");
    inline constexpr const TCHAR* VentRadianceMatPath  = TEXT("/Game/Weapons/M16A2/DawnVerdict_20261214/VFX/Materials/M_M16Dawn_VentRadiance.M_M16Dawn_VentRadiance");

    inline constexpr const TCHAR* WavePulseNiagaraPath = TEXT("/Game/Skills/SanctuaryDomain/NS_Sanctuary_PulseBurst.NS_Sanctuary_PulseBurst");
    inline constexpr const TCHAR* WaveMotesNiagaraPath = TEXT("/Game/Skills/HolyLight/NS_HolyLightMotes.NS_HolyLightMotes");

    inline constexpr const TCHAR* WaveSound2DPath     = TEXT("/Game/Weapons/M16A2/DawnVerdict_20261214/Audio/SW_M16Dawn_PurificationWave.SW_M16Dawn_PurificationWave");
    inline constexpr const TCHAR* WaveSound3DPath     = TEXT("/Game/Weapons/M16A2/DawnVerdict_20261214/Audio/SW_M16Dawn_PurificationWave_3D.SW_M16Dawn_PurificationWave_3D");
    inline constexpr const TCHAR* ReadyChimeSoundPath = TEXT("/Game/Weapons/M16A2/DawnVerdict_20261214/Audio/SW_M16Dawn_ReadyChime.SW_M16Dawn_ReadyChime");
    inline constexpr const TCHAR* AllyHealSound2DPath = TEXT("/Game/Weapons/M16A2/DawnVerdict_20261214/Audio/SW_M16Dawn_AllyHeal.SW_M16Dawn_AllyHeal");
    inline constexpr const TCHAR* AllyHealSound3DPath = TEXT("/Game/Weapons/M16A2/DawnVerdict_20261214/Audio/SW_M16Dawn_AllyHeal_3D.SW_M16Dawn_AllyHeal_3D");
    inline constexpr const TCHAR* WaveAttenuationPath = TEXT("/Game/Weapons/M16A2/DawnVerdict_20261214/Audio/ATT_M16Dawn_Wave_3D.ATT_M16Dawn_Wave_3D");

    bool MatchesMesh(const USkeletalMesh* Mesh);
    bool Matches(const USkeletalMeshComponent* Host);
    bool InstalledOn(const USkeletalMeshComponent* Host);
    bool IsInstalledParts(const FString& Definition, const TMap<FString, FString>& Parts);
    bool InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith);
    const TCHAR* ResolveBodyMeshPath(const FString& Body);

    /** Swap M16A2 between Factory and Dawn Verdict skeletal mesh while preserving ONLY 1P arm
     *  overrides and per-LOD hidden attachment sections by MaterialSlotName (zero weapon MID leakage). */
    void Apply(USkeletalMeshComponent* Host, const FString& Body);
}
