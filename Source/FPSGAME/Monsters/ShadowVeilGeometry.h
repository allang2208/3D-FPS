#pragma once
#include "ShadowSundialGeometry.h"

// Metres in the court frame: +X is the east gate, +Y the left brazier
// when looking toward that gate. Mirror Y only at the UE boundary.
namespace ShadowDial
{
constexpr double VeilStart=8.76, VeilFinish=-12.8, UrnOffset=3.32, WidthLimit=12.8;
constexpr double VeilSpeed=9.,LaneOffset=5.60,HalfLane=1.60;
constexpr double VeilRelease=84./60.,VeilEnd=VeilRelease+(VeilStart-VeilFinish)/VeilSpeed;
inline double CurtainX(double T){return VeilStart-VeilSpeed*(T<VeilRelease?0.:T-VeilRelease);}
struct Weave
{
    double Lane,ShadowWidth,StoneFront;
    V other[2]; // middle fingertip on each hand
    bool BaseFire; // offline only, existing garden fires supply this on the client
};
inline bool Sheltered(double X,double Y,const Weave& W)
{
    // Lane and stone extents travel as floats. Exact boundary contacts belong
    // to cover even after a float round trip or a cm-to-m conversion.
    constexpr double Tolerance=1.e-6;
    return std::abs(Y-W.Lane)<=HalfLane+Tolerance ||
        (X<=W.StoneFront+Tolerance && std::abs(Y)<=W.ShadowWidth+Tolerance);
}
inline double VeilPulse(double T){return std::exp(-Sq((T-VeilRelease)/.083));}
template<class Sink> void DrawVeil(Painter<Sink> B,const Weave& W)
{
    using std::sin;using std::cos;using std::abs;using std::exp;
    const Pose& P=B.P;
    const double T=P.time;
    const double Trigger=VeilPulse(T), Rise=Ease(T,.49,1.29);
    const double LeadX=CurtainX(T), Fly=Ease(T,1.33,1.58);
    const double Wash=1.-Ease(T,VeilEnd-.015,VeilEnd+.24);
    const bool Far=Length(P.eye)>22.;
    const V Across{0,1,0},East{1,0,0};
    const double Charge=Ease(T,.15,.56)*(1.-Ease(T,1.47,1.96));
    const double LaneGlow=Ease(T,.47,.59)*(1.-Ease(T,VeilEnd-.015,VeilEnd+.17));
    const double Scale=1.+.64*Ease(Length(P.eye-P.pivot),3.,12.);
    auto Burn=[&](V Base,V CrossAxis,V Lean,double Span,double Height,double Clock,double Level,double Heat)
    {
        if(Level<.006||Height<.025||Span<.011)return;
        const double F=64.*Fract(Clock/64.);
        const int K=int(F);
        const V Lower=Base-Up*(.125*Height), Upper=Lower+Up*Height+Lean;
        const V R=CrossAxis*Span;
        // The project torch atlas is sRGB, eight columns, 64 sequential cells.
        // Draw two emissive contributions so each tongue moves continuously.
        auto Cell=[&](int Id,double Alpha)
        {
            if(Alpha<.006)return;
            const C Bottom={1.,.41+.29*Heat,.155+.44*Heat,Clamp01(Alpha)};
            const C Top=Fade({1.,.31+.37*Heat,.15+.38*Heat,Clamp01(Alpha)},.79);
            B.Quad(false,Upper-R,Upper+R,Lower+R,Lower-R,Top,Top,Bottom,Bottom,16+(Id%64));
        };
        Cell(K,Level*(1.-Fract(F)));
        Cell(K+1,Level*Fract(F));
    };
    auto Wire=[&](V A,V Z,double R,double Amount,double Glint)
    {
        B.Stroke(A,Z,R*4.9,Brass(.076*Amount),Haze);
        B.Stroke(A,Z,R,Honey(.82*Amount));
        B.Stroke(A,Z,R*.47,Ivory((.33+.64*Glint)*Amount));
    };
    for(int J=0;J<2;++J)
    {
        const double Sign=J?-1.:1.;
        const V Urn{VeilStart,Sign*UrnOffset,1.46};
        const double Delay=.1*J;
        const V Hand=P.tip[J], Finger=W.other[J];
        const double Catch=Ease(T,.14+Delay,.30+Delay), Reach=Ease(T,.22+Delay,.54+Delay);
        const double Reel=Ease(T,1.38,1.69), Loose=1.-Ease(T,1.46,1.80);
        const double A=Catch*Loose;
        const V Lip=Urn+Up*(.27+.48*Rise+.24*Trigger);
        const V H=Hand+P.face*.013;
        auto Arc=[&](double U)
        {
            const double Twist=sin(Pi*U);
            const double Sag=(.36-.29*Ease(T,.53,1.31)+.32*Reel)*Twist;
            return Lerp(H,Lip,U)-Up*Sag+Across*(Twist*Sign*(.17+.04*sin(8.*U-9.*T)));
        };
        if(A>.001)
        {
            const V Normal=Unit(Cross(P.face,Up));
            for(int I=0;I<18;++I)
            {
                auto Curl=[&](double U)
                {
                    const double Phi=2.*Pi*U+6.*T;
                    return Lerp(Finger,H,U)+(Normal*cos(Phi)+Up*sin(Phi))*(.023*sin(Pi*U));
                };
                Wire(Curl(I/18.),Curl((I+1)/18.),.0043*Scale,A,.67);
            }
            B.Bead(H,.027*Scale,A);
            B.Cloud(H,.10*Scale,.074*Scale,0,Brass(.16*A),Mist);
            const double Travel=Fract(1.57*(T-Delay));
            for(int I=0;I<42;++I)
            {
                const double U=I/42.,Q=Reach*(Reel+(1.-Reel)*U);
                V Start=Arc(Q),Next=Arc(Q+(1.-Reel)*Reach/42.);
                const double K=exp(-Sq((Q-Travel)/.074));
                Wire(Start,Next,.0104*Scale,A*(.83+.17*K),K);
                if(K>.06)B.Stroke(Start,Next,.034*Scale,Honey(A*K*.41),Haze);
                if(I%2==0)
                {
                    const double D=.017+.032*sin(Pi*Q),Phi=Q*13.-T*11.+I;
                    B.Cloud(Start+(Up*sin(Phi)+Across*cos(Phi))*D,.013,.006,Phi,Ivory(A*(.35+.42*K)),Chip0+(I%3));
                }
            }
            B.Bead(Arc(Reach),.044,A);
        }
        const double Gather=Ease(T,.29+Delay,.71+Delay)*(1.-Ease(T,1.42,1.91));
        const V U=Unit(Cross(P.eye-Urn,Up));
        const double Base=W.BaseFire?.86-.32*Gather:0.;
        Burn(Urn,U,Across*.044,.71,.95+Gather*.27,T*18.+J*31.,Base,.94);
        for(int I=0;I<4;++I)
        {
            const V Tip=Up*.01+Across*(.13*sin(T*5.+I))+East*(.15*cos(3.*T+I));
            const V Ash=Urn+Polar(1.57*I,.168,0);
            const double Size=(1.19+I*.34+.21*cos(5.*T+I*4.)+.52*Trigger)*Gather;
            Burn(Ash,I%2==0?Across:U,Tip-East*(.42*Fly),.46+.05*I,Size,T*(18.+1.5*I)+11*I+J*27,.42*Gather,.95);
        }
        B.Cloud(Urn+Up*.27,.92,1.25,0,Brass(.11*Gather+.12*Trigger),Mist);
        for(int I=0;I<26;++I)
        {
            const double Age=Fract(Hash(310*J+I)+T*(.87+.41*Hash(I+4)));
            const double Phi=I*2.42+4.*Age;
            const V Q=Urn+Polar(Phi,.17+.3*Age,.19+Age*(1.82+Hash(I+2)));
            B.Stroke(Q,Q-Up*(.028+.061*Age),.008,Ivory(Gather*sin(Pi*Age)),Ember);
        }
    }
    if(T<.39||T>VeilEnd+.46)return;
    // The guiding edges are pinned to the actual open lane. Never move one
    // edge in response to the camera, a late join or a new combat target.
    for(double S : {-1.,1.})
    {
        const double Y=W.Lane+HalfLane*S;
        const double Rail=VeilStart+1.-(VeilStart+1.-VeilFinish)*Ease(T,.46,.79);
        const double Back=LeadX+.58<VeilFinish?VeilFinish:LeadX+.58;
        if(Rail>=Back)continue;
        const V L{Back,Y,.044},R{Rail,Y,.044};
        B.Stroke(L,R,.224,Brass(.17*LaneGlow),Haze,true);
        B.Stroke(L,R,.041,Ivory(.95*LaneGlow),Silk,true);
        B.Stroke(L+Across*(S*.104),R+Across*(S*.104),.013,Honey(.74*LaneGlow),Silk,true);
        for(int I=0;I<21;++I)
        {
            const double X=8.4-I*1.03;
            if(X>Back||X<Rail)continue;
            const V Q{X,Y,.054};
            const double Glint=.28+.69*exp(-Sq((Fract(.09*X+T*1.7)-.5)*7.));
            B.Stroke(Q,Q+Across*(S*.18)+East*.11,.021,Ivory(Glint*LaneGlow),Silk,true,.15);
            B.Bead(Q,.045,Glint*LaneGlow);
        }
        // The two gilt selvages frame the opening even when the floor is below the view.
        const V Hem{LeadX,Y,.036};
        const double Outline=Rise*Wash, High=2.66*Rise+.21*Trigger;
        for(int I=0;I<14;++I)
        {
            auto Line=[&](double F){return Hem+Up*(High*F)+East*(Fly*.31*F*F)+Across*(S*.023*sin(8.*F+T*5.));};
            Wire(Line(I/14.),Line((I+1)/14.),.031,Outline,1.);
            if(I%3==0)B.Bead(Line(I/14.),.048,Outline);
        }
    }

    // Moving sheet. Two depths of fire, a cooler roll behind the lip and a
    // ground-hugging ignition band. Scatter stays stable as the viewpoint changes.
    const int Count=Far?41:57;
    const double Spacing=2.*WidthLimit/Count;
    for(int I=0;I<Count;++I)
    {
        const double Seed=Hash(95+I),Seed2=Hash(341+I),Tide=6.7*T+11*Seed;
        const double Y=-WidthLimit+(I+.5+.26*(Seed-.5))*Spacing;
        const double Gap=abs(Y-W.Lane)-HalfLane;
        if(Gap<.06)continue;
        const double StoneGap=abs(Y)-W.ShadowWidth;
        const double Split=Ease(W.StoneFront-LeadX,-.14,.18);
        const double F=(StoneGap<0.?1.-Split:1.);
        const double Distance=abs(abs(Y)-UrnOffset);
        const double Grow=Ease(T,.53+.037*Distance+.055*Seed,.97+.032*Distance+.077*Seed);
        const double Live=Grow*Wash*F;
        if(Live<.003)continue;
        const V Root{LeadX,Y,.039};
        const V Dir=Unit(Cross(P.eye-Root,Up));
        const double Safe=StoneGap>0.&&Split>.001&&Gap>StoneGap?StoneGap:Gap;
        const double Twist=sin(3.44*Y-4.21*T)+.48*sin(Tide);
        const double Span=(.76+.175*Seed)*(Far?1.29:1.);
        const double Half=Span>Safe?Safe:Span;
        const double Crest=(2.69+.72*Seed+.64*Twist+.49*sin(1.3*Y+T*5.17)+Trigger*1.07)*Grow;
        const double Prox=Ease(Length(P.eye-Root),.38,1.24);
        const double Fire=Live*(.12+.88*Prox);
        const V Drift=East*((.27+.48*Fly)*(.53+.42*Seed))+
            Across*((Safe<1.?.016:.145)*sin(4.*T+I));
        const V Rear=Root+East*(.06+.32*Seed2);
        Burn(Rear,Across,Drift,Half,Crest,T*(17.1+Seed*4.1)+64*Seed2,Fire*.64,.82);
        if(!Far)
        {
            const V Curl=Unit(Across*.47+Dir*(Dir.y<0.?-.53:.53));
            Burn(Root-East*.104,Curl,Drift*.47,Half*.93,Crest*(.57+.24*Seed2),
                 T*(23.+3.*Seed2)+64*Seed,Fire*.49,.99);
        }
        const double Ground=.065+.03*sin(Tide);
        B.Stroke(Root-Across*Spacing*.5,Root+Across*Spacing*.5,.25+Ground,Brass(.224*Fire),Haze,true);
        B.Stroke(Root-Across*Spacing*.5,Root+Across*Spacing*.5,.036,Ivory(.71*Fire),Silk,true);
        const V Ash=Rear+East*(.17+.62*Fly)+Up*(Crest*.78+.44*Seed2);
        if(Safe>1.&&Prox>.08)
        {
            B.Cloud(Ash,1.21,1.22+.49*Seed,T*.79+11.*Seed,{.047,.039,.037,.78*Live},Smoke0+I%4,true);
            B.Cloud(Rear+Up*.48,.83,.84,.1*T,Brass(.044*Fire),Mist);
        }
        // Hair-thin gold warp threads remain visible between the hotter knots.
        if(I%2==0)
        {
            const double Top=(1.78+1.12*Seed2+.39*Twist)*Grow;
            for(int K=0;K<8;++K)
            {
                const auto Warp=[&](double U)
                {
                    return Root-East*.13+Up*(Top*U)+East*(.24*Fly*U*U)
                        +Across*(.035*sin(5.*U+Tide)*U);
                };
                B.Stroke(Warp(K/8.),Warp((K+1)/8.),.011,Honey(.43*Live*(1.-K/9.)),Silk);
            }
            B.Bead(Root+Up*.16,.145,Fire*(.24+.42*Trigger));
        }
        for(int K=0;K<(Far?2:6);++K)
        {
            const int Id=I*9+K;
            const double Age=Fract(Hash(230+Id)+T*(.72+.62*Hash(731+Id)));
            const double Lift=(1.41+2.23*Hash(Id+61))*Age;
            const double Z=Lift*(1.56-.56*Age);
            const V Q=Root+Up*Z+Across*((Safe<.61?Safe:.61)*.74*sin(Id*1.54+Age*4.))
                +East*(Age*(.53+Fly*1.71)*Hash(Id+823)-.28);
            const double Power=Live*sin(Pi*Age)*(.51+.49*Hash(8211+Id));
            B.Stroke(Q,Q-Up*(.035+.076*Seed)-East*.047,.009+.004*Seed,Ivory(Power),Taper);
            if(K%2==0)B.Cloud(Q,.016,.009,Id+Age*5.,Honey(Power),Chip0+K%3);
        }
    }
    // Brief pressure front. The flecks are thrown ahead, lose upward velocity
    // to gravity, and go dark before they could be confused with a second hit.
    if(T>=VeilRelease&&T<VeilRelease+.52)
    {
        for(int I=0;I<(Far?68:174);++I)
        {
            const double D=T-VeilRelease-.073*Hash(I+338);
            const double Y=(Hash(I*9+829)-.5)*WidthLimit*2.;
            if(D<0.||abs(Y-W.Lane)<HalfLane+.12)continue;
            const double Vx=4.8+7.9*Hash(I+555),Vz=1.1+3.9*Hash(1709+I);
            const double Lift=.065+D*(Vz-6.7*D);
            if(Lift<.047)continue;
            const V Q{VeilStart-Vx*D,Y,Lift};
            const double Gain=(1.-Ease(D,.16,.42))*(.57+.43*Hash(I+321));
            B.Stroke(Q,Q+East*(.061+.074*Hash(I+321))-Up*(.012*Vz),.014,Ivory(Gain),Taper);
            if(I%3==0)B.Bead(Q,.031,Gain);
        }
    }
    const double BreakAge=T-(VeilRelease+(VeilStart-W.StoneFront)/VeilSpeed);
    if(BreakAge>=0.&&BreakAge<.63)
    {
        for(int I=0;I<58;++I)
        {
            const double Age=BreakAge/(.33+.30*Hash(I+429));
            if(Age>1.)continue;
            const double S=I%2?1.:-1.;
            const V Q{W.StoneFront+.07+Age*.61,S*(.52+Hash(I+131)*.53+.95*Age),
                .09+Age*(3.3+1.89*Hash(I+3)-3.*Age)};
            B.Stroke(Q,Q-Across*(S*.127)-Up*.07,.019,Ivory(1.-Age),Taper);
        }
    }
    B.Cloud(P.jewel,.179,.212,0,Glass(Charge*.48),Bloom);
}
}
