// Source/FPSGAME/Dungeons/MineCavernProgressionSubsystem.cpp
// Host SHA-256 (UTF-8, LF) 2b22e8ff42cdfccc92c385b622047d10067e102bb90344ee1f829760744b1cd6

// L7-8
#include "../Monsters/BlueCrystalKnight.h"
#include "../Monsters/ScorchedFireMage.h"

// L11
#include "../Monsters/MagicCrystalConstructBoss.h"

// L76
	TEXT("Teleports the player into a generated White Cliffs Quarry Cavern room on the current seed. Usage: fps.MineCavern.TeleportRoom T1|T2|T3|T4|T5|R8|R10|R11|R_Conv|R12|Crystal|SymbioticAltar|LostSpellbook|BrokenCrystalDagger|list [center]"),

// L308-469
/**
 * Standard QuarryCavern Stage Boss Pool (R12).
 * Randomly draws between Boss 「侵蚀骑士·安娜」 (ABlueCrystalKnight) and Boss 「侵蚀魔法师·Павел」 (AScorchedFireMage).
 * NOTE: AMagicCrystalConstructBoss is strictly a HIDDEN BOSS — never included here;
 *       it is selected only when at least one keepsake trial is complete.
 */
TArray<TSubclassOf<ACharacter>> GetStandardMineBossPool()
{
	return {
		ABlueCrystalKnight::StaticClass(),
		AScorchedFireMage::StaticClass()
	};
}

/**
 * Computes a guaranteed-safe, room-bounded, gate-cleared, NavMesh-grounded, non-overlapping floor spot
 * for the two R12 companions, facing the construct from the entrance side.
 */
