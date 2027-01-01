#include "FPSLightningArc.h"
#include "BladeLightningMagic.h"
#include "Components/SplineComponent.h"
#include "Components/PointLightComponent.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "NiagaraEmitterHandle.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/App.h"
#include "Net/UnrealNetwork.h"

namespace
{
bool IsDedicatedServerArc(const AActor* Actor)
{
    if (!Actor || Actor->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer() || !FApp::CanEverRender())
        return true;
    if (const UWorld* W = Actor->GetWorld())
        if (const UGameInstance* GI = W->GetGameInstance(); GI && GI->IsDedicatedServerInstance())
            return true;
    return false;
}
}

void AFPSLightningArc::InitializeColumn(UStaticMesh* RibbonMesh,UStaticMesh* IrisMesh,UMaterialInterface* BeamMaterial,UMaterialInterface* IrisMaterial,const FVector& Start,const FVector& End,const FLightningCast& Spell,float ChargeRatio,float WidthScale)
{
    Tags.Add(TEXT("ThunderLanceColumn"));Age=0;Hold=Spell.Duration;Fade=FMath::Max(.01f,Spell.Fade);bInitialized=true;
    if(HasAuthority()){NetKind=1;NetStart=Start;NetEnd=End;NetSpell=Spell;NetWidth=FMath::Max(.01f,WidthScale);NetBrightness=50.f;NetChargeRatio=ChargeRatio;NetContactLight=true;}
    // Dedicated servers publish the same geometry parameters without loading cosmetic assets.
    if(IsDedicatedServerArc(this)){SetLifeSpan(Hold+Fade*1.55f+.05f);return;}
    if(!RibbonMesh||!IrisMesh||!BeamMaterial||!IrisMaterial){Destroy();return;}
    // Charge payoff: a minimum-charge shot reads as a thinner, dimmer bolt.
    const float Visual=FMath::Lerp(.55f,1.f,FMath::Clamp(ChargeRatio,0.f,1.f))*FMath::Max(.01f,WidthScale);
    const FVector Delta=End-Start;const float Length=FMath::Max(1.f,float(Delta.Size()));
    SetActorLocationAndRotation(Start,Delta.Rotation());
    Path->ClearSplinePoints(false);Path->AddSplinePoint(FVector::ZeroVector,ESplineCoordinateSpace::Local,false);
    Path->AddSplinePoint(FVector(Length,0,0),ESplineCoordinateSpace::Local,false);Path->UpdateSpline();
    FX->DeactivateImmediate();FX->SetAsset(nullptr);
    FRandomStream Cosmetic{int32(FPlatformTime::Cycles())};
    const float BeamWidth=115.f*Visual;
    // Crossed soft ribbons instead of a solid tube: two interleaved stacks at
    // a 30 degree offset keep the column volumetric from every view angle.
    auto MakeRibbon=[&](const FString& Name,UMaterialInterface* Material,float HalfWidth,float Spin)
    {
        auto* Mesh=NewObject<UStaticMeshComponent>(this,*Name);AddInstanceComponent(Mesh);Mesh->SetupAttachment(Path);
        Mesh->SetStaticMesh(RibbonMesh);Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);Mesh->SetCanEverAffectNavigation(false);
        Mesh->SetCastShadow(false);Mesh->SetReceivesDecals(false);
        Mesh->bVisibleInRayTracing=false;Mesh->bAffectDynamicIndirectLighting=false;Mesh->bAffectDistanceFieldLighting=false;
        Mesh->SetRelativeRotation(FRotator(90.f,0.f,0.f).Quaternion()*FQuat(FVector(0,0,1),FMath::DegreesToRadians(Spin)));
        Mesh->SetRelativeLocation(FVector(Length*.5f,0,0));
        Mesh->SetRelativeScale3D(FVector(HalfWidth,HalfWidth,Length/100.f));Mesh->SetBoundsScale(1.7f);
        Mesh->SetMaterial(0,UMaterialInstanceDynamic::Create(Material,Mesh));Mesh->RegisterComponent();return Mesh;
    };
    MakeRibbon(TEXT("RayBeamA"),BeamMaterial,BeamWidth,0.f)->SetTranslucentSortPriority(1);
    MakeRibbon(TEXT("RayBeamB"),BeamMaterial,BeamWidth*.72f,30.f)->SetTranslucentSortPriority(2);
    // Iris blooms anchor the muzzle and the spearhead-end of the beam.
    auto MakeIris=[&](const FString& Name,float X,float Radius)
    {
        auto* Mesh=NewObject<UStaticMeshComponent>(this,*Name);AddInstanceComponent(Mesh);Mesh->SetupAttachment(Path);
        Mesh->SetStaticMesh(IrisMesh);Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);Mesh->SetCanEverAffectNavigation(false);
        Mesh->SetCastShadow(false);Mesh->SetReceivesDecals(false);
        Mesh->bVisibleInRayTracing=false;Mesh->bAffectDynamicIndirectLighting=false;Mesh->bAffectDistanceFieldLighting=false;
        Mesh->SetRelativeRotation(FRotator(90.f,0.f,0.f));
        Mesh->SetRelativeLocation(FVector(X,0,0));Mesh->SetRelativeScale3D(FVector(Radius));
        Mesh->SetMaterial(0,UMaterialInstanceDynamic::Create(IrisMaterial,Mesh));
        Mesh->SetTranslucentSortPriority(3);Mesh->RegisterComponent();return Mesh;
    };
    MakeIris(TEXT("RayIrisTail"),4.f,BeamWidth*.5f);
    MakeIris(TEXT("RayIrisHead"),Length,BeamWidth*.9f);
    ImpactLight->SetRelativeLocation(FVector(Length,0,0));ImpactLight->SetLightColor(FLinearColor(.4f,.7f,1.f));ImpactLight->SetAttenuationRadius(210.f);
    BaseLight=3600.f*Visual;ImpactLight->SetIntensity(BaseLight);if(!ImpactLight->IsVisible())ImpactLight->SetVisibility(true);SetLifeSpan(Hold+Fade*1.55f+.05f);
}

