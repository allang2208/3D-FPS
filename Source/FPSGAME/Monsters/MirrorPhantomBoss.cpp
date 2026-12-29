#include "MirrorPhantomBoss.h"
#include "MonsterCharacterMovementComponent.h"

#include "MonsterAIController.h"
#include "MonsterCombatComponent.h"
#include "MonsterCoreStats.h"
#include "MonsterDamageBalance.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "MonsterToughnessProfiles.h"
#include "FPSCombatHealthComponent.h"
#include "UnknownHumanoidBow.h"
#include "UnknownSpellCombat.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/FPSFireMagicComponent.h"
#include "../Skills/FPSIceArmorComponent.h"
#include "../Skills/FPSLightningHasteComponent.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Weapons/GunsmithSystem.h"
#include "Components/CapsuleComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"

namespace
{
constexpr float MirrorBossHpMultiplier = 3.0f;
constexpr float MirrorBossDamageScale = 1.15f;
constexpr float MirrorSwapDurationSec = 0.45f;
constexpr double MirrorSwapCooldownSec = 3.2;
constexpr double MirrorSwapEvalIntervalSec = 0.30;

constexpr double ShadowStepCooldownSec = 7.5;
constexpr double WhirlwindCooldownSec = 9.5;
constexpr double LeapStrikeCooldownSec = 11.0;

constexpr TCHAR MirrorSmokeBurstVfxPath[] =
	TEXT("/Game/Dungeons/FacilityDetailRepair20261010/FX/NS_GlassShatter_NoMarks.NS_GlassShatter_NoMarks");

FName ExtractWeaponType(const FColdSteelItem& Item)
{
	const FString Wt = ColdSteelInventory::Text(Item, TEXT("weaponType"));
	if (!Wt.IsEmpty())
	{
		return FName(*Wt);
	}
	if (ColdSteelInventory::IsTwoHandedSword(Item)) return TEXT("twoHandedSword");
	if (ColdSteelInventory::IsTwoHandedBlunt(Item)) return TEXT("twoHandedBlunt");
	if (ColdSteelInventory::IsOneHandedBlade(Item)) return TEXT("oneHandedBlade");
	return TEXT("melee");
}
}

AMirrorPhantomBoss::AMirrorPhantomBoss()
{
	Tags.AddUnique(TEXT("Boss"));
	Tags.AddUnique(TEXT("DungeonEvent.MirrorPhantomBoss"));
}

void AMirrorPhantomBoss::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AMirrorPhantomBoss, MirrorConfig);
	DOREPLIFETIME(AMirrorPhantomBoss, ReplicatedActiveSlot);
}

void AMirrorPhantomBoss::BeginPlay()
{
	Super::BeginPlay();
	if (HasAuthority())
	{
		// If spawned standalone (e.g. via console debug command without prior ConfigureFromPlayer),
		// automatically clone the nearest/first player pawn in the world!
		if (!MirrorConfig.bConfigured)
		{
			if (UWorld* World = GetWorld())
			{
				APawn* NearestPawn = nullptr;
				double BestDistSq = TNumericLimits<double>::Max();
				const FVector SelfLoc = GetActorLocation();
				for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
				{
					APlayerController* PC = It->Get();
					APawn* Cand = IsValid(PC) ? PC->GetPawn() : nullptr;
					if (!IsValid(Cand)) continue;
					const double DSq = FVector::DistSquared(SelfLoc, Cand->GetActorLocation());
					if (DSq < BestDistSq)
					{
						BestDistSq = DSq;
						NearestPawn = Cand;
					}
				}
				if (NearestPawn)
				{
					ConfigureFromPlayer(NearestPawn);
				}
			}
		}
		// Ensure true Boss toughness bar (1000 max toughness)
		MonsterToughnessProfiles::Apply(this, EMonsterRank::Boss);
	}
	RefreshCustomPresentation();
}

void AMirrorPhantomBoss::EndPlay(const EEndPlayReason::Type Reason)
{
	DestroyActiveWeaponVisuals();
	if (PhantomPreloadHandle)
	{
		PhantomPreloadHandle->CancelHandle();
		PhantomPreloadHandle.Reset();
	}
	Super::EndPlay(Reason);
}

void AMirrorPhantomBoss::CoreStats(FMonsterCoreStats& Out) const
{
	Super::CoreStats(Out);
	Out.Level = FMath::Max(1, MirrorConfig.Level);
	Out.Rank = EMonsterRank::Boss;
	Out.ToughnessClass = (Loadout.Role == EUnknownRole::Magic)
		? EMonsterToughnessClass::Caster
		: EMonsterToughnessClass::Heavy;
}

EUnknownRole AMirrorPhantomBoss::ClassifyWeaponItem(
	const FColdSteelItem* MainItem,
	const FColdSteelItem* OffhandItem,
	UGunsmithSystem* Guns,
	bool& bOutOffhandBook)
{
	bOutOffhandBook = false;
	if (OffhandItem && !OffhandItem->Definition.IsEmpty())
	{
		const FString OffType = ColdSteelInventory::Text(*OffhandItem, TEXT("weaponType"));
		if (OffType == TEXT("spellbook") || OffhandItem->Definition.Contains(TEXT("spellbook")))
		{
			bOutOffhandBook = true;
		}
	}

	if (!MainItem || MainItem->Definition.IsEmpty())
	{
		return bOutOffhandBook ? EUnknownRole::Magic : EUnknownRole::Melee;
	}

	const FString Wt = ColdSteelInventory::Text(*MainItem, TEXT("weaponType"));
	if (Wt == TEXT("bow"))
	{
		return EUnknownRole::Bow;
	}
	if (Guns && Guns->Weapon(MainItem->Definition))
	{
		return EUnknownRole::Gun;
	}
	if (Wt == TEXT("staff") || Wt == TEXT("spellbook"))
	{
		return EUnknownRole::Magic;
	}
	return EUnknownRole::Melee;
}

