#pragma once
#include "CoreMinimal.h"
#include "ColdSteelInventoryTypes.h"
namespace ColdSteelDetail { enum class EKind : uint8 { Other, Firearm, Bow, Melee, Magic, Staff, Spellbook, Armor, Shield, Tool, Throwable }; }
class UColdSteelStatusModel;
class UGunsmithSystem;
/** A read-only instance supplied by a view which owns its own item list. */
struct FColdSteelItemTooltipPreview
{
    FColdSteelItem Item;
    FString Location, ActionHint;
};
struct FColdSteelTooltipRow
{
    FString Label, Value;
    int32 Tone=0;
    bool bSection=false;
    bool bContinuation=false;
    FString CompactValue;
    bool bStacked=false;
    bool bDashedAfter=false;
    // Show this mechanism after the core grid in both hover and pinned views.
    // Its source stays in the main card for other item-detail consumers.
    bool bPreview=false;
    bool bInlineStatModifier=false;
    FName FieldId=NAME_None; // Unregistered catalogue rows retain their authored section.
    // Scheme B V2 normalized dual-segment bar metadata (12-subclass benchmark engine).
    bool bHasBar=false;
    bool bBarLowerBetter=false;
    float BarBase01=0.f;
    float BarCurrent01=0.f;
    float BarTick01=-1.f;
    uint8 BarStyle=0; // 0=Steel, 1=Magic, 2=Gold
    FString BarDeltaText;
    int32 BarDeltaTone=0; // 1=gain, -1=drawback, 0=neutral
    static FColdSteelTooltipRow Metric(FName Id,const FString& Name,const FString& Text,int32 SemanticTone=0)
    {
        FColdSteelTooltipRow R{Name,Text,SemanticTone};R.FieldId=Id;return R;
    }
    bool ShowsEffectArrow() const;
    bool operator==(const FColdSteelTooltipRow&) const = default;
};
struct FColdSteelTooltipCard
{
    FString Title;
    enum class ERole : uint8 { Other, Enchantment, Modification };
    float MinimumWidth=460;
    TArray<FColdSteelTooltipRow> Rows;
    ERole Role=ERole::Other;
    bool operator==(const FColdSteelTooltipCard&) const = default;
};
/**
 * 「特殊性质」段的一行。Icon 只是语义标签，由 UI 层映射成颜色，
 * 所以目录里新增武器写 traits 就行，不必动 C++。
 */
struct FColdSteelTooltipTrait
{
    FString Icon, Text;
    // Only blue traits belong in 特殊性质. Keep other catalog notes for independent previews.
    bool IsSpecial() const { return Icon == TEXT("special") && !Text.IsEmpty(); }
    bool operator==(const FColdSteelTooltipTrait&) const = default;
};
/**
 * 套装在缩略浮窗里的显示数据：先报「锁子甲套装（4/5）」，再列出
 * 凑齐后才生效的属性。未凑齐也照列，供玩家判断差的那一件值不值得换。
 */
/**
 * 套装单件组件的显示数据：列出所属套装的全部件名及当前穿戴状态，
 * 已穿戴组件在浮窗中用绿色点亮，未穿戴缺失组件按默认字体色显示。
 */
struct FColdSteelTooltipSetPiece
{
    FString Name;
    bool bEquipped = false;
    bool operator==(const FColdSteelTooltipSetPiece&) const = default;
};
struct FColdSteelTooltipSetInfo
{
    /** 套装显示名，如「锁子甲套装」。 */
    FString Name;
    /** 已装备件数 / 该套总件数。 */
    int32 Equipped = 0, Total = 0;
    bool bComplete = false;
    /** 属于该套装的全部组件（按部位顺序排好），标记当前是否已装备。 */
    TArray<FColdSteelTooltipSetPiece> Pieces;
    /** 凑齐后生效的属性，已按语义判好正负；显示占用同一套增益/减益色。 */
    TArray<FColdSteelTooltipRow> Bonuses;
    bool operator==(const FColdSteelTooltipSetInfo&) const = default;
};
/**
 * 缩略浮窗「已装改造」单条已安装改造件摘要（方案 B 双列槽卡用）。
 */