bool FindSafeBossAllySpawnSpot(
	UWorld* World,
	const FMineCavernMapRoom& BossRoomGeo,
	AMineCavernPortcullisGate* EntryGate,
	APawn* TriggeringPlayer,
	AMagicCrystalConstructBoss* IgnoredBossActor,
	const FVector& BossFloor, bool bMage,
	FVector& OutFloor, const AActor* OtherAlly = nullptr)
{
	if (!World)
	{
		return false;
	}

	const FVector PlayerRef = IsValid(TriggeringPlayer)
		? TriggeringPlayer->GetActorLocation()
		: (BossFloor + FVector(-460.f, 0.f, 0.f));
	FVector Fwd = (BossFloor - PlayerRef).GetSafeNormal2D();
	if (Fwd.IsNearlyZero())
	{
		Fwd = IsValid(TriggeringPlayer)
			? TriggeringPlayer->GetActorForwardVector().GetSafeNormal2D()
			: FVector::ForwardVector;
	}
	if (Fwd.IsNearlyZero())
	{
		Fwd = FVector::ForwardVector;
	}
	const FVector Right(-Fwd.Y, Fwd.X, 0.f);

	// Inset R12 room bounds so Anna never clips walls/pillars; keep full bounds fallback if narrow.
	FBox SafeBounds = BossRoomGeo.WorldBounds;
	if (SafeBounds.IsValid)
	{
		const FVector Ext = SafeBounds.GetExtent();
		const double InsetX = (Ext.X > 240.0) ? -95.0 : 0.0;
		const double InsetY = (Ext.Y > 240.0) ? -95.0 : 0.0;
		SafeBounds = SafeBounds.ExpandBy(FVector(InsetX, InsetY, 140.0));
	}

	// Gate inward plane: guarantee Ally spawns >= 135 cm strictly on the Boss-room side of EntryGate!
	const bool bHasGatePlane = IsValid(EntryGate);
	const FVector GateLoc = bHasGatePlane ? EntryGate->GetActorLocation() : FVector::ZeroVector;
	const FVector GateInwardDir = bHasGatePlane ? (BossFloor - GateLoc).GetSafeNormal2D() : FVector::ZeroVector;

	UNavigationSystemV1* NavSys = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World);
	FCollisionQueryParams FloorTraceParams(SCENE_QUERY_STAT(MineCavernAllyFloorSnap), true);
	if (IsValid(TriggeringPlayer)) FloorTraceParams.AddIgnoredActor(TriggeringPlayer);
	if (IsValid(IgnoredBossActor)) FloorTraceParams.AddIgnoredActor(IgnoredBossActor);

	FCollisionQueryParams OverlapParams(SCENE_QUERY_STAT(MineCavernAllyClearance), false);
	// Position checks include the player and any companion already present.
	if (IsValid(IgnoredBossActor)) OverlapParams.AddIgnoredActor(IgnoredBossActor);

	if (IsValid(OtherAlly)) FloorTraceParams.AddIgnoredActor(OtherAlly);
	const FVector Aim = IgnoredBossActor->GetCoreWorldCenter();
	auto ValidateCandidate = [&](const FVector& RawXY, bool bProject, bool bRequireLane) -> bool
	{
		FVector Cand = RawXY;
		if (bProject && NavSys)
		{
			FNavLocation NavPt;
			if (!NavSys->ProjectPointToNavigation(RawXY, NavPt, FVector(120.f, 120.f, 200.f)))
			{
				return false;
			}
			Cand = NavPt.Location;
		}
		if (IsValid(OtherAlly) && FVector::DistSquared2D(Cand, OtherAlly->GetActorLocation()) < FMath::Square(160.f)) return false;
		if (SafeBounds.IsValid && !SafeBounds.IsInsideOrOn(FVector(Cand.X, Cand.Y, BossFloor.Z)))
		{
			return false;
		}
		if (bHasGatePlane && !GateInwardDir.IsNearlyZero())
		{
			const float InwardDist = float(FVector::DotProduct(FVector(Cand.X - GateLoc.X, Cand.Y - GateLoc.Y, 0.0), GateInwardDir));
			if (InwardDist < 135.f)
			{
				return false;
			}
		}
		if (FVector::Dist2D(Cand, BossFloor) < 360.f)
		{
			return false;
		}

		FHitResult Hit;
		if (!World->LineTraceSingleByChannel(
				Hit,
				FVector(Cand.X, Cand.Y, BossFloor.Z + 220.f),
				FVector(Cand.X, Cand.Y, BossFloor.Z - 320.f),
				ECC_WorldStatic,
				FloorTraceParams))
		{
			return false;
		}
		if (Hit.ImpactNormal.Z < 0.60f || FMath::Abs(Hit.ImpactPoint.Z - BossFloor.Z) > 180.f)
		{
			return false;
		}

		const FVector CapsuleCenter = Hit.ImpactPoint + FVector(0.f, 0.f, 122.f);
		if (World->OverlapBlockingTestByChannel(
				CapsuleCenter,
				FQuat::Identity,
				ECC_Pawn,
				FCollisionShape::MakeCapsule(55.f, 114.f),
				OverlapParams))
		{
			return false;
		}

		if (bRequireLane)
		{
			const FVector Eye = Hit.ImpactPoint + FVector(0, 0, 160);
			if (FVector::DistSquared(Eye, Aim) > FMath::Square(bMage ? 1500.f : 1200.f)) return false;
			if (World->SweepTestByChannel(Eye, Aim, FQuat::Identity, ECC_Visibility,
				FCollisionShape::MakeSphere(14.f), FloorTraceParams)) return false;
		}
		OutFloor = Hit.ImpactPoint;
		return true;
	};

	// The R12 anchor is 44.6 m from the door. Search the entry-facing arc
	// inside fireball/judgment reach, keeping Anna forward and Pavel offset.
	const float Preferred = bMage ? 1150.f : 770.f;
	const float Side = bMage ? -1.f : 1.f;
	TArray<FVector, TInlineAllocator<16>> Candidates;
	for (const float Radius : { Preferred, Preferred * .72f })
		for (const float Angle : { 18.f, -18.f, 38.f, -38.f, 0.f, 65.f, -65.f })
			Candidates.Add(BossFloor - Fwd.RotateAngleAxis(Angle * Side, FVector::UpVector) * Radius);

	// The arena can materialize before runtime navigation tiles are ready.
	// Keep floor, gate, walkable normal, collision and separation checks in all passes.
	if (NavSys)
		for (const FVector& C : Candidates)
			if (ValidateCandidate(C, true, true)) return true;
	for (const FVector& C : Candidates)
		if (ValidateCandidate(C, false, true)) return true;
	Candidates.Add(PlayerRef + Right * 175.f * Side + Fwd * 135.f);
	Candidates.Add(PlayerRef - Right * 175.f * Side + Fwd * 135.f);
	for (const FVector& C : Candidates)
		if (ValidateCandidate(C, false, false)) return true;
	return false;

