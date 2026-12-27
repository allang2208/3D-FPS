#include "HandBrainEffects.h"
#include "HandBrainMonster.h"
#include "HandBrainFearComponent.h"
#include "FPSCombatHealthComponent.h"
#include "MonsterTargeting.h"
#include "Mutant3PounceCameraShake.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Combat/RangedAttackQuery.h"
#include "../UI/StatusEffectsComponent.h"
#include "Animation/AnimSequence.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/GameStateBase.h"
#include "Camera/PlayerCameraManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"

namespace HandBrainView
{
    float Ease(float T,float Begin,float End)
    {
        const float V=FMath::Clamp((T-Begin)/(End-Begin),0.f,1.f);
        return V*V*(3.f-2.f*V);
    }
    void Prepare(UPrimitiveComponent* C)
    {
        C->SetMobility(EComponentMobility::Movable);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetGenerateOverlapEvents(false);
        C->SetCanEverAffectNavigation(false);
        C->SetCastShadow(false);
        C->SetVisibleInRayTracing(false);
        C->bReceivesDecals=false;
        C->bAffectDistanceFieldLighting=false;
        C->SetVisibility(false);
        C->SetAbsolute(true,true,true);
    }
    void Refresh(USkeletalMeshComponent* Mesh)
    {
        if(!Mesh||!Mesh->IsVisible())return;
        Mesh->TickAnimation(0.f,false);
        Mesh->RefreshBoneTransforms();
        Mesh->UpdateChildTransforms();
        Mesh->MarkRenderDynamicDataDirty();
    }
}

void UHandBrainGripLease::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME_CONDITION(UHandBrainGripLease,EndAt,COND_OwnerOnly);
    DOREPLIFETIME_CONDITION(UHandBrainGripLease,GrantedSeconds,COND_OwnerOnly);
}

void UHandBrainGripLease::OnRep_EndAt()
{
    LocalEndAt=0.;
    if(EndAt<=0. || GrantedSeconds<=0.f || !GetWorld())return;
    const double LocalNow=GetWorld()->GetTimeSeconds();
    const auto* GS=GetWorld()->GetGameState();
    const double Raw=GS ? EndAt-GS->GetServerWorldTimeSeconds() : double(GrantedSeconds);
    // A loading hitch on a listen server can put the guest's estimated server
    // time well past an entire new hold. Only anchor on a new lease, never on
    // each status packet. Owner-only zero from the server always wins.
    const double Left=Raw>0. && Raw<=GrantedSeconds+.10 ? FMath::Min(Raw,double(GrantedSeconds)) : double(GrantedSeconds);
    LocalEndAt=LocalNow+Left;
#if WITH_EDITOR
    if(FParse::Param(FCommandLine::Get(),TEXT("HandBrainWire")))
        UE_LOG(LogTemp,Display,TEXT("HBW_LEASE raw=%.3f local=%.3f grant=%.3f"),Raw,Left,GrantedSeconds);
#endif
}

double UHandBrainGripLease::LocalBindEnd(const AActor* Victim,double RemoteEnd,double DefaultEnd)
{
    if(!Victim || RemoteEnd<=0.)return DefaultEnd;
    const auto* Lease=Victim->FindComponentByClass<UHandBrainGripLease>();
    // The general status clock is quantized at 50 ms. An unrelated root can
    // extend past this grip; do not clamp it to the monster's deadline.
    return Lease && Lease->LocalEndAt>0. && Lease->EndAt>0. && FMath::Abs(Lease->EndAt-RemoteEnd)<.08 ?
        Lease->LocalEndAt : DefaultEnd;
}

bool UHandBrainGripLease::Restrains(const AActor* Victim)
{
    if(!Victim)return false;
    const auto* Lease=Victim->FindComponentByClass<UHandBrainGripLease>();
    if(!Lease||Lease->EndAt<=0.)return false;
    const double Deadline=Victim->HasAuthority()?Lease->EndAt:Lease->LocalEndAt;
    return Deadline>Victim->GetWorld()->GetTimeSeconds();
}

