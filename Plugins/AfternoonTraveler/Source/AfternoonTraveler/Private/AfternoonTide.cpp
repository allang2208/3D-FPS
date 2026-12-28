#include "AfternoonTide.h"
#include "AfternoonTideTiming.h"
#include "AfternoonVisitor.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/StreamableManager.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/Compression.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "ProceduralMeshComponent.h"
#include "NiagaraSystem.h"
#include "NiagaraComponent.h"
#include "Async/Async.h"

namespace AftRevelation
{
FSoftObjectPath Asset(const FString& Short)
{
    const FString Path=TEXT("/Game/Characters/Afternoon/")+Short;
    return FSoftObjectPath(Path+TEXT(".")+FPaths::GetCleanFilename(Path));
}
const FSoftObjectPath Suit=Asset(TEXT("Tideline/R3/SK_Aft_TideArmor"));
const FSoftObjectPath FaceMesh=Asset(TEXT("Heads/R2/SK_Afternoon_WhiteDragonHead_Kaitlin"));
const FSoftObjectPath Motion=Asset(TEXT("Tideline/R2/A_Afternoon_StarTide_R2"));
const FSoftObjectPath Ripple=Asset(TEXT("Tideline/R3/Materials/M_Tide_Water"));
const FSoftObjectPath Ribbon(TEXT("/Game/NiagaraExamples/FX_Weapons/Trails/NS_SimpleRibbonTrail.NS_SimpleRibbonTrail"));
FSoftObjectPath Skin(int32 Id)
{
    return Asset(FString::Printf(TEXT("Tideline/R3/Materials/M_Tide_%d"),Id));
}
constexpr int32 End=AfternoonTideTiming::End;
constexpr int32 IDs[]={0,1,2,3,4,5,6,7,8,10,11,12,13,14,15,16};
template<class T> T Read(const uint8* Ptr){ T X; FMemory::Memcpy(&X,Ptr,sizeof(T));return X; }
}

struct FTidePackets
{
    TArray<uint8> Data;
    int32 Offset[AftRevelation::End+1]{};
    int32 Capacity[AftRevelation::End+1]{};
    int32 BoundCount=0;
    TArray<FVector> Points;
    TArray<FColor> Colors;
    bool Load()
    {
        using namespace AftRevelation;
        TArray<uint8> Source;
        if(!FFileHelper::LoadFileToArray(Source,*(FPaths::ProjectPluginsDir()/TEXT("AfternoonTraveler/Resources/TideR3.bin"))) || Source.Num()<16) return false;
        const uint8* In=Source.GetData();
        if(FMemory::Memcmp(In,"TIDE",4)!=0 || Read<int32>(In+4)!=3 || Read<int32>(In+8)!=169) return false;
        const int32 Length=Read<int32>(In+12);
        if(Length<169*16 || Length>48*1024*1024) return false;
        Data.SetNumUninitialized(Length);
        if(!FCompression::UncompressMemory(NAME_Zlib,Data.GetData(),Length,In+16,Source.Num()-16)) return false;
        int32 At=0,Counts[End+1]{};
        for(int32 K=0;K<=End;++K)
        {
            if(At>Length-16) return false;
            Offset[K]=At;
            const int32 Count=Read<int32>(Data.GetData()+At);
            if(Count<0 || Count>48000 || Count%3) return false;
            Counts[K]=Count;
            At+=16+Count*10;
        }
        if (At!=Length) return false;
        AfternoonTideTiming::Plan(Counts,Capacity);
        return true;
    }
};

