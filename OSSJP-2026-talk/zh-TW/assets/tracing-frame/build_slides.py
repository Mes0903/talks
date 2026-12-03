"""Regenerate the talk's editable vector slides and matching local previews."""
from pathlib import Path
import json
import shutil
import tempfile
import slide_canvas
from slide_canvas import Slide, C, INK, configure_pages
import intro_diagrams
import foundations
import video_slide
import import_diagram
import component_core
import component_sender
import virtio_intro

OUT = Path(__file__).resolve().parent
TITLES={
1: "Tracing an OpenGL Frame Through AGL's Remote VirtIO-GPU Stack",
8: 'App、wlproxy 與接收端如何合作',
9: '四台 VM：兩個 App、兩個接收端、兩張螢幕',
10: 'App、OpenGL 與 Wayland 如何合作',
12: '步驟 1｜App 用自己的 context 更新影像',
13: '步驟 2｜Mesa 將 GL 工作編成 VirGL 命令',
14: '步驟 3｜Linux、loopback 與 proxy 送出命令',
15: '步驟 4｜接收端 GPU 執行 App 的工作',
16: '步驟 5｜App 的 swap 把影像交給 wlproxy',
17: '步驟 6｜wlproxy 匯入 App 畫出的影像',
18: '步驟 7｜wlproxy 發出 GL 工作，產生合成輸出',
19: '步驟 8｜wlproxy 的 swap 指定虛擬輸出',
20: '步驟 9｜接收端記下虛擬輸出要用的影像',
21: '步驟 10｜Worker 複製影像，通知接收端合成程式',
22: '步驟 12｜接收端依布局合成各路影像',
23: '步驟 11｜DDFW 提供各接收端的布局',
24: '步驟 13｜接收端將合成影像交給當地 Wayland',
26: '一幀如何完成繪圖、合成與顯示',
28: '把原生 RVGPU 架構放進四台 QEMU',
29: '回到完整路徑：繪圖、合成與顯示',
30: 'Q&A',
}


def small(d,x,y,w,h,title,body,kind,active=True):
    d.box(x,y,w,h,kind=kind,active=active)
    col=INK if active else '#a5afb9'
    d.text(title,x+16,y+13,w-32,size=26,bold=True,color=col)
    d.text(body,x+16,y+52,w-32,size=22,color=col)


