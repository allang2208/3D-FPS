#include "FPSModularOutfitComponent.h"
#include "../Monsters/WitchRebuiltClothingAsset.h"
#include "Engine/SkeletalMesh.h"
#if WITH_EDITOR
#include "ClothingAssetFactory.h"
#include "ClothingAsset.h"
#include "ChaosCloth/ChaosClothConfig.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "Rendering/SkeletalMeshModel.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "Materials/MaterialExpressionGetMaterialAttributes.h"
#include "Materials/MaterialExpressionSetMaterialAttributes.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Misc/FileHelper.h"
#endif

int32 UFPSModularOutfitComponent::AddRobeHemOffsetPin(UObject* Expression)
{
#if WITH_EDITOR
    if(!Expression||!(Expression->GetPathName().StartsWith(TEXT("/Game/Characters/ModularOutfit20260924/BlueMageRobe20261018/HemContinuity20261019/Materials/"))||
        Expression->GetPathName().StartsWith(TEXT("/Game/Characters/ModularOutfit20260924/KaitlinPlayer20261023/Materials/Hem/"))))return INDEX_NONE;
    if(auto* Get=Cast<UMaterialExpressionGetMaterialAttributes>(Expression))
        return Get->CreateOrGetOutputAttribute(MP_WorldPositionOffset);
    if(auto* Set=Cast<UMaterialExpressionSetMaterialAttributes>(Expression))
        return Set->CreateOrGetInputAttribute(MP_WorldPositionOffset);
#endif
    return INDEX_NONE;
}

int32 UFPSModularOutfitComponent::AddRobeHemMaskPin(UObject* Expression)
{
#if WITH_EDITOR
    if(!Expression||!(Expression->GetPathName().StartsWith(TEXT("/Game/Characters/ModularOutfit20260924/BlueMageRobe20261018/HemContinuity20261019/Materials/"))||
        Expression->GetPathName().StartsWith(TEXT("/Game/Characters/ModularOutfit20260924/KaitlinPlayer20261023/Materials/Hem/"))))return INDEX_NONE;
    if(auto* Get=Cast<UMaterialExpressionGetMaterialAttributes>(Expression))
        return Get->CreateOrGetOutputAttribute(MP_OpacityMask);
    if(auto* Set=Cast<UMaterialExpressionSetMaterialAttributes>(Expression))
        return Set->CreateOrGetInputAttribute(MP_OpacityMask);
#endif
    return INDEX_NONE;
}

bool UFPSModularOutfitComponent::BuildMageRobeDrape(USkeletalMesh* Mesh)
{
    return BuildMageRobeDrapeForBody(Mesh,FString());
}

