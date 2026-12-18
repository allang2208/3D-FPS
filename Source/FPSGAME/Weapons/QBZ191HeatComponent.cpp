#include "QBZ191HeatComponent.h"
#include "QBZ191Obsidian.h"
#include "../Combat/WeaponDamageTypes.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../WorldGeneration/VillageSmartTurret.h"
#include "Components/SkinnedMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/Pawn.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"

UQBZ191HeatComponent::UQBZ191HeatComponent()
{
    SetIsReplicatedByDefault(true);
    PrimaryComponentTick.bCanEverTick=true;
    PrimaryComponentTick.bStartWithTickEnabled=false;
    PrimaryComponentTick.TickGroup=TG_PostPhysics;
}

void UQBZ191HeatComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UQBZ191HeatComponent,Thermal);
}

bool UQBZ191HeatComponent::Selected(const FString& Definition,const TMap<FString,FString>& Parts)
{
    return Definition==QBZ191Obsidian::Weapon && Parts.FindRef(TEXT("body"))==QBZ191Obsidian::Id;
}

double UQBZ191HeatComponent::LastClock() const
{
    const UWorld* W=GetWorld();
    const AGameStateBase* GS=W?W->GetGameState():nullptr;
    return GS?GS->GetServerWorldTimeSeconds():(W?W->GetTimeSeconds():0.);
}

float UQBZ191HeatComponent::PointsAt(const FQBZ191ThermalSample& Sample,double Now)
{
    if(Sample.bReloading||Now<=Sample.CoolAt)return Sample.Points;
    return FMath::Max(0.f,Sample.Points-float((Now-Sample.CoolAt)*LossPerSecond));
}

void UQBZ191HeatComponent::Equip(const FString& NewInstance)
{
    if(ActiveInstance==NewInstance)return;
    if(!GetOwner()->HasAuthority())
    {
        const auto* Pawn=Cast<APawn>(GetOwner());
        if(!Pawn||!Pawn->IsLocallyControlled())return;
    }
    const double Now=LastClock();
    // Holstered instances lose heat by timestamp, without their own ticking components.
    for(auto It=Holstered.CreateIterator();It;++It)
        if(PointsAt(It.Value(),Now)<=0.f)It.RemoveCurrent();
    if(!ActiveInstance.IsEmpty()&&PointsAt(Current,Now)>0.f)
    {
        if(Current.bReloading)
        {
            Current.bReloading=false;
            Current.CoolAt=FMath::Max(Current.CoolAt,Now);
        }
        Holstered.Add(ActiveInstance,Current);
    }
    ActiveInstance=NewInstance;
    Current=FQBZ191ThermalSample();
    if(!ActiveInstance.IsEmpty())Holstered.RemoveAndCopyValue(ActiveInstance,Current);
    Current.Instance=NewInstance;
    ResetVisual();
    Publish(Now);
}

double UQBZ191HeatComponent::IntervalScale(const FString& Instance) const
{
    if(ActiveInstance.IsEmpty()||ActiveInstance!=Instance)return 1.;
    // Schedule the next round at the tier it will enter, keeping other modifiers independent.
    const float Next=PointsAt(Current,LastClock())+PointsPerShot;
    return Next>=Full?ColdRate/FullRate:Next>=Hot?ColdRate/HotRate:1.;
}

uint8 UQBZ191HeatComponent::Commit(const FString& Instance,uint32 Sequence)
{
    if(ActiveInstance.IsEmpty()||ActiveInstance!=Instance||!GetWorld())return 0;
    const double Now=LastClock();
    Current.Sequence=Sequence;
    Current.Points=FMath::Min(Full,PointsAt(Current,Now)+PointsPerShot);
    Current.CoolAt=Now+CoolAfter;
    Current.bReloading=false;
    Publish(Now);
    // Combat thresholds are integral. Keep fractional heat for the next shot.
    return static_cast<uint8>(Current.Points);
}

