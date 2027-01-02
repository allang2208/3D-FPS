"""Amethyst overlay recipe. The queued group importer owns all UE writes."""
MASK = 'float peak=max(max(C.r,C.g),C.b); float vein=smoothstep(0.10,0.34,(C.b-C.r)/max(peak,0.02))*smoothstep(0.025,0.12,peak); '


def recipe():
    return {
        'Material_0.001': {
            'name':'M_enhancement_stone_amethyst',
            'custom':{
                'BASE_COLOR':['Amethyst: ore and crystal color', MASK + 'float l=dot(C,float3(0.2126,0.7152,0.0722)); float3 rock=lerp(C,l*float3(0.80,0.24,1.10),0.82); float3 crystal=float3(0.50,0.055,0.90)*max(l*2.1,0.055); return lerp(rock,crystal,vein);'],
                'EMISSIVE_COLOR':['Amethyst: restrained crystal glow', MASK + 'return vein*float3(0.38,0.018,0.85)*0.42*saturate(peak*3.0);'],
                'METALLIC':['Amethyst: mineral reflectance', MASK + 'return lerp(0.25,0.06,vein);']
            },
            'constants':{}
        }
    }


if __name__ == '__main__':
    raise SystemExit('Use StoneDust/Invoke-Import.ps1 to stage the complete candidate group.')
