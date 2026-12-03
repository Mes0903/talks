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

這是 Unified HMI 的整體架構，先看圖上的左右兩端。 左邊的 sender 負責執行 App，並把圖形工作轉送出去。 右邊的 receiver 會使用當地的 GPU 執行這些工作，再把結果交給當地的顯示系統，呈現在接收端連接的螢幕上。 圖中的一個節點，可以是一台實體裝置，也可以是一台 VM。 因此我們可以做到 App 雖然是在 Sender 上執行的，但是我們卻可以在 receiver 的螢幕上看到它的輸出，並藉由 receiver 的裝置來進行操作

這個過程中有兩個主要的元件，他們共同組了 Unified HMI，第一個是遠端 VirtIO-GPU，也就是 RVGPU。 它負責把圖形工作送到接收端的 GPU 執行，圖中我們以綠色箭頭畫出了這條路徑

第二個是分散式顯示框架，也就是 DDFW。 它決定程式在哪裡啟動，以及畫面放在哪裡。 圖中我們以青色箭頭畫出了這條控制路徑。

讓我們先看上方的 DDFW。 它會把多個實體螢幕放進同一個座標空間，我們稱之為 virtual screen。 每個螢幕都有自己的位置和尺寸，App 會在這個空間裡設定位置與大小，讓 DDFW 能算出各個螢幕該顯示 App 的哪一部分。

DDFW 裡有 master 和 worker 兩種角色。 Master 掌握整體的節點、App 與布局，負責協調各節點。 Worker 則是各個節點上負責執行安排的程式，負責把 master 的布局安排交給當地的 rvgpu-renderer，讓 renderer 知道各路 App 的畫面要取哪一部分，以及放在螢幕的哪裡

接著看左邊的傳送端。 App 會用 OpenGL 畫出視窗內容，並透過 Wayland 協定來向 rvgpu-wlproxy 這個 Wayland server 提交影像與視窗狀態。 接著 rvgpu-wlproxy 會讀取 App 提交的影像，再用 OpenGL 把影像畫進自己的合成輸出。 後面我們會將 rvgpu-wlproxy 簡稱為 wlproxy

App 和 wlproxy 各自都會使用 Mesa。 Mesa 是我們使用的 OpenGL 實作，會把 GL 呼叫整理成圖形命令，交給 Linux 的 virtio-gpu 驅動程式。 virtio-gpu 接著把這些工作送到傳送端的虛擬 GPU 裝置。

這個虛擬 GPU 裝置由 virtio-loopback 提供。 Virtio-loopback 會把 virtio-gpu 送來的請求接到 rvgpu-proxy。 Proxy 負責網路傳輸，把 GPU 命令與相關的影像資源資料送到右邊的接收端。

接收端跑的程式叫 rvgpu-renderer。 它透過 virglrenderer 這個函式庫，把收到的圖形命令交給當地 OpenGL 實作與 GPU 執行。 Renderer 也依照 DDFW 的布局合成各路 App 的畫面，再交給當地 Wayland 顯示系統，送上螢幕。

現在把這些元件串起來看。 我們會使用 DDFW 來同時管理程式的啟停和畫面布局，利用 DDFW 啟動一個 App 時，它會依設定決定 App 要在哪個節點執行，以及連到哪些接收端。 Master 再通知各節點的 worker，啟動接收端的 renderer，以及傳送端的 proxy 和 wlproxy。

等虛擬 GPU 裝置和連線準備好，傳送端的 worker 就會啟動 App。 Worker 會透過環境變數指定 App 要連線的 wlproxy socket，以及要使用的 Mesa 驅動。 App 使用的 Wayland 和 Mesa 函式庫會讀取這些設定，讓 App 沿用原本的 API，接進這條圖形路徑。 App 與 wlproxy 產生的圖形工作，便沿著綠色路徑送到接收端執行。

畫面位置也由 DDFW 管理。 假設我們把 App 放在 virtual screen 的兩個螢幕交界，master 會算出各端要讀取 App 影像的哪一部分，以及要畫在各自螢幕的哪裡、畫多大。 接收端的 worker 會把這些布局交給當地 renderer。 兩個 renderer 各自顯示 App 的一部分，兩個螢幕就接成同一個 App 畫面。



## 04｜Wayland：讓 App、視窗管理、合成與輸入一起工作

[![Wayland：讓 App、視窗管理、合成與輸入一起工作](assets/tracing-frame/04.png)](assets/tracing-frame/04.excalidraw)

現在讓我們來介紹一下各個基礎單元的目的，首先是 Window system，window system 是 graphical user interface（GUI）的基礎元件，負責管理應用程式如何顯示在螢幕上，這件事主要涉及兩個元件：

- 第一是 window manager，透過布局控制功能決定應用要放在哪裡、如何排列
- 第二是 compositor，依 window manager 提供的布局，合成各個 application surfaces

而 Wayland 是 App 與視窗系統溝通的協定。 視窗系統中負責接收並處理 Wayland 請求、向 App 回傳事件的服務端，則稱為 Wayland server， App 會透過 Wayland 協定來向 wayland server 提交視窗內容與請求，server 收到後便會去負責安排視窗、分派輸入，以及合成最後的畫面。

上圖左邊的 App 是 client，它產生視窗內容，提出視窗需求，也接收使用者的輸入。 中間的 server 依照自己的視窗管理政策，決定布局、堆疊和焦點，再由 compositor 把各個 App 的內容合成起來，送到右邊的顯示輸出。

