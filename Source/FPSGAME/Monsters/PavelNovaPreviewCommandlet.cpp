#include "PavelNovaPreviewCommandlet.h"

#if WITH_EDITOR
#include "ScorchedFireMage.h"
#include "../UI/ColdSteelStatusModel.h"
#include "AssetCompilingManager.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Containers/Ticker.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/TextureCube.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "FXSystem.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/WorldSettings.h"
#include "HAL/IConsoleManager.h"
#include "ImageUtils.h"
#include "Misc/FileHelper.h"
#include "Misc/ScopeExit.h"
#include "NiagaraWorldManager.h"
#include "RenderingThread.h"
#include "SceneInterface.h"

namespace PavelPreview
{
	void PlaceKit(UWorld* World, const TCHAR* Path)
	{
		auto* Mesh = LoadObject<UStaticMesh>(nullptr, Path);
		if (!Mesh) return;
		auto* Actor = World->SpawnActor<AStaticMeshActor>();
		Actor->SetMobility(EComponentMobility::Movable);
		auto* Part = Actor->GetStaticMeshComponent();
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetCastShadow(false);
		Part->SetStaticMesh(Mesh);
		Part->SetVisibleInRayTracing(false);
	}

	void SetStage(UWorld* World, AActor* Rig, const FVector& Floor)
	{
		// The meshes have a common authored pivot. No map or encounter is loaded.
		const FString Base = TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/");
		for (const TCHAR* Kit : { TEXT("BossArenaTerrain"), TEXT("ArenaRingAndCurb"),
			TEXT("FourCoverPillars"), TEXT("SouthBossDais"), TEXT("SouthFracturedMonolith"),
			TEXT("RuinedCrusherAndChains"), TEXT("HighBrokenGalleries") })
		{
			PlaceKit(World, *(Base + TEXT("R12_MineBossArena/Meshes/SM_CAV_R12_") + Kit));
		}
		PlaceKit(World, *(Base + TEXT("VDB_CavernShell/Meshes/SM_CAV_VDB_Room5_MineBoss")));

		auto* Sky = NewObject<USkyLightComponent>(Rig);
		Sky->SetMobility(EComponentMobility::Movable);
		Sky->SourceType = SLS_SpecifiedCubemap;
		Sky->SetCubemap(LoadObject<UTextureCube>(nullptr, TEXT("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")));
		Sky->SetIntensity(0.38f);
		Sky->RegisterComponent();
		USkyLightComponent::UpdateSkyCaptureContents(World);

		auto* Key = NewObject<UDirectionalLightComponent>(Rig);
		Key->SetMobility(EComponentMobility::Movable);
		Key->SetIntensity(2.25f);
		Key->SetLightColor(FLinearColor(0.56f, 0.71f, 1.f));
		Key->SetWorldRotation(FRotator(-52, -128, 0));
		Key->RegisterComponent();
		auto Pool = [Rig, Floor](FVector Offset, FLinearColor Color, float Power, float Radius)
		{
			auto* L = NewObject<UPointLightComponent>(Rig);
			L->SetMobility(EComponentMobility::Movable);
			L->SetCastShadows(false);
			L->SetIntensityUnits(ELightUnits::Unitless);
			L->bUseInverseSquaredFalloff = false;
			L->SetLightFalloffExponent(7.f);
			L->SetAttenuationRadius(Radius);
			L->SetInverseExposureBlend(0.74f);
			L->SetIntensity(Power);
			L->SetLightColor(Color);
			L->SetWorldLocation(Floor + Offset);
			L->RegisterComponent();
		};
		Pool(FVector(-235, 235, 320), FLinearColor(1.f, 0.66f, 0.36f), 13.f, 1040.f);
		Pool(FVector(120, -170, 300), FLinearColor(0.17f, 0.53f, 1.f), 24.f, 820.f);
		for (float Side : {-1.f, 1.f})
			Pool(FVector(925 * Side, -740, 260), FLinearColor(1.f, 0.38f, 0.105f), 13.f, 1150.f);
	}

	constexpr int32 Width = 1200;
	constexpr int32 Height = 800;
	bool Snap(USceneCaptureComponent2D* Camera, const FVector& Eye, const FVector& Target, float FOV,
		const FString& File)
	{
		Camera->SetWorldLocationAndRotation(Eye, (Target - Eye).Rotation());
		Camera->FOVAngle = FOV;
		Camera->GetWorld()->SendAllEndOfFrameUpdates();
		Camera->CaptureScene();
		FlushRenderingCommands();
		TArray<FColor> Pixels;
		if (!Camera->TextureTarget->GameThread_GetRenderTargetResource()->ReadPixels(Pixels)) return false;
		for (FColor& Pixel : Pixels) Pixel.A = 255;
		TArray64<uint8> PNG;
		FImageUtils::PNGCompressImageArray(Width, Height, Pixels, PNG);
		return FFileHelper::SaveArrayToFile(PNG, *File);
	}
}
#endif

