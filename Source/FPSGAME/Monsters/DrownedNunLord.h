#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "MonsterAIContract.h"
#include "MonsterCoreStats.h"
#include "DrownedNunLord.generated.h"

class UMonsterCombatComponent;
class UMonsterCorpseRagdollComponent;
class UDNWaterSurface;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UDNWaterData;
class UAnimSequence;
class USoundAttenuation;
class USoundBase;
class UAudioComponent;
struct FStreamableHandle;

UENUM()
enum class EDNAction : uint8 { Idle, Move, Hit, Stun, Push, Death, Drive, Crescent, Votive, Volley };

USTRUCT()
struct FDNMotion
{
    GENERATED_BODY()
    UPROPERTY() EDNAction Action=EDNAction::Idle;
    UPROPERTY() uint16 Serial=0;
    UPROPERTY() double Start=0.;
    UPROPERTY() uint32 ElapsedMs=0;
    UPROPERTY() float Yaw=0;
    UPROPERTY() FVector_NetQuantize10 Origin=FVector::ZeroVector;
    // Distance to the first solid obstruction on each radial ray, in cm.
    UPROPERTY() TArray<uint16> Limits;
    // Height deltas from the caster's feet, recorded at the nine pressure stations.
    UPROPERTY() TArray<int16> Bed;
};

USTRUCT()
struct FDNFlight
{
    GENERATED_BODY()
    UPROPERTY() uint16 Serial=0;
    UPROPERTY() uint8 Shot=0;
    UPROPERTY() double At=0.;
    UPROPERTY() FVector_NetQuantize10 Origin=FVector::ZeroVector;
    UPROPERTY() FVector_NetQuantizeNormal Direction=FVector::ForwardVector;
    UPROPERTY() float EndDistance=0;
    UPROPERTY() bool bStopped=false;
};

USTRUCT()
struct FDNWardBurst
{
    GENERATED_BODY()
    UPROPERTY() double At=-100.;
    UPROPERTY() FVector_NetQuantize10 Origin=FVector::ZeroVector;
    UPROPERTY() FVector_NetQuantizeNormal BreakDir=FVector::ForwardVector;
    UPROPERTY() TArray<uint16> Limits;
    UPROPERTY() TArray<int16> Beds;
};

