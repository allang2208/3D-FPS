#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "FPSPlayerBodyTypes.h"
#include "FPSGunPresentationTypes.h"
#include "FPSPlayerBodyGrip.h"
#include "FPSBodyMotionBinding.h"
#include "FPSBodyReactionState.h"
#include "FPSPlayerDeathMotion.h"
#include "FPSPlayerReactionCamera.h"
#include "FPSPlayerBodyComponent.generated.h"

struct FFPSWeatherWeaponMesh
{
    class UMeshComponent* Mesh=nullptr;
    uint8 Hand=0;
    FString Instance;
};

/** World-space body and equipment, separate from the camera's existing viewmodels. */
UCLASS(ClassGroup=(Player), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UFPSPlayerBodyComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UFPSPlayerBodyComponent();
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void TickComponent(float Delta, ELevelTick Type, FActorComponentTickFunction* Tick) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Out) const override;

    UFUNCTION(BlueprintPure, Category="Player Body") FFPSBodyState GetBodyState() const { return DisplayState; }
    const FFPSBodyState& CurrentBodyState() const { return DisplayState; }
    const FString& DisplayedWeaponInstance() const { return DisplayState.WeaponInstance; }
    bool HasBowForPresentation() const { return DisplayState.Family == TEXT("Bow"); }
    /** Future authoritative combat adapters publish here; this is deliberately not a client RPC. */
    UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category="Player Body")
    void SetAuthoritativeState(const FFPSBodyState& State);
    void SetAuthoritativeEquipment(const TArray<FFPSBodyWeapon>& Weapons, const TArray<FFPSBodyOutfitSlot>& Outfit);
    UFUNCTION(BlueprintCallable, Category="Player Body") void RefreshEquipment();
    /** An inventory snapshot changed. Rebuild only if its worn pieces actually changed. */
    void NotifyEquipmentProfileChanged() { bEquipmentDirty=true; }
    /** 联机：拥有端把离散动作过渡（换弹/施法/挥砍/格挡等）上报到服务端，
     *  服务端并入远端 pawn 的权威身体态。仅在服务端调用。 */
    void ServerRecordAction(EFPSBodyAction Action, FName Variant, float Duration);
    void RecordAcceptedHit(AActor* Attacker,float Damage,float MaxHealth);
    void RecordKnockback(const FVector& Direction,float Distance,float Duration);
    UFUNCTION(BlueprintPure, Category="Player Body") class USkeletalMeshComponent* GetBodyMesh() const;
    /** Owner-only display of the shared world body and its exact pose. */
    class USkeletalMeshComponent* GetFirstPersonLowerBodyMesh() const { return FirstPersonLowerBody.Get(); }
    /** Stable anatomical eye offset; evaluated once with the camera, reused by melee aiming. */
    void ApplyOwnerCameraOffset(FVector& Eye);
    FVector GetGameplayCameraOffset(const FVector& Eye) const;
    float GetOwnerCameraForward() const { return OwnerCameraForward; }
    /** Applies `fps.body.WorldBody` to the body, world weapon, attachment and outfit
     *  components. Safe to call every visibility refresh; only changed flags are set. */
    void ApplyWorldBodyVisibility();
    /** 把 `fps.body.WorldBodyShadow` 施加到身体网格与世界装备网格上。
     *  第一人称下这些网格看不见（OwnerNoSee + bCastHiddenShadow），
     *  却仍在为阴影贴图渲染一遍深度。 */
    void ApplyWorldBodyShadow();
    /** Isolate the owner's warhammer hands from the hidden body's VSM shadow. */
    bool UsesWarhammerFirstPersonPass() const;
    /** Local F6 view only; keeps the first-person camera as the gameplay aim anchor. */
    bool IsThirdPersonViewEnabled() const;
    /** Temporarily keep local 3P body LOD0, hair grooms and robe cloth pose live while actively viewing an optical mirror (0 ms cost elsewhere). */
    void SetMirrorReflectionActive(bool bActive);
    void SetRoomMirrorSource(UActorComponent* Source, bool bActive);
    bool IsMirrorReflectionActive() const { return bMirrorReflectionActive; }
    bool ShouldShowHelmetVisor() const;
    /** Currently equipped head-armor definition id (local on owner, replicated on remote pawns). */
    FName GetHeadEquipmentDefinition() const { return HeadEquipmentDefinition; }
    bool IsFixedThirdPersonViewEnabled() const;
    /** Resolve an existing world copy of one native weapon attachment. */
    bool ResolveWorldWeaponPart(const class USkeletalMeshComponent* Source,const class UStaticMeshComponent* SourcePart,
        class USkeletalMeshComponent*& WorldHost,class UStaticMeshComponent*& WorldPart) const;
    /** Transfer a native muzzle/port frame through its visible weapon or attachment. */
    bool ResolveWorldWeaponFrame(const class USkeletalMeshComponent* Source,const class USceneComponent* SourceAnchor,
        const FTransform& SourceFrame,FTransform& WorldFrame) const;
    void ApplyCameraView(struct FMinimalViewInfo& View);
    void RestoreCloseCameraClearance();
    void UpdateCloseCameraClearance(float Delta);
    void ConstrainCloseCameraPoint(FVector& WorldPoint) const;
    void ApplyReactionCamera(float Delta,struct FMinimalViewInfo& View);
    void ApplyInteractionView(FVector& Eye, FRotator& View) const;
    void RefreshViewMode();
    /** Minigame views own a temporary, empty-handed world-body idle. */
    void BeginWorkstationIdle(AActor* View);
    void EndWorkstationIdle(AActor* View);
    bool IsWorkstationIdle() const;
    void PresentSuper90Shot(const FString& Instance,float FiredAt,bool bAiming,bool bSuppressed,float PumpRate);
    void ReportGunShot(uint8 Hand, class USoundBase* Sound,float Volume,float Pitch,bool bAiming,const FVector* RedRidgeEnd=nullptr);
    void ReportGunMechanical(uint8 Hand,class USoundBase* Sound,float Volume,float StartTime=0.f);
    void ReportGunMechanicalStop(uint8 Hand);
    void ReportM24BoltEject();
    void ReportGunCartridge(uint8 Hand,class UStaticMesh* Mesh,const FTransform& Frame,const FVector& Velocity,float Age);
    class UFPSWeaponFXComponent* GetRemoteGunFX() const {return RemoteGunFX;}
    /** Sample visible replicated equipment, including independently posed offhand weapons. */
    void GetFlameArmorAttachments(struct FFlameArmorAttachmentBuffer& Out) const;
    /** Existing equipped sources/copies only, with their actual hand and item identity. */
    void GetWeatherWeaponMeshes(TArray<FFPSWeatherWeaponMesh>& Out,bool bWorldOnly=false) const;
    /** Per-rig consume gate, including both lowering and recovery transitions. */
    bool ConsumableStowsTacticalEffects(uint8 Rig) const;
    bool ResolveLaserSample(uint8 Rig,uint8 Part,uint32 Schema,FFPSBodyLaserSample& Out) const;
    // The accepted first-person consumable executor supplies visual release events.
    bool PresentConsumableDiscard(class UStaticMeshComponent* Source,const FVector& Velocity,float Lifetime);
    /** Only catalog IDs are accepted. Persists the owning player's choice. */
    UFUNCTION(BlueprintCallable, Category="Player Body") bool SetHeadAndHair(FName HeadId,FName HairId);
    /** Persist modular face customization (morphs, eyebrows, beard/lashes, hair/eye/skin colors) and refresh appearance. */
    UFUNCTION(BlueprintCallable, Category="Player Body") bool SetFaceCustomization(FName HeadId,FName HairId,const FFPSFaceCustomization& Face);
    UFUNCTION(BlueprintPure, Category="Player Body") FFPSFaceCustomization GetFaceCustomization() const { return AppliedAppearance.Face; }
    /** Switch the complete authored body through the existing appearance save transaction. */
    UFUNCTION(BlueprintCallable, Category="Player Body") bool SetBodyType(FName BodyId);
    UFUNCTION(BlueprintPure, Category="Player Body") FName GetBodyType() const;
    bool CanUseBodyType(FName BodyId) const;
    bool IsAppearanceLoading() const { return bInitialAppearancePending||AppearanceLoad.IsValid(); }
    bool IsWorldBodyPresentationHidden() const;
    bool SampleFurnitureEye(FName Clip,float Seconds,FVector& Eye) const;

