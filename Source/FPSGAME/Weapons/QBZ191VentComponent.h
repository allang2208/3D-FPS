#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "QBZ191VentComponent.generated.h"

class USkinnedMeshComponent;
class UNiagaraComponent;
class UNiagaraSystem;
class UMaterialInstanceDynamic;
class UMaterialInterface;
struct FWeaponDamageParts;

// A small, server-owned sample. Time is server game time, not wall time.
USTRUCT()
struct FQBZ191OverloadSample
{
    GENERATED_BODY()
    UPROPERTY() FString Instance;
    UPROPERTY() uint8 Stacks=0;
    UPROPERTY() double NextDrop=0.;
    UPROPERTY() double PhaseAt=0.;
    UPROPERTY() double Phase=0.;
};

UCLASS()
class FPSGAME_API UQBZ191VentComponent final : public UActorComponent
{
    GENERATED_BODY()
public:
    UQBZ191VentComponent();
    static constexpr int32 MaxStacks=5;
    static constexpr float SecondsPerStack=30.f;
    static constexpr double BonusPerStack=.05;
    static constexpr double BaseSpeed=1.15;
    static bool Selected(const FString& Definition,const TMap<FString,FString>& Parts);
    static void ApplyPhysical(FWeaponDamageParts& Damage,uint8 Stacks);
    void Equip(const FString& Instance);
    void ConfirmedKill(const FString& Instance);
    uint8 StacksFor(const FString& Instance) const;
    double IntervalScale(const FString& Instance) const;
    int32 GetBuff(float& Remaining) const;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Out) const override;
    virtual void TickComponent(float DeltaTime,ELevelTick TickType,FActorComponentTickFunction* ThisTickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
    UPROPERTY(ReplicatedUsing=OnRep_Overload) FQBZ191OverloadSample Overload;
    UFUNCTION() void OnRep_Overload();
    TMap<FString,FQBZ191OverloadSample> Holstered;
    double Clock() const;
    void DetachEffect();
    void Finish();
    void UpdateJets(USkinnedMeshComponent* Host,const FTransform& Root,float Aim,float Phase,float Strength);
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Driver;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> Previous;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> Steam;
    UPROPERTY(Transient) TArray<TObjectPtr<UNiagaraComponent>> Jets;
    TWeakObjectPtr<USkinnedMeshComponent> BoundHost;
    FQBZ191OverloadSample VisualSample;
    FString SourceInstance;
    int32 MaterialIndex=INDEX_NONE;
    double RebindAt=0.;
    float DisplayStacks=0.f;
    bool bFirst=false;
    bool bRestore=false;
    bool bTriedSteam=false;
    bool bEmitting=false;
    void StopEmission();
};