void UHandBrainGripLease::Release()
{
    Started=-1.;EndAt=0.;OtherUntil=0.;LocalEndAt=0.;GrantedSeconds=0.f;
    Source.Reset();
    if(GetOwner()&&GetOwner()->HasAuthority())GetOwner()->ForceNetUpdate();
}

bool UHandBrainGripLease::Active() const
{
    const auto* Caster=Source.Get();
    if(!Caster||Caster->State!=EHandBrainState::Grasp||Caster->AttackCast.Started!=Started||
        Caster->Health<=0.f||CombatControl::IsImmune(GetOwner()))return false;
    if(const auto* Life=GetOwner()->FindComponentByClass<UFPSCombatHealthComponent>();Life&&Life->IsDead())return false;
    const auto* Fear=GetOwner()->FindComponentByClass<UHandBrainFearComponent>();
    return !Fear||!Fear->ProtectsAgainstGrasp(GetWorld()->GetTimeSeconds());
}

void UHandBrainGripLease::RememberOther(AActor* Victim,float Seconds)
{
    if(auto* L=Victim->FindComponentByClass<UHandBrainGripLease>();L&&L->EndAt>0.)
        L->OtherUntil=FMath::Max(L->OtherUntil,double(Victim->GetWorld()->GetTimeSeconds())+Seconds);
}

void UHandBrainGripLease::Advance(AActor* Victim,float& Remaining,float Delta)
{
    auto* L=Victim->FindComponentByClass<UHandBrainGripLease>();
    // R10 backdates the cast clock to the reveal. Near world start this
    // identifier may be negative. EndAt is the actual movement gate.
    if(!L || !Victim->HasAuthority() || L->EndAt<=0.)return;
    const double Now=Victim->GetWorld()->GetTimeSeconds();
    const bool Keep=L->Active();
    if(!Keep)
    {
        // ExpireT downstream removes the HUD entry. Keep a later, unrelated
        // bind (e.g. Rootseer) intact when this caster is interrupted.
        // ExpireT subtracts Delta after this hook. Preserve the full remaining
        // time of an independent root even when the caster was interrupted.
        Remaining=FMath::Min(Remaining,Delta+FMath::Max(0.f,float(L->OtherUntil-Now)));
    }
    if(Remaining<=Delta||!Keep||Now>=L->EndAt)
    {
        if(Remaining>Delta&&L->OtherUntil>Now)
        {
            auto* Display=UStatusEffectsComponent::GetOrCreate(Victim);
            Display->Remove(TEXT("bind"));
            Display->SetTimed(TEXT("bind"),Remaining-Delta);
        }
        L->Release();
    }
}

UHandBrainEffects::UHandBrainEffects()
{
    PrimaryComponentTick.bCanEverTick=true;
    PrimaryComponentTick.bStartWithTickEnabled=false;
    PrimaryComponentTick.TickGroup=TG_PostUpdateWork;
}

void AHandBrainMonster::BeginSpectralEffects()
{
    if(!SpectralAssets||GetNetMode()==NM_DedicatedServer)return;
    if(!SpectralFX)
    {
        SpectralFX=NewObject<UHandBrainEffects>(this,NAME_None,RF_Transient);
        SpectralFX->RegisterComponent();
        SpectralFX->AddTickPrerequisiteActor(this);
    }
    SpectralFX->SetComponentTickEnabled(true);
}

void UHandBrainEffects::ResetEffects()
{
    ClearView();
    SetComponentTickEnabled(false);
    for(const auto& G:Ghosts)if(G){G->SetVisibility(false);G->SetComponentTickEnabled(false);}
    for(const auto& B:Beams)if(B)B->SetVisibility(false);
    if(Dust)Dust->SetVisibility(false);
    if(Shards)Shards->SetVisibility(false);
    HaloLevel(0.f);
    Played=0;VisibleHands=VisibleBeams=0;
    HasFloor=false;
    InterruptedAt=-1.f;
}

