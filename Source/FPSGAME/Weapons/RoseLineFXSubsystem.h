#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "RoseLineFXSubsystem.generated.h"

class UInstancedStaticMeshComponent;
class UMaterialInterface;
class UStaticMesh;
class UActorComponent;
class USoundBase;
class USoundConcurrency;
class USoundAttenuation;
struct FStreamableHandle;

/** One client-side instance pool per game world. No targeting, damage or inventory state. */
UCLASS()
class FPSGAME_API URoseLineFXSubsystem final : public UTickableWorldSubsystem
{
    GENERATED_BODY()
public:
    void BeginFlight(UActorComponent* Source,int32 Id,const FVector& From,const FVector& Aim,AActor* Target,float Transit,uint8 Cue);
    void Play(UObject* Source,int32 Id,const FVector& From,const FVector& To,const FVector& Normal,
        bool bTargetHit,float Transit);
    virtual void OnWorldBeginPlay(UWorld& World) override;
    virtual void Tick(float DeltaTime) override;
    virtual TStatId GetStatId() const override;
    virtual bool IsTickable() const override {return bReady && bActive;}
    virtual void Deinitialize() override;
protected:
    virtual bool DoesSupportWorldType(EWorldType::Type Type) const override;
private:
    static constexpr int32 LineCount=48;
    // Recycle complete impacts together, including the longer drifting tail.
    static constexpr int32 ImpactCapacity=32;
    static constexpr int32 FlowersPerHit=10;
    static constexpr int32 DustPerHit=28;
    static constexpr int32 PetalCount=ImpactCapacity*FlowersPerHit;
    static constexpr int32 DustCount=ImpactCapacity*DustPerHit;
    static constexpr int32 BatchCount=3;
    struct FLine
    {
        TWeakObjectPtr<UObject> Source;
        int32 Id=INDEX_NONE;
        TWeakObjectPtr<AActor> Target;
        double Born=-1000.,Updated=0.,Ended=0.;
        FVector From=FVector::ZeroVector,To=FVector::ZeroVector,Head=FVector::ZeroVector;
        FVector TargetOrigin=FVector::ZeroVector;
        float Speed=0.f,Travelled=0.f;
        bool Active=false,Resolved=false,Hit=false;
    };
    struct FPetal
    {
        double Born=-1000.;
        float Life=0.f,Size=0.f,Spin=0.f,Phase=0.f,Shade=0.f;
        FVector Origin=FVector::ZeroVector,Velocity=FVector::ZeroVector;
        FVector Drift=FVector::ZeroVector,Axis=FVector::UpVector;
        FQuat Facing=FQuat::Identity;
        bool Active=false;
    };
    struct FDust
    {
        double Born=-1000.;
        float Life=0.f,Size=0.f,Phase=0.f,Shade=0.f,Lift=0.f;
        FVector Origin=FVector::ZeroVector,Velocity=FVector::ZeroVector,Side=FVector::ZeroVector;
        bool Active=false;
    };
    FLine& FindOrReserve(UObject* Source,int32 Id,double Now,bool& bExisting);
    FLine Lines[LineCount];
    // Keep large pools out of the UObject's reflected property offsets.
    TArray<FPetal> Petals;
    TArray<FDust> Motes;
    int32 NextLine=0,NextPetal=0,NextDust=0;
    bool bActive=false,bReady=false;
    float PetalUnits=100.f;
    TSharedPtr<FStreamableHandle> Loading;
    TArray<FTransform> Transforms[BatchCount];
    TBitArray<> Changed[BatchCount];
    void PlayDeparture(const UActorComponent* Source,int32 Id,const FVector& From,uint8 Cue) const;
    void EnsureImpactPool();
    void Prepare();
    void Write(int32 Batch,int32 Index,const FTransform& Transform,float Strength,float Phase,float Variety);
    void Hide(int32 Batch,int32 Index);

    UPROPERTY() TSoftObjectPtr<USoundBase> SnapA{FSoftObjectPath(TEXT("/Game/Weapons/ASH12/RoseLineFX_20261216/RicochetC/S_RoseLine_Ricochet_C_01.S_RoseLine_Ricochet_C_01"))};
    UPROPERTY() TSoftObjectPtr<USoundBase> SnapB{FSoftObjectPath(TEXT("/Game/Weapons/ASH12/RoseLineFX_20261216/RicochetC/S_RoseLine_Ricochet_C_02.S_RoseLine_Ricochet_C_02"))};
    UPROPERTY() TSoftObjectPtr<USoundBase> SnapC{FSoftObjectPath(TEXT("/Game/Weapons/ASH12/RoseLineFX_20261216/RicochetC/S_RoseLine_Ricochet_C_03.S_RoseLine_Ricochet_C_03"))};
    UPROPERTY() TSoftObjectPtr<USoundAttenuation> Falloff{FSoftObjectPath(TEXT("/Game/Weapons/ASH12/RoseLineFX_20261216/RicochetC/SA_RoseLine_Ricochet.SA_RoseLine_Ricochet"))};
    UPROPERTY() TSoftObjectPtr<USoundConcurrency> LocalVoices{FSoftObjectPath(TEXT("/Game/Weapons/ASH12/RoseLineFX_20261216/RicochetC/SC_RoseLine_Local.SC_RoseLine_Local"))};
    UPROPERTY() TSoftObjectPtr<USoundConcurrency> WorldVoices{FSoftObjectPath(TEXT("/Game/Weapons/ASH12/RoseLineFX_20261216/RicochetC/SC_RoseLine_World.SC_RoseLine_World"))};
    UPROPERTY(Transient) TArray<TObjectPtr<UInstancedStaticMeshComponent>> Renderers;
    UPROPERTY() TSoftObjectPtr<UStaticMesh> Plane{FSoftObjectPath(TEXT("/Engine/BasicShapes/Plane.Plane"))};
    UPROPERTY() TSoftObjectPtr<UStaticMesh> PetalMesh{FSoftObjectPath(TEXT("/Game/Weapons/ASH12/RoseLineFX_20261216/SM_RoseLinePetal.SM_RoseLinePetal"))};
    UPROPERTY() TSoftObjectPtr<UMaterialInterface> Filament{FSoftObjectPath(TEXT("/Game/Weapons/ASH12/RoseLineFX_20261216/Glow04/M_RoseLineFilament04.M_RoseLineFilament04"))};
    UPROPERTY() TSoftObjectPtr<UMaterialInterface> DustMaterial{FSoftObjectPath(TEXT("/Game/Weapons/ASH12/RoseLineFX_20261216/Glow02/M_RoseLineDust02.M_RoseLineDust02"))};
    UPROPERTY() TSoftObjectPtr<UMaterialInterface> Velvet{FSoftObjectPath(TEXT("/Game/Weapons/ASH12/RoseLineFX_20261216/M_RoseLinePetal.M_RoseLinePetal"))};
};
