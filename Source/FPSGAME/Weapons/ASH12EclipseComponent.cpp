#include "ASH12EclipseComponent.h"
#include "../Skills/IlluminationMarkComponent.h"
#include "ASH12Eclipse.h"
#include "../FPSGAMECharacter.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/WeaponDamageTypes.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Props/FPSPracticeTarget.h"
#include "../Skills/ColdSteelSkillTypes.h"
#include "../Skills/ElementalArrowTypes.h"
#include "../Skills/HolyLightTargets.h"
#include "../Skills/MagicOcclusion.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundAttenuation.h"

UASH12EclipseComponent::UASH12EclipseComponent()
{
    PrimaryComponentTick.bCanEverTick=false;
    SetIsReplicatedByDefault(true);
}

void UASH12EclipseComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UASH12EclipseComponent,State);
}

void UASH12EclipseComponent::Equip(const FString& Instance)
{
    if(Equipped==Instance)return;
    Equipped=Instance;
    if(GetOwner()->HasAuthority())
    {
        State.Instance=Instance;
        State.bBlast=false;
        Publish();
    }
    else RefreshLight();
}

void UASH12EclipseComponent::Publish()
{
    State.Units=Stored.FindRef(State.Instance);
    if(State.Units<3)State.bBlast=false;
    RefreshLight();
    GetOwner()->ForceNetUpdate();
}

void UASH12EclipseComponent::OnRep_State()
{
    RefreshLight();
}

void UASH12EclipseComponent::RefreshLight()
{
    if(GetNetMode()==NM_DedicatedServer || !GetOwner())return;
    TInlineComponentArray<USkeletalMeshComponent*> Meshes(GetOwner());
    for(auto* Mesh:Meshes)
        if(ASH12Eclipse::InstalledOn(Mesh))
            Mesh->SetCustomPrimitiveDataFloat(24,State.Units/60.f);
}

bool UASH12EclipseComponent::Toggle()
{
    if(!Selected() || State.Instance!=Equipped || State.Units<3)return false;
    ServerMode(Equipped,!State.bBlast);
    return true;
}

void UASH12EclipseComponent::ServerMode_Implementation(const FString& Instance,bool bEnable)
{
    const auto* Pawn=Cast<AFPSGAMECharacter>(GetOwner());
    if(!Pawn || !Selected() || Equipped!=Instance || Pawn->GetActiveWeaponInstance()!=Instance ||
        State.Instance!=Instance || !Pawn->HasInventoryWeapon() || Pawn->IsReloading() ||
        Pawn->IsTraversing() || Pawn->IsCastBlockingLeftHandAction())return;
    if(const auto* HP=Pawn->FindComponentByClass<UFPSCombatHealthComponent>();HP && HP->IsDead())return;
    const bool bNext=bEnable && State.Units>=3;
    if(State.bBlast==bNext)return;
    State.bBlast=bNext;
    Publish();
}

bool UASH12EclipseComponent::Launch(uint32 Sequence,const FColdSteelSkillShot& Shot,float BaseDamage)
{
    if(!GetOwner()->HasAuthority() || !Selected() || Shot.ItemInstance!=Equipped ||
        Shot.ItemDefinition!=ASH12Eclipse::Weapon || !Sequence || Pending.Contains(Sequence))return false;
    const double Now=GetWorld()->GetTimeSeconds();
    if(Pending.Num()>=64)
        for(auto It=Pending.CreateIterator();It;++It)
            if(It.Value().Expiry<Now)It.RemoveCurrent();
    if(Pending.Num()>=1024)return false;
    auto& Ticket=Pending.Add(Sequence);
    Ticket.Instance=Equipped;
    Ticket.Expiry=Now+60.;
    if(!Explosive() || State.Units<3)return false;
    Ticket.Blast=MakeShared<FColdSteelSkillShot>(Shot);
    // Additional area damage only. The original contact is resolved separately.
    Ticket.Damage=BaseDamage*2.25f;
    Stored.Add(Equipped,State.Units-3);
    Publish();
    return true;
}

