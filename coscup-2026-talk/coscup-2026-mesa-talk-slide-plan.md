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

Hello everyone. Today I want to talk about virtio-gpu and Mesa.

We recently added virtio-gpu support to semu, a small RISC-V virtual machine.

I will use `glxgears` running in semu as our main example. We will follow what the VM has to do before it can show an image.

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

第二種是 API / protocol remoting。 Guest 不直接控制實體 GPU，而是將某種 graphics protocol 送到 host，host 再把它轉成 host graphics stack 能執行的工作。 virtio-gpu 3D 的 VirGL 與 Venus 路徑就屬於這一類

第三種是 fixed pass-through，也就是把整張實體 GPU 指派給某一台 VM。 Guest 會載入原生 GPU driver，並且獨佔那張 GPU。 典型例子是 QEMU/KVM VFIO GPU passthrough

第四種是 mediated 或 hardware-partitioned sharing。 一張實體 GPU 可以用軟體仲介或硬體切分的方式提供給多個 guests，並以接近 native 的效能執行。 這類方法需要硬體、firmware、driver 與平台配合，例子包括 NVIDIA vGPU 與使用 SR-IOV 的 GPU virtualization

英文譯文

Before we start, let's look at the main ways to provide a vGPU.

This part is based on a talk by Rob Clark at XDC 2022. I also added a few points. This is not a strict grouping, but it gives us a useful mental model. I will use this table to cover four common choices.

The first choice is `device emulation`. Software copies the behavior of a specific GPU. This is common in emulators for older hardware.

The second choice is API or protocol remoting. The guest does not control the physical GPU. It sends a graphics protocol to the host instead. The host turns it into work that its graphics stack can run. VirGL and Venus are virtio-gpu 3D paths in this group.

The third choice is fixed pass-through. One whole physical GPU is given to one VM. The guest loads the native GPU driver and uses that GPU alone. QEMU/KVM with VFIO GPU pass-through is a common example.

The fourth choice is mediated or hardware-partitioned sharing. Software or hardware splits one physical GPU among several guests. It can give performance close to native, but it needs support from the hardware, firmware, driver, and platform. NVIDIA vGPU and GPU virtualization based on SR-IOV are two examples.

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

On the left, the video shows vGPU 2D. On the right, it shows vGPU 3D.

The picture is small, so the details may be hard to see. In the `xterm` at the top right, I entered the `glxgears` command to start the program.

At the top left, a new window appears with three spinning gears. This is our main example today, `glxgears`.

To the user, every step happens inside the VM. But the VM does not control the physical GPU. The 3D work crosses from the guest to the host. The final image must then take a different path back to semu's VM window.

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

To draw one frame of `glxgears`, the system has to turn its OpenGL operations into the pixels for the next frame.

The guest uses VirGL. This 3D work leaves the guest and is done by the host GPU. This gives us two questions.

First: Which parts do the OpenGL operations pass through, and where do they become pixels?

After the gear image is ready, the system still needs more information. It must know which desktop window owns the image. It must know where that window is. It must also know which buffer holds the whole desktop.

So our second question is: How does the application image become part of the desktop? How does it then appear in semu's VM window?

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

The two questions match two kinds of work: Rendering and Display.

Rendering takes geometry, graphics state, and draw calls from the application. It runs the drawing work and writes the result into an application image buffer. For `glxgears`, this buffer stores the pixels for the next frame of the gear window.

Display takes this image and finds its X11 Window. It places the visible part of the window at the right position on the desktop. The Linux display path then selects the GBM desktop BO that stores the full desktop. semu shows this BO in the VM window on the host.

So Rendering produces an application image. Display produces the desktop that the user sees. We will follow Display first and see which objects carry the application image to the screen.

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

Now let's follow the Display path through X11, Xorg, Linux, and virtio-gpu. We will see how the result of Rendering becomes the desktop in semu's VM window.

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

This diagram shows the whole Display path.

In X11, applications act as X11 clients. They use the X11 protocol to send requests to another program. A request may create a window or update its contents. The clients also receive input events from that program.

X11 calls this program the X server. It stores display resources and handles requests from every client. Xorg is the X server in this example.

When the guest starts its graphical environment, Xorg first asks Linux for display data. It gets the resolution, display modes, and pixel formats.

Xorg uses this data to create an X Screen. The X Screen defines the desktop coordinates and the formats that can be used. Xorg also prepares a GBM desktop BO to store the desktop pixels.

Next, Xorg uses DRM/KMS to make the virtual display use this GBM desktop BO. DRM/KMS is the Linux kernel interface that manages display devices and scanout state.

In the virtio-gpu protocol, the BO maps to a virtio-gpu resource. The Linux `virtio_gpu` driver sends `SET_SCANOUT` to bind the virtual display output to this resource. This tells semu which desktop texture to show in the host window.

