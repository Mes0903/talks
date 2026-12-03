## 01｜Tracing an OpenGL Frame

[![Tracing an OpenGL Frame](assets/tracing-frame/01.png)](assets/tracing-frame/01.excalidraw)

大家好，我是 Cheng Yung Tse，你可以叫我 Mes。 今天這是一場面向初學者的 talk，我想藉由追蹤一個 OpenGL 的畫面，讓大家能對現在 Unified HMI 裡面各個元件的協作模式有個初步的理解


## 02｜為什麼車內需要 Unified HMI？

[![使用 Unified HMI 前後的車內顯示系統](assets/tracing-frame/02.png)](assets/tracing-frame/02.excalidraw)

現在讓我們先從 Unified HMI 是什麼開始。 在介紹架構之前，我想先借用 murakami kenta さん 的示意圖來說明，為什麼汽車產業會需要這樣的框架。

近年來，車內顯示器的數量一直在增加。 傳統的類比裝置，逐漸由數位顯示器取代，例如數位儀表、資訊娛樂系統，還有抬頭顯示器。 因此，跨多個顯示器彈性配置應用程式的需求，也愈來愈大。

例如，我們希望導航可以跨越多個螢幕，或者讓一個應用程式只佔顯示器的一部分。 然而，如果我們沿用既有 framework 來嘗試提供這種彈性，就會需要針對每一種系統組態去做客製化與協調

硬體與作業系統組態存在許多差異，例如使用多少顆 SoC、哪個螢幕連到哪顆 SoC，以及其上執行哪種作業系統等。 這些又會依車輛等級與車型而變，如此一來便會大幅提高開發時間與成本，因此我們需要一套不受複雜組態限制、能跨不同車輛等級與車型使用的 software-defined display framework，這就是 Unified HMI


## 03｜Unified HMI：DDFW 安排執行與布局，RVGPU 傳送圖形工作

[![Unified HMI：DDFW 安排執行與布局，RVGPU 傳送圖形工作](assets/tracing-frame/03.png)](assets/tracing-frame/03.excalidraw)

這是 Unified HMI 的整體架構。 左邊的 sender 會執行 App，右邊的 receiver 會使用當地 GPU 執行圖形工作，再把結果送到接收端連接的螢幕。 圖中的一個節點，可以是實體裝置，也可以是一台 VM。

Unified HMI 由兩個主要元件合作。 第一個是 RVGPU，也就是遠端 VirtIO-GPU，負責沿著綠色路徑，把圖形工作送到接收端執行。 第二個是 DDFW，也就是分散式顯示框架，負責沿著青色控制路徑，安排程式在哪裡執行，以及畫面如何布局。

先看 DDFW，它有 master 和 worker 兩個角色。 Master 負責保存整體的節點、App 和布局設定，worker 則會依照 master 的要求在各節點啟停程式，接收端的 worker 還會把布局交給負責合成畫面的 rvgpu-renderer。 DDFW 會把多張螢幕放進同一個座標空間，稱為 virtual screen，再用這個空間裡的位置與大小安排 App。

接著看傳送端。 App 會用 OpenGL 畫出視窗內容，再透過 Wayland 協定，把影像與視窗狀態提交給 rvgpu-wlproxy。 它是 App 連線的 Wayland server，之後我們會簡稱為 wlproxy。 wlproxy 會讀取 App 的影像，再用自己的 OpenGL 工作，把內容畫進自己的合成輸出。

App 和 wlproxy 都使用 Mesa 這套 OpenGL 實作，由 Mesa 把繪圖要求整理成命令，再交給 Linux 的 virtio-gpu 驅動程式。 這個驅動程式會負責把工作包成虛擬 GPU 的裝置請求。

傳送端的虛擬 GPU 裝置由 virtio-loopback 提供，它讓核心裡的驅動程式，能把請求交給使用者空間的 rvgpu-proxy。 Proxy 再負責把 GPU 命令與相關資源資料，透過網路送到接收端。

接收端執行的是 rvgpu-renderer。 它會透過 virglrenderer 函式庫，把收到的命令交給當地的 OpenGL 實作與 GPU 執行，產生 App 的影像和 wlproxy 的合成輸出。 Renderer 會再依照 DDFW 的布局，合成各路 wlproxy 的輸出，交給當地 Wayland 顯示系統。 圖中的兩個接收端，就各自顯示了同一個 App 對應的部分。

這些程式由 DDFW 協調啟動。 Master 會先通知各節點的 worker，去準備接收端的 renderer，以及傳送端的 proxy 和 wlproxy。 等虛擬 GPU 裝置和連線準備好，傳送端的 worker 會再啟動 App，指定它要連線的 wlproxy socket，以及要使用的 Mesa 驅動。 App 使用的函式庫會讀取這些設定，讓 App 能沿用原本的 API，接進這條遠端圖形路徑。

接下來，讓我們先來認識 App 與視窗系統如何合作，再來看 OpenGL 如何產生這些影像。


## 04｜Wayland：讓 App、視窗管理、合成與輸入一起工作

[![Wayland：讓 App、視窗管理、合成與輸入一起工作](assets/tracing-frame/04.png)](assets/tracing-frame/04.excalidraw)

