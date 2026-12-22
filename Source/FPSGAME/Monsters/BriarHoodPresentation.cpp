#include "BriarHoodMonster.h"
#include "BriarHoodTiming.h"
#include "MonsterCorpseRagdollComponent.h"
#include "MonsterRagdollPhysics.h"
#include "FatZombieAnimInstance.h"
#include "Animation/AnimSequence.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

void ABriarHoodMonster::OnRep_Cue()
{
    if(!HasAuthority()&&GetWorld())
    {
        const uint32 Token=(uint32(Cue.Serial)<<16)|Cue.SampleMs;
        if(ReceivedSampleAt<0.||SampleToken!=Token)
        {
            SampleToken=Token;
            ReceivedSampleAt=GetWorld()->GetTimeSeconds();
        }
        // Only recover a contact for an action we were already watching.
        // Initial relevance/streaming never replays historical impacts.
        if(bLoaded&&bPresented&&PresentedSerial==Cue.Serial&&Attacking()&&Cue.LastBeatPlusOne)
            QueueContact(Cue.Serial,Cue.LastBeatPlusOne-1,Cue.Start+double(Cue.ContactMs)*.001,Cue.ContactPoint);
    }
    if(!bLoaded||!GetWorld()||(bPresented&&Cue.Serial==PresentedSerial))return;
    const float Age=FMath::Max(0.f,float(Clock()-Cue.Start));
    if(IsValid(ActionVoice))ActionVoice->FadeOut(.065f,0.f);
    ActionVoice=nullptr;
    PresentedSerial=Cue.Serial;
    PlayedMask=0;
    bHeardBrake=false;
    PresentedAge=Age;
    // A cut lasts just two source frames. Do not let URO drop its only closed pose.
    GetMesh()->bEnableUpdateRateOptimizations=!Attacking()&&Cue.Action!=EBriarAction::Death;
    // A newly relevant actor can receive a reliable hit during streaming before
    // the mesh is ready. Skip exactly the same elapsed cuts as StepAudio.
    if(Age>.16f)
    {
        if(Cue.Action==EBriarAction::AttackClip&&Age*BriarTiming::Hz>=BriarTiming::Clip)PlayedMask=1;
        if(Cue.Action==EBriarAction::AttackFlurry)
            for(uint8 I=0;I<UE_ARRAY_COUNT(BriarTiming::Cuts);++I)
                if(Age*BriarTiming::Hz>=BriarTiming::Cuts[I])PlayedMask|=1u<<I;
        if(Cue.Action==EBriarAction::AttackRush&&Age*BriarTiming::Hz>=BriarTiming::Stop)PlayedMask=1;
    }
    bPresented=true;
    if(Cue.Action==EBriarAction::Death)
    {
        GetCharacterMovement()->DisableMovement();
        GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        GetMesh()->SetCollisionResponseToChannel(ECC_Visibility,ECR_Ignore);
        if(GetNetMode()==NM_DedicatedServer)
        {
            GetMesh()->SetComponentTickEnabled(false);
            SetActorTickEnabled(false);
            return;
        }
        Corpse->PrepareDeath(GetMesh());
    }
    AudioTime=Age<=.16f?-.001f:Age;
    StrideTime=0.f;
    Present(Age);
}

void ABriarHoodMonster::Present(float Age)
{
    auto* Anim=Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance());
    if(!Anim||!Clips.IsValidIndex(int32(Cue.Action)))return;
    auto* Clip=Clips[int32(Cue.Action)].Get();
    if(!Clip)return;
    PresentedAction=Cue.Action;
    if(Cue.bAlreadyDown&&Anim->ActiveClip)return;
    const bool bLoop=Cue.Action<=EBriarAction::Run||Cue.Action==EBriarAction::Stun;
    FMonsterClipTransition Settings;
    Settings.StartTime=bLoop?FMath::Fmod(Age,FMath::Max(.001f,Clip->GetPlayLength())):Age;
    Settings.bContinueOutgoingLoop=bLoop;
    const float Blend=Attacking()?.095f:(bLoop?.16f:.07f);
    Anim->TransitionTo(Clip,bLoop,true,Blend,Settings);
    StrideTime=Settings.StartTime;
    if(bLoop&&Age<=.16f)AudioTime=-.001f;
    if(bLoop&&Age>.16f)AudioTime=StrideTime;
}