void UHandBrainEffects::HaloLevel(float Value)
{
    auto* H=CastChecked<AHandBrainMonster>(GetOwner());
    auto* Crown=H->GraspCrown.Get();
    if(!Crown||!H->SpectralAssets)return;
    if(Value<=0.f)
    {
        if(Halo&&Crown->GetOverlayMaterial()==Halo)Crown->SetOverlayMaterial(nullptr);
        return;
    }
    if(!Halo&&H->SpectralAssets->Apparition)Halo=UMaterialInstanceDynamic::Create(H->SpectralAssets->Apparition,this);
    if(!Halo)return;
    if(Crown->GetOverlayMaterial()!=Halo)Crown->SetOverlayMaterial(Halo);
    Halo->SetScalarParameterValue(TEXT("Alpha"),Value);
    Halo->SetScalarParameterValue(TEXT("Flash"),.38f);
}

void UHandBrainEffects::Ghost(int32 Slot,const FTransform& Pose,float Curl,float Alpha,float Flash,bool CameraSpace)
{
    using namespace HandBrainView;
    if(Alpha<=.002f)return;
    auto* H=CastChecked<AHandBrainMonster>(GetOwner());
    const auto* S=H->SpectralAssets.Get();
    if(!S||!S->Hand||!S->Fingers||!S->Apparition)return;
    UAnimSequence* Clip=CameraSpace?S->ViewGrip.Get():S->Curl.Get();
    if(!Clip)return;
    if(Ghosts.Num()<4){Ghosts.SetNum(4);GhostMaterials.SetNum(4);}
    if(!Ghosts[Slot])
    {
        auto* G=NewObject<USkeletalMeshComponent>(H,NAME_None,RF_Transient);
        Prepare(G);
        G->SetSkeletalMeshAsset(S->Hand);
        G->SetForcedLOD(CameraSpace?1:2);
        G->SetBoundsScale(CameraSpace?2.f:1.8f);
        G->SetTranslucentSortPriority(CameraSpace?20+Slot:4);
        if(CameraSpace&&GetWorld()->IsGameWorld())G->SetHiddenInSceneCapture(true);
        G->bEnableUpdateRateOptimizations=false;
        G->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        GhostMaterials[Slot]=UMaterialInstanceDynamic::Create(CameraSpace?S->Fingers.Get():S->Apparition.Get(),this);
        G->SetMaterial(0,GhostMaterials[Slot]);
        G->RegisterComponent();
        G->PlayAnimation(Clip,false);
        G->SetPlayRate(0.f);
        // Driven by the same sampled clock as the telegraph, including late join.
        G->SetComponentTickEnabled(false);
        Ghosts[Slot]=G;
    }
    VisibleHands|=1<<Slot;
    auto* G=Ghosts[Slot].Get();
    G->SetWorldTransform(Pose);
    G->SetVisibility(true);
    const float At=CameraSpace?FMath::Clamp(Curl,0.f,.99999f):FMath::Lerp(.105f,.953f,FMath::Clamp(Curl,0.f,1.f));
    G->SetPosition(At,false);
    GhostMaterials[Slot]->SetScalarParameterValue(TEXT("Alpha"),Alpha);
    GhostMaterials[Slot]->SetScalarParameterValue(TEXT("Flash"),Flash);
    Refresh(G);
}

