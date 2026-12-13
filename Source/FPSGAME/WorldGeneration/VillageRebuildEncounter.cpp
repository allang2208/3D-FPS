#include "VillageRebuildQuestSubsystem.h"
#include "ChapelShrine.h"
#include "HillsBlacksmith.h"
#include "HillsCarpenterWorkshop.h"
#include "TemperateHillsChapel.h"
#include "TemperateHillsWorld.h"
#include "TownEnergy.h"
#include "VillageDefenseState.h"
#include "../Characters/VillageArtisanVitalsComponent.h"
#include "../FPSGAMEPlayerController.h"
#include "../Monsters/LanternMinerZombie.h"
#include "../Monsters/MinerZombie.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../NPC/ChapelDialogueComponent.h"
#include "../NPC/ChapelNun.h"
#include "../NPC/VillageCarpenterResident.h"
#include "../Production/ProductionHarvestSubsystem.h"
#include "../Tasks/NewPlayerTutorialTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "NavigationSystem.h"
#include "TimerManager.h"

namespace
{
    UColdSteelStatusModel* ResolveModelForQuestPC(const UWorld* World, const APlayerController* PC)
    {
        if (PC && IsValid(PC->GetPawn()))
        {
            if (UColdSteelStatusModel* Auth = ColdSteelAuthority::ForPawn(PC->GetPawn()))
            {
                return Auth;
            }
        }
        // Never alias a Guest PC whose shadow model is not yet ready onto the Host's local GameInstance model!
        if ((!PC || PC->IsLocalController()) && World && World->GetNetMode() != NM_DedicatedServer)
        {
            if (UGameInstance* GI = World->GetGameInstance())
            {
                return GI->GetSubsystem<UColdSteelStatusModel>();
            }
        }
        return nullptr;
    }

    void CommitGuestQuestInventory(const APlayerController* PC, UColdSteelStatusModel* Model, const TCHAR* WorldKey)
    {
        if (!PC || PC->IsLocalController() || !IsValid(PC->GetPawn())) return;
        if (auto* PS = PC->GetPawn()->GetPlayerState<AColdSteelPlayerState>())
        {
            const FString GuestSlot = PS->CampfireGuestSlot();
            if (Model && !GuestSlot.IsEmpty())
            {
                Model->CommitCampfireState(Model->Snapshot(), WorldKey, GuestSlot);
            }
            PS->NotifyWarehouseUpgradeCommitted();
        }
    }
}

FVector UVillageRebuildQuestSubsystem::SnapToVillageGround(const FVector2D& WorldXY, float CapsuleHalfHeight) const
{
    const double BaseZ = Hills.IsValid() ? Hills->Height(WorldXY.X, WorldXY.Y) : 0.0;
    FVector Candidate(WorldXY.X, WorldXY.Y, BaseZ + CapsuleHalfHeight + 4.0);
    if (UWorld* World = GetWorld())
    {
        FHitResult Hit;
        FCollisionQueryParams Query(SCENE_QUERY_STAT(VillageRebuildGroundSnap), false);
        if (World->LineTraceSingleByChannel(Hit, FVector(WorldXY.X, WorldXY.Y, BaseZ + 400.0),
            FVector(WorldXY.X, WorldXY.Y, BaseZ - 400.0), ECC_WorldStatic, Query)
            && Hit.bBlockingHit && Hit.ImpactNormal.Z >= 0.55f)
        {
            Candidate.Z = Hit.ImpactPoint.Z + CapsuleHalfHeight + 3.0;
        }
    }
    return Candidate;
}

FVector UVillageRebuildQuestSubsystem::ComputeLawrenceAmbushLocation() const
{
    if (!Hills.IsValid() || !Hills->GetVillageSite().bPlaced) return FVector::ZeroVector;
    const FTemperateVillageSite& Site = Hills->GetVillageSite();
    const FVector2D XY = Site.World(
        Site.WallHalfSize().X + VillageRebuildQuest::LawrenceOutwardCm,
        Site.GateY(1) + VillageRebuildQuest::LawrenceLateralCm);
    return SnapToVillageGround(XY, AVillageCarpenterResident::CapsuleHalfHeight);
}