// L527-532
	bBossArenaSpawned = false;
	ReleaseBossAllies();
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(AllyVictoryFadeTimer);
		if (UTaskTrackingSubsystem* Tracking = World->GetSubsystem<UTaskTrackingSubsystem>())

// L572-577
	bBossArenaSpawned = false;
	ReleaseBossAllies();
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(AllyVictoryFadeTimer);
	}

// L602-603
			// R12 Stage Boss Arena always runs live (Standard Boss Pool or Broken-Dagger Hidden Boss) — never placeholder!
			Entry.bUsesMonsterPlaceholder = bTheme && (MR.Role != TEXT("stage_boss"));

// L635-640
	bBossArenaSpawned = false;
	ReleaseBossAllies();
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(AllyVictoryFadeTimer);
	}

// L797-949
void UMineCavernProgressionSubsystem::ReleaseBossAllies()
{
	for (AActor* Ally : { static_cast<AActor*>(SpawnedAllyBossKnight.Get()), static_cast<AActor*>(SpawnedAllyBossMage.Get()) })
	{
		if (IsValid(Ally) && Ally->HasAuthority() && !Ally->IsActorBeingDestroyed()) Ally->Destroy();
	}
	SpawnedAllyBossKnight.Reset();
	SpawnedAllyBossMage.Reset();
}

void UMineCavernProgressionSubsystem::SetLostSpellbookMageAllied(bool bAllied)
{
	if (BoundGenerator.IsValid() && BoundGenerator->HasAuthority())
	{
		BoundGenerator->bLostSpellbookMageAllied = bAllied;
		BoundGenerator->ForceNetUpdate();
	}
}

bool UMineCavernProgressionSubsystem::IsLostSpellbookMageAllied() const
{
	return BoundGenerator.IsValid() && BoundGenerator->bLostSpellbookMageAllied;
}

void UMineCavernProgressionSubsystem::SetBrokenDaggerKnightAllied(bool bAllied)
{
	if (BoundGenerator.IsValid())
	{
		BoundGenerator->SetBrokenDaggerKnightAllied(bAllied);
	}
}

bool UMineCavernProgressionSubsystem::IsBrokenDaggerKnightAllied() const
{
	return BoundGenerator.IsValid() && BoundGenerator->IsBrokenDaggerKnightAllied();
}

void UMineCavernProgressionSubsystem::LockRoomExitForEventCombat(
	FName RoomCode,
	const FText& ObjectiveText,
	const TArray<AActor*>& TrackedEnemies)
{
	if (RoomCode.IsNone()) return;

	// Ensure BOTH incoming Entry (来路入口) and Exit iron portcullis gates exist before slamming them shut!
	if (BoundGenerator.IsValid())
	{
		BoundGenerator->EnsureRoomCombatGatesSpawned(RoomCode);
	}

	FMineCavernRoomProgressRep* Prog = FindProgressMutable(RoomCode);
	const bool bAlreadyCombatLocked = (Prog && Prog->bEventCombatLocked);

	FRoomRuntimeBinding& Binding = RoomBindings.FindOrAdd(RoomCode);
	Binding.RoomCode = RoomCode;
	if (!bAlreadyCombatLocked)
	{
		Binding.EventCombatMonsters.Reset();
	}
	else
	{
		Binding.EventCombatMonsters.RemoveAll([](const TWeakObjectPtr<AActor>& Ptr) { return !Ptr.IsValid(); });
	}
	for (AActor* Mon : TrackedEnemies)
	{
		if (IsValid(Mon))
		{
			Binding.EventCombatMonsters.AddUnique(Mon);
		}
	}

	// Seal incoming Entry portcullis (来路入口, Entry-Only so inside players & monsters cannot retreat/escape!).
	if (AMineCavernPortcullisGate* EntryGate = Binding.EntryGate.Get())
	{
		if (!EntryGate->IsGateLocked())
		{
			EntryGate->SetGateLocked(true, /*bInstant=*/false);
		}
	}
	// Seal all Exit portcullises until the entire room is cleared.
	for (const TWeakObjectPtr<AMineCavernPortcullisGate>& GateWeak : Binding.ExitGates)
	{
		if (AMineCavernPortcullisGate* ExitGate = GateWeak.Get())
		{
			if (!ExitGate->IsGateLocked())
			{
				ExitGate->SetGateLocked(true, /*bInstant=*/false);
			}
		}
	}

	if (Prog)
	{
		Prog->bEventCombatLocked = true;
		Prog->CustomObjectiveText = ObjectiveText.ToString();
		Prog->TargetKillCount = Binding.EventCombatMonsters.Num();
		if (!bAlreadyCombatLocked)
		{
			Prog->KilledCount = 0;
		}
		PushProgressToGenerator();
	}
	UE_LOG(LogTemp, Display, TEXT("[MineCavernProgression] Event combat sealed Entry & Exit Portcullises in %s (HasEntry=%d Exits=%d Tracked=%d)"),
		*RoomCode.ToString(), Binding.EntryGate.IsValid() ? 1 : 0, Binding.ExitGates.Num(), Binding.EventCombatMonsters.Num());
}

