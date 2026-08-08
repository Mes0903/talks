# COSCUP 2026 Mesa 與 vGPU 3D 投影片計畫

## 01. 從 `glxgears` 看 Mesa 與 vGPU 3D

Role: cover

Template: cover

Timing: 0:20

Visible:

- 從 `glxgears` 看 Mesa 與 vGPU 3D
- Mes／COSCUP 2026
- 虛擬機內的一幀如何抵達實體 GPU

Image:

- 無

Notes:

中文原文

各位好，今天我想來與各位分享一下 virtio-gpu 與 Mesa。 我們前陣子為 semu 這個精簡的 RISC-V 虛擬機器實作了 virtio-gpu 的功能，今天我會用 semu 執行 glxgears 的程式為例，來帶大家理解虛擬機器要提供一個畫面時，背後需要做哪些操作

英文譯文

Hello everyone. Today I'd like to talk about virtio-gpu and Mesa. We recently implemented virtio-gpu support in semu, a compact RISC-V virtual machine. Using `glxgears` running inside semu as our example, we'll trace what has to happen behind the scenes before a virtual machine can produce an image.

## 02. VM 如何取得圖形能力？

Role: content

Template: image-fullscreen

Timing: 1:05

Visible:

- 無

Image:

![VM 取得圖形能力的幾種方式](./data/gpu-virtualization-paradigms.png)

Notes:

中文原文

在開始之前，我們可以先看一下要提供 vGPU，總共有哪些做法

這部分我參考了 Rob Clark 在 XDC 2022 的演講，並做了一些補充。 這個分類不是非常嚴謹的分類，但足夠拿來建立 mental model。 為了節省時間，我會用一張表格快速帶過四種常見方向

第一種是 `device emulation`，也就是用軟體完整模擬某顆 GPU 的行為。 這比較常出現在舊硬體的模擬器

第二種是 API / protocol remoting。 Guest 不直接控制實體 GPU，而是將某種 graphics protocol 送到 host，host 再把它轉成 host graphics stack 能執行的工作。 virtio-gpu 就屬於這一類

第三種是 fixed pass-through，也就是把整張實體 GPU 指派給某一台 VM。 Guest 會載入原生 GPU driver，並且獨佔那張 GPU。 典型例子是 QEMU/KVM VFIO GPU passthrough

第四種是 mediated pass-through。 這是最理想的方法，一張實體 GPU 可以切給多個 guest 使用，並得到接近 native 的效能。 但實作比較困難，且需要硬體、firmware、driver 與平台一起支援，例子包括 NVIDIA vGPU 與 SR-IOV

英文譯文

Before we get started, let's look at the main ways to provide a vGPU.

This part is based on Rob Clark's XDC 2022 talk, with a few additions of my own. The categories are not perfectly rigorous, but they are enough to build a useful mental model. To save time, I'll use this table to go quickly through four common approaches.

The first is `device emulation`, where software fully emulates the behavior of a particular GPU. This is most common in emulators for older hardware.

The second is API or protocol remoting. The guest does not control the physical GPU directly. Instead, it sends a graphics protocol to the host, and the host translates that protocol into work its graphics stack can execute. virtio-gpu belongs to this category.

The third is fixed pass-through, where an entire physical GPU is assigned to one VM. The guest loads the native GPU driver and has exclusive use of that GPU. A typical example is GPU pass-through with QEMU/KVM and VFIO.

The fourth is mediated pass-through. This is the ideal model: one physical GPU can be shared by multiple guests while delivering performance close to native. It is also much harder to implement because the hardware, firmware, driver, and platform all need to support it. Examples include NVIDIA vGPU and SR-IOV.

## 03. Demo：VM 開機後執行 `glxgears`

Role: content

Template: image-fullscreen

Timing: 0:50

Visible:

- 無

Image:

![VM 自動進入圖形桌面，再執行 glxgears](./data/x11demo-poster.png)

Notes:

中文原文

影片的左邊是 vgpu 2D 的結果，右邊是 vgpu 3D 的結果。 雖然畫面有點小，所以不太好發現，但在右上角的 `xterm` 內，我們藉由輸入了 glxgears 這個命令來開啟了這個程式。 而在畫面的左上角，你可以看到該視窗內有三個齒輪在轉動，這就是我們今天的主角 `glxgears`

從使用者的角度來看，所有的操作都發生在 VM 裡。 但這台 VM 沒有直接控制實體 GPU，齒輪的 3D 工作會穿過 guest 與 host 的邊界，畫面也必須再沿著另一條路徑回到 semu 的 VM 視窗

英文譯文

On the left is the vGPU 2D result, and on the right is the vGPU 3D result. The image is a little small, so it may be hard to spot, but we launch the program by entering the `glxgears` command in the `xterm` at the upper right. In the window at the upper left, you can see three gears spinning. That is today's main character, `glxgears`.

From the user's point of view, the entire interaction happens inside the VM. But this VM does not control the physical GPU directly. The 3D work for the gears crosses the boundary between guest and host, and the finished image must follow a separate path back to semu's VM window.

## 04. 這個畫面留下兩個問題

Role: content

Template: question-led

Timing: 0:55

Visible:

1. 齒輪的 pixels 在哪裡產生？
2. 產生的影像如何出現在 VM 視窗裡？

Image:

- 無

Notes:

中文原文

要能畫出 `glxgears` 的畫面，系統便需要根據 OpenGL operations 來算出下一幀齒輪的 pixels。 由於 guest 使用 VirGL，這批 3D 工作會離開 guest，最後交給 host GPU 執行。 因此這邊我們可以先思考兩個問題

第一個問題是：OpenGL operations 經過哪些元件，又在哪一端變成 pixels？

而在算出齒輪影像後，系統還要知道這張影像屬於桌面上的哪個視窗、視窗位於哪個位置，以及整個桌面要由哪份 buffer 顯示

因此第二個問題是：application 的影像如何成為桌面的一部分，再出現在 semu 的 VM 視窗裡？

英文譯文

To draw a frame of `glxgears`, the system has to turn its OpenGL operations into the pixels for the next frame. Because the guest uses VirGL, this batch of 3D work leaves the guest and is ultimately executed by the host GPU. That gives us two questions to consider.

The first question is: which components do the OpenGL operations pass through, and on which side do they become pixels?

Once the gear image has been rendered, the system still needs to know which desktop window it belongs to, where that window is located, and which buffer represents the entire desktop.

So the second question is: how does the application's image become part of the desktop and then appear in semu's VM window?

## 05. 一個畫面需要 Rendering 與 Display

Role: content

Template: image-fullscreen

Timing: 1:05

Visible:

- 無

Image:

![Rendering 產生內容，Display 將內容呈現在正確位置](./data/rendering-vs-display.png)

Notes:

中文原文

前一頁的兩個問題分別可以對應到 Rendering 與 Display 這兩種工作。 Rendering 會接收 application 提供的 geometry、graphics state 與 draw calls，執行這些繪圖工作，再把結果寫進 application image buffer。 對 `glxgears` 而言，這份 buffer 保存的是齒輪視窗下一幀的 pixel data

Display 會接住 rendering 的結果，找出它對應的 X11 Window，並把視窗可見的部分放到桌面的正確座標。 接著，Linux display path 會選出保存整個桌面的 GBM desktop BO，讓 semu 把它呈現在 host 的 VM 視窗

因此 Rendering 的輸出是一份 application image，Display 的輸出則是使用者最後看到的桌面。 接下來先沿著 Display 往下走，找出 application image 要交給哪些 objects，才能抵達螢幕

英文譯文

The two questions from the previous slide map directly to two responsibilities: Rendering and Display. Rendering takes the geometry, graphics state, and draw calls provided by the application, executes that drawing work, and writes the result into an application image buffer. For `glxgears`, this buffer holds the pixel data for the next frame of the gear window.

