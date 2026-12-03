## 01｜Tracing an OpenGL Frame

[![Tracing an OpenGL Frame](assets/tracing-frame/01.png)](assets/tracing-frame/01.excalidraw)

Hello, everyone. I'm Yung-Tse Cheng, and you can call me Mes. This talk is for beginners. By tracing an OpenGL frame, I'd like to give you an initial understanding of how the components in today's Unified HMI work together.


## 02｜Why do cars need Unified HMI?

[![Why do cars need Unified HMI?](assets/tracing-frame/02.png)](assets/tracing-frame/02.excalidraw)

Let's start with what Unified HMI is. Before introducing the architecture, I'd like to use Kenta Murakami's illustration to explain why the automotive industry needs a framework like this.

The number of displays inside a car has been growing in recent years. Digital displays are gradually replacing traditional analog devices. Examples include digital instrument clusters, infotainment systems, and head-up displays. This creates a growing need to arrange apps flexibly across multiple displays.

For example, we might want navigation to span several screens, or an app to occupy only part of a display. But if we try to provide this flexibility with existing frameworks, we need to customize and coordinate the system for every configuration.

Hardware and operating system configurations can vary in many ways. How many SoCs do we use? Which screen connects to which SoC? Which operating system runs on each one? These choices also vary across vehicle classes and models, which greatly increases development time and cost. We need a software-defined display framework that can work across vehicle classes and models without being constrained by these complex configurations. That framework is Unified HMI.


## 03｜Unified HMI: DDFW manages execution and layout, RVGPU sends graphics work

[![Unified HMI: DDFW manages execution and layout, RVGPU sends graphics work](assets/tracing-frame/03.png)](assets/tracing-frame/03.excalidraw)

This is the overall Unified HMI architecture. First, look at the two sides of the diagram. The sender on the left runs the app and forwards its graphics work. The receiver on the right uses its local GPU to execute that work. It then passes the result to the local display system, which presents it on the screens connected to the receiver. Each node in this diagram can be a physical device or a VM. So an app can run on the sender while we see its output on the receiver's screen and interact with it through the receiver's devices.

Two main components make up Unified HMI. The first is Remote VirtIO-GPU, or RVGPU. It sends graphics work to the receiver's GPU for execution. The green arrows show this path.

The second is the Distributed Display Framework, or DDFW. It decides where programs start and where their content appears. The cyan arrows show this control path.

Let's look at DDFW at the top. It places multiple physical screens in one coordinate space, which we call the virtual screen. Each screen has its own position and dimensions. An app has a position and size in this space, so DDFW can calculate which part of the app each screen should display.

DDFW has two roles, master and worker. The master keeps track of all the nodes, apps, and layouts, and coordinates the nodes. A worker runs on each node and carries out the plan. It passes the master's layout to the local rvgpu-renderer, so the renderer knows which part of each app image to use and where to place it on the screen.

Now look at the sender on the left. The app uses OpenGL to draw its window content. Through the Wayland protocol, it submits its image and window state to a Wayland server called rvgpu-wlproxy. rvgpu-wlproxy reads the submitted image and uses OpenGL to draw it into its own composite output. I'll call rvgpu-wlproxy wlproxy from here on.

The app and wlproxy each use Mesa. Mesa is our OpenGL implementation. It turns GL calls into graphics commands and passes them to the Linux virtio-gpu kernel driver. virtio-gpu then sends this work to the sender's virtual GPU device.

virtio-loopback provides this virtual GPU device. It connects requests from virtio-gpu to rvgpu-proxy. The proxy handles network transport. It sends GPU commands and the associated image resource data to the receiver on the right.

The program running on the receiver is called rvgpu-renderer. It uses the virglrenderer library to pass the received graphics commands to the local OpenGL implementation and GPU for execution. The renderer also composites images from the apps according to the DDFW layout. It then passes the result to the local Wayland display system, which puts it on the screen.

Let's connect these components. We use DDFW to manage both program startup and shutdown and the display layout. When we start an app through DDFW, its configuration determines which node runs the app and which receivers it connects to. The master then notifies the workers on those nodes to start the receiver's renderer and the sender's proxy and wlproxy.

Once the virtual GPU device and connections are ready, the sender's worker starts the app. The worker uses environment variables to specify the wlproxy socket that the app should connect to and the Mesa driver it should use. The app's Wayland and Mesa libraries read these settings. This lets the app use its existing APIs to connect to this graphics path. The graphics work produced by the app and wlproxy then follows the green path to the receiver for execution.

DDFW also manages where content appears. Suppose we place an app across the boundary between two screens in the virtual screen. The master calculates which part of the app image each receiver should read, and where and at what size to draw it on its screen. Each receiver's worker passes this layout to its local renderer. The two renderers each display part of the app, so the two screens form one continuous app image.


## 04｜Wayland: coordinating apps, window management, composition, and input

[![Wayland: coordinating apps, window management, composition, and input](assets/tracing-frame/04.png)](assets/tracing-frame/04.excalidraw)

Let's look at what each basic component does, starting with the window system. The window system is a basic part of a graphical user interface, or GUI. It manages how apps appear on the screen. This mainly involves two components.

First, the window manager uses layout controls to decide where apps go and how to arrange them.

