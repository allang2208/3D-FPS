#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Styling/SlateBrush.h"
#include "../Characters/FPSFaceCustomizationTypes.h"
#include "ColdSteelFaceCustomizerWidget.generated.h"

class UBorder;
class UButton;
class UImage;
class UNativeWidgetHost;
class UTextBlock;
class UTexture2D;
class UWidget;
class UWidgetSwitcher;
class UVerticalBox;
class USceneCaptureComponent2D;
class UTextureRenderTarget2D;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class UGroomComponent;
class UUniformGridPanel;
class UDirectionalLightComponent;
class FColdSteelPreviewScene;
class SImage;
class SColdSteelCenterSlider;
struct FStreamableHandle;

/** Deterministic UFUNCTION callback relay for dynamically built buttons and press/release hold controls. */
UCLASS()
class UColdSteelFaceActionRelay : public UObject
{
	GENERATED_BODY()
public:
	TFunction<void()> OnClickFn;
	TFunction<void()> OnPressedFn;
	TFunction<void()> OnReleasedFn;

	UFUNCTION() void HandleClick() { if (OnClickFn) OnClickFn(); }
	UFUNCTION() void HandlePressed() { if (OnPressedFn) OnPressedFn(); }
	UFUNCTION() void HandleReleased() { if (OnReleasedFn) OnReleasedFn(); }
};

/**
 * Cold Steel V3 minimal & intuitive interactive 3D male face customizer (Jason).
 * - Left 60%: Single-pass Lit 3D Portrait Studio (dynamic RT, 4K mip lease, 3 floating pills, smart auto-focus camera).
 * - Right 40%: 3 intuitive tabs (Presets / Style / Sculpt accordion) with full 40-morph & 20-groom support.
 */
UCLASS()
class FPSGAME_API UColdSteelFaceCustomizerWidget : public UUserWidget
{
	GENERATED_BODY()

public:
	UColdSteelFaceCustomizerWidget(const FObjectInitializer& ObjectInitializer);

	FSimpleDelegate OnRequestClose;

	void OpenWithCurrentProfile();
	void ReleaseStudio();

protected:
	virtual void NativeOnInitialized() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;
	virtual void BeginDestroy() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

private:
	enum class ECameraFocusMode : uint8
	{
		Normal,
		EyeCloseup,
		NoseProfile,
		Side75
	};

	// Active character gender mode (true = Female Kaitlin, false = Male Jason)
	bool bIsFemale = false;

	// Saved baseline (for Hold-to-Compare & Unsaved dirty badge)
	FName SavedHairId = TEXT("curly_fade");
	FFPSFaceCustomization SavedFace;

	// Live draft state (committed only on Save)
	FName DraftHairId = TEXT("curly_fade");
	FFPSFaceCustomization DraftFace;

	// Currently mounted studio groom keys
	FName AppliedStudioHairId;
	uint8 AppliedStudioEyebrowId = 255;
	uint8 AppliedStudioBeardId = 255;

	int32 ActiveTabIndex = 0;       // 0: 预设, 1: 造型, 2: 微调
	int32 ExpandedAccordion = 0;    // 0: 脸型, 1: 眉眼, 2: 鼻型, 3: 唇与肤色, -1: 全收起
	int32 LightingPresetIndex = 0;  // 0: 棚拍, 1: 日光, 2: 侧逆
	bool bSideViewToggled = false;
	bool bComparingOriginal = false;
	bool bUpdatingWidgets = false;
	bool bStudioReady = false;
	bool bStudioFailed = false;

	// 3D studio orbit camera with smooth smart auto-focus interpolation
	float OrbitYaw = 14.f;
	float OrbitPitch = -2.f;
	float OrbitDistance = 88.f;
	float OrbitFocusZ = 156.5f;

	float TargetOrbitYaw = 14.f;
	float TargetOrbitPitch = -2.f;
	float TargetOrbitDistance = 88.f;
	float TargetFocusZ = 156.5f;
	bool bCameraInterpolating = false;

