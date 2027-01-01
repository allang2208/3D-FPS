#include "LoadbearerLord.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "LoadbearerResonator.h"
#include "LoadbearerStoneBody.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"

namespace LoadbearerSound
{
    enum class ECue : uint8
    {
#define LB_CUE(Key, Mix, Stem, Group) Key,
#include "LoadbearerSounds.inl"
#undef LB_CUE
        Count
    };

    const TArray<FSoftObjectPath>& Paths()
    {
        static const TArray<FSoftObjectPath> All={
#define LB_CUE(Key, Mix, Stem, Group) FSoftObjectPath(TEXT("/Game/Monsters/Loadbearer/AudioV43/SW_LB_") TEXT(#Key) TEXT(".SW_LB_") TEXT(#Key)),
#include "LoadbearerSounds.inl"
#undef LB_CUE
        };
        return All;
    }

    bool Local(const UWorld* World)
    {
        if(!World || World->bIsTearingDown || World->GetNetMode()==NM_DedicatedServer ||
           IsRunningDedicatedServer())return false;
        const UGameInstance* GI=World->GetGameInstance();
        return !GI || !GI->IsDedicatedServerInstance();
    }

    ECue Variant(ECue First,int32 Index)
    {
        return ECue(int32(First)+(Index&3));
    }
}

// One asynchronous handle pins the waves and their shared attenuation/concurrency
// assets. Only interruptible layers need audio components. One-shots keep their tails.
struct FLoadbearerAudio
{
    using Cue=LoadbearerSound::ECue;
    TSharedPtr<FStreamableHandle> Bank;
    TWeakObjectPtr<UAudioComponent> Breath,Drag,Wind,Spin;
    int32 Serial=INDEX_NONE,Step=0;
    float LastTime=-1.f;
    double LaunchStamp=-1.,LastStep=-1.,NextBreath=0.,NextDrag=0.,NextClank=0.,NextHurt=0.;
    double HitStamp=-1.,SlamStamp=-1.,SealStamp=-1.,NextSeal=0.;
    double Slap[2]={-1.,-1.},Wave[2]={-1.,-1.},Ring[2]={-1.,-1.};
    bool bReleased=false,bStartedFlight=false,bFell=false,bHeardDeath=false;
    float ProbeIn=0.f;
    double NextAnimatedProbe=0.;

    static void Fade(TWeakObjectPtr<UAudioComponent>& Layer)
    {
        if(auto* Component=Layer.Get())Component->FadeOut(.055f,0.f);
        Layer.Reset();
    }

    void LeavePose()
    {
        Fade(Breath);
        Fade(Drag);
        Fade(Wind);
        NextBreath=0.;
        NextDrag=0.;
    }

    void Play(ALoadbearerLord& Lord,Cue Id,const FVector& At,float Gain=1.f,
              TWeakObjectPtr<UAudioComponent>* Layer=nullptr,float Pitch=1.f)
    {
        if(!LoadbearerSound::Local(Lord.GetWorld()) || Lord.ActionVolume<=0.f ||
           !UGameplayStatics::AreAnyListenersWithinRange(&Lord,At,5060.f))return;
        USoundBase* Sound=Cast<USoundBase>(LoadbearerSound::Paths()[int32(Id)].ResolveObject());
        if(!Sound)return; // No sync I/O on spawn, a contact callback or a combat tick.
        const float Level=Lord.ActionVolume*Gain;
        if(Layer)
        {
            Fade(*Layer);
            *Layer=ColdSteelSpatialAudio::SpawnAtLocation(&Lord, Sound, At, EColdSteelAudioTier::HeavyDefense, Level, Pitch);
        }
        else UGameplayStatics::PlaySoundAtLocation(&Lord, Sound, At, FRotator::ZeroRotator, Level, Pitch, 0.f, ColdSteelSpatialAudio::ResolveAttenuation(&Lord, Sound, EColdSteelAudioTier::HeavyDefense), ColdSteelSpatialAudio::ResolveConcurrency(&Lord, Sound, EColdSteelAudioTier::HeavyDefense), &Lord);
    }
};

