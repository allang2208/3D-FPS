#pragma once

#include "CoreMinimal.h"
#include "Styling/SlateBrush.h"

struct FSlateFontInfo;
class FSlateFontMeasure;
struct FButtonStyle;

namespace ColdSteelUI
{
    // Authoritative palette: Docs/UI/ui-cold-steel-design-system.md (2026-09-12).
    inline FLinearColor Gray(uint8 Value,uint8 Alpha=255){return FLinearColor::FromSRGBColor(FColor(Value,Value,Value,Alpha));}
    inline const FLinearColor GlassTint = Gray(26,248);
    // Translucent frosted glass tokens for constant main-HUD cards (2026-11-29 P0 unification, matches right nav cards).
    inline const FLinearColor HUDGlassTint = FLinearColor::FromSRGBColor(FColor(20,22,27,198));
    inline const FLinearColor HUDGlassBorder = FLinearColor::FromSRGBColor(FColor(222,222,222,50));
    inline const FLinearColor HUDChipFill = FLinearColor::FromSRGBColor(FColor(14,16,20,196));
    inline const FLinearColor HUDGoldRim = FLinearColor::FromSRGBColor(FColor(199,170,112,115));
    inline const FLinearColor GlassFallback = Gray(29);
    inline const FLinearColor HeaderTint = Gray(100,22);
    inline const FLinearColor Content = Gray(18,235);
    inline const FLinearColor TextPrimary = Gray(232);
    inline const FLinearColor TextSecondary = Gray(183);
    inline const FLinearColor TextTertiary = Gray(145);
    inline const FLinearColor Accent = Gray(214);
    inline const FLinearColor Border = Gray(222,46);
    // HUD decoration and focus only; gameplay rarity/resource colours keep their meaning.
    inline const FLinearColor HUDGold = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("C7AA70FF")));
    inline const FLinearColor HUDGoldLight = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("E8D39AFF")));
    inline const FLinearColor HUDGoldDim = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("756447FF")));
    // Top progress notice (2026-11-15, game-dev level-up-text): plate-less gold title, green detail.
    inline const FLinearColor NoticeGold = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("E3C574FF")));
    inline const FLinearColor NoticeDetail = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("A8CBB1FF")));
    // Legendary modification identity; installation remains a separate green status.
    inline const FLinearColor LegendaryCard = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("4A2029E8")));
    inline const FLinearColor LegendaryCardHover = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("6A2938EE")));
    inline const FLinearColor LegendaryCardPressed = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("351820F0")));
    inline const FLinearColor LegendaryBorder = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("D45667FF")));
    inline const FLinearColor LegendaryText = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("FFBBC5FF")));
    // Special attachment identity; selected-state feedback remains Success green.
    inline const FLinearColor ExclusiveCard = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("393226E8")));
    inline const FLinearColor ExclusiveCardHover = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("514532EE")));
    inline const FLinearColor ExclusiveCardPressed = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("29241DF0")));
    inline const FLinearColor ExclusiveBorder = HUDGold;
    inline const FLinearColor ExclusiveText = HUDGoldLight;
    inline constexpr float HUDCornerWidth=286.f,HUDCornerHeight=72.f,HUDGap=12.f;
    inline const FLinearColor Warning = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("F0BE71FF")));
    // Damage-number tiers (2026-10-17): semantic combat feedback only; normal numbers use HUDGoldLight.
    inline const FLinearColor DamageMagic = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("57B5FFFF")));
    inline const FLinearColor DamageHeavy = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("FF9A46FF")));
    inline const FLinearColor DamageCritical = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("FF4D3DFF")));
    // Bow skill readiness: user-requested red, independent of damage-number tiers.
    inline const FLinearColor BowPiercingReady = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("E84B4BFF")));
    // 生命/魔法语义色（2026-09-28 统一）：HUD 资源条与人物状态页同源，
    // 原 ResourceMeter 与 CharacterSheet 的五处字面量（763B43/BD626D/36566E/7194AC/55799D）收敛于此。
    inline const FLinearColor Health = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("BD626DFF")));
    inline const FLinearColor HealthDeep = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("763B43FF")));
    inline const FLinearColor Mana = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("7194ACFF")));
    inline const FLinearColor ManaDeep = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("36566EFF")));
    inline const FLinearColor Stamina = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("A1A44FFF")));
    inline const FLinearColor MountStamina = FLinearColor::FromSRGBColor(FColor(99, 173, 233));
    inline const FLinearColor MountStaminaDeep = FLinearColor::FromSRGBColor(FColor(46, 99, 152));
    inline const FLinearColor StaminaDeep = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("666B35FF")));
    // Survival identities stay on the data tracks; the glass and borders remain neutral.
    inline const FLinearColor Hunger = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("BEA06EFF")));
    inline const FLinearColor HungerDeep = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("75613FFF")));
    inline const FLinearColor Hydration = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("8AAFA8FF")));
    inline const FLinearColor HydrationDeep = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("466660FF")));
    inline const FLinearColor Sanity = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("AD9BBEFF")));
    inline const FLinearColor SanityDeep = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("655773FF")));
    inline const FLinearColor Danger = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("FF8193FF")));
    inline const FLinearColor Success = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("68D5ADFF")));
    inline FLinearColor ActionProgressColor(float Progress)
    {
        static const FLinearColor Colors[]={Danger,FLinearColor::FromSRGBColor(FColor(240,211,113)),
            FLinearColor::FromSRGBColor(FColor(112,180,255)),Success};
        const float Position=FMath::Clamp(Progress,0.f,1.f)*3.f;
        const int32 Segment=FMath::Min(FMath::FloorToInt(Position),2);
        return FMath::Lerp(Colors[Segment],Colors[Segment+1],Position-Segment);
    }
    // 韧性语义色（2026-09-29）：受击目标面板的韧性栏专用（破韧控制资源，紫罗兰系，
    // 与生命红/魔法蓝/体力橄榄/Gold 装饰互斥）；登记于设计系统 §2。
    inline const FLinearColor Toughness = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("9A8BC7FF")));
    inline const FLinearColor ToughnessDeep = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("5F5484FF")));
    inline const FLinearColor ButtonNormal = Gray(43,190);
    inline const FLinearColor ButtonHover = Gray(65,230);
    inline const FLinearColor ButtonPressed = Gray(24,240);
    inline const FLinearColor ButtonDisabled = Gray(22,120);
    inline const FLinearColor AttributeRow = Gray(200,9);
    inline const FLinearColor StatusCard = Gray(37,232);
    inline const FLinearColor Tooltip = Gray(25,252);
    // Shared tooltip-card tokens (equipment tooltip and the building panel use the same card).
    inline const FLinearColor TooltipGlass = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("0B1116FA")));
    inline const FLinearColor TooltipOutline = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("7187928A")));
    inline const FLinearColor TooltipRule = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("B8D6DF3D")));
    inline const FLinearColor TooltipCloseNormal = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("C83232CC")));
    inline const FLinearColor TooltipCloseHover = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("DC4646FF")));
    inline constexpr float GlassBlurStrength=9.f,PanelRadius=10.f,CardRadius=8.f,ButtonRadius=6.f;
    inline constexpr int32 GlassBlurRadius=21;
    inline constexpr float ActionHeight=36.f,ActionGap=4.f;
    inline constexpr float NavigationSize=88.f,NavigationGap=25.f,NavigationRight=32.f;
    inline constexpr float NavigationHoverScale=1.25f,NavigationHoverDuration=.2f;
    inline constexpr float NavigationOverflow=NavigationSize*(NavigationHoverScale-1.f)*.5f;