void AMirrorPhantomBoss::BuildFallbackShadowSlot(FMirrorPhantomWeaponSlot& OutSlot) const
{
	OutSlot = FMirrorPhantomWeaponSlot{};
	OutSlot.bValid = true;
	OutSlot.Role = EUnknownRole::Melee;
	OutSlot.WeaponDef = TEXT("ue_kukri");
	OutSlot.WeaponType = TEXT("oneHandedBlade");
	OutSlot.bShadowUnarmed = true;
}

bool AMirrorPhantomBoss::ConfigureFromPlayer(APawn* SourcePlayer)
{
	if (!HasAuthority() || !IsValid(SourcePlayer) || !GetGameInstance())
	{
		return false;
	}

	UColdSteelStatusModel* SourceModel = ColdSteelAuthority::ForPawn(SourcePlayer);
	if (!SourceModel)
	{
		SourceModel = GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
	}
	auto* Catalog = GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
	auto* Guns = GetGameInstance()->GetSubsystem<UGunsmithSystem>();
	if (!SourceModel || !Catalog)
	{
		return false;
	}

	SourceModel->SyncRuntime();
	const FColdSteelProfile PlayerProfile = SourceModel->Snapshot();

	// 1) Mirror exact player identity, body type (Jason/Kaitlin), face morphs, hairstyle & 5-piece outfit!
	MirrorConfig = FMirrorPhantomConfig{};
	MirrorConfig.bConfigured = true;
	MirrorConfig.Level = FMath::Max(1, PlayerProfile.Level);

	const UFPSPlayerBodyComponent* PlayerBody = SourcePlayer->FindComponentByClass<UFPSPlayerBodyComponent>();
	MirrorConfig.Body = (PlayerBody && !PlayerBody->GetBodyType().IsNone())
		? PlayerBody->GetBodyType()
		: (!PlayerProfile.PlayerHeadId.IsNone() ? PlayerProfile.PlayerHeadId : FName(TEXT("jason")));
	MirrorConfig.HeadId = !PlayerProfile.PlayerHeadId.IsNone() ? PlayerProfile.PlayerHeadId : MirrorConfig.Body;
	MirrorConfig.HairId = PlayerProfile.PlayerHairId;
	MirrorConfig.Face = PlayerBody ? PlayerBody->GetFaceCustomization() : PlayerProfile.PlayerFaceCustomization;

	// Copy player's live 5 armor/outfit slots (Helmet=1, Gloves=3, Chest=7, Boots=13, Pants=15)
	static constexpr int32 ArmorCells[] = { 1, 3, 7, 13, 15 };
	for (int32 CellIdx : ArmorCells)
	{
		if (const FColdSteelItem* Armor = SourceModel->Equipped(CellIdx); Armor && !Armor->Definition.IsEmpty())
		{
			FFPSBodyOutfitSlot& OutSlot = MirrorConfig.Outfit.AddDefaulted_GetRef();
			OutSlot.Slot = CellIdx;
			OutSlot.Definition = FName(*Armor->Definition);
		}
	}

	// 2) Exact 3x player MaxHealth!
	float LivePlayerMaxHp = static_cast<float>(SourceModel->Derived(TEXT("maxHp")));
	if (const UFPSCombatHealthComponent* PlayerHealth = SourcePlayer->FindComponentByClass<UFPSCombatHealthComponent>())
	{
		LivePlayerMaxHp = FMath::Max(LivePlayerMaxHp, PlayerHealth->MaxHealth);
	}
	MirrorConfig.BossMaxHealth = FMath::Max(300.f, FMath::RoundToFloat(LivePlayerMaxHp * MirrorBossHpMultiplier));

	// 3) Inspect BOTH of the player's equipped weapon bars: Slot 1 (Cell 6 + 8) and Slot 2 (Cell 9 + 11)
	auto ExtractSlot = [&](int32 MainCell, int32 OffCell, FMirrorPhantomWeaponSlot& OutSlot)
	{
		OutSlot = FMirrorPhantomWeaponSlot{};
		const FColdSteelItem* MainItem = SourceModel->Equipped(MainCell);
		const FColdSteelItem* OffItem = SourceModel->Equipped(OffCell);
		if ((!MainItem || MainItem->Definition.IsEmpty()) && (!OffItem || OffItem->Definition.IsEmpty()))
		{
			return;
		}
		OutSlot.bValid = true;
		OutSlot.Role = ClassifyWeaponItem(MainItem, OffItem, Guns, OutSlot.bHasOffhandSpellbook);
		if (MainItem && !MainItem->Definition.IsEmpty())
		{
			OutSlot.WeaponDef = MainItem->Definition;
			OutSlot.WeaponData = MainItem->Data;
			OutSlot.WeaponType = ExtractWeaponType(*MainItem);
		}
		if (OffItem && !OffItem->Definition.IsEmpty())
		{
			OutSlot.OffhandDef = OffItem->Definition;
			OutSlot.OffhandData = OffItem->Data;
			if (OutSlot.WeaponDef.IsEmpty() && OutSlot.bHasOffhandSpellbook)
			{
				// Offhand spellbook without staff -> use a shadow staff carrier so cast animations work cleanly
				OutSlot.WeaponDef = TEXT("ue_wooden_staff");
				OutSlot.WeaponType = TEXT("staff");
			}
		}
	};

	FMirrorPhantomWeaponSlot RawSlotA, RawSlotB;
	ExtractSlot(6, 8, RawSlotA);
	ExtractSlot(9, 11, RawSlotB);

	int32 InitialSlot = 0;
	if (RawSlotA.bValid && RawSlotB.bValid)
	{
		MirrorConfig.Slot0 = RawSlotA;
		MirrorConfig.Slot1 = RawSlotB;
		MirrorConfig.SlotCount = 2;
		InitialSlot = (PlayerProfile.ActiveWeaponSlot == 9) ? 1 : 0;
	}
	else if (RawSlotA.bValid)
	{
		MirrorConfig.Slot0 = RawSlotA;
		MirrorConfig.SlotCount = 1;
		InitialSlot = 0;
	}
	else if (RawSlotB.bValid)
	{
		MirrorConfig.Slot0 = RawSlotB;
		MirrorConfig.SlotCount = 1;
		InitialSlot = 0;
	}
	else
	{
		// Completely unarmed player -> shadow blade fallback so the Boss still fights fiercely!
		BuildFallbackShadowSlot(MirrorConfig.Slot0);
		MirrorConfig.SlotCount = 1;
		InitialSlot = 0;
	}

	// 4) Clone TWO independent UColdSteelStatusModel instances from the player's real profile
	//    (preserves all player attributes, armor set bonuses, weapon enhancements, gunsmith parts, skills & specs!)
	auto BuildClonedSheet = [&](int32 SlotIdx, int32 TargetMainCell, int32 TargetOffCell) -> UColdSteelStatusModel*
	{
		const FMirrorPhantomWeaponSlot& S = MirrorConfig.GetSlot(SlotIdx);
		if (!S.bValid)
		{
			return nullptr;
		}
		FColdSteelProfile Cloned = PlayerProfile;
		Cloned.Name = TEXT("镜中虚影");
		Cloned.ActiveProductionTool.Reset();
		Cloned.ActiveWeaponSlot = TargetMainCell;

		// Ensure the slot's main/offhand items exist at TargetMainCell / TargetOffCell (e.g. if remapped from Slot B or fallback)
		auto EnsureItemAtCell = [&](int32 Cell, const FString& Def, const FString& Data)
		{
			if (Def.IsEmpty()) return;
			const bool bAlreadyHas = Cloned.Items.ContainsByPredicate([&](const FColdSteelItem& It)
			{
				return It.Place == 1 && It.Cell == Cell && It.Definition == Def;
			});
			if (!bAlreadyHas)
			{
				Cloned.Items.RemoveAll([Cell](const FColdSteelItem& It) { return It.Place == 1 && It.Cell == Cell; });
				FColdSteelItem NewIt = Catalog->CreateItem(Def);
				if (!Data.IsEmpty()) NewIt.Data = Data;
				NewIt.Place = 1;
				NewIt.Cell = Cell;
				Cloned.Items.Add(MoveTemp(NewIt));
			}
		};
		EnsureItemAtCell(TargetMainCell, S.WeaponDef, S.WeaponData);
		EnsureItemAtCell(TargetOffCell, S.OffhandDef, S.OffhandData);

		// Refill firearm magazine to full on spawn so Boss enters combat ready to shoot
		for (FColdSteelItem& It : Cloned.Items)
		{
			if (It.Place == 1 && It.Cell == TargetMainCell && Guns && Guns->Weapon(It.Definition))
			{
				const auto Parts = Guns->Installed(It);
				const auto GunStats = Guns->CalculateItem(It, Parts);
				It.Magazine = FMath::Max(1, GunStats.Capacity);
			}
		}

		// If single-slot Bow with no Slot 2, add shadow dual-blade backup in Cell 9/11 for close defense
		if (MirrorConfig.SlotCount == 1 && S.Role == EUnknownRole::Bow)
		{
			Loadout.BackupBlade = TEXT("ue_kukri");
			for (int32 BackupCell : { 9, 11 })
			{
				Cloned.Items.RemoveAll([BackupCell](const FColdSteelItem& It) { return It.Place == 1 && It.Cell == BackupCell; });
				FColdSteelItem Blade = Catalog->CreateItem(Loadout.BackupBlade);
				if (!Blade.Data.IsEmpty())
				{
					Blade.Place = 1;
					Blade.Cell = BackupCell;
					Cloned.Items.Add(MoveTemp(Blade));
				}
			}
		}

		ColdSteelSkills::Migrate(Cloned);
		return Catalog->CreateEquipmentModel(Cloned);
	};

	const bool bSingleWasB = (!RawSlotA.bValid && RawSlotB.bValid);
	SlotSheets[0] = BuildClonedSheet(0, bSingleWasB ? 9 : 6, bSingleWasB ? 11 : 8);
	if (MirrorConfig.SlotCount == 2)
	{
		SlotSheets[1] = BuildClonedSheet(1, 9, 11);
	}
	if (!SlotSheets[0])
	{
		return false;
	}

	// Read player's learned martial skills & learned combat spells (covering both Skills map & SkillTree LearnedSkills)
	TMap<FName, int32> LearnedSpells;
	for (const auto& Pair : PlayerProfile.Skills)
	{
		if (Pair.Value.Level > 0)
		{
			LearnedSpells.Add(Pair.Key, Pair.Value.Level);
		}
	}
	for (const FName& SkillId : PlayerProfile.LearnedSkills)
	{
		if (!SkillId.IsNone() && LearnedSpells.FindRef(SkillId) <= 0)
		{
			LearnedSpells.Add(SkillId, 1);
		}
	}
	const bool bPlayerLearnedAnyMartial =
		LearnedSpells.FindRef(TEXT("shadowStepSlash")) > 0
		|| LearnedSpells.FindRef(TEXT("dashAttack")) > 0
		|| LearnedSpells.FindRef(TEXT("whirlwind")) > 0
		|| LearnedSpells.FindRef(TEXT("leapStrike")) > 0
		|| LearnedSpells.FindRef(TEXT("chainSlash")) > 0;

	bKnowsShadowStep = !bPlayerLearnedAnyMartial
		|| LearnedSpells.FindRef(TEXT("shadowStepSlash")) > 0
		|| LearnedSpells.FindRef(TEXT("dashAttack")) > 0;
	bKnowsWhirlwind = !bPlayerLearnedAnyMartial
		|| LearnedSpells.FindRef(TEXT("whirlwind")) > 0
		|| LearnedSpells.FindRef(TEXT("chainSlash")) > 0;
	bKnowsLeapStrike = LearnedSpells.FindRef(TEXT("leapStrike")) > 0;

	// Prepare Magic spellbook if EITHER slot is Magic OR carries an offhand spellbook!
	for (int32 s = 0; s < MirrorConfig.SlotCount; ++s)
	{
		const FMirrorPhantomWeaponSlot& S = MirrorConfig.GetSlot(s);
		if (SlotSheets[s] && (S.Role == EUnknownRole::Magic || S.bHasOffhandSpellbook))
		{
			PrepareMagicForSheet(SlotSheets[s], &LearnedSpells);
			break;
		}
	}

	// Prepare Bow archery state if EITHER slot is a Bow!
	for (int32 s = 0; s < MirrorConfig.SlotCount; ++s)
	{
		const FMirrorPhantomWeaponSlot& S = MirrorConfig.GetSlot(s);
		if (SlotSheets[s] && S.Role == EUnknownRole::Bow)
		{
			BowSheet = SlotSheets[s];
			if (MirrorConfig.SlotCount == 1)
			{
				FColdSteelProfile BladeProf = SlotSheets[s]->Snapshot();
				BladeProf.ActiveWeaponSlot = 9;
				BladeSheet = Catalog->CreateEquipmentModel(BladeProf);
			}
			PrepareArchery();
			break;
		}
	}

	// Sync shared AUnknownHumanoid Loadout fields & activate player's current weapon slot
	Loadout.Level = MirrorConfig.Level;
	Loadout.Body = MirrorConfig.Body;
	Loadout.Outfit = MirrorConfig.Outfit;
	SwitchToLoadoutSlot(InitialSlot, /*bPlaySwapAction=*/false);

	// Set exact 3x player HP & full Boss toughness
	MaxHealth = MirrorConfig.BossMaxHealth;
	Health = MaxHealth;
	MonsterToughnessProfiles::Apply(this, EMonsterRank::Boss);

	ForceNetUpdate();
	RefreshCustomPresentation();
	return true;
}

