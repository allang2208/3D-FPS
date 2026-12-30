"""V10 source calibration. Immutable arrays in centimetres, with split vertex order retained."""
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent / 'Foundation'


class HandSource:
    def __init__(self):
        spec = json.loads((ROOT / 'rig.json').read_bytes())
        self.bones = spec['bones']
        self.features = spec['features']
        self.weights = spec['weights']
        self.points = {k: np.asarray(p) for k, p in spec['joints'].items()}
        with np.load(ROOT / 'surface.npz', allow_pickle=False) as source:
            self.weld = source['weld']
            self.T = source['tri']
            self.UV = source['mask_uv']
            self.region = source['region']
            self.rest = source['vertices']
            self.normal = source['normal']
            self.atlas = source['uv']
            self.masks = source['masks']
        self.nw = len(self.rest)
        if (len(self.weld), self.nw, len(self.T), len(self.weights)) != (20485, 18606, 37086, 20485):
            raise ValueError('V10 bind and triangle counts disagree')

    def joint(self, name):
        return self.points[name]

    def welded_adjacency(self):
        neighbors = [set() for _ in range(self.nw)]
        for tri in self.weld[self.T]:
            for i, a in enumerate(tri):
                for j, b in enumerate(tri):
                    if i != j:
                        neighbors[a].add(b)
        return neighbors
