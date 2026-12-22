#pragma once

#include "ColdSteelInventoryTypes.h"
#include "../Items/EquipmentPlans.h"
#include "../Items/ModificationPlans.h"
#include "../Items/AlchemyPlans.h"
#include "Dom/JsonObject.h"

namespace DesignFolio
{
    inline bool IsRecord(const FString& Key,const FJsonObject& Row)
    {
        if (Key == TEXT("equipment_blueprint_book") || AlchemyPlans::IsPlan(Key) || EquipmentPlans::IsDeferred(Row)) return false;
        FString Category,Type;
        Row.TryGetStringField(TEXT("category"),Category);
        Row.TryGetStringField(TEXT("type"),Type);
        return Category==TEXT("recipe") || Category==TEXT("blueprint") ||
            Type.EndsWith(TEXT("设计图")) || Type.EndsWith(TEXT("图纸")) ||
            Type.EndsWith(TEXT("配方")) || Type.EndsWith(TEXT("配方书")) ||
            Row.HasField(TEXT("design_folio_entry"));
    }

    // Only character-owned items contribute. A world drop or an open chest is not a discovery.
    inline bool Capture(FColdSteelProfile& State,const TSet<FString>& Allowed)
    {
        // Keep unknown keys when a content pack is temporarily absent.
        if (Allowed.IsEmpty()) return false;
        bool Changed=false;
        for (const FColdSteelItem& Item:State.Items)
        {
            if (Item.Count<=0 || (Item.Place==4 && !Item.Container.IsEmpty()) ||
                (Item.Place!=0 && Item.Place!=1 && Item.Place!=4 && Item.Place!=5)) continue;
            // A craft or modification plan is knowledge only after the explicit consume transaction.
            if (Allowed.Contains(Item.Definition) &&
                !EquipmentPlans::IsPlan(Item.Definition) &&
                !ModificationPlans::IsPlan(Item.Definition) &&
                !AlchemyPlans::IsPlan(Item.Definition) &&
                !State.DesignFolioEntries.Contains(Item.Definition))
            {
                State.DesignFolioEntries.Add(Item.Definition);
                Changed=true;
            }
        }
        return Changed;
    }
}
