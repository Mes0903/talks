"""The demo's four VM roles and their shared host GPU execution path."""

import hashlib

from slide_canvas import C, Slide


LOGICAL_PAGE = 9
TITLE = "Demo 架構：四台 VM、兩張螢幕與主機 GPU"

# Keep the four-VM diagram's existing editable objects where their roles survive.
IDS = {
    "title": "text_fbe58b78a2eb",
    "rule": "line_e4902a7a28f8",
    "footer": "text_25c5645a8797",
    "sender1": "rectangle_71929c622bf9",
    "sender2": "rectangle_3c4ea2e1d5c2",
    "sender1-name": "text_bf1edc600639",
    "sender2-name": "text_7d25adddc984",
    "app1": "rectangle_2c67d6599911",
    "app2": "rectangle_f0ff8368a9b9",
    "app1-title": "text_867febeedba9",
    "app2-title": "text_e708b2e02088",
    "app1-line0": "text_ccd3fe355122",
    "app2-line0": "text_a70a2e7ce978",
    "app1-line1": "text_74948cac4167",
    "app2-line1": "text_b5c02781a225",
    "transmit1": "rectangle_aa4484865cf4",
    "transmit2": "rectangle_277bfe374839",
    "app-handoff1": "arrow_7fd7f3f43309",
    "app-handoff2": "arrow_a1adf7ff555c",
    "receiver3": "rectangle_8a1253ae27c4",
    "receiver4": "rectangle_cdd820d151ba",
    "receiver3-name": "text_3507fb7fb610",
    "receiver4-name": "text_6c48ed3cbc21",
    "renderer3": "rectangle_b51e2d73feb4",
    "renderer4": "rectangle_2036927c311d",
    "renderer3-title": "text_69803851f714",
    "renderer4-title": "text_fc0ec7d21b38",
    "display3": "rectangle_abb94f20b6d1",
    "display4": "rectangle_f27baa754416",
    "display-handoff3": "arrow_ea5e2ca58a1b",
    "display-handoff4": "arrow_ae09957aeb51",
    "network1-left": "arrow_5e7ef6234e20",
    "network1-right": "arrow_7ac7d132909d",
    "network2-left": "arrow_4a116338455f",
    "network2-right": "arrow_aacdac12be50",
    "network-label": "text_a7182fdfa710",
}


def _id(key):
    return IDS.get(key, "demo_" + hashlib.sha256(key.encode()).hexdigest()[:16])


def _label(d, key, value, x, y, width, **kwargs):
    before = len(d.elements)
    d.text(value, x, y, width, **kwargs)
    for index, element in enumerate(d.elements[before:]):
        element["id"] = _id(key if index == 0 else f"{key}-{index}")


def _box(d, key, x, y, width, height, **kwargs):
    d.box(x, y, width, height, **kwargs)
    d.elements[-1]["id"] = _id(key)


def _card(d, key, x, y, width, height, title, lines, kind, rounded=True):
    _box(d, key, x, y, width, height, kind=kind, rounded=rounded)
    _label(d, f"{key}-title", title, x + 18, y + 14, width - 36,
           size=27, bold=True)
    for index, value in enumerate(lines):
        _label(d, f"{key}-line{index}", value, x + 18, y + 57 + index * 35,
               width - 36, size=23)


def _arrow(d, key, points, kind="rvgpu", width=4):
    d.arrow(points, kind=kind, width=width)
    d.elements[-1]["id"] = _id(key)


