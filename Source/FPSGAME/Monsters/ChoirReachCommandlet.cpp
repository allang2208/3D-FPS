#include "ChoirReachCommandlet.h"

#include "AbyssalChoirMatriarch.h"
#include "MonsterAIController.h"
#include "MonsterCombatComponent.h"
#include "MonsterTargeting.h"
#include "Animation/AnimSequence.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/DamageType.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/WorldSettings.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/ScopeExit.h"
#if WITH_EDITOR
#include "ScorchedFireMage.h"
#include "PavelCrystalNovaFX.h"
#include "../Combat/CombatStatusFormula.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/StatusEffectsComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#endif

void UChoirReachCommandlet::RecordDamage(AActor*,float Damage,const UDamageType*,AController*,AActor*)
{
    ++Hits;
    Total+=Damage;
}

int32 UChoirReachCommandlet::Main(const FString& Params)
{
    if (FParse::Param(*Params,TEXT("BossAssets"))) return ReadBossAssets();
    const auto Settings=UWorld::InitializationValues().AllowAudioPlayback(false).CreatePhysicsScene(true)
        .RequiresHitProxies(false).CreateNavigation(false).CreateAISystem(true).ShouldSimulatePhysics(false).SetTransactional(false);
    auto* World=UWorld::CreateWorld(EWorldType::Game,false,TEXT("ChoirReach"),nullptr,true,ERHIFeatureLevel::Num,&Settings);
    if (!World) return 2;
    auto& Context=GEngine->CreateNewWorldContext(EWorldType::Game);
    Context.OwningGameInstance=NewObject<UGameInstance>(GEngine);
    World->SetGameInstance(Context.OwningGameInstance);
    Context.SetCurrentWorld(World);
    ON_SCOPE_EXIT { World->DestroyWorld(false); GEngine->DestroyWorldContext(World); };

    // APawn::ShouldTakeDamage needs an authority GameMode even in a transient
    // world. Use the engine base mode, without project map, BT or save startup.
    World->GetWorldSettings()->DefaultGameMode=AGameModeBase::StaticClass();
    FURL URL;
    URL.AddOption(TEXT("game=/Script/Engine.GameModeBase"));
    if (!World->SetGameMode(URL)) return 2;
    FActorSpawnParameters Spawn;
    Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Bat=World->SpawnActor<AAbyssalChoirMatriarch>(AAbyssalChoirMatriarch::StaticClass(),FVector(0,0,225),FRotator::ZeroRotator,Spawn);
    auto* Target=World->SpawnActor<ACharacter>(ACharacter::StaticClass(),FVector(400,0,96),FRotator::ZeroRotator,Spawn);
    auto* AI=World->SpawnActor<AMonsterAIController>();
    if (!Bat || !Target || !AI) return 2;
    Bat->AutoPossessAI=EAutoPossessAI::Disabled;
#if WITH_EDITOR
    AScorchedFireMage* Mage=nullptr;
    if (FParse::Param(*Params,TEXT("BossCases")))
    {
        Mage=World->SpawnActor<AScorchedFireMage>(AScorchedFireMage::StaticClass(),FVector(-4000,0,102),FRotator::ZeroRotator,Spawn);
        if (!Mage) return 2;
        Mage->AutoPossessAI=EAutoPossessAI::Disabled;
    }
#endif
    Target->GetCapsuleComponent()->SetCapsuleSize(42.f,96.f);
    Target->Tags.Add(TEXT("PlayerAlly"));
    Target->Tags.Add(TEXT("KnockbackImmune"));
    World->InitializeActorsForPlay(URL);
    if (!Target->HasActorBegunPlay()) Target->DispatchBeginPlay();
    if (!MonsterTargeting::IsLivingOpponent(Target)) return 2;
    Target->OnTakeAnyDamage.AddDynamic(this,&UChoirReachCommandlet::RecordDamage);
    Target->SetCanBeDamaged(true);
    AI->SetPawn(Bat);
    Bat->SetController(AI);
    Bat->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
    Bat->bAwake=true;
    for (const TCHAR* Key : {TEXT("Bite_V3"),TEXT("Rake_V4"),TEXT("RakeRight_V4"),TEXT("Sonic_V1"),TEXT("WingVolley_V3")})
    {
        const FString Path=FString::Printf(TEXT("/Game/Monsters/MineZombies/AbyssalChoirMatriarch/Animations/A_Choir_%s.A_Choir_%s"),Key,Key);
        auto* Clip=LoadObject<UAnimSequence>(nullptr,*Path);
        if (!Clip) { UE_LOG(LogTemp,Error,TEXT("[ChoirReach] Missing %s"),Key); return 2; }
        Bat->Clips.Add(FName(Key),Clip);
    }
    using E=EChoirAction;
    auto* Combat=Bat->Combat.Get();
    int32 Passed=0,Failed=0;
    const auto Check=[&](bool bOK,const TCHAR* Name)
    {
        bOK?++Passed:++Failed;
        UE_LOG(LogTemp,Display,TEXT("[ChoirReach] %s %s (hits=%d total=%.1f)"),bOK?TEXT("PASS"):TEXT("FAIL"),Name,Hits,Total);
    };
    UGameplayStatics::ApplyDamage(Target,1.f,AI,Bat,UDamageType::StaticClass());
    Check(Hits==1 && Total==1.f && Bat->GetController()==AI && AI->bDecisionEnabled,TEXT("fixture receives authority damage"));
    const auto Place=[&](double X,double Y=0.,double Height=0.)
    {
        Target->SetActorLocation(FVector(X,Y,96.+Height));
    };
    const auto Reset=[&](double X,double Y=0.)
    {
        Bat->Enter(E::Free);
        Bat->Health=Bat->MaxHealth;
        Bat->NextAttack=Bat->NextRake=Bat->NextVolley=Bat->NextCall=Bat->Now();
        Bat->SetActorRotation(FRotator::ZeroRotator);
        Bat->SetLocomotion(false,false);
        Bat->bLastRakeWasRight=true;
        Place(X,Y);
        Hits=0;
        Total=0.f;
    };
    const auto Starts=[&](E Action)
    {
        return Combat->CanAttack(Target) && Combat->TryAttack(Target) && Bat->Clock.Action==Action;
    };
    const double Later=Bat->Now()+60.;
    float Stop=0.f;
    Reset(470);
    Check(Starts(E::Bite),TEXT("470 bite starts at limit"));
    Check(!Combat->TryAttack(Target),TEXT("active attack excludes another action"));
    Bat->TickAuthority(.32f,.32f);
    Check(Hits==0,TEXT("no bite before contact"));
    Place(510);
    Bat->TickAuthority(.34f,.02f);
    Bat->TickAuthority(.50f,.16f);
    Check(Hits==1 && Total==Bat->BiteDamage,TEXT("510 bite contact exactly once across frame 20"));
    Reset(470);
    const bool Bite=Starts(E::Bite);
    Place(511);
    Bat->TickAuthority(.4f,.4f);
    Check(Bite && !Hits,TEXT("511 retreat evades bite"));
    Reset(471);
    Check(Starts(E::Rake),TEXT("471 outside bite hands off to sweep"));
    Reset(530);
    Check(Starts(E::Rake),TEXT("530 sweep beats both ranged attacks"));
    Place(570);
    Bat->TickAuthority(.41f,.41f);
    Check(!Hits,TEXT("no sweep before contact"));
    Bat->TickAuthority(.43f,.02f);
    Bat->TickAuthority(.56f,.13f);
    Check(Hits==1 && Total==Bat->RakeDamage,TEXT("570 sweep contact exactly once across frame 25"));
    Bat->TickAuthority(1.2f,.64f);
    Place(470);
    Check(!Combat->CanAttack(Target),TEXT("recovery keeps global attack interval"));
    Bat->NextAttack=Bat->Now();
    Check(Starts(E::Bite),TEXT("sweep cooldown leaves bite ready"));
    Reset(520,-60);
    Check(Starts(E::Rake),TEXT("left target selects left wing"));
    Reset(520,60);
    const bool Right=Starts(E::RakeRight);
    Place(571);
    Bat->TickAuthority(.45f,.45f);
    Check(Right && !Hits,TEXT("right wing selected and 571 evades"));
    Reset(530);
    Bat->bLastRakeWasRight=false;
    Check(Starts(E::RakeRight),TEXT("centreline alternates wings"));
    Place(570);
    Bat->TickAuthority(.45f,.45f);
    Check(Hits==1 && Total==Bat->RakeDamage,TEXT("right wing uses same 570 limit"));
    Reset(350);
    Bat->Health=Bat->MaxHealth*.74f;
    Check(Starts(E::Rake),TEXT("low health retains close sweep preference"));
    Reset(350);
    Bat->NextAttack=Bat->Now()-2.1;
    Check(Starts(E::Rake),TEXT("long idle retains close sweep preference"));
    Reset(531);
    Check(Starts(E::WingVolley),TEXT("531 switches to volley"));
    Reset(471);
    Bat->NextRake=Later;
    Check(Starts(E::WingVolley),TEXT("471 while sweep cools switches to volley"));
    Reset(490);
    Bat->NextVolley=Bat->NextRake=Later;
    Check(!Combat->CanAttack(Target) && !Bat->ShouldHoldForMelee(Target,Stop) && Stop==440.f,
        TEXT("490 with sweep and volley cooling pursues bite instead of waiting"));
    Place(500);
    Check(Starts(E::Sonic),TEXT("500 sonic minimum when sweep and volley unavailable"));
    Reset(1500);
    Check(Starts(E::WingVolley),TEXT("1500 volley maximum"));
    Bat->TickAuthority(1.13f,1.13f);
    Check(Hits==1 && Total==Bat->VolleyDamage,TEXT("1500 volley swept contact"));
#if WITH_EDITOR
    if (FParse::Param(*Params,TEXT("BossCases")))
    {
        const auto Effects=UStatusEffectsComponent::GetOrCreate(Target)->Snapshot();
        Check(Effects.ContainsByPredicate([](const FStatusEffectView& V){return V.Type==TEXT("bleed") && V.Stacks==5;}),
            TEXT("volley applies exactly five bleed stacks"));
    }
#endif
    Reset(1500);
    const bool Volley=Starts(E::WingVolley);
    Place(1501);
    Bat->TickAuthority(1.13f,1.13f);
    Check(Volley && !Hits,TEXT("1501 outside volley contact"));
    Reset(1501);
    Check(Starts(E::Sonic),TEXT("1501 switches to sonic"));
    Reset(2782);
    Check(Starts(E::Sonic),TEXT("2782 sonic maximum from 282 lip offset"));
    Bat->TickAuthority(2.9f,2.9f);
    Check(Hits==3 && FMath::IsNearlyEqual(Total,3.f*Bat->SonicDamage),TEXT("three sonic waves reach 2500 from mouth"));
    Reset(2782);
    const bool Sonic=Starts(E::Sonic);
    Place(2783);
    Bat->TickAuthority(2.9f,2.9f);
    Check(Sonic && !Hits,TEXT("2783 outside sonic contact"));
    Reset(1000);
    const bool Fan=Starts(E::WingVolley);
    Bat->TickAuthority(.51f,.51f);
    Place(460,890);
    Bat->TickAuthority(1.13f,.62f);
    Check(Fan && !Hits,TEXT("volley sidestep beyond locked 60 degree half angle"));
    Reset(1000);
    const bool FanEdge=Starts(E::WingVolley);
    Bat->TickAuthority(.51f,.51f);
    Place(520,850);
    Bat->TickAuthority(1.13f,.62f);
    Check(FanEdge && Hits==1,TEXT("volley inside locked 60 degree half angle"));
    Reset(2000);
    const bool Cone=Starts(E::Sonic);
    Bat->TickAuthority(.85f,.85f);
    Place(1782,1000);
    Bat->TickAuthority(2.9f,2.05f);
    Check(Cone && !Hits,TEXT("sonic sidestep beyond locked 33 degree half angle"));
    Reset(2000);
    const bool Pulse=Starts(E::Sonic);
    Bat->TickAuthority(1.35f,1.35f);
    Place(310);
    Bat->TickAuthority(1.40f,.05f);
    Check(Pulse && !Hits,TEXT("entering mouth after first crest cannot take stale damage"));
    Bat->TickAuthority(1.50f,.10f);
    Check(Pulse && Hits==1 && Total==Bat->SonicDamage,TEXT("next crest still reaches mouth exactly once"));
    Reset(1000);
    Bat->NextCall=Later;
    Place(1000,0,220);
    Check(!Combat->CanAttack(Target),TEXT("volley cannot start above 185 cm flight band"));
    Place(1000,0,219);
    const bool HighVolley=Starts(E::WingVolley);
    Bat->TickAuthority(1.13f,1.13f);
    Check(HighVolley && Hits==1,TEXT("volley flight height boundary connects"));
    Reset(2000);
    Place(2000,0,252);
    Check(!Combat->CanAttack(Target),TEXT("call cannot start above 200 cm flight band"));
    Place(2000,0,251);
    const bool HighCall=Starts(E::Sonic);
    Bat->TickAuthority(2.90f,2.90f);
    Check(HighCall && Hits==3,TEXT("sonic flight height boundary connects"));
    Reset(2000);
    Bat->NextCall=Later;
    Check(!Combat->CanAttack(Target) && !Bat->ShouldHoldForMelee(Target,Stop),TEXT("sonic cooldown at 20 m resumes pursuit"));
    Reset(2783);
    Check(!Combat->CanAttack(Target),TEXT("2783 outside every start"));
    Reset(500);
    Check(Combat->StopRange()==500.f && Bat->ShouldHoldForMelee(Target,Stop),TEXT("sweep-ready stop 500"));
    Bat->NextRake=Later;
    Check(Combat->StopRange()==440.f && !Bat->ShouldHoldForMelee(Target,Stop),TEXT("bite-only stop 440"));
    Bat->NextAttack=Later;
    Place(475);
    Check(Bat->ShouldHoldForMelee(Target,Stop) && Stop==445.f,TEXT("stationary cooldown holds 30 extra cm"));
    Bat->NextAttack=Bat->Now();
    Check(!Bat->ShouldHoldForMelee(Target,Stop),TEXT("no cooldown cushion once ready"));
    Reset(435);
    Place(435,0,145);
    Check(Bat->ShouldHoldForMelee(Target,Stop) && Combat->CanAttack(Target),TEXT("145 ramp agrees on hold and strike"));
    Place(435,0,146);
    Check(!Bat->ShouldHoldForMelee(Target,Stop) && !Combat->CanAttack(Target),TEXT("146 ramp rejects hold and strike"));
    Reset(-400);
    Check(!Combat->CanAttack(Target),TEXT("no rear start"));
    Reset(295,350);
    const bool Edge=Starts(E::Bite);
    Bat->TickAuthority(.34f,.34f);
    Check(Edge && Hits==1,TEXT("bite turns before lock at start cone edge"));
    Reset(450);
    const bool Locked=Starts(E::Bite);
    Bat->TickAuthority(.21f,.21f);
    Place(0,450);
    Bat->TickAuthority(.34f,.13f);
    Check(Locked && !Hits,TEXT("sidestep after lock evades bite"));
    Reset(400);
    Bat->GetCharacterMovement()->SetMovementMode(MOVE_Falling);
    Check(!Combat->CanAttack(Target),TEXT("falling blocks attack"));
    Bat->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
    Bat->Enter(E::Stun);
    Check(!Combat->CanAttack(Target),TEXT("stun blocks attack"));
    Reset(500);
    const bool Interrupted=Starts(E::Rake);
    Bat->Enter(E::Stagger,.75f);
    Bat->TickAuthority(.5f,.5f);
    Check(Interrupted && !Hits && !Combat->CanAttack(Target),TEXT("stagger interrupts before sweep contact"));
    Reset(490);
    const bool Sweep=Starts(E::Rake);
    Place(490,0,146);
    Bat->TickAuthority(.44f,.44f);
    Check(Sweep && !Hits,TEXT("146 foot delta evades at contact"));
    Reset(430);
    const bool BeforeCover=Starts(E::Bite);
    auto* Wall=World->SpawnActor<AActor>();
    auto* Box=NewObject<UBoxComponent>(Wall);
    Wall->SetRootComponent(Box);
    Box->SetBoxExtent(FVector(8,200,350));
    Box->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Box->SetCollisionResponseToAllChannels(ECR_Block);
    Box->RegisterComponent();
    Wall->SetActorLocation(FVector(305,0,130));
    Bat->TickAuthority(.34f,.34f);
    Check(BeforeCover && !Hits,TEXT("cover after launch blocks contact"));
    Reset(430);
    Check(!Combat->CanAttack(Target) && !Bat->ShouldHoldForMelee(Target,Stop),TEXT("solid cover blocks bite and melee hold"));
    Place(530);
    Check(!Combat->CanAttack(Target),TEXT("cover blocks sweep"));
    Place(1100);
    Check(!Combat->CanAttack(Target),TEXT("cover blocks volley"));
    Place(2200);
    Check(!Combat->CanAttack(Target),TEXT("cover blocks sonic"));
#if WITH_EDITOR
    if (FParse::Param(*Params,TEXT("BossCases")))
    {
        // Exercise the real RepNotify handlers with skipped intermediate states.
        // This does not open sockets or simulate packet transport.
        Box->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Reset(450);
        Bat->SetRole(ROLE_SimulatedProxy);
        const float Before=Bat->Health;
        Check(!Combat->TryAttack(Target) && Bat->TakeDamage(100.f,FDamageEvent(),nullptr,Target)==0.f &&
            Bat->Health==Before,TEXT("proxy cannot attack or mutate Choir health"));
        Bat->Clock.Action=E::WingVolley;
        Bat->Clock.Serial=200;
        Bat->OnRep_Clock();
        Bat->ShardLimits.Init(333.f,40);
        Bat->Clock.bAimLocked=true;
        Bat->OnRep_Clock();
        Check(Bat->ShardLimits.Num()==40,TEXT("same volley serial retains traced lanes"));
        Bat->Clock.Serial=204;
        Bat->OnRep_Clock();
        Check(Bat->ShardLimits.IsEmpty(),TEXT("relevance gap discards stale volley lanes"));
        Bat->Clock.Action=E::Sonic;
        Bat->Clock.Serial=206;
        Bat->OnRep_Clock();
        Bat->bVoiceStarted=true;
        Bat->OnRep_Clock();
        Check(Bat->bVoiceStarted,TEXT("same call serial preserves voice"));
        Bat->Clock.Serial=211;
        Bat->OnRep_Clock();
        Check(!Bat->bVoiceStarted,TEXT("relevance gap rearms call voice"));
        Bat->SetRole(ROLE_Authority);
        Bat->SetActorLocation(FVector(-2000,0,225));

        Mage->SetActorLocation(FVector(0,0,102));
        Mage->Sheet=NewObject<UColdSteelStatusModel>(World->GetGameInstance());
        Mage->MaxHealth=Mage->Health=4000.f;
        Mage->CurrentShield=0.f;
        Mage->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
        const FVector Start=Mage->GetActorLocation();
        Target->SetActorLocation(Start+FVector(7500,0,0));
        const auto HitMage=[&](){return Mage->TakeDamage(100000.f,FDamageEvent(),nullptr,Target);};
        for (int32 Phase=1;Phase<=3;++Phase)
        {
            Hits=0; Total=0.f;
            const float Accepted=HitMage();
            Check(Accepted==1000.f && Mage->Health==4000.f-Phase*1000.f && Mage->IsCastingNova() &&
                Mage->bNovaProtected && Mage->Motion.Windup==5.f && Mage->NovaPhasesReached==Phase,
                *FString::Printf(TEXT("phase %d blocks overkill and starts 5 second cast"),Phase));
            Mage->Status->AddStun(2.f);
            Mage->LaunchCharacter(FVector(900,0,120),true,true);
            Mage->AddActorWorldOffset(FVector(125,0,0),false);
            Check(HitMage()==0.f && !Mage->CanBeDamaged() && Mage->Status->IsImmune() && !Mage->Status->IsStunned() &&
                Mage->GetActorLocation().Equals(Start) && Mage->GetCharacterMovement()->MovementMode==MOVE_None &&
                Mage->ActorHasTag(TEXT("KnockbackImmune")) && Mage->IsCastingNova(),
                *FString::Printf(TEXT("phase %d rejects damage stun launch and direct move"),Phase));
            if (Phase==2) Box->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
            if (Phase==3)
            {
                Box->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                Target->SetActorLocation(Start+FVector(7501,0,0));
            }
            Mage->ReleaseCrystalNova();
            Mage->ReleaseCrystalNova();
            Check(!Mage->bNovaProtected && Mage->CanBeDamaged() && !Mage->Status->IsImmune() &&
                !Mage->ActorHasTag(TEXT("KnockbackImmune")) && Mage->NovaPhasesReleased==Phase &&
                Mage->GetCharacterMovement()->MovementMode==MOVE_Walking && Mage->NextSpellAt==Mage->ServerTime()+2.,
                *FString::Printf(TEXT("phase %d unlock and shared cooldown"),Phase));
            if (Phase==1) Check(Hits==1 && Total==Mage->CrystalNovaDamage,TEXT("75m exposed takes one burst only"));
            if (Phase==2) Check(!Hits,TEXT("75m solid pillar blocks burst"));
            if (Phase==3) Check(!Hits,TEXT("75.01m out of range"));
        }
        Mage->ResetNovaEncounter();
        Mage->SetAction(EUnknownAction::Ready);
        Place(362.5);
        Mage->NextAttack=Mage->NextLeftPunchAt=Mage->ServerTime();
        Mage->NextSpellAt=Mage->ServerTime()+2.;
        Check(Mage->CanAttack(Target),TEXT("spell cooldown still permits punch at 362.5 cm"));
        Place(363);
        Check(!Mage->CanAttack(Target),TEXT("363 outside punch and shared cooldown blocks magic"));
        Mage->SetRole(ROLE_SimulatedProxy);
        const float MageHealth=Mage->Health;
        Check(HitMage()==0.f && Mage->Health==MageHealth && !Mage->StartAttack(Target),TEXT("proxy cannot mutate mage health or start attack"));
        Mage->bNovaProtected=true;
        Mage->OnRep_NovaProtection();
        Mage->OnRep_NovaProtection();
        Check(Mage->ActorHasTag(TEXT("ControlImmune")) && Mage->ActorHasTag(TEXT("KnockbackImmune")),
            TEXT("late proxy reconstructs protected state idempotently"));
        Mage->bNovaProtected=false;
        Mage->OnRep_NovaProtection();
        Check(!Mage->ActorHasTag(TEXT("ControlImmune")) && !Mage->ActorHasTag(TEXT("KnockbackImmune")),
            TEXT("proxy clears phase tags on release"));
        TArray<FSoftObjectPath> FX;
        UPavelCrystalNovaFX::GatherAssetPaths(FX);
        TArray<TStrongObjectPtr<UObject>> Held;
        for (const auto& Path:FX) Held.Emplace(Path.TryLoad());
        Mage->bVisualReady=true;
        Mage->Motion.Action=EUnknownAction::Cast;
        Mage->Motion.Skill=TEXT("PavelCrystalNova");
        Mage->Motion.Started=Mage->ServerTime();
        Mage->bNovaProtected=true;
        Mage->NovaBurst.ReleasedAt=Mage->Motion.Started;
        Mage->NovaBurst.Origin=Start;
        Mage->UpdateCrystalNovaFX();
        auto* OldWave=Mage->TrailingNovaFX.Get();
        Mage->UpdateCrystalNovaFX();
        Check(OldWave && Mage->TrailingNovaFX==OldWave && Mage->NovaFX && OldWave!=Mage->NovaFX,
            TEXT("coalesced wave and next charge use distinct stable presenters"));
        Mage->bNovaProtected=false;
        Mage->NovaBurst.ReleasedAt=-1.f;
        Mage->Motion.Action=EUnknownAction::Ready;
        Mage->UpdateCrystalNovaFX();
        Mage->EnergyLineMesh=LoadObject<UStaticMesh>(nullptr,TEXT("/Game/Monsters/ScorchedFireMage/Meshes/SM_Pavel_EnergyLine.SM_Pavel_EnergyLine"));
        Mage->EnergyLineMaterial=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Monsters/ScorchedFireMage/Materials/M_Pavel_LeftPunchLine.M_Pavel_LeftPunchLine"));
        Mage->Motion.Action=EUnknownAction::Swing;
        Mage->Motion.Skill=TEXT("PavelLeftPunchCharge");
        Mage->Motion.Windup=.55f;
        Mage->Motion.Started=Mage->ServerTime()-.32f;
        Mage->UpdateLeftPunchChargeVFX();
        Check(Mage->bLeftPunchVFXActive && Mage->LeftPunchLineTransforms.Num()==76,TEXT("late punch reconstructs 76 lines mid windup"));
        Mage->Motion.Action=EUnknownAction::Stagger;
        Mage->UpdateLeftPunchChargeVFX();
        Check(!Mage->bLeftPunchVFXActive,TEXT("interruption immediately clears charge"));
        Mage->SetRole(ROLE_Authority);
    }
#endif
    UE_LOG(LogTemp,Display,TEXT("[ChoirReach] Passed=%d Failed=%d"),Passed,Failed);
    return Failed?1:0;
}
