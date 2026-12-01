#include "ColdSteelFaceCustomizerWidget.h"
#include "ColdSteelPreviewScene.h"
#include "ColdSteelScrollBar.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelUIStyle.h"
#include "SM4PreviewSurface.h"
#include "../Characters/FPSFaceCustomizationApply.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "Blueprint/WidgetTree.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Components/BackgroundBlur.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/NativeWidgetHost.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/ScaleBox.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SizeBox.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/Spacer.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextBlock.h"
#include "Components/UniformGridPanel.h"
#include "Components/UniformGridSlot.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/WidgetSwitcher.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/Texture2D.h"
#include "Engine/TextureCube.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "GroomAsset.h"
#include "GroomBindingAsset.h"
#include "GroomComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Rendering/DrawElements.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SLeafWidget.h"

namespace
{
const FSoftObjectPath StudioEnvironmentPath(TEXT("/Game/UI/GunsmithWorkbench/T_StudioEnvironment.T_StudioEnvironment"));
const FSoftObjectPath BackdropCubePath(TEXT("/Engine/BasicShapes/Cube.Cube"));
const FSoftObjectPath BackdropMatPath(TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));

constexpr float kZoomMinCm = 30.f;
constexpr float kZoomMaxCm = 185.f;
constexpr float kZoomDefaultCm = 88.f;

/** Cold Steel signature top fading gold sheen line + 4 pale-gold corner brackets. */
class SFaceGoldCornerChrome final : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SFaceGoldCornerChrome) {}
	SLATE_END_ARGS()

	void Construct(const FArguments&)
	{
		SetVisibility(EVisibility::HitTestInvisible);
	}

	virtual int32 OnPaint(
		const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
		FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override
	{
		const FVector2D Size = AllottedGeometry.GetLocalSize();
		if (Size.X < 64.f || Size.Y < 64.f) return LayerId;

		const float W = float(Size.X);
		const float H = float(Size.Y);
		const float Alpha = InWidgetStyle.GetColorAndOpacityTint().A;
		const FLinearColor GoldCorner(ColdSteelUI::HUDGold.R, ColdSteelUI::HUDGold.G, ColdSteelUI::HUDGold.B, 0.72f * Alpha);
		const FLinearColor TopSheen(ColdSteelUI::HUDGoldLight.R, ColdSteelUI::HUDGoldLight.G, ColdSteelUI::HUDGoldLight.B, 0.38f * Alpha);

		const float TopInset = FMath::Min(W * 0.08f, 72.f);
		FSlateDrawElement::MakeLines(
			OutDrawElements, LayerId, AllottedGeometry.ToPaintGeometry(),
			{ FVector2D(TopInset, 1.f), FVector2D(W - TopInset, 1.f) },
			ESlateDrawEffect::None, TopSheen, true, 1.4f);

		auto DrawCorner = [&](FVector2D A, FVector2D Corner, FVector2D B)
		{
			FSlateDrawElement::MakeLines(
				OutDrawElements, LayerId + 1, AllottedGeometry.ToPaintGeometry(),
				{ A, Corner, B },
				ESlateDrawEffect::None, GoldCorner, true, 1.6f);
		};

		const float C = 7.f;
		const float L = 14.f;
		DrawCorner(FVector2D(C, C + L), FVector2D(C, C), FVector2D(C + L, C));
		DrawCorner(FVector2D(W - C - L, C), FVector2D(W - C, C), FVector2D(W - C, C + L));
		DrawCorner(FVector2D(C, H - C - L), FVector2D(C, H - C), FVector2D(C + L, H - C));
		DrawCorner(FVector2D(W - C - L, H - C), FVector2D(W - C, H - C), FVector2D(W - C, H - C - L));
		return LayerId + 2;
	}
};

FString FormatSignedInt(int32 Val)
{
	return Val > 0 ? FString::Printf(TEXT("+%d"), Val) : FString::Printf(TEXT("%d"), Val);
}
} // namespace

/**
 * Cold Steel bidirectional center-origin sculpt slider (-100..+100).
 * Paints a slim dark rail, center zero tick, gold fill expanding from 0, and circular thumb.
 * Supports smooth mouse-capture dragging and double-click to reset to 0.
 */
class SColdSteelCenterSlider final : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SColdSteelCenterSlider) {}
		SLATE_ARGUMENT(TFunction<void(int32)>, OnValueChanged)
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs)
	{
		OnValueChangedFn = InArgs._OnValueChanged;
		Value = 0;
	}

	void SetValue(int32 InValue)
	{
		const int32 Clamped = FMath::Clamp(InValue, -100, 100);
		if (Value != Clamped)
		{
			Value = Clamped;
			Invalidate(EInvalidateWidgetReason::Paint);
		}
	}

	int32 GetValue() const { return Value; }

	virtual FVector2D ComputeDesiredSize(float) const override
	{
		return FVector2D(110.f, 22.f);
	}

	virtual int32 OnPaint(
		const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
		FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override
	{
		const FVector2D LocalSize = AllottedGeometry.GetLocalSize();
		if (LocalSize.X <= 8.f || LocalSize.Y <= 4.f) return LayerId;

		const float PadX = 8.f;
		const float TrackLeft = PadX;
		const float TrackWidth = FMath::Max(4.f, float(LocalSize.X) - PadX * 2.f);
		const float CenterY = float(LocalSize.Y) * 0.5f;
		const float TrackH = 4.5f;
		const float CenterX = TrackLeft + TrackWidth * 0.5f;
		const FLinearColor WidgetTint = InWidgetStyle.GetColorAndOpacityTint();

		// Background rail
		const FSlateRoundedBoxBrush RailBrush(
			FLinearColor::White,
			TrackH * 0.5f,
			FLinearColor::FromSRGBColor(FColor(222, 222, 222, 36)) * WidgetTint,
			1.f);
		FSlateDrawElement::MakeBox(
			OutDrawElements, LayerId,
			AllottedGeometry.ToPaintGeometry(FVector2f(TrackWidth, TrackH), FSlateLayoutTransform(FVector2f(TrackLeft, CenterY - TrackH * 0.5f))),
			&RailBrush, ESlateDrawEffect::None,
			FLinearColor::FromSRGBColor(FColor(34, 38, 48, 225)) * WidgetTint);

		// Center zero tick
		const float TickH = 11.f;
		const FLinearColor TickColor = (Value == 0)
			? FLinearColor(ColdSteelUI::HUDGold.R, ColdSteelUI::HUDGold.G, ColdSteelUI::HUDGold.B, 0.60f * WidgetTint.A)
			: FLinearColor(0.65f, 0.68f, 0.74f, 0.38f * WidgetTint.A);
		FSlateDrawElement::MakeLines(
			OutDrawElements, LayerId + 1, AllottedGeometry.ToPaintGeometry(),
			{ FVector2D(CenterX, CenterY - TickH * 0.5f), FVector2D(CenterX, CenterY + TickH * 0.5f) },
			ESlateDrawEffect::None, TickColor, true, 1.3f);

		// Center-outward gold fill
		const float Norm = float(Value + 100) / 200.f;
		const float ThumbX = TrackLeft + Norm * TrackWidth;
		if (Value != 0)
		{
			const float FillX = FMath::Min(CenterX, ThumbX);
			const float FillW = FMath::Abs(ThumbX - CenterX);
			const FSlateRoundedBoxBrush FillBrush(FLinearColor::White, TrackH * 0.5f);
			FSlateDrawElement::MakeBox(
				OutDrawElements, LayerId + 2,
				AllottedGeometry.ToPaintGeometry(FVector2f(FillW, TrackH), FSlateLayoutTransform(FVector2f(FillX, CenterY - TrackH * 0.5f))),
				&FillBrush, ESlateDrawEffect::None, ColdSteelUI::HUDGold * WidgetTint);
		}

		// Circular thumb
		const bool bActive = bIsDragging || IsHovered();
		const float Radius = bActive ? 7.f : 6.f;
		const FLinearColor ThumbFill = bActive ? ColdSteelUI::HUDGoldLight : (Value != 0 ? ColdSteelUI::HUDGold : ColdSteelUI::TextSecondary);
		const FLinearColor ThumbOutline = FLinearColor::FromSRGBColor(FColor(14, 16, 22, 245)) * WidgetTint;
		const FSlateRoundedBoxBrush ThumbBrush(FLinearColor::White, Radius, ThumbOutline, 1.5f);
		FSlateDrawElement::MakeBox(
			OutDrawElements, LayerId + 3,
			AllottedGeometry.ToPaintGeometry(
				FVector2f(Radius * 2.f, Radius * 2.f),
				FSlateLayoutTransform(FVector2f(ThumbX - Radius, CenterY - Radius))),
			&ThumbBrush, ESlateDrawEffect::None, ThumbFill * WidgetTint);

		return LayerId + 4;
	}

	virtual FReply OnMouseButtonDown(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent) override
	{
		if (MouseEvent.GetEffectingButton() != EKeys::LeftMouseButton) return FReply::Unhandled();
		bIsDragging = true;
		UpdateFromPointer(MyGeometry, MouseEvent);
		return FReply::Handled().CaptureMouse(SharedThis(this));
	}

	virtual FReply OnMouseMove(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent) override
	{
		if (!HasMouseCapture()) return FReply::Unhandled();
		if (!MouseEvent.IsMouseButtonDown(EKeys::LeftMouseButton))
		{
			bIsDragging = false;
			return FReply::Handled().ReleaseMouseCapture();
		}
		UpdateFromPointer(MyGeometry, MouseEvent);
		return FReply::Handled();
	}

	virtual FReply OnMouseButtonUp(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent) override
	{
		if (HasMouseCapture() && MouseEvent.GetEffectingButton() == EKeys::LeftMouseButton)
		{
			bIsDragging = false;
			return FReply::Handled().ReleaseMouseCapture();
		}
		return FReply::Unhandled();
	}

	virtual FReply OnMouseButtonDoubleClick(const FGeometry& InMyGeometry, const FPointerEvent& InMouseEvent) override
	{
		if (InMouseEvent.GetEffectingButton() != EKeys::LeftMouseButton) return FReply::Unhandled();
		bIsDragging = false;
		if (Value != 0)
		{
			Value = 0;
			Invalidate(EInvalidateWidgetReason::Paint);
			if (OnValueChangedFn) OnValueChangedFn(0);
		}
		return FReply::Handled().ReleaseMouseCapture();
	}

	virtual FCursorReply OnCursorQuery(const FGeometry&, const FPointerEvent&) const override
	{
		return FCursorReply::Cursor(EMouseCursor::ResizeLeftRight);
	}

private:
	void UpdateFromPointer(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent)
	{
		const FVector2D Local = MyGeometry.AbsoluteToLocal(MouseEvent.GetScreenSpacePosition());
		const float PadX = 8.f;
		const float TrackWidth = FMath::Max(4.f, float(MyGeometry.GetLocalSize().X) - PadX * 2.f);
		const float T = FMath::Clamp((float(Local.X) - PadX) / TrackWidth, 0.f, 1.f);
		int32 NewVal = FMath::Clamp(FMath::RoundToInt((T * 2.f - 1.f) * 100.f), -100, 100);
		if (FMath::Abs(NewVal) <= 2) NewVal = 0;
		if (NewVal != Value)
		{
			Value = NewVal;
			Invalidate(EInvalidateWidgetReason::Paint);
			if (OnValueChangedFn) OnValueChangedFn(Value);
		}
	}

	int32 Value = 0;
	bool bIsDragging = false;
	TFunction<void(int32)> OnValueChangedFn;
};

// ============================================================================
// UColdSteelFaceCustomizerWidget
// ============================================================================

UColdSteelFaceCustomizerWidget::UColdSteelFaceCustomizerWidget(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	SetIsFocusable(true);
}

void UColdSteelFaceCustomizerWidget::NativeOnInitialized()
{
	Super::NativeOnInitialized();
	SetVisibility(ESlateVisibility::Visible);
	BuildUI();
}

void UColdSteelFaceCustomizerWidget::NativeConstruct()
{
	Super::NativeConstruct();
	OpenWithCurrentProfile();
}

void UColdSteelFaceCustomizerWidget::NativeDestruct()
{
	ReleaseStudio();
	Super::NativeDestruct();
}

void UColdSteelFaceCustomizerWidget::BeginDestroy()
{
	ReleaseStudio();
	Super::BeginDestroy();
}

