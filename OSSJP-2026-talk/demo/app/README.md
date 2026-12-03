# Trace App

The demo's C11 Wayland/EGL/OpenGL ES 2 client. `trace-a` and `trace-b` run the same
binary with different names. Each creates a 480×360 window, draws its own bitmap
text, and logs input, draw, swap, and frame callback events as JSONL.

The demo launcher builds and starts this app. For app-only development, run from
the demo directory:

```sh
cmake -S app -B .work/app-build -DCMAKE_BUILD_TYPE=Release
cmake --build .work/app-build -j2
```

Build dependencies: C11 compiler, CMake, pkg-config, Wayland client/EGL development
files, EGL, GLESv2, wayland-protocols, and wayland-scanner.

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

`app-state.h` contains the frame queue, input, and marker rules.
`trace-app.c` contains rendering, Wayland callbacks, JSON events, and socket I/O.
