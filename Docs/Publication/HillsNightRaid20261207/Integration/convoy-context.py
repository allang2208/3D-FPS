"""Print one world-convoy restoration patch from its 2026-12-01 pre-change source."""
import argparse
import difflib
import sys
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("stage", choices=("persist-forfeits", "share-receipts", "settle-claims"))
parser.add_argument("--project", type=Path, default=Path.cwd(), help="FPSGAME project root")
args = parser.parse_args()
base = args.project / "Source/FPSGAME"
wg = "WorldGeneration/"
originals = {}
changes = {}


def replace(path, pairs):
    if path not in originals:
        originals[path] = (base / path).read_text(encoding="utf-8")
    current = changes.get(path, originals[path])
    for previous, replacement in pairs:
        if current.count(previous) != 1:
            raise ValueError(f"{path}: expected one matching context for {previous[:100]!r}")
        current = current.replace(previous, replacement, 1)
    changes[path] = current


if args.stage == 'persist-forfeits':
    replace(wg+'TemperateHillsWorld.h',[
    ('/** V1 identity/seed;', '''/** A foregone delivery, followed by the profile receipts still owed after morning clearance. */
USTRUCT()
struct FHillsConvoyRescue
{
    GENERATED_BODY()
    UPROPERTY() int32 Day = -1;
    UPROPERTY() bool bQuarry = false;
    UPROPERTY() bool bResearch = false;
    UPROPERTY() bool bReleased = false;
    UPROPERTY() uint64 Ranks = 0;
    UPROPERTY() TArray<FGuid> Recipients;
};

/** V1 identity/seed;'''),
    ('    UPROPERTY() int32 QuarryLastSettledDay = -1;', '    UPROPERTY() int32 QuarryLastSettledDay = -1;\n    UPROPERTY() TArray<FHillsConvoyRescue> ConvoyRescues;'),
    ('    bool CommitQuarryLastSettledDay(int32 Day);','    bool CommitQuarryLastSettledDay(int32 Day);\n    bool RecordConvoyForfeit(bool bQuarry, int32 Day, bool bRescueEligible);'),
    ('    int32 QuarryLastSettledDay = -1;\n    UFUNCTION()', '''    int32 QuarryLastSettledDay = -1;
    TArray<FHillsConvoyRescue> ConvoyRescues;
    double NextConvoyReceiptAttempt = 0.;
    void UpdateConvoyRescues();
    bool SaveConvoyRescues(TArray<FHillsConvoyRescue> Next, bool bQuarry = false, int32 ForfeitDay = -1);
    UFUNCTION()''')])
    replace(wg+'TemperateHillsWorld.cpp',[
    ('        PlaythroughSeed=Saved->PlaythroughSeed;', '        PlaythroughSeed=Saved->PlaythroughSeed;\n        ConvoyRescues=Saved->ConvoyRescues;'),
    ('    if(!ForestVillage) TickForestWind(DeltaSeconds);','    if(HasAuthority() && SkyWeather.IsValid() && !ConvoyRescues.IsEmpty()) UpdateConvoyRescues();\n    if(!ForestVillage) TickForestWind(DeltaSeconds);')])
    replace(wg+'TemperateHillsTerrain.cpp',[('    Save->PlaythroughSeed=PlaythroughSeed;','    Save->PlaythroughSeed=PlaythroughSeed;\n    Save->ConvoyRescues=ConvoyRescues;')])
    replace(wg+'TemperateVillagePlans.cpp',[('    const uint8 PreviousPlans=VillagePlansUnlocked;\n    const bool HadBlacksmith=bVillageBlacksmithRepaired;','    ConvoyRescues.Reset();\n    const uint8 PreviousPlans=VillagePlansUnlocked;\n    const bool HadBlacksmith=bVillageBlacksmithRepaired;'),('    if(IsForestVillage() || Save->OutpostUpgradeVersion>0 || OutpostUpgradeRanks!=0)','    Save->ConvoyRescues.Reset();\n    if(IsForestVillage() || Save->OutpostUpgradeVersion>0 || OutpostUpgradeRanks!=0)')])
    for name,field in [('LumberMill','LumberMill'),('Quarry','Quarry')]:
        fn=wg+name+'OperationsSubsystem'
        replace(fn+'.h',[('    int32 PendingRescueDay = -1;\n','')])
        p=base/(fn+'.cpp')
        s=p.read_text(encoding='utf-8')
        begin=s.index('            Hills->Commit'+field+'LastSettledDay(ForfeitDay);')
        end=s.index('            UE_LOG',begin)
        pending=s.index('        if (PendingRescueDay >= 0)')
        resume=s.index('        const int32 MaxCatchUpDay',pending)
        existingTick='void U'+name+'OperationsSubsystem::TickAuthoritySchedule(float DeltaSeconds)'
        t=s.index(existingTick);pos=s.index('    const int32 CurrentDay = Weather->GetScheduleDay();',t)
        lead=s[t:pos]
        replace(fn+'.cpp', [('    PendingRescueDay = -1;\n    WagonDistanceCm','    WagonDistanceCm'),
         (s[begin:end], '            if (!Hills->RecordConvoyForfeit('+('true' if name=='Quarry' else 'false')+', ForfeitDay, bHasRescueConvoy)) return;\n'),
         (s[pending:resume],''),
         (lead,lead+'    const auto* RaidSchedule = GetWorld()->GetSubsystem<UHillsNightRaidSubsystem>();\n    if (RaidSchedule && !RaidSchedule->HasLoadedRaidSchedule()) return;\n')])
    replace(wg+'HillsNightRaidSubsystem.h',[('    bool IsNightRaidActive() const', '    bool HasLoadedRaidSchedule() const { return !bEnabled || (bSessionReady && bClockInitialized); }\n    bool IsNightRaidActive() const')])

