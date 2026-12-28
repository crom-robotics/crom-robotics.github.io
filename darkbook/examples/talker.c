#include <stdio.h>

#include "crom/crom.h"

static crom_status_t publish(void *context, crom_step_t *step, const crom_tick_t *tick)
{
  (void)step;
  (void)tick;
  /* Little-endian CDR, string length including the NUL, then the string. */
  static const uint8_t message[] = {0, 1, 0, 0, 6, 0, 0, 0, 'h', 'e', 'l', 'l', 'o', 0};
  return crom_out_set(context, message, sizeof(message), NULL);
}

int main(int argc, char **argv)
{
  crom_component_t *node = NULL;
  crom_out_t *chatter = NULL;
  crom_activity_t *work = NULL;
  crom_schedule_t schedule = CROM_SCHEDULE_INIT;
  crom_status_t status = crom_init(argc, (const char *const *)argv);
  if (status == CROM_OK) status = crom_component_create("talker", NULL, &node);
  if (status == CROM_OK) {
    status = crom_connect_out(node, "/chatter", "example_interfaces/msg/String", NULL, &chatter);
  }
  if (status == CROM_OK) status = crom_schedule_hz(1.0, &schedule);
  if (status == CROM_OK) {
    const crom_port_t output = {CROM_PORT_OUT, chatter};
    crom_stage_t stage = CROM_STAGE_INIT;
    stage.ports = &output;
    stage.port_count = 1;
    stage.user = chatter;
    stage.step = publish;
    status = crom_component_schedule(node, &schedule, &stage, &work);
  }
  if (status == CROM_OK) {
    status = crom_run_components(&node, 1, NULL, 0, NULL, 0, NULL, 0);
  }
  if (status != CROM_OK) fprintf(stderr, "%s\n", crom_last_error());
  if (work != NULL) crom_activity_destroy(work);
  if (chatter != NULL) crom_out_destroy(chatter);
  if (node != NULL) crom_component_destroy(node);
  return status == CROM_OK ? 0 : 1;
}
