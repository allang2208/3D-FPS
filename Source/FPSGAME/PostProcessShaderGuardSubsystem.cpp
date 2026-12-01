#include "PostProcessShaderGuardSubsystem.h"
#include "Camera/CameraComponent.h"
#include "Components/PostProcessComponent.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Interfaces/Interface_PostProcessVolume.h"
#include "Materials/Material.h"
#include "Materials/MaterialInterface.h"
#include "MaterialShared.h"
#include "SceneInterface.h"
#include "SceneView.h"

namespace FPSPostProcessGuard
{
	static TAutoConsoleVariable<int32> CVarGuardPendingShaders(
		TEXT("fps.PostProcess.GuardPendingShaders"),
		1,
		TEXT("1 (default): suppress MD_PostProcess blendables whose shaders are still compiling so UE never flashes DefaultPostProcessMaterial's yellow screen border. 0: disable guard."),
		ECVF_Default);

	bool IsGuardEnabled()
	{
		return CVarGuardPendingShaders.GetValueOnGameThread() != 0;
	}

	bool IsPostProcessDomainMaterial(const UMaterialInterface* Material)
	{
		const UMaterial* BaseMaterial = Material ? Material->GetMaterial() : nullptr;
		return BaseMaterial && BaseMaterial->MaterialDomain == MD_PostProcess;
	}

	FWeightedBlendable* FindBlendableEntry(TArray<FWeightedBlendable>& Blendables, const UMaterialInterface* Material)
	{
		for (FWeightedBlendable& Entry : Blendables)
		{
			if (Entry.Object == Material)
			{
				return &Entry;
			}
		}
		return nullptr;
	}
}

bool UFPSPostProcessShaderGuardSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && World->IsGameWorld() && World->GetNetMode() != NM_DedicatedServer;
}

void UFPSPostProcessShaderGuardSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	if (UWorld* World = GetWorld())
	{
		PostProcessDelegateHandle = World->OnBeginPostProcessSettings.AddUObject(
			this, &ThisClass::FilterWorldPostProcessVolumes);
	}
}

void UFPSPostProcessShaderGuardSubsystem::Deinitialize()
{
	if (UWorld* World = GetWorld())
	{
		World->OnBeginPostProcessSettings.Remove(PostProcessDelegateHandle);
		PostProcessDelegateHandle.Reset();
	}

	// Restore any temporarily suppressed weights so pooled/duplicated actors remain clean.
	for (const FSuppressedEntry& Entry : SuppressedVolumeEntries)
	{
		UObject* Owner = Entry.Owner.Get();
		UMaterialInterface* Mat = Entry.Material.Get();
		if (!Owner || !Mat) continue;
		if (auto* Comp = Cast<UPostProcessComponent>(Owner))
		{
			if (auto* Found = FPSPostProcessGuard::FindBlendableEntry(Comp->Settings.WeightedBlendables.Array, Mat))
			{
				if (Found->Weight <= 0.f) Found->Weight = Entry.SavedWeight;
			}
		}
		else if (auto* Vol = Cast<APostProcessVolume>(Owner))
		{
			if (auto* Found = FPSPostProcessGuard::FindBlendableEntry(Vol->Settings.WeightedBlendables.Array, Mat))
			{
				if (Found->Weight <= 0.f) Found->Weight = Entry.SavedWeight;
			}
		}
	}
	for (const FSuppressedEntry& Entry : SuppressedCameraEntries)
	{
		if (auto* Cam = Cast<UCameraComponent>(Entry.Owner.Get()))
		{
			if (UMaterialInterface* Mat = Entry.Material.Get())
			{
				if (auto* Found = FPSPostProcessGuard::FindBlendableEntry(Cam->PostProcessSettings.WeightedBlendables.Array, Mat))
				{
					if (Found->Weight <= 0.f) Found->Weight = Entry.SavedWeight;
				}
			}
		}
	}

	SuppressedVolumeEntries.Reset();
	SuppressedCameraEntries.Reset();
	LoggedSuppressedMaterials.Reset();
	LastFilteredFrame = MAX_uint64;
	Super::Deinitialize();
}

bool UFPSPostProcessShaderGuardSubsystem::IsTickable() const
{
	return !SuppressedCameraEntries.IsEmpty();
}

TStatId UFPSPostProcessShaderGuardSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UFPSPostProcessShaderGuardSubsystem, STATGROUP_Tickables);
}

