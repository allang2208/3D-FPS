#include "MeleeGuardComponent.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "RuneSwordComponent.h"
#include "RuneSwordGuardTuning.h"
#include "FPSImpactFXSubsystem.h"
#include "Kukri/KukriWeaponComponent.h"
#include "Shield/OffhandShieldComponent.h"
#include "Shield/OffhandShieldAssets.h"
#include "Shield/ShieldAudioSubsystem.h"
#include "Shield/ShieldImpactFXSubsystem.h"
#include "../Production/ProductionToolComponent.h"
#include "../Production/WarhammerGuardMotion.h"
#include "../FPSGAMECharacter.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace
{
    bool IsDedicatedAudioSuppressed(const UWorld* World)
    {
        if(!World||World->GetNetMode()==NM_DedicatedServer||IsRunningDedicatedServer())return true;
        if(const UGameInstance* GI=World->GetGameInstance();GI&&GI->IsDedicatedServerInstance())return true;
        return false;
    }
}

void UMeleeGuardComponent::EnsureAudioLoaded()
{
    if(bAudioLoaded||IsDedicatedAudioSuppressed(GetWorld()))return;
    bAudioLoaded=true;
    BlockSound=LoadObject<USoundBase>(nullptr,TEXT("/Game/Audio/MeleeBlock20260927/S_MeleeBlock_01.S_MeleeBlock_01"));
    BlockSoundAlternate=LoadObject<USoundBase>(nullptr,TEXT("/Game/Audio/MeleeBlock20260927/S_MeleeBlock_02.S_MeleeBlock_02"));
    ShieldBlockSound=LoadObject<USoundBase>(nullptr,TEXT("/Game/Weapons/AzureRunesword20260913/S_RuneSword_Parry.S_RuneSword_Parry"));
    ParrySound=LoadObject<USoundBase>(nullptr,TEXT("/Game/Audio/MeleeBlock20260927/S_SwordParry.S_SwordParry"));
    if(!ParrySound)ParrySound=ShieldBlockSound;
    if(UWorld* World=GetWorld())
        if(auto* ShieldAudio=World->GetSubsystem<UShieldAudioSubsystem>())
            ShieldAudio->PreloadBank();
    // ShieldParrySound is now served asynchronously via UShieldAudioSubsystem (3-variant bank); avoid redundant sync LoadObject.
    ShieldParrySound=Cast<USoundBase>(FSoftObjectPath(TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Audio/S_Shield_ParryTrigger_01.S_Shield_ParryTrigger_01")).ResolveObject());
    if(!ShieldParrySound)ShieldParrySound=ParrySound;
}

float UMeleeGuardComponent::ConsumeHitstop(float Delta)
{
    if(GuardHitstopRemaining<=0.f)return Delta;
    const float Pause=FMath::Min(Delta,GuardHitstopRemaining);
    GuardHitstopRemaining-=Pause;
    return FMath::Max(0.f,Delta-Pause);
}

USoundBase* UMeleeGuardComponent::SelectGuardImpactSound(bool bParried,bool bShieldGuard) const
{
    if(bParried)
    {
        if(bShieldGuard)
        {
            if(UWorld* World=GetWorld())
                if(auto* ShieldAudio=World->GetSubsystem<UShieldAudioSubsystem>())
                    if(USoundBase* Variant=ShieldAudio->ResolveCueSound(EShieldAudioCue::ParryTrigger,Character.Get()))
                        return Variant;
            return ShieldParrySound?ShieldParrySound.Get():ParrySound.Get();
        }
        return ParrySound.Get();
    }
    if(bShieldGuard)
        return ShieldBlockSound?ShieldBlockSound.Get():ParrySound.Get();
    return FMath::RandBool()?BlockSound.Get():BlockSoundAlternate.Get();
}

void UMeleeGuardComponent::PlayLocalGuardSound(bool bParried) const
{
    if(IsDedicatedAudioSuppressed(GetWorld()))return;
    const bool bShield=IsShieldGuard();
    if(bParried&&bShield)
    {
        if(UWorld* World=GetWorld())
            if(auto* ShieldAudio=World->GetSubsystem<UShieldAudioSubsystem>())
                if(ShieldAudio->PlayCue(Character.Get(),EShieldAudioCue::ParryTrigger,
                    Character.IsValid()?Character->GetActorLocation():FVector::ZeroVector,false,0.96f,1.0f))
                    return;
    }
    USoundBase* Sound=SelectGuardImpactSound(bParried,bShield);
    if(Sound)
    {
        const float Volume=bParried?.92f:.85f;
        const float Pitch=FMath::FRandRange(.985f,1.015f);
        UGameplayStatics::PlaySound2D(this,Sound,Volume,Pitch);
        UE_LOG(LogTemp,Display,TEXT("GUARD_AUDIO_PLAY host=%d parried=%d shield=%d sound=%s"),
            static_cast<int32>(ActiveHost),bParried?1:0,bShield?1:0,*Sound->GetName());
    }
}

void UMeleeGuardComponent::GuardFeedback(bool bParried)
{
    EnsureAudioLoaded();
    GuardFeedbackAt=GetWorld()?GetWorld()->GetTimeSeconds():0.;
    GuardFeedbackStrength=bParried?1.45f:1.f;
    // Brief tactile local parry hitstop pulse on the viewmodel clock.
    if(bParried)GuardHitstopRemaining=RuneSwordGuardTuning::ParryHitstopSeconds;
    PlayLocalGuardSound(bParried);

    if(ActiveHost==EMeleeGuardHost::Warhammer)
    {
        if(bGuarding&&GuardPoseTime>=WarhammerGuard::EnterSeconds&&!bGuardReacting)
        {bGuardReacting=true;GuardReactionRate=bParried?1.25f:1.f;ToolGuardClip=TEXT("GuardHit");ToolGuardAge=0.f;}
    }
    else if(ActiveHost==EMeleeGuardHost::TwoHandedSword&&Character.IsValid())
    {
        if(auto* Sword=Character->FindComponentByClass<URuneSwordComponent>())
            if(bGuarding&&GuardPoseTime>=RuneSwordGuardTuning::RaiseSeconds&&!bGuardReacting&&Sword->Animations.FindRef(TEXT("GuardHit")))
            {bGuardReacting=true;GuardReactionRate=bParried?1.25f:1.f;Sword->SetClip(TEXT("GuardHit"),false);}
    }
    else if(IsKukriGuard()&&Character.IsValid())
    {
        auto* Kukri=Character->FindComponentByClass<UKukriWeaponComponent>();
        const FName HitClip=KukriGuardHitClipName();
        if(bGuarding&&GuardPoseTime>=RuneSwordGuardTuning::RaiseSeconds&&!bGuardReacting&&Kukri&&Kukri->GuardAnimation(HitClip))
        {
            bGuardReacting=true;GuardReactionRate=bParried?1.25f:1.f;
            KukriGuardClip=HitClip;KukriGuardAge=0.f;
            Kukri->EnterGuardPresentation(HitClip,0.f,false);
        }
    }
    else if(IsShieldGuard()&&Character.IsValid())
    {
        auto* Shield=UOffhandShieldComponent::Find(Character.Get());
        const FName HitClip=Shield?Shield->GuardClipForHost(IsPistolShieldGuard(),true):OffhandShieldAssets::ClipGuardHit;
        if(bGuarding&&GuardPoseTime>=RuneSwordGuardTuning::RaiseSeconds&&!bGuardReacting&&Shield&&Shield->GuardAnimation(HitClip))
        {
            bGuardReacting=true;GuardReactionRate=bParried?1.25f:1.f;
            ShieldGuardClip=HitClip;ShieldGuardAge=0.f;
            Shield->EnterGuardPresentation(HitClip,0.f,false);
        }
    }
    SyncRuneSwordMirrors();
}

void UMeleeGuardComponent::BroadcastGuardClash(bool bParried,const AActor* Attacker)
{
    auto* Pawn=Character.Get();
    if(!Pawn||!Pawn->HasAuthority())return;
    const FTransform Aim=Pawn->GetMeleeAimTransform();
    const FVector Forward=Aim.GetUnitAxis(EAxis::X);
    FVector Normal=Forward;
    if(IsValid(Attacker)&&Attacker!=Pawn)
    {
        const FVector ToAttacker=(Attacker->GetActorLocation()-Pawn->GetActorLocation()).GetSafeNormal2D();
        if(!ToAttacker.IsNearlyZero())Normal=ToAttacker;
    }
    const FVector Point=Aim.GetLocation()+Forward*54.f-FVector(0.f,0.f,10.f);
    MulticastGuardImpactFX(Point,Normal,bParried,IsShieldGuard());
}

void UMeleeGuardComponent::MulticastGuardImpactFX_Implementation(FVector_NetQuantize Point,FVector_NetQuantizeNormal Normal,bool bParried,bool bShieldGuard)
{
    auto* World=GetWorld();
    if(IsDedicatedAudioSuppressed(World))return;
    EnsureAudioLoaded();

    // Find local viewer camera for GPU-instanced sparks (works for both local owner and nearby teammates).
    UCameraComponent* ViewerCamera=nullptr;
    if(const APlayerController* LocalPC=World->GetFirstPlayerController())
        if(const APawn* ViewPawn=LocalPC->GetPawn())
            ViewerCamera=ViewPawn->FindComponentByClass<UCameraComponent>();
    if(auto* FX=World->GetSubsystem<UFPSImpactFXSubsystem>();FX&&ViewerCamera)
        FX->SpawnGuardClash(FVector(Point),FVector(Normal),bParried,ViewerCamera);

    // Remote observers hear 3D spatialized clash audio; local owner already heard punchy 2D audio in GuardFeedback.
    if(!Character.IsValid()||!Character->IsLocallyControlled())
    {
        if(bParried&&bShieldGuard)
        {
            if(auto* ShieldAudio=World->GetSubsystem<UShieldAudioSubsystem>())
                if(ShieldAudio->PlayCue3D(Character.Get(),EShieldAudioCue::ParryTrigger,FVector(Point),0.90f,1.0f))
                    return;
        }
        USoundBase* Sound=SelectGuardImpactSound(bParried,bShieldGuard);
        if(Sound)
        {
            const float Volume=bParried?.85f:.78f;
            const float Pitch=FMath::FRandRange(.985f,1.015f);
            ColdSteelSpatialAudio::PlayAtLocation(this, Sound, FVector(Point), EColdSteelAudioTier::BowAndMelee, Volume, Pitch);
        }
    }
}

void UMeleeGuardComponent::BroadcastShieldCombatEvent(AActor* InstigatorPawn,uint8 EventKind,const FVector& Origin,
    const FVector& Direction,float Param,bool bOwnerAlreadyPredicted)
{
    if(!InstigatorPawn||!InstigatorPawn->HasAuthority())return;
    const UWorld* World=InstigatorPawn->GetWorld();
    if(!World)return;
    // Zero RPC overhead in singleplayer when the owner already rendered local audio/FX.
    if(World->GetNetMode()==NM_Standalone&&bOwnerAlreadyPredicted)return;
    if(auto* Guard=Find(InstigatorPawn))
    {
        const FVector SafeDir=Direction.GetSafeNormal(SMALL_NUMBER,InstigatorPawn->GetActorForwardVector().GetSafeNormal2D());
        Guard->MulticastShieldCombatEvent(EventKind,Origin,SafeDir,Param,bOwnerAlreadyPredicted);
    }
}

void UMeleeGuardComponent::MulticastShieldCombatEvent_Implementation(uint8 EventKind,FVector_NetQuantize Origin,
    FVector_NetQuantizeNormal Direction,float Param,bool bOwnerAlreadyPredicted)
{
    UWorld* World=GetWorld();
    if(IsDedicatedAudioSuppressed(World))return;
    AFPSGAMECharacter* Pawn=Character.Get();
    if(!Pawn)Pawn=Cast<AFPSGAMECharacter>(GetOwner());
    const bool bLocalOwner=Pawn&&Pawn->IsLocallyControlled();
    if(bLocalOwner&&bOwnerAlreadyPredicted)return;

    const FVector Pos=FVector(Origin);
    const FVector Dir=FVector(Direction).GetSafeNormal(SMALL_NUMBER,Pawn?Pawn->GetActorForwardVector().GetSafeNormal2D():FVector::ForwardVector);
    const float HalfH=(Pawn&&Pawn->GetCapsuleComponent())?Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight():88.f;

    UCameraComponent* ViewerCamera=bLocalOwner&&Pawn?Pawn->FirstPersonCamera:nullptr;
    if(!ViewerCamera)
    {
        if(const APlayerController* LocalPC=World->GetFirstPlayerController())
            if(const APawn* ViewPawn=LocalPC->GetPawn())
                ViewerCamera=ViewPawn->FindComponentByClass<UCameraComponent>();
    }

    auto* ShieldFX=World->GetSubsystem<UShieldImpactFXSubsystem>();
    auto* ShieldAudio=World->GetSubsystem<UShieldAudioSubsystem>();

    auto MakeSynthHit=[&]() -> FHitResult
    {
        FHitResult H;
        H.bBlockingHit=true;
        H.Location=Pos;
        H.ImpactPoint=Pos;
        H.ImpactNormal=-Dir;
        return H;
    };

    switch(EventKind)
    {
    case 0: // BashHit (QuickCombat ShieldBash / ShieldSlam flesh hit)
        if(ShieldFX)ShieldFX->EmitShieldBashImpact(MakeSynthHit(),Dir,false,FMath::Clamp(Param,0.75f,1.35f),ViewerCamera);
        if(ShieldAudio)ShieldAudio->PlayCue(Pawn,EShieldAudioCue::BashHit,Pos,false,bLocalOwner?1.0f:0.94f,1.0f);
        break;
    case 1: // ChargeImpact (ShieldCharge enemy plow)
        if(ShieldFX)ShieldFX->EmitShieldBashImpact(MakeSynthHit(),Dir,false,FMath::Clamp(Param,0.85f,1.40f),ViewerCamera);
        if(ShieldAudio)ShieldAudio->PlayCue(Pawn,EShieldAudioCue::ChargeImpact,Pos,false,bLocalOwner?1.0f:0.96f,1.0f);
        break;
    case 2: // WallBossStop (non-Earthshatter wall/Boss arrest or slam wall hit)
        if(ShieldFX)ShieldFX->EmitShieldBashImpact(MakeSynthHit(),Dir,true,FMath::Clamp(Param,0.80f,1.40f),ViewerCamera);
        if(ShieldAudio)ShieldAudio->PlayCue(Pawn,EShieldAudioCue::WallBossStop,Pos,false,bLocalOwner?1.0f:0.96f,1.0f);
        break;
    case 3: // EarthshatterNormal (3.6m open-air charge shockwave)
    case 4: // EarthshatterUpgraded (4.2m wall/Boss arrest shockwave)
    {
        const bool bUpgraded=(EventKind==4);
        const float R=FMath::Clamp(Param,220.f,520.f);
        if(ShieldFX)ShieldFX->EmitShieldChargeEarthshatter(Pos,Pos.Z-HalfH,R,bUpgraded,ViewerCamera);
        if(ShieldAudio)ShieldAudio->PlayCue(Pawn,EShieldAudioCue::Shockwave,Pos,false,bUpgraded?1.12f:1.0f,bUpgraded?0.97f:1.0f);
        break;
    }
    case 5: // GaleBlast (ShieldSlam forward compressed air shockwave)
    {
        const float FloorZ=(Pawn?Pawn->GetActorLocation().Z:Pos.Z)-HalfH;
        if(ShieldFX)ShieldFX->EmitShieldChargeBurst(Pos,Dir,FloorZ,ViewerCamera,bLocalOwner);
        if(ShieldAudio)ShieldAudio->PlayCue(Pawn,EShieldAudioCue::Shockwave,Pos,false,bLocalOwner?1.0f:0.94f,1.0f);
        break;
    }
    case 6: // BastionAftershock (ShieldSlam Core B 0.28s 360-deg shockwave)
    {
        const float R=FMath::Clamp(Param,220.f,520.f);
        if(ShieldFX)ShieldFX->EmitShieldChargeEarthshatter(Pos,Pos.Z-HalfH,R,false,ViewerCamera);
        if(ShieldAudio)ShieldAudio->PlayCue(Pawn,EShieldAudioCue::Shockwave,Pos,false,bLocalOwner?1.02f:0.96f,0.98f);
        break;
    }
    case 7: // ParryRetaliationWave (ShieldSlam Core B parry wave)
    {
        const float R=FMath::Clamp(Param,200.f,460.f);
        if(ShieldFX)ShieldFX->EmitShieldSlamSweep(Pos,Dir,R,70.f,ViewerCamera,bLocalOwner);
        if(ShieldAudio)ShieldAudio->PlayCue(Pawn,EShieldAudioCue::Shockwave,Pos,false,bLocalOwner?0.92f:0.88f,1.02f);
        break;
    }
    case 8: // ChargeCounterShock (ShieldCharge mid-charge block counter pulse)
    {
        const float R=FMath::Clamp(Param,140.f,480.f);
        if(ShieldFX)ShieldFX->EmitShieldChargeCounterShock(Pos,R,ViewerCamera);
        if(ShieldAudio)ShieldAudio->PlayCue(Pawn,EShieldAudioCue::Shockwave,Pos,false,bLocalOwner?0.90f:0.86f,1.02f);
        break;
    }
    case 9: // ChargeBlockParry (mid-charge blocked hit recoil + ParryTrigger)
        if(bLocalOwner&&Pawn)
        {
            if(auto* Shield=UOffhandShieldComponent::Find(Pawn))
                Shield->NotifyShieldChargeBlockedHit(Param>=0.5f);
        }
        else if(ShieldAudio)
        {
            ShieldAudio->PlayCue3D(Pawn,EShieldAudioCue::ParryTrigger,Pos,Param>=0.5f?0.94f:0.80f,Param>=0.5f?1.02f:0.96f);
        }
        break;
    case 10: // AvengerShield Core A Judgment Vortex (3.8 m)
    case 11: // AvengerShield Core A Bank-Empowered Judgment Vortex (4.5 m)
    {
        const bool bBankEmpowered=(EventKind==11);
        const float R=FMath::Clamp(Param,260.f,560.f);
        if(ShieldFX)ShieldFX->EmitJudgmentVortex(Pos,R,bBankEmpowered,ViewerCamera);
        if(ShieldAudio)
        {
            ShieldAudio->PlayCue3D(Pawn,EShieldAudioCue::Shockwave,Pos,bBankEmpowered?1.38f:1.22f,bBankEmpowered?0.88f:0.94f);
            ShieldAudio->PlayCue3D(Pawn,EShieldAudioCue::WallBossStop,Pos,bBankEmpowered?1.15f:1.00f,bBankEmpowered?0.78f:0.84f);
            if(bBankEmpowered)
                ShieldAudio->PlayCue3D(Pawn,EShieldAudioCue::ParryTrigger,Pos,0.85f,0.92f);
        }
        break;
    }
    default:
        break;
    }
}

bool UMeleeGuardComponent::GetGuardCameraMotion(FVector& Location,FRotator& Rotation) const
{
    if(!IsGuardPoseActive())return false;
    // Sword V24 and Kukri/Hatchet clips match a still reference camera; hammer keeps its subtle static hold offset.
    const float Held=(bGuardBreakPose||ActiveHost!=EMeleeGuardHost::Warhammer)
        ?0.f:FMath::SmoothStep(0.f,GuardRaiseSeconds(),GuardPoseTime);
    Location=FVector(-2.2f*Held,0.f,-1.f*Held);
    Rotation=FRotator(-1.5f*Held,0.f,-1.8f*Held);
    const float Age=GetWorld()?float(GetWorld()->GetTimeSeconds()-GuardFeedbackAt):10.f;
    if(Age>=0.f&&Age<.32f)
    {
        const float Pulse=FMath::Sin(Age/.32f*PI)*FMath::Exp(-Age*7.f)*GuardFeedbackStrength;
        Location.X-=3.2f*Pulse;
        Rotation.Pitch-=2.8f*Pulse;
        Rotation.Roll+=3.4f*Pulse;
    }
    return true;
}
