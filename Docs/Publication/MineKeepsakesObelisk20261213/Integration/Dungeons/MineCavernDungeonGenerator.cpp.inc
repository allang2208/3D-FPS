// Source/FPSGAME/Dungeons/MineCavernDungeonGenerator.cpp
// Host SHA-256 (UTF-8, LF) 07afbf2b7d9e1d74732c4bf10d42c8cfb0633393a722b5ea0e2ad832348b6572

// L4131-4132
	DOREPLIFETIME(AMineCavernDungeonGenerator, bBrokenDaggerKnightAllied);
	DOREPLIFETIME(AMineCavernDungeonGenerator, bLostSpellbookMageAllied);

// L4273-4274
		bBrokenDaggerKnightAllied = false;
		bLostSpellbookMageAllied = false;

// L4535-4536
		const FName BookEventId(TEXT("lostSpellbook"));
		const FName BrokenDaggerEventId(TEXT("brokenCrystalDagger"));

// L4685
				|| Ev == BrokenDaggerEventId || Ev == BookEventId

// L4705
			if (Ev == BrokenDaggerEventId || Ev == BookEventId) return Spec->bIsBlueCrystalRoom;

// L6382-6388
			else if ((Planned.EventId == FName(TEXT("brokenCrystalDagger")) || Planned.EventId == FName(TEXT("lostSpellbook"))) && !Spec.bIsBlueCrystalRoom)
			{
				Planned.EventId = FName(TEXT("exposedCrystalVein"));
				Planned.bIsUniversal = false;
				Planned.EditorLabel = DungeonEventPoolRouter::GetEventEditorLabel(Planned.EventId);
			}
		}

// L6524-6557
			else if (Planned.EventId == FName(TEXT("lostSpellbook")) || Planned.EventId == FName(TEXT("brokenCrystalDagger")) || Planned.EventId == FName(TEXT("resonantStalactite")) || Planned.EventId == FName(TEXT("strangeCaveMushroom")) || Planned.EventId == FName(TEXT("symbioticAltar")))
			{
				// 5-point radial ground seating (center + 4 perimeter ring probes at R=76 cm) so wide crystal rings &
				// tapered travertine/gravel skirts embed cleanly into uneven wet/crystal cavern floors with 0.0 cm gap!
				FCollisionQueryParams TraceParams(SCENE_QUERY_STAT(MineCavernBrokenDaggerSnap), true);
				FHitResult CenterHit;
				double CenterZ = SpawnLoc.Z;
				if (World->LineTraceSingleByChannel(CenterHit, AnchorWorld + FVector(0, 0, 180), AnchorWorld - FVector(0, 0, 240), ECC_Visibility, TraceParams))
				{
					CenterZ = CenterHit.ImpactPoint.Z;
				}
				const double YawRad = FMath::DegreesToRadians(BaseYawDeg);
				const FVector Fwd(FMath::Cos(YawRad), FMath::Sin(YawRad), 0.0);
				const FVector Right(-FMath::Sin(YawRad), FMath::Cos(YawRad), 0.0);
				static const FVector2D RingOffsets[] = {
					FVector2D( 76.0,   0.0),
					FVector2D(-76.0,   0.0),
					FVector2D(  0.0,  76.0),
					FVector2D(  0.0, -76.0)
				};
				double MinRingZ = CenterZ;
				for (const FVector2D& RO : RingOffsets)
				{
					const FVector ProbeXY = AnchorWorld + Fwd * RO.X + Right * RO.Y;
					FHitResult RingHit;
					if (World->LineTraceSingleByChannel(RingHit, ProbeXY + FVector(0, 0, 180), ProbeXY - FVector(0, 0, 240), ECC_Visibility, TraceParams)
						&& RingHit.ImpactNormal.Z >= 0.65f)
					{
						const double ClampedZ = FMath::Clamp(static_cast<double>(RingHit.ImpactPoint.Z), CenterZ - 11.0, CenterZ + 11.0);
						MinRingZ = FMath::Min(MinRingZ, ClampedZ);
					}
				}
				SpawnLoc.Z = FMath::Min(CenterZ, MinRingZ + 1.5);
			}

