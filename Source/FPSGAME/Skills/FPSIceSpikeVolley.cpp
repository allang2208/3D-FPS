#include "FPSIceSpikeVolley.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "../Monsters/ShadowPlate.h"
#include "FPSFrostSurfaceMesh.h"
#include "../Combat/FPSAttackQuery.h"
#include "../Monsters/MonsterSpellAim.h"
#include "../Monsters/UnknownSpellCombat.h"
#include "../Characters/FPSComponentVisibility.h"
#include "../Combat/RangedAttackQuery.h"
#include "FPSIceWall.h"
#include "../Dungeons/WardBreakableGlass.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "FPSIceSpikeComponent.h"
#include "FPSFireballComponent.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "Components/StaticMeshComponent.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/LineBatchComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "FPSMagicPreview.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/PlayerController.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Perception/AISense_Hearing.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "HAL/IConsoleManager.h"
#include "Net/UnrealNetwork.h"
#include "NetCastUtils.h"

// Live tuning while the user dials the hover by eye; 0 / 1 are the values to bake.
static TAutoConsoleVariable<float> IceSpikeHoverDropCM(TEXT("fps.IceSpike.HoverDropCM"),0.f,
    TEXT("Extra downward offset of the hovered ice spike row, in cm."));
static TAutoConsoleVariable<float> IceSpikeDriftScale(TEXT("fps.IceSpike.DriftScale"),1.f,
    TEXT("Multiplier on the ice spike hover drift amplitude."));
static TAutoConsoleVariable<float> IceSpikeWingGap(TEXT("fps.IceSpike.WingGap"),1.4f,
    TEXT("Half width of the empty centre gap in slot units; .15 is the tightest useful gap."));
static TAutoConsoleVariable<float> IceSpikeSlotSpacing(TEXT("fps.IceSpike.SlotSpacing"),26.f,
    TEXT("Upper bound of the slot pitch in cm; the frame width still compresses it per count."));