void AMirrorPhantomBoss::OnStatsCached()
{
	if (!MirrorConfig.bConfigured)
	{
		return;
	}
	// Preserve exact 3x player Boss MaxHealth across weapon swaps & apply Boss-tier damage tuning
	const float PrevMax = MaxHealth;
	MaxHealth = MirrorConfig.BossMaxHealth;
	if (PrevMax <= 1.f)
	{
		Health = MaxHealth;
	}
	else
	{
		Health = FMath::Clamp(Health, 1.f, MaxHealth);
	}
	if (Loadout.Role != EUnknownRole::Magic)
	{
		WeaponDamage = WeaponDamage.Scaled(MirrorBossDamageScale);
	}
	// Restore saved magazine for the newly activated Gun slot so swapping doesn't give infinite instant reloads!
	if (Loadout.Role == EUnknownRole::Gun && Capacity > 0)
	{
		const int32 SavedMag = SavedSlotMagazines[FMath::Clamp(MirrorConfig.ActiveSlot, 0, 1)];
		if (SavedMag >= 0)
		{
			Magazine = FMath::Clamp(SavedMag, 0, Capacity);
		}
		else
		{
			Magazine = Capacity;
			SavedSlotMagazines[FMath::Clamp(MirrorConfig.ActiveSlot, 0, 1)] = Magazine;
		}
	}
}

