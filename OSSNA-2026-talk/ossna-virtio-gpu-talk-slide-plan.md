# OSSNA virtio-gpu talk slide plan

這份 plan 的目標是把講稿拆成投影片結構。 `Visible` 是投影片上看到的內容，`Image` 是投影片要放的圖，`Notes` 則保留完整講稿，之後會放進 PowerPoint speaker notes

## 01. Demystifying VirtIO-GPU: Building a Graphics Virtualization Bridge From Scratch

Template: title

Visible:

- Demystifying VirtIO-GPU: Building a Graphics Virtualization Bridge From Scratch
- Yung-Tse Cheng (National Taiwan Normal University)
- Sheng-Wen (Colin) Cheng (The University of Texas at Austin)
- May 18, 2026

Notes:

中文原文

各位好，我今天想來跟各位分享一下 virtio-gpu，我們前陣子為 semu 這個精簡的 RISC-V 虛擬機器實作了 virtio-gpu 的功能，目前 2D 的部分已接近尾聲了，而 3D 的部分還在進行

英文譯文

Hi everyone. My name is 鄭詠澤，and his name is 鄭聖文

Today I want to talk about virtio-gpu. Recently we implemented virtio-gpu support for semu, which is a small RISC-V virtual machine. The 2D part is now close to complete, while the 3D part is still in progress.


### 02. Outline

Template: bullets

Visible:

- Motivation and Background
- Introduction to virtio-gpu 2D
- Role of the Graphics Stack
- Pitfalls Found During Implementation
- Supplementary Topics and Demo

Notes:

中文原文

這是今天的 outline。 我們會先簡單講一下這場演講的 motivation and background，接著進到 virtio-gpu 2D。 之後會把 2D display infrastructure 放回 Xorg 和 Mesa 的路徑裡，看 graphics stack 如何一起完成畫面更新。 最後會看幾個實作時遇到的問題，再補充 3D 相關主題與 demo

英文譯文

This is today's outline. We will start with the motivation and background, then move into virtio-gpu 2D. After that, we will put the 2D display infrastructure back into the Xorg and Mesa path and look at how the graphics stack updates the screen. At the end, we will cover a few implementation pitfalls, then move to supplementary topics and the demo.


## 03. Motivation and Background

Template: title

Visible:

- Motivation and Background

Notes:

中文原文

接下來先進入 motivation and background

英文譯文

OK, let's start with the motivation and background.


### 04. Motivation

Template: bullets

Visible:

- Most virtio-gpu talks focus on acceleration mechanisms.
- This talk starts one layer below: the building blocks that make virtio-gpu work.
- Inspired by Dave Airlie's Virgil talk, we focus on the implementation big picture: what has to exist before 3D acceleration becomes meaningful?

Notes:

中文原文

在此之前，我們有注意到已經有許多很棒的 virtio-gpu 實作分享了，也有人專門為 Mesa 本身開了一場 talk。 顯然他們的實作都比我們完整，因此我也在想今天這場 talk 我們可以提供些什麼新東西

後來我發現，由於 3D 的部分，更準確的說是 Mesa 與 virglrenderer 的部分，比較有趣也比較困難，所以大部分的分享都圍繞著加速的主題在講。 因此我想我們可以回到比較 basic 的部分，為各位介紹一下 virtio-gpu 本身的 infrastructure，同時給各位一張 Big picture，讓各位知道如果想要為自己的虛擬機器實作 virtio-gpu，能有什麼做法，然後順便提一下歷史

因此這場 talk 是為那些沒有碰過 virtio-gpu 的人準備的 overview，因為如果你已經碰過了，那今天大部分的內容你應該就都已經知道了

在今天的演講中，我還把幾場很棒的 talk 的內容稍微整理了進來，主要用於簡介其他的部分，以讓大家在聽到有興趣的主題時，可以更方便的找到一個引路磚

其中一個直接啟發，是 Dave Airlie 在 2014 年關於 Virgil 的 talk。 我不會在前面花太多時間講完整歷史，而是先保留這場 talk 帶來的問題意識，後面談到 3D 時再回到 Virgil、VirGL 和後續相關的方向

英文譯文

Before preparing this talk, we noticed that there are already many excellent talks about virtio-gpu implementations. There are also talks dedicated to Mesa itself. Those implementations are obviously more complete than ours, so I was thinking about what this talk could add.

I later realized that most talks naturally focus on acceleration, because the 3D part, more precisely Mesa and virglrenderer, is more interesting and more difficult. So for this talk, I want to go back to the basic infrastructure of virtio-gpu itself. The goal is to give you the big picture, so that if you want to implement virtio-gpu for your own virtual machine, you know what pieces are involved. I will also include a bit of history along the way.

So this talk is an overview for people who have not worked with virtio-gpu before. If you have already worked on it, most of the material today will probably be familiar.

I also summarize parts of several good talks in this presentation. The purpose is not to replace those talks, but to give you pointers, so that if a topic sounds interesting, you know where to start digging deeper.

One direct inspiration is Dave Airlie's talk about Virgil. I will not spend much time on the full history up front. Instead, I want to put the motivation from that talk here, and then come back to Virgil, VirGL, and the related directions when we reach the 3D part.


### 05. GPU Virtualization Paradigms

Template: image

Visible:


Image:

`image/gpu-virtualization-classes-summary.png`

Notes:

中文原文

現在我們先看一下要提供 vGPU，總共有哪些做法

這部分我參考 Rob Clark 在 XDC 2022 的演講，並做了一些補充。 這個分類不是非常嚴謹的 taxonomy，但足夠拿來建立 mental model。 為了節省時間，我會用一張表格快速帶過四種常見方向

第一種是 device emulation，也就是用軟體完整模擬某顆 GPU 的行為。 這比較常出現在舊硬體的模擬器

第二種是 API / protocol remoting。 Guest 不直接控制實體 GPU，而是將某種 graphics protocol 送到 host，host 再把它轉成 host graphics stack 能執行的工作。 virtio-gpu 就屬於這一類