輸入則沿著另一個方向走。 滑鼠、鍵盤或觸控產生事件之後，server 會依照焦點和事件的位置，決定要把事件送給哪個 App。 App 收到事件，再更新自己的內容。 所以這裡是一個持續合作的流程：App 提交內容，server 安排視窗和輸入，compositor 組合畫面，使用者再透過輸入影響下一次更新。

而如前面提到的，這次 App 連線的 Wayland server 是 rvgpu-wlproxy，後面我們會把它簡稱為 wlproxy。



## 05｜Wayland 更新內容：wl_buffer、wl_surface 與提交

[![Wayland 更新內容：wl_buffer、wl_surface 與提交](assets/tracing-frame/05.png)](assets/tracing-frame/05.excalidraw)

接下來，來看一下 Wayland 相關的術語。 用戶端會先準備一塊 buffer，然後利用 OpenGL 在上面填好像素。 填好像素後再藉由 Wayland 的介面傳給 server

Compositor 拿到這份影像後，會依照目前視窗的布局，把內容畫到合成畫面上對應的位置與大小。

在 Wayland 裡，App 會用 surface 代表一個持續提交內容的對象。 App 指定這個 surface 要採用哪份 buffer，再提交這次更新。 Server 會保存對應的狀態，再由視窗管理政策決定視窗在畫面上的位置、大小與前後順序。

所以如果你希望視窗裡出現一個紅色方塊，App 就先在 buffer 裡畫好紅色方塊，再指定這個 surface 採用這份 buffer 並提交。 Compositor 接著把這份內容放進合成畫面。



## 06｜Mesa 與 RVGPU：從 OpenGL 到接收端 GPU

[![Mesa 與 RVGPU：從 OpenGL 到接收端 GPU](assets/tracing-frame/06.png)](assets/tracing-frame/06.excalidraw)

接下來看一下 App 要怎麼去產出要填入 buffer 的像素內容，這會需要使用到 graphic API。 OpenGL 是一套繪圖 API，他能讓 App 指定幾何、顏色、影像與繪圖狀態，再發出清除或繪圖呼叫。 而 Mesa 是 OpenGL 的其中一套實作，App 會載入 Mesa 提供的函式庫，讓 Mesa 去解讀呼叫、管理狀態，並準備後續的繪圖工作。

先看圖左邊的 Mesa。 Mesa 的 OpenGL 實作會記住 App 設定的狀態。 例如，App 可以先設定清除用的顏色，之後再要求清除畫面。 Mesa 就會讀取先前設定的顏色和目前的繪圖目標，準備這次清除工作。

而由於 Mesa 要支援不同的 GPU，因此它在這些 OpenGL 處理程式與下層 driver 之間，定義了一套共用介面，叫做 Gallium pipe interface。 上層會把工作表達成共用的狀態、資源與操作，再透過這套介面呼叫 driver。 

在我們的環境中，這個下層接的是 Mesa 的 VirGL driver。 它實作了 Gallium 介面，負責把狀態變更、繪圖操作和資源參照編碼成 VirGL 命令。 等到命令累積成一批後，Mesa 的 VirGL 提交層會透過核心提供的 DRM 介面，連同資源與同步資訊，把這批命令交給 Linux 核心裡的 virtio-gpu 驅動程式。

接著看右邊。 Linux 的 virtio-gpu 驅動程式與 virtio-loopback 驅動程式都在傳送端的核心裡。 virtio-gpu 驅動程式把裝置請求放進 VirtIO 的請求佇列。 virtio-loopback 驅動程式提供虛擬裝置與傳輸介面，讓同一台傳送端上的 rvgpu-proxy 讀取佇列裡的請求，並回傳處理結果

Proxy 在傳送端的使用者空間執行，負責把 GPU 命令與資源資料經由網路送到接收端。 圖下方的接收端 renderer 再透過 virglrenderer 解讀 VirGL 命令，使用當地 OpenGL 實作與 GPU 執行，將結果寫進對應的影像資源。

App 和 wlproxy 都會使用這條路徑。 繪圖時，兩者都需要指定目前的狀態、要讀取的來源，以及結果要寫進哪份影像。



## 07｜OpenGL 工作：依照狀態，讀取資源並寫入目的影像

[![OpenGL 工作：依照狀態，讀取資源並寫入目的影像](assets/tracing-frame/07.png)](assets/tracing-frame/07.excalidraw)

在 OpenGL 中，繪圖所需的 GL 狀態會由 GL Context 來保存，例如目前使用的 shader program、綁定的 texture，以及繪圖目標 framebuffer。 App 會透過 GL 呼叫來設定這些項目，讓後面的繪圖呼叫沿用這組設定。

等 App 發出 draw call，Mesa 就會從目前的 context 讀取這些設定，再依照選好的 shader program、來源 texture 與目標 framebuffer，準備繪圖命令。 例如要把一張影像畫到目標時，GPU 會執行選好的 shader program，讓 shader 取樣來源 texture 並計算輸出，再透過繪圖管線把結果寫進 framebuffer 所連結的目的影像

除了 App 以外，compositor 本身也會使用 OpenGL 來合成畫面。 App 透過 Wayland 提交 buffer 與 surface 狀態後，compositor 會把影像接成自己可以使用的 GL texture，再透過 GL 選定這份來源，讓目前的 context 記住要使用哪個 texture。 因此，Context 負責記住目前選用哪個 texture，像素則保存在 texture 所參照的影像資源裡。

接著，compositor 會發出 draw call，此時它使用的 Mesa 會從 context 讀取 shader program、texture 與 framebuffer 的綁定，以及混合設定，準備繪圖命令。 GPU 執行這些命令，將各個視窗的影像畫進合成目標 buffer