void ALoadbearerLord::GatherSoundAssets(TArray<FSoftObjectPath>& Out)
{
    if(IsRunningDedicatedServer())return;
    for(const auto& Path:LoadbearerSound::Paths())Out.AddUnique(Path);
}

void ALoadbearerLord::StartAudio()
{
    if(!LoadbearerSound::Local(GetWorld()))return;
    Audio=MakeShared<FLoadbearerAudio>();
    Audio->Bank=UAssetManager::GetStreamableManager().RequestAsyncLoad(
        LoadbearerSound::Paths(),FStreamableDelegate(),FStreamableManager::AsyncLoadHighPriority);
}

void ALoadbearerLord::StopAudio()
{
    if(!Audio)return;
    Audio->LeavePose();
    Audio->Fade(Audio->Spin);
    Audio.Reset();
}

void ALoadbearerLord::RecordStrikeSound(const FVector& Point,uint16 StrikeSerial)
{
    // Reserve the first *accepted* contact only. Several overlapping players or
    // a knockdown/AOE in the same swing must not multiply the transient.
    if(!HasAuthority() || IsActorBeingDestroyed() || Motion.Serial!=StrikeSerial ||
       (SoundStrikeSerial==StrikeSerial && AcceptedStrike.Stamp>=Motion.Started))return;
    AcceptedStrike.Origin=Point;
    AcceptedStrike.Stamp=Clock();
    SoundStrikeSerial=StrikeSerial;
    ForceNetUpdate();
}

void ALoadbearerLord::PresentFlightAudio(double Now)
{
    using C=LoadbearerSound::ECue;
    auto& S=*Audio;
    if(Flight.Impact>=0.)
    {
        S.Fade(S.Spin);
        return;
    }
    const double Age=Now-Flight.Start;
    if(S.Spin.IsValid())S.Spin->SetWorldLocation(Axe->GetComponentLocation());
    if(Age<0. || S.bStartedFlight)return;
    S.bStartedFlight=true;
    if(Age>Flight.Duration || Age>.18)return;
    S.Play(*this,C::Throw,Flight.Origin);
    S.Play(*this,C::Spin,Axe->GetComponentLocation(),.75f,&S.Spin,
        FMath::Clamp(.295f/Flight.Duration,.90f,1.32f));
}

void ALoadbearerLord::PlantAudio(const FVector& Point)
{
    using C=LoadbearerSound::ECue;
    Audio->Fade(Audio->Drag);
    Audio->Play(*this,C::RitualNearRock,Point);
    Audio->Play(*this,C::RitualProp,Point,.56f);
}

void ALoadbearerLord::GroundAudio(const FVector& Point,bool bTrail,bool bThrown,bool bStoneHit)
{
    using C=LoadbearerSound::ECue;
    auto& S=*Audio;
    if(bThrown)
    {
        S.Play(*this,C::ThrowLand,Point);
        return;
    }
    if(bStoneHit)
    {
        // StoneCast has a separate replicated gameplay contact, even when the
        // cosmetic scrape channel was throttled. Never stack it with a bounce.
        if(Motion.Pose==ELoadbearerPose::StoneCast || Motion.Pose==ELoadbearerPose::StoneBreak ||
           Motion.Pose==ELoadbearerPose::Resonance || IsMonsterDead())return;
        const double Now=Clock();
        if(bTrail)
        {
            if(Now<S.NextDrag)return;
            S.NextDrag=Now+1.32;
            S.Play(*this,Motion.Pose==ELoadbearerPose::Cast ? C::RitualRockDrag : C::RockDrag,Point,.58f,&S.Drag);
        }
        else if(Now>=S.NextClank)
        {
            S.NextClank=Now+.68;
            const bool bRip=Motion.Pose==ELoadbearerPose::Cast;
            S.Play(*this,bRip ? C::RitualNearRock : (Motion.IsChainSweep() ? C::NearRock : C::Prop),
                Point,bRip || Motion.IsChainSweep() ? .82f : .56f);
        }
        return;
    }
    if(!bTrail)
    {
        const C Id=Motion.Pose==ELoadbearerPose::Leap ? C::LeapLand :
            Motion.Pose==ELoadbearerPose::Reach ? C::ReachLand : C::ChopLand;
        S.Play(*this,Id,Point);
    }
}

