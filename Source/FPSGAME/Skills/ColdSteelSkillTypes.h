#pragma once
#include "CoreMinimal.h"
#include "FireballTypes.h"
#include "FireTornadoTypes.h"
#include "IceSpikeTypes.h"
#include "IceWallTypes.h"
#include "BlizzardTypes.h"
#include "AbsoluteZeroTypes.h"
#include "ThunderJudgmentTypes.h"
#include "LightningTypes.h"
#include "ElectricMagicTypes.h"
#include "HolyLightTypes.h"
#include "SanctuaryDomainTypes.h"
#include "IceArmorTypes.h"
#include "LightningHasteTypes.h"
#include "FireMagicTypes.h"
#include "WhirlwindTypes.h"
#include "ChainSlashTypes.h"
#include "LeapStrikeTypes.h"
#include "ShadowStepTypes.h"
#include "ShieldSlamTypes.h"
#include "ShieldChargeTypes.h"
#include "ShieldThrowTypes.h"
#include "DashAttackTypes.h"
#include "HeartPiercingArrowTypes.h"
#include "MagicArrowRainTypes.h"
#include "ElementalArrowTypes.h"
#include "IlluminationArrowTypes.h"
#include "../Combat/WeaponDamageTypes.h"
#include "../Combat/MonsterToughnessTypes.h"
#include "../Weapons/DealerPokerTypes.h"
#include "ColdSteelSkillTypes.generated.h"

USTRUCT(BlueprintType)
struct FColdSteelSkillProgress
{
    GENERATED_BODY()
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly) int32 Level = 1;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly) int32 Experience = 0;
};

/** 快速进战：独立配重锤/枪托打击的固定档参数（skills.json: quickCombat）。 */
struct FQuickCombatTuning
{
    float DamageBase=5.f, DamagePerLevel=1.f;
    float StrengthFactorBase=1.f, StrengthFactorPerLevel=.02f;
    float KnockbackCM=50.f, RangeCM=200.f;
    float StaminaCost=15.f, StaminaReductionPerLevel=.02f;
};

/** 施放时按等级与当前力量取值的一次结算快照。 */
struct FQuickCombatCast
{
    float Damage=0.f;
    float DamageMultiplier=1.f;
    float KnockbackCM=50.f;
    float RangeCM=200.f;
    float StaminaCost=15.f;
    float ToughnessMultiplier=1.f, BleedChance=0.f;
    bool bAreaHit=false;
};

