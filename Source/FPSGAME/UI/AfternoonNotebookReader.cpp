#include "AfternoonNotebookReader.h"

#include "../Building/CookingManualArtwork.h"
#include "../FPSGAMEPlayerController.h"
#include "ColdSteelHUDWidget.h"
#include "CookingManualLayout.h"
#include "Async/Async.h"
#include "Engine/Texture2D.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/FileManager.h"
#include "IImageWrapperModule.h"
#include "ImageCore.h"
#include "ImageUtils.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "Rendering/DrawElements.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Styling/CoreStyle.h"
#include "Widgets/SLeafWidget.h"

#if WITH_EDITOR
#include "DirectoryWatcherModule.h"
#include "IDirectoryWatcher.h"
#endif

namespace Afternoon
{
    constexpr int32 Rows = 7;
    constexpr float Left = CookingManualLayout::LeftOuterPad;
    constexpr float Right = CookingManualLayout::PageWidth + CookingManualLayout::RightInnerPad;
    constexpr float Width = CookingManualLayout::ContentWidth;
    constexpr float RowTop = 355.f, RowStep = 118.f;

    FString Folder()
    {
        return FPaths::ConvertRelativePathToFull(FPaths::ProjectContentDir()/TEXT("ColdSteelData/AfternoonNotebook"));
    }

    struct FEntry
    {
        FString Key, Date, Title, Sketch;
        TArray<FString> Lines, Margin;
    };

    // Each writer typesets a single spread. Reject a torn write rather than clipping
    // lines or publishing half an entry into the live reader.
    bool ReadPage(const FString& Path, FEntry& Entry)
    {
        FString Json;
        TSharedPtr<FJsonObject> Object;
        if (!FFileHelper::LoadFileToString(Json, *Path) ||
            !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json), Object) || !Object ||
            !Object->TryGetStringField(TEXT("date"), Entry.Date) || Entry.Date.Len()!=10 ||
            !Object->TryGetStringField(TEXT("title"), Entry.Title) || Entry.Title.IsEmpty() || Entry.Title.Len()>10 ||
            !Object->TryGetStringArrayField(TEXT("lines"), Entry.Lines) || Entry.Lines.IsEmpty() || Entry.Lines.Num()>14 ||
            !Object->TryGetStringArrayField(TEXT("margin"), Entry.Margin) || Entry.Margin.Num()>6)
            return false;
        auto TooLong=[](const FString& Line)
        {
            return Line.Len()>15 || Line.Contains(TEXT("\n")) || Line.Contains(TEXT("\r"));
        };
        if (Entry.Lines.ContainsByPredicate(TooLong) || Entry.Margin.ContainsByPredicate(TooLong)) return false;
        Entry.Key=FPaths::GetBaseFilename(Path);
        const FString Picture=FPaths::ChangeExtension(Path,TEXT("png"));
        if (IFileManager::Get().FileExists(*Picture)) Entry.Sketch=Picture;
        return true;
    }
}

struct FAfternoonEdition
{
    TArray<Afternoon::FEntry> Entries;
    FString Frontispiece;
    bool bLoading=false;
    bool bIncomplete=false;
    int32 IndexPages() const { return FMath::Max(1,FMath::DivideAndRoundUp(Entries.Num(),Afternoon::Rows)); }
    int32 IllustrationKey(int32 Spread) const { return FMath::Max(-1,Spread-IndexPages()); }
};

