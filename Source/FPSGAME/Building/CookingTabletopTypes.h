#pragma once

#include "CoreMinimal.h"

/** Top-level culinary method dividing recipes into two tactile physical tabletop games. */
enum class ECookingMethod : uint8
{
    /** 炒菜（爆炒）: deep forged-iron wok with rhythmic shake/toss parabolic flipping + high heat control. */
    StirFry,
    /** 煮菜 / 炖菜（煮炖）: heavy copper stewpot with seasoning additions + steady simmer temperature control. */
    SimmerStew
};

/** Interactive 3D tabletop objects on SM_CookingWorkbench_V2_CleanStage. */
enum class ECookingTableObject : uint8
{
    None,
    Knife,
    Ingredient,
    Vessel,
    HeatLever,
    Plate,
    Manual,
    Hourglass
};

struct FCookingTableHit
{
    ECookingTableObject Object = ECookingTableObject::None;
    int32 IngredientIndex = INDEX_NONE;
    FVector WorldPoint = FVector::ZeroVector;

    bool IsValid() const { return Object != ECookingTableObject::None; }
    bool operator==(const FCookingTableHit& Other) const
    {
        return Object == Other.Object && IngredientIndex == Other.IngredientIndex;
    }
    bool operator!=(const FCookingTableHit& Other) const { return !(*this == Other); }
};

namespace CookingTabletop
{
// Re-centered chef POV standing in front of SM_CookingWorkbench_V2 (-Y faces player/open kitchen floor).
// Shifts center cleanly toward the stone stove (+X=Screen Left) so wok + outward handle + 180-deg heat switch
// sit comfortably inside the hero left-center third, foreground serving plate is front-center, and carving board
// + cleaver + raw produce fill right-center cleanly!
inline const FVector Eye(16.0, -162.0, 174.0);
inline const FVector Aim(13.0, -14.0, 95.0);
inline constexpr float FieldOfView = 63.f;

// Vertical top-down overhead cutting-board camera (activated when clicking SM_CookingKnife in prep stage):
// Looking almost straight down (-87 deg pitch, keeping +Y screen-up with zero gimbal-lock flip) centered
// squarely on the oak carving board so the player can click each raw ingredient 1-click-1-chop with precision!
inline const FVector CuttingBoardEye(-59.5, -9.5, 174.0);
inline const FVector CuttingBoardAim(-59.5, -5.5, 94.3);
inline constexpr float CuttingBoardFieldOfView = 50.f;
inline const FVector CuttingBoardKnifeHoverPos(-59.5, 4.0, 107.5);

// Active front stove burner center on SM_CookingWorkbench_V2_CleanStage (Z_deck_top = 91.0 cm).
inline const FVector BurnerCenter(58.0, -18.5, 91.35);
// Flat-plane 180-deg left-to-right cast-iron & bronze damper heat switch mounted flush on front stove deck (Z=91.05).
inline const FVector HeatLeverPos(56.0, -40.7, 91.05);
// Natural ergonomic chef stance angles (UE local +X=Left, -X=Right, -Y=Front):
// Wok outward handle angles front-left (+34 deg) for left hand; spatula rests INSIDE wok angled front-right (-38 deg) for right hand.
inline constexpr float WokRestYawDeg = 34.f;
inline constexpr float SpatulaRestYawDeg = -38.f;
inline const FVector SpatulaInWokRestOffset(-1.5, 2.2, 1.55);

// Relocated hero serving plate in prime UNOBSTRUCTED front-center zone between stove & carving board!
inline const FVector PlatePos(-6.0, -25.0, 90.08);
// Medieval brass & blown-glass cooking hourglass standing flush on cast-iron stove corner beside clay pot
// (completely clear of clay pot lugs, front plating pour arc, rear seasoning deck, and ManualPos!).
inline const FVector HourglassPos(31.0, -4.0, 91.02);
inline constexpr float HourglassHalfHeightCm = 9.0f;
// Interactive forged Chinese chef's cleaver resting cleanly along rear strip of grooved oak carving board (Z=94.25).
inline const FVector ChefKnifeRest(-58.0, 10.5, 94.65);

// Smart slot positions: solid raw produce sits on front carving board (Z=94.30), seasonings stand cleanly behind the serving plate (Z=90.08)!
inline const FVector SolidBoardSlots[3] = {
    FVector(-72.0, -8.5, 94.30),
    FVector(-47.0, -8.5, 94.30),
    FVector(-59.5, -14.5, 94.30),
};
inline const FVector SeasoningDeckSlots[3] = {
    FVector(7.0, 10.5, 90.08),
    FVector(-17.0, 11.5, 90.08),
    FVector(-5.0, 18.0, 90.08),
};
// Direct-add non-choppable ingredients (e.g. fresh farm eggs in stoneware bowl) sit cleanly on the flat oak deck
// between the carving board edge (X=-37) and foreground serving plate/seasonings — clear of the cutting-board zone!
inline const FVector DirectDeckSlots[2] = {
    FVector(-27.5, -5.5, 90.08),
    FVector(-29.0, 12.0, 90.08),
};
// Physical 3D heirloom Cooking Manual (SM_CookingManual_Closed) resting upright-angled on the open front-right oak
// butcher-block strip (in front of the oak carving board, clear of plate, knife & HUD cards — clickable anytime!).
inline const FVector ManualPos(-53.5, -34.2, 90.06);
inline const FRotator ManualRot(0.f, 156.f, 0.f);
inline const FVector ManualScale(0.73, 0.73, 0.73);
inline constexpr int32 MaxTabletopIngredients = 4;
inline constexpr int32 MaxWokFoodPieces = 14;
inline constexpr int32 HoverStencil = 229; // Exact Alchemy/Cooking emerald-green CustomDepth post-process outline stencil!
} // namespace CookingTabletop
