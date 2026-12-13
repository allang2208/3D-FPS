#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SceneTestPortal.generated.h"

class UTextRenderComponent;
class UStaticMeshComponent;
class UPointLightComponent;
class SWidget;
class APlayerController;
class UGameViewportClient;
struct FStreamableHandle;

    /** Travel actor for the hills hub door and authored dungeon return doors. */
UCLASS()
class FPSGAME_API ASceneTestPortal : public AActor
{
    GENERATED_BODY()
public:
    ASceneTestPortal();
    void Configure(const FString& Map, const FString& Label, const FString& Options = FString(), FColor Color = FColor::Cyan);
    UFUNCTION(BlueprintCallable, Category = "Portal")
    void SetUsePurpleVortexVisual(bool bEnable);
    bool IsUsingPurpleVortexVisual() const { return bUsePurpleVortexVisual; }
    void SetPortalLocked(bool bLocked);
    bool IsPortalLocked() const { return bPortalLocked || ActorHasTag(TEXT("DungeonReward.Locked")); }
    void SetMineCavernFinalReturn(bool bInFinalReturn);
    const FString& DestinationMap() const {return Destination;}
    const FString& TravelOptions() const {return DestinationOptions;}
    const FString& GetDestinationLabel() const {return DestinationLabel;}
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Out) const override;
    UFUNCTION() void OnRep_Destination();
    UFUNCTION() void OnRep_PurpleVortexVisual();
    UFUNCTION() void OnRep_PortalLocked();
    bool IsWithinInteractionRange(const APawn* Pawn) const;
    void TryInteract(APlayerController* PC);
    /** Release this player's local modal before an externally initiated team travel. */
    static void CloseLocalReturnConfirmations(APlayerController* Player);
    /** 0 = wait for pawn, 1 = installed or already present, 2 = skip this map. */
    static int32 InstallHillsLink(UWorld* World);
protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
private:
    void UsePortal();
    void UsePortalForController(APlayerController* PC);
    void BeginTravel(bool bConfirmUnclaimedReward = false);
    void ShowReturnConfirmation(APlayerController* Player);
    void ConfirmReturn();
    void CloseReturnConfirmation(bool bRestoreInput = true);
    UFUNCTION() void OnConfirmationPawnChanged(APawn* OldPawn, APawn* NewPawn);
    void CancelLoading();
    void FinishLoading();
    void OpenDestination();
    void ApplyPurpleVortexVisual();
    UPROPERTY() TObjectPtr<UTextRenderComponent> Sign;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> VortexCoreMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> VortexMistMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> VortexMotesMesh;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> VortexLight;
    UPROPERTY(ReplicatedUsing=OnRep_Destination) FString Destination;
    UPROPERTY(Replicated) FString DestinationOptions;
    UPROPERTY(ReplicatedUsing=OnRep_Destination) FString DestinationLabel;
    UPROPERTY(ReplicatedUsing=OnRep_PurpleVortexVisual) bool bUsePurpleVortexVisual = false;
    UPROPERTY(ReplicatedUsing=OnRep_PortalLocked) bool bPortalLocked = false;
    UPROPERTY(Replicated) bool bMineCavernFinalReturn = false;
    uint64 LastInteractFrame = 0;
    TSharedPtr<FStreamableHandle> PreloadHandle;
    FTimerHandle DungeonTravelTimer;
    bool bTravelling = false;
    TSharedPtr<SWidget> ReturnConfirmation;
    TWeakObjectPtr<APlayerController> ConfirmationPlayer;
    TWeakObjectPtr<APawn> ConfirmationPawn;
    TWeakObjectPtr<UGameViewportClient> ConfirmationViewport;
    FDelegateHandle TravelFailureHandle;
};