When the user starts `glxgears`, the application connects to Xorg and asks for an X11 Window.

Mesa then renders the application image. Xorg needs an X11 object that can point to this image. It also needs a way to place the image in the target X11 Window.

That image object is called a Pixmap. Xorg passes the X11 Window and the Pixmap to Present and glamor. They use the window position and visible area to copy the right pixels into the GBM desktop BO.

Xorg then sends the display update through DRM/KMS. The Linux `virtio_gpu` driver sends `RESOURCE_FLUSH`. semu can now show the updated desktop.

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

Xorg modesetting driver 會透過 libdrm 發出 DRM ioctls，請 Linux 查詢虛擬顯示裝置。 `virtio_gpu` driver 在裝置初始化時會建立並登記 KMS display objects、查詢 display modes 所需的 callbacks，以及支援的 pixel formats。 DRM core 收到 ioctl 後，會透過這些 objects 與 callbacks 取得虛擬輸出的狀態、display modes 與 pixel formats，再由 libdrm 將結果交回 Xorg

取得這些資料後，Xorg 便能使用取得的解析度、display modes 與 pixel formats，完成 X Screen 的顯示組態。 Applications 之後連上 Xorg 時，便能選擇這個 X Screen，並在它的座標範圍內建立 X11 Windows 了

英文譯文

Applications need a shared desktop coordinate space before they can create windows. Xorg must know its width, height, and pixel formats. X11 calls this set of display resources an X Screen.

An X Screen stores metadata for the desktop. This includes its coordinate space, depths, visuals, and Root Window. Xorg and the applications use this data to create windows with the same display setup.

semu provides one virtual display output. Xorg is also set up to create only one X Screen. So it creates X Screen 0, and the whole desktop is inside its coordinate space.

Xorg does two kinds of work when it creates this X Screen.

First, it creates the X Screen, the Root Window, and the Window tree. It also follows the X11 protocol rules for window position, stacking order, and visible area.

Second, it gets the display size, display modes, and pixel formats from Linux.

DIX, or `Device Independent X`, handles the first kind of work. It creates and manages the X Screen and X11 Window objects.

DDX, or `Device Dependent X`, handles the display device. In this example, DDX uses the modesetting display driver. This driver checks the Linux display device and gets the data that DIX needs.

The Xorg modesetting driver sends DRM ioctls through libdrm. These ioctls ask Linux about the virtual display device.

During device setup, the `virtio_gpu` driver creates and registers the KMS display objects. It also provides callbacks for mode queries and lists the supported pixel formats. When Xorg sends an ioctl, DRM core uses these objects and callbacks to get the output state, display modes, and pixel formats. The result returns through libdrm to Xorg.

Xorg now has the resolution, display modes, and pixel formats. It can finish setting up the X Screen. Later, applications can choose this X Screen and create X11 Windows inside it.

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

Xorg now has desktop metadata for the X Screen. This metadata includes its coordinate space, resolution, and pixel format.

Xorg still needs storage for all desktop pixels. So it creates a GBM desktop BO with the same resolution and pixel format.

Xorg asks Mesa's `libgbm` to create this BO. GBM gives programs one common way to create graphics buffers. It gives Xorg a BO that the DRM driver can manage.

Xorg uses a screen Pixmap to represent the pixel storage of the whole X Screen. This Pixmap points to the GBM desktop BO.

Linux must also know which buffer should feed the virtual display. The display device can then keep reading the full desktop from that buffer. In DRM, KMS sets up this display pipeline. KMS means Kernel Mode Setting.

Xorg first asks KMS to create a framebuffer object. The framebuffer points to the GBM desktop BO. It also stores the size, format, and pitch.

The primary plane selects this framebuffer. The CRTC stores the display mode and scanout state. The encoder sends the CRTC output to the connector. The connector is the virtual display endpoint that userspace can query.

After KMS connects these object states, it can use the GBM desktop BO as the scanout source.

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

After KMS selects the GBM desktop BO, the Linux `virtio_gpu` driver has to tell semu which resource each virtual output should use.

In the virtio-gpu protocol, the desktop BO has a `resource_id`. The virtual output has a `scanout_id`.

During Display setup, the driver sends `SET_SCANOUT`. This command binds the scanout to the virtio-gpu resource. semu saves the mapping. The selected virtual output can then keep using the resource for the GBM desktop BO.

Later, the contents of the desktop BO change. The Linux driver then sends `RESOURCE_FLUSH`. This command tells semu which rectangle in the resource has changed. semu uses the scanout mapping from before and shows the updated desktop host texture in the host window.

The display output and desktop storage are now ready. Applications can start creating windows on this desktop.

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

Now the user starts `glxgears`. As mentioned earlier, `glxgears` becomes another X11 client connected to Xorg. It needs a window in the X Screen from the earlier slides.

