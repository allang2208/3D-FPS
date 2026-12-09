#include "TemperateHillsWorld.h"
#include "VillageOutpostUpgrades.h"
#include "HillsNightRaidSubsystem.h"
#include "../FPSWeatherManager.h"
#include "LumberMillOperationsSubsystem.h"
#include "QuarryOperationsSubsystem.h"
#include "IronMineOperationsSubsystem.h"
#include "WitchHutOutpostSubsystem.h"
#include "HunterLodgeOutpostSubsystem.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../UI/ColdSteelCurrency.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Engine/World.h"
#include "Engine/GameInstance.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"

bool ATemperateHillsWorld::SaveConvoyRescues(TArray<FHillsConvoyRescue> Next, bool bQuarry, int32 ForfeitDay, bool bIronMine)
{
    if (!HasAuthority() || !IsForestVillage() || Slot.IsEmpty() || !WorldId.IsValid()) return false;
    auto* Save = LoadWorldSave();
    if (!Save || Save->WorldId != WorldId || Save->Seed != Seed || Save->Version > 6 ||
        Save->VillagePlanVersion > UTemperateHillsSave::CurrentVillagePlanVersion ||
        Save->QuarryQuestVersion > UTemperateHillsSave::CurrentQuarryQuestVersion ||
        Save->LumberMillQuestVersion > UTemperateHillsSave::CurrentLumberMillQuestVersion ||
        Save->IronMineQuestVersion > UTemperateHillsSave::CurrentIronMineQuestVersion) return false;

    Save->ConvoyRescues = MoveTemp(Next);
    if (ForfeitDay >= 0)
    {
        if (bIronMine)
        {
            Save->IronMineLastSettledDay = ForfeitDay;
            Save->IronMineQuestVersion = UTemperateHillsSave::CurrentIronMineQuestVersion;
        }
        else if (bQuarry)
        {
            Save->QuarryLastSettledDay = ForfeitDay;
            Save->QuarryQuestVersion = UTemperateHillsSave::CurrentQuarryQuestVersion;
        }
        else
        {
            Save->LumberMillLastSettledDay = ForfeitDay;
            Save->LumberMillQuestVersion = UTemperateHillsSave::CurrentLumberMillQuestVersion;
            if (IsWitchHutOccupied())
                Save->WitchHutLastSettledDay = FMath::Max(WitchHutLastSettledDay, ForfeitDay);
            if (IsHunterLodgeOperational())
            {
                Save->OutpostUpgradeVersion = FMath::Max(UTemperateHillsSave::CurrentOutpostUpgradeVersion, Save->OutpostUpgradeVersion);
                Save->HunterLodgeLastSettledDay = FMath::Max(HunterLodgeLastSettledDay, ForfeitDay);
            }
        }
    }
    if (!WriteWorldSave(Save))
    {
        UE_LOG(LogTemp, Warning, TEXT("OUTPOST_CONVOY could not save rescue ledger for %s"), *Slot);
        return false;
    }
    ConvoyRescues = MoveTemp(Save->ConvoyRescues);
    if (ForfeitDay >= 0)
    {
        if (bIronMine) IronMineLastSettledDay = ForfeitDay;
        else if (bQuarry) QuarryLastSettledDay = ForfeitDay;
        else
        {
            LumberMillLastSettledDay = ForfeitDay;
            if (IsWitchHutOccupied()) WitchHutLastSettledDay = Save->WitchHutLastSettledDay;
            if (IsHunterLodgeOperational()) HunterLodgeLastSettledDay = Save->HunterLodgeLastSettledDay;
        }
    }
    return true;
}

