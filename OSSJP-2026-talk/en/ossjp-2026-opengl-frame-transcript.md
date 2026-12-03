## 01｜Tracing an OpenGL Frame

[![Tracing an OpenGL Frame](assets/tracing-frame/01.png)](assets/tracing-frame/01.excalidraw)

Hi everyone. I'm Yung-Tse Cheng. You can call me Mes. This talk is for people who are new to this topic. By following one OpenGL frame, I want to give you a first look at how the parts of Unified HMI work together.


## 02｜Why do cars need Unified HMI?

[![Why do cars need Unified HMI?](assets/tracing-frame/02.png)](assets/tracing-frame/02.excalidraw)

Let's start with what Unified HMI is. Before we look at its design, I'd like to use this picture from Kenta Murakami to explain why the car industry needs a framework like this.

Cars now have more and more screens. Digital displays are taking the place of older analog devices, with digital instrument clusters, infotainment systems, and head-up displays. As the number of screens grows, we also need more freedom to place apps across them.

For example, we may want a map to span several screens, or an app to use just part of one screen. With existing frameworks, providing that freedom takes custom work to fit each system and make its parts work together.

The hardware and software can vary a lot: how many SoCs we have, which SoC each screen connects to, and which operating system runs on each one. These choices also change across car models and product lines, adding time and cost to development. We need a software-defined display framework that can work across these different setups and car models. That is the goal of Unified HMI.


## 03｜Unified HMI: control and graphics

[![Unified HMI: control and graphics](assets/tracing-frame/03.png)](assets/tracing-frame/03.excalidraw)

This is the big picture of Unified HMI. The sender on the left runs the app. Each receiver on the right uses its local GPU to do the graphics work, then sends the result to its connected screen. A node in this picture can be a physical device or a VM.

Two main parts work together. The first is RVGPU, or Remote VirtIO-GPU. It carries graphics work along the green path for the receivers to run. The second is DDFW, the Distributed Display Framework. It uses the cyan control path to decide where programs run and how their images are laid out.

DDFW has two roles: master and worker. The master keeps the settings for the nodes, apps, and layout. Workers start and stop programs on each node as the master asks. On a receiver, the DDFW worker also passes the layout to rvgpu-renderer, which combines the images. DDFW places several screens in one coordinate space, called a virtual screen, and uses positions and sizes in that space to place apps.

Now let's look at the sender. The app uses OpenGL to draw its window content, then uses the Wayland protocol to submit the image and window state to rvgpu-wlproxy. This is the Wayland server that the app connects to. We'll call it wlproxy. It reads the app's image and issues its own OpenGL work to draw that content into its own combined output.

Both the app and wlproxy use Mesa, an OpenGL implementation. Mesa turns their drawing requests into commands and passes them to the Linux virtio-gpu driver. The driver then packages the work as device requests for a virtual GPU.

On the sender, virtio-loopback provides that virtual GPU device. It lets the driver in the kernel pass requests to rvgpu-proxy in user space. The proxy then sends the GPU commands and related resource data over the network to the receivers.

Each receiver runs rvgpu-renderer. Through the virglrenderer library, it passes the commands to the local OpenGL implementation and GPU. This produces both the app's image and wlproxy's combined output. The renderer then combines the outputs from different wlproxy connections using DDFW's layout, and passes the result to the local Wayland display system. The two receivers here each show their part of the same app.

DDFW also coordinates startup. The master first asks the workers to prepare the receiver's renderer and the sender's proxy and wlproxy. Once the virtual GPU device and connections are ready, the sender's DDFW worker starts the app with settings for the wlproxy socket and Mesa driver it should use. The app's libraries read those settings, letting the app use its usual APIs with this remote graphics path.

Let's first look at how an app works with a window system, and then at how OpenGL produces these images.


## 04｜Wayland: apps and the window system

[![Wayland: apps and the window system](assets/tracing-frame/04.png)](assets/tracing-frame/04.excalidraw)

Let's look at what these basic parts do, starting with the window system. A window system is a basic part of a graphical user interface, or GUI. It manages how apps appear on the screen. Two main parts are involved. First, the window manager decides where app windows go and how they are arranged. Second, the compositor combines their surfaces using that layout.