第三種是 fixed pass-through，也就是把整張實體 GPU 指派給某一台 VM。 Guest 會載入原生 GPU driver，並且獨佔那張 GPU。 典型例子是 QEMU/KVM VFIO GPU passthrough

第四種是 mediated pass-through。 這是最理想的方法，一張實體 GPU 可以切給多個 guest 使用，並得到接近 native 的效能。 但實作比較困難，且需要硬體、firmware、driver 與平台一起支援，例子包括 NVIDIA vGPU 與 SR-IOV

英文譯文

Now let's first look at the main ways to provide a vGPU.

For this part, I use Rob Clark's talk as a reference and add some extra background. I will include the link later. This is not a strict classification, but it is useful enough as a mental model. To save time, I will summarize the four common directions with one table.

The first one is device emulation, where software fully emulates the behavior of a particular GPU. This is more common in old-hardware emulators.

The second one is API or protocol remoting. The guest does not directly control the physical GPU. Instead, it sends some graphics protocol to the host, and the host translates it into work that the host graphics stack can execute. virtio-gpu belongs to this category.

The third one is fixed pass-through, where an entire physical GPU is assigned to one emulator. The guest loads the native GPU driver and uses that GPU by itself. A typical example is QEMU/KVM VFIO GPU passthrough.

The fourth one is mediated pass-through. This is the ideal approach: one physical GPU can be split across multiple guests while still providing near-native performance. But it is difficult to implement, and it requires support from the hardware, firmware, driver, and platform. Examples include NVIDIA vGPU and SR-IOV.


### 06. History: Prior Attempts Before Virgil

Template: image

Visible:


Image:

`image/before-virgil-summary.png`

Notes:

中文原文

建立前面這個分類後，回頭看 Virgil 之前的嘗試會比較清楚。 這裡想解決的不是把整張 GPU 直通給 guest，也不是依賴硬體切分的 mediated pass-through。 目標是一個能放進 QEMU、能重用，並且可以先把 Linux guest stack 跑起來的 virtual GPU 設計

在 Virgil 之前，VMware、VirtualBox 與 vGallium 都已經證明 virtual GPU 有需求，也各自試過不同的介面邊界

VirtualBox 曾嘗試以 OpenGL 為邊界來實作，但這樣做的問題是 OpenGL 是一個很大的 state machine，有很多 compatibility rules、extensions 與 corner cases。 如果把它當成 guest 與 host 之間的 device API，維護和驗證成本會很高

vGallium 比較接近 Dave 的方向，因為 Gallium 夠低層，可以避開 OpenGL 上層那些複雜 state； 也夠高層，可以不要直接暴露底層硬體細節。 但它仍然需要 host driver expose 特殊 Gallium 介面，所以還不夠通用

所以缺的那塊拼圖，是一個可以保留 Gallium-like guest model，又不需要特殊 host driver API 的 reusable QEMU-friendly design。 Host 端只要能接到現有 OpenGL stack，Linux guest stack 就可以先跑起來

英文譯文

With those categories in mind, the attempts before Virgil become easier to read. The goal here was not to pass an entire GPU through to the guest. The goal was a reusable virtual GPU design that could fit into QEMU and bring up the Linux guest stack first.

Before Virgil, VMware, VirtualBox, and vGallium had already shown that virtual GPUs were useful, and each of them tried a different interface boundary.

VirtualBox tried to use OpenGL as the boundary, but the problem is that OpenGL is a large state machine with compatibility rules, extensions, and corner cases. If it becomes the device API between the guest and the host, the cost becomes very high.

vGallium was closer to Dave's direction, because Gallium was low enough to avoid the complex upper-level OpenGL state, but high enough to avoid exposing the underlying hardware details directly. But it still required the host driver to expose a special Gallium interface, so it was not general enough.

So the missing piece was a reusable QEMU-friendly design that could keep a Gallium-like guest model without requiring a special host driver API. As long as the host side could connect to the existing OpenGL stack, the Linux guest stack could be brought up first.


## 07. Introduction to virtio-gpu 2D

Template: title

Visible:

- Introduction to virtio-gpu 2D
- (Resource, Backing, Scanout, Transfer, and Flush)

Notes:

中文原文

virtio-gpu 可以放在 API / protocol remoting 這一類，但要講得更精準一點，它比較像一個 virtual GPU transport

英文譯文

Next, we move into virtio-gpu itself. virtio-gpu can be placed in the API or protocol remoting category, but more precisely, it's more like a virtual GPU transport.


### 08. Benefits of starting with virtio-gpu 2D

Template: bullets

Visible:

- The 2D path avoids the complexity of 3D acceleration.
- This lets us focus on the display infrastructure.
- We use X11 / Xorg modesetting as the example path.

Notes:

中文原文

由於 virtio-gpu 2D 沒有做加速，使用的是軟體算繪，所以架構相對單純。 因此接下來我們會先從 2D 開始，談一下 virtio-gpu 的架構與命令。 最後我會用一個例子帶大家看過開啟一個 GLX application 會有哪些操作。 之後的例子會以 Xorg modesetting 搭配 Mesa swrast / drisw 的配置為主，這基本上是 2D 的預設組態。 如果你改了組態，那你觀察到的行為可能會和後續的例子不一樣

英文譯文

Because virtio-gpu 2D does not provide acceleration and uses software rendering, its architecture is relatively simple. So next, we will start from 2D and talk about the virtio-gpu architecture and commands. 

At the end, I will use one example to walk through what happens when a GLX application starts. The examples later use Xorg modesetting with Mesa swrast and drisw as the reference configuration. This is basically the default 2D setup. If you change the configuration, the behavior you observe may differ from the examples that follow.


### 09. Requirement for a Minimal 2D Device

Template: bullets

Visible:

- Virtqueue handling
  - controlq
  - cursorq
- virtio-input
- GET_DISPLAY_INFO (first command invoked by virtio-gpu)
  - display outputs
  - scanout / resolution
