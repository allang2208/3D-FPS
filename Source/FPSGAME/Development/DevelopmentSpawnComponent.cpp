#include "DevelopmentSpawnComponent.h"
#include "../Monsters/UnknownHumanoid.h"
#include "../Monsters/ChestSerpentElite.h"
#include "../Monsters/ShadowWidowLord.h"
#include "../Monsters/WildlifeAnimal.h"
#include "../Monsters/WildlifeSubsystem.h"
#include "../Monsters/HangingBellM09.h"
#include "../Monsters/LurkerM08Monster.h"
#include "../Monsters/M09CeilingRoute.h"
#include "../Monsters/FatZombiePusPool.h"
#include "../Monsters/LanternMinerProjectile.h"
#include "../Monsters/DemolisherBombProjectile.h"
#include "../Monsters/BlueCrystalShardProjectile.h"
#include "../Monsters/BlueCrystalResearcherAttacks.h"
#include "../Monsters/BlueCrystalKnightAttacks.h"
#include "../Monsters/BlueCrystalSeveredHand.h"
#include "../Monsters/AshenHornbearerAttacks.h"
#include "../Monsters/GrizzlyTuning.h"
#include "../Monsters/RootseerRootEntangle.h"
#include "../Monsters/RootseerSporeDomain.h"
#include "../Monsters/RootseerSummonedEye.h"
#include "EngineUtils.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "NavigationData.h"
#include "NavigationSystem.h"

