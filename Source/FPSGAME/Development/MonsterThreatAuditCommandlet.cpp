#include "MonsterThreatAuditCommandlet.h"
#include "../Monsters/MonsterAIController.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/MonsterTargeting.h"
#include "../Monsters/NightWardenMonster.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "BehaviorTree/BehaviorTree.h"
#include "BehaviorTree/BlackboardComponent.h"
#include "Components/BoxComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerState.h"
#include "GameFramework/WorldSettings.h"
#include "Misc/ScopeExit.h"

int32 UMonsterThreatAuditCommandlet::Main(const FString& Params)
{
    const auto Init=UWorld::InitializationValues().AllowAudioPlayback(false).CreatePhysicsScene(true)
        .RequiresHitProxies(false).CreateNavigation(false).CreateAISystem(true).ShouldSimulatePhysics(false).SetTransactional(false);
    UWorld* W=UWorld::CreateWorld(EWorldType::Game,false,TEXT("ThreatAudit"),nullptr,true,ERHIFeatureLevel::Num,&Init);
    if (!W) return 2;
    auto& Context=GEngine->CreateNewWorldContext(EWorldType::Game);
    Context.OwningGameInstance=NewObject<UGameInstance>(GEngine);
    W->SetGameInstance(Context.OwningGameInstance);
    Context.SetCurrentWorld(W);
    ON_SCOPE_EXIT { W->DestroyWorld(false); GEngine->DestroyWorldContext(W); };
    W->GetWorldSettings()->DefaultGameMode=AGameModeBase::StaticClass();
    FURL URL;
    URL.AddOption(TEXT("game=/Script/Engine.GameModeBase"));
    if (!W->SetGameMode(URL)) return 2;
    W->InitializeActorsForPlay(URL);
    int32 Passed=0,Failed=0;
    auto Check=[&](bool OK,const TCHAR* Detail)
    {
        OK ? ++Passed : ++Failed;
        UE_LOG(LogTemp,Display,TEXT("THREAT_CHECK %s %s"),OK?TEXT("PASS"):TEXT("FAIL"),Detail);
    };
    FActorSpawnParameters Spawn;
    Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    APlayerController* PCs[4]={};
    ACharacter* Players[4]={};
    UFPSCombatHealthComponent* HP[4]={};
    const FVector Locations[]={{750,0,96},{750,450,96},{750,-450,96},{900,840,96}};
    for (int32 I=0;I<4;++I)
    {
        auto* PC=W->SpawnActor<APlayerController>();
        auto* P=W->SpawnActor<ACharacter>(ACharacter::StaticClass(),Locations[I],FRotator::ZeroRotator,Spawn);
        if (!PC || !P) return 3;
        PCs[I]=PC; Players[I]=P;
        if (!PC->PlayerState)
        {
            auto* PS=W->SpawnActor<APlayerState>();
            if (!PS) return 3;
            PS->SetOwner(PC);
            PC->SetPlayerState(PS);
        }
        PC->PlayerState->SetPlayerId(100+I);
        PC->SetAsLocalPlayerController();
        PC->Possess(P);
        HP[I]=NewObject<UFPSCombatHealthComponent>(P);
        HP[I]->RegisterComponent();
        if (!P->HasActorBegunPlay()) P->DispatchBeginPlay();
        if (!MonsterTargeting::CanAcquireOpponent(P)) return 4;
    }
    Check(W->GetNumPlayerControllers()==4,TEXT("four possessed player identities"));
    UBehaviorTree* Tree=NewObject<UBehaviorTree>();
    if (!AMonsterAIController::BuildTree(Tree)) return 5;
    struct FUnit { ANightWardenMonster* Pawn; AMonsterAIController* AI; UBlackboardComponent* Board; };
    TArray<FUnit> Units;
    constexpr int32 Crowd=128;
    for (int32 I=0;I<=Crowd;++I)
    {
        const FVector At=I==0 ? FVector(0,0,96) : FVector(-40*(I%16),40*(I/16),96);
        auto* M=W->SpawnActor<ANightWardenMonster>(ANightWardenMonster::StaticClass(),At,FRotator::ZeroRotator,Spawn);
        auto* AI=W->SpawnActor<AMonsterAIController>();
        UBlackboardComponent* B=nullptr;
        if (!M || !AI || !AI->UseBlackboard(Tree->BlackboardAsset,B)) return 6;
        M->AutoPossessAI=EAutoPossessAI::Disabled;
        M->Home=At; M->AggroRadius=2400.f;
        M->SetActorEnableCollision(false);
        M->SetActorTickEnabled(true);
        AI->GroupAlertRadius=0.f;
        AI->SetPawn(M); M->PossessedBy(AI);
        Units.Add({M,AI,B});
    }
    auto [Monster,Brain,Board]=Units[0];
    auto* C=Monster->Combat.Get();
    auto Current=[&](){return Board->GetValueAsObject(TEXT("Target"));};
    auto Advance=[&](double Dt){W->TimeSeconds+=Dt;Brain->UpdateKnowledge();};
    auto Hit=[&](int32 I,float Amount)
    {
        C->ApplyHitWithReactionScale(0.f,[&](){C->ReceiveHit(Amount,Players[I]);return Amount;});
    };
    W->TimeSeconds=1.;
    Brain->PassiveDiscoveryDelayMin=Brain->PassiveDiscoveryDelayMax=1.f;
    Hit(0,20.f);Hit(1,120.f);Hit(2,15.f);Hit(3,5.f);
    Advance(.5);
    Check(Board->GetValueAsBool(TEXT("Hold")) && !Current(),TEXT("first hit deadline is preserved"));
    Advance(.51);
    Check(Current()==Players[1],TEXT("strongest of four during first reaction"));
    auto& Ledger=C->Threat;
    Check(Ledger.Snapshot(W->TimeSeconds).Count==4,TEXT("four distinct sources"));
    C->Threat.Reset();
    Hit(0,60);Hit(1,60);
    for(int32 I=0;I<10;++I)Hit(2,6);
    Hit(3,0);
    const auto Equal=Ledger.Snapshot(W->TimeSeconds);
    Check(Equal.Count==3 && Equal.DamageOf(Players[0])==Equal.DamageOf(Players[2]),TEXT("equal damage independent of pellet count, zero ignored"));
    Advance(.4);
    Check(Current()==Players[1],TEXT("minor proximity advantage does not steal aggro"));
    Hit(0,260);
    Advance(.4);
    Check(Current()==Players[0],TEXT("sustained damage transfers focus"));
    Hit(2,1300);
    Advance(.4);
    Check(Current()==Players[0],TEXT("anti-ping-pong hold"));
    C->bStunned=true; Advance(1.4);
    Check(Current()==Players[0] && Board->GetValueAsBool(TEXT("Hold")),TEXT("no mid-control transfer"));
    C->bStunned=false; Advance(.4);
    Check(Current()==Players[2],TEXT("pending threat wins on release"));
    HP[2]->Health=0.f; Advance(.02);
    Check(Current()==Players[0],TEXT("dead player bypasses switch hold"));
    HP[2]->Health=100.f;
    PCs[0]->UnPossess(); Advance(.02);
    Check(Current()==Players[1] && Ledger.Snapshot(W->TimeSeconds).DamageOf(Players[0])==0.f,TEXT("unpossessed player removed immediately"));
    PCs[0]->Possess(Players[0]);
    Check(Ledger.Snapshot(W->TimeSeconds).DamageOf(Players[0])==0.f,TEXT("no stale points after repossession"));
    Ledger.Reset();
    Brain->SetEncounterTarget(Players[0]);
    Hit(1,1000);Advance(2.);
    Check(Current()==Players[0],TEXT("scripted duel stays assigned"));
    Brain->SetSharedEncounterTarget(Players[0],FBox(FVector(-900,-900,-500),FVector(1200,200,500)));
    Advance(.5);
    Check(Current()==Players[0],TEXT("out-of-room damage cannot pull boss"));
    Brain->SetSharedEncounterTarget(Players[0]);
    auto* Wall=W->SpawnActor<AActor>();
    auto* Box=NewObject<UBoxComponent>(Wall);
    Wall->SetRootComponent(Box);Wall->AddInstanceComponent(Box);
    Box->SetBoxExtent(FVector(32,100,350));Box->SetCollisionProfileName(TEXT("BlockAll"));Box->RegisterComponent();
    Wall->SetActorLocation(FVector(375,225,96));
    Advance(.5);
    Check(Current()==Players[0],TEXT("wall blocks challenger"));
    Box->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Advance(.4);
    Check(Current()==Players[1] && Brain->GetEncounterTarget()==Players[1],TEXT("shared encounter updates owner and board together"));
    Advance(.2);
    Check(Current()==Players[1],TEXT("opener does not overwrite transferred target"));
    Ledger.Reset();Hit(0,100.f);
    W->TimeSeconds+=4.;
    Check(FMath::IsNearlyEqual(Ledger.Snapshot(W->TimeSeconds).DamageOf(Players[0]),50.f),TEXT("four second half-life"));
    W->TimeSeconds+=8.;
    Check(Ledger.Snapshot(W->TimeSeconds).Count==0,TEXT("twelve second expiry"));
    Check(FMonsterThreatScores::Points(0.f,0.f,200.f)>FMonsterThreatScores::Points(0.f,0.f,1400.f)+10.f,TEXT("close pressure without damage"));
    Brain->SetSharedEncounterTarget(Players[1]);
    Monster->SetActorLocation(FVector(6000,0,96));
    Advance(.5);
    Check(Board->GetValueAsBool(TEXT("Returning")),TEXT("outer leash enters return"));
    Monster->SetActorLocation(FVector(2600,0,96));
    Hit(3,45);
    Check(Current()==Players[3] && Brain->GetEncounterTarget()==Players[3] && !Board->GetValueAsBool(TEXT("Returning")),
        TEXT("return hit by teammate takes priority over encounter opener"));

    W->TimeSeconds+=.1;
    int32 Probes=0;
    for (int32 I=1;I<=Crowd;++I)
    {
        FMonsterThreatLedger Burst;
        auto* M=Units[I].Pawn;
        Burst.Record(M,Players[1],200.f);
        Burst.Challenger(M,Players[0],true,[&](APawn*,bool){ ++Probes; return true; });
    }
    Check(Probes==24,TEXT("128 simultaneous challengers limited to 24 expensive checks"));
    W->TimeSeconds+=.1;
    // No simulation tick. Measure the actual four-player knowledge service
    // in batches, with actor setup and damage outside the timed section.
    for (int32 I=1;I<=Crowd;++I)
    {
        auto& U=Units[I];
        U.AI->SetSharedEncounterTarget(Players[0]);
        for(int32 J=0;J<4;++J)U.Pawn->Combat->Threat.Record(U.Pawn,Players[J],float(10+(I+J)%4*45));
    }
    TArray<double> Samples;
    for (int32 K=0;K<68;++K)
    {
        W->TimeSeconds+=.1;
        const double Start=FPlatformTime::Seconds();
        for (int32 I=1;I<=Crowd;++I) Units[I].AI->UpdateKnowledge();
        const double Ms=(FPlatformTime::Seconds()-Start)*1000.;
        if(K>=4)Samples.Add(Ms);
    }
    int32 Switched=0;
    for (int32 I=1;I<=Crowd;++I) if (Units[I].AI->GetEncounterTarget()!=Players[0])++Switched;
    Check(Switched>0 && Switched<Crowd,TEXT("crowd makes independent choices"));
    Samples.Sort();
    UE_LOG(LogTemp,Display,TEXT("THREAT_RESULT passed=%d failed=%d players=%d hunters=%d changed=%d samples=%d p50_ms=%.4f p95_ms=%.4f max_ms=%.4f"),
        Passed,Failed,W->GetNumPlayerControllers(),Crowd,Switched,Samples.Num(),Samples[31],Samples[60],Samples.Last());
    return Failed ? 1 : 0;
}
