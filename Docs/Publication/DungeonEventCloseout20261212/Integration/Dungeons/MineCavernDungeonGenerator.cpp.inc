// Source/FPSGAME/Dungeons/MineCavernDungeonGenerator.cpp | UTF-8 LF SHA-256: 22ff264dcb7fb1f24f97fe71ebc0a519cffc5b16bdca878623dc7de3613d8128

// L4047-L4050
	TArray<TWeakObjectPtr<UBoxComponent>> M4BridgeAirWallComps;
	TArray<TWeakObjectPtr<UStaticMeshComponent>> M4BridgeRepairSpanComps;
	bool bM4BridgeAirWallsEnabled = true;
	bool bM4BridgeRepaired = false;

// L4211-L4221
void AMineCavernDungeonGenerator::OnRep_RoomProgress()
{
	// Seed, node and room progress travel independently. Replay only the durable repair;
	// never let older room progress undo a more recent node update.
	if (!StreamingState.IsValid() || StreamingState->bM4BridgeRepaired) return;
	if (ReplicatedRoomProgress.ContainsByPredicate([](const FMineCavernRoomProgressRep& Room)
		{ return Room.RoomCode == TEXT("M4") && Room.bHasCrimsonEventLock && Room.bEventResolved; }))
	{
		SetM4BridgeRepaired(true);
	}
}

// L4484-L4527
	// =========================================================================
	// Two-Stage Zero-Duplicate Event Placement (Constrained-First -> Free-Fill):
	//   Stage 1: Lock M4_ChasmTimberBridge -> cursedBrokenBridge first.
	//   Stage 2: Draw a strictly zero-duplicate event bag for all non-M4 rooms.
	//   Stage 3: Place all room-constrained events FIRST into their eligible rooms
	//            via MRV + multi-tag avoidance + exact Kuhn bipartite matching
	//            (mathematically zero conflicts even on overlapping multi-tag rooms like M20).
	//   Stage 4: Shuffle & place all unconstrained events (5 Universal + 11 unbound Exclusive)
	//            into the remaining unoccupied transition rooms.
	// =========================================================================
	TArray<int32> SmallRoomIndices;
	TArray<int32> NonM4SlotIndices;
	int32 M4SlotIdx = INDEX_NONE;
	int32 EvOrder = 0;
	for (int32 ri = 0; ri < State->Solved.Rooms.Num(); ++ri)
	{
		const MineCavernGen::FPlacedRoomPlan& PR = State->Solved.Rooms[ri];
		if (PR.Spec && PR.Spec->Role == TEXT("small_transition"))
		{
			const int32 SlotIdx = EvOrder++;
			SmallRoomIndices.Add(ri);
			State->RoomEventOrderIndex.Add(ri, SlotIdx);
			if (PR.Spec->Code == TEXT("M4") || PR.Spec->Id.Contains(TEXT("ChasmTimberBridge")))
			{
				M4SlotIdx = SlotIdx;
			}
			else
			{
				NonM4SlotIndices.Add(SlotIdx);
			}
		}
	}

	const TArray<FDungeonPlannedEvent> NonM4Bag = DungeonEventPoolRouter::PlanRoomEvents(
		EDungeonEventScope::AbandonedMine, NonM4SlotIndices.Num(), EffectiveSeed);

	State->PlannedTransitionEvents.Init(FDungeonPlannedEvent{ NAME_None, false, TEXT("None") }, SmallRoomIndices.Num());
	if (M4SlotIdx != INDEX_NONE && State->PlannedTransitionEvents.IsValidIndex(M4SlotIdx))
	{
		const FName BridgeEventId(TEXT("cursedBrokenBridge"));
		State->PlannedTransitionEvents[M4SlotIdx] = {
			BridgeEventId, false, DungeonEventPoolRouter::GetEventEditorLabel(BridgeEventId)
		};
	}