void UAfternoonTide::Prepare(AAfternoonVisitor& Guest,double Start)
{
    using namespace AftRevelation;
    if (Handle || bStarted) return;
    Epoch=Start;
    const auto* GS=Guest.GetWorld()->GetGameState();
    bFinalOnly=Guest.GetNetMode()!=NM_Standalone && GS &&
        AfternoonTideTiming::Sample(GS->GetServerWorldTimeSeconds(),Epoch,-1)==End;
    Idle=Cast<UAnimSequence>(Guest.Outfit->AnimationData.AnimToPlay);
    TArray<FSoftObjectPath> Assets{Suit,FaceMesh,Motion,Skin(3)};
    if (!bFinalOnly)
    {
        Assets.Add(Ripple);
        Assets.Add(Ribbon);
        for (int32 Id:IDs) if (Id!=3) Assets.Add(Skin(Id));
    }
    Handle=UAssetManager::GetStreamableManager().RequestAsyncLoad(Assets,
        FStreamableDelegate::CreateUObject(this,&UAfternoonTide::Loaded));
    if (bFinalOnly) { bStreamReady=true; return; }
    const TWeakObjectPtr<UAfternoonTide> Weak(this);
    Async(EAsyncExecution::ThreadPool,[Weak]()
    {
        TSharedPtr<FTidePackets> Data=MakeShared<FTidePackets>();
        if (!Data->Load())
        {
            UE_LOG(LogTemp,Warning,TEXT("Afternoon: water data unavailable, retaining synchronized form."));
            Data.Reset();
        }
        AsyncTask(ENamedThreads::GameThread,[Weak,Data]()
        {
            if (Weak.IsValid() && Weak->Handle)
            {
                Weak->Packets=Data;
                Weak->bStreamReady=true;
            }
        });
    });
}

void UAfternoonTide::Loaded()
{
    using namespace AftRevelation;
    auto* Guest=Cast<AAfternoonVisitor>(GetOuter());
    if (!IsValid(Guest) || !Guest->bReady || !Handle) return;
    USkeletalMesh* ArmorAsset=Cast<USkeletalMesh>(Suit.ResolveObject());
    USkeletalMesh* FaceAsset=Cast<USkeletalMesh>(FaceMesh.ResolveObject());
    Clip=Cast<UAnimSequence>(Motion.ResolveObject());
    if (!ArmorAsset || !FaceAsset || !Clip || !Idle ||
        ArmorAsset->GetSkeleton()!=Clip->GetSkeleton() || FaceAsset->GetSkeleton()!=Clip->GetSkeleton() ||
        Clip->GetSkeleton()!=Guest->Outfit->GetSkeletalMeshAsset()->GetSkeleton())
    {
        UE_LOG(LogTemp,Error,TEXT("Afternoon: missing or incompatible tide skeleton/clip"));
        return;
    }
    Surface.SetNum(17);
    for (int32 Id:IDs)
    {
        if (bFinalOnly && Id!=3) continue;
        auto* M=Cast<UMaterialInterface>(Skin(Id).ResolveObject());
        if (!M)
        {
            UE_LOG(LogTemp,Error,TEXT("Afternoon: missing tide material %d"),Id);
            return;
        }
        Surface[Id]=UMaterialInstanceDynamic::Create(M,this);
    }
    auto follower=[Guest](USkeletalMesh* Mesh)
    {
        auto* Part=NewObject<USkeletalMeshComponent>(Guest);
        Part->SetupAttachment(Guest->Outfit);
        Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Part->SetGenerateOverlapEvents(false);
        Part->SetCanEverAffectNavigation(false);
        Part->SetReceivesDecals(false);
        Part->SetVisibility(false);
        Part->SetCullDistance(3800.f);
        Part->SetSkeletalMeshAsset(Mesh);
        Part->RegisterComponent();
        Part->SetLeaderPoseComponent(Guest->Outfit);
        return Part;
    };
    Armor=follower(ArmorAsset); Face=follower(FaceAsset);
    if (auto* WaterMat=bFinalOnly?nullptr:Cast<UMaterialInterface>(Ripple.ResolveObject()))
    {
        Water=NewObject<UProceduralMeshComponent>(Guest);
        Water->SetupAttachment(Guest->Outfit);
        Water->SetCastShadow(false);
        Water->SetCanEverAffectNavigation(false);
        Water->SetGenerateOverlapEvents(false);
        Water->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Water->SetReceivesDecals(false);
        Water->SetVisibleInRayTracing(false);
        Water->SetAffectDistanceFieldLighting(false);
        Water->SetAffectDynamicIndirectLighting(false);
        Water->SetCullDistance(2400.f);
        Water->SetMaterial(0,WaterMat);
        Water->RegisterComponent();
    }
    if (auto* Trail=bFinalOnly?nullptr:Cast<UNiagaraSystem>(Ribbon.ResolveObject()))
    {
        Filament=NewObject<UNiagaraComponent>(Guest);
        Filament->SetAutoActivate(false);
        Filament->SetupAttachment(Guest->Outfit);
        Filament->SetAsset(Trail);
        Filament->SetCastShadow(false);
        Filament->SetVisibleInRayTracing(false);
        Filament->SetCullDistance(1200.f);
        Filament->SetRelativeScale3D(FVector(.12));
        Filament->RegisterComponent();
    }
    for (int32 Id=0;Id<9;++Id)
        Ordinary.Add(Id<4?Guest->Outfit->GetMaterial(Id):Guest->Hood->GetMaterial(Id-4));
    bAssets=true;
}