bool ATemperateHillsWorld::CommitHunterLodgeLastSettledDay(int32 Day)
{
    if (!HasAuthority() || !IsForestVillage() || Slot.IsEmpty() || !WorldId.IsValid()) return false;
    if (Day < HunterLodgeLastSettledDay) return true;
    auto* Save = LoadWorldSave();
    if (!Save || Save->WorldId != WorldId || Save->Seed != Seed || Save->Version > 6 ||
        Save->VillagePlanVersion > UTemperateHillsSave::CurrentVillagePlanVersion)
    {
        return false;
    }
    Save->OutpostUpgradeVersion = FMath::Max(UTemperateHillsSave::CurrentOutpostUpgradeVersion, Save->OutpostUpgradeVersion);
    Save->OutpostUpgradeRanks = OutpostUpgradeRanks;
    Save->OutpostUpgradeRanksExt = OutpostUpgradeRanksExt;
    Save->HunterLodgeLastSettledDay = Day;
    if (!WriteWorldSave(Save))
    {
        UE_LOG(LogTemp, Error, TEXT("HUNTER_OUTPOST failed saving HunterLodgeLastSettledDay=%d"), Day);
        return false;
    }
    HunterLodgeLastSettledDay = Day;
    return true;
}

bool ATemperateHillsWorld::RecordConvoyForfeit(bool bQuarry, int32 Day, bool bRescueEligible, bool bIronMine)
{
    const int32 LastSettled = bIronMine ? IronMineLastSettledDay : (bQuarry ? QuarryLastSettledDay : LumberMillLastSettledDay);
    if (Day <= LastSettled) return true;
    auto Next = ConvoyRescues;
    if (bRescueEligible)
    {
        auto& Rescue = Next.AddDefaulted_GetRef();
        Rescue.Day = Day;
        Rescue.bQuarry = bQuarry && !bIronMine;
        Rescue.bIronMine = bIronMine;
        Rescue.bResearch = !bQuarry && !bIronMine && IsWitchHutOccupied();
        Rescue.bHunterLodge = !bQuarry && !bIronMine && IsHunterLodgeOperational();
    }
    return SaveConvoyRescues(MoveTemp(Next), bQuarry, Day, bIronMine);
}

