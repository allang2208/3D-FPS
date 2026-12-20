// Temporary editor-only geometry reader. Compile from Development for the offline study only.
#if WITH_EDITOR
#include "../FPSGAMECharacter.h"
#include "../Weapons/WeaponPresentationMaterials.h"
#include "../Weapons/AKMBodyExterior.h"
#include "../Weapons/M4FrostArcane.h"
#include "../Weapons/HK416SilentHunter.h"
#include "../Weapons/M16DawnVerdict.h"
#include "../Weapons/A762EMRail.h"
#include "../Weapons/QBZ191Obsidian.h"
#include "../Weapons/ASH12Eclipse.h"
#include "../Weapons/ASH12Oden.h"
#include "../Weapons/ASH12SupportArm.h"
#include "../Weapons/M4A1MW19Assets.h"
#include "../Weapons/AKMMW19Assets.h"
#include "../Weapons/M16MW19.h"
#include "../Weapons/Saiga12KWeaponAssets.h"
#include "../Weapons/GripPoseLayer.h"
#include "../Weapons/WeaponGripProfile.h"
#include "Animation/AnimSequence.h"
#include "Animation/IAnimationSequenceCompiler.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "StaticMeshResources.h"
#include "Rendering/SkinWeightVertexBuffer.h"
#include "AssetCompilingManager.h"
#include "Misc/FileHelper.h"
#include "HAL/IConsoleManager.h"
#include "Serialization/MemoryWriter.h"
namespace Resonance20261220 {
using FPose=TArray<FTransform>;
static FString Output(){return FPaths::ProjectDir()/TEXT("Work/ResonancePose_20261220");}
static UAnimSequence* Sequence(const FString& Path)
{
    UAnimSequence* Seq=Path==TEXT("-")?nullptr:LoadObject<UAnimSequence>(nullptr,*Path,nullptr,LOAD_NoWarn);
    if(Seq){UAnimSequence* Wait[]={Seq};UE::Anim::IAnimSequenceCompilingManager::FinishCompilation(Wait);}
    return Seq;
}
static FPose Sample(const FReferenceSkeleton& Ref,UAnimSequence* Seq,const FWeaponGripClip* Clip=nullptr)
{
    FPose P=Ref.GetRefBonePose();
    const auto& S=Seq->GetSkeleton()->GetReferenceSkeleton();
    for(int32 I=0;I<P.Num();I++)
    {
        FName B=Ref.GetBoneName(I);
        int32 K=S.FindBoneIndex(B);
        if(K>=0)Seq->GetBoneTransform(P[I],FSkeletonPoseBoneIndex(K),FAnimExtractContext(0.,false),false);
        if(Clip)Clip->ApplyLocal(B,0.f,P[I]);
    }
    return P;
}
static FPose WorldPose(const FReferenceSkeleton& Ref,FPose P)
{
    for (int32 J=0;J<P.Num();J++)if(int32 K=Ref.GetParentIndex(J);K>=0)P[J]*=P[K];
    return P;
}
static void Save(const FString& File,TArray<FVector3f>& V,TArray<uint32>& F,const FTransform& Frame)
{
    TArray<uint8> Data;FMemoryWriter Out(Data);
    int32 N=V.Num(),T=F.Num();Out<<N<<T;
    for(FVector3f& A:V)A=FVector3f(Frame.InverseTransformPositionNoScale(FVector(A))*10.);
    Out.Serialize(V.GetData(),V.Num()*sizeof(FVector3f));Out.Serialize(F.GetData(),F.Num()*sizeof(uint32));Out.Close();
    FFileHelper::SaveArrayToFile(Data,*File);
}
static void Surface(const FString& File,USkeletalMeshComponent* Comp,USkeletalMesh* M,const FReferenceSkeleton& Host,const FPose& P,const FTransform& Frame,bool Body)
{
    if(!M||!M->GetResourceForRendering())return;
    const auto& L=M->GetResourceForRendering()->LODRenderData[0];
    auto* W=Comp->GetSkinWeightBuffer(0);
    if(!W)return;
    const auto& S=M->GetRefSkeleton();TArray<FMatrix44f> Mats;FPose Global;
    for(int32 J=0;J<S.GetNum();J++)
    {
        const int32 K=Host.FindBoneIndex(S.GetBoneName(J));
        const int32 Parent=S.GetParentIndex(J);
        const FTransform Q=K>=0?P[K]:Parent>=0?S.GetRefBonePose()[J]*Global[Parent]:S.GetRefBonePose()[J];
        Global.Add(Q);
        Mats.Add(M->GetRefBasesInvMatrix()[J]*FMatrix44f(Q.ToMatrixWithScale()));
    }
    TArray<FVector3f> V;TArray<uint32> F;
    V.SetNumZeroed(L.GetNumVertices());
    auto* IB=L.MultiSizeIndexContainer.GetIndexBuffer();
    for(const auto& Section:L.RenderSections)
    {
        int32 MI=Section.MaterialIndex;
        if(Section.bDisabled||!M->GetMaterials().IsValidIndex(MI))continue;
        if(Body&&(WeaponPresentationMaterials::IsArmSection(M->GetMaterials()[MI])||!Comp->IsMaterialSectionShown(MI,0)))continue;
        for(uint32 J=0;J<Section.NumTriangles*3;++J)F.Add(IB->Get(Section.BaseIndex+J));
        for(uint32 J=Section.BaseVertexIndex; J<Section.BaseVertexIndex+Section.NumVertices; ++J)
        {
            FVector3f X(0.f);float Total=0.f;
            const FVector3f Bind=L.StaticVertexBuffers.PositionVertexBuffer.VertexPosition(J);
            for(uint32 T=0;T<W->GetMaxBoneInfluences();T++)
            {
                const float Weight=float(W->GetBoneWeight(J,T))/65535.f;
                if(Weight<=0)continue;
                const uint32 Ix=W->GetBoneIndex(J,T);
                if(!Section.BoneMap.IsValidIndex(Ix))continue;
                X+=FVector3f(Mats[Section.BoneMap[Ix]].TransformPosition(Bind))*Weight;Total+=Weight;
            }
            if(Total>0.f) V[J]=X/Total;
        }
    }
    Save(File,V,F,Frame);
}
static void Rigid(const FString& File,UStaticMeshComponent* C,const FTransform& Transform,const FTransform& Frame)
{
    const auto& L=C->GetStaticMesh()->GetRenderData()->LODResources[0];
    const auto& VB=L.VertexBuffers.PositionVertexBuffer;
    TArray<FVector3f> V;TArray<uint32> F;
    for(uint32 J=0;J<VB.GetNumVertices();J++)V.Add(FVector3f(Transform.TransformPosition(FVector(VB.VertexPosition(J)))));
    L.IndexBuffer.GetCopy(F);Save(File,V,F,Frame);
}
static void Run(){
    if(!IsRunningCommandlet())return;
    TArray<FString> Cases,Config;
    FFileHelper::LoadFileToStringArray(Cases,*(Output()/TEXT("cases.txt")));
    FFileHelper::LoadFileToStringArray(Config,*(Output()/TEXT("hands.txt")));
    UWorld* World=UWorld::CreateWorld(EWorldType::EditorPreview,false);
    if(!World)return;
    for(auto& Row:Cases){
        TArray<FString> A;Row.ParseIntoArray(A,TEXT("|"),false);
        if(A.Num()!=5)continue;
        FString D=A[0],Opt=A[1],Id=A[2],Dir=Output()/Id;
        if(FPaths::FileExists(Dir/TEXT("done.txt")))continue;
        IFileManager::Get().MakeDirectory(*Dir,true);
        UE_LOG(LogTemp,Display,TEXT("RS_START %s"),*Id);
        FActorSpawnParameters Spawn;Spawn.ObjectFlags=RF_Transient;Spawn.bTemporaryEditorActor=true;
        Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        auto* R=World->SpawnActor<AFPSGAMECharacter>(FVector::ZeroVector,FRotator::ZeroRotator,Spawn);
        if(!R)continue;
        R->SetActorTickEnabled(false);R->SetActorEnableCollision(false);
        R->ActiveInventoryWeaponDefinition=D;
        R->bUseM4Infima=D==TEXT("ue_m4a1")||D==TEXT("ue_hk416");
        R->bUseQBZ191=D==TEXT("ue_qbz191");R->bUseASH12=D==TEXT("ue_ash12");R->bUseM16=D==TEXT("ue_m16a2");
        R->bUseM1911=false;R->bUseDanWesson715=D==TEXT("ue_rsh12");R->InitializeWeaponVisuals(true);
        auto* Mesh=R->AKMViewmodel.Get();if(!Mesh||!Mesh->GetSkeletalMeshAsset()){R->Destroy();continue;}
        Mesh->SetRelativeTransform(FTransform::Identity);Mesh->SetVisibility(true,false);
        TMap<FString,FString> Parts;Parts.Add(TEXT("body"),Opt);Parts.Add(TEXT("underbarrel"),TEXT("angled_foregrip"));
        if(D==TEXT("ue_akm"))AKMBodyExterior::Apply(Mesh,Opt);
        if(D==TEXT("ue_a762"))A762EMRail::Apply(Mesh,Opt);
        if(D==TEXT("ue_m4a1"))M4FrostArcane::Apply(Mesh,Opt);
        if(R->IsHK416Weapon())HK416SilentHunter::Apply(Mesh,Opt);
        if(R->bUseM16)M16DawnVerdict::Apply(Mesh,Opt);
        if(R->bUseQBZ191)QBZ191Obsidian::Apply(Mesh,Parts);
        if(R->bUseASH12)ASH12Eclipse::Apply(Mesh,Parts);
        R->bInventoryWeaponReady=true;
        R->SetGunsmithHandstop(TEXT("angled_foregrip"));
        auto* Asset=Mesh->GetSkeletalMeshAsset();const auto& Ref=Asset->GetRefSkeleton();
        const auto* Property=FindFProperty<FObjectPropertyBase>(R->GetClass(),TEXT("AngledForegrip"));
        auto* G=Property?Cast<UStaticMeshComponent>(Property->GetObjectPropertyValue_InContainer(R)):nullptr;
        if(!G||!G->GetStaticMesh()){UE_LOG(LogTemp,Warning,TEXT("RS_NOGRIP %s"),*Id);R->Destroy();continue;}
        auto* Profile=LoadObject<UWeaponGripProfile>(nullptr,*A[3],nullptr,LOAD_NoWarn);
        FString Log=Asset->GetPathName()+TEXT("\n")+G->GetStaticMesh()->GetPathName()+TEXT("\n")+G->GetAttachSocketName().ToString()+TEXT("\n");
        TMap<FString,FPose> Poses;
        auto Store=[&](const FString& Label,UAnimSequence* Seq,const FWeaponGripClip* Layer=nullptr){
            if(!Seq)return;
            Log+=Label+TEXT(" ")+Seq->GetPathName()+TEXT("\n");
            Poses.Add(Label,WorldPose(Ref,Sample(Ref,Seq,Layer)));
        };
        if(Profile){
            Log+=Profile->GetPathName()+TEXT("\n");
            const FWeaponGripClip* Idle=nullptr;
            const FWeaponGripClip* Aim=nullptr;
            for(const auto& C:Profile->Clips){
                if(!C.Playback())continue;
                const FString N=C.Base->GetName().ToLower();
                Log+=N+TEXT(" ");
                if(N.Contains(TEXT("idle"))&&!N.Contains(TEXT("aim"))&&!N.Contains(TEXT("ads"))&&(!Idle||N.EndsWith(TEXT("_idle"))))Idle=&C;
                if(N.EndsWith(TEXT("_aim"))||N.EndsWith(TEXT("_ads"))||N.EndsWith(TEXT("_aim_idle")))Aim=&C;
            }
            Log+=TEXT("\n");
            if(Idle)Store(TEXT("prior"),Sequence(Idle->Playback()->GetPathName()),Idle->Retained?nullptr:Idle);
            if(Aim)Store(TEXT("prior_ads"),Sequence(Aim->Playback()->GetPathName()),Aim->Retained?nullptr:Aim);
        }
        Store(TEXT("first"),Sequence(A[4]));
        if(D==TEXT("ue_m4a1"))Store(TEXT("four"),Sequence(TEXT("/Game/Weapons/M4AngledForegrip/A_M4_Foregrip_idle")));
        if(Opt==TEXT("black_falcon_chassis")){
            auto* BF=LoadObject<UWeaponGripProfile>(nullptr,TEXT("/Game/Weapons/AKMBlackFalcon/R5/GripProfiles/DA_BF_angled"));
            if(BF)if(auto* I=BF->FindAction(TEXT("idle")))Store(TEXT("bf"),Sequence(I->Playback()->GetPathName()),I->Retained?nullptr:I);
        }
        if(R->bUseM16||R->IsSaiga12KWeapon()){
            auto Clip=[&](const TCHAR* Name){return Sequence(R->bUseM16?M16MW19::Path(M16MW19::Group(Parts),Name):Saiga12KWeaponAssets::AnimationPath(Name,TEXT("angled")));};
            Store(TEXT("now"),Clip(TEXT("idle")));Store(TEXT("ads"),Clip(TEXT("aim_idle")));
        }else if(R->UsesMW19RifleMotion()){
            const bool AK=R->UsesMW19AKMMotion();
            const TCHAR* Odin=ASH12Oden::Family(Mesh);
            auto Clip=[&](const TCHAR* Name){return Sequence(R->bUseASH12?ASH12Oden::Path(Odin,Name):AK?AKMMW19Assets::AnimationPath(D,Name):M4A1MW19Assets::AnimationPath(D,Name));};
            auto* Idle=Clip(TEXT("idle"));auto* Aim=Clip(TEXT("aim_idle"));
            auto* Family=Sequence(R->bUseASH12?ASH12Oden::Path(Odin,TEXT("ref_angled")):AK?AKMMW19Assets::GripRefPath(D,TEXT("angled")):M4A1MW19Assets::GripRefPath(D,TEXT("angled")));
            Store(TEXT("reference"),Family);
            if(Idle&&Family)for(int32 J=0;J<2;J++){
                auto* ClipSeq=J?Aim:Idle;if(!ClipSeq)continue;
                auto L=Sample(Ref,ClipSeq);FPose CSP;
                if(R->bUseASH12){
                    FASH12SupportArm Arm;Arm.Cache(*Asset);CSP=WorldPose(Ref,L);
                    Arm.Solve(CSP,FTransform(FRotator(0.,90.,0.)),.85,FASH12SupportArm::Angled,false,{});
                }else{
                    FGripPoseLayer Solver;
                    float Alpha=Solver.Apply(Ref,Asset,Idle,Family,L,1.f/60.f,EGripApproachMode::MW19Action);
                    Log+=FString::Printf(TEXT("layer %d %.7f\n"),J,Alpha);
                    CSP=WorldPose(Ref,L);
                }
                Poses.Add(J?TEXT("ads"):TEXT("now"),CSP);
            }
        }else if(Poses.Contains(TEXT("prior"))){
            auto Copy=Poses.FindChecked(TEXT("prior"));Poses.Add(TEXT("now"),Copy);
            if(Poses.Contains(TEXT("prior_ads"))){Copy=Poses.FindChecked(TEXT("prior_ads"));Poses.Add(TEXT("ads"),Copy);}
        }
        USkeletalMesh* Skin=nullptr;USkeletalMesh* Gloves=nullptr;
        for(auto& Cfg:Config){
            TArray<FString> Values;Cfg.ParseIntoArray(Values,TEXT("|"),false);
            if(Values.Num()!=3||Values[0]!=Asset->GetPathName())continue;
            Skin=LoadObject<USkeletalMesh>(nullptr,*Values[1],nullptr,LOAD_NoWarn);
            Gloves=LoadObject<USkeletalMesh>(nullptr,*Values[2],nullptr,LOAD_NoWarn);
            Log+=Values[1]+TEXT("\n")+Values[2]+TEXT("\n");
            break;
        }
        FAssetCompilingManager::Get().FinishAllCompilation();
        USkeletalMeshComponent* S=NewObject<USkeletalMeshComponent>(R);if(Skin)S->SetSkeletalMesh(Skin);
        USkeletalMeshComponent* H=NewObject<USkeletalMeshComponent>(R);if(Gloves)H->SetSkeletalMesh(Gloves);
        const int32 Bone=Ref.FindBoneIndex(G->GetAttachSocketName());
        int32 Root=Ref.FindBoneIndex(TEXT("WPN_root"));
        if(Root<0)Root=FMath::Max(0,Bone);
        for(auto& It:Poses){
            const FString File=Dir/It.Key;
            const auto& P=It.Value;
            auto Frame=P[Root];Frame.SetScale3D(FVector::OneVector);
            if(It.Key==TEXT("now")){
                Rigid(Dir/TEXT("grip.bin"),G,Bone>=0?G->GetRelativeTransform()*P[Bone]:G->GetRelativeTransform(),Frame);
                Surface(Dir/TEXT("body.bin"),Mesh,Asset,Ref,P,Frame,true);
            }
            if(Skin)Surface(File+TEXT(".skin"),S,Skin,Ref,P,Frame,false);
            if(Gloves)Surface(File+TEXT(".gloves"),H,Gloves,Ref,P,Frame,false);
            FString Joints;
            for(int32 J=0;J<P.Num();J++){
                const auto T=P[J].GetRelativeTransform(Frame);
                const auto V=T.GetLocation()*10.;
                const auto Q=T.GetRotation();
                const auto Scale=T.GetScale3D();
                Joints+=FString::Printf(TEXT("%s %.8f %.8f %.8f %.9f %.9f %.9f %.9f %.7f %.7f %.7f\n"),*Ref.GetBoneName(J).ToString(),V.X,V.Y,V.Z,Q.X,Q.Y,Q.Z,Q.W,Scale.X,Scale.Y,Scale.Z);
            }
            FFileHelper::SaveStringToFile(Joints,*(File+TEXT(".pose")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
        }
        bool OK=Skin&&Gloves&&Poses.Contains(TEXT("now"));
        FFileHelper::SaveStringToFile(Log,*(Dir/(OK?TEXT("done.txt"):TEXT("partial.txt"))),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
        UE_LOG(LogTemp,Display,TEXT("RS_READ %s poses=%d skin=%d gloves=%d OK=%d"),*Id,Poses.Num(),Skin!=nullptr,Gloves!=nullptr,OK);
        R->Destroy();
    }
    World->DestroyWorld(false);
    UE_LOG(LogTemp,Display,TEXT("RS_COMPLETE"));
}
static FAutoConsoleCommand ReadCommand(TEXT("fps.ResonanceStudy20261220"),TEXT("Offline grip posture extraction"),FConsoleCommandDelegate::CreateStatic(&Run));
}
#endif
