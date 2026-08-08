## Opening

各位好，我今天想來跟各位分享一下 virtio-gpu，我們前陣子為 semu 這個精簡的 RISC-V 虛擬機器實作了 virtio-gpu 的功能，目前 2D 的部分已接近尾聲了，而 3D（VirGL）的部分還在進行

---

## Outline

這是今天的 outline。 我們會先簡單講一下這場演講的目標，之後會簡單介紹一下歷史，接著提一下現在要做 GPU virtualization 的幾種做法，最後進到 virtio-gpu 本身，以 virtio-gpu 2D 為主來介紹 virtio-gpu 的 infrastructure，最後提一下 3D 的差別與實作時可能要注意的地方

- Motivation
- history
- GPU virtualization
- virtio-gpu architecture 與 command
- 建議的實作路徑
- 一些題外話
- Demo

---

## Motivation

在此之前，我們有注意到已經有許多很棒的 virtio-gpu 實作分享了，也有人專門為 Mesa 本身開了一場 talk。 顯然他們的實作都比我們完整，因此我也在想今天這場 talk 我們可以提供些什麼新東西

後來我發現，由於 3D 的部分，更準確的說是 Mesa 與 virglrenderer 的部分，比較有趣也比較困難，所以大部分的分享都圍繞著加速的主題在講。 因此我想我們可以回到比較 basic 的部分，為各位介紹一下 virtio-gpu 本身的 infrastructure，同時給各位一張 Big picture，讓各位知道如果想要為自己的虛擬機器實作 virtio-gpu，能有什麼做法，然後順便提一下歷史

因此這場 talk 是為那些沒有碰過 virtio-gpu 的人準備的 overview，因為如果你已經碰過了，那今天大部分的內容你應該就都已經知道了

在今天的演講中，我還把幾場很棒的 talk 的內容稍微整理了進來，主要用於簡介其他的部分，以讓大家在聽到有興趣的主題時，可以更方便的找到一個引路磚

---

## history

這裡我會簡單整理一下 Dave Airlie 本人 2014 年在演講中所給出的內容。 如果對這段有興趣，可以去聽聽這場演講，這是一場很棒的演講

> 給 YT link：https://www.youtube.com/watch?v=rPeMrmeLTig

virtio-gpu 起源於 Dave Airlie 的專案 Virgil。 當時 Dave 想為 QEMU 做一顆 virtual 3D GPU，好讓 guest 作業系統可以使用到 host 的 GPU 加速，卻又不用直接把實體的 GPU 直通給 guest。 做成 virtual GPU 的好處是它能夠正常的接近 Linux graphic stack，同時仍像一個合理的 virtio 裝置，進而避免產生一堆專門為 OpenGL 設計的 API remoting

在 Virgil 之前，各家的虛擬機器也已經有在嘗試支援 GPU virtualization 了。 如 VMware 有 SVGA II，但它是 closed source 的，並且早期他們的 3D support 是圍繞 DirectX 9 建立的。 但這在當時至少證明了 virtual GPU 的需求的確存在，但沒有給出一個可以建構在 QEMU 上面的設計

VirtualBox 當時則有一個 open-source 的 graphics adapter，但他們把太多的抽象層建在了 OpenGL 之上。 這個決策的問題是 OpenGL 非常巨大，它有數十年的 state、compatibility rules、extension 等行為，以及奇怪的 corner case。 如果把 OpenGL 變成虛擬裝置的介面，就必須驗證一個橫跨 guest 與 host 的巨大 API 邊界，非常不好維護 

最後是 vGallium，這比較接近 Dave 當時想要的方向。 它使用 Gallium 的裝置介面，但停在離 Dave 想要的結果還差一層的位置。 Guest 端會送出 Gallium，然後 host 必須跑一個附帶特殊 API 的 Gallium 驅動程式。 因此它足夠底層，能夠避免把不必要的 state 也附帶進來，也足夠高層，能夠把底層硬體的實作給包裝起來

但它的問題是還不夠通用，它是一個只有在 host 驅動程式 expose 出特殊的 Gallium 介面時才能用的 QEMU feature。 而 Dave 想要大家能跑在現有的 OpenGL stack 上

