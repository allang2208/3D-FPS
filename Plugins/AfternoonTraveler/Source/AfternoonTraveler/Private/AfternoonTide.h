#pragma once
#include "CoreMinimal.h"
#include "UObject/Object.h"
#include "AfternoonTide.generated.h"

class AAfternoonVisitor;
class UAnimSequence;
class UNiagaraComponent;
class UProceduralMeshComponent;
class USkeletalMeshComponent;
class UMaterialInterface;
class UMaterialInstanceDynamic;
struct FStreamableHandle;
struct FTidePackets;

UCLASS(Transient)
class UAfternoonTide final : public UObject
{
    GENERATED_BODY()
public:
    bool Active() const { return bStarted; }
    int32 PoseFrame() const { return Prev; }
    bool Matches(double Start) const { return Epoch==Start; }
    void Prepare(AAfternoonVisitor& Guest,double Start);
    bool Advance(AAfternoonVisitor& Guest);
    void ResetForm(AAfternoonVisitor& Guest);
    void Stop();
private:
    void Loaded();
    void Present(AAfternoonVisitor& Guest,int32 Frame);
    void ReleaseEffects();
    UPROPERTY() TObjectPtr<USkeletalMeshComponent> Armor;
    UPROPERTY() TObjectPtr<USkeletalMeshComponent> Face;
    UPROPERTY() TObjectPtr<UProceduralMeshComponent> Water;
    UPROPERTY() TObjectPtr<UNiagaraComponent> Filament;
    UPROPERTY() TObjectPtr<UAnimSequence> Clip;
    UPROPERTY() TObjectPtr<UAnimSequence> Idle;
    UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> Surface;
    UPROPERTY() TArray<TObjectPtr<UMaterialInterface>> Ordinary;
    TSharedPtr<FStreamableHandle> Handle;
    TSharedPtr<FTidePackets> Packets;
    int32 Prev=-1;
    bool bStarted=false;
    bool bAssets=false;
    bool bBound=false;
    bool bFinalOnly=false;
    bool bStreamReady=false;
    double Epoch=-1.;
    double LocalStart=-1.;
};
