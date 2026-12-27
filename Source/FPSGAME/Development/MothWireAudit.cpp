#include "MothWireAudit.h"
#include "../Monsters/CrimsonAntlerMoth.h"
#include "../Monsters/MonsterAIController.h"
#include "Components/BoxComponent.h"
#include "Engine/NetDriver.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Misc/CommandLine.h"

namespace MothWire
{
	bool Enabled()
	{
#if WITH_EDITOR
		static const bool EnabledFlag=FParse::Param(FCommandLine::Get(),TEXT("MothCombatWire"));
		return EnabledFlag;
#else
		return false;
#endif
	}
	constexpr int32 Complete=0x7ff;
}

AMothWireMode::AMothWireMode()
{
	PlayerControllerClass=AMothWireController::StaticClass();
	DefaultPawnClass=AMothWireProbe::StaticClass();
}
void AMothWireMode::BeginPlay()
{
	Super::BeginPlay();
	if(!MothWire::Enabled()) return;
	AActor* Stage=GetWorld()->SpawnActor<AActor>();
	auto* Floor=NewObject<UBoxComponent>(Stage,TEXT("MothWireStage"));
	Stage->SetRootComponent(Floor);
	Floor->SetBoxExtent(FVector(3200,3200,50));
	Floor->SetWorldLocation(FVector(0,0,950));
	Floor->SetCollisionProfileName(TEXT("BlockAll"));
	Floor->RegisterComponent();
	if(GetWorld()->GetNetDriver()) UE_LOG(LogTemp,Display,TEXT("MOTH_WIRE_READY"));
}
float AMothWireProbe::TakeDamage(float Amount,const FDamageEvent& Event,AController* ControllerInstigator,AActor* Source)
{
	if (MothWire::Enabled() && Cast<ACrimsonAntlerMoth>(Source) && Amount>0.f)
	{
		++Hits;
		return Amount;
	}
	return Super::TakeDamage(Amount,Event,ControllerInstigator,Source);
}

void AMothWireController::ServerMothReport_Implementation(int32 Snapshot,int32 LocalHits,int32 FogX)
{
	if(!MothWire::Enabled() || IsLocalController()) return;
	Peer=Snapshot;
	Good &= LocalHits==0 && (FogX<0 || FMath::Abs(FogX-560)<=4);
}
void AMothWireController::ClientMothDone_Implementation(bool Passed)
{
	if (!MothWire::Enabled()) return;
	UE_LOG(LogTemp,Display,TEXT("MOTH_WIRE_CLIENT passed=%d mask=%x"),Passed,Observed);
	ExitAt=GetWorld()->GetRealTimeSeconds()+.4;
}
void AMothWireController::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!MothWire::Enabled() || !GetWorld()->GetNetDriver()) return;
	const double Now=GetWorld()->GetRealTimeSeconds();
	if(ExitAt>0)
	{
		if (Now>ExitAt) FPlatformMisc::RequestExit(false);
		return;
	}
	auto* Probe=Cast<AMothWireProbe>(GetPawn());
	if (!Probe) return;
	using S=ECrimsonAntlerMothState;
	if (!HasAuthority())
	{
		if(!IsLocalController()) return;
		if (!Subject.IsValid())
			for(TActorIterator<ACrimsonAntlerMoth> It(GetWorld());It;++It) { Subject=*It;break; }
		auto* M=Subject.Get();
		if(!M || M->HasAuthority()) return;
		const int32 Before=Observed;
		if (M->IsAttackingState() && M->MotionAge()>=0.f && M->MotionAge()<=2.4f)
			Observed|=1<<(int32(M->State)-int32(S::AttackAntlerRam));
		const double ServerTime=M->CurrentSyncedServerTime();
		if(M->Front.Alive(ServerTime) && M->Front.Kind>=1 && M->Front.Kind<=3)
			Observed|=1<<(4+M->Front.Kind);
		if(M->Pollen.Alive(ServerTime) && FMath::IsNearlyEqual(M->Pollen.Radius,260.f) &&
			FMath::IsNearlyEqual(M->Pollen.Duration,2.8f)) Observed|=256;
		if ((Observed&256) && !M->Pollen.Alive(ServerTime)) Observed|=512;
		if (M->State==S::AttackDive && M->GetActorLocation().X>125.) Observed|=1024;
		if(Peer<0 || Observed!=Before)
		{
			Peer=Observed;
			ServerMothReport(Observed,Probe->Hits,M->HasActiveMistZone()?FMath::RoundToInt(M->GetMistZoneCenter().X):-1);
			UE_LOG(LogTemp,Display,TEXT("MOTH_WIRE_RECV bits=%x attack=%d age=%.3f local_hits=%d"),Observed,int32(M->State),M->MotionAge(),Probe->Hits);
		}
		return;
	}
	if (IsLocalController())
	{
		if (Phase<0)
		{
			Probe->GetCharacterMovement()->DisableMovement();
			Probe->SetActorLocation(FVector(0,2200,1100));
			Phase=0;
		}
		return;
	}
	if (!Subject.IsValid())
	{
		Probe->GetCharacterMovement()->DisableMovement();
		Probe->SetActorLocation(FVector(600,0,1100));
		auto* M=GetWorld()->SpawnActor<ACrimsonAntlerMoth>(FVector(0,0,1091),FRotator::ZeroRotator);
		if (!M) return;
		Subject=M;
		if (auto* AI=Cast<AMonsterAIController>(M->GetController())) AI->SetDecisionEnabled(false);
		NextAt=Now+.5;
		return;
	}
	if (Peer<0 || Now<NextAt) return;
	auto* M=Subject.Get();
	constexpr float Range[]={200,235,420,560,1100};
	constexpr float Delay[]={1.65f,1.85f,1.75f,4.25f,2.60f};
	constexpr int32 Expected[]={1,2,1,6,1};
	if(Phase>=0)
	{
		const int32 Hits=Probe->Hits-HitBase;
		Good &= Hits==Expected[Phase];
		UE_LOG(LogTemp,Display,TEXT("MOTH_WIRE_HITS phase=%d received=%d expected=%d"),Phase,Hits,Expected[Phase]);
	}
	++Phase;
	if(Phase==5)
	{
		const bool Passed=Good && Peer==MothWire::Complete;
		UE_LOG(LogTemp,Display,TEXT("MOTH_WIRE_HOST passed=%d mask=%x udp=%d hits=%d"),Passed,Peer,GetWorld()->GetNetDriver()!=nullptr,Probe->Hits);
		ClientMothDone(Passed);
		ExitAt=Now+2.;
		return;
	}
	HitBase=Probe->Hits;
	M->SetActorLocationAndRotation(FVector(0,0,1091),FRotator::ZeroRotator);
	Probe->SetActorLocation(FVector(Range[Phase],0,1100));
	M->TriggerStateForAudit(S(int32(S::AttackAntlerRam)+Phase),Probe);
	NextAt=Now+Delay[Phase];
}
