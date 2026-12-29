#include "FPSWeaponFXComponent.h"
#include "RevolverCaseSubsystem.h"
#include "TimerManager.h"
#include "Camera/PlayerCameraManager.h"
#include "Super90WeaponAssets.h"
#include "TubeShotgunAssets.h"
#include "Saiga12KWeaponAssets.h"
#include "M24WeaponAssets.h"
#include "ShotgunBirdcageAssets.h"
#include "FPSImpactFXSubsystem.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "AKMSovietCalibration.h"
#include "A762WeaponAssets.h"
#include "A762Amethyst.h"
#include "M4EnergyAccelerator.h"
#include "HK416HeavyHydraulic.h"
#include "LMG201WeaponAssets.h"
#include "PKMLowpolyWeaponAssets.h"
#include "ASH12WeaponAssets.h"
#include "CasingPortCalibration.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"

#include "Camera/CameraComponent.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "DynamicMesh/DynamicMeshAttributeSet.h"
#include "Engine/StaticMesh.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "GameFramework/Actor.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"
#include "HAL/IConsoleManager.h"

#include "WeaponFXPrivate.h"
using namespace WeaponFXRuntime;
bool UFPSWeaponFXComponent::SpawnEpicFX(FVector Position,FVector Forward,float Scale)
{
    UNiagaraSystem* System=EpicMuzzleSystem.Get();
    if(!System)return false;
    UNiagaraComponent* FX=nullptr;
    int32 MuzzleSlotCount=0;
    for(const auto& Candidate:EpicFXPool)
    {
        if(Candidate && Candidate->GetAsset()==System)
        {
            ++MuzzleSlotCount;
            if(!FX && !Candidate->IsActive())FX=Candidate;
        }
    }
    const int32 MaxMuzzlePoolSlots=bMountedTracers?3:6;
    if(!FX && MuzzleSlotCount<MaxMuzzlePoolSlots && EpicFXPool.Num()<24){
        FX=NewObject<UNiagaraComponent>(GetOwner());FX->SetAutoActivate(false);FX->SetAutoDestroy(false);
        // Keep Niagara batched, but consume this frame's PostUpdateWork muzzle placement.
        FX->SetTickBehavior(ENiagaraTickBehavior::ForceTickLast);
        FX->SetAsset(System);FX->SetCastShadow(false);
        FX->bReceivesDecals=false;FX->bVisibleInRayTracing=false;FX->bAffectDynamicIndirectLighting=false;FX->bAffectDistanceFieldLighting=false;
        FX->RegisterComponent();EpicFXPool.Add(FX);
    }
    if(!FX && MuzzleSlotCount>0)
    {
        // All prewarmed muzzle flash slots are busy (1200+ RPM / Haste / Turbo):
        // round-robin recycle the oldest muzzle slot instead of creating new Niagara components mid-burst.
        const int32 Target = EpicMuzzleCursor++ % MuzzleSlotCount;
        int32 Seen = 0;
        for(const auto& Candidate:EpicFXPool)
        {
            if(Candidate && Candidate->GetAsset()==System)
            {
                if(Seen == Target){ FX = Candidate; break; }
                ++Seen;
            }
        }
        if(FX)FX->DeactivateImmediate();
    }
    if(!FX)return true;
    const bool bScope = ShouldHideCasings(); // The same LPVO 1-6x presentation contract.
    if(bScope)
    {
        const auto* Character=Cast<AFPSGAMECharacter>(GetOwner());
        const float Magnification=Character?FMath::Max(1.f,Character->GetOpticMagnification()):1.f;
        const float Compensation=FMath::Clamp(FMath::Pow(Magnification,
            FMath::Clamp(ScopeWorldScaleExponent.GetValueOnGameThread(),0.f,1.f)),1.f,
            FMath::Max(1.f,ScopeWorldScaleMax.GetValueOnGameThread()));
        Scale*=Compensation;
        Position+=Forward*FMath::Max(0.f,ScopeWorldForwardCM.GetValueOnGameThread())*(Compensation-1.f);
    }
    FX->SetWorldLocationAndRotation(Position,Forward.Rotation());
    FX->SetVariableFloat(TEXT("User.Global Scale"),Scale);
    FX->SetVariableFloat(TEXT("User.Length Randomness"), FMath::FRandRange(.50f, .85f));
    // Randomize the actual side-lobe geometry, not the muzzle origin or firing direction.
    FX->SetVariableFloat(TEXT("User.Side Flash Angle"), FMath::FRandRange(0.f, 360.f));
    FX->SetVariableFloat(TEXT("User.Side Flash Probability"), bScope
        ? FMath::FRandRange(.45f, .75f) : FMath::FRandRange(.70f, 1.f));
    if (!bSourceFlashColorCached)
    {
        CachedSourceFlashColor = System->GetExposedParameters().GetParameterValue<FLinearColor>(
            FNiagaraVariable(FNiagaraTypeDefinition::GetColorDef(), TEXT("User.Flash Base Color")));
        bSourceFlashColorCached = true;
    }
    const FLinearColor& SourceFlash = CachedSourceFlashColor;
    const auto* FlashOwner = Cast<AFPSGAMECharacter>(GetOwner());
    const bool bAiming = FlashOwner && FlashOwner->IsAiming();
    const float FlashGain = (bScope ? .35f : bAiming ? .42f : .55f) * FMath::FRandRange(.92f, 1.08f)
        * MuzzleFlashVisualScale();
    FX->SetVariableLinearColor(TEXT("User.Flash Base Color"),FLinearColor(
        SourceFlash.R*FlashGain,SourceFlash.G*FlashGain,SourceFlash.B*FlashGain,SourceFlash.A));
    if(EpicMuzzleBursts==0)UE_LOG(LogTemp,Display,TEXT("EPIC_GUN_FX source_flash=%s"),*SourceFlash.ToString());
    FX->SetVariableBool(TEXT("User.Use Bullet Shell"),false);
    FX->SetVariableBool(TEXT("User.Use Smoke"),false);
    FX->SetVariableBool(TEXT("User.Use Sparks"),false);
    FX->SetVariableBool(TEXT("User.Use Flash Side"),LastSuppression>.5f&&MuzzleFlashVisualScale()>=1.f);
    FX->Activate(true);
    ++EpicMuzzleBursts;
    return true;
}