This window will hold metadata such as its position and size. So `glxgears` sends a `CreateWindow` request to Xorg through the X11 protocol.

Xorg receives the request and creates an X11 Window object on the server side. The object has an XID. The client and server use this XID to refer to the same X11 Window.

The object stores its parent, position, size, stacking order, and visible area. Xorg then adds it to the X Screen's Window tree.

Xorg now has the destination metadata for the gear window. It knows where the window is, how large it is, and which part is visible. To update this X11 Window, Xorg still needs the application buffer rendered by Mesa. It also needs a Pixmap that points to the gear pixels in that buffer.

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

The X11 Window gives Xorg the destination metadata for the application image. The Pixmap points to the source image that will go into that destination.

`glxgears` asks Mesa and VirGL to draw the gears into an application buffer. In Gallium, this buffer is a `pipe_resource`. It is also the OpenGL rendering target. It stores the complete gear image.

This application buffer and the GBM desktop BO are two separate pieces of storage. The application buffer stores the gear image. The GBM desktop BO stores the whole desktop.

Mesa exports the application buffer as a dma-buf file descriptor. Xorg gets this file descriptor through DRI3. DRI3 is an X11 extension for passing graphics buffers between a direct-rendering application and Xorg.

Xorg imports the file descriptor into its own process. It then creates a Pixmap that points to the same application image. The `pipe_resource` and the Pixmap are objects at different layers. But they point to the same source image from the Mesa and Xorg sides.

Now the X11 Window and Pixmap are ready. A Present request uses the Window XID as the destination and the Pixmap XID as the source. It says: put this application image into this window.

Xorg then uses Present and glamor. They use the window position and visible area to copy the right part of the Pixmap into the GBM desktop BO. The screen Pixmap points to this desktop BO.

At this point, the application buffer stores the full gear image. The separate GBM desktop BO stores the desktop made from all visible windows.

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

We have finished the short introduction to the Display path. Display takes an application image and places it at the right position on the desktop.

Now let's go back to the moment when `glxgears` has just started, before it draws the first frame. We will see how the application prepares its OpenGL state and its rendering target. Then we will follow Mesa and VirGL as they create the application image.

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

To draw with OpenGL inside an X11 Window, the application needs a link between OpenGL and X11. That link is GLX.

Before `glxgears` sends its first draw call, GLX selects a pixel format that X11 and OpenGL can both use. The application uses this format to create an X11 Window. It then creates a matching OpenGL context.

The OpenGL context stores the current API state and object bindings. The X11 Window is used as a GLX drawable. It tells OpenGL where to write the rendered image.

GLX binds the context and drawable to the current application thread. Later OpenGL operations can now find both the rendering state and the write target. They can create the first application image and pass it to the X11 Display path.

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

前一頁從 application 的角度整理了 GLX setup。 現在讓我們把其中「選出 pixel format 並建立 context」的內部準備展開，看看 GLX 如何為這個 X Screen 找到 Mesa VirGL driver

為了取得這個 X Screen 可用的 OpenGL formats，Mesa 的 GLX DRI3 backend 會先向 Xorg 取得 Linux DRM render node 的 file descriptor。 這個 file descriptor 指向與目前 X Screen 對應的 DRM 裝置

Mesa loader 會根據這個 DRM 裝置選擇並載入 `virtio_gpu_dri.so`。 這個 shared library 提供 Mesa VirGL DRI driver。 Driver 載入後會先建立 DRI screen，讓 Mesa 取得裝置能力與可用的 framebuffer configurations

完成這個 X Screen 的 GLX／DRI 初始化後，application 才能建立相容的 OpenGL context。 後續 application 將 context 設為 current 時，Mesa 會取得或建立對應的 DRI drawable，再把 context 與 drawable 綁到目前的 thread。 `glxgears` 的 OpenGL draw calls 接著便能進入 Mesa VirGL rendering path

英文譯文

The last slide showed GLX setup from the application's point of view. Now let's look inside the step that selects a pixel format and creates a context. This is where GLX finds the Mesa VirGL driver for the X Screen.

First, Mesa's GLX DRI3 backend asks Xorg for a file descriptor for the Linux DRM render node. This file descriptor points to the DRM device used by this X Screen.

The Mesa loader uses this device to select and load `virtio_gpu_dri.so`. This shared library provides the Mesa VirGL DRI driver. The driver first creates a DRI screen. Mesa can then read the device features and available framebuffer configurations.

After GLX and DRI finish setting up this X Screen, the application can create a matching OpenGL context. Later, when the application makes the context current, Mesa gets or creates the matching DRI drawable. It then binds the context and drawable to the current thread. The OpenGL draw calls from `glxgears` can now enter the Mesa VirGL rendering path.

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

