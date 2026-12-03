"""Step 6: import the App image into wlproxy's own texture.

The common-storage relationship layout and element IDs come from the former
foundation slide 09. Runtime generation does not depend on numbered assets.
"""

from pathlib import Path

from foundations import image, node
from slide_canvas import C, H, W, Slide, scene, write_scene


TITLE = "步驟 6｜wlproxy 匯入 App 畫出的影像"

# Keep references and pixel-grid groups stable when the former slide is moved.
_ORIGINAL_IDS = (
    'text_7250f9dcf146',
    'line_aba8cde5cc15',
    'text_a017812c0a1d',
    'rectangle_ca243d1af5e8',
    'text_6715d714959b',
    'rectangle_9a37209de4fa',
    'rectangle_5c0fd03245a7',
    'rectangle_3759d2f40773',
    'rectangle_83b9d1e95910',
    'rectangle_bc0008828ba0',
    'rectangle_ba18128d3cb0',
    'rectangle_b41e6408be78',
    'rectangle_dd4e85a1ae5d',
    'rectangle_e2ae4098492d',
    'rectangle_26877a3c37d3',
    'rectangle_f4bf17bef234',
    'rectangle_e7def43d9f62',
    'rectangle_9f1be291ea64',
    'rectangle_9c9b35d650dc',
    'rectangle_dd4a6c5d68ac',
    'rectangle_d90fbd78cc64',
    'rectangle_a94555469f2b',
    'rectangle_b092546d93b6',
    'rectangle_45cdd95384ee',
    'rectangle_d02fb24bb030',
    'rectangle_f3734d59356f',
    'rectangle_a988f620d38f',
    'rectangle_de0b98bfd02f',
    'rectangle_65e6e779b15c',
    'rectangle_c4e1747d4290',
    'rectangle_ee7f5723a79d',
    'line_afd8e6650942',
    'line_ac4d26859017',
    'line_a86a5ef8eac5',
    'line_85b95225d2f8',
    'line_56d12bb05a12',
    'line_44a221ae7ee5',
    'line_d501cd2dd161',
    'line_b2e6e053746e',
    'line_5e24b978d75a',
    'line_9b4bf3b681aa',
    'line_7a969c99e583',
    'line_f46ca80db702',
    'line_5fe2c53ce9f0',
    'line_23c7fa4b0320',
    'line_c2680ee2d536',
    'line_c7b0c1dafdcc',
    'line_e2c0211142af',
    'line_3fffe8c5c3e6',
    'line_1453d243507e',
    'line_9fe431371d13',
    'line_923d292dbe3f',
    'line_d489e6a39b53',
    'line_c8ac01577c00',
    'line_3da48e14c78e',
    'line_79a3df5c563c',
    'line_597048615f22',
    'line_8b2ad98db19e',
    'line_c942bd2e4671',
    'line_14c3935a5ea4',
    'line_109a66e48722',
    'rectangle_c69cc49f2a20',
    'rectangle_f08e0c2fa494',
    'text_a5cf91fe65ec',
    'text_f0fef6bcd781',
    'rectangle_18cc59e1cf62',
    'text_ac10d2174c02',
    'text_67385b2f24a7',
    'rectangle_1b1f65ee45ce',
    'text_f25541c6d753',
    'text_1af079c3794b',
    'arrow_b7ebdead0309',
    'arrow_ad4de10514af',
    'text_c2f266e86fec',
    'rectangle_11b3b6689add',
    'text_af638014d897',
    'text_13dcdb83ed96',
    'rectangle_0ccc30f912a1',
    'text_86eb8a83428b',
    'text_cff319241b31',
    'arrow_f7a6c19ba8d4',
    'text_cf8091193fe8',
    'arrow_0e82d1e87cd1',
    'text_40606bf73a57',
    'arrow_1d427a365248',
    'arrow_43cd846f55de',
    'text_cdc72cd5bb6f',
)


def _preserve_original_ids(d):
    original_elements = d.elements[:len(_ORIGINAL_IDS)]
    replacements = {
        element["id"]: original_id
        for element, original_id in zip(original_elements, _ORIGINAL_IDS)
    }
    for element in original_elements:
        element["id"] = replacements[element["id"]]
        element["groupIds"] = [
            replacements.get(group, group) for group in element.get("groupIds", [])
        ]


