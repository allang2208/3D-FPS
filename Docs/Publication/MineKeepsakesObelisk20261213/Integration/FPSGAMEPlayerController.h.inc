// Source/FPSGAME/FPSGAMEPlayerController.h
// Host SHA-256 (UTF-8, LF) 1bc763e92bf2fc5f6fdb1e943d1012230e318042ed770143cb18eba1333f9043

// L56-61
    UFUNCTION(Server, Reliable) void ServerResolveDungeonRandomEvent(class ADungeonRandomEventNode* Node, int32 ChoiceIndex, uint32 DialogueId);
    UFUNCTION(Client, Reliable) void ClientDungeonRandomEventResult(class ADungeonRandomEventNode* Node, uint32 DialogueId, uint8 OutcomeType, const FString& ResultNarrative, const FString& SummaryBadge, int32 RevealDepth, bool bConsumed);
    /** Forces the awakened Corrupted Knight covenant dialogue once Anna kneels at 50% HP during Broken Crystal Dagger trial. */
    UFUNCTION(Client, Reliable) void ClientOpenKeepsakeDialogue(class ADungeonRandomEventNode* Node, bool bBook);
    UFUNCTION(Server, Reliable) void ServerFinishKeepsakeDialogue(class ADungeonRandomEventNode* Node);
    UFUNCTION(Client, Reliable) void ClientCloseKeepsakeDialogue(class ADungeonRandomEventNode* Node, const FString& BannerTitle, const FString& BannerDetail);

// L205-210
    // Local UI correlation only. Closing invalidates in-flight results, even on reopening the same node.
    uint32 DungeonEventDialogueId = 0;
    TWeakObjectPtr<class ADungeonRandomEventNode> PendingKeepsakeCovenantNode;
    bool bActiveDialogueIsKeepsakeCovenant = false;
    bool bDungeonEventOwnsInput = false;
    bool bDungeonEventReturnCursor = false;
