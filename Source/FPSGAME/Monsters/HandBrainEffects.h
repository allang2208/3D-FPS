#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Engine/DataAsset.h"
#include "HandBrainEffects.generated.h"

class AHandBrainMonster;
class UAnimSequence;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class USkeletalMesh;
class UStaticMesh;
class UInstancedStaticMeshComponent;
class UStaticMeshComponent;
class USkeletalMeshComponent;
class UCameraComponent;
class UHandBrainEffects;
struct FMinimalViewInfo;

// Baked from the selected R9 take. Distances are camera-local centimetres,
// not world locations. All samples are presentation data, never replicated.
USTRUCT(BlueprintType)
struct FPSGAME_API FHandBrainEyePose
{
    GENERATED_BODY()
    UPROPERTY(EditAnywhere, Category="Grip") FVector Offset = FVector::ZeroVector;
    UPROPERTY(EditAnywhere, Category="Grip") FRotator Angles = FRotator::ZeroRotator;
    UPROPERTY(EditAnywhere, Category="Grip") float Curl = 0.f;
    UPROPERTY(EditAnywhere, Category="Grip") float Alpha = 0.f;
    UPROPERTY(EditAnywhere, Category="Grip") float Flash = 0.f;
};

USTRUCT(BlueprintType)
struct FPSGAME_API FHandBrainEyeFrame
{
    GENERATED_BODY()
    UPROPERTY(EditAnywhere, Category="Grip") FHandBrainEyePose Left;
    UPROPERTY(EditAnywhere, Category="Grip") FHandBrainEyePose Right;
    UPROPERTY(EditAnywhere, Category="Grip") FVector Pull = FVector::ZeroVector;
    UPROPERTY(EditAnywhere, Category="Grip") FRotator Tilt = FRotator::ZeroRotator;
    UPROPERTY(EditAnywhere, Category="Grip") float VerticalFov = 75.f;
    UPROPERTY(EditAnywhere, Category="Grip") float Shade = 0.f;
    UPROPERTY(EditAnywhere, Category="Grip") float Kick = 0.f;
};

UCLASS(BlueprintType)
class FPSGAME_API UHandBrainEffectSet : public UDataAsset
{
    GENERATED_BODY()
public:
    UPROPERTY(EditAnywhere,Category="Spectral") TObjectPtr<USkeletalMesh> Hand;
    UPROPERTY(EditAnywhere,Category="Spectral") TObjectPtr<UAnimSequence> Curl;
    UPROPERTY(EditAnywhere,Category="Spectral") TObjectPtr<UAnimSequence> ViewGrip;
    UPROPERTY(EditAnywhere,Category="Spectral") TArray<FHandBrainEyeFrame> GripFrames;
    UPROPERTY(EditAnywhere,Category="Spectral") TArray<FHandBrainEyeFrame> EscapeFrames;
    bool SampleGrip(float Seconds,FHandBrainEyeFrame& Frame,bool Escaping=false) const;
    UPROPERTY(EditAnywhere,Category="Spectral") TObjectPtr<UMaterialInterface> Apparition;
    UPROPERTY(EditAnywhere,Category="Spectral") TObjectPtr<UMaterialInterface> Fingers;
    UPROPERTY(EditAnywhere,Category="Spectral") TObjectPtr<UMaterialInterface> Pulse;
    UPROPERTY(EditAnywhere,Category="Spectral") TObjectPtr<UMaterialInterface> Wind;
    UPROPERTY(EditAnywhere,Category="Spectral") TObjectPtr<UMaterialInterface> Dust;
    UPROPERTY(EditAnywhere,Category="Spectral") TObjectPtr<UMaterialInterface> Chip;
    UPROPERTY(EditAnywhere,Category="Spectral") TObjectPtr<UStaticMesh> Plane;
    UPROPERTY(EditAnywhere,Category="Spectral") TObjectPtr<UStaticMesh> Pebble;
};

