"""Sender component diagrams used during the four-VM frame trace."""

from pathlib import Path

import slide_canvas
from foundations import image, node
from slide_canvas import C, Slide


def build_wlproxy():
    d = Slide(108, "rvgpu-wlproxy：接收 App 內容，產生自己的合成輸出")

    d.box(55, 150, 340, 685, kind="app")
    d.text("App｜Wayland client", 75, 167, 300, size=28, bold=True)
    image(d, 80, 590, 290, 180, "App 畫出的影像", kind="app")
    node(d, 80, 425, 290, 125, "自己的 GL context",
         "更新視窗內容", kind="mesa", size=26)
    d.arrow([(225, 550), (225, 590)], kind="mesa", width=3)
    node(d, 80, 235, 290, 125, "提交內容與狀態",
         "接收設定與輸入事件", kind="wayland", size=26)

    d.box(495, 150, 900, 685, kind="wlproxy")
    d.text("wlproxy 行程｜sender 的 Wayland server", 520, 167, 845,
           size=29, bold=True, color=C["wlproxy"][0])
    node(d, 525, 230, 840, 125, "管理各個 surface 的狀態",
         "已提交的 buffer、位置與堆疊、輸入焦點", kind="wayland", size=28)
    d.arrow([(370, 292), (525, 292)],
            kind="wayland", width=4)
    d.text("Wayland", 400, 250, 100, size=22, color=C["wayland"][0])
    image(d, 525, 425, 270, 165, "App 影像的 texture", kind="app")
    d.arrow([(370, 680), (435, 680), (435, 500), (525, 500)],
            kind="wayland", width=4)
    d.text("匯入", 445, 540, 70, size=22,
           color=C["wayland"][0])
    d.arrow([(660, 355), (660, 425)], kind="wayland", width=3)

    node(d, 900, 425, 465, 125, "自己的 GL context ＋ Mesa",
         "取樣 App 的影像，發出合成工作", kind="mesa", size=26)
    d.arrow([(795, 500), (900, 500)], kind="app", width=4)
    d.text("取樣", 810, 455, 80, size=24)
    image(d, 1035, 625, 330, 170, "wlproxy 的合成輸出", kind="wlproxy")
    d.arrow([(1130, 550), (1130, 625)], kind="wlproxy", width=4)
    d.text("寫入另一份輸出影像", 1150, 576, 215, size=23,
           color=C["wlproxy"][0])
    node(d, 525, 650, 395, 145, "GBM / KMS 虛擬輸出",
         "選用這份合成結果的 resource", kind="kernel", size=26)
    d.arrow([(1035, 735), (920, 735)], kind="kernel", width=3)

    d.box(1460, 150, 285, 685, kind="rvgpu")
    d.text("送往接收端", 1480, 170, 245, size=29, bold=True)
    node(d, 1480, 285, 245, 145, "虛擬 GPU",
         "Linux driver\nvirtio-loopback", kind="kernel", size=26)
    node(d, 1480, 535, 245, 90, "rvgpu-proxy", kind="rvgpu", size=27)
    node(d, 1480, 705, 245, 95, "receiver GPU",
         "執行繪圖與合成", kind="rvgpu", size=26)
    d.arrow([(1295, 425), (1295, 395), (1425, 395), (1425, 350), (1480, 350)],
            kind="mesa", width=4)
    d.text("GL 工作", 1305, 358, 80, size=22, color=C["mesa"][0])
    d.arrow([(725, 795), (725, 855), (1435, 855), (1435, 395), (1480, 395)],
            kind="kernel", width=3)
    d.arrow([(1602, 430), (1602, 535)], kind="rvgpu", width=4)
    d.arrow([(1602, 625), (1602, 705)], kind="rvgpu", width=4)
    d.text("網路", 1630, 651, 95, size=24, color=C["rvgpu"][0])
    d.text("圖中的來源與輸出影像，皆由接收端 GPU 執行 GL 工作來更新。",
           75, 873, 1650, size=25, color=C["rvgpu"][0], align="center")

    d.box(55, 915, 1690, 50, kind="input", rounded=False)
    d.text("輸入回程：receiver → proxy → uinput → libinput → wlproxy → Wayland → App",
           75, 923.75, 1650, size=25, color=C["input"][0], align="center")
    return d.save()


