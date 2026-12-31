#include "MonsterTraits.h"
#include "AbyssalChoirMatriarch.h"

#include "BlindSupplicantMonster.h"
#include "BlueCrystalKnight.h"
#include "BlueCrystalOreSpider.h"
#include "BlueCrystalResearcher.h"
#include "BlueCrystalSeveredHand.h"
#include "ChestSerpentElite.h"
#include "DarkHighPriestBoss.h"
#include "ShadowWidowLord.h"
#include "CrystalCorruptedMiner.h"
#include "DemolisherMinerZombie.h"
#include "FatZombie.h"
#include "ForemanZombie.h"
#include "FreshlyCorruptedResearcher.h"
#include "GantryWinchJuggernautBoss.h"
#include "HammerMinerZombie.h"
#include "HandBrainMonster.h"
#include "InfectedDogMonster.h"
#include "LanternMinerZombie.h"
#include "CandleHuskMonster.h"
#include "BriarHoodMonster.h"
#include "BriarHoodShotgunMonster.h"
#include "DrownedNunLord.h"
#include "SteleCantorLord.h"
#include "BelltailSerpentLord.h"
#include "../Dungeons/HedgeWhisperStele.h"
#include "ChainWatcherMonster.h"
#include "LanternHuskMonster.h"
#include "MagicCrystalConstructBoss.h"
#include "RootseerLordMonster.h"
#include "AshenHornbearerLord.h"
#include "CrimsonAntlerMoth.h"
#include "GrizzlyBearMonster.h"
#include "WildlifeLootRoll.h"
#include "WildlifeSubsystem.h"
#include "PriestessGuardLord.h"
#include "LoadbearerLord.h"
#include "MagicCrystalObelisk.h"
#include "MantisM27Monster.h"
#include "MinerZombie.h"
#include "MirrorPhantomBoss.h"
#include "Mutant3.h"
#include "NurseZombie.h"
#include "ObeliskResearcher.h"
#include "ScorchedFireMage.h"
#include "SupportBeamBrute.h"
#include "SymbioticHeartBoss.h"
#include "UnknownHumanoid.h"
#include "WitchMonster.h"
#include "../Dungeons/DungeonRoomSubsystem.h"
#include "../Multiplayer/ColdSteelSharedInventorySubsystem.h"
#include "../UI/ColdSteelPickup.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "GameFramework/Controller.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "TimerManager.h"

namespace MonsterTraits
{
namespace
{
	struct FTraitTagEntry
	{
		EMonsterTrait Flag;
		const TCHAR* TagName;
		const TCHAR* DisplayLabel;
	};

	static constexpr FTraitTagEntry GTraitEntries[] =
	{
		{ EMonsterTrait::Zombie,     TEXT("Trait.Zombie"),     TEXT("僵尸") },
		{ EMonsterTrait::Crystal,    TEXT("Trait.Crystal"),    TEXT("魔晶") },
		{ EMonsterTrait::Construct,  TEXT("Trait.Construct"),  TEXT("构造") },
		{ EMonsterTrait::LargeBody,  TEXT("Trait.LargeBody"),  TEXT("大体积") },
		{ EMonsterTrait::Humanoid,   TEXT("Trait.Humanoid"),   TEXT("类人") },
		{ EMonsterTrait::SpiderLike, TEXT("Trait.SpiderLike"), TEXT("类蜘蛛") },
		{ EMonsterTrait::Beast,      TEXT("Trait.Beast"),      TEXT("猛兽") },
		{ EMonsterTrait::Unknown,    TEXT("Trait.Unknown"),    TEXT("未知") },
	};