void UFPSWeaponFXComponent::SpawnSmokeImpulse(bool bADS)
{
    if (!SmokeImpulseSystem || !GetWorld()) return;
    // Throttle shot smoke impulses to ~8.7 Hz during sustained bursts (continuous SmokeStream runs underneath),
    // and cap to the 6 prewarmed slots so rapid fire NEVER calls NewObject<UNiagaraComponent> / RegisterComponent!
    const double Now = GetWorld()->GetTimeSeconds();
    if (Now - LastSmokeImpulseTime < 0.115) return;
    LastSmokeImpulseTime = Now;
    // Reuse the existing capped cosmetic pool, with the same stop/end-play cleanup.
    UNiagaraComponent* FX = nullptr;
    int32 SmokeSlotCount = 0;
    for (const auto& Candidate : EpicFXPool)
    {
        if (Candidate && Candidate->GetAsset() == SmokeImpulseSystem)
        {
            ++SmokeSlotCount;
            if (!FX && !Candidate->IsActive()) FX = Candidate;
        }
    }
    const int32 MaxSmokePoolSlots = bMountedTracers?2:6;
    if (!FX && SmokeSlotCount < MaxSmokePoolSlots && EpicFXPool.Num() < 24)
    {
        FX = NewObject<UNiagaraComponent>(GetOwner());
        FX->SetAutoActivate(false);
        FX->SetAutoDestroy(false);
        FX->SetTickBehavior(ENiagaraTickBehavior::ForceTickLast);
        FX->SetAsset(SmokeImpulseSystem);
        FX->SetCastShadow(false);
        FX->bReceivesDecals = false;
        FX->bVisibleInRayTracing = false;
        FX->bAffectDynamicIndirectLighting = false;
        FX->bAffectDistanceFieldLighting = false;
        FX->RegisterComponent();
        EpicFXPool.Add(FX);
    }
    if (!FX) return;

    const auto* Character = Cast<AFPSGAMECharacter>(GetOwner());
    const bool bPistol = bWorldGun?bWorldPistol:(bIndependentPistol || (Character && Character->IsPistolWeapon()));
    const bool bScope = ShouldHideCasings();
    const bool bSuppressed = LastSuppression < .5f;
    const float Size = .26f * (bPistol ? .8f : 1.f) * LastADSMultiplier
        * (bSuppressed ? .8f : 1.f) * FMath::FRandRange(.92f, 1.08f);
    const float Opacity = FMath::Clamp(SmokeOpacity, 0.f, 1.f)
        * FMath::Clamp(SmokeIntensity.GetValueOnGameThread(), 0.f, 2.f)
        * (bScope ? .34f : bADS ? .38f : .44f) * (bSuppressed ? .65f : 1.f);
    FX->SetWorldLocationAndRotation(MuzzleLocation(), MuzzleForward().Rotation());
    FX->SetVariableFloat(TEXT("User.SpawnRate"), 0.f);
    FX->SetVariableFloat(TEXT("User.SmokeScale"), Size);
    FX->SetVariableFloat(TEXT("User.SmokeForwardSpeed"), bSuppressed ? 180.f : bPistol ? 210.f : 280.f);
    FX->SetVariableFloat(TEXT("User.SmokeSpreadScale"), 1.f);
    FX->SetVariableFloat(TEXT("User.SmokeTailBlend"), 0.f);
    FX->SetVariableFloat(TEXT("User.SightProtection"), bScope ? .82f : bADS ? .68f : .28f);
    FX->SetVariableVec3(TEXT("User.SmokeDrift"), FVector(3.f, -2.f, 4.f));
    FX->SetVariableLinearColor(TEXT("User.Smoke Color"), FLinearColor(.78f, .80f, .82f, Opacity));
    FX->Activate(true); // Three short-lived sprites once per shot, independent of stream heat.
}

