#include "MagicCrystalObelisk.h"

#include "Components/AudioComponent.h"
#include "Engine/World.h"
#include "Sound/SoundBase.h"

namespace ObeliskAudio
{
    constexpr TCHAR Attack[] = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10/SW_MCO_LaserAttack.SW_MCO_LaserAttack");
    constexpr TCHAR Sustain[] = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10/SW_MCO_LaserLoop.SW_MCO_LaserLoop");
    constexpr TCHAR Release[] = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10/SW_MCO_LaserTail.SW_MCO_LaserTail");
    // The master is five 0.8 s hops. A looping USoundWave can report indefinite duration.
    constexpr float LoopSeconds = 4.f;
}

void AMagicCrystalObelisk::GatherAttackAudio(TArray<FSoftObjectPath>& Out)
{
    for (const TCHAR* Path : {ObeliskAudio::Attack, ObeliskAudio::Sustain, ObeliskAudio::Release})
        Out.AddUnique(FSoftObjectPath(Path));
}

void AMagicCrystalObelisk::BindAttackAudio()
{
    if (!GetWorld() || !GetWorld()->IsGameWorld() || GetNetMode()==NM_DedicatedServer || ToneVoice) return;
    auto Resolve = [](const TCHAR* Path) { return Cast<USoundBase>(FSoftObjectPath(Path).ResolveObject()); };
    ToneOn = Resolve(ObeliskAudio::Attack);
    ToneOff = Resolve(ObeliskAudio::Release);
    USoundBase* Loop = Resolve(ObeliskAudio::Sustain);
    if (!Loop) return;
    auto NewVoice = [this](FName Name)
    {
        auto* Voice = NewObject<UAudioComponent>(this,Name);
        Voice->SetupAttachment(GetRootComponent());
        Voice->bAutoActivate = false;
        Voice->bAutoDestroy = false;
        Voice->bStopWhenOwnerDestroyed = true;
        Voice->bAllowSpatialization = true;
        Voice->bOverrideAttenuation = true;
        Voice->AttenuationOverrides.bAttenuate = true;
        Voice->AttenuationOverrides.bSpatialize = true;
        Voice->AttenuationOverrides.AttenuationShapeExtents = FVector(490,0,0);
        Voice->AttenuationOverrides.FalloffDistance = 3800.f;
        Voice->RegisterComponent();
        return Voice;
    };
    ToneVoice = NewVoice(TEXT("MCO_HeldCrystal"));
    EdgeVoice = NewVoice(TEXT("MCO_CrystalEdges"));
    ToneVoice->SetSound(Loop);
}

void AMagicCrystalObelisk::StartAttackAudio(float Elapsed)
{
    if (!ToneVoice || !EdgeVoice || Elapsed<0.f || IsDead()) return;
    // One local voice pair per cast, regardless of the number of walls or hits.
    if (bToneActive && ToneSerial==CastState.Serial) return;
    StopAttackAudio(false);
    ToneSerial = CastState.Serial;
    bToneActive = true;
    const bool bGateCast = CastState.Spell==EObeliskSpell::RotatingGate;
    const float Pitch = bGateCast ? .91f : 1.f;
    const float Volume = bGateCast ? .55f : .82f;
    const FVector At = bGateCast ? Base->GetComponentLocation()+FVector(0,0,135) : GetEyeLocation();
    ToneVoice->SetWorldLocation(At);
    EdgeVoice->SetWorldLocation(At);
    ToneVoice->SetPitchMultiplier(Pitch);
    ToneVoice->SetVolumeMultiplier(Volume);
    EdgeVoice->SetPitchMultiplier(Pitch);
    EdgeVoice->SetVolumeMultiplier(Volume);
    const float Cursor = Elapsed*Pitch;
    // A late relevant replica joins the sustain at server phase, never retriggers the attack.
    const bool bPlayOnset = ToneOn && Cursor<.20f;
    if (bPlayOnset)
    {
        EdgeVoice->SetSound(ToneOn);
        EdgeVoice->FadeIn(.008f,1.f,Cursor,EAudioFaderCurve::Sin);
    }
    ToneVoice->FadeIn(bPlayOnset ? .34f : .07f,1.f,
        FMath::Fmod(Cursor,ObeliskAudio::LoopSeconds),EAudioFaderCurve::Sin);
}

void AMagicCrystalObelisk::StopAttackAudio(bool bWithTail)
{
    if (!ToneVoice || !EdgeVoice) return;
    if (!bWithTail || IsDead())
    {
        ToneVoice->Stop();
        EdgeVoice->Stop();
        bToneActive = false;
        return;
    }
    if (!bToneActive) return;
    bToneActive = false;
    ToneVoice->FadeOut(.17f,0.f,EAudioFaderCurve::Sin);
    if (ToneOff)
    {
        EdgeVoice->Stop();
        EdgeVoice->SetSound(ToneOff);
        EdgeVoice->FadeIn(.035f,.95f,0.f,EAudioFaderCurve::Sin);
    }
    else EdgeVoice->FadeOut(.09f,0.f);
}