Second, the compositor combines the application surfaces according to the layout from the window manager.

Wayland is the protocol that apps use to communicate with the window system. The server that receives and handles Wayland requests and sends events back to apps is called a Wayland server. An app uses the Wayland protocol to submit window content and requests to the server. The server then arranges windows, dispatches input, and composites the final image.

The app on the left is the client. It produces window content, makes window requests, and receives user input. The server in the middle follows its window management policy to decide the layout, stacking order, and focus. The compositor combines the content from the apps and sends it to the display output on the right.

Input travels in the other direction. When a mouse, keyboard, or touchscreen generates an event, the server uses the focus and the event's position to decide which app should receive it. The app receives the event and updates its content. These components keep working together. The app submits content, the server arranges windows and dispatches input, and the compositor combines the images. The user's input then affects the following update.

As I mentioned, the Wayland server that our app connects to is rvgpu-wlproxy. I'll call it wlproxy.


## 05｜Wayland content updates: wl_buffer, wl_surface, and commit

[![Wayland content updates: wl_buffer, wl_surface, and commit](assets/tracing-frame/05.png)](assets/tracing-frame/05.excalidraw)

Let's look at some Wayland terms. The client first prepares a buffer and uses OpenGL to fill it with pixels. Once the pixels are ready, the client passes the image to the server through the Wayland interfaces.

When the compositor receives the image, it draws the content into the composite image at the position and size set by the current window layout.

In Wayland, an app uses a surface to represent an object that it keeps submitting content to. The app specifies which buffer the surface should use, then commits the update. The server stores the corresponding state. The window management policy then determines the window's position, size, and stacking order.

So if you want a red square to appear inside a window, the app first draws the red square into a buffer. It then specifies that the surface should use this buffer and commits the update. The compositor puts that content into the composite image.


## 06｜Mesa and RVGPU: from OpenGL to the receiver GPU

[![Mesa and RVGPU: from OpenGL to the receiver GPU](assets/tracing-frame/06.png)](assets/tracing-frame/06.excalidraw)

Now let's look at how the app produces the pixels that go into a buffer. This requires a graphics API. OpenGL is a graphics API that lets the app specify geometry, colors, images, and drawing state, then make clear or draw calls. Mesa is one implementation of OpenGL. The app loads the libraries provided by Mesa. Mesa interprets the calls, manages state, and prepares the graphics work that follows.

Look at Mesa on the left. Mesa's OpenGL implementation remembers the state that the app sets. For example, the app can first set a clear color, then ask to clear the image. Mesa reads that color and the current drawing target to prepare the clear operation.

Mesa supports different GPUs, so it defines a shared interface between its OpenGL code and the drivers below. This is called the Gallium pipe interface. The upper layers express work as shared states, resources, and operations, then call the driver through this interface.

In our environment, the driver below this interface is Mesa's VirGL driver. It implements the Gallium interface and encodes state changes, drawing operations, and resource references as VirGL commands. When the commands have accumulated into a batch, Mesa's VirGL submission layer uses the kernel's DRM interface to pass the batch to the Linux virtio-gpu kernel driver, together with resource and synchronization information.

Now look at the right. The Linux virtio-gpu kernel driver and the virtio-loopback kernel driver both run in the sender's kernel. The virtio-gpu kernel driver puts device requests into the VirtIO request queue. The virtio-loopback kernel driver provides the virtual device and transport interface. Through this interface, rvgpu-proxy on the same sender reads requests from the queue and returns the results.

The proxy runs in user space on the sender. It sends GPU commands and resource data over the network to the receiver. The receiver's renderer, shown at the bottom, uses virglrenderer to interpret the VirGL commands. It then uses the local OpenGL implementation and GPU to execute them and write the results into the corresponding image resources.

Both the app and wlproxy use this path. When they draw, each needs to specify the current state, the sources to read, and the image to write the result into.


## 07｜OpenGL work: use state to read resources and write a destination image

[![OpenGL work: use state to read resources and write a destination image](assets/tracing-frame/07.png)](assets/tracing-frame/07.excalidraw)

In OpenGL, the GL context stores the state needed for drawing. This includes the current shader program, the bound textures, and the target framebuffer. The app sets these through GL calls, and later draw calls use those settings.

When the app makes a draw call, Mesa reads the settings from the current context. It prepares drawing commands based on the selected shader program, source textures, and target framebuffer. For example, to draw an image into a target, the GPU executes the selected shader program. The shader samples the source texture and calculates its output. The drawing pipeline then writes the result into the destination image attached to the framebuffer.

The compositor also uses OpenGL to combine images. After an app submits a buffer and surface state through Wayland, the compositor imports the image as a GL texture it can use. It selects this source through GL, so the current context remembers which texture to use. The context remembers the selected texture, while the pixels are stored in the image resource that the texture references.

The compositor then makes a draw call. Its Mesa reads the shader program, texture and framebuffer bindings, and blending settings from the context to prepare drawing commands. The GPU executes those commands and draws each window's image into the composite target buffer.

A CPU can also perform these pixel operations. For example, to put a semitransparent window on the screen, you could use the CPU to read the source pixels and blend them with the pixels in the target buffer. When a GPU is available, it can do these operations faster. We usually use a graphics API such as OpenGL to give this work to the GPU.


