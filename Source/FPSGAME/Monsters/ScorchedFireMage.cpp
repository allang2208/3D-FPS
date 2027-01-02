#include "ScorchedFireMage.h"

#include "BlueCrystalResearcherAttacks.h"
#include "MagicCrystalConstructAttacks.h"
#include "MonsterAIController.h"
#include "MonsterCombatComponent.h"
#include "MonsterCoreStats.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "MonsterToughnessProfiles.h"
#include "PavelCrystalNovaFX.h"
#include "PavelOutfit.h"
#include "UnknownHumanoidAnimInstance.h"
#include "UnknownSpellCombat.h"
#include "../Characters/FPSBodyStaffGrip.h"
#include "../Characters/FPSModularOutfitComponent.h"
#include "../Movement/EntityBodyContact.h"
#include "../Characters/FPSPlayerBodyGrip.h"
#include "../Combat/ArcaneGlassShieldComponent.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Movement/FPSCharacterMovementComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/FPSFireMagicComponent.h"
#include "../Skills/FPSFireTornadoComponent.h"
#include "../Skills/FPSFireballComponent.h"
#include "../Skills/MagicOcclusion.h"
#include "../UI/ColdSteelEnhancementSystem.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Weapons/Staff/StaffAssembly.h"
#include "../Weapons/Staff/StaffCatalog.h"
#include "../Weapons/Staff/StaffGripPose.h"
#include "../Weapons/Staff/StaffVisualFX.h"

#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/DamageEvents.h"
#include "Engine/GameInstance.h"
#include "Engine/OverlapResult.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Net/UnrealNetwork.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "Serialization/JsonSerializer.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace ScorchedFireMageAssets
{
constexpr TCHAR BodyMeshPath[] =
	TEXT("/Game/Characters/ModularOutfit20260924/JasonPlayer20261003/EquipmentFit20261003/SK_Jason_Base.SK_Jason_Base");
constexpr TCHAR CustomHeadMeshPath[] =
	TEXT("/Game/Monsters/ScorchedFireMage/Meshes/SK_ScorchedFireMage_Head.SK_ScorchedFireMage_Head");
constexpr TCHAR StaffGripRigPath[] =
	TEXT("/Game/Characters/ModularOutfit20260924/BarePalmV7/M4/SK_M4_BareArmsV7.SK_M4_BareArmsV7");

// Dedicated 60fps Biomechanical & Colab-Retargeted Animations authored on SKM_Jason_body_Skeleton
constexpr TCHAR CastGatherAnimPath[] =
	TEXT("/Game/Monsters/ScorchedFireMage/Animations/A_Pavel_CastGather.A_Pavel_CastGather");
constexpr TCHAR CastReleaseAnimPath[] =
	TEXT("/Game/Monsters/ScorchedFireMage/Animations/A_Pavel_CastRelease.A_Pavel_CastRelease");
constexpr TCHAR NovaSlamAnimPath[] =
	TEXT("/Game/Monsters/ScorchedFireMage/Animations/A_Pavel_NovaSlam_A2.A_Pavel_NovaSlam_A2");
constexpr TCHAR LeftPunchAnimPath[] =
	TEXT("/Game/Monsters/ScorchedFireMage/Animations/A_Pavel_LeftPunch.A_Pavel_LeftPunch");
constexpr TCHAR LeftPunchChargeAnimPath[] =
	TEXT("/Game/Monsters/ScorchedFireMage/Animations/A_Pavel_LeftPunch_Charge.A_Pavel_LeftPunch_Charge");

// Converging Blue Energy Lines VFX (0.55s Left Punch windup)
constexpr TCHAR EnergyLineMeshPath[] =
	TEXT("/Game/Monsters/ScorchedFireMage/Meshes/SM_Pavel_EnergyLine.SM_Pavel_EnergyLine");
constexpr TCHAR EnergyLineMatPath[] =
	TEXT("/Game/Monsters/ScorchedFireMage/Materials/M_Pavel_LeftPunchLine.M_Pavel_LeftPunchLine");
constexpr TCHAR PassiveShieldMatPath[] =
	TEXT("/Game/Monsters/ScorchedFireMage/Materials/MI_ScorchedFireMage_PassiveShield.MI_ScorchedFireMage_PassiveShield");
constexpr TCHAR ShieldShardMeshPath[] =
	TEXT("/Game/Skills/IceSpike/SM_IceShard.SM_IceShard");
constexpr TCHAR ShieldShardMatPath[] =
	TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Materials/M_BlueCrystalKnight_Crystal.M_BlueCrystalKnight_Crystal");

// Audio (reusing permanent-Cook Crystal Knight / Researcher / Severed Hand SFX)
constexpr TCHAR ShieldBreakSoundPath[] =
	TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_ResonancePulse.S_CrystalResearcher_ResonancePulse");
constexpr TCHAR CrystalCastSoundPath[] =
	TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Audio/S_Anna_CrystalVolleyCast.S_Anna_CrystalVolleyCast");
constexpr TCHAR CrystalSpellAttenPath[] =
	TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Audio/ATT_Anna_CrystalSpell_3D.ATT_Anna_CrystalSpell_3D");
constexpr TCHAR LeftPunchSwingSoundPath[] =
	TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Audio/S_Anna_SeveredHandPunch.S_Anna_SeveredHandPunch");
constexpr TCHAR LeftPunchAttenuationPath[] =
	TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Audio/ATT_Anna_HandPunch_3D.ATT_Anna_HandPunch_3D");
constexpr TCHAR LeftPunchImpactSoundPath[] =
	TEXT("/Game/Skills/IceSpike/S_IceImpact.S_IceImpact");
constexpr float LeftPunchSwingPeakSeconds = 0.174f;

constexpr TCHAR StaffWeaponId[] = TEXT("ue_apprentice_staff");
constexpr int32 OutfitSlots[4] = { 3, 7, 13, 15 };
constexpr const TCHAR* OutfitDefs[4] = {
	TEXT("ue_observatory_scholar_gloves"),
	TEXT("ue_observatory_scholar_robe"),
	TEXT("ue_observatory_scholar_boots"),
	TEXT("ue_observatory_scholar_pants")
};

constexpr int32 ConvergingLineCount = 76;
constexpr int32 OuterRushLineCount = 52;
constexpr int32 InnerSwirlLineCount = 18;
constexpr int32 FocalCoreWispCount = 6;

/** Exact 5-slot Pyromancer Apprentice Staff gunsmith build:
 *  杖头: 熔岩晶核 (magma_core) · 杖冠: 热浪 (heat_crown) · 杖身: 暴击符文 (crit_rune)
 *  尾坠: 烈焰吊坠 (flame_pendant) · 导魔: 链式 (chain_mana)
 */
const ColdSteelStaff::FParts& FireStaffModParts()
{
	static const ColdSteelStaff::FParts Parts = {
		{ TEXT("head_crystal"), TEXT("magma_core") },
		{ TEXT("crown"),        TEXT("heat_crown") },
		{ TEXT("shaft_rune"),   TEXT("crit_rune") },
		{ TEXT("tail_charm"),   TEXT("flame_pendant") },
		{ TEXT("mana_line"),    TEXT("chain_mana") }
	};
	return Parts;
}

FColdSteelItem BuildModifiedFireStaff(const FColdSteelItem& BaseItem)
{
	return ColdSteelStaff::Resolve(BaseItem, &FireStaffModParts());
}

struct FClipBinding
{
	const TCHAR* ClipKey;
	const TCHAR* JsonKey;
};

static const FClipBinding RequiredClips[] = {
	{ TEXT("Idle"),             TEXT("Unarmed.Idle") },
	{ TEXT("Walk"),             TEXT("Unarmed.Walk.Fwd") },
	{ TEXT("Run"),              TEXT("Unarmed.Jog.Fwd") },
	{ TEXT("Walk.Fwd"),         TEXT("Unarmed.Walk.Fwd") },
	{ TEXT("Walk.Fwd_Right"),   TEXT("Unarmed.Walk.Fwd_Right") },
	{ TEXT("Walk.Right"),       TEXT("Unarmed.Walk.Right") },
	{ TEXT("Walk.Bwd_Right"),   TEXT("Unarmed.Walk.Bwd_Right") },
	{ TEXT("Walk.Bwd"),         TEXT("Unarmed.Walk.Bwd") },
	{ TEXT("Walk.Bwd_Left"),    TEXT("Unarmed.Walk.Bwd_Left") },
	{ TEXT("Walk.Left"),        TEXT("Unarmed.Walk.Left") },
	{ TEXT("Walk.Fwd_Left"),    TEXT("Unarmed.Walk.Fwd_Left") },
	{ TEXT("Run.Fwd"),          TEXT("Unarmed.Jog.Fwd") },
	{ TEXT("Run.Fwd_Right"),    TEXT("Unarmed.Jog.Fwd_Right") },
	{ TEXT("Run.Right"),        TEXT("Unarmed.Jog.Right") },
	{ TEXT("Run.Bwd_Right"),    TEXT("Unarmed.Jog.Bwd_Right") },
	{ TEXT("Run.Bwd"),          TEXT("Unarmed.Jog.Bwd") },
	{ TEXT("Run.Bwd_Left"),     TEXT("Unarmed.Jog.Bwd_Left") },
	{ TEXT("Run.Left"),         TEXT("Unarmed.Jog.Left") },
	{ TEXT("Run.Fwd_Left"),     TEXT("Unarmed.Jog.Fwd_Left") },
	{ TEXT("StaffCarry"),       TEXT("Staff.NativeArm.Carry") },
	{ TEXT("StaffStrike"),      TEXT("Staff.FullBody.Strike") },
	{ TEXT("Stagger"),          TEXT("Melee.FullBody.GuardHit") },
	{ TEXT("StunLoop"),         TEXT("Reaction.Stun.Loop") },
	{ TEXT("Dead"),             TEXT("Dead") }
};

const TSharedPtr<FJsonObject>& PlayerBodyRecipe()
{
	static const TSharedPtr<FJsonObject> Recipe = []
	{
		FString Text;
		TSharedPtr<FJsonObject> Root;
		if (FFileHelper::LoadFileToString(Text, *(FPaths::ProjectContentDir() / TEXT("ColdSteelData/player_body.json"))))
		{
			FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root);
		}
		return Root;
	}();
	return Recipe;
}