void UVillageRebuildQuestSubsystem::SpawnAmbushLawrence(bool bStartDowned)
{
    if (!Hills.IsValid() || !Hills->HasAuthority() || !Hills->GetVillageSite().bPlaced) return;
    if (AmbushLawrence.IsValid()) return;
    UWorld* World = GetWorld();
    if (!World) return;

    const FTemperateVillageSite& Site = Hills->GetVillageSite();
    const FVector2D GateXY = Site.World(Site.WallHalfSize().X, Site.GateY(1));
    const FVector SpawnLoc = ComputeLawrenceAmbushLocation();
    const FRotator SpawnRot = FVector(GateXY.X - SpawnLoc.X, GateXY.Y - SpawnLoc.Y, 0.0).Rotation();
    const FTransform SpawnTransform(SpawnRot, SpawnLoc);

    AVillageCarpenterResident* Lawrence = World->SpawnActorDeferred<AVillageCarpenterResident>(
        AVillageCarpenterResident::StaticClass(), SpawnTransform, Hills.Get(), nullptr,
        ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
    if (!Lawrence) return;

    Lawrence->SetAmbushQuestLawrence(true);
    Lawrence->Tags.AddUnique(VillageRebuildQuest::TagAmbushLawrence);
    if (auto* Vitals = Lawrence->FindComponentByClass<UVillageArtisanVitalsComponent>())
    {
        if (bStartDowned) Vitals->ForceDownedForTutorial();
        Vitals->OnRevivedFromFirstAid.AddUObject(this, &UVillageRebuildQuestSubsystem::HandleLawrenceRevived);
    }
    UGameplayStatics::FinishSpawningActor(Lawrence, SpawnTransform);
    AmbushLawrence = Lawrence;
    UE_LOG(LogTemp, Display, TEXT("VILLAGE_REBUILD spawned East Gate Artisan Lawrence downed=%d loc=%s"),
        bStartDowned ? 1 : 0, *SpawnLoc.ToString());
}

void UVillageRebuildQuestSubsystem::SpawnAmbushMiner(int32 SlotIndex)
{
    if (!Hills.IsValid() || !Hills->HasAuthority() || !Hills->GetVillageSite().bPlaced) return;
    if (!AmbushMiners.IsValidIndex(SlotIndex) || AmbushMiners[SlotIndex].IsValid()) return;
    UWorld* World = GetWorld();
    if (!World) return;

    const FTemperateVillageSite& Site = Hills->GetVillageSite();
    const FVector2D Offset = VillageRebuildQuest::AmbushOffsetsCm[SlotIndex];
    const FVector2D MinerXY = Site.World(Site.WallHalfSize().X + Offset.X, Site.GateY(1) + Offset.Y);
    const FVector LawrenceLoc = ComputeLawrenceAmbushLocation();
    const FVector SpawnLoc = SnapToVillageGround(MinerXY, 91.5f);
    const FRotator SpawnRot = FVector(LawrenceLoc.X - SpawnLoc.X, LawrenceLoc.Y - SpawnLoc.Y, 0.0).Rotation();
    const FTransform SpawnTransform(SpawnRot, SpawnLoc);

    const bool bLantern = (SlotIndex == 0);
    UClass* SpawnClass = bLantern ? static_cast<UClass*>(ALanternMinerZombie::StaticClass())
                                  : static_cast<UClass*>(AMinerZombie::StaticClass());
    AMinerZombie* Miner = World->SpawnActorDeferred<AMinerZombie>(
        SpawnClass, SpawnTransform, Hills.Get(), nullptr,
        ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn);
    if (!Miner) return;

    Miner->Tags.AddUnique(VillageRebuildQuest::TagAmbushMiner);
    Miner->Level = 2;
    Miner->MaxHealth = bLantern ? 175.f : 115.f;
    Miner->Health = Miner->MaxHealth;
    Miner->AttackDamage = bLantern ? 16.f : 12.f;
    Miner->bHelmetBlocksFirstHeadshot = false;
    Miner->AggroRadius = 1850.f;
    Miner->LeashRadius = 3000.f;

    UGameplayStatics::FinishSpawningActor(Miner, SpawnTransform);
    if (!IsValid(Miner) || Miner->IsActorBeingDestroyed()) return;

    UNavigationSystemV1::RegisterNavigationInvoker(*Miner, 3600.f, 4600.f);
    Miner->ForceNetUpdate();
    AmbushMiners[SlotIndex] = Miner;
    UE_LOG(LogTemp, Display, TEXT("VILLAGE_REBUILD spawned ambush %s[%d] loc=%s"),
        bLantern ? TEXT("LanternMiner") : TEXT("PickaxeMiner"), SlotIndex, *SpawnLoc.ToString());
}

void UVillageRebuildQuestSubsystem::DespawnAmbushMiners()
{
    for (int32 i = 0; i < AmbushMiners.Num(); ++i)
    {
        if (AMinerZombie* Miner = AmbushMiners[i].Get())
        {
            UNavigationSystemV1::UnregisterNavigationInvoker(*Miner);
            if (IsValid(Miner)) Miner->Destroy();
        }
        AmbushMiners[i].Reset();
    }
    bAmbushSpawned = false;
}

void UVillageRebuildQuestSubsystem::DespawnAmbushLawrence()
{
    if (AVillageCarpenterResident* Lawrence = AmbushLawrence.Get())
    {
        if (auto* Vitals = Lawrence->FindComponentByClass<UVillageArtisanVitalsComponent>())
        {
            Vitals->OnRevivedFromFirstAid.RemoveAll(this);
        }
        if (IsValid(Lawrence)) Lawrence->Destroy();
    }
    AmbushLawrence.Reset();
}

void UVillageRebuildQuestSubsystem::EnsureEncounterActors(const FVillageRebuildQuestState& State)
{
    if (!Hills.IsValid() || !Hills->HasAuthority() || !Hills->GetVillageSite().bPlaced) return;

    const EVillageRebuildStage Stage = State.GetStage();
    const bool bNeedLawrence = (Stage == EVillageRebuildStage::RescueLawrenceCombat
        || Stage == EVillageRebuildStage::FirstAidLawrence
        || Stage == EVillageRebuildStage::TalkLawrenceAfterRescue);
    const bool bNeedMiners = (Stage == EVillageRebuildStage::RescueLawrenceCombat);

    if (!bNeedMiners && bAmbushSpawned)
    {
        DespawnAmbushMiners();
    }
    if (!bNeedLawrence)
    {
        if (AmbushLawrence.IsValid() && !GetWorld()->GetTimerManager().IsTimerActive(DespawnLawrenceTimer))
        {
            DespawnAmbushLawrence();
        }
        return;
    }

    if (!AmbushLawrence.IsValid())
    {
        const bool bShouldBeDowned = (Stage <= EVillageRebuildStage::FirstAidLawrence);
        SpawnAmbushLawrence(bShouldBeDowned);
    }

    if (bNeedMiners && !bAmbushSpawned)
    {
        for (int32 i = 0; i < VillageRebuildQuest::AmbushMonsterCount; ++i)
        {
            if ((State.DefeatedMask & (1u << i)) == 0u)
            {
                SpawnAmbushMiner(i);
            }
        }
        bAmbushSpawned = true;
    }
}

void UVillageRebuildQuestSubsystem::TickAmbushAuthority(const FVillageRebuildQuestState& State)
{
    if (!Hills.IsValid() || !Hills->HasAuthority() || !bAmbushSpawned) return;
    uint8 NextMask = State.DefeatedMask;
    for (int32 i = 0; i < VillageRebuildQuest::AmbushMonsterCount; ++i)
    {
        if ((NextMask & (1u << i)) != 0u) continue;
        AMinerZombie* Miner = AmbushMiners.IsValidIndex(i) ? AmbushMiners[i].Get() : nullptr;
        if (!IsValid(Miner) || Miner->IsActorBeingDestroyed() || Miner->State == ENurseState::Dead || Miner->Health <= 0.f)
        {
            NextMask |= static_cast<uint8>(1u << i);
        }
    }
    const bool bAllDead = (NextMask & VillageRebuildQuest::AllAmbushMask) == VillageRebuildQuest::AllAmbushMask;
    const EVillageRebuildStage NextStage = bAllDead ? EVillageRebuildStage::FirstAidLawrence : State.GetStage();
    if (NextMask != State.DefeatedMask || NextStage != State.GetStage())
    {
        Hills->SetVillageRebuildStateAuthority(NextStage, NextMask, State.Flags);
    }
}

void UVillageRebuildQuestSubsystem::HandleLawrenceRevived(APawn* Rescuer)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    if (State.GetStage() != EVillageRebuildStage::FirstAidLawrence) return;

    Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::TalkLawrenceAfterRescue, VillageRebuildQuest::AllAmbushMask, State.Flags);
    OpenForcedLawrenceDialogue(IsValid(Rescuer) ? Cast<APlayerController>(Rescuer->GetController()) : nullptr, 0.15f);
}