struct FColdSteelSkillDefinition
{
    FElementalArrowTuning ElementalArrow;
    FIlluminationArrowTuning IlluminationArrow;
    FName Id = TEXT("rifleMastery");
    FString Name = TEXT("步枪精通");
    FString Description = TEXT("精通步枪的精准射击，每颗子弹都命中要害。");
    FString Icon = TEXT("Skills/rifle_mastery_cold_steel.png");
    FString UpgradeSound = TEXT("Skills/player_upgrade.wav");
    int32 MaxLevel = 20, ExperiencePerLevel = 100, KillExperience = 10, CriticalExperience = 5;
    float DamagePercentPerLevel = .01f, FlatDamagePerLevel = 1.f, WeakpointPerLevel = .01f;
    int32 WisdomPerLevel = 1;
    int32 StrengthPerLevel=0,ConstitutionPerLevel=0,HitExperience=0,MultiHitExperience=0;
    float CooldownReductionPerLevel=0;
    float CriticalChancePerLevel=0.f;
    float DodgeDistanceCMPerLevel = 10.f, DodgeCostReductionPerLevel = .015f;
    int32 UseExperience = 1, MeleeDodgeExperience = 5, RangedDodgeExperience = 10;
    int32 DexterityPerLevel = 1, ReloadExperience = 5;
    int32 MeleeHitExperience=0,MeleeKillExperience=0;
    int32 PerfectBowHitExperience=0,PerfectBowKillExperience=0;
    float ReloadSpeedPerLevel = .01f;
    float BowDrawSpeedPerLevel = 0.f;
    float MoveSpeedPerLevel = .01f;
    /**
     * 持械移速倍率（技能满级前的固定档）。机枪精通把它压到 1 以下作为持械减速；
     * 0 表示"本技能不改移速"，这样未配置的武器专精不会误带一个 0 倍移速。
     */
    float MovementMultiplier = 0.f;
    float CriticalDamageBase = .50f, CriticalDamagePerLevel = .05f;
    int32 LuckPerLevel = 1, CriticalHitExperience = 1, CriticalKillExperience = 10;
    float HeavyMultiplierBase=2.5f,HeavyMultiplierPerLevel=.1f,HeavyChargeBase=2.f,HeavyChargeReductionPerLevel=.05f;
    float HeavyChargeStaminaPerSecond=2.f;
    float UppercutStaminaCost=25.f,UppercutCooldownSeconds=8.f;
    FChainSlashTuning ChainSlash;
    FLeapStrikeTuning LeapStrike;
    FShadowStepTuning ShadowStep;
    FShieldSlamTuning ShieldSlam;
    FShieldChargeTuning ShieldCharge;
    FShieldThrowTuning ShieldThrow;
    float UppercutRangeMultiplier=1.25f,UppercutReachGrowthPerLevel=.01f;
    int32 HeavyHit2Experience=5,HeavyKill2Experience=12,HeavyHit5Experience=25,HeavyKill5Experience=60;
    FFireballTuning Fireball;
    FFireTornadoTuning FireTornado;
    FIceSpikeTuning IceSpike;
    FLightningTuning Lightning;
    FElectricMagicTuning ElectricMagic;
    FHolyLightTuning HolyLight;
    FSanctuaryDomainTuning SanctuaryDomain;
    FIceArmorTuning IceArmor;
    FLightningHasteTuning LightningHaste;
    FQuickCombatTuning QuickCombat;
    FWhirlwindTuning Whirlwind;
    FDashAttackTuning DashAttack;
    FFireMagicTuning FireMagic;
    FIceWallTuning IceWall;
    FBlizzardTuning Blizzard;
    FAbsoluteZeroTuning AbsoluteZero;
    FThunderJudgmentTuning ThunderJudgment;
    FHeartPiercingArrowTuning HeartPiercingArrow;
    FMagicArrowRainTuning MagicArrowRain;
};

struct FColdSteelSkillEffect
{
    float DamagePercent = 0, FlatDamage = 0, WeakpointPercent = 0;
    int32 Wisdom = 0;
    int32 Strength=0,Constitution=0;
    float HeavyMultiplier=0,HeavyChargeSeconds=0;
    float UppercutReachMultiplier=1.f;
    float CooldownReduction=0;
    float CriticalChance=0.f;
    float DodgeDistanceCM = 0, DodgeCostReduction = 0;
    int32 Dexterity = 0;
    float ReloadSpeed = 0;
    float BowDrawSpeed = 0;
    float MoveSpeed = 0;
    /** 持械移速固定档：1 = 不影响；机枪精通用它承载持械减速。 */
    float MovementMultiplier = 1.f;
    float CriticalDamageBonus = 0;
    int32 Luck = 0;
};

