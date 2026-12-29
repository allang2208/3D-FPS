#include "FPSWeaponFXComponent.h"
#include "../Development/TurretFlightTrace.h"
#include "M4EnergyAccelerator.h"
#include "PitViperVenomBite.h"
#include "TimerManager.h"
#include "Camera/PlayerCameraManager.h"
#include "Super90WeaponAssets.h"
#include "TubeShotgunAssets.h"
#include "Saiga12KWeaponAssets.h"
#include "M24WeaponAssets.h"
#include "ShotgunBirdcageAssets.h"
#include "FPSImpactFXSubsystem.h"
#include "../WorldGeneration/RiverPilotFXSubsystem.h"
#include "../WorldGeneration/TurretShotBudget.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "AKMSovietCalibration.h"
#include "A762WeaponAssets.h"
#include "A762EMRail.h"
#include "A762Amethyst.h"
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
namespace WeaponFX
{
    constexpr FLinearColor VenomBiteTint(.065f,1.f,.012f);
    APlayerController* FindLocalPlayerController(const UWorld* World)
    {
        if(!World)return nullptr;
        for(FConstPlayerControllerIterator It=World->GetPlayerControllerIterator();It;++It)
            if(APlayerController* PC=It->Get();PC&&PC->IsLocalController())return PC;
        return nullptr;
    }
    // Relative to the existing live controls. The enchanted helix and NPCs keep their own scale.
    constexpr float FinePixelScale=.45f;    // 1.8 px at the stock setting
    constexpr float FineHaloScale=.68f;     // 1.90 times the core
    constexpr float FineMinCM=.24f;
    constexpr float FineMaxCM=12.f;
    constexpr float FineScopedMaxCM=6.f;

    constexpr float RedRidgeHoldSeconds = .12f;
    constexpr float RedRidgeFadeSeconds = .20f;
    constexpr float RedRidgeLifetime = RedRidgeHoldSeconds + RedRidgeFadeSeconds;
    constexpr float EMRailHoldSeconds = .04f;
    constexpr float EMRailFadeSeconds = .10f;
    constexpr float EMRailLifetime = EMRailHoldSeconds + EMRailFadeSeconds;
    constexpr float AmethystHoldSeconds = .045f;
    constexpr float AmethystFadeSeconds = .115f;
    constexpr float AmethystLifetime = AmethystHoldSeconds + AmethystFadeSeconds;

    void SetRedRidgeOpacity(FFPSWeaponFXTracer& Tracer)
    {
        const float Lifetime = Tracer.bAmethystBeam ? AmethystLifetime : (Tracer.bEMRailBeam ? EMRailLifetime : RedRidgeLifetime);
        const float FadeSeconds = Tracer.bAmethystBeam ? AmethystFadeSeconds : (Tracer.bEMRailBeam ? EMRailFadeSeconds : RedRidgeFadeSeconds);
        const float Opacity=FMath::SmoothStep(0.f,1.f,(Lifetime-Tracer.FlashAge)/FadeSeconds);
        Tracer.Material->SetScalarParameterValue(TEXT("Opacity"),Opacity);
        Tracer.TrailMaterial->SetScalarParameterValue(TEXT("Opacity"),(Tracer.bAmethystBeam?.54f:Tracer.bEMRailBeam?.58f:.48f)*Opacity);
    }

    // 生成一次螺旋管（含法线与 UV）：法线必须正确，材质用 NormalWS 做侧面衰减。
    void SpiralVertex(UE::Geometry::FDynamicMesh3& Mesh,const FVector3d& Position,const FVector3f& Normal,const FVector2f& UV)
    {
        Mesh.AppendVertex(Position);
        Mesh.Attributes()->PrimaryNormals()->AppendElement(Normal);
        Mesh.Attributes()->PrimaryUV()->AppendElement(UV);
    }
    void SpiralTriangle(UE::Geometry::FDynamicMesh3& Mesh,int32 A,int32 B,int32 C)
    {
        const int32 Id=Mesh.AppendTriangle(A,B,C);
        Mesh.Attributes()->PrimaryNormals()->SetTriangle(Id,UE::Geometry::FIndex3i(A,B,C));
        Mesh.Attributes()->PrimaryUV()->SetTriangle(Id,UE::Geometry::FIndex3i(A,B,C));
    }
    UE::Geometry::FDynamicMesh3 BuildSpiralTube(float Turns,float CoilRadiusCM,float ThicknessCM,float LengthCM)
    {
        using namespace UE::Geometry;
        FDynamicMesh3 Mesh;Mesh.EnableAttributes();
        const float Coil=Turns>0.f?Turns:1.f;
        const int32 Segments=FMath::Clamp(FMath::RoundToInt(Coil*SpiralSegmentsPerTurn),32,SpiralMaxSegments);
        const float Tube=ThicknessCM*.5f;
        constexpr float TwoPi=2.f*PI;
        TArray<int32> RingStart;RingStart.Reserve(Segments+1);
        for(int32 I=0;I<=Segments;++I)
        {
            const float T=static_cast<float>(I)/Segments;
            const float Angle=TwoPi*Coil*T;
            const float Z=FMath::Lerp(-LengthCM,0.f,T);
            const FVector3d Radial(FMath::Cos(Angle),FMath::Sin(Angle),0);
            const FVector3d Center=Radial*CoilRadiusCM+FVector3d(0,0,Z);
            // Tangent combines circular travel and the fixed world-space pitch.
            // 用它建正交基，管环沿路径推进。管是圆的，绕切线滚转不影响外观。
            const FVector3d Forward=FVector3d(
                -FMath::Sin(Angle)*CoilRadiusCM,
                FMath::Cos(Angle)*CoilRadiusCM,
                LengthCM/TwoPi/Coil).GetSafeNormal();
            const FVector3d Ref=FMath::Abs(Forward.Z)<.9?FVector3d(0,0,1):FVector3d(1,0,0);
            const FVector3d U=FVector3d::CrossProduct(Forward,Ref).GetSafeNormal();
            const FVector3d V=FVector3d::CrossProduct(Forward,U).GetSafeNormal();
            RingStart.Add(Mesh.VertexCount());
            for(int32 S=0;S<SpiralRingSides;++S)
            {
                const float SA=TwoPi*S/SpiralRingSides;
                const FVector3d Normal=U*FMath::Cos(SA)+V*FMath::Sin(SA);
                SpiralVertex(Mesh,Center+Normal*Tube,FVector3f(Normal),
                    FVector2f(static_cast<float>(S)/SpiralRingSides,T));
            }
        }
        for(int32 I=0;I<Segments;++I)
            for(int32 S=0;S<SpiralRingSides;++S)
            {
                const int32 A=RingStart[I]+S;
                const int32 B=RingStart[I]+(S+1)%SpiralRingSides;
                const int32 C=RingStart[I+1]+(S+1)%SpiralRingSides;
                const int32 D=RingStart[I+1]+S;
                SpiralTriangle(Mesh,A,B,C);SpiralTriangle(Mesh,A,C,D);
            }
        return Mesh;
    }
    /** Open cylinder with radial normals. No bright end discs; the dedicated
        material applies soft transverse coverage and world-space end fades. */
    UE::Geometry::FDynamicMesh3 BuildTrailColumn()
    {
        using namespace UE::Geometry;
        FDynamicMesh3 Mesh;Mesh.EnableAttributes();
        constexpr int32 Sides=20;
        constexpr float Radius=50.f;
        constexpr float TwoPi=2.f*PI;
        for(int32 Row=0;Row<=1;++Row)
            for(int32 S=0;S<=Sides;++S)
            {
                const float A=TwoPi*S/Sides;
                const FVector3f Normal(FMath::Cos(A),FMath::Sin(A),0);
                SpiralVertex(Mesh,FVector3d(Normal.X*Radius,Normal.Y*Radius,Row?TrailLocalFar:TrailLocalNear),
                    Normal,FVector2f(static_cast<float>(S)/Sides,static_cast<float>(Row)));
            }
        for(int32 S=0;S<Sides;++S)
        {
            SpiralTriangle(Mesh,S,S+1,S+Sides+2);
            SpiralTriangle(Mesh,S,S+Sides+2,S+Sides+1);
        }
        return Mesh;
    }
}
bool UFPSWeaponFXComponent::UsesCapsuleTracer(const FFPSWeaponFXTracer& T) const
{
    return TracerCapsuleEnabled.GetValueOnGameThread()!=0
        && !T.bConverged && !T.bRedRidgeBeam
        && CapsuleTracerMesh && CapsuleTracerMaterial;
}

bool UFPSWeaponFXComponent::UsesFineTracer(const FFPSWeaponFXTracer& T) const
{
    return !UsesCapsuleTracer(T) && (!bTracersOnly || bMountedTracers) && !T.bConverged && !T.bRedRidgeBeam;
}