這些像素運算也能由 CPU 完成，例如你想要把一個視窗半透明地填到螢幕上，那你可以用 CPU 把原本的像素都讀出來，然後再與你目標 buffer 裡的像素去做混合。 但在有 GPU 的情況下，這些動作交給 GPU 會比較快，而通常我們都會藉由像是 OpenGL 這類的 Graphic API 來將工作交給 GPU



## 08｜App、OpenGL 與 Wayland 如何合作

[![App、OpenGL 與 Wayland 如何合作](assets/tracing-frame/08.png)](assets/tracing-frame/08.excalidraw)

現在讓我們把剛才介紹的這些元件整合起來一起看。 假設螢幕上有一個地圖 App 和一個媒體 App，我們來看一下 App 要怎麼產生內容，視窗系統又怎麼把兩份內容放到同一個螢幕上。

我們可以把前面介紹的工作分成兩類。 第一類是產生影像的內容，例如地圖 App 把道路和地標畫進自己的 buffer，媒體 App 把按鈕和播放資訊畫進自己的 buffer。 我們把這類工作稱為 rendering，也就是算繪。

第二類是把這些影像呈現在螢幕上，例如視窗系統把地圖放在背景、把媒體視窗放在右上角，再將兩份內容合成並送到螢幕。 我們把這類工作稱為 display，也就是顯示。 合成時，compositor 也會進行算繪，把各個 App 的內容畫進最後要顯示的畫面。

先看 App 與視窗系統的合作。 App 或 UI 框架會透過 Wayland 建立 surface、設定視窗角色，也接收視窗設定與輸入事件。 因此視窗系統能夠知道總共有哪些視窗，以及每個視窗對應哪個 App。

現在讓我們先看左邊 App 的 rendering。 兩個 App 會各自使用自己的 GL context，設定顏色、來源 texture 和繪圖目標，再發出繪圖要求。 接著 Mesa 會把這些要求整理成 GPU 工作，GPU 再將結果寫進各自的 buffer。 因此，這時地圖 App 的 buffer 裡會保存著地圖畫面的像素，媒體 App 的 buffer 裡則保存著媒體介面的像素

App 要交出這次更新時，會透過 EGL 做一次 swap。 Mesa 的 Wayland 實作會交出影像資源的描述，並指定哪個 surface 要採用這份 buffer，再提交這次更新。 Server 收到後，就能把各個視窗與這次採用的影像連接起來。

接著來看右邊的 display。 視窗管理負責決定位置、大小與前後順序，例如讓地圖鋪在背景，把媒體視窗放在右上角。 Compositor 再把兩份 App 影像接成來源 texture，使用自己的 GL context，並依照布局進行繪製與混合，再將結果寫進合成輸出的 buffer。 最後顯示系統會把合成結果送到螢幕。

使用者點到媒體視窗時，server 會根據位置與焦點，把事件交給媒體 App。 之後 App 收到操作並進行回應，然後重畫自己的 buffer，再提交下一次更新

到這裡，我們把一個視窗系統裡的繪圖、提交、合成與輸入接起來了。 但要把圖形工作送到另一個節點，我們還需要認識一下核心驅動程式用來和虛擬 GPU 溝通的介面。



## 09｜VirtIO-GPU：驅動程式與裝置後端的共同介面

[![VirtIO-GPU 的驅動程式與裝置後端](assets/tracing-frame/09.png)](assets/tracing-frame/09.excalidraw)

VirtIO 是一組虛擬裝置的規格，分別定義了網路、磁碟與圖形等裝置。 其中的 VirtIO-GPU 定義了虛擬 GPU 的介面，讓核心驅動程式能夠要求裝置建立影像資源、提交繪圖工作，以及設定顯示輸出。

圖上可以看到這些請求的交接。 App 發出 GL 呼叫後，Mesa 的 VirGL 驅動程式會把繪圖工作編成 VirGL 命令，再交給 Linux 的 virtio-gpu 驅動程式。 核心驅動程式把這批工作包進 VirtIO-GPU 的裝置請求，放入 virtqueue。 這個佇列能讓驅動程式交出請求，再由裝置後端處理並回報結果。

我們可以把裝置後端理解成實作這台虛擬 GPU 的那一端。 常見的虛擬機器環境會由主機上的 QEMU 提供裝置後端。 當 QEMU 使用 VirGL 模式時，它會透過 virglrenderer 解讀客體送來的繪圖命令，再交給主機的 OpenGL 實作與 GPU 執行。

Unified HMI 則會透過 virtio-loopback 來在傳送端的 Linux 裡建立虛擬裝置，讓同一套核心驅動程式操作它。 這次裝置佇列裡的請求會交給使用者空間的 rvgpu-proxy，再經由網路送到接收端的 rvgpu-renderer，由接收端執行圖形工作。

因此，VirGL 描述的是這批 3D 繪圖工作，VirtIO-GPU 定義的是管理資源、提交工作與設定輸出的裝置命令，而 virtqueue 負責交接請求與處理結果。 透過這套分工，Unified HMI 就能把裝置後端延伸到遠端，讓 App 使用另一個節點的 GPU。



## 10｜App、wlproxy 與接收端如何合作

[![App、wlproxy 與接收端如何合作](assets/tracing-frame/10.png)](assets/tracing-frame/10.excalidraw)

