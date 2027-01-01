#include "ColdSteelDoor.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "../NPC/MountainObservatoryScientist.h"
#include "EngineUtils.h"
#include "../Dungeons/DungeonRoomSubsystem.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "ColdSteelSlidingDoor.h"
#include "ColdSteelRevolvingDoor.h"
#include "ColdSteelWindow.h"
#include "Components/SceneComponent.h"
#include "Components/BoxComponent.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"
#include "Net/UnrealNetwork.h"

namespace
{
    // 门框与门板都是本工程按网格尺寸烘焙的包模型副本（SourceAssets/SingleDoor20260918/
    // bake_single_door_meshes_20260918.py）：门框 40 × 120 × 240（进深 2 格、宽 6 格、高度 12 格——
    // 三轴全部整格，与占格 (2,6,12) 完全一致，2026-09-19 把宽度 114 统一到 120 消除门墙透缝），
    // 门板按洞口同一 Y／Z 比例 → 94.74 × 226.42 cm，仍严丝合缝填满门框洞口。
    // 资产名不带高度，再调高度只改烘焙脚本的 HEIGHT_CM 重跑。换外观只需改这两个默认值。
    // 名字按类区分：这三个门的 .cpp 会被 UBT 合并进同一个 unity 文件，
    // 匿名命名空间在合并块里是共享的，同名常量会报 C2374 重定义。
    const TCHAR* SingleDoorLeafMesh=TEXT("/Game/Props/SingleDoor20260918/SM_SingleDoorLeaf_D40.SM_SingleDoorLeaf_D40");
    const TCHAR* SingleDoorFrameMesh=TEXT("/Game/Props/SingleDoor20260918/SM_SingleDoorFrame_D40.SM_SingleDoorFrame_D40");
    // 开/关门音效（qubodup DoorSet，CC0）：子类（铁门）在构造里换成自己的声音。
    const TCHAR* DoorOpenSoundPath=TEXT("/Game/Audio/Interactions/DoorAudio20261004/S_Door_Open.S_Door_Open");
    const TCHAR* DoorCloseSoundPath=TEXT("/Game/Audio/Interactions/DoorAudio20261004/S_Door_Close.S_Door_Close");
    // 构造期占位值：BeginPlay 的 AlignGeometry 会按网格包围盒重算铰链与门板位置，改网格无需改这里。
    constexpr float LeafHalfWidth=45.f;
    constexpr float LeafCenterZ=100.f;
}

AColdSteelDoor::AColdSteelDoor()
{
    PrimaryActorTick.bCanEverTick=true;
    bReplicates=true;SetReplicateMovement(true);
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("DoorRoot")));

    Frame=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("DoorFrame"));
    Frame->SetupAttachment(GetRootComponent());
    Frame->SetMobility(EComponentMobility::Movable);
    Frame->SetCollisionProfileName(TEXT("BlockAll"));
    Frame->SetCanEverAffectNavigation(false);

    Hinge=CreateDefaultSubobject<USceneComponent>(TEXT("DoorHinge"));
    Hinge->SetupAttachment(GetRootComponent());
    Hinge->SetRelativeLocation(FVector(0.f,-LeafHalfWidth,LeafCenterZ));

    Leaf=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("DoorLeaf"));
    Leaf->SetupAttachment(Hinge);
    Leaf->SetRelativeLocation(FVector(0.f,LeafHalfWidth,0.f));
    Leaf->SetMobility(EComponentMobility::Movable);
    Leaf->SetCollisionProfileName(TEXT("BlockAll"));
    Leaf->SetCanEverAffectNavigation(false);

    static ConstructorHelpers::FObjectFinder<UStaticMesh> LeafAsset(SingleDoorLeafMesh);
    static ConstructorHelpers::FObjectFinder<UStaticMesh> FrameAsset(SingleDoorFrameMesh);
    if(LeafAsset.Succeeded())Leaf->SetStaticMesh(LeafAsset.Object);
    if(FrameAsset.Succeeded())Frame->SetStaticMesh(FrameAsset.Object);
    static ConstructorHelpers::FObjectFinder<USoundBase> OpenSoundAsset(DoorOpenSoundPath);
    static ConstructorHelpers::FObjectFinder<USoundBase> CloseSoundAsset(DoorCloseSoundPath);
    if(OpenSoundAsset.Succeeded())OpenSound=OpenSoundAsset.Object;
    if(CloseSoundAsset.Succeeded())CloseSound=CloseSoundAsset.Object;
}