現在讓我們來介紹一下各個基礎單元的目的，首先是 Window system，window system 是 graphical user interface（GUI）的基礎元件，負責管理應用程式如何顯示在螢幕上，這件事主要涉及兩個元件：

- 第一是 window manager，透過布局控制功能決定應用要放在哪裡、如何排列
- 第二是 compositor，依 window manager 提供的布局，合成各個 application surfaces

而 Wayland 是 App 與視窗系統溝通的協定。 視窗系統中負責接收並處理 Wayland 請求、向 App 回傳事件的服務端，則稱為 Wayland server， App 會透過 Wayland 協定來向 wayland server 提交視窗內容與請求，server 收到後便會去負責安排視窗、分派輸入，以及合成最後的畫面。

上圖左邊的 App 是 client，它產生視窗內容，提出視窗需求，也接收使用者的輸入。 中間的 server 依照自己的視窗管理政策，決定布局、堆疊和焦點，再由 compositor 把各個 App 的內容合成起來，送到右邊的顯示輸出。

而如前面提到的，這次 App 連線的 Wayland server 是 rvgpu-wlproxy，後面我們會把它簡稱為 wlproxy。


## 05｜Wayland 更新內容：wl_buffer、wl_surface 與提交

[![Wayland 更新內容：wl_buffer、wl_surface 與提交](assets/tracing-frame/05.png)](assets/tracing-frame/05.excalidraw)

假設 App 要在視窗裡顯示一個紅色方塊，它會先準備一塊 buffer，用來保存這次要顯示的影像，再利用 OpenGL 把方塊的像素畫進去。

畫好內容後，App 還需要告訴 Wayland server，這份影像要用在哪個視窗。 App 會透過先前為這個視窗建立的 surface，指定要採用這份 buffer，再提交這次更新。 App 之後重畫內容時，仍然會使用同一個 surface，因此只要換成新畫好的 buffer 再提交，就能更新這個視窗。

Server 收到這次提交後，會把畫有紅色方塊的 buffer 記到對應 surface 的狀態裡。 圖中的藍色條紋 App 也會提交自己的影像，之後 compositor 會依照兩個視窗的位置、大小與前後順序，把紅色方塊和藍色條紋畫進同一份輸出，再交給顯示系統送到螢幕上。


## 06｜Mesa 與 RVGPU：從 OpenGL 到接收端 GPU

[![Mesa 與 RVGPU：從 OpenGL 到接收端 GPU](assets/tracing-frame/06.png)](assets/tracing-frame/06.excalidraw)

App 要在 buffer 裡填入像素，會使用 OpenGL 這類繪圖 API，指定幾何、顏色、影像與繪圖狀態，再提出繪圖要求。 Mesa 是 OpenGL 的一套實作，App 會載入它提供的函式庫，由 Mesa 解讀這些呼叫，準備後續的繪圖工作。

先看圖左邊的 Mesa。 為了支援不同 GPU，Mesa 在處理 OpenGL 的程式與下層 driver 之間，定義了一套共用介面，叫做 Gallium pipe interface。 上層會把工作整理成共用的狀態、資源與操作，下層的 driver 再透過這套介面接收工作。

在我們的環境中，下層接的是 Mesa 的 VirGL driver。 它負責把狀態變更、繪圖操作和資源參照，編碼成 VirGL 命令，累積在命令緩衝區裡，準備成批送出。 App 和 wlproxy 都會使用這套 Mesa 實作，把各自的繪圖工作編成命令。


## 07｜VirtIO-GPU：驅動程式與裝置後端的共同介面

[![VirtIO-GPU 的驅動程式與裝置後端](assets/tracing-frame/07.png)](assets/tracing-frame/07.excalidraw)

Mesa 編好 VirGL 命令後，還需要透過 Linux 的 virtio-gpu 驅動程式，把工作交給虛擬 GPU。 驅動程式與裝置之間使用的共同介面，就是 VirtIO-GPU。 它屬於 VirtIO 這組虛擬裝置規格，定義了建立影像資源、提交繪圖工作，以及設定顯示輸出等操作。

驅動程式會把這些要求包成 VirtIO-GPU 裝置請求，再放進 virtqueue。 Mesa 編好的 VirGL 命令，會作為繪圖提交請求的內容送出。 Virtqueue 是驅動程式與裝置後端交接請求和處理結果的佇列，用來讓後端取得工作、處理並回覆。

裝置後端指的是實作這台虛擬 GPU 的那一端。 一般的 QEMU 虛擬機器會由主機上的 QEMU 提供後端，在主機上處理虛擬機器送出的裝置請求。

Unified HMI 則由 virtio-loopback 在傳送端建立虛擬裝置，將同一套 Linux 驅動程式送來的請求，交給 rvgpu-proxy，再由 proxy 透過網路轉送到接收端的 rvgpu-renderer。

Renderer 收到繪圖提交請求時，會取出其中的 VirGL 命令，交給 virglrenderer 解讀，再由當地的 OpenGL 實作與 GPU 執行，更新對應的影像資源。 至於這些繪圖工作要讀取哪些資料、更新哪份影像，則由 App 的 OpenGL 設定來決定。


