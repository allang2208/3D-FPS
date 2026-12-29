#include "MonsterAIController.h"
#include "MonsterAIContract.h"
#include "MonsterCombatComponent.h"
#include "MonsterTargeting.h"
#include "BlindSupplicantMonster.h"
#include "HeQueMonster.h"
#include "HangingBellM09.h"
#include "LurkerM08Monster.h"
#include "../Dungeons/DungeonThemeEncounter.h"
#include "../Dungeons/DungeonRoomSubsystem.h"
#include "CoreGlobals.h"
#include "Engine/World.h"
#include "ProfilingDebugging/CpuProfilerTrace.h"

bool AMonsterAIController::AdmitSightPoll(double Now,bool Raid)
{
    if (Now < NextSightPoll) return false;
    if (bReturning)
    {
        NextSightPoll=Now+.075;
        return true;
    }
    // Only backup polling consumes this budget. The perception system still
    // sends first sight, sound and hit events even on a crowded frame.
    static TWeakObjectPtr<UWorld> BudgetWorld;
    static uint64 Frame=MAX_uint64;
    static int32 Polls=0;
    if (Frame!=GFrameCounter || BudgetWorld.Get()!=GetWorld())
    {
        Frame=GFrameCounter;
        BudgetWorld=GetWorld();
        Polls=0;
    }
    const double Phase=double((GetUniqueID()*2654435761u+uint32(Frame)*2246822519u)>>24)/256.;
    if (Polls>=24)
    {
        NextSightPoll=Now+.015+Phase*.135;
        return false;
    }
    ++Polls;
    NextSightPoll=Now+(Raid?.25:.30+Phase*.1);
    return true;
}

void AMonsterAIController::SwitchCombatFocus(APawn* Player)
{
    if (!IsValid(Player) || Player==KnownTarget.Get()) return;
    ResetPursuitMovement();
    if (auto* Surface=Cast<ALurkerM08Monster>(GetPawn())) Surface->StopSurfaceNavigation();
    if (auto* Ceiling=Cast<AHangingBellM09>(GetPawn())) Ceiling->StopCeiling();
    if (bSharedEncounter && bEncounterOwnsTarget) EncounterTarget=Player;
    DiscoverPlayer(Player,false);
    const double Now=GetWorld()->GetTimeSeconds();
    LastConfirmedSightTime=MinerLastSightTime=Now;
    if (auto* C=Combat()) C->Threat.Committed(Now);
}

bool AMonsterAIController::TryThreatSwitch(UMonsterCombatComponent& Component,bool Visible,double Now)
{
    APawn* Current=KnownTarget.Get();
    APawn* Hunter=GetPawn();
    if (!Current || !Current->IsPlayerControlled() || Hunter->ActorHasTag(TEXT("PlayerAlly")) ||
        GetWorld()->GetNumPlayerControllers()<2) return false;
    if (const auto* Contract=Cast<IMonsterAIContract>(Hunter); Contract && Contract->OwnsMonsterObjectivePath()) return false;
    APawn* Next=Component.Threat.Challenger(Hunter,Current,Visible,[&](APawn* Player,bool Damaged)
    {
        if (!Damaged && (bEncounterOwnsTarget || Hunter->IsA<ABlindSupplicantMonster>())) return false;
        if (const auto* Failed=FailedPlayers.Find(Player); Failed && *Failed>Now) return false;
        if (!bSharedEncounter)
            if (const auto* Area=Cast<ADungeonThemeEncounter>(EncounterArea.Get()); Area && !Area->ContainsLocation(Player->GetActorLocation())) return false;
        if (UDungeonRoomSubsystem::Supports(GetWorld()) &&
            UDungeonRoomSubsystem::IsDungeonPawn(Current)!=UDungeonRoomSubsystem::IsDungeonPawn(Player)) return false;
        const double D2=FVector::DistSquared(Hunter->GetActorLocation(),Player->GetActorLocation());
        // HeQue's close defence takes precedence over a distant shooter.
        if (Hunter->IsA<AHeQueMonster>() && Visible && D2>FMath::Square(600.) &&
            FVector::DistSquared(Hunter->GetActorLocation(),Current->GetActorLocation())<=FMath::Square(600.)) return false;
        const bool Close=D2<=FMath::Square(FMath::Min(350.f,Component.AggroRange()));
        // Only a qualified challenger pays for visibility. A score does not
        // grant attack permission or bypass walls, the leash or active CC.
        return CanSeePlayer(Player,!Damaged&&!Close,Damaged);
    });
    if (!Next) return false;
    SwitchCombatFocus(Next);
    return true;
}
