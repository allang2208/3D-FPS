#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "../Skills/ColdSteelSkillTypes.h"
#include "FPSBallisticsComponent.generated.h"
class UFPSWeaponFXComponent;
class USoundBase;
struct FColdSteelItem;
struct FColdSteelShotEffects;
struct FAstralStagedSpread
{
    bool bEnabled = false;
    FVector SpreadDir = FVector::ZeroVector;
    float StartCM = 5000.f;
    float LinearRate = 0.0045f;
    float QuadRate = 0.0035f;
};
struct FSplitBoltHomingState
{
    bool bEnabled = false;
    bool bLockLost = false;
    bool bReacquiredOnce = false;
    int32 TrailId = INDEX_NONE;
    TWeakObjectPtr<UObject> TrailSource;
    TWeakObjectPtr<AActor> Target;
    FVector LaunchMuzzle = FVector::ZeroVector;
    FVector LastWeakpoint = FVector::ZeroVector;
    FVector ArcNormal = FVector::UpVector;
    float ArcPeakCM = 0.f;
    float EstChordDistCM = 1000.f;
    float MinDistToTargetCM = 1e9f;
    TArray<FVector> RecordedPath;
};
struct FFPSFlyingRound
{
    FVector Position,Direction,LaunchOrigin;
    FVector TracerMuzzle=FVector::ZeroVector;
    FAstralStagedSpread AstralSpread;
    FSplitBoltHomingState SplitBoltHoming;
    float Speed=0,Remaining=0,Damage=0;
    float TraveledCM=0,EffectiveRangeCM=0;
    double Timestamp=0;
    // Stable per-round identity: the weapon FX keeps one tracer streak per Id and
    // refreshes it in place, instead of spawning a new one-frame segment each tick.
    int32 Id=INDEX_NONE;
    // Tracer pacing (fps.Tracer.Every): only every Nth round carries a streak, so a burst
    // reads as spaced tracers instead of one solid tube of light (real belts load one
    // tracer every fifth round). Presentation only — damage and the trace are untouched.
    bool bShowTracer=true;
    // A later shot on the same component must not change the feedback of this round.
    TWeakObjectPtr<USoundBase> HeadshotCue;
    // 汇聚附魔：本发是整匣聚合弹，曳光走加粗纯白 + 螺旋环绕的表现分支。
    bool bConverged=false;
    bool bCosmeticOnly=false;
    // Hostile playback can select a visual without setting any player damage flags.
    bool bHostileFerroPulse=false;
    bool bRiverEntryPlayed=false;
    int32 Piercing=0,Poison=0;
    float TurretWeakpointCritMultiplier=1.f;
    FColdSteelSkillShot Training;
    TWeakObjectPtr<AActor> RicochetTarget;
    bool bShatterFromKill=false;
    FVector RoseAimOffset=FVector::ZeroVector;
    TArray<TWeakObjectPtr<AActor>> HitActors;
};
/** Straight swept projectiles, matching the source Godot zero-gravity fire path. */
UCLASS()
class FPSGAME_API UFPSBallisticsComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UFPSBallisticsComponent();
    void Launch(FVector Start,FVector Direction,float SpeedCM,float RangeCM,float Damage,UFPSWeaponFXComponent* FX,USoundBase* Headshot,float EffectiveRangeCM=0,const FColdSteelItem* ShotItem=nullptr,bool bConverged=false,bool bCosmeticOnly=false,uint32 FireSequence=0,int32 FiredRounds=1,int32 BonusPiercing=0,float TurretWeakpointCritMultiplier=1.f,bool bShowStandardTracer=true,const FColdSteelSkillShot* PrecomputedTraining=nullptr,const FColdSteelShotEffects* PrecomputedEffects=nullptr,const FAstralStagedSpread* AstralSpread=nullptr,const FSplitBoltHomingState* SplitBoltHoming=nullptr);
    static float ScaledBulletSpeed(float SpeedCM);
    /** FlightSpeed is resolved by the server once per shot. Remote copies only draw the round. */
    void LaunchHostile(FVector Start,FVector Direction,float FlightSpeed,float RangeCM,float EffectiveRange,float Damage,
        float CriticalRoll,APawn* MissedTarget,UFPSWeaponFXComponent* TracerFX,const FVector& VisualMuzzle);
    static bool IsShatterEnemy(AActor* Target,AActor* Shooter);
    /** Enqueue children outside the active round array; no recursive Launch/JSON reads. */
    void QueueShatter(const FHitResult& Hit,const FColdSteelSkillShot& Shot,const FWeaponDamageResult& Receipt);
    void QueueRoseLine(const FHitResult& Hit,const FColdSteelSkillShot& Shot,const FWeaponDamageResult& Receipt,
        const FFPSFlyingRound* Previous=nullptr);
    virtual void TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Fn) override;
    int32 ActiveCount()const{return Rounds.Num();}
    USoundBase* GetBoundHeadshotSound() const { return HeadshotSound.Get(); }
    int32 ImpactCount=0;
    FVector LastLaunchStart=FVector::ZeroVector;
    FVector LastImpactPoint=FVector::ZeroVector;
private:
    friend class UShotgunAttachmentAuditCommandlet;
    friend class AShotgunWireAuditController;
    friend class AShotgunWireAuditGameMode;
    TArray<FFPSFlyingRound> Rounds;
    TArray<FFPSFlyingRound> PendingShatterRounds;
    bool bTickingRounds=false;
    int32 NextRoundId=0;
    // Per-weapon shot counter for fps.Tracer.Every (presentation pacing only).
    int32 TracerRoundCounter=0;
    UPROPERTY(Transient) TObjectPtr<UFPSWeaponFXComponent> WeaponFX;
    UPROPERTY(Transient) TObjectPtr<USoundBase> HeadshotSound;
};