void UVillageRebuildQuestSubsystem::OpenForcedLawrenceDialogue(APlayerController* TargetPC, float DelaySeconds)
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->HasAuthority()) return;
    if (!AmbushLawrence.IsValid()) SpawnAmbushLawrence(false);

    APlayerController* EffectivePC = IsValid(TargetPC) ? TargetPC : UGameplayStatics::GetPlayerController(World, 0);
    TWeakObjectPtr<AFPSGAMEPlayerController> WeakPC = Cast<AFPSGAMEPlayerController>(EffectivePC);
    TWeakObjectPtr<AVillageCarpenterResident> WeakLawrence = AmbushLawrence;
    World->GetTimerManager().ClearTimer(AutoDialogueTimer);
    World->GetTimerManager().SetTimer(AutoDialogueTimer,
        FTimerDelegate::CreateWeakLambda(this, [WeakPC, WeakLawrence]()
        {
            AFPSGAMEPlayerController* PC = WeakPC.Get();
            AVillageCarpenterResident* Lawrence = WeakLawrence.Get();
            if (!IsValid(PC) || !IsValid(Lawrence)) return;
            if (UChapelDialogueComponent* Dialogue = PC->GetChapelDialogue())
            {
                Dialogue->OpenAmbushLawrenceAfterRescue(Lawrence);
            }
        }), FMath::Max(0.05f, DelaySeconds), false);
}

bool UVillageRebuildQuestSubsystem::GrantQuestItemSafe(APlayerController* PC, const FString& Definition, int64 Count, bool& bOutDropped)
{
    bOutDropped = false;
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->HasAuthority()) return false;

    APlayerController* EffectivePC = IsValid(PC) ? PC : UGameplayStatics::GetPlayerController(World, 0);
    UColdSteelStatusModel* Model = ResolveModelForQuestPC(World, EffectivePC);
    if (!Model) return false;

    if (Model->AddItem(Definition, Count))
    {
        CommitGuestQuestInventory(EffectivePC, Model, TEXT("VillageRebuildQuest_Grant"));
        return true;
    }

    // Full backpack fallback: drop physical item safely right in front of the player so zero softlock!
    APawn* Pawn = EffectivePC ? EffectivePC->GetPawn() : nullptr;
    if (IsValid(Pawn))
    {
        FColdSteelItem Item = Model->CreateItem(Definition);
        Item.Count = Count;
        if (!Item.Data.IsEmpty())
        {
            const FVector Forward = Pawn->GetActorForwardVector().GetSafeNormal2D();
            const FVector DropXY = Pawn->GetActorLocation() + Forward * 85.f;
            const FVector DropPos = SnapToVillageGround(FVector2D(DropXY.X, DropXY.Y), 0.f);
            const bool bGuest = EffectivePC && !EffectivePC->IsLocalController();
            AColdSteelPlayerState* GuestPS = bGuest ? Pawn->GetPlayerState<AColdSteelPlayerState>() : nullptr;
            FString IgnoreReason;
            TArray<TPair<FColdSteelItem, FVector>> Drops;
            Drops.Emplace(MoveTemp(Item), DropPos);
            if (Model->CommitChestGroundDrops(Drops, 0, FString(), GuestPS, IgnoreReason))
            {
                CommitGuestQuestInventory(EffectivePC, nullptr, TEXT("VillageRebuildQuest_Drop"));
                bOutDropped = true;
                return true;
            }
        }
    }
    return false;
}

