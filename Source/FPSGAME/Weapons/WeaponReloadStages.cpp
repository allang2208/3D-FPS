#include "WeaponReloadStages.h"
#include "M4A1MW19Assets.h"
#include "AKMMW19Assets.h"
#include "PKMMW19Assets.h"
#include "M249MW19Assets.h"
#include "LMG201MW19Assets.h"
#include "DesertEagleAssets.h"
#include "NightjarAssets.h"
#include "G18WeaponAssets.h"
#include "DanWesson715WeaponAssets.h"
#include "RSH12WeaponAssets.h"
#include "ASH12WeaponAssets.h"
#include "SVDWeaponAssets.h"
#include "SVDMW19Assets.h"
#include "SVCHWeaponAssets.h"
#include "SVCHMW19Assets.h"
#include "M24WeaponAssets.h"
#include "M24MW19Assets.h"
#include "M16WeaponAssets.h"
#include "PKMLowpolyWeaponAssets.h"
#include "M249WeaponAssets.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonSerializer.h"

FWeaponReloadStages WeaponReloadStages::ForWeapon(const FString& Definition, bool Empty, bool Drum, bool SingleRound, int32 RoundCount)
{
    if ((Definition == TEXT("ue_dan_wesson715") || Definition == TEXT("ue_rsh12")))
    {
        using namespace DanWesson715WeaponAssets;
        if (SingleRound)
        {
            const float Tail = SingleLoopBegin(Empty) + SingleStep * RoundCount;
            // Same closure contact the audio cue table uses; one named constant so
            // the Ready stage and the Close sound cannot drift apart.
            return {SingleSeatTime(0, Empty), Tail, Tail + SingleCloseContact};
        }
        const float Scale = Empty ? EmptyReload / NormalReload : 1.f;
        return {Seat * Scale, 2.68f * Scale, Close * Scale};
    }
    if (Definition == M24WeaponAssets::Definition)
    {
        if (Empty)
            return {M24MW19Assets::ReloadEmptyInsert, M24MW19Assets::ReloadEmptyCycleBegin, M24MW19Assets::ReloadEmptyReady};
        return {M24MW19Assets::ReloadInsert, M24MW19Assets::ReloadInsert, M24MW19Assets::ReloadInsert};
    }
    if (Definition == SVDWeaponAssets::Definition)
    {
        if (Empty)
            return {SVDMW19Assets::ReloadEmptyInsert, SVDMW19Assets::ReloadEmptyCycleBegin, SVDMW19Assets::ReloadEmptyReady};
        return {SVDMW19Assets::ReloadInsert, SVDMW19Assets::ReloadInsert, SVDMW19Assets::ReloadInsert};
    }
    if (Definition == SVCHWeaponAssets::Definition)
    {
        if (Empty)
            return {SVCHMW19Assets::ReloadEmptyInsert, SVCHMW19Assets::ReloadEmptyCycleBegin, SVCHMW19Assets::ReloadEmptyReady};
        return {SVCHMW19Assets::ReloadInsert, SVCHMW19Assets::ReloadInsert, SVCHMW19Assets::ReloadInsert};
    }
    if (PistolFamilyR3::UsesN9(*Definition))
    {
        // R5 60 Hz. Commit after the incoming magazine is seated, retain the cycle on interruption.
        if (Empty) return {88.f/60.f, 118.f/60.f, NightjarAssets::SlideRelease};
        return {94.f/60.f,94.f/60.f,94.f/60.f};
    }
    if (Definition == DesertEagleAssets::Definition)
    {
        // R12 master frames: replacement seated, resumable release, fully forward.
        if (Empty) return {186.f/180.f, 196.f/180.f, DesertEagleAssets::SlideRelease};
        return {222.f/180.f, 222.f/180.f, 222.f/180.f};
    }
    if (Definition == TEXT("ue_g18")) return G18WeaponAssets::Contacts(Empty,Drum?3.f:2.f).Stages;
    if (M4A1MW19Assets::SupportsDefinition(Definition) || Definition == M16WeaponAssets::Definition)
    {
        if (Drum)
        {
            if (Empty)
                return {M4A1MW19Assets::DrumReloadEmptyInsert, M4A1MW19Assets::DrumReloadEmptyCycleBegin, M4A1MW19Assets::DrumReloadEmptyReady};
            return {M4A1MW19Assets::DrumReloadInsert, M4A1MW19Assets::DrumReloadInsert, M4A1MW19Assets::DrumReloadInsert};
        }
        if (Empty)
            return {M4A1MW19Assets::ReloadEmptyInsert, M4A1MW19Assets::ReloadEmptyCycleBegin, M4A1MW19Assets::ReloadEmptyReady};
        return {M4A1MW19Assets::ReloadInsert, M4A1MW19Assets::ReloadInsert, M4A1MW19Assets::ReloadInsert};
    }
    if (AKMMW19Assets::SupportsDefinition(Definition) || Definition == TEXT("ue_saiga12k"))
    {
        if (Drum)
        {
            if (Empty)
                return {AKMMW19Assets::DrumReloadEmptyInsert, AKMMW19Assets::DrumReloadEmptyCycleBegin, AKMMW19Assets::DrumReloadEmptyReady};
            return {AKMMW19Assets::DrumReloadInsert, AKMMW19Assets::DrumReloadInsert, AKMMW19Assets::DrumReloadInsert};
        }
        if (Empty)
            return {AKMMW19Assets::ReloadEmptyInsert, AKMMW19Assets::ReloadEmptyCycleBegin, AKMMW19Assets::ReloadEmptyReady};
        return {AKMMW19Assets::ReloadInsert, AKMMW19Assets::ReloadInsert, AKMMW19Assets::ReloadInsert};
    }
    if (LMG201MW19Assets::SupportsDefinition(Definition))
    {
        if (Drum)
        {
            if (Empty)
                return {LMG201MW19Assets::DrumReloadEmptyInsert, LMG201MW19Assets::DrumReloadEmptyCycle, LMG201MW19Assets::DrumReloadEmptyReady};
            return {LMG201MW19Assets::DrumReloadInsert, LMG201MW19Assets::DrumReloadInsert, LMG201MW19Assets::DrumReloadInsert};
        }
        if (Empty)
            return {LMG201MW19Assets::MagReloadEmptyInsert, LMG201MW19Assets::MagReloadEmptyCycle, LMG201MW19Assets::MagReloadEmptyReady};
        return {LMG201MW19Assets::MagReloadInsert, LMG201MW19Assets::MagReloadInsert, LMG201MW19Assets::MagReloadInsert};
    }
    if (Definition == TEXT("ue_akm") || Definition == TEXT("ue_a762") || Definition == TEXT("ue_lmg201"))
        return {220.f/120.f, 270.f/120.f, Empty ? 350.f/120.f : 220.f/120.f};
    if (Definition == TEXT("ue_qbz191"))
        return {76.f/60.f, 126.f/60.f, Empty ? 151.f/60.f : 76.f/60.f};
    if (Definition == TEXT("ue_ash12"))
    {
        if (Empty) return {116.f/60.f, 136.f/60.f, 169.f/60.f};
        return {118.f/60.f, 118.f/60.f, 118.f/60.f};
    }
    if (Definition==M249WeaponAssets::Definition)
        return Empty
            ? FWeaponReloadStages{M249MW19Assets::ReloadEmptyInsert, M249MW19Assets::ReloadEmptyCycleBegin, M249MW19Assets::ReloadEmptyReady}
            : FWeaponReloadStages{M249MW19Assets::ReloadInsert, M249MW19Assets::ReloadCycleBegin, M249MW19Assets::ReloadReady};
    if (Definition == TEXT("ue_pkm_lowpoly"))
        return Empty
            ? FWeaponReloadStages{PKMMW19Assets::ReloadEmptyInsert, PKMMW19Assets::ReloadEmptyCycleBegin, PKMMW19Assets::ReloadEmptyReady}
            : FWeaponReloadStages{PKMMW19Assets::ReloadInsert, PKMMW19Assets::ReloadCycleBegin, PKMMW19Assets::ReloadReady};
    const bool bM4OrHK416 = Definition == TEXT("ue_m4a1") || Definition == TEXT("ue_hk416");
    return {Empty ? 54.f/60.f : 76.f/60.f, 88.f/60.f,
        Empty ? (Drum ? 116.f/60.f : (bM4OrHK416 ? 116.f/60.f : 130.f/60.f)) : 76.f/60.f};
}

