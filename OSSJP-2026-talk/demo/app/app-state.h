#ifndef TRACE_APP_STATE_H
#define TRACE_APP_STATE_H

#include <stdbool.h>
#include <stdint.h>
#include <string.h>

#define APP_PERIOD_NS UINT64_C(50000000)

/* Keep explicit steps and input redraws queued while one callback is pending. */
struct app_state {
  uint64_t frame_seq;
  uint64_t click_count;
  uint64_t next_animation_ns;
  unsigned queued;
  bool paused;
  bool pending;
  bool dirty;
};

static inline void app_state_init(struct app_state *s, bool paused)
{
  *s = (struct app_state){.paused = paused, .queued = 1};
}

static inline bool app_state_command(struct app_state *s, const char *command)
{
  if (!strcmp(command, "pause"))
    s->paused = true;
  else if (!strcmp(command, "animate"))
    s->paused = false;
  else if (!strcmp(command, "step")) {
    if (s->queued == UINT32_MAX)
      return false;
    s->queued++;
  }
  else if (strcmp(command, "status"))
    return false;
  return true;
}

static inline void app_state_button(struct app_state *s, bool pressed)
{
  if (pressed) {
    s->click_count++;
    s->dirty = true;
  }
}

static inline void app_state_key(struct app_state *s, bool pressed)
{
  if (pressed)
    s->dirty = true;
}

static inline bool app_state_wants_frame(const struct app_state *s, uint64_t now)
{
  return !s->pending && (s->queued || s->dirty || (!s->paused && now >= s->next_animation_ns));
}

static inline void app_state_submit(struct app_state *s, uint64_t now)
{
  s->frame_seq++;
  s->pending = true;
  s->dirty = false;
  if (s->queued)
    s->queued--;
  s->next_animation_ns = now + APP_PERIOD_NS;
}

static inline void app_state_done(struct app_state *s)
{
  s->pending = false;
}

static inline bool app_marker_bit(uint64_t frame, uint64_t clicks, unsigned row, unsigned bit)
{
  /* Two little-endian 32-bit rows per counter encode the full 64-bit value. */
  return (((row < 2 ? frame : clicks) >> ((row % 2) * 32 + bit)) & 1) != 0;
}

#endif