def overview(n,active=None,details=None):
    d=Slide(n,TITLES[n])
    all_on=active is None
    active=set(active or [])
    on=lambda key:all_on or key in active
    d.box(50,155,800,465,kind='zone')
    d.box(920,155,830,465,kind='zone')
    d.text('Sender｜應用程式執行端',75,171,710,size=27,bold=True)
    d.text('Receiver｜算繪與顯示端',945,171,750,size=27,bold=True)
    small(d,75,240,250,130,'App','App 的 EGLContext\nApp 畫出的影像','app',on('app'))
    small(d,500,240,315,130,'rvgpu-wlproxy','Wayland server\nwlproxy 的 EGLContext','wlproxy',on('wlproxy'))
    for x,w,key in [(75,250,'appgl'),(500,315,'wlgl')]:
        active_mesa=on(key) or on('handoff') or (on('kms') and key=='wlgl')
        d.box(x,397,w,60,kind='mesa',active=active_mesa)
        d.text('Mesa / EGL / VirGL',x+12,412,w-24,size=23,color=C['mesa'][0] if active_mesa else '#a5afb9',align='center')
    small(d,75,495,215,100,'Linux','virtio-gpu','kernel',on('kernel'))
    small(d,330,495,210,100,'loopback','virtqueue','kernel',on('kernel'))
    small(d,580,495,235,100,'rvgpu-proxy','GPU commands','rvgpu',on('proxy'))
    small(d,945,240,280,155,'Renderer worker','virglrenderer\nctx_id / resource_id','rvgpu',on('worker'))
    small(d,1380,240,340,155,
          '接收端合成程式',
          '接收端的 EGLContext\n各路 wlproxy 的合成輸出\n來源／目的矩形',
          'rvgpu',on('compositor'))
    small(d,945,495,300,100,'接收端 GPU','執行各階段的 GL 工作','mesa',on('gpu'))
    small(d,1380,495,340,100,'當地 Wayland 顯示堆疊','Weston → DRM/KMS → 螢幕','wayland',on('display'))

    d.arrow([(325,315),(500,315)],kind='wayland',active=on('handoff'),width=5)
    d.text('App 畫出的\n影像',330,248,165,size=22,color=C['wayland'][0] if on('handoff') else '#adb7c1',align='center')
    d.text('Wayland',340,329,150,size=20,align='center',color=C['wayland'][0] if on('handoff') else '#adb7c1')
    d.arrow([(200,370),(200,397)],kind='mesa',active=on('appgl'))
    d.arrow([(200,457),(200,495)],kind='mesa',active=on('appgl'))
    d.arrow([(657,370),(657,397)],kind='mesa',active=on('wlgl') or on('kms'))
    d.arrow([(657,457),(657,477),(260,477),(260,495)],kind='kernel' if n==19 else 'mesa',active=on('wlgl') or on('kms'))
    if n in (8,19,29):
        d.text('GBM\nKMS' if n==19 else 'GL\nKMS',355,418,105,size=18,align='center',color=C['kernel' if n==19 else 'mesa'][0] if on('wlgl') or on('kms') else '#adb7c1')
    d.arrow([(290,545),(330,545)],kind='kernel',active=on('transport'))
    d.arrow([(540,545),(580,545)],kind='kernel',active=on('transport'))
    d.arrow([(815,555),(885,555),(885,315),(945,315)],kind='rvgpu',active=on('transport'),width=4)
    d.text('TCP',855,566,65,size=18,align='left',color=C['rvgpu'][0] if on('transport') else '#adb7c1')
    d.arrow([(1095,395),(1095,495)],kind='mesa',active=on('execute'),width=4)
    d.arrow([(1225,315),(1380,315)],kind='rvgpu',active=on('shared'),width=5)
    d.text('wlproxy 的\n合成輸出',1230,248,145,size=22,color=C['rvgpu'][0] if on('shared') else '#adb7c1',align='center')
    d.arrow([(1420,395),(1420,435),(1280,435),(1280,545),(1245,545)],kind='mesa',active=on('composegl'))
    d.arrow([(1580,395),(1580,495)],kind='wayland',active=on('present'),width=5)
    d.text('接收端的\n合成結果',1445,408,125,size=20,color=C['wayland'][0] if on('present') else '#adb7c1',align='center')
    if n < 12:
        for points in [
            [(1685,495),(1685,395)],
            [(1380,365),(1225,365)],
            [(945,365),(900,365),(900,635),(700,635),(700,595)],
            [(815,580),(840,580),(840,350),(815,350)],
            [(657,240),(657,218),(200,218),(200,240)],
        ]:
            d.arrow(points,kind='input',active=on('input'),dashed=True,width=3)
        d.text('輸入事件沿同一路連線回到來源 App',95,652,1610,size=20,align='center',color=C['input'][0] if on('input') else '#aeb7c0')
    d.box(75,682,1650,64,kind='ddfw',active=on('ddfw'))
    d.text('DDFW master → DDFW worker → 接收端合成程式：傳入來源與目的矩形',
           95,698,1610,size=25,align='center',
           color=C['ddfw'][0] if on('ddfw') else '#abc9cb')
    d.arrow([(1725,713),(1770,713),(1770,270),(1720,270)],kind='ddfw',dashed=True,active=on('ddfw'))
    if details:
        for i,(title,body,kind) in enumerate(details):
            x=75+i*555
            small(d,x,765,535,185,title,body,kind)
    else:
        d.text(('App：更新視窗影像' if n == 29 else 'App 畫出的影像'),75,802,535,size=29,bold=True,align='center',color=C['app'][0])
        d.text(('wlproxy：合成 App 內容' if n == 29 else 'wlproxy 的合成輸出'),630,802,535,size=29,bold=True,align='center',color=C['wlproxy'][0])
        d.text(('接收端：合成各路輸出' if n == 29 else '接收端的合成結果'),1185,802,535,size=29,bold=True,align='center',color=C['rvgpu'][0])
        d.text(('三階段的 GL 工作由接收端 GPU 執行，DDFW 決定最終顯示布局。' if n == 29 else '影像由 GL 工作更新；Wayland、共享 buffer 與顯示狀態，把各階段接起來。'),100,867,1600,size=27,align='center')
    return d.save()


