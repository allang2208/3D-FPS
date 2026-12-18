#include "QBZ191VentComponent.h"
#include "QBZ191Argent.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Combat/WeaponDamageTypes.h"
#include "../WorldGeneration/VillageSmartTurret.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "GameFramework/GameStateBase.h"
#include "Engine/World.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "Net/UnrealNetwork.h"

namespace ArgentVent
{
    constexpr double Sweep=6.*.115;
    constexpr double Cycle=Sweep+.92;
    constexpr float Tail=2.35f;
    const FName Slot(TEXT("M_Argent_Scales"));
    const FName Timer(TEXT("VentAge"));
    const FName Axis(TEXT("VentLift"));
    const FName Bone(TEXT("WPN_root"));

    // Carry the wave through a stack change without restarting the first plate.
    double AdvancePhase(const FQBZ191OverloadSample& S,double To)
    {
        const double Speed=1.+.18*(int32(S.Stacks)-1);
        return FMath::Fmod(S.Phase+FMath::Max(0.,To-S.PhaseAt)*Speed,Cycle);
    }
    void Decay(FQBZ191OverloadSample& S,double Now)
    {
        // Also handles a stowed weapon, late join or a delayed network update.
        while(S.Stacks && Now>=S.NextDrop)
        {
            S.Phase=AdvancePhase(S,S.NextDrop);
            S.PhaseAt=S.NextDrop;
            --S.Stacks;
            S.NextDrop+=UQBZ191VentComponent::SecondsPerStack;
        }
    }
    int32 Count(const FQBZ191OverloadSample& S,double Now)
    {
        if(!S.Stacks || Now<S.NextDrop)return S.Stacks;
        return FMath::Max(0,int32(S.Stacks)-1-FMath::FloorToInt((Now-S.NextDrop)/UQBZ191VentComponent::SecondsPerStack));
    }
}

UQBZ191VentComponent::UQBZ191VentComponent()
{
    SetIsReplicatedByDefault(true);
    PrimaryComponentTick.bCanEverTick=true;
    PrimaryComponentTick.bStartWithTickEnabled=false;
    PrimaryComponentTick.TickGroup=TG_PostPhysics;
}

void UQBZ191VentComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UQBZ191VentComponent,Overload);
}

double UQBZ191VentComponent::Clock() const
{
    const UWorld* World=GetWorld();
    const auto* GS=World?World->GetGameState():nullptr;
    return GS?GS->GetServerWorldTimeSeconds():(World?World->GetTimeSeconds():0.);
}

bool UQBZ191VentComponent::Selected(const FString& Definition,const TMap<FString,FString>& Parts)
{
    return Definition==TEXT("ue_qbz191") && Parts.FindRef(TEXT("body"))==QBZ191Argent::Id;
}

void UQBZ191VentComponent::Equip(const FString& Instance)
{
    if(!GetOwner()->HasAuthority() || Overload.Instance==Instance)return;
    const double Now=Clock();
    for(auto It=Holstered.CreateIterator();It;++It)
        if(!ArgentVent::Count(It.Value(),Now))It.RemoveCurrent();
    if(!Overload.Instance.IsEmpty() && ArgentVent::Count(Overload,Now))
        Holstered.Add(Overload.Instance,Overload);
    Overload=FQBZ191OverloadSample();
    if(!Instance.IsEmpty())Holstered.RemoveAndCopyValue(Instance,Overload);
    Overload.Instance=Instance;
    ArgentVent::Decay(Overload,Now);
    OnRep_Overload();
    GetOwner()->ForceNetUpdate();
}

void UQBZ191VentComponent::ConfirmedKill(const FString& Instance)
{
    if(Instance.IsEmpty() || !GetOwner()->HasAuthority())return;
    const double Now=Clock();
    // A round can arrive after a switch. Credit only the original weapon.
    const bool Equipped=Overload.Instance==Instance;
    FQBZ191OverloadSample& S=Equipped?Overload:Holstered.FindOrAdd(Instance);
    S.Instance=Instance;
    ArgentVent::Decay(S,Now);
    S.Phase=S.Stacks?ArgentVent::AdvancePhase(S,Now):0.;
    S.PhaseAt=Now;
    S.Stacks=uint8(FMath::Min(MaxStacks,int32(S.Stacks)+1));
    S.NextDrop=Now+SecondsPerStack;
    if(Equipped)
    {
        OnRep_Overload();
        GetOwner()->ForceNetUpdate();
    }
}