	/**
	 * 严格按「派生类先于基类」顺序解析已注册怪物词条。
	 *
	 * 重要继承注意：
	 * - ABlueCrystalOreSpider / ABlueCrystalResearcher / AFreshlyCorruptedResearcher /
	 *   AObeliskResearcher / AChestSerpentElite 继承自 AMinerZombie(: ANurseZombie)，
	 *   必须在 AMinerZombie / ANurseZombie 之前匹配，避免误继承 Zombie 词条！
	 * - AMimicSpriteBoss 继承自 AMantisM27Monster(: ANurseZombie)，ABlindSupplicantMonster
	 *   继承自 ANurseZombie，三者也必须在 ANurseZombie 之前匹配！
	 * - AMirrorPhantomBoss / AScorchedFireMage 继承自 AUnknownHumanoid，必须在基类前匹配！
	 */
	bool ResolveKnownClassTraits(const AActor* Target, EMonsterTrait& OutTraits)
	{
		// ── 1. 矿洞 22 种怪物（严格对照《矿洞怪物数值审计表_20261213》AE 列） ──
		// 1a. ABlueCrystalResearcher 派生链（最深派生优先）
		if (Cast<AObeliskResearcher>(Target))
		{
			OutTraits = EMonsterTrait::Crystal | EMonsterTrait::Humanoid;
			return true;
		}
		if (Cast<AFreshlyCorruptedResearcher>(Target))
		{
			OutTraits = EMonsterTrait::Crystal | EMonsterTrait::Humanoid;
			return true;
		}
		if (Cast<ABlueCrystalResearcher>(Target))
		{
			OutTraits = EMonsterTrait::Crystal | EMonsterTrait::Humanoid;
			return true;
		}

		// 1b. AMinerZombie 其余非僵尸派生类（必须在 AMinerZombie 前）
		if (Cast<ABlueCrystalOreSpider>(Target))
		{
			OutTraits = EMonsterTrait::Crystal | EMonsterTrait::SpiderLike;
			return true;
		}
		if (Cast<AChestSerpentElite>(Target))
		{
			OutTraits = EMonsterTrait::None;
			return true;
		}

		// 1c. AMinerZombie 僵尸系派生类 + 基类
		if (Cast<ASupportBeamBrute>(Target))
		{
			OutTraits = EMonsterTrait::Zombie | EMonsterTrait::Humanoid | EMonsterTrait::LargeBody;
			return true;
		}
		if (Cast<AForemanZombie>(Target))
		{
			OutTraits = EMonsterTrait::Zombie | EMonsterTrait::Humanoid | EMonsterTrait::LargeBody;
			return true;
		}
		if (Cast<ACrystalCorruptedMiner>(Target))
		{
			OutTraits = EMonsterTrait::Zombie | EMonsterTrait::Crystal | EMonsterTrait::Humanoid;
			return true;
		}
		if (Cast<ADemolisherMinerZombie>(Target) ||
			Cast<ALanternMinerZombie>(Target) ||
			Cast<AHammerMinerZombie>(Target) ||
			Cast<AMinerZombie>(Target))
		{
			OutTraits = EMonsterTrait::Zombie | EMonsterTrait::Humanoid;
			return true;
		}

		// 1d. AMantisM27Monster / ANurseZombie 非僵尸派生（必须在 ANurseZombie 前）
		if (Cast<ADarkHighPriestBoss>(Target))
		{
			OutTraits = EMonsterTrait::Humanoid;
			return true;
		}
		if (Cast<AShadowWidowLord>(Target))
		{
			OutTraits = EMonsterTrait::Humanoid;
			return true;
		}
		if (Target->GetClass()->GetName().Contains(TEXT("MimicSpriteBoss")))
		{
			OutTraits = EMonsterTrait::Crystal | EMonsterTrait::Humanoid;
			return true;
		}
		if (Cast<AMantisM27Monster>(Target) || Cast<ABlindSupplicantMonster>(Target))
		{
			OutTraits = EMonsterTrait::None;
			return true;
		}

		// 1e. AUnknownHumanoid 派生链（矿洞 Boss 先于基类）
		if (Cast<AMirrorPhantomBoss>(Target))
		{
			OutTraits = EMonsterTrait::Unknown | EMonsterTrait::Humanoid;
			return true;
		}
		if (Cast<AScorchedFireMage>(Target))
		{
			OutTraits = EMonsterTrait::Crystal | EMonsterTrait::Humanoid;
			return true;
		}
		if (Cast<AUnknownHumanoid>(Target))
		{
			OutTraits = EMonsterTrait::Unknown | EMonsterTrait::Humanoid;
			return true;
		}

		// 1f. 矿洞独立 Boss / 领主 / 召唤物
		if (Cast<ASymbioticHeartBoss>(Target))
		{
			OutTraits = EMonsterTrait::Crystal | EMonsterTrait::Humanoid | EMonsterTrait::LargeBody;
			return true;
		}
		if (Cast<AMagicCrystalObelisk>(Target))
		{
			OutTraits = EMonsterTrait::Crystal | EMonsterTrait::Construct | EMonsterTrait::LargeBody;
			return true;
		}
		if (Cast<AAbyssalChoirMatriarch>(Target))
		{
			OutTraits = EMonsterTrait::Crystal | EMonsterTrait::Beast | EMonsterTrait::LargeBody;
			return true;
		}
		if (Cast<ARootseerLordMonster>(Target))
		{
			OutTraits = EMonsterTrait::LargeBody;
			return true;
		}
		if (Cast<ALoadbearerLord>(Target))
		{
			OutTraits = EMonsterTrait::Humanoid | EMonsterTrait::LargeBody;
			return true;
		}
		if (Cast<ASteleCantorLord>(Target))
		{
			OutTraits = EMonsterTrait::Humanoid | EMonsterTrait::LargeBody;
			return true;
		}
		if (Cast<AHedgeWhisperStele>(Target))
		{
			OutTraits = EMonsterTrait::Construct;
			return true;
		}
		if (Cast<APriestessGuardLord>(Target))
		{
			OutTraits = EMonsterTrait::Humanoid;
			return true;
		}
		if (Cast<ACrimsonAntlerMoth>(Target))
		{
			OutTraits = EMonsterTrait::Beast;
			return true;
		}
		if (Cast<AAshenHornbearerLord>(Target) || Cast<ABelltailSerpentLord>(Target) || Cast<AGrizzlyBearMonster>(Target))
		{
			OutTraits = EMonsterTrait::Beast | EMonsterTrait::LargeBody;
			return true;
		}
		if (Cast<AGantryWinchJuggernautBoss>(Target))
		{
			OutTraits = EMonsterTrait::Crystal | EMonsterTrait::Humanoid | EMonsterTrait::LargeBody;
			return true;
		}
		if (Cast<ABlueCrystalKnight>(Target))
		{
			OutTraits = EMonsterTrait::Crystal | EMonsterTrait::Humanoid;
			return true;
		}
		if (Cast<AMagicCrystalConstructBoss>(Target))
		{
			OutTraits = EMonsterTrait::Crystal | EMonsterTrait::Construct | EMonsterTrait::LargeBody;
			return true;
		}
		if (Cast<ABlueCrystalSeveredHand>(Target))
		{
			OutTraits = EMonsterTrait::Crystal;
			return true;
		}

		// ── 2. 非矿洞（城镇/野外/设施）僵尸类怪物（保留圣光既有兼容） ──
		if (Cast<ABriarHoodMonster>(Target) || Cast<ABriarHoodShotgunMonster>(Target) || Cast<ADrownedNunLord>(Target))
		{
			OutTraits = EMonsterTrait::Humanoid;
			return true;
		}
		if (Cast<ACandleHuskMonster>(Target))
		{
			OutTraits = EMonsterTrait::Construct | EMonsterTrait::Humanoid;
			return true;
		}
		if (Cast<AChainWatcherMonster>(Target))
		{
			OutTraits = EMonsterTrait::Construct | EMonsterTrait::Humanoid | EMonsterTrait::LargeBody;
			return true;
		}
		if (Cast<ALanternHuskMonster>(Target))
		{
			OutTraits = EMonsterTrait::Construct | EMonsterTrait::Humanoid;
			return true;
		}
		if (Cast<AFatZombie>(Target) ||
			Cast<AMutant3>(Target) ||
			Cast<AWitchMonster>(Target) ||
			Cast<ANurseZombie>(Target))
		{
			OutTraits = EMonsterTrait::Zombie | EMonsterTrait::Humanoid;
			return true;
		}
		if (Cast<AHandBrainMonster>(Target))
		{
			OutTraits = EMonsterTrait::Zombie | EMonsterTrait::LargeBody;
			return true;
		}
		if (Cast<AInfectedDogMonster>(Target))
		{
			OutTraits = EMonsterTrait::Zombie | EMonsterTrait::Beast;
			return true;
		}

		return false;
	}