void ALoadbearerLord::PulseAudio(int32 Slot,const FLoadbearerPulse& State,double T,double Charge)
{
    using namespace LoadbearerSound;
    auto& S=*Audio;
    if(T<0.)return;
    const int32 Beat=FMath::RoundToInt(((State.Stamp-Motion.Started)*60.-LoadbearerBeat::First)/LoadbearerBeat::Period);
    static constexpr int32 Order[]={0,1,3,2,0,3,1,0,2,3};
    if(Beat<0 || Beat>=int32(UE_ARRAY_COUNT(Order)))return;
    // Consume even stale stamps, so relevance changes or a corrected client
    // clock cannot replay a missed beat. No scheduled callback survives a break.
    auto Once=[&](double& Last,double Delay,ECue Cue,float Gain)
    {
        if(State.Stamp<=Last || T<Delay)return;
        Last=State.Stamp;
        if(T-Delay<.17)S.Play(*this,Cue,State.Origin,Gain);
    };
    Once(S.Slap[Slot],0.,Variant(ECue::Palm0,Order[Beat]),.91f);
    Once(S.Wave[Slot],Charge,Variant(ECue::Wave0,Order[Beat]+1),1.f);
    Once(S.Ring[Slot],.575,Variant(ECue::Chain0,Order[Beat]),.39f);
}