UDevelopmentSpawnComponent::UDevelopmentSpawnComponent()
{
    PrimaryComponentTick.bCanEverTick = false;
    auto Add = [this](const TCHAR* Id, const TCHAR* Name, const TCHAR* Path, float Radius)
    {
        auto& Entry = Monsters.AddDefaulted_GetRef();
        Entry.Id = Id; Entry.Name = FText::FromString(Name);
        Entry.CharacterClass = TSoftClassPtr<ACharacter>(FSoftObjectPath(Path));
        Entry.FootprintRadius = Radius;
    };
    Add(TEXT("FatZombie"), TEXT("感染者"), TEXT("/Script/FPSGAME.FatZombie"), 60.f);
    Add(TEXT("Mutant3"), TEXT("突变体-3"), TEXT("/Script/FPSGAME.Mutant3"), 50.f);
    Add(TEXT("NurseZombie"), TEXT("护士僵尸"), TEXT("/Game/Monsters/NurseZombie/BP_NurseZombie.BP_NurseZombie_C"), 44.f);
    Add(TEXT("MinerZombie"), TEXT("矿工（十字镐）"), TEXT("/Script/FPSGAME.MinerZombie"), 44.f);
    Add(TEXT("HammerMinerZombie"), TEXT("矿工（短锤）"), TEXT("/Script/FPSGAME.HammerMinerZombie"), 44.f);
    Add(TEXT("LanternMinerZombie"), TEXT("提灯矿工"), TEXT("/Script/FPSGAME.LanternMinerZombie"), 44.f);
    Add(TEXT("DemolisherMinerZombie"), TEXT("爆破专家"), TEXT("/Script/FPSGAME.DemolisherMinerZombie"), 44.f);
    Add(TEXT("ForemanZombie"), TEXT("僵尸工头"), TEXT("/Script/FPSGAME.ForemanZombie"), 62.f);
    Add(TEXT("CrystalCorruptedMiner"), TEXT("晶体侵蚀的矿工（首领）"), TEXT("/Script/FPSGAME.CrystalCorruptedMiner"), 48.f);
    Add(TEXT("SupportBeamBrute"), TEXT("矿井搬运工"), TEXT("/Script/FPSGAME.SupportBeamBrute"), 56.f);
    Add(TEXT("BlueCrystalOreSpider"), TEXT("蓝晶矿石蜘蛛"), TEXT("/Script/FPSGAME.BlueCrystalOreSpider"), 64.f);
    Add(TEXT("BlueCrystalResearcher"), TEXT("蓝晶受控研究员"), TEXT("/Script/FPSGAME.BlueCrystalResearcher"), 46.f);
    Add(TEXT("FreshlyCorruptedResearcher"), TEXT("刚被侵蚀的研究员（精英）"), TEXT("/Script/FPSGAME.FreshlyCorruptedResearcher"), 38.f);
    Add(TEXT("BlueCrystalKnight"), TEXT("侵蚀骑士·Анна"), TEXT("/Script/FPSGAME.BlueCrystalKnight"), 70.f);
    Add(TEXT("ScorchedFireMage"), TEXT("侵蚀魔法师·Павел（首领）"), TEXT("/Script/FPSGAME.ScorchedFireMage"), 58.f);
    Add(TEXT("AbyssalChoirMatriarch"), TEXT("深渊鸣母（首领）"), TEXT("/Script/FPSGAME.AbyssalChoirMatriarch"), 250.f);
    Add(TEXT("BlueCrystalSeveredHand"), TEXT("被侵蚀的左手"), TEXT("/Script/FPSGAME.BlueCrystalSeveredHand"), 48.f);
    Add(TEXT("MagicCrystalConstruct"), TEXT("魔晶构造体"), TEXT("/Script/FPSGAME.MagicCrystalConstructBoss"), 132.f);
    Add(TEXT("MagicCrystalObelisk"), TEXT("魔晶方尖碑（首领）"), TEXT("/Script/FPSGAME.MagicCrystalObelisk"), 166.f);
    Add(TEXT("SymbioticHeart"), TEXT("共生心脏（隐藏首领）"), TEXT("/Script/FPSGAME.SymbioticHeartBoss"), 72.f);
    Add(TEXT("GantryWinchJuggernaut"), TEXT("绞骸铁魔（首领）"), TEXT("/Script/FPSGAME.GantryWinchJuggernautBoss"), 95.f);
    Add(TEXT("ChestSerpent"), TEXT("宝箱蛇（领主）"), TEXT("/Script/FPSGAME.ChestSerpentElite"), 72.f);
    Add(TEXT("ShadowWidow"), TEXT("碑影圣母（领主）"), TEXT("/Script/FPSGAME.ShadowWidowLord"), 78.f);
    Add(TEXT("WitchRebuilt"), TEXT("巫婆"), TEXT("/Script/FPSGAME.WitchRebuiltMonster"), 65.f);
    Add(TEXT("RootseerLord"), TEXT("魔眼菌丝树精（首领）"), TEXT("/Script/FPSGAME.RootseerLordMonster"), 85.f);
    Add(TEXT("LanternHusk"), TEXT("提灯畸偶"), TEXT("/Script/FPSGAME.LanternHuskMonster"), 54.f);
    Add(TEXT("CandleHusk"), TEXT("持烛魔偶"), TEXT("/Script/FPSGAME.CandleHuskMonster"), 54.f);
    Add(TEXT("BriarHood"), TEXT("枯枝兜帽（园艺剪）"), TEXT("/Script/FPSGAME.BriarHoodMonster"), 52.f);
    Add(TEXT("BriarHoodShotgun"), TEXT("枯枝兜帽（霰弹枪）"), TEXT("/Script/FPSGAME.BriarHoodShotgunMonster"), 52.f);
    Add(TEXT("DrownedNun"), TEXT("溺亡修女（领主）"), TEXT("/Script/FPSGAME.DrownedNunLord"), 52.f);
    Add(TEXT("SteleCantor"), TEXT("千唇聆渊者（领主）"), TEXT("/Script/FPSGAME.SteleCantorLord"), 130.f);
    Add(TEXT("BelltailSerpent"), TEXT("????????"), TEXT("/Script/FPSGAME.BelltailSerpentLord"), 108.f);
    Add(TEXT("ChainWatcher"), TEXT("提灯观者（首领）"), TEXT("/Script/FPSGAME.ChainWatcherMonster"), 68.f);
    Add(TEXT("EyelessWatcher"), TEXT("无眼观者（首领）"), TEXT("/Script/FPSGAME.EyelessWatcherMonster"), 68.f);
    Add(TEXT("PriestessGuard"), TEXT("秘陵祭卫（祭师守卫·领主）"), TEXT("/Script/FPSGAME.PriestessGuardLord"), 42.f);
    Add(TEXT("AshenHornbearer"), TEXT("烬角圣鹿（领主）"), TEXT("/Script/FPSGAME.AshenHornbearerLord"), 85.f);
    Add(TEXT("CrimsonAntlerMoth"), TEXT("赤角飞蛾（精英）"), TEXT("/Script/FPSGAME.CrimsonAntlerMoth"), 120.f);
    Add(TEXT("Loadbearer"), TEXT("负碑刑徒（领主）"), TEXT("/Script/FPSGAME.LoadbearerLord"), 181.25f);
    Add(TEXT("DarkHighPriest"), TEXT("黑暗大祭司（隐藏领主）"), TEXT("/Script/FPSGAME.DarkHighPriestBoss"), 92.f);
    Add(TEXT("FleshHand"), TEXT("异变巨手"), TEXT("/Game/Monsters/FleshHand/BP_FleshHand.BP_FleshHand_C"), 120.f);
    Add(TEXT("FleshHandMinion"), TEXT("小皮肤手"), TEXT("/Game/Monsters/FleshHand/BP_FleshHandMinion.BP_FleshHandMinion_C"), 40.f);
    Add(TEXT("HandBrain"), TEXT("手脑"), TEXT("/Game/Monsters/HandBrain/BP_HandBrain.BP_HandBrain_C"), 125.f);
    Add(TEXT("PoisonMaggot"), TEXT("毒蛆"), TEXT("/Game/Monsters/PoisonMaggot/BP_PoisonMaggot.BP_PoisonMaggot_C"), 120.f);
    Add(TEXT("Wolf"), TEXT("野狼"), TEXT("/Game/Monsters/Wolf/BP_WolfMonster.BP_WolfMonster_C"), 100.f);
    Add(TEXT("ForestWolf"), TEXT("森林狼"), TEXT("/Script/FPSGAME.ForestWolfMonster"), 85.f);
    Add(TEXT("GrizzlyBear"), TEXT("灰熊（精英）"), TEXT("/Script/FPSGAME.GrizzlyBearMonster"), GrizzlyTuning::Guard);
    // Ambient wildlife: data comes from Content/ColdSteelData/wildlife.json.
    Add(TEXT("WildlifeDeerDoe"), TEXT("母鹿（野生）"), TEXT("/Game/Monsters/Wildlife/DeerDoe/BP_WL_DeerDoe.BP_WL_DeerDoe_C"), 60.f);
    Add(TEXT("WildlifeDeerStag"), TEXT("公鹿（野生）"), TEXT("/Game/Monsters/Wildlife/DeerStag/BP_WL_DeerStag.BP_WL_DeerStag_C"), 70.f);
    Add(TEXT("WildlifeBoar"), TEXT("野猪（野生）"), TEXT("/Game/Monsters/Wildlife/Pig/BP_WL_Pig.BP_WL_Pig_C"), 70.f);
    Add(TEXT("WildlifeFox"), TEXT("狐狸（野生）"), TEXT("/Game/Monsters/Wildlife/Fox/BP_WL_Fox.BP_WL_Fox_C"), 45.f);
    Add(TEXT("WildlifeCrow"), TEXT("乌鸦（野生）"), TEXT("/Game/Monsters/Wildlife/Crow/BP_WL_Crow.BP_WL_Crow_C"), 30.f);
    Add(TEXT("ZombieDog"), TEXT("僵尸犬"), TEXT("/Game/Monsters/ZombieDog/V1/BP_ZombieDog.BP_ZombieDog_C"), 100.f);
    Add(TEXT("InfectedDog"), TEXT("感染犬"), TEXT("/Game/Monsters/InfectedDog/BP_InfectedDog.BP_InfectedDog_C"), 100.f);
    Add(TEXT("FacelessSecurity"), TEXT("安保员 M-01"), TEXT("/Game/Monsters/FacelessSecurity/BP_FacelessSecurity.BP_FacelessSecurity_C"), 44.f);
    Add(TEXT("FacelessReceptionist"), TEXT("接待员 M-01"), TEXT("/Game/Monsters/FacelessReceptionist/BP_FacelessReceptionist.BP_FacelessReceptionist_C"), 44.f);
    Add(TEXT("FacelessResearcher"), TEXT("研究员 M-01"), TEXT("/Game/Monsters/FacelessResearcher/BP_FacelessResearcher.BP_FacelessResearcher_C"), 44.f);
    Add(TEXT("LivingStaffMale"), TEXT("男性员工 M-01"), TEXT("/Game/Monsters/StaffLiving/BP_LivingStaffMale.BP_LivingStaffMale_C"), 44.f);
    Add(TEXT("LivingStaffFemaleA"), TEXT("女性员工A M-01"), TEXT("/Game/Monsters/StaffLiving/BP_LivingStaffFemaleA.BP_LivingStaffFemaleA_C"), 44.f);
    Add(TEXT("LivingStaffFemaleB"), TEXT("女性员工B M-01"), TEXT("/Game/Monsters/StaffLiving/BP_LivingStaffFemaleB.BP_LivingStaffFemaleB_C"), 44.f);
    Add(TEXT("EcologyGardener"), TEXT("园艺师 M-01"), TEXT("/Game/Monsters/EcologyGardener/BP_EcologyGardener.BP_EcologyGardener_C"), 44.f);
    Add(TEXT("CargoPorter"), TEXT("搬运工 M-01"), TEXT("/Game/Monsters/CargoPorter/BP_CargoPorter.BP_CargoPorter_C"), 44.f);
    Add(TEXT("CargoTechnician"), TEXT("技术员 M-01"), TEXT("/Game/Monsters/CargoTechnician/BP_CargoTechnician.BP_CargoTechnician_C"), 44.f);
    Add(TEXT("NightWardenRig"), TEXT("守寝者 M-01（巨臂挥击）"), TEXT("/Game/Monsters/NightWarden/BP_NightWarden.BP_NightWarden_C"), 100.f);
    Add(TEXT("BellowSacLobber"), TEXT("鼓囊 M-09"), TEXT("/Game/Monsters/BellowSacLobber/BP_BellowSacLobber.BP_BellowSacLobber_C"), 135.f);
    Add(TEXT("LurkerM08"), TEXT("伏窥者 M-10"), TEXT("/Game/Monsters/LurkerM08/BP_LurkerM08.BP_LurkerM08_C"), 135.f);
    Add(TEXT("MantisM27"), TEXT("螳螂 M-11"), TEXT("/Game/Monsters/MantisM27/BP_MantisM27.BP_MantisM27_C"), 65.f);
    Add(TEXT("HundredEyedSlag"), TEXT("百目炉渣 M-12"), TEXT("/Script/FPSGAME.HundredEyedSlagMonster"), 100.f);
    Add(TEXT("HangingBellM09"), TEXT("悬钟 M-13（天花板）"), TEXT("/Script/FPSGAME.HangingBellM09"), 90.f);
    Add(TEXT("SpiralPillarM14"), TEXT("螺柱 M-14"), TEXT("/Game/Monsters/SpiralPillarM14/BP_SpiralPillarM14.BP_SpiralPillarM14_C"), 125.f);
    Add(TEXT("VortexCofferM25"), TEXT("涡电匣 M-30"), TEXT("/Game/Monsters/VortexCofferM25/BP_VortexCofferM25.BP_VortexCofferM25_C"), 225.f);
    Add(TEXT("BlindSupplicantM07"), TEXT("盲祷者 M-31"), TEXT("/Game/Monsters/BlindSupplicantM07/BP_BlindSupplicantM07.BP_BlindSupplicantM07_C"), 100.f);
    Add(TEXT("BoundCongregate"), TEXT("缚群 M-32"), TEXT("/Game/Monsters/BoundCongregate/BP_BoundCongregate.BP_BoundCongregate_C"), 225.f);
    Add(TEXT("M10Mawcrawler"), TEXT("沉匣 M-33"), TEXT("/Game/Monsters/M10Mawcrawler/BP_M10Mawcrawler.BP_M10Mawcrawler_C"), 225.f);
    Add(TEXT("RootCrownRig"), TEXT("根冠 M-34"), TEXT("/Game/Monsters/RootCrown/BP_RootCrownRigPreview.BP_RootCrownRigPreview_C"), 225.f);
    Add(TEXT("IncineratorBossM66Rig"), TEXT("焚骸 M-35（拢灰指扫）"), TEXT("/Game/Monsters/IncineratorBossM66/BP_M66RigPreview.BP_M66RigPreview_C"), 225.f);
    Add(TEXT("HeQue"), TEXT("合阙 M-36（重夹／碾扫／压鸣／恸鸣／跃砸）"), TEXT("/Game/Monsters/HeQue/BP_HeQue.BP_HeQue_C"), 225.f);
    const TCHAR* Groups[] = {TEXT("Melee"), TEXT("Gun"), TEXT("Magic"), TEXT("Bow")};
    const TCHAR* Names[] = {TEXT("近战"), TEXT("枪械"), TEXT("魔法"), TEXT("弓手")};
    for (int32 Group=0; Group<UE_ARRAY_COUNT(Groups); ++Group)
        for (int32 Level : {10,20,30})
        {
            const FString Id=FString::Printf(TEXT("Unknown%s%d"),Groups[Group],Level);
            const FString Label=FString::Printf(TEXT("未知 · %s · %d级"),Names[Group],Level);
            Add(*Id,*Label,TEXT("/Script/FPSGAME.UnknownHumanoid"),44.f);
            Monsters.Last().WeaponGroup=FName(Groups[Group]);
            Monsters.Last().SpawnLevel=Level;
        }
}

