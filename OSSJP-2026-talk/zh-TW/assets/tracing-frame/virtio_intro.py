"""Introduce the VirtIO-GPU device interface before the RVGPU overview."""

from foundations import node
from slide_canvas import C, Slide


LOGICAL_PAGE = 110
TITLE = "VirtIO-GPU：驅動程式與裝置後端的共同介面"


def build():
    d = Slide(LOGICAL_PAGE, TITLE)
    d.text("核心驅動與裝置後端依照同一套介面交換請求，下面以 VirGL 3D 路徑為例。",
           70, 135, 1660, size=27)

    node(d, 70, 205, 335, 155, "App / Mesa",
         "GL 工作\n編成 VirGL 命令", kind="mesa", size=30, rounded=False)
    node(d, 475, 205, 390, 155, "Linux virtio-gpu driver",
         "核心中的裝置前端\n3D 提交可攜帶 VirGL", kind="kernel", size=27,
         rounded=False)
    node(d, 935, 205, 285, 155, "virtqueue",
         "共享佇列\n請求與處理回覆", kind="kernel", size=30, rounded=False)
    node(d, 1290, 205, 440, 155, "裝置後端 backend",
         "處理資源與顯示操作\n將 3D 工作交給繪圖實作", kind="rvgpu", size=29,
         rounded=False)
    for start, end in ((405, 475), (865, 935), (1220, 1290)):
        d.arrow([(start, 282.5), (end, 282.5)], kind="kernel", width=4)
    d.text("DRM", 405, 243, 70, size=21, align="center", color=C["kernel"][0])
    d.text("請求", 865, 243, 70, size=23, align="center", color=C["kernel"][0])

    d.box(70, 390, 1660, 65, kind="zone", rounded=False)
    d.text("VirGL：3D 繪圖命令的編碼", 90, 408, 480, size=24,
           color=C["mesa"][0], align="center")
    d.text("VirtIO-GPU：資源／顯示／3D 請求", 620, 408, 590, size=24,
           color=C["kernel"][0], align="center")
    d.text("virtqueue：請求與回覆的佇列", 1240, 408, 470, size=24,
           color=C["kernel"][0], align="center")

    d.box(60, 500, 810, 360, kind="zone", rounded=False)
    d.text("一般 QEMU VM｜VirGL 路徑", 80, 516, 770, size=29, bold=True)
    node(d, 90, 570, 250, 140, "virtio-gpu driver",
         "VM 核心中的驅動\n送出裝置請求", kind="kernel", size=26, rounded=False)
    node(d, 425, 570, 420, 140, "QEMU 裝置後端",
         "在主機的 QEMU 行程裡\nvirglrenderer 解讀 VirGL", kind="rvgpu", size=29,
         rounded=False)
    d.arrow([(340, 640), (425, 640)], kind="kernel", width=4)
    d.text("請求", 345, 599, 75, size=23, align="center", color=C["kernel"][0])
    node(d, 425, 760, 420, 65, "主機 GPU", kind="mesa", size=30, rounded=False)
    d.arrow([(635, 710), (635, 760)], kind="mesa", width=4)
    d.text("GL 工作", 660, 719, 150, size=23, color=C["mesa"][0])
    d.text("驅動在 VM\n裝置後端在主機", 90, 749, 280, size=25)

    d.box(930, 500, 810, 360, kind="zone", rounded=False)
    d.text("Unified HMI｜loopback 接到遠端", 950, 516, 770, size=29, bold=True)
    node(d, 950, 570, 225, 140, "virtio-gpu",
         "傳送端核心\n裝置驅動程式", kind="kernel", size=27, rounded=False)
    node(d, 1225, 570, 220, 140, "loopback",
         "傳送端核心\n裝置端接到 proxy", kind="kernel", size=27, rounded=False)
    node(d, 1495, 570, 225, 140, "rvgpu-proxy",
         "傳送端使用者空間\n讀取裝置請求", kind="rvgpu", size=25, rounded=False)
    d.arrow([(1175, 640), (1225, 640)], kind="kernel", width=4)
    d.arrow([(1445, 640), (1495, 640)], kind="rvgpu", width=4)
    node(d, 1195, 745, 525, 100, "接收端 renderer ＋ GPU",
         "virglrenderer 解讀 VirGL", kind="rvgpu", size=29, rounded=False)
    d.arrow([(1607.5, 710), (1607.5, 745)], kind="rvgpu", width=4)
    d.text("TCP", 1630, 714, 75, size=21, color=C["rvgpu"][0])
    d.text("同一套裝置請求\n接到不同的處理後端", 950, 758, 235, size=23)

    sources = (
        ("OASIS VirtIO 1.3 §5.7",
         "https://docs.oasis-open.org/virtio/virtio/v1.3/virtio-v1.3.html"),
        ("QEMU VirtIO GPU",
         "https://www.qemu.org/docs/master/system/devices/virtio/virtio-gpu.html"),
        ("Unified HMI virtio-loopback",
         "https://github.com/unified-hmi/virtio-loopback-driver"),
    )
    for index, (label, url) in enumerate(sources):
        d.text(f"{label}｜{url}", 70, 887 + index * 26, 1660, size=18,
               color=C["wayland"][0])
        d.elements[-1]["link"] = url
        d.svg[-1] = f'<a href="{url}">{d.svg[-1]}</a>'

    return d.save()