void ResolveClipMap(TMap<FName, FString>& OutClips, TArray<FSoftObjectPath>& OutPaths)
{
	const TSharedPtr<FJsonObject>& Root = PlayerBodyRecipe();
	if (Root)
	{
		const TSharedPtr<FJsonObject>* ClipsObj = nullptr;
		if (Root->TryGetObjectField(TEXT("clips"), ClipsObj) && ClipsObj && (*ClipsObj).IsValid())
		{
			for (const FClipBinding& B : RequiredClips)
			{
				FString Path;
				if ((*ClipsObj)->TryGetStringField(B.JsonKey, Path) && !Path.IsEmpty())
				{
					OutClips.Add(FName(B.ClipKey), Path);
					OutPaths.AddUnique(FSoftObjectPath(Path));
				}
			}
		}
	}

	// Authoritative biomechanical & Colab-retargeted 60fps animations for Pavel (replaces stiff KayKit donor clips!)
	OutClips.Add(TEXT("Gather"), CastGatherAnimPath);
	OutPaths.AddUnique(FSoftObjectPath(CastGatherAnimPath));
	OutClips.Add(TEXT("Release"), CastReleaseAnimPath);
	OutPaths.AddUnique(FSoftObjectPath(CastReleaseAnimPath));
	OutClips.Add(TEXT("PavelNovaSlam"), NovaSlamAnimPath);
	OutPaths.AddUnique(FSoftObjectPath(NovaSlamAnimPath));
	OutClips.Add(TEXT("LeftPunch"), LeftPunchAnimPath);
	OutPaths.AddUnique(FSoftObjectPath(LeftPunchAnimPath));
	OutClips.Add(TEXT("LeftPunchCharge"), LeftPunchChargeAnimPath);
	OutPaths.AddUnique(FSoftObjectPath(LeftPunchChargeAnimPath));
}
} // namespace ScorchedFireMageAssets

AScorchedFireMage::AScorchedFireMage(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer.SetDefaultSubobjectClass<UPavelCapsuleComponent>(ACharacter::CapsuleComponentName))
{
	Tags.AddUnique(TEXT("Boss"));
	Tags.AddUnique(TEXT("ScorchedFireMage"));

	// +25% Boss stature matching BlueCrystalKnight (~226 cm tall; H=204 cm fits HandBrain NavMesh & dungeon doors!)
	GetCapsuleComponent()->InitCapsuleSize(44.f, 102.f);
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
	BaseEyeHeight = 82.f;

	if (USkeletalMeshComponent* Body = GetMesh())
	{
		Body->SetRelativeLocationAndRotation(FVector(0.f, 0.f, -102.f), FRotator(0.f, -90.f, 0.f));
		Body->SetRelativeScale3D(FVector(ModelScale));
		Body->SetBoundsScale(1.6f);
	}

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->GetNavAgentPropertiesRef().AgentRadius = 48.f;
		Move->GetNavAgentPropertiesRef().AgentHeight = 204.f;
		Move->GetNavAgentPropertiesRef().AgentStepHeight = 40.f;
		Move->MaxStepHeight = 40.f;
		Move->RotationRate = FRotator(0.f, 480.f, 0.f);
	}

	// Pre-create all 3 replicated Fire Magic components so authority & clients stay synced from frame 0
	Fireball = CreateDefaultSubobject<UFPSFireballComponent>(TEXT("ScorchedFireball"));
	FireMagicComp = CreateDefaultSubobject<UFPSFireMagicComponent>(TEXT("ScorchedFireMagic"));
	FireMagicComp->SetIsReplicated(true);
	FireTornadoComp = CreateDefaultSubobject<UFPSFireTornadoComponent>(TEXT("ScorchedFireTornado"));
	FireTornadoComp->SetIsReplicated(true);

	PassiveShieldFX = CreateDefaultSubobject<UArcaneGlassShieldComponent>(TEXT("PassiveShieldFX"));
	{
		FArcaneGlassShieldConfig ShieldCfg;
		// Sized for Pavel's 1.25x Jason male silhouette (~226 cm tall, capsule R=44 / HH=102 cm).
		ShieldCfg.EllipsoidAxesCM = FVector(98.f, 98.f, 128.f);
		ShieldCfg.RelativeOffsetCM = FVector(0.f, 0.f, 12.f);
		ShieldCfg.ShieldMaterialPath = FSoftObjectPath(ScorchedFireMageAssets::PassiveShieldMatPath);
		ShieldCfg.ShardMeshPath = FSoftObjectPath(ScorchedFireMageAssets::ShieldShardMeshPath);
		ShieldCfg.ShardMaterialPath = FSoftObjectPath(ScorchedFireMageAssets::ShieldShardMatPath);
		ShieldCfg.ImpactSoundPath = FSoftObjectPath(ScorchedFireMageAssets::LeftPunchImpactSoundPath);
		ShieldCfg.CullDistanceCM = 4800.f;
		ShieldCfg.TranslucentSortPriority = 2;
		PassiveShieldFX->Configure(ShieldCfg);
	}
}

void AScorchedFireMage::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AScorchedFireMage, CurrentShield);
	DOREPLIFETIME(AScorchedFireMage, NovaBurst);
	DOREPLIFETIME(AScorchedFireMage, bNovaProtected);
}

void AScorchedFireMage::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	Out.AddUnique(FSoftObjectPath(ScorchedFireMageAssets::BodyMeshPath));
	TMap<FName, FString> DummyClips;
	ScorchedFireMageAssets::ResolveClipMap(DummyClips, Out);
	AConstructGlacialDomainAttack::GatherAssetPaths(Out, bIncludeVisuals);
	if (bIncludeVisuals)
	{
		Out.AddUnique(FSoftObjectPath(ScorchedFireMageAssets::CustomHeadMeshPath));
		Out.AddUnique(FSoftObjectPath(ScorchedFireMageAssets::StaffGripRigPath));
		Out.AddUnique(FSoftObjectPath(ScorchedFireMageAssets::EnergyLineMeshPath));
		Out.AddUnique(FSoftObjectPath(ScorchedFireMageAssets::EnergyLineMatPath));
		{
			FArcaneGlassShieldConfig ShieldCfg;
			ShieldCfg.ShieldMaterialPath = FSoftObjectPath(ScorchedFireMageAssets::PassiveShieldMatPath);
			ShieldCfg.ShardMeshPath = FSoftObjectPath(ScorchedFireMageAssets::ShieldShardMeshPath);
			ShieldCfg.ShardMaterialPath = FSoftObjectPath(ScorchedFireMageAssets::ShieldShardMatPath);
			ShieldCfg.ImpactSoundPath = FSoftObjectPath(ScorchedFireMageAssets::LeftPunchImpactSoundPath);
			UArcaneGlassShieldComponent::GatherAssetPaths(Out, ShieldCfg);
		}
		UPavelCrystalNovaFX::GatherAssetPaths(Out);
		Out.AddUnique(FSoftObjectPath(ScorchedFireMageAssets::ShieldBreakSoundPath));
		Out.AddUnique(FSoftObjectPath(ScorchedFireMageAssets::CrystalCastSoundPath));
		Out.AddUnique(FSoftObjectPath(ScorchedFireMageAssets::CrystalSpellAttenPath));
		Out.AddUnique(FSoftObjectPath(ScorchedFireMageAssets::LeftPunchSwingSoundPath));
		Out.AddUnique(FSoftObjectPath(ScorchedFireMageAssets::LeftPunchAttenuationPath));
		Out.AddUnique(FSoftObjectPath(ScorchedFireMageAssets::LeftPunchImpactSoundPath));
		Out.AddUnique(FSoftObjectPath(TEXT("/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_head_crystal_magma_core.SM_Staff_head_crystal_magma_core")));
		Out.AddUnique(FSoftObjectPath(TEXT("/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_crown_heat_crown.SM_Staff_crown_heat_crown")));
		Out.AddUnique(FSoftObjectPath(TEXT("/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_shaft_rune_crit_rune.SM_Staff_shaft_rune_crit_rune")));
		Out.AddUnique(FSoftObjectPath(TEXT("/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_tail_charm_flame_pendant.SM_Staff_tail_charm_flame_pendant")));
		Out.AddUnique(FSoftObjectPath(TEXT("/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_mana_line_chain_mana.SM_Staff_mana_line_chain_mana")));
		Out.AddUnique(FSoftObjectPath(PavelOutfit::Robe));
		Out.AddUnique(FSoftObjectPath(TEXT("/Game/Characters/ModularOutfit20260924/ObservatoryScholarSet20261208/Gloves/Jason/SK_ObsScholarGloves_Jason.SK_ObsScholarGloves_Jason")));
		// The equipped scholar boots select the high boot cut in shoe_fit_meshes.
		Out.AddUnique(FSoftObjectPath(TEXT("/Game/Characters/ModularOutfit20260924/ObservatoryScholarSet20261208/Pants/Jason/SK_ObsScholarPants_high_Jason.SK_ObsScholarPants_high_Jason")));
		Out.AddUnique(FSoftObjectPath(TEXT("/Game/Characters/ModularOutfit20260924/ObservatoryScholarSet20261208/Boots/Jason/SK_ObsScholarBoots_Jason.SK_ObsScholarBoots_Jason")));
		ColdSteelStaffVisualFX::Gather(Out);
	}
}

FVector AScorchedFireMage::AimOrigin() const
{
	return bIsCrouched ? GetPawnViewLocation() : GetActorLocation() + FVector(0.f, 0.f, 70.f);
}

