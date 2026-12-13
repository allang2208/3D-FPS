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
#include "Widgets/Layout/SScrollBox.h"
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

EDungeonCheckAttribute ParseAttributeDisplayName(const FString& Name)
{
	const FString Trimmed = Name.TrimStartAndEnd();
	if (Trimmed == TEXT("力量")) return EDungeonCheckAttribute::Strength;
	if (Trimmed == TEXT("敏捷")) return EDungeonCheckAttribute::Agility;
	if (Trimmed == TEXT("智力")) return EDungeonCheckAttribute::Intelligence;
	if (Trimmed == TEXT("体质")) return EDungeonCheckAttribute::Constitution;
	if (Trimmed == TEXT("精神")) return EDungeonCheckAttribute::Spirit;
	if (Trimmed == TEXT("幸运")) return EDungeonCheckAttribute::Luck;
	return EDungeonCheckAttribute::None;
}

double ApplySoftBounds(double RawRate, const FDungeonAttributeCheckConfig& Config)
{
	const double MinRate = FMath::IsFinite(Config.MinSuccessRate) ? Config.MinSuccessRate : 10.0;
	const double MaxRate = FMath::Max(MinRate, FMath::IsFinite(Config.MaxSuccessRate) ? Config.MaxSuccessRate : 99.0);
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
	const double BoundedRate = ApplySoftBounds(Out.RawRate, Config);
	const double ConsumableBonus = Model ? Model->ConsumableEventCheckBonusPct() : 0.0;
	const double PersistentBonus = Model ? Model->PersistentEventCheckBonusPct() : 0.0;
	Out.ConsumableCheckBonusPct = FMath::IsFinite(ConsumableBonus) ? FMath::Max(0.0, ConsumableBonus) : 0.0;
	Out.PersistentCheckBonusPct = FMath::IsFinite(PersistentBonus) ? FMath::Max(0.0, PersistentBonus) : 0.0;
	Out.EventBuffBonusPct = Out.ConsumableCheckBonusPct + Out.PersistentCheckBonusPct;
	const double MinRate = FMath::IsFinite(Config.MinSuccessRate) ? Config.MinSuccessRate : 10.0;
	const double MaxRate = FMath::Max(MinRate, FMath::IsFinite(Config.MaxSuccessRate) ? Config.MaxSuccessRate : 99.0);
	Out.FinalRatePct = FMath::Clamp(BoundedRate + Out.EventBuffBonusPct, MinRate, MaxRate);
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

FDungeonAttributeCheckResult ExecuteRoll(
	UColdSteelStatusModel* Model,
	EDungeonCheckAttribute Attr,
	double BaseRate,
	FRandomStream& Rng,
	const FDungeonAttributeCheckConfig& Config)
{
	const FDungeonAttributeCheckResult Res = ExecuteRoll(static_cast<const UColdSteelStatusModel*>(Model), Attr, BaseRate, Rng, Config);
	if (Model && Res.Preview.EventBuffBonusPct > 0.0)
	{
		Model->ConsumeDungeonEventCheckCharge();
	}
	return Res;
}

FString FormatChoiceTag(const FDungeonAttributeCheckPreview& Preview, const FString& ExtraHint)
{
	const FString AttrName = GetAttributeDisplayName(Preview.Attribute);
	const int32 RoundedPct = FMath::RoundToInt(Preview.FinalRatePct);
	const FString BonusSuffix = (Preview.EventBuffBonusPct > 0.5)
		? FString::Printf(TEXT("（含镜中洞察+%d%%）"), FMath::RoundToInt(Preview.EventBuffBonusPct))
		: FString();
	if (ExtraHint.IsEmpty())
	{
		return FString::Printf(TEXT("%s判定 · %d%%%s"), *AttrName, RoundedPct, *BonusSuffix);
	}
	return FString::Printf(TEXT("%s判定 · %d%%%s · %s"), *AttrName, RoundedPct, *BonusSuffix, *ExtraHint);
}

FString FormatResultLine(const FDungeonAttributeCheckResult& Result)
{
	const FString AttrName = GetAttributeDisplayName(Result.Preview.Attribute);
	const int32 AttrPts = FMath::RoundToInt(Result.Preview.AttrValue);
	const FString BonusText = (Result.Preview.EventBuffBonusPct > 0.5)
		? FString::Printf(TEXT("，含镜中洞察+%d%%"), FMath::RoundToInt(Result.Preview.EventBuffBonusPct))
		: FString();
	return FString::Printf(
		TEXT("【%s】%s判定（%d 点%s → %.1f%% 成功率，掷出 %.1f）"),
		Result.bSuccess ? TEXT("判定成功") : TEXT("判定失败"),
		*AttrName,
		AttrPts,
		*BonusText,
		Result.Preview.FinalRatePct,
		Result.RollPct);
}

bool TryParseResultLine(
	const FString& InNarrative,
	FDungeonParsedCheckHeader& OutHeader,
	FString& OutRemainingBody)
{
	OutHeader = {};
	OutRemainingBody = InNarrative;

	FString FirstLine;
	FString Rest;
	if (!InNarrative.Split(TEXT("\n"), &FirstLine, &Rest))
	{
		FirstLine = InNarrative;
		Rest.Reset();
	}
	FirstLine = FirstLine.TrimStartAndEnd();

	if (FirstLine.StartsWith(TEXT("【判定成功】")) || FirstLine.StartsWith(TEXT("【检定成功】")))
	{
		OutHeader.bSuccess = true;
		FirstLine.RightChopInline(6);
	}
	else if (FirstLine.StartsWith(TEXT("【判定失败】")) || FirstLine.StartsWith(TEXT("【检定失败】")))
	{
		OutHeader.bSuccess = false;
		FirstLine.RightChopInline(6);
	}
	else
	{
		return false;
	}

	int32 OpenIdx = FirstLine.Find(TEXT("判定（"));
	if (OpenIdx <= 0)
	{
		OpenIdx = FirstLine.Find(TEXT("检定（"));
	}
	const int32 CloseIdx = FirstLine.Find(TEXT("）"), ESearchCase::CaseSensitive, ESearchDir::FromEnd);
	if (OpenIdx <= 0 || CloseIdx <= OpenIdx + 3)
	{
		return false;
	}

	OutHeader.AttrName = FirstLine.Left(OpenIdx).TrimStartAndEnd();
	OutHeader.Attribute = ParseAttributeDisplayName(OutHeader.AttrName);
	if (OutHeader.Attribute == EDungeonCheckAttribute::None)
	{
		return false;
	}

	const FString Inner = FirstLine.Mid(OpenIdx + 3, CloseIdx - (OpenIdx + 3));
	const int32 PtsIdx = Inner.Find(TEXT("点"));
	const int32 ArrowIdx = Inner.Find(TEXT("→"));
	const int32 PctIdx = (ArrowIdx != INDEX_NONE) ? Inner.Find(TEXT("%"), ESearchCase::CaseSensitive, ESearchDir::FromStart, ArrowIdx) : INDEX_NONE;
	const int32 RollIdx = Inner.Find(TEXT("掷出"));
	if (PtsIdx == INDEX_NONE || ArrowIdx == INDEX_NONE || PctIdx == INDEX_NONE || RollIdx == INDEX_NONE)
	{
		return false;
	}

	OutHeader.AttrPoints = FCString::Atoi(*Inner.Left(PtsIdx).TrimStartAndEnd());
	const FString Between = Inner.Mid(PtsIdx + 1, ArrowIdx - (PtsIdx + 1));
	const int32 BonusStart = Between.Find(TEXT("含"));
	if (BonusStart != INDEX_NONE)
	{
		OutHeader.BonusNote = Between.Mid(BonusStart + 1).TrimStartAndEnd();
	}
	OutHeader.FinalRatePct = FCString::Atod(*Inner.Mid(ArrowIdx + 1, PctIdx - (ArrowIdx + 1)).TrimStartAndEnd());
	OutHeader.RollPct = FCString::Atod(*Inner.Mid(RollIdx + 2).TrimStartAndEnd());

	// Strip leading blank lines from remaining narrative body
	int32 StartIdx = 0;
	while (StartIdx < Rest.Len() && (Rest[StartIdx] == TEXT('\r') || Rest[StartIdx] == TEXT('\n')))
	{
		++StartIdx;
	}
	OutRemainingBody = Rest.Mid(StartIdx);
	return true;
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
		(R_Neg20 >= 10.0 && R_Neg20 < 12.0)   // new floor 10: 10 + 10*exp(-2) ~= 11.35
		&& FMath::IsNearlyEqual(R_20, 20.0, 1e-6)
		&& FMath::IsNearlyEqual(R_50, 50.0, 1e-6)
		&& FMath::IsNearlyEqual(R_80, 80.0, 1e-6)
		&& (R_110 > 94.5 && R_110 < 95.5)     // 99 - 19*exp(-2) ~= 95.08
		&& (R_300 <= 99.0 && R_300 > 98.99);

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
	int64 EerieMirrorCount = 0;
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
				if (E.EventId == FName(TEXT("eerieMirror"))) { ++EerieMirrorCount; }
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
		&& LanternCodeCount >= 460 && EerieMirrorCount >= 350;
	// 3) Verify 1000-seed full-pool 3-route zero-duplicate guarantee
	int32 LargeDupRuns = 0;
	int32 LargeFullPoolRuns = 0;
	int32 LargeMirrorRuns = 0;
	for (int32 s = 0; s < NumSeeds; ++s)
	{
		const int32 Seed = 90000 + s * 31;
		const TArray<FDungeonPlannedEvent> LargePlan = PlanRoomEvents(EDungeonEventScope::AbandonedMine, GetUniversalPool().Num() + GetExclusivePool(EDungeonEventScope::AbandonedMine).Num(), Seed);
		TSet<FName> Seen;
		bool bDup = false;
		bool bHasMirror = false;
		for (const FDungeonPlannedEvent& E : LargePlan)
		{
			if (E.EventId.IsNone()) continue;
			if (Seen.Contains(E.EventId)) bDup = true;
			Seen.Add(E.EventId);
			if (E.EventId == FName(TEXT("eerieMirror"))) bHasMirror = true;
		}
		if (bDup) ++LargeDupRuns;
		if (Seen.Num() == (GetUniversalPool().Num() + GetExclusivePool(EDungeonEventScope::AbandonedMine).Num())) ++LargeFullPoolRuns;
		if (bHasMirror) ++LargeMirrorRuns;
	}

	const bool bPoolOk =
		(UnivPct >= 27.0 && UnivPct <= 33.0)
		&& (ExclPct >= 67.0 && ExclPct <= 73.0)
		&& (UniversalDupRuns == 0)
		&& (ExclusiveDupRuns == 0)
		&& (LargeDupRuns == 0)
		&& (LargeFullPoolRuns == NumSeeds)
		&& (LargeMirrorRuns == NumSeeds)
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
		NpcDlg->Configure(Conv);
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
		Shell.Layout = EDialogueLayout::TallNpc;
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

FString UDungeonEventSystemTools::CaptureSupplyPilePilotQA(const FString& OutputDir, const FString& OptionalBackdropPng, bool bAllEventCards)
{
#if !WITH_EDITOR
	return TEXT("{\"ok\":false,\"reason\":\"editor_only\"}");
#else
	class FPilotQAViewport final : public FSceneViewport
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

	const FString Profile = TEXT("SupplyPilePilotQA_") + FGuid::NewGuid().ToString(EGuidFormats::Digits);
	const FString OriginalCmd = FCommandLine::Get();
	FCommandLine::Set(*(OriginalCmd + TEXT(" -ColdSteelProfile=") + Profile));
	TStrongObjectPtr<UGameInstance> GI(NewObject<UGameInstance>(GEngine));
	GI->InitializeStandalone(TEXT("SupplyPilePilotQA"));
	FCommandLine::Set(*OriginalCmd);
	UWorld* World = GI->GetWorld();
	if (!World) return TEXT("{\"ok\":false,\"reason\":\"no_world\"}");
	ON_SCOPE_EXIT
	{
		GI->Shutdown();
		GEngine->DestroyWorldContext(World);
		World->DestroyWorld(false);
	};

	// Configure realistic Quarry Cavern adventurer stats on the standalone status model (dex=45 -> T1 72%, str=34 -> T2 50%)
	if (UColdSteelStatusModel* Model = GI->GetSubsystem<UColdSteelStatusModel>())
	{
		FColdSteelProfile State = Model->Snapshot();
		State.Attributes.Add(TEXT("str"), 34);
		State.Attributes.Add(TEXT("dex"), 45);
		State.Attributes.Add(TEXT("intt"), 38);
		State.Attributes.Add(TEXT("con"), 42);
		State.Attributes.Add(TEXT("wis"), 36);
		State.Attributes.Add(TEXT("luck"), 30);
		Model->CommitState(MoveTemp(State));
		Model->Attributes.Add(TEXT("str"), 34);
		Model->Attributes.Add(TEXT("dex"), 45);
		Model->Attributes.Add(TEXT("intt"), 38);
		Model->Attributes.Add(TEXT("con"), 42);
		Model->Attributes.Add(TEXT("wis"), 36);
		Model->Attributes.Add(TEXT("luck"), 30);
	}

	auto& Context = GEngine->GetWorldContextFromWorldChecked(World);
	auto* Client = NewObject<UGameViewportClient>(GEngine);
	FPilotQAViewport View{ TSharedPtr<SViewport>() };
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

		TFunction<void(const TSharedRef<SWidget>&, const SScrollBox*)> Walk =
			[&](const TSharedRef<SWidget>& W, const SScrollBox* Scroll)
		{
			const FGeometry& G = W->GetPaintSpaceGeometry();
			const FVector2D Local = G.GetLocalSize();
			if (W->GetType() == TEXT("SScrollBox"))
			{
				Scroll = &StaticCastSharedRef<SScrollBox>(W).Get();
			}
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
					if (Scroll)
					{
						// A button can be inside the glass card yet clipped by the choice deck.
						const FSlateRect Clip = Scroll->GetPaintSpaceGeometry().GetLayoutBoundingRect();
						OutMaxOverflowPx = FMath::Max(OutMaxOverflowPx, Scroll->GetScrollOffsetOfEnd());
						OutMaxOverflowPx = FMath::Max(OutMaxOverflowPx, FMath::Max(Clip.Top - R.Top, R.Bottom - Clip.Bottom));
					}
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
				Walk(Kids->GetChildAt(i), Scroll);
			}
		};
		Walk(Root, nullptr);
	};

	FWidgetRenderer Renderer(true, true);
	FString CasesJson;
	bool bAllOk = true;

	auto RenderWidgetCase = [&](const TCHAR* Name, UUserWidget* Widget, int32 W, int32 H, int32 ExpectedChoices)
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
			Layer->AddSlot()[SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(FLinearColor(0.055f, 0.062f, 0.075f, 1.f))];
		}
		Layer->AddSlot()
		[
			SNew(SDPIScaler)
			.DPIScale_Lambda([Widget] { return UWidgetLayoutLibrary::GetViewportScale(Widget); })
			[ContentWidget]
		];

		// Immediately complete typewriter reveal so all prose and choices are 100% visible in the frame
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
		// The header exit is an additional button; it must not mask a missing final choice.
		const bool bCaseOk = ExpectedChoices > 0 && BtnCount == ExpectedChoices + 1 && MaxOverflow <= 0.5f
			&& CardSz.X > 300.f && CardSz.X <= 861.f && CardSz.Y <= 411.f;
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

	ADungeonRandomEventNode* SupplyNode = World->SpawnActor<ADungeonRandomEventNode>();
	SupplyNode->ConfigureEvent(FName(TEXT("supplyPile")), TEXT("M2"), 48232, TEXT("D"));

	// 1) Choice Dialogue (1920x1080)
	{
		TStrongObjectPtr<UColdSteelDungeonEventDialogue> Dlg(NewObject<UColdSteelDungeonEventDialogue>(World));
		Dlg->Initialize();
		Dlg->Configure(SupplyNode, [](int32) {}, [] {});
		RenderWidgetCase(TEXT("01_SupplyPile_Dialogue_1920x1080"), Dlg.Get(), 1920, 1080, 3);
	}

	// 2) Success Dialogue — Choice 0 (Agility Check T1 Success)
	{
		FDungeonAttributeCheckResult DexRes;
		DexRes.Preview.Attribute = EDungeonCheckAttribute::Agility;
		DexRes.Preview.AttrValue = 45.0;
		DexRes.Preview.BaseRate = 27.0;
		DexRes.Preview.RawRate = 72.0;
		DexRes.Preview.FinalRatePct = 72.0;
		DexRes.RollPct = 18.2;
		DexRes.bSuccess = true;
		const FString CheckLine = DungeonAttributeCheck::FormatResultLine(DexRes);
		const FString Narrative = FString::Printf(
			TEXT("%s\n\n你指尖贴着帆布缝隙缓缓摸索，避开了缠绕在铁箱扣环上的那根细若游丝的绊线，顺利掏出一只软木衬垫的小药匣——里面躺着密封完好的物品。"),
			*CheckLine);

		TStrongObjectPtr<UColdSteelDungeonEventDialogue> Dlg(NewObject<UColdSteelDungeonEventDialogue>(World));
		Dlg->Initialize();
		Dlg->Configure(SupplyNode, [](int32) {}, [] {});
		Dlg->ShowResolution(EDungeonEventOutcomeType::RewardPotion, Narrative, TEXT("判定成功 · 获得 基础生命药水 ×1、中级生命药水 ×1"));
		RenderWidgetCase(TEXT("02_SupplyPile_Success_Agility_1920x1080"), Dlg.Get(), 1920, 1080, 1);
	}

	// 3) Success Dialogue — Choice 1 (Strength Check T2 Success)
	{
		FDungeonAttributeCheckResult StrRes;
		StrRes.Preview.Attribute = EDungeonCheckAttribute::Strength;
		StrRes.Preview.AttrValue = 34.0;
		StrRes.Preview.BaseRate = 16.0;
		StrRes.Preview.RawRate = 50.0;
		StrRes.Preview.FinalRatePct = 50.0;
		StrRes.RollPct = 21.6;
		StrRes.bSuccess = true;
		const FString CheckLine = DungeonAttributeCheck::FormatResultLine(StrRes);
		const FString Narrative = FString::Printf(
			TEXT("%s\n\n你用随身匕首沿着锈蚀铁扣一点点撬动，卡死的箱盖「咔」地弹开——夹层里整齐码着完好的补给，底层暗格中还压着几块沉甸甸的物件。"),
			*CheckLine);

		TStrongObjectPtr<UColdSteelDungeonEventDialogue> Dlg(NewObject<UColdSteelDungeonEventDialogue>(World));
		Dlg->Initialize();
		Dlg->Configure(SupplyNode, [](int32) {}, [] {});
		Dlg->ShowResolution(EDungeonEventOutcomeType::RewardPotion, Narrative, TEXT("判定成功 · 获得 中级生命药水 ×2 + 强化石 ×2"));
		RenderWidgetCase(TEXT("03_SupplyPile_Success_Strength_1920x1080"), Dlg.Get(), 1920, 1080, 1);
	}

	// 4) Failure Dialogue — Choice 1 (Strength Check T2 Failure -> 10% MaxHP True Damage)
	{
		FDungeonAttributeCheckResult FailRes;
		FailRes.Preview.Attribute = EDungeonCheckAttribute::Strength;
		FailRes.Preview.AttrValue = 34.0;
		FailRes.Preview.BaseRate = 16.0;
		FailRes.Preview.RawRate = 50.0;
		FailRes.Preview.FinalRatePct = 50.0;
		FailRes.RollPct = 78.4;
		FailRes.bSuccess = false;
		const FString CheckLine = DungeonAttributeCheck::FormatResultLine(FailRes);
		const FString Narrative = FString::Printf(
			TEXT("%s\n\n锈死的铁扣在蛮力下骤然崩断，连带扯动了整条绷紧的铁丝！\n\n你拨动了藏在铁箱扣环边缘的那根细若游丝的绊线——「铮」的一声脆响，铁皮包角的夹层猛地弹出一道锈钩，擦着你的手臂划出一道血口，箱中物件也随震动散落一地，再也无法辨认。"),
			*CheckLine);

		TStrongObjectPtr<UColdSteelDungeonEventDialogue> Dlg(NewObject<UColdSteelDungeonEventDialogue>(World));
		Dlg->Initialize();
		Dlg->Configure(SupplyNode, [](int32) {}, [] {});
		Dlg->ShowResolution(EDungeonEventOutcomeType::TrapTrueDamage, Narrative, TEXT("判定失败 · 受到 10% 最大生命真实伤害，一无所获"));
		RenderWidgetCase(TEXT("04_SupplyPile_Failure_Strength_1920x1080"), Dlg.Get(), 1920, 1080, 1);
		if (bAllEventCards)
		{
			RenderWidgetCase(TEXT("04_SupplyPile_Failure_Strength_1280x720"), Dlg.Get(), 1280, 720, 1);
		}
	}

	// 5) 6-Attribute Palette Reference Card (unified Cold Steel card background; continuous Event Timeline percentage ramp + pulse)
	if (!bAllEventCards)
	{
		using namespace ColdSteelNpcDialogueTheme;
		const int32 W = 1920, H = 1080;
		View.Pixels = FIntPoint(W, H);
		const FVector2D Size(W, H);

		TArray<FColdSteelSpokenPassage> Intro;
		FColdSteelSpokenPassage P;
		P.Text = TEXT("统一冷钢卡片底色 + 六维属性判定配色（力量判定 / 敏捷判定 / 智力判定 / 体质判定 / 精神判定 / 幸运判定）+ 成功率数字呼吸脉冲 & 对齐事件进度条连续色带（0% 红 → 33% 黄 → 66% 蓝 → 100% 绿）。");
		P.Kind = EColdSteelSpeechKind::Appearance;
		P.bKeepWhole = true;
		P.bHighlightDungeonChecks = true;
		Intro.Add(MoveTemp(P));

		TSharedRef<SColdSteelNpcSpeech> DemoSpeech = SNew(SColdSteelNpcSpeech).Passages(MoveTemp(Intro)).bAutoAdvance(false);
		DemoSpeech->RevealOrAdvance();

		auto MakePaletteBtn = [](const TCHAR* Key, const TCHAR* Title, const TCHAR* Hint, EDungeonCheckAttribute Attr, float Rate)
		{
			FRichChoiceSpec S;
			S.Shortcut = Key;
			S.Label = Title;
			S.DetailHint = Hint;
			S.CheckAttribute = Attr;
			S.SuccessRatePct = Rate;
			S.CheckBadge = FString::Printf(TEXT("%s判定 · %d%%"), *DungeonAttributeCheck::GetAttributeDisplayName(Attr), FMath::RoundToInt(Rate));
			S.bShowStarGlyph = true;
			return MakeRichChoiceButton(S);
		};

		TSharedRef<SVerticalBox> PaletteGrid = SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.f).Padding(0.f, 0.f, 5.f, 0.f)
				[MakePaletteBtn(TEXT("1"), TEXT("撬开铁木箱探查暗格"), TEXT("没准能获得点好东西"), EDungeonCheckAttribute::Strength, 15.f)]
				+ SHorizontalBox::Slot().FillWidth(1.f).Padding(5.f, 0.f, 0.f, 0.f)
				[MakePaletteBtn(TEXT("2"), TEXT("仔细翻找背包与药囊"), TEXT("没准能获得点好东西"), EDungeonCheckAttribute::Agility, 33.f)]
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 7.f, 0.f, 0.f)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.f).Padding(0.f, 0.f, 5.f, 0.f)
				[MakePaletteBtn(TEXT("3"), TEXT("尝试读读账本"), TEXT("或许藏着工头的暗账线索"), EDungeonCheckAttribute::Intelligence, 50.f)]
				+ SHorizontalBox::Slot().FillWidth(1.f).Padding(5.f, 0.f, 0.f, 0.f)
				[MakePaletteBtn(TEXT("4"), TEXT("挑旺篝火，热食休整"), TEXT("烤暖身子恢复血蓝"), EDungeonCheckAttribute::Constitution, 66.f)]
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 7.f, 0.f, 0.f)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.f).Padding(0.f, 0.f, 5.f, 0.f)
				[MakePaletteBtn(TEXT("5"), TEXT("仔细观察落地镜"), TEXT("需要清醒的精神才能发现真相"), EDungeonCheckAttribute::Spirit, 82.f)]
				+ SHorizontalBox::Slot().FillWidth(1.f).Padding(5.f, 0.f, 0.f, 0.f)
				[MakePaletteBtn(TEXT("6"), TEXT("借火光翻找箱底夹层"), TEXT("试试手气摸摸暗格"), EDungeonCheckAttribute::Luck, 96.f)]
			];

		TSharedRef<SVerticalBox> DemoBody = SNew(SVerticalBox)
			+ SVerticalBox::Slot().FillHeight(1.f)[SNew(SBox).MinDesiredHeight(56.f)[DemoSpeech]]
			+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 6.f, 0.f, 0.f)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 0.f, 0.f, 7.f)[SNew(SBox).HeightOverride(1.f)[Rule(ColdSteelUI::Gray(222, 30))]]
				+ SVerticalBox::Slot().AutoHeight()[PaletteGrid]
			];

		FDialogueShellSpec Shell;
		Shell.DisplayName = TEXT("六维属性判定配色规范");
		Shell.RoleTag = TEXT("随机事件 UI 试点对照");
		Shell.Accent = EDialogueAccent::Gold;
		Shell.Layout = EDialogueLayout::TallNpc;
		Shell.bShowHeaderExit = true;
		Shell.Body = DemoBody;
		Shell.InitialOpenAnim = 1.f;
		Shell.bAnimApplied = true;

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
		const bool bCaseOk = (BtnCount >= 6 && MaxOverflow <= 1.0f && CardSz.X > 300.f);
		if (!bCaseOk) bAllOk = false;

		TArray<FColor> Pixels;
		FReadSurfaceDataFlags ReadFlags(RCM_UNorm);
		ReadFlags.SetLinearToGamma(false);
		if (FTextureRenderTargetResource* Res = Target->GameThread_GetRenderTargetResource())
		{
			Res->ReadPixels(Pixels, ReadFlags);
		}
		for (FColor& Px : Pixels) Px.A = 255;
		TArray64<uint8> PngBytes;
		FImageUtils::PNGCompressImageArray(W, H, Pixels, PngBytes);
		FFileHelper::SaveArrayToFile(PngBytes, *FPaths::Combine(OutputDir, TEXT("05_AttributeColors_6Palette_1920x1080.png")));

		if (!CasesJson.IsEmpty()) CasesJson += TEXT(",");
		CasesJson += FString::Printf(
			TEXT("{\"name\":\"05_AttributeColors_6Palette_1920x1080\",\"w\":%d,\"h\":%d,\"card_w\":%.1f,\"card_h\":%.1f,\"buttons\":%d,\"max_overflow_px\":%.2f,\"ok\":%s}"),
			W, H, CardSz.X, CardSz.Y, BtnCount, MaxOverflow, bCaseOk ? TEXT("true") : TEXT("false"));
	}

	// 6) Choice Dialogue at 1280x720 PIE viewport for responsive zero-overflow check
	{
		TStrongObjectPtr<UColdSteelDungeonEventDialogue> Dlg(NewObject<UColdSteelDungeonEventDialogue>(World));
		Dlg->Initialize();
		Dlg->Configure(SupplyNode, [](int32) {}, [] {});
		RenderWidgetCase(TEXT("06_SupplyPile_Dialogue_1280x720_PIE"), Dlg.Get(), 1280, 720, 3);
	}

	if (bAllEventCards)
	{
		TArray<FName> Events = DungeonEventPoolRouter::GetUniversalPool();
		Events.Append(DungeonEventPoolRouter::GetExclusivePool(EDungeonEventScope::AbandonedMine));
		// Reuse the isolated preview actor. Only change dialogue inputs, without spawning room props.
		for (const FName Id : Events)
		{
			if (Id == TEXT("supplyPile") || Id == TEXT("mimicCaller")) continue;
			SupplyNode->EventId = Id;
			SupplyNode->SetLocksExitGate(SupplyNode->IsHighRiskCrimsonEvent());
			const int32 NumChoices = SupplyNode->BuildChoices(nullptr).Num();
			auto RenderAt = [&](const FIntPoint Size)
			{
				TStrongObjectPtr<UColdSteelDungeonEventDialogue> Dlg(NewObject<UColdSteelDungeonEventDialogue>(World));
				Dlg->Initialize();
				Dlg->Configure(SupplyNode, [](int32) {}, [] {});
				const FString Name = FString::Printf(TEXT("%s_%dx%d"), *Id.ToString(), Size.X, Size.Y);
				RenderWidgetCase(*Name, Dlg.Get(), Size.X, Size.Y, NumChoices);
			};
			RenderAt({1280, 720});
			RenderAt({1920, 1080});
			if (Id == TEXT("mineSpiritShrine"))
			{
				// Long prose and missing offering prerequisites at the narrow-window breakpoint.
				RenderAt({640, 420});
				RenderAt({480, 320});
			}
		}
	}
	// 7) 24-frame seamless 1.8s pulse animation sequence for GIF verification (0.075s/frame)
	else
	{
		const FString PulseDir = FPaths::Combine(OutputDir, TEXT("pulse_frames"));
		IFileManager::Get().MakeDirectory(*PulseDir, true);
		const int32 W = 1920, H = 1080;
		View.Pixels = FIntPoint(W, H);
		const FVector2D Size(W, H);

		TStrongObjectPtr<UColdSteelDungeonEventDialogue> Dlg(NewObject<UColdSteelDungeonEventDialogue>(World));
		Dlg->Initialize();
		Dlg->Configure(SupplyNode, [](int32) {}, [] {});
		TSharedRef<SWidget> ContentWidget = Dlg->TakeWidget();
		TSharedRef<SOverlay> Layer = SNew(SOverlay);
		if (Backdrop.IsValid())
		{
			Layer->AddSlot()[SNew(SScaleBox).Stretch(EStretch::ScaleToFill)[SNew(SImage).Image(&BackdropBrush)]];
		}
		Layer->AddSlot()
		[
			SNew(SDPIScaler)
			.DPIScale_Lambda([Widget = Dlg.Get()] { return UWidgetLayoutLibrary::GetViewportScale(Widget); })
			[ContentWidget]
		];
		const FKeyEvent SpaceKey(EKeys::SpaceBar, FModifierKeysState(), 0, false, 0, 0);
		for (int32 k = 0; k < 4; ++k) ContentWidget->OnPreviewKeyDown(FGeometry(), SpaceKey);

		TStrongObjectPtr<UTextureRenderTarget2D> Target(FWidgetRenderer::CreateTargetFor(Size, TF_Bilinear, false));
		// Finish open anim first
		for (int32 warm = 0; warm < 8; ++warm)
		{
			Renderer.DrawWidget(Target.Get(), Layer, Size, 0.04f);
			FTaskGraphInterface::Get().ProcessThreadUntilIdle(ENamedThreads::GameThread);
		}
		constexpr int32 NumPulseFrames = 24;
		for (int32 f = 0; f < NumPulseFrames; ++f)
		{
			Renderer.DrawWidget(Target.Get(), Layer, Size, 0.075f);
			FTaskGraphInterface::Get().ProcessThreadUntilIdle(ENamedThreads::GameThread);
			FlushRenderingCommands();

			TArray<FColor> Pixels;
			FReadSurfaceDataFlags ReadFlags(RCM_UNorm);
			ReadFlags.SetLinearToGamma(false);
			if (FTextureRenderTargetResource* Res = Target->GameThread_GetRenderTargetResource())
			{
				Res->ReadPixels(Pixels, ReadFlags);
			}
			for (FColor& Px : Pixels) Px.A = 255;
			TArray64<uint8> PngBytes;
			FImageUtils::PNGCompressImageArray(W, H, Pixels, PngBytes);
			FFileHelper::SaveArrayToFile(PngBytes, *FPaths::Combine(PulseDir, FString::Printf(TEXT("frame_%02d.png"), f)));
		}
	}

	SupplyNode->Destroy();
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