現在讓我們來看 Mesa 是怎麼處理 OpenGL calls 的。 Mesa 需要保留 OpenGL 的 API semantics，同時把工作轉成 VirGL protocol 可以表達的 commands。 OpenGL frontend 會先解讀 API，State Tracker 再將它轉成 Gallium 定義的 state、resources 與 operations，最後透過 Gallium 的 callbacks 與資料結構進入 VirGL driver

在這個過程中，OpenGL work 會從 application 使用的 API 語意，逐步轉成 host renderer 能執行的命令。 Application 一開始只描述「我要畫什麼」，VirGL driver 最後則會產生 command stream，指出 host renderer 要用哪些 objects 執行哪些 operations

英文譯文

Now let's see how Mesa handles OpenGL calls. Mesa must keep the meaning of the OpenGL API. It also has to turn the work into commands that VirGL can carry. The OpenGL frontend reads the API calls. The State Tracker turns them into Gallium state, resources, and operations. Gallium defines the callbacks and data structures used to enter the VirGL driver.

At first, the application says what it wants to draw. As the work crosses these boundaries, it takes a lower-level form. At the end, the VirGL driver builds a command stream. This stream tells the host renderer which objects to use and what to do with them.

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

When `glxgears` makes an OpenGL call, the Mesa frontend first finds the current OpenGL context for that thread. It checks the arguments and the current object state using the OpenGL rules. It then updates the context or creates rendering work for the next layer.

For example, `glClearColor()` saves the clear color in the context. Later, `glClear()` only says which buffers to clear. The frontend reads the saved clear color and the current framebuffer from the context. A draw call also reads the current vertex data, shader program, textures, and rendering state.

If the application provides GLSL shader source code, Mesa parses it with the GLSL compiler. Mesa then turns it into NIR, a shared form for shaders.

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

After the frontend reads the OpenGL state, the work moves to the State Tracker. This layer turns OpenGL-specific state into a form shared by Mesa drivers. It compares the current state with the state from the last draw. It then updates only the parts that changed. These parts include blend, rasterizer, shader, sampler, and framebuffer state.

The State Tracker maps OpenGL textures, renderbuffers, and buffer objects to Gallium `pipe_resource` objects. When the application makes a draw call, the State Tracker builds a `pipe_draw_info`. It sends this draw information, the needed state, and the resource references to the driver through Gallium.

The driver no longer needs to understand the whole OpenGL object model. It only needs to understand Gallium state, resources, and operations. This lets the same OpenGL frontend work with drivers such as iris, radeonsi, and VirGL. If there is no hardware acceleration, Mesa can use softpipe or llvmpipe for software rendering.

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

Gallium 定義了 State Tracker 與 drivers 共用的 callbacks 與資料結構。 `pipe_screen` 提供裝置能力與跨 contexts 的 resource operations，`pipe_context` 提供設定 rendering state 與發出 draw 等 operations 的 callbacks，`pipe_resource` 則是用來描述 texture 或 buffer 的 resource object

State Tracker 會透過 `pipe_context` 等 Gallium interfaces 呼叫本例的 VirGL implementation。 VirGL driver 會為 Gallium context 與 resources 建立 guest-side objects，再把 state changes、draws、resource references 與 flush 編碼進 command buffer。 每個 context 與 resource 都會取得能跨越 guest／host 邊界的 ID

Gallium 在這裡提供了共用 interface，VirGL driver 則決定如何把這套 interface 轉成虛擬 GPU protocol。 因此，VirGL driver 的輸出是一串 renderer work，接下來要交給 Linux 與 semu 傳到 host

英文譯文

Gallium defines the callbacks and data structures shared by the State Tracker and Mesa drivers. `pipe_screen` provides device features and resource operations shared across contexts. `pipe_context` provides callbacks for setting rendering state and sending draw operations. `pipe_resource` is a resource object that describes a texture or buffer.

The State Tracker calls the VirGL implementation through Gallium interfaces such as `pipe_context`. The VirGL driver creates guest-side objects for Gallium contexts and resources. It then writes state changes, draws, resource references, and flush commands into a command buffer. Each context and resource gets an ID that can cross the guest-host boundary.

Gallium gives the State Tracker and the driver a common interface. The VirGL driver turns work received through this interface into the virtual GPU protocol. Its output is a stream of renderer commands. Linux and semu will carry this stream to the host.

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

Mesa can now turn OpenGL work into a VirGL command stream. Next, we will follow this stream through the guest kernel, semu, and virglrenderer. We will see how it crosses the VM boundary and reaches the host GPU. The host GPU then writes the application image.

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

Now let's go back to device setup during VM boot. To enable 3D, the guest and semu first use a virtio feature bit to agree on VirGL 3D. The guest then queries the capsets to learn which 3D features the host renderer supports.

After this check, the Linux `virtio_gpu` driver creates shared queues. The guest and semu use these queues to exchange virtio-gpu commands. The driver first asks for capset metadata: the ID, version, and size of each available capset.