namespace
{
UStaticMeshComponent* AddIceMesh(AActor* Owner,UStaticMesh* Mesh,UMaterialInterface* Material)
{
    auto* C=NewObject<UStaticMeshComponent>(Owner);Owner->AddInstanceComponent(C);C->SetupAttachment(Owner->GetRootComponent());
    C->SetStaticMesh(Mesh);C->SetMaterial(0,Material);C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    C->SetCanEverAffectNavigation(false);C->SetReceivesDecals(false);C->RegisterComponent();return C;
}
}
AFPSIceSpikeVolley::AFPSIceSpikeVolley()
{
    PrimaryActorTick.bCanEverTick=true;SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("VolleyRoot")));
    // 联机：服务端全量模拟，复制逐锥位置/方向/存活位；远端只摆表现壳。
    bReplicates=true;
}
void AFPSIceSpikeVolley::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AFPSIceSpikeVolley,NetShooter);
    DOREPLIFETIME(AFPSIceSpikeVolley,NetSource);
    DOREPLIFETIME(AFPSIceSpikeVolley,bNetFlying);
    DOREPLIFETIME(AFPSIceSpikeVolley,NetCount);
    DOREPLIFETIME(AFPSIceSpikeVolley,NetCastSpeed);
    DOREPLIFETIME(AFPSIceSpikeVolley,NetSpeed);
    DOREPLIFETIME(AFPSIceSpikeVolley,NetGravity);
    DOREPLIFETIME(AFPSIceSpikeVolley,NetRange);
    DOREPLIFETIME(AFPSIceSpikeVolley,NetHoverDuration);
    DOREPLIFETIME(AFPSIceSpikeVolley,bNetGlacialLanceCore);
    DOREPLIFETIME(AFPSIceSpikeVolley,NetLanceChargeSeconds);
    DOREPLIFETIME(AFPSIceSpikeVolley,NetLanceSpeed);
    DOREPLIFETIME(AFPSIceSpikeVolley,NetLanceMinRange);
    DOREPLIFETIME(AFPSIceSpikeVolley,NetLanceProgressByte);
    DOREPLIFETIME(AFPSIceSpikeVolley,bNetLanceFused);
    DOREPLIFETIME(AFPSIceSpikeVolley,NetPos);
    DOREPLIFETIME(AFPSIceSpikeVolley,NetDir);
    DOREPLIFETIME(AFPSIceSpikeVolley,NetAlive);
}
void AFPSIceSpikeVolley::SetGlacialLanceAssets(UNiagaraSystem* InwardMist,UMaterialInterface* ShockRingMat,USoundBase* MergeSound,USoundBase* LockSound)
{
    LanceInwardMistAsset=InwardMist;
    LanceShockRingMaterial=ShockRingMat;
    LanceMergeSound=MergeSound;
    LanceLockSound=LockSound;
}
void AFPSIceSpikeVolley::SetNetAimPreviewing(bool bActive)
{
    if(!HasAuthority()||bFlying||bFinished||!Cast.bGlacialLanceCore)return;
    bNetAimPreviewing=bActive;
}
void AFPSIceSpikeVolley::EnsureLanceVisuals()
{
    if(GetNetMode()==NM_DedicatedServer)return;
    if(!LanceShockRingMaterial)
        LanceShockRingMaterial=LoadObject<UMaterialInterface>(nullptr,FrostSurfaceMesh::ShockRingMaterialPath);
    if(!LanceInwardMistAsset)
        LanceInwardMistAsset=LoadObject<UNiagaraSystem>(nullptr,FrostSurfaceMesh::InwardMistPath);
    if(!LanceMergeSound)
        LanceMergeSound=LoadObject<USoundBase>(nullptr,TEXT("/Game/Skills/IceWall/BlockV1/S_IceWallCast.S_IceWallCast"));
    if(!LanceLockSound)
        LanceLockSound=LoadObject<USoundBase>(nullptr,TEXT("/Game/Skills/Blizzard/StormV2/S_BlizzardIceLanding.S_BlizzardIceLanding"));

    if(!LanceLight)
    {
        LanceLight=NewObject<UPointLightComponent>(this,TEXT("GlacialLanceLight"));
        AddInstanceComponent(LanceLight);
        LanceLight->SetupAttachment(GetRootComponent());
        LanceLight->SetLightColor(FLinearColor(.42f,.88f,1.f));
        LanceLight->SetIntensityUnits(ELightUnits::Lumens);
        LanceLight->SetUseInverseSquaredFalloff(true);
        LanceLight->SetSourceRadius(14.f);
        LanceLight->SetAttenuationRadius(340.f);
        LanceLight->SetCastShadows(false);
        LanceLight->SetIntensity(0.f);
        LanceLight->RegisterComponent();
        LanceLight->SetVisibility(false);
    }
    if(!LanceInwardMistFX&&LanceInwardMistAsset)
    {
        LanceInwardMistFX=NewObject<UNiagaraComponent>(this,TEXT("GlacialLanceInwardMist"));
        AddInstanceComponent(LanceInwardMistFX);
        LanceInwardMistFX->SetupAttachment(GetRootComponent());
        LanceInwardMistFX->SetAsset(LanceInwardMistAsset);
        LanceInwardMistFX->SetAutoActivate(false);
        LanceInwardMistFX->SetCastShadow(false);
        LanceInwardMistFX->RegisterComponent();
        LanceInwardMistFX->AddTickPrerequisiteActor(this);
        LanceInwardMistFX->SetVisibility(false);
    }
    if(LanceShockRingMaterial)
    {
        if(!LanceHaloA)
        {
            LanceHaloA=FrostSurfaceMesh::BuildLanceHaloRing(this,GetRootComponent(),LanceShockRingMaterial,LanceHaloAMID,11.f,44);
            if(LanceHaloA)LanceHaloA->SetVisibility(false);
            if(LanceHaloAMID){LanceHaloAMID->SetScalarParameterValue(TEXT("WaveProgress"),.35f);LanceHaloAMID->SetScalarParameterValue(TEXT("Intensity"),2.4f);LanceHaloAMID->SetScalarParameterValue(TEXT("Fade"),0.f);}
        }
        if(!LanceHaloB)
        {
            LanceHaloB=FrostSurfaceMesh::BuildLanceHaloRing(this,GetRootComponent(),LanceShockRingMaterial,LanceHaloBMID,9.f,44);
            if(LanceHaloB)LanceHaloB->SetVisibility(false);
            if(LanceHaloBMID){LanceHaloBMID->SetScalarParameterValue(TEXT("WaveProgress"),.52f);LanceHaloBMID->SetScalarParameterValue(TEXT("Intensity"),2.8f);LanceHaloBMID->SetScalarParameterValue(TEXT("Fade"),0.f);}
        }
        if(!LanceShockRing)
        {
            LanceShockRing=FrostSurfaceMesh::BuildShockRing(this,GetRootComponent(),GetActorLocation(),LanceShockRingMaterial,LanceShockRingMID,48);
            if(LanceShockRing)LanceShockRing->SetVisibility(false);
            if(LanceShockRingMID){LanceShockRingMID->SetScalarParameterValue(TEXT("WaveProgress"),0.f);LanceShockRingMID->SetScalarParameterValue(TEXT("Intensity"),3.2f);LanceShockRingMID->SetScalarParameterValue(TEXT("Fade"),0.f);}
        }
    }
}
void AFPSIceSpikeVolley::TriggerLanceFusionFX(const FVector& FocusPos,const FVector& ForwardDir)
{
    if(GetNetMode()==NM_DedicatedServer)return;
    EnsureLanceVisuals();
    bLanceFusionPresented=true;
    LanceFusionAge=0.f;
    LanceShockAge=0.f;
    if(LanceInwardMistFX&&LanceInwardMistFX->IsActive())
    {
        LanceInwardMistFX->SetVariableFloat(TEXT("User.Strength"),0.f);
        LanceInwardMistFX->Deactivate();
        LanceInwardMistFX->SetVisibility(false);
    }
    if(auto* Fluid=GetWorld()->GetSubsystem<UFluidPresentationSubsystem>())
        Fluid->EmitColdImpact(FocusPos,-ForwardDir);
    if(ImpactFX)
        UGameplayStatics::SpawnEmitterAtLocation(GetWorld(),ImpactFX,FocusPos,(-ForwardDir).Rotation(),FVector(.92f),true,EPSCPoolMethod::AutoRelease);
    const bool bLocal=Shooter.IsValid()&&Shooter->IsLocallyControlled();
    if(ImpactSound)
    {
        if(bLocal)UGameplayStatics::PlaySound2D(this,ImpactSound,.78f,1.38f);
        else ColdSteelSpatialAudio::PlayAtLocation(this, ImpactSound, FocusPos, EColdSteelAudioTier::SkillAndMagic, .68f, 1.38f);
    }
    if(LanceLockSound)
    {
        if(bLocal)UGameplayStatics::PlaySound2D(this,LanceLockSound,.38f,1.52f);
        else ColdSteelSpatialAudio::PlayAtLocation(this, LanceLockSound, FocusPos, EColdSteelAudioTier::SkillAndMagic, .34f, 1.52f);
    }
}
void AFPSIceSpikeVolley::AdvanceLanceCharge(float Delta,bool bHoldingPreview)
{
    if(!HasGlacialLanceCore()||bFlying||bNetFlying)return;
    const float TargetCharge=FMath::Max(.35f,Cast.bGlacialLanceCore?Cast.GlacialLanceChargeSeconds:NetLanceChargeSeconds);
    if(bLanceFused)
    {
        LanceChargeAge=TargetCharge;
        if(HasAuthority())NetLanceProgressByte=255;
        return;
    }
    if(bHoldingPreview)
    {
        if(LanceChargeAge<=0.f&&!bLanceMergeSoundPlayed&&GetNetMode()!=NM_DedicatedServer)
        {
            EnsureLanceVisuals();
            bLanceMergeSoundPlayed=true;
            if(LanceMergeSound)
            {
                if(Shooter.IsValid()&&Shooter->IsLocallyControlled())UGameplayStatics::PlaySound2D(this,LanceMergeSound,.42f,1.30f);
                else ColdSteelSpatialAudio::PlayAtLocation(this, LanceMergeSound, GetActorLocation(), EColdSteelAudioTier::SkillAndMagic, .36f, 1.30f);
            }
        }
        LanceChargeAge=FMath::Min(TargetCharge,LanceChargeAge+Delta);
        if(LanceChargeAge>=TargetCharge-UE_KINDA_SMALL_NUMBER)
        {
            bLanceFused=true;
            if(HasAuthority()){bNetLanceFused=1;NetLanceProgressByte=255;ForceNetUpdate();}
            FVector Focus=Flights.Num()>0?Flights[0].Position:GetActorLocation();
            FVector Dir=Shooter.IsValid()?Shooter->GetBaseAimRotation().Vector():FVector::ForwardVector;
            TriggerLanceFusionFX(Focus,Dir);
        }
    }
    else if(LanceChargeAge>0.f)
    {
        LanceChargeAge=FMath::Max(0.f,LanceChargeAge-Delta*2.8f);
        if(LanceChargeAge<=0.f)bLanceMergeSoundPlayed=false;
    }
    if(HasAuthority())
        NetLanceProgressByte=uint8(FMath::Clamp(FMath::RoundToInt((LanceChargeAge/TargetCharge)*255.f),0,255));
}
void AFPSIceSpikeVolley::UpdateLancePresentation(float Delta,const FVector& FocusPos,const FQuat& LanceQuat,float MergeAlpha,bool bInFlight)
{
    if(GetNetMode()==NM_DedicatedServer)return;
    const bool bAnyVisual=bLanceFused||bNetLanceFused!=0||MergeAlpha>0.01f||LanceShockAge>=0.f;
    if(!bAnyVisual)return;
    EnsureLanceVisuals();

    const FVector Forward=LanceQuat.GetForwardVector();
    const FVector Right=LanceQuat.GetRightVector();
    const FVector Up=LanceQuat.GetUpVector();
    const FQuat RingAlign=FRotationMatrix::MakeFromZ(Forward).ToQuat();

    if(LanceFusionAge>=0.f)LanceFusionAge+=Delta;
    if(LanceShockAge>=0.f)LanceShockAge+=Delta;
    LanceRollAngle=FMath::Fmod(LanceRollAngle+Delta*(bInFlight?720.f:bLanceFused?195.f:(90.f+240.f*MergeAlpha)),360.f);

    // 1. Inward-suction cryo mist during convergence before snap lock
    if(LanceInwardMistFX)
    {
        const bool bShowMist=!bInFlight&&!bLanceFused&&MergeAlpha>0.02f;
        if(bShowMist)
        {
            LanceInwardMistFX->SetWorldLocation(FocusPos);
            LanceInwardMistFX->SetVariablePosition(TEXT("User.Center"),FocusPos);
            LanceInwardMistFX->SetVariableFloat(TEXT("User.Progress"),MergeAlpha);
            LanceInwardMistFX->SetVariableFloat(TEXT("User.Strength"),FMath::Lerp(.45f,1.45f,MergeAlpha));
            LanceInwardMistFX->SetVariableFloat(TEXT("User.Radius"),FMath::Lerp(125.f,48.f,MergeAlpha));
            if(!LanceInwardMistFX->IsVisible())LanceInwardMistFX->SetVisibility(true);
            if(!LanceInwardMistFX->IsActive())LanceInwardMistFX->Activate(true);
        }
        else if(LanceInwardMistFX->IsActive()||LanceInwardMistFX->IsVisible())
        {
            LanceInwardMistFX->SetVariableFloat(TEXT("User.Strength"),0.f);
            LanceInwardMistFX->Deactivate();
            LanceInwardMistFX->SetVisibility(false);
        }
    }

    // 2. Twin counter-rotating crystalline halo rings around lance axis
    const float HaloFade=bInFlight?.92f:(bLanceFused?(.86f+.12f*FMath::Sin(Age*8.5f)):FMath::Clamp(MergeAlpha*1.25f,0.f,.85f));
    const float SnapPop=(bLanceFused&&LanceFusionAge>=0.f&&LanceFusionAge<.32f)
        ?(1.f+.38f*FMath::Exp(-LanceFusionAge*10.f)*FMath::Sin(LanceFusionAge*24.f)):1.f;
    if(LanceHaloA)
    {
        const float ScaleA=bInFlight?.16f:(bLanceFused?.15f*SnapPop:FMath::Lerp(.54f,.17f,MergeAlpha*MergeAlpha));
        const float ForwardOffA=bInFlight?20.f:(bLanceFused?18.f:FMath::Lerp(28.f,18.f,MergeAlpha));
        const FQuat SpinA=RingAlign*FQuat(FVector::UpVector,FMath::DegreesToRadians(LanceRollAngle*1.25f));
        LanceHaloA->SetWorldLocationAndRotation(FocusPos+Forward*ForwardOffA,SpinA);
        LanceHaloA->SetWorldScale3D(FVector(ScaleA,ScaleA,ScaleA*.85f));
        LanceHaloA->SetVisibility(HaloFade>.03f);
        if(LanceHaloAMID)
        {
            LanceHaloAMID->SetScalarParameterValue(TEXT("Fade"),HaloFade);
            LanceHaloAMID->SetScalarParameterValue(TEXT("Intensity"),bLanceFused?3.2f:2.1f);
        }
    }
    if(LanceHaloB)
    {
        const float ScaleB=bInFlight?.22f:(bLanceFused?.22f*SnapPop:FMath::Lerp(.42f,.23f,MergeAlpha*MergeAlpha));
        const float ForwardOffB=bInFlight?-10.f:(bLanceFused?-8.f:FMath::Lerp(-22.f,-8.f,MergeAlpha));
        const FQuat SpinB=RingAlign*FQuat(FVector::UpVector,FMath::DegreesToRadians(-LanceRollAngle*1.55f+45.f));
        LanceHaloB->SetWorldLocationAndRotation(FocusPos+Forward*ForwardOffB,SpinB);
        LanceHaloB->SetWorldScale3D(FVector(ScaleB,ScaleB,ScaleB*.85f));
        LanceHaloB->SetVisibility(HaloFade>.03f);
        if(LanceHaloBMID)
        {
            LanceHaloBMID->SetScalarParameterValue(TEXT("Fade"),HaloFade*.88f);
            LanceHaloBMID->SetScalarParameterValue(TEXT("Intensity"),bLanceFused?2.9f:1.8f);
        }
    }

    // 3. Expanding perpendicular cryo shockwave ring on fusion lock & launch recoil
    if(LanceShockRing)
    {
        constexpr float ShockDuration=.36f;
        const bool bShowShock=LanceShockAge>=0.f&&LanceShockAge<ShockDuration;
        if(bShowShock)
        {
            const float T=FMath::Clamp(LanceShockAge/ShockDuration,0.f,1.f);
            const float EaseOut=1.f-FMath::Pow(1.f-T,2.6f);
            const float RingScale=FMath::Lerp(.08f,.58f,EaseOut);
            const float RingFade=FMath::Sin(T*PI)*(1.f-T*.35f);
            LanceShockRing->SetWorldLocationAndRotation(FocusPos,RingAlign);
            LanceShockRing->SetWorldScale3D(FVector(RingScale,RingScale,RingScale*.38f));
            LanceShockRing->SetVisibility(true);
            if(LanceShockRingMID)
            {
                LanceShockRingMID->SetScalarParameterValue(TEXT("WaveProgress"),T);
                LanceShockRingMID->SetScalarParameterValue(TEXT("Fade"),RingFade);
                LanceShockRingMID->SetScalarParameterValue(TEXT("Intensity"),3.4f);
            }
        }
        else if(LanceShockRing->IsVisible())
        {
            LanceShockRing->SetVisibility(false);
        }
    }

    // 4. Sculpted 3-piece Glacial Lance silhouette (main spear + twin angled rear stabilizer fins)
    if(bLanceFused&&Cores.Num()>0&&Cores[0])
    {
        const float Breathe=bInFlight?1.f:(1.f+.025f*FMath::Sin(Age*9.5f));
        const float Pop=(LanceFusionAge>=0.f&&LanceFusionAge<.30f)
            ?(1.f+.28f*FMath::Exp(-LanceFusionAge*11.f)*FMath::Sin(LanceFusionAge*26.f)):1.f;
        const FQuat MainQuat=LanceQuat*FQuat(FVector::ForwardVector,FMath::DegreesToRadians(LanceRollAngle));
        Cores[0]->SetWorldLocationAndRotation(FocusPos,MainQuat);
        Cores[0]->SetWorldScale3D(FVector(2.30f,1.68f,1.68f)*Breathe*Pop);
        FPSComponentVisibility::SetVisibilityTree(Cores[0],Flights.Num()>0&&Flights[0].bActive);
        for(int32 I=1;I<Cores.Num();++I)
        {
            if(!Cores[I])continue;
            if(I<=2&&Flights.Num()>0&&Flights[0].bActive)
            {
                const float Side=(I==1?-1.f:1.f);
                const float FinAngle=FMath::DegreesToRadians(LanceRollAngle+(I==1?0.f:180.f));
                const FVector Radial=(Right*FMath::Cos(FinAngle)+Up*FMath::Sin(FinAngle));
                const FVector FinPos=FocusPos-Forward*20.f+Radial*10.5f;
                const FVector FinDir=(Forward*1.f-Radial*.22f).GetSafeNormal();
                FRotator FinRot=FinDir.Rotation();FinRot.Roll+=Side*65.f+LanceRollAngle;
                Cores[I]->SetWorldLocationAndRotation(FinPos,FinRot);
                Cores[I]->SetWorldScale3D(FVector(.95f,.72f,.72f)*Breathe*Pop);
                FPSComponentVisibility::SetVisibilityTree(Cores[I],true);
            }
            else
            {
                FPSComponentVisibility::SetVisibilityTree(Cores[I],false);
            }
        }
    }

    // 5. Dynamic glacial-cyan point light with bright fusion snap flash
    if(LanceLight)
    {
        const float Flash=(LanceFusionAge>=0.f&&LanceFusionAge<.35f)?11500.f*FMath::Exp(-LanceFusionAge*11.f):0.f;
        const float Steady=bInFlight?5200.f:(bLanceFused?4200.f:(3200.f*MergeAlpha*MergeAlpha));
        const float TotalLumens=Steady+Flash;
        LanceLight->SetWorldLocation(FocusPos);
        LanceLight->SetIntensity(TotalLumens);
        LanceLight->SetVisibility(TotalLumens>15.f);
    }
}
void AFPSIceSpikeVolley::EmitPierceBurst(const FVector& Position,const FVector& Normal,bool bGlacialLance)
{
    if(GetNetMode()==NM_DedicatedServer)return;
    if(auto* Fluid=GetWorld()->GetSubsystem<UFluidPresentationSubsystem>())Fluid->EmitColdImpact(Position,Normal);
    if(ImpactFX)UGameplayStatics::SpawnEmitterAtLocation(GetWorld(),ImpactFX,Position,Normal.Rotation(),FVector(bGlacialLance?1.15f:.72f),true,EPSCPoolMethod::AutoRelease);
    if(ShardMesh&&IceMaterial)if(auto* F=GetWorld()->SpawnActor<AFPSIceSpikeFragments>(Position,FRotator::ZeroRotator))F->Setup(ShardMesh,IceMaterial,Normal);
    const double Now=GetWorld()->GetTimeSeconds();
    if(ImpactSound&&Now-LastSound>=.06){ColdSteelSpatialAudio::PlayAtLocation(this, ImpactSound, Position, EColdSteelAudioTier::SkillAndMagic, bGlacialLance?.85f:.65f, FMath::FRandRange(bGlacialLance?1.12f:.94f,bGlacialLance?1.26f:1.06f));LastSound=Now;}
}
void AFPSIceSpikeVolley::OnRep_LanceFused()
{
    if(bNetLanceFused!=0&&!bLanceFused)
    {
        bLanceFused=true;
        if(!bLanceFusionPresented&&Flights.Num()>0)
        {
            const FVector Dir=Flights[0].Direction.IsNearlyZero()?FVector::ForwardVector:Flights[0].Direction;
            TriggerLanceFusionFX(Flights[0].Position,Dir);
        }
    }
}
void AFPSIceSpikeVolley::Prepare(UFPSIceSpikeComponent* InSource,APawn* InShooter,const FIceSpikeCast& Snapshot,const TArray<TObjectPtr<UStaticMesh>>& Spikes,UStaticMesh* Shard,UMaterialInterface* Material,UMaterialInterface* ShellMaterial,UParticleSystem* FX,USoundBase* Sound,UNiagaraSystem* Motes,UNiagaraSystem* ColdMist)
{
    Source=InSource;Shooter=InShooter;Cast=Snapshot;ShardMesh=Shard;IceMaterial=Material;ImpactFX=FX;ImpactSound=Sound;
    // 联机：服务端把表现所需的最小口径写进复制态——远端副本据此自建壳。
    NetShooter=InShooter;NetSource=InSource;NetCount=Snapshot.Count;
    NetCastSpeed=Snapshot.CastSpeed;NetSpeed=Snapshot.Speed;NetGravity=Snapshot.Gravity;NetRange=Snapshot.Range;NetHoverDuration=Snapshot.HoverDuration;
    bNetGlacialLanceCore=Snapshot.bGlacialLanceCore?1:0;
    NetLanceChargeSeconds=Snapshot.GlacialLanceChargeSeconds;
    NetLanceSpeed=Snapshot.GlacialLanceSpeed;
    NetLanceMinRange=Snapshot.GlacialLanceMinRange;
    for(int32 I=0;I<Snapshot.Count&&I<32;++I)NetAlive|=1u<<I;
    AddTickPrerequisiteActor(InShooter);AddTickPrerequisiteComponent(InSource);
    if(auto* Hands=InShooter->FindComponentByClass<UFPSFireballComponent>())AddTickPrerequisiteComponent(Hands);
    Flights.SetNum(Cast.Count);
    for(int32 I=0;I<Cast.Count;++I)
    {
        // Randomise each spike once; continuous noise supplies smooth, frame-independent drift.
        Flights[I].HoverNoiseSeed=FVector2D(FMath::FRandRange(0.f,512.f),FMath::FRandRange(0.f,512.f));
        Flights[I].HoverNoiseRate=FVector2D(FMath::FRandRange(.22f,.36f),FMath::FRandRange(.18f,.30f));
        auto* Spike=Spikes[I%Spikes.Num()].Get();
        auto* Core=AddIceMesh(this,Spike,ShellMaterial);Core->SetCastShadow(false);Cores.Add(Core);
        auto* Heart=AddIceMesh(this,Spike,Material);Heart->AttachToComponent(Core,FAttachmentTransformRules::KeepRelativeTransform);
        Heart->SetRelativeScale3D(FVector(.965f,.78f,.78f));Heart->SetCastShadow(false);Hearts.Add(Heart);
        auto* Trail=NewObject<UNiagaraComponent>(this);AddInstanceComponent(Trail);Trail->SetupAttachment(GetRootComponent());Trail->SetAsset(Motes);Trail->SetAutoActivate(false);Trail->SetCastShadow(false);Trail->RegisterComponent();Trail->AddTickPrerequisiteActor(this);Trails.Add(Trail);
        auto* VaporHost=GetWorld()->SpawnActor<AActor>(GetActorLocation(),FRotator::ZeroRotator);
        auto* Vapor=NewObject<UNiagaraComponent>(VaporHost);VaporHost->AddInstanceComponent(Vapor);VaporHost->SetRootComponent(Vapor);
        Vapor->SetAsset(ColdMist);Vapor->SetAutoActivate(false);Vapor->SetCastShadow(false);Vapor->RegisterComponent();
        Vapor->AddTickPrerequisiteActor(this);Vapors.Add(Vapor);VaporHosts.Add(VaporHost);
    }
    UpdateHover();
    for(const auto& Vapor:Vapors)Vapor->Activate(true);
    for(const auto& Trail:Trails)Trail->Activate(true);
}
void AFPSIceSpikeVolley::UpdateVapor(int32 Index,const FVector& Previous,float Strength)
{
    auto* Vapor=Vapors[Index].Get();auto* Core=Cores[Index].Get();
    Vapor->SetWorldLocation(Flights[Index].Position);
    Vapor->SetVariablePosition(TEXT("User.PreviousPosition"),Previous);
    Vapor->SetVariablePosition(TEXT("User.CurrentPosition"),Flights[Index].Position);
    Vapor->SetVariableVec3(TEXT("User.FlightDirection"),Core->GetForwardVector());
    Vapor->SetVariableVec3(TEXT("User.Side"),Core->GetRightVector());
    Vapor->SetVariableVec3(TEXT("User.Up"),Core->GetUpVector());
    Vapor->SetVariableFloat(TEXT("User.Flight"),bFlying?1.f:0.f);
    Vapor->SetVariableFloat(TEXT("User.Strength"),Strength);
    if(Age>=Flights[Index].NextFluidEnvironment)
    {
        if(auto* Fluid=GetWorld()->GetSubsystem<UFluidPresentationSubsystem>())
        {
            const int32 Wanted=bFlying?8:2;
            const int32 Granted=Fluid->AllocateDetail(Flights[Index].Position,Wanted,false);
            Vapor->SetVariableFloat(TEXT("User.DetailReduction"),1.f-float(Granted)/Wanted);
            Vapor->SetVariableVec3(TEXT("User.Wind"),Fluid->WindAt(Flights[Index].Position)*.25f);
        }
        Flights[Index].NextFluidEnvironment=Age+.10f;
    }
    Vapor->SetVariableFloat(TEXT("User.ReleasePulse"),bFlying?FMath::Clamp(1.f-FlightAge/.16f,0.f,1.f):0.f);
    auto* Trail=Trails[Index].Get();Trail->SetWorldLocation(Flights[Index].Position);
    Trail->SetVariablePosition(TEXT("User.PreviousPosition"),Previous);Trail->SetVariablePosition(TEXT("User.CurrentPosition"),Flights[Index].Position);
    Trail->SetVariableVec3(TEXT("User.FlightDirection"),Core->GetForwardVector());
    Trail->SetVariableVec3(TEXT("User.Side"),Core->GetRightVector());Trail->SetVariableVec3(TEXT("User.Up"),Core->GetUpVector());
    Trail->SetVariableFloat(TEXT("User.Flight"),bFlying?1.f:0.f);Trail->SetVariableFloat(TEXT("User.Strength"),Strength);
}
int32 AFPSIceSpikeVolley::RemainingCount() const
{int32 Count=0;for(const auto& F:Flights)if(F.bActive)++Count;return Count;}
void AFPSIceSpikeVolley::UpdateHover()
{
    if(!Shooter.IsValid())return;
    const auto* Camera=Shooter->FindComponentByClass<UCameraComponent>();
    const FVector Eye=Camera?Camera->GetComponentLocation():Shooter->GetPawnViewLocation();
    const FRotator ViewRotation=Camera?Camera->GetComponentRotation():Shooter->GetViewRotation();
    const FRotationMatrix ViewBasis(ViewRotation);
    const FVector Forward=ViewBasis.GetUnitAxis(EAxis::X),Right=ViewBasis.GetUnitAxis(EAxis::Y),Up=ViewBasis.GetUnitAxis(EAxis::Z);
    // The player camera maintains vertical FOV, using its configured aspect to store horizontal FOV.
    const float TanVertical=Camera?FMath::Tan(FMath::DegreesToRadians(Camera->FieldOfView*.5f))/FMath::Max(.1f,Camera->AspectRatio):FMath::Tan(FMath::DegreesToRadians(37.5f));
    float ViewAspect=Camera?Camera->AspectRatio:16.f/9.f;
    if(const auto* PC=::Cast<APlayerController>(Shooter->GetController()))
    {
        int32 Width=0,Height=0;PC->GetViewportSize(Width,Height);
        if(Width>0&&Height>0)ViewAspect=float(Width)/Height;
    }
    // SM_IceSpike_01..03 are a 54 cm shard along local +X with a 12.2 x 11.0 cm
    // cross-section (engine-authoring.json extent 27 / 6.1 / 5.49). The tip points
    // away from the camera, so the thick base is the nearest and largest silhouette.
    constexpr float MeshHalfLength=27.f,MeshMaxRadius=6.1f;
    // Deeper than the first pass: at 44 cm the base disc alone covered more than half
    // the vertical view, so only the pointed tip could ever reach the frame. Placing
    // the row further out fits the whole 54 cm shard inside the top band instead of
    // having the upper frustum edge cut it ahead of its centre.
    constexpr float ForwardDistance=72.f;
    const float BaseDepth=ForwardDistance-MeshHalfLength;
    // Height of the upper frustum edge at the base's own depth, minus the base radius:
    // the highest point that still keeps the complete shard on screen.
    const float VisibleHeight=BaseDepth*TanVertical-MeshMaxRadius;
    // .8 rather than .72: the melee sword sweeps the right side of the frame, so the wings
    // are allowed to use more of the width before the frame cap compresses them.
    const float HalfRowWidth=ForwardDistance*TanVertical*ViewAspect*.8f;
    // The melee weapon sweeps through the middle of the view, so the row keeps the aim
    // axis clear and fills a left and a right wing instead. Both wings share one slot
    // ladder, so a level-up shard always lands one step further out and same-wing
    // neighbours stay two steps apart - a new count never crowds an existing shard.
    const float GapUnits=FMath::Max(.15f,IceSpikeWingGap.GetValueOnGameThread());
    const float LadderTop=GapUnits+FMath::Max(0,(Flights.Num()-1)/2);
    const float PitchCap=FMath::Max(6.f,IceSpikeSlotSpacing.GetValueOnGameThread());
    const float Spacing=FMath::Min(PitchCap,HalfRowWidth/LadderTop);
    const float WingGap=GapUnits*Spacing;
    const float DriftScale=FMath::Max(0.f,IceSpikeDriftScale.GetValueOnGameThread());
    const float SideDrift=FMath::Min(7.f,Spacing*.34f)*DriftScale;
    // Leaning on a bigger bob must not push the base out of frame, so the amplitude
    // comes off the height: the shard stays whole even at the top of the drift.
    const float VerticalDrift=FMath::Min(5.5f,VisibleHeight*.24f)*DriftScale;
    const float OverheadHeight=FMath::Max(4.f,VisibleHeight-VerticalDrift-IceSpikeHoverDropCM.GetValueOnGameThread());
    float Grow=FMath::Clamp(Age*Cast.CastSpeed/.95f,0.f,1.f);Grow=Grow*Grow*(3-2*Grow);
    const float TargetCharge=FMath::Max(.35f,Cast.bGlacialLanceCore?Cast.GlacialLanceChargeSeconds:NetLanceChargeSeconds);
    const float MergeAlpha=bLanceFused?1.f:FMath::Clamp(LanceChargeAge/TargetCharge,0.f,1.f);
    const float Pull=MergeAlpha*MergeAlpha*(3.f-2.f*MergeAlpha);
    const float RadialScale=FMath::Pow(1.f-Pull,1.35f);
    const float VortexAngle=Pull*Pull*2.f*PI*1.45f;
    const FVector FocusCenter=Eye+Forward*(ForwardDistance+6.f)+Up*(OverheadHeight-3.5f);
    const FQuat FocusQuat=ViewRotation.Quaternion();

    for(int32 I=0;I<Flights.Num();++I)
    {
        // Even indices take the left wing, so an odd count keeps its extra shard away
        // from the right-handed melee weapon.
        const float Slot=(I%2==0?-1.f:1.f)*(WingGap+float(I/2)*Spacing);
        const auto& Flight=Flights[I];
        const float DriftX=FMath::PerlinNoise1D(Flight.HoverNoiseSeed.X+Age*Flight.HoverNoiseRate.X)*SideDrift*Grow;
        const float DriftY=FMath::PerlinNoise1D(Flight.HoverNoiseSeed.Y+Age*Flight.HoverNoiseRate.Y)*VerticalDrift*Grow;
        FVector Desired;
        if(bLanceFused)
        {
            Desired=FocusCenter;
        }
        else if(Pull>UE_KINDA_SMALL_NUMBER)
        {
            const float LocalX=(Slot+DriftX)*RadialScale;
            const float LocalY=(DriftY+3.5f*(1.f-Pull))*RadialScale;
            const float CosV=FMath::Cos(VortexAngle),SinV=FMath::Sin(VortexAngle);
            const float RotX=LocalX*CosV-LocalY*SinV;
            const float RotY=LocalX*SinV+LocalY*CosV;
            const float FunnelFwd=10.f*FMath::Sin(Pull*PI);
            Desired=FMath::Lerp(Eye+Forward*ForwardDistance+Up*OverheadHeight,FocusCenter,Pull)+Forward*FunnelFwd+Right*RotX+Up*RotY;
        }
        else
        {
            Desired=Eye+Forward*ForwardDistance+Right*(Slot+DriftX)+Up*(OverheadHeight+DriftY);
        }
        const FVector Previous=Age==0?Desired:Flights[I].Position;
        Flights[I].Position=Desired;
        Flights[I].Direction=Forward;
        auto* Core=Cores[I].Get();
        if(!bLanceFused)
        {
            Core->SetWorldLocation(Desired,false,nullptr,ETeleportType::TeleportPhysics);
            FRotator Facing=ViewRotation;
            if(Pull>UE_KINDA_SMALL_NUMBER)
            {
                const FVector AimTarget=FocusCenter+Forward*68.f;
                const FVector ToTip=(AimTarget-Desired).GetSafeNormal();
                Facing=FMath::Lerp(ViewRotation,ToTip.Rotation(),Pull*.78f);
            }
            Facing.Roll+=I*113.f+Pull*380.f;
            Core->SetWorldRotation(Facing);
            float Scale=FMath::Max(.01f,Grow);
            if(Pull>.01f)
            {
                if(I==0)Scale*=FMath::Lerp(1.f,1.72f,Pull*Pull);
                else if(I<=2)Scale*=FMath::Lerp(1.f,.85f,Pull);
                else Scale*=FMath::Clamp(1.f-FMath::Max(0.f,(Pull-.55f)/.45f),.05f,1.f);
            }
            Core->SetWorldScale3D(FVector::OneVector*Scale);
            FPSComponentVisibility::SetVisibilityTree(Core,true);
        }
        const float VaporStrength=bLanceFused?(I==0?1.75f:0.f):(Core->IsVisible()?Grow*(1.f+.75f*Pull):0.f);
        UpdateVapor(I,Previous,VaporStrength);
    }
    if(bLanceFused||MergeAlpha>0.01f||LanceShockAge>=0.f)
    {
        UpdateLancePresentation(GetWorld()?GetWorld()->GetDeltaSeconds():0.f,FocusCenter,FocusQuat,MergeAlpha,false);
    }
}
void AFPSIceSpikeVolley::SetAimPreviewActive(bool bActive)
{
    bAimPreview=bActive;
    bPreviewLaunchLocked=false;
    if(bActive)PreviewPoints.Reset();
    // Lines carry a short lifetime, so stopping the refresh is enough to clear the preview.
    if(!bActive)FPSMagicPreview::Clear(AimPreviewLines);
}

