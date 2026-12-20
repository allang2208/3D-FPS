#include "../WorldGeneration/VillageOutpostUpgrades.h"
#include "../WorldGeneration/TemperateHillsWorld.h"
#include "../Fishing/FishingTypes.h"
#include "../Items/FoodSpoilage.h"
#include "ColdSteelWarehouseRules.h"
#include "Engine/Texture2D.h"
#include "AssetCompilingManager.h"
#include "Engine/StaticMesh.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/Material.h"
#include "Engine/SkeletalMesh.h"
#include "Animation/Skeleton.h"
#include "Animation/AnimSequence.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "PhysicsEngine/BodySetup.h"
#include "../Fishing/FishingCastAuthority.h"
#include "Serialization/JsonSerializer.h"
#include "peer.inc"
int32 UColdSteelAcquisitionAuditCommandlet::Main(const FString& Params)
{
    using namespace VillageOutpostUpgrades;
    FString Root;
    FParse::Value(*Params,TEXT("FisheryRoot="),Root);
    FPaths::NormalizeDirectoryName(Root);
    FString Saved=FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir());
    FPaths::NormalizeDirectoryName(Saved);
    if (!IsRunningCommandlet() || !Root.EndsWith(TEXT("/StaffCloseout_20261220/Audit")) || Saved!=Root+TEXT("/Saved")) return 2;
    const FString Original=FCommandLine::Get(), Suffix=FGuid::NewGuid().ToString(EGuidFormats::Digits);
    const FString Slot=TEXT("FisheryAudit_")+Suffix;
    FCommandLine::Set(*(Original+TEXT(" -ColdSteelProfile=")+Slot));
    auto* GI=NewObject<UGameInstance>(GEngine);GI->AddToRoot();GI->InitializeStandalone(TEXT("FisheryAuditWorld"));
    auto* M=GI->GetSubsystem<UColdSteelStatusModel>();
    auto* W=GI->GetWorld();
    if (!M || !M->IsAudit() || M->ProfileSlot()!=TEXT("ColdSteel_")+Slot || !W) return 3;
    int32 Fail=0,N=0;
    FString Report;
    auto Check=[&](bool OK,const FString& What){
        if(!OK)++Fail;
        ++N;
        UE_LOG(LogTemp,Display,TEXT("FISHCHECK %s %s"),OK?TEXT("PASS"):TEXT("FAIL"),*What);
        Report+=(OK?TEXT("PASS "):TEXT("FAIL "))+What+TEXT("\n");
    };
    auto Count=[](const FColdSteelProfile& P,const TCHAR* Id){
        int64 C=0;
        for (const auto& I:P.Items) if (I.Place==ColdSteelWarehouse::Place && I.Container.IsEmpty() && I.Definition==Id) C+=I.Count;
        return C;
    };
    const FGuid Id=FGuid::NewGuid();
    const uint32 Gen=12;
    bool Costs=true,Layout=true;int32 S=0,L=0,T=0;
    uint64 Max=0;
    for(int32 i=16;i<24;++i) Max=SetRankExt(Max,i,MaxRank(i));
    const uint64 Initial=Max;
    for(int32 i=24;i<28;++i)
    {
        Layout &= OutpostOfTrack(i)==EOutpost::FishingCabin && !IsHunterLodgeTrack(i) && MaxRank(i)==5;
        Layout &= RankExt(Max,i)==(i==24 ? 1:0);
        for(int32 R=MinRank(i);R<5;++R)
        {
            auto PriceNow=UpgradeCost(i,R);
            S+=PriceNow.Souls;L+=PriceNow.LaminatedStrips;T+=PriceNow.StoneMaterials;
            Costs &= !PriceNow.IsEmpty();
        }
        Costs &= UpgradeCost(i,5).IsEmpty();
        Max=SetRankExt(Max,i,5);
    }
    Check(Costs && S==28000 && L==910 && T==390,TEXT("19 paid upgrades and approved costs"));
    Check(Layout && (Max & 0xffffffffULL)==Initial && OutpostTotalRank(Max,EOutpost::FishingCabin)==20 &&
        MergeRanksExt(Max,Initial)==Max && !ValidTrack(28),TEXT("28 rank fields and neighboring camp preservation"));
    Check(FishingDueDay(0,0.f)==-1 && FishingDueDay(0,.75f)==0 && FishingDueDay(1,.25f)==0 && FishingDueDay(4,.9f)==4,TEXT("18:00 boundary and multi-day clock"));
    const auto Cap=FishingQuota(Max,true,120),NoSalt=FishingQuota(Max,true,0),Few=FishingQuota(Max,true,2);
    Check(Cap.Silver==7 && Cap.Lake==5 && Cap.Dried==5 && NoSalt.Silver==12 && Few.Silver==10 && Few.Dried==2 && FishingQuota(0,false,0).Silver==4,TEXT("base, maximum and limited salt"));
    bool Exhaustive=true;
    for(int32 A=1;A<=5;++A)
        for(int32 B=0;B<=5;++B)
            for(int32 C=0;C<=5;++C)
                for(int32 SaltCount=0;SaltCount<=6;++SaltCount)
                    for(bool Enabled:{false,true})
                    {
                        const uint64 Ranks=SetRankExt(SetRankExt(SetRankExt(0,24,A),25,B),26,C);
                        const auto F=FishingQuota(Ranks,Enabled,SaltCount);
                        Exhaustive &= F.Silver+F.Dried==2*A+2 && F.Lake==B &&
                            F.Dried==(Enabled ? FMath::Min3(2*A+2,C,SaltCount):0);
                    }
    Check(Exhaustive,TEXT("2520 production, salt and drying combinations"));
    FRandomStream R0(91),R1(91),R2(91),R3(91);
    int32 Base=0,Bonus=0;bool Shallow=true;
    for(int32 i=0;i<50000;++i)
    {
        Base+=FishingCatalog::RollSpeciesIndex(240,2,0,R0)==2;
        Bonus+=FishingCatalog::RollSpeciesIndex(240,2,0,R1,FishingKingBonus(Max))==2;
        Shallow &= FishingCatalog::RollSpeciesIndex(239,2,0,R2)==FishingCatalog::RollSpeciesIndex(239,2,0,R3,.05f);
    }
    Check(Shallow && FMath::Abs(Base/50000.-.28)<.012 && FMath::Abs(Bonus/50000.-.33)<.012,FString::Printf(TEXT("matched draws %d/50000 -> %d/50000; shallow unchanged"),Base,Bonus));
    auto TextureCheck=[&](FString Path,int32 X,int32 Y){
        const FString Object=Path+TEXT(".")+FPaths::GetCleanFilename(Path);
        auto* Tex=LoadObject<UTexture2D>(nullptr,*Object);
        FAssetCompilingManager::Get().FinishAllCompilation();
        if (Tex) { UE_LOG(LogTemp,Display,TEXT("FISHTEX %s runtime=%dx%d source=%dx%d srgb=%d UI=%d resident=%d"),*Object,
            Tex->GetSizeX(),Tex->GetSizeY(),Tex->Source.GetSizeX(),Tex->Source.GetSizeY(),int32(Tex->SRGB),int32(Tex->LODGroup==TEXTUREGROUP_UI),int32(Tex->NeverStream)); }
        else { UE_LOG(LogTemp,Display,TEXT("FISHTEX missing %s"),*Object); }
        Check(Tex && Tex->GetSizeX()==X && Tex->GetSizeY()==Y && Tex->SRGB && Tex->LODGroup==TEXTUREGROUP_UI && Tex->NeverStream,Path);
    };
    for(int32 i=24;i<28;++i)TextureCheck(TEXT("/Game/ColdSteelUI/OutpostUpgrades/")+FPaths::GetBaseFilename(TrackIconFile(i)),256,256);
    TextureCheck(TEXT("/Game/ColdSteelUI/OutpostUpgrades/FishingCabinCamp"),672,322);
    TextureCheck(TEXT("/Game/ColdSteelData/Icons/Fishing/fish_salted_dried"),256,768);
    for(auto* F:{TEXT("fish_lake_trout"),TEXT("fish_stream_trout"),TEXT("fish_king_trout")})
        TextureCheck(FString(TEXT("/Game/ColdSteelData/Icons/Fishing/"))+F,256,768);
