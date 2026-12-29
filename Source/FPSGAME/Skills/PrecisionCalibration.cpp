#include "IlluminationMarkComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../UI/StatusEffectsComponent.h"
#include "Blueprint/SlateBlueprintLibrary.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Rendering/DrawElements.h"
#include "Framework/Application/SlateApplication.h"
#include "Rendering/SlateRenderer.h"
#include "Styling/CoreStyle.h"

namespace VectorLockView
{
    constexpr double Duration=10.;
    constexpr double Contract=.305;
    constexpr int32 Limit=24;

    // One white-brush batch for all lock marks. Mirrored, mitred ribbons have
    // continuous coverage around the bevel, including the orange falloff.
    struct FSignalFrame
    {
        const FGeometry& Geometry;
        TArray<FSlateVertex> Verts;
        TArray<SlateIndex> Indices;
        explicit FSignalFrame(const FGeometry& In):Geometry(In) {}

        void Strip(const FVector2f& Origin,const FVector2f& Sign,float R,float Length,
                   float S,float Glow,float Heat,float Alpha,bool Echo)
        {
            const float Cut=FMath::Min(Length*.36f,3.25f*S);
            const float Half=Echo?.42f:.83f;
            const float Extent=Echo?1.26f:3.7f+3.3f*Glow;
            const float Widths[]={-Extent,-1.82f,-Half,0.f,Half,1.82f,Extent};
            const FLinearColor Clear(1.f,.09f,.001f,0.f);
            const FLinearColor Rim(.16f+.62f*Glow,.027f+.088f*Glow,.004f,.52f);
            const FLinearColor Orange(1.f,.139f+.115f*Glow,.003f,.98f);
            const FLinearColor Hot(1.f,.29f+.50f*Heat,.030f+.34f*Heat,1.f);
            const FLinearColor Colors[]={Clear,Rim,Orange,Hot,Orange,Rim,Clear};
            // Each tip fans out into a soft tail, keeping the target center open.
            const int32 Base=Verts.Num();
            const int32 Rows=Echo?3:7;
            for(int32 I=0;I<4;++I)
            {
                for(int32 J=0;J<Rows;++J)
                {
                    const int32 K=Echo?J*3:J;
                    const float D=Widths[K]*S;
                    const float Along=I==0||I==3 ? R-Length : R-Cut+.414214f*D;
                    const FVector2f Point=I<2?FVector2f(Along,R+D):FVector2f(R+D,Along);
                    auto Color=Colors[K];
                    Color.A*=Alpha*((I==0||I==3)?.64f:1.f);
                    Verts.Add(FSlateVertex::Make<ESlateVertexRounding::Disabled>(
                        Geometry.GetAccumulatedRenderTransform(),Origin+Sign*Point,FVector2f(.5f),Color.ToFColor(true)));
                    if(I && J)
                    {
                        const int32 X=Base+I*Rows+J;
                        Indices.Append({SlateIndex(X-Rows-1),SlateIndex(X-Rows),SlateIndex(X-1),
                            SlateIndex(X-1),SlateIndex(X-Rows),SlateIndex(X)});
                    }
                }
            }
        }

        void Draw(FVector2f Center,float Envelope,float S,int32 Step,float Age,float Phase)
        {
            const bool Locked=Step==3;
            // The physical stop on the third cue falls 127 ms after acquisition.
            const float Settle=FMath::SmoothStep(0.f,Locked?.13f:.165f,Age);
            const float Fade=Locked?1.f-FMath::SmoothStep(.136f,float(Contract),Age):1.f;
            const float Impact=Locked?1.f-FMath::SmoothStep(0.f,.112f,FMath::Abs(Age-.127f)):0.f;
            const float Hit=1.f-FMath::SmoothStep(.018f,.245f,Age);
            const float Beat=.5f+.5f*FMath::Cos(Phase);
            const float Glow=FMath::Clamp(.11f+.23f*Beat+.62f*Hit+.81f*Impact,0.f,1.f);
            const float Alpha=(Step==1?.82f:.96f)*Fade;
            const float Start=Step==1?1.13f:(Locked?.77f:1.f);
            const float End=Step==1?1.f:(Locked?.29f:.77f);
            const float R=FMath::Max(10.f*S,Envelope*FMath::Lerp(Start,End,Settle));
            const float Arm=FMath::Clamp(.36f*R,6.f*S,23.f*S);
            const float Wave=FMath::Clamp(Age/(Locked?.303f:.345f),0.f,1.f);
            const float Echo=FMath::Sin(UE_PI*Wave)*(.42f+.24f*Impact);
            for(float H:{-1.f,1.f})for(float V:{-1.f,1.f})
            {
                const FVector2f Sign(H,V);
                if(Echo>.012f)
                {
                    const float Outer=Envelope*Start+(3.f+13.f*Wave)*S;
                    Strip(Center,Sign,Outer,Arm*.77f,S,Glow,.16f,Echo,true);
                }
                Strip(Center,Sign,R,Arm,S,Glow,Glow*Glow,Alpha,false);
            }
            // Three slanted charge notches above the frame. No lines cross the reticle.
            for(int32 N=0;N<3;++N)
            {
                const FVector2f P=Center+FVector2f((N-1)*5.3f*S,-R-2.f*S);
                const int32 B=Verts.Num();
                const bool Lit=N<Step;
                for(float Y:{-1.f,0.f,1.f})
                {
                    const FLinearColor C=Lit?FLinearColor(1.f,.31f+Glow*.31f,.04f,Alpha*(1.f-FMath::Abs(Y)))
                        :FLinearColor(.39f,.16f,.053f,.64f*Alpha*(1.f-FMath::Abs(Y)));
                    for(float X:{-1.f,1.f})
                        Verts.Add(FSlateVertex::Make<ESlateVertexRounding::Disabled>(Geometry.GetAccumulatedRenderTransform(),
                            P+FVector2f(1.83f*X-.67f*Y,2.09f*Y)*S,FVector2f(.5f),C.ToFColor(true)));
                }
                for(int32 J:{B,B+2})
                    Indices.Append({SlateIndex(J),SlateIndex(J+1),SlateIndex(J+2),SlateIndex(J+2),SlateIndex(J+1),SlateIndex(J+3)});
            }
        }
    };

