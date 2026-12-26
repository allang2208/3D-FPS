#include "PriestessGuardAuditCommandlet.h"
#include "PriestessGuardLord.h"
#include "MonsterAIController.h"
#include "MonsterTargeting.h"
#include "BrainComponent.h"
#include "BehaviorTree/BlackboardComponent.h"
#include "FPSCombatHealthComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Movement/FPSCharacterMovementComponent.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Movement/PlayerKnockdownComponent.h"
#include "Components/BoxComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/WorldSettings.h"
#include "Misc/App.h"
#include "Misc/ScopeExit.h"

// -run=PriestessGuardAudit -Backpedal [-Quick] -nullrhi
// No map, viewport, saved game or direct attack calls. World ticks drive BT, movement and damage.
int32 UPriestessGuardAuditCommandlet::Backpedal(const FString& Params)
{
    using M = EPriestessMotion;
    const auto Settings = UWorld::InitializationValues().AllowAudioPlayback(false).CreatePhysicsScene(true)
        .RequiresHitProxies(false).CreateNavigation(false).CreateAISystem(true).ShouldSimulatePhysics(false).SetTransactional(false);
    UWorld* World = UWorld::CreateWorld(EWorldType::Game,false,TEXT("GuardBackpedal"),nullptr,true,ERHIFeatureLevel::Num,&Settings);
    if (!World) return 2;
    FWorldContext& Context = GEngine->CreateNewWorldContext(EWorldType::Game);
    Context.OwningGameInstance = NewObject<UGameInstance>(GEngine);
    World->SetGameInstance(Context.OwningGameInstance);
    Context.SetCurrentWorld(World);
    ON_SCOPE_EXIT
    {
        World->EndPlay(EEndPlayReason::Quit);
        World->DestroyWorld(false);
        GEngine->DestroyWorldContext(World);
    };
    FURL URL;
    URL.AddOption(TEXT("game=/Script/Engine.GameModeBase"));
    World->GetWorldSettings()->DefaultGameMode = AGameModeBase::StaticClass();
    if (!World->SetGameMode(URL)) return 2;
    World->InitializeActorsForPlay(URL);
    World->GetWorldSettings()->NotifyBeginPlay();
    World->BeginPlay();
    World->SetShouldTick(true);
    AActor* Base = World->SpawnActor<AActor>();
    auto* Floor = NewObject<UBoxComponent>(Base);
    Base->SetRootComponent(Floor);
    Base->AddInstanceComponent(Floor);
    Floor->SetMobility(EComponentMobility::Static);
    Floor->SetBoxExtent(FVector(30000,3000,50));
    Floor->SetCollisionProfileName(TEXT("BlockAll"));
    Floor->SetWorldLocation(FVector(0,0,-50));
    Floor->RegisterComponent();
    FActorSpawnParameters SP;
    SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    const bool Quick = FParse::Param(*Params,TEXT("Quick"));
    const auto Tick = [&](float Dt)
    {
        ++GFrameCounter;
        FApp::SetDeltaTime(Dt);
        World->Tick(LEVELTICK_All,Dt);
    };
    const auto Name = [](M Motion)
    {
        switch (Motion)
        {
        case M::Thrust: return TEXT("thrust");
        case M::Sweep: return TEXT("sweep");
        case M::Chop: return TEXT("chop");
        case M::ChargeThrust: return TEXT("charge");
        case M::Whirlwind: return TEXT("spin");
        default: return TEXT("free");
        }
    };
    int32 Cases=0, Invalid=0, Misses=0;
    const auto Run = [&](M Only,int32 Start,int32 Rate)
    {
        const bool Free = Only==M::Idle;
        const float Dt = 1.f/Rate;
        const int32 Id = ++Cases;
        auto* Player = World->SpawnActor<AFPSGAMECharacter>(FVector(Start,0,98.2),FRotator(0,180,0),SP);
        auto* PC = World->SpawnActor<APlayerController>(FVector::ZeroVector,FRotator(0,180,0),SP);
        if (!Player || !PC) return false;
        // Normal guest damage requires a player state and an accepted combat sheet.
        // Both this empty template and its non-persistent copy live only in this world.
        auto* PS=World->SpawnActor<AColdSteelPlayerState>();
        auto* Sheet=NewObject<UColdSteelStatusModel>(World->GetGameInstance());
        PS->ShadowModel=Sheet->CreateEquipmentModel(FColdSteelProfile{});
        if (!PS->ShadowModel) return false;
        PS->SetOwner(PC);
        PC->SetPlayerState(PS);
        PC->Possess(Player);
        Player->SetPlayerState(PS);
        Player->NetShadowProfile=PS->ShadowModel;
        PC->SetControlRotation(FRotator(0,180,0));
        auto* Health = Player->FindComponentByClass<UFPSCombatHealthComponent>();
        if (!Health || PC->GetPawn()!=Player) return false;
        Health->MaxHealth=Health->Health=10000.f;
        auto* Move = CastChecked<UFPSCharacterMovementComponent>(Player->GetCharacterMovement());
        Move->SetMovementMode(MOVE_Walking);
        Move->bForceNextFloorCheck=true;
        // A headless controller has no local viewport or client sending moves.
        // Feed the normal server movement path a held back key, no sprint flags.
        const auto Walk = [&]()
        {
            const FVector Accel = UPlayerKnockdownComponent::IsKnockedDownOrPending(Player)
                ? FVector::ZeroVector : FVector::ForwardVector*Move->GetMaxAcceleration();
            Move->MoveAutonomous(World->GetTimeSeconds()+Dt,Dt,0,Accel);
            Tick(Dt);
        };
        for (int32 I=0; I<Rate/2; ++I)
        {
            Walk();
        }
        const float Speed = Player->GetVelocity().X;
        const FVector Origin = Player->GetActorLocation()-FVector(Start,0,0);
        auto* Guard = World->SpawnActor<APriestessGuardLord>(FVector(Origin.X,Origin.Y,94.2),FRotator::ZeroRotator,SP);
        if (!Guard) return false;
        Guard->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
        if (!Guard->GetController()) Guard->SpawnDefaultController();
        auto* AI = Cast<AMonsterAIController>(Guard->GetController());
        if (!AI || !AI->GetBlackboardComponent()) return false;
        if (Free) Guard->LeashRange=24000.f; // Keep the long lane inside the encounter.
        else
        {
            constexpr double Locked = 1.e8;
            if (Only!=M::Thrust) Guard->ThrustReady=Locked;
            if (Only!=M::Sweep) Guard->SweepReady=Locked;
            if (Only!=M::Chop) Guard->ChopReady=Locked;
            if (Only!=M::ChargeThrust) Guard->ChargeReady=Locked;
            if (Only!=M::Whirlwind) Guard->SpinReady=Locked;
        }
        AI->SetEncounterTarget(Player);
        TArray<APawn*> Victims;
        MonsterTargeting::GatherAreaOpponents(World,Player->GetActorLocation(),200.f,Victims);
        if (!Victims.Contains(Player)) return false;
        if (Id==1 || Quick)
            UE_LOG(LogTemp,Display,TEXT("PG_SETUP time=%.3f paused=%d begun=%d actor=%d local=%d mode=%d tick=%d registered=%d input=%.2f accel=%.1f max=%.2f hp=%.1f living=%d guardTick=%d sight=%d z=%.1f"),
                World->GetTimeSeconds(),int32(World->IsPaused()),int32(World->GetBegunPlay()),int32(Player->HasActorBegunPlay()),
                int32(Player->IsLocallyControlled()),int32(Move->MovementMode),int32(Move->IsComponentTickEnabled()),
                int32(Move->PrimaryComponentTick.IsTickFunctionRegistered()),Player->GetPendingMovementInputVector().X,
                Move->GetCurrentAcceleration().X,Move->GetMaxSpeed(),Health->Health,int32(MonsterTargeting::IsLivingOpponent(Player)),
                int32(Guard->IsActorTickEnabled()),int32(Guard->HasMonsterCloseSight(Player)),Player->GetActorLocation().Z);
        int32 Casts=0, Landed=0, Impacts=0, Down=0;
        float At=0, Launch=0, LaunchSpeed=0, First=-1, Contact=-1, Loss=0, PeakRun=0;
        bool KD=false, Touch=false;
        int32 HitsInCast=0;
        uint16 Serial=0;
        M Active=M::Idle;
        const auto Finish = [&]()
        {
            if (Active==M::Idle) return;
            Landed+=HitsInCast>0;
            Misses+=HitsInCast==0;
            Down+=KD;
            UE_LOG(LogTemp,Display,TEXT("PG_CAST id=%d mode=%s hz=%d start=%d skill=%s at=%.3f gap=%.2f speed=%.2f contact=%.3f hits=%d loss=%.2f down=%d touched=%d"),
                Id,Name(Only),Rate,Start,Name(Active),At,Launch,LaunchSpeed,Contact,HitsInCast,Loss,int32(KD),int32(Touch));
            Active=M::Idle;
        };
        int32 I=0;
        for (; I<Rate*(Free?34:8); ++I)
        {
            if (Free && I>=30*Rate && Active==M::Idle) break;
            const float Before=Health->Health;
            const bool WasDown=UPlayerKnockdownComponent::IsKnockedDownOrPending(Player);
            Walk();
            const float Time=(I+1)*Dt;
            const auto& A=Guard->CurrentAction();
            const float Gap=FVector::Dist2D(Guard->GetActorLocation(),Player->GetActorLocation());
            PeakRun=FMath::Max(PeakRun,float(Guard->GetVelocity().Size2D()));
            if (Active!=M::Idle && A.Serial!=Serial)
            {
                Finish();
                if (!Free) break;
            }
            if (Active==M::Idle && A.Motion>=M::Thrust && A.Motion<=M::Whirlwind)
            {
                Serial=A.Serial;
                Active=A.Motion;
                ++Casts;
                At=Time;
                Launch=Gap;
                LaunchSpeed=Player->GetVelocity().X;
                HitsInCast=0;
                Contact=-1;
                KD=false;
                Touch=false;
                Loss=0;
            }
            if (Active!=M::Idle) Touch|=Guard->HitVictims.Contains(Player);
            if (Active!=M::Idle && Before>Health->Health)
            {
                if (First<0) First=Time;
                if (Contact<0) Contact=Time;
                ++HitsInCast;
                ++Impacts;
                Loss+=Before-Health->Health;
                KD|=!WasDown && UPlayerKnockdownComponent::IsKnockedDownOrPending(Player);
            }
            if (Quick && I%Rate==0)
            {
                if (I==Rate)
                    UE_LOG(LogTemp,Display,TEXT("PG_NAV brain=%d visible=%d straight=%d local=%d travel=%d z=%.1f"),
                        int32(AI->GetBrainComponent() && AI->GetBrainComponent()->IsRunning()),
                        int32(AI->GetBlackboardComponent()->GetValueAsBool(TEXT("Visible"))),int32(Guard->bStraightApproach),
                        int32(Guard->IsLocallyControlled()),int32(Guard->bTravelRequested),Guard->GetActorLocation().Z);
                UE_LOG(LogTemp,Display,TEXT("PG_STEP t=%.2f gap=%.1f guard=%.1f target=%.1f speed=%.1f aim=%d state=%d hp=%.1f"),
                    Time,Gap,Guard->GetActorLocation().X,Player->GetActorLocation().X,Player->GetVelocity().X,
                    int32(Guard->PursuitTarget.Get()==Player),int32(A.Motion),Health->Health);
            }
        }
        Finish();
        const bool Valid=FMath::IsNearlyEqual(Speed,337.5f,1.f) && Casts>0 && (Free || FMath::IsNearlyEqual(LaunchSpeed,Speed,1.f));
        Invalid+=!Valid;
        UE_LOG(LogTemp,Display,TEXT("PG_CASE id=%d mode=%s hz=%d start=%d speed=%.2f run=%.2f casts=%d landed=%d hits=%d down=%d first=%.3f endgap=%.1f valid=%d"),
            Id,Name(Only),Rate,Start,Speed,PeakRun,Casts,Landed,Impacts,Down,First,
            FVector::Dist2D(Guard->GetActorLocation(),Player->GetActorLocation()),int32(Valid));
        AI->SetDecisionEnabled(false);
        Guard->Destroy();
        if (IsValid(AI)) AI->Destroy();
        PC->UnPossess();
        Player->Destroy();
        PC->Destroy();
        if (IsValid(PS)) PS->Destroy();
        Tick(Dt);
        return true;
    };
    for (int32 Rate : {60,30,20})
    {
        for (M Only : {M::Thrust,M::Sweep,M::Chop,M::Whirlwind,M::ChargeThrust,M::Idle})
        {
            for (int32 Start : {150,180,220,260,350,450,525,600,775,1000,1400})
            {
                if (Quick && Start!=1000) continue;
                if (Only==M::ChargeThrust && Start<435) continue;
                if (Only==M::Idle && Start!=260 && Start!=600 && Start!=1000 && Start!=1400) continue;
                if (!Run(Only,Start,Rate) || (!Quick && Cases==1 && Invalid>0))
                {
                    UE_LOG(LogTemp,Error,TEXT("PG_TOTAL fixture failure id=%d"),Cases);
                    return 2;
                }
            }
        }
        if (Quick) break;
    }
    UE_LOG(LogTemp,Display,TEXT("PG_TOTAL cases=%d invalid=%d misses=%d"),Cases,Invalid,Misses);
    return Invalid ? 1 : 0;
}
