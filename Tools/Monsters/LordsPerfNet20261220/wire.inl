// Built solely into the isolated local UDP fixture. Only the test clock is
// coordinated externally. E, launch, gun hit and monster states use real RPCs.
#include "FPSGAMEPlayerController.h"
#include "Monsters/ShadowWidowLord.h"
#include "Monsters/ChestSerpentElite.h"
#include "Monsters/MonsterCombatComponent.h"
#include "Monsters/MonsterAIController.h"
#include "Monsters/FatZombieAnimInstance.h"
#include "Components/BoxComponent.h"
#include "Components/SphereComponent.h"
#include "Engine/NetDriver.h"
#include "EngineUtils.h"
#include "Combat/FPSAttackQuery.h"
#include "Combat/RangedAttackQuery.h"
#include "UI/ColdSteelWorldInteraction.h"
#include "Kismet/GameplayStatics.h"
namespace LordWire
{
static double Clock(){return double(FDateTime::UtcNow().GetTicks())/10000000.;}
static FVector BoxAt(0.,0.,90.);
static double Zero=0.;
static bool Ready=false;
static bool Enabled(){return FParse::Param(FCommandLine::Get(),TEXT("LordsUDP"));}
static FString Path(){FString V;FParse::Value(FCommandLine::Get(),TEXT("LordRun="),V);return V;}
static void Log(const FString& Msg)
{
    FString Key;FParse::Value(FCommandLine::Get(),TEXT("LordPeer="),Key);
    const FString Line=FString::Printf(TEXT("%.5f\t%s\n"),Zero>0.?Clock()-Zero:0.,*Msg);
    FFileHelper::SaveStringToFile(Line,*(Path()/Key+TEXT(".tsv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM,&IFileManager::Get(),FILEWRITE_Append);
}
static void Lag(UWorld* W)
{
#if DO_ENABLE_NET_TEST
    if(auto* Driver=W->GetNetDriver())
    {
        int32 Ms=0;FParse::Value(FCommandLine::Get(),TEXT("LordLag="),Ms);
        FPacketSimulationSettings Conf;Conf.PktLag=Ms;Driver->SetPacketSimulationSettings(Conf);
        Log(FString::Printf(TEXT("DRIVER %s lag=%d mode=%d"),*GetNameSafe(Driver),Ms,int32(W->GetNetMode())));
    }
#else
    Log(TEXT("DRIVER NO_EMULATION"));
#endif
}
static FShadowSundialCue& Cue(AShadowWidowLord* A){return *FindFProperty<FStructProperty>(A->GetClass(),TEXT("Dial"))->ContainerPtrToValuePtr<FShadowSundialCue>(A);}
static void StopAI(ACharacter* A)
{
    if(auto* C=Cast<AMonsterAIController>(A->GetController()))C->SetDecisionEnabled(false);
    A->GetCharacterMovement()->DisableMovement();
}
static void Watch(UWorld* W,bool Host)
{
    static TMap<TWeakObjectPtr<AActor>,int> Prev;
    static int MaxActive=0;
    int Active=0;
    for(TActorIterator<AChestSerpentElite> It(W);It;++It)
    {
        auto* A=*It;int Stage=A->IsDisguised()?1:A->IsEmerging()?2:3;
        int& Old=Prev.FindOrAdd(A);
        if(Old!=Stage){Old=Stage;Log(FString::Printf(TEXT("CHEST %d visible=%d hp=%.0f"),Stage,A->GetMesh()->IsVisible(),A->Health));}
    }
    for(TActorIterator<AShadowWidowLord> It(W);It;++It)
    {
        auto* A=*It;const auto& D=Cue(A);
        const bool Playing=A->State==ENurseState::Attack&&D.Started>=0.;
        const int Stage=Playing?int(D.Serial)*100+10+D.StitchPhase:1;
        if(Playing)++Active;
        int& Old=Prev.FindOrAdd(A);
        if(Old!=Stage)
        {
            Old=Stage;auto* Anim=Cast<UFatZombieAnimInstance>(A->GetMesh()->GetAnimInstance());
            const FString S=Anim?GetNameSafe(Anim->ActiveClip):TEXT("none");
            Log(FString::Printf(TEXT("BOSS x=%.0f serial=%d state=%d kind=%s phase=%d clip=%s hp=%.1f age=%.3f"),A->GetActorLocation().X,int(D.Serial),int(A->State),
                D.bSuture?TEXT("pin"):D.bVeil?TEXT("curtain"):D.bCinder?TEXT("fire"):TEXT("dial"),int(D.StitchPhase),*S,A->Health,
                D.Started>=0.?W->GetGameState()->GetServerWorldTimeSeconds()-D.Started:0.));
        }
    }
    if(Active>MaxActive){MaxActive=Active;Log(FString::Printf(TEXT("CONCURRENT %d"),MaxActive));}
}
static void Aim(APlayerController* PC,FVector Target)
{
    if(auto* P=Cast<AFPSGAMECharacter>(PC->GetPawn()))
    {
        PC->bShowMouseCursor=false;
        PC->SetControlRotation((Target-P->GetMeleeAimTransform().GetLocation()).Rotation());
    }
}
static void ObserveClient(UWorld* W,ELevelTick Type,float Delta)
{
    if(!Enabled()||!W||W->GetNetMode()!=NM_Client||!W->GetGameState())return;
    auto* PC=Cast<AFPSGAMEPlayerController>(W->GetFirstPlayerController());
    if(!PC||!PC->IsLocalController())return;
    auto* P=Cast<AFPSGAMECharacter>(PC->GetPawn());auto* PS=PC->GetPlayerState<AColdSteelPlayerState>();
    if(!P||!PS)return;
    if(!Ready)
    {
        Ready=true;Lag(W);Log(TEXT("CLIENT_READY"));
        P->GetCharacterMovement()->DisableMovement();
    }
    if(!Zero)
    {
        static bool Loaded=false;
        if(!Loaded)
        {
            Aim(PC,BoxAt);
            int Count=0;
            for(TActorIterator<AShadowWidowLord> It(W);It;++It)if(It->GetMesh()->GetSkeletalMeshAsset())++Count;
            if(Count!=3)return;
            TActorIterator<AChestSerpentElite> Chest(W);
            if(!Chest||!Chest->IsDisguised()||!ColdSteelWorldInteraction::IsFocused(P,*Chest))return;
            FString Key;FParse::Value(FCommandLine::Get(),TEXT("LordPeer="),Key);
            Loaded=FFileHelper::SaveStringToFile(TEXT("ready"),*(Path()/Key+TEXT(".ready")));
            Log(TEXT("REPLICATED_READY"));
        }
        FString S;if(FFileHelper::LoadFileToString(S,*(Path()/TEXT("clock"))))Zero=FCString::Atod(*S);return;
    }
    const double T=Clock()-Zero;
    static bool Open=false,Fired=false,Finished=false;
    Watch(W,false);
    if(T<4.7)
    {
        Aim(PC,BoxAt);
        for(TActorIterator<AChestSerpentElite> It(W);It&&!Open;++It)if(T>=3.)
        {
            Open=true;
            Log(FString::Printf(TEXT("OPEN_SEND focus=%d closed=%d"),ColdSteelWorldInteraction::IsFocused(P,*It),It->IsDisguised()));
            PC->ServerOpenSerpentChest(*It);
        }
    }
    const bool Side=FParse::Param(FCommandLine::Get(),TEXT("LordSide"));
    const bool Late=FParse::Param(FCommandLine::Get(),TEXT("LordLate"));
    const bool Shooter=Side==(P->GetActorLocation().Y>0.);
    for(TActorIterator<AShadowWidowLord> It(W);It&&T>5.;++It)
    {
        auto* A=*It;if(FMath::Abs(A->GetActorLocation().X-825.)>35.)continue;
        const auto& D=Cue(A);
        const FVector Knot=A->GetMesh()->GetSocketLocation(TEXT("SW_Plumb"))+A->GetActorForwardVector()*6.8-FVector::UpVector*3.5;
        Aim(PC,Knot);
        if(!Shooter||Fired||D.StitchPhase!=1||D.Started<0.)continue;
        const double Age=W->GetGameState()->GetServerWorldTimeSeconds()-D.Started;
        const auto* Anim=Cast<UFatZombieAnimInstance>(A->GetMesh()->GetAnimInstance());
        const double Presented=Anim?Anim->ClipTime:Age;
        if(Presented<(Late?2.435:1.65))continue;
        const FVector Eye=P->GetPawnViewLocation(),Dir=(Knot-Eye).GetSafeNormal();
        FHitResult Hit;FFPSAttackQuery Q(SCENE_QUERY_STAT(LordsShot),true,P);
        if(!RangedAttackQuery::LineTraceSingle(W,P,Hit,Eye,Eye+Dir*1450.,ECC_Visibility,Q)||Hit.GetActor()!=A)continue;
        Fired=true;
        const FString Instance=TEXT("LordsQbz");
        FColdSteelNetHitReport R;R.Target=A;R.AimOrigin=Eye;R.Direction=Dir;R.ImpactPoint=Hit.ImpactPoint;
        R.HitNormal=Hit.ImpactNormal;R.BoneName=Hit.BoneName;R.HitComponent=Hit.GetComponent()?Hit.GetComponent()->GetFName():NAME_None;
        R.ItemDefinition=TEXT("ue_qbz191");R.ItemInstance=Instance;R.Flags=(1<<1)|(1<<6);R.FireSequence=1;R.ClaimedDamage=18;R.ConvergenceRounds=1;
        R.ClientFireTime=W->GetGameState()->GetServerWorldTimeSeconds();
        Log(FString::Printf(TEXT("SHOT_SEND age=%.3f view=%.3f eye=%s impact=%s knot=%s component=%s"),Age,Presented,*Eye.ToString(),*Hit.ImpactPoint.ToString(),*Knot.ToString(),*R.HitComponent.ToString()));
        PS->ServerRememberGenericLaunch(P,Instance,1,1);
        PS->ServerReportHit(R);
    }
    if(T>14.5&&!Finished){Finished=true;Log(TEXT("CLIENT_DONE"));FPlatformMisc::RequestExit(false);}
}
}
