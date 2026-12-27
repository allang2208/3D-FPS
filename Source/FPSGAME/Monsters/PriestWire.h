#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/PlayerController.h"
#include "PriestWire.generated.h"

class ADarkHighPriestBoss;

// Explicit opt-in on the engine Entry map only. Uses disposable character and controller classes.
UCLASS(Transient,NotBlueprintable)
class APriestWireTarget final:public ACharacter
{
    GENERATED_BODY()
public:
    virtual float TakeDamage(float Amount,const FDamageEvent& Event,AController* InstigatorController,AActor* Source) override;
    int32 Count=0;
};

UCLASS(Transient,NotBlueprintable)
class APriestWireController final:public APlayerController
{
    GENERATED_BODY()
public:
    virtual void Tick(float DeltaSeconds) override;
    UFUNCTION(Server,Reliable) void ServerObservePriest(int32 Flags,int32 LocalHits,int32 Casts,int32 Breaks);
    UFUNCTION(Client,Reliable) void ClientPriestFinished(bool Passed);
private:
    TWeakObjectPtr<ADarkHighPriestBoss> Boss;
    double At=0.,EndAt=0.,Watchdog=0.;
    int32 Phase=-3,Seen=0,Remote=0,BaseCount=0,VoiceCount=0,BreakCount=0;
    bool Good=true,bReportedLock=false,bReportedTargetLoss=false;
};

UCLASS(Transient,NotBlueprintable)
class APriestWireMode final:public AGameModeBase
{
    GENERATED_BODY()
public:
    APriestWireMode();
    virtual void BeginPlay() override;
};