FReply UColdSteelFaceCustomizerWidget::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (InKeyEvent.GetKey() == EKeys::Escape)
	{
		HandleCancel();
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

void UColdSteelFaceCustomizerWidget::BindClick(UButton* Button, TFunction<void()> Fn)
{
	if (!Button) return;
	auto* Relay = NewObject<UColdSteelFaceActionRelay>(this);
	Relay->OnClickFn = MoveTemp(Fn);
	ActionRelays.Add(Relay);
	Button->OnClicked.AddDynamic(Relay, &UColdSteelFaceActionRelay::HandleClick);
}

void UColdSteelFaceCustomizerWidget::BindHold(UButton* Button, TFunction<void()> OnPress, TFunction<void()> OnRelease)
{
	if (!Button) return;
	auto* Relay = NewObject<UColdSteelFaceActionRelay>(this);
	Relay->OnPressedFn = MoveTemp(OnPress);
	Relay->OnReleasedFn = MoveTemp(OnRelease);
	ActionRelays.Add(Relay);
	Button->OnPressed.AddDynamic(Relay, &UColdSteelFaceActionRelay::HandlePressed);
	Button->OnReleased.AddDynamic(Relay, &UColdSteelFaceActionRelay::HandleReleased);
}

void UColdSteelFaceCustomizerWidget::OpenWithCurrentProfile()
{
	bIsFemale = false;
	if (const APlayerController* PC = GetOwningPlayer())
	{
		if (const APawn* Pawn = PC->GetPawn())
		{
			if (const auto* Body = Pawn->FindComponentByClass<UFPSPlayerBodyComponent>())
			{
				bIsFemale = FPSFaceCatalog::IsFemaleHead(Body->GetBodyType());
			}
		}
	}

	SavedHairId = FPSFaceCatalog::DefaultHairIdFor(bIsFemale);
	SavedFace = FFPSFaceCustomization();

	if (const UGameInstance* GI = GetGameInstance())
	{
		if (const UColdSteelStatusModel* Model = GI->GetSubsystem<UColdSteelStatusModel>())
		{
			if (!bIsFemale && FPSFaceCatalog::IsFemaleHead(Model->PlayerHeadId()))
			{
				bIsFemale = true;
				SavedHairId = FPSFaceCatalog::DefaultHairIdFor(true);
			}
			const FName ModelHair = Model->PlayerHairId();
			if (!ModelHair.IsNone()) SavedHairId = ModelHair;
			SavedFace = Model->PlayerFaceCustomization();
			SavedFace.Sanitize();
		}
	}

	DraftHairId = SavedHairId;
	DraftFace = SavedFace;
	bComparingOriginal = false;
	bSideViewToggled = false;
	OrbitYaw = 14.f;
	OrbitPitch = -2.f;
	OrbitDistance = GetDefaultZoomDistance();
	OrbitFocusZ = GetDefaultFocusZ();
	TargetOrbitYaw = OrbitYaw;
	TargetOrbitPitch = OrbitPitch;
	TargetOrbitDistance = OrbitDistance;
	TargetFocusZ = OrbitFocusZ;
	bCameraInterpolating = false;

	ClearErrorBanner();
	if (CompareBanner) CompareBanner->SetVisibility(ESlateVisibility::Collapsed);

	RefreshGenderCatalogUI();
	RefreshAllControls();
	StartAssetStreaming();
}

UTextBlock* UColdSteelFaceCustomizerWidget::MakeText(
	const FString& Text, float SizePx, const FLinearColor& Color, bool bSemiBold, bool bMono)
{
	// Project uses FontDPI=72 (1 Slate pt = 1 logical px at 1080p); UMG viewport DPI handles 720p/1080p/1440p/4K cleanly.
	auto* TB = WidgetTree->ConstructWidget<UTextBlock>();
	TB->SetFont(bMono
		? ColdSteelUI::NumberFont(SizePx, bSemiBold)
		: ColdSteelUI::TextFont(SizePx, bSemiBold ? ColdSteelUI::ETextWeight::SemiBold : ColdSteelUI::ETextWeight::Regular));
	TB->SetColorAndOpacity(Color);
	TB->SetText(FText::FromString(Text));
	TB->SetAutoWrapText(false);
	return TB;
}

UButton* UColdSteelFaceCustomizerWidget::MakeChoiceButton(const FString& Label, float HeightPx, float FontPx)
{
	auto* Btn = WidgetTree->ConstructWidget<UButton>();
	Btn->SetStyle(ColdSteelUI::ButtonStyle(1.f));
	Btn->SetClickMethod(EButtonClickMethod::DownAndUp);

	auto* TB = MakeText(Label, FontPx, ColdSteelUI::TextPrimary, false, false);
	Btn->SetContent(TB);
	if (auto* BtnSlot = Cast<UButtonSlot>(TB->Slot))
	{
		BtnSlot->SetHorizontalAlignment(HAlign_Center);
		BtnSlot->SetVerticalAlignment(VAlign_Center);
		BtnSlot->SetPadding(FMargin(8.f, FMath::Max(3.f, (HeightPx - FontPx - 4.f) * 0.30f)));
	}
	return Btn;
}

UColdSteelFaceCustomizerWidget::FSwatchWidgets UColdSteelFaceCustomizerWidget::MakeCircularSwatch(
	UVerticalBox* ParentColumn, const FString& Label, const FColor& SwatchSRGB, bool bIrisStyle)
{
	FSwatchWidgets Result;

	auto* Btn = WidgetTree->ConstructWidget<UButton>();
	FButtonStyle ClearStyle;
	FSlateBrush EmptyBrush;
	EmptyBrush.DrawAs = ESlateBrushDrawType::NoDrawType;
	ClearStyle.SetNormal(EmptyBrush);
	ClearStyle.SetHovered(ColdSteelUI::RoundedBrush(FLinearColor(1.f, 1.f, 1.f, 0.06f), 6.f, FLinearColor::Transparent, 0.f));
	ClearStyle.SetPressed(ColdSteelUI::RoundedBrush(FLinearColor(0.f, 0.f, 0.f, 0.20f), 6.f, FLinearColor::Transparent, 0.f));
	Btn->SetStyle(ClearStyle);
	Btn->SetClickMethod(EButtonClickMethod::DownAndUp);

	auto* Stack = WidgetTree->ConstructWidget<UVerticalBox>();
	Btn->SetContent(Stack);
	if (auto* BSlot = Cast<UButtonSlot>(Stack->Slot))
	{
		BSlot->SetHorizontalAlignment(HAlign_Center);
		BSlot->SetVerticalAlignment(VAlign_Center);
		BSlot->SetPadding(FMargin(2.f, 5.f));
	}

	constexpr float RingDia = 34.f;
	auto* RingSize = WidgetTree->ConstructWidget<USizeBox>();
	RingSize->SetWidthOverride(RingDia);
	RingSize->SetHeightOverride(RingDia);

	auto* Ring = WidgetTree->ConstructWidget<UBorder>();
	Ring->SetBrush(ColdSteelUI::RoundedBrush(
		FLinearColor::FromSRGBColor(FColor(14, 16, 22, 225)),
		RingDia * 0.5f,
		ColdSteelUI::Border,
		1.3f));
	Ring->SetPadding(FMargin(3.f));
	RingSize->SetContent(Ring);

	constexpr float CoreDia = 28.f;
	auto* CoreFill = WidgetTree->ConstructWidget<UBorder>();
	CoreFill->SetBrush(ColdSteelUI::RoundedBrush(
		FLinearColor::FromSRGBColor(SwatchSRGB),
		CoreDia * 0.5f,
		FLinearColor::Transparent,
		0.f));
	Ring->SetContent(CoreFill);

	if (bIrisStyle)
	{
		auto* PupilOverlay = WidgetTree->ConstructWidget<UOverlay>();
		CoreFill->SetContent(PupilOverlay);
		auto* PupilSize = WidgetTree->ConstructWidget<USizeBox>();
		PupilSize->SetWidthOverride(10.f);
		PupilSize->SetHeightOverride(10.f);
		auto* PupilDot = WidgetTree->ConstructWidget<UBorder>();
		PupilDot->SetBrush(ColdSteelUI::RoundedBrush(
			FLinearColor::FromSRGBColor(FColor(12, 12, 14, 242)),
			5.f,
			FLinearColor::FromSRGBColor(FColor(255, 255, 255, 80)),
			0.8f));
		PupilSize->SetContent(PupilDot);
		auto* PSlot = PupilOverlay->AddChildToOverlay(PupilSize);
		PSlot->SetHorizontalAlignment(HAlign_Center);
		PSlot->SetVerticalAlignment(VAlign_Center);
	}

	auto* RSlot = Stack->AddChildToVerticalBox(RingSize);
	RSlot->SetHorizontalAlignment(HAlign_Center);
	RSlot->SetPadding(FMargin(0, 0, 0, 5.f));

	auto* LabelTB = MakeText(Label, 11.5f, ColdSteelUI::TextSecondary, false, false);
	auto* LSlot = Stack->AddChildToVerticalBox(LabelTB);
	LSlot->SetHorizontalAlignment(HAlign_Center);

	if (ParentColumn)
	{
		ParentColumn->AddChildToVerticalBox(Btn)->SetHorizontalAlignment(HAlign_Center);
	}

	Result.Button = Btn;
	Result.RingBorder = Ring;
	Result.LabelText = LabelTB;
	return Result;
}

UColdSteelFaceCustomizerWidget::FSwatchWidgets UColdSteelFaceCustomizerWidget::MakeQuickSkinPill(
	const FString& Label, const FColor& SwatchSRGB)
{
	FSwatchWidgets Result;

	auto* Btn = WidgetTree->ConstructWidget<UButton>();
	Btn->SetStyle(ColdSteelUI::ButtonStyle(1.f));
	Btn->SetClickMethod(EButtonClickMethod::DownAndUp);

	auto* Row = WidgetTree->ConstructWidget<UHorizontalBox>();
	Btn->SetContent(Row);
	if (auto* BSlot = Cast<UButtonSlot>(Row->Slot))
	{
		BSlot->SetHorizontalAlignment(HAlign_Center);
		BSlot->SetVerticalAlignment(VAlign_Center);
		BSlot->SetPadding(FMargin(8.f, 6.f));
	}

	auto* DotSize = WidgetTree->ConstructWidget<USizeBox>();
	DotSize->SetWidthOverride(18.f);
	DotSize->SetHeightOverride(18.f);
	auto* DotRing = WidgetTree->ConstructWidget<UBorder>();
	DotRing->SetBrush(ColdSteelUI::RoundedBrush(
		FLinearColor::FromSRGBColor(SwatchSRGB),
		9.f,
		FLinearColor::FromSRGBColor(FColor(255, 255, 255, 70)),
		1.f));
	DotSize->SetContent(DotRing);
	auto* DSlot = Row->AddChildToHorizontalBox(DotSize);
	DSlot->SetVerticalAlignment(VAlign_Center);
	DSlot->SetPadding(FMargin(0, 0, 7.f, 0));

	auto* LabelTB = MakeText(Label, 12.5f, ColdSteelUI::TextPrimary, false, false);
	Row->AddChildToHorizontalBox(LabelTB)->SetVerticalAlignment(VAlign_Center);

	Result.Button = Btn;
	Result.RingBorder = DotRing;
	Result.LabelText = LabelTB;
	return Result;
}

UTextBlock* UColdSteelFaceCustomizerWidget::AddSectionTitle(UVerticalBox* Parent, const FString& Title)
{
	auto* Row = WidgetTree->ConstructWidget<UHorizontalBox>();

	auto* Accent = WidgetTree->ConstructWidget<USizeBox>();
	Accent->SetWidthOverride(3.f);
	Accent->SetHeightOverride(15.f);
	auto* Bar = WidgetTree->ConstructWidget<UBorder>();
	Bar->SetBrushColor(ColdSteelUI::HUDGold);
	Accent->SetContent(Bar);
	Row->AddChildToHorizontalBox(Accent)->SetVerticalAlignment(VAlign_Center);

	auto* Label = MakeText(Title, 14.f, ColdSteelUI::HUDGoldLight, true, false);
	auto* LSlot = Row->AddChildToHorizontalBox(Label);
	LSlot->SetVerticalAlignment(VAlign_Center);
	LSlot->SetPadding(FMargin(8.f, 0, 0, 0));

	Parent->AddChildToVerticalBox(Row)->SetPadding(FMargin(0, 12.f, 0, 8.f));
	return Label;
}

void UColdSteelFaceCustomizerWidget::RefreshGenderCatalogUI()
{
	if (HeaderTitleText)
	{
		HeaderTitleText->SetText(FText::FromString(bIsFemale ? TEXT("女性外观定制") : TEXT("男性外观定制")));
	}
	if (HairColorSectionText)
	{
		HairColorSectionText->SetText(FText::FromString(bIsFemale
			? TEXT("发色（紧贴发型，自动协调眉色）")
			: TEXT("发色（紧贴发型，自动协调眉须）")));
	}
	if (SecondarySectionText)
	{
		SecondarySectionText->SetText(FText::FromString(bIsFemale ? TEXT("睫毛（6 款）") : TEXT("胡须（6 款）")));
	}

	auto SetBtnLabel = [](UButton* Btn, const TCHAR* Text)
	{
		if (!Btn) return;
		if (auto* TB = Cast<UTextBlock>(Btn->GetContent()))
		{
			TB->SetText(FText::FromString(Text));
		}
	};

	for (int32 I = 0; I < PresetCards.Num(); ++I)
	{
		const auto& P = FPSFaceCatalog::GetPresetFor(bIsFemale, I);
		if (PresetCards[I].NameText.IsValid()) PresetCards[I].NameText->SetText(FText::FromString(P.Name));
		if (PresetCards[I].TaglineText.IsValid()) PresetCards[I].TaglineText->SetText(FText::FromString(P.Tagline));
	}

	const auto* Hairs = FPSFaceCatalog::HairStylesFor(bIsFemale);
	for (int32 I = 0; I < HairStyleButtons.Num() && I < FPSFaceCatalog::HairStyleCount; ++I)
		SetBtnLabel(HairStyleButtons[I], Hairs[I].Label);

	const auto* Brows = FPSFaceCatalog::EyebrowStylesFor(bIsFemale);
	for (int32 I = 0; I < EyebrowStyleButtons.Num() && I < FPSFaceCatalog::EyebrowStyleCount; ++I)
		SetBtnLabel(EyebrowStyleButtons[I], Brows[I].Label);

	const auto* Secondaries = FPSFaceCatalog::SecondaryFacialStylesFor(bIsFemale);
	for (int32 I = 0; I < BeardStyleButtons.Num() && I < FPSFaceCatalog::BeardStyleCount; ++I)
		SetBtnLabel(BeardStyleButtons[I], Secondaries[I].Label);

	const auto* Faces = FPSFaceCatalog::FaceShapesFor(bIsFemale);
	for (int32 I = 0; I < FaceShapeButtons.Num() && I < FPSFaceCatalog::FaceShapeCount; ++I)
		SetBtnLabel(FaceShapeButtons[I], Faces[I].Label);

	const auto* Eyes = FPSFaceCatalog::EyeShapesFor(bIsFemale);
	for (int32 I = 0; I < EyeShapeButtons.Num() && I < FPSFaceCatalog::EyeShapeCount; ++I)
		SetBtnLabel(EyeShapeButtons[I], Eyes[I].Label);

	const auto* Noses = FPSFaceCatalog::NoseShapesFor(bIsFemale);
	for (int32 I = 0; I < NoseShapeButtons.Num() && I < FPSFaceCatalog::NoseShapeCount; ++I)
		SetBtnLabel(NoseShapeButtons[I], Noses[I].Label);

	const auto* Mouths = FPSFaceCatalog::MouthShapesFor(bIsFemale);
	for (int32 I = 0; I < MouthShapeButtons.Num() && I < FPSFaceCatalog::MouthShapeCount; ++I)
		SetBtnLabel(MouthShapeButtons[I], Mouths[I].Label);
}

UBorder* UColdSteelFaceCustomizerWidget::MakeSculptSliderCard(
	const FString& Label, const FString& LeftHint, const FString& RightHint, int8 FFPSFaceCustomization::* Field)
{
	auto* Card = WidgetTree->ConstructWidget<UBorder>();
	Card->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::HUDChipFill, 6.f, ColdSteelUI::Border, 1.f));
	Card->SetPadding(FMargin(10.f, 7.f));

	auto* VBox = WidgetTree->ConstructWidget<UVerticalBox>();
	Card->SetContent(VBox);

	auto* TopRow = WidgetTree->ConstructWidget<UHorizontalBox>();
	VBox->AddChildToVerticalBox(TopRow)->SetPadding(FMargin(0, 0, 0, 4.f));

	auto* TitleTB = MakeText(Label, 13.f, ColdSteelUI::TextPrimary, false, false);
	auto* TitleSlot = TopRow->AddChildToHorizontalBox(TitleTB);
	TitleSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	TitleSlot->SetVerticalAlignment(VAlign_Center);

	auto* ValueTB = MakeText(TEXT("0"), 12.5f, ColdSteelUI::TextSecondary, false, true);
	TopRow->AddChildToHorizontalBox(ValueTB)->SetVerticalAlignment(VAlign_Center);

	auto* BottomRow = WidgetTree->ConstructWidget<UHorizontalBox>();
	VBox->AddChildToVerticalBox(BottomRow);

	auto* LeftTB = MakeText(LeftHint, 11.f, ColdSteelUI::TextTertiary, false, false);
	auto* LSlot = BottomRow->AddChildToHorizontalBox(LeftTB);
	LSlot->SetVerticalAlignment(VAlign_Center);
	LSlot->SetPadding(FMargin(0, 0, 6.f, 0));

	const int32 BindingIdx = SliderBindings.Num();
	TSharedRef<SColdSteelCenterSlider> CenterSlider = SNew(SColdSteelCenterSlider)
		.OnValueChanged([this, BindingIdx](int32 NewVal)
		{
			if (bUpdatingWidgets || !SliderBindings.IsValidIndex(BindingIdx)) return;
			const int8 Clamped = static_cast<int8>(FMath::Clamp(NewVal, -100, 100));
			auto& Binding = SliderBindings[BindingIdx];
			if (DraftFace.*(Binding.Field) != Clamped)
			{
				DraftFace.*(Binding.Field) = Clamped;
				if (Binding.ValueText.IsValid())
				{
					Binding.ValueText->SetText(FText::FromString(FormatSignedInt(Clamped)));
					Binding.ValueText->SetColorAndOpacity(Clamped != 0 ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextSecondary);
				}
				RefreshHeaderAndPresets();
				SyncStudioMeshesAndGrooms(false);
			}
		});

	auto* SliderHost = WidgetTree->ConstructWidget<UNativeWidgetHost>();
	SliderHost->SetContent(CenterSlider);
	auto* SliderSlot = BottomRow->AddChildToHorizontalBox(SliderHost);
	SliderSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	SliderSlot->SetVerticalAlignment(VAlign_Center);

	auto* RightTB = MakeText(RightHint, 11.f, ColdSteelUI::TextTertiary, false, false);
	auto* RSlot = BottomRow->AddChildToHorizontalBox(RightTB);
	RSlot->SetVerticalAlignment(VAlign_Center);
	RSlot->SetPadding(FMargin(6.f, 0, 0, 0));

	SliderBindings.Add({CenterSlider, ValueTB, Field});
	return Card;
}

void UColdSteelFaceCustomizerWidget::AddSculptSliderRow(
	UVerticalBox* Parent, const FString& Label, const FString& LeftHint, const FString& RightHint, int8 FFPSFaceCustomization::* Field)
{
	if (!Parent) return;
	UBorder* Card = MakeSculptSliderCard(Label, LeftHint, RightHint, Field);
	Parent->AddChildToVerticalBox(Card)->SetPadding(FMargin(0, 0, 0, 6.f));
}

