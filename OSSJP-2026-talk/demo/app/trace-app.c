#include "app-state.h"
#include "xdg-shell-client-protocol.h"
#include <EGL/egl.h>
#include <GLES2/gl2.h>
#include <wayland-client.h>
#include <wayland-egl.h>
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <poll.h>
#include <signal.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <time.h>
#include <unistd.h>

#define WIDTH 480
#define HEIGHT 360
#define CLIENTS 16

/* Each nonblocking connection owns one newline-framed request and response. */
struct client {
  int fd;
  size_t used;
  size_t sent;
  size_t length;
  char input[1024];
  char output[1024];
};

struct app {
  const char *name;
  const char *vm;
  const char *run;
  const char *socket_path;
  char boot_id[80];

  struct app_state state;
  uint64_t event_seq;
  uint64_t input_seq;
  uint64_t draw_input_seq;
  double x;
  double y;
  bool configured;
  bool running;

  bool socket_owned;
  int server;
  struct stat socket_stat;
  struct client clients[CLIENTS];

  struct wl_display *display;
  struct wl_registry *registry;
  struct wl_compositor *compositor;
  struct xdg_wm_base *wm;
  struct wl_seat *seat;
  struct wl_pointer *pointer;
  struct wl_keyboard *keyboard;
  struct wl_surface *surface;
  struct xdg_surface *xdg_surface;
  struct xdg_toplevel *toplevel;
  struct wl_callback *callback;
  struct wl_egl_window *window;

  EGLDisplay egl_display;
  EGLContext context;
  EGLSurface egl_surface;
};

static volatile sig_atomic_t interrupted;

static void on_signal(int number)
{
  (void) number;
  interrupted = 1;
}

static uint64_t clock_ns(clockid_t clock)
{
  struct timespec t;
  if (clock_gettime(clock, &t)) {
    perror("clock_gettime");
    exit(1);
  }
  return (uint64_t) t.tv_sec * UINT64_C(1000000000) + (uint64_t) t.tv_nsec;
}

static void json_string(FILE *out, const char *s)
{
  if (!s)
    s = "unavailable";
  fputc('"', out);
  for (; *s; s++) {
    unsigned char c = (unsigned char) *s;
    if (c == '"' || c == '\\') {
      fputc('\\', out);
      fputc(c, out);
    }
    else if (c < 32)
      fprintf(out, "\\u%04x", c);
    else
      fputc(c, out);
  }
  fputc('"', out);
}

static void event_prefix(struct app *a, const char *name)
{
  /* IDs identify this run/process; Wayland IDs and EGL handles are local. */
  fputs("{\"run_id\":", stdout);
  json_string(stdout, a->run);
  fputs(",\"vm\":", stdout);
  json_string(stdout, a->vm);
  fputs(",\"app_name\":", stdout);
  json_string(stdout, a->name);
  fputs(",\"boot_id\":", stdout);
  json_string(stdout, a->boot_id);
  fprintf(stdout, ",\"component\":\"trace-app\",\"pid\":%ld,\"tid\":%ld,\"local_event_seq\":%" PRIu64 ",\"monotonic_ns\":%" PRIu64 ",\"realtime_ns\":%" PRIu64
                  ",\"event\":\"%s\""
                  ",\"frame_seq\":%" PRIu64 ",\"click_count\":%" PRIu64 ",\"wl_surface_id\":%u,\"egl_context\":\"0x%" PRIxPTR "\"",
          (long) getpid(), (long) getpid(), ++a->event_seq, clock_ns(CLOCK_MONOTONIC), clock_ns(CLOCK_REALTIME),
          name, a->state.frame_seq, a->state.click_count,
          a->surface ? wl_proxy_get_id((struct wl_proxy *) a->surface) : 0, (uintptr_t) a->context);
}

static void event(struct app *a, const char *name, const char *details)
{
  event_prefix(a, name);
  fprintf(stdout, "%s}\n", details ? details : "");
  fflush(stdout);
}

static void rect(int x, int y, int w, int h, float r, float g, float b)
{
  glScissor(x, HEIGHT - y - h, w, h);
  glClearColor(r, g, b, 1);
  glClear(GL_COLOR_BUFFER_BIT);
}