	EMonsterTrait ResolveExplicitTagOverlay(const AActor* Target)
	{
		EMonsterTrait Overlay = EMonsterTrait::None;
		for (const FTraitTagEntry& Entry : GTraitEntries)
		{
			if (Target->ActorHasTag(Entry.TagName))
			{
				Overlay |= Entry.Flag;
			}
		}
		return Overlay;
	}

	EMonsterTrait ResolveLegacyFallbackTags(const AActor* Target)
	{
		// 仅用于未继承上述 C++ 怪物基类的蓝图/测试 Actor，避免与已分类 C++ 派生类冲突。
		if (Target->ActorHasTag(TEXT("Zombie")) ||
			Target->ActorHasTag(TEXT("Undead")) ||
			Target->ActorHasTag(TEXT("NurseZombie")) ||
			Target->ActorHasTag(TEXT("FatZombie")) ||
			Target->ActorHasTag(TEXT("Mutant3")) ||
			Target->ActorHasTag(TEXT("Witch")) ||
			Target->ActorHasTag(TEXT("HandBrain")) ||
			Target->ActorHasTag(TEXT("InfectedDog")))
		{
			return EMonsterTrait::Zombie;
		}
		return EMonsterTrait::None;
	}
}

EMonsterTrait GetTraits(const AActor* Target)
{
	if (!IsValid(Target))
	{
		return EMonsterTrait::None;
	}

	EMonsterTrait Traits = EMonsterTrait::None;
	if (!ResolveKnownClassTraits(Target, Traits))
	{
		Traits |= ResolveLegacyFallbackTags(Target);
	}
	Traits |= ResolveExplicitTagOverlay(Target);
	return Traits;
}

bool HasTrait(const AActor* Target, EMonsterTrait Trait)
{
	if (Trait == EMonsterTrait::None)
	{
		return false;
	}
	return EnumHasAllFlags(GetTraits(Target), Trait);
}

void ApplyActorTraitTags(AActor* Target)
{
	if (!IsValid(Target))
	{
		return;
	}
	const EMonsterTrait Traits = GetTraits(Target);
	for (const FTraitTagEntry& Entry : GTraitEntries)
	{
		if (EnumHasAllFlags(Traits, Entry.Flag))
		{
			Target->Tags.AddUnique(Entry.TagName);
		}
	}
}

FString DescribeTraits(const AActor* Target)
{
	const EMonsterTrait Traits = GetTraits(Target);
	if (Traits == EMonsterTrait::None)
	{
		return TEXT("无");
	}
	TArray<FString> Parts;
	for (const FTraitTagEntry& Entry : GTraitEntries)
	{
		if (EnumHasAllFlags(Traits, Entry.Flag))
		{
			Parts.Add(Entry.DisplayLabel);
		}
	}
	return FString::Join(Parts, TEXT("、"));
}

static void QueueDeathDrop(AActor* Victim, const AActor* MapAnchor, const FString& ItemId)
{
	UWorld* World = Victim->GetWorld();
	if (!World || World->GetNetMode() == NM_Client)
	{
		return;
	}

	const FVector Origin = Victim->GetActorLocation();
	const float Angle = FMath::FRandRange(0.f, 360.f);
	const float OffsetDist = FMath::Clamp(Victim->GetSimpleCollisionRadius() * 0.55f, 32.f, 72.f);
	const FVector OffsetPos = Origin + FRotator(0.f, Angle, 0.f).Vector() * OffsetDist;

	FCollisionQueryParams Query(SCENE_QUERY_STAT(MonsterDeathDrop), false, Victim);
	Query.AddIgnoredActor(Victim);
	FHitResult FloorHit;
	auto TraceWalkableFloor = [&](const FVector& XYOrigin, FVector& OutLanding) -> bool
	{
		if (World->LineTraceSingleByObjectType(
				FloorHit,
				XYOrigin + FVector(0.f, 0.f, 90.f),
				XYOrigin - FVector(0.f, 0.f, 360.f),
				FCollisionObjectQueryParams(ECC_WorldStatic),
				Query) &&
			FloorHit.bBlockingHit &&
			FloorHit.ImpactNormal.Z >= 0.50f)
		{
			OutLanding = FloorHit.ImpactPoint + FVector(0.f, 0.f, 18.f);
			return true;
		}
		return false;
	};

	FVector DropPos = Origin + FVector(0.f, 0.f, 18.f);
	const bool bBear=Victim->IsA<AGrizzlyBearMonster>();
	bool bPlaced=false;
	if (bBear)
	{
		// The 2x body can cover an ordinary 72 cm drop. Choose open ground
		// beside the flank before falling back to the corpse's own floor.
		const FVector Side=Victim->GetActorRightVector()*(Angle<180.f?1.:-1.);
		for (const float Offset : {0.f,180.f,35.f,-35.f,145.f,-145.f})
		{
			const FVector Point=Origin+Side.RotateAngleAxis(Offset,FVector::UpVector)*190.f;
			FVector Floor;
			if (!TraceWalkableFloor(Point,Floor) || FMath::Abs(Floor.Z-Origin.Z+GrizzlyTuning::HalfHeight)>100.)continue;
			if (World->LineTraceTestByChannel(Origin,Floor,ECC_Visibility,Query))continue;
			DropPos=Floor;
			bPlaced=true;
			break;
		}
	}
	if (!bPlaced && !TraceWalkableFloor(OffsetPos, DropPos))
	{
		TraceWalkableFloor(Origin, DropPos);
	}
	const FRotator DropRot(0.f, Angle, 0.f);

	const bool bStandalone = (World->GetNetMode() == NM_Standalone);
	const FString MapName = bStandalone
		? UGameplayStatics::GetCurrentLevelName(World, true)
		: UDungeonRoomSubsystem::LogicalMap(MapAnchor);
	const FString VictimName = Victim->GetName();
	if (bBear)
	{
		// Keep the hills queue's retry and travel flush, with the standard
		// monster pickup identity. F6 on other maps uses the path below.
		if (auto* Wildlife=World->GetSubsystem<UWildlifeSubsystem>())
		{
			Wildlife->QueueMonsterDrop(ItemId,DropPos,DropRot.Yaw,MapName);
			return;
		}
	}

	// 延迟至下一帧提交：确保当前 ApplyDamage / AwardKill / SkillTraining 事务已提交完成，杜绝旧快照覆写与重入。
	TWeakObjectPtr<UWorld> WeakWorld(World);
	World->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateLambda(
		[WeakWorld, DropPos, DropRot, MapName, VictimName, ItemId]()
		{
			UWorld* W = WeakWorld.Get();
			if (!W || W->GetNetMode() == NM_Client)
			{
				return;
			}
			UGameInstance* GI = W->GetGameInstance();
			UColdSteelStatusModel* Model = GI ? GI->GetSubsystem<UColdSteelStatusModel>() : nullptr;
			if (!Model || !Model->ItemDefinitions().Contains(ItemId))
			{
				UE_LOG(LogTemp, Warning, TEXT("[MonsterTraits] Missing model or drop definition: victim=%s item=%s"), *VictimName, *ItemId);
				return;
			}

			FColdSteelItem Drop = Model->CreateItem(ItemId, 1);
			Drop.Place = 2;
			Drop.Cell = -1;
			Drop.BackpackCell = -1;
			Drop.Container.Reset();
			Drop.HarvestWorldId.Invalidate();
			Drop.Map = MapName;
			Drop.Position = DropPos;
			Drop.WorldRotation = DropRot;

			bool bDropped = false;
			if (W->GetNetMode() == NM_Standalone)
			{
				Model->SyncRuntime();
				FColdSteelProfile State = Model->Snapshot();
				State.Items.Add(Drop);
				if (Model->CommitState(MoveTemp(State)))
				{
					FActorSpawnParameters Spawn;
					Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
					if (AColdSteelPickup* Pickup = W->SpawnActor<AColdSteelPickup>(Drop.Position, Drop.WorldRotation, Spawn))
					{
						Pickup->InitializeItem(Drop);
					}
					bDropped = true;
				}
			}
			else if (UColdSteelSharedInventorySubsystem* Shared = W->GetSubsystem<UColdSteelSharedInventorySubsystem>())
			{
				bDropped = Shared->AddWorldDrops({ Drop });
			}

			if (bDropped)
			{
				UE_LOG(LogTemp, Display, TEXT("[MonsterTraits] Death drop: victim=%s item=%s x1 pos=(%.0f,%.0f,%.0f) map=%s mp=%d"),
					*VictimName, *ItemId, DropPos.X, DropPos.Y, DropPos.Z, *MapName, W->GetNetMode() != NM_Standalone ? 1 : 0);
			}
			else
			{
				UE_LOG(LogTemp, Warning, TEXT("[MonsterTraits] Failed to commit death drop: victim=%s item=%s map=%s"), *VictimName, *ItemId, *MapName);
			}
		}));
}