- KMS modesetting state (basic validation)

Notes:

中文原文

Virtio 裝置會透過 virtqueue 讓 host 和 guest 溝通。 最小的 virtio-gpu 2D 裝置可以先想成一個單純的 display device。 它提供兩個 virtqueue，也就是 controlq 和 cursorq。 Controlq 承載主要的 2D command，cursorq 則處理高頻的游標更新

第一個 command 是 `GET_DISPLAY_INFO`。 Guest 一開始需要知道 host 目前提供哪些 display output。 對單一螢幕來說，這通常就是一個 scanout 和一組解析度。 Guest kernel driver 拿到這些資訊後，才能建立正常的 KMS modesetting 狀態

英文譯文

Virtio devices use virtqueues for communication between the host and the guest. A minimal virtio-gpu 2D device can be treated as a simple display device. It provides two virtqueues: controlq and cursorq. The controlq carries the main 2D commands, while the cursorq handles high-frequency cursor updates.

The first command is `GET_DISPLAY_INFO`. At startup, the guest needs to know which display outputs the host currently provides. For a single monitor, this is usually one scanout and one resolution. After the guest kernel driver receives this information, it can build a normal KMS modesetting state.


### 10. Resource and Scanout

Template: image

Visible:


Image:

`image/2D-scanout.png`

Notes:

中文原文

接著要有一個能被 device 顯示的物件，這就是 resource。 Guest 會配置一個 resource id，然後要求 host device 建立對應的 resource object。 在 2D software path 裡，這個 resource 可以想成一張 image。 在 Xorg modesetting 的 2D scanout path 裡，它基本上就是整個桌面最後要送到螢幕的 pixel data

`RESOURCE_CREATE_2D` 負責建立這個 resource。 它會帶 resource id、format、width 與 height。 這一步讓 device 端有一個可以用 resource id 找回來的 image object，後面的 transfer、scanout、flush 與 cursor path 都會引用同一個 resource

Resource 存在之後，guest 就能設定 scanout。 `SET_SCANOUT` 的語意是：某個 output 會顯示某個 resource 的某個 rectangle。 這個 rectangle 有 resource 內的 x/y offset、width 與 height。 在最常見的單螢幕情況下，這個 rectangle 就是整個 resource。 在 multi-head layout 裡，也可以讓不同 scanout 顯示同一個大 resource 的不同區域

英文譯文

Next, the device needs an object that it can display. This is the resource. The guest allocates a resource id and asks the host device to create the corresponding resource object. In the 2D software path, you can think of this resource as an image. In the Xorg modesetting 2D scanout path, it is essentially the final pixel data for the whole desktop.

`RESOURCE_CREATE_2D` creates this resource. It carries the resource id, format, width, and height. After this step, the device side has an image object that can be found by resource id. Later, transfer, scanout, flush, and cursor paths can all refer to the same resource.

Once the resource exists, the guest can configure scanout. With `SET_SCANOUT`, the guest tells a display output which rectangle of which resource to show.


### 11. Resource Backing

Template: image

Visible:


Image:

`image/2D-resource-backing.png`

Notes:

中文原文

到這裡，我們有了 host device 端的 resource，也知道哪個 scanout 要看哪個 resource。 下一個問題是 pixel data 在哪裡。 由於 Guest 裡的 framebuffer memory 很大，而且在實體記憶體上通常不是一整段連續區域。 如果每次更新畫面都把整張 framebuffer 塞進 virtqueue descriptor chain，descriptor 數量很快就會變成問題。 Virtio-gpu 因此把「resource」和「guest pages」的關係獨立成了 attach-backing API

`RESOURCE_ATTACH_BACKING` 會替 resource 掛上一組 guest physical address / length entries。 這些 entries 描述的是 guest pages。 Device 會記住這個 resource 對應到哪一串 guest-side backing byte stream，之後 transfer 才知道要從哪裡讀 pixels

英文譯文

At this point, we have a resource on the host device side, and we know which scanout should look at which resource. The next question is where the pixel data lives. Framebuffer memory in the guest is large, and it is usually split across many guest pages. We do not want every display update to describe the whole framebuffer memory again. For that reason, virtio-gpu separates the relationship between a resource and guest pages into the attach-backing API.

`RESOURCE_ATTACH_BACKING` attaches a list of guest physical address and length entries to a resource. These entries describe where the resource's guest memory lives. The device remembers this backing, so later transfer commands can simply refer to the resource and the region to copy.


### 12. Transfer and Flush

Template: image

Visible:


Image:

`image/2D-transfer-flush.png`

Notes:

中文原文

對 2D device 來說，真正搬 pixels 的 command 是 `TRANSFER_TO_HOST_2D`。 Guest 在自己的 memory 裡產生 pixels，然後用 transfer 告訴 host：這個 backing offset 開始、這個 rectangle 對應的內容要同步到 host resource。 Host device 收到後，會把指定區域從 guest backing 複製到 host-side resource storage

Transfer 之後，guest 會用 `RESOURCE_FLUSH` 發布更新。 Flush 只對要被顯示的 resource 有意義。 Guest 可以先把資料同步到 host resource，最後再用 flush 告訴 display backend 哪個區域要變成可見畫面

讓我們簡單做個總結：`GET_DISPLAY_INFO` 讓 guest 認識輸出，`RESOURCE_CREATE_2D` 建立 host device 端的 image object，`RESOURCE_ATTACH_BACKING` 把 guest memory 接到 resource，`TRANSFER_TO_HOST_2D` 同步 pixels，`SET_SCANOUT` 決定哪個輸出看哪個 resource，`RESOURCE_FLUSH` 則把更新發布給 display backend

英文譯文

For a 2D device, the command that actually moves pixels is `TRANSFER_TO_HOST_2D`. The guest produces pixels in its own memory, then uses a transfer command to tell the host that the contents starting at this backing offset and covering this rectangle should be synchronized into the host resource. After receiving the command, the host device copies the specified region from guest backing into host-side resource storage.