void ATemperateHillsWorld::UpdateConvoyRescues()
{
    using namespace VillageOutpostUpgrades;
    auto* World = GetWorld();
    const auto* Raid = World->GetSubsystem<UHillsNightRaidSubsystem>();
    if (Raid && !Raid->GetVillageAlert().IsSet()) return;
    const int32 Today = SkyWeather->GetScheduleDay();
    const float Hour = SkyWeather->NormalizedDayTime * 24.f;
    const bool bBlocked = Raid && Raid->HasUnresolvedInvasion();
    const double Now = World->GetTimeSeconds();
    // Observe every clearance edge, even during the final second before noon.
    const auto Expired = [Today, Hour](const FHillsConvoyRescue& R)
    {
        return Today > R.Day + 1 || (Today == R.Day + 1 && Hour >= EmergencyRescueDeadlineHour);
    };
    const auto Earned = [Today, Hour, bBlocked](const FHillsConvoyRescue& R)
    {
        return !bBlocked && Today == R.Day + 1 && Hour < EmergencyRescueDeadlineHour;
    };
    const bool bTransition = ConvoyRescues.ContainsByPredicate([&](const auto& R)
    {
        return !R.bReleased && (Expired(R) || Earned(R));
    });
    if (!bTransition && (Now < NextConvoyReceiptAttempt ||
        !ConvoyRescues.ContainsByPredicate([](const auto& R) { return R.bReleased; }))) return;
    NextConvoyReceiptAttempt = Now + 1.;

    struct FRecipient { AColdSteelPlayerState* Player; UColdSteelStatusModel* Model; };
    TMap<FGuid, FRecipient> Online;
    for (auto It = World->GetPlayerControllerIterator(); It; ++It)
    {
        auto* PC = It->Get();
        if (!IsValid(PC)) continue;
        auto* PS = PC->GetPlayerState<AColdSteelPlayerState>();
        if (!PS) continue;
        auto* Model = PC->IsLocalController() ? GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() :
            (PS->IsGuestInitialized() && !PS->CampfireGuestSlot().IsEmpty() ? PS->GetShadowModel() : nullptr);
        if (Model && Model->ProfileView().NetworkProfileId.IsValid())
            Online.Add(Model->ProfileView().NetworkProfileId, FRecipient{PS, Model});
    }

    // Commit clearance and all admitted recipients together before crediting profiles.
    // A cold world with no admitted players keeps the earned delivery until its first roster.
    if (bTransition || (!Online.IsEmpty() && ConvoyRescues.ContainsByPredicate([](const auto& R)
        { return R.bReleased && R.Recipients.IsEmpty(); })))
    {
        auto Next = ConvoyRescues;
        Next.RemoveAll([&](const auto& R) { return !R.bReleased && Expired(R); });
        for (auto& R : Next)
        {
            if (!R.bReleased && Earned(R))
            {
                R.bReleased = true;
                R.Ranks = OutpostUpgradeRanks;
                R.RanksExt = OutpostUpgradeRanksExt;
            }
            if (R.bReleased && R.Recipients.IsEmpty()) Online.GenerateKeyArray(R.Recipients);
        }
        if (!SaveConvoyRescues(MoveTemp(Next))) return;
    }
    if (Online.IsEmpty() || ConvoyRescues.IsEmpty()) return;
    auto Next = ConvoyRescues;
    bool bChanged = false;
    for (int32 I = Next.Num() - 1; I >= 0; --I)
    {
        auto& R = Next[I];
        if (!R.bReleased || R.Recipients.IsEmpty()) continue;
        const auto Route = R.bIronMine ? EOutpost::IronMine : (R.bQuarry ? EOutpost::Quarry : EOutpost::LumberMill);
        const uint32 Generation = R.bIronMine ? IronMineQuest.Generation : (R.bQuarry ? QuarryQuest.Generation : LumberMillQuest.Generation);
        const FString CargoKey = DeliveryReceiptKey(Route, WorldId, Generation, R.Day, true);
        const FString ResearchKey = DeliveryReceiptKey(EOutpost::WitchHut, WorldId, MageRescueQuest.Generation, R.Day, true);
        const FString HunterKey = DeliveryReceiptKey(EOutpost::HunterLodge, WorldId, LumberMillQuest.Generation, R.Day, true);
        const int32 Amount = ScaledCount(
            R.bIronMine ? DailyIronOreQuota(R.RanksExt) : (R.bQuarry ? DailyStoneQuota(R.Ranks) : DailyWoodQuota(R.Ranks)),
            EmergencyRescuePercent);
        for (int32 P = R.Recipients.Num() - 1; P >= 0; --P)
        {
            const auto* Peer = Online.Find(R.Recipients[P]);
            if (!Peer || Peer->Model->HasUnconfirmedTransactionSave() || Peer->Model->IsStagingNetworkContainer()) continue;
            const auto HasReceipt = [&](const FString& Key) { return Peer->Model->ProfileView().CampfireWorldReceipts.Contains(Key); };
            if (!HasReceipt(CargoKey))
            {
                if (R.bIronMine) Peer->Player->GrantIronMineOreDelivery(WorldId, Generation, R.Day, Amount, R.RanksExt, EmergencyRescuePercent);
                else if (R.bQuarry) Peer->Player->GrantQuarryStoneDelivery(WorldId, Generation, R.Day, Amount, R.Ranks, EmergencyRescuePercent);
                else Peer->Player->GrantLumberMillWoodDelivery(WorldId, Generation, R.Day, Amount, R.Ranks, EmergencyRescuePercent);
            }
            if (R.bResearch && !HasReceipt(ResearchKey))
                Peer->Player->GrantWitchHutResearchDelivery(WorldId, MageRescueQuest.Generation, R.Day, R.Ranks, EmergencyRescuePercent);
            if (R.bHunterLodge && !HasReceipt(HunterKey))
                Peer->Player->GrantHunterLodgeDelivery(WorldId, LumberMillQuest.Generation, R.Day, R.RanksExt, EmergencyRescuePercent);
            if (!HasReceipt(CargoKey) || (R.bResearch && !HasReceipt(ResearchKey)) || (R.bHunterLodge && !HasReceipt(HunterKey))) continue;
            R.Recipients.RemoveAtSwap(P);
            bChanged = true;
        }
        if (R.Recipients.IsEmpty()) Next.RemoveAtSwap(I);
    }
    if (bChanged) SaveConvoyRescues(MoveTemp(Next));
}

