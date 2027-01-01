#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "GameFramework/DamageType.h"
#include "../Skills/EnemyAttackDamage.h"
#include "MonsterCoreStats.h"
#include "HandBrainMonster.generated.h"
class UAnimSequence; class USoundBase; class UAudioComponent; class UStaticMeshComponent; class UMaterialInterface; class UMaterialInstanceDynamic; class USkeletalMesh; class UPhysicsAsset;
UCLASS()
class FPSGAME_API UHandBrainMagicDamage : public UEnemyRangedDamage { GENERATED_BODY() };
UCLASS()
class FPSGAME_API UHandBrainSealDamage : public UHandBrainMagicDamage { GENERATED_BODY() };
UCLASS()
class FPSGAME_API UHandBrainSweepDamage : public UEnemyMeleeDamage { GENERATED_BODY() };
UENUM(BlueprintType)
enum class EHandBrainState : uint8 { Idle, Chase, Returning, Slam, Howl, Stagger, Dying, Ragdoll, Recovery, SweepLeft, SweepRight, Grasp };

USTRUCT()
struct FHandBrainCast
{
 GENERATED_BODY()
 UPROPERTY() double Started = -1.;
 UPROPERTY() float Yaw = 0.f;
 UPROPERTY() uint8 Marks = 0;
 UPROPERTY() uint8 Resolved = 0;
 UPROPERTY() uint8 Connected = 0;
 UPROPERTY() TArray<TObjectPtr<APawn>> Consumed;
 UPROPERTY() TArray<TObjectPtr<APawn>> CaughtFirst;
 UPROPERTY() TArray<TObjectPtr<APawn>> CaughtSecond; // Reserved for existing R9 layout. R10 only writes the first mark.
 UPROPERTY() FVector First = FVector::ZeroVector;
 UPROPERTY() FVector Second = FVector::ZeroVector;
 UPROPERTY() FVector FirstUp = FVector::UpVector;
 UPROPERTY() FVector SecondUp = FVector::UpVector;
};
/** Standalone village boss. Combat clock owns one-shot animations and damage events. */
UCLASS(Blueprintable)
class FPSGAME_API AHandBrainMonster : public ACharacter
{
 GENERATED_BODY()
public:
 AHandBrainMonster(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());
 friend class UMonsterCombatComponent;
 friend class UHandBrainEffects;
 friend class UHandBrainGripLease;
 friend class UHandBrainSealAuditCommandlet;
 friend class AHandBrainWireMode;
 friend class AHandBrainWireController;
 UPROPERTY(EditAnywhere,Category="HandBrain|Assets") TObjectPtr<class UHandBrainEffectSet> SpectralAssets;
 UPROPERTY(Transient) TObjectPtr<class UHandBrainEffects> SpectralFX;
 /** Editor-only sampling of the real attack curves and effect components. No gameplay events. */
 UFUNCTION(BlueprintCallable,Category="HandBrain|Authoring")
 void ReviewHandBrainAttack(int32 Mode,float Seconds,FVector Eye,FRotator Aim,float VerticalFOV,FVector First,FVector Second,int32 Marks,int32 HitMask,bool LocalTarget);
 UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="HandBrain|Combat") TObjectPtr<class UMonsterCombatComponent> Combat;
 virtual void OnConstruction(const FTransform& Transform) override;
 virtual void BeginPlay() override;
 virtual void Tick(float DeltaSeconds) override;
 virtual float TakeDamage(float Damage,const FDamageEvent& Event,AController* Instigator,AActor* Causer) override;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Assets") TObjectPtr<USkeletalMesh> VisualMesh;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Assets") TObjectPtr<UAnimSequence> IdleClip;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Assets") TObjectPtr<UAnimSequence> MoveClip;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Assets") TObjectPtr<UAnimSequence> SlamClip;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Assets") TObjectPtr<UAnimSequence> HowlClip;
 UPROPERTY(EditAnywhere,Category="HandBrain|Assets") TObjectPtr<UAnimSequence> SweepLeftClip;
 UPROPERTY(EditAnywhere,Category="HandBrain|Assets") TObjectPtr<UAnimSequence> SweepRightClip;
 UPROPERTY(EditAnywhere,Category="HandBrain|Assets") TObjectPtr<UAnimSequence> GraspClip;
 UPROPERTY(EditAnywhere,Category="HandBrain|Assets") TObjectPtr<USkeletalMesh> GraspCrownMesh;
 UPROPERTY(EditAnywhere,Category="HandBrain|Assets") TObjectPtr<UAnimSequence> GraspCrownClip;
 UPROPERTY(EditAnywhere,Category="HandBrain|Assets") TObjectPtr<UMaterialInterface> PalmMaterial;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Assets") TObjectPtr<UAnimSequence> DeathClip;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Assets") TObjectPtr<USoundBase> SlamSound;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Assets") TObjectPtr<USoundBase> HowlSound;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Assets") TObjectPtr<USoundBase> MoveSound;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Assets") TObjectPtr<UMaterialInterface> GroundRingMaterial;
 UPROPERTY(Replicated, EditAnywhere,BlueprintReadWrite,Category="HandBrain|Stats") float MaxHealth=10800.f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Stats") float PhysicalAttack=166.f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Stats") float MagicAttack=132.f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Stats") float MagicDefense=78.f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Stats") int32 Level=13;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Stats") EMonsterRank Rank=EMonsterRank::Lord;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Stats") int32 ExperienceReward=1150;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Combat") float SweepDamageMultiplier=0.95f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Combat") float SlamDamageMultiplier=1.50f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Combat") float SealDamageMultiplier=1.40f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Combat") float HowlTickDamageMultiplier=0.50f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Stats") float WalkSpeed=100.f;
 // 2026-09-23：移动速度在作者基准 WalkSpeed 上乘系数；MoveClip 的播放率按
 // 实际速度/WalkSpeed 归一，提速后步伐动画与脚步声自动同步加快。
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Stats") float MoveSpeedMultiplier=1.25f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|AI") float AggroRadius=1400.f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|AI") float LeashRadius=2600.f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Combat") float SlamRadius=300.f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Combat") float SlamReach=160.f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Combat") float SlamTriggerRange=300.f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Combat") float SlamCooldown=6.f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Combat") float HowlRadius=900.f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Combat") float HowlCooldown=30.f;
 // Kept for existing Blueprint serialization. Active mouth hits use the animated aperture.
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Combat") TArray<FString> WeakpointBones;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Death",meta=(ToolTip="Fallback without a death clip; configured death clips hand off at 60%.")) float RagdollStartSeconds=1.15f;
 UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="HandBrain|Death") float CorpseSeconds=15.f;
 UPROPERTY(Replicated, VisibleAnywhere,BlueprintReadOnly,Category="HandBrain|Runtime") float Health=10800.f;
 /** 复制给远端：客户端 OnRep 重放 SetState 驱动同款动画/表现切换。 */
 UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="HandBrain|Runtime",ReplicatedUsing=OnRep_State) EHandBrainState State=EHandBrainState::Idle;
 UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="HandBrain|Runtime") int32 SlamHits=0;
 UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="HandBrain|Runtime") int32 HowlHits=0;
 UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="HandBrain|Runtime") float StateSeconds=0.f;
 UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="HandBrain|Runtime",Replicated) FVector SlamCenter;
 UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="HandBrain|Runtime") FVector Home;
 UFUNCTION(BlueprintCallable,Category="HandBrain|Combat") void InterruptAttack(float Seconds=.6f);
 UFUNCTION(BlueprintCallable,Category="HandBrain|Combat") bool StartAttack(bool bHowl);
 /** Only the exposed mouth during Howl is a weak point. */
 UFUNCTION(BlueprintPure,Category="HandBrain|Combat") bool IsWeakpointHit(const FHitResult& Hit) const;
 UFUNCTION(BlueprintCallable,Category="HandBrain|Physics") static bool BuildPhysicsAsset(USkeletalMesh* InMesh,UPhysicsAsset* Asset);
 UFUNCTION(BlueprintCallable,Category="HandBrain|Physics") static UPhysicsAsset* CreatePhysicsAsset(USkeletalMesh* InMesh);
 UFUNCTION(BlueprintCallable,Category="HandBrain|Authoring") static bool ConfigureHandBrainLODs(USkeletalMesh* SourceMesh);
 UFUNCTION(BlueprintCallable,Category="HandBrain|Authoring") static bool PositiveSweepIsRight(USkeletalMesh* SourceMesh);
 UFUNCTION(BlueprintCallable,Category="HandBrain|Placement",meta=(WorldContext="WorldContextObject")) static bool FindVillageSpawn(UObject* WorldContextObject,FVector Origin,FRotator Facing,FVector& Location);