Display takes the result of Rendering, finds the corresponding X11 Window, and places the visible part of that window at the correct desktop coordinates. The Linux display path then selects the GBM desktop BO that stores the entire desktop, allowing semu to present it in the host-side VM window.

Rendering therefore produces an application image, while Display produces the desktop the user ultimately sees. Let's follow Display first and identify the objects that the application image passes through on its way to the screen.

## 06. Display：一張 application image 如何成為桌面？

Role: section

Template: section-divider

Timing: 0:10

Visible:

- Display
- 一張 application image 如何成為桌面？

Image:

- 無

Notes:

中文原文

現在讓我們沿著 X11、Xorg、Linux 與 virtio-gpu，看看 Rendering 的輸出要如何成為 semu VM 視窗中的桌面內容

英文譯文

Now let's follow X11, Xorg, Linux, and virtio-gpu to see how the output of Rendering becomes the desktop shown in semu's VM window.

## 07. Display path 全貌

Role: content

Template: image-fullscreen

Timing: 1:05

Visible:

- 無

Image:

![Application image 經 Xorg、DRM KMS 與 virtio-gpu 成為 host 視窗內容](./data/X11-session-display-flow.png)

Notes:

中文原文

這張圖把整個 Display path 排成了一條完整的執行鏈。 在 X11 架構中，applications 會以 X11 clients 的身分，透過 X11 protocol 把建立視窗或更新畫面的 requests 傳給另一個程式，並從該程式接收輸入事件。 X11 將這個集中管理桌面資源的角色稱為 X server。 它會保存顯示資源，並處理各個 client 傳來的 requests。 本例使用 Xorg 作為 X server

Guest 啟動圖形環境時，Xorg 會先向 Linux 查詢虛擬顯示輸出的解析度、display modes 與 pixel formats，再建立 X Screen，也就是整個桌面的座標與 format 集合，並準備保存桌面 pixels 的 GBM desktop BO

Xorg 接著會透過 DRM／KMS 讓虛擬顯示輸出使用這份 GBM desktop BO。 DRM／KMS 是 Linux kernel 管理顯示裝置與 scanout state 的介面。 在 virtio-gpu protocol 中，這份 BO 會對應到一個 virtio-gpu resource。 Linux `virtio_gpu` driver 會以 `SET_SCANOUT` 命令將虛擬輸出綁到這個 virtio-gpu resource，讓 semu 知道 host 視窗要顯示哪份 desktop texture

當使用者執行 `glxgears` 時，application 會連到 Xorg，要求建立一個 X11 Window。 Mesa 算出 application image 後，Xorg 還需要一個能引用這份影像的 X11 object，以及一套將影像放進目標 X11 Window 的機制

Xorg 會用稱為 Pixmap 的 image object 引用 application image，再將 X11 Window 與 Pixmap 交給 Present 與 glamor。 這兩個元件會按照 X11 Window 的位置與可見範圍，把 Pixmap 中對應的 pixels 寫進 GBM desktop BO。 Xorg 最後透過 DRM／KMS 提交這次顯示更新，Linux `virtio_gpu` DRM driver 再送出 `RESOURCE_FLUSH`，讓 semu 發布更新後的桌面

英文譯文

This diagram lays out the entire Display path as one execution chain. In the X11 architecture, applications act as X11 clients. Through the X11 protocol, they send requests such as creating a window or updating its contents to another program, and receive input events from it. X11 calls this centralized manager of desktop resources the X server. It stores display resources and handles requests from each client. In this example, Xorg is the X server.

When the guest starts its graphical environment, Xorg first asks Linux for the virtual display output's resolution, display modes, and pixel formats. It then creates an X Screen, which defines the coordinate space and set of formats for the whole desktop, and prepares a GBM desktop BO to store the desktop pixels.

Xorg then uses DRM/KMS to make the virtual display output use this GBM desktop BO. DRM/KMS is the Linux kernel interface for managing display devices and scanout state. In the virtio-gpu protocol, the BO corresponds to a virtio-gpu resource. The Linux `virtio_gpu` driver sends `SET_SCANOUT` to bind the virtual output to that resource, telling semu which desktop texture the host window should display.

When the user starts `glxgears`, the application connects to Xorg and requests an X11 Window. After Mesa renders the application image, Xorg still needs an X11 object that can reference that image and a mechanism for placing it into the target X11 Window.

Xorg uses an image object called a Pixmap to reference the application image, then hands the X11 Window and Pixmap to Present and glamor. Based on the X11 Window's position and visible region, these components write the corresponding pixels from the Pixmap into the GBM desktop BO. Xorg submits the display update through DRM/KMS, and the Linux `virtio_gpu` DRM driver sends `RESOURCE_FLUSH`, allowing semu to publish the updated desktop.

## 08. Xorg 如何取得顯示資料並建立 X Screen？

Role: content

Template: image-fullscreen

Timing: 1:20

Visible:

- 無

Image:

![Xorg 從 DIX 與 DDX 經 libdrm 連到 Linux DRM KMS](./data/xorg-linux-display-boundary.png)

Notes:

中文原文

要讓 applications 建立視窗，Xorg 必須先準備一個共同的桌面座標範圍，並確定它的寬度、高度與可用的 pixel formats。 X11 將這組顯示資源稱為 X Screen。 X Screen 內含桌面座標範圍、depths、visuals 與 Root Window 等 metadata，讓 Xorg 與 applications 能用相同的顯示組態建立視窗。 由於 semu 只提供了一個虛擬顯示輸出，Xorg 也沒有另外配置多個 X Screens，因此只會建立編號為 0 的 X Screen。 整個桌面都位於這個 X Screen 的座標範圍內

在建立 X Screen 時，Xorg 一方面要建立 X Screen、Root Window 與 Window tree，並按照 X11 protocol 定義的規則管理 X11 Window 的位置、前後順序與可見範圍。 另一方面，Xorg 還要從 Linux 取得虛擬顯示裝置的尺寸、display modes 與 pixel formats

Xorg 將前一類裝置無關的工作交給 DIX（`Device Independent X`），由它建立並管理上述 X Screen 與 X11 Window objects。 顯示裝置相關的工作則交給 DDX（`Device Dependent X`）。 本例的 DDX 會呼叫 modesetting display driver，探測 Linux 顯示裝置並取得 DIX 建立 X Screen 時所需的資料

Xorg modesetting driver 會透過 libdrm 發出 DRM ioctls，請 Linux 查詢虛擬顯示裝置。 而 `virtio_gpu` driver 在裝置初始化時，便會將虛擬輸出的狀態、可用 display modes 與支援的 pixel formats 登記到 DRM／KMS。 因此 DRM core 收到 ioctl 後，就可以直接讀取這些資料並填入回傳結果，然後再由 libdrm 將結果交回 Xorg

取得這些資料後，Xorg 便能使用取得的解析度、display modes 與 pixel formats，完成 X Screen 的顯示組態。 Applications 之後連上 Xorg 時，便能選擇這個 X Screen，並在它的座標範圍內建立 X11 Windows 了

英文譯文

Before applications can create windows, Xorg must establish a shared desktop coordinate space and determine its width, height, and available pixel formats. X11 calls this collection of display resources an X Screen. An X Screen contains metadata such as the desktop coordinate space, depths, visuals, and Root Window, allowing Xorg and applications to create windows with the same display configuration. Because semu exposes only one virtual display output and Xorg is not configured with multiple X Screens, it creates only X Screen 0. The entire desktop lies within that X Screen's coordinate space.

Creating the X Screen involves two kinds of work. Xorg has to build the X Screen, Root Window, and Window tree, then manage the positions, stacking order, and visible regions of X11 Windows according to the X11 protocol. It also has to obtain the virtual display device's dimensions, display modes, and pixel formats from Linux.