void UColdSteelFaceCustomizerWidget::BuildUI()
{
	auto* RootOverlay = WidgetTree->ConstructWidget<UOverlay>();
	WidgetTree->RootWidget = RootOverlay;

	auto* Blur = WidgetTree->ConstructWidget<UBackgroundBlur>();
	Blur->SetBlurStrength(ColdSteelUI::GlassBlurStrength);
	Blur->SetBlurRadius(ColdSteelUI::GlassBlurRadius);
	auto* BlurSlot = RootOverlay->AddChildToOverlay(Blur);
	BlurSlot->SetHorizontalAlignment(HAlign_Fill);
	BlurSlot->SetVerticalAlignment(VAlign_Fill);

	auto* DimOverlay = WidgetTree->ConstructWidget<UBorder>();
	DimOverlay->SetBrushColor(FLinearColor(0.010f, 0.013f, 0.018f, 0.78f));
	DimOverlay->SetPadding(FMargin(28.f, 22.f));
	auto* DimSlot = RootOverlay->AddChildToOverlay(DimOverlay);
	DimSlot->SetHorizontalAlignment(HAlign_Fill);
	DimSlot->SetVerticalAlignment(VAlign_Fill);

	// Outer frame with Cold Steel gold corner chrome overlay
	auto* FrameOverlay = WidgetTree->ConstructWidget<UOverlay>();
	DimOverlay->SetContent(FrameOverlay);

	auto* MainFrame = WidgetTree->ConstructWidget<UBorder>();
	MainFrame->SetBrush(ColdSteelUI::RoundedBrush(
		ColdSteelUI::HUDGlassTint, ColdSteelUI::PanelRadius, ColdSteelUI::HUDGlassBorder, 1.f));
	MainFrame->SetPadding(FMargin(0.f));
	auto* FrameSlot = FrameOverlay->AddChildToOverlay(MainFrame);
	FrameSlot->SetHorizontalAlignment(HAlign_Fill);
	FrameSlot->SetVerticalAlignment(VAlign_Fill);

	auto* ChromeHost = WidgetTree->ConstructWidget<UNativeWidgetHost>();
	ChromeHost->SetVisibility(ESlateVisibility::HitTestInvisible);
	ChromeHost->SetContent(SNew(SFaceGoldCornerChrome));
	auto* ChromeSlot = FrameOverlay->AddChildToOverlay(ChromeHost);
	ChromeSlot->SetHorizontalAlignment(HAlign_Fill);
	ChromeSlot->SetVerticalAlignment(VAlign_Fill);

	auto* MainVBox = WidgetTree->ConstructWidget<UVerticalBox>();
	MainFrame->SetContent(MainVBox);

	// --- Minimal Header Bar ---
	auto* HeaderBorder = WidgetTree->ConstructWidget<UBorder>();
	HeaderBorder->SetBrushColor(ColdSteelUI::HeaderTint);
	HeaderBorder->SetPadding(FMargin(20.f, 11.f));
	MainVBox->AddChildToVerticalBox(HeaderBorder);

	auto* HeaderRow = WidgetTree->ConstructWidget<UHorizontalBox>();
	HeaderBorder->SetContent(HeaderRow);

	HeaderTitleText = MakeText(TEXT("外观定制"), 19.f, ColdSteelUI::TextPrimary, true, false);
	HeaderRow->AddChildToHorizontalBox(HeaderTitleText)
		->SetVerticalAlignment(VAlign_Center);

	UnsavedBadge = WidgetTree->ConstructWidget<UBorder>();
	UnsavedBadge->SetBrush(ColdSteelUI::RoundedBrush(
		ColdSteelUI::ExclusiveCard, 4.f, ColdSteelUI::HUDGold, 1.f));
	UnsavedBadge->SetPadding(FMargin(9.f, 3.f));
	UnsavedBadge->SetContent(MakeText(TEXT("未保存修改"), 11.5f, ColdSteelUI::HUDGoldLight, true, false));
	UnsavedBadge->SetVisibility(ESlateVisibility::Collapsed);
	auto* BadgeSlot = HeaderRow->AddChildToHorizontalBox(UnsavedBadge);
	BadgeSlot->SetVerticalAlignment(VAlign_Center);
	BadgeSlot->SetPadding(FMargin(12.f, 0, 0, 0));

	SummaryText = MakeText(TEXT("原版轮廓 · 原版卷发 · 无胡须"), 13.f, ColdSteelUI::TextSecondary, false, false);
	auto* SumSlot = HeaderRow->AddChildToHorizontalBox(SummaryText);
	SumSlot->SetVerticalAlignment(VAlign_Center);
	SumSlot->SetPadding(FMargin(16.f, 0, 0, 0));

	HeaderRow->AddChildToHorizontalBox(WidgetTree->ConstructWidget<USpacer>())
		->SetSize(FSlateChildSize(ESlateSizeRule::Fill));

	auto* CloseBtn = MakeChoiceButton(TEXT("关闭 [Esc]"), 34.f, 13.f);
	BindClick(CloseBtn, [this]() { HandleCancel(); });
	auto* CloseBox = WidgetTree->ConstructWidget<USizeBox>();
	CloseBox->SetWidthOverride(102.f);
	CloseBox->SetHeightOverride(34.f);
	CloseBox->SetContent(CloseBtn);
	HeaderRow->AddChildToHorizontalBox(CloseBox)->SetVerticalAlignment(VAlign_Center);

	// Optional inline error banner (shown only if Save fails)
	ErrorBanner = WidgetTree->ConstructWidget<UBorder>();
	ErrorBanner->SetBrush(ColdSteelUI::RoundedBrush(
		FLinearColor::FromSRGBColor(FColor(74, 28, 36, 232)),
		4.f, ColdSteelUI::Danger, 1.f));
	ErrorBanner->SetPadding(FMargin(14.f, 7.f));
	ErrorBanner->SetVisibility(ESlateVisibility::Collapsed);
	ErrorText = MakeText(TEXT(""), 13.f, ColdSteelUI::Danger, true, false);
	ErrorBanner->SetContent(ErrorText);
	MainVBox->AddChildToVerticalBox(ErrorBanner)->SetPadding(FMargin(16.f, 8.f, 16.f, 0));

	// --- Split Body: Left 58% Clean Studio | Right 42% 3-Tab Controls ---
	auto* BodyRow = WidgetTree->ConstructWidget<UHorizontalBox>();
	auto* BodySlot = MainVBox->AddChildToVerticalBox(BodyRow);
	BodySlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	BodySlot->SetPadding(FMargin(16.f, 12.f, 16.f, 14.f));

	// --- LEFT 58%: Clean Single-Pass 3D Portrait Studio ---
	auto* StudioFrame = WidgetTree->ConstructWidget<UBorder>();
	StudioFrame->SetBrush(ColdSteelUI::RoundedBrush(
		FLinearColor::FromSRGBColor(FColor(15, 18, 25, 255)),
		ColdSteelUI::CardRadius, ColdSteelUI::Border, 1.f));
	StudioFrame->SetPadding(FMargin(2.f));
	auto* LeftSlot = BodyRow->AddChildToHorizontalBox(StudioFrame);
	FSlateChildSize LeftSize(ESlateSizeRule::Fill);
	LeftSize.Value = 0.58f;
	LeftSlot->SetSize(LeftSize);
	LeftSlot->SetPadding(FMargin(0, 0, 14.f, 0));

	auto* StudioOverlay = WidgetTree->ConstructWidget<UOverlay>();
	StudioFrame->SetContent(StudioOverlay);

	PreviewSlateBrush.DrawAs = ESlateBrushDrawType::NoDrawType;
	PreviewSlateBrush.ImageSize = FVector2D(1024.f, 960.f);

	PreviewHost = WidgetTree->ConstructWidget<UNativeWidgetHost>();
	PreviewHost->SetContent(
		SNew(SM4PreviewSurface)
		.CanRotate_Lambda([this]() { return bStudioReady; })
		.OnOrbit(FWorkbenchOrbit::CreateUObject(this, &ThisClass::HandleOrbitDrag))
		.OnZoom(FWorkbenchZoom::CreateUObject(this, &ThisClass::HandleZoomWheel))
		.OnReset(FSimpleDelegate::CreateUObject(this, &ThisClass::HandleCameraReset))
		[
			SNew(SScaleBox)
			.Stretch(EStretch::ScaleToFit)
			[
				SAssignNew(PreviewSlateImage, SImage)
				.Image(&PreviewSlateBrush)
				.Visibility(EVisibility::HitTestInvisible)
			]
		]);
	auto* HostSlot = StudioOverlay->AddChildToOverlay(PreviewHost);
	HostSlot->SetHorizontalAlignment(HAlign_Fill);
	HostSlot->SetVerticalAlignment(VAlign_Fill);

	StudioStatusText = MakeText(TEXT("正在加载写实头模与毛发资源…"), 15.f, ColdSteelUI::TextSecondary, false, false);
	auto* StatusSlot = StudioOverlay->AddChildToOverlay(StudioStatusText);
	StatusSlot->SetHorizontalAlignment(HAlign_Center);
	StatusSlot->SetVerticalAlignment(VAlign_Center);

	// Top-center Hold-to-Compare banner (shown only while holding Compare)
	CompareBanner = WidgetTree->ConstructWidget<UBorder>();
	CompareBanner->SetBrush(ColdSteelUI::RoundedBrush(
		ColdSteelUI::ExclusiveCard, 6.f, ColdSteelUI::HUDGold, 1.2f));
	CompareBanner->SetPadding(FMargin(16.f, 6.f));
	CompareBanner->SetContent(MakeText(TEXT("正在对比：当前已保存外观（松开恢复编辑预览）"), 13.f, ColdSteelUI::HUDGoldLight, true, false));
	CompareBanner->SetVisibility(ESlateVisibility::Collapsed);
	auto* CmpBannerSlot = StudioOverlay->AddChildToOverlay(CompareBanner);
	CmpBannerSlot->SetHorizontalAlignment(HAlign_Center);
	CmpBannerSlot->SetVerticalAlignment(VAlign_Top);
	CmpBannerSlot->SetPadding(FMargin(0, 14.f, 0, 0));

	// Bottom-center floating dock: Subtle gesture hint + ONLY 3 clean pills
	auto* BottomDockVBox = WidgetTree->ConstructWidget<UVerticalBox>();
	auto* BottomDockSlot = StudioOverlay->AddChildToOverlay(BottomDockVBox);
	BottomDockSlot->SetHorizontalAlignment(HAlign_Center);
	BottomDockSlot->SetVerticalAlignment(VAlign_Bottom);
	BottomDockSlot->SetPadding(FMargin(0, 0, 0, 16.f));

	auto* DragHint = MakeText(TEXT("拖拽旋转 · 滚轮大幅缩放 · 双击复位 · 切眉眼/鼻自动对焦"), 12.f, FLinearColor(0.68f, 0.72f, 0.78f, 0.78f), false, false);
	DragHint->SetVisibility(ESlateVisibility::HitTestInvisible);
	auto* HintSlot = BottomDockVBox->AddChildToVerticalBox(DragHint);
	HintSlot->SetHorizontalAlignment(HAlign_Center);
	HintSlot->SetPadding(FMargin(0, 0, 0, 8.f));

	auto* PillDock = WidgetTree->ConstructWidget<UBorder>();
	PillDock->SetBrush(ColdSteelUI::RoundedBrush(
		FLinearColor::FromSRGBColor(FColor(14, 17, 24, 224)),
		10.f, ColdSteelUI::HUDGlassBorder, 1.f));
	PillDock->SetPadding(FMargin(8.f, 6.f));
	BottomDockVBox->AddChildToVerticalBox(PillDock)->SetHorizontalAlignment(HAlign_Center);

	auto* PillRow = WidgetTree->ConstructWidget<UHorizontalBox>();
	PillDock->SetContent(PillRow);

	auto AddPill = [&](UButton* Btn, float WidthPx, bool bAddGap)
	{
		auto* Box = WidgetTree->ConstructWidget<USizeBox>();
		Box->SetWidthOverride(WidthPx);
		Box->SetHeightOverride(36.f);
		Box->SetContent(Btn);
		auto* PSlot = PillRow->AddChildToHorizontalBox(Box);
		PSlot->SetVerticalAlignment(VAlign_Center);
		if (bAddGap) PSlot->SetPadding(FMargin(0, 0, 8.f, 0));
	};

	SideToggleButton = MakeChoiceButton(TEXT("正 / 侧脸"), 36.f, 13.f);
	BindClick(SideToggleButton, [this]() { HandleToggleSideView(); });
	AddPill(SideToggleButton, 102.f, true);

	LightCycleButton = MakeChoiceButton(TEXT("光影：棚拍"), 36.f, 13.f);
	LightCycleText = Cast<UTextBlock>(LightCycleButton->GetContent());
	BindClick(LightCycleButton, [this]() { HandleCycleLighting(); });
	AddPill(LightCycleButton, 118.f, true);

	CompareHoldButton = MakeChoiceButton(TEXT("按住对比"), 36.f, 13.f);
	BindHold(CompareHoldButton,
		[this]() { HandleComparePressed(); },
		[this]() { HandleCompareReleased(); });
	AddPill(CompareHoldButton, 102.f, false);

	// --- RIGHT 42%: 3 Intuitive Tabs + Gold ScrollBox + Slim Footer ---
	auto* RightVBox = WidgetTree->ConstructWidget<UVerticalBox>();
	auto* RightSlot = BodyRow->AddChildToHorizontalBox(RightVBox);
	FSlateChildSize RightSize(ESlateSizeRule::Fill);
	RightSize.Value = 0.42f;
	RightSlot->SetSize(RightSize);

	// 3 Clean Equal-Width Single-Line Tabs: 预设 | 造型 | 微调
	auto* TabGrid = WidgetTree->ConstructWidget<UUniformGridPanel>();
	TabGrid->SetSlotPadding(FMargin(4.f, 0));
	RightVBox->AddChildToVerticalBox(TabGrid)->SetPadding(FMargin(0, 0, 0, 10.f));

	const TCHAR* TabNames[3] = {TEXT("预设"), TEXT("造型"), TEXT("微调")};
	for (int32 I = 0; I < 3; ++I)
	{
		auto* TabBtn = MakeChoiceButton(TabNames[I], 42.f, 15.f);
		auto* TabBox = WidgetTree->ConstructWidget<USizeBox>();
		TabBox->SetHeightOverride(42.f);
		TabBox->SetContent(TabBtn);
		TabGrid->AddChildToUniformGrid(TabBox, 0, I)->SetHorizontalAlignment(HAlign_Fill);
		BindClick(TabBtn, [this, I]() { SwitchTab(I); });
		TabButtons.Add(TabBtn);
	}

	auto* ContentBorder = WidgetTree->ConstructWidget<UBorder>();
	ContentBorder->SetBrush(ColdSteelUI::RoundedBrush(
		ColdSteelUI::Content, ColdSteelUI::CardRadius, ColdSteelUI::Border, 1.f));
	ContentBorder->SetPadding(FMargin(12.f, 8.f));
	auto* ContentSlot = RightVBox->AddChildToVerticalBox(ContentBorder);
	ContentSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	ContentSlot->SetPadding(FMargin(0, 0, 0, 12.f));

	TabPages = WidgetTree->ConstructWidget<UWidgetSwitcher>();
	ContentBorder->SetContent(TabPages);

	auto AddScrollPage = [&](TFunctionRef<void(UVerticalBox*)> Builder)
	{
		auto* Scroll = WidgetTree->ConstructWidget<UColdSteelScrollBox>();
		Scroll->SetScrollBarVisibility(ESlateVisibility::Visible);
		auto* PageBox = WidgetTree->ConstructWidget<UVerticalBox>();
		auto* PadBorder = WidgetTree->ConstructWidget<UBorder>();
		PadBorder->SetBrushColor(FLinearColor::Transparent);
		PadBorder->SetPadding(FMargin(0, 0, 8.f, 8.f));
		PadBorder->SetContent(PageBox);
		Scroll->AddChild(PadBorder);
		Builder(PageBox);
		TabPages->AddChild(Scroll);
	};

	AddScrollPage([this](UVerticalBox* P) { BuildPresetPage(P); });
	AddScrollPage([this](UVerticalBox* P) { BuildStylePage(P); });
	AddScrollPage([this](UVerticalBox* P) { BuildSculptPage(P); });

	// Slim 4-Action Footer (Left utility pair | Spacer | Right Cancel + Gold Save)
	auto* FooterRow = WidgetTree->ConstructWidget<UHorizontalBox>();
	RightVBox->AddChildToVerticalBox(FooterRow);

	auto AddFooterBtn = [&](const FString& Label, float WidthPx, bool bPrimary, bool bGapRight, TFunction<void()> Fn)
	{
		auto* Btn = MakeChoiceButton(Label, 42.f, 14.f);
		if (bPrimary)
		{
			auto Style = ColdSteelUI::ButtonStyle(1.f);
			Style.SetNormal(ColdSteelUI::RoundedBrush(
				ColdSteelUI::ExclusiveCard, ColdSteelUI::ButtonRadius, ColdSteelUI::HUDGold, 1.4f));
			Style.SetHovered(ColdSteelUI::RoundedBrush(
				ColdSteelUI::ExclusiveCardHover, ColdSteelUI::ButtonRadius, ColdSteelUI::HUDGoldLight, 1.5f));
			Style.SetPressed(ColdSteelUI::RoundedBrush(
				ColdSteelUI::ExclusiveCardPressed, ColdSteelUI::ButtonRadius, ColdSteelUI::HUDGold, 1.4f));
			Btn->SetStyle(Style);
			if (auto* TB = Cast<UTextBlock>(Btn->GetContent()))
			{
				TB->SetColorAndOpacity(ColdSteelUI::HUDGoldLight);
			}
		}
		auto* Box = WidgetTree->ConstructWidget<USizeBox>();
		Box->SetWidthOverride(WidthPx);
		Box->SetHeightOverride(42.f);
		Box->SetContent(Btn);
		auto* FSlot = FooterRow->AddChildToHorizontalBox(Box);
		FSlot->SetVerticalAlignment(VAlign_Center);
		if (bGapRight) FSlot->SetPadding(FMargin(0, 0, 8.f, 0));
		BindClick(Btn, MoveTemp(Fn));
	};

	AddFooterBtn(TEXT("随机"), 78.f, false, true, [this]() { HandleRandomize(); });
	AddFooterBtn(TEXT("恢复默认"), 102.f, false, false, [this]() { HandleResetDefault(); });
	FooterRow->AddChildToHorizontalBox(WidgetTree->ConstructWidget<USpacer>())
		->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	AddFooterBtn(TEXT("取消"), 82.f, false, true, [this]() { HandleCancel(); });
	AddFooterBtn(TEXT("保存外观"), 124.f, true, false, [this]() { HandleSave(); });

	SwitchTab(0);
}

