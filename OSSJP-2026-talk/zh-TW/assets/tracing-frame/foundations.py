"""OpenGL and Wayland roles that precede the RVGPU frame trace."""

from slide_canvas import C, Slide


def node(d, x, y, w, h, title, body="", kind="mesa", size=27, rounded=True):
    title_height = (len(title.split("\n")) - 1) * size * 1.35 + size * 1.3
    body_height = (len(body.split("\n")) - 1) * 23 * 1.35 + 23 * 1.3 if body else 0
    content_height = title_height + (10 + body_height if body else 0)
    if h < content_height + 20:
        raise ValueError(f"{title}: node height {h} needs at least {content_height + 20:.1f}")
    d.box(x, y, w, h, kind=kind, rounded=rounded)
    top = y + (h - content_height) / 2
    d.text(title, x + 16, top, w - 32, size=size, bold=True, align="center")
    if body:
        d.text(body, x + 16, top + title_height + 10, w - 32,
               size=23, align="center")


def image(d, x, y, w, h, title, kind="app"):
    d.box(x, y, w, h, kind=kind, rounded=False)
    d.text(title, x + 15, y + 13, w - 30, size=26, bold=True, align="center")
    grid_h = h - 74
    rows = max(1, round(grid_h / 24))
    cell_size = grid_h / rows
    columns = max(1, int((w - 40) / cell_size))
    grid_w = columns * cell_size
    d.pixel_grid(x + (w - grid_w) / 2, y + 58, columns, rows,
                 cell_size=cell_size, kind=kind)


