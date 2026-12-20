#include "ExportProductionIconsCommandlet.h"
#if WITH_EDITOR
#include "Engine/Texture2D.h"
#include "Exporters/Exporter.h"
#include "ImageUtils.h"
#include "Misc/FileHelper.h"
#include "Misc/ObjectThumbnail.h"
#include "Misc/Paths.h"
#include "HAL/FileManager.h"
#include "ObjectTools.h"
#endif

int32 UExportProductionIconsCommandlet::Main(const FString& Params)
{
#if WITH_EDITOR
    const FString Folder=FPaths::ProjectContentDir()/TEXT("ColdSteelData/ProductionTools");
    IFileManager::Get().MakeDirectory(*Folder,true);
    const TCHAR* Textures[]={TEXT("Hatchet"),TEXT("Pickaxe")};
    const TCHAR* Names[]={TEXT("axe.png"),TEXT("pickaxe.png")};
    for (int32 I=0;I<2;++I)
    {
        const FString Path=FString::Printf(TEXT("/Game/EasyBuildingSystem/Textures/Icons/Tools/T_Icon_Tools_%s.T_Icon_Tools_%s"),Textures[I],Textures[I]);
        auto* Texture=LoadObject<UTexture2D>(nullptr,*Path);
        if (!Texture || UExporter::ExportToFile(Texture,nullptr,*(Folder/Names[I]),false,false,false)<=0) return 1;
    }
    UE_LOG(LogTemp,Display,TEXT("PRODUCTION_ICONS_EXPORTED %s"),*Folder);
    return 0;
#else
    return 1;
#endif
}