現在回到 Unified HMI，看它如何利用這套虛擬 GPU 介面，把圖形工作送到接收端。 左邊是執行 App 的 sender，右邊是使用 GPU、連接顯示器的 receiver。 我們會沿著三個繪圖階段看：第一，App 畫出自己的影像。 第二，wlproxy 取樣 App 的影像，產生自己的合成輸出。 第三，rvgpu-renderer 在接收端依照布局，合成當地要顯示的畫面。

先沿著紫色路徑看。 App 會使用自己的 context 發出繪圖工作，接著行程裡的 Mesa 會把它編成 VirGL 命令。 之後這個命令會經過 Linux 的 virtio-gpu 驅動程式、virtio-loopback 和 rvgpu-proxy，被送到右邊的 renderer worker。 Worker 會使用 virglrenderer 解讀 VirGL 命令，再透過當地的 OpenGL 實作，讓 GPU 執行這批工作，更新 App 的影像。

圖左邊，從 App 指向 wlproxy 的藍色箭頭，表示兩者之間的 Wayland 交接。 App 會透過 swap 提交這次的影像，等 wlproxy 匯入後，再用自己的 context 取樣這份來源，並產生合成輸出。 wlproxy 的 Mesa 也會接到下面的虛擬 GPU 路徑，因此這批合成工作同樣會在接收端 GPU 執行。

wlproxy 接著會透過虛擬顯示狀態，指定這一路要採用的輸出資源。 Receiver worker 會再把這份合成結果，交給 rvgpu-renderer 在接收端共用的合成程式。

這個合成程式在 user space 執行。 它接收各個 sender 上的 wlproxy 所產生的合成影像，再根據 DDFW 的布局，自己發出 OpenGL 繪圖工作，取樣各路影像，將它們裁切、縮放並畫進同一個輸出 buffer。 接著這個合成程式會以一般 Wayland client 的身分，把合成好的影像作為自己視窗的內容，交給當地視窗系統的 compositor，再由它完成當地的合成與顯示。

最下面的青色線是布局控制，紅色線是輸入回程。 使用者點擊畫面後，事件會回到來源 App。 接下來，我們會用四台 VM 跑出這套架構，先看它們各自執行哪些程式，再看一段 Demo 錄影，沿著 App 的一次更新追蹤實際的運作過程。



## 11｜四台 VM：兩個 App、兩個接收端、兩張螢幕

[![四台 VM：兩個 App、兩個接收端、兩張螢幕](assets/tracing-frame/11.png)](assets/tracing-frame/11.excalidraw)

接下來會播放一段 Demo 錄影，先看錄影裡使用的四台 VM。 VM1 執行 App A 和 DDFW master，VM2 執行 App B，兩個 App 各有自己的 wlproxy、虛擬 GPU 裝置與 proxy。 兩個 proxy 都會把 GPU 命令和資源送到 VM3 和 VM4，讓兩台接收端都能執行這兩個 App 的繪圖工作。

VM3 和 VM4 各自會執行 rvgpu-renderer，每台接收端各有兩個 rendering worker，分別處理 App A 與 App B 的連線。 這些 worker 會把各路合成影像交給接收端的合成程式，由這個共用的程式合成畫面，再交給 Weston 這個當地 Wayland 合成器顯示。

這兩張大小相同的螢幕左右拼接，組成一張 virtual screen。 VM3 負責左半邊，VM4 負責右半邊，App 的位置落到哪個區域，接收端就取樣對應的內容。

DDFW master 保存整體布局，各節點的 DDFW worker 則依照它的要求，啟動程式或更新布局。 錄影裡也保留了四個終端機，讓我們可以一起對照 App 和接收端的執行紀錄。



## 12｜Demo 錄影：跨螢幕顯示

[![Demo 錄影：跨螢幕顯示](../assets/demo/four-vm-demo-poster.jpg)](../assets/demo/four-vm-demo.mp4)

先看這段 Demo 錄影。 上排兩個 QEMU 視窗是 VM3 和 VM4 的顯示輸出，中排是這兩台接收端的 renderer 終端機，下排則是 VM1 和 VM2 的 App 終端機。 錄影裡可以看到兩個 App 跨過螢幕分界。



## 13｜把原生 RVGPU 架構放進四台 QEMU

[![把原生 RVGPU 架構放進四台 QEMU](assets/tracing-frame/13.png)](assets/tracing-frame/13.excalidraw)

錄影中的四台 VM 都由同一台主機上的 QEMU 執行。 左邊的 VM1 和 VM2 是傳送端，它們透過 loopback 建立虛擬 GPU，把 App 與 wlproxy 的圖形工作送到右邊的接收端。 VM3 和 VM4 是接收端，QEMU 會為它們提供 VirtIO-GPU GL 裝置，讓它們使用主機的 GPU。

傳送端的 VirGL 命令到達 VM3 或 VM4 後，會先由 VM 內 RVGPU 使用的 virglrenderer 將其轉成 GL 工作。 這批工作接著經過 VM 內的 Mesa，交給 QEMU 提供的 VirtIO-GPU GL 裝置，再由主機上 QEMU 使用的 virglrenderer 處理，最後交給主機 GPU 執行。 接收端的合成程式自己發出的 GL 工作，也會經過這個 QEMU 虛擬 GPU。

四個終端機分別顯示了兩個傳送端和兩個接收端的執行紀錄，讓我們能把程式送出的命令和畫面上的變化互相對照。 接著我們會以這個環境裡的一次 App 更新為例，逐段看每個元件如何處理影像。



## 14｜步驟 1｜App 用自己的 context 更新影像

[![步驟 1｜App 用自己的 context 更新影像](assets/tracing-frame/14.png)](assets/tracing-frame/14.excalidraw)