After the transfer, the guest uses `RESOURCE_FLUSH` to publish the update. Flush is meaningful for resources that are going to be displayed. The guest can first synchronize data into the host resource, and then use flush to tell the display backend which region should become visible.

To summarize the basic command flow: `GET_DISPLAY_INFO` lets the guest discover outputs. `RESOURCE_CREATE_2D` creates an image object on the host device side. `RESOURCE_ATTACH_BACKING` connects guest memory to the resource. `TRANSFER_TO_HOST_2D` synchronizes pixels. `SET_SCANOUT` chooses which output displays which resource. `RESOURCE_FLUSH` publishes the update to the display backend.


## 13. Role of the Graphics Stack

Template: title

Visible:

- Role of the Graphics Stack
- (Xorg, Mesa swrast / dri-sw, and Front Buffer Updates)

Notes:

中文原文

接下來把 2D display infrastructure 放回 Xorg 與 Mesa 的路徑裡，看看 virtio-gpu 如何和 graphics stack 一起完成 GLX application rendering 到畫面更新

英文譯文

Next, we put the 2D display infrastructure back into the Xorg and Mesa path, and look at how virtio-gpu cooperates with the graphics stack when a GLX application renders and updates the screen.


### 14. Buffers Setup: Screen Pixmap & Front BO

Template: image

Visible:


Image:

`image/virtio-gpu-2d-rendering-objects-1.png`

Notes:

中文原文

在進入 application 的例子前，先看這條 2D software rendering path 在 rendering 前會準備哪些 object，這能幫助我們定位 virtio-gpu 在 graphics stack 裡的位置。 底下例子的環境是 Xorg modesetting 搭配 Mesa swrast / drisw。 這基本上是 2D 的預設組態，如果你用了其他組態，那其行為可能會與等等的例子不一樣

另外，對於 Wayland，其上層的 protocol 和 object 與 X window 不太一樣，但底下 rendering pipeline 和 display pipeline 的主線仍然類似

我們的路徑裡主要有三種 object：Xorg 的 front BO、window system 的 Window / Drawable / Pixmap，以及 Mesa 端的 client-side color buffer

第一個是 screen pixmap，也就是 Xorg 用來代表整個 screen 內容的 storage。 在 virtio-gpu 2D dumb buffer path 裡，這個 screen pixmap 底下會接到 Xorg modesetting 建立的 front BO。 kernel 端會得到對應的 GEM / GBM buffer object，virtio-gpu driver 則為它建立 host device 端的 2D resource，並把 guest backing 掛到這個 resource 上

接著 Xorg 會把這個 BO 註冊成 KMS 可以使用的 DRM framebuffer，KMS plane / CRTC 透過 fb_id 選到它。 到了 virtio-gpu driver 裡，這個 scanout 設定再被翻成 `SET_SCANOUT(resource_id)`

英文譯文

Before going into the application example, let's first look at which objects are prepared before rendering starts in this 2D software rendering path. This helps us locate virtio-gpu inside the graphics stack.

In this path, there are three main kinds of objects: The Xorg front BO. The window-system objects, such as Window, Drawable, and Pixmap. And the client-side color buffer managed by Mesa.

The first one is the screen pixmap, which is the storage Xorg uses to represent the contents of the whole screen. In the virtio-gpu 2D dumb buffer path, this screen pixmap is backed by the front BO created by Xorg modesetting. On the kernel side, there is a corresponding GEM or GBM buffer object. The virtio-gpu driver creates a 2D resource for it on the host device side, and attaches guest backing to that resource.

Then Xorg registers this BO as a DRM framebuffer that KMS can use. The KMS plane and CRTC select it through an framebuffer id. Inside the virtio-gpu driver, this scanout configuration is translated into `SET_SCANOUT(resource_id)`.


### 15. Buffers Setup: X11 Objects

Template: image

Visible:


Image:

`image/virtio-gpu-2d-rendering-objects-2.png`

Notes:

中文原文

第二個是 X11 的 Window、Drawable 和 Pixmap。 Window 是 application 在 X server 裡建立的視窗，Drawable 是 client 在 X11 API 裡用來指定目標的抽象，Pixmap 則是 X server 端可以拿來承接 pixels 的 image object。 在這條路徑裡，它的 backing 會是 X server calloc 出來的 software memory。 這些 object 用來描述 pixels 要 present 到哪個 X11 目標、畫面如何被裁切，以及最後要更新到哪一塊 screen storage

英文譯文

The second kind of object is the X11 Window, Drawable, and Pixmap. A Window is the window that the application creates inside the X server. A Drawable is the X11 API abstraction that a client uses to specify a drawing target. A Pixmap is an image object on the X server side that can receive pixels. In this path, its backing is software memory allocated by the X server with calloc. These objects describe which X11 target the pixels should be presented to, how the image should be clipped, and which part of the screen storage should finally be updated.


### 16. Buffers Setup: Mesa Client Buffer

Template: image

Visible:


Image:

`image/virtio-gpu-2d-rendering-objects-3.png`

Notes:

中文原文

第三個是 application / Mesa 端的 client-side color buffer，用來存放 application 做完算繪的結果。 Mesa swrast / drisw 會配置 software display target，其 backing 由 DRI sw winsys 建立，也是一塊位於 user-space 的 memory

因此在 2D 的過程中，就這三類 rendering 前會碰到的 object 來說，僅在建立 front buffer 時才會涉及 virtio-gpu DRM driver，這主要是因為它底下是 GEM BO，另外兩個則都不會碰到 virtio-gpu DRM driver

英文譯文

The third object is the client-side color buffer on the application and Mesa side. It stores the rendered result produced by the application. Mesa swrast and drisw allocate a software display target. Its backing is created by the DRI software winsys, and it is also memory in user space.

So among these three kinds of objects prepared before rendering, only the front buffer setup involves the virtio-gpu DRM driver in this 2D path. That is mainly because the front buffer is backed by a GEM BO. The other two do not go through the virtio-gpu DRM driver.