void ALoadbearerLord::PresentAudio(double Now,float Time,float Length)
{
    using namespace LoadbearerSound;
    using P=ELoadbearerPose;
    using C=ECue;
    auto& S=*Audio;
    const P Pose=Motion.Pose;
    const bool bNew=S.Serial!=Motion.Serial;
    if(bNew)
    {
        S.LeavePose();
        S.Serial=Motion.Serial;
        S.LastTime=-1.f;
    }
    const float Previous=S.LastTime;
    S.LastTime=FMath::Max(Time,Previous);
    const double Age=Now-Motion.Started;
    const FVector Body=GetActorLocation();
    const FVector Feet=Body-FVector::UpVector*(GetCapsuleComponent()->GetScaledCapsuleHalfHeight()-12.);
    const FVector Rock=Stone && Motion.bUnbound ? Stone->GetComponentLocation() : Body;
    const FVector Head=Body+FVector::UpVector*(97.*BodyScale);
    const bool Left=Motion.HasLeftAxe();
    const FVector Hand=Body+(GetActorRightVector()*(Left?-108.:108.)+GetActorForwardVector()*88.)*BodyScale;
    const auto Voice=Variant(C::Exhale0,Motion.Serial);
    const auto Chain=Variant(C::Chain0,Motion.Serial);
    const auto Boot=Variant(C::Step0,Motion.Serial);

    // Both the host and proxies consume the same replicated evidence. On a
    // proxy, wait for the buffered stone to reach the actual collision.
    if(AcceptedStrike.Stamp>S.HitStamp || StoneLanding.Stamp>S.SlamStamp)
    {
        const double Display=StoneBody && !HasAuthority() &&
            (Motion.IsStoneStrike() || Pose==P::Sling) ? StoneBody->PresentationTime(Now) : Now;
        auto Contact=[&](const FLoadbearerPulse& Event,double& Seen,C Id,float Gain)
        {
            if(Event.Stamp<=Seen || Display<Event.Stamp)return;
            Seen=Event.Stamp;
            if(Display-Event.Stamp<=.22 && Pose!=P::Death)
                S.Play(*this,Id,Event.Origin,Gain);
        };
        Contact(AcceptedStrike,S.HitStamp,Variant(C::Flesh0,Motion.Serial),
            Pose==P::Slash || Pose==P::Backswing || Motion.IsChainSweep() ? 1.f : .73f);
        Contact(StoneLanding,S.SlamStamp,Motion.IsShortStone()?C::NearRock:C::FarRock,1.f);
    }

    if(Pose==P::Idle || Pose==P::Stun)
    {
        if(Now>=S.NextBreath && !S.Breath.IsValid())
        {
            if(S.Bank && !S.Bank->HasLoadCompleted())
            {
                S.NextBreath=Now+.08;
                return;
            }
            S.NextBreath=Now+(Pose==P::Stun ? 2.55 : 4.26);
            S.Play(*this,Pose==P::Stun ? C::Stun : (Motion.bUnbound ? C::FreeBreath : C::Breath),
                Head,Pose==P::Stun ? .9f : .76f,&S.Breath);
        }
        return;
    }
    if(Pose==P::Move)
    {
        // V41 sole() plants the left foot at .48 and the right at .98.
        // Use the already distance-corrected remote stride, including wraps.
        const double Phase=Time/Length;
        const double From=Previous/Length;
        const bool Wrap=!bNew && From-Phase>.5;
        if(Wrap)S.LastTime=Time;
        auto Crossed=[&](double Mark)
        {
            if(bNew || (Wrap ? Mark<=From && Mark>Phase : Mark<=From || Mark>Phase))return false;
            return Phase-Mark+(Phase<Mark ? 1. : 0.)<.16;
        };
        const bool LeftPlant=Crossed(.48);
        const bool RightPlant=Crossed(.98) || (bNew && Phase<.055);
        if((LeftPlant || RightPlant) && (S.LastStep<0. || Now-S.LastStep>.24))
        {
            S.LastStep=Now;
            S.Step=(S.Step+1)%4;
            const FVector Sole=Feet+(GetActorRightVector()*(LeftPlant ? -41. : 41.)+GetActorForwardVector()*43.)*BodyScale;
            S.Play(*this,Variant(C::Step0,S.Step),Sole,.85f);
            S.Play(*this,Variant(C::Chain0,S.Step),Body,.46f);
        }
        if(Now>=S.NextDrag && Motion.Rate>.21f)
        {
            S.NextDrag=Now+(Motion.bUnbound ? 1.37 : 1.70);
            S.Play(*this,Motion.bUnbound ? C::RockDrag : C::AxeDrag,
                Motion.bUnbound ? Rock : Feet+(-GetActorForwardVector()*142.+GetActorRightVector()*112.)*BodyScale,
                .70f*FMath::Clamp(Motion.Rate,.4f,1.f),&S.Drag);
        }
        return;
    }

    // Source-frame crossings, not wall-clock timers. Rate changes, hit stop,
    // windup holds, and direct seeks use exactly the position given to the mesh.
    auto At=[&](float Frame,C Id,const FVector& Where,float Gain=1.f,TWeakObjectPtr<UAudioComponent>* Layer=nullptr)
    {
        const float Cursor=Time*60.f;
        if(Previous*60.f>=Frame || Cursor<Frame || Cursor-Frame>12.f)return;
        if(bNew && Age>Frame/60.+.25 && Frame<12.f)return;
        S.Play(*this,Id,Where,Gain,Layer);
    };

    switch(Pose)
    {
    case P::Slash:
        At(1,Chain,Body,.56f);
        At(27,Voice,Head,.77f);
        At(Left ? 34 : 35,Left ? C::LeftSlash : C::Slash,Hand);
        At(80,C::Chain2,Body,.57f);
        break;
    case P::Backswing:
        // The continuation joins the authored clip on frame six.
        At(6,Voice,Head,.76f);
        At(8,Left ? C::LeftReverse : C::Reverse,Hand);
        At(46,Chain,Body,.68f);
        At(60,Boot,Feet,.60f);
        break;
    case P::Chop:
    case P::Reach:
        At(2,C::LiftAxe,Hand,.83f);
        At(67,Voice,Head,.72f);
        if(Pose==P::Chop)
        {
            At(69,C::Chop,Hand);
            At(124,Chain,Body,.57f);
            At(151,Boot,Feet,.67f);
        }
        else
        {
            At(71,C::Reach,Hand);
            At(74,Boot,Feet,.62f);
        }
        break;
    case P::Pullback:
        At(0,C::Pull,Hand);
        At(3,Voice,Head,.77f);
        At(19,Chain,Body,.66f);
        break;
    case P::Leap:
        At(0,C::LiftAxe,Hand,.82f);
        At(25,Chain,Body,.58f);
        At(54,Voice,Head,.78f);
        if(Motion.LaunchAge>=0.f && S.LaunchStamp<Motion.Started)
        {
            S.LaunchStamp=Motion.Started;
            if(Age-Motion.LaunchAge<.16)S.Play(*this,C::Jump,Feet);
        }
        At(96,C::LeapCut,Hand);
        At(135,C::Chain0,Feet,.58f);
        At(172,C::Recover,Head,.55f);
        break;
    case P::Cast:
        At(2,C::Chain0,Body,.61f);
        At(23,C::Roar,Head,1.f,&S.Wind);
        At(100,C::RitualLiftAxe,Hand,.86f);
        // Throw and spin come from Flight.Start, the two ranges release at different frames.
        At(205,C::RitualYank,Hand);
        At(224,Voice,Head,.78f);
        At(224,C::Tear,Body); // 190 ms internal tension before the rip at frame 235.
        break;
    case P::Sling:
        At(0,C::Yank,Hand,.85f);
        At(14,Voice,Head,.77f);
        At(17,C::Sling,Rock);
        break;
    case P::StoneCast:
        // Both variants share the take-up until StoneLock. Range is not
        // authoritative before then, so don't perform the far step early.
        At(6,C::Yank,Body,.84f);
        if(Motion.StoneRange<=0.f)
        {
            // A late range packet may still arrive inside the step or throw
            // window. Freeze only this sound cursor until it is known.
            S.LastTime=FMath::Min(S.LastTime,float(FLoadbearerMotion::StoneLock)/60.f);
            break;
        }
        At(25,Boot,Feet,.82f);
        if(Motion.IsShortStone())
        {
            At(30,C::StoneNear,Rock);
            At(31,Voice,Head,.77f);
            At(108,C::RockDrag,Rock,.59f,&S.Drag);
        }
        else
        {
            At(28,Voice,Head,.8f);
            At(46,C::StoneFar,Rock);
            At(115,Chain,Body,.65f);
            At(133,C::RockDrag,Rock,.57f,&S.Drag);
        }
        break;
    case P::StoneSweep:
        At(5,C::Yank,Body,.86f);
        At(23,Voice,Head,.8f);
        At(24,C::Sweep,Rock);
        break;
    case P::StoneReturn:
        At(0,C::Yank,Body,.66f);
        At(6,C::SweepBack,Rock);
        At(14,Voice,Head,.8f);
        break;
    case P::Retrieve:
        At(3,Boot,Feet,.8f);
        // Suction begins at frame 14 and the latch inside this cue is 344 ms later.
        At(15,C::Pickup,Flight.Point,.93f,&S.Wind);
        At(43,Chain,Body,.68f);
        At(55,Voice,Head,.52f);
        break;
    case P::Resonance:
        At(0,Chain,Body,.65f);
        At(17,Voice,Head,.79f);
        At(24,C::RitualYank,Body);
        At(37,C::RitualRockDrag,Rock,.72f,&S.Drag);
        At(48,Boot,Feet,.72f);
        At(LoadbearerBeat::Catch,C::Chain2,Hand,.63f);
        At(LoadbearerBeat::LiftOff,Voice,Head,.74f);
        At(LoadbearerBeat::Apex,C::ResonanceWind,Rock,.9f,&S.Wind);
        At(LoadbearerBeat::Drive,C::StoneNear,Rock,.66f);
        // Impact comes from the replicated physical contact, not a timer.
        for(int32 I=0;I<LoadbearerBeat::Count;I+=3)
            At(LoadbearerBeat::First+I*LoadbearerBeat::Period-15,Variant(C::Exhale0,I),Head,.68f);
        if(IsValid(Resonator) && Resonator->CastId==Motion.Serial && Resonator->HitTime>S.SealStamp)
        {
            S.SealStamp=Resonator->HitTime;
            if(Now-S.SealStamp<.18 && Now>=S.NextSeal)
            {
                S.NextSeal=Now+.10;
                S.Play(*this,C::SealHit,Rock,.9f);
            }
        }
        At(LoadbearerBeat::End+2,C::RitualYank,Body,.61f);
        At(LoadbearerBeat::End+26,C::RitualNearRock,Rock,.54f);
        At(LoadbearerBeat::End+53,C::RitualRecover,Head,.58f);
        break;
    case P::StoneBreak:
        At(0,C::SealBreak,Rock);
        At(3,C::Hurt,Head,.78f);
        At(13,Chain,Body,.71f);
        At(28,C::Step3,Feet,.9f);
        At(52,C::Step1,Feet,.9f);
        At(78,C::Step0,Feet,.8f);
        At(94,C::RitualRecover,Head,.82f);
        break;
    case P::Hit:
        if(Now>=S.NextHurt && bNew && Age<.20)
        {
            S.NextHurt=Now+.32;
            S.Play(*this,C::Hurt,Head,.85f);
        }
        break;
    case P::Push:
        At(0,C::Push,Body);
        break;
    case P::Death:
        if(bNew && Age<=.36)
        {
            S.bHeardDeath=true;
            S.Play(*this,C::LastBreath,Head);
        }
        if(bTriedPhysics && !bSimulating && Age>=.92 && Age>=S.NextAnimatedProbe)
        {
            S.NextAnimatedProbe=Age+.08;
            CorpseAudio(0.f,true);
        }
        break;
    default:
        break;
    }
}