Xorg assigns the device-independent work to DIX, or `Device Independent X`, which creates and manages those X Screen and X11 Window objects. Device-specific work goes to DDX, or `Device Dependent X`. In this example, DDX calls the modesetting display driver to probe the Linux display device and collect the information DIX needs to create the X Screen.

The Xorg modesetting driver issues DRM ioctls through libdrm to query the virtual display device. During device initialization, the `virtio_gpu` driver has already registered the virtual output's state, available display modes, and supported pixel formats with DRM/KMS. When the DRM core receives the ioctl, it can read that information, fill in the result, and return it to Xorg through libdrm.

With this information, Xorg can finish configuring the X Screen using the reported resolution, display modes, and pixel formats. Applications that later connect to Xorg can select this X Screen and create X11 Windows within its coordinate space.

## 09. DRM／KMS 如何建立 desktop scanout？

Role: content

Template: image-fullscreen

Timing: 1:15

Visible:

- 無

Image:

![Xorg 的 GBM desktop BO 經 KMS framebuffer、plane 與 CRTC 成為 scanout](./data/display-virtio-gpu-path.png)

Notes:

中文原文

至此，Xorg 已經把 X Screen 的座標範圍、解析度與 pixel format 保存成了桌面相關的 metadata。 為了保存整個桌面的 pixels，Xorg 接下來會建立一份符合該解析度與 pixel format 的 GBM desktop BO

Xorg 會使用 Mesa 的 `libgbm` 配置這份 GBM desktop BO。 GBM 提供了 graphics buffer allocation 的共用介面，讓 Xorg 能夠取得 DRM driver 可以管理的 BO。 Xorg 會以 screen Pixmap 表示整個 X Screen 的 pixel storage，並讓它引用這份 GBM desktop BO

接著，Linux 必須知道哪份 buffer 要提供給虛擬顯示輸出，才能讓顯示裝置持續讀取整個桌面。 在 DRM 中負責設定這條 display pipeline 的部分稱為 KMS，也就是 Kernel Mode Setting

Xorg 會先請 KMS 建立 framebuffer object。 這個 object 會引用 GBM desktop BO，並記錄其尺寸、format 與 pitch。 Primary plane 的 state 會選擇這個 framebuffer，CRTC 保存目前使用的 display mode 與掃描狀態。 Encoder 將 CRTC output 路由到 connector，connector 則代表 userspace 可以查詢的虛擬顯示端點。 把這些 objects 的 state 接起來後，KMS 便能把 GBM desktop BO 選為 scanout 來源

英文譯文

At this point, Xorg has stored the X Screen's coordinate space, resolution, and pixel format as desktop metadata. To hold the pixels for the entire desktop, it now creates a GBM desktop BO that matches that resolution and pixel format.

Xorg uses Mesa's `libgbm` to allocate the GBM desktop BO. GBM provides a common interface for graphics buffer allocation, allowing Xorg to obtain a BO that the DRM driver can manage. Xorg represents the pixel storage of the entire X Screen with a screen Pixmap and makes that Pixmap reference the GBM desktop BO.

Linux must then know which buffer should feed the virtual display output, so the display device can continuously scan out the complete desktop. In DRM, KMS, or Kernel Mode Setting, is the part that configures this display pipeline.

Xorg first asks KMS to create a framebuffer object. This object references the GBM desktop BO and records its dimensions, format, and pitch. The primary plane state selects this framebuffer, while the CRTC stores the current display mode and scanout state. The encoder routes the CRTC output to the connector, and the connector represents the virtual display endpoint that userspace can query. Once the state of these objects is connected, KMS can select the GBM desktop BO as the scanout source.

## 10. virtio-gpu 如何把 scanout 綁到 semu？

Role: content

Template: image-fullscreen

Timing: 1:05

Visible:

- 無

Image:

![SET_SCANOUT 綁定 GBM desktop BO 對應的 virtio-gpu resource，RESOURCE_FLUSH 發布更新](./data/virtio-gpu-display-update.png)

Notes:

中文原文

KMS 選出 GBM desktop BO 後，Linux `virtio_gpu` driver 需要把「哪個虛擬輸出要使用哪份 virtio-gpu resource」告訴 semu。 GBM desktop BO 在 virtio-gpu protocol 中會對應到一個 `resource_id`，虛擬顯示輸出則以 `scanout_id` 表示

Display 初始化期間，driver 會送出 `SET_SCANOUT` 命令來建立 scanout 與 virtio-gpu resource 的綁定。 semu 收到後會保存這組對應，讓指定的虛擬輸出持續使用 GBM desktop BO 對應的 virtio-gpu resource

後續 GBM desktop BO 的內容更新後，Linux driver 會送出 `RESOURCE_FLUSH` 命令，指出其對應的 virtio-gpu resource 中哪個矩形範圍需要發布。 semu 此時會依照先前的 scanout 綁定，讓 host 視窗使用更新後的 desktop host texture

至此，我們的顯示輸出與 desktop storage 都已經準備完成了，applications 現在可以開始在這個桌面上建立視窗了

英文譯文

After KMS selects the GBM desktop BO, the Linux `virtio_gpu` driver needs to tell semu which virtual output should use which virtio-gpu resource. In the virtio-gpu protocol, the GBM desktop BO corresponds to a `resource_id`, while the virtual display output is identified by a `scanout_id`.

During Display initialization, the driver sends `SET_SCANOUT` to establish the binding between the scanout and the virtio-gpu resource. semu stores this mapping so that the designated virtual output continues to use the virtio-gpu resource corresponding to the GBM desktop BO.

After the contents of the GBM desktop BO change, the Linux driver sends `RESOURCE_FLUSH` to identify the rectangular region of the corresponding virtio-gpu resource that should be published. semu follows the earlier scanout binding and makes the host window use the updated desktop host texture.

At this point, the display output and desktop storage are ready. Applications can now start creating windows on this desktop.

## 11. `glxgears` 如何取得 X11 Window？

Role: content

Template: image-fullscreen

Timing: 1:10

Visible:

- 無

Image:

![X11 client 經 protocol 要求 Xorg 在 X Screen 中建立 X11 Window](./data/x11-window-objects.png)

Notes:

中文原文

如我們剛剛所說的，當使用者執行 `glxgears` 時，`glxgears` 會成為另一個連到 Xorg 的 X11 client。 它需要在前面建立的 X Screen 中取得一個能表示位置與大小的視窗，因此會透過 X11 protocol 向 Xorg 傳送建立視窗的 `CreateWindow` request

收到請求後，Xorg 會建立一個 server-side X11 Window object，並以 XID 讓 client 與 server 引用同一個 X11 Window。 這個 object 會保存 parent、位置、大小、stacking 與可見範圍等 metadata，再接進 X Screen 的 Window tree

至此，Xorg 已經取得齒輪視窗在桌面上的位置、大小與可見範圍等目的地 metadata。 為了更新這個 X11 Window，Xorg 接著還需要取得 Mesa 算出的 application buffer，並建立一個 Pixmap 來引用其中的齒輪 pixels

英文譯文

As we just saw, when the user launches `glxgears`, it becomes another X11 client connected to Xorg. It needs a window in the X Screen we created earlier, one that records its position and size. So it sends Xorg a `CreateWindow` request through the X11 protocol.

After receiving that request, Xorg creates a server-side X11 Window object. Its XID lets the client and the server refer to the same X11 Window. The object keeps metadata such as its parent, position, size, stacking order, and visible region, then joins the X Screen's Window tree.

At this point, Xorg knows where the gear window belongs on the desktop, how large it is, and which part is visible. To update that X11 Window, Xorg still needs the application buffer rendered by Mesa, and it needs a Pixmap that refers to the gear pixels in that buffer.

## 12. X11 Window、Pixmap 與兩份 pixel storage

Role: content

Template: image-fullscreen

Timing: 1:15

Visible:

- 無

Image:

![X11 Window、application Pixmap 與 GBM desktop BO 的關係](./data/x11-window-storage.png)

Notes:

中文原文

因此，X11 Window 提供了 application image 的目的地 metadata，Pixmap 則會引用要放進這個目的地的來源影像

`glxgears` 會讓 Mesa／VirGL 把齒輪畫進一個 application buffer。 這份 buffer 在 Gallium 介面中由 `pipe_resource` 表示，並會成為 OpenGL rendering target。 它保存的是完整的齒輪畫面，與前面 Xorg 透過 GBM 建立、用來保存整個桌面的 GBM desktop BO 是兩份不同的 storage

接下來，Mesa 會將 application buffer 匯出成 dma-buf file descriptor。 Xorg 會藉由 DRI3 這個負責在 direct-rendering application 與 Xorg 之間傳遞 graphics buffer 的 X11 extension 來取得 dma-buf fd，將它匯入自己的行程，再建立一個 Pixmap 引用同一份 application image storage。 因此，雖然 `pipe_resource` 與 Pixmap 是不同層的 objects，卻能從 Mesa 與 Xorg 兩側引用同一份來源影像

X11 Window 與 Pixmap 準備完成後，Present request 便能用 X11 Window XID 指定目的地，再用 Pixmap XID 指定來源影像，表達「把這張 application image 放進這個視窗」。 Xorg 接著透過 Present 與 glamor，按照 X11 Window 的位置與可見範圍，將 Pixmap 的對應區域寫進 screen Pixmap 引用的 GBM desktop BO

因此在這個階段，application buffer 會保存完整的齒輪畫面，而另一份 GBM desktop BO 則保存所有可見視窗組成的桌面

英文譯文

So the X11 Window provides the destination metadata for an application image, while the Pixmap refers to the source image that will be placed there.

`glxgears` asks Mesa and VirGL to render the gears into an application buffer. Gallium represents that buffer as a `pipe_resource`, and it becomes the OpenGL rendering target. It holds the complete gear image. That is separate storage from the GBM desktop BO that Xorg created through GBM earlier to hold the entire desktop.

Mesa then exports the application buffer as a dma-buf file descriptor. Xorg obtains that dma-buf fd through DRI3, the X11 extension that passes graphics buffers between a direct-rendering application and Xorg. Xorg imports the fd into its process and creates a Pixmap that refers to the same application-image storage. `pipe_resource` and Pixmap are objects at different layers, but Mesa and Xorg can use them to refer to the same source image.

Once the X11 Window and Pixmap are ready, a Present request uses the X11 Window XID to name the destination and the Pixmap XID to name the source. In other words, it says: place this application image in this window. Xorg then uses Present and glamor to write the corresponding region of the Pixmap into the GBM desktop BO referenced by the screen Pixmap, following the X11 Window's position and visible region.

At this stage, the application buffer holds the complete gear image, while the separate GBM desktop BO holds the desktop composed from every visible window.

## 13. Rendering：OpenGL 如何產生 application image？

Role: section

Template: section-divider

Timing: 0:10

Visible:

- Rendering
- OpenGL 如何產生 application image？

Image:

- 無

Notes:

中文原文

前面我們已經將 Display 的過程簡介完了。 Display path 會接住一份 application image，再將它放進桌面的正確位置。 現在讓我們把時間線拉回 `glxgears` 剛啟動、尚未產生第一幀的階段，看看 application 如何準備 OpenGL rendering state 與寫入目標，再沿著 Mesa 與 VirGL 產生這份 application image

英文譯文

We have now introduced the Display path. It receives an application image and places it at the correct position on the desktop. Let us turn the timeline back to the point where `glxgears` has just started and has not produced its first frame yet. We will see how the application prepares its OpenGL rendering state and render target, then follow Mesa and VirGL as they produce that application image.

## 14. GLX 如何連接 OpenGL 與 X11？

Role: content

Template: image-fullscreen

Timing: 1:10

Visible:

- 無

Image:

![GLX 連接 X11 Window、OpenGL context 與 drawable](./data/glx-x11-objects-and-lifecycle.png)

Notes:

中文原文

為了讓 application 能用 OpenGL 在 X11 Window 中產生畫面，我們需要一個稱為 GLX 的介面，它用來幫助我們連接 OpenGL 與 X11

在 `glxgears` 發出第一個 draw call 前，GLX 會先選出 X11 與 OpenGL 都能使用的 pixel format。 Application 會以這個 format 建立 X11 Window，再建立相容的 OpenGL context。 OpenGL context 保存著目前的 API state 與 object bindings，這個 X11 Window 則會作為 GLX drawable，代表著 OpenGL 要寫入的 rendering target

GLX 會將 context 與代表這個 X11 Window 的 drawable 綁到目前的 application thread，讓後面的 OpenGL operations 能找到 rendering state 與寫入目標，開始產生第一幀的 application image，並把產生的畫面交給 X11 Display path

英文譯文

For an application to produce an image with OpenGL inside an X11 Window, it needs GLX, the interface that connects OpenGL and X11.

Before `glxgears` issues its first draw call, GLX selects a pixel format that both X11 and OpenGL can use. The application creates an X11 Window with that format, then creates a compatible OpenGL context. The OpenGL context keeps the current API state and object bindings. That X11 Window serves as the GLX drawable, which tells OpenGL where to write its rendered output.

GLX binds the context and the drawable representing that X11 Window to the current application thread. Subsequent OpenGL operations can then find their rendering state and write target, produce the first application image, and hand that image to the X11 Display path.

## 15. GLX 如何找到 Mesa VirGL driver？

Role: content

Template: image-fullscreen

Timing: 1:10

Visible:

- 無

Image:

![GLX 經 DRI3 取得 DRM render node fd，再由 Mesa loader 載入 VirGL driver](./data/glx-dri-driver-loading.png)

Notes:

中文原文

現在，GLX 已經把 OpenGL context 綁到了代表 X11 Window 的 drawable，確定了後續 rendering 使用的 state 與寫入目標

為了把 `glxgears` 後續發出的 OpenGL calls 轉成虛擬 GPU 能執行的 rendering work，GLX 必須找出這個 X Screen 對應的 DRM 裝置，再載入對應的 Mesa driver

Mesa 的 GLX DRI3 backend 會向 Xorg 取得 Linux DRM render node 的 file descriptor。 這個 file descriptor 會指出後續 rendering work 要提交到哪個 DRM 裝置

接著 Mesa loader 會根據這個 DRM 裝置載入 `virtio_gpu_dri.so`。 這個 shared library 提供了 Mesa VirGL DRI driver，會建立後續需要的 DRI screen、context 與 drawable。 載入 VirGL driver 並建立 rendering context 後，`glxgears` 的 OpenGL draw calls 就能沿著 Mesa rendering path 交給 VirGL driver 處理了

英文譯文

GLX has now bound the OpenGL context to the drawable that represents the X11 Window. That establishes the state and write target for subsequent Rendering.

To turn the OpenGL calls that `glxgears` will issue next into rendering work that the virtual GPU can execute, GLX must find the DRM device associated with this X Screen and load the matching Mesa driver.

Mesa's GLX DRI3 backend obtains a file descriptor for the Linux DRM render node from Xorg. That file descriptor identifies the DRM device to which later rendering work will be submitted.

The Mesa loader then loads `virtio_gpu_dri.so` for that DRM device. This shared library provides the Mesa VirGL DRI driver and creates the DRI screen, context, and drawable needed later. Once the VirGL driver and rendering context exist, `glxgears` can send its OpenGL draw calls down the Mesa rendering path for the VirGL driver to handle.

## 16. Mesa 如何把 OpenGL 轉成 VirGL commands？

Role: content

Template: image-fullscreen

Timing: 1:00

Visible:

- 無

Image:

