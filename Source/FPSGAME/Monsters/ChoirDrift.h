#pragma once
#include "ChoirPaint.h"

// Client-only residue. Sample once at each 60 Hz score tick, evaluate in world space
// at display time. Redrawing a pose for another camera cannot spawn duplicates.
struct FChoirDrift
{
    struct FParticle
    {
        FVector Origin,Velocity;
        FLinearColor Hue;
        double Birth,Life,Radius,Phase,Weight;
        bool Mist;
    };
    static constexpr int32 Limit=352;
    TArray<FParticle> Particles;
    FVector Source=FVector::ZeroVector,Lamp=FVector::ZeroVector;
    FLinearColor Color=FLinearColor::Black;
    double Stamp=-1.,Start=-1.,Delta=0.,Power=0.;
    int32 Cursor=-1;
    uint16 Serial=0;
    FChoirDrift(){Particles.Reserve(Limit);}
    void Reset()
    {
        Particles.Reset();Stamp=-1.;Start=-1.;Power=0.;Cursor=-1;
    }
    void Advance(double Clock,FVector P)
    {
        if(Stamp>=0&&(Clock<Stamp-.25||FVector::DistSquared(P,Source)>FMath::Square(2150.)))Reset();
        Delta=Stamp>=0?FMath::Clamp(Clock-Stamp,0.,.25):1./60.;
        Stamp=Clock;Source=P;
        Particles.RemoveAll([Clock](const FParticle& A){return Clock>=A.Birth+A.Life;});
    }
    void Emit(FVector P,FVector Vel,FLinearColor Hue,double Age,int32 K,double R,double Weight,bool Mist)
    {
        using namespace ChoirPaint;
        const double Duration=Mist?.56+.59*Seed(K+67):.28+.61*Seed(K+96);
        if(Weight<.022||Age>=Duration||Particles.Num()>=Limit)return;
        Particles.Add(FParticle{P,Vel,Hue,Stamp-Age,Duration,R,Seed(K)*2.*PI,Weight,Mist});
    }
    void Paint(ChoirPaint::FBrush& B) const
    {
        using namespace ChoirPaint;
        for(const FParticle& P:Particles)
        {
            const double A=Stamp-P.Birth,F=A/P.Life,H=P.Phase;
            const double Op=Envelope(F,1.,P.Mist?.21:.086,P.Mist?.28:.18)*P.Weight;
            if(Op<.006)continue;
            const double K=P.Mist?3.5:1.95;
            const double Drag=exp(-A*K);
            const V D=Unit(H);
            const V Eddy=(D*sin(F*5.+H)+(Z^D)*cos(F*4.-H))*(P.Mist?26.:13.);
            const double Acc=P.Mist?68.+cos(H)*21.:-238.+cos(H)*122.;
            const V At=P.Origin+P.Velocity*((1.-Drag)/K)+Z*(.5*Acc*A*A)+Eddy*F;
            if(P.Mist)
            {
                B.Vapor(At,P.Radius*(.49+1.12*(1.-exp(-2.4*F))),H+F*cos(H)*.63,F,P.Hue,Op,.52*(1.-F),P.Velocity+Eddy*F*2.);
            }
            else
            {
                const V Speed=P.Velocity*Drag+Z*(Acc*A)+Eddy/P.Life;
                const C Heat=FMath::Lerp(P.Hue,Rust,Rise(.28f,.97f,F));
                B.Ember(At,-Speed*.033-Z*.83,P.Radius*(1.-.49*F),Heat,Op*(.89+.11*sin(F*19+H)));
            }
        }
    }
    void Illuminate(FVector Target,FLinearColor Hue,double Energy)
    {
        const double Fast=1.-exp(-Delta*38.);
        const double Soft=1.-exp(-Delta*14.);
        if(Energy>.001)
        {
            Lamp=Power<.08?Target:FMath::Lerp(Lamp,Target,Fast);
            Color=Power<.08?Hue:FMath::Lerp(Color,Hue,float(Fast));
        }
        Power+=(Energy-Power)*(Energy>Power?Fast:Soft);
        if(Power<.035)Power=0.;
    }
};
