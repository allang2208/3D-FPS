#pragma once

#include "CoreMinimal.h"
#include "Components/ContentWidget.h"
#include "ColdSteelPhysicalScaleHost.generated.h"

class SDPIScaler;

/**
 * Reusable UMG container that cancels the viewport's live DPI scale via an internal SDPIScaler,
 * so every dimension inside its UMG subtree stays exact 1:1 physical pixels across startup,
 * PIE embedded-to-fullscreen (F11) transitions, window resizes, and multi-monitor switches.
 *
 * Keeps full UMG WidgetTree parent-child ownership (GC, ReleaseSlateResources, NativeConstruct).
 */
UCLASS(Transient)
class FPSGAME_API UColdSteelPhysicalScaleHost : public UContentWidget
{
	GENERATED_BODY()

public:
	/** Optional deterministic viewport DPI scale override for headless/automated layout audits (<= 0 uses live viewport scale). */
	void SetForcedViewportScale(float InViewportScale);

	/** Returns the live inverse DPI scale currently applied by the internal SDPIScaler. */
	float GetResolvedDPIScale() const;

	virtual void ReleaseSlateResources(bool bReleaseChildren) override;

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void OnSlotAdded(UPanelSlot* InSlot) override;
	virtual void OnSlotRemoved(UPanelSlot* InSlot) override;

private:
	float ComputeInverseViewportScale() const;

	TSharedPtr<SDPIScaler> MyDPIScaler;
	float ForcedViewportScale = 0.f;
};
