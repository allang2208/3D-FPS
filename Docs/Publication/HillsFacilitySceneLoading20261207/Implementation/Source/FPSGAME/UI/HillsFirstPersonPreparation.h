#pragma once

#include "CoreMinimal.h"
#include "GameResourcePreparation.h"

class AFPSGAMECharacter;
class UMaterialInterface;
class UMeshComponent;
class UTexture;
class UTexture2D;
class UWorld;

/** Prioritize surfaces on the local camera while hills entry is in progress. Game-thread only. */
class FHillsFirstPersonPreparation
{
public:
    bool Tick(UWorld* World);
    void GameplayStarted();

private:
    void CollectParts(AFPSGAMECharacter& Player);
    void PreparePart(UMeshComponent& Part);
    void PrepareMaterial(UMaterialInterface& Material, UWorld& World);
    void PrepareTexture(UTexture2D& Texture);

    TWeakObjectPtr<AFPSGAMECharacter> LastPlayer;
    TArray<TWeakObjectPtr<UMeshComponent>> Parts;
    TArray<TWeakObjectPtr<UMaterialInterface>> Materials;
    TArray<TWeakObjectPtr<UTexture>> Textures;
    TSet<TWeakObjectPtr<UMaterialInterface>> SeenMaterials;
    FEntryMaterialTextureCache MaterialTextures;
    TSet<TWeakObjectPtr<UTexture2D>> CompilingTextures;
    TSet<TWeakObjectPtr<UTexture2D>> RequestedTextures;
    double NextScan = 0.;
    double StopAt = 0.;
    int64 RemainingBytes = 32ll * 1024 * 1024;
};
