#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "QBZ191HeatComponent.generated.h"

class UMaterialInstanceDynamic;
class UMaterialInterface;
class UMeshComponent;
struct FWeaponDamageParts;

// A replicated visual sample, independent of the hit receipt and ammo ledger.
USTRUCT()
struct FQBZ191ThermalSample
{
    GENERATED_BODY()
    // Use the same weapon and firing identity as the authoritative launch receipt.
    UPROPERTY() FString Instance;
    UPROPERTY() uint32 Sequence = 0;
    UPROPERTY() float Points = 0.f;
    UPROPERTY() double CoolAt = 0.;
    UPROPERTY() bool bReloading = false;
};

UCLASS()
class FPSGAME_API UQBZ191HeatComponent final : public UActorComponent
{
    GENERATED_BODY()
public:
    UQBZ191HeatComponent();
    static constexpr float PointsPerShot = 5.f;
    static constexpr float Warm = 50.f;
    static constexpr float Hot = 75.f;
    static constexpr float Full = 100.f;
    static constexpr double CoolAfter = 3.;
    static constexpr double LossPerSecond = 10.;
    static constexpr double ColdRate = 1.15;
    static constexpr double HotRate = 1.05;
    static constexpr double FullRate = .85;
    static constexpr float HotPenetration = .50f;
    static int32 ExtraTargets(uint8 Points) { return Points>=Hot?1:0; }
    static float Penetration(float Base,uint8 Points)
    {
        return Points>=Hot?FMath::Clamp(Base+HotPenetration,0.f,1.f):Base;
    }
    static constexpr const TCHAR* EndTag = TEXT("QBZ191HeatEnd");
    static constexpr const TCHAR* SpiralPath = TEXT("/Game/Weapons/QBZ191/Obsidian20261216/Heat/M_SpiralHeat.M_SpiralHeat");
    static constexpr const TCHAR* CrownPath = TEXT("/Game/Weapons/QBZ191/Obsidian20261216/Heat/M_MoltenCrown.M_MoltenCrown");
    static bool Selected(const FString& Definition, const TMap<FString,FString>& Parts);
    static void ApplyPhysical(FWeaponDamageParts& Damage,uint8 Points);
    void Equip(const FString& NewInstance);
    uint8 Commit(const FString& Instance,uint32 Sequence=0);
    double IntervalScale(const FString& Instance) const;
    void RefreshArt();
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Props) const override;
    virtual void TickComponent(float DeltaSeconds,ELevelTick TickType,FActorComponentTickFunction* TickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
    FString ActiveInstance;
    FQBZ191ThermalSample Current;
    TMap<FString,FQBZ191ThermalSample> Holstered;
    double LastClock() const;
    static float PointsAt(const FQBZ191ThermalSample& Sample,double Now);
    bool Reloading(double Now) const;
    void Publish(double Now);
    void ResetVisual();
    void UpdateVisual(float Points,float DeltaSeconds);
    void ClearArt();
    void BindArt();
    void ApplyLevel(float Level);
    UFUNCTION() void OnRep_Thermal();
    UPROPERTY(ReplicatedUsing=OnRep_Thermal) FQBZ191ThermalSample Thermal;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Spiral;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Crown;
    struct FLayer
    {
        TWeakObjectPtr<UMeshComponent> Mesh;
        int32 Index;
        bool bCap;
    };
    TArray<FLayer> Bindings;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInterface>> Previous;
    float Target = 0.f;
    float Shown = 0.f;
    bool bRefreshArt = false;
};
