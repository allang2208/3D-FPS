#include "BriarHoodWire.h"
#include "../Monsters/DrownedNunLord.h"
#include "KukriCombatWireAudit.h"
#include "DevelopmentSpawnComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Monsters/BriarHoodMonster.h"
#include "../Monsters/FatZombieAnimInstance.h"
#include "../Monsters/MonsterAIController.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/MonsterCorpseRagdollComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/StatusEffectsComponent.h"
#include "Engine/World.h"
#include "Engine/GameInstance.h"
#include "GameFramework/DamageType.h"
#include "Engine/NetDriver.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "EngineUtils.h"
#include "Components/SkeletalMeshComponent.h"
#include "Animation/AnimSequence.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#if WITH_EDITOR
#include "GrizzlyCloseoutWire.inl"
#endif

namespace BriarWire
{
bool Enabled()
{
#if WITH_EDITOR
    static const bool bActive=FParse::Param(FCommandLine::Get(),TEXT("BriarWire"));
    return bActive;
#else
    return false;
#endif
}
void Configure(UWorld* World)
{
#if DO_ENABLE_NET_TEST
    if(UNetDriver* Driver=World->GetNetDriver())
    {
        FPacketSimulationSettings P;
        P.PktLag=FParse::Param(FCommandLine::Get(),TEXT("BriarLag"))?60:0;
        P.PktLoss=P.PktLag?3:0;
        Driver->SetPacketSimulationSettings(P);
        UE_LOG(LogTemp,Display,TEXT("BH_NET lag=%d loss=%d"),Driver->PacketSimulationSettings.PktLag,Driver->PacketSimulationSettings.PktLoss);
    }
#endif
}
constexpr float Durations[]={6.1f,7.9f,6.7f,2.f,2.f,2.f,2.8f,2.8f,6.7f,5.0f,2.0f,2.7f,6.9f,3.4f,3.6f};
constexpr const TCHAR* Names[]={TEXT("single"),TEXT("five"),TEXT("rush"),TEXT("cover"),TEXT("invulnerable"),
    TEXT("range"),TEXT("interrupted"),TEXT("clear_rush"),TEXT("mixed_bleed"),TEXT("down"),TEXT("ai"),TEXT("stop_rush"),TEXT("out_of_view"),TEXT("late"),TEXT("death")};
}
double ABriarWireClock::GetServerWorldTimeSeconds() const
{
    const double Actual=Super::GetServerWorldTimeSeconds();
    // Only this fixture uses this GameState. Simulate the startup drift seen during streaming.
    if(!HasAuthority()&&BriarWire::Enabled()&&FParse::Param(FCommandLine::Get(),TEXT("BriarLag")))
        return Actual-3.;
    return Actual;
}
void ABriarWireController::ServerBriarReady_Implementation()
{
    if(BriarWire::Enabled())bReady=true;
}
void ABriarWireController::ClientBriarFinish_Implementation()
{
    if(BriarWire::Enabled())ExitTime=GetWorld()->GetRealTimeSeconds()+.7;
}
void ABriarWireController::Tick(float Dt)
{
    Super::Tick(Dt);
    if(!BriarWire::Enabled()||!IsLocalController())return;
    if(ExitTime>0.&&GetWorld()->GetRealTimeSeconds()>=ExitTime){FPlatformMisc::RequestExit(false);return;}
    if(!GetPawn())return;
#if WITH_EDITOR
    if(GrizzlyWire::Enabled())
    {
        if(!bNetSet){GrizzlyWire::SetLag(GetWorld());bNetSet=true;}
        if(!bReady){bReady=true;if(!HasAuthority())ServerBriarReady();}
        GrizzlyWire::Observe(this,GetPawn(),false);
        return;
    }
#endif
    if(!bNetSet){BriarWire::Configure(GetWorld());bNetSet=true;}
#if WITH_EDITOR
    if(FParse::Param(FCommandLine::Get(),TEXT("NunWire"))){ReadNun();return;}
#endif
    for(TActorIterator<ABriarHoodMonster> It(GetWorld());It;++It)
    {
        ABriarHoodMonster& M=**It;
        if(!M.bLoaded)continue;
        // Headless renderers otherwise suppress pose evaluation for all visual proxies.
        M.GetMesh()->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        if(!bReady)
        {
            bReady=true;
            M.GetMesh()->RegisterOnBoneTransformsFinalizedDelegate(
                FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateWeakLambda(&M,[Actor=&M]()
            {
                if(!Actor->Attacking())return;
                const auto* Mesh=Actor->GetMesh();
                const auto* Player=Cast<UFatZombieAnimInstance>(Mesh->GetAnimInstance());
                if(!Player)return;
                const FVector L=Mesh->GetSocketLocation(TEXT("socket_l"));
                const FVector R=Mesh->GetSocketLocation(TEXT("socket_r"));
                const FVector Root=Mesh->GetSocketTransform(TEXT("root"),RTS_Component).GetLocation();
                UE_LOG(LogTemp,Display,TEXT("BH_BONES seq=%u t=%.4f gap=%.2f root=%.2f x=%.2f"),
                    Actor->Cue.Serial,Player->ClipTime,(L-R).Size(),Root.Size(),Actor->GetActorLocation().X);
            }));
            UE_LOG(LogTemp,Display,TEXT("BH_READY clips=%d sounds=%d"),M.Clips.Num(),M.Waves.Num());
            if(const auto* PA=M.GetMesh()->GetPhysicsAsset())
                UE_LOG(LogTemp,Display,TEXT("BH_RIG bodies=%d joints=%d shear=%d pelvis=%d bones=%d"),
                    PA->SkeletalBodySetups.Num(),PA->ConstraintSetup.Num(),PA->FindBodyIndex(TEXT("shears")),
                    PA->FindBodyIndex(TEXT("pelvis")),M.GetMesh()->GetNumBones());
            if(!HasAuthority())ServerBriarReady();
        }
        const auto* Anim=Cast<UFatZombieAnimInstance>(M.GetMesh()->GetAnimInstance());
        if(Anim&&M.Attacking())
        {
#if WITH_EDITOR
            // Reproduce the observed client frame gap across the fourth closing event.
            static bool bInjected=false;
            if(!HasAuthority()&&!bInjected&&M.Cue.Action==EBriarAction::AttackFlurry&&
               Anim->ClipTime>=0.94f&&Anim->ClipTime<64.f/60.f&&FParse::Param(FCommandLine::Get(),TEXT("BriarLag")))
            {
                bInjected=true;
                UE_LOG(LogTemp,Display,TEXT("BH_HITCH before=%.4f requested_ms=145"),Anim->ClipTime);
                FPlatformProcess::Sleep(.145f);
            }
#endif
        }
        if(Anim&&Anim->ActiveClip&&LastSerial!=M.Cue.Serial)
        {
            LastSerial=M.Cue.Serial;
            UE_LOG(LogTemp,Display,TEXT("BH_POSE seq=%d clip=%s age=%.4f sample=%.4f x=%.1f"),
                LastSerial,*Anim->ActiveClip->GetName(),M.Clock()-M.Cue.Start,Anim->ClipTime,M.GetActorLocation().X);
        }
        auto ReadStatus=[this]()
        {
            if(!GetPawn())return;
            const auto* UI=GetPawn()->FindComponentByClass<UStatusEffectsComponent>();
            if(!UI)return;
            int32 Display=0;float Remaining=0.f;
            for(const auto& V:UI->Snapshot())if(V.Type==TEXT("bleed")){Display=V.Stacks;Remaining=V.Remaining;}
            if(LastDisplay==Display)return;
            LastDisplay=Display;
            UE_LOG(LogTemp,Display,TEXT("BH_LOCAL seq=%u time=%.4f display=%d left=%.3f hp=%.2f"),
                uint32(LastSerial),GetWorld()->GetTimeSeconds(),Display,Remaining,
                GetPawn()->FindComponentByClass<UFPSCombatHealthComponent>()->Health);
        };
        auto* UI=UStatusEffectsComponent::GetOrCreate(GetPawn());
        if(!UI->OnChanged.IsBoundToObject(this))UI->OnChanged.AddWeakLambda(this,ReadStatus);
        ReadStatus();
    }
}