class SAfternoonSpread final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SAfternoonSpread) {}
        SLATE_ARGUMENT(TSharedPtr<FAfternoonEdition>, Edition)
        SLATE_ARGUMENT(int32, Spread)
        SLATE_ARGUMENT(UTexture2D*, Picture)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        Edition=Args._Edition;
        Spread=Args._Spread;
        Picture=Args._Picture;
        SetVisibility(EVisibility::HitTestInvisible);
    }
    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(2048,1536); }
    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle&, bool) const override
    {
        using namespace Afternoon;
        const auto Ink=FLinearColor::FromSRGBColor(FColor(19,39,62));
        const auto Sea=FLinearColor::FromSRGBColor(FColor(23,76,117));
        const auto Bronze=FLinearColor::FromSRGBColor(FColor(119,65,32));
        const auto Hairline=Bronze.CopyWithNewOpacity(.46f);
        auto Rect=[&](float X,float Y,float W,float H)
        {
            return G.ToPaintGeometry(FVector2f(W,H),FSlateLayoutTransform(FVector2f(X,Y)));
        };
        auto Write=[&](float X,float Y,float Size,const FString& Text,FLinearColor Tint,bool Bold=false)
        {
            if (!Text.IsEmpty()) FSlateDrawElement::MakeText(Out,Layer+4,Rect(X,Y,Width,Size*1.5f),Text,
                CookingManualLayout::Font(Size,Bold),ESlateDrawEffect::None,Tint);
        };
        auto Fill=[&](float X,float Y,float W,float H,FLinearColor Tint)
        {
            FSlateDrawElement::MakeBox(Out,Layer+1,Rect(X,Y,W,H),FCoreStyle::Get().GetBrush("WhiteBrush"),
                ESlateDrawEffect::None,Tint);
        };
        auto Print=[&](UTexture2D* Tex,float X,float Y,float W,float H,int32 Z)
        {
            if (!Tex) return;
            FSlateBrush Brush;
            Brush.DrawAs=ESlateBrushDrawType::Image;
            Brush.SetResourceObject(Tex);
            FSlateDrawElement::MakeBox(Out,Layer+Z,Rect(X,Y,W,H),&Brush,ESlateDrawEffect::None);
        };
        auto Boat=[&](float X,float Y,float Scale)
        {
            auto Stroke=[&](TArray<FVector2D> Points,FLinearColor C)
            {
                for (auto& P:Points) P=FVector2D(X,Y)+P*Scale;
                FSlateDrawElement::MakeLines(Out,Layer+3,G.ToPaintGeometry(),Points,ESlateDrawEffect::None,
                    C,true,FMath::Max(2.f,2.7f*Scale));
            };
            Stroke({{-79,-16},{-40,24},{42,24},{79,-16},{0,9},{-79,-16}},Sea);
            Stroke({{-31,-6},{-6,-44},{30,-1}},Sea);
            Stroke({{-6,-44},{0,9},{0,24}},Sea);
            Stroke({{-114,30},{-74,26},{-17,33},{61,29},{115,34}},Hairline);
            Stroke({{-67,42},{-29,44},{24,40},{58,43}},Hairline);
        };
        Print(Cast<UTexture2D>(CookingManualArtwork::Paper().ResolveObject()),0,0,2048,1536,0);
        const int32 Toc=Edition->IndexPages();
        const int32 Index=Spread-Toc;
        auto Plate=[&](float X,float CenterY,float MaxH)
        {
            UTexture2D* Tex=Picture.Get();
            if (!Tex || Tex->GetSizeX()<1 || Tex->GetSizeY()<1) { Boat(X+Width/2,CenterY,2.f); return; }
            const float Scale=FMath::Min((Width-26.f)/Tex->GetSizeX(),MaxH/Tex->GetSizeY());
            const float W=Tex->GetSizeX()*Scale,H=Tex->GetSizeY()*Scale;
            const float Start=X+(Width-W)*.5f,Top=CenterY-H*.5f;
            if (Index<0) Fill(Start-7,Top-7,W+14,H+14,Bronze);
            Print(Tex,Start,Top,W,H,2);
        };
        if (Index<0)
        {
            Write(Left+92,186,76,TEXT("午后的笔记本"),Ink,true);
            Plate(Left,744,790);
            Write(Left+72,1212,42,TEXT("写给愿意把问题留下的人"),Sea);
            Write(Right,197,61,TEXT("卷首  ·  目录"),Ink,true);
            Write(Right+497,221,36,FString::Printf(TEXT("%d / %d"),Spread+1,Toc),Bronze);
            Fill(Right,304,Width,3,Hairline);
            for (int32 Row=0;Row<Rows;++Row)
            {
                const int32 N=Spread*Rows+Row;
                if (!Edition->Entries.IsValidIndex(N)) break;
                const auto& Entry=Edition->Entries[N];
                const float Y=RowTop+Row*RowStep;
                Write(Right+4,Y+2,46,Entry.Title,Sea,true);
                Write(Right+5,Y+60,31,Entry.Date,Bronze);
                Write(Right+540,Y+22,42,FString::Printf(TEXT("%03d"),2*N+1),Ink);
                Fill(Right,Y+108,Width,1.6f,Hairline);
            }
            if (Edition->Entries.IsEmpty())
                Write(Right,515,42,Edition->bLoading?TEXT("等一等，墨还没干。"):TEXT("书页暂时散落了。"),Ink);
            if (Spread+1<Toc) Write(Right,1235,39,TEXT("接着翻目录  →"),Sea);
            else if (!Edition->Entries.IsEmpty()) Write(Right,1235,39,TEXT("翻到最近一篇  →"),Sea);
        }
        else if (Edition->Entries.IsValidIndex(Index))
        {
            const auto& Entry=Edition->Entries[Index];
            Write(Left,179,36,Entry.Date,Bronze);
            Write(Left,251,60,Entry.Title,Sea,true);
            Fill(Left,342,Width,2.6f,Hairline);
            for (int32 I=0;I<Entry.Lines.Num();++I)
                Write(Left+4,381+I*61.f,42,Entry.Lines[I],Ink);
            Write(Right,181,39,TEXT("页边  /  午后"),Bronze,true);
            Boat(Right+566,207,.68f);
            Plate(Right,551,532);
            for (int32 I=0;I<Entry.Margin.Num();++I)
                Write(Right+8,861+I*62.f,42,Entry.Margin[I],Sea);
            for (int32 Side=0;Side<2;++Side)
            {
                const float X=Side?Right:Left;
                Fill(X,1266,Width,2,Hairline);
                Write(X+285,1285,35,FString::Printf(TEXT("· %d ·"),Index*2+Side+1),Bronze);
            }
        }
        return Layer+4;
    }
