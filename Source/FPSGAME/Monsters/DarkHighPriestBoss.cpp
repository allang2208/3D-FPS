#include "DarkHighPriestBoss.h"
#include "../Combat/ArcaneGlassShieldComponent.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "ChoirScore.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HumanoidKnockdownComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterTargeting.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Skills/MagicOcclusion.h"
#include "FatZombieAnimInstance.h"

namespace ChoirCourt
{
    constexpr TCHAR Body[]=TEXT("/Game/Monsters/DarkHighPriest/Vestige/Meshes/SK_DHV_Vestige.SK_DHV_Vestige");
    constexpr TCHAR UnsealA[]=TEXT("/Game/Monsters/DarkHighPriest/Audio/S_DHP_Unseal_A.S_DHP_Unseal_A");
    constexpr TCHAR WardBreak[]=TEXT("/Game/Monsters/DarkHighPriest/Audio/S_DHP_WardBreak.S_DHP_WardBreak");
    constexpr float Start=84.f/60.f, ReachTime=Start+Choir::WaveRange/Choir::WaveSpeed;
    constexpr float Intro=186.f/60.f;
    static_assert(UE_ARRAY_COUNT(Choir::Notes)==int32(EChoirMove::None));
    FString RiteSound(const Choir::FNote& Spec)
    {
        return FString::Printf(TEXT("/Game/Monsters/DarkHighPriest/Audio/S_DHP_%s.S_DHP_%s"),Spec.Id,Spec.Id);
    }
    UAudioComponent* MakeVoice(ADarkHighPriestBoss& Priest,FName Name,const FVector& Offset)
    {
        auto* Voice=NewObject<UAudioComponent>(&Priest,Name);
        Voice->SetupAttachment(Priest.GetRootComponent());
        Voice->SetRelativeLocation(Offset);
        Voice->bAutoActivate=false;
        Voice->bAutoDestroy=false;
        Voice->bStopWhenOwnerDestroyed=true;
        Voice->bOverrideAttenuation=true;
        Voice->AttenuationOverrides.bAttenuate=true;
        Voice->AttenuationOverrides.bSpatialize=true;
        Voice->AttenuationOverrides.AttenuationShapeExtents=FVector(550.f,0.f,0.f);
        Voice->AttenuationOverrides.FalloffDistance=3200.f;
        Voice->RegisterComponent();
        return Voice;
    }
    FString Anim(const TCHAR* Key)
    {
        if(FCString::Strcmp(Key,TEXT("Death"))==0 || FCString::Strcmp(Key,TEXT("Knockdown"))==0 || FCString::Strcmp(Key,TEXT("GetUp"))==0)
            return FString::Printf(TEXT("/Game/Monsters/DarkHighPriest/Vesper/Animations/A_DHF_%s.A_DHF_%s"),Key,Key);
        return FString::Printf(TEXT("/Game/Monsters/DarkHighPriest/Animations/A_DHP_%s.A_DHP_%s"),Key,Key);
    }
}

ADarkHighPriestBoss::ADarkHighPriestBoss(const FObjectInitializer& Init):Super(Init)
{
    Tags.Remove(TEXT("NurseZombie"));
    Tags.AddUnique(TEXT("DarkHighPriest"));
    Level=14;
    Rank=EMonsterRank::Boss;
    ExperienceReward=800;
    Health=MaxHealth=18500.f;
    WalkSpeed=164.f;
    AggroRadius=3800.f;
    AttackDamage=104.f;
    MagicAttack=116.f;
    AttackRange=1120.f;
    ContactTime=ChoirCourt::Start;
    ContactEnd=ChoirCourt::ReachTime;
    StepSoundVolume=0.f;
    GetCapsuleComponent()->InitCapsuleSize(70.f,SpawnHeight-1.f);
    GetMesh()->SetRelativeLocation(FVector(0,0,1.f-SpawnHeight));
    GetMesh()->SetRelativeRotation(FRotator(0,-90,0));
    GetMesh()->SetRelativeScale3D(FVector(1.58f));
    auto* Move=GetCharacterMovement();
    Move->SetUpdateNavAgentWithOwnersCollisions(false);
    Move->GetNavAgentPropertiesRef().AgentRadius=34.f;
    Move->GetNavAgentPropertiesRef().AgentHeight=184.f;
    RecoveryTime=.71f;
}