ABriarWireMode::ABriarWireMode()
{
    PlayerControllerClass=ABriarWireController::StaticClass();
    GameStateClass=ABriarWireClock::StaticClass();
    PlayerStateClass=AColdSteelPlayerState::StaticClass();
    DefaultPawnClass=AFPSGAMECharacter::StaticClass();
    PrimaryActorTick.bCanEverTick=true;
}
void ABriarWireMode::BeginPlay()
{
    Super::BeginPlay();
    if(!BriarWire::Enabled())return;
    GetWorld()->SpawnActor<AKukriCombatWireFloor>(FVector(0,0,-20),FRotator::ZeroRotator);
    const auto* Items=GetDefault<UDevelopmentSpawnComponent>();
#if WITH_EDITOR
    if(GrizzlyWire::Enabled())
    {
        UE_LOG(LogTemp,Display,TEXT("GA_LISTEN net=%d"),int32(GetNetMode()));
        GLog->Flush();
        return;
    }
    if(FParse::Param(FCommandLine::Get(),TEXT("NunWire")))
    {
        const auto* E=Items->Monsters.FindByPredicate([](const FDevelopmentMonsterEntry& V){return V.Id==TEXT("DrownedNun");});
        if(!E||E->CharacterClass.LoadSynchronous()!=ADrownedNunLord::StaticClass()){Finish(false);return;}
        Nun=GetWorld()->SpawnActor<ADrownedNunLord>(FVector(-410,0,102),FRotator::ZeroRotator);
        if(!Nun.IsValid()){Finish(false);return;}
        if(auto* AI=Cast<AMonsterAIController>(Nun->GetController()))AI->SetDecisionEnabled(false);
        if(auto* Host=GetWorld()->GetFirstPlayerController();Host&&Host->GetPawn())Host->GetPawn()->SetActorLocation(FVector(1300,750,105));
        UE_LOG(LogTemp,Display,TEXT("BH_LISTEN nun=1 f6=1 ai=%s"),*GetNameSafe(Nun->GetController()));
        GLog->Flush();return;
    }
#endif
    const auto* Entry=Items->Monsters.FindByPredicate([](const FDevelopmentMonsterEntry& E){return E.Id==TEXT("BriarHood");});
    if(!Entry||Entry->CharacterClass.LoadSynchronous()!=ABriarHoodMonster::StaticClass()){Finish(false);return;}
    Subject=GetWorld()->SpawnActor<ABriarHoodMonster>(Entry->CharacterClass.Get(),FVector(-210,0,101),FRotator::ZeroRotator);
    if(!Subject){Finish(false);return;}
    if(auto* AI=Cast<AMonsterAIController>(Subject->GetController()))AI->SetDecisionEnabled(false);
    if(auto* Host=GetWorld()->GetFirstPlayerController();Host&&Host->GetPawn())
        Host->GetPawn()->SetActorLocation(FVector(1100,600,105));
    UE_LOG(LogTemp,Display,TEXT("BH_LISTEN f6=1 ai=%s"),*GetNameSafe(Subject->GetController()));
    GLog->Flush();
}