void AScorchedFireMage::CoreStats(FMonsterCoreStats& Out) const
{
	Super::CoreStats(Out);
	// 2026-12-13 V2 修复：覆盖观星学者 4 件套的异常物防叠加（原运行时 83 > 重甲安娜 68），
	// 恢复法系关底 Boss「脆物防(50) / 高魔防(72)」定位并与 CDO 表一致。
	Out.Def = 50;
	Out.Mdef = 72;
	Out.Level = BossLevel;
	Out.Rank = BossRank;
	Out.ToughnessClass = EMonsterToughnessClass::Caster;
}

void AScorchedFireMage::BeginPlay()
{
	if (USkeletalMeshComponent* Body = GetMesh())
	{
		Body->SetRelativeScale3D(FVector(ModelScale));
	}

	if (HasAuthority() && !Sheet)
	{
		if (!ConfigureScorchedMageAuthority())
		{
			UE_LOG(LogTemp, Error, TEXT("[ScorchedFireMage] ConfigureScorchedMageAuthority failed; destroying actor."));
			Destroy();
			return;
		}
	}

	Super::BeginPlay();
	OnRep_CurrentShield();
}

bool AScorchedFireMage::ConfigureScorchedMageAuthority()
{
	if (!HasAuthority() || !GetGameInstance() || Sheet)
	{
		return false;
	}

	UColdSteelStatusModel* Catalog = GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
	if (!Catalog)
	{
		return false;
	}

	FColdSteelProfile Profile;
	Profile.Name = TEXT("侵蚀魔法师·Павел");
	Profile.Level = FMath::Max(1, BossLevel);
	Profile.Hotbar.SetNum(4);
	Profile.HotbarDefinitions.SetNum(4);
	Profile.WarehouseLayoutVersion = 1;
	Profile.ActiveWeaponSlot = 6;
	Profile.PlayerHeadId = TEXT("jason");

	Profile.Attributes.Add(TEXT("str"), 14);
	Profile.Attributes.Add(TEXT("dex"), 14);
	Profile.Attributes.Add(TEXT("intt"), FMath::Max(36, 18 + BossLevel * 2));
	Profile.Attributes.Add(TEXT("wis"), FMath::Max(28, 16 + BossLevel));
	Profile.Attributes.Add(TEXT("con"), FMath::Max(26, 16 + BossLevel));
	Profile.Attributes.Add(TEXT("luck"), 12);

	Loadout.Role = EUnknownRole::Magic;
	Loadout.Level = BossLevel;
	Loadout.Body = TEXT("jason");
	Loadout.Weapon = ScorchedFireMageAssets::StaffWeaponId;
	Loadout.Offhand.Reset();
	Loadout.BackupBlade.Reset();
	Loadout.Outfit.Reset();

	FColdSteelItem Staff = Catalog->CreateItem(Loadout.Weapon);
	if (Staff.Data.IsEmpty())
	{
		UE_LOG(LogTemp, Error, TEXT("[ScorchedFireMage] Missing item definition: %s"), *Loadout.Weapon);
		return false;
	}
	Staff = ScorchedFireMageAssets::BuildModifiedFireStaff(Staff);
	Staff.Place = 1;
	Staff.Cell = 6;
	Profile.Items.Add(MoveTemp(Staff));

	for (int32 i = 0; i < 4; ++i)
	{
		FColdSteelItem Piece = Catalog->CreateItem(ScorchedFireMageAssets::OutfitDefs[i]);
		if (Piece.Data.IsEmpty())
		{
			continue;
		}
		Piece.Place = 1;
		Piece.Cell = ScorchedFireMageAssets::OutfitSlots[i];
		FFPSBodyOutfitSlot& Slot = Loadout.Outfit.AddDefaulted_GetRef();
		Slot.Slot = Piece.Cell;
		Slot.Definition = FName(*Piece.Definition);
		Profile.Items.Add(MoveTemp(Piece));
	}

	// Unlock Fire Branch spells (Dragon Breath explicitly disabled per user spec -> Fireball / FireTornado / FlameArmor / Meteor)
	const int32 SpellRank = FMath::Clamp(FMath::Max(BossLevel / 5, 3), 2, 4);
	TMap<FName, int32> AllFireSpells;
	AllFireSpells.Add(TEXT("fireball"), SpellRank);
	AllFireSpells.Add(TEXT("fireTornado"), SpellRank);
	AllFireSpells.Add(TEXT("flameArmor"), SpellRank);
	AllFireSpells.Add(TEXT("meteor"), SpellRank);
	for (const TPair<FName, int32>& Pair : AllFireSpells)
	{
		Profile.Skills.FindOrAdd(Pair.Key).Level = Pair.Value;
	}

	ColdSteelSkills::Migrate(Profile);
	Sheet = Catalog->CreateEquipmentModel(Profile);
	if (!Sheet || !Sheet->Equipped())
	{
		UE_LOG(LogTemp, Error, TEXT("[ScorchedFireMage] Failed to build equipment model for ue_apprentice_staff."));
		return false;
	}

	CacheStats(); // Dispatches the virtual OnStatsCached once.

	PrepareMagicForSheet(Sheet.Get(), &AllFireSpells);

	// Exact user-specified fire spell cooldowns:
	//   Fireball 3s (default normal attack), Meteor 12s, FireTornado 15s (DragonBreath disabled)
	OverrideMagicCooldown(TEXT("fireball"), FireballCooldownSeconds);
	OverrideMagicCooldown(TEXT("meteor"), MeteorCooldownSeconds);
	OverrideMagicCooldown(TEXT("fireTornado"), FireTornadoCooldownSeconds);

	// Initialize Boss Magic Crystal Shield & special attack timers
	CurrentShield = MaxShield;
	LastShieldDamagedTime = -100.0;
	ShieldBreakCooldownRemaining = 0.f;
	const double Now = ServerTime();
	NextCrystalDomainAt = Now + 5.0; // First crystal cone domain ready shortly after engagement (then 45s CD)
	NextLeftPunchAt = Now;

	MonsterToughnessProfiles::Apply(this, BossRank);
	ForceNetUpdate();
	return true;
}

void AScorchedFireMage::OnStatsCached()
{
	MaxHealth = FMath::Max(BossMaxHealth, MaxHealth);
	Health = MaxHealth;
	CurrentShield = MaxShield;
	WalkSpeed = 285.f;
	RunSpeed = 515.f;
	AimWalkSpeed = 195.f;
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->MaxWalkSpeed = WalkSpeed;
	}
}

bool AScorchedFireMage::CanStartLeftPunch(APawn* Target) const
{
	if (!Target || Dead() || Busy() || Controlled() || ServerTime() < NextAttack) return false;
	if (Position == EUnknownPosition::Sheltered || bSprintIntent) return false;
	if (ServerTime() < NextLeftPunchAt) return false;
	if (!MonsterTargeting::IsLivingOpponent(Target)) return false;
	const FVector Delta = Target->GetActorLocation() - GetActorLocation();
	if (Delta.Size2D() > LeftPunchTriggerRange || FMath::Abs(Delta.Z) > 165.f) return false;
	return MonsterSpellAim::ClearSegment(this, Target, AimOrigin(), Target->GetActorLocation() + FVector(0.f, 0.f, 20.f));
}

bool AScorchedFireMage::CanStartCrystalDomain(APawn* Target) const
{
	if (!Target || Dead() || Busy() || Controlled() || ServerTime() < NextAttack) return false;
	if (Position == EUnknownPosition::Sheltered || bSprintIntent || !FacingTarget(*Target)) return false;
	if (ServerTime() < NextCrystalDomainAt) return false;
	if (!MonsterTargeting::IsLivingOpponent(Target)) return false;
	const FVector Delta = Target->GetActorLocation() - GetActorLocation();
	if (Delta.Size2D() > CrystalDomainCastRange || FMath::Abs(Delta.Z) > 420.f) return false;
	return MonsterSpellAim::ClearSegment(this, Target, AimOrigin(), Target->GetActorLocation() + FVector(0.f, 0.f, 24.f));
}

void AScorchedFireMage::OnMagicReleased()
{
	// Only successful releases reach here. Keep the melee timer independent.
	NextSpellAt = double(ServerTime()) + SharedSpellCooldownSeconds;
}

bool AScorchedFireMage::CanAttack(APawn* Target) const
{
	if (!HasAuthority() || !Sheet || Dead() || Busy() || Controlled() || !Target) return false;
	if (CanStartLeftPunch(Target)) return true;
	if (ServerTime() < NextSpellAt) return false;
	if (CanStartCrystalDomain(Target)) return true;
	return Super::CanAttack(Target);
}

bool AScorchedFireMage::StartAttack(APawn* Target)
{
	if (!HasAuthority() || !Sheet || Dead() || Busy() || Controlled() || !Target) return false;

	// Priority 1: Close-range fast Left Punch — randomly draws between Colab #1 (R2_v01) & #4 (R3_v01)
	// (0.55s raised-fist blue-line windup -> full-body forward lunge punch -> physical hit + 5m knockback + 1.5s stun)
	if (CanStartLeftPunch(Target))
	{
		AttackTarget = Target;
		const double Now = ServerTime();
		NextLeftPunchAt = Now + LeftPunchCooldownSeconds;

		if (auto* AI = Cast<AMonsterAIController>(GetController()))
		{
			AI->StopMovement();
		}

		const bool bUseChargeVariant = FMath::RandBool();
		const float PunchDuration = bUseChargeVariant ? 1.267f : 1.200f;

		// Square up immediately toward short-horizon predicted player position
		const FVector LeadPos = MonsterSpellAim::PredictTargetPosition(this, Target, 0.30f, 180.f, 0.80f);
		FVector LungeDir = (LeadPos - GetActorLocation()).GetSafeNormal2D();
		if (LungeDir.IsNearlyZero()) LungeDir = GetActorForwardVector().GetSafeNormal2D();
		SetActorRotation(FRotator(0.f, LungeDir.Rotation().Yaw, 0.f));

		LeftPunchLungeDir = LungeDir;
		LeftPunchLungeTotalCM = bUseChargeVariant ? 72.f : 44.f;
		LeftPunchLungeMovedCM = 0.f;

		SetAction(EUnknownAction::Swing, PunchDuration);
		Motion.Skill = bUseChargeVariant ? TEXT("PavelLeftPunchCharge") : TEXT("PavelLeftPunch");
		Motion.Windup = LeftPunchWindupSeconds; // Exact 0.55s raised-left-hand gather on BOTH variants!
		Motion.Preparation = LeftPunchWindupSeconds;
		Motion.Recovery = PunchDuration - LeftPunchWindupSeconds;
		ContactAt = Motion.Started + LeftPunchWindupSeconds;
		bPendingContact = true;
		ForceNetUpdate();

		return true;
	}

	if (ServerTime() < NextSpellAt) return false;

	// Priority 2: Magic Crystal Construct Ground Cone Eruption Domain (CD 45s — committed on actual release!)
	if (CanStartCrystalDomain(Target))
	{
		AttackTarget = Target;

		SetAction(EUnknownAction::Cast, 0.92f);
		Motion.Skill = TEXT("PavelCrystalDomain");
		Motion.Windup = 0.52f;
		Motion.Preparation = 0.36f;
		Motion.Recovery = 0.40f;
		ContactAt = Motion.Started + Motion.Windup;
		bPendingContact = true;
		ForceNetUpdate();
		MulticastCrystalDomainCue(GetActorLocation() + FVector(0.f, 0.f, 75.f), false);
		return true;
	}

	// Priority 3: Fireball, meteor, fire tornado and flame armor.
	return Super::StartAttack(Target);
}

