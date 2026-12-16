#include "TailoringSystem.h"
#include "../FPSGAMECharacter.h"
#include "TailoringQuality.h"
#include "../Items/EquipmentPlans.h"
#include "../Multiplayer/ColdSteelInventoryRequestTypes.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../WorldGeneration/TownEnergy.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"

namespace
{
constexpr uint32 TailorCoord=32767;
constexpr uint32 BeginCut=1u<<30;
constexpr int32 MaxCutSamples=2400;
double AgeSeconds(const FColdSteelTailoringJob& Job)
{
    return FMath::Max(0.,double(FDateTime::UtcNow().GetTicks()-Job.StartedUtc)/ETimespan::TicksPerSecond);
}

// Only pre-selection tickets can lack a leather id. Match their original paid bill exactly.
bool MatchesLegacyBag(const FTailoringRecipe& Rec,const FColdSteelTailoringJob& Job,const FTailoringFabric& Fabric)
{
    if(!Rec.IsBackpack()||!Job.Id.IsValid()||!Job.Leather.IsNone()||!Job.Metal.IsNone()||
       !FMath::IsNearlyEqual(Job.FloorBonus,Fabric.Bonus,1.e-6))return false;
    TMap<FString,int32> Bill;
    Bill.Add(Fabric.Id.ToString(),1);
    if(Rec.Output==TEXT("ue_simple_sling_bag")||Rec.Output==TEXT("ue_portable_backpack")||Rec.Output==TEXT("ue_mountain_backpack"))
    {
        Bill.Add(TEXT("leather_t1"),2);
        Bill.Add(TEXT("wood"),1);
    }
    else if(Rec.Output==TEXT("ue_expedition_backpack"))
    {
        Bill.Add(TEXT("leather_t2"),4);
        Bill.Add(TEXT("search_resin_adhesive"),1);
    }
    else if(Rec.Output==TEXT("ue_pathfinder_backpack")||Rec.Output==TEXT("ue_farreach_backpack"))
    {
        Bill.Add(TEXT("leather_t3"),2);
        Bill.Add(Rec.Output==TEXT("ue_pathfinder_backpack")?TEXT("leather_t2"):TEXT("leather_t4"),2);
        Bill.Add(TEXT("search_laminated_strip"),2);
        Bill.Add(TEXT("search_resin_adhesive"),1);
    }
    else if(Rec.Output==TEXT("ue_special_duty_backpack"))
    {
        Bill.Add(TEXT("leather_t4"),3);
        Bill.Add(TEXT("steelIngot"),2);
        Bill.Add(TEXT("search_laminated_strip"),2);
        Bill.Add(TEXT("search_resin_adhesive"),2);
    }
    else return false;
    return Job.bWaived?Job.Paid.IsEmpty():Bill.OrderIndependentCompareEqual(Job.Paid);
}
}

bool UColdSteelTailoringSystem::SelectOrder(const FColdSteelTailoringJob& Job,bool bResume)
{
    const auto* Rec=FindRecipe(Job.Recipe);
    const auto* Fab=FindFabric(Job.Fabric);
    if(!Rec||!Fab)return false;
    if(bResume&&MatchesLegacyBag(*Rec,Job,*Fab))
    {
        SelectedRecipe=Job.Recipe;
        SelectedFabric=Job.Fabric;
        return true;
    }
    if(Rec->UsesMetal()==Job.Metal.IsNone()||
       Rec->UsesLeather()==Job.Leather.IsNone())return false;
    SelectedRecipe=Job.Recipe;
    SelectedFabric=Job.Fabric;
    if(Rec->UsesMetal())
        MetalIndex=MetalOptions.IndexOfByPredicate([&](const auto& M){return M.Id==Job.Metal;});
    if(Rec->UsesLeather())
        LeatherIndex=LeatherOptions.IndexOfByPredicate([&](const auto& L){return L.Id==Job.Leather;});
    return (!Rec->UsesMetal()||CurrentMetal())&&(!Rec->UsesLeather()||CurrentLeather());
}