但這給了 Dave 啟發，因為它證明類似 Gallium 的這種虛擬化是可行的。 因此最後 Dave 選擇的做法是基於 Gallium，專案一開始聚焦在 Linux 上，最初 Dave 的目標是先讓 Linux guest stack 跑起來：kernel、X.Org、Mesa、QEMU 與 host renderer 等

後來我們通常會將 Virgil 這個名詞用來指 virtual 3D GPU 這個想法，而 VirGL/Venus 則用來指圍繞它的 Mesa/renderer stack（目標分別為 OpenGL 與 Vulkan）。 現在除了 Linux 與 macOS host，Windows host 也能支援 VirGL 了，但 Venus 的部分還不完整，而 windows guest 的部分則是一個尚未 Merge 的 pull request

> 給連結：https://github.com/virtio-win/kvm-guest-drivers-windows/pull/943

另外，就在最近，Mesa 26.1.0 宣布 VirGL 已經不再被視為 maintained 的了。 如果之後沒有新的 maintainer 長期接手，相關 code 可能會逐漸被遺棄。 但 VirGL 仍是一個很好的入門例子，因此我們今天還是會以 VirGL 為主來做解釋

> 給連結：https://lists.freedesktop.org/archives/mesa-announce/2026-May/000849.html

---

## GPU virtualization

這部分我參考了 Rob Clark 在 XDC 2022 關於 ChromeOS virtgpu DRM native contexts 的演講，並做了一些補充來介紹

現在要做 GPU virtualization，按照 wikipedia 上的分類（不是一個很嚴謹的分類，但足以讓我們 mental model 了），有下面四種作法：

- Device emulation
  - 用軟體完整模擬某顆 GPU 的行為
  - 比較常出現在舊硬體、遊戲主機模擬器，或只需要非常基本顯示能力的情境
- API / protocol remoting
  - guest 不直接控制實體 GPU，而是把某種 graphics protocol 送到 host
  - host 端再把這些 protocol 轉成 host graphics stack 能執行的工作
  - virtio-gpu 可以放在這一類，但要講得更精準一點：virtio-gpu 比較像一個可以承載多種 graphics protocol 的 virtual GPU transport
    - virtio-gpu 2D 是 frame transport：guest 已經把 frame 算好了，device 主要負責 resource、backing、transfer、scanout 和 flush
    - virtio-gpu 3D / VirGL 是 renderer protocol transport：guest 送來的是 VirGL command stream，host 端由 virglrenderer 翻成 host OpenGL work
    - Venus 是 Vulkan protocol transport：guest 端的 Venus driver 會把 Vulkan work 序列化，host 端由 virglrenderer 的 Venus backend 處理
    - DRM native context（vDRM）則把邊界再往 native driver protocol 下移，用 device-specific protocol 換來更薄的 host component，以及更少高頻 guest-host round trip。 這部分 Rob Clark 提供了很好的 talk，有興趣的可以去看一下
    - Rob Clark's native context talk：https://www.youtube.com/watch?v=9sFP_yddLLQ
  - virtio-gpu 傳統上主要討論 graphics，但也有人嘗試把同一套 transport / native-context 思路延伸到 compute，例如 Ray Huang 的 GPU compute virtualization with VirtIO
    - Ray Huang's talk：https://www.youtube.com/watch?v=ngyBOTi6oHg&t=267s
- Fixed pass-through
  - 把整張實體 GPU 直接指派給某一台 VM
  - guest 會載入原生 GPU driver，並且獨佔那張 GPU
  - 需要硬體與平台支援
  - 如 QEMU/KVM VFIO GPU passthrough
- Mediated pass-through
  - 理想狀況下，一張實體 GPU 可以直接切給多個 guest 使用，並得到接近 native 的效能
  - 需要硬體、firmware、driver 與平台一起支援
  - 如 NVIDIA vGPU 與 SR-IOV

今天的重點會放在 virtio-gpu 2D 和 3D。 2D 沒有 3D 加速，所以除非你的環境中沒有 GPU，否則在正常的桌面環境下你不會想使用它。 但它非常適合拿來理解 virtio-gpu infrastructure，因為它能讓你把 virtqueue、resource、backing、transfer、scanout、flush、cursor 與 interrupt 全部串起來。 3D 則會在這個基礎上接到 VirGL / virglrenderer，讓 guest 送出的 renderer work 可以交給 host graphics stack 執行

---

## virtio-gpu architecture 與 command

