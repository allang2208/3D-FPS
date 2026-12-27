#include "ArmorSetAuditCommandlet.h"
#include "../FPSGAMECharacter.h"
#include "../Items/TacticalPlans.h"
#include "../Items/EquipmentPlans.h"
#include "../Building/TailoringSystem.h"
#include "../Building/TailoringQuality.h"
#include "../Multiplayer/ColdSteelInventoryRequestTypes.h"
#include "../Multiplayer/ColdSteelProfileMerge.h"
#include "../Multiplayer/ColdSteelProfileTransfer.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Misc/FileHelper.h"
#include "Misc/ScopeExit.h"
#include "Misc/CommandLine.h"

int32 UArmorSetAuditCommandlet::Main(const FString& Params)
{
    FString Output;
    if(!IsRunningCommandlet()||!FParse::Value(*Params,TEXT("Output="),Output))return 2;
    const FString Original=FCommandLine::Get();
    const FString Slot=TEXT("ArmorAudit_")+FGuid::NewGuid().ToString(EGuidFormats::Digits);
    FCommandLine::Set(*(TEXT("ArmorSetAudit -ColdSteelProfile=")+Slot));
    auto* GI=NewObject<UGameInstance>(GEngine);
    GI->AddToRoot();
    GI->InitializeStandalone(TEXT("ArmorSetAuditWorld"));
    auto* W=GI->GetWorld();
    ON_SCOPE_EXIT {GI->Shutdown();if(W){GEngine->DestroyWorldContext(W);W->DestroyWorld(false);}GI->RemoveFromRoot();FCommandLine::Set(*Original);};
    auto* Host=GI->GetSubsystem<UColdSteelStatusModel>();
    auto* T=GI->GetSubsystem<UColdSteelTailoringSystem>();
    if(!W||!T||!Host||!Host->IsAudit()||Host->ProfileSlot()!=TEXT("ColdSteel_")+Slot)return 2;
    FString Report;
    int32 Failed=0,Count=0;
    auto Test=[&](bool Good,const FString& Name)
    {
        ++Count;Failed+=Good?0:1;
        Report+=(Good?TEXT("PASS "):TEXT("FAIL "))+Name+TEXT("\n");
        return Good;
    };
    const auto& Cat=TacticalPlans::Catalog();
    TArray<FString> OrderOutputs;
    TSet<FString> SetPlans;
    for (const auto& Pair : Host->ItemDefinitions())
        if (Pair.Key.StartsWith(TEXT("craft_plan_tailor_set_"))) SetPlans.Add(Pair.Key);
    int32 BeltCount = 0;
    Test(SetPlans.Contains(TEXT("craft_plan_tailor_set_priestess_guard")),TEXT("guard scroll registered"));
    for(const auto& Group:Cat.Groups)
    {
        if(Group.IsSet())
            Test(SetPlans.Remove(Group.Plan)==1 && Group.Pieces.Num()==5,Group.Plan+TEXT(" single five-piece group"));
        else ++BeltCount;
        FColdSteelProfile P;
        const auto Single=TEXT("craft_plan_tailor_")+Group.Pieces[0];
        P.DesignFolioEntries.Add(Single);P.DesignFolioEntries.AddUnique(Group.Plan);
        TacticalPlans::Migrate(P,Host->ItemDefinitions());
        Test(P.DesignFolioEntries.Num()==1&&P.DesignFolioEntries[0]==Group.Plan,Group.Plan+TEXT(" canonical knowledge"));
        for(const auto& Part:Group.Pieces)
        {
            const FName Recipe(*(TEXT("tailor_")+Part));
            const auto* R=T->FindRecipe(Recipe);
            Test(!OrderOutputs.Contains(Part),Part+TEXT(" unique output"));
            OrderOutputs.Add(Part);
            Test(R&&Cat.ForRecipe(Recipe)==&Group&&R->Output==Part&&R->Outline.Num()>=3&&
                FMath::IsNearlyEqual(R->Weights.Fabric()+R->Weights.Metal+R->Weights.Leather,1.),Part+TEXT(" recipe, silhouette and weights"));
        }
        P.DesignFolioEntries.Reset();
        auto Old=Host->CreateItem(Group.Plan,2);
        Old.Definition=Single;
        P.Items.Add(Old);
        TacticalPlans::Migrate(P,Host->ItemDefinitions());
        Test(P.DesignFolioEntries.IsEmpty()&&P.Items[0].Definition==Group.Plan&&P.Items[0].Count==2&&P.Items[0].InstanceId==Old.InstanceId,Group.Plan+TEXT(" scroll only"));
    }
    Test(SetPlans.IsEmpty() && BeltCount==3,TEXT("all set scrolls and independent belts registered"));
    FColdSteelProfile Trusted,Stale;
    Trusted.DesignFolioEntries={TEXT("craft_plan_tailor_set_workwear"),TEXT("craft_plan_woodwork_staff")};
    Stale.DesignFolioEntries={TEXT("craft_plan_tailor_set_archmage"),TEXT("mod_plan_invalid"),TEXT("recipe_local")};
    ColdSteelProfileMerge::TakePlanKnowledge(Stale,Trusted);
    Test(Stale.DesignFolioEntries.Num()==3&&Stale.DesignFolioEntries.Contains(TEXT("recipe_local"))&&
         Stale.DesignFolioEntries.Contains(Trusted.DesignFolioEntries[0])&&Stale.DesignFolioEntries.Contains(Trusted.DesignFolioEntries[1]),TEXT("stale profile reconciles authoritative plan keys"));
    auto Blank=Host->Snapshot();
    Blank.Items.Reset();Blank.DesignFolioEntries.Reset();Blank.TailoringJob={};
    Blank.Hotbar.Init(FString(),4);Blank.HotbarDefinitions.Init(FString(),4);
    Blank.ActiveWeaponSlot=6;
    Blank.ActiveProductionTool.Reset();
    for(auto& Binding:Blank.QuickBindings)Binding=FColdSteelQuickBinding();
    auto* Guest=Host->CreateShadowModel(Blank);
    auto* Pawn=W->SpawnActor<AFPSGAMECharacter>();
    if(!Guest||!Pawn)
    {
        UE_LOG(LogTemp,Error,TEXT("FOLIO_AUDIT unable to create fixture guest=%d pawn=%d %s"),
            Guest!=nullptr,Pawn!=nullptr,*Host->ResultMessage());
        return 3;
    }
    Guest->CurrentPawn=Pawn;
    TGuardValue<bool> Stage(Guest->bStagingNetworkContainer,true);
    auto Baseline=Guest->Snapshot();
    const auto HostGeneration=Host->ProfileView().Generation;
    for(const auto& Group:Cat.Groups)
    {
        FString Message;
        auto Scroll=Guest->CreateItem(Group.Plan,1);
        Scroll.Place=0;
        Guest->AdoptNetMirror(Baseline);
        Test(EquipmentPlans::CanLearn(Guest,Scroll,Message),Group.Plan+TEXT(" can learn from pack"));
        auto Learned=Baseline;
        Learned.DesignFolioEntries.Add(Group.Plan);
        Guest->AdoptNetMirror(Learned);
        Test(!EquipmentPlans::CanLearn(Guest,Scroll,Message),Group.Plan+TEXT(" duplicate remains sellable"));
        for(const auto& Def:Group.Pieces)
            Test(EquipmentPlans::Knows(Guest,FName(*(TEXT("tailor_")+Def))),Def+TEXT(" group opens each recipe"));
    }
    Guest->AdoptNetMirror(Baseline);
    for(const TCHAR* Key:{TEXT("ue_field_sweater_charcoal"),TEXT("ue_field_gloves_black"),TEXT("ue_leather_quiver_belt"),
        TEXT("ue_charcoal_sports_cap"),TEXT("ue_jeans"),TEXT("ue_smoke_grey_capri"),TEXT("ue_casual_sneakers")})
    {
        const FName Id(*(FString(TEXT("tailor_"))+Key));
        Test(!T->FindRecipe(Id)&&!EquipmentPlans::Knows(Guest,Id),FString(Key)+TEXT(" deferred"));
    }
    for(const FString& Label:OrderOutputs)
    {
        FColdSteelInventoryRequest R;
        R.Action=EColdSteelInventoryAction::Workstation;
        R.Target=Pawn; // ExecuteOrder is below StationReach, which is tested separately by real-world sessions.
        R.Definition=FName(*(TEXT("tailor_")+Label));R.Mode=TEXT("tailor.start");
        const auto* Recipe=T->FindRecipe(R.Definition);
        const auto* Group=Cat.ForRecipe(R.Definition);
        if(!Test(Recipe&&Group,Label+TEXT(" order available")))continue;
        R.TailorFabric=TEXT("tailor_fabric_starweave");R.TailorLeather=TEXT("leather_t4");
        if(Recipe->UsesMetal())R.TailorMetal=TEXT("goldIngot");
        FString Why;
        Guest->AdoptNetMirror(Baseline);
        Test(!T->ExecuteOrder(R,Guest,Why),Label+TEXT(" locked"));
        auto P=Baseline;P.DesignFolioEntries.Add(Group->Plan);
        Guest->AdoptNetMirror(P);
        Test(!T->ExecuteOrder(R,Guest,Why)&&!Guest->ProfileView().TailoringJob.Id.IsValid(),Label+TEXT(" no ingredients"));
        auto Give=[&](const FString& Id,int32 N){Test(ColdSteelInventory::Insert(P.Items,Guest->CreateItem(Id,N)),Label+TEXT(" seed ")+Id);};
        Give(R.TailorFabric.ToString(),1);Give(R.TailorLeather.ToString(),Recipe->LeatherCount);
        if(Recipe->UsesMetal())Give(R.TailorMetal.ToString(),Recipe->MetalCount);
        for(const auto& Cost:Recipe->Inputs)Give(Cost.Item,int32(Cost.Count));
        Guest->AdoptNetMirror(P);
        auto Wrong=R;Wrong.TailorLeather=TEXT("leather_t99");
        Test(!T->ExecuteOrder(Wrong,Guest,Why)&&Guest->ProfileView().Items.Num()==P.Items.Num(),Label+TEXT(" reject invalid tier"));
        const bool Started=T->ExecuteOrder(R,Guest,Why);
        if(!Test(Started,Label+TEXT(" start ")+Why))continue;
        const auto Escrow=Guest->Snapshot();
        Test(Escrow.Items.IsEmpty()&&Escrow.TailoringJob.Id.IsValid()&&FMath::IsNearlyEqual(Escrow.TailoringJob.FloorBonus,.1),Label+TEXT(" exact material debit and +10%"));
        Test(!T->ExecuteOrder(R,Guest,Why),Label+TEXT(" duplicate start"));
        R.TailorTicket=Escrow.TailoringJob.Id;
        R.Mode=TEXT("tailor.cancel");
        auto WrongOrder=R;WrongOrder.TailorTicket=FGuid::NewGuid();
        Test(!T->ExecuteOrder(WrongOrder,Guest,Why)&&Guest->ProfileView().TailoringJob.Id==R.TailorTicket,Label+TEXT(" stale ticket rejected"));
        auto Spoofed=Escrow;
        Spoofed.TailoringJob.Paid.FindOrAdd(TEXT("leather_t4"))+=100;
        Test(!T->AcceptImportedOrder(Spoofed),Label+TEXT(" forged refund denied"));
        Test(T->ExecuteOrder(R,Guest,Why)&&Guest->CountMaterial(TEXT("leather_t4"))==Recipe->LeatherCount/2,Label+TEXT(" half refund"));
        Test(!T->ExecuteOrder(R,Guest,Why),Label+TEXT(" no double refund"));
        Guest->AdoptNetMirror(Escrow);
        R.Mode=TEXT("tailor.finish");
        Test(T->ExecuteOrder(R,Guest,Why)&&!Guest->ProfileView().TailoringJob.Id.IsValid()&&
            !Guest->ProfileView().Items.ContainsByPredicate([&](const auto& Item){return Item.Definition==Label;}),
            Label+TEXT(" empty trace settles failure without an item"));
        Guest->AdoptNetMirror(Escrow);
        auto Invalid=R;Invalid.TailorTrace.Add(0xFFFFFFFFu);
        Test(!T->ExecuteOrder(Invalid,Guest,Why),Label+TEXT(" reject malformed trace"));
        for(int32 I=0;I<Recipe->Outline.Num();++I)
        {
            const auto A=Recipe->Outline[I],B=Recipe->Outline[(I+1)%Recipe->Outline.Num()];
            const int32 Steps=FMath::Max(1,FMath::CeilToInt((B-A).Size()/.005));
            for(int32 J=0;J<Steps;++J)
            {
                const auto Pt=FMath::Lerp(A,B,double(J)/Steps);
                R.TailorTrace.Add((R.TailorTrace.IsEmpty()?1u<<30:0u)|(uint32(FMath::RoundToInt(Pt.Y*32767))<<15)|uint32(FMath::RoundToInt(Pt.X*32767)));
            }
        }
        const bool Sewn=T->ExecuteOrder(R,Guest,Why);
        if(!Test(Sewn&&Guest->ProfileView().TailoringJob.bFinished,Label+TEXT(" server score ")+Why))continue;
        Test(!T->ExecuteOrder(R,Guest,Why),Label+TEXT(" no second finish"));
        auto* Save=NewObject<UColdSteelProfileSave>();Save->Profile=Guest->Snapshot();
        TArray<uint8> Blob;
        auto* Loaded=ColdSteelProfileTransfer::SaveToBlob(Save,Blob)?ColdSteelProfileTransfer::BlobToSave(Blob):nullptr;
        if(!Test(Loaded&&Loaded->Profile.TailoringJob.Id==R.TailorTicket&&T->AcceptImportedOrder(Loaded->Profile),Label+TEXT(" guest profile roundtrip")))continue;
        R.Mode=TEXT("tailor.claim");R.TailorTrace.Reset();
        auto Full=Loaded->Profile;
        for(int32 N=0;N<512;++N)if(!ColdSteelInventory::Insert(Full.Items,Guest->CreateItem(TEXT("leather_t1"),20)))break;
        Guest->AdoptNetMirror(Full);
        Test(!T->ExecuteOrder(R,Guest,Why)&&Guest->ProfileView().TailoringJob.bFinished,Label+TEXT(" full bag retains order"));
        Guest->AdoptNetMirror(Loaded->Profile);
        const bool Received=T->ExecuteOrder(R,Guest,Why);
        const auto& Items=Guest->ProfileView().Items;
        ColdSteelTailoringQuality::FRecord Quality;
        Test(Received&&Items.Num()==1&&Items[0].Definition==Label&&ColdSteelTailoringQuality::Read(Items[0],Quality)&&
            Quality.LeatherId==TEXT("leather_t4")&&!Guest->ProfileView().TailoringJob.Id.IsValid(),Label+TEXT(" receive stamped item"));
        Test(FMath::IsNearlyEqual(Quality.Score,Loaded->Profile.TailoringJob.Score)&&
            FMath::IsNearlyEqual(Quality.Multiplier,ColdSteelTailoringQuality::ComputeMultiplier(.1,Loaded->Profile.TailoringJob.Score)),
            Label+TEXT(" receipt and stored quality match"));
        Test(!T->ExecuteOrder(R,Guest,Why),Label+TEXT(" no second claim"));
    }
    Test(Host->ProfileView().Generation==HostGeneration,TEXT("guest flow leaves host unchanged"));
    Report+=FString::Printf(TEXT("checks=%d failed=%d udp=false pie=false\n"),Count,Failed);
    UE_LOG(LogTemp,Display,TEXT("FOLIO_AUDIT checks=%d failures=%d"),Count,Failed);
    return FFileHelper::SaveStringToFile(Report,*Output,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM)?(Failed?1:0):2;
}
