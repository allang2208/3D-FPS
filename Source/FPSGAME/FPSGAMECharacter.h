#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "Weapons/WeaponHandling.h"
#include "Weapons/WeaponReloadStages.h"
#include "Weapons/OffhandReloadHandoff.h"
#include "Weapons/RifleHipFraming.h"
#include "Weapons/M4TacticalSprintComponent.h"
#include "Weapons/ColdSteelEnchantmentCombat.h"
#include "Monsters/MonsterHitFeedback.h"
#include "FPSGAMECharacter.generated.h"

class UCameraComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class UAnimSequence;
class USoundBase;
class UAudioComponent;
class UFPSWeaponFXComponent;
class UFPSGunplayAnimInstance;
class UWeaponGripProfile;
class UHatchetCharmComponent;
struct FGunsmithWeapon;
struct FSuper90NetAmmoState;
struct FPhysicalScopeView;

enum class EFirstPersonJumpRig : uint8 { Rifle, Pistol, Sword };

UENUM(BlueprintType)
enum class EAKMWeaponState : uint8
{
    Equipping,
    Idle,
    Reloading,
    ReloadingEmpty,
    Inspecting,
    QuickCombat
};

UCLASS()
class FPSGAME_API AFPSGAMECharacter : public ACharacter
{
    GENERATED_BODY()

