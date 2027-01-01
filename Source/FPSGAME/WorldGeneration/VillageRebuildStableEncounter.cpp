#include "VillageRebuildQuestSubsystem.h"
#include "TemperateHillsWorld.h"
#include "../FPSGAMEPlayerController.h"
#include "../Monsters/FleshHandMonster.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/WitchProjectile.h"
#include "../Monsters/WitchRebuiltMonster.h"
#include "../Movement/HorseRiderComponent.h"
#include "../Movement/StableRidingHorse.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../NPC/ChapelDialogueComponent.h"
#include "../NPC/VillageStablemasterMounted.h"
#include "../UI/ColdSteelHUDWidget.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "NavigationSystem.h"
#include "TimerManager.h"

namespace
{
    UColdSteelStatusModel* ResolveStableModelForPC(const UWorld* World, const APlayerController* PC)
    {
        if (PC && IsValid(PC->GetPawn()))
        {
            if (UColdSteelStatusModel* Auth = ColdSteelAuthority::ForPawn(PC->GetPawn()))
            {
                return Auth;
            }
        }
        // Never alias a Guest PC whose shadow model is not ready onto the Host's local GameInstance model!
        if ((!PC || PC->IsLocalController()) && World && World->GetNetMode() != NM_DedicatedServer)
        {
            if (UGameInstance* GI = World->GetGameInstance())
            {
                return GI->GetSubsystem<UColdSteelStatusModel>();
            }
        }
        return nullptr;
    }

    FGuid MakePerkinsGiftHorseId(const FGuid& ProfileId)
    {
        const FString Key = FString::Printf(TEXT("PerkinsGiftHorse/Ch1Q4/V1/%s"),
            *ProfileId.ToString(EGuidFormats::Digits));
        return FGuid::NewDeterministicGuid(Key);
    }
}

bool UVillageRebuildQuestSubsystem::IsWildernessPerkins(const AActor* Actor)
{
    if (!IsValid(Actor)) return false;
    return Actor->IsA<AVillageStablemasterMounted>() || Actor->ActorHasTag(VillageRebuildQuest::TagWildernessPerkins);
}

bool UVillageRebuildQuestSubsystem::IsMountTutorialActive(const UWorld* World)
{
    if (!World) return false;
    const auto* Sub = World->GetSubsystem<UVillageRebuildQuestSubsystem>();
    if (!Sub || !Sub->Hills.IsValid()) return false;
    return Sub->Hills->GetVillageRebuildQuestState().GetStage() == EVillageRebuildStage::HorseTutorial;
}

void UVillageRebuildQuestSubsystem::DespawnPerkinsEncounter()
{
    if (UWorld* World = GetWorld())
    {
        World->GetTimerManager().ClearTimer(AutoPerkinsDialogueTimer);
        World->GetTimerManager().ClearTimer(DespawnPerkinsTimer);
    }
    if (AWitchRebuiltMonster* Witch = WildernessWitch.Get())
    {
        UNavigationSystemV1::UnregisterNavigationInvoker(*Witch);
        if (IsValid(Witch)) Witch->Destroy();
    }
    WildernessWitch.Reset();

    if (AFleshHandMonster* Hand = WildernessFleshHand.Get())
    {
        UNavigationSystemV1::UnregisterNavigationInvoker(*Hand);
        if (IsValid(Hand)) Hand->Destroy();
    }
    WildernessFleshHand.Reset();

    if (AVillageStablemasterMounted* Perkins = WildernessPerkins.Get())
    {
        if (IsValid(Perkins)) Perkins->Destroy();
    }
    WildernessPerkins.Reset();

    if (AStableRidingHorse* Mount = PerkinsMount.Get())
    {
        if (IsValid(Mount)) Mount->Destroy();
    }
    PerkinsMount.Reset();

    for (auto& WeakHorse : WildernessLooseHorses)
    {
        if (AStableRidingHorse* Horse = WeakHorse.Get(); IsValid(Horse))
        {
            Horse->Destroy();
        }
    }
    WildernessLooseHorses.Reset();
    bPerkinsEncounterSpawned = false;
}