DETAILS={
12: [('App：指定範圍並填入顏色', '啟用裁切，glScissor() 指定範圍\nglClearColor()：指定填入的顏色\nglClear()：更新範圍內的像素', 'app'), ('選定繪圖狀態與目標', 'eglMakeCurrent()：選用 context\ncontext：保存目前的 GL 狀態\nEGLSurface：連到目標 buffer', 'mesa'), ('讓接收端更新 App 的影像', '命令：指定接收端對應的資源\n接收端 GPU：更新其中的像素\nwlproxy：後續取樣這份影像', 'app')],
13: [('把局部清除轉成矩形繪圖', 'st_Clear()：處理這次局部清除\nclear_with_quad()：改用矩形繪圖\nst_draw_quad()：交給 Gallium', 'mesa'), ('把繪圖編成 VirGL 命令', 'virgl_encoder_draw_vbo()：編碼繪圖\nshader、狀態與資源也編入命令\n命令緩衝區：累積這批工作', 'mesa'), ('整理命令，提出執行請求', 'virgl_flush_from_st()：要求提交\nvirgl_flush_eq()：整理命令緩衝區\nvirgl_submit_cmd()：交給 DRM 介面', 'mesa')],
14: [('Mesa：向 Linux 請求執行工作', 'Mesa：送出命令與引用的資源\nEXECBUFFER：向核心提出執行請求\n核心：檢查資源並處理提交同步', 'kernel'), ('把 3D 請求放進裝置佇列', 'virtio_gpu_cmd_submit()：包裝請求\nctx_id 與 VirGL 命令：放入請求\n控制 virtqueue：交給裝置處理', 'kernel'), ('喚醒 proxy，送往接收端', 'loopback：用 eventfd 喚醒 proxy\nproxy：讀取 virtqueue 裡的請求\nTCP：把這份請求送到接收端', 'rvgpu')],
15: [('Worker：取出這批繪圖命令', 'rvgpu_handle_submit_3d()：讀取請求\n取出 VirGL 命令、ctx_id 與長度\n交給 virglrenderer 執行', 'rvgpu'), ('以編號找到繪圖狀態與影像', 'ctx_id：找到本次使用的 context\ncontext：提供這批工作的 GL 狀態\nresource_id：找到要讀寫的影像', 'mesa'), ('GPU：更新接收端的影像資源', 'virglrenderer：把 VirGL 轉成 GL\n當地 GL driver：交給 GPU 執行\n像素：保存在接收端對應的資源', 'app')],
16: [('swap：提交繪圖與視窗更新', 'eglSwapBuffers()：請求提交畫面\nMesa：先送出累積的 GL 工作\nback buffer：選出這次的提交來源', 'mesa'), ('DMA-BUF：描述要提交的影像', 'fd：共享 buffer 的參照\nformat / size：像素格式與寬高\nstride：相鄰列起點的距離\noffset：影像起點的偏移', 'wayland'), ('attach / commit：指定視窗內容', 'wl_surface_attach()：指定 buffer\nwl_surface_commit()：提交更新\n本機 Wayland：送交 wlproxy', 'wayland')],
17: [('App：提交來源 buffer', 'fd：共享 buffer 的參照\n影像配置：說明像素如何排列\n本機 Wayland：提交這次內容', 'app'), ('wlproxy：匯入來源影像', 'FD：找到本機共享 buffer\nMesa：查出對應的遠端資源編號\nEGLImage：保存匯入結果', 'wayland'), ('讓 texture 參照提交的影像', 'attach：記下來源 buffer\ncommit：套用這次視窗更新\nImageTarget：讓 texture 參照影像', 'wlproxy')],
18: [('找出各個 surface 的取樣來源', 'update_surfaces()：走訪各個 surface\ntexture：取得目前可用的來源\n把來源交給本次合成工作', 'wlproxy'), ('用矩形繪圖合成來源影像', 'draw_2d_texture()：設定來源與位置\nglDrawArrays()：繪製合成用矩形\nshader：依座標取樣來源影像', 'wlproxy'), ('在接收端產生 wlproxy 輸出', 'wlproxy 的 context：送出合成工作\n接收端 GPU：讀取 App 的來源像素\n輸出 buffer：保存 wlproxy 合成結果', 'mesa')],
19: [('EGL / GBM：取得本次輸出', 'eglSwapBuffers()：提交合成結果\nwinsys_swap()：交給 DRM 後端\nGBM：取出這次的 front buffer', 'wlproxy'), ('把 buffer 設成虛擬顯示來源', 'framebuffer：描述要顯示的 buffer\ndrmModeSetCrtc()：設定首次輸出\ndrmModePageFlip()：切換後續影像', 'kernel'), ('指定影像，再通知內容更新', 'SET_SCANOUT：選定輸出與影像\nscanout_id：指出哪個虛擬輸出\nresource_id：指出哪份影像資源\nRESOURCE_FLUSH：通知影像更新', 'rvgpu')],
20: [('SET_SCANOUT：指定輸出要用的影像', 'scanout_id：選出這個虛擬輸出\nresource_id：指定 wlproxy 輸出\n來源區域：指定要使用的影像範圍', 'rvgpu'), ('Worker：保存選定的影像', '查詢：virgl_renderer_resource_get_info()\ntexture 與尺寸：取得 GL 存取資訊\n虛擬輸出狀態：保存這組對應', 'rvgpu'), ('RESOURCE_FLUSH：通知內容更新', 'resource_id：指出這次更新的影像\nworker：找出正在使用它的輸出\n接著準備交出這一路的更新內容', 'rvgpu')],
21: [('需要時：先準備共享 buffer', '首次使用或尺寸改變時建立\n合成程式：配置 buffer，傳送 FD\nworker：匯入同一份儲存空間', 'rvgpu'), ('硬體共享：複製這次的影像', 'copyTexToTex()：複製 wlproxy 輸出\nGL fence：等 GPU 完成這次複製\n共享 buffer：保存更新後的像素', 'mesa'), ('完成通知：指出可用的來源', 'RVGPU_DRAW_EVENT_ID：通知完成\n虛擬輸出編號：指出哪一路來源\nbuffer 索引：指出這次使用的影像\n合成程式：依通知選用來源', 'rvgpu')],
22: [('取得 worker 交出的來源影像', '完成通知：選出本次可用的影像\ntexture：讓 GL 讀取來源像素\n沿用已準備好的影像存取資源', 'rvgpu'), ('讀取 DDFW 已經提供的布局', 'rvgpu_surface_id：選出來源影像\nsrc_*：指定要取樣的區域\ndst_*：指定繪圖的位置與大小', 'ddfw'), ('合成各路 wlproxy 的輸出', '自己的 GL context：發出繪圖工作\ndraw_2d_texture_layout()：依布局繪製\n輸出 buffer：保存接收端畫面', 'rvgpu')],
23: [('DDFW master：整理整體布局', 'virtual screen：保存共同座標\nApp 設定：記住位置、大小與可見性\n依接收端的顯示區域分配設定', 'ddfw'), ('DDFW worker：算出當地矩形', '來源矩形：取 wlproxy 的哪一塊\n目的矩形：放在哪裡、顯示多大\nlayout socket：把布局交給合成程式', 'ddfw'), ('接收端合成程式：保存布局', 'initial_layout：設定初始布局\nmodify_surface：套用布局變更\n影像更新時：沿用保存的矩形\n布局更新時：依新設定重畫', 'rvgpu')],
24: [('接收端合成程式：提交畫面', '自己的輸出 buffer：保存合成結果\nrvgpu_wl_swap()：使用 Wayland 後端\neglSwapBuffers()：提交這次更新', 'rvgpu'), ('當地 Wayland 合成器：接收影像', 'RVGPU 合成程式是 Wayland client\n自己的視窗：採用這份輸出 buffer\n當地合成器：安排視窗與顯示', 'wayland'), ('顯示後端：把畫面送到螢幕', '當地合成器：準備顯示用 buffer\nDRM/KMS：指定實際顯示的來源\n顯示裝置：讀取 buffer 裡的像素', 'kernel')],
}
ACTIVE={
12:['app','appgl'],13:['app','appgl'],14:['kernel','proxy','transport','appgl'],
15:['worker','gpu','execute','transport'],16:['app','wlproxy','handoff'],
17:['wlproxy','handoff'],18:['wlproxy','wlgl','kernel','proxy','transport','worker','gpu','execute'],
19:['wlproxy','kernel','proxy','transport','kms'],20:['proxy','transport','worker'],
21:['worker','compositor','shared','gpu'],22:['compositor','gpu','composegl'],
23:['ddfw','compositor'],24:['compositor','display','present'],
}


