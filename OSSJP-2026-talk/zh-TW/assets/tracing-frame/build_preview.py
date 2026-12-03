"""Build the local slide viewer, including recorded demonstration playback."""
from pathlib import Path
import html
import json
import re

ROOT = Path(__file__).resolve().parents[2]
source = (ROOT / 'ossjp-2026-opengl-frame-transcript.md').read_text()
slides = []
for match in re.finditer(r'^## (\d+)｜([^\n]+)\n+(.*?)(?=^## |\Z)',
                         source, re.M | re.S):
    page = int(match[1])
    figure, body = match[3].strip().split('\n\n', 1)
    linked = re.fullmatch(r'\[!\[[^\]]*\]\(([^)]+)\)\]\(([^)]+)\)', figure)
    plain = re.fullmatch(r'!\[[^\]]*\]\(([^)]+)\)', figure)
    assert linked or plain, f'Slide {page}: expected a Markdown image'
    image = (linked or plain)[1]
    target = linked[2] if linked else None
    video = target if target and target.lower().endswith('.mp4') else None
    notes = []
    for paragraph in body.split('\n\n'):
        paragraph = html.escape(paragraph)
        paragraph = re.sub(r'`([^`]+)`', r'<code>\1</code>', paragraph)
        notes.append('<p>' + paragraph + '</p>')
    slides.append({
        'n': page,
        'title': match[2],
        'image': image,
        'video': video,
        'edit': target if not video else None,
        'notes': ''.join(notes),
    })

manifest = json.loads((ROOT / 'assets/tracing-frame/render-manifest.json').read_text())
assert [slide['n'] for slide in slides] == list(range(1, len(manifest) + 1))
for slide, entry in zip(slides, manifest):
    assert slide['title'] == entry['title'], f'Slide {slide["n"]}: title differs from manifest'
    if entry.get('kind') == 'video':
        assert slide['video'] == entry['video'] and slide['image'] == entry['poster']

content = '''<!doctype html>
<html lang="zh-Hant-TW"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Tracing an OpenGL Frame — OSSJP 2026</title>
<style>
*{box-sizing:border-box}[hidden]{display:none!important}
body{margin:0;background:#121a24;color:#e5edf6;font:18px/1.75 system-ui,sans-serif}
main{max-width:1800px;margin:auto}header{height:60px;display:flex;align-items:center;gap:12px;padding:8px 20px}
button,a{font:inherit;color:inherit;border:1px solid #526174;background:transparent;border-radius:6px;padding:3px 12px;cursor:pointer;text-decoration:none}
button:hover,a:hover{background:#33485e}#count{font-variant-numeric:tabular-nums;min-width:84px;text-align:center}
#title{margin-left:10px;flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#slide{display:block;max-width:100%;max-height:calc(100vh - 70px);width:auto;height:auto;margin:auto;background:white}
#video-slide{margin:0;padding:0 20px 12px;text-align:center}#video-title{margin:4px 0 12px;font-size:30px;line-height:1.4}
#video{display:block;max-width:100%;max-height:calc(100vh - 175px);width:auto;height:auto;margin:auto;background:#000}
#video-slide figcaption{margin:10px 0 0;font-size:16px}
#notes{display:none;max-width:1020px;margin:32px auto;padding:0 30px 50px;font-size:22px;line-height:1.95;color:#f0f4f8}
code{font-size:.91em;color:#a9d8ff;overflow-wrap:anywhere}#notes.open{display:block}
button:focus-visible,a:focus-visible,video:focus-visible{outline:3px solid #8cc8ff}
body:fullscreen header,body:fullscreen #notes,body:fullscreen #video-title,body:fullscreen figcaption{display:none}
body:fullscreen #slide{max-height:100vh}body:fullscreen #video-slide{padding:0;height:100vh;display:flex;align-items:center;justify-content:center}
body:fullscreen #video{max-height:100vh}
@media(max-width:900px){header{height:auto;flex-wrap:wrap}#title{display:none}#notes{font-size:19px}#video-title{font-size:24px}}
@media print{header,#notes,figcaption{display:none}body{background:white;color:#243346}#slide,#video{max-height:none}}
</style>
<main><header><button id="prev" aria-label="上一頁">←</button><span id="count"></span><button id="next" aria-label="下一頁">→</button><span id="title"></span><button id="toggle">逐字稿</button><button id="full">全螢幕</button><a id="edit">Excalidraw</a></header>
<img id="slide" alt="">
<figure id="video-slide" hidden><h1 id="video-title"></h1><video id="video" controls playsinline preload="metadata" tabindex="0" aria-label="四台 VM 的跨螢幕顯示錄影"><source id="video-source" type="video/mp4">此瀏覽器無法播放影片。</video><figcaption><a id="video-file">開啟影片</a></figcaption></figure>
<section id="notes" aria-label="本頁逐字稿"></section></main>
<script>
const slides=SLIDE_DATA;
let index=Math.min(slides.length-1,Math.max(0,Number(location.hash.slice(1)||1)-1));
const img=document.querySelector('#slide'),notes=document.querySelector('#notes');
const video=document.querySelector('#video'),videoSlide=document.querySelector('#video-slide');
function show(){
  const s=slides[index];
  video.pause();
  img.hidden=Boolean(s.video);videoSlide.hidden=!s.video;
  if(s.video){
    const source=document.querySelector('#video-source');
    video.poster=s.image;
    if(source.getAttribute('src')!==s.video){source.src=s.video;video.load();}
    document.querySelector('#video-title').textContent=s.title;
    document.querySelector('#video-file').href=s.video;
  }else{img.src=s.image;img.alt=s.title;}
  document.querySelector('#count').textContent=`${s.n} / ${slides.length}`;
  document.querySelector('#title').textContent=s.title;
  const edit=document.querySelector('#edit');edit.hidden=!s.edit;if(s.edit)edit.href=s.edit;
  notes.innerHTML=s.notes;history.replaceState(null,'',`#${s.n}`);
}
function move(delta){index=Math.min(slides.length-1,Math.max(0,index+delta));show();window.scrollTo(0,0);}
document.querySelector('#prev').onclick=()=>move(-1);
document.querySelector('#next').onclick=()=>move(1);
document.querySelector('#toggle').onclick=()=>notes.classList.toggle('open');
document.querySelector('#full').onclick=()=>document.fullscreenElement?document.exitFullscreen():document.body.requestFullscreen();
document.addEventListener('keydown',e=>{
  if(e.composedPath().includes(video)||e.target.isContentEditable||/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName))return;
  if(e.key===' '&&/^(BUTTON|A)$/.test(e.target.tagName))return;
  if(e.key===' '&&slides[index].video){e.preventDefault();if(video.paused)video.play().catch(()=>{});else video.pause();}
  else if(['ArrowRight','PageDown',' '].includes(e.key)){e.preventDefault();move(1);}
  else if(['ArrowLeft','PageUp'].includes(e.key)){e.preventDefault();move(-1);}
  else if(e.key==='Home'){index=0;show();}
  else if(e.key==='End'){index=slides.length-1;show();}
  else if(e.key.toLowerCase()==='n'){notes.classList.toggle('open');}
});
show();
</script></html>
'''
content = content.replace('SLIDE_DATA', json.dumps(slides, ensure_ascii=False).replace('</', '<\\/'))
(ROOT / 'slides.html').write_text(content)
print('Wrote local preview for', len(slides), 'slides')
