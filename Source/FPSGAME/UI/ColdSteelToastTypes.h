#pragma once

#include "CoreMinimal.h"

/** Categories routed through the unified bottom-right Cold Steel Notification Rail. */
enum class EColdSteelToastCategory : uint8
{
    Fishing = 0,
    RecipeUnlock,
    BuildingRepair,
    DefenseUpgrade,
    OutpostUpgrade
};

/** Immutable presentation payload for a single bottom-right notification card. */
struct FColdSteelToastCard
{
    EColdSteelToastCategory Category = EColdSteelToastCategory::RecipeUnlock;

    /** Top-left category pill text (e.g. "鱼王" / "解锁配方" / "修复建筑" / "升级城防" / "升级营地"). */
    FString TagText;

    /** Top-middle muted context tag (e.g. "1×3" / "锻造工作台" / "村庄建筑" / "投石机" / "林道伐木场"). */
    FString MetaText;

    /** Optional top-right accent tag (e.g. "★ 完美刺鱼" / "✦ 传说图纸" / "Lv.4 → Lv.5" / "已满级"). */
    FString BadgeText;

    /** Primary bold title (Row 2). */
    FString Title;

    /** Semi-bold highlight line (Row 3). */
    FString Highlight;

    /** Secondary muted footer line (Row 4). */
    FString Footer;

    /**
     * Content-relative texture path.
     * Supports "UI/...", "ColdSteelUI/...", "ColdSteelData/...", or bare paths relative to Content/ColdSteelData/.
     */
    FString IconPath;

    /** Optional aspect-ratio hint (e.g. fish inventory GridW x GridH); (0,0) auto-fits natural texture aspect. */
    FVector2D IconAspect = FVector2D::ZeroVector;

    /** Optional custom accent color; when A <= 0.01f, resolves automatically from Category. */
    FLinearColor AccentColor = FLinearColor::Transparent;

    /** Display hold duration in seconds (default 4.2s; 5.0s for Trophy Fish / Legendary blueprints). */
    float Duration = 4.2f;
};