private:
    friend class ULeapStrikeAuditCommandlet;
    friend class UWeaponEquipCameraAuditCommandlet;
    friend class AWeaponEquipWireController;
    struct FFurnitureEyeTrack { float Duration=0.f; TArray<FVector> Eyes; };
    TMap<FName,FFurnitureEyeTrack> FurnitureEyeTracks;
    void InitializeFurnitureCamera();
    friend class UBowSkillTrainingAuditCommandlet;
    friend class AShotgunWireAuditController;
    friend class AShotgunWireAuditGameMode;
    friend class UShotgunAttachmentAuditCommandlet;
    friend class USkillNetworkAuditCommandlet;
    friend class UKukriNetworkAuditCommandlet;
    friend class UWarhammerNetworkAuditCommandlet;
    UPROPERTY(ReplicatedUsing=OnRep_BodyState) FFPSBodyState ReplicatedState;
    UPROPERTY(ReplicatedUsing=OnRep_WorkstationIdle) bool bWorkstationIdle=false;
    TWeakObjectPtr<AActor> WorkstationView;
    UFUNCTION(Server,Reliable) void ServerSetWorkstationIdle(bool bIdle);
    UFUNCTION() void OnRep_WorkstationIdle();
    UPROPERTY(ReplicatedUsing=OnRep_Equipment) TArray<FFPSBodyWeapon> ReplicatedWeapons;
    UPROPERTY(ReplicatedUsing=OnRep_Outfit) TArray<FFPSBodyOutfitSlot> ReplicatedOutfit;
    UFUNCTION() void OnRep_BodyState();
    UFUNCTION() void OnRep_Equipment();
    UFUNCTION() void OnRep_Outfit();
    TWeakObjectPtr<class AFPSGAMECharacter> Character;
    UPROPERTY(Transient) TObjectPtr<class UFPSPlayerBodyAnimInstance> BodyAnimation;
    UPROPERTY(Transient) TArray<TObjectPtr<class USkeletalMeshComponent>> WorldWeapons;
    UPROPERTY(Transient) TArray<TObjectPtr<class USkeletalMeshComponent>> WorldReloadProps;
    UPROPERTY(Transient) TArray<TObjectPtr<class UStaticMesh>> WorldPistolMagazineAssets;
    UPROPERTY(Transient) TArray<TObjectPtr<class UStaticMesh>> WorldRevolverAssets;
    TArray<TWeakObjectPtr<class AActor>> DroppedRevolverCases;
    void PrepareRevolverReload(FFPSBodyMotionBinding& Binding);
    void UpdateRevolverReload(FFPSBodyMotionBinding& Binding,TArray<FTransform>& Pose,bool bVisible,float Delta);
    void DropRevolverCase(class UStaticMesh* Geometry,const FTransform& Frame,const FVector& Direction);
    TArray<TWeakObjectPtr<class AActor>> DroppedPistolMagazines;
    void PreparePistolMagazine(FFPSBodyMotionBinding& Binding);
    void UpdatePistolMagazine(FFPSBodyMotionBinding& Binding,TArray<FTransform>& Pose,bool bVisible);
    void DropPistolMagazine(FFPSBodyMotionBinding& Binding,const FTransform& MagazineFrame,const FVector& ExitDirection);
    UPROPERTY(Transient) TArray<TObjectPtr<class UTacticalDeviceComponent>> WorldTacticalDevices;
    UPROPERTY(Transient) TObjectPtr<class UFPSWeaponFXComponent> RemoteGunFX;
    UPROPERTY(Transient) FFPSRemoteGunHand RemoteGunHands[2];
    TSharedPtr<struct FStreamableHandle> RemoteGunLoads[2];
    TArray<FFPSGunEvent> PendingGunEvents;
    TArray<FFPSGunEvent> PendingAuthorityGunEvents;
    void RelayGunEvent(const FFPSGunEvent& Event);
    void FlushAuthorityGunEvents();
    uint32 SentGunSequence=0;
    uint32 ReceivedGunSequence[2]={0,0};
    uint32 ReceivedGunMechanicalSequence[2]={0,0};
    void DescribeGun(FFPSBodyWeapon& Weapon) const;
    bool CurrentGun(uint8 Hand,FFPSBodyWeapon& Weapon) const;
    void SendGunEvent(FFPSGunEvent Event);
    bool AcceptGunEvent(FFPSGunEvent& Event);
    UFUNCTION(Server,Unreliable) void ServerGunShot(const FFPSGunEvent& Event);
    UFUNCTION(NetMulticast,Unreliable) void MulticastGunShot(const FFPSGunEvent& Event);
    UFUNCTION(Server,Reliable) void ServerGunMechanical(const FFPSGunEvent& Event);
    UFUNCTION(NetMulticast,Reliable) void MulticastGunMechanical(const FFPSGunEvent& Event);
    void QueueGunEvent(const FFPSGunEvent& Event);
    void PresentGunEvents();
    bool PresentGunEvent(const FFPSGunEvent& Event,float Age);
    void BuildGunPresentation(const FFPSBodyWeapon& Weapon,class UFPSBodyWeaponMeshComponent* Mesh);
    void ClearGunPresentation();
    void StopRemoteGunMechanical(uint8 Hand);
    UPROPERTY(Transient) TArray<TObjectPtr<class UStaticMeshComponent>> WorldParts;
    // Includes the weapon and every copied part; array indices can change when an asset is absent.
    TMap<TWeakObjectPtr<class UPrimitiveComponent>, uint8> WorldEquipmentHands;
    FString WorldWeatherInstances[2];
    UPROPERTY(Transient) TArray<TObjectPtr<class USkeletalMeshComponent>> OutfitMeshes;
    // 刚性装备件（背包等静态网格按骨骼 socket 挂载），随 OutfitMeshes 同批重建/显隐。
    UPROPERTY(Transient) TArray<TObjectPtr<class UStaticMeshComponent>> OutfitStaticMeshes;
    UPROPERTY(Transient) TMap<TObjectPtr<class UMeshComponent>, FFPSBodyOriginalMaterials> OriginalMaterials;
    TSharedPtr<class FJsonObject> Configuration;
    TSharedPtr<class FJsonObject> BaseBodyConfiguration;
    TMap<FName,TSharedPtr<class FJsonObject>> BodyConfigurations;
    void InitializeBodyConfigurations();
    TSharedPtr<class FJsonObject> ConfigurationForHead(FName HeadId) const;
    FFPSBodyState DisplayState;
    TArray<FFPSBodyWeapon> LocalWeapons;
    TArray<FFPSBodyOutfitSlot> LocalOutfit;
    FString EquipmentKey;
    TWeakObjectPtr<class UColdSteelStatusModel> EquipmentProfile;
    FDelegateHandle ProfileChanged;
    float RefreshCountdown = 0.f;
    float RemoteEquipCountdown = 0.f;
    float VisibilityCountdown = 0.f;
    FVector PreviousSprintBodyLocation=FVector::ZeroVector;
    bool bHasSprintBodyLocation=false;
    float WorldWeaponsHiddenUntil = 0.f;
    float OffhandWeaponHiddenUntil = 0.f;
    bool bExternalAuthorityState = false;
    bool bEquipmentDirty = true;
    bool bOutfitDirty = true;
    EFPSBodyAction PreviousAction = EFPSBodyAction::None;
    float UnclockedActionStartedAt = 0.f;
    float ServerClock() const;
    void InitializeBody(bool bRefreshAppearance=true);
    FFPSBodyState SampleLocalState() const;
    void SampleKukriState(const class UKukriWeaponComponent& Kukri,FFPSBodyState& State,float Now) const;
    void BuildKukriGrip(const FFPSBodyWeapon& Definition,class UStaticMeshComponent& Blade);
    /** 服务端：为非本机控制的远端 pawn 组装权威身体态——服务端可信事实
     *  （CMC 意图位/装备/瞄准俯仰）+ 客户端汇报的离散动作。 */
    FFPSBodyState SampleRemoteAuthorityState() const;
    /** Other players' Azure Dragon claws on this machine, from the replicated presentation. */
    void PresentRemoteAzureDragon();
    void PresentBeiweiTrail();
    void PresentSwordSweepRift();
    UPROPERTY(Transient) TObjectPtr<class UBeiweiSwordTrailComponent> WorldSweepTrail;
    TWeakObjectPtr<class UStaticMeshComponent> PreviousSweepBlade;
    FTransform PreviousSweepPose=FTransform::Identity;
    FName PreviousSweepVariant;
    float PreviousSweepProgress=0.f;
    double PreviousSweepTime=-1.;
    uint8 LastRemoteShieldFxMode=0;
    bool bRemoteShieldChargePrepSent=false;
    int32 RemoteShieldChargeWakeSlot=INDEX_NONE;
    void PresentRidgeGather();
    void PresentOathRune();
    UPROPERTY(Transient) TObjectPtr<class UOathJudgmentVisualComponent> WorldOathVisual;
    UPROPERTY(Transient) TObjectPtr<class UHighlandRidgeGatherComponent> WorldRidgeGather;
    UPROPERTY(Transient) TObjectPtr<class UBeiweiSwordTrailComponent> BeiweiWorldTrail;
    FString BeiweiWorldInstance;
    EFPSBodyAction ReportedAction = EFPSBodyAction::None;
    FName ReportedActionVariant;
    float ReportedActionStartedAt = -100.f;
    float ReportedActionDuration = 0.f;
    void CaptureEquipment();
    FFPSBodyWeapon CaptureWeapon(class USkeletalMeshComponent* Mesh, class UAnimSequence* Idle, FName Grip) const;
    void RebuildWeapons(const TArray<FFPSBodyWeapon>& Weapons);
    void BuildShovelGrip(const FFPSBodyWeapon& Definition,class UStaticMeshComponent& Part);
    void UpdateWorldWeaponPresentation();
    bool ShouldWorldBodyCastShadow() const;
    bool IsWorldWeaponStowed(class UPrimitiveComponent* Mesh) const;
    void ApplyOutfit(const TArray<FFPSBodyOutfitSlot>& Outfit);
    void UpdateOwnerVisibility();
    void UpdateWorldOwnerVisibility(bool bHideFromOwner);

    // State edges (including None/cancel) are reliable. Continuous cosmetic samples
    // use 25 Hz during actions and 12.5 Hz at rest; one sequence orders both RPC streams.
    UFUNCTION(Server, Reliable) void ServerBodyTransition(const FFPSBodyState& State, uint32 Sequence);
    UFUNCTION(Server, Unreliable) void ServerBodySnapshot(const FFPSBodyState& State, uint32 Sequence);
    void SendBodyPresentation(float Delta);
    void CaptureLaserPresentation();
    void CaptureGunAimPresentation();
    void SanitizeGunAimPresentation(FFPSBodyState& State) const;
    void SanitizeLaserPresentation(FFPSBodyState& State) const;
    void AcceptBodyPresentation(const FFPSBodyState& State, uint32 Sequence);
    static void AdvanceBodyPresentation(FFPSBodyState& State, float Now);
    void PresentRecentGunShots(float Now);
    float ReceivedShotAt[3]={-100.f,-100.f,-100.f};
    float PresentedShotAt[3]={-100.f,-100.f,-100.f};
    FString ShotWeaponInstance,ShotOffhandInstance;
    bool bHaveShotPresentation=false;
    FFPSBodyState PreviousLocalPresentation;
    FFPSBodyState ReportedPresentation;
    bool bHasLocalPresentation = false;
    bool bHasReportedPresentation = false;
    uint32 SentPresentationSequence = 0;
    uint32 ReceivedPresentationSequence = 0;
    float PresentationSendCountdown = 0.f;
    float LastPresentationReceivedAt = -100.f;
    UPROPERTY(ReplicatedUsing=OnRep_Appearance) FFPSBodyAppearance ReplicatedAppearance;
    UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> HeadMesh;
    UPROPERTY(Transient) TArray<TObjectPtr<class UGroomComponent>> HeadGrooms;
    UPROPERTY(Transient) TObjectPtr<class ULODSyncComponent> AppearanceLODSync;
    TSharedPtr<struct FStreamableHandle> AppearanceLoad;
    FFPSBodyAppearance AppliedAppearance;
    uint32 AppearanceRequest = 0;
    // The complete fallback stays visible while the real assembly is prepared.
    UPROPERTY() TObjectPtr<class USkeletalMesh> InitialAppearanceFallbackAsset;
    UPROPERTY(Transient) TObjectPtr<class UFPSBodyWeaponMeshComponent> InitialAppearanceFallback;
    TWeakObjectPtr<class USkeletalMesh> FallbackPoseSource;
    TArray<int32> FallbackBoneMap;
    TArray<FQuat> FallbackBindCorrections;
    TArray<FTransform> FallbackPose;
    bool bInitialAppearancePending = false;
    bool bInitialHeadPoseReady = false;
    bool bInitialOutfitReady = false;
    bool bHeadEquipmentReady = false;
    bool bAppearanceLoadFailed = false;
    FDelegateHandle InitialHeadPoseHandle;
    void InitializeAppearanceFallback();
    void UpdateAppearanceFallbackVisibility();
    void UpdateAppearanceFallbackPose();
    void OnInitialHeadPoseReady();
    void FinishInitialAppearance();
    UFUNCTION() void OnRep_Appearance();
    FFPSBodyAppearance ResolveAppearance(FFPSBodyAppearance Appearance) const;
    void RefreshAppearance(class UColdSteelStatusModel* Profile);
    void ApplyAppearance(FFPSBodyAppearance Appearance);
    void UpdateAppearanceVisibility();
    UPROPERTY(Transient) TObjectPtr<class UMeshComponent> HeadEquipment;
    UPROPERTY(Transient) TObjectPtr<class UFPSHelmetVisorWidget> HelmetVisor;
    TSharedPtr<struct FStreamableHandle> HeadEquipmentLoad;
    FName HeadEquipmentDefinition;
    FString HeadEquipmentKey;
    uint32 HeadEquipmentRequest=0;
    bool bHeadEquipmentCoversHair=false;
    bool bHeadEquipmentHidesHead=false;
    void UpdateHeadEquipment(FName Definition);
    void ClearHeadEquipment();
    FTransform HandRigOffsets[2] = {FTransform::Identity,FTransform::Identity};
    void CaptureBow(const class UBowWeaponComponent& Bow,FFPSBodyWeapon& Weapon) const;
    void CaptureBowMotion(const FFPSBodyWeapon& Weapon,FFPSBodyMotionSample& Sample,FFPSBodyMotionRig& Rig);
    void SampleBowState(const class UBowWeaponComponent& Bow,FFPSBodyState& State) const;
    void BuildBow(const FFPSBodyWeapon& Definition,class USkeletalMeshComponent* Rig);
    void UpdateBow();
    void UpdateNativeBowContacts();
    void ClearBow();
    void UpdateBowVisibility(bool HideOwner);
    void UpdateBowMagic();
    UPROPERTY(Transient) TObjectPtr<class UBowHeldMagicVisual> WorldBowMagic;
    UPROPERTY(Transient) TObjectPtr<class USkeletalMeshComponent> BowRig;
    UPROPERTY(Transient) TArray<TObjectPtr<class UBowPartComponent>> WorldBowParts;
    UPROPERTY(Transient) TMap<FName,TObjectPtr<class UAnimSequence>> BowClips;
    FFPSBodyGripRig BowGripRigs[2];
    FFPSBodyBowSettings BowSettings;
    FName SampledBowClip;
    float SampledBowTime = -1.f;
    FTransform BowRiserMount = FTransform::Identity;
    FString BowItemInstance;
    FVector NativeBowHeldNock=FVector::ZeroVector,NativeBowHeldSourceNock=FVector::ZeroVector;
    bool bHasNativeBowHeldNock=false;
    TArray<FFPSBodyMotionBinding> MotionBindings;
    TMap<TWeakObjectPtr<class UPrimitiveComponent>,int32> MotionEquipmentIndices;
    TArray<FFPSBodyMotionMap> MotionMaps;
    TWeakObjectPtr<class USkeletalMesh> MotionBodyAsset;
    TWeakObjectPtr<class USkeletalMesh> MotionFingerAsset;
    int32 MotionFingerBones[2][15];
    TArray<TPair<int32,int32>> MotionHalfBones[2];
    FFPSBodyGripRig* MotionMap(class USkeletalMeshComponent* Source,FName Hand,int32 Side);
    void CaptureMotion(FFPSBodyState& State);
    bool HasMatchingMotionRig(int32 Index) const;
    void ApplyMotion(float Delta);
    void UpdateFloatingBook(const FFPSBodyMotionSample& Sample,float Alpha);
    void ClearFloatingBook();
    UPROPERTY(Transient) TObjectPtr<class UFPSBodyWeaponMeshComponent> WorldFloatingBook;
    UPROPERTY(Transient) TObjectPtr<class UDynamicMeshComponent> WorldBookGold;
    UPROPERTY(Transient) TObjectPtr<class UMaterialInstanceDynamic> WorldBookGoldMaterial;
    TSharedPtr<struct FStreamableHandle> FloatingBookGoldLoad;
    TSharedPtr<struct FStreamableHandle> FloatingBookLoad;
    FTransform SmoothedBookFrame=FTransform::Identity;
    TArray<FTransform> SmoothedBookPose;
    void CaptureMotionHand(class USkeletalMeshComponent* Source,FName Hand,int32 Side,bool Wrist,FFPSBodyMotionSample& Sample,const TArray<FTransform>* PoseOverride=nullptr);
    void UpdateConsumable(const FFPSBodyMotionSample& Sample);
    void CreateConsumable(FName Definition);
    void ReleaseConsumable(int32 Part,const FVector& Velocity,float Lifetime);
    void ClearMotion();
    void OnBodyPoseFinalized();
    void UpdateSwordGripMount();
    void UpdateKukriPresentation();
    void UpdateObserverKukriRifts();
    TSharedPtr<struct FFPSBodyKukriRifts> ObserverKukriRifts;
    // Keep the observer trail ready for the whole equipped lifetime, including
    // after traversal clears its transient ribbon history.
    UPROPERTY(Transient) TObjectPtr<class UMaterialInterface> WorldKukriRiftMaterial;
    FDelegateHandle BodyPoseFinalizedHandle;
    uint8 QueuedWorldDiscards=0;
    bool bPendingBottleDrop=false,bQueuedBottleDrop=false;
    FFPSBodyMotionSample SmoothedContacts;
    FName SmoothedPistolHandChannels[2];
    FTransform BaseSupportGrip=FTransform::Identity;
    FTransform BaseRightSupportGrip=FTransform::Identity;
    bool bHasBaseRightSupport=false;
    bool bMotionSampleValid=false;
    FName WorldConsumable;
    uint16 WorldConsumableSerial=0;
    uint8 WorldDiscardFlags=0,PendingDiscardFlags=0;
    uint16 LocalConsumableSerial=0;
    float PendingDiscardUntil=-1.f;
    UPROPERTY(Transient) TArray<TObjectPtr<class UStaticMeshComponent>> ConsumableParts;
    UPROPERTY(Transient) TObjectPtr<class UMaterialInstanceDynamic> ConsumableLiquid;
    UPROPERTY(Transient) TObjectPtr<class UPointLightComponent> WorldStaffLight;
    UPROPERTY(Transient) TArray<TObjectPtr<class UMaterialInstanceDynamic>> WorldStaffMaterials;
    TSharedPtr<struct FStreamableHandle> ConsumableLoad;
    uint32 ConsumableRequest=0;
    float LastWorldLight=-1.f,LastLiquidLevel=-10000.f;
    void UpdateReactions();
    UPROPERTY(Replicated) FFPSBodyReactionState Reactions;
    FFPSPlayerReactionCamera ReactionCamera;
    TWeakObjectPtr<class UCombatStatusFormula> ReactionStatus;
    TWeakObjectPtr<class UPlayerGuardBreakComponent> ReactionGuard;
    float ReactionComponentRefresh=0.f;

    UPROPERTY(Transient) TObjectPtr<class USkeletalMeshComponent> FirstPersonLowerBody;
    bool bLowerBodyRequested=false;
    bool bRideEyeOccluded=false;
    bool bMirrorReflectionActive=false;
    TArray<TWeakObjectPtr<UActorComponent>> ActiveRoomMirrors;
    FVector CloseCameraClearanceOffset=FVector::ZeroVector;
    FVector AppliedCloseCameraOffset=FVector::ZeroVector;
    void InitializeFirstPersonLowerBody();
    void UpdateFirstPersonLowerBodyVisibility();
    bool ShouldShowFirstPersonLowerBody() const;
    FVector OwnerCameraOffset=FVector::ZeroVector;
    FVector CalculateAnatomicalCameraOffset(const FVector& Eye) const;
    float OwnerCameraForward=56.f;
    float OwnerCameraCrouchForward=62.f;
    float OwnerCameraLookDownForward=12.f;
    float OwnerCameraLookDownDrop=0.f;
    float OwnerCameraTorsoClearance=40.f;

    void InitializeDeathPresentation();
    bool ApplyDeathCameraView(struct FMinimalViewInfo& View);
    void ReleaseDeathCamera();
    bool IsDeathViewActive() const { return DisplayState.Action==EFPSBodyAction::Dead; }
    TArray<FPSPlayerDeathMotion::FCameraKey> DeathCameraTracks[2];
    bool bDeathCameraStarted=false;
    FVector DeathInitialLocation=FVector::ZeroVector,DeathLastCameraLocation=FVector::ZeroVector;
    FRotator DeathInitialRotation=FRotator::ZeroRotator;
    float DeathInitialFOV=90.f;
    FTransform DeathMeshFrame=FTransform::Identity;
    TWeakObjectPtr<class APlayerCameraManager> DeathCameraManager;

    // Session-only observation pose. The gameplay eye and control rotation
    // continue driving inputs, aiming and all first-person action clocks.
    bool bFixedThirdPersonCameraCaptured=false;
    FVector FixedThirdPersonLocation=FVector::ZeroVector;
    FRotator FixedThirdPersonRotation=FRotator::ZeroRotator;
    float FixedThirdPersonFOV=90.f;

    // Only the newest legacy outfit request may replace the visible assembly.
    TSharedPtr<struct FStreamableHandle> OutfitLoad;
    FString OutfitLoadKey;
    uint64 OutfitLoadGeneration=0;
    void ClearOutfitPresentation();

};

/** `fps.body.WorldBody` state, read at each use site rather than mirrored into a
 *  member, because a console variable set from the command line lands after the world
 *  has been initialised. Declared here so the camera path can honour the switch. */
FPSGAME_API bool FPSPlayerBodyWorldBodyHidden();
FPSGAME_API bool FPSPlayerBodyWorldBodySuppressed();
/** `fps.body.WorldBodyShadow` 状态：1 = 身体与世界装备照常投影（默认），
 *  0 = 关闭它们的阴影投射。用于分离「阴影深度 pass」在整帧里的占比。 */
FPSGAME_API bool FPSPlayerBodyWorldBodyShadowEnabled();