int32 UPavelNovaPreviewCommandlet::Main(const FString& Params)
{
#if WITH_EDITOR
	using namespace PavelPreview;
	const FString Original = FCommandLine::Get();
	if (!FApp::CanEverRender() || Original.Contains(TEXT("ColdSteelProfile="))) return 1;
	FString Out;
	if (!FParse::Value(*Params, TEXT("Output="), Out) || Out.IsEmpty()) return 2;
	IFileManager::Get().MakeDirectory(*Out, true);
	const FString Isolated = TEXT("PavelPreviewAudit_") + FGuid::NewGuid().ToString(EGuidFormats::Digits);
	FCommandLine::Set(*(Original + TEXT(" -ColdSteelProfile=") + Isolated));
	if (auto* Delay = IConsoleManager::Get().FindConsoleVariable(TEXT("s.StreamableDelegateDelayFrames")))
		Delay->Set(0, ECVF_SetByCode);

	TStrongObjectPtr<UGameInstance> GI(NewObject<UGameInstance>(GEngine));
	GI->InitializeStandalone(TEXT("PavelPreview"));
	UWorld* W = GI->GetWorld();
	ON_SCOPE_EXIT
	{
		if (W && W->HasBegunPlay()) W->EndPlay(EEndPlayReason::Quit);
		GI->Shutdown();
		if (W) { GEngine->DestroyWorldContext(W); W->DestroyWorld(false); }
		GI.Reset();
		CollectGarbage(RF_NoFlags, true);
		FlushRenderingCommands();
		FCommandLine::Set(*Original);
	};
	const auto* Profile = GI->GetSubsystem<UColdSteelStatusModel>();
	if (!W || !W->Scene || !Profile || !Profile->IsAudit() || Profile->ProfileSlot() != TEXT("ColdSteel_") + Isolated) return 3;
	if (!W->FXSystem)
	{
		W->FXSystem = FFXSystemInterface::Create(W->GetFeatureLevel(), W->Scene);
		W->Scene->SetFXSystem(W->FXSystem.Get());
	}
	W->InitializeActorsForPlay(FURL());
	auto* Rig = W->SpawnActor<AActor>();
	const FVector Floor(5550, -16350, -420);
	SetStage(W, Rig, Floor);

	auto* Camera = NewObject<USceneCaptureComponent2D>(Rig);
	Camera->bCaptureEveryFrame = Camera->bCaptureOnMovement = false;
	Camera->bAlwaysPersistRenderingState = true;
	Camera->CaptureSource = SCS_FinalColorLDR;
	Camera->ShowFlags.SetMotionBlur(false);
	Camera->ShowFlags.SetTemporalAA(false);
	Camera->ShowFlags.SetBloom(true);
	Camera->ShowFlags.SetAtmosphere(false);
	Camera->ShowFlags.SetFog(false);
	auto& PP = Camera->PostProcessSettings;
	PP.bOverride_AutoExposureMethod = true;
	PP.AutoExposureMethod = AEM_Manual;
	PP.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
	PP.AutoExposureApplyPhysicalCameraExposure = false;
	PP.bOverride_AutoExposureBias = true;
	PP.AutoExposureBias = -1.05f;
	FParse::Value(*Params, TEXT("Bias="), PP.AutoExposureBias);
	PP.bOverride_BloomIntensity = true;
	PP.BloomIntensity = 0.42f;
	PP.bOverride_VignetteIntensity = true;
	PP.VignetteIntensity = 0.35f;
	auto* RT = NewObject<UTextureRenderTarget2D>(Camera);
	RT->InitCustomFormat(Width, Height, PF_B8G8R8A8, false);
	RT->UpdateResourceImmediate(true);
	Camera->TextureTarget = RT;
	Camera->RegisterComponent();

	const FTransform Pose(FRotator(0, 90, 0), Floor + FVector(0, 0, 103));
	auto* Mage = W->SpawnActorDeferred<AScorchedFireMage>(AScorchedFireMage::StaticClass(), Pose,
		nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (!Mage) return 4;
	Mage->AutoPossessAI = EAutoPossessAI::Disabled;
	Mage->FinishSpawning(Pose);
	W->GetWorldSettings()->NotifyBeginPlay();
	if (!Mage->HasActorBegunPlay()) Mage->DispatchBeginPlay();
	Mage->GetCharacterMovement()->DisableMovement();
	auto Step = [W]()
	{
		++GFrameCounter;
		W->Tick(LEVELTICK_All, 1.f / 60.f);
		if (auto* Manager = FNiagaraWorldManager::Get(W)) Manager->FlushComputeAndDeferredQueues(true);
		W->SendAllEndOfFrameUpdates();
	};
	for (int32 I = 0; I < 24; ++I)
	{
		FlushAsyncLoading();
		FTSTicker::GetCoreTicker().Tick(1.f / 60.f);
		if (I % 6 == 0) FAssetCompilingManager::Get().FinishAllCompilation();
		Step();
	}
	if (!IsValid(Mage) || !Mage->bVisualReady || !Mage->CustomHeadMesh) return 5;
	Mage->ForEachComponent<USkeletalMeshComponent>(false, [](USkeletalMeshComponent* Part)
	{
		Part->bEnableUpdateRateOptimizations = false;
		Part->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
		Part->SetForcedLOD(1);
	});
	Camera->SetWorldLocationAndRotation(Floor + FVector(0, 700, 200), FRotator(0,-90,0));
	for (int32 I = 0; I < 36; ++I)
	{
		Step();
		if (I % 6 == 0) { Camera->CaptureScene(); FlushRenderingCommands(); }
	}
	FAssetCompilingManager::Get().FinishAllCompilation();
	// Queue one production cast in the empty preview world. No damage input, AI, player or map.
	const bool bSlamView = FParse::Param(*Params, TEXT("SlamView"));
	const bool bDomeView = bSlamView || FParse::Param(*Params, TEXT("DomeView"));
	UE_LOG(LogTemp, Display, TEXT("PAVEL_PREVIEW capturing at %s"), *Out);
	for (int32 Frame = 0; Frame < (bSlamView ? 396 : 384); ++Frame)
	{
		if (Frame == 18)
		{
			Mage->NovaPhasesReached = 1;
			Mage->TryStartCrystalNova();
		}
		Step();
		const float T = (Frame - 17.f) / 60.f;
		if (Frame % 2 == 0)
		{
			const float Pull = FMath::SmoothStep(bSlamView ? .74f : .15f, bDomeView ? 2.42f : 2.9f, T);
			const float Impact = FMath::SmoothStep(bSlamView ? 4.98f : 4.47f, 5.42f, T);
			const float Dist = bSlamView ? 542.f+410.f*Pull+440.f*Impact :
				504.f + (bDomeView ? 448.f : 240.f) * Pull + 370.f * Impact;
			const float Angle = bSlamView ? -.62f+.072f*T : 0.39f - 0.055f * T;
			const float EyeZ = 168.f + (bDomeView ? 202.f : 76.f) * Pull + 248.f * Impact;
			const FVector Eye = Floor + FVector(Dist * FMath::Sin(Angle), Dist * FMath::Cos(Angle), EyeZ);
			const FVector Aim = Floor + FVector(0, 0, bDomeView ? 143.f-43.f*Pull : 165.f+61.f*Pull-60.f*Impact);
			if (!Snap(Camera, Eye, Aim, 59.f, Out / FString::Printf(TEXT("cast_%04d.png"), Frame / 2))) return 6;
			if (!bSlamView && !Snap(Camera, Floor + FVector(210, 220, 160), Floor + FVector(0, 0, 155), 56.f,
				Out / FString::Printf(TEXT("pose_%04d.png"), Frame / 2))) return 8;
		}
		if (bSlamView)
		{
			// Keep the ferrule and extended crown in the same fixed composition.
			const FVector Eye = Floor + FVector(254, 508, 143);
			const FVector Aim = Floor + FVector(-18, 24, 146);
			if (!Snap(Camera, Eye, Aim, 52.f,
				Out / FString::Printf(TEXT("pose_%04d.png"), Frame))) return 8;
		}
		if (Frame >= 270)
		{
			const FVector Eye = Floor + FVector(545, 1260, 1580);
			if (!Snap(Camera, Eye, Floor + FVector(0, 0, 100), 80.f,
				Out / FString::Printf(TEXT("wave_%04d.png"), Frame - 270))) return 7;
		}
	}
	UE_LOG(LogTemp, Display, TEXT("PAVEL_PREVIEW complete"));
	Mage->Destroy();
	return 0;
#else
	return 1;
#endif
}