if args.stage == 'share-receipts':
    replace(wg+'HillsNightRaidSubsystem.h',[('    bool HasLoadedRaidSchedule() const { return !bEnabled || (bSessionReady && bClockInitialized); }\n','')])
    for name in ['LumberMill','Quarry']:
        replace(wg+name+'OperationsSubsystem.cpp',[('!RaidSchedule->HasLoadedRaidSchedule()', '!RaidSchedule->GetVillageDoorAlert().IsSet()')])
    replace(wg+'WitchHutOutpostSubsystem.h',[('    void OnLumberConvoyBlockedForfeit(int32 ForfeitDay);\n','')])
    w=(base/(wg+'WitchHutOutpostSubsystem.cpp')).read_text(encoding='utf-8')
    start=w.index('void UWitchHutOutpostSubsystem::OnLumberConvoyBlockedForfeit(')
    end=w.index('void UWitchHutOutpostSubsystem::OnLumberConvoySettled(',start)
    replace(wg+'WitchHutOutpostSubsystem.cpp',[(w[start:end],'')])
    replace(wg+'VillageOutpostUpgrades.h',[('    enum class ETrack : uint8', '''    inline FString DeliveryReceiptKey(EOutpost Outpost, const FGuid& WorldId, uint32 Generation, int32 Day, bool bRescue)
    {
        const TCHAR* Prefix = Outpost == EOutpost::Quarry ? TEXT("Quarry") :
            (Outpost == EOutpost::WitchHut ? TEXT("WitchHut") : TEXT("LumberMill"));
        return FString::Printf(TEXT("%s_%s_%u_Day%d%s"), Prefix, *WorldId.ToString(EGuidFormats::Digits),
            Generation, Day, bRescue ? TEXT("_Rescue70") : TEXT(""));
    }

    enum class ETrack : uint8''')])
    wm='UI/ColdSteelWarehouseModel.cpp'
    for kind in ['LumberMill','Quarry','WitchHut']:
        prefix='    const FString ReceiptKey=bRescue\n'
        orig=prefix+f'        ? FString::Printf(TEXT("{kind}_%s_%u_Day%d_Rescue70"),*WorldId.ToString(EGuidFormats::Digits),Generation,DeliveryDay)\n        : FString::Printf(TEXT("{kind}_%s_%u_Day%d"),*WorldId.ToString(EGuidFormats::Digits),Generation,DeliveryDay);'
        repl=f'    const FString ReceiptKey=VillageOutpostUpgrades::DeliveryReceiptKey(VillageOutpostUpgrades::EOutpost::{kind},WorldId,Generation,DeliveryDay,bRescue);'
        replace(wm,[(orig,repl)])