void AFPSIceSpikeVolley::CommitAimPreview()
{
    if(!bAimPreview||bFlying||bFinished||!Shooter.IsValid())return;
    if(PreviewPoints.IsEmpty())RefreshAimPreview();
    SetAimPreviewActive(false);
    bPreviewLaunchLocked=true;
}

FVector AFPSIceSpikeVolley::CommittedAimPoint(APawn* FallbackPawn)
{
    if(bPreviewLaunchLocked)
    {
        const FVector Locked=PreviewAimPoint;
        bPreviewLaunchLocked=false;
        return Locked;
    }
    return FPSMagicPreview::AimPoint(Shooter.IsValid()?Shooter.Get():FallbackPawn,this);
}

void AFPSIceSpikeVolley::RefreshAimPreview()
{
    if(!Shooter.IsValid())return;
    // One frame of segments only: drop the previous frame so panning the view cannot smear
    // the shard lines across the screen.
    FPSMagicPreview::BeginRefresh(AimPreviewLines,this);
    const FVector AimPoint=FPSMagicPreview::AimPoint(Shooter.Get(),this);
    PreviewAimPoint=AimPoint;
    if(bLanceFused&&Flights.Num()>0)
    {
        auto& F=Flights[0];
        const float LanceSpeed=Cast.bGlacialLanceCore?Cast.GlacialLanceSpeed:NetLanceSpeed;
        const float LanceRange=FMath::Max(Cast.Range,Cast.bGlacialLanceCore?Cast.GlacialLanceMinRange:NetLanceMinRange);
        F.LaunchPosition=F.Position;
        F.LaunchVelocity=FPSMagicPreview::LaunchVelocity(F.Position,AimPoint,LanceSpeed,Shooter->GetActorForwardVector());
        F.Remaining=LanceRange;
        F.bAimEndpoint=false;
        FPSMagicPreview::SamplePath(Shooter.Get(),this,F.LaunchPosition,F.LaunchVelocity,0.f,
            F.Remaining,24.f,PreviewPoints,true,0.f,true);
        const FLinearColor GlacialCyan(.32f,.92f,1.f,1.f);
        FPSMagicPreview::DrawPath(AimPreviewLines,PreviewPoints,2.6f,.55f,true,&GlacialCyan);
        return;
    }
    const float TargetCharge=FMath::Max(.35f,Cast.bGlacialLanceCore?Cast.GlacialLanceChargeSeconds:NetLanceChargeSeconds);
    const float MergeAlpha=HasGlacialLanceCore()?FMath::Clamp(LanceChargeAge/TargetCharge,0.f,1.f):0.f;
    const FLinearColor PreviewTint=FMath::Lerp(FPSMagicPreview::LineColor(),FLinearColor(.32f,.92f,1.f,1.f),MergeAlpha*MergeAlpha);
    const FLinearColor* TintPtr=MergeAlpha>.02f?&PreviewTint:nullptr;
    const float LineWidth=FMath::Lerp(FPSMagicPreview::LineThickness,2.2f,MergeAlpha);
    for(FFlight& F:Flights)
    {
        if(!F.bActive)continue;
        // Same arc Launch() builds: from this shard's hover offset to the shared aim point, then
        // dropping under the cast's gravity.
        const FVector ToAim=AimPoint-F.Position;
        F.LaunchPosition=F.Position;
        F.LaunchVelocity=FPSMagicPreview::LaunchVelocity(F.Position,AimPoint,Cast.Speed,Shooter->GetActorForwardVector());
        F.Remaining=FMath::Min(float(ToAim.Size()),Cast.Range);
        F.bAimEndpoint=ToAim.Size()<Cast.Range;
        // Shared prediction: an already dead body is passed through, walls and living enemies stop it.
        FPSMagicPreview::SamplePath(Shooter.Get(),this,F.LaunchPosition,F.LaunchVelocity,Cast.Gravity,
            F.Remaining,18.f,PreviewPoints);
        FPSMagicPreview::DrawPath(AimPreviewLines,PreviewPoints,LineWidth,MergeAlpha*.25f,false,TintPtr);
    }
}