/* Five columns, seven low-to-high row bits. The displayed alphabet is deliberately small. */
static const unsigned char *glyph(char c)
{
  static const unsigned char letters[][5] = {
    {0x7e, 0x11, 0x11, 0x11, 0x7e},  // A
    {0x7f, 0x49, 0x49, 0x49, 0x36},  // B
    {0x3e, 0x41, 0x41, 0x41, 0x22},  // C
    {0x7f, 0x41, 0x41, 0x22, 0x1c},  // D
    {0x7f, 0x49, 0x49, 0x49, 0x41},  // E
    {0x7f, 9, 9, 9, 1},  // F
    {0x3e, 0x41, 0x49, 0x49, 0x7a},  // G
    {0x7f, 8, 8, 8, 0x7f},  // H
    {0, 0x41, 0x7f, 0x41, 0},  // I
    {0x20, 0x40, 0x41, 0x3f, 1},  // J
    {0x7f, 8, 0x14, 0x22, 0x41},  // K
    {0x7f, 0x40, 0x40, 0x40, 0x40},  // L
    {0x7f, 2, 0xc, 2, 0x7f},  // M
    {0x7f, 4, 8, 0x10, 0x7f},  // N
    {0x3e, 0x41, 0x41, 0x41, 0x3e},  // O
    {0x7f, 9, 9, 9, 6},  // P
    {0x3e, 0x41, 0x51, 0x21, 0x5e},  // Q
    {0x7f, 9, 0x19, 0x29, 0x46},  // R
    {0x46, 0x49, 0x49, 0x49, 0x31},  // S
    {1, 1, 0x7f, 1, 1},  // T
    {0x3f, 0x40, 0x40, 0x40, 0x3f},  // U
    {0x1f, 0x20, 0x40, 0x20, 0x1f},  // V
    {0x3f, 0x40, 0x38, 0x40, 0x3f},  // W
    {0x63, 0x14, 8, 0x14, 0x63},  // X
    {7, 8, 0x70, 8, 7},  // Y
    {0x61, 0x51, 0x49, 0x45, 0x43}  // Z
  };
  static const unsigned char digits[][5] = {
    {0x3e, 0x51, 0x49, 0x45, 0x3e},  // 0
    {0, 0x42, 0x7f, 0x40, 0},  // 1
    {0x42, 0x61, 0x51, 0x49, 0x46},  // 2
    {0x21, 0x41, 0x45, 0x4b, 0x31},  // 3
    {0x18, 0x14, 0x12, 0x7f, 0x10},  // 4
    {0x27, 0x45, 0x45, 0x45, 0x39},  // 5
    {0x3c, 0x4a, 0x49, 0x49, 0x30},  // 6
    {1, 0x71, 9, 5, 3},  // 7
    {0x36, 0x49, 0x49, 0x49, 0x36},  // 8
    {6, 0x49, 0x49, 0x29, 0x1e}  // 9
  };
  static const unsigned char dash[5] = {8, 8, 8, 8, 8};
  static const unsigned char dot[5] = {0, 0x60, 0x60, 0, 0};
  static const unsigned char blank[5] = {0};

  if (c >= 'a' && c <= 'z')
    c -= 'a' - 'A';
  if (c >= 'A' && c <= 'Z')
    return letters[c - 'A'];
  if (c >= '0' && c <= '9')
    return digits[c - '0'];
  return c == '-' ? dash : c == '.' ? dot
                                    : blank;
}

static void text(int x, int y, const char *s, int scale)
{
  for (; *s; s++, x += 6 * scale) {
    const unsigned char *g = glyph(*s);
    for (int col = 0; col < 5; col++)
      for (int row = 0; row < 7; row++)
        if (g[col] & (1 << row))
          rect(x + col * scale, y + row * scale, scale, scale, 1, 1, 1);
  }
}

