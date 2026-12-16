#pragma once

#include "CoreMinimal.h"
#include "CookingManualLayout.h"

struct FPrintedManual;
class FJsonObject;

namespace DesignFolio
{
    enum class ESection : uint8
    {
        TwoHanded, OneHanded, Shield,
        Rifle, Sniper, Pistol, Shotgun, MachineGun, Bow,
        Staff,
        Tactical, Magic, Heavy, Marksman, Work,
        Backpacks, Appendix, Count
    };

    struct FChapter
    {
        const TCHAR* Number;
        const TCHAR* Name;
        ESection First;
        int32 Count;
        FColor Color;
    };

    struct FDivider
    {
        int32 FirstPage = INDEX_NONE;
        TArray<int32> Documents;
        int32 Sheets() const { return FMath::Max(1, FMath::DivideAndRoundUp(Documents.Num(), CookingManualLayout::ContentsRows)); }
    };

    // A document has a stable record index. Its physical page changes as dividers fill up.
    struct FPage
    {
        int32 Chapter = INDEX_NONE;
        int32 Section = INDEX_NONE;
        int32 Sheet = 0;
        int32 Record = INDEX_NONE;
        int32 FirstFolio = 0;
        int32 Parent = INDEX_NONE;
    };

    constexpr float Left = 176.f, Right = 1200.f, Content = 672.f;
    constexpr float FirstRow = CookingManualLayout::TopPad + CookingManualLayout::ContentsHeading;
    constexpr float RowHeight = CookingManualLayout::ContentsRow;
    constexpr int32 Rows = CookingManualLayout::ContentsRows;
    constexpr int32 Appendix = int32(ESection::Appendix);
    constexpr int32 SectionCount = int32(ESection::Count);
    constexpr int32 MainChapters = 5;

    const FChapter& ChapterAt(int32 Index);
    const TCHAR* SectionName(int32 Section);
    ESection Classify(const FString& Product, const FJsonObject& Item);
    FBox2f ChapterBox(int32 Chapter);
    FBox2f SubjectBox(int32 Chapter, int32 Row);
    FBox2f SectionBox(int32 Row, int32 Count);
    FBox2f DocumentBox(int32 Row);
    FBox2f SheetBox(bool bNext);
    FBox2f VolumeBox(bool bNext);
    FBox2f ReturnBox(bool bDetail);
    FBox2f OutfitRow(int32 Row);
    FBox2f PieceTab(int32 Row);

    struct FDirectory
    {
        FDivider Sections[SectionCount];
        TArray<FPage> Pages;
        TArray<int32> DocumentPages;
        // Only the overview is listed in a divider. Its pieces follow it in page order.
        TMap<int32,TArray<int32>> Subpages;
        int32 ChapterCount() const { return MainChapters + (Sections[Appendix].Documents.IsEmpty() ? 0 : 1); }
        int32 CountIn(int32 Chapter) const;
        void Bind(FPrintedManual& Book, int32 RecordCount);
    };
}