我們從 App 要改一塊顏色開始追。 在發出 GL 工作之前，App 會先透過 EGL 準備 GL context 和視窗的繪圖 buffer，再選定目前使用的 context 與繪圖目標。

在這套遠端繪圖環境裡，Mesa 準備 buffer 時，會透過虛擬 GPU 的路徑，要求接收端建立對應的影像資源。 傳送端保留本機的 buffer 物件，接收端則準備供 GPU 儲存與更新像素的資源。 Mesa 和接收端會藉由資源編號，對應到這份影像。 所以 App 在傳送端選好繪圖 buffer 後，後面的命令就能指定接收端要更新哪份影像了。

有了繪圖目標，App 便能開始更新內容了。 在這個例子裡，App 會先啟用 GL 的矩形裁切，指定要更新的範圍，再設定清除時使用的顏色，最後要求 GL 清除顏色 buffer，用選好的顏色更新範圍內的像素。 App 行程裡的 Mesa，會把這些 GL 工作轉成虛擬 GPU 能接收的命令。



## 15｜步驟 2｜Mesa 將 GL 工作編成 VirGL 命令

[![步驟 2｜Mesa 將 GL 工作編成 VirGL 命令](assets/tracing-frame/15.png)](assets/tracing-frame/15.excalidraw)

Mesa 收到剛才的 GL 呼叫後，會先檢查參數和目前的 GL 狀態，再依照顏色、裁切範圍，以及 framebuffer 連接的影像，把這次更新轉成 Gallium 介面上的操作。 如前所述，Gallium 是 Mesa 內部提供給驅動程式的繪圖介面，VirGL 驅動程式會透過這個介面來接續後面的工作

以剛才的局部清除為例，Mesa 會把這次更新轉成繪製矩形的工作，透過 Gallium 交給 VirGL 驅動程式。 驅動程式便將這次繪圖會用到的 shader、狀態和繪圖命令，依照 VirGL 格式寫進命令緩衝區，讓接收端能依照這些命令執行同樣的更新。

當 Mesa 要提交這批工作時，會透過 Gallium 要求 VirGL 驅動程式提交累積的命令。 驅動程式整理好命令緩衝區後，Mesa 就會透過 DRM 介面，向 Linux 核心提出執行請求



## 16｜步驟 3｜Linux、loopback 與 proxy 送出命令

[![步驟 3｜Linux、loopback 與 proxy 送出命令](assets/tracing-frame/16.png)](assets/tracing-frame/16.excalidraw)

這份命令緩衝區要先經過 Linux 核心，才能交給虛擬 GPU。 Mesa 會準備緩衝區的位址、長度與這批工作引用的資源，透過 DRM 介面提出執行請求。 核心裡的 virtio-gpu 驅動程式收到請求後，會檢查引用的資源，並處理這批工作提交時需要的同步關係。

檢查完成後，這個驅動程式會把工作包成一份提交 3D 工作的裝置請求。 這份請求裡面帶有 context 編號和 VirGL 命令資料，驅動程式會把它放進 VirtIO 的控制佇列，再通知佇列另一端的裝置。



## 17｜rvgpu-proxy：把虛擬 GPU 裝置接到遠端 renderer

[![rvgpu-proxy：把虛擬 GPU 裝置接到遠端 renderer](assets/tracing-frame/17.png)](assets/tracing-frame/17.excalidraw)

驅動程式把請求放進裝置佇列後，virtio-loopback 會透過核心的事件通知機制，喚醒核心外的 rvgpu-proxy。 Proxy 接著利用 loopback 提供的記憶體映射，讀取同一個佇列裡的請求，再透過網路送給接收端的 renderer。 因此，接收端收到的，就是剛才那份提交 3D 工作的裝置請求，裡面帶著 App 要執行的 VirGL 命令。

圖中的佇列位在傳送端，由核心裡的驅動程式和 proxy 共用。 Proxy 把請求送過網路後，也會把接收端的回覆交回裝置佇列。 如果這筆請求要求等待 GPU 完成，proxy 就會等接收端傳回完成通知，再回覆驅動程式，讓原本等待的工作繼續執行。



## 18｜步驟 4｜接收端 GPU 執行 App 的工作

[![步驟 4｜接收端 GPU 執行 App 的工作](assets/tracing-frame/18.png)](assets/tracing-frame/18.excalidraw)

這份請求到達接收端後，會由處理這一路連線的 rendering worker 讀取。 Worker 會取出裡面的 VirGL 命令，連同 context 編號和命令長度，一起交給 virglrenderer。

接著，virglrenderer 會根據 context 編號，找到這次要使用的 context，沿用其中的繪圖狀態，再依照命令裡的資源編號，找到接收端先前建立好的目標影像。

virglrenderer 會將命令轉成當地的 GL 工作，讓接收端 GPU 更新這份資源的像素。 因此，在這條遠端 GPU 繪圖路徑上，App 持有的 buffer 物件在傳送端，GPU 畫出的像素則保存在接收端對應的影像資源裡。

接下來回到傳送端，看看 App 如何透過 Wayland 告訴 wlproxy，這次希望採用哪份 buffer 作為視窗內容。



## 19｜步驟 5｜App 的 swap 把影像交給 wlproxy

[![步驟 5｜App 的 swap 把影像交給 wlproxy](assets/tracing-frame/19.png)](assets/tracing-frame/19.excalidraw)

App 會用 `eglSwapBuffers` 請 EGL 提交這次的繪圖結果。 這次畫的是 Wayland 視窗，因此 Mesa 的 Wayland 平台實作會替 App 向 wlproxy 發出更新請求。

