// Held outside the timed solver sections, using the original body volumes
// for both versions. All coordinates are component-space centimetres.
static bool PanelSnapshot(FArchive& Out,const USkeletalMesh& Mesh,const TArray<FTransform>& Bones,const FClothSimulData& Frame,int32 Number,int32 Side)
{
    const auto* Cloth=Cast<UClothingAssetCommon>(Mesh.GetMeshClothingAssets()[0]);
    if(!Cloth||!Cloth->PhysicsAsset||Frame.Positions.IsEmpty())return false;
    TArray<float> Volumes;
    for(const auto& Body:Cloth->PhysicsAsset->SkeletalBodySetups)
    {
        const int32 BoneIndex=Mesh.GetRefSkeleton().FindBoneIndex(Body->BoneName);
        if(!Bones.IsValidIndex(BoneIndex))return false;
        const auto& Bone=Bones[BoneIndex];
        const float Scale=float(Bone.GetScale3D().GetAbsMax());
        auto Add=[&](const FVector& Center,const FRotator& Rot,float Length,float Radius0,float Radius1)
        {
            const FVector Half=Rot.RotateVector(FVector::UpVector)*(Length*.5);
            const FVector A=Bone.TransformPosition(Center+Half),B=Bone.TransformPosition(Center-Half);
            Volumes.Append({float(A.X),float(A.Y),float(A.Z),float(B.X),float(B.Y),float(B.Z),Scale*Radius0,Scale*Radius1});
        };
        for(const auto& S:Body->AggGeom.SphylElems)Add(S.Center,S.Rotation,S.Length,S.Radius,S.Radius);
        for(const auto& S:Body->AggGeom.TaperedCapsuleElems)Add(S.Center,S.Rotation,S.Length,S.Radius0,S.Radius1);
        for(const auto& S:Body->AggGeom.SphereElems)Add(S.Center,FRotator::ZeroRotator,0,S.Radius,S.Radius);
    }
    int32 N=Frame.Positions.Num(),K=Volumes.Num()/8;
    Out<<Number<<Side<<N<<K;
    TArray<FVector3f> Points;Points.Reserve(N);
    for(const auto& P:Frame.Positions)Points.Add(FVector3f(Frame.ComponentRelativeTransform.TransformPosition(FVector(P))));
    Out.Serialize(Points.GetData(),N*sizeof(FVector3f));
    Out.Serialize(Volumes.GetData(),K*8*sizeof(float));
    return !Out.IsError();
}

static bool PanelImage(UTextureRenderTarget2D& Target,const FString& Path,int32 W,int32 H)
{
    TArray<FColor> Pixels;
    if(!Target.GameThread_GetRenderTargetResource()->ReadPixels(Pixels)||Pixels.Num()!=W*H)return false;
    for(auto& P:Pixels)P.A=255;
    TArray64<uint8> PNG;
    FImageUtils::PNGCompressImageArray(W,H,Pixels,PNG);
    return FFileHelper::SaveArrayToFile(PNG,*Path);
}