static void paint(struct app *a)
{
  char line[96];
  glViewport(0, 0, WIDTH, HEIGHT);
  glEnable(GL_SCISSOR_TEST);
  rect(0, 0, WIDTH, HEIGHT, 0.04f, 0.05f, 0.08f);

  rect(0, 0, 40, 40, 1, 0, 0);
  rect(440, 0, 40, 40, 0, 1, 0);
  rect(0, 320, 40, 40, 0, 0, 1);
  rect(440, 320, 40, 40, 1, 1, 0);

  rect(48, 8, 384, 28, !strcmp(a->name, "trace-a") ? 0.4f : 0.08f, 0.12f, !strcmp(a->name, "trace-b") ? 0.5f : 0.08f);
  text(60, 14, a->name, 2);
  text(28, 54, a->vm, 3);
  snprintf(line, sizeof line, "FRAME %" PRIu64, a->state.frame_seq);
  text(28, 96, line, 2);
  snprintf(line, sizeof line, "CLICKS %" PRIu64, a->state.click_count);
  text(28, 128, line, 2);
  snprintf(line, sizeof line, "X %.1f Y %.1f", a->x, a->y);
  text(28, 160, line, 2);
  text(28, 200, a->state.paused ? "PAUSED" : "ANIMATE", 2);

  /* Duplicate all 128 marker bits so either clipped half stays decodable. */
  for (unsigned half = 0; half < 2; half++) {
    rect(12 + (int) half * 240, 242, 200, 72, 0.25f, 0.1f, 0.4f);
    for (unsigned row = 0; row < 4; row++)
      for (unsigned bit = 0; bit < 32; bit++) {
        float c = app_marker_bit(a->state.frame_seq, a->state.click_count, row, bit) ? 1 : 0;
        rect(16 + (int) half * 240 + (int) bit * 6, 248 + (int) row * 16, 6, 12, c, c, c);
      }
  }
}

static void frame_done(void *data, struct wl_callback *callback, uint32_t time)
{
  struct app *a = data;
  char detail[128];
  uint32_t id = wl_proxy_get_id((struct wl_proxy *) callback);
  wl_callback_destroy(callback);
  a->callback = NULL;
  app_state_done(&a->state);
  snprintf(detail, sizeof detail, ",\"callback_time_ms\":%u,\"callback_id\":%u", time, id);
  event(a, "FRAME_CALLBACK", detail);
}

static const struct wl_callback_listener frame_listener = {.done = frame_done};

static bool draw(struct app *a, uint64_t now)
{
  app_state_submit(&a->state, now);
  char detail[160];
  snprintf(detail, sizeof detail, ",\"cause\":\"%s\",\"input_event_seq\":%" PRIu64,
           a->input_seq != a->draw_input_seq ? "input" : "scheduled", a->input_seq);
  a->draw_input_seq = a->input_seq;
  event(a, "DRAW", detail);
  paint(a);

  /* The request joins EGL's surface commit; allow only one pending callback. */
  a->callback = wl_surface_frame(a->surface);
  uint32_t callback_id = wl_proxy_get_id((struct wl_proxy *) a->callback);
  wl_callback_add_listener(a->callback, &frame_listener, a);

  if (!eglSwapBuffers(a->egl_display, a->egl_surface)) {
    fprintf(stderr, "eglSwapBuffers failed: 0x%x\n", eglGetError());
    return false;
  }
  snprintf(detail, sizeof detail, ",\"callback_id\":%u", callback_id);
  event(a, "SWAP_RETURN", detail);
  return true;
}

static void pointer_enter(void *data, struct wl_pointer *p, uint32_t serial, struct wl_surface *surface, wl_fixed_t x, wl_fixed_t y)
{
  (void) p;
  (void) serial;
  (void) surface;
  struct app *a = data;
  a->x = wl_fixed_to_double(x);
  a->y = wl_fixed_to_double(y);
}

static void pointer_leave(void *d, struct wl_pointer *p, uint32_t s, struct wl_surface *w)
{
  (void) d;
  (void) p;
  (void) s;
  (void) w;
}

static void pointer_motion(void *data, struct wl_pointer *p, uint32_t time, wl_fixed_t x, wl_fixed_t y)
{
  (void) p;
  (void) time;
  struct app *a = data;
  a->x = wl_fixed_to_double(x);
  a->y = wl_fixed_to_double(y);
}

static void pointer_button(void *data, struct wl_pointer *p, uint32_t serial, uint32_t time, uint32_t button, uint32_t state)
{
  (void) p;
  struct app *a = data;
  char detail[256];
  /* Releases are logged; only presses change state and identify a later draw. */
  app_state_button(&a->state, state == WL_POINTER_BUTTON_STATE_PRESSED);
  if (state == WL_POINTER_BUTTON_STATE_PRESSED)
    a->input_seq = a->event_seq + 1;
  snprintf(detail, sizeof detail, ",\"device\":\"pointer\",\"serial\":%u,\"time_ms\":%u,\"button\":%u,\"state\":%u,\"x\":%.3f,\"y\":%.3f", serial, time, button, state, a->x, a->y);
  event(a, "INPUT", detail);
}