uint8 UQBZ191VentComponent::StacksFor(const FString& Instance) const
{
    if(!Overload.Stacks || Instance.IsEmpty() || Instance!=Overload.Instance)return 0;
    return uint8(ArgentVent::Count(Overload,Clock()));
}

int32 UQBZ191VentComponent::GetBuff(float& Remaining) const
{
    Remaining=0.f;
    if(!Overload.Stacks)return 0;
    const auto* Pawn=Cast<AFPSGAMECharacter>(GetOwner());
    if(Pawn && Pawn->IsLocallyControlled() && (Pawn->GetActiveWeaponInstance()!=Overload.Instance ||
        !Pawn->HasInventoryWeapon() || !QBZ191Argent::On(Pawn->AKMViewmodel)))return 0;
    const double Now=Clock();
    const int32 Stacks=ArgentVent::Count(Overload,Now);
    if(Stacks)Remaining=float(Overload.NextDrop-Now+(Overload.Stacks-Stacks)*SecondsPerStack);
    return Stacks;
}

double UQBZ191VentComponent::IntervalScale(const FString& Instance) const
{
    // The catalog already divides by 1.15. A full stack is +40% vs base.
    return BaseSpeed/(BaseSpeed+BonusPerStack*StacksFor(Instance));
}

void UQBZ191VentComponent::ApplyPhysical(FWeaponDamageParts& Damage,uint8 Stacks)
{
    if(!Stacks)return;
    const double Scale=1.+BonusPerStack*FMath::Min(int32(Stacks),MaxStacks);
    Damage.BasePhysical*=Scale;
    Damage.AddedPhysical*=Scale;
}

void UQBZ191VentComponent::OnRep_Overload()
{
    if(GetNetMode()==NM_DedicatedServer)return;
    if(SourceInstance!=Overload.Instance)Finish();
    if(!ArgentVent::Count(Overload,Clock())){Finish();return;}
    SourceInstance=Overload.Instance;
    VisualSample=Overload;
    RebindAt=0.;
    SetComponentTickEnabled(true);
}

void UQBZ191VentComponent::DetachEffect()
{
    if(Driver)
    {
        Driver->SetScalarParameterValue(ArgentVent::Timer,8.f);
        auto* Host=BoundHost.Get();
        if(bRestore && QBZ191Argent::On(Host) && MaterialIndex!=INDEX_NONE && Host->GetMaterial(MaterialIndex)==Driver)
            Host->SetMaterial(MaterialIndex,Previous);
    }
    for(const auto& Jet:Jets)if(IsValid(Jet.Get()))Jet->DestroyComponent();
    Jets.Reset();
    bEmitting=false;
    Driver=nullptr;
    Previous=nullptr;
    MaterialIndex=INDEX_NONE;
    BoundHost.Reset();
    bRestore=false;
}

void UQBZ191VentComponent::Finish()
{
    DetachEffect();
    DisplayStacks=0.f;
    SourceInstance.Reset();
    RebindAt=0.;
    SetComponentTickEnabled(false);
}

void UQBZ191VentComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    Finish();
    Holstered.Reset();
    Super::EndPlay(Reason);
}