void AScorchedFireMage::ReleaseAttack()
{
	if (!AllowsCrystalNova() && IsCastingNova())
	{
		ResetNovaEncounter();
		return;
	}
	if (IsCastingNova())
	{
		ReleaseCrystalNova();
		return;
	}

	if (Motion.Action == EUnknownAction::Swing
		&& (Motion.Skill == TEXT("PavelLeftPunch") || Motion.Skill == TEXT("PavelLeftPunchCharge")))
	{
		bPendingContact = false;
		if (!Dead() && !Controlled())
		{
			ExecuteLeftPunchImpact(AttackTarget.Get());
		}
		return;
	}

	if (Motion.Action == EUnknownAction::Cast && Motion.Skill == TEXT("PavelCrystalDomain"))
	{
		bPendingContact = false;
		if (!Dead() && !Controlled())
		{
			ExecuteCrystalDomainCast(AttackTarget.Get());
		}
		return;
	}

	Super::ReleaseAttack();
}

void AScorchedFireMage::ExecuteCrystalDomainCast(APawn* Target)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World) return;

	if (!IsValid(Target))
	{
		Target = TacticalTarget.Get();
	}
	if (!IsValid(Target) || !UnknownSpell::IsTarget(this, Target)) return;

	// Lead prediction across full CrystalDomainWindup (1.15s) with capsule-swept wall clamping!
	FVector Predicted = MonsterSpellAim::PredictTargetPosition(this, Target, CrystalDomainWindup, 440.f, 0.85f);

	// Clamp to max cast range
	const FVector ToPred = Predicted - GetActorLocation();
	if (ToPred.Size2D() > CrystalDomainCastRange)
	{
		const FVector ClampedDir = ToPred.GetSafeNormal2D();
		Predicted.X = GetActorLocation().X + ClampedDir.X * CrystalDomainCastRange;
		Predicted.Y = GetActorLocation().Y + ClampedDir.Y * CrystalDomainCastRange;
	}

	// Snap cleanly onto floor + surface normal
	FVector GroundPos = Predicted;
	FVector GroundNormal = FVector::UpVector;
	FHitResult FloorHit;
	FCollisionQueryParams FloorQ(SCENE_QUERY_STAT(PavelCrystalDomainFloor), false, this);
	FloorQ.AddIgnoredActor(Target);
	if (World->LineTraceSingleByChannel(FloorHit, Predicted + FVector(0.f, 0.f, 220.f), Predicted - FVector(0.f, 0.f, 480.f), ECC_WorldStatic, FloorQ))
	{
		GroundPos = FloorHit.ImpactPoint;
		GroundNormal = FloorHit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	}
	else if (const ACharacter* TC = Cast<ACharacter>(Target); TC && TC->GetCapsuleComponent())
	{
		GroundPos.Z = TC->GetActorLocation().Z - TC->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	}

	FActorSpawnParameters SP;
	SP.Owner = this;
	SP.Instigator = this;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	if (AConstructGlacialDomainAttack* Domain = World->SpawnActor<AConstructGlacialDomainAttack>(GroundPos, FRotator::ZeroRotator, SP))
	{
		NextCrystalDomainAt = ServerTime() + CrystalDomainCooldownSeconds;
		Domain->ConfigureAndStart(this, GroundPos, GroundNormal, CrystalDomainRadius, CrystalDomainWindup, CrystalDomainDamage);
		OnMagicReleased();
	}
	// Reuse MagicCrystalConstructBoss's exact crystal resonance audio on domain sigil summon!
	MulticastCrystalDomainCue(GroundPos + FVector(0.f, 0.f, 40.f), true);
}

void AScorchedFireMage::ExecuteLeftPunchImpact(APawn* Target)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World) return;

	const FVector Origin = GetActorLocation();
	FVector PunchFwd = GetActorForwardVector().GetSafeNormal2D();
	if (IsValid(Target))
	{
		const FVector LeadDir = (MonsterSpellAim::PredictTargetPosition(this, Target, 0.12f, 90.f, 0.65f) - Origin).GetSafeNormal2D();
		if (!LeadDir.IsNearlyZero())
		{
			PunchFwd = LeadDir;
			SetActorRotation(FRotator(0.f, PunchFwd.Rotation().Yaw, 0.f));
		}
	}

	const FVector FistWorld = (GetMesh() && GetMesh()->DoesSocketExist(TEXT("hand_l")))
		? GetMesh()->GetSocketLocation(TEXT("hand_l"))
		: (Origin + PunchFwd * 95.f + FVector(0.f, 0.f, 55.f));

	// One contact sound per punch, even if several opponents are in the arc.
	bool bHit = false;
	FVector HitLocation = FVector::ZeroVector;

	TArray<APawn*> Candidates;
	MonsterTargeting::GatherAreaOpponents(World, Origin, LeftPunchHitReach + 60.f, Candidates);
	if (IsValid(Target) && UnknownSpell::IsTarget(this, Target))
	{
		Candidates.AddUnique(Target);
	}

	for (APawn* Victim : Candidates)
	{
		if (!IsValid(Victim) || Victim == this || !UnknownSpell::IsTarget(this, Victim)) continue;

		const FVector ToVictim = Victim->GetActorLocation() - Origin;
		const float Dist2D = ToVictim.Size2D();
		if (Dist2D > LeftPunchHitReach || FMath::Abs(ToVictim.Z) > 165.f) continue;

		const FVector Dir2D = ToVictim.GetSafeNormal2D(UE_SMALL_NUMBER, PunchFwd);
		if (Dist2D > 95.f && FVector::DotProduct(PunchFwd, Dir2D) < 0.22f) continue;

		if (!MonsterSpellAim::ClearSegment(this, Victim, AimOrigin(), Victim->GetActorLocation() + FVector(0.f, 0.f, 20.f)))
		{
			continue;
		}

		// 1. Physical Melee Damage (UEnemyMeleeDamage)
		const float Damage = RollDamage(Victim, LeftPunchPhysicalDamage, FMath::FRand() * 100.f, false, CriticalBonus);
		FHitResult Hit(Victim, Cast<UPrimitiveComponent>(Victim->GetRootComponent()), Victim->GetActorLocation(), -Dir2D);
		Hit.TraceStart = FistWorld;
		Hit.TraceEnd = Victim->GetActorLocation();
		const float Applied = UGameplayStatics::ApplyPointDamage(
			Victim, Damage, Dir2D, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());

		if (Applied > 0.f && (!bHit || Victim == Target))
		{
			bHit = true;
			HitLocation = Hit.ImpactPoint;
		}
		if (Applied > 0.f && MonsterTargeting::IsLivingOpponent(Victim) && !CombatControl::IsImmune(Victim))
		{
			// 2. 5.0 m (500 cm) Knockback — multiplayer-safe via UFPSCharacterMovementComponent::ApplyImpactPush!
			if (!Victim->ActorHasTag(TEXT("KnockbackImmune")))
			{
				if (auto* MoveComp = Victim->FindComponentByClass<UFPSCharacterMovementComponent>())
					MoveComp->ApplyImpactPush(Dir2D, LeftPunchKnockbackCM);
				else if (auto* VictimChar = Cast<ACharacter>(Victim))
					VictimChar->LaunchCharacter(Dir2D * 920.f + FVector(0.f, 0.f, 220.f), true, false);
			}

			// 3. 1.5 s Stun!
			if (auto* VictimStatus = UCombatStatusFormula::GetOrAdd(Victim))
			{
				if (!VictimStatus->IsImmune())
				{
					VictimStatus->AddStun(LeftPunchStunSeconds);
				}
			}
		}
	}
	MulticastLeftPunchImpactFX(FistWorld, bHit, HitLocation);
}