void ATemperateHillsWorld::OnRep_OutpostUpgrades()
{
    if (UWorld* World = GetWorld())
    {
        if (auto* LumberOps = World->GetSubsystem<ULumberMillOperationsSubsystem>())
        {
            LumberOps->NotifyMillStateChanged(this);
        }
        if (auto* QuarryOps = World->GetSubsystem<UQuarryOperationsSubsystem>())
        {
            QuarryOps->NotifyQuarryStateChanged(this);
        }
        if (auto* IronOps = World->GetSubsystem<UIronMineOperationsSubsystem>())
        {
            IronOps->NotifyIronMineStateChanged(this);
        }
        if (auto* WitchOps = World->GetSubsystem<UWitchHutOutpostSubsystem>())
        {
            WitchOps->NotifyOutpostStateChanged(this);
        }
        if (auto* HunterOps = World->GetSubsystem<UHunterLodgeOutpostSubsystem>())
        {
            HunterOps->NotifyOutpostStateChanged(this);
        }
    }
}

bool ATemperateHillsWorld::PurchaseOutpostUpgrade(APawn* Payer, int32 TrackIndex, int32 ExpectedRank, FText& Failure)
{
    Failure = FText::GetEmpty();
    auto* Controller = Payer ? Cast<APlayerController>(Payer->GetController()) : nullptr;
    if (!HasAuthority() || !IsForestVillage() || !Controller || Controller->GetPawn() != Payer ||
        !Payer->HasAuthority() || Payer->GetWorld() != GetWorld() || Slot.IsEmpty() || !WorldId.IsValid() ||
        bPurchasingOutpostUpgrade)
    {
        Failure = FText::FromString(TEXT("当前村庄据点账本尚未就绪，请稍后重试。"));
        return false;
    }

    using namespace VillageOutpostUpgrades;
    if (!ValidTrack(TrackIndex))
    {
        Failure = FText::FromString(TEXT("无效的据点升级项目。"));
        return false;
    }

    const EOutpost Outpost = OutpostOfTrack(TrackIndex);
    if (Outpost == EOutpost::HunterLodge)
    {
        if (!IsHunterLodgeOperational())
        {
            Failure = FText::FromString(TEXT("需先完成「重建伐木场」以贯通运木马车补给线，才能升级狩猎小屋。"));
            return false;
        }
    }
    else if (Outpost == EOutpost::IronMine)
    {
        if (!IsIronMineRepaired())
        {
            Failure = FText::FromString(TEXT("需先完成「重夺赤岭铁矿场」任务，才能升级赤岭铁矿场。"));
            return false;
        }
    }
    else if (Outpost == EOutpost::Observatory)
    {
        if (!IsScientistRescueQuestCompleted() && !ScientistRescueQuest.bScientistRescued)
        {
            Failure = FText::FromString(TEXT("需先解救山顶天文台科学家（完成「拯救科学家」），才能升级山顶天文台。"));
            return false;
        }
    }
    else if (Outpost == EOutpost::WitchHut)
    {
        if (!IsWitchHutOccupied())
        {
            Failure = FText::FromString(TEXT("需先在村庄建设中完成「占领女巫小屋」，才能升级林间研究站。"));
            return false;
        }
    }
    else if (Outpost == EOutpost::Quarry)
    {
        if (!IsQuarryRepaired())
        {
            Failure = FText::FromString(TEXT("需先完成「重建采石场」任务，才能升级白崖采石场。"));
            return false;
        }
    }
    else if (!IsLumberMillRepaired())
    {
        Failure = FText::FromString(TEXT("需先完成「重建伐木场」任务，才能升级林道伐木场。"));
        return false;
    }

    const int32 CurrentRank = RankSplit(OutpostUpgradeRanks, OutpostUpgradeRanksExt, TrackIndex);
    if (CurrentRank != ExpectedRank)
    {
        Failure = FText::FromString(TEXT("该项目等级已变更，请按最新报价重新确认。"));
        return false;
    }
    const int32 Cost = Price(TrackIndex, CurrentRank);
    if (Cost <= 0 || CurrentRank >= MaxRank(TrackIndex))
    {
        Failure = FText::FromString(TEXT("该项目已升至满级。"));
        return false;
    }

    TGuardValue<bool> Guard(bPurchasingOutpostUpgrade, true);

    auto* Model = ColdSteelAuthority::ForPawn(Payer);
    const bool bGuest = !Controller->IsLocalController();
    auto* PS = Payer->GetPlayerState<AColdSteelPlayerState>();
    if (!Model || Model->IsStagingNetworkContainer() || Model->HasUnconfirmedTransactionSave() ||
        (bGuest && (!PS || !PS->IsGuestInitialized() || PS->GetShadowModel() != Model)))
    {
        Failure = FText::FromString(TEXT("灵魂档案尚未就绪，请稍后重试。"));
        return false;
    }
    const FString PlayerSlot = bGuest ? PS->CampfireGuestSlot() : Model->ProfileSlot();
    if (PlayerSlot.IsEmpty())
    {
        Failure = FText::FromString(TEXT("灵魂档案槽位无效。"));
        return false;
    }

    auto* Save = LoadWorldSave();
    if (!Save || Save->WorldId != WorldId || Save->Seed != Seed || Save->Version > 6 ||
        Save->VillagePlanVersion > UTemperateHillsSave::CurrentVillagePlanVersion)
    {
        Failure = FText::FromString(TEXT("无法读取当前村庄存档。"));
        return false;
    }

    Model->SyncRuntime();
    auto Profile = Model->Snapshot();
    if (Profile.CampfireInventoryRevision == MAX_int64 || (bGuest && Profile.ServerSoulDebits > ColdSteelCurrency::MaxSouls - Cost))
    {
        Failure = FText::FromString(TEXT("灵魂账本无法结算。"));
        return false;
    }
    if (!ColdSteelCurrency::Debit(Profile, Cost))
    {
        Failure = FText::FromString(FString::Printf(TEXT("灵魂不足，升级需要 %d 灵魂。"), Cost));
        return false;
    }
    if (bGuest) Profile.ServerSoulDebits += Cost;

    const bool bExtTrack = IsExtTrack(TrackIndex);
    const uint64 NextRanks = bExtTrack ? OutpostUpgradeRanks : SetRank(OutpostUpgradeRanks, TrackIndex, CurrentRank + 1);
    const uint64 NextRanksExt = bExtTrack ? SetRankExt(OutpostUpgradeRanksExt, TrackIndex, CurrentRank + 1) : OutpostUpgradeRanksExt;
    const FString ReceiptKey = FString::Printf(TEXT("OutpostUpg_%s_T%d_R%d"),
        *WorldId.ToString(EGuidFormats::Digits), TrackIndex, CurrentRank + 1);
    if (!Model->CommitCampfireState(MoveTemp(Profile), ReceiptKey, bGuest ? PlayerSlot : FString()))
    {
        Failure = FText::FromString(Model->ResultMessage().IsEmpty() ? TEXT("灵魂扣款保存失败，请重试。") : Model->ResultMessage());
        return false;
    }

    Save->OutpostUpgradeVersion = UTemperateHillsSave::CurrentOutpostUpgradeVersion;
    Save->OutpostUpgradeRanks = NextRanks;
    Save->OutpostUpgradeRanksExt = NextRanksExt;
    if (!WriteWorldSave(Save))
    {
        UE_LOG(LogTemp, Error, TEXT("OUTPOST_UPG save failed after debit track=%d rank=%d"), TrackIndex, CurrentRank + 1);
    }

    OutpostUpgradeRanks = NextRanks;
    OutpostUpgradeRanksExt = NextRanksExt;
    OnRep_OutpostUpgrades();
    ForceNetUpdate();
    if (bGuest && PS)
    {
        PS->NotifyWarehouseUpgradeCommitted();
    }

    UE_LOG(LogTemp, Display, TEXT("OUTPOST_UPG purchased track=%d (%s) Lv%d -> Lv%d cost=%d souls (ranks=0x%llx ext=0x%llx)"),
        TrackIndex, TrackTitle(TrackIndex), CurrentRank, CurrentRank + 1, Cost, OutpostUpgradeRanks, OutpostUpgradeRanksExt);
    return true;
}