void UAfternoonTide::Present(AAfternoonVisitor& Guest,int32 Frame)
{
    using namespace AftRevelation;
    if (!Packets || Frame==End) return;
    const uint8* Src=Packets->Data.GetData()+Packets->Offset[Frame];
    const int32 Count=Read<int32>(Src);
    const auto* GI=Guest.GetGameInstance();
    const auto* PC=GI?GI->GetFirstLocalPlayerController(Guest.GetWorld()):nullptr;
    const AActor* View=PC?PC->GetViewTarget():nullptr;
    const double D2=View?FVector::DistSquared(View->GetActorLocation(),Guest.GetActorLocation()):0.;
    if (Filament)
    {
        if (Frame>=21 && Frame<=106 && D2<1440000.)
        {
            Filament->SetRelativeLocation(FVector(Read<float>(Src+4),Read<float>(Src+8),Read<float>(Src+12)));
            if (!Filament->IsActive()) Filament->Activate(true);
        }
        else if (Filament->IsActive()) Filament->DeactivateImmediate();
    }
    if (!Water) return;
    if (!Count || D2>5760000.)
    {
        if (Packets->BoundCount)
        {
            Water->ClearAllMeshSections();
            Packets->BoundCount=0;
        }
        return;
    }
    Src+=16;
    const int32 Limit=Packets->Capacity[Frame];
    auto& Points=Packets->Points;
    auto& Colors=Packets->Colors;
    Points.SetNumUninitialized(Limit,EAllowShrinking::No);
    Colors.SetNumUninitialized(Limit,EAllowShrinking::No);
    for (int32 I=0;I<Count;++I,Src+=10)
    {
        Points[I]=FVector(Read<int16>(Src),Read<int16>(Src+2),Read<int16>(Src+4))*.1;
        Colors[I]=FColor(Src[6],Src[7],Src[8],Src[9]);
    }
    // Degenerate and transparent: no previous crest survives a shorter packet.
    for (int32 I=Count;I<Limit;++I) {Points[I]=Points[0];Colors[I]=FColor::Transparent;}
    if (Packets->BoundCount==Limit)
    {
        Water->UpdateMeshSection(0,Points,{},{},Colors,{});
        return;
    }
    TArray<int32> Indices;
    Indices.SetNumUninitialized(Limit);
    for (int32 I=0;I<Limit;++I) Indices[I]=I;
    Water->CreateMeshSection(0,Points,Indices,{},{},Colors,{},false);
    Packets->BoundCount=Limit;
}