void UFPSWeaponFXComponent::SetPulseProfile(FFPSWeaponFXTracer& T,float SpeedCM,const FString* FiredGun) const
{
    const auto* OwnerChar=Cast<AFPSGAMECharacter>(GetOwner());
    // When the player swaps before the first update, use the launch snapshot,
    // not the newly equipped gun or the new occupant of a turret mount.
    const bool bSnapshot=FiredGun&&!FiredGun->IsEmpty();
    const FName Gun=bSnapshot?FName(**FiredGun):(bWorldGun?WorldGunDefinition:
        (OwnerChar?FName(*OwnerChar->ActiveInventoryWeaponDefinition):NAME_None));
    const bool bPistol=bSnapshot?
        (Gun==TEXT("ue_m1911")||Gun==TEXT("ue_g18")||Gun==TEXT("ue_pit_viper2011")
            ||Gun==TEXT("ue_desert_eagle")||Gun==TEXT("ue_dan_wesson715")||Gun==TEXT("ue_rsh12")):
        (bWorldGun?bWorldPistol:(bIndependentPistol||(OwnerChar&&OwnerChar->IsPistolWeapon())));
    // A short effective exposure, never one full frame of travel. Same class and
    // launch speed yield the same world pulse on the shooter, observer and turret.
    const float Speed=SpeedCM>0.f?SpeedCM:35000.f;
    T.PulseGain=1.f;
    if(T.bFerroPulse)
    {
        // Same speed, exposure and flight limit as a pistol. Scale the luminous silhouette only.
        T.PulseCM=1.9f*FMath::Clamp(Speed*.00215f,WeaponFX::CapsulePistolLengthCM,WeaponFX::CapsulePistolMaxCM);
        T.PulseWidthPx=7.f;
        T.PulseSpanPx=34.f;
    }
    else if(bPistol)
    {
        T.PulseCM=FMath::Clamp(Speed*.00215f,WeaponFX::CapsulePistolLengthCM,WeaponFX::CapsulePistolMaxCM);
        T.PulseWidthPx=4.f; T.PulseSpanPx=18.f;
    }
    else if(Gun==TEXT("ue_super90")||Gun==TEXT("ue_m870")||Gun==TEXT("ue_725")||Gun==TEXT("ue_saiga12k"))
    {
        T.PulseCM=FMath::Clamp(Speed*.00135f,38.f,65.f);
        T.PulseWidthPx=2.65f; T.PulseSpanPx=13.f; T.PulseGain=.56f;
    }
    else if(Gun==TEXT("ue_m24")||Gun==TEXT("ue_svch")||Gun==TEXT("ue_svd"))
    {
        T.PulseCM=FMath::Clamp(Speed*.0031f,150.f,200.f);
        T.PulseWidthPx=3.6f; T.PulseSpanPx=30.f;
    }
    else if(Gun==TEXT("ue_m249")||Gun==TEXT("ue_pkm_lowpoly")||Gun==TEXT("ue_lmg201"))
    {
        T.PulseCM=FMath::Clamp(Speed*.0042f,115.f,160.f);
        T.PulseWidthPx=4.3f; T.PulseSpanPx=27.f; T.PulseGain=.92f;
    }
    else
    {
        T.PulseCM=FMath::Clamp(Speed*.0035f,WeaponFX::CapsuleRifleLengthCM,WeaponFX::CapsuleRifleMaxCM);
        T.PulseWidthPx=4.2f; T.PulseSpanPx=24.f;
    }
}

float UFPSWeaponFXComponent::TracerFadeTime(const FFPSWeaponFXTracer& T) const
{
    const float Base=FMath::Clamp(TracerLingerSeconds.GetValueOnGameThread(),0.f,2.f);
    if(UsesCapsuleTracer(T))return Base*.60f;
    return Base*(UsesFineTracer(T)?.5f:1.f);
}

void UFPSWeaponFXComponent::FinishImpactReplay(FFPSWeaponFXTracer& T)
{
    if(T.ReplayContactNormal.IsZero())return;
    const FVector Normal(T.ReplayContactNormal);
    T.ReplayContactNormal=FVector3f::ZeroVector; // Consume once, including same-frame arrivals.
    if(T.bVenomPulse)
    {
        FViperImpact::Play(GetWorld(),T.Head,Normal,T.Direction,T.bVenomBody);
        return;
    }
    FHitResult Visual;
    Visual.bBlockingHit=true;
    Visual.ImpactPoint=Visual.TraceEnd=T.Head;
    Visual.TraceStart=T.Head-T.Direction*100.;
    Visual.ImpactNormal=Normal;
    OnRoundImpact(Visual,true,true);
}

void UFPSWeaponFXComponent::PlayWorldTracer(const FVector& Start,const FVector& End,float VisualSpeedCM,bool bConverged,float ShotAge,
    bool bFerroSingle,const FHitResult* Contact,bool bMountedVenom,bool bMountedBody)
{
    if(!bReady || !bWorldGun || !TracerMaterial || !GetWorld() || GetNetMode()==NM_DedicatedServer)return;
    const FVector Span=End-Start;
    const float Distance=static_cast<float>(Span.Size());
    if(!FMath::IsFinite(Distance) || Distance<.1f || !FMath::IsFinite(VisualSpeedCM) || VisualSpeedCM<=0.f)return;
    auto* T=AcquireTracer(INDEX_NONE,bConverged);
    if(!T)return;
    T->bConverged=bConverged;
    // Observer FX are bound to the replicated mesh for this specific hand.
    T->bVenomPulse=bMountedTracers ? bMountedVenom : (bWorldPistol && PitViperVenomBite::On(WeaponMesh.Get()));
    T->bFlash=false;
    const bool bCapsule=UsesCapsuleTracer(*T);
    T->bFerroPulse=bFerroSingle;
    if(bCapsule)SetPulseProfile(*T,VisualSpeedCM);
    if((bFerroSingle||T->bVenomPulse) && Contact && Contact->bBlockingHit && !Contact->bStartPenetrating
        && !(Contact->GetComponent() && Contact->GetComponent()->ComponentHasTag(TEXT("Glass.Broken"))))
    {
        // Observer traces already have a real surface. The turret only supplies a normal for a
        // confirmed dry hit, never an estimated endpoint or a range expiry.
        bool bArm=bMountedVenom;
        if(T->bVenomPulse)
        {
            if(bMountedVenom)T->bVenomBody=bMountedBody;
            else
            {
                const FViperImpact Impact=FViperImpact::Capture(GetWorld(),*Contact);
                bArm=Impact.CanSplash();
                T->bVenomBody=Impact.bMonster;
            }
        }
        else if(auto* Impacts=GetWorld()->GetSubsystem<UFPSImpactFXSubsystem>())
            bArm=!Impacts->IsWaterImpact(*Contact);
        if(bArm)T->ReplayContactNormal=FVector3f(Contact->ImpactNormal.GetSafeNormal(SMALL_NUMBER,-Span.GetSafeNormal()));
    }
    T->Direction=Span/Distance;
    // Age is visual only. A late packet must not replay a stale muzzle-to-wall flight.
    const float FirstStep=FMath::Max(GetWorld()->GetDeltaSeconds(),.001f);
    T->TraveledCM=FMath::Min(Distance,FMath::Max(VisualSpeedCM*FirstStep,FMath::Min(Distance*.5f,VisualSpeedCM*ShotAge)));
    T->ReplayRemainingCM=Distance-T->TraveledCM;
    T->ReplaySpeedCM=VisualSpeedCM;
    T->Head=Start+T->Direction*T->TraveledCM;
    T->bReplayWaterChecked=false;
    if(auto* RiverFX=GetWorld()->GetSubsystem<URiverPilotFXSubsystem>())
        if(RiverFX->TryBulletCrossing(Start,T->Head,VisualSpeedCM))T->bReplayWaterChecked=true;
    T->Length=FMath::Min(T->TraveledCM,TracerMaxLengthCM(bCapsule));
    T->LastUpdateFrame=GFrameCounter;
    ++TracerSegments;
    LastTracerEnd=End;
    ApplyTracerTransform(*T);
    if(T->ReplayRemainingCM<=0.f && !T->ReplayContactNormal.IsZero())FinishImpactReplay(*T);
}

void UFPSWeaponFXComponent::OnTracerSegment(const FVector& Start,const FVector& End,bool bConverged,bool bFerroSingle,bool bVenomBite)
{
    if(!bReady||!TracerMaterial)return;
    const FVector Travel=End-Start;
    const float Distance=static_cast<float>(Travel.Size());
    if(Distance<.1f)return;
    auto* T=AcquireTracer(INDEX_NONE,bConverged);
    if(!T)return;
    ++TracerSegments;LastTracerEnd=End;
    // Instantaneous path (no flying round): a short dash at the impact end that fades
    // over TracerFlashSeconds instead of vanishing inside a single frame.
    T->bFlash=true;T->bConverged=bConverged;T->FlashAge=0.f;
    T->bVenomPulse=bVenomBite;
    const bool bCapsule=UsesCapsuleTracer(*T);
    T->bFerroPulse=bFerroSingle;
    if(bCapsule)SetPulseProfile(*T,0.f);
    T->Direction=Travel/Distance;
    T->Length=FMath::Min(FMath::Clamp(Distance,TracerBaseLengthCM(bCapsule),TracerMaxLengthCM(bCapsule)),Distance);
    T->Head=End;
    T->TraveledCM=Distance;
    T->LastUpdateFrame=GFrameCounter;
    ApplyTracerTransform(*T);
}