## 08｜How apps, OpenGL, and Wayland work together

[![How apps, OpenGL, and Wayland work together](assets/tracing-frame/08.png)](assets/tracing-frame/08.excalidraw)

Let's put these components together. Suppose we have a map app and a media app on the screen. How does each app produce its content, and how does the window system put both images on the same screen?

We can divide the work into two types. The first produces image content. For example, the map app draws roads and landmarks into its buffer, while the media app draws buttons and playback information into its buffer. We call this work rendering.

The second presents these images on the screen. For example, the window system puts the map in the background and the media window in the upper-right corner. It then composites the two images and sends the result to the screen. We call this work display. During composition, the compositor also performs rendering. It draws the content from each app into the final image to be displayed.

First, look at how the apps and window system work together. The app or its UI framework uses Wayland to create a surface and set its window role. It also receives window configuration and input events. This lets the window system know which windows exist and which app each window belongs to.

Now look at app rendering on the left. Each app uses its own GL context to set colors, source textures, and drawing targets, then requests drawing operations. Mesa turns those requests into GPU work, and the GPU writes the results into each app's buffer. The map app's buffer now holds the pixels of the map image. The media app's buffer holds the pixels of its media interface.

When an app is ready to submit an update, it performs a swap through EGL. Mesa's Wayland implementation passes a description of the image resource, specifies which surface should use this buffer, and commits the update. When the server receives the update, it can associate each window with the image selected for that update.

Now look at display on the right. Window management determines position, size, and stacking order. For example, it can put the map in the background and the media window in the upper-right corner. The compositor imports both app images as source textures and uses its own GL context to draw and blend them according to the layout. It writes the result into the composite output buffer. Finally, the display system sends the composite image to the screen.

When the user clicks the media window, the server uses the position and focus to send the event to the media app. The app responds to the input, redraws its buffer, and submits another update.

We've now connected drawing, submission, composition, and input within a window system. To send graphics work to another node, we also need to understand the interface that the kernel driver uses to communicate with a virtual GPU.


## 09｜VirtIO-GPU: a shared interface for the driver and device backend

[![VirtIO-GPU: a shared interface for the driver and device backend](assets/tracing-frame/09.png)](assets/tracing-frame/09.excalidraw)

VirtIO is a set of specifications for virtual devices, including network, disk, and graphics devices. VirtIO-GPU defines the interface for a virtual GPU. Through this interface, a kernel driver can ask the device to create image resources, submit graphics work, and configure display output.

The diagram shows how these requests pass between components. After the app makes GL calls, Mesa's VirGL driver encodes the graphics work as VirGL commands and passes them to the Linux virtio-gpu kernel driver. The kernel driver packages the batch into VirtIO-GPU device requests and puts them in a virtqueue. The driver hands requests to the device backend through this queue. The backend processes them and reports the results.

The device backend is the part that implements the virtual GPU. In a typical VM environment, QEMU on the host provides the device backend. When QEMU uses VirGL mode, it uses virglrenderer to interpret graphics commands sent by the guest. It then passes the work to the host's OpenGL implementation and GPU for execution.

Unified HMI uses virtio-loopback to create a virtual device within the sender's Linux system, so the same kernel driver can operate it. Here, the requests in the device queue go to rvgpu-proxy in user space. The proxy sends them over the network to rvgpu-renderer on the receiver, where the graphics work is executed.

So VirGL describes the 3D graphics work. VirtIO-GPU defines the device commands for managing resources, submitting work, and configuring output. The virtqueue passes requests and results between the driver and device backend. With these roles, Unified HMI can extend the device backend to a remote node, so the app can use that node's GPU.


## 10｜How the app, wlproxy, and receiver work together

[![How the app, wlproxy, and receiver work together](assets/tracing-frame/10.png)](assets/tracing-frame/10.excalidraw)

Let's return to Unified HMI and see how it uses this virtual GPU interface to send graphics work to the receiver. On the left is the sender that runs the app. On the right is the receiver that uses the GPU and connects to the display. We'll follow three drawing stages. First, the app draws its own image. Second, wlproxy samples the app image and produces its own composite output. Third, rvgpu-renderer composites the image to be displayed locally on the receiver, according to the layout.

First, follow the purple path. The app uses its own context to issue graphics work. Mesa in the app's process encodes that work as VirGL commands. Those commands pass through the Linux virtio-gpu kernel driver, virtio-loopback, and rvgpu-proxy to the renderer worker on the right. The worker uses virglrenderer to interpret the VirGL commands. Through the local OpenGL implementation, it asks the GPU to execute this batch and update the app image.

The blue arrow from the app to wlproxy on the left shows their Wayland handoff. The app submits the image through a swap. After wlproxy imports the image, it uses its own context to sample this source and produce a composite output. wlproxy's Mesa also connects to the virtual GPU path below, so this composition work also runs on the receiver GPU.

wlproxy then uses virtual display state to specify the output resource for this stream. The receiver worker then passes this composite result to rvgpu-renderer's shared receiver composition program.

This receiver composition program runs in user space. It receives the composite images produced by wlproxy on each sender. Following the DDFW layout, it issues its own OpenGL drawing work to sample, crop, scale, and draw those images into one output buffer. The receiver composition program then acts as a regular Wayland client. It submits the composite image as its window content to the local window system's compositor, which completes the local composition and display.