void UHandBrainEffects::Beam(int32 Slot,FVector From,FVector To,const FVector& Eye,float Width,float Alpha,float Clock,bool Air)
{
    if(Alpha<=.001f||From.Equals(To,1.))return;
    auto* H=CastChecked<AHandBrainMonster>(GetOwner());
    const auto* S=H->SpectralAssets.Get();
    if(!S||!S->Plane||!S->Wind||!S->Pulse)return;
    if(Beams.Num()<8){Beams.SetNum(8);BeamMaterials.SetNum(8);}
    if(!Beams[Slot])
    {
        auto* B=NewObject<UStaticMeshComponent>(H,NAME_None,RF_Transient);
        HandBrainView::Prepare(B);
        B->SetStaticMesh(S->Plane);
        BeamMaterials[Slot]=UMaterialInstanceDynamic::Create(Air?S->Wind.Get():S->Pulse.Get(),this);
        B->SetMaterial(0,BeamMaterials[Slot]);B->RegisterComponent();
        Beams[Slot]=B;
    }
    auto* B=Beams[Slot].Get();
    const FVector Mid=(To+From)*.5;
    B->SetWorldTransform(FTransform(FRotationMatrix::MakeFromXZ(To-From,Eye-Mid).ToQuat(),Mid,
        FVector((To-From).Size()*.01,Width*.01,1.)));
    BeamMaterials[Slot]->SetScalarParameterValue(TEXT("Alpha"),Alpha);
    BeamMaterials[Slot]->SetScalarParameterValue(TEXT("Phase"),Clock);
    B->SetVisibility(true);VisibleBeams|=1<<Slot;
}

void UHandBrainEffects::Fracture(const FVector& Origin,const FVector& Eye,float Age,bool Mist,bool Review)
{
    using namespace HandBrainView;
    auto* H=CastChecked<AHandBrainMonster>(GetOwner());
    const auto* S=H->SpectralAssets.Get();
    if(!S||!S->Dust||!S->Chip||!S->Plane||!S->Pebble)return;
    const int32 Count=12;
    auto Instance=[&](bool Stone)
    {
        auto* C=NewObject<UInstancedStaticMeshComponent>(H,NAME_None,RF_Transient);
        Prepare(C);
        C->SetStaticMesh(Stone?S->Pebble:S->Plane);
        C->SetMaterial(0,Stone?S->Chip:S->Dust);
        C->SetNumCustomDataFloats(4);
        C->RegisterComponent();
        for(int32 J=0;J<Count;++J)C->AddInstance(FTransform::Identity);
        return C;
    };
    if(!Dust)Dust=Instance(false);
    if(!Mist&&!Shards)Shards=Instance(true);
    Dust->SetVisibility(true);
    if(Shards)Shards->SetVisibility(!Mist);
    FRandomStream Random(380112);
    const FVector MeshSize=S->Pebble->GetBounds().BoxExtent*2.;
    for(int32 J=0;J<Count;++J)
    {
        const float Seed=Random.FRand();
        const double Angle=J*2.39996+.31*Seed;
        const FVector Dir(FMath::Cos(Angle),FMath::Sin(Angle),0.);
        const float Life=Mist?.34f:(.39f+.20f*Seed);
        const float T=FMath::Clamp(Age/Life,0.f,1.f);
        const FVector Point=Origin+Dir*(19.+(Mist?34.:86.)*(2.-T)*T)+FVector(0,0,9.+T*(17.+45.*Seed));
        const float Size=(Mist?.58f:1.f)*(.45f+.62f*T+Seed*.24f);
        Dust->UpdateInstanceTransform(J,FTransform(FRotationMatrix::MakeFromZ(Eye-Point).ToQuat(),Point,FVector(Size)),true,false,true);
        Dust->SetCustomDataValue(J,0,Ease(T,0.f,.055f)*(1.f-T)*(Mist?.35f:.73f),false);
        Dust->SetCustomDataValue(J,1,Seed,false);
        Dust->SetCustomDataValue(J,2,T,false);
        if(!Mist&&Shards)
        {
            const float Z=3.f+(121.f+118.f*Seed)*Age-490.f*Age*Age;
            const FVector Pos=Origin+Dir*(15.+(102.+144.*Seed)*Age)+FVector(0,0,FMath::Max(0.f,Z));
            const double Rad=Z>0?(3.+Seed*6.)/FMath::Max(1.,MeshSize.GetMax()):0.;
            const FRotator Spin(Age*(535.+Seed*160.),J*57+Age*493.,Seed*114.+Age*166.);
            Shards->UpdateInstanceTransform(J,FTransform(Spin,Pos,FVector(Rad,Rad*.69,Rad*.83)),true,false,true);
        }
    }
    // Preserve the scene proxies. All instance transforms/custom values are
    // already staged; only the final instance data needs to reach the renderer.
    Dust->MarkRenderInstancesDirty();
    if(Shards&&!Mist)Shards->MarkRenderInstancesDirty();
}