void UFPSWeaponFXComponent::UpdateSmokeStream(float DeltaTime)
{
    if (!EpicSmokeSystem) return;
    const double Now = GetWorld()->GetTimeSeconds();
    const float Heat = FMath::Clamp(BarrelHeat + PendingHeat, 0.f, 1.f);
    // Ease the pressurized plume into a sparse, slow barrel wisp. New shots extend
    // both windows without restarting particles already drifting in world space.
    const float TailBlendT = FMath::Clamp(static_cast<float>((Now - SmokeFeedUntil + .10) / .10), 0.f, 1.f);
    const float TailBlend = TailBlendT * TailBlendT * (3.f - 2.f * TailBlendT);
    const float TailAge = FMath::Clamp(static_cast<float>((Now - SmokeFeedUntil)
        / FMath::Max(.01, SmokeTailUntil - SmokeFeedUntil)), 0.f, 1.f);
    const float TailFade = 1.f - TailAge * TailAge * (3.f - 2.f * TailAge);
    const float TailRate = FMath::Lerp(4.f, 11.f, SmokeHeatAtLastShot) * TailFade;
    const float TargetRate = Now < SmokeTailUntil
        ? FMath::Lerp(FMath::Lerp(26.f, 36.f, Heat), TailRate, TailBlend) : 0.f;
    if (!SmokeStream && TargetRate <= 0.f) return;
    // A prewarmed stream stays registered but dormant until the first shot feeds it.
    if (SmokeStream && !SmokeStream->IsActive() && TargetRate <= 0.f && SmokeEmissionRate <= 0.f) return;
    if (!SmokeStream)
    {
        SmokeStream = NewObject<UNiagaraComponent>(GetOwner());
        SmokeStream->SetAutoActivate(false);
        SmokeStream->SetAutoDestroy(false);
        SmokeStream->SetTickBehavior(ENiagaraTickBehavior::ForceTickLast);
        SmokeStream->SetAsset(EpicSmokeSystem);
        SmokeStream->SetCastShadow(false);
        SmokeStream->bReceivesDecals = false;
        SmokeStream->bVisibleInRayTracing = false;
        SmokeStream->bAffectDynamicIndirectLighting = false;
        SmokeStream->bAffectDistanceFieldLighting = false;
        SmokeStream->RegisterComponent();
    }
    if (!SmokeStream->IsActive() && TargetRate > 0.f) SmokeEmissionRate = TargetRate;
    else if (DeltaTime > 0.f) SmokeEmissionRate = FMath::Lerp(SmokeEmissionRate, TargetRate, 1.f - FMath::Exp(-DeltaTime * 14.f));
    if (SmokeEmissionRate < .05f) SmokeEmissionRate = 0.f;
    // Only the emission origin follows the muzzle. All born particles remain in world space.
    SmokeStream->SetWorldLocationAndRotation(MuzzleLocation(), MuzzleForward().Rotation());
    SmokeStream->SetVariableFloat(TEXT("User.SpawnRate"), SmokeEmissionRate);
    // Size, speed and color are sampled at birth; the tail cannot shrink or
    // recolor the larger shot smoke that is still dissipating above the barrel.
    SmokeStream->SetVariableFloat(TEXT("User.SmokeScale"), FMath::Lerp(.34f, .14f, TailBlend) * LastADSMultiplier);
    SmokeStream->SetVariableFloat(TEXT("User.SmokeForwardSpeed"), FMath::Lerp(65.f, 6.f, TailBlend));
    SmokeStream->SetVariableFloat(TEXT("User.SmokeSpreadScale"), FMath::Clamp(SmokeSpreadScale, 1.f, 2.5f));
    SmokeStream->SetVariableFloat(TEXT("User.SmokeTailBlend"), TailBlend);
    // World-space breeze avoids forcing every plume towards camera-right.
    SmokeStream->SetVariableVec3(TEXT("User.SmokeDrift"), FVector(3.f, -2.f, 4.f));
    const auto* Character = Cast<AFPSGAMECharacter>(GetOwner());
    const bool bAiming = Character && Character->IsAiming();
    const bool bScope = ShouldHideCasings();
    const float ViewOpacity = bScope ? .25f : (bAiming ? .28f : .32f);
    const float LayerOpacity = FMath::Clamp(SmokeOpacity, 0.f, 1.f)
        * FMath::Clamp(SmokeIntensity.GetValueOnGameThread(), 0.f, 2.f)
        * ViewOpacity * FMath::Lerp(1.f, .85f, Heat)
        * FMath::Lerp(1.f, .55f, TailBlend);
    SmokeStream->SetVariableFloat(TEXT("User.SightProtection"), bScope ? .82f : bAiming ? .68f : .28f);
    SmokeStream->SetVariableLinearColor(TEXT("User.Smoke Color"), FLinearColor(.78f, .80f, .82f, LayerOpacity));
    if (TargetRate > 0.f && !SmokeStream->IsActive())
    {
        SmokeStream->Activate(true);
        ++EpicSmokeBursts; // Counts complete continuous plumes, not individual shots.
    }
    if (SmokeEmissionRate > 0.f) LastSmokeFeedTime = Now;
    else if (Now - LastSmokeFeedTime > WeaponFX::StreamMaxLifetime + .15f)
        SmokeStream->Deactivate(); // Only after the final world-space smoke has dissipated.
}