bool UColdSteelTailoringSystem::AcceptImportedOrder(const FColdSteelProfile& Profile) const
{
    const auto& Job=Profile.TailoringJob;
    if(!Job.Id.IsValid())return true;
    // First admission only. Subsequent packets always use the server's existing order.
    const auto* Rec=FindRecipe(Job.Recipe);
    if(!Rec||Job.bWaived||Job.StartedUtc>FDateTime::UtcNow().GetTicks()+ETimespan::TicksPerMinute*2)return false;
    if(const auto* Group=TacticalPlans::Catalog().ForRecipe(Job.Recipe))
    {
        if(!TacticalPlans::Learned(Profile,*Group))return false;
    }
    else if(!Profile.DesignFolioEntries.Contains(EquipmentPlans::Key(Job.Recipe)))return false;
    if(const auto* Fab=FindFabric(Job.Fabric);Fab&&MatchesLegacyBag(*Rec,Job,*Fab))
        return !Job.bFinished||(Job.Score>=Rules.MinimumPassScore&&Job.Coverage>=Rules.RequiredCoverage);
    auto* Work=NewObject<UColdSteelTailoringSystem>(GetGameInstance());
    Work->RecipeCatalog.Add(*Rec);
    Work->FabricCatalog=FabricCatalog;
    Work->MetalOptions=MetalOptions;
    Work->LeatherOptions=LeatherOptions;
    TArray<FColdSteelCraftingInput> Bill;
    if(!Work->SelectOrder(Job)||!Work->InputsFor(Bill)||!FMath::IsNearlyEqual(Job.FloorBonus,Work->MaterialBonus(),1.e-6))return false;
    TMap<FString,int32> Expected;
    for(const auto& Cost:Bill)Expected.FindOrAdd(Cost.Item)+=int32(Cost.Count);
    if(!Expected.OrderIndependentCompareEqual(Job.Paid))return false;
    return !Job.bFinished||(Job.Score>=Rules.MinimumPassScore&&Job.Coverage>=Rules.RequiredCoverage);
}

FColdSteelItem UColdSteelTailoringSystem::BuildOrderProduct(UColdSteelStatusModel* Status,const FColdSteelTailoringJob& Job) const
{
    const auto* Rec=FindRecipe(Job.Recipe);
    const auto* Fab=FindFabric(Job.Fabric);
    if(!Job.bFinished||!Status||!Fab||!Rec)return {};
    auto Item=Status->CreateItem(Rec->Output);
    if(Item.Data.IsEmpty()||!ColdSteelTailoringQuality::Apply(Item,Job.Score,Job.Precision,Job.Coverage,
        Job.FloorBonus,Fab->Id,Fab->Name,0,Job.Metal,Job.Leather))return {};
    return Item;
}

bool UColdSteelTailoringSystem::RestoreOrder(const FColdSteelTailoringJob& Job)
{
    if(!Job.Id.IsValid()||!SelectOrder(Job,true))return false;
    ResetToPreview();
    OrderTicket=Job.Id;
    bPaidActive=true;
    bMaterialsWaived=Job.bWaived;
    OrderBonus=Job.FloorBonus;
    PaidMaterials.Reset();
    for(const auto& Pair:Job.Paid)PaidMaterials.Add({Pair.Key,Pair.Value});
    if(Job.bFinished)
    {
        Phase=ETailoringPhase::Complete;
        LiveCoverage=Job.Coverage;
        LivePrecision=Job.Precision;
        LiveScore=Job.Score;
        PendingProduct=BuildOrderProduct(Model(),Job);
    }
    else
    {
        Elapsed=FMath::Min(AgeSeconds(Job),CurrentRecipe()->TimeSeconds);
        Phase=ETailoringPhase::Cutting;
    }
    return true;
}

bool UColdSteelTailoringSystem::SubmitOrder(const FString& Mode)
{
    auto* Status=Model();
    if(!Status||OrderPending())return false;
    FColdSteelInventoryRequest R;
    R.Action=EColdSteelInventoryAction::Workstation;
    R.Mode=Mode;
    R.Target=Station();
    R.Definition=SelectedRecipe;
    R.TailorTicket=OrderTicket;
    if(Mode==TEXT("tailor.start"))
    {
        R.TailorFabric=SelectedFabric;
        if(const auto* Metal=CurrentMetal())R.TailorMetal=Metal->Id;
        if(const auto* Leather=CurrentLeather())R.TailorLeather=Leather->Id;
    }
    if(Mode==TEXT("tailor.finish"))
    {
        R.TailorUndos=uint8(UndosUsed);
        R.TailorTrace.Reserve(CachedTotalPts);
        for(const auto& Stroke:CutStrokes)
        {
            uint32 Flag=BeginCut;
            for(const auto& Sample:Stroke.Points)
            {
                const uint32 X=FMath::RoundToInt(Sample.Pos.X*TailorCoord);
                const uint32 Y=FMath::RoundToInt(Sample.Pos.Y*TailorCoord);
                R.TailorTrace.Add(Flag|(Y<<15)|X);
                Flag=0;
            }
        }
    }
    PendingMode=Mode;
    if(GetWorld()&&GetWorld()->GetNetMode()==NM_Client)
    {
        auto* Pawn=Status->RuntimePawn();
        auto* PS=Pawn?Pawn->GetPlayerState<AColdSteelPlayerState>():nullptr;
        if(PS&&PS->RequestInventoryAction(MoveTemp(R)))
        {
            StatusNotice=TEXT("正在向主机提交裁缝工单…");
            return true;
        }
        PendingMode.Reset();
        StatusNotice=TEXT("库存正在同步，请稍后重试");
        return false;
    }
    Status->SyncRuntime();
    FString Reason;
    const bool Ok=ExecuteOrder(R,Status,Reason);
    OrderReply(Mode,Ok,Reason,true);
    return Ok;
}