void AFPSIceSpikeVolley::LaunchAt(const FVector& AimPoint, const APawn* LeadTarget, bool bRequestLanceFusion)
{
    if(bFinished||bFlying||!Shooter.IsValid())return;
    if(bRequestLanceFusion&&Cast.bGlacialLanceCore&&(bLanceFused||LanceChargeAge>=Cast.GlacialLanceChargeSeconds-.25f))
    {
        bLanceFused=true;
        bNetLanceFused=1;
        NetLanceProgressByte=255;
    }
    PreviewAimPoint=AimPoint;bPreviewLaunchLocked=true;LaunchFromHover(LeadTarget);
}
void AFPSIceSpikeVolley::Launch()
{
    LaunchFromHover(nullptr);
}
void AFPSIceSpikeVolley::LaunchFromHover(const APawn* LeadTarget)
{
    if(bFinished||bFlying||!Shooter.IsValid())return;
    bNetFlying=true; // 先于弹道写入复制，远端第一时间进入飞行表现
    // The contact callback runs ahead of the volley tick: use this frame's
    // followed positions, not the previous frame or the key-release origins.
    UpdateHover();
    const bool bUsePreview=bPreviewLaunchLocked;
    const FVector AimPoint=bUsePreview?PreviewAimPoint:FPSMagicPreview::AimPoint(Shooter.Get(),this);
    SetAimPreviewActive(false);
    StarMarrow::CaptureSpell(Shooter.Get(),Cast.StarMarrow);
    bFlying=true;FlightAge=0;
    if(bLanceFused&&Flights.Num()>0)
    {
        bNetLanceFused=1;
        LanceShockAge=0.f;
        const float LanceSpeed=Cast.GlacialLanceSpeed;
        const float LanceRange=FMath::Max(Cast.Range,Cast.GlacialLanceMinRange);
        auto& F=Flights[0];
        F.bActive=true;
        F.bAimEndpoint=false;
        F.InterceptSeconds=0.f;
        F.Remaining=LanceRange;
        F.LaunchPosition=F.Position;
        F.LaunchVelocity=FPSMagicPreview::LaunchVelocity(F.Position,AimPoint,LanceSpeed,Shooter->GetActorForwardVector());
        F.Direction=F.LaunchVelocity.GetSafeNormal();
        for(int32 I=1;I<Flights.Num();++I)
        {
            Flights[I].bActive=false;
            if(I<Trails.Num()&&Trails[I])Trails[I]->Deactivate();
            if(I<Vapors.Num()&&Vapors[I])Vapors[I]->SetVariableFloat(TEXT("User.Strength"),0.f);
            if(I<VaporHosts.Num()&&VaporHosts[I].IsValid())VaporHosts[I]->SetLifeSpan(.5f);
        }
        auto* Trail=Trails[0].Get();
        Trail->SetWorldLocation(F.Position);Trail->SetVariablePosition(TEXT("User.PreviousPosition"),F.Position);Trail->SetVariablePosition(TEXT("User.CurrentPosition"),F.Position);
        Trail->SetVariableVec3(TEXT("User.FlightDirection"),F.Direction);Trail->SetVariableFloat(TEXT("User.FlightSpeed"),LanceSpeed);
        UpdateVapor(0,F.Position,1.85f);
        UpdateLancePresentation(0.f,F.Position,F.Direction.Rotation().Quaternion(),1.f,true);
        if(GetNetMode()!=NM_DedicatedServer)
        {
            EnsureLanceVisuals();
            if(LanceMergeSound)
            {
                if(Shooter->IsLocallyControlled())UGameplayStatics::PlaySound2D(this,LanceMergeSound,.56f,1.58f);
                else ColdSteelSpatialAudio::PlayAtLocation(this, LanceMergeSound, F.Position, EColdSteelAudioTier::SkillAndMagic, .50f, 1.58f);
            }
        }
        ForceNetUpdate();
        return;
    }
    for(int32 I=0;I<Flights.Num();++I)
    {
        auto& F=Flights[I];
        const FVector ShardAim = LeadTarget
            ? MonsterSpellAim::LaunchAim(Shooter.Get(), LeadTarget, F.Position, AimPoint, Cast.Speed, Cast.Range, Cast.Gravity)
            : AimPoint;
        const float ToAimDistance=FVector::Distance(ShardAim,F.Position);
        F.bAimEndpoint=ToAimDistance<Cast.Range;
        // The compensated direction is speed * intercept time. Shatter at that
        // time on the actual falling arc, still respecting collision and max range.
        F.InterceptSeconds = LeadTarget && Cast.Speed>0.f && ToAimDistance>UE_KINDA_SMALL_NUMBER && F.bAimEndpoint
            ? ToAimDistance/Cast.Speed : 0.f;
        F.Remaining = F.InterceptSeconds>0.f ? Cast.Range : FMath::Min(ToAimDistance,Cast.Range);
        F.LaunchPosition=F.Position;
        F.LaunchVelocity=FPSMagicPreview::LaunchVelocity(F.Position,ShardAim,Cast.Speed,Shooter->GetActorForwardVector());
        F.Direction=F.LaunchVelocity.GetSafeNormal();
        FRotator Facing=F.Direction.Rotation();Facing.Roll=I*113.f;
        Cores[I]->SetWorldLocation(F.Position);Cores[I]->SetWorldRotation(Facing);Cores[I]->SetWorldScale3D(FVector::OneVector);Cores[I]->SetVisibility(true,true);
        auto* Trail=Trails[I].Get();Trail->SetWorldLocation(F.Position);Trail->SetVariablePosition(TEXT("User.PreviousPosition"),F.Position);Trail->SetVariablePosition(TEXT("User.CurrentPosition"),F.Position);
        Trail->SetVariableVec3(TEXT("User.FlightDirection"),F.Direction);Trail->SetVariableFloat(TEXT("User.FlightSpeed"),Cast.Speed);
        UpdateVapor(I,F.Position,1.f);
    }
}
void AFPSIceSpikeVolley::Tick(float Delta)
{
    Super::Tick(Delta);
    // 远端副本：不跑弹道/伤害，复制字段驱动表现壳（位置→网格、存活位→碎裂 FX）。
    if(!HasAuthority())
    {
        ResolveNetInit();
        if(bNetInit)NetPresent(Delta);
        return;
    }
    if(bFinished)return;
    if(!Shooter.IsValid()||!Source.IsValid()){Destroy();return;}
    if(auto* H=Shooter->FindComponentByClass<UFPSCombatHealthComponent>();H&&H->IsDead()){Destroy();return;}
    Age+=Delta;
    if(!bFlying)
    {
        if(Age>=Cast.HoverDuration){Destroy();return;}
        AdvanceLanceCharge(Delta,bAimPreview||bNetAimPreviewing);
        UpdateHover();
        if(bAimPreview)RefreshAimPreview();
        // 悬停位置也走复制——远端能看到凝聚在施法者眼前的锥列。
        SyncNetFlights();
        return;
    }
    FlightAge+=Delta;
    auto* M=NetCast::AuthorityModel(Shooter.Get(),GetGameInstance());
    const FVector Gravity(0,0,bLanceFused?0.f:-Cast.Gravity);
    const float SweepRadius=bLanceFused?24.f:18.f;
    for(int32 I=0;I<Flights.Num();++I)
    {
        auto& F=Flights[I];if(!F.bActive)continue;
        const FVector Previous=F.Position;
        // Ballistic step: the analytic position comes from the shared launch state, so the drop is
        // frame-rate independent and the preview line reproduces exactly this arc.
        const float SampleTime=F.InterceptSeconds>0.f?FMath::Min(FlightAge,F.InterceptSeconds):FlightAge;
        const FVector Next=FPSMagicPreview::LimitStep(Previous,
            F.LaunchPosition+F.LaunchVelocity*SampleTime+.5f*Gravity*SampleTime*SampleTime,F.Remaining);
        const float Step=FVector::Distance(Previous,Next);const FVector End=Next;
        F.Direction=(F.LaunchVelocity+Gravity*SampleTime).GetSafeNormal(UE_SMALL_NUMBER,FVector::ForwardVector);
        Trails[I]->SetVariablePosition(TEXT("User.PreviousPosition"),F.Position);
        FFPSAttackQuery Query(SCENE_QUERY_STAT(IceSpikeFlight),false,Shooter.Get());Query.AddIgnoredActor(this);
        for(const auto& PrevHit:F.HitTargets)if(AActor* PrevActor=PrevHit.Get())Query.AddIgnoredActor(PrevActor);
        FHitResult Hit;
        auto TraceSpike=[&](const FVector& To)
        {
            return UnknownSpell::IsCaster(Shooter.Get())?
                RangedAttackQuery::TraceToPlayer(GetWorld(),Shooter.Get(),Hit,F.Position,To,SweepRadius,Query):
                RangedAttackQuery::SweepSingle(GetWorld(),Shooter.Get(),Hit,F.Position,To,FQuat::Identity,ECC_Visibility,FCollisionShape::MakeSphere(SweepRadius),Query);
        };
        bool bTerminated=false;
        FHitResult TerminalHit;
        for(int32 Pass=0;Pass<12;++Pass)
        {
            if(!TraceSpike(End))break;
            AActor* Target=Hit.GetActor();
            const auto* Blocking=IsValid(Target)?Target->FindComponentByClass<UMonsterCombatComponent>():nullptr;
            if(Blocking&&Blocking->IsDead()){Query.AddIgnoredActor(Target);continue;}
            if(ShadowPlate::Intercept(Hit,Shooter.Get(),F.Direction,
                Cast.Damage*(bLanceFused?float(Cast.Count)*Cast.GlacialLanceDamageMultiplier:1.f),
                ShadowPlate::EKind::Ice,bLanceFused?Cast.GlacialLanceSpeed:Cast.Speed))
            {
                TerminalHit=Hit;bTerminated=true;break;
            }
            UWardBreakableGlass::BreakHit(Hit,F.Direction);
            if(::Cast<AFPSIceWall>(Target))
            {
                const float WallMul=bLanceFused?(float(Cast.Count)*Cast.GlacialLanceDamageMultiplier):1.f;
                if(M)M->ApplyIceSpikeHit(Shooter.Get(),Hit,Cast,Rewards,nullptr,WallMul,bLanceFused);
                TerminalHit=Hit;bTerminated=true;break;
            }
            const bool bLivingTarget=IsValid(Target)&&(Blocking!=nullptr||UnknownSpell::IsTarget(Shooter.Get(),Target));
            if(!bLivingTarget)
            {
                TerminalHit=Hit;bTerminated=true;break;
            }
            // Living target hit: handle Glacial Lance infinite pierce, Piercing Volley finite pierce, or baseline cluster shatter.
            if(bLanceFused)
            {
                const float LanceMul=float(Cast.Count)*Cast.GlacialLanceDamageMultiplier;
                if(M)M->ApplyIceSpikeHit(Shooter.Get(),Hit,Cast,Rewards,nullptr,LanceMul,true);
                F.HitTargets.Add(Target);Query.AddIgnoredActor(Target);
                EmitPierceBurst(Hit.ImpactPoint,Hit.ImpactNormal,true);
                continue;
            }
            if(Cast.PierceCount>0)
            {
                const float PierceMul=F.PiercesUsed>0?FMath::Pow(Cast.PierceDamageRatio,float(F.PiercesUsed)):1.f;
                if(M)M->ApplyIceSpikeHit(Shooter.Get(),Hit,Cast,Rewards,nullptr,PierceMul,false);
                F.HitTargets.Add(Target);Query.AddIgnoredActor(Target);
                if(F.PiercesUsed<Cast.PierceCount)
                {
                    ++F.PiercesUsed;
                    EmitPierceBurst(Hit.ImpactPoint,Hit.ImpactNormal,false);
                    continue;
                }
                TerminalHit=Hit;bTerminated=true;break;
            }
            // Baseline (PierceCount == 0): settle overlapping cluster within one diameter then shatter.
            const FHitResult First=Hit;
            TSet<AActor*> Settled;
            const FVector ClusterEnd=F.Position+F.Direction*FMath::Min(Step,FVector::Distance(F.Position,First.Location)+36.f);
            do
            {
                AActor* ClusterTarget=Hit.GetActor();
                if(::Cast<AFPSIceWall>(ClusterTarget))
                {if(M)M->ApplyIceSpikeHit(Shooter.Get(),Hit,Cast,Rewards);break;}
                if(!ClusterTarget||(!ClusterTarget->FindComponentByClass<UMonsterCombatComponent>()&&!UnknownSpell::IsTarget(Shooter.Get(),ClusterTarget))||Settled.Contains(ClusterTarget))break;
                if(!Settled.IsEmpty()&&ShadowPlate::Intercept(Hit,Shooter.Get(),F.Direction,Cast.Damage,ShadowPlate::EKind::Ice,Cast.Speed))break;
                Settled.Add(ClusterTarget);if(M)M->ApplyIceSpikeHit(Shooter.Get(),Hit,Cast,Rewards);
                Query.AddIgnoredActor(ClusterTarget);
            }
            while(TraceSpike(ClusterEnd));
            TerminalHit=First;bTerminated=true;break;
        }
        if(bTerminated)
        {
            F.Position=TerminalHit.Location;Shatter(I,TerminalHit.ImpactPoint,TerminalHit.ImpactNormal,true);
        }
        else
        {
            F.Position=End;F.Remaining-=Step;
            if(!bLanceFused)Cores[I]->SetWorldLocation(End);
            if(F.Remaining<=UE_KINDA_SMALL_NUMBER || (F.InterceptSeconds>0.f && FlightAge>=F.InterceptSeconds))
                Shatter(I,End,-F.Direction,F.bAimEndpoint||bLanceFused);
        }
        if(F.bActive)
        {
            UpdateVapor(I,Previous,bLanceFused?1.85f:1.f);
            if(bLanceFused&&I==0)UpdateLancePresentation(Delta,F.Position,F.Direction.Rotation().Quaternion(),1.f,true);
        }
    }
    for(int32 I=0;I<Flights.Num();++I){Trails[I]->SetWorldLocation(Flights[I].Position);Trails[I]->SetVariablePosition(TEXT("User.CurrentPosition"),Flights[I].Position);}
    SyncNetFlights();
    if(RemainingCount()==0)Destroy();
}
// 服务端把每锥位置/方向/存活写进复制态；远端 OnRep_Spikes 据此摆壳。
void AFPSIceSpikeVolley::SyncNetFlights()
{
    NetPos.SetNum(Flights.Num());NetDir.SetNum(Flights.Num());NetAlive=0;
    for(int32 I=0;I<Flights.Num();++I)
    {
        NetPos[I]=Flights[I].Position;NetDir[I]=Flights[I].Direction;
        if(Flights[I].bActive&&I<32)NetAlive|=1u<<I;
    }
}
void AFPSIceSpikeVolley::Shatter(int32 Index,const FVector& Position,const FVector& Normal,bool bEffect)
{
    Flights[Index].bActive=false;Cores[Index]->SetVisibility(false,true);Trails[Index]->Deactivate();
    if(bLanceFused&&Index==0)
    {
        for(int32 K=1;K<Cores.Num();++K)if(Cores[K])Cores[K]->SetVisibility(false,true);
        if(LanceHaloA)LanceHaloA->SetVisibility(false);
        if(LanceHaloB)LanceHaloB->SetVisibility(false);
        if(LanceShockRing)LanceShockRing->SetVisibility(false);
        if(LanceLight)LanceLight->SetVisibility(false);
    }
    // Let already emitted condensation dissipate after its spike/volley disappears.
    auto* Vapor=Vapors[Index].Get();Vapor->SetVariableFloat(TEXT("User.Strength"),0.f);
    if(VaporHosts[Index].IsValid())VaporHosts[Index]->SetLifeSpan(.85f);
    if(!bEffect)return;
    if(auto* Fluid=GetWorld()->GetSubsystem<UFluidPresentationSubsystem>())Fluid->EmitColdImpact(Position,Normal);
    if(ImpactFX)UGameplayStatics::SpawnEmitterAtLocation(GetWorld(),ImpactFX,Position,Normal.Rotation(),FVector(bLanceFused?1.45f:.7f),true,EPSCPoolMethod::AutoRelease);
    if(ShardMesh&&IceMaterial)if(auto* F=GetWorld()->SpawnActor<AFPSIceSpikeFragments>(Position,FRotator::ZeroRotator))F->Setup(ShardMesh,IceMaterial,Normal);
    if(bLanceFused&&GetNetMode()!=NM_DedicatedServer)
    {
        EnsureLanceVisuals();
        if(LanceLockSound)ColdSteelSpatialAudio::PlayAtLocation(this, LanceLockSound, Position, EColdSteelAudioTier::SkillAndMagic, .78f, 1.15f);
    }
    const double Now=GetWorld()->GetTimeSeconds();
    if(ImpactSound&&Now-LastSound>=.09){ColdSteelSpatialAudio::PlayAtLocation(this, ImpactSound, Position, EColdSteelAudioTier::SkillAndMagic, bLanceFused?.92f:.65f, FMath::FRandRange(.94f,1.06f));LastSound=Now;}
    UAISense_Hearing::ReportNoiseEvent(this,Position,bLanceFused?.85f:.4f,Shooter.Get(),bLanceFused?1600:900,TEXT("IceSpike"));
}
void AFPSIceSpikeVolley::Finish()
{
    if(bFinished)return;bFinished=true;
    if(!Shooter.IsValid())return;
    // 权威模型：服务端结算远端玩家时取影子档案，主机/单机回退本地单例。
    if(auto* M=NetCast::AuthorityModel(Shooter.Get(),GetGameInstance()))M->FinishIceSpikeCast(Rewards);
    const auto* Health=Shooter->FindComponentByClass<UFPSCombatHealthComponent>();
    if(bFlying&&Health&&!Health->IsDead()&&(Cast.bGrantChain||Cast.CastHasteStacks>0))
    {auto* Status=UCombatStatusFormula::GetOrAdd(Shooter.Get());if(Cast.bGrantChain)Status->AddChainSpell();Status->AddHaste(Cast.CastHasteStacks,Cast.CastHasteDuration);}
    if(Source.IsValid())Source->VolleyFinished(this);Source.Reset();
}