void UQBZ191VentComponent::TickComponent(float Dt,ELevelTick Kind,FActorComponentTickFunction* Fn)
{
    Super::TickComponent(Dt,Kind,Fn);
    const double Now=Clock();
    auto& S=VisualSample;
    ArgentVent::Decay(S,Now);
    if(!S.Stacks)
    {
        if(Driver && DisplayStacks>0.f)Driver->SetScalarParameterValue(ArgentVent::Timer,8.f);
        DisplayStacks=0.f;
        // Stop births once. Existing wisps continue until their lifetime ends.
        StopEmission();
        if(Jets.IsEmpty() || Now>=S.NextDrop-SecondsPerStack+ArgentVent::Tail)Finish();
        return;
    }
    if(Now<RebindAt)return;
    auto* Pawn=Cast<AFPSGAMECharacter>(GetOwner());
    auto* Body=Pawn?Pawn->FindComponentByClass<UFPSPlayerBodyComponent>():nullptr;
    const bool Local=Pawn && Pawn->IsLocallyControlled();
    const bool First=Local && (!Body || !Body->IsThirdPersonViewEnabled());
    auto Usable=[](USkinnedMeshComponent* M)
    {
        return IsValid(M) && QBZ191Argent::On(M) && M->IsVisible() && !M->bHiddenInGame;
    };
    if((Local && (!Pawn->HasInventoryWeapon() || Pawn->GetActiveWeaponInstance()!=SourceInstance))
        || (!First && Body && !Body->DisplayedWeaponInstance().IsEmpty() && Body->DisplayedWeaponInstance()!=SourceInstance))
    {
        DetachEffect();RebindAt=Now+.14;return;
    }
    auto* Host=BoundHost.Get();
    if(!Usable(Host) || First!=bFirst || !Driver || Host->GetMaterial(MaterialIndex)!=Driver)
    {
        DetachEffect();
        Host=nullptr;
        if(First)Host=Pawn->AKMViewmodel;
        else if(Body)
        {
            TArray<FFPSWeatherWeaponMesh> Parts;
            Body->GetWeatherWeaponMeshes(Parts,true);
            for(const auto& Part:Parts)
            {
                if(Part.Instance!=SourceInstance)continue;
                auto* Candidate=Cast<USkinnedMeshComponent>(Part.Mesh);
                if(Usable(Candidate)){Host=Candidate;break;}
            }
        }
        else if(const auto* Turret=Cast<AVillageSmartTurret>(GetOwner());
            Turret && Turret->GetMountedWeapon().InstanceId==SourceInstance)
        {
            TInlineComponentArray<UPoseableMeshComponent*> Meshes(GetOwner());
            for(auto* Candidate:Meshes)if(Usable(Candidate)){Host=Candidate;break;}
        }
        if(!Usable(Host)){RebindAt=Now+.14;return;}
        MaterialIndex=Host->GetMaterialIndex(ArgentVent::Slot);
        if(MaterialIndex==INDEX_NONE){RebindAt=Now+.5;return;}
        bFirst=First;
        BoundHost=Host;
        Previous=Host->GetMaterial(MaterialIndex);
        Driver=Cast<UMaterialInstanceDynamic>(Previous.Get());
        if(!Driver)
        {
            Driver=Host->CreateDynamicMaterialInstance(MaterialIndex);
            bRestore=true;
        }
        if(!Driver){RebindAt=Now+.5;return;}
    }
    const FTransform Root=Host->GetSocketTransform(ArgentVent::Bone);
    const float Aim=First?FMath::Clamp(Pawn->GetWeaponADSFactor(),0.f,1.f):0.f;
    DisplayStacks=FMath::FInterpTo(DisplayStacks,float(S.Stacks),Dt,12.f);
    const float Boost=FMath::Clamp((DisplayStacks-1.f)*.25f,0.f,1.f);
    const float Phase=float(ArgentVent::AdvancePhase(S,Now));
    // Travel mainly up, with a small forward component so the lower rear lip opens.
    const FVector Offset=Root.TransformVectorNoScale(FVector(0,.205+.074*Boost,.345+.29*Boost)*(1.-.23*Aim));
    Driver->SetVectorParameterValue(ArgentVent::Axis,FLinearColor(Offset.X,Offset.Y,Offset.Z,0));
    Driver->SetScalarParameterValue(ArgentVent::Timer,Phase);
    UpdateJets(Host,Root,Aim,Phase,Boost);
}

void UQBZ191VentComponent::StopEmission()
{
    if(!bEmitting)return;
    for(const auto& Jet:Jets)if(IsValid(Jet.Get()))Jet->SetVariableFloat(TEXT("User.SpawnRate"),0.f);
    bEmitting=false;
}

