#include "NewPlayerTutorialSubsystem.h"
#include "TemperateHillsWorld.h"
#include "../FPSGAMEPlayerController.h"
#include "../Items/FPSPotionUseComponent.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../NPC/ChapelDialogueComponent.h"
#include "../UI/ColdSteelQuickBarTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"

namespace
{
    UColdSteelStatusModel* ResolveModelForPlayer(const UWorld* World, const APlayerController* PC)
    {
        if (PC && IsValid(PC->GetPawn()))
        {
            if (UColdSteelStatusModel* Auth = ColdSteelAuthority::ForPawn(PC->GetPawn()))
            {
                return Auth;
            }
        }
        if (World && World->GetNetMode() != NM_DedicatedServer)
        {
            if (UGameInstance* GI = World->GetGameInstance())
            {
                return GI->GetSubsystem<UColdSteelStatusModel>();
            }
        }
        return nullptr;
    }

    int64 CountCarriedPotions(const UColdSteelStatusModel* Model)
    {
        if (!Model) return 0;
        int64 Total = 0;
        for (const FColdSteelItem& Item : Model->Items())
        {
            if ((Item.Place == 0 || Item.Place == ColdSteelInventory::ColdSteelCompartment::Place)
                && UFPSPotionUseComponent::IsPotion(Item.Definition))
            {
                Total += FMath::Max<int64>(0, Item.Count);
            }
        }
        return Total;
    }

    bool ModelHasEquippedGiftSword(const UColdSteelStatusModel* Model)
    {
        if (!Model) return false;
        for (const FColdSteelItem& Item : Model->Items())
        {
            if (Item.Place == 1 && Item.Definition == NewPlayerTutorial::GiftWeaponId)
            {
                return true;
            }
        }
        return false;
    }

    bool ModelHasAnyGiftSword(const UColdSteelStatusModel* Model)
    {
        if (!Model) return false;
        for (const FColdSteelItem& Item : Model->Items())
        {
            if (Item.Definition == NewPlayerTutorial::GiftWeaponId)
            {
                return true;
            }
        }
        return false;
    }
}

bool UNewPlayerTutorialSubsystem::IsPotionTutorialActive(const UWorld* World)
{
    if (!World) return false;
    const auto* Sub = World->GetSubsystem<UNewPlayerTutorialSubsystem>();
    if (!Sub || !Sub->Hills.IsValid()) return false;
    return Sub->Hills->GetNewPlayerTutorialState().IsPotionTutorial();
}

bool UNewPlayerTutorialSubsystem::IsInventoryTutorialActive(const UWorld* World)
{
    if (!World) return false;
    const auto* Sub = World->GetSubsystem<UNewPlayerTutorialSubsystem>();
    if (!Sub || !Sub->Hills.IsValid()) return false;
    return Sub->Hills->GetNewPlayerTutorialState().IsInventoryTutorial();
}

NewPlayerTutorial::EInventoryHighlightMode UNewPlayerTutorialSubsystem::GetInventoryHighlightMode(const UWorld* World)
{
    using NewPlayerTutorial::EInventoryHighlightMode;
    if (!World) return EInventoryHighlightMode::None;
    const auto* Sub = World->GetSubsystem<UNewPlayerTutorialSubsystem>();
    if (!Sub || !Sub->Hills.IsValid()) return EInventoryHighlightMode::None;
    const FNewPlayerTutorialState& State = Sub->Hills->GetNewPlayerTutorialState();
    switch (State.GetStage())
    {
    case ENewPlayerTutorialStage::EquipAndSwitchSword:
    {
        const APlayerController* LocalPC = UGameplayStatics::GetPlayerController(World, 0);
        return (State.HasFlag(FNewPlayerTutorialState::FlagSwordEquipped) || Sub->HasEquippedGiftGreatsword(LocalPC))
            ? EInventoryHighlightMode::None
            : EInventoryHighlightMode::EquipGreatsword;
    }
    case ENewPlayerTutorialStage::PotionBagTutorial:
        return EInventoryHighlightMode::BagPotion;
    case ENewPlayerTutorialStage::PotionQuickbarTutorial:
    {
        const APlayerController* LocalPC = UGameplayStatics::GetPlayerController(World, 0);
        return Sub->FindBoundPotionQuickSlot(LocalPC) == INDEX_NONE
            ? EInventoryHighlightMode::DragPotionToQuickbar
            : EInventoryHighlightMode::None;
    }
    default:
        return EInventoryHighlightMode::None;
    }
}