    using FMarks=TArray<TWeakObjectPtr<UIlluminationMarkComponent>>;
    TMap<TWeakObjectPtr<const UWorld>,FMarks> Active;
}

void UIlluminationMarkComponent::TrackBrackets(bool Show)
{
    Show=Show && GetNetMode()!=NM_DedicatedServer && !IsRunningDedicatedServer();
    if(Show==bBracketTracked)return;
    bBracketTracked=Show;
    if(Show)
    {
        // Keep newly acquired targets ahead of old partial marks. A late
        // relevancy snapshot belongs at its actual server acquisition time.
        auto& List=VectorLockView::Active.FindOrAdd(GetWorld());
        const int32 At=List.IndexOfByPredicate([this](const auto& P)
        {
            return !P.IsValid() || P->Lock.AcquiredAt<=Lock.AcquiredAt;
        });
        List.Insert(TWeakObjectPtr<UIlluminationMarkComponent>(this),At==INDEX_NONE?List.Num():At);
    }
    else if(auto* List=VectorLockView::Active.Find(GetWorld()))
    {
        List->RemoveAll([this](const auto& P){return !P.IsValid() || P.Get()==this;});
        if(List->IsEmpty())VectorLockView::Active.Remove(GetWorld());
    }
}

bool UIlluminationMarkComponent::IsCalibrated(const AActor* Target)
{
    const auto* M=IsValid(Target)?Target->FindComponentByClass<UIlluminationMarkComponent>():nullptr;
    return M&&M->Calibrated();
}

uint8 UIlluminationMarkComponent::AddCalibration(AActor* Target)
{
    if(!IsValid(Target)||!Target->HasAuthority())return 0;
    auto* Combat=Target->FindComponentByClass<UMonsterCombatComponent>();
    if(!Combat||Combat->IsDead())return 0;
    if(const auto* S=Target->FindComponentByClass<UCombatStatusFormula>();S&&S->IsImmune())return 0;
    auto* M=FindOrCreate(Target);
    if(M->Calibrated()){SustainCalibration(Target);return 0;}
    // Expiration can fall between the last timer tick and this bullet.
    if(M->Lock.Stacks==3)M->ClearCalibration();
    M->bDeathObserved=false;
    ++M->Lock.Stacks;
    M->Lock.AcquiredAt=float(M->Clock());
    if(M->Lock.Stacks==3)M->Lock.EndsAt=M->Clock()+VectorLockView::Duration;
    M->OnRep_Calibration();
    if(Target->NetDormancy>DORM_Awake)Target->FlushNetDormancy();
    Target->ForceNetUpdate();
    return M->Lock.Stacks;
}

void UIlluminationMarkComponent::SustainCalibration(AActor* Target)
{
    if(!IsValid(Target)||!Target->HasAuthority())return;
    auto* M=Target->FindComponentByClass<UIlluminationMarkComponent>();
    if(!M||!M->Calibrated())return;
    const double Next=M->Clock()+VectorLockView::Duration;
    if(Next<=M->Lock.EndsAt)return;
    M->Lock.EndsAt=Next;
    // Coalesce rapid hits at the actor's regular network update rate.
    if(Target->NetDormancy>DORM_Awake)Target->FlushNetDormancy();
    M->OnRep_Calibration();
}

void UIlluminationMarkComponent::ClearCalibration()
{
    if(!Lock.Stacks||!GetOwner()->HasAuthority())return;
    Lock=FPrecisionLock{};
    OnRep_Calibration();
    GetOwner()->ForceNetUpdate();
}