private:
    TSharedPtr<FAfternoonEdition> Edition;
    TWeakObjectPtr<UTexture2D> Picture;
    int32 Spread=0;
};

UAfternoonNotebookReader::UAfternoonNotebookReader(const FObjectInitializer& Init) : Super(Init) {}

bool UAfternoonNotebookReader::Open(APlayerController* PC)
{
    if (!PC || !PC->IsLocalController() || PC->GetNetMode()==NM_DedicatedServer || !FSlateApplication::IsInitialized()) return false;
    auto* Reader=CreateWidget<UAfternoonNotebookReader>(PC);
    if (!Reader) return false;
    if (auto* Controller=Cast<AFPSGAMEPlayerController>(PC))
    {
        if (auto* HUD=Controller->GetColdSteelHUD())
        {
            HUD->CancelQuickDrag();
            HUD->HideItemTooltip(true);
        }
    }
    Reader->PreviousFocus=FSlateApplication::Get().GetKeyboardFocusedWidget();
    Reader->OnReaderClosed.BindUObject(Reader,&UAfternoonNotebookReader::CloseBook);
    FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));
    auto Placeholder=MakeShared<FAfternoonEdition>();
    Placeholder->bLoading=true;
    Reader->BindEdition(Placeholder);
    Reader->AddToViewport(340);
    Reader->SetKeyboardFocus();
#if WITH_EDITOR
    if (auto* Directory=FModuleManager::LoadModuleChecked<FDirectoryWatcherModule>(TEXT("DirectoryWatcher")).Get())
    {
        Directory->RegisterDirectoryChangedCallback_Handle(Afternoon::Folder(),
            IDirectoryWatcher::FDirectoryChanged::CreateWeakLambda(Reader,[Reader](const TArray<FFileChangeData>& Changes)
            {
                for (const auto& Change:Changes)
                {
                    if (Change.Filename.EndsWith(TEXT(".json")) || Change.Filename.EndsWith(TEXT(".png")))
                    {
                        Reader->ReloadAfter=FPlatformTime::Seconds()+.30;
                        break;
                    }
                }
            }),Reader->Watch,IDirectoryWatcher::IgnoreChangesInSubtree);
    }