bool UNewPlayerTutorialSubsystem::ShouldHighlightQuickSlot(const UWorld* World, int32 SlotIndex, bool bSlotEmpty, const FString& BoundItemDef)
{
    if (!World || SlotIndex < ColdSteelQuickBar::ItemOffset || SlotIndex >= ColdSteelQuickBar::Count) return false;
    const auto* Sub = World->GetSubsystem<UNewPlayerTutorialSubsystem>();
    if (!Sub || !Sub->Hills.IsValid()) return false;
    if (Sub->Hills->GetNewPlayerTutorialState().GetStage() != ENewPlayerTutorialStage::PotionQuickbarTutorial) return false;

    const APlayerController* LocalPC = UGameplayStatics::GetPlayerController(World, 0);
    const int32 BoundSlot = Sub->FindBoundPotionQuickSlot(LocalPC);
    if (BoundSlot == INDEX_NONE)
    {
        return bSlotEmpty;
    }
    return SlotIndex == BoundSlot && UFPSPotionUseComponent::IsPotion(BoundItemDef);
}

bool UNewPlayerTutorialSubsystem::HasEquippedGiftGreatsword(const APlayerController* PC) const
{
    return ModelHasEquippedGiftSword(ResolveModelForPlayer(GetWorld(), PC));
}

bool UNewPlayerTutorialSubsystem::IsHoldingTwoHandedSword(const APlayerController* PC) const
{
    const UColdSteelStatusModel* Model = ResolveModelForPlayer(GetWorld(), PC);
    if (!Model) return false;
    const FColdSteelItem* Held = Model->Equipped();
    return Held && ColdSteelInventory::IsTwoHandedSword(*Held);
}

int32 UNewPlayerTutorialSubsystem::FindBoundPotionQuickSlot(const APlayerController* PC) const
{
    const UColdSteelStatusModel* Model = ResolveModelForPlayer(GetWorld(), PC);
    if (!Model) return INDEX_NONE;

    auto SlotHasPotion = [Model](int32 SlotIndex) -> bool
    {
        if (SlotIndex < ColdSteelQuickBar::ItemOffset || SlotIndex >= ColdSteelQuickBar::Count) return false;
        const FColdSteelQuickBinding Binding = Model->QuickBinding(SlotIndex);
        if (!Binding.Skill.IsNone() || !UFPSPotionUseComponent::IsPotion(Binding.ItemDefinition)) return false;
        return Model->ResolveQuickItem(SlotIndex) != nullptr;
    };

    if (SlotHasPotion(LocalBoundPotionSlot))
    {
        return LocalBoundPotionSlot;
    }
    for (int32 Idx = ColdSteelQuickBar::ItemOffset; Idx < ColdSteelQuickBar::Count; ++Idx)
    {
        if (SlotHasPotion(Idx))
        {
            return Idx;
        }
    }
    return INDEX_NONE;
}

void UNewPlayerTutorialSubsystem::GrantBlacksmithTutorialGift(APlayerController* PC)
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->HasAuthority()) return;

    UColdSteelStatusModel* Model = ResolveModelForPlayer(World, PC);
    if (!Model)
    {
        UE_LOG(LogTemp, Warning, TEXT("NEW_PLAYER_TUTORIAL gift skipped: no status model resolved"));
        return;
    }

    const bool bWeaponOk = Model->AddItem(NewPlayerTutorial::GiftWeaponId, 1);
    const bool bPotionOk = Model->AddItem(NewPlayerTutorial::GiftPotionId, NewPlayerTutorial::GiftPotionCount);
    const bool bHeavyOk = Model->GrantSkillFromQuest(NewPlayerTutorial::SkillHeavyStrike);
    const bool bDashOk = Model->GrantSkillFromQuest(NewPlayerTutorial::SkillDashAttack);
    UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL blacksmith_gift weapon(%s)=%d potion(%s x%lld)=%d heavyStrike=%d dashAttack=%d"),
        *NewPlayerTutorial::GiftWeaponId, bWeaponOk ? 1 : 0,
        *NewPlayerTutorial::GiftPotionId, NewPlayerTutorial::GiftPotionCount, bPotionOk ? 1 : 0,
        bHeavyOk ? 1 : 0, bDashOk ? 1 : 0);
}

