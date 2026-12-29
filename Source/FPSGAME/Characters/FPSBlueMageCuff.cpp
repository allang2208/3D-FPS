#include "FPSBlueMageCuff.h"
#include "FPSViewClothJump.h"

#include "Components/SkeletalMeshComponent.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"
#include "Misc/PackageName.h"
#include "UObject/SoftObjectPath.h"

namespace BlueMageSleeve
{
static TAutoConsoleVariable<int32> Mode(TEXT("fps.Outfit.BlueMageCuff"),3,
    TEXT("Local blue mage view sleeves. 0: stock, 1: R1, 2: R2 tailored, 3: R3 traveling folds."),ECVF_Default);
static TAutoConsoleVariable<int32> SoftSleeves(TEXT("fps.Outfit.SoftRobeSleeves"),1,
    TEXT("Local archmage and observatory sleeves. 0: original, 1: tailored cloth."),ECVF_Default);
static const TCHAR* const Wardrobe=TEXT("/Game/Characters/ModularOutfit20260924/Wardrobe20261226/");
static constexpr float Dt=FFPSViewClothJump::Step;
static constexpr int32 Sectors=16;
static constexpr int32 Modes=7;
static const TCHAR* const Layers[]={TEXT("Fabric"),TEXT("Cuff"),TEXT("Lining")};

// Radial displacement is band limited on the way to the GPU. Reconstruct
// directly from the posed radial unit vector, independent of the three UV charts.
struct FProfile
{
    float Weight[Sectors][Modes];
    FProfile()
    {
        for(int32 I=0;I<Sectors;++I)
        {
            Weight[I][0]=1;
            for(int32 J=1;J<=3;++J)
                FMath::SinCos(&Weight[I][2*J],&Weight[I][2*J-1],2.f*UE_PI*float(I*J)/Sectors);
        }
    }
};
static const FProfile Profile;

// SM6 CPD channel, 22 integer bits exactly representable. Low and high
// lanes are signed Q9 values with an offset. A zero channel means inactive.
static float Pair(float Low,float High)
{
    auto Quantize=[](float X){return FMath::Clamp(FMath::RoundToInt(X*512.f)+1024,0,2047);};
    return float(Quantize(Low)+2048*Quantize(High));
}
}

const FFPSRobeCuffStyle& FFPSRobeCuffStyle::Blue()
{
    static const FFPSRobeCuffStyle Cut={FName(TEXT("ue_blue_mage_robe")),TEXT("blue_mage"),TEXT("M_RobeSoft_"),
        TEXT("BlueMageCuffR2/Sleeves/SK_CuffR2_"),TEXT("M_BlueMageCuffR"),1.f,1.f,1.f,1.f,1.f};
    return Cut;
}

const FFPSRobeCuffStyle* FFPSRobeCuffStyle::Find(FName ItemId)
{
    if(ItemId==Blue().Item)return &Blue();
    static const FFPSRobeCuffStyle Cuts[]={
        // Heavy jacquard with a soft fall and a weighted embroidered trim.
        {FName(TEXT("ue_archmage_robe")),TEXT("archmage"),TEXT("M_AM_Soft_"),
            TEXT("SoftRobeViewR1/Sleeves/SK_SoftRobe_AM_"),TEXT("M_SoftRobe_AM_"),1.09f,.91f,.992f,.93f,.88f},
        // Worsted coat and structured border resist rolling and twisting.
        {FName(TEXT("ue_observatory_scholar_robe")),TEXT("observatory_scholar"),TEXT("M_OS_Soft_"),
            TEXT("SoftRobeViewR1/Sleeves/SK_SoftRobe_OS_"),TEXT("M_SoftRobe_OS_"),.77f,1.21f,.975f,.69f,.60f}
    };
    for(const auto& Cut:Cuts)if(ItemId==Cut.Item)return &Cut;
    return nullptr;
}

int32 FFPSRobeCuffStyle::RequestedVersion() const
{
    if(Item==Blue().Item)return FFPSBlueMageCuff::Revision();
    return BlueMageSleeve::SoftSleeves.GetValueOnGameThread()!=0?3:0;
}

