#pragma once
#include "CoreMinimal.h"
#include "NurseZombie.h"
#include "MonsterAIContract.h"
#include "DarkHighPriestBoss.generated.h"

class UDynamicMeshComponent;
class UPointLightComponent;
class UArcaneGlassShieldComponent;
class UAudioComponent;
class UMaterialInterface;

UENUM()
enum class EChoirMove : uint8 { Rake, Sunder, Needle, Chorus, Thorns, Threads, Eclipse, Ward, None };

USTRUCT()
struct FChoirCast
{
    GENERATED_BODY()
    UPROPERTY() EChoirMove Move=EChoirMove::None;
    UPROPERTY() double Started=-1.;
    UPROPERTY() FVector_NetQuantize10 Origin=FVector::ZeroVector;
    UPROPERTY() FVector_NetQuantize10 Aim=FVector::ZeroVector;
    UPROPERTY() FVector_NetQuantize10 BoltEnd=FVector::ZeroVector;
    UPROPERTY() FVector_NetQuantize10 BoltSource=FVector::ZeroVector;
    UPROPERTY() float Yaw=0.f;
    UPROPERTY() float Stopped=-1.f;
    UPROPERTY() uint16 Serial=0;
    UPROPERTY() bool bLocked=false;
    UPROPERTY() TArray<FVector_NetQuantize10> Marks;
};

USTRUCT()
struct FChoirGlassHit
{
    GENERATED_BODY()
    UPROPERTY() FVector_NetQuantizeNormal Direction=FVector::ForwardVector;
    UPROPERTY() double At=-100.;
    UPROPERTY() uint16 Id=0;
    UPROPERTY() uint8 Strength=0;
};

USTRUCT()
struct FChoirWard
{
    GENERATED_BODY()
    UPROPERTY() float Remaining=0;
    UPROPERTY() float Maximum=0;
    UPROPERTY() double Until=0;
    UPROPERTY() double Hit=-100.;
    UPROPERTY() bool bShattered=false;
    UPROPERTY() TArray<FChoirGlassHit> Contacts;
};

/** The high priest uses the humanoid reaction and death pipeline plus the shared live-target pursuit contract. */
UCLASS()
class FPSGAME_API ADarkHighPriestBoss : public ANurseZombie, public IMonsterAIContract
{
    GENERATED_BODY()
    friend class UChoirCourtCommandlet;
    friend class APriestWireController;
public:
    ADarkHighPriestBoss(const FObjectInitializer& Init=FObjectInitializer::Get());
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Priest|Stats") float MagicAttack=152.f;
    static constexpr float SpawnHeight=161.f;
    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out,bool bVisuals);
    virtual void PreInitializeComponents() override;
    virtual void BeginPlay() override;
    virtual void Tick(float Dt) override;
    bool CanSingAt(const APawn* Victim) const;
    bool PrepareRite(APawn* Victim);
    float AbsorbMitigated(float Amount,const FDamageEvent& Event,AController* InstigatorController,AActor* SourceActor);
    static const TCHAR* VestigePath();
    bool WardVitals(float& HP,float& Max) const;
    UFUNCTION(BlueprintCallable,Category="Priest|Authoring")
    static bool BindChoirVestments(USkeletalMesh* BodyMesh,USkeletalMesh* SimulationSource);

    virtual bool IsMonsterDead() const override {return State==ENurseState::Dead || Health<=0;}
    virtual bool IsMonsterControlled() const override {return State==ENurseState::Stagger || IsMonsterKnockedDown();}
    virtual bool IsMonsterKnockedDown() const override;
    virtual bool IsMonsterBusy() const override {return bShowingEntry||State==ENurseState::Attack;}
    virtual bool CanMonsterAttack(APawn* P) const override {return CanSingAt(P);}
    virtual bool TryStartMonsterAttack(APawn* P) override;
    virtual bool GetMonsterVitals(float& HP,float& Max,FText& Name) const override;
    virtual float GetMonsterAggroRange() const override {return AggroRadius;}
    virtual float GetMonsterLeashRange() const override {return 5800.f;}
    virtual float GetMonsterStopRange() const override;
    virtual float GetMonsterVerticalTolerance() const override {return 170.f;}
    virtual bool HasMonsterCloseSight(APawn* P) const override;
    virtual float GetMonsterStopHoldGrace() const override {return AttackCooldownReady()?0.f:24.f;}
    virtual void FaceMonsterCombatTarget(APawn* TargetPawn,float Dt) override;
    virtual bool KeepPathOnMonsterAttackHandoff() const override {return false;}
    virtual bool OwnsMonsterReactionPresentation() const override {return false;}
    virtual FVector GetMonsterHome() const override {return SpawnPosition;}
    virtual void OnMonsterReachedHome() override;
    virtual void InterruptMonsterAttack(float Seconds) override {InterruptAttack(Seconds);}
    virtual void CancelMonsterAttack() override;
    virtual void InterruptAttack(float Seconds=.25f) override;