static void pointer_axis(void *d, struct wl_pointer *p, uint32_t t, uint32_t axis, wl_fixed_t value)
{
  (void) d;
  (void) p;
  (void) t;
  (void) axis;
  (void) value;
}

static const struct wl_pointer_listener pointer_listener = {.enter = pointer_enter, .leave = pointer_leave, .motion = pointer_motion, .button = pointer_button, .axis = pointer_axis};

static void keymap(void *d, struct wl_keyboard *k, uint32_t format, int fd, uint32_t size)
{
  (void) d;
  (void) k;
  (void) format;
  (void) size;
  close(fd);
}

static void keyboard_enter(void *d, struct wl_keyboard *k, uint32_t s, struct wl_surface *w, struct wl_array *keys)
{
  (void) d;
  (void) k;
  (void) s;
  (void) w;
  (void) keys;
}

static void keyboard_leave(void *d, struct wl_keyboard *k, uint32_t s, struct wl_surface *w)
{
  (void) d;
  (void) k;
  (void) s;
  (void) w;
}

static void keyboard_key(void *data, struct wl_keyboard *k, uint32_t serial, uint32_t time, uint32_t key, uint32_t state)
{
  (void) k;
  struct app *a = data;
  char detail[180];
  /* Preserve raw evdev codes; no keymap, text input, or repeat is synthesized. */
  app_state_key(&a->state, state == WL_KEYBOARD_KEY_STATE_PRESSED);
  if (state == WL_KEYBOARD_KEY_STATE_PRESSED)
    a->input_seq = a->event_seq + 1;
  snprintf(detail, sizeof detail, ",\"device\":\"keyboard\",\"serial\":%u,\"time_ms\":%u,\"key\":%u,\"state\":%u", serial, time, key, state);
  event(a, "INPUT", detail);
}

static void modifiers(void *d, struct wl_keyboard *k, uint32_t s, uint32_t depressed, uint32_t latched, uint32_t locked, uint32_t group)
{
  (void) d;
  (void) k;
  (void) s;
  (void) depressed;
  (void) latched;
  (void) locked;
  (void) group;
}

static const struct wl_keyboard_listener keyboard_listener = {.keymap = keymap, .enter = keyboard_enter, .leave = keyboard_leave, .key = keyboard_key, .modifiers = modifiers};

static void seat_capabilities(void *data, struct wl_seat *seat, uint32_t caps)
{
  struct app *a = data;
  if ((caps & WL_SEAT_CAPABILITY_POINTER) && !a->pointer) {
    a->pointer = wl_seat_get_pointer(seat);
    wl_pointer_add_listener(a->pointer, &pointer_listener, a);
  }
  if (!(caps & WL_SEAT_CAPABILITY_POINTER) && a->pointer) {
    wl_pointer_destroy(a->pointer);
    a->pointer = NULL;
  }
  if ((caps & WL_SEAT_CAPABILITY_KEYBOARD) && !a->keyboard) {
    a->keyboard = wl_seat_get_keyboard(seat);
    wl_keyboard_add_listener(a->keyboard, &keyboard_listener, a);
  }
  if (!(caps & WL_SEAT_CAPABILITY_KEYBOARD) && a->keyboard) {
    wl_keyboard_destroy(a->keyboard);
    a->keyboard = NULL;
  }
}

static const struct wl_seat_listener seat_listener = {.capabilities = seat_capabilities};

static void ping(void *data, struct xdg_wm_base *wm, uint32_t serial)
{
  (void) data;
  xdg_wm_base_pong(wm, serial);
}

static const struct xdg_wm_base_listener wm_listener = {.ping = ping};

