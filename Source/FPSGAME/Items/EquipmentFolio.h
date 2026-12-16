#pragma once
#include "CoreMinimal.h"

struct FColdSteelItem;
struct FColdSteelProfile;

namespace EquipmentFolio
{
    inline constexpr TCHAR Id[]=TEXT("equipment_blueprint_book");
    inline constexpr TCHAR Receipt[]=TEXT("village.lesson.equipment-folio.v1");
    inline constexpr TCHAR Protected[]=TEXT("设计图册为角色唯一物品，可放入个人仓库，不能丢弃、出售或销毁。");
    inline constexpr TCHAR StorageOnly[]=TEXT("设计图册只能放在背包、夹层或个人仓库。");

    bool IsBook(const FColdSteelItem& Item);
    bool Owns(const TArray<FColdSteelItem>& Items);
    bool Migrate(FColdSteelProfile& State);
    bool AllowsChange(const TArray<FColdSteelItem>& Before,const TArray<FColdSteelItem>& After,
                      bool bAllowAcquisition,FString& Reason);
}
