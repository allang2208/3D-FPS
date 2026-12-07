#include "HillsFirstPersonPreparation.h"
#include "../FPSGAMECharacter.h"
#include "Camera/CameraComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "MaterialShared.h"
#include "RHI.h"
#if WITH_EDITOR
#include "Misc/QueuedThreadPool.h"
#include "ShaderCore.h"
#include "TextureCompiler.h"
#endif

namespace
{
bool DrawsOnCamera(const UMeshComponent& Part)
{
    return Part.IsRegistered() && Part.IsVisible() && !Part.bHiddenInGame && !Part.bOwnerNoSee &&
        Part.bRenderInMainPass && Part.GetOwner() && !Part.GetOwner()->IsHidden();
}
}

void FHillsFirstPersonPreparation::CollectParts(AFPSGAMECharacter& Player)
{
    SeenMaterials.Reset();
    TArray<USceneComponent*> Children;
    Player.FirstPersonCamera->GetChildrenComponents(true, Children);
    for (USceneComponent* Child : Children)
    {
        auto* Part = Cast<UMeshComponent>(Child);
        if (Part && DrawsOnCamera(*Part) && !GameEntryResources::IsPoseOnly(Part))
            Parts.Emplace(Part);
    }
    // The active native gun and its arms share this component, even for non-AKM weapons.
    if (auto* Rig = Player.AKMViewmodel.Get(); Rig && Parts.RemoveSingleSwap(Rig))
        Parts.Emplace(Rig);
}

void FHillsFirstPersonPreparation::PreparePart(UMeshComponent& Part)
{
    if (!DrawsOnCamera(Part)) return;
    if (auto* Skinned = Cast<USkeletalMeshComponent>(&Part))
    {
        auto* Asset = Skinned->GetSkeletalMeshAsset();
        if (!Asset || Asset->IsCompiling()) return;
    }
    else if (auto* Static = Cast<UStaticMeshComponent>(&Part))
    {
        UStaticMesh* Asset = Static->GetStaticMesh();
        if (!Asset || Asset->IsCompiling()) return;
    }
    else return;

    Part.CheckPSOPrecachingAndBoostPriority(EPSOPrecachePriority::High);
    TArray<UMaterialInterface*> Used;
    GameEntryResources::UsedVisibleMaterials(&Part, Used);
    for (UMaterialInterface* Material : Used)
    {
        if (!Material || SeenMaterials.Contains(Material)) continue;
        SeenMaterials.Add(Material);
        Materials.Emplace(Material);
    }
}

void FHillsFirstPersonPreparation::PrepareMaterial(UMaterialInterface& Material, UWorld& World)
{
#if WITH_EDITOR
    const auto Platform = GetFeatureLevelShaderPlatform_Checked(World.GetFeatureLevel());
    const auto Quality = GetCachedScalabilityCVars().MaterialQualityLevel;
    if (auto* Resource = Material.GetMaterialResource(Platform, Quality))
        Resource->SubmitCompileJobs_GameThread(EShaderCompileJobPriority::High);
#endif
    TArray<UTexture*> Used;
    MaterialTextures.Collect(World, &Material, Used);
    for (UTexture* Texture : Used)
        if (Texture) Textures.AddUnique(Texture);
}

void FHillsFirstPersonPreparation::PrepareTexture(UTexture2D& Texture)
{
#if WITH_EDITOR
    if (Texture.IsCompiling())
    {
        if (!CompilingTextures.Contains(&Texture) &&
            FTextureCompilingManager::Get().RequestPriorityChange(&Texture, EQueuedWorkPriority::High))
            CompilingTextures.Add(&Texture);
        return;
    }
#endif
    if (RemainingBytes <= 0 || RequestedTextures.Contains(&Texture) || Texture.VirtualTextureStreaming || !Texture.GetResource())
        return;
    const auto State = Texture.GetStreamableResourceState();
    if (!State.bSupportsStreaming || State.NumResidentLODs != State.NumRequestedLODs) return;
    int32 Target = Texture.GetNumMips();
    for (int32 Size = FMath::Max(Texture.GetSizeX(), Texture.GetSizeY()); Size > 1024 && Target > 1; Size /= 2)
        --Target;
    Target = FMath::Min3(Target, Texture.GetNumMipsAllowed(false), int32(State.NumNonOptionalLODs));
    Target = FMath::Min(Target, int32(State.MaxNumLODs) - Texture.NumCinematicMipLevels);
    const UStreamableRenderAsset& Asset = Texture;
    const int32 Resident = State.NumResidentLODs;
    while (Target > Resident)
    {
        const int64 Bytes = int64(Asset.CalcCumulativeLODSize(Target)) - int64(Asset.CalcCumulativeLODSize(Resident));
        if (Bytes > RemainingBytes) { --Target; continue; }
        if (Texture.StreamIn(Target, true))
        {
            RemainingBytes -= FMath::Max<int64>(Bytes, 0);
            RequestedTextures.Add(&Texture);
        }
        break;
    }
}

void FHillsFirstPersonPreparation::GameplayStarted()
{
    StopAt = FPlatformTime::Seconds() + 12.;
}

bool FHillsFirstPersonPreparation::Tick(UWorld* World)
{
    const double Now = FPlatformTime::Seconds();
    if (!World || !World->IsGameWorld() || World->GetNetMode() == NM_DedicatedServer || GUsingNullRHI ||
        (StopAt > 0. && Now >= StopAt)) return false;
    auto* Controller = World->GetGameInstance()->GetFirstLocalPlayerController(World);
    auto* Player = Controller ? Cast<AFPSGAMECharacter>(Controller->GetPawn()) : nullptr;
    if (LastPlayer.Get() != Player)
    {
        Parts.Reset();
        Materials.Reset();
        Textures.Reset();
        LastPlayer = Player;
        NextScan = 0.;
    }
    if (!Player || !Player->FirstPersonCamera || !Player->HasActorBegunPlay()) return true;
    if (Parts.IsEmpty() && Materials.IsEmpty() && Textures.IsEmpty())
    {
        if (Now < NextScan) return true;
        CollectParts(*Player);
        NextScan = Now + 1.;
    }
    // Yield between operations so a cold weapon cannot take the whole scene assembly frame.
    for (int32 Work = 0; Work < 12 && FPlatformTime::Seconds() < Now + .0007; ++Work)
    {
        if (!Textures.IsEmpty())
        {
            if (auto* Texture = Cast<UTexture2D>(Textures.Pop(EAllowShrinking::No).Get())) PrepareTexture(*Texture);
        }
        else if (!Materials.IsEmpty())
        {
            if (auto* Material = Materials.Pop(EAllowShrinking::No).Get()) PrepareMaterial(*Material, *World);
        }
        else if (!Parts.IsEmpty())
        {
            if (auto* Part = Parts.Pop(EAllowShrinking::No).Get()) PreparePart(*Part);
        }
        else break;
    }
    return true;
}