void UNewPlayerTutorialSubsystem::SpawnTutorialZombieDropAuthority(int32 SlotIndex, const FVector& WorldPos)
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->HasAuthority()) return;
    if (SlotIndex < 0 || SlotIndex >= NewPlayerTutorial::ZombieCount) return;

    const FString DropDef = NewPlayerTutorial::ZombieDropIds[SlotIndex];
    const FVector GroundPos = SnapToVillageGround(FVector2D(WorldPos.X, WorldPos.Y), 0.f);
    for (auto It = World->GetPlayerControllerIterator(); It; ++It)
    {
        if (UColdSteelStatusModel* Model = ResolveModelForPlayer(World, It->Get()))
        {
            TMap<FString, int64> DropMap;
            DropMap.Add(DropDef, 1);
            Model->GrantWorldBlocks(DropMap, GroundPos + FVector(0.0, 0.0, 12.0));
            UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL spawned zombie drop[%d] %s at %s"),
                SlotIndex, *DropDef, *GroundPos.ToString());
            break;
        }
    }
}

void UNewPlayerTutorialSubsystem::DispatchPotionAction(APlayerController* PC, NewPlayerTutorial::EPotionActionKind Action, int32 QuickSlotIndex)
{
    if (!Hills.IsValid()) ResolveHills();
    if (!Hills.IsValid()) return;
    if (!Hills->GetNewPlayerTutorialState().IsActive()) return;

    if (Action == NewPlayerTutorial::EPotionActionKind::BoundToQuickbar
        && QuickSlotIndex >= ColdSteelQuickBar::ItemOffset && QuickSlotIndex < ColdSteelQuickBar::Count)
    {
        LocalBoundPotionSlot = QuickSlotIndex;
    }

    if (Hills->HasAuthority())
    {
        HandleTutorialPotionActionAuthority(PC, Action, QuickSlotIndex);
        return;
    }

    APlayerController* EffectivePC = IsValid(PC) ? PC : UGameplayStatics::GetPlayerController(GetWorld(), 0);
    if (auto* FPSPC = Cast<AFPSGAMEPlayerController>(EffectivePC))
    {
        if (UChapelDialogueComponent* Dialogue = FPSPC->GetChapelDialogue())
        {
            Dialogue->NotifyTutorialPotionAction(Action, QuickSlotIndex);
        }
    }
}

void UNewPlayerTutorialSubsystem::NotifyLootPickedUpWithZ(UWorld* World, APlayerController* PC, int32 PickedCount)
{
    if (!World || PickedCount <= 0) return;
    if (auto* Sub = World->GetSubsystem<UNewPlayerTutorialSubsystem>())
    {
        Sub->DispatchPotionAction(PC, NewPlayerTutorial::EPotionActionKind::PickedUpLootWithZ, PickedCount);
    }
}

void UNewPlayerTutorialSubsystem::NotifyGiftSwordEquipped(UWorld* World, APlayerController* PC)
{
    if (!World) return;
    if (auto* Sub = World->GetSubsystem<UNewPlayerTutorialSubsystem>())
    {
        Sub->DispatchPotionAction(PC, NewPlayerTutorial::EPotionActionKind::EquippedGiftSword, INDEX_NONE);
    }
}