void UVillageRebuildQuestSubsystem::EnsurePerkinsEncounterActors(const FVillageRebuildQuestState& State)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return;
    UWorld* World = GetWorld();
    if (!World) return;

    const EVillageRebuildStage Stage = State.GetStage();
    const bool bNeedEncounter = (Stage == EVillageRebuildStage::SearchAndRescuePerkins
        || Stage == EVillageRebuildStage::TalkPerkinsWilderness);

    if (!bNeedEncounter)
    {
        if (bPerkinsEncounterSpawned && !World->GetTimerManager().IsTimerActive(DespawnPerkinsTimer))
        {
            DespawnPerkinsEncounter();
        }
        return;
    }

    const FVector Origin = VillageRebuildQuest::PerkinsEncounterOrigin;

    // 1. Perkins's immortal riding mount
    if (!PerkinsMount.IsValid())
    {
        const FVector MountLoc = SnapToVillageGround(FVector2D(Origin.X, Origin.Y), 94.f);
        const FRotator MountRot(0.f, 28.f, 0.f);
        FActorSpawnParameters Params;
        Params.Owner = Hills.Get();
        Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
        if (AStableRidingHorse* Mount = World->SpawnActor<AStableRidingHorse>(AStableRidingHorse::StaticClass(), MountLoc, MountRot, Params))
        {
            Mount->Tags.AddUnique(VillageRebuildQuest::TagWildernessQuestHorse);
            Mount->ConfigureWildernessQuestHorse(FGuid::NewDeterministicGuid(TEXT("PerkinsEncounter/Mount/V1")), true);
            PerkinsMount = Mount;
        }
    }

    // 2. Mounted Stablemaster Perkins wielding Highland Longbow
    if (!WildernessPerkins.IsValid())
    {
        const FVector SpawnLoc = PerkinsMount.IsValid()
            ? PerkinsMount->GetActorLocation() + FVector(0.0, 0.0, 50.0)
            : SnapToVillageGround(FVector2D(Origin.X, Origin.Y), 84.f);
        const FRotator SpawnRot = PerkinsMount.IsValid() ? PerkinsMount->GetActorRotation() : FRotator(0.f, 28.f, 0.f);
        FActorSpawnParameters Params;
        Params.Owner = Hills.Get();
        Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        if (AVillageStablemasterMounted* Perkins = World->SpawnActor<AVillageStablemasterMounted>(
            AVillageStablemasterMounted::StaticClass(), SpawnLoc, SpawnRot, Params))
        {
            if (PerkinsMount.IsValid()) Perkins->BindMountedHorse(PerkinsMount.Get());
            const EPerkinsEncounterState InitState = (Stage == EVillageRebuildStage::TalkPerkinsWilderness)
                ? EPerkinsEncounterState::PostCombatDialogue
                : (State.HasExtFlag(FVillageRebuildQuestState::ExtFlagPerkinsFound)
                    ? EPerkinsEncounterState::Combat
                    : EPerkinsEncounterState::Standby);
            Perkins->SetEncounterStateAuthority(InitState);
            WildernessPerkins = Perkins;
        }
    }

    // 3. 3 surrounding loose quest horses on the hilltop crown
    if (WildernessLooseHorses.Num() != VillageRebuildQuest::LooseHorseCount)
    {
        WildernessLooseHorses.SetNum(VillageRebuildQuest::LooseHorseCount);
    }
    for (int32 i = 0; i < VillageRebuildQuest::LooseHorseCount; ++i)
    {
        if (WildernessLooseHorses[i].IsValid()) continue;
        const FVector2D Off = VillageRebuildQuest::LooseHorseOffsetsCm[i];
        const FVector2D HorseXY(Origin.X + Off.X, Origin.Y + Off.Y);
        const FVector HorseLoc = SnapToVillageGround(HorseXY, 94.f);
        const FRotator HorseRot = FVector(Origin.X - HorseXY.X, Origin.Y - HorseXY.Y, 0.0).Rotation()
            + FRotator(0.f, (i == 0 ? 35.f : (i == 1 ? -45.f : 18.f)), 0.f);
        FActorSpawnParameters Params;
        Params.Owner = Hills.Get();
        Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
        if (AStableRidingHorse* Horse = World->SpawnActor<AStableRidingHorse>(AStableRidingHorse::StaticClass(), HorseLoc, HorseRot, Params))
        {
            Horse->Tags.AddUnique(VillageRebuildQuest::TagWildernessQuestHorse);
            const FString SeedStr = FString::Printf(TEXT("PerkinsEncounter/LooseHorse/%d/V1"), i + 1);
            Horse->ConfigureWildernessQuestHorse(FGuid::NewDeterministicGuid(SeedStr), false);
            WildernessLooseHorses[i] = Horse;
        }
    }

    // 4. Monsters (1 Witch + 1 FleshHand) — only spawned during SearchAndRescuePerkins if not yet defeated
    if (Stage == EVillageRebuildStage::SearchAndRescuePerkins)
    {
        if (!State.HasExtFlag(FVillageRebuildQuestState::ExtFlagWitchDefeated) && !WildernessWitch.IsValid())
        {
            const FVector2D WXY(Origin.X + VillageRebuildQuest::WitchSpawnOffsetCm.X, Origin.Y + VillageRebuildQuest::WitchSpawnOffsetCm.Y);
            const FVector WLoc = SnapToVillageGround(WXY, 96.f);
            const FRotator WRot = FVector(Origin.X - WXY.X, Origin.Y - WXY.Y, 0.0).Rotation();
            const FTransform WXf(WRot, WLoc);
            if (AWitchRebuiltMonster* Witch = World->SpawnActorDeferred<AWitchRebuiltMonster>(
                AWitchRebuiltMonster::StaticClass(), WXf, Hills.Get(), nullptr,
                ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn))
            {
                Witch->Tags.AddUnique(VillageRebuildQuest::TagWildernessMonster);
                Witch->Level = 5;
                Witch->MaxHealth = 420.f;
                Witch->Health = Witch->MaxHealth;
                Witch->MagicAttack = 24.f;
                Witch->AggroRadius = 4800.f;
                UGameplayStatics::FinishSpawningActor(Witch, WXf);
                if (IsValid(Witch) && !Witch->IsActorBeingDestroyed())
                {
                    UNavigationSystemV1::RegisterNavigationInvoker(*Witch, 4400.f, 5400.f);
                    Witch->ForceNetUpdate();
                    WildernessWitch = Witch;
                }
            }
        }

        if (!State.HasExtFlag(FVillageRebuildQuestState::ExtFlagFleshHandDefeated) && !WildernessFleshHand.IsValid())
        {
            const FVector2D HXY(Origin.X + VillageRebuildQuest::FleshHandSpawnOffsetCm.X, Origin.Y + VillageRebuildQuest::FleshHandSpawnOffsetCm.Y);
            const FVector HLoc = SnapToVillageGround(HXY, 110.f);
            const FRotator HRot = FVector(Origin.X - HXY.X, Origin.Y - HXY.Y, 0.0).Rotation();
            const FTransform HXf(HRot, HLoc);
            UClass* FleshHandClass = LoadClass<AFleshHandMonster>(
                nullptr, TEXT("/Game/Monsters/FleshHand/BP_FleshHand.BP_FleshHand_C"));
            if (!FleshHandClass)
            {
                UE_LOG(LogTemp, Warning, TEXT("VillageRebuildStableEncounter: failed to load BP_FleshHand_C, falling back to AFleshHandMonster::StaticClass()."));
                FleshHandClass = AFleshHandMonster::StaticClass();
            }
            if (AFleshHandMonster* Hand = World->SpawnActorDeferred<AFleshHandMonster>(
                FleshHandClass, HXf, Hills.Get(), nullptr,
                ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn))
            {
                Hand->Tags.AddUnique(VillageRebuildQuest::TagWildernessMonster);
                Hand->Level = 5;
                Hand->Rank = EMonsterRank::Elite;
                Hand->MaxHealth = 540.f;
                Hand->Health = Hand->MaxHealth;
                Hand->PhysicalAttack = 26.f;
                Hand->AggroRadius = 4800.f;
                Hand->LeashRadius = 6600.f;
                Hand->MinionClass = nullptr;
                UGameplayStatics::FinishSpawningActor(Hand, HXf);
                if (IsValid(Hand) && !Hand->IsActorBeingDestroyed())
                {
                    UNavigationSystemV1::RegisterNavigationInvoker(*Hand, 4400.f, 5400.f);
                    Hand->ForceNetUpdate();
                    WildernessFleshHand = Hand;
                }
            }
        }
    }

    if (WildernessPerkins.IsValid())
    {
        WildernessPerkins->SetCombatTargetsAuthority(WildernessWitch.Get(), WildernessFleshHand.Get());
    }

    bPerkinsEncounterSpawned = true;
}

