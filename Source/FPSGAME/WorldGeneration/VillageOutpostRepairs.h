#pragma once
#include "VillageOutpostUpgrades.h"

// The tree, server and design database share these one-off prices.
// Keep ids stable: they are used for requests and persisted receipts.
namespace VillageOutpostRepairs
{
    struct FQuote
    {
        VillageOutpostUpgrades::EOutpost Site;
        const TCHAR* Plan;
        int32 Strips;
        int32 Stone;
        int32 Souls;
    };
    using VillageOutpostUpgrades::EOutpost;
    inline constexpr FQuote Prices[] = {
        { EOutpost::LumberMill,    TEXT("lumber_mill"),       2,  2,    0 },
        { EOutpost::Quarry,        TEXT("quarry"),            1,  4,    0 },
        { EOutpost::IronMine,      TEXT("iron_mine"),         3,  6,    0 },
        { EOutpost::SulfurMine,    TEXT("sulfur_mine"),       3,  6,    0 },
        { EOutpost::HunterLodge,   TEXT("hunter_lodge"),      5,  4,  300 },
        { EOutpost::FishingCabin,  TEXT("fishing_cabin"),     6,  2,  300 },
        { EOutpost::WitchHut,      TEXT("witch_hut_outpost"), 6,  6,  600 },
        { EOutpost::SteamWorkshop, TEXT("steam_workshop"),    8, 10,  800 },
        { EOutpost::Observatory,   TEXT("observatory"),       6, 10, 1000 }
    };
    inline const FQuote* Find(FName Plan)
    {
        for (const FQuote& Quote : Prices)
            if (Plan == Quote.Plan) return &Quote;
        return nullptr;
    }
    inline bool CanAfford(const FQuote& Q, int64 Strips, int64 Stone, int64 Souls)
    {
        return Strips>=Q.Strips && Stone>=Q.Stone && Souls>=Q.Souls;
    }
}