bool UFPSWeaponFXComponent::OnTracerSegment(int32 RoundId,const FVector& Start,const FVector& End,bool bConverged,
    const FVector* VisualMuzzle,float SpeedCM,const FString* FiredGun,bool bFerroSingle,bool bVenomBite)
{
    if(!bReady||!TracerMaterial)return false;
    const FVector Travel=End-Start;
    const float Distance=static_cast<float>(Travel.Size());
    if(Distance<.1f)return true;
    // A slow or very close round can still be between the AI aim origin and the barrel.
    // Wait until it clears the socket so the first streak never points back into the gun.
    if(VisualMuzzle && FVector::DotProduct(End-*VisualMuzzle,Travel)<=0.)return true;
    if(bMountedTracers && !bConverged && WorldViewCamera.IsValid())
    {
        const FVector FromEye=End-WorldViewCamera->GetCameraLocation();
        if(FromEye.SizeSquared()>FMath::Square(20000.) && FVector::DotProduct(FromEye,Travel)>=0.)
            return false;
    }
    auto* T=AcquireTracer(RoundId,bConverged);
    if(!T)return false;
    ++TracerSegments;LastTracerEnd=End;
    if(bConverged&&!T->bConverged)
    {
        ++ConvergedTracerSegments;
        if(TracerDiag.GetValueOnGameThread()!=0)
            UE_LOG(LogTemp,Display,TEXT("TRACER_CONVERGED open round=%d seg=%.0fcm trail=%d spiral=%d"),
                RoundId,Distance,TracerTrailOn.GetValueOnGameThread(),TracerConvergedSpiral.GetValueOnGameThread());
    }
    T->bFlash=false;T->bConverged=bConverged;T->FlashAge=0.f;T->LingerAge=0.f;
    T->bVenomPulse=bVenomBite;
    T->RoundId=RoundId;
    const bool bCapsule=UsesCapsuleTracer(*T);
    T->bFerroPulse=bFerroSingle;
    if(bCapsule && T->PulseCM<=0.f)SetPulseProfile(*T,SpeedCM,FiredGun);
    T->Direction=VisualMuzzle?(End-*VisualMuzzle).GetSafeNormal():Travel/Distance;
    T->Head=End;
    T->TraveledCM=VisualMuzzle?static_cast<float>(FVector::Distance(*VisualMuzzle,End)):T->TraveledCM+Distance;
    T->Length=FMath::Min(bCapsule?T->PulseCM:FMath::Clamp(Distance,TracerBaseLengthCM(),TracerMaxLengthCM()),T->TraveledCM);
    T->LastUpdateFrame=GFrameCounter;
    ApplyTracerTransform(*T);
    return true;
}

void UFPSWeaponFXComponent::SpawnRedRidgeBeam(FVector Start,const FVector& End,float ShotAge,EWeaponTracerStyle Style)
{
    const bool bAmethyst=Style==EWeaponTracerStyle::Amethyst;
    const bool bEMRail=Style==EWeaponTracerStyle::EMRail;
    const bool bM4Rail=bMountedTracers&&bEMRail&&WorldGunDefinition==M4EnergyAccelerator::Weapon;
    const float MaxLifetime=bM4Rail?M4EnergyAccelerator::RailTrailTotalDuration:
        bAmethyst?WeaponFX::AmethystLifetime:(bEMRail?WeaponFX::EMRailLifetime:WeaponFX::RedRidgeLifetime);
    if(!TracerMaterial || !ConvergedMaterial || GetNetMode()==NM_DedicatedServer || ShotAge>=MaxLifetime)
        return;
    // A wall can be closer than the cosmetic muzzle, especially with a long
    // muzzle attachment. In that pose there is no exposed forward beam.
    if(FVector::DotProduct(End-Start,MuzzleForward())<=0.)return;
    const auto* PC=WeaponFX::FindLocalPlayerController(GetWorld());
    const auto* Pawn=Cast<APawn>(GetOwner());
    if(!bWorldGun && Pawn)
        if(const auto* OwnerPC=Cast<APlayerController>(Pawn->GetController()))PC=OwnerPC;
    const auto* Viewer=PC?PC->PlayerCameraManager.Get():nullptr;
    const auto* Body=GetOwner()->FindComponentByClass<UFPSPlayerBodyComponent>();
    if(!bWorldGun && Viewer && WeaponMesh && WeaponMesh->FirstPersonPrimitiveType==EFirstPersonPrimitiveType::FirstPerson
        && !(Body && Body->IsThirdPersonViewEnabled()))
    {
        // The released beam lives in the world. Match its birth pixel to the
        // rendered first-person muzzle once, then leave both endpoints fixed.
        const auto& View=Viewer->GetCameraCacheView();
        if(View.bUseFirstPersonParameters)Start=View.TransformWorldToFirstPerson(Start,true);
    }
    const FVector Span=End-Start;
    const double Length=Span.Size();
    if(!FMath::IsFinite(Length) || Length<.1)return;

    // Same M4 rail mesh, timing and shader parameters as the player. No personal
    // charge stacks or impact light on a turret. While streaming, use the cyan beam.
    if(bM4Rail)
    {
        auto* RailMesh=Cast<UStaticMesh>(FSoftObjectPath(M4EnergyAccelerator::RailTrailMeshPath).ResolveObject());
        auto* RailMat=Cast<UMaterialInterface>(FSoftObjectPath(M4EnergyAccelerator::RailTrailMatPath).ResolveObject());
        if(RailMesh && RailMat)
        {
            if(Length<12.)return;
            auto* Rail=AcquireTracer(INDEX_NONE,true,RailMesh,RailMat);
            if(!Rail)return;
            const float LengthM=float(FMath::Min(Length,22000.0))*.01f;
            Rail->bMountedRail=true;
            Rail->bFlash=true;
            Rail->LastUpdateFrame=GFrameCounter;
            Rail->FlashAge=FMath::Max(0.f,ShotAge);
            Rail->Head=End;
            Rail->Length=LengthM*100.f;
            Rail->Mesh->SetWorldTransform(FTransform(FRotationMatrix::MakeFromX(Span).ToQuat(),Start,FVector(LengthM,.58f,.58f)));
            Rail->Material->SetScalarParameterValue(TEXT("TrailAge"),Rail->FlashAge);
            Rail->Material->SetScalarParameterValue(TEXT("TrailLengthM"),FMath::Max(.25f,LengthM));
            Rail->Material->SetScalarParameterValue(TEXT("ChargeScale"),0.f);
            Rail->Material->SetScalarParameterValue(TEXT("AdsDim"),1.f);
            ++TracerSegments;
            LastTracerEnd=End;
            return;
        }
    }
    auto* T=AcquireTracer(INDEX_NONE, true);
    if(!T)return;
    EnsureTrail(*T);
    T->bFlash=true;
    T->bRedRidgeBeam=true;
    T->bEMRailBeam=bEMRail;
    T->bAmethystBeam=bAmethyst;
    T->FlashAge=FMath::Max(0.f,ShotAge);
    T->LastUpdateFrame=GFrameCounter;
    T->Head=End;
    T->Length=static_cast<float>(Length);
    ++TracerSegments;
    LastTracerEnd=End;

    float CoreWidth=.72f;
    if(Viewer && PC)
    {
        int32 W=0,H=0;
        PC->GetViewportSize(W,H);
        const FVector Eye=Viewer->GetCameraLocation();
        const double Depth=FVector::Dist(Eye,FMath::ClosestPointOnSegment(Eye,Start,End));
        if(W>0)
            CoreWidth=FMath::Clamp(static_cast<float>(2.3*Depth*FMath::Tan(FMath::DegreesToRadians(Viewer->GetFOVAngle()*.5f))/W),CoreWidth,4.5f);
    }
    const auto Along=FRotationMatrix::MakeFromZ(Span).ToQuat();
    const FVector Center=(Start+End)*.5;
    if(T->Material->Parent!=ConvergedMaterial)
    {
        T->Material=UMaterialInstanceDynamic::Create(ConvergedMaterial,T->Mesh);
        T->Mesh->SetMaterial(0,T->Material);
    }
    const float EffectiveCoreWidth=(bEMRail||bAmethyst)?CoreWidth*.78f:CoreWidth;
    T->Mesh->SetWorldTransform(FTransform(Along,Center,FVector(EffectiveCoreWidth,EffectiveCoreWidth,Length)*.01));
    T->Material->SetVectorParameterValue(TEXT("Tint"),bAmethyst?FLinearColor(1.0f,.84f,.58f):(bEMRail?FLinearColor(.26f,.92f,1.f):FLinearColor(1.f,.022f,.014f)));
    T->Material->SetScalarParameterValue(TEXT("Emission"),bAmethyst?4.2f:(bEMRail?4.6f:4.f));
    if(T->HaloMesh && T->HaloMesh->IsVisible())T->HaloMesh->SetVisibility(false);

    const float GlowWidth=EffectiveCoreWidth*(bAmethyst?2.32f:(bEMRail?2.1f:2.2f));
    T->TrailMesh->SetWorldTransform(FTransform(Along,Center,FVector(GlowWidth,GlowWidth,Length)*.01));
    T->TrailMaterial->SetVectorParameterValue(TEXT("Tint"),bAmethyst?FLinearColor(.58f,.12f,1.f):(bEMRail?FLinearColor(.04f,.52f,1.f):FLinearColor(1.f,.002f,.007f)));
    T->TrailMaterial->SetScalarParameterValue(TEXT("Emission"),bAmethyst?2.05f:(bEMRail?1.9f:1.65f));
    T->TrailMaterial->SetScalarParameterValue(TEXT("LengthCM"),T->Length);
    T->TrailMaterial->SetScalarParameterValue(TEXT("NearFadeCM"),2.f);
    WeaponFX::SetRedRidgeOpacity(*T);
    if(!T->TrailMesh->IsVisible())T->TrailMesh->SetVisibility(true);

    // Fine drifting amethyst crystal light-dust motes along the bullet trajectory (prewarmed isolated spark pool!)
    if (bAmethyst && CardMesh && FlashMaterial && (!bTracersOnly || bMountedTracers))
    {
        const FVector Dir = Span / FMath::Max(1.0, Length);
        const float DustReach = FMath::Min(static_cast<float>(Length), 1800.f);
        const int32 MoteCount = FMath::Clamp(FMath::FloorToInt(DustReach / 260.f), 2, 4);
        for (int32 I = 0; I < MoteCount; ++I)
        {
            if (FFPSWeaponFXParticle* P = Acquire(WeaponFX::Spark, CardMesh, FlashMaterial))
            {
                const float Dist = FMath::Lerp(48.f, DustReach * 0.92f, (static_cast<float>(I) + FMath::FRandRange(0.15f, 0.85f)) / static_cast<float>(MoteCount));
                P->Position = Start + Dir * Dist + FMath::VRand() * FMath::FRandRange(1.8f, 5.5f);
                P->Velocity = Dir * FMath::FRandRange(22.f, 55.f) + FMath::VRand() * 24.f + FVector(0.f, 0.f, 12.f);
                P->Acceleration = FVector(0.f, 0.f, -38.f);
                P->Lifetime = FMath::FRandRange(0.20f, 0.34f);
                const float Sz = FMath::FRandRange(0.55f, 1.05f);
                P->Size = FVector(Sz, Sz * 1.45f, 1.f);
                P->Rotation.Roll = FMath::FRandRange(-180.f, 180.f);
                const bool bGoldDust = (I % 3 == 0);
                P->Material->SetVectorParameterValue(TEXT("Tint"), bGoldDust ? FLinearColor(1.f, 0.84f, 0.44f) : FLinearColor(0.76f, 0.22f, 1.f));
                P->Material->SetScalarParameterValue(TEXT("Emission"), 3.4f);
                P->Opacity = 0.82f;
                ApplyParticleTransform(*P);
            }
        }
    }
}