bool WeaponReloadStages::NeedsCycle(const FColdSteelItem& Item)
{
    TSharedPtr<FJsonObject> Data;
    bool Pending = false;
    return FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data), Data) && Data
        && Data->TryGetBoolField(TEXT("reload_pending_cycle"), Pending) && Pending;
}

bool WeaponReloadStages::UsesEmptyCycle(const FColdSteelItem& Item)
{
    TSharedPtr<FJsonObject> Data;
    bool Empty = true;
    if(FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data),Data) && Data)
        Data->TryGetBoolField(TEXT("reload_cycle_empty"),Empty);
    return Empty;
}

bool WeaponReloadStages::NeedsM24ShotCycle(const FColdSteelItem& Item)
{
    TSharedPtr<FJsonObject> Data;
    bool Pending=false, Shot=false;
    return Item.Definition==M24WeaponAssets::Definition
        && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data),Data) && Data
        && Data->TryGetBoolField(TEXT("reload_pending_cycle"),Pending) && Pending
        && Data->TryGetBoolField(TEXT("m24_interrupted_shot"),Shot) && Shot;
}

bool WeaponReloadStages::SetNeedsCycle(FColdSteelItem& Item, int32 Pending)
{
    TSharedPtr<FJsonObject> Data;
    if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data), Data) || !Data) return false;
    if (Pending)
    {
        Data->SetBoolField(TEXT("reload_pending_cycle"), true);
        Data->SetBoolField(TEXT("reload_cycle_empty"), Pending!=2);
        if(Pending==InterruptedM24Shot)Data->SetBoolField(TEXT("m24_interrupted_shot"),true);
    }
    else
    {
        Data->RemoveField(TEXT("reload_pending_cycle"));
        Data->RemoveField(TEXT("reload_cycle_empty"));
        Data->RemoveField(TEXT("m24_interrupted_shot"));
        Data->RemoveField(TEXT("m24_pending_casing"));
    }
    FString Json;
    if (!FJsonSerializer::Serialize(Data.ToSharedRef(), TJsonWriterFactory<>::Create(&Json))) return false;
    Item.Data = MoveTemp(Json);
    return true;
}

bool WeaponReloadStages::HasM24PendingCasing(const FColdSteelItem& Item)
{
    TSharedPtr<FJsonObject> Data;
    bool Pending=false;
    return Item.Definition==M24WeaponAssets::Definition
        && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data),Data) && Data
        && Data->TryGetBoolField(TEXT("m24_pending_casing"),Pending) && Pending;
}
