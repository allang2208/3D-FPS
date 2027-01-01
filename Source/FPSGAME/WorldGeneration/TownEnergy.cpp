#include "TownEnergy.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "HighVillageDefense.h"
#include "ChapelShrine.h"
#include "HillsNightRaidSubsystem.h"
#include "TemperateHillsWorld.h"
#include "VillageDefenseState.h"
#include "NewPlayerTutorialSubsystem.h"
#include "VillageRebuildQuestSubsystem.h"
#include "VillageHotOil.h"
#include "VillageLightningSpire.h"
#include "VillageSmartTurret.h"
#include "VillageSearchlight.h"
#include "VillageSiegeEngine.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "TimerManager.h"
#include "GameFramework/PlayerController.h"

namespace TownEnergy
{
const TCHAR* Name(int32 Id)
{
    static const TCHAR* const Names[]={TEXT("铁匠铺"),TEXT("木匠铺"),TEXT("酒馆"),TEXT("草药店"),TEXT("磨坊"),
        TEXT("面包房"),TEXT("枪械铺"),TEXT("魔法店"),TEXT("裁缝店"),TEXT("仓库"),TEXT("机械工坊"),TEXT("马厩"),
        TEXT("城门启闭"),TEXT("守城器械"),TEXT("自动炮塔"),TEXT("雷电塔"),TEXT("热油锅"),TEXT("探照灯")};
    static_assert(UE_ARRAY_COUNT(Names)==Count && UE_ARRAY_COUNT(Units)==Count);
    return Names[Id];
}
const AChapelShrine* Get(const UWorld* World)
{
    const auto* R=World?World->GetSubsystem<UHillsNightRaidSubsystem>():nullptr;
    const auto* C=R?R->GetStatusShrine():nullptr;
    return IsValid(C)&&C->IsCore()?C:nullptr;
}
bool Online(const UWorld* World)
{
    const auto* C=Get(World);
    return !C || !C->IsDormant();
}
bool InTown(const AActor* A)
{
    if(!IsValid(A))return false;
    const auto* Core=Get(A->GetWorld());
    const auto* Town=Core?Cast<ATemperateHillsWorld>(Core->GetOwner()):nullptr;
    if(!Town)return false;
    const auto& Site=Town->GetVillageSite();
    const FVector P=A->GetActorLocation();
    const auto Local=Site.Local(P.X,P.Y).GetAbs();
    return (Site.bPlaced && Local.X<Site.PadHalfX+300. && Local.Y<Site.PadHalfY+300. &&
            FMath::Abs(P.Z-Site.Ground.Z)<3000.) || FVector::DistSquared(P,Core->GetActorLocation())<FMath::Square(2100.);
}
bool Blocked(const AActor* Actor)
{
    if (!Actor || UVillageRebuildQuestSubsystem::IsAmbushLawrence(Actor)) return false;
    if (UNewPlayerTutorialSubsystem::IsTutorialBlacksmith(Actor))
    {
        if (UNewPlayerTutorialSubsystem::IsTutorialActive(Actor->GetWorld())) return false;
        if (const auto* OwnerHills = Cast<ATemperateHillsWorld>(Actor->GetOwner());
            OwnerHills && OwnerHills->GetNewPlayerTutorialState().IsActive())
        {
            return false;
        }
    }
    return !Online(Actor->GetWorld()) && InTown(Actor);
}
int32 Group(const AVillageDefenseSection* D)
{
    if(D->IsA<AHighVillageGate>()||D->IsA<AVillageDefenseGate>())return Gate;
    if(D->IsA<AVillageLightningSpire>())return Lightning;
    if(D->IsA<AVillageSmartTurret>())return Turret;
    if(D->IsA<AVillageSearchlight>())return Search;
    if(D->IsA<AVillageOilKettle>())return Oil;
    if(D->IsA<AVillageSiegeEngine>())return Siege;
    return INDEX_NONE;
}
bool HasSupply(const AChapelShrine& Core,int32 Id)
{
    if(Core.IsDormant()||Id<0||Id>=Count)return false;
    if(Id<Gate)return (Core.Grid.Shops&(1<<Id))!=0;
    return Core.Grid.Rows.ContainsByPredicate([Id](const FTownCircuit& Row){return Row.Group==Id && Row.Feed==Supplied;});
}
int32 Demand(const AChapelShrine& Core,bool Active)
{
    if(Active && Core.IsDormant())return 0;
    int32 Total=Core.Grid.Fixed();
    for(const auto& Row:Core.Grid.Rows)if(!Active || Row.Feed==Supplied)Total+=Units[Row.Group];
    return Total;
}
int32 PoweredSearchlights(const AChapelShrine& Core,int32 PreviewTier)
{
    if(Core.IsDormant())return 0;
    const auto& Grid=Core.Grid;
    const bool bPreview=PreviewTier>0 && !Grid.bManual;
    const auto Feeds=bPreview?Grid.Automatic(PreviewTier):TArray<uint8>();
    int32 Lit=0;
    for(int32 I=0;I<Grid.Rows.Num();++I)
        if(Grid.Rows[I].Group==Search && (bPreview?Feeds[I]:Grid.Rows[I].Feed)==Supplied)++Lit;
    return Lit;
}
FString SearchlightShortage(const AChapelShrine& Core)
{
    if(Core.IsDormant())return TEXT("探照灯停机 · 请先修复能源魔晶");
    const int32 Free=FMath::Max(0,Capacity(Core.PowerTier)-Demand(Core,true));
    if(Free>=Units[Search])return Core.Grid.bManual?FString(TEXT("新探照灯待分配 · 请前往能源魔晶分配 4 点")):FString();
    return FString::Printf(TEXT("探照灯缺电 · 每盏需 %d 点，余 %d 点 · %s"),Units[Search],Free,
        Core.PowerTier<Cap ? TEXT("请升级魔晶或腾出容量") : TEXT("请腾出容量"));
}
bool Powered(const AVillageDefenseSection* Device)
{
    const auto* C=Device?Get(Device->GetWorld()):nullptr;
    if(const auto* Lamp=Cast<AVillageSearchlight>(Device))
    {
        if(!C && !Lamp->HasGridDecision())return true;
        return Lamp->HasGridPower() && (!C || !C->IsDormant());
    }
    if(!C)return true;
    if(Group(Device)==INDEX_NONE)return true;
    const auto* Row=C->FindCircuit(CircuitId(Device));
    return !C->IsDormant() && Row && Row->Feed==Supplied;
}
FString UnpoweredHint(const AVillageDefenseSection* Device)
{
    const auto* C=Get(Device->GetWorld());
    if(!C || C->IsDormant())return TEXT("请先修复能源魔晶");
    const auto* Row=C->FindCircuit(CircuitId(Device));
    if(!Row)return TEXT("等待供电分配");
    if(Row->Feed==Disabled)return TEXT("已停用 · 可在能源魔晶处重新启用");
    if(Row->Group==Search && !C->Grid.bManual)
    {
        const auto Advice=SearchlightShortage(*C);
        if(!Advice.IsEmpty())return Advice;
    }
    return FString::Printf(TEXT("待供电 · 请在能源魔晶处分配 %d 点"),Units[Row->Group]);
}
void Changed(AVillageDefenseSection* D,bool Remove)
{
    if(!D||Group(D)==INDEX_NONE)return;
    if(auto* C=const_cast<AChapelShrine*>(Get(D->GetWorld())))C->TrackPower(D,Remove);
}
int64 Carried(const UColdSteelStatusModel* Model)
{
    int64 Sum=0;
    if(Model)for(const auto& Item:Model->ProfileView().Items)
        if(Item.Definition==TEXT("magicCrystalIngot") && (Item.Place==0||Item.Place==5||(Item.Place==4&&Item.Container.IsEmpty())))Sum+=Item.Count;
    return Sum;
}
int64 CarriedCrystalBlocks(const UColdSteelStatusModel* Model)
{
    int64 Sum=0;
    if(Model)for(const auto& Item:Model->ProfileView().Items)
        if(Item.Definition==VillageRebuildQuest::CrystalBlockItemId && (Item.Place==0||Item.Place==5||(Item.Place==4&&Item.Container.IsEmpty())))Sum+=Item.Count;
    return Sum;
}
bool RequiresCrystalBlockRepair(const AChapelShrine& Core)
{
    if(!Core.IsDormant())return false;
    const auto* Hills=Cast<ATemperateHillsWorld>(Core.GetOwner());
    if(!Hills || !Hills->IsForestVillage() || Hills->IsAuditMode())return false;
    const FVillageRebuildQuestState& Q=Hills->GetVillageRebuildQuestState();
    if(Q.IsPart2() || Q.IsCompleted() || Q.HasFlag(FVillageRebuildQuestState::FlagCrystalTechUnlocked))return false;
    if(Q.IsPart1())return true;
    return Hills->GetNewPlayerTutorialState().IsActive()
        || (Core.PowerTier<=1 && Hills->GetVillagePlansUnlockedMask()==0 && !Hills->GetNewPlayerTutorialState().IsCompleted());
}
bool Reach(const APawn* Pawn,const AChapelShrine* Core)
{
    if(!IsValid(Pawn)||!IsValid(Core)||Get(Pawn->GetWorld())!=Core || !Core->HasBoundRaidGeometry())return false;
    if(FVector::DistSquared(Pawn->GetActorLocation(),Core->GetActorLocation())>FMath::Square(630.))return false;
    FHitResult Hit;
    FCollisionQueryParams Q(SCENE_QUERY_STAT(CoreConversation),false,Pawn);
    return !Pawn->GetWorld()->LineTraceSingleByChannel(Hit,Pawn->GetPawnViewLocation(),
        Core->GetActorLocation()+FVector(0,0,220),ECC_Visibility,Q) || Hit.GetActor()==Core;
}
}