void ABriarHoodMonster::UpdatePresentation(float Dt,float Age)
{
    if(GetNetMode()==NM_DedicatedServer&&IsMonsterDead())return;
    auto* Anim=Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance());
    if(!Anim)return;
    if(!bPresented||PresentedAction!=Cue.Action||!Anim->ActiveClip)Present(Age);
    if(!Anim->ActiveClip)return;
    const float Length=FMath::Max(.001f,Anim->ActiveClip->GetPlayLength());
    const bool bMove=Cue.Action==EBriarAction::Run||Cue.Action==EBriarAction::Walk;
    const bool bLoop=bMove||Cue.Action==EBriarAction::Idle||Cue.Action==EBriarAction::Stun;
    // A server-time adjustment can jump over both closed samples of a scissor bite.
    // Keep the damage clock untouched. Show the crossed pose for one evaluation and
    // recover the presentation drift over subsequent frames, without replaying old cues.
    float Next=FMath::Max(PresentedAge,Age);
    if(Cue.Action==EBriarAction::AttackClip||Cue.Action==EBriarAction::AttackFlurry)
    {
        if(Next-PresentedAge<.36f)
            Next=FMath::Min(Next,PresentedAge+1.35f*Dt+.002f);
        if(Cue.Action==EBriarAction::AttackFlurry)
        {
            // A stalled peer can receive the last hit while it is still showing
            // that cut. Dispatch it before advancing to the following snip.
            const uint8 Heard=PlayedMask;
            if(!PendingSounds.IsEmpty())PumpContactAudio();
            if(Heard!=PlayedMask&&Age-PresentedAge<.36f)
                Next=FMath::Min(Next,PresentedAge+.035f);
            // A closed blade on either side of a hitch reads as one long cut.
            // Keep one intermediate open sample before the next closing beat.
            for(int32 I=1;I<UE_ARRAY_COUNT(BriarTiming::Cuts);++I)
            {
                const float Open=.5f*(BriarTiming::Cuts[I-1]+BriarTiming::Cuts[I])/BriarTiming::Hz;
                const float Closing=(BriarTiming::Cuts[I]-2.f)/BriarTiming::Hz;
                if(PresentedAge<Open&&Next>=Closing&&Age-Open<.30f)
                    Next=FMath::Min(Next,Open);
            }
        }
        auto CatchClosure=[&](int32 Frame)
        {
            const float At=Frame/BriarTiming::Hz;
            if(PresentedAge<At&&Next>=At&&Age-At<.42f)
                Next=FMath::Min(Next,At+.010f);
        };
        if(Cue.Action==EBriarAction::AttackClip)CatchClosure(BriarTiming::Clip);
        else for(int32 Frame:BriarTiming::Cuts)CatchClosure(Frame);
    }
    PresentedAge=Next;
    float T=FMath::Min(BriarTiming::RushSample(PresentedAge,Cue.RushStoppedAt),Length);
    if(bLoop)
    {
        if(bMove)
        {
            const float Speed=GetVelocity().Size2D();
            StrideTime+=Dt*FMath::Clamp(Speed/(Cue.Action==EBriarAction::Run?330.f:100.f),0.f,1.8f);
        }
        else StrideTime=PresentedAge;
        T=FMath::Fmod(StrideTime,Length);
        if(T<AudioTime&&AudioTime-T>Length*.5f)AudioTime=-.001f;
    }
    if(!Cue.bAlreadyDown)Anim->SetCombatTime(T);
    if(GetNetMode()!=NM_DedicatedServer&&T>=AudioTime)
    {
        StepAudio(AudioTime,T);
        AudioTime=T;
    }
    if(!PendingSounds.IsEmpty())PumpContactAudio();
    if(Cue.Action!=EBriarAction::Death)return;
    const bool bHandoff=Age>=Length*MonsterCombatTuning::DeathAnimationFraction||Cue.bAlreadyDown;
    if(!Corpse->WasAttempted())
    {
        if(!Cue.bAlreadyDown)Corpse->RecordDeathPose(GetMesh(),Dt);
        if(bHandoff&&Corpse->Start(GetMesh(),FVector::ZeroVector,true))return;
    }
    if(Age>=Length||Cue.bAlreadyDown)
    {
        Corpse->FreezeAnimatedPose(GetMesh());
        SetActorTickEnabled(false);
    }
}