def _save(d, output_dir):
    if output_dir is None:
        return d.save()
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    write_scene(destination / f"{d.stem}.excalidraw", scene(d.elements))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
           f'viewBox="0 0 {W} {H}" font-family="Noto Sans CJK TC,sans-serif">'
           '<rect width="100%" height="100%" fill="white"/>'
           + ''.join(d.svg) + '</svg>')
    (destination / f"{d.stem}.svg").write_text(svg)
    d.image.save(destination / f"{d.stem}.png")
    return {"page": d.number, "logical_page": d.logical_number,
            "title": d.title, "elements": len(d.elements), "text_bounds": d.bounds}


def build(output_dir=None):
    d = Slide(17, TITLE)
    image(d, 600, 155, 600, 140, "App 畫出的影像｜共用像素儲存", kind="app")
    d.box(70, 350, 600, 560, kind="zone")
    d.box(760, 350, 970, 560, kind="zone")
    d.text("App / Mesa｜本機 Wayland client", 95, 370, 540,
           size=28, bold=True, color=C["app"][0])
    d.text("wlproxy / Mesa｜自己的 GL context", 785, 370, 915,
           size=30, bold=True, color=C["wlproxy"][0])

    node(d, 110, 485, 220, 135, "DMA-BUF fd", "本機資源參照", kind="app", size=27)
    node(d, 410, 485, 220, 135, "wl_buffer", "buffer 描述", kind="wayland", size=27)
    d.arrow([(330, 550), (410, 550)], kind="wayland")
    d.arrow([(110, 550), (35, 550), (35, 225), (600, 225)], kind="app", dashed=True)
    d.text("參照 App 畫出的影像", 150, 242, 335, size=25,
           color=C["app"][0], align="center")

    node(d, 870, 485, 295, 135, "EGLImage", "wlproxy 的匯入 handle", kind="wayland", size=28)
    node(d, 1327.5, 485, 300, 135, "來源 texture", "wlproxy 的取樣物件", kind="wlproxy", size=28)
    d.arrow([(630, 550), (870, 550)], kind="wayland", width=4)
    d.text("Wayland", 760, 512, 110, size=23, align="center")
    d.arrow([(1165, 550), (1327.5, 550)], kind="wlproxy", width=4)
    d.text("ImageTarget", 1166, 512, 160, size=23, align="center")
    d.arrow([(1017.5, 485), (1017.5, 435), (725, 435),
             (725, 320), (900, 320), (900, 295)], kind="app", dashed=True)
    d.arrow([(1477.5, 485), (1477.5, 435), (1690, 435),
             (1690, 225), (1200, 225)], kind="app", dashed=True)
    d.text("EGLImage、texture 參照同一份像素", 1225, 245, 440, size=24,
           color=C["app"][0], align="center")
    _preserve_original_ids(d)

    captions = [
        (90, 560, "wayland", "App：透過本機 Wayland 提交", [
            "fd：參照同一份共享 buffer",
            "影像配置：說明像素如何排列",
            "wl_buffer：讓協定辨認這份影像",
            "attach：指定視窗使用的 buffer",
            "commit：提交這次視窗更新",
        ]),
        (780, 450, "wayland", "wlproxy：匯入來源影像", [
            "FD：找到本機共享 buffer",
            "Mesa：查出對應的遠端資源編號",
            "EGL：匯入這份影像的參照",
            "EGLImage：保存匯入結果",
        ]),
        (1250, 460, "wlproxy", "讓 texture 參照提交的影像", [
            "attach：記下來源 buffer",
            "commit：套用這次視窗更新",
            "ImageTarget：讓 texture 參照影像",
            "合成命令：讀取同一份遠端影像",
        ]),
    ]
    for x, width, kind, title, lines in captions:
        group = d.box(x, 640, width, 250, kind=kind)
        d.elements[-1]["groupIds"] = [group]
        d.text(title, x + 16, 655, width - 32, size=25,
               bold=True, color=C[kind][0], _group=group)
        for index, label in enumerate(lines):
            d.text(label, x + 16, 697 + index * 35, width - 32,
                   size=23, _group=group)

    d.text("後續合成會以這個 texture 取樣 App 提交的影像。", 106, 936, 1604,
           size=30)
    return _save(d, output_dir)
