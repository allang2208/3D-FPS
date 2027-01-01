#include "VillageGateMotionAudio.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "Engine/World.h"
#include "Sound/SoundBase.h"

UVillageGateMotionAudio::UVillageGateMotionAudio()
{
    bAutoActivate = false;
    bAllowSpatialization = true;
    bIsUISound = false;
    SetIsReplicatedByDefault(true);
    SetRelativeLocation(FVector(0, 0, 135));
}

void UVillageGateMotionAudio::Moved()
{
    if (!bAwaitingStep) return;
    bAwaitingStep = false;
    bPlayed = true;
    MulticastGateAudio(true);
}

void UVillageGateMotionAudio::Interrupted()
{
    bAwaitingStep = false;
    if (bPlayed) MulticastGateAudio(false);
    bPlayed = false;
}

void UVillageGateMotionAudio::ResetForBreach()
{
    bAwaitingStep = bPlayed = false;
    if (IsPlaying()) Stop();
}

void UVillageGateMotionAudio::MulticastGateAudio_Implementation(bool bStart)
{
    if (GetWorld()->GetNetMode() == NM_DedicatedServer) return;
    if (!AttenuationSettings && (!Sound || !Sound->AttenuationSettings))
    {
        ColdSteelSpatialAudio::ApplyToComponent(this, EColdSteelAudioTier::HeavyDefense);
    }
    else if (ConcurrencySet.IsEmpty())
    {
        if (auto* Con = ColdSteelSpatialAudio::GetConcurrency(this, EColdSteelAudioTier::HeavyDefense))
            ConcurrencySet.Add(Con);
    }
    // A change of direction replaces the previous mechanical stroke at the same emitter.
    if (bStart) Play();
    else if (IsPlaying()) FadeOut(.06f, 0.f);
}