bool UASH12EclipseComponent::HasBlast(uint32 Sequence) const
{
    const auto* Ticket=Pending.Find(Sequence);
    return Ticket && Ticket->Blast.IsValid() && Ticket->Expiry>=GetWorld()->GetTimeSeconds();
}

bool UASH12EclipseComponent::IsTarget(AActor* Actor)
{
    return IsValid(Actor) && (Actor->IsA<APawn>() || Actor->IsA<AFPSPracticeTarget>() ||
        Actor->FindComponentByClass<UMonsterCombatComponent>()!=nullptr);
}

bool UASH12EclipseComponent::Surface(const FHitResult& Hit)
{
    const auto* C=Hit.GetComponent();
    if(!Hit.bBlockingHit || !C || C->ComponentHasTag(TEXT("Water")) || C->ComponentHasTag(TEXT("Grass")))return false;
    const auto Channel=C->GetCollisionObjectType();
    return Channel==ECC_WorldStatic || Channel==ECC_WorldDynamic || Channel==ECC_PhysicsBody || Channel==ECC_Destructible;
}

void UASH12EclipseComponent::Contact(uint32 Sequence,const FString& Instance,const FHitResult& Hit,bool bConfirmedTarget)
{
    const auto* Found=Pending.Find(Sequence);
    if(!Found || Found->Instance!=Instance || Found->Expiry<GetWorld()->GetTimeSeconds())return;
    if(!bConfirmedTarget && !(Found->Blast && (IsTarget(Hit.GetActor()) || Surface(Hit))))return;
    // Remove before dispatching damage. Penetration, repeated reports and secondary effects cannot spend this twice.
    FTicket Ticket;
    Pending.RemoveAndCopyValue(Sequence,Ticket);
    if(Ticket.Blast)
    {
        Detonate(Ticket,Hit,bConfirmedTarget && !HolyLightTargets::IsFriendly(Hit.GetActor()));
        return;
    }
    auto& Units=Stored.FindOrAdd(Instance);
    Units=FMath::Min(60,int32(Units)+4);
    if(State.Instance==Instance && State.Units!=Units)Publish();
}

