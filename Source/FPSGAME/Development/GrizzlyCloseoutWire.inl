#include "../Monsters/MonsterTraits.h"
// Editor-only isolated network exercise. Uses the existing BriarWire Entry host,
// local attack gates, real controllers, replicated health and shared inventory.
#include "../Monsters/GrizzlyBearMonster.h"
#include "../Monsters/QuadrupedAnimationTemplate.h"
#include "../Movement/PlayerKnockdownComponent.h"
#include "../Movement/EntityBodyContact.h"
#include "../Multiplayer/ColdSteelSharedInventorySubsystem.h"
#include "../UI/ColdSteelPickup.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "../Monsters/FleshHandMonster.h"
#include "BrainComponent.h"
#include "GameFramework/GameStateBase.h"

namespace GrizzlyWire
{
static bool Enabled()
{
    static const bool Active=FParse::Param(FCommandLine::Get(),TEXT("GrizzlyAuditNet")) &&
        FParse::Param(FCommandLine::Get(),TEXT("BriarWire")) &&
        FString(FCommandLine::Get()).Contains(TEXT("-ColdSteelProfile=AuditGrizzly"));
    return Active;
}

static void SetLag(UWorld* World)
{
#if DO_ENABLE_NET_TEST
    if(auto* Driver=World->GetNetDriver())
    {
        FPacketSimulationSettings S;
        if(FParse::Param(FCommandLine::Get(),TEXT("BearWeak"))){S.PktLag=60;S.PktLoss=3;}
        Driver->SetPacketSimulationSettings(S);
        UE_LOG(LogTemp,Display,TEXT("GA_NET mode=%d lag=%d loss=%d"),int32(World->GetNetMode()),
            Driver->PacketSimulationSettings.PktLag,Driver->PacketSimulationSettings.PktLoss);
    }
#endif
}

static void Position(ACharacter* C,float X,float Y,float Yaw)
{
    C->SetActorLocationAndRotation(FVector(X,Y,C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()+2.15),
        FRotator(0,Yaw,0),false,nullptr,ETeleportType::TeleportPhysics);
    auto* Move=C->GetCharacterMovement();
    Move->StopMovementImmediately();
    Move->SetMovementMode(MOVE_Walking);
    Move->bForceNextFloorCheck=true;
}

static FString Leather(UWorld* World,AColdSteelPickup** Out=nullptr)
{
    FString Key;
    for(TActorIterator<AColdSteelPickup> It(World);It;++It)
    {
        const auto& Item=It->GetSharedItem();
        if(!Item.Definition.StartsWith(TEXT("leather_t")))continue;
        if(Out)*Out=*It;
        Key+=Item.InstanceId+TEXT(":")+Item.Definition+TEXT("|");
    }
    return Key.IsEmpty()?TEXT("-"):Key;
}

static void Observe(ABriarWireController* PC,APawn* Target,bool Server)
{
    auto* World=PC->GetWorld();
    const auto* HP=Target->FindComponentByClass<UFPSCombatHealthComponent>();
    const auto* Status=Target->FindComponentByClass<UCombatStatusFormula>();
    const auto* GS=World->GetGameState();
    const double T=GS?GS->GetServerWorldTimeSeconds():World->GetTimeSeconds();
    FString Action=TEXT("-");
    float X=0.f,Stride=0.f;
    float RingX=-1.f, RingRadius=0.f;
    int32 Alive=0;
    for(TActorIterator<ACharacter> It(World);It;++It)
    {
        const auto* Combat=It->FindComponentByClass<UMonsterCombatComponent>();
        if(!Combat)continue;
        const auto* Bear=Cast<AGrizzlyBearMonster>(*It);
        if(Bear)
        {
            const auto* Anim=Cast<UQuadrupedTemplateAnimInstance>(It->GetMesh()->GetAnimInstance());
            Action=Anim ? Anim->ActiveAction.ToString():TEXT("noanim");
        }
        else Action=It->GetClass()->GetName();
        if(It->IsA<AFleshHandMonster>())
        {
            TInlineComponentArray<UStaticMeshComponent*> Parts(*It);
            for(const auto* Part:Parts)
                if(Part && Part->IsVisible() && Part->GetFName()==TEXT("AttackWarning"))
                {
                    RingX=Part->GetComponentLocation().X;
                    RingRadius=Part->GetComponentScale().X*50.f;
                    break;
                }
        }
        Alive=!Combat->IsDead();
        X=It->GetActorLocation().X;
        Stride=Combat->MeleeStrideUntil;
        break;
    }
    static double Last[2]={-1.,-1.};
    static FString Previous[2];
    const FString Loot=Leather(World);
    const bool Stunned=Status && Status->IsStunned();
    const bool Down=UPlayerKnockdownComponent::IsKnockedDownOrPending(Target);
    const FString State=FString::Printf(TEXT("action=%s live=%d hp=%.2f stun=%d down=%d stride=%.3f drop=%s ring=%.1f radius=%.1f"),
        *Action,Alive,HP?HP->Health:-1.f,int32(Stunned),int32(Down),Stride,*Loot,RingX,RingRadius);
    const int32 Index=Server?1:0;
    if(Previous[Index]==State && T-Last[Index]<.1)return;
    Last[Index]=T;Previous[Index]=State;
    UE_LOG(LogTemp,Display,TEXT("GA_FRAME side=%s time=%.3f x=%.2f px=%.2f py=%.2f %s"),
        Server?TEXT("authority"):TEXT("local"),T,X,Target->GetActorLocation().X,Target->GetActorLocation().Y,*State);
}

static int32 CountLeather(UColdSteelStatusModel* M)
{
    int32 Count=0;
    for(const auto& I:M->Items())if(I.Definition.StartsWith(TEXT("leather_t")))Count+=int32(I.Count);
    return Count;
}

static bool Advance(ABriarWireController* Remote)
{
    UWorld* W=Remote->GetWorld();
    auto* P=Cast<AFPSGAMECharacter>(Remote->GetPawn());
    if(!P||!Remote->bReady)return false;
    const double Now=W->GetTimeSeconds();
    auto* HP=P->FindComponentByClass<UFPSCombatHealthComponent>();
    auto* Shared=W->GetSubsystem<UColdSteelSharedInventorySubsystem>();
    auto* Model=W->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if(!HP||!Shared||!Model||!Model->IsAudit())return false;
    static TWeakObjectPtr<ACharacter> Subject;
    static int32 Stage=-1;
    if(Stage<0)
    {
        static bool Notified=false;
        if(!Notified)
        {
            Notified=true;
            UE_LOG(LogTemp,Display,TEXT("GA_SEATED mode=%d"),int32(W->GetNetMode()));
            GLog->Flush();
        }
        int32 Count=0;
        for(auto It=W->GetPlayerControllerIterator();It;++It)
        {
            auto* Guest=Cast<ABriarWireController>(It->Get());
            if(!Guest||Guest->IsLocalController())continue;
            auto* PS=Guest->GetPlayerState<AColdSteelPlayerState>();
            if(!Guest->bReady || !Guest->GetPawn() || !PS || !PS->GetShadowModel() ||
                PS->GetShadowModel()->RuntimePawn()!=Guest->GetPawn())return false;
            ++Count;
        }
        if(Count<(W->GetNetMode()==NM_DedicatedServer?2:1))return false;
        UE_LOG(LogTemp,Display,TEXT("GA_ROSTER admitted=%d"),Count);
    }
    static double Start=0;
    static bool Started=false;
    static float BaseHP=0.f;
    static const TCHAR* const Labels[]={TEXT("triple"),TEXT("sweep"),TEXT("leather"),TEXT("pickup"),
        TEXT("briar"),TEXT("flurry"),TEXT("palms"),TEXT("interrupt"),TEXT("ground")};
    static constexpr float Duration[]={5.3f,5.8f,3.0f,2.0f,3.f,5.f,4.4f,2.4f,4.f};
    Observe(Remote,P,true);
    if(Stage<0 || Now-Start>=Duration[Stage])
    {
        if(Stage>=0)
            UE_LOG(LogTemp,Display,TEXT("GA_END case=%s hpdrop=%.2f px=%.1f ground=%d"),Labels[Stage],
                BaseHP-HP->Health,P->GetActorLocation().X,Shared->Data().Drops.Num());
        if(++Stage>=int32(UE_ARRAY_COUNT(Labels)))return true;
        if(Stage==0)
        {
            SetLag(W);
            Shared->InitializeAuthority();
        }
        Start=Now;Started=false;
        if(Stage==4||Stage>=6)
            if(Subject.IsValid())Subject->Destroy();
        if(Stage==0||Stage==4||Stage>=6)
        {
            const FName Id=Stage==4?TEXT("BriarHood"):Stage==6?TEXT("BoundCongregate"):Stage==8?TEXT("FleshHand"):TEXT("GrizzlyBear");
            const auto& List=GetDefault<UDevelopmentSpawnComponent>()->GetMonsters();
            const auto* Entry=List.FindByPredicate([&](const auto& Item){return Item.Id==Id;});
            UClass* Type=Entry?Entry->CharacterClass.LoadSynchronous():nullptr;
            if(!Type){UE_LOG(LogTemp,Error,TEXT("GA_FAIL missing %s"),*Id.ToString());return true;}
            FActorSpawnParameters Params;
            Params.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
            Subject=W->SpawnActor<ACharacter>(Type,FVector(0,0,300),FRotator::ZeroRotator,Params);
            if(!Subject.IsValid()){UE_LOG(LogTemp,Error,TEXT("GA_FAIL spawn"));return true;}
            if(auto* AI=Cast<AMonsterAIController>(Subject->GetController()))
            {
                if(auto* Brain=AI->GetBrainComponent())Brain->StopLogic(TEXT("Isolated attack replay"));
                AI->SetEncounterTarget(P);
            }
        }
        if(Stage!=2 && Stage!=3)
        {
            const float Range=Stage==4||Stage==5?162.f:Stage==6?390.f:Stage==7?1520.f:Stage==8?150.f:450.f;
            Position(Subject.Get(),0,0,0);
            Position(P,Range,0,180);
            Remote->SetControlRotation(FRotator(0,180,0));
            for(auto It=W->GetPlayerControllerIterator();It;++It)
                if(auto* Other=It->Get();Other && Other!=Remote)
                    if(auto* Char=Cast<ACharacter>(Other->GetPawn()))Position(Char,-950,580,0);
            HP->ClearDialogueInvulnerable();
            if(auto* Effects=P->FindComponentByClass<UCombatStatusFormula>())Effects->CleanseDebuffs(999);
            HP->Health=HP->MaxHealth;
            P->ForceNetUpdate();
        }
        BaseHP=HP->Health;
        UE_LOG(LogTemp,Display,TEXT("GA_CASE case=%s time=%.3f hp=%.1f net=%d"),Labels[Stage],Now,BaseHP,int32(W->GetNetMode()));
    }
    if(!Subject.IsValid())return false;
    auto* Unit=Subject.Get();
    const float Elapsed=Now-Start;
    auto* Combat=Unit->FindComponentByClass<UMonsterCombatComponent>();
    if(Stage==2 && !Started && Elapsed>.35f)
    {
        Started=true;
        const float A=UGameplayStatics::ApplyDamage(Unit,9999999.f,Remote,P,UDamageType::StaticClass());
        const float B=UGameplayStatics::ApplyDamage(Unit,9999999.f,Remote,P,UDamageType::StaticClass());
        MonsterTraits::TryDropDeathLoot(Unit,Remote);
        UE_LOG(LogTemp,Display,TEXT("GA_KILL lethal=%.1f repeat=%.1f dead=%d"),A,B,int32(Combat && Combat->IsDead()));
    }
    if(Stage==3 && !Started)
    {
        AColdSteelPickup* Drop=nullptr;
        const FString Id=Leather(W,&Drop);
        if(!Drop)return false;
        auto* Collector=Remote;
        auto* PS=Remote->GetPlayerState<AColdSteelPlayerState>();
        auto* Inventory=PS?PS->GetShadowModel():nullptr;
        if(W->GetNetMode()==NM_ListenServer)
        {
            Collector=Cast<ABriarWireController>(W->GetFirstPlayerController());
            PS=nullptr; Inventory=Model;
        }
        if(!Collector||!Inventory)return false;
        auto* Char=Cast<AFPSGAMECharacter>(Collector->GetPawn());
        if(!Char)return false;
        if(Elapsed<.45f)
        {
            if(Inventory->RuntimePawn()!=Char)Inventory->AttachPawn(Char);
            Position(Char,Drop->GetActorLocation().X+90.f,Drop->GetActorLocation().Y,180);
            return false;
        }
        Started=true;
        const int32 Before=CountLeather(Inventory);
        FString Message;
        const bool First=Shared->Pickup(Inventory,PS,Drop,true,Message);
        FString Repeat;
        const bool Second=Shared->Pickup(Inventory,PS,Drop,true,Repeat);
        UE_LOG(LogTemp,Display,TEXT("GA_PICKUP item=%s accepted=%d repeat=%d delta=%d message=%s"),
            *Id,int32(First),int32(Second),CountLeather(Inventory)-Before,*Message);
    }
    if(Stage!=2 && Stage!=3 && !Started && Elapsed>.65f && Combat)
    {
        Combat->SetTarget(P);
        if(auto* AI=Cast<AMonsterAIController>(Unit->GetController()))AI->SetEncounterTarget(P);
        if(!Combat->IsBusy())Combat->SetLocomotion(false,false);
        if(Stage==8)P->GetCharacterMovement()->Velocity=FVector(337.5f,0,0);
        Started=Combat->TryAttack(P);
        if(Started)UE_LOG(LogTemp,Display,TEXT("GA_FIRE case=%s t=%.3f"),Labels[Stage],Now);
    }
    if(Stage==7 && Started && Elapsed>1.f && Combat && Combat->IsBusy())
        if(auto* Bear=Cast<AGrizzlyBearMonster>(Unit))Bear->CancelMonsterAttack();
    return false;
}
}