bool UQBZ191HeatComponent::Reloading(double Now) const
{
    if(const auto* Character=Cast<AFPSGAMECharacter>(GetOwner()))
    {
        if(Character->GetActiveWeaponInstance()!=ActiveInstance)return false;
        if(Character->IsLocallyControlled()||!Character->HasAuthority())return Character->IsReloading();
        // On the server a remote player publishes their reload through the existing body action.
        if(const auto* Body=Character->FindComponentByClass<UFPSPlayerBodyComponent>())
        {
            const auto& State=Body->CurrentBodyState();
            const bool bReload=State.Action==EFPSBodyAction::Reload||State.Action==EFPSBodyAction::ReloadEmpty;
            if(!bReload || State.WeaponInstance!=ActiveInstance || State.ActionStartedAt>Now)return false;
            // A presentation packet must not freeze cooling for its entire generic
            // (up to 60 second) animation envelope.
            const double Limit=FMath::Max(Character->GetReloadSeconds(false),Character->GetReloadSeconds(true))+.25;
            return Now<State.ActionStartedAt+FMath::Min<double>(State.ActionDuration,Limit);
        }
    }
    if(const auto* Turret=Cast<AVillageSmartTurret>(GetOwner()))return Turret->IsReloading();
    return false;
}

void UQBZ191HeatComponent::Publish(double Now)
{
    if(GetOwner()->HasAuthority())
    {
        // Regular replication coalesces the intermediate samples in a burst.
        const auto Tier=[](float P){return P>=Full?3:P>=Hot?2:P>=Warm?1:0;};
        const bool Edge=Thermal.Instance!=Current.Instance || Thermal.bReloading!=Current.bReloading
            || Tier(Thermal.Points)!=Tier(Current.Points) || (Thermal.Points>0.f)!=(Current.Points>0.f);
        Thermal=Current;
        if(Edge)GetOwner()->ForceNetUpdate();
    }
    SetComponentTickEnabled(Current.Points>0.f);
    UpdateVisual(PointsAt(Current,Now),0.f);
}

void UQBZ191HeatComponent::OnRep_Thermal()
{
    const auto* Pawn=Cast<APawn>(GetOwner());
    const bool OwnerView=Pawn&&Pawn->IsLocallyControlled();
    // Correct local prediction only after the corresponding accepted shot. Never
    // rewind a newer burst or paint a second weapon with an old instance's heat.
    if(OwnerView && (Thermal.Instance!=ActiveInstance ||
        (Current.Sequence && int32(Thermal.Sequence-Current.Sequence)<0)))return;
    if(Current.Instance!=Thermal.Instance)ResetVisual();
    Current=Thermal;
    const float Points=PointsAt(Current,LastClock());
    SetComponentTickEnabled(OwnerView?Points>0.f:Points>=Warm);
    UpdateVisual(Points,0.f);
}

void UQBZ191HeatComponent::ResetVisual()
{
    if(Target>0.f||Shown>0.f||!Bindings.IsEmpty())ClearArt();
    Target=Shown=0.f;
    bRefreshArt=false;
}

void UQBZ191HeatComponent::UpdateVisual(float Points,float DeltaSeconds)
{
    if(GetNetMode()==NM_DedicatedServer)return;
    if(Points<Warm)
    {
        ResetVisual();
        return;
    }
    const bool bFirst=Target<=0.f;
    // Keep the gold surface flow for the full tier, with a separate red ramp below it.
    Target=Points>=Full?1.f:.15f+.65f*(Points-Warm)/(Full-Warm);
    if(bFirst||bRefreshArt)BindArt();
    if(bFirst||Points>=Full)
    {
        if(Shown!=Target)ApplyLevel(Target);
    }
    else if(Shown!=Target&&DeltaSeconds>0.f)
        ApplyLevel(FMath::FInterpConstantTo(Shown,Target,DeltaSeconds,3.5f));
}

void UQBZ191HeatComponent::TickComponent(float DeltaSeconds,ELevelTick Type,FActorComponentTickFunction* Tick)
{
    Super::TickComponent(DeltaSeconds,Type,Tick);
    const double Now=LastClock();
    const float Points=PointsAt(Current,Now);
    const bool bObserver=ActiveInstance.IsEmpty();
    if(Points<=0.f||(bObserver&&Points<Warm))
    {
        Current.Points=0.f;
        Current.bReloading=false;
        Current.CoolAt=0.;
        if(bObserver){ResetVisual();SetComponentTickEnabled(false);}
        else Publish(Now);
        return;
    }
    if(!bObserver)
    {
        const bool bReload=Reloading(Now);
        if(bReload!=Current.bReloading)
        {
            // Preserve heat already present at the transition. Grace runs from the last shot;
            // elapsed reload time never becomes a lump of cooling on reload completion.
            Current.Points=Points;
            Current.CoolAt=FMath::Max(Current.CoolAt,Now);
            Current.bReloading=bReload;
            Publish(Now);
        }
    }
    UpdateVisual(Points,DeltaSeconds);
}

