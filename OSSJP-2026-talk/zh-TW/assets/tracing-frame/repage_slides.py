"""Reorder existing slide assets while changing only their page-number footer."""
from copy import deepcopy
from pathlib import Path
import json
import re
import tempfile

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
FONT = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'


def reuse_existing_assets(page_order, additions, removals=()):
    existing = json.loads((OUT / 'render-manifest.json').read_text())
    entries = {item['logical_page']: item for item in existing}
    if (set(entries) - set(page_order)) - set(removals):
        raise ValueError('Page order would remove slides without an explicit removal')
    if set(removals) & set(page_order):
        raise ValueError('Removed slides remain in the page order')
    if len(set(page_order)) != len(page_order):
        raise ValueError('Page order contains duplicate logical IDs')
    if set(page_order) - set(entries) - set(additions):
        raise ValueError('New slides need manifest entries')

    font = ImageFont.truetype(FONT, size=22, index=3)
    result = []
    with tempfile.TemporaryDirectory(prefix='ossjp-repage-') as temporary:
        staging = Path(temporary)
        for page, logical in enumerate(page_order, 1):
            if logical not in entries:
                result.append(additions[logical](page))
                continue
            item = deepcopy(entries[logical])
            old_page = item['page']
            item['page'] = page
            if item.get('kind') == 'video':
                result.append(item)
                continue
            if page == old_page:
                result.append(item)
                continue
            before, after = f'{old_page:02d}', f'{page:02d}'
            for suffix in ['png', 'svg', 'excalidraw']:
                source = OUT / f'{before}.{suffix}'
                target = staging / f'{after}.{suffix}'
                if suffix == 'png':
                    with Image.open(source) as original:
                        image = original.copy()
                    if page != old_page:
                        draw = ImageDraw.Draw(image)
                        draw.rectangle((1680, 965, 1755, 1011), fill='white')
                        x = 1750 - draw.textlength(after, font=font)
                        draw.text((x, 970), after, font=font,
                                  fill='#526174', anchor='lt')
                    image.save(target)
                elif suffix == 'svg':
                    content = source.read_text()
                    pattern = rf'(<text\b[^>]*\by="970\.0"[^>]*>){before}(</text>)'
                    content, count = re.subn(pattern,
                                             lambda m: m[1] + after + m[2], content)
                    if count != 1:
                        raise ValueError(f'{source.name}: expected one footer')
                    target.write_text(content)
                else:
                    scene = json.loads(source.read_text())
                    footers = [e for e in scene['elements']
                               if e.get('type') == 'text'
                               and e.get('text') == before
                               and e.get('y') == 970]
                    if len(footers) != 1:
                        raise ValueError(f'{source.name}: expected one footer')
                    footer = footers[0]
                    footer['text'] = footer['originalText'] = after
                    target.write_text(json.dumps(scene, ensure_ascii=False, indent=2))
            for bound in item['text_bounds']:
                if bound['y'] == 970 and bound['text'] == before:
                    bound['text'] = after
            result.append(item)

        for asset in staging.iterdir():
            (OUT / asset.name).write_bytes(asset.read_bytes())
        used_pages = {item['page'] for item in result if item.get('kind') != 'video'}
        for suffix in ['png', 'svg', 'excalidraw']:
            for asset in OUT.glob(f'*.{suffix}'):
                if asset.stem.isdigit() and int(asset.stem) not in used_pages:
                    asset.unlink()

    (OUT / 'render-manifest.json').write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    (OUT / 'page-order.json').write_text(json.dumps(page_order) + '\n')
    return result