## 08｜OpenGL 工作：依照狀態，讀取資源並寫入目的影像

[![OpenGL 工作：依照狀態，讀取資源並寫入目的影像](assets/tracing-frame/08.png)](assets/tracing-frame/08.excalidraw)

在 OpenGL 中，繪圖所需的 GL 狀態會由 GL Context 來保存，例如目前使用的 shader program、綁定的 texture，以及繪圖目標 framebuffer。 App 會透過 GL 呼叫來設定這些項目，讓後面的繪圖呼叫沿用這組設定。

等 App 發出 draw call，Mesa 就會從目前的 context 讀取這些設定，再依照選好的 shader program、來源 texture 與目標 framebuffer，準備繪圖命令。 例如要把一張影像畫到目標時，GPU 會執行選好的 shader program，讓 shader 取樣來源 texture 並計算輸出，再透過繪圖管線把結果寫進 framebuffer 所連結的目的影像

除了 App 以外，compositor 本身也會使用 OpenGL 來合成畫面。 App 透過 Wayland 提交 buffer 與 surface 狀態後，compositor 會把影像接成自己可以使用的 GL texture，再透過 GL 選定這份來源，讓目前的 context 記住要使用哪個 texture。 因此，Context 負責記住目前選用哪個 texture，像素則保存在 texture 所參照的影像資源裡。

接著，compositor 會發出 draw call，此時它使用的 Mesa 會從 context 讀取 shader program、texture 與 framebuffer 的綁定，以及混合設定，準備繪圖命令。 GPU 執行這些命令，將各個視窗的影像畫進合成目標 buffer

這些像素運算也能由 CPU 完成，例如你想要把一個視窗半透明地填到螢幕上，那你可以用 CPU 把原本的像素都讀出來，然後再與你目標 buffer 裡的像素去做混合。 但在有 GPU 的情況下，這些動作交給 GPU 會比較快，而通常我們都會藉由像是 OpenGL 這類的 Graphic API 來將工作交給 GPU


## 09｜App、OpenGL 與 Wayland 如何合作

[![App、OpenGL 與 Wayland 如何合作](assets/tracing-frame/09.png)](assets/tracing-frame/09.excalidraw)

現在讓我們用一個地圖 App 和一個媒體 App，把 OpenGL 與 Wayland 的合作串起來。 兩個 App 各自產生視窗內容，視窗系統再把這兩份內容放到同一個螢幕上。

我們可以把這些工作分成兩類。 第一類是產生影像，例如地圖 App 畫出道路和地標，媒體 App 畫出按鈕和播放資訊。 兩個 App 會各自透過 OpenGL 提出繪圖要求，再由 Mesa 準備 GPU 工作，把結果寫進各自的 buffer。 我們把這類產生像素的工作稱為 rendering，也就是算繪。

第二類是把影像呈現在螢幕上，例如讓地圖鋪在背景、媒體視窗放在右上角。 視窗系統會決定兩個視窗的位置與大小，再合成內容並送到螢幕。 我們把這類工作稱為 display，也就是顯示。 其中，compositor 把各個 App 的影像畫進合成畫面時，也會進行算繪。

App 要交出這次更新時，會透過 EGL 做一次 swap，請 Mesa 的 Wayland 實作提交影像資源的描述，並指定視窗要採用這份影像。 Server 收到後，就能知道地圖視窗和媒體視窗各自要顯示哪份內容。

接著，compositor 會把這兩份影像作為來源 texture，用自己的 GL context 發出合成工作。 GPU 會依照視窗布局，將地圖畫在背景，再把媒體介面畫在右上角，寫進同一份輸出 buffer。 等到顯示系統把這份合成結果送到螢幕，使用者就能同時看到兩個 App 了

在 Unified HMI 中，App 和 wlproxy 的繪圖工作會交給接收端 GPU 執行，我們接著來看它們如何交接影像。


## 10｜App、wlproxy 與接收端如何合作

[![App、wlproxy 與接收端如何合作](assets/tracing-frame/10.png)](assets/tracing-frame/10.excalidraw)

現在回到 Unified HMI，把這套系統的繪圖工作分成三個階段來看。 第一，App 畫出自己的視窗影像。 第二，wlproxy 讀取 App 的影像，產生自己的合成輸出。 第三，rvgpu-renderer 在接收端依照 DDFW 的布局，合成當地要顯示的畫面。 每個階段都有自己的 GL context，而前一個階段產生的影像，就是後一個階段要讀取的來源。

App 和 wlproxy 都在傳送端發出 GL 工作，經過紫色與綠色的 RVGPU 路徑，將其交給接收端 GPU 執行。 因此 App 的來源影像和 wlproxy 的合成輸出，都會由接收端的 GPU 更新。

第一次影像交接，是圖左邊的藍色 Wayland 箭頭。 App 提交這次畫面時，會把影像的參照與視窗狀態交給 wlproxy。 wlproxy 匯入後，就能以這份影像為來源，發出自己的合成工作。