bool UAfternoonTide::Advance(AAfternoonVisitor& Guest)
{
    using namespace AftRevelation;
    if (Prev==End) return true;
    if (!bAssets) return false;
    const auto* GS=Guest.GetWorld()->GetGameState();
    if (!GS && Guest.GetNetMode()==NM_Client) return false;
    const double Seconds=GS?GS->GetServerWorldTimeSeconds():Guest.GetWorld()->GetTimeSeconds();
    if (!bStarted && Seconds<Epoch) return false;
    if (!bStarted && !bStreamReady && Guest.GetNetMode()==NM_Standalone) return false;
    auto* Anim=Cast<UAfternoonIdle>(Guest.Outfit->GetAnimInstance());
    if (!Anim) return false;
    if (!bStarted)
    {
        bStarted=true;
        // Local standalone always plays the whole take after the async load.
        LocalStart=Guest.GetNetMode()==NM_Standalone?Seconds:Epoch;
        Anim->SetAnimationAsset(Clip,false,1.f);
        Anim->SetPlaying(false);
        Guest.WaveTime=10.f;
    }
    const int32 F=bFinalOnly?End:AfternoonTideTiming::Sample(Seconds,LocalStart,Prev);
    if (F==Prev) return true;
    Anim->SetPosition(F/60.f,false);
    if (!bBound && F>=1 && F<End)
    {
        bBound=true;
        for(int32 Id=0;Id<4;++Id) Guest.Outfit->SetMaterial(Id,Surface[Id]);
        for(int32 Id=0;Id<5;++Id) Guest.Hood->SetMaterial(Id,Surface[4+Id]);
        for(int32 Id=0;Id<6;++Id) Armor->SetMaterial(Id,Surface[10+Id]);
        Face->SetMaterial(0,Surface[16]);
    }
    if (F<End)
    {
        for (int32 Id:IDs) Surface[Id]->SetScalarParameterValue(TEXT("TideFrame"),float(F));
    }
    Armor->SetVisibility(F>=47);
    Face->SetVisibility(F>=94);
    Guest.Hood->SetVisibility(F<134);
    Present(Guest,F);
    Prev=F;
    if (F==End)
    {
        // Followers inherit the current LOD. Hide just the garment sections on
        // every authored level, including when joining after the last frame.
        for (int32 L=0;L<Guest.Outfit->GetNumLODs();++L)
            for (int32 Id=0;Id<3;++Id) Guest.Outfit->ShowMaterialSection(Id,Id,false,L);
        for (int32 Id=0;Id<3;++Id) Guest.Outfit->SetMaterial(Id,Ordinary[Id]);
        for (int32 Id=0;Id<5;++Id) Guest.Hood->SetMaterial(Id,Ordinary[4+Id]);
        Surface[3]->SetScalarParameterValue(TEXT("TideFrame"),float(End));
        Guest.Outfit->SetMaterial(3,Surface[3]);
        Armor->EmptyOverrideMaterials();
        Face->EmptyOverrideMaterials();
        ReleaseEffects();
    }
    return true;
}

void UAfternoonTide::ResetForm(AAfternoonVisitor& Guest)
{
    if (bStarted)
    {
        bStarted=false;
        if (Prev==AftRevelation::End)
            for (int32 L=0;L<Guest.Outfit->GetNumLODs();++L)
                for (int32 Id=0;Id<3;++Id) Guest.Outfit->ShowMaterialSection(Id,Id,true,L);
        for (int32 Id=0;Id<9;++Id)
        {
            if (Id<4) Guest.Outfit->SetMaterial(Id,Ordinary[Id]);
            else Guest.Hood->SetMaterial(Id-4,Ordinary[Id]);
        }
        Guest.Hood->SetVisibility(true);
        if (auto* Anim=Cast<UAfternoonIdle>(Guest.Outfit->GetAnimInstance()))
        {
            Anim->SetAnimationAsset(Idle,true,1.f);
            Anim->SetPlaying(true);
        }
    }
    Stop();
}

void UAfternoonTide::ReleaseEffects()
{
    if (Handle) {Handle->CancelHandle();Handle.Reset();}
    if (IsValid(Filament)) Filament->DestroyComponent();
    if (IsValid(Water)) Water->DestroyComponent();
    Water=nullptr;
    Filament=nullptr;
    Surface.Reset();
    Packets.Reset();
}

void UAfternoonTide::Stop()
{
    ReleaseEffects();
    if (IsValid(Armor)) Armor->DestroyComponent();
    if (IsValid(Face)) Face->DestroyComponent();
    Armor=nullptr;Face=nullptr;
    Ordinary.Reset();
    bStarted=bBound=bAssets=false;
    Prev=-1; Clip=nullptr; Idle=nullptr;
}