void UFPSPostProcessShaderGuardSubsystem::Tick(float DeltaTime)
{
	UWorld* World = GetWorld();
	if (!World || SuppressedCameraEntries.IsEmpty()) return;

	const bool bGuardEnabled = FPSPostProcessGuard::IsGuardEnabled();
	for (int32 Index = SuppressedCameraEntries.Num() - 1; Index >= 0; --Index)
	{
		const FSuppressedEntry& Tracked = SuppressedCameraEntries[Index];
		auto* Camera = Cast<UCameraComponent>(Tracked.Owner.Get());
		UMaterialInterface* Material = Tracked.Material.Get();
		if (!Camera || !Material)
		{
			SuppressedCameraEntries.RemoveAtSwap(Index);
			continue;
		}

		FWeightedBlendable* Found = FPSPostProcessGuard::FindBlendableEntry(
			Camera->PostProcessSettings.WeightedBlendables.Array, Material);
		if (!Found)
		{
			// Caller removed the blendable directly; stop tracking.
			SuppressedCameraEntries.RemoveAtSwap(Index);
			continue;
		}

		if (!bGuardEnabled || IsMaterialReady(World, Material))
		{
			if (Found->Weight <= 0.f)
			{
				Found->Weight = Tracked.SavedWeight;
			}
			SuppressedCameraEntries.RemoveAtSwap(Index);
		}
		else if (Found->Weight > 0.f)
		{
			SuppressedCameraEntries[Index].SavedWeight = Found->Weight;
			Found->Weight = 0.f;
		}
	}
}

bool UFPSPostProcessShaderGuardSubsystem::IsMaterialReady(const UWorld* World, UMaterialInterface* Material)
{
	if (!Material) return false;
	if (!FPSPostProcessGuard::IsGuardEnabled()) return true;
	if (!World || !World->Scene) return false;
	if (!FPSPostProcessGuard::IsPostProcessDomainMaterial(Material)) return true;

	FMaterialResource* Resource = Material->GetMaterialResource(World->Scene->GetShaderPlatform());
	if (!Resource) return false;

	const FMaterialShaderMap* ShaderMap = Resource->GetGameThreadShaderMap();
	const bool bValidMap = ShaderMap && ShaderMap->IsValidForRendering();
#if WITH_EDITOR
	if (bValidMap && Resource->IsGameThreadShaderMapComplete())
	{
		return true;
	}
	// Promote pending/on-demand shader compilation to High priority (idempotent, non-blocking)
	// so deferred post-process materials finish compiling promptly without ever mounting fallback.
	Resource->SubmitCompileJobs_GameThread(EShaderCompileJobPriority::High);
	return false;
#else
	return bValidMap;
#endif
}

void UFPSPostProcessShaderGuardSubsystem::SetCameraBlendable(
	const UWorld* World, UCameraComponent* Camera, UMaterialInterface* Material, float Weight)
{
	if (!Camera || !Material) return;
	auto* Subsystem = World ? World->GetSubsystem<UFPSPostProcessShaderGuardSubsystem>() : nullptr;

	if (Weight <= 0.f)
	{
		if (Subsystem) Subsystem->UntrackCameraBlendable(Camera, Material);
		Camera->AddOrUpdateBlendable(Material, 0.f);
		return;
	}

	if (!FPSPostProcessGuard::IsGuardEnabled() || IsMaterialReady(World, Material))
	{
		if (Subsystem) Subsystem->UntrackCameraBlendable(Camera, Material);
		Camera->AddOrUpdateBlendable(Material, Weight);
		return;
	}

	// Keep the slot at weight 0 until its shader map finishes compiling.
	Camera->AddOrUpdateBlendable(Material, 0.f);
	if (Subsystem)
	{
		Subsystem->TrackSuppressedCameraBlendable(Camera, Material, Weight);
	}
}

void UFPSPostProcessShaderGuardSubsystem::RemoveCameraBlendable(
	const UWorld* World, UCameraComponent* Camera, UMaterialInterface* Material)
{
	if (World && Camera && Material)
	{
		if (auto* Subsystem = World->GetSubsystem<UFPSPostProcessShaderGuardSubsystem>())
		{
			Subsystem->UntrackCameraBlendable(Camera, Material);
		}
	}
	if (Camera && Material)
	{
		Camera->RemoveBlendable(Material);
	}
}

void UFPSPostProcessShaderGuardSubsystem::ClearCameraBlendables(const UWorld* World, UCameraComponent* Camera)
{
	if (World && Camera)
	{
		if (auto* Subsystem = World->GetSubsystem<UFPSPostProcessShaderGuardSubsystem>())
		{
			Subsystem->UntrackCamera(Camera);
		}
	}
	if (Camera)
	{
		Camera->PostProcessSettings.WeightedBlendables.Array.Reset();
	}
}

void UFPSPostProcessShaderGuardSubsystem::TrackSuppressedCameraBlendable(
	UCameraComponent* Camera, UMaterialInterface* Material, float DesiredWeight)
{
	for (FSuppressedEntry& Entry : SuppressedCameraEntries)
	{
		if (Entry.Owner.Get() == Camera && Entry.Material.Get() == Material)
		{
			Entry.SavedWeight = DesiredWeight;
			return;
		}
	}
	SuppressedCameraEntries.Add({Camera, Material, DesiredWeight});
	if (!LoggedSuppressedMaterials.Contains(Material))
	{
		LoggedSuppressedMaterials.Add(Material);
		UE_LOG(LogTemp, Display, TEXT("PostProcessShaderGuard: deferred camera blendable %s until shaders finish compiling"),
			*Material->GetPathName());
	}
}