    friend class UColdSteelWeaponIcons;
    friend class AColdSteelPickup;
    friend class UM4GunsmithWidget;
    friend class UFPSTraversalComponent;
    friend class UFPSCharacterMovementComponent;
    friend class FSavedMove_FPSCharacter;
    friend class UFPSStairAudit;
    friend class UTacticalDeviceComponent;
    friend class UPistolDualWieldComponent;
    friend class FDualPistolQuickCombatRegression;
    friend class UFPSConsumableAuditCommandlet;
    friend class USkillNetworkAuditCommandlet;
    friend class UWarhammerSprintAuditCommandlet;
    friend class ULeapStrikeAuditCommandlet;
    friend class UWeaponEquipCameraAuditCommandlet;
    friend class UHorseGroundContactReviewCommandlet;
    friend class AWeaponEquipWireController;
    friend class UWarhammerNetworkAuditCommandlet;
    friend class UShotgunAttachmentAuditCommandlet;
    friend class AShotgunWireAuditController;
    friend class AKukriCombatWireController;
    friend class AShotgunWireAuditGameMode;
    friend class URuneSwordComponent;
    friend class UProductionToolComponent;
    friend class UM4TacticalSprintComponent;
    friend class UM16AstralOrreryComponent;
    friend class UFPSPlayerBodyComponent;
    friend class AColdSteelPlayerState; // 联机：命中校验读 EffectiveFireInterval/汇聚弹数打点
    friend class UWeaponBipodDeploymentComponent;
    friend struct FM24BipodValidation;
    friend class UBowWeaponComponent;
    friend class UStaffWeaponComponent;
    friend class UFPSUnarmedIdleComponent;
    friend class USpellbookComponent;
    friend class UOffhandKukriComponent;
    friend class UOffhandShieldComponent;
    friend class UFPSElectricMagicComponent;
    friend class UFPSAbsoluteZeroComponent;
    friend struct FStaffLocomotion;

public:
    UPROPERTY(VisibleAnywhere, Category="Melee") TObjectPtr<UHatchetCharmComponent> HatchetCharms;
    UWeaponGripProfile* WeaponGripProfileFor(EM4SprintGrip Grip) const;
    UWeaponGripProfile* M24MeleeHandProfile(UWeaponGripProfile* SharedGrip) const;
    UPROPERTY(EditDefaultsOnly, Category = "Weapon|Model") bool bUseM4Infima = true;
    UPROPERTY(EditDefaultsOnly, Category = "Weapon|Model") bool bUseQBZ191 = false;
    UPROPERTY(EditDefaultsOnly, Category = "Weapon|Model") bool bUseASH12 = false;
    UPROPERTY(EditDefaultsOnly, Category = "Weapon|Model") bool bUseM16 = false;
    UPROPERTY(EditDefaultsOnly, Category = "Weapon|Model") bool bUseM1911 = false;
    UPROPERTY(EditDefaultsOnly, Category = "Weapon|Model") bool bUseDanWesson715 = false;
    // Semiautomatic rifles (SVD) use the pistol's one-shot-per-press trigger path without
    // inheriting any of the pistol framing, movement or dual-wield behaviour.
    UPROPERTY(EditDefaultsOnly, Category = "Weapon|Model") bool bSingleShotTrigger = false;
    bool IsPistolWeapon() const { return bUseM1911 || bUseDanWesson715; }
    bool IsDW715Weapon() const { return ActiveInventoryWeaponDefinition == TEXT("ue_dan_wesson715"); }
    bool UsesBasiliskMotion() const { return IsDW715Weapon() || IsRSH12Weapon(); }
    bool UsesTimedPistolMelee() const { return UsesAuthoredPistol() || (UsesBasiliskMotion() && MW19MeleeMissAnimation && MW19MeleeHitAnimation); }
    bool BeginDW715WheelHolster();
    bool IsRSH12Weapon() const { return ActiveInventoryWeaponDefinition == TEXT("ue_rsh12"); }
    bool SampleRSH12Presentation(UAnimSequence* Clip);
    bool IsG18Weapon() const { return ActiveInventoryWeaponDefinition == TEXT("ue_g18"); }
    bool IsPitViperWeapon() const { return ActiveInventoryWeaponDefinition == TEXT("ue_pit_viper2011"); }
    bool IsDesertEagleWeapon() const { return ActiveInventoryWeaponDefinition == TEXT("ue_desert_eagle"); }
    bool IsNightjarWeapon() const { return ActiveInventoryWeaponDefinition == TEXT("ue_m1911"); }
    bool UsesNightjarMotion() const { return IsNightjarWeapon() || IsPitViperWeapon(); }
    bool UsesAuthoredPistol() const { return IsDesertEagleWeapon() || UsesNightjarMotion() || IsG18Weapon(); }
    bool IsSuper90Weapon() const { return ActiveInventoryWeaponDefinition == TEXT("ue_super90"); }
    bool IsM24Weapon() const { return ActiveInventoryWeaponDefinition==TEXT("ue_m24"); }
    float M24CyclePlayRate() const;
    void UpdateM24CycleAudio();
    void PreserveInterruptedM24Cycle();
    void AdvanceM24EquipBolt();
    float M24EquipSourceTime(float RuntimeSeconds) const;
    float M24GearBoltDurationScale=1.f,M24ActionBoltDurationScale=1.f;
    bool bM24EquipBoltPending=false;
    bool bM24DeferReloadTail=false;
    uint8 M24CycleCueMask=0;
    bool bM24PendingCasing=false;
    void EjectInterruptedM24Casing();
    bool IsM870Weapon() const { return ActiveInventoryWeaponDefinition == TEXT("ue_m870"); }
    bool IsTubeShotgunWeapon() const { return IsSuper90Weapon() || IsM870Weapon(); }
    bool IsSaiga12KWeapon() const { return ActiveInventoryWeaponDefinition == TEXT("ue_saiga12k"); }
    bool IsShotgunWeapon() const { return IsTubeShotgunWeapon() || IsSaiga12KWeapon(); }
    float M870PumpPlayRate() const;
    void UpdateM870PumpAudio();
    void PreserveInterruptedM870Pump();
    uint8 M870PumpCueMask=0;
    uint32 M870ShotSequence=0;
    TSet<FString> M870PendingCasingWeapons;
    bool IsHK416Weapon() const { return ActiveInventoryWeaponDefinition == TEXT("ue_hk416"); }
    bool UsesMW19AKMMotion() const
    {
        return ActiveInventoryWeaponDefinition == TEXT("ue_akm")
            || ActiveInventoryWeaponDefinition == TEXT("ue_a762") || IsSaiga12KWeapon();
    }
    bool UsesOdenMotion() const { return ActiveInventoryWeaponDefinition == TEXT("ue_ash12"); }
    bool UsesM16Motion() const { return ActiveInventoryWeaponDefinition == TEXT("ue_m16a2"); }
    bool UsesMW19RifleMotion() const
    {
        return ActiveInventoryWeaponDefinition == TEXT("ue_m4a1")
            || ActiveInventoryWeaponDefinition == TEXT("ue_hk416")
            || ActiveInventoryWeaponDefinition == TEXT("ue_qbz191")
            || UsesMW19AKMMotion() || UsesOdenMotion() || UsesM16Motion();
    }
    void NotifyMW19MeleeContact(bool bHit);
    bool UsesMW19RifleMotion() const
    {
        return ActiveInventoryWeaponDefinition == TEXT("ue_m4a1")
            || ActiveInventoryWeaponDefinition == TEXT("ue_hk416")
            || ActiveInventoryWeaponDefinition == TEXT("ue_qbz191");
    }
    bool UsesSingleShotTrigger() const { return bAttachmentLocksSemiAuto || (!IsG18Weapon() && !bAutomaticTrigger && (IsPistolWeapon() || bSingleShotTrigger || bSelectableAutoTrigger)); }
    FString GetFireModeHint(int32 HandIndex = 0) const;
    UPROPERTY(VisibleAnywhere, Category="Weapon") TObjectPtr<class UPistolDualWieldComponent> DualPistols;
    UPROPERTY(VisibleAnywhere, Category="Skills") TObjectPtr<class UFPSQuickCombatComponent> QuickCombatPistol;
    UPROPERTY(VisibleAnywhere, Category="Skills") TObjectPtr<class UFPSLightningHasteComponent> LightningHasteSkill;
    class UFPSLightningHasteComponent* GetLightningHaste() const{return LightningHasteSkill;}
    float ADSActionRate=1.f;
    bool IsDualWieldingPistols() const;
    bool HasOffhandPistol() const;
    /**
     * 主手空置、只装副手手枪：这把手枪顶替主武器驱动单枪状态机（待机/开镜/开火/
     * 换弹全走主手那一套），视模整体镜像到左手。与双持、法杖副手互斥。
     */
    bool IsLoneOffhandPistol() const { return bLoneOffhandPistol; }
    /** 左手单手由双持组件的左手网格呈现（真正的左臂几何 + 左手动画 + 自己的开镜标定）。 */
    bool IsLoneLeftHandRig() const;
    /** 当前单枪状态机读的枪械实例：主手装备，或顶替它的副手手枪。 */
    const FString& GetActiveWeaponInstance() const { return ActiveInventoryWeapon; }
    bool HasOffhandSpellbook() const;
    bool IsOffhandSpellbookPresented() const;
    bool HasOffhandShield() const;
    bool IsOffhandShieldPresented() const;
    bool IsShieldThrowBlockingLeftHand() const;
    bool IsShieldThrowBlockingLeftHand() const;
    // Shared handoff contract for every non-pistol offhand presentation adapter.
    bool IsOffhandReloadActive() const {return OffhandReload.Active();}
    bool IsOffhandReloadTransition() const {return OffhandReload.Transition();}
    EOffhandReloadPhase GetOffhandReloadPhase() const {return OffhandReload.PresentationPhase();}
    float GetOffhandReloadLowerWeight() const;
    float GetOffhandReloadProgress() const;
    float GetOffhandReloadProgressRate() const {return OffhandReload.ProgressRate();}
    float GetOffhandReloadReturnWeight() const {return OffhandReload.ReturnWeight;}
    bool IsOffhandReturningFromReload() const {return OffhandReload.bReturnFromReload;}
    bool IsOffhandReloadArmExiting() const {return OffhandReload.bReloadArmExit&&GetOffhandReloadPhase()==EOffhandReloadPhase::Raise&&GetOffhandReloadProgress()<FOffhandReloadHandoff::BodyReturnTransferFraction;}
    /** 手枪版快速进战：单持松左手、右手持枪握把前砸；仲裁通过后转交动作组件。 */
bool TriggerPistolQuickCombat();
    /** 步枪版快速进战（M4 枪托砸击）：双手持枪的整枪动作；仲裁通过后转交同一动作组件。 */
    bool TriggerRifleStockMelee();
    bool IsWeaponFireHeld() const;
    void RunWeaponVolumeAudit();
    int32 GetRevolverCaseCount() const { return RevolverCaseCount; }
    AFPSGAMECharacter(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());
    void ApplyColdSteelProfile(class UColdSteelStatusModel* Profile);
    void SyncAmmoCountersFromProfile(const UColdSteelStatusModel* Profile);
    bool HasInventoryWeapon() const { return bInventoryWeaponReady; }
    // Spells select the held staff/right hand, otherwise the original left hand.
    bool IsSpellHandHeld() const;
    bool IsSpellHandBusy() const;
    bool IsSpellGestureBlocking(bool bIgnoreDoorPush=false) const;
    // Physical left-hand users (including potions) keep their own occupancy.
    // bIgnoreDoorPush：门推组件验证"这次推"自身时传入——同实例（单机/主机/PIE 假客机）
    // 上 BeginPush 先置 bActive 再发 RPC，自查会把本次起手误当占用而恒拒；
    // 远端客机服务端副本 bActive 恒假不受影响。并发由客户端 bActive 早退+服务端 ServerDoor 节流分管。
    bool IsLeftHandBusyForCast(bool bIgnoreDoorPush=false) const;
    /** 分解 IsLeftHandBusyForCast 的激活谓词（联机排查两端分歧用）：返回逗号分隔的触发项，空闲时为空串。 */
    FString DescribeLeftHandBusy(bool bIgnoreDoorPush=false) const;
    // The off-hand pistol of an akimbo pair holds the left hand until the loadout
    // changes, so left-hand spells refuse the request instead of queueing behind it.
    bool IsLeftHandHeldForCast() const;
    bool IsCastingWithLeftHand() const;
    bool IsCastBlockingLeftHandAction(bool bIgnoreDoorPush=false) const;
    bool HasInterruptibleSpellCast() const;
    void InterruptActiveSpellCasts();
    bool IsDoorPushActive() const;
    bool IsSwitchingWeapon() const;
    /** 门钥匙环（本次会话有效，不进存档）：AColdSteelKeyPickup 走入拾取时写入，AColdSteelKeyDoor 开锁时读取。 */
    void GrantDoorKey(FName KeyId);
    bool HasDoorKey(FName KeyId) const;
    bool CanStartQuickCombatPriority() const;
    void InterruptActionsForPriority(bool bWeaponSwitch);
    /** Leave firearm inspection before dispatching a new command, without changing shot cooldowns. */
    void InterruptWeaponInspection();
    /** Release active firearm actions/ADS/reload/draw/fire-tail before AKM Fire Lance foot/air Jet-Lance Charge. */
    void PrepareWeaponForFireLanceCharge();
    int32 GetShotsFired() const { return ShotsFired; }
    bool IsResolvingActionInterrupt() const { return bResolvingActionInterrupt; }
    /** Consumables release a held stance, but never interrupt an active strike/reload. */
    bool CanBeginConsumableUse() const;
    void PrepareForConsumableUse();
    USkeletalMeshComponent* ConsumableHands() const;
    // Single-weapon hip cone, or the real per-hand dual cone while both pistols
    // are out; the reticle and the shot direction must share this one value.
    float GetHipSpread() const;
    /** 当前武器的有效射程（含弹种倍率，cm）：与距离衰减同源，供霰弹枪削韧边界读取。 */
    float GetEffectiveWeaponRangeCM() const {return EffectiveWeaponRangeCM;}
    /** 本次开火预掷的暴击样本 [0,1)：同一次射击的每颗弹丸共用一次判定；-1 = 未预掷。 */
    float ShotCriticalRoll=-1.f;
    float BaseLookHorizontalFOV() const {return VerticalToHorizontalFOV(BaseVerticalFieldOfView);}
    FVector2D GetCrosshairHalfExtent(FVector2D LocalSize) const;
    /** bFirearmHit selects the gun hit cue; melee and skills keep the shared one. */
    UFUNCTION(Client,Unreliable) void ClientWeaponHitFeedback(AActor* Target,float AppliedDamage,bool Critical,bool Killed,bool Firearm,float MagicApplied);
    void NotifyConfirmedWeaponHit(AActor* Target, float AppliedDamage,const FWeaponDamageResult* DamageResult=nullptr,bool bFirearmHit=false,bool bForwardToOwner=true);
    UFUNCTION(Client,Unreliable) void ClientBallistaHit(bool bKilled);
    bool WasLastHitLethal() const { return LastMonsterHit.bKilled; }
    float GetHitMarkerOpacity() const;
    bool GetMonsterHitFeedback(FMonsterHitFeedback& Out) const;
    void NotifyCowboyReload();
    float GetCowboyReloadHintOpacity() const;
private:
    void PlayMeleeHitConfirmation() const;
    double LastConfirmedWeaponHitTime = -1000.0;
    void ResetActionsForPriority(bool bWeaponSwitch);
    bool bResolvingActionInterrupt = false;
    FString ActiveProductionToolInstance;
    UPROPERTY(Transient) TObjectPtr<USoundBase> ConfirmedMonsterHitSound;
    FMonsterHitFeedback LastMonsterHit;
public:
    bool IsTraversing() const;
    bool IsMeleeSkillMovementLocked() const;
    UFUNCTION(BlueprintPure, Category="FPS Movement|Dodge") bool IsDodging() const;
    UFUNCTION(BlueprintCallable, Category="FPS Movement|Dodge") bool TryDodge();
    bool TryDodgeInDirection(const FVector& Direction);
    virtual float TakeDamage(float DamageAmount, const FDamageEvent& DamageEvent,
        AController* EventInstigator, AActor* DamageCauser) override;
    /** Menus swallow the key release, so a held trajectory preview is dropped here too. */
    void SuspendWeaponForMenu();
    void PrepareForPanelInput();
    void SetGunsmithOptic(bool bHolographic);
    void SetGunsmithOpticVariant(const FString& Variant);
    const FString& GetGunsmithOpticVariant() const { return OpticVariant; }
    bool HasM24FactoryScope() const { return IsM24Weapon() && OpticVariant==TEXT("m24_custom_scope_6x"); }
    float GetM24UpperSightAlpha() const { return HasM24FactoryScope()?FMath::Clamp((6.f-DisplayedLPVOMagnification)/5.f,0.f,1.f):0.f; }
    float GetM24UpperSightReticleAlpha() const;
    UStaticMeshComponent* GetM24FactoryOptic() const;
    float GetM24LensMagnification() const;
    FVector M24UpperSightADSOffset() const;
    bool HasSVDFactoryScope() const { return ActiveInventoryWeaponDefinition==TEXT("ue_svd") && !bHolographicOptic; }
    bool HasPSO1Scope() const { return HasSVDFactoryScope() || (bHolographicOptic && OpticVariant==TEXT("pso1_4x")); }
    bool HasHandgunScope() const { return bUseDanWesson715 && bHolographicOptic && OpticVariant==TEXT("dw715_handgun_scope_2x"); }
    bool HasThermalScope() const { return bHolographicOptic && OpticVariant==TEXT("thermal_scope"); }
    float GetOpticMagnification() const;
    bool HasBowScope() const;
    float GetDisplayedOpticMagnification() const;
    FVector2D GetScopeEyeOffset() const { return ScopeEyeOffset; }
    /** Eyebox shadow & bezel softening dynamics: (EyeOffX, EyeOffY, RecoilPulse, SoftnessWeight). */
    FLinearColor GetScopeEyeboxDynamics() const;
    /** Zero-lag post-tick handoff of the projected 3D physical scope glass aperture to M_ScopePeripheralOptics. */
    void SyncPhysicalScopeBezelAperture(FVector2D CenterUV, FVector2D GlassRadiusUV, float Alpha, bool bValid);
    static float GetScopeRecoilStabilizeStrength();
    float EffectiveADSVerticalFOV() const;
    bool AdjustOpticMagnification(float Delta);
    void SetLPVOMagnification(float Value);
    float GetScopePresentationAlpha() const;
    float GetCameraADSFactor() const { return CameraADSFactor; }
    /** 0..1 smooth stabilization weight when locally seated on a horse in first-person firearm or bow ADS. */
    float GetMountedFirstPersonADSAimWeight() const;
    /** True when the equipped weapon/bow carries a physical-lens optic family (independent of fps.Scope.Mode). */
    bool HasPhysicalScopeOptic() const;
    bool UsesPhysicalScope() const;
    static bool IsScopePerformanceMode();
    bool GetPhysicalScopeView(FPhysicalScopeView& Out) const;
    float GetPhysicalScopeMagnification() const;
    class UMaterialInterface* GetPhysicalThermalMaterial() const;
    // Optic-layer firing presentation facts. Read-only: they never write
    // ControlRotation, the shot direction or the trace.
    float GetLastShotAgeSeconds() const;
    float GetLastShotSeed() const;
    void UpdateScopePresentation();
private:
    TArray<TWeakObjectPtr<class UPrimitiveComponent>> ScopeHiddenParts;
    void ConfigureMuzzleAttachment(const FString& Variant);
public:
    void SetGunsmithMagazineAttachment(const FString& Id);
    /** Spawns a client-local physical residual magazine from any first-person weapon component (pooled, CCD-enabled). */
    void SpawnDroppedMagazineFromComponent(class UStaticMesh* Mesh, const FTransform& VisualWorldTransform,
        const class UMeshComponent* MaterialSource, bool bCopyBySlotName, float MassKg,
        const FVector& CameraLinearVel, const FVector& CameraAngularDeg);
    void SetGunsmithMuzzle(const FString& Variant);
    const FString& GetGunsmithMuzzle() const { return MuzzleVariant; }
    void SetGunsmithHandstop(const FString& Variant);
    void SetGunsmithBipod(const FString& Variant);
    FString GetBipodDeploymentHint() const;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Weapon|Bipod") TObjectPtr<class UWeaponBipodDeploymentComponent> BipodDeployment;
    void SetGunsmithStock(const FString& Variant);
    void SetGunsmithRearGrip(const FString& Variant, const FGunsmithWeapon* Weapon = nullptr, const FString& GripBody = FString());
    void SetGunsmithTactical(const FString& Variant,const FString& SecondaryVariant=FString());
    UPROPERTY(Transient) TObjectPtr<class UTacticalDeviceComponent> TacticalDevice;
    UPROPERTY(Transient) TObjectPtr<class UTacticalDeviceComponent> SecondaryTacticalDevice;
    UPROPERTY(Transient) TObjectPtr<class UStaticMeshComponent> RearGripAttachment;
    UPROPERTY(Transient) TObjectPtr<class UStaticMeshComponent> GripBodyAttachment;
    /** 联机：远端玩家在服务端持有的影子档案（ColdSteelNet 联机层注入；主机自己的 pawn 不用，走单例）。 */
    UPROPERTY(Transient) TObjectPtr<class UColdSteelStatusModel> NetShadowProfile;
    class UColdSteelStatusModel* GetNetShadowProfile() const { return NetShadowProfile; }
    bool HasSkeletonStock() const;
    bool ValidateStockAttachment() const;
    void RunStockAudit();
    UPROPERTY(Transient) TObjectPtr<class UStaticMeshComponent> StockAttachment;
    FTransform StockMount;
    bool bSkeletonStock=false;
    int32 StockAuditStage=0, StockAuditChecks=0, StockAuditFailures=0;
    float StockAuditNextTime=0.f;
    bool HasPrismHandstop() const;
    bool HasVerticalForegrip() const;
    bool HasLMG201ClothBox() const;
    bool HasM249SideMagazine() const;
    bool HasCantedForegrip() const;
    bool HasAngledForegrip() const;
    FTransform GetEffectiveMuzzleTransform() const;
    FTransform GetNativeMuzzleTransform() const;
    // Visual callers can use the cosmetic outlet. Gameplay uses the native frame.
    FTransform GetEffectiveMuzzleTransform(bool bVisual) const;
    FTransform GetNativeMuzzleTransform(bool bVisual) const;
    FVector GetEffectiveMuzzleLocation() const;
    FVector GetEffectiveMuzzleForward() const;
    float GetShotgunPelletSpreadMultiplier() const;
    bool HasShotgunDuckbill() const;
    bool IsMuzzleSuppressed() const;
    void SetGunsmithInspection(bool bInspect);
    void UpdateGunsmithCapture(class USceneCaptureComponent2D* Capture, bool bAim);
    bool HasGunsmithDrum() const {return bDrumVisual;}
    bool ValidateDrumAttachment() const;
    float GetReloadSeconds(bool bEmpty) const;
    float GetADSSeconds() const {return ADSInDuration;}
    void SetGunsmithAimPreview(bool bAim){if(bAim)AimPressed();else AimReleased();}
    bool HasHolographicOptic() const {return bHolographicOptic;}
    bool ValidateGunsmithSight(float& PixelError) const;
    bool ValidateHolographicShot() const;
    bool MeasureHolographicOrientation(float& ScreenRollDegrees,float& RailErrorDegrees) const;
    bool ValidateFoldingSights(bool bFolded) const;
    virtual void Tick(float DeltaSeconds) override;
    virtual FVector GetNavAgentLocation() const override;
    virtual void CalcCamera(float DeltaTime, FMinimalViewInfo& OutResult) override;
    /** Stable eye/control-aim frame for melee; excludes cosmetic camera feedback. */
    FTransform GetMeleeAimTransform() const;
    // Damage queries may tick after the normal camera update; present their
    // quick-melee impulse immediately without advancing any camera clock.
    void RefreshQuickCombatCamera();
    virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;

