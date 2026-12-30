// Standalone editor commandlet. Uses the shipping attack gates and simulation clocks.
#include "../FPSGAMECharacter.h"
#include "../Monsters/MonsterAIController.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/UnknownHumanoid.h"
#include "../Monsters/MantisM27Monster.h"
#include "../Monsters/ChestSerpentElite.h"
#include "Engine/DamageEvents.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Engine/LocalPlayer.h"
#include "EngineUtils.h"
#include "BrainComponent.h"
#include "Misc/App.h"
#include "UObject/UnrealType.h"

namespace MonsterLiveMelee
{
static FString Describe(const UStruct* Type,const void* Data,int Depth=0)
{
    FString Out;
    for(TFieldIterator<FProperty> It(Type);It;++It)
    {
        const FProperty* Prop=*It;
        const FString Key=Prop->GetName();
        if(!Depth && !(Key.Contains(TEXT("Action"))||Key.Contains(TEXT("Attack"))||Key.Contains(TEXT("State"))||
            Key.Contains(TEXT("Clock"))||Key.Contains(TEXT("Motion"))||Key.Contains(TEXT("Mode"))||
            Key.Contains(TEXT("Combo"))||Key.Contains(TEXT("Skill"))||Key.Contains(TEXT("Clip"))||
            Key.Contains(TEXT("Cue"))||Key.Contains(TEXT("Sweep"))||Key.Contains(TEXT("Phase"))||Key.Contains(TEXT("Swing"))||Key.Contains(TEXT("Anim"))))continue;
        const void* Value=Prop->ContainerPtrToValuePtr<void>(Data);
        if(const auto* Sub=CastField<FStructProperty>(Prop);Sub && !Depth)
            Out+=Describe(Sub->Struct,Value,1);
        else if(CastField<FEnumProperty>(Prop)||CastField<FNameProperty>(Prop)||CastField<FByteProperty>(Prop))
        {
            FString Text;
            Prop->ExportTextItem_Direct(Text,Value,nullptr,nullptr,PPF_None);
            if(!Text.IsEmpty() && Text!=TEXT("None") && Text!=TEXT("0"))Out+=Key+TEXT(":")+Text+TEXT("/");
        }
    }
    return Out.Replace(TEXT(" "),TEXT("_"));
}

static void Put(ACharacter* C,double X,double Yaw)
{
    const double HH=C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    C->SetActorLocationAndRotation(FVector(X,0,HH+2.15),FRotator(0,Yaw,0),false,nullptr,ETeleportType::TeleportPhysics);
    auto* M=C->GetCharacterMovement();
    M->StopMovementImmediately();
    M->SetMovementMode(MOVE_Walking);
    M->FindFloor(C->GetActorLocation(),M->CurrentFloor,false);
    M->bForceNextFloorCheck=true;
}

static int32 Run(const FString& Params)
{
    FString Profile,Only;
    if(!IsRunningCommandlet() || !FParse::Value(FCommandLine::Get(),TEXT("ColdSteelProfile="),Profile) ||
        !Profile.StartsWith(TEXT("MeleeContactsAudit")))return 2;
    FParse::Value(*Params,TEXT("LiveOnly="),Only,false);
    TArray<FString> Wanted;
    Only.ParseIntoArray(Wanted,TEXT(","));
    int32 Hz=60,Mode=-1,Rounds=1,Seed=457;
    float Facing=0.f;
    float Range=0.f,Warm=.15f,Length=4.f;
    FParse::Value(*Params,TEXT("LiveHz="),Hz);
    FParse::Value(*Params,TEXT("LiveRounds="),Rounds);
    FParse::Value(*Params,TEXT("LiveSeed="),Seed);
    FParse::Value(*Params,TEXT("LiveYaw="),Facing);
    FParse::Value(*Params,TEXT("LiveMode="),Mode);
    FParse::Value(*Params,TEXT("LiveRange="),Range);
    FParse::Value(*Params,TEXT("LiveWarm="),Warm);
    FParse::Value(*Params,TEXT("LiveLength="),Length);
    const float Dt=1.f/FMath::Clamp(Hz,15,120);
    const double SavedDelta=FApp::GetDeltaTime();
    TStrongObjectPtr<UGameInstance> GI(NewObject<UGameInstance>(GEngine));
    GI->InitializeStandalone(TEXT("MeleeContactsAudit"));
    UWorld* W=GI->GetWorld();
    if(!W){GI->Shutdown();return 2;}
    ON_SCOPE_EXIT
    {
        if(W->HasBegunPlay())W->EndPlay(EEndPlayReason::Quit);
        GI->Shutdown();
        GEngine->DestroyWorldContext(W);
        W->DestroyWorld(false);
        GI.Reset();
        FApp::SetDeltaTime(SavedDelta);
    };
    auto* Model=GI->GetSubsystem<UColdSteelStatusModel>();
    if(!Model || !Model->IsAudit())return 2;
    FURL URL;
    URL.AddOption(TEXT("game=/Script/Engine.GameModeBase"));
    W->SetGameMode(URL);
    W->InitializeActorsForPlay(URL);
    if(auto* WS=W->GetWorldSettings()){WS->NotifyBeginPlay();WS->NotifyMatchStarted();}
    W->BeginPlay();
    AActor* Floor=W->SpawnActor<AActor>();
    auto* Shape=NewObject<UBoxComponent>(Floor);
    Floor->SetRootComponent(Shape);
    Floor->AddInstanceComponent(Shape);
    Shape->SetMobility(EComponentMobility::Static);
    Shape->SetBoxExtent(FVector(8000,6500,50));
    Shape->SetCollisionProfileName(TEXT("BlockAll"));
    Shape->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    Shape->SetWorldLocation(FVector(0,0,-50));
    Shape->RegisterComponent();
    auto* Bodies=W->GetSubsystem<UEntityContactSubsystem>();
    auto Tick=[&](){++GFrameCounter;FApp::SetDeltaTime(Dt);W->Tick(LEVELTICK_All,Dt);};
    FActorSpawnParameters Always;
    Always.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* PC=W->SpawnActor<APlayerController>(FVector::ZeroVector,FRotator::ZeroRotator,Always);
    if(!PC || !Bodies)return 2;
    PC->SetPlayer(NewObject<ULocalPlayer>(GEngine));
    Tick();
    TSet<TWeakObjectPtr<AActor>> Keep;
    for(TActorIterator<AActor> It(W);It;++It)Keep.Add(*It);
    const auto& Entries=GetDefault<UDevelopmentSpawnComponent>()->GetMonsters();
    const bool Extra=FParse::Param(*Params,TEXT("LivePlus"));
    // Additional close-range chains. Let each monster advance its own
    // alternation counters and cooldowns. Never call a damage method directly.
    struct FChain {float Range; int32 Count; float Yaw=0;};
    const TMap<FName,FChain> Chains={
        {TEXT("HammerMinerZombie"),{0,3}}, {TEXT("ForemanZombie"),{0,2}},
        {TEXT("CrystalCorruptedMiner"),{0,2}}, {TEXT("SupportBeamBrute"),{225,3}},
        {TEXT("BlueCrystalKnight"),{285,3}}, {TEXT("SymbioticHeart"),{240,3}},
        {TEXT("AbyssalChoirMatriarch"),{410,3}}, {TEXT("GantryWinchJuggernaut"),{285,3}},
        {TEXT("MimicSprite"),{185,2}}, {TEXT("ChestSerpent"),{210,4}},
        {TEXT("LanternHusk"),{210,2}}, {TEXT("CandleHusk"),{210,2}},
        {TEXT("BriarHood"),{160,2}}, {TEXT("SteleCantor"),{206,4}},
        {TEXT("BelltailSerpent"),{292,2}}, {TEXT("ChainWatcher"),{290,2}},
        {TEXT("EyelessWatcher"),{290,2}}, {TEXT("PriestessGuard"),{188,4}},
        {TEXT("AshenHornbearer"),{310,1}}, {TEXT("Loadbearer"),{255,3}},
        {TEXT("HandBrain"),{171,1,90}}, {TEXT("FleshHand"),{150,1}},
        {TEXT("ForestWolf"),{165,3}}, {TEXT("HundredEyedSlag"),{200,2}},
        {TEXT("SpiralPillarM14"),{197,2}}, {TEXT("BoundCongregate"),{300,3}},
        {TEXT("RootCrownRig"),{535,2}}, {TEXT("IncineratorBossM66Rig"),{265,2}},
        {TEXT("HeQue"),{335,2}}};
    int32 Ran=0,Failed=0;
    for(const auto& Entry:Entries)
    {
        MonsterStrideReview::FRoute Route{};
        const FString Id=Entry.Id.ToString();
        if(Wanted.Num() && !Wanted.Contains(Id))continue;
        if(Extra)
        {
            const FChain* Chain=Chains.Find(Entry.Id);
            if(!Chain)continue;
            Range=Chain->Range;
            Rounds=Chain->Count;
            Facing=Chain->Yaw;
        }
        else if(!Wanted.Num() && (!MonsterStrideReview::Route(Entry.Id,Route)||Route.bNativeClock))continue;
        for(int32 Test=0;Test<=2;++Test)
        {
            if(Mode>=0?Test!=Mode:Test==2)continue;
            FMath::RandInit(Seed+GetTypeHash(Id)%20000);
            UE_LOG(LogTemp,Display,TEXT("LIVE_BEGIN %s %d"),*Id,Test);
            GLog->Flush();
            ON_SCOPE_EXIT
            {
                PC->UnPossess();
                TArray<TWeakObjectPtr<AActor>> Remove;
                for(TActorIterator<AActor> It(W);It;++It)if(!Keep.Contains(*It))Remove.Add(*It);
                for(auto It=Remove.CreateIterator();It;++It)if(It->IsValid())It->Get()->Destroy();
                Tick();
            };
            auto* Type=Entry.CharacterClass.LoadSynchronous();
            const bool Wolf=Entry.Id==TEXT("Wolf");
            auto* P=W->SpawnActor<AFPSGAMECharacter>(FVector(3500,0,100),FRotator(0,180,0),Always);
            if(!Type || !P){++Failed;continue;}
            PC->Possess(P);
            PC->SetControlRotation(FRotator(0,180,0));
            auto* HP=P->FindComponentByClass<UFPSCombatHealthComponent>();
            const FTransform Start(FRotator::ZeroRotator,FVector(0,0,300));
            auto* Unit=W->SpawnActorDeferred<ACharacter>(Wolf?AWolfMonster::StaticClass():Type,Start,nullptr,nullptr,
                ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
            if(!Unit || !HP){++Failed;continue;}
            if(Wolf)
            {
                auto* Dog=CastChecked<AWolfMonster>(Unit);
                const auto* CDO=Type->GetDefaultObject<AWolfMonster>();
                Dog->AnimationSet=CDO->AnimationSet;
                Dog->BiteTriggerRange=CDO->BiteTriggerRange;
                Dog->ContactRadius=CDO->ContactRadius;
                Dog->GetCapsuleComponent()->SetCapsuleSize(CDO->GetCapsuleComponent()->GetUnscaledCapsuleRadius(),
                    CDO->GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight());
            }
            if(auto* Human=Cast<AUnknownHumanoid>(Unit);Human && !Human->Configure(EUnknownRole::Melee,Entry.SpawnLevel))
            {++Failed;continue;}
            Unit->FinishSpawning(Start);
            auto* Combat=IsValid(Unit)?Unit->FindComponentByClass<UMonsterCombatComponent>():nullptr;
            if(!Combat){++Failed;continue;}
            Put(Unit,0,0);
            Put(P,350,180);
            // The chest opens on player interaction or damage, not on timers.
            if(auto* Serpent=Cast<AChestSerpentElite>(Unit);Serpent && Serpent->IsDisguised())
                Unit->TakeDamage(1.f,FDamageEvent(),PC,P);
            auto* AI=Cast<AMonsterAIController>(Unit->GetController());
            if(AI && AI->GetBrainComponent())AI->GetBrainComponent()->StopLogic(TEXT("MeleeContactsAudit"));
            if(AI)AI->SetEncounterTarget(P);
            for(int32 F=0;F<Warm/Dt && IsValid(Unit);++F)Tick();
            if(!IsValid(Unit)){++Failed;continue;}
            if(auto* Ambusher=Cast<AMantisM27Monster>(Unit))Ambusher->RevealByIllumination();
            for(int32 Round=1;Round<=FMath::Clamp(Rounds,1,6);++Round)
            {
            if(!IsValid(Unit)||!IsValid(P)||HP->IsDead())break;
            // Pick the close move, even when a distant pawn could also trigger a special.
            Put(Unit,0,Facing);
            Put(P,200.f,180);
            if(Round==1)
            {
                for(USceneComponent* Child:Unit->GetMesh()->GetAttachChildren())
                {
                    if(!Child || Child->GetAttachSocketName().IsNone())continue;
                    const FName Bone=Child->GetAttachSocketName();
                    UE_LOG(LogTemp,Display,TEXT("LIVE_BIND %s part=%s socket=%s valid=%d"),
                        *Id,*Child->GetName(),*Bone.ToString(),int32(Unit->GetMesh()->GetSkeletalMeshAsset() && Unit->GetMesh()->DoesSocketExist(Bone)));
                }
            }
            Combat->SetTarget(P);
            if(auto* Human=Cast<AUnknownHumanoid>(Unit))Human->UpdateTactics(P,true,P->GetActorLocation());
            const FVector Input=Test==1?FVector::ForwardVector:Test==2?FVector::RightVector:FVector::ZeroVector;
            P->GetCharacterMovement()->Velocity=Input*337.5f;
            const float Stop=Combat->StopRange();
            const bool Hybrid=Id==TEXT("LanternMinerZombie")||Id==TEXT("DemolisherMinerZombie");
            const float Gap=Range>0?Range:Hybrid?190.f:FMath::Max(Stop-2.f,float(FVector::Dist2D(Unit->GetActorLocation(),P->GetActorLocation()))-Bodies->ComputeEnvelopeSurfaceGap(Unit,P)+3.f);
            Put(Unit,0,Facing);
            Put(P,Gap,180);
            if(Round>1 || !Combat->CanAttack(P))
            {
                for(int32 I=0;I<9.f/Dt && !Combat->CanAttack(P);++I)
                {
                    Tick();
                    if(!IsValid(P)||!IsValid(Unit)||HP->IsDead())break;
                    if(!Combat->IsBusy())Combat->SetLocomotion(false,false);
                    Put(Unit,0,Facing);
                    Put(P,Gap,180);
                }
                if(!IsValid(P)||!IsValid(Unit)||HP->IsDead())break;
            }
            PC->SetControlRotation(FRotator(0,180,0));
            // Preserve damage mitigation and crowd control, but let the whole chain land.
            if(Extra || Rounds>1)HP->MaxHealth=FMath::Max(HP->MaxHealth,5000.f);
            HP->Health=HP->MaxHealth;
            P->GetCharacterMovement()->Velocity=Input*337.5f;
            if(auto* Human=Cast<AUnknownHumanoid>(Unit))Human->UpdateTactics(P,true,P->GetActorLocation());
            if(AI)AI->SetEncounterTarget(P);
            FMath::RandInit(Seed+Round);
            const bool Started=Combat->TryAttack(P);
            FString Tag=Describe(Unit->GetClass(),Unit);
            UE_LOG(LogTemp,Display,TEXT("LIVE_GO %s mode=%d fire=%d stop=%.1f range=%.1f busy=%d ai=%d hp=%.1f round=%d tag=%s"),
                *Id,Test,int32(Started),Stop,Gap,int32(Combat->IsBusy()),int32(AI && AI->bDecisionEnabled),HP->Health,Round,*Tag);
            if(!Started){++Failed;break;}
            ++Ran;
            float Low=BIG_NUMBER,Advance=0.f,LastHP=HP->Health,Total=0.f,LastContact=-1.f;
            FVector InitialRing=FVector::ZeroVector;
            bool RingSeen=false;
            float Drift=0.f;
            TInlineComponentArray<USceneComponent*> Parts(Unit);
            int32 Hits=0;
            bool Busy=false;
            for(int32 F=1;F<=Length/Dt;++F)
            {
                if(Test)P->AddMovementInput(Input,1.f,true);
                Tick();
                if(!IsValid(P)||!IsValid(Unit))break;
                const float X=Unit->GetActorLocation().X, Back=P->GetActorLocation().X-Gap;
                const float Clear=Bodies->ComputeEnvelopeSurfaceGap(Unit,P);
                if(F%3==1)
                {
                    for(USceneComponent* Piece:Parts)
                    {
                        if(!IsValid(Piece) || !Piece->IsVisible() || !Piece->GetName().Contains(TEXT("Warning")))continue;
                        if(!RingSeen){InitialRing=Piece->GetComponentLocation();RingSeen=true;}
                        Drift=FMath::Max(Drift,float(FVector::Dist2D(InitialRing,Piece->GetComponentLocation())));
                        break;
                    }
                }
                Low=FMath::Min(Low,Clear);
                Advance=FMath::Max(Advance,X);
                const float Loss=LastHP-HP->Health;
                LastHP=HP->Health;
                if(Loss>.001f){++Hits;Total+=Loss;}
                if(F==2 || F==30 || F==60 || F==90)
                {
                    UE_LOG(LogTemp,Display,TEXT("LIVE_STATE %s frame=%d tag=%s"),*Id,F,*Describe(Unit->GetClass(),Unit));
                }
                if(Loss>.001f || F==1 || F%6==0 || LastContact!=Combat->StrideContact)
                {
                    LastContact=Combat->StrideContact;
                    UE_LOG(LogTemp,Display,TEXT("LIVE_FRAME %s m=%d t=%.3f x=%.1f p=%.1f y=%.1f gap=%.1f d=%.2f beat=%.3f age=%.3f step=%d busy=%d"),
                        *Id,Test,F*Dt,X,Back,P->GetActorLocation().Y,Clear,Loss,LastContact,Combat->StrideClock,
                        int32(Combat->bStridePresented),int32(Combat->IsBusy()));
                }
                Busy|=Combat->IsBusy();
                if(HP->IsDead() || (Busy && !Combat->IsBusy() && F*Dt>.25f))break;
            }
            UE_LOG(LogTemp,Display,TEXT("LIVE_END %s mode=%d hits=%d damage=%.2f max=%.1f min=%.1f ring=%d drift=%.2f"),*Id,Test,Hits,Total,Advance,Low,int32(RingSeen),Drift);
            }
        }
    }
    UE_LOG(LogTemp,Display,TEXT("LIVE_DONE started=%d rejected=%d"),Ran,Failed);
    return Ran>0?0:1;
}
}