void UMineCavernProgressionSubsystem::UnlockRoomExitForEventCombat(FName RoomCode)
{
	if (RoomCode.IsNone()) return;
	FMineCavernRoomProgressRep* Prog = FindProgressMutable(RoomCode);
	// Repeatable unresolved crimson events (e.g. M4 broken bridge before repair) keep Exit locked until resolved,
	// while Entry (incoming corridor) always reopens once room monsters are cleared!
	const bool bKeepCrimsonExitLocked = (Prog && Prog->bHasCrimsonEventLock && !Prog->bEventResolved);

	if (FRoomRuntimeBinding* Binding = RoomBindings.Find(RoomCode))
	{
		Binding->EventCombatMonsters.Reset();
		if (AMineCavernPortcullisGate* EntryGate = Binding->EntryGate.Get())
		{
			if (EntryGate->IsGateLocked())
			{
				EntryGate->SetGateLocked(false, /*bInstant=*/false);
			}
		}
		if (!bKeepCrimsonExitLocked)
		{
			for (const TWeakObjectPtr<AMineCavernPortcullisGate>& GateWeak : Binding->ExitGates)
			{
				if (AMineCavernPortcullisGate* ExitGate = GateWeak.Get())
				{
					if (ExitGate->IsGateLocked())
					{
						ExitGate->SetGateLocked(false, /*bInstant=*/false);
					}
				}
			}
		}
	}
	if (Prog)
	{
		Prog->bEventCombatLocked = false;
		if (!bKeepCrimsonExitLocked)
		{
			Prog->bEventResolved = true;
		}
		if (Prog->TargetKillCount > 0)
		{
			Prog->KilledCount = Prog->TargetKillCount;
		}
		PushProgressToGenerator();
	}
	UE_LOG(LogTemp, Display, TEXT("[MineCavernProgression] Event combat cleared in %s -> unlocked Entry%s Iron Portcullis!"),
		*RoomCode.ToString(), bKeepCrimsonExitLocked ? TEXT(" (Crimson Exit still awaits event)") : TEXT(" & Exit"));

// L1102-1123
	// One victory timer for both companions. Re-evaluate survival after the last impacts.
	if (RoomCode == TEXT("R12") && (SpawnedAllyBossKnight.IsValid() || SpawnedAllyBossMage.IsValid()) && GetWorld())
	{
		GetWorld()->GetTimerManager().SetTimer(AllyVictoryFadeTimer, FTimerDelegate::CreateWeakLambda(this, [this]()
		{
			auto* Anna = SpawnedAllyBossKnight.Get();
			auto* Pavel = SpawnedAllyBossMage.Get();
			const bool bAnna = Anna && !Anna->IsDead() && !Anna->IsArcaneFadingOut();
			const bool bPavel = Pavel && !Pavel->Dead() && !Pavel->IsArcaneFadingOut();
			if (!bAnna && !bPavel) return;
			if (bAnna) Anna->BeginArcaneFadeOut(2.15f);
			if (bPavel) Pavel->BeginArcaneFadeOut();
			const FString Detail = bAnna && bPavel
				? TEXT("安娜向帕维尔伸出手。两道身影一同淡去，矿炉里终于安静了。")
				: bPavel ? TEXT("帕维尔合上了书。他向你点点头，身影在最后一缕火光里消散了。")
					: TEXT("安娜收剑向你致意，随飞散的晶光渐渐消失。");
			for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
				if (auto* PC = Cast<AFPSGAMEPlayerController>(It->Get()))
					PC->ClientCloseKeepsakeDialogue(nullptr, TEXT("魔晶构造体已崩解"), Detail);
		}), 1.25f, false);
	}
}