### 17. Step 1: Rendering

Template: image

Visible:


Image:

`image/virtio-gpu-2d-application-rendering-1.png`

Notes:

中文原文

這些 object 準備好之後，application 才會開始畫一個 frame。 我們可以把 rendering 的整個流程簡化為四個動作：

第一個動作是 rendering。 Application 透過 Mesa 把畫面算到自己的 client-side color buffer。 在這條路徑裡，OpenGL draw call 會由 guest CPU 算出 pixels，先停在 application / Mesa 端的 software buffer

英文譯文

After these objects are prepared, the application starts drawing a frame. We can simplify the whole rendering flow into four actions.

The first action is rendering. The application uses Mesa to render into its own client-side color buffer. In this path, OpenGL draw calls are rasterized by the guest CPU, and the pixels first land in a software buffer on the application and Mesa side.


### 18. Step 2: Present

Template: image

Visible:


Image:

`image/virtio-gpu-2d-application-rendering-2.png`

Notes:

中文原文

第二個動作是 present。 Application 要把 render result 交給 window system。 Mesa drisw 在 swap 時透過 `XPutImage` 或 `XShmPutImage` 等 request 把 pixels 送回 X server

英文譯文

The second action is present. The application needs to hand the render result to the window system. When the application swaps, Mesa drisw sends the pixels back to the X server through put-image style requests.


### 19. Step 3: Composition

Template: image

Visible:


Image:

`image/virtio-gpu-2d-application-rendering-3.png`

Notes:

中文原文

第三個動作是 composition。 X server 收到 pixels 後，會根據 window position 和 clip region，把有效內容更新到 screen pixmap / front BO。 這一步的核心是決定畫面中哪些區域變成 visible result

英文譯文

The third action is composition. After the X server receives the pixels, it uses the window position and clip region to update the valid content into the screen pixmap and front BO. The core of this step is deciding which parts of the result are actually visible on the screen.


### 20. Step 4: Scanout Update

Template: image

Visible:


Image:

`image/virtio-gpu-2d-application-rendering-4.png`

Notes:

中文原文

第四個動作是 scanout update。 Front BO 已經被包成 DRM framebuffer，KMS plane / CRTC 會用 fb_id 指定 scanout source。 Xorg 把更新區域交給 DRM/KMS 後，virtio-gpu driver 會針對 front BO 對應的 resource 送出 `TRANSFER_TO_HOST_2D` / `RESOURCE_FLUSH`

英文譯文

The fourth action is scanout update. The front BO has already been wrapped as a DRM framebuffer, and the KMS plane and CRTC use fb_id to select it as the scanout source. After Xorg hands the updated region to DRM/KMS, the virtio-gpu driver sends `TRANSFER_TO_HOST_2D` and `RESOURCE_FLUSH` for the resource corresponding to the front BO.


### 21. Example: GLX Application Flow (Device Probe)

Template: image

Visible:


Image:

`image/virtio-gpu-2d-application-flow-part1-probe.png`

Notes:

中文原文

現在讓我們以一個 GLX application 來當例子，把剛才的命令放回 Linux graphics stack 裡看。 以作為一個例子加深我們的理解

第一步是 VM boot 後的 device probe。 Linux virtio-gpu driver 會建立 DRM device、KMS object、controlq 與 cursorq，然後送出 `GET_DISPLAY_INFO`，取得 host 目前提供的 scanout 資訊。 Host emulator 此時已經有 SDL 視窗和 display mode 資訊，畫面則在等待 guest 提供 scanout resource

英文譯文

Now let's use a GLX application as an example and put the commands back into the Linux graphics stack. This should make the path easier to understand.

The first step is device probe after the VM boots. The Linux virtio-gpu driver creates the DRM device, KMS objects, controlq, and cursorq. It then sends `GET_DISPLAY_INFO` to obtain the scanout information currently provided by the host. At this point, the host emulator already has the SDL window and display mode information, and it is waiting for the guest to provide a scanout resource.


### 22. Example: GLX Application Flow (Display Setup)

Template: image

Visible:


Image:

`image/virtio-gpu-2d-application-flow-part2-display-setup.png`

Notes:

中文原文

第二步是 `startx` 的 display setup。 Xorg 載入 modesetting driver，建立整個 X screen 會用到的 front BO 和 cursor BO。 在 virtio-gpu 2D dumb buffer path 裡，kernel 會替 front BO 建立 guest 端的 GEM object，並在 device 端建立對應的 2D resource，再用 `RESOURCE_ATTACH_BACKING` 把 guest pages 掛到這個 resource 上

接著 Xorg 會把 front BO 包成 DRM framebuffer，KMS primary plane / CRTC 透過 fb_id 選到它。 到 virtio-gpu driver 裡，這個 KMS scanout 設定會被翻成 `SET_SCANOUT(resource_id)`。 這一步之後，host SDL 視窗就知道要看哪個 resource。 後續每一幀通常會更新這個 resource 的內容，scanout 設定則維持不變

英文譯文

The second step is display setup during `startx`. Xorg loads the modesetting driver and creates the front BO and cursor BO used by the X screen. In the virtio-gpu 2D dumb buffer path, the kernel creates a GEM object for the front BO on the guest side, creates the corresponding 2D resource on the device side, and then uses `RESOURCE_ATTACH_BACKING` to attach guest pages to that resource.

Then Xorg wraps the front BO as a DRM framebuffer. The KMS primary plane and CRTC select it through fb_id. Inside the virtio-gpu driver, this KMS scanout configuration is translated into `SET_SCANOUT(resource_id)`. After this step, the host SDL window knows which resource to look at. Later frames usually update the contents of this resource, while the scanout configuration stays the same.


### 23. Example: GLX Application Flow (Rendering)

Template: image

Visible:


Image:

`image/virtio-gpu-2d-application-flow-part3-rendering.png`

Notes:

中文原文