void ABriarHoodMonster::Sound(FName Id,FVector Point,float Gain,float Pitch,bool bFollow)
{
    if(GetNetMode()==NM_DedicatedServer||!Attenuation)return;
    auto* Wave=Waves.FindRef(Id).Get();
    if(!Wave)return;
#if WITH_EDITOR
    static const bool bWire=FParse::Param(FCommandLine::Get(),TEXT("BriarWire"));
    if(bWire)
    {
        const auto* Player=Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance());
        UE_LOG(LogTemp,Display,TEXT("BH_SFX seq=%u id=%s clip=%s at=%.4f pose=%.4f"),
            Cue.Serial,*Id.ToString(),Player?*GetNameSafe(Player->ActiveClip.Get()):TEXT("None"),
            Clock()-Cue.Start,Player?Player->ClipTime:-1.f);
    }
#endif
    if(bFollow)
    {
        if(IsValid(ActionVoice))ActionVoice->FadeOut(.06f,0.f);
        ActionVoice=UGameplayStatics::SpawnSoundAttached(Wave,GetMesh(),NAME_None,Point,
            EAttachLocation::KeepWorldPosition,true,Gain,Pitch,0.f,Attenuation);
    }
    else UGameplayStatics::PlaySoundAtLocation(this,Wave,Point,Gain,Pitch,0.f,Attenuation);
}

void ABriarHoodMonster::MulticastContact_Implementation(uint16 Serial,uint8 Beat,double ServerAt,FVector_NetQuantize Position)
{
#if WITH_EDITOR
    // Loss injection is confined to the opt-in wire fixture. Test the
    // replicated fallback independently from the reliable multicast.
    static const bool bWireLoss=FParse::Param(FCommandLine::Get(),TEXT("BriarWire"))&&FParse::Param(FCommandLine::Get(),TEXT("BriarLag"));
    if(bWireLoss&&!HasAuthority()&&Cue.Serial==Serial&&Cue.Action==EBriarAction::AttackClip)
    {
        UE_LOG(LogTemp,Display,TEXT("BH_DROP_RPC seq=%u beat=%u"),Serial,Beat);
        return;
    }
#endif
    QueueContact(Serial,Beat,ServerAt,Position);
}

void ABriarHoodMonster::QueueContact(uint16 Serial,uint8 Beat,double ServerAt,const FVector& Position)
{
    if(GetNetMode()==NM_DedicatedServer||Beat>=5)return;
    if((bPresented&&PresentedSerial==Serial&&(PlayedMask&(1u<<Beat)))||
       PendingSounds.ContainsByPredicate([Serial,Beat](const FContactSound& Item)
       {return Item.Serial==Serial&&Item.Beat==Beat;}))return;
    if(PendingSounds.Num()>=5)PendingSounds.RemoveAt(0);
    PendingSounds.Add(FContactSound{Serial,Beat,ServerAt,Position});
}