void UFPSWeaponFXComponent::OnShot(bool bADS)
{if(bReady)OnShotAtMuzzle(bADS,MuzzleTransform());}

void UFPSWeaponFXComponent::OnReplicatedShot(bool bADS,float PumpRate,float ShotAge,const FVector* RedRidgeEnd,EWeaponTracerStyle Style)
{if(bReady)OnShotAtMuzzle(bADS,MuzzleTransform(),PumpRate,ShotAge,RedRidgeEnd,Style);}

void UFPSWeaponFXComponent::SchedulePumpEjection(float Rate,float ShotAge)
{
    const bool M24=bWorldGun?WorldGunDefinition==FName(M24WeaponAssets::Definition):
        WeaponMesh&&WeaponMesh->GetSkeletalMeshAsset()&&WeaponMesh->GetSkeletalMeshAsset()->GetPathName()==M24WeaponAssets::MeshPath;
    const float Delay=(M24?M24WeaponAssets::BoltEject:M870WeaponAssets::PumpEject)/FMath::Max(.01f,Rate)-FMath::Max(0.f,ShotAge);
    GetWorld()->GetTimerManager().ClearTimer(PumpEjectTimer);
    if(Delay<=0.f){EjectPumpCasing();return;}
    const TWeakObjectPtr<USkeletalMeshComponent> FiredMesh=WeaponMesh;
    GetWorld()->GetTimerManager().SetTimer(PumpEjectTimer,FTimerDelegate::CreateWeakLambda(this,[this,FiredMesh]()
    {if(FiredMesh.IsValid()&&WeaponMesh==FiredMesh.Get())EjectPumpCasing();}),Delay,false);
}