// The drawer hugs the right screen edge; the navigation strip steps aside while it is out, so it
// reserves no width. Keep this at zero when changing NavigationRight/Size/Overflow.
inline constexpr float NavigationDrawerInset=0.f;
    inline const FLinearColor NavigationSelected = HUDGold;
    inline const FLinearColor NavigationKey = HUDGoldLight;
    inline constexpr float InventoryItemRadius=5.f,ProcessingCornerUnderlap=.5f;
    // Item inspection cards: source white tooltip, explicitly requested 2026-09-09.
    inline const FLinearColor ItemTooltipSurface = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("EEF0F2FF")));
    inline const FLinearColor ItemTooltipHeader = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("E2E6E9FF")));
    inline const FLinearColor ItemTooltipText = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("252A2EFF")));
    inline const FLinearColor ItemTooltipSecondary = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("697278FF")));
    inline const FLinearColor ItemTooltipBorder = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("00000033")));
    inline const FLinearColor ItemTooltipPositive = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("247124FF")));
    inline const FLinearColor ItemTooltipNegative = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("B82020FF")));
    // 浮窗暗金融合（2026-09-28）：金只上身份层——区块/卡片标题、元信息行、分隔线；
    // 正文与数值保持中性灰阶，正负语义色不变。浅底文字金取 HUDGoldDim（对卡面 5.0:1、
    // 对头带 4.6:1；HUDGold 原值在浅底仅 1.95:1，只作分隔线基底降透明使用，不作文字）。
    // 2026-10-19 装备缩略摘要例外：增益分区/属性名/数值用 ItemTooltipGold，减益用
    // ItemTooltipText（卡片墨黑）；详细卡片与对比仍用 Positive/Negative。见设计系统 2.23。
    // 旧 ItemTooltipRule（CDD2D5 灰线）由 GoldRule 取代后退役。
    inline const FLinearColor ItemTooltipGold = HUDGoldDim;
    inline const FLinearColor ItemTooltipGoldRule = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("C7AA7059")));
    inline const FLinearColor ItemTooltipDisclosure = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("176C86FF")));
    inline const FLinearColor ItemTooltipDisclosureFlash = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("57BCD5FF")));
    inline const FLinearColor ItemTooltipDisclosureOutline = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("123D4BFF")));
    // 工具提示「特殊性质」段：按性质类别上色，而不是按正负。
    // 与上面的正/负/中性三色分开，避免影响现有参数行配色。
    inline const FLinearColor ItemTraitSpecial  = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("176C86FF"))); // 特殊攻击模式
    inline const FLinearColor ItemTraitMagic    = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("6B4FA8FF"))); // 魔法伤害与冷却
    inline const FLinearColor ItemTraitMechanic = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("0F7B6CFF"))); // 供弹、后坐、开镜
    inline const FLinearColor ItemTraitDrawback = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("B82020FF"))); // 代价
    inline const FLinearColor ItemTraitNeutral  = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("697278FF"))); // 其余

    FPSGAME_API FSlateBrush RoundedBrush(const FLinearColor& Fill, float Radius, const FLinearColor& Outline = Border, float OutlineWidth = 1.0f);
    /** 逐角半径版（X=左上 Y=右上 Z=右下 W=左下）：贴缝凸舌只圆外侧两角，圆接缝侧会咬出背景缺口。 */
    FPSGAME_API FSlateBrush RoundedBrushCorners(const FLinearColor& Fill, const FVector4& CornerRadii, const FLinearColor& Outline = FLinearColor::Transparent, float OutlineWidth = 0.f);
    FPSGAME_API FButtonStyle ButtonStyle(float Scale=1.f);
    // These legacy entry points take Slate points. Screen px -> points: px * .75 / PixelScale.
    enum class ETextWeight : uint8 { Regular, SemiBold, Bold };
    FPSGAME_API FSlateFontInfo TextFont(float Size, ETextWeight Weight);
    FPSGAME_API FSlateFontInfo TextFont(float Size, bool bEmphasized = false);
    FPSGAME_API FSlateFontInfo NumberFont(float Size, bool bBold = false);
    FPSGAME_API FSlateFontInfo IconFont(float Size);
    /** Both the font size and the available width are in the caller's Slate space. */
    FPSGAME_API FString Ellipsize(const FString& Text, const FSlateFontInfo& Font, float Width, const FSlateFontMeasure& Measure);
    FPSGAME_API float PixelScale(const UObject* Context);
    /** 滑移动画统一缓动（2026-09-24 用户"高帧率平滑过渡"）：进度变量仍由 FInterpConstantTo
     *  驱动（固定时长、帧率无关），渲染位移/透明度按 smoothstep T²(3−2T) 走——起步收尾皆静止、
     *  中段最快；抽屉、冶炼面板、升级弹层三层共用同一条曲线，骑乘收回仍保持同一取值＝刚体。 */
    inline float EaseSmooth(float T)
    {   const float X=FMath::Clamp(T,0.f,1.f);return X*X*(3.f-2.f*X);   }
    // Source cold-steel rarity/processing tokens; keep item semantics shared by UI surfaces.
    FPSGAME_API FLinearColor RarityColor(const FString& Rarity);
    FPSGAME_API FString RarityLabel(const FString& Rarity);
    inline const FLinearColor Enhanced = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("E9BF63FF")));
    inline const FLinearColor Crafted = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("54D9DCFF")));
    inline const FLinearColor Enchanted = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("6FA7DEFF")));
    // Six RPG attribute semantic colors for Random Event checks (2026-12-11, min pairwise CIELAB dE = 51.1, WCAG >= 5.95:1 on glass).
    inline const FLinearColor AttrStrength     = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("FF6262FF"))); // 力量 · 炽绯红
    inline const FLinearColor AttrAgility      = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("56E068FF"))); // 敏捷 · 翠林绿
    inline const FLinearColor AttrIntelligence = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("58A2FFFF"))); // 智力 · 钴星蓝
    inline const FLinearColor AttrConstitution = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("F7CE46FF"))); // 体质 · 琥珀黄
    inline const FLinearColor AttrSpirit       = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("38E8F0FF"))); // 精神 · 苍灵青
    inline const FLinearColor AttrLuck         = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("D87CFFFF"))); // 幸运 · 紫晶紫
}
