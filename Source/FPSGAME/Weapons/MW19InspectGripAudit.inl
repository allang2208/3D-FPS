// Runs inside the isolated WeaponEquipCameraAudit world only.
if (FParse::Param(*Params,TEXT("InspectGrip")))
{
    struct FInspectCase
    {
        const TCHAR* Label;
        const TCHAR* Definition;
        const TCHAR* Receiver;
        const TCHAR* Mesh;
        const TCHAR* Grip;
        const TCHAR* Clip;
    };
    static const FInspectCase Rifles[]={
        {TEXT("m4"),TEXT("ue_m4a1"),TEXT(""),TEXT("SK_M4_FoldingSights_HK416"),TEXT("SM_HRX8M_M4"),TEXT("A_M4A1_MW19_inspect")},
        {TEXT("m4_frost"),TEXT("ue_m4a1"),TEXT("m4a1_frost_arcane_system"),TEXT("SK_M4_FrostArcane_HK416"),TEXT("SM_HRX8M_M4"),TEXT("A_M4A1_MW19_inspect")},
        {TEXT("m4_energy"),TEXT("ue_m4a1"),TEXT("m4a1_energy_accelerator_system"),TEXT("SK_M4_EnergyAccelerator_HK416"),TEXT("SM_HRX8M_M4"),TEXT("A_M4A1_MW19_inspect")},
        {TEXT("hk"),TEXT("ue_hk416"),TEXT(""),TEXT("SK_HK416_Manny"),TEXT("SM_HRX8M_HK416"),TEXT("A_HK416_MW19_inspect")},
        {TEXT("hk_silent"),TEXT("ue_hk416"),TEXT("hk416_silent_hunter_system"),TEXT("SK_HK416_SilentHunter_Manny"),TEXT("SM_HRX8M_HK416"),TEXT("A_HK416_MW19_inspect")},
        {TEXT("hk_heavy"),TEXT("ue_hk416"),TEXT("hk416_heavy_hydraulic_system"),TEXT("SK_HK416_HeavyHydraulic_Manny"),TEXT("SM_HRX8M_HK416"),TEXT("A_HK416_MW19_inspect")},
        {TEXT("m16"),TEXT("ue_m16a2"),TEXT(""),TEXT("SK_M16_Manny"),TEXT("SM_HRX8M_M16_R3_0"),TEXT("A_M16_OT_angled_inspect")},
        {TEXT("m16_dawn"),TEXT("ue_m16a2"),TEXT("m16a2_dawn_verdict_system"),TEXT("SK_M16_DawnVerdict_Manny"),TEXT("SM_HRX8M_M16_R3_1"),TEXT("A_M16_DV_angled_inspect")},
        {TEXT("m16_astral"),TEXT("ue_m16a2"),TEXT("m16a2_astral_orrery_system"),TEXT("SK_M16_AstralOrrery_Manny"),TEXT("SM_HRX8M_M16_R3_2"),TEXT("A_M16_AO_angled_inspect")}
    };
    int32 Hz=120;
    FParse::Value(*Params,TEXT("SampleHz="),Hz);
    Hz=FMath::Clamp(Hz,24,240);
    const float Step=1.f/Hz;
    int32 Failures=0;
    FString Rows=TEXT("case,t,source,inspect,alpha");
    for(const TCHAR* Key:{TEXT("gun"),TEXT("wrist"),TEXT("palm"),TEXT("tip"),TEXT("elbow"),TEXT("upper")})
        for(const TCHAR* Axis:{TEXT("x"),TEXT("y"),TEXT("z"),TEXT("qx"),TEXT("qy"),TEXT("qz"),TEXT("qw")})
            Rows+=FString::Printf(TEXT(",%s_%s"),Key,Axis);
    Rows+=TEXT("\n");
    for(const auto& Entry:Rifles)
    {
        Pawn->FireReleased();
        Pawn->AimReleased();
        auto Seed=Model->Snapshot();
        Seed.Items.Reset();Seed.ActiveWeaponSlot=6;Seed.ActiveProductionTool.Reset();Seed.DungeonRun={};
        auto Gun=Model->CreateItem(Entry.Definition);
        Gun.Place=1;Gun.Cell=6;Gun.Magazine=12;Gun.VirtualMagazineAmmo=12;
        TSharedPtr<FJsonObject> Data;
        if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Gun.Data),Data)||!Data)Data=MakeShared<FJsonObject>();
        auto Parts=MakeShared<FJsonObject>();
        if(*Entry.Receiver)Parts->SetStringField(TEXT("body"),Entry.Receiver);
        Parts->SetStringField(TEXT("underbarrel"),TEXT("angled_foregrip"));
        Data->SetObjectField(TEXT("gunsmith_parts"),Parts);Data->SetNumberField(TEXT("gunsmith_version"),1);
        Gun.Data.Reset();FJsonSerializer::Serialize(Data.ToSharedRef(),TJsonWriterFactory<>::Create(&Gun.Data));
        Gun.LoadedAmmoType=Model->AmmoDefinitionFor(Gun);
        Seed.AmmoPouch.Add(Gun.LoadedAmmoType,90);Seed.Items.Add(Gun);
        const bool Committed=Model->CommitState(Seed);
        FlushAsyncLoading();