void UVillageRebuildQuestSubsystem::ProtectEncounterPlayersForDialogueAuthority()
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->HasAuthority()) return;

    const FVector Origin = WildernessPerkins.IsValid()
        ? WildernessPerkins->GetActorLocation()
        : VillageRebuildQuest::PerkinsEncounterOrigin;

    // 1. Destroy any lingering Witch poison projectiles/pools around the encounter so the ground is safe!
    for (TActorIterator<AWitchProjectile> It(World); It; ++It)
    {
        if (IsValid(*It) && FVector::DistSquared(It->GetActorLocation(), Origin) <= FMath::Square(4200.0))
        {
            It->Destroy();
        }
    }

    // 2. Grant time-bounded temporary invulnerability (45s hard safety ceiling) + purge active poison DOT on nearby players.
    for (auto It = World->GetPlayerControllerIterator(); It; ++It)
    {
        APlayerController* PC = It->Get();
        APawn* Pawn = PC ? PC->GetPawn() : nullptr;
        if (!IsValid(Pawn)) continue;
        if (FVector::DistSquared(Pawn->GetActorLocation(), Origin) <= FMath::Square(7500.0))
        {
            if (auto* Health = Pawn->FindComponentByClass<UFPSCombatHealthComponent>())
            {
                Health->SetDialogueInvulnerable(VillageRebuildQuest::ForcedDialogueInvulnSafetySeconds);
            }
        }
    }
}

void UVillageRebuildQuestSubsystem::ClearEncounterDialogueInvulnAuthority(APlayerController* SpecificPC)
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->HasAuthority()) return;

    if (IsValid(SpecificPC) && IsValid(SpecificPC->GetPawn()))
    {
        if (auto* Health = SpecificPC->GetPawn()->FindComponentByClass<UFPSCombatHealthComponent>())
        {
            Health->ClearDialogueInvulnerable();
        }
        return;
    }

    for (auto It = World->GetPlayerControllerIterator(); It; ++It)
    {
        APawn* Pawn = It->IsValid() ? It->Get()->GetPawn() : nullptr;
        if (auto* Health = IsValid(Pawn) ? Pawn->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr)
        {
            Health->ClearDialogueInvulnerable();
        }
    }
}

void UVillageRebuildQuestSubsystem::OpenForcedPerkinsDialogue(APlayerController* TargetPC, float DelaySeconds)
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->HasAuthority()) return;

    const FVector Origin = WildernessPerkins.IsValid()
        ? WildernessPerkins->GetActorLocation()
        : VillageRebuildQuest::PerkinsEncounterOrigin;

    APlayerController* BestPC = IsValid(TargetPC) ? TargetPC : nullptr;
    if (!BestPC)
    {
        double BestD2 = DBL_MAX;
        for (auto It = World->GetPlayerControllerIterator(); It; ++It)
        {
            APlayerController* PC = It->Get();
            APawn* Pawn = PC ? PC->GetPawn() : nullptr;
            if (!IsValid(Pawn)) continue;
            const double D2 = FVector::DistSquared(Pawn->GetActorLocation(), Origin);
            if (D2 < BestD2) { BestD2 = D2; BestPC = PC; }
        }
    }
    if (!BestPC) return;

    TWeakObjectPtr<AFPSGAMEPlayerController> WeakPC = Cast<AFPSGAMEPlayerController>(BestPC);
    TWeakObjectPtr<AVillageStablemasterMounted> WeakPerkins = WildernessPerkins;
    World->GetTimerManager().ClearTimer(AutoPerkinsDialogueTimer);
    World->GetTimerManager().SetTimer(AutoPerkinsDialogueTimer,
        FTimerDelegate::CreateWeakLambda(this, [WeakPC, WeakPerkins]()
        {
            AFPSGAMEPlayerController* PC = WeakPC.Get();
            AVillageStablemasterMounted* Perkins = WeakPerkins.Get();
            if (!IsValid(PC) || !IsValid(Perkins)) return;
            if (UChapelDialogueComponent* Dialogue = PC->GetChapelDialogue())
            {
                Dialogue->OpenWildernessPerkinsAfterRescue(Perkins);
            }
        }), FMath::Max(0.05f, DelaySeconds), false);
}