bool AMirrorPhantomBoss::SwitchToLoadoutSlot(int32 NewSlot, bool bPlaySwapAction)
{
	if (!HasAuthority() || NewSlot < 0 || NewSlot >= MirrorConfig.SlotCount)
	{
		return false;
	}
	UColdSteelStatusModel* NextSheet = SlotSheets[NewSlot];
	if (!NextSheet || !NextSheet->Equipped())
	{
		return false;
	}

	// Persist current firearm magazine before leaving the current slot
	if (Loadout.Role == EUnknownRole::Gun && MirrorConfig.ActiveSlot >= 0 && MirrorConfig.ActiveSlot < 2)
	{
		SavedSlotMagazines[MirrorConfig.ActiveSlot] = Magazine;
	}

	const float SavedHealth = Health;
	const float SavedStamina = Stamina;

	CancelRangedAction();
	ActiveMartialSkill = EMirrorMartialSkill::None;
	bLeapImpactPending = false;
	WhirlwindTicksLeft = 0;
	bBowBlades = false;

	MirrorConfig.ActiveSlot = NewSlot;
	ReplicatedActiveSlot = NewSlot;

	const FMirrorPhantomWeaponSlot& S = MirrorConfig.GetSlot(NewSlot);
	Loadout.Role = S.Role;
	Loadout.Weapon = S.WeaponDef;
	Loadout.Offhand = S.OffhandDef;
	Sheet = NextSheet;

	CacheStats();

	if (SavedHealth > 1.f)
	{
		Health = FMath::Min(SavedHealth, MaxHealth);
	}
	if (SavedStamina > 0.f)
	{
		Stamina = FMath::Min(SavedStamina, MaxStamina);
	}

	// Reset ranged cover plan cleanly on role change so Melee doesn't stay stuck in SeekCover
	bHasCover = false;
	Position = EUnknownPosition::Open;
	BypassUntil = 0.0;
	NextReposition = 0.0;
	bRetreating = false;

	const double Now = ServerTime();
	NextSwapAllowedAt = Now + MirrorSwapCooldownSec;

	if (bPlaySwapAction)
	{
		SetAction(EUnknownAction::SwapWeapon, MirrorSwapDurationSec);
		NextAttack = Now + MirrorSwapDurationSec + 0.12;
	}

	ForceNetUpdate();
	RebuildActiveWeaponPresentation();
	return true;
}

