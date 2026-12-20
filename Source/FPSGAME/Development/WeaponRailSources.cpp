// Offline source extraction for fitting tactical modules. Never starts gameplay or renders.
#if WITH_EDITOR
#include "../Weapons/TacticalDeviceComponent.h"
#include "../Weapons/TacticalDeviceVariants.h"
#include "../FPSGAMECharacter.h"
#include "../Weapons/WeaponPresentationMaterials.h"
#include "../Weapons/AKMBodyExterior.h"
#include "../Weapons/M4FrostArcane.h"
#include "../Weapons/HK416SilentHunter.h"
#include "../Weapons/M16DawnVerdict.h"
#include "../Weapons/A762EMRail.h"
#include "../Weapons/QBZ191Obsidian.h"
#include "../Weapons/ASH12Eclipse.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "StaticMeshResources.h"
#include "Misc/FileHelper.h"
#include "HAL/FileManager.h"
#include "Serialization/MemoryWriter.h"
#include "RedLaserFinish.inl"

namespace RailSources
{
bool Save(const FString& Path,const TArray<FVector3f>& Points,const TArray<uint32>& Indices,const FTransform& Mount)
{
    TArray<uint8> Bytes;
    FMemoryWriter W(Bytes);
    int32 N=Points.Num(),I=Indices.Num();
    W<<N<<I;
    for(const FVector3f& Point:Points)
    {
        const FVector V=Mount.InverseTransformPosition(FVector(Point));
        FVector3f P(float(V.X*10.),float(-V.Y*10.),float(V.Z*10.));
        W.Serialize(&P,sizeof(P));
    }
    W.Serialize(const_cast<uint32*>(Indices.GetData()),I*sizeof(uint32));
    W.Close();
    return N&&I&&FFileHelper::SaveArrayToFile(Bytes,*Path);
}
bool Part(const FString& Path,UStaticMeshComponent* Component,const FTransform& Mount)
{
    if(!Component||!Component->GetStaticMesh()||!Component->IsVisible())return false;
    const auto* Render=Component->GetStaticMesh()->GetRenderData();
    if(!Render||!Render->LODResources.Num())return false;
    auto& LOD=Render->LODResources[0];
    const auto& VB=LOD.VertexBuffers.PositionVertexBuffer;
    TArray<FVector3f> P;
    P.Reserve(VB.GetNumVertices());
    for(uint32 J=0;J<VB.GetNumVertices();J++)
        P.Add(FVector3f(Component->GetComponentTransform().TransformPosition(FVector(VB.VertexPosition(J)))));
    TArray<uint32> F;
    LOD.IndexBuffer.GetCopy(F);
    return Save(Path,P,F,Mount);
}
}