void AColdSteelDoor::MulticastDoorSound_Implementation(bool bOpening)
{
    // 服务器组播（本地也执行）：门所在位置空间化播放；专服无声卡，跳过。
    if(GetNetMode()==NM_DedicatedServer)return;
    if(auto* Sound=bOpening?OpenSound.Get():CloseSound.Get())
        ColdSteelSpatialAudio::PlayAtLocation(this, Sound, GetActorLocation(), EColdSteelAudioTier::IntimateFoley);
}

void AColdSteelDoor::BeginPlay()
{
    Super::BeginPlay();
    // Authored pairs and stall gates swing into the enclosure on both approach sides.
    if(ActorHasTag(TEXT("Door.OpenInwardOnly"))) SetInwardOnly();
    if(HasAuthority() && ActorHasTag(TEXT("ObservatoryQuest.LabDoor3F"))) bQuestLocked = true;
    if(HasAuthority())NetScale=GetActorScale3D();
    else OnRep_Setup();
    AlignGeometry();
    if(HasAuthority()&&ActorHasTag(TEXT("VillageStable.Assembly")))
        Leaf->SetCanEverAffectNavigation(!bOpen);
    if(!HasAuthority())OnRep_Swing();
    LogGeometryOnce();
    if (HasAuthority() && bMonsterAccess)
    {
        MonsterAccessZone=NewObject<UBoxComponent>(this,TEXT("MedicalMonsterDoorAccess"));
        MonsterAccessZone->SetupAttachment(GetRootComponent());
        MonsterAccessZone->SetRelativeLocation(FVector(0,0,LeafExtentCm.Z));
        MonsterAccessZone->SetBoxExtent(FVector(180,LeafExtentCm.Y+60,LeafExtentCm.Z+35));
        MonsterAccessZone->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
        MonsterAccessZone->SetCollisionResponseToAllChannels(ECR_Ignore);
        MonsterAccessZone->SetCollisionResponseToChannel(ECC_Pawn,ECR_Overlap);
        MonsterAccessZone->SetCanEverAffectNavigation(false);
        MonsterAccessZone->SetGenerateOverlapEvents(true);
        MonsterAccessZone->OnComponentBeginOverlap.AddDynamic(this,&AColdSteelDoor::MonsterContact);
        MonsterAccessZone->RegisterComponent();
    }
}

void AColdSteelDoor::MonsterContact(UPrimitiveComponent*,AActor* OtherActor,UPrimitiveComponent*,int32,bool,const FHitResult&)
{
    if (!HasAuthority() || !bMonsterAccess) return;
    const auto* Pawn=Cast<APawn>(OtherActor);
    const auto* Combat=Pawn ? Pawn->FindComponentByClass<UMonsterCombatComponent>() : nullptr;
    if (Combat && !Combat->IsDead()) OpenDoorFrom(Pawn);
}

bool AColdSteelDoor::HasLivingMonsterAtDoor() const
{
    if (!MonsterAccessZone) return false;
    TArray<AActor*> Actors; MonsterAccessZone->GetOverlappingActors(Actors,APawn::StaticClass());
    for (const AActor* Actor:Actors)
        if (const auto* Combat=Actor->FindComponentByClass<UMonsterCombatComponent>(); Combat && !Combat->IsDead()) return true;
    return false;
}

void AColdSteelDoor::Configure(UMaterialInterface* Surface)
{
    if(!Surface)return;
    if(HasAuthority()){NetSurface=Surface;ForceNetUpdate();}
    // 整个门统一材质：门板与门框的**全部**材质槽一起替换（含网格自带的小窗槽），
    // 这样和玩家用同种体素砌出来的墙一致。若要保留原网格的玻璃小窗，
    // 把下面两处循环改回只 SetMaterial(0, Surface) 即可。
    if(Leaf)for(int32 Index=0;Index<FMath::Max(1,Leaf->GetNumMaterials());++Index)Leaf->SetMaterial(Index,Surface);
    if(Frame)for(int32 Index=0;Index<FMath::Max(1,Frame->GetNumMaterials());++Index)Frame->SetMaterial(Index,Surface);
}