const TCHAR* ADarkHighPriestBoss::VestigePath(){return ChoirCourt::Body;}
void ADarkHighPriestBoss::GatherAssetPaths(TArray<FSoftObjectPath>& Out,bool Visuals)
{
    Out.AddUnique(FSoftObjectPath(ChoirCourt::Body));
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/DarkHighPriest/Vestige/Animations/A_DHV_Unseal.A_DHV_Unseal")));
    for(const TCHAR* Key:{TEXT("Idle"),TEXT("Hover"),TEXT("Death"),
        TEXT("Stagger"),TEXT("Dizzy"),TEXT("Knockdown"),TEXT("GetUp"),TEXT("ProneGetUp")})
        Out.AddUnique(FSoftObjectPath(ChoirCourt::Anim(Key)));
    for(uint8 I=0;I<8;++I)Out.AddUnique(FSoftObjectPath(Choir::Anim(EChoirMove(I))));
    if(Visuals)UArcaneGlassShieldComponent::GatherAssetPaths(Out,FArcaneGlassShieldConfig{});
    if(Visuals)
    {
        for(const TCHAR* Path:{Choir::GlowPath,Choir::InkPath,ChoirCourt::UnsealA,ChoirCourt::WardBreak})
            Out.AddUnique(FSoftObjectPath(Path));
        for(const auto& Spec:Choir::Notes)
            Out.AddUnique(FSoftObjectPath(ChoirCourt::RiteSound(Spec)));
    }
}

void ADarkHighPriestBoss::PreInitializeComponents()
{
    Super::PreInitializeComponents();
    // Evaluate this frame's explicit combat time before skinning on local and replicated actors.
    GetMesh()->AddTickPrerequisiteActor(this);
    GetMesh()->AddTickPrerequisiteComponent(Combat);
    VisualMesh=LoadObject<USkeletalMesh>(nullptr,ChoirCourt::Body);
    if(!VisualMesh)return;
    // MonsterCombat registers the camera blockers in component BeginPlay, before the
    // inherited character installs its mesh. Supply the head socket for that first registration.
    if(GetMesh()->GetSkeletalMeshAsset()!=VisualMesh)GetMesh()->SetSkeletalMeshAsset(VisualMesh);
    auto Clip=[this](const TCHAR* Key)
    {
        auto* Seq=LoadObject<UAnimSequence>(nullptr,*ChoirCourt::Anim(Key));
        return Seq&&Seq->GetSkeleton()==VisualMesh->GetSkeleton()?Seq:nullptr;
    };
    IdleClip=Clip(TEXT("Idle"));WalkClip=Clip(TEXT("Hover"));
    Moves.Reset();
    for(uint8 I=0;I<8;++I)
    {
        auto* Seq=LoadObject<UAnimSequence>(nullptr,*Choir::Anim(EChoirMove(I)));
        Moves.Add(Seq&&Seq->GetSkeleton()==VisualMesh->GetSkeleton()?Seq:nullptr);
    }
    AttackClip=Moves[0];DeathClip=Clip(TEXT("Death"));
    EntryClip=LoadObject<UAnimSequence>(nullptr,TEXT("/Game/Monsters/DarkHighPriest/Vestige/Animations/A_DHV_Unseal.A_DHV_Unseal"));
    if(!EntryClip||EntryClip->GetSkeleton()!=VisualMesh->GetSkeleton())EntryClip=Clip(TEXT("Visitation"));
    Combat->HitClip=Clip(TEXT("Stagger"));Combat->DizzyClip=Clip(TEXT("Dizzy"));
    Knockdown->FallClip=Clip(TEXT("Knockdown"));Knockdown->GetUpClip=Clip(TEXT("GetUp"));
    Knockdown->ProneGetUpClip=Clip(TEXT("ProneGetUp"));
    if(GetNetMode()!=NM_DedicatedServer)
    {
        BindFX();
        RiteSounds.Reset(UE_ARRAY_COUNT(Choir::Notes));
        for(const auto& Spec:Choir::Notes)
            RiteSounds.Add(LoadObject<USoundBase>(nullptr,*ChoirCourt::RiteSound(Spec)));
        EntryVoice=ChoirCourt::MakeVoice(*this,TEXT("PriestUnseal"),FVector(48.f,0.f,78.f));
        EntryVoice->SetSound(LoadObject<USoundBase>(nullptr,ChoirCourt::UnsealA));
        RiteVoice=ChoirCourt::MakeVoice(*this,TEXT("PriestRite"),FVector(28.f,0.f,72.f));
        BreakVoice=ChoirCourt::MakeVoice(*this,TEXT("PriestWardBreak"),Choir::WardOffset);
        // Leave the sound of the fragments at the contact point when the caster moves.
        BreakVoice->SetAbsolute(true,false,false);
        BreakVoice->SetSound(LoadObject<USoundBase>(nullptr,ChoirCourt::WardBreak));
    }
}