float AMirrorPhantomBoss::ScoreWeaponSlotForSituation(int32 SlotIdx, float Distance, bool bVisible, float ClosingSpeed) const
{
	const FMirrorPhantomWeaponSlot& S = MirrorConfig.GetSlot(SlotIdx);
	if (!S.bValid)
	{
		return -100.f;
	}

	const float EffectiveDist = FMath::Max(0.f, Distance - FMath::Max(0.f, ClosingSpeed) * 0.40f);
	float Score = 0.f;

	switch (S.Role)
	{
	case EUnknownRole::Melee:
		if (EffectiveDist < 340.f) Score += 3.2f;
		else if (EffectiveDist < 560.f) Score += 1.6f;
		else if (EffectiveDist < 850.f) Score += 0.2f;
		else Score -= 1.8f;
		if (!bVisible && Distance < 500.f) Score += 0.8f;
		break;

	case EUnknownRole::Gun:
	{
		const int32 Mag = (SlotIdx == MirrorConfig.ActiveSlot) ? Magazine : SavedSlotMagazines[SlotIdx];
		const bool bEmptyMag = (Mag == 0);
		if (S.WeaponType == TEXT("shotgun"))
		{
			if (EffectiveDist < 220.f) Score += 2.2f;
			else if (EffectiveDist <= 780.f) Score += 2.9f;
			else if (EffectiveDist <= 1150.f) Score += 0.6f;
			else Score -= 1.6f;
		}
		else if (S.WeaponType == TEXT("sniper"))
		{
			if (EffectiveDist >= 680.f && bVisible) Score += 3.1f;
			else if (EffectiveDist >= 420.f) Score += 1.5f;
			else Score -= 2.0f;
		}
		else if (S.WeaponType == TEXT("pistol"))
		{
			if (EffectiveDist >= 200.f && EffectiveDist <= 1350.f) Score += 2.3f;
			else Score += 0.8f;
		}
		else // rifle / machineGun
		{
			if (EffectiveDist >= 360.f && EffectiveDist <= 2200.f) Score += 2.7f;
			else if (EffectiveDist < 360.f) Score += 0.5f;
			else Score += 1.4f;
		}
		// Tactical anti-reload-in-face penalty: if magazine is empty and player is rushing close, strongly prefer swapping!
		if (bEmptyMag && EffectiveDist < 420.f)
		{
			Score -= 2.8f;
		}
		if (!bVisible)
		{
			Score -= 0.7f;
		}
		break;
	}

	case EUnknownRole::Bow:
		if (EffectiveDist >= 560.f && EffectiveDist <= 2600.f && bVisible) Score += 2.8f;
		else if (EffectiveDist >= 380.f) Score += 1.1f;
		else Score -= 2.6f; // Rushed inside 380 cm -> swap to secondary close-quarters weapon!
		break;

	case EUnknownRole::Magic:
	{
		// Urgent self-heal trigger when Boss drops below 65% HP and HolyLight is ready!
		if (Health < MaxHealth * 0.65f && HasReadySelfHealMagic())
		{
			Score += 4.2f;
		}
		if (HasReadyOffensiveMagic(EffectiveDist))
		{
			if (EffectiveDist >= 360.f && EffectiveDist <= 1900.f) Score += 2.7f;
			else if (EffectiveDist < 360.f) Score += 1.2f;
			else Score += 1.0f;
		}
		else
		{
			// All combat spells on cooldown -> swap to weapon slot!
			Score -= 1.8f;
		}
		break;
	}
	}

	return Score;
}

void AMirrorPhantomBoss::EvaluateMirrorWeaponSwap(APawn* Target, bool bVisible)
{
	if (!HasAuthority() || Dead() || Controlled() || MirrorConfig.SlotCount < 2 || !IsValid(Target))
	{
		return;
	}
	const double Now = ServerTime();
	if (Now < NextSwapEvalAt || Now < NextSwapAllowedAt)
	{
		return;
	}
	NextSwapEvalAt = Now + MirrorSwapEvalIntervalSec;

	// Do not interrupt an active martial skill or an in-progress weapon swap
	if (ActiveMartialSkill != EMirrorMartialSkill::None || Motion.Action == EUnknownAction::SwapWeapon)
	{
		return;
	}
	// Avoid interrupting mid-swing or mid-cast unless emergency close rush during slow bow draw / reload
	const bool bInterruptible = !Busy()
		|| Motion.Action == EUnknownAction::Reload
		|| Motion.Action == EUnknownAction::DrawBow;
	if (!bInterruptible)
	{
		return;
	}

	const FVector Relative = Target->GetActorLocation() - GetActorLocation();
	const float Dist = Relative.Size2D();
	const float Closing = bVisible
		? -FVector::DotProduct(Target->GetVelocity() - GetVelocity(), Relative.GetSafeNormal2D())
		: 0.f;

	const int32 CurSlot = MirrorConfig.ActiveSlot;
	const int32 AltSlot = (CurSlot == 0) ? 1 : 0;
	const float CurScore = ScoreWeaponSlotForSituation(CurSlot, Dist, bVisible, Closing);
	const float AltScore = ScoreWeaponSlotForSituation(AltSlot, Dist, bVisible, Closing);

	// Require clear hysteresis (+1.10) so the Boss swaps decisively instead of oscillating
	if (AltScore >= CurScore + 1.10f)
	{
		SwitchToLoadoutSlot(AltSlot, /*bPlaySwapAction=*/true);
	}
}