Wayland is the protocol that apps use to talk to the window system. The part of the window system that handles Wayland requests and sends events back to apps is called the Wayland server. Apps use this protocol to submit window content and requests. The server then arranges windows, sends input to the right app, and combines the final picture.

On the left, the app is the client. It produces window content, makes window requests, and receives user input. In the middle, the server uses its window management policy to decide the layout, which window is in front, and which window has focus. The compositor then combines the app images and sends the result to the display output on the right.

In our setup, the app connects to rvgpu-wlproxy as its Wayland server. We'll call it wlproxy.


## 05｜Wayland updates: buffers, surfaces, and commits

[![Wayland updates: buffers, surfaces, and commits](assets/tracing-frame/05.png)](assets/tracing-frame/05.excalidraw)

Suppose an app wants to show a red square in its window. It first prepares a buffer to hold the image, then uses OpenGL to draw the square's pixels into it.

Once the image is ready, the app needs to tell the Wayland server which window should use it. The app uses the surface it created for that window, selects this buffer, and commits the update. When the app draws new content later, it keeps using the same surface. It can update the window by selecting a newly drawn buffer and committing again.

When the server receives the commit, it records the buffer with the red square in that surface's state. The blue-striped app in the picture submits its own image in the same way. The compositor can then draw both images into one output, using the positions, sizes, and stacking order of the two windows. The display system sends that output to the screen.


## 06｜Mesa: from OpenGL to VirGL commands

[![Mesa: from OpenGL to VirGL commands](assets/tracing-frame/06.png)](assets/tracing-frame/06.excalidraw)

To fill a buffer with pixels, an app uses a graphics API such as OpenGL. It sets geometry, colors, images, and drawing state, then asks for drawing work. Mesa is an implementation of OpenGL. The app loads Mesa's libraries, which handle these calls and prepare the work that follows.

Let's look at Mesa on the left. To support different GPUs, Mesa defines a common interface between its OpenGL code and the drivers below it. This is called the Gallium pipe interface. The upper layer expresses the work through a common set of states, resources, and operations. The lower driver receives that work through this interface.

In our setup, that lower driver is Mesa's VirGL driver. It encodes state changes, drawing operations, and resource references as VirGL commands. These commands collect in a command buffer, ready to be sent as a batch. Both the app and wlproxy use this Mesa implementation to turn their own drawing work into commands.


## 07｜VirtIO-GPU: driver, queue, and device backend

[![VirtIO-GPU: driver, queue, and device backend](assets/tracing-frame/07.png)](assets/tracing-frame/07.excalidraw)

Once Mesa has built the VirGL commands, it needs the Linux virtio-gpu driver to pass the work to the virtual GPU. VirtIO-GPU is the common interface between this driver and the device. It is part of the VirtIO family of virtual device specifications, and defines operations such as creating image resources, submitting drawing work, and setting display outputs.

The driver packages these operations as VirtIO-GPU device requests and puts them in a virtqueue. Mesa's VirGL commands travel inside a request to submit drawing work. A virtqueue is a queue through which the driver and device backend exchange requests and results. It lets the backend pick up work, process it, and reply.

The device backend is the part that implements the virtual GPU. In a typical QEMU VM, QEMU on the host provides this backend and handles device requests from the VM.

In Unified HMI, virtio-loopback creates the virtual device on the sender. It passes requests from the same Linux driver to rvgpu-proxy, which forwards them over the network to rvgpu-renderer on the receiver.

When the renderer receives a drawing request, it takes out the VirGL commands and passes them to virglrenderer. The local OpenGL implementation and GPU then run the work and update the image resources. The app's OpenGL settings tell this drawing work which data to read and which image to update.


## 08｜OpenGL: state, source images, and drawing targets

[![OpenGL: state, source images, and drawing targets](assets/tracing-frame/08.png)](assets/tracing-frame/08.excalidraw)

In OpenGL, a GL context stores the current drawing state, including the selected shader program, source texture, and target framebuffer. The app sets these through GL calls. When it asks GL to draw, Mesa uses the settings in the current context to prepare commands.

For example, to draw an image, the GPU runs the selected shader to sample colors from the source texture, then writes the result into the image attached to the framebuffer.

