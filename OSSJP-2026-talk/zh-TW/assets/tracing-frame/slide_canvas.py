"""Editable Excalidraw slides with matching local SVG/PNG previews."""
from pathlib import Path
import base64
import hashlib
import html
import json
import math
import random
import sys

from PIL import Image, ImageDraw, ImageFont

SKILL = Path('/home/mes/.codex/skills/excalidraw/scripts')
sys.path.insert(0, str(SKILL))
from scene_primitives import rect, text, line, scene, write_scene

OUT = Path(__file__).resolve().parent
W, H = 1800, 1012
PAGE_MAP = {}


def configure_pages(mapping):
    PAGE_MAP.clear()
    PAGE_MAP.update(mapping)

INK = '#243346'
MUTED = '#526174'
C = {
    'app': ('#9a6700', '#fff8db'),
    'mesa': ('#6741d9', '#f3f0ff'),
    'wayland': ('#1971c2', '#e7f5ff'),
    'wlproxy': ('#c65d08', '#fff4e6'),
    'kernel': ('#526174', '#f1f5f9'),
    'rvgpu': ('#2f8547', '#ebfbee'),
    'ddfw': ('#087f8c', '#e3fafc'),
    'zone': ('#b6c3d2', '#fafcfe'),
    'input': ('#c92a2a', '#fff5f5'),
    'red_pixels': ('#c92a2a', '#ffa8a8'),
    'blue_pixels': ('#1864ab', '#a5d8ff'),
}
FONT = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
BOLD = '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'


def fade(color, factor=.65):
    rgb = [int(color[i:i+2], 16) for i in (1, 3, 5)]
    return '#' + ''.join(f'{round(v+(255-v)*factor):02x}' for v in rgb)