// L4681-L4870
		auto IsRoomBoundEvent = [&](FName Ev) -> bool
		{
			return Ev == CartEventId
				|| Ev == MimicCallerEventId
				|| Ev == BrokenDaggerEventId || Ev == BookEventId
				|| Ev == TreasureVaultEventId
				|| Ev == MushroomEventId
				|| Ev == WinchEventId
				|| Ev == SpringEventId
				|| Ev == ResonantEventId;
		};

		auto IsEventEligibleForPlacedRoom = [&](FName Ev, const MineCavernGen::FPlacedRoomPlan& PR) -> bool
		{
			const MineCavernGen::FRoomSpec* Spec = PR.Spec;
			if (Ev.IsNone()) return true;
			if (!Spec) return false;
			const bool bIsM4 = (Spec->Code == TEXT("M4") || Spec->Id.Contains(TEXT("ChasmTimberBridge")));
			if (Ev == BridgeEventId) return bIsM4;
			if (bIsM4) return false;
			if (Ev == CartEventId) return Spec->bHasMineRail;
			if (Ev == SpringEventId || Ev == ResonantEventId) return Spec->bIsWetKarstRoom;
			if (Ev == MushroomEventId) return Spec->bIsWaterTransitionRoom;
			if (Ev == WinchEventId) return Spec->bIsTimberShoringRoom;
			if (Ev == BrokenDaggerEventId || Ev == BookEventId) return Spec->bIsBlueCrystalRoom;
			if (Ev == TreasureVaultEventId) return PR.bTreasureVaultEligible;
			if (Ev == MimicCallerEventId) return PR.bMimicCallerEligible;
			return true;
		};

		// Count how many distinct bound-event categories a room qualifies for (prefer pure single-tag rooms first
		// so multi-tag crossroads rooms like M20 [water+wet+crystal] stay available for scarcer events).
		auto RoomTagMultiplicity = [](const MineCavernGen::FRoomSpec* Spec) -> int32
		{
			if (!Spec) return 0;
			int32 Tags = 0;
			if (Spec->bHasMineRail) ++Tags;
			if (Spec->bIsBlueCrystalRoom) ++Tags;
			if (Spec->bIsWaterTransitionRoom) ++Tags;
			if (Spec->bIsTimberShoringRoom) ++Tags;
			if (Spec->bIsWetKarstRoom) ++Tags;
			return Tags;
		};

		FRandomStream PlaceRng(EffectiveSeed ^ 0x42494E44);

		// Split drawn bag into room-bound events vs unconstrained events
		TArray<FDungeonPlannedEvent> BoundEvents;
		TArray<FDungeonPlannedEvent> FreeEvents;
		for (const FDungeonPlannedEvent& Ev : NonM4Bag)
		{
			if (!Ev.EventId.IsNone() && IsRoomBoundEvent(Ev.EventId))
			{
				BoundEvents.Add(Ev);
			}
			else
			{
				FreeEvents.Add(Ev);
			}
		}

		// Build per-bound-event eligible room lists (ordered by lowest tag multiplicity, randomized within ties)
		TArray<TArray<int32>> BoundCandidates;
		BoundCandidates.SetNum(BoundEvents.Num());
		for (int32 bi = 0; bi < BoundEvents.Num(); ++bi)
		{
			TArray<int32> Cands;
			for (int32 SlotIdx : NonM4SlotIndices)
			{
				const MineCavernGen::FPlacedRoomPlan& PR = State->Solved.Rooms[SmallRoomIndices[SlotIdx]];
				if (IsEventEligibleForPlacedRoom(BoundEvents[bi].EventId, PR))
				{
					Cands.Add(SlotIdx);
				}
			}
			// Shuffle first, then stable-sort by tag multiplicity ascending
			for (int32 i = Cands.Num() - 1; i > 0; --i)
			{
				const int32 j = PlaceRng.RandRange(0, i);
				if (i != j) Cands.Swap(i, j);
			}
			Cands.StableSort([&](int32 SlotA, int32 SlotB)
			{
				return RoomTagMultiplicity(State->Solved.Rooms[SmallRoomIndices[SlotA]].Spec)
					< RoomTagMultiplicity(State->Solved.Rooms[SmallRoomIndices[SlotB]].Spec);
			});
			BoundCandidates[bi] = MoveTemp(Cands);
		}

		// Order BoundEvents by Minimum Remaining Values (fewest eligible rooms first)
		TArray<int32> BoundOrder;
		BoundOrder.Reserve(BoundEvents.Num());
		for (int32 bi = 0; bi < BoundEvents.Num(); ++bi) BoundOrder.Add(bi);
		BoundOrder.StableSort([&](int32 A, int32 B)
		{
			return BoundCandidates[A].Num() < BoundCandidates[B].Num();
		});

		// Stage 3: Exact Maximum Bipartite Matching (Kuhn augmenting paths) for ALL room-bound events
		TMap<int32, int32> RoomToBoundIdx; // NonM4 SlotIdx -> index in BoundEvents
		TFunction<bool(int32, TSet<int32>&)> TryAugment = [&](int32 BoundIdx, TSet<int32>& VisitedRooms) -> bool
		{
			for (int32 SlotIdx : BoundCandidates[BoundIdx])
			{
				if (VisitedRooms.Contains(SlotIdx)) continue;
				VisitedRooms.Add(SlotIdx);
				const int32* Occupant = RoomToBoundIdx.Find(SlotIdx);
				if (!Occupant || TryAugment(*Occupant, VisitedRooms))
				{
					RoomToBoundIdx.Add(SlotIdx, BoundIdx);
					return true;
				}
			}
			return false;
		};

		TSet<FName> AlreadyPlanned;
		if (M4SlotIdx != INDEX_NONE) AlreadyPlanned.Add(BridgeEventId);
		for (const FDungeonPlannedEvent& E : FreeEvents)
		{
			if (!E.EventId.IsNone()) AlreadyPlanned.Add(E.EventId);
		}

		int32 UnmatchedBoundCount = 0;
		for (int32 bi : BoundOrder)
		{
			TSet<int32> Visited;
			if (TryAugment(bi, Visited))
			{
				AlreadyPlanned.Add(BoundEvents[bi].EventId);
			}
			else
			{
				// Seed physically lacks enough eligible rooms for this bound event -> substitute an UNUSED unconstrained event!
				++UnmatchedBoundCount;
				FDungeonPlannedEvent Sub{ NAME_None, false, TEXT("None") };
				TArray<FName> UnusedFreeExcl;
				for (const FName& Ev : DungeonEventPoolRouter::GetExclusivePool(EDungeonEventScope::AbandonedMine))
				{
					if (!IsRoomBoundEvent(Ev) && !AlreadyPlanned.Contains(Ev)) UnusedFreeExcl.Add(Ev);
				}
				if (UnusedFreeExcl.Num() > 0)
				{
					const FName Pick = UnusedFreeExcl[PlaceRng.RandRange(0, UnusedFreeExcl.Num() - 1)];
					Sub = { Pick, false, DungeonEventPoolRouter::GetEventEditorLabel(Pick) };
					AlreadyPlanned.Add(Pick);
				}
				else
				{
					TArray<FName> UnusedFreeUniv;
					for (const FName& Ev : DungeonEventPoolRouter::GetUniversalPool())
					{
						if (!AlreadyPlanned.Contains(Ev)) UnusedFreeUniv.Add(Ev);
					}
					if (UnusedFreeUniv.Num() > 0)
					{
						const FName Pick = UnusedFreeUniv[PlaceRng.RandRange(0, UnusedFreeUniv.Num() - 1)];
						Sub = { Pick, true, DungeonEventPoolRouter::GetEventEditorLabel(Pick) };
						AlreadyPlanned.Add(Pick);
					}
				}
				FreeEvents.Add(Sub);
			}
		}

		// Commit Stage 3 matched bound events into their exact rooms
		for (const TPair<int32, int32>& Pair : RoomToBoundIdx)
		{
			State->PlannedTransitionEvents[Pair.Key] = BoundEvents[Pair.Value];
		}

		// Stage 4: Collect all remaining unoccupied non-M4 rooms & fill randomly with unconstrained FreeEvents!
		TArray<int32> RemainingSlots;
		for (int32 SlotIdx : NonM4SlotIndices)
		{
			if (!RoomToBoundIdx.Contains(SlotIdx))
			{
				RemainingSlots.Add(SlotIdx);
			}
		}
		for (int32 i = FreeEvents.Num() - 1; i > 0; --i)
		{
			const int32 j = PlaceRng.RandRange(0, i);
			if (i != j) FreeEvents.Swap(i, j);
		}
		for (int32 k = 0; k < RemainingSlots.Num() && k < FreeEvents.Num(); ++k)
		{
			State->PlannedTransitionEvents[RemainingSlots[k]] = FreeEvents[k];
		}