def build_proxy():
    d = Slide(109, "rvgpu-proxy：把虛擬 GPU 裝置接到遠端 renderer")
    d.text("傳送端保留標準 Linux 圖形介面，proxy 在裝置佇列與網路之間搬運請求。",
           75, 135, 1650, size=28, align="center")

    d.box(55, 205, 560, 690, kind="zone")
    d.text("Sender｜使用者空間", 75, 223, 520, size=28, bold=True)
    node(d, 85, 290, 500, 110, "App / wlproxy",
         "各自使用 Mesa 產生 GL 工作", kind="app", size=29)
    node(d, 85, 470, 500, 110, "Mesa VirGL driver ＋ DRM winsys",
         "編碼 VirGL 命令，經 DRM 提交", kind="mesa", size=25)
    d.arrow([(335, 400), (335, 470)], kind="mesa", width=4)

    d.box(665, 205, 500, 690, kind="kernel")
    d.text("Sender｜核心空間", 685, 223, 460, size=28, bold=True)
    node(d, 695, 290, 440, 110, "Linux virtio-gpu driver",
         "封裝 VirtIO-GPU 裝置請求", kind="kernel", size=27)
    node(d, 695, 470, 440, 125, "virtqueues｜共享佇列",
         "傳送端驅動程式與 proxy 共用記憶體", kind="kernel", size=27)
    node(d, 695, 665, 440, 125, "virtio-loopback driver",
         "建立虛擬 GPU 裝置\n將裝置端接到使用者空間", kind="kernel", size=26)
    d.arrow([(535, 470), (535, 445), (640, 445), (640, 345), (695, 345)],
            kind="kernel", width=4)
    d.text("DRM ioctl", 450, 410, 150, size=23, color=C["kernel"][0])
    d.arrow([(915, 400), (915, 470)], kind="kernel", width=4)
    d.arrow([(915, 595), (915, 665)], kind="kernel", width=4)

    # The proxy is a sender process, on the user side of /dev/virtio-lo.
    node(d, 85, 635, 500, 165, "rvgpu-proxy",
         "/dev/virtio-lo\n讀取請求與資源資料\n送出命令，回填回覆與完成通知", kind="rvgpu", size=30)
    d.arrow([(695, 705), (585, 705)], kind="rvgpu", width=4)
    d.arrow([(585, 765), (695, 765)], kind="kernel", width=3)
    d.text("網路回程：資源資料、fence 完成", 715, 810, 420,
           size=23, color=C["kernel"][0])

    d.box(1335, 205, 410, 690, kind="rvgpu")
    d.text("Receiver", 1355, 225, 370, size=30, bold=True)
    node(d, 1360, 300, 360, 130, "rvgpu-renderer",
         "處理裝置請求\n交給 virglrenderer 執行", kind="rvgpu", size=29)
    image(d, 1375, 550, 330, 170, "接收端的影像資源", kind="rvgpu")
    d.arrow([(1540, 430), (1540, 550)], kind="rvgpu", width=4)
    d.text("GPU 更新像素", 1570, 478, 150, size=23)
    d.text("renderer 依虛擬輸出設定\n選取資源，再合成當地畫面", 1360, 770,
           360, size=24, align="center")

    d.arrow([(335, 800), (335, 940), (1245, 940), (1245, 345), (1360, 345)],
            kind="rvgpu", width=4)
    d.text("去程：GPU 命令、資源內容與虛擬輸出更新", 400, 900, 780,
           size=25, color=C["rvgpu"][0], align="center")
    d.text("網路", 1195, 292, 100, size=26, color=C["rvgpu"][0], align="center")
    d.arrow([(1360, 405), (1285, 405), (1285, 850), (550, 850), (550, 800)],
            kind="kernel", width=3)
    d.text("回覆裝置請求\n通知核心驅動程式", 85, 810, 240,
           size=23, color=C["kernel"][0])

    d.box(115, 955, 1570, 45, kind="input", rounded=False)
    d.text("輸入回程：receiver → proxy → uinput → wlproxy → Wayland → App",
           135, 963, 1530, size=25, color=C["input"][0], align="center")
    return d.save()


def build(output_dir=None):
    previous = slide_canvas.OUT
    if output_dir is not None:
        slide_canvas.OUT = Path(output_dir)
        slide_canvas.OUT.mkdir(parents=True, exist_ok=True)
    try:
        return [build_wlproxy(), build_proxy()]
    finally:
        slide_canvas.OUT = previous