接下來我們會來談一下 virtio-gpu 的 architecture 與 command。 我們會先看 2D 的部分，因為它沒有 3D 加速，這讓我們可以先不去管 rendering 的部分，而是先專注在 display 的部分上，這會是個很好的用來理解架構的例子。 window system 我會先以 X11 為例子，後面我們會看到在這個架構下，開啟一個 glx application 會有哪些操作

這部分其實 Dave Airlie 的演講也講得很好，但因為那場演講已經有點久以前了，所以我將演講內容整理了出來，重新把圖畫了一遍，並加了一些例子來幫助理解

### virtio-gpu 2D：命令想解決什麼

最小的 virtio-gpu 2D 裝置可以先想成一個單純的 display device。 它提供 controlq、cursorq 和 event path。 Controlq 承載主要的 2D command，cursorq 處理高頻的游標更新，event path 則讓 host 可以通知 guest 顯示狀態改變

第一個 command 是 `GET_DISPLAY_INFO`。 Guest 一開始需要知道 host 目前提供哪些 display output。 對單一螢幕來說，這通常就是一個 scanout 和一組解析度。 Guest kernel driver 拿到這些資訊後，才能建立正常的 KMS modesetting 狀態

接著要有一個能被 device 顯示的物件，這就是 resource。 Guest 會配置一個 resource id，然後要求 host device 建立對應的 resource object。 在 2D software path 裡，這個 resource 可以想成一張 image。 在 Xorg modesetting 的 2D scanout path 裡，它基本上就是整個桌面最後要送到螢幕的 pixel data

`RESOURCE_CREATE_2D` 負責建立這個 resource。 它會帶 resource id、format、width 與 height。 這一步讓 device 端有一個可以用 resource id 找回來的 image object，後面的 transfer、scanout、flush 與 cursor path 都會引用同一個 resource

Resource 存在之後，guest 就能設定 scanout。 `SET_SCANOUT` 的語意是：某個 output 會顯示某個 resource 的某個 rectangle。 這個 rectangle 有 resource 內的 x/y offset、width 與 height。 在最常見的單螢幕情況下，這個 rectangle 就是整個 resource。 在 multi-head layout 裡，也可以讓不同 scanout 顯示同一個大 resource 的不同區域

![virtio-gpu 2D scanout model](image/2D-scanout.png)

到這裡，我們有了 host device 端的 resource，也知道哪個 scanout 要看哪個 resource。 下一個問題是 pixel data 在哪裡。 由於 Guest 裡的 framebuffer memory 很大，而且在實體記憶體上通常不是一整段連續區域。 如果每次更新畫面都把整張 framebuffer 塞進 virtqueue descriptor chain，descriptor 數量很快就會變成問題。 Virtio-gpu 因此把「resource」和「guest pages」的關係獨立成了 attach-backing API

`RESOURCE_ATTACH_BACKING` 會替 resource 掛上一組 guest physical address / length entries。 這些 entries 描述的是 guest pages。 Device 會記住這個 resource 對應到哪一串 guest-side backing byte stream，之後 transfer 才知道要從哪裡讀 pixels

![virtio-gpu 2D resource and backing model](image/2D-resource-backing.png)

對 2D device 來說，真正搬 pixels 的 command 是 `TRANSFER_TO_HOST_2D`。 Guest 在自己的 memory 裡產生 pixels，然後用 transfer 告訴 host：這個 backing offset 開始、這個 rectangle 對應的內容要同步到 host resource。 Host device 收到後，會把指定區域從 guest backing 複製到 host-side resource storage

Transfer 之後，guest 會用 `RESOURCE_FLUSH` 發布更新。 Flush 只對要被顯示的 resource 有意義。 Guest 可以先把資料同步到 host resource，最後再用 flush 告訴 display backend 哪個區域要變成可見畫面

![virtio-gpu 2D transfer and flush model](image/2D-transfer-flush.png)

讓我們簡單做個總結：`GET_DISPLAY_INFO` 讓 guest 認識輸出，`RESOURCE_CREATE_2D` 建立 host device 端的 image object，`RESOURCE_ATTACH_BACKING` 把 guest memory 接到 resource，`TRANSFER_TO_HOST_2D` 同步 pixels，`SET_SCANOUT` 決定哪個輸出看哪個 resource，`RESOURCE_FLUSH` 則把更新發布給 display backend