Mesa 會先提交累積的 GL 工作，再選出這次要提交的 back buffer。 這就是前面已經準備、供 GL 更新的繪圖 buffer。 要讓 wlproxy 在 Wayland 協定裡辨認這份 buffer，Mesa 會建立或沿用一個 Wayland buffer 物件，之後就能用這個物件指定要更新的內容。

這裡使用 DMA-BUF，讓同一台 Linux 主機上的行程能共享 buffer。 Mesa 會把這份 buffer 的檔案描述元交給 wlproxy。 這個描述元也叫 FD，是行程用來存取該 buffer 的一個編號。 一起傳過去的還有影像的尺寸、像素格式、每列像素佔用的空間與起始位置，讓 wlproxy 知道如何解讀這份 buffer。

App 和 wlproxy 都在傳送端執行，所以這次交接會沿著本機 Wayland 連線進行。 wlproxy 收到 FD 後，就能取得同一份虛擬 GPU buffer 的參照，如前所述，這份 buffer 會對應到接收端的影像資源。

有了 Wayland buffer 物件，Mesa 就能發出 attach 請求，指定這個 surface 要使用哪個 buffer，再用 commit 提交這次更新。 wlproxy 接著會依照這些請求，準備後面的合成工作。



## 20｜步驟 6｜wlproxy 匯入 App 畫出的影像

[![步驟 6｜wlproxy 匯入 App 畫出的影像](assets/tracing-frame/20.png)](assets/tracing-frame/20.excalidraw)

剛才 App 的 Mesa 已經透過本機 Wayland 連線，把 DMA-BUF 的 FD 和影像描述交給了 wlproxy。 wlproxy 會透過 EGL 匯入這份 buffer。 匯入時，wlproxy 行程裡的 Mesa 會用 FD 找到傳送端核心裡的同一份 buffer，並查出它對應的遠端資源編號。 這樣，App 的繪圖命令和 wlproxy 後面的取樣命令，就能指向接收端同一份影像資源了。

圖中的 EGLImage 會保存這次匯入的影像參照，wlproxy 再讓來源 texture 參照這份影像。 後面 wlproxy 要讀取 App 畫出的內容時，Mesa 就能把來源資源編號寫進命令，讓接收端 GPU 讀取當地已經保存的像素。



## 21｜rvgpu-wlproxy：接收 App 內容，產生自己的合成輸出

[![rvgpu-wlproxy：接收 App 內容，產生自己的合成輸出](assets/tracing-frame/21.png)](assets/tracing-frame/21.excalidraw)

有了可以讀取 App 影像的 texture，wlproxy 還要知道這份內容屬於哪個視窗。 App 的 Mesa 在提交 buffer 時，也會指定要更新的 surface。 這個 surface 是 App 先前建立好的，wlproxy 已經保存了它對應的狀態。 當提交請求到達時，Wayland 函式庫就會依照請求指定的 surface，呼叫對應的處理函式。

因此，wlproxy 收到 attach 請求後，就會把這份 buffer 與對應的匯入結果，記到這個 surface 的狀態裡。 等到 commit 提交更新時，wlproxy 再設定這個 surface 的來源 texture，讓後面的合成工作能取樣這次提交的影像。

當各個 surface 都有了自己的來源 texture，wlproxy 就能用自己的 GL context，把這些影像畫進自己管理的輸出 buffer，產生圖中右下方的合成輸出。



## 22｜步驟 7｜wlproxy 發出 GL 工作，產生合成輸出

[![步驟 7｜wlproxy 發出 GL 工作，產生合成輸出](assets/tracing-frame/22.png)](assets/tracing-frame/22.excalidraw)

wlproxy 合成畫面時，會走訪各個 surface，找出可以使用的 texture，再設定來源、頂點與繪圖狀態。 wlproxy 在合成 App 的影像時，會用四個頂點，描述這份影像要畫到輸出 buffer 的哪個矩形區域。 頂點座標用來決定矩形的位置與大小，texture 座標則用來決定矩形上各個位置要讀取來源影像的哪裡。 Shader 會依照這些座標取樣來源 texture 的顏色，GPU 再把結果寫進矩形對應的輸出位置。

這批 GL 工作由 wlproxy 的 context 發出，因此也會經過 Mesa 的 VirGL 驅動程式，再沿著虛擬 GPU、loopback 與 proxy 的路徑，透過網路送到接收端。 之後接收端的 GPU 會執行這些命令，讀取 App 畫出的來源像素，再把合成結果寫進 wlproxy 使用的輸出 buffer。



## 23｜步驟 8｜wlproxy 的 swap 指定虛擬輸出

[![步驟 8｜wlproxy 的 swap 指定虛擬輸出](assets/tracing-frame/23.png)](assets/tracing-frame/23.excalidraw)

wlproxy 發出合成工作後，會呼叫 `eglSwapBuffers` 提交這次結果，再讓顯示後端處理這份輸出。 這裡我們使用的是 DRM 和 GBM 後端，GBM 是 Mesa 提供的使用者空間函式庫，負責配置與管理 GPU 繪圖和顯示需要的 buffer。 KMS 則是 Linux 核心 DRM 裡的顯示控制介面，讓程式設定解析度等顯示模式，並指定輸出要採用哪份 framebuffer。 在傳送端，wlproxy 會透過這套介面，設定虛擬 GPU 裝置的顯示輸出。

