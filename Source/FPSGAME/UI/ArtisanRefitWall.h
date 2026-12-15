#pragma once

#include "CoreMinimal.h"

class FPreviewScene;
class UDynamicMeshComponent;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class UPrimitiveComponent;

// One renderable for all four walls, owned by the transient NPC studio.
// Units inside this mesh are tile pitches. The room transform fits it to the
// existing display volume independently of the equipped object's dimensions.
class FArtisanRefitWall
{
public:
    void Create(FPreviewScene& Scene,UMaterialInterface& Parent);
    void Position(const FQuat& Rotation,const FVector& Origin,double SideLength,double Seconds);
    UPrimitiveComponent* Primitive() const;
    bool UsesGPU() const {return WaveMaterial!=nullptr;}
    static constexpr double Period=12.0;

private:
    friend class UArtisanStageReviewCommandlet;
    struct FTile
    {
        int32 First=0;
        int32 Strip=INDEX_NONE;
        float Gain=0,Rest=0,Shade=0;
        float WaveX=0,WaveY=0;
        float Height=0,Glow=0;
    };
    TArray<FTile> Tiles;
    UDynamicMeshComponent* Surface=nullptr; // referenced by FPreviewScene
    UMaterialInstanceDynamic* WaveMaterial=nullptr; // owned through Surface's material slot
    bool InstallWave(UMaterialInterface& Material);
    void SetPitch(const FQuat& Rotation,double Pitch);
    TSharedPtr<struct FStreamableHandle> FinishLoad;
    bool bRequestWave=true;
    bool bSatin=false;
    double LastUpdate=-1.;
};
