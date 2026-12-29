#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "VectorCalibration.generated.h"

class USkinnedMeshComponent;
struct FColdSteelSkillShot;
struct FStreamableHandle;

// The lock stage belongs to the target. Only the shooter who advanced it
// receives this short-lived, owner-only feedback (not every screen update).
USTRUCT()
struct FCalibrationImpulse
{
    GENERATED_BODY()
    UPROPERTY() float AcquiredAt=-1.f;
    UPROPERTY() uint8 Stage=0;
    UPROPERTY() uint8 Serial=0;
};

/** Server-owned, per item instance. Charge is cosmetic and is not the target's lock counter. */
USTRUCT()
struct FCalibrationReadout
{
    GENERATED_BODY()
    UPROPERTY() FString Instance;
    UPROPERTY() uint8 Cells=0;
    UPROPERTY() float LastHit=-1.f;
};

UCLASS()
class FPSGAME_API UVectorCalibrationCharge : public UActorComponent
{
    GENERATED_BODY()
public:
    UVectorCalibrationCharge();
    static void Weakpoint(AActor* Source,AActor* Target,const FColdSteelSkillShot& Shot,bool bSurvived);
    const FCalibrationReadout* Find(const FString& Instance) const;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
private:
    UPROPERTY(ReplicatedUsing=OnRep_Readouts) TArray<FCalibrationReadout> Readouts;
    UFUNCTION() void OnRep_Readouts();
    UPROPERTY(ReplicatedUsing=OnRep_Impulse) FCalibrationImpulse Impulse;
    UFUNCTION() void OnRep_Impulse();
};

/** Presentation-only handles. May arrive before or after the authoritative readouts. */
UCLASS(Transient)
class FPSGAME_API UVectorCalibrationScreens : public UActorComponent
{
    GENERATED_BODY()
public:
    UVectorCalibrationScreens();
    static void Bind(AActor* Source,USkinnedMeshComponent* Mesh,const FString& Instance);
    void Refresh();
    void PlayImpulse(uint8 Stage);
private:
    void PrepareFeedback();
    void PlayLoadedCue(uint8 Stage,float Offset);
    bool bRequestedFeedback=false;
    TSharedPtr<FStreamableHandle> FeedbackLoad;
    TArray<FSoftObjectPath> CuePaths;
    int32 LastTake[3]={-1,-1,-1};
    struct FDisplay
    {
        TWeakObjectPtr<USkinnedMeshComponent> Mesh;
        FString Instance;
        float ShownAt=-2.f;
        uint8 ShownCells=255;
    };
    TArray<FDisplay,TInlineAllocator<4>> Displays;
};