void ADarkHighPriestBoss::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ADarkHighPriestBoss,RevealedAt);
    DOREPLIFETIME(ADarkHighPriestBoss,DismountAt);
    DOREPLIFETIME(ADarkHighPriestBoss,Rite);
    DOREPLIFETIME(ADarkHighPriestBoss,Shield);
}
double ADarkHighPriestBoss::Age() const
{
    const AGameStateBase* GS=GetWorld()->GetGameState();
    return RevealedAt<0.?ChoirCourt::Intro:(GS?GS->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds())-RevealedAt;
}
void ADarkHighPriestBoss::BeginPlay()
{
    if(HasAuthority())
    {
        const auto* GS=GetWorld()->GetGameState();
        RevealedAt=GS?GS->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds();
        SetAttackCooldown(ChoirCourt::Intro);
    }
    Super::BeginPlay();
    if(State==ENurseState::Dead){StartDeathPresentation();return;}
    TryPresentEntry();
    if(!HasAuthority()&&State==ENurseState::Attack)PresentRemoteRite();
}
void ADarkHighPriestBoss::OnRep_RevealedAt()
{
    if(HasActorBegunPlay())TryPresentEntry();
}
void ADarkHighPriestBoss::TryPresentEntry()
{
    if(bEntryConsumed||RevealedAt<0.||!EntryClip)return;
    bEntryConsumed=true;
    const float EntryTime=FMath::Max(0.f,float(Age()));
    if(EntryTime<ChoirCourt::Intro&&!IsMonsterDead()&&!IsMonsterControlled()&&
       (State==ENurseState::Idle||State==ENurseState::Chase)&&Rite.Move==EChoirMove::None)
    {
        bShowingEntry=true;
        GetCharacterMovement()->MaxWalkSpeed=0.f;
        StartStateAnimation(EntryClip,false);
        SetAttackAnimationTime(EntryTime);
        // The selected 3.1 s take already contains the mask fracture at 0.86 s.
        // Use the same replicated reveal clock for the pose and audio on late relevance.
        if(EntryVoice)EntryVoice->Play(EntryTime);
    }
}
void ADarkHighPriestBoss::FinishEntry()
{
    if(!bShowingEntry)return;
    bShowingEntry=false;
    if(EntryVoice)EntryVoice->FadeOut(.055f,0.f);
    GetCharacterMovement()->MaxWalkSpeed=WalkSpeed;
}
void ADarkHighPriestBoss::StartRiteSound(float Position)
{
    // A replicated aim update or an animation restart may present the same cast again.
    // Keep the last identity even after fading so a late packet cannot retrigger it.
    if(!RiteVoice||Rite.Move==EChoirMove::None||Rite.Started<0.||
        (Rite.Serial==LastSoundSerial&&Rite.Started==LastSoundStart))return;
    LastSoundSerial=Rite.Serial;
    LastSoundStart=Rite.Started;
    StopRiteSound();
    const int32 Index=int32(Rite.Move);
    USoundBase* Cue=RiteSounds.IsValidIndex(Index)?RiteSounds[Index].Get():nullptr;
    if(!Cue||Position>=Cue->GetDuration()||IsMonsterDead()||IsMonsterControlled())return;
    // The files include the wind-up. The clip clock already accounts for network delay.
    RiteVoice->SetSound(Cue);
    RiteVoice->Play(FMath::Max(0.f,Position));
    bRiteSoundActive=true;
#if WITH_EDITOR
    ++PresentedRiteVoices;
#endif
}
void ADarkHighPriestBoss::StopRiteSound()
{
    if(!bRiteSoundActive)return;
    bRiteSoundActive=false;
    if(RiteVoice)RiteVoice->FadeOut(.055f,0.f);
}
void ADarkHighPriestBoss::StartStateAnimation(UAnimSequence* Clip,bool Loop)
{
    if(!Clip)return;
    // State and the cast packet can arrive in either order. Never present the
    // default Rake or the previous move while the remote cast identity is unknown.
    if(!HasAuthority()&&State==ENurseState::Attack&&Clip==AttackClip)
    {
        if(!bHasPresentedRite||PresentedSerial!=Rite.Serial||PresentedStart!=Rite.Started||
           !Moves.IsValidIndex(uint8(Rite.Move))||Clip!=Moves[uint8(Rite.Move)])return;
        if(const auto* Player=Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance());
            Player&&Player->ActiveClip==Clip&&!Player->bLooping)return;
    }
    if(bShowingEntry&&(Clip==IdleClip||Clip==WalkClip))return;
    if(Clip!=AttackClip)FxTime=-1.f;
    if(!Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance()))
        GetMesh()->SetAnimInstanceClass(UFatZombieAnimInstance::StaticClass());
    if(auto* Player=Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance()))
    {
        if(Loop&&Player->bLooping&&Player->ActiveClip==Clip)return;
        FMonsterClipTransition Settings;
        Settings.bContinueOutgoingLoop=true;
        Player->TransitionTo(Clip,Loop,!Loop,Clip==EntryClip?.04f:.21f,Settings);
    }
    else Super::StartStateAnimation(Clip,Loop);
}
void ADarkHighPriestBoss::SetWalkAnimationRate(float)
{
    if(bShowingEntry)return;
    const float Rate=FMath::Clamp(float(GetVelocity().Size2D())/WalkSpeed,.35f,1.25f);
    if(auto* Player=Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance()))Player->SetLocomotionRate(Rate);
    else Super::SetWalkAnimationRate(Rate);
}
void ADarkHighPriestBoss::PresentRemoteRite()
{
    if(State!=ENurseState::Attack||IsMonsterDead()||IsMonsterControlled())return;
    const int32 Index=int32(Rite.Move);
    if(Rite.Started<0.||!Moves.IsValidIndex(Index)||!Moves[Index])return;
    const float AgeSec=FMath::Max(0.f,float(Now()-Rite.Started));
    const float End=Choir::Note(Rite.Move).Frames/60.f;
    if(AgeSec>=End)
    {
        if(FxTime>=0.f)StartStateAnimation(IdleClip,true);
        StopRiteSound();FxTime=-1.f;
        return;
    }
    FinishEntry();
    if(!bHasPresentedRite||Rite.Serial!=PresentedSerial||Rite.Started!=PresentedStart||AttackClip!=Moves[Index])
    {
        bHasPresentedRite=true;PresentedSerial=Rite.Serial;PresentedStart=Rite.Started;
        AttackClip=Moves[Index];
        StartStateAnimation(AttackClip,false);
    }
    if(auto* Player=Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance()))
        Player->SetCombatTime(AgeSec);
    else Super::SetAttackAnimationTime(AgeSec);
    FxTime=AgeSec;
    StartRiteSound(AgeSec);
}
void ADarkHighPriestBoss::SetAttackAnimationTime(float Seconds)
{
    if(!HasAuthority()&&State==ENurseState::Attack){PresentRemoteRite();return;}
    if(auto* Player=Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance()))
        Player->SetCombatTime(Seconds);
    else Super::SetAttackAnimationTime(Seconds);
    if(State==ENurseState::Attack)
    {
        FxTime=Seconds;
        StartRiteSound(Seconds);
    }
}