第三步是 application rendering。 App 會建立 X Window、GLX drawable 和 GL context。 Mesa GLX 會走 drisw，driver 端使用 swrast，實際 rasterizer 由 guest CPU 執行。 OpenGL draw call 會被算成 pixels，先寫進 Mesa 管理的 client-side color buffer

英文譯文

The third step is application rendering. The application creates an X Window, a GLX drawable, and a GL context. Mesa GLX uses drisw, and the driver side uses swrast. The actual rasterizer runs on the guest CPU. OpenGL draw calls are converted into pixels and first written into the client-side color buffer managed by Mesa.


### 24. Example: GLX Application Flow (Display Update)

Template: image

Visible:


Image:

`image/virtio-gpu-2d-application-flow-part4-present-update.png`

Notes:

中文原文

第四步是 client present & display update。 App 呼叫 swap 時，Mesa drisw 會把 client-side buffer 的 pixels 交回 X server。 這一步會變成 `XPutImage` 或 `XShmPutImage` 這類 pixel upload。 X server 收到後，會根據 window position 和 clip region，把 visible region 更新到 screen pixmap / front BO

最後 Xorg modesetting 會把 dirty region 交給 DRM/KMS。 Front BO 對應到 KMS framebuffer / fb_id，並且是 primary plane 的 scanout source。 virtio-gpu driver 收到 dirty update 後，會送出 `TRANSFER_TO_HOST_2D` 把 dirty pixels 從 guest backing 同步到 host resource，再送 `RESOURCE_FLUSH` 通知 display backend 發布更新

Host emulator 收到後更新 host-side image storage，SDL 視窗就會看到 application 的下一幀

英文譯文

The fourth step is client present and display update. When the application calls swap, Mesa drisw sends the pixels from the client-side buffer back to the X server. This becomes a pixel upload such as `XPutImage` or `XShmPutImage`. After the X server receives the pixels, it uses the window position and clip region to update the visible region into the screen pixmap and front BO.

Finally, Xorg modesetting hands the dirty region to DRM/KMS. The front BO corresponds to a KMS framebuffer and fb_id, and it is the scanout source of the primary plane. After the virtio-gpu driver receives the dirty update, it sends `TRANSFER_TO_HOST_2D` to synchronize dirty pixels from guest backing to the host resource, then sends `RESOURCE_FLUSH` to notify the display backend to publish the update.

After the host emulator receives those commands, it updates the host-side image storage, and the SDL window shows the next frame from the application.


### 25. Example: GLX Application Flow (Summary)

Template: image

Visible:


Image:

`image/virtio-gpu-2d-application-flow.png`

Notes:

中文原文

這是把所有操作都擺在一起的圖，你可以看到，在 2D 的情況下，application 的 rendering 操作完全不會用到 virtio-gpu，全部由 software rendering 處理掉了。 此時會用到 virtio-gpu 的部份集中在 display pipeline 上

英文譯文

This summary puts all the operations together. In the 2D case, the application's rendering operation does not use virtio-gpu at all. It is handled entirely by software rendering. The parts that use virtio-gpu are concentrated in the display pipeline.


## 26. Pitfalls Found During Implementation

Template: title

Visible:

- Pitfalls Found During Implementation
- (Protocol Alone Is Not Enough)

Notes:

中文原文

接下來我用幾個實作時遇到的問題來當作例子。 它們的問題不在 virtio-gpu command 本身很複雜，而是在 command 與 Linux DRM/KMS、QEMU display backend 的狀態沒有完全一一對應

英文譯文

Next, I will use a few issues we ran into during implementation as examples. The problem is not that the virtio-gpu commands themselves are complicated. The problem is that the commands do not fully mirror the state in Linux DRM/KMS and the QEMU display backend.


### 27. Issue 1: Cursor RGB format Handling

Template: image

Visible:


Image:

`image/cursor-problem.png`

Notes:

中文原文

第一個問題與 cursor alpha 有關

這個問題能幫助我們簡單看出 Linux DRM 的 object 與 host 2d resource 的關係。 圖中左邊的是 host 2D resource，右邊的則是 guest 的 DRM framebuffer 與 virtio-gpu 物件

這邊的問題在於在設定 2d resource 的時候，DRM framebuffer 還沒建立，因此會固定將其格式設為 XRGB。 之後就算上層的 DRM framebuffer 正確的將 cursor 對應的格式設為了 ARGB，host 這邊儲存的也仍為 XRGB。 這會導致 host 以 XRGB format 解讀 cursor pixel，進而忽略了 alpha 值，表現出來的行為會是 cursor 的後面會跟著一個黑色正方形

英文譯文

The first issue is related to cursor alpha.

This issue gives us a simple way to see the relationship between Linux DRM objects and the host 2D resource. In the diagram, the left side is the host 2D resource, while the right side shows the guest DRM framebuffer and virtio-gpu objects.

The problem is that when the 2D resource is created, the DRM framebuffer has not been created yet. So the resource format is fixed to XRGB. Later, even if the upper DRM framebuffer correctly describes the cursor as ARGB, the format stored on the host side is still XRGB. As a result, the host interprets the cursor pixels using an XRGB format and ignores the alpha value. What you see is a black square behind the cursor.


### 28. QEMU's solution to Cursor RGB format Handling issue

Template: code

Visible:

Left: `QEMUCursor`

```c
/* cursor data format is 32bit RGBA */
typedef struct QEMUCursor {
    uint16_t width, height;
    int hot_x, hot_y;
    int refcount;
    uint32_t data[];
} QEMUCursor;
```

Right: SDL2 backend

```c
guest_sprite_surface =
    SDL_CreateRGBSurfaceFrom(c->data, c->width, c->height, 32,
                             c->width * 4,
                             0xff0000, 0x00ff00, 0xff,
                             0xff000000);
```

Notes:

中文原文

QEMU 對這個問題的處理方式很直接，結構體 `QEMUCursor` 內根本沒有 format 欄位

接著在 SDL2 後端的函式內，cursor 的格式會直接寫死為 ARGB 的 channel masks，而不是去使用 host 送來的 XRGB 格式