void UDevelopmentSpawnComponent::OnRegister()
{
    Super::OnRegister();
    if (!GetWorld() || !GetWorld()->IsGameWorld()) return;

    // Older serialized controllers may predate newer lords & rebuilt monsters. Keep other local entries intact.
    for (const FName Id : {FName(TEXT("ChestSerpent")), FName(TEXT("ShadowWidow")), FName(TEXT("DarkHighPriest")), FName(TEXT("AshenHornbearer")), FName(TEXT("CrimsonAntlerMoth")), FName(TEXT("Loadbearer")), FName(TEXT("ForestWolf")), FName(TEXT("GrizzlyBear")), FName(TEXT("BriarHood")), FName(TEXT("BriarHoodShotgun")), FName(TEXT("DrownedNun")), FName(TEXT("PriestessGuard")), FName(TEXT("SteleCantor"))})
    {
        const auto Matches = [Id](const FDevelopmentMonsterEntry& Item){ return Item.Id == Id; };
        const auto* Native = GetDefault<UDevelopmentSpawnComponent>()->Monsters.FindByPredicate(Matches);
        if (!Native) continue;
        const int32 First = Monsters.IndexOfByPredicate(Matches);
        if (First == INDEX_NONE)
        {
            Monsters.Add(*Native);
            continue;
        }
        Monsters[First] = *Native;
        for (int32 Index = Monsters.Num()-1; Index > First; --Index)
            if (Matches(Monsters[Index])) Monsters.RemoveAt(Index);
    }
}

