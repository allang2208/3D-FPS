#include "DungeonAttributeCheck.h"

#include "DungeonEventPoolRouter.h"
#include "DungeonRandomEventNode.h"
#include "../UI/ColdSteelStatusModel.h"

#if WITH_EDITOR
#include "MineCavernDungeonGenerator.h"
#include "../NPC/ChapelDialogueComponent.h"
#include "../UI/ColdSteelDungeonEventDialogue.h"
#include "../UI/ColdSteelDungeonMap.h"
#include "../UI/ColdSteelNpcDialogue.h"
#include "../UI/ColdSteelNpcDialogueSpeech.h"
#include "../UI/ColdSteelNpcDialogueTheme.h"
#include "../UI/ColdSteelUIStyle.h"
#include "../UI/SColdSteelWorldMap.h"
#include "AssetCompilingManager.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/LocalPlayer.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Widgets/SBoxPanel.h"
#include "Async/TaskGraphInterfaces.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/Texture2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/PlatformFileManager.h"
#include "ImageUtils.h"
#include "InputCoreTypes.h"
#include "Interfaces/ISlateRHIRendererModule.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Misc/ScopeExit.h"
#include "Modules/ModuleManager.h"
#include "RenderingThread.h"
#include "Slate/SceneViewport.h"
#include "Slate/WidgetRenderer.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SDPIScaler.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/SOverlay.h"
#include "Widgets/SViewport.h"
#endif

namespace DungeonAttributeCheck
{
FName GetAttributeKey(EDungeonCheckAttribute Attr)
{
	switch (Attr)
	{
	case EDungeonCheckAttribute::Strength:     return FName(TEXT("str"));
	case EDungeonCheckAttribute::Agility:      return FName(TEXT("dex"));
	case EDungeonCheckAttribute::Intelligence: return FName(TEXT("intt"));
	case EDungeonCheckAttribute::Constitution: return FName(TEXT("con"));
	case EDungeonCheckAttribute::Spirit:       return FName(TEXT("wis"));
	case EDungeonCheckAttribute::Luck:         return FName(TEXT("luck"));
	default:                                   return NAME_None;
	}
}

FString GetAttributeDisplayName(EDungeonCheckAttribute Attr)
{
	switch (Attr)
	{
	case EDungeonCheckAttribute::Strength:     return TEXT("力量");
	case EDungeonCheckAttribute::Agility:      return TEXT("敏捷");
	case EDungeonCheckAttribute::Intelligence: return TEXT("智力");
	case EDungeonCheckAttribute::Constitution: return TEXT("体质");
	case EDungeonCheckAttribute::Spirit:       return TEXT("精神");
	case EDungeonCheckAttribute::Luck:         return TEXT("幸运");
	default:                                   return TEXT("属性");
	}
}

double ApplySoftBounds(double RawRate, const FDungeonAttributeCheckConfig& Config)
{
	const double MinRate = FMath::IsFinite(Config.MinSuccessRate) ? Config.MinSuccessRate : 5.0;
	const double MaxRate = FMath::Max(MinRate, FMath::IsFinite(Config.MaxSuccessRate) ? Config.MaxSuccessRate : 95.0);
	const double SoftMin = FMath::Clamp(FMath::IsFinite(Config.SoftMinStart) ? Config.SoftMinStart : 20.0, MinRate, MaxRate);
	const double SoftMax = FMath::Clamp(FMath::IsFinite(Config.SoftMaxStart) ? Config.SoftMaxStart : 80.0, SoftMin, MaxRate);

	double Rate = FMath::IsFinite(RawRate) ? RawRate : MinRate;
	if (Rate < SoftMin)
	{
		const double Span = SoftMin - MinRate;
		Rate = (Span > 0.0)
			? (MinRate + Span * FMath::Exp((Rate - SoftMin) / Span))
			: MinRate;
	}
	else if (Rate > SoftMax)
	{
		const double Span = MaxRate - SoftMax;
		Rate = (Span > 0.0)
			? (MaxRate - Span * FMath::Exp(-(Rate - SoftMax) / Span))
			: MaxRate;
	}

	return FMath::Clamp(Rate, MinRate, MaxRate);
}

FDungeonAttributeCheckPreview EvaluatePreview(
	const UColdSteelStatusModel* Model,
	EDungeonCheckAttribute Attr,
	double BaseRate,
	const FDungeonAttributeCheckConfig& Config)
{
	FDungeonAttributeCheckPreview Out;
	Out.Attribute = Attr;
	Out.BaseRate = FMath::IsFinite(BaseRate) ? BaseRate : Config.BaseSuccessRate;

	const FName Key = GetAttributeKey(Attr);
	const double RawAttr = (Model && !Key.IsNone()) ? Model->Attribute(Key) : 0.0;
	Out.AttrValue = FMath::IsFinite(RawAttr) ? RawAttr : 0.0;

	const double Mult = FMath::IsFinite(Config.AttrMultiplier) ? Config.AttrMultiplier : 1.0;
	Out.RawRate = Out.BaseRate + Out.AttrValue * Mult;
	Out.FinalRatePct = ApplySoftBounds(Out.RawRate, Config);
	return Out;
}

FDungeonAttributeCheckResult ExecuteRoll(
	const UColdSteelStatusModel* Model,
	EDungeonCheckAttribute Attr,
	double BaseRate,
	FRandomStream& Rng,
	const FDungeonAttributeCheckConfig& Config)
{
	FDungeonAttributeCheckResult Res;
	Res.Preview = EvaluatePreview(Model, Attr, BaseRate, Config);
	Res.RollPct = static_cast<double>(Rng.FRand()) * 100.0;
	Res.bSuccess = (Res.RollPct < Res.Preview.FinalRatePct);
	return Res;
}

FString FormatChoiceTag(const FDungeonAttributeCheckPreview& Preview, const FString& ExtraHint)
{
	const FString AttrName = GetAttributeDisplayName(Preview.Attribute);
	const int32 RoundedPct = FMath::RoundToInt(Preview.FinalRatePct);
	if (ExtraHint.IsEmpty())
	{
		return FString::Printf(TEXT("%s检定 · %d%%"), *AttrName, RoundedPct);
	}
	return FString::Printf(TEXT("%s检定 · %d%% · %s"), *AttrName, RoundedPct, *ExtraHint);
}

FString FormatResultLine(const FDungeonAttributeCheckResult& Result)
{
	const FString AttrName = GetAttributeDisplayName(Result.Preview.Attribute);
	const int32 AttrPts = FMath::RoundToInt(Result.Preview.AttrValue);
	return FString::Printf(
		TEXT("【%s】%s检定（%d 点 → %.1f%% 成功率，掷出 %.1f）"),
		Result.bSuccess ? TEXT("检定成功") : TEXT("检定失败"),
		*AttrName,
		AttrPts,
		Result.Preview.FinalRatePct,
		Result.RollPct);
}
}