void UFPSPostProcessShaderGuardSubsystem::UntrackCameraBlendable(UCameraComponent* Camera, UMaterialInterface* Material)
{
	SuppressedCameraEntries.RemoveAllSwap([Camera, Material](const FSuppressedEntry& Entry)
	{
		return !Entry.Owner.IsValid() || !Entry.Material.IsValid()
			|| (Entry.Owner.Get() == Camera && Entry.Material.Get() == Material);
	});
}

void UFPSPostProcessShaderGuardSubsystem::UntrackCamera(UCameraComponent* Camera)
{
	SuppressedCameraEntries.RemoveAllSwap([Camera](const FSuppressedEntry& Entry)
	{
		return !Entry.Owner.IsValid() || !Entry.Material.IsValid() || Entry.Owner.Get() == Camera;
	});
}

void UFPSPostProcessShaderGuardSubsystem::FilterWorldPostProcessVolumes(FVector ViewLocation, FSceneView* SceneView)
{
	if (!SceneView || SceneView->bIsSceneCapture || SceneView->bIsReflectionCapture || SceneView->bIsPlanarReflection)
	{
		return;
	}
	if (LastFilteredFrame == GFrameCounter)
	{
		return;
	}
	LastFilteredFrame = GFrameCounter;

	UWorld* World = GetWorld();
	if (!World) return;

	// Guard every active UPostProcessComponent and APostProcessVolume (UDS, UDW, water, dungeons, etc.)
	// immediately before UWorld::AddPostProcessSettings iterates them.
	for (IInterface_PostProcessVolume& Volume : World->GetPostProcessVolumeIterator())
	{
		if (auto* Comp = Cast<UPostProcessComponent>(&Volume))
		{
			if (!Comp->Settings.WeightedBlendables.Array.IsEmpty())
			{
				GuardBlendableArray(Comp, Comp->Settings.WeightedBlendables.Array, SuppressedVolumeEntries);
			}
		}
		else if (auto* Vol = Cast<APostProcessVolume>(&Volume))
		{
			if (!Vol->Settings.WeightedBlendables.Array.IsEmpty())
			{
				GuardBlendableArray(Vol, Vol->Settings.WeightedBlendables.Array, SuppressedVolumeEntries);
			}
		}
	}

	if (!SuppressedVolumeEntries.IsEmpty())
	{
		SuppressedVolumeEntries.RemoveAllSwap([](const FSuppressedEntry& Entry)
		{
			return !Entry.Owner.IsValid() || !Entry.Material.IsValid();
		});
	}
}

void UFPSPostProcessShaderGuardSubsystem::GuardBlendableArray(
	UObject* Owner, TArray<FWeightedBlendable>& Blendables, TArray<FSuppressedEntry>& Tracked)
{
	UWorld* World = GetWorld();
	const bool bGuardEnabled = FPSPostProcessGuard::IsGuardEnabled();

	for (FWeightedBlendable& Entry : Blendables)
	{
		auto* Material = Cast<UMaterialInterface>(Entry.Object);
		if (!Material || !FPSPostProcessGuard::IsPostProcessDomainMaterial(Material))
		{
			continue;
		}

		const int32 TrackedIdx = Tracked.IndexOfByPredicate([Owner, Material](const FSuppressedEntry& Item)
		{
			return Item.Owner.Get() == Owner && Item.Material.Get() == Material;
		});

		const bool bReady = !bGuardEnabled || IsMaterialReady(World, Material);
		if (!bReady)
		{
			if (Entry.Weight > 0.f)
			{
				if (TrackedIdx != INDEX_NONE)
				{
					Tracked[TrackedIdx].SavedWeight = Entry.Weight;
				}
				else
				{
					Tracked.Add({Owner, Material, Entry.Weight});
					if (!LoggedSuppressedMaterials.Contains(Material))
					{
						LoggedSuppressedMaterials.Add(Material);
						UE_LOG(LogTemp, Display, TEXT("PostProcessShaderGuard: deferred volume blendable %s on %s until shaders finish compiling"),
							*Material->GetPathName(), *Owner->GetName());
					}
				}
				Entry.Weight = 0.f;
			}
		}
		else if (TrackedIdx != INDEX_NONE)
		{
			if (Entry.Weight <= 0.f)
			{
				Entry.Weight = Tracked[TrackedIdx].SavedWeight;
			}
			Tracked.RemoveAtSwap(TrackedIdx);
		}
	}
}