void UFPSWeaponFXComponent::OnShotAtMuzzle(bool bADS,const FTransform& ShotMuzzle,float AcceptedPumpRate,float ShotAge,const FVector* RedRidgeEnd,EWeaponTracerStyle Style,bool bAllowFlash,bool bAllowSmoke)
{
    if (!bReady || GetNetMode()==NM_DedicatedServer || IsRunningDedicatedServer()) return;
    TGuardValue<FTransform> FrameGuard(MuzzleSnapshot,ShotMuzzle);
    TGuardValue<bool> SnapshotGuard(bUseMuzzleSnapshot,true);
    if(bMountedTracers&&!bAllowFlash)
    {
        if(RedRidgeEnd&&WeaponTracerStyle::IsBeam(Style))SpawnRedRidgeBeam(ShotMuzzle.GetLocation(),*RedRidgeEnd,ShotAge,Style);
        return;
    }
    const auto* Character=Cast<AFPSGAMECharacter>(GetOwner());
    const bool bRSH12=WeaponMesh && WeaponMesh->GetSkeletalMeshAsset()
        && WeaponMesh->GetSkeletalMeshAsset()->GetName().Contains(TEXT("RSH12"));
    const float Suppression=(bWorldGun?bWorldGunSuppressed:bIndependentPistol?IndependentSuppressed:(Character&&Character->IsMuzzleSuppressed()))?.12f:1.f;
    LastSuppression=Suppression;
    LastADSMultiplier = bADS ? (bRSH12?.88f:.78f) : 1.0f;
    LastWeaponFlashMultiplier = (bWorldGun?bWorldPistol:(bIndependentPistol || (Character && Character->IsPistolWeapon()))) ? FMath::Clamp(PistolFlashScale, 0.f, 1.f) : 1.f;
    if(bRSH12)LastWeaponFlashMultiplier=.88f;
    const float AttachmentFlashScale=MuzzleFlashVisualScale();
    LastWeaponFlashMultiplier*=AttachmentFlashScale;
    const float Scale = FMath::Clamp(FlashScale, 0.0f, 2.0f) * LastADSMultiplier * LastWeaponFlashMultiplier;
    LastFXShotTime=GetWorld()->GetTimeSeconds();
    const bool bScope = ShouldHideCasings();
    const float ShotVariation=FMath::FRandRange(bScope ? .76f : .86f,1.18f);
    const bool bAmethystMuzzle = Style==EWeaponTracerStyle::Amethyst || A762Amethyst::InstalledOn(WeaponMesh);
    if(RedRidgeEnd)
    {
        if(!WeaponTracerStyle::IsBeam(Style))Style=WeaponTracerStyle::FromMesh(WorldGunDefinition,WeaponMesh);
        const bool bM4EnergyRailOverride = (Style==EWeaponTracerStyle::EMRail)
            && (M4EnergyAccelerator::InstalledOn(WeaponMesh) || HK416HeavyHydraulic::InstalledOn(WeaponMesh));
        if(WeaponTracerStyle::IsBeam(Style) && !bM4EnergyRailOverride)SpawnRedRidgeBeam(ShotMuzzle.GetLocation(),*RedRidgeEnd,ShotAge,Style);
    }
    if(bAmethystMuzzle)
    {
        SpawnAmethystMuzzleFlash(Scale*ShotVariation,Suppression,bADS);
        // Forward-ejected crystalline violet & champagne-gold micro-sparks (prewarmed isolated spark pool!)
        if(Suppression>=1.f && !bTracersOnly && CardMesh && FlashMaterial)
        {
            for(int32 I=0; I<2; ++I)
            {
                if(FFPSWeaponFXParticle* P=Acquire(WeaponFX::Spark,CardMesh,FlashMaterial))
                {
                    P->Position=MuzzleLocation()+MuzzleForward()*FMath::FRandRange(2.f,5.f);
                    P->Velocity=MuzzleForward()*FMath::FRandRange(310.f,520.f)+FMath::VRand()*95.f;
                    P->Acceleration=FVector(0.f,0.f,-260.f);
                    P->Lifetime=FMath::FRandRange(0.08f,0.14f);
                    P->Size=FVector(0.32f,1.85f,1.f)*LastADSMultiplier;
                    P->Material->SetVectorParameterValue(TEXT("Tint"),I==0?FLinearColor(1.f,.82f,.36f):FLinearColor(.74f,.18f,1.f));
                    P->Material->SetScalarParameterValue(TEXT("Emission"),3.8f);
                    P->Opacity=0.90f;
                    ApplyParticleTransform(*P);
                }
            }
        }
    }
    const bool bDrawFallbackFlash=!RedRidgeEnd && !bAmethystMuzzle && !SpawnEpicFX(MuzzleLocation(),MuzzleForward(),
        Scale*ShotVariation*(Suppression<1.f?.085f:(bScope?.25f:.27f)));
    if (bTracersOnly)
    {
        if (bAllowSmoke && SmokeImpulseSystem) SpawnSmokeImpulse(false);
        return;
    }
    for (int32 Layer = 0; bDrawFallbackFlash && Layer < 2; ++Layer)
    {
        if (FFPSWeaponFXParticle* P = Acquire(Layer == 0 ? WeaponFX::FlashCore : WeaponFX::FlashTongue, CardMesh, FlashMaterial))
        {
            P->Lifetime = Layer == 0 ? 0.045f : 0.065f;
            P->ForwardOffset = Layer == 0 ? 1.2f : 5.0f;
            // The bore is below the sight line: let a short outer lobe clear
            // the sight housing, while keeping its center translucent in ADS.
            P->Size = FVector(Layer == 0 ? 6.0f : 21.0f) * Scale;
            P->Rotation.Roll = FMath::FRandRange(-180.0f, 180.0f);
            P->Material->SetVectorParameterValue(TEXT("Tint"), Layer == 0 ? WeaponFX::HotCore : WeaponFX::Flame);
            P->Material->SetScalarParameterValue(TEXT("Emission"), Layer == 0 ? 5.0f : 3.0f);
            P->Opacity = (Layer == 0 ? 0.8f : 0.42f)*Suppression*AttachmentFlashScale;
            P->Position = MuzzleLocation() + MuzzleForward() * P->ForwardOffset;
            ApplyParticleTransform(*P);
        }
    }
    for (int32 I = 0; bDrawFallbackFlash && Suppression>=1.f && AttachmentFlashScale>=1.f && I<2; ++I)
    {
        if (FFPSWeaponFXParticle* P = Acquire(WeaponFX::Spark, CardMesh, FlashMaterial))
        {
            P->Position = MuzzleLocation();
            P->Velocity = MuzzleForward() * FMath::FRandRange(270.0f, 480.0f) + FMath::VRand() * 75.0f;
            P->Acceleration = FVector(0.0f, 0.0f, -340.0f);
            P->Lifetime = FMath::FRandRange(0.075f, 0.13f);
            P->Size = FVector(0.30f, 1.6f, 1.0f) * LastADSMultiplier;
            ApplyParticleTransform(*P);
        }
    }
    const auto* OwnerCharacter=Cast<AFPSGAMECharacter>(GetOwner());
    const bool Pump=bWorldGun?(WorldGunDefinition==FName(M870WeaponAssets::Definition)||WorldGunDefinition==FName(M24WeaponAssets::Definition)):OwnerCharacter&&(OwnerCharacter->IsM870Weapon()||OwnerCharacter->IsM24Weapon());
    if(Pump)
    {
        const float Rate=AcceptedPumpRate>0.f?AcceptedPumpRate:OwnerCharacter?(OwnerCharacter->IsM24Weapon()?OwnerCharacter->M24CyclePlayRate():OwnerCharacter->M870PumpPlayRate()):1.f;
        // M24 may be stowed before extraction. The world gun follows the
        // actual owner contact, including an extraction on the next draw.
        if(!bWorldGun||WorldGunDefinition!=M24WeaponAssets::Definition)SchedulePumpEjection(Rate,ShotAge);
    }
    else if(bWorldGun?!bWorldRevolver:(bIndependentPistol?!bIndependentRevolver:(!OwnerCharacter||!OwnerCharacter->bUseDanWesson715)))SpawnCasing();
    PendingHeat = FMath::Min(1.0f, PendingHeat + (bRSH12?.24f:.18f));
    SmokeHeatAtLastShot = FMath::Min(1.f, BarrelHeat + PendingHeat);
    SmokeFeedUntil = LastFXShotTime + FMath::Lerp(.14f, .20f, SmokeHeatAtLastShot);
    SmokeTailUntil = SmokeFeedUntil + FMath::Lerp(.30f, 1.60f, SmokeHeatAtLastShot);
    if(bRSH12)SmokeTailUntil=SmokeFeedUntil+FMath::Lerp(.32f,.72f,SmokeHeatAtLastShot);
    if (EpicSmokeSystem)
    {
        SpawnSmokeImpulse(bADS);
        UpdateSmokeStream(0.f);
    }
    else SpawnSmoke(true, 0.0f, MuzzleLocation(), MuzzleForward(), FMath::Min(1.0f, BarrelHeat + PendingHeat));
    if (!bAmethystMuzzle)
    {
        FlashDuration = 0.045f;
        FlashPeakLumens = 350.0f * Scale * LastSuppression;
        FlashTime = bDrawFallbackFlash ? FlashDuration : 0.f;
        FlashBirthFrame = GFrameCounter;
        if (FlashLight)
        {
            const FLinearColor StandardCol(1.0f, 0.56f, 0.20f);
            if (!CachedFlashLightColor.Equals(StandardCol, 1e-3f))
            {
                CachedFlashLightColor = StandardCol;
                FlashLight->SetLightColor(StandardCol);
            }
            FlashLight->SetWorldLocation(MuzzleLocation() + MuzzleForward() * 2.0f);
            FlashLight->SetIntensity(FlashPeakLumens);
            const bool bWantLight = bDrawFallbackFlash && Scale > 0.0f;
            if (FlashLight->IsVisible() != bWantLight)
                FlashLight->SetVisibility(bWantLight);
        }
    }
    SetComponentTickEnabled(true);
}