void UColdSteelFaceCustomizerWidget::BuildPresetPage(UVerticalBox* Page)
{
	AddSectionTitle(Page, TEXT("选择预设形象（16 款，点击即换，可随时微调）"));

	auto* Grid = WidgetTree->ConstructWidget<UUniformGridPanel>();
	Grid->SetSlotPadding(FMargin(5.f));
	Page->AddChildToVerticalBox(Grid);

	PresetCards.Reset();
	for (int32 I = 0; I < FPSFaceCatalog::PresetCount; ++I)
	{
		const auto& Preset = FPSFaceCatalog::GetPreset(I);
		auto* Btn = WidgetTree->ConstructWidget<UButton>();
		Btn->SetStyle(ColdSteelUI::ButtonStyle(1.f));
		Btn->SetClickMethod(EButtonClickMethod::DownAndUp);

		// Horizontal Card: Left true-aspect vertical portrait (84x100 = 0.84 ratio) | Right title + tagline + badge
		auto* CardRow = WidgetTree->ConstructWidget<UHorizontalBox>();
		Btn->SetContent(CardRow);
		if (auto* BSlot = Cast<UButtonSlot>(CardRow->Slot))
		{
			BSlot->SetHorizontalAlignment(HAlign_Fill);
			BSlot->SetVerticalAlignment(VAlign_Center);
			BSlot->SetPadding(FMargin(9.f, 8.f));
		}

		auto* PortraitSize = WidgetTree->ConstructWidget<USizeBox>();
		PortraitSize->SetWidthOverride(84.f);
		PortraitSize->SetHeightOverride(100.f);

		auto* PortraitBorder = WidgetTree->ConstructWidget<UBorder>();
		PortraitBorder->SetBrush(ColdSteelUI::RoundedBrush(
			FLinearColor::FromSRGBColor(FColor(18, 21, 28, 255)),
			6.f, ColdSteelUI::Border, 1.f));
		PortraitBorder->SetPadding(FMargin(1.f));
		PortraitSize->SetContent(PortraitBorder);

		// ScaleBox guarantees 256x304 portrait NEVER stretches horizontally at any window aspect!
		auto* ScaleBox = WidgetTree->ConstructWidget<UScaleBox>();
		ScaleBox->SetStretch(EStretch::ScaleToFit);
		PortraitBorder->SetContent(ScaleBox);

		auto* PortraitImg = WidgetTree->ConstructWidget<UImage>();
		PortraitImg->SetColorAndOpacity(FLinearColor::White);
		ScaleBox->SetContent(PortraitImg);

		auto* PSlot = CardRow->AddChildToHorizontalBox(PortraitSize);
		PSlot->SetVerticalAlignment(VAlign_Center);
		PSlot->SetPadding(FMargin(0, 0, 12.f, 0));

		auto* TextCol = WidgetTree->ConstructWidget<UVerticalBox>();
		auto* ColSlot = CardRow->AddChildToHorizontalBox(TextCol);
		ColSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		ColSlot->SetVerticalAlignment(VAlign_Center);

		auto* NameTB = MakeText(Preset.Name, 15.f, ColdSteelUI::TextPrimary, true, false);
		TextCol->AddChildToVerticalBox(NameTB)->SetPadding(FMargin(0, 0, 0, 4.f));

		auto* TagTB = MakeText(Preset.Tagline, 11.5f, ColdSteelUI::TextSecondary, false, false);
		TagTB->SetAutoWrapText(true);
		TextCol->AddChildToVerticalBox(TagTB)->SetPadding(FMargin(0, 0, 0, 6.f));

		auto* ActiveBadge = WidgetTree->ConstructWidget<UBorder>();
		ActiveBadge->SetBrush(ColdSteelUI::RoundedBrush(
			ColdSteelUI::ExclusiveCard, 4.f, ColdSteelUI::HUDGold, 1.f));
		ActiveBadge->SetPadding(FMargin(8.f, 2.f));
		ActiveBadge->SetContent(MakeText(TEXT("使用中"), 11.f, ColdSteelUI::HUDGoldLight, true, false));
		ActiveBadge->SetVisibility(ESlateVisibility::Collapsed);
		TextCol->AddChildToVerticalBox(ActiveBadge)->SetHorizontalAlignment(HAlign_Left);

		auto* CardBox = WidgetTree->ConstructWidget<USizeBox>();
		CardBox->SetHeightOverride(118.f);
		CardBox->SetContent(Btn);
		Grid->AddChildToUniformGrid(CardBox, I / 2, I % 2)->SetHorizontalAlignment(HAlign_Fill);

		BindClick(Btn, [this, I]()
		{
			const auto& P = FPSFaceCatalog::GetPresetFor(bIsFemale, I);
			DraftHairId = FName(P.HairId);
			DraftFace = P.Face;
			SetAutoCameraFocus(ECameraFocusMode::Normal);
			OnDraftChanged(true);
		});

		PresetCards.Add({Btn, PortraitImg, PortraitBorder, NameTB, TagTB, ActiveBadge});
	}

	// Quick 5-Pill Skin Tone Selector (matches V3 mockup horizontal pill chips)
	AddSectionTitle(Page, TEXT("快速肤色（头身与换装全同步）"));
	auto* SkinGrid = WidgetTree->ConstructWidget<UUniformGridPanel>();
	SkinGrid->SetSlotPadding(FMargin(4.f, 0));
	Page->AddChildToVerticalBox(SkinGrid)->SetPadding(FMargin(0, 2.f, 0, 8.f));

	QuickSkinSwatches.Reset();
	for (int32 I = 0; I < FPSFaceCatalog::QuickSkinToneCount; ++I)
	{
		const auto& Opt = FPSFaceCatalog::QuickSkinTones[I];
		FSwatchWidgets Sw = MakeQuickSkinPill(Opt.Label, Opt.SwatchSRGB);
		auto* PillBox = WidgetTree->ConstructWidget<USizeBox>();
		PillBox->SetHeightOverride(40.f);
		PillBox->SetContent(Sw.Button.Get());
		SkinGrid->AddChildToUniformGrid(PillBox, 0, I)->SetHorizontalAlignment(HAlign_Fill);
		BindClick(Sw.Button.Get(), [this, I]()
		{
			const auto& T = FPSFaceCatalog::QuickSkinTones[I];
			DraftFace.SkinToneLightness = T.Lightness;
			DraftFace.SkinToneWarmth = T.Warmth;
			OnDraftChanged(false);
		});
		QuickSkinSwatches.Add(Sw);
	}
}

void UColdSteelFaceCustomizerWidget::BuildStylePage(UVerticalBox* Page)
{
	// 1. Hairstyles (10 styles in 5x2 grid)
	AddSectionTitle(Page, TEXT("发型（10 款）"));
	auto* HairGrid = WidgetTree->ConstructWidget<UUniformGridPanel>();
	HairGrid->SetSlotPadding(FMargin(3.f));
	Page->AddChildToVerticalBox(HairGrid);

	HairStyleButtons.Reset();
	for (int32 I = 0; I < FPSFaceCatalog::HairStyleCount; ++I)
	{
		auto* Btn = MakeChoiceButton(FPSFaceCatalog::HairStyles[I].Label, 36.f, 13.f);
		auto* Box = WidgetTree->ConstructWidget<USizeBox>();
		Box->SetHeightOverride(36.f);
		Box->SetContent(Btn);
		HairGrid->AddChildToUniformGrid(Box, I / 5, I % 5)->SetHorizontalAlignment(HAlign_Fill);
		BindClick(Btn, [this, I]()
		{
			DraftHairId = FName(FPSFaceCatalog::HairStylesFor(bIsFemale)[I].Key);
			SetAutoCameraFocus(ECameraFocusMode::Normal);
			OnDraftChanged(true);
		});
		HairStyleButtons.Add(Btn);
	}

	// 2. Hair Color (8 circular swatches in clean 1x8 row)
	HairColorSectionText = AddSectionTitle(Page, TEXT("发色（紧贴发型，自动协调眉须）"));
	auto* HairColorCard = WidgetTree->ConstructWidget<UBorder>();
	HairColorCard->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::HUDChipFill, 6.f, ColdSteelUI::Border, 1.f));
	HairColorCard->SetPadding(FMargin(6.f, 6.f));
	Page->AddChildToVerticalBox(HairColorCard);

	auto* HairColorGrid = WidgetTree->ConstructWidget<UUniformGridPanel>();
	HairColorCard->SetContent(HairColorGrid);
	HairColorSwatches.Reset();
	for (int32 I = 0; I < FPSFaceCatalog::HairColorCount; ++I)
	{
		const auto& Opt = FPSFaceCatalog::HairColors[I];
		FSwatchWidgets Sw = MakeCircularSwatch(nullptr, Opt.Label, Opt.SwatchSRGB, false);
		HairColorGrid->AddChildToUniformGrid(Sw.Button.Get(), 0, I)->SetHorizontalAlignment(HAlign_Center);
		BindClick(Sw.Button.Get(), [this, I]()
		{
			DraftFace.HairColorId = static_cast<uint8>(I);
			OnDraftChanged(false);
		});
		HairColorSwatches.Add(Sw);
	}

	// 3. Beards (Male) / Eyelashes (Female) (6 styles in 3x2 grid)
	SecondarySectionText = AddSectionTitle(Page, TEXT("胡须（6 款）"));
	auto* BeardGrid = WidgetTree->ConstructWidget<UUniformGridPanel>();
	BeardGrid->SetSlotPadding(FMargin(3.f));
	Page->AddChildToVerticalBox(BeardGrid);

	BeardStyleButtons.Reset();
	for (int32 I = 0; I < FPSFaceCatalog::BeardStyleCount; ++I)
	{
		auto* Btn = MakeChoiceButton(FPSFaceCatalog::BeardStyles[I].Label, 36.f, 13.f);
		auto* Box = WidgetTree->ConstructWidget<USizeBox>();
		Box->SetHeightOverride(36.f);
		Box->SetContent(Btn);
		BeardGrid->AddChildToUniformGrid(Box, I / 3, I % 3)->SetHorizontalAlignment(HAlign_Fill);
		BindClick(Btn, [this, I]()
		{
			DraftFace.BeardStyleId = static_cast<uint8>(I);
			SetAutoCameraFocus(bIsFemale ? ECameraFocusMode::EyeCloseup : ECameraFocusMode::Normal);
			OnDraftChanged(true);
		});
		BeardStyleButtons.Add(Btn);
	}

	// 4. Eyebrows (5 styles in 5x1 row)
	AddSectionTitle(Page, TEXT("眉型（5 款）"));
	auto* BrowGrid = WidgetTree->ConstructWidget<UUniformGridPanel>();
	BrowGrid->SetSlotPadding(FMargin(3.f));
	Page->AddChildToVerticalBox(BrowGrid);

	EyebrowStyleButtons.Reset();
	for (int32 I = 0; I < FPSFaceCatalog::EyebrowStyleCount; ++I)
	{
		auto* Btn = MakeChoiceButton(FPSFaceCatalog::EyebrowStyles[I].Label, 36.f, 13.f);
		auto* Box = WidgetTree->ConstructWidget<USizeBox>();
		Box->SetHeightOverride(36.f);
		Box->SetContent(Btn);
		BrowGrid->AddChildToUniformGrid(Box, 0, I)->SetHorizontalAlignment(HAlign_Fill);
		BindClick(Btn, [this, I]()
		{
			DraftFace.EyebrowStyleId = static_cast<uint8>(I);
			SetAutoCameraFocus(ECameraFocusMode::EyeCloseup);
			OnDraftChanged(true);
		});
		EyebrowStyleButtons.Add(Btn);
	}

	// 5. Iris Eye Color (8 circular iris swatches in 1x8 row -> triggers EyeCloseup)
	AddSectionTitle(Page, TEXT("瞳色（点击自动拉近眼部特写）"));
	auto* EyeColorCard = WidgetTree->ConstructWidget<UBorder>();
	EyeColorCard->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::HUDChipFill, 6.f, ColdSteelUI::Border, 1.f));
	EyeColorCard->SetPadding(FMargin(6.f, 6.f));
	Page->AddChildToVerticalBox(EyeColorCard);

	auto* EyeColorGrid = WidgetTree->ConstructWidget<UUniformGridPanel>();
	EyeColorCard->SetContent(EyeColorGrid);
	EyeColorSwatches.Reset();
	for (int32 I = 0; I < FPSFaceCatalog::EyeColorCount; ++I)
	{
		const auto& Opt = FPSFaceCatalog::EyeColors[I];
		FSwatchWidgets Sw = MakeCircularSwatch(nullptr, Opt.Label, Opt.SwatchSRGB, true);
		EyeColorGrid->AddChildToUniformGrid(Sw.Button.Get(), 0, I)->SetHorizontalAlignment(HAlign_Center);
		BindClick(Sw.Button.Get(), [this, I]()
		{
			DraftFace.EyeColorId = static_cast<uint8>(I);
			SetAutoCameraFocus(ECameraFocusMode::EyeCloseup);
			OnDraftChanged(false);
		});
		EyeColorSwatches.Add(Sw);
	}
}