def opengl_purpose():
    d = Slide(101, "Mesa 與 RVGPU：從 OpenGL 到接收端 GPU")
    d.box(40, 125, 1720, 710, kind="zone")
    d.text("傳送端 Sender", 60, 140, 950, size=29, bold=True)
    d.box(60, 185, 950, 640, kind="zone")
    d.text("App 或 wlproxy 行程｜使用者空間", 80, 200, 910,
           size=28, bold=True, color=C["mesa"][0])
    d.box(80, 250, 910, 50, kind="app")
    d.text("OpenGL / GLES 呼叫：設定狀態、清除與繪圖", 100, 257, 870,
           size=27, bold=True)
    d.box(80, 325, 910, 490, kind="mesa")
    d.text("Mesa", 100, 337, 400, size=26, bold=True, color=C["mesa"][0])

    # API handling and the State Tracker share Mesa's OpenGL state.
    d.box(100, 380, 870, 150, kind="zone")
    d.text("OpenGL frontend", 120, 391, 830, size=26, bold=True)
    d.text("OpenGL API 與狀態處理", 120, 434, 365, size=24, bold=True)
    d.text("檢查 API、維護 GL 狀態", 505, 434, 445, size=24)
    d.text("OpenGL State Tracker", 120, 484, 365, size=24, bold=True)
    d.text("將狀態與操作接到 Gallium", 505, 484, 445, size=24)
    d.arrow([(535, 300), (535, 380)], kind="mesa", width=4)

    # Gallium is the contract implemented by drivers, rather than an encoder.
    d.box(100, 555, 870, 90, kind="mesa", rounded=False)
    d.text("Gallium pipe interface", 120, 565, 405, size=26, bold=True)
    d.text("操作與資源的共用介面", 550, 568, 400, size=23)
    d.text("pipe_context / pipe_screen：callbacks", 120, 610, 410, size=22)
    d.text("pipe_resource：texture / buffer", 550, 610, 400, size=22)
    d.arrow([(535, 530), (535, 555)], kind="mesa", width=3)

    d.box(100, 670, 870, 70, kind="mesa")
    d.text("VirGL Gallium driver", 120, 687, 365, size=26, bold=True)
    d.text("實作 pipe 介面，編碼繪圖工作\n輸出 VirGL command buffer",
           505, 677, 445, size=22)
    d.arrow([(535, 645), (535, 670)], kind="mesa", width=3)

    d.box(100, 765, 870, 45, kind="mesa")
    d.text("VirGL DRM winsys", 120, 772, 365, size=24, bold=True)
    d.text("提交命令、資源與同步資訊", 505, 772, 445, size=24)
    d.arrow([(535, 740), (535, 765)], kind="mesa", width=3)

    d.box(1130, 185, 610, 325, kind="kernel")
    d.text("傳送端核心空間", 1150, 200, 570, size=28, bold=True)
    node(d, 1150, 250, 570, 100, "Linux virtio-gpu driver",
         "封裝 VirtIO-GPU 裝置請求", kind="kernel", size=29)
    node(d, 1150, 400, 570, 100, "virtio-loopback",
         "提供虛擬裝置與傳輸介面", kind="kernel", size=29)
    d.arrow([(970, 787), (1060, 787), (1060, 300), (1150, 300)],
            kind="kernel", width=4)
    d.text("DRM ioctl", 1018, 258, 112, size=24, color=C["kernel"][0])
    d.arrow([(1435, 350), (1435, 400)], kind="kernel", width=4)
    d.text("virtqueue", 1310, 359, 115, size=24, color=C["kernel"][0])

    d.box(1130, 600, 610, 215, kind="rvgpu")
    d.text("rvgpu-proxy｜使用者空間", 1150, 615, 570, size=28, bold=True)
    d.text("讀取裝置請求，回傳處理結果", 1160, 680, 550, size=27)
    d.text("將 GPU 命令與資源資料送到接收端", 1160, 745, 550, size=26)
    d.arrow([(1435, 500), (1435, 600)], kind="rvgpu", width=4)
    d.arrow([(1495, 600), (1495, 500)], kind="kernel", width=3)
    d.text("/dev/virtio-lo", 1150, 518, 265, size=25, color=C["rvgpu"][0], align="right")
    d.text("共享佇列／通知", 1150, 560, 265, size=24, color=C["rvgpu"][0], align="right")

    d.box(40, 890, 1720, 75, kind="zone")
    receiver_center = 890 + 75 / 2
    component_top = receiver_center - 60 / 2
    label_offset = 3
    d.text("接收端 Receiver", 60, receiver_center - 27 * 1.3 / 2 + label_offset,
           270, size=27, bold=True)
    d.box(350, component_top, 720, 60, kind="rvgpu")
    d.text("rvgpu-renderer", 365, receiver_center - 26 * 1.3 / 2 + label_offset,
           285, size=26, bold=True, align="center")
    d.box(715, receiver_center - 40 / 2, 340, 40, kind="rvgpu")
    d.text("virglrenderer 函式庫", 730, receiver_center - 24 * 1.3 / 2 + label_offset,
           310, size=24, bold=True, align="center")
    d.arrow([(610, receiver_center), (715, receiver_center)], kind="rvgpu", width=3)
    for x, width, title, kind, size in [
        (1150, 330, "當地 OpenGL 實作", "mesa", 25),
        (1580, 150, "GPU", "kernel", 29),
    ]:
        d.box(x, component_top, width, 60, kind=kind)
        d.text(title, x + 16, receiver_center - size * 1.3 / 2 + label_offset,
               width - 32, size=size, bold=True, align="center")
    d.arrow([(1070, receiver_center), (1150, receiver_center)], kind="rvgpu", width=4)
    d.arrow([(1480, receiver_center), (1580, receiver_center)], kind="rvgpu", width=4)
    d.arrow([(1435, 815), (1435, 880), (700, 880), (700, component_top)],
            kind="rvgpu", width=4)
    d.text("網路：GPU 命令與資源資料", 815, 842, 580,
           size=23, color=C["rvgpu"][0])
    return d.save()