void UHandBrainEffects::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Function)
{
    Super::TickComponent(Delta,Type,Function);
    auto* H=CastChecked<AHandBrainMonster>(GetOwner());
    if(!H->IsSpecialAttack()||GetNetMode()==NM_DedicatedServer)
    {ResetEffects();return;}
    APlayerController* PC=nullptr;
    for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
        if(auto* Candidate=It->Get();Candidate&&Candidate->IsLocalController()&&Candidate->PlayerCameraManager)
        {PC=Candidate;break;}
    // A listen player can be between controllers at travel time.
    if(!PC||H->AttackCast.Started!=H->NetworkStateStarted)
    {ResetEffects();SetComponentTickEnabled(true);return;}
    const auto& View=PC->PlayerCameraManager->GetCameraCacheView();
    int32 W=0,Height=0;PC->GetViewportSize(W,Height);
    const float Aspect=Height>0?float(W)/Height:1.77778f;
    const float Vertical=FMath::RadiansToDegrees(2.f*FMath::Atan(FMath::Tan(FMath::DegreesToRadians(View.FOV*.5f))/Aspect));
    APawn* Viewer=PC->GetPawn();
    DrawAttack(View.Location,View.Rotation,Vertical,Aspect,UHandBrainEyeView::Eligible(Viewer)?Viewer:nullptr);
}