def cover():
    d=Slide(1,'Tracing an OpenGL Frame')
    d.text("Through AGL's Remote VirtIO-GPU Stack",70,157,1660,size=53,bold=True)
    d.text('Jim Huang｜National Cheng Kung University',75,265,1600,size=31)
    d.text('Yung-Tse Cheng｜National Taiwan Normal University',75,316,1600,size=31)
    d.box(70,400,740,460,kind='zone')
    d.box(940,400,790,460,kind='zone')
    d.text('Sender｜應用程式執行端',100,418,670,size=28,bold=True)
    d.text('Receiver｜算繪與顯示端',970,418,720,size=28,bold=True)
    small(d,100,470,270,130,'App','自己的 GL context\nApp 的視窗影像','app')
    small(d,460,470,310,130,'rvgpu-wlproxy','Wayland server\n自己的 GL context','wlproxy')
    d.arrow([(370,535),(460,535)],kind='wayland',width=4)
    d.text('Wayland',375,490,80,size=19,color=C['wayland'][0])
    d.text('影像參照',375,550,80,size=19,color=C['wayland'][0],align='center')
    for x,w in [(100,270),(460,310)]:
        d.box(x,625,w,54,kind='mesa')
        d.text('Mesa / EGL / VirGL',x+10,638,w-20,size=23,align='center')
        d.arrow([(x+w/2,600),(x+w/2,625)],kind='mesa')
        d.arrow([(x+w/2,679),(x+w/2,725)],kind='mesa')
    small(d,100,725,670,90,'virtio-gpu driver → loopback → rvgpu-proxy',
          'Linux 核心 → 使用者空間 proxy → TCP','kernel')
    small(d,970,470,300,130,'Renderer worker',
          'virglrenderer\nApp / wlproxy 的 GL 工作','rvgpu')
    small(d,1380,470,320,130,'接收端合成程式',
          '自己的 GL context\n依 DDFW 布局合成','rvgpu')
    d.arrow([(1270,535),(1380,535)],kind='rvgpu',width=4)
    d.text('wlproxy 的\n合成輸出',1278,478,94,size=18,
           color=C['rvgpu'][0],align='center')
    small(d,970,710,300,100,'接收端 GPU','執行各階段 GL 工作','mesa')
    d.arrow([(1120,600),(1120,710)],kind='mesa')
    d.arrow([(1410,600),(1410,658),(1305,658),(1305,760),(1270,760)],kind='mesa')
    small(d,1380,710,320,130,'當地 Wayland',
          '接收端的合成結果\nDRM/KMS → 螢幕','wayland')
    d.arrow([(1540,600),(1540,710)],kind='wayland',width=4)
    d.text('合成結果',1555,645,128,size=22,color=C['wayland'][0])
    d.arrow([(770,770),(870,770),(870,535),(970,535)],kind='rvgpu',width=4)
    d.text('TCP',820,790,50,size=20,color=C['rvgpu'][0])
    d.text('三階段的 GL 工作由接收端 GPU 執行',100,868,1600,size=22,align='center')
    d.box(75,905,1645,52,kind='ddfw')
    d.text('DDFW master → DDFW worker → 接收端合成程式：來源與目的矩形',
           100,916,1590,size=26,color=C['ddfw'][0],align='center')
    d.arrow([(1720,931),(1770,931),(1770,535),(1700,535)],kind='ddfw',dashed=True)
    return d.save()


