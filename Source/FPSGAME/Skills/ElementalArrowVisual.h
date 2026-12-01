#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "ElementalArrowTypes.h"
#include "ElementalArrowVisual.generated.h"
class UNiagaraComponent;
class USplineComponent;
class UStaticMeshComponent;
class UPointLightComponent;
class UStaticMesh;
class USceneComponent;
struct FStreamableHandle;

/** Elemental arrow visual presentation: 3D raymarched volumetric fire, cold mist, lightning spirals, and Tri-Elemental Fusion. */
UCLASS()
class FPSGAME_API UElementalArrowVisual : public UActorComponent
{
    GENERATED_BODY()
public:
    void Update(EArrowElement Element,const FVector& Tail,const FVector& Tip,float Delta,bool bFlying,bool bWorldPresentation=false,USceneComponent* ArrowSource=nullptr,bool bTriElementFused=false);
    void Clear();
protected:
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void OnComponentDestroyed(bool bDestroyingHierarchy) override;
private:
    EArrowElement Current=EArrowElement::None;
    bool bFused=false;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> FireVolume;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> FireCollarVolume;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> FireTrailFX;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> FireLight;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> ColdMistFX;
    UPROPERTY(Transient) TArray<TObjectPtr<UNiagaraComponent>> Effects;
    UPROPERTY(Transient) TArray<TObjectPtr<USplineComponent>> Paths;
    UPROPERTY(Transient) TArray<TObjectPtr<UObject>> Assets;
    TSharedPtr<FStreamableHandle> Load;
    FVector Previous=FVector::ZeroVector,Wind=FVector::ZeroVector;
    float Age=0,EnvironmentAge=0,FluidDetail=1;
    bool bReady=false,bBuilt=false;
    FVector FireTip=FVector::ZeroVector;
    FVector FireAmbientWind=FVector::ZeroVector,FireAirLeanWorld=FVector::ZeroVector;
    FVector FireDragWorld=FVector::ZeroVector,FirePrevLocalTip=FVector::ZeroVector;
    TWeakObjectPtr<USceneComponent> FireTrackSource;
    double FireNextWindAt=0.,FireNextShedAt=0.;
    float FireFlickerPhase=0.f;
    bool bFireHistory=false,bFireTrailInit=false;
    void Build(const FVector& Tail,const FVector& Tip,bool bFlying,bool bWorldPresentation);
    void UpdateWarmFire(const FVector& Tail,const FVector& Tip,float Delta,bool bFlying,bool bWorldPresentation,float Detail,USceneComponent* ArrowSource);
    void UpdateColdMist(const FVector& Tail,const FVector& Tip,float Delta,bool bFlying,bool bWorldPresentation,float Detail,USceneComponent* ArrowSource);
    void UpdateLightningArcs(const FVector& Tail,const FVector& Tip,float Step,float PreviousAge,bool bFlying);
};
