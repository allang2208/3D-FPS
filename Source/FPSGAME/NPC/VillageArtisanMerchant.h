#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "ResidentConversation.h"
#include "VillageArtisanMerchant.generated.h"

class USkeletalMeshComponent;
class UColdSteelStatusModel;
class UVillageArtisanVitalsComponent;
class UArtisanDefenseComponent;
class UAnimSequence;
class UBoxComponent;
struct FColdSteelItem;

USTRUCT()
struct FVillageArtisanOffer
{
    GENERATED_BODY()
    UPROPERTY() FName Definition;
    UPROPERTY() FGuid Lot;
    UPROPERTY() int32 QualityPercent = 0;
};

UCLASS(Abstract)
class FPSGAME_API AVillageArtisanMerchant : public ACharacter
{
    GENERATED_BODY()
public:
    AVillageArtisanMerchant();
    static constexpr float CapsuleHalfHeight = 91.f;
    void OnDownedStateChanged(bool bDowned);
    virtual float TakeDamage(float Amount, const FDamageEvent& Event, AController* InstigatorController, AActor* Causer) override;
    void SetLocalConversation(APlayerController* Player);
    bool CanTradeWith(const APawn* Pawn) const;
    bool IsDefending() const;
    const TCHAR* MerchantName() const
    {
        if (bCarpenter && (bAmbushQuestLawrence || ActorHasTag(TEXT("VillageRebuildQuest.AmbushLawrence")))) return TEXT("工坊工匠·劳伦斯");
        return bCarpenter ? TEXT("木匠·劳伦斯") : TEXT("铁匠·福克斯");
    }
    void SetAmbushQuestLawrence(bool bInAmbush) { bAmbushQuestLawrence = bInAmbush; }
    bool IsAmbushQuestLawrence() const { return bAmbushQuestLawrence; }
    void SetTutorialQuestBlacksmith(bool bInTutorial) { bTutorialQuestBlacksmith = bInTutorial; }
    bool IsTutorialQuestBlacksmith() const { return bTutorialQuestBlacksmith; }
    bool IsCarpenterMerchant() const { return bCarpenter; }
    const TCHAR* TradeMode(bool bSale) const;
    const TArray<FVillageArtisanOffer>& Stock() const { return Offers; }
    bool MakeStockItem(const UColdSteelStatusModel& Profile, const FVillageArtisanOffer& Offer, FColdSteelItem& Out) const;
    void RestockSoldLot(const FGuid& Lot);
    FSimpleMulticastDelegate OnStockChanged;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
    UPROPERTY(VisibleAnywhere) TObjectPtr<USkeletalMeshComponent> Body;
    bool bCarpenter = false;
    virtual void BeginPlay() override;
    FResidentConversationFacing ConversationFacing;
    void OnDressed();
    void OnAppearanceReleased();

private:
    UPROPERTY(VisibleAnywhere) TObjectPtr<UVillageArtisanVitalsComponent> Vitals;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UArtisanDefenseComponent> Defense;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UBoxComponent> FirstAidTarget;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> StandingIdle;
    void ResumeWorkPose();
    void PlayWoundedPose();
    UPROPERTY(ReplicatedUsing=OnRep_Offers) TArray<FVillageArtisanOffer> Offers;
    UPROPERTY(Replicated) bool bAmbushQuestLawrence = false;
    UPROPERTY(Replicated) bool bTutorialQuestBlacksmith = false;
    UFUNCTION() void OnRep_Offers();
    bool SellsDefinition(const FString& Id, const FString& Data) const;
    void Restock(FVillageArtisanOffer& Offer) const;
};
