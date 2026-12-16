#pragma once

#include "CoreMinimal.h"
#include "ColdSteelCookingBookWidget.h"
#include "DesignFolioDirectory.h"
#include "DesignFolioReader.generated.h"

class UColdSteelStatusModel;
class SDesignFolioSpread;

UCLASS()
class UDesignFolioReader final : public UColdSteelCookingBookPreviewWidget
{
    GENERATED_BODY()
public:
    explicit UDesignFolioReader(const FObjectInitializer& Initializer);
    static bool Open(APlayerController* PC, UColdSteelStatusModel* Model);
private:
    friend class SDesignFolioSpread;
    void LoadBook(UColdSteelStatusModel& Status);
    void CloseBook();
    int32 PaintSpread(int32 Spread, const FGeometry& Geometry,
        FSlateWindowElementList& Out, int32 Layer) const;
    struct FRecord
    {
        FString Title, Type, Description, Tier, Station;
        FString ArtKey;
        FString ArtFolder;
        bool bTemporary=false;
        int32 SampleRow=INDEX_NONE;
        int32 PrintOrder=INDEX_NONE;
        int32 PrintedSurface=INDEX_NONE;
        int32 Plate=INDEX_NONE;
        TArray<FString> Attributes;
        TArray<TPair<FString,FString>> Notes;
        int32 Mark=2;
        int32 Stack=1;
    };
    DesignFolio::FDirectory Directory;
    TArray<FRecord> Records;
    TWeakPtr<SWidget> PreviousFocus;
    // The active manual's streamable handle keeps its artwork resident.
    TArray<TSoftObjectPtr<UTexture2D>> Surfaces;
    bool bSteelLearned=false;
    bool bCrystalLearned=false;
    bool bWithEquipment=false;
};