FString UDungeonEventSystemTools::RunAttributeCheckAndPoolSelfTest()
{
	using namespace DungeonAttributeCheck;
	using namespace DungeonEventPoolRouter;

	// 1) Verify F-CHECK-RATE exponential soft-bounds & C1 continuity
	const double R_Neg20 = ApplySoftBounds(-20.0);
	const double R_20    = ApplySoftBounds(20.0);
	const double R_50    = ApplySoftBounds(50.0);
	const double R_80    = ApplySoftBounds(80.0);
	const double R_110   = ApplySoftBounds(110.0);
	const double R_300   = ApplySoftBounds(300.0);

	const bool bSoftBoundsOk =
		(R_Neg20 >= 5.0 && R_Neg20 < 7.0)
		&& FMath::IsNearlyEqual(R_20, 20.0, 1e-6)
		&& FMath::IsNearlyEqual(R_50, 50.0, 1e-6)
		&& FMath::IsNearlyEqual(R_80, 80.0, 1e-6)
		&& (R_110 > 92.5 && R_110 < 93.5) // 95 - 15*exp(-2) ~= 92.97
		&& (R_300 <= 95.0 && R_300 > 94.99);

	// 2) Verify 1000-seed 8-room AbandonedMine two-pool distribution (expected ~30% Universal / ~70% Exclusive)
	constexpr int32 NumSeeds = 1000;
	constexpr int32 RoomsPerRun = 8;
	int64 TotalUniversal = 0;
	int64 TotalExclusive = 0;
	int64 CartCount = 0;
	int64 LedgerCount = 0;
	int64 CrystalCount = 0;
	int64 DynamiteCount = 0;
	int64 ToxicGasCount = 0;
	int64 RationCacheCount = 0;
	int64 CanaryCageCount = 0;
	int64 SpiritShrineCount = 0;
	int64 KarstSpringCount = 0;
	int64 LanternCodeCount = 0;
	int32 UniversalDupRuns = 0;
	int32 ExclusiveDupRuns = 0;

	for (int32 s = 0; s < NumSeeds; ++s)
	{
		const int32 Seed = 48000 + s * 17;
		const TArray<FDungeonPlannedEvent> Plan = PlanRoomEvents(EDungeonEventScope::AbandonedMine, RoomsPerRun, Seed);
		TSet<FName> SeenUniversal;
		TSet<FName> SeenExclusive;
		bool bUnivDup = false;
		bool bExclDup = false;

		for (const FDungeonPlannedEvent& E : Plan)
		{
			if (E.bIsUniversal)
			{
				++TotalUniversal;
				if (SeenUniversal.Contains(E.EventId))
				{
					bUnivDup = true;
				}
				SeenUniversal.Add(E.EventId);
			}
			else
			{
				++TotalExclusive;
				if (SeenExclusive.Contains(E.EventId))
				{
					bExclDup = true;
				}
				SeenExclusive.Add(E.EventId);
				if (E.EventId == FName(TEXT("abandonedOreCart"))) { ++CartCount; }
				if (E.EventId == FName(TEXT("foremanLedger"))) { ++LedgerCount; }
				if (E.EventId == FName(TEXT("exposedCrystalVein"))) { ++CrystalCount; }
				if (E.EventId == FName(TEXT("dynamiteMagazine"))) { ++DynamiteCount; }
				if (E.EventId == FName(TEXT("toxicGasVent"))) { ++ToxicGasCount; }
				if (E.EventId == FName(TEXT("minersRationCache"))) { ++RationCacheCount; }
				if (E.EventId == FName(TEXT("canaryCage"))) { ++CanaryCageCount; }
				if (E.EventId == FName(TEXT("mineSpiritShrine"))) { ++SpiritShrineCount; }
				if (E.EventId == FName(TEXT("karstMineralSpring"))) { ++KarstSpringCount; }
				if (E.EventId == FName(TEXT("lanternCode"))) { ++LanternCodeCount; }
			}
		}
		if (bUnivDup) { ++UniversalDupRuns; }
		if (bExclDup) { ++ExclusiveDupRuns; }
	}

	const double UnivPct = (100.0 * static_cast<double>(TotalUniversal)) / static_cast<double>(NumSeeds * RoomsPerRun);
	const double ExclPct = (100.0 * static_cast<double>(TotalExclusive)) / static_cast<double>(NumSeeds * RoomsPerRun);
	const bool bBalancedCounts =
		CartCount >= 460 && LedgerCount >= 460 && CrystalCount >= 460
		&& DynamiteCount >= 460 && ToxicGasCount >= 460 && RationCacheCount >= 460
		&& CanaryCageCount >= 460 && SpiritShrineCount >= 460 && KarstSpringCount >= 460
		&& LanternCodeCount >= 460;
	const bool bPoolOk =
		(UnivPct >= 27.0 && UnivPct <= 33.0)
		&& (ExclPct >= 67.0 && ExclPct <= 73.0)
		&& (UniversalDupRuns == 0)
		&& (ExclusiveDupRuns == 0)
		&& bBalancedCounts;

	return FString::Printf(
		TEXT("{\"soft_bounds_ok\":%s,\"rates\":{\"r_m20\":%.3f,\"r_20\":%.3f,\"r_50\":%.3f,\"r_80\":%.3f,\"r_110\":%.3f,\"r_300\":%.3f},\"pool_ok\":%s,\"seeds\":%d,\"univ_pct\":%.2f,\"excl_pct\":%.2f,\"cart_total\":%lld,\"ledger_total\":%lld,\"crystal_total\":%lld,\"dynamite_total\":%lld,\"toxic_gas_total\":%lld,\"ration_cache_total\":%lld,\"canary_cage_total\":%lld,\"mine_spirit_shrine_total\":%lld,\"karst_spring_total\":%lld,\"lantern_code_total\":%lld,\"univ_dup_runs\":%d,\"excl_dup_runs\":%d}"),
		bSoftBoundsOk ? TEXT("true") : TEXT("false"),
		R_Neg20, R_20, R_50, R_80, R_110, R_300,
		bPoolOk ? TEXT("true") : TEXT("false"),
		NumSeeds, UnivPct, ExclPct, CartCount, LedgerCount, CrystalCount, DynamiteCount, ToxicGasCount, RationCacheCount, CanaryCageCount, SpiritShrineCount, KarstSpringCount, LanternCodeCount, UniversalDupRuns, ExclusiveDupRuns);
}

