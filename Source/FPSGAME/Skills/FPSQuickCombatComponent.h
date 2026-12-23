#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "QuickCombatPistolMotion.h"
#include "QuickCombatRifleMotion.h"
#include "FPSQuickCombatComponent.generated.h"
class AFPSGAMECharacter;
class UColdSteelStatusModel;
class USoundBase;

UENUM(BlueprintType)
enum class EQuickCombatBashPhase : uint8 { None, Release, Cock, Smash, Follow, Recover };

// 枪械版「快速进战」：手枪 = 单持松左手、握把底前砸；步枪 = 双手持枪的枪托/枪身前段砸击。
// 只负责动作时钟、接触结算与技能提交；武装仲裁在角色侧
// （TriggerPistolQuickCombat / TriggerRifleStockMelee）。
// 单一绝对时钟 ActionAge 驱动阶段/镜头/接触点，全部由 clip 长度换算，不逐段累计。
// 两种武器的动作本体都在作者源 clip 里（手枪 DW715、步枪 M4 六个握把配置），
// 本组件不参与姿态——只给出命中探针来源、结算时机与镜头语言。
enum class EQuickCombatStyle : uint8 { Pistol, Rifle, M4ReferenceRifle, DualPistol, Bow, StaffPunch, StaffOffhandPistol, UnarmedPunch, SpellbookPush, ShieldBash, Warhammer, TorchStrike };

UCLASS(ClassGroup=(Skills),meta=(BlueprintSpawnableComponent))
class FPSGAME_API UFPSQuickCombatComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UFPSQuickCombatComponent();
    /** 动作入口：武装仲裁通过后由角色调用；扣体力、占用动作与使用修炼。 */
    bool BeginAction();
    void Cancel();
    // ASH/SVCH/M24 call this before character presentation; other weapons use TickComponent.
    // ActionAge is the family's pose clock, including a confirmed-hit pause;
    // conical thrust maps it to the retained V7 source through SourceSeconds.
    void AdvanceAction(float Delta);
    bool IsImpactPaused() const;
    UFUNCTION(BlueprintPure,Category="Skills|QuickCombat") bool IsOccupyingLeftHand() const { return Phase!=EQuickCombatBashPhase::None; }
    UFUNCTION(BlueprintPure,Category="Skills|QuickCombat") EQuickCombatBashPhase GetPhase() const { return Phase; }
    /** 当前阶段内进度 0..1（回握交还动画用）。 */
    UFUNCTION(BlueprintPure,Category="Skills|QuickCombat") float PhaseFraction() const;
    /** 动作绝对时间（秒）：姿态层按它采样关键帧表。 */
    UFUNCTION(BlueprintPure,Category="Skills|QuickCombat") float GetActionAge() const { return ActionAge; }
    /** 姿态层权重：跟随段之前为 1，回握段收到 0 交还动画。 */
    UFUNCTION(BlueprintPure,Category="Skills|QuickCombat") float LayerWeight() const;
    /** 按实际 clip 长度推导接触/阶段时间（作者源改节奏不会与结算脱节）。 */
    void ConfigureForClipLength(float Length, bool bDualPistol=false);
    /** 切换为步枪枪托砸击，并按实际 clip 长度推导时间轴。 */
    void ConfigureForRifle(float Length,bool bM4Reference=false);
    void ConfigureForBow(float Length, bool bUseAuthoredTiming=false);
    void ConfigureForStaffPunch();
    void ConfigureForTorchStrike();
    void ConfirmTorchContact(const FVector& Point);
    void ConfigureForSpellbookPush();
    void ConfigureForShieldBash();
    void ConfigureForWarhammer(bool bHeadThrust=false);
    bool UsesWarhammerHeadThrust() const { return Style==EQuickCombatStyle::Warhammer&&bWarhammerHeadThrust; }
    // Ordinary primary punches share the contact clock, without casting/training the F skill.
    void ConfigureForUnarmedPunch();
    void ConfigureForStaffOffhandPistol(float Length);
    EQuickCombatStyle GetStyle() const { return Style; }
    /** 镜头语言（配重锤 GetCameraMotion 同款合同）：相机空间位置 cm 与旋转度。 */
    void GetCameraMotion(FVector& Location,FRotator& Rotation) const;
    float GetCameraFOV() const;
    uint32 GetActionSerial() const { return Serial; }
    float GetSourceLength() const { return ClipLength; }
    float GetActionRate() const { return ActionRate; }
    float GetContactFraction() const { return ClipLength>0.f?ContactTime/ClipLength:.45f; }
    float GetBowRecoilCM() const;
    float GetBowSourcePlaybackRate() const;
    FVector GetShieldBashRecoilOffset() const;
    FRotator GetShieldBashRecoilRotation() const;
protected:
    virtual void BeginPlay() override;
    virtual void TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
private:
    friend class UBowSkillTrainingAuditCommandlet;
    bool IsPistolStyle() const { return Style==EQuickCombatStyle::Pistol || Style==EQuickCombatStyle::DualPistol || Style==EQuickCombatStyle::StaffOffhandPistol; }
    bool IsRifleStyle() const { return Style==EQuickCombatStyle::Rifle || Style==EQuickCombatStyle::M4ReferenceRifle; }
    EQuickCombatStyle Style=EQuickCombatStyle::Pistol;
    bool bWarhammerHeadThrust=false;
    bool bBowAuthoredTiming=false;
    EQuickCombatBashPhase Phase=EQuickCombatBashPhase::None;
    float ActionAge=0.f;
    // 运行时时间轴（由 clip 长度换算）
    float ReleaseEnd=0.f, CockEnd=0.f, ContactTime=0.f, FollowEnd=0.f, AttackEnd=0.f;
    float ClipLength=0.f;
    float ImpactAge=1.f;   // 1=无冲量；命中置 0，Tick 内衰减
    float ImpactStrength=0.f;
    uint32 Serial=0;
    uint32 GenericMeleeSerial=0;
    bool bContactDone=false,bKillPending=false;
    UPROPERTY(Transient) TObjectPtr<USoundBase> ImpactSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> SwingSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> ShieldImpactThudSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> ShieldBossImpactSound;
    void ContactHit();
    void ContactWarhammer(AFPSGAMECharacter* Player,UColdSteelStatusModel* Profile);
    void FinishAction();
    float ActionRate=1.f;
    float ActionSourceDuration() const;
    float ActionSourceRemaining() const;
    float ActionDuration() const;
    float ActionRemaining() const;
    EQuickCombatBashPhase PhaseForAge(float Age) const;
    UColdSteelStatusModel* Model() const;
};