The cyan line at the bottom carries layout control, and the red line carries input back. When the user clicks the screen, the event returns to the source app. We'll look at DDFW, renderer, wlproxy, and proxy individually to see what each receives, what it processes, and who receives its results. Then we'll watch a demo recording and follow the actual update process through one frame.


## 11｜DDFW: turning the overall layout into a plan for each receiver

[![DDFW: turning the overall layout into a plan for each receiver](assets/tracing-frame/11.png)](assets/tracing-frame/11.excalidraw)

DDFW divides the overall work between two roles, master and worker. The master stores the configuration for all the nodes, apps, and screens. When an app starts, this configuration determines where it runs, which receivers it connects to, and which RVGPU programs need to start.

The workers follow the master's requests. On the corresponding nodes, they start or stop the app and RVGPU programs. They also pass the layout configuration to the receiver composition program.

DDFW uses a virtual screen as the common reference for its layout. It places every physical screen in the same coordinate space. Positions and dimensions in this space describe where each app should appear and how much space it should occupy.

When we move an app, the master sends the new overall arrangement to the relevant nodes. Each receiver's worker then calculates two things: which region of the source image to read, and where to draw it on the local screen. For example, suppose we want the left and right halves of an app image to appear on two screens. The left receiver takes the left half of the app image and draws it near the right edge of the left screen. The right receiver takes the right half and draws it near the left edge of the right screen. The two halves then meet at the boundary between the screens.

Each receiver's worker passes this layout to the local receiver composition program. The program samples the incoming images and composites them at the specified positions and sizes.


## 12｜rvgpu-renderer: execute remote work and composite the receiver image

[![rvgpu-renderer: execute remote work and composite the receiver image](assets/tracing-frame/12.png)](assets/tracing-frame/12.excalidraw)

Let's look at rvgpu-renderer on the receiver. It accepts network connections from multiple proxies and creates a rendering worker for each connection. Each worker receives and processes the GPU commands from its proxy. In the diagram, App A and App B each have their own worker. Each worker handles the graphics work from that app and its wlproxy.

The worker uses virglrenderer to pass the commands to the local OpenGL implementation and GPU for execution. Commands from the app make the GPU draw the app's window content. Commands from wlproxy make the GPU sample the app's image and produce the wlproxy composite output.

Each worker then uses the sender's display settings to select the composite image for that stream. It copies the image into a buffer shared with the receiver composition program. Once the GPU finishes the copy, the worker notifies the composition program that the image is ready.

When the receiver composition program receives the update notification, it can use that image. The layout from DDFW tells it which part of each image to use, where to draw it, and how large to display it. The program uses OpenGL to draw all this content into one output buffer. It then acts as a regular Wayland client and submits the composite image as its window content to the local window system's compositor. That compositor combines the window with the other content and sends the result to the screen.

When the user clicks this window, the receiver composition program uses the current layout to determine which app was clicked. It passes the input to that app's worker, which returns it through the corresponding proxy to the source app.


## 13｜rvgpu-wlproxy: receive app content and produce its own composite output

[![rvgpu-wlproxy: receive app content and produce its own composite output](assets/tracing-frame/13.png)](assets/tracing-frame/13.excalidraw)

Now let's return to the sender and follow one app update to see what wlproxy does. After the app draws new content, it uses Wayland to specify the buffer for its window and commits the update. wlproxy is the Wayland server that receives these requests. It finds the corresponding surface and records the image and window state for this commit, ready to include the content in its own composite image.

To composite this content, wlproxy first imports the image that the app submitted. It creates an OpenGL texture that refers to the image, so the composition work can read its pixels. wlproxy then issues drawing work with its own GL context. This makes the GPU read colors at the source positions and draw the result into wlproxy's own output buffer.

The Mesa instance used by wlproxy turns this composition work into commands. The commands travel through the virtual GPU, proxy, and network to the receiver GPU for execution. So both the source image and the composite output in the diagram are updated by the receiver GPU. GBM manages wlproxy's output buffers. When wlproxy submits an update, it gets the buffer for that update through GBM. It then uses KMS to specify which image this stream should use, so the receiver knows which composite result to display.


## 14｜rvgpu-proxy: connect the virtual GPU device to the remote renderer

[![rvgpu-proxy: connect the virtual GPU device to the remote renderer](assets/tracing-frame/14.png)](assets/tracing-frame/14.excalidraw)

Both the app's drawing work and wlproxy's drawing work run on the receiver GPU. The proxy is responsible for sending that work. When the app or wlproxy issues a drawing request, its Mesa instance turns the work into VirGL commands. Mesa passes them to the virtio-gpu kernel driver in Linux, which packages them as GPU device requests.

In this environment, the driver operates a virtual GPU device created by virtio-loopback. After the driver puts a request into the device queue, loopback notifies rvgpu-proxy on the sender. The proxy runs outside the Linux kernel. Through the interface provided by loopback, it takes requests out of the queue and sends the commands and related image data over the network to the renderer on the receiver.

The renderer gives the commands to virglrenderer to interpret. Through the local OpenGL implementation, virglrenderer makes the GPU execute the drawing work. The receiver GPU therefore draws the app's window content and the wlproxy composite output into their respective buffers.

