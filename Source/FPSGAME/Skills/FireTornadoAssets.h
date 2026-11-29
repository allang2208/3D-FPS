#pragma once
#include "CoreMinimal.h"

namespace FireTornadoAssets
{
inline constexpr int32 AssetCount = 19;

// Order matches AFPSFireTornado::AssetPaths() and UFPSFireTornadoComponent asset array indices:
//  0: Gather Niagara (hovering mini-vortex at staff tip)
//  1: Column Niagara (main moving tornado 6-emitter Mantaflow fire-whirl)
//  2: Funnel StaticMesh (R2 triple-shell fluted helical vortex + ground suction collar)
//  3: Funnel Material (R2 WPO scrolling BLEND_ALPHA_COMPOSITE flame shell)
//  4: Aim Corridor Decal Material (hold-to-aim straight-line ground corridor, forward chevrons)
//  5: Ground Scorch Decal Material (R2 molten-crack base footprint & cooling scorch wake)
//  6: Cast Sound (Colab Ultra bespoke primary)
//  7: Loop Sound (Colab Ultra bespoke primary)
//  8: End Sound (Colab Ultra bespoke primary)
//  9: Spatial Attenuation (Colab Ultra primary)
// 10: Sound Concurrency (Colab Ultra primary)
// 11: Fallback Cast Sound (reused only while Colab audio is not yet imported)
// 12: Fallback Loop Sound (reused only while Colab audio is not yet imported)
// 13: Heat-Haze StaticMesh (R2 smooth outer refractive distortion shell)
// 14: Heat-Haze Material (R2 refractive scorching-air distortion)
// 15: Launch Burst Niagara (R2 one-shot ground ignition eruption)
// 16: Terminal Explosion Niagara (reused proven Fireball ImpactRealistic combustion blast)
// 17: Terminal Explosion Shockwave Material (reused Fireball HeatShockwave)
// 18: Terminal Explosion Layered Audio (reused Fireball ImpactLayered boom)
inline const TCHAR* const* Paths()
{
    static const TCHAR* List[AssetCount] = {
        TEXT("/Game/Skills/FireTornado20261128/NS_FireTornadoGather.NS_FireTornadoGather"),
        TEXT("/Game/Skills/FireTornado20261128/NS_FireTornadoColumn.NS_FireTornadoColumn"),
        TEXT("/Game/Skills/FireTornado20261128/SM_FireTornadoFunnel.SM_FireTornadoFunnel"),
        TEXT("/Game/Skills/FireTornado20261128/M_FireTornadoFunnel.M_FireTornadoFunnel"),
        TEXT("/Game/Skills/FireTornado20261128/M_FireTornadoAimCorridor.M_FireTornadoAimCorridor"),
        TEXT("/Game/Skills/FireTornado20261128/M_FireTornadoScorch.M_FireTornadoScorch"),
        TEXT("/Game/Skills/FireTornado20261128/Audio/S_FireTornado_Cast.S_FireTornado_Cast"),
        TEXT("/Game/Skills/FireTornado20261128/Audio/S_FireTornado_Loop.S_FireTornado_Loop"),
        TEXT("/Game/Skills/FireTornado20261128/Audio/S_FireTornado_End.S_FireTornado_End"),
        TEXT("/Game/Skills/FireTornado20261128/Audio/ATT_FireTornado.ATT_FireTornado"),
        TEXT("/Game/Skills/FireTornado20261128/Audio/CON_FireTornado.CON_FireTornado"),
        TEXT("/Game/Skills/FireMagic20260921/S_FireMagicCast.S_FireMagicCast"),
        TEXT("/Game/Skills/FireMagic20260921/S_MeteorBurn.S_MeteorBurn"),
        TEXT("/Game/Skills/FireTornado20261128/SM_FireTornadoHeatHaze.SM_FireTornadoHeatHaze"),
        TEXT("/Game/Skills/FireTornado20261128/M_FireTornadoHeatHaze.M_FireTornadoHeatHaze"),
        TEXT("/Game/Skills/FireTornado20261128/NS_FireTornadoLaunchBurst.NS_FireTornadoLaunchBurst"),
        TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/NS_FireballImpactRealistic.NS_FireballImpactRealistic"),
        TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/M_FireballHeatShockwave.M_FireballHeatShockwave"),
        TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/S_FireballImpactLayered.S_FireballImpactLayered"),
    };
    return List;
}
}
