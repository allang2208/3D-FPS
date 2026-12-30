#include "PriestessGuardLord.h"
#include "PriestessGuardTuning.h"
#include "Components/AudioComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "MonsterTargeting.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace PriestessAudio
{
    using M = EPriestessMotion;
    enum class ECue : uint8
    {
        Idle, Alert, IdleToWalk, WalkToRun, RunToWalk, WalkToIdle,
        StepBack, Walk1, Walk2, Walk3, Walk4, Run1,
        Run2, Run3, Run4, Thrust, Sweep, Chop,
        ChargeThrust, Whirlwind, ThrustHit, SweepHit, ChopHit, ChargeHit,
        SpinHit1, SpinHit2, HitA, HitB, HitToStun, StunIn,
        Stun, StunOut, StunToDown, Knockdown, GetUp, Death,
        DeathDown, Drop, DropDown,
        Count
    };

    static const TArray<FSoftObjectPath>& Paths()
    {
        static const TArray<FSoftObjectPath> Bank = []()
        {
            const TCHAR* Keys[] = {
        TEXT("Idle"), TEXT("Alert"), TEXT("IdleToWalk"), TEXT("WalkToRun"), TEXT("RunToWalk"), TEXT("WalkToIdle"),
        TEXT("StepBack"), TEXT("Walk1"), TEXT("Walk2"), TEXT("Walk3"), TEXT("Walk4"), TEXT("Run1"),
        TEXT("Run2"), TEXT("Run3"), TEXT("Run4"), TEXT("Thrust"), TEXT("Sweep"), TEXT("Chop"),
        TEXT("ChargeThrust"), TEXT("Whirlwind"), TEXT("ThrustHit"), TEXT("SweepHit"), TEXT("ChopHit"), TEXT("ChargeHit"),
        TEXT("SpinHit1"), TEXT("SpinHit2"), TEXT("HitA"), TEXT("HitB"), TEXT("HitToStun"), TEXT("StunIn"),
        TEXT("Stun"), TEXT("StunOut"), TEXT("StunToDown"), TEXT("Knockdown"), TEXT("GetUp"), TEXT("Death"),
        TEXT("DeathDown"), TEXT("Drop"), TEXT("DropDown"),
            };
            static_assert(UE_ARRAY_COUNT(Keys)==int32(ECue::Count));
            TArray<FSoftObjectPath> All;
            for (const TCHAR* Key:Keys)
                All.Emplace(FString::Printf(TEXT("/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard/Audio/R2/SW_PG_%s.SW_PG_%s"),Key,Key));
            return All;
        }();
        return Bank;
    }

    static ECue Track(M State, bool Bridge, uint16 Serial)
    {
        switch (State)
        {
        case M::Idle: return ECue::Idle;
        case M::IdleToWalk: return ECue::IdleToWalk;
        case M::WalkToRun: return ECue::WalkToRun;
        case M::RunToWalk: return ECue::RunToWalk;
        case M::WalkToIdle: return ECue::WalkToIdle;
        case M::Thrust: return ECue::Thrust;
        case M::Sweep: return ECue::Sweep;
        case M::Chop: return ECue::Chop;
        case M::ChargeThrust: return ECue::ChargeThrust;
        case M::Whirlwind: return ECue::Whirlwind;
        case M::Hit: return Serial&1 ? ECue::HitA : ECue::HitB;
        case M::StunIn: return ECue::StunIn;
        case M::HitToStun: return ECue::HitToStun;
        case M::Stun: return ECue::Stun;
        case M::StunOut: return ECue::StunOut;
        case M::StunToDown: return ECue::StunToDown;
        case M::Knockdown: return ECue::Knockdown;
        case M::GetUp: return ECue::GetUp;
        case M::Dead: return Bridge ? ECue::DeathDown : ECue::Death;
        default: return ECue::Count;
        }
    }

    static UAudioComponent* MakeVoice(APriestessGuardLord& Guard,FName Bone,float Inner,float Falloff)
    {
        auto* V=NewObject<UAudioComponent>(&Guard);
        V->bAutoActivate=false;
        V->bAutoDestroy=false;
        V->bStopWhenOwnerDestroyed=true;
        V->SetupAttachment(Guard.GetMesh(),Bone);
        V->bAllowSpatialization=true;
        V->bOverrideAttenuation=true;
        V->AttenuationOverrides.bAttenuate=true;
        V->AttenuationOverrides.bSpatialize=true;
        V->AttenuationOverrides.AttenuationShapeExtents=FVector(Inner,0,0);
        V->AttenuationOverrides.FalloffDistance=Falloff;
        V->RegisterComponent();
        return V;
    }

    static void Start(UAudioComponent* Voice,USoundBase* Sound,float Cursor,float Volume,bool bLoop=false)
    {
        if (!Voice || !Sound || Cursor>=Sound->Duration) return;
        Voice->Stop();
        Voice->SetSound(Sound);
        Voice->SetVolumeMultiplier(Volume);
        // The armour recordings are already included in each step / action master.
        Voice->SetPitchMultiplier(1.f);
        if (bLoop) Voice->FadeIn(.045f,1.f,Cursor);
        else Voice->Play(Cursor);
    }
}