A compositor uses the same process to combine windows. After an app submits an image through Wayland, the compositor imports it as a texture. It uses its own GL context to select the sources, output target, and blending settings. The context keeps these choices, while the pixels stay in the image resource that the texture refers to. The GPU uses these settings to draw the window images into the compositor's output buffer.


## 09｜How apps, OpenGL, and Wayland work together

[![How apps, OpenGL, and Wayland work together](assets/tracing-frame/09.png)](assets/tracing-frame/09.excalidraw)

Let's bring OpenGL and Wayland together with a map app and a media app. Each app produces its own window content, and the window system places both on the same screen.

We can divide this work into two kinds. The first is producing images: the map app draws roads and landmarks, while the media app draws buttons and playback information. Each app makes OpenGL requests, and Mesa prepares GPU work to write the result into that app's buffer. We call this work of producing pixels rendering.

The second kind is putting those images on the screen. For example, we may want the map in the background and the media window in the upper-right corner. The window system sets their positions and sizes, combines their content, and sends the result to the screen. We call this display. As part of this process, the compositor also does rendering when it draws the app images into the combined picture.

When an app is ready to submit an update, it does a buffer swap through EGL. This asks Mesa's Wayland implementation to submit a description of the image resource and select it as the window content. The server then knows which image each window should show.

The compositor uses these two images as source textures and issues its own GL work from its own context. Following the window layout, the GPU draws the map in the background and the media interface in the upper-right corner, all into one output buffer. Once the display system sends that result to the screen, the user can see both apps.

In Unified HMI, the receiver's GPU runs the drawing work from both the app and wlproxy. Let's look at how they pass images between them.


## 10｜How the app, wlproxy, and receiver work together

[![How the app, wlproxy, and receiver work together](assets/tracing-frame/10.png)](assets/tracing-frame/10.excalidraw)

Back in Unified HMI, we can follow the drawing work in three stages. First, the app draws its own window image. Second, wlproxy reads that image and produces its own combined output. Third, rvgpu-renderer combines images at the receiver using DDFW's layout to produce the local screen content. Each stage has its own GL context, and the image produced by one stage becomes a source for the stage that follows.

Both the app and wlproxy issue GL work on the sender. The purple and green RVGPU paths carry it to the receiver's GPU. That GPU updates both the app's source image and wlproxy's combined output.

The first image handoff is the blue Wayland arrow on the left. When the app submits its frame, it gives wlproxy a reference to the image along with the window state. After importing the image, wlproxy can use it as a source for its own drawing work.

The second handoff passes wlproxy's output to the receiver's composition program. Through the virtual display settings, wlproxy selects which image this connection should use as its output. The rendering worker handling that connection on the receiver then passes the selected image to the receiver's composition program. This program combines the images from all the connections into one output, using DDFW's layout sent along the cyan path at the bottom.

That output becomes the content of the composition program's own window. It follows the blue arrow on the right to the local Wayland compositor, which completes the local composition and display.


## 11｜Demo: apps across two screens

[![Demo: apps across two screens](assets/demo/four-vm-demo-poster.jpg)](assets/demo/four-vm-demo.mp4)

We use four VMs to run this setup. Let's watch a recording of the demo first.

The two QEMU windows at the top show the display output of VM three and VM four. The middle row shows the renderer terminals on these two receivers. The bottom row shows the app terminals on VM one and VM two. In the recording, you can see both apps cross the boundary between the screens.


## 12｜Demo setup: four VMs, two screens, and the host GPU

[![Demo setup: four VMs, two screens, and the host GPU](assets/tracing-frame/12.png)](assets/tracing-frame/12.excalidraw)

The four VMs in the recording all run under QEMU on the same host. VM one runs app A and the DDFW master, while VM two runs app B. Each app has its own wlproxy, loopback virtual GPU device, and proxy. Both proxies connect to VM three and VM four, so both receivers get the same two sources.

VM three and VM four each run rvgpu-renderer, with two rendering workers per receiver. Each worker handles one app's connection and passes its output to a composition program in the same VM. This program combines the images into the local frame. The two screens sit side by side and form one virtual screen. VM three shows the left side, and VM four shows the right. When an app crosses the boundary, each receiver displays its part of the image.

