#include "LoadbearerLord.h"
#include "LoadbearerResonator.h"
#include "LoadbearerStoneBody.h"
#include "MonsterDamageBalance.h"
#include "MonsterTargeting.h"
#include "FPSCombatHealthComponent.h"
#include "LoadbearerPulseDamage.h"
#include "../Skills/MagicOcclusion.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace LoadbearerPulse
{
    constexpr double Charge=.18;
    constexpr double Travel=1.05;
    constexpr double Fade=.19;
    constexpr double Lifetime=Charge+Travel+Fade;
    constexpr float Range=1560.f*LoadbearerSize::Scale;
    constexpr const TCHAR* Sphere=TEXT("/Engine/BasicShapes/Sphere.Sphere");
    constexpr const TCHAR* Skin=TEXT("/Game/Monsters/Loadbearer/TenBeatsV41/M_LB_StoneIntegrity.M_LB_StoneIntegrity");
    constexpr const TCHAR* Shell=TEXT("/Game/Monsters/Loadbearer/TombSlamV45/M_LB_PressureFilm.M_LB_PressureFilm");

    float Radius(double Age)
    {
        const double Phase=FMath::Clamp((Age-Charge)/Travel,0.,1.);
        return float(Range*Phase*(1.26-.26*Phase));
    }
}

bool ALoadbearerLord::CanRaiseStone(const APawn* Candidate,FVector& Foot) const
{
    const APawn* Body=MonsterTargeting::ContactBody(Candidate);
    if(!IsValid(Body) || !StoneBody || !StoneBody->IsLive() || !Stone || !Stone->IsSimulatingPhysics() ||
       !GetCharacterMovement()->IsMovingOnGround() ||
       (Motion.HasLeftAxe() && !DualClips[int32(ELoadbearerPose::Resonance)]))return false;
    const FVector Here=GetActorLocation();
    const FVector Delta=Body->GetActorLocation()-Here;
    const double D2=Delta.SizeSquared2D()/FMath::Square(BodyScale);
    if(D2<FMath::Square(410.) || D2>FMath::Square(810.) ||
       (Delta.GetSafeNormal2D()|GetActorForwardVector())<.66)return false;
    // Reserve the plant, then the full lifted height and the inward draw.
    // A low ceiling should leave the other attacks available.
    const FVector Up=FVector::UpVector;
    const double FloorZ=Here.Z-GetCapsuleComponent()->GetScaledCapsuleHalfHeight()-2.15;
    const FVector Site=FVector(Here.X,Here.Y,FloorZ)+(GetActorForwardVector()*170.+GetActorRightVector()*132.)*BodyScale;
    FCollisionQueryParams Q(SCENE_QUERY_STAT(LoadbearerPlantStone),false,this);
    const auto* World=GetWorld();
    for(double Shift:{0.,-43.,43.})
    {
        const FVector P=Site+GetActorRightVector()*(Shift*BodyScale);
        FHitResult Ground;
        if(!World->LineTraceSingleByChannel(Ground,P+Up*36.,P-Up*36.,ECC_Visibility,Q) ||
           Ground.bStartPenetrating || !GetCharacterMovement()->IsWalkable(Ground) ||
           Cast<APawn>(Ground.GetActor()) || FMath::Abs(Ground.ImpactPoint.Z-FloorZ)>16.)return false;
        if(Shift==0.)Foot=Ground.ImpactPoint;
        else if(FMath::Abs(Ground.ImpactPoint.Z-Foot.Z)>9.)return false;
    }
    const FVector Top=Foot+(Up*LoadbearerBeat::LiftHeight-GetActorForwardVector()*25.-GetActorRightVector()*10.)*BodyScale;
    if(World->SweepTestByChannel(Foot+Up*(122.*BodyScale),Top+Up*(122.*BodyScale),GetActorQuat(),ECC_Visibility,
        FCollisionShape::MakeBox(FVector(78.,73.,106.)*BodyScale),Q))return false;
    return FVector::DistSquared(Body->GetActorLocation(),Foot+Up*(130.*BodyScale))<FMath::Square(LoadbearerPulse::Range-18.f);
}

