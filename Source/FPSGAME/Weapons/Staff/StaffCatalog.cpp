#include "StaffCatalog.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"

namespace ColdSteelStaff
{
void ApplyEquipmentDefinition(FJsonObject& Data,const FJsonObject& Definition)
{
    for(const TCHAR* Key:{TEXT("id"),TEXT("category"),TEXT("weaponType"),TEXT("isTwoHanded"),TEXT("weaponCategory"),TEXT("equipSlot")})
        if(const auto Value=Definition.TryGetField(Key))Data.SetField(Key,Value);
    for(const TCHAR* Key:{TEXT("attack"),TEXT("animation"),TEXT("attackKey"),TEXT("animConfigKey")})
        if(!Definition.HasField(Key))Data.RemoveField(Key);
}
TSharedPtr<FJsonObject> Catalog()
{
    static const auto Root=[](){FString S;TSharedPtr<FJsonObject> O;
        if(FFileHelper::LoadFileToString(S,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/staff-gunsmith.json"))))
            FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(S),O);return O;}();
    return Root;
}
FParts Installed(const FColdSteelItem& Item)
{
    FParts Result;TSharedPtr<FJsonObject> D;const TSharedPtr<FJsonObject>* P=nullptr;
    if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data),D)||!D)return Result;
    if(!D->TryGetObjectField(TEXT("gunsmith_parts"),P))D->TryGetObjectField(TEXT("_craftData"),P);
    if(P)for(const auto& V:(*P)->Values){FString Id;if(V.Value->TryGetString(Id)&&!Id.IsEmpty()&&Id!=TEXT("false"))Result.Add(FString(*V.Key),Id);}
    return Result;
}
FColdSteelItem Resolve(const FColdSteelItem& Item,const FParts* Draft)
{
    FColdSteelItem R=Item;if(!IsStaff(Item))return R;
    const auto C=Catalog();TSharedPtr<FJsonObject> D;
    if(!C||!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data),D)||!D)return R;
    const auto Parts=Draft?*Draft:Installed(Item);auto Effects=MakeShared<FJsonObject>();auto Valid=MakeShared<FJsonObject>();
    FString Specialty;
    // Head specialty is resolved before conditional crown effects, independent of map order.
    for(const auto& V:C->GetArrayField(TEXT("columns")))
    {
        const auto Col=V->AsObject();if(Col->GetStringField(TEXT("key"))!=TEXT("head_crystal"))continue;
        for(const auto& O:Col->GetArrayField(TEXT("options")))if(O->AsObject()->GetStringField(TEXT("id"))==Parts.FindRef(TEXT("head_crystal")))
            O->AsObject()->GetObjectField(TEXT("effects"))->TryGetStringField(TEXT("staffSpecialty"),Specialty);
    }
    auto MergeEffects=[&Effects](const TSharedPtr<FJsonObject>& Src)
    {
        if(!Src)return;
        for(const auto& Effect:Src->Values)
        {
            const FString Key(*Effect.Key);double N=0,Previous=0;
            if(Effect.Value->TryGetNumber(N)){Effects->TryGetNumberField(Key,Previous);Effects->SetNumberField(Key,Previous+N);}
            else Effects->SetField(Key,Effect.Value);
        }
    };
    TArray<FString> ActiveSlotKeys;
    for(const auto& V:C->GetArrayField(TEXT("columns")))
    {
        const auto Col=V->AsObject();const FString Slot=Col->GetStringField(TEXT("key"));
        ActiveSlotKeys.Add(Slot);
        D->SetStringField(TEXT("staff_part_")+Slot+TEXT("_mesh"),Col->GetStringField(TEXT("factory_mesh")));
        bool bMatchedOption=false;
        for(const auto& O:Col->GetArrayField(TEXT("options")))
        {
            const auto Part=O->AsObject();if(Part->GetStringField(TEXT("id"))!=Parts.FindRef(Slot))continue;
            bMatchedOption=true;
            Valid->SetStringField(Slot,Parts.FindRef(Slot));D->SetStringField(TEXT("staff_part_")+Slot+TEXT("_mesh"),Part->GetStringField(TEXT("mesh")));
            FString Required;Part->TryGetStringField(TEXT("requires_specialty"),Required);
            if(!Required.IsEmpty()&&Required!=Specialty)continue;
            MergeEffects(Part->GetObjectField(TEXT("effects")));
        }
        if(!bMatchedOption)
        {
            const TSharedPtr<FJsonObject>* FactoryEffects=nullptr;
            if(Col->TryGetObjectField(TEXT("factory_effects"),FactoryEffects))MergeEffects(*FactoryEffects);
        }
    }
    // Strip retired grip_lining slot from legacy saves so shaft uses seamless natural bark body directly.
    D->RemoveField(TEXT("staff_part_grip_lining_mesh"));
    D->SetStringField(TEXT("staff_slots"),FString::Join(ActiveSlotKeys,TEXT(",")));
    D->SetObjectField(TEXT("gunsmith_parts"),Valid);D->SetObjectField(TEXT("_craftEffects"),Effects);
    D->SetNumberField(TEXT("staff_revision"),1);R.Data.Reset();
    FJsonSerializer::Serialize(D.ToSharedRef(),TJsonWriterFactory<TCHAR,TCondensedJsonPrintPolicy<TCHAR>>::Create(&R.Data));
    R.Magazine=R.Reserve=R.VirtualMagazineAmmo=0;return R;
}
}