The receivers are also VMs, so they use the host GPU through QEMU's virtual GPU. The receiver's virglrenderer first turns the incoming VirGL commands into GL work. Mesa inside the VM encodes that work as commands and sends them to QEMU's VirtIO-GPU GL device. QEMU on the host then uses its own virglrenderer to process the commands and pass the work to the physical GPU.


## 13｜Step 1: the app updates an image with its GL context

[![Step 1: the app updates an image with its GL context](assets/tracing-frame/13.png)](assets/tracing-frame/13.excalidraw)

We start with the app changing the color of one area. Before sending any GL work, the app uses EGL to prepare a GL context and a drawing buffer for its window. It then selects the current context and the image it wants to draw into.

In this remote rendering setup, Mesa prepares the buffer by asking the receiver to create an image resource through the virtual GPU path. The sender keeps a local buffer object. The receiver creates the resource where the GPU stores and updates the pixels. A resource ID lets Mesa and the receiver refer to the same image. Once the app selects its drawing buffer on the sender, later commands can use that ID to tell the receiver which image to update.

With the drawing target ready, the app can update its content. In this example, it enables GL's rectangular clipping, selects the area to update, and sets the clear color. It then asks GL to clear the color buffer, filling the selected area with that color. Mesa, loaded in the app process, turns these GL calls into commands the virtual GPU can accept.


## 14｜Step 2: Mesa encodes GL work as VirGL commands

[![Step 2: Mesa encodes GL work as VirGL commands](assets/tracing-frame/14.png)](assets/tracing-frame/14.excalidraw)

When Mesa receives these GL calls, it checks the arguments and the current GL state. It then turns the update into Gallium operations, using the color, the clipped area, and the image attached to the framebuffer. Gallium is Mesa's internal graphics interface for drivers. The VirGL driver uses this interface to handle the work.

For our partial clear, Mesa turns the update into a rectangle draw and passes it to the VirGL driver through Gallium. The driver writes the shaders, state, and draw commands into a command buffer using the VirGL format. The receiver can then use these commands to make the same image update.

When Mesa is ready to submit this work, it asks the VirGL driver through Gallium to submit the commands collected so far. After the driver prepares the command buffer, Mesa uses the DRM interface to ask the Linux kernel to execute it.


## 15｜Step 3: Linux prepares the device request

[![Step 3: Linux prepares the device request](assets/tracing-frame/15.png)](assets/tracing-frame/15.excalidraw)

This command buffer goes through the Linux kernel before it reaches the virtual GPU. Mesa gives the kernel the buffer's address and length, along with the resources used by this work, through a DRM execution request. The kernel's virtio-gpu driver checks those resources and handles the synchronization needed to submit the work.

The driver then packages the work as a device request to submit three-D commands. This request contains the context ID and the VirGL command data. The driver places it in the VirtIO control queue and notifies the device at the other end of the queue.


## 16｜rvgpu-proxy connects the virtual GPU to a remote renderer

[![rvgpu-proxy connects the virtual GPU to a remote renderer](assets/tracing-frame/16.png)](assets/tracing-frame/16.excalidraw)

Once the driver puts the request in the device queue, virtio-loopback uses the kernel's event notification mechanism to wake rvgpu-proxy in user space. The proxy uses the memory mapping provided by loopback to read requests from that same queue. It then sends them over the network to the receiver's renderer. The receiver gets the device request we just prepared, with the app's VirGL commands inside.

The queue in this diagram is on the sender, shared by the kernel driver and the proxy. The proxy also takes replies from the receiver and puts them back in the device queue. If a request asks to wait for the GPU to finish, the proxy waits for a completion message from the receiver before replying to the driver. The work waiting for that reply can then continue.


## 17｜Step 4: the receiver GPU runs the app's work