float AScorchedFireMage::TakeDamage(float Amount, const FDamageEvent& Event, AController* InstigatorController, AActor* Causer)
{
	if (!HasAuthority() || Dead() || Amount <= 0.f) return 0.f;

	if (bNovaProtected) return 0.f;
	LastShieldDamagedTime = ServerTime();

	if (UDevelopmentTuningSubsystem::ShouldOneHitKill(this, InstigatorController, Causer))
	{
		CurrentShield = 0.f;
		OnRep_CurrentShield();
		return Super::TakeDamage(Amount, Event, InstigatorController, Causer);
	}

	// BlueCrystalKnight Parity: Magic Crystal Shield absorbs incoming mitigated damage FIRST!
	if (CurrentShield > 0.f)
	{
		const UDamageType* DmgTypeObj = Event.DamageTypeClass ? Event.DamageTypeClass->GetDefaultObject<UDamageType>() : nullptr;
		const float Mitigated = CombatFormulaRuntime::MitigateMonster(this, Amount, DmgTypeObj, Causer);
		if (Mitigated <= 0.f) return 0.f;

		const float Absorbed = FMath::Min(CurrentShield, Mitigated);
		CurrentShield = FMath::Max(0.f, CurrentShield - Absorbed);
		const bool bShattered = (CurrentShield <= 0.01f);

		if (Absorbed > 0.f && PassiveShieldFX)
		{
			APawn* AttackerPawn = InstigatorController ? InstigatorController->GetPawn().Get() : Cast<APawn>(Causer);
			FVector HitWorld = PassiveShieldFX->GetShieldWorldCenter() + GetActorForwardVector() * 95.f;
			if (Event.IsOfType(FPointDamageEvent::ClassID))
			{
				const FPointDamageEvent& PtEv = static_cast<const FPointDamageEvent&>(Event);
				if (!PtEv.HitInfo.ImpactPoint.IsNearlyZero())
				{
					HitWorld = PtEv.HitInfo.ImpactPoint;
				}
				else if (!PtEv.ShotDirection.IsNearlyZero())
				{
					HitWorld = PassiveShieldFX->GetShieldWorldCenter() - PtEv.ShotDirection.GetSafeNormal() * 100.f;
				}
			}
			else if (Event.IsOfType(FRadialDamageEvent::ClassID))
			{
				HitWorld = static_cast<const FRadialDamageEvent&>(Event).Origin;
			}
			else if (IsValid(AttackerPawn))
			{
				HitWorld = AttackerPawn->GetActorLocation() + FVector(0.f, 0.f, 55.f);
			}
			else if (IsValid(Causer))
			{
				HitWorld = Causer->GetActorLocation();
			}

			LastShieldHitLocalDir = PassiveShieldFX->ComputeImpactLocalUnitDir(HitWorld);
			const double NowRpc = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
			if (bShattered || (NowRpc - LastShieldHitRpcTime >= 0.045))
			{
				LastShieldHitRpcTime = NowRpc;
				const float HitIntensity = FMath::Clamp(Absorbed / FMath::Max(1.f, MaxShield * 0.12f), 0.55f, 1.45f);
				MulticastShieldHitFX(LastShieldHitLocalDir, bShattered ? 1.45f : HitIntensity);
			}
		}

		if (bShattered)
		{
			CurrentShield = 0.f;
			ShieldBreakCooldownRemaining = ShieldBreakRebuildDelay;
			TriggerShieldBreakExplosion();
		}
		OnRep_CurrentShield();
		ForceNetUpdate();

		const float OverflowMitigated = Mitigated - Absorbed;
		if (OverflowMitigated <= 0.01f)
		{
			// Entire hit absorbed by shield: still record aggro & toughness interaction cleanly!
			LastIncomingHit = ServerTime();
			if (Combat)
			{
				APawn* AttackerPawn = InstigatorController ? InstigatorController->GetPawn().Get() : Cast<APawn>(Causer);
				Combat->ReceiveHit(Absorbed, AttackerPawn, MonsterToughness::FormOf(Event.DamageTypeClass));
			}
			return Absorbed;
		}

		// Forward ONLY unabsorbed proportion of raw Amount so Super::TakeDamage applies exact overflow HP damage once!
		// The base hit receipt covers HP only. Count the broken shield portion once, without a second reaction.
		if (Combat) Combat->Threat.Record(this,MonsterTargeting::DamageSourcePawn(InstigatorController,Causer),Absorbed);
		const float OverflowRaw = Amount * (OverflowMitigated / FMath::Max(0.01f, Mitigated));
		return Absorbed + Super::TakeDamage(OverflowRaw, Event, InstigatorController, Causer);
	}

	return Super::TakeDamage(Amount, Event, InstigatorController, Causer);
}

void AScorchedFireMage::TickShieldRegeneration(float DeltaSeconds)
{
	if (!HasAuthority() || Dead() || MaxShield <= 0.f) return;

	if (ShieldBreakCooldownRemaining > 0.f)
	{
		ShieldBreakCooldownRemaining = FMath::Max(0.f, ShieldBreakCooldownRemaining - DeltaSeconds);
		return;
	}

	const double TimeSinceHit = ServerTime() - LastShieldDamagedTime;
	if (CurrentShield < MaxShield && TimeSinceHit >= ShieldRegenDelay)
	{
		CurrentShield = FMath::Min(MaxShield, CurrentShield + ShieldRegenPerSecond * DeltaSeconds);
	}
}

void AScorchedFireMage::TriggerShieldBreakExplosion()
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World) return;

	const FVector Origin = GetActorLocation();
	TArray<APawn*> Opponents;
	MonsterTargeting::GatherAreaOpponents(World, Origin, ShieldBreakRadius + 60.f, Opponents);

	FCollisionQueryParams ShieldOccQ(SCENE_QUERY_STAT(ScorchedShieldBreakOcc), false, this);
	for (APawn* Opp : Opponents)
	{
		if (!IsValid(Opp)) continue;
		ShieldOccQ.AddIgnoredActor(Opp);
		if (const APawn* OppBody = MonsterTargeting::ContactBody(Opp); OppBody && OppBody != Opp)
		{
			ShieldOccQ.AddIgnoredActor(OppBody);
		}
	}

	for (APawn* Victim : Opponents)
	{
		if (!IsValid(Victim) || Victim == this || !UnknownSpell::IsTarget(this, Victim)) continue;
		const APawn* Body = MonsterTargeting::ContactBody(Victim);
		const FVector BodyLoc = Body ? Body->GetActorLocation() : Victim->GetActorLocation();
		if (FVector::Dist(Origin, BodyLoc) > ShieldBreakRadius) continue;

		FHitResult BlockHit;
		if (MagicOcclusion::TraceBlocker(World, Origin + FVector(0.f, 0.f, 45.f), BodyLoc + FVector(0.f, 0.f, 20.f), ShieldOccQ, BlockHit, this))
		{
			continue;
		}

		const FVector PushDir = (Victim->GetActorLocation() - Origin).GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
		FHitResult Hit(Victim, Cast<UPrimitiveComponent>(Victim->GetRootComponent()), Victim->GetActorLocation(), -PushDir);
		const float Applied = UGameplayStatics::ApplyPointDamage(
			Victim, ShieldBreakDamage, PushDir, Hit, GetController(), this, UStatusMagicDamage::StaticClass());
		if (Applied > 0.f)
		{
			if (auto* VictimStatus = UCombatStatusFormula::GetOrAdd(Victim))
			{
				VictimStatus->AddSlow(ShieldBreakSlowSeconds, 0.40f);
			}
		}
	}

	MulticastShieldBreakFX(Origin, LastShieldHitLocalDir);
}

void AScorchedFireMage::OnRep_CurrentShield()
{
	if (PassiveShieldFX)
	{
		PassiveShieldFX->SetShieldState(CurrentShield, MaxShield, !Dead());
	}
}

void AScorchedFireMage::MulticastShieldHitFX_Implementation(FVector_NetQuantizeNormal LocalImpactDir, float Intensity)
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer() || Dead()) return;
	LastShieldHitLocalDir = FVector(LocalImpactDir);
	if (PassiveShieldFX)
	{
		PassiveShieldFX->NotifyShieldImpact(LastShieldHitLocalDir, Intensity);
	}
}

void AScorchedFireMage::MulticastShieldBreakFX_Implementation(FVector_NetQuantize Origin, FVector_NetQuantizeNormal BreakDir)
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
	LastShieldHitLocalDir = FVector(BreakDir).GetSafeNormal(UE_SMALL_NUMBER, LastShieldHitLocalDir);
	if (PassiveShieldFX)
	{
		PassiveShieldFX->NotifyShieldBreak(LastShieldHitLocalDir);
	}
	UWorld* World = GetWorld();
	if (!World) return;

	if (auto* Burst = World->SpawnActor<ABlueCrystalPulseBurstVFX>(FVector(Origin), FRotator::ZeroRotator))
	{
		Burst->LaunchPulseBurst(FVector(Origin), ShieldBreakRadius, 1.35f);
	}
	if (!CrystalSpellAtten)
	{
		CrystalSpellAtten = LoadObject<USoundAttenuation>(nullptr, ScorchedFireMageAssets::CrystalSpellAttenPath);
	}
	if (!ShieldBreakSound)
	{
		ShieldBreakSound = LoadObject<USoundBase>(nullptr, ScorchedFireMageAssets::ShieldBreakSoundPath);
	}
	if (ShieldBreakSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, ShieldBreakSound, FVector(Origin), 1.05f, 0.94f, 0.f, CrystalSpellAtten);
	}
}

void AScorchedFireMage::StartLeftPunchChargeVFXLocal()
{
	if (GetNetMode() == NM_DedicatedServer || !EnergyLineMesh || !EnergyLineMaterial) return;

	if (!IsValid(LeftPunchLinesISM) && EnergyLineMesh)
	{
		LeftPunchLinesISM = NewObject<UInstancedStaticMeshComponent>(this, TEXT("PavelLeftPunchLinesISM"));
		AddInstanceComponent(LeftPunchLinesISM);
		LeftPunchLinesISM->SetupAttachment(RootComponent);
		LeftPunchLinesISM->SetStaticMesh(EnergyLineMesh);
		LeftPunchLinesISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		LeftPunchLinesISM->SetGenerateOverlapEvents(false);
		LeftPunchLinesISM->SetCanEverAffectNavigation(false);
		LeftPunchLinesISM->SetCastShadow(false);
		LeftPunchLinesISM->SetVisibleInRayTracing(false);
		LeftPunchLinesISM->bAffectDistanceFieldLighting = false;
		LeftPunchLinesISM->bReceivesDecals = false;
		LeftPunchLinesISM->SetCullDistance(5500.f);
		LeftPunchLinesISM->SetBoundsScale(3.5f);
		if (EnergyLineMaterial)
		{
			LeftPunchLineMID = UMaterialInstanceDynamic::Create(EnergyLineMaterial, this);
			LeftPunchLinesISM->SetMaterial(0, LeftPunchLineMID);
		}
		LeftPunchLinesISM->RegisterComponent();
		LeftPunchLineTransforms.Init(FTransform(FQuat::Identity,FVector::ZeroVector,FVector::ZeroVector),
			ScorchedFireMageAssets::ConvergingLineCount);
		LeftPunchLinesISM->AddInstances(LeftPunchLineTransforms,false,false,false);
	}

	if (IsValid(LeftPunchLinesISM))
	{
		bLeftPunchVFXActive = true;
		LastLeftPunchVFXStarted = Motion.Started;
		LeftPunchLinesISM->SetVisibility(true);
	}
}