void UVillageRebuildQuestSubsystem::TickPerkinsEncounterAuthority(const FVillageRebuildQuestState& State)
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->HasAuthority() || !bPerkinsEncounterSpawned) return;

    const FVector Origin = WildernessPerkins.IsValid()
        ? WildernessPerkins->GetActorLocation()
        : VillageRebuildQuest::PerkinsEncounterOrigin;

    uint16 NextExt = State.FlagsExt;

    // 1. Player proximity discovery -> activate Perkins mounted archery combat!
    if ((NextExt & FVillageRebuildQuestState::ExtFlagPerkinsFound) == 0u)
    {
        const double RadSq = FMath::Square(static_cast<double>(VillageRebuildQuest::PerkinsDiscoverRadiusCm));
        for (auto It = World->GetPlayerControllerIterator(); It; ++It)
        {
            APawn* Pawn = It->IsValid() ? It->Get()->GetPawn() : nullptr;
            if (IsValid(Pawn) && FVector::DistSquared2D(Pawn->GetActorLocation(), Origin) <= RadSq)
            {
                NextExt |= FVillageRebuildQuestState::ExtFlagPerkinsFound;
                if (WildernessPerkins.IsValid())
                {
                    WildernessPerkins->SetEncounterStateAuthority(EPerkinsEncounterState::Combat);
                }
                break;
            }
        }
    }
    else if (WildernessPerkins.IsValid() && WildernessPerkins->GetEncounterState() == EPerkinsEncounterState::Standby)
    {
        WildernessPerkins->SetEncounterStateAuthority(EPerkinsEncounterState::Combat);
    }

    // 2. Check authoritative death of the Witch and FleshHand
    if ((NextExt & FVillageRebuildQuestState::ExtFlagWitchDefeated) == 0u)
    {
        AWitchRebuiltMonster* Witch = WildernessWitch.Get();
        if (!IsValid(Witch) || Witch->IsActorBeingDestroyed() || Witch->State == ENurseState::Dead || Witch->Health <= 0.f)
        {
            NextExt |= FVillageRebuildQuestState::ExtFlagWitchDefeated;
        }
    }
    if ((NextExt & FVillageRebuildQuestState::ExtFlagFleshHandDefeated) == 0u)
    {
        AFleshHandMonster* Hand = WildernessFleshHand.Get();
        if (!IsValid(Hand) || Hand->IsActorBeingDestroyed() || Hand->Dead())
        {
            NextExt |= FVillageRebuildQuestState::ExtFlagFleshHandDefeated;
        }
    }

    const bool bBothDefeated = (NextExt & FVillageRebuildQuestState::ExtFlagWitchDefeated) != 0u
        && (NextExt & FVillageRebuildQuestState::ExtFlagFleshHandDefeated) != 0u;

    if (bBothDefeated)
    {
        NextExt |= FVillageRebuildQuestState::ExtFlagPerkinsFound;
        ProtectEncounterPlayersForDialogueAuthority();
        if (WildernessPerkins.IsValid())
        {
            WildernessPerkins->SetEncounterStateAuthority(EPerkinsEncounterState::PostCombatDialogue);
        }
        Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::TalkPerkinsWilderness,
            State.DefeatedMask, State.Flags, NextExt, false);
        OpenForcedPerkinsDialogue(nullptr, 0.45f);
        return;
    }

    if (NextExt != State.FlagsExt)
    {
        Hills->SetVillageRebuildStateAuthority(State.GetStage(), State.DefeatedMask, State.Flags, NextExt, false);
    }
}

bool UVillageRebuildQuestSubsystem::GrantPerkinsGiftHorseAuthority(APlayerController* PC, FString& OutHorseName)
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid() || !Hills->HasAuthority()) return false;

    auto GrantToOnePC = [&](APlayerController* TargetPC, FString& OutName) -> bool
    {
        UColdSteelStatusModel* Model = ResolveStableModelForPC(World, TargetPC);
        if (!Model) return false;
        FGuid ProfileId = Model->ProfileView().NetworkProfileId;
        if (!ProfileId.IsValid())
        {
            ProfileId = FGuid::NewDeterministicGuid(TEXT("PerkinsGiftHorse/StandaloneFallback/V1"));
        }

        FStableMountRoster Book = Model->ProfileView().MountRoster;
        const FGuid GiftId = MakePerkinsGiftHorseId(ProfileId);
        if (const FStableMountRecord* Existing = Book.Find(GiftId))
        {
            OutName = Existing->DisplayName();
            return true;
        }

        FStableMountRecord Gift;
        Gift.HorseId = GiftId;
        Gift.BirthVersion = FStableHorseTraits::IndependentRolls;
        Gift.Level = 1;
        Gift.ApplyBirthLimits();
        Gift.Health = Gift.MaxHealth;
        Gift.Stamina = Gift.MaxStamina;
        OutName = Gift.DisplayName();
        Book.Horses.Add(Gift);

        // Intentionally leave Book.Deployed unset if empty so the Horse Tutorial teaches opening Mount Page & clicking "设为出战"!
        const bool bCommitted = Model->CommitMountRoster(MoveTemp(Book));
        if (bCommitted && TargetPC && !TargetPC->IsLocalController())
        {
            AColdSteelPlayerState* PS = IsValid(TargetPC->GetPawn())
                ? TargetPC->GetPawn()->GetPlayerState<AColdSteelPlayerState>()
                : TargetPC->GetPlayerState<AColdSteelPlayerState>();
            if (PS) PS->NotifyWarehouseUpgradeCommitted();
        }
        return bCommitted;
    };

    bool bAnyOk = false;
    APlayerController* PrimaryPC = IsValid(PC) ? PC : UGameplayStatics::GetPlayerController(World, 0);
    if (PrimaryPC && GrantToOnePC(PrimaryPC, OutHorseName))
    {
        bAnyOk = true;
    }

    // Also grant idempotently to all connected co-op teammates in the world so everyone receives a gift steed!
    for (auto It = World->GetPlayerControllerIterator(); It; ++It)
    {
        APlayerController* OtherPC = It->Get();
        if (!IsValid(OtherPC) || OtherPC == PrimaryPC || !IsValid(OtherPC->GetPawn())) continue;
        FString OtherName;
        if (GrantToOnePC(OtherPC, OtherName))
        {
            bAnyOk = true;
            if (auto* Ride = OtherPC->GetPawn()->FindComponentByClass<UHorseRiderComponent>())
            {
                Ride->ClientHorseNotice(FString::Printf(TEXT("珀金斯赠予了你一匹良马「%s」，已在背包→马匹栏入列！"), *OtherName));
            }
        }
    }
    return bAnyOk;
}