void AChapelShrine::EnsureCoreConsumers()
{
    if(!IsCore() || bConsumersSeeded || !GetWorld())return;
    bConsumersSeeded=true;
    for(TActorIterator<AVillageDefenseSection> It(GetWorld());It;++It)TrackPower(*It,false);
}
void AChapelShrine::RefreshConsumersPower()
{
    for(const auto& Ref:Consumers)if(auto* D=Ref.Get())D->RefreshGridPower();
}
void AChapelShrine::TrackPower(AVillageDefenseSection* D,bool Remove)
{
    if(!IsCore()||!D||TownEnergy::Group(D)==INDEX_NONE)return;
    if(Remove)Consumers.Remove(D);
    else Consumers.AddUnique(D);
    // A breach or rebuild changes load without changing the registered actor count.
    if(HasAuthority() && HasActorBegunPlay() && !bGridRefreshQueued && GetWorld())
    {
        bGridRefreshQueued=true;
        GetWorldTimerManager().SetTimerForNextTick(this,&AChapelShrine::RefreshPower);
    }
}
AVillageDefenseSection* AChapelShrine::FindPowerDevice(const FGuid& Id) const
{
    if(!FindCircuit(Id))return nullptr;
    for(const auto& Ref:Consumers)
    {
        auto* Device=Ref.Get();
        if(Device && TownEnergy::CircuitId(Device)==Id && Device->GetHealth()>0.f &&
            !Device->IsActorBeingDestroyed() && !Device->ActorHasTag(TEXT("VoxelDetached")))return Device;
    }
    return nullptr;
}