void ALoadbearerLord::AdvanceResonance(double ClipTime)
{
    using namespace LoadbearerBeat;
    if(ClipTime>=WindowEnd)PublishStoneGuard(false);
    if(ClipTime<WindowEnd && !IsValid(Resonator))
    {
        CancelMonsterAttack();
        return;
    }
    // Compute every threshold from the authoritative attack start. Do
    // not accumulate dt or use timers which can outlive an interrupted cast.
    const uint16 Serial=Motion.Serial;
    while(BeatsReleased<Count && ClipTime>=(First+BeatsReleased*Period)/60.)
    {
        if(!IsValid(Stone) || !Stone->IsSimulatingPhysics() ||
           (Stone->GetUpVector()|FVector::UpVector)<.94 ||
           FVector::DistSquared(Stone->GetComponentLocation(),ResonanceFoot)>FMath::Square(37.*BodyScale))
        {
            NextResonanceAt=Clock()+4.;
            CancelMonsterAttack();
            return;
        }
        const int32 Slot=BeatsReleased%2;
        auto& State=Slot==0 ? Pulse : Echo;
        auto& W=Waves[Slot];
        if(State.Stamp>=Motion.Started && W.Radius<LoadbearerPulse::Range)
        {
            // Complete the missed annulus before recycling a slot on a hitch.
            SweepPulse(Slot,W.Radius,LoadbearerPulse::Range);
            if(IsActorBeingDestroyed() || Motion.Serial!=Serial || IsMonsterDead())return;
        }
        W.Reset();
        State.Origin=Stone->GetComponentTransform().TransformPosition(FVector(-8.,20.,132.));
        State.Stamp=Motion.Started+(First+BeatsReleased*Period)/60.;
        ++BeatsReleased;
        ForceNetUpdate();
    }
    if(ClipTime>=WindowEnd && IsValid(Resonator))
    {
        // The final pressure front may finish while the hand re-grips.
        Resonator->SetCanBeDamaged(false);
        Resonator->SetActorEnableCollision(false);
        Resonator->Destroy();
        Resonator=nullptr;
        ForceNetUpdate();
    }
    if(ClipTime>=ActiveSequence(ELoadbearerPose::Resonance)->GetPlayLength())CancelMonsterAttack();
}

void ALoadbearerLord::SweepPulse(int32 Slot,float Previous,float Radius)
{
    const uint16 Serial=Motion.Serial;
    auto& PulseContacts=Waves[Slot].Contacts;
    const FVector Origin=Slot==0 ? Pulse.Origin : Echo.Origin;
    TArray<APawn*> Targets;
    MonsterTargeting::GatherAreaOpponents(GetWorld(),Origin,Radius+55.f,Targets);
    for(APawn* Target:Targets)
    {
        if(IsMonsterDead() || IsActorBeingDestroyed() || Motion.Serial!=Serial)return;
        if(!MonsterTargeting::IsLivingOpponent(Target) || PulseContacts.Contains(Target))continue;
        const APawn* Body=MonsterTargeting::ContactBody(Target);
        if(!IsValid(Body))continue;
        float R=0.f,Half=0.f;
        Body->GetSimpleCollisionCylinder(R,Half);
        const FVector Axis=FVector::UpVector*FMath::Max(0.f,Half-R);
        const FVector A=Body->GetActorLocation()-Axis,B=Body->GetActorLocation()+Axis;
        const FVector Nearest=FMath::ClosestPointOnSegment(Origin,A,B);
        if(FVector::Distance(Origin,Nearest)>Radius+R ||
           FMath::Max(FVector::Distance(Origin,A),FVector::Distance(Origin,B))+R<Previous)continue;
        // One crossing per victim. Cover, a dodge or invulnerability must
        // not turn the trailing luminous surface into a second attempt.
        PulseContacts.Add(Target);
        const auto* HP=Target->FindComponentByClass<UFPSCombatHealthComponent>();
        if(!Target->CanBeDamaged() || (HP && (HP->IsDead() || HP->IsInvulnerable())))continue;
        FCollisionQueryParams Query(SCENE_QUERY_STAT(LoadbearerPulseSight),true,this);
        Query.AddIgnoredActor(Target);
        if(Resonator)Query.AddIgnoredActor(Resonator);
        if(!MagicOcclusion::HasExposure(GetWorld(),Body,Origin,Query,this))continue;
        UGameplayStatics::ApplyDamage(Target,FMath::Max(0.f,MagicAttack*ResonancePulseDamageMultiplier),
            GetController(),this,ULoadbearerPulseDamage::StaticClass());
    }
}