    UFUNCTION(BlueprintPure, Category = "FPS Movement") bool IsSprinting() const { return bIsSprinting; }
    UFUNCTION(BlueprintPure, Category = "FPS Movement") bool IsSliding() const { return bIsSliding; }
    /** 联机滑铲同步：SavedMove 的 FLAG_Custom_2 在权威端触发完整 StartSlide（含入铲初速，
     *  客户端在同一帧已施加过）；回放路径传 bFullEntry=false，只还原状态位与摩擦系数，
     *  该帧速度由 move 重算，不能再注入初速。 */
    void ApplyNetSlideFlag(bool bSliding, bool bFullEntry);
    /** 当前持械状态下的入铲速度门槛（满速 600，受持械移速惩罚下调，最低 402）。 */
    UFUNCTION(BlueprintPure, Category = "FPS Movement")
    float SlideEntrySpeed() const
    {
        return FMath::Max(SlideMinimumSpeedFloor,
            SlideMinimumSpeed * FMath::Min(PistolMoveSpeedMultiplier, 1.0f));
    }
    UFUNCTION(BlueprintPure, Category = "AKM") bool IsAiming() const { return bIsAiming; }
    float GetWeaponADSFactor() const { return WeaponADSFactor; }
    /** 主手手枪 + 副手持盾右键开镜时进入「架盾依托瞄准」态（盾牌作支点，后坐力 -15% 且盾牌同步生效格挡）。 */
    UFUNCTION(BlueprintPure, Category = "AKM") bool IsPistolShieldBracedADS() const;
    UFUNCTION(BlueprintPure, Category = "AKM") float GetPistolShieldRecoilMultiplier() const;
    void InterruptAimForGuardBreak();
    void ResumeAimAfterGuardBreak();
    UFUNCTION(BlueprintPure, Category = "AKM") bool IsReloading() const;
    UFUNCTION(BlueprintPure, Category = "AKM") int32 GetMagazineAmmo() const { return MagazineAmmo; }
    int32 GetMagazineCapacity() const { return MagazineCapacity; }
    UFUNCTION(BlueprintPure, Category = "AKM") int32 GetReserveAmmo() const { return ReserveAmmo; }
    UFUNCTION(BlueprintPure, Category = "AKM") bool HasInfiniteReserveAmmo() const;
    bool HasInfiniteReserveAmmoFor(const FString& AmmoType) const;
    bool IsAmmoWheelOpen() const { return AmmoWheel!=nullptr||MagicWheel!=nullptr||IsElementArrowWheelOpen(); }
    bool IsElementArrowWheelOpen() const;
    bool IsMagicWheelOpen() const { return MagicWheel!=nullptr; }
    bool IsChoosingAmmo() const { return bReloadInputHeld||IsAmmoWheelOpen(); }
    void CancelAmmoSelection();
    bool StartAmmoSwitch(const FString& WeaponId,const FString& Target);
    const FString& GetPendingAmmoType() const { return PendingAmmoType; }
    UFUNCTION(BlueprintPure, Category = "AKM") EAKMWeaponState GetWeaponState() const { return WeaponState; }
    /** Preloaded/cached mechanical audio lookup; prevents synchronous LoadObject hitches on reload or bipod seat. */
    USoundBase* GetCachedMechanicalSound(const FString& Path);
    /** Continuous pose-clock laser sight direction (never snaps on raw bIsAiming input). */
    FVector ComputeLaserAimDirection() const;

protected:
    UPROPERTY(VisibleAnywhere, Category="FPS Movement") TObjectPtr<class UFPSTraversalComponent> Traversal;
    UPROPERTY(VisibleAnywhere, Category="Weapon") TObjectPtr<class URuneSwordComponent> RuneSword;
    UPROPERTY(VisibleAnywhere, Category="Weapon") TObjectPtr<class URuneOrbBladesComponent> RuneOrbBlades;
    // 第一人称弓：与双手工具同族，由库存实例驱动；动作时钟在相机合成之前推进。
    UPROPERTY(VisibleAnywhere, Category="Weapon") TObjectPtr<class UBowWeaponComponent> Bow;
    UPROPERTY(VisibleAnywhere, Category="Weapon") TObjectPtr<class UStaffWeaponComponent> Staff;
    UPROPERTY(VisibleAnywhere, Category="Weapon") TObjectPtr<class UFPSUnarmedIdleComponent> UnarmedIdle;
    void SetAngledForegrip(bool bEnabled);
    void InitializeForegripAnimations();
    void InitializePrismGripAnimations();
    void InitializeCantedGripAnimations();
    void SetCantedForegrip(bool bEnabled);
    UPROPERTY(Transient) TObjectPtr<class UStaticMeshComponent> CantedForegrip;
    UPROPERTY(Transient) TMap<TObjectPtr<UAnimSequence>,TObjectPtr<UAnimSequence>> CantedGripAnimations;
    void InitializeVerticalGripAnimations();
    void SetVerticalForegrip(bool bEnabled);
    UPROPERTY(Transient) TObjectPtr<class UStaticMeshComponent> VerticalForegrip;
    UPROPERTY(Transient) TMap<TObjectPtr<UAnimSequence>,TObjectPtr<UAnimSequence>> VerticalGripAnimations;
    // GripLayer56 (Weapons/GripPoseLayer.cpp): PKM / 201 grip families play the base clips and the
    // gunplay graph moves the left arm onto the selected grip. 0 = off, 1 = idle/aim/fire, 2 = all.
    int32 GripLayerMode() const;
    UAnimSequence* GripFamilyClip(UAnimSequence* Base) const;
    bool InitializeWeaponGripFamily(FName Family,TMap<TObjectPtr<UAnimSequence>,TObjectPtr<UAnimSequence>>& Map);
    UPROPERTY(Transient) TMap<FName,TObjectPtr<UWeaponGripProfile>> WeaponGripProfiles;
    void RunForegripAudit();
    int32 ForegripAuditStage=0, ForegripAuditFailures=0, ForegripAuditCapture=0;
    float ForegripAuditNextTime=0.f, ForegripAuditLastCapture=-1.f;
    FVector ForegripAuditSeatedMagazine=FVector::ZeroVector;
    FVector ForegripAuditSeatedHand=FVector::ZeroVector;
    bool bForegripAuditSawPull=false,bForegripAuditSawDrop=false;
    UPROPERTY(Transient) TObjectPtr<class UStaticMeshComponent> AngledForegrip;
    UPROPERTY(Transient) TMap<TObjectPtr<UAnimSequence>,TObjectPtr<UAnimSequence>> ForegripAnimations;
    UPROPERTY(Transient) TMap<TObjectPtr<UAnimSequence>,TObjectPtr<UAnimSequence>> PrismGripAnimations;
    UPROPERTY(Transient) TObjectPtr<class UStaticMeshComponent> PrismHandstop;
    UPROPERTY(Transient) TObjectPtr<class UStaticMeshComponent> MuzzleAttachment;
    UPROPERTY(VisibleAnywhere) TObjectPtr<class UFPSBallisticsComponent> Ballistics;
    UPROPERTY(Transient) TObjectPtr<USoundBase> SuppressedFireSound;
    FString MuzzleVariant;
    FVector MuzzleLocalTip=FVector::ZeroVector;
    FVector MuzzleLocalAxis=FVector::ForwardVector;
    float ProjectileSpeedCM=9000.f;
    float EffectiveWeaponRangeCM=100000.f;
    float HipSpreadMultiplier=1.f;
    float ShotgunPelletSpreadMultiplier=1.f;
    bool bShotgunDuckbillInstalled=false;
    bool bHK416SilentHunterInstalled=false;
    bool bHK416HeavyHydraulicInstalled=false;
    int32 ADSHorizontalRecoilIndex=0;
    void RunMuzzleMigrationAudit();
    FWeaponHandling WeaponHandling;
    bool bStabilityGripInstalled = false;
    float LastShotGripRecoilMultiplier = 1.f;
    float StabilityGripFireAlpha(double Now) const;
    FWeaponHandling FeedbackHandlingAt(float GripAlpha);
    void RunWeaponHandlingAudit();
    void RunM1911DevelopmentAudit();
    void RunBallisticPresentationAudit();
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    /** 联机分叉：档案（GameInstance 单例）只允许挂到本机玩家的 pawn 上。 */
    virtual void PossessedBy(AController* NewController) override;
    /** 联机断流冻结——模拟代理超过 0.5s 没收到移动更新就冻结本地 SimulateMovement
     *  （引擎默认用最后速度持续前推，服务器卡顿时观察者本地角色会自走出图永不回来）。 */
    virtual void OnRep_ReplicatedMovement() override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    float LastNetMovementAt = 0.f;
public:
    /** 联机取证：客户端自动驾驶注入（-MPClientWalk，真实输入路径复现移动分叉）。 */
    void MPSetAutoInput(bool bForward, bool bSprint)
    {
        bMPAutoInputActive = bForward;
        MoveInput.Y = bForward ? 1.f : 0.f;
        bSprintHeld = bSprint;
        // 照抄 MoveForward 的真实通路：AddMovementInput（控制器 yaw 前向），否则 CMC 根本收不到加速度。
        if (bForward && Controller && !bIsSliding && !IsDodging())
            AddMovementInput(FRotationMatrix(FRotator(0.f, Controller->GetControlRotation().Yaw, 0.f)).GetUnitAxis(EAxis::X), 1.f);
    }
    bool bMPAutoInputActive = false; // 合成输入在身：豁免物理键护栏
private:
    virtual void OnRep_Controller() override;
private:
    /** 幂等的本地档案挂载：非本机控制的 pawn 一律不挂（防止监听服上远端 pawn 抢走主机档案）。 */
    void TryAttachLocalProfile();
    bool bLocalProfileAttached = false;
public:
    /** Presentation rigs need only mesh, idle pose and visible attachments. */
    void InitializeWeaponVisuals(bool bPresentationOnly = false);
    void BindOdenMotion(const FString& Magazine);
    void BindFittedLongGunMotion(const TMap<FString,FString>& Parts);
    FString ActiveInventoryWeapon;
    FString ActiveInventoryWeaponDefinition;
    void ApplyWeaponAttachmentPresentation(const TMap<FString,FString>& Parts);
    TMap<FString,FString> AppliedWeaponVisualParts;
    bool bWeaponVisualPartsApplied = false;
    bool bInventoryWeaponReady = true;
    /**
     * 副手手枪顶替空的主手：动画图把主手枪那份姿态整体镜像到左手（组件正缩放，
     * 枪身贴图不翻面），因此待机/开镜/开火/换弹、准星、相机和后坐都沿用主手枪，
     * 不需要额外一套左手资源；只有骨架缺 WPN_root 时退回镜像场景节点。
     */
    bool bLoneOffhandPistol = false;
    void SetViewmodelMirrored(bool bMirrored);
    bool IsViewmodelMirrored() const { return bViewmodelMirrored; }
    /** 选择左手表现：0=关闭，1=姿态镜像（实验），2=镜像场景节点（默认，负缩放）。 */
    void ApplyLeftHandPresentation();
    void ApplyLeftHandPresentation(bool bForce);
    /** 把相机右轴换算成网格物体空间方向，供动画图按当前机位/开镜反射姿态。 */
    void UpdateLeftHandMirrorPlane();
    int32 LeftHandPresentation = 0;
    bool bReloadAfterCasting = false;
    void ServiceReloadAfterCasting();

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Camera") TObjectPtr<UCameraComponent> FirstPersonCamera;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "AKM") TObjectPtr<USkeletalMeshComponent> AKMViewmodel;
    /** 镜像兜底节点：只在动画图无法姿态镜像时作 AKMViewmodel 的父级，缩放 Y=-1。 */
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "AKM") TObjectPtr<USceneComponent> ViewmodelMirror;
    bool bViewmodelMirrored = false;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "AKM") TObjectPtr<UFPSWeaponFXComponent> WeaponFX;

    // UE-space cm. All presentation tuning is local to this pawn (single-player).
    UPROPERTY(EditDefaultsOnly, Category = "AKM|Handling", meta = (ClampMin = "0.05")) float ADSInDuration = 0.24f;
    UPROPERTY(EditDefaultsOnly, Category = "AKM|Handling", meta = (ClampMin = "0.05")) float ADSOutDuration = 0.18f;
    UPROPERTY(EditDefaultsOnly, Category = "AKM|Handling") float SprintToFireDuration = 0.18f;
    UPROPERTY(EditDefaultsOnly, Category = "AKM|Handling") float ADSWalkSpeed = 300.0f;
    UPROPERTY(EditDefaultsOnly, Category = "AKM|Handling") float ADSMouseSensitivity = 1.0f;
    UPROPERTY(EditDefaultsOnly, Category = "AKM|Handling", meta = (ClampMin = "0.0", ClampMax = "1.0")) float CameraMotionScale = 0.45f;
    UPROPERTY(EditDefaultsOnly, Category = "AKM|Handling") float ADSRearEyeDistance = 42.0f;
    // Derived from the equipped catalog entry; editing the old CDO scalar must
    // not silently make runtime recoil disagree with the gunsmith overview.
    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "Weapon|Handling") float BallisticRecoilScale = FWeaponHandling::ReferenceBallisticScale;
    UPROPERTY(EditDefaultsOnly, Category = "AKM|Handling") float VisualRecoilScale = 0.65f;

    UPROPERTY(EditDefaultsOnly, Category = "FPS Movement|Speed") float WalkSpeed = 450.0f;
    UPROPERTY(EditDefaultsOnly, Category = "FPS Movement|Speed") float SprintSpeed = 700.0f;
    /**
     * 持枪移速乘区（收起武器或持工具时为 1）。同时承载手枪精通的移速加成与
     * 机枪类的持械减速；行走、疾跑、瞄准与蹲行四个上限共用它，
     * 所以不要在任何一处再单独乘一次。
     */
    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "FPS Movement|Speed") float PistolMoveSpeedMultiplier = 1.f;
    UPROPERTY(EditDefaultsOnly, Category="FPS Movement|Dodge", meta=(ClampMin="0.01", Units="s")) float DodgeDuration = .3f;
    UPROPERTY(EditDefaultsOnly, Category="FPS Movement|Dodge", meta=(ClampMin="1", Units="cm")) float DodgeDistance = 300.f;
    bool bDodgeMeleeRewarded=false, bDodgeRangedRewarded=false;
    UPROPERTY(EditDefaultsOnly, Category="FPS Movement|Dodge", meta=(ClampMin="0.01", Units="s")) float DodgeTapMaximumHold = .2f;
    UPROPERTY(EditDefaultsOnly, Category = "FPS Movement|Speed") float CrouchSpeed = 250.0f;
    UPROPERTY(EditDefaultsOnly, Category = "FPS Movement|Slide") float SlideMinimumSpeed = 600.0f;
    /**
     * 入铲速度的下限。原实现拿固定的 600 去比实时速度，而疾跑上限会被持械移速乘区缩放，
     * 于是机枪的 ×0.67 把疾跑压到 469，永远跨不过 600、按键只退化成蹲下。
     * 现在门槛随同一个乘区缩放（满速 600 不变，机枪 402），402 是允许的最低门槛；
     * 乘区若更狠导致上限低于它，滑铲就是被有意关掉的，不会静默变成蹲下。
     * 402 = 600 × 0.67（机枪精通当前减速）。
     */
    UPROPERTY(EditDefaultsOnly, Category = "FPS Movement|Slide") float SlideMinimumSpeedFloor = 402.0f;
    UPROPERTY(EditDefaultsOnly, Category = "FPS Movement|Slide") float SlideSpeedMultiplier = 2.0f;
    // Absolute horizontal slide speed ceiling (cm/s): prevents infinite downhill or stacked-buff acceleration.
    UPROPERTY(EditDefaultsOnly, Category = "FPS Movement|Slide", meta=(ClampMin="300.0", Units="cm/s")) float SlideMaxSpeed = 1100.0f;
    // Minimum sustained downhill slope angle (deg) required to engage continuous downhill sliding
    // (~21.3% grade at 12 deg): filters out random dungeon heightmap ripples and <=10 deg cavern tunnels.
    UPROPERTY(EditDefaultsOnly, Category = "FPS Movement|Slide", meta=(ClampMin="1.0", ClampMax="44.0", Units="deg")) float SlideDownhillEnterAngleDeg = 12.0f;
    // Hysteresis slope angle (deg) to sustain an already-active downhill slide across gentle undulations (~15.8% grade).
    UPROPERTY(EditDefaultsOnly, Category = "FPS Movement|Slide", meta=(ClampMin="1.0", ClampMax="44.0", Units="deg")) float SlideDownhillMaintainAngleDeg = 9.0f;
    // Target cruise speed (cm/s) right at the minimum downhill slope angle; scales smoothly up to SlideMaxSpeed on steep slopes (~28 deg+).
    UPROPERTY(EditDefaultsOnly, Category = "FPS Movement|Slide", meta=(ClampMin="250.0", Units="cm/s")) float SlideDownhillMinSpeed = 800.0f;
    // Steepest reference angle (deg) where downhill slide speed reaches SlideMaxSpeed.
    UPROPERTY(EditDefaultsOnly, Category = "FPS Movement|Slide", meta=(ClampMin="15.0", ClampMax="45.0", Units="deg")) float SlideDownhillFullSpeedAngleDeg = 28.0f;
    UPROPERTY(EditDefaultsOnly, Category = "FPS Movement|Slide") float SlideFriction = 1.5f;
    UPROPERTY(EditDefaultsOnly, Category = "FPS Movement|Slide") float SlideMaximumTime = 2.0f;
    UPROPERTY(EditDefaultsOnly, Category = "FPS Movement|Slide") float SlideBoostCooldown = 2.0f;
    UPROPERTY(EditDefaultsOnly, Category = "FPS Movement|Slide") float SlideJumpLockTime = 0.24f;
    UPROPERTY(EditDefaultsOnly, Category = "FPS Movement|Slide") float JumpInputBufferTime = 0.16f;
    UPROPERTY(EditDefaultsOnly, Category = "FPS Movement|Camera") float StandingCameraHeight = 74.0f;
    UPROPERTY(EditDefaultsOnly, Category = "FPS Movement|Camera") float SlidingCameraHeight = 42.0f;
    UPROPERTY(EditDefaultsOnly, Category = "FPS Movement|Camera") float BaseVerticalFieldOfView = 75.0f;
    UPROPERTY(EditDefaultsOnly, Category = "FPS Movement|Camera") float ADSVerticalFieldOfView = 55.0f;
    UPROPERTY(EditDefaultsOnly, Category = "FPS Movement|Camera") float SprintFieldOfView = 112.0f;
    UPROPERTY(EditDefaultsOnly, Category = "FPS Movement|Stance") float StandingCapsuleHalfHeight = 96.0f;

    // Runtime-probed Godot calibration. The +19 cm Y offset compensates the merged FBX pivot.
    UPROPERTY(EditDefaultsOnly, Category = "AKM|Viewmodel") FVector HipViewmodelLocation = FVector(10.0f, 31.0f, -3.0f);
    // Common rifle/sniper framing ruler, measured from M4 idle at 75 degrees vertical FOV.
    UPROPERTY(EditDefaultsOnly, Category = "M4|Viewmodel") FVector M4HipViewmodelLocation = FVector(0.0f, 7.0f, -7.0f);
    // Leave room for both hands and the magazine during equip/reload.
    UPROPERTY(EditDefaultsOnly, Category = "M4|Viewmodel") FVector M4ActionViewmodelLocation = FVector(10.0f, 0.0f, -5.0f);
    float M4ActionFramingAlpha = 0.0f;
    // Camera-space raised ready pose; transform the complete rig to retain both grips.
    UPROPERTY(EditDefaultsOnly, Category = "M4|Sprint") FVector M4SprintOffset = FVector(6.0f, 3.0f, -9.0f);
    UPROPERTY(EditDefaultsOnly, Category = "M4|Sprint") FRotator M4SprintRotation = FRotator(35.0f, -12.0f, -8.0f);
    UPROPERTY(EditDefaultsOnly, Category = "M4|Sprint", meta = (ClampMin = "0.0", ClampMax = "4.0")) float M4SprintSwayCM = 1.8f;
    UPROPERTY(EditDefaultsOnly, Category = "M4|Sprint") FVector M4SprintMidpointOffset = FVector(-1.5f, -0.5f, -1.0f);
    float M4SprintPhase = 0.0f;
    UPROPERTY(EditDefaultsOnly, Category = "Weapon|Locomotion", meta = (ClampMin = "0.0", ClampMax = "2.0")) float RifleLocomotionScale = 1.0f;
    void UpdateLocomotionPresentation(float DeltaSeconds);
    void ResetRifleLocomotion();
    FVector LocomotionLaggedVelocity = FVector::ZeroVector;
    FVector RifleInertiaOffset = FVector::ZeroVector;
    FVector RifleInertiaVelocity = FVector::ZeroVector;
    // Camera-space degrees: pitch, yaw, roll. Kept separate from mesh import axes.
    FVector RifleInertiaAngles = FVector::ZeroVector;
    FVector RifleInertiaAngularVelocity = FVector::ZeroVector;
    float GroundLocomotionWeight = 0.0f;
    float LocomotionSideAlpha = 0.0f;
    float RifleLocomotionWeight = 0.0f;
    bool bLocomotionInitialized = false;
    // Crouch moves the complete firearm/arms assembly in camera space.
    float WeaponCrouchProgress = 0.f;
    void UpdateWeaponCrouchPose(float DeltaSeconds);
    void ApplyWeaponCrouchPose(FVector& Location, FQuat& Rotation, bool bPistol, bool bLeftHand = false) const;
    // One physical jump clock shared by firearms and the two-handed sword rig.
    void UpdateWeaponJumpPose(float DeltaSeconds);
    FTransform GetWeaponJumpTransform(EFirstPersonJumpRig Rig, bool bLeftHand = false) const;
    FVector WeaponJumpOffset = FVector::ZeroVector, WeaponJumpVelocity = FVector::ZeroVector;
    FVector WeaponJumpAngles = FVector::ZeroVector, WeaponJumpAngularVelocity = FVector::ZeroVector;
    float WeaponAirSeconds = 0.f, WeaponJumpSide = 1.f, WeaponJumpMomentum = 1.f;
    float WeaponJumpActionProgress = 0.f, WeaponJumpPreviousVerticalSpeed = 0.f;
    bool bWeaponJumpInitialized = false, bWeaponWasFalling = false, bWeaponJumpAirborne = false;
    double LastSlideJumpAt = -100.;
    // Camera-space framing; sprint arm/weapon motion is authored in separate clips.
    UPROPERTY(EditDefaultsOnly, Category = "Pistol|Viewmodel") FVector PistolHipViewmodelLocation = FVector(-2.f, 3.f, -6.5f);
    UPROPERTY(EditDefaultsOnly, Category = "Pistol|Viewmodel") FVector RevolverHipViewmodelLocation = FVector(1.f, 3.2f, -7.f);
    UPROPERTY(EditDefaultsOnly, Category = "Pistol|Locomotion") FVector PistolWalkAmplitudeCM = FVector(.20f, .65f, .32f);
    UPROPERTY(EditDefaultsOnly, Category = "Pistol|Locomotion", meta = (ClampMin = "0.0", ClampMax = "1.0")) float PistolIdleBreathCM = .12f;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> PistolSprintAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> PistolSprintEmptyAnimation;
    FVector PistolLocomotionOffset = FVector::ZeroVector;
    FRotator PistolLocomotionRotation = FRotator::ZeroRotator;
    FVector PistolLaggedVelocity = FVector::ZeroVector;
    float PistolLocomotionAlpha = 0.0f;
    float PistolSprintPhase = 0.0f;
    void UpdatePistolLocomotion(float DeltaSeconds);
    void ResetPistolLocomotion();
    UPROPERTY(EditDefaultsOnly, Category = "AKM|Viewmodel") FVector ADSViewmodelLocation = FVector(11.8734f, -0.0085f, 1.6058f);
    UPROPERTY(EditDefaultsOnly, Category = "AKM|Viewmodel") FVector ViewmodelScale = FVector(1.0f);
    UPROPERTY(EditDefaultsOnly, Category = "AKM|Viewmodel") FRotator ViewmodelRotation = FRotator(0.0f, 90.0f, 0.0f);
    UPROPERTY(EditDefaultsOnly, Category = "AKM|Viewmodel") FRotator ADSViewmodelRotation = FRotator(-0.0865f, 90.0f, 0.0f);

    UPROPERTY(EditDefaultsOnly, Category = "AKM|Combat") float FireInterval = 0.12f;
    UPROPERTY(EditDefaultsOnly, Category = "AKM|Combat") float DamagePerShot = 30.0f;
    UPROPERTY(EditDefaultsOnly, Category = "AKM|Combat") float TraceDistance = 100000.0f;
    UPROPERTY(EditDefaultsOnly, Category = "AKM|Combat") float ReloadDuration = 2.1f;
    UPROPERTY(EditDefaultsOnly, Category = "AKM|Combat") float EmptyReloadDuration = 2.7f;
    UPROPERTY(EditDefaultsOnly, Category = "AKM|Combat") int32 MagazineCapacity = 30;