bool UFPSModularOutfitComponent::BuildMageRobeDrapeForBody(USkeletalMesh* Mesh,const FString& CollisionRecipe)
{
#if WITH_EDITOR
    if(!Mesh)return false;
    const bool bNativeRobe=Mesh->GetPathName().StartsWith(TEXT("/Game/Characters/ModularOutfit20260924/BlueMageRobe20261018/"));
    const bool bArcaneRobe=Mesh->GetPathName().StartsWith(TEXT("/Game/Characters/ModularOutfit20260924/ArcaneTemplarSet20261202/"));
    const bool bKaitlinRobe=Mesh->GetPathName().StartsWith(TEXT("/Game/Characters/ModularOutfit20260924/KaitlinPlayer20261023/World/"));
    const bool bTailorClerk=Mesh->GetPathName().StartsWith(TEXT("/Game/WorldGeneration/TemperateHills/VillageTailorShop/Clerk/"));
    const bool bBlueCrystalKnight=Mesh->GetPathName().StartsWith(TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/"));
    if(!bNativeRobe&&!bArcaneRobe&&!bBlueCrystalKnight&&!((bKaitlinRobe||bTailorClerk)&&!CollisionRecipe.IsEmpty()))return false;
    TSharedPtr<FJsonObject> FittedCollision;
    if(!CollisionRecipe.IsEmpty())
    {
        FString Text;
        if(!FFileHelper::LoadFileToString(Text,*CollisionRecipe)||
            !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),FittedCollision)||!FittedCollision)return false;
    }
    if(!Mesh->GetImportedModel()||Mesh->GetImportedModel()->LODModels.IsEmpty())return false;
    // ImportedMaterialSlotName is read-only in Python. Keep the isolated robe
    // import names aligned with the authored section names before extraction.
    for(auto& Material:Mesh->GetMaterials())Material.ImportedMaterialSlotName=Material.MaterialSlotName;
    auto Section=[Mesh](const TCHAR* Name)
    {
        const auto& Sections=Mesh->GetImportedModel()->LODModels[0].Sections;
        for(int32 I=0;I<Sections.Num();++I)
            if(Mesh->GetMaterials().IsValidIndex(Sections[I].MaterialIndex)&&
                Mesh->GetMaterials()[Sections[I].MaterialIndex].ImportedMaterialSlotName==FName(Name))return I;
        return int32(INDEX_NONE);
    };
    if(Section(TEXT("RobeSimulationProxy"))==INDEX_NONE||Section(TEXT("RobeSkirt"))==INDEX_NONE)return false;
    Mesh->Modify();
    for(UClothingAssetBase* Old:Mesh->GetMeshClothingAssets())Old->UnbindFromSkeletalMesh(Mesh,0,INDEX_NONE);
    Mesh->SetMeshClothingAssets({});
    const auto& Ref=Mesh->GetRefSkeleton();TArray<FTransform> Frames=Ref.GetRefBonePose();
    for(int32 I=0;I<Frames.Num();++I)if(Ref.GetParentIndex(I)>=0)Frames[I]*=Frames[Ref.GetParentIndex(I)];
    const int32 Thigh=Ref.FindBoneIndex(TEXT("thigh_l")),Calf=Ref.FindBoneIndex(TEXT("calf_l"));
    if(Thigh==INDEX_NONE||Calf==INDEX_NONE)return false;
    const float BodyScale=FVector::Dist(Frames[Thigh].GetLocation(),Frames[Calf].GetLocation())/39.1f;
    auto* Collision=NewObject<UPhysicsAsset>(Mesh,MakeUniqueObjectName(Mesh,UPhysicsAsset::StaticClass(),TEXT("MageRobeBodyCollision")),RF_Transactional);
    auto Capsule=[&](const TCHAR* Name,const TCHAR* EndName,float Radius,bool CoverJoints=false)
    {
        const int32 B=Ref.FindBoneIndex(Name),E=Ref.FindBoneIndex(EndName);if(B==INDEX_NONE||E==INDEX_NONE)return;
        const FVector A=Frames[B].GetLocation(),End=Frames[E].GetLocation();
        const float BoneScale=FMath::Max(.001f,static_cast<float>(Frames[B].GetScale3D().GetAbsMax()));
        auto* Body=NewObject<USkeletalBodySetup>(Collision);Body->BoneName=FName(Name);
        FKSphylElem Shape;Shape.Center=Frames[B].InverseTransformPosition((A+End)*.5);
        Shape.Rotation=FRotationMatrix::MakeFromZ(Frames[B].InverseTransformVectorNoScale(End-A)).Rotator();
        Shape.Radius=Radius*BodyScale/BoneScale;
        // Leg capsule centres reach the actual joint centres. Subtracting two
        // radii leaves zero collision cross-section at the knee and hip.
        Shape.Length=FMath::Max(0.f,static_cast<float>((End-A).Size())-(CoverJoints?0.f:2.f*Radius*BodyScale))/BoneScale;
        Body->AggGeom.SphylElems.Add(Shape);Collision->SkeletalBodySetups.Add(Body);
    };
    if(!FittedCollision)
    {
    Capsule(TEXT("pelvis"),TEXT("spine_02"),9.5f);Capsule(TEXT("spine_02"),TEXT("spine_04"),10.f);
    // A thigh's largest front/back radius is not its lateral hip radius.
    // The old 12.8 cm sphere reached six centimetres outside Jason's hip and
    // inflated the skirt. Two offset tapered capsules retain depth without
    // turning the entire thigh and its upper joint into that oversized sphere.
    const bool Jason=Mesh->GetName().StartsWith(TEXT("SK_Jason"))||Mesh->GetName().Contains(TEXT("Jason"));
    const float CalfRadius=Jason?9.3f:11.0f;
    auto FittedThigh=[&](const FString& Side)
    {
        const int32 B=Ref.FindBoneIndex(FName(*(TEXT("thigh_")+Side)));
        const int32 E=Ref.FindBoneIndex(FName(*(TEXT("calf_")+Side)));
        if(B==INDEX_NONE||E==INDEX_NONE)return;
        const FVector Hip=Frames[B].GetLocation(),Knee=Frames[E].GetLocation();
        const float BoneScale=FMath::Max(.001f,static_cast<float>(Frames[B].GetScale3D().GetAbsMax()));
        auto* Body=NewObject<USkeletalBodySetup>(Collision);Body->BoneName=Ref.GetBoneName(B);
        const float Inward=Jason?-.9f:0.f;
        for(const float Depth:{Jason?-3.8f:-2.f,Jason?2.6f:1.3f})
        {
            const FVector Start=FMath::Lerp(Hip,Knee,.12f)+FVector(FMath::Sign(Hip.X)*Inward,Depth,0);
            const FVector End=FMath::Lerp(Hip,Knee,.95f)+FVector(FMath::Sign(Hip.X)*Inward,Depth*.6f,0);
            FKTaperedCapsuleElem Shape;Shape.Center=Frames[B].InverseTransformPosition((Start+End)*.5);
            // Chaos maps Radius0 to +Z and Radius1 to -Z; point +Z at the hip.
            Shape.Rotation=FRotationMatrix::MakeFromZ(Frames[B].InverseTransformVectorNoScale(Start-End)).Rotator();
            Shape.Radius0=(Jason?7.1f:7.7f)/BoneScale;Shape.Radius1=(Jason?5.1f:5.4f)/BoneScale;
            Shape.Length=static_cast<float>(FVector::Dist(Start,End))/BoneScale;
            Body->AggGeom.TaperedCapsuleElems.Add(Shape);
        }
        Collision->SkeletalBodySetups.Add(Body);
    };
    for(const TCHAR* Side:{TEXT("l"),TEXT("r")})
    {
        const FString S(Side);
        FittedThigh(S);
        Capsule(*(TEXT("calf_")+S),*(TEXT("foot_")+S),CalfRadius/BodyScale,true);
        Capsule(*(TEXT("foot_")+S),*(TEXT("ball_")+S),4.f);
        Capsule(*(TEXT("lowerarm_")+S),*(TEXT("hand_")+S),3.7f);
        Capsule(*(TEXT("hand_")+S),*(TEXT("middle_01_")+S),3.f);
        // These are body-to-robe colliders. They affect the simulated robe,
        // not the independently skinned backpack straps. The radii remain
        // authoring parameters; capsule presence alone is not a fit test.
        Capsule(*(TEXT("upperarm_")+S),*(TEXT("lowerarm_")+S),4.6f);
        Capsule(*(TEXT("clavicle_")+S),*(TEXT("upperarm_")+S),5.2f,true);
    }
    // Upper-torso body coverage, using this mesh's actual reference bones.
    // Do not infer strap clearance from this capsule or from another rig's
    // spine heights; backpack fitting is authored independently.
    Capsule(TEXT("spine_04"),TEXT("spine_05"),11.0f,true);
    }
    else
    {
        const TArray<TSharedPtr<FJsonValue>>* Capsules=nullptr;
        if(!FittedCollision->TryGetArrayField(TEXT("capsules"),Capsules)||Capsules->IsEmpty())return false;
        const auto ReadPoint=[](const TSharedPtr<FJsonObject>& Object,const TCHAR* Key,FVector& Point)
        {
            const TArray<TSharedPtr<FJsonValue>>* Values=nullptr;
            if(!Object->TryGetArrayField(Key,Values)||Values->Num()!=3)return false;
            Point=FVector((*Values)[0]->AsNumber(),(*Values)[1]->AsNumber(),(*Values)[2]->AsNumber());
            return !Point.ContainsNaN();
        };
        TMap<FName,USkeletalBodySetup*> FittedBodies;
        for(const auto& Value:*Capsules)
        {
            const auto Object=Value->AsObject();FString Bone;double Radius=0.;FVector Start,End;
            if(!Object||!Object->TryGetStringField(TEXT("bone"),Bone)||Ref.FindBoneIndex(FName(*Bone))==INDEX_NONE||
                !Object->TryGetNumberField(TEXT("radius"),Radius)||Radius<=0.||
                !ReadPoint(Object,TEXT("start"),Start)||!ReadPoint(Object,TEXT("end"),End))return false;
            const FName BoneName(*Bone);auto* Body=FittedBodies.FindRef(BoneName);
            if(!Body)
            {Body=NewObject<USkeletalBodySetup>(Collision);Body->BoneName=BoneName;FittedBodies.Add(BoneName,Body);Collision->SkeletalBodySetups.Add(Body);}
            FKSphylElem Shape;Shape.Center=(Start+End)*.5;Shape.Radius=Radius;
            Shape.Rotation=FRotationMatrix::MakeFromZ((End-Start).GetSafeNormal(SMALL_NUMBER,FVector::UpVector)).Rotator();
            Shape.Length=FVector::Dist(Start,End);
            Body->AggGeom.SphylElems.Add(Shape);
        }
        const TArray<TSharedPtr<FJsonValue>>* Spheres=nullptr;
        if(FittedCollision->TryGetArrayField(TEXT("spheres"),Spheres))
        {
            for(const auto& Value:*Spheres)
            {
                const auto Object=Value->AsObject();FString Bone;double Radius=0.;FVector Center;
                if(!Object||!Object->TryGetStringField(TEXT("bone"),Bone)||Ref.FindBoneIndex(FName(*Bone))==INDEX_NONE||
                    !Object->TryGetNumberField(TEXT("radius"),Radius)||Radius<=0.||
                    !ReadPoint(Object,TEXT("center"),Center))return false;
                const FName BoneName(*Bone);auto* Body=FittedBodies.FindRef(BoneName);
                if(!Body)
                {Body=NewObject<USkeletalBodySetup>(Collision);Body->BoneName=BoneName;FittedBodies.Add(BoneName,Body);Collision->SkeletalBodySetups.Add(Body);}
                FKSphereElem Shape;Shape.Center=Center;Shape.Radius=Radius;
                Body->AggGeom.SphereElems.Add(Shape);
            }
        }
    }
    Collision->UpdateBodySetupIndexMap();Collision->SetPreviewMesh(Mesh,false);
    FSkeletalMeshClothBuildParams Params;Params.AssetName=TEXT("MageRobeProxyExtract");Params.LodIndex=0;
    Params.SourceSection=Section(TEXT("RobeSimulationProxy"));Params.bRemoveFromMesh=true;Params.PhysicsAsset=Collision;
    auto* Extracted=Cast<UClothingAssetCommon>(NewObject<UClothingAssetFactory>()->CreateFromSkeletalMesh(Mesh,Params));
    if(!Extracted||Extracted->LodData.IsEmpty())return false;
    auto* Cloth=NewObject<UWitchRebuiltClothingAsset>(Mesh,MakeUniqueObjectName(Mesh,UWitchRebuiltClothingAsset::StaticClass(),TEXT("MageRobeContinuousDrape")),RF_Transactional);
    Cloth->InitializeSimulationFrom(Extracted);
    auto& Lod=Cloth->LodData[0];Lod.bUseMultipleInfluences=false;Lod.bSmoothTransition=true;Lod.PointWeightMaps.Reset();
    float Top=-MAX_flt,Bottom=MAX_flt;
    for(const auto& V:Lod.PhysicalMeshData.Vertices){Top=FMath::Max(Top,V.Z);Bottom=FMath::Min(Bottom,V.Z);}

    const TSharedPtr<FJsonObject>* ClothProfilePtr=nullptr;
    const bool bHasClothProfile=FittedCollision&&FittedCollision->TryGetObjectField(TEXT("cloth_profile"),ClothProfilePtr)&&ClothProfilePtr&&ClothProfilePtr->IsValid();
    int32 LockedParticles=0,FreeParticles=0,OutwardNormals=0,FlippedNormals=0;
    float LoggedMaxDist=40.f*BodyScale,LoggedBsR=0.f,LoggedBsD=0.f;

    auto* Config=NewObject<UChaosClothConfig>(Cloth);
    auto* Shared=NewObject<UChaosClothSharedSimConfig>(Cloth);

    if(bHasClothProfile)
    {
        const auto& Prof=**ClothProfilePtr;
        auto ProfNum=[&](const TCHAR* Key,float Fallback){double V=0.;return Prof.TryGetNumberField(Key,V)?static_cast<float>(V):Fallback;};
        auto ProfInt=[&](const TCHAR* Key,int32 Fallback){double V=0.;return Prof.TryGetNumberField(Key,V)?FMath::RoundToInt(V):Fallback;};
        auto ProfBool=[&](const TCHAR* Key,bool Fallback){bool V=false;return Prof.TryGetBoolField(Key,V)?V:Fallback;};

        // Resolve pelvis XY centerline for azimuth lookup & outward normal verification
        FVector2f PelvisXY(0.f,0.f);
        const int32 PelvisIdx=Ref.FindBoneIndex(TEXT("pelvis"));
        if(PelvisIdx!=INDEX_NONE)PelvisXY=FVector2f(static_cast<float>(Frames[PelvisIdx].GetLocation().X),static_cast<float>(Frames[PelvisIdx].GetLocation().Y));
        const TArray<TSharedPtr<FJsonValue>>* PelArr=nullptr;
        if(Prof.TryGetArrayField(TEXT("pelvis_xy"),PelArr)&&PelArr->Num()==2)
            PelvisXY=FVector2f(static_cast<float>((*PelArr)[0]->AsNumber()),static_cast<float>((*PelArr)[1]->AsNumber()));

        // Verify PhysicalMeshData.Normals point OUTWARD so Chaos Backstop spheres always sit INSIDE (never outside!)
        const int32 NumVerts=Lod.PhysicalMeshData.Vertices.Num();
        int32 InwardCount=0;
        for(int32 I=0;I<NumVerts;++I)
        {
            const FVector3f& V=Lod.PhysicalMeshData.Vertices[I];
            FVector3f Rad(V.X-PelvisXY.X,V.Y-PelvisXY.Y,0.f);
            if(Rad.Normalize())
            {
                if(FVector3f::DotProduct(Lod.PhysicalMeshData.Normals[I],Rad)>=0.f)++OutwardNormals;
                else ++InwardCount;
            }
        }
        if(InwardCount>OutwardNormals)
        {
            for(FVector3f& N:Lod.PhysicalMeshData.Normals)N=-N;
            FlippedNormals=NumVerts;
            OutwardNormals=InwardCount;
        }

        // Per-azimuth tasset contour lock table (0..180 deg)
        TArray<float> LockDrops;
        const float AzStepDeg=FMath::Max(1.f,ProfNum(TEXT("lock_drop_az_step_deg"),5.f));
        const TArray<TSharedPtr<FJsonValue>>* LockArr=nullptr;
        if(Prof.TryGetArrayField(TEXT("lock_drop_by_az"),LockArr))
            for(const auto& Val:*LockArr)LockDrops.Add(static_cast<float>(Val->AsNumber()));
        const float ZTop=ProfNum(TEXT("z_robe_top"),Top);
        const float MaxDistHem=ProfNum(TEXT("max_distance_hem"),16.f*BodyScale);
        const float RampHeight=FMath::Max(1.f,ProfNum(TEXT("max_distance_ramp_height"),14.f*BodyScale));
        const float MaxDistPower=FMath::Max(0.1f,ProfNum(TEXT("max_distance_power"),0.55f));
        const float BackstopR=FMath::Max(0.f,ProfNum(TEXT("backstop_radius"),9.f*BodyScale));
        const float BackstopDTop=ProfNum(TEXT("backstop_distance_top"),0.25f*BodyScale);
        const float BackstopDHem=ProfNum(TEXT("backstop_distance_hem"),0.45f*BodyScale);
        LoggedMaxDist=MaxDistHem;LoggedBsR=BackstopR;LoggedBsD=BackstopDHem;

        FPointWeightMap Distance(NumVerts);Distance.Name=TEXT("TassetLocked_PlanA_MaxDistance");
        Distance.bEnabled=true;Distance.CurrentTarget=static_cast<uint8>(EWeightMapTargetCommon::MaxDistance);
        FPointWeightMap BsRadius(NumVerts);BsRadius.Name=TEXT("BackstopRadius");
        BsRadius.bEnabled=true;BsRadius.CurrentTarget=static_cast<uint8>(EWeightMapTargetCommon::BackstopRadius);
        FPointWeightMap BsDist(NumVerts);BsDist.Name=TEXT("BackstopDistance");
        BsDist.bEnabled=true;BsDist.CurrentTarget=static_cast<uint8>(EWeightMapTargetCommon::BackstopDistance);

        for(int32 I=0;I<NumVerts;++I)
        {
            const FVector3f& V=Lod.PhysicalMeshData.Vertices[I];
            const float Drop=FMath::Max(0.f,ZTop-V.Z);
            float LockDrop=12.f*BodyScale;
            if(!LockDrops.IsEmpty())
            {
                const float AzDeg=FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(FMath::Abs(V.X-PelvisXY.X),V.Y-PelvisXY.Y)),0.f,180.f);
                const float FIdx=AzDeg/AzStepDeg;
                const int32 I0=FMath::Clamp(FMath::FloorToInt(FIdx),0,LockDrops.Num()-1);
                const int32 I1=FMath::Min(I0+1,LockDrops.Num()-1);
                LockDrop=FMath::Lerp(LockDrops[I0],LockDrops[I1],FMath::Clamp(FIdx-static_cast<float>(I0),0.f,1.f));
            }
            if(Drop<=LockDrop)
            {
                Distance[I]=0.f;BsRadius[I]=0.f;BsDist[I]=0.f;
                ++LockedParticles;
            }
            else
            {
                const float RampT=FMath::Clamp((Drop-LockDrop)/RampHeight,0.f,1.f);
                const float Md=MaxDistHem*FMath::Pow(RampT,MaxDistPower);
                Distance[I]=Md;
                const float FreeFrac=FMath::Clamp(Md/FMath::Max(1.f,MaxDistHem),0.f,1.f);
                BsRadius[I]=BackstopR;
                BsDist[I]=FMath::Lerp(BackstopDTop,BackstopDHem,FreeFrac);
                ++FreeParticles;
            }
        }
        Lod.PointWeightMaps.Add(MoveTemp(Distance));
        if(BackstopR>0.f)
        {
            Lod.PointWeightMaps.Add(MoveTemp(BsRadius));
            Lod.PointWeightMaps.Add(MoveTemp(BsDist));
        }

        const float EdgeS=ProfNum(TEXT("edge_stiffness"),.99f);
        const float AreaS=ProfNum(TEXT("area_stiffness"),.98f);
        const float BendS=ProfNum(TEXT("bending_stiffness"),.16f);
        const float BuckleS=ProfNum(TEXT("buckling_stiffness"),.08f);
        const float TetherS=ProfNum(TEXT("tether_stiffness"),1.f);
        const float TetherSc=ProfNum(TEXT("tether_scale"),1.005f);
        const float AnimS=ProfNum(TEXT("anim_drive_stiffness"),.15f);
        const float AnimD=ProfNum(TEXT("anim_drive_damping"),.25f);

        Config->bUseLegacyBackstop=false;
        Config->Density=ProfNum(TEXT("density"),.48f);
        Config->EdgeStiffnessWeighted={EdgeS,EdgeS};
        Config->AreaStiffnessWeighted={AreaS,AreaS};
        Config->bUseBendingElements=true;
        Config->BendingStiffnessWeighted={BendS,BendS};
        Config->BucklingRatio=ProfNum(TEXT("buckling_ratio"),.45f);
        Config->BucklingStiffnessWeighted={BuckleS,BuckleS};
        Config->TetherStiffness={TetherS,TetherS};
        Config->TetherScale={TetherSc,TetherSc};
        Config->bUseGeodesicDistance=true;
        Config->AnimDriveStiffness={AnimS,AnimS};
        Config->AnimDriveDamping={AnimD,AnimD};
        Config->CollisionThickness=ProfNum(TEXT("collision_thickness"),.95f*BodyScale);
        Config->FrictionCoefficient=ProfNum(TEXT("friction_coefficient"),.16f);
        Config->DampingCoefficient=ProfNum(TEXT("damping_coefficient"),.055f);
        Config->LocalDampingCoefficient=ProfNum(TEXT("local_damping_coefficient"),.26f);
        Config->bUseCCD=ProfBool(TEXT("use_ccd"),true);
        Config->bUseSelfCollisions=false;
        Config->bUseSelfCollisionSpheres=ProfBool(TEXT("use_self_collision_spheres"),true);
        Config->SelfCollisionSphereRadius=ProfNum(TEXT("self_collision_sphere_radius"),.55f*BodyScale);
        Config->SelfCollisionSphereRadiusCullMultiplier=2.f;
        Config->SelfCollisionSphereStiffness=.85f;
        Config->LinearVelocityScale=FVector(ProfNum(TEXT("linear_velocity_scale"),.50f));
        Config->AngularVelocityScale=ProfNum(TEXT("angular_velocity_scale"),.40f);
        Config->bEnableLinearVelocityClamping=true;
        Config->MaxLinearVelocity=FVector3f(ProfNum(TEXT("max_linear_velocity"),450.f));
        Config->bEnableAngularVelocityClamping=true;
        Config->MaxAngularVelocity=ProfNum(TEXT("max_angular_velocity"),140.f);
        Config->bEnableLinearAccelerationClamping=true;
        Config->MaxLinearAcceleration=FVector3f(ProfNum(TEXT("max_linear_acceleration"),18000.f));
        Config->bEnableAngularAccelerationClamping=true;
        Config->MaxAngularAcceleration=ProfNum(TEXT("max_angular_acceleration"),6000.f);

        Shared->IterationCount=ProfInt(TEXT("iteration_count"),8);
        Shared->MaxIterationCount=ProfInt(TEXT("max_iteration_count"),10);
        Shared->SubdivisionCount=ProfInt(TEXT("subdivision_count"),4);
    }
    else
    {
        FPointWeightMap Distance(Lod.PhysicalMeshData.Vertices.Num());Distance.Name=TEXT("FixedWaist_ContinuousSkirt_GradualRelease");
        Distance.bEnabled=true;Distance.CurrentTarget=static_cast<uint8>(EWeightMapTargetCommon::MaxDistance);
        for(int32 I=0;I<Distance.Num();++I)
        {
            const float Drop=Top-Lod.PhysicalMeshData.Vertices[I].Z;
            const float Free=FMath::Max(0.f,Drop-10.f*BodyScale);
            const float HemLimit=FMath::Lerp(30.f,40.f,FMath::Clamp((Lod.PhysicalMeshData.Vertices[I].Z-Bottom)/(25.f*BodyScale),0.f,1.f))*BodyScale;
            Distance[I]=FMath::Min(HemLimit,Free*.9f);
            if(Distance[I]<=KINDA_SMALL_NUMBER)++LockedParticles;else ++FreeParticles;
        }
        Lod.PointWeightMaps.Add(MoveTemp(Distance));
        Config->Density=.32f;Config->EdgeStiffnessWeighted={.98f,.98f};Config->AreaStiffnessWeighted={.96f,.96f};
        Config->bUseBendingElements=true;Config->BendingStiffnessWeighted={.07f,.07f};
        Config->BucklingRatio=.5f;Config->BucklingStiffnessWeighted={.035f,.035f};
        Config->TetherStiffness={1.f,1.f};Config->TetherScale={1.005f,1.005f};Config->bUseGeodesicDistance=true;
        Config->AnimDriveStiffness={.012f,.012f};Config->AnimDriveDamping={.1f,.1f};
        Config->CollisionThickness=.35f*BodyScale;Config->FrictionCoefficient=.2f;
        Config->DampingCoefficient=.035f;Config->LocalDampingCoefficient=.18f;
        Config->bUseCCD=true;Config->bUseSelfCollisions=false;Config->bUseSelfCollisionSpheres=true;
        Config->SelfCollisionSphereRadius=.5f*BodyScale;Config->SelfCollisionSphereRadiusCullMultiplier=2.f;Config->SelfCollisionSphereStiffness=.8f;
        Config->LinearVelocityScale=FVector(.85);Config->AngularVelocityScale=.8f;
        Shared->IterationCount=6;Shared->MaxIterationCount=8;Shared->SubdivisionCount=2;
    }

    Cloth->ClothConfigs.Add(Config->GetClass()->GetFName(),Config);
    Cloth->ClothConfigs.Add(Shared->GetClass()->GetFName(),Shared);
    Cloth->ApplyParameterMasks(true);Cloth->InvalidateAllCachedData();Mesh->AddClothingAsset(Cloth);
    {
        FScopedSkeletalMeshPostEditChange Change(Mesh);
        const int32 Render=Section(TEXT("RobeSkirt"));
        if(Render==INDEX_NONE||!Cloth->BindToSkeletalMesh(Mesh,0,Render,0))return false;
        auto& LOD=Mesh->GetImportedModel()->LODModels[0];auto& User=LOD.UserSectionsData.FindOrAdd(LOD.Sections[Render].OriginalDataSectionIndex);
        User.CorrespondClothAssetIndex=0;User.ClothingData.AssetGuid=Cloth->GetAssetGuid();User.ClothingData.AssetLodIndex=0;
        for(auto& MeshLOD:Mesh->GetImportedModel()->LODModels)
            for(auto& S:MeshLOD.Sections)
                if(Mesh->GetMaterials().IsValidIndex(S.MaterialIndex)&&Mesh->GetMaterials()[S.MaterialIndex].ImportedMaterialSlotName==FName(TEXT("RobeSimulationProxy")))
                {S.bDisabled=true;MeshLOD.UserSectionsData.FindOrAdd(S.OriginalDataSectionIndex).bDisabled=true;}
        Mesh->InvalidateDeriveDataCacheGUID();Mesh->MarkPackageDirty();
    }
    UE_LOG(LogTemp,Display,TEXT("BLUE_MAGE_ROBE_DRAPE saved binding input: %s particles=%d locked=%d free=%d body_setups=%d profile=%d maxD=%.2f bsR=%.2f bsD=%.2f thick=%.2f animDrive=%.3f subdiv=%d iter=%d outNrm=%d flipNrm=%d"),
        *Mesh->GetName(),Lod.PhysicalMeshData.Vertices.Num(),LockedParticles,FreeParticles,Collision->SkeletalBodySetups.Num(),
        bHasClothProfile?1:0,LoggedMaxDist,LoggedBsR,LoggedBsD,Config->CollisionThickness,Config->AnimDriveStiffness.Low,
        Shared->SubdivisionCount,Shared->IterationCount,OutwardNormals,FlippedNormals);
    return true;
#else
    return false;
#endif
}