void AScorchedFireMage::MulticastLeftPunchImpactFX_Implementation(FVector_NetQuantize FistLocation, bool bHit, FVector_NetQuantize HitLocation)
{
	if (GetNetMode() == NM_DedicatedServer) return;

	bLeftPunchVFXActive = false;
	if (IsValid(LeftPunchLinesISM))
	{
		LeftPunchLinesISM->SetVisibility(false);
	}

	if (UWorld* World = GetWorld())
	{
		// Crisp compact sapphire burst right on his left fist at impact!
		if (auto* Burst = World->SpawnActor<ABlueCrystalPulseBurstVFX>(FVector(FistLocation), FRotator::ZeroRotator))
		{
			Burst->LaunchPulseBurst(FVector(FistLocation), 195.f, 0.72f);
		}
	}
	if (bHit && LeftPunchImpactSound && LeftPunchAttenuation)
	{
		UGameplayStatics::PlaySoundAtLocation(this, LeftPunchImpactSound, FVector(HitLocation), 0.85f, 0.92f, 0.f, LeftPunchAttenuation);
	}
}

void AScorchedFireMage::MulticastCrystalDomainCue_Implementation(FVector_NetQuantize Location, bool bRelease)
{
	if (GetNetMode() == NM_DedicatedServer) return;
	if (!CrystalSpellAtten)
	{
		CrystalSpellAtten = LoadObject<USoundAttenuation>(nullptr, ScorchedFireMageAssets::CrystalSpellAttenPath);
	}
	if (!bRelease)
	{
		if (!CrystalCastSound)
		{
			CrystalCastSound = LoadObject<USoundBase>(nullptr, ScorchedFireMageAssets::CrystalCastSoundPath);
		}
		if (CrystalCastSound)
		{
			UGameplayStatics::PlaySoundAtLocation(this, CrystalCastSound, FVector(Location), 1.12f, 0.86f, 0.f, CrystalSpellAtten);
		}
	}
	else
	{
		if (!ShieldBreakSound)
		{
			ShieldBreakSound = LoadObject<USoundBase>(nullptr, ScorchedFireMageAssets::ShieldBreakSoundPath);
		}
		if (ShieldBreakSound)
		{
			UGameplayStatics::PlaySoundAtLocation(this, ShieldBreakSound, FVector(Location), 0.90f, 1.02f, 0.f, CrystalSpellAtten);
		}
	}
}

void AScorchedFireMage::UpdateLeftPunchChargeVFX()
{
	if (GetNetMode() == NM_DedicatedServer) return;

	const bool bIsPunchSkill = (Motion.Skill == TEXT("PavelLeftPunch") || Motion.Skill == TEXT("PavelLeftPunchCharge"));
	if (!Dead() && Motion.Action == EUnknownAction::Swing && bIsPunchSkill)
	{
		const float Age = ServerTime() - Motion.Started;
		// Only the replicated motion clock drives the swing. Seek on delayed frames
		// so the severed hand's peak lands on Pavel's contact, never on the windup.
		const float Offset = Age - FMath::Max(0.f, Motion.Windup - ScorchedFireMageAssets::LeftPunchSwingPeakSeconds);
		if (LastLeftPunchAudioStarted != Motion.Started && Offset >= 0.f && Age < Motion.Windup
			&& LeftPunchSwingSound && LeftPunchAttenuation)
		{
			LastLeftPunchAudioStarted = Motion.Started;
			UGameplayStatics::PlaySoundAtLocation(this, LeftPunchSwingSound, GetActorLocation(), 1.05f, 1.f, Offset, LeftPunchAttenuation);
		}
		if (Age >= 0.f && Age < Motion.Windup && LastLeftPunchVFXStarted != Motion.Started)
			StartLeftPunchChargeVFXLocal();
	}
	if (!bLeftPunchVFXActive) return;

	const float LeftPunchVFXElapsed = FMath::Max(0.f,ServerTime()-Motion.Started);
	const bool bInterrupted = (Motion.Action != EUnknownAction::Swing || !bIsPunchSkill);
	if (Dead() || bInterrupted || LastLeftPunchVFXStarted != Motion.Started || LeftPunchVFXElapsed >= Motion.Windup)
	{
		bLeftPunchVFXActive = false;
		if (IsValid(LeftPunchLinesISM))
		{
			LeftPunchLinesISM->SetVisibility(false);
		}
		return;
	}

	if (!IsValid(LeftPunchLinesISM) || !GetMesh()) return;

	const FVector FistWorld = GetMesh()->DoesSocketExist(TEXT("hand_l"))
		? GetMesh()->GetSocketLocation(TEXT("hand_l"))
		: (GetActorLocation() + GetActorForwardVector() * 40.f + FVector(0.f, 0.f, 70.f));

	const float GlobalAlpha = FMath::Clamp(LeftPunchVFXElapsed / FMath::Max(0.05f, Motion.Windup), 0.f, 1.f);
	if (LeftPunchLineMID)
	{
		LeftPunchLineMID->SetScalarParameterValue(TEXT("LineIntensity"), FMath::Lerp(0.85f, 2.25f, GlobalAlpha * GlobalAlpha));
	}

	// Photorealistic 3-layer converging sapphire aether filaments (76 ultra-fine threads in 1 Draw Call ISM):
	//   [0..51]  52 razor-fine spiraling outer/mid rushing intake filaments (2.4..5.2 mm thick, 26..58 cm sleek streaks)
	//   [52..69] 18 ultra-fine compressed crackling micro-threads tightly swirling around his clenched left fist
	//   [70..75]  6 condensed focal core wisps pulsing inside the fist so all rushing threads terminate into a real energy point!
	constexpr int32 N = ScorchedFireMageAssets::ConvergingLineCount;
	constexpr int32 NOuter = ScorchedFireMageAssets::OuterRushLineCount;
	constexpr int32 NInner = ScorchedFireMageAssets::InnerSwirlLineCount;
	constexpr float GoldenAngle = 2.39996323f;

	for (int32 i = 0; i < N; ++i)
	{
		const float Fi = static_cast<float>(i);
		const float HashA = FMath::Frac(FMath::Sin(Fi * 12.9898f + 1.37f) * 43758.5453f);
		const float HashB = FMath::Frac(FMath::Sin(Fi * 78.2330f + 4.19f) * 24634.6345f);
		const float HashC = FMath::Frac(FMath::Sin(Fi * 39.4250f + 7.51f) * 65432.1234f);

		FTransform Tf(FQuat::Identity, FistWorld, FVector::ZeroVector);

		if (i < NOuter)
		{
			// Layer 1: 52 dense, razor-fine aerodynamic inflow filaments accelerating & subtly spiraling into hand_l!
			const float SpeedMul = 1.85f + 1.35f * HashA;
			const float Phase = FMath::Frac(GlobalAlpha * SpeedMul + HashB);
			const float InwardEase = FMath::Pow(Phase, 2.20f); // Realistic vacuum suction acceleration!
			const float StartR = FMath::Lerp(145.f, 92.f, GlobalAlpha) * (0.72f + 0.52f * HashC);
			const float CurrR = FMath::Lerp(StartR, 3.5f, InwardEase);

			const float YNorm = 1.f - 2.f * ((Fi + 0.5f) / static_cast<float>(NOuter));
			const float RadXZ = FMath::Sqrt(FMath::Max(0.f, 1.f - YNorm * YNorm));
			// Subtle vortex swirl around the fist as air/aether condenses inward (not stiff static spokes!)
			const float SwirlSign = (i & 1) ? 1.f : -1.f;
			const float Theta = Fi * GoldenAngle + SwirlSign * (0.45f + 1.25f * InwardEase) + LeftPunchVFXElapsed * (1.2f + 0.8f * HashA);
			const FVector DirOut(FMath::Cos(Theta) * RadXZ, FMath::Sin(Theta) * RadXZ, YNorm);
			const FVector Tangent = FVector::CrossProduct(FVector::UpVector, DirOut).GetSafeNormal(UE_SMALL_NUMBER, FVector::RightVector) * SwirlSign;

			// Slight aerodynamic curve toward fist center as particle approaches
			const FVector FlowDir = (-DirOut + Tangent * (0.28f * (1.f - InwardEase))).GetSafeNormal();
			const FVector LineCenter = FistWorld + DirOut * CurrR;
			const float LengthCM = FMath::Lerp(54.f, 15.f, InwardEase) * (0.68f + 0.56f * HashC);
			const float Envelope = FMath::Sin(Phase * PI);
			// Ultra-fine hair/filament width: 0.24..0.54 cm (2.4..5.4 mm!)
			const float ThickCM = FMath::Lerp(0.24f, 0.54f, GlobalAlpha) * (0.65f + 0.65f * HashA) * Envelope;
			Tf = FTransform(FlowDir.ToOrientationQuat(), LineCenter, FVector(LengthCM, ThickCM, ThickCM));
		}
		else if (i < NOuter + NInner)
		{
			// Layer 2: 18 ultra-fine compressed crackling micro-filaments whipping tightly around his left knuckles!
			const int32 j = i - NOuter;
			const float Fj = static_cast<float>(j);
			const float Ramp = FMath::Clamp((GlobalAlpha - 0.12f) / 0.88f, 0.f, 1.f);
			const float Phase = FMath::Frac(GlobalAlpha * (3.1f + 1.2f * HashA) + HashB);
			const float CurrR = FMath::Lerp(28.f, 2.5f, Phase * Phase) * (0.75f + 0.50f * HashC);

			const float YNorm = 1.f - 2.f * ((Fj + 0.5f) / static_cast<float>(NInner));
			const float RadXZ = FMath::Sqrt(FMath::Max(0.f, 1.f - YNorm * YNorm));
			const float Theta = Fj * GoldenAngle + LeftPunchVFXElapsed * (5.2f + 2.4f * HashA);
			const FVector DirOut(FMath::Cos(Theta) * RadXZ, FMath::Sin(Theta) * RadXZ, YNorm);
			const FVector Tangent = FVector::CrossProduct(FVector::UpVector, DirOut).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
			const FVector FlowDir = (-DirOut * 0.65f + Tangent * 0.76f).GetSafeNormal();

			const float LengthCM = FMath::Lerp(20.f, 9.f, Phase) * (0.7f + 0.5f * HashB);
			const float ThickCM = FMath::Lerp(0.18f, 0.38f, Ramp) * FMath::Sin(Phase * PI) * Ramp;
			Tf = FTransform(FlowDir.ToOrientationQuat(), FistWorld + DirOut * CurrR, FVector(LengthCM, ThickCM, ThickCM));
		}
		else
		{
			// Layer 3: 6 delicate condensed focal core wisps right inside his clenched left fist!
			const int32 k = i - (NOuter + NInner);
			const float Fk = static_cast<float>(k);
			const float CoreRamp = FMath::Pow(GlobalAlpha, 1.35f);
			const float AngA = Fk * 1.0472f + LeftPunchVFXElapsed * (4.5f + Fk * 0.7f);
			const float AngB = Fk * 1.71f - LeftPunchVFXElapsed * 3.1f;
			const FVector AxisDir(FMath::Cos(AngA) * FMath::Cos(AngB), FMath::Sin(AngA) * FMath::Cos(AngB), FMath::Sin(AngB));
			const float LengthCM = FMath::Lerp(7.f, 16.f, CoreRamp) * (0.8f + 0.35f * HashA);
			const float ThickCM = FMath::Lerp(0.30f, 0.82f, CoreRamp);
			Tf = FTransform(AxisDir.ToOrientationQuat(), FistWorld + AxisDir * (1.8f * HashB), FVector(LengthCM, ThickCM, ThickCM));
		}

		LeftPunchLineTransforms[i] = Tf;
	}
	LeftPunchLinesISM->BatchUpdateInstancesTransforms(0,LeftPunchLineTransforms,true,true,true);
}