FFPSWeaponFXTracer* UFPSWeaponFXComponent::AcquireTracer(int32 RoundId, bool bBeamMode,
    UStaticMesh* SpecialMesh,UMaterialInterface* SpecialMaterial)
{
    if(RoundId!=INDEX_NONE)
        for(FFPSWeaponFXTracer& T:Tracers)
            if(T.bActive&&!T.bFlash&&T.RoundId==RoundId)return &T;
    // Warm the exact mesh and materials that the pooled slot will display (zero runtime proxy rebuilds!).
    const bool bWantCapsule=!bBeamMode && TracerCapsuleEnabled.GetValueOnGameThread()!=0
        && CapsuleTracerMesh && CapsuleTracerMaterial;
    UStaticMesh* DefaultMesh=bWantCapsule ? CapsuleTracerMesh.Get() : CylinderMesh.Get();
    UMaterialInterface* DefaultStreak=(bBeamMode && ConvergedMaterial) ? ConvergedMaterial.Get()
        : (bWantCapsule ? CapsuleTracerMaterial.Get()
            : ((!bTracersOnly || bMountedTracers) && FineTracerMaterial ? FineTracerMaterial.Get() : TracerMaterial.Get()));
    if(SpecialMesh && SpecialMaterial){DefaultMesh=SpecialMesh;DefaultStreak=SpecialMaterial;}
    UMaterialInterface* DefaultHalo=(bWantCapsule && CapsuleHaloMaterial) ? CapsuleHaloMaterial.Get() : DefaultStreak;
    FFPSWeaponFXTracer* Result=nullptr;
    if(bBeamMode && !SpecialMesh)
    {
        Result=Tracers.FindByPredicate([DefaultMesh,DefaultStreak](const FFPSWeaponFXTracer& T){
            return !T.bActive && T.TrailMesh && T.Mesh && T.Mesh->GetStaticMesh()==DefaultMesh
                && T.Material && T.Material->Parent==DefaultStreak;
        });
    }
    else
    {
        Result=Tracers.FindByPredicate([DefaultMesh,DefaultStreak](const FFPSWeaponFXTracer& T){
            return !T.bActive && T.Mesh && T.Mesh->GetStaticMesh()==DefaultMesh
                && T.Material && T.Material->Parent==DefaultStreak;
        });
    }
    if(!Result)
        Result=Tracers.FindByPredicate([](const FFPSWeaponFXTracer& T){return !T.bActive;});
    if(bMountedTracers)
    {
        // Never recycle another in-flight tower round: that would cause it to
        // reacquire a fresh slot every tick and restart its trail.
        if(!Result&&Tracers.Num()>=8)return nullptr;
        auto* Budget=GetWorld()?GetWorld()->GetSubsystem<UTurretShotBudget>():nullptr;
        if(!Budget||!Budget->TakeSlot(bBeamMode))return nullptr;
    }
    if(!Result)
    {
        if(Tracers.Num()>=MaxTracers)
        {
            // Pool exhausted (very fast rounds with long flight times): recycle the streak
            // that has gone longest without an update so no live round is left without one.
            Result=&Tracers[0];
            for(FFPSWeaponFXTracer& T:Tracers)if(T.LastUpdateFrame<Result->LastUpdateFrame)Result=&T;
            ReleaseTracer(*Result);
        }
        else
        {
            Result=&Tracers.AddDefaulted_GetRef();
            Result->Mesh=NewObject<UStaticMeshComponent>(GetOwner());
            GetOwner()->AddInstanceComponent(Result->Mesh);
            Result->Mesh->SetMobility(EComponentMobility::Movable);
            Result->Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Result->Mesh->SetGenerateOverlapEvents(false);
            Result->Mesh->SetCastShadow(false);
            Result->Mesh->bReceivesDecals=false;
            Result->Mesh->bVisibleInRayTracing=false;
            Result->Mesh->bAffectDynamicIndirectLighting=false;
            Result->Mesh->bAffectDistanceFieldLighting=false;
            Result->Mesh->SetCanEverAffectNavigation(false);
            Result->Mesh->SetStaticMesh(DefaultMesh);
            Result->Mesh->RegisterComponent();
            Result->Material=UMaterialInstanceDynamic::Create(DefaultStreak,Result->Mesh);
            Result->Mesh->SetMaterial(0,Result->Material);
            Result->HaloMesh=NewObject<UStaticMeshComponent>(GetOwner());
            GetOwner()->AddInstanceComponent(Result->HaloMesh);
            Result->HaloMesh->SetMobility(EComponentMobility::Movable);
            Result->HaloMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Result->HaloMesh->SetGenerateOverlapEvents(false);
            Result->HaloMesh->SetCastShadow(false);
            Result->HaloMesh->bReceivesDecals=false;
            Result->HaloMesh->bVisibleInRayTracing=false;
            Result->HaloMesh->bAffectDynamicIndirectLighting=false;
            Result->HaloMesh->bAffectDistanceFieldLighting=false;
            Result->HaloMesh->SetCanEverAffectNavigation(false);
            Result->HaloMesh->SetStaticMesh(DefaultMesh);
            Result->HaloMesh->SetVisibility(false);
            Result->HaloMesh->RegisterComponent();
            Result->HaloMaterial=UMaterialInstanceDynamic::Create(DefaultHalo,Result->HaloMesh);
            Result->HaloMesh->SetMaterial(0,Result->HaloMaterial);
        }
    }
    Result->bActive=true;
    Result->bTurretSlot=bMountedTracers;
#if WITH_EDITOR
    if(TurretFlightTrace::Active&&bMountedTracers)TurretFlightTrace::Open(GetOwner(),Result->Mesh);
#endif
    Result->RoundId=RoundId;
    Result->TraveledCM=0.f;
    Result->PulseCM=0.f;
    Result->bFerroPulse=false;
    Result->bVenomPulse=false;
    Result->bVenomBody=false;
    Result->ReplayContactNormal=FVector3f::ZeroVector;
    Result->LastVisibleLength=0.f;
    Result->ReplayRemainingCM=0.f;
    Result->ReplaySpeedCM=0.f;
    Result->bReplayWaterChecked=false;
    Result->FlashAge=0.f;
    Result->LingerAge=0.f;
    Result->Head=FVector::ZeroVector;
    if(Result->Mesh->GetStaticMesh()!=DefaultMesh)Result->Mesh->SetStaticMesh(DefaultMesh);
    if(!Result->Material || Result->Material->Parent!=DefaultStreak)
    {
        Result->Material=UMaterialInstanceDynamic::Create(DefaultStreak,Result->Mesh);
        Result->Mesh->SetMaterial(0,Result->Material);
    }
    else if(Result->Mesh->GetMaterial(0)!=Result->Material)Result->Mesh->SetMaterial(0,Result->Material);
    if(!Result->Mesh->IsVisible())Result->Mesh->SetVisibility(true);
    if(!bBeamMode)
    {
        Result->Material->SetVectorParameterValue(TEXT("Tint"),WeaponFX::TracerTint);
        Result->Material->SetScalarParameterValue(TEXT("Emission"),WeaponFX::TracerEmission);
        Result->Material->SetScalarParameterValue(TEXT("Opacity"),1.f);
        if(Result->HaloMesh)
        {
            if(Result->HaloMesh->GetStaticMesh()!=DefaultMesh)Result->HaloMesh->SetStaticMesh(DefaultMesh);
            if(!Result->HaloMaterial || Result->HaloMaterial->Parent!=DefaultHalo)
            {
                Result->HaloMaterial=UMaterialInstanceDynamic::Create(DefaultHalo,Result->HaloMesh);
                Result->HaloMesh->SetMaterial(0,Result->HaloMaterial);
            }
            else if(Result->HaloMesh->GetMaterial(0)!=Result->HaloMaterial)Result->HaloMesh->SetMaterial(0,Result->HaloMaterial);
            if(!Result->HaloMesh->IsVisible())Result->HaloMesh->SetVisibility(true);
            Result->HaloMaterial->SetVectorParameterValue(TEXT("Tint"),WeaponFX::TracerTint);
            Result->HaloMaterial->SetScalarParameterValue(TEXT("Emission"),TracerHaloEmission.GetValueOnGameThread());
            Result->HaloMaterial->SetScalarParameterValue(TEXT("Opacity"),1.f);
        }
    }
    SetComponentTickEnabled(true);
    return Result;
}