wlproxy 會先向 GBM 取得這次提交的 front buffer，再為它建立或沿用對應的 DRM framebuffer。 Buffer 裡面會保存著合成結果，而 framebuffer 則記錄著 buffer 的參照、尺寸與像素格式等顯示資訊，讓 wlproxy 能透過 KMS 指定顯示來源。

有了 framebuffer，wlproxy 就能設定虛擬輸出。 第一次設定時，它會指定輸出模式與 framebuffer。 後續畫出新的結果、換到另一份 framebuffer 時，wlproxy 會提出換頁要求，讓這個虛擬輸出改用新的影像。

Linux 的 virtio-gpu 驅動程式會依照這些要求更新顯示狀態。 當 framebuffer 或來源區域改變時，驅動程式會送出圖上的 SET_SCANOUT 命令，指定某個虛擬輸出要採用哪份影像資源。 當影像內容更新時，驅動程式會再送出 RESOURCE_FLUSH 命令，通知接收端這份資源有了新內容。 這兩種操作都會編成 virtio-gpu 訊息，沿著 loopback 和 proxy 傳到接收端。



## 24｜步驟 9｜接收端記下虛擬輸出要用的影像

[![步驟 9｜接收端記下虛擬輸出要用的影像](assets/tracing-frame/24.png)](assets/tracing-frame/24.excalidraw)

這兩種訊息到達接收端後，會由負責這一路連線的繪圖 worker 處理。 接收端保存著 App 的來源影像、wlproxy 的合成輸出，以及其他繪圖資源，因此 worker 需要依照傳送端的指定，記下每個虛擬輸出要使用哪份影像，才能把選定的內容交給接收端的合成程式。

接收端會替每個虛擬顯示輸出保存一份紀錄，這個輸出在程式裡稱為 scanout。 Worker 收到指定輸出來源的 SET_SCANOUT 訊息時，就會根據輸出編號找到對應的紀錄，再用訊息裡的影像資源編號，向 virglrenderer 查出對應的 texture 和尺寸。 這些資料會連同來源區域一起保存，記下這個輸出目前使用哪份影像，以及要使用哪個範圍。

而當 worker 收到通知內容更新的 RESOURCE_FLUSH 訊息時，則會從裡面的資源編號，知道這次更新的是哪份影像。 它會用這個編號比對先前保存的輸出設定，找出正在使用這份影像的虛擬輸出，再準備把更新後的內容交給接收端的合成程式。



## 25｜rvgpu-renderer：執行遠端工作，合成接收端畫面

[![rvgpu-renderer：執行遠端工作，合成接收端畫面](assets/tracing-frame/25.png)](assets/tracing-frame/25.excalidraw)

Worker 選定這一路的輸出後，會把影像交給接收端的合成程式。 以圖中的兩個 App 來看，App A 和 App B 各自透過 proxy 連到接收端，因此這個接收端會有兩個 rendering worker。 每個 worker 都會取得自己這一路 wlproxy 的合成輸出，再把結果提供給同一個接收端合成程式。

Worker 和這個合成程式是同一接收端裡的不同行程，會透過共享 buffer 交接影像。 各個 worker 把自己的輸出放進共享 buffer，合成程式就能讀取這些來源，按照 DDFW 的布局產生當地畫面。 在我們的 Demo 裡，VM3 和 VM4 各自都有這一組 worker 與合成程式，分別產生兩張螢幕的內容。



## 26｜步驟 10｜Worker 複製影像，通知接收端合成程式

[![步驟 10｜Worker 複製影像，通知接收端合成程式](assets/tracing-frame/26.png)](assets/tracing-frame/26.excalidraw)

要透過共享 buffer 交接影像，worker 和合成程式需要先取得同一份儲存空間。 當共享 buffer 尚未配置，或輸出尺寸改變時，worker 會請合成程式配置合適的 buffer。 在硬體共享路徑中，合成程式會建立 DMA-BUF，準備存取這份影像的 texture，再把參照 DMA-BUF 的檔案描述元傳給 worker。 Worker 匯入後，也能透過自己的 GL 物件，存取同一份儲存空間。 後續尺寸相同的更新，就能沿用準備好的 buffer。

在這條硬體共享路徑上，每次影像更新時，worker 會讓 GPU 把 wlproxy 的合成結果，複製到這次選用的共享 buffer。 複製命令送出後，worker 還會建立 GL fence。 我們可以把 fence 理解成放在這批 GPU 工作後面的完成標記，等到這個標記完成，worker 就能確認這次複製已經做完，接收端的合成程式可以讀取更新後的像素了。

接著，worker 會送出完成通知，指出更新的是哪個虛擬輸出、哪個共享 buffer，以及影像的尺寸。 合成程式就能依照這些資訊，選出這次可以使用的來源影像。 如果環境採用軟體共享路徑，兩個行程則透過共享記憶體交接像素，同樣由完成通知指出這次更新的內容。

合成程式拿到可以讀取的影像後，還需要知道要取影像的哪一部分、放在畫面的哪裡。 這份布局會由 DDFW 提供。



## 27｜DDFW：把整體布局轉成各接收端的安排

[![DDFW：把整體布局轉成各接收端的安排](assets/tracing-frame/27.png)](assets/tracing-frame/27.excalidraw)

要決定各路影像顯示在哪裡，DDFW 會先把接收端的螢幕放進同一個座標空間，這就是 virtual screen。 Master 保存每個 App 在這個空間裡的位置與大小，再依照各接收端負責的顯示區域整理設定，交給對應節點的 DDFW worker。

接收端的 DDFW worker 會把這些設定換成合成程式使用的來源與目的矩形。 來源矩形指定要讀取這一路 wlproxy 輸出的哪個區域，目的矩形則指定這塊內容要畫在當地螢幕的哪個位置、顯示多大。