bool UFPSWeaponFXComponent::ShouldHideCasings() const
{
    if(bWorldGun)return false;
    if(bIndependentPistol)return false;
    // Scope compensation belongs to the first-person optic. In third person it
    // would shift the muzzle flash ahead of the visible barrel/suppressor.
    if(const auto* Body=GetOwner()->FindComponentByClass<UFPSPlayerBodyComponent>();Body&&Body->IsThirdPersonViewEnabled())return false;
    const auto* Character = Cast<AFPSGAMECharacter>(GetOwner());
    // LPVO at 1x is still scope mode. Cover both aim-in and the remaining scope fade-out.
    return Character && (Character->GetGunsmithOpticVariant() == TEXT("lpvo_1_6x") || Character->GetGunsmithOpticVariant() == TEXT("kv_scope_4x") || Character->HasPSO1Scope() || Character->HasThermalScope())
        && (Character->IsAiming() || Character->GetScopePresentationAlpha() > 0.0f);
}

bool UFPSWeaponFXComponent::PausePumpEjection()
{
    if(!GetWorld())return false;
    auto& Timers=GetWorld()->GetTimerManager();
    const bool Pending=Timers.IsTimerActive(PumpEjectTimer);
    Timers.ClearTimer(PumpEjectTimer);
    return Pending;
}