def deployment():
    d=Slide(9,TITLES[9])
    for i,(x,title,app) in enumerate([(65,'VM1｜Sender','App A'),(935,'VM2｜Sender','App B')]):
        d.box(x,165,800,300,kind='zone')
        d.text(title,x+22,183,750,size=30,bold=True)
        d.card(x+25,245,250,170,app,['Wayland / EGL','App log / SSH'],kind='app')
        d.card(x+325,245,450,170,'每個 App 的傳送組',['rvgpu-wlproxy + Mesa','virtio-gpu + loopback + proxy'],kind='wlproxy')
        d.arrow([(x+275,320),(x+325,320)],kind='wayland')
        d.text('①',x+283,280,34,size=25,color=C['wayland'][0],align='center')
    for x,title,extent in [(65,'VM3｜Receiver','x = 0–959'),(935,'VM4｜Receiver','x = 960–1919')]:
        d.box(x,600,800,300,kind='zone')
        d.text(title,x+22,618,750,size=30,bold=True)
        d.card(x+25,685,420,170,'③ rvgpu-renderer',['兩路 App 的連線 worker','共用合成程式＋當地 GPU'],kind='rvgpu')
        d.card(x+490,685,285,170,'Weston / 螢幕',[('960 × 540',27),(extent,24)],kind='wayland',rounded=False)
        d.arrow([(x+445,760),(x+490,760)],kind='wayland')
        d.text('④',x+450.5,720,34,size=25,color=C['wayland'][0],align='center')
    d.arrow([(625,465),(625,525),(420,525),(420,685)],kind='rvgpu',width=4)
    d.arrow([(625,525),(1290,525),(1290,685)],kind='rvgpu',width=4)
    d.arrow([(1515,465),(1515,553),(490,553),(490,685)],kind='rvgpu',width=4)
    d.arrow([(1515,553),(1360,553),(1360,685)],kind='rvgpu',width=4)
    d.text('② 兩路 App 的 GPU 命令與資源，同時送到兩個接收端',410,478,1140,size=25,align='center')
    d.box(270,930,1260,48,kind='ddfw')
    d.text('⑤ DDFW master 在 VM1；各 VM 的 DDFW worker 執行生命週期與布局操作',292,938.4,1216,size=24,align='center')
    return d.save()