void UNewPlayerTutorialSubsystem::NotifyWeaponCycled(UWorld* World, APlayerController* PC)
{
    if (!World) return;
    if (auto* Sub = World->GetSubsystem<UNewPlayerTutorialSubsystem>())
    {
        Sub->DispatchPotionAction(PC, NewPlayerTutorial::EPotionActionKind::SwitchedWeaponWithWheel, INDEX_NONE);
    }
}

void UNewPlayerTutorialSubsystem::NotifyHeavyStrikeUsed(UWorld* World, APlayerController* PC)
{
    if (!World) return;
    if (auto* Sub = World->GetSubsystem<UNewPlayerTutorialSubsystem>())
    {
        Sub->DispatchPotionAction(PC, NewPlayerTutorial::EPotionActionKind::UsedHeavyStrike, INDEX_NONE);
    }
}

void UNewPlayerTutorialSubsystem::NotifyDashAttackUsed(UWorld* World, APlayerController* PC)
{
    if (!World) return;
    if (auto* Sub = World->GetSubsystem<UNewPlayerTutorialSubsystem>())
    {
        Sub->DispatchPotionAction(PC, NewPlayerTutorial::EPotionActionKind::UsedDashAttack, INDEX_NONE);
    }
}

void UNewPlayerTutorialSubsystem::NotifyPotionUsedFromBackpack(UWorld* World, APlayerController* PC, const FString& Definition)
{
    if (!World || !UFPSPotionUseComponent::IsPotion(Definition)) return;
    if (auto* Sub = World->GetSubsystem<UNewPlayerTutorialSubsystem>())
    {
        Sub->DispatchPotionAction(PC, NewPlayerTutorial::EPotionActionKind::UsedFromBackpack, INDEX_NONE);
    }
}

void UNewPlayerTutorialSubsystem::NotifyPotionBoundToQuickbar(UWorld* World, APlayerController* PC, int32 QuickSlotIndex, const FString& Definition)
{
    if (!World || !UFPSPotionUseComponent::IsPotion(Definition)) return;
    if (auto* Sub = World->GetSubsystem<UNewPlayerTutorialSubsystem>())
    {
        Sub->DispatchPotionAction(PC, NewPlayerTutorial::EPotionActionKind::BoundToQuickbar, QuickSlotIndex);
    }
}

void UNewPlayerTutorialSubsystem::NotifyPotionUsedFromQuickbar(UWorld* World, APlayerController* PC, int32 QuickSlotIndex, const FString& Definition)
{
    if (!World || !UFPSPotionUseComponent::IsPotion(Definition)) return;
    if (auto* Sub = World->GetSubsystem<UNewPlayerTutorialSubsystem>())
    {
        Sub->DispatchPotionAction(PC, NewPlayerTutorial::EPotionActionKind::UsedFromQuickbar, QuickSlotIndex);
    }
}

