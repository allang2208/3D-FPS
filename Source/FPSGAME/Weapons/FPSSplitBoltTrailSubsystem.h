#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "FPSSplitBoltTrailSubsystem.generated.h"

class AActor;
class UInstancedStaticMeshComponent;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class UStaticMesh;
class UPointLightComponent;
class USoundAttenuation;
class USoundBase;
class USoundConcurrency;
struct FStreamableHandle;

/** Cosmetic world-owned pooled electric-blue curved trajectory renderer for M1911 Split-Bolt.
 *  Zero damage/targeting logic; completely inactive on Dedicated Server. */
UCLASS()
class FPSGAME_API UFPSSplitBoltTrailSubsystem : public UTickableWorldSubsystem
{
    GENERATED_BODY()
public:
    /** Muzzle launch blue flash + sharp 1P 2D / 3P 3D spatial departure audio (local or replicated). */
    void SpawnLaunchFlash(const FVector& Muzzle, const FVector& Direction, AActor* Shooter = nullptr);

    /** Live substep streaming used on Standalone / Listen Host while the authoritative round flies. */
    void PushLiveSegment(UObject* Source, int32 TrailId, const FVector& Start, const FVector& End);
    void FinishLiveTrail(UObject* Source, int32 TrailId, const FVector& ImpactPoint, const FVector& ImpactNormal, bool bHitTarget);

    // High-rate Pulse rounds reuse the ribbon pool but have their own impact FX.
    bool CanDrawPulse() const;
    void EndPulse(UObject* Source,int32 TrailId);

    /** Compact curved polyline replay for Remote Clients (Listen Host skips duplicates by TrailId). */
    void PlayReplicatedArc(UObject* Source, int32 TrailId, const TArray<FVector>& Points,
        const FVector& ImpactNormal, bool bHitTarget, float FlightSpeedCM);

    /** Impact burst of electric-blue flares & sparks. */
    void SpawnBurst(const FVector& Point, const FVector& Normal, bool bHitTarget);

    virtual void OnWorldBeginPlay(UWorld& World) override;
    virtual void Tick(float DeltaTime) override;
    virtual bool IsTickable() const override { return bReady && bActive; }
    virtual TStatId GetStatId() const override;
    virtual void Deinitialize() override;

protected:
    virtual bool DoesSupportWorldType(EWorldType::Type Type) const override;

private:
    static constexpr int32 SegmentCount = 512;
    static constexpr int32 SparkCount = 128;
    static constexpr int32 FlareCount = 48;
    static constexpr int32 ReplayCount = 32;
    static constexpr int32 LiveRecordCount = 64;

    enum { CoreGroup, HaloGroup, SparkGroup, FlareGroup, GroupCount };

    struct FSegment
    {
        TWeakObjectPtr<UObject> Source;
        int32 TrailId = INDEX_NONE;
        FVector Start = FVector::ZeroVector;
        FVector End = FVector::ZeroVector;
        double Born = 0.;
        double Ended = 0.;
        float SeqFraction = 0.f;
        bool Active = false;
        bool Finished = false;
        bool bPulse = false;
    };

    struct FMote
    {
        FVector Origin = FVector::ZeroVector;
        FVector Velocity = FVector::ZeroVector;
        FVector Size = FVector::OneVector;
        FRotator Rotation = FRotator::ZeroRotator;
        FRotator Spin = FRotator::ZeroRotator;
        double Born = 0.;
        float Life = 0.f;
        float Strength = 1.f;
        bool Active = false;
    };

    struct FReplayArc
    {
        TWeakObjectPtr<UObject> Source;
        int32 TrailId = INDEX_NONE;
        TArray<FVector> Points;
        FVector ImpactNormal = FVector::UpVector;
        double StartTime = 0.;
        float Duration = 0.08f;
        int32 NextSegment = 0;
        bool bHitTarget = false;
        bool Active = false;
    };

    struct FLiveRecord
    {
        TWeakObjectPtr<UObject> Source;
        int32 TrailId = INDEX_NONE;
        double RecordedAt = -100.;
    };

    struct FPulse
    {
        FVector Position = FVector::ZeroVector;
        double Born = -100.;
        float Strength = 0.f;
    };

    // Keep pools heap-backed so UPROPERTY soft references stay well within uint16 STRUCT_OFFSET.
    TArray<FSegment> Segments;
    TArray<FMote> Sparks;
    TArray<FMote> Flares;
    TArray<FReplayArc> Replays;
    TArray<FLiveRecord> LiveRecords;
    FPulse Pulses[2];

    int32 NextSegmentCursor = 0;
    int32 NextLiveRecord = 0;
    int32 LastLaunchVariant = INDEX_NONE;
    TArray<FTransform> Transforms[GroupCount];
    bool Dirty[GroupCount] = {};
    bool bReady = false;
    bool bActive = false;
    FRandomStream Random{ 20261227 };
    TSharedPtr<FStreamableHandle> AssetLoad;