bool UVillageRebuildQuestSubsystem::HandleLawrenceAcceptCrystalAuthority(APlayerController* PC, FString& OutMessage)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return false;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    if (State.GetStage() != EVillageRebuildStage::TalkLawrenceAfterRescue)
    {
        OutMessage = TEXT("金色高能魔晶块已经托付给你，请带回教堂向修女交差。");
        return true;
    }

    uint8 NextFlags = State.Flags;
    bool bDropped = false;
    if (!State.HasFlag(FVillageRebuildQuestState::FlagCrystalBlockGranted))
    {
        if (!GrantQuestItemSafe(PC, VillageRebuildQuest::CrystalBlockItemId, 1, bDropped))
        {
            OutMessage = TEXT("暂时无法移交金色高能魔晶块，请腾出 2×2 背包空位后重试。");
            return false;
        }
        NextFlags |= FVillageRebuildQuestState::FlagCrystalBlockGranted;
    }

    Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::ReportCrystalToNun, State.DefeatedMask, NextFlags);

    // Schedule graceful East Gate Lawrence departure (closes immediately on dialogue exit, 12s fallback).
    if (UWorld* World = GetWorld())
    {
        TWeakObjectPtr<UVillageRebuildQuestSubsystem> WeakSelf(this);
        World->GetTimerManager().SetTimer(DespawnLawrenceTimer,
            FTimerDelegate::CreateWeakLambda(this, [WeakSelf]()
            {
                if (auto* Self = WeakSelf.Get()) Self->DespawnAmbushLawrence();
            }), 12.0f, false);
    }

    OutMessage = bDropped
        ? TEXT("背包空间不足，金色高能魔晶块已放在你脚边地面！请按 [Z] 或 [E] 拾取后带回教堂向修女交差。")
        : TEXT("劳伦斯将「金色高能魔晶块」交给了你！带回教堂向修女交差即可开启村庄建设。");
    return true;
}

bool UVillageRebuildQuestSubsystem::HandleNunCrystalHandInAuthority(APlayerController* PC, FString& OutMessage)
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->HasAuthority()) return false;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    if (State.IsPart2() || State.IsPart3() || State.IsPart4() || State.IsPart5() || State.IsPart6() || State.IsCompleted())
    {
        OutMessage = TEXT("「修复水晶」已解锁，金色悬浮魔晶已经恢复运转。");
        return true;
    }

    // Consume 1x golden_high_energy_crystal_block (check acting player first, fallback to squadmate).
    bool bConsumed = false;
    auto TryConsumeFrom = [&](APlayerController* TargetPC) -> bool
    {
        if (UColdSteelStatusModel* Model = ResolveModelForQuestPC(World, TargetPC))
        {
            FString Reason;
            if (Model->ConsumeItem(VillageRebuildQuest::CrystalBlockItemId, 1, Reason))
            {
                CommitGuestQuestInventory(TargetPC, Model, TEXT("VillageRebuildQuest_Consume"));
                return true;
            }
        }
        return false;
    };

    if (TryConsumeFrom(PC))
    {
        bConsumed = true;
    }
    else
    {
        for (auto It = World->GetPlayerControllerIterator(); It; ++It)
        {
            if (It->Get() != PC && TryConsumeFrom(It->Get()))
            {
                bConsumed = true;
                break;
            }
        }
    }

    AChapelShrine* Core = const_cast<AChapelShrine*>(TownEnergy::Get(World));
    if (!bConsumed && Core && Core->IsDormant())
    {
        OutMessage = TEXT("身上未找到「金色高能魔晶块」，请先确认已从劳伦斯处取回并拾起魔晶块。");
        return false;
    }

    // Wake up the Golden Floating Crystal -> triggers the 3.20s levitation restoration animation & restores power!
    if (Core && Core->IsDormant())
    {
        Core->CorePaid(Core->PowerTier, Core->MaxDurability);
        if (auto* DefState = World->GetSubsystem<UVillageDefenseState>())
        {
            DefState->RecordCore(*Core);
        }
    }

    const uint8 NextFlags = State.Flags | FVillageRebuildQuestState::FlagCrystalTechUnlocked;
    Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::TalkNunForAxe, State.DefeatedMask, NextFlags);
    OutMessage = TEXT("金色高能魔晶块已注入！「修复水晶」自动解锁，教堂前的金色悬浮魔晶正在恢复浮空！");
    return true;
}

bool UVillageRebuildQuestSubsystem::HandleNunAxeBriefingAuthority(APlayerController* PC, FString& OutMessage)
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->HasAuthority()) return false;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    if (State.GetStage() != EVillageRebuildStage::TalkNunForAxe)
    {
        OutMessage = TEXT("伐木斧已经送给你了，前往村外砍树备齐 20 块木材吧。");
        return true;
    }

    uint8 NextFlags = State.Flags;
    bool bDropped = false;
    if (!State.HasFlag(FVillageRebuildQuestState::FlagAxeGranted))
    {
        GrantQuestItemSafe(PC, VillageRebuildQuest::AxeItemId, 1, bDropped);
        // Also idempotently grant a woodcutting axe to connected co-op teammates who do not yet carry one.
        for (auto It = World->GetPlayerControllerIterator(); It; ++It)
        {
            APlayerController* OtherPC = It->Get();
            if (!IsValid(OtherPC) || OtherPC == PC) continue;
            if (const UColdSteelStatusModel* OtherModel = ResolveModelForQuestPC(World, OtherPC);
                OtherModel && OtherModel->CountMaterial(VillageRebuildQuest::AxeItemId) <= 0)
            {
                bool bIgnoredDrop = false;
                GrantQuestItemSafe(OtherPC, VillageRebuildQuest::AxeItemId, 1, bIgnoredDrop);
            }
        }
        NextFlags |= FVillageRebuildQuestState::FlagAxeGranted;
    }

    const bool bSmithDone = Hills->IsVillageBlacksmithRepaired();
    const bool bCarpDone = Hills->IsVillageCarpenterRepaired();
    const int64 NeededWood = (bSmithDone ? 0 : VillageRebuildQuest::WoodCostPerWorkshop)
        + (bCarpDone ? 0 : VillageRebuildQuest::WoodCostPerWorkshop);
    EVillageRebuildStage NextStage = EVillageRebuildStage::GatherWood;
    if (bSmithDone && bCarpDone)
    {
        NextStage = EVillageRebuildStage::VisitArtisans;
    }
    else if (MaxTeamWoodAuthority() >= NeededWood)
    {
        NextStage = EVillageRebuildStage::RebuildWorkshops;
    }

    Hills->SetVillageRebuildStateAuthority(NextStage, State.DefeatedMask, NextFlags);
    OutMessage = bDropped
        ? TEXT("背包已满，伐木斧已放在你脚边！到村庄外砍树收集 20 块木材即可修复铁匠铺与木工工坊（各需 10 块）。")
        : TEXT("修女赠予了你一把「伐木斧」！去村外砍树收集 20 块木材，回来分别修复铁匠铺与木工工坊（各需 10 块）。");
    return true;
}