// ══ 远端副本（非权威）：素材自载 + 复制字段驱动的表现壳 ═════════════════
void AFPSIceSpikeVolley::ResolveNetInit()
{
    if(bNetInit||NetCount<=0||!IsValid(NetShooter.Get())||!IsValid(NetSource.Get()))return;
    // 与组件 BeginPlay 同口径的素材自载——远端副本不跑 Prepare，资产各自现拉。
    TArray<TObjectPtr<UStaticMesh>> Meshes;
    for(int32 I=1;I<=3;++I)Meshes.Add(LoadObject<UStaticMesh>(nullptr,*FString::Printf(TEXT("/Game/Skills/IceSpike/FrostV2/SM_IceSpike_%02d.SM_IceSpike_%02d"),I,I)));
    ShardMesh=LoadObject<UStaticMesh>(nullptr,TEXT("/Game/Skills/IceSpike/SM_IceShard.SM_IceShard"));
    IceMaterial=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Skills/IceSpike/FrostV2/M_IceSpikeHeartV3.M_IceSpikeHeartV3"));
    auto* ShellMaterial=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Skills/IceSpike/FrostV2/M_IceSpikeShellV3.M_IceSpikeShellV3"));
    ImpactFX=LoadObject<UParticleSystem>(nullptr,TEXT("/Game/Skills/IceSpike/P_IceSpikeImpact.P_IceSpikeImpact"));
    ImpactSound=LoadObject<USoundBase>(nullptr,TEXT("/Game/Skills/IceSpike/S_IceImpact.S_IceImpact"));
    auto* MotesAsset=LoadObject<UNiagaraSystem>(nullptr,TEXT("/Game/Skills/IceSpike/FrostV2/NS_FrostCrystalsV2.NS_FrostCrystalsV2"));
    auto* ColdMistAsset=LoadObject<UNiagaraSystem>(nullptr,TEXT("/Game/Skills/IceSpike/FrostV2/NS_ColdMist.NS_ColdMist"));
    if(Meshes.Contains(nullptr)||!ShardMesh||!IceMaterial||!ShellMaterial||!MotesAsset||!ColdMistAsset)return;

    Shooter=NetShooter;Source=NetSource;NetAliveLocal=NetAlive;
    Cast.Count=NetCount;Cast.CastSpeed=NetCastSpeed;Cast.Speed=NetSpeed;Cast.Gravity=NetGravity;Cast.Range=NetRange;Cast.HoverDuration=NetHoverDuration;
    Cast.bGlacialLanceCore=bNetGlacialLanceCore!=0;
    Cast.GlacialLanceChargeSeconds=NetLanceChargeSeconds;
    Cast.GlacialLanceSpeed=NetLanceSpeed;
    Cast.GlacialLanceMinRange=NetLanceMinRange;
    if(bNetLanceFused!=0)bLanceFused=true;
    Flights.SetNum(NetCount);
    for(int32 I=0;I<NetCount;++I)
    {
        Flights[I].bActive=(NetAlive>>I)&1u;
        if(I<NetPos.Num())Flights[I].Position=NetPos[I];
        if(I<NetDir.Num())Flights[I].Direction=NetDir[I];
        auto* Spike=Meshes[I%Meshes.Num()].Get();
        auto* Core=AddIceMesh(this,Spike,ShellMaterial);Core->SetCastShadow(false);Cores.Add(Core);
        auto* Heart=AddIceMesh(this,Spike,IceMaterial);Heart->AttachToComponent(Core,FAttachmentTransformRules::KeepRelativeTransform);
        Heart->SetRelativeScale3D(FVector(.965f,.78f,.78f));Heart->SetCastShadow(false);Hearts.Add(Heart);
        auto* Trail=NewObject<UNiagaraComponent>(this);AddInstanceComponent(Trail);Trail->SetupAttachment(GetRootComponent());Trail->SetAsset(MotesAsset);Trail->SetAutoActivate(false);Trail->SetCastShadow(false);Trail->RegisterComponent();Trail->AddTickPrerequisiteActor(this);Trails.Add(Trail);
        auto* VaporHost=GetWorld()->SpawnActor<AActor>(GetActorLocation(),FRotator::ZeroRotator);
        auto* Vapor=NewObject<UNiagaraComponent>(VaporHost);VaporHost->AddInstanceComponent(Vapor);VaporHost->SetRootComponent(Vapor);
        Vapor->SetAsset(ColdMistAsset);Vapor->SetAutoActivate(false);Vapor->SetCastShadow(false);Vapor->RegisterComponent();
        Vapor->AddTickPrerequisiteActor(this);Vapors.Add(Vapor);VaporHosts.Add(VaporHost);
    }
    AddTickPrerequisiteActor(Shooter.Get());
    for(const auto& Vapor:Vapors)Vapor->Activate(true);
    for(const auto& Trail:Trails)Trail->Activate(true);
    bNetInit=true;
    // 施法者本机：认领成 Active——发射队列/取消链照常读它。
    if(Source.IsValid()&&Shooter->IsLocallyControlled())Source->AdoptNetVolley(this);
}
void AFPSIceSpikeVolley::OnRep_Spikes()
{
    if(!bNetInit)return;
    for(int32 I=0;I<Flights.Num()&&I<NetPos.Num();++I)
    {
        Flights[I].Position=NetPos[I];
        if(I<NetDir.Num())Flights[I].Direction=NetDir[I];
    }
    const uint32 Was=NetAliveLocal;NetAliveLocal=NetAlive;
    for(int32 I=0;I<Flights.Num()&&I<32;++I)
        if(((Was>>I)&1u)&&!((NetAlive>>I)&1u)){Flights[I].bActive=false;NetShatter(I,NetPos[I]);}
}
void AFPSIceSpikeVolley::NetShatter(int32 Index,const FVector& Position)
{
    if(Index>=Cores.Num())return;
    Cores[Index]->SetVisibility(false,true);if(Index<Trails.Num())Trails[Index]->Deactivate();
    if(bLanceFused&&Index==0)
    {
        for(int32 K=1;K<Cores.Num();++K)if(Cores[K])Cores[K]->SetVisibility(false,true);
        if(LanceHaloA)LanceHaloA->SetVisibility(false);
        if(LanceHaloB)LanceHaloB->SetVisibility(false);
        if(LanceShockRing)LanceShockRing->SetVisibility(false);
        if(LanceLight)LanceLight->SetVisibility(false);
    }
    if(Index<Vapors.Num())Vapors[Index]->SetVariableFloat(TEXT("User.Strength"),0.f);
    if(Index<VaporHosts.Num()&&VaporHosts[Index].IsValid())VaporHosts[Index]->SetLifeSpan(.85f);
    if(auto* Fluid=GetWorld()->GetSubsystem<UFluidPresentationSubsystem>())Fluid->EmitColdImpact(Position,-Flights[Index].Direction);
    if(ImpactFX)UGameplayStatics::SpawnEmitterAtLocation(GetWorld(),ImpactFX,Position,(-Flights[Index].Direction).Rotation(),FVector(bLanceFused?1.45f:.7f),true,EPSCPoolMethod::AutoRelease);
    if(ShardMesh&&IceMaterial)if(auto* F=GetWorld()->SpawnActor<AFPSIceSpikeFragments>(Position,FRotator::ZeroRotator))F->Setup(ShardMesh,IceMaterial,-Flights[Index].Direction);
    if(bLanceFused&&LanceLockSound)ColdSteelSpatialAudio::PlayAtLocation(this, LanceLockSound, Position, EColdSteelAudioTier::SkillAndMagic, .78f, 1.15f);
    const double Now=GetWorld()->GetTimeSeconds();
    if(ImpactSound&&Now-LastSound>=.09){ColdSteelSpatialAudio::PlayAtLocation(this, ImpactSound, Position, EColdSteelAudioTier::SkillAndMagic, bLanceFused?.92f:.65f, FMath::FRandRange(.94f,1.06f));LastSound=Now;}
}
void AFPSIceSpikeVolley::NetPresent(float Delta)
{
    NetAge+=Delta;
    Age=NetAge;
    const bool bLocalOwner=Shooter.IsValid()&&Shooter->IsLocallyControlled();
    if(bLocalOwner&&!bNetFlying)
    {
        AdvanceLanceCharge(Delta,bAimPreview);
        UpdateHover();
        if(bAimPreview)RefreshAimPreview();
        return;
    }
    if(bNetLanceFused!=0&&!bLanceFused)OnRep_LanceFused();
    const float RemoteMergeAlpha=bLanceFused?1.f:(float(NetLanceProgressByte)/255.f);
    const auto* Camera=IsValid(NetShooter.Get())?NetShooter->FindComponentByClass<UCameraComponent>():nullptr;
    const float Grow=FMath::Clamp(NetAge*NetCastSpeed/.95f,0.f,1.f);
    const float Scale=bNetFlying?1.f:Grow*Grow*(3-2*Grow);
    for(int32 I=0;I<Flights.Num();++I)
    {
        if(I>=Cores.Num())break;
        auto* Core=Cores[I].Get();
        if(!bLanceFused)
        {
            Core->SetWorldLocation(Flights[I].Position);
            FRotator Facing=Flights[I].Direction.Rotation();Facing.Roll+=I*113.f+RemoteMergeAlpha*360.f;
            Core->SetWorldRotation(Facing);Core->SetWorldScale3D(FVector::OneVector*FMath::Max(.01f,Scale));
            FPSComponentVisibility::SetVisibilityTree(Core,Flights[I].bActive&&(!Camera||FVector::DistSquared(Camera->GetComponentLocation(),Flights[I].Position)>FMath::Square(35.f)));
        }
        if(Flights[I].bActive&&I<Trails.Num()&&I<Vapors.Num())
        {
            auto* Trail=Trails[I].Get();auto* Vapor=Vapors[I].Get();
            Trail->SetWorldLocation(Flights[I].Position);
            Trail->SetVariablePosition(TEXT("User.CurrentPosition"),Flights[I].Position);
            Trail->SetVariableVec3(TEXT("User.FlightDirection"),Flights[I].Direction);
            Trail->SetVariableFloat(TEXT("User.Flight"),bNetFlying?1.f:0.f);
            Trail->SetVariableFloat(TEXT("User.FlightSpeed"),bLanceFused?NetLanceSpeed:NetSpeed);
            Vapor->SetWorldLocation(Flights[I].Position);
            Vapor->SetVariablePosition(TEXT("User.CurrentPosition"),Flights[I].Position);
            Vapor->SetVariableVec3(TEXT("User.FlightDirection"),Core->GetForwardVector());
            Vapor->SetVariableVec3(TEXT("User.Side"),Core->GetRightVector());
            Vapor->SetVariableVec3(TEXT("User.Up"),Core->GetUpVector());
            Vapor->SetVariableFloat(TEXT("User.Flight"),bNetFlying?1.f:0.f);
            Vapor->SetVariableFloat(TEXT("User.Strength"),bLanceFused?1.85f:Scale);
        }
    }
    if((bLanceFused||RemoteMergeAlpha>.01f||LanceShockAge>=0.f)&&Flights.Num()>0)
    {
        const FVector Focus=Flights[0].Position;
        const FVector Dir=Flights[0].Direction.IsNearlyZero()?FVector::ForwardVector:Flights[0].Direction;
        UpdateLancePresentation(Delta,Focus,Dir.Rotation().Quaternion(),RemoteMergeAlpha,bNetFlying);
    }
    if(bAimPreview)RefreshAimPreview();
}
void AFPSIceSpikeVolley::EndPlay(EEndPlayReason::Type Reason)
{
    for(int32 I=0;I<Vapors.Num();++I)if(VaporHosts[I].IsValid())
    {
        Vapors[I]->SetVariableFloat(TEXT("User.Strength"),0.f);VaporHosts[I]->SetLifeSpan(.85f);
    }
    Finish();Super::EndPlay(Reason);
}

