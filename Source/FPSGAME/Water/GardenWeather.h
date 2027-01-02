#pragma once
#include "CoreMinimal.h"

class UWorld;
class UStaticMeshComponent;
class UPrimitiveComponent;
class UMaterialInterface;
class UNiagaraComponent;
class UDecalComponent;
class UMaterialInstanceDynamic;
class UWeatherSurfaceComponent;
class AActor;
class UMaterialParameterCollection;
struct FStreamableHandle;

namespace GardenWeather
{
bool IsMaze(const UWorld* World);
bool Enabled(const UWorld* World);
bool Outdoors(const UWorld* World);
void Apply(UStaticMeshComponent* Component);
UMaterialInterface* Skin(UWorld* World,UMaterialInterface* Original);
float Permeability(const UPrimitiveComponent* Component);
}

// A small, rolling cover field. Each row contains nine 2-bit exposure samples.
// No actor or timer is attached to individual bricks, leaves or architectural elements.
struct FGardenWeatherField
{
    struct FCover { FTransform Transform; FVector Extent; float Open; };
    TArray<FCover> Covers;
    TWeakObjectPtr<UMaterialParameterCollection> Parameters;
    TSharedPtr<FStreamableHandle> Assets;
    TWeakObjectPtr<UNiagaraComponent> Drops[4],Splashes[2];
    TWeakObjectPtr<UDecalComponent> Seep[2];
    TWeakObjectPtr<UMaterialInstanceDynamic> SeepMaterial[2];
    TWeakObjectPtr<UNiagaraComponent> RainSystem;
    float NativeRate[2]={-1.f,-1.f},WrittenRate[2]={-1.f,-1.f};
    double NextRainLookup=0.;
    void RainBudget(AActor* Source,float Scale,double Now);
    void RestoreRates();
    TWeakObjectPtr<AActor> Generator;
    FVector LastView=FVector::ZeroVector,LastShoe=FVector::ZeroVector;
    FIntPoint Start=FIntPoint(MAX_int32,MAX_int32);
    uint8 Cells[81]={};
    int32 Cursor=0,Sample=0,Foot=0;
    FVector Contact[2]={FVector::ZeroVector,FVector::ZeroVector};
    float Times[2]={-500.f,-500.f};
    double LastScan=-100.,LastMove=-100.,LastDrip=-100.;
    float DripA=-500.f,DripB=-500.f;
    bool bReady=false,bDormant=false;
    // Construct exclusively in GardenWeather.cpp so allocation size and field layout
    // can never drift across translation units during incremental builds.
    static TSharedRef<FGardenWeatherField> Create();
    float OpenAt(const FVector& Point) const;
    void Refresh(UWorld* World,const FVector& Player,double Now);
    void Update(UWeatherSurfaceComponent& Owner,float Dt,int32 Quality,float Rain,float Wet);
    void Stop();
};