// L7292-7307
					if (Ev->IsBrokenCrystalDagger() || Ev->IsLostSpellbook())
					{
						// Both keepsakes always spawn monsters on Option 1/2: pre-spawn Entry (incoming) & Exit gates OPEN so they slam shut cleanly!
						SpawnPortcullisAt(RoomCode, TEXT("Entry"), EMineCavernGateMode::ThemeCombatEntry,
							PR.WorldEntry.Pos, PR.WorldEntry.YawDeg, false, true, true, true);
						if (Spec.bHasExit)
						{
							SpawnPortcullisAt(RoomCode, TEXT("Exit"), EMineCavernGateMode::ThemeCombatExit,
								PR.WorldExit.Pos, PR.WorldExit.YawDeg, false, true, false, false);
						}
						for (const MineCavernGen::FNamedSocketSpec& EX : PR.WorldExtraExits)
						{
							SpawnPortcullisAt(RoomCode, EX.Name.IsEmpty() ? TEXT("Exit_Side") : EX.Name,
								EMineCavernGateMode::ThemeCombatExit, EX.Pos, EX.YawDeg, false, true, false, false);
						}
					}

// L8426-8429
	if (UpperQuery == TEXT("LOSTSPELLBOOK") || UpperQuery == TEXT("BOOK") || RawQuery.Contains(TEXT("魔法书")))
		return TeleportToKeepsake(PC, TEXT("lostSpellbook"), OutStatus);
	if (UpperQuery == TEXT("BROKENCRYSTALDAGGER") || UpperQuery == TEXT("DAGGER") || RawQuery.Contains(TEXT("匕首")))
		return TeleportToKeepsake(PC, TEXT("brokenCrystalDagger"), OutStatus);