bool UVillageRebuildQuestSubsystem::HandleNunStableBriefingAuthority(APlayerController* PC, FString& OutMessage)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return false;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    if (State.GetStage() != EVillageRebuildStage::TalkNunForStable)
    {
        OutMessage = TEXT("请打开 [M] 键大地图，前往东原旷野的搜寻范围寻找马厩管理员·珀金斯。");
        return true;
    }

    Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::SearchAndRescuePerkins,
        State.DefeatedMask, State.Flags, State.FlagsExt, false);
    EnsurePerkinsEncounterActors(Hills->GetVillageRebuildQuestState());
    OutMessage = TEXT("已在 [M] 键大地图标出东原旷野的大致搜寻范围！跨过东溪木桥前往旷野寻找失踪的马厩管理员·珀金斯与走散马匹。");
    return true;
}

bool UVillageRebuildQuestSubsystem::HandlePerkinsAcceptGiftHorseAuthority(APlayerController* PC, FString& OutMessage)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return false;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    if (State.GetStage() > EVillageRebuildStage::TalkPerkinsWilderness)
    {
        ClearEncounterDialogueInvulnAuthority(PC);
        OutMessage = TEXT("良马已经登记进你的马匹栏了！请按马匹教程熟悉骑乘后回教堂向修女复命。");
        return true;
    }

    FString HorseName;
    if (!GrantPerkinsGiftHorseAuthority(PC, HorseName))
    {
        OutMessage = TEXT("马匹名册正在同步，请稍后再试。");
        return false;
    }

    const uint16 NextExt = State.FlagsExt | FVillageRebuildQuestState::ExtFlagGiftHorseGranted;
    Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::HorseTutorial,
        State.DefeatedMask, State.Flags, NextExt, false);

    // Clear temporary dialogue invulnerability immediately after dialogue completion!
    ClearEncounterDialogueInvulnAuthority();

    if (WildernessPerkins.IsValid())
    {
        WildernessPerkins->SetEncounterStateAuthority(EPerkinsEncounterState::Departing);
    }
    if (UWorld* World = GetWorld())
    {
        TWeakObjectPtr<UVillageRebuildQuestSubsystem> WeakSelf(this);
        World->GetTimerManager().SetTimer(DespawnPerkinsTimer,
            FTimerDelegate::CreateWeakLambda(this, [WeakSelf]()
            {
                if (auto* Self = WeakSelf.Get()) Self->DespawnPerkinsEncounter();
            }), 10.0f, false);
    }

    OutMessage = FString::Printf(
        TEXT("获赠良马「%s」（已入列背包 → 马匹栏）！珀金斯请你先回教堂向修女复命，她聚拢马匹后随后便回城镇。"),
        HorseName.IsEmpty() ? TEXT("东原良马") : *HorseName);
    return true;
}

void UVillageRebuildQuestSubsystem::HandlePerkinsWildernessDialogueClosedAuthority(APlayerController* PC)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return;
    ClearEncounterDialogueInvulnAuthority(PC);

    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    if (State.HasExtFlag(FVillageRebuildQuestState::ExtFlagGiftHorseGranted))
    {
        if (UWorld* World = GetWorld())
        {
            World->GetTimerManager().ClearTimer(DespawnPerkinsTimer);
        }
        DespawnPerkinsEncounter();
    }
}

bool UVillageRebuildQuestSubsystem::HandleCompleteHorseTutorialAuthority(APlayerController* PC, FString& OutMessage)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return false;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    if (State.GetStage() != EVillageRebuildStage::HorseTutorial)
    {
        return true;
    }
    if (PC && !PC->IsLocalController())
    {
        const UColdSteelStatusModel* GuestModel = ResolveStableModelForPC(GetWorld(), PC);
        if (!GuestModel || GuestModel->ProfileView().MountRoster.Horses.IsEmpty())
        {
            return false;
        }
    }

    const uint16 NextExt = State.FlagsExt | FVillageRebuildQuestState::ExtFlagHorseTutorialDone;
    Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::TalkNunForStableRepair,
        State.DefeatedMask, State.Flags, NextExt, false);
    OutMessage = TEXT("马匹教程完成！现在策马返回村庄教堂向修女复命，免费修复东门马厩。");
    return true;
}