void AColdSteelDoor::ConfigureStandaloneLeaf(UStaticMesh* Mesh,bool bPositiveHinge,float OpeningSeconds,float ClosingDelay)
{
    if(HasAuthority())
    {NetLeaf.bStandalone=true;NetLeaf.Mesh=Mesh;NetLeaf.bPositiveHinge=bPositiveHinge;
     NetLeaf.OpeningSeconds=OpeningSeconds;NetLeaf.ClosingDelay=ClosingDelay;ForceNetUpdate();}
    Frame->SetStaticMesh(nullptr);Frame->SetCollisionProfileName(TEXT("NoCollision"));Frame->SetVisibility(false);
    Leaf->SetStaticMesh(Mesh);Leaf->SetRelativeRotation(FRotator(0,bPositiveHinge?180:0,0));
    bHingeOnPositiveY=bPositiveHinge;OpenAngleDegrees=85.f;
    OpenSeconds=OpeningSeconds;AutoCloseSeconds=ClosingDelay;
    AlignGeometry();
}

void AColdSteelDoor::AlignGeometry()
{
    // 关键：StarterContent 的 SM_Door / SM_DoorFrame pivot 在包围盒边缘（门框在底边、门板在角上）。
    // 按 pivot 摆放会把门框顶到半空、门板相对门框偏半个身位；这里一律以“包围盒”为准：
    //   门框：包围盒在 X/Y 居中、底面落在 z=0；
    //   门板：包围盒底面落在 z=0，宽度方向居中于门框洞口，铰链放在门板左边缘。
    HingeSign=bHingeOnPositiveY?1.f:-1.f;
    if(const UStaticMesh* FrameMesh=Frame->GetStaticMesh())
    {
        const FBoxSphereBounds Bounds=FrameMesh->GetBounds();
        Frame->SetRelativeLocation(FVector(-Bounds.Origin.X,-Bounds.Origin.Y,Bounds.BoxExtent.Z-Bounds.Origin.Z));
    }
    if(const UStaticMesh* LeafMesh=Leaf->GetStaticMesh())
    {
        const FBoxSphereBounds Bounds=LeafMesh->GetBounds();
        const float HalfWidth=Bounds.BoxExtent.Y;
        const float RotSign=bHingeOnPositiveY?-1.f:1.f;
        // 铰链装在 bHingeOnPositiveY 指定的一侧，门板整体仍居中于洞口（自由边在另一侧，也就是把手侧）。
        Hinge->SetRelativeLocation(FVector(0.f,HingeSign*HalfWidth,0.f));
        Leaf->SetRelativeLocation(FVector(-RotSign*Bounds.Origin.X,
            -HingeSign*HalfWidth-RotSign*Bounds.Origin.Y,Bounds.BoxExtent.Z-Bounds.Origin.Z));
    }
    CacheLeafBounds();
    Hinge->SetRelativeRotation(FRotator(0.f,CurrentAngle,0.f));
}

void AColdSteelDoor::CacheLeafBounds()
{
    if(const UStaticMesh* Mesh=Leaf?Leaf->GetStaticMesh():nullptr)
    {
        const FBoxSphereBounds Bounds=Mesh->GetBounds();
        LeafExtentCm=Bounds.BoxExtent;
        LeafOriginCm=Bounds.Origin;
    }
}