void AScorchedFireMage::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (HasAuthority() && !Dead())
	{
		TickShieldRegeneration(DeltaSeconds);
		if (AllowsCrystalNova() && NovaPhasesReleased < NovaPhasesReached)
		{
			TryStartCrystalNova();
		}
		if (bNovaProtected) AnchorNovaMovement();

		// Smooth predictive lead-facing + wall-safe forward lunge surge during Colab Left Punch (#1 & #4)!
		const bool bInLeftPunch = (Motion.Action == EUnknownAction::Swing)
			&& (Motion.Skill == TEXT("PavelLeftPunch") || Motion.Skill == TEXT("PavelLeftPunchCharge"));
		if (bInLeftPunch)
		{
			const float PunchAge = FMath::Max(0.f, ServerTime() - Motion.Started);
			APawn* Target = AttackTarget.Get();
			if (bPendingContact && IsValid(Target))
			{
				const FVector LeadPos = MonsterSpellAim::PredictTargetPosition(this, Target, 0.22f, 150.f, 0.72f);
				const FVector AimDir = (LeadPos - GetActorLocation()).GetSafeNormal2D();
				if (!AimDir.IsNearlyZero())
				{
					const float NewYaw = FMath::FixedTurn(GetActorRotation().Yaw, AimDir.Rotation().Yaw, 620.f * DeltaSeconds);
					SetActorRotation(FRotator(0.f, NewYaw, 0.f));
					LeftPunchLungeDir = FRotator(0.f, NewYaw, 0.f).Vector();
				}
			}

			// Forward lunge impulse window (0.36..0.57s -> aligns 1:1 with Colab forward lunge step into 0.55s impact!)
			if (PunchAge >= 0.36f && PunchAge <= 0.58f && LeftPunchLungeMovedCM < LeftPunchLungeTotalCM)
			{
				const float TargetDist2D = IsValid(Target) ? FVector::Dist2D(GetActorLocation(), Target->GetActorLocation()) : 9999.f;
				const float SafeGap = FMath::Max(0.f, TargetDist2D - 115.f); // Stop cleanly right in front of target capsule!
				const float SpeedCM = LeftPunchLungeTotalCM / 0.21f;
				float StepCM = FMath::Min3(SpeedCM * DeltaSeconds, LeftPunchLungeTotalCM - LeftPunchLungeMovedCM, SafeGap);
				if (GetWorld())
				{
					if (const auto* ContactSub = GetWorld()->GetSubsystem<UEntityContactSubsystem>())
					{
						StepCM = ContactSub->ClampMeleeLungeDelta(this, Target, LeftPunchLungeDir, StepCM, 14.f);
					}
				}
				if (StepCM > 0.5f)
				{
					FHitResult SweepHit;
					AddActorWorldOffset(LeftPunchLungeDir * StepCM, /*bSweep=*/true, &SweepHit);
					LeftPunchLungeMovedCM += StepCM;
				}
			}
		}
	}

	// Client-only visuals: converging blue energy lines on Left Punch + molten staff charge glow + passive shield VFX (zero Dedicated Server cost!)
	if (GetNetMode() != NM_DedicatedServer)
	{
		UpdateLeftPunchChargeVFX();
		UpdateCrystalNovaFX();
		if (PassiveShieldFX)
		{
			PassiveShieldFX->SetPhaseBoost(bNovaProtected ? 1.22f : 1.0f);
			PassiveShieldFX->SetShieldState(CurrentShield, MaxShield, !Dead());
		}

		if (bVisualReady && IsValid(HeldWeapon))
		{
			float TargetCharge = 0.20f;
			if (Dead())
			{
				TargetCharge = 0.f;
			}
			else if (Motion.Action == EUnknownAction::Cast)
			{
				const float Age = FMath::Max(0.f, ServerTime() - Motion.Started);
				const float GatherT = FMath::Clamp(Age / FMath::Max(0.05f, Motion.Windup), 0.f, 1.f);
				TargetCharge = FMath::Lerp(0.35f, 1.0f, GatherT);
			}
			if (LastStaffChargeVisual < 0.f || FMath::Abs(TargetCharge - LastStaffChargeVisual) > 0.015f)
			{
				LastStaffChargeVisual = TargetCharge;
				ColdSteelStaffVisualFX::UpdateCharge(HeldWeapon, TargetCharge);
			}
		}
	}
}