bool UVillageRebuildQuestSubsystem::HandleNunStableRepairBriefingAuthority(APlayerController* PC, FString& OutMessage)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return false;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    if (Hills->IsStableRepaired())
    {
        Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::TalkPerkinsAtStable,
            State.DefeatedMask, State.Flags, State.FlagsExt | FVillageRebuildQuestState::ExtFlagHorseTutorialDone, false);
        OutMessage = TEXT("东门马厩已经修复，前往东门马厩与归位的马厩管理员·珀金斯交谈吧。");
        return true;
    }
    if (State.GetStage() != EVillageRebuildStage::HorseTutorial
        && State.GetStage() != EVillageRebuildStage::TalkNunForStableRepair
        && State.GetStage() != EVillageRebuildStage::RepairStable)
    {
        OutMessage = TEXT("请先在东原旷野解救马厩管理员·珀金斯。");
        return false;
    }

    const uint16 NextExt = State.FlagsExt | FVillageRebuildQuestState::ExtFlagHorseTutorialDone;
    Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::RepairStable,
        State.DefeatedMask, State.Flags, NextExt, false);
    OutMessage = TEXT("已展开村庄建设面板并定位「修复马厩」——本次修复无需任何材料或灵魂消耗！");
    return true;
}

bool UVillageRebuildQuestSubsystem::HandlePerkinsStableCompleteAuthority(APlayerController* PC, FString& OutMessage)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return false;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    if (State.GetStage() != EVillageRebuildStage::TalkPerkinsAtStable)
    {
        OutMessage = TEXT("马厩已经全面恢复营业，欢迎随时前来挑选良马与马具。");
        return true;
    }

    const uint16 NextExt = State.FlagsExt | FVillageRebuildQuestState::ExtFlagTalkedPerkinsHome;
    const EVillageRebuildStage NextStage = Hills->IsLumberMillRepaired()
        ? EVillageRebuildStage::TalkNunForMine
        : EVillageRebuildStage::TalkNunForLumberMill;
    Hills->SetVillageRebuildStateAuthority(NextStage, State.DefeatedMask, State.Flags, NextExt, false);
    OutMessage = (NextStage == EVillageRebuildStage::TalkNunForMine)
        ? TEXT("马厩管理员·珀金斯已正式归位！任务四「恢复马厩」完成，已自动接取任务六「探寻矿洞」——回教堂找修女了解情况。")
        : TEXT("马厩管理员·珀金斯已正式归位！任务四「恢复马厩」完成，已自动接取任务五「收复伐木场」——先回教堂找修女了解情况。");
    return true;
}

bool UVillageRebuildQuestSubsystem::HandleNunLumberStartBriefingAuthority(APlayerController* PC, FString& OutMessage)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return false;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    if (State.GetStage() != EVillageRebuildStage::TalkNunForLumberMill)
    {
        OutMessage = TEXT("收复伐木场行动已在进行中。");
        return true;
    }

    if (Hills->IsTavernRepaired())
    {
        const FLumberMillQuestState LM = Hills->GetLumberMillQuestState();
        const bool bCleared = LM.bRepaired || LumberMillQuest::AreAllMonstersDefeated(LM.DefeatedMask);
        const EVillageRebuildStage NextStage = bCleared
            ? EVillageRebuildStage::ReportLumberMillToNun
            : EVillageRebuildStage::TalkNunForLumberCampaign;
        Hills->SetVillageRebuildStateAuthority(NextStage, State.DefeatedMask, State.Flags, State.FlagsExt, false);
        OutMessage = bCleared
            ? TEXT("酒馆早已建成，伐木场怪物也已肃清！现在即可向修女汇报恢复伐木场并了解据点升级。")
            : TEXT("酒馆已经重建完好，工作人员已有歇脚之所！现在听取林道伐木场的怪物情报，准备出发收复。");
        return true;
    }

    Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::RepairTavern, State.DefeatedMask, State.Flags, State.FlagsExt, false);
    OutMessage = TEXT("已展开村庄建设并定位「重建酒馆」：需消耗 20 块木材与 20 块石块，建好后即可开启收复伐木场行动！");
    return true;
}

bool UVillageRebuildQuestSubsystem::HandleNunLumberCampaignBriefingAuthority(APlayerController* PC, FString& OutMessage)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return false;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    if (!Hills->IsTavernRepaired())
    {
        Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::RepairTavern, State.DefeatedMask, State.Flags, State.FlagsExt, false);
        OutMessage = TEXT("请先在「村庄建设」中消耗 20 木材与 20 石块重建酒馆，让工作人员有安身歇脚之处。");
        return false;
    }
    if (State.GetStage() != EVillageRebuildStage::TalkNunForLumberCampaign
        && State.GetStage() != EVillageRebuildStage::RepairTavern)
    {
        OutMessage = TEXT("林道伐木场位置已标在地图上，请前往清剿盘踞的怪物。");
        return true;
    }

    FText BriefErr;
    Hills->AdvanceLumberMillBriefing(BriefErr);

    const FLumberMillQuestState LM = Hills->GetLumberMillQuestState();
    const bool bCleared = LM.bRepaired || LumberMillQuest::AreAllMonstersDefeated(LM.DefeatedMask);
    const EVillageRebuildStage NextStage = bCleared
        ? EVillageRebuildStage::ReportLumberMillToNun
        : EVillageRebuildStage::ClearLumberMillMonsters;
    Hills->SetVillageRebuildStateAuthority(NextStage, State.DefeatedMask, State.Flags, State.FlagsExt, false);
    OutMessage = bCleared
        ? TEXT("原来你早已清剿了伐木场里的全部怪物！现在立刻就能汇报恢复伐木场并了解外围据点升级。")
        : TEXT("已在大地图标出村东林道尽头的破败伐木场！请前往清剿 2 只巫婆、4 只感染犬与 1 只手脑。");
    return true;
}