struct FPriestessGuardAudio
{
    TWeakObjectPtr<UAudioComponent> Main, Detail, Left, Right;
    double NextDistance = -1.;
    double LastEvent[int32(PriestessAudio::ECue::Count)]{};
    uint32 Revision=0;
    float PreviousFrame=-1.f;
    int32 BackPlant=INDEX_NONE;
    uint8 WalkIndex=0,RunIndex=0;
    bool bNear=false, bStarted=false, bDrop=false, bInitialized=false;

    void Quiet()
    {
        for (auto V:{Main,Detail,Left,Right})
            if (V.IsValid()) V->Stop();
        bStarted=false;
    }
};

void APriestessGuardLord::GatherGuardSounds(TArray<FSoftObjectPath>& Out)
{
    for (const auto& Path:PriestessAudio::Paths()) Out.AddUnique(Path);
}

void APriestessGuardLord::PrepareGuardAudio()
{
    UWorld* World=GetWorld();
    if (!World || !World->IsGameWorld() || World->bIsTearingDown || GetNetMode()==NM_DedicatedServer ||
        IsRunningDedicatedServer() || (GetGameInstance() && GetGameInstance()->IsDedicatedServerInstance())) return;
    if (IsMonsterDead() && ActionTime()>=2.4f) return;
    // The encounter preloader normally holds this set. F6 and isolated spawns load once, asynchronously.
    const bool bReady=!PriestessAudio::Paths().ContainsByPredicate(
        [](const FSoftObjectPath& Path){return !Path.ResolveObject();});
    if (bReady) GuardAudioReady();
    else GuardAudioLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(PriestessAudio::Paths(),
        FStreamableDelegate::CreateUObject(this,&APriestessGuardLord::GuardAudioReady));
}

void APriestessGuardLord::GuardAudioReady()
{
    if (GuardAudio || IsActorBeingDestroyed() || !GetWorld() || GetWorld()->bIsTearingDown) return;
    if (IsMonsterDead() && ActionTime()>=2.4f)
    {
        GuardAudioLoad.Reset();
        return;
    }
    GuardSounds.Reserve(int32(PriestessAudio::ECue::Count));
    for (const auto& Path:PriestessAudio::Paths())
        GuardSounds.Add(Cast<USoundBase>(Path.ResolveObject()));
    GuardAudioLoad.Reset();
    GuardAttenuation=NewObject<USoundAttenuation>(this);
    auto& Att=GuardAttenuation->Attenuation;
    Att.bSpatialize=Att.bAttenuate=true;
    Att.AttenuationShapeExtents=FVector(185,0,0);
    Att.FalloffDistance=2750.f;
    GuardAudio=MakeShared<FPriestessGuardAudio>();
    auto& S=*GuardAudio;
    S.Main=PriestessAudio::MakeVoice(*this,TEXT("spine_03"),210.f,2850.f);
    S.Detail=PriestessAudio::MakeVoice(*this,TEXT("spine_04"),160.f,1850.f);
    S.Left=PriestessAudio::MakeVoice(*this,TEXT("foot_l"),140.f,1800.f);
    S.Right=PriestessAudio::MakeVoice(*this,TEXT("foot_r"),140.f,1800.f);
}

void APriestessGuardLord::EndPlay(const EEndPlayReason::Type Reason)
{
    if (GuardAudioLoad) GuardAudioLoad->CancelHandle();
    GuardAudioLoad.Reset();
    if (GuardAudio) GuardAudio->Quiet();
    GuardAudio.Reset();
    GuardSounds.Reset();
    GuardAttenuation=nullptr;
    Super::EndPlay(Reason);
}