static void global(void *data, struct wl_registry *registry, uint32_t name, const char *interface, uint32_t version)
{
  (void) version;
  struct app *a = data;
  if (!strcmp(interface, "wl_compositor"))
    a->compositor = wl_registry_bind(registry, name, &wl_compositor_interface, 1);
  else if (!strcmp(interface, "xdg_wm_base")) {
    a->wm = wl_registry_bind(registry, name, &xdg_wm_base_interface, 1);
    xdg_wm_base_add_listener(a->wm, &wm_listener, a);
  }
  else if (!strcmp(interface, "wl_seat") && !a->seat) {
    a->seat = wl_registry_bind(registry, name, &wl_seat_interface, 1);
    wl_seat_add_listener(a->seat, &seat_listener, a);
  }
}

static void global_remove(void *data, struct wl_registry *r, uint32_t name)
{
  (void) data;
  (void) r;
  (void) name;
}

static const struct wl_registry_listener registry_listener = {.global = global, .global_remove = global_remove};

static void configure(void *data, struct xdg_surface *surface, uint32_t serial)
{
  struct app *a = data;
  xdg_surface_ack_configure(surface, serial);
  a->configured = true;
}

static const struct xdg_surface_listener surface_listener = {.configure = configure};

static void top_configure(void *data, struct xdg_toplevel *top, int32_t w, int32_t h, struct wl_array *states)
{
  (void) data;
  (void) top;
  (void) w;
  (void) h;
  (void) states;
}

static void top_close(void *data, struct xdg_toplevel *top)
{
  (void) top;
  ((struct app *) data)->running = false;
}

static const struct xdg_toplevel_listener top_listener = {.configure = top_configure, .close = top_close};

static bool init_graphics(struct app *a)
{
  a->display = wl_display_connect(NULL);
  if (!a->display) {
    fprintf(stderr, "Cannot connect to WAYLAND_DISPLAY\n");
    return false;
  }
  a->registry = wl_display_get_registry(a->display);
  wl_registry_add_listener(a->registry, &registry_listener, a);
  if (wl_display_roundtrip(a->display) < 0 || !a->compositor || !a->wm) {
    fprintf(stderr, "Wayland requires wl_compositor and stable xdg_wm_base\n");
    return false;
  }

  a->surface = wl_compositor_create_surface(a->compositor);
  struct wl_region *opaque = wl_compositor_create_region(a->compositor);
  wl_region_add(opaque, 0, 0, WIDTH, HEIGHT);
  wl_surface_set_opaque_region(a->surface, opaque);
  wl_region_destroy(opaque);

  a->xdg_surface = xdg_wm_base_get_xdg_surface(a->wm, a->surface);
  xdg_surface_add_listener(a->xdg_surface, &surface_listener, a);
  a->toplevel = xdg_surface_get_toplevel(a->xdg_surface);
  xdg_toplevel_add_listener(a->toplevel, &top_listener, a);
  xdg_toplevel_set_title(a->toplevel, a->name);
  xdg_toplevel_set_app_id(a->toplevel, a->name);
  xdg_toplevel_set_min_size(a->toplevel, WIDTH, HEIGHT);
  xdg_toplevel_set_max_size(a->toplevel, WIDTH, HEIGHT);

  /* xdg-shell must configure the surface before EGL attaches its first buffer. */
  wl_surface_commit(a->surface);
  while (!a->configured && a->running && !interrupted)
    if (wl_display_dispatch(a->display) < 0)
      return false;
  if (!a->running || interrupted)
    return false;

  a->egl_display = eglGetDisplay((EGLNativeDisplayType) a->display);
  EGLint major;
  EGLint minor;
  if (a->egl_display == EGL_NO_DISPLAY || !eglInitialize(a->egl_display, &major, &minor) || !eglBindAPI(EGL_OPENGL_ES_API))
    return false;

  EGLint config_attributes[] = {EGL_SURFACE_TYPE, EGL_WINDOW_BIT, EGL_RENDERABLE_TYPE, EGL_OPENGL_ES2_BIT,
                                EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 0, EGL_NONE};
  EGLConfig config;
  EGLint count;
  if (!eglChooseConfig(a->egl_display, config_attributes, &config, 1, &count) || count != 1)
    return false;

  EGLint context_attributes[] = {EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE};
  a->context = eglCreateContext(a->egl_display, config, EGL_NO_CONTEXT, context_attributes);

  /* Wrap the same Wayland surface as an EGL native window for GLES rendering. */
  a->window = wl_egl_window_create(a->surface, WIDTH, HEIGHT);
  if (!a->window || a->context == EGL_NO_CONTEXT)
    return false;
  a->egl_surface = eglCreateWindowSurface(a->egl_display, config, (EGLNativeWindowType) a->window, NULL);
  if (a->egl_surface == EGL_NO_SURFACE || !eglMakeCurrent(a->egl_display, a->egl_surface, a->egl_surface, a->context))
    return false;

  /* Our explicit frame callback provides pacing. Swap interval zero avoids
     a second hidden frame-callback throttle inside Mesa's swap path. */
  if (!eglSwapInterval(a->egl_display, 0))
    return false;

  event_prefix(a, "READY");
  fputs(",\"width\":480,\"height\":360,\"egl_version\":", stdout);
  json_string(stdout, eglQueryString(a->egl_display, EGL_VERSION));
  fputs(",\"egl_vendor\":", stdout);
  json_string(stdout, eglQueryString(a->egl_display, EGL_VENDOR));
  fputs(",\"gl_vendor\":", stdout);
  json_string(stdout, (const char *) glGetString(GL_VENDOR));
  fputs(",\"gl_renderer\":", stdout);
  json_string(stdout, (const char *) glGetString(GL_RENDERER));
  fputs(",\"gl_version\":", stdout);
  json_string(stdout, (const char *) glGetString(GL_VERSION));
  fputs("}\n", stdout);
  fflush(stdout);
  return true;
}