// L1386-1404
		if (Prog.bEventCombatLocked)
		{
			if (FRoomRuntimeBinding* EvBinding = RoomBindings.Find(Prog.RoomCode); EvBinding && EvBinding->EventCombatMonsters.Num() > 0)
			{
				int32 DeadEvCount = 0;
				for (const TWeakObjectPtr<AActor>& MonWeak : EvBinding->EventCombatMonsters)
				{
					if (IsMonsterActorDead(MonWeak.Get()))
					{
						++DeadEvCount;
					}
				}
				if (DeadEvCount != Prog.KilledCount)
				{
					Prog.KilledCount = DeadEvCount;
					bDirty = true;
				}
				if (DeadEvCount >= EvBinding->EventCombatMonsters.Num())
				{

// L1440-1457
					const bool bStillAwaitsCrimson = (Prog.bHasCrimsonEventLock && !Prog.bEventResolved);
					UnlockRoomExitForEventCombat(Prog.RoomCode);
					bDirty = false;
					const FString Title = bStillAwaitsCrimson
						? TEXT("房内怪物已肃清 · 来路入口开启")
						: TEXT("房内怪物已肃清 · 出入口铁闸门开启");
					const FString Detail = bStillAwaitsCrimson
						? TEXT("矿室内全部伏兵已清理完毕，来路铁闸门已升起（前方高危事件仍待解决）")
						: TEXT("矿室内全部怪物已清理完毕，来路入口与前方出口铁闸门正在升起！");
					for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
					{
						if (auto* FPSPC = Cast<AFPSGAMEPlayerController>(It->Get()))
						{
							FPSPC->ClientCloseKeepsakeDialogue(nullptr, Title, Detail);
						}
					}
				}
			}

// L1570-1729
void UMineCavernProgressionSubsystem::SpawnBossArenaEncounter(const FMineCavernMapRoom& BossRoomGeo, APawn* TriggeringPlayer)
{
	UWorld* World = GetWorld();
	if (!World || bBossArenaSpawned) return;
	bBossArenaSpawned = true;

	FVector BossLoc = BossRoomGeo.InteriorCenter;
	FRotator BossRot = FRotator::ZeroRotator;
	for (TActorIterator<ATargetPoint> It(World); It; ++It)
	{
		if (IsValid(*It) && It->ActorHasTag(TEXT("DungeonBoss.SpawnPoint")))
		{
			BossLoc = It->GetActorLocation();
			BossRot = It->GetActorRotation();
			break;
		}
	}

	// Ground snap boss anchor cleanly
	FHitResult FloorHit;
	FCollisionQueryParams TraceParams(SCENE_QUERY_STAT(MineCavernBossFloorSnap), true);
	if (World->LineTraceSingleByChannel(FloorHit, BossLoc + FVector(0, 0, 220), BossLoc - FVector(0, 0, 320), ECC_Visibility, TraceParams))
	{
		BossLoc.Z = FloorHit.ImpactPoint.Z;
	}
	if (IsValid(TriggeringPlayer))
	{
		const FVector ToPlayer = (TriggeringPlayer->GetActorLocation() - BossLoc).GetSafeNormal2D();
		if (!ToPlayer.IsNearlyZero())
		{
			BossRot = FRotator(0.f, ToPlayer.Rotation().Yaw, 0.f);
		}
	}

	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;

	AMineCavernPortcullisGate* EntryGate = nullptr;
	if (const FRoomRuntimeBinding* BossBinding = RoomBindings.Find(TEXT("R12")))
	{
		EntryGate = BossBinding->EntryGate.Get();
	}

	const bool bAnna = IsBrokenDaggerKnightAllied();
	const bool bPavel = IsLostSpellbookMageAllied();
	if (bAnna || bPavel)
	{
		auto* Boss = World->SpawnActor<AMagicCrystalConstructBoss>(BossLoc + FVector(0, 0, 105), BossRot, SP);
		if (!IsValid(Boss))
		{
			bBossArenaSpawned = false;
			return;
		}
		if (!Boss->GetController()) Boss->SpawnDefaultController();
		if (auto* AI = Cast<AMonsterAIController>(Boss->GetController()); AI && IsValid(TriggeringPlayer))
		{
			AI->SetEncounterTarget(TriggeringPlayer);
			AI->UpdateKnowledge();
		}

		// Both allies get their faction before possession and first replication.
		auto MakeSpawn = [&](bool bMage, const AActor* Other)
		{
			FVector Floor;
			if (!FindSafeBossAllySpawnSpot(World, BossRoomGeo, EntryGate, TriggeringPlayer, Boss, BossLoc, bMage, Floor, Other))
			{
				Floor = IsValid(TriggeringPlayer) ? FMath::Lerp(TriggeringPlayer->GetActorLocation(), BossLoc, .30f)
					: BossLoc + BossRot.Vector() * 440.f;
				Floor.Z = BossLoc.Z;
				if (Other) Floor += FVector::CrossProduct(FVector::UpVector, BossRot.Vector()) * 190.f;
			}
			return FTransform((BossLoc - Floor).GetSafeNormal2D().Rotation(), Floor + FVector(0, 0, 120));
		};
		const auto Handling = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
		if (bAnna)
		{
			const FTransform Spawn = MakeSpawn(false, nullptr);
			if (auto* Ally = World->SpawnActorDeferred<ABlueCrystalKnight>(ABlueCrystalKnight::StaticClass(), Spawn, nullptr, nullptr, Handling))
			{
				Ally->ConfigureAsPlayerAlly(Boss);
				UGameplayStatics::FinishSpawningActor(Ally, Spawn);
				if (!Ally->GetController()) Ally->SpawnDefaultController();
				Ally->HomeLocation = Ally->GetActorLocation();
				Ally->ConfigureAsPlayerAlly(Boss);
				SpawnedAllyBossKnight = Ally;
			}
		}
		if (bPavel)
		{
			const FTransform Spawn = MakeSpawn(true, SpawnedAllyBossKnight.Get());
			if (auto* Ally = World->SpawnActorDeferred<AScorchedFireMage>(AScorchedFireMage::StaticClass(), Spawn, nullptr, nullptr, Handling))
			{
				Ally->ConfigureBookAlly(Boss);
				UGameplayStatics::FinishSpawningActor(Ally, Spawn);
				if (IsValid(Ally))
				{
					if (!Ally->GetController()) Ally->SpawnDefaultController();
					Ally->ConfigureBookAlly(Boss);
					SpawnedAllyBossMage = Ally;
				}
			}
		}
		UE_LOG(LogTemp, Display, TEXT("[MineCavern] R12 construct %s, ally distances (cm, -1 absent): Anna=%.0f Pavel=%.0f"),
			*Boss->GetName(), SpawnedAllyBossKnight.IsValid() ? SpawnedAllyBossKnight->GetDistanceTo(Boss) : -1.f,
			SpawnedAllyBossMage.IsValid() ? SpawnedAllyBossMage->GetDistanceTo(Boss) : -1.f);
		FString Support;
		if (SpawnedAllyBossKnight.IsValid()) Support = TEXT("安娜");
		if (SpawnedAllyBossMage.IsValid()) Support += Support.IsEmpty() ? TEXT("帕维尔") : TEXT("和帕维尔");
		const FString Title = Support.IsEmpty() ? TEXT("击败隐藏首领「魔晶构造体」")
			: FString::Printf(TEXT("与%s并肩击败「魔晶构造体」"), *Support);
		const FString Hint = TEXT("击败魔晶构造体，开启宝库和撤离通路");
		ConfigureThemeRoomEncounter(TEXT("R12"), FText::FromString(Title), FText::FromString(Hint), 1);
		RegisterThemeRoomMonster(TEXT("R12"), Boss, true);
		for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
			if (auto* PC = Cast<AFPSGAMEPlayerController>(It->Get()))
				PC->ClientCloseKeepsakeDialogue(nullptr, Title, Hint);
	}
	else
	{
		// Standard Boss Pool: randomly draws between 「侵蚀骑士·安娜」 and 「侵蚀魔法师·Павел」 (AMagicCrystalConstructBoss is strictly Hidden Boss).
		const TArray<TSubclassOf<ACharacter>> StandardPool = GetStandardMineBossPool();
		const int32 Seed = BoundGenerator.IsValid() ? BoundGenerator->GeneratedSeed : 0;
		FRandomStream BossRng(Seed ^ 0x52313242);
		const TSubclassOf<ACharacter> ChosenBossClass = !StandardPool.IsEmpty()
			? StandardPool[BossRng.RandRange(0, StandardPool.Num() - 1)]
			: TSubclassOf<ACharacter>(ABlueCrystalKnight::StaticClass());

		const FVector BossSpawn = BossLoc + FVector(0.f, 0.f, 120.f);
		if (ACharacter* SpawnedBoss = World->SpawnActor<ACharacter>(ChosenBossClass, BossSpawn, BossRot, SP))
		{
			if (auto* BossKnight = Cast<ABlueCrystalKnight>(SpawnedBoss))
			{
				BossKnight->HomeLocation = BossKnight->GetActorLocation();
			}
			else if (auto* BossMage = Cast<AScorchedFireMage>(SpawnedBoss))
			{
				BossMage->Home = BossMage->GetActorLocation();
			}
			if (!SpawnedBoss->GetController()) SpawnedBoss->SpawnDefaultController();
			if (auto* AI = Cast<AMonsterAIController>(SpawnedBoss->GetController()); AI && IsValid(TriggeringPlayer))
			{
				AI->SetEncounterTarget(TriggeringPlayer);
				AI->UpdateKnowledge();
			}
			const bool bIsScorchedMage = SpawnedBoss->IsA<AScorchedFireMage>();
			const FString BossObjTitle = bIsScorchedMage
				? TEXT("击败断脉矿炉首领「侵蚀魔法师·Павел」")
				: TEXT("击败断脉矿炉首领「侵蚀骑士·安娜」");
			const FString BossObjDetail = bIsScorchedMage
				? TEXT("决战区域铁闸门已封锁 · 击败侵蚀魔法师后开启宝库铁闸门与撤离通路")
				: TEXT("决战区域铁闸门已封锁 · 击败侵蚀骑士后开启宝库铁闸门与撤离通路");
			ConfigureThemeRoomEncounter(
				TEXT("R12"),
				FText::FromString(BossObjTitle),
				FText::FromString(BossObjDetail),
				1);
			RegisterThemeRoomMonster(TEXT("R12"), SpawnedBoss, true);
		}
		UE_LOG(LogTemp, Display, TEXT("[MineCavernProgression] R12 Standard Boss Pool (size=%d, seed=%d) spawned %s."),
			StandardPool.Num(), Seed, *GetNameSafe(ChosenBossClass.Get()));

// L2001-2010
		const bool bAnna = IsBrokenDaggerKnightAllied();
		const bool bPavel = IsLostSpellbookMageAllied();
		Obj.Text = FText::FromString(bAnna || bPavel
			? TEXT("穿过领主铁门，迎战隐藏首领「魔晶构造体」")
			: TEXT("穿过正前方领主铁门，迎战断脉矿炉最终首领"));
		Obj.State = ETrackedObjectiveState::Active;
		Out.Hint = FText::FromString(bAnna && bPavel ? TEXT("安娜和帕维尔将在断脉矿炉与你会合")
			: bAnna ? TEXT("安娜将在断脉矿炉助战")
			: bPavel ? TEXT("帕维尔将在断脉矿炉助战")
			: TEXT("左/中/右三线在此汇合 · 任一路抵达即可直面首领，亦可折返其余支线探索奇遇"));