#include "assets.inc"
    auto* Mesh=LoadObject<UStaticMesh>(nullptr,TEXT("/Game/ForestPathStudy/VillageRegion/FishingCabin/Fish/SM_FC_DriedHangingFish"));
    Check(Mesh && Mesh->GetNumLODs()>=1 && Mesh->GetStaticMaterials().Num()>=2,FString::Printf(TEXT("salted fish mesh, Nanite setting %d"),Mesh?int32(Mesh->GetNaniteSettings().bEnabled):-1));
    auto Dried=M->CreateItem(CuredTrout,1);
    Check(Dried.Definition==CuredTrout && Dried.Width==1 && Dried.Height==3 && Dried.StackMax==10 &&
        ColdSteelFood::LifetimeDays(Dried)==12 && ColdSteelFood::AllowsWeightedMerge(Dried),TEXT("salted trout item footprint stack lifetime and merge"));
    auto Blank=M->Snapshot();Blank.Items.Reset();Blank.AmmoPouch.Reset();Blank.CampfireInventoryRevision=0;
    Blank.CampfireWorldReceipts.Reset();Blank.PendingOutpostItems.Reset();Blank.Hotbar.Init(TEXT(""),4);
    Blank.HotbarDefinitions.Init(TEXT(""),4);for(auto& B:Blank.QuickBindings)B=FColdSteelQuickBinding();
    Blank.ActiveProductionTool.Reset();Blank.WarehousePages=1;Blank.WarehouseUpgradeRanks=0;
    auto Salt=M->CreateItem(DrySalt,5);Salt.Place=4;Salt.Cell=0;Salt.Container.Empty();
    Blank.Items.Add(Salt);M->AdoptNetMirror(Blank);
    FString Info;
    Check(!M->FishDryingEnabled(Id,Gen),TEXT("default manual choice off"));
    bool Result=M->ReceiveFishingDelivery(Id,Gen,0,Max,FString(),Info);
    if (!Result) UE_LOG(LogTemp,Display,TEXT("FISHCHECK reject=%s"),*M->ResultMessage());
    Check(Result && Count(M->ProfileView(),DrySalt)==5 && Count(M->ProfileView(),SilverTrout)==12 && Count(M->ProfileView(),LakeTrout)==5,TEXT("off delivers all fish without salt"));
    Check(M->SetFishDrying(Id,Gen,true,FString()) && M->FishDryingEnabled(Id,Gen) && !M->FishDryingEnabled(Id,Gen+1),TEXT("per-generation toggle"));
    M->AuditFailNextSave=true;
    Check(!M->ReceiveFishingDelivery(Id,Gen,1,Max,FString(),Info) && Count(M->ProfileView(),DrySalt)==5 && Count(M->ProfileView(),CuredTrout)==0,TEXT("failed persistence rolls back salt and fish"));
    M->AuditFailNextSave=false;
    Check(M->ReceiveFishingDelivery(Id,Gen,1,Max,FString(),Info) && Count(M->ProfileView(),DrySalt)==0 &&
        Count(M->ProfileView(),CuredTrout)==5 && Count(M->ProfileView(),SilverTrout)==19 && Count(M->ProfileView(),LakeTrout)==10,TEXT("retry preserves previous catch and converts only new silver"));
    const auto Revision=M->ProfileView().CampfireInventoryRevision;
    Check(M->ReceiveFishingDelivery(Id,Gen,1,Max,FString(),Info) && Info.IsEmpty() &&
        M->ReceiveFishingDelivery(Id,Gen,0,Max,FString(),Info) && M->ProfileView().CampfireInventoryRevision==Revision,TEXT("duplicate and rewound days do not spend twice"));
    auto* Net=NewObject<UColdSteelProfileSave>();Net->Profile=M->Snapshot();TArray<uint8> Blob;
    const bool Encoded=ColdSteelProfileTransfer::SaveToBlob(Net,Blob);
    auto* Received=Encoded?ColdSteelProfileTransfer::BlobToSave(Blob):nullptr;
    Check(Received && Received->Profile.CampfireWorldReceipts.OrderIndependentCompareEqual(Net->Profile.CampfireWorldReceipts) &&
        Count(Received->Profile,CuredTrout)==5,TEXT("profile network blob preserves receipt, toggle and fish"));
    auto* WS=NewObject<UTemperateHillsSave>();WS->WorldId=Id;WS->OutpostUpgradeRanksExt=Max;WS->FishingLastDay=7;WS->FishingGeneration=Gen;WS->bFishingCabinRepaired=true;
    TArray<uint8> SaveBytes;UGameplayStatics::SaveGameToMemory(WS,SaveBytes);
    auto* WS2=Cast<UTemperateHillsSave>(UGameplayStatics::LoadGameFromMemory(SaveBytes));
    Check(WS2 && WS2->WorldId==Id && WS2->FishingLastDay==7 && WS2->FishingGeneration==Gen && WS2->bFishingCabinRepaired &&
          WS2->OutpostUpgradeRanksExt==Max,TEXT("world save roundtrip ranks, generation and day"));
    Check(M->SetFishDrying(Id,Gen,false,FString()) && !M->FishDryingEnabled(Id,Gen),TEXT("drying can be turned back off"));
    auto Busy=Blank;Busy.Items.Reset();
    for(int32 C=0;C<ColdSteelWarehouse::CellsPerPage;++C)
    {
        auto Filler=M->CreateItem(DrySalt,1);Filler.Cell=C;Filler.Place=ColdSteelWarehouse::Place;Filler.Container.Empty();
        Busy.Items.Add(Filler);
    }
    M->AdoptNetMirror(Busy);
    Check(M->ReceiveFishingDelivery(Id,Gen+1,2,Max,FString(),Info) &&
        M->ProfileView().PendingOutpostItems.FindRef(SilverTrout)==12 && M->ProfileView().PendingOutpostItems.FindRef(LakeTrout)==5,TEXT("full warehouse reserves both species"));
    auto Free=M->Snapshot();Free.Items.Reset();M->AdoptNetMirror(Free);
    const int32 Flushed=M->TryFlushPendingOutpostItems(FString(),false);
    Check(Flushed>0 && M->ProfileView().PendingOutpostItems.IsEmpty() && Count(M->ProfileView(),SilverTrout)==12 && Count(M->ProfileView(),LakeTrout)==5,TEXT("queued cargo flushes after space opens"));
    auto Guest=Blank;Guest.NetworkProfileId=FGuid::NewGuid();Guest.Items[0].Count=2;
    auto PersonalSalt=M->CreateItem(DrySalt,8);PersonalSalt.Place=0;PersonalSalt.Cell=0;PersonalSalt.Container.Empty();
    Guest.Items.Add(PersonalSalt);
    auto* Shadow=M->CreateShadowModel(Guest);
    auto* GuestPawn=W->SpawnActor<AFPSGAMECharacter>();
    auto* PS=W->SpawnActor<AColdSteelPlayerState>();
    const FString GuestSlot=TEXT("ColdSteel_FisheryGuest_")+Suffix;
    if (Shadow && GuestPawn && PS)
    {
        PS->ShadowModel=Shadow;PS->SlotName=GuestSlot;PS->bGuestInitialized=true;
        GuestPawn->SetPlayerState(PS);Shadow->CurrentPawn=GuestPawn;
        const bool GuestOK=Shadow->SetFishDrying(Id,Gen,true,GuestSlot) &&
            Shadow->ReceiveFishingDelivery(Id,Gen,1,Max,GuestSlot,Info);
        Check(GuestOK && Count(Shadow->ProfileView(),CuredTrout)==2 && Count(Shadow->ProfileView(),SilverTrout)==10 &&
            Count(Shadow->ProfileView(),DrySalt)==0 && Count(M->ProfileView(),CuredTrout)==0,TEXT("separate guest shadow and partial salt, host inventory unchanged"));
        Check(Shadow->ProfileView().Items.ContainsByPredicate([](const FColdSteelItem& I)
            {return I.Place==0 && I.Definition==DrySalt && I.Count==8;}),TEXT("never consume salt in backpack"));
        const auto* Disk=Cast<UColdSteelProfileSave>(UGameplayStatics::LoadGameFromSlot(GuestSlot,0));
        Check(Disk && Count(Disk->Profile,CuredTrout)==2 && Count(Disk->Profile,LakeTrout)==5 &&
            Disk->Profile.CampfireWorldReceipts.FindRef(FishLedger(Id,Gen)+TEXT(".Through"))==2,TEXT("guest save readback with delivery watermark"));
        Check(!Shadow->ReceiveFishingDelivery(Id,Gen,2,Max,GuestSlot+TEXT("Wrong"),Info) &&
              Count(Shadow->ProfileView(),SilverTrout)==10,TEXT("wrong guest slot rejected"));
        const int64 Stamp=Shadow->InventoryRevision();
        const TArray<TPair<FString,int64>> Loot={{SilverTrout,1}};
        const bool Granted=Shadow->CommitDungeonEvent(Shadow->Snapshot(),NAME_None,Loot,FVector(65.,0.,0.),PS);
        const auto* Persisted=Cast<UColdSteelProfileSave>(UGameplayStatics::LoadGameFromSlot(GuestSlot,0));
        Check(Granted && Persisted && Persisted->Profile.CampfireInventoryRevision==Stamp+1 &&
            Persisted->Profile.Items.ContainsByPredicate([](const FColdSteelItem& I){
                return I.Place==0 && I.Definition==SilverTrout && I.Count==1 && I.Width==1 && I.Height==3;
            }) && Count(Persisted->Profile,SilverTrout)==10,TEXT("guest rod catch persists next revision without touching warehouse"));
    }
    else Check(false,TEXT("guest fixture"));
#include "checks.inc"
    FFileHelper::SaveStringToFile(Report,*(Root/TEXT("FisheryReport.txt")));
    UE_LOG(LogTemp,Display,TEXT("FISHCHECK done %d checks, %d failures"),N,Fail);
    M->bPersistenceBlocked=true;GI->Shutdown();GEngine->DestroyWorldContext(W);W->DestroyWorld(false);GI->RemoveFromRoot();
    FCommandLine::Set(*Original);
    return Fail?1:0;
}
