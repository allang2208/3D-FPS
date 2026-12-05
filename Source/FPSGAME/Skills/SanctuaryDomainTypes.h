#pragma once
#include "CoreMinimal.h"
#include "../Weapons/StarMarrowSpell.h"
#include "SanctuaryDomainTypes.generated.h"

struct FSanctuaryDomainTuning
{
    bool bRequiresStaff = true;
    float DamageBase = 6.f, DamagePerLevel = 2.f;
    float MagicBase = .60f, MagicPerLevel = .045f;
    float ZombieMultiplier = 2.5f;
    float HealBase = 4.f, HealPerLevel = .8f;
    float HealAttrBase = .02f, HealAttrPerLevel = .004f;
    float UnitsToCM = 1.5f;
    float RadiusBase = 230.f, RadiusPerLevel = 10.f;
    float DurationBase = 8.f, DurationGrowth = 4.f;
    float TickSeconds = .5f;
    float CleanseIntervalSeconds = 2.f;
    float ManaBase = 60.f, ManaGrowth = 40.f;
    float Cooldown = 26.f, CooldownReduction = 4.f;
    int32 HitExperience = 1, KillExperience = 6, HealExperience = 1;
    int32 MultiHitExperience = 5, MultiKillExperience = 10;
};

USTRUCT()
struct FSanctuaryDomainCast
{
    GENERATED_BODY()
    UPROPERTY() bool bRequiresStaff = true;
    UPROPERTY() float TickDamage = 0.f;
    UPROPERTY() float TickHeal = 0.f;
    UPROPERTY() float ZombieMultiplier = 2.5f;
    UPROPERTY() float RadiusCM = 360.f;
    UPROPERTY() float Duration = 8.f;
    UPROPERTY() float TickSeconds = .5f;
    UPROPERTY() float CleanseIntervalSeconds = 2.f;
    UPROPERTY() float ManaCost = 60.f;
    UPROPERTY() float Cooldown = 26.f;
    UPROPERTY() float CastSpeed = 1.f;
    UPROPERTY() float CriticalChance = 0.f;
    UPROPERTY() float CriticalDamageBonus = .5f;
    UPROPERTY() float MagicPenetration = 0.f;
    UPROPERTY() float MagicDamageBonus = 0.f;
    // Staff / crafting pass-through
    UPROPERTY() int32 RenewalStacks = 0;
    UPROPERTY() float RenewalSeconds = 3.f;
    UPROPERTY() int32 HealHasteStacks = 0;
    UPROPERTY() float HealHasteSeconds = 4.f;
    UPROPERTY() int32 CastHasteStacks = 0;
    UPROPERTY() float CastHasteDuration = 0.f;
    UPROPERTY() bool bGrantChain = false;
    // Specialization parameters (skill-tree.json:specializations.sanctuaryDomain)
    UPROPERTY() float CleanseHealPercent = 0.f;
    UPROPERTY() float CleanseWardReduction = 0.f;
    UPROPERTY() float CleanseWardSeconds = 4.f;
    UPROPERTY() float EnemySlowPercent = 0.f;
    UPROPERTY() float EnemySlowSeconds = 1.2f;
    UPROPERTY() int32 PulseTickPeriod = 0;
    UPROPERTY() float PulseDamageRatio = 0.f;
    UPROPERTY() float PulseToughness = 0.f;
    UPROPERTY() float PulseMagicShredRatio = 0.f;
    UPROPERTY() float PulseMagicShredSeconds = 4.f;
    UPROPERTY() float CasterDamageReduction = 0.f;
    UPROPERTY() float RefluxCooldownRefund = 0.f;
    UPROPERTY() float RefluxManaRefund = 0.f;
    UPROPERTY() int32 RefluxMaxTriggers = 0;
    UPROPERTY() bool bRadiantCitadelCore = false;
    UPROPERTY() float OverhealShieldRatio = 0.f;
    UPROPERTY() float OverhealShieldCapMaxHpRatio = .25f;
    UPROPERTY() float OverhealShieldSeconds = 6.f;
    UPROPERTY() float AllyMoveSpeedBonus = 0.f;
    UPROPERTY() bool bBlazingSanctuaryCore = false;
    UPROPERTY() bool bAnchoredInWorld = false;
    UPROPERTY() float FinaleDamageRatio = 0.f;
    UPROPERTY() float FinaleToughness = 0.f;
    UPROPERTY() float FinaleStunSeconds = 0.f;
    FStarMarrowSpell StarMarrow;
};