void UFPSWeaponFXComponent::ReleaseTracer(FFPSWeaponFXTracer& T)
{
    if(T.bTurretSlot)
    {
#if WITH_EDITOR
        if(TurretFlightTrace::Active)TurretFlightTrace::Close(T.Mesh);
#endif
        if(auto* Budget=GetWorld()?GetWorld()->GetSubsystem<UTurretShotBudget>():nullptr)Budget->ReturnSlot();
        T.bTurretSlot=false;
    }
    T.bActive=false;
    T.bMountedRail=false;
    T.bFlash=false;
    T.bConverged=false;
    T.bVenomPulse=false;
    T.bRedRidgeBeam=false;
    T.bEMRailBeam=false;
    T.bAmethystBeam=false;
    T.LingerAge=0.f;
    T.RoundId=INDEX_NONE;
    if(IsValid(T.Mesh) && T.Mesh->IsVisible())T.Mesh->SetVisibility(false);
    if(IsValid(T.HaloMesh) && T.HaloMesh->IsVisible())T.HaloMesh->SetVisibility(false);
    if(IsValid(T.SpiralMesh) && T.SpiralMesh->IsVisible())T.SpiralMesh->SetVisibility(false);
    if(IsValid(T.TrailMesh) && T.TrailMesh->IsVisible())T.TrailMesh->SetVisibility(false);
}

void UFPSWeaponFXComponent::EnsureSpiral(FFPSWeaponFXTracer& T,float Turns,float CoilRadiusCM,float ThicknessCM)
{
    if(!ConvergedMaterial)return;
    if(!T.SpiralMesh)
    {
        T.SpiralMesh=NewObject<UDynamicMeshComponent>(GetOwner());
        GetOwner()->AddInstanceComponent(T.SpiralMesh);
        T.SpiralMesh->SetMobility(EComponentMobility::Movable);
        T.SpiralMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        T.SpiralMesh->SetGenerateOverlapEvents(false);
        T.SpiralMesh->SetCastShadow(false);
        T.SpiralMesh->bReceivesDecals=false;
        T.SpiralMesh->bVisibleInRayTracing=false;
        T.SpiralMesh->bAffectDynamicIndirectLighting=false;
        T.SpiralMesh->bAffectDistanceFieldLighting=false;
        T.SpiralMesh->SetCanEverAffectNavigation(false);
        T.SpiralMesh->SetTangentsType(EDynamicMeshComponentTangentsMode::AutoCalculated);
        T.SpiralMesh->RegisterComponent();
        T.SpiralMaterial=UMaterialInstanceDynamic::Create(ConvergedMaterial,T.SpiralMesh);
        T.SpiralMaterial->SetScalarParameterValue(TEXT("Layer"),1.f);
        T.SpiralMesh->SetMaterial(0,T.SpiralMaterial);
    }
    // 几何只在参数变化时重建：逐帧只改变换与自转，渲染器照旧拿到真实速度（无 TSR 残影）。
    const float MeshLength=TracerMaxLengthCM();
    if(!FMath::IsNearlyEqual(T.SpiralBuiltLengthCM,MeshLength,.01f)
        ||!FMath::IsNearlyEqual(T.SpiralBuiltTurns,Turns,.01f)
        ||!FMath::IsNearlyEqual(T.SpiralBuiltRadiusCM,CoilRadiusCM,.01f)
        ||!FMath::IsNearlyEqual(T.SpiralBuiltThicknessCM,ThicknessCM,.01f))
    {
        T.SpiralMesh->SetMesh(WeaponFX::BuildSpiralTube(Turns,CoilRadiusCM,ThicknessCM,MeshLength));
        T.SpiralBuiltLengthCM=MeshLength;
        T.SpiralBuiltTurns=Turns;
        T.SpiralBuiltRadiusCM=CoilRadiusCM;
        T.SpiralBuiltThicknessCM=ThicknessCM;
        ++SpiralMeshBuilds;
    }
}

void UFPSWeaponFXComponent::EnsureTrail(FFPSWeaponFXTracer& T)
{
    if(T.TrailMesh||!ConvergedMaterial)return;
    T.TrailMesh=NewObject<UDynamicMeshComponent>(GetOwner());
    GetOwner()->AddInstanceComponent(T.TrailMesh);
    T.TrailMesh->SetMobility(EComponentMobility::Movable);
    T.TrailMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    T.TrailMesh->SetGenerateOverlapEvents(false);
    T.TrailMesh->SetCastShadow(false);
    T.TrailMesh->bReceivesDecals=false;
    T.TrailMesh->bVisibleInRayTracing=false;
    T.TrailMesh->bAffectDynamicIndirectLighting=false;
    T.TrailMesh->bAffectDistanceFieldLighting=false;
    T.TrailMesh->SetCanEverAffectNavigation(false);
    T.TrailMesh->SetTangentsType(EDynamicMeshComponentTangentsMode::AutoCalculated);
    T.TrailMesh->RegisterComponent();
    // Unit cylinder; the dedicated material keeps end fades in world centimetres.
    T.TrailMesh->SetMesh(WeaponFX::BuildTrailColumn());
    T.TrailMaterial=UMaterialInstanceDynamic::Create(ConvergedMaterial,T.TrailMesh);
    T.TrailMaterial->SetScalarParameterValue(TEXT("Layer"),2.f);
    T.TrailMesh->SetMaterial(0,T.TrailMaterial);
    T.TrailMesh->SetVisibility(false);
}

