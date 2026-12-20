#pragma once

#include "VillageSiegeUpgrades.h"

struct FColdSteelProfile;

namespace VillageWorkshopPayment
{
    struct FStock
    {
        int64 Packs=0;
        int64 Blueprints=0;
        int64 Revision=-1;
    };

    FStock Read(const FColdSteelProfile& Profile);
    // Stage only on the payer's private snapshot. VillageDefenseState commits
    // the inventory and wallet together under the existing world receipt.
    bool StageMaterials(FColdSteelProfile& Payer,const VillageSiegeUpgrades::FUpgradeQuote& Quote,FText& Failure);
}