void UNewPlayerTutorialSubsystem::HandleTutorialPotionActionAuthority(APlayerController* PC, NewPlayerTutorial::EPotionActionKind Action, int32 QuickSlotIndex)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return;
    const FNewPlayerTutorialState State = Hills->GetNewPlayerTutorialState();
    const ENewPlayerTutorialStage Stage = State.GetStage();
    uint32 NextFlags = State.Flags;

    switch (Action)
    {
    case NewPlayerTutorial::EPotionActionKind::PickedUpLootWithZ:
        if (Stage == ENewPlayerTutorialStage::LootDropsTutorial)
        {
            NextFlags |= FNewPlayerTutorialState::FlagLootPickedUp;
            AdvanceStageAuthority(ENewPlayerTutorialStage::FirstAidBlacksmith, NewPlayerTutorial::AllZombiesMask, NextFlags);
            UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL stage -> FirstAidBlacksmith (Z loot pickup)"));
        }
        else if (Stage == ENewPlayerTutorialStage::MoveAndAttack || Stage == ENewPlayerTutorialStage::CombatTutorial)
        {
            if ((NextFlags & FNewPlayerTutorialState::FlagLootPickedUp) == 0u)
            {
                NextFlags |= FNewPlayerTutorialState::FlagLootPickedUp;
                AdvanceStageAuthority(Stage, State.DefeatedMask, NextFlags);
            }
        }
        break;

    case NewPlayerTutorial::EPotionActionKind::EquippedGiftSword:
        if (Stage == ENewPlayerTutorialStage::EquipAndSwitchSword
            && (NextFlags & FNewPlayerTutorialState::FlagSwordEquipped) == 0u)
        {
            NextFlags |= FNewPlayerTutorialState::FlagSwordEquipped;
            AdvanceStageAuthority(Stage, State.DefeatedMask, NextFlags);
            UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL gift greatsword equipped"));
        }
        break;

    case NewPlayerTutorial::EPotionActionKind::SwitchedWeaponWithWheel:
        if (Stage == ENewPlayerTutorialStage::EquipAndSwitchSword
            && (State.HasFlag(FNewPlayerTutorialState::FlagSwordEquipped) || HasEquippedGiftGreatsword(PC)))
        {
            const bool bHoldingSword = IsHoldingTwoHandedSword(PC);
            if (!State.HasFlag(FNewPlayerTutorialState::FlagSwordSwitched) && !bHoldingSword)
            {
                // First wheel scroll moved to the secondary slot: prompt player to scroll back to the greatsword
                // so Wave 2 starts cleanly with the sword already in hand.
                NextFlags |= FNewPlayerTutorialState::FlagSwordEquipped | FNewPlayerTutorialState::FlagSwordSwitched;
                AdvanceStageAuthority(Stage, State.DefeatedMask, NextFlags);
                UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL weapon switched to secondary slot; awaiting switch back to greatsword"));
            }
            else
            {
                NextFlags |= FNewPlayerTutorialState::FlagSwordEquipped | FNewPlayerTutorialState::FlagSwordSwitched;
                AdvanceStageAuthority(ENewPlayerTutorialStage::SkillCombatTutorial, NewPlayerTutorial::AllZombiesMask, NextFlags);
                UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL stage -> SkillCombatTutorial (switched back to greatsword)"));
            }
        }
        break;

    case NewPlayerTutorial::EPotionActionKind::UsedHeavyStrike:
    case NewPlayerTutorial::EPotionActionKind::UsedDashAttack:
        if (Stage == ENewPlayerTutorialStage::SkillCombatTutorial)
        {
            const bool bLiveCombat = !State.AreWave2ZombiesDefeated();
            const bool bKillRpcGrace = Wave2RespawnAt > 0.0 && GetWorld()
                && (Wave2RespawnAt - GetWorld()->GetTimeSeconds()) > 1.0;
            if (bLiveCombat || bKillRpcGrace)
            {
                const uint32 SkillFlag = (Action == NewPlayerTutorial::EPotionActionKind::UsedHeavyStrike)
                    ? FNewPlayerTutorialState::FlagHeavyStrikeUsed
                    : FNewPlayerTutorialState::FlagDashAttackUsed;
                if ((NextFlags & SkillFlag) == 0u)
                {
                    NextFlags |= SkillFlag;
                    const bool bBothSkillsDone = (NextFlags & FNewPlayerTutorialState::FlagHeavyStrikeUsed) != 0u
                        && (NextFlags & FNewPlayerTutorialState::FlagDashAttackUsed) != 0u;
                    const bool bFinishNow = bBothSkillsDone && State.AreWave2ZombiesDefeated();
                    if (bFinishNow)
                    {
                        CompleteSkillCombatAndTriggerLevelUpDialogue(PC, NextFlags);
                    }
                    else
                    {
                        AdvanceStageAuthority(Stage, State.DefeatedMask, NextFlags);
                    }
                    UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL skill action=%d finish=%d"),
                        static_cast<int32>(Action), bFinishNow ? 1 : 0);
                }
            }
        }
        break;

    case NewPlayerTutorial::EPotionActionKind::AllocatedAttributePoint:
        if (Stage == ENewPlayerTutorialStage::AttributePointsTutorial)
        {
            const int32 Remaining = (QuickSlotIndex >= 0) ? QuickSlotIndex : GetRemainingAttributePoints(PC);
            if (Remaining <= 0)
            {
                NextFlags |= FNewPlayerTutorialState::FlagAttributePointsAllocated;
                AdvanceStageAuthority(ENewPlayerTutorialStage::PotionBagTutorial, NewPlayerTutorial::AllEncounterZombiesMask, NextFlags);
                UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL stage -> PotionBagTutorial (all attribute points spent)"));
            }
        }
        break;

    case NewPlayerTutorial::EPotionActionKind::UsedFromBackpack:
        if (Stage == ENewPlayerTutorialStage::PotionBagTutorial)
        {
            NextFlags |= FNewPlayerTutorialState::FlagBagPotionUsed;
            AdvanceStageAuthority(ENewPlayerTutorialStage::PotionQuickbarTutorial, NewPlayerTutorial::AllEncounterZombiesMask, NextFlags);
            UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL stage -> PotionQuickbarTutorial (bag potion used)"));
        }
        break;

    case NewPlayerTutorial::EPotionActionKind::BoundToQuickbar:
        if (QuickSlotIndex >= ColdSteelQuickBar::ItemOffset && QuickSlotIndex < ColdSteelQuickBar::Count
            && (Stage == ENewPlayerTutorialStage::PotionBagTutorial || Stage == ENewPlayerTutorialStage::PotionQuickbarTutorial))
        {
            if ((NextFlags & FNewPlayerTutorialState::FlagQuickbarPotionBound) == 0u)
            {
                NextFlags |= FNewPlayerTutorialState::FlagQuickbarPotionBound;
                AdvanceStageAuthority(Stage, State.DefeatedMask, NextFlags);
                UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL quickbar potion bound slot=%d"), QuickSlotIndex);
            }
        }
        break;

    case NewPlayerTutorial::EPotionActionKind::UsedFromQuickbar:
        if (Stage == ENewPlayerTutorialStage::PotionQuickbarTutorial)
        {
            NextFlags |= FNewPlayerTutorialState::FlagQuickbarPotionBound | FNewPlayerTutorialState::FlagQuickbarPotionUsed;
            AdvanceStageAuthority(ENewPlayerTutorialStage::VisitChapel, NewPlayerTutorial::AllEncounterZombiesMask, NextFlags);
            EnsureBarrierState(false);
            UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL stage -> VisitChapel (quickbar potion used slot=%d, barrier lifted)"), QuickSlotIndex);
        }
        break;

    default:
        break;
    }
}