![Mesa 從 OpenGL frontend、State Tracker 與 Gallium 走到 VirGL driver](./data/mesa-rendering-layers.png)

Notes:

中文原文

現在讓我們來看 Mesa 是怎麼處理 OpenGL calls 的。 Mesa 需要保留 OpenGL 的 API semantics，同時把工作轉成 VirGL protocol 可以表達的 commands，因此內部會依序經過 OpenGL frontend、State Tracker、Gallium contract 與 VirGL driver

在這個過程中，OpenGL work 會從 application 使用的 API 語意，逐步轉成 host renderer 能執行的命令。 Application 一開始的是描述「我要畫什麼」，VirGL driver 最後則會產生 command stream，指出 host renderer 要用哪些 objects 執行哪些 operations

英文譯文

Now let us look at how Mesa processes OpenGL calls. Mesa has to preserve OpenGL API semantics while translating the work into commands that the VirGL protocol can express. Internally, the work passes through the OpenGL frontend, State Tracker, the Gallium contract, and the VirGL driver.

Along the way, OpenGL work moves from the API semantics used by the application to commands the host renderer can execute. At the beginning, the application describes what it wants to draw. At the end, the VirGL driver produces a command stream that tells the host renderer which objects to use and which operations to perform.

## 17. OpenGL frontend：解讀 API 與 context state

Role: content

Template: image-fullscreen

Timing: 0:55

Visible:

- 無

Image:

![OpenGL frontend 處理 API call 並交給 State Tracker](./data/mesa-rendering-layers-frontend.png)

Notes:

中文原文

當 glxgears 發出 OpenGL API calls 時，Mesa frontend 會先從 thread 的 current binding 找到 OpenGL context。 接著，它會依照 OpenGL 規則檢查參數與目前的 object state，再更新 context 或建立一筆後續的 rendering operation

例如 `glClearColor()` 會把 clear color 寫進 context state。 後續 `glClear()` 只指定要清除哪些 buffers，frontend 會從 context 取出先前保存的 clear color 與目前 framebuffer。 Draw call 也會取得目前的 vertex data、program、textures 與 rendering state

Application 若提供 GLSL shader source，Mesa 會先用 GLSL compiler 解析，再轉成 NIR 這套共用的 shader intermediate representation

英文譯文

When `glxgears` issues OpenGL API calls, the Mesa frontend first finds the OpenGL context through the thread's current binding. It then checks the parameters and current object state according to OpenGL rules, updates the context when necessary, or creates a rendering operation for the next stage.

For example, `glClearColor()` writes the clear color into the context state. A later `glClear()` only says which buffers to clear, so the frontend reads the previously stored clear color and the current framebuffer from the context. A draw call likewise obtains the current vertex data, program, textures, and rendering state.

If the application provides GLSL shader source, Mesa first parses it with the GLSL compiler, then lowers it to NIR, the shared shader intermediate representation.

## 18. State Tracker：產生 Gallium state 與 operations

Role: content

Template: image-fullscreen

Timing: 0:55

Visible:

- 無

Image:

![State Tracker 將 OpenGL state 與 draw 轉成 Gallium 表示](./data/mesa-rendering-layers-state-tracker.png)

Notes:

中文原文

在 Frontend 解讀完 OpenGL 語意後，我們會進到 State Tracker 這層。 State Tracker 需要把這套 API-specific state 交給共用的 driver layer。 它會比較目前的 state 與前一個 draw 使用的 state，找出需要重新設定的部分，再建立 Gallium 使用的 blend、rasterizer、shader、sampler 與 framebuffer state

State Tracker 會讓 OpenGL textures、renderbuffers 與 buffer objects 對應到 Gallium 定義的 `pipe_resource`。 當 application 發出 draw call 時，State Tracker 會將它整理成 `pipe_draw_info`，連同目前需要的 rendering state 與 resource references，透過 Gallium 介面交給下層 driver

State Tracker 的輸出不再要求 driver 理解整套 OpenGL object model。 Driver 只需要接住 Gallium 定義的 state、resources 與 operations，因此同一個 OpenGL frontend 可以配合 iris、radeonsi 或本例的 VirGL driver 使用，也能在沒有硬體加速時以 softpipe 或 llvmpipe 作為 software rendering fallback

英文譯文

After the frontend has interpreted the OpenGL semantics, we move into State Tracker. State Tracker has to hand this API-specific state to a shared driver layer. It compares the current state with the state used by the previous draw, finds what needs to be set again, and creates the blend, rasterizer, shader, sampler, and framebuffer state used by Gallium.

State Tracker maps OpenGL textures, renderbuffers, and buffer objects to Gallium's `pipe_resource`. When the application issues a draw call, State Tracker packages it as `pipe_draw_info`, together with the rendering state and resource references currently needed, and passes it to the lower driver through the Gallium interface.

State Tracker's output no longer requires the driver to understand the entire OpenGL object model. The driver only needs to accept the state, resources, and operations defined by Gallium. That lets the same OpenGL frontend work with iris, radeonsi, or the VirGL driver in this example. When hardware acceleration is unavailable, it can also fall back to software rendering through softpipe or llvmpipe.

## 19. Gallium 與 VirGL driver：編碼 renderer work

Role: content

Template: image-fullscreen

Timing: 1:00

Visible:

- 無

Image:

![Gallium 的共同 driver contract 與 VirGL 實作](./data/mesa-rendering-layers-gallium-virgl.png)

Notes:

中文原文

State Tracker 產生 Gallium operations 後，Gallium contract 會決定 driver 需要提供哪些 entrypoints。 這裡，`pipe_screen` 表示跨 contexts 共用的裝置能力與 resource operations，`pipe_context` 表示一組 rendering context，`pipe_resource` 則表示 texture 或 buffer

我們的例子中使用的是 VirGL Gallium driver。 它會為 Gallium context 與 resources 建立 guest-side objects，再把 state changes、draws、resource references 與 flush 編碼進 command buffer。 每個 context 與 resource 都會取得能跨越 guest／host 邊界的 ID

Gallium 在這裡提供了共用語言，VirGL driver 則決定如何把這套語言轉成虛擬 GPU protocol。 因此，這一層的輸出是一串 renderer work，接下來要交給 Linux 與 semu 傳到 host

英文譯文

Once State Tracker has produced Gallium operations, the Gallium contract defines the entrypoints the driver must provide. Here, `pipe_screen` represents device capabilities and resource operations shared across contexts. `pipe_context` represents one rendering context, and `pipe_resource` represents a texture or buffer.

Our example uses the VirGL Gallium driver. It creates guest-side objects for Gallium contexts and resources, then encodes state changes, draws, resource references, and flushes into a command buffer. Every context and resource receives an ID that can cross the guest-host boundary.

Gallium provides the shared language here, while the VirGL driver decides how to turn that language into the virtual GPU protocol. The output of this layer is therefore a stream of renderer work, which Linux and semu will carry to the host next.

## 20. vGPU 3D：VirGL commands 如何抵達 host GPU？

Role: section

Template: section-divider

Timing: 0:10

Visible:

- vGPU 3D
- VirGL commands 如何抵達 host GPU？

Image:

- 無

Notes:

中文原文

Mesa 現在能把 OpenGL 轉成 VirGL command stream 了。 接下來讓我們沿著 guest kernel、semu 與 virglrenderer，看看這批 commands 要如何跨過 VM boundary，並讓 host GPU 寫出 application image

英文譯文

Mesa can now turn OpenGL into a VirGL command stream. Next, we will follow those commands through the guest kernel, semu, and virglrenderer to see how they cross the VM boundary and cause the host GPU to write the application image.

## 21. 裝置如何先協商 VirGL 能力？

Role: content

Template: image-fullscreen

Timing: 0:55

Visible:

- 無

Image:

![VirGL feature negotiation 與 capset 查詢](./data/virgl-feature-negotiation.png)

Notes:

中文原文

現在讓我們回到 VM 開機時的裝置初始化。 為了啟用 3D 路徑，Guest 會先透過 virtio feature bit 協商，確認 semu 有提供 VirGL 3D protocol，再查詢 capset，了解 host renderer 支援哪些 3D capabilities

完成 feature bit 協商後，Linux `virtio_gpu` driver 會建立 shared queues，作為 guest 與 semu 傳遞 virtio-gpu commands 的通道。 Driver 接著會透過這組 queues 查詢 capset metadata，取得可用 capset 的 ID、version 與大小

之後 Mesa 載入 VirGL driver 時，會透過 DRM ioctl 向 Linux `virtio_gpu` driver 要求完整的 capset 內容。 Mesa 取得結果後，便能決定要向 OpenGL application 提供哪些 versions 與 features

同一段裝置探測流程也會取得 display output 資訊，供前面介紹的 DRM／KMS 建立虛擬顯示輸出。 因此一個 `virtio-gpu` 裝置同時會提供 Rendering 需要的 VirGL capabilities，以及 Display 需要的 output state

英文譯文

Now let's go back to device initialization during VM boot. To enable the 3D path, the guest first negotiates a virtio feature bit to confirm that semu provides the VirGL 3D protocol. It then queries the capsets supported by the host renderer.

Once negotiation is complete, the Linux `virtio_gpu` driver creates the shared queues that carry virtio-gpu commands between the guest and semu. It uses these queues to query each available capset's ID, version, and size.

When Mesa later loads the VirGL driver, it asks the Linux `virtio_gpu` driver for the full capset through a DRM ioctl. From that result, Mesa decides which OpenGL versions and features it can expose to the application.

The same probing process retrieves display output information for DRM/KMS to create the virtual output we discussed earlier. One `virtio-gpu` device therefore provides both the VirGL capabilities required for Rendering and the output state required for Display.

## 22. 跨過 VM boundary 的是什麼？

Role: content

Template: image-fullscreen

Timing: 1:00

Visible:

- 無

Image:

![Guest 傳送 renderer work，host 執行後才產生 pixels](./data/virgl-guest-host-layers-renderer-work.png)

Notes:

中文原文

能力協商讓 Mesa 知道 host renderer 支援哪些 operations 與 resource formats。 當 `glxgears` 開始發出 draw calls 時，VirGL driver 會依照這些 capabilities，把 Gallium 交下來的 rendering states、draw calls 與 resource references 編碼成 command stream。 這串 renderer commands 接著會跨過 VM boundary，告訴 host 要更新哪些 states、執行哪些 draws，以及各項 operations 要讀寫哪些 resources

Submission 會在 virtio-gpu request header 中攜帶 context ID，指出這批工作屬於哪個 renderer context。 VirGL command dwords 則會以 resource handles 指出 textures、buffers 與 rendering target。 Host 收到後會找出對應的 renderer objects，再讓實體 GPU 執行工作

因此 VirGL 的 3D 路徑不是每一幀都把 guest framebuffer 複製到 host。 Guest 傳送的是「如何畫」以及「要操作哪些 objects」，host GPU 執行後才把結果寫進 application host texture

英文譯文

Capability negotiation tells Mesa which operations and resource formats the host renderer supports. When `glxgears` starts issuing draw calls, the VirGL driver uses those capabilities to encode Gallium's rendering state, draw calls, and resource references into a command stream. These renderer commands cross the VM boundary and tell the host which state to update, which draws to execute, and which resources each operation will read or write.

The submission carries a context ID in its virtio-gpu request header, identifying the renderer context that owns this work. Inside the VirGL command stream, resource handles identify the textures, buffers, and rendering target. The host resolves those handles to renderer objects and then asks the physical GPU to execute the work.

So the VirGL 3D path does not copy the guest framebuffer to the host once per frame. The guest sends instructions for how to draw and which objects to use. Only after the host GPU executes those instructions do the resulting pixels appear in the application host texture.

## 23. Command stream 會經過哪些元件？

Role: content

Template: image-fullscreen

Timing: 1:05

Visible:

- 無

Image:

![Guest Mesa 經 Linux、semu 與 virglrenderer 抵達 host GPU](./data/virgl-guest-host-layers.png)

Notes:

中文原文

VirGL driver 產生 command stream 後，需要一條 transport path 把它送到 host renderer。 Guest Mesa 會先透過 DRM ioctl 把 submission 交給 Linux `virtio_gpu` driver。 Kernel driver 再接著把工作封裝成 virtio-gpu request，放進 controlq

`controlq` 是 virtio-gpu 用來讓 guest driver 與虛擬裝置交換 requests 和 responses 的 virtqueue。 Linux `virtio_gpu` driver 將 `SUBMIT_3D` request 放入 `controlq` 後，semu 會從佇列取出這筆 request，解析其中的 header 與 payload，再把 payload 內的 VirGL command stream 交給 virglrenderer

virglrenderer 管理著 host-side contexts 與 resources，會解碼並驗證 VirGL commands，再呼叫 host OpenGL。 Host graphics driver 與 GPU 會執行這些 calls，最後把 pixels 寫進對應的 host texture。 這就是固定的 Mesa → DRM → virtio-gpu → semu → virglrenderer → host GPU 路徑

英文譯文

Once the VirGL driver has produced a command stream, it needs a transport path to the host renderer. Guest Mesa first submits the work to the Linux `virtio_gpu` driver through a DRM ioctl. The kernel driver then packages that work as a virtio-gpu request and places it on `controlq`.

`controlq` is the virtqueue that virtio-gpu uses to exchange requests and responses between the guest driver and the virtual device. After the Linux `virtio_gpu` driver places a `SUBMIT_3D` request on `controlq`, semu removes the request from the queue, parses its header and payload, and passes the VirGL command stream in that payload to virglrenderer.

virglrenderer manages the host-side contexts and resources. It decodes and validates the VirGL commands, then issues host OpenGL calls. The host graphics driver and GPU execute those calls and write the pixels into the corresponding host texture. This gives us the fixed path: Mesa, DRM, virtio-gpu, semu, virglrenderer, and finally the host GPU.

## 24. Context 與 resource 如何跨層對應？

Role: content

Template: image-fullscreen

Timing: 1:00

Visible:

- 無

Image:

![Guest IDs 對應到 host renderer contexts 與 resources](./data/virgl-context-resource-map.png)

Notes:

中文原文

由於 Commands 當中只會攜帶 protocol-visible IDs，因此 guest 與 host 需要先建立穩定的 object 對應。 `glxgears` 行程中的 OpenGL context、State Tracker context 與 Gallium `pipe_context` 是 Mesa 內部 objects。 Loader 開啟 DRM render node 後，Linux `virtio_gpu` driver 還會為這條 DRM file 建立一個 `ctx_id`，用來表示 virtio-gpu protocol 看見的 renderer context

Linux driver 會把 `ctx_id` 送給 semu，semu 再要求 virglrenderer 建立對應的 renderer context。 Gallium `pipe_resource` 也會沿著 Mesa 與 Linux DRM 取得 protocol-visible resource handle，virglrenderer 再把它對應到自己的 host texture 或 buffer。 Host OpenGL object name 由 renderer 內部產生，不需要與 guest ID 相同

後續 `SUBMIT_3D` header 會攜帶 `ctx_id`，payload 則保存 VirGL command bytes，裡面的 operations 以 renderer resource handles 引用 images 與 buffers。 Display path 的 GBM desktop BO 也會對應到自己的 virtio-gpu resource handle，並與 application color buffer 保持分離

英文譯文

Because the commands carry only protocol-visible IDs, the guest and host first establish stable object mappings. The OpenGL context, State Tracker context, and Gallium `pipe_context` in the `glxgears` process are internal Mesa objects. After the loader opens the DRM render node, the Linux `virtio_gpu` driver creates a `ctx_id` for that DRM file. This is the renderer context visible to the virtio-gpu protocol.

