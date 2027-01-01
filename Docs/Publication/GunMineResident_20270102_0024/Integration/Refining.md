# 硫磺提纯与铅钨铸造的共享界面接入

按同名函数与成员合入。行号只对应本批主机源码。界面和对话有并行改动，仅记录本次个人开关、回执及显示所需的片段。

## Source/FPSGAME/NPC/ChapelDialogueComponent.h

L110–112

```cpp
    uint16 SulfurRanks() const;
    bool SulfurRefiningEnabled(bool bMetals=false) const;
    void ToggleSulfurRefining(bool bMetals=false);
```

L233–244

```cpp
    uint16 ConfirmedSulfurRanks=0;
    uint16 PreviousSulfurRanks=MAX_uint16;
    uint32 SulfurRankGeneration=0;
    struct FSulfurOptionReceipt
    {
        int64 Revision=-1;
        uint32 Generation=0;
        bool bEnabled=false;
    };
    FSulfurOptionReceipt SulfurOptions[2];
    bool bPreviousSulfurMetals=false;
    bool bPreviousSulfurRefining=false;
```

L330–331

```cpp
    UFUNCTION(Server,Reliable) void ServerSetSulfurRefining(uint32 Session,uint32 Generation,bool bMetals,bool bDesired);
    UFUNCTION(Client,Reliable) void ClientSulfurRefiningResult(uint32 Session,uint32 Generation,bool bMetals,bool bEnabled,int64 Revision);
```

## Source/FPSGAME/NPC/ChapelDialogueComponent.cpp

L135–135

```cpp
    for (auto& Option : SulfurOptions) Option.Revision=-1;
```

L666–730

```cpp
uint16 UChapelDialogueComponent::SulfurRanks() const
{
    if (!Hills.IsValid() || !Hills->IsSulfurMineRepaired()) return 0;
    const uint16 Ranks = Hills->GetSulfurUpgradeRanks();
    return SulfurRankGeneration == Hills->GetSulfurGeneration()
        ? VillageOutpostUpgrades::MergeSulfurRanks(Ranks,ConfirmedSulfurRanks) : Ranks;
}

bool UChapelDialogueComponent::SulfurRefiningEnabled(bool bMetals) const
{
    if (!Hills.IsValid() || !Hills->IsSulfurMineRepaired() || VillageOutpostUpgrades::SulfurRank(SulfurRanks(),bMetals ? 36 : 35) == 0) return false;
    const auto* GI = GetWorld() ? GetWorld()->GetGameInstance() : nullptr;
    const auto* Model = GI ? GI->GetSubsystem<UColdSteelStatusModel>() : nullptr;
    if (!Model) return false;
    const uint32 Generation = Hills->GetSulfurGeneration();
    // A reliable confirmation can arrive before the updated owner-only profile.
    const auto& Option = SulfurOptions[bMetals ? 1 : 0];
    if (Generation == Option.Generation && Option.Revision > Model->ProfileView().CampfireInventoryRevision)
        return Option.bEnabled;
    return Model->SulfurRefiningEnabled(Hills->WorldId, Generation, bMetals);
}

void UChapelDialogueComponent::ToggleSulfurRefining(bool bMetals)
{
    if (!Screen || !LocalNun.IsValid() || bPending || !Hills.IsValid() || !Hills->IsSulfurMineRepaired() || VillageOutpostUpgrades::SulfurRank(SulfurRanks(),bMetals ? 36 : 35) == 0) return;
    bPending = true;
    LastNunAction = bMetals ? TEXT("outpost.36") : TEXT("outpost.35");
    Message = TEXT("正在保存提纯设置…");
    ServerSetSulfurRefining(LocalSession, Hills->GetSulfurGeneration(), bMetals, !SulfurRefiningEnabled(bMetals));
    OnChanged.Broadcast();
}

void UChapelDialogueComponent::ServerSetSulfurRefining_Implementation(uint32 Session,uint32 Generation,bool bMetals,bool bDesired)
{
    auto* PC = Cast<APlayerController>(GetOwner());
    const auto* Nun = AuthorityNun.Get();
    auto* Site = Nun ? Cast<ATemperateHillsWorld>(Nun->GetParentActor()) : nullptr;
    if (!Session || Session != AuthoritySession || !PC || !PC->GetPawn() ||
        PC->GetPawn() != AuthorityConversationPawn.Get() || !Site || !InReach(Nun))
    { ClientResult(Session,false,TEXT("请靠近修女重新交谈。")); return; }
    if (!Site->IsSulfurMineRepaired() || Site->GetSulfurGeneration() != Generation || VillageOutpostUpgrades::SulfurRank(Site->GetSulfurUpgradeRanks(),bMetals ? 36 : 35) < 1)
    { ClientResult(Session,false,TEXT("请先修复硫磺矿场并解锁对应的精炼项目。")); return; }
    auto* Model = ColdSteelAuthority::ForPawn(PC->GetPawn());
    auto* PS = PC->GetPlayerState<AColdSteelPlayerState>();
    const bool Guest = !PC->IsLocalController();
    const FString Slot = Guest && PS ? PS->CampfireGuestSlot() : FString();
    if (!Model || (Guest && (!PS || !PS->IsGuestInitialized() || PS->GetShadowModel()!=Model || Slot.IsEmpty())) ||
        !Model->SetSulfurRefining(Site->WorldId, Generation, bDesired, Slot, bMetals))
    { ClientResult(Session,false,TEXT("个人提纯设置未能保存，请稍后重试。")); return; }
    if (Guest) PS->NotifyWarehouseUpgradeCommitted();
    ClientSulfurRefiningResult(Session,Generation,bMetals,bDesired,Model->ProfileView().CampfireInventoryRevision);
}

void UChapelDialogueComponent::ClientSulfurRefiningResult_Implementation(uint32 Session,uint32 Generation,bool bMetals,bool bEnabled,int64 Revision)
{
    if (Session != LocalSession || !LocalNun.IsValid()) return;
    if (!Hills.IsValid() || Generation != Hills->GetSulfurGeneration())
    { ClientResult_Implementation(Session,false,TEXT("硫磺矿场状态已变化，请重新确认。")); return; }
    auto& Option = SulfurOptions[bMetals ? 1 : 0];
    if (Revision >= Option.Revision || Generation != Option.Generation)
        Option = {Revision, Generation, bEnabled};
    ClientResult_Implementation(Session,true,FString::Printf(TEXT("%s%s"),
        bMetals ? TEXT("铅钨精炼") : TEXT("硫磺提纯"),
        bEnabled ? TEXT("已开启。新矿优先，不足使用个人主仓库存。") : TEXT("已暂停。")));
}
```

