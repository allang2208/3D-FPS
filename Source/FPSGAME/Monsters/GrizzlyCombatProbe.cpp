#include "GrizzlyBearMonster.h"
#if WITH_EDITOR
#include "MonsterAIController.h"
#include "MonsterCharacterMovementComponent.h"
#include "QuadrupedAnimationTemplate.h"
#include "FPSCombatHealthComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Movement/EntityBodyContact.h"
#include "../Movement/PlayerKnockdownComponent.h"
#include "BrainComponent.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/LocalPlayer.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "Engine/World.h"
#include "GameFramework/WorldSettings.h"
#include "GameFramework/PlayerController.h"
#include "Misc/App.h"
#endif

bool AGrizzlyBearMonster::InspectGrizzlyAttacks()
{
#if WITH_EDITOR
    if(!IsRunningCommandlet())return false;
    using namespace GrizzlyTuning;
    TStrongObjectPtr<UGameInstance> GI(NewObject<UGameInstance>(GEngine));
    GI->InitializeStandalone(TEXT("GrizzlyCombatProbe"));
    UWorld* World=GI->GetWorld();
    if(!World){GI->Shutdown();return false;}
    const double SavedDelta=FApp::GetDeltaTime();
    FURL URL;
    URL.AddOption(TEXT("game=/Script/Engine.GameModeBase"));
    World->SetGameMode(URL);
    World->InitializeActorsForPlay(URL);
    if(auto* WS=World->GetWorldSettings()){WS->NotifyBeginPlay();WS->NotifyMatchStarted();}
    World->BeginPlay();
    bool Passed=true;
    auto Require=[&](bool Ok,const TCHAR* What)
    {
        if(!Ok)Passed=false;
        UE_LOG(LogTemp,Display,TEXT("GRIZZLY_PROBE %s %s"),Ok?TEXT("PASS"):TEXT("FAIL"),What);
    };
    auto TickOnce=[&](float Delta)
    {
        ++GFrameCounter;
        FApp::SetDeltaTime(Delta);
        World->Tick(LEVELTICK_All,Delta);
    };
    auto Block=[&](FVector Center,FVector Extent)
    {
        AActor* Box=World->SpawnActor<AActor>();
        auto* Shape=NewObject<UBoxComponent>(Box);
        Box->SetRootComponent(Shape);
        Box->AddInstanceComponent(Shape);
        Shape->SetMobility(EComponentMobility::Static);
        Shape->SetBoxExtent(Extent);
        Shape->SetCollisionProfileName(TEXT("BlockAll"));
        Shape->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
        Shape->SetWorldLocation(Center);
        Shape->RegisterComponent();
        return Box;
    };
    AActor* GroundBox=Block(FVector(0,0,-50),FVector(7500,4500,50));
    FActorSpawnParameters Spawn;
    Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Bear=World->SpawnActor<AGrizzlyBearMonster>(FVector(0,0,HalfHeight+2.5f),FRotator::ZeroRotator,Spawn);
    auto* Player=World->SpawnActor<AFPSGAMECharacter>(FVector(1120,0,98.5),FRotator(0,180,0),Spawn);
    auto* PC=World->SpawnActor<APlayerController>(FVector::ZeroVector,FRotator::ZeroRotator,Spawn);
    if(Bear && Player && PC)
    {
        // A controller without a ULocalPlayer may be treated as a guest
        // waiting for character data by the normal player damage gate.
        PC->SetPlayer(NewObject<ULocalPlayer>(GEngine));
        PC->Possess(Player);
        auto* AI=Cast<AMonsterAIController>(Bear->GetController());
        if(AI && AI->GetBrainComponent())AI->GetBrainComponent()->StopLogic(TEXT("GrizzlyCombatProbe"));
        auto* Vitals=Player->FindComponentByClass<UFPSCombatHealthComponent>();
        auto* Sub=World->GetSubsystem<UEntityContactSubsystem>();
        auto Reset=[&](float Range)
        {
            // Reset each independent trial to the real character's ceiling.
            // A knockdown refreshes equipment and reapplies that ceiling.
            if(Vitals)Vitals->Health=Vitals->MaxHealth;
            Bear->Enter(NAME_None);
            Bear->NextAttack=Bear->NextPounce=0.;
            Bear->Tracked=Player;
            Bear->GetCharacterMovement()->StopMovementImmediately();
            Bear->SetActorLocationAndRotation(FVector(0,0,HalfHeight+2.15),FRotator::ZeroRotator,false,nullptr,ETeleportType::TeleportPhysics);
            Player->SetActorLocation(FVector(Range,0,Player->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()+2.15),false,nullptr,ETeleportType::TeleportPhysics);
            for(ACharacter* C:{static_cast<ACharacter*>(Bear),static_cast<ACharacter*>(Player)})
            {
                auto* Move=C->GetCharacterMovement();
                Move->StopMovementImmediately();
                Move->SetMovementMode(MOVE_Walking);
                Move->bForceNextFloorCheck=true;
            }
            for(int I=0;I<3;++I)TickOnce(1.f/60.f);
        };
        Reset(1120.f);
        const auto& Agent=Bear->GetCharacterMovement()->GetNavAgentPropertiesRef();
        Require(Bear->Motions && Bear->GetMesh()->GetSkeletalMeshAsset() && Bear->GetMesh()->GetComponentScale().Equals(FVector(2),.001),
                TEXT("R7 mesh, action set and 2x transform"));
        Require(Agent.AgentRadius==125.f && Agent.AgentHeight==300.f && Bear->RunSpeed==1030.f,TEXT("wide stairs, nav agent and run speed"));
        Require(Sub && Sub->IsEntityRegistered(Bear) &&
                FMath::IsNearlyEqual(float(Sub->GetEnvelopeExtentAlongDir(Bear,FVector::ForwardVector)),BodyFront,1.f),
                TEXT("registered forward guard"));
        const float Stop=Bear->GetMonsterStopRange(), Start=Bear->Reach(Player,false), End=Bear->Reach(Player,true);
        UE_LOG(LogTemp,Display,TEXT("GRIZZLY_PROBE stop=%.1f start=%.1f contact=%.1f min=%.1f"),Stop,Start,End,Bear->Clearance(Player));
        Require(Stop>=Bear->Clearance(Player) && Stop<Start && Start<End,TEXT("safe stop inside attack range"));

        // Same target, full movement and animation clocks. Avoid testing player
        // damage repeatedly while measuring the travel curve.
        Player->SetCanBeDamaged(false);
        struct FTrial {float Range;int Hz;};
        for(const FTrial Case:{FTrial{865,15},FTrial{990,30},FTrial{1120,60},FTrial{1280,120},FTrial{1475,240},
            FTrial{1800,15},FTrial{2450,30},FTrial{3100,120},FTrial{3700,60}})
        {
            Reset(Case.Range);
            const float Dt=1.f/Case.Hz;
            bool Started=Bear->TryStartMonsterAttack(Player) && Bear->Clock.Action==
                (Case.Range>Handoff?TEXT("PounceRunIn"):TEXT("AttackPounce"));
            float Launch=-1,Landing=-1,Peak=0,MinGap=MAX_flt,Prev=0;
            for(int I=0;I<Case.Hz*5 && Bear->Attacking();++I)
            {
                TickOnce(Dt);
                const float X=Bear->GetActorLocation().X;
                Peak=FMath::Max(Peak,(X-Prev)*Case.Hz);
                Prev=X;
                if(Bear->LastFrame>=112.f && Launch<0)Launch=X;
                if(Bear->LastFrame>=140.f && Landing<0)Landing=X;
                MinGap=FMath::Min(MinGap,float(FVector::Dist2D(Player->GetActorLocation(),Bear->GetActorLocation())));
            }
            const bool Ok=Started && Launch>75.f && Landing-Launch>(Case.Range>1250.f?430.f:100.f)
                && Peak>1190.f && Peak<(Case.Range>Handoff?1645.f:1455.f)
                && Landing>=Case.Range-StandOff-50.f
                && MinGap>=StandOff-3.f && Bear->NextPounce>Bear->Now() && !Bear->Attacking();
            UE_LOG(LogTemp,Display,TEXT("GRIZZLY_PROBE %s range=%.0f hz=%d launch=%.1f land=%.1f total=%.1f peak=%.1f closest=%.1f"),
                Ok?TEXT("PASS"):TEXT("FAIL"),Case.Range,Case.Hz,Launch,Landing,Prev,Peak,MinGap);
            Passed&=Ok;
        }
        PC->SetControlRotation(FRotator(0,180,0));
        for(const int Hz:{15,30,120,240})
        {
            Reset(PounceMax);
            Player->GetCharacterMovement()->Velocity=FVector(Player->GetCharacterMovement()->GetMaxSpeed(),0,0);
            const bool Started=Bear->TryStartMonsterAttack(Player);
            float ContactGap=-1.f;
            for(int I=0;I<5*Hz && Bear->Attacking();++I)
            {
                Player->AddMovementInput(FVector::ForwardVector,1.f,true);
                TickOnce(1.f/Hz);
                if(Bear->LastFrame>=ImpactKey && ContactGap<0.f)
                    ContactGap=float(FVector::Dist2D(Bear->GetActorLocation(),Player->GetActorLocation()));
            }
            UE_LOG(LogTemp,Display,TEXT("GRIZZLY_RUSH hz=%d start=%.0f contactGap=%.1f advance=%.1f"),
                Hz,PounceMax,ContactGap,Bear->GetActorLocation().X);
            Require(Started && ContactGap>=StandOff-3.f && ContactGap<PawForward+Bear->PounceRadius &&
                Bear->GetActorLocation().X>3200.,TEXT("moving target reached at max range"));
        }
        Reset(PounceMax+2.f);
        Require(!Bear->CanMonsterAttack(Player),TEXT("reject outside maximum pounce range"));
        Reset(3350.f);
        auto* FarWall=Block(FVector(2320,0,242),FVector(18,390,242));
        Require(!Bear->TryStartMonsterAttack(Player),TEXT("long lane veto"));
        FarWall->Destroy();
        Reset(1130.f);
        auto* Wall=Block(FVector(445,0,242),FVector(18,390,242));
        Require(!Bear->TryStartMonsterAttack(Player),TEXT("solid wall veto"));
        Wall->Destroy();
        Reset(1080.f);
        const bool Armed=Bear->TryStartMonsterAttack(Player);
        auto* Obstacle=Block(FVector(312,0,242),FVector(18,390,242));
        for(int I=0;I<49;++I)TickOnce(1.f/60.f);
        Require(Armed && !Bear->Attacking() && Bear->GetActorLocation().X<205.,TEXT("obstruction during run cancels before takeoff"));
        Obstacle->Destroy();
        for(bool Close:{false,true})
        for(bool Wide:{false,true})
        {
            Reset(Close?BodyFront+PlayerRadius+13.f:Stop);
            Bear->bAlternate=Wide;
            const bool Started=Bear->TryStartMonsterAttack(Player);
            float Near=MAX_flt,EyeGap=MAX_flt;
            for(int I=0;I<220 && Bear->Attacking();++I)
            {
                TickOnce(1.f/60.f);
                if(Bear->LastFrame<24.f)continue;
                Near=FMath::Min(Near,float(FVector::Dist2D(Bear->GetActorLocation(),Player->GetActorLocation())));
                const FVector Snout=Bear->GetMesh()->GetSocketLocation(TEXT("head_03"));
                EyeGap=FMath::Min(EyeGap,float(FVector::Dist(Snout,Player->GetPawnViewLocation())));
            }
            UE_LOG(LogTemp,Display,TEXT("GRIZZLY_PROBE melee=%s minCenter=%.1f minSnoutBoneToEye=%.1f"),Wide?TEXT("Sweep"):TEXT("Triple"),Near,EyeGap);
            const float MinCenter=Close?BodyFront+PlayerRadius:StandOff;
            Require(Started && Near>=MinCenter-4.f && EyeGap>=(Close?65.f:120.f) && EyeGap<700.f,
                Close?TEXT("player-initiated close melee"):TEXT("approach stand-off"));
        }
        Player->SetCanBeDamaged(true);
        // Hold ordinary backward input from the edge of melee range. Keep
        // real movement acceleration, injury, knockback and regeneration active.
        for(int Hz:{30,60,120})
        for(bool Wide:{false,true})
        {
            Reset(Start-1.f);
            Bear->bAlternate=Wide;
            const bool Swing=Bear->TryStartMonsterAttack(Player);
            auto* Move=Player->GetCharacterMovement();
            const float BackSpeed=Move->GetMaxSpeed();
            Move->Velocity=FVector(BackSpeed,0,0);
            int32 Hits=0;
            float MinGap=MAX_flt,FirstGap=-1,FirstFrame=-1,FirstTravel=-1;
            for(int I=0;I<Hz*4 && Bear->Attacking();++I)
            {
                const float HP=Vitals?Vitals->Health:0.f;
                Player->AddMovementInput(FVector::ForwardVector,1.f,true);
                TickOnce(1.f/Hz);
                const float Gap=FVector::Dist2D(Player->GetActorLocation(),Bear->GetActorLocation());
                MinGap=FMath::Min(MinGap,Gap);
                if(Vitals && Vitals->Health<HP-.01f)
                {
                    if(!Hits)FirstFrame=Bear->LastFrame;
                    ++Hits;
                }
                if(FirstGap<0.f && Bear->LastFrame>=(Wide?51.f:40.f))
                {
                    FirstGap=Gap;
                    FirstTravel=Player->GetActorLocation().X-(Start-1.f);
                }
            }
            UE_LOG(LogTemp,Display,TEXT("GRIZZLY_RETREAT type=%s hz=%d speed=%.1f gap=%.1f back=%.1f closest=%.1f hitFrame=%.1f hits=%d advance=%.1f"),
                Wide?TEXT("Sweep"):TEXT("Triple"),Hz,BackSpeed,FirstGap,FirstTravel,MinGap,FirstFrame,Hits,Bear->GetActorLocation().X);
            const float Key=Wide?51.f:40.f;
            Require(Swing && FirstTravel>150.f && MinGap>=StandOff-3.f && FirstFrame>=Key && FirstFrame<Key+3.f &&
                Hits==(Wide?1:3),TEXT("normal backpedal catches each connected beat"));
        }
        Reset(Start+12.f);
        Require(!Bear->CanMonsterAttack(Player),TEXT("no melee start beyond entry range"));
        for(bool Wide:{false,true})
        {
            Reset(Start-1.f);
            Bear->bAlternate=Wide;
            const float Initial=Vitals?Vitals->Health:0.f;
            const bool Swing=Bear->TryStartMonsterAttack(Player);
            const float FirstKey=Wide?51.f:40.f;
            bool Early=false,HitAtContact=false;
            for(int I=0;I<220 && Bear->Attacking();++I)
            {
                TickOnce(1.f/60.f);
                if(!Vitals || Vitals->Health>=Initial || HitAtContact)continue;
                Early|=Bear->LastFrame<FirstKey;
                HitAtContact=Bear->LastFrame>=FirstKey && Bear->LastFrame<FirstKey+2.f;
            }
            Require(Swing && !Early && HitAtContact,Wide?TEXT("sweep connects at entry on authored frame"):
                TEXT("first claw connects at entry on authored frame"));
        }
        for(bool Retreat:{false,true})
        {
        if(Retreat)for(int I=0;I<365;++I)TickOnce(1.f/60.f);
        Reset(Retreat?3700.f:1120.f);
        if(Retreat)Player->GetCharacterMovement()->Velocity=FVector(Player->GetCharacterMovement()->GetMaxSpeed(),0,0);
        const float Before=Vitals?Vitals->Health:0.f;
        const bool Fired=Bear->TryStartMonsterAttack(Player);
        UE_LOG(LogTemp,Display,TEXT("GRIZZLY_PROBE live damage start=%d pcLocal=%d model=%d invulnerable=%d accepts=%d"),
            int32(Fired),int32(Player->IsLocallyControlled()),int32(ColdSteelAuthority::ForPawn(Player)!=nullptr),
            int32(Vitals && Vitals->IsInvulnerable()),int32(Player->CanBeDamaged()));
        // Natural regeneration can increase health between consecutive ticks.
        // Count losses and compare them with the exact impact interval.
        int32 Losses=0;
        float FlightHP=Before,LandHP=Before,DamageFrame=-1.f;
        bool Down=false,EarlyDown=false;
        for(int I=0;I<(Retreat?256:100);++I)
        {
            const float Prev=Vitals?Vitals->Health:0.f;
            if(Retreat && !Down)Player->AddMovementInput(FVector::ForwardVector,1.f,true);
            TickOnce(1.f/60.f);
            const float HP=Vitals?Vitals->Health:0.f;
            const bool Pinned=UPlayerKnockdownComponent::IsKnockedDownOrPending(Player);
            if(Bear->Attacking() && Bear->LastFrame<ImpactKey){FlightHP=HP;EarlyDown|=Pinned;}
            if(HP<Prev-.001f)
            {
                ++Losses;
                DamageFrame=Bear->LastFrame;
                LandHP=HP;
                Down=Pinned;
            }
        }
        UE_LOG(LogTemp,Display,TEXT("GRIZZLY_PROBE hp before=%.2f flight=%.2f land=%.2f frame=%.1f losses=%d down=%d earlyDown=%d"),
            Before,FlightHP,LandHP,DamageFrame,Losses,int32(Down),int32(EarlyDown));
        Require(Fired && Vitals && FlightHP>=Before && Losses==1 && DamageFrame>=ImpactKey &&
            DamageFrame<ImpactKey+3.01f && LandHP<FlightHP && Down && !EarlyDown,
            TEXT("one landing AoE with knockdown and no windup damage"));
        if(Retreat)
        {
            UE_LOG(LogTemp,Display,TEXT("GRIZZLY_RUSH advance=%.2f player=%.2f"),Bear->GetActorLocation().X,Player->GetActorLocation().X);
            Require(Bear->GetActorLocation().X>3200. && Player->GetActorLocation().X>4200.,TEXT("37m start vs backing target"));
        }
        }
    }
    else Require(false,TEXT("transient actors"));
    if(IsValid(PC))PC->UnPossess();
    if(IsValid(Bear))Bear->Destroy();
    if(IsValid(Player))Player->Destroy();
    if(IsValid(PC))PC->Destroy();
    GroundBox->Destroy();
    if(World->HasBegunPlay())World->EndPlay(EEndPlayReason::Quit);
    GI->Shutdown();
    GEngine->DestroyWorldContext(World);
    World->DestroyWorld(false);
    GI.Reset();
    FApp::SetDeltaTime(SavedDelta);
    UE_LOG(LogTemp,Display,TEXT("GRIZZLY_PROBE COMPLETE %s"),Passed?TEXT("PASS"):TEXT("FAIL"));
    return Passed;
#else
    return false;
#endif
}