第二次影像交接，是把 wlproxy 的合成輸出交給接收端的合成程式。 wlproxy 會透過虛擬顯示設定，指定這一路要採用哪份影像。 接收端負責這一路連線的繪圖 worker，再把選定的影像交給共用的合成程式。 這個程式依照最下面青色路徑送來的 DDFW 布局，把各路影像畫進同一份輸出。

這份輸出會成為接收端合成程式自己的視窗內容，再沿著右側的藍色箭頭，交給當地的 Wayland 合成器，完成當地的合成與顯示


## 11｜Demo 錄影：跨螢幕顯示

[![Demo 錄影：跨螢幕顯示](assets/demo/four-vm-demo-poster.jpg)](assets/demo/four-vm-demo.mp4)

接下來，我們會用四台 VM 跑出這套架構，先來看一下這段 Demo 錄影

上排兩個 QEMU 視窗是 VM3 和 VM4 的顯示輸出，中排是這兩台接收端的 renderer 終端機，下排則是 VM1 和 VM2 的 App 終端機。 錄影裡可以看到兩個 App 跨過了螢幕分界。


## 12｜Demo 架構：四台 VM、兩張螢幕與主機 GPU

[![Demo 架構：四台 VM、兩張螢幕與主機 GPU](assets/tracing-frame/12.png)](assets/tracing-frame/12.excalidraw)

錄影中的四台 VM 都由同一台主機上的 QEMU 執行。 VM1 執行 App A 和 DDFW master，VM2 執行 App B。 兩個 App 各有自己的 wlproxy、loopback 虛擬 GPU 裝置與 proxy，兩路 proxy 都會把圖形工作送到 VM3 和 VM4，讓兩台接收端取得相同的兩路來源。

VM3 和 VM4 會各自執行 rvgpu-renderer，每台接收端各有兩個繪圖 worker，分別處理兩個 App 的連線，再把各路輸出交給接收端共用的合成程式。 合成程式會按照 DDFW 的布局安排影像，交給當地的 Wayland 合成器顯示。 兩張螢幕左右拼成一張 virtual screen，由 VM3 顯示左側、VM4 顯示右側，因此 App 跨過分界時，兩個接收端就會各自顯示它的一部分。

這兩台接收端也是 VM，所以它們要使用主機 GPU，還需要經過 QEMU 提供的虛擬 GPU。 傳送端的 VirGL 命令到達接收端後，會先由 RVGPU 使用的 virglrenderer 轉成 GL 工作，再經過 VM 內的 Mesa，交給 QEMU 提供的 VirtIO-GPU GL 裝置。 主機上的 QEMU 接著會使用自己的 virglrenderer 處理這批命令，最後交給實體 GPU 執行。 接收端合成程式發出的 GL 工作，也會經過這條路徑。

DDFW master 會在 VM1 保存整體布局，各台 VM 的 DDFW worker 則依照它的要求啟動程式或更新布局。 接下來我們會配合錄影裡的四個終端機，沿著一次 App 更新，來看整個流程


## 13｜步驟 1｜App 用自己的 context 更新影像

[![步驟 1｜App 用自己的 context 更新影像](assets/tracing-frame/13.png)](assets/tracing-frame/13.excalidraw)

我們從 App 要改一塊顏色開始追。 在發出 GL 工作之前，App 會先透過 EGL 準備 GL context 和視窗的繪圖 buffer，再選定目前使用的 context 與繪圖目標。

在這套遠端繪圖環境裡，Mesa 準備 buffer 時，會透過虛擬 GPU 的路徑，要求接收端建立對應的影像資源。 傳送端會保留本機的 buffer 物件，接收端則準備供 GPU 儲存與更新像素的資源。 Mesa 和接收端會藉由資源編號，對應到這份影像。 所以 App 在傳送端選好繪圖 buffer 後，後面的命令就能指定接收端要更新哪份影像了。

有了繪圖目標，App 便能開始更新內容了。 在這個例子裡，App 會先啟用 GL 的矩形裁切，指定要更新的範圍，再設定清除時使用的顏色，最後要求 GL 清除顏色 buffer，用選好的顏色更新範圍內的像素。 App 行程裡的 Mesa，會把這些 GL 工作轉成虛擬 GPU 能接收的命令。


## 14｜步驟 2｜Mesa 將 GL 工作編成 VirGL 命令

[![步驟 2｜Mesa 將 GL 工作編成 VirGL 命令](assets/tracing-frame/14.png)](assets/tracing-frame/14.excalidraw)

Mesa 收到剛才的 GL 呼叫後，會先檢查參數和目前的 GL 狀態，再依照顏色、裁切範圍，以及 framebuffer 連接的影像，把這次更新轉成 Gallium 介面上的操作。 如前所述，Gallium 是 Mesa 內部提供給驅動程式的繪圖介面，VirGL 驅動程式會透過這個介面來接續後面的工作

以剛才的局部清除為例，Mesa 會把這次更新轉成繪製矩形的工作，透過 Gallium 交給 VirGL 驅動程式。 驅動程式便將這次繪圖會用到的 shader、狀態和繪圖命令，依照 VirGL 格式寫進命令緩衝區，讓接收端能依照這些命令執行同樣的更新。