static bool nonblocking(int fd)
{
  int flags = fcntl(fd, F_GETFL);
  return flags >= 0 && fcntl(fd, F_SETFL, flags | O_NONBLOCK) >= 0 && fcntl(fd, F_SETFD, FD_CLOEXEC) >= 0;
}

static bool init_socket(struct app *a)
{
  struct sockaddr_un addr = {.sun_family = AF_UNIX};
  if (strlen(a->socket_path) >= sizeof addr.sun_path) {
    fprintf(stderr, "control socket path is too long\n");
    return false;
  }
  strcpy(addr.sun_path, a->socket_path);
  a->server = socket(AF_UNIX, SOCK_STREAM, 0);
  if (a->server < 0 || !nonblocking(a->server))
    return false;

  /* bind() must create this path; never remove a pre-existing socket. */
  mode_t old = umask(0077);
  int result = bind(a->server, (struct sockaddr *) &addr, sizeof addr);
  umask(old);
  if (result < 0) {
    perror("control socket bind (existing paths are never removed)");
    return false;
  }
  a->socket_owned = true;
  if (lstat(a->socket_path, &a->socket_stat) < 0 || listen(a->server, CLIENTS) < 0)
    return false;
  return true;
}

static const char *skip_space(const char *s)
{
  while (*s == ' ' || *s == '\t' || *s == '\r')
    s++;
  return s;
}

static bool parse_command(const char *s, char out[16])
{
  s = skip_space(s);
  if (*s++ != '{')
    return false;
  s = skip_space(s);
  if (strncmp(s, "\"command\"", 9))
    return false;
  s = skip_space(s + 9);
  if (*s++ != ':')
    return false;
  s = skip_space(s);
  if (*s++ != '"')
    return false;
  size_t n = 0;
  while (*s && *s != '"' && n < 15)
    out[n++] = *s++;
  out[n] = 0;
  if (*s++ != '"')
    return false;
  s = skip_space(s);
  if (*s++ != '}')
    return false;
  return *skip_space(s) == 0;
}

static void respond(struct app *a, struct client *c)
{
  char command[16];
  bool valid = parse_command(c->input, command) && app_state_command(&a->state, command);
  if (valid && !strcmp(command, "pause"))
    event(a, "PAUSED", NULL);
  int n = snprintf(c->output, sizeof c->output,
                   "{\"ok\":%s,\"paused\":%s,\"last_submitted\":%" PRIu64 ",\"frame_seq\":%" PRIu64
                   ",\"click_count\":%" PRIu64 ",\"pending\":%s,\"queued\":%u,\"dirty\":%s%s}\n",
                   valid ? "true" : "false", a->state.paused ? "true" : "false", a->state.frame_seq, a->state.frame_seq,
                   a->state.click_count, a->state.pending ? "true" : "false", a->state.queued, a->state.dirty ? "true" : "false",
                   valid ? "" : ",\"error\":\"expected command pause, step, animate or status\"");
  c->length = (size_t) n;
  c->sent = 0;
}