bool UVillageRebuildQuestSubsystem::HandleArtisanIntroAckAuthority(APlayerController* PC, bool bCarpenter, FString& OutMessage)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return false;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    if (State.GetStage() != EVillageRebuildStage::VisitArtisans) return true;

    const uint8 Bit = bCarpenter ? FVillageRebuildQuestState::FlagTalkedCarpenter
                                 : FVillageRebuildQuestState::FlagTalkedBlacksmith;
    const uint8 NextFlags = State.Flags | Bit;
    const bool bBothDone = (NextFlags & FVillageRebuildQuestState::FlagTalkedBlacksmith) != 0u
        && (NextFlags & FVillageRebuildQuestState::FlagTalkedCarpenter) != 0u;
    const EVillageRebuildStage AfterWall = !Hills->IsStableRepaired()
        ? EVillageRebuildStage::TalkNunForStable
        : (!Hills->IsLumberMillRepaired() ? EVillageRebuildStage::TalkNunForLumberMill : EVillageRebuildStage::TalkNunForMine);
    const EVillageRebuildStage NextStage = !bBothDone
        ? EVillageRebuildStage::VisitArtisans
        : (Hills->IsVillageWallRepaired() ? AfterWall : EVillageRebuildStage::TalkFoxForPickaxe);
    Hills->SetVillageRebuildStateAuthority(NextStage, State.DefeatedMask, NextFlags);

    OutMessage = !bBothDone
        ? (bCarpenter
            ? TEXT("已了解木工工坊情况！别忘了去对面铁匠铺找铁匠·福克斯聊聊。")
            : TEXT("已了解铁匠铺情况！别忘了去对面木工工坊找木匠·劳伦斯聊聊。"))
        : (NextStage == EVillageRebuildStage::TalkFoxForPickaxe
            ? TEXT("任务二「重建铁匠铺和木工工坊」完成！已自动接取任务三「采集石材」——向铁匠·福克斯了解情况并领取十字镐。")
            : TEXT("任务二「重建铁匠铺和木工工坊」完成！已自动接取下一阶段主线任务，前往教堂找修女了解情况。"));
    return true;
}

bool UVillageRebuildQuestSubsystem::HandleFoxAcceptStoneQuestAuthority(APlayerController* PC, FString& OutMessage)
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->HasAuthority()) return false;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    if (Hills->IsVillageWallRepaired())
    {
        const EVillageRebuildStage NextStage = !Hills->IsStableRepaired()
            ? EVillageRebuildStage::TalkNunForStable
            : (!Hills->IsLumberMillRepaired() ? EVillageRebuildStage::TalkNunForLumberMill : EVillageRebuildStage::TalkNunForMine);
        Hills->SetVillageRebuildStateAuthority(NextStage, State.DefeatedMask, State.Flags);
        OutMessage = TEXT("村庄围墙已经修复完毕！");
        return true;
    }
    if (State.GetStage() != EVillageRebuildStage::TalkFoxForPickaxe)
    {
        OutMessage = TEXT("十字镐已经交给你了，去村东溪流边采齐 20 块石块再回来吧。");
        return true;
    }

    uint8 NextFlags = State.Flags;
    bool bDropped = false;
    if (!State.HasFlag(FVillageRebuildQuestState::FlagPickaxeGranted))
    {
        GrantQuestItemSafe(PC, VillageRebuildQuest::PickaxeItemId, 1, bDropped);
        // Also idempotently grant a pickaxe to connected co-op teammates who do not yet carry one.
        for (auto It = World->GetPlayerControllerIterator(); It; ++It)
        {
            APlayerController* OtherPC = It->Get();
            if (!IsValid(OtherPC) || OtherPC == PC) continue;
            if (const UColdSteelStatusModel* OtherModel = ResolveModelForQuestPC(World, OtherPC);
                OtherModel && OtherModel->CountMaterial(VillageRebuildQuest::PickaxeItemId) <= 0)
            {
                bool bIgnoredDrop = false;
                GrantQuestItemSafe(OtherPC, VillageRebuildQuest::PickaxeItemId, 1, bIgnoredDrop);
            }
        }
        NextFlags |= FVillageRebuildQuestState::FlagPickaxeGranted;
    }

    const EVillageRebuildStage NextStage = (MaxTeamStoneAuthority() >= VillageRebuildQuest::StoneCostForWall)
        ? EVillageRebuildStage::DeliverStoneToFox
        : EVillageRebuildStage::GatherStone;
    Hills->SetVillageRebuildStateAuthority(NextStage, State.DefeatedMask, NextFlags);
    OutMessage = bDropped
        ? TEXT("背包已满，十字镐已放在你脚边！装备十字镐去村东溪流边采集 20 块石块后回来找我。")
        : TEXT("铁匠·福克斯赠予了你一把「十字镐」！前往村东溪流边采集 20 块石块后回来交付。");
    return true;
}