當 Mesa 要提交這批工作時，會透過 Gallium 要求 VirGL 驅動程式提交累積的命令。 驅動程式整理好命令緩衝區後，Mesa 就會透過 DRM 介面，向 Linux 核心提出執行請求


## 15｜步驟 3｜Linux、loopback 與 proxy 送出命令

[![步驟 3｜Linux、loopback 與 proxy 送出命令](assets/tracing-frame/15.png)](assets/tracing-frame/15.excalidraw)

這份命令緩衝區要先經過 Linux 核心，才能交給虛擬 GPU。 Mesa 會準備緩衝區的位址、長度與這批工作引用的資源，透過 DRM 介面提出執行請求。 核心裡的 virtio-gpu 驅動程式收到請求後，會檢查引用的資源，並處理這批工作提交時需要的同步關係。

檢查完成後，這個驅動程式會把工作包成一份提交 3D 工作的裝置請求。 這份請求裡面帶有 context 編號和 VirGL 命令資料，驅動程式會把它放進 VirtIO 的控制佇列，再通知佇列另一端的裝置。


## 16｜rvgpu-proxy：把虛擬 GPU 裝置接到遠端 renderer

[![rvgpu-proxy：把虛擬 GPU 裝置接到遠端 renderer](assets/tracing-frame/16.png)](assets/tracing-frame/16.excalidraw)

驅動程式把請求放進裝置佇列後，virtio-loopback 會透過核心的事件通知機制，喚醒核心外的 rvgpu-proxy。 接著 Proxy 會利用 loopback 提供的記憶體映射，讀取同一個佇列裡的請求，再透過網路送給接收端的 renderer。 因此，接收端收到的，就是剛才那份提交 3D 工作的裝置請求，裡面帶著 App 要執行的 VirGL 命令。

圖中的佇列位在傳送端，由核心裡的驅動程式和 proxy 共用。 Proxy 把請求送過網路後，也會把接收端的回覆交回裝置佇列。 如果這筆請求要求等待 GPU 完成，proxy 就會等接收端傳回完成通知，再回覆驅動程式，讓原本等待的工作繼續執行。


## 17｜步驟 4｜接收端 GPU 執行 App 的工作

[![步驟 4｜接收端 GPU 執行 App 的工作](assets/tracing-frame/17.png)](assets/tracing-frame/17.excalidraw)

這份請求到達接收端後，會由處理這一路連線的 rendering worker 讀取。 Worker 會取出裡面的 VirGL 命令，連同 context 編號和命令長度，一起交給 virglrenderer。

接著，virglrenderer 會根據 context 編號，找到這次要使用的 context，沿用其中的繪圖狀態，再依照命令裡的資源編號，找到接收端先前建立好的目標影像。

virglrenderer 會將命令轉成當地的 GL 工作，讓接收端 GPU 更新這份資源的像素。 因此，在這條遠端 GPU 繪圖路徑上，App 持有的 buffer 物件在傳送端，GPU 畫出的像素則保存在接收端對應的影像資源裡。

接下來回到傳送端，看看 App 如何透過 Wayland 告訴 wlproxy，這次希望採用哪份 buffer 作為視窗內容。


## 18｜步驟 5｜App 的 swap 把影像交給 wlproxy

[![步驟 5｜App 的 swap 把影像交給 wlproxy](assets/tracing-frame/18.png)](assets/tracing-frame/18.excalidraw)

App 會用 `eglSwapBuffers` 請 EGL 提交這次的繪圖結果。 這次畫的是 Wayland 視窗，因此 Mesa 的 Wayland 平台實作會替 App 向 wlproxy 發出更新請求。

Mesa 會先提交累積的 GL 工作，再選出這次要提交的 back buffer。 這就是前面已經準備、供 GL 更新的繪圖 buffer。 要讓 wlproxy 在 Wayland 協定裡辨認這份 buffer，Mesa 會建立或沿用一個 Wayland buffer 物件，之後就能用這個物件指定要更新的內容。

這裡我們使用的是 DMA-BUF，這會讓同一台 Linux 主機上的行程能共享 buffer。 Mesa 會把這份 buffer 的檔案描述元交給 wlproxy。 這個描述元也叫 FD，是行程用來存取該 buffer 的一個編號。 一起傳過去的還有影像的尺寸、像素格式、每列像素佔用的空間與起始位置，讓 wlproxy 能知道如何解讀這份 buffer。

App 和 wlproxy 都在傳送端執行，所以這次交接會沿著本機 Wayland 連線進行。 wlproxy 收到 FD 後，就能取得同一份虛擬 GPU buffer 的參照，如前所述，這份 buffer 會對應到接收端的影像資源。

有了 Wayland buffer 物件，Mesa 就能發出 attach 請求，指定這個 surface 要使用哪個 buffer，再用 commit 提交這次更新。 wlproxy 接著會依照這些請求，準備後面的合成工作。


## 19｜步驟 6｜wlproxy 匯入 App 畫出的影像

[![步驟 6｜wlproxy 匯入 App 畫出的影像](assets/tracing-frame/19.png)](assets/tracing-frame/19.excalidraw)