void UNewPlayerTutorialSubsystem::TickLootTutorialSafetyAuthority()
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->HasAuthority()) return;
    const double Now = World->GetTimeSeconds();
    if (Now < NextLootSupplyCheckAt) return;
    NextLootSupplyCheckAt = Now + 1.25;

    const FString MapName = UGameplayStatics::GetCurrentLevelName(World, true);
    const FVector ArenaCenter = ComputeArenaCenterWorld();
    const double ArenaSq = FMath::Square(NewPlayerTutorial::ArenaRadiusCm);
    bool bAnyDropInArena = false;
    UColdSteelStatusModel* FirstModel = nullptr;
    for (auto It = World->GetPlayerControllerIterator(); It; ++It)
    {
        UColdSteelStatusModel* Model = ResolveModelForPlayer(World, It->Get());
        if (!Model) continue;
        if (!FirstModel) FirstModel = Model;
        for (const FColdSteelItem& Item : Model->Items())
        {
            if (Item.Place == 2 && Item.Map == MapName
                && FVector::DistSquared2D(Item.Position, ArenaCenter) <= ArenaSq)
            {
                bAnyDropInArena = true;
                break;
            }
        }
        if (bAnyDropInArena) break;
    }

    if (!bAnyDropInArena && FirstModel)
    {
        if (!bFallbackLootSpawned)
        {
            bFallbackLootSpawned = true;
            const FVector2D YardXY = Hills->GetVillageSite().World(
                NewPlayerTutorial::ZombieSpawnsLocal[1].X, NewPlayerTutorial::ZombieSpawnsLocal[1].Y);
            const FVector Pos = SnapToVillageGround(YardXY, 0.f) + FVector(0.0, 0.0, 14.0);
            TMap<FString, int64> DropMap;
            DropMap.Add(TEXT("iron_ore"), 1);
            FirstModel->GrantWorldBlocks(DropMap, Pos);
            UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL spawned fallback iron_ore drop for Z pickup"));
        }
        else
        {
            // Player picked up even the fallback drop (e.g. via E); never softlock.
            const uint32 NextFlags = Hills->GetNewPlayerTutorialState().Flags | FNewPlayerTutorialState::FlagLootPickedUp;
            AdvanceStageAuthority(ENewPlayerTutorialStage::FirstAidBlacksmith, NewPlayerTutorial::AllZombiesMask, NextFlags);
        }
    }
}

