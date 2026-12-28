#pragma once

#include "CoreMinimal.h"

class UM1911DeadeyeBountyComponent;
class FSlateWindowElementList;
class FWidgetStyle;
struct FGeometry;

namespace ColdSteelDeadeyeHUD
{
	/**
	 * Renders the M1911 Deadeye Bounty ("死眼赏金") Baroque Sheriff Gold Filigree Crest HUD
	 * below the crosshair via the single-drawcall GPU shader `M_N9DE_DeadeyeHUD`.
	 * Supports single-wield, lone left-hand, dual-wield (two independent MIDs), ADS dimming,
	 * 0-stack quiet dormancy (62% alpha), and minimal antique-gold micro badge labels.
	 */
	int32 Paint(const UM1911DeadeyeBountyComponent& Deadeye, bool bAiming,
		const FGeometry& Geometry, FSlateWindowElementList& Elements,
		int32 Layer, const FWidgetStyle& Style, float Scale);
}