	float CaptureCooldown = 0.f;
	float SettleRemaining = 0.f;
	float MipLeaseTimer = 0.f;

	// Single-pass Lit 3D preview studio resources
	TUniquePtr<FColdSteelPreviewScene> Studio;
	TSharedPtr<FStreamableHandle> AssetLoadHandle;
	FSlateBrush PreviewSlateBrush;
	TSharedPtr<SImage> PreviewSlateImage;
	UPROPERTY(Transient) TObjectPtr<UTextureRenderTarget2D> PreviewTarget;
	UPROPERTY(Transient) TObjectPtr<USceneCaptureComponent2D> ColorCapture;
	UPROPERTY(Transient) TObjectPtr<UDirectionalLightComponent> StudioFillDirLight;
	UPROPERTY(Transient) TObjectPtr<UDirectionalLightComponent> StudioRimDirLight;
	UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> PreviewBodyMesh;
	UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> PreviewHeadMesh;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> StudioBackdropMeshes;
	UPROPERTY(Transient) TArray<TObjectPtr<UGroomComponent>> PreviewGrooms;
	UPROPERTY(Transient) TArray<TObjectPtr<UTexture2D>> LoadedPresetPortraits;

	// Header & Studio UI
	UPROPERTY(Transient) TObjectPtr<UNativeWidgetHost> PreviewHost;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> StudioStatusText;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> HeaderTitleText;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> SummaryText;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> HairColorSectionText;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> SecondarySectionText;
	UPROPERTY(Transient) TObjectPtr<UBorder> UnsavedBadge;
	UPROPERTY(Transient) TObjectPtr<UBorder> ErrorBanner;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> ErrorText;
	UPROPERTY(Transient) TObjectPtr<UBorder> CompareBanner;
	UPROPERTY(Transient) TObjectPtr<UButton> SideToggleButton;
	UPROPERTY(Transient) TObjectPtr<UButton> LightCycleButton;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> LightCycleText;
	UPROPERTY(Transient) TObjectPtr<UButton> CompareHoldButton;
	UPROPERTY(Transient) TObjectPtr<UWidgetSwitcher> TabPages;

	// Navigation & selection widgets
	UPROPERTY(Transient) TArray<TObjectPtr<UButton>> TabButtons;
	UPROPERTY(Transient) TArray<TObjectPtr<UButton>> FaceShapeButtons;
	UPROPERTY(Transient) TArray<TObjectPtr<UButton>> EyeShapeButtons;
	UPROPERTY(Transient) TArray<TObjectPtr<UButton>> NoseShapeButtons;
	UPROPERTY(Transient) TArray<TObjectPtr<UButton>> MouthShapeButtons;
	UPROPERTY(Transient) TArray<TObjectPtr<UButton>> HairStyleButtons;
	UPROPERTY(Transient) TArray<TObjectPtr<UButton>> EyebrowStyleButtons;
	UPROPERTY(Transient) TArray<TObjectPtr<UButton>> BeardStyleButtons;
	UPROPERTY(Transient) TArray<TObjectPtr<UColdSteelFaceActionRelay>> ActionRelays;

	struct FPresetCardWidgets
	{
		TWeakObjectPtr<UButton> Button;
		TWeakObjectPtr<UImage> PortraitImage;
		TWeakObjectPtr<UBorder> PortraitBorder;
		TWeakObjectPtr<UTextBlock> NameText;
		TWeakObjectPtr<UTextBlock> TaglineText;
		TWeakObjectPtr<UBorder> ActiveBadge;
	};
	TArray<FPresetCardWidgets> PresetCards;

	struct FSwatchWidgets
	{
		TWeakObjectPtr<UButton> Button;
		TWeakObjectPtr<UBorder> RingBorder;
		TWeakObjectPtr<UTextBlock> LabelText;
	};
	TArray<FSwatchWidgets> QuickSkinSwatches;
	TArray<FSwatchWidgets> HairColorSwatches;
	TArray<FSwatchWidgets> EyeColorSwatches;

