#include "DrownedNunWater.h"
#include "DrownedNunLord.h"
#include "DrownedNunTracks.inl"
#include "DrownedNunTuning.h"
#include "DynamicMeshBuilder.h"
#include "PrimitiveSceneProxy.h"
#include "Materials/MaterialInterface.h"
#include "Engine/Engine.h"
#include "RenderingThread.h"
#if WITH_EDITOR
#include "AssetRegistry/AssetRegistryModule.h"
#include "Misc/FileHelper.h"
#include "UObject/Package.h"
#endif

namespace
{
struct FDNKnot
{
    int16 X,Y,Z;
    int8 U,V;
    FVector3f Position() const {return FVector3f(X,Y,Z)*.05f;}
    FVector3f Normal() const
    {
        FVector3f N(U/127.f,V/127.f,1.f-(FMath::Abs(int32(U))+FMath::Abs(int32(V)))/127.f);
        const float Back=FMath::Clamp(-N.Z,0.f,1.f);
        N.X+=(N.X<0.f?Back:-Back);N.Y+=(N.Y<0.f?Back:-Back);
        return N.GetSafeNormal(1.e-8f,FVector3f::UpVector);
    }
};
struct FDNPoint {FDNKnot A,B;uint16 Kind,Motion;};
static_assert(sizeof(FDNPoint)==20);
using FDNSample=TSharedPtr<const TArray<uint8>,ESPMode::ThreadSafe>;
struct FDNQuad { uint16 A,B,C,D; };
struct FDNHeader { uint32 N,F; };
class FNFlowProxy final : public FPrimitiveSceneProxy
{
    const FMaterialRenderProxy* Mat;
    FMaterialRelevance Relevance;
public:
    FDNSample Bytes;
    float Alpha=0,Phase=0;
    FNFlowProxy(UDNWaterSurface* C,UMaterialInterface* M,FDNSample Frame,float Weight,float T)
        :FPrimitiveSceneProxy(C),Mat(M->GetRenderProxy()),Relevance(M->GetRelevance_Concurrent(GetScene().GetShaderPlatform())),Bytes(Frame),Alpha(Weight),Phase(T){}
    virtual SIZE_T GetTypeHash() const override {static uint8 Token;return reinterpret_cast<SIZE_T>(&Token);}
    virtual uint32 GetMemoryFootprint() const override {return sizeof(*this)+(Bytes?Bytes->GetAllocatedSize():0);}
    virtual FPrimitiveViewRelevance GetViewRelevance(const FSceneView* View) const override
    {
        FPrimitiveViewRelevance R;R.bDrawRelevance=IsShown(View);R.bDynamicRelevance=true;
        R.bRenderInMainPass=ShouldRenderInMainPass();Relevance.SetPrimitiveViewRelevance(R);return R;
    }
    virtual void GetDynamicMeshElements(const TArray<const FSceneView*>& Views,const FSceneViewFamily& Family,
        uint32 Mask,FMeshElementCollector& Collector) const override
    {
        if(!Bytes||Bytes->Num()<8)return;
        const auto& H=*reinterpret_cast<const FDNHeader*>(Bytes->GetData());
        const auto* V=reinterpret_cast<const FDNPoint*>(Bytes->GetData()+8);
        const auto* Faces=reinterpret_cast<const FDNQuad*>(V+H.N);
        if(!H.F)return;
        // Material receives a geometric basis, optical class, phase and crest speed.
        // Positions and normals are paired before compacting away inactive droplets.
        for(int32 I=0;I<Views.Num();++I)
        {
            if(!(Mask&(1u<<I)))continue;
            FDynamicMeshBuilder Mesh(Family.GetFeatureLevel());
            Mesh.ReserveVertices(int32(H.N));
            Mesh.ReserveTriangles(int32(H.F)*2);
            for(uint32 J=0;J<H.N;++J)
            {
                const FDNPoint& P=V[J];
                const FVector3f Pos=FMath::Lerp(P.A.Position(),P.B.Position(),Alpha);
                const FVector3f N=FMath::Lerp(P.A.Normal(),P.B.Normal(),Alpha).GetSafeNormal(1.e-8f,FVector3f::UpVector);
                const FVector3f Axis=FMath::Abs(N.Z)<.91f?FVector3f::UpVector:FVector3f::ForwardVector;
                const FVector3f T=FVector3f::CrossProduct(Axis,N).GetSafeNormal();
                Mesh.AddVertex(Pos,FVector2f(Phase,float(P.Kind)),T,FVector3f::CrossProduct(N,T),N,
                    FColor(uint8(P.Motion),uint8(P.Kind),255,255));
            }
            for(uint32 J=0;J<H.F;++J)
            {
                const auto& Q=Faces[J];Mesh.AddTriangle(Q.A,Q.B,Q.C);Mesh.AddTriangle(Q.A,Q.C,Q.D);
            }
            Mesh.GetMesh(GetLocalToWorld(),Mat,SDPG_World,true,false,I,Collector);
        }
    }
};
}
FPrimitiveSceneProxy* UDNWaterSurface::CreateSceneProxy()
{
    auto* Material=GetMaterial(0);
    return Material&&Packet.IsValid()?new FNFlowProxy(this,Material,Packet,Alpha,Phase):nullptr;
}
FBoxSphereBounds UDNWaterSurface::CalcBounds(const FTransform& Transform) const
{
    if (bUseCustomLocalBounds && CustomLocalBounds.IsValid)
    {
        return FBoxSphereBounds(CustomLocalBounds).TransformBy(Transform);
    }
    // The independent break wave is centred on its own fixed world transform (sized to 2x BurstRange=1100 cm!).
    if(!Cache)return FBoxSphereBounds(FBox(FVector(-(DNBalance::BurstRange+35.f),-(DNBalance::BurstRange+35.f),-220.f),
        FVector(DNBalance::BurstRange+35.f,DNBalance::BurstRange+35.f,260.f))).TransformBy(Transform);
    return FBoxSphereBounds(FBox(FVector(-230,-480,-180),FVector(1240,480,490))).TransformBy(Transform);
}
void UDNWaterSurface::SendRenderDynamicData_Concurrent()
{
    Super::SendRenderDynamicData_Concurrent();
    if(auto* Proxy=static_cast<FNFlowProxy*>(GetSceneProxy()))
    {
        ENQUEUE_RENDER_COMMAND(DNWaterFrame)([Proxy,Frame=Packet,Weight=Alpha,T=Phase](FRHICommandListImmediate&) mutable
        { Proxy->Bytes=MoveTemp(Frame);Proxy->Alpha=Weight;Proxy->Phase=T; });
    }
}
void UDNWaterSurface::ClearSurface()
{
    if(Offset!=INDEX_NONE){SetVisibility(false);Offset=INDEX_NONE;Packet.Reset();}
}
void UDNWaterSurface::Show(int32 Clip,float Age,const TArray<uint16>& Limits,const TArray<int16>& Bed)
{
    if(!Cache||Cache->Data.Num()<44||Clip<0||Clip>=10||!GetMaterial(0)){ClearSurface();return;}
    const TArray<uint8>& Buffer=Cache->Data;
    if(FMemory::Memcmp(Buffer.GetData(),"DNW2",4)!=0){ClearSurface();return;}
    const uint32* Counts=reinterpret_cast<const uint32*>(Buffer.GetData()+4);
    const int32 Count=Counts[Clip];if(Count<1||Count>512){ClearSurface();return;}
    const float SampleRate=(CustomSampleRateHz>0.f)?CustomSampleRateHz:(Clip==9?30.f:20.f);
    const float Sample=FMath::Clamp(Age*SampleRate,0.f,float(Count-1));
    const int32 Key=FMath::FloorToInt(Sample);
    Alpha=Sample-Key;Phase=Age;
    int32 Index=10+Key;
    for(int32 I=0;I<Clip;++I)Index+=Counts[I];
    if(!Buffer.IsValidIndex(4+Index*4+3))return;
    const int32 Start=Counts[Index];
    if(Start==Offset){MarkRenderDynamicDataDirty();return;}
    if(Start<0||!Buffer.IsValidIndex(Start+7))return;
    const auto& H=*reinterpret_cast<const FDNHeader*>(Buffer.GetData()+Start);
    if(H.N>65535||H.F>160000)return;
    const int32 Size=8+sizeof(FDNPoint)*H.N+sizeof(FDNQuad)*H.F;
    if(Size>Buffer.Num()-Start)return;
    auto Next=MakeShared<TArray<uint8>,ESPMode::ThreadSafe>();
    Next->Append(Buffer.GetData()+Start,Size);
    if(!Limits.IsEmpty()||Clip==8)
    {
        auto* V=reinterpret_cast<FDNPoint*>(Next->GetData()+8);
        auto Bend=[&](FDNKnot& P)
        {
            if(P.X<0)return;
            if(Clip==8&&P.X>DNBalance::Inlet*20.f)
            {
                P.X=int16(FMath::Clamp(FMath::RoundToInt(20.*DNBalance::SpringX(P.X*.05)),0,32765));
                // Apply the inverse transpose to the packed surface normal.
                FVector3f N=P.Normal();N.X/=DNBalance::RiseStretch;
                N/=FMath::Abs(N.X)+FMath::Abs(N.Y)+FMath::Abs(N.Z);
                const float X=N.Z>=0.f?N.X:(1.f-FMath::Abs(N.Y))*(N.X<0?-1.f:1.f);
                const float Y=N.Z>=0.f?N.Y:(1.f-FMath::Abs(N.X))*(N.Y<0?-1.f:1.f);
                P.U=int8(FMath::RoundToInt(127.f*X));P.V=int8(FMath::RoundToInt(127.f*Y));
            }
            if(Limits.IsEmpty())return;
            const int32 Bin=Limits.Num()==1?0:FMath::Clamp(FMath::RoundToInt(FMath::RadiansToDegrees(FMath::Atan2(float(P.Y),float(P.X)))*.2f)+18,0,Limits.Num()-1);
            const float Radius=FVector2f(P.X,P.Y).Size(),Limit=Limits[Bin]*20.f;
            if(Radius>Limit&&Radius>1){P.X=int16(P.X*Limit/Radius);P.Y=int16(P.Y*Limit/Radius);}
            if(Bed.Num()==9&&P.X>1000)
            {
                const float X=P.X*.05f;
                int32 J=0;
                while(J<8&&X>DNBalance::SpringX(DNTracks::Wells[J].X))++J;
                const float Prev=J?float(DNBalance::SpringX(DNTracks::Wells[J-1].X)):50.f;
                const float U=FMath::Clamp((X-Prev)/(float(DNBalance::SpringX(DNTracks::Wells[J].X))-Prev),0.f,1.f);
                P.Z+=int16(FMath::Lerp(J?float(Bed[J-1]):0.f,float(Bed[J]),U)*20.f);
            }
        };
        for(uint32 I=0;I<H.N;++I){Bend(V[I].A);Bend(V[I].B);}
    }
    const bool bFirst=Offset==INDEX_NONE;
    Packet=Next;Offset=Start;
    if(bFirst){SetVisibility(true);MarkRenderStateDirty();}else MarkRenderDynamicDataDirty();
}
// Reuse the clear-water proxy and shader for a single moving pressure front.
// Paired end points are identical here: the surface is evaluated at render age.
void UDNWaterSurface::ShowBurst(float Age,const TArray<uint16>& Limits,const TArray<int16>& Beds)
{
    using namespace DNBalance;
    if(!GetMaterial(0)||Limits.Num()!=BurstSectors||Beds.Num()!=BurstSectors*2)return;
    constexpr int32 Steps=4,Columns=BurstSectors*Steps,Rows=11;
    constexpr uint32 Points=Columns*Rows,Quads=Columns*(Rows-1);
    const float U=WaveProgress(Age);
    const float Fade=1.f-FMath::SmoothStep(BurstLead+BurstTravel,BurstLead+BurstTravel+BurstFade,Age);
    const float Reach=FMath::Max(14.f,BurstRange*U);
    const float Lift=FMath::SmoothStep(0.f,BurstLead,Age);
    auto Data=MakeShared<TArray<uint8>,ESPMode::ThreadSafe>();
    Data->SetNumUninitialized(sizeof(FDNHeader)+Points*sizeof(FDNPoint)+Quads*sizeof(FDNQuad));
    *reinterpret_cast<FDNHeader*>(Data->GetData())=FDNHeader{Points,Quads};
    auto* V=reinterpret_cast<FDNPoint*>(Data->GetData()+sizeof(FDNHeader));
    auto* Faces=reinterpret_cast<FDNQuad*>(V+Points);
    for(int32 I=0;I<Columns;++I)
    {
        const int32 J=I/Steps,K=(J+1)%BurstSectors;
        const float W=float(I%Steps)/Steps;
        const float Cap=FMath::Lerp(float(Limits[J]),float(Limits[K]),W);
        const float A=2.f*PI*I/Columns;
        float S,C;FMath::SinCos(&S,&C,A);
        const float Mid=FMath::Lerp(float(Beds[2*J]),float(Beds[2*K]),W);
        const float Edge=FMath::Lerp(float(Beds[2*J+1]),float(Beds[2*K+1]),W);
        const float Swirl=FMath::Sin(11.f*A-10.f*Age)+.44f*FMath::Cos(23.f*A+17.f*Age);
        const float Spray=FMath::Square(FMath::Max(0.f,FMath::Sin(31.f*A+13.f*Age+.7f*Swirl)));
        const float Front=Reach+7.5f*Swirl;
        const float Height=(74.f-28.f*U+11.f*Swirl+36.f*Spray)*Fade*Lift;
        const float Depth=FMath::Min(Reach*.9f,62.f+118.f*U);
        for(int32 L=0;L<Rows;++L)
        {
            const int32 Id=I*Rows+L;
            const float P=float(L)/(Rows-1);
            const float X=FMath::Min(Cap,FMath::Max(2.f,Front-(1.f-P)*Depth));
            const float Ground=X*2.f/BurstRange;
            const float Bed=Ground<1.f?Ground*Mid:FMath::Lerp(Mid,Edge,Ground-1.f);
            const float Crest=FMath::Exp(-FMath::Square((P-.77f)*6.1f));
            const float Fall=FMath::SmoothStep(0.f,.3f,P)*(1.f-FMath::SmoothStep(.79f,1.f,P));
            const float Z=Bed-1.3f+Height*(.86f*Crest+.14f*Fall)+Fall*Fade*3.f*FMath::Sin(P*26.f+A*16.f-Age*19.f);
            const float Slope=Height*Crest*(P-.77f)*64.f/FMath::Max(1.f,Depth);
            const float Inv=1.f/(1.f+FMath::Abs(C*Slope)+FMath::Abs(S*Slope));
            const FDNKnot Knot{
                int16(FMath::Clamp(FMath::RoundToInt(X*C*20.f),-32760,32760)),
                int16(FMath::Clamp(FMath::RoundToInt(X*S*20.f),-32760,32760)),
                int16(FMath::Clamp(FMath::RoundToInt(Z*20.f),-32760,32760)),
                int8(FMath::RoundToInt(C*Slope*Inv*127.f)),
                int8(FMath::RoundToInt(S*Slope*Inv*127.f))};
            V[Id]=FDNPoint{Knot,Knot,uint16(Crest>.85f?2:0),uint16(230)};
            if(L+1<Rows)
            {
                const int32 Next=((I+1)%Columns)*Rows+L;
                Faces[I*(Rows-1)+L]=FDNQuad{uint16(Id),uint16(Id+1),uint16(Next+1),uint16(Next)};
            }
        }
    }
    const bool First=Offset==INDEX_NONE;
    Offset=0;Alpha=0.f;Phase=Age;Packet=Data;
    if(First){SetVisibility(true);MarkRenderStateDirty();}else MarkRenderDynamicDataDirty();
}

