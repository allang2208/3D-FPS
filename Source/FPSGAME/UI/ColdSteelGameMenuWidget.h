#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "GameFramework/PlayerInput.h"
#include "Styling/SlateTypes.h"
#include "ColdSteelGameMenuWidget.generated.h"

class SVerticalBox;
class SScrollBox;

/** Persistent corner entry and its modal pages. All settings use the local user's config. */
UCLASS()
class FPSGAME_API UColdSteelGameMenuWidget : public UUserWidget
{
    GENERATED_BODY()
public:
    void ShowMenu();
    void ShowWorldMap();
    void HideMenu();
    void GoBack();
    bool IsMenuOpen() const { return bOpen || bMapOpen; }
    bool IsWorldMapOpen() const { return bMapOpen; }
    bool HandleMapShortcut(FKey Key, bool bPressed);
    /** gamedev F-REVEAL-NODES hook: reveals Depth room hops ahead on the local dungeon map and triggers golden contour pulse. */
    int32 RevealDungeonMapNodes(int32 Depth, const FString& BannerTitle = FString(), const FString& BannerDetail = FString());
    const struct FColdSteelMapMarkers* GetMapMarkers() const;
    bool IsMapMovementKey(FKey Key) const { return MapMovementKeys.Contains(Key); }

protected:
    virtual void NativeOnInitialized() override;
    virtual TSharedRef<SWidget> RebuildWidget() override;
    virtual void ReleaseSlateResources(bool bReleaseChildren) override;
    virtual FReply NativeOnPreviewKeyDown(const FGeometry&, const FKeyEvent&) override;

private:
    enum class EPage : uint8 { Main, Settings, Controls, Quit };
    EPage Page = EPage::Main;
    bool bOpen = false;
    bool bMapOpen = false;
    void RecordDungeonPosition();
    TSet<FKey> MapMovementKeys;
    TSharedPtr<class SBox> MapHost;
    TSharedPtr<struct FColdSteelWorldMapSession> MapSession;
    bool bSettingsDirty = false;
    bool bHasMouseX = false, bHasMouseY = false;
    float MasterVolume = 1.f, MusicVolume = 1.f, MouseScale = 1.f;
    bool bInvertY = false;
    FInputAxisProperties BaseMouseX, BaseMouseY;
    FString QuitError;
    FSlateBrush PanelBrush, HeaderBrush, DimBrush;
    FButtonStyle ActionStyle;
    FSliderStyle SliderStyle;
    TSharedPtr<SVerticalBox> Body;
    TSharedPtr<SWidget> DefaultFocus;
    TSharedPtr<SScrollBox> VerticalScroll, HorizontalScroll;

    void SetPage(EPage NewPage);
    void BuildPage();
    void ApplyLocalSettings();
    void SaveSettings();
    void ConfirmQuit();
    float PanelWidth() const;
    FVector2D ViewportSize() const;
    TSharedRef<SWidget> Action(const FString& Label, TFunction<void()> Callback,
        const FString& Key = FString(), bool bDanger = false);
    void AddSection(const FString& Label);
    void AddSlider(const FString& Label, float Min, float Max, TAttribute<float> Value,
        TFunction<void(float)> Changed, TAttribute<FText> Formatted);
};