void UFPSWeaponFXComponent::EjectPumpCasing()
{
    if(!bWorldGun)
        if(const auto* Pawn=Cast<AFPSGAMECharacter>(GetOwner());Pawn&&Pawn->IsM24Weapon()&&Pawn->IsLocallyControlled())
            if(auto* Body=Pawn->FindComponentByClass<UFPSPlayerBodyComponent>())Body->ReportM24BoltEject();
    SpawnCasing();
}

void UFPSWeaponFXComponent::SpawnCasing()
{
    if (ShouldHideCasings() || !IsValid(WeaponMesh) || !GetWorld()) return;
    const auto* Character = Cast<AFPSGAMECharacter>(GetOwner());
    const bool bRifle = bWorldGun?!bWorldPistol:(!bIndependentPistol && Character && !Character->IsPistolWeapon());
    const bool bSuper90=bRifle&&WeaponMesh&&WeaponMesh->GetSkeletalMeshAsset()
        &&(TubeShotgunAssets::MatchesMesh(WeaponMesh->GetSkeletalMeshAsset()->GetPathName())||Saiga12KWeaponAssets::Matches(WeaponMesh));
    UStaticMesh* Geometry=nullptr;
    UMaterialInterface* Surface=nullptr;
    ResolveCasingAsset(bRifle,bSuper90,Geometry,Surface);
    const bool bUseSuper90Mesh=Geometry==Super90CasingMesh;
    const bool bUseRifleMesh=Geometry==RifleCasingMesh;
    if (FFPSWeaponFXParticle* P = Acquire(WeaponFX::Casing, Geometry, Surface))
    {
        // Sample the physical port once. A free casing never remains attached to the gun/camera.
        const FTransform Port=PresentationFrame(FTransform(WeaponMesh->GetSocketQuaternion(TEXT("WPN_root"))*CasingFrameInRoot,
            WeaponMesh->GetSocketTransform(CasingAnchorSocket).TransformPosition(CasingPortInAnchor)));
        P->Position=Port.GetLocation();
        const FQuat Frame=Port.GetRotation();
        if (bRifle)
        {
            P->Velocity = Frame.RotateVector(FVector(FMath::FRandRange(-70.0f, -35.0f),
                CasingOutwardSide * FMath::FRandRange(185.0f, 260.0f), FMath::FRandRange(70.0f, 125.0f)))
                + GetOwner()->GetVelocity();
            P->Acceleration = FVector(0.0f, 0.0f, GetWorld()->GetGravityZ());
            const float LengthCM = bSuper90 ? 7.f : PKMLowpolyWeaponAssets::Matches(WeaponMesh) ? 5.4f : (bWorldGun?WorldGunDefinition==TEXT("ue_ash12"):(Character&&Character->bUseASH12)) ? ASH12WeaponAssets::TracerLengthCM
                : (bWorldGun?WorldGunDefinition==TEXT("ue_qbz191"):(Character&&Character->bUseQBZ191)) ? 4.2f : (AKMSoviet::Matches(WeaponMesh) || A762WeaponAssets::Matches(WeaponMesh)) ? 3.9f : 4.5f;
            const FVector Extent = Geometry->GetBounds().BoxExtent;
            const int32 LongAxis = Extent.X > Extent.Y ? (Extent.X > Extent.Z ? 0 : 2) : (Extent.Y > Extent.Z ? 1 : 2);
            FVector MeshAxis = FVector::ZeroVector;
            MeshAxis[LongAxis] = 1.0f;
            P->Rotation = (Frame * FQuat::FindBetweenNormals(MeshAxis, FVector::ForwardVector)).Rotator();
            // The owned shell is not a 100 cm engine primitive. Preserve its proportions.
            P->Size = (bUseSuper90Mesh||bUseRifleMesh) ? FVector(100.0f * LengthCM / FMath::Max(0.01f, float(Extent[LongAxis] * 2.0)))
                : FVector(0.95f, 0.95f, LengthCM);
            P->Spin = FRotator(FMath::FRandRange(650.0f, 1150.0f),
                FMath::FRandRange(-950.0f, 950.0f), FMath::FRandRange(350.0f, 850.0f));
        }
        else
        {
            P->Velocity = Frame.RotateVector(FVector(-30.0f,
                CasingOutwardSide * FMath::FRandRange(140.0f, 215.0f), FMath::FRandRange(75.0f, 125.0f)))
                + GetOwner()->GetVelocity();
            P->Acceleration = FVector(0.0f, 0.0f, -650.0f);
            P->Rotation = (Frame * FQuat::FindBetweenNormals(FVector::UpVector, FVector::ForwardVector)).Rotator();
            P->Size = FVector(0.80f, 0.80f, 2.6f);
            P->Spin = FRotator(400.0f, 650.0f, 100.0f);
        }
        P->Lifetime = 1.25f;
        if (!bUseRifleMesh)
            P->Material->SetVectorParameterValue(TEXT("Tint"), FLinearColor(0.42f, 0.25f, 0.075f));
        ApplyParticleTransform(*P);
    }
}