bool UVillageRebuildQuestSubsystem::HandleFoxDeliverStoneAuthority(APlayerController* PC, FString& OutMessage)
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->HasAuthority()) return false;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    if (Hills->IsVillageWallRepaired())
    {
        const EVillageRebuildStage NextStage = !Hills->IsStableRepaired()
            ? EVillageRebuildStage::TalkNunForStable
            : (!Hills->IsLumberMillRepaired() ? EVillageRebuildStage::TalkNunForLumberMill : EVillageRebuildStage::TalkNunForMine);
        Hills->SetVillageRebuildStateAuthority(NextStage, State.DefeatedMask, State.Flags);
        OutMessage = TEXT("村庄围墙已经修好了，干得漂亮！");
        return true;
    }
    if (State.GetStage() != EVillageRebuildStage::DeliverStoneToFox)
    {
        OutMessage = TEXT("快带着石块回教堂找修女修建矮墙吧。");
        return true;
    }

    const int64 Held = MaxTeamStoneAuthority();
    if (Held < VillageRebuildQuest::StoneCostForWall)
    {
        OutMessage = FString::Printf(TEXT("还需要采齐 %d 块石块才能动工修墙（当前持有 %lld 块）。"),
            VillageRebuildQuest::StoneCostForWall, Held);
        return false;
    }

    // Fox verifies the 20 stones without consuming them so the player brings them straight to the Nun to repair the wall!
    const uint8 NextFlags = State.Flags | FVillageRebuildQuestState::FlagStoneDeliveredFox;
    Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::TalkNunForWall, State.DefeatedMask, NextFlags);
    OutMessage = TEXT("好石料！这 20 块石头你直接带回教堂交给修女，让她安排修建村里的矮墙吧！");
    return true;
}

bool UVillageRebuildQuestSubsystem::HandleNunWallBriefingAuthority(APlayerController* PC, FString& OutMessage)
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->HasAuthority()) return false;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    if (Hills->IsVillageWallRepaired())
    {
        const EVillageRebuildStage NextStage = !Hills->IsStableRepaired()
            ? EVillageRebuildStage::TalkNunForStable
            : (!Hills->IsLumberMillRepaired() ? EVillageRebuildStage::TalkNunForLumberMill : EVillageRebuildStage::TalkNunForMine);
        Hills->SetVillageRebuildStateAuthority(NextStage, State.DefeatedMask, State.Flags);
        OutMessage = TEXT("村庄围墙已经修复完成，村子安全多了！");
        return true;
    }
    if (State.GetStage() == EVillageRebuildStage::TalkNunForWall)
    {
        Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::RepairWall, State.DefeatedMask, State.Flags);
    }
    OutMessage = TEXT("已为你定位「修复城墙」，消耗 20 块石块即可修筑矮墙与村门，抵挡夜晚入侵的怪物！");
    return true;
}

void UVillageRebuildQuestSubsystem::HandleAmbushLawrenceDialogueClosedAuthority()
{
    if (!Hills.IsValid() || !Hills->HasAuthority() || !AmbushLawrence.IsValid()) return;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    if (!State.HasFlag(FVillageRebuildQuestState::FlagCrystalBlockGranted)) return;
    if (UWorld* World = GetWorld())
    {
        World->GetTimerManager().ClearTimer(DespawnLawrenceTimer);
    }
    DespawnAmbushLawrence();
}

void UVillageRebuildQuestSubsystem::MarkPanelTutorialSeenAuthority()
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    if (State.HasFlag(FVillageRebuildQuestState::FlagPanelTutorialSeen)) return;
    Hills->SetVillageRebuildStateAuthority(State.GetStage(), State.DefeatedMask,
        State.Flags | FVillageRebuildQuestState::FlagPanelTutorialSeen);
}

int64 UVillageRebuildQuestSubsystem::MaxTeamWoodAuthority() const
{
    UWorld* World = GetWorld();
    if (!World) return 0;
    int64 Best = 0;
    for (auto It = World->GetPlayerControllerIterator(); It; ++It)
    {
        if (const UColdSteelStatusModel* Model = ResolveModelForQuestPC(World, It->Get()))
        {
            Best = FMath::Max(Best, Model->CountMaterial(VillageRebuildQuest::WoodItemId));
        }
    }
    return Best;
}

int64 UVillageRebuildQuestSubsystem::MaxTeamStoneAuthority() const
{
    UWorld* World = GetWorld();
    if (!World) return 0;
    int64 Best = 0;
    for (auto It = World->GetPlayerControllerIterator(); It; ++It)
    {
        if (const UColdSteelStatusModel* Model = ResolveModelForQuestPC(World, It->Get()))
        {
            Best = FMath::Max(Best, Model->CountMaterial(VillageRebuildQuest::StoneItemId));
        }
    }
    return Best;
}

void UVillageRebuildQuestSubsystem::DestroyGuidanceBeacon()
{
    if (AActor* B = GuidanceBeacon.Get())
    {
        if (IsValid(B)) B->Destroy();
    }
    GuidanceBeacon.Reset();
}

