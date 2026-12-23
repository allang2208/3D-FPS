#pragma once

#include "CoreMinimal.h"
#include "Containers/Ticker.h"
#include "Styling/SlateBrush.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "ColdSteelDataIconCache.generated.h"

class UTexture2D;

/** Shared GameInstance-scoped cache for ColdSteelData PNG icons (skill tree, quickbar, magic wheel, embedded detail).
 *  Prevents repeated synchronous disk reads / PNG decodes across widgets and supports time-sliced background pre-warming. */
UCLASS()
class FPSGAME_API UColdSteelDataIconCache : public UGameInstanceSubsystem
{
    GENERATED_BODY()

public:
    virtual void Deinitialize() override;

    /** Synchronously returns cached texture or decodes once from Content/ColdSteelData/<RelativePath>.
     *  Safe on dedicated server (returns nullptr immediately). */
    UTexture2D* GetTexture(const FString& RelativePath);

    /** Returns a persistent FSlateBrush backed by the cached texture (nullptr if path is empty). */
    const FSlateBrush* GetBrush(const FString& RelativePath, FVector2D ImageSize = FVector2D(64.0, 64.0));

    /** Schedules time-sliced background decoding (<=2 icons / <=2ms per tick) so first UI open has zero decode hitch. */
    void EnqueuePrewarm(const TArray<FString>& RelativePaths);

private:
    bool TickPrewarm(float DeltaTime);
    static FString NormalizeKey(const FString& RelativePath);

    UPROPERTY(Transient)
    TMap<FString, TObjectPtr<UTexture2D>> Textures;

    TSet<FString> MissingPaths;
    TMap<FString, TSharedPtr<FSlateBrush>> Brushes;

    TArray<FString> PrewarmQueue;
    TSet<FString> PrewarmQueuedSet;
    int32 PrewarmCursor = 0;
    FTSTicker::FDelegateHandle PrewarmTicker;
};