int32 FFPSBlueMageCuff::Revision()
{
    return FMath::Clamp(BlueMageSleeve::Mode.GetValueOnGameThread(),0,3);
}

FString FFPSBlueMageCuff::TailoredPath(const FString& Original,const FFPSRobeCuffStyle* Cut)
{
    if(!Cut)Cut=&FFPSRobeCuffStyle::Blue();
    const FString Prefix=FString::Printf(TEXT("%sSleeveR1/Sleeves/%s/SK_WL_%s_"),
        BlueMageSleeve::Wardrobe,Cut->SourceFolder,Cut->SourceFolder);
    if(!Original.StartsWith(Prefix))return Original;
    FString Profile,Asset;
    if(!Original.Mid(Prefix.Len()).Split(TEXT("."),&Profile,&Asset)||Profile.StartsWith(TEXT("Body"))
        ||Asset!=FString::Printf(TEXT("SK_WL_%s_%s"),Cut->SourceFolder,*Profile))return Original;
    const FString Path=FString(BlueMageSleeve::Wardrobe)+Cut->MeshPrefix+Profile;
    return Path+TEXT(".")+FPackageName::GetShortName(Path);
}

void FFPSBlueMageCuff::AddMaterials(TArray<FString>& Paths,int32 Version,const FFPSRobeCuffStyle* Cut)
{
    if(!Cut)Cut=&FFPSRobeCuffStyle::Blue();
    const bool bBlue=Cut->Item==FFPSRobeCuffStyle::Blue().Item;
    const FString Folder=bBlue?FString::Printf(TEXT("BlueMageCuffR%d"),Version):FString(TEXT("SoftRobeViewR1"));
    for(const TCHAR* Layer:BlueMageSleeve::Layers)
    {
        const FString Name=bBlue?FString::Printf(TEXT("%s%d_%s"),Cut->SurfacePrefix,Version,Layer):FString(Cut->SurfacePrefix)+Layer;
        Paths.Add(FString::Printf(TEXT("%s%s/%s.%s"),BlueMageSleeve::Wardrobe,*Folder,*Name,*Name));
    }
}

bool FFPSBlueMageCuff::Bind(USkeletalMeshComponent& Shirt,const TArray<FString>& Paths,const FFPSRobeCuffStyle* Cut)
{
    if(!Cut)Cut=&FFPSRobeCuffStyle::Blue();
    if(Paths.Num()!=3)return false;
    UMaterialInterface* New[3];
    FString Original[3];
    for(int32 I=0;I<3;++I)
    {
        New[I]=Cast<UMaterialInterface>(FSoftObjectPath(Paths[I]).ResolveObject());
        if(!New[I])return false;
        Original[I]=FString(Cut->OriginalPrefix)+BlueMageSleeve::Layers[I];
    }
    // The profile also has repeated padding slots and a separately sewn
    // underlayer. Only replace the three known donor materials as a unit.
    TArray<TPair<int32,int32>,TInlineAllocator<16>> Slots;
    int32 Found=0;
    for(int32 M=0;M<Shirt.GetNumMaterials();++M)
    {
        const auto* Base=Shirt.GetMaterial(M);
        if(!Base)continue;
        const FString Name=Base->GetName();
        for(int32 J=0;J<3;++J)if(Name==Original[J])
        {
            Slots.Emplace(M,J);
            Found|=1<<J;
            break;
        }
    }
    if(Found!=7)return false;
    for(const auto& Slot:Slots)Shirt.SetMaterial(Slot.Key,New[Slot.Value]);
    return true;
}

void FFPSBlueMageCuff::Reset(USkeletalMeshComponent& Shirt)
{
    for(auto& State:Arms)State=FState{};
    FMemory::Memzero(Data);
    FMemory::Memzero(Fold);
    for(auto& Value:Waves)Value=FLinearColor::Transparent;
    Write(Shirt);
}