/** A per-local-pawn camera layer. Does not own input or the gameplay status. */
UCLASS(Transient)
class FPSGAME_API UHandBrainEyeView : public UActorComponent
{
    GENERATED_BODY()
public:
    static bool Eligible(const APawn* Pawn);
    void Restore();
    void Mount(UCameraComponent& Camera,float Scale,float Ads);
    void Overlay(FMinimalViewInfo& View) const;
    void Clear(UHandBrainEffects* Sender);
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
private:
    friend class UHandBrainEffects;
    friend class AHandBrainWireController;
    friend class UHandBrainSealAuditCommandlet;
    TWeakObjectPtr<UHandBrainEffects> Source;
    TWeakObjectPtr<UCameraComponent> Mounted;
    FTransform Before,After;
    FHandBrainEyeFrame Sample;
    float Weight=0.f;
    float AppliedKick=0.f;
    bool Confirmed=false;
    bool Ready=false;
    void ApplyMount(UCameraComponent& Camera,float Scale,float Ads);
};

/** Source ownership for the existing bind clock. Only the pawn owner needs
 * the extra movement gate; authority owns expiry and cleanse. */
UCLASS()
class FPSGAME_API UHandBrainGripLease : public UActorComponent
{
    GENERATED_BODY()
public:
    TWeakObjectPtr<AHandBrainMonster> Source;
    double Started=-1., OtherUntil=0.;
    UPROPERTY(ReplicatedUsing=OnRep_EndAt) double EndAt=0.;
    UPROPERTY(Replicated) float GrantedSeconds=0.f;
    UFUNCTION() void OnRep_EndAt();
    double LocalEndAt=0.;
    static double LocalBindEnd(const AActor* Victim,double RemoteEnd,double DefaultEnd);
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Out) const override;
    static bool Restrains(const AActor* Victim);
    void Release();
    bool Active() const;
    static void RememberOther(AActor* Victim,float Seconds);
    static void Advance(AActor* Victim,float& Remaining,float Delta);
};

/** Client visuals evaluated from the replicated cast and a camera, no hit queries. */
UCLASS()
class FPSGAME_API UHandBrainEffects : public UActorComponent
{
    GENERATED_BODY()
public:
    UHandBrainEffects();
    virtual void TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Function) override;
    void ResetEffects();
    void DrawAttack(const FVector& Eye,const FRotator& Aim,float VerticalFOV,float Aspect,
                    APawn* Viewer,bool Review=false,bool LocalTarget=false,int32 HitMask=0);
    void ReviewRefresh();
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
private:
    friend class UHandBrainSealAuditCommandlet;
    TWeakObjectPtr<UHandBrainEyeView> EyeLayer;
    bool WasCaught=false;
    bool SawLease=false;
    float InterruptedAt=-1.f;
    void ClearView();
    void PresentGrip(APawn* Viewer, const FVector& Eye, const FRotator& Aim, float VerticalFOV,
        float Aspect, int32 Local, bool Locked, bool Review);
    UPROPERTY(Transient) TArray<TObjectPtr<USkeletalMeshComponent>> Ghosts;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> GhostMaterials;
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Beams;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> BeamMaterials;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Halo;
    UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Dust;
    UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Shards;
    uint8 Played=0;
    int32 LastWarning=-1;
    float LastWarningTime=-1.f;
    FVector FloorPoint=FVector::ZeroVector;
    bool HasFloor=false;
    uint8 VisibleHands=0,VisibleBeams=0;
    void Ghost(int32 Slot,const FTransform& Pose,float Curl,float Alpha,float Flash,bool CameraSpace);
    void Beam(int32 Slot,FVector From,FVector To,const FVector& Eye,float Width,float Alpha,float Clock,bool Air);
    void Fracture(const FVector& Origin,const FVector& Eye,float Age,bool Mist,bool Review);
    void HaloLevel(float Value);
};