void ABriarWireMode::StartCase(int32 Index)
{
    Stage=Index;At=GetWorld()->GetTimeSeconds();bTriggered=false;
    APawn* P=Peer->GetPawn();
    auto* Health=P->FindComponentByClass<UFPSCombatHealthComponent>();
    if(!Health){Finish(false);return;}
    Health->ClearDialogueInvulnerable();
    // Closed-blade contact test requires both victims to remain in reach.
    // Without the fixture brace, the universal fallback now pushes the player
    // beyond the blades after 2–3 hits. Single, rush and AI cases stay unbraced.
    for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
        if(auto* PC=It->Get();PC&&PC->GetPawn())
        {
            if(Stage==1||Stage==13)PC->GetPawn()->Tags.AddUnique(TEXT("KnockbackImmune"));
            else PC->GetPawn()->Tags.Remove(TEXT("KnockbackImmune"));
        }
    if(IsValid(Screen)){Screen->Destroy();Screen=nullptr;}
    if(Stage==9)
    {
        UCombatStatusFormula::GetOrAdd(P)->CleanseDebuffs(999);
        const bool OK=Subject->Combat->ReceiveKnockdown(P,FVector::ZeroVector,.4f);
        UE_LOG(LogTemp,Display,TEXT("BH_CASE id=down seq=%u start=%d"),Subject->Cue.Serial,int32(OK));
        return;
    }
    if(Stage==14)
    {
        UGameplayStatics::ApplyDamage(Subject,100000.f,Peer,P,UDamageType::StaticClass());
        UE_LOG(LogTemp,Display,TEXT("BH_CASE id=death seq=%u start=%d"),Subject->Cue.Serial,int32(Subject->IsMonsterDead()));
        return;
    }
    if(Stage==12)
    {
        auto* Effects=UCombatStatusFormula::GetOrAdd(P);
        Effects->CleanseDebuffs(999);
        // Isolate a delayed status update while the attacker is out of scope.
        // The second wound must not contribute to the overdue first pulse.
        Effects->AddIndependentBleedingHit(Subject,FHitResult(),5.f);
        Effects->SetComponentTickEnabled(false);
        Subject->SetNetCullDistanceSquared(100.f);
        UE_LOG(LogTemp,Display,TEXT("BH_CASE id=out_of_view seq=%u start=1"),Subject->Cue.Serial);
        return;
    }
    if(Stage==10||Stage==13)Health->Health=Health->MaxHealth;
    if(Stage==4)Health->SetDialogueInvulnerable(6.f);
    if(Stage==8)UCombatStatusFormula::GetOrAdd(P)->AddBleeding(Subject,1);
    const bool Rush=Stage==2||Stage==7||Stage==11;
    const float D=Rush?532.f:210.f;
    const FVector Spawn=P->GetActorLocation()-FVector(D,0,0);
    Subject->SetActorLocationAndRotation(FVector(Spawn.X,Spawn.Y,98.2f),FRotator::ZeroRotator,false,nullptr,ETeleportType::TeleportPhysics);
    Subject->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
    // The first three decisions consume normal cooldowns and the actual alternating selector.
    if(Stage>2)
    {
        Subject->NextSwing=Subject->NextRush=Subject->NextFlurry=0.;
        Subject->bPreferFlurry=Stage==6||Stage==13;
    }
    if(auto* Local=GetWorld()->GetFirstPlayerController();Local&&Local!=Peer&&Local->GetPawn())
    {
        const FVector Where=Stage==1?Spawn+FVector(118,77,0):FVector(1100,600,100);
        Local->GetPawn()->SetActorLocation(Where);
    }
    if(Stage==10)
    {
        auto* AI=CastChecked<AMonsterAIController>(Subject->GetController());
        AI->SetDecisionEnabled(true);AI->SetEncounterTarget(P);AI->UpdateKnowledge();
        UE_LOG(LogTemp,Display,TEXT("BH_CASE id=ai seq=%u start=1"),Subject->Cue.Serial);
        return;
    }
    const bool OK=Subject->Combat->TryAttack(P);
    UE_LOG(LogTemp,Display,TEXT("BH_CASE id=%s seq=%u start=%d clock=%.4f x=%.2f y=%.2f target=%s hp=%.2f"),
        BriarWire::Names[Stage],Subject->Cue.Serial,int32(OK),At,Subject->GetActorLocation().X,Subject->GetActorLocation().Y,*P->GetActorLocation().ToString(),Health->Health);
}