static void close_client(struct client *c)
{
  close(c->fd);
  *c = (struct client){.fd = -1};
}

static void serve_client(struct app *a, struct client *c, short revents)
{
  if (revents & (POLLERR | POLLNVAL)) {
    close_client(c);
    return;
  }

  if (!c->length && revents & POLLIN) {
    ssize_t n = read(c->fd, c->input + c->used, sizeof c->input - 1 - c->used);
    if (n > 0) {
      c->used += (size_t) n;
      c->input[c->used] = 0;
      char *newline = memchr(c->input, '\n', c->used);
      if (newline) {
        /* Exactly one newline-framed request per connection. */
        *newline = 0;
        if (memchr(c->input, 0, (size_t) (newline - c->input)))
          c->input[0] = 0;
        respond(a, c);
      }
      else if (c->used == sizeof c->input - 1) {
        c->input[0] = 0;
        respond(a, c);
      }
    }
    else if (!n || (errno != EAGAIN && errno != EINTR)) {
      close_client(c);
      return;
    }
  }

  if (c->length) {
    ssize_t n = send(c->fd, c->output + c->sent, c->length - c->sent, MSG_NOSIGNAL);
    if (n > 0)
      c->sent += (size_t) n;
    else if (n < 0 && errno != EAGAIN && errno != EINTR) {
      close_client(c);
      return;
    }
    if (c->sent == c->length)
      close_client(c);
  }
  else if (revents & POLLHUP)
    close_client(c);
}

static int run(struct app *a)
{
  while (a->running && !interrupted) {
    if (wl_display_dispatch_pending(a->display) < 0)
      return 1;
    uint64_t now = clock_ns(CLOCK_MONOTONIC);
    if (a->configured && app_state_wants_frame(&a->state, now) && !draw(a, now))
      return 1;

    /* Draw first: EGL may dispatch Wayland and must not inherit a read lock. */
    while (wl_display_prepare_read(a->display) != 0)
      if (wl_display_dispatch_pending(a->display) < 0)
        return 1;
    struct pollfd fds[2 + CLIENTS] = {{.fd = wl_display_get_fd(a->display), .events = POLLIN}, {.fd = a->server, .events = POLLIN}};
    if (wl_display_flush(a->display) < 0) {
      if (errno != EAGAIN) {
        wl_display_cancel_read(a->display);
        return 1;
      }
      fds[0].events |= POLLOUT;
    }
    for (int i = 0; i < CLIENTS; i++)
      fds[i + 2] = (struct pollfd){.fd = a->clients[i].fd, .events = a->clients[i].length ? POLLOUT : POLLIN};

    int timeout = -1;
    if (!a->state.pending) {
      now = clock_ns(CLOCK_MONOTONIC);
      if (a->state.queued || a->state.dirty)
        timeout = 0;
      else if (!a->state.paused)
        timeout = now >= a->state.next_animation_ns ? 0 : (int) ((a->state.next_animation_ns - now + 999999) / 1000000);
    }

    /* Every successful prepare_read ends in read_events or cancel_read. */
    int result = poll(fds, 2 + CLIENTS, timeout);
    if (result < 0) {
      wl_display_cancel_read(a->display);
      if (errno == EINTR)
        continue;
      perror("poll");
      return 1;
    }
    if (fds[0].revents & POLLIN) {
      if (wl_display_read_events(a->display) < 0)
        return 1;
    }
    else
      wl_display_cancel_read(a->display);
    if (fds[0].revents & (POLLERR | POLLHUP | POLLNVAL))
      return 1;
    if (wl_display_dispatch_pending(a->display) < 0)
      return 1;

    for (int i = 0; i < CLIENTS; i++)
      if (a->clients[i].fd >= 0)
        serve_client(a, &a->clients[i], fds[i + 2].revents);
    if (fds[1].revents & POLLIN) {
      int fd = accept(a->server, NULL, NULL);
      if (fd >= 0) {
        bool inserted = false;
        if (nonblocking(fd))
          for (int i = 0; i < CLIENTS; i++)
            if (a->clients[i].fd < 0) {
              a->clients[i] = (struct client){.fd = fd};
              inserted = true;
              break;
            }
        if (!inserted)
          close(fd);
      }
    }
  }
  return 0;
}

