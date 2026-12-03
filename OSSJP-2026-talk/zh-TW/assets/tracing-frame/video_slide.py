"""Metadata for the recorded demonstration slide."""

LOGICAL_PAGE = 107
TITLE = 'Demo 錄影：跨螢幕顯示'
VIDEO = '../assets/demo/four-vm-demo.mp4'
POSTER = '../assets/demo/four-vm-demo-poster.jpg'


def manifest_entry(page):
    return {
        'page': page,
        'logical_page': LOGICAL_PAGE,
        'title': TITLE,
        'kind': 'video',
        'video': VIDEO,
        'poster': POSTER,
        'elements': 0,
        'text_bounds': [],
    }
