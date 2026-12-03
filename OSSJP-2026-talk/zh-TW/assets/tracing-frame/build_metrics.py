"""Count the current manuscript and retain the existing page timing budgets."""
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
metrics_path = OUT / 'speaking-length.json'
metrics = json.loads(metrics_path.read_text())
seconds = {item['logical_page']: item['seconds'] for item in metrics['slides']}
if 107 not in seconds:
    # The short film replaces part of the nearby architecture walkthrough.
    seconds.update({6: 50, 7: 25, 8: 50, 9: 40, 10: 30, 107: 65})
if 105 in seconds:
    # Move the former image preview's time to the two expanded explanations.
    seconds[106] += 20
    seconds[17] += seconds.pop(105) - 20
if 106 in seconds:
    # Explain EGL while preparing, submitting, and importing the demo's image.
    seconds[12] += 30
    seconds[16] += 45
    seconds[17] += seconds.pop(106) - 75
if 4 in seconds:
    # Use the repeated remote overview's time for the general window-system recap.
    seconds[10] += seconds.pop(4)
if 7 in seconds:
    # Introduce component responsibilities before tracing their implementation.
    seconds.pop(7)
    seconds[5] += 10
    seconds[6] += 15
    seconds[108] = 60
    seconds[109] = 60
    for logical, reduction in {16: 30, 17: 30, 19: 20,
                               13: 10, 15: 10, 18: 10, 23: 10}.items():
        seconds[logical] -= reduction

order = json.loads((OUT / 'page-order.json').read_text())
if 25 in seconds and 25 not in order:
    # Use the input walkthrough's time for the frame recap and demo explanation.
    removed = seconds.pop(25)
    seconds[26] += 25
    seconds[27] += removed - 40
    seconds[28] += 15
if 27 in seconds and 27 not in order:
    # Use the live walkthrough's time for the VM setup and traced handoffs.
    removed = seconds.pop(27)
    for logical in (12, 16, 17, 19, 28):
        seconds[logical] += removed // 5
    seconds[28] += removed % 5
if 110 not in seconds:
    # The dedicated device-interface introduction replaces repeated context.
    seconds[110] = 90
    for logical in (101, 8, 109, 28, 16, 17):
        seconds[logical] -= 15
if 28 in seconds and 28 not in order:
    # Keep the two architecture pages' planning budget on their merged page.
    seconds[9] += seconds.pop(28)
if 111 in order and 111 not in seconds:
    # Split the retained closing budget with the moved follow-up topics.
    seconds[111] = seconds[29] * 3 // 5
    seconds[29] -= seconds[111]
source = (ROOT / 'ossjp-2026-opengl-frame-transcript.md').read_text()
sections = list(re.finditer(r'^## (\d+)｜([^\n]+)\n+(.*?)(?=^## |\Z)',
                            source, re.M | re.S))
assert len(sections) == len(order)
slides = []
for page, (logical, section) in enumerate(zip(order, sections), 1):
    assert int(section[1]) == page
    _, body = section[3].strip().split('\n\n', 1)
    spoken = re.sub(r'`([^`]+)`', r'\1', body)
    spoken = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', spoken)
    item = {
        'page': page,
        'logical_page': logical,
        'seconds': seconds[logical],
        'nonspace': len(re.sub(r'\s', '', spoken)),
        'cjk': len(re.findall(r'[\u3400-\u9fff]', spoken)),
        'latin_tokens': len(re.findall(r'[A-Za-z][A-Za-z0-9_]*', spoken)),
    }
    if logical == 107:
        item.update(planned_narration_seconds=25, planned_video_seconds=15)
    slides.append(item)

planned_talk_seconds = sum(item['seconds'] for item in slides if item['logical_page'] != 30)
assert seconds[30] == 180
metrics.update(
    timing_basis='planning_estimate_not_measured',
    timing_note='各頁秒數沿用既有規劃預算，並非實際念稿計時。影片長度為 15 秒，旁白可與影片重疊；目標演講 37 分鐘，問答另留 3 分鐘。',
    target_talk_seconds=2220,
    talk_seconds=planned_talk_seconds,
    qa_seconds=180,
    spoken_nonspace=sum(item['nonspace'] for item in slides),
    spoken_cjk=sum(item['cjk'] for item in slides),
    spoken_latin_tokens=sum(item['latin_tokens'] for item in slides),
    slides=slides,
)
metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + '\n')
minutes, remainder = divmod(planned_talk_seconds, 60)
print(f'Updated {len(slides)} pages: retained timing budget {minutes}:{remainder:02d} + Q&A 3:00')