#endif
    Reader->ReadEntries();
    return true;
}

void UAfternoonNotebookReader::CloseBook()
{
    auto* PC=Cast<AFPSGAMEPlayerController>(GetOwningPlayer());
    auto* HUD=PC?PC->GetColdSteelHUD():nullptr;
    RemoveFromParent();
    if (HUD && HUD->IsInventoryOpen())
    {
        if (auto* FocusTarget=HUD->GetDesiredFocusTarget()) FocusTarget->SetKeyboardFocus();
        else HUD->SetKeyboardFocus();
    }
    else if (const auto Focus=PreviousFocus.Pin()) FSlateApplication::Get().SetKeyboardFocus(Focus);
}

void UAfternoonNotebookReader::NativeDestruct()
{
#if WITH_EDITOR
    if (Watch.IsValid())
    {
        auto* Module=FModuleManager::GetModulePtr<FDirectoryWatcherModule>(TEXT("DirectoryWatcher"));
        if (Module && Module->Get()) Module->Get()->UnregisterDirectoryChangedCallback_Handle(Afternoon::Folder(),Watch);
        Watch.Reset();
    }
#endif
    ++Generation;
    Incoming.Reset();
    Current.Reset();
    Sketches.Reset();
    Super::NativeDestruct();
}

void UAfternoonNotebookReader::ReadEntries()
{
    ReloadAfter=0;
    bReading=true;
    Async(EAsyncExecution::ThreadPool,[Weak=TWeakObjectPtr<UAfternoonNotebookReader>(this),Root=Afternoon::Folder()]()
    {
        auto Edition=MakeShared<FAfternoonEdition>();
        Edition->Frontispiece=Root/TEXT("front.png");
        TArray<FString> Files;
        IFileManager::Get().FindFiles(Files,*(Root/TEXT("*.json")),true,false);
        Files.Sort();
        for (const FString& File:Files)
        {
            Afternoon::FEntry Entry;
            if (Afternoon::ReadPage(Root/File,Entry)) Edition->Entries.Add(MoveTemp(Entry));
            else
            {
                Edition->bIncomplete=true;
                UE_LOG(LogTemp,Warning,TEXT("Afternoon notebook: unusable spread %s"),*File);
            }
        }
        AsyncTask(ENamedThreads::GameThread,[Weak,Edition]()
        {
            auto* Reader=Weak.Get();
            if (!Reader || !Reader->IsReaderOpen()) return;
            Reader->bReading=false;
            if (Reader->ReloadAfter>0) return;
            if (!Reader->Current || Reader->Current->bLoading ||
                (!Edition->bIncomplete && !Edition->Entries.IsEmpty())) Reader->Incoming=Edition;
        });
    });
}

void UAfternoonNotebookReader::BindEdition(TSharedPtr<FAfternoonEdition> Edition)
{
    using namespace Afternoon;
    const int32 Toc=Edition->IndexPages();
    int32 Start=0;
    if (Current)
    {
        const int32 Before=PrintedSpreadIndex()-Current->IndexPages();
        if (Current->Entries.IsValidIndex(Before))
        {
            const FString& OldKey=Current->Entries[Before].Key;
            const int32 Found=Edition->Entries.IndexOfByPredicate([&](const FEntry& E){return E.Key==OldKey;});
            if (Found!=INDEX_NONE) Start=Toc+Found;
        }
        else Start=FMath::Clamp(PrintedSpreadIndex(),0,Toc-1);
    }
    ++Generation;
    Current=Edition;
    Sketches.Reset();
    bRedraw=false;
    auto Book=MakeShared<FPrintedManual>();
    Book->Title=TEXT("午后的笔记本");
    Book->OpenBinding=FSoftObjectPath(TEXT("/Game/Items/EquipmentBlueprint/Reader/SM_EquipmentDraft_Open.SM_EquipmentDraft_Open"));
    Book->Artwork.Add(CookingManualArtwork::Paper());
    const int32 Count=Edition->Entries.Num();
    Book->TotalFolios=Count*2;
    Book->Spreads.SetNum(Toc+Count);
    for (int32 I=0;I<Count;++I)
    {
        Book->Spreads[Toc+I].FirstFolio=2*I+1;
        const float Y=RowTop+(I%Rows)*RowStep;
        Book->Spreads[I/Rows].Links.Add({FBox2f(FVector2f(Right,Y),FVector2f(Right+Width,Y+112)),Toc+I});
    }
    for (int32 I=0;I<Toc && Count>0;++I)
    {
        const int32 Destination=(I+1<Toc)?I+1:Toc+Count-1;
        Book->Spreads[I].Links.Add({FBox2f(FVector2f(Right,1224),FVector2f(Right+Width,1310)),Destination});
    }
    Book->MakeSpread=[Weak=TWeakObjectPtr<UAfternoonNotebookReader>(this),Edition](int32 Page)->TSharedRef<SWidget>
    {
        auto* Reader=Weak.Get();
        UTexture2D* Texture=Reader?Reader->Sketches.FindRef(Edition->IllustrationKey(Page)).Get():nullptr;
        return SNew(SAfternoonSpread).Edition(Edition).Spread(Page).Picture(Texture);
    };
    ConfigurePrintedBook(Book,Start);
}