USTRUCT()
struct FSanctuaryDomainState
{
    GENERATED_BODY()
    UPROPERTY() bool bActive = false;
    UPROPERTY() uint32 Serial = 0;
    UPROPERTY() uint32 CastId = 0;
    UPROPERTY() double StartedAt = -1000.;
    UPROPERTY() FVector AnchorLocation = FVector::ZeroVector;
    UPROPERTY() FSanctuaryDomainCast Cast;
};

USTRUCT()
struct FSanctuaryDomainPulseEvent
{
    GENERATED_BODY()
    UPROPERTY() uint32 Serial = 0;
    /** 1 = Cleanse breath, 2 = Judgment Pulse shockwave, 3 = Blazing Sanctuary Finale burst */
    UPROPERTY() uint8 Kind = 0;
    UPROPERTY() FVector Origin = FVector::ZeroVector;
    UPROPERTY() float RadiusCM = 360.f;
};

struct FSanctuaryDomainRewards
{
    int32 Hits = 0, Kills = 0, Heals = 0, CriticalHits = 0, CriticalKills = 0;
    TMap<TWeakObjectPtr<AActor>, int32> KillRewards;
    TSet<TWeakObjectPtr<AActor>> DistinctHitTargets, DistinctKilledTargets;
    bool bMultiHitRewarded = false, bMultiKillRewarded = false;
};

namespace SanctuaryDomainAssets
{
    // Dedicated upgraded Sanctuary Domain VFX (/Game/Skills/SanctuaryDomain/)
    inline constexpr const TCHAR* MagicCircleDecal = TEXT("/Game/Skills/SanctuaryDomain/M_Sanctuary_MagicCircleDecal.M_Sanctuary_MagicCircleDecal");
    inline constexpr const TCHAR* FloatingHalo     = TEXT("/Game/Skills/SanctuaryDomain/M_Sanctuary_FloatingHalo.M_Sanctuary_FloatingHalo");
    inline constexpr const TCHAR* LightCurtain     = TEXT("/Game/Skills/SanctuaryDomain/M_Sanctuary_LightCurtain.M_Sanctuary_LightCurtain");
    inline constexpr const TCHAR* Shockwave        = TEXT("/Game/Skills/SanctuaryDomain/M_Sanctuary_Shockwave.M_Sanctuary_Shockwave");
    inline constexpr const TCHAR* FinaleBeam       = TEXT("/Game/Skills/SanctuaryDomain/M_Sanctuary_FinaleBeam.M_Sanctuary_FinaleBeam");
    inline constexpr const TCHAR* AmbientMotes     = TEXT("/Game/Skills/SanctuaryDomain/NS_Sanctuary_AmbientMotes.NS_Sanctuary_AmbientMotes");
    inline constexpr const TCHAR* PulseBurst       = TEXT("/Game/Skills/SanctuaryDomain/NS_Sanctuary_PulseBurst.NS_Sanctuary_PulseBurst");
    // Legacy fallbacks & shared cast audio
    inline constexpr const TCHAR* PoolMaterial     = MagicCircleDecal;
    inline constexpr const TCHAR* BeamMaterial     = LightCurtain;
    inline constexpr const TCHAR* Motes            = AmbientMotes;
    inline constexpr const TCHAR* CastSound        = TEXT("/Game/Skills/HolyLight/S_HolyLightCast.S_HolyLightCast");
}