void UHandBrainEffects::DrawAttack(const FVector& Eye,const FRotator& Aim,float VerticalFOV,float Aspect,
    APawn* Viewer,bool Review,bool LocalTarget,int32 HitMask)
{
    using namespace HandBrainView;
    auto* H=CastChecked<AHandBrainMonster>(GetOwner());
    if(!H->SpectralAssets)return;
    const auto& CastData=H->AttackCast;
    const float T=H->StateSeconds;
    const FVector Root=H->GetActorLocation();
    const FVector Feet=Root-FVector(0,0,102);
    const float Distance=FVector::Distance(Root,Eye);
    if(H->State!=EHandBrainState::Grasp||Distance>=4000.f)ClearView();
    VisibleBeams=VisibleHands=0;
    bool FragmentsVisible=false;
    if(H->State==EHandBrainState::Grasp&&Distance<4000.f)
    {
        const auto* Status=Viewer?Viewer->FindComponentByClass<UCombatStatusFormula>():nullptr;
        const auto* Fear=Viewer?Viewer->FindComponentByClass<UHandBrainFearComponent>():nullptr;
        const auto* Life=Viewer?Viewer->FindComponentByClass<UFPSCombatHealthComponent>():nullptr;
        const bool Alive=Review?LocalTarget:(Viewer&&(!Life||!Life->IsDead()));
        const bool Grace=Fear&&Fear->ProtectsAgainstGrasp(GetWorld()->GetTimeSeconds());
        const FVector V=Viewer?MonsterTargeting::ContactBody(Viewer)->GetActorLocation():Eye-FVector(0,0,74);
        const FVector Top=H->GetMesh()->GetSocketLocation(TEXT("cranium"))+FVector(0,0,83);
        // The crown opens during wind-up. At reveal the fingers are already
        // extended and blood-red, then brighten into the single closing beat.
        const float Since=T-HandBrainSeal::Close;
        const float Age=T-HandBrainSeal::Reveal;
        const float Power=Ease(T,.06f,.36f)*(1.f-Ease(T,1.15f,1.72f));
        HaloLevel(Power*(.96f+.34f*Ease(Age,.25f,HandBrainSeal::Warning)));
        int32 Local=-1;bool Locked=false;
        if(CastData.Marks&&Age>=-.0001f)
        {
            const FVector Point=CastData.First;
            const bool Done=CastData.Resolved!=0;
            const bool Hit=Done&&(Review?(HitMask&1)!=0:CastData.Connected!=0);
            const bool Mine=Review?(LocalTarget&&Hit):(Viewer&&CastData.CaughtFirst.Contains(Viewer));
            // Only a remote replica can need a short grace for out-of-order
            // status replication. Authority already knows about a cleanse.
            const bool Pending=!H->HasAuthority()&&!SawLease&&Since<.12f;
            const bool Held=Done&&Mine&&Alive&&!Grace&&Since>=0.f&&Since<HandBrainSeal::Bind&&
                (Review||(InterruptedAt<0.f&&(Pending||UHandBrainGripLease::Restrains(Viewer)||(Status&&Status->BlocksMovement()))));
            float Radius=0.f,Half=96.f;
            if(Viewer)MonsterTargeting::ContactBody(Viewer)->GetSimpleCollisionCylinder(Radius,Half);
            const double Height=FVector::DotProduct(V-Point-FVector(0,0,Half),CastData.FirstUp);
            const bool InRange=FVector::DistSquared2D(V,Point)<=FMath::Square(HandBrainSeal::Radius)
                &&Height>=-42.&&Height<=60.;
            bool Exposed=Alive&&!Grace&&!Done&&Since<0.f&&InRange&&!CastData.Consumed.Contains(Viewer);
            if(!Review&&Exposed)
            {
                FCollisionQueryParams Q(SCENE_QUERY_STAT(HandBrainWarning),false,H);
                Q.AddIgnoredActor(Viewer);Q.AddIgnoredActor(MonsterTargeting::ContactBody(Viewer));
                Exposed=!RangedAttackQuery::LineTraceTest(GetWorld(),H,Point+FVector(0,0,20),V,ECC_Visibility,Q)
                    &&H->CanSee(Viewer,Root+FVector(0,0,30));
            }
            if(Held||Exposed){Local=0;Locked=Held;}
            if(Age<.39f)
            {
                const FVector Start=Top+FRotator(0,CastData.Yaw,0).RotateVector(FVector(13,-29,5));
                const auto Trace=[&](float U)
                {
                    return FMath::Lerp(Start,Point+FVector(0,0,9),double(U))+FVector(0,0,-130.*U*(1.-U));
                };
                const float Front=Ease(Age,0.f,.26f);
                const float Tail=Ease(Age,.10f,.39f);
                Beam(0,Trace(Tail),Trace(Front),Eye,24.f,.92f*(1.f-Ease(Age,.28f,.39f)),Age*6.f,false);
            }
            const float Raise=Ease(Since,-.49f,-.055f);
            const float Fade=1.f-Ease(Since,Hit?.62f:.018f,Hit?.84f:.27f);
            const float Curl=Ease(Since,-.224f,.016f);
            // Never clip the local shooter's sight with the world-scale hand.
            const float Outside=Alive?Ease(float(FVector::Dist2D(Eye,Point)),152.f,212.f):1.f;
            if(Raise>0&&Fade>0&&Outside>0.f)
            {
                const FVector Forward=FRotator(0,CastData.Yaw,0).Vector();
                const FVector Pos=Point+Forward*(64.-33.*Curl)+FVector(0,0,-312.+297.*Raise-105.*(1.-Fade));
                Ghost(0,FTransform(FRotator(0,CastData.Yaw-90.,0),Pos,FVector(3.22)),
                      Curl,Outside*Raise*Fade*.80f,Hit?1.f-Ease(Since,.01f,.19f):0.f,false);
            }
            if(Done&&!Hit&&Since>=0.f&&Since<.34f)
            {Fracture(Point,Eye,Since,true,Review);FragmentsVisible=true;}
        }
        if(Alive&&!Grace)PresentGrip(Viewer,Eye,Aim,VerticalFOV,Aspect,Local,Locked,Review);
        else ClearView();
    }
    else if(H->IsSpecialAttack()&&Distance<3200.f)
    {
        const float Side=H->State==EHandBrainState::SweepRight?1.f:-1.f;
        const auto Trace=[&](float Age)
        {
            const float U=Ease(Age,.50f,.70f);
            return Root+FRotator(0,CastData.Yaw+Side*(20.+140.*U),0).Vector()*167.-FVector(0,0,24.);
        };
        if(T>=.50f&&T<.81f)
        {
            const float Head=FMath::Min(.70f,T);
            const float Tail=FMath::Max(.5f,T-.11f);
            for(int32 I=0;I<6;++I)
            {
                const float U=I/6.f;
                Beam(I+2,Trace(FMath::Lerp(Tail,Head,U)),Trace(FMath::Lerp(Tail,Head,(I+1)/6.f)),
                     Eye,19.f+28.f*U,(.2f+.7f*U)*(1.f-Ease(T,.70f,.81f)),T*7.f+U,true);
            }
        }
        if(T>=.84f&&T<1.45f)
        {
            if(!HasFloor)
            {
                const FVector At=Feet+FRotator(0,CastData.Yaw+Side*171.,0).Vector()*138.;
                FloorPoint=Review?At:H->GroundPoint(At+FVector(0,0,102.));HasFloor=true;
            }
            Fracture(FloorPoint,Eye,T-.84f,false,Review);
            FragmentsVisible=true;
            if(!(Played&1)&&!Review&&T<.96f&&Distance<670.f)
            {
                Played|=1;
                for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
                    if(auto* PC=It->Get();PC&&PC->IsLocalController()&&PC->PlayerCameraManager)
                    {PC->PlayerCameraManager->StartCameraShake(UMutant3PounceCameraShake::StaticClass(),.52f*(1.f-Distance/670.f));break;}
            }
        }
    }
    if(!FragmentsVisible)
    {
        if(Dust)Dust->SetVisibility(false);
        if(Shards)Shards->SetVisibility(false);
    }
    for(int32 I=0;I<Ghosts.Num();++I)if(Ghosts[I]&&!(VisibleHands&(1<<I)))Ghosts[I]->SetVisibility(false);
    for(int32 I=0;I<Beams.Num();++I)if(Beams[I]&&!(VisibleBeams&(1<<I)))Beams[I]->SetVisibility(false);
}