bool UDevelopmentSpawnComponent::FindLocation(APlayerController* Player, const ACharacter* Defaults,
    float Distance, float Footprint, int32 Attempt, const UNavigationSystemV1* Navigation,
    const ANavigationData* NavData, FVector& Location, FRotator& Facing) const
{
    APawn* Pawn = Player->GetPawn();
    const UCapsuleComponent* Capsule = Defaults->GetCapsuleComponent();
    const float Radius = Capsule->GetScaledCapsuleRadius();
    const float HalfHeight = Capsule->GetScaledCapsuleHalfHeight();
    FVector View; FRotator Look;
    Player->GetPlayerViewPoint(View, Look);
    const FVector Forward = FRotator(0, Look.Yaw, 0).Vector();
    const FVector Right(-Forward.Y, Forward.X, 0);
    // Centre first, then adjacent positions in rows that remain in front of the player.
    const int32 Column = Attempt % 5;
    const int32 Side = Column == 0 ? 0 : (Column % 2 ? (Column + 1) / 2 : -Column / 2);
    const float Spacing = 2.f * FMath::Max(Radius, Footprint) + 30.f;
    FVector Near = Pawn->GetActorLocation() + Forward * (Distance + (Attempt / 5) * Spacing * .5f)
        + Right * Side * Spacing;
    const float FloorZ = Pawn->GetActorLocation().Z - Pawn->GetSimpleCollisionHalfHeight();
    Near.Z = FloorZ;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(DeveloperSpawnPlacement), false, Pawn);
    FHitResult Ground;
    if (!GetWorld()->LineTraceSingleByChannel(Ground, Near + FVector(0,0,200), Near - FVector(0,0,350), ECC_Pawn, Query)) return false;
    if (Ground.GetActor() && Ground.GetActor()->IsA<APawn>()) return false;
    const float MinSlope = FMath::Max(.72f, Defaults->GetCharacterMovement()->GetWalkableFloorZ());
    if (Ground.ImpactNormal.Z < MinSlope || FMath::Abs(Ground.ImpactPoint.Z - FloorZ) > 180.f) return false;
    // A physically empty floor is not necessarily covered by this body's navmesh.
    // Keep placement on the selected spot; do not warp to a distant nav polygon.
    FNavLocation Navigable;
    // Wildlife and floating summons steer without a navmesh, so placement only needs solid ground.
    const bool bNavFree = Defaults->IsA<ALurkerM08Monster>() || Defaults->ActorHasTag(TEXT("Wildlife")) || Defaults->ActorHasTag(TEXT("BlueCrystalSeveredHand")) || Defaults->ActorHasTag(TEXT("MagicCrystalObelisk"));
    if (!bNavFree && (!Navigation || !NavData ||
        !Navigation->ProjectPointToNavigation(Ground.ImpactPoint, Navigable, FVector(10,10,80), NavData)
        || FVector::DistSquared2D(Navigable.Location, Ground.ImpactPoint) > FMath::Square(10.f))) return false;
    const bool Hills=UWildlifeSubsystem::IsWildlifeMap(GetWorld());
    // Fit the upright capsule to the slope's tangent plane. A broad capsule
    // placed with its bottom at the centre sample otherwise starts in the hill.
    const float SlopeLift=Hills?Radius*(1.f/Ground.ImpactNormal.Z-1.f):0.f;
    const float HoverLift = Defaults->ActorHasTag(TEXT("BlueCrystalSeveredHand")) ? 95.f : 0.f;
    const float FloorGap = Defaults->ActorHasTag(TEXT("MagicCrystalObelisk")) ? .25f : 3.f;
    Location = Ground.ImpactPoint + FVector(0,0,HalfHeight + FloorGap + SlopeLift + HoverLift);
    if (GetWorld()->OverlapBlockingTestByChannel(Location, FQuat::Identity, ECC_Pawn,
        FCollisionShape::MakeCapsule(Radius + 2.f, HalfHeight), Query)) return false;
    for (const FVector Offset : { Forward * Footprint, -Forward * Footprint, Right * Footprint, -Right * Footprint })
    {
        FHitResult Edge;
        FVector Probe = Ground.ImpactPoint + Offset;
        if(Hills)Probe.Z-=FVector::DotProduct(Ground.ImpactNormal,Offset)/Ground.ImpactNormal.Z;
        if (!GetWorld()->LineTraceSingleByChannel(Edge, Probe + FVector(0,0,60), Probe - FVector(0,0,80), ECC_Pawn, Query)
            || Edge.ImpactNormal.Z < MinSlope || FMath::Abs(Edge.ImpactPoint.Z - Probe.Z) > 35.f
            || (Edge.GetActor() && Edge.GetActor()->IsA<APawn>())) return false;
    }
    FHitResult Obstacle;
    if (GetWorld()->LineTraceSingleByChannel(Obstacle, View, Location, ECC_Visibility, Query)) return false;
    Facing = FRotator(0, (Pawn->GetActorLocation() - Location).Rotation().Yaw, 0);
    return true;
}