void UIlluminationMarkComponent::OnRep_Calibration()
{
    const bool Full=Calibrated();
    const uint8 Old=PresentedStacks;
    PresentedStacks=Lock.Stacks==3&&!Full?0:Lock.Stacks;
    const double Now=GetWorld()->GetTimeSeconds();
    if(Old!=PresentedStacks)
    {
        if(bBracketTracked)TrackBrackets(false);
        // A refresh extends the outline only. A late relevancy snapshot should
        // show its steady state, without replaying the acquisition animation.
        const double Age=Clock()-Lock.AcquiredAt;
        PulseAt=PresentedStacks && Lock.AcquiredAt>=0 && Age>=-.25 && Age<=.55 ? Now : -1.;
    }
    TrackBrackets((PresentedStacks>0&&PresentedStacks<3)||
        (Full && PulseAt>=0. && Now-PulseAt<VectorLockView::Contract));
    // The HUD reads the replicated end time directly. A later generic status snapshot
    // can replace timed records, so do not keep a second timer in that list.
    if(GetNetMode()!=NM_DedicatedServer && (Full||Old==3))UStatusEffectsComponent::Notify(GetOwner());
    if(Old!=PresentedStacks)UpdateOutline();
}

void UIlluminationMarkComponent::TickCalibration()
{
    if(GetOwner()->HasAuthority())
    {
        const auto* C=GetOwner()->FindComponentByClass<UMonsterCombatComponent>();
        const auto* Status=GetOwner()->FindComponentByClass<UCombatStatusFormula>();
        if(!C||C->IsDead()||(Status&&Status->IsImmune())||(Lock.Stacks==3&&!Calibrated()))
        {ClearCalibration();return;}
    }
    else if(PresentedStacks==3 && !Calibrated())OnRep_Calibration();
    if(PresentedStacks==3 && PulseAt>=0. && GetWorld()->GetTimeSeconds()-PulseAt>=VectorLockView::Contract)
    {PulseAt=-1.;TrackBrackets(false);}
}

int32 UIlluminationMarkComponent::PaintCalibration(APlayerController* PC,const FGeometry& Geometry,
    FSlateWindowElementList& Out,int32 Layer)
{
    if(!PC)return Layer;
    const auto* Active=VectorLockView::Active.Find(PC->GetWorld());
    if(!Active||Active->IsEmpty())return Layer;
    const FVector2D Size=Geometry.GetLocalSize();
    const float S=FMath::Max(.72f,float(Size.Y)/1080.f);
    FVector Eye;FRotator Rotation;PC->GetPlayerViewPoint(Eye,Rotation);
    const FVector Up=FRotationMatrix(Rotation).GetUnitAxis(EAxis::Z);
    const FVector Forward=Rotation.Vector();
    int32 Count=0;
    const double Now=PC->GetWorld()->GetTimeSeconds();
    VectorLockView::FSignalFrame Canvas(Geometry);
    for(const auto& W:*Active)
    {
        const auto* Mark=W.Get();
        if(!Mark||!Mark->PresentedStacks)continue;
        const auto* Target=Mark->GetOwner();
        if(!IsValid(Target)||Target->IsHidden())continue;
        const auto* Root=Cast<UPrimitiveComponent>(Target->GetRootComponent());
        const FVector Center=Root?Root->Bounds.Origin:Target->GetActorLocation();
        if(FVector::DotProduct(Center-Eye,Forward)<10.)continue;
        FVector2D Pixel,Local,Top,LocalTop;
        if(!PC->ProjectWorldLocationToScreen(Center,Pixel,false))continue;
        USlateBlueprintLibrary::ScreenToWidgetLocal(PC,Geometry,Pixel,Local);
        if(Local.X<0||Local.Y<0||Local.X>Size.X||Local.Y>Size.Y)continue;
        const float Half=Root?float(Root->Bounds.BoxExtent.Z):85.f;
        if(!PC->ProjectWorldLocationToScreen(Center+Up*Half,Top,false))continue;
        USlateBlueprintLibrary::ScreenToWidgetLocal(PC,Geometry,Top,LocalTop);
        const float Age=Mark->PulseAt<0.?1.f:FMath::Max(0.f,float(Now-Mark->PulseAt));
        if(Mark->PresentedStacks==3 && Age>=VectorLockView::Contract)continue;
        if(!Count)
        {
            const int32 Budget=FMath::Min(Active->Num(),VectorLockView::Limit);
            Canvas.Verts.Reserve(Budget*178);
            Canvas.Indices.Reserve(Budget*612);
        }
        const float Envelope=FMath::Clamp(float(FVector2D::Distance(Local,LocalTop))*.67f,19.f*S,87.f*S);
        const float Phase=float(Now-Mark->PulseAt)*(Mark->PresentedStacks==1?4.4f:6.8f);
        Canvas.Draw(FVector2f(Local),Envelope,S,Mark->PresentedStacks,Age,Phase);
        if(++Count==VectorLockView::Limit)break;
    }
    if(!Count)return Layer;
    auto Renderer=FSlateApplication::Get().GetRenderer();
    if(!Renderer)return Layer;
    const auto Resource=Renderer->GetResourceHandle(*FCoreStyle::Get().GetBrush("WhiteBrush"));
    FSlateDrawElement::MakeCustomVerts(Out,Layer+1,Resource,Canvas.Verts,Canvas.Indices,nullptr,0,0);
    return Layer+1;
}
