#pragma once
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/PistolGripSurface.h"
#include "Engine/GameInstance.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"

namespace ColdSteelIconGrip
{
// Catalog captures have an uninitialized game instance by design. Only the
// surface recipe is needed, so never construct a player or touch save data.
inline const FGunsmithWeapon* Resolve(UGameInstance* Owner,bool bCatalog,const FString& Id,
    const FString& Part,FGunsmithWeapon& Scratch)
{
    if(!bCatalog)
    {
        const auto* Guns=Owner?Owner->GetSubsystem<UGunsmithSystem>():nullptr;
        return Guns?Guns->Weapon(Id):nullptr;
    }
#if WITH_EDITOR
    if(!PistolGripSurface::IsPart(Part))return nullptr;
    FString Text;
    TSharedPtr<FJsonObject> Catalog;
    const TArray<TSharedPtr<FJsonValue>>* Weapons=nullptr;
    if(!FFileHelper::LoadFileToString(Text,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/gunsmith.json"))) ||
        !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Catalog) || !Catalog ||
        !Catalog->TryGetArrayField(TEXT("weapons"),Weapons))return nullptr;
    for(const auto& Value:*Weapons)
    {
        const auto Row=Value->AsObject();
        FString Key;
        if(Row && Row->TryGetStringField(TEXT("id"),Key) && Key==Id)
        {
            Scratch.Id=Id;
            Scratch.Source=Row;
            return &Scratch;
        }
    }
#endif
    return nullptr;
}
}
