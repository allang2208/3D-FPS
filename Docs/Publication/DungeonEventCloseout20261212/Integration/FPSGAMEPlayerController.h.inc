// Source/FPSGAME/FPSGAMEPlayerController.h | UTF-8 LF SHA-256: 4ddb05fab568d5f64179bc8cae278a11605f0def0f3fd9b64389e917ec61d5d3

// L56-L63
    UFUNCTION(Server, Reliable) void ServerResolveDungeonRandomEvent(class ADungeonRandomEventNode* Node, int32 ChoiceIndex, uint32 DialogueId);
    UFUNCTION(Client, Reliable) void ClientDungeonRandomEventResult(class ADungeonRandomEventNode* Node, uint32 DialogueId, uint8 OutcomeType, const FString& ResultNarrative, const FString& SummaryBadge, int32 RevealDepth, bool bConsumed);
    /** Forces the awakened Corrupted Knight covenant dialogue once Anna kneels at 50% HP during Broken Crystal Dagger trial. */
    UFUNCTION(Client, Reliable) void ClientOpenKeepsakeDialogue(class ADungeonRandomEventNode* Node, bool bBook);
    UFUNCTION(Server, Reliable) void ServerFinishKeepsakeDialogue(class ADungeonRandomEventNode* Node);
    UFUNCTION(Client, Reliable) void ClientCloseKeepsakeDialogue(class ADungeonRandomEventNode* Node, const FString& BannerTitle, const FString& BannerDetail);
    /** Reveals Depth room hops ahead on this player's local dungeon map, optionally auto-opening the map with golden contour pulse VFX. */
    UFUNCTION(Client, Reliable) void ClientRevealDungeonMapNodes(int32 Depth, bool bAutoOpenMap, const FString& BannerTitle, const FString& BannerDetail);

// L205-L208
    // Local UI correlation only. Closing invalidates in-flight results, even on reopening the same node.
    uint32 DungeonEventDialogueId = 0;
    TWeakObjectPtr<class ADungeonRandomEventNode> PendingKeepsakeCovenantNode;
    bool bActiveDialogueIsKeepsakeCovenant = false;
