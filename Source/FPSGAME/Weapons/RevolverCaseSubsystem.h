#pragma once
#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "RevolverCaseSubsystem.generated.h"

class UStaticMesh;
class USkeletalMeshComponent;
class UPrimitiveComponent;
class USoundAttenuation;
class UPhysicalMaterial;
struct FStreamableHandle;

namespace RevolverCases
{
    inline constexpr const TCHAR* Surfaces[]={
        TEXT("cement"),TEXT("metal"),TEXT("glass"),TEXT("wood_hard"),TEXT("wood_hollow"),
        TEXT("dirt"),TEXT("grass"),TEXT("carpet"),TEXT("mud"),TEXT("sand"),TEXT("water")};
    inline FString Geometry(bool Heavy,int32 Side,int32 Chamber,bool Live)
    {
        return FString::Printf(TEXT("/Game/Weapons/DualRevolverReload20261022/SM_%s_%s_%s_%d"),
            Heavy?TEXT("RSH12"):TEXT("DW715"),Side?TEXT("l"):TEXT("r"),Live?TEXT("Live"):TEXT("Case"),Chamber);
    }
    inline FString Sound(bool Heavy,const TCHAR* Surface,int32 Variation)
    {
        const FString Name=FString::Printf(TEXT("S_%s_%s_%02d"),Heavy?TEXT("RSH12"):TEXT("DW715"),Surface,Variation);
        return TEXT("/Game/Weapons/DanWesson715/CaseImpactR4/")+Name+TEXT(".")+Name;
    }
    // Transfer the native extraction right when spent casings emerge clear of the
    // rear cylinder face (before skeletal scale-hide). Matches V5 SpeedCOD (0.7667 s)
    // and V2 SingleCOD (0.80 s empty vertical dump / 0.68 s tactical partial gravity dump).
    inline float ReleaseTime(bool Loader,bool Empty)
    {
        return Loader ? .7667f : (Empty ? .80f : .68f);
    }
}

UCLASS()
class URevolverCaseSubsystem final : public UWorldSubsystem
{
    GENERATED_BODY()
public:
    void Prime(bool Heavy);
    void Arm(AActor* Owner,bool Heavy,int32 Live,int32 Cases,bool Discard);
    bool IsArmed(AActor* Owner) const { return Reloads.Contains(Owner); }
    void ReleaseSingle(AActor* Owner,USkeletalMeshComponent* Rig,float Age);
    void Drop(AActor* Owner,UStaticMesh* Mesh,FTransform Frame,FVector Velocity,float Age=0.f);
    virtual void Deinitialize() override;
private:
    struct FLoad {int32 Live=0,Count=0;bool Heavy=false,Discard=false;};
    struct FDrop
    {
        TWeakObjectPtr<AActor> Owner;
        TWeakObjectPtr<UPrimitiveComponent> Shape;
        bool Heavy=false;
        bool Landed=false;
    };
    TMap<TWeakObjectPtr<AActor>,FLoad> Reloads;
    TArray<FDrop> Drops;
    TSharedPtr<FStreamableHandle> Audio[2];
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> Attenuation;
    UPROPERTY(Transient) TObjectPtr<UPhysicalMaterial> Brass;
    UPROPERTY(Transient) TMap<FString,TObjectPtr<UStaticMesh>> Geometry;
    double WindowStart=-10.;
    int32 PlayedInWindow=0;
    UFUNCTION()
    void Land(UPrimitiveComponent* HitComponent,AActor* OtherActor,UPrimitiveComponent* OtherComponent,
        FVector NormalImpulse,const FHitResult& Hit);
};
