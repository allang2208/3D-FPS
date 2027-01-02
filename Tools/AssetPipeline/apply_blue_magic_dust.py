"""Blue powder and blue grains. Leave the original glass and cap material slots intact."""


def recipe():
    return {
        'Fine silver mineral powder.003': {
            'name':'M_magic_dust_blue_powder',
            'custom':{
                'BASE_COLOR':['BlueDust: textured powder', 'float l=dot(C,float3(0.2126,0.7152,0.0722)); return float3(0.025,0.24,0.95)*max(l*1.65,0.025);']
            },
            'constants':{
                'EMISSIVE_COLOR':['BlueDust: soft blue glow',[.004,.022,.065]],
                'METALLIC':['BlueDust: nonmetallic mineral',[.02,.02,.02]]
            }
        },
        'Pale blue mineral grains': {
            'name':'M_magic_dust_blue_grains', 'custom':{},
            'constants':{
                'BASE_COLOR':['BlueDust: ice blue grains',[.10,.43,.95]],
                'EMISSIVE_COLOR':['BlueDust: grain glow',[.01,.05,.14]],
                'METALLIC':['BlueDust: nonmetallic mineral',[.02,.02,.02]]
            }
        }
    }


if __name__ == '__main__':
    raise SystemExit('Use StoneDust/Invoke-Import.ps1 to stage the complete candidate group.')
