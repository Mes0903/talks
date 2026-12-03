"""DDFW control and receiver rendering component introductions."""

from foundations import node
from slide_canvas import C, INK, MUTED, Slide


def _label(d, title, x, y, w, size=24, kind=None, center=False):
    d.text(title, x, y, w, size=size, bold=True,
           color=C[kind][0] if kind else INK,
           align="center" if center else "left")


def build_ddfw():
    d = Slide(5, "DDFW：把整體布局轉成各接收端的安排")

    d.box(50, 135, 445, 185, kind="zone")
    _label(d, "設定與操作", 70, 151, 405, size=28)
    d.text("JSON：節點、螢幕、App、啟動方式\n操作：啟動、移動、縮放、停止",
           70, 204, 405, size=23)
    d.arrow([(495, 225), (570, 225)], kind="ddfw", width=4)

    d.box(570, 135, 1180, 185, kind="ddfw")
    _label(d, "DDFW master｜掌握整體節點、App 與 virtual screen", 595, 150,
           1130, size=29, kind="ddfw")
    node(d, 595, 210, 500, 95, "生命週期：在哪裡啟停哪些程式",
         "安排各節點的 App 與 RVGPU 模組", kind="ddfw", size=24)
    node(d, 1140, 210, 585, 95, "布局：App 在整張虛擬螢幕的位置",
         "把整體安排送給相關節點", kind="ddfw", size=24)

    d.box(50, 370, 1110, 255, kind="zone")
    _label(d, "Virtual screen｜把兩個螢幕放進同一張座標空間", 70, 382,
           1070, size=27, kind="ddfw")
    d.text("例：兩個 800 × 450 螢幕；App 的位置 (500, 80)，大小 600 × 300",
           70, 428, 1070, size=23)
    d.box(90, 475, 480, 120, kind="kernel", rounded=False)
    d.box(570, 475, 480, 120, kind="kernel", rounded=False)
    d.text("左側接收端：全域 x = 0…799", 100, 480, 450, size=23)
    d.text("右側接收端：全域 x = 800…1599", 585, 480, 450, size=23)
    d.box(390, 523, 360, 60, kind="app", rounded=False)
    d.pixel_grid(400, 537, 16, 1, cell_size=20, kind="app")
    d.text("App 左半部", 260, 550, 120, size=23, color=C["app"][0])
    d.text("App 右半部", 765, 550, 220, size=23, color=C["app"][0])
    d.arrow([(1430, 305), (1430, 345), (605, 345), (605, 370)],
            kind="ddfw", dashed=True, width=3)

    d.box(1220, 370, 530, 255, kind="ddfw")
    _label(d, "傳送端的 DDFW worker", 1240, 385, 490, size=27, kind="ddfw")
    d.text("接到啟動安排，建立 App 的執行環境", 1240, 440, 490, size=23)
    node(d, 1240, 490, 490, 106, "App ＋ wlproxy ＋ proxy",
         "啟動、參數、環境變數、停止", kind="app", size=26)
    d.arrow([(845, 305), (845, 335), (1485, 335), (1485, 370)],
            kind="ddfw", dashed=True, width=3)

    for x, title, source, destination, side in (
        (50, "左側接收端的 DDFW worker", "來源：App 的左半部（x = 0，寬 300）",
         "目的：當地螢幕（x = 500，y = 80）", "left"),
        (925, "右側接收端的 DDFW worker", "來源：App 的右半部（x = 300，寬 300）",
         "目的：當地螢幕（x = 0，y = 80）", "right"),
    ):
        d.box(x, 695, 825, 240, kind="ddfw")
        _label(d, title, x + 20, 708, 785, size=27, kind="ddfw")
        d.text("換算來源／目的矩形，送出當地布局 JSON", x + 20, 755, 785, size=24)
        d.text(source, x + 20, 798, 575, size=23)
        d.text(destination, x + 20, 836, 575, size=23)
        d.text("交給接收端合成程式", x + 20, 887, 785, size=24,
               bold=True, color=C["rvgpu"][0])
        # A hard-edged screen with a visible occupied region shows the result.
        sx = x + 625
        d.box(sx, 795, 170, 100, kind="kernel", rounded=False)
        occupied_x = sx + 106 if side == "left" else sx
        d.box(occupied_x, 815, 64, 60, kind="app", rounded=False)
        d.pixel_grid(occupied_x + 2, 817, 3, 3, cell_size=18, kind="app")

    d.arrow([(390, 625), (390, 695)], kind="ddfw", dashed=True, width=4)
    d.arrow([(820, 625), (820, 655), (1335, 655), (1335, 695)],
            kind="ddfw", dashed=True, width=4)
    d.text("整體位置 → 各顯示端要取的影像範圍，以及要畫到的螢幕位置",
           80, 960, 1640, size=25, align="center", color=C["ddfw"][0])
    return d.save()