def rendering_display():
    d=Slide(10,TITLES[10])
    d.text('Rendering｜App 畫出各自的內容',65,125,685,size=29,bold=True,
           color=C['app'][0])
    d.text('Display｜視窗系統安排並合成',1080,125,670,size=29,bold=True,
           color=C['wayland'][0])
    d.box(55,175,685,735,kind='zone')
    d.box(1070,175,685,735,kind='wayland')

    # Window control and image submission are distinct Wayland conversations.
    d.box(85,200,625,60,kind='app')
    d.text('App／UI 框架',100,213,210,size=24,bold=True)
    d.text('建立視窗、設定角色',315,215,375,size=22)
    d.arrow([(710,230),(1105,230)],kind='wayland',width=4)
    d.text('Wayland：視窗請求',765,188,300,size=23,
           color=C['wayland'][0],align='center')
    d.box(1105,200,590,110,kind='wayland')
    d.text('Wayland server',1125,213,550,size=27,bold=True)
    d.text('視窗管理：位置、大小、堆疊順序',1125,260,550,size=24)

    for y,name,pixels in [(295,'地圖 App','app'),
                           (565,'媒體 App','blue_pixels')]:
        # The image resource sits outside the application process boundary.
        d.box(85,y,625,155,kind='app')
        d.text(name+' 行程',103,y+11,570,size=28,bold=True)
        d.box(105,y+55,245,70,kind='mesa')
        d.text('GL context',120,y+61,215,size=24,bold=True,align='center')
        d.text('shader／texture／目的地',115,y+96,225,size=19,align='center')
        d.box(400,y+55,265,70,kind='mesa')
        d.text('Mesa / GL driver',410,y+61,245,size=24,bold=True,align='center')
        d.text('編譯並送出繪圖工作',410,y+96,245,size=20,align='center')
        d.arrow([(350,y+90),(400,y+90)],kind='mesa',width=4)
        d.arrow([(532,y+125),(532,y+190)],kind='mesa',width=4)
        d.text('GPU 執行，寫入像素',545,y+158,190,size=19,color=C['mesa'][0])
        d.box(385,y+190,290,70,kind=pixels,rounded=False)
        d.text(name+' 的 buffer',400,y+194,265,size=23,bold=True)
        d.pixel_grid(400,y+225,18,2,cell_size=15,kind=pixels)

        d.box(775,y+175,255,110,kind='wayland')
        d.text('EGL swap',790,y+185,225,size=26,bold=True,align='center')
        d.text('影像資源描述\n＋ surface 更新',790,y+222,225,size=20,align='center')
        d.arrow([(675,y+225),(775,y+225)],kind='wayland',width=4)
        d.arrow([(1030,y+225),(1105,y+225)],kind='wayland',width=4)

        d.box(1105,y+175,245,110,kind='wayland')
        d.text(name+' 的 surface',1117,y+186,221,size=23,bold=True,align='center')
        d.text('影像參照 → texture',1117,y+218,221,size=22,align='center')
        d.text('GL 可取樣 App 的像素',1117,y+250,221,size=19,align='center')

    d.text('提交已畫好的影像',770,430,270,size=24,bold=True,
           color=C['wayland'][0],align='center')
    d.text('像素在方格影像裡',100,846,585,size=23,bold=True,color=C['app'][0])
    d.text('surface 記住視窗狀態與影像的關係',100,881,610,size=20,
           color=C['wayland'][0])

    # Server imports image references, then issues its own GL composition work.
    d.box(1410,475,285,150,kind='mesa')
    d.text('合成器的 GL 工作',1423,488,259,size=27,bold=True,align='center')
    d.text('自己的 context 選定狀態',1423,527,259,size=20,align='center')
    d.text('取樣地圖與媒體 texture\n依布局混合像素',1423,556,259,size=22,align='center')
    d.arrow([(1350,520),(1410,520)],kind='mesa',width=4)
    d.arrow([(1350,790),(1380,790),(1380,565),(1410,565)],kind='mesa',width=4)
    d.arrow([(1552,310),(1552,475)],kind='wayland',width=4)
    d.text('地圖當背景\n媒體放右上角',1570,355,150,size=23,color=C['wayland'][0])

    d.arrow([(1552,625),(1552,660)],kind='mesa',width=4)
    d.box(1410,660,285,165,kind='kernel',rounded=False)
    d.text('合成輸出 buffer',1425,674,255,size=26,bold=True,align='center')
    d.pixel_grid(1430,720,16,6,cell_size=15,kind='app')
    d.pixel_grid(1550,720,8,3,cell_size=15,kind='blue_pixels')
    d.text('地圖',1440,777,100,size=22,bold=True)
    d.text('媒體',1580,726,80,size=22,bold=True)
    d.arrow([(1552,825),(1552,855)],kind='kernel',width=4)
    d.box(1410,855,285,55,kind='kernel',rounded=False)
    d.text('顯示輸出 → 螢幕',1425,868,255,size=24,bold=True,align='center')

    # Input returns to the selected application's event loop for the next frame.
    d.box(1090,855,285,55,kind='input')
    d.text('命中右上媒體視窗',1105,868,255,size=24,bold=True,align='center')
    d.arrow([(1410,882),(1375,882)],kind='input',dashed=True,width=3)
    d.arrow([(1090,882),(1045,882),(1045,945),(70,945),(70,658),(85,658)],
            kind='input',dashed=True,width=3)
    d.text('輸入事件 → 媒體 App → 更新狀態、重畫下一幀',345,912,690,
           size=24,color=C['input'][0])
    return d.save()


