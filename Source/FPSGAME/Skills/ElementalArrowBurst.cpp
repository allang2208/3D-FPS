#include "ElementalArrowBurst.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "../Combat/FPSAttackQuery.h"
#include "../Monsters/UnknownSpellCombat.h"
#include "FPSLightningArc.h"
#include "FPSFireballProjectile.h"
#include "FireMagicArea.h"
#include "MagicOcclusion.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "../WorldGeneration/VillagePresentationView.h"
#include "Components/PointLightComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/GameStateBase.h"
#include "Materials/MaterialInterface.h"
#include "Sound/SoundBase.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"

namespace
{
TArray<TWeakObjectPtr<UNiagaraComponent>> ColdArrowBursts;
constexpr int32 MaxColdArrowBursts=12;
bool Enemy(AActor* Target,APawn* Shooter)
{if(UnknownSpell::IsCaster(Shooter))return UnknownSpell::IsTarget(Shooter,Target);
 const auto* C=IsValid(Target)?Target->FindComponentByClass<UMonsterCombatComponent>():nullptr;
 return Target!=Shooter&&C&&!C->IsDead()&&!RangedAttackQuery::IsFriendlyUnit(Shooter,Target);}
template<class T>T* Asset(const TCHAR* P){return Cast<T>(FSoftObjectPath(P).ResolveObject());}
}
AElementalArrowBurst::AElementalArrowBurst()
{
    bReplicates=true;NetUpdateFrequency=30;PrimaryActorTick.bCanEverTick=true;
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("BurstRoot")));
}
void AElementalArrowBurst::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AElementalArrowBurst,Element);DOREPLIFETIME(AElementalArrowBurst,Origin);DOREPLIFETIME(AElementalArrowBurst,Normal);
    DOREPLIFETIME(AElementalArrowBurst,Radius);DOREPLIFETIME(AElementalArrowBurst,Speed);
    DOREPLIFETIME(AElementalArrowBurst,EmbersRadiusCM);DOREPLIFETIME(AElementalArrowBurst,EmbersDuration);
    DOREPLIFETIME(AElementalArrowBurst,EmbersOrigin);DOREPLIFETIME(AElementalArrowBurst,EmbersNormal);
    DOREPLIFETIME(AElementalArrowBurst,StartedAt);DOREPLIFETIME(AElementalArrowBurst,Rays);
}
void AElementalArrowBurst::Launch(APawn* Shooter,const FElementalArrowCast& Snapshot,const FHitResult& Hit)
{
    if(!HasAuthority()||!Shooter)return;
    SetInstigator(Shooter);SetOwner(Shooter);Model=ColdSteelAuthority::ForPawn(Shooter);Cast=Snapshot;
    if(!Model.IsValid()){Destroy();return;}
    Element=Snapshot.Element;Origin=Hit.ImpactPoint;Normal=Hit.ImpactNormal;Radius=Snapshot.Radius;
    const auto* StartGS=GetWorld()->GetGameState();
    StartedAt=StartGS?StartGS->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds();
    SeedTarget=Hit.GetActor();SetActorLocation(Origin);
    if(Element==EArrowElement::Fire)
    {
        Model->ApplyFireballExplosion(Shooter,FVector(Origin)+FVector(Normal)*4,Snapshot.Fire,&Hit,EFireballOrigin::ElementalArrow,Snapshot.EclipseShot.Get());
        if(Snapshot.bEmbers&&Snapshot.EmbersSeconds>0.f&&Snapshot.EmbersRadiusCM>0.f)
        {
            FVector GroundLoc=Origin;FVector GroundNorm=FVector(Normal).GetSafeNormal();
            if(GroundNorm.Z<.5f)
            {
                const FVector ProbeStart=FVector(Origin)+GroundNorm*8.f;
                FHitResult GroundHit;
                if(FireMagic::TraceSurface(this,ProbeStart,ProbeStart-FVector::UpVector*400.f,GroundHit))
                {GroundLoc=GroundHit.ImpactPoint;GroundNorm=GroundHit.ImpactNormal;}
                else GroundNorm=FVector::UpVector;
            }
            EmbersOrigin=GroundLoc;EmbersNormal=GroundNorm;
            EmbersRadiusCM=Snapshot.EmbersRadiusCM;EmbersDuration=Snapshot.EmbersSeconds;
            EmbersCheckAge=1.f;
            SetLifeSpan(FMath::Max(1.5f,EmbersDuration+.65f));
            ForceNetUpdate();
            return;
        }
        SetLifeSpan(1.5f);return;
    }
    const FVector Start=FVector(Origin)+FVector(Normal)*4;
    FCollisionQueryParams Q(SCENE_QUERY_STAT(ElementalArrowTargets),true,Shooter);Q.AddIgnoredActor(this);
    FCollisionObjectQueryParams TargetObjects(ECC_Pawn);
    if(Element==EArrowElement::Lightning)
    {
        TargetObjects.AddObjectTypesToQuery(ECC_WorldDynamic);
        TargetObjects.AddObjectTypesToQuery(ECC_PhysicsBody);
    }
    TArray<FOverlapResult> Overlaps;GetWorld()->OverlapMultiByObjectType(Overlaps,Start,FQuat::Identity,TargetObjects,FCollisionShape::MakeSphere(Radius),Q);
    TArray<AActor*> Targets;for(const auto& O:Overlaps)if(Enemy(O.GetActor(),Shooter))Targets.AddUnique(O.GetActor());
    for(AActor* Target:Targets)Q.AddIgnoredActor(Target);if(SeedTarget.IsValid())Q.AddIgnoredActor(SeedTarget.Get());
    FLightningRewards LightningRewards;
    AActor* BounceOriginTarget=nullptr;
    FVector BounceOriginPos=Start;
    auto TryFreezeChilled=[&](AActor* Target,bool bWasChilled)
    {
        if(!bWasChilled||Snapshot.FreezeSeconds<=0.f||!IsValid(Target))return;
        const auto* C=Target->FindComponentByClass<UMonsterCombatComponent>();
        if((C&&!C->IsDead())||UnknownSpell::IsCaster(Shooter))
            if(auto* S=UCombatStatusFormula::GetOrAdd(Target))
                S->TryApplyElementalArrowFreeze(Snapshot.FreezeSeconds,Snapshot.FreezePerTargetCooldown);
    };
    if(Enemy(Hit.GetActor(),Shooter))
    {
        HitTargets.Add(Hit.GetActor());
        if(Element==EArrowElement::Ice)
        {
            const auto* PreS=Hit.GetActor()->FindComponentByClass<UCombatStatusFormula>();
            const bool bWasChilled=Snapshot.FreezeSeconds>0.f&&PreS&&PreS->ChillCount()>0;
            Model->ApplyIceSpikeHit(Shooter,Hit,Snapshot.Ice,Rewards,Snapshot.EclipseShot.Get());
            TryFreezeChilled(Hit.GetActor(),bWasChilled);
        }
        else
        {
            AActor* DirectTarget=Hit.GetActor();
            if(Model->ApplyLightningHit(Shooter,DirectTarget,Start,Snapshot.Lightning,Snapshot.Lightning.Damage,LightningRewards,true,&Hit,Snapshot.EclipseShot.Get()))
            {
                BounceOriginTarget=DirectTarget;
                BounceOriginPos=Hit.ImpactPoint;
            }
        }
    }
    Speed=FMath::Max(600.f,Snapshot.Ice.Speed);
    for(AActor* Target:Targets)
    {
        if(Target==Hit.GetActor()||!Enemy(Target,Shooter))continue;
        MagicOcclusion::FBodySamples Samples;MagicOcclusion::BodySamples(Target,Start,Samples);
        FVector End=FVector::ZeroVector;bool Exposed=false;
        for(const FVector& Sample:Samples)
        {
            if(FVector::DistSquared(Start,Sample)>FMath::Square(Radius))continue;
            FHitResult Cover;if(!MagicOcclusion::TraceBlocker(GetWorld(),Start,Sample,Q,Cover,Shooter)){End=Sample;Exposed=true;break;}
        }
        if(!Exposed)continue;
        if(Element==EArrowElement::Ice)
        {
            FElementalIceRay R;R.Direction=(End-Start).GetSafeNormal();R.Range=FVector::Distance(Start,End)+30.f;Rays.Add(R);
        }
        else
        {
            FActorSpawnParameters P;P.Owner=Shooter;P.Instigator=Shooter;
            if(auto* Arc=GetWorld()->SpawnActor<AFPSLightningArc>(Start,FRotator::ZeroRotator,P))
                Arc->InitializeArc(Asset<UNiagaraSystem>(ElementalArrow::Chain),Start,End,Snapshot.Lightning,.4f,false);
            HitTargets.Add(Target);
            if(Model->ApplyLightningHit(Shooter,Target,Start,Snapshot.Lightning,Snapshot.Lightning.Damage,LightningRewards,true,nullptr,Snapshot.EclipseShot.Get())&&!BounceOriginTarget)
            {
                BounceOriginTarget=Target;
                BounceOriginPos=End;
            }
        }
    }
    // 专精：电弧跳跃 — 闪电箭命中后弹射至 6 m 内 1 名敌人，造成 50% 伤害（优先弹射未命中目标）。
    if(Element==EArrowElement::Lightning&&BounceOriginTarget&&Snapshot.ArcBounceRadiusCM>0.f&&Snapshot.ArcBounceDamageRatio>0.f)
    {
        FCollisionQueryParams BQ(SCENE_QUERY_STAT(ElementalArrowArcBounce),true,Shooter);
        BQ.AddIgnoredActor(this);
        if(IsValid(BounceOriginTarget))BQ.AddIgnoredActor(BounceOriginTarget);
        for(const auto& Prior:HitTargets)if(Prior.IsValid())BQ.AddIgnoredActor(Prior.Get());
        TArray<FOverlapResult> BOverlaps;
        // Ignore prior bodies only in sight queries. Previously hit enemies are fallback candidates.
        FCollisionQueryParams Search(SCENE_QUERY_STAT(ElementalArrowArcSearch),false,Shooter);
        GetWorld()->OverlapMultiByObjectType(BOverlaps,BounceOriginPos,FQuat::Identity,TargetObjects,FCollisionShape::MakeSphere(Snapshot.ArcBounceRadiusCM),Search);
        TArray<AActor*> BCandidates;
        for(const auto& O:BOverlaps)
            if(AActor* C=O.GetActor();C&&C!=BounceOriginTarget&&Enemy(C,Shooter))BCandidates.AddUnique(C);
        for(AActor* C:BCandidates)BQ.AddIgnoredActor(C);
        AActor* BestTarget=nullptr;FVector BestEnd=FVector::ZeroVector;bool bBestFresh=false;float BestDistSq=FLT_MAX;
        const float MaxDistSq=FMath::Square(Snapshot.ArcBounceRadiusCM);
        for(AActor* Cand:BCandidates)
        {
            const bool bFresh=!HitTargets.Contains(Cand);
            if(bBestFresh&&!bFresh)continue;
            MagicOcclusion::FBodySamples BSamples;MagicOcclusion::BodySamples(Cand,BounceOriginPos,BSamples);
            for(const FVector& Sample:BSamples)
            {
                const float DSq=FVector::DistSquared(BounceOriginPos,Sample);
                if(DSq>MaxDistSq)continue;
                if(bFresh==bBestFresh&&DSq>=BestDistSq)continue;
                FHitResult Cover;
                if(!MagicOcclusion::TraceBlocker(GetWorld(),BounceOriginPos,Sample,BQ,Cover,Shooter))
                {BestTarget=Cand;BestEnd=Sample;bBestFresh=bFresh;BestDistSq=DSq;break;}
            }
        }
        if(BestTarget)
        {
            FActorSpawnParameters P;P.Owner=Shooter;P.Instigator=Shooter;
            if(auto* Arc=GetWorld()->SpawnActor<AFPSLightningArc>(BounceOriginPos,FRotator::ZeroRotator,P))
                Arc->InitializeArc(Asset<UNiagaraSystem>(ElementalArrow::Chain),BounceOriginPos,BestEnd,Snapshot.Lightning,.34f,true);
            const float BounceDamage=FMath::Max(1.f,FMath::FloorToFloat(Snapshot.Lightning.Damage*Snapshot.ArcBounceDamageRatio));
            Model->ApplyLightningHit(Shooter,BestTarget,BounceOriginPos,Snapshot.Lightning,BounceDamage,LightningRewards,false,nullptr,Snapshot.EclipseShot.Get());
        }
    }
    if(Element==EArrowElement::Lightning){Model->FinishLightningCast(LightningRewards,true);bFinished=true;SetLifeSpan(1.5f);}
    else if(Rays.IsEmpty()){FinishRewards();SetLifeSpan(1.5f);}
    else SetLifeSpan(FMath::Max(2.f,Radius/Speed+2.f));
    ForceNetUpdate();
}
void AElementalArrowBurst::IceImpact(const FVector& Position,const FVector& Up,bool bSound)
{
    if(bSound)if(auto* S=Asset<USoundBase>(ElementalArrow::IceSound))ColdSteelSpatialAudio::PlayAtLocation(this, S, Position, EColdSteelAudioTier::SkillAndMagic, .45f);
    if(const auto* PC=GetWorld()->GetFirstPlayerController();PC&&PC->PlayerCameraManager)
        if(FVector::DistSquared(PC->PlayerCameraManager->GetCameraLocation(),Position)>FMath::Square(6000.f))return;
    ColdArrowBursts.RemoveAll([](const auto& FX){return !FX.IsValid()||!FX->IsActive();});
    int32 Count=0;for(const auto& FX:ColdArrowBursts)if(FX->GetWorld()==GetWorld())++Count;
    if(Count>=MaxColdArrowBursts)return;
    float Detail=1.f;
    if(auto* Fluid=GetWorld()->GetSubsystem<UFluidPresentationSubsystem>())
        Detail=float(Fluid->AllocateDetail(Position,12,bSound))/12.f;
    if(Detail<=0.f)return;
    const FRotator Frame=FRotationMatrix::MakeFromZ(Up).Rotator();
    if(auto* FX=UNiagaraFunctionLibrary::SpawnSystemAtLocation(this,Asset<UNiagaraSystem>(ElementalArrow::IceImpact),Position+Up*3.f,Frame,FVector::OneVector,true,false,ENCPoolMethod::AutoRelease))
    {
        FX->SetVariableFloat(TEXT("User.Detail"),Detail);
        FX->SetVariableFloat(TEXT("User.VariationSeed"),float(GetUniqueID()&0xffff)*.015625f+float(PresentedHits.Num()));
        FX->SetVariableFloat(TEXT("User.BurstRadius"),bSound?FMath::Clamp(Radius*.45f,25.f,100.f):18.f);
        FX->Activate(true);ColdArrowBursts.Add(FX);
    }
}
void AElementalArrowBurst::Present()
{
    if(GetNetMode()==NM_DedicatedServer||!ElementalArrow::IsElement(Element))return;
    if(!bRequestedAssets)
    {
        bRequestedAssets=true;const auto Paths=ElementalArrow::Assets();bool Ready=true;for(const auto& P:Paths)Ready&=P.ResolveObject()!=nullptr;
        auto Retain=[this,Paths]{for(const auto& P:Paths)if(auto* A=P.ResolveObject())Assets.Add(A);bAssetsReady=true;};
        if(Ready)Retain();else Load=UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths,FStreamableDelegate::CreateWeakLambda(this,Retain));
    }
    if(!bAssetsReady)return;
    if(!bPresented)
    {
        bPresented=true;
        if(Element==EArrowElement::Fire)
        {
            const float Scale=Radius/210.375f;const FRotator Rotation=FRotationMatrix::MakeFromZ(Normal).Rotator();
            if(auto* FX=UNiagaraFunctionLibrary::SpawnSystemAtLocation(this,Asset<UNiagaraSystem>(ElementalArrow::Explosion),FVector(Origin)+FVector(Normal)*8,Rotation,FVector(Scale*.765f),true,false,ENCPoolMethod::AutoRelease))
            {
                FX->SetVariableFloat(TEXT("User.SurfaceHit"),1);FX->SetVariableVec3(TEXT("User.LocalUp"),Rotation.UnrotateVector(FVector::UpVector));
                FX->SetVariableFloat(TEXT("User.ImpactGrowth"),Scale-1);
                if(auto* Budget=GetWorld()->GetSubsystem<UFluidPresentationSubsystem>())Budget->ConfigureSmoke(FX,9,false);
                FX->Activate(true);
            }
            if(auto* Wave=GetWorld()->SpawnActor<AFireballShockwave>(FVector(Origin)+FVector(Normal)*4,Rotation))Wave->Setup(Asset<UMaterialInterface>(ElementalArrow::Wave),Radius,true);
            Flash=NewObject<UPointLightComponent>(this);AddInstanceComponent(Flash);Flash->SetCastShadows(false);Flash->SetVolumetricScatteringIntensity(0);
            Flash->SetUseInverseSquaredFalloff(false);Flash->SetIntensityUnits(ELightUnits::Unitless);Flash->SetLightFalloffExponent(7.5f);Flash->SetInverseExposureBlend(0.75f);
            Flash->SetSourceRadius(12.f);Flash->SetSoftSourceRadius(24.f);Flash->SetSpecularScale(.28f);
            Flash->SetMaxDrawDistance(3200.f);Flash->SetMaxDistanceFadeRange(600.f);
            Flash->SetLightColor(FLinearColor(1,.42f,.12f));Flash->SetAttenuationRadius(FMath::Clamp(Radius*1.45f,260.f,520.f));Flash->RegisterComponent();Flash->SetWorldLocation(FVector(Origin)+FVector(Normal)*25);
            if(auto* S=Asset<USoundBase>(ElementalArrow::FireSound))ColdSteelSpatialAudio::PlayAtLocation(this, S, Origin, EColdSteelAudioTier::SkillAndMagic, .72f);
            if(EmbersDuration>0.f&&EmbersRadiusCM>0.f)
            {
                if(auto* GroundSys=Asset<UNiagaraSystem>(ElementalArrow::EmbersGround))
                {
                    const FRotator GroundRot=FRotationMatrix::MakeFromZ(EmbersNormal).Rotator();
                    if(auto* GFX=UNiagaraFunctionLibrary::SpawnSystemAtLocation(this,GroundSys,FVector(EmbersOrigin)+FVector(EmbersNormal)*2.f,GroundRot,FVector::OneVector,false,false,ENCPoolMethod::None))
                    {
                        GFX->SetVariableFloat(TEXT("User.Radius"),EmbersRadiusCM);
                        GFX->SetVariableFloat(TEXT("User.FuelLevel"),1.f);
                        GFX->SetVariableFloat(TEXT("User.VisualFade"),1.f);
                        GFX->SetVariableFloat(TEXT("User.FieldAge"),0.f);
                        GFX->SetVariableFloat(TEXT("User.FieldDuration"),FMath::Max(1.f,EmbersDuration));
                        GFX->SetVariableVec3(TEXT("User.Wind"),FVector::ZeroVector);
                        GFX->SetVariableVec4(TEXT("User.ViewEye"),FVector4(900.f,-1200.f,430.f,.25f));
                        GFX->SetCastShadow(false);
                        GFX->SetSystemFixedBounds(FBox(FVector(-EmbersRadiusCM*1.35f,-EmbersRadiusCM*1.35f,-120.f),FVector(EmbersRadiusCM*1.35f,EmbersRadiusCM*1.35f,450.f)));
                        GFX->Activate(true);
                        EmbersFX=GFX;
                    }
                }
            }
        }
        else if(Element==EArrowElement::Ice)IceImpact(Origin,Normal,true);
        else
        {
            FActorSpawnParameters P;P.Owner=GetInstigator();P.Instigator=GetInstigator();
            if(auto* Arc=GetWorld()->SpawnActor<AFPSLightningArc>(Origin,FRotator::ZeroRotator,P))
            {Arc->SetReplicates(false);FLightningCast C;C.Duration=.18f;C.Fade=.12f;Arc->InitializeArc(Asset<UNiagaraSystem>(ElementalArrow::Chain),FVector(Origin)-FVector::UpVector*40,FVector(Origin)+FVector::UpVector*50,C,.28f,false);}
        }
    }
}
void AElementalArrowBurst::TickEmbers(float Age,float Delta)
{
    if(Element!=EArrowElement::Fire||EmbersDuration<=0.f||EmbersRadiusCM<=0.f)return;
    if(HasAuthority()&&Cast.bEmbers&&Age<=EmbersDuration)
    {
        EmbersCheckAge+=Delta;
        if(EmbersCheckAge>=.25f)
        {
            EmbersCheckAge=0.f;
            if(APawn* Shooter=GetInstigator())
            {
                const int32 Stacks=FMath::Clamp(Cast.EmbersStacks,1,5);
                for(AActor* Target:FireMagic::GroundTargets(Shooter,EmbersOrigin,EmbersNormal,EmbersRadiusCM))
                {
                    if(!Enemy(Target,Shooter))continue;
                    if(const float* Last=EmbersBurnedAt.Find(Target);Last&&Age-*Last<1.5f)continue;
                    EmbersBurnedAt.Add(Target,Age);
                    if(auto* S=UCombatStatusFormula::GetOrAdd(Target))
                        S->AddBurn(Shooter,Cast.EmbersBurnMagicAttack,Stacks,3.5f,.25f,.5f);
                }
            }
        }
    }
    if(EmbersFX&&GetNetMode()!=NM_DedicatedServer)
    {
        const float TotalDuration=FMath::Max(1.f,EmbersDuration);
        const float Remaining=FMath::Max(0.f,TotalDuration-Age);
        EmbersWindAge+=Delta;
        if(EmbersWindAge>=.2f)
        {
            EmbersWindAge=0.f;
            auto* Budget=GetWorld()->GetSubsystem<UFluidPresentationSubsystem>();
            const FVector Wind=Budget?Budget->WindAt(EmbersOrigin).GetClampedToMaxSize(120.f):FVector::ZeroVector;
            EmbersFX->SetVariableVec3(TEXT("User.Wind"),Wind);
            FVector Eye;double FovScale=1.;
            if(VillagePresentationView::ClosestEye(*GetWorld(),EmbersOrigin,EmbersRadiusCM,Eye,FovScale))
            {
                const FVector LocalEye=EmbersFX->GetComponentTransform().InverseTransformPosition(Eye);
                EmbersFX->SetVariableVec4(TEXT("User.ViewEye"),FVector4(LocalEye,.25*FovScale));
            }
        }
        EmbersFX->SetVariableFloat(TEXT("User.FieldAge"),Age);
        EmbersFX->SetVariableFloat(TEXT("User.FieldDuration"),TotalDuration);
        EmbersFX->SetVariableFloat(TEXT("User.FuelLevel"),FMath::SmoothStep(0.f,1.f,Remaining));
        EmbersFX->SetVariableFloat(TEXT("User.VisualFade"),FMath::Clamp(Remaining/.35f,0.f,1.f));
    }
}
void AElementalArrowBurst::FinishRewards()
{if(bFinished)return;bFinished=true;if(Model.IsValid())Model->FinishIceSpikeCast(Rewards,true);}
void AElementalArrowBurst::FinishForRemoval()
{
    if(!HasAuthority())return;
    if(Element==EArrowElement::Ice)FinishRewards();
    Destroy();
}
void AElementalArrowBurst::Tick(float Delta)
{
    Super::Tick(Delta);if(Element==EArrowElement::None)return;
    const auto* GS=GetWorld()->GetGameState();const double Now=GS?GS->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds();
    const float Age=FMath::Max(0.f,float(Now-StartedAt));
    if(HasAuthority()&&Element==EArrowElement::Ice&&!bFinished)
    {
        const FVector Start=FVector(Origin)+FVector(Normal)*4;bool Active=false;
        FFPSAttackQuery Q(SCENE_QUERY_STAT(ElementalIceFlight),true,GetInstigator());Q.AddIgnoredActor(this);if(SeedTarget.IsValid())Q.AddIgnoredActor(SeedTarget.Get());
        for(const auto& T:HitTargets)if(T.IsValid())Q.AddIgnoredActor(T.Get());
        for(auto& R:Rays)
        {
            if(R.EndTime>=0)continue;
            float Distance=FMath::Min(SimulatedAge*Speed,R.Range),EndDistance=FMath::Min(Age*Speed,R.Range);
            while(Distance<EndDistance)
            {
                const float Next=FMath::Min(Distance+60.f,EndDistance);FHitResult Hit;
                if(RangedAttackQuery::SweepSingle(GetWorld(),GetInstigator(),Hit,Start+FVector(R.Direction)*Distance,Start+FVector(R.Direction)*Next,FQuat::Identity,ECC_Visibility,FCollisionShape::MakeSphere(3.f),Q))
                {
                    R.End=Hit.ImpactPoint;R.Normal=Hit.ImpactNormal;R.EndTime=Age;R.bHit=true;
                    if(auto* Target=Hit.GetActor();Target&&!HitTargets.Contains(Target))
                    {
                        HitTargets.Add(Target);Q.AddIgnoredActor(Target);
                        const auto* PreS=Target->FindComponentByClass<UCombatStatusFormula>();
                        const bool bWasChilled=Cast.FreezeSeconds>0.f&&PreS&&PreS->ChillCount()>0;
                        if(Model.IsValid())Model->ApplyIceSpikeHit(GetInstigator(),Hit,Cast.Ice,Rewards,Cast.EclipseShot.Get());
                        if(bWasChilled&&IsValid(Target))
                        {
                            const auto* C=Target->FindComponentByClass<UMonsterCombatComponent>();
                            if((C&&!C->IsDead())||UnknownSpell::IsCaster(GetInstigator()))
                                if(auto* S=UCombatStatusFormula::GetOrAdd(Target))
                                    S->TryApplyElementalArrowFreeze(Cast.FreezeSeconds,Cast.FreezePerTargetCooldown);
                        }
                    }
                    ForceNetUpdate();break;
                }
                Distance=Next;
            }
            if(R.EndTime<0&&EndDistance>=R.Range){R.EndTime=Age;R.End=Start+FVector(R.Direction)*R.Range;ForceNetUpdate();}
            Active|=R.EndTime<0;
        }
        SimulatedAge=Age;if(!Active)FinishRewards();
    }
    Present();
    TickEmbers(Age,Delta);
    if(Flash)
    {
        const float BlastFlash=4.2f*FMath::Max(0.f,1.f-Age/.24f);
        const float EmbersGlow=EmbersDuration>0.f?1.35f*FMath::SmoothStep(0.f,.6f,FMath::Max(0.f,EmbersDuration-Age)):0.f;
        const float Intensity=FMath::Max(BlastFlash,EmbersGlow);
        Flash->SetIntensity(Intensity);
        const bool bVisible=Intensity>.005f;
        if(Flash->IsVisible()!=bVisible)Flash->SetVisibility(bVisible);
    }
    // Keep the authority's existing swept hit timing, represented by cold puffs
    // at contacts rather than visible ice-cone projectiles.
    for(int32 I=0;GetNetMode()!=NM_DedicatedServer&&bAssetsReady&&I<Rays.Num();++I)
    {
        const auto& R=Rays[I];const bool Ended=R.EndTime>=0;
        if(Ended&&R.bHit&&!PresentedHits.Contains(I)){PresentedHits.Add(I);IceImpact(R.End,R.Normal,false);}
    }
}
void AElementalArrowBurst::EndPlay(const EEndPlayReason::Type Reason)
{
    if(HasAuthority()&&Element==EArrowElement::Ice)FinishRewards();
    if(EmbersFX){EmbersFX->Deactivate();EmbersFX->DestroyComponent();EmbersFX=nullptr;}
    if(Load)Load->CancelHandle();Super::EndPlay(Reason);
}