void ALoadbearerLord::TickResonance(double Now)
{
    using namespace LoadbearerPulse;
    const bool Active=Motion.Pose==ELoadbearerPose::Resonance && !IsMonsterDead();
    const bool Visual=bLocalPresentation;
    const double Display=(!HasAuthority() && StoneBody ? StoneBody->PresentationTime(Now) : Now);
    const uint16 Serial=Motion.Serial;
    double LightAge=Lifetime;
    // Replication can arrive ahead of the buffered stone. Play the ground
    // transient once, when that presentation reaches the authority contact.
    if(Visual && Active && PlantImpact.Stamp>=Motion.Started && PlantImpact.Stamp>LastPlantShown &&
       Display>=PlantImpact.Stamp)
    {
        LastPlantShown=PlantImpact.Stamp;
        const float Late=float(Display-PlantImpact.Stamp);
        if(Late<=.24f)
        {
            if(Audio)PlantAudio(PlantImpact.Origin);
            EmitAxeContact(PlantImpact.Origin,GetActorForwardVector(),false,0,Late,false,true);
        }
    }
    for(int32 I=0;I<2;++I)
    {
        const auto& State=I==0 ? Pulse : Echo;
        auto& W=Waves[I];
        const bool Live=Active && State.Stamp>=Motion.Started;
        const double Age=Now-State.Stamp;
        if(Live && HasAuthority() && Age>=Charge && W.Radius<Range &&
            (Age-W.LastSample>=1./30. || Age>=Charge+Travel))
        {
            const float Previous=W.Radius;
            W.Radius=Radius(Age);
            W.LastSample=Age;
            SweepPulse(I,Previous,W.Radius);
            if(IsActorBeingDestroyed() || Motion.Serial!=Serial || IsMonsterDead())return;
        }
        if(Visual)
        {
            const double T=Live ? Display-State.Stamp : Lifetime;
            if(Audio && Live)PulseAudio(I,State,T,Charge);
            ShowPulse(I,T);
            if(T>=0.)LightAge=FMath::Min(LightAge,T);
        }
    }
    if(Visual)ShowStoneCharge(LightAge);
    bShowingResonance=Active;
}

void ALoadbearerLord::GatherResonanceAssets(TArray<FSoftObjectPath>& Out)
{
    using namespace LoadbearerPulse;
    for(const TCHAR* Path:{Sphere,Skin,Shell})Out.AddUnique(FSoftObjectPath(Path));
}

void ALoadbearerLord::PrepareResonanceFX()
{
    using namespace LoadbearerPulse;
    if(!Stone || !Stone->GetStaticMesh())return;
    auto* Ball=LoadObject<UStaticMesh>(nullptr,Sphere);
    auto* Material=LoadObject<UMaterialInterface>(nullptr,Shell);
    auto* Glow=LoadObject<UMaterialInterface>(nullptr,Skin);
    if(!Ball || !Material || !Glow)return;
    PulseSkinMID=UMaterialInstanceDynamic::Create(Glow,this);
    auto Layer=[this](USceneComponent* Parent,UStaticMesh* Geometry,UMaterialInstanceDynamic* MID)
    {
        auto* Part=NewObject<UStaticMeshComponent>(this);
        AddInstanceComponent(Part);
        Part->SetupAttachment(Parent);
        Part->SetMobility(EComponentMobility::Movable);
        Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Part->SetGenerateOverlapEvents(false);
        Part->SetCanEverAffectNavigation(false);
        Part->SetCastShadow(false);
        Part->SetVisibleInRayTracing(false);
        Part->bAffectDistanceFieldLighting=false;
        Part->bReceivesDecals=false;
        Part->SetVisibility(false);
        // Only the translucent layers use fallback geometry. Leave the
        // original Nanite stone, its materials and its collision untouched.
        Part->SetForceDisableNanite(true);
        Part->SetStaticMesh(Geometry);
        Part->SetMaterial(0,MID);
        Part->RegisterComponent();
        return Part;
    };
    PulseSkin=Layer(Stone,Stone->GetStaticMesh(),PulseSkinMID);
    PulseSkin->SetRelativeScale3D(FVector(1.021,1.025,1.012));
    PulseSkin->SetRelativeLocation(FVector(0.,0.,-1.2));
    for(int32 I=0;I<2;++I)
    {
        PulseShellMID[I]=UMaterialInstanceDynamic::Create(Material,this);
        PulseShell[I]=Layer(GetRootComponent(),Ball,PulseShellMID[I]);
        PulseShell[I]->SetAbsolute(true,true,true);
    }
    PulseFlash=NewObject<UPointLightComponent>(this);
    AddInstanceComponent(PulseFlash);
    PulseFlash->SetupAttachment(GetRootComponent());
    PulseFlash->SetAbsolute(true,true,true);
    PulseFlash->SetMobility(EComponentMobility::Movable);
    PulseFlash->SetCastShadows(false);
    PulseFlash->SetVolumetricScatteringIntensity(0.f);
    PulseFlash->MaxDrawDistance=4500.f;
    PulseFlash->MaxDistanceFadeRange=750.f;
    PulseFlash->SetLightColor(FLinearColor(.022f,1.f,.81f));
    PulseFlash->SetAttenuationRadius(590.f*BodyScale);
    PulseFlash->SetVisibility(false);
    PulseFlash->RegisterComponent();
}