The proxy also returns replies to the virtio-gpu kernel driver through the device queue. If a request requires waiting for the GPU to finish, the proxy waits for a completion notification from the receiver. It then replies to the driver, so the work that was waiting can continue.


## 15｜Four VMs: two apps, two receivers, and two screens

[![Four VMs: two apps, two receivers, and two screens](assets/tracing-frame/15.png)](assets/tracing-frame/15.excalidraw)

We're about to play a demo recording. First, let's look at the four VMs used in it. VM1 runs App A and the DDFW master. VM2 runs App B. Each app has its own wlproxy, virtual GPU device, and proxy. Both proxies send GPU commands and resources to VM3 and VM4, so both receivers can execute drawing work for both apps.

VM3 and VM4 each run rvgpu-renderer. Each receiver has two rendering workers, one for the App A connection and one for the App B connection. The workers pass each stream's composite image to the receiver composition program. This shared program composites the incoming images and gives the result to Weston, the local Wayland compositor, for display.

The two screens are the same size and sit side by side to form one virtual screen. VM3 handles the left half, and VM4 handles the right half. Each receiver samples the corresponding app content according to where the app sits in that space.

The DDFW master stores the overall layout. The DDFW workers on the nodes follow its requests to start programs or update the layout. The recording also includes four terminals, so we can compare the logs from the apps and receivers.


## 16｜Demo recording: displaying across two screens

[![Demo recording: displaying across two screens](../assets/demo/four-vm-demo-poster.jpg)](../assets/demo/four-vm-demo.mp4)

Let's watch the demo recording. The two QEMU windows at the top show the display output from VM3 and VM4. The middle row shows the renderer terminals on those two receivers. The bottom row shows the app terminals on VM1 and VM2. In the recording, you can see both apps cross the boundary between the screens.


## 17｜The native RVGPU architecture inside four QEMU VMs

[![The native RVGPU architecture inside four QEMU VMs](assets/tracing-frame/17.png)](assets/tracing-frame/17.excalidraw)

All four VMs in the recording run under QEMU on the same host. VM1 and VM2 on the left are the senders. They use loopback to create virtual GPUs and send graphics work from the apps and wlproxy to the receivers on the right. VM3 and VM4 are the receivers. QEMU provides them with VirtIO-GPU GL devices so they can use the host GPU.

When VirGL commands from a sender reach VM3 or VM4, the virglrenderer used by RVGPU inside the VM first converts them into GL work. That work then goes through Mesa inside the VM to the VirtIO-GPU GL device provided by QEMU. The virglrenderer used by QEMU on the host processes the work, and the host GPU finally executes it. The GL work issued by the receiver composition program also goes through this QEMU virtual GPU.

The four terminals show logs from the two senders and two receivers. They let us compare the commands issued by the programs with the changes on screen. We'll use one app update in this environment to follow how each component handles the image.


## 18｜Step 1 | The app updates an image with its own context

[![Step 1 | The app updates an image with its own context](assets/tracing-frame/18.png)](assets/tracing-frame/18.excalidraw)

Let's start with an app changing the color of a region. Before issuing GL work, the app uses EGL to prepare a GL context and drawing buffers for its window. It then selects the current context and drawing target.

In this remote rendering environment, when Mesa prepares a buffer, it uses the virtual GPU path to ask the receiver to create a corresponding image resource. The sender keeps a local buffer object. The receiver prepares a resource where the GPU can store and update pixels. Mesa and the receiver use a resource ID to refer to the same image. So once the app selects its drawing buffer on the sender, later commands can specify which image to update on the receiver.

With a drawing target selected, the app can update the content. In this example, it enables GL's scissor test and specifies the region to update. It then sets the clear color and asks GL to clear the color buffer. This updates the pixels in the selected region with that color. Mesa in the app process converts this GL work into commands that the virtual GPU can accept.


## 19｜Step 2 | Mesa encodes GL work as VirGL commands

[![Step 2 | Mesa encodes GL work as VirGL commands](assets/tracing-frame/19.png)](assets/tracing-frame/19.excalidraw)

When Mesa receives those GL calls, it checks the parameters and the current GL state. Using the color, scissor region, and image attached to the framebuffer, it converts the update into operations on the Gallium interface. As we discussed, Gallium is Mesa's internal graphics interface for drivers. The VirGL driver uses this interface to handle the work that follows.

For the partial clear in our example, Mesa turns the update into work that draws a rectangle and passes it through Gallium to the VirGL driver. The driver writes the shaders, state, and drawing commands needed for this work into a command buffer in VirGL format. The receiver can then execute the same update by following these commands.

When Mesa submits this batch of work, it asks the VirGL driver through Gallium to submit the accumulated commands. After the driver prepares the command buffer, Mesa uses the DRM interface to request execution from the Linux kernel.


## 20｜Step 3 | Linux, loopback, and proxy send the commands

[![Step 3 | Linux, loopback, and proxy send the commands](assets/tracing-frame/20.png)](assets/tracing-frame/20.excalidraw)

