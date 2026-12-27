#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/PlayerController.h"
#include "MothWireAudit.generated.h"

class ACrimsonAntlerMoth;

// Opt-in Entry-map fixture. It never needs the player's profile or a production level.
UCLASS(Transient, NotBlueprintable)
class AMothWireProbe final : public ACharacter
{
	GENERATED_BODY()
public:
	virtual float TakeDamage(float Amount,const FDamageEvent& Event,AController* ControllerInstigator,AActor* Source) override;
	int32 Hits=0;
};

UCLASS(Transient, NotBlueprintable)
class AMothWireController final : public APlayerController
{
	GENERATED_BODY()
public:
	virtual void Tick(float DeltaSeconds) override;
	UFUNCTION(Server,Reliable) void ServerMothReport(int32 Snapshot,int32 LocalHits,int32 FogX);
	UFUNCTION(Client,Reliable) void ClientMothDone(bool Passed);
private:
	TWeakObjectPtr<ACrimsonAntlerMoth> Subject;
	int32 Observed=0;
	int32 Peer=-1;
	int32 Phase=-1;
	int32 HitBase=0;
	double NextAt=0;
	double ExitAt=0;
	bool Good=true;
};

UCLASS(Transient, NotBlueprintable)
class AMothWireMode final : public AGameModeBase
{
	GENERATED_BODY()
public:
	AMothWireMode();
	virtual void BeginPlay() override;
};