bool AColdSteelDoor::IsSwingBlocked(float DirectionSign) const
{
    UWorld* World=GetWorld();
    if(!World||!Leaf||LeafExtentCm.IsNearlyZero())return false;
    // 略缩小检测盒：门板底面本来就贴着地面、门框，贴合面不该算“被挡住”。
    const FCollisionShape Shape=FCollisionShape::MakeBox(LeafTestExtent());
    // 只查世界实体：玩家／怪物的碰撞体积不参与“门口被挡”的判定（2026-09-17 用户要求）。
    FCollisionObjectQueryParams ObjectParams;
    ObjectParams.AddObjectTypesToQuery(ECC_WorldStatic);
    ObjectParams.AddObjectTypesToQuery(ECC_WorldDynamic);
    ObjectParams.AddObjectTypesToQuery(ECC_Destructible);
    FCollisionQueryParams Params(SCENE_QUERY_STAT(ColdSteelDoorSwing),false,this);
    Params.AddIgnoredActor(this);
    if(const AActor* Parent=GetAttachParentActor())Params.AddIgnoredActor(Parent);
    // 「门套」豁免：门板容身处周围一圈构件（门框、门梃、过梁、门槛，以及嵌着门板的墙壳分段）
    // 不算阻挡；只有扫掠途中才首次碰到的实体才算障碍。门洞往往只比门板宽几厘米，
    // 门板旋转时铰链侧角尖会擦进紧贴的侧梃凸包——所以豁免盒在门板平面方向放宽，
    // 但厚度方向保持原样：正面顶住门板的箱子仍然算障碍。
    // 没有这条，嵌进房间壳体门洞的门板两个方向都被"挡"而永远拒开（2026-10-07 实测）。
    TSet<const UPrimitiveComponent*> Housing;
    {
        const FVector Extent=LeafTestExtent();
        const FCollisionShape HousingShape=FCollisionShape::MakeBox(
            FVector(Extent.X,Extent.Y+10.f,Extent.Z+10.f));
        TArray<FOverlapResult> Rest;
        const FTransform LeafNow=Leaf->GetComponentTransform();
        if(World->OverlapMultiByObjectType(Rest,LeafNow.TransformPosition(LeafOriginCm),LeafNow.GetRotation(),ObjectParams,HousingShape,Params))
            for(const FOverlapResult& Hit:Rest)if(Hit.Component.IsValid())Housing.Add(Hit.Component.Get());
    }
    const FTransform ActorTransform=GetActorTransform();
    const FTransform LeafLocal=Leaf->GetRelativeTransform();
    const FTransform HingeLocal=Hinge->GetRelativeTransform();
    const float Full=FMath::Abs(OpenAngleDegrees)*(DirectionSign>=0.f?1.f:-1.f);
    const float Samples[]={0.25f,0.5f,0.75f,1.f};
    for(const float Fraction:Samples)
    {
        const FTransform HingeOpen(FQuat(FRotator(0.f,Full*Fraction,0.f)),HingeLocal.GetLocation());
        const FTransform LeafOpen=LeafLocal*HingeOpen*ActorTransform;
        const FVector Centre=LeafOpen.TransformPosition(LeafOriginCm);
        TArray<FOverlapResult> Hits;
        if(!World->OverlapMultiByObjectType(Hits,Centre,LeafOpen.GetRotation(),ObjectParams,Shape,Params))continue;
        for(const FOverlapResult& Hit:Hits)
        {
            const UPrimitiveComponent* Comp=Hit.Component.Get();
            if(!Comp||Housing.Contains(Comp))continue;
            const AActor* Blocker=Hit.GetActor();
            // The observatory actor is WorldDynamic but is a door user, not construction.
            if (Blocker && ActorHasTag(TEXT("ObservatoryQuest.LabDoor3F")) &&
                Blocker->IsA<AMountainObservatoryScientist>()) continue;
            // 门族互免：双开门的两扇门板铰链各在门洞外缘、扫掠路径平行不相交，
            // 即使几何上擦到也同属可开启的门板，不该互相否决。
            if(Blocker&&(Cast<AColdSteelDoor>(Blocker)||Cast<AColdSteelWindow>(Blocker)||
                Cast<AColdSteelSlidingDoor>(Blocker)||Cast<AColdSteelRevolvingDoor>(Blocker)))continue;
            UE_LOG(LogTemp,Display,TEXT("ColdSteelDoor %s 摆动被挡：方向=%s 进度=%.2f 阻挡=%s:%s"),
                *GetName(),DirectionSign>=0.f?TEXT("+"):TEXT("-"),Fraction,*GetNameSafe(Blocker),*GetNameSafe(Comp));
            return true;
        }
    }
    return false;
}