void ADarkHighPriestBoss::Tick(float Dt)
{
    const bool WasSinging=State==ENurseState::Attack;
    Super::Tick(Dt);
    if(bShowingEntry)
    {
        const float Time=FMath::Max(0.f,float(Age()));
        const bool Interrupted=(State!=ENurseState::Idle&&State!=ENurseState::Chase)||Knockdown->IsControlling();
        if(Interrupted||Time>=ChoirCourt::Intro)
        {
            FinishEntry();
            if(!Interrupted)StartStateAnimation(State==ENurseState::Chase?WalkClip:IdleClip,true);
        }
        else
        {
            SetAttackAnimationTime(Time);
        }
    }
    if(WasSinging&&State!=ENurseState::Attack)
    {
        ClearRite();
        if(HasAuthority()&&State==ENurseState::Recovery)StartStateAnimation(IdleClip,true);
    }
    if(State!=ENurseState::Attack && Rite.Move!=EChoirMove::None && HasAuthority())ClearRite();
    if(HasAuthority()&&Shield.Remaining>0 && (Now()>=Shield.Until || IsMonsterDead()))
    {
        Shield.Remaining=0;ForceNetUpdate();
    }
    if(GetNetMode()!=NM_DedicatedServer)
    {
        if(bRiteSoundActive&&(State!=ENurseState::Attack||IsMonsterControlled()||IsMonsterDead()))
            StopRiteSound();
        UpdateWardGlass();
        if(IsMonsterDead())
        {
            // The actual single-node death clock controls the final embers. A physics
            // handoff has no scripted landing, so it must not emit a second impact.
            if(auto* Player=GetMesh()->GetSingleNodeInstance();Player && Player->GetCurrentAsset()==DeathClip &&
                Player->GetCurrentTime()<2.36f)DrawRite(Player->GetCurrentTime());
            else HideFX();
            return;
        }
        if(bShowingEntry)DrawRite(-1.f);
        else if(!IsMonsterDead() && ((State==ENurseState::Attack&&Rite.Move!=EChoirMove::None&&FxTime>=0) ||
           bGlassVisible || HasAfterglow()))
            DrawRite(State==ENurseState::Attack?FxTime:-1.f);
        else HideFX();
    }
}

void ADarkHighPriestBoss::OnRep_Dismount()
{
    if(HasActorBegunPlay()&&State==ENurseState::Dead)StartDeathPresentation();
}
void ADarkHighPriestBoss::StartDeathPresentation()
{
    FinishEntry();
    ClearRite();HideFX();ClearWardGlass();
    if(BreakVoice)BreakVoice->Stop();
    if(HasAuthority())
    {
        Shield.Remaining=0;
        if(DismountAt<0.){DismountAt=Now();ForceNetUpdate();}
    }
    // A knockdown death is owned by the physics path. Do not replace it
    // with a fresh frame-zero animation when a proxy enters relevancy.
    if(DismountAt<0.||bDismountPresented||(!HasAuthority()&&!HasActorBegunPlay()&&!IsActorBeginningPlay()))return;
    bDismountPresented=true;
    GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    if(DeathClip)
    {
        GetMesh()->PlayAnimation(DeathClip,false);
        const float AgeSec=FMath::Max(0.f,float(Now()-DismountAt));
        GetMesh()->SetPosition(FMath::Min(AgeSec,DeathClip->GetPlayLength()),false);
        GetMesh()->SetPlayRate(1.f);
    }
    else Super::StartDeathPresentation();
}