UCLASS(Blueprintable,Placeable)
class FPSGAME_API ADrownedNunLord : public ACharacter, public IMonsterAIContract
{
    GENERATED_BODY()
public:
    ADrownedNunLord(const FObjectInitializer& Init=FObjectInitializer::Get());
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void Tick(float Dt) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual float TakeDamage(float Amount,const FDamageEvent& Event,AController* Source,AActor* Causer) override;
    virtual void LaunchCharacter(FVector Velocity,bool bXYOverride,bool bZOverride) override;
    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out,bool bIncludeVisuals=true);
    UFUNCTION(BlueprintCallable,Category="DrownedNun|Authoring")
    static bool PrepareNunPhysics(USkeletalMesh* BodyMesh,USkeletalMesh* SimulationSource);
    UFUNCTION(BlueprintCallable,Category="DrownedNun|Authoring")
    static UDNWaterData* PrepareNunWater(const FString& FileName);

    UPROPERTY(EditAnywhere,Category="Combat") int32 Level=12;
    UPROPERTY(EditAnywhere,Category="Combat") EMonsterRank Rank=EMonsterRank::Lord;
    UPROPERTY(EditAnywhere,Category="Combat",Replicated) float MaxHealth=8400.f;
    UPROPERTY(VisibleAnywhere,Category="Combat",Replicated) float Health=8400.f;
    UPROPERTY(EditAnywhere,Category="Combat") int32 ExperienceReward=1000;
    UPROPERTY(EditAnywhere,Category="Combat") float PhysicalAttack=144.f;
    UPROPERTY(EditAnywhere,Category="Combat") float MagicAttack=122.f;
    UPROPERTY(EditAnywhere,Category="Combat") float DriveDamageMultiplier=1.20f;
    UPROPERTY(EditAnywhere,Category="Combat") float CrescentDamageMultiplier=1.05f;
    UPROPERTY(EditAnywhere,Category="Combat") float VotiveDamageMultiplier=1.25f;
    UPROPERTY(EditAnywhere,Category="Combat") float LanceDamageMultiplier=0.50f;
    UPROPERTY(EditAnywhere,Category="Combat") float LanceFinisherDamageMultiplier=0.65f;
    UPROPERTY(EditAnywhere,Category="Combat") float CastRange=1100.f;
    UPROPERTY(EditAnywhere,Category="Combat") float WalkSpeed=84.f;
    UPROPERTY(EditAnywhere,Category="Combat",meta=(ClampMin="0")) float CrescentCooldown=6.f;
    UPROPERTY(EditAnywhere,Category="Combat",meta=(ClampMin="0")) float VotiveCooldown=9.f;
    UPROPERTY(EditAnywhere,Category="Combat",Replicated,meta=(ClampMin="1")) float WardCapacity=1350.f;
    UPROPERTY(EditAnywhere,Category="Combat",meta=(ClampMin="0")) float WardBurstDamageMultiplier=1.10f;
    UPROPERTY(VisibleAnywhere,Category="Combat",ReplicatedUsing=OnRep_WardHealth) float WardHealth=0.f;
    UPROPERTY(EditAnywhere,Category="Combat") float CorpseSeconds=25.f;
    UPROPERTY(VisibleAnywhere,Category="Combat") TObjectPtr<UMonsterCombatComponent> Combat;
    virtual bool IsMonsterDead() const override {return Health<=0.f||Motion.Action==EDNAction::Death;}
    virtual bool IsMonsterControlled() const override;
    virtual bool IsMonsterBusy() const override;
    virtual bool IsMonsterKnockedDown() const override {return false;}
    virtual bool TryStartMonsterKnockdown(APawn* Attacker,const FVector& Launch,float Seconds) override;
    void GroundedPush();
    float CurrentAttackPush() const { return AuthoredPush; }
    void ObserveGunContact(APawn* Shooter,uint32 Sequence,double At);
    bool IsWardActive() const;
    bool ClipWard(FHitResult& Hit,const FVector& Start,const FVector& End,double Stamp,bool bRewind);
    bool IsWardSurface(const FHitResult& Hit) const;
    void AbsorbBullet(APawn* Shooter,const FHitResult& Hit,float Damage);
    bool GetWardVitals(float& Out,float& Max) const;
    void OnDeathRagdollStarted();
    void RelaxDeathGarmentPose(struct FPoseSnapshot& Pose);
    bool SettleDeathDrape();
    virtual bool GetMonsterVitals(float& Current,float& Max,FText& Name) const override;
    virtual void SetMonsterTarget(APawn* Pawn) override {Target=Pawn;}
    virtual bool CanMonsterAttack(APawn* Pawn) const override;
    virtual bool TryStartMonsterAttack(APawn* Pawn) override;
    virtual void SetMonsterLocomotion(bool bMoving,bool bReturning) override;
    virtual float GetMonsterAggroRange() const override {return 2350.f;}
    virtual float GetMonsterLeashRange() const override {return 3600.f;}
    virtual float GetMonsterStopRange() const override;
    virtual float GetMonsterVerticalTolerance() const override {return 205.f;}
    virtual FVector GetMonsterHome() const override {return Home;}
    virtual void OnMonsterReachedHome() override;
    virtual void InterruptMonsterAttack(float Seconds) override;
    virtual void FinishMonsterHitReaction() override;
    virtual void CancelMonsterAttack() override;
    virtual void FaceMonsterCombatTarget(APawn* Pawn,float Dt) override;
    virtual bool KeepPathOnMonsterAttackHandoff() const override {return false;}
    virtual bool HasMonsterCloseSight(APawn* Pawn) const override;