void UColdSteelTailoringSystem::OrderReply(const FString& Mode,bool Applied,const FString& NoticeText,bool SamePawn)
{
    if(PendingMode!=Mode)return;
    PendingMode.Reset();
    auto* Status=Model();
    if(!Status)return;
    StatusNotice=NoticeText;
    const auto& Job=Status->ProfileView().TailoringJob;
    if(!SamePawn||!BoundStation.IsValid())
    {
        Phase=ETailoringPhase::Idle;
        bPaidActive=false;
        if(SamePawn)Status->PostNotice(TEXT("裁缝工作台"),NoticeText);
        return;
    }
    if(!Applied)
    {
        if(Job.Id.IsValid()&&(Job.Id!=OrderTicket||Job.bFinished))RestoreOrder(Job);
        if(!Job.Id.IsValid()&&bPaidActive){bPaidActive=false;ResetToPreview();}
        bAwaitingRetry=true;
    }
    else if(Job.Id.IsValid())
    {
        RestoreOrder(Job);
        if(Mode==TEXT("tailor.start"))Elapsed=0.;
    }
    else
    {
        bPaidActive=bMaterialsWaived=false;
        PaidMaterials.Reset();
        OrderTicket.Invalidate();
        Phase=Mode==TEXT("tailor.claim")?ETailoringPhase::Claimed:ETailoringPhase::Failed;
    }
    StatusNotice=NoticeText;
    if(!Applied)Status->PostNotice(TEXT("裁缝工作台"),NoticeText);
}