def _worker(d, y, source):
    d.box(410, y, 600, 230, kind="rvgpu")
    _label(d, f"{source} 的 rendering worker", 430, y + 12, 560,
           size=27, kind="rvgpu")
    node(d, 430, y + 65, 235, 65, "virglrenderer", kind="rvgpu", size=26)
    node(d, 725, y + 65, 260, 65, "當地 GL 實作／GPU", kind="mesa", size=23)
    d.arrow([(665, y + 98), (725, y + 98)], kind="rvgpu", width=4)
    d.text("執行 App 與 wlproxy 的兩批 GL 工作", 430, y + 143, 555, size=23)
    d.box(430, y + 182, 555, 40, kind="wlproxy", rounded=False)
    _label(d, "scanout 選用的 wlproxy 合成輸出", 440, y + 188, 535,
           size=23, center=True)


def build_renderer():
    d = Slide(6, "rvgpu-renderer：執行遠端工作，合成接收端畫面")

    d.box(390, 135, 1360, 640, kind="zone")
    _label(d, "一個接收端的 rvgpu-renderer｜每路連線一個 worker，共用一個接收端合成程式",
           410, 151, 1320, size=26, kind="rvgpu")

    for y, source in ((220, "App A"), (500, "App B")):
        node(d, 45, y, 290, 105, f"{source} 的 proxy",
             "命令＋資源資料", kind="rvgpu", size=27)
        d.arrow([(335, y + 52), (410, y + 52)], kind="rvgpu", width=4)
    _worker(d, 210, "App A")
    _worker(d, 490, "App B")

    d.box(1150, 210, 570, 510, kind="rvgpu")
    _label(d, "共用的接收端合成程式", 1170, 222, 530, size=28,
           kind="rvgpu")
    d.text("依布局取樣、縮放、擺放與混合", 1170, 264, 530, size=24)

    for y, source, kind in ((315, "App A", "app"), (515, "App B", "wlproxy")):
        d.box(1180, y, 195, 105, kind=kind, rounded=False)
        d.text(f"{source} 的共享影像", 1188, y + 10, 179, size=22, bold=True,
               align="center")
        d.pixel_grid(1190, y + 47, 8, 2, cell_size=21, kind=kind)
    d.arrow([(1010, 412), (1090, 412), (1090, 368), (1180, 368)],
            kind="rvgpu", width=4)
    d.arrow([(1010, 692), (1090, 692), (1090, 568), (1180, 568)],
            kind="rvgpu", width=4)
    d.text("複製到\n共享 buffer\n等待 fence\n完成後通知", 1012, 440, 122,
           size=22, color=C["rvgpu"][0], align="center")

    d.box(1460, 405, 235, 170, kind="kernel", rounded=False)
    _label(d, "接收端的合成輸出", 1470, 416, 215, size=22, center=True)
    d.box(1475, 465, 95, 85, kind="app", rounded=False)
    d.box(1570, 465, 110, 85, kind="wlproxy", rounded=False)
    d.pixel_grid(1480, 478, 4, 3, cell_size=20, kind="app")
    d.pixel_grid(1578, 478, 4, 3, cell_size=20, kind="wlproxy")
    d.arrow([(1375, 368), (1415, 368), (1415, 465), (1460, 465)],
            kind="rvgpu", width=4)
    d.arrow([(1375, 568), (1415, 568), (1415, 525), (1460, 525)],
            kind="rvgpu", width=4)

    node(d, 45, 710, 290, 110, "DDFW worker",
         "來源／目的矩形", kind="ddfw", size=28)
    d.arrow([(335, 765), (1140, 765), (1140, 300), (1150, 300)],
            kind="ddfw", dashed=True, width=3)
    d.text("當地布局 JSON", 650, 724, 330, size=23, color=C["ddfw"][0])
    d.text("單一輸出視窗，交給當地顯示系統", 1170, 640, 530, size=24)
    d.text("輸入：依布局選出來源 App 與 worker", 1170, 678, 530,
           size=23, color=C["input"][0])

    node(d, 450, 835, 710, 100, "當地 Wayland 顯示系統（例如 Weston）",
         "把 renderer 的視窗與當地其他內容一起顯示", kind="wayland", size=27)
    d.box(1310, 825, 400, 110, kind="kernel", rounded=False)
    _label(d, "接收端螢幕", 1330, 838, 360, size=28, center=True)
    d.pixel_grid(1400, 880, 5, 2, cell_size=22, kind="app")
    d.pixel_grid(1510, 880, 5, 2, cell_size=22, kind="wlproxy")
    d.arrow([(1575, 720), (1575, 800), (805, 800), (805, 835)],
            kind="wayland", width=4)
    d.arrow([(1160, 875), (1310, 875)], kind="kernel", width=4)
    d.arrow([(1160, 905), (1245, 905), (1245, 720)], kind="input", width=3)
    d.text("輸入", 1172, 838, 70, size=22, color=C["input"][0])
    d.arrow([(1150, 650), (1010, 650)], kind="input", width=3)
    d.arrow([(410, 650), (365, 650), (365, 595), (335, 595)],
            kind="input", width=3)
    d.text("輸入回程：選中哪一路，就交回哪一路 proxy", 50, 949, 1700,
           size=25, color=C["input"][0], align="center")
    return d.save()


def build():
    return [build_ddfw(), build_renderer()]
