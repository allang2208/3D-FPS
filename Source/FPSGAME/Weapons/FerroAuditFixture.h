#pragma once
#include "DesertEagleFerro.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "Serialization/JsonSerializer.h"

// Synthetic inventory for isolated pistol authority and network presentation fixtures.
namespace FerroAudit
{
inline bool Fit(FColdSteelItem& Item,bool Single,bool Extended,bool Extras)
{
    TSharedPtr<FJsonObject> Data;
    if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data),Data)||!Data)return false;
    auto Parts=MakeShared<FJsonObject>();
    Parts->SetStringField(TEXT("body"),DesertEagleFerro::Id);
    Parts->SetStringField(TEXT("reargrip"),DesertEagleFerro::GripId);
    if(Extended)Parts->SetStringField(TEXT("magazine"),TEXT("ext_mag"));
    if(Extras)
    {
        Parts->SetStringField(TEXT("optic"),Single?TEXT("panoramic_red_dot"):TEXT("holographic"));
        Parts->SetStringField(TEXT("muzzle"),TEXT("brake"));
        Parts->SetStringField(TEXT("tactical"),TEXT("flashlight"));
    }
    Data->SetObjectField(TEXT("gunsmith_parts"),Parts);
    Data->SetNumberField(TEXT("gunsmith_version"),1);
    Data->SetBoolField(DesertEagleFerro::ModeKey,Single);
    Item.Data.Reset();
    return FJsonSerializer::Serialize(Data.ToSharedRef(),TJsonWriterFactory<TCHAR,TCondensedJsonPrintPolicy<TCHAR>>::Create(&Item.Data));
}
}