void UFPSWeaponFXComponent::OnReloadCartridge(UStaticMesh* Geometry,const FTransform& Frame,const FVector& Velocity,float InitialAge)
{
    if(!Geometry || !GetWorld() || !GetOwner())return;
    if(auto* Cases=GetWorld()->GetSubsystem<URevolverCaseSubsystem>())
        Cases->Drop(GetOwner(),Geometry,Frame,Velocity,InitialAge);
}

void UFPSWeaponFXComponent::SpawnSmoke(bool bImmediate, float InitialAge, const FVector& BirthPosition,
    const FVector& BirthForward, float HeatAtBirth)
{
    const float Lifetime = FMath::FRandRange(0.80f, WeaponFX::SmokeMaxLifetime);
    if (InitialAge >= Lifetime) return; // Do not occupy the pool with already expired catch-up particles.
    if (FFPSWeaponFXParticle* P = Acquire(WeaponFX::Smoke, CardMesh, SmokeMaterial))
    {
        P->Position = BirthPosition + BirthForward * 2.0f;
        P->Velocity = BirthForward * (bImmediate ? 36.0f : 10.0f) + FVector(3.5f, -2.0f, 22.0f);
        P->Acceleration = FVector(0.8f, 0.0f, 7.0f);
        P->Lifetime = Lifetime;
        P->Size = FVector(bImmediate ? 9.0f : 7.0f);
        P->Rotation.Roll = FMath::FRandRange(-180.0f, 180.0f);
        P->Spin.Roll = FMath::FRandRange(-25.0f, 25.0f);
        P->Opacity = FMath::Clamp(SmokeOpacity, 0.0f, 1.0f) * FMath::Lerp(0.32f, 1.0f, HeatAtBirth) * LastADSMultiplier;
        P->Material->SetVectorParameterValue(TEXT("Tint"), FLinearColor(0.92f, 0.94f, 0.96f));
        P->Material->SetScalarParameterValue(TEXT("Emission"), 0.12f);
        AdvanceParticle(*P, InitialAge);
        ApplyParticleTransform(*P);
    }
}

void UFPSWeaponFXComponent::OnImpact(const FHitResult& Hit)
{
    OnRoundImpact(Hit,false);
}

void UFPSWeaponFXComponent::OnRoundImpact(const FHitResult& Hit,bool bFerroSingle,bool bSparksOnly,const FViperImpact* Venom)
{
    UWorld* World = GetWorld();
    if (!World || !Hit.bBlockingHit || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
    UCameraComponent* ViewCamera = bSparksOnly ? nullptr : Camera.Get();
    if (!IsValid(ViewCamera))
    {
        // Smart turrets & replicated 3P world guns have no owned 1P camera; resolve the local
        // viewer's active camera so nearby allied/turret bullets spark on hard surfaces too.
        if (!bWorldGun) return;
        const APlayerController* LocalPC = nullptr;
        for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
            if (const APlayerController* PC = It->Get(); PC && PC->IsLocalController()) { LocalPC = PC; break; }
        if (LocalPC)
        {
            if (const AActor* ViewTarget = LocalPC->GetViewTarget())
            {
                TInlineComponentArray<UCameraComponent*> Views(ViewTarget);
                for (UCameraComponent* View : Views)
                    if (View && View->IsActive()) { ViewCamera = View; break; }
            }
        }
    }
    else if (const auto* Pawn = Cast<APawn>(GetOwner()); Pawn && !Pawn->IsLocallyControlled())
    {
        return;
    }
    if (!IsValid(ViewCamera)) return;
    if (auto* Impacts = World->GetSubsystem<UFPSImpactFXSubsystem>())
    {
        // Strict water isolation: SpawnImpact forwards unregistered water hits to RiverPilotFXSubsystem
        // (zero sparks/dry dust/decals) while suppressing A762 Amethyst crystal sparks on water.
        if(Venom && Venom->Surface!=EFPSImpactSurface::Unknown)
        {
            Impacts->SpawnViperImpact(Hit,ViewCamera,*Venom);
            return;
        }
        if(bFerroSingle)
        {
            Impacts->SpawnFerroImpact(Hit,ViewCamera,bSparksOnly);
            return;
        }
        const bool bWaterHit = Impacts->IsWaterImpact(Hit);
        Impacts->SpawnImpact(Hit, ViewCamera);
        if (!bWaterHit && A762Amethyst::InstalledOn(WeaponMesh))
            Impacts->SpawnAmethystImpactSparks(Hit.ImpactPoint, Hit.ImpactNormal, ViewCamera);
    }
}
