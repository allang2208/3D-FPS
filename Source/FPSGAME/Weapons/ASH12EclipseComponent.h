#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "ASH12EclipseComponent.generated.h"

struct FColdSteelSkillShot;

USTRUCT()
struct FEclipseReadout
{
    GENERATED_BODY()
    UPROPERTY() FString Instance;
    UPROPERTY() uint8 Units=0;
    UPROPERTY() bool bBlast=false;
};

UCLASS()
class UASH12EclipseComponent final : public UActorComponent
{
    GENERATED_BODY()
public:
    UASH12EclipseComponent();
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    void Equip(const FString& Instance);
    void RefreshLight();
    bool Selected() const {return !Equipped.IsEmpty();}
    bool Explosive() const {return Selected() && State.Instance==Equipped && State.bBlast;}
    float Fraction() const {return Selected() && State.Instance==Equipped ? State.Units/60.f : 0.f;}
    bool Toggle();
    // Bound to the same local cue as a melee hit. One notification per resolved blast.
    FSimpleDelegate OnConfirmedBlast;

    // One authority entry per accepted shot, independent of how many contacts it makes.
    bool Launch(uint32 Sequence,const FColdSteelSkillShot& Shot,float BaseDamage);
    void Contact(uint32 Sequence,const FString& Instance,const FHitResult& Hit,bool bConfirmedTarget);
    bool HasBlast(uint32 Sequence) const;
    static bool IsTarget(AActor* Actor);
    static bool Surface(const FHitResult& Hit);
    // One authority budget for the entire original shot, including piercing contacts and both hops.
    int32 ClaimRoseLineRounds(const FColdSteelSkillShot& Shot,bool bKilled);
    bool BeginRoseLineChain(const FColdSteelSkillShot& Shot);
    // The single departure event carries both the moving light and the selected sound.
    void StartRoseLineTrace(int32 Id,const FVector& Start,const FVector& Aim,AActor* Target,bool bSecondHop);
    UFUNCTION(NetMulticast,Unreliable) void MulticastRoseLineStart(int32 Id,FVector_NetQuantize10 Start,
        FVector_NetQuantize10 Aim,AActor* Target,float ServerSeconds,uint8 Cue);
    void FinishRoseLineTrace(int32 Id,const FVector& Start,const FVector& End,const FVector& Normal,bool bTargetHit);
    UFUNCTION(NetMulticast,Unreliable) void MulticastRoseLineTrace(int32 Id,FVector_NetQuantize10 Start,FVector_NetQuantize10 End,
        FVector_NetQuantizeNormal Normal,bool bTargetHit,float ServerSeconds);

private:
    struct FTicket
    {
        FString Instance;
        double Expiry=0.;
        float Damage=0.f;
        TSharedPtr<const FColdSteelSkillShot> Blast;
    };
    FString Equipped;
    TMap<FString,uint8> Stored;
    TMap<uint32,FTicket> Pending;
    // Insertion consumes the single hit roll, even on a miss or a full magazine.
    struct FRoseLineClaim
    {
        FString Instance;
        double Expires=0.;
        bool bKillPaid=false;
        bool bChainStarted=false;
    };
    TMap<uint32,FRoseLineClaim> RoseLineClaims;
    double RoseLinePruneAt=0.;
    uint8 LastRoseSample=255;
    UPROPERTY(Transient) TObjectPtr<class UNiagaraSystem> ImpactEffect;
    UPROPERTY(Transient) TObjectPtr<class USoundBase> ImpactSound;
    UPROPERTY(Transient) TObjectPtr<class USoundAttenuation> ImpactAttenuation;
    UPROPERTY(ReplicatedUsing=OnRep_State) FEclipseReadout State;
    UFUNCTION() void OnRep_State();
    UFUNCTION(Server,Reliable) void ServerMode(const FString& Instance,bool bEnable);
    UFUNCTION(NetMulticast,Unreliable) void MulticastImpact(FVector_NetQuantize10 Point,FVector_NetQuantizeNormal Normal,bool bConfirmedHit);
    void Publish();
    void Detonate(const FTicket& Ticket,const FHitResult& Hit,bool bConfirmedDirect);
};