bool UVillageRebuildQuestSubsystem::HandleNunLumberCompleteAuthority(APlayerController* PC, FString& OutMessage)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return false;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    if (State.IsPart6() || State.IsCompleted())
    {
        OutMessage = TEXT("伐木场已全面恢复运转，主线任务五「收复伐木场」已完成。");
        return true;
    }

    FText MillErr;
    if (!Hills->IsLumberMillRepaired())
    {
        if (!Hills->CompleteLumberMillQuest(MillErr))
        {
            OutMessage = MillErr.IsEmpty()
                ? TEXT("伐木场的怪物尚未全部清除，请清剿全部怪物后再回来汇报。")
                : MillErr.ToString();
            return false;
        }
    }

    const uint16 NextExt = State.FlagsExt | FVillageRebuildQuestState::ExtFlagOutpostIntroDone;
    Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::TalkNunForMine, State.DefeatedMask, State.Flags, NextExt, false);
    OutMessage = TEXT("林道伐木场已全面复原并通车！已展开「村庄建设 → 外围据点」检视营地升级；任务五完成，并自动接取任务六「探寻矿洞」——看完后与修女对话了解情况。");
    return true;
}

bool UVillageRebuildQuestSubsystem::HandleNunMineBriefingAuthority(APlayerController* PC, FString& OutMessage)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return false;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    if (State.GetStage() != EVillageRebuildStage::TalkNunForMine)
    {
        OutMessage = TEXT("矿洞调查行动已在进行中。");
        return true;
    }

    // Smoothly advance Quarry Quest out of Locked/TalkToNun so players can reclaim the Quarry without a second briefing!
    if (!Hills->IsQuarryRepaired())
    {
        FText IgnoreQuarryErr;
        Hills->AdvanceQuarryBriefing(IgnoreQuarryErr);
    }

    if (State.HasExtFlag(FVillageRebuildQuestState::ExtFlagMineBossCleared))
    {
        Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::ReportMineToNun,
            State.DefeatedMask, State.Flags, State.FlagsExt, false);
        OutMessage = TEXT("你先前已深入白崖深窟并击败了矿洞首领！现在即可直接向修女汇报矿洞中的发现。");
        return true;
    }

    Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::ExploreMineCavern,
        State.DefeatedMask, State.Flags, State.FlagsExt, false);
    OutMessage = Hills->IsQuarryRepaired()
        ? TEXT("白崖采石场矿洞入口已开放！前往村南白崖采石场进入白崖深窟，击败矿洞首领并查明异变源头。")
        : TEXT("已同步标出村南白崖采石场！请顺便收复白崖采石场打通矿洞入口，随后深入矿洞击败首领查明原因。");
    return true;
}

bool UVillageRebuildQuestSubsystem::HandleNunMineCompleteAuthority(APlayerController* PC, FString& OutMessage)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return false;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    if (State.IsCompleted())
    {
        OutMessage = TEXT("主线任务六「探寻矿洞」已完成。");
        return true;
    }
    if (State.GetStage() != EVillageRebuildStage::ReportMineToNun
        && !State.HasExtFlag(FVillageRebuildQuestState::ExtFlagMineBossCleared))
    {
        OutMessage = TEXT("请先前往白崖深窟完成一次矿洞探索（击败矿洞首领）后再向修女汇报。");
        return false;
    }

    uint16 NextExt = State.FlagsExt;
    const bool bReportAnna = (NextExt & FVillageRebuildQuestState::ExtFlagMineAnnaEventDone) != 0u
        && (NextExt & FVillageRebuildQuestState::ExtFlagMineAnnaReportedToNun) == 0u;
    const bool bReportPavel = (NextExt & FVillageRebuildQuestState::ExtFlagMinePavelEventDone) != 0u
        && (NextExt & FVillageRebuildQuestState::ExtFlagMinePavelReportedToNun) == 0u;
    if (bReportAnna)  NextExt |= FVillageRebuildQuestState::ExtFlagMineAnnaReportedToNun;
    if (bReportPavel) NextExt |= FVillageRebuildQuestState::ExtFlagMinePavelReportedToNun;
    NextExt &= static_cast<uint16>(~FVillageRebuildQuestState::ExtFlagMineHiddenPendingReturn);

    Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::Completed,
        State.DefeatedMask, State.Flags, NextExt, false);
    OutMessage = (bReportAnna || bReportPavel)
        ? TEXT("修女垂首为骑士安娜与魔法师帕维尔的最后坚守祈祷……主线第一章任务六「探寻矿洞」圆满完成。")
        : TEXT("已向修女汇报矿洞魔晶异变真相，主线第一章任务六「探寻矿洞」圆满完成！");
    return true;
}

bool UVillageRebuildQuestSubsystem::HandleNunMineHiddenAckAuthority(APlayerController* PC, FString& OutMessage)
{
    if (!Hills.IsValid() || !Hills->HasAuthority()) return false;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();

    uint16 NextExt = State.FlagsExt;
    const bool bAnna = (NextExt & FVillageRebuildQuestState::ExtFlagMineAnnaEventDone) != 0u
        && (NextExt & FVillageRebuildQuestState::ExtFlagMineAnnaReportedToNun) == 0u;
    const bool bPavel = (NextExt & FVillageRebuildQuestState::ExtFlagMinePavelEventDone) != 0u
        && (NextExt & FVillageRebuildQuestState::ExtFlagMinePavelReportedToNun) == 0u;
    if (bAnna)  NextExt |= FVillageRebuildQuestState::ExtFlagMineAnnaReportedToNun;
    if (bPavel) NextExt |= FVillageRebuildQuestState::ExtFlagMinePavelReportedToNun;
    NextExt &= static_cast<uint16>(~FVillageRebuildQuestState::ExtFlagMineHiddenPendingReturn);

    Hills->SetVillageRebuildStateAuthority(State.GetStage(),
        State.DefeatedMask, State.Flags, NextExt, false);
    OutMessage = (bAnna && bPavel)
        ? TEXT("修女闭目为骑士安娜与魔法师帕维尔献上祈祷：「他们克制住了疯狂、陪你战至最后一刻，林道村庄永远铭记他们的牺牲。」")
        : (bAnna
            ? TEXT("修女闭目为骑士安娜献上祈祷：「即便深陷侵蚀，安娜仍以骑士之魂与你并肩战至终局……村庄永远铭记她。」")
            : TEXT("修女闭目为魔法师帕维尔献上祈祷：「即便深陷疯狂，帕维尔仍燃尽最后火光与你战至终局……村庄永远铭记他。」"));
    return true;
}