// L5232-L5234
	// A joining client may have received the resolved M4 node before the seed built StreamingState.
	// Seed the new streaming state before any zone creates its collision or bridge span.
	if (!HasAuthority()) OnRep_RoomProgress();

// L5798-L5802
	const bool bIsM4BrokenBridgeRoom = (Spec.Code == TEXT("M4") || Spec.Id.Contains(TEXT("ChasmTimberBridge")));
	if (bIsM4BrokenBridgeRoom)
	{
		State.ChasmRoomInvTransforms.Add(PR.WorldTf.Inverse());
	}

// L5809-L5870
	if (bIsM4BrokenBridgeRoom)
	{
		// Razor-thin (8 cm) full-width invisible Pawn/Vehicle-blocking air wall dead-center over M4's abyss chasm
		// (X=1006..1014, Y=-1200..+1200 extending deep into BOTH cavern walls, Z=-460..+980):
		//   - Thin X extent (4 cm half-thickness) keeps the collision plane >=124 cm past the farthest broken splinter
		//     tips (X~882 / X~1138), so jumping players hit mid-air strictly over empty abyss with zero bridge snag!
		//   - Runs deterministically on BOTH Server (including Dedicated Server) and Clients -> 0 prediction desync!
		//   - Completely prevents jumping across the broken gap OR sneaking around via the East cliff shelf until repaired.
		//   - Ignores Visibility/Camera/Projectiles/NavMesh so aiming, line of sight, and cameras stay unaffected.
		UBoxComponent* AirWall = NewObject<UBoxComponent>(RoomActor, TEXT("M4_BrokenBridgeAirWall"), RF_Transactional);
		RoomActor->AddInstanceComponent(AirWall);
		AirWall->SetupAttachment(RoomActor->GetRootComponent());
		AirWall->InitBoxExtent(FVector(4.0, 1200.0, 720.0));
		AirWall->SetRelativeTransform(FTransform(FRotator::ZeroRotator, FVector(1010.0, 0.0, 260.0)) * PR.WorldTf);
		AirWall->SetMobility(MeshMobility);
		AirWall->SetCollisionObjectType(ECC_WorldStatic);
		AirWall->SetCollisionResponseToAllChannels(ECR_Ignore);
		AirWall->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
		AirWall->SetCollisionResponseToChannel(ECC_Vehicle, ECR_Block);
		const bool bWallActive = State.bM4BridgeAirWallsEnabled && !State.bM4BridgeRepaired;
		AirWall->SetCollisionEnabled(bWallActive ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
		AirWall->SetGenerateOverlapEvents(false);
		AirWall->SetCanEverAffectNavigation(false);
		AirWall->SetHiddenInGame(true);
		AirWall->SetVisibility(false);
		AirWall->ComponentTags.Add(FName(TEXT("M4.BrokenBridgeAirWall")));
		AirWall->RegisterComponent();
		State.M4BridgeAirWallComps.Add(AirWall);

		// Modular restored middle bridge span (SM_CAV_M4_BridgeRepairSpan): hidden & NoCollision while broken,
		// snaps visible & walkable (BlockAll/QueryAndPhysics) the moment cursedBrokenBridge is repaired!
		if (UStaticMesh* RepairMesh = LoadCavernMeshCached(
			State, TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_M4_BridgeRepairSpan")))
		{
			UStaticMeshComponent* RepairSMC = NewObject<UStaticMeshComponent>(RoomActor, TEXT("M4_BridgeRepairSpan"), RF_Transactional);
			RoomActor->AddInstanceComponent(RepairSMC);
			RepairSMC->SetupAttachment(RoomActor->GetRootComponent());
			RepairSMC->SetStaticMesh(RepairMesh);
			RepairSMC->SetRelativeTransform(PR.WorldTf);
			RepairSMC->SetMobility(EComponentMobility::Movable);
			RepairSMC->SetCastShadow(true);
			RepairSMC->bAffectDistanceFieldLighting = false;
			RepairSMC->bReceivesDecals = false;
			if (State.bM4BridgeRepaired)
			{
				RepairSMC->SetCollisionProfileName(TEXT("BlockAll"));
				RepairSMC->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
				RepairSMC->SetHiddenInGame(false);
				RepairSMC->SetVisibility(true);
			}
			else
			{
				RepairSMC->SetCollisionProfileName(TEXT("NoCollision"));
				RepairSMC->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				RepairSMC->SetHiddenInGame(true);
				RepairSMC->SetVisibility(false);
			}
			RepairSMC->ComponentTags.Add(FName(TEXT("M4.BridgeRepairSpan")));
			RepairSMC->RegisterComponent();
			State.M4BridgeRepairSpanComps.Add(RepairSMC);
		}
	}

// L8139-L8188
void AMineCavernDungeonGenerator::SetM4BridgeAirWallsEnabled(bool bEnabled)
{
	if (!StreamingState.IsValid())
	{
		return;
	}
	StreamingState->bM4BridgeAirWallsEnabled = bEnabled;
	const ECollisionEnabled::Type NewCol = (bEnabled && !StreamingState->bM4BridgeRepaired)
		? ECollisionEnabled::QueryAndPhysics
		: ECollisionEnabled::NoCollision;
	for (const TWeakObjectPtr<UBoxComponent>& WeakAW : StreamingState->M4BridgeAirWallComps)
	{
		if (UBoxComponent* AW = WeakAW.Get())
		{
			AW->SetCollisionEnabled(NewCol);
		}
	}
}

void AMineCavernDungeonGenerator::SetM4BridgeRepaired(bool bRepaired)
{
	if (!StreamingState.IsValid())
	{
		return;
	}
	StreamingState->bM4BridgeRepaired = bRepaired;
	SetM4BridgeAirWallsEnabled(!bRepaired);

	for (const TWeakObjectPtr<UStaticMeshComponent>& WeakSpan : StreamingState->M4BridgeRepairSpanComps)
	{
		if (UStaticMeshComponent* Span = WeakSpan.Get())
		{
			if (bRepaired)
			{
				Span->SetCollisionProfileName(TEXT("BlockAll"));
				Span->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
				Span->SetHiddenInGame(false);
				Span->SetVisibility(true);
			}
			else
			{
				Span->SetCollisionProfileName(TEXT("NoCollision"));
				Span->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				Span->SetHiddenInGame(true);
				Span->SetVisibility(false);
			}
			Span->MarkRenderStateDirty();
		}
	}
}
