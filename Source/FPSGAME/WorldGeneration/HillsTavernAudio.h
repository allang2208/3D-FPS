#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Engine/StreamableManager.h"
#include "HillsTavernAudio.generated.h"

class ABuildingDaylight;
class AColdSteelDoubleDoor;
class AFPSGAMEPlayerController;
class AFPSWeatherManager;
class ATemperateHillsWorld;
class UAudioComponent;
class UFPSUDSBridgeComponent;
class USoundBase;

/**
 * Local client/listen-server ambient & music controller for the 3-story village tavern.
 *
 * Drives 6 layered acoustic systems with zero dedicated-server cost and zero .umap edits:
 *   1. Dual 3D Hearth (simmering stew hearth + pure crackling oak embers, time/cycle blended)
 *   2. Floor-reactive indoor rain (window rain 1F/2F + sloped attic roof rain 2F/3F) + UDW outdoor rain damping
 *   3. Sparse 3D bar/kitchen foley (mug, ale pour, stoneware dishes, stool shift, oak cask knock)
 *   4. Live evening patron murmur (random equal-power blend of warm & rugged chatter, gated by real seated NPCs)
 *   5. Sparse 3D oak beam/floorboard settle creaks (heightened on 2F/3F & windy/rainy weather)
 *   6. 5-track non-repeating shuffle medieval tavern BGM playlist linked to HubMusicUserVolume + outdoor BGM crossfade
 */
UCLASS(ClassGroup=(WorldGeneration))
class FPSGAME_API UHillsTavernAudioComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UHillsTavernAudioComponent();

    void SetContext(ATemperateHillsWorld* InHills, ABuildingDaylight* InInteriorVision, bool bInRepaired);
    void SetRepaired(bool bInRepaired);

protected:
    virtual void BeginPlay() override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
    void EnsureInitialized();
    void StartAsyncPreload();
    void ReleaseAudioAssets();
    bool AnyVoicePlaying() const;
    void ResolveLoadedSounds();
    void UpdateExternalActors(double Now);
    int32 CountSeatedTaproomPatrons() const;
    void EvaluateListenerState(
        const FVector& CameraWorld,
        bool& bOutNearby,
        float& OutTargetInside,
        float& OutTargetDoorLeak,
        float& OutLocalZ,
        double& OutDistSq) const;
    void UpdateHearthLayer(float DeltaTime, float Presence, float FloorZ, float DayHour);
    void UpdateRainLayer(float DeltaTime, float Inside, float FloorZ, float RainIntensity, bool bDoorOpen);
    void UpdateMurmurLayer(float DeltaTime, float Inside, float FloorZ, bool bDialogueOpen);
    void UpdateFoleyAndCreaks(float DeltaTime, float Inside, float FloorZ, float RainIntensity, bool bDialogueOpen);
    void UpdateMusicPlaylist(float DeltaTime, float Inside, float DoorLeak, float FloorZ, bool bDialogueOpen, AFPSGAMEPlayerController* PC);
    void AdvanceNextMusicTrack();
    void RefillMusicShuffleBag();
    void SetLoopVoiceVolume(UAudioComponent* Voice, USoundBase* Sound, float TargetVolume, float FadeInSec = 0.45f);
    void SilenceAllVoices(float FadeOutSec = 0.35f);
    void ReleaseExternalOverrides();

    TWeakObjectPtr<ATemperateHillsWorld> Hills;
    TWeakObjectPtr<ABuildingDaylight> InteriorVision;
    TWeakObjectPtr<AFPSWeatherManager> Weather;
    TWeakObjectPtr<UFPSUDSBridgeComponent> UDSBridge;
    TWeakObjectPtr<AColdSteelDoubleDoor> FrontDoor;
    TWeakObjectPtr<AFPSGAMEPlayerController> DuckedController;

    UPROPERTY(Transient) TObjectPtr<UAudioComponent> HearthStewVoice;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> HearthFireVoice;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> RainWindowVoice;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> RainRoofVoice;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> PatronMurmurAVoice;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> PatronMurmurBVoice;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> TavernMusicVoice;

    UPROPERTY(Transient) TObjectPtr<USoundBase> HearthStewSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> HearthFireSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> RainWindowSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> RainRoofSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> BarFoleySounds[5];
    UPROPERTY(Transient) TObjectPtr<USoundBase> PatronMurmurASound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> PatronMurmurBSound;
    UPROPERTY(Transient) TObjectPtr<USoundBase> WoodCreakSounds[3];
    UPROPERTY(Transient) TObjectPtr<USoundBase> MusicTracks[5];

    TSharedPtr<FStreamableHandle> PreloadHandle;

    double LastPreloadNeededAtSec = -1000.0;
    bool bAudioInitialized = false;
    bool bPreloadRequested = false;
    bool bRepaired = false;
    bool bHasExternalOverride = false;

    float SmoothInsideAlpha = 0.f;
    float SmoothDoorLeakAlpha = 0.f;
    float SmoothDialogueDuck = 1.f;
    float SmoothStewWeight = 0.7f;
    float SmoothPatronWeight = 0.f;
    float CurrentMurmurBlendB = 0.f;
    float TargetMurmurBlendB = 0.f;
    float HearthWaveClock = 0.f;
    float MurmurRetargetTimer = 0.f;
    float NextBarFoleyTimer = 8.f;
    float NextCreakTimer = 18.f;

    int32 SeatedPatronCount = 0;
    int32 LastBarFoleyIndex = INDEX_NONE;
    int32 LastCreakIndex = INDEX_NONE;

    // 5-track non-repeating shuffle playlist state
    TArray<int32> MusicShuffleBag;
    int32 CurrentMusicIndex = INDEX_NONE;
    int32 LastMusicIndex = INDEX_NONE;
    bool bMusicSessionActive = false;
    float MusicGapTimer = 0.f;

    double NextExternalScanAt = -10.0;
    double NextPatronScanAt = -10.0;
};