void UFPSWeaponFXComponent::ApplyTracerTransform(FFPSWeaponFXTracer& T)
{
    if(!T.Mesh)return;
    if(bWorldGun && !WorldViewCamera.IsValid())
        if(const APlayerController* LocalPC=WeaponFX::FindLocalPlayerController(GetWorld()))
            WorldViewCamera=LocalPC->PlayerCameraManager;
    const auto* Viewer=bWorldGun?WorldViewCamera.Get():nullptr;
    if(!Viewer && !Camera)
    {
        T.Mesh->SetVisibility(false);
        if(T.HaloMesh)T.HaloMesh->SetVisibility(false);
        return;
    }
    const bool bCapsule=UsesCapsuleTracer(T);
    const bool bFine=UsesFineTracer(T);
    UStaticMesh* TargetMesh=bCapsule ? CapsuleTracerMesh.Get() : CylinderMesh.Get();
    UMaterialInterface* BeamMaterial=T.bConverged&&ConvergedMaterial ? ConvergedMaterial.Get()
        : (bCapsule ? CapsuleTracerMaterial.Get()
            : (bFine && FineTracerMaterial ? FineTracerMaterial.Get() : TracerMaterial.Get()));
    UMaterialInterface* HaloMat=(bCapsule && CapsuleHaloMaterial) ? CapsuleHaloMaterial.Get() : BeamMaterial;
    // A pooled slot can alternate between capsule, ordinary and enchanted rounds. Rebind
    // only on that transition, never recreate the MID every frame.
    if(TargetMesh && T.Mesh->GetStaticMesh()!=TargetMesh)T.Mesh->SetStaticMesh(TargetMesh);
    if(!T.Material || T.Material->Parent!=BeamMaterial)
    {
        T.Material=UMaterialInstanceDynamic::Create(BeamMaterial,T.Mesh);
        T.Mesh->SetMaterial(0,T.Material);
    }
    if(T.HaloMesh)
    {
        if(TargetMesh && T.HaloMesh->GetStaticMesh()!=TargetMesh)T.HaloMesh->SetStaticMesh(TargetMesh);
        if(!T.HaloMaterial || T.HaloMaterial->Parent!=HaloMat)
        {
            T.HaloMaterial=UMaterialInstanceDynamic::Create(HaloMat,T.HaloMesh);
            T.HaloMesh->SetMaterial(0,T.HaloMaterial);
        }
    }
    // Head on the round, tail Length behind it: the capsule/dash always covers the most recent
    // stretch of the real path, so it can never leave the bore or pierce a wall behind it.
    const float Linger=TracerFadeTime(T);
    const float Fade=T.bFlash?FMath::Clamp(1.f-T.FlashAge/WeaponFX::TracerFlashSeconds,0.f,1.f)
        :(T.LingerAge>0.f&&Linger>0.f?FMath::Clamp(1.f-T.LingerAge/Linger,0.f,1.f):1.f);
    if(PulseViewFrame!=GFrameCounter)
    {
        PulseViewFrame=GFrameCounter;
        const APawn* Pawn=Cast<APawn>(GetOwner());
        const APlayerController* PC=bWorldGun?(Viewer?Viewer->GetOwningPlayerController():nullptr):
            (Pawn?Cast<APlayerController>(Pawn->GetController()):nullptr);
        int32 Height=0;
        if(PC)PC->GetViewportSize(PulseViewWidth,Height);
    }
    const int32 ViewWidth=PulseViewWidth;
    const FVector Eye=Viewer?Viewer->GetCameraLocation():Camera->GetComponentLocation();
    const FVector ViewAxis=Viewer?Viewer->GetCameraRotation().Vector():Camera->GetForwardVector();
    const float ViewFOV=Viewer?Viewer->GetFOVAngle():Camera->FieldOfView;
    const bool bScoped=ShouldHideCasings();
    const auto* OwnerChar=Cast<AFPSGAMECharacter>(GetOwner());
    const float PreDepth=FMath::Max(1.f,static_cast<float>(FVector::DotProduct(T.Head-Eye,ViewAxis)));
    const float PixelWidth=2.f*PreDepth*FMath::Tan(FMath::DegreesToRadians(
        FMath::Clamp(ViewFOV,5.f,150.f)*.5f))/(ViewWidth>0?ViewWidth:1920);
    const float WidthScale=T.bConverged?FMath::Clamp(TracerConvergedWidth.GetValueOnGameThread(),1.f,6.f):1.f;
    const float PixelTarget=FMath::Clamp(TracerWidthPixels.GetValueOnGameThread(),.2f,16.f);
    float Diameter=0.f;
    float VisibleLength=1.f;
    FVector DrawDirection=T.Direction;
    float PulseGain=1.f;
    if(bCapsule)
    {
        if(T.PulseCM<=0.f)SetPulseProfile(T,T.ReplaySpeedCM);
        const auto* Body=OwnerChar && !bWorldGun ? OwnerChar->FindComponentByClass<UFPSPlayerBodyComponent>() : nullptr;
        const bool FirstPerson=!bWorldGun && OwnerChar && OwnerChar->IsLocallyControlled()
            && !(Body && Body->IsThirdPersonViewEnabled());
        const bool Optic=FirstPerson && (bScoped || (OwnerChar->IsAiming() && OwnerChar->UsesPhysicalScope()));
        const float Scale=FMath::Clamp(TracerLengthScale.GetValueOnGameThread(),.25f,3.f);
        const float Contract=FMath::Lerp(.23f,1.f,FMath::SmoothStep(0.f,.95f,Fade));
        const float AlongView=float(FVector::DotProduct(T.Direction,ViewAxis));
        VisibleLength=FMath::Min(T.TraveledCM,T.PulseCM*Scale*Contract);
        // Keep the tail short of the eye even on a near-plane contact.
        if(FirstPerson && AlongView>.01f)
            VisibleLength=FMath::Min(VisibleLength,FMath::Max(0.f,PreDepth-15.f)/AlongView);
        const float TailDepth=FMath::Max(1.f,PreDepth-VisibleLength*AlongView);
        const float CenterPixelWidth=PixelWidth*(PreDepth+TailDepth)*.5f/PreDepth;
        const float DiameterScale=T.bFerroPulse?1.75f:1.f;
        const float MinDia=DiameterScale*(Optic?WeaponFX::CapsuleScopedMinDiameterCM:WeaponFX::CapsuleMinDiameterCM);
        const float MaxDia=DiameterScale*(Optic?WeaponFX::CapsuleScopedMaxDiameterCM:WeaponFX::CapsuleMaxDiameterCM);
        float AxialBoost=0.f;
        if(FirstPerson && AlongView>.65f && VisibleLength>1.f)
        {
            // Perspective derivative of the real shot in the plane normal to the camera.
            // Grow the silhouette toward the projected launch point only. The head, the
            // simulation and the actual direction used for subsequent hits never move.
            const FVector Back=(T.Head-Eye)*(AlongView/PreDepth)-T.Direction;
            const float Slope=float(Back.Size());
            const float TailPixelWidth=FMath::Max(.0001f,PixelWidth*TailDepth/PreDepth);
            const float SpanPx=VisibleLength*Slope/TailPixelWidth;
            AxialBoost=1.f-FMath::SmoothStep(1.f,10.f,SpanPx);
            const float AspectScale=FMath::Clamp(TracerCapsuleAspect.GetValueOnGameThread()/3.6f,.4f,2.f);
            const float Goal=T.PulseSpanPx*(Optic?.68f:1.f)*AspectScale*Contract;
            const float MuzzleDepth=FMath::Max(15.f,PreDepth-T.TraveledCM*AlongView);
            const float ProjectedPath=T.TraveledCM*Slope*PreDepth/(PixelWidth*MuzzleDepth);
            const float ExtraPx=FMath::Max(0.f,FMath::Min(Goal,.85f*ProjectedPath)-SpanPx);
            if(Slope>.00001f && ExtraPx>.01f)
            {
                const float Offset=FMath::Min(ExtraPx*TailPixelWidth,VisibleLength*.32f)
                    *FMath::SmoothStep(1.f,9.f,ProjectedPath);
                DrawDirection=(T.Direction*VisibleLength-Back*(Offset/Slope)).GetSafeNormal(SMALL_NUMBER,T.Direction);
            }
        }
        // An exactly coaxial shot has no screen direction. Show a bright, compact end cap
        // instead of manufacturing a sideways streak across the reticle.
        const float WidthPx=(T.PulseWidthPx+.65f*AxialBoost)*(Optic?.72f:1.f)*PixelTarget/6.8f;
        Diameter=FMath::Clamp(CenterPixelWidth*WidthPx,MinDia,MaxDia)*(.86f+.14f*Fade);
        VisibleLength=FMath::Max(.1f,VisibleLength);
        Diameter=FMath::Min(Diameter,VisibleLength*.8f);
        PulseGain=T.PulseGain*(1.f+.12f*AxialBoost);
    }
    else if(bFine)
    {
        const float PreLength=T.Length*(.26f+.74f*Fade);
        const FVector PreCenter=T.Head-T.Direction*(PreLength*.5f);
        const float ViewDepth=FMath::Max(1.f,static_cast<float>(FVector::DotProduct(PreCenter-Eye,ViewAxis)));
        const float FinePx=2.f*ViewDepth*FMath::Tan(FMath::DegreesToRadians(FMath::Clamp(ViewFOV,5.f,150.f)*.5f))/(ViewWidth>0?ViewWidth:1920);
        Diameter=FMath::Clamp(FinePx*PixelTarget*WeaponFX::FinePixelScale,WeaponFX::FineMinCM,
            bScoped?WeaponFX::FineScopedMaxCM:WeaponFX::FineMaxCM);
        VisibleLength=FMath::Max(1.f,PreLength);
    }
    else
    {
        const FVector PreCenter=T.Head-T.Direction*(T.Length*.5f);
        const float ViewDepth=FMath::Max(1.f,static_cast<float>(FVector::DotProduct(PreCenter-Eye,ViewAxis)));
        const float StdPx=2.f*ViewDepth*FMath::Tan(FMath::DegreesToRadians(FMath::Clamp(ViewFOV,5.f,150.f)*.5f))/(ViewWidth>0?ViewWidth:1920);
        Diameter=FMath::Clamp(StdPx*PixelTarget*WidthScale,WeaponFX::TracerMinDiameterCM*WidthScale,
            (bScoped?WeaponFX::TracerScopedDiameterMaxCM:WeaponFX::TracerDiameterMaxCM)*WidthScale);
        VisibleLength=FMath::Max(1.f,T.Length);
    }
    if(T.bFerroPulse && !bCapsule)
    {
        // Preserve the enchantment material and spiral. The long profile is still bounded by flight.
        VisibleLength=FMath::Min(T.TraveledCM,VisibleLength*1.9f);
        const float ForwardDot=float(FVector::DotProduct(T.Direction,ViewAxis));
        if(!bWorldGun && ForwardDot>.01f)
            VisibleLength=FMath::Min(VisibleLength,FMath::Max(0.f,PreDepth-15.f)/ForwardDot);
        Diameter=FMath::Min(Diameter*1.75f,VisibleLength*.8f);
    }
    if(T.bConverged)
    {
        const float CoilRadius=FMath::Clamp(TracerConvergedSpiralRadiusCM.GetValueOnGameThread(),1.f,120.f);
        const float TubeWidth=FMath::Clamp(TracerConvergedSpiralThicknessCM.GetValueOnGameThread(),.5f,CoilRadius*.65f);
        // Leave visible space between the core and the surrounding helix at distance.
        Diameter=FMath::Min(Diameter,FMath::Max(.5f,FMath::Min(
            TracerConvergedMaxWidthCM.GetValueOnGameThread(),2.f*CoilRadius-TubeWidth-2.f)));
    }
    T.LastVisibleLength=VisibleLength;
    const FVector Tail=T.Head-DrawDirection*VisibleLength;
    const FVector Center=(T.Head+Tail)*.5f;
    const FQuat Along=FRotationMatrix::MakeFromZ(DrawDirection).ToQuat();
    T.Mesh->SetWorldTransform(FTransform(Along,Center,FVector(Diameter,Diameter,VisibleLength)/100.f));
    // Colour and brightness are re-applied every frame from a zero-allocation CVar cache
    // so live console changes show up without heap-parsing strings per tracer per frame.
    // The barrel colours only the pulse and halo. Convergence keeps its own spiral and trail.
    const FLinearColor Tint=CachedTracerTint(T.bConverged);
    const FLinearColor& PulseTint=T.bVenomPulse?WeaponFX::VenomBiteTint:Tint;
    T.Material->SetVectorParameterValue(TEXT("Tint"),PulseTint);
    T.Material->SetScalarParameterValue(TEXT("Emission"),FMath::Clamp(
        T.bConverged?TracerConvergedEmission.GetValueOnGameThread():TracerEmissionScale.GetValueOnGameThread()*(bFine?.84f:PulseGain),0.f,20.f));
    const float Opacity=bCapsule ? FMath::SmoothStep(0.f,.82f,Fade) : (bFine ? Fade*Fade : Fade);
    T.Material->SetScalarParameterValue(TEXT("Opacity"),Opacity);
    const float CapStretchVal=FMath::Clamp(TracerCapsuleCapStretch.GetValueOnGameThread(),.7f,3.5f);
    if(bCapsule)
    {
        T.Material->SetScalarParameterValue(TEXT("LengthCM"),VisibleLength);
        T.Material->SetScalarParameterValue(TEXT("DiameterCM"),Diameter);
        T.Material->SetScalarParameterValue(TEXT("CapStretch"),CapStretchVal);
    }
    // 曳光段自己的淡出走完就先隐藏：光柱拖尾比它活得久，同一格里还要继续淡。
    const bool bDashVisible=Opacity>.002f;
    T.Mesh->SetVisibility(bDashVisible);
#if WITH_EDITOR
    if(TurretFlightTrace::Active&&T.bTurretSlot&&bDashVisible)TurretFlightTrace::Draw(T.Mesh);
#endif
    // Halo pass: wider additive glowing aura wrapping the full capsule (sides + both rounded domes).
    if(T.HaloMesh&&T.HaloMaterial)
    {
        const float HaloScale=FMath::Clamp(TracerHaloWidth.GetValueOnGameThread(),0.f,6.f)
            *(T.bConverged?FMath::Clamp(TracerConvergedHaloScale.GetValueOnGameThread(),1.f,4.f):(bFine?WeaponFX::FineHaloScale:1.f));
        const float HaloEmission=FMath::Clamp(TracerHaloEmission.GetValueOnGameThread(),0.f,20.f)
            *(T.bConverged?.35f:(bCapsule?PulseGain*(bScoped?.70f:1.f):(bFine?.34f:1.f)));
        const bool bHalo=bDashVisible&&HaloScale>1.001f&&HaloEmission>0.f;
        T.HaloMesh->SetVisibility(bHalo);
        if(bHalo)
        {
            const float HaloDiameter=Diameter*HaloScale;
            // Exact equidistant offset shell around cylinder + both hemispherical domes!
            const float HaloLength=bCapsule ? (VisibleLength + Diameter*(HaloScale-1.f)) : VisibleLength;
            T.HaloMesh->SetWorldTransform(FTransform(Along,Center,FVector(HaloDiameter,HaloDiameter,FMath::Max(1.f,HaloLength))/100.f));
            T.HaloMaterial->SetVectorParameterValue(TEXT("Tint"),PulseTint);
            T.HaloMaterial->SetScalarParameterValue(TEXT("Emission"),HaloEmission);
            T.HaloMaterial->SetScalarParameterValue(TEXT("Opacity"),Opacity);
            if(bCapsule)
            {
                T.HaloMaterial->SetScalarParameterValue(TEXT("LengthCM"),HaloLength);
                T.HaloMaterial->SetScalarParameterValue(TEXT("DiameterCM"),HaloDiameter);
                T.HaloMaterial->SetScalarParameterValue(TEXT("CapStretch"),CapStretchVal);
            }
        }
    }
    // 汇聚段的螺旋环绕层：唯一一条贴着弹道的螺旋管。几何只在参数变化时重建，逐帧只改
    // 变换与自转；未附魔的段从不创建它，关掉 CVar 时整层隐藏，不占逐帧开销。
    const bool bSpiralWanted=bDashVisible&&T.bConverged&&TracerConvergedSpiral.GetValueOnGameThread()!=0
        &&TracerConvergedSpiralEmission.GetValueOnGameThread()>0.f;
    if(bSpiralWanted)
    {
        const float Turns=FMath::Clamp(TracerConvergedSpiralTurns.GetValueOnGameThread(),.25f,32.f);
        const float CoilRadius=FMath::Clamp(TracerConvergedSpiralRadiusCM.GetValueOnGameThread(),1.f,120.f);
        const float Thickness=FMath::Clamp(TracerConvergedSpiralThicknessCM.GetValueOnGameThread(),.5f,CoilRadius*.65f);
        EnsureSpiral(T,Turns,CoilRadius,Thickness);
        if(T.SpiralMesh&&T.SpiralMaterial)
        {
            // Freeze rotation when flight ends; the lingering image stays in place.
            const double Now=(GetWorld()?GetWorld()->GetTimeSeconds():0.0)-(T.bFlash?T.FlashAge:T.LingerAge);
            const float SpinDeg=FMath::Fmod(static_cast<float>(Now)
                *FMath::Clamp(TracerConvergedSpiralSpin.GetValueOnGameThread(),-3600.f,3600.f)+T.RoundId*37.f,360.f);
            T.SpiralMesh->SetVisibility(true);
            T.SpiralMesh->SetWorldLocationAndRotation(T.Head,
                (Along*FQuat(FVector::UpVector,FMath::DegreesToRadians(SpinDeg))).Rotator());
            T.SpiralMesh->SetWorldScale3D(FVector::OneVector);
            T.SpiralMaterial->SetScalarParameterValue(TEXT("LengthCM"),T.Length);
            T.SpiralMaterial->SetVectorParameterValue(TEXT("Tint"),Tint);
            T.SpiralMaterial->SetScalarParameterValue(TEXT("Emission"),
                FMath::Clamp(TracerConvergedSpiralEmission.GetValueOnGameThread(),0.f,20.f));
            T.SpiralMaterial->SetScalarParameterValue(TEXT("Opacity"),Opacity);
        }
    }
    else if(T.SpiralMesh)T.SpiralMesh->SetVisibility(false);
    // Full travelled path, fixed world-space width. Hold after impact, then fade;
    // the flying head's screen-size compensation must never inflate the muzzle end.
    const bool bTrailWanted=T.bConverged&&TracerTrailOn.GetValueOnGameThread()!=0
        &&TracerTrailEmission.GetValueOnGameThread()>0.f&&T.TraveledCM>1.f;
    if(bTrailWanted)
    {
        EnsureTrail(T);
        if(T.TrailMesh&&T.TrailMaterial)
        {
            const float TrailLinger=FMath::Clamp(TracerTrailLingerSeconds.GetValueOnGameThread(),0.f,3.f);
            const float FadeSeconds=FMath::Clamp(TracerTrailFadeSeconds.GetValueOnGameThread(),0.f,3.f);
            const float EndAge=T.bFlash?T.FlashAge:T.LingerAge;
            const float FadeAlpha=EndAge<=TrailLinger?1.f:(FadeSeconds>0.f
                ?FMath::Clamp(1.f-(EndAge-TrailLinger)/FadeSeconds,0.f,1.f):0.f);
            const float TrailOpacity=FMath::Pow(FadeAlpha,FMath::Clamp(TracerTrailFadePower.GetValueOnGameThread(),.25f,4.f));
            const float TrailWidth=FMath::Min(WeaponFX::TracerMinDiameterCM*WidthScale
                *FMath::Clamp(TracerTrailWidth.GetValueOnGameThread(),1.f,8.f),
                FMath::Max(4.f,TracerTrailMaxWidthCM.GetValueOnGameThread()));
            // 可选限长：0 = 整条弹道（默认）。非 0 只保留最后一段。
            const float CapCM=FMath::Max(0.f,TracerTrailMaxLengthCM.GetValueOnGameThread());
            const float TrailLength=CapCM>0.f?FMath::Min(T.TraveledCM,CapCM):T.TraveledCM;
            const FVector TrailTail=T.Head-T.Direction*TrailLength;
            // Cylinder spans -50..50; independent material fades soften both ends.
            const float ScaleXY=TrailWidth/100.f;
            const float ScaleZ=FMath::Max(1.f,TrailLength)/(WeaponFX::TrailLocalFar-WeaponFX::TrailLocalNear);
            T.TrailMesh->SetVisibility(TrailOpacity>.002f);
            T.TrailMesh->SetWorldLocationAndRotation(TrailTail-T.Direction*(WeaponFX::TrailLocalNear*ScaleZ),
                FRotationMatrix::MakeFromZ(T.Direction).Rotator());
            T.TrailMesh->SetWorldScale3D(FVector(ScaleXY,ScaleXY,ScaleZ));
            T.TrailMaterial->SetVectorParameterValue(TEXT("Tint"),Tint);
            T.TrailMaterial->SetScalarParameterValue(TEXT("Emission"),
                FMath::Clamp(TracerTrailEmission.GetValueOnGameThread(),0.f,20.f));
            T.TrailMaterial->SetScalarParameterValue(TEXT("Opacity"),TrailOpacity);
            T.TrailMaterial->SetScalarParameterValue(TEXT("LengthCM"),TrailLength);
            T.TrailMaterial->SetScalarParameterValue(TEXT("NearFadeCM"),
                FMath::Clamp(TracerTrailNearFadeCM.GetValueOnGameThread(),1.f,300.f));
        }
    }
    else if(T.TrailMesh)T.TrailMesh->SetVisibility(false);
}