### 用 glxgears 走一次 virtio-gpu 2D

現在讓我們以一個 glx application 來當例子，把剛才的命令放回 Linux graphics stack 裡看

當虛擬機器開機時，Linux virtio-gpu driver 會 probe device，建立 DRM device、KMS object、controlq 與 cursorq。 這時會送 `GET_DISPLAY_INFO`，取得 scanout 資訊。 Host emulator 此時已經有 SDL 視窗，但還沒有 guest 提供的 scanout resource，所以畫面還沒有真正的桌面內容

接著執行 `startx`。 Xorg 載入 modesetting driver，在 `ScreenInit()` 階段建立 GBM device，並建立整個 X screen 用的 front BO 和 cursor BO。 在 virtio-gpu 2D path 裡，front BO 會走 dumb buffer creation：Xorg 透過 GBM / Mesa GBM backend 進到 `DRM_IOCTL_MODE_CREATE_DUMB`，DRM core 呼叫 virtio-gpu driver 的 dumb create callback，driver 建立 GEM shmem object，配置 resource id，送出 `RESOURCE_CREATE_2D` 和 `RESOURCE_ATTACH_BACKING`

Xorg 接著把 front BO 做成 DRM framebuffer，讓 root screen pixmap 連到這塊 storage。 KMS primary plane 選到這個 framebuffer 後，virtio-gpu driver 會用 `SET_SCANOUT` 把 scanout 指到對應 resource。 畫面內容更新時，driver 會用 `TRANSFER_TO_HOST_2D` 把 dirty pixels 同步到 host，再用 `RESOURCE_FLUSH` 發布更新。 這就是 `startx` 後 SDL 視窗開始看到桌面和 xterm 的主線

再來啟動 `glxgears`。 App 會先透過 `XCreateWindow()` 或 toolkit 建立 X Window。 X server 端得到一個 Window XID，並把它當成可繪圖的 X drawable 管理。 這一步建立的是 window system object

`glxgears` 呼叫 `glXMakeCurrent()` 後，Mesa swrast path 會為這個 GLX drawable 建立 client-side color buffer。 在這條 2D path 裡，這份 App window buffer 是 Mesa userspace 裡的 `sw_displaytarget`，可以來自 heap memory 或 SysV SHM。 softpipe / llvmpipe 會在 guest CPU 上執行 draw call，並把 pixels 寫進這份 client-side buffer

App 呼叫 `glXSwapBuffers()` 時，Mesa drisw 會用 `XPutImage` 或 `XShmPutImage` 把 client-side buffer 的 pixels 送回 X server。 如果沒有 compositor，X server 會依照 window position 和 clip region，把 pixels 寫進 screen pixmap，也就是底下 backed by front BO 的整張桌面 buffer。 如果有 compositor，pixels 會先落到 redirected pixmap，之後 compositor 再合成到 screen pixmap / front BO

最後由 Xorg modesetting 把 dirty region 交給 DRM/KMS。 常見路徑是 `drmModeDirtyFB()` 進到 `DRM_IOCTL_MODE_DIRTYFB`，virtio-gpu driver 在 primary plane update 裡送出 `TRANSFER_TO_HOST_2D` 和 `RESOURCE_FLUSH`。 Host emulator 收到這兩個 command 後，更新 host-side image storage，SDL 視窗就會看到 `glxgears` 的下一幀

![virtio-gpu 2D application flow](image/virtio-gpu-2d-glxgears-flow.png)

> 修一下這張圖

### virtio-gpu 3D：在 2D 基礎上多了什麼

3D 的分界出現在 rendering path。 2D 是 guest 先算好 pixels，再把 frame update 送到 host。 3D 則是在 App 還在 draw 的時候，就透過 virtio-gpu 把 renderer work 送到 host，讓 host renderer backend 參與產生畫面

第一組新增概念是 capset。 `VIRTIO_GPU_F_VIRGL` 只表示 device 支援 VirGL 這類 3D path。 Guest Mesa 還需要知道 host renderer 的實際能力，所以會用 `GET_CAPSET_INFO` 查 capset 的 id、version 與大小，再用 `GET_CAPSET` 取得真正的 capability blob。 Mesa 會根據這份 caps 決定能使用哪些 format、shader feature 與 renderer command