def sequence():
    d=Slide(26,TITLES[26])
    stages=[('1', 'App 發出繪圖工作', 'Mesa 編成命令，送到接收端\nGPU 更新 App 的來源影像', 'app'), ('2', 'App 提交視窗更新', 'EGL / Wayland 提交影像參照\nwlproxy 收到這次視窗內容', 'wayland'), ('3', 'wlproxy 合成 App 內容', '發出 GL 工作，取樣 App 影像\n接收端 GPU 畫出 wlproxy 輸出', 'wlproxy'), ('4', '指定虛擬輸出的影像', 'KMS 設定這一路要用的資源\nRVGPU 傳送設定與更新通知', 'kernel'), ('5', '合成接收端畫面', 'worker 交出共享影像與通知\n合成程式依 DDFW 布局繪製', 'rvgpu'), ('6', '提交當地視窗系統', 'Wayland 合成器安排顯示\n顯示裝置讀取輸出 buffer', 'wayland')]
    for i,(num,title,body,kind) in enumerate(stages):
        row,col=divmod(i,3)
        x=85+col*565;y=210+row*300
        d.card(x,y,500,185,f'{num}  {title}',[body],kind=kind)
        if col<2:d.arrow([(x+500,y+92),(x+565,y+92)],kind=kind,width=4)
    d.arrow([(1465,395),(1465,470),(335,470),(335,510)],kind='kernel',width=4)
    d.box(85,903,1630,52,kind='ddfw')
    d.text('DDFW 提供並更新布局，接收端合成程式依來源與目的矩形繪製畫面。',108,912,1584,size=26,align='center',color=C['ddfw'][0])
    return d.save()


def qemu():
    d=Slide(28,TITLES[28])
    d.box(65,155,790,710,kind='kernel')
    d.text('VM1 / VM2｜Sender',90,175,740,size=32,bold=True)
    d.card(115,280,690,180,'App + wlproxy',['各自的 Mesa / EGL / GL 工作','virtio-gpu → loopback → rvgpu-proxy'],kind='wlproxy')
    d.card(115,625,690,150,'傳送端虛擬 GPU',['loopback 在 VM 裡建立 GPU 裝置','裝置請求經 loopback 交給 proxy'],kind='kernel')
    d.arrow([(460,460),(460,625)],kind='rvgpu',width=4)
    d.box(945,155,790,710,kind='rvgpu')
    d.text('Receiver 執行路徑｜VM → 主機 GPU',970,175,740,size=32,bold=True)
    d.card(995,280,690,180,'VM3 / VM4：處理遠端繪圖與合成',
           ['RVGPU 的 virglrenderer：把命令轉成 GL',
            'VM 內 Mesa：交給 QEMU 虛擬 GPU'],kind='rvgpu')
    d.card(995,625,690,150,'主機上的 QEMU 與 GPU',
           ['QEMU 的 virglrenderer：處理 VM 的命令',
            '主機 GPU：更新接收端 VM 的顯示影像'],kind='mesa')
    d.arrow([(1340,460),(1340,625)],kind='mesa',width=4)
    d.arrow([(805,700),(900,700),(900,370),(995,370)],kind='rvgpu',width=5)
    d.text('RVGPU',857.5,330,85,size=20,align='center',color=C['rvgpu'][0])
    d.text('四個 VM terminal + 兩個接收端視窗，對照繪圖、布局與顯示結果。',105,913,1590,size=29,align='center')
    return d.save()


