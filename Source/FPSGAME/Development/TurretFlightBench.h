#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/Pawn.h"
#include "../Monsters/MonsterAIContract.h"
#include "TurretFlightBench.generated.h"

// Opt-in transient test map actors. No profile, construction or save-game transactions.
UCLASS(Transient,NotBlueprintable)
class ATurretFlightBenchMode final : public AGameModeBase
{
    GENERATED_BODY()
public:
    ATurretFlightBenchMode();
    virtual void BeginPlay() override;
};

UCLASS(Transient,NotBlueprintable)
class ATurretFlightPlate final : public APawn, public IMonsterAIContract
{
    GENERATED_BODY()
public:
    ATurretFlightPlate();
    virtual bool IsMonsterDead() const override {return false;}
    virtual float TakeDamage(float Amount,const FDamageEvent& Event,AController* InstigatorController,AActor* Causer) override;
};

UCLASS(Transient,NotBlueprintable)
class ATurretFlightBench final : public AActor
{
    GENERATED_BODY()
public:
    ATurretFlightBench();
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
private:
    TArray<TWeakObjectPtr<class AVillageSmartTurret>> Towers;
    TWeakObjectPtr<class ACameraActor> Camera;
    TWeakObjectPtr<class AStaticMeshActor> Occluder;
    TArray<int32> Levels;
    void SetLevel(int32 Count);
    void Finish();
    double Started=0,Previous=0,StageStart=0;
    int32 Index=-1;
    bool bReady=false,bFinished=false;
};