FString UDungeonEventSystemTools::CaptureDialogueLayoutQA(const FString& OutputDir, const FString& OptionalBackdropPng)
{
#if !WITH_EDITOR
	return TEXT("{\"ok\":false,\"reason\":\"editor_only\"}");
#else
	class FDialogueQAViewport final : public FSceneViewport
	{
	public:
		using FSceneViewport::FSceneViewport;
		FIntPoint Pixels{ 1920, 1080 };
		virtual FIntPoint GetSizeXY() const override { return Pixels; }
	};

	if (!FSlateApplication::IsInitialized())
	{
		auto& SlateRhiModule = FModuleManager::LoadModuleChecked<ISlateRHIRendererModule>(TEXT("SlateRHIRenderer"));
		FSlateApplication::InitializeAsStandaloneApplication(SlateRhiModule.CreateSlateRHIRenderer());
	}

	IFileManager::Get().MakeDirectory(*OutputDir, true);

	const FString Profile = TEXT("DialogueLayoutQA_") + FGuid::NewGuid().ToString(EGuidFormats::Digits);
	const FString OriginalCmd = FCommandLine::Get();
	FCommandLine::Set(*(OriginalCmd + TEXT(" -ColdSteelProfile=") + Profile));
	TStrongObjectPtr<UGameInstance> GI(NewObject<UGameInstance>(GEngine));
	GI->InitializeStandalone(TEXT("DialogueLayoutQA"));
	FCommandLine::Set(*OriginalCmd);
	UWorld* World = GI->GetWorld();
	if (!World) return TEXT("{\"ok\":false,\"reason\":\"no_world\"}");
	ON_SCOPE_EXIT
	{
		GI->Shutdown();
		GEngine->DestroyWorldContext(World);
		World->DestroyWorld(false);
	};

	auto& Context = GEngine->GetWorldContextFromWorldChecked(World);
	auto* Client = NewObject<UGameViewportClient>(GEngine);
	FDialogueQAViewport View{ TSharedPtr<SViewport>() };
	Context.GameViewport = Client;
	Client->Viewport = &View;
	ON_SCOPE_EXIT
	{
		Client->Viewport = nullptr;
		Context.GameViewport = nullptr;
	};

	TStrongObjectPtr<UTexture2D> Backdrop;
	FSlateBrush BackdropBrush;
	if (!OptionalBackdropPng.IsEmpty() && FPaths::FileExists(OptionalBackdropPng))
	{
		Backdrop.Reset(FImageUtils::ImportFileAsTexture2D(OptionalBackdropPng));
		if (Backdrop.IsValid())
		{
			BackdropBrush.SetResourceObject(Backdrop.Get());
			BackdropBrush.SetImageSize(FVector2D(Backdrop->GetSizeX(), Backdrop->GetSizeY()));
			BackdropBrush.DrawAs = ESlateBrushDrawType::Image;
		}
	}

	auto CollectBoundsAudit = [](const TSharedRef<SWidget>& Root, FVector2D ViewportSz, int32& OutButtons, float& OutMaxOverflowPx, FVector2D& OutCardSize)
	{
		OutButtons = 0;
		OutMaxOverflowPx = 0.f;
		OutCardSize = FVector2D::ZeroVector;
		FSlateRect CardRect(0.f, 0.f, float(ViewportSz.X), float(ViewportSz.Y));
		bool bFoundCard = false;

		TFunction<void(const TSharedRef<SWidget>&)> Walk = [&](const TSharedRef<SWidget>& W)
		{
			const FGeometry& G = W->GetPaintSpaceGeometry();
			const FVector2D Local = G.GetLocalSize();
			if (!bFoundCard && W->GetTypeAsString() == TEXT("SBackgroundBlur") && Local.X > 300.f && Local.Y > 140.f)
			{
				CardRect = G.GetLayoutBoundingRect();
				OutCardSize = FVector2D(CardRect.Right - CardRect.Left, CardRect.Bottom - CardRect.Top);
				bFoundCard = true;
			}
			if (W->GetTypeAsString() == TEXT("SButton") && W->GetVisibility().IsVisible() && Local.X > 40.f && Local.Y > 24.f)
			{
				const FSlateRect R = G.GetLayoutBoundingRect();
				if (R.Right > R.Left + 1.f && R.Bottom > R.Top + 1.f)
				{
					++OutButtons;
					if (bFoundCard)
					{
						OutMaxOverflowPx = FMath::Max(OutMaxOverflowPx, FMath::Max(0.f, CardRect.Left - R.Left));
						OutMaxOverflowPx = FMath::Max(OutMaxOverflowPx, FMath::Max(0.f, R.Right - CardRect.Right));
						OutMaxOverflowPx = FMath::Max(OutMaxOverflowPx, FMath::Max(0.f, CardRect.Top - R.Top));
						OutMaxOverflowPx = FMath::Max(OutMaxOverflowPx, FMath::Max(0.f, R.Bottom - CardRect.Bottom));
					}
					OutMaxOverflowPx = FMath::Max(OutMaxOverflowPx, FMath::Max(0.f, R.Right - float(ViewportSz.X)));
					OutMaxOverflowPx = FMath::Max(OutMaxOverflowPx, FMath::Max(0.f, R.Bottom - float(ViewportSz.Y)));
				}
			}
			FChildren* Kids = W->GetChildren();
			if (!Kids) return;
			for (int32 i = 0; i < Kids->Num(); ++i)
			{
				Walk(Kids->GetChildAt(i));
			}
		};
		Walk(Root);
	};

	FWidgetRenderer Renderer(true, true);
	FString CasesJson;
	bool bAllOk = true;

	auto RenderCase = [&](const TCHAR* Name, UUserWidget* Widget, int32 W, int32 H)
	{
		View.Pixels = FIntPoint(W, H);
		const FVector2D Size(W, H);
		TSharedRef<SWidget> ContentWidget = Widget->TakeWidget();
		TSharedRef<SOverlay> Layer = SNew(SOverlay);
		if (Backdrop.IsValid())
		{
			Layer->AddSlot()[SNew(SScaleBox).Stretch(EStretch::ScaleToFill)[SNew(SImage).Image(&BackdropBrush)]];
		}
		else
		{
			static const FSlateBrush DarkBg = FSlateBrush();
			Layer->AddSlot()[SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(FLinearColor(0.06f, 0.07f, 0.085f, 1.f))];
		}
		Layer->AddSlot()
		[
			SNew(SDPIScaler)
			.DPIScale_Lambda([Widget] { return UWidgetLayoutLibrary::GetViewportScale(Widget); })
			[ContentWidget]
		];

		// Reveal intro immediately via real Space key press on SWidget so choices deck renders visibly
		const FKeyEvent SpaceKey(EKeys::SpaceBar, FModifierKeysState(), 0, false, 0, 0);
		for (int32 k = 0; k < 4; ++k)
		{
			ContentWidget->OnPreviewKeyDown(FGeometry(), SpaceKey);
		}

		TStrongObjectPtr<UTextureRenderTarget2D> Target(FWidgetRenderer::CreateTargetFor(Size, TF_Bilinear, false));
		for (int32 f = 0; f < 10; ++f)
		{
			Renderer.DrawWidget(Target.Get(), Layer, Size, 0.04f);
			FTaskGraphInterface::Get().ProcessThreadUntilIdle(ENamedThreads::GameThread);
		}
		FlushRenderingCommands();

		int32 BtnCount = 0;
		float MaxOverflow = 0.f;
		FVector2D CardSz = FVector2D::ZeroVector;
		CollectBoundsAudit(ContentWidget, Size, BtnCount, MaxOverflow, CardSz);
		const bool bCaseOk = (BtnCount >= 2 && MaxOverflow <= 1.0f && CardSz.X > 300.f);
		if (!bCaseOk) bAllOk = false;

		TArray<FColor> Pixels;
		FReadSurfaceDataFlags ReadFlags(RCM_UNorm);
		ReadFlags.SetLinearToGamma(false);
		if (FTextureRenderTargetResource* Res = Target->GameThread_GetRenderTargetResource())
		{
			Res->ReadPixels(Pixels, ReadFlags);
		}
		for (FColor& P : Pixels) P.A = 255;

		TArray64<uint8> PngBytes;
		FImageUtils::PNGCompressImageArray(W, H, Pixels, PngBytes);
		const FString OutPath = FPaths::Combine(OutputDir, FString(Name) + TEXT(".png"));
		FFileHelper::SaveArrayToFile(PngBytes, *OutPath);

		if (!CasesJson.IsEmpty()) CasesJson += TEXT(",");
		CasesJson += FString::Printf(
			TEXT("{\"name\":\"%s\",\"w\":%d,\"h\":%d,\"card_w\":%.1f,\"card_h\":%.1f,\"buttons\":%d,\"max_overflow_px\":%.2f,\"ok\":%s}"),
			Name, W, H, CardSz.X, CardSz.Y, BtnCount, MaxOverflow, bCaseOk ? TEXT("true") : TEXT("false"));
	};

	// 1-4: Dungeon Random Event Dialogues (foremanLedger 1080p & 720p PIE, goddessStatue 1080p, demonStatue 720p)
	auto SpawnEventAndRender = [&](const FName& EventId, const TCHAR* Name, int32 W, int32 H)
	{
		ADungeonRandomEventNode* Node = World->SpawnActor<ADungeonRandomEventNode>();
		Node->ConfigureEvent(EventId, TEXT("M4"), 48232, TEXT("D"));
		TStrongObjectPtr<UColdSteelDungeonEventDialogue> Dlg(NewObject<UColdSteelDungeonEventDialogue>(World));
		Dlg->Initialize();
		Dlg->Configure(Node, [](int32) {}, [] {});
		RenderCase(Name, Dlg.Get(), W, H);
		Node->Destroy();
	};

	SpawnEventAndRender(FName(TEXT("foremanLedger")), TEXT("01_ForemanLedger_1920x1080"), 1920, 1080);
	SpawnEventAndRender(FName(TEXT("foremanLedger")), TEXT("02_ForemanLedger_1280x720_PIE"), 1280, 720);
	SpawnEventAndRender(FName(TEXT("goddessStatue")), TEXT("03_GoddessStatue_1920x1080"), 1920, 1080);
	SpawnEventAndRender(FName(TEXT("demonStatue")), TEXT("04_DemonStatue_1280x720_PIE"), 1280, 720);

	// 5-6: NPC Dialogue (Chapel Nun main page at 1080p & 720p PIE)
	auto RenderNpcCase = [&](const TCHAR* Name, int32 W, int32 H)
	{
		AActor* Owner = World->SpawnActor<AActor>();
		auto* Conv = NewObject<UChapelDialogueComponent>(Owner);
		Owner->AddInstanceComponent(Conv);
		Conv->RegisterComponent();
		TStrongObjectPtr<UColdSteelNpcDialogue> NpcDlg(NewObject<UColdSteelNpcDialogue>(World));
		NpcDlg->Initialize();
		NpcDlg->Configure(Conv, /*bInResumeFromExternalPanel=*/true);
		RenderCase(Name, NpcDlg.Get(), W, H);
		Owner->Destroy();
	};

	RenderNpcCase(TEXT("05_NpcChapelNun_1920x1080"), 1920, 1080);
	RenderNpcCase(TEXT("06_NpcChapelNun_1280x720_PIE"), 1280, 720);

	// 7: Dedicated 4-tier probability color spectrum showcase (Low -> High = Red -> Yellow -> Blue -> Green)
	{
		using namespace ColdSteelNpcDialogueTheme;
		const int32 W = 1920, H = 1080;
		View.Pixels = FIntPoint(W, H);
		const FVector2D Size(W, H);

		TArray<FColdSteelSpokenPassage> Passages;
		FColdSteelSpokenPassage Intro;
		Intro.Text = TEXT("暗红微光笼罩着饱经矿尘侵蚀的工头值班木案。厚重黑皮账本被粗大熟铁链死死锁在斜案之上，下方展示四档检定成功率背景分色：低（红 <40%）→ 中（黄 40–59%）→ 较高（蓝 60–79%）→ 高（绿 ≥80%）。");
		Intro.Kind = EColdSteelSpeechKind::Appearance;
		Intro.bKeepWhole = true;
		Passages.Add(MoveTemp(Intro));

		TSharedRef<SColdSteelNpcSpeech> DemoSpeech = SNew(SColdSteelNpcSpeech).Passages(MoveTemp(Passages)).bAutoAdvance(false);
		DemoSpeech->RevealOrAdvance();

		auto MakeTierBtn = [](const TCHAR* Key, const TCHAR* Label, const TCHAR* Detail, const TCHAR* Badge, float Rate)
		{
			FRichChoiceSpec S;
			S.Shortcut = Key;
			S.Label = Label;
			S.DetailHint = Detail;
			S.CheckBadge = Badge;
			S.SuccessRatePct = Rate;
			S.bShowStarGlyph = true;
			return MakeRichChoiceButton(S);
		};

		TSharedRef<SVerticalBox> TierList = SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()[MakeTierBtn(TEXT("1"), TEXT("低成功率选项示例（< 40% · 红色背景）"), TEXT("成功：取回克扣的矿区物资 · 失败：施加「工头债印」（魔攻 -15%，持续 10 分钟）"), TEXT("智力检定 · 25%"), 25.f)]
			+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 6.f, 0.f, 0.f)[MakeTierBtn(TEXT("2"), TEXT("中成功率选项示例（40–59% · 黄色背景）"), TEXT("成功：获得「矿工谢意」（双防 +15%，持续 10 分钟） · 失败：惊动工头精英伏击"), TEXT("精神检定 · 50%"), 50.f)]
			+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 6.f, 0.f, 0.f)[MakeTierBtn(TEXT("3"), TEXT("较高成功率选项示例（60–79% · 蓝色背景）"), TEXT("成功：取得强化石与灵魂 · 失败：车斗滑坠造成 10% 真实伤害"), TEXT("力量检定 · 70%"), 70.f)]
			+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 6.f, 0.f, 0.f)[MakeTierBtn(TEXT("4"), TEXT("高成功率选项示例（≥ 80% · 绿色背景）"), TEXT("成功：安全搜出应急药水与灵魂 · 失败：惊动暗处矿工伏击"), TEXT("感知检定 · 88%"), 88.f)];

		TSharedRef<SVerticalBox> DemoBody = SNew(SVerticalBox)
			+ SVerticalBox::Slot().FillHeight(1.f)[SNew(SBox).MinDesiredHeight(72.f)[DemoSpeech]]
			+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 6.f, 0.f, 0.f)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 0.f, 0.f, 7.f)[SNew(SBox).HeightOverride(1.f)[Rule(ColdSteelUI::Gray(222, 30))]]
				+ SVerticalBox::Slot().AutoHeight()[TierList]
			];

		FDialogueShellSpec Shell;
		Shell.DisplayName = TEXT("检定成功率四档分色预览");
		Shell.RoleTag = TEXT("红 <40% · 黄 40–59% · 蓝 60–79% · 绿 ≥80%");
		Shell.Accent = EDialogueAccent::Gold;
		Shell.bTallPage = true;
		Shell.bShowHeaderExit = true;
		Shell.Body = DemoBody;
		Shell.InitialOpenAnim = 1.f;
		Shell.bAnimApplied = true;

		// Use a temporary UserWidget owner so WrapDialogueShell computes exact 1920x1080 metrics
		TStrongObjectPtr<UColdSteelDungeonEventDialogue> DummyOwner(NewObject<UColdSteelDungeonEventDialogue>(World));
		DummyOwner->Initialize();
		const FDialogueShellHandles Hnd = WrapDialogueShell(DummyOwner.Get(), Shell);

		TSharedRef<SOverlay> Layer = SNew(SOverlay);
		if (Backdrop.IsValid())
		{
			Layer->AddSlot()[SNew(SScaleBox).Stretch(EStretch::ScaleToFill)[SNew(SImage).Image(&BackdropBrush)]];
		}
		Layer->AddSlot()
		[
			SNew(SDPIScaler)
			.DPIScale_Lambda([Owner = DummyOwner.Get()] { return UWidgetLayoutLibrary::GetViewportScale(Owner); })
			[Hnd.Root.ToSharedRef()]
		];

		TStrongObjectPtr<UTextureRenderTarget2D> Target(FWidgetRenderer::CreateTargetFor(Size, TF_Bilinear, false));
		for (int32 f = 0; f < 6; ++f)
		{
			Renderer.DrawWidget(Target.Get(), Layer, Size, 0.04f);
			FTaskGraphInterface::Get().ProcessThreadUntilIdle(ENamedThreads::GameThread);
		}
		FlushRenderingCommands();

		int32 BtnCount = 0;
		float MaxOverflow = 0.f;
		FVector2D CardSz = FVector2D::ZeroVector;
		CollectBoundsAudit(Hnd.Root.ToSharedRef(), Size, BtnCount, MaxOverflow, CardSz);
		const bool bCaseOk = (BtnCount >= 4 && MaxOverflow <= 1.0f);
		if (!bCaseOk) bAllOk = false;

		TArray<FColor> Pixels;
		FReadSurfaceDataFlags ReadFlags(RCM_UNorm);
		ReadFlags.SetLinearToGamma(false);
		if (FTextureRenderTargetResource* Res = Target->GameThread_GetRenderTargetResource())
		{
			Res->ReadPixels(Pixels, ReadFlags);
		}
		for (FColor& P : Pixels) P.A = 255;
		TArray64<uint8> PngBytes;
		FImageUtils::PNGCompressImageArray(W, H, Pixels, PngBytes);
		FFileHelper::SaveArrayToFile(PngBytes, *FPaths::Combine(OutputDir, TEXT("07_CheckRateTiers_4Colors_1920x1080.png")));

		CasesJson += FString::Printf(
			TEXT(",{\"name\":\"07_CheckRateTiers_4Colors_1920x1080\",\"w\":%d,\"h\":%d,\"card_w\":%.1f,\"card_h\":%.1f,\"buttons\":%d,\"max_overflow_px\":%.2f,\"ok\":%s}"),
			W, H, CardSz.X, CardSz.Y, BtnCount, MaxOverflow, bCaseOk ? TEXT("true") : TEXT("false"));
	}

	return FString::Printf(TEXT("{\"ok\":%s,\"cases\":[%s]}"), bAllOk ? TEXT("true") : TEXT("false"), *CasesJson);