The Linux driver sends the `ctx_id` to semu, which asks virglrenderer to create the matching context. A Gallium `pipe_resource` likewise receives a protocol-visible handle through Mesa and Linux DRM. virglrenderer maps it to a host texture or buffer. The renderer creates the host OpenGL object name internally, so it need not match the guest ID.

Each later `SUBMIT_3D` header carries the `ctx_id`, while its payload contains VirGL command bytes that refer to images and buffers through resource handles. The GBM desktop BO on the Display path has its own virtio-gpu resource handle, separate from the application color buffer.

## 25. `glXSwapBuffers()` 啟動兩條後續路徑

Role: content

Template: image-fullscreen

Timing: 1:05

Visible:

- 無

Image:

![glXSwapBuffers 先提交 VirGL commands，再立即送出 Present request](./data/glx-swap-fanout.png)

Notes:

中文原文

Context 與 resources 建立後，VirGL driver 會把 Gallium state changes、draw commands 與 resource handles 依序編碼進 command buffer。 這些 commands 可以先在 Mesa 中累積，等 drawable 準備交給 Xorg 時再整理成一筆 submission

Application 完成一幀並呼叫 `glXSwapBuffers()` 後，DRI loader 會先執行 `flush_drawable()`，把尚未提交的 VirGL command buffer 交給 `EXECBUFFER`。 這一步只把 Rendering submission 送進後續路徑，host GPU 可以繼續非同步執行

`flush_drawable()` 回傳後，loader 隨即呼叫 `xcb_present_pixmap()`，用 X11 Window XID 與 Pixmap XID 告訴 Xorg 新的視窗內容。 本例將 Present wait fence 設為 `None`，idle fence 則用來回報 X server 何時不再使用該 Pixmap

兩條路徑從此同時向前推進：橘色 Rendering branch 會穿過 DRM 與 virtio-gpu，藍色 Present branch 則由 Xorg 接手

英文譯文

Once the context and resources exist, the VirGL driver encodes Gallium state changes, draw commands, and resource handles into a command buffer. Mesa can accumulate these commands until the drawable is ready to be handed to Xorg, then package them as a submission.

After the application finishes a frame and calls `glXSwapBuffers()`, the DRI loader first runs `flush_drawable()`. This sends any outstanding VirGL command buffer through `EXECBUFFER`. At this point, only the Rendering submission has entered the downstream path, and the host GPU can continue executing it asynchronously.

As soon as `flush_drawable()` returns, the loader calls `xcb_present_pixmap()`. It supplies the X11 Window XID and Pixmap XID to tell Xorg where the new window contents belong. In this example, the Present wait fence is `None`, while the idle fence reports when the X server has finished using that Pixmap.

From here, both paths move forward at the same time. The orange Rendering branch travels through DRM and virtio-gpu, while Xorg takes over the blue Present branch.

## 26. DRM ioctl 如何把 submission 放進 controlq？

Role: content

Template: image-fullscreen

Timing: 1:00

Visible:

- 無

Image:

![VirGL commands 經 DRM ioctl 與 controlq 送到 semu](./data/virgl-command-submit-flow.png)

Notes:

中文原文

Mesa 準備好 submission 後，需要跨越 userspace 與 kernel 的邊界。 它會對 DRM render node 發出 `EXECBUFFER` ioctl，傳入 command buffer、GEM BO handles 與 synchronization arguments

這筆 submission 會先由 Linux kernel 處理，再交給 host renderer，因此兩邊都需要知道它會使用哪些 resources。 Command stream 內的 renderer resource handles 會讓 virglrenderer 找到每個 VirGL operation 要操作的 textures 與 buffers。 Linux kernel 這一側則由 DRM 的 GEM layer 管理 buffer objects。 `EXECBUFFER` 外層會帶上一份 GEM BO handle list，讓 kernel 找到這筆工作使用的 guest buffers

DRM core 會把 request 分派給 Linux `virtio_gpu` driver。 Driver 從這條 DRM file 的 private state 取得 `ctx_id`，檢查並鎖定 BO handles，處理 submission dependencies，再把 `ctx_id` 與 command bytes 包進 `VIRTIO_GPU_CMD_SUBMIT_3D`

Linux driver 將 request descriptors 放進 controlq 並通知 semu。 到這個階段，OpenGL work 已從 Mesa 的 userspace objects 變成 virtio-gpu protocol request，VM boundary 另一端可以開始處理同一筆 submission

英文譯文

Once Mesa has prepared a submission, it crosses from userspace into the kernel by issuing an `EXECBUFFER` ioctl on the DRM render node. The ioctl carries the command buffer, GEM BO handles, and synchronization arguments.

The Linux kernel handles this submission first, and the host renderer handles it later, so both sides need resource identities. Handles inside the command stream let virglrenderer find each VirGL operation's textures and buffers. On the Linux side, DRM's GEM layer manages the buffer objects, and `EXECBUFFER` carries a GEM BO handle list so the kernel can find the guest buffers.

DRM core dispatches the request to the Linux `virtio_gpu` driver. The driver reads the DRM file's `ctx_id`, validates and locks the BO handles, handles submission dependencies, and packages the `ctx_id` and command bytes into `VIRTIO_GPU_CMD_SUBMIT_3D`.

The Linux driver then places the request descriptors on `controlq` and notifies semu. The OpenGL work has now become a virtio-gpu protocol request, ready for the other side of the VM boundary to process.

## 27. semu 與 virglrenderer 如何執行這批工作？

Role: content

Template: image-fullscreen

Timing: 1:00

Visible:

- 無

Image:

![semu 與 virglrenderer 將 SUBMIT 3D 交給 host OpenGL 和 GPU](./data/virgl-command-submit-flow-host.png)

Notes:

中文原文

semu 從 controlq 取出 `SUBMIT_3D` request 後，會複製 command payload，並把它排進 renderer owner thread 使用的 request queue。 接著，semu 會以 command bytes 與 `ctx_id` 呼叫 `virgl_renderer_submit_cmd()`，把 protocol request 交給 virglrenderer

virglrenderer 會依 `ctx_id` 找到 renderer context，解碼並驗證 command stream，再用 command 中的 resource handles 找出 host textures 與 buffers。 每項 rendering state 與 draw 會轉成 host OpenGL calls，交給實體 GPU driver 與 GPU 執行

GPU 執行完成時，齒輪 pixels 會位於 application resource 對應的 host texture。 這回答了第一個問題：guest 發出 OpenGL work，但 3D pixels 是由 host GPU 產生，結果保存在 host renderer 管理的 application image 中

英文譯文

When semu removes a `SUBMIT_3D` request from `controlq`, it copies the command payload and places it on the request queue used by the renderer owner thread. semu then calls `virgl_renderer_submit_cmd()` with the command bytes and `ctx_id`, handing the protocol request to virglrenderer.

virglrenderer uses the `ctx_id` to find the renderer context. It decodes and validates the command stream, then resolves the resource handles to host textures and buffers. Each rendering state change and draw becomes a set of host OpenGL calls for the physical GPU driver and GPU to execute.

When the GPU finishes, the gear pixels are in the host texture associated with the application resource. That answers our first question. The guest issues the OpenGL work, but the host GPU produces the 3D pixels, and the resulting application image remains under the host renderer's management.

## 28. virtio-gpu fence 如何回報 Rendering completion？

Role: content

Template: image-fullscreen

Timing: 0:50

Visible:

- 無

Image:

![Fence request 抵達 host，completion 再回到 guest](./data/virgl-fence-completion.png)

Notes:

中文原文

Host GPU 接受 submission 後會繼續非同步執行。 Linux kernel 以 `dma_fence` 表示一筆 GPU work 的完成狀態。 Guest-side resource synchronization 需要知道這批 Rendering work 何時完成，因此 Linux driver 會為 submission 配置 guest fence ID，semu 再把它映射到 renderer 使用的 local fence ID