> 補圖

第二組是 context。 2D path 的 resource 大多只需要進 resource table。 3D path 的 renderer work 要掛在某個 rendering context 底下。 `CTX_CREATE` 和 `CTX_DESTROY` 會建立與釋放 renderer context，`CTX_ATTACH_RESOURCE` 和 `CTX_DETACH_RESOURCE` 則決定某個 context 可以使用哪些 resource

第三組是 3D resource。 `RESOURCE_CREATE_3D` 的目的和 `RESOURCE_CREATE_2D` 類似，都是建立 device 端可引用的 resource。 但 3D resource 可能是 texture、render target、depth/stencil buffer、vertex buffer 或 uniform buffer，所以建立時會多出 target、bind flags、array size、mip level 與 sample count 這類 renderer 需要的資訊

第四組是 3D transfer。 `TRANSFER_TO_HOST_3D` 用來把 guest backing 或 staging data 同步到 renderer resource，例如 texture upload 或 buffer upload。 `TRANSFER_FROM_HOST_3D` 則用於 readback，例如 `glReadPixels()` 需要把 host renderer 產生的內容讀回 guest-visible memory

> 補圖

最後是 `SUBMIT_3D` 和 fence。 Mesa VirGL driver 會把 draw、clear 與 state change 等 OpenGL work 編成 VirGL command stream，再透過 `DRM_IOCTL_VIRTGPU_EXECBUFFER` 交給 kernel

Linux virtio-gpu driver 會把這段 command stream 包成 `SUBMIT_3D` 送到 host。 Host emulator 會依照 ctx id 找到 renderer context，把 payload 交給 virglrenderer。 Fence 則用來表示 host renderer work 的完成點

Display path 仍然會回到 `SET_SCANOUT` 和 `RESOURCE_FLUSH`。 差別在於 2D 的 scanout resource 裡是 guest 已經算好的 pixels。 3D 的 scanout resource 通常是 host renderer backend 產生的 texture 或 render target

### 用 glxgears 走一次 virtio-gpu 3D

3D path 的開機階段會多出 capability setup。 Guest kernel probe virtio-gpu 時，會看到 `VIRTIO_GPU_F_VIRGL`，接著用 `GET_CAPSET_INFO` 建立 capset 清單，也會用 `GET_DISPLAY_INFO` 建立 scanout 狀態。 Host emulator 端會初始化 virglrenderer，準備處理後面的 context、resource 與 submit

`startx` 啟動後，Xorg modesetting 會啟用 glamor / EGL / DRI3 path。 Xorg 自己的 screen pixmap、front BO 和後續 composition 可以走 GBM / DRI image / VirGL resource。 這時 Xorg 作為 display owner，一樣會把最後要輸出的 framebuffer 接到 KMS primary plane，並透過 virtio-gpu display path 更新 host display backend

啟動 `glxgears` 後，App 先建立 X Window。 接著 Mesa GLX DRI3 會透過 X server 的 DRI3 open path 取得 DRM fd，並載入 VirGL driver。 Mesa VirGL winsys 會用 `DRM_IOCTL_VIRTGPU_GETPARAM` 查 device 參數，用 `DRM_IOCTL_VIRTGPU_GET_CAPS` 取得 capset，kernel 底下對應到 `GET_CAPSET`

Mesa 建立 GLX drawable 後，會配置 App window buffer。 在 DRI3/VirGL path 裡，這份 buffer 是 DRI image / Gallium resource / VirGL resource

Mesa 會走 `DRM_IOCTL_VIRTGPU_RESOURCE_CREATE`，Linux virtio-gpu driver 建立 GEM object 和 resource id，送出 `CTX_CREATE`、`RESOURCE_CREATE_3D` 和 `RESOURCE_ATTACH_BACKING`。 Mesa 接著把這個 image 匯出成 dma-buf fd，透過 DRI3 PixmapFromBuffer 交給 X server。 X server glamor path 會把 fd 匯入成 Pixmap / texture

GL draw 發生時，Mesa VirGL driver 會把 OpenGL state 和 draw call 編成 VirGL command stream。 `glXSwapBuffers()` 會先 flush 這些 GL command，進入 `DRM_IOCTL_VIRTGPU_EXECBUFFER`，kernel 送出 `SUBMIT_3D`。 Host emulator 把 command stream 複製到 host buffer 後交給 virglrenderer，virglrenderer 在 host OpenGL context 裡更新 App window buffer 對應的 renderer resource