void AMirrorPhantomBoss::UpdateTactics(APawn* Target, bool bVisible, FVector LastKnown)
{
	EvaluateMirrorWeaponSwap(Target, bVisible);
	Super::UpdateTactics(Target, bVisible, LastKnown);
}

void AMirrorPhantomBoss::Pursue(AMonsterAIController& AI, APawn* Visible, FVector LastKnown)
{
	if (ActiveMartialSkill != EMirrorMartialSkill::None)
	{
		// Active Boss martial skill owns velocity/trajectory briefly
		return;
	}
	Super::Pursue(AI, Visible, LastKnown);
}

bool AMirrorPhantomBoss::CanUseMirrorMartialSkill(APawn* Target, EMirrorMartialSkill& OutSkill) const
{
	OutSkill = EMirrorMartialSkill::None;
	if (!IsValid(Target) || Dead() || Controlled() || Busy() || ActiveMartialSkill != EMirrorMartialSkill::None)
	{
		return false;
	}
	if (Loadout.Role != EUnknownRole::Melee && !bBowBlades)
	{
		return false;
	}
	const double Now = ServerTime();
	const float Dist = FVector::Dist2D(GetActorLocation(), Target->GetActorLocation());
	const float DeltaZ = FMath::Abs(Target->GetActorLocation().Z - GetActorLocation().Z);
	if (DeltaZ > 150.f)
	{
		return false;
	}

	// 1) Whirlwind at close range (< 260 cm)
	if (bKnowsWhirlwind && Now >= WhirlwindReadyAt && Dist <= 260.f && Stamina >= 18.f)
	{
		OutSkill = EMirrorMartialSkill::Whirlwind;
		return true;
	}
	// 2) Shadow Step Slash gap-closer (280..680 cm, clear LOS)
	if (bKnowsShadowStep && Now >= ShadowStepReadyAt && Dist >= 270.f && Dist <= 680.f && Stamina >= 20.f
		&& HasFiringLane(AimOrigin(), *Target, Target->GetActorLocation()))
	{
		OutSkill = EMirrorMartialSkill::ShadowStepSlash;
		return true;
	}
	// 3) Leap Strike heavy slam (310..720 cm, clear LOS)
	if (bKnowsLeapStrike && Now >= LeapStrikeReadyAt && Dist >= 310.f && Dist <= 720.f && Stamina >= 24.f
		&& HasFiringLane(AimOrigin(), *Target, Target->GetActorLocation()))
	{
		OutSkill = EMirrorMartialSkill::LeapStrike;
		return true;
	}
	return false;
}

bool AMirrorPhantomBoss::CanAttack(APawn* Target) const
{
	if (ActiveMartialSkill != EMirrorMartialSkill::None)
	{
		return false;
	}
	EMirrorMartialSkill ReadySkill = EMirrorMartialSkill::None;
	if (CanUseMirrorMartialSkill(Target, ReadySkill) && FacingTarget(*Target))
	{
		return true;
	}
	// Hybrid spellsword / pistol+spellbook: allow weaving a learned offhand spell at mid-range when ready!
	const FMirrorPhantomWeaponSlot& CurSlot = MirrorConfig.GetSlot(MirrorConfig.ActiveSlot);
	if (CurSlot.bHasOffhandSpellbook && Loadout.Role != EUnknownRole::Magic
		&& Spellbook && !Busy() && !Controlled() && IsValid(Target)
		&& ServerTime() >= HybridSpellReadyAt && ServerTime() >= NextAttack && FacingTarget(*Target))
	{
		const float Dist = FVector::Dist2D(GetActorLocation(), Target->GetActorLocation());
		if (Dist >= 260.f && Dist <= 1500.f && HasReadyOffensiveMagic(Dist)
			&& HasFiringLane(AimOrigin(), *Target, Target->GetActorLocation()))
		{
			return true;
		}
	}
	return Super::CanAttack(Target);
}