void UHandBrainEffects::ReviewRefresh()
{
    for(const auto& G:Ghosts)if(G&&G->IsVisible())G->MarkRenderStateDirty();
}

void AHandBrainMonster::ReviewHandBrainAttack(int32 Mode,float Seconds,FVector Eye,FRotator Aim,float VerticalFOV,
    FVector First,FVector Second,int32 Marks,int32 HitMask,bool LocalTarget)
{
#if WITH_EDITOR
    if(!GetWorld()||GetWorld()->IsGameWorld())return;
    const auto NewState=Mode==0?EHandBrainState::Grasp:Mode==1?EHandBrainState::SweepLeft:EHandBrainState::SweepRight;
    if(State!=NewState||!SpectralFX||Seconds<StateSeconds)SetState(NewState);
    if(!SpectralFX)return;
    StateSeconds=Seconds;
    AttackCast.First=First;
    AttackCast.Marks=(Mode==0&&(Marks&1)&&Seconds>=HandBrainSeal::Reveal)?1:0;
    AttackCast.Resolved=Seconds>=HandBrainSeal::Close?AttackCast.Marks:0;
    AttackCast.Connected=uint8(HitMask)&AttackCast.Resolved;
    PoseSpecialAttack();
    HandBrainView::Refresh(GetMesh());
    HandBrainView::Refresh(GraspCrown);
    // Commandlet captures share the same engine frame number even across
    // distinct sampling times. Don't let the GPU reuse an earlier skin pose.
    GetMesh()->MarkRenderStateDirty();
    if(GraspCrown)GraspCrown->MarkRenderStateDirty();
    if(!Mode)PresentPalms();
    SpectralFX->DrawAttack(Eye,Aim,VerticalFOV,16.f/9.f,nullptr,true,LocalTarget,HitMask);
    SpectralFX->ReviewRefresh();
#endif
}