bool UDevelopmentSpawnComponent::IsAvailableInWorld(const FDevelopmentMonsterEntry& Entry) const
{
    const bool Hills=UWildlifeSubsystem::IsWildlifeMap(GetWorld());
    // Hills has no matching ceiling habitat. Use the same map policy for the
    // F6 catalogue and the authority spawn request; indoor maps retain M09.
    if(Hills&&Entry.Id==TEXT("HangingBellM09"))return false;
    // The bear is also a native combat monster. Keep its existing manual
    // entry on other maps without widening the natural hills spawn policy.
    if(Entry.Id==TEXT("GrizzlyBear"))return true;
    return Hills || !UWildlifeSubsystem::IsCatalogClass(Entry.CharacterClass.ToSoftObjectPath());
}

int32 UDevelopmentSpawnComponent::SpawnInFront(FName Id, int32 Count, float DistanceMeters, FText& Result)
{
    auto* Player = Cast<APlayerController>(GetOwner());
    if (!Player || !Player->GetPawn()) { Result = FText::FromString(TEXT("当前没有可用的玩家角色")); return 0; }
    if (!Player->HasAuthority()) { Result = FText::FromString(TEXT("当前连接没有怪物生成权限")); return 0; }
    const auto* Entry = Monsters.FindByPredicate([Id](const auto& Item) { return Item.Id == Id; });
    if (!Entry) { Result = FText::FromString(TEXT("请先选择怪物")); return 0; }
    if (!IsAvailableInWorld(*Entry))
    {
        Result=FText::FromString(Entry->Id==TEXT("HangingBellM09")
            ? TEXT("丘陵区域不生成悬钟，缺少匹配的天花板环境") : TEXT("野生动物仅能在温带丘陵生成"));
        return 0;
    }
    UClass* Class = Entry->CharacterClass.LoadSynchronous();
    if (!Class || Class->HasAnyClassFlags(CLASS_Abstract)) { Result = FText::FromString(TEXT("该怪物的角色资源尚未准备好")); return 0; }
    if(Class->IsChildOf(AHangingBellM09::StaticClass()))
    {
        const auto* M09=Class->GetDefaultObject<AHangingBellM09>();
        if(!M09->VisualMesh){Result=FText::FromString(TEXT("悬钟模型资源尚未准备好"));return 0;}
        FVector View;FRotator Look;Player->GetPlayerViewPoint(View,Look);
        const FVector Forward=FRotator(0,Look.Yaw,0).Vector(),Right=FVector::CrossProduct(FVector::UpVector,Forward);
        const FVector Feet=Player->GetPawn()->GetNavAgentLocation();
        const int32 Wanted=FMath::Clamp(Count,1,10);int32 Created=0;Spawned.RemoveAll([](const auto& Item){return !Item.IsValid();});
        const float RequestedDistance=FMath::Clamp(DistanceMeters,3.f,15.f)*100.f;
        const float SearchDistances[]={RequestedDistance,RequestedDistance*.65f,RequestedDistance*.35f,150.f,0.f};
        for(int32 I=0;I<25&&Created<Wanted;++I)
        {
            const int32 Column=I%5,Side=Column==0?0:(Column%2?(Column+1)/2:-Column/2);
            const FVector Near=Feet+Forward*SearchDistances[I/5]+Right*Side*210.f;
            FVector Ceiling;AM09CeilingRoute* Route=nullptr;
            if(!AM09CeilingRoute::FindPlacement(GetWorld(),Near,Player->GetPawn(),Ceiling,Route))continue;
            // ClearBody already tests the real body; do not reject again on decorative mesh tips.
            FActorSpawnParameters Params;Params.Owner=Player;Params.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
            const FVector Position=Ceiling-FVector(0,0,143);
            if(auto* Monster=GetWorld()->SpawnActor<AHangingBellM09>(Class,Position,FRotator(0,(Feet-Position).Rotation().Yaw,0),Params))
            {
                if(Monster->Dead()){Monster->Destroy();continue;}
                Monster->InitializeHang(Route);Monster->Tags.AddUnique(TEXT("DevelopmentSpawned"));Spawned.Add(Monster);++Created;
            }
        }
        Result=FText::FromString(Created?FString::Printf(TEXT("已在天花板生成 %d / %d 只悬钟"),Created,Wanted):
            TEXT("附近没有实体天花板，或下方空间不足以容纳悬钟；可换到更开阔的有顶位置"));
        return Created;
    }
    const auto* Defaults = Class->GetDefaultObject<ACharacter>();
    const bool bChestSerpent = Defaults->IsA<AChestSerpentElite>();
    const bool bShadowWidow = Defaults->IsA<AShadowWidowLord>();
    const bool bSurfaceCrawler = Defaults->IsA<ALurkerM08Monster>();
    const bool bNavFree = bSurfaceCrawler || Defaults->ActorHasTag(TEXT("Wildlife")) || Defaults->ActorHasTag(TEXT("BlueCrystalSeveredHand")) || Defaults->ActorHasTag(TEXT("MagicCrystalObelisk"));
    const auto* Capsule = Defaults->GetCapsuleComponent();
    const auto* Movement = Defaults->GetCharacterMovement();
    FNavAgentProperties Agent = Movement->GetNavAgentPropertiesRef();
    // Match the runtime movement component's policy: when a monster explicitly disables
    // ShouldUpdateNavAgentWithOwnersCollision() (e.g. ARootseerLordMonster binding BlindSupplicantM07 50x312
    // while floating inside a larger 70x400 hitbox capsule), honor its authored NavAgentProps directly!
    const bool bFromCapsule = Movement->ShouldUpdateNavAgentWithOwnersCollision();
    if (bFromCapsule)
    {
        Agent.AgentRadius = Capsule->GetScaledCapsuleRadius();
        Agent.AgentHeight = Capsule->GetScaledCapsuleHalfHeight() * 2.f;
    }
    else
    {
        if (Agent.AgentRadius <= 0.f) Agent.AgentRadius = Capsule->GetScaledCapsuleRadius();
        if (Agent.AgentHeight <= 0.f) Agent.AgentHeight = Capsule->GetScaledCapsuleHalfHeight() * 2.f;
    }
    const auto* Navigation = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld());
    const ANavigationData* NavData = Navigation ? Navigation->GetNavDataForProps(Agent) : nullptr;
    if (!NavData && !bNavFree)
    {
        Result = FText::FromString(TEXT("当前场景尚未接入怪物导航，暂时无法生成"));
        return 0;
    }
    if (!bNavFree && (NavData->GetConfig().AgentRadius + KINDA_SMALL_NUMBER < Agent.AgentRadius
        || NavData->GetConfig().AgentHeight + KINDA_SMALL_NUMBER < Agent.AgentHeight))
    {
        Result = FText::FromString(FString::Printf(TEXT("当前场景尚未接入%s所需的导航规格"), *Entry->Name.ToString()));
        return 0;
    }
    Count = FMath::Clamp(Count, 1, 10);
    const float MinPlacement = Id==TEXT("GrizzlyBear") ? GrizzlyTuning::StandOff : 300.f;
    const float Distance = FMath::Clamp(DistanceMeters * 100.f, MinPlacement, 1500.f);
    int32 Created = 0;
    TArray<AColdSteelAnimal*> WildlifeGroup;
    auto* Wildlife = GetWorld()->GetSubsystem<UWildlifeSubsystem>();
    const bool bPlacingWildlife = Wildlife && UWildlifeSubsystem::IsCatalogClass(Entry->CharacterClass.ToSoftObjectPath());
    bool bWildlifeSiteRejected = false;
    Spawned.RemoveAll([](const auto& Item) { return !Item.IsValid(); });
    for (int32 Attempt = 0; Attempt < 25 && Created < Count; ++Attempt)
    {
        FVector At; FRotator Rotation;
        if (!FindLocation(Player, Defaults, Distance, Entry->FootprintRadius, Attempt, Navigation, NavData, At, Rotation)) continue;
        if (bPlacingWildlife && !Wildlife->AllowsSpawnAt(At, Capsule->GetScaledCapsuleRadius()))
        {
            bWildlifeSiteRejected = true;
            continue;
        }
        FActorSpawnParameters Params;
        Params.Owner = Player;
        Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::DontSpawnIfColliding;
        Params.bDeferConstruction = bChestSerpent || bShadowWidow || Entry->SpawnLevel>0;
        if (auto* Monster = GetWorld()->SpawnActor<ACharacter>(Class, At, Rotation, Params))
        {
            if (auto* Serpent=Cast<AChestSerpentElite>(Monster))
            {
                if (!Serpent->PrepareClosedSpawn())
                {
                    Serpent->Destroy();
                    Result=FText::FromString(TEXT("宝箱蛇的闭箱模型或显形动画未就绪，已取消生成"));
                    if (!Created) return 0;
                    break;
                }
                Serpent->FinishSpawning(FTransform(Rotation,At));
                if (!IsValid(Serpent)) continue;
            }
            else if (auto* Widow=Cast<AShadowWidowLord>(Monster))
            {
                if (!Widow->PreparePresentation())
                {
                    Widow->Destroy();
                    Result=FText::FromString(TEXT("碑影圣母的模型或动作未就绪，已取消生成"));
                    if (!Created) return 0;
                    break;
                }
                Widow->FinishSpawning(FTransform(Rotation,At));
                if (!IsValid(Widow)) continue;
            }
            else if (auto* Unknown=Cast<AUnknownHumanoid>(Monster); Unknown && Params.bDeferConstruction)
            {
                const auto Role=Entry->WeaponGroup==TEXT("Bow") ? EUnknownRole::Bow : Entry->WeaponGroup==TEXT("Magic") ? EUnknownRole::Magic :
                    Entry->WeaponGroup==TEXT("Gun") ? EUnknownRole::Gun : EUnknownRole::Melee;
                if (!Unknown->Configure(Role,Entry->SpawnLevel))
                {
                    Unknown->Destroy();
                    Result=FText::FromString(TEXT("未知的装备档案生成失败，请查看武器与套装目录"));
                    if (!Created) return 0;
                    break;
                }
                Unknown->FinishSpawning(FTransform(Rotation,At));
            }
            Monster->Tags.AddUnique(TEXT("DevelopmentSpawned"));
            Spawned.Add(Monster); ++Created;
            if (auto* Animal = Cast<AColdSteelAnimal>(Monster)) WildlifeGroup.Add(Animal);
        }
    }
    if (Wildlife) Wildlife->RegisterHillsGroup(WildlifeGroup);
    if (Created == 0 && bWildlifeSiteRejected)
    {
        Result = FText::FromString(TEXT("请选择村庄范围外已加载的丘陵地面生成野生动物"));
        return 0;
    }
    const bool bNavigationBuilding = !bSurfaceCrawler && Created == 0 && UNavigationSystemV1::IsNavigationBeingBuiltOrLocked(GetWorld());
    Result = FText::FromString(Created == 0
        ? (bSurfaceCrawler ? TEXT("玩家前方没有足够容纳伏窥者的实体落脚面，请换一个位置") : bNavigationBuilding ? TEXT("附近导航正在生成，请稍后再生成怪物")
            : TEXT("玩家前方没有同时满足落脚和导航覆盖的位置，请面向可行走区域后重试"))
        : FString::Printf(TEXT("已生成 %d / %d 只%s%s%s"), Created, Count, *Entry->Name.ToString(),
            bChestSerpent ? TEXT("，闭箱伪装中，按 E 或攻击可触发显形") :
            bShadowWidow ? TEXT("，火球与金线术式已启用") : TEXT(""),
            Created < Count ? TEXT("，其余位置被地形或其他物体占用") : TEXT("，面向玩家")));
    return Created;
}