void UNewPlayerTutorialSubsystem::TickSwordTutorialAuthority()
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->HasAuthority()) return;
    const double Now = World->GetTimeSeconds();
    if (Now < NextSwordCheckAt) return;
    NextSwordCheckAt = Now + 0.35;

    const FNewPlayerTutorialState State = Hills->GetNewPlayerTutorialState();
    for (auto It = World->GetPlayerControllerIterator(); It; ++It)
    {
        UColdSteelStatusModel* Model = ResolveModelForPlayer(World, It->Get());
        if (!Model) continue;
        if (ModelHasEquippedGiftSword(Model))
        {
            if (State.HasFlag(FNewPlayerTutorialState::FlagSwordSwitched) && IsHoldingTwoHandedSword(It->Get()))
            {
                AdvanceStageAuthority(ENewPlayerTutorialStage::SkillCombatTutorial, NewPlayerTutorial::AllZombiesMask, State.Flags);
                return;
            }
            if (!State.HasFlag(FNewPlayerTutorialState::FlagSwordEquipped))
            {
                const uint32 NextFlags = State.Flags | FNewPlayerTutorialState::FlagSwordEquipped;
                AdvanceStageAuthority(ENewPlayerTutorialStage::EquipAndSwitchSword, State.DefeatedMask, NextFlags);
            }
            return;
        }
        if (!ModelHasAnyGiftSword(Model))
        {
            if (Model->AddItem(NewPlayerTutorial::GiftWeaponId, 1))
            {
                Model->PostNotice(TEXT("铁匠重新递来锻钢双手剑"),
                    TEXT("按 [Tab] 打开背包，右键或拖拽装备锻钢双手剑。"),
                    FString(), 2.8f, EColdSteelNoticeTone::Info);
            }
        }
    }
}

void UNewPlayerTutorialSubsystem::TickPotionTutorialSafetyAuthority()
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->HasAuthority()) return;
    const double Now = World->GetTimeSeconds();
    if (Now < NextPotionSupplyCheckAt) return;
    NextPotionSupplyCheckAt = Now + 1.25;

    for (auto It = World->GetPlayerControllerIterator(); It; ++It)
    {
        APlayerController* PC = It->Get();
        APawn* Pawn = PC ? PC->GetPawn() : nullptr;
        if (!IsValid(Pawn)) continue;
        if (const auto* PotionComp = Pawn->FindComponentByClass<UFPSPotionUseComponent>(); PotionComp && PotionComp->IsActive())
        {
            continue;
        }
        UColdSteelStatusModel* Model = ResolveModelForPlayer(World, PC);
        if (!Model) continue;
        if (CountCarriedPotions(Model) <= 0)
        {
            if (Model->AddItem(NewPlayerTutorial::GiftPotionId, 1))
            {
                Model->PostNotice(TEXT("铁匠补充了一瓶治疗药水"),
                    TEXT("可用于完成背包右键饮药与快捷栏绑定指引。"),
                    FString(), 2.8f, EColdSteelNoticeTone::Info);
                UE_LOG(LogTemp, Display, TEXT("NEW_PLAYER_TUTORIAL safety replenished 1x hp_potion to prevent softlock"));
            }
        }
    }
}
