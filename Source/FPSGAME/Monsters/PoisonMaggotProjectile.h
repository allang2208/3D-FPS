#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Components/ActorComponent.h"
#include "PoisonMaggotProjectile.generated.h"
class UStaticMeshComponent; class APoisonMaggotMonster;
/** Swept visible venom droplet; one authoritative collision and no homing. */
UCLASS()
class FPSGAME_API APoisonMaggotProjectile : public AActor
{
 GENERATED_BODY()
public:
 APoisonMaggotProjectile();
 virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
 UFUNCTION(NetMulticast,Unreliable) void MulticastImpact(const FHitResult& Hit,FVector_NetQuantize Incoming);
 void Launch(APoisonMaggotMonster* Source,FVector Direction,float Speed,float Range,float Damage,float Chance);
 virtual void Tick(float Dt) override;
 UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Visual;
private:
 void UpdateLiquidVisual(float DeltaTime, const FVector& Start, const FVector& End);
 UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> LiquidCore;
 FRandomStream VisualRandom;
 float VisualAge=0,VisualPhase=0,NextTrail=0;
 int32 TrailCount=0;
 TWeakObjectPtr<APoisonMaggotMonster> Shooter;
 UPROPERTY(Replicated) FVector Velocity;
 FVector LastVisualLocation=FVector::ZeroVector;
 bool bHasVisualLocation=false;
 float Remaining=0,HitDamage=0,PoisonChance=0;
};
/** Shared poison: first tick at one second, a layer decays every five seconds. */
UCLASS(ClassGroup=Combat,meta=(BlueprintSpawnableComponent))
class FPSGAME_API UMaggotPoisonComponent : public UActorComponent
{
 GENERATED_BODY()
public:
 UMaggotPoisonComponent();
 void AddStack(AActor* Source);
 void AddStacks(AActor* Source,int32 Count);
 /** 复活/净化钩子：清空全部中毒层数与计时（旧 _reviveInPlace 的 _poisonStacks=0）。 */
 void ClearPoison();
 virtual void TickComponent(float Dt,ELevelTick Type,FActorComponentTickFunction* Tick) override;
 UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="Poison") int32 Stacks=0;
 UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="Poison") int32 TicksApplied=0;
 float GetDecayRemaining() const {return Stacks>0?DecayLeft:0.f;}
 float GetDecayDuration() const {return DecayDuration;}
private:
 TWeakObjectPtr<AController> DamageInstigator;
 TWeakObjectPtr<AActor> DamageSource;
 friend class UFPSStatusReplicationComponent;
 float NextTick=1,DecayLeft=5,DecayDuration=5;
};