def opengl_work():
    d = Slide(102, "OpenGL 工作：依照狀態，讀取資源並寫入目的影像")

    def photo(x, y, cell_size):
        d.pixel_grid(x, y, 10, 3, cell_size=cell_size, kind="blue_pixels")
        d.pixel_grid(x + 3 * cell_size, y + cell_size, 4, 1,
                     cell_size=cell_size, kind="red_pixels")

    def picture(x, y, w, title, composite=False):
        d.box(x, y, w, 110, kind="wlproxy" if composite else "app", rounded=False)
        d.text(title, x + 15, y + 10, w - 30,
               size=25, bold=True, align="center")
        if composite:
            left = x + (w - 240) / 2
            d.pixel_grid(left, y + 55, 15, 3, cell_size=16, kind="kernel")
            photo(left, y + 55, 16)
        else:
            photo(x + (w - 160) / 2, y + 54, 16)

    for top, title, owner, source, output, composite in (
        (130, "App：用 GL 畫出自己的視窗內容", "App",
         "照片的來源 texture", "App 的視窗影像", False),
        (600, "compositor：取樣已提交的影像，產生合成輸出", "compositor",
         "已提交影像的來源 texture", "compositor 的輸出", True),
    ):
        d.box(60, top, 1690, 345, kind="zone")
        d.text(title, 80, top + 14, 920, size=30, bold=True,
               color=C["wlproxy" if composite else "app"][0])
        d.text(f"{owner} 透過 GL 呼叫設定 context", 1020, top + 22, 680, size=24)

        d.box(80, top + 65, 590, 110, kind="mesa")
        d.text(f"{owner} 的 GL context", 100, top + 80, 550,
               size=28, bold=True)
        d.text("保存 program、texture、framebuffer 設定",
               100, top + 130, 550, size=23)
        node(d, 800, top + 70, 430, 100, f"{owner} 的 Mesa",
             "draw call 時讀取設定、準備命令", kind="mesa", size=28)
        d.arrow([(670, top + 120), (800, top + 120)],
                kind="mesa", dashed=True, width=3)
        d.text("讀取設定", 680, top + 75, 110, size=24, color=C["mesa"][0])

        body = "取樣來源，繪製並混合影像" if composite else "執行 shader，繪製 App 內容"
        node(d, 800, top + 215, 430, 110, "GPU", body,
             kind="kernel", size=29)
        d.arrow([(1015, top + 170), (1015, top + 215)], kind="mesa", width=4)
        d.text("Mesa 準備繪圖命令", 1040, top + 177, 340,
               size=23, color=C["mesa"][0])

        picture(80, top + 215, 380, source)
        picture(1400, top + 215, 300, output, composite=composite)
        d.text("framebuffer 的目的影像", 1400, top + 177, 300,
               size=23, color=C["wlproxy" if composite else "app"][0])
        d.arrow([(460, top + 270), (800, top + 270)], kind="app", width=4)
        d.text("取樣已提交的影像" if composite else "取樣照片",
               480, top + 220, 300, size=25, align="center")
        d.arrow([(1230, top + 270), (1400, top + 270)],
                kind="wlproxy" if composite else "app", width=4)
        d.text("寫入", 1250, top + 220, 130, size=25, align="center")

    d.arrow([(1550, 455), (1550, 550), (40, 550), (40, 870), (80, 870)],
            kind="wayland", width=4)
    d.text("App 透過 Wayland 提交 buffer 與 surface 狀態；compositor 將來源接成 texture",
           130, 501, 1440, size=26, color=C["wayland"][0], align="center")
    d.text("App 的視窗影像，會成為 compositor 合成時的來源。",
           100, 966, 1450, size=26, align="center")
    return d.save()


def wayland_purpose():
    d = Slide(103, "Wayland：讓 App、視窗管理、合成與輸入一起工作")
    d.text("Wayland 是 App 與 compositor / server 之間的通訊協定。",
           95, 150, 1610, size=30, align="center")

    d.box(650, 230, 650, 600, kind="zone")
    d.text("Wayland server 程序\n視窗管理、合成與輸入分派",
           680, 250, 590, size=27, bold=True, color=C["wayland"][0])
    node(d, 85, 400, 380, 210, "App / client",
         "產生內容、提出視窗需求", kind="app", size=31)
    node(d, 710, 350, 530, 150, "視窗管理與輸入分派",
         "大小、堆疊、焦點與事件目標", kind="ddfw", size=30)
    node(d, 710, 630, 530, 140, "Compositor",
         "依布局組合各個 App 的影像", kind="wlproxy", size=31)
    node(d, 1430, 305, 290, 145, "輸入裝置",
         "滑鼠、鍵盤、觸控", kind="input", size=30)
    node(d, 1430, 630, 290, 140, "顯示輸出",
         "呈現合成畫面", kind="kernel", size=30)

    d.arrow([(465, 470), (580, 470), (580, 450), (710, 450)],
            kind="wayland", width=4)
    d.text("視窗需求", 475, 487, 210, size=25, align="center")
    d.arrow([(465, 570), (565, 570), (565, 700), (710, 700)],
            kind="wayland", width=4)
    d.text("提交影像內容", 385, 654, 170, size=25, align="center")
    d.arrow([(975, 500), (975, 630)], kind="ddfw", width=4)
    d.text("布局與可見範圍", 995, 548, 270, size=25)

    d.arrow([(1430, 377), (1365, 377), (1365, 425), (1240, 425)],
            kind="input", width=4)
    d.text("輸入事件", 1310, 335, 110, size=24, align="center",
           color=C["input"][0])
    d.arrow([(710, 380), (600, 380), (600, 285), (275, 285), (275, 400)],
            kind="input", width=4)
    d.text("依焦點送回 App", 100, 233, 440, size=25, align="center",
           color=C["input"][0])
    d.arrow([(1240, 700), (1430, 700)], kind="kernel", width=4)
    d.text("合成畫面", 1310, 716, 110, size=24, align="center")

    d.text("rvgpu-wlproxy 作為 Wayland server，接收 App 內容並產生合成輸出。",
           95, 907, 1610, size=28, align="center")
    return d.save()