void UQBZ191HeatComponent::RefreshArt()
{
    if(Target>0.f)bRefreshArt=true;
}

void UQBZ191HeatComponent::ApplyLevel(float Level)
{
    Shown=Level;
    static const FName Key(TEXT("Heat01"));
    if(Spiral)Spiral->SetScalarParameterValue(Key,Level);
    if(Crown)Crown->SetScalarParameterValue(Key,Level);
}

void UQBZ191HeatComponent::ClearArt()
{
    for(int32 I=0;I<Bindings.Num();++I)
    {
        const auto& B=Bindings[I];
        auto* Mesh=B.Mesh.Get();
        if(!Mesh)continue;
        const auto& Slots=Mesh->GetComponentMaterialSlotsOverlayMaterial();
        if(Slots.IsValidIndex(B.Index)&&Slots[B.Index].Get()==(B.bCap?Crown.Get():Spiral.Get()))
            Mesh->SetOverlayMaterial(Previous[I].Get(),true,B.Index);
    }
    Bindings.Reset();Previous.Reset();
    if(Spiral)Spiral->SetScalarParameterValue(TEXT("Heat01"),0.f);
    if(Crown)Crown->SetScalarParameterValue(TEXT("Heat01"),0.f);
}

void UQBZ191HeatComponent::BindArt()
{
    bRefreshArt=false;
    ClearArt();
    if(!Spiral)
        if(auto* Material=LoadObject<UMaterialInterface>(nullptr,SpiralPath))Spiral=UMaterialInstanceDynamic::Create(Material,this);
    if(!Crown)
        if(auto* Material=LoadObject<UMaterialInterface>(nullptr,CrownPath))Crown=UMaterialInstanceDynamic::Create(Material,this);
    auto Bind=[this](UMeshComponent* Mesh,int32 Index,bool Cap)
    {
        auto* Heat=Cap?Crown.Get():Spiral.Get();
        if(!Heat||Index<0||Index>=Mesh->GetNumMaterials())return;
        const auto& Existing=Mesh->GetComponentMaterialSlotsOverlayMaterial();
        Previous.Add(Existing.IsValidIndex(Index)?Existing[Index].Get():nullptr);
        Bindings.Add({Mesh,Index,Cap});
        Mesh->SetOverlayMaterial(Heat,true,Index);
    };
    auto BindHost=[&](USkinnedMeshComponent* Host)
    {
        if(!IsValid(Host)||!QBZ191Obsidian::On(Host))return;
        Bind(Host,Host->GetMaterialIndex(TEXT("M_Obsidian_B")),false);
        Bind(Host,Host->GetMaterialIndex(TEXT("M_QBZ191_Flash_Hider")),true);
        for(const auto& Child:Host->GetAttachChildren())
            if(auto* Part=Cast<UStaticMeshComponent>(Child.Get());Part&&Part->ComponentHasTag(EndTag))
                for(int32 I=0;I<Part->GetNumMaterials();++I)Bind(Part,I,true);
    };
    if(auto* Pawn=Cast<AFPSGAMECharacter>(GetOwner()))
    {
        if(Pawn->IsLocallyControlled() && Pawn->GetActiveWeaponInstance()==Current.Instance)
            BindHost(Pawn->AKMViewmodel);
        if(auto* Body=Pawn->FindComponentByClass<UFPSPlayerBodyComponent>())
        {
            TArray<FFPSWeatherWeaponMesh> Parts;
            Body->GetWeatherWeaponMeshes(Parts,true);
            for(const auto& Part:Parts)
                if(Part.Instance==Current.Instance)BindHost(Cast<USkinnedMeshComponent>(Part.Mesh));
        }
    }
    else if(const auto* Turret=Cast<AVillageSmartTurret>(GetOwner());
            Turret && Turret->GetMountedWeapon().InstanceId==Current.Instance)
    {
        TInlineComponentArray<USkinnedMeshComponent*> Pieces(GetOwner());
        for(auto* Host:Pieces)BindHost(Host);
    }
    ApplyLevel(Shown);
}

void UQBZ191HeatComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    ClearArt();Super::EndPlay(Reason);
}

void UQBZ191HeatComponent::ApplyPhysical(FWeaponDamageParts& Damage,uint8 Points)
{
    if(Points<Warm)return;
    const double Scale=Points>=Full?1.35:Points>=Hot?1.20:1.10;
    Damage.BasePhysical*=Scale;
    Damage.AddedPhysical*=Scale;
}