void UQBZ191VentComponent::UpdateJets(USkinnedMeshComponent* Host,const FTransform& Root,float Aim,float Phase,float Boost)
{
    // One short, high-velocity release sweeps across seven opening seams.
    // Keep the two emitters alive between waves. Never restart existing wisps.
    constexpr float Start=.20f, End=1.16f;
    if(Phase<Start || Phase>=End)
    {
        StopEmission();
        return;
    }
    if(!bTriedSteam)
    {
        bTriedSteam=true;
        Steam=LoadObject<UNiagaraSystem>(nullptr,QBZ191Argent::Steam);
    }
    if(!Steam)return;
    const float Cursor=FMath::Clamp((Phase-.355f)/.115f,0.f,6.f);
    const int32 Lane=FMath::RoundToInt(Cursor);
    const float Peak=1.f-FMath::SmoothStep(.065f,.5f,FMath::Abs(Cursor-Lane));
    const float Envelope=FMath::SmoothStep(Start,.30f,Phase)*(1.f-FMath::SmoothStep(1.04f,End,Phase));
    const float Strength=Envelope*(.58f+.42f*Peak);
    const FVector Carry=GetOwner()->GetVelocity().GetClampedToMaxSize(420.)*.23;
    if(Jets.IsEmpty())Jets.SetNum(2);
    for(int32 I=0;I<2;++I)
    {
        auto* Jet=Jets[I].Get();
        if(!IsValid(Jet))
        {
            Jet=NewObject<UNiagaraComponent>(GetOwner());
            GetOwner()->AddInstanceComponent(Jet);
            Jet->SetAutoActivate(false);
            Jet->SetAutoDestroy(false);
            Jet->SetAsset(Steam);
            Jet->SetTickBehavior(ENiagaraTickBehavior::ForceTickLast);
            Jet->SetCastShadow(false);
            Jet->bVisibleInRayTracing=false;
            Jet->bAffectDistanceFieldLighting=false;
            Jet->bAffectDynamicIndirectLighting=false;
            Jet->SetVariableFloat(TEXT("User.SmokeTailBlend"),.09f);
            Jet->SetVariableFloat(TEXT("User.HHSteamSecondsLeft"),ArgentVent::Tail);
            Jet->bReceivesDecals=false;
            Jet->SetCanEverAffectNavigation(false);
            Jet->SetCullDistance(2200.f);
            Jet->SetOnlyOwnerSee(bFirst);
            Jet->SetFirstPersonPrimitiveType(Host->FirstPersonPrimitiveType);
            Jet->ComponentTags.AddUnique(TEXT("WeaponTransientFX"));
            Jet->RegisterComponent();
            Jets[I]=Jet;
        }
        // WPN_root +Y points to the muzzle. Release down and towards the receiver.
        const double Side=I?1.:-1.;
        const FVector Anchor(.000688+Side*.0254,.2311+.02798*Lane,.0531+.003*Boost);
        const FVector Dir=Root.TransformVectorNoScale(FVector(.38*Side,-.82,-1.)).GetSafeNormal();
        Jet->SetWorldLocationAndRotation(Root.TransformPosition(Anchor),Dir.Rotation());
        Jet->SetVariableFloat(TEXT("User.SmokeScale"),(bFirst?.215f:.31f)*(1.f-.24f*Aim));
        Jet->SetVariableFloat(TEXT("User.SmokeForwardSpeed"),124.f+96.f*Strength+68.f*Boost);
        Jet->SetVariableFloat(TEXT("User.SmokeSpreadScale"),1.19f+.22f*Boost);
        Jet->SetVariableFloat(TEXT("User.SightProtection"),.38f+.58f*Aim);
        Jet->SetVariableVec3(TEXT("User.SmokeDrift"),Carry+Dir*(26.+18.*Boost));
        Jet->SetVariableLinearColor(TEXT("User.Smoke Color"),FLinearColor(.96f,.985f,1.f,(.42f+.06f*Boost)*(1.f-.56f*Aim)));
        bEmitting=true;
        Jet->SetVariableFloat(TEXT("User.SpawnRate"),Strength*(bFirst?49.f:33.f)*(1.f+.31f*Boost));
        if(!Jet->IsActive())Jet->Activate(false);
    }
}
