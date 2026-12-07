#include "TransitArtwork.h"

#include "Async/Async.h"
#include "Brushes/SlateDynamicImageBrush.h"
#include "Framework/Application/SlateApplication.h"
#include "IImageWrapperModule.h"
#include "ImageCore.h"
#include "ImageUtils.h"
#include "Misc/App.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "Widgets/Images/SImage.h"

void FTransitArtwork::Request()
{
    if(Brush || Pixels.IsValid() || !FApp::CanEverRender())return;
    // FImageUtils may use an existing ImageWrapper on a worker, but modules load on the game thread.
    FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));
    Pixels=Async(EAsyncExecution::ThreadPool,[Path=File]()
    {
        FDecodedPicture Result;
        FImage Image;
        if(FImageUtils::LoadImage(*Path,Image))
        {
            Image.ChangeFormat(ERawImageFormat::BGRA8,EGammaSpace::sRGB);
            if(Image.SizeX>0 && Image.SizeY>0 && Image.RawData.Num()==int64(Image.SizeX)*Image.SizeY*4 &&
                Image.RawData.Num()<=MAX_int32)
            {
                Result.Size=FIntPoint(Image.SizeX,Image.SizeY);
                Result.Bgra=MoveTemp(Image.RawData);
            }
        }
        return Result;
    });
}

bool FTransitArtwork::Pump()
{
    if(!Pixels.IsValid() || !Pixels.IsReady())return false;
    FDecodedPicture Image=Pixels.Consume();
    if(!Image.Bgra.IsEmpty() && FSlateApplication::IsInitialized() && FSlateApplication::Get().GetRenderer())
    {
        // Distinct live sessions must not release a replacement resource with the same Slate key.
        static int32 Serial=0;
        Brush=FSlateDynamicImageBrush::CreateWithImageData(FName(TEXT("FPSGAME.TransitPicture"),++Serial),
            FVector2D(Image.Size.X,Image.Size.Y),Image.Bgra);
    }
    if(Brush)
    {
        for(const TWeakPtr<SImage>& Weak:WaitingWidgets)
            if(auto Widget=Weak.Pin())Widget->SetImage(Brush.Get());
        WaitingWidgets.Reset();
    }
    return true;
}

TSharedRef<SImage> FTransitArtwork::MakeImage(bool Live)
{
    auto Image=SNew(SImage).Image(Brush.Get());
    if(Live && !Brush)
    {
        WaitingWidgets.RemoveAllSwap([](const TWeakPtr<SImage>& Item){return !Item.IsValid();});
        WaitingWidgets.Add(Image);
    }
    return Image;
}

void FTransitArtwork::WaitForDecode() const
{
    if(Pixels.IsValid())Pixels.Wait();
}

TSharedPtr<FTransitArtworkCache> FTransitArtworkCache::Acquire()
{
    static TWeakPtr<FTransitArtworkCache> Shared;
    auto Cache=Shared.Pin();
    if(!Cache){Cache=MakeShared<FTransitArtworkCache>();Shared=Cache;}
    return Cache;
}

FTransitArtworkCache::~FTransitArtworkCache()
{
    // Last GameInstance teardown only. Map travel and widget cancellation do not wait on IO.
    for(const auto& Picture:Pictures)if(Picture)Picture->WaitForDecode();
}

TSharedPtr<FTransitArtwork> FTransitArtworkCache::Get(ETransitPicture Picture,bool StartRead)
{
    static const TCHAR* Files[]={
        TEXT("UI/MainMenu/start-screen-background.png"),
        TEXT("UI/TransitLoading/gaia-fertile-lands-1.png"),
        TEXT("UI/TransitLoading/gaia-fertile-lands-2.png")
    };
    static_assert(UE_ARRAY_COUNT(Files)==static_cast<int32>(ETransitPicture::Count));
    const int32 Index=static_cast<int32>(Picture);
    auto& Slot=Pictures[Index];
    if(!Slot)Slot=MakeShared<FTransitArtwork>(FPaths::ProjectContentDir()/Files[Index]);
    if(StartRead)Slot->Request();
    return Slot;
}

TSharedPtr<FTransitArtwork> FTransitArtworkCache::ReadyFallback() const
{
    for(const auto& Picture:Pictures)if(Picture && Picture->IsReady())return Picture;
    return nullptr;
}

void FTransitArtworkCache::Pump()
{
    for(const auto& Picture:Pictures)if(Picture && Picture->Pump())break;
}

bool FTransitArtworkCache::HasPending() const
{
    for(const auto& Picture:Pictures)if(Picture && Picture->HasPending())return true;
    return false;
}