FVector AColdSteelDoor::LeafTestExtent() const
{
    const FVector WorldExtent=LeafExtentCm*Leaf->GetComponentScale().GetAbs();
    return FVector(FMath::Max(1.,WorldExtent.X-2.),FMath::Max(1.,WorldExtent.Y-2.),
        FMath::Max(1.,WorldExtent.Z-4.));
}

bool AColdSteelDoor::LeafOverlapsPawn() const
{
    UWorld* World=GetWorld();
    if(!World||!Leaf||LeafExtentCm.IsNearlyZero())return false;
    FCollisionObjectQueryParams ObjectParams;
    ObjectParams.AddObjectTypesToQuery(ECC_Pawn);
    FCollisionQueryParams Params(SCENE_QUERY_STAT(ColdSteelDoorPawn),false,this);
    Params.AddIgnoredActor(this);
    if(const AActor* Parent=GetAttachParentActor())Params.AddIgnoredActor(Parent);
    const FTransform LeafNow=Leaf->GetComponentTransform();
    return World->OverlapAnyTestByObjectType(LeafNow.TransformPosition(LeafOriginCm),LeafNow.GetRotation(),
        ObjectParams,FCollisionShape::MakeBox(LeafTestExtent()),Params);
}

void AColdSteelDoor::UpdateLeafPawnCollision()
{
    if(!Leaf)return;
    // 关着且已经静止才挡玩家；开门/关门过程中与开着时对 Pawn 放行，门可以从玩家身上扫过去。
    const bool bSettled=FMath::IsNearlyEqual(CurrentAngle,TargetAngle,.5f);
    bool bBlock=!bOpen&&bSettled;
    const bool bBlockingNow=Leaf->GetCollisionResponseToChannel(ECC_Pawn)==ECR_Block;
    // 玩家还站在门板里时先别恢复阻挡，等他离开，免得把人挤住或卡住。
    if(bBlock&&!bBlockingNow&&LeafOverlapsPawn())bBlock=false;
    if(bBlock!=bBlockingNow)
        Leaf->SetCollisionResponseToChannel(ECC_Pawn,bBlock?ECR_Block:ECR_Ignore);
    if(HasAuthority()&&ActorHasTag(TEXT("VillageStable.Assembly"))&&Leaf->CanEverAffectNavigation()!=bBlock)
        Leaf->SetCanEverAffectNavigation(bBlock);
}

void AColdSteelDoor::LogGeometryOnce()
{
    // 刚设置过相对位置，先刷新组件变换再读包围盒，避免读到上一帧的旧值。
    if(Frame)Frame->UpdateComponentToWorld();
    if(Leaf)Leaf->UpdateComponentToWorld();
    const FBox FrameBox=Frame?Frame->Bounds.GetBox():FBox(ForceInit);
    const FBox LeafBox=Leaf?Leaf->Bounds.GetBox():FBox(ForceInit);
    if(!FrameBox.IsValid||!LeafBox.IsValid)return;
    UE_LOG(LogTemp,Display,
        TEXT("ColdSteelDoor %s 门框z=[%.1f,%.1f] 门板z=[%.1f,%.1f] 门框y=[%.1f,%.1f] 门板y=[%.1f,%.1f] 对齐=%s"),
        *GetName(),FrameBox.Min.Z,FrameBox.Max.Z,LeafBox.Min.Z,LeafBox.Max.Z,
        FrameBox.Min.Y,FrameBox.Max.Y,LeafBox.Min.Y,LeafBox.Max.Y,
        (FMath::Abs(LeafBox.Min.Z-FrameBox.Min.Z)<2.f&&LeafBox.Min.Y>=FrameBox.Min.Y-2.f&&LeafBox.Max.Y<=FrameBox.Max.Y+2.f)
            ?TEXT("OK"):TEXT("CHECK"));
}