L2017–2018

```cpp
    const bool bRefine=SulfurRefiningEnabled();
    const bool bRefineMetals=SulfurRefiningEnabled(true);
```

L2033–2033

```cpp
        || SulfurLevels!=PreviousSulfurRanks || bRefine!=bPreviousSulfurRefining || bRefineMetals!=bPreviousSulfurMetals
```

L2051–2051

```cpp
        PreviousSulfurRanks=SulfurLevels;bPreviousSulfurRefining=bRefine;bPreviousSulfurMetals=bRefineMetals;
```

## Source/FPSGAME/UI/ColdSteelVillageTree.cpp

L1467–1468

```cpp
    const bool bMetalTrack = TrackIdx == static_cast<int32>(ETrack::SulfurMetalRefining);
    const bool bPersonalTrack = (bMetalTrack || TrackIdx == static_cast<int32>(ETrack::SulfurRefining)
```

L1538–1557

```cpp
    if (bMetalTrack || TrackIdx == static_cast<int32>(ETrack::SulfurRefining) || TrackIdx == CastingTrack || TrackIdx == static_cast<int32>(ETrack::FishingDrying))
    {
        const bool bUnlocked = bRepaired && DisplayRank > 0;
        const bool bOn = bUnlocked && Conversation.IsValid() && (
            (bMetalTrack || TrackIdx == static_cast<int32>(ETrack::SulfurRefining)) ? Conversation->SulfurRefiningEnabled(bMetalTrack)
            : TrackIdx == CastingTrack ? Conversation->IronCastingEnabled()
            : Conversation->FishDryingEnabled());
        const TCHAR* RuleText = bMetalTrack
            ? TEXT("铅矿石、钨矿石各 2 矿铸 1 锭。新矿不足由个人主仓补足，两种配额独立。")
            : TrackIdx == static_cast<int32>(ETrack::SulfurRefining)
            ? TEXT("硫磺矿 ×2 → 硫磺饼 ×1。先用当日新矿，不足从个人主仓补足。")
            : TrackIdx == CastingTrack
            ? TEXT("个人主仓：铁锭 ×3 + 铜锭 ×1 → 锻造合金坯 ×1。请在左侧轨道卡片中切换开关。")
            : TEXT("仅用当日银鳟，每尾扣主仓细海盐 ×1，缺盐保留鲜鱼。请在左侧轨道卡片中切换开关。");
        Body->AddSlot().AutoHeight().Padding(0, 14, 0, 0)
        [V2Section(TEXT("个人加工状态"), !bUnlocked ? TEXT("待解锁") : (bOn ? TEXT("已开启") : TEXT("已暂停")),
            SNew(SBorder).BorderImage(bOn ? &V2CardGreenBrush() : &V2CardBrush()).Padding(FMargin(10, 8))
            [SNew(STextBlock).Text(FText::FromString(RuleText)).Font(VFont(12.f)).ColorAndOpacity(TextSecondary).AutoWrapText(true).LineHeightPercentage(1.4f)],
            bOn ? V2Emerald : TextSecondary, bOn ? &V2PillGreenBrush() : &V2PillMutedBrush())];
    }
```