bool UColdSteelTailoringSystem::ExecuteOrder(const FColdSteelInventoryRequest& R,UColdSteelStatusModel* Status,FString& Reason)
{
    auto Fail=[&](const TCHAR* Msg){Reason=Msg;return false;};
    if(!Status||!Status->RuntimePawn()||!Status->RuntimePawn()->HasAuthority()||
       (Status->IsNetShadowProfile()&&!Status->IsStagingNetworkContainer()))
        return Fail(TEXT("裁制角色尚未就绪"));
    const bool Start=R.Mode==TEXT("tailor.start"), Finish=R.Mode==TEXT("tailor.finish");
    const bool Claim=R.Mode==TEXT("tailor.claim"), Cancel=R.Mode==TEXT("tailor.cancel");
    if(!(Start||Finish||Claim||Cancel)||R.TailorTrace.Num()>MaxCutSamples||
       (!Finish&&!R.TailorTrace.IsEmpty())||R.TailorUndos>Rules.UndoLimit)
        return Fail(TEXT("裁制请求无效"));
    if(!Cancel&&(!R.Target||TownEnergy::Blocked(R.Target.Get())))return Fail(TEXT("工作台已停用"));
    auto Next=Status->Snapshot();
    auto& Job=Next.TailoringJob;
    if(Start)
    {
        if(Job.Id.IsValid())return Fail(TEXT("请先处理上一件裁缝工单"));
        if(!EquipmentPlans::Knows(Status,R.Definition))return Fail(EquipmentPlans::Locked);
        Job=FColdSteelTailoringJob{};
        Job.Id=FGuid::NewGuid();
        Job.Recipe=R.Definition;Job.Fabric=R.TailorFabric;Job.Leather=R.TailorLeather;Job.Metal=R.TailorMetal;
        Job.StartedUtc=FDateTime::UtcNow().GetTicks();
        Job.bWaived=UDevelopmentTuningSubsystem::IsFreeCrafting(Status);
    }
    else if(!Job.Id.IsValid()||Job.Id!=R.TailorTicket||Job.Recipe!=R.Definition)
        return Fail(TEXT("工单已变化，请重新打开工作台"));
    const auto* Recipe=FindRecipe(Job.Recipe);
    if(!Cancel&&!Recipe)return Fail(TEXT("版型不可用，请重新打开工作台"));
    // Per-request scratch evaluator. Never borrow the listen host's selected fabric, strokes or clock.
    if(Start||Finish)
    {
        if(Job.bFinished)return Fail(TEXT("这件衣物已裁制完成"));
        auto* Work=NewObject<UColdSteelTailoringSystem>(GetGameInstance());
        Work->Rules=Rules;
        Work->RecipeCatalog.Add(*Recipe);
        Work->FabricCatalog=FabricCatalog;
        Work->MetalOptions=MetalOptions;
        Work->LeatherOptions=LeatherOptions;
        if(!Work->SelectOrder(Job,!Start))return Fail(TEXT("选材与版型不匹配"));
        if(Start)
        {
            Job.FloorBonus=Work->MaterialBonus();
            TArray<FColdSteelCraftingInput> Bill;
            if(!Work->InputsFor(Bill)||Bill.IsEmpty())return Fail(TEXT("裁制用料无效"));
            if(!Job.bWaived)for(const auto& Cost:Bill)
            {
                int64 Left=Cost.Count;
                for(const int32 Place:{0,5,4})
                {
                    for(int32 I=Next.Items.Num()-1;I>=0&&Left>0;--I)
                    {
                        auto& Item=Next.Items[I];
                        if(Item.Place!=Place||(Place==4&&!Item.Container.IsEmpty())||Item.Definition!=Cost.Item)continue;
                        const int64 Take=FMath::Min(Item.Count,Left);
                        Item.Count-=Take;Left-=Take;
                        if(Item.Count==0)Next.Items.RemoveAt(I);
                    }
                    if(!Left)break;
                }
                if(Left)return Fail(TEXT("材料不足，未扣料"));
                Job.Paid.FindOrAdd(Cost.Item)+=int32(Cost.Count);
            }
            Reason=TEXT("正式裁剪开始，请沿亮白虚线描边");
        }
        else
        {
            Work->RebuildTargetBins();
            Work->UndosUsed=R.TailorUndos;
            Work->Elapsed=Status->IsNetShadowProfile()?AgeSeconds(Job):Elapsed;
            for(const uint32 Code:R.TailorTrace)
            {
                if(Code&0x80000000u)return Fail(TEXT("裁剪轨迹格式无效"));
                if(Code&BeginCut)Work->CutStrokes.AddDefaulted();
                if(Work->CutStrokes.IsEmpty())return Fail(TEXT("裁剪轨迹缺少起点"));
                const FVector2D Pos(double(Code&TailorCoord)/TailorCoord,double((Code>>15)&TailorCoord)/TailorCoord);
                Work->RecordSamplePoint(Pos);
            }
            Work->RecomputeMetricsFromStrokes();
            if(Work->Elapsed<=Recipe->TimeSeconds+3.&&Work->StrayRatio()<=Rules.MaxStrayRatio&&
                Work->LiveCoverage>=Rules.RequiredCoverage&&Work->LiveScore>=Rules.MinimumPassScore)
            {
                Job.bFinished=true;
                // The saved item stores one decimal place. Use it for the receipt and all subsequent reads too.
                Job.Score=FMath::RoundToDouble(Work->LiveScore*10.)/10.;
                Job.Precision=Work->LivePrecision;Job.Coverage=Work->LiveCoverage;
                Reason=Recipe->IsBackpack()?
                    FString::Printf(TEXT("裁制成功 · %s（匹配 %.1f 分）"),*ColdSteelTailoringQuality::Label(Job.Score),Job.Score):
                    FString::Printf(TEXT("裁制成功 · %s（匹配 %.1f 分 · 综合 +%.2f%%）"),
                    *ColdSteelTailoringQuality::Label(Job.Score),Job.Score,
                    (ColdSteelTailoringQuality::ComputeMultiplier(Job.FloorBonus,Job.Score)-1.)*100.);
            }
        }
    }
    if(Claim)
    {
        const auto Product=BuildOrderProduct(Status,Job);
        if(Product.Data.IsEmpty())return Fail(TEXT("尚无可领取的成品"));
        if(!ColdSteelInventory::Insert(Next.Items,Product))return Fail(TEXT("背包空间不足，成品已暂存于工作台"));
        Reason=TEXT("已领取：")+Recipe->Name;
        Job=FColdSteelTailoringJob{};
    }
    else if(Cancel||(Finish&&!Job.bFinished))
    {
        bool Refunded=false;
        for(const auto& Cost:Job.Paid)
        {
            if(Cost.Value<2)continue;
            const auto Mat=Status->CreateItem(Cost.Key,Cost.Value/2);
            if(Mat.Data.IsEmpty()||!ColdSteelInventory::Insert(Next.Items,Mat))
                return Fail(TEXT("退料需要背包空间，工单已保留"));
            Refunded=true;
        }
        Reason=Finish?TEXT("裁剪未达标"):Job.bFinished?TEXT("已废弃成品"):TEXT("已放弃裁剪");
        Reason+=Job.bWaived?TEXT("，免材料制作不返料"):Refunded?TEXT("，已将各项材料折半返还"):TEXT("，单份材料无法折半退还");
        Job=FColdSteelTailoringJob{};
    }
    if(!Status->CommitState(MoveTemp(Next))){Reason=Status->ResultMessage();return false;}
    return true;
}
