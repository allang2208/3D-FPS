#include "ColdSteelDataIconCache.h"

#include "Engine/Texture2D.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/PlatformTime.h"
#include "ImageUtils.h"
#include "Misc/Paths.h"

void UColdSteelDataIconCache::Deinitialize()
{
    if (PrewarmTicker.IsValid())
    {
        FTSTicker::GetCoreTicker().RemoveTicker(PrewarmTicker);
        PrewarmTicker.Reset();
    }
    PrewarmQueue.Reset();
    PrewarmQueuedSet.Reset();
    PrewarmCursor = 0;
    Brushes.Reset();
    MissingPaths.Reset();
    Textures.Reset();
    Super::Deinitialize();
}

FString UColdSteelDataIconCache::NormalizeKey(const FString& RelativePath)
{
    FString Key = RelativePath.TrimStartAndEnd();
    Key.ReplaceInline(TEXT("\\"), TEXT("/"));
    return Key;
}

UTexture2D* UColdSteelDataIconCache::GetTexture(const FString& RelativePath)
{
    if (IsRunningDedicatedServer() || RelativePath.IsEmpty())
    {
        return nullptr;
    }

    const FString Key = NormalizeKey(RelativePath);
    if (Key.IsEmpty())
    {
        return nullptr;
    }

    if (TObjectPtr<UTexture2D>* Found = Textures.Find(Key))
    {
        if (IsValid(Found->Get()))
        {
            return Found->Get();
        }
        Textures.Remove(Key);
    }

    if (MissingPaths.Contains(Key))
    {
        return nullptr;
    }

    const FString FullPath = FPaths::ProjectContentDir() / TEXT("ColdSteelData") / Key;
    UTexture2D* Texture = FImageUtils::ImportFileAsTexture2D(FullPath);
    if (Texture)
    {
        Textures.Add(Key, Texture);
        return Texture;
    }

    MissingPaths.Add(Key);
    return nullptr;
}

const FSlateBrush* UColdSteelDataIconCache::GetBrush(const FString& RelativePath, FVector2D ImageSize)
{
    if (IsRunningDedicatedServer() || RelativePath.IsEmpty())
    {
        return nullptr;
    }

    const FString Key = NormalizeKey(RelativePath);
    if (Key.IsEmpty())
    {
        return nullptr;
    }

    if (const TSharedPtr<FSlateBrush>* Found = Brushes.Find(Key))
    {
        if (Found->IsValid())
        {
            const UObject* Resource = (*Found)->GetResourceObject();
            if ((*Found)->DrawAs == ESlateBrushDrawType::NoDrawType || IsValid(Resource))
            {
                return Found->Get();
            }
        }
        Brushes.Remove(Key);
    }

    TSharedPtr<FSlateBrush> Brush = MakeShared<FSlateBrush>();
    if (UTexture2D* Texture = GetTexture(Key))
    {
        Brush->SetResourceObject(Texture);
        Brush->DrawAs = ESlateBrushDrawType::Image;
        Brush->ImageSize = ImageSize;
    }
    else
    {
        Brush->DrawAs = ESlateBrushDrawType::NoDrawType;
    }

    Brushes.Add(Key, Brush);
    return Brush.Get();
}

void UColdSteelDataIconCache::EnqueuePrewarm(const TArray<FString>& RelativePaths)
{
    if (IsRunningDedicatedServer() || IsRunningCommandlet() || !FSlateApplication::IsInitialized())
    {
        return;
    }

    for (const FString& Raw : RelativePaths)
    {
        const FString Key = NormalizeKey(Raw);
        if (Key.IsEmpty() || Textures.Contains(Key) || MissingPaths.Contains(Key) || PrewarmQueuedSet.Contains(Key))
        {
            continue;
        }
        PrewarmQueuedSet.Add(Key);
        PrewarmQueue.Add(Key);
    }

    if (PrewarmCursor < PrewarmQueue.Num() && !PrewarmTicker.IsValid())
    {
        TWeakObjectPtr<UColdSteelDataIconCache> WeakSelf(this);
        PrewarmTicker = FTSTicker::GetCoreTicker().AddTicker(
            FTickerDelegate::CreateLambda([WeakSelf](float DeltaTime) -> bool
            {
                if (UColdSteelDataIconCache* Self = WeakSelf.Get())
                {
                    return Self->TickPrewarm(DeltaTime);
                }
                return false;
            }),
            0.05f);
    }
}

bool UColdSteelDataIconCache::TickPrewarm(float DeltaTime)
{
    if (IsRunningDedicatedServer() || IsRunningCommandlet() || !FSlateApplication::IsInitialized())
    {
        PrewarmTicker.Reset();
        return false;
    }

    const double StartSec = FPlatformTime::Seconds();
    constexpr int32 MaxIconsPerTick = 2;
    constexpr double MaxSecondsPerTick = 0.002; // <= 2 ms budget per tick

    int32 Decoded = 0;
    while (PrewarmCursor < PrewarmQueue.Num() && Decoded < MaxIconsPerTick)
    {
        const FString& Key = PrewarmQueue[PrewarmCursor++];
        if (!Textures.Contains(Key) && !MissingPaths.Contains(Key))
        {
            GetBrush(Key, FVector2D(64.0, 64.0));
            ++Decoded;
            if ((FPlatformTime::Seconds() - StartSec) >= MaxSecondsPerTick)
            {
                break;
            }
        }
    }

    if (PrewarmCursor >= PrewarmQueue.Num())
    {
        PrewarmQueue.Reset();
        PrewarmQueuedSet.Reset();
        PrewarmCursor = 0;
        PrewarmTicker.Reset();
        return false;
    }

    return true;
}