void TryDropDeathLoot(AActor* Victim, AController* Instigator)
{
	if (!IsValid(Victim) || !Victim->HasAuthority()) return;
	const auto* Guard = Cast<APriestessGuardLord>(Victim);
	const auto* Bear = Cast<AGrizzlyBearMonster>(Victim);
	const auto* BriarShotgun = Cast<ABriarHoodShotgunMonster>(Victim);
	const bool bCrystal = IsCrystal(Victim);
	if (!Guard && !bCrystal && !Bear && !BriarShotgun) return;
	if (Victim->ActorHasTag(TEXT("DungeonSummonMinion")) ||
		Victim->ActorHasTag(TEXT("ObeliskSummon")) ||
		Victim->ActorHasTag(TEXT("Summoned")) ||
		Victim->ActorHasTag(TEXT("Friendly")) ||
		Victim->ActorHasTag(TEXT("PlayerAlly")))
	{
		return;
	}

	if (Bear)
	{
		static const FName LeatherRolled(TEXT("GrizzlyLeatherRolled"));
		if (!Bear->IsMonsterDead() || Bear->ActorHasTag(LeatherRolled)) return;
		Victim->Tags.Add(LeatherRolled);
		const auto* Species=WildlifeCatalog::Get().Find(TEXT("grizzly_bear"));
		const auto* Choice=Species && Species->bOneWeightedDrop ? WildlifeLootRoll::WeightedOne(*Species) : nullptr;
		if (Choice) QueueDeathDrop(Victim,Victim,Choice->Item);
		else
		{
			UE_LOG(LogTemp,Warning,TEXT("Missing grizzly loot table, using guaranteed leather fallback"));
			const int32 Roll=FMath::RandRange(1,100);
			QueueDeathDrop(Victim,Victim,Roll<=30?TEXT("leather_t1"):Roll<=80?TEXT("leather_t2"):TEXT("leather_t3"));
		}
		return;
	}

	// 枯枝兜帽（霰弹枪）击杀必掉 1 卷 725 系设计图：
	// 50% 725双管散弹枪制作图纸 / 25% 725竞赛战术后托改造设计图 / 25% 725双联快速装填改造设计图。
	static const FName BriarShotgunPlanTag(TEXT("BriarHoodShotgunPlanDropped"));
	if (BriarShotgun && BriarShotgun->IsMonsterDead() && !BriarShotgun->ActorHasTag(BriarShotgunPlanTag))
	{
		Victim->Tags.Add(BriarShotgunPlanTag);
		const float Roll = FMath::FRand();
		const FString PlanId = (Roll < 0.50f)
			? TEXT("craft_plan_assemble_725")
			: (Roll < 0.75f
				? TEXT("mod_plan_ue_725_stock_725_xuanyu")
				: TEXT("mod_plan_ue_725_reload_device_725_fast_load"));
		QueueDeathDrop(Victim, Victim, PlanId);
		return;
	}

	// 叶穴祭卫与密室同层。用守卫定位地图，不依赖最后一击是否来自玩家或召唤物。
	static const FName GuardPlanTag(TEXT("PriestessGuardArmorPlanDropped"));
	if (Guard && Guard->IsMonsterDead() && !Guard->ActorHasTag(GuardPlanTag))
	{
		Victim->Tags.Add(GuardPlanTag);
		QueueDeathDrop(Victim, Victim, TEXT("craft_plan_tailor_set_priestess_guard"));
	}

	if (bCrystal && !Victim->ActorHasTag(TEXT("CrystalIngotDropRolled")))
	{
		Victim->Tags.Add(TEXT("CrystalIngotDropRolled"));
		constexpr float CrystalIngotDropChance = 0.25f;
		if (FMath::FRand() < CrystalIngotDropChance)
		{
			const AActor* MapAnchor = (Instigator && Instigator->GetPawn()) ? static_cast<const AActor*>(Instigator->GetPawn()) : Victim;
			QueueDeathDrop(Victim, MapAnchor, TEXT("magicCrystalIngot"));
		}
	}
}
}