void ALoadbearerLord::CorpseAudio(float Dt,bool bSettled)
{
    using C=LoadbearerSound::ECue;
    auto& S=*Audio;
    if(!S.bHeardDeath || S.bFell)return;
    if(!S.bReleased)
    {
        S.bReleased=true;
        S.Play(*this,C::Release,GetActorLocation(),.76f);
    }

    // Test only the trunk, at 20 Hz until its first contact. Feet are already
    // on the ground during handoff and must not trigger the body impact.
    if(!bSettled)
    {
        S.ProbeIn-=Dt;
        if(!bSimulating || SimSeconds<.17f || S.ProbeIn>0.f)return;
        S.ProbeIn=.05f;
    }
    const FVector Pelvis=GetMesh()->GetSocketLocation(TEXT("pelvis"));
    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_WorldStatic);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(LoadbearerFallSound),false,this);
    FHitResult Floor;
    const double Reach=(bSettled ? 70. : 42.)*BodyScale;
    if(!GetWorld()->LineTraceSingleByObjectType(Floor,Pelvis+FVector::UpVector*14.,
        Pelvis-FVector::UpVector*Reach,Objects,Query) || Floor.ImpactNormal.Z<.4)
    {
        if(!bSettled || !bSimulating)return;
        Floor.ImpactPoint=Pelvis;
    }
    S.bFell=true;
    S.Play(*this,C::BodyFall,Floor.ImpactPoint);
    S.Play(*this,Motion.bUnbound ? C::Chain0 : C::RitualNearRock,Floor.ImpactPoint,
        Motion.bUnbound ? .69f : .51f);
}