void AColdSteelDoor::SetQuestLocked(bool bLocked)
{
    if (GetNetMode() == NM_Client || !HasAuthority()) return;
    if (bQuestLocked == bLocked)
    {
        if (bLocked && bOpen) SetDoorOpenAuto(false, 1.f, false);
        return;
    }
    bQuestLocked = bLocked;
    if (bQuestLocked && bOpen)
    {
        SetDoorOpenAuto(false, 1.f, false);
    }
    ForceNetUpdate();
}

void AColdSteelDoor::ToggleDoor()
{
    ToggleDoorFrom(nullptr);
}

void AColdSteelDoor::ToggleDoorFrom(const APawn* InstigatorPawn)
{
    if(GetNetMode()==NM_Client||!HasAuthority()||bQuestLocked)return;
    if(bOpen)CloseDoor();else OpenDoorFrom(InstigatorPawn);
}

bool AColdSteelDoor::TryGetPlayerSideSign(float& OutSign,const APawn* InstigatorPawn) const
{
    const UWorld* World=GetWorld();
    const APlayerController* Controller=World?World->GetFirstPlayerController():nullptr;
    const APawn* Pawn=InstigatorPawn?InstigatorPawn:(Controller?Controller->GetPawn():nullptr);
    if(!Pawn)return false;
    // 门的本地 X 就是门板法线：玩家在 +X 侧还是 −X 侧，决定门该往哪边开。
    const FVector Local=GetActorTransform().InverseTransformPosition(Pawn->GetActorLocation());
    if(FMath::Abs(Local.X)>=5.f)
    {
        OutSign=Local.X>0.f?1.f:-1.f;
        return true;
    }
    // Stand on threshold plane (<5 cm): push along player's facing direction away from player.
    const FVector AimDir=FRotator(0.f,Pawn->GetControlRotation().Yaw,0.f).Vector();
    const float LocalFwdX=GetActorTransform().InverseTransformVectorNoScale(AimDir).X;
    if(FMath::Abs(LocalFwdX)>0.1f)
    {
        OutSign=LocalFwdX>0.f?-1.f:1.f;
        return true;
    }
    if(FMath::Abs(Local.X)>=1.f)
    {
        OutSign=Local.X>0.f?1.f:-1.f;
        return true;
    }
    return false;
}

float AColdSteelDoor::AngleSignForWorldSide(float WorldSideSign) const
{
    return WorldSideSign*HingeSign;
}

void AColdSteelDoor::OpenDoor()
{OpenDoorFrom(nullptr);}

bool AColdSteelDoor::OpenDoorFrom(const APawn* InstigatorPawn)
{
    if(GetNetMode()==NM_Client||!HasAuthority()||bQuestLocked||bOpen)return bOpen;
    // 默认方向由玩家决定：门朝玩家的**反侧**开（等于玩家把门推开），而不是固定方向。
    // 只有在拿不到玩家位置时才退回配置方向 OpenAngleDegrees 的符号。
    float Preferred=(OpenAngleDegrees>=0.f)?1.f:-1.f;
    float PlayerSide=0.f;
    const bool bHasPlayer=TryGetPlayerSideSign(PlayerSide,InstigatorPawn);
    if(bHasPlayer)Preferred=AngleSignForWorldSide(-PlayerSide);
    if(bInwardOnly)Preferred=AngleSignForWorldSide(1.f);
    // 首选那一侧被实体挡住就改从另一侧开（2026-09-17 第二轮要求）。
    OpenDirection=Preferred;
    bOpenFlipped=false;
    if(IsSwingBlocked(Preferred))
    {
        const float Other=-Preferred;
        if(!bInwardOnly&&!IsSwingBlocked(Other)){OpenDirection=Other;bOpenFlipped=true;}
        else
        {
            // 两侧摆动空间都被实体挡住：拒绝开门，不穿墙（2026-10-04 用户拍板：
            // “两侧都被堵时无法开门，除非移除阻挡物”）。玩家自身不算阻挡（IsSwingBlocked 不查 Pawn）。
            UE_LOG(LogTemp,Display,TEXT("ColdSteelDoor %s 两侧摆动空间均被阻挡，拒绝开门"),*GetName());
            return false;
        }
    }
    bOpen=true;
    TargetAngle=FMath::Abs(OpenAngleDegrees)*OpenDirection;
    AutoCloseRemaining=AutoCloseSeconds;
    PublishSwing();
    MulticastDoorSound(true);
    UE_LOG(LogTemp,Display,TEXT("ColdSteelDoor %s 铰链侧=Y%s 玩家侧=%s 开门方向=%s %s"),*GetName(),
        HingeSign>0.f?TEXT("+"):TEXT("-"),
        bHasPlayer?(PlayerSide>0.f?TEXT("+X"):TEXT("-X")):TEXT("未知"),
        OpenDirection>=0.f?TEXT("+"):TEXT("-"),
        bOpenFlipped?TEXT("（推开侧被挡，已反向开）"):TEXT("（朝玩家反侧开）"));
    return true;
}