protected:
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual void StartStateAnimation(UAnimSequence* Clip,bool Loop) override;
    virtual void SetWalkAnimationRate(float Rate) override;
    virtual void SetAttackAnimationTime(float Seconds) override;
    virtual void ProcessAttackContact(float Previous,float Current) override;
    virtual void StartDeathPresentation() override;
    virtual bool UsesSharedHumanoidAudio() const override {return false;}
    virtual bool UsesSharedHumanoidAttackSound() const override {return false;}
private:
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> EntryClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> DeathClip;
    UPROPERTY(Transient) TArray<TObjectPtr<UAnimSequence>> Moves;
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> Glow;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> Bounce;
    UPROPERTY(Transient) TObjectPtr<UArcaneGlassShieldComponent> WardGlass;
    void UpdateWardGlass();
    void ClearWardGlass();
    uint16 GlassSequence=0,SeenGlassSequence=0;
    double GlassEpoch=-1.;
    bool bGlassVisible=false;
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> Ink;
    UPROPERTY(Transient) TArray<TObjectPtr<USoundBase>> RiteSounds;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> EntryVoice;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> RiteVoice;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> BreakVoice;
    void StartRiteSound(float Position);
    void StopRiteSound();
    double LastSoundStart=-1.;
    uint16 LastSoundSerial=0;
    bool bRiteSoundActive=false;
    UPROPERTY(ReplicatedUsing=OnRep_RevealedAt) double RevealedAt=-1.;
    UPROPERTY(ReplicatedUsing=OnRep_Dismount) double DismountAt=-1.;
    UFUNCTION() void OnRep_RevealedAt();
    UFUNCTION() void OnRep_Dismount();
    void TryPresentEntry();
    void FinishEntry();
    bool bEntryConsumed=false;
    bool bDismountPresented=false;
    bool bHasPresentedRite=false;
    uint16 PresentedSerial=0;
    double PresentedStart=-1.;
    void PresentRemoteRite();
    UPROPERTY(ReplicatedUsing=OnRep_Rite) FChoirCast Rite;
    // Authority only. The perception blackboard can change while a telegraph is in flight.
    TWeakObjectPtr<APawn> RiteTarget;
    UPROPERTY(Replicated) FChoirWard Shield;
    UFUNCTION() void OnRep_Rite();
    double Next[8]={};
    double NextBasic=0, NextSpecial=0;
    int32 MeleeCount=0, BasicCount=0, SpecialCount=0;
    EChoirMove Last=EChoirMove::None;
    EChoirMove Pick(const APawn* Victim) const;
    bool BeginRite(EChoirMove Move,APawn* Victim);
    void UpdateAim(APawn* PawnTarget,float AgeInSeconds,float Dt);
    void ClearRite();
    void DrawRite(float Time);
    void ShedEmbers(float Time);
    void BindFX();
    void HideFX();
    bool HasAfterglow() const;
    FVector Emitter(float Seconds,int32 Track) const;
    FVector Spike(int32 Index) const;
    FVector BeamEnd(int32 Index,bool Second=false) const;
    FVector FloorAt(const FVector& Position) const;
    double Now() const;
    double Age() const;
    float FxTime=-1.f;
    TMap<TWeakObjectPtr<APawn>,uint16> Hits;
    bool bShowingEntry=false;
#if WITH_EDITOR
    EChoirMove ReviewMove=EChoirMove::None;
    FVector ReviewEye=FVector::ZeroVector;
    uint32 PresentedRiteVoices=0;
    uint32 PresentedBreaks=0;
    uint32 PresentedRipples=0;
    uint32 ReviewTriangles=0;
    bool bMeasureFX=false;
    double MeasuredFXMs=0.;
#endif
    TSharedPtr<struct FChoirDrift> DriftFX;
};
