// Source/FPSGAME/Dungeons/MineCavernProgressionSubsystem.cpp | UTF-8 LF SHA-256: 5b5a5131ee7d3589a338330d223186c4ca00b59c4a953b404245c2ef8d8563a8

// L728-L748
	const bool bCrimson = EventNode->IsHighRiskCrimsonEvent() && !EventNode->IsMimicCaller();
	if (bCrimson)
	{
		EventNode->SetLocksExitGate(true);
		Binding.ResolvedHandle = EventNode->OnEventResolved.AddUObject(
			this, &UMineCavernProgressionSubsystem::HandleCrimsonEventResolvedCallback);
	}
	else
	{
		EventNode->SetLocksExitGate(false);
	}

	if (FMineCavernRoomProgressRep* Prog = FindProgressMutable(RoomCode))
	{
		Prog->bHasCrimsonEventLock = bCrimson;
		Prog->bHasGoldEvent = !bCrimson && !EventNode->IsMimicCaller();
		Prog->EventDisplayName = EventNode->GetDisplayName();
		Prog->bEventResolved = EventNode->bConsumedOnServer;
		PushProgressToGenerator();
	}
}

// L1441-L1459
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
		}