## Source/FPSGAME/UI/ColdSteelStatusModel.h

L668–670

```cpp
    bool SulfurRefiningEnabled(const FGuid& WorldId,uint32 Generation,bool bMetals=false) const;
    bool SetSulfurRefining(const FGuid& WorldId,uint32 Generation,bool bEnabled,const FString& GuestSlot,bool bMetals);
    bool ReceiveSulfurDelivery(const FGuid& WorldId,uint32 Generation,int32 Day,uint16 SulfurRanks,const FString& GuestSlot,FString& Summary);
```

## Source/FPSGAME/UI/SOutpostUpgradePanel.cpp

L2058–2059

```cpp
    const bool bPersonalTrack = (TrackIdx == static_cast<int32>(ETrack::SulfurRefining)
        || TrackIdx == static_cast<int32>(ETrack::SulfurMetalRefining)
```

L2323–2335

```cpp
    if (TrackIdx == static_cast<int32>(ETrack::SulfurRefining) || TrackIdx == static_cast<int32>(ETrack::SulfurMetalRefining))
    {
        const bool bMetals = TrackIdx == static_cast<int32>(ETrack::SulfurMetalRefining);
        const bool bUnlocked = bRepaired && DisplayRank > 0;
        const bool bOn = bUnlocked && Conversation.IsValid() && Conversation->SulfurRefiningEnabled(bMetals);
        CardContent->AddSlot().AutoHeight().Padding(0, 10, 0, 0)
        [BuildPersonalToggleStrip(TrackIdx, bUnlocked, bOn, bPending,
            bMetals ? TEXT("铅钨精炼 · 已开启") : TEXT("硫磺提纯 · 已开启"),
            bMetals ? TEXT("铅钨精炼 · 已暂停") : TEXT("硫磺提纯 · 已暂停"), TEXT("加工待解锁"),
            bMetals ? TEXT("铅、钨各 2 矿铸 1 锭，分别计量。新矿不足从个人主仓补足。")
                    : TEXT("2 份硫磺矿提纯 1 块硫磺饼。新矿不足从个人主仓补足。"),
            [Weak = Conversation, bMetals] { if (Weak.IsValid()) Weak->ToggleSulfurRefining(bMetals); })];
    }
```

## Source/FPSGAME/UI/ColdSteelWorldMapData.cpp

L1468–1468

```cpp
    bool bRefineSulfur = false, bRefineMetals = false;
```

L1477–1480

```cpp
                bRefineSulfur = Terrain->IsSulfurMineRepaired() && VillageOutpostUpgrades::SulfurRank(SulfurLevels,35)>0 &&
                    Model->SulfurRefiningEnabled(Terrain->WorldId,Terrain->GetSulfurGeneration());
                bRefineMetals = Terrain->IsSulfurMineRepaired() && VillageOutpostUpgrades::SulfurRank(SulfurLevels,36)>0 &&
                    Model->SulfurRefiningEnabled(Terrain->WorldId,Terrain->GetSulfurGeneration(),true);
```

L1520–1520

```cpp
    Hash = HashCombine(Hash,uint32(SulfurLevels) | (uint32(bRefineSulfur)<<16) | (uint32(bRefineMetals)<<17));
```

L1531–1532

```cpp
    SulfurDeliveryText = Terrain->IsSulfurMineRepaired()
        ? VillageOutpostUpgrades::SulfurManifest(SulfurLevels,bRefineSulfur,bRefineMetals) : FString();
```
