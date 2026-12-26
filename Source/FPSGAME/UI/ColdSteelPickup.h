#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Blueprint/UserWidget.h"
#include "ColdSteelInventoryTypes.h"
#include "ColdSteelPickup.generated.h"
UCLASS()
class UColdSteelPickupPrompt : public UUserWidget
{
    GENERATED_BODY()
public:
    void SetCaption(const FString& Caption);
protected:
    virtual void NativeOnInitialized() override;
private:
    UPROPERTY() TObjectPtr<class UTextBlock> Text;
};
UCLASS()
class FPSGAME_API AColdSteelPickup : public AActor
{
    GENERATED_BODY()
public:
    AColdSteelPickup();
    FString ItemId;
    /** 准星小浮窗统一读取（不再挂世界空间名牌）：形如"拾取 铁锭 ×12"。 */
    const FString& GetPromptText()const{return PromptCaption;}
    const FString& GetDisplayName()const{return DisplayName;}
    int64 GetDisplayCount()const{return DisplayCount;}
    int32 GetDisplayEnhanceLevel()const{return DisplayEnhanceLevel;}
    const FLinearColor& GetDisplayNameColor()const{return DisplayNameColor;}
    bool IsDisplayEquipment()const{return bDisplayEquipment;}
    bool IsCollectibleActor()const{return !bWorkbenchDisplay&&!ItemId.IsEmpty()&&!IsActorBeingDestroyed()&&!IsHidden();}
    void InitializeItem(const FColdSteelItem& Item);
    /** Cosmetic workstation copy. Never a collectible or an inventory owner. */
    bool InitializeWorkbenchDisplay(const FColdSteelItem& Item);
    bool IsWorkbenchDisplayReady() const;
    // Copies the equipped gun pose and fitted parts into a world component. Only drops need centered physics bounds.
    static bool AssembleWorldGun(const FColdSteelItem& Item, UGameInstance& Context,
        class UPoseableMeshComponent& GunMesh, class UBoxComponent* DropBody=nullptr,
        FTransform* OutMuzzleInMesh=nullptr, FVector* OutVisualMuzzleInMesh=nullptr);
    void InitializeSharedItem(const FColdSteelItem& Item);
    bool IsSharedPickup() const {return !SharedItem.InstanceId.IsEmpty();}
    const FColdSteelItem& GetSharedItem() const {return SharedItem;}
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual void Tick(float DeltaSeconds) override;
    bool CanInteract(const APawn* Pawn) const;
    UPROPERTY(VisibleAnywhere) TObjectPtr<class UBoxComponent> Body;
    UPROPERTY(VisibleAnywhere) TObjectPtr<class UPoseableMeshComponent> Weapon;
private:
    bool bWorkbenchDisplay=false;
    UPROPERTY(ReplicatedUsing=OnRep_SharedItem) FColdSteelItem SharedItem;
    UFUNCTION() void OnRep_SharedItem();
    friend class UColdSteelPickupStudio;
    friend class UEnhancementDisplayAuditCommandlet;
#if WITH_DEV_AUTOMATION_TESTS
    friend class FVillageTrebuchetHotOilTest;
#endif
    bool BuildWeapon(const FColdSteelItem& Item,class UGameInstance* Context=nullptr);
    bool BuildConsumable(const FColdSteelItem& Item);
    bool BuildStaff(const FColdSteelItem& Item);
    TSharedPtr<struct FStreamableHandle> StaffLoad;
    bool BuildProductionTool(const FColdSteelItem& Item);
    bool BuildProductionMaterial(const FColdSteelItem& Item);
    void InstallProductionMaterial(class UStaticMesh* Asset,bool Wood,const FString& Definition=FString());
    void TickProductionMaterial(float Delta);
    /** Voxel blocks drop as the 20 cm cube of their palette material, so the pickup matches the build. */
    bool BuildVoxelBlock(const FColdSteelItem& Item);
    bool bVoxelBlock=false;
    bool bProductionMaterial=false;
    bool bProductionMaterialReady=false;
    float ProductionSettleSeconds=0;
    float ProductionQuietSeconds=0;
    float ProductionMassKg=1.2f;
    TSharedPtr<struct FStreamableHandle> ProductionToolLoad;
    void BuildLootGlow(const FColdSteelItem& Item);
    void FaceLootBeam(const class APlayerController* PC);
    UPROPERTY() TObjectPtr<class USceneComponent> LootFXRoot;
    UPROPERTY() TObjectPtr<class UStaticMeshComponent> LootBeam;
    UPROPERTY() TObjectPtr<class UMaterialBillboardComponent> LootCenter;
    UPROPERTY() TObjectPtr<class UStaticMeshComponent> Mesh;
    /** 2026-09-24：世界空间名牌撤下，文本改由准星统一小浮窗呈现（ColdSteelHUDWidget::UpdateInteractHint）。 */
    FString PromptCaption;
    FString DisplayName;
    int64 DisplayCount=1;
    int32 DisplayEnhanceLevel=0;
    FLinearColor DisplayNameColor=FLinearColor::White;
    bool bDisplayEquipment=false;
};