void FFPSBlueMageCuff::AdvanceDraw(FState& State,float ForceU,float ForceV,float Compression)
{
    using namespace BlueMageSleeve;
    // Strain is driven at the bound edge. The rest of the sleeve follows by
    // coupling adjacent rows, with a free distal end and a pinned proximal row.
    // Sample the previous configuration for all nodes before integrating it.
    State.TwistSpeed+=Dt*(261.f*(State.TurnInput*Style.Torsion-State.Twist)-18.f*State.TwistSpeed);
    State.Twist=FMath::Clamp(State.Twist+Dt*State.TwistSpeed,-1.f,1.f);
    float* Q=State.Draw;
    for(int32 Sector=0;Sector<Segments;++Sector)
    {
        const float* N=Profile.Weight[Sector];
        const float Bend=State.Gather.Y*N[1]+State.Gather.Z*N[2];
        const float Bias=State.Gather.Z*N[1]-State.Gather.Y*N[2];
        const float Load=FMath::Clamp((ForceU*N[1]+ForceV*N[2])/540.f,-1.f,1.f);
        const float Pull=Style.Shortening*FMath::Clamp(0.10f+0.90f*Compression+0.67f*Bend
            -0.23f*Load+0.24f*Bias*State.Twist,0.f,1.14f);
        for(int32 Row=1;Row<Rings;++Row)
        {
            const int32 I=Row*Segments+Sector;
            const int32 Left=Row*Segments+(Sector+Segments-1)%Segments;
            const int32 Right=Row*Segments+(Sector+1)%Segments;
            const bool Edge=Row==Rings-1;
            const float W=float(Row)/(Rings-1);
            const float Around=Q[Left]+Q[Right]-2.f*Q[I];
            const float Along=Q[I-Segments]-Q[I]+(Edge?0.f:Q[I+Segments]-Q[I]);
            const float BiasShear=(Q[Right]-Q[Left])*State.Twist;
            const float Force=(Edge?640.f:125.f)*(W*Pull-Q[I])
                +610.f*Along+219.f*Around+86.f*BiasShear;
            State.DrawSpeed[I]=FMath::Clamp(State.DrawSpeed[I]+Dt*(Force-
                (Edge?19.f:23.f)*State.DrawSpeed[I]),-12.f,12.f);
        }
    }
    for(int32 I=Segments;I<Count;++I)
    {
        // Bound local shortening so no two axial stations can invert.
        const float Old=Q[I];
        const float Near=Q[I-Segments];
        Q[I]=FMath::Clamp(Old+Dt*State.DrawSpeed[I],FMath::Max(0.f,Near-0.18f),
            FMath::Min(Near+0.46f,0.30f*(I/Segments)));
        State.DrawSpeed[I]=(Q[I]-Old)/Dt;
    }
}

