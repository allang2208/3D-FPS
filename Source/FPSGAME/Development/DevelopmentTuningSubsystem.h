#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "DevelopmentTuningSubsystem.generated.h"

class APlayerController;
class AController;
class APawn;
class AActor;
class UColdSteelStatusModel;

UENUM(BlueprintType)
enum class EDevelopmentTuningOption : uint8
{
    Invincible,
    OneHitKill,
    InfiniteReserveAmmo,
    InfiniteMana,
    NoAbilityCooldown,
    /** 建造不消耗资源：放置体素块时不扣背包／仓库里的体块。 */
    FreeBuilding,
    /** Local development view; off is the existing first-person camera. */
    ThirdPersonView,
    /** Hold the third-person observation camera in world space for action viewing. */
    FixedThirdPersonView,
    /** Forge, alchemy and woodworking inputs are supplied for this session. */
    FreeCrafting,
    /** Local authoritative player can plant without seeds; normal growth and yields remain. */
    FreePlanting,
    /** Temporary access to equipment recipes and artisan plans. Never writes a learned record. */
    UnlockAllPlans
};

/** Single-player session overrides. These flags are deliberately absent from the profile/save. */
UCLASS()
class FPSGAME_API UDevelopmentTuningSubsystem : public UGameInstanceSubsystem
{
    GENERATED_BODY()
public:
    static UDevelopmentTuningSubsystem* Find(const UObject* Context);
    bool InfiniteReserveFor(const APawn* Pawn) const;
    static bool IsPlayerOptionEnabled(const APawn* Pawn, EDevelopmentTuningOption Option);
    static bool ShouldOneHitKill(const AActor* Victim, AController* DamageInstigator, AActor* DamageCauser);
    static bool IsFreeCrafting(const UColdSteelStatusModel* Model);
    static bool IsFreePlanting(const UColdSteelStatusModel* Model);
    static bool AreAllPlansUnlocked(const UColdSteelStatusModel* Model);

    UFUNCTION(BlueprintPure, Category="Development|Tuning") bool IsEnabled(EDevelopmentTuningOption Option) const;
    UFUNCTION(BlueprintPure, Category="Development|Tuning") bool CanEdit(const APlayerController* Player) const;
    UFUNCTION(BlueprintCallable, Category="Development|Tuning") bool SetEnabled(EDevelopmentTuningOption Option, bool bEnabled, APlayerController* Player);
    UFUNCTION(BlueprintCallable, Category="Development|Tuning") bool DisableAll(APlayerController* Player);
    FSimpleMulticastDelegate OnChanged;

private:
    void PublishChange();
    UPROPERTY(Transient) TSet<EDevelopmentTuningOption> EnabledOptions;
    UPROPERTY(Transient) bool bReserveAmmoOverride = false;
};