private:
 void SetState(EHandBrainState NewState); void DealSlam(); void DealHowl(); void EnterRagdoll();
 virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual bool IsNetRelevantFor(const AActor* RealViewer,const AActor* ViewTarget,const FVector& SrcLocation) const override;
 UPROPERTY(Replicated) double NetworkStateStarted=0.;
 // Sparse cue age for initial relevance or a temporarily unsynchronised clock.
 UPROPERTY(Replicated) uint16 AttackAgeMs=0;
 uint16 SeenAttackAge=0;
 double SampleReceivedAt=0.;
 float RemoteAttackTime();
 UFUNCTION() void OnRep_State();
 bool CanSee(const AActor* Actor,FVector Origin) const; FVector GroundPoint(FVector Point) const;
 bool CanSlamTarget(const APawn* Pawn) const;
 bool CanHowlTarget(const APawn* Pawn) const;
 bool IsSpecialAttack() const;
 EHandBrainState ChooseAttack(APawn* Victim) const;
 bool StartChosenAttack(APawn* Victim);
 void TickSpecialAttack();
 void SweepContacts(float Phase);
 bool PalmPoint(const APawn* Victim,FVector& Point,FVector& Up,bool bPredict=false) const;
 bool StampPalm();
 void ClosePalm(const FVector& Point);
 class UDynamicMeshComponent* SealSurface() const;
 void ResetSealSurface();
 void PoseSpecialAttack();
 void BeginSpectralEffects();
 void UpdateOrgans(EHandBrainState NewState);
 void SetGraspCrown(bool bActive);
 UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> GraspCrown;
 bool bSpecialOwnsUpdateRate=false;
 void PresentPalms();
 UPROPERTY(Replicated) FHandBrainCast AttackCast;
 UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> FirstPalm;
 UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> SecondPalm; // Legacy slot, never allocated.
 float SweepStepYaw = 0.f;
 TWeakObjectPtr<APawn> CastTarget;
 TSet<TWeakObjectPtr<APawn>> SpecialVictims;
 float SweepLeftSeconds=0.f,GraspLeftSeconds=0.f,LastSweep=-1.f;
 uint8 PalmEvents=0,SoundEvents=0,OrganMask=255;
 void ShowRing(UStaticMeshComponent* Ring,FVector Point,float Radius,FLinearColor Color,float Opacity);
 bool Dead() const { return State==EHandBrainState::Dying||State==EHandBrainState::Ragdoll; }
 UPROPERTY() TObjectPtr<UStaticMeshComponent> SlamRing;
 UPROPERTY() TObjectPtr<UStaticMeshComponent> HowlRing;
 UPROPERTY() TObjectPtr<UAudioComponent> Voice;
 UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> SlamMaterial; // Legacy slot, no melee telegraph.
 UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> HowlMaterial;
 TWeakObjectPtr<APawn> Target;
 float SlamLeft=0,HowlLeft=2.f,NextHowlTick=.5f,LostSeconds=0,StaggerSeconds=.6f,StepClock=0;
 bool bSlamConsumed=false;
 FVector LastImpulse=FVector::ZeroVector;
public:
 UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="HandBrain|Death") TObjectPtr<class UMonsterCorpseRagdollComponent> CorpseRagdoll;
};

namespace HandBrainSeal
{
 inline constexpr float Radius=150.f;
 inline constexpr float Warning=.50f;
 inline constexpr float Close=1.f; // Authored R9 contact frame.
 inline constexpr float Reveal=Close-Warning;
 inline constexpr float MaxLead=90.f; // Even at a sprint the current feet start inside.
 inline constexpr float Bind=.8f;
}
