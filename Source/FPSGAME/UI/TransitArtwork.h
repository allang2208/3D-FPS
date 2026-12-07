#pragma once

#include "CoreMinimal.h"
#include "Async/Future.h"

struct FSlateDynamicImageBrush;
class SImage;
enum class ETransitPicture : uint8 { MainMenu, LandscapeA, LandscapeB, Count };

// All Slate objects live on the game thread. Only file IO and pixel conversion run on a worker.
class FTransitArtwork
{
public:
    explicit FTransitArtwork(FString InFile): File(MoveTemp(InFile)) {}
    void Request();
    bool Pump();
    void WaitForDecode() const;
    bool HasPending() const { return Pixels.IsValid(); }
    bool IsReady() const { return Brush.IsValid(); }
    TSharedRef<SImage> MakeImage(bool Live);

private:
    struct FDecodedPicture
    {
        FIntPoint Size=FIntPoint::ZeroValue;
        TArray<uint8> Bgra;
    };
    FString File;
    TFuture<FDecodedPicture> Pixels;
    TSharedPtr<FSlateDynamicImageBrush> Brush;
    TArray<TWeakPtr<SImage>> WaitingWidgets;
};

class FTransitArtworkCache
{
public:
    static TSharedPtr<FTransitArtworkCache> Acquire();
    ~FTransitArtworkCache();
    TSharedPtr<FTransitArtwork> Get(ETransitPicture Picture,bool StartRead=true);
    TSharedPtr<FTransitArtwork> ReadyFallback() const;
    void Pump();
    bool HasPending() const;

private:
    TSharedPtr<FTransitArtwork> Pictures[static_cast<int32>(ETransitPicture::Count)];
};