void ALoadbearerLord::ShowPulse(int32 Slot,double Age)
{
    using namespace LoadbearerPulse;
    if(!PulseShell[Slot])return;
    const bool Visible=Age>Charge && Age<Lifetime;
    PulseShell[Slot]->SetVisibility(Visible);
    if(!Visible)return;
    const auto& Front=Slot==0 ? Pulse : Echo;
    if(ShownFront[Slot]!=Front.Stamp)
    {
        ShownFront[Slot]=Front.Stamp;
        PulseShell[Slot]->SetWorldLocation(Front.Origin);
        PulseShellMID[Slot]->SetScalarParameterValue(TEXT("Variation"),float(Front.Stamp-Motion.Started)*2.39996f);
    }
    PulseShell[Slot]->SetWorldScale3D(FVector(FMath::Max(.02f,Radius(Age)/50.f)));
    PulseShellMID[Slot]->SetScalarParameterValue(TEXT("PulseAge"),float(Age-Charge));
    PulseShellMID[Slot]->SetScalarParameterValue(TEXT("Energy"),float(1.-FMath::SmoothStep(Charge+Travel,Lifetime,Age)));
}

void ALoadbearerLord::ShowStoneCharge(double Age)
{
    if(!PulseFlash || !PulseSkin)return;
    const bool Live=Motion.Pose==ELoadbearerPose::Resonance && IsValid(Resonator) &&
        Resonator->CastId==Motion.Serial && Resonator->Health>0.f;
    const bool Glow=Age>=0. && Age<.78;
    PulseSkin->SetVisibility(Glow || Live);
    PulseFlash->SetVisibility(Glow);
    if(!Glow && !Live)return;
    const float Intensity=Glow ? float((.36+.64*FMath::SmoothStep(0.,.12,Age))*
        (1.-FMath::SmoothStep(.17,.78,Age))) : 0.f;
    PulseSkinMID->SetScalarParameterValue(TEXT("PulseAge"),float(Age));
    PulseSkinMID->SetScalarParameterValue(TEXT("Energy"),Intensity);
    PulseSkinMID->SetScalarParameterValue(TEXT("Integrity"),Live ?
        FMath::Clamp(Resonator->Health/FMath::Max(1.f,Resonator->Maximum),0.f,1.f) : 0.f);
    const double Since=Live && Resonator->HitTime>=0. ? Clock()-Resonator->HitTime : 1.;
    PulseSkinMID->SetScalarParameterValue(TEXT("Fracture"),float(1.-FMath::SmoothStep(0.,.20,Since)));
    if(Glow)
    {
        PulseFlash->SetWorldLocation(Stone->GetComponentTransform().TransformPosition(FVector(-8.,56.,132.)));
        PulseFlash->SetIntensity(13500.f*Intensity);
    }
}
