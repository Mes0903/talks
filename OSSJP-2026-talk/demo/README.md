# Four-VM Unified HMI demo

Run two apps on VM1 and VM2, then display them across two screens on VM3 and VM4.
VM1 also runs the DDFW master. All four VMs run a DDFW worker. The receiver VMs
use the host GPU through QEMU's VirtIO-GPU GL device.

## Requirements

Use an x86-64 Linux desktop with KVM enabled and access to `/dev/kvm` and a GPU
render device. QEMU needs GTK and OpenGL support. The four VMs use 5 GiB of RAM
in total, with additional memory needed for your desktop and QEMU.

On Ubuntu or Debian, install the host tools:

```sh
sudo apt update
sudo apt install python3 git openssh-client cloud-image-utils \
  qemu-system-x86 qemu-system-gui qemu-utils xterm
```

The [QEMU GUI package](https://packages.ubuntu.com/noble/qemu-system-gui) includes
the GTK display support and depends on the OpenGL modules. Your user needs KVM
access, usually through membership in the `kvm` group.

The first run needs internet access. The launcher downloads an Ubuntu 24.04
cloud image and the four upstream projects listed in [sources.json](sources.json).
It applies the patches and installs the build dependencies inside each VM.

## Run the demo

Clone this repository and start the demo from this directory:

```sh
git clone https://github.com/Mes0903/talks.git
cd talks/OSSJP-2026-talk/demo
python3 demo.py start
```

Wait for `Ready` in the terminal. You will see two QEMU display windows and four
log terminals. The apps start with their animation paused. Click either app and
watch the input and drawing logs in the VM1 or VM2 terminal.

Move App A across the screen boundary, then to the right or left screen:

```sh
python3 demo.py move trace-a bridge
python3 demo.py move trace-a right
python3 demo.py move trace-a left
```

Use `trace-b` to move App B. The `scaled` destination shows an app at half size.
To open a VM shell, run `python3 demo.py ssh 1`. To reopen its log stream, run
`python3 demo.py terminal 1`. VM numbers range from 1 to 4.

Stop the four VMs:

```sh
python3 demo.py stop
```

The launcher keeps the VM disks in `.work/` and reuses the installed software on
later runs. To apply source changes, rebuild the software inside the VMs.

## Files and folders

| Path | Purpose |
| --- | --- |
| [app/](app/) | The C demo app. App A and App B use the same executable with different names. |
| [config/](config/) | DDFW settings for the nodes, app launch commands, screens, and layout destinations. |
| [guest/](guest/) | Scripts that install and build software inside the VMs, plus the app launcher and Weston settings. |
| [guest/services/](guest/services/) | systemd services for the DDFW master, workers, and receiver Weston sessions. |
| [patches/](patches/) | Fixes applied to the downloaded wlproxy and RVGPU sources for compilation and pointer coordinates. |
| `.work/` | Generated downloads, upstream source copies, VM disks, and logs. Ignored by Git. |
| `__pycache__/` | Python's generated cache. Ignored by Git. |
| [demo.py](demo.py) | The host launcher. Starts and stops QEMU, installs guest software, and sends DDFW layout commands. |
| [sources.json](sources.json) | Upstream repository URLs, pinned commits, and patches. |

## App development

The demo app is a C11 client that uses Wayland, EGL, and OpenGL ES 2. `trace-a`
and `trace-b` run the same binary with different names. Each creates a 480×360
window, draws its own bitmap text, and logs input, draw, swap, and frame callback
events as JSONL.

The demo launcher builds and starts this app. For app-only development, run from
the demo directory:

```sh
cmake -S app -B .work/app-build -DCMAKE_BUILD_TYPE=Release
cmake --build .work/app-build -j2
```

Building the app on the host requires a C11 compiler, CMake, pkg-config, Wayland
client and EGL development files, EGL, GLESv2, wayland-protocols, and
wayland-scanner. The full demo installs these dependencies inside the VMs.

For a direct launch on an existing Wayland display:

```sh
.work/app-build/trace-app \
  --app-name trace-a --vm-name uhmi-vm1 --run-id example \
  --control-socket "$XDG_RUNTIME_DIR/trace-a.control" --paused
```

`WAYLAND_DISPLAY`, `XDG_RUNTIME_DIR`, and the EGL driver environment are inherited.
`READY` records the actual EGL vendor and GL renderer. The app uses one outstanding
Wayland frame callback and limits animation to one frame every 50 ms.

The control socket accepts one newline-terminated JSON request per connection:

```json
{"command":"pause"}
{"command":"step"}
{"command":"animate"}
{"command":"status"}
```

The first frame renders even when paused. Each `step` queues one frame. Pointer
presses increment the click count and request a redraw; key presses request a
redraw. Releases are logged. The app creates a private control socket and removes
only the socket inode it owns when it exits.

Both 240-pixel halves carry a complete marker: four rows of 32 bits encode the
low and high halves of `frame_seq`, then `click_count`. White means 1; bit 0 is
leftmost. Sample cell centers at `(16 + 240*half + 6*bit + 3, 248 + 16*row + 6)`.
The four colored corners locate the window in a screenshot. A callback or swap
return alone does not establish that the frame is visible.

[app-state.h](app/app-state.h) contains the frame queue, input, and marker rules.
[trace-app.c](app/trace-app.c) contains rendering, Wayland callbacks, JSON events,
and socket I/O.