void FFPSBlueMageCuff::Step(FState& State,float ForceU,float ForceV,float Compression)
{
    using namespace BlueMageSleeve;
    static_assert(Segments==Sectors);
    constexpr int32 Free=Count-Segments;
    constexpr float Spacing=10.65f/(Rings-1);
    constexpr float Radius[Rings]={4.36f,4.45f,4.59f,4.84f,5.05f};
    constexpr float CosStep=0.92387953f;
    if(bDraped)AdvanceDraw(State,ForceU,ForceV,Compression);
    float Start[Free];
    FMemory::Memcpy(Start,State.Offset+Segments,sizeof(Start));
    float* X=State.Offset;

    for(int32 I=Segments;I<Count;++I)
    {
        const int32 J=I/Segments;
        const float W=J*0.25f;
        const float* Dir=Profile.Weight[I%Segments];
        const float Pressure=Dir[1]*ForceU+Dir[2]*ForceV;
        // A rolled hem carries more inertia. The cloth buckles locally when
        // forced toward the glove instead of translating through the wrist.
        const float Bunch=bDraped?
            FMath::Max(0.f,State.Draw[I]-State.Draw[I-Segments])*(J==4?42.f:178.f):
            Compression*(J==2?46.f:J==3?18.f:0.f)*(1.f+0.32f*Dir[5]);
        const float Drive=Pressure*W*(0.56f+0.44f*W)+Bunch;
        const float Stiffness=bSoft?(265.f-112.f*W)*Style.ReturnRate:335.f-104.f*W;
        X[I]+=Dt*(State.Speed[I]+Dt*(Drive-Stiffness*X[I]));
    }

    // Solve distance constraints on the surface x_i = c_j + (R_j + q_i)n_i.
    // Each generalized coordinate has a single radial DOF. Gradients are
    // projections of the chord onto the two rays. The first ring is pinned.
    float Tension[Free][4]={};
    auto Link=[&](int32 A,int32 B,float CosAngle,float Z,float Compliance,float& Lambda)
    {
        const float Ra=Radius[A/Segments], Rb=Radius[B/Segments];
        const float U=Ra+X[A], V=Rb+X[B];
        const float CurrentZ=bDraped?Z-State.Draw[A]+State.Draw[B]:Z;
        const float L=FMath::Sqrt(U*U+V*V-2.f*CosAngle*U*V+CurrentZ*CurrentZ);
        const float Rest=FMath::Sqrt(Ra*Ra+Rb*Rb-2.f*CosAngle*Ra*Rb+Z*Z);
        const float Ga=(U-V*CosAngle)/L, Gb=(V-U*CosAngle)/L;
        const float Wa=(A/Segments==Rings-1?0.76f:1.f);
        const float Wb=B<Segments?0.f:(B/Segments==Rings-1?0.76f:1.f);
        const float Alpha=Compliance*(bSoft?1.52f*Style.Compliance:1.f)/(Dt*Dt);
        const float D=(Rest-L-Alpha*Lambda)/(Wa*Ga*Ga+Wb*Gb*Gb+Alpha);
        Lambda+=D;
        X[A]+=Wa*Ga*D;
        X[B]+=Wb*Gb*D;
    };
    for(int32 Pass=0;Pass<3;++Pass)
    {
        for(int32 N=0;N<Free;++N)
        {
            const int32 K=Pass==1?Free-1-N:N;
            const int32 I=Segments+K;
            const int32 Next=I+1-((I%Segments)==Segments-1?Segments:0);
            const int32 Prev=I-1+((I%Segments)==0?Segments:0);
            Link(I,Next,CosStep,0.f,I/Segments==Rings-1?0.00023f:0.00039f,Tension[K][0]);
            Link(I,I-Segments,1.f,Spacing,0.00017f,Tension[K][1]);
            Link(I,Next-Segments,CosStep,Spacing,0.00061f,Tension[K][2]);
            Link(I,Prev-Segments,CosStep,Spacing,0.00061f,Tension[K][3]);
            X[I]=FMath::Clamp(X[I],-0.135f,bSoft?1.76f:1.42f);
        }
    }
    for(int32 I=Segments;I<Count;++I)
    {
        X[I]=FMath::Clamp(X[I],-0.135f,bSoft?1.76f:1.42f);
        const float Damping=bSoft?(0.879f+0.015f*(I/Segments))*Style.SpeedRetention:(I/Segments==Rings-1?0.881f:0.847f);
        const float SpeedLimit=bSoft?29.f:21.f;
        State.Speed[I]=FMath::Clamp((X[I]-Start[I-Segments])*(Damping/Dt),-SpeedLimit,SpeedLimit);
    }
}