GL flush 完成後，Mesa DRI3 loader 會用 X Present 把 back buffer 對應的 X Pixmap 交給 X server。 Xorg 接著依照目前的 Present / glamor / modesetting 狀態決定要 page flip、copy，或合成到 screen pixmap

最後要顯示的 buffer 會經過 DRM/KMS 進到 virtio-gpu display driver，driver 用 `SET_SCANOUT` 和 `RESOURCE_FLUSH` 把 scanout resource 發布到 host。 Host emulator 會從 virglrenderer 查到這個 resource 對應的 host GL texture，SDL 視窗就會看到畫面

![virtio-gpu 3D glxgears flow](image/virtio-gpu-3d-glxgears-flow.svg)

> 補圖

3D 的整體流程可以壓成下面這條線：

```text
boot
  -> VIRTIO_GPU_F_VIRGL
  -> GET_CAPSET_INFO
  -> GET_DISPLAY_INFO

startx / Xorg modesetting + glamor
  -> GBM / DRI image / VirGL resource
  -> RESOURCE_CREATE_3D
  -> RESOURCE_ATTACH_BACKING
  -> SET_SCANOUT / RESOURCE_FLUSH

glxgears
  -> XCreateWindow
  -> DRI3Open 取得 DRM fd
  -> Mesa VirGL winsys
  -> GETPARAM / GET_CAPS
  -> GET_CAPSET
  -> 建立 DRI3 back buffer
  -> CTX_CREATE
  -> RESOURCE_CREATE_3D
  -> RESOURCE_ATTACH_BACKING
  -> DRI3 PixmapFromBuffer
  -> GL draw 編成 VirGL command stream
  -> DRM_IOCTL_VIRTGPU_EXECBUFFER
  -> SUBMIT_3D
  -> virglrenderer updates host texture
  -> X PresentPixmap
  -> Xorg Present / glamor / modesetting
  -> SET_SCANOUT / RESOURCE_FLUSH
  -> host SDL window updates
```

所以 2D 和 3D 可以用一句話分開：2D 的 host emulator 收到的是已完成的 pixels。 3D 的 host emulator 收到的是能讓 host renderer 產生 pixels 的 renderer work。 實作 3D 時，工作量會落在 renderer context、resource lifetime、payload lifetime、fence completion，以及 host graphics API 的同步問題上

## 建議的實作路徑

前面把 command 串起來後，實作順序就很清楚了。 如果今天是從零開始寫一個模擬器，我會建議先不要一開始就碰 VirGL，而是先讓 2D 路徑穩定

第一步是先確認 virtio 裝置本身正確：feature negotiation、MMIO register、queue setup、descriptor chain parser、used ring、interrupt 與 reset path。 這些東西在 2D 和 3D 都會用到，如果這層不穩，後面 virglrenderer 的錯誤會很難 debug

第二步是做最小的 2D 顯示。 先支援 `GET_DISPLAY_INFO`、`RESOURCE_CREATE_2D`、`RESOURCE_ATTACH_BACKING`、`TRANSFER_TO_HOST_2D`、`SET_SCANOUT` 與 `RESOURCE_FLUSH`。 這時候只要 guest 能開 KMS、Xorg 或 Weston，並且畫面能正常更新，就代表你的 virtqueue、resource 與 display backend 大致通了

第三步再補 cursor。 Cursor 看起來只是小功能，但它會逼你處理 cursorq、hotspot、signed coordinate、alpha 與 primary plane / cursor plane 的合成順序。 這些問題很適合在進 3D 前先解掉

最後才進到 3D。 這時候要補的是 `VIRTIO_GPU_F_VIRGL`、capset、context、`RESOURCE_CREATE_3D`、3D transfer、`SUBMIT_3D`、fence 與 virglrenderer integration。 測試時也不要只看有沒有畫面，因為 guest fallback 到 software rendering 時一樣可能有畫面。 至少要看 `glxinfo -B` 的 renderer string、render node 是否出現，以及一個實際的 GL workload 能不能跑

## 一些題外話