以圖中兩張螢幕左右並排的例子來看，我們讓 App 影像的左右兩半，分別落在兩張螢幕上。 左側接收端的來源矩形會選出 App 影像的左半部，目的矩形則指定這半張影像要畫在左側螢幕靠右緣的區域。 右側接收端的來源矩形會選出 App 影像的右半部，目的矩形則指定它要畫在右側螢幕靠左緣的區域。 兩邊的內容就會在螢幕接縫處接起來，呈現同一個 App 的完整畫面。



## 28｜步驟 11｜DDFW 提供各接收端的布局

[![步驟 11｜DDFW 提供各接收端的布局](assets/tracing-frame/28.png)](assets/tracing-frame/28.excalidraw)

DDFW worker 算出各接收端的來源與目的矩形後，就會把來源編號、這兩個矩形和可見狀態，透過本機的布局連線傳給接收端的合成程式。 合成程式會保存收到的布局，之後影像更新時，就能繼續按照這份設定繪製畫面。

當我們移動或縮放 App 時，DDFW 就會送出新的布局，合成程式再更新保存的設定。 因此，App 可以持續更新影像，DDFW 也可以另外調整這份影像的顯示位置與大小。



## 29｜步驟 12｜接收端依布局合成各路影像

[![步驟 12｜接收端依布局合成各路影像](assets/tracing-frame/29.png)](assets/tracing-frame/29.excalidraw)

接收端的合成程式繪圖時，會把保存的布局和目前可以讀取的影像一起使用。 它會先按照布局找到各路來源，再依照繪圖 worker 的完成通知，選用已經準備好的來源 texture，使用自己的 GL context 開始合成。

合成程式會用來源矩形決定 texture 的取樣區域，再用目的矩形決定繪圖的位置與大小。 因此 GPU 可以讀取各路來源的像素，依照這些範圍進行裁切與縮放，再把結果畫進同一個輸出 buffer。

用我們的兩個 App 來看，App A 的 wlproxy 提供了一份合成影像，App B 的 wlproxy 也提供了一份。 接收端的合成程式會把這兩份影像放進當地畫面，例如讓 App A 橫跨兩張螢幕，再把 App B 放在右側。 VM3 和 VM4 會各自按照負責的顯示區域完成這一輪合成，產生各自的輸出。

之後這一輪合成產生的 buffer，會成為接收端合成程式自己的視窗內容，交給當地的 Wayland 合成器。



## 30｜步驟 13｜接收端將合成影像交給當地 Wayland

[![步驟 13｜接收端將合成影像交給當地 Wayland](assets/tracing-frame/30.png)](assets/tracing-frame/30.excalidraw)

接收端的合成程式會以當地 Wayland client 的身分，透過 EGL swap 提交這份視窗內容。 Mesa 的 Wayland 實作隨後把這份影像的參照與視窗更新，交給當地的 Wayland 合成器。

當地的 Wayland 合成器會按照接收端的視窗與輸出設定，把這個視窗安排進當地畫面，再由自己的顯示後端，透過 DRM/KMS 指定顯示裝置要讀取的輸出 buffer。 顯示裝置讀取其中的像素後，使用者就能在 VM3 或 VM4 的螢幕上，看到這次更新的內容了。



## 31｜回到完整路徑：繪圖、合成與顯示

[![回到完整路徑：繪圖、合成與顯示](assets/tracing-frame/31.png)](assets/tracing-frame/31.excalidraw)

我們已經從 App 的繪圖，一路追到接收端螢幕。 把這次更新放回完整的架構圖，就能看清楚三個繪圖階段如何銜接。 App、wlproxy 和接收端的合成程式，各自用自己的 GL context 發出工作，分別更新 App 的影像、wlproxy 的合成輸出，以及接收端要顯示的畫面。 從 RVGPU 的分工來看，這些 GL 工作都由接收端執行，而前一個階段畫出的影像，就成為下一個階段要取樣的來源。

DDFW 則透過來源與目的矩形，安排各接收端要取哪一塊內容、放在哪裡。

所以，沿著一幀往下追，我們可以看清楚每個元件發出了什麼工作、更新了哪份影像，以及下一個階段如何使用這份結果。 這就是 Unified HMI 把繪圖、合成與顯示接在一起的方式

今天主要沿著一幀看各個元件如何合作，但整個圖形系統其實非常複雜，由於今天我們的目的是提供一個 big picture，因此我們為各層省略了許多的細節，這邊我想丟一些關鍵字出來，如果你對某一塊特別有興趣，之後可以再自己去看看

命令傳輸可以看 VirGL 的命令編碼，以及 VirtIO-GPU 的命令格式與 virtqueue。 Wayland 的部分，可以看 wire format、object ID、opcode 與 FD passing，了解訊息怎麼指定物件與操作，以及行程之間怎麼傳遞檔案描述元。

影像共享與同步可以看 DMA-BUF 的 format modifier、GPU fence 與 Wayland 的 buffer release，了解像素怎麼排列、GPU 工作何時完成，以及 buffer 何時可以重用。 顯示輸出則可以看 GBM，以及 DRM/KMS 裡的 framebuffer、plane、CRTC、connector 與 page flip，繼續了解 buffer 怎麼配置、顯示端怎麼選用影像，以及畫面怎麼切換。



## 32｜Q&A

[![Q&A](assets/tracing-frame/32.png)](assets/tracing-frame/32.excalidraw)

這就是今天的演講了，謝謝大家
