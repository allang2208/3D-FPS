// Source/FPSGAME/FPSGAMEPlayerController.cpp | UTF-8 LF SHA-256: 8af3b0ebc90ee38a5a966e1ed2e54af726c35a8b8df57a997f136857a8e927b3

// L1935-L1953
    ActiveDungeonEventDialogue->Configure(
        Node,
        [this, WeakNode, DialogueId = DungeonEventDialogueId](int32 ChoiceIndex)
        {
            if (DialogueId != DungeonEventDialogueId) return;
            if(WeakNode.IsValid())
            {
                ServerResolveDungeonRandomEvent(WeakNode.Get(), ChoiceIndex, DialogueId);
            }
            else
            {
                CloseDungeonRandomEvent();
            }
        },
        [this, DialogueId = DungeonEventDialogueId]()
        {
            if (DialogueId == DungeonEventDialogueId) CloseDungeonRandomEvent();
        });

// L1979-L1989
void AFPSGAMEPlayerController::CloseDungeonRandomEvent()
{
    ++DungeonEventDialogueId;
    ADungeonRandomEventNode* CompletedCovenantNode = nullptr;
    if (bActiveDialogueIsKeepsakeCovenant)
    {
        CompletedCovenantNode = PendingKeepsakeCovenantNode.Get();
        bActiveDialogueIsKeepsakeCovenant = false;
        PendingKeepsakeCovenantNode.Reset();
    }

// L2026-L2031

    if (IsValid(CompletedCovenantNode))
    {
        ServerFinishKeepsakeDialogue(CompletedCovenantNode);
    }
}

// L2033-L2057
void AFPSGAMEPlayerController::ClientOpenKeepsakeDialogue_Implementation(ADungeonRandomEventNode* Node, bool bBook)
{
    if (!IsLocalController() || GetNetMode() == NM_DedicatedServer || !IsValid(Node))
    {
        return;
    }
    if (IsGameMenuOpen())
    {
        CloseGameMenu();
    }
    // Clear any stale non-covenant dungeon event modal without firing a premature covenant finish.
    bActiveDialogueIsKeepsakeCovenant = false;
    PendingKeepsakeCovenantNode.Reset();
    CloseDungeonRandomEvent();

    ActiveDungeonEventDialogue = CreateWidget<UColdSteelDungeonEventDialogue>(this);
    if (!ActiveDungeonEventDialogue)
    {
        ServerFinishKeepsakeDialogue(Node);
        return;
    }

    ActiveDungeonEventNode = Node;
    PendingKeepsakeCovenantNode = Node;
    bActiveDialogueIsKeepsakeCovenant = true;

// L2137-L2164
void AFPSGAMEPlayerController::ClientCloseKeepsakeDialogue_Implementation(
    ADungeonRandomEventNode* Node,
    const FString& BannerTitle,
    const FString& BannerDetail)
{
    if (!IsLocalController() || GetNetMode() == NM_DedicatedServer)
    {
        return;
    }
    if (bActiveDialogueIsKeepsakeCovenant && (!PendingKeepsakeCovenantNode.IsValid() || (IsValid(Node) && PendingKeepsakeCovenantNode.Get() == Node)))
    {
        bActiveDialogueIsKeepsakeCovenant = false;
        PendingKeepsakeCovenantNode.Reset();
        CloseDungeonRandomEvent();
    }
    if (!BannerTitle.IsEmpty())
    {
        if (auto* Model = GetGameInstance() ? GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr)
        {
            Model->PostBannerNotice(
                BannerTitle,
                BannerDetail,
                FString(),
                5.5f,
                EColdSteelNoticeTone::Success);
        }
    }
}

// L2177-L2206
void AFPSGAMEPlayerController::ClientDungeonRandomEventResult_Implementation(
    ADungeonRandomEventNode* Node,
    uint32 DialogueId,
    uint8 OutcomeType,
    const FString& ResultNarrative,
    const FString& SummaryBadge,
    int32 RevealDepth,
    bool bConsumed)
{
    if (!IsLocalController() || GetNetMode() == NM_DedicatedServer) return;
    const EDungeonEventOutcomeType Outcome=static_cast<EDungeonEventOutcomeType>(OutcomeType);
    const bool bCurrent = DialogueId == DungeonEventDialogueId && ActiveDungeonEventDialogue && !bActiveDialogueIsKeepsakeCovenant;
    if (!IsValid(Node) || (bCurrent && ActiveDungeonEventNode.Get() != Node))
    {
        if (bCurrent) CloseDungeonRandomEvent();
        return;
    }
    // The listen host already applied the completion on authority. Remote clients may receive the RPC before OnRep.
    if (bCurrent && bConsumed && !HasAuthority() && !Node->bConsumedOnServer) Node->MarkCompletedLocally(this);

    if (bCurrent && Outcome != EDungeonEventOutcomeType::None)
    {
        ADungeonRandomEventNode::PlayOutcomeCue(this, Outcome);
    }
    const bool bAmbush = Outcome == EDungeonEventOutcomeType::TrapAmbush;
    if (RevealDepth > 0)
    {
        ClientRevealDungeonMapNodes_Implementation(RevealDepth, bCurrent && !bAmbush, Node->GetDisplayName(), SummaryBadge);
    }
    if (!bCurrent || DialogueId != DungeonEventDialogueId) return;

// L2217-L2235
    if(bAmbush)
    {
        if(auto* Model=GetGameInstance()?GetGameInstance()->GetSubsystem<UColdSteelStatusModel>():nullptr)
        {
	const FString AmbushTitle = IsValid(Node)
		? (Node->IsBrokenCrystalDagger()
			? FString::Printf(TEXT("%s · 残刃异动！"), *Node->GetDisplayName())
			: Node->IsLostSpellbook() ? TEXT("遗失的魔法书 · 矿脉异动！") : (Node->IsEerieMirror()
				? FString::Printf(TEXT("%s · 首领「镜中虚影」现身！"), *Node->GetDisplayName())
				: FString::Printf(TEXT("%s · 遭遇伏击！"), *Node->GetDisplayName())))
		: TEXT("遭遇伏击！");
            Model->PostBannerNotice(
                AmbushTitle,
                SummaryBadge.IsEmpty() ? TEXT("周围刷新矿工伏兵，准备迎战！") : SummaryBadge,
                FString(),
                4.5f,
                EColdSteelNoticeTone::Danger);
        }
        CloseDungeonRandomEvent();

// L2303-L2312
            const FString NoticeSub = !BannerDetail.IsEmpty() ? BannerDetail
                : bOpenedMap
                    ? FString::Printf(TEXT("已打开地图并以金色脉冲标出前方 %d 处未知矿室轮廓"), NewlyScouted)
                    : FString::Printf(TEXT("已揭开前方 %d 处未知矿室的战争迷雾（按 M 打开地图查看金色脉冲）"), NewlyScouted);
            Model->PostBannerNotice(
                NoticeTitle,
                NoticeSub,
                FString(),
                4.6f,
                EColdSteelNoticeTone::Success);