// Captured at fire time; weapon swaps and later skill upgrades cannot alter a flying round.
class UFPSBallisticsComponent;
class UFPSWeaponFXComponent;
struct FColdSteelSkillShot
{
    FName MasteryId;
    uint32 MasteryAttackSerial=0;
    uint32 GenericMeleeSerial=0;
    uint64 ForgedGuardAttackKey=0; // Server-accepted action shared by all contacts. Local swings use their snapshot serial.
    bool bEagleTalonStrike=false; // Captured only at an accepted attack start on authority.
    // Authored damage phase; only phase zero can consume a prepared first-strike bonus.
    uint8 MeleeDamagePhase=0;
    /** 命中时用于查询目录开关（枪械默认不造成硬直）。 */
    FString ItemDefinition;
    // Frozen at launch, including the hand's distinct same-model instance.
    FString ItemInstance;
    uint32 FireSequence=0;
    int32 FiredRounds=1;
    /** 命中形式：决定该次命中按哪条韧性抗性折算削韧。 */
    EMonsterAttackForm AttackForm = EMonsterAttackForm::Impact;
    /**
     * 手持枪械发动的近战打击（快速进战的握把底/枪托砸击）。这类动作按近战结算：
     * 不受「枪械默认不硬直」闸门约束，照常累积削韧；不影响 bMelee 的修炼口径。
     */
    bool bMeleeStrike = false;
    int32 ExtraMasteryExperience=0;
    float ArmorPenetration=0;
    float ToughnessDamageMultiplier=1;
    float MagicPenetration=0;
    bool bAuroraBeam=false;
    FWeaponDamageParts DamagePanel;
    // A combined one-handed dash keeps each blade's physical contribution and
    // penetration. Captured at launch; reconstructed by the authority, never sent by the client.
    FWeaponDamageParts PairedDashMainPhysical,PairedDashOffPhysical;
    float PairedDashOffPenetration=0.f;
    // Captured from the attacking rune sword; authority reconstructs these.
    float TimeSandEchoRatio=0.f,TimeSandEchoDelay=0.f,TimeSandCooldownReward=0.f;
    float HitHealthReturnRatio=0.f,HitManaReturnRatio=0.f;
    // Captured from this Highland sword's material, reconstructed by authority.
    bool bBlackthornCriticalWeakness=false;
    bool bWhitehartCriticalVulnerability=false;
    bool bGhostScytheContact=false;
    bool bAstralEclipseRune=false;
    bool bPairedDashOffAstralEclipse=false;
    bool bEmberWedge=false,bRavenWhistle=false;
    bool bPairedDashOffGhostScythe=false;
    bool bExecutionerBlade=false,bRingChainPommel=false,bFishtailPommel=false;
    float CriticalChance = 0;
    /** 开火时预掷的暴击样本 [0,1)：同一次射击的多弹丸/穿透目标共用一次判定，
     *  面板暴击率即这一发的真实概率。负数 = 未预掷（近战/快捷进战按接触点各掷）。 */
    float CriticalRoll = -1.f;
    bool bRifle = false;
    bool bPistol = false;
    bool bMelee = false;
    /** Frozen by the authoritative arrow launch, never inferred again at impact. */
    bool bPerfectBowRelease = false;
    bool bHeartPiercingArrow = false;
    int32 BowTargetPenetration = 0;
    /** Installed sniper suppressor: reuse the bow's post-damage alarm deferral. */
    bool bSilentLethalShot = false;
    // Source item and ammo effects travel with the round. Network clients never set these on authority.
    bool bVenomBite=false;
    bool bVectorCalibration=false;
    bool bRoseLine = false;
    int32 RoseLinePoisonStacks = 0;
    bool bRedRidgeFireballOnKill = false;
    bool bA762EMRailLightning = false;
    bool bA762AmethystEnergy = false;
    bool bQBZ191Argent = false;
    uint8 ArgentStacks = 0; // frozen at launch, never supplied by the hit report
    bool bM4EnergyAccelerator = false;
    bool bM4EnergySemiAuto = false;
    bool bHK416HeavyPierce = false;
    // Captured at launch on this side of the network. Never supplied by a hit report.
    uint8 QBZ191Heat = 0;
    bool bQBZ191Overlimit = false;
    uint8 AKMFireLanceTier = 0;
    bool bAKMFireLanceCrit = false;
    bool bM16DawnVerdict = false;
    float FirearmCriticalStunSeconds = 0.f;
    /** Frozen full-damage effective range (cm) captured at launch for range-gated bonuses. */
    float EffectiveRangeCM = 0.f;
    float WeakpointPercent = 0;
    float CriticalDamageBonus = 0;
    /** Guaranteed ammo effects captured on release, independent of later selection. */
    int32 AmmoPoisonStacks = 0, AmmoBleedStacks = 0;
    /** Direct melee contacts only; rebuilt from the attacker's item on the server. */
    int32 MeleeHitBleedStacks = 0;
    /** Fired firearm enchantment snapshot. Melee, arrows and spells leave radius zero. */
    float ShatterRadiusCM=0.f, ShatterDamageScale=1.f, BulletSpeedCM=0.f;
    /** Secondary bullets inherit resolved pre-defense damage, never roll crit or bounce again. */
    bool bRicochet=false, bInheritedCritical=false;
    /** 联机命中上报的攻击语义上下文（本地结构体，ForwardHit 透传进 Report）：
     *  弓=拉弦比 0-1；其余武器族留 0。客户端只报"怎么打的"，不报"打了多少"。 */
    float DamageContext = 0.f;
    /** 联机上报：低4位=连段；0x10=重击，0x14=上挑，0x18=瞬步掠影一段，0x19=瞬步掠影二段，0x20=旋风，0x40=裂斩波，0x80=快速近战。 */
    uint8 AttackMeta = 0;
    uint32 KukriAttackSerial = 0;
    uint32 ShadowStepSerial = 0;
    bool bShadowStepFollowup = false;
    /** Normal combo stage 3; the server derives this from the installed blade. */
    bool bRisingDragonFinisher=false;
    float QuickCombatTigerRoarToughnessBonus=0.f, QuickCombatTigerRoarSeconds=0.f;
    float QuickCombatPhysicalVulnerabilityBonus=0.f, QuickCombatPhysicalVulnerabilitySeconds=0.f;
    bool bQuickCombatBreakingSeal=false;
    TWeakObjectPtr<UFPSBallisticsComponent> BulletSource;
    TWeakObjectPtr<UFPSWeaponFXComponent> BulletFX;
    /** Only the actual melee item's prefix can start an enchantment discharge. */
    float ElectrifiedRadiusCM=0.f;
    int32 ElectrifiedMinLevel=0;
    /** 狂暴仅捕获实际近战物品；当前持有实例仍须与本次攻击来源一致。 */
    FString BerserkSourceInstance;
    float BerserkSpeedPerStack=0.f,BerserkDecaySeconds=0.f;
    int32 BerserkMaxStacks=0;
    /** 大盲注：捕获实际手枪词缀；赌注只由这类命中增加、加成与消耗。 */
    float WagerCriticalBonusPerStack=0.f,WagerSeconds=0.f;
    int32 WagerMaxStacks=0;
    /** 冷静的：实际附魔枪械的攻击快照；直接暴击才增加沉着冷静。 */
    float ComposureStabilityPerStack=0.f,ComposureRecoilReductionPerStack=0.f,ComposureSeconds=0.f;
    int32 ComposureMaxStacks=0;
    /** 庄家只捕获实际左轮射出的主子弹；快速近战和次生弹不抽牌。 */
    FString DealerSourceInstance;
    DealerPoker::FShot Dealer;
    // Direct blade action identity; shared by every target hit by the same swing.
    // Server-local payment identity carried by this swing and its child waves.
    uint64 GalePaymentKey=0;
    uint32 GuardAttackSerial=0;
    FString GuardSourceInstance;
    FString ZhenmoSourceInstance;
    float QuickCombatRuneVulnerability=0, QuickCombatRuneVulnerabilitySeconds=0;
    /** Warhammer direct hits and its committed slam wave share this rune snapshot. */
    float BluntRuneVulnerability=0, BluntRuneVulnerabilitySeconds=0;
    /** Actual attacking hammer's rune/status snapshot, including thrown/recall hits. */
    FLightningCast HammerLightning;
    int32 HammerNativeStacks=0;
    bool bHammerRuneContact=false;
    /** Electric share of this weapon receipt, excluding ordinary physical hits. */
    float HammerElectricDamage=0.f;
    /** Committed charged-heavy continuation; zero for normals, sprint and secondary waves. */
    FVector ZhenTingForward=FVector::ZeroVector;
    /** Actual charged-heavy grip snapshot, preserved by delayed JiLei continuations. */
    bool bHammerStaticField=false;
    /** Coil's independent lightning-skill snapshot, not the heavy slam damage. */
    bool bHammerCoil=false;
    FLightningCast HammerCoilLightning;
    /** Azure Dragon: direct sword contact only; a second point-damage transaction. */
    float AzureDragonPhysicalMultiplier=1.f,AzureDragonMagicDamage=0.f;
    // Reconstructed from the equipped rune and the server's charged-release receipt.
    float OathPhysicalMultiplier=1.f;
    double HeavyReleaseTime=0.;
};

enum class EColdSteelNoticeTone : uint8
{
    Info = 0,
    Success,
    Warning,
    Danger,
};

struct FColdSteelProgressNotice
{
    FString Title, Detail, Icon;
    float Duration = 2.8f;
    // game-dev top notice tones (2026-11-15 / 2026-11-27):
    // upgrades/unlocks use the gold 28px level-up format with fanfare;
    // milestone/delivery banners share the FIFO slot with semantic tone & optional icon, no level-up flash/horn.
    bool bUpgrade = false;
    bool bPlayAudio = true;
    EColdSteelNoticeTone Tone = EColdSteelNoticeTone::Info;
};