void AFPSLightningArc::InitializeJudgmentColumn(UStaticMesh* RibbonMesh,UMaterialInterface* BeamMaterial,const FVector& Start,const FVector& End,const FLightningCast& Spell,float WidthScale)
{
    Tags.Add(TEXT("ThunderLanceColumn"));
    Tags.Add(TEXT("ThunderJudgmentColumn"));
    Age=0;Hold=Spell.Duration;Fade=FMath::Max(.01f,Spell.Fade);bInitialized=true;
    if(HasAuthority()){NetKind=2;NetStart=Start;NetEnd=End;NetSpell=Spell;NetWidth=FMath::Max(.01f,WidthScale);NetBrightness=50.f;NetChargeRatio=1.f;NetContactLight=true;}
    if(IsDedicatedServerArc(this)){SetLifeSpan(Hold+Fade*1.55f+.05f);return;}
    if(!RibbonMesh||!BeamMaterial){Destroy();return;}

    const float Visual=FMath::Max(.01f,WidthScale);
    const FVector Delta=End-Start;const float Length=FMath::Max(1.f,float(Delta.Size()));
    SetActorLocationAndRotation(Start,Delta.Rotation());
    Path->ClearSplinePoints(false);Path->AddSplinePoint(FVector::ZeroVector,ESplineCoordinateSpace::Local,false);
    Path->AddSplinePoint(FVector(Length,0,0),ESplineCoordinateSpace::Local,false);Path->UpdateSpline();
    FX->DeactivateImmediate();FX->SetAsset(nullptr);

    const float BeamWidth=115.f*Visual;
    const float TopZ=FMath::Max(float(Start.Z),float(End.Z));
    const float BotZ=FMath::Min(float(Start.Z),float(End.Z));

    // Exact classic 2-stack crossed ribbons (0/30 deg, 1.0x / 0.72x) with seamless top cloud-eye merge shader
    // (preserves the crisp v1 bolt silhouette while eliminating the floating hollow cyan iris ring & flat top V-cut!).
    auto MakeVerdictRibbon=[&](const FString& Name,float HalfWidth,float Spin,int32 SortPrio)
    {
        auto* Mesh=NewObject<UStaticMeshComponent>(this,*Name);AddInstanceComponent(Mesh);Mesh->SetupAttachment(Path);
        Mesh->SetStaticMesh(RibbonMesh);Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);Mesh->SetCanEverAffectNavigation(false);
        Mesh->SetCastShadow(false);Mesh->SetReceivesDecals(false);
        Mesh->bVisibleInRayTracing=false;Mesh->bAffectDynamicIndirectLighting=false;Mesh->bAffectDistanceFieldLighting=false;
        Mesh->SetRelativeRotation(FRotator(90.f,0.f,0.f).Quaternion()*FQuat(FVector(0,0,1),FMath::DegreesToRadians(Spin)));
        Mesh->SetRelativeLocation(FVector(Length*.5f,0,0));
        Mesh->SetRelativeScale3D(FVector(HalfWidth,HalfWidth,Length/100.f));Mesh->SetBoundsScale(1.75f);
        auto* MID=UMaterialInstanceDynamic::Create(BeamMaterial,Mesh);
        if(MID)
        {
            MID->SetScalarParameterValue(TEXT("TopZ"),TopZ);
            MID->SetScalarParameterValue(TEXT("BotZ"),BotZ);
            MID->SetScalarParameterValue(TEXT("Strength"),0.f);
            MID->SetScalarParameterValue(TEXT("Clock"),0.f);
            MID->SetScalarParameterValue(TEXT("FirePower"),1.f);
            Mesh->SetMaterial(0,MID);
        }
        Mesh->SetTranslucentSortPriority(SortPrio);
        Mesh->RegisterComponent();
        return Mesh;
    };
    MakeVerdictRibbon(TEXT("VerdictBeamA"),BeamWidth,0.f,3);
    MakeVerdictRibbon(TEXT("VerdictBeamB"),BeamWidth*.72f,30.f,4);

    ImpactLight->SetRelativeLocation(FVector(Length,0,0));
    ImpactLight->SetLightColor(FLinearColor(.4f,.7f,1.f));
    ImpactLight->SetAttenuationRadius(260.f);
    BaseLight=3600.f*Visual;
    ImpactLight->SetIntensity(BaseLight);
    if(!ImpactLight->IsVisible())ImpactLight->SetVisibility(true);
    SetLifeSpan(Hold+Fade*1.55f+.05f);
}