void UColdSteelFaceCustomizerWidget::BuildSculptPage(UVerticalBox* Page)
{
	Accordions.Reset();

	auto AddAccordion = [&](int32 Index, const FString& Title, const FString& Hint, TFunctionRef<void(UVerticalBox*)> FillBody)
	{
		auto* Frame = WidgetTree->ConstructWidget<UBorder>();
		Frame->SetBrush(ColdSteelUI::RoundedBrush(
			FLinearColor::FromSRGBColor(FColor(20, 23, 30, 228)),
			8.f, ColdSteelUI::Border, 1.f));
		Frame->SetPadding(FMargin(0.f));
		Page->AddChildToVerticalBox(Frame)->SetPadding(FMargin(0, 0, 0, 8.f));

		auto* OuterVBox = WidgetTree->ConstructWidget<UVerticalBox>();
		Frame->SetContent(OuterVBox);

		auto* HeaderBtn = WidgetTree->ConstructWidget<UButton>();
		FButtonStyle HStyle;
		HStyle.SetNormal(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(26, 30, 39, 225)), 8.f, FLinearColor::Transparent, 0.f));
		HStyle.SetHovered(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(38, 43, 55, 240)), 8.f, FLinearColor::Transparent, 0.f));
		HStyle.SetPressed(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(18, 20, 27, 245)), 8.f, FLinearColor::Transparent, 0.f));
		HeaderBtn->SetStyle(HStyle);
		HeaderBtn->SetClickMethod(EButtonClickMethod::DownAndUp);

		auto* HeaderRow = WidgetTree->ConstructWidget<UHorizontalBox>();
		HeaderBtn->SetContent(HeaderRow);
		if (auto* HBSlot = Cast<UButtonSlot>(HeaderRow->Slot))
		{
			HBSlot->SetHorizontalAlignment(HAlign_Fill);
			HBSlot->SetVerticalAlignment(VAlign_Center);
			HBSlot->SetPadding(FMargin(14.f, 11.f));
		}

		auto* TitleTB = MakeText(Title, 14.5f, ColdSteelUI::TextPrimary, true, false);
		auto* TSlot = HeaderRow->AddChildToHorizontalBox(TitleTB);
		TSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		TSlot->SetVerticalAlignment(VAlign_Center);

		auto* HintTB = MakeText(Hint, 12.f, ColdSteelUI::TextTertiary, false, false);
		HeaderRow->AddChildToHorizontalBox(HintTB)->SetVerticalAlignment(VAlign_Center);

		OuterVBox->AddChildToVerticalBox(HeaderBtn);
		BindClick(HeaderBtn, [this, Index]() { ToggleAccordion(Index); });

		auto* BodyPad = WidgetTree->ConstructWidget<UBorder>();
		BodyPad->SetBrushColor(FLinearColor::Transparent);
		BodyPad->SetPadding(FMargin(10.f, 6.f, 10.f, 10.f));
		auto* BodyVBox = WidgetTree->ConstructWidget<UVerticalBox>();
		BodyPad->SetContent(BodyVBox);
		OuterVBox->AddChildToVerticalBox(BodyPad);

		// Sub-header row with group reset action
		auto* ResetRow = WidgetTree->ConstructWidget<UHorizontalBox>();
		BodyVBox->AddChildToVerticalBox(ResetRow)->SetPadding(FMargin(2.f, 0, 2.f, 7.f));
		auto* TipTB = MakeText(TEXT("双击任意滑条可快速归零"), 11.5f, ColdSteelUI::TextTertiary, false, false);
		auto* TipSlot = ResetRow->AddChildToHorizontalBox(TipTB);
		TipSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		TipSlot->SetVerticalAlignment(VAlign_Center);

		auto* GroupResetBtn = MakeChoiceButton(TEXT("重置本组"), 26.f, 12.f);
		auto* GRBox = WidgetTree->ConstructWidget<USizeBox>();
		GRBox->SetWidthOverride(78.f);
		GRBox->SetHeightOverride(26.f);
		GRBox->SetContent(GroupResetBtn);
		ResetRow->AddChildToHorizontalBox(GRBox)->SetVerticalAlignment(VAlign_Center);
		BindClick(GroupResetBtn, [this, Index]() { ResetAccordionGroup(Index); });

		FillBody(BodyVBox);
		Accordions.Add({Title, Hint, HeaderBtn, TitleTB, HintTB, Frame, BodyPad});
	};

	auto AddMorphChoiceGrid = [&](UVerticalBox* BodyVBox, const FPSFaceCatalog::FMorphOption* Opts, int32 Count,
		TArray<TObjectPtr<UButton>>& OutButtons, uint8 FFPSFaceCustomization::* MemberField)
	{
		auto* Grid = WidgetTree->ConstructWidget<UUniformGridPanel>();
		Grid->SetSlotPadding(FMargin(3.f));
		BodyVBox->AddChildToVerticalBox(Grid)->SetPadding(FMargin(0, 0, 0, 8.f));
		OutButtons.Reset();
		for (int32 I = 0; I < Count; ++I)
		{
			auto* Btn = MakeChoiceButton(Opts[I].Label, 34.f, 12.5f);
			auto* Box = WidgetTree->ConstructWidget<USizeBox>();
			Box->SetHeightOverride(34.f);
			Box->SetContent(Btn);
			Grid->AddChildToUniformGrid(Box, I / 4, I % 4)->SetHorizontalAlignment(HAlign_Fill);
			BindClick(Btn, [this, I, MemberField]()
			{
				DraftFace.*MemberField = static_cast<uint8>(I);
				OnDraftChanged(false);
			});
			OutButtons.Add(Btn);
		}
	};

	auto AddSliderGridGroup = [&](UVerticalBox* BodyVBox, FPSFaceCatalog::ESculptGroup Group)
	{
		auto* SliderGrid = WidgetTree->ConstructWidget<UUniformGridPanel>();
		SliderGrid->SetSlotPadding(FMargin(4.f, 3.f));
		BodyVBox->AddChildToVerticalBox(SliderGrid);
		int32 Idx = 0;
		for (int32 I = 0; I < FPSFaceCatalog::SculptSliderCount; ++I)
		{
			const auto& D = FPSFaceCatalog::SculptSliders[I];
			if (D.Group == Group)
			{
				UBorder* Card = MakeSculptSliderCard(D.Label, D.LeftHint, D.RightHint, D.Field);
				SliderGrid->AddChildToUniformGrid(Card, Idx / 2, Idx % 2)->SetHorizontalAlignment(HAlign_Fill);
				++Idx;
			}
		}
	};

	// Accordion 0: 脸型轮廓
	AddAccordion(0, TEXT("脸型轮廓"), TEXT("7 基底 · 7 滑条"), [&](UVerticalBox* Body)
	{
		AddMorphChoiceGrid(Body, FPSFaceCatalog::FaceShapes, FPSFaceCatalog::FaceShapeCount, FaceShapeButtons, &FFPSFaceCustomization::FaceShapeId);
		AddSliderGridGroup(Body, FPSFaceCatalog::ESculptGroup::Face);
	});

	// Accordion 1: 眉眼细节
	AddAccordion(1, TEXT("眉眼细节"), TEXT("展开自动眼部特写"), [&](UVerticalBox* Body)
	{
		AddMorphChoiceGrid(Body, FPSFaceCatalog::EyeShapes, FPSFaceCatalog::EyeShapeCount, EyeShapeButtons, &FFPSFaceCustomization::EyeShapeId);
		AddSliderGridGroup(Body, FPSFaceCatalog::ESculptGroup::Eye);
	});

	// Accordion 2: 鼻型轮廓
	AddAccordion(2, TEXT("鼻型轮廓"), TEXT("展开自动侧颜视角"), [&](UVerticalBox* Body)
	{
		AddMorphChoiceGrid(Body, FPSFaceCatalog::NoseShapes, FPSFaceCatalog::NoseShapeCount, NoseShapeButtons, &FFPSFaceCustomization::NoseShapeId);
		AddSliderGridGroup(Body, FPSFaceCatalog::ESculptGroup::Nose);
	});

	// Accordion 3: 唇形与肤色精细
	AddAccordion(3, TEXT("唇形与肤色精细"), TEXT("唇形 · 发色明度 · 肤色"), [&](UVerticalBox* Body)
	{
		AddMorphChoiceGrid(Body, FPSFaceCatalog::MouthShapes, FPSFaceCatalog::MouthShapeCount, MouthShapeButtons, &FFPSFaceCustomization::MouthShapeId);
		auto* SliderGrid = WidgetTree->ConstructWidget<UUniformGridPanel>();
		SliderGrid->SetSlotPadding(FMargin(4.f, 3.f));
		Body->AddChildToVerticalBox(SliderGrid);
		int32 Idx = 0;
		for (int32 I = 0; I < FPSFaceCatalog::SculptSliderCount; ++I)
		{
			const auto& D = FPSFaceCatalog::SculptSliders[I];
			if (D.Group == FPSFaceCatalog::ESculptGroup::Mouth)
			{
				SliderGrid->AddChildToUniformGrid(MakeSculptSliderCard(D.Label, D.LeftHint, D.RightHint, D.Field), Idx / 2, Idx % 2)
					->SetHorizontalAlignment(HAlign_Fill);
				++Idx;
			}
		}
		SliderGrid->AddChildToUniformGrid(MakeSculptSliderCard(TEXT("发色明度"), TEXT("深"), TEXT("浅"), &FFPSFaceCustomization::HairBrightness), Idx / 2, Idx % 2)
			->SetHorizontalAlignment(HAlign_Fill);
		++Idx;
		SliderGrid->AddChildToUniformGrid(MakeSculptSliderCard(TEXT("肤色明暗"), TEXT("古铜"), TEXT("白皙"), &FFPSFaceCustomization::SkinToneLightness), Idx / 2, Idx % 2)
			->SetHorizontalAlignment(HAlign_Fill);
		++Idx;
		SliderGrid->AddChildToUniformGrid(MakeSculptSliderCard(TEXT("肤色冷暖"), TEXT("冷调"), TEXT("暖调"), &FFPSFaceCustomization::SkinToneWarmth), Idx / 2, Idx % 2)
			->SetHorizontalAlignment(HAlign_Fill);
	});

	ExpandedAccordion = 0;
}

// ============================================================================
// Single-Pass Lit 3D Portrait Studio
// ============================================================================

void UColdSteelFaceCustomizerWidget::StartAssetStreaming()
{
	if (bStudioReady || AssetLoadHandle.IsValid()) return;

	TArray<FSoftObjectPath> Paths;
	Paths.AddUnique(StudioEnvironmentPath);
	Paths.AddUnique(FSoftObjectPath(FPSFaceCatalog::BodyMeshPathFor(bIsFemale)));
	Paths.AddUnique(BackdropCubePath);
	Paths.AddUnique(BackdropMatPath);
	Paths.AddUnique(FSoftObjectPath(FPSFaceCatalog::CustomizableHeadMeshPathFor(bIsFemale)));
	Paths.AddUnique(FSoftObjectPath(FPSFaceCatalog::HairMaterialPathFor(bIsFemale)));

	if (bIsFemale)
	{
		Paths.AddUnique(FSoftObjectPath(FPSFaceCatalog::FemaleEyeLMaterialPath));
		Paths.AddUnique(FSoftObjectPath(FPSFaceCatalog::FemaleEyeRMaterialPath));
	}
	else
	{
		Paths.AddUnique(FSoftObjectPath(FPSFaceCatalog::FaceMaterialPath));
		Paths.AddUnique(FSoftObjectPath(FPSFaceCatalog::EyeMaterialPath));
		Paths.AddUnique(FSoftObjectPath(FPSFaceCatalog::EyelashGroomPath));
		Paths.AddUnique(FSoftObjectPath(FPSFaceCatalog::EyelashBindingPath));
	}

	for (int32 I = 0; I < FPSFaceCatalog::PresetCount; ++I)
	{
		Paths.AddUnique(FSoftObjectPath(FPSFaceCatalog::PresetPortraitPathFor(bIsFemale, I)));
	}

	auto AddGroomSet = [&Paths](const FPSFaceCatalog::FGroomStyleOption* Arr, int32 Count)
	{
		for (int32 I = 0; I < Count; ++I)
		{
			if (Arr[I].GroomAssetPath) Paths.AddUnique(FSoftObjectPath(Arr[I].GroomAssetPath));
			if (Arr[I].BindingAssetPath) Paths.AddUnique(FSoftObjectPath(Arr[I].BindingAssetPath));
		}
	};
	AddGroomSet(FPSFaceCatalog::HairStylesFor(bIsFemale), FPSFaceCatalog::HairStyleCount);
	AddGroomSet(FPSFaceCatalog::EyebrowStylesFor(bIsFemale), FPSFaceCatalog::EyebrowStyleCount);
	AddGroomSet(FPSFaceCatalog::SecondaryFacialStylesFor(bIsFemale), FPSFaceCatalog::BeardStyleCount);

	AssetLoadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
		Paths,
		FStreamableDelegate::CreateWeakLambda(this, [this]() { OnAssetsLoaded(); }));
}

void UColdSteelFaceCustomizerWidget::OnAssetsLoaded()
{
	if (!IsInViewport()) return;

	LoadedPresetPortraits.SetNum(FPSFaceCatalog::PresetCount);
	for (int32 I = 0; I < FPSFaceCatalog::PresetCount; ++I)
	{
		auto* Tex = Cast<UTexture2D>(FSoftObjectPath(FPSFaceCatalog::PresetPortraitPathFor(bIsFemale, I)).ResolveObject());
		LoadedPresetPortraits[I] = Tex;
		if (Tex && PresetCards.IsValidIndex(I) && PresetCards[I].PortraitImage.IsValid())
		{
			PresetCards[I].PortraitImage->SetBrushFromTexture(Tex, true);
		}
	}

	BuildStudioScene();
}