英文譯文

QEMU handles this issue in a very direct way. The `QEMUCursor` structure does not have a format field at all.

Then, in the SDL2 backend, the cursor format is hard-coded through ARGB channel masks, instead of using the XRGB format carried by the host resource.


### 29. Issue 2: 2D Commands Do Not Carry Layout

Template: image

Visible:


Image:

`image/image_layout.png`

Notes:

中文原文

而第二個問題與 stride 有關，也是類似的原因

圖像的 stride 被存在了 DRM framebuffer 裡與 host 2d resource 裡，問題是 2D 的 cammand 中沒有 stride 的參數，這導致 host 在實作時需要自行去確認 linux kernel 內部的實作，以確認 stride 的值為何。 對於我們的例子來說，這會是在建立 dumb buffer 所計算的 width * 4。 因此 host 在建立 2D resource 時，儘管沒有收到這個資訊，但默認也會使用 width * 4 這個值

從這兩個例子我們其實可以看到一件事：由於 virtio-gpu 2D command 是很小的 transport protocol，它不會完整重現 Linux DRM/KMS 裡的每個狀態。 所以在實作時，你往往不能只看 command 的結構與定義，還需要進去看 Mesa、window system 與 Linux DRM/KMS 裡面的實作

英文譯文

The second issue is related to stride, for a similar reason.

The image stride is stored in the DRM framebuffer and in the host 2D resource. The problem is that the 2D commands do not carry a stride parameter. This means that when implementing the host side, we need to check the Linux kernel implementation to know what stride value the guest is using. In our example, that value is `width * 4`, calculated when the dumb buffer is created. So when the host creates the 2D resource, even though it does not receive this value from the command, it implicitly uses `width * 4` as well.

These two examples show the same point: virtio-gpu 2D commands are a small transport protocol. They do not fully reproduce every state carried by Linux DRM/KMS. So when implementing it, you often cannot rely only on the command structures and definitions. You also need to look into the implementation details in Mesa, the window system, and Linux DRM/KMS.


### 30. From KMS Plane to virtio-gpu 2D Resource

Template: image

Visible:


Image:

`image/resource-kms-relation.png`

Notes:

中文原文

這邊是 virtio-gpu 2D resource 與 KMS 相關的關係圖，這邊我只打算做個展示，不會展開這部分

英文譯文

This is a relationship diagram between the virtio-gpu 2D resource and KMS-related objects. I only want to show it briefly here, and I will not expand this part.


## 31. Supplementary Topics and Demo

Template: title

Visible:

- Supplementary Topics and Demo
- (virtio-gpu 3D Acceleration)

Notes:

中文原文

最後回到 3D 和 demo。 前面我們用 2D 把 virtio-gpu 的 display infrastructure 串起來，接下來只用一張圖抓 2D 和 3D 的核心差別。 重點是 2D 送到 host 的是已經算好的 pixels，而 3D 送到 host 的是 renderer work

英文譯文

Finally, we return to 3D and the demo. We used 2D to connect the virtio-gpu display infrastructure. Now we will use one diagram to capture the key difference between 2D and 3D. The main point is that 2D sends completed pixels to the host, while 3D sends renderer work to the host.


### 32. virtio-gpu 2D / 3D Comparison

Template: image

Visible:


Image:

`image/virtio-gpu-2d-3d-comparison.png`

Notes:

中文原文

這張圖用來總結 2D 與 3D 的差別。 2D path 的 host 收到的是 guest 已經算好的 pixels。 Guest 在自己的 memory 裡完成 rendering，virtio-gpu 只負責把這些 pixels 透過 resource、backing、transfer 與 flush 送到 host display backend

3D path 的重點則是 host 收到的不再只是 pixels，而是 renderer work。 Guest Mesa VirGL driver 會把 draw、clear 和 state change 這類工作編成 command stream，再透過 virtio-gpu 送到 host。 Host 端的 renderer backend，例如 virglrenderer，會把這些 work 轉成 host graphics stack 能執行的工作，最後由 host 產生畫面

英文譯文

This diagram summarizes the difference between 2D and 3D. In the 2D path, the host receives pixels that the guest has already computed. The guest finishes rendering in its own memory, and virtio-gpu mainly transports those pixels to the host display backend through resource, backing, transfer, and flush.

In the 3D path, the host no longer receives only pixels. It receives renderer work. The guest Mesa VirGL driver packages work such as draw, clear, and state changes into a command stream, then sends it to the host through virtio-gpu. The host renderer backend, such as virglrenderer, turns that work into something the host graphics stack can execute, and the host produces the final image.


### 33. Beyond VirGL

Template: bullets

Visible:

- VirGL proved the model: OpenGL over virtio can work.
- Venus: Vulkan over virtio
- vDRM: native driver protocol over virtio (Rob Clark's talk)
- Recent Mesa VirGL deprecation and unmaintained announcement
- https://lists.freedesktop.org/archives/mesa-announce/2026-May/000849.html

Notes:

中文原文

這裡再把前面先跳過的幾個名詞收回來。 後來我們通常會將 Virgil 這個名字用來指 virtual 3D GPU 這個想法，而 VirGL 和 Venus 則用來指圍繞這個想法建立的 Mesa / renderer stack。 VirGL 的目標是 OpenGL，Venus 的目標是 Vulkan

今天我用 VirGL 當主要例子，是因為它仍然是一個很好理解的歷史和入門例子。 不過 Mesa 26.1.0 已經宣布不再將 VirGL 視為 maintained。 如果之後沒有新的 maintainer 長期接手，相關 code 可能會逐漸被遺棄

同一個 transport 思路後來也往其他方向發展。 Venus 讓 guest Venus driver 把 Vulkan work 序列化，再交給 virglrenderer 的 Venus backend 處理。 DRM native context，也就是 vDRM，則把邊界再往 native driver protocol 下移，用 device-specific protocol 換來更薄的 host component，以及更少高頻 guest-host round trip。 這部分 Rob Clark 有一場很好的 talk

virtio-gpu 傳統上主要討論 graphics，但也有人嘗試把同一套 transport / native-context 思路延伸到 compute，例如 Ray Huang 的 GPU compute virtualization with VirtIO

英文譯文

Here I want to bring back the terms that we skipped earlier. Today, we usually use the name Virgil to refer to the general idea of a virtual 3D GPU. VirGL and Venus refer to the Mesa and renderer stacks built around that idea. VirGL targets OpenGL, while Venus targets Vulkan.

I use VirGL as the main example today because it is still a very good historical and entry example. However, Mesa 26.1.0 announced that VirGL is no longer considered maintained. If no new maintainer takes it over long term, the related code may gradually become abandoned.

The same transport idea also developed in other directions. With Venus, the guest Venus driver serializes Vulkan work and the Venus backend in virglrenderer handles it. DRM native context, or vDRM, moves the boundary further down toward the native driver protocol. By using a device-specific protocol, it can have a thinner host component and fewer high-frequency guest-host round trips. Rob Clark has a very good talk about this.

virtio-gpu is traditionally discussed in the context of graphics, but there have also been attempts to extend the same transport and native-context ideas to compute. One example is Ray Huang's talk on GPU compute virtualization with VirtIO.


### 34. Recommended Implementation Order

Template: bullets

Visible:

- Ensure virtio correctness
- Implement minimal 2D display support
- Add virtio-input for mouse and keyboard
- Integrate VirGL / 3D acceleration path
- Verify the actual rendering backend

Notes:

中文原文

前面把 2D path 和 3D 差異串起來後，實作順序就很清楚了。 如果今天是從零開始寫一個模擬器，我會建議先不要一開始就碰 VirGL，而是先把 virtio 裝置本身和 2D 顯示路徑穩定下來

第一步是先確認 virtio 裝置本身正確：feature negotiation、MMIO register、queue setup、descriptor chain parser、used ring、interrupt 與 reset path。 這些東西在 2D、3D 與其他 virtio device 都會用到，如果這層不穩，後面看到的錯誤會很難 debug

第二步是做最小的 2D 顯示。 先支援基本的 2D command。 這時候只要 guest 能開 KMS 和 Xorg，並且畫面能正常更新，就代表你的 virtqueue、resource 與 display backend 大致通了

第三步可以補 virtio-input，讓 mouse 和 keyboard 能進到 guest。 這對 demo 和實際桌面環境很重要，因為只有畫面還不夠，你還需要能操作 guest 裡面的視窗和應用程式

最後才進到 VirGL / 3D acceleration path。 這時候要補的是 3D command、capset、context、fence 與 virglrenderer integration

測試時也不要只看有沒有畫面，因為 guest fallback 到 software rendering 時一樣可能有畫面。 至少要看 `glxinfo -B` 的 renderer string、render node 是否出現，以及一個實際的 GL workload 能不能跑，確認真正使用到的是你預期的 rendering backend

英文譯文

After connecting the 2D path and the 3D difference, the implementation order becomes clear. If I were writing an emulator from scratch, I would not start with VirGL. I would first make the virtio device itself and the 2D display path stable.

The first step is to make sure the virtio device itself is correct: feature negotiation, MMIO registers, queue setup, descriptor chain parsing, used ring handling, interrupts, and reset. These pieces are used by 2D, 3D, and other virtio devices. If this layer is unstable, later failures become very hard to debug.

The second step is to implement minimal 2D display. Start with the basic 2D commands. At this point, if the guest can bring up KMS and Xorg, and the screen updates correctly, your virtqueue handling, resource model, and display backend are mostly connected.

The third step is to add virtio-input for mouse and keyboard. This matters for demos and real desktop use, because showing pixels is not enough. You also need to interact with windows and applications inside the guest.

Only after that would I move into the VirGL or 3D acceleration path. At that point, you need the 3D commands, capsets, contexts, fences, and virglrenderer integration. When testing, do not only check whether something appears on screen, because the guest may fall back to software rendering and still show an image. At minimum, check the renderer string from `glxinfo -B`, whether a render node appears, and whether a real GL workload can run, so you can confirm that the expected rendering backend is actually being used.


### 35. Demo: DirectFB2

Template: bullets

Visible:

- https://www.youtube.com/watch?v=HXCayIWxO0M

Notes:

中文原文

第一個 demo 是 DirectFB2。 這裡主要確認的是最小 2D display path：guest 產生的 pixels 可以透過 virtio-gpu resource、backing、transfer、scanout 與 flush 顯示到 host 視窗

英文譯文

The first demo is DirectFB2. The main point here is to validate the minimal 2D display path: pixels produced by the guest can go through virtio-gpu resource, backing, transfer, scanout, and flush, and finally appear in the host window.


### 36. Demo: kmscube

Template: bullets

Visible:

- https://www.youtube.com/watch?v=E_do6xjRoz4

Notes:

中文原文

第二個 demo 是 kmscube。 這裡用來確認 3D acceleration path 是否真的接到預期的 rendering backend，而不是只看到 guest fallback 之後仍然有畫面

英文譯文

The second demo is kmscube. This is used to confirm that the 3D acceleration path is actually connected to the expected rendering backend, instead of only seeing an image because the guest has fallen back to software rendering.


### 37. Demo: X11

Template: bullets

Visible:

- https://www.youtube.com/watch?v=SseiS5zDdxM

Notes:

中文原文

第三個 demo 是 X11。 這裡把前面講的 Xorg modesetting、Mesa swrast / drisw、front buffer update 與 virtio-gpu display pipeline 串在一起看

英文譯文

The third demo is X11. This connects the Xorg modesetting path, Mesa swrast and drisw, front buffer updates, and the virtio-gpu display pipeline we discussed earlier.


## 38. Questions?

Template: title

Visible:

- Questions?

Notes:

中文原文

以上就是今天的分享，謝謝大家

英文譯文

That's all for today's talk. Thank you, and I'm happy to take questions.
