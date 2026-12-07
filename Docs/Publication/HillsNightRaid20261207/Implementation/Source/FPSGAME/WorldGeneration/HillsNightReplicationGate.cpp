#include "HillsNightReplicationGate.h"
#include "HillsNightRaidSubsystem.h"
#include "../Monsters/NurseZombie.h"
#include "../Monsters/WolfMonster.h"
#include "../Monsters/HundredEyedSlagMonster.h"
#include "../Monsters/SpiralPillarM14.h"
#include "../Monsters/PoisonMaggotMonster.h"
#include "../Monsters/FleshHandMonster.h"
#include "../Monsters/HandBrainMonster.h"
#include "../Monsters/VortexCofferM25.h"
#include "../Monsters/BoundCongregate.h"
#include "../Monsters/M10Mawcrawler.h"
#include "../Monsters/RootCrownRigPreview.h"
#include "../Monsters/M66IncineratorMonster.h"
#include "../Monsters/HeQueMonster.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"

AHillsNightReplicationGate::AHillsNightReplicationGate()
{
    bReplicates=true;bOnlyRelevantToOwner=true;bNetLoadOnClient=false;
    PrimaryActorTick.bCanEverTick=true;PrimaryActorTick.bStartWithTickEnabled=false;
    PrimaryActorTick.TickInterval=.1f;
}
void AHillsNightReplicationGate::BeginPlay()
{
    Super::BeginPlay();
    SetActorTickEnabled(GetNetMode()==NM_Client);
}
void AHillsNightReplicationGate::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    const auto* PC=Cast<APlayerController>(GetOwner());
    auto* Raid=GetWorld()->GetSubsystem<UHillsNightRaidSubsystem>();
    if(!PC||!PC->IsLocalController()||!Raid||!Raid->PrepareClientAdmission())return;
    ServerAssetsPrepared();SetActorTickEnabled(false);
}
void AHillsNightReplicationGate::ServerAssetsPrepared_Implementation()
{
    // RPC ownership ties this acknowledgement to this connection and this world.
    const auto* PC=Cast<APlayerController>(GetOwner());
    if(!PC||PC->GetWorld()!=GetWorld()||!GetWorld()->GetSubsystem<UHillsNightRaidSubsystem>())return;
    bPrepared=true;
    ClientAdmissionConfirmed();
    UE_LOG(LogTemp,Display,TEXT("HILLS_RAID client resources acknowledged player=%s"),*PC->GetName());
}
void AHillsNightReplicationGate::ClientAdmissionConfirmed_Implementation()
{
    if(auto* Raid=GetWorld()->GetSubsystem<UHillsNightRaidSubsystem>())Raid->ConfirmClientAdmission();
}
void UHillsNightRaidSubsystem::UpdateReplicationGates()
{
    if(GetWorld()->GetNetMode()==NM_Standalone)return;
    for(auto It=ReplicationGates.CreateIterator();It;++It)
        if(!It.Key().IsValid()||It.Key()->IsActorBeingDestroyed())
        {if(It.Value().IsValid())It.Value()->Destroy();It.RemoveCurrent();}
    for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
        if(auto* PC=It->Get();PC&&!PC->IsLocalController())
        {
            auto& Gate=ReplicationGates.FindOrAdd(PC);
            if(Gate.IsValid())continue;
            FActorSpawnParameters Params;Params.Owner=PC;Params.ObjectFlags|=RF_Transient;
            Gate=GetWorld()->SpawnActor<AHillsNightReplicationGate>(AHillsNightReplicationGate::StaticClass(),Params);
        }
}
bool UHillsNightRaidSubsystem::IsViewerPrepared(const AActor* Viewer) const
{
    if(!bEnabled)return true;
    const auto* PC=Cast<APlayerController>(Viewer);
    if(PC&&PC->IsLocalController())return true;
    const auto* Gate=ReplicationGates.Find(const_cast<APlayerController*>(PC));
    return Gate&&Gate->IsValid()&&Gate->Get()->IsPrepared();
}
namespace
{
bool CanReplicateRaider(const AActor& Monster,const AActor* Viewer)
{
    if (!Monster.ActorHasTag(TEXT("HillsNightRaider")) && !Monster.ActorHasTag(TEXT("HillsNightSummon"))) return true;
    const auto* Raid=Monster.GetWorld()->GetSubsystem<UHillsNightRaidSubsystem>();
    return !Raid || Raid->IsViewerPrepared(Viewer);
}
}