if args.stage == 'settle-claims':
    fn=wg+'VillageOutpostPersistence.cpp'
    s=(base/fn).read_text(encoding='utf-8')
    a=s.index('    if (ConvoyRescues.ContainsByPredicate')
    b=s.index('    auto Next = ConvoyRescues;\n    bool bChanged = false;',a)
    replace(fn,[(s[a:b],'''    const bool bTransition = ConvoyRescues.ContainsByPredicate([&](const auto& R)
    {
        return !R.bReleased && (Expired(R) || Earned(R));
    });
    if (!bTransition && (Now < NextConvoyReceiptAttempt ||
        !ConvoyRescues.ContainsByPredicate([](const auto& R) { return R.bReleased; }))) return;
    NextConvoyReceiptAttempt = Now + 1.;

    struct FRecipient { AColdSteelPlayerState* Player; UColdSteelStatusModel* Model; };
    TMap<FGuid, FRecipient> Online;
    for (auto It = World->GetPlayerControllerIterator(); It; ++It)
    {
        auto* PC = It->Get();
        if (!IsValid(PC)) continue;
        auto* PS = PC->GetPlayerState<AColdSteelPlayerState>();
        if (!PS) continue;
        auto* Model = PC->IsLocalController() ? GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() :
            (PS->IsGuestInitialized() && !PS->CampfireGuestSlot().IsEmpty() ? PS->GetShadowModel() : nullptr);
        if (Model && Model->ProfileView().NetworkProfileId.IsValid())
            Online.Add(Model->ProfileView().NetworkProfileId, FRecipient{PS, Model});
    }

    // Commit clearance and all admitted recipients together before crediting profiles.
    // A cold world with no admitted players keeps the earned delivery until its first roster.
    if (bTransition || (!Online.IsEmpty() && ConvoyRescues.ContainsByPredicate([](const auto& R)
        { return R.bReleased && R.Recipients.IsEmpty(); })))
    {
        auto Next = ConvoyRescues;
        Next.RemoveAll([&](const auto& R) { return !R.bReleased && Expired(R); });
        for (auto& R : Next)
        {
            if (!R.bReleased && Earned(R))
            {
                R.bReleased = true;
                R.Ranks = OutpostUpgradeRanks;
            }
            if (R.bReleased && R.Recipients.IsEmpty()) Online.GenerateKeyArray(R.Recipients);
        }
        if (!SaveConvoyRescues(MoveTemp(Next))) return;
    }
    if (Online.IsEmpty() || ConvoyRescues.IsEmpty()) return;
''')])
    p=wg+'LumberMillOperationsSubsystem.cpp'
    replace(p,[('    const auto* RaidSchedule = GetWorld()->GetSubsystem<UHillsNightRaidSubsystem>();\n    if (RaidSchedule && !RaidSchedule->GetVillageDoorAlert().IsSet()) return;', '    const auto* Raid = GetWorld()->GetSubsystem<UHillsNightRaidSubsystem>();\n    if (Raid && !Raid->GetVillageDoorAlert().IsSet()) return;'),('    const UHillsNightRaidSubsystem* Raid = GetWorld() ? GetWorld()->GetSubsystem<UHillsNightRaidSubsystem>() : nullptr;\n    const bool bNightRaid', '    const bool bNightRaid')])
    p=wg+'QuarryOperationsSubsystem.cpp'
    s=(base/p).read_text(encoding='utf-8')
    a=s.index('    bool bInvasionBlocked = false;',s.index('void UQuarryOperationsSubsystem::TickAuthoritySchedule')); b=s.index('    TickWagonJourney',a)
    replace(p,[('    const auto* RaidSchedule = GetWorld()->GetSubsystem<UHillsNightRaidSubsystem>();\n    if (RaidSchedule && !RaidSchedule->GetVillageDoorAlert().IsSet()) return;', '    const auto* Raid = GetWorld()->GetSubsystem<UHillsNightRaidSubsystem>();\n    if (Raid && !Raid->GetVillageDoorAlert().IsSet()) return;'),(s[a:b],'''    const bool bInvasionBlocked = Raid && Raid->HasUnresolvedInvasion();
    const bool bNightRaid = Raid && Raid->IsNightRaidActive();
    const int32 RemainingRaiders = Raid ? Raid->GetLivingRaiderCount() : 0;

''')])
    p=wg+'WitchHutOutpostSubsystem.cpp'
    s=(base/p).read_text(encoding='utf-8')
    a=s.index('void UWitchHutOutpostSubsystem::TickAuthoritySchedule(');b=s.index('    const int32 CurrentDay = Weather->GetScheduleDay();',a)
    replace(p,[(s[a:b],s[a:b]+'''    const UHillsNightRaidSubsystem* Raid = World->GetSubsystem<UHillsNightRaidSubsystem>();
    if (Raid && !Raid->GetVillageDoorAlert().IsSet()) return;
'''),('    const UHillsNightRaidSubsystem* Raid = World->GetSubsystem<UHillsNightRaidSubsystem>();\n    const bool bInvasionBlocked =', '    const bool bInvasionBlocked =')])

for path, current in changes.items():
    target = "Source/FPSGAME/" + path
    patch = difflib.unified_diff(
        originals[path].splitlines(keepends=True),
        current.splitlines(keepends=True),
        "a/" + target,
        "b/" + target,
    )
    sys.stdout.buffer.write("".join(patch).encode("utf-8"))