Later, when Mesa loads the VirGL driver, it uses a DRM ioctl to ask the Linux `virtio_gpu` driver for the full capset. Mesa uses this data to decide which OpenGL versions and features it can offer to the application.

The same device setup also gets display output information. DRM/KMS uses this information to create the virtual display output we saw earlier. One `virtio-gpu` device provides data for both paths. VirGL capabilities are used by Rendering. Output state is used by Display.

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

Submission 會在 virtio-gpu request header 中攜帶 context ID，指出這批工作屬於哪個 renderer context。 VirGL command stream 則會以 resource handles 指出 textures、buffers 與 rendering target。 Host 收到後會找出對應的 renderer objects，再讓實體 GPU 執行工作

因此 VirGL 的 3D 路徑不是每一幀都把 guest framebuffer 複製到 host。 Guest 傳送的是「如何畫」以及「要操作哪些 objects」，host GPU 執行後才把結果寫進 application host texture

英文譯文

The earlier feature check tells Mesa which operations and resource formats the host renderer supports. When `glxgears` starts drawing, the VirGL driver uses that information to build a command stream. It encodes Gallium rendering state, draw calls, and resource references. The command stream then crosses the VM boundary. It tells the host which state to update, which draws to run, and which resources to read or write.

The virtio-gpu request header carries a context ID. This ID tells the host which renderer context owns the work. The VirGL command stream uses resource handles to name the textures, buffers, and rendering target. The host uses these IDs to find the matching renderer objects. It then sends the work to the physical GPU.

VirGL does not copy the guest framebuffer to the host for every frame. The guest sends commands that say how to draw and which objects to use. The pixels appear in the application host texture only after the host GPU runs those commands.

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

VirGL driver 產生 command stream 後，還需要一條 transport path 把它送到 host renderer。 Guest Mesa 會先透過 DRM ioctl 把 submission 交給 Linux `virtio_gpu` driver。 Kernel driver 再接著把工作封裝成 virtio-gpu request，放進 controlq

`controlq` 是 virtio-gpu 用來讓 guest driver 與虛擬裝置交換 requests 和 responses 的 virtqueue。 Linux `virtio_gpu` driver 將 `SUBMIT_3D` request 放入 `controlq` 後，semu 會從佇列取出這筆 request，解析其中的 header 與 payload，再把 payload 內的 VirGL command stream 交給 virglrenderer

virglrenderer 管理著 host-side contexts 與 resources，其會解碼並驗證 VirGL commands，再呼叫 host OpenGL。 Host graphics driver 與 GPU 會執行這些 calls，最後把 pixels 寫進對應的 host texture。 這讓我們可以把整體的路徑固定下來為：Mesa → DRM → virtio-gpu → semu → virglrenderer → host GPU

英文譯文

After the VirGL driver builds the command stream, it still needs a path to the host renderer. Guest Mesa sends the work to the Linux `virtio_gpu` driver through a DRM ioctl. The kernel driver wraps the work in a virtio-gpu request and puts it on `controlq`.

`controlq` is a shared virtqueue. The guest driver and the virtual device use it to exchange requests and responses. The Linux `virtio_gpu` driver puts a `SUBMIT_3D` request on this queue. semu takes the request from the queue and reads its header and payload. The payload contains the VirGL command stream, which semu sends to virglrenderer.

virglrenderer manages the contexts and resources on the host. It reads and checks the VirGL commands, then makes host OpenGL calls. The host graphics driver and GPU run those calls. The GPU writes the pixels into the matching host texture. So the full path is: Mesa, DRM, virtio-gpu, semu, virglrenderer, and the host GPU.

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

Linux driver 會把 `ctx_id` 送給 semu，semu 再要求 virglrenderer 建立對應的 renderer context。 Gallium `pipe_resource` 也會沿著 Mesa 與 Linux DRM 取得 protocol-visible resource handle，virglrenderer 再把它對應到自己的 host texture 或 buffer

後續 `SUBMIT_3D` 的 header 會攜帶 `ctx_id`，payload 則保存 VirGL command bytes，裡面的 operations 以 renderer resource handles 引用 images 與 buffers。 Display path 的 GBM desktop BO 也會對應到自己的 virtio-gpu resource handle，並與 application color buffer 保持分離

英文譯文

The commands carry only IDs that are visible in the protocol. So the guest and host need a fixed way to match their objects.

Inside the `glxgears` process, the OpenGL context, State Tracker context, and Gallium `pipe_context` are Mesa objects. After the loader opens the DRM render node, the Linux `virtio_gpu` driver creates a `ctx_id` for that DRM file. This ID represents the renderer context in the virtio-gpu protocol.