#endif
}

FString UDungeonEventSystemTools::CaptureMineCavernMapQA(const FString& OutputDir)
{
#if !WITH_EDITOR
	return TEXT("{\"ok\":false,\"reason\":\"editor_only\"}");
#else
	UWorld* World = nullptr;
	if (GEngine)
	{
		for (const FWorldContext& Ctx : GEngine->GetWorldContexts())
		{
			if (Ctx.World() && (Ctx.WorldType == EWorldType::Editor || Ctx.WorldType == EWorldType::PIE))
			{
				World = Ctx.World();
				break;
			}
		}
	}
	if (!World) return TEXT("{\"ok\":false,\"reason\":\"no_world\"}");

	AMineCavernDungeonGenerator* MineGen = nullptr;
	for (TActorIterator<AMineCavernDungeonGenerator> It(World); It; ++It)
	{
		if (IsValid(*It) && It->IsLayoutReady()) { MineGen = *It; break; }
	}
	if (!MineGen) return TEXT("{\"ok\":false,\"reason\":\"no_ready_mine_generator\"}");

	// Flush all async StaticMesh compilation & ensure every level StaticMeshComponent (including R8 terrain)
	// has live Chaos physics bodies before casting walkable silhouette probes in headless commandlets!
	FAssetCompilingManager::Get().FinishAllCompilation();
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		if (!IsValid(*It)) continue;
		TInlineComponentArray<UStaticMeshComponent*> Smcs(*It);
		for (UStaticMeshComponent* Smc : Smcs)
		{
			if (Smc && Smc->IsCollisionEnabled() && !Smc->IsPhysicsStateCreated())
			{
				Smc->RecreatePhysicsState();
			}
		}
	}

	if (!FSlateApplication::IsInitialized())
	{
		auto& SlateRhiModule = FModuleManager::LoadModuleChecked<ISlateRHIRendererModule>(TEXT("SlateRHIRenderer"));
		FSlateApplication::InitializeAsStandaloneApplication(SlateRhiModule.CreateSlateRHIRenderer());
	}

	IFileManager::Get().MakeDirectory(*OutputDir, true);

	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	APlayerController* PC = World->SpawnActor<APlayerController>(APlayerController::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SP);
	ACharacter* Pawn = World->SpawnActor<ACharacter>(ACharacter::StaticClass(), MineGen->GetMapEntryPosition() + FVector(0, 0, 100), FRotator::ZeroRotator, SP);
	if (!PC || !Pawn)
	{
		if (Pawn) Pawn->Destroy();
		if (PC) PC->Destroy();
		return TEXT("{\"ok\":false,\"reason\":\"spawn_failed\"}");
	}
	PC->Player = NewObject<ULocalPlayer>(GEngine);
	PC->SetAsLocalPlayerController();
	PC->Possess(Pawn);
	if (!PC->PlayerCameraManager)
	{
		PC->PlayerCameraManager = World->SpawnActor<APlayerCameraManager>(APlayerCameraManager::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SP);
		if (PC->PlayerCameraManager) PC->PlayerCameraManager->InitializeFor(PC);
	}
	Pawn->SetActorEnableCollision(false);

	ON_SCOPE_EXIT
	{
		if (PC && PC->PlayerCameraManager) PC->PlayerCameraManager->Destroy();
		if (Pawn) Pawn->Destroy();
		if (PC) PC->Destroy();
	};

	auto MovePawnTo = [&](const FVector& FloorPt, float YawDeg)
	{
		const float HalfH = Pawn->GetCapsuleComponent() ? Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 88.f;
		Pawn->SetActorLocation(FloorPt + FVector(0.0, 0.0, HalfH));
		if (Pawn->GetCharacterMovement()) Pawn->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
		PC->SetControlRotation(FRotator(0.f, YawDeg, 0.f));
	};

	auto Session = MakeShared<FColdSteelWorldMapSession>();
	const TArray<FMineCavernMapRoom>& Rooms = MineGen->GetMapRooms();
	const TArray<FMineCavernMapTunnel>& Tunnels = MineGen->GetMapTunnels();

	// Simulate authentic continuous player walk (R9 Split removed: R8 Camp -> Back Passage -> Tunnel 0 -> M-room 1 -> Tunnel 1 -> M-room 2)
	auto WalkSegment = [&](const FVector& From, const FVector& To, int32 Steps, float YawDeg)
	{
		for (int32 s = 0; s <= Steps; ++s)
		{
			const FVector Pt = FMath::Lerp(From, To, double(s) / double(FMath::Max(1, Steps)));
			MovePawnTo(Pt, YawDeg);
			Session->DungeonMap.Update(PC);
		}
	};

	if (Rooms.Num() >= 1 && !Tunnels.IsEmpty() && !Tunnels[0].CenterlinePoints.IsEmpty())
	{
		// Walk Camp Island -> Back Stairs -> Back Passage -> Tunnel 0 portal socket
		WalkSegment(Rooms[0].InteriorCenter, FVector(2185.0, -245.0, 185.0), 8, -15.f);
		WalkSegment(FVector(2185.0, -245.0, 185.0), FVector(2460.0, -545.0, 78.0), 6, -45.f);
		WalkSegment(FVector(2460.0, -545.0, 78.0), Tunnels[0].CenterlinePoints[0], 6, -45.f);
	}
	for (int32 r = 1; r < FMath::Min(3, Rooms.Num()); ++r)
	{
		if ((r - 1) < Tunnels.Num())
		{
			for (const FVector& Pt : Tunnels[r - 1].CenterlinePoints)
			{
				MovePawnTo(Pt, -45.f);
				Session->DungeonMap.Update(PC);
			}
		}
		MovePawnTo(Rooms[r].InteriorCenter, -45.f);
		Session->DungeonMap.Update(PC);
	}
	const int32 FinalWalkRoom = FMath::Min(2, Rooms.Num() - 1);
	MovePawnTo(Rooms[FinalWalkRoom].InteriorCenter, -65.f);
	const bool bMapReady = Session->DungeonMap.Update(PC);

	// Audit: Wall 35 cm BEHIND player on open floor (first mine room) must NOT blind open tiles ahead (Bug #1 fix verification!)
	bool bWallBehindStillRevealsFront = false;
	{
		const FVector TestCtr = (Rooms.Num() >= 2) ? Rooms[1].InteriorCenter : Rooms[FinalWalkRoom].InteriorCenter;
		MovePawnTo(TestCtr, 0.f);
		AActor* WallActor = World->SpawnActor<AActor>(AActor::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SP);
		UBoxComponent* WallBox = NewObject<UBoxComponent>(WallActor);
		WallActor->SetRootComponent(WallBox);
		WallBox->SetBoxExtent(FVector(5.f, 400.f, 180.f));
		WallBox->SetCollisionProfileName(TEXT("BlockAll"));
		WallBox->SetWorldLocation(TestCtr + FVector(-35.f, 0.f, 90.f));
		WallBox->RegisterComponent();

		FColdSteelDungeonMap WallTest;
		WallTest.Update(PC);
		bWallBehindStillRevealsFront =
			(WallTest.IsKnown(FVector2D(TestCtr + FVector(180.f, 0.f, 0.f)), 0)
			|| WallTest.IsKnown(FVector2D(TestCtr + FVector(0.f, 180.f, 0.f)), 0)
			|| WallTest.IsKnown(FVector2D(TestCtr + FVector(0.f, -180.f, 0.f)), 0))
			&& !WallTest.IsKnown(FVector2D(TestCtr + FVector(-140.f, 0.f, 0.f)), 0);
		WallActor->Destroy();
		MovePawnTo(Rooms[FinalWalkRoom].InteriorCenter, -65.f);
	}

	const int32 VisitedBefore = Session->DungeonMap.VisitedRoomCount();
	const int32 ScoutedBefore = Session->DungeonMap.ScoutedOrVisitedRoomCount() - VisitedBefore;
	const int32 TotalRooms = Session->DungeonMap.TotalRoomCount();
	const bool bBossHiddenBefore = Rooms.Num() > 0 && Session->DungeonMap.GetRoomVisibility(Rooms.Last().NodeId) == EDungeonMapNodeVisibility::Hidden;

	auto RenderMapPng = [&](const FString& FileName)
	{
		const FVector2D Size(1280.f, 720.f);
		TSharedRef<SWidget> MapWidget = MakeColdSteelWorldMap(PC, Session, FSimpleDelegate());
		FWidgetRenderer Renderer(/*bUseGammaCorrection=*/true, /*bClearTarget=*/true);
		TStrongObjectPtr<UTextureRenderTarget2D> Target(FWidgetRenderer::CreateTargetFor(Size, TF_Bilinear, false));
		for (int32 f = 0; f < 6; ++f)
		{
			Renderer.DrawWidget(Target.Get(), MapWidget, Size, 0.05f);
			FTaskGraphInterface::Get().ProcessThreadUntilIdle(ENamedThreads::GameThread);
		}
		FlushRenderingCommands();
		TArray<FColor> Pixels;
		FReadSurfaceDataFlags ReadFlags(RCM_UNorm);
		ReadFlags.SetLinearToGamma(false);
		if (FTextureRenderTargetResource* Res = Target->GameThread_GetRenderTargetResource())
		{
			Res->ReadPixels(Pixels, ReadFlags);
		}
		for (FColor& P : Pixels) P.A = 255;
		TArray64<uint8> PngBytes;
		FImageUtils::PNGCompressImageArray(1280, 720, Pixels, PngBytes);
		FFileHelper::SaveArrayToFile(PngBytes, *FPaths::Combine(OutputDir, FileName));
	};

	RenderMapPng(TEXT("01_MineMap_MidExplore_WarFog.png"));

	// Audit: gamedev F-REVEAL-NODES scouting (RevealNodesByDepth(2))
	const int32 NewlyScouted = Session->DungeonMap.RevealNodesByDepth(2);
	const int32 ScoutedAfter = Session->DungeonMap.ScoutedOrVisitedRoomCount() - Session->DungeonMap.VisitedRoomCount();
	RenderMapPng(TEXT("02_MineMap_AfterScoutRevealDepth2.png"));

	const int32 WalkableCells = Session->DungeonMap.GetMineWalkableCellCount();
	const int32 RevealedCells = Session->DungeonMap.GetMineRevealedCellCount();
	FBox2D R8Box(ForceInit), FirstMineBox(ForceInit);
	FVector2D R8Ctr = FVector2D::ZeroVector, FirstMineCtr = FVector2D::ZeroVector;
	const bool bR8Baked = Session->DungeonMap.GetRoomWalkableBounds(0, R8Box, R8Ctr);
	const bool bFirstMineBaked = Session->DungeonMap.GetRoomWalkableBounds(1, FirstMineBox, FirstMineCtr);
	const bool bAllChecksPass =
		bMapReady
		&& Session->DungeonMap.IsMineCavern()
		&& bWallBehindStillRevealsFront
		&& VisitedBefore >= 3
		&& ScoutedBefore >= 1
		&& bBossHiddenBefore
		&& NewlyScouted >= 2
		&& ScoutedAfter > ScoutedBefore
		&& bR8Baked
		&& bFirstMineBaked
		&& WalkableCells >= 2000
		&& RevealedCells >= 800;

	return FString::Printf(
		TEXT("{\"ok\":%s,\"seed\":%d,\"rooms_total\":%d,\"tunnels_total\":%d,\"visited_before\":%d,\"scouted_before\":%d,\"boss_hidden_before\":%s,\"wall_behind_reveals_front\":%s,\"reveal_depth2_added\":%d,\"scouted_after\":%d,\"r8_baked\":%s,\"first_mine_baked\":%s,\"walkable_cells\":%d,\"revealed_cells\":%d}"),
		bAllChecksPass ? TEXT("true") : TEXT("false"),
		MineGen->GeneratedSeed,
		TotalRooms,
		Tunnels.Num(),
		VisitedBefore,
		ScoutedBefore,
		bBossHiddenBefore ? TEXT("true") : TEXT("false"),
		bWallBehindStillRevealsFront ? TEXT("true") : TEXT("false"),
		NewlyScouted,
		ScoutedAfter,
		bR8Baked ? TEXT("true") : TEXT("false"),
		bFirstMineBaked ? TEXT("true") : TEXT("false"),
		WalkableCells,
		RevealedCells);
