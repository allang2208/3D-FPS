#include "CookingManualLayout.h"
#include "Fonts/CompositeFont.h"
#include "Misc/Paths.h"

namespace
{
const FName WenKaiRegular(TEXT("Regular"));
const FName WenKaiMedium(TEXT("Medium"));

TSharedRef<FCompositeFont> MakeCookingHandFont()
{
    auto Font = MakeShared<FCompositeFont>();
    const FString CookDir = FPaths::ProjectContentDir() / TEXT("UI/CookingManual/Fonts");
    const FString FallbackDir = FPaths::ProjectContentDir() / TEXT("UI/GunsmithWorkbench/Fonts");

    auto& Faces = Font->DefaultTypeface.Fonts;
    Faces.Emplace(WenKaiRegular, CookDir / TEXT("LXGWWenKai-Regular.ttf"), EFontHinting::AutoLight, EFontLoadingPolicy::LazyLoad);
    Faces.Emplace(WenKaiMedium,  CookDir / TEXT("LXGWWenKai-Medium.ttf"),  EFontHinting::AutoLight, EFontLoadingPolicy::LazyLoad);

    // Seamless fallback to NotoSansSC for any rare CJK/glyphs outside LXGW WenKai
    Font->FallbackTypeface.Typeface.Fonts.Emplace(WenKaiRegular, FallbackDir / TEXT("NotoSansSC-Regular.otf"), EFontHinting::AutoLight, EFontLoadingPolicy::LazyLoad);

    // Explicit symbol sub-typefaces (checkmarks, pointers, stars, temperature degree signs, etc.)
    auto& Sym1 = Font->SubTypefaces.AddDefaulted_GetRef();
    Sym1.CharacterRanges.Emplace(0x230A);
    Sym1.CharacterRanges.Emplace(0x230B);
    Sym1.CharacterRanges.Emplace(0x26E8);
    Sym1.Typeface.Fonts.Emplace(WenKaiRegular, FallbackDir / TEXT("NotoSansSymbols-VF.ttf"), EFontHinting::AutoLight, EFontLoadingPolicy::LazyLoad);

    auto& Sym2 = Font->SubTypefaces.AddDefaulted_GetRef();
    Sym2.CharacterRanges.Emplace(0x25B8); // ▸
    Sym2.CharacterRanges.Emplace(0x25BE); // ▾
    Sym2.CharacterRanges.Emplace(0x25C6); // ◆
    Sym2.CharacterRanges.Emplace(0x2713); // ✓
    Sym2.CharacterRanges.Emplace(0x2717); // ✗
    Sym2.CharacterRanges.Emplace(0x2726); // ✦
    Sym2.CharacterRanges.Emplace(0x27A4); // ➤
    Sym2.Typeface.Fonts.Emplace(WenKaiRegular, FallbackDir / TEXT("NotoSansSymbols2-Regular.ttf"), EFontHinting::AutoLight, EFontLoadingPolicy::LazyLoad);

    return Font;
}

const TSharedRef<FCompositeFont>& CookingHandFont()
{
    static const auto Font = MakeCookingHandFont();
    return Font;
}
} // namespace

namespace CookingManualLayout
{
FSlateFontInfo Font(float Pixels, bool bMedium)
{
    // Convert CSS-equivalent pixel size to Slate points (0.75) matching AlchemyManualLayout & ColdSteelUI!
    return FSlateFontInfo(CookingHandFont(), FMath::Max(6.f, Pixels * 0.75f), bMedium ? WenKaiMedium : WenKaiRegular);
}
} // namespace CookingManualLayout
