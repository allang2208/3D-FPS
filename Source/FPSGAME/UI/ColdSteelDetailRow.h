#pragma once
#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ColdSteelDetailRow.generated.h"

class UBorder;
class UTextBlock;
class UButton;
class UProgressBar;
class UHorizontalBox;
class USizeBox;
class UColdSteelResourceMeter;
enum class EColdSteelVitalsGlyphKind : uint8;

/** One full-width, focusable status row or micro-carved vital tile. Hover and keyboard focus share one detail path. */
UCLASS()
class FPSGAME_API UColdSteelDetailRow : public UUserWidget
{
    GENERATED_BODY()
public:
    void Configure(const FString& Label, float Scale, bool bNumeric = true);
    UColdSteelResourceMeter* ConfigureVitalTile(const FString& Label, EColdSteelVitalsGlyphKind GlyphKind, float Scale, bool bThin = false);
    void UpdateScale(float Scale);
    void SetLabel(const FString& Label);
    void SetValue(const FString& Value, bool bAvailable = true);
    void SetValueColor(const FLinearColor& Color);
    void ClearValueColor();
    void SetBadge(const FString& Badge, const FLinearColor& Color);
    FString GetValue() const;
    FSimpleDelegate ShowDetail;
    FSimpleDelegate HideDetail;
    FSimpleDelegate Allocate;
    void SetCanAllocate(bool bCanAllocate);
    void SetTutorialHighlight(bool bHighlight);
    UProgressBar* AddMeter(const FLinearColor& Color, float Scale);
    UColdSteelResourceMeter* GetResourceMeter() const { return ResourceMeter.Get(); }
protected:
    virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
    virtual void NativeOnMouseEnter(const FGeometry&, const FPointerEvent&) override;
    virtual void NativeOnMouseLeave(const FPointerEvent&) override;
    virtual FReply NativeOnFocusReceived(const FGeometry&, const FFocusEvent&) override;
    virtual void NativeOnFocusLost(const FFocusEvent&) override;
private:
    void RefreshHighlight();
    void ApplyPlusStyle(float Pulse01);
    UPROPERTY(Transient) TObjectPtr<UBorder> Surface;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> NameText;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> BadgeText;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> ValueText;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> PlusText;
    UPROPERTY(Transient) TObjectPtr<UButton> PlusButton;
    UPROPERTY(Transient) TObjectPtr<USizeBox> PlusSize;
    UPROPERTY(Transient) TObjectPtr<USizeBox> MeterTrack;
    UPROPERTY(Transient) TObjectPtr<UProgressBar> Meter;
    UPROPERTY(Transient) TObjectPtr<USizeBox> GlyphSize;
    UPROPERTY(Transient) TObjectPtr<UColdSteelResourceMeter> ResourceMeter;
    UPROPERTY(Transient) TObjectPtr<UHorizontalBox> Line;
    UFUNCTION() void HandleAllocate();
    bool bPointerInside = false;
    bool bNumericValue = true;
    bool bVitalTile = false;
    bool bThinVital = false;
    bool bValueAvailable = true;
    bool bHasCustomValueColor = false;
    bool bTutorialHighlight = false;
    FLinearColor CustomValueColor = FLinearColor::White;
    float VisualScale = 1.f;
    float TutorialPulseTime = 0.f;
};