bool AMirrorPhantomBoss::StartMirrorMartialSkill(APawn* Target, EMirrorMartialSkill Skill)
{
	if (!HasAuthority() || !IsValid(Target) || Skill == EMirrorMartialSkill::None)
	{
		return false;
	}
	const double Now = ServerTime();
	AttackTarget = Target;
	ActiveMartialSkill = Skill;
	MartialSkillStartedAt = Now;

	const FVector ToTarget = (Target->GetActorLocation() - GetActorLocation()).GetSafeNormal2D(UE_SMALL_NUMBER, GetActorForwardVector());
	SetActorRotation(FRotator(0.f, ToTarget.Rotation().Yaw, 0.f));

	if (Skill == EMirrorMartialSkill::ShadowStepSlash)
	{
		ShadowStepReadyAt = Now + ShadowStepCooldownSec;
		Stamina = FMath::Max(0.f, Stamina - 20.f);
		const float DashDur = FMath::Max(0.62f, AttackSeconds);
		MartialSkillEndsAt = Now + DashDur;
		SetAction(EUnknownAction::Swing, DashDur);
		Motion.Windup = 0.28f;
		ContactAt = Motion.Started + Motion.Windup;
		bPendingContact = true;

		// Rapid shadow-step lunge closing distance cleanly while respecting floor collision
		const float Dist = FVector::Dist2D(GetActorLocation(), Target->GetActorLocation());
		const float LaunchSpeed = FMath::Clamp(Dist * 2.4f, 680.f, 1320.f);
		UMonsterCharacterMovementComponent::GuardTravel(this, .75f, true);
		LaunchCharacter(ToTarget * LaunchSpeed + FVector(0.f, 0.f, 95.f), true, false);
		MulticastMirrorSkillCue(Skill, GetActorLocation());
		MulticastMeleeSound(false, AimOrigin());
		return true;
	}

	if (Skill == EMirrorMartialSkill::Whirlwind)
	{
		WhirlwindReadyAt = Now + WhirlwindCooldownSec;
		Stamina = FMath::Max(0.f, Stamina - 18.f);
		const float SpinDur = 0.90f;
		MartialSkillEndsAt = Now + SpinDur;
		WhirlwindTicksLeft = 3;
		NextWhirlwindTickAt = Now + 0.18;
		SetAction(EUnknownAction::Swing, SpinDur);
		Motion.Windup = 0.18f;
		bPendingContact = false; // Handled by 3-pulse 360-deg whirlwind ticks!
		MulticastMirrorSkillCue(Skill, GetActorLocation());
		MulticastMeleeSound(false, AimOrigin());
		return true;
	}

	if (Skill == EMirrorMartialSkill::LeapStrike)
	{
		LeapStrikeReadyAt = Now + LeapStrikeCooldownSec;
		Stamina = FMath::Max(0.f, Stamina - 24.f);
		const float LeapDur = 0.92f;
		MartialSkillEndsAt = Now + LeapDur;
		bLeapImpactPending = true;
		LeapTargetLoc = Target->GetActorLocation() + Target->GetVelocity() * FVector(1.f, 1.f, 0.f) * 0.35f;
		SetAction(EUnknownAction::Swing, LeapDur);
		Motion.Windup = 0.56f;
		bPendingContact = false;

		const float Dist = FVector::Dist2D(GetActorLocation(), LeapTargetLoc);
		const float HorizSpeed = FMath::Clamp(Dist / 0.54f, 450.f, 1180.f);
		UMonsterCharacterMovementComponent::GuardTravel(this, 1.35f, true);
		LaunchCharacter(ToTarget * HorizSpeed + FVector(0.f, 0.f, 420.f), true, true);
		MulticastMirrorSkillCue(Skill, GetActorLocation());
		MulticastMeleeSound(false, AimOrigin());
		return true;
	}

	ActiveMartialSkill = EMirrorMartialSkill::None;
	return false;
}

bool AMirrorPhantomBoss::StartAttack(APawn* Target)
{
	if (!HasAuthority() || !IsValid(Target))
	{
		return false;
	}
	EMirrorMartialSkill ReadySkill = EMirrorMartialSkill::None;
	if (CanUseMirrorMartialSkill(Target, ReadySkill) && FacingTarget(*Target))
	{
		return StartMirrorMartialSkill(Target, ReadySkill);
	}
	const FMirrorPhantomWeaponSlot& CurSlot = MirrorConfig.GetSlot(MirrorConfig.ActiveSlot);
	if (CurSlot.bHasOffhandSpellbook && Loadout.Role != EUnknownRole::Magic
		&& Spellbook && !Busy() && !Controlled()
		&& ServerTime() >= HybridSpellReadyAt && ServerTime() >= NextAttack && FacingTarget(*Target))
	{
		const float Dist = FVector::Dist2D(GetActorLocation(), Target->GetActorLocation());
		if (Dist >= 260.f && Dist <= 1500.f && HasReadyOffensiveMagic(Dist)
			&& HasFiringLane(AimOrigin(), *Target, Target->GetActorLocation()))
		{
			SelectMagic(Dist, true);
			if (HasChosenMagic())
			{
				HybridSpellReadyAt = ServerTime() + 6.0;
				AttackTarget = Target;
				StartMagicAttack();
				bPendingContact = true;
				return true;
			}
		}
	}
	return Super::StartAttack(Target);
}

void AMirrorPhantomBoss::ExecuteWhirlwindPulse()
{
	if (!HasAuthority() || Dead())
	{
		return;
	}
	const FVector Origin = GetActorLocation();
	constexpr float WhirlwindRadiusCm = 265.f;
	TArray<APawn*> Victims;
	MonsterTargeting::GatherAreaOpponents(GetWorld(), Origin, WhirlwindRadiusCm, Victims);
	const float PulseBaseDmg = FMath::Max(12.f, WeaponDamage.Total() * 0.65f);
	for (APawn* Victim : Victims)
	{
		if (Dead() || Controlled()) break;
		if (!UnknownSpell::IsTarget(this, Victim))
		{
			continue;
		}
		const APawn* Body = MonsterTargeting::ContactBody(Victim);
		float BodyR = 0.f, BodyHalfH = 0.f;
		if (Body) Body->GetSimpleCollisionCylinder(BodyR, BodyHalfH);
		const FVector BodyLoc = Body ? Body->GetActorLocation() : Victim->GetActorLocation();
		if (FMath::Abs(BodyLoc.Z - Origin.Z) > 160.f)
		{
			continue;
		}
		if (FMath::Max(0.f, float(FVector::Dist2D(Origin, BodyLoc)) - BodyR) > WhirlwindRadiusCm)
		{
			continue;
		}
		if (!MonsterSpellAim::ClearSegment(this, Victim, AimOrigin(), BodyLoc + FVector(0.f, 0.f, 20.f)))
		{
			continue;
		}
		const FVector Dir = (Victim->GetActorLocation() - GetActorLocation()).GetSafeNormal();
		FHitResult Hit;
		Hit.ImpactPoint = Victim->GetActorLocation();
		Hit.Location = Victim->GetActorLocation();
		Hit.Normal = -Dir;
		const float Dmg = RollDamage(Victim, PulseBaseDmg, FMath::FRand() * 100.f, false, CriticalBonus);
		UGameplayStatics::ApplyPointDamage(Victim, Dmg, Dir, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());
		MulticastMeleeSound(true, Hit.ImpactPoint);
	}
}