def build():
    d = Slide(LOGICAL_PAGE, TITLE)
    for element, key in zip(d.elements, ("title", "rule", "footer")):
        element["id"] = _id(key)

    for vm, x, app in ((1, 65, "App A"), (2, 935, "App B")):
        _box(d, f"sender{vm}", x, 145, 800, 235, kind="zone")
        _label(d, f"sender{vm}-name", f"VM{vm}｜Sender", x + 22, 160, 300,
               size=29, bold=True)
        _box(d, f"ddfw{vm}", x + 325, 155, 450, 44, kind="ddfw")
        role = "DDFW master ＋ worker" if vm == 1 else "DDFW worker"
        _label(d, f"ddfw{vm}-name", role, x + 340, 163, 420, size=24,
               color=C["ddfw"][0], align="center")
        _card(d, f"app{vm}", x + 25, 215, 250, 140, app,
              ("GL / EGL / Mesa", "App log / SSH"), "app")
        _card(d, f"transmit{vm}", x + 325, 215, 450, 140,
              "rvgpu-wlproxy + Mesa",
              ("virtio-gpu driver → loopback", "→ rvgpu-proxy"), "wlproxy")
        _arrow(d, f"app-handoff{vm}", [(x + 275, 285), (x + 325, 285)],
               kind="wayland", width=3)
        _label(d, f"app-submit{vm}", "提交", x + 280, 246, 40,
               size=18, color=C["wayland"][0], align="center")

    _label(d, "network-label", "兩路 App 的 GPU 命令與資源，都送到兩個接收端",
           680, 397, 790, size=25, align="center", color=C["rvgpu"][0])

    for vm, x, half, extent in (
        (3, 65, "左半部", "x = 0–959"),
        (4, 935, "右半部", "x = 960–1919"),
    ):
        _box(d, f"receiver{vm}", x, 505, 800, 290, kind="zone")
        _label(d, f"receiver{vm}-name", f"VM{vm}｜Receiver", x + 22, 522, 440,
               size=29, bold=True)
        _label(d, f"ddfw{vm}-name", "DDFW worker", x + 515, 526, 260,
               size=24, color=C["ddfw"][0], align="center")
        _card(d, f"renderer{vm}", x + 25, 565, 420, 140, "rvgpu-renderer",
              ("兩個 worker：virglrenderer → GL", "共用合成程式：OpenGL"), "rvgpu")
        _card(d, f"display{vm}", x + 490, 565, 285, 140, "Weston / 螢幕",
              ("960 × 540", extent), "wayland", rounded=False)
        _arrow(d, f"display-handoff{vm}", [(x + 445, 635), (x + 490, 635)],
               kind="wayland", width=3)
        _box(d, f"guest-mesa{vm}", x + 25, 745, 420, 40, kind="mesa")
        _label(d, f"guest-mesa{vm}-name", "VM 內 Mesa → virtio-gpu driver",
               x + 35, 752, 400, size=23, align="center", color=C["mesa"][0])
        _arrow(d, f"guest-gl{vm}", [(x + 235, 705), (x + 235, 745)], kind="mesa")
        _label(d, f"virtual-screen{vm}", f"Virtual screen {half}",
               x + 490, 748, 285, size=23, color=C["wayland"][0], align="center")

    # Manual orthogonal polylines stay stable when reopened and moved.
    _arrow(d, "network1-left", [(625, 380), (625, 445), (420, 445), (420, 565)])
    _arrow(d, "network1-right", [(625, 445), (1290, 445), (1290, 565)])
    _arrow(d, "network2-left", [(1515, 380), (1515, 470), (490, 470), (490, 565)])
    _arrow(d, "network2-right", [(1515, 470), (1360, 470), (1360, 565)])

    _box(d, "host", 65, 825, 1670, 135, kind="mesa")
    _label(d, "host-name", "主機 Host", 1430, 834, 280, size=24,
           color=C["mesa"][0], align="right")
    _box(d, "qemu-device", 90, 870, 570, 75, kind="kernel")
    _label(d, "qemu-device-name", "QEMU VirtIO-GPU GL", 108, 875, 534,
           size=27, bold=True, align="center")
    _label(d, "qemu-instance", "VM3、VM4 各自的 QEMU 裝置後端", 108, 914, 534,
           size=20, align="center")
    _box(d, "host-virgl", 730, 870, 510, 75, kind="mesa")
    _label(d, "host-virgl-name", "QEMU 的 virglrenderer", 748, 891, 474,
           size=27, bold=True, align="center")
    _box(d, "physical-gpu", 1320, 870, 390, 75, kind="mesa")
    _label(d, "physical-gpu-name", "主機實體 GPU", 1338, 891, 354,
           size=29, bold=True, align="center")
    _arrow(d, "guest3-host", [(300, 785), (300, 870)], kind="mesa")
    _arrow(d, "guest4-host", [(1170, 785), (1170, 810), (600, 810), (600, 870)],
           kind="mesa")
    _arrow(d, "host-decode", [(660, 907.5), (730, 907.5)], kind="mesa")
    _arrow(d, "host-execute", [(1240, 907.5), (1320, 907.5)], kind="mesa")
    return d.save()