這邊我想用兩個開發時遇到的問題，補一下 Linux DRM/KMS object、virtio-gpu object 與 host resource 之間的關係。 他們大多是比較 lagacy 的 code，也因此沒那麼複雜，很適合當作範例來對照一下架構。 前面講 command 時，我們看到的是 `resource_id`、`rect`、`offset` 這些很小的協定欄位。 實際跑起來時，這些欄位是從 KMS plane、DRM framebuffer 與 GEM object 一層一層取出來的

第一個問題與 stride 有關

在 Linux KMS 裡，user-space 建立 dumb buffer 時會透過 `DRM_IOCTL_MODE_CREATE_DUMB`，對應的 UAPI 結構是 `struct drm_mode_create_dumb`。 User-space 會給 width、height 與 bpp，kernel 會回 handle、pitch 與 size。 這裡的 pitch 就是同一個 plane 裡，下一列像素相對於上一列像素起點的 byte distance

接著 user-space 會用 `DRM_IOCTL_MODE_ADDFB2` 把 GEM handle 註冊成 framebuffer，這個 ioctl 對應 `struct drm_mode_fb_cmd2`。 這個結構裡有 `handles[]`、`pitches[]`、`offsets[]` 與 `pixel_format`。 Kernel 端建出來的 `struct drm_framebuffer` 也會保存同一組 layout 資訊

> 補圖

如果要算某個像素在 buffer 裡的位置，概念上會是：

```text
offsets[plane] + pitches[plane] * y + cpp * x
```

但到了 virtio-gpu 2D command，這個資訊被壓扁了。 `RESOURCE_CREATE_2D` 只有 `resource_id`、`format`、`width` 與 `height`。 `TRANSFER_TO_HOST_2D` 也只有 `rect`、`offset` 與 `resource_id`。 也就是說，Linux KMS 的 `pitches[]` 沒有直接出現在 virtio-gpu 2D 的 command 裡

由於 `TRANSFER_TO_HOST_2D` 的 rect 是用像素表示，但實際搬資料時必須換算成 byte range，因此會需要知道每一列要跳多少 byte。 如果裝置端用的 stride 與 guest driver 設的 stride 不一致，輸出結果就會有問題。 因此對於 stride 的值，他慢慢的就變成一個大家默認的值了

QEMU 在 `RESOURCE_CREATE_2D` 時會先把 virtio-gpu format 轉成 pixman format，再用 pixman 的 bpp 算出 host image 的 row stride。 對我們現在看的 32 bpp 2D resource 來說，這個值就是 `width * 4`：

```c
static bool calc_image_hostmem(pixman_format_code_t pformat,
                               uint32_t width, uint32_t height,
                               uint32_t *hostmem,
                               uint32_t *rowstride_bytes)
{
    uint64_t bpp = PIXMAN_FORMAT_BPP(pformat);
    uint64_t stride =
        (((uint64_t)width * bpp + 0x1f) >> 5) * sizeof(uint32_t);
    uint64_t size = (uint64_t)height * stride;

    *hostmem = size;
    *rowstride_bytes = stride;
    return true;
}
```

Linux virtio-gpu 的 dumb buffer callback 也用同一個 layout。 `DRM_IOCTL_MODE_CREATE_DUMB` 進到 `virtio_gpu_mode_dumb_create()` 後，driver 會把 pitch 算成 `width * 4`，建立 `struct virtio_gpu_object_params`，再往下建立 GEM object 與 virtio-gpu resource：

```c
int virtio_gpu_mode_dumb_create(struct drm_file *file_priv,
                                struct drm_device *dev,
                                struct drm_mode_create_dumb *args)
{
    uint32_t pitch;

    if (args->bpp != 32)
        return -EINVAL;

    pitch = args->width * 4;
    args->size = ALIGN(pitch * args->height, PAGE_SIZE);

    params.format =
        virtio_gpu_translate_format(DRM_FORMAT_HOST_XRGB8888);
    params.width = args->width;
    params.height = args->height;
    params.size = args->size;
    params.dumb = true;

    ret = virtio_gpu_gem_create(file_priv, dev, &params,
                                &gobj, &args->handle);
    args->pitch = pitch;
    return ret;
}
```

這裡可以看到一個很重要的關係：DRM framebuffer 保存的是 KMS 眼中的 layout，virtio-gpu resource 保存的是裝置協定裡的 `resource_id`、format、width 與 height。 `TRANSFER_TO_HOST_2D` 只帶 `offset` 和 `rect`，所以 guest driver 和 host device model 必須對同一個 resource layout 有一致的理解

