// Same CPU geometry builder used by the game. Excludes SetMesh and GPU work.
for(int Kind=0;Kind<3;++Kind)for(int Distance:{6,27})
{
    using namespace ShadowDial;
    TArray<double> Samples;
    int MaxTris=0,MaxDraws=0;
    const int N=Kind==0?87:Kind==1?90:131;
    for(int Pass=0;Pass<3;++Pass)
    for(int I=1;I<N;++I)
    {
        Pose P{};P.time=I/30.;P.face={-1,0,0};P.eye={-double(Distance),-3,1.65};
        P.pivot={2.4,-.6,1.65};P.jewel={2.4,-.6,1.42};
        P.tip[0]={1.8,.18,1.72};P.tip[1]={1.78,-1.2,1.74};P.tip[2]={1.79,.15,1.73};
        P.yaw=-2.;
        Binding Thread{{-4,0,0},{-4.3,.4,0},P.time<1.4?Stitch::Aim:P.time<2.5?Stitch::Caught:Stitch::Pulled,2.5};
        Weave Wall{-5.6,1.14,1.26,{{1.82,.18,1.72},{1.8,-1.23,1.77}},false};
        const double Start=FPlatformTime::Seconds();
        {
            LordBench::FDraw Geometry;
            Painter<LordBench::FDraw> B{Geometry,P};
            if(Kind==0)B.Draw();
            if(Kind==1)DrawSuture(B,Thread);
            if(Kind==2)DrawVeil(B,Wall);
            const int G=Geometry.Glow.TriangleCount(),A=Geometry.Ink.TriangleCount(),F=Geometry.Fire.TriangleCount();
            MaxDraws=FMath::Max(MaxDraws,int(G>0)+int(A>0)+int(F>0));MaxTris=FMath::Max(MaxTris,G+A+F);
        }
        if(Pass)Samples.Add(1000.*(FPlatformTime::Seconds()-Start));
    }
    Samples.Sort();
    Log(FString::Printf(TEXT("GEOMETRY kind=%d view=%dm n=%d median_ms=%.4f p95_ms=%.4f max_tris=%d max_meshes=%d"),Kind,Distance,Samples.Num(),Samples[Samples.Num()/2],Samples[int(.95*Samples.Num())],MaxTris,MaxDraws));
}
