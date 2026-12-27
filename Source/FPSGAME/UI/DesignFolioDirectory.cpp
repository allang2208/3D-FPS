#include "DesignFolioDirectory.h"
#include "../Building/CookingManualView.h"
#include "Dom/JsonObject.h"

namespace DesignFolio
{
const FChapter& ChapterAt(int32 Index)
{
    static const FChapter Volumes[] = {
        {TEXT("卷一"), TEXT("近战武器"), ESection::TwoHanded, 3, FColor(128, 48, 33)},
        {TEXT("卷二"), TEXT("远程武器"), ESection::Rifle, 6, FColor(34, 78, 88)},
        {TEXT("卷三"), TEXT("魔法武器"), ESection::Staff, 1, FColor(80, 55, 103)},
        {TEXT("卷四"), TEXT("防具"), ESection::Tactical, 5, FColor(49, 82, 58)},
        {TEXT("卷五"), TEXT("背包"), ESection::Backpacks, 1, FColor(130, 75, 36)},
        {TEXT("附录"), TEXT("其他收录"), ESection::Appendix, 1, FColor(111, 70, 33)}
    };
    return Volumes[Index];
}

const TCHAR* SectionName(int32 Section)
{
    static const TCHAR* const Names[] = {
        TEXT("双手武器"), TEXT("单手武器"), TEXT("盾"),
        TEXT("自动步枪"), TEXT("狙击枪"), TEXT("手枪"), TEXT("散弹枪"), TEXT("机枪"), TEXT("弓"),
        TEXT("法杖"),
        TEXT("战术"), TEXT("魔法"), TEXT("重甲"), TEXT("射手"), TEXT("工作"),
        TEXT("背包"), TEXT("其他收录")
    };
    static_assert(UE_ARRAY_COUNT(Names) == SectionCount);
    return Names[Section];
}

ESection Classify(const FString& Product, const FJsonObject& Item)
{
    FString Category, Kind, Tag;
    Item.TryGetStringField(TEXT("category"), Category);
    Item.TryGetStringField(TEXT("weaponType"), Kind);
    Item.TryGetStringField(TEXT("weaponTypeTag"), Tag);
    if (Category == TEXT("weapon_shield") || Kind == TEXT("shield")) return ESection::Shield;
    if (Category == TEXT("weapon_bow") || Kind == TEXT("bow") || Product.StartsWith(TEXT("bow_"))) return ESection::Bow;
    if (Kind == TEXT("staff") || Tag.Contains(TEXT("法杖")) || Product.EndsWith(TEXT("_staff"))) return ESection::Staff;
    if (Category == TEXT("weapon_melee"))
    {
        bool TwoHanded = Tag.StartsWith(TEXT("双手"));
        Item.TryGetBoolField(TEXT("isTwoHanded"), TwoHanded);
        return TwoHanded ? ESection::TwoHanded : ESection::OneHanded;
    }
    if (Kind == TEXT("sniper") || Tag.Contains(TEXT("狙击"))) return ESection::Sniper;
    if (Kind == TEXT("rifle") || Tag.Contains(TEXT("步枪"))) return ESection::Rifle;
    if (Kind == TEXT("pistol") || Tag.Contains(TEXT("手枪"))) return ESection::Pistol;
    if (Kind == TEXT("shotgun") || Tag == TEXT("霰弹枪") || Tag == TEXT("散弹枪")) return ESection::Shotgun;
    if (Kind.Equals(TEXT("machineGun"), ESearchCase::IgnoreCase) || Tag.EndsWith(TEXT("机枪"))) return ESection::MachineGun;

    if (Category != TEXT("equipment") && Category != TEXT("armor")) return ESection::Appendix;
    FString Set, Slot;
    Item.TryGetStringField(TEXT("armorSet"), Set);
    Item.TryGetStringField(TEXT("equipSlot"), Slot);
    if (Slot == TEXT("backpack")) return ESection::Backpacks;
    // Set membership takes precedence over individual pieces' appearance.
    if (Set == TEXT("workwear")) return ESection::Work;
    if (Set == TEXT("priestess_guard") || Set == TEXT("arcane_templar") || Set == TEXT("knight_plate") || Set == TEXT("steel_chainmail")
        || Product == TEXT("ue_melee_combat_belt")) return ESection::Heavy;
    if (Set == TEXT("archmage") || Set == TEXT("observatory_scholar") ||
        Product.StartsWith(TEXT("ue_blue_mage_")) || Product == TEXT("ue_arcane_conduit_belt")) return ESection::Magic;
    if (Set.EndsWith(TEXT("tactical")) || Product.StartsWith(TEXT("ue_st6_")) ||
        Product == TEXT("ue_hardknuckle_gloves") || Product == TEXT("ue_tactical_magazine_belt")) return ESection::Tactical;
    if (Set == TEXT("bandit_marksman") || Product.StartsWith(TEXT("ue_field_")) ||
        Product.StartsWith(TEXT("ue_leather_")) || Product == TEXT("ue_ranger_feather_hat")) return ESection::Marksman;
    if (Product == TEXT("ue_jeans") || Product == TEXT("ue_smoke_grey_capri") ||
        Product == TEXT("ue_casual_sneakers") || Product == TEXT("ue_charcoal_sports_cap")) return ESection::Work;
    return ESection::Appendix;
}

static FBox2f Rect(float X, float Y, float W, float H)
{
    return FBox2f(FVector2f(X, Y), FVector2f(X + W, Y + H));
}

FBox2f ChapterBox(int32 Chapter) { return Rect(Right - 8, 328 + 160 * Chapter, Content + 16, 151); }
FBox2f SubjectBox(int32 Chapter, int32 Row)
{
    const int32 First = int32(ChapterAt(Chapter).First);
    float X = Right + 125;
    for (int32 I = 0; I < Row; ++I)
        X += FCString::Strlen(SectionName(First+I)) * 26.f + 25.f;
    return Rect(X, ChapterBox(Chapter).Min.Y + 70, FCString::Strlen(SectionName(First+Row)) * 26.f + 18.f, 63);
}
FBox2f SectionBox(int32 Row, int32 Count)
{
    return Rect(Left + 32, 635 + (6 - Count) * 34 + Row * 95, Content - 64, 84);
}
FBox2f DocumentBox(int32 Row) { return Rect(Right - 8, FirstRow + 3 + Row * RowHeight, Content + 16, RowHeight - 9); }
FBox2f SheetBox(bool bNext) { return Rect(Right + (bNext ? 498 : 0), 1206, 174, 68); }
FBox2f VolumeBox(bool bNext) { return Rect(Left + (bNext ? 491 : 21), 1224, 160, 63); }
FBox2f ReturnBox(bool bDetail) { return bDetail ? Rect(Left + 346, 1312, 190, 54) : Rect(Left + 218, 1224, 236, 63); }
FBox2f OutfitRow(int32 Row) {return Rect(Right-3,408+Row*141,Content+6,136);}
FBox2f PieceTab(int32 Row) {return Rect(Left+Row*135,942,130,66);}

int32 FDirectory::CountIn(int32 Chapter) const
{
    const FChapter& Volume = ChapterAt(Chapter);
    int32 Sum = 0;
    for (int32 I = 0; I < Volume.Count; ++I)
        Sum += Sections[int32(Volume.First) + I].Documents.Num();
    return Sum;
}

void FDirectory::Bind(FPrintedManual& Book, int32 RecordCount)
{
    // Place the contents, then each subject's index inserts and its collected documents.
    // Empty subjects keep an accessible divider but never reserve numbered design pages.
    Pages.Add({INDEX_NONE, INDEX_NONE, 0, INDEX_NONE, 1});
    DocumentPages.Init(INDEX_NONE, RecordCount);
    int32 Folio = 3;
    for (int32 C = 0; C < ChapterCount(); ++C)
    {
        const FChapter& Volume = ChapterAt(C);
        for (int32 I = 0; I < Volume.Count; ++I)
        {
            const int32 S = int32(Volume.First) + I;
            FDivider& Group = Sections[S];
            Group.FirstPage = Pages.Num();
            for (int32 Sheet = 0; Sheet < Group.Sheets(); ++Sheet)
                Pages.Add({C, S, Sheet});
            for (int32 J = 0; J < Group.Documents.Num(); ++J)
            {
                const int32 Record = Group.Documents[J];
                DocumentPages[Record] = Pages.Add({C, S, J / Rows, Record, Folio});
                Folio += 2;
                if(const auto* Pieces=Subpages.Find(Record))
                    for(const int32 Piece:*Pieces)
                    {
                        DocumentPages[Piece]=Pages.Add({C,S,J/Rows,Piece,Folio,Record});
                        Folio+=2;
                    }
            }
        }
    }
    Book.TotalFolios = Folio - 1;
    Book.Spreads.SetNum(Pages.Num());
    for (int32 P = 0; P < Pages.Num(); ++P)
    {
        const FPage& Page = Pages[P];
        FPrintedSpread& Spread = Book.Spreads[P];
        Spread.FirstFolio = Page.FirstFolio;
        if (P == 0)
        {
            for (int32 C = 0; C < ChapterCount(); ++C)
            {
                const FChapter& Volume = ChapterAt(C);
                // Specific links win over the enclosing chapter card.
                if (C < MainChapters)
                    for (int32 I = 0; I < Volume.Count; ++I)
                        Spread.Links.Add({SubjectBox(C,I), Sections[int32(Volume.First)+I].FirstPage});
                Spread.Links.Add({ChapterBox(C), Sections[int32(Volume.First)].FirstPage});
            }
            continue;
        }
        const FDivider& Group = Sections[Page.Section];
        if (Page.Record != INDEX_NONE)
        {
            const bool Child=Page.Parent!=INDEX_NONE;
            Spread.Links.Add({ReturnBox(true),Child?DocumentPages[Page.Parent]:Group.FirstPage+Page.Sheet});
            if(const auto* Pieces=Subpages.Find(Child?Page.Parent:Page.Record))
                for(int32 I=0;I<Pieces->Num();++I)
                {
                    const int32 Target=(*Pieces)[I];
                    if(Target!=Page.Record)Spread.Links.Add({Child?PieceTab(I):OutfitRow(I),DocumentPages[Target]});
                }
            continue;
        }
        const FChapter& Volume = ChapterAt(Page.Chapter);
        Spread.Links.Add({ReturnBox(false), 0});
        if (Page.Chapter > 0)
            Spread.Links.Add({VolumeBox(false), Sections[int32(ChapterAt(Page.Chapter-1).First)].FirstPage});
        if (Page.Chapter+1 < ChapterCount())
            Spread.Links.Add({VolumeBox(true), Sections[int32(ChapterAt(Page.Chapter+1).First)].FirstPage});
        for (int32 I = 0; I < Volume.Count; ++I)
            Spread.Links.Add({SectionBox(I, Volume.Count), Sections[int32(Volume.First) + I].FirstPage});
        for (int32 Row = 0; Row < Rows; ++Row)
        {
            const int32 J = Page.Sheet * Rows + Row;
            if (!Group.Documents.IsValidIndex(J)) break;
            Spread.Links.Add({DocumentBox(Row), DocumentPages[Group.Documents[J]]});
        }
        if (Page.Sheet > 0) Spread.Links.Add({SheetBox(false), P - 1});
        if (Page.Sheet + 1 < Group.Sheets()) Spread.Links.Add({SheetBox(true), P + 1});
    }
}
}