void APriestessGuardLord::PresentGuardAudio()
{
    using namespace PriestessAudio;
    auto& S=*GuardAudio;
    const auto& P=MotionClock;
    const bool bNew=!S.bInitialized || S.Revision!=P.Revision;
    const double Now=GetWorld()->GetTimeSeconds();
    if (bNew)
    {
        S.bInitialized=true;
        S.Revision=P.Revision;
        S.PreviousFrame=-1.f;
        S.BackPlant=INDEX_NONE;
        if (S.bStarted && S.Main.IsValid()) S.Main->Stop();
        S.bStarted=false;
        if (P.Active==M::Dead || P.Active==M::Hit || P.Active==M::Knockdown || Action.Motion==M::Stun)
            S.Quiet();
        else if (Action.Motion!=M::Idle)
        {
            // Attacks and backward plants already contain their own foot/armour layer.
            if (S.Left.IsValid()) S.Left->FadeOut(.033f,0.f);
            if (S.Right.IsValid()) S.Right->FadeOut(.033f,0.f);
        }
    }
    if (bNew || Now>=S.NextDistance)
    {
        S.NextDistance=Now+.2;
        const bool bListen=UGameplayStatics::AreAnyListenersWithinRange(this,GetActorLocation(),3450.f);
        if (!bListen && S.bNear) S.Quiet();
        S.bNear=bListen;
    }
    if (IsMonsterDead() && Action.Motion!=M::Dead)
    {
        S.Quiet();
        return;
    }
    if (P.Active==M::Walk || P.Active==M::Run)
    {
        // Match the same locally evaluated foot phase as the rendered mesh on each
        // endpoint. Network corrections never launch a separate stream of foot RPCs.
        const bool bRun=P.Active==M::Run;
        const bool bBack=Action.Motion==M::StepBack;
        const bool bGround=S.bNear && GetCharacterMovement()->IsMovingOnGround();
        const float Frame=P.Time*60.f;
        const float Prev=S.PreviousFrame;
        S.PreviousFrame=Frame;
        if (bBack)
        {
            const float Phase=ActionTime()*(PriestessGuardTuning::BackSpeed/PriestessGuardTuning::WalkReference);
            const int32 Plant=FMath::FloorToInt(Phase/.6f);
            if (Plant<=S.BackPlant) return;
            S.BackPlant=Plant;
            const float Late=(Phase-.6f*Plant)*PriestessGuardTuning::WalkReference/PriestessGuardTuning::BackSpeed;
            if (bGround && Late<.105f)
                Start((Plant&1)?S.Right.Get():S.Left.Get(),GuardSounds[int32(ECue::StepBack)],Late,.91f);
            return;
        }
        constexpr int32 Walk[]={0,36};
        constexpr int32 Run[]={0,18,34,54,69,89};
        const int32* Frames=bRun?Run:Walk;
        const float Period=bRun?106.f:72.f;
        const int32 Count=bRun?UE_ARRAY_COUNT(Run):UE_ARRAY_COUNT(Walk);
        float Newest=-1.e4f;
        bool bLeft=false;
        uint8& Index=bRun?S.RunIndex:S.WalkIndex;
        for (int32 I=0;I<Count;++I)
        {
            const float At=Frames[I]-(Frames[I]>Frame?Period:0.f);
            const float From=Prev>Frame?Prev-Period:Prev;
            if (At<=From) continue;
            Index=(Index+1)&3;
            if (At>Newest)
            {
                Newest=At;
                bLeft=bRun?(I%2==1):(I%2==0);
            }
        }
        const float Late=(Frame-Newest)/(60.f*FMath::Max(P.Rate,.1f));
        if (bGround && Late<.112f)
        {
            const int32 Id=int32(bRun?ECue::Run1:ECue::Walk1)+((Index+3)&3);
            Start(bLeft?S.Left.Get():S.Right.Get(),GuardSounds[Id],Late,1.f);
        }
        return;
    }

    // Dead and DeathDown start at the mapped pose, even partway through a knockdown.
    // The collision sequence is a separate print: first ground touch, never hand release.
    if (P.Active==M::Dead && !S.bDrop && DroppedHalberd)
    {
        const float Elapsed=P.Time-(Action.bReactionBridge?104.f:37.f)/60.f;
        if (Elapsed>=0.f)
        {
            S.bDrop=true;
            const ECue Key=Action.bReactionBridge?ECue::DropDown:ECue::Drop;
            USoundBase* Sound=GuardSounds[int32(Key)].Get();
            if (S.bNear && Elapsed<.22f && Sound && Elapsed<Sound->Duration)
            {
                const auto& Shaft=DroppedHalberd->GetComponentTransform();
                const FVector Tip=Shaft.TransformPosition(FVector(0,0,127));
                const FVector Butt=Shaft.TransformPosition(FVector(0,0,-62));
                UGameplayStatics::PlaySoundAtLocation(this,Sound,Tip.Z<Butt.Z?Tip:Butt,1.f,1.f,Elapsed,GuardAttenuation);
            }
        }
    }
    if (!S.bNear) return;
    const ECue Cue=Track(P.Active,Action.bReactionBridge,Action.Serial);
    if (Cue==ECue::Count) return;
    const bool bLoop=Cue==ECue::Idle || Cue==ECue::Stun;
    auto* V=S.Main.Get();
    if (!V || (S.bStarted && (!bLoop || V->IsPlaying()))) return;
    auto* Sound=GuardSounds[int32(Cue)].Get();
    if (!Sound || P.Time>=Sound->Duration) return;
    // Use the actual playback cursor (including hit/stun bridges) and baked R9
    // timing. Never restart on a wake origin correction, or scale an attack by run speed.
    Start(V,Sound,P.Time,1.f,bLoop);
    S.bStarted=true;
}