void UColdSteelFaceCustomizerWidget::BuildStudioScene()
{
	if (bStudioReady) return;

	auto* HeadAsset = Cast<USkeletalMesh>(FSoftObjectPath(FPSFaceCatalog::CustomizableHeadMeshPathFor(bIsFemale)).ResolveObject());
	if (!HeadAsset)
	{
		bStudioFailed = true;
		if (StudioStatusText)
		{
			StudioStatusText->SetText(FText::FromString(TEXT("3D 预览头模暂不可用，仍可编辑并保存外观配置")));
			StudioStatusText->SetVisibility(ESlateVisibility::HitTestInvisible);
		}
		return;
	}

	FString FailureReason;
	Studio = FColdSteelPreviewScene::TryCreate(
		FPreviewScene::ConstructionValues()
			.SetEditor(false)
			.SetCreatePhysicsScene(false)
			.SetTransactional(false)
			.SetForceMipsResident(false)
			.SetLightBrightness(2.4f)
			.SetSkyBrightness(1.15f),
		FailureReason);
	if (!Studio)
	{
		bStudioFailed = true;
		if (StudioStatusText)
		{
			StudioStatusText->SetText(FText::FromString(TEXT("3D 预览场景初始化失败，仍可编辑并保存外观配置")));
			StudioStatusText->SetVisibility(ESlateVisibility::HitTestInvisible);
		}
		return;
	}

	Studio->ResumeRendering();
	Studio->GetWorld()->SetShouldTick(false);
	if (auto* Env = Cast<UTextureCube>(StudioEnvironmentPath.ResolveObject()))
	{
		Studio->SetSkyCubemap(Env);
	}
	Studio->DirectionalLight->SetForwardShadingPriority(1);
	Studio->DirectionalLight->SetLightSourceAngle(12.f);
	Studio->DirectionalLight->SetCastShadows(true);

	StudioFillDirLight = NewObject<UDirectionalLightComponent>(GetTransientPackage(), NAME_None, RF_Transient);
	StudioFillDirLight->SetCastShadows(false);
	StudioFillDirLight->SetLightSourceAngle(18.f);
	Studio->AddComponent(StudioFillDirLight, FTransform(FRotator(-8.f, -55.f, 0.f)));

	StudioRimDirLight = NewObject<UDirectionalLightComponent>(GetTransientPackage(), NAME_None, RF_Transient);
	StudioRimDirLight->SetCastShadows(false);
	StudioRimDirLight->SetLightSourceAngle(12.f);
	Studio->AddComponent(StudioRimDirLight, FTransform(FRotator(-20.f, 58.f, 0.f)));

	// Subtle 360-degree dark cold-steel slate studio backdrop walls (prevents harsh #000000 void even at max 185cm zoom-out)
	if (auto* CubeMesh = Cast<UStaticMesh>(BackdropCubePath.ResolveObject()))
	{
		UMaterialInterface* BaseMat = Cast<UMaterialInterface>(BackdropMatPath.ResolveObject());
		const TPair<FVector, FVector> Walls[4] = {
			{ FVector(0.f, -260.f, 145.f), FVector(7.f, 0.1f, 6.f) },
			{ FVector(0.f,  260.f, 145.f), FVector(7.f, 0.1f, 6.f) },
			{ FVector(-260.f, 0.f, 145.f), FVector(0.1f, 7.f, 6.f) },
			{ FVector( 260.f, 0.f, 145.f), FVector(0.1f, 7.f, 6.f) },
		};
		for (const auto& W : Walls)
		{
			auto* WallComp = NewObject<UStaticMeshComponent>(GetTransientPackage(), NAME_None, RF_Transient);
			WallComp->SetStaticMesh(CubeMesh);
			WallComp->SetCastShadow(false);
			WallComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			if (BaseMat)
			{
				if (UMaterialInstanceDynamic* MID = WallComp->CreateDynamicMaterialInstance(0, BaseMat))
				{
					MID->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.015f, 0.019f, 0.028f, 1.0f));
				}
			}
			Studio->AddComponent(WallComp, FTransform(FRotator::ZeroRotator, W.Key, W.Value));
			StudioBackdropMeshes.Add(WallComp);
		}
	}

	PreviewTarget = NewObject<UTextureRenderTarget2D>(this);
	PreviewTarget->RenderTargetFormat = RTF_RGBA8_SRGB;
	PreviewTarget->ClearColor = FLinearColor(0.014f, 0.017f, 0.024f, 1.f);
	PreviewTarget->bAutoGenerateMips = false;
	PreviewTarget->InitAutoFormat(1024, 960);
	PreviewTarget->UpdateResourceImmediate(true);

	PreviewSlateBrush.SetResourceObject(PreviewTarget);
	PreviewSlateBrush.ImageSize = FVector2D(1024.f, 960.f);
	PreviewSlateBrush.DrawAs = ESlateBrushDrawType::Image;
	if (PreviewSlateImage.IsValid())
	{
		PreviewSlateImage->SetImage(&PreviewSlateBrush);
	}

	ColorCapture = NewObject<USceneCaptureComponent2D>(GetTransientPackage(), NAME_None, RF_Transient);
	ColorCapture->TextureTarget = PreviewTarget;
	ColorCapture->CaptureSource = SCS_FinalColorLDR;
	ColorCapture->ProjectionType = ECameraProjectionMode::Perspective;
	ColorCapture->FOVAngle = 36.f; // Horizontal FOV -> ~27deg vertical FOV on landscape studio viewport
	ColorCapture->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
	ColorCapture->bCaptureEveryFrame = false;
	ColorCapture->bCaptureOnMovement = false;
	ColorCapture->bAlwaysPersistRenderingState = true;
	ColorCapture->ShowFlags.SetMaterials(true);
	ColorCapture->ShowFlags.SetLighting(true);
	ColorCapture->ShowFlags.SetDynamicShadows(true);
	ColorCapture->ShowFlags.SetSpecular(true);
	ColorCapture->ShowFlags.SetReflectionEnvironment(true);
	ColorCapture->ShowFlags.SetAtmosphere(false);
	ColorCapture->ShowFlags.SetFog(false);
	ColorCapture->ShowFlags.SetVolumetricFog(false);
	ColorCapture->ShowFlags.SetMotionBlur(false);
	ColorCapture->ShowFlags.SetBloom(false);
	ColorCapture->ShowFlags.SetAntiAliasing(true);
	ColorCapture->ShowFlags.SetTemporalAA(false);
	ColorCapture->PostProcessSettings.bOverride_AutoExposureMethod = true;
	ColorCapture->PostProcessSettings.AutoExposureMethod = AEM_Manual;
	ColorCapture->PostProcessSettings.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
	ColorCapture->PostProcessSettings.AutoExposureApplyPhysicalCameraExposure = false;
	ColorCapture->PostProcessSettings.bOverride_AutoExposureBias = true;
	ColorCapture->PostProcessSettings.AutoExposureBias = 0.05f;
	ColorCapture->PostProcessSettings.bOverride_VignetteIntensity = true;
	ColorCapture->PostProcessSettings.VignetteIntensity = 0.16f;
	Studio->AddComponent(ColorCapture, FTransform::Identity);

	if (auto* BodyAsset = Cast<USkeletalMesh>(FSoftObjectPath(FPSFaceCatalog::BodyMeshPathFor(bIsFemale)).ResolveObject()))
	{
		PreviewBodyMesh = NewObject<USkeletalMeshComponent>(GetTransientPackage(), NAME_None, RF_Transient);
		PreviewBodyMesh->SetSkeletalMeshAsset(BodyAsset);
		PreviewBodyMesh->SetForcedLOD(1);
		PreviewBodyMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Studio->AddComponent(PreviewBodyMesh, FTransform::Identity);
	}

	PreviewHeadMesh = NewObject<USkeletalMeshComponent>(GetTransientPackage(), NAME_None, RF_Transient);
	PreviewHeadMesh->SetSkeletalMeshAsset(HeadAsset);
	PreviewHeadMesh->SkinCacheUsage.Init(ESkinCacheUsage::Enabled, FMath::Max(1, HeadAsset->GetLODNum()));
	PreviewHeadMesh->SetForcedLOD(1);
	PreviewHeadMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	PreviewHeadMesh->bPerBoneMotionBlur = false;
	PreviewHeadMesh->SetAnimationMode(EAnimationMode::AnimationSingleNode);
	PreviewHeadMesh->SetDisablePostProcessBlueprint(true);
	PreviewHeadMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	if (bIsFemale)
	{
		if (auto* EyeLMat = Cast<UMaterialInterface>(FSoftObjectPath(FPSFaceCatalog::FemaleEyeLMaterialPath).ResolveObject()))
		{
			PreviewHeadMesh->SetMaterialByName(TEXT("eyeLeft_shader_shader"), EyeLMat);
		}
		if (auto* EyeRMat = Cast<UMaterialInterface>(FSoftObjectPath(FPSFaceCatalog::FemaleEyeRMaterialPath).ResolveObject()))
		{
			PreviewHeadMesh->SetMaterialByName(TEXT("eyeRight_shader_shader"), EyeRMat);
		}
	}
	else
	{
		if (auto* FaceMat = Cast<UMaterialInterface>(FSoftObjectPath(FPSFaceCatalog::FaceMaterialPath).ResolveObject()))
		{
			PreviewHeadMesh->SetMaterialByName(TEXT("lambert1"), FaceMat);
		}
		if (auto* EyeMat = Cast<UMaterialInterface>(FSoftObjectPath(FPSFaceCatalog::EyeMaterialPath).ResolveObject()))
		{
			PreviewHeadMesh->SetMaterialByName(TEXT("mat_eye"), EyeMat);
		}
	}
	Studio->AddComponent(PreviewHeadMesh, FTransform::Identity);
	PreviewHeadMesh->InitAnim(true);

	bStudioReady = true;
	if (StudioStatusText) StudioStatusText->SetVisibility(ESlateVisibility::Collapsed);

	ResizePreviewTargetToHost();
	ApplyStudioLighting();
	UpdateStudioCamera(false);
	Studio->UpdateCaptureContents();
	SyncStudioMeshesAndGrooms(true);
}

void UColdSteelFaceCustomizerWidget::SyncStudioMeshesAndGrooms(bool bForceGrooms)
{
	if (!bStudioReady || !Studio || !PreviewHeadMesh) return;

	const FName& ActiveHairId = bComparingOriginal ? SavedHairId : DraftHairId;
	const FFPSFaceCustomization& ActiveFace = bComparingOriginal ? SavedFace : DraftFace;

	const bool bNeedGrooms = bForceGrooms
		|| AppliedStudioHairId != ActiveHairId
		|| AppliedStudioEyebrowId != ActiveFace.EyebrowStyleId
		|| AppliedStudioBeardId != ActiveFace.BeardStyleId;

	if (bNeedGrooms)
	{
		for (auto& G : PreviewGrooms)
		{
			if (IsValid(G))
			{
				Studio->RemoveComponent(G);
				G->DestroyComponent();
			}
		}
		PreviewGrooms.Reset();

		auto SpawnGroom = [this](const TCHAR* AssetPath, const TCHAR* BindingPath, FName Tag)
		{
			if (!AssetPath || !BindingPath) return;
			auto* GA = Cast<UGroomAsset>(FSoftObjectPath(AssetPath).ResolveObject());
			auto* GB = Cast<UGroomBindingAsset>(FSoftObjectPath(BindingPath).ResolveObject());
			if (!GA || !GB) return;
			auto* GC = NewObject<UGroomComponent>(GetTransientPackage(), NAME_None, RF_Transient);
			GC->ComponentTags.Add(Tag);
			GC->bUseAttachParentBound = true;
			GC->SetForcedLOD(0);
			GC->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			GC->SimulationSettings.bOverrideSettings = true;
			GC->SimulationSettings.SolverSettings.bEnableSimulation = false;
			GC->SetupAttachment(PreviewHeadMesh);
			GC->SetGroomAsset(GA, GB, false);
			Studio->AddComponent(GC, FTransform::Identity);
			GC->AddTickPrerequisiteComponent(PreviewHeadMesh.Get());
			PreviewGrooms.Add(GC);
		};

		if (bIsFemale)
		{
			const auto& LashOpt = FPSFaceCatalog::FemaleEyelashStyles[FMath::Min<uint8>(ActiveFace.BeardStyleId, FPSFaceCatalog::BeardStyleCount - 1)];
			SpawnGroom(LashOpt.GroomAssetPath, LashOpt.BindingAssetPath, TEXT("HeadEyelashes"));
		}
		else
		{
			SpawnGroom(FPSFaceCatalog::EyelashGroomPath, FPSFaceCatalog::EyelashBindingPath, TEXT("HeadEyelashes"));
			const auto& BeardOpt = FPSFaceCatalog::BeardStyles[FMath::Min<uint8>(ActiveFace.BeardStyleId, FPSFaceCatalog::BeardStyleCount - 1)];
			SpawnGroom(BeardOpt.GroomAssetPath, BeardOpt.BindingAssetPath, TEXT("HeadBeard"));
		}

		const auto& BrowOpt = FPSFaceCatalog::EyebrowStylesFor(bIsFemale)[FMath::Min<uint8>(ActiveFace.EyebrowStyleId, FPSFaceCatalog::EyebrowStyleCount - 1)];
		SpawnGroom(BrowOpt.GroomAssetPath, BrowOpt.BindingAssetPath, TEXT("HeadEyebrows"));

		const int32 HairIdx = FPSFaceCatalog::FindHairIndex(ActiveHairId, bIsFemale);
		const auto& HairOpt = FPSFaceCatalog::HairStylesFor(bIsFemale)[HairIdx];
		SpawnGroom(HairOpt.GroomAssetPath, HairOpt.BindingAssetPath, TEXT("HeadScalpHair"));

		AppliedStudioHairId = ActiveHairId;
		AppliedStudioEyebrowId = ActiveFace.EyebrowStyleId;
		AppliedStudioBeardId = ActiveFace.BeardStyleId;

		if (ColorCapture)
		{
			ColorCapture->ShowOnlyComponents.Reset();
			for (const auto& Wall : StudioBackdropMeshes)
			{
				if (IsValid(Wall)) ColorCapture->ShowOnlyComponents.Add(Wall.Get());
			}
			if (PreviewBodyMesh) ColorCapture->ShowOnlyComponents.Add(PreviewBodyMesh.Get());
			if (PreviewHeadMesh) ColorCapture->ShowOnlyComponents.Add(PreviewHeadMesh.Get());
			for (const auto& G : PreviewGrooms)
			{
				if (IsValid(G)) ColorCapture->ShowOnlyComponents.Add(G.Get());
			}
		}
	}

	FPSFaceCustomizationApply::ApplyAll(PreviewHeadMesh.Get(), PreviewBodyMesh.Get(), PreviewGrooms, ActiveFace);
	PreviewHeadMesh->TickPose(0.f, false);
	PreviewHeadMesh->MarkRenderDynamicDataDirty();
	for (const auto& G : PreviewGrooms)
	{
		if (IsValid(G))
		{
			G->MarkRenderTransformDirty();
		}
	}
	if (PreviewBodyMesh)
	{
		PreviewBodyMesh->TickPose(0.f, false);
		PreviewBodyMesh->RefreshBoneTransforms();
	}

	RequestStudioCapture(bNeedGrooms ? 1.50f : 0.22f);
}

void UColdSteelFaceCustomizerWidget::UpdateStudioCamera(bool bRequestCapture)
{
	if (!ColorCapture) return;

	const float YawRad = FMath::DegreesToRadians(OrbitYaw);
	const float PitchRad = FMath::DegreesToRadians(OrbitPitch);
	const float CosP = FMath::Cos(PitchRad);
	const FVector Offset(
		FMath::Sin(YawRad) * CosP * OrbitDistance,
		FMath::Cos(YawRad) * CosP * OrbitDistance,
		FMath::Sin(PitchRad) * OrbitDistance);

	const FVector Focus(0.f, 4.f, OrbitFocusZ);
	const FVector Eye = Focus + Offset;
	ColorCapture->SetWorldTransform(FTransform((Focus - Eye).Rotation(), Eye));

	if (bRequestCapture)
	{
		RequestStudioCapture(0.08f);
	}
}

void UColdSteelFaceCustomizerWidget::SetAutoCameraFocus(ECameraFocusMode Mode)
{
	const float BaseZ = GetDefaultFocusZ();
	switch (Mode)
	{
	case ECameraFocusMode::EyeCloseup:
		TargetOrbitYaw = 8.f;
		TargetOrbitPitch = 0.f;
		TargetOrbitDistance = 50.f;
		TargetFocusZ = bIsFemale ? 156.4f : 163.0f;
		bSideViewToggled = false;
		break;
	case ECameraFocusMode::NoseProfile:
		TargetOrbitYaw = 44.f;
		TargetOrbitPitch = -1.f;
		TargetOrbitDistance = 66.f;
		TargetFocusZ = bIsFemale ? 153.2f : 160.0f;
		bSideViewToggled = false;
		break;
	case ECameraFocusMode::Side75:
		TargetOrbitYaw = 72.f;
		TargetOrbitPitch = -2.f;
		TargetOrbitDistance = GetDefaultZoomDistance();
		TargetFocusZ = BaseZ;
		bSideViewToggled = true;
		break;
	case ECameraFocusMode::Normal:
	default:
		TargetOrbitYaw = 14.f;
		TargetOrbitPitch = -2.f;
		TargetOrbitDistance = GetDefaultZoomDistance();
		TargetFocusZ = BaseZ;
		bSideViewToggled = false;
		break;
	}
	bCameraInterpolating = true;
	UpdateButtonSelectionStyle(SideToggleButton, bSideViewToggled, 13.f);
	RequestStudioCapture(0.35f);
}

