// Only the requested family is written. No world or gameplay session.
#if WITH_EDITOR
#include "../Weapons/RedLaserAssets.h"
#include "Engine/StaticMesh.h"
#include "StaticMeshAttributes.h"
#include "StaticMeshCompiler.h"
#include "StaticMeshOperations.h"
#include "MeshDescription.h"
#include "Misc/PackageName.h"
#include "UObject/Package.h"
#include "UObject/SavePackage.h"

int32 FinishFittedLaserAssets(bool bBlessed, bool bQBZLights, bool bFlashlight=false)
{
    const TCHAR* Label=bFlashlight?TEXT("FL01"):bQBZLights?TEXT("QBZ191_LIGHT"):bBlessed?TEXT("BL01"):TEXT("RL01");
    const FString Prefix=bFlashlight?TEXT("/Game/Weapons/TacticalDevices20260913/FL01_R3/"):bQBZLights?TEXT("/Game/Weapons/TacticalDevices20260913/DualFit20261008/QBZ191/SM_flashlight_"):RedLaserAssets::MeshPrefix(bBlessed);
    TSet<FString> Paths;
    if(bFlashlight)
    {
        for(const auto& Seat:RedLaserAssets::Seats)
        {
            Paths.Add(RedLaserAssets::DevicePackage(Seat,false,TEXT("flashlight")));
            if(*Seat.Secondary)Paths.Add(RedLaserAssets::DevicePackage(Seat,true,TEXT("flashlight")));
        }
        for(const TCHAR* Key:{TEXT("Std"),TEXT("A762EM_1"),TEXT("A762EM_2"),TEXT("ASH12Under")})
            Paths.Add(FString(TEXT("/Game/Weapons/TacticalDevices20260913/FL01_R3/Direct/SM_FL01_Direct_"))+Key);
    }
    else if(bQBZLights)
    {
        Paths.Add(Prefix+TEXT("1"));
        Paths.Add(Prefix+TEXT("2"));
    }
    else for(const auto& Seat:RedLaserAssets::Seats)
    {
        Paths.Add(RedLaserAssets::Package(Seat,false,bBlessed));
        if(*Seat.Secondary)Paths.Add(RedLaserAssets::Package(Seat,true,bBlessed));
    }
    int32 Written=0;
    for(const FString& Path:Paths)
    {
        if(!Path.StartsWith(Prefix))return 11;
        UStaticMesh* Asset=LoadObject<UStaticMesh>(nullptr,*Path);
        if(!Asset)return 12;
        FStaticMeshCompilingManager::Get().FinishCompilation({Asset});
        if((bQBZLights?Asset->GetNumSourceModels()<1:Asset->GetNumSourceModels()!=3)||!Asset->FindSocket(TEXT("Emitter"))||!Asset->FindSocket(TEXT("AimGuide")))return 13;
        Asset->Modify();
        int32 Repairs=0,NormalRepairs=0;
        for(int32 Level=0;Level<Asset->GetNumSourceModels();++Level)
        {
            const auto* Source=Asset->GetMeshDescription(Level);
            if(!Source&&bQBZLights&&Level>0)continue; // engine-reduced LOD
            if(!Source)return 14;
            FMeshDescription Desc=*Source;
            FStaticMeshOperations::ComputeTriangleTangentsAndNormals(Desc);
            // Tiny chamfers on the BL-01 can import a zero corner normal. Keep all
            // other split normals. Repair from the same face before evaluating Mikk.
            if(bBlessed||bQBZLights||bFlashlight)
            {
                FStaticMeshAttributes Input(Desc);
                auto Corner=Input.GetVertexInstanceNormals();
                const auto Face=Input.GetTriangleNormals();
                for(const FVertexInstanceID V:Desc.VertexInstances().GetElementIDs())
                {
                    if(!Corner[V].ContainsNaN()&&Corner[V].SizeSquared()>1.e-8f)continue;
                    FVector3f Normal=FVector3f::ZeroVector;
                    for(const FTriangleID Tri:Desc.GetVertexInstanceConnectedTriangles(V))
                    {
                        if(!Face[Tri].ContainsNaN()&&!Face[Tri].IsNearlyZero())
                        {
                            Normal=Face[Tri];
                            break;
                        }
                        for(const FVertexInstanceID Sibling:Desc.GetTriangleVertexInstances(Tri))
                            if(!Corner[Sibling].ContainsNaN())Normal+=Corner[Sibling];
                    }
                    if(Normal.IsNearlyZero())
                        for(const FTriangleID Tri:Desc.GetVertexConnectedTriangles(Desc.GetVertexInstanceVertex(V)))
                            if(!Face[Tri].ContainsNaN()&&!Face[Tri].IsNearlyZero()){Normal=Face[Tri];break;}
                    if(Normal.IsNearlyZero())
                    {
                        UE_LOG(LogTemp,Error,TEXT("BL01: missing surface at %s LOD%d corner %d"),*Path,Level,V.GetValue());
                        return 15;
                    }
                    Corner[V]=Normal.GetSafeNormal();
                    ++NormalRepairs;
                }
            }
            FStaticMeshOperations::ComputeTangentsAndNormals(Desc,EComputeNTBsFlags::Tangents|EComputeNTBsFlags::UseMikkTSpace|EComputeNTBsFlags::IgnoreDegenerateTriangles);
            FStaticMeshAttributes Attr(Desc);
            auto N=Attr.GetVertexInstanceNormals();
            auto T=Attr.GetVertexInstanceTangents();
            auto Sign=Attr.GetVertexInstanceBinormalSigns();
            for(const FVertexInstanceID V:Desc.VertexInstances().GetElementIDs())
            {
                const FVector3f Z=N[V].GetSafeNormal();
                if(Z.ContainsNaN()||Z.IsNearlyZero())return 15;
                FVector3f X=T[V];
                X=(X-Z*FVector3f::DotProduct(X,Z)).GetSafeNormal();
                if(X.ContainsNaN()||X.IsNearlyZero())
                {
                    const FVector3f Axis=FMath::Abs(Z.Z)<.9f?FVector3f::UpVector:FVector3f::RightVector;
                    X=FVector3f::CrossProduct(Axis,Z).GetSafeNormal();
                    ++Repairs;
                }
                T[V]=X;Sign[V]=Sign[V]<0.f?-1.f:1.f;
            }
            *Asset->CreateMeshDescription(Level)=MoveTemp(Desc);
            Asset->CommitMeshDescription(Level);
            auto& Build=Asset->GetSourceModel(Level).BuildSettings;
            Build.bRecomputeNormals=false;Build.bRecomputeTangents=false;
            Build.bUseFullPrecisionUVs=true;Build.bUseHighPrecisionTangentBasis=true;
        }
        Asset->PostEditChange();
        FStaticMeshCompilingManager::Get().FinishCompilation({Asset});
        Asset->MarkPackageDirty();
        const FString Filename=FPackageName::LongPackageNameToFilename(Path,FPackageName::GetAssetPackageExtension());
        FSavePackageArgs Args;
        Args.TopLevelFlags=RF_Public|RF_Standalone;
        Args.SaveFlags=SAVE_NoError;
        if(!UPackage::SavePackage(Asset->GetOutermost(),Asset,*Filename,Args))return 16;
        UE_LOG(LogTemp,Display,TEXT("%s_BASIS %s corners=%d normals=%d"),Label,*Path,Repairs,NormalRepairs);
        ++Written;
    }
    UE_LOG(LogTemp,Display,TEXT("%s_COMPLETE %d"),Label,Written);
    return Written?0:17;
}
#endif
