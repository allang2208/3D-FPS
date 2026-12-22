#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "BriarHoodWire.generated.h"

class ABriarHoodMonster;
class ADrownedNunLord;

UCLASS(NotBlueprintable,Transient)
class ABriarWireClock : public AGameStateBase
{
    GENERATED_BODY()
public:
    virtual double GetServerWorldTimeSeconds() const override;
};

// Opt-in command-line only. The peer can acknowledge readiness but never supplies hits.
UCLASS(NotBlueprintable,Transient)
class ABriarWireController : public APlayerController
{
    GENERATED_BODY()
public:
    virtual void Tick(float Dt) override;
    UFUNCTION(Server,Reliable) void ServerBriarReady();
    UFUNCTION(Client,Reliable) void ClientBriarFinish();
    bool bReady=false;
private:
#if WITH_EDITOR
    void ReadNun();
    float LastWard=-1.f;
    double LastBurst=-1.;
    uint8 LastFlying=0;
#endif
    int32 LastSerial=-1,LastDisplay=-1;
    bool bNetSet=false;
    double ExitTime=-1.;
};

UCLASS(NotBlueprintable,Transient)
class ABriarWireMode : public AGameModeBase
{
    GENERATED_BODY()
public:
    ABriarWireMode();
    virtual void BeginPlay() override;
    virtual void Tick(float Dt) override;
private:
#if WITH_EDITOR
    TWeakObjectPtr<ADrownedNunLord> Nun;
    void TickNun();
    int32 Pulse=0;
    float PriorHP=0.f;
    float CaseHP=0.f;
    int32 Contacts=0;
#endif
    UPROPERTY() TObjectPtr<ABriarHoodMonster> Subject;
    UPROPERTY() TObjectPtr<ABriarWireController> Peer;
    UPROPERTY() TObjectPtr<AActor> Screen;
    double At=0,ExitTime=-1.;
    int32 Stage=-1,PrevCount=-1;
    bool bTriggered=false;
    void StartCase(int32 Index);
    void Finish(bool Success);
};