UPointLightComponent* UFPSWeaponFXComponent::EnsureTracerLight(int32 Index)
{
    while(TracerLights.Num()<=Index)TracerLights.Add(nullptr);
    UPointLightComponent* Light=TracerLights[Index];
    if(!Light)
    {
        Light=NewObject<UPointLightComponent>(GetOwner());
        GetOwner()->AddInstanceComponent(Light);
        Light->SetMobility(EComponentMobility::Movable);
        Light->SetCastShadows(false);
        Light->SetIntensityUnits(ELightUnits::Lumens);
        Light->SetSourceRadius(2.f);
        Light->SetSoftSourceRadius(4.f);
        Light->SetSpecularScale(.5f);
        Light->SetVolumetricScatteringIntensity(0.f);
        Light->SetIndirectLightingIntensity(0.f);
        Light->SetVisibility(false);
        Light->RegisterComponent();
        TracerLights[Index]=Light;
    }
    return Light;
}

void UFPSWeaponFXComponent::UpdateTracerLights()
{
    const float Lumens=FMath::Clamp(TracerLightLumens.GetValueOnGameThread(),0.f,20000.f);
    const float Radius=FMath::Clamp(TracerLightRadiusCM.GetValueOnGameThread(),20.f,3000.f);
    constexpr int32 Slots=2;
    int32 Pick[Slots]={INDEX_NONE,INDEX_NONE};
    float PickDistance[Slots]={FLT_MAX,FLT_MAX};
    if(Lumens>0.f)
    {
        // The two streaks closest to the muzzle are the shots the player just fired, so the
        // moving light always sits where the eye already is. Fixed slot count keeps the cost
        // independent of the fire rate.
        const FVector Muzzle=MuzzleLocation();
        for(int32 I=0;I<Tracers.Num();++I)
        {
            const FFPSWeaponFXTracer& T=Tracers[I];
            if(!T.bActive||T.bFlash||T.LingerAge>0.f)continue;
            const float Distance=static_cast<float>(FVector::DistSquared(T.Head,Muzzle));
            if(Distance<PickDistance[0]){PickDistance[1]=PickDistance[0];Pick[1]=Pick[0];PickDistance[0]=Distance;Pick[0]=I;}
            else if(Distance<PickDistance[1]){PickDistance[1]=Distance;Pick[1]=I;}
        }
    }
    const FLinearColor LightColor=CachedTracerTint(false);
    const FLinearColor ConvergedLightColor=CachedTracerTint(true);
    for(int32 Slot=0;Slot<Slots;++Slot)
    {
        if(Pick[Slot]==INDEX_NONE)
        {
            // Park the slot without creating components for a weapon that is not firing.
            if(Slot<TracerLights.Num()&&TracerLights[Slot]!=nullptr&&TracerLights[Slot]->IsVisible())
                TracerLights[Slot]->SetVisibility(false);
            continue;
        }
        UPointLightComponent* Light=EnsureTracerLight(Slot);
        const FFPSWeaponFXTracer& T=Tracers[Pick[Slot]];
        const float LightOffset=(T.LastVisibleLength>0.f ? T.LastVisibleLength : T.Length)
            *(UsesCapsuleTracer(T) ? .48f : .35f);
        Light->SetWorldLocation(T.Head-T.Direction*LightOffset);
        if(!FMath::IsNearlyEqual(CachedTracerLightRadius[Slot],Radius,.5f))
        {
            CachedTracerLightRadius[Slot]=Radius;
            Light->SetAttenuationRadius(Radius);
        }
        // 汇聚弹的随弹光跟着段一起转白并略增亮：白色光带扫过地面比加亮度更能读出"这一发不一样"。
        const bool bConverged=T.bConverged;
        Light->SetIntensity(bConverged?Lumens*FMath::Clamp(TracerConvergedLightScale.GetValueOnGameThread(),1.f,4.f):Lumens);
        const FLinearColor& TargetColor=T.bVenomPulse?WeaponFX::VenomBiteTint:(bConverged?ConvergedLightColor:LightColor);
        if(!CachedTracerLightColor[Slot].Equals(TargetColor,1e-3f))
        {
            CachedTracerLightColor[Slot]=TargetColor;
            Light->SetLightColor(TargetColor);
        }
        if(!Light->IsVisible())Light->SetVisibility(true);
    }
}

