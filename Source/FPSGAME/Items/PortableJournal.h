#pragma once

#include "../UI/ColdSteelInventoryTypes.h"

namespace ColdSteelInventory
{
    inline bool IsAfternoonNotebook(const FColdSteelItem& Item)
    {
        return Item.Definition == TEXT("afternoon_notebook");
    }
}
