#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "BowHeldMagicVisual.generated.h"
class APawn;
class UElementalArrowVisual;
class UIlluminationArrowVisual;
class UStaticMeshComponent;
class USceneComponent;
struct FStreamableHandle;

/** Local presentation rebuilt from the body's replicated, authority-selected arrow kind. */
UCLASS()
class FPSGAME_API UBowHeldMagicVisual : public UActorComponent
{
    GENERATED_BODY()
public:
    enum : uint8 { None=0,Fire=1,Ice=2,Lightning=3,Rain=4,Illumination=5,TriFused=6 };
    static uint8 KindFor(const APawn* Pawn,bool bRemoteFullDraw=false);
    static bool ShowFirstPerson(const APawn* Pawn);
    void Update(uint8 Kind,const FVector& Tail,const FVector& Tip,USceneComponent* ArrowSource=nullptr);
    void Clear();
protected:
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void OnComponentDestroyed(bool bDestroyingHierarchy) override;
private:
    uint8 Current=None;
    double LastUpdate=-1.;
    bool bRainReady=false;
    UPROPERTY(Transient) TObjectPtr<UElementalArrowVisual> ElementVisual;
    UPROPERTY(Transient) TObjectPtr<UIlluminationArrowVisual> LightVisual;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Flow;
    UPROPERTY(Transient) TArray<TObjectPtr<UObject>> Assets;
    TSharedPtr<FStreamableHandle> Load;
};