void AMirrorPhantomBoss::ExecuteLeapStrikeImpact()
{
	if (!HasAuthority() || Dead())
	{
		return;
	}
	const FVector Origin = GetActorLocation();
	constexpr float LeapImpactRadiusCm = 255.f;
	MulticastMirrorSkillCue(EMirrorMartialSkill::LeapStrike, Origin);
	TArray<APawn*> Victims;
	MonsterTargeting::GatherAreaOpponents(GetWorld(), Origin, LeapImpactRadiusCm, Victims);
	const float SlamBaseDmg = FMath::Max(20.f, WeaponDamage.Total() * 1.65f);
	for (APawn* Victim : Victims)
	{
		if (Dead() || Controlled()) break;
		if (!UnknownSpell::IsTarget(this, Victim))
		{
			continue;
		}
		const APawn* Body = MonsterTargeting::ContactBody(Victim);
		float BodyR = 0.f, BodyHalfH = 0.f;
		if (Body) Body->GetSimpleCollisionCylinder(BodyR, BodyHalfH);
		const FVector BodyLoc = Body ? Body->GetActorLocation() : Victim->GetActorLocation();
		if (FMath::Abs(BodyLoc.Z - Origin.Z) > 165.f)
		{
			continue;
		}
		if (FMath::Max(0.f, float(FVector::Dist2D(Origin, BodyLoc)) - BodyR) > LeapImpactRadiusCm)
		{
			continue;
		}
		if (!MonsterSpellAim::ClearSegment(this, Victim, AimOrigin(), BodyLoc + FVector(0.f, 0.f, 20.f)))
		{
			continue;
		}
		const FVector Dir = (Victim->GetActorLocation() - GetActorLocation()).GetSafeNormal();
		FHitResult Hit;
		Hit.ImpactPoint = Victim->GetActorLocation();
		Hit.Location = Victim->GetActorLocation();
		Hit.Normal = FVector::UpVector;
		const float Dmg = RollDamage(Victim, SlamBaseDmg, FMath::FRand() * 100.f, false, CriticalBonus);
		UGameplayStatics::ApplyPointDamage(Victim, Dmg, Dir, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());
		MulticastMeleeSound(true, Hit.ImpactPoint);
	}
}

void AMirrorPhantomBoss::TickMirrorMartialSkill(float DeltaSeconds)
{
	if (!HasAuthority() || ActiveMartialSkill == EMirrorMartialSkill::None)
	{
		return;
	}
	if (Dead() || Controlled())
	{
		ActiveMartialSkill = EMirrorMartialSkill::None;
		WhirlwindTicksLeft = 0;
		bLeapImpactPending = false;
		return;
	}

	const double Now = ServerTime();
	if (ActiveMartialSkill == EMirrorMartialSkill::Whirlwind)
	{
		// Smooth dramatic 360-deg shadow whirlwind spin
		AddActorWorldRotation(FRotator(0.f, 720.f * DeltaSeconds, 0.f));
		if (WhirlwindTicksLeft > 0 && Now >= NextWhirlwindTickAt)
		{
			ExecuteWhirlwindPulse();
			--WhirlwindTicksLeft;
			NextWhirlwindTickAt = Now + 0.25;
		}
	}
	else if (ActiveMartialSkill == EMirrorMartialSkill::LeapStrike && bLeapImpactPending)
	{
		const bool bLanded = GetCharacterMovement() && !GetCharacterMovement()->IsFalling() && (Now - MartialSkillStartedAt >= 0.25);
		if (bLanded)
		{
			bLeapImpactPending = false;
			ExecuteLeapStrikeImpact();
		}
		else if (Now >= MartialSkillStartedAt + 0.56)
		{
			// Still airborne past timeout (e.g. deflected off ledge) — cancel cleanly instead of slamming mid-air.
			bLeapImpactPending = false;
		}
	}

	if (Now >= MartialSkillEndsAt)
	{
		ActiveMartialSkill = EMirrorMartialSkill::None;
		WhirlwindTicksLeft = 0;
		bLeapImpactPending = false;
		NextAttack = FMath::Max(NextAttack, Now + 0.35);
	}
}

void AMirrorPhantomBoss::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (HasAuthority())
	{
		TickMirrorMartialSkill(DeltaSeconds);
	}
	if (GetNetMode() != NM_DedicatedServer)
	{
		UpdateShadowVisualParameters(DeltaSeconds);
	}
}

void AMirrorPhantomBoss::OnDamagedHook(float AppliedDamage, bool bKilled)
{
	if (AppliedDamage > 0.f && !bKilled)
	{
		MulticastHitFlash();
	}
	if (bKilled)
	{
		ActiveMartialSkill = EMirrorMartialSkill::None;
		WhirlwindTicksLeft = 0;
		bLeapImpactPending = false;
		// Dissolve away cleanly in dark shadow mist over 1.8 s instead of leaving a lingering solid body for 12 s
		SetLifeSpan(2.4f);
	}
}

void AMirrorPhantomBoss::MulticastMirrorSkillCue_Implementation(EMirrorMartialSkill Skill, FVector_NetQuantize Origin)
{
	if (GetNetMode() == NM_DedicatedServer || !GetWorld())
	{
		return;
	}
	HitFlashAlpha = FMath::Max(HitFlashAlpha, 0.75f);
	if (UNiagaraSystem* Burst = Cast<UNiagaraSystem>(StaticLoadObject(UNiagaraSystem::StaticClass(), nullptr, MirrorSmokeBurstVfxPath)))
	{
		const float Scale = (Skill == EMirrorMartialSkill::LeapStrike) ? 1.55f : 1.05f;
		UNiagaraFunctionLibrary::SpawnSystemAtLocation(
			GetWorld(), Burst, FVector(Origin) + FVector(0.f, 0.f, 40.f),
			GetActorRotation(), FVector(Scale), true, true, ENCPoolMethod::AutoRelease);
	}
}

void AMirrorPhantomBoss::MulticastHitFlash_Implementation()
{
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	HitFlashAlpha = 1.0f;
}
