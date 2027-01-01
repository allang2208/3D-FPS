#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "GunsmithSystem.h"
#include "PistolDualWieldComponent.generated.h"

class AFPSGAMECharacter;
class UColdSteelStatusModel;
class UFPSGunplayAnimInstance;
class UFPSWeaponFXComponent;
class UFPSBallisticsComponent;
class USkeletalMeshComponent;
class UAnimSequence;
class USoundBase;
class UAudioComponent;

// Akimbo hip-fire tuning. Dual pistols keep the single-pistol hip cone as their
// base - two one-handed guns must not be more accurate than one two-handed grip -
// and there is no ADS term at all, so the reticle carries the whole cone.
namespace DualPistolSpread
{
    constexpr float BaseHipSpread = .0175f;  // per axis, radians (single rig base)
    constexpr float BaseScale = 2.f;         // matches the single hip cone exactly
    // Sustained fire blooms harder than a single pistol and lingers longer.
    constexpr float BloomPerShot = .005f;    // single rig uses .003
    constexpr float BloomMax = .030f;        // single rig uses .018
    constexpr float BloomHold = .85f;        // fraction of this hand's own cadence
    constexpr float BloomRecovery = .018f;   // radians per second, after the hold
    // Recoil load keeps the ratio the single rig used at its own cap (0.018/0.024
    // = 0.75) so the tuned recoil feedback does not drift with the bloom change.
    constexpr float RecoilLoadScale = BloomMax / .75f;
}

// Akimbo reloads cost more time: each hand is keeping its own gun up, so both
// hands pay TimeScale times their gunsmith reload time. Cues, ammo commits and
// the reaction clock share the retimed animation source clock. The opening
// throw has its own tempo; loading and the total +33% cost remain unchanged.
namespace DualPistolReload
{
    constexpr float TimeScale = 1.33f;
}

USTRUCT()
struct FDualPistolHand
{
    GENERATED_BODY()
    UPROPERTY(Transient) FColdSteelItem Item;
    UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> Mesh;
    UPROPERTY(Transient) TObjectPtr<UFPSWeaponFXComponent> FX;
    UPROPERTY(Transient) TObjectPtr<UFPSBallisticsComponent> Ballistics;
    UPROPERTY(Transient) TObjectPtr<class UTacticalDeviceComponent> Tactical;
    UPROPERTY(Transient) TObjectPtr<UFPSGunplayAnimInstance> Anim;
    UPROPERTY(Transient) TMap<FString,TObjectPtr<UAnimSequence>> Clips;
    UPROPERTY(Transient) TMap<FString,TObjectPtr<USoundBase>> Sounds;
    UPROPERTY(Transient) TArray<TObjectPtr<UAudioComponent>> Voices;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> Action;
    UPROPERTY(Transient) TArray<TObjectPtr<class UStaticMesh>> ReloadCaseMeshes;
    UPROPERTY(Transient) TArray<TObjectPtr<class UStaticMesh>> ReloadLiveMeshes;
    FGunsmithStats Stats;
    FString Recipe;
    FString PendingAmmoType;
    int32 Rounds=0, Cases=0, ReloadStart=0, ReloadCount=0, Seated=0, Pattern=0;
    bool bMW19Akimbo=false;
    bool Revolver=false, Speedloader=false, ReloadSpeedloader=false, Suppressed=false;
    bool Held=false, Pending=false, Reloading=false, ReloadQueued=false, CasesCleared=false;
    bool ReloadCasesReleased=false, MagazineDropped=false;
    float ActionTime=0, ActionRate=1, SourceLength=0, Sprint=0, SprintBlend=0, Bloom=0;
    float ReloadCameraBegin=0.f;
    double NextShot=0, LastShot=-10;
    double ActionStarted=0;
    double ActionBlendStarted=0;
    TSet<FString> PlayedCues;
    UPROPERTY(Transient) TMap<FName,TObjectPtr<class UWeaponGripProfile>> PoseProfiles;
    FName ActionPoseProfile;
    FName LoneGripFamily;
    // Per-instance capability/mode; refreshed only when that hand's item changes.
    bool SelectableAutomatic=false, Automatic=false;
};