剛才 App 的 Mesa 已經透過本機 Wayland 連線，把 DMA-BUF 的 FD 和影像描述交給了 wlproxy。 wlproxy 會透過 EGL 匯入這份 buffer。 匯入時，wlproxy 行程裡的 Mesa 會用 FD 找到傳送端核心裡的同一份 buffer，並查出它對應的遠端資源編號。 這樣，App 的繪圖命令和 wlproxy 後面的取樣命令，就能指向接收端同一份影像資源了。

圖中的 EGLImage 會保存這次匯入的影像參照，wlproxy 再讓來源 texture 參照這份影像。 後面 wlproxy 要讀取 App 畫出的內容時，Mesa 就能把來源資源編號寫進命令，讓接收端 GPU 讀取當地已經保存的像素。


## 20｜rvgpu-wlproxy：接收 App 內容，產生自己的合成輸出

[![rvgpu-wlproxy：接收 App 內容，產生自己的合成輸出](assets/tracing-frame/20.png)](assets/tracing-frame/20.excalidraw)

有了可以讀取 App 影像的 texture，wlproxy 還要知道這份內容屬於哪個視窗。 App 的 Mesa 在提交 buffer 時，也會指定要更新的 surface。 這個 surface 是 App 先前建立好的，wlproxy 已經保存了它對應的狀態。 當提交請求到達時，Wayland 函式庫就會依照請求指定的 surface，呼叫對應的處理函式。

因此，wlproxy 收到 attach 請求後，就會把這份 buffer 與對應的匯入結果，記到這個 surface 的狀態裡。 等到 commit 提交更新時，wlproxy 再設定這個 surface 的來源 texture，讓後面的合成工作能取樣這次提交的影像。

當各個 surface 都有了自己的來源 texture，wlproxy 就能用自己的 GL context，把這些影像畫進自己管理的輸出 buffer，產生圖中右下方的合成輸出了。


## 21｜步驟 7｜wlproxy 發出 GL 工作，產生合成輸出

[![步驟 7｜wlproxy 發出 GL 工作，產生合成輸出](assets/tracing-frame/21.png)](assets/tracing-frame/21.excalidraw)

wlproxy 合成畫面時，會走訪各個 surface，找出可以使用的 texture，再設定來源、頂點與繪圖狀態。 wlproxy 在合成 App 的影像時，會用四個頂點，描述這份影像要畫到輸出 buffer 的哪個矩形區域。 頂點座標用來決定矩形的位置與大小，texture 座標則用來決定矩形上各個位置要讀取來源影像的哪裡。 Shader 會依照這些座標取樣來源 texture 的顏色，GPU 再把結果寫進矩形對應的輸出位置。

這批 GL 工作由 wlproxy 的 context 發出，因此也會經過 Mesa 的 VirGL 驅動程式，再沿著虛擬 GPU、loopback 與 proxy 的路徑，透過網路送到接收端。 之後接收端的 GPU 會執行這些命令，讀取 App 畫出的來源像素，再把合成結果寫進 wlproxy 使用的輸出 buffer。


## 22｜步驟 8｜wlproxy 的 swap 指定虛擬輸出

[![步驟 8｜wlproxy 的 swap 指定虛擬輸出](assets/tracing-frame/22.png)](assets/tracing-frame/22.excalidraw)

wlproxy 發出合成工作後，會呼叫 `eglSwapBuffers` 提交這次結果，再讓顯示後端處理這份輸出。 這裡我們使用的是 DRM 和 GBM 後端，GBM 是 Mesa 提供的使用者空間函式庫，負責配置與管理 GPU 繪圖和顯示需要的 buffer。 KMS 則是 Linux 核心 DRM 裡的顯示控制介面，讓程式設定解析度等顯示模式，並指定輸出要採用哪份 framebuffer。 在傳送端，wlproxy 會透過這套介面，設定虛擬 GPU 裝置的顯示輸出。

wlproxy 會先向 GBM 取得這次提交的 front buffer，再為它建立或沿用對應的 DRM framebuffer。 Buffer 裡面會保存著合成結果，而 framebuffer 則記錄著 buffer 的參照、尺寸與像素格式等顯示資訊，讓 wlproxy 能透過 KMS 指定顯示來源。

有了 framebuffer，wlproxy 就能設定虛擬輸出。 第一次設定時，它會指定輸出模式與 framebuffer。 後續畫出新的結果、換到另一份 framebuffer 時，wlproxy 會提出換頁要求，讓這個虛擬輸出改用新的影像。

Linux 的 virtio-gpu 驅動程式會依照這些要求更新顯示狀態。 當 framebuffer 或來源區域改變時，驅動程式會送出圖上的 SET_SCANOUT 命令，指定某個虛擬輸出要採用哪份影像資源。 當影像內容更新時，驅動程式會再送出 RESOURCE_FLUSH 命令，通知接收端這份資源有了新內容。 這兩種操作都會編成 virtio-gpu 訊息，沿著 loopback 和 proxy 傳到接收端。


## 23｜步驟 9｜接收端記下虛擬輸出要用的影像

[![步驟 9｜接收端記下虛擬輸出要用的影像](assets/tracing-frame/23.png)](assets/tracing-frame/23.excalidraw)