The Linux driver sends the `ctx_id` to semu. semu then asks virglrenderer to create the matching renderer context. A Gallium `pipe_resource` also gets a protocol-visible resource handle through Mesa and Linux DRM. virglrenderer maps this handle to a host texture or buffer.

Each later `SUBMIT_3D` header carries the `ctx_id`. Its payload contains VirGL command bytes. The operations inside use resource handles to refer to images and buffers. The GBM desktop BO on the Display path has its own virtio-gpu resource handle. It remains separate from the application color buffer.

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

`flush_drawable()` 回傳後，loader 隨即會呼叫 `xcb_present_pixmap()`，用 X11 Window XID 與 Pixmap XID 告訴 Xorg 新的視窗內容。 本例將 Present wait fence 設為 `None`，idle fence 則用來回報 X server 何時不再使用該 Pixmap

至此，兩條路徑會同時向前推進：橘色的 Rendering branch 會穿過 DRM 與 virtio-gpu，藍色的 Present branch 則由 Xorg 接手

英文譯文

After the context and resources are ready, the VirGL driver starts building a command buffer. It writes Gallium state changes, draw commands, and resource handles into this buffer. Mesa can collect these commands for a while. When it is time to hand the drawable to Xorg, Mesa groups them into one submission.

After the application finishes a frame and calls `glXSwapBuffers()`, the DRI loader first runs `flush_drawable()`. This sends any VirGL commands still waiting in Mesa through the `EXECBUFFER` ioctl. This starts the Rendering submission. The host GPU can then continue the work in the background.

After `flush_drawable()` returns, the loader calls `xcb_present_pixmap()`. It sends an X11 Window XID and a Pixmap XID to Xorg. These IDs tell Xorg that the Window has new content.

In our example, the Present wait fence is set to `None`. The idle fence later tells the application when the X server has stopped using the Pixmap.

At this point, both paths move forward. The orange Rendering path goes through DRM and virtio-gpu. Xorg handles the blue Present path.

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

DRM core 會把 request 分派給 Linux `virtio_gpu` driver。 Driver 會從這條 DRM file 的 private state 取得 `ctx_id`，檢查並鎖定 BO handles，處理 submission dependencies，再把 `ctx_id` 與 command bytes 包進 `VIRTIO_GPU_CMD_SUBMIT_3D`

最後，Linux driver 會將 request descriptors 放進 controlq 並通知 semu。 到這個階段時，OpenGL work 就已經從 Mesa 的 userspace objects 變成 virtio-gpu protocol request 了，因此 VM boundary 另一端可以開始處理同一筆 submission 了

英文譯文

Once Mesa has prepared a submission, it must cross from userspace into the kernel. Mesa calls the `EXECBUFFER` ioctl on the DRM render node. It passes the command buffer, GEM BO handles, and synchronization arguments.

The Linux kernel handles this submission first. The host renderer handles it later. Both sides must know which resources the submission uses.

Inside the command stream, renderer resource handles tell virglrenderer which textures and buffers each VirGL operation will use. On the Linux side, DRM's GEM layer manages buffer objects. `EXECBUFFER` also carries a list of GEM BO handles. This list lets the kernel find the guest buffers used by the submission.

DRM core sends the request to the Linux `virtio_gpu` driver. The driver gets the `ctx_id` from the private state of this DRM file. It checks and locks the BO handles, handles submission dependencies, and packs the `ctx_id` and command bytes into `VIRTIO_GPU_CMD_SUBMIT_3D`.

Finally, the Linux driver puts the request descriptors into `controlq` and notifies semu. At this point, the OpenGL work has become a virtio-gpu protocol request. semu can now process the same submission on the other side of the VM boundary.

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

GPU 執行完成時，齒輪 pixels 會位於 application resource 對應的 host texture

現在回到第一個問題，問題的敘述是：「OpenGL operations 經過哪些元件，又在哪一端變成 pixels？」現在我們知道答案了，這批 work 會依序經過 Mesa、Linux `virtio_gpu` driver、semu 與 virglrenderer，最後由 host GPU 產生 3D pixels。 結果會保存在 host renderer 管理的 application image 中

英文譯文

When semu takes a `SUBMIT_3D` request from `controlq`, it copies the command payload. It puts the payload into the request queue used by the thread that owns the renderer. semu then calls `virgl_renderer_submit_cmd()` with the command bytes and the `ctx_id`. This passes the protocol request to virglrenderer.

virglrenderer uses the `ctx_id` to find the renderer context. It decodes and checks the command stream. It then uses the resource handles to find the host textures and buffers. Each rendering state change and draw becomes a set of host OpenGL calls. The physical GPU driver and GPU execute these calls.

When the GPU finishes, the gear pixels are in the host texture mapped to the application resource.

Now we can return to the first question: Which parts do the OpenGL operations pass through, and where do they become pixels?