void AColdSteelDoor::CloseDoor()
{
    if(GetNetMode()==NM_Client||!HasAuthority()||!bOpen)return;
    if (ActorHasTag(TEXT("ObservatoryQuest.LabDoor3F")))
    {
        // Only poll on close attempts, including auto-close while the NPC is asleep.
        for(TActorIterator<AMountainObservatoryScientist> It(GetWorld());It;++It)
        {
            const FVector D=It->GetActorLocation()-GetActorLocation();
            if(It->IsRescued() && FMath::Abs(D.Z)<210. && D.SizeSquared2D()<FMath::Square(165.))
            {
                AutoCloseRemaining=1.f;
                return;
            }
        }
    }
    bOpen=false;
    TargetAngle=0.f;
    AutoCloseRemaining=0.f;
    PublishSwing();
    MulticastDoorSound(false);
}

bool AColdSteelDoor::SetDoorOpenAuto(bool bWantOpen, float PreferredLocalXSign, bool bPlaySound)
{
    if (GetNetMode() == NM_Client || !HasAuthority()) return false;
    if (!bWantOpen)
    {
        if (!bOpen) return true;
        bOpen = false;
        TargetAngle = 0.f;
        AutoCloseRemaining = 0.f;
        PublishSwing();
        if (bPlaySound) MulticastDoorSound(false);
        return true;
    }
    if (bOpen) return true;

    const float SideSign = bInwardOnly ? 1.f : ((PreferredLocalXSign >= 0.f) ? 1.f : -1.f);
    const float Preferred = AngleSignForWorldSide(SideSign);
    OpenDirection = Preferred;
    bOpenFlipped = false;
    if (IsSwingBlocked(Preferred))
    {
        const float Other = -Preferred;
        if (!bInwardOnly && !IsSwingBlocked(Other))
        {
            OpenDirection = Other;
            bOpenFlipped = true;
        }
        else
        {
            UE_LOG(LogTemp, Display, TEXT("ColdSteelDoor %s auto-open blocked on both sides"), *GetName());
            return false;
        }
    }
    bOpen = true;
    TargetAngle = FMath::Abs(OpenAngleDegrees) * OpenDirection;
    AutoCloseRemaining = AutoCloseSeconds;
    PublishSwing();
    if (bPlaySound) MulticastDoorSound(true);
    return true;
}

void AColdSteelDoor::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if(GetNetMode()==NM_Client)CurrentAngle=NetSwing.Angle(GetWorld());
    ApplyAngle(DeltaSeconds);
    UpdateLeafPawnCollision();
    if(GetNetMode()!=NM_Client&&HasAuthority()&&bOpen&&AutoCloseSeconds>0.f&&FMath::IsNearlyEqual(CurrentAngle,TargetAngle,.5f))
    {
        AutoCloseRemaining-=DeltaSeconds;
        if(AutoCloseRemaining<=0.f)
        {
            if(bMonsterAccess && HasLivingMonsterAtDoor())AutoCloseRemaining=1.f;
            else CloseDoor();
        }
    }
    // Native swing doors are woken by the interaction or its replicated state.
    // A closed leaf still overlapping a pawn must keep polling until it can block.
    if (GetClass() == StaticClass() && CurrentAngle == TargetAngle &&
        !(GetNetMode() != NM_Client && HasAuthority() && bOpen && AutoCloseSeconds > 0.f) &&
        (bOpen || Leaf->GetCollisionResponseToChannel(ECC_Pawn) == ECR_Block))
        SetActorTickEnabled(false);
}

