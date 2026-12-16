#include "ColdSteelPhysicalScaleHost.h"

#include "Blueprint/WidgetLayoutLibrary.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Widgets/Layout/SDPIScaler.h"
#include "Widgets/SNullWidget.h"

void UColdSteelPhysicalScaleHost::SetForcedViewportScale(float InViewportScale)
{
	ForcedViewportScale = InViewportScale;
	if (MyDPIScaler.IsValid())
	{
		MyDPIScaler->Invalidate(EInvalidateWidgetReason::Layout);
	}
}

float UColdSteelPhysicalScaleHost::ComputeInverseViewportScale() const
{
	if (ForcedViewportScale > 0.f)
	{
		return 1.f / FMath::Max(0.1f, ForcedViewportScale);
	}

	if (const UWorld* World = GetWorld(); World && World->GetGameViewport())
	{
		const float LiveScale = UWidgetLayoutLibrary::GetViewportScale(this);
		if (LiveScale > 0.05f)
		{
			return 1.f / LiveScale;
		}
	}

	return 1.f;
}

float UColdSteelPhysicalScaleHost::GetResolvedDPIScale() const
{
	return ComputeInverseViewportScale();
}

TSharedRef<SWidget> UColdSteelPhysicalScaleHost::RebuildWidget()
{
	TWeakObjectPtr<const UColdSteelPhysicalScaleHost> WeakThis(this);
	MyDPIScaler = SNew(SDPIScaler)
		.DPIScale_Lambda([WeakThis]() -> float
		{
			const UColdSteelPhysicalScaleHost* Self = WeakThis.Get();
			return Self ? Self->ComputeInverseViewportScale() : 1.f;
		});

	if (GetChildrenCount() > 0)
	{
		if (UWidget* Child = GetContent())
		{
			MyDPIScaler->SetContent(Child->TakeWidget());
		}
	}

	return MyDPIScaler.ToSharedRef();
}

void UColdSteelPhysicalScaleHost::OnSlotAdded(UPanelSlot* InSlot)
{
	if (MyDPIScaler.IsValid() && InSlot && InSlot->Content)
	{
		MyDPIScaler->SetContent(InSlot->Content->TakeWidget());
	}
}

void UColdSteelPhysicalScaleHost::OnSlotRemoved(UPanelSlot* InSlot)
{
	if (MyDPIScaler.IsValid())
	{
		MyDPIScaler->SetContent(SNullWidget::NullWidget);
	}
}

void UColdSteelPhysicalScaleHost::ReleaseSlateResources(bool bReleaseChildren)
{
	Super::ReleaseSlateResources(bReleaseChildren);
	MyDPIScaler.Reset();
}