    void Prepare();
    void Hide(int32 Group, int32 Index);
    void Write(int32 Group, int32 Index, const FTransform& Transform, float Alpha, float Length = 0.f, float Age = 0.f);
    int32 AllocSegmentSlot();
    void RecordLiveTrail(UObject* Source, int32 TrailId, double Now);
    bool WasRenderedLive(UObject* Source, int32 TrailId, double Now) const;
    int32 MoteSlot(const FMote* Pool, int32 Count) const;
    void SpawnMote(bool bSpark, const FVector& Point, const FVector& Velocity, float Scale, float Life, float Strength);
    void AddInternalSegment(UObject* Source, int32 TrailId, const FVector& Start, const FVector& End, float SeqFraction, double Now);
    void MarkTrailFinished(UObject* Source, int32 TrailId, double Now, bool bPulse=false);
    void PlayLaunchAudio(const FVector& Muzzle, AActor* Shooter);

    UPROPERTY(Transient) TArray<TObjectPtr<UInstancedStaticMeshComponent>> Renderers;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> Materials;
    UPROPERTY(Transient) TArray<TObjectPtr<UPointLightComponent>> Lights;

    // Reuses proven zero-error beam/shard materials & primitives (+0 MB VRAM).
    UPROPERTY() TSoftObjectPtr<UMaterialInterface> MaterialAsset{ FSoftObjectPath(TEXT("/Game/Weapons/ShatterVFX20260930/M_ShatterVioletV1.M_ShatterVioletV1")) };
    UPROPERTY() TSoftObjectPtr<UStaticMesh> CrystalAsset{ FSoftObjectPath(TEXT("/Game/Weapons/ShatterVFX20260930/SM_ShatterCrystal.SM_ShatterCrystal")) };
    UPROPERTY() TSoftObjectPtr<UStaticMesh> CylinderAsset{ FSoftObjectPath(TEXT("/Engine/BasicShapes/Cylinder.Cylinder")) };
    UPROPERTY() TSoftObjectPtr<UStaticMesh> PlaneAsset{ FSoftObjectPath(TEXT("/Engine/BasicShapes/Plane.Plane")) };

    // Approved Candidate A (SplitArc Needle) 3 anti-fatigue 1P Stereo / 3P Spatial Mono masters.
    UPROPERTY() TSoftObjectPtr<USoundBase> LaunchSoundLocal0{ FSoftObjectPath(TEXT("/Game/Weapons/M1911/SplitBolt_20261227/Audio/SW_SB2_HomingLaunch_01.SW_SB2_HomingLaunch_01")) };
    UPROPERTY() TSoftObjectPtr<USoundBase> LaunchSoundLocal1{ FSoftObjectPath(TEXT("/Game/Weapons/M1911/SplitBolt_20261227/Audio/SW_SB2_HomingLaunch_02.SW_SB2_HomingLaunch_02")) };
    UPROPERTY() TSoftObjectPtr<USoundBase> LaunchSoundLocal2{ FSoftObjectPath(TEXT("/Game/Weapons/M1911/SplitBolt_20261227/Audio/SW_SB2_HomingLaunch_03.SW_SB2_HomingLaunch_03")) };
    UPROPERTY() TSoftObjectPtr<USoundBase> LaunchSoundWorld0{ FSoftObjectPath(TEXT("/Game/Weapons/M1911/SplitBolt_20261227/Audio/SW_SB2_HomingLaunch_01_3D.SW_SB2_HomingLaunch_01_3D")) };
    UPROPERTY() TSoftObjectPtr<USoundBase> LaunchSoundWorld1{ FSoftObjectPath(TEXT("/Game/Weapons/M1911/SplitBolt_20261227/Audio/SW_SB2_HomingLaunch_02_3D.SW_SB2_HomingLaunch_02_3D")) };
    UPROPERTY() TSoftObjectPtr<USoundBase> LaunchSoundWorld2{ FSoftObjectPath(TEXT("/Game/Weapons/M1911/SplitBolt_20261227/Audio/SW_SB2_HomingLaunch_03_3D.SW_SB2_HomingLaunch_03_3D")) };
    UPROPERTY() TSoftObjectPtr<USoundAttenuation> LaunchAttenuation{ FSoftObjectPath(TEXT("/Game/Weapons/M1911/SplitBolt_20261227/Audio/ATT_SB2_HomingLaunch.ATT_SB2_HomingLaunch")) };
    UPROPERTY() TSoftObjectPtr<USoundConcurrency> LaunchLocalConcurrency{ FSoftObjectPath(TEXT("/Game/Weapons/M1911/SplitBolt_20261227/Audio/CON_SB2_HomingLaunch_Local.CON_SB2_HomingLaunch_Local")) };
    UPROPERTY() TSoftObjectPtr<USoundConcurrency> LaunchWorldConcurrency{ FSoftObjectPath(TEXT("/Game/Weapons/M1911/SplitBolt_20261227/Audio/CON_SB2_HomingLaunch_World.CON_SB2_HomingLaunch_World")) };
};
