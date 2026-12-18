"""Shared authoring helpers for standalone Volt Rally scenes."""
import json
from random import Random

import numpy as np
from PIL import Image, ImageDraw

from voltferry import ribbon
from voltgarage import COLORS
from voltworld import OUT, landscape, road, tiles


class Scene:
    def __init__(self, name, palette, seed):
        self.spec = json.loads((OUT/(name+'.json')).read_text())
        self.path = self.spec['gates'][-1:] + self.spec['gates'][:-1]
        self.ramps = self.spec['ramps']
        self.seed = Random(seed)
        self.im = Image.new('P',(768,512),116)
        assert len(palette) == 3*76
        self.im.putpalette(COLORS + palette)
        self.d = ImageDraw.Draw(self.im)
        self.offset, self.arc = ribbon(self.path,(512,768))
        self.dist = abs(self.offset)
        self.y, self.x = np.indices(self.dist.shape)

    def box(self,x,y,w,h,c):
        self.d.rectangle((x,y,x+w-1,y+h-1),c)

    def dot(self,x,y,r,c):
        self.d.ellipse((x-r,y-r,x+r,y+r),c)

    def apply(self, data):
        self.im.paste(Image.fromarray(data,mode='P'))

    def grid(self, theme, branch=()):
        """Quantize to the frozen atlas, within each surface class only."""
        data,launch,dist = road(np.asarray(landscape(theme)).copy(), self.path,
                                self.ramps, branch)
        _, images = tiles()
        atlas = np.frombuffer(b''.join(images), np.uint8).reshape(256,64)
        patterns = data.reshape(64,8,96,8).transpose(0,2,1,3).reshape(-1,64)
        result = np.empty((64,96),np.uint8)
        cache = {}
        for i,tile in enumerate(patterns):
            y,x = divmod(i,96)
            road_class = (dist[8*y+4,8*x+4]<41)
            start,end = (120,122) if (x,y) in launch else ((0,113) if road_class else (128,256))
            key = start,tile.tobytes()
            if key not in cache:
                # Match individual pixels, preferring pavement for any
                # unmatched curb transitions over a stray checkerboard.
                mismatch = (atlas[start:end] != tile).sum(axis=1)
                cache[key] = start+int(np.argmin(mismatch))
            result[y,x] = cache[key]
        return result

    def markings(self, light, shadow, edge):
        box = self.box
        for v in (101,123):
            for u in (244,275,303):
                self.d.line((u-11,v-8,u+8,v-8,u+8,v+8,u-11,v+8),edge)
        for u in range(312,328,4):
            for v in range(76,148,4):
                box(u,v,4,4,light if (u+v)%8 else shadow)
        for x,y,sign in self.ramps:
            a = x-24 if sign==1 else x
            box(a,y-16,32,32,shadow)
            for b in range(-15,16):
                for t in range(23):
                    if (t+abs(b)//2)%8<4:
                        box(a+(t if sign==1 else 31-t),y+b,1,1,14)
            box(x,y-15,8,30,edge)
            box(x,y-15,2,30,light)
            for t in range(8):
                for b in (-16,14):
                    box(a+t*4,y+b,4,2,light if t%2 else 22)

    def save(self,grid):
        self.im.save(OUT/self.spec['scene'])
        Image.fromarray(grid).save(OUT/self.spec['grid'])