void ABriarHoodMonster::PumpContactAudio()
{
    const double Now=Clock();
    PendingSounds.RemoveAll([this,Now](const FContactSound& Event)
    {
        // An RPC can arrive before the matching replicated action, or after an interruption.
        const double Delay=Now-Event.ServerAt;
        if(Delay>.50||int16(Event.Serial-Cue.Serial)<0)return true;
        if(Event.Serial!=Cue.Serial||!bPresented||PresentedSerial!=Event.Serial)return false;
        if(!Attacking()||(PlayedMask&(1u<<Event.Beat)))return true;
        // Never replay an older beat past the next closure. A corrective
        // clock jump alone must not expire an impact still within its pose.
        if(Delay>.28&&(Cue.Action!=EBriarAction::AttackFlurry||Cue.Start+PresentedAge-Event.ServerAt>.28))return true;
        if(Cue.Action==EBriarAction::AttackFlurry&&Event.Beat+1<UE_ARRAY_COUNT(BriarTiming::Cuts)&&
           PresentedAge*BriarTiming::Hz>=BriarTiming::Cuts[Event.Beat+1])return true;
        if(Cue.Action==EBriarAction::AttackRush&&Now+.005<Event.ServerAt)return false;
        float Due=0.f;
        if(Cue.Action==EBriarAction::AttackClip)Due=BriarTiming::Clip/BriarTiming::Hz;
        if(Cue.Action==EBriarAction::AttackFlurry)Due=BriarTiming::Cuts[Event.Beat]/BriarTiming::Hz;
        // Same crossing as the mechanical cue. Even 1 ms of lookahead can put
        // the wet impact one rendered frame ahead of the blade sound.
        if(PresentedAge<Due)return false;
        PlayedMask|=1u<<Event.Beat;
        Sound(TEXT("Contact"),Event.Position,.86f,FMath::FRandRange(.94f,1.04f));
        return true;
    });
}