AFPSLightningArc::AFPSLightningArc()
{
    PrimaryActorTick.bCanEverTick=true;
    Path=CreateDefaultSubobject<USplineComponent>(TEXT("LightningPath"));SetRootComponent(Path);
    Path->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    FX=CreateDefaultSubobject<UNiagaraComponent>(TEXT("ElectricArc"));FX->SetupAttachment(Path);FX->SetAutoActivate(false);
    FX->SetCastShadow(false);FX->bReceivesDecals=false;
    FX->bVisibleInRayTracing=false;FX->bAffectDynamicIndirectLighting=false;FX->bAffectDistanceFieldLighting=false;
    ImpactLight=CreateDefaultSubobject<UPointLightComponent>(TEXT("ContactLight"));ImpactLight->SetupAttachment(Path);
    ImpactLight->SetCastShadows(false);ImpactLight->SetIntensity(0);ImpactLight->SetAttenuationRadius(140);
    ImpactLight->SetLightColor(FLinearColor(.40f,.20f,1));ImpactLight->SetVolumetricScatteringIntensity(0);
    ImpactLight->SetIndirectLightingIntensity(0);ImpactLight->SetVisibility(false);
    // 联机：链式电弧/雷枪柱由服务端生成，复制到各端自建表现。
    bReplicates=true;
}
void AFPSLightningArc::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AFPSLightningArc,NetKind);
    DOREPLIFETIME(AFPSLightningArc,NetStart);
    DOREPLIFETIME(AFPSLightningArc,NetEnd);
    DOREPLIFETIME(AFPSLightningArc,NetSpell);
    DOREPLIFETIME(AFPSLightningArc,NetWidth);
    DOREPLIFETIME(AFPSLightningArc,NetBrightness);
    DOREPLIFETIME(AFPSLightningArc,NetChargeRatio);
    DOREPLIFETIME(AFPSLightningArc,NetContactLight);
}
void AFPSLightningArc::InitializeArc(UNiagaraSystem* System,const FVector& Start,const FVector& End,const FLightningCast& Spell,float Width,bool bContactLight,float Brightness)
{
    SetActorLocation(Start);Hold=Spell.Duration;Fade=FMath::Max(.01f,Spell.Fade);bInitialized=true;
    BaseBrightness=Brightness;
    if(HasAuthority()){NetKind=0;NetStart=Start;NetEnd=End;NetSpell=Spell;NetWidth=Width;NetBrightness=Brightness;NetContactLight=bContactLight;}
    if(IsDedicatedServerArc(this))
    {
        // Publish the same arc and lifetime, without building splines, Niagara or light updates.
        SetActorTickEnabled(false);
        SetLifeSpan(Hold+Fade+.05f);
        return;
    }
    const FVector Delta=End-Start;const float Length=Delta.Size();
    FVector Side,Up;Delta.GetSafeNormal().FindBestAxisVectors(Side,Up);
    const int32 Count=FMath::Max(2,Spell.Segments);Path->ClearSplinePoints(false);
    FRandomStream Cosmetic{int32(FPlatformTime::Cycles())};
    // Randomize once, matching the original fixed bolt silhouette. Endpoints remain exact.
    for(int32 I=0;I<=Count;++I)
    {
        const float T=float(I)/Count;
        const float Amplitude=(I==0||I==Count)?0.f:FMath::Min(Length*.12f,Length*Spell.Jitter)*FMath::Sin(PI*T);
        const FVector P=Delta*T+(Side*Cosmetic.FRandRange(-1.f,1.f)+Up*Cosmetic.FRandRange(-1.f,1.f))*Amplitude;
        Path->AddSplinePoint(P,ESplineCoordinateSpace::Local,false);
        Path->SetSplinePointType(I,ESplinePointType::Linear,false);
    }
    Path->UpdateSpline();FX->SetAsset(System);
    const FBox Bounds=Path->CalcBounds(FTransform::Identity).GetBox().ExpandBy(160);
    FX->SetSystemFixedBounds(Bounds);
    if(System)
        for(const auto& Emitter:System->GetEmitterHandles())
            if(Emitter.GetName()==TEXT("Detail")){FX->SetEmitterFixedBounds(TEXT("Detail"),Bounds);break;}
    // The weapon attachment root is the pawn, not this arc. Bind the blade
    // asset's spline interface explicitly so it cannot lose its own path.
    if(bBladeAttached)FX->SetVariableObject(TEXT("User.BladeSpline"),Path);
    FX->SetVariableFloat(TEXT("User.Progress"),1);FX->SetVariableFloat(TEXT("User._Width"),8*Width);
    FX->SetVariableFloat(TEXT("User._Brightness"),BaseBrightness);FX->SetVariableFloat(TEXT("User._ColorHue"),0);
    // Freeze only spatial jitter. These speeds animate the ribbon material and
    // travelling sparks; zeroing them also freezes the material at its first sample.
    FX->SetVariableFloat(TEXT("User.Jitter"),0);FX->SetVariableFloat(TEXT("User._DetailSpeed"),.0013f);
    FX->SetVariableFloat(TEXT("User.MainPowerSpeed"),8);FX->SetVariableFloat(TEXT("User._DetailSpeedOffset"),6);FX->SetVariableBool(TEXT("User.AddDetail"),true);
    FX->SetVariableBool(TEXT("User.AddMainPower"),true);FX->Activate(true);
    ImpactLight->SetRelativeLocation(Delta);BaseLight=bContactLight?1800*Width:0.f;ImpactLight->SetIntensity(BaseLight);
    if(ImpactLight->IsVisible()!=bContactLight)ImpactLight->SetVisibility(bContactLight);
    SetLifeSpan(Hold+Fade+.05f);
}
void AFPSLightningArc::InitializeBladeArc(UNiagaraSystem* System,USceneComponent* BladeAnchor,float Length,int32 Seed,bool bFirstPersonOnly,float CustomRadiusCM,FLinearColor CustomLightColor,float CustomBaseLight)
{
    if(IsDedicatedServerArc(this)||!IsValid(BladeAnchor)||!System){Destroy();return;}
    SetReplicates(false);
    BoundBlade=BladeAnchor;bBladeAttached=true;bInitialized=true;
    bRailArc=CustomRadiusCM>0.f;
    Age=0.f;
    Hold=.065f;Fade=.115f;
    BaseBrightness=bRailArc?56.f:BladeLightningMagic::Brightness;
    BladeLength=FMath::Max(1.f,Length);
    FRandomStream Random(Seed);const float Phase=Random.FRandRange(0.f,2*PI);
    // A short-lived, angular discharge along the blade. It does not trace a
    // regular multi-turn coil; each strike picks a new silhouette.
    const float Radius=bRailArc?CustomRadiusCM:FMath::Clamp(BladeLength*.06f,3.2f,6.5f);
    const float Turns=Random.FRandRange(.35f,.72f)*(Random.RandRange(0,1)?1.f:-1.f);
    if(!bRailArc)
    {
        // Build before activation: the spell samples the spline at spawn.
        BladeLightningMagic::BuildBolt(*Path,Random,BladeLength*.09f,BladeLength*.91f,Radius,Phase,Turns*2.f*PI);
        AttachToComponent(BladeAnchor,FAttachmentTransformRules::SnapToTargetNotIncludingScale);
        Path->SetRelativeTransform(FTransform::Identity);
        // Bone publication -> enchant anchor -> local rotation -> Niagara. The
        // attachment also carries later camera/weapon updates without a world copy.
        PrimaryActorTick.TickGroup=TG_PostUpdateWork;
        BladeLightningMagic::Bind(*FX,System,*Path,*BladeAnchor,.032f,true);
        FX->AddTickPrerequisiteActor(this);
        BladeLightningMagic::Strike(*FX,*Path);
        SetLifeSpan(Hold+Fade+.05f);
        // Reuse the arc's light, with only the newest blade arc allowed to light
        // the scene. The light remains attached through inspect and swing motion.
        ImpactLight->SetIntensityUnits(ELightUnits::Lumens);
        ImpactLight->SetLightColor(FLinearColor(.42f,.28f,1.f));
        ImpactLight->SetUseInverseSquaredFalloff(true);
        ImpactLight->SetAttenuationRadius(145.f);ImpactLight->SetSourceRadius(4.f);
        ImpactLight->SetSourceLength(FMath::Min(60.f,BladeLength*.55f));
        ImpactLight->SetRelativeLocation(FVector(BladeLength*.48f,0.f,3.f));
        ImpactLight->SetRelativeRotation(FRotator(90.f,0.f,0.f));
        ImpactLight->SetIndirectLightingIntensity(0.f);ImpactLight->SetVolumetricScatteringIntensity(0.f);
        BaseLight=60.f;ImpactLight->SetIntensity(BaseLight*1.35f);ImpactLight->SetVisibility(true);
        return;
    }

    // A762 keeps the original shared asset, barrel radius and persistent light.
    Path->ClearSplinePoints(false);
    for(int32 I=0;I<=24;++I)
    {
        const float T=I/24.f,Angle=Phase+T*Turns*2*PI+Random.FRandRange(-.24f,.24f);
        const float R=Radius*Random.FRandRange(.74f,1.08f);
        Path->AddSplinePoint(FVector(BladeLength*(.09f+.82f*T),FMath::Cos(Angle)*R+Random.FRandRange(-.9f,.9f),
            FMath::Sin(Angle)*R+Random.FRandRange(-.9f,.9f)),ESplineCoordinateSpace::Local,false);
        Path->SetSplinePointType(I,ESplinePointType::Linear,false);
    }
    Path->UpdateSpline();
    const float Width=.032f;
    AttachToComponent(BladeAnchor,FAttachmentTransformRules::SnapToTargetNotIncludingScale);
    Path->SetRelativeTransform(FTransform::Identity);
    FX->SetAsset(System);
    const FBox Bounds=Path->CalcBounds(FTransform::Identity).GetBox().ExpandBy(24.f);
    FX->SetSystemFixedBounds(Bounds);
    FX->SetVariableObject(TEXT("User.BladeSpline"),Path);
    FX->SetVariableFloat(TEXT("User.Progress"),1.f);
    FX->SetVariableFloat(TEXT("User._Width"),8.f*Width);
    FX->SetVariableFloat(TEXT("User._Brightness"),BaseBrightness*(1.f+.55f*BladeFlash()));
    FX->SetVariableFloat(TEXT("User._ColorHue"),0.f);
    FX->SetVariableFloat(TEXT("User.Jitter"),0.f);
    FX->SetVariableFloat(TEXT("User._DetailSpeed"),.0013f);
    FX->SetVariableFloat(TEXT("User.MainPowerSpeed"),8.f);
    FX->SetVariableFloat(TEXT("User._DetailSpeedOffset"),6.f);
    FX->SetVariableBool(TEXT("User.AddDetail"),false);
    FX->SetVariableBool(TEXT("User.AddMainPower"),true);
    FX->SetOnlyOwnerSee(bFirstPersonOnly);
    FX->SetForceSolo(bFirstPersonOnly);
    if(const auto* Prim=Cast<UPrimitiveComponent>(BladeAnchor->GetAttachParent()))
        FX->SetFirstPersonPrimitiveType(bFirstPersonOnly?Prim->FirstPersonPrimitiveType:EFirstPersonPrimitiveType::None);
    // Weapon pose -> enchant anchor -> local arc -> Niagara, including L inspect.
    PrimaryActorTick.TickGroup=TG_PostUpdateWork;
    FX->SetTickBehavior(ENiagaraTickBehavior::UsePrereqs);
    FX->AddTickPrerequisiteActor(this);
    FX->Activate(true);
    // Reuse the arc's light only when caller requests per-arc lighting; otherwise
    // UFPSMeleeLightningComponent drives one persistent BladeLight on BladeAnchor to avoid LightGrid churn.
    if(CustomBaseLight>0.f)
    {
        ImpactLight->SetIntensityUnits(ELightUnits::Lumens);
        ImpactLight->SetLightColor(CustomLightColor);
        ImpactLight->SetUseInverseSquaredFalloff(true);
        ImpactLight->SetAttenuationRadius(CustomRadiusCM>0.f?95.f:145.f);ImpactLight->SetSourceRadius(4.f);
        ImpactLight->SetSourceLength(FMath::Min(60.f,BladeLength*.55f));
        ImpactLight->SetRelativeLocation(FVector(BladeLength*.48f,0.f,3.f));
        ImpactLight->SetRelativeRotation(FRotator(90.f,0.f,0.f));
        ImpactLight->SetIndirectLightingIntensity(0.f);ImpactLight->SetVolumetricScatteringIntensity(0.f);
        BaseLight=CustomBaseLight;ImpactLight->SetIntensity(BaseLight*1.35f);ImpactLight->SetVisibility(true);
    }
    else
    {
        BaseLight=0.f;ImpactLight->SetIntensity(0.f);if(ImpactLight->IsVisible())ImpactLight->SetVisibility(false);
    }
    SetLifeSpan(Hold+Fade+.05f);
}
void AFPSLightningArc::InitializeCloudArc(UNiagaraSystem* System,USceneComponent* CloudAnchor,const FVector& LocalStart,const FVector& LocalEnd,const FLightningCast& Spell,float Width,float Brightness,bool bDetail,float DownBow)
{
    if(IsDedicatedServerArc(this)||!IsValid(CloudAnchor)||!System){Destroy();return;}
    SetReplicates(false);Tags.Add(TEXT("StormCloudArc"));
    BoundBlade=CloudAnchor;bBladeAttached=false;bInitialized=true;
    Age=0;Hold=FMath::Max(.02f,Spell.Duration);Fade=FMath::Max(.02f,Spell.Fade);
    BaseBrightness=Brightness;BaseLight=0.f;
    const FVector Delta=LocalEnd-LocalStart;const float Length=FMath::Max(1.f,float(Delta.Size()));
    FVector Side,Up;Delta.GetSafeNormal().FindBestAxisVectors(Side,Up);
    const int32 Count=FMath::Clamp(Spell.Segments,3,18);
    Path->ClearSplinePoints(false);
    FRandomStream Cosmetic{int32(FPlatformTime::Cycles()^GetUniqueID())};
    for(int32 I=0;I<=Count;++I)
    {
        const float T=float(I)/Count;
        const float Env=FMath::Sin(PI*T);
        const float Amp=(I==0||I==Count)?0.f:FMath::Min(Length*.16f,Length*FMath::Max(.04f,Spell.Jitter))*Env;
        const FVector P=Delta*T+(Side*Cosmetic.FRandRange(-1.f,1.f)+Up*Cosmetic.FRandRange(-1.f,1.f))*Amp-FVector::UpVector*(DownBow*Env);
        Path->AddSplinePoint(P,ESplineCoordinateSpace::Local,false);
        Path->SetSplinePointType(I,ESplinePointType::Linear,false);
    }
    Path->UpdateSpline();
    AttachToComponent(CloudAnchor,FAttachmentTransformRules(EAttachmentRule::KeepRelative,EAttachmentRule::KeepWorld,EAttachmentRule::KeepWorld,false));
    Path->SetAbsolute(false,true,true);
    SetActorRelativeLocation(LocalStart);
    SetActorRotation(FRotator::ZeroRotator);
    FX->SetAsset(System);
    const FBox Bounds=Path->CalcBounds(FTransform::Identity).GetBox().ExpandBy(90.f);
    FX->SetSystemFixedBounds(Bounds);
    for(const auto& Emitter:System->GetEmitterHandles())
        if(Emitter.GetName()==TEXT("Detail")){FX->SetEmitterFixedBounds(TEXT("Detail"),Bounds);break;}
    FX->SetVariableObject(TEXT("User.BladeSpline"),Path);
    FX->SetVariableFloat(TEXT("User.Progress"),1.f);
    FX->SetVariableFloat(TEXT("User._Width"),8.f*Width);
    FX->SetVariableFloat(TEXT("User._Brightness"),BaseBrightness);
    FX->SetVariableFloat(TEXT("User._ColorHue"),0.f);
    FX->SetVariableFloat(TEXT("User.Jitter"),0.f);
    FX->SetVariableFloat(TEXT("User._DetailSpeed"),.0013f);
    FX->SetVariableFloat(TEXT("User.MainPowerSpeed"),8.f);
    FX->SetVariableFloat(TEXT("User._DetailSpeedOffset"),6.f);
    FX->SetVariableBool(TEXT("User.AddDetail"),bDetail);
    FX->SetVariableBool(TEXT("User.AddMainPower"),true);
    FX->Activate(true);
    ImpactLight->SetIntensity(0.f);ImpactLight->SetVisibility(false);
    PrimaryActorTick.TickGroup=TG_PostUpdateWork;
    FX->SetTickBehavior(ENiagaraTickBehavior::UsePrereqs);
    FX->AddTickPrerequisiteActor(this);
    SetLifeSpan(Hold+Fade+.05f);
}
// 远端副本：复制字段就位后自载素材重演。kind0=链式电弧(闪电链资产)；kind1=雷枪柱；kind2=天罚终结天柱。
void AFPSLightningArc::NetInit()
{
    if(bNetInit||NetSpell.Duration<=0)return;
    if(NetKind==2)
    {
        auto* Ribbon=LoadObject<UStaticMesh>(nullptr,TEXT("/Game/Skills/ElectricMagic/LanceRay/FX/SM_ThunderLanceRibbon.SM_ThunderLanceRibbon"));
        auto* Beam=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Skills/ThunderJudgment/M_TJ_VerdictBeam.M_TJ_VerdictBeam"));
        if(!Ribbon||!Beam)return;
        InitializeJudgmentColumn(Ribbon,Beam,NetStart,NetEnd,NetSpell,NetWidth);
    }
    else if(NetKind==1)
    {
        auto* Ribbon=LoadObject<UStaticMesh>(nullptr,TEXT("/Game/Skills/ElectricMagic/LanceRay/FX/SM_ThunderLanceRibbon.SM_ThunderLanceRibbon"));
        auto* IrisMesh=LoadObject<UStaticMesh>(nullptr,TEXT("/Game/Skills/ElectricMagic/LanceRay/FX/SM_ThunderLanceIris.SM_ThunderLanceIris"));
        auto* Beam=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Skills/ElectricMagic/LanceRay/Materials/M_ThunderLanceBeam.M_ThunderLanceBeam"));
        auto* IrisMat=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Skills/ElectricMagic/LanceRay/Materials/M_ThunderLanceIris.M_ThunderLanceIris"));
        if(!Ribbon||!IrisMesh||!Beam||!IrisMat)return;
        InitializeColumn(Ribbon,IrisMesh,Beam,IrisMat,NetStart,NetEnd,NetSpell,NetChargeRatio,NetWidth);
    }
    else
    {
        auto* System=LoadObject<UNiagaraSystem>(nullptr,TEXT("/Game/Skills/Lightning/NS_LightningChain.NS_LightningChain"));
        if(!System)return;
        InitializeArc(System,NetStart,NetEnd,NetSpell,NetWidth,NetContactLight,NetBrightness);
    }
    bNetInit=true;
}
float AFPSLightningArc::BladeFlash() const
{
    if(!bBladeAttached)return 0.f;
    // An initial spark followed by a smaller restrike, with a soft decay.
    return FMath::Clamp(FMath::Exp(-Age*28.f)+.45f*FMath::Exp(-FMath::Square((Age-.082f)/.017f)),0.f,1.f);
}
float AFPSLightningArc::BladeLightFactor() const
{
    if(!bBladeAttached)return 0.f;
    const float Alpha=Age<Hold?1.f:FMath::Clamp(1.f-(Age-Hold)/FMath::Max(.01f,Fade),0.f,1.f);
    return Alpha*(.45f+.90f*BladeFlash());
}
void AFPSLightningArc::SetBladeLightVisible(bool bVisible)
{
    if(bBladeAttached)ImpactLight->SetVisibility(bVisible);
}
void AFPSLightningArc::Tick(float Delta)
{
    // 远端副本：首包到齐后 NetInit 自建表现；本地生成弧、刃弧与云附着弧直接走本地表现。
    const bool bCloudArc=Tags.Contains(TEXT("StormCloudArc"));
    if(!HasAuthority()&&!bInitialized&&!bBladeAttached&&!bCloudArc){NetInit();if(!bNetInit)return;}
    if((bBladeAttached||bCloudArc)&&!BoundBlade.IsValid()){Destroy();return;}
    Super::Tick(Delta);Age+=Delta;
    if(Tags.Contains(TEXT("ThunderLanceColumn")))
    {
        // M09-style discharge envelope: a fast attack, a held burn, then the
        // warning profile takes over as FirePower eases out — the column
        // disperses wide and pale instead of blinking off.
        const bool bJudgment=Tags.Contains(TEXT("ThunderJudgmentColumn"));
        const float RampIn=FMath::Min(1.f,Age/.10f);
        const float Discharge=FMath::Min(1.f,Age/.05f)*(1.f-FMath::Clamp((Age-Hold)/.12f,0.f,1.f));
        static const float LanceDelay[]={0.f,.06f,.12f,.12f,.45f};
        static const float JudgmentDelay[]={0.f,.06f};
        TInlineComponentArray<UStaticMeshComponent*> Meshes(this);
        for(auto* Mesh:Meshes)
        {
            const float DelayFrac=bJudgment
                ?JudgmentDelay[FMath::Clamp(Mesh->TranslucencySortPriority-3,0,1)]
                :LanceDelay[FMath::Clamp(Mesh->TranslucencySortPriority-1,0,4)];
            const float T=FMath::Clamp((Age-Hold-DelayFrac*Fade)/Fade,0.f,1.f);
            const float Alpha=RampIn*FMath::Pow(1.f-T,1.7f);
            if(auto* Material=Cast<UMaterialInstanceDynamic>(Mesh->GetMaterial(0)))
            {Material->SetScalarParameterValue(TEXT("Strength"),Alpha);Material->SetScalarParameterValue(TEXT("Clock"),Age);Material->SetScalarParameterValue(TEXT("FirePower"),Discharge);}
        }
        const float LT=FMath::Clamp((Age-Hold)/Fade,0.f,1.f);
        const float LightAlpha=RampIn*FMath::Pow(1.f-LT,1.7f);
        ImpactLight->SetIntensity(BaseLight*LightAlpha*(1.f+1.25f*FMath::Exp(-Age*32.f)));if(Age>=Hold+Fade*1.45f)Destroy();return;
    }
    if(bBladeAttached)SetActorRelativeRotation(FQuat(FVector::ForwardVector,Age*.7f));
    const float T=FMath::Clamp((Age-Hold)/Fade,0.f,1.f);
    float Alpha=1.f;
    float BrightnessScale=1.f;
    if(bBladeAttached)
    {
        Alpha=Age<Hold?1.f:1.f-T;
        BrightnessScale=1.f+.55f*BladeFlash();
    }
    else
    {
        Alpha=FMath::Min(1.f,Age/.06f)*FMath::Pow(1.f-T,1.7f);
        const float Flash=bCloudArc
            ?FMath::Clamp(FMath::Exp(-Age*26.f)+.50f*FMath::Exp(-FMath::Square((Age-Hold*.55f)/.018f)),0.f,1.f)
            :0.f;
        BrightnessScale=1.f+.55f*Flash;
    }
    FX->SetVariableFloat(TEXT("User._Brightness"),BaseBrightness*Alpha*BrightnessScale);
    if(BaseLight>0.f)ImpactLight->SetIntensity(BaseLight*(bBladeAttached?BladeLightFactor():Alpha*FMath::Max(0.f,1-Age/.3f)));
    if(Age>=Hold+Fade){FX->DeactivateImmediate();Destroy();}
}