void UVillageRebuildQuestSubsystem::UpdateGuidanceBeacon(const FVillageRebuildQuestState& State)
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_DedicatedServer || !Hills.IsValid())
    {
        bGuidanceBeaconDirty = false;
        DestroyGuidanceBeacon();
        return;
    }
    if (!Hills->GetVillageSite().bPlaced)
    {
        // Client deterministic village placement may still be running when initial quest replication arrives; retry in Tick.
        bGuidanceBeaconDirty = State.IsActive();
        DestroyGuidanceBeacon();
        return;
    }
    bGuidanceBeaconDirty = false;

    const EVillageRebuildStage Stage = State.GetStage();
    FVector TargetLoc = FVector::ZeroVector;
    bool bWant = false;

    if (Stage == EVillageRebuildStage::RescueLawrenceCombat
        || Stage == EVillageRebuildStage::FirstAidLawrence
        || Stage == EVillageRebuildStage::TalkLawrenceAfterRescue)
    {
        TargetLoc = ComputeLawrenceAmbushLocation();
        TargetLoc.Z -= AVillageCarpenterResident::CapsuleHalfHeight - 16.0;
        bWant = true;
    }
    else if (Stage == EVillageRebuildStage::ReportCrystalToNun
        || Stage == EVillageRebuildStage::TalkNunForAxe
        || Stage == EVillageRebuildStage::RebuildWorkshops
        || Stage == EVillageRebuildStage::TalkNunForWall
        || Stage == EVillageRebuildStage::RepairWall
        || Stage == EVillageRebuildStage::TalkNunForStable
        || Stage == EVillageRebuildStage::TalkNunForStableRepair
        || Stage == EVillageRebuildStage::RepairStable
        || Stage == EVillageRebuildStage::TalkNunForLumberMill
        || Stage == EVillageRebuildStage::TalkNunForLumberCampaign
        || Stage == EVillageRebuildStage::ReportLumberMillToNun
        || Stage == EVillageRebuildStage::TalkNunForMine
        || Stage == EVillageRebuildStage::ReportMineToNun)
    {
        const FTemperateChapelSite& Chapel = Hills->GetChapelSite();
        if (Chapel.bPlaced)
        {
            TargetLoc = SnapToVillageGround(Chapel.Entry(), 16.f);
            bWant = true;
        }
    }
    else if (Stage == EVillageRebuildStage::ExploreMineCavern)
    {
        if (!Hills->IsQuarryRepaired())
        {
            const FQuarryQuestState QS = Hills->GetQuarryQuestState();
            if (QuarryQuest::AreAllMonstersDefeated(QS.DefeatedMask))
            {
                const FTemperateChapelSite& Chapel = Hills->GetChapelSite();
                if (Chapel.bPlaced)
                {
                    TargetLoc = SnapToVillageGround(Chapel.Entry(), 16.f);
                    bWant = true;
                }
            }
            else
            {
                TargetLoc = SnapToVillageGround(FVector2D(QuarryQuest::CompoundCenter.X, QuarryQuest::CompoundCenter.Y), 16.f);
                bWant = true;
            }
        }
        else
        {
            const FVector CavernApron = QuarryQuest::LocalToWorld(FVector(-600.0, 1680.0, 0.0));
            TargetLoc = SnapToVillageGround(FVector2D(CavernApron.X, CavernApron.Y), 16.f);
            bWant = true;
        }
    }
    else if (Stage == EVillageRebuildStage::RepairTavern)
    {
        const APlayerController* LocalPC = UGameplayStatics::GetPlayerController(World, 0);
        const int64 HeldW = CountCarriedWood(LocalPC);
        const int64 HeldS = CountCarriedStone(LocalPC);
        if (HeldW >= VillageRebuildQuest::WoodCostForTavern && HeldS >= VillageRebuildQuest::StoneCostForTavern)
        {
            const FTemperateChapelSite& Chapel = Hills->GetChapelSite();
            if (Chapel.bPlaced)
            {
                TargetLoc = SnapToVillageGround(Chapel.Entry(), 16.f);
                bWant = true;
            }
        }
        else if (HeldS < VillageRebuildQuest::StoneCostForTavern)
        {
            FVector2D RefXY(5850.0, 56000.0);
            if (LocalPC && IsValid(LocalPC->GetPawn()))
            {
                const FVector PLoc = LocalPC->GetPawn()->GetActorLocation();
                RefXY = FVector2D(PLoc.X, PLoc.Y);
            }
            FVector StoneLoc;
            if (const auto* Harvest = World->GetSubsystem<UProductionHarvestSubsystem>();
                Harvest && Harvest->FindNearestLiveStreamStone(RefXY, StoneLoc))
            {
                TargetLoc = StoneLoc + FVector(0.0, 0.0, 24.0);
                bWant = true;
            }
        }
    }
    else if (Stage == EVillageRebuildStage::ClearLumberMillMonsters)
    {
        TargetLoc = SnapToVillageGround(FVector2D(LumberMillQuest::CompoundOrigin.X, LumberMillQuest::CompoundOrigin.Y), 16.f);
        bWant = true;
    }
    else if (Stage == EVillageRebuildStage::TalkPerkinsWilderness)
    {
        TargetLoc = SnapToVillageGround(FVector2D(VillageRebuildQuest::PerkinsEncounterOrigin.X, VillageRebuildQuest::PerkinsEncounterOrigin.Y), 16.f);
        bWant = true;
    }
    else if (Stage == EVillageRebuildStage::TalkPerkinsAtStable)
    {
        const FVector2D StableXY = Hills->GetVillageSite().World(3850.0, 3250.0);
        TargetLoc = SnapToVillageGround(StableXY, 16.f);
        bWant = true;
    }
    else if (Stage == EVillageRebuildStage::TalkFoxForPickaxe
        || Stage == EVillageRebuildStage::DeliverStoneToFox)
    {
        for (TActorIterator<AHillsBlacksmith> It(World); It; ++It)
        {
            TargetLoc = It->GetActorLocation() + FVector(0.0, 0.0, 40.0);
            bWant = true;
            break;
        }
    }
    else if (Stage == EVillageRebuildStage::GatherStone)
    {
        // Guide player dynamically to the nearest live stream-bank stone rock (fallback to East River Bridge bank).
        FVector2D RefXY(5850.0, 56000.0);
        if (const APlayerController* LocalPC = UGameplayStatics::GetPlayerController(World, 0);
            LocalPC && IsValid(LocalPC->GetPawn()))
        {
            const FVector PLoc = LocalPC->GetPawn()->GetActorLocation();
            RefXY = FVector2D(PLoc.X, PLoc.Y);
        }
        FVector StoneLoc;
        if (const auto* Harvest = World->GetSubsystem<UProductionHarvestSubsystem>();
            Harvest && Harvest->FindNearestLiveStreamStone(RefXY, StoneLoc))
        {
            TargetLoc = StoneLoc + FVector(0.0, 0.0, 24.0);
            bWant = true;
        }
        else
        {
            TargetLoc = SnapToVillageGround(FVector2D(5200.0, 55800.0), 16.f);
            bWant = true;
        }
    }
    else if (Stage == EVillageRebuildStage::VisitArtisans)
    {
        if (!State.HasFlag(FVillageRebuildQuestState::FlagTalkedBlacksmith))
        {
            for (TActorIterator<AHillsBlacksmith> It(World); It; ++It)
            {
                TargetLoc = It->GetActorLocation() + FVector(0.0, 0.0, 40.0);
                bWant = true;
                break;
            }
        }
        else if (!State.HasFlag(FVillageRebuildQuestState::FlagTalkedCarpenter))
        {
            for (TActorIterator<AHillsCarpenterWorkshop> It(World); It; ++It)
            {
                TargetLoc = It->GetActorLocation() + FVector(0.0, 0.0, 40.0);
                bWant = true;
                break;
            }
        }
    }

    if (!bWant)
    {
        DestroyGuidanceBeacon();
        return;
    }

    if (AActor* Existing = GuidanceBeacon.Get(); IsValid(Existing))
    {
        if (FVector::DistSquared(Existing->GetActorLocation(), TargetLoc) > 25.0)
        {
            Existing->SetActorLocation(TargetLoc);
        }
        return;
    }

    UStaticMesh* PillarMesh = Cast<UStaticMesh>(
        StaticLoadObject(UStaticMesh::StaticClass(), nullptr, NewPlayerTutorial::BlacksmithBeaconMeshPath));
    if (!PillarMesh) return;

    FActorSpawnParameters Spawn;
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    Spawn.ObjectFlags |= RF_Transient;
    AActor* Beacon = World->SpawnActor<AActor>(AActor::StaticClass(), TargetLoc, FRotator::ZeroRotator, Spawn);
    if (!Beacon) return;
    // Tag as "Torch" so AChapelShrine::MaskLights does not extinguish the guidance beacon during blackout!
    Beacon->Tags.AddUnique(TEXT("Torch"));

    USceneComponent* Root = NewObject<USceneComponent>(Beacon, TEXT("Ch1BeaconRoot"), RF_Transient);
    Root->SetMobility(EComponentMobility::Movable);
    Beacon->SetRootComponent(Root);
    Beacon->AddInstanceComponent(Root);
    Root->SetWorldLocation(TargetLoc);
    Root->RegisterComponent();

    UStaticMeshComponent* Beam = NewObject<UStaticMeshComponent>(Beacon, TEXT("Ch1BeaconBeam"), RF_Transient);
    Beam->SetupAttachment(Root);
    Beam->SetMobility(EComponentMobility::Movable);
    Beam->SetStaticMesh(PillarMesh);
    Beam->SetRelativeScale3D(FVector(1.30f, 1.30f, 2.40f));
    Beam->SetCollisionProfileName(TEXT("NoCollision"));
    Beam->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Beam->SetCastShadow(false);
    Beam->SetAffectDistanceFieldLighting(false);
    Beam->SetVisibleInRayTracing(false);
    Beam->bReceivesDecals = false;
    Beam->ComponentTags.AddUnique(TEXT("Warehouse.SkipOutline"));
    Beacon->AddInstanceComponent(Beam);
    Beam->RegisterComponent();

    // Warm golden beacon fill compliant with ue5-lighting-workflow (no shadows, k=7.0 tight falloff).
    UPointLightComponent* Light = NewObject<UPointLightComponent>(Beacon, TEXT("Ch1BeaconLight"), RF_Transient);
    Light->SetupAttachment(Root);
    Light->SetMobility(EComponentMobility::Movable);
    Light->SetRelativeLocation(FVector(0.f, 0.f, 95.f));
    Light->SetIntensity(6.5f);
    Light->SetIntensityUnits(ELightUnits::Candelas);
    Light->SetAttenuationRadius(430.f);
    Light->SetUseInverseSquaredFalloff(false);
    Light->SetLightFalloffExponent(7.0f);
    Light->SetLightColor(FLinearColor(0.98f, 0.74f, 0.24f, 1.f));
    Light->SetSourceRadius(42.f);
    Light->SetSoftSourceRadius(85.f);
    Light->SpecularScale = 0.14f;
    Light->SetCastShadows(false);
    Light->SetVolumetricScatteringIntensity(0.f);
    Light->MaxDrawDistance = 4200.f;
    Light->MaxDistanceFadeRange = 800.f;
    Light->ComponentTags.AddUnique(TEXT("Torch"));
    Beacon->AddInstanceComponent(Light);
    Light->RegisterComponent();

    GuidanceBeacon = Beacon;
}
