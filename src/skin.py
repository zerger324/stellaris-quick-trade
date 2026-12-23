"""Original scalable interface art. No files are copied from other mods."""
import struct

# Top, bottom, outline and inset highlight, in sRGB. The window stays opaque.
PALETTE={
 'window':('102831','07141c','539993','1c414c'),
 'mast':('1b424c','102932','336069','264e57'),
 'box':('102631','0c1e27','31525c','152f39'),
 'bar':('1c414a','14333e','32616b','204c54'),
 'field':('091a23','0b2029','24434c','10242e'),
 'button':('234851','14303a','42747b','345e64'),
 'active':('216058','174942','75c9ab','397f71'),
 'row':('10252f','0e222c','1c3742','132c36'),
 'alt':('122e38','102934','213f49','183641'),
 'rule':('41747b','41747b','41747b','41747b'),
 'mint':('6adab6','6adab6','6adab6','6adab6'),
 'gold':('d6ae69','d6ae69','d6ae69','d6ae69'),
 'blank':('000000',)*4,
}

def dds(name, colors, arrow=None):
    size=32; height=26 if arrow else size
    header=struct.pack('<31I',124,0x100f,height,size,4*size,0,0,*([0]*11),32,0x41,0,32,0xff0000,0xff00,0xff,0xff000000,0x1000,0,0,0,0)
    pixels=bytearray()
    top,bottom,edge,inner=map(bytes.fromhex,colors)
    for y in range(height):
        for x in range(size):
            d=min(x,y,size-x-1,height-y-1)
            rgb=edge if d==0 else inner if d==1 else bytes((a*(height-1-y)+b*y)//(height-1) for a,b in zip(top,bottom))
            if arrow:
                direction,level=arrow
                u=(x-15.5)*direction; v=abs(y-12.5)
                if level==0:
                    ink=(abs(u)<6 and v<1) or (direction>0 and abs(u)<1 and v<6)
                else:
                    ink=v<6 and any(abs(u+v-3-(j-(level-1)/2)*7)<=1.2 for j in range(level))
                if ink:rgb=bytes.fromhex('a7f4df' if direction>0 else 'd7e7ec')
            pixels.extend(rgb[::-1]);pixels.append(0 if name=='blank' else 255)
    return b'DDS '+header+pixels

def generate(b):
    folder=b.OUT/'gfx/interface/quick_trade';folder.mkdir(parents=True,exist_ok=True)
    sprites=[]
    for name,colors in PALETTE.items():
        (folder/(name+'.dds')).write_bytes(dds(name,colors))
        margin=0 if name in ('gold','mint','rule') else 3
        sprites.append(f''' corneredTileSpriteType = {{
  name = "GFX_qt_{name}" textureFile = "gfx/interface/quick_trade/{name}.dds"
  borderSize = {{ x = {margin} y = {margin} }}
 }}''')
    for side,direction in [('sub',-1),('add',1)]:
        for level in range(4):
            name=f'{side}{10**level}'
            (folder/(name+'.dds')).write_bytes(dds(name,PALETTE['button'],(direction,level)))
            sprites.append(f' spriteType = {{ name = "GFX_qt_{name}" texturefile = "gfx/interface/quick_trade/{name}.dds" }}')
    b.save('interface/qt_skin.gfx','spriteTypes = {\n'+'\n'.join(sprites)+'\n}\n')
