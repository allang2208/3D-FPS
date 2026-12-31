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
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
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

void AChestSerpentElite::SetShowEventBeaconWhileDisguised(bool bEnable)
{
    bShowEventBeaconWhileDisguised = bEnable;
    if (HasActorBegunPlay() || (GetCapsuleComponent() && GetCapsuleComponent()->IsRegistered()))
    {
        if (DisguiseChest && !DisguiseChest->GetStaticMesh())
        {
            EnsureAssetsLoaded();
        }
        SyncDisguise();
    }
    if (HasAuthority())
    {
        ForceNetUpdate();
    }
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
    // Anti-tell golden event beacon while closed: 100% bit-for-bit parity with ADungeonRandomEventNode's
    // golden event pillar (SM_DungeonEvent_GoldPillar) & overhead warm golden light (Z=+92 cm, k=7.0, R=430 cm).
    // Immediately extinguished on wake/reveal/death; zero allocation on Dedicated Server; never registered before FinishSpawning!
    const UGameInstance* DisguiseGI = GetGameInstance();
    if (GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer() && !(DisguiseGI && DisguiseGI->IsDedicatedServerInstance()))
    {
        const bool bCanAttachVisuals = (GetWorld() != nullptr) && GetCapsuleComponent() && GetCapsuleComponent()->IsRegistered();
        const bool bWantBeacon = Closed && bShowEventBeaconWhileDisguised && bCanAttachVisuals;
        if (bWantBeacon)
        {
            const float FloorRelZ = -GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight() - 1.8f;
            if (!DisguiseBeaconMesh)
            {
                if (UStaticMesh* BeaconSM = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Dungeons/UniversalEvents/VFX/SM_DungeonEvent_GoldPillar.SM_DungeonEvent_GoldPillar")))
                {
                    DisguiseBeaconMesh = NewObject<UStaticMeshComponent>(this, TEXT("DisguiseEventBeaconMesh"), RF_Transient);
                    AddInstanceComponent(DisguiseBeaconMesh);
                    DisguiseBeaconMesh->SetupAttachment(GetCapsuleComponent());
                    DisguiseBeaconMesh->SetRelativeLocationAndRotation(FVector(0.f, 0.f, FloorRelZ), FRotator::ZeroRotator);
                    DisguiseBeaconMesh->SetRelativeScale3D(FVector::OneVector);
                    DisguiseBeaconMesh->SetStaticMesh(BeaconSM);
                    DisguiseBeaconMesh->SetCollisionProfileName(TEXT("NoCollision"));
                    DisguiseBeaconMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                    DisguiseBeaconMesh->SetCanEverAffectNavigation(false);
                    DisguiseBeaconMesh->SetCastShadow(false);
                    DisguiseBeaconMesh->bAffectDistanceFieldLighting = false;
                    DisguiseBeaconMesh->SetVisibleInRayTracing(false);
                    DisguiseBeaconMesh->bReceivesDecals = false;
                    DisguiseBeaconMesh->SetCullDistance(5200.f);
                    DisguiseBeaconMesh->ComponentTags.AddUnique(TEXT("Warehouse.SkipOutline"));
                    DisguiseBeaconMesh->RegisterComponent();
                }
            }
            if (DisguiseBeaconMesh)
            {
                if (!DisguiseBeaconMesh->GetStaticMesh())
                {
                    if (UStaticMesh* BeaconSM = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Dungeons/UniversalEvents/VFX/SM_DungeonEvent_GoldPillar.SM_DungeonEvent_GoldPillar")))
                    {
                        DisguiseBeaconMesh->SetStaticMesh(BeaconSM);
                    }
                }
                DisguiseBeaconMesh->SetRelativeLocationAndRotation(FVector(0.f, 0.f, FloorRelZ), FRotator::ZeroRotator);
                DisguiseBeaconMesh->SetRelativeScale3D(FVector::OneVector);
                DisguiseBeaconMesh->SetVisibility(true, true);
                DisguiseBeaconMesh->SetHiddenInGame(false, true);
                DisguiseBeaconMesh->MarkRenderStateDirty();
            }
            if (!DisguiseBeaconLight)
            {
                DisguiseBeaconLight = NewObject<UPointLightComponent>(this, TEXT("DisguiseEventBeaconLight"), RF_Transient);
                AddInstanceComponent(DisguiseBeaconLight);
                DisguiseBeaconLight->SetupAttachment(GetCapsuleComponent());
                DisguiseBeaconLight->SetRelativeLocation(FVector(0.f, 0.f, FloorRelZ + 92.f));
                DisguiseBeaconLight->SetUseInverseSquaredFalloff(false);
                DisguiseBeaconLight->SetIntensityUnits(ELightUnits::Candelas);
                DisguiseBeaconLight->SetLightFalloffExponent(7.0f);
                DisguiseBeaconLight->SetAttenuationRadius(430.f);
                DisguiseBeaconLight->SetIntensity(5.2f);
                DisguiseBeaconLight->SetLightColor(FLinearColor(0.95f, 0.68f, 0.24f, 1.f));
                DisguiseBeaconLight->SetCastShadows(false);
                DisguiseBeaconLight->SetCastVolumetricShadow(false);
                DisguiseBeaconLight->SetVolumetricScatteringIntensity(0.f);
                DisguiseBeaconLight->SetSourceRadius(45.f);
                DisguiseBeaconLight->SetSoftSourceRadius(90.f);
                DisguiseBeaconLight->SpecularScale = 0.14f;
                DisguiseBeaconLight->MaxDrawDistance = 2800.f;
                DisguiseBeaconLight->MaxDistanceFadeRange = 650.f;
                DisguiseBeaconLight->RegisterComponent();
            }
            if (DisguiseBeaconLight)
            {
                DisguiseBeaconLight->SetRelativeLocation(FVector(0.f, 0.f, FloorRelZ + 92.f));
                DisguiseBeaconLight->SetIntensity(5.2f);
                DisguiseBeaconLight->SetVisibility(true, true);
                DisguiseBeaconLight->SetHiddenInGame(false, true);
                DisguiseBeaconLight->MarkRenderStateDirty();
            }
        }
        else
        {
            if (DisguiseBeaconMesh)
            {
                DisguiseBeaconMesh->SetVisibility(false, true);
                DisguiseBeaconMesh->SetHiddenInGame(true, true);
                DisguiseBeaconMesh->SetStaticMesh(nullptr);
                DisguiseBeaconMesh->MarkRenderStateDirty();
            }
            if (DisguiseBeaconLight)
            {
                DisguiseBeaconLight->SetIntensity(0.f);
                DisguiseBeaconLight->SetVisibility(false, true);
                DisguiseBeaconLight->SetHiddenInGame(true, true);
                DisguiseBeaconLight->MarkRenderStateDirty();
            }
        }
    }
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
