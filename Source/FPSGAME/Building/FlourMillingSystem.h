#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Containers/Ticker.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "FlourMillingSystem.generated.h"

class AActor;
class AFPSWeatherManager;
class UColdSteelStatusModel;

DECLARE_MULTICAST_DELEGATE_ThreeParams(FFlourMillingNetworkResult, const FString& /*Mode*/, bool /*bSuccess*/, const FString& /*Message*/);

/**
 * Windmill flour-milling subsystem (10 wheat -> 1 flour sack, 12 in-game hours per sack).
 *
 * - Progress tracks the canonical world calendar clock (AFPSWeatherManager: DaySerial*24 + NormalizedDayTime*24),
 *   so both real-time play and time-skip/rest advance milling seamlessly without wall-clock drift.
 * - Single-transaction inventory mutations (deduct wheat from backpack+main warehouse; collect 2x2 flour into backpack,
 *   keeping product safely stored in the mill if backpack space is insufficient).
 * - Host/Server authoritative in multiplayer via ColdSteelStationNet (mill.start / mill.collect); zero UI/VFX cost on DedicatedServer.
 */
UCLASS()
class FPSGAME_API UFlourMillingSystem : public UGameInstanceSubsystem
{
    GENERATED_BODY()

public:
    static constexpr int64 WheatPerBag = 10;
    static constexpr int64 FlourPerBag = 1;
    static constexpr double HoursPerBag = 12.0;
    static constexpr int64 MaxBatch = 20;
    static constexpr int64 FlourStackLimit = 10;

    static const TCHAR* WheatItemId() { return TEXT("wheat"); }
    static const TCHAR* FlourItemId() { return TEXT("flour"); }

    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void Deinitialize() override;

    /** Live evaluated view of the local (or authority-scoped) player's milling job against the current game clock. */
    FColdSteelFlourMillJob CurrentJob(const UColdSteelStatusModel* Model = nullptr) const;
    bool HasActiveJob(const UColdSteelStatusModel* Model = nullptr) const;
    bool IsJobComplete(const UColdSteelStatusModel* Model = nullptr) const;
    float JobProgress(const UColdSteelStatusModel* Model = nullptr) const;
    double RemainingGameHours(const UColdSteelStatusModel* Model = nullptr) const;

    /** Available wheat across backpack + compartment + personal main warehouse. */
    int64 AvailableWheat(const UColdSteelStatusModel* Model = nullptr) const;
    int64 MaxAffordableBatch(const UColdSteelStatusModel* Model = nullptr) const;

    /** Authoritative operations (clients forward through ColdSteelStationNet::Request to Host/Server). */
    bool StartMilling(int64 Batch, FString& Reason, AActor* MillKeeper = nullptr);
    bool CollectFlour(FString& Reason, AActor* MillKeeper = nullptr);

    /** Evaluates a persisted job struct against the active world calendar clock without mutating state. */
    FColdSteelFlourMillJob EvaluateJob(const FColdSteelFlourMillJob& Raw) const;

    /** Formats remaining in-game hours cleanly in Chinese (e.g. "11 小时 42 分钟"). */
    static FString FormatGameHours(double Hours);
    static FString FormatTotalGameHours(double Hours);

    FFlourMillingNetworkResult OnNetworkResult;

private:
    UColdSteelStatusModel* ActiveModel() const;
    bool SampleWorldClock(double& OutCalendarHours, FString& OutWorldKey) const;
    bool TickAuthorityClocks(float DeltaSeconds);
    void AdvanceModelJobClock(UColdSteelStatusModel* Model, bool bAllowPersist);

    mutable TWeakObjectPtr<AFPSWeatherManager> CachedWeather;
    mutable TWeakObjectPtr<UWorld> CachedWeatherWorld;
    FTSTicker::FDelegateHandle ClockTickerHandle;
    double LastPersistCheckSeconds = 0.0;
};
