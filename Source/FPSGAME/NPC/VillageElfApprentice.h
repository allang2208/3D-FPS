#pragma once

#include "GameFramework/Actor.h"
#include "ElfRescueFade.h"
#include "ResidentConversation.h"
#include "VillageElfApprentice.generated.h"

class USkeletalMeshComponent;

/**
 * Elf Apprentice NPC (SK_ElfApprentice + A_ElfApprentice_Idle).
 * Dual-mode:
 *  - Captive inside the hilltop Witch's Hut arcane cage alongside his Archmage mentor.
 *  - Permanent 1F Counter clerk inside the repaired Magic Supplies Shop (supporting across-counter conversation).
 */
UCLASS()
class FPSGAME_API AVillageElfApprentice : public AActor
{
    GENERATED_BODY()

public:
    AVillageElfApprentice();
    static FTransform GetStandingTransform(const AActor& MagicShopSite);
    void SetCaptiveMode(bool bInCaptive);
    bool IsCaptive() const { return bCaptive; }
    bool IsFadingOut() const { return bRescueFadingOut; }
    void BeginRescueFadeOut(float DurationSec = 1.85f);
    bool CanServe(const APawn* Pawn) const;
    bool GetCounterTalkPoint(const APawn& Guest, FVector& Point) const;
    void SetLocalConversation(APlayerController* Player);
    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
    virtual void BeginPlay() override;

private:
    UPROPERTY(VisibleAnywhere) TObjectPtr<USkeletalMeshComponent> Body;
    UPROPERTY(ReplicatedUsing=OnRep_Captive) bool bCaptive = false;
    UPROPERTY(ReplicatedUsing=OnRep_RescueFadingOut) bool bRescueFadingOut = false;
    FResidentConversationFacing Facing;
    FElfRescueFadeController RescueFade;

    UFUNCTION() void OnRep_Captive();
    UFUNCTION() void OnRep_RescueFadingOut();
    void ApplyAppearance();
    void ReleaseAppearance();
};