private:
    void RunInfiniteAmmoAudit();
    void RunDrumGripAudit();
    void RunAKMIntegrationAudit();
    void RunQBZ191IntegrationAudit();
    void RunASH12IntegrationAudit();
    int32 DrumGripAuditStage = 0;
    int32 DrumGripAuditFailures = 0;
    int32 DrumGripAuditReserve = 0;
    int32 DrumGripAuditCapture = 0;
    float DrumGripAuditLastCapture = -1.f;
    float DrumGripAuditRightDepthMin = 0.f;
    float DrumGripAuditRightDepthMax = 0.f;
    float DrumGripAuditFramingMaxError = 0.f;
    float DrumGripAuditReloadDuration = 0.f;
    int32 InfiniteAmmoAuditStage = 0;
    int32 InfiniteAmmoAuditReserve = 0;
    UPROPERTY(Transient) TObjectPtr<class UStaticMeshComponent> HolographicOptic;
    UPROPERTY(Transient) TObjectPtr<class UStaticMeshComponent> AKMOpticBridge;
    FTransform HolographicMount;
    bool bHolographicOptic=false;
    FString OpticVariant;
    float LPVOMagnification=1.f;
    UPROPERTY(Transient) TObjectPtr<class UStaticMeshComponent> LPVORing;
    UPROPERTY(Transient) TObjectPtr<class UStaticMeshComponent> LargeDrum;
    UPROPERTY(Transient) TObjectPtr<class UStaticMeshComponent> KnockoutDrum;
    FTransform DrumMount;
    FString MagazineAttachmentId;
    bool bDrumVisual=false;
    void UpdateDrumDropVisual();
    bool bDrumReleasedDuringReload=false;
    bool bDrumMagazineHidden=false;
    int32 DrumDropCount=0;
    TWeakObjectPtr<AActor> LastDroppedDrum;
    FVector LastDrumDropStart=FVector::ZeroVector;
    bool bGunsmithInspection=false;
    bool bDrumInstalled=false;
    int32 LMG201FeedVisibility=INDEX_NONE;
    UPROPERTY(Transient) TObjectPtr<class UAnimSequence> DrumReloadAnimation;
    UPROPERTY(Transient) TMap<TObjectPtr<class UAnimSequence>, TObjectPtr<class UAnimSequence>> DrumSupportAnimations;
    UPROPERTY(Transient) TObjectPtr<class UAnimSequence> DrumReloadEmptyAnimation;
    UPROPERTY(Transient) TObjectPtr<class UAnimSequence> LMG201ClothReloadAnimation;
    UPROPERTY(Transient) TObjectPtr<class UAnimSequence> LMG201ClothReloadEmptyAnimation;
    UPROPERTY(Transient) TArray<TObjectPtr<class UStaticMeshComponent>> FoldingSightHeads;
    TArray<FTransform> FoldingSightMounts;
    TArray<FVector> FoldingSightAxes;
    TArray<float> FoldingSightAngles;
    float SightFoldAlpha=0.f;
    void InitializeFoldingSights();
    void UpdateFoldingSights(float DeltaSeconds);
    FVector HolographicAimPoint() const;
    FVector OpticLocalAimPoint() const;
    bool bUsingM4Infima = false;
    void MoveForward(float Value);
    void MoveRight(float Value);
    void Turn(float Value);
    void LookUp(float Value);
    void SprintPressed();
    void SprintReleased();
    float DodgePresentationWeight() const;
    void SlidePressed();
    void JumpPressed();
    void JumpReleased();
    void FirePressed();
    void FireInputReleased();
    void MainFireModePressed();
    void OffhandFireModePressed();
    void ToggleWeaponFireMode(int32 HandIndex);
    void TriggerRifleFireSelectorPresentation(bool bToAutomatic);
    void CancelRifleFireSelectorPresentation(bool bEmitPendingClick = true);
    void PlayFireSelectorSoundLocal(bool bAutomatic, bool bPistol);
    void PreloadFireSelectorAudio();
    UFUNCTION(Server, Unreliable) void ServerPlayFireSelectorAudio(bool bAutomatic, bool bPistol);
    UFUNCTION(NetMulticast, Unreliable) void MulticastShatterSegments(const TArray<FVector_NetQuantize10>& Endpoints, uint32 LethalOrigins, uint32 Contacts);
    uint32 ShatterTraceSerial=0;
    UFUNCTION(NetMulticast, Unreliable) void MulticastPlayFireSelectorAudio(bool bAutomatic, bool bPistol);
    void FireReleased();
    void AimPressed();
    void AimReleased();
    void ReloadPressed();
    void ReloadInputPressed();
    void ReloadInputReleased();
    void UpdateAmmoSelection();
    void MoveAmmoPointer(FVector2D Delta);
    UPROPERTY(Transient) TObjectPtr<class UColdSteelAmmoWheel> AmmoWheel;
    UPROPERTY(Transient) TObjectPtr<class UColdSteelMagicWheel> MagicWheel;
    bool bSelectingMagic=false;
    bool bReloadInputHeld=false;
    double ReloadInputStarted=0;
    FString AmmoSelectionWeapon,PendingAmmoType,PendingAmmoWeapon;
    void InspectPressed();
    void QuickCombatPressed();
    void RuneBladesPressed();
    /** Test key Y (2026-11-14): server-started player knockdown, see UPlayerKnockdownComponent. */
    void KnockdownTestPressed();
    UFUNCTION(Server,Reliable) void ServerTestKnockdown();
    /** 当前 M4 的握把配置（冲刺与枪托砸击共用同一解析口径）。 */
    EM4SprintGrip ResolveRifleGripProfile() const;
    /** 按握把配置取枪托砸击 clip（六个配置各自一条作者源动画）。 */
    UAnimSequence* RifleQuickCombatClip(EM4SprintGrip Grip);
    void RefreshMovementState();
    void StartSlide();
    void StopSlide(bool bTryToStand);
    float EffectiveSlideMaxSpeed() const;
    void TryCowboyReload();
    void TryBufferedJump();
    void UpdateSlide(float DeltaSeconds);
    void UpdateWeaponState(float DeltaSeconds);
    FOffhandReloadHandoff OffhandReload;
    bool TryBeginOffhandReload();
    void AdvanceOffhandReload();
    void ReturnOffhandAfterReload();
    void BeginOffhandReloadReturnIfReady(float SourceTime);
    void CancelOffhandReload();
    void UpdateWeaponFeedback(float DeltaSeconds);
    void UpdateCamera(float DeltaSeconds);
    void BuildReloadCameraTracks(TArray<struct FWeaponReloadCameraTrack,TInlineAllocator<2>>& Tracks) const;
    void SetAimingState(bool bNewAiming);
    void UpdateADSProgress();
    FRotator GetViewmodelBaseRotation() const;
    void UpdateViewmodel(float DeltaSeconds);
    void UpdateActionPose(float DeltaSeconds);
    void UpdateADSPose();
    void ExitSprintForWeapon(double ExitTime = -1.0);
    void StopMovementForMeleeSkill();
    void StartSprintToFireLock(double StartTime);
    void ServiceHeldFire();
    /** 当前攻击间隔＝基础间隔×涡轮增压爬升倍率；未附魔时等于基础间隔。 */
    double EffectiveFireInterval() const;
    /** 推进持续开火秒数；松开扳机、换弹、切枪或弹匣空时立即回到初始档。 */
    void UpdateTurboRamp(float DeltaSeconds);
    void EmitMechanicalCue(int32 CueIndex);
    void SetMW19Cues(const FString& Role, float Rate = 1.f);
    void PlayMechanicalSound(USoundBase* Sound, float Volume, float StartTime = 0.f);
    void StopMechanicalAudio();
    /** 开火声统一入口：占用一个轮转声部，旧声部短淡出，绝不硬切。 */
    void PlayFireVoice(USoundBase* Sound, float Volume, float PitchMultiplier = 1.f);
    float ReloadSourceTime(float RuntimeTime) const;
    float ReloadRuntimeTime(float SourceTime) const;
    float LookSensitivityScale() const;
    void FireShot();
    void StartEquipCharge();
    void SetM1911Optic(const FString& Variant);
    void SetDanWesson715Optic(const FString& Variant);
    void SetRSH12Optic(const FString& Variant);
    void SetSuper90Optic(const FString& Variant);
    void SetM870Optic(const FString& Variant);
    void SetM24Optic(const FString& Variant);
    void SetM249Optic(const FString& Variant);
    void SetM249Muzzle(const FString& Variant);
    void SetSaiga12KOptic(const FString& Variant);
    void SetM1911Muzzle(const FString& Variant);
    void RunEquipFramingAcceptance(float DeltaSeconds);
    void RunM24ActionReview(float DeltaSeconds);
    void FinishWeaponAction();
    void FinishReload();
    bool NeedsReloadCycle() const;
    void BeginSuper90Reload();
    void ReconcileSuper90Reload(const FSuper90NetAmmoState& Receipt);
    void SetSuper90ReloadCues();
    bool AdvanceSuper90Reload();
    void FinishSuper90Reload();
    float Super90ReloadSourceTime(float RuntimeTime) const;
    void InitializeSuper90Speedloader();
    void SetSuper90Speedloader(bool bEnabled);
    void UpdateSuper90SpeedloaderVisual();
    void ClearSuper90SpeedloaderAction();
    void SetSuper90LoaderCues();
    bool bSuper90LoaderInstalled = false;
    bool bSuper90SpeedReload = false;
    UPROPERTY(Transient) TArray<TObjectPtr<UAnimSequence>> Super90LoaderNormal;
    UPROPERTY(Transient) TArray<TObjectPtr<UAnimSequence>> Super90LoaderEmpty;
    UPROPERTY(Transient) TArray<TObjectPtr<USoundBase>> Super90LoaderSounds;
    UPROPERTY(Transient) TObjectPtr<USkeletalMesh> Super90LoaderPropMesh;
    UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> Super90LoaderProps;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Super90LoaderGuide;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> M870SpeedloaderDropMesh;
    bool bM870SpeedloaderDroppedThisReload = false;
    int32 Super90ReloadCount = 0;
    int32 Super90ReloadCommitted = 0;
    float Super90ReloadRate = 1.f;
    float Super90ReloadTail = 0.f;
    float Super90SingleInsert = 44.f/60.f;
    float Super90SingleLength = 99.f/60.f;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> Super90ReloadAlternateAnimation;
    bool bSuper90CancelReload = false;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> Super90WalkAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> Super90RunAnimation;
    void InitializeReloadStages(bool CycleOnly);
    bool AdvanceReloadStages();
    void InterruptReload();
    void ServicePendingReloadCycle();
    FWeaponReloadStages ReloadStages;
    bool bReloadAmmoCommitted = false;
    bool bReloadCycleOnly = false;
    float ReloadResumeElapsed = 0.f;
    void ApplyShotFeedback();
    /** Sight/reticle centre before the individual round's random hip spread. */
    FVector ComputeWeaponAimDirection() const;
    FVector ComputeShotDirection() const;
    void RunWeaponAudit(float DeltaSeconds);
    void RunGunplayAcceptance(float DeltaSeconds);
    void RunSVDFirstReloadCapture(float DeltaSeconds);
    void RunRifleSprintAcceptance(float DeltaSeconds);
    void RunQuickCombatAcceptance(float DeltaSeconds);
    void PlayWeaponAnimation(UAnimSequence* Animation, bool bLoop, float PlayRate = 1.0f, float StartPosition = 0.0f);
    void ResumeWeaponPose();
    void PlaySound2D(USoundBase* Sound, float VolumeMultiplier) const;
    UAnimSequence* LoadAKMAnimation(const TCHAR* AssetName);
    // Pistol-only presentation on the common first-person rig and action clock.
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> PistolIdleEmptyAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> PistolAimEmptyAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> PistolFireLastAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> PistolAimFireLastAnimation;
    bool bPistolShotPending = false;
    // 715 motion is scoped to the current single rig. Trigger release and priority cancellation differ.
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> DW715ChargeHip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> DW715ChargeADS;
    UPROPERTY(Transient) TArray<TObjectPtr<UAnimSequence>> DW715Strikes;
    FString DW715HammerInstance;
    double DW715HammerStart = -1.;
    bool bDW715CycleSubmitted = false;
    void CancelDW715Hammer();
    bool AdvanceDW715Holster();
    int32 RevolverCaseCount = 6;
    bool bRevolverSpeedloaderInstalled = false;
    bool bRevolverSingleReload = false;
    bool bRevolverCasesCleared = false;
    bool bRevolverReloadAfterFire = false;
    bool IsRevolverFireActionPlaying() const;
    void ServiceRevolverReloadAfterFire();
    int32 RevolverReloadStartLive = 0;
    int32 RevolverReloadCount = 0;
    int32 RevolverReloadCommitted = 0;
    USoundBase* LoadAKMSound(const TCHAR* AssetName);
    bool CanStand() const;
    // Traversal may replace inspection after accepting a valid hand-supported route.
    bool IsWeaponBusy(bool bAllowInspection = false) const;
    // Aim may continue through the M870's shot/pump cycle; other action gates remain shared.
    bool IsWeaponBusyForAim(bool bAllowInspection = false) const;
    float HorizontalSpeed() const;
    float VerticalToHorizontalFOV(float VerticalFOV) const;
    static void AdvanceSpring(FVector& Position, FVector& Velocity, float Stiffness, float Damping, float DeltaSeconds);
    static void AdvanceSpring(float& Position, float& Velocity, float Stiffness, float Damping, float DeltaSeconds);

    UPROPERTY(Transient) FVector2D MoveInput = FVector2D::ZeroVector;
    UPROPERTY(Transient) FVector2D LookInput = FVector2D::ZeroVector;
    FVector CameraRestLocation = FVector::ZeroVector;
    float CameraBobPhase = 0.0f;
    float SlideAge = 0.0f;
    float SlideTimeRemaining = 0.0f;
    float SlideBoostCooldownRemaining = 0.0f;
    float JumpBufferRemaining = 0.0f;
    float SavedGroundFriction = 0.0f;
    float SavedBrakingDeceleration = 0.0f;

    UPROPERTY(Transient) bool bSprintHeld = false;
    double SprintPressedAt = -1.0;
    UPROPERTY(Transient) bool bIsSprinting = false;
    UPROPERTY(Transient) bool bIsSliding = false;
    UPROPERTY(Transient) bool bIsAiming = false;
    // Single-weapon input only. Common consumers query IsWeaponFireHeld().
    UPROPERTY(Transient) bool bFireHeld = false;
    // Burst continuation and the physical trigger are separate: releasing the
    // mouse finishes this group, while menu/equipment cancellation stops it.
    bool bBurstTriggerHeld = false;
    int32 BurstShotsRemaining = 0;
    int32 BurstShotCount = 1;
    float BurstRecoverySeconds = 0.f;
    bool bAimHeld = false;
    UPROPERTY(Transient) int32 MagazineAmmo = 30;
    UPROPERTY(Transient) int32 ReserveAmmo = 90;
    UPROPERTY(Transient) EAKMWeaponState WeaponState = EAKMWeaponState::Equipping;

    UPROPERTY(Transient) TObjectPtr<UAnimSequence> IdleAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AimAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> FireAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AimFireAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ReloadAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ReloadEmptyAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> InspectAnimation;
    /** 快速进战（手枪握把砸击）单发动作；仅 Dan Wesson 715 有作者源 clip。 */
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> QuickCombatAnimation;
    /** 快速进战（步枪枪托砸击）六条作者源 clip：Base/Drum/Angled/Vertical/Canted/Prism。 */
    UPROPERTY(Transient) TArray<TObjectPtr<UAnimSequence>> RifleQuickCombatClips;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> EquipAnimation;
    UPROPERTY(Transient) TObjectPtr<UFPSGunplayAnimInstance> GunplayAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ActiveActionAnimation;
    UPROPERTY(Transient) TObjectPtr<USoundBase> FireSound;
    UPROPERTY(Transient) TArray<TObjectPtr<USoundBase>> RevolverSpeedloaderSounds;
    UPROPERTY(Transient) TArray<TObjectPtr<USoundBase>> RifleFireVariants;
    UPROPERTY(Transient) TArray<TObjectPtr<USoundBase>> RifleSuppressedVariants;
    UPROPERTY(Transient) TObjectPtr<class USoundConcurrency> RifleFireConcurrency;
    int32 LastRifleFireVariant = INDEX_NONE;
    UPROPERTY(VisibleAnywhere, Category = "M4|Audio") TObjectPtr<UAudioComponent> M4FireVoice;
    /**
     * 开火声语音池。旧实现是"一个声部 Stop 再 Play"：射速快于样本长度时，每一发都在
     * 满幅处硬切上一发的尾巴（听感为顿挫/爆音，且丢掉叠尾）。池内每发占用一个新声部、
     * 旧的用短淡出退出，于是连续射击的尾巴自然叠加。第 0 个沿用 M4FireVoice。
     */
    UPROPERTY(Transient) TArray<TObjectPtr<UAudioComponent>> FireVoices;
    /** 下一发要占用的声部（轮转）。 */
    int32 NextFireVoice = 0;
    UPROPERTY(Transient) TMap<FName, TObjectPtr<UAudioComponent>> MechanicalVoices;
    UPROPERTY(Transient) TObjectPtr<USoundBase> BoltReleaseSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> EquipSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> MagOutSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> MagInsertSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> MagSeatSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> ChargePullSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> ChargeReleaseSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> DryClickSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> CriticalHitSound;

    float WeaponStateElapsed = 0.0f;
    float WeaponStateDuration = 0.0f;
    double WeaponActionStartedAt = 0.0;
    int32 NextMechanicalCue = 0;
    TArray<float> MechanicalCueTimes;
    TArray<TObjectPtr<USoundBase>> MechanicalCueSounds;
    bool bPendingEmptyReload = false;

    float WeaponADSFactor = 0.0f;
    float ADSProgress = 0.0f;
    float ADSStartProgress = 0.0f;
    double ADSStartedAt = 0.0;
    float SprintToFireLeft = 0.0f;
    double SprintStartedAt = 0.0;
    double SprintFireUnlockTime = 0.0;
    double NextAllowedShotTime = 0.0;
    double LastShotWorldTime = -1.0;
    double TriggerFirstShotWorldTime = -1.0;
    // 涡轮增压（附魔）：持续开火累计秒数与当前装备解析出的爬升参数，
    // 随档案刷新一起更新，开火循环不再读 JSON。
    double TurboRampSeconds = 0.0;
    FColdSteelTurboRamp TurboRampParams;
    // 汇聚（附魔）：一次射击打空弹匣的开关与倍率，同样随档案缓存。
    FColdSteelConvergence ConvergenceParams;
    /** 最近一发实际消耗的汇聚弹数（开火时刻打点），命中上报带给服务端复核包络。 */
    int32 LastShotConvergenceRounds = 0;
    static constexpr int32 MaxFireCatchUpShots = 4;
    bool bUsingReplacement = false;
    bool bSightCalibrated = false;
    FVector CalibratedADSLocation = FVector::ZeroVector;
    FQuat CalibratedADSRotation = FQuat::Identity;
    float ActionElapsed = 0.0f;
    float ActionDuration = 0.0f;
    float ActionStartPosition = 0.0f;
    float ActionPlayRate = 1.0f;
    float ActionBlendIn = 0.035f;
    double DesertEagleLastShotEnd = -100.;
    float LandingOffset = 0.0f;
    float LandingVelocity = 0.0f;
    float PreviousVerticalVelocity = 0.0f;
    bool bWasGrounded = true;
    float NearWallAlpha = 0.0f;
    float CameraADSFactor = 0.0f;
    float WeaponBobTime = 0.0f;
    FVector WeaponBobPosition = FVector::ZeroVector;
    FVector WeaponBobRotation = FVector::ZeroVector;
    FVector WeaponSwayPosition = FVector::ZeroVector;
    FVector WeaponSwayRotation = FVector::ZeroVector;
    float SprintPoseFactor = 0.0f;
    float SprintCameraFactor = 0.0f;

    FVector GunKickPosition = FVector::ZeroVector;
    FVector GunKickPositionVelocity = FVector::ZeroVector;
    FVector GunKickRotation = FVector::ZeroVector;
    FVector GunKickRotationVelocity = FVector::ZeroVector;
    FVector GunJitterPosition = FVector::ZeroVector;
    FVector GunJitterPositionVelocity = FVector::ZeroVector;
    FVector GunJitterRotation = FVector::ZeroVector;
    FVector GunJitterRotationVelocity = FVector::ZeroVector;
    float GunFlip = 0.0f;
    float GunFlipVelocity = 0.0f;
    // Seconds since the last shot for the fire clip compensation layer, negative
    // when idle. Weapons whose own fire animation carries no gun motion read
    // their recoil from FPSVisualRecoil::FProfile::ClipPosition/Rotation.
    float ClipRecoilSeconds = -1.0f;
    void AdvanceVisualWeaponRecoil(double Now);
    // Dual wield keeps one recoil spring set per hand. UPistolDualWieldComponent
    // owns the per-hand control-rotation pattern, so these only add the
    // presentation layers the single-weapon path gets from ApplyShotFeedback().
    struct FDualWieldRecoil
    {
        FVector Position = FVector::ZeroVector, PositionVelocity = FVector::ZeroVector;
        FVector Rotation = FVector::ZeroVector, RotationVelocity = FVector::ZeroVector;
        FVector JitterPosition = FVector::ZeroVector, JitterPositionVelocity = FVector::ZeroVector;
        FVector JitterRotation = FVector::ZeroVector, JitterRotationVelocity = FVector::ZeroVector;
        float Flip = 0.0f, FlipVelocity = 0.0f;
        double UpdatedAt = -1.0, RecoverAt = -10.0;
    };
    FDualWieldRecoil DualRecoil[2];
    void ApplyDualWieldShotFeedback(int32 HandIndex, bool bRevolver, const FWeaponHandling& Handling,
        int32 ShotIndex, float Interval, float RecoilLoad);
    void AdvanceDualWieldHandRecoil(int32 HandIndex, bool bRevolver, const FWeaponHandling& Handling, float DeltaSeconds);
    void GetDualWieldHandRecoil(int32 HandIndex, FVector& OutOffset, FVector& OutAngles) const;
    double VisualRecoilUpdatedAt = -1.0;
    double LastVisualShotAt = -10.0;
    double VisualRecoverAt = -10.0;
    int32 VisualBurstIndex = 0;

    float CameraKickPitch = 0.0f;
    float CameraKickPitchVelocity = 0.0f;
    float CameraKickYaw = 0.0f;
    float CameraKickYawVelocity = 0.0f;
    FVector CameraJitterPosition = FVector::ZeroVector;
    FVector CameraJitterPositionVelocity = FVector::ZeroVector;
    FVector CameraJitterRotation = FVector::ZeroVector;
    FVector CameraJitterRotationVelocity = FVector::ZeroVector;
    float FireTrauma = 0.0f;
    float FOVPunch = 0.0f;
    float FeedbackTime = 0.0f;
    int32 RecoilPatternIndex = 0;
    float TimeSinceLastShot = 100.0f;
    float PatternRecoveryAccumulator = 0.0f;
    float CurrentSpread = 0.0f;
    float MoveSpread = 0.0f;
    float AirSpread = 0.0f;

    FTimerHandle FireTimerHandle;
    FTimerHandle WeaponPoseTimerHandle;
    bool bRunWeaponAudit = false;
    void RunSlideCombatAcceptance(float DeltaSeconds);
    void RunReloadTimingAudit();
    bool bRunInfiniteAmmoAudit = false;
    bool bRunDrumGripAudit = false;
    bool bRunAKMIntegrationAudit = false;
    bool bRunWeaponHandlingAudit = false;
    bool bRunMuzzleMigrationAudit = false;
    bool bRunSlideCombatAudit = false;
    float WeaponAuditTime = 0.0f;
    int32 WeaponAuditStage = 0;
    bool bRunGunplayAcceptance = false;
    int32 GunplayAuditStage = 0;
    float GunplayAuditElapsed = 0.0f;
    double GunplayAuditWallStarted = 0.0;
    double GunplayAuditWorldStarted = 0.0;
    float GunplayAuditMaxDelta = 0.0f;
    int32 GunplayAuditTicks = 0;
    int32 GunplayAuditFailures = 0;
    int32 ShotsFired = 0;
    bool bLastShotMuzzleBlocked = false;
    int32 AuditSavedShots = 0;
    int32 AuditSavedAmmo = 0;
    float AuditSavedActionTime = 0.0f;
    double AuditSprintFireDeadline = 0.0;
    TWeakObjectPtr<AActor> GunplayAuditWall;
    FString GunplayAuditDirectory;
    TMap<FName, FVector> AuditRigidBoneOffsets;
    float AuditMaxRigidBoneDriftCM = 0.0f;
    int32 AuditRigidPoseSamples = 0;
    int32 AuditNormalMechanicalCues = 0;
    int32 AuditEmptyMechanicalCues = 0;
    int32 AuditBoltReleaseCues = 0;
    float AuditMaxMechanicalLateness = 0.0f;
    float AuditMaxEmptyBoltTravelCM = 0.0f;
    // Retain a downhill slide across short, supported gaps between stair treads.
    bool bSlideDownhill = false;

    // Presentation state only. Appended to preserve the order of existing fields;
    // a normal native build is required before using these members in an editor.
    float DisplayedLPVOMagnification = 1.f;
    FString PresentedScopeVariant;
    FVector2D ScopeEyeOffset = FVector2D::ZeroVector;
    UPROPERTY(Transient) TObjectPtr<class UMaterialInstanceDynamic> ScopeLensMaterial;
    bool bScopeLensApplied = false;
    void InitializeScopeOptics();
    void AdvanceScopeOptics(float DeltaSeconds);
    void UpdateScopeLensMaterial();
    void SetThermalOptic();
    void UpdateThermalPresentation();
    void ReleaseThermalPresentation();
    uint8 ThermalZoomIndex=0;
    UPROPERTY(Transient) TObjectPtr<class UMaterialInstanceDynamic> ThermalSceneMaterial;
    bool bThermalApplied=false;
    // Whole-assembly hip framing; appended so existing presentation fields retain their order.
    FRifleHipFraming RifleHipFraming;
    // Transient success feedback in the existing hint row above stamina.
    UPROPERTY(Transient) double CowboyReloadHintUntil = -1.0;
    UPROPERTY(VisibleAnywhere, Category="Movement|Door") TObjectPtr<class UFPSDoorPushComponent> DoorPush;
    /** 门钥匙环：会话内有效、不进存档（见 GrantDoorKey 注释）。服务端写入，仅复制给持有者——
     *  客机的交互提示要读本机 pawn 的钥匙环（ColdSteelWorldInteraction），其他端不需要。 */
    UPROPERTY(Replicated) TArray<FName> DoorKeys;
    // Refreshed with installed firearm stats; active actions snapshot this rate.
    float FirearmEquipRate = 1.f;
    // Cached from this inventory instance on profile publication, never per shot.
    bool bSelectableAutoTrigger = false;
    bool bAttachmentLocksSemiAuto = false;
    bool bAutomaticTrigger = false;
    UPROPERTY(VisibleAnywhere, Category="Weapon") TObjectPtr<class USpellbookComponent> Spellbook;
    /** Strong references to weapon-specific mechanical/reload/bipod cues preloaded on equip. */
    UPROPERTY(Transient) TMap<FName, TObjectPtr<USoundBase>> PreloadedMechanicalSounds;
    /** True while ThermalSceneMaterial is bound directly to FirstPersonCamera (fps.Scope.Mode=1). */
    bool bThermalOnMainCamera = false;
    // Rifle fire-selector 1P thumb flick, subtle gun micro-tremor & click audio sync.
    bool bFireSelectorActive = false;
    bool bFireSelectorToAutomatic = true;
    bool bFireSelectorClickPlayed = false;
    float FireSelectorElapsed = 0.f;
    float FireSelectorThumbWeightCached = 0.f;
    FQuat FireSelectorThumbDeltaCached[3] = { FQuat::Identity, FQuat::Identity, FQuat::Identity };
    double LastFireSelectorServerRpcTime = -10.0;
    UPROPERTY(Transient) TWeakObjectPtr<class UAudioComponent> ActiveFireSelectorAudio;
    // Physical high-magnification scope Plan-A overdamped axial seat, optical eyebox pulse & projected bezel aperture.
    float ScopeSettledAxialCM = 0.f;
    float ScopeRecoilPulse = 0.f;
    FVector2D ScopeEyeRecoil = FVector2D::ZeroVector;
    FVector2D PhysicalScopeScreenCenterUV = FVector2D(0.5, 0.5);
    FVector2D PhysicalScopeGlassRadiusUV = FVector2D::ZeroVector;
    bool bPhysicalScopeApertureValid = false;

    // M4A1 / HK416 / QBZ191 MW19 R8 full 32-clip action library & audio (appended at end, client-local 1P presentation).
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19DrawFirstAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19DrawAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19HolsterAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19IdleEmptyAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19FireLastAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19AdsInAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19AdsOutAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19WalkLoopAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19JogLoopAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19JogOutAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19JumpAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19FreefallLoopAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19JumpLandAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19SemiOnAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19SemiOffAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19MeleeMissAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19MeleeHitAnimation;
    // AKM FireLance MW19 bayonet thrust clips (D = hit, A = miss).
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19FireLanceMissAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19FireLanceHitAnimation;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19GripRefAngled;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19GripRefVertical;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19GripRefCanted;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MW19GripRefPrism;
    UPROPERTY(Transient) TArray<TObjectPtr<USoundBase>> MW19FireLastVariants;
    UPROPERTY(Transient) TObjectPtr<USoundBase> MW19FireFirstSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> MW19FireLastMechSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> MW19FireDisconnectorSound;
    TArray<float> MechanicalCueGains;
    TSet<FString> MW19FirstEquippedInstances;
    float MW19WalkPhase = 0.f;
    float MW19JogPhase = 0.f;
    float MW19JogWeight = 0.f;
    float MW19JogOutTimer = -1.f;
    float MW19JogOutFromTime = 0.f;
    float MW19JogOutStartWeight = 0.f;
    float MW19WalkWeight = 0.f;
    float MW19AdsTransitionAge = -1.f;
    bool bMW19AdsTransitionIn = false;
    uint8 MW19AirPhase = 0; // 0=Grounded, 1=Jump, 2=Freefall, 3=Land
    float MW19AirAge = 0.f;
    float MW19LandAge = -1.f;
    bool bMW19WasAirborne = false;
    bool bMW19MeleeHitSwitched = false;
    bool bMW19ActiveSemiClip = false;
    float MW19SemiClipElapsed = 0.f;
    void UpdateMW19LocomotionAndTransitions(float DeltaSeconds);
    // Universal client-local physical residual dropped magazines (pooled ring buffer, all 19 mag-fed firearms).
    TArray<TWeakObjectPtr<AActor>> DroppedMagazines;
    bool bMagazineDroppedThisReload = false;
    void UpdateUniversalMagazineDrop();
    // Client-local equip swap-frame & mid-draw hitch guard (never affects dedicated server authority).
    bool bEquipFirstFramePending = false;
    float EquipHitchCreditSeconds = 0.f;
};