def wayland_submission():
    d = Slide(104, "Wayland 更新內容：wl_buffer、wl_surface 與提交")
    d.text("兩個 App 各自提交內容，compositor 依布局畫進同一份輸出。",
           80, 135, 1640, size=29, align="center")

    def pixels(x, y, pattern):
        kind = "red_pixels" if pattern == "square" else "blue_pixels"
        d.box(x - 2, y - 2, 204, 124, kind=kind,
              stroke_width=2, rounded=False)
        d.pixel_grid(x, y, 10, 6, cell_size=20, kind="kernel")
        if pattern == "square":
            d.pixel_grid(x + 40, y + 20, 6, 4,
                         cell_size=20, kind="red_pixels")
        else:
            for col in (2, 5, 8):
                d.pixel_grid(x + col * 20, y + 20, 1, 4,
                             cell_size=20, kind="blue_pixels")

    for y, title, pattern in ((210, "紅色方塊 App｜client", "square"),
                               (545, "藍色條紋 App｜client", "stripes")):
        d.box(60, y, 790, 300, kind="zone")
        d.text(title, 85, y + 16, 730, size=29, bold=True)
        d.box(85, y + 70, 230, 185, kind="app", rounded=False)
        d.text("App 畫出的像素", 100, y + 81, 200,
               size=25, bold=True, align="center")
        pixels(100, y + 120, pattern)

        node(d, 350, y + 92, 185, 105, "wl_buffer", "參照左側影像",
             kind="wayland", size=27)
        node(d, 600, y + 92, 220, 105, "wl_surface", "內容與待提交狀態",
             kind="wayland", size=27)
        d.arrow([(350, y + 144), (315, y + 144)],
                kind="wayland", dashed=True)
        d.arrow([(442, y + 197), (442, y + 230),
                 (710, y + 230), (710, y + 197)], kind="wayland", width=4)
        d.text("attach()：指定這次的 wl_buffer", 350, y + 242, 470,
               size=23, color=C["wayland"][0], align="center")
        d.arrow([(820, y + 144), (980, y + 144)], kind="wayland", width=4)
        d.text("commit()", 837, y + 100, 130, size=24,
               color=C["wayland"][0], align="center")
        d.text("提交更新", 837, y + 158, 130, size=23,
               color=C["wayland"][0], align="center")

    d.box(980, 210, 760, 635, kind="zone")
    d.text("Wayland server", 1005, 228, 710, size=31, bold=True)
    d.text("接收兩個 App 各自的 surface 更新", 1005, 280, 710, size=26)
    node(d, 1010, 337, 700, 62, "視窗管理：位置、大小、前後順序",
         kind="wayland", size=27)
    d.arrow([(1360, 399), (1360, 445)], kind="wayland", width=4)

    d.box(1020, 445, 680, 285, kind="wlproxy", rounded=False)
    d.text("Compositor 合成後的輸出 buffer", 1040, 458, 640,
           size=28, bold=True, align="center")
    d.pixel_grid(1060, 505, 30, 10, cell_size=20, kind="kernel")
    pixels(1160, 585, "square")
    pixels(1280, 525, "stripes")

    d.arrow([(1360, 730), (1360, 765)], kind="kernel", width=4)
    node(d, 1195, 765, 330, 60, "顯示輸出", kind="kernel", size=27)
    d.box(70, 885, 1660, 65, kind="zone")
    d.text("release：來源 buffer 可以重用", 95, 900, 700, size=24)
    d.text("frame callback：提示下一次更新的時機", 850, 900, 840, size=24)
    return d.save()


def build():
    return [wayland_purpose(), wayland_submission(), opengl_purpose(), opengl_work()]