void ABriarHoodMonster::StepAudio(float From,float To)
{
    using namespace BriarTiming;
    // Local phase crossing: no multicast for predicted animation sounds, only confirmed impacts.
    auto Plays=[&](float Frame){return From*Hz<Frame && To*Hz>=Frame;};
    const FVector Origin=GetActorLocation();
    auto Foley=[&](float Frame,FName Id,float Volume,float Pitch=1.f,FName Bone=NAME_None,bool Follow=false)
    {
        if(!Plays(Frame))return;
        // After a long streaming hitch, avoid playing the whole skipped windup
        // on top of the blade. Keep the current closure and its confirmation.
        if((Cue.Action==EBriarAction::AttackClip||Cue.Action==EBriarAction::AttackFlurry)&&
           To-From>.18f&&To-Frame/Hz>.095f&&Id!=TEXT("Snip")&&Id!=TEXT("Finish"))return;
        const FVector At=Bone.IsNone()?Origin:GetMesh()->GetSocketLocation(Bone);
        Sound(Id,At,Volume,Pitch,Follow);
    };
    auto Foot=[&](float Frame,bool bLeft,float Level)
    {
        Foley(Frame,bLeft?TEXT("StepA"):TEXT("StepB"),Level,
            Cue.Action==EBriarAction::Run?1.11f:1.f,bLeft?TEXT("foot_l"):TEXT("foot_r"));
    };
    auto Bite=[&](int32 Frame,bool bHard,float Pitch)
    {
        Foley(Frame-8,TEXT("Draw"),.52f,Pitch,TEXT("shears"));
        Foley(Frame-4,TEXT("Slice"),bHard?.85f:.59f,Pitch,TEXT("shears"));
        Foley(Frame,bHard?TEXT("Finish"):TEXT("Snip"),bHard?1.f:.82f,Pitch,TEXT("shears"));
        Foley(Frame+3,TEXT("Chain"),.23f,Pitch,TEXT("shears"));
    };
    switch(Cue.Action)
    {
        case EBriarAction::Idle:
            Foley(15,TEXT("Breath"),.33f,1.f,TEXT("head"),true);
            Foley(119,TEXT("Open"),.35f,.78f,TEXT("shears"));
            Foley(143,TEXT("Snip"),.40f,.86f,TEXT("shears"));
            Foley(170,TEXT("Chain"),.18f,1.f,TEXT("shears"));break;
        case EBriarAction::Walk: Foot(1,false,.45f);Foot(43,true,.45f);break;
        case EBriarAction::Run: Foot(1,false,.61f);Foot(25,true,.61f);break;
        case EBriarAction::AttackClip:
            Foley(4,TEXT("Lift"),.67f,.98f,TEXT("shears"));
            Foley(13,TEXT("Open"),.68f,.92f,TEXT("shears"));
            Foley(19,TEXT("Grunt"),.55f,1.02f,TEXT("head"));
            Foot(22,true,.74f);Bite(Clip,true,.96f);Foot(58,true,.4f);break;
        case EBriarAction::AttackFlurry:
            Foley(3,TEXT("Lift"),.75f,1.10f,TEXT("shears"));
            Foley(14,TEXT("Drive"),.65f,1.15f,TEXT("head"),true);
            Foot(21,true,.72f);Foot(33,false,.57f);Foot(51,true,.56f);
            for(int32 I=0;I<5;++I)Bite(Cuts[I],I==4,I==4?.88f:1.f+.043f*I);
            Foley(75,TEXT("Open"),.70f,.82f,TEXT("shears"));
            Foley(82,TEXT("Grunt"),.72f,.93f,TEXT("head"));
            Foot(86,true,.82f);Foot(112,false,.45f);Foot(124,true,.41f);break;
        case EBriarAction::AttackRush:
            Foley(4,TEXT("Lift"),.74f,.95f,TEXT("shears"));
            Foley(15,TEXT("Drive"),.74f,.9f,TEXT("head"));
            Foley(26,TEXT("Open"),.55f,1.05f,TEXT("shears"));
            Foley(Drive,TEXT("Rush"),.76f,.82f,TEXT("spine_03"),true);
            Foot(Drive,false,.85f);
            if(Cue.RushStoppedAt<0.f)
            {
                Foot(53,true,.82f);Foot(67,false,.82f);Foot(81,true,.82f);
            }
            if(!bHeardBrake&&(Plays(94)||(Cue.RushStoppedAt>=0.f&&To>=Cue.RushStoppedAt&&To<Stop/Hz)))
            {
                if(IsValid(ActionVoice))ActionVoice->FadeOut(.055f,0.f);
                Sound(TEXT("Brake"),GetMesh()->GetSocketLocation(TEXT("foot_r")),.59f,.82f);
                bHeardBrake=true;
            }
            Foot(104,false,.83f);Foot(134,false,.49f);break;
        case EBriarAction::Hit: Foley(0,TEXT("Grunt"),.66f,1.12f,TEXT("head"));break;
        case EBriarAction::Stun:
            Foley(2,TEXT("Breath"),.55f,.86f,TEXT("head"),true);
            Foley(66,TEXT("Chain"),.25f,.9f,TEXT("shears"));break;
        case EBriarAction::Knockdown:
            Foley(0,TEXT("Grunt"),.78f,.8f,TEXT("head"));
            Foley(33,TEXT("Body"),.86f,.96f,TEXT("pelvis"));
            Foley(50,TEXT("Drop"),.77f,.88f,TEXT("shears"));break;
        case EBriarAction::GetUp:
            Foley(15,TEXT("Chain"),.34f,1.f,TEXT("shears"));
            Foley(38,TEXT("Grunt"),.53f,.84f,TEXT("head"));
            Foley(76,TEXT("Lift"),.46f,.98f,TEXT("shears"));
            Foot(92,false,.53f);Foot(113,true,.51f);break;
        case EBriarAction::Death:
            Foley(0,TEXT("Fall"),.85f,1.f,TEXT("head"));
            if(!Cue.bAlreadyDown)
            {
                Foley(23,TEXT("Chain"),.59f,1.05f,TEXT("shears"));
                Foley(53,TEXT("Drop"),.91f,.94f,TEXT("shears"));
                Foley(67,TEXT("Body"),1.f,.9f,TEXT("pelvis"));
            }
            break;
    }
}