[![Step 4: the receiver GPU runs the app's work](assets/tracing-frame/17.png)](assets/tracing-frame/17.excalidraw)

At the receiver, the rendering worker for this connection reads the request. It takes the VirGL commands, the context ID, and the command length, and passes them to virglrenderer.

virglrenderer uses the context ID to select the context and its drawing state. It then uses the resource IDs in the commands to find the target image that the receiver created earlier.

virglrenderer turns the commands into local GL work, and the receiver GPU updates the pixels in that resource. In this remote rendering path, the app's buffer object stays on the sender, while the pixels drawn by the GPU are stored in the matching image resource on the receiver.

Now we return to the sender to see how the app uses Wayland to tell wlproxy which buffer to use as its window content.


## 18｜Step 5: the app's swap submits an image to wlproxy

[![Step 5: the app's swap submits an image to wlproxy](assets/tracing-frame/18.png)](assets/tracing-frame/18.excalidraw)

The app calls eglSwapBuffers to ask EGL to submit the drawing result. Since the app is drawing into a Wayland window, Mesa's Wayland platform code sends the update to wlproxy on the app's behalf.

Mesa first submits the GL work collected so far, then selects the back buffer for this update. This is the drawing buffer that was already prepared for GL to update. To identify it in the Wayland protocol, Mesa creates or reuses a Wayland buffer object. It can then use that object to specify the window's new content.

Here we use DMA-BUF, which lets processes on the same Linux host share a buffer. Mesa passes wlproxy a file descriptor for this buffer. A file descriptor, or FD, is a number a process uses to access the buffer. Mesa also sends the image size, pixel format, the number of bytes in each row, and the starting offset. These details tell wlproxy how to read the buffer.

The app and wlproxy both run on the sender, so this handoff uses their local Wayland connection. With the FD, wlproxy gets a reference to the same virtual GPU buffer. That buffer maps to the image resource on the receiver.

With the Wayland buffer object ready, Mesa sends an attach request to select the buffer for this surface, then a commit request to submit the update. wlproxy uses these requests to prepare its composition work.


## 19｜Step 6: wlproxy imports the app's image

[![Step 6: wlproxy imports the app's image](assets/tracing-frame/19.png)](assets/tracing-frame/19.excalidraw)

The app's Mesa has now passed the DMA-BUF FD and the image details to wlproxy over their local Wayland connection. wlproxy imports the buffer through EGL. During the import, Mesa in the wlproxy process uses the FD to find the same buffer in the sender's kernel and looks up its remote resource ID. The app's drawing commands and wlproxy's later sampling commands can then refer to the same image resource on the receiver.

The EGLImage shown here keeps a reference to the imported image. wlproxy then makes its source texture refer to that image. When wlproxy needs to read the app's content, Mesa writes the source resource ID into the commands. The receiver GPU can use that ID to read the pixels already stored there.


## 20｜wlproxy turns app content into its own output

[![wlproxy turns app content into its own output](assets/tracing-frame/20.png)](assets/tracing-frame/20.excalidraw)

With a texture ready to read the app's image, wlproxy still needs to know which window should use this content. When the app's Mesa submits the buffer, it also identifies the surface to update. The app created that surface earlier, and wlproxy already keeps its state. When the request arrives, the Wayland library uses the specified surface to call the right request handler.

When wlproxy handles the attach request, it records the buffer and its imported image in that surface's state. When the commit request submits the update, wlproxy sets the surface's source texture. Its composition work can then sample the image submitted in this update.

Once the surfaces have their source textures, wlproxy uses its own GL context to draw those images into an output buffer that it manages. This produces wlproxy's composition output, shown at the bottom right of the diagram.


## 21｜Step 7: wlproxy sends GL work to compose its output

[![Step 7: wlproxy sends GL work to compose its output](assets/tracing-frame/21.png)](assets/tracing-frame/21.excalidraw)

To compose its output, wlproxy goes through the surfaces, finds the textures it can use, and sets the source images, vertices, and drawing state. For each app image, wlproxy uses four vertices to describe a rectangle in its output buffer. The vertex coordinates set the rectangle's position and size. The texture coordinates tell the shader which part of the source image to read at each point in that rectangle. The shader samples colors from the source texture using those coordinates, and the GPU writes the result into the matching area of the output.

wlproxy sends this GL work through its own context. The work passes through Mesa's VirGL driver, then follows the virtual GPU, loopback, and proxy path over the network to the receiver. The receiver GPU runs the commands, reads the app's source pixels, and writes the composition result into the output buffer used by wlproxy.


## 22｜Step 8: wlproxy selects the virtual output

[![Step 8: wlproxy selects the virtual output](assets/tracing-frame/22.png)](assets/tracing-frame/22.excalidraw)

After wlproxy sends its composition work, it uses EGL swap to submit the result to its display backend. We use the DRM and GBM backend here. GBM is a user-space library from Mesa. It allocates and manages buffers for GPU rendering and display. KMS is the display control interface in the Linux kernel's DRM subsystem. A program uses KMS to set a display mode, such as the resolution, and choose a framebuffer for an output. On the sender, wlproxy uses this interface to control the virtual GPU's display output.

First, wlproxy gets the submitted front buffer from GBM, then creates or reuses a DRM framebuffer for that buffer. The buffer holds the composition result. The framebuffer records a reference to the buffer, along with display information such as its size and pixel format. With this information, wlproxy can use KMS to select the image for display.

When wlproxy first sets up the virtual output, it selects a display mode and a framebuffer. After it draws a new result in another framebuffer, it requests a page flip so the virtual output uses the new image.

The Linux virtio-gpu driver updates the display state for these requests. When the framebuffer or source region changes, the driver sends the SET_SCANOUT command shown here. This command selects an image resource for a virtual output. When the image content changes, the driver sends RESOURCE_FLUSH to tell the receiver that the resource has new content. Both commands are sent as virtio-gpu messages through loopback and proxy to the receiver.


## 23｜Step 9: The receiver records which image to use

[![Step 9: The receiver records which image to use](assets/tracing-frame/23.png)](assets/tracing-frame/23.excalidraw)

The rendering worker for this connection handles these two messages when they reach the receiver. The receiver holds the app's source image, wlproxy's composition output, and other graphics resources. The worker follows the sender's choice and records which image each virtual output uses. It can then pass the selected image to the receiver's composition program.

The receiver keeps a record for each virtual display output, called a scanout in the code. When the worker receives SET_SCANOUT, it uses the output number to find that record. It then uses the image resource number in the message to ask virglrenderer for the texture and its size. The worker saves these details together with the source region. This record tells it which image the output uses and which part of the image to read.

When RESOURCE_FLUSH arrives, its resource number tells the worker which image has changed. The worker checks the output records for that number, finds the virtual outputs using this image, and prepares to pass the updated content to the receiver's composition program.


## 24｜rvgpu-renderer runs remote work and combines the results

[![rvgpu-renderer runs remote work and combines the results](assets/tracing-frame/24.png)](assets/tracing-frame/24.excalidraw)

Once the worker has selected this connection's output, it passes the image to the receiver's composition program. In our demo, the proxies for app A and app B both connect to VM three and VM four. So each receiver has two rendering workers, one for app A's connection and one for app B's connection.

Take VM three as an example. The worker for app A gets wlproxy A's composition output, and the worker for app B gets wlproxy B's composition output. These two workers and the receiver's composition program run as three separate processes in VM three. They pass images through shared buffers. The composition program reads both sources and follows DDFW's layout to draw VM three's screen.

VM four also has two rendering workers and one composition program. It follows the same process to draw its own screen. Each receiver combines the images from both apps. VM three shows the left side of the virtual screen, and VM four shows the right side.


## 25｜Step 10: The worker copies the image and signals completion

[![Step 10: The worker copies the image and signals completion](assets/tracing-frame/25.png)](assets/tracing-frame/25.excalidraw)

To pass an image through a shared buffer, the worker and the composition program first need access to the same storage. If there is no buffer yet, or the output size changes, the worker asks the composition program to allocate one of the right size. In the hardware sharing path, the composition program creates a DMA-BUF and a texture for accessing its image. It then sends the worker a file descriptor that refers to that DMA-BUF. The worker imports it, so its own GL objects can access the same storage. Later updates can reuse the buffer as long as the size stays the same.

For each image update on this path, the worker asks the GPU to copy wlproxy's composition result into the selected shared buffer. After sending the copy command, the worker creates a GL fence. You can think of the fence as a completion marker placed after this batch of GPU work. Once the GPU reaches that marker, the worker knows the copy is done and the receiver's composition program can read the new pixels.

The worker then sends a completion notice with the virtual output number, the shared buffer number, and the image size. The composition program uses these details to select the source image that is ready to read. In the software sharing path, the two processes pass pixels through shared memory. A completion notice tells the composition program which content has been updated in that path too.

With the image ready to read, the composition program still needs to know which part to use and where to draw it. DDFW provides this layout.


## 26｜DDFW turns the overall layout into a layout for each receiver

[![DDFW turns the overall layout into a layout for each receiver](assets/tracing-frame/26.png)](assets/tracing-frame/26.excalidraw)

To decide where each image appears, DDFW places the receivers' screens in one coordinate space, called the virtual screen. The master keeps each app's position and size in this space. It uses the display area assigned to each receiver to prepare settings for that node's DDFW worker.

The DDFW worker on each receiver turns these settings into the source and destination rectangles used by the composition program. The source rectangle selects which part of wlproxy's output to read. The destination rectangle sets where that part appears on the local screen and how large it is.

In this example, the two screens sit side by side, and the app spans their boundary. On the left receiver, the source rectangle selects the left half of the app's image. Its destination rectangle places that half near the right edge of the left screen. On the right receiver, the source rectangle selects the right half of the image, and its destination rectangle places that half near the left edge of the right screen. The two parts meet at the screen boundary and form one complete app image.


## 27｜Step 11: DDFW sends the layout to each receiver

[![Step 11: DDFW sends the layout to each receiver](assets/tracing-frame/27.png)](assets/tracing-frame/27.excalidraw)

After the DDFW worker calculates the source and destination rectangles for a receiver, it sends them to the receiver's composition program over a local layout connection. The message also includes the source number and whether it should be visible. The composition program saves this layout and continues to use it as new images arrive.

When we move or resize an app, DDFW sends a new layout, and the composition program updates its saved settings. The app can keep drawing new images while DDFW changes where those images appear and how large they are.


## 28｜Step 12: The receiver combines images using the layout

[![Step 12: The receiver combines images using the layout](assets/tracing-frame/28.png)](assets/tracing-frame/28.excalidraw)

After receiving completion notices from the rendering workers, the receiver's composition program selects the source textures that are ready, following the layout it has saved. It uses its own GL context to send the composition work. The GPU crops and scales the source images using that layout, then draws the results into one output buffer.

This buffer becomes the content of the composition program's own window and goes to the local Wayland compositor.


## 29｜Step 13: The receiver submits its image to local Wayland

[![Step 13: The receiver submits its image to local Wayland](assets/tracing-frame/29.png)](assets/tracing-frame/29.excalidraw)

The receiver's composition program is a local Wayland client. It uses EGL swap to submit its window content. Mesa's Wayland implementation then sends a reference to the image, together with the window update, to the local Wayland compositor.

The local Wayland compositor places this window in the local frame according to the receiver's window and output settings. Its display backend then uses DRM/KMS to select the output buffer for the display device to read. The display device reads those pixels, and the updated content appears on VM three's or VM four's screen.


## 30｜The complete path: rendering, composition, and display

[![The complete path: rendering, composition, and display](assets/tracing-frame/30.png)](assets/tracing-frame/30.excalidraw)

We have followed the app's drawing work all the way to the receiver's screen. In the full architecture, we can see how the three rendering stages work together. The app, wlproxy, and the receiver's composition program each send work through their own GL context. They update the app's image, wlproxy's composition output, and the receiver's final frame. The receiver executes all this GL work. The image drawn by one stage becomes a source for the following stage to sample.

DDFW uses the source and destination rectangles to decide which part each receiver reads and where it appears.

By following one frame, we can see what work each component sends, which image that work updates, and how another stage uses the result. This is how Unified HMI connects rendering, composition, and display.


## 31｜Keywords for further reading

[![Keywords for further reading](assets/tracing-frame/31.png)](assets/tracing-frame/31.excalidraw)

Today, we followed one frame to see how the components work together. The full graphics stack is complex. Since the goal was to give you the big picture, we left out many details at each layer.

To learn more, you can follow the four topics on this slide. The first is how graphics commands reach the receiver. The second is how apps talk to the window system through Wayland. The third is how images are shared and synchronized. The fourth is how a buffer reaches the screen. The slide lists keywords for each topic, so you can explore the parts that interest you.


## 32｜Q&A

[![Q&A](assets/tracing-frame/32.png)](assets/tracing-frame/32.excalidraw)

That's all for today. You can find today's transcript, slides, and demo code at the link on this slide. Thank you.