// Only the open spread needs a decoded image. Upon turning, both physical sides
// are already baked into the manual's two render targets.
void UAfternoonNotebookReader::LoadSketch(int32 Page)
{
    const int32 Key=Current->IllustrationKey(Page);
    if (bIllustrating || Sketches.Contains(Key) || Current->bLoading) return;
    const FString& Path=Key<0?Current->Frontispiece:Current->Entries[Key].Sketch;
    for (auto It=Sketches.CreateIterator();It;++It)
        if (FMath::Abs(It.Key()-Key)>1) It.RemoveCurrent();
    Sketches.Add(Key,nullptr);
    if (Path.IsEmpty()) return;
    bIllustrating=true;
    Async(EAsyncExecution::ThreadPool,[Weak=TWeakObjectPtr<UAfternoonNotebookReader>(this),Key,Path,Revision=Generation]()
    {
        auto Pixels=MakeShared<FImage>();
        const int64 Bytes=IFileManager::Get().FileSize(*Path);
        if (Bytes>0 && Bytes<=16*1024*1024 && FImageUtils::LoadImage(*Path,*Pixels)
            && Pixels->SizeX>0 && Pixels->SizeY>0 && Pixels->SizeX<=2048 && Pixels->SizeY<=2048)
            Pixels->ChangeFormat(ERawImageFormat::BGRA8,EGammaSpace::sRGB);
        else Pixels->RawData.Reset();
        AsyncTask(ENamedThreads::GameThread,[Weak,Key,Pixels,Revision]()
        {
            auto* Reader=Weak.Get();
            if (!Reader || !Reader->IsReaderOpen()) return;
            Reader->bIllustrating=false;
            if (Reader->Generation!=Revision || Pixels->RawData.IsEmpty()) return;
            UTexture2D* Texture=UTexture2D::CreateTransient(Pixels->SizeX,Pixels->SizeY,PF_B8G8R8A8,NAME_None,Pixels->RawData);
            if (!Texture) return;
            Texture->SRGB=true;
            Texture->NeverStream=true;
            Texture->Filter=TF_Bilinear;
            Texture->UpdateResource();
            Reader->Sketches.Add(Key,Texture);
            Reader->bRedraw=true;
        });
    });
}

void UAfternoonNotebookReader::NativeTick(const FGeometry& Geometry,float Delta)
{
    Super::NativeTick(Geometry,Delta);
    if (!IsReaderOpen()) return;
    if (ReloadAfter>0 && !bReading && FPlatformTime::Seconds()>=ReloadAfter) ReadEntries();
    if (!CanReplacePrint()) return;
    if (Incoming) BindEdition(MoveTemp(Incoming));
    if (Current) LoadSketch(PrintedSpreadIndex());
    if (bRedraw)
    {
        bRedraw=false;
        RedrawPrintedSpread(++PrintRevision);
    }
}
