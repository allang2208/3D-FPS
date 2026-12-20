// Explicit, read-only headless study. No gameplay tick, actor spawn, map change or package save.
#if WITH_EDITOR
#include "ASH12SupportArm.h"
#include "ASH12Oden.h"
#include "GripPoseLayer.h"
#include "Animation/AnimSequence.h"
#include "Animation/IAnimationSequenceCompiler.h"
#include "Engine/SkeletalMesh.h"
#include "HAL/IConsoleManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

namespace ASH12SupportStudy
{
static void Run()
{
    if (!IsRunningCommandlet()) return;
    const FString Folder = FPaths::ProjectDir()/TEXT("Work/ASH12_Oden_Game_20261218/SupportR2");
    const TCHAR* Bodies[]={ASH12Eclipse::FactoryMeshPath,ASH12Eclipse::MeshPath,ASH12Eclipse::RosePath};
    const TCHAR* Families[]={TEXT("OT"),TEXT("EX"),TEXT("RL")};
    const TCHAR* Grips[]={TEXT("base"),TEXT("angled"),TEXT("vertical"),TEXT("tactical_vertical"),TEXT("canted"),TEXT("prism")};
    TArray<FString> Keys;
    if(!FFileHelper::LoadFileToStringArray(Keys,*(Folder/TEXT("keys.txt"))))return;
    for(int32 Variant=0; Variant<3; ++Variant)
    {
        USkeletalMesh* Mesh=LoadObject<USkeletalMesh>(nullptr,Bodies[Variant]);
        if(!Mesh)return;
        FASH12SupportArm Arm;
        Arm.Cache(*Mesh);
        if(Arm.Body!=Variant)return;
        const FReferenceSkeleton& Ref=Mesh->GetRefSkeleton();
        auto Sequence=[&](const TCHAR* Key){
            UAnimSequence* Anim=LoadObject<UAnimSequence>(nullptr,*ASH12Oden::Path(Families[Variant],Key));
            if(Anim)
            {
                UAnimSequence* Wait[]={Anim};
                UE::Anim::IAnimSequenceCompilingManager::FinishCompilation(Wait);
            }
            return Anim;
        };
        UAnimSequence* Idle=Sequence(TEXT("idle"));
        UAnimSequence* Refs[]={nullptr,Sequence(TEXT("ref_angled")),Sequence(TEXT("ref_vertical")),
            Sequence(TEXT("ref_vertical")),Sequence(TEXT("ref_canted")),Sequence(TEXT("ref_prism"))};
        if(!Idle)return;

        auto Sample=[&](UAnimSequence* Seq,double At,TArray<FTransform>& Pose)
        {
            Pose=Ref.GetRefBonePose();
            const FAnimExtractContext Clock(At,false);
            for(int32 J=0; J<Pose.Num(); ++J)
                Seq->GetBoneTransform(Pose[J],FSkeletonPoseBoneIndex(J),Clock,false);
        };
        auto Component=[&](TArray<FTransform>& Pose)
        {
            for(int32 J=0; J<Pose.Num(); ++J)
                if(int32 Parent=Ref.GetParentIndex(J);Parent!=INDEX_NONE) Pose[J]*=Pose[Parent];
        };
        FString Index;
        TUniquePtr<FArchive> Out(IFileManager::Get().CreateFileWriter(*(Folder/(FString(Families[Variant])+TEXT(".bin")))));
        if(!Out)return;
        TArray<FTransform> Source,Pose,Extra;
        auto Write=[&](const FTransform& Transform)
        {
            const FVector P=Transform.GetLocation();
            const FQuat Q=Transform.GetRotation();
            float Track[]={float(P.X),float(P.Y),float(P.Z),float(Q.X),float(Q.Y),float(Q.Z),float(Q.W)};
            Out->Serialize(Track,sizeof(Track));
        };
        const FTransform Camera(FRotator(0.,90.,0.));
        TArray<FString> Takes=Keys;
        // Explicit blended poses (in addition to the native sequence samples).
        for(const auto& Name:{TEXT("idle+ads_in"),TEXT("walk_loop+sprint_in"),
            TEXT("sprint_loop+super_sprint_loop"),TEXT("super_sprint_loop+super_sprint_out"),
            TEXT("super_sprint_out+idle"),TEXT("reload_empty+idle"),TEXT("inspect+idle")})
            Takes.Emplace(Name);
        for(const FString& Key : Takes)
        {
            FString From,To;
            const bool bBlend=Key.Split(TEXT("+"),&From,&To);
            UAnimSequence* Next=bBlend ? Sequence(*To) : nullptr;
            if(bBlend&&!Next)return;
            UAnimSequence* Clip=Sequence(bBlend ? *From : *Key);
            if(!Clip)return;
            const bool bMayRelease=Key.Contains(TEXT("super_sprint")) || Key.StartsWith(TEXT("inspect"));
            const bool bSprint=Key.Contains(TEXT("sprint"));
            const int32 N=bBlend ? 37 : 1+FMath::RoundToInt(Clip->GetPlayLength()*120.);
            Index+=FString::Printf(TEXT("%s %d\n"),*Key,N);
            FGripPoseLayer Layers[6];
            for(int32 Frame=0;Frame<N;++Frame)
            {
                const double Step=Frame/120.;
                const double Start=bBlend ? FMath::Max(0.,double(Clip->GetPlayLength())-.3) : 0.;
                Sample(Clip,FMath::Min(Step+Start,double(Clip->GetPlayLength())),Source);
                if(Next)
                {
                    Sample(Next,FMath::Min(Step,double(Next->GetPlayLength())),Extra);
                    const float Alpha=FMath::SmoothStep(0.f,36.f,float(Frame));
                    for(int32 I=0;I<Source.Num();++I)
                        Source[I].BlendWith(Extra[I],Alpha);
                }
                for(int32 K=0;K<6;++K)
                {
                    Pose=Source;
                    if(K && Key!=TEXT("inspect"))
                    {
                        if(!Refs[K])return;
                        Layers[K].Apply(Ref,Mesh,Idle,Refs[K],Pose,1.f/120.f,
                            bSprint?EGripApproachMode::MW19Sprint:EGripApproachMode::MW19Action);
                    }
                    Component(Pose);
                    for(int32 I=0; I<FASH12SupportArm::FirstFinger; ++I) Write(Pose[Arm.Index[I]]);
                    Write(Pose[Arm.Index[FASH12SupportArm::Upper1]]);
                    Write(Pose[Arm.Index[FASH12SupportArm::Upper2]]);
                    // The old grip layer above is only the before measurement.
                    // The live Oden branch takes the post-blend unmounted pose.
                    Pose=Source;
                    Component(Pose);
                    Extra=Pose;
                    const auto Grip=static_cast<FASH12SupportArm::EGrip>(K);
                    FASH12SupportArm::FRelease Release{bMayRelease};
                    if(Key.StartsWith(TEXT("melee_"))) Release=FASH12SupportArm::StrikeTravel(Step,1.);
                    if(Key.StartsWith(TEXT("inspect"))) Release=FASH12SupportArm::InspectTravel(Step+Start,1.);
                    Arm.Solve(Pose,Camera,.85,Grip,false,Release);
                    for(int32 I=0;I<FASH12SupportArm::Count;++I) Write(Pose[Arm.Index[I]]);
                    // Wider field, forward motion, roll and the thick sleeve envelope.
                    Arm.Solve(Extra,FTransform(FRotator(4.,94.,-6.),FVector(6.,2.,3.)),1.08,Grip,true,Release);
                    for(int32 I : {0,1,2,3,4,5,25,26})Write(Extra[Arm.Index[I]]);
                }
            }
        }
        if(!Out->Close())return;
        FFileHelper::SaveStringToFile(Index,*(Folder/(FString(Families[Variant])+TEXT(".txt"))),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
        UE_LOG(LogTemp,Display,TEXT("ODEN_EVALUATED %s %d clips %s ... %s"),Families[Variant],Keys.Num(),Grips[0],Grips[5]);
    }
    UE_LOG(LogTemp,Display,TEXT("ODEN_STUDY_DONE"));
}
static FAutoConsoleCommand Command(TEXT("fps.ASH12SupportStudy"),TEXT("Explicit commandlet-only support arm capture."),FConsoleCommandDelegate::CreateStatic(&Run));
}
#endif