void FFPSBlueMageCuff::Advance(int32 Side,const FTransform& Elbow,const FVector& Axis,float ArmLength,
    const FVector& Acceleration,float AxialForce,float Delta,float Strength,bool bRestart,const FVector& PalmDirection,
    const FQuat& WristRotation,float JumpWeight)
{
    using namespace BlueMageSleeve;
    auto& Arm=Arms[Side];
    const float Scale=FMath::Clamp(ArmLength/27.3f,0.55f,1.4f);
    const FQuat Rotation=Elbow.GetRotation();
    FVector U=FVector::VectorPlaneProject(Rotation.RotateVector(Arm.Reference),Axis);
    const bool bNew=bRestart||!Arm.bValid||!U.Normalize();
    if(bNew)
    {
        Arm=FState{};
        FVector Other;
        if(bDraped)
        {
            // Choose the meridian in bone space to avoid reseeding the
            // weave from camera orientation when a weapon reappears.
            Rotation.UnrotateVector(Axis).FindBestAxisVectors(Arm.Reference,Other);
            U=Rotation.RotateVector(Arm.Reference);
        }
        else
        {
            Axis.FindBestAxisVectors(U,Other);
            Arm.Reference=Rotation.UnrotateVector(U);
        }
        Arm.bValid=true;
    }
    if(bDraped)
    {
        const FQuat LocalWrist=Rotation.Inverse()*WristRotation;
        if(!bNew&&Delta>UE_SMALL_NUMBER)
        {
            // Use relative axial velocity, cancelling camera and whole-arm turns.
            const FQuat Change=LocalWrist*Arm.LastWrist.Inverse();
            const double Spin=FVector::DotProduct(FVector(Change.X,Change.Y,Change.Z),Rotation.UnrotateVector(Axis));
            const float Rate=float((Change.W<0.?-2.:2.)*Spin/Delta);
            Arm.TurnInput=FMath::Lerp(Arm.TurnInput,FMath::Clamp(-0.093f*Rate,-1.f,1.f),
                1.f-FMath::Exp(-31.f*Delta));
        }
        Arm.LastWrist=LocalWrist;
    }
    const FVector V=FVector::CrossProduct(Axis,U);
    const float ForceU=float(FVector::DotProduct(Acceleration,U));
    const float ForceV=float(FVector::DotProduct(Acceleration,V));
    const float Compression=FMath::Clamp(-AxialForce/150.f,0.f,1.f);
    // Resolve palm flexion in the rotating cloth frame. The palm-facing
    // side gathers, while the opposite side is tensioned by the wrist.
    const float BendU=float(FVector::DotProduct(PalmDirection,U));
    const float BendV=float(FVector::DotProduct(PalmDirection,V));
    const float Bend=FMath::Sqrt(BendU*BendU+BendV*BendV);
    const float Push=FMath::Clamp(0.06f+0.52f*Compression+0.26f*Bend
        +0.00035f*FMath::Sqrt(ForceU*ForceU+ForceV*ForceV),0.f,0.91f);
    const FVector3f Target(Push,BendU,BendV);
    if(bNew)
    {
        Arm.Gather=Target;
        // Initialize near equilibrium on a cut or equipment swap. Do not
        // feed another weapon's history into the motion-vector pass.
        for(int32 I=Segments;I<Count;++I)
        {
            const float W=(I/Segments)*0.25f;
            const float* N=Profile.Weight[I%Segments];
            Arm.Offset[I]=FMath::Clamp((N[1]*ForceU+N[2]*ForceV)*W*W/310.f,-0.12f,0.8f);
            if(bDraped)
            {
                const float Load=FMath::Clamp((ForceU*N[1]+ForceV*N[2])/540.f,-1.f,1.f);
                Arm.Draw[I]=0.8f*W*Style.Shortening*FMath::Clamp(0.1f+0.9f*Push+0.67f*(N[1]*BendU+N[2]*BendV)-0.23f*Load,0.f,1.14f);
            }
        }
    }
    const bool bBlendSteps=bDraped&&JumpWeight>0.f&&!bNew;
    if(!bBlendSteps)Arm.bHavePriorStep=false;
    Arm.Remaining=FMath::Min(Arm.Remaining+Delta,12.f*Dt);
    while(Arm.Remaining>=Dt)
    {
        if(bBlendSteps&&Arm.Remaining-Dt<Dt)
        {
            Arm.PriorOffset.Capture(Arm.Offset);
            Arm.PriorDraw.Capture(Arm.Draw);
            Arm.PriorTwist=Arm.Twist;
            Arm.bHavePriorStep=true;
        }
        if(bSoft)
        {
            // Critically bounded but underdamped: changes of load relax
            // over several simulation steps instead of snapping on release.
            Arm.GatherSpeed+=((Target-Arm.Gather)*362.f-Arm.GatherSpeed*15.8f)*Dt;
            Arm.Gather+=Arm.GatherSpeed*Dt;
        }
        Step(Arm,ForceU,ForceV,bSoft?FMath::Clamp(Arm.Gather.X,0.f,1.f):Compression);
        Arm.Remaining-=Dt;
    }
    // The residual advances even on a render frame with no 120 Hz step.
    // Blend in cloth space before projecting/packing, never feed display
    // values back into the solve or interpolate the animated wrist pose.
    const float* OffsetMid=Arm.Offset+2*Segments;
    const float* OffsetTip=Arm.Offset+4*Segments;
    const float* DrawMid=Arm.Draw+2*Segments;
    const float* DrawTip=Arm.Draw+4*Segments;
    float Twist=Arm.Twist;
    FVisibleRings DisplayOffset,DisplayDraw;
    if(Arm.bHavePriorStep)
    {
        const float PriorWeight=JumpWeight*(1.f-Arm.Remaining/Dt);
        DisplayOffset.Blend(Arm.Offset,Arm.PriorOffset,PriorWeight);
        DisplayDraw.Blend(Arm.Draw,Arm.PriorDraw,PriorWeight);
        Twist=FMath::Lerp(Twist,Arm.PriorTwist,PriorWeight);
        OffsetMid=DisplayOffset.Mid;
        OffsetTip=DisplayOffset.Tip;
        DrawMid=DisplayDraw.Mid;
        DrawTip=DisplayDraw.Tip;
    }
    if(bDraped)
    {
        // Project smooth shortening into a constant and a directional mode.
        // Wave holds mid-body travel, the existing alpha lanes hold hem travel.
        FLinearColor Sample(0,0,0,Twist*Strength);
        for(int32 M=0;M<3;++M)
        {
            float Mid=0.f,Tip=0.f;
            for(int32 I=0;I<Segments;++I)
            {
                const float Basis=Profile.Weight[I][M];
                Mid+=Basis*DrawMid[I];
                Tip+=Basis*DrawTip[I];
            }
            const float Factor=(M?2.f:1.f)*Strength/Segments;
            Sample.Component(M)=Mid*Factor;
            const int32 K=4*M+Side;
            Fold[K+2]=bNew?Tip*Factor:Fold[K];
            Fold[K]=Tip*Factor;
        }
        Waves[Side+2]=bNew?Sample:Waves[Side];
        Waves[Side]=Sample;
    }
    else if(bSoft)
    {
        // Reuse the unused alpha lanes in the lag, anchor and axis MIDs.
        // Advance history once per presented frame, never once per substep.
        for(int32 J=0;J<3;++J)
        {
            const int32 K=4*J+Side;
            const float Value=FMath::Clamp(Arm.Gather[J],J==0?0.f:-1.f,1.f)*Strength;
            Fold[K+2]=bNew?Value:Fold[K];
            Fold[K]=Value;
        }
    }

    const int32 Base=Side*8;
    auto Previous=[&]()
    {
        FMemory::Memcpy(Data+Base+16,Data+Base,8*sizeof(float));
        Data[34+Side]=Data[32+Side];
    };
    if(!bNew)Previous();
    for(int32 M=0;M<Modes;++M)
    {
        float Mid=0.f,Tip=0.f;
        for(int32 I=0;I<Segments;++I)
        {
            Mid+=Profile.Weight[I][M]*OffsetMid[I];
            Tip+=Profile.Weight[I][M]*OffsetTip[I];
        }
        const float Factor=(M?2.f:1.f)*Scale*Strength/Segments;
        Data[Base+M]=Pair(Mid*Factor,Tip*Factor);
    }
    Data[Base+7]=Pair(float(U.X),float(U.Y));
    Data[32+Side]=Pair(float(U.Z),Scale);
    if(bNew)Previous();
}

void FFPSBlueMageCuff::Write(USkeletalMeshComponent& Shirt)
{
    if(FMemory::Memcmp(Data,Sent,sizeof(Data))==0)return;
    Shirt.SetCustomPrimitiveDataFloatArray(0,MakeArrayView(Data));
    FMemory::Memcpy(Sent,Data,sizeof(Data));
}