UDNWaterData* ADrownedNunLord::PrepareNunWater(const FString& FileName)
{
#if WITH_EDITOR
    TArray<uint8> Bytes;
    if(!FFileHelper::LoadFileToArray(Bytes,*FileName)||Bytes.Num()<44||FMemory::Memcmp(Bytes.GetData(),"DNW2",4)!=0)return nullptr;
    const TCHAR* Path=TEXT("/Game/Monsters/DrownedNun/Water/DA_DN_Flow");
    UPackage* Package=CreatePackage(Path);Package->FullyLoad();
    UDNWaterData* Obj=FindObject<UDNWaterData>(Package,TEXT("DA_DN_Flow"));
    if(!Obj)
    {
        Obj=NewObject<UDNWaterData>(Package,TEXT("DA_DN_Flow"),RF_Standalone|RF_Public|RF_Transactional);
        FAssetRegistryModule::AssetCreated(Obj);
    }
    Obj->Data=MoveTemp(Bytes);Obj->MarkPackageDirty();return Obj;
#else
    return nullptr;
#endif
}

#if WITH_EDITOR
#include "Components/SkeletalMeshComponent.h"
#include "Animation/AnimSequence.h"
#include "Engine/SkeletalMesh.h"
#include "Rendering/SkeletalMeshModel.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "MonsterCorpseRagdollComponent.h"
#include "TimerManager.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Rendering/SkeletalMeshLODRenderData.h"
#include "ClothingAsset.h"
#include "Engine/Texture2D.h"
#include "AssetCompilingManager.h"
#include "Materials/Material.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "PhysicsEngine/PhysicsAsset.h"
FString UDNWaterSurface::NunAuditLODs(USkeletalMesh* Mesh)
{
    if(!IsRunningCommandlet()||!Mesh)return {};
    FAssetCompilingManager::Get().FinishAllCompilation();
    auto* Render=Mesh->GetResourceForRendering();
    if(!Render)return {};
    const auto* Physics=Mesh->GetPhysicsAsset();
    FString Report=FString::Printf(TEXT("%d %d %d"),Physics?Physics->SkeletalBodySetups.Num():0,
        Physics?Physics->ConstraintSetup.Num():0,Mesh->GetMeshClothingAssets().Num());
    for(const auto& Lod:Render->LODRenderData)
    {
        int32 Tris=0,Maps=0,Active=0,Outside=0;
        for(const auto& S:Lod.RenderSections)
        {
            if(S.bDisabled)continue;
            Tris+=S.NumTriangles;++Active;
            if(S.ClothMappingDataLODs.IsEmpty()||S.ClothMappingDataLODs[0].IsEmpty())continue;
            ++Maps;
            for(const auto& B:S.ClothMappingDataLODs[0])
            {
                const auto& P=B.PositionBaryCoordsAndDist;
                if(B.SourceMeshVertIndices[3]!=65535&&(FMath::Max3(FMath::Abs(P.X),FMath::Abs(P.Y),FMath::Abs(P.Z))>1.26f||FMath::Abs(P.W)>2.f))++Outside;
            }
        }
        Report+=FString::Printf(TEXT("|%d %d %d %d %d"),Tris,int32(Lod.GetNumVertices()),Active,Maps,Outside);
    }
    return Report;
}
int32 UDNWaterSurface::AuthorFrame(int32 Clip,float Seconds,bool bSimulate)
{
    // Only the transient D3D commandlet stage calls this. No game or PIE state.
    if(!IsRunningCommandlet()||!GetOwner()||GetWorld()->IsGameWorld())return -1;
    auto* M=GetOwner()->FindComponentByClass<USkeletalMeshComponent>();
    if(!M||!M->GetSkeletalMeshAsset())return -1;
    if(!Cache)
    {
        Cache=LoadObject<UDNWaterData>(nullptr,TEXT("/Game/Monsters/DrownedNun/Water/DA_DN_Flow.DA_DN_Flow"));
        SetMaterial(0,LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Monsters/DrownedNun/Materials/M_DN_Flow.M_DN_Flow")));
        FAssetCompilingManager::Get().FinishAllCompilation();
        auto* Asset=M->GetSkeletalMeshAsset();
        auto* LOD=&Asset->GetResourceForRendering()->LODRenderData[0];
        for(const auto& Section:LOD->RenderSections)
        {
            if(Section.ClothMappingDataLODs.IsEmpty()||Section.ClothMappingDataLODs[0].IsEmpty())continue;
            int32 Outliers=0;float Worst=0.f,Height=0.f;
            for(const auto& Bind:Section.ClothMappingDataLODs[0])
            {
                const auto& P=Bind.PositionBaryCoordsAndDist;
                if(Bind.SourceMeshVertIndices[3]==65535)continue;
                const float WorstHere=FMath::Max3(FMath::Abs(P.X),FMath::Abs(P.Y),FMath::Abs(P.Z));
                if(WorstHere>1.26f||FMath::Abs(P.W)>2.f)++Outliers;
                Worst=FMath::Max(Worst,WorstHere);
                Height=FMath::Max(Height,FMath::Abs(P.W));
            }
            UE_LOG(LogTemp,Display,TEXT("DN_FIT section=%d outliers=%d bary=%.3f height_cm=%.3f"),Section.MaterialIndex,Outliers,Worst,Height);
        }
        for(const auto& Sec:Asset->GetImportedModel()->LODModels[0].Sections)
        {
            const auto& Mat=Asset->GetMaterials()[Sec.MaterialIndex];
            UE_LOG(LogTemp,Display,TEXT("DN_SECTION %s material=%s triangles=%d disabled=%d cloth=%d mapped=%d"),
                *Mat.ImportedMaterialSlotName.ToString(),*GetNameSafe(Mat.MaterialInterface.Get()),Sec.NumTriangles,Sec.bDisabled,
                Sec.CorrespondClothAssetIndex,Sec.ClothMappingDataLODs.IsEmpty()?0:Sec.ClothMappingDataLODs[0].Num());
        }
    }
    M->SetUpdateAnimationInEditor(true);
    M->bEnableUpdateRateOptimizations=false;
    M->SetPlayRate(0.f);
    M->SetPosition(Seconds,false);
    M->TickAnimation(1.f/60.f,false);
    M->RefreshBoneTransforms();
    M->UpdateComponentToWorld();
    M->MarkRenderDynamicDataDirty();
    SetWorldTransform(FTransform(FRotator::ZeroRotator,GetOwner()->GetActorLocation()-FVector(0,0,98.15)));
    Show(Clip,Seconds,{},{});
    if(bSimulate)
    {
        M->SetUpdateClothInEditor(true);
        M->bDisableClothSimulation=false;
        M->bCollideWithEnvironment=Clip==int32(EDNAction::Death);
        if(M->IsClothingSimulationSuspended())M->ResumeClothingSimulation();
        M->ForceClothNextUpdateTeleportAndReset();
        // The requested death diagnostic uses the real budget-fallback snapshot
        // and the normal retirement callback, stepping time only on this editor actor.
        auto* Nun=Cast<ADrownedNunLord>(GetOwner());
        const bool Final=Nun&&Clip==int32(EDNAction::Death)&&Seconds>1.75f;
        if(Final)
        {
            Nun->Health=0.f;
            Nun->Corpse->FreezeAnimatedPose(M);
            if(!Nun->Corpse->IsFrozen())return -2;
            Nun->GetWorldTimerManager().ClearTimer(Nun->DrapeTimer);
        }
        for(int32 I=0;I<(Final?39:14);++I)
        {
            M->TickComponent(1.f/60.f,LEVELTICK_All,&M->PrimaryComponentTick);
            M->WaitForExistingParallelClothSimulation_GameThread();
            M->UpdateClothStateAndSimulate(1.f/60.f,M->PrimaryComponentTick);
            M->WaitForExistingParallelClothSimulation_GameThread();
            M->CompleteParallelClothSimulation();
            M->UpdateBounds();
            M->MarkRenderDynamicDataDirty();
        }
        M->MarkRenderDynamicDataDirty();
        if(Final)
        {
            Nun->FinishDeathDrape();
            UE_LOG(LogTemp,Display,TEXT("DN14 settled frozen=%d paused=%d weight=%.3f solvers=%d tick=%d"),
                Nun->Corpse->IsFrozen(),M->IsClothingSimulationSuspended(),M->ClothBlendWeight,
                M->GetCurrentClothingData_AnyThread().Num(),M->IsComponentTickEnabled());
        }
        return M->GetCurrentClothingData_AnyThread().Num();
    }
    return 0;
}
void UDNWaterSurface::AuthorBurstFrame(float Age)
{
    if(!IsRunningCommandlet()||!GetWorld()||GetWorld()->IsGameWorld())return;
    if(!GetMaterial(0))
    {
        SetMaterial(0,LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Monsters/DrownedNun/Materials/M_DN_Flow.M_DN_Flow")));
    }
    if(Age<0.f||Age>=DNBalance::BurstLead+DNBalance::BurstTravel+DNBalance::BurstFade)
    {
        ClearSurface();
        return;
    }
    TArray<uint16> Limits;
    Limits.Init(uint16(FMath::RoundToInt(DNBalance::BurstRange)),DNBalance::BurstSectors);
    TArray<int16> Beds;
    Beds.Init(0,DNBalance::BurstSectors*2);
    ShowBurst(Age,Limits,Beds);
}
void UDNWaterSurface::AuthorPoseSkeletal(USkeletalMeshComponent* Mesh,UAnimSequence* Clip,float Seconds)
{
    if(!IsRunningCommandlet()||!Mesh)return;
    if(Clip)
    {
        Mesh->SetUpdateAnimationInEditor(true);
        Mesh->bEnableUpdateRateOptimizations=false;
        Mesh->SetAnimationMode(EAnimationMode::AnimationSingleNode);
        if(Mesh->AnimationData.AnimToPlay!=Clip)
        {
            Mesh->OverrideAnimationData(Clip,true,true,Seconds,0.f);
        }
        Mesh->SetPlayRate(0.f);
        Mesh->SetPosition(Seconds,false);
        Mesh->TickAnimation(1.f/60.f,false);
    }
    Mesh->RefreshBoneTransforms();
    Mesh->UpdateComponentToWorld();
    Mesh->MarkRenderDynamicDataDirty();
}
#endif