這兩種訊息到達接收端後，會由負責這一路連線的繪圖 worker 處理。 接收端保存著 App 的來源影像、wlproxy 的合成輸出，以及其他繪圖資源，因此 worker 需要依照傳送端的指定，記下每個虛擬輸出要使用哪份影像，才能把選定的內容交給接收端的合成程式。

接收端會替每個虛擬顯示輸出保存一份紀錄，這個輸出在程式裡稱為 scanout。 Worker 收到指定輸出來源的 SET_SCANOUT 訊息時，就會根據輸出編號找到對應的紀錄，再用訊息裡的影像資源編號，向 virglrenderer 查出對應的 texture 和尺寸。 這些資料會連同來源區域一起保存，記下這個輸出目前使用哪份影像，以及要使用哪個範圍。

而當 worker 收到通知內容更新的 RESOURCE_FLUSH 訊息時，則會從裡面的資源編號，知道這次更新的是哪份影像。 它會用這個編號比對先前保存的輸出設定，找出正在使用這份影像的虛擬輸出，再準備把更新後的內容交給接收端的合成程式。


## 24｜rvgpu-renderer：執行遠端工作，合成接收端畫面

[![rvgpu-renderer：執行遠端工作，合成接收端畫面](assets/tracing-frame/24.png)](assets/tracing-frame/24.excalidraw)

Worker 選定這一路的輸出後，會把影像交給接收端的合成程式。 在我們的 Demo 裡，App A 和 App B 的 proxy 都會連到 VM3 和 VM4，所以每台接收端各有兩個 rendering worker，分別處理 App A 和 App B 的連線。

以 VM3 為例，負責 App A 的 worker 會取得 wlproxy A 的合成輸出，負責 App B 的 worker 則取得 wlproxy B 的合成輸出。 這兩個 worker 和 VM3 的接收端合成程式是三個不同行程，會透過共享 buffer 交接影像，讓合成程式讀取兩路來源，再按照 DDFW 的布局產生 VM3 的畫面。

VM4 也有自己的兩個 rendering worker 和一個合成程式，依照同樣的流程產生 VM4 的畫面。 因此，兩台接收端各自合成兩個 App 的影像，由 VM3 顯示 virtual screen 的左側，VM4 顯示右側。


## 25｜步驟 10｜Worker 複製影像，通知接收端合成程式

[![步驟 10｜Worker 複製影像，通知接收端合成程式](assets/tracing-frame/25.png)](assets/tracing-frame/25.excalidraw)

要透過共享 buffer 交接影像，worker 和合成程式需要先取得同一份儲存空間。 當共享 buffer 尚未配置，或輸出尺寸改變時，worker 會請合成程式配置合適的 buffer。 在硬體共享路徑中，合成程式會建立 DMA-BUF，準備存取這份影像的 texture，再把參照 DMA-BUF 的檔案描述元傳給 worker。 Worker 匯入後，就能透過自己的 GL 物件，存取同一份儲存空間了。 後續尺寸相同的更新，也能沿用準備好的 buffer 了

在這條硬體共享路徑上，每次影像更新時，worker 會讓 GPU 把 wlproxy 的合成結果，複製到這次選用的共享 buffer。 複製命令送出後，worker 還會建立 GL fence。 我們可以把 fence 理解成放在這批 GPU 工作後面的完成標記，等到這個標記完成，worker 就能確認這次複製已經做完，接收端的合成程式可以讀取更新後的像素了。

接著，worker 會送出完成通知，指出更新的是哪個虛擬輸出、哪個共享 buffer，以及影像的尺寸。 合成程式就能依照這些資訊，選出這次可以使用的來源影像。 如果環境採用軟體共享路徑，兩個行程則透過共享記憶體交接像素，同樣由完成通知指出這次更新的內容。

合成程式拿到可以讀取的影像後，還需要知道要取影像的哪一部分、放在畫面的哪裡。 這份布局會由 DDFW 提供。


## 26｜DDFW：把整體布局轉成各接收端的安排

[![DDFW：把整體布局轉成各接收端的安排](assets/tracing-frame/26.png)](assets/tracing-frame/26.excalidraw)

要決定各路影像顯示在哪裡，DDFW 會先把接收端的螢幕放進同一個座標空間，這就是 virtual screen。 Master 會保存每個 App 在這個空間裡的位置與大小，再依照各接收端負責的顯示區域整理設定，交給對應節點的 DDFW worker。

接收端的 DDFW worker 會把這些設定換成合成程式使用的來源與目的矩形。 來源矩形指定要讀取這一路 wlproxy 輸出的哪個區域，目的矩形則指定這塊內容要畫在當地螢幕的哪個位置、顯示多大。

以圖中兩張螢幕左右並排的例子來看，我們讓 App 影像的左右兩半，分別落在兩張螢幕上。 左側接收端的來源矩形會選出 App 影像的左半部，目的矩形則指定這半張影像要畫在左側螢幕靠右緣的區域。 右側接收端的來源矩形會選出 App 影像的右半部，目的矩形則指定它要畫在右側螢幕靠左緣的區域。 兩邊的內容就會在螢幕接縫處接起來，呈現同一個 App 的完整畫面。


