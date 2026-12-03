"""Searchable follow-up topics grouped by their graphics-stack boundary."""

from slide_canvas import C, Slide


LOGICAL_PAGE = 111
TITLE = "延伸閱讀：從關鍵字繼續追蹤"


def build():
    d = Slide(LOGICAL_PAGE, TITLE)
    groups = (
        (70, 155, "① 命令傳輸", "工作如何編碼、請求如何交接", "kernel",
         ("VirGL 命令編碼", "VirtIO-GPU 命令格式", "virtqueue")),
        (930, 155, "② Wayland 訊息", "請求如何指認物件、傳遞資料", "wayland",
         ("wire format", "object ID · opcode", "FD passing")),
        (70, 565, "③ 影像共享與同步", "影像如何共享、何時能重用", "mesa",
         ("DMA-BUF format modifier", "GPU fence", "Wayland buffer release")),
        (930, 565, "④ 顯示輸出", "合成結果如何交給顯示裝置", "rvgpu",
         ("GBM · DRM/KMS", "framebuffer · plane", "CRTC · connector · page flip")),
    )
    for x, y, title, purpose, kind, keywords in groups:
        d.box(x, y, 800, 345, kind=kind)
        d.text(title, x + 30, y + 23, 740, size=34, bold=True,
               color=C[kind][0])
        d.text(purpose, x + 30, y + 87, 740, size=25)
        for index, keyword in enumerate(keywords):
            d.text(keyword, x + 30, y + 157 + index * 49, 740,
                   size=30, bold=False)

    for index, element in enumerate(d.elements):
        element["id"] = f"further-reading-{index:02d}"
    return d.save()