	struct FAccordionWidgets
	{
		FString BaseTitle;
		FString Hint;
		TWeakObjectPtr<UButton> HeaderButton;
		TWeakObjectPtr<UTextBlock> HeaderText;
		TWeakObjectPtr<UTextBlock> HintText;
		TWeakObjectPtr<UBorder> FrameBorder;
		TWeakObjectPtr<UWidget> BodyContainer;
	};
	TArray<FAccordionWidgets> Accordions;

	struct FSliderBinding
	{
		TSharedPtr<SColdSteelCenterSlider> SliderWidget;
		TWeakObjectPtr<UTextBlock> ValueText;
		int8 FFPSFaceCustomization::* Field = nullptr;
	};
	TArray<FSliderBinding> SliderBindings;

	// UI construction helpers
	void BuildUI();
	void BindClick(UButton* Button, TFunction<void()> Fn);
	void BindHold(UButton* Button, TFunction<void()> OnPress, TFunction<void()> OnRelease);
	UTextBlock* MakeText(const FString& Text, float SizePx, const FLinearColor& Color, bool bSemiBold = false, bool bMono = false);
	UButton* MakeChoiceButton(const FString& Label, float HeightPx, float FontPx = 14.f);
	FSwatchWidgets MakeCircularSwatch(UVerticalBox* ParentColumn, const FString& Label, const FColor& SwatchSRGB, bool bIrisStyle);
	FSwatchWidgets MakeQuickSkinPill(const FString& Label, const FColor& SwatchSRGB);
	UTextBlock* AddSectionTitle(UVerticalBox* Parent, const FString& Title);
	void RefreshGenderCatalogUI();
	float GetDefaultFocusZ() const { return bIsFemale ? 151.0f : 156.5f; }
	float GetDefaultZoomDistance() const { return bIsFemale ? 92.f : 88.f; }
	UBorder* MakeSculptSliderCard(const FString& Label, const FString& LeftHint, const FString& RightHint, int8 FFPSFaceCustomization::* Field);
	void AddSculptSliderRow(UVerticalBox* Parent, const FString& Label, const FString& LeftHint, const FString& RightHint, int8 FFPSFaceCustomization::* Field);
	void BuildPresetPage(UVerticalBox* Page);
	void BuildStylePage(UVerticalBox* Page);
	void BuildSculptPage(UVerticalBox* Page);

	// Studio lifecycle & rendering
	void StartAssetStreaming();
	void OnAssetsLoaded();
	void BuildStudioScene();
	void SyncStudioMeshesAndGrooms(bool bForceGrooms);
	void UpdateStudioCamera(bool bRequestCapture = true);
	void SetAutoCameraFocus(ECameraFocusMode Mode);
	void ApplyStudioLighting();
	void RequestStudioCapture(float SettleDuration = 0.22f);
	void ResizePreviewTargetToHost();
	void RefreshTextureMipLease();

	// Orbit input handlers
	void HandleOrbitDrag(FVector2D Delta);
	void HandleZoomWheel(float WheelDelta);
	void HandleCameraReset();

	// State & UI refresh
	void SwitchTab(int32 TabIndex);
	void ToggleAccordion(int32 Index);
	void ResetAccordionGroup(int32 Index);
	int32 CountAccordionEdits(int32 Index) const;
	void RefreshAllControls();
	void RefreshHeaderAndPresets();
	void UpdateButtonSelectionStyle(UButton* Button, bool bSelected, float FontPx = 14.f);
	void OnDraftChanged(bool bGroomChanged);
	void ShowErrorBanner(const FString& Msg);
	void ClearErrorBanner();

	// Action handlers
	void HandleSave();
	void HandleCancel();
	void HandleResetDefault();
	void HandleRandomize();
	void HandleCycleLighting();
	void HandleToggleSideView();
	void HandleComparePressed();
	void HandleCompareReleased();
};