// Input rows: definition | body | output token | comma separated underbarrel option IDs.
// Mesh positions are skinned into the equipped frame before conversion to each slot's local space.
int32 UTacticalDeviceComponent::ExportRailSources(const FString& Directory)
{
    TArray<FString> Rows;
    if(!FFileHelper::LoadFileToStringArray(Rows,*(Directory/TEXT("sources.txt"))))return 1;
    UWorld* World=UWorld::CreateWorld(EWorldType::EditorPreview,false);
    if(!World)return 2;
    int32 Written=0;
    for(const FString& Row:Rows)
    {
        TArray<FString> Fields;Row.ParseIntoArray(Fields,TEXT("|"),false);
        if(Fields.Num()!=4)continue;
        UE_LOG(LogTemp,Display,TEXT("RAIL_BEGIN %s %s"),*Directory,*Fields[2]);
        const FString& D=Fields[0];const FString& Option=Fields[1];
        FActorSpawnParameters Spawn;
        Spawn.ObjectFlags=RF_Transient;Spawn.bTemporaryEditorActor=true;
        Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        auto* R=World->SpawnActor<AFPSGAMECharacter>(FVector::ZeroVector,FRotator::ZeroRotator,Spawn);
        if(!R)return 3;
        R->SetActorTickEnabled(false);R->SetActorEnableCollision(false);
        R->ActiveInventoryWeaponDefinition=D;
        R->bUseM4Infima=D==TEXT("ue_m4a1")||D==TEXT("ue_hk416");
        R->bUseQBZ191=D==TEXT("ue_qbz191");R->bUseASH12=D==TEXT("ue_ash12");R->bUseM16=D==TEXT("ue_m16a2");
        R->bUseM1911=D==TEXT("ue_m1911")||D==TEXT("ue_g18")||D==TEXT("ue_pit_viper2011");
        R->bUseDanWesson715=D==TEXT("ue_dan_wesson715")||D==TEXT("ue_rsh12");
        R->InitializeWeaponVisuals(true);
        auto* Mesh=R->AKMViewmodel.Get();
        if(!Mesh||!Mesh->GetSkeletalMeshAsset())return 4;
        Mesh->SetRelativeTransform(FTransform::Identity);Mesh->SetVisibility(true,false);
        TMap<FString,FString> Parts;Parts.Add(TEXT("body"),Option);
        if(D==TEXT("ue_akm"))AKMBodyExterior::Apply(Mesh,Option);
        if(D==TEXT("ue_a762"))A762EMRail::Apply(Mesh,Option);
        if(D==TEXT("ue_m4a1"))M4FrostArcane::Apply(Mesh,Option);
        if(D==HK416SilentHunter::Weapon)HK416SilentHunter::Apply(Mesh,Option);
        if(R->bUseM16)M16DawnVerdict::Apply(Mesh,Option);
        if(R->bUseQBZ191)QBZ191Obsidian::Apply(Mesh,Parts);
        if(R->bUseASH12)ASH12Eclipse::Apply(Mesh,Parts);
        if(!R->SampleRSH12Presentation(R->IdleAnimation))
        {Mesh->PlayAnimation(R->IdleAnimation,false);Mesh->SetPosition(0.f,false);}
        Mesh->TickAnimation(0.f,false);Mesh->RefreshBoneTransforms();Mesh->UpdateComponentToWorld();
        const bool Chassis=D==TEXT("ue_m24");
        R->SetGunsmithHandstop(Chassis?Option:FString());
        R->bInventoryWeaponReady=true;
        R->SetGunsmithTactical(TEXT("laser"),TEXT("laser"));
        Mesh->UpdateChildTransforms();
        auto* Asset=Mesh->GetSkeletalMeshAsset();
        auto* Render=Asset->GetResourceForRendering();
        auto* Weights=Mesh->GetSkinWeightBuffer(0);
        if(!Render||!Render->LODRenderData.Num()||!Weights){UE_LOG(LogTemp,Error,TEXT("RAIL_MISSING_RENDER"));R->Destroy();continue;}
        const auto& LOD=Render->LODRenderData[0];
        TArray<FMatrix44f> Matrices;Mesh->GetCurrentRefToLocalMatrices(Matrices,0);
        TArray<FVector3f> Points;Points.Reserve(LOD.GetNumVertices());
        for(uint32 V=0;V<LOD.GetNumVertices();V++)
            Points.Add(FVector3f(Mesh->GetComponentTransform().TransformPosition(FVector(USkinnedMeshComponent::GetSkinnedVertexPosition(Mesh,V,LOD,*Weights,Matrices)))));
        TArray<uint32> Indices;
        auto* IB=LOD.MultiSizeIndexContainer.GetIndexBuffer();
        for(const auto& S:LOD.RenderSections)
        {
            if(!Asset->GetMaterials().IsValidIndex(S.MaterialIndex)||S.bDisabled||WeaponPresentationMaterials::IsArmSection(Asset->GetMaterials()[S.MaterialIndex]))continue;
            if(Mesh->IsMaterialSectionShown(S.MaterialIndex,0))
                for(uint32 J=0;J<S.NumTriangles*3;++J)Indices.Add(IB->Get(S.BaseIndex+J));
        }
        for(int32 Side=0;Side<2;++Side)
        {
            auto* Device=Side?R->SecondaryTacticalDevice.Get():R->TacticalDevice.Get();
            if(!Device||!Device->GetBodyMesh()||!Device->GetBodyMesh()->GetStaticMesh())continue;
            const FTransform Mount=Device->GetBodyMesh()->GetComponentTransform();
            const FString Dir=Directory/(Fields[2]+FString::Printf(TEXT("_%d"),Side+1));
            IFileManager::Get().MakeDirectory(*Dir,true);
            if(!RailSources::Save(Dir/TEXT("receiver.bin"),Points,Indices,Mount))return 6;
            if(FParse::Param(FCommandLine::Get(),TEXT("RailHardware")))
            {
                if(R->bUseASH12)
                {
                    for(USceneComponent* Child:Mesh->GetAttachChildren())
                        if(auto* Rail=Cast<UStaticMeshComponent>(Child);Rail && Rail->ComponentHasTag(TEXT("ASH12FixedRail")))
                            RailSources::Part(Dir/TEXT("fixed_rail.bin"),Rail,Mount);
                }
                // Keep the installed red laser's coordinate frame for all three devices.
                for(const TCHAR* Type:{TEXT("laser"),TEXT("blessed_laser"),TEXT("flashlight")})
                {
                    R->SetGunsmithTactical(Type,Type);
                    Mesh->UpdateChildTransforms();
                    if(!RailSources::Part(Dir/(FString(Type)+TEXT(".bin")),Device->GetBodyMesh(),Mount))return 8;
                }
                R->SetGunsmithTactical(TEXT("laser"),TEXT("laser"));
                Mesh->UpdateChildTransforms();
            }
            if(Chassis)RailSources::Part(Dir/TEXT("chassis.bin"),R->PrismHandstop,Mount);
            if(D==TEXT("ue_akm"))
            {
                TInlineComponentArray<UStaticMeshComponent*> Extras(R);
                for(UStaticMeshComponent* Part:Extras)
                    if(Part->GetStaticMesh()&&Part->GetStaticMesh()->GetPathName()==AKMBlackFalcon::MeshPath)
                        RailSources::Part(Dir/TEXT("chassis.bin"),Part,Mount);
            }
            FString Log=Asset->GetPathName()+TEXT("\n")+Device->GetBodyMesh()->GetStaticMesh()->GetPathName()+TEXT("\n");
            const FVector Line=Mesh->GetSocketLocation(TEXT("WPN_FrontSight"))-Mesh->GetSocketLocation(TEXT("WPN_RearSight"));
            const FVector Axis=Mount.InverseTransformVectorNoScale(Line).GetSafeNormal();
            Log+=FString::Printf(TEXT("%.8f %.8f %.8f\n"),Axis.X,-Axis.Y,Axis.Z);
            TArray<FString> Grips;Fields[3].ParseIntoArray(Grips,TEXT(","),true);
            for(const FString& Grip:Grips)
            {
                R->SetGunsmithHandstop(Grip);
                Mesh->UpdateChildTransforms();
                int32 Id=0;
                for(auto* Part:{R->PrismHandstop.Get(),R->AngledForegrip.Get(),R->CantedForegrip.Get(),R->VerticalForegrip.Get()})
                {
                    if(RailSources::Part(Dir/(Grip+FString::FromInt(Id)+TEXT(".bin")),Part,Mount))
                        Log+=Grip+TEXT(" ")+Part->GetStaticMesh()->GetPathName()+TEXT("\n");
                    ++Id;
                }
            }
            FFileHelper::SaveStringToFile(Log,*(Dir/TEXT("sources.txt")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
            ++Written;
            UE_LOG(LogTemp,Display,TEXT("RAIL_SOURCE %s"),*Dir);
        }
        R->Destroy();
        UE_LOG(LogTemp,Display,TEXT("RAIL_FINISHED %d"),Written);
    }
    World->DestroyWorld(false);
    return Written?0:7;
}
#endif
