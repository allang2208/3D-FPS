"""Shared source cuts and stereo-linked peak protection for the approved shutter."""
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from scipy.ndimage import maximum_filter1d, uniform_filter1d

PROJECT = Path(__file__).resolve().parents[3]
SOURCES = PROJECT/'SourceAssets'
CC0 = SOURCES/'M249Orpind20261107/AudioRealCC0_20261126/RawCC0'
def read_piece(path,offset,length,speed=1.):
    with sf.SoundFile(path) as stream:
        stream.seek(round(offset*stream.samplerate))
        samples = stream.read(round(length*stream.samplerate) if length else -1,always_2d=True)
        samples = resample_poly(samples[:,:2],RATE,round(stream.samplerate*speed),axis=0)
    if samples.shape[1]==1:
        samples = np.repeat(samples,2,axis=1)
    start = min(round(.0008*RATE),len(samples))
    tail = min(round((.028 if length else .007)*RATE),len(samples))
    samples[:start] *= np.linspace(0,1,start)[:,None]
    samples[-tail:] *= np.cos(np.linspace(0,np.pi/2,tail))[:,None]**2
    return samples/max(np.max(np.abs(samples)),1e-9)

RATE = 48000
CEILING = 10**(-1.45/20)

def protect(x):
    # Link both ears; spread gain reduction around the transient, with a short
    # lookahead and a soft release. No independent channel clipping.
    peak = np.max(np.abs(x), axis=1)
    local = maximum_filter1d(peak, size=385, mode='nearest')
    gain = np.minimum(1., CEILING / np.maximum(local, 1e-10))
    gain = uniform_filter1d(gain, size=193, mode='nearest')
    audio = x * gain[:,None]
    inter = np.max(np.abs(resample_poly(audio,4,1,axis=0)))
    return audio * min(1., CEILING / max(inter,1e-10))

def add(dst,x,at,level=1.):
    offset = round(at*RATE)
    n = min(len(x),len(dst)-offset)
    dst[offset:offset+n] += x[:n]*level