The work passes through Mesa, the Linux `virtio_gpu` driver, semu, and virglrenderer. The host GPU creates the 3D pixels. The resulting application image stays under the host renderer's management.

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

Linux `virtio_gpu` driver 在送出 submission 以前，會先配置一個 `dma_fence` 與對應的 guest fence ID，再把這個 ID 放進 virtio-gpu request。 這讓 guest 能在 host 非同步執行 work 時，追蹤這筆 submission 是否已經完成

semu 收到帶有 fence ID 的 request 後，會保存 guest fence ID 與 renderer local fence ID 的對應關係，再請 virglrenderer 為這筆已提交的 host work 建立 fence。 Host 工作完成後，virglrenderer callback 會把 local fence ID 交還 semu。 semu 還原 guest fence ID，並透過 controlq response 通知 Linux driver。 Kernel 接著 signal 對應的 `dma_fence`，讓依賴這筆 Rendering submission 的 guest work 可以繼續

這條 virtio-gpu fence 路徑會通知 guest：先前提交、用來更新 application image 的 VirGL commands 已經執行完成。 Present idle fence 追蹤的是另一個事件。 當 X server 不再使用該 Pixmap 時，Xorg 會觸發 idle fence，讓 application 知道這個 buffer 可以再次使用

在實際執行過程中，`glXSwapBuffers()` 會在 flush application rendering 後立刻把 Present request 送給 Xorg，不會等待這條 fence completion path 完成。 我們剛才先沿著 Rendering branch 追到 completion，下一頁再回到已經送出的 Present request，看看 Xorg 如何將 application image 放進桌面

英文譯文

Before the Linux `virtio_gpu` driver sends the submission, it creates a `dma_fence` and a guest fence ID. It puts this ID in the virtio-gpu request. The host can run the work in the background, while the guest uses this fence to track its completion.

When semu receives the request, it maps the guest fence ID to a local fence ID used by the renderer. It then asks virglrenderer to create a fence for the submitted host work.

When the host work finishes, a virglrenderer callback passes the local fence ID back to semu. semu looks up the guest fence ID and sends it to the Linux driver in a `controlq` response. The kernel then signals the matching `dma_fence`. Guest work that depends on this Rendering submission can now continue.

This virtio-gpu fence tells the guest that the VirGL commands used to update the application image are complete.

The Present idle fence tracks a different event. Xorg signals it when the X server stops using the Pixmap. The application then knows that it can use the buffer again.

During normal execution, `glXSwapBuffers()` sends the Present request to Xorg right after it flushes the application rendering. It does not wait for this fence path to finish. We followed the Rendering branch to completion first. On the next slide, we return to the Present request that has already been sent, and follow how Xorg places the application image on the desktop.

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

第一筆 Rendering submission 已經完成，現在讓我們回到 `glXSwapBuffers()` 同時送出的 Present request。 這筆 request 會帶著 X11 Window XID 與 Pixmap XID 抵達 Xorg，讓 Present extension 能把 application image 對到桌面上的 `glxgears` X11 Window

本例的 `glxgears` 是桌面中的一般 X11 Window，無法直接把 application buffer 設成整個螢幕的 scanout。 Xorg Present 因此選擇 copy path。 Xorg 行程中的 glamor 會使用自己的 Mesa／VirGL context，發出第二筆 Rendering submission，把 application Pixmap 的可見區域寫入 screen Pixmap 引用的 GBM desktop BO

這筆 copy submission 以 GBM desktop BO 對應的 VirGL resource 為 rendering target，而 GBM desktop BO 會繼續作為 scanout storage。 Application image 與 desktop image 透過 Present copy 交接，後續的 `RESOURCE_FLUSH` 再沿用 `SET_SCANOUT` 綁定，把 desktop host texture 發布到 host 視窗

現在回到第二個問題，問題的敘述是：「application 的影像如何成為桌面的一部分，再出現在 semu 的 VM 視窗裡？」現在我們知道答案了，Xorg 會透過 Present 與 glamor 將 application image 的可見區域寫進 GBM desktop BO，Linux `virtio_gpu` driver 再送出 `RESOURCE_FLUSH`，讓 semu 把更新後的 desktop host texture 發布到 VM 視窗

英文譯文

The first Rendering submission is complete. Now we can return to the Present request that `glXSwapBuffers()` also sent.

This request reaches Xorg with an X11 Window XID and a Pixmap XID. The Present extension uses these IDs to match the application image with the `glxgears` X11 Window on the desktop.

In our example, `glxgears` is a normal X11 Window inside the desktop. Its application buffer cannot be used as the scanout buffer for the whole screen. Xorg Present therefore uses the copy path.

glamor runs inside Xorg and uses its own Mesa and VirGL context. It sends a second Rendering submission. This submission copies the visible part of the application Pixmap into the GBM desktop BO used by the screen Pixmap.