void UASH12EclipseComponent::Detonate(const FTicket& Ticket,const FHitResult& Hit,bool bConfirmedDirect)
{
    auto* Shooter=Cast<AFPSGAMECharacter>(GetOwner());
    if(!Shooter || !Shooter->HasAuthority() || Ticket.Damage<=0.f)return;
    const FVector N=Hit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER,FVector::UpVector);
    const FVector Origin=Hit.ImpactPoint+N*4.f;
    // A lethal direct hit can already have removed the victim from the overlap.
    bool bConfirmedHit=bConfirmedDirect;
    constexpr float Radius=200.f;
    auto* World=GetWorld();
    ColdSteelAuthority::FScope Scope(ColdSteelAuthority::ForPawn(Shooter));
    FCollisionQueryParams Query(SCENE_QUERY_STAT(EclipseBurst),false,Shooter);
    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_Pawn);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    Objects.AddObjectTypesToQuery(ECC_PhysicsBody);
    Objects.AddObjectTypesToQuery(ECC_WorldStatic);
    TArray<FOverlapResult> Overlaps;
    World->OverlapMultiByObjectType(Overlaps,Origin,FQuat::Identity,Objects,FCollisionShape::MakeSphere(Radius),Query);
    TSet<AActor*> Seen;
    const auto& Shot=*Ticket.Blast;
    auto DamageOne=[&](AActor* Actor,bool bDirect)
    {
        if(!IsValid(Actor) || Actor==Shooter || Seen.Contains(Actor) || HolyLightTargets::IsFriendly(Actor))return;
        Seen.Add(Actor);
        const auto* Combat=Actor->FindComponentByClass<UMonsterCombatComponent>();
        if(Combat?Combat->IsDead():!Actor->IsA<AFPSPracticeTarget>())return;
        float Distance=0.f;
        if(!bDirect && !MagicOcclusion::BlastExposure(World,Shooter,Actor,Origin,Radius,Query,Distance))return;
        const FVector Dir=bDirect?-N:(Actor->GetActorLocation()-Origin).GetSafeNormal();
        const FVector Point=bDirect?FVector(Hit.ImpactPoint):Actor->GetActorLocation();
        FHitResult Splash(Actor,Cast<UPrimitiveComponent>(Actor->GetRootComponent()),Point,-Dir);
        Splash.TraceStart=Origin; Splash.TraceEnd=Point;
        const bool Guaranteed=UIlluminationMarkComponent::IsCalibrated(Actor);
        const float ContactDamage=Ticket.Damage*(Guaranteed?1.f+FMath::Max(0.f,Shot.CriticalDamageBonus):1.f);
        CombatFormulaRuntime::WeaponHit Context;
        Context.Target=Actor;
        Context.Incoming=Shot.DamagePanel.Total()>0. ? Shot.DamagePanel.Scaled(ContactDamage/Shot.DamagePanel.Total())
            : FWeaponDamageParts{ContactDamage,0.,0.,0.};
        Context.PhysicalPenetration=Shot.ArmorPenetration;
        Context.MagicPenetration=Shot.MagicPenetration;
        float Applied=0.f;
        {
            TGuardValue<CombatFormulaRuntime::WeaponHit*> Guard(CombatFormulaRuntime::ActiveWeaponHit,&Context);
            Applied=UGameplayStatics::ApplyPointDamage(Actor,ContactDamage,Dir,Splash,Shooter->GetController(),Shooter,nullptr);
        }
        if(Applied>0.f)bConfirmedHit=true;
        if(Applied>0.f && IsValid(Actor))
        {
            FWeaponDamageResult Receipt;
            Receipt.bResolved=true;
            Receipt.bCritical=Guaranteed;
            Receipt.bKilled=(IsValid(Combat) && Combat->IsDead()) || Actor->IsActorBeingDestroyed();
            Receipt.Applied=(Context.bResolved?Context.Mitigated:Context.Incoming).LimitedTo(Applied);
            Shooter->NotifyConfirmedWeaponHit(Actor,Applied,&Receipt,true);
        }
    };
    DamageOne(Hit.GetActor(),true);
    for(const auto& Overlap:Overlaps)DamageOne(Overlap.GetActor(),false);
    MulticastImpact(Origin,N,bConfirmedHit);
}

void UASH12EclipseComponent::MulticastImpact_Implementation(FVector_NetQuantize10 Point,FVector_NetQuantizeNormal Normal,bool bConfirmedHit)
{
    if(GetNetMode()==NM_DedicatedServer)return;
    if(bConfirmedHit)OnConfirmedBlast.ExecuteIfBound();
    if(!ImpactEffect)ImpactEffect=LoadObject<UNiagaraSystem>(nullptr,ElementalArrow::Explosion);
    if(ImpactEffect)
        if(auto* Flash=UNiagaraFunctionLibrary::SpawnSystemAtLocation(this,ImpactEffect,Point,Normal.Rotation(),
            FVector(.58f),true,false,ENCPoolMethod::AutoRelease,true))
        {
            Flash->SetVariableFloat(TEXT("User.ImpactGrowth"),.64f);
            Flash->Activate(true);
        }
    if(!ImpactSound)ImpactSound=LoadObject<USoundBase>(nullptr,ElementalArrow::FireSound);
    if(!ImpactSound)return;
    // Respect authored attenuation, but never broadcast an unattenuated world
    // impact to every client. The shooter's confirmation remains a local cue.
    if(!ImpactAttenuation && !ImpactSound->GetAttenuationSettingsToApply())
    {
        ImpactAttenuation=NewObject<USoundAttenuation>(this);
        auto& Settings=ImpactAttenuation->Attenuation;
        Settings.bAttenuate=true;
        Settings.bSpatialize=true;
        Settings.AttenuationShape=EAttenuationShape::Sphere;
        Settings.AttenuationShapeExtents=FVector(160.f);
        Settings.FalloffDistance=2800.f;
    }
    UGameplayStatics::PlaySoundAtLocation(this,ImpactSound,Point,.36f,1.28f,0.f,ImpactAttenuation);
}