AFPSIceSpikeFragments::AFPSIceSpikeFragments()
{PrimaryActorTick.bCanEverTick=true;SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("FragmentRoot")));}
void AFPSIceSpikeFragments::Setup(UStaticMesh* Mesh,UMaterialInterface* Material,const FVector& Normal)
{
    for(int32 I=0;I<12;++I)
    {
        auto* C=AddIceMesh(this,Mesh,Material);C->SetRelativeScale3D(FVector(FMath::FRandRange(.25f,.65f)));C->SetRelativeRotation(FMath::VRand().Rotation());
        Shards.Add(C);Velocities.Add((Normal*.75f+FMath::VRand()).GetSafeNormal()*FMath::FRandRange(100.f,240.f));Spins.Add(FRotator(90+I*31,180-I*17,80+I*11));
    }
    SetLifeSpan(.65f);
}
void AFPSIceSpikeFragments::Tick(float Delta)
{
    Super::Tick(Delta);Age+=Delta;
    for(int32 I=0;I<Shards.Num();++I)
    {
        auto* C=Shards[I].Get();C->AddWorldOffset(Velocities[I]*Delta-FVector(0,0,375.f*Delta*Delta));Velocities[I].Z-=750.f*Delta;
        C->AddLocalRotation(Spins[I]*Delta);
        if(Age>.42f)C->SetVisibility(false);
    }
}