void AScorchedFireMage::RefreshCustomPresentation()
{
	if (Loadout.Body.IsNone() || !GetGameInstance() || (!HasActorBegunPlay() && !IsActorBeginningPlay()))
	{
		return;
	}
	if (bVisualReady || AppearanceLoad)
	{
		return;
	}

	UColdSteelStatusModel* Catalog = GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
	if (!Catalog)
	{
		return;
	}

	FColdSteelItem StaffItem;
	StaffItem.Definition = Loadout.Weapon;
	StaffItem.Data = Catalog->ItemDefinitions().FindRef(Loadout.Weapon);
	StaffItem = ScorchedFireMageAssets::BuildModifiedFireStaff(StaffItem);

	TMap<FName, FString> ClipPaths;
	TArray<FSoftObjectPath> LoadPaths;
	LoadPaths.AddUnique(FSoftObjectPath(ScorchedFireMageAssets::BodyMeshPath));
	ScorchedFireMageAssets::ResolveClipMap(ClipPaths, LoadPaths);

	const bool bDedicated = (GetNetMode() == NM_DedicatedServer);
	if (!bDedicated)
	{
		LoadPaths.AddUnique(FSoftObjectPath(ScorchedFireMageAssets::CustomHeadMeshPath));
		LoadPaths.AddUnique(FSoftObjectPath(PavelOutfit::Robe));
		LoadPaths.AddUnique(FSoftObjectPath(ScorchedFireMageAssets::StaffGripRigPath));
		LoadPaths.AddUnique(FSoftObjectPath(ScorchedFireMageAssets::EnergyLineMeshPath));
		LoadPaths.AddUnique(FSoftObjectPath(ScorchedFireMageAssets::EnergyLineMatPath));
		{
			FArcaneGlassShieldConfig ShieldCfg;
			ShieldCfg.ShieldMaterialPath = FSoftObjectPath(ScorchedFireMageAssets::PassiveShieldMatPath);
			ShieldCfg.ShardMeshPath = FSoftObjectPath(ScorchedFireMageAssets::ShieldShardMeshPath);
			ShieldCfg.ShardMaterialPath = FSoftObjectPath(ScorchedFireMageAssets::ShieldShardMatPath);
			ShieldCfg.ImpactSoundPath = FSoftObjectPath(ScorchedFireMageAssets::LeftPunchImpactSoundPath);
			UArcaneGlassShieldComponent::GatherAssetPaths(LoadPaths, ShieldCfg);
		}
		UPavelCrystalNovaFX::GatherAssetPaths(LoadPaths);
		LoadPaths.AddUnique(FSoftObjectPath(ScorchedFireMageAssets::ShieldBreakSoundPath));
		LoadPaths.AddUnique(FSoftObjectPath(ScorchedFireMageAssets::CrystalCastSoundPath));
		LoadPaths.AddUnique(FSoftObjectPath(ScorchedFireMageAssets::CrystalSpellAttenPath));
		LoadPaths.AddUnique(FSoftObjectPath(ScorchedFireMageAssets::LeftPunchSwingSoundPath));
		LoadPaths.AddUnique(FSoftObjectPath(ScorchedFireMageAssets::LeftPunchAttenuationPath));
		LoadPaths.AddUnique(FSoftObjectPath(ScorchedFireMageAssets::LeftPunchImpactSoundPath));
		ColdSteelStaffAssembly::Gather(StaffItem, LoadPaths);
		ColdSteelStaffVisualFX::Gather(LoadPaths);
	}

	AppearanceLoad = UAssetManager::GetStreamableManager().RequestAsyncLoad(
		LoadPaths,
		FStreamableDelegate::CreateWeakLambda(this, [this, ClipPaths, StaffItem, bDedicated]()
		{
			USkeletalMeshComponent* Body = GetMesh();
			USkeletalMesh* BodyAsset = Cast<USkeletalMesh>(FSoftObjectPath(ScorchedFireMageAssets::BodyMeshPath).ResolveObject());
			if (!Body || !BodyAsset)
			{
				return;
			}

			Body->SetSkeletalMeshAsset(BodyAsset);
			Body->SetRelativeLocationAndRotation(FVector(0.f, 0.f, -102.f), FRotator(0.f, -90.f, 0.f));
			Body->SetRelativeScale3D(FVector(ModelScale));

			if (const UPhysicsAsset* Physics = Body->GetPhysicsAsset();
				Physics && Physics->FindBodyIndex(TEXT("head")) != INDEX_NONE && Physics->SkeletalBodySetups.Num() > 1 && !Dead())
			{
				GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
				if (HasAuthority())
				{
					Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
				}
				else
				{
					Body->bEnableUpdateRateOptimizations = true;
					Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
				}
			}

			Clips.Reset();
			for (const TPair<FName, FString>& Pair : ClipPaths)
			{
				if (UAnimSequence* Seq = Cast<UAnimSequence>(FSoftObjectPath(Pair.Value).ResolveObject()))
				{
					Clips.Add(Pair.Key, Seq);
				}
			}
			++ClipsRevision;
			bVisualReady = true;
			Body->SetAnimInstanceClass(UUnknownHumanoidAnimInstance::StaticClass());

			if (bDedicated)
			{
				return;
			}

			EnergyLineMesh = Cast<UStaticMesh>(FSoftObjectPath(ScorchedFireMageAssets::EnergyLineMeshPath).ResolveObject());
			EnergyLineMaterial = Cast<UMaterialInterface>(FSoftObjectPath(ScorchedFireMageAssets::EnergyLineMatPath).ResolveObject());
			ShieldBreakSound = Cast<USoundBase>(FSoftObjectPath(ScorchedFireMageAssets::ShieldBreakSoundPath).ResolveObject());
			CrystalCastSound = Cast<USoundBase>(FSoftObjectPath(ScorchedFireMageAssets::CrystalCastSoundPath).ResolveObject());
			CrystalSpellAtten = Cast<USoundAttenuation>(FSoftObjectPath(ScorchedFireMageAssets::CrystalSpellAttenPath).ResolveObject());
			LeftPunchSwingSound = Cast<USoundBase>(FSoftObjectPath(ScorchedFireMageAssets::LeftPunchSwingSoundPath).ResolveObject());
			LeftPunchAttenuation = Cast<USoundAttenuation>(FSoftObjectPath(ScorchedFireMageAssets::LeftPunchAttenuationPath).ResolveObject());
			LeftPunchImpactSound = Cast<USoundBase>(FSoftObjectPath(ScorchedFireMageAssets::LeftPunchImpactSoundPath).ResolveObject());

			if (Clothing)
			{
				Clothing->SetExternalWorldBody(Body);
				Clothing->SetBodyType(TEXT("jason"));
				Clothing->SetWorldOutfit(Loadout.Outfit);
			}

			if (USkeletalMesh* HeadAsset = Cast<USkeletalMesh>(FSoftObjectPath(ScorchedFireMageAssets::CustomHeadMeshPath).ResolveObject()))
			{
				if (!IsValid(CustomHeadMesh))
				{
					CustomHeadMesh = NewObject<USkeletalMeshComponent>(this, TEXT("ScorchedFireMageHead"));
					AddInstanceComponent(CustomHeadMesh);
					CustomHeadMesh->SetupAttachment(Body);
					CustomHeadMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
					CustomHeadMesh->SetGenerateOverlapEvents(false);
					CustomHeadMesh->SetCanEverAffectNavigation(false);
					CustomHeadMesh->SetCastShadow(true);
					CustomHeadMesh->SetVisibleInRayTracing(false);
					CustomHeadMesh->bAffectDistanceFieldLighting = false;
					CustomHeadMesh->bReceivesDecals = false;
					CustomHeadMesh->SetCullDistance(8500.f);
					CustomHeadMesh->bEnableUpdateRateOptimizations = true;
					CustomHeadMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
					CustomHeadMesh->SetBoundsScale(1.5f);
					CustomHeadMesh->RegisterComponent();
				}
				CustomHeadMesh->SetSkeletalMeshAsset(HeadAsset);
				CustomHeadMesh->SetLeaderPoseComponent(Body, true);
			}

			ImplementFingers.Reset();
			const FName RightHand(TEXT("hand_r"));
			HeldWeapon->AttachToComponent(Body, FAttachmentTransformRules::SnapToTargetNotIncludingScale, RightHand);
			const FReferenceSkeleton& BodyRef = BodyAsset->GetRefSkeleton();
			FTransform HandBind = FTransform::Identity;
			for (int32 Bone = BodyRef.FindBoneIndex(RightHand); Bone != INDEX_NONE; Bone = BodyRef.GetParentIndex(Bone))
			{
				HandBind = HandBind * BodyRef.GetRefBonePose()[Bone];
			}
			const FQuat BaseRot = HandBind.GetRotation().Inverse() * FRotator(0.f, 90.f, 0.f).Quaternion();
			ColdSteelStaffAssembly::Apply(HeldWeapon, StaffItem);
			HeldWeapon->SetCullDistance(5500.f);
			TArray<USceneComponent*> StaffKids;
			HeldWeapon->GetChildrenComponents(true, StaffKids);
			for (USceneComponent* Kid : StaffKids)
			{
				if (auto* Prim = Cast<UPrimitiveComponent>(Kid))
				{
					Prim->SetCullDistance(5500.f);
				}
			}
			HeldWeapon->SetRelativeTransform(FTransform(BaseRot, -BaseRot.RotateVector(StaffGripPose::HoldPoint())));

			if (USkeletalMesh* Rig = Cast<USkeletalMesh>(FSoftObjectPath(ScorchedFireMageAssets::StaffGripRigPath).ResolveObject()))
			{
				const FReferenceSkeleton& Source = Rig->GetRefSkeleton();
				FFPSBodyGripRig RightGrip;
				RightGrip.Initialize(Source, BodyRef, RightHand, RightHand);
				if (RightGrip.IsValid())
				{
					constexpr int32 Variant = 0;
					const StaffGripPose::FGripData& Hold = StaffGripPose::Get(Rig, RightGrip.SourceBind, Variant);
					TArray<FTransform> Pose = Hold.Local[0];
					for (int32 i = 1; i < Pose.Num(); ++i)
					{
						if (const int32 Parent = Source.GetParentIndex(i); Parent != INDEX_NONE)
						{
							Pose[i] *= Pose[Parent];
						}
					}
					TArray<FTransform> TargetPose;
					FPSBodyStaffGrip::AdaptMount(RightGrip, Variant);
					if (!FPSBodyStaffGrip::Transfer(RightGrip, Source, Pose, TargetPose, Variant))
					{
						RightGrip.Transfer(Pose, TargetPose);
					}
					for (int32 BoneIdx : RightGrip.Descendants)
					{
						ImplementFingers.Emplace(BoneIdx, TargetPose[BoneIdx].GetRotation());
					}
					HeldWeapon->SetRelativeTransform(
						FTransform(-StaffGripPose::HoldPoint()) * Hold.HandInGrip.Inverse() * RightGrip.Mount);
				}
			}
		}));
}

static FAutoConsoleCommandWithWorld CmdSpawnScorchedFireMage(
	TEXT("fps.Monster.SpawnScorchedFireMage"),
	TEXT("Spawns Boss 「侵蚀魔法师·Павел (AScorchedFireMage)」 (Lv.8 Mine Cavern Final Boss, crystal shield, six regular attacks and Crystal Nova at 75/50/25% HP) 420 cm ahead."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World)
	{
		if (!World) return;
		APlayerController* PC = World->GetFirstPlayerController();
		APawn* Pawn = PC ? PC->GetPawn() : nullptr;
		if (!Pawn || !Pawn->HasAuthority()) return;

		const FVector Fwd = FRotator(0.f, Pawn->GetActorRotation().Yaw, 0.f).Vector();
		FVector SpawnLoc = Pawn->GetActorLocation() + Fwd * 420.f;
		FHitResult Hit;
		if (World->LineTraceSingleByChannel(Hit, SpawnLoc + FVector(0, 0, 260), SpawnLoc - FVector(0, 0, 420), ECC_WorldStatic))
		{
			SpawnLoc.Z = Hit.ImpactPoint.Z + 104.f;
		}
		const FRotator FacePlayer = (Pawn->GetActorLocation() - SpawnLoc).GetSafeNormal2D().Rotation();
		FActorSpawnParameters SP;
		SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
		if (AScorchedFireMage* Boss = World->SpawnActor<AScorchedFireMage>(AScorchedFireMage::StaticClass(), SpawnLoc, FacePlayer, SP))
		{
			UE_LOG(LogTemp, Display, TEXT("[ScorchedFireMage] Spawned 「侵蚀魔法师·Павел」 Lv.%d MaxHP=%.0f MaxShield=%.0f at (%.0f, %.0f, %.0f)"),
				Boss->BossLevel, Boss->MaxHealth, Boss->MaxShield, SpawnLoc.X, SpawnLoc.Y, SpawnLoc.Z);
		}
	}));