void AChapelShrine::RefreshPower()
{
    using namespace TownEnergy;
    bGridRefreshQueued=false;
    const auto* H=Cast<ATemperateHillsWorld>(GetOwner());
    if(!HasAuthority()||!H||!IsCore())return;
    TArray<int32> Loads;
    Loads.SetNumZeroed(Count);
    Loads[Smith]=H->IsVillageBlacksmithRepaired();
    Loads[Carpenter]=H->IsVillageCarpenterRepaired();
    Loads[Tavern]=H->IsTavernRepaired();
    Loads[Herbs]=H->IsHerbalistRepaired();
    Loads[Mill]=H->IsWindmillRepaired();
    Loads[Baker]=H->IsBakeryRepaired();
    Loads[Gun]=H->IsGunshopRepaired();
    Loads[Magic]=H->IsMagicShopRepaired();
    Loads[Tailor]=H->IsTailorShopRepaired();
    Loads[Warehouse]=H->IsVillageWallRepaired();
    Loads[Workshop]=H->IsVillagePlanUnlocked(TEXT("garrison_mechanics"));
    Loads[Stable]=H->GetVillageSite().bPlaced;
    FTownGrid Next;
    Next.Revision=Grid.Revision;
    Next.Tier=PowerTier;
    Next.bOffline=IsDormant();
    for(int32 I=0;I<Gate;++I)if(Loads[I])Next.Shops|=1<<I;
    const auto& Site=H->GetVillageSite();
    const auto Half=Site.WallHalfSize();
    Next.Rows.Reserve(Consumers.Num());
    for(int32 I=Consumers.Num()-1;I>=0;--I)
    {
        auto* D=Consumers[I].Get();
        if(!D){Consumers.RemoveAtSwap(I);continue;}
        if(D->GetHealth()<=0 || D->ActorHasTag(TEXT("VoxelDetached")) || D->IsActorBeingDestroyed())continue;
        auto& Row=Next.Rows.AddDefaulted_GetRef();
        Row.Id=CircuitId(D);
        Row.Group=uint8(Group(D));
        ++Loads[Row.Group];
        if(const auto* Engine=Cast<AVillageSiegeEngine>(D))Row.bStone=Engine->IsTrebuchet();
        const FVector P=D->GetActorLocation();
        Row.X=FMath::RoundToInt(P.X*.01);
        Row.Y=FMath::RoundToInt(P.Y*.01);
        const auto Local=Site.Local(P.X,P.Y);
        Row.Side=FMath::Abs(Local.X)*Half.Y>=FMath::Abs(Local.Y)*Half.X ?
            (Local.X<0?0:1):(Local.Y<0?2:3);
        if(const auto* Old=FindCircuit(Row.Id))Row.Feed=Old->Feed;
    }
    Next.Rows.Sort([](const FTownCircuit& A,const FTownCircuit& B)
    {
        return A.Group==B.Group?A.Id<B.Id:A.Group<B.Group;
    });
    GetWorld()->GetSubsystem<UVillageDefenseState>()->PlanGrid(WorldId,Next);
    if(!(Next==Grid))
    {
        if(++Next.Revision==0)++Next.Revision;
        Grid=MoveTemp(Next);
        OnRep_Grid();
        ForceNetUpdate();
    }
    for(const auto& Ref:Consumers)if(auto* D=Ref.Get())
    {
        const auto* Row=FindCircuit(CircuitId(D));
        const bool On=Row && Row->Feed==Supplied;
        if(auto* Lamp=Cast<AVillageSearchlight>(D))Lamp->SetGridPower(On);
        if(On)continue;
        if(auto* Tall=Cast<AHighVillageGate>(D)){if(!Tall->IsOpening())Tall->SetDoorOpen(true);}
        else if(auto* Timber=Cast<AVillageDefenseGate>(D))Timber->ResumeUnpoweredOpening();
    }
}