#endif
}

FString UDungeonEventSystemTools::CaptureMineScoutPulseGifFrames(const FString& OutputDir)
{
#if !WITH_EDITOR
	return TEXT("{\"ok\":false,\"reason\":\"editor_only\"}");
#else
	UWorld* World = nullptr;
	if (GEngine)
	{
		for (const FWorldContext& Ctx : GEngine->GetWorldContexts())
		{
			if (Ctx.World() && (Ctx.WorldType == EWorldType::Editor || Ctx.WorldType == EWorldType::PIE))
			{
				World = Ctx.World();
				break;
			}
		}
	}
	if (!World) return TEXT("{\"ok\":false,\"reason\":\"no_world\"}");

	AMineCavernDungeonGenerator* MineGen = nullptr;
	for (TActorIterator<AMineCavernDungeonGenerator> It(World); It; ++It)
	{
		if (IsValid(*It) && It->IsLayoutReady()) { MineGen = *It; break; }
	}
	if (!MineGen) return TEXT("{\"ok\":false,\"reason\":\"no_ready_mine_generator\"}");

	FAssetCompilingManager::Get().FinishAllCompilation();
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		if (!IsValid(*It)) continue;
		TInlineComponentArray<UStaticMeshComponent*> Smcs(*It);
		for (UStaticMeshComponent* Smc : Smcs)
		{
			if (Smc && Smc->IsCollisionEnabled() && !Smc->IsPhysicsStateCreated())
			{
				Smc->RecreatePhysicsState();
			}
		}
	}

	if (!FSlateApplication::IsInitialized())
	{
		auto& SlateRhiModule = FModuleManager::LoadModuleChecked<ISlateRHIRendererModule>(TEXT("SlateRHIRenderer"));
		FSlateApplication::InitializeAsStandaloneApplication(SlateRhiModule.CreateSlateRHIRenderer());
	}

	IFileManager::Get().MakeDirectory(*OutputDir, true);

	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	APlayerController* PC = World->SpawnActor<APlayerController>(APlayerController::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SP);
	ACharacter* Pawn = World->SpawnActor<ACharacter>(ACharacter::StaticClass(), MineGen->GetMapEntryPosition() + FVector(0, 0, 100), FRotator::ZeroRotator, SP);
	if (!PC || !Pawn)
	{
		if (Pawn) Pawn->Destroy();
		if (PC) PC->Destroy();
		return TEXT("{\"ok\":false,\"reason\":\"spawn_failed\"}");
	}
	PC->Player = NewObject<ULocalPlayer>(GEngine);
	PC->SetAsLocalPlayerController();
	PC->Possess(Pawn);
	if (!PC->PlayerCameraManager)
	{
		PC->PlayerCameraManager = World->SpawnActor<APlayerCameraManager>(APlayerCameraManager::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SP);
		if (PC->PlayerCameraManager) PC->PlayerCameraManager->InitializeFor(PC);
	}
	Pawn->SetActorEnableCollision(false);

	ON_SCOPE_EXIT
	{
		if (PC && PC->PlayerCameraManager) PC->PlayerCameraManager->Destroy();
		if (Pawn) Pawn->Destroy();
		if (PC) PC->Destroy();
	};

	auto MovePawnTo = [&](const FVector& FloorPt, float YawDeg)
	{
		const float HalfH = Pawn->GetCapsuleComponent() ? Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 88.f;
		Pawn->SetActorLocation(FloorPt + FVector(0.0, 0.0, HalfH));
		if (Pawn->GetCharacterMovement()) Pawn->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
		PC->SetControlRotation(FRotator(0.f, YawDeg, 0.f));
	};

	auto Session = MakeShared<FColdSteelWorldMapSession>();
	const TArray<FMineCavernMapRoom>& Rooms = MineGen->GetMapRooms();
	const TArray<FMineCavernMapTunnel>& Tunnels = MineGen->GetMapTunnels();

	auto WalkSegment = [&](const FVector& From, const FVector& To, int32 Steps, float YawDeg)
	{
		for (int32 s = 0; s <= Steps; ++s)
		{
			const FVector Pt = FMath::Lerp(From, To, double(s) / double(FMath::Max(1, Steps)));
			MovePawnTo(Pt, YawDeg);
			Session->DungeonMap.Update(PC);
		}
	};

	if (Rooms.Num() >= 1 && !Tunnels.IsEmpty() && !Tunnels[0].CenterlinePoints.IsEmpty())
	{
		WalkSegment(Rooms[0].InteriorCenter, FVector(2185.0, -245.0, 185.0), 8, -15.f);
		WalkSegment(FVector(2185.0, -245.0, 185.0), FVector(2460.0, -545.0, 78.0), 6, -45.f);
		WalkSegment(FVector(2460.0, -545.0, 78.0), Tunnels[0].CenterlinePoints[0], 6, -45.f);
	}
	for (int32 r = 1; r < FMath::Min(3, Rooms.Num()); ++r)
	{
		if ((r - 1) < Tunnels.Num())
		{
			for (const FVector& Pt : Tunnels[r - 1].CenterlinePoints)
			{
				MovePawnTo(Pt, -45.f);
				Session->DungeonMap.Update(PC);
			}
		}
		MovePawnTo(Rooms[r].InteriorCenter, -45.f);
		Session->DungeonMap.Update(PC);
	}
	const int32 FinalWalkRoom = FMath::Min(2, Rooms.Num() - 1);
	MovePawnTo(Rooms[FinalWalkRoom].InteriorCenter, -65.f);
	Session->DungeonMap.Update(PC);

	const FVector2D Size(1280.f, 720.f);
	TSharedRef<SWidget> MapWidget = MakeColdSteelWorldMap(PC, Session, FSimpleDelegate());
	FWidgetRenderer Renderer(/*bUseGammaCorrection=*/true, /*bClearTarget=*/true);
	TStrongObjectPtr<UTextureRenderTarget2D> Target(FWidgetRenderer::CreateTargetFor(Size, TF_Bilinear, false));

	// Warm up 4 ticks so initial map texture & layout settle before Frame 0
	for (int32 w = 0; w < 4; ++w)
	{
		Renderer.DrawWidget(Target.Get(), MapWidget, Size, 0.05f);
		FTaskGraphInterface::Get().ProcessThreadUntilIdle(ENamedThreads::GameThread);
	}

	constexpr int32 PreFrames = 8;
	constexpr int32 PostFrames = 88;
	constexpr int32 TotalFrames = PreFrames + PostFrames;
	constexpr float FrameDt = 0.05f; // 20 FPS -> 4.80 seconds total (full near->far wave sweep + echo resonance!)
	int32 NewlyScouted = 0;

	for (int32 Frame = 0; Frame < TotalFrames; ++Frame)
	{
		if (Frame == PreFrames)
		{
			NewlyScouted = Session->DungeonMap.RevealNodesByDepth(2);
			const int32 Shown = FMath::Max(NewlyScouted, Session->DungeonMap.ActiveScoutPulse.NodeHops.Num());
			Session->ScoutBannerTitle = FString::Printf(TEXT("✦ 矿灯暗号 · 地图探索脉冲（已标出 %d 处矿室轮廓）"), Shown);
			Session->ScoutBannerDetail = TEXT("智力译码成功 · 揭露前方 2 层矿室 · 中级魔法药水 ×1 · 灵魂 ×180");
		}

		Renderer.DrawWidget(Target.Get(), MapWidget, Size, FrameDt);
		FTaskGraphInterface::Get().ProcessThreadUntilIdle(ENamedThreads::GameThread);
		FlushRenderingCommands();

		TArray<FColor> Pixels;
		FReadSurfaceDataFlags ReadFlags(RCM_UNorm);
		ReadFlags.SetLinearToGamma(false);
		if (FTextureRenderTargetResource* Res = Target->GameThread_GetRenderTargetResource())
		{
			Res->ReadPixels(Pixels, ReadFlags);
		}
		for (FColor& P : Pixels) P.A = 255;
		TArray64<uint8> PngBytes;
		FImageUtils::PNGCompressImageArray(1280, 720, Pixels, PngBytes);
		const FString FileName = FString::Printf(TEXT("frame_%03d.png"), Frame);
		FFileHelper::SaveArrayToFile(PngBytes, *FPaths::Combine(OutputDir, FileName));
	}

	return FString::Printf(
		TEXT("{\"ok\":true,\"seed\":%d,\"frames\":%d,\"fps\":20,\"newly_scouted\":%d,\"pulsed_nodes\":%d,\"tunnels\":%d}"),
		MineGen->GeneratedSeed,
		TotalFrames,
		NewlyScouted,
		Session->DungeonMap.ActiveScoutPulse.NodeHops.Num(),
		Session->DungeonMap.ActiveScoutPulse.HighlightTunnels.Num());
#endif
}