void ABriarWireMode::Finish(bool Success)
{
    if(Peer)Peer->ClientBriarFinish();
    ExitTime=GetWorld()->GetRealTimeSeconds()+2.;
    UE_LOG(LogTemp,Display,TEXT("BH_END ok=%d"),int32(Success));
}
void ABriarWireMode::Tick(float Dt)
{
    Super::Tick(Dt);
    if(!BriarWire::Enabled())return;
    if(ExitTime>=0.){if(GetWorld()->GetRealTimeSeconds()>=ExitTime)FPlatformMisc::RequestExit(false);return;}
    if(GetWorld()->GetRealTimeSeconds()>260.){Finish(false);return;}
    if(!Peer)
    {
        for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
            if(auto* C=Cast<ABriarWireController>(It->Get());C&&!C->IsLocalController()&&C->GetPawn())
            {
                Peer=C;
                // The grizzly case waits for real profile admission. A synthetic
                // shadow here would let the first upload overwrite combat HP.
                if(auto* PS=Peer->GetPlayerState<AColdSteelPlayerState>();PS&&!PS->ShadowModel
#if WITH_EDITOR
                    && !GrizzlyWire::Enabled()
#endif
                )
                {
                    auto* M=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
                    auto Profile=M->Snapshot();Profile.NetworkProfileId=FGuid::NewGuid();Profile.Items.Reset();
                    PS->ShadowModel=M->CreateShadowModel(Profile);
                    PS->ShadowModel->AttachPawn(Cast<AFPSGAMECharacter>(Peer->GetPawn()));
                }
                Peer->GetPawn()->SetActorLocation(FVector(0,0,105));
                At=GetWorld()->GetTimeSeconds();BriarWire::Configure(GetWorld());
                break;
            }
        return;
    }
#if WITH_EDITOR
    if(GrizzlyWire::Enabled())
    {
        if(GrizzlyWire::Advance(Peer))
        {
            for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
                if(auto* Other=Cast<ABriarWireController>(It->Get());Other && Other!=Peer && !Other->IsLocalController())
                    Other->ClientBriarFinish();
            Finish(true);
        }
        return;
    }
    if(Nun.IsValid()){TickNun();return;}
#endif
    if(!Peer->GetPawn()||!Peer->bReady||!Subject->bLoaded)return;
    APawn* P=Peer->GetPawn();
    auto* V=P->FindComponentByClass<UFPSCombatHealthComponent>();
    const double Elapsed=GetWorld()->GetTimeSeconds()-At;
    if(Stage<0)
    {
        // Do not begin the timed sequence until the peer has acknowledged the rig.
        if(!bTriggered){bTriggered=true;At=GetWorld()->GetTimeSeconds();return;}
        // Travel perpendicular to the players, then exercise the shared hit reaction
        // dispatch before the deterministic close-range attack cases.
        if(Elapsed<2.95)
        {
            Subject->SetMonsterLocomotion(true,Elapsed<1.65);
            Subject->AddMovementInput(-FVector::RightVector,1.f,true);
            return;
        }
        if(Subject->Cue.Action==EBriarAction::Run)Subject->Combat->InterruptOwnerAttack(.65f);
        if(Elapsed<4.25)return;
        StartCase(0);return;
    }
    int32 Count=0;
    float Left=0.f;
    if(const auto* UI=P->FindComponentByClass<UStatusEffectsComponent>())
        for(const auto& Item:UI->Snapshot())if(Item.Type==TEXT("bleed")){Count=Item.Stacks;Left=Item.Remaining;}
    if(Count!=PrevCount)
    {
        UE_LOG(LogTemp,Display,TEXT("BH_STACK id=%s t=%.4f stacks=%d left=%.4f hp=%.2f"),
            BriarWire::Names[Stage],Elapsed,Count,Left,V->Health);
        PrevCount=Count;
    }
    const double FireAt=Stage==1?0.90:Stage==2?1.065:Stage==6?.70:Stage==7?.63:
        Stage==11?.82:Stage==12?1.24:Stage==13?.91:.26;
    if(!bTriggered&&Elapsed>FireAt)
    {
        bTriggered=true;
#if WITH_EDITOR
        if(Stage==1&&FParse::Param(FCommandLine::Get(),TEXT("BriarLag")))
        {
            UE_LOG(LogTemp,Display,TEXT("BH_REOPEN_HITCH t=%.4f requested_ms=170"),Elapsed);
            FPlatformProcess::Sleep(.17f);
        }
        if(Stage==2&&FParse::Param(FCommandLine::Get(),TEXT("BriarLag")))
        {
            UE_LOG(LogTemp,Display,TEXT("BH_SERVER_HITCH t=%.4f requested_ms=140"),Elapsed);
            FPlatformProcess::Sleep(.14f);
        }
#endif
        if(Stage==3)Screen=GetWorld()->SpawnActor<AKukriWireMetalWall>(P->GetActorLocation()-FVector(100,0,0),FRotator::ZeroRotator);
        if(Stage==5||Stage==7)P->SetActorLocation(P->GetActorLocation()+FVector(0,460,0));
        if(Stage==6||Stage==11)Subject->Combat->ReceiveStun(P,1.f,0.f);
        if(Stage==12)
        {
            auto* Effects=UCombatStatusFormula::GetOrAdd(P);
            Effects->AddIndependentBleedingHit(Subject,FHitResult(),5.f);
            Effects->SetComponentTickEnabled(true);
        }
        if(Stage==13){Subject->SetNetCullDistanceSquared(FMath::Square(7500.f));Subject->ForceNetUpdate();}
    }
    // Leave the dodge victim clear until the next case. Teleporting it into the
    // resting capsule moves the attacker after the rush via collision depenetration.
    if(Elapsed>=BriarWire::Durations[Stage])
    {
        if(Stage==10)CastChecked<AMonsterAIController>(Subject->GetController())->SetDecisionEnabled(false);
        UE_LOG(LogTemp,Display,TEXT("BH_DONE id=%s stacks=%d hp=%.2f x=%.2f clock=%.4f"),
            BriarWire::Names[Stage],Count,V->Health,Subject->GetActorLocation().X,Subject->Clock());
        if(Stage+1<int32(UE_ARRAY_COUNT(BriarWire::Durations)))StartCase(Stage+1);
        else Finish(true);
    }
}