/** Pistol pair or staff/blade + offhand pistol; each gun owns its trigger, ammo and action clock. */
UCLASS()
class FPSGAME_API UPistolDualWieldComponent : public UActorComponent
{
    GENERATED_BODY()
    friend class FDualPistolQuickCombatRegression;
    friend class UFPSConsumableAuditCommandlet;
    friend class UShotgunAttachmentAuditCommandlet;
    friend class AShotgunWireAuditController;
public:
    UPistolDualWieldComponent();
    bool IsActive() const { return bActive; }
    bool IsPair() const { return bActive && !bOffhandOnly; }
    bool IsOffhandOnly() const { return bActive && bOffhandOnly; }
    bool IsMeleePair() const { return bActive && bMeleePrimary; }
    bool IsMeleePairBlocked() const;
    // Restore an existing reload request after the main blade's priority interrupt.
    void QueueMeleeReload(const FString& AmmoType);
    void RestoreMeleeTrigger(bool Held,bool Pending);
    bool IsTwoHandedLone() const { return bActive && bTwoHandedLone; }
    bool HasHeldTrigger() const { return bActive && ((!bOffhandOnly && Hands[0].Held) || Hands[1].Held); }
    bool ClaimWorldMagazineDrop(int32 Index,const FString& Instance);
    bool IsReloading() const { return bActive && ((!bOffhandOnly && Hands[0].Reloading) || Hands[1].Reloading); }
    bool BeginPairInspect();
    bool BeginWheelHolster();
    void EndPairInspect();
    bool IsEquipping() const;
    bool IsSingleActionCocking() const;
    // Reuse the pistol controller's GC-tracked cache for the single M1911
    // empty-slide variant; dual wield itself has no inspect action.
    void PrepareSingleInspect();
    UAnimSequence* SingleEmptyInspect() const;
    void InterruptActions();
    bool HandBusy(int32 Index) const;
    bool LeftBusy() const;
    const FDualPistolHand& Hand(int32 Index) const { return Hands[Index]; }
    // Shared absolute clock for the posed rig and the earlier camera update.
    float SampleActionTime(int32 Index) const;
    bool MatchesEquipment(const UColdSteelStatusModel* Model, bool bWeaponReady) const;
    // This hand's own hip cone (radians of half angle) from its stance, bloom and
    // spread stat. Dual pistols never aim down sights, so the shared reticle reads
    // the averaged value below instead of the single-weapon hip formula.
    float HandConeSpread(int32 Index) const;
    // Akimbo shares one reticle, so two different pistols average into a single
    // cone that both hands shoot and the reticle displays. Identical pistols
    // average to their own value, leaving those loadouts unchanged.
    float SharedConeSpread() const;
    FVector LoneAimDirection() const;
    class UStaticMeshComponent* LonePhysicalOptic() const;
    void Deactivate();
    // The character ends the old loadout before applying the new equipment data.
    void RefreshEquipment(UColdSteelStatusModel* Model);
    void RefreshNetworkAmmo(UColdSteelStatusModel* Model);
    void FinishNetworkReload(const FString& Instance);
    void Advance(float Delta);
    void Trigger(int32 Index,bool Pressed);
    void Reload();
    void TryCowboyReload();
    bool SwitchAmmo(const FString& WeaponId,const FString& AmmoType);
    void CancelInputs();
    void InterruptReloads();
    bool BeginQuickCombat();
    bool IsQuickCombatActive() const;
    bool GetQuickCombatStrikeProbe(FVector& OutOrigin,float ContactTime);
    void SyncInventory(TArray<FColdSteelItem>& Items) const;
    int32 Reserve(int32 Index) const;
    bool InfiniteReserve(int32 Index) const;
private:
    UPROPERTY(Transient) TArray<FDualPistolHand> Hands;
    UPROPERTY(Transient) TObjectPtr<AFPSGAMECharacter> Player;
    UPROPERTY(Transient) TObjectPtr<UColdSteelStatusModel> Profile;
    UPROPERTY(Transient) TArray<TObjectPtr<class USceneComponent>> LeftAttachments;
    bool bActive=false;
    bool bOffhandOnly=false;
    bool bMeleePrimary=false;
    float MeleeAvoidance=0.f;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> MeleeReleaseClip;
    UPROPERTY(Transient) TObjectPtr<class UWeaponGripProfile> MeleeReleaseGrip;
    float MeleeReleaseTime=0.f,MeleeReleaseAlpha=0.f,MeleeReleaseAge=0.f;
    bool MainMeleeBusy() const;
    void AdvanceMeleePair(float Delta);
    void CaptureMeleeReleasePose(int32 Index);
    void ApplyMeleeReleasePose(int32 Index);
    void ApplyMeleePairPose(int32 Index,FVector& Offset,FQuat& Rotation) const;
    bool bTwoHandedLone=false;
    FString MainHandInstance;
    int32 InspectLead=INDEX_NONE;
    bool bStereoInspect=false;
    enum class EWheelPhase : uint8 { None, Lower, Submitted };
    EWheelPhase WheelPhase=EWheelPhase::None;
    void CancelWheelHolster(bool Recover);
    bool AdvanceWheelHolster(float Delta);
    void AdvancePairInspect();
    int32 FirstHand() const { return bOffhandOnly ? 1 : 0; }
    float Clock=0, Phase=0, SprintPhase=0;
    float AimInverseDistance=1.f/1200.f;
    FVector AimTargetWorld=FVector::ZeroVector;
    // Attachment identity is cached; the graph reads the evaluated sight frame.
    bool bLoneSightCalibrated=false;
    TWeakObjectPtr<USceneComponent> LeftOptic;
    FVector LeftOpticRear=FVector::ZeroVector;
    FVector LeftOpticFront=FVector::ForwardVector;
    FVector LeftOpticUp=FVector::UpVector;
    void ConfigureLoneSight();
    void UpdateAimTarget(float Delta);
    FVector SightDirection() const;
    void LoadHand(int32 Index,const FColdSteelItem& Item);
    void CopyLeftAttachments(const FColdSteelItem& Item,const FGunsmithParts& Parts);
    void StartAction(int32 Index,const FString& Name,float Rate=1.f);
    void BeginReload(int32 Index);
    void AdvanceReload(int32 Index,float PreviousSource);
    float ReloadSecondsAtSource(int32 Index,float Source) const;
    bool ReleaseReloadCases(int32 Index,float ReleaseSource);
    bool CommitReloadInsertion(int32 Index,int32 Count,bool Completed);
    bool CompleteReloadMechanism(int32 Index,float Source);
    void TryFire(int32 Index);
    void StopAction(int32 Index,bool NetworkCancel=true);
    void Cue(int32 Index,const FString& Name,float At,float Previous,float Now,float Gain=.8f);
    void Pose(int32 Index,float Delta);
    bool InputAvailable() const;
    bool IsQuickCombatClip(int32 Index) const;
    const TCHAR* QuickCombatBlockReason() const;
    FString QuickCombatClipKind(int32 Side,bool LeftStrike) const;
};