void UVillageDefenseState::RestoreCore(AChapelShrine& Core)
{
    auto* Save=Load(Core.WorldId);
    if(Save->PendingRepair.NewCoreTier>0)RecoverRepair(*Save);
    Core.PowerTier=FMath::Clamp(Save->CoreTier,1,TownEnergy::Cap);
    Core.MaxDurability=TownEnergy::MaxLife(Core.PowerTier);
    Core.bSavedCoreLife=Save->CoreHealth>=0;
    if(Core.bSavedCoreLife)
    {
        Core.Durability=FMath::Min(Save->CoreHealth,Core.MaxDurability);
    }
    else
    {
        const auto* Hills=Cast<ATemperateHillsWorld>(Core.GetOwner());
        const bool bNewPlayerStart=Hills && Hills->IsForestVillage() && !Hills->IsAuditMode()
            && Core.PowerTier==1 && Hills->GetVillagePlansUnlockedMask()==0
            && !Hills->GetNewPlayerTutorialState().IsCompleted();
        if(bNewPlayerStart)
        {
            // New-player Forest Village starts with the golden floating crystal shattered & collapsed on the plinth.
            Core.Durability=0.f;
            Core.bSavedCoreLife=true;
            Save->CoreHealth=0.f;
            Dirty.Add(Core.WorldId);
        }
        else
        {
            Core.Durability=Core.MaxDurability;
        }
    }
}
void UVillageDefenseState::RecordCore(const AChapelShrine& Core)
{
    auto* Save=Load(Core.WorldId);
    Save->CoreHealth=Core.Durability;
    Dirty.Add(Core.WorldId);
    if(Core.IsDormant())Flush();
    else if(!GetWorld()->GetTimerManager().IsTimerActive(SaveTimer))
        GetWorld()->GetTimerManager().SetTimer(SaveTimer,this,&UVillageDefenseState::Flush,2.f,false);
}
bool UVillageDefenseState::BuyCore(AChapelShrine& C,APawn* Payer,bool Upgrade,int32 Tier,int32 Life,FText& Failure)
{
    using namespace TownEnergy;
    const auto* Wallet=ColdSteelAuthority::ForPawn(Payer);
    if(!Wallet || Wallet->ProfileView().Health<=0)
    {Failure=FText::FromString(TEXT("角色当前无法操作魔晶。"));return false;}
    if(!C.HasAuthority() || !C.IsCore() || C.PowerTier!=Tier || !Reach(Payer,&C) ||
        (Upgrade?(C.IsDormant()||Tier>=Cap):(C.Durability>=C.MaxDurability || Life!=FMath::CeilToInt(C.Durability))))
    {Failure=FText::FromString(TEXT("状态或报价已变化，请重新确认。"));return false;}
    if(!Upgrade && RequiresCrystalBlockRepair(C))
    {
        Failure=FText::FromString(TEXT("首次唤醒魔晶需先向教堂修女交差，解锁「修复水晶」科技点。"));
        return false;
    }
    FVillagePendingRepair Work;
    Work.NewCoreTier=Tier+int32(Upgrade);
    Work.NewCoreHealth=Upgrade?FMath::Min(C.Durability+float(LifeStep),float(MaxLife(Tier+1))):C.MaxDurability;
    const int32 Cost=Upgrade?Price(Tier):RepairCost(Tier,C.Durability);
    if(!Purchase(C.WorldId,Payer,Cost,Work,Tier,Failure))return false;
    C.CorePaid(Work.NewCoreTier,Work.NewCoreHealth);
    return true;
}
void AChapelShrine::CorePaid(int32 Level,float Life)
{
    PowerTier=Level; MaxDurability=TownEnergy::MaxLife(Level);
    Durability=Life;bSavedCoreLife=true;
    RefreshPower();
    OnRep_Power();ForceNetUpdate();
    if(auto* R=GetWorld()->GetSubsystem<UHillsNightRaidSubsystem>())R->Checkpoint();
}
