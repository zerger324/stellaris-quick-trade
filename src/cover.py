"""Generate the Quick Trade workshop thumbnail without font or imaging dependencies."""
import math
from pathlib import Path
from random import Random
from struct import pack
from zlib import compress, crc32


# Stroked geometric lettering in a 6 x 8 grid. Slashes lift the pen.
_GLYPHS = {
    'Q': '10 50 61 67 58 18 07 01 10/45 69', 'U': '00 07 18 58 67 60',
    'I': '10 50/30 38/18 58', 'C': '61 50 10 01 07 18 58 67',
    'K': '00 08/60 04 24 68', 'T': '00 60/30 38',
    'R': '08 00 50 61 63 54 04/34 68', 'A': '08 02 20 40 62 68/05 65',
    'D': '08 00 40 62 66 48 08', 'E': '60 00 08 68/04 54',
    'O': '10 50 61 67 58 18 07 01 10',
}


def generate(path: Path, uiod: bool):
    """Draw a 512px RGB PNG. Only the requested output and its parents are used."""
    scale = 3
    size = 512 * scale
    pixels = bytearray(size * size * 3)
    rng = Random(17)
    # Radial glow, vignette and subtle grained metal.
    for y in range(512):
        row = bytearray()
        for x in range(512):
            halo = math.exp(-((x-256)**2 + (y-201)**2) / 31000)
            grain = rng.randrange(4)
            row.extend(bytes((3+grain+int(6*halo), 16+grain+int(49*halo),
                              21+grain+int(46*halo))) * scale)
        start = y * size * 3 * scale
        pixels[start:start+len(row)*scale] = row * scale

    def polygon(points, color):
        pts = [(x*scale, y*scale) for x, y in points]
        edges = list(zip(pts, pts[1:]+pts[:1]))
        rgb = bytes.fromhex(color)
        for y in range(max(0, math.floor(min(p[1] for p in pts))),
                       min(size, math.ceil(max(p[1] for p in pts)))):
            scan = y + .5
            xs = sorted(x+(scan-a)*(z-x)/(b-a) for (x,a),(z,b) in edges
                        if min(a,b) <= scan < max(a,b))
            for left, right in zip(xs[::2], xs[1::2]):
                lo, hi = max(0, round(left)), min(size, round(right))
                if hi > lo:
                    offset = (size*y+lo)*3
                    pixels[offset:offset+(hi-lo)*3] = rgb*(hi-lo)

    def line(a, b, width, color):
        x,y = a
        u,v = b
        k = width / (2*math.hypot(u-x, v-y))
        dx,dy = (u-x)*k, (v-y)*k
        if width >= 2.4:
            for cx,cy in (a,b):
                polygon([(cx+width*.5*math.cos(i*math.pi/8),
                          cy+width*.5*math.sin(i*math.pi/8)) for i in range(16)], color)
            x,y,u,v = x+dx,y+dy,u-dx,v-dy
        polygon([(x-dx-dy,y-dy+dx),(u+dx-dy,v+dy+dx),
                 (u+dx+dy,v+dy-dx),(x-dx+dy,y-dy-dx)], color)

    def text(word, y, factor, color, weight):
        start = 256 - (len(word)*9-3)*factor/2
        for i, char in enumerate(word):
            for stroke in _GLYPHS[char].split('/'):
                pts = [(start+(9*i+int(x))*factor,y+int(v)*factor) for x,v in stroke.split()]
                for a,b in zip(pts,pts[1:]):
                    line(a,b,weight,color)

    for _ in range(225):
        x,y = rng.randrange(18,494), rng.randrange(18,488)
        if y < 320 or x < 55 or x > 457:
            line((x,y),(x+.3,y),rng.choice((.5,.8,1.2)),rng.choice(('398b86','25605e','aed9c8')))
    gold, cyan = 'f7bf57','44f3d4'
    for d, col in ((11,'23504d'), (16,'183c40')):
        h = 512-d
        corners = [(d+20,d),(h-20,d),(h,d+20),(h,h-20),(h-20,h),(d+20,h),(d,h-20),(d,d+20)]
        for a,b in zip(corners,corners[1:]+corners[:1]):
            line(a,b,1.5,col)
    for x, direction, col in ((15,1,cyan),(497,-1,gold)):
        for y, side in ((35,1),(477,-1)):
            line((x,y),(x+20*direction,y-20*side),3,col)
            line((x+20*direction,y-20*side),(x+68*direction,y-20*side),3,col)

    def polar(degrees, radius):
        angle = math.radians(degrees)
        return 256+radius*math.cos(angle), 178+radius*math.sin(angle)

    for angle in range(360):
        for radius in (122,139):
            line(polar(angle,radius),polar(angle+1,radius),1,'37766c')
        if angle%3 == 0:
            line(polar(angle,128),polar(angle,136 if angle%15==0 else 131),1.6,'64ac9d')
        if 35 < angle%180 < 145:
            line(polar(angle,143),polar(angle+1,143),2,cyan if angle<180 else gold)

    # Two opposing, bevelled transfer arrows.
    for sign, face, shine, shade in ((1,gold,'fff0ae','bc722e'),(-1,cyan,'c3fff2','138e84')):
        def arrow(points, color, shadow=0):
            polygon([(256+sign*x,178+sign*y+shadow) for x,y in points],color)
        shape = [(-146,-63),(64,-63),(64,-100),(171,-39),(64,21),(64,-14),(-171,-14)]
        arrow(shape,'031518',6)
        arrow(shape,face)
        arrow([(-146,-63),(64,-63),(64,-100),(171,-39),(72,-86),(72,-55),(-150,-55)],shine)
        arrow([(-171,-14),(-166,-23),(73,-23),(73,5),(171,-39),(64,21),(64,-14)],shade)
        for x in (-129,-108):
            arrow([(x,-64),(x+8,-64),(x-17,-13),(x-25,-13)],'0a3436')
    text('QUICK',339,7.5,'e4fff5',9)
    text('TRADE',420,5.8,cyan,6.5)
    for x, end in ((44,110),(402,468)):
        line((x,444),(end,444),2,gold)
    if uiod:
        polygon([(194,478),(318,478),(308,505),(204,505)],gold)
        text('UIOD',484,1.85,'062723',2.4)

    # Box downsample, then write PNG chunks with a filter byte per scanline.
    raw = bytearray()
    for y in range(512):
        raw.append(0)
        start = y * size * 3 * scale
        rows = [pixels[i:i+size*3] for i in range(start,start+scale*size*3,size*3)]
        sums = [a+b+c for a,b,c in zip(*rows)]
        for x in range(0,size*3,9):
            for channel in (x,x+1,x+2):
                raw.append((sums[channel]+sums[channel+3]+sums[channel+6]+4)//9)

    def chunk(kind, data):
        return pack('>I',len(data))+kind+data+pack('>I',crc32(kind+data))
    header = pack('>IIBBBBB',512,512,8,2,0,0,0)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',header)+chunk(b'IDAT',compress(raw,9))+chunk(b'IEND',b''))
