#pragma once

#include "CoreMinimal.h"
#include "ColdSteelCookingBookWidget.h"
#include "AfternoonNotebookReader.generated.h"

struct FAfternoonEdition;

UCLASS()
class UAfternoonNotebookReader final : public UColdSteelCookingBookPreviewWidget
{
    GENERATED_BODY()
public:
    explicit UAfternoonNotebookReader(const FObjectInitializer& Initializer);
    static bool Open(APlayerController* PC);

protected:
    virtual void NativeTick(const FGeometry& Geometry, float Delta) override;
    virtual void NativeDestruct() override;

private:
    void CloseBook();
    void ReadEntries();
    void BindEdition(TSharedPtr<FAfternoonEdition> Edition);
    void LoadSketch(int32 Page);
    TWeakPtr<SWidget> PreviousFocus;
    TSharedPtr<FAfternoonEdition> Current, Incoming;
    FDelegateHandle Watch;
    uint32 Generation = 0;
    uint32 PrintRevision = 0;
    double ReloadAfter = 0;
    bool bReading = false;
    bool bIllustrating = false;
    bool bRedraw = false;
    UPROPERTY(Transient) TMap<int32, TObjectPtr<UTexture2D>> Sketches;
};