bool ANurseZombie::IsNetRelevantFor(const AActor* RealViewer,const AActor* ViewTarget,const FVector& SrcLocation) const
{
    return CanReplicateRaider(*this,RealViewer) && Super::IsNetRelevantFor(RealViewer,ViewTarget,SrcLocation);
}

bool AWolfMonster::IsNetRelevantFor(const AActor* RealViewer,const AActor* ViewTarget,const FVector& SrcLocation) const
{
    return CanReplicateRaider(*this,RealViewer) && Super::IsNetRelevantFor(RealViewer,ViewTarget,SrcLocation);
}

bool AHundredEyedSlagMonster::IsNetRelevantFor(const AActor* RealViewer,const AActor* ViewTarget,const FVector& SrcLocation) const
{
    return CanReplicateRaider(*this,RealViewer) && Super::IsNetRelevantFor(RealViewer,ViewTarget,SrcLocation);
}

bool ASpiralPillarM14::IsNetRelevantFor(const AActor* RealViewer,const AActor* ViewTarget,const FVector& SrcLocation) const
{
    return CanReplicateRaider(*this,RealViewer) && Super::IsNetRelevantFor(RealViewer,ViewTarget,SrcLocation);
}

bool APoisonMaggotMonster::IsNetRelevantFor(const AActor* RealViewer,const AActor* ViewTarget,const FVector& SrcLocation) const
{
    return CanReplicateRaider(*this,RealViewer) && Super::IsNetRelevantFor(RealViewer,ViewTarget,SrcLocation);
}

bool AFleshHandMonster::IsNetRelevantFor(const AActor* RealViewer,const AActor* ViewTarget,const FVector& SrcLocation) const
{
    return CanReplicateRaider(*this,RealViewer) && Super::IsNetRelevantFor(RealViewer,ViewTarget,SrcLocation);
}

bool AHandBrainMonster::IsNetRelevantFor(const AActor* RealViewer,const AActor* ViewTarget,const FVector& SrcLocation) const
{
    return CanReplicateRaider(*this,RealViewer) && Super::IsNetRelevantFor(RealViewer,ViewTarget,SrcLocation);
}

bool AVortexCofferM25::IsNetRelevantFor(const AActor* RealViewer,const AActor* ViewTarget,const FVector& SrcLocation) const
{
    return CanReplicateRaider(*this,RealViewer) && Super::IsNetRelevantFor(RealViewer,ViewTarget,SrcLocation);
}

bool ABoundCongregate::IsNetRelevantFor(const AActor* RealViewer,const AActor* ViewTarget,const FVector& SrcLocation) const
{
    return CanReplicateRaider(*this,RealViewer) && Super::IsNetRelevantFor(RealViewer,ViewTarget,SrcLocation);
}

bool AM10Mawcrawler::IsNetRelevantFor(const AActor* RealViewer,const AActor* ViewTarget,const FVector& SrcLocation) const
{
    return CanReplicateRaider(*this,RealViewer) && Super::IsNetRelevantFor(RealViewer,ViewTarget,SrcLocation);
}

bool ARootCrownRigPreview::IsNetRelevantFor(const AActor* RealViewer,const AActor* ViewTarget,const FVector& SrcLocation) const
{
    return CanReplicateRaider(*this,RealViewer) && Super::IsNetRelevantFor(RealViewer,ViewTarget,SrcLocation);
}

bool AM66IncineratorMonster::IsNetRelevantFor(const AActor* RealViewer,const AActor* ViewTarget,const FVector& SrcLocation) const
{
    return CanReplicateRaider(*this,RealViewer) && Super::IsNetRelevantFor(RealViewer,ViewTarget,SrcLocation);
}

bool AHeQueMonster::IsNetRelevantFor(const AActor* RealViewer,const AActor* ViewTarget,const FVector& SrcLocation) const
{
    return CanReplicateRaider(*this,RealViewer) && Super::IsNetRelevantFor(RealViewer,ViewTarget,SrcLocation);
}