void UColdSteelFaceCustomizerWidget::ApplyStudioLighting()
{
	if (!Studio) return;
	const TCHAR* Labels[3] = {TEXT("光影：棚拍"), TEXT("光影：日光"), TEXT("光影：侧逆")};
	if (LightCycleText)
	{
		LightCycleText->SetText(FText::FromString(Labels[LightingPresetIndex % 3]));
	}

	// Face looks toward +Y, so front lights shine along -Y (negative Yaw).
	switch (LightingPresetIndex % 3)
	{
	case 0: // 棚拍
		Studio->SetLightDirection(FRotator(-16.f, -122.f, 0.f));
		Studio->SetLightBrightness(2.4f);
		Studio->DirectionalLight->SetLightColor(FLinearColor(1.0f, 0.97f, 0.93f));
		if (StudioFillDirLight)
		{
			StudioFillDirLight->SetWorldRotation(FRotator(-6.f, -58.f, 0.f));
			StudioFillDirLight->SetIntensity(1.55f);
			StudioFillDirLight->SetLightColor(FLinearColor(0.90f, 0.95f, 1.0f));
		}
		if (StudioRimDirLight)
		{
			StudioRimDirLight->SetWorldRotation(FRotator(-20.f, 58.f, 0.f));
			StudioRimDirLight->SetIntensity(2.0f);
			StudioRimDirLight->SetLightColor(FLinearColor(0.88f, 0.94f, 1.0f));
		}
		Studio->SetSkyBrightness(1.20f);
		break;

	case 1: // 日光
		Studio->SetLightDirection(FRotator(-34.f, -118.f, 0.f));
		Studio->SetLightBrightness(3.4f);
		Studio->DirectionalLight->SetLightColor(FLinearColor(1.0f, 0.95f, 0.87f));
		if (StudioFillDirLight)
		{
			StudioFillDirLight->SetWorldRotation(FRotator(-12.f, -50.f, 0.f));
			StudioFillDirLight->SetIntensity(1.45f);
			StudioFillDirLight->SetLightColor(FLinearColor(0.84f, 0.92f, 1.0f));
		}
		if (StudioRimDirLight)
		{
			StudioRimDirLight->SetWorldRotation(FRotator(-26.f, 65.f, 0.f));
			StudioRimDirLight->SetIntensity(1.3f);
			StudioRimDirLight->SetLightColor(FLinearColor(1.0f, 0.98f, 0.94f));
		}
		Studio->SetSkyBrightness(1.40f);
		break;

	default: // 侧逆
		Studio->SetLightDirection(FRotator(-16.f, -68.f, 0.f));
		Studio->SetLightBrightness(2.2f);
		Studio->DirectionalLight->SetLightColor(FLinearColor(0.92f, 0.96f, 1.0f));
		if (StudioFillDirLight)
		{
			StudioFillDirLight->SetWorldRotation(FRotator(-10.f, -138.f, 0.f));
			StudioFillDirLight->SetIntensity(0.85f);
			StudioFillDirLight->SetLightColor(FLinearColor(0.78f, 0.86f, 1.0f));
		}
		if (StudioRimDirLight)
		{
			StudioRimDirLight->SetWorldRotation(FRotator(-18.f, 45.f, 0.f));
			StudioRimDirLight->SetIntensity(3.2f);
			StudioRimDirLight->SetLightColor(FLinearColor(1.0f, 0.90f, 0.76f));
		}
		Studio->SetSkyBrightness(0.72f);
		break;
	}

	Studio->UpdateCaptureContents();
	RequestStudioCapture(0.18f);
}

void UColdSteelFaceCustomizerWidget::RequestStudioCapture(float SettleDuration)
{
	SettleRemaining = FMath::Max(SettleRemaining, SettleDuration);
}

void UColdSteelFaceCustomizerWidget::ResizePreviewTargetToHost()
{
	if (!PreviewTarget || !PreviewHost) return;
	const FGeometry& Geo = PreviewHost->GetCachedGeometry();
	const FVector2D Px = Geo.GetLocalSize() * Geo.GetAccumulatedLayoutTransform().GetScale();
	if (Px.X < 64.f || Px.Y < 64.f) return;

	const float MaxEdge = FMath::Max(float(Px.X), float(Px.Y));
	const float CapScale = FMath::Min(1.25f, 1280.f / FMath::Max(1.f, MaxEdge));
	const int32 TargetW = FMath::Clamp(FMath::RoundToInt(Px.X * CapScale) & ~1, 256, 1280);
	const int32 TargetH = FMath::Clamp(FMath::RoundToInt(Px.Y * CapScale) & ~1, 256, 1280);

	if (FMath::Abs(PreviewTarget->SizeX - TargetW) > 6 || FMath::Abs(PreviewTarget->SizeY - TargetH) > 6)
	{
		PreviewTarget->ResizeTarget(TargetW, TargetH);
		PreviewSlateBrush.ImageSize = FVector2D(float(TargetW), float(TargetH));
		RequestStudioCapture(0.20f);
	}
}

void UColdSteelFaceCustomizerWidget::RefreshTextureMipLease()
{
	// Intentionally left empty: forcing all 4K MetaHuman skin/body textures AlwaysResident in PIE
	// trips UE's on-screen "ALWAYS RESIDENT MEMORY EXCEEDS 30%" red banner; normal streaming already keeps the active player head crisp.
}

void UColdSteelFaceCustomizerWidget::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	if (!bStudioReady || !Studio || !ColorCapture) return;

	if (bCameraInterpolating)
	{
		const float Speed = 9.5f;
		OrbitYaw = FMath::FInterpTo(OrbitYaw, TargetOrbitYaw, InDeltaTime, Speed);
		OrbitPitch = FMath::FInterpTo(OrbitPitch, TargetOrbitPitch, InDeltaTime, Speed);
		OrbitDistance = FMath::FInterpTo(OrbitDistance, TargetOrbitDistance, InDeltaTime, Speed);
		OrbitFocusZ = FMath::FInterpTo(OrbitFocusZ, TargetFocusZ, InDeltaTime, Speed);
		UpdateStudioCamera(false);
		RequestStudioCapture(0.06f);

		if (FMath::Abs(OrbitYaw - TargetOrbitYaw) < 0.15f
			&& FMath::Abs(OrbitPitch - TargetOrbitPitch) < 0.15f
			&& FMath::Abs(OrbitDistance - TargetOrbitDistance) < 0.25f
			&& FMath::Abs(OrbitFocusZ - TargetFocusZ) < 0.08f)
		{
			OrbitYaw = TargetOrbitYaw;
			OrbitPitch = TargetOrbitPitch;
			OrbitDistance = TargetOrbitDistance;
			OrbitFocusZ = TargetFocusZ;
			bCameraInterpolating = false;
			UpdateStudioCamera(true);
		}
	}

	ResizePreviewTargetToHost();

	// Keep Studio captures active while any heavy multi-group Groom/Binding finishes async GPU initialization
	// so switching hairstyles (e.g. bob_straight, bob_bangs) never freezes on a bald or half-loaded frame.
	bool bGroomCompiling = false;
	for (const TObjectPtr<UGroomComponent>& G : PreviewGrooms)
	{
		if (IsValid(G) && (G->IsCompiling() || G->IsRenderStateDirty()))
		{
			bGroomCompiling = true;
			break;
		}
	}
	if (bGroomCompiling)
	{
		SettleRemaining = FMath::Max(SettleRemaining, 0.65f);
	}

	CaptureCooldown -= InDeltaTime;
	if (SettleRemaining > 0.f && CaptureCooldown <= 0.f)
	{
		CaptureCooldown = 1.f / 30.f;
		Studio->GetWorld()->SendAllEndOfFrameUpdates();
		ColorCapture->CaptureScene();
	}
	SettleRemaining = FMath::Max(0.f, SettleRemaining - InDeltaTime);
}

void UColdSteelFaceCustomizerWidget::ReleaseStudio()
{
	if (AssetLoadHandle.IsValid())
	{
		AssetLoadHandle->CancelHandle();
		AssetLoadHandle.Reset();
	}
	bStudioReady = false;
	bCameraInterpolating = false;

	for (auto& G : PreviewGrooms)
	{
		if (IsValid(G))
		{
			if (Studio) Studio->RemoveComponent(G);
			G->DestroyComponent();
		}
	}
	PreviewGrooms.Reset();

	for (auto& Wall : StudioBackdropMeshes)
	{
		if (IsValid(Wall))
		{
			if (Studio) Studio->RemoveComponent(Wall);
			Wall->DestroyComponent();
		}
	}
	StudioBackdropMeshes.Reset();

	auto DestroyStudioComp = [this](auto& CompPtr)
	{
		if (IsValid(CompPtr))
		{
			if (Studio) Studio->RemoveComponent(CompPtr);
			CompPtr->DestroyComponent();
		}
		CompPtr = nullptr;
	};
	if (IsValid(ColorCapture))
	{
		ColorCapture->TextureTarget = nullptr;
		ColorCapture->ShowOnlyComponents.Reset();
	}
	DestroyStudioComp(ColorCapture);
	DestroyStudioComp(PreviewHeadMesh);
	DestroyStudioComp(PreviewBodyMesh);
	DestroyStudioComp(StudioFillDirLight);
	DestroyStudioComp(StudioRimDirLight);

	PreviewSlateBrush.SetResourceObject(nullptr);
	PreviewSlateBrush.DrawAs = ESlateBrushDrawType::NoDrawType;
	if (PreviewSlateImage.IsValid())
	{
		PreviewSlateImage->SetImage(&PreviewSlateBrush);
	}
	if (IsValid(PreviewTarget))
	{
		PreviewTarget->ReleaseResource();
	}
	PreviewTarget = nullptr;
	LoadedPresetPortraits.Reset();

	if (Studio)
	{
		Studio->SuspendRendering();
		Studio.Reset();
	}
}

// ============================================================================
// Orbit & Camera Controls
// ============================================================================

void UColdSteelFaceCustomizerWidget::HandleOrbitDrag(FVector2D Delta)
{
	bCameraInterpolating = false;
	OrbitYaw = FMath::Fmod(OrbitYaw - float(Delta.X) * 0.45f, 360.f);
	OrbitPitch = FMath::Clamp(OrbitPitch + float(Delta.Y) * 0.30f, -24.f, 26.f);
	bSideViewToggled = FMath::Abs(OrbitYaw) > 50.f;
	UpdateButtonSelectionStyle(SideToggleButton, bSideViewToggled, 13.f);
	UpdateStudioCamera(true);
}

void UColdSteelFaceCustomizerWidget::HandleZoomWheel(float WheelDelta)
{
	bCameraInterpolating = false;
	OrbitDistance = FMath::Clamp(OrbitDistance - WheelDelta * 8.5f, kZoomMinCm, kZoomMaxCm);
	// Smoothly track eye height when macro-zoomed (30cm) down to chest/shoulder framing when zoomed far out (185cm)
	const float CloseAlpha = FMath::Clamp((kZoomMaxCm - OrbitDistance) / (kZoomMaxCm - kZoomMinCm), 0.f, 1.f);
	const float FarZ = bIsFemale ? 137.0f : 144.0f;
	const float NearZ = bIsFemale ? 156.4f : 163.2f;
	OrbitFocusZ = FMath::Lerp(FarZ, NearZ, FMath::Pow(CloseAlpha, 0.72f));
	UpdateStudioCamera(true);
}

void UColdSteelFaceCustomizerWidget::HandleCameraReset()
{
	SetAutoCameraFocus(ECameraFocusMode::Normal);
}

// ============================================================================
// Navigation, Accordions & Selection Refresh
// ============================================================================

void UColdSteelFaceCustomizerWidget::SwitchTab(int32 TabIndex)
{
	ActiveTabIndex = FMath::Clamp(TabIndex, 0, TabButtons.Num() - 1);
	if (TabPages) TabPages->SetActiveWidgetIndex(ActiveTabIndex);
	for (int32 I = 0; I < TabButtons.Num(); ++I)
	{
		UpdateButtonSelectionStyle(TabButtons[I], I == ActiveTabIndex, 15.f);
	}

	if (ActiveTabIndex == 0)
	{
		SetAutoCameraFocus(ECameraFocusMode::Normal);
	}
	else if (ActiveTabIndex == 2)
	{
		if (ExpandedAccordion == 1) SetAutoCameraFocus(ECameraFocusMode::EyeCloseup);
		else if (ExpandedAccordion == 2) SetAutoCameraFocus(ECameraFocusMode::NoseProfile);
		else SetAutoCameraFocus(ECameraFocusMode::Normal);
	}
}

void UColdSteelFaceCustomizerWidget::ToggleAccordion(int32 Index)
{
	if (!Accordions.IsValidIndex(Index)) return;
	ExpandedAccordion = (ExpandedAccordion == Index) ? -1 : Index;

	if (ExpandedAccordion == 1) SetAutoCameraFocus(ECameraFocusMode::EyeCloseup);
	else if (ExpandedAccordion == 2) SetAutoCameraFocus(ECameraFocusMode::NoseProfile);
	else if (ExpandedAccordion >= 0) SetAutoCameraFocus(ECameraFocusMode::Normal);

	RefreshHeaderAndPresets();
}

void UColdSteelFaceCustomizerWidget::ResetAccordionGroup(int32 Index)
{
	switch (Index)
	{
	case 0:
		DraftFace.FaceShapeId = 0;
		for (int32 I = 0; I < FPSFaceCatalog::SculptSliderCount; ++I)
		{
			if (FPSFaceCatalog::SculptSliders[I].Group == FPSFaceCatalog::ESculptGroup::Face)
				DraftFace.*(FPSFaceCatalog::SculptSliders[I].Field) = 0;
		}
		break;
	case 1:
		DraftFace.EyeShapeId = 0;
		for (int32 I = 0; I < FPSFaceCatalog::SculptSliderCount; ++I)
		{
			if (FPSFaceCatalog::SculptSliders[I].Group == FPSFaceCatalog::ESculptGroup::Eye)
				DraftFace.*(FPSFaceCatalog::SculptSliders[I].Field) = 0;
		}
		break;
	case 2:
		DraftFace.NoseShapeId = 0;
		for (int32 I = 0; I < FPSFaceCatalog::SculptSliderCount; ++I)
		{
			if (FPSFaceCatalog::SculptSliders[I].Group == FPSFaceCatalog::ESculptGroup::Nose)
				DraftFace.*(FPSFaceCatalog::SculptSliders[I].Field) = 0;
		}
		break;
	case 3:
		DraftFace.MouthShapeId = 0;
		for (int32 I = 0; I < FPSFaceCatalog::SculptSliderCount; ++I)
		{
			if (FPSFaceCatalog::SculptSliders[I].Group == FPSFaceCatalog::ESculptGroup::Mouth)
				DraftFace.*(FPSFaceCatalog::SculptSliders[I].Field) = 0;
		}
		DraftFace.HairBrightness = 0;
		DraftFace.SkinToneLightness = 0;
		DraftFace.SkinToneWarmth = 0;
		break;
	default:
		break;
	}
	OnDraftChanged(false);
}

int32 UColdSteelFaceCustomizerWidget::CountAccordionEdits(int32 Index) const
{
	int32 Count = 0;
	auto CountGroupSliders = [this, &Count](FPSFaceCatalog::ESculptGroup G)
	{
		for (int32 I = 0; I < FPSFaceCatalog::SculptSliderCount; ++I)
		{
			if (FPSFaceCatalog::SculptSliders[I].Group == G && DraftFace.*(FPSFaceCatalog::SculptSliders[I].Field) != 0)
			{
				++Count;
			}
		}
	};

	switch (Index)
	{
	case 0:
		if (DraftFace.FaceShapeId != 0) ++Count;
		CountGroupSliders(FPSFaceCatalog::ESculptGroup::Face);
		break;
	case 1:
		if (DraftFace.EyeShapeId != 0) ++Count;
		CountGroupSliders(FPSFaceCatalog::ESculptGroup::Eye);
		break;
	case 2:
		if (DraftFace.NoseShapeId != 0) ++Count;
		CountGroupSliders(FPSFaceCatalog::ESculptGroup::Nose);
		break;
	case 3:
		if (DraftFace.MouthShapeId != 0) ++Count;
		CountGroupSliders(FPSFaceCatalog::ESculptGroup::Mouth);
		if (DraftFace.HairBrightness != 0) ++Count;
		if (DraftFace.SkinToneLightness != 0) ++Count;
		if (DraftFace.SkinToneWarmth != 0) ++Count;
		break;
	default:
		break;
	}
	return Count;
}

