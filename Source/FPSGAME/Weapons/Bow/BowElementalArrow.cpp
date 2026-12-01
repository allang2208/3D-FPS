#include "BowArrow.h"
#include "../../Skills/ElementalArrowVisual.h"
#include "../../Skills/ElementalArrowBurst.h"
#include "Engine/World.h"
#include "Components/SceneComponent.h"

void ABowArrow::SetElementalCast(const FElementalArrowCast& Snapshot)
{
    ExtraElementalCasts.Reset();
    ElementalCast=Snapshot;
    Presentation.Element=Snapshot.Element;
    Presentation.bTriElementFused=false;
    if(Snapshot.Element==EArrowElement::Fire){Presentation.bFlameArmor=false;StopFlameVisual();}
    ForceNetUpdate();
}
void ABowArrow::SetElementalCasts(const TArray<FElementalArrowCast>& Snapshots)
{
    ExtraElementalCasts.Reset();
    if(Snapshots.IsEmpty()){SetElementalCast(FElementalArrowCast{});return;}
    ElementalCast=Snapshots[0];
    for(int32 I=1;I<Snapshots.Num();++I)
        if(ElementalArrow::IsElement(Snapshots[I].Element))ExtraElementalCasts.Add(Snapshots[I]);
    Presentation.Element=ElementalCast.Element;
    Presentation.bTriElementFused=ExtraElementalCasts.Num()>0;
    if(Presentation.bTriElementFused||ElementalCast.Element==EArrowElement::Fire)
    {Presentation.bFlameArmor=false;StopFlameVisual();}
    ForceNetUpdate();
}
void ABowArrow::UpdateElementVisual(float Delta)
{
    if(Presentation.bAuroraBeam||bStuck||bElementBurst||!ElementalArrow::IsElement(Presentation.Element))
    {if(ElementVisual)ElementVisual->Clear();return;}
    if(!ElementVisual){ElementVisual=NewObject<UElementalArrowVisual>(this);ElementVisual->RegisterComponent();}
    const FVector Tip=GetActorLocation();
    ElementVisual->Update(Presentation.Element,Tip-GetActorForwardVector()*Presentation.Length,Tip,Delta,true,true,Root,Presentation.bTriElementFused);
}
void ABowArrow::BurstElement(const FHitResult& Hit)
{
    if(!HasAuthority()||bElementBurst||!ElementalArrow::IsElement(ElementalCast.Element))return;
    bElementBurst=true;if(ElementVisual)ElementVisual->Clear();ForceNetUpdate();
    auto LaunchBurst=[&](FElementalArrowCast& CastCopy)
    {
        if(!ElementalArrow::IsElement(CastCopy.Element))return;
        CastCopy.EclipseShot = EclipseShot;
        FActorSpawnParameters P;P.Owner=GetInstigator();P.Instigator=GetInstigator();P.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        if(auto* Burst=GetWorld()->SpawnActor<AElementalArrowBurst>(Hit.ImpactPoint,FRotator::ZeroRotator,P))Burst->Launch(GetInstigator(),CastCopy,Hit);
    };
    LaunchBurst(ElementalCast);
    for(auto& Extra:ExtraElementalCasts)LaunchBurst(Extra);
}