static void cleanup(struct app *a)
{
  for (int i = 0; i < CLIENTS; i++)
    if (a->clients[i].fd >= 0)
      close_client(&a->clients[i]);
  if (a->server >= 0)
    close(a->server);

  /* Only unlink the inode created here, even if someone replaced the path. */
  if (a->socket_owned) {
    struct stat s;
    if (lstat(a->socket_path, &s) == 0 && s.st_ino == a->socket_stat.st_ino && s.st_dev == a->socket_stat.st_dev)
      unlink(a->socket_path);
  }

  if (a->egl_display != EGL_NO_DISPLAY) {
    eglMakeCurrent(a->egl_display, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
    if (a->egl_surface != EGL_NO_SURFACE)
      eglDestroySurface(a->egl_display, a->egl_surface);
    if (a->context != EGL_NO_CONTEXT)
      eglDestroyContext(a->egl_display, a->context);
    eglTerminate(a->egl_display);
  }

  if (a->window)
    wl_egl_window_destroy(a->window);
  if (a->callback)
    wl_callback_destroy(a->callback);
  if (a->keyboard)
    wl_keyboard_destroy(a->keyboard);
  if (a->pointer)
    wl_pointer_destroy(a->pointer);
  if (a->seat)
    wl_seat_destroy(a->seat);
  if (a->toplevel)
    xdg_toplevel_destroy(a->toplevel);
  if (a->xdg_surface)
    xdg_surface_destroy(a->xdg_surface);
  if (a->surface)
    wl_surface_destroy(a->surface);
  if (a->wm)
    xdg_wm_base_destroy(a->wm);
  if (a->compositor)
    wl_compositor_destroy(a->compositor);
  if (a->registry)
    wl_registry_destroy(a->registry);
  if (a->display)
    wl_display_disconnect(a->display);
}

static void usage(const char *program)
{
  fprintf(stderr, "Usage: %s --app-name trace-a|trace-b --vm-name uhmi-vm1|uhmi-vm2 --run-id STRING --control-socket PATH [--paused]\n", program);
}

int main(int argc, char **argv)
{
  struct app a = {.server = -1, .running = true, .egl_display = EGL_NO_DISPLAY, .context = EGL_NO_CONTEXT, .egl_surface = EGL_NO_SURFACE};
  bool paused = false;
  for (int i = 0; i < CLIENTS; i++)
    a.clients[i].fd = -1;

  for (int i = 1; i < argc; i++) {
    if (!strcmp(argv[i], "--paused")) {
      paused = true;
      continue;
    }
    if (!strcmp(argv[i], "--help")) {
      usage(argv[0]);
      return 0;
    }
    if (i + 1 >= argc) {
      usage(argv[0]);
      return 2;
    }
    const char *option = argv[i++];
    const char *value = argv[i];
    if (!strcmp(option, "--app-name"))
      a.name = value;
    else if (!strcmp(option, "--vm-name"))
      a.vm = value;
    else if (!strcmp(option, "--run-id"))
      a.run = value;
    else if (!strcmp(option, "--control-socket"))
      a.socket_path = value;
    else {
      usage(argv[0]);
      return 2;
    }
  }
  if (!a.name || (strcmp(a.name, "trace-a") && strcmp(a.name, "trace-b")) || !a.vm ||
      (strcmp(a.vm, "uhmi-vm1") && strcmp(a.vm, "uhmi-vm2")) || !a.run || !*a.run || !a.socket_path || !*a.socket_path) {
    usage(argv[0]);
    return 2;
  }

  app_state_init(&a.state, paused);

  strcpy(a.boot_id, "unavailable");
  FILE *boot = fopen("/proc/sys/kernel/random/boot_id", "r");
  if (boot) {
    if (fgets(a.boot_id, sizeof a.boot_id, boot))
      a.boot_id[strcspn(a.boot_id, "\r\n")] = 0;
    fclose(boot);
  }

  struct sigaction action = {.sa_handler = on_signal};
  sigemptyset(&action.sa_mask);
  sigaction(SIGINT, &action, NULL);
  sigaction(SIGTERM, &action, NULL);

  int result = 1;
  if (init_socket(&a) && init_graphics(&a))
    result = run(&a);
  else
    fprintf(stderr, "trace-app setup failed (EGL error 0x%x)\n", eglGetError());

  cleanup(&a);
  return result;
}