void UColdSteelFaceCustomizerWidget::UpdateButtonSelectionStyle(UButton* Button, bool bSelected, float FontPx)
{
	if (!Button) return;
	auto Style = ColdSteelUI::ButtonStyle(1.f);
	if (bSelected)
	{
		Style.SetNormal(ColdSteelUI::RoundedBrush(
			ColdSteelUI::ExclusiveCard, ColdSteelUI::ButtonRadius, ColdSteelUI::HUDGold, 1.3f));
		Style.SetHovered(ColdSteelUI::RoundedBrush(
			ColdSteelUI::ExclusiveCardHover, ColdSteelUI::ButtonRadius, ColdSteelUI::HUDGoldLight, 1.4f));
	}
	Button->SetStyle(Style);
	if (auto* TB = Cast<UTextBlock>(Button->GetContent()))
	{
		TB->SetColorAndOpacity(bSelected ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextPrimary);
	}
}

void UColdSteelFaceCustomizerWidget::RefreshHeaderAndPresets()
{
	const int32 HairIdx = FPSFaceCatalog::FindHairIndex(DraftHairId, bIsFemale);

	if (SummaryText)
	{
		const FString FaceLabel = FPSFaceCatalog::FaceShapesFor(bIsFemale)[DraftFace.FaceShapeId].Label;
		const FString HairLabel = FPSFaceCatalog::HairStylesFor(bIsFemale)[HairIdx].Label;
		const FString SecondaryLabel = FPSFaceCatalog::SecondaryFacialStylesFor(bIsFemale)[DraftFace.BeardStyleId].Label;
		SummaryText->SetText(FText::FromString(FString::Printf(TEXT("%s · %s · %s"), *FaceLabel, *HairLabel, *SecondaryLabel)));
	}

	const bool bDirty = (DraftHairId != SavedHairId) || (DraftFace != SavedFace);
	if (UnsavedBadge)
	{
		UnsavedBadge->SetVisibility(bDirty ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
	}

	for (int32 I = 0; I < PresetCards.Num(); ++I)
	{
		const auto& P = FPSFaceCatalog::GetPresetFor(bIsFemale, I);
		const bool bMatch = (DraftHairId == FName(P.HairId)) && (DraftFace == P.Face);
		const auto& Card = PresetCards[I];
		if (Card.Button.IsValid())
		{
			auto Style = ColdSteelUI::ButtonStyle(1.f);
			if (bMatch)
			{
				Style.SetNormal(ColdSteelUI::RoundedBrush(
					ColdSteelUI::ExclusiveCard, ColdSteelUI::CardRadius, ColdSteelUI::HUDGold, 1.5f));
				Style.SetHovered(ColdSteelUI::RoundedBrush(
					ColdSteelUI::ExclusiveCardHover, ColdSteelUI::CardRadius, ColdSteelUI::HUDGoldLight, 1.6f));
			}
			else
			{
				Style.SetNormal(ColdSteelUI::RoundedBrush(
					ColdSteelUI::HUDChipFill, ColdSteelUI::CardRadius, ColdSteelUI::Border, 1.f));
				Style.SetHovered(ColdSteelUI::RoundedBrush(
					ColdSteelUI::ButtonHover, ColdSteelUI::CardRadius, ColdSteelUI::Accent, 1.f));
			}
			Card.Button->SetStyle(Style);
		}
		if (Card.PortraitBorder.IsValid())
		{
			Card.PortraitBorder->SetBrush(ColdSteelUI::RoundedBrush(
				FLinearColor::FromSRGBColor(FColor(18, 21, 28, 255)),
				6.f,
				bMatch ? ColdSteelUI::HUDGold : ColdSteelUI::Border,
				bMatch ? 1.5f : 1.f));
		}
		if (Card.NameText.IsValid())
		{
			Card.NameText->SetColorAndOpacity(bMatch ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextPrimary);
		}
		if (Card.ActiveBadge.IsValid())
		{
			Card.ActiveBadge->SetVisibility(bMatch ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
		}
	}

	// Quick skin tone pill chips highlight
	for (int32 I = 0; I < QuickSkinSwatches.Num(); ++I)
	{
		const auto& T = FPSFaceCatalog::QuickSkinTones[I];
		const bool bMatch = (FMath::Abs(int32(DraftFace.SkinToneLightness) - int32(T.Lightness)) <= 3)
			&& (FMath::Abs(int32(DraftFace.SkinToneWarmth) - int32(T.Warmth)) <= 3);
		const auto& Sw = QuickSkinSwatches[I];
		if (Sw.Button.IsValid())
		{
			auto Style = ColdSteelUI::ButtonStyle(1.f);
			if (bMatch)
			{
				Style.SetNormal(ColdSteelUI::RoundedBrush(
					ColdSteelUI::ExclusiveCard, ColdSteelUI::ButtonRadius, ColdSteelUI::HUDGold, 1.4f));
				Style.SetHovered(ColdSteelUI::RoundedBrush(
					ColdSteelUI::ExclusiveCardHover, ColdSteelUI::ButtonRadius, ColdSteelUI::HUDGoldLight, 1.5f));
			}
			else
			{
				Style.SetNormal(ColdSteelUI::RoundedBrush(
					ColdSteelUI::HUDChipFill, ColdSteelUI::ButtonRadius, ColdSteelUI::Border, 1.f));
				Style.SetHovered(ColdSteelUI::RoundedBrush(
					ColdSteelUI::ButtonHover, ColdSteelUI::ButtonRadius, ColdSteelUI::Accent, 1.f));
			}
			Sw.Button->SetStyle(Style);
		}
		if (Sw.LabelText.IsValid())
		{
			Sw.LabelText->SetColorAndOpacity(bMatch ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextPrimary);
		}
	}

	auto UpdateCircularSwatchRing = [](const FSwatchWidgets& Sw, bool bSelected)
	{
		if (Sw.RingBorder.IsValid())
		{
			Sw.RingBorder->SetBrush(ColdSteelUI::RoundedBrush(
				FLinearColor::FromSRGBColor(FColor(14, 16, 22, 225)),
				17.f,
				bSelected ? ColdSteelUI::HUDGoldLight : ColdSteelUI::Border,
				bSelected ? 2.2f : 1.2f));
		}
		if (Sw.LabelText.IsValid())
		{
			Sw.LabelText->SetColorAndOpacity(bSelected ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextSecondary);
		}
	};

	for (int32 I = 0; I < HairColorSwatches.Num(); ++I)
	{
		UpdateCircularSwatchRing(HairColorSwatches[I], I == DraftFace.HairColorId);
	}
	for (int32 I = 0; I < EyeColorSwatches.Num(); ++I)
	{
		UpdateCircularSwatchRing(EyeColorSwatches[I], I == DraftFace.EyeColorId);
	}

	for (int32 I = 0; I < Accordions.Num(); ++I)
	{
		const bool bOpen = (I == ExpandedAccordion);
		const int32 Edits = CountAccordionEdits(I);
		const auto& Acc = Accordions[I];
		if (Acc.BodyContainer.IsValid())
		{
			Acc.BodyContainer->SetVisibility(bOpen ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
		}
		if (Acc.FrameBorder.IsValid())
		{
			Acc.FrameBorder->SetBrush(ColdSteelUI::RoundedBrush(
				FLinearColor::FromSRGBColor(FColor(20, 23, 30, 228)),
				8.f,
				bOpen ? ColdSteelUI::HUDGoldRim : ColdSteelUI::Border,
				1.f));
		}
		if (Acc.HeaderText.IsValid())
		{
			const TCHAR* Chevron = bOpen ? TEXT("▾ ") : TEXT("▸ ");
			Acc.HeaderText->SetText(FText::FromString(FString(Chevron) + Acc.BaseTitle));
			Acc.HeaderText->SetColorAndOpacity(bOpen ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextPrimary);
		}
		if (Acc.HintText.IsValid())
		{
			if (Edits > 0)
			{
				Acc.HintText->SetText(FText::FromString(FString::Printf(TEXT("已调 %d 项"), Edits)));
				Acc.HintText->SetColorAndOpacity(ColdSteelUI::HUDGold);
			}
			else
			{
				Acc.HintText->SetText(FText::FromString(Acc.Hint));
				Acc.HintText->SetColorAndOpacity(ColdSteelUI::TextTertiary);
			}
		}
	}
}

void UColdSteelFaceCustomizerWidget::RefreshAllControls()
{
	bUpdatingWidgets = true;
	DraftFace.Sanitize();

	const int32 HairIdx = FPSFaceCatalog::FindHairIndex(DraftHairId, bIsFemale);

	for (int32 I = 0; I < FaceShapeButtons.Num(); ++I) UpdateButtonSelectionStyle(FaceShapeButtons[I], I == DraftFace.FaceShapeId, 12.5f);
	for (int32 I = 0; I < EyeShapeButtons.Num(); ++I) UpdateButtonSelectionStyle(EyeShapeButtons[I], I == DraftFace.EyeShapeId, 12.5f);
	for (int32 I = 0; I < NoseShapeButtons.Num(); ++I) UpdateButtonSelectionStyle(NoseShapeButtons[I], I == DraftFace.NoseShapeId, 12.5f);
	for (int32 I = 0; I < MouthShapeButtons.Num(); ++I) UpdateButtonSelectionStyle(MouthShapeButtons[I], I == DraftFace.MouthShapeId, 12.5f);
	for (int32 I = 0; I < HairStyleButtons.Num(); ++I) UpdateButtonSelectionStyle(HairStyleButtons[I], I == HairIdx, 13.f);
	for (int32 I = 0; I < EyebrowStyleButtons.Num(); ++I) UpdateButtonSelectionStyle(EyebrowStyleButtons[I], I == DraftFace.EyebrowStyleId, 13.f);
	for (int32 I = 0; I < BeardStyleButtons.Num(); ++I) UpdateButtonSelectionStyle(BeardStyleButtons[I], I == DraftFace.BeardStyleId, 13.f);

	for (const auto& B : SliderBindings)
	{
		const int32 Val = static_cast<int32>(DraftFace.*(B.Field));
		if (B.SliderWidget.IsValid())
		{
			B.SliderWidget->SetValue(Val);
		}
		if (B.ValueText.IsValid())
		{
			B.ValueText->SetText(FText::FromString(FormatSignedInt(Val)));
			B.ValueText->SetColorAndOpacity(Val != 0 ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextSecondary);
		}
	}

	RefreshHeaderAndPresets();
	bUpdatingWidgets = false;
}

void UColdSteelFaceCustomizerWidget::OnDraftChanged(bool bGroomChanged)
{
	ClearErrorBanner();
	DraftFace.Sanitize();
	RefreshAllControls();
	SyncStudioMeshesAndGrooms(bGroomChanged);
}

void UColdSteelFaceCustomizerWidget::ShowErrorBanner(const FString& Msg)
{
	if (ErrorText) ErrorText->SetText(FText::FromString(Msg));
	if (ErrorBanner) ErrorBanner->SetVisibility(ESlateVisibility::HitTestInvisible);
}

void UColdSteelFaceCustomizerWidget::ClearErrorBanner()
{
	if (ErrorBanner) ErrorBanner->SetVisibility(ESlateVisibility::Collapsed);
}

// ============================================================================
// Actions
// ============================================================================

void UColdSteelFaceCustomizerWidget::HandleCycleLighting()
{
	LightingPresetIndex = (LightingPresetIndex + 1) % 3;
	ApplyStudioLighting();
}

void UColdSteelFaceCustomizerWidget::HandleToggleSideView()
{
	if (bSideViewToggled)
	{
		SetAutoCameraFocus(ECameraFocusMode::Normal);
	}
	else
	{
		SetAutoCameraFocus(ECameraFocusMode::Side75);
	}
}

void UColdSteelFaceCustomizerWidget::HandleComparePressed()
{
	if (bComparingOriginal) return;
	bComparingOriginal = true;
	if (CompareBanner) CompareBanner->SetVisibility(ESlateVisibility::HitTestInvisible);
	UpdateButtonSelectionStyle(CompareHoldButton, true, 13.f);
	SyncStudioMeshesAndGrooms(true);
}

void UColdSteelFaceCustomizerWidget::HandleCompareReleased()
{
	if (!bComparingOriginal) return;
	bComparingOriginal = false;
	if (CompareBanner) CompareBanner->SetVisibility(ESlateVisibility::Collapsed);
	UpdateButtonSelectionStyle(CompareHoldButton, false, 13.f);
	SyncStudioMeshesAndGrooms(true);
}

void UColdSteelFaceCustomizerWidget::HandleResetDefault()
{
	DraftHairId = FPSFaceCatalog::DefaultHairIdFor(bIsFemale);
	DraftFace = FFPSFaceCustomization();
	SetAutoCameraFocus(ECameraFocusMode::Normal);
	OnDraftChanged(true);
}

void UColdSteelFaceCustomizerWidget::HandleRandomize()
{
	DraftFace = FFPSFaceCustomization();
	DraftFace.FaceShapeId = static_cast<uint8>(FMath::RandRange(0, FPSFaceCatalog::FaceShapeCount - 1));
	DraftFace.EyeShapeId = static_cast<uint8>(FMath::RandRange(0, FPSFaceCatalog::EyeShapeCount - 1));
	DraftFace.NoseShapeId = static_cast<uint8>(FMath::RandRange(0, FPSFaceCatalog::NoseShapeCount - 1));
	DraftFace.MouthShapeId = static_cast<uint8>(FMath::RandRange(0, FPSFaceCatalog::MouthShapeCount - 1));
	DraftFace.EyebrowStyleId = static_cast<uint8>(FMath::RandRange(0, FPSFaceCatalog::EyebrowStyleCount - 1));
	DraftFace.BeardStyleId = static_cast<uint8>(FMath::RandRange(0, FPSFaceCatalog::BeardStyleCount - 1));
	DraftFace.HairColorId = static_cast<uint8>(FMath::RandRange(0, FPSFaceCatalog::HairColorCount - 1));
	DraftFace.EyeColorId = static_cast<uint8>(FMath::RandRange(0, FPSFaceCatalog::EyeColorCount - 1));
	const int32 MaxRandHair = bIsFemale ? (FPSFaceCatalog::HairStyleCount - 1) : (FPSFaceCatalog::HairStyleCount - 2);
	DraftHairId = FName(FPSFaceCatalog::HairStylesFor(bIsFemale)[FMath::RandRange(0, MaxRandHair)].Key);

	for (int32 I = 0; I < FPSFaceCatalog::SculptSliderCount; ++I)
	{
		DraftFace.*(FPSFaceCatalog::SculptSliders[I].Field) = static_cast<int8>(FMath::RandRange(-35, 35));
	}
	DraftFace.SkinToneLightness = static_cast<int8>(FMath::RandRange(-24, 24));
	DraftFace.SkinToneWarmth = static_cast<int8>(FMath::RandRange(-18, 18));
	DraftFace.HairBrightness = static_cast<int8>(FMath::RandRange(-18, 18));

	OnDraftChanged(true);
}

void UColdSteelFaceCustomizerWidget::HandleSave()
{
	DraftFace.Sanitize();
	bool bSaved = false;
	if (APlayerController* PC = GetOwningPlayer())
	{
		if (APawn* Pawn = PC->GetPawn())
		{
			if (auto* Body = Pawn->FindComponentByClass<UFPSPlayerBodyComponent>())
			{
				bSaved = Body->SetFaceCustomization(bIsFemale ? TEXT("kaitlin") : TEXT("jason"), DraftHairId, DraftFace);
			}
		}
	}

	if (!bSaved)
	{
		ShowErrorBanner(TEXT("外观保存失败：请确保角色处于正常活动状态后重试"));
		return;
	}

	SavedHairId = DraftHairId;
	SavedFace = DraftFace;
	ClearErrorBanner();
	OnRequestClose.ExecuteIfBound();
}

void UColdSteelFaceCustomizerWidget::HandleCancel()
{
	OnRequestClose.ExecuteIfBound();
}