struct FColdSteelTooltipModItem
{
    FString SlotLabel, PartName;
    uint8 Tier=0; // 0=Common(冷钢银), 1=Special(鎏金), 2=Legendary(绯红)
    bool operator==(const FColdSteelTooltipModItem&) const = default;
};
/**
 * 缩略浮窗底部的高亮摘要条（附魔蓝 / 改造绿 / 特性金 / 专注警示红）。
 */
struct FColdSteelTooltipHighlight
{
    FString Title, Badge, Body;
    uint8 Style=0; // 0=Enchant(blue), 1=Mod(green), 2=Trait(gold), 3=Warn(red)
    FString SecondaryBody;
    bool operator==(const FColdSteelTooltipHighlight&) const = default;
};
/**
 * 附魔详情展开面板的单条词缀完整规则（数据源：enhancement.json）。
 */
struct FColdSteelTooltipEnchantDetail
{
    FString Name, SlotLabel, RestrictionLabel, Description;
    bool operator==(const FColdSteelTooltipEnchantDetail&) const = default;
};
struct FColdSteelTooltipContent
{
    FString Name,Type,Rarity,Description,Icon,Enhancement;
    FString Location,ValueScope,ComparisonTitle;
    FString BenchmarkLabel,BenchmarkRefLabel;
    FString EnchantAffixName,StaffSpecialtyLabel;
    int32 Level=0;
    int32 EnhancementLevel=0;
    int32 ModInstalledCount=0,ModTotalSlots=0;
    bool bHasEnchantment=false;
    bool bCrownInstalled=false,bCrownActive=false;
    bool bEquipment=false;
    bool bDualWingEquipment=false;
    ColdSteelDetail::EKind DetailKind=ColdSteelDetail::EKind::Other;
    double FoodLifetimeDays=0;
    float FoodProgress=0;
    bool bTorchFuel=false;
    bool HasLifetimeBar() const { return bTorchFuel || FoodLifetimeDays>0.; }
    bool bWideIcon=false;
    TArray<FString> HeaderTags;
    TArray<FColdSteelTooltipModItem> InstalledMods;
    TArray<FColdSteelTooltipHighlight> HoverHighlights;
    TArray<FColdSteelTooltipRow> Summary,SummaryPreview,Comparison;
    TArray<FColdSteelTooltipCard> Cards; // enchant, craft, main
    /** 武器特殊性质；为空时工具提示不渲染该段。 */
    TArray<FColdSteelTooltipTrait> Traits;
    /** 装备所属套装；不是套装件时用 bHasSet=false，浮窗不渲染该段。 */
    FColdSteelTooltipSetInfo Set;
    bool bHasSet=false;
    /** 固定详情附魔卡点击「附魔详情」后展开的完整规则列表。 */
    TArray<FColdSteelTooltipEnchantDetail> EnchantDetails;
    bool operator==(const FColdSteelTooltipContent&) const = default;
};
FPSGAME_API FColdSteelTooltipContent BuildColdSteelItemTooltip(const FColdSteelItem& Item,UColdSteelStatusModel* Model,UGunsmithSystem* Gunsmith,const FString& Location = FString());
/** Updates food progress and existing freshness rows; no widget rebuild, catalog parse or icon load. */
void RefreshColdSteelFoodTooltip(const FColdSteelItem& Item,UColdSteelStatusModel* Model,FColdSteelTooltipContent& Content);
void CompleteColdSteelTooltipSummary(const FColdSteelItem& Item,UColdSteelStatusModel* Model,UGunsmithSystem* Gunsmith,FColdSteelTooltipContent& Content);
/**
 * 单独问一句「这件装备的套装信息能否渲染」。主卡构建早于摘要完成，
 * 需要它来避免「套装效果」段与摘要套装块重复；无法统计时返回 false。
 */
FPSGAME_API bool ResolveColdSteelTooltipSet(const FColdSteelItem& Item,UColdSteelStatusModel* Model,FColdSteelTooltipSetInfo& Out);
void AppendColdSteelTooltipAttackFormula(const FColdSteelItem& Item,UColdSteelStatusModel* Model,double WeaponBase,FColdSteelTooltipCard& Card);

void AppendColdSteelTooltipMagicFormula(const FColdSteelItem& Item,UColdSteelStatusModel* Model,FColdSteelTooltipCard& Card);