// ---------------------------------------------------------------------------
// Client-local Interactive Horse Tutorial (Part 4 Stage == HorseTutorial)
// ---------------------------------------------------------------------------

void UVillageRebuildQuestSubsystem::ResetHorseTutorialLocal()
{
    HorseTutorialStep = 0;
    bHorseTutInitialized = false;
    bHorseTutHadDeployedAtStart = false;
    bHorseTutSawMountPage = false;
    bHorseTutSentComplete = false;
    HorseTutCanterAccumSec = 0.f;
    HorseTutStep2ElapsedSec = 0.f;
}

void UVillageRebuildQuestSubsystem::TickHorseTutorialLocal(float DeltaTime, const FVillageRebuildQuestState& State)
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_DedicatedServer) return;

    if (State.GetStage() != EVillageRebuildStage::HorseTutorial)
    {
        if (bHorseTutInitialized) ResetHorseTutorialLocal();
        return;
    }

    AFPSGAMEPlayerController* LocalPC = Cast<AFPSGAMEPlayerController>(UGameplayStatics::GetPlayerController(World, 0));
    APawn* LocalPawn = LocalPC ? LocalPC->GetPawn() : nullptr;
    UGameInstance* GI = World->GetGameInstance();
    UColdSteelStatusModel* Model = GI ? GI->GetSubsystem<UColdSteelStatusModel>() : nullptr;
    if (!LocalPC || !IsValid(LocalPawn) || !Model) return;
    if (World->GetNetMode() == NM_Client && Model->ProfileView().MountRoster.Horses.IsEmpty()) return;

    if (!bHorseTutInitialized)
    {
        bHorseTutInitialized = true;
        HorseTutorialStep = 0;
        bHorseTutHadDeployedAtStart = Model->ProfileView().MountRoster.Deployed.IsValid();
        bHorseTutSawMountPage = false;
        bHorseTutSentComplete = false;
        HorseTutCanterAccumSec = 0.f;
        HorseTutStep2ElapsedSec = 0.f;
    }

    if (UColdSteelHUDWidget* HUD = LocalPC->GetColdSteelHUD())
    {
        if (HUD->IsInventoryOpen() && HUD->IsMountTabActive())
        {
            bHorseTutSawMountPage = true;
        }
    }

    const bool bSeated = UHorseRiderComponent::IsSeated(LocalPawn);
    const bool bCantering = UHorseRiderComponent::IsCantering(LocalPawn);

    if (HorseTutorialStep == 0)
    {
        const bool bDeployed = Model->ProfileView().MountRoster.Deployed.IsValid();
        if ((bDeployed && (!bHorseTutHadDeployedAtStart || bHorseTutSawMountPage)) || bSeated)
        {
            HorseTutorialStep = bSeated ? 2 : 1;
            Model->PostNotice(TEXT("马匹教程"), TEXT("已绑定出战马匹！按 [X] 召唤坐骑，靠近长按 [E] 上马。"),
                FString(), 3.8f, EColdSteelNoticeTone::Success);
        }
    }
    else if (HorseTutorialStep == 1)
    {
        if (bSeated)
        {
            HorseTutorialStep = 2;
            HorseTutCanterAccumSec = 0.f;
            HorseTutStep2ElapsedSec = 0.f;
            Model->PostNotice(TEXT("马匹教程"), TEXT("上马成功！按住 [Shift] 疾驰体验马匹体力条，留意下方骑乘状态栏。"),
                FString(), 4.2f, EColdSteelNoticeTone::Success);
        }
    }
    else if (HorseTutorialStep == 2)
    {
        if (bSeated)
        {
            HorseTutStep2ElapsedSec += DeltaTime;
            if (bCantering) HorseTutCanterAccumSec += DeltaTime;
        }
        if (HorseTutCanterAccumSec >= 1.0f || HorseTutStep2ElapsedSec >= 5.5f)
        {
            HorseTutorialStep = 3;
            Model->PostNotice(TEXT("马匹教程"), TEXT("干得漂亮！减速后长按 [E] 练习下马，或直接策马回村向修女复命。"),
                FString(), 4.2f, EColdSteelNoticeTone::Success);
        }
    }
    else if (HorseTutorialStep == 3 && !bHorseTutSentComplete)
    {
        // Complete as soon as the player dismounts OR rides back toward East Bridge / Village!
        const bool bNearVillageOrBridge = (LocalPawn->GetActorLocation().Y < 62000.0);
        if (!bSeated || bNearVillageOrBridge)
        {
            bHorseTutSentComplete = true;
            if (UChapelDialogueComponent* Dialogue = LocalPC->GetChapelDialogue())
            {
                Dialogue->RequestCompleteHorseTutorial();
            }
        }
    }
}