This command buffer must go through the Linux kernel before it reaches the virtual GPU. Mesa prepares the buffer's address and length, along with the resources referenced by this batch of work. It then requests execution through the DRM interface. When the virtio-gpu kernel driver receives the request, it checks the referenced resources and handles the synchronization needed to submit the work.

After these checks, the driver packages the work as a device request to submit 3D work. The request contains the context ID and the VirGL command data. The driver puts it into the VirtIO control queue and notifies the device at the other end of the queue.

When virtio-loopback receives the notification, it uses the kernel's event notification mechanism to wake rvgpu-proxy outside the kernel. The proxy uses the memory mapping provided by loopback to read the request from that same queue. It then sends the request over the network to the receiver. So the receiver gets the same request to submit 3D work, including the app's VirGL commands.


## 21｜Step 4 | The receiver GPU executes the app's work

[![Step 4 | The receiver GPU executes the app's work](assets/tracing-frame/21.png)](assets/tracing-frame/21.excalidraw)

When the request reaches the receiver, the rendering worker for that connection reads it. The worker extracts the VirGL commands and passes them to virglrenderer, along with the context ID and command length.

virglrenderer uses the context ID to find the context for this work and reuse its drawing state. It then uses the resource ID in the commands to find the target image that was created earlier on the receiver.

virglrenderer converts the commands into local GL work, so the receiver GPU can update the pixels in this resource. On this remote GPU rendering path, the buffer object held by the app is on the sender. The pixels drawn by the GPU are stored in the corresponding image resource on the receiver.

Now let's return to the sender and see how the app uses Wayland to tell wlproxy which buffer to use as its window content for this update.


## 22｜Step 5 | The app swaps buffers and passes the image to wlproxy

[![Step 5 | The app swaps buffers and passes the image to wlproxy](assets/tracing-frame/22.png)](assets/tracing-frame/22.excalidraw)

The app calls eglSwapBuffers to ask EGL to submit the drawing result. Here, the app is drawing to a Wayland window, so Mesa's Wayland platform implementation sends update requests to wlproxy on the app's behalf.

Mesa first submits the accumulated GL work, then selects the back buffer to submit. This is the drawing buffer that was prepared earlier for GL to update. To let wlproxy identify this buffer in the Wayland protocol, Mesa creates or reuses a Wayland buffer object. It can then use that object to specify the content to update.

This path uses DMA-BUF to share buffers between processes on the same Linux host. Mesa passes the buffer's file descriptor to wlproxy. A file descriptor, or FD, is a number that a process uses to access the buffer. Mesa also sends the image dimensions, pixel format, space occupied by each row of pixels, and starting offset, so wlproxy knows how to interpret the buffer.

The app and wlproxy both run on the sender, so this handoff uses the local Wayland connection. Once wlproxy receives the FD, it can obtain a reference to the same virtual GPU buffer. As we discussed, this buffer corresponds to an image resource on the receiver.

With a Wayland buffer object, Mesa can send an attach request to specify which buffer the surface should use. It then sends a commit request to submit the update. wlproxy uses these requests to prepare the composition work that follows.


## 23｜Step 6 | wlproxy imports the image drawn by the app

[![Step 6 | wlproxy imports the image drawn by the app](assets/tracing-frame/23.png)](assets/tracing-frame/23.excalidraw)

The app's Mesa has now passed the DMA-BUF FD and the image description to wlproxy over the local Wayland connection. wlproxy imports this buffer through EGL. During the import, Mesa in the wlproxy process uses the FD to find the same buffer in the sender's kernel. Mesa then looks up the corresponding remote resource ID. This lets the app's drawing commands and wlproxy's later sampling commands refer to the same image resource on the receiver.

The EGLImage in the diagram holds the imported image reference. wlproxy then makes its source texture refer to this image. When wlproxy later reads the content drawn by the app, Mesa can put the source resource ID into the commands. The receiver GPU can then read the pixels already stored there.

When the app's Mesa submits the buffer, it also specifies which surface to update. The app created this surface earlier, and wlproxy already holds the surface's state. When the submission request arrives, the Wayland library calls the handler for the surface specified in the request.

So when wlproxy receives the attach request, it records the buffer and the corresponding import result in that surface's state. When commit submits the update, wlproxy sets the source texture for the surface. The later composition work can then sample the image submitted in this update.


## 24｜Step 7 | wlproxy submits GL work to produce its composite output

[![Step 7 | wlproxy submits GL work to produce its composite output](assets/tracing-frame/24.png)](assets/tracing-frame/24.excalidraw)

wlproxy now has a source texture that refers to the app's image. It needs to draw that content into an output buffer that it manages. wlproxy uses its own GL context to submit composition work. It places the images provided by the apps into this output, producing the wlproxy composite output shown in the diagram.

To draw this result, wlproxy goes through the surfaces, finds the textures it can use, and sets the sources, vertices, and drawing state. When wlproxy composites an app's image, it uses four vertices to describe the rectangle where the image will be drawn in the output buffer. The vertex coordinates determine the rectangle's position and size. The texture coordinates determine where to read the source image at each point on the rectangle. The shader uses these coordinates to sample colors from the source texture. The GPU then writes the result to the corresponding positions in the output rectangle.

This batch of GL work comes from wlproxy's context, so it also passes through Mesa's VirGL driver. It follows the virtual GPU, loopback, and proxy path, then travels over the network to the receiver. The receiver GPU executes these commands, reads the source pixels drawn by the app, and writes the composite result into wlproxy's output buffer.


## 25｜Step 8 | wlproxy swaps buffers to set the virtual output

[![Step 8 | wlproxy swaps buffers to set the virtual output](assets/tracing-frame/25.png)](assets/tracing-frame/25.excalidraw)

After wlproxy submits the composition work, it calls eglSwapBuffers to submit the result and lets the display backend handle the output. Here, we use the DRM and GBM backend. GBM is a user-space library provided by Mesa. It allocates and manages the buffers needed for GPU drawing and display. KMS is the display control interface in the Linux kernel's DRM subsystem. It lets a program set display modes, such as the resolution, and specify which framebuffer an output should use. On the sender, wlproxy uses this interface to configure the virtual GPU device's display output.

wlproxy first gets the front buffer for this submission from GBM. It then creates or reuses the corresponding DRM framebuffer. The buffer holds the composite result. The framebuffer records display information, including a reference to the buffer, its dimensions, and its pixel format. This lets wlproxy select the display source through KMS.

With a framebuffer ready, wlproxy can configure the virtual output. For the initial setup, it specifies the output mode and the framebuffer. Later, when wlproxy draws a new result and switches to another framebuffer, it requests a page flip so that the virtual output uses the new image.

The Linux virtio-gpu kernel driver updates the display state in response to these requests. When the framebuffer or the source region changes, the kernel driver sends the SET_SCANOUT command shown here. This command specifies which image resource a virtual output should use. When the image content changes, the kernel driver also sends RESOURCE_FLUSH to notify the receiver that the resource has new content. Both operations are encoded as virtio-gpu messages and travel through loopback and the proxy to the receiver.


## 26｜Step 9 | The receiver records the image for each virtual output

[![Step 9 | The receiver records the image for each virtual output](assets/tracing-frame/26.png)](assets/tracing-frame/26.excalidraw)

When these two types of messages reach the receiver, the rendering worker responsible for this connection handles them. The receiver holds the app's source image, the wlproxy composite output, and other graphics resources. The worker therefore needs to record which image each virtual output should use, as specified by the sender. It can then pass the selected content to the receiver composition program.

The receiver keeps a record for each virtual display output. In the code, this output is called a scanout. When the worker receives SET_SCANOUT, which selects the output source, it uses the output ID to find the corresponding record. It then uses the image resource ID in the message to ask virglrenderer for the corresponding texture and dimensions. The worker saves this information together with the source region. The record now identifies the image this output currently uses and the region of that image to use.

When the worker receives RESOURCE_FLUSH, which reports a content update, the resource ID tells it which image has changed. The worker compares this ID with the saved output settings to find the virtual outputs that use the image. It then prepares to pass the updated content to the receiver composition program.


## 27｜Step 10 | The worker copies the image and notifies the receiver composition program

[![Step 10 | The worker copies the image and notifies the receiver composition program](assets/tracing-frame/27.png)](assets/tracing-frame/27.excalidraw)

To pass the updated content to the receiver composition program, the worker uses a shared buffer to hand over the image. The worker and the composition program are two processes on the same receiver. Both processes need access to this buffer so that the composition program can read the content provided by the worker.

If the required shared buffer has not been allocated, or the output size has changed, the worker asks the composition program to allocate a suitable buffer. In the hardware sharing path, the composition program creates a DMA-BUF and prepares a texture that can access the image. It then passes a file descriptor that refers to the DMA-BUF to the worker. After importing it, the worker can use its own GL objects to access the same storage. Later updates with the same dimensions can reuse this buffer.

In this hardware sharing path, the worker asks the GPU to copy the wlproxy composite output into the shared buffer selected for each image update. After submitting the copy commands, the worker also creates a GL fence. You can think of the fence as a completion marker placed after this batch of GPU work. When the fence signals completion, the worker knows that the copy is finished and that the receiver composition program can read the updated pixels.

The worker then sends a completion notification. The notification identifies the virtual output, the shared buffer, and the image dimensions. The composition program uses this information to select the source image that is ready to use. If the environment uses the software sharing path, the two processes hand over pixels through shared memory. The completion notification still identifies the content updated this time.

Once the composition program has an image it can read, it also needs to know which part of the image to use and where to place it on the screen. DDFW provides this layout.


## 28｜Step 11 | DDFW provides the layout for each receiver

[![Step 11 | DDFW provides the layout for each receiver](assets/tracing-frame/28.png)](assets/tracing-frame/28.excalidraw)

DDFW first arranges the apps in the overall display area. It then prepares a local layout for each receiver based on the display region that receiver handles. In our demo, the DDFW master on VM1 keeps the overall virtual screen. It places the display regions of VM3 and VM4 side by side and records each app's position and size in this shared coordinate space. The master prepares settings for each receiver's region and passes them to the DDFW worker on the corresponding node.

The receiver's DDFW worker converts these settings into the source and destination rectangles used by the composition program. The source rectangle specifies which region of a wlproxy output to read. The destination rectangle specifies where to draw that content on the local screen and how large it should appear.

For example, suppose two screens sit side by side, and we place the left and right halves of an app's image on the two screens. VM3's source rectangle selects the left half of the app's image. Its destination rectangle places that half near the right edge of VM3's screen. VM4's source rectangle selects the right half of the app's image. Its destination rectangle places that half near the left edge of VM4's screen. The two parts meet at the screen boundary and show the complete image of the same app.

The DDFW worker sends the source ID, these two rectangles, and the visibility state to the receiver composition program through the local layout connection. The composition program saves the layout it receives. When the image updates, it can continue drawing with these settings.

When we move or resize the app, DDFW sends a new layout, and the composition program updates its saved settings. So the app can keep updating its image while DDFW separately changes where that image appears and how large it is.


## 29｜Step 12 | The receiver composites source images using the layout

[![Step 12 | The receiver composites source images using the layout](assets/tracing-frame/29.png)](assets/tracing-frame/29.excalidraw)

When the receiver composition program draws, it uses the saved layout together with the images that are currently ready to read. It first finds each source specified by the layout. It then uses the rendering worker's completion notifications to select the source textures that are ready and starts composition with its own GL context.

The composition program uses the source rectangle to select the region of the texture to sample. It uses the destination rectangle to determine the drawing position and size. The GPU can then read the pixels from each source, crop and scale them to these regions, and draw the results into the same output buffer.

With our two apps, App A's wlproxy provides one composite image, and App B's wlproxy provides another. The receiver composition program places both images into the local display. For example, App A can span both screens, with App B on the right. VM3 and VM4 each complete this composition for their own display region and produce their own output.

The buffer produced by this round of composition then becomes the receiver composition program's own window content. The program passes it to the local Wayland compositor.


## 30｜Step 13 | The receiver submits its composite image to local Wayland

[![Step 13 | The receiver submits its composite image to local Wayland](assets/tracing-frame/30.png)](assets/tracing-frame/30.excalidraw)

The receiver composition program acts as a local Wayland client and submits this window content through EGL swap. Mesa's Wayland implementation then passes the image reference and the window update to the local Wayland compositor.

The local Wayland compositor uses the receiver's window and output settings to place this window in the local display. Its display backend then uses DRM/KMS to select the output buffer that the display device should read. Once the display device reads the pixels in that buffer, the user can see the updated content on VM3's or VM4's screen.


## 31｜How a frame is drawn, composited, and displayed

[![How a frame is drawn, composited, and displayed](assets/tracing-frame/31.png)](assets/tracing-frame/31.excalidraw)

We can group the whole process into six stages. First, the app uses its own GL context to submit drawing work. Mesa encodes the work as VirGL commands. The commands pass through the virtual GPU, loopback, and proxy to the receiver, where they run and update the app's source image.

Second, the app submits its update through EGL swap. Mesa uses Wayland to pass the image's buffer description and the surface state to wlproxy. Third, wlproxy uses its own GL context to sample the images submitted by the apps and produce its own composite output. This composition work also travels through RVGPU and runs on the receiver GPU.

Fourth, wlproxy uses GBM and KMS to select the virtual output. The kernel sends output settings and image update notifications. These tell the receiver which image the output uses and which image has new content.

Fifth, the receiver's rendering worker copies the selected wlproxy composite output into a shared buffer. The worker waits until the GPU finishes the copy before notifying the receiver composition program. The receiver composition program then uses the source and destination rectangles provided by DDFW to sample the source images and draw the local display. Sixth, the receiver composition program submits this image through Wayland. The local Wayland compositor then arranges for the image to appear on the screen.


## 32｜The full path: drawing, composition, and display

[![The full path: drawing, composition, and display](assets/tracing-frame/32.png)](assets/tracing-frame/32.excalidraw)

If we place the update flow we have just traced back into the full architecture diagram, we can see how the three drawing stages connect. The app, wlproxy, and the receiver composition program each submit work through their own GL context. They update the app's image, the wlproxy composite output, and the image to be displayed on the receiver, respectively. In RVGPU's division of work, all of this GL work runs on the receiver. The image drawn by one stage becomes the source sampled by the following stage.

DDFW uses source and destination rectangles to specify which content each receiver should read and where to place it.

By following a frame through the system, we can see what work each component submits, which image it updates, and how the following stage uses the result. This is how Unified HMI connects drawing, composition, and display.

Today, we have followed a frame to see how the components work together. The graphics system as a whole is complex. Since the aim of this talk is to give you the big picture, we have left out many details at each layer. I want to leave you with a few keywords that you can explore if a particular area interests you.

For command transport, you can look at VirGL command encoding, the VirtIO-GPU command format, and virtqueue. For Wayland, look at the wire format, object IDs, opcodes, and FD passing. These explain how messages identify objects and operations, and how processes pass file descriptors to each other.

For image sharing and synchronization, look at DMA-BUF format modifiers, GPU fences, and Wayland buffer release. These explain how pixels are laid out, when GPU work finishes, and when a buffer can be reused. For display output, look at GBM and the framebuffer, plane, CRTC, connector, and page flip in DRM/KMS. These will help you explore how buffers are allocated, how the display selects an image, and how it switches between images.


## 33｜Q&A

[![Q&A](assets/tracing-frame/33.png)](assets/tracing-frame/33.excalidraw)

That's the end of my talk. Thank you, everyone.