第二個是 cursor alpha

這個問題更能看出 Linux DRM/KMS 的 object 分層。 一個 cursor image 從 user-space 到 virtio-gpu command，會先落在 cursor plane 的 framebuffer 上。 Framebuffer 裡的 `obj[0]` 指向 GEM object，而 virtio-gpu driver 可以用 `gem_to_virtio_gpu_obj()` 取回外層的 `struct virtio_gpu_object`，再從 `hw_res_handle` 拿到要填進 virtio-gpu command 的 `resource_id`

> 補圖

Linux 端在初始化 plane 時，primary plane 和 cursor plane 允許的 format 不一樣。 Primary plane 常見的是 `XRGB8888`，cursor plane 則會接受 `ARGB8888`，因為 cursor 需要 alpha。 這些格式會放在 `struct drm_plane` 的 `format_types[]` 裡，後面更新 plane 時會在 `drm_plane_has_format()` 內檢查格式是否正確

但問題在於 cursor 底下那塊 memory 通常仍然是 dumb buffer。 在 virtio-gpu 的 dumb create 路徑裡，會建立 `struct virtio_gpu_object_params`，再建立 `struct virtio_gpu_object`。 這個 create resource 的階段，2D resource format 會被建立成 `XRGB8888` 對應的 virtio-gpu format。 也就是說，virtio-gpu resource 記得的格式，固定會是「沒有 alpha 的 XRGB」

雖然後面 user-space 設定 cursor 時會走 `DRM_IOCTL_MODE_CURSOR2`，對應 `struct drm_mode_cursor2`。 Kernel 的 cursor ioctl 會進入 universal cursor plane 路徑，建立一個 framebuffer request，並把 cursor framebuffer 的 `pixel_format` 設成 `DRM_FORMAT_ARGB8888`。 接著 virtio-gpu 的 framebuffer create callback 會把同一個 GEM object 包成 `struct virtio_gpu_framebuffer`

因此 Linux DRM/KMS 的格式語意分布在了不同層。 Resource 本身有一個 format，而 DRM framebuffer 本身又有一個 format，但因為 Virtio-gpu cursor command 最後只會留下 resource id 與位置資訊，不會留下 format，所以 Linux 這端沒有辦法去檢查到 Resource 實際上的 format 是否合法，只能去檢查 DRM framebuffer 的格式

所以之後顯示端在解讀 cursor pixels 的 resource format 時，其值仍是 `RESOURCE_CREATE_2D` 命令所設定的 XRGB，導致 alpha 被忽略。 可見的結果通常是 cursor 變成黑底方塊、透明區域不透明，或邊緣 alpha 錯誤

QEMU 的處理方式很直接，結構體 `QEMUCurso` 內根本沒有 format 欄位：

```c
/* include/ui/console.h */
/* cursor data format is 32bit RGBA */
typedef struct QEMUCursor {
    uint16_t width, height;
    int hot_x, hot_y;
    int refcount;
    uint32_t data[];
} QEMUCursor;
```

接著在 SDL2 後端的 `sdl_mouse_define()` 內會直接把它寫死為 ARGB 的 channel masks：

```c
guest_sprite_surface =
    SDL_CreateRGBSurfaceFrom(c->data, c->width, c->height, 32, c->width * 4,
                             0xff0000, 0x00ff00, 0xff, 0xff000000);
```

從這兩個例子我們其實可以看到一件事：由於 virtio-gpu 2D command 是很小的 transport protocol，它不會完整重現 Linux DRM/KMS 裡的每個狀態。 所以在實作時，你往往不能只看 command 的結構與定義，還需要進去看 Mesa、window system 與 Linux DRM/KMS 裡面的實作

## Demo

最後來看 semu 的 demo。 Semu 是一個精簡的 RISC-V 模擬器，現在已經可以跑 Linux kernel，也能透過 virtio-gpu 2D 把 guest 產生的畫面送到 host 視窗。 這裡 demo 的重點放在確認剛剛講的 infrastructure：virtqueue、descriptor、resource、backing、transfer、scanout、flush、cursor 與 interrupt 都能串起來

> 現場 demo