class Slide:
    def __init__(self, number, title):
        self.logical_number = number
        self.number, self.title = PAGE_MAP.get(number, number), title
        self.stem = f'{self.number:02d}'
        self.elements = []
        self.files = {}
        self.svg = []
        self.bounds = []
        self.image = Image.new('RGB', (W, H), 'white')
        self.draw = ImageDraw.Draw(self.image)
        random.seed(20261129 + number)
        self.text(title, 50, 30, 1690, size=40, bold=True)
        self.draw.line((50, 104, 1750, 104), fill='#e1e6ec', width=2)
        edge = line(50,104,1750,104,stroke='#e1e6ec')
        edge['roughness'] = 0
        self.elements.append(edge)
        self.svg.append('<path d="M50,104 L1750,104" stroke="#e1e6ec" stroke-width="2"/>')
        self.text(f'{self.number:02d}', 1680, 970, 70, size=22, color=MUTED, align='right')

    def box(self, x, y, w, h, kind='zone', stroke_width=2, active=True, rounded=True):
        stroke, fill = C[kind]
        if not active:
            stroke, fill = fade(stroke), fade(fill)
        element = rect(x,y,w,h,stroke=stroke,fill=fill,stroke_width=stroke_width)
        element.update(roughness=0,roundness={'type':3} if rounded else None)
        self.elements.append(element)
        radius=12 if rounded else 0
        self.draw.rounded_rectangle((x,y,x+w,y+h),radius=radius,fill=fill,outline=stroke,width=stroke_width)
        self.svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" stroke="{stroke}" stroke-width="{stroke_width}"/>')
        return element['id']

    def pixel_grid(self, x, y, columns, rows, cell_size=24, kind='app'):
        w,h=columns*cell_size,rows*cell_size
        stroke,_=C[kind]
        group=self.box(x,y,w,h,kind=kind,stroke_width=1,rounded=False)
        first=len(self.elements)-1
        for row in range(rows):
            for col in range(columns):
                if (row+col)%3==0:
                    self.box(x+col*cell_size,y+row*cell_size,cell_size,cell_size,
                             kind=kind,stroke_width=0,active=False,rounded=False)
        for index in range(columns+1):
            px=x+index*cell_size
            edge=line(px,y,px,y+h,stroke=stroke,stroke_width=1)
            edge.update(roughness=0,roundness=None)
            self.elements.append(edge)
            self.draw.line((px,y,px,y+h),fill=stroke,width=1)
            self.svg.append(f'<path d="M{px},{y} L{px},{y+h}" stroke="{stroke}" stroke-width="1"/>')
        for index in range(rows+1):
            py=y+index*cell_size
            edge=line(x,py,x+w,py,stroke=stroke,stroke_width=1)
            edge.update(roughness=0,roundness=None)
            self.elements.append(edge)
            self.draw.line((x,py,x+w,py),fill=stroke,width=1)
            self.svg.append(f'<path d="M{x},{py} L{x+w},{py}" stroke="{stroke}" stroke-width="1"/>')
        for element in self.elements[first:]:
            element['groupIds']=[group]
        return (x,y,w,h)

    def text(self, label, x, y, w, size=24, bold=False, color=None, align='left', _group=None):
        color = color or INK
        font = ImageFont.truetype(BOLD if bold else FONT, size=size, index=3)
        for n, value in enumerate(label.split('\n')):
            ty = y+n*size*1.35
            measured = self.draw.textlength(value, font=font)
            if measured>w+1:
                raise ValueError(f'slide{self.number}: text {measured:.1f}>{w}: {value}')
            px = x+(w-measured)/2 if align=='center' else x+w-measured if align=='right' else x
            if min(px,ty)<0 or px+measured>W+1 or ty+size*1.3>H:
                raise ValueError(f'slide{self.number}: out of bounds {value}')
            element = text(value,x,ty,w,font_size=size,color=color,align=align)
            element.update(fontFamily=2,roughness=0,height=size*1.3)
            if _group: element['groupIds']=[_group]
            self.elements.append(element)
            self.draw.text((px,ty),value,font=font,fill=color,anchor='lt')
            self.svg.append(f'<text x="{px:.1f}" y="{ty:.1f}" fill="{color}" font-size="{size}" font-weight="{600 if bold else 400}" dominant-baseline="hanging">{html.escape(value)}</text>')
            self.bounds.append({'text':value,'x':px,'y':ty,'w':measured,'h':size*1.3})

    def card(self,x,y,w,h,title,lines=(),kind='app',active=True,rounded=True):
        group=self.box(x,y,w,h,kind=kind,active=active,rounded=rounded)
        self.elements[-1]['groupIds']=[group]
        color=INK if active else fade(INK,.55)
        self.text(title,x+18,y+15,w-36,size=28,bold=True,color=color,_group=group)
        offset=58
        for item in lines:
            value,size=item if isinstance(item,tuple) else (item,24)
            self.text(value,x+18,y+offset,w-36,size=size,color=color,_group=group)
            offset+=len(value.split('\n'))*size*1.35+5
        if offset>h+10:
            raise ValueError(f'slide{self.number}: card too short {title}: {offset}>{h}')
        return (x,y,w,h)

    def arrow(self,points,kind='rvgpu',dashed=False,label=None,at=None,width=3,active=True):
        color=C[kind][0] if active else '#d5dce3'
        first,last=points[0],points[-1]
        element=line(*first,*last,stroke=color,stroke_width=width,arrow=True)
        element.update(points=[[x-first[0],y-first[1]] for x,y in points],roughness=0,
                       elbowed=False,roundness=None,
                       width=max(x for x,y in points)-min(x for x,y in points),
                       height=max(y for x,y in points)-min(y for x,y in points))
        if dashed:element['strokeStyle']='dashed'
        self.elements.append(element)
        for (x1,y1),(x2,y2) in zip(points,points[1:]):
            length=math.hypot(x2-x1,y2-y1)
            if dashed and length:
                for step in range(0,int(length),16):
                    end=min(step+9,length)
                    self.draw.line((x1+(x2-x1)*step/length,y1+(y2-y1)*step/length,
                                    x1+(x2-x1)*end/length,y1+(y2-y1)*end/length),fill=color,width=width)
            else:self.draw.line((x1,y1,x2,y2),fill=color,width=width)
        a=math.atan2(last[1]-points[-2][1],last[0]-points[-2][0])
        p1=(last[0]-13*math.cos(a-.45),last[1]-13*math.sin(a-.45))
        p2=(last[0]-13*math.cos(a+.45),last[1]-13*math.sin(a+.45))
        self.draw.line((p1,last,p2),fill=color,width=width)
        path=' '.join(('M' if i==0 else 'L')+f'{x},{y}' for i,(x,y) in enumerate(points))
        dash=' stroke-dasharray="9 7"' if dashed else ''
        self.svg.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="{width}"{dash}/><path d="M{p1[0]},{p1[1]} L{last[0]},{last[1]} L{p2[0]},{p2[1]}" fill="none" stroke="{color}" stroke-width="{width}"/>')
        if label:
            x,y,w=at
            self.text(label,x,y,w,size=22,color=color)

    def embed_image(self, path, x, y, w, h):
        path = Path(path)
        data = path.read_bytes()
        file_id = hashlib.sha256(data).hexdigest()[:40]
        with Image.open(path) as original:
            mime = Image.MIME[original.format]
            pixels = original.convert('RGBA')
        scale = min(w / pixels.width, h / pixels.height)
        width, height = pixels.width * scale, pixels.height * scale
        left, top = x + (w - width) / 2, y + (h - height) / 2
        data_url = f'data:{mime};base64,' + base64.b64encode(data).decode()
        timestamp = int(path.stat().st_mtime * 1000)
        self.files[file_id] = {'id': file_id, 'mimeType': mime,
                              'dataURL': data_url, 'created': timestamp,
                              'lastRetrieved': timestamp}
        element = rect(left, top, width, height)
        element.update(type='image', fileId=file_id, status='saved',
                       scale=[1, 1], crop=None, roundness=None,
                       roughness=0, strokeColor='transparent',
                       backgroundColor='transparent')
        self.elements.append(element)
        resized = pixels.resize((round(width), round(height)), Image.Resampling.LANCZOS)
        self.image.paste(resized, (round(left), round(top)), resized)
        self.svg.append(f'<image x="{left}" y="{top}" width="{width}" height="{height}" href="{data_url}"/>')

    def save(self):
        document = scene(self.elements)
        document['files'] = self.files
        write_scene(OUT/f'{self.stem}.excalidraw',document)
        content=f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Noto Sans CJK TC,sans-serif"><rect width="100%" height="100%" fill="white"/>'+''.join(self.svg)+'</svg>'
        (OUT/f'{self.stem}.svg').write_text(content)
        self.image.save(OUT/f'{self.stem}.png')
        return {'page':self.number,'logical_page':self.logical_number,'title':self.title,'elements':len(self.elements),'text_bounds':self.bounds}
