#pragma once
#include "CoreMinimal.h"
class UStaticMeshComponent;
class AActor;
namespace TurretFlightTrace
{
#if WITH_EDITOR
    extern bool Active;
    extern int32 Probe;
    void Sent(AActor* Gun,uint8 Phase);
    void Incoming(AActor* Gun,uint8 Phase,float Age);
    void Shot(AActor* Gun,uint8 Phase,int32 Mask,const FVector& Start,const FVector& Dir);
    void Cue(AActor* Gun,uint8 Phase,int32 Mask,const FVector& End);
    void Confirm(AActor* Gun,uint8 Phase,const FVector& End,bool Retry);
    void Flight(AActor* Gun,uint32 Sequence,bool Stop,const FVector& Point,bool HitPlate);
    void Open(AActor* Gun,UStaticMeshComponent* Mesh);
    void Draw(UStaticMeshComponent* Mesh);
    void Close(UStaticMeshComponent* Mesh);
#endif
}
