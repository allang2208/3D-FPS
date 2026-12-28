#include "ColdSteelDeadeyeHUD.h"
#include "ColdSteelUIStyle.h"
#include "../Weapons/M1911DeadeyeBountyComponent.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/PlatformTime.h"
#include "Layout/Geometry.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Rendering/DrawElements.h"
#include "Styling/SlateBrush.h"
#include "Styling/WidgetStyle.h"

int32 ColdSteelDeadeyeHUD::Paint(const UM1911DeadeyeBountyComponent& Deadeye, bool bAiming,
	const FGeometry& Geometry, FSlateWindowElementList& Elements,
	int32 Layer, const FWidgetStyle& Style, float Scale)
{
	if (Scale <= 0.f)
		return Layer;

	TArray<FM1911DeadeyeHUDHand, TInlineAllocator<2>> Hands;
	Deadeye.GetHUDDisplayState(Hands);
	if (Hands.IsEmpty())
		return Layer;

	const FVector2D LocalSize = Geometry.GetLocalSize();
	const FVector2D Center = LocalSize * 0.5f;
	const bool bTwin = Hands.Num() > 1;
	const float HandScale = Scale * (bTwin ? 0.82f : 1.0f);

	// Exact 2048x768 (8:3) Baroque crest aspect ratio — zero stretch!
	const float CrestW = FMath::Min(186.f * HandScale, float(LocalSize.X) * (bTwin ? 0.44f : 0.86f));
	if (CrestW <= 1.f)
		return Layer;
	const float CrestH = CrestW * (768.f / 2048.f);

	// Top fleur-de-lis begins ~14.5% down from BaseY -> clears crosshair ticks & iron sights cleanly.
	const float BaseY = Center.Y + (bAiming ? 26.f : 20.f) * Scale;
	const float TwinGap = 4.f * Scale;
	const float TimeSec = static_cast<float>(FMath::Fmod(FPlatformTime::Seconds(), 1000.0));
	const float PulseFast = 0.5f + 0.5f * FMath::Sin(TimeSec * 7.8f);
	const FLinearColor StyleTint = Style.GetColorAndOpacityTint();
	const TSharedRef<FSlateFontMeasure> Measure = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();

	auto DrawHand = [&](const FM1911DeadeyeHUDHand& Hand, float CenterX)
	{
		const bool bFinaleBurst = Hand.FinaleAge < UM1911DeadeyeBountyComponent::FinaleBurstSeconds;
		const float BurstT = bFinaleBurst
			? FMath::Clamp(Hand.FinaleAge / UM1911DeadeyeBountyComponent::FinaleBurstSeconds, 0.f, 1.f)
			: 1.f;
		const float IgT = (Hand.IgnitionAge < UM1911DeadeyeBountyComponent::IgnitionAnimSeconds)
			? FMath::Clamp(Hand.IgnitionAge / UM1911DeadeyeBountyComponent::IgnitionAnimSeconds, 0.f, 1.f)
			: 1.f;

		// 0-stack quiet dormancy (62% opacity) -> awakens smoothly on first crit or Finale!
		const bool bDormant = (Hand.Stacks <= 0) && !Hand.bArmed && !bFinaleBurst;
		const float StateAlpha = bDormant ? 0.62f : 1.0f;
		const float GlobalAlpha = (bAiming ? 0.86f : 0.98f) * StateAlpha;
		const FLinearColor Tint = StyleTint * FLinearColor(1.f, 1.f, 1.f, GlobalAlpha);

		const FVector2D CrestPos(CenterX - CrestW * 0.5f, BaseY);
		const FVector2D CrestSize(CrestW, CrestH);

		if (UMaterialInstanceDynamic* Mat = Deadeye.HUDMaterial(Hand.bLeftHand))
		{
			Mat->SetScalarParameterValue(TEXT("LitCount"), bFinaleBurst ? float(UM1911DeadeyeBountyComponent::MaxStacks) : float(Hand.Stacks));
			Mat->SetScalarParameterValue(TEXT("ArmedAlpha"), Hand.bArmed ? 1.f : 0.f);
			Mat->SetScalarParameterValue(TEXT("LastLitIdx"), float(Hand.LastLitIndex));
			Mat->SetScalarParameterValue(TEXT("IgnitionT"), IgT);
			Mat->SetScalarParameterValue(TEXT("FinaleT"), BurstT);
			Mat->SetScalarParameterValue(TEXT("FinaleWeakpoint"), Hand.bFinaleWeakpoint ? 1.f : 0.f);
			Mat->SetScalarParameterValue(TEXT("AnimTime"), TimeSec);

			FSlateBrush Brush;
			Brush.DrawAs = ESlateBrushDrawType::Image;
			Brush.ImageSize = CrestSize;
			Brush.SetResourceObject(Mat);
			FSlateDrawElement::MakeBox(
				Elements, Layer + 2,
				Geometry.ToPaintGeometry(CrestSize, FSlateLayoutTransform(CrestPos)),
				&Brush, ESlateDrawEffect::None, Tint);
		}

		// Minimal antique-gold micro badge cleanly tucked beneath the 3D Sheriff Star (silent when dormant)
		FString Tag;
		FLinearColor TagCol = FLinearColor(0.95f, 0.79f, 0.38f, 0.90f);
		float TagAlpha = 1.f;
		bool bUseNumberFont = false;
		if (bFinaleBurst)
		{
			Tag = Hand.bFinaleWeakpoint ? TEXT("末发 ×2") : TEXT("末发必暴");
			TagCol = Hand.bFinaleWeakpoint
				? FLinearColor(1.00f, 0.94f, 0.54f, 1.f)
				: FLinearColor(1.00f, 0.82f, 0.36f, 1.f);
			TagAlpha = FMath::Clamp(1.f - BurstT * 0.88f, 0.f, 1.f);
		}
		else if (Hand.bArmed)
		{
			Tag = TEXT("末发 ×2");
			TagCol = FMath::Lerp(
				FLinearColor(0.98f, 0.78f, 0.28f, 0.96f),
				FLinearColor(1.00f, 0.95f, 0.68f, 1.00f),
				PulseFast);
		}
		else if (Hand.Stacks > 0)
		{
			const int32 CritPct = Hand.Stacks * FMath::RoundToInt(UM1911DeadeyeBountyComponent::CritDamageBonusPerStack * 100.f);
			Tag = FString::Printf(TEXT("+%d%%"), CritPct);
			bUseNumberFont = true;
		}

		if (!Tag.IsEmpty() && TagAlpha > 0.04f)
		{
			const float FontPt = FMath::Max(8.2f, (bTwin ? 8.6f : 9.4f) * Scale);
			const FSlateFontInfo Font = bUseNumberFont
				? ColdSteelUI::NumberFont(FontPt, true)
				: ColdSteelUI::TextFont(FontPt, true);
			const FVector2D TextSz = Measure->Measure(Tag, Font);
			const float RiseY = bFinaleBurst ? (-3.5f * BurstT * Scale) : 0.f;
			const FVector2D TextPos(CenterX - TextSz.X * 0.5f, CrestPos.Y + CrestH * 0.93f + RiseY);
			const float ShOff = FMath::Max(0.8f, 1.0f * Scale);
			FSlateDrawElement::MakeText(
				Elements, Layer + 3,
				Geometry.ToPaintGeometry(TextSz, FSlateLayoutTransform(TextPos + FVector2D(ShOff, ShOff))),
				Tag, Font, ESlateDrawEffect::None,
				FLinearColor(0.f, 0.f, 0.f, 0.86f * TagAlpha) * Tint);
			FSlateDrawElement::MakeText(
				Elements, Layer + 4,
				Geometry.ToPaintGeometry(TextSz, FSlateLayoutTransform(TextPos)),
				Tag, Font, ESlateDrawEffect::None,
				TagCol.CopyWithNewOpacity(TagCol.A * TagAlpha) * Tint);
		}
	};

	if (!bTwin)
	{
		DrawHand(Hands[0], Center.X);
	}
	else
	{
		const float HalfSpread = CrestW * 0.5f + TwinGap * 0.5f;
		DrawHand(Hands[0], Center.X - HalfSpread);
		DrawHand(Hands[1], Center.X + HalfSpread);
	}

	return Layer + 4;
}