private:
    UPROPERTY(ReplicatedUsing=OnRep_Motion) FDNMotion Motion;
    UPROPERTY(Replicated) TArray<FDNFlight> Flights;
    UFUNCTION() void OnRep_Motion();
    UFUNCTION(NetMulticast,Reliable) void MulticastContact(FVector_NetQuantize10 At,bool bFlesh);
    UPROPERTY(Transient) TArray<TObjectPtr<UAnimSequence>> Clips;
    UPROPERTY(Transient) TMap<FName,TObjectPtr<USoundBase>> Waves;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> Attenuation;
    UPROPERTY(Transient) TArray<TObjectPtr<UAudioComponent>> Voices;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UDNWaterSurface> Water;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> BowlOptics;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UMonsterCorpseRagdollComponent> Corpse;
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Bolts;
    TSharedPtr<FStreamableHandle> Loading;
    FVector Home=FVector::ZeroVector;
    TWeakObjectPtr<APawn> Target,Locked;
    TSet<TWeakObjectPtr<AActor>> HitSet;
    double UnlockAt=0.,SampleAt=-1.,NextArc=0.,NextFont=0.;
    float LastAge=0.f,PresentedAge=0.f,AudioAge=-.001f,ClothProbe=0.f,Travelled[3]={};
    UPROPERTY(ReplicatedUsing=OnRep_Ward) double WardStart=-100.;
    UFUNCTION() void OnRep_Ward();
    UFUNCTION() void OnRep_WardHealth();
    UPROPERTY(ReplicatedUsing=OnRep_Burst) FDNWardBurst Burst;
    UFUNCTION() void OnRep_Burst();
    UPROPERTY(VisibleAnywhere) TObjectPtr<UDNWaterSurface> BurstWater;
    TSet<TWeakObjectPtr<AActor>> BurstVictims;
    float LastWaveRadius=-1.f;
    bool bWaveLive=false;
    friend class UDNWaterSurface;
#if WITH_EDITOR
    friend class ABriarWireMode;
    friend class ABriarWireController;
#endif
    FTimerHandle DrapeTimer;
    void ApplyDeathClothRelaxation(bool bResetAndTeleport);
    void FinishDeathDrape();
    void BeginBurst();
    void AdvanceBurst();
    UFUNCTION(NetMulticast,Unreliable) void MulticastWardContact(APawn* Shooter,FVector_NetQuantize10 Point,FVector_NetQuantizeNormal Radial,double At,float Absorbed);
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Ward;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UInstancedStaticMeshComponent> WardSplashISM;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> WardOptics;
    struct FWardDroplet
    {
        FVector WorldPos=FVector::ZeroVector;
        FVector Vel=FVector::ZeroVector;
        FRotator Rot=FRotator::ZeroRotator;
        FRotator AngVel=FRotator::ZeroRotator;
        FVector BaseScale=FVector::OneVector;
        float Age=0.f;
        float Life=.75f;
        bool bBounced=false;
        bool bActive=false;
    };
    struct FPressure
    {
        double Previous=-100.,Last=-100.;
        uint32 Sequence=0;
    };
    struct FWardSample { double At; FVector Center; };
    TMap<TWeakObjectPtr<APawn>,FPressure> Pressure;
    TArray<FWardSample> WardHistory;
    TArray<FWardDroplet> WardDroplets;
    float AuthoredPush=0.f;
    float WardBreakBurstRemaining=0.f;
    float LastWardScaleMult=-1.f;
    float LastWardRatio=-1.f;
    float LastWardDamageRatio=-1.f;
    float LastWardBreakFlash=-1.f;
    FVector LastWardHitRadial=FVector::ForwardVector;
    int32 RippleSlot=0;
    int32 NextDropletSlot=0;
    int32 ActiveDropletCount=0;
    double LastSplash=-100.;
    double LastWardNonBulletRpc=-100.;
    bool bWardRegistered=false;
    void UpdateWard(float Dt=0.f);
    void ResetWard();
    void TriggerWardBreakVisualLocal();
    void SpawnWardDropletsLocal(const FVector& RadialDir,bool bFullBreak);
    void TickWardDropletsLocal(float Dt);
    void ClearWardDropletsLocal();
    float DriveReach(APawn* Enemy) const;
    uint16 Presented=0;
    bool bLoaded=false,bPresented=false,bDrape=false,bContact=false;
    double Clock() const;
    bool Casting() const {return Motion.Action>=EDNAction::Drive;}
    void Enter(EDNAction Action);
    void AssetsReady();
    void Present(float Dt);
    void Audio(float From,float Until,float Length,bool bLoop);
    void PlayCue(FName Id,FVector At,float Gain,float Offset,bool bFollow);
    bool Choose(APawn* Enemy,EDNAction& Selected) const;
    bool Visible(APawn* Victim,const FVector& From,const FVector& To) const;
    void StepAttack(float From,float To);
    void ResolveArea(float From,float To);
    void Shoot(int32 Index);
    void StepFlights();
    void ShowFlights();
    bool Hurt(APawn* Victim,float Damage,const FVector& Start,const FVector& Impact,bool bMelee,float Push);
    void CaptureLimits();
    FVector WorldPoint(const FVector& Offset) const;
};