void AColdSteelDoor::ApplyAngle(float DeltaSeconds)
{
    if(FMath::IsNearlyEqual(CurrentAngle,TargetAngle,.05f))
    {
        // 审计 C1（2026-09-23）：静止分支原来直接 return，最后 ≤0.05° 的残差永远不落进铰链——
        // CurrentAngle==TargetAngle 而组件不是，状态与表示不一致（窗版本是落的）。这里补齐。
        CurrentAngle=TargetAngle;
        Hinge->SetRelativeRotation(FRotator(0.f,CurrentAngle,0.f));
        return;
    }
    const float Step=FMath::Max(1.f,OpenSeconds>KINDA_SMALL_NUMBER?OpenAngleDegrees/OpenSeconds:180.f);
    CurrentAngle=FMath::FInterpConstantTo(CurrentAngle,TargetAngle,GetNetMode()!=NM_Client&&HasAuthority()?DeltaSeconds:0.f,Step);
    Hinge->SetRelativeRotation(FRotator(0.f,CurrentAngle,0.f));
}

void AColdSteelDoor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AColdSteelDoor,NetSwing);
    DOREPLIFETIME(AColdSteelDoor,NetSurface);
    DOREPLIFETIME(AColdSteelDoor,NetScale);
    DOREPLIFETIME(AColdSteelDoor,NetLeaf);
    DOREPLIFETIME(AColdSteelDoor,bQuestLocked);
}

void AColdSteelDoor::PublishSwing()
{
    if (GetClass() == StaticClass()) SetActorTickEnabled(true);
    if(GetNetMode()==NM_Client)return;
    NetSwing.bOpen=bOpen;NetSwing.From=CurrentAngle;NetSwing.To=TargetAngle;
    NetSwing.Direction=OpenDirection;NetSwing.StartedAt=FColdSteelDoorNetState::Now(GetWorld());
    NetSwing.Speed=FMath::Max(1.f,OpenSeconds>KINDA_SMALL_NUMBER?FMath::Abs(OpenAngleDegrees)/OpenSeconds:180.f);
    UpdateLeafPawnCollision();ForceNetUpdate();
    if(GetNetMode()!=NM_Client&&!GetIsReplicated())
        for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
            if(auto* PC=It->Get();PC&&!PC->IsLocalController())
                if(auto* PS=PC->GetPlayerState<AColdSteelPlayerState>())PS->ClientGeneratedDoorSwing(UDungeonRoomSubsystem::SceneActorKey(this),NetSwing);
}

void AColdSteelDoor::ApplyNetworkSwing(const FColdSteelDoorNetState& State,bool bSound)
{
    if(GetNetMode()!=NM_Client||State.StartedAt<NetSwing.StartedAt)return;
    const bool Changed=State.StartedAt!=NetSwing.StartedAt||State.To!=NetSwing.To;
    NetSwing=State;OnRep_Swing();
    if(bSound&&Changed)MulticastDoorSound_Implementation(State.bOpen);
}

void AColdSteelDoor::OnRep_Swing()
{
    if (GetClass() == StaticClass()) SetActorTickEnabled(true);
    bOpen=NetSwing.bOpen;TargetAngle=NetSwing.To;OpenDirection=NetSwing.Direction;
    CurrentAngle=NetSwing.Angle(GetWorld());
    ApplyAngle(0.f);UpdateLeafPawnCollision();
}

void AColdSteelDoor::OnRep_Setup()
{
    SetActorScale3D(NetScale);
    if(NetLeaf.bStandalone)ConfigureStandaloneLeaf(NetLeaf.Mesh,NetLeaf.bPositiveHinge,NetLeaf.OpeningSeconds,NetLeaf.ClosingDelay);
    if(NetSurface)Configure(NetSurface);
    AlignGeometry();OnRep_Swing();
}