#if WITH_EDITOR
        FAssetCompilingManager::Get().FinishAllCompilation();
#endif
        for(int32 W=0;W<150;++W)StepReal(1.f/60.f);
        auto* Rig=Pawn->AKMViewmodel.Get();
        auto* Anim=Pawn->GunplayAnimation.Get();
        if(!Rig || !Anim){++Failures;continue;}
        FString Grip;
        for(USceneComponent* Child:Rig->GetAttachChildren())
            if(auto* Part=Cast<UStaticMeshComponent>(Child);Part && Part->IsVisible() && !Part->bHiddenInGame
                && Part->GetStaticMesh() && Part->GetStaticMesh()->GetName().StartsWith(TEXT("SM_HRX8M_")))
                Grip=Part->GetStaticMesh()->GetName();
        const FString Host=GetNameSafe(Rig->GetSkeletalMeshAsset());
        const auto Record=[&](float T)
        {
            FMinimalViewInfo View;
            Pawn->CalcCamera(Step,View);
            const FTransform Eye(View.Rotation,View.Location);
            Rows+=FString::Printf(TEXT("%s,%.7f,%.7f,%d,%.6f"),Entry.Label,T,Anim->ActionTime,
                int32(Pawn->GetWeaponState()==EAKMWeaponState::Inspecting),Anim->ActionAlpha);
            for(const TCHAR* Name:{TEXT("WPN_root"),TEXT("hand_l"),TEXT("middle_01_l"),TEXT("middle_03_l"),TEXT("lowerarm_l"),TEXT("upperarm_l")})
            {
                const FTransform X=Rig->GetSocketTransform(FName(Name)).GetRelativeTransform(Eye);
                const FVector V=X.GetLocation();const FQuat Q=X.GetRotation();
                Rows+=FString::Printf(TEXT(",%.6f,%.6f,%.6f,%.9f,%.9f,%.9f,%.9f"),V.X,V.Y,V.Z,Q.X,Q.Y,Q.Z,Q.W);
            }
            Rows+=TEXT("\n");
        };
        Record(0.f);
        Pawn->InspectPressed();
        const float Duration=Pawn->WeaponStateDuration;
        StepReal(Step);Record(Step);
        const FString Clip=GetNameSafe(Anim->ActionClip);
        const bool Active=Committed && Pawn->GetWeaponState()==EAKMWeaponState::Inspecting
            && Pawn->ActiveInventoryWeaponDefinition==Entry.Definition && Host==Entry.Mesh
            && Grip==Entry.Grip && Clip==Entry.Clip && Pawn->HasAngledForegrip();
        UE_LOG(LogTemp,Display,TEXT("INSPECT_GRIP case=%s active=%d mesh=%s grip=%s clip=%s duration=%.4f"),
            Entry.Label,Active,*Host,*Grip,*Clip,Duration);
        if(!Active)++Failures;
        const int32 Count=FMath::CeilToInt((Duration+.25f)*Hz);
        for(int32 K=2;K<=Count;++K){StepReal(Step);Record(K*Step);}
    }
    const bool Saved=FFileHelper::SaveStringToFile(Rows,*(OutDir/TEXT("inspect.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
    if(Pawn->HasActorBegunPlay())Pawn->EndPlay(EEndPlayReason::Quit);
    GI->Shutdown();GEngine->DestroyWorldContext(World);World->DestroyWorld(false);
    GI->RemoveFromRoot();FCommandLine::Set(*Original);
    return Failures||!Saved ? 1 : 0;
}
