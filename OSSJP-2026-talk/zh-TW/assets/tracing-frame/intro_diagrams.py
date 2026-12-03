"""Opening diagrams for the Unified HMI frame-tracing talk."""

from pathlib import Path

from slide_canvas import C, Slide


def node(d, x, y, w, h, title, subtitle=None, kind="app", size=28, rounded=True):
    d.box(x, y, w, h, kind=kind, rounded=rounded)
    title_lines = len(title.split("\n"))
    title_height = size * 1.35 * title_lines
    block_height = title_height + (46 if subtitle else 0)
    top = y + (h - block_height) / 2
    d.text(title, x + 18, top, w - 36, size=size, bold=True, align="center")
    if subtitle:
        d.text(subtitle, x + 18, top + title_height + 12, w - 36,
               size=24, align="center")


def heading(d, text, x, y, w, kind="zone", size=28):
    d.text(text, x, y, w, size=size, bold=True, color=C[kind][0])


def cockpit():
    d = Slide(2, "為什麼車內需要 Unified HMI？")
    d.embed_image(Path(__file__).resolve().parents[2] / 'image.png',
                  50, 140, 1700, 790)
    return d.save()


def responsibilities():
    d = Slide(3, "Unified HMI：DDFW 安排執行與布局，RVGPU 傳送圖形工作")

    d.box(65, 140, 1670, 235, kind="ddfw")
    heading(d, "DDFW：決定在哪裡執行、畫面怎麼擺", 90, 158, 1540,
            kind="ddfw", size=30)
    node(d, 90, 225, 530, 105, "DDFW master",
         "節點／App 設定 ＋ virtual screen 布局", kind="ddfw", size=28)
    d.arrow([(620, 275), (800, 275)], kind="ddfw", width=4)
    d.text("計算布局", 640, 232, 140, size=24, color=C["ddfw"][0], align="center")
    d.text("目標布局：導航跨過兩個螢幕", 800, 200, 900,
           size=26, bold=True, align="center")
    for x, name in ((800, "左螢幕"), (1250, "右螢幕")):
        d.box(x, 245, 450, 80, kind="wayland", rounded=False)
        if name == "左螢幕":
            d.text(name, x + 20, 263, 180, size=24)
    d.box(1100, 259, 148, 48, kind="app", rounded=False)
    d.box(1252, 259, 148, 48, kind="app", rounded=False)
    d.text("導航左半", 1112, 269, 124, size=22, align="center")
    d.text("導航右半", 1264, 269, 124, size=22, align="center")
    d.text("右螢幕", 1500, 263, 180, size=24, align="right")
    # DDFW control stays around the outside of the graphics path.
    d.arrow([(745, 275), (745, 368), (1765, 368), (1765, 762)],
            kind="ddfw", dashed=True, width=3)
    d.text("② 啟動 renderer，配置各螢幕布局", 1050, 331, 650,
           size=22, color=C["ddfw"][0], align="center")
    d.arrow([(170, 330), (170, 390), (45, 390), (45, 532), (100, 532)],
            kind="ddfw", dashed=True, width=3)
    d.text("① 啟動／停止 App 與 RVGPU", 190, 380, 525,
           size=22, color=C["ddfw"][0])

    d.box(70, 420, 650, 450, kind="zone")
    heading(d, "Sender｜執行導航 App", 90, 438, 590, kind="kernel", size=30)
    node(d, 100, 500, 570, 65, "DDFW worker｜啟動／停止", kind="ddfw", size=26)
    node(d, 100, 600, 220, 110, "導航 App", "執行導航邏輯", kind="app", size=28)
    node(d, 440, 600, 230, 110, "rvgpu-wlproxy", "合成 App 畫面", kind="wlproxy", size=26)
    d.arrow([(210, 565), (210, 600)], kind="ddfw", dashed=True)
    d.arrow([(555, 565), (555, 600)], kind="ddfw", dashed=True)
    d.arrow([(320, 648), (440, 648)], kind="wayland", width=4)
    d.text("Wayland", 325, 605, 110, size=24, color=C["wayland"][0], align="center")
    d.arrow([(210, 710), (210, 760)], kind="mesa", width=4)
    d.arrow([(555, 710), (555, 760)], kind="mesa", width=4)
    d.text("各自的 GL 工作", 265, 718, 235, size=22, color=C["mesa"][0], align="center")
    node(d, 100, 760, 570, 100, "Mesa → virtio-gpu → proxy",
         "virtio-loopback 連接核心與 proxy", kind="mesa", size=28)

    # Each receiving node renders locally, then presents through local Wayland.
    for offset, side, part in ((0, "左", "左半部"), (295, "右", "右半部")):
        d.box(1000, 380 + offset, 730, 260, kind="zone")
        heading(d, f"Receiver｜{side}顯示端", 1020, 395 + offset, 650,
                kind="rvgpu", size=30)
        d.box(1030, 455 + offset, 350, 120, kind="rvgpu")
        d.text("rvgpu-renderer", 1048, 464 + offset, 314, size=28, bold=True, align="center")
        d.text("virglrenderer ＋ 本機 GPU\n合成、裁切、縮放", 1048, 508 + offset,
               314, size=22, align="center")
        node(d, 1455, 435 + offset, 245, 65, "DDFW worker", kind="ddfw", size=26)
        d.arrow([(1765, 467 + offset), (1700, 467 + offset)], kind="ddfw", dashed=True)
        d.arrow([(1455, 475 + offset), (1380, 475 + offset)], kind="ddfw", dashed=True)
        d.box(1455, 535 + offset, 245, 90, kind="wayland")
        d.text(f"Wayland → {side}螢幕", 1467, 545 + offset, 221, size=22,
               bold=True, align="center")
        d.box(1470, 583 + offset, 215, 30, kind="kernel", rounded=False)
        d.box(1600 if side == "左" else 1475, 587 + offset, 80, 22, kind="app", rounded=False)
        d.arrow([(1380, 530 + offset), (1420, 530 + offset),
                 (1420, 585 + offset), (1455, 585 + offset)], kind="wayland", width=4)
        d.text(f"依布局取導航{part}", 1045, 594 + offset, 320,
               size=23, align="center")
        d.arrow([(1455, 607 + offset), (1410, 607 + offset),
                 (1410, 555 + offset), (1380, 555 + offset)],
                kind="input", dashed=True)

    d.arrow([(670, 810), (920, 810), (920, 510), (1030, 510)], kind="rvgpu", width=5)
    d.arrow([(920, 810), (1030, 810)], kind="rvgpu", width=5)
    d.text("RVGPU\nGPU 命令\n資源資料", 790, 700, 120, size=24,
           color=C["rvgpu"][0], align="center")
    d.arrow([(1030, 560), (960, 560), (960, 940),
             (755, 940), (755, 680), (670, 680)], kind="input", dashed=True)
    d.arrow([(1030, 855), (960, 855)], kind="input", dashed=True)
    d.arrow([(440, 680), (320, 680)], kind="input", dashed=True)
    d.text("輸入回程", 788, 899, 140, size=24, color=C["input"][0], align="center")
    d.text("App 在來源端執行；接收端各自算繪，依 DDFW 布局顯示對應部分",
           85, 963, 1550, size=26)
    return d.save()


def build():
    return [cockpit(), responsibilities()]
