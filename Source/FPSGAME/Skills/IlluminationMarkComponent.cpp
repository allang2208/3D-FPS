#include "IlluminationMarkComponent.h"
#include "../WorldGeneration/VillageSearchlight.h"
#include "../Monsters/UnknownSpellCombat.h"
#include "FPSIlluminationArrowComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/MantisM27Monster.h"
#include "../UI/StatusEffectsComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"

namespace {TMap<TWeakObjectPtr<const UWorld>,int32> IlluminationViewCounts;}
bool UIlluminationMarkComponent::HasPresentation(const UWorld* World)
{return IlluminationViewCounts.FindRef(World)>0;}
void UIlluminationMarkComponent::TrackPresentation(bool Active)
{
    Active=Active&&GetNetMode()!=NM_DedicatedServer;if(Active==bTracked)return;
    bTracked=Active;int32& Count=IlluminationViewCounts.FindOrAdd(GetWorld());Count+=Active?1:-1;
    if(Count<=0)IlluminationViewCounts.Remove(GetWorld());
}
UIlluminationMarkComponent::UIlluminationMarkComponent()
{PrimaryComponentTick.bCanEverTick=true;PrimaryComponentTick.TickInterval=.1f;SetIsReplicatedByDefault(true);}
double UIlluminationMarkComponent::Clock() const
{const auto* G=GetWorld()->GetGameState();return !GetOwner()->HasAuthority()&&G?G->GetServerWorldTimeSeconds():GetWorld()->GetTimeSeconds();}
float UIlluminationMarkComponent::Remaining() const{return FMath::Max(0.f,float(MarkEndsAt-Clock()));}
bool UIlluminationMarkComponent::IsMarked(const AActor* Target)
{const auto* M=Target?Target->FindComponentByClass<UIlluminationMarkComponent>():nullptr;return M&&(M->LampPercent>0||M->Remaining()>0);}
float UIlluminationMarkComponent::ActiveArrowBonus() const
{
    if(Marks.IsEmpty() && GetOwner()->HasAuthority())return 0.f;
    if(!GetOwner()->HasAuthority())return Remaining()>0?MarkBonus:0.f;
    const double Now=Clock();
    float Bonus=0.f;
    for(const auto& Mark:Marks)if(Mark.EndsAt>Now)Bonus=FMath::Max(Bonus,Mark.Bonus);
    return Bonus;
}
float UIlluminationMarkComponent::DamageBonus(const AActor* Target)
{
    const auto* M=Target?Target->FindComponentByClass<UIlluminationMarkComponent>():nullptr;
    return M?FMath::Max(M->ActiveArrowBonus(),M->LampPercent*.01f):0.f;
}
double UIlluminationMarkComponent::ApplyBonus(const AActor* Target,double Damage,float OtherMark)
{
    const auto* M=Target?Target->FindComponentByClass<UIlluminationMarkComponent>():nullptr;
    const float Other=FMath::Max(OtherMark,M?M->ActiveArrowBonus():0.f);
    // Resolve the highest source once. Keep whole percentages exact before the caller's floor.
    if(M && M->LampPercent>0 && M->LampPercent>=Other*100.f)
        return Damage+Damage*M->LampPercent/100.;
    if(Other==.15f)return Damage+Damage*15./100.;
    return Damage*(1.f+Other);
}
UIlluminationMarkComponent* UIlluminationMarkComponent::FindOrCreate(AActor* Target)
{
    if(auto* Existing=Target->FindComponentByClass<UIlluminationMarkComponent>())return Existing;
    auto* Mark=NewObject<UIlluminationMarkComponent>(Target);
    Target->AddInstanceComponent(Mark);
    Mark->RegisterComponent();
    return Mark;
}
void UIlluminationMarkComponent::SetVillageThreat(AActor* Target,bool Active)
{
    if(!IsValid(Target)||!Target->HasAuthority())return;
    auto* Mark=Active?FindOrCreate(Target):Target->FindComponentByClass<UIlluminationMarkComponent>();
    if(!Mark||Mark->bVillageThreat==Active)return;
    Mark->bVillageThreat=Active;
    Target->ForceNetUpdate();
    Mark->UpdateOutline();
}
bool UIlluminationMarkComponent::SetSearchlight(AActor* Target,AVillageSearchlight* Lamp,uint8 Percent)
{
    if(!IsValid(Target) || !Target->HasAuthority() || !Lamp)return false;
    if(Percent)
    {
        const auto* Combat=Target->FindComponentByClass<UMonsterCombatComponent>();
        const auto* Status=UCombatStatusFormula::GetOrAdd(Target);
        if(!IsValid(Lamp) || !Combat || Combat->IsDead() || !Status || Status->IsImmune())Percent=0;
    }
    auto* Mark=Percent?FindOrCreate(Target):Target->FindComponentByClass<UIlluminationMarkComponent>();
    if(!Mark)return false;
    const TWeakObjectPtr<AVillageSearchlight> Key(Lamp);
    if(Percent)
    {
        if(Mark->LampSources.FindRef(Key)==Percent)return true;
        Mark->LampSources.Add(Key,Percent);
        Mark->bDeathObserved=false;
    }
    else if(!Mark->LampSources.Remove(Key))return false;
    Mark->RefreshLampPercent();
    return Percent>0;
}
void UIlluminationMarkComponent::RefreshLampPercent()
{
    uint8 Highest=0;
    for(auto It=LampSources.CreateIterator();It;++It)
    {
        if(!It.Key().IsValid()){It.RemoveCurrent();continue;}
        Highest=FMath::Max(Highest,It.Value());
    }
    if(Highest==LampPercent)return;
    LampPercent=Highest;
    GetOwner()->ForceNetUpdate();
    OnRep_LampPercent();
}
void UIlluminationMarkComponent::OnRep_LampPercent()
{
    UpdateOutline();
    UStatusEffectsComponent::Notify(GetOwner());
}
bool UIlluminationMarkComponent::Apply(AActor* Target,APawn* Shooter,const FIlluminationArrowCast& Cast)
{
    if(!IsValid(Target)||!Shooter||!Target->HasAuthority()||!Cast.Id.IsValid()||RangedAttackQuery::IsFriendlyUnit(Shooter,Target))return false;
    const auto* C=Target->FindComponentByClass<UMonsterCombatComponent>();
    if(UnknownSpell::IsCaster(Shooter)) { if(!UnknownSpell::IsTarget(Shooter,Target))return false; }
    else if(!C||C->IsDead())return false;
    auto* Status=UCombatStatusFormula::GetOrAdd(Target);if(!Status||Status->IsImmune())return false;
    auto* Source=Shooter->FindComponentByClass<UFPSIlluminationArrowComponent>();if(!Source)return false;
    auto* Mark=FindOrCreate(Target);
    double EndsAt=Target->GetWorld()->GetTimeSeconds()+Cast.Duration;
    auto* Entry=Mark->Marks.FindByPredicate([Source](const FMark& M){return M.Source==Source;});
    // A later path scan must not shorten an existing double-duration impact mark.
    if(Entry)EndsAt=FMath::Max(EndsAt,Entry->EndsAt);
    if(!Entry)Entry=&Mark->Marks.AddDefaulted_GetRef();
    *Entry={Source,Cast.Id,EndsAt,Cast.DamageBonus};Mark->bDeathObserved=false;
    if (!UnknownSpell::IsCaster(Shooter)) Source->RegisterMark(Cast,EndsAt);
    Mark->Refresh();
    if(auto* Mantis=::Cast<AMantisM27Monster>(Target))Mantis->RevealByIllumination();
    return true;
}
void UIlluminationMarkComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UIlluminationMarkComponent,MarkEndsAt);
    DOREPLIFETIME(UIlluminationMarkComponent,MarkBonus);
    DOREPLIFETIME(UIlluminationMarkComponent,bVillageThreat);
    DOREPLIFETIME(UIlluminationMarkComponent,LampPercent);
    DOREPLIFETIME(UIlluminationMarkComponent,Lock);
}
void UIlluminationMarkComponent::Refresh()
{
    const double Now=Clock();Marks.RemoveAll([Now](const FMark& M){return M.EndsAt<=Now;});
    MarkEndsAt=0;MarkBonus=0;for(const auto& M:Marks){MarkEndsAt=FMath::Max(MarkEndsAt,M.EndsAt);MarkBonus=FMath::Max(MarkBonus,M.Bonus);}
    GetOwner()->ForceNetUpdate();OnRep_Mark();
}
void UIlluminationMarkComponent::OnRep_Mark()
{
    if(Remaining()>0)UStatusEffectsComponent::GetOrCreate(GetOwner())->SetTimed(TEXT("illuminationMarked"),Remaining());
    else if(auto* Display=GetOwner()->FindComponentByClass<UStatusEffectsComponent>())Display->Remove(TEXT("illuminationMarked"));
    UpdateOutline();
}
void UIlluminationMarkComponent::UpdateOutline()
{
    const bool Timed=Remaining()>0;
    const bool Orange=Calibrated();
    const bool Visible=Timed||bVillageThreat||LampPercent>0||Orange;
    if(Visible)
        for(auto& Proxy:Proxies)if(IsValid(Proxy.Get()))
            Proxy->SetCustomDepthStencilValue(Orange?IlluminationArrow::CalibrationStencil:IlluminationArrow::Stencil);
    TrackPresentation(Visible);
    if(Visible)Present();else RemovePresentation();
    // A village-only outline needs no component tick once its meshes are available.
    SetComponentTickEnabled(Timed||Lock.Stacks>0||(Visible&&Proxies.IsEmpty()&&GetNetMode()!=NM_DedicatedServer));
}
void UIlluminationMarkComponent::ObserveKill(const APawn* Killer)
{
    auto* Actor=GetOwner();if(!Actor->HasAuthority()||bDeathObserved||!Killer)return;
    bDeathObserved=true;
    const double Now=Clock();
    for(const auto& M:Marks)if(M.EndsAt>Now&&M.Source.IsValid()&&M.Source->GetOwner()==Killer)M.Source->RecordMarkedKill(M.CastId,Actor);
    ClearCalibration();
    Clear();
}
void UIlluminationMarkComponent::Clear()
{
    Marks.Reset();MarkEndsAt=0;MarkBonus=0;
    if(GetOwner()->HasAuthority())
    {
        LampSources.Reset();
        RefreshLampPercent();
        GetOwner()->ForceNetUpdate();
    }
    OnRep_Mark();
}
void UIlluminationMarkComponent::RemovePresentation()
{for(const auto& P:Proxies)if(P)P->DestroyComponent();Proxies.Reset();}
void UIlluminationMarkComponent::Present()
{
    if(GetNetMode()==NM_DedicatedServer)return;
    if(!bVillageThreat&&LampPercent==0&&Remaining()<=0&&!Calibrated()){RemovePresentation();return;}
    if(!DepthMaterial)
    {
        if(!bLoadRequested)
        {
            bLoadRequested=true;
            Load=UAssetManager::GetStreamableManager().RequestAsyncLoad(FSoftObjectPath(IlluminationArrow::Depth),FStreamableDelegate::CreateWeakLambda(this,[this]
            {DepthMaterial=Cast<UMaterialInterface>(FSoftObjectPath(IlluminationArrow::Depth).ResolveObject());Present();}));
        }
        return;
    }
    if(!Proxies.IsEmpty())return;
    TInlineComponentArray<UMeshComponent*> Meshes(GetOwner());
    for(auto* Mesh:Meshes)
    {
        if(!Mesh->IsVisible()||!Mesh->bRenderInMainPass||Mesh->bHiddenInGame)continue;
        UMeshComponent* Proxy=nullptr;
        if(auto* Skin=Cast<USkeletalMeshComponent>(Mesh);Skin&&Skin->GetSkeletalMeshAsset())
        {
            auto* P=NewObject<USkeletalMeshComponent>(GetOwner());P->SetupAttachment(Skin);
            P->SetSkeletalMeshAsset(Skin->GetSkeletalMeshAsset());P->SetLeaderPoseComponent(Skin);
            P->bUseBoundsFromLeaderPoseComponent=true;Proxy=P;
        }
        else if(auto* Static=Cast<UStaticMeshComponent>(Mesh);Static&&Static->GetStaticMesh())
        {auto* P=NewObject<UStaticMeshComponent>(GetOwner());P->SetupAttachment(Static);P->SetStaticMesh(Static->GetStaticMesh());Proxy=P;}
        if(!Proxy)continue;
        Proxy->SetCollisionEnabled(ECollisionEnabled::NoCollision);Proxy->SetGenerateOverlapEvents(false);Proxy->SetCanEverAffectNavigation(false);
        Proxy->SetCastShadow(false);Proxy->SetVisibleInRayTracing(false);Proxy->SetRenderInMainPass(false);Proxy->SetRenderInDepthPass(false);
        for(int32 I=0;I<Proxy->GetNumMaterials();++I)Proxy->SetMaterial(I,DepthMaterial);
        Proxy->SetRenderCustomDepth(true);Proxy->SetCustomDepthStencilValue(Calibrated()?IlluminationArrow::CalibrationStencil:IlluminationArrow::Stencil);
        Proxy->SetCustomDepthStencilWriteMask(ERendererStencilMask::ERSM_Default);Proxy->RegisterComponent();Proxies.Add(Proxy);
    }
}
void UIlluminationMarkComponent::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Tick)
{
    Super::TickComponent(Delta,Type,Tick);
    if(Lock.Stacks>0)TickCalibration();
    if(GetOwner()->HasAuthority())
    {
        const auto* C=GetOwner()->FindComponentByClass<UMonsterCombatComponent>();const auto* Status=GetOwner()->FindComponentByClass<UCombatStatusFormula>();
        if(!Marks.IsEmpty()&&((C&&C->IsDead())||(Status&&Status->IsImmune()))){Clear();return;}
        const double Now=Clock();if(Marks.ContainsByPredicate([Now](const FMark& M){return M.EndsAt<=Now;}))Refresh();
    }
    if(!Calibrated() && Remaining()<=0 && (bTracked!=bool(bVillageThreat||LampPercent) || (!Lock.Stacks && Proxies.Num())))UpdateOutline();
    else if(Proxies.IsEmpty()&&bTracked)Present(); // Relevancy can precede the visible rig.
}
void UIlluminationMarkComponent::EndPlay(const EEndPlayReason::Type Reason)
{if(Load)Load->CancelHandle();TrackBrackets(false);TrackPresentation(false);RemovePresentation();Super::EndPlay(Reason);}
