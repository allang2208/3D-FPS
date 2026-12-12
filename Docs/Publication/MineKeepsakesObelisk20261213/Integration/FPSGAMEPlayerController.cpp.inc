// Source/FPSGAME/FPSGAMEPlayerController.cpp
// Host SHA-256 (UTF-8, LF) 42d01ce9b22121a683f365ce58fd1caf9aef3d68a1b670e2dbf4ba13c912235d

// L1979-2165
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

    if(ActiveDungeonEventDialogue)
    {
        if(UGameInstance* GI=ActiveDungeonEventDialogue->GetGameInstance())
        {
            if(auto* Layer=GI->GetSubsystem<UColdSteelDialogueViewport>())
            {
                Layer->Hide(ActiveDungeonEventDialogue);
            }
        }
        ActiveDungeonEventDialogue=nullptr;
    }
    ActiveDungeonEventNode.Reset();

    if(IsLocalController()&&bDungeonEventOwnsInput)
    {
        SetIgnoreMoveInput(false);
        SetIgnoreLookInput(false);
        FlushPressedKeys();
        const auto* Loading=GetGameInstance()?GetGameInstance()->GetSubsystem<UTransitLoadingSubsystem>():nullptr;
        if(!Loading||!Loading->OwnsPlayerCursor())
        {
            bShowMouseCursor=bDungeonEventReturnCursor;
            if(bDungeonEventReturnCursor)
            {
                FInputModeGameAndUI Mode;
                Mode.SetHideCursorDuringCapture(false);
                Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
                SetInputMode(Mode);
            }
            else
            {
                SetInputMode(FInputModeGameOnly());
            }
        }
    }
    bDungeonEventOwnsInput=false;

    if (IsValid(CompletedCovenantNode))
    {
        ServerFinishKeepsakeDialogue(CompletedCovenantNode);
    }
}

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

    // The source actor may still be receiving its replicated event configuration.
    TArray<FColdSteelSpokenPassage> Passages;
    auto Speak = [&Passages](const TCHAR* Line)
    {
        auto& Passage = Passages.AddDefaulted_GetRef();
        Passage.Kind = EColdSteelSpeechKind::Dialogue;
        Passage.Text = Line;
    };
    if (bBook)
    {
        Speak(TEXT("「……安静了。我终于能听见自己的声音了。谢谢你，把我从那片晶鸣里叫醒。」"));
        Speak(TEXT("「封面上的字是安娜写的。她嫌我总把书弄丢，非要在上面写我的名字。我也在送她的匕首上刻了一行字……『给我的最爱，安娜』。」"));
        Speak(TEXT("「我们说好了，谁先走出矿洞，谁就在洞口等。可我连她的声音都快忘了。趁我还清醒，让我去断脉矿炉帮你。那尊魔晶构造体，我知道怎么对付。」"));
    }
    else
    {
        Speak(TEXT("「……停手吧。那阵晶鸣总算停了。谢谢你，我又能认得人了。」"));
        Speak(TEXT("「匕首是帕维尔送我的。你看见柄上那行字了吗？他刻坏了三把刀柄，才肯把这一把送给我。我送他的是一本魔法书，封面上写着『给我亲爱的帕维尔』。」"));
        Speak(TEXT("「我们约好要一起回去。可魔晶已经长进了骨头，我不知道还能清醒多久。去断脉矿炉吧。等你见到那尊魔晶构造体，我会赶来，和你并肩作战。」"));
    }
    TArray<FDungeonEventChoiceSpec> Choices;
    auto& Confirm = Choices.AddDefaulted_GetRef();
    Confirm.Label = TEXT("「好，我们在断脉矿炉见。」");
    Confirm.DetailHint = bBook ? TEXT("帕维尔将与你并肩迎战魔晶构造体") : TEXT("安娜将与你并肩迎战魔晶构造体");
    Confirm.bHighlightGold = true;
    Confirm.bEnabled = true;
    Confirm.bIsLeave = false;
    ActiveDungeonEventDialogue->ConfigureCustomDialogue(
        Node,
        bBook ? TEXT("侵蚀魔法师 · 帕维尔") : TEXT("侵蚀骑士 · 安娜"),
        bBook ? TEXT("短暂的清醒 · 遗失的魔法书") : TEXT("短暂的清醒 · 折断的晶牙匕首"),
        MoveTemp(Passages),
        MoveTemp(Choices),
        [this](int32 /*ChoiceIndex*/)
        {
            CloseDungeonRandomEvent();
        },
        [this]()
        {
            CloseDungeonRandomEvent();
        });

    auto* Layer = GetGameInstance() ? GetGameInstance()->GetSubsystem<UColdSteelDialogueViewport>() : nullptr;
    if (!Layer || !Layer->Show(ActiveDungeonEventDialogue))
    {
        ActiveDungeonEventDialogue = nullptr;
        ActiveDungeonEventNode.Reset();
        bActiveDialogueIsKeepsakeCovenant = false;
        PendingKeepsakeCovenantNode.Reset();
        ServerFinishKeepsakeDialogue(Node);
        return;
    }

    if (auto* CharacterPawn = Cast<AFPSGAMECharacter>(GetPawn()))
    {
        CharacterPawn->PrepareForPanelInput();
    }
    bDungeonEventReturnCursor = bShowMouseCursor;
    bDungeonEventOwnsInput = true;
    SetIgnoreMoveInput(true);
    SetIgnoreLookInput(true);
    bShowMouseCursor = true;
    FInputModeUIOnly Mode;
    Mode.SetWidgetToFocus(ActiveDungeonEventDialogue->TakeWidget());
    Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
    SetInputMode(Mode);
    ActiveDungeonEventDialogue->FocusCard();
}

void AFPSGAMEPlayerController::ServerFinishKeepsakeDialogue_Implementation(ADungeonRandomEventNode* Node)
{
    if (!HasAuthority() || !IsValid(Node) || Node->GetWorld() != GetWorld())
    {
        return;
    }
    Node->CompleteTrialDialogueOnAuthority(this);
}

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

// L2166-2206
void AFPSGAMEPlayerController::ServerResolveDungeonRandomEvent_Implementation(ADungeonRandomEventNode* Node, int32 ChoiceIndex, uint32 DialogueId)
{
    if(!HasAuthority()||!IsValid(Node)||Node->GetWorld()!=GetWorld())
    {
        ClientDungeonRandomEventResult(nullptr, DialogueId, static_cast<uint8>(EDungeonEventOutcomeType::None), FString(), FString(), 0, false);
        return;
    }
    const FDungeonEventResolution Res=Node->ResolveChoiceOnAuthority(this, ChoiceIndex);
    ClientDungeonRandomEventResult(Node, DialogueId, static_cast<uint8>(Res.OutcomeType), Res.ResultNarrative, Res.SummaryBadge, Res.RevealedMapDepth, Res.bConsumed);
}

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