def qa():
    d=Slide(30,TITLES[30])
    d.text('謝謝大家',120,225,1560,size=76,bold=True,align='center')
    d.card(100,450,460,190,'App → wlproxy',['App 用 GL 更新視窗影像','用 Wayland 提交影像與狀態'],kind='app')
    d.card(670,450,460,190,'wlproxy → receiver',['App 與 wlproxy 送出 GL 工作','接收端 GPU 執行繪圖'],kind='wlproxy')
    d.card(1240,450,460,190,'Receiver → display',['DDFW 決定顯示位置與大小','合成結果交給當地視窗系統'],kind='rvgpu')
    d.text('GitHub｜講稿、圖稿與 Demo 原始碼',100,680,1600,size=28,align='center')
    d.text('https://github.com/Mes0903/talks',100,727,1600,size=36,
           color=C['wayland'][0],align='center')
    d.elements[-1]['link']='https://github.com/Mes0903/talks'
    d.svg[-1]='<a href="https://github.com/Mes0903/talks">'+d.svg[-1]+'</a>'
    d.text("Tracing an OpenGL Frame Through AGL's Remote VirtIO-GPU Stack",100,793,1600,size=31,align='center')
    return d.save()


PAGE_ORDER = [1,2,3,103,104,101,102,10,virtio_intro.LOGICAL_PAGE,8,9,
              video_slide.LOGICAL_PAGE,28,12,13,14,109,15,16,17,108,18,19,20,
              6,21,5,23,22,24,29,30]


def build(reuse_existing=False):
    if reuse_existing:
        from repage_slides import reuse_existing_assets
        existing = json.loads((OUT / 'render-manifest.json').read_text())
        known = {item['logical_page'] for item in existing}
        configure_pages({logical: page for page, logical in enumerate(PAGE_ORDER, 1)})
        renderers = {108: component_sender.build_wlproxy,
                     109: component_sender.build_proxy,
                     virtio_intro.LOGICAL_PAGE: virtio_intro.build}
        # Render additions separately so their new filenames cannot overwrite
        # an existing drawing that still needs to move to another page.
        with tempfile.TemporaryDirectory(prefix='ossjp-new-slides-') as temporary:
            staged = Path(temporary)
            additions = {video_slide.LOGICAL_PAGE: video_slide.manifest_entry}
            previous_out = slide_canvas.OUT
            try:
                slide_canvas.OUT = staged
                for logical, render in renderers.items():
                    if logical not in known:
                        entry = render()
                        additions[logical] = lambda page, item=entry: item
            finally:
                slide_canvas.OUT = previous_out
            result = reuse_existing_assets(
                PAGE_ORDER, additions, removals={4,7,25,26,27,105,106})
            for asset in staged.iterdir():
                shutil.copy2(asset, OUT / asset.name)
        print(f'Reused existing assets for {len(result)} slides')
        return
    configure_pages({logical:page for page,logical in enumerate(PAGE_ORDER,1)})
    result=[cover()]
    result+=intro_diagrams.build()
    result+=foundations.build()
    result+=component_core.build()
    result+=component_sender.build()
    result.append(virtio_intro.build())
    result += [overview(8),deployment(),rendering_display()]
    for n in range(12,25):
        result.append(import_diagram.build() if n == 17 else overview(n,ACTIVE[n],DETAILS[n]))
    result += [qemu(),overview(29),qa()]
    result.append(video_slide.manifest_entry(PAGE_ORDER.index(video_slide.LOGICAL_PAGE)+1))
    result.sort(key=lambda item:item['page'])
    assert [item['logical_page'] for item in result]==PAGE_ORDER
    (OUT/'render-manifest.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    (OUT/'page-order.json').write_text(json.dumps(PAGE_ORDER)+'\n')
    for suffix in ['png','svg','excalidraw']:
        for file in OUT.glob(f'*.{suffix}'):
            if file.stem.isdigit() and not 1<=int(file.stem)<=len(result):
                file.unlink()
    print(f'Generated {len(result)} slides')

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reuse-existing', action='store_true',
                        help='preserve existing drawings and update only page-number footers')
    build(reuse_existing=parser.parse_args().reuse_existing)