void APriestessGuardLord::SetMonsterTarget(APawn* Target)
{
    const bool bAcquire=!PursuitTarget.IsValid() && IsValid(Target);
    PursuitTarget=Target;
    if (!bAcquire || !HasAuthority() || !HasActorBegunPlay() || IsMonsterDead() ||
        Action.Motion!=EPriestessMotion::Idle || !MonsterTargeting::IsLivingOpponent(Target)) return;
    const double Now=Clock();
    if (Now<NextGuardAlert) return;
    NextGuardAlert=Now+5.;
    MulticastGuardSound(uint8(PriestessAudio::ECue::Alert),GetActorLocation(),Now);
}

void APriestessGuardLord::EmitGuardHurt()
{
    const double Now=Clock();
    if (Now<NextGuardHurt) return;
    NextGuardHurt=Now+.32;
    using ECue=PriestessAudio::ECue;
    MulticastGuardSound(uint8((HurtVariant++ & 1)?ECue::HitB:ECue::HitA),GetActorLocation(),Now);
}

void APriestessGuardLord::EmitGuardContact(bool bSecondPass,const FVector& At,double ContactTime)
{
    using namespace PriestessAudio;
    const uint8 Bit=bSecondPass?2:1;
    if (SoundedPasses&Bit) return;
    ECue Cue;
    switch (Action.Motion)
    {
    case M::Thrust: Cue=ECue::ThrustHit; break;
    case M::Sweep: Cue=ECue::SweepHit; break;
    case M::Chop: Cue=ECue::ChopHit; break;
    case M::ChargeThrust: Cue=ECue::ChargeHit; break;
    case M::Whirlwind: Cue=bSecondPass?ECue::SpinHit2:ECue::SpinHit1; break;
    default: return;
    }
    SoundedPasses|=Bit;
    MulticastGuardSound(uint8(Cue),At,ContactTime);
}

void APriestessGuardLord::MulticastGuardSound_Implementation(uint8 Cue,FVector_NetQuantize At,double ServerTime)
{
    using namespace PriestessAudio;
    if (!GuardAudio || IsMonsterDead() || !GuardSounds.IsValidIndex(Cue)) return;
    auto& S=*GuardAudio;
    const ECue Id=ECue(Cue);
    const bool bAlert=Id==ECue::Alert;
    const bool bHurt=Id==ECue::HitA || Id==ECue::HitB;
    if (!bAlert && !bHurt && (Id<ECue::ThrustHit || Id>ECue::SpinHit2)) return;
    if (S.LastEvent[Cue]!=0. && ServerTime<=S.LastEvent[Cue]) return;
    S.LastEvent[Cue]=ServerTime;
    const float Late=FMath::Max(0.f,float(Clock()-ServerTime));
    auto* Sound=GuardSounds[Cue].Get();
    if (!Sound || Late>.25f || Late>=Sound->Duration ||
        !UGameplayStatics::AreAnyListenersWithinRange(this,At,3100.f)) return;
    if (bHurt || bAlert)
    {
        if (bAlert && Action.Motion!=M::Idle) return;
        if (bHurt && (Action.Motion==M::Hit || Action.Motion==M::Stun || Action.Motion==M::Knockdown)) return;
        Start(S.Detail.Get(),Sound,Late,bHurt?.54f:.86f);
    }
    else
    {
        // Single multicast execution for a listen host and each relevant client.
        UGameplayStatics::PlaySoundAtLocation(this,Sound,At,.82f,1.f,Late,GuardAttenuation);
    }
}
