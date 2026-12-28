#include <stdio.h>

#include "crom/crom.h"

static bool read_string(const uint8_t *data, size_t size, const char **text)
{
  if (size < 9 || data[0] != 0 || data[1] != 1) return false;
  const uint32_t length = (uint32_t)data[4] | ((uint32_t)data[5] << 8) |
    ((uint32_t)data[6] << 16) | ((uint32_t)data[7] << 24);
  if (length == 0 || length > size - 8 || data[8 + (size_t)length - 1] != 0) return false;
  *text = (const char *)(data + 8);
  return crom_cdr_text(*text, length - 1, NULL) == CROM_OK;
}

// What the step needs: its component, to log, and its input.
typedef struct
{
  crom_component_t *node;
  crom_in_t *input;
} listener_t;

static crom_status_t read_chatter(void *context, crom_step_t *step, const crom_tick_t *tick)
{
  (void)step;
  (void)tick;
  listener_t *listener = context;
  crom_in_t *input = listener->input;
  const uint8_t *data;
  size_t size;
  bool available;
  crom_sample_info_t info = CROM_SAMPLE_INFO_INIT;
  crom_status_t status = crom_in_take(input, &data, &size, &info, &available);
  if (status != CROM_OK || !available) return status;

  const char *text;
  if (!read_string(data, size, &text)) {
    return crom_in_settle(input, true, &info, &available);
  }

  return crom_log(listener->node, CROM_LOG_INFO, text);
}

int main(int argc, char **argv)
{
  crom_component_t *node = NULL;
  crom_in_t *chatter = NULL;
  crom_activity_t *work = NULL;
  listener_t listener = {NULL, NULL};
  crom_status_t status = crom_init(argc, (const char *const *)argv);
  if (status == CROM_OK) status = crom_component_create("listener", NULL, &node);
  if (status == CROM_OK) {
    status = crom_connect_in(node, "/chatter", "example_interfaces/msg/String", NULL, &chatter);
  }
  if (status == CROM_OK) {
    const crom_port_t input = {CROM_PORT_IN, chatter};
    crom_schedule_t schedule = CROM_SCHEDULE_INIT;
    schedule.run_flags = CROM_RUN_ON_NEW_DATA | CROM_RUN_WITHOUT_CLOCK;
    crom_stage_t stage = CROM_STAGE_INIT;
    stage.ports = &input;
    stage.port_count = 1;
    listener.node = node;
    listener.input = chatter;
    stage.user = &listener;
    stage.step = read_chatter;
    status = crom_component_schedule(node, &schedule, &stage, &work);
  }
  if (status == CROM_OK) {
    status = crom_run_components(&node, 1, NULL, 0, NULL, 0, NULL, 0);
  }
  if (status != CROM_OK) fprintf(stderr, "%s\n", crom_last_error());
  if (work != NULL) crom_activity_destroy(work);
  if (chatter != NULL) crom_in_destroy(chatter);
  if (node != NULL) crom_component_destroy(node);
  return status == CROM_OK ? 0 : 1;
}