Host 工作完成後，virglrenderer callback 會把 local fence ID 交還 semu。 semu 還原 guest fence ID，並透過 controlq response 通知 Linux driver。 Kernel 接著 signal 對應的 `dma_fence`，讓依賴這筆 Rendering submission 的 guest work 可以繼續

這條 virtio-gpu fence 路徑回報 application resource 的 Rendering completion。 Present idle fence 則表示 X server 何時不再使用 Pixmap，兩者負責不同階段的同步。 此時前一頁送出的 Present request 早已抵達 Xorg，現在回到藍色 Display branch

英文譯文

After the host GPU accepts a submission, it continues executing asynchronously. The Linux kernel represents the completion state of GPU work with a `dma_fence`. Guest-side resource synchronization needs to know when this Rendering work has finished, so the Linux driver assigns the submission a guest fence ID. semu maps that ID to a local fence ID used by the renderer.

When the host work completes, a virglrenderer callback returns the local fence ID to semu. semu restores the guest fence ID and notifies the Linux driver through a `controlq` response. The kernel then signals the corresponding `dma_fence`, allowing guest work that depends on this Rendering submission to continue.

This virtio-gpu fence path reports Rendering completion for the application resource. The Present idle fence serves a different purpose: it reports when the X server has stopped using the Pixmap. By this point, the Present request from the previous slide has already reached Xorg, so we can return to the blue Display branch.

## 29. `glXSwapBuffers()` 如何把 application image 交給桌面？

Role: content

Template: image-fullscreen

Timing: 1:25

Visible:

- 無

Image:

![glXSwapBuffers 先提交 Rendering，再由 Present 與 glamor 更新 GBM desktop BO](./data/present-display-update.png)

Notes:

中文原文

橘色 branch 會在 host 完成後回報 virtio-gpu fence。 與此同時，`glXSwapBuffers()` 先前送出的 Present request 已帶著 X11 Window XID 與 Pixmap XID 抵達 Xorg，讓 Present extension 能把 application image 對到桌面上的 `glxgears` X11 Window

本例的 `glxgears` 是桌面中的一般 X11 Window，無法直接把 application buffer 設成整個螢幕的 scanout。 Xorg Present 因此選擇 copy path。 Xorg 行程中的 glamor 會使用自己的 Mesa／VirGL context，發出第二筆 Rendering submission，把 application Pixmap 的可見區域寫入 screen Pixmap 引用的 GBM desktop BO

這筆 copy submission 以 GBM desktop BO 對應的 VirGL resource 為 rendering target，而 GBM desktop BO 會繼續作為 scanout storage。 Application image 與 desktop image 透過 Present copy 交接，後續的 `RESOURCE_FLUSH` 再沿用 `SET_SCANOUT` 綁定，把 desktop host texture 發布到 host 視窗

英文譯文

The orange branch reports its virtio-gpu fence after the host completes the work. At the same time, the Present request previously sent by `glXSwapBuffers()` has already reached Xorg with an X11 Window XID and a Pixmap XID. This lets the Present extension associate the application image with the `glxgears` X11 Window on the desktop.

In this example, `glxgears` is an ordinary X11 Window within the desktop, so its application buffer cannot become the scanout for the entire screen. Xorg Present therefore chooses the copy path. glamor, running inside the Xorg process, uses its own Mesa/VirGL context to issue a second Rendering submission. That submission copies the visible region of the application Pixmap into the GBM desktop BO referenced by the screen Pixmap.

The VirGL resource associated with the GBM desktop BO is the rendering target for this copy, and the GBM desktop BO remains the scanout storage. The Present copy hands the image from the application to the desktop. A later `RESOURCE_FLUSH` then uses the existing `SET_SCANOUT` binding to publish the desktop host texture to the host window.

## 30. 一個裝置、兩項責任、一條影像交付鏈

Role: content

Template: image-fullscreen

Timing: 1:25

Visible:

- 無

Image:

![Mesa、DRM 與 virtio-gpu 3D 的完整協作流程](./data/complete-flow-06-summary.png)

Notes:

中文原文

最後把整條路徑放回同一張圖。 紅色線條是裝置初始化。 semu 公布 `VIRTIO_GPU_F_VIRGL`，Linux 完成 feature negotiation、queues 與 `DRIVER_OK`，再取得 capset metadata 與 display info。 這些資料分別供 Rendering 選擇 3D capabilities，也供 Display 建立虛擬輸出

藍色線條是 Display。 Xorg 經 DRM／KMS 建立 GBM desktop BO，這份 BO 在 virtio-gpu protocol 中會對應到一個 virtio-gpu resource。 `SET_SCANOUT` 讓 semu 保存 `scanout_id → resource_id`，每次 GBM desktop BO 的內容更新後，`RESOURCE_FLUSH` 會沿用這組綁定，把 desktop host texture 發布到 semu host window

橘色線條是 Rendering。 OpenGL work 經 Mesa frontend、State Tracker、Gallium 與 VirGL，接著穿過 `EXECBUFFER`、`SUBMIT_3D`、semu 與 virglrenderer，由 host GPU 寫進 application host texture。 灰色線條是 virtio-gpu fence completion，它沿著反方向回到 Linux，表示 application resource 的 Rendering submission 已完成

`glXSwapBuffers()` 讓兩項責任在同一幀會合。 它先 flush application Rendering，再送出 Present request。 Xorg／glamor 用另一筆 Mesa／VirGL submission，把 application Pixmap 的可見區域寫進 GBM desktop BO，最後由 `RESOURCE_FLUSH` 發布到 host 視窗。 因此 VM 裡看似普通的一個齒輪視窗，是 Mesa、Xorg、DRM、virtio-gpu、semu、virglrenderer 與 host GPU 共同完成的結果

英文譯文

Finally, let's put the entire path back into one diagram. The red lines show device initialization. semu advertises `VIRTIO_GPU_F_VIRGL`. Linux negotiates the feature, creates the queues, sets `DRIVER_OK`, and retrieves the capset metadata and display information. Rendering uses this data to select 3D capabilities, while Display uses it to create the virtual output.

The blue lines show Display. Xorg creates the GBM desktop BO through DRM/KMS, and the BO maps to a virtio-gpu resource. `SET_SCANOUT` tells semu to save the `scanout_id → resource_id` mapping. When the BO changes, `RESOURCE_FLUSH` uses that mapping to publish the desktop host texture to the semu host window.

The orange lines show Rendering. OpenGL work passes through the Mesa frontend, State Tracker, Gallium, and VirGL, then through `EXECBUFFER`, `SUBMIT_3D`, semu, and virglrenderer. The host GPU writes the result into the application host texture. The gray fence-completion line travels back to Linux to report that this Rendering submission has finished.

`glXSwapBuffers()` brings the two responsibilities together for one frame. It first flushes the application's Rendering work, then sends the Present request. Xorg and glamor issue another Mesa/VirGL submission to copy the visible part of the application Pixmap into the GBM desktop BO. `RESOURCE_FLUSH` then publishes the desktop to the host window. That ordinary-looking gear window is the combined result of Mesa, Xorg, DRM, virtio-gpu, semu, virglrenderer, and the host GPU.

## 31. Questions?

Role: questions

Template: closing

Timing: 0:10

Visible:

- Questions?
- [MesBlog](https://github.com/Mes0903/MesBlog)
- [Mes-semu-dev `vgpu-3D-before-multicore`](https://github.com/Mes0903/semu/tree/vgpu-3D-before-multicore)

Image:

- 無

Notes:

中文原文

以上是今天的內容，謝謝大家，歡迎提問

英文譯文

That's everything I wanted to share today. Thank you, and I'm happy to take any questions.