// L8623-8737
bool AMineCavernDungeonGenerator::TeleportToKeepsake(APlayerController* PC, FName EventId, FString& OutStatus)
{
	APawn* Pawn = PC ? PC->GetPawn() : nullptr;
	if (!HasAuthority() || !Pawn || !StreamingState.IsValid())
	{
		OutStatus = TEXT("请先在单机或主机进入白崖深窟，等待房间生成。");
		return false;
	}
	auto& State = *StreamingState;
	int32 Selected = INDEX_NONE;
	int32 BestScore = -1;
	bool bDebug = true;
	// Prefer the real draw, even if already completed. Debug-only substitutions
	// never replace the other keepsake, a consumed node or a special room.
	for (int32 Index = 0; Index < State.Solved.Rooms.Num(); ++Index)
	{
		const auto& Room = State.Solved.Rooms[Index];
		const auto* Spec = Room.Spec;
		const int32* Ord = State.RoomEventOrderIndex.Find(Index);
		if (!Spec || !Ord || !State.PlannedTransitionEvents.IsValidIndex(*Ord)
			|| Spec->Role != TEXT("small_transition") || Spec->Code == TEXT("M4")
			|| !Spec->EventAnchors.Contains(TEXT("E_EventProp")) || !Spec->EventAnchors.Contains(TEXT("E_EventPropLookAt"))) continue;
		const FName Code(*Spec->Code);
		const auto* Live = State.SpawnedRoomEvents.FindRef(Code).Get();
		const FName Existing = Live ? Live->EventId : State.PlannedTransitionEvents[*Ord].EventId;
		if (Existing == EventId)
		{
			Selected = Index;
			bDebug = false;
			break;
		}
		if (Existing == TEXT("lostSpellbook") || Existing == TEXT("brokenCrystalDagger")
			|| Room.bTreasureVaultActive || Room.bMimicCallerActive || Existing == TEXT("abandonedOreCart")
			|| (Live && (Live->bConsumedOnServer || Live->IsHighRiskCrimsonEvent()))) continue;
		const int32 Score = (Spec->bIsBlueCrystalRoom ? 8 : 0) + (Existing.IsNone() ? 4 : 0) + (Live ? 0 : 1);
		if (Score > BestScore) { Selected = Index; BestScore = Score; }
	}
	if (Selected == INDEX_NONE)
	{
		OutStatus = TEXT("本局没有可用的事件房，请重新进入矿洞。");
		return false;
	}
	const auto& Room = State.Solved.Rooms[Selected];
	const auto& Spec = *Room.Spec;
	const FName Code(*Spec.Code);
	const int32 Zone = FMath::Clamp(Room.ZoneId, 0, FMineCavernStreamingState::NumZones - 1);
	if (bDebug)
		State.PlannedTransitionEvents[State.RoomEventOrderIndex.FindChecked(Selected)] =
			{EventId, false, DungeonEventPoolRouter::GetEventEditorLabel(EventId)};
	if (!State.ZoneMaterialized[Zone])
	{
		MaterializeZone(Zone, false);
		RefreshActiveZoneNavMeshBounds();
	}
	auto* Node = State.SpawnedRoomEvents.FindRef(Code).Get();
	if (bDebug && (!Node || Node->EventId != EventId))
	{
		// Zone already live. Use a fresh actor so no old event animation, audio
		// or replicated interaction state can survive the substitution.
		FVector Pos = Room.WorldTf.TransformPosition(Spec.EventAnchors.FindChecked(TEXT("E_EventProp")));
		const FVector Look = Room.WorldTf.TransformPosition(Spec.EventAnchors.FindChecked(TEXT("E_EventPropLookAt")));
		const FRotator Rot = (Look - Pos).GetSafeNormal2D().Rotation();
		FCollisionQueryParams FloorQuery(SCENE_QUERY_STAT(KeepEventFloor), true, Pawn);
		if (Node) FloorQuery.AddIgnoredActor(Node);
		FHitResult Floor;
		if (GetWorld()->LineTraceSingleByChannel(Floor, Pos + FVector(0,0,160), Pos - FVector(0,0,280), ECC_WorldStatic, FloorQuery))
			Pos.Z = Floor.ImpactPoint.Z;
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		auto* Fresh = GetWorld()->SpawnActor<ADungeonRandomEventNode>(Pos, Rot, Params);
		if (Fresh)
		{
			Fresh->ConfigureEvent(EventId, Spec.Code, GeneratedSeed ^ GetTypeHash(Spec.Code), TEXT("D"));
			Fresh->Tags.AddUnique(MineCavernGen::GeneratedActorTag);
			Fresh->Tags.AddUnique(TEXT("DungeonEvent.MineExclusive"));
			TArray<FVector> Anchors;
			for (const TCHAR* Key : {TEXT("E_SpawnA"), TEXT("E_SpawnB"), TEXT("E_SpawnC"), TEXT("E_FlankA"), TEXT("E_FlankB")})
				if (const auto* Local = Spec.EventAnchors.Find(Key)) Anchors.Add(Room.WorldTf.TransformPosition(*Local));
			Fresh->SetAmbushSpawnAnchors(Anchors);
			GeneratedActors.Add(Fresh);
			State.SpawnedRoomEvents.Add(Code, Fresh);
			if (auto* Prog = UMineCavernProgressionSubsystem::Get(GetWorld())) Prog->RegisterRoomEventNode(Code, Fresh);
			if (Node) Node->Destroy();
			Node = Fresh;
		}
	}
	if (!IsValid(Node) || Node->EventId != EventId)
	{
		OutStatus = TEXT("事件节点尚未加载，请稍后重试。");
		return false;
	}
	EnsureRoomCombatGatesSpawned(Code);
	const FVector Origin = Node->GetActorLocation();
	const auto* Cap = Pawn->FindComponentByClass<UCapsuleComponent>();
	const float HalfHeight = Cap ? Cap->GetScaledCapsuleHalfHeight() : 96.f;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(KeepsakeTeleport), true, Pawn);
	Q.AddIgnoredActor(Node);
	for (float Angle : {0.f, 30.f, -30.f, 60.f, -60.f, 90.f, -90.f})
	{
		const FVector Spot = Origin + Node->GetActorForwardVector().RotateAngleAxis(Angle, FVector::UpVector) * 215.f;
		FHitResult Floor;
		if (!GetWorld()->LineTraceSingleByChannel(Floor, Spot + FVector(0,0,145), Spot - FVector(0,0,220), ECC_WorldStatic, Q)
			|| Floor.ImpactNormal.Z < .65f) continue;
		const FVector Stand = Floor.ImpactPoint + FVector(0,0,HalfHeight + 4.f);
		const FRotator Face = (Origin - Stand).GetSafeNormal2D().Rotation();
		if (!Pawn->TeleportTo(Stand, Face, false, false)) continue;
		if (auto* Character = Cast<ACharacter>(Pawn)) Character->GetCharacterMovement()->StopMovementImmediately();
		PC->SetControlRotation(FRotator(-18.f, Face.Yaw, 0.f));
		UpdateZoneStreamingAndLights();
		OutStatus = FString::Printf(TEXT("已传送至%s · %s%s"), *Node->GetDisplayName(), *Spec.Code,
			Node->bConsumedOnServer ? TEXT("（本局已完成）") : bDebug ? TEXT("（本局临时替换）") : TEXT(""));
		return true;
	}
	return TeleportPlayerToRoom(PC, Spec.Code, true, OutStatus);
}