The VirGL resource for this GBM desktop BO is the rendering target for the copy. The GBM desktop BO remains the scanout storage. The Present copy transfers the application image into the desktop image. Later, `RESOURCE_FLUSH` uses the existing `SET_SCANOUT` binding to publish the desktop host texture to the host window.

Now we can return to the second question: How does the application image become part of the desktop? How does it then appear in semu's VM window?

Xorg uses Present and glamor to copy the visible part of the application image into the GBM desktop BO. The Linux `virtio_gpu` driver then sends `RESOURCE_FLUSH`. semu uses it to publish the updated desktop host texture to the VM window.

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

最後把整條路徑放回同一張圖。 紅色線條表示裝置初始化，起點是 semu 公布 `VIRTIO_GPU_F_VIRGL`。 Linux 接著完成 feature negotiation、建立 queues、設定 `DRIVER_OK`，並取得 capset metadata 與 display info。 Rendering 會根據 capset 決定可用的 3D capabilities，Display 則用 display info 建立虛擬輸出

藍色線條表示 Display path。 Xorg 先透過 GBM／DRM 配置 GBM desktop BO，再讓 screen Pixmap 引用這份 desktop storage。 Xorg 接著透過 DRM／KMS 建立引用這份 BO 的 framebuffer，並將它綁定成 scanout

這份 BO 在 virtio-gpu protocol 中會對應到一個 virtio-gpu resource。 `SET_SCANOUT` 讓 semu 保存 `scanout_id → resource_id`，每次 GBM desktop BO 的內容更新後，`RESOURCE_FLUSH` 便會沿用這組綁定，把 desktop host texture 發布到 semu host window

橘色線條表示 Rendering path，起點是 `glxgears` 發出 OpenGL work。 Mesa frontend 與 State Tracker 會處理這批工作，再透過 Gallium 定義的 interface 進入 VirGL driver。 Command stream 由 `EXECBUFFER` 進入 Linux，並透過 `SUBMIT_3D` 送到 semu 與 virglrenderer。 Host GPU 最後將結果寫進 application host texture

青色虛線表示 virtio-gpu fence completion。 Host work 完成後，completion 會沿著這條虛線回到 Linux，通知 guest 先前提交、用來更新 application image 的 VirGL commands 已經執行完成

`glXSwapBuffers()` 將 Rendering 與 Display 兩條路徑接在一起了。 它先提交了用來產生 application image 的 Rendering work，再送出 Present request

Xorg／glamor 接著會用另一筆 Mesa／VirGL submission，把 application Pixmap 的可見區域寫進 GBM desktop BO，最後由 `RESOURCE_FLUSH` 發布到 host 視窗

到這邊我們就把所有的流程都看完了，在 VM 裡看似普通的一個齒輪視窗，是 Mesa、Xorg、DRM、virtio-gpu、semu、virglrenderer 與 host GPU 共同完成的結果

英文譯文

Finally, let's put the whole path back into one diagram.

The red lines show device initialization. They start when semu announces support for `VIRTIO_GPU_F_VIRGL`. Linux then finishes feature negotiation, creates the queues, sets `DRIVER_OK`, and gets the capset metadata and display information. Rendering uses the capset to learn which 3D capabilities are available. Display uses the display information to create the virtual output.

The blue lines show the Display path. Xorg first allocates the GBM desktop BO through GBM and DRM. The screen Pixmap points to this desktop storage. Xorg then asks DRM/KMS to create a framebuffer that uses the BO and bind it for scanout.

The BO has a matching virtio-gpu resource. `SET_SCANOUT` tells semu to save the `scanout_id → resource_id` mapping. Each time the GBM desktop BO changes, `RESOURCE_FLUSH` uses this mapping. It publishes the desktop host texture to the semu host window.

The orange lines show the Rendering path. They start when `glxgears` sends OpenGL work. The Mesa frontend and State Tracker handle this work. Gallium defines the interface used to enter the VirGL driver. `EXECBUFFER` sends the command stream into Linux. `SUBMIT_3D` then sends it to semu and virglrenderer. The host GPU writes the result into the application host texture.

The teal dashed line shows virtio-gpu fence completion. When the host work is done, a completion signal travels back to Linux along this line. It tells the guest that the VirGL commands used to update the application image are complete.

`glXSwapBuffers()` connects the Rendering and Display paths. It first submits the Rendering work that creates the application image. It then sends the Present request.

Xorg and glamor send one more Mesa and VirGL submission. This submission copies the visible part of the application Pixmap into the GBM desktop BO. Finally, `RESOURCE_FLUSH` publishes the desktop to the host window.

This completes the full flow. A simple gear window inside the VM needs many parts to work together. These parts are Mesa, Xorg, DRM, virtio-gpu, semu, virglrenderer, and the host GPU.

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

That is all for today. Thank you. I am happy to take your questions.
