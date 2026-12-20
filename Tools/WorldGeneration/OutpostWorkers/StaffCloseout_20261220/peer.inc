#include "../WorldGeneration/FishingCabinFisher.h"
#include "EngineUtils.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "Containers/Ticker.h"
#include "HAL/IConsoleManager.h"
namespace StaffPeer
{
struct FProbe
{
    TWeakObjectPtr<AFishingCabinFisher> Actor;
    double Start=FPlatformTime::Seconds(),Joined=-1.,Last=-1.;
    int32 Stage=-1;
    bool Tick(float)
    {
        const double T=FPlatformTime::Seconds();
        if(T>Start+260. || (Joined>0. && T>Joined+37.))
        {
            UE_LOG(LogTemp,Display,TEXT("FCNET end stage=%d"),Stage);
            FPlatformMisc::RequestExit(false);
            return false;
        }
        for(const auto& C:GEngine->GetWorldContexts())
        {
            auto* W=C.World();
            if(!W || !W->IsGameWorld() || !W->HasBegunPlay() || W->GetNetMode()==NM_Standalone ||
                !W->GetMapName().Contains(TEXT("DayNight_Lighting")))continue;
            const bool Client=W->GetNetMode()==NM_Client;
            if(Client!=FParse::Param(FCommandLine::Get(),TEXT("WFGuest"))) continue;
            auto* TravelProp=FindFProperty<FStructProperty>(AFishingCabinFisher::StaticClass(),TEXT("Travel"));
            auto* HorseProp=FindFProperty<FStructProperty>(AFishingCabinFisher::StaticClass(),TEXT("HorseId"));
            bool Arrived=false;
            for(auto It=W->GetPlayerControllerIterator();It;++It)
                if(It->Get() && It->Get()->GetPawn() && !It->Get()->IsLocalController())Arrived=true;
            const FVector Dock(655.,240.,10.);
            if(!Actor.IsValid() && !Client)
            {
                FActorSpawnParameters P;
                P.ObjectFlags=RF_Transient;
                P.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
                Actor=W->SpawnActor<AFishingCabinFisher>(Dock,FRotator::ZeroRotator,P);
                if(!Actor.IsValid())continue;
                // Supply deterministic travel snapshots only. Keep the actual client, residency, pose and replication paths.
                Actor->SetActorTickEnabled(false);
                *HorseProp->ContainerPtrToValuePtr<FGuid>(Actor.Get())=FGuid(0x46434142,99,88,77);
                UE_LOG(LogTemp,Display,TEXT("FCNET ready"));
            }
            if(Client && !Actor.IsValid())
            {
                for(TActorIterator<AFishingCabinFisher> It(W);It;++It){Actor=*It;break;}
            }
            if(!Actor.IsValid())continue;
            if((Client||Arrived) && Joined<0.) Joined=T;
            const double Age=Joined<0.?0.:T-Joined;
            auto& Tr=*TravelProp->ContainerPtrToValuePtr<FFisherTravel>(Actor.Get());
            const auto& Horse=*HorseProp->ContainerPtrToValuePtr<FGuid>(Actor.Get());
            if(!Client)
            {
                const int32 Step=Age<15.?0:Age<18.?1:Age<24.?2:Age<28.?3:4;
                if(Stage!=Step)
                {
                    Stage=Step;
                    const EFisherTask Tasks[]={EFisherTask::Fishing,EFisherTask::MountHome,EFisherTask::RideToInn,EFisherTask::DismountInn,EFisherTask::Rest};
                    Tr.Task=Tasks[Stage];Tr.Duration=Stage==0?640.f:Stage==2?6.f:Stage==4?800.f:2.f;
                    Tr.Since=W->GetTimeSeconds();Tr.bSeated=Stage==4;
                    Tr.Feet=FVector_NetQuantize10(Dock+FVector(100.*Step,0.,0.));
                    Tr.Hooves=FVector_NetQuantize10(Dock+FVector(100.*Step,90.,0.));
                    Tr.Speed=Step==2 ? 450.f:0.f;
                    Actor->ForceNetUpdate();
                }
            }
            else if(Tr.Task==EFisherTask::Rest) Stage=4;
            if(T>Last+.33)
            {
                Last=T;
                int Models=0,Visible=0;
                TInlineComponentArray<USkeletalMeshComponent*> Parts(Actor.Get());
                for(auto* Part:Parts)
                    if(Part && Part->GetSkeletalMeshAsset()){++Models;Visible+=Part->IsVisible()?1:0;}
                UE_LOG(LogTemp,Display,TEXT("FCNET sample mode=%d task=%d id=%d models=%d visible=%d seated=%d x=%.1f since=%.3f"),
                    int32(W->GetNetMode()),int32(Tr.Task),int32(Horse==FGuid(0x46434142,99,88,77)),Models,Visible,int32(Tr.bSeated),Tr.Feet.X,Tr.Since);
            }
        }
        return true;
    }
};
static FAutoConsoleCommand ProbeCommand(TEXT("fps.Test.StaffCloseout"),TEXT("Private fisher snapshot probe"),
    FConsoleCommandDelegate::CreateLambda([]()
    {
        if(!FParse::Param(FCommandLine::Get(),TEXT("nullrhi")) || !FParse::Param(FCommandLine::Get(),TEXT("StaffCloseoutPeer")) ||
           !FPaths::ConvertRelativePathToFull(FPaths::ProjectDir()).Contains(TEXT("/StaffCloseout_20261220/FisherPeer/")) ||
           !FPaths::IsUnderDirectory(FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir()),
                FPaths::ConvertRelativePathToFull(FPaths::ProjectDir()/TEXT("Saved/Automation/WorkerFitPeers"))))return;
        auto Probe=MakeShared<FProbe>();
        FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Probe](float Dt){return Probe->Tick(Dt);}),.05f);
    }));
}