## 27｜步驟 11｜DDFW 提供各接收端的布局

[![步驟 11｜DDFW 提供各接收端的布局](assets/tracing-frame/27.png)](assets/tracing-frame/27.excalidraw)

DDFW worker 算出各接收端的來源與目的矩形後，會把來源編號、這兩個矩形和可見狀態，透過本機的布局連線傳給接收端的合成程式。 合成程式會保存收到的布局，之後影像更新時，就能繼續按照這份設定繪製畫面。

當我們移動或縮放 App 時，DDFW 就會送出新的布局，合成程式再更新保存的設定。 因此，App 可以持續更新影像，DDFW 也可以另外調整這份影像的顯示位置與大小。


## 28｜步驟 12｜接收端依布局合成各路影像

[![步驟 12｜接收端依布局合成各路影像](assets/tracing-frame/28.png)](assets/tracing-frame/28.excalidraw)

接收端的合成程式繪圖時，會把保存的布局和目前可以讀取的影像一起使用。 它會先按照布局找到各路來源，再依照繪圖 worker 的完成通知，選用已經準備好的來源 texture，使用自己的 GL context 開始合成。

合成程式會用來源矩形決定 texture 的取樣區域，再用目的矩形決定繪圖的位置與大小。 因此 GPU 可以讀取各路來源的像素，依照這些範圍進行裁切與縮放，再把結果畫進同一個輸出 buffer。

用我們的兩個 App 來看，App A 的 wlproxy 提供了一份合成影像，App B 的 wlproxy 也提供了一份。 接收端的合成程式會把這兩份影像放進當地畫面，例如讓 App A 橫跨兩張螢幕，再把 App B 放在右側。 VM3 和 VM4 會各自按照負責的顯示區域完成這一輪合成，產生各自的輸出。

之後這一輪合成產生的 buffer，會成為接收端合成程式自己的視窗內容，交給當地的 Wayland 合成器。


## 29｜步驟 13｜接收端將合成影像交給當地 Wayland

[![步驟 13｜接收端將合成影像交給當地 Wayland](assets/tracing-frame/29.png)](assets/tracing-frame/29.excalidraw)

接收端的合成程式會以當地 Wayland client 的身分，透過 EGL swap 提交這份視窗內容。 Mesa 的 Wayland 實作隨後把這份影像的參照與視窗更新，交給當地的 Wayland 合成器。

當地的 Wayland 合成器會按照接收端的視窗與輸出設定，把這個視窗安排進當地畫面，再由自己的顯示後端，透過 DRM/KMS 指定顯示裝置要讀取的輸出 buffer。 顯示裝置讀取其中的像素後，使用者就能在 VM3 或 VM4 的螢幕上，看到這次更新的內容了。


## 30｜回到完整路徑：繪圖、合成與顯示

[![回到完整路徑：繪圖、合成與顯示](assets/tracing-frame/30.png)](assets/tracing-frame/30.excalidraw)

我們已經從 App 的繪圖，一路追到接收端螢幕的輸出了。 把這次更新放回完整的架構圖，就能看清楚三個繪圖階段如何銜接。 App、wlproxy 和接收端的合成程式，各自會用自己的 GL context 發出工作，分別更新 App 的影像、wlproxy 的合成輸出，以及接收端要顯示的畫面。 從 RVGPU 的分工來看，這些 GL 工作都由接收端執行，前一個階段畫出的影像，會成為下一個階段要取樣的來源。

DDFW 則透過來源與目的矩形，安排各接收端要取哪一塊內容、放在哪裡。

所以，沿著一幀往下追，我們可以看清楚每個元件發出了什麼工作、更新了哪份影像，以及下一個階段如何使用這份結果。 這就是 Unified HMI 把繪圖、合成與顯示接在一起的方式


## 31｜延伸閱讀：從關鍵字繼續追蹤

[![延伸閱讀：從關鍵字繼續追蹤](assets/tracing-frame/31.png)](assets/tracing-frame/31.excalidraw)

今天主要沿著一幀看各個元件如何合作，但整個圖形系統其實非常複雜，由於今天我們的目的是提供一個 big picture，因此我們為各層省略了許多的細節，這邊我想丟一些關鍵字出來，如果你對某一塊特別有興趣，之後可以再自己去看看

命令傳輸可以看 VirGL 的命令編碼，以及 VirtIO-GPU 的命令格式與 virtqueue。 Wayland 的部分，可以看 wire format、object ID、opcode 與 FD passing，了解訊息怎麼指定物件與操作，以及行程之間怎麼傳遞檔案描述元。

影像共享與同步可以看 DMA-BUF 的 format modifier、GPU fence 與 Wayland 的 buffer release，了解像素怎麼排列、GPU 工作何時完成，以及 buffer 何時可以重用。 顯示輸出則可以看 GBM，以及 DRM/KMS 裡的 framebuffer、plane、CRTC、connector 與 page flip，繼續了解 buffer 怎麼配置、顯示端怎麼選用影像，以及畫面怎麼切換。


## 32｜Q&A

[![Q&A](assets/tracing-frame/32.png)](assets/tracing-frame/32.excalidraw)

這就是今天的演講了，謝謝大家