float UFPSWeaponFXComponent::TracerBaseLengthCM(bool bCapsule) const
{
    const auto* Character=Cast<AFPSGAMECharacter>(GetOwner());
    const float Scale=FMath::Clamp(TracerLengthScale.GetValueOnGameThread(),.1f,5.f);
    const bool bPistol=bWorldGun?bWorldPistol:(bIndependentPistol||(Character&&Character->IsPistolWeapon()));
    if(bCapsule)return Scale*(bPistol?WeaponFX::CapsulePistolLengthCM:WeaponFX::CapsuleRifleLengthCM);
    return Scale*(bPistol?WeaponFX::TracerPistolLengthCM:WeaponFX::TracerRifleLengthCM);
}

float UFPSWeaponFXComponent::TracerMaxLengthCM(bool bCapsule) const
{
    const auto* Character=Cast<AFPSGAMECharacter>(GetOwner());
    const float Scale=FMath::Clamp(TracerLengthScale.GetValueOnGameThread(),.1f,5.f);
    const bool bPistol=bWorldGun?bWorldPistol:(bIndependentPistol||(Character&&Character->IsPistolWeapon()));
    if(bCapsule)return Scale*(bPistol?WeaponFX::CapsulePistolMaxCM:WeaponFX::CapsuleRifleMaxCM);
    return Scale*(bPistol?WeaponFX::TracerPistolMaxCM:WeaponFX::TracerRifleMaxCM);
}

void UFPSWeaponFXComponent::TickTracers(float DeltaTime)
{
    // Tracer streaks: every live round owns exactly one, refreshed in place by the
    // ballistics tick earlier this frame. A streak that was not refreshed belongs to a round
    // that ended (impacted or out of range): it keeps its last position, fades out over
    // fps.Tracer.LingerSeconds and is only then pooled again, so nothing piles up.
    for (FFPSWeaponFXTracer& T : Tracers)
    {
        if (!T.bActive) continue;
        if(T.bMountedRail)
        {
            if(T.LastUpdateFrame==GFrameCounter)continue;
            T.FlashAge+=DeltaTime;
            if(T.FlashAge>=M4EnergyAccelerator::RailTrailTotalDuration)
            {ReleaseTracer(T);++ExpiredTracerSegments;}
            else T.Material->SetScalarParameterValue(TEXT("TrailAge"),T.FlashAge);
            continue;
        }
        if(T.bRedRidgeBeam)
        {
            if(T.LastUpdateFrame!=GFrameCounter)T.FlashAge+=DeltaTime;
            const float BeamLifetime=T.bAmethystBeam?WeaponFX::AmethystLifetime:(T.bEMRailBeam?WeaponFX::EMRailLifetime:WeaponFX::RedRidgeLifetime);
            if(T.FlashAge>=BeamLifetime)
            {
                ReleaseTracer(T);
                ++ExpiredTracerSegments;
            }
            else WeaponFX::SetRedRidgeOpacity(T);
            continue;
        }
        // Launch and ballistic updates already placed the standard pulse on this frame.
        if(T.LastUpdateFrame==GFrameCounter && UsesCapsuleTracer(T))continue;
        // Hold and fade are separate phases, including the instantaneous branch.
        const float TrailLinger=T.bConverged&&TracerTrailOn.GetValueOnGameThread()!=0
            &&TracerTrailEmission.GetValueOnGameThread()>0.f
            ?FMath::Clamp(TracerTrailLingerSeconds.GetValueOnGameThread(),0.f,3.f)
                +FMath::Clamp(TracerTrailFadeSeconds.GetValueOnGameThread(),0.f,3.f):0.f;
        const float StreakHold=FMath::Max(TracerFadeTime(T),TrailLinger);
        if(T.ReplayRemainingCM>0.f && T.LastUpdateFrame!=GFrameCounter)
        {
            if(T.bTurretSlot&&!T.bConverged&&WorldViewCamera.IsValid())
            {
                const FVector FromEye=T.Head-WorldViewCamera->GetCameraLocation();
                if(FromEye.SizeSquared()>FMath::Square(20000.) && FVector::DotProduct(FromEye,T.Direction)>=0.)
                {ReleaseTracer(T);++ExpiredTracerSegments;continue;}
            }
            const bool bCapsule=UsesCapsuleTracer(T);
            const FVector PrevHead=T.Head;
            const float Step=FMath::Min(T.ReplayRemainingCM,T.ReplaySpeedCM*DeltaTime);
            T.Head+=T.Direction*Step;
            T.ReplayRemainingCM-=Step;
            if(T.ReplayRemainingCM<=0.f && !T.ReplayContactNormal.IsZero())FinishImpactReplay(T);
            T.TraveledCM+=Step;
            if(!T.bReplayWaterChecked)
                if(auto* RiverFX=GetWorld()?GetWorld()->GetSubsystem<URiverPilotFXSubsystem>():nullptr)
                    if(RiverFX->TryBulletCrossing(PrevHead,T.Head,T.ReplaySpeedCM))T.bReplayWaterChecked=true;
            T.Length=FMath::Min(T.TraveledCM,FMath::Clamp(Step,TracerBaseLengthCM(bCapsule),TracerMaxLengthCM(bCapsule)));
            T.LastUpdateFrame=GFrameCounter;
        }
        if (T.bFlash)
        {
            if((!UsesFineTracer(T) && !UsesCapsuleTracer(T)) || T.LastUpdateFrame!=GFrameCounter)T.FlashAge += DeltaTime;
            if (T.FlashAge >= FMath::Max(WeaponFX::TracerFlashSeconds,TrailLinger))
            { ReleaseTracer(T); ++ExpiredTracerSegments; continue; }
        }
        else if (T.LastUpdateFrame != GFrameCounter)
        {
            // A 350 m/s round crosses 20 m in about three frames at 60 fps, so a streak that
            // died with the round was almost invisible. It never moves again after this, so
            // holding it cannot smear (the material refuses TSR history).
            // On a hitch a complete flight can fit in the first update. Keep a
            // mounted pulse at the true contact for one more submitted frame
            // instead of retiring it before the render thread can catch up.
            const bool bShortFlight=T.bTurretSlot && T.LingerAge==0.f && T.LastUpdateFrame+1==GFrameCounter
                && UsesCapsuleTracer(T) && StreakHold>0.f && DeltaTime>=StreakHold;
            T.LingerAge+=bShortFlight?.5f*StreakHold:DeltaTime;
            if (T.LingerAge >= StreakHold)
            {
                // Total post-impact lifetime includes both hold and fade.
                if(T.bConverged&&TracerDiag.GetValueOnGameThread()!=0)
                    UE_LOG(LogTemp,Display,TEXT("TRACER_CONVERGED close round=%d held=%.2fs traveled=%.0fcm trail=%.0fcm"),
                        T.RoundId,T.LingerAge,T.TraveledCM,
                        T.TrailMesh&&T.TrailMesh->IsVisible()
                            ?T.TrailMesh->GetComponentScale().Z*(WeaponFX::TrailLocalFar-WeaponFX::TrailLocalNear):0.f);
                ReleaseTracer(T); ++ExpiredTracerSegments; continue;
            }
        }
        ApplyTracerTransform(T);
    }
}