int32 UDevelopmentSpawnComponent::GetSpawnedCount() const
{
    int32 Count = 0;
    for (const auto& Actor : Spawned) if (Actor.IsValid()) ++Count;
    return Count;
}

int32 UDevelopmentSpawnComponent::ClearSpawned()
{
    int32 Count = 0;
    for (const auto& Actor : Spawned) if (Actor.IsValid() && Actor->Destroy()) ++Count;
    for (TActorIterator<AFatZombiePusPool> It(GetWorld()); It; ++It)
        if (It->GetOwner() == GetOwner() && It->ActorHasTag(TEXT("DevelopmentSpawned"))) It->Destroy();
    for (TActorIterator<ALanternBurnZone> It(GetWorld()); It; ++It)
        if (It->GetOwner() == GetOwner() && It->ActorHasTag(TEXT("DevelopmentSpawned"))) It->Destroy();
    for (TActorIterator<ADemolisherBombProjectile> It(GetWorld()); It; ++It)
        if (It->ActorHasTag(TEXT("DevelopmentSpawned"))) It->Destroy();
    for (TActorIterator<ABlueCrystalShardProjectile> It(GetWorld()); It; ++It)
        if (It->ActorHasTag(TEXT("DevelopmentSpawned"))) It->Destroy();
    for (TActorIterator<ABlueCrystalNeedleProjectile> It(GetWorld()); It; ++It)
        if (It->ActorHasTag(TEXT("DevelopmentSpawned"))) It->Destroy();
    for (TActorIterator<ABlueCrystalVeinSpike> It(GetWorld()); It; ++It)
        if (It->ActorHasTag(TEXT("DevelopmentSpawned"))) It->Destroy();
    for (TActorIterator<ABlueCrystalSeveredHand> It(GetWorld()); It; ++It)
        if (It->ActorHasTag(TEXT("DevelopmentSpawned"))) It->Destroy();
    for (TActorIterator<ABlueCrystalVolleyAttack> It(GetWorld()); It; ++It)
        It->Destroy();
    for (TActorIterator<ABlueCrystalDeathShard> It(GetWorld()); It; ++It)
        It->Destroy();
    for (TActorIterator<ARootseerSummonedEye> It(GetWorld()); It; ++It)
        It->Destroy();
    for (TActorIterator<ARootseerSporeDomainActor> It(GetWorld()); It; ++It)
        It->Destroy();
    for (TActorIterator<ARootseerRootEntangleActor> It(GetWorld()); It; ++It)
        It->Destroy();
    for (TActorIterator<AAshenChargeFireTrail> It(GetWorld()); It; ++It)
        if (It->ActorHasTag(TEXT("DevelopmentSpawned"))) It->Destroy();
    for (TActorIterator<AAshenBrazierFireball> It(GetWorld()); It; ++It)
        if (It->ActorHasTag(TEXT("DevelopmentSpawned"))) It->Destroy();
    Spawned.Reset();
    return Count;
}

void UDevelopmentSpawnComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    if (Reason == EEndPlayReason::Destroyed) ClearEnvironment();
    EnvironmentObjects.Reset();
    Spawned.Reset();
    Super::EndPlay(Reason);
}
