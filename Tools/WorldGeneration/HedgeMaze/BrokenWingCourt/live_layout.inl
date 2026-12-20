// Snapshot mode only for a prior Editor DLL during a full rebuild. Demand a real T7 from the live roster.
bool InstallInRolledCourt(AActor* Gen)
{
    auto* Manifest = FindFProperty<FStrProperty>(Gen->GetClass(), TEXT("LayoutManifestJson"));
    auto* Origin = FindFProperty<FStructProperty>(Gen->GetClass(), TEXT("DockWorldOrigin"));
    if(!Manifest || !Origin) return false;
    TSharedPtr<FJsonObject> Layout;
    const FString LayoutText = Manifest->GetPropertyValue_InContainer(Gen);
    if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(LayoutText),Layout) || !Layout.IsValid()) return false;
    const TArray<TSharedPtr<FJsonValue>>* Rooms = nullptr;
    if(!Layout->TryGetArrayField(TEXT("rooms"),Rooms))return false;
    for (const auto& V:*Rooms)
    {
        const auto& Room = V->AsObject();
        if (Room->GetStringField(TEXT("code")) != TEXT("T7")) continue;
        const FString ThemeId=Room->GetStringField(TEXT("theme_id"));
        if (ThemeId!=TEXT("HM_Theme_BrokenWingCourt")) continue;
        FVector RoomCenter=*Origin->ContainerPtrToValuePtr<FVector>(Gen);
        RoomCenter.X+=(Room->GetNumberField(TEXT("x0"))+Room->GetNumberField(TEXT("cells_w"))*.5)*320.;
        RoomCenter.Y+=(Room->GetNumberField(TEXT("y0"))+Room->GetNumberField(TEXT("cells_h"))*.5)*320.;
        Record(FString::Printf(TEXT("T7 live catalog room %s seed=%.0f center=%s"),*ThemeId,Layout->GetNumberField(TEXT("seed")),*RoomCenter.ToString()));
        FString Json;
        if(!FFileHelper::LoadFileToString(Json,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/hedgemaze_catalog.json"))))return false;
        TSharedPtr<FJsonObject> Catalog;
        if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json),Catalog))return false;
        auto Paths=Catalog->GetObjectField(TEXT("meshes"));
        auto GetOrCreateHism=[&](FName PoolKey,const FString& Key,bool bSolid,bool bShadow,bool bDetail,float Distance)
           -> UHierarchicalInstancedStaticMeshComponent*
        {
            UStaticMesh* Mesh=LoadObject<UStaticMesh>(nullptr,*Paths->GetStringField(Key));
            if(!Mesh)return nullptr;
            auto* Comp=NewObject<UHierarchicalInstancedStaticMeshComponent>(Gen,PoolKey);
            Comp->SetupAttachment(Gen->GetRootComponent());
            Comp->SetStaticMesh(Mesh);
            Comp->SetMobility(EComponentMobility::Movable);
            Comp->SetCastShadow(bShadow);
            Comp->bAffectDistanceFieldLighting=false;
            Comp->bVisibleInRayTracing=false;
            Comp->bReceivesDecals=false;
            Comp->SetCullDistances(0,FMath::RoundToInt(Distance));
            Comp->SetCollisionProfileName(bSolid?TEXT("BlockAll"):TEXT("NoCollision"));
            Comp->SetCanEverAffectNavigation(bSolid);
            Comp->RegisterComponent();
            Record(Key+TEXT(" loaded ")+Mesh->GetName());
            return Comp;
        };
        auto AddInst=[](auto* Pool,const FVector& Where,double Yaw){ Pool->AddInstance(FTransform(FRotator(0.,Yaw,0.),Where),true); };
        // Old binaries apply the two generic fallback urns to an unknown centerpiece.
        // Only undo those two exact instances and their co-located effects in this private world.
        for (double Sign: {-1.,1.})
        {
            const FVector Old=RoomCenter+FVector(360.*Sign,310.*Sign,0.);
            TInlineComponentArray<USceneComponent*> Parts;
            Gen->GetComponents(Parts);
            for (auto* Part:Parts)
            {
                if (auto* Ism=Cast<UInstancedStaticMeshComponent>(Part))
                {
                    if(!Ism->GetName().Contains(TEXT("Urn"))) continue;
                    for(int32 J=Ism->GetInstanceCount()-1;J>=0;--J)
                    {
                        FTransform Xf;Ism->GetInstanceTransform(J,Xf,true);
                        if(Xf.GetLocation().Equals(Old,0.5))
                        {
                            Record(TEXT("Removed legacy fallback ")+Ism->GetName());
                            Ism->RemoveInstance(J);
                        }
                    }
                }
                else
                {
                    const FVector Delta=Part->GetComponentLocation()-Old;
                    if(Delta.SizeSquared2D()<110. && Delta.Z>182. && Delta.Z<232.)
                    {
                        Record(TEXT("Retired fallback emitter ")+Part->GetName()); Part->SetHiddenInGame(true,true);
                        Part->Deactivate(); Part->DestroyComponent();
                    }
                }
            }
        }
        // COURT_LAYOUT
        return true;
    }
    return false;
}
