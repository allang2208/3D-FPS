#include "ChestSerpentElite.h"
#include "MonsterAIController.h"
#include "FatZombieAnimInstance.h"
#include "Animation/AnimSequence.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundAttenuation.h"
#include "MonsterTargeting.h"
#include "../UI/ColdSteelWorldInteraction.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/CharacterMovementComponent.h"

bool AChestSerpentElite::PrepareClosedSpawn()
{
    if (!HasAuthority() || HasActorBegunPlay() || !DisguiseChest || !GetMesh())return false;
    EnsureAssetsLoaded();
    if (!DisguiseChest->GetStaticMesh() || !VisualMesh || !EmergeClip)return false;

    // Set the initial replicated state before possession, BeginPlay and the first net update.
    bRevealed=false;
    bEmerging=false;
    EmergeStartServerTime=0.f;
    EmergeElapsed=0.f;
    RevealCueMask=0;
    bEmergeSmokeSpawned=false;
    SyncDisguise();
    return IsDisguised();
}

void AChestSerpentElite::SpawnDefaultController()
{
    // Avoid acquiring a target, a path or a wander destination while the shell is closed.
    if (!IsDisguised() && State!=ENurseState::Dead)Super::SpawnDefaultController();
}

void AChestSerpentElite::SyncDisguise()
{
    if (!DisguiseChest || !GetMesh())return;
    const bool Closed=IsDisguised() && DisguiseChest->GetStaticMesh()!=nullptr;
    DisguiseChest->SetRelativeLocation(FVector(0,0,-GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight()-1.8));
    DisguiseChest->SetCollisionEnabled(Closed ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
    DisguiseChest->SetHiddenInGame(!Closed);
    DisguiseChest->SetVisibility(Closed);
    GetMesh()->SetHiddenInGame(Closed);
    GetMesh()->SetVisibility(!Closed);
    GetMesh()->SetCollisionEnabled(Closed || State==ENurseState::Dead ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryOnly);
    GetMesh()->SetComponentTickEnabled(!Closed);
    if (Closed)
    {
        GetCharacterMovement()->StopMovementImmediately();
        if (BodyVoice){BodyVoice->Stop();BodyVoice->SetVolumeMultiplier(0.f);}
        if (StepVoice)StepVoice->Stop();
    }
    else if (State!=ENurseState::Dead && GetNetMode()!=NM_DedicatedServer)
    {
        if (BodyVoice && BodyVoice->Sound)
        {
            BodyVoice->SetVolumeMultiplier(IdleVoiceVolume);
            if(!BodyVoice->IsPlaying())BodyVoice->Play();
        }
    }
}

void AChestSerpentElite::OnRep_Revealed()
{
    if (!HasActorBegunPlay())return;
    SyncDisguise();
    if (IsEmerging())
    {
        // The inherited replicated start clock can arrive with the reveal flag.
        EmergeElapsed=FMath::Clamp(float(CurrentSyncedServerTime()-EmergeStartServerTime),0.f,EmergeDuration);
        ApplyEmergePresentation();
        return;
    }
    // State and the attack cue may have arrived in either order, including late join.
    if (State==ENurseState::Attack)StartStateAnimation(GetClipForKind(ActiveAttackKind),false);
    else if (State==ENurseState::Idle || State==ENurseState::Chase)
        StartStateAnimation(State==ENurseState::Chase ? WalkClip.Get() : IdleClip.Get(),true);
}

void AChestSerpentElite::Reveal(APawn* Source)
{
    if (!HasAuthority() || !IsDisguised())return;
    bRevealed=true;
    FlushNetDormancy();
    SyncDisguise();
    if (EmergeClip && DisguiseChest->GetStaticMesh())
    {
        // A single authoritative launch for E and damage. The normal hit still applies.
        BeginUndergroundEmerge(EmergeClip->GetPlayLength());
        SetAttackCooldown(EmergeDuration+.075f);
    }
    else
    {
        SetAttackCooldown(.45f);
        StartStateAnimation(IdleClip,true);
    }
    if (!GetController())SpawnDefaultController();
    if (auto* AI=Cast<AMonsterAIController>(GetController()))
    {
        AI->SetDecisionEnabled(true);
        if (MonsterTargeting::IsLivingOpponent(Source))AI->RememberDamage(Source);
        AI->UpdateKnowledge();
    }
    ForceNetUpdate();
}

void AChestSerpentElite::OpenDisguise(APlayerController* PC)
{
    if (!HasAuthority() || !IsDisguised() || !IsValid(PC) || PC->GetWorld()!=GetWorld())return;
    APawn* User=PC->GetPawn();
    if (!MonsterTargeting::IsLivingOpponent(User) || !ColdSteelWorldInteraction::IsFocused(User,this))return;
    Reveal(User);
}

float AChestSerpentElite::TakeDamage(float Damage,const FDamageEvent& Event,AController* InstigatorController,AActor* Causer)
{
    // Swap before mitigation and pass the original hit through exactly once, including lethal openers.
    if (HasAuthority() && Damage>0.f && IsDisguised())
    {
        APawn* Attacker=InstigatorController ? InstigatorController->GetPawn() : nullptr;
        if (!Attacker && IsValid(Causer))Attacker=Causer->GetInstigator();
        if (!Attacker)Attacker=Cast<APawn>(Causer);
        Reveal(Attacker);
    }
    return Super::TakeDamage(Damage,Event,InstigatorController,Causer);
}

void AChestSerpentElite::ApplyEmergePresentation()
{
    if (!IsEmerging() || IsDisguised() || !EmergeClip || !GetMesh())return;
    SyncDisguise();
    GetMesh()->SetBoundsScale(1.35f);
    if (auto* Player=GetBlendedAnimation())
    {
        if (Player->ActiveClip!=EmergeClip)
            Player->TransitionTo(EmergeClip,false,true,0.f);
        Player->SetCombatTime(FMath::Clamp(EmergeElapsed,0.f,EmergeClip->GetPlayLength()));
        // The closed shell and rig share the same floor pivot. Never display the
        // old standing pose while waiting for the next skeletal tick.
        GetMesh()->TickAnimation(0.f,false);
        GetMesh()->RefreshBoneTransforms();
    }
    StepRevealCues(EmergeElapsed);
}

void AChestSerpentElite::StepRevealCues(float Elapsed)
{
    if (GetNetMode()==NM_DedicatedServer || !GetWorld() || !IsEmerging())return;
    const FVector Up=FVector::UpVector;
    const FVector Forward=GetActorForwardVector();
    const FVector Right=GetActorRightVector();
    const FVector Floor=GetActorLocation()-Up*(GetCapsuleComponent()->GetScaledCapsuleHalfHeight()+1.8f);
    auto Emit=[&](uint8 Bit,float At,float Lateral,float Ahead,float Height,
                  float OutSpeed,float ForwardSpeed,float Rise,float Size,float Alpha,float Grey)
    {
        if ((RevealCueMask&Bit)!=0 || Elapsed<At)return;
        RevealCueMask|=Bit;
        const float Late=Elapsed-At;
        if (Late>.155f)return; // seek the pose only on late relevancy
        if (Bit==1 && SlamSealSound)
            UGameplayStatics::PlaySoundAtLocation(this,SlamSealSound,Floor+Up*49,.83f,1.19f,Late,GetCachedSoundAttenuation(1350.f));
        if (Bit==4 && TailWhipSound)
            UGameplayStatics::PlaySoundAtLocation(this,TailWhipSound,Floor+Up*42,.68f,.87f,Late,GetCachedSoundAttenuation(1500.f));
        if (!RevealSmoke)return;
        for (const double Sign : {-1.,1.})
        {
            const FVector Point=Floor+Right*(Sign*Lateral)+Forward*Ahead+Up*Height;
            const FVector Velocity=Right*(Sign*OutSpeed)+Forward*ForwardSpeed+Up*Rise;
            UNiagaraComponent* Smoke=UNiagaraFunctionLibrary::SpawnSystemAtLocation(
                GetWorld(),RevealSmoke,Point,Velocity.Rotation(),FVector::OneVector,true,false,ENCPoolMethod::AutoRelease);
            if(!Smoke)continue;
            Smoke->SetCastShadow(false);
            Smoke->SetVariableFloat(TEXT("User.SpawnRate"),0.f);
            Smoke->SetVariableFloat(TEXT("User.SmokeScale"),Size);
            Smoke->SetVariableFloat(TEXT("User.SmokeForwardSpeed"),float(Velocity.Size()));
            Smoke->SetVariableFloat(TEXT("User.SmokeSpreadScale"),1.f);
            Smoke->SetVariableFloat(TEXT("User.SmokeTailBlend"),0.f);
            Smoke->SetVariableFloat(TEXT("User.SightProtection"),.10f);
            Smoke->SetVariableVec3(TEXT("User.SmokeDrift"),Up*13.f+Right*(Sign*8.)-Forward*6.f);
            Smoke->SetVariableLinearColor(TEXT("User.Smoke Color"),FLinearColor(Grey*.97f,Grey,Grey*1.025f,Alpha));
            Smoke->Activate(true);
            if (Late>1.f/60.f) Smoke->AdvanceSimulation(FMath::FloorToInt(Late*60.f),1.f/60.f);
        }
    };
    // Paired one-shots from the latch, rear seam, then the sides of the loaded coil.
    // Send the dense plumes away from the centre so the neck remains legible.
    Emit( 1,.028f,37.f, 24.f,45.f,173.f, 108.f, 86.f, .80f,.80f,.64f);
    Emit( 2,.082f,31.f,-14.f,18.f,174.f, -84.f, 87.f, .96f,.91f,.39f);
    Emit( 4,.160f,24.f,  7.f,17.f,231.f,  54.f, 85.f,1.55f,.96f,.80f);
    Emit( 8,.252f,21.f,-24.f,14.f,159.f,-193.f,112.f,1.55f,.96f,.30f);
    Emit(16,.306f,35.f, 14.f,18.f,224.f,  74.f, 81.f,1.42f,.90f,.93f);
    Emit(32,.405f,17.f, -8.f,42.f,162.f,  25.f,166.f,1.10f,.72f,.72f);
}
