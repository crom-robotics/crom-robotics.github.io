:nosearch:

Give a component a scheduled step
#################################

The first component registered its name and waited. Give it a step to run
once per second. The step writes a message at info level, and the schedule
decides when it runs. The program still starts with one call to the run API.

A heartbeat
===========

In the C++ package from :doc:`ch01_getting_ready`, replace the contents of
``present.cpp`` with the C++ tab and rebuild ``crom_first``. The executable
keeps its name ``present`` and registers a component called ``heartbeat``.

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include "crom/crom.hpp"

         class Heartbeat : public crom::Component
         {
         public:
           Heartbeat() : crom::Component("heartbeat")
           {
             schedule(crom::hz(1.0));
           }

         private:
           void step(crom::Cycle &) override
           {
             info("Heartbeat");
           }
         };

         int main(int argc, char ** argv)
         {
           crom::init(argc, argv);
           Heartbeat heartbeat;
           crom::run(heartbeat);
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         import crom


         class Heartbeat(crom.Component):

             def __init__(self):
                 super().__init__('heartbeat')
                 self.schedule(hz=1.0)

             def step(self, cycle):
                 self.info('Heartbeat')


         crom.init()
         crom.run(Heartbeat())

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         fn main() -> Result<(), crom::Error> {
             crom::init();
             let mut heartbeat = crom::Component::new("heartbeat")?;
             let mut log = heartbeat.logger();
             let mut activity = heartbeat.schedule(crom::hz(1.0))?;
             activity.step((), |_, ()| {
                 log.info("Heartbeat");
                 Ok(())
             })?;
             crom::run(&[&heartbeat], vec![activity], vec![])?;
             Ok(())
         }

   .. tab-item:: Ada
      :sync: ada

      .. code-block:: ada

         with Crom;
         with Crom.Activities;

         procedure Heartbeat is
            use Crom.Activities;

            Node : Crom.Component;
            type Printer is new Step_Handler with null record;

            overriding procedure On_Step (P : in out Printer; C : in out Crom.Cycle) is
               pragma Unreferenced (P, C);
            begin
               Node.Log_Info ("Heartbeat");
            end On_Step;

            Step : aliased Printer;
            Work : Activity;
            Ports : Port_Set;
            Report : Crom.Run_Report;
         begin
            Crom.Init;
            Node.Create ("heartbeat");
            Set_Schedule (Work, Node, (Period => 1.0, others => <>), Ports, Step'Access);
            Run (Node, Report);
         end Heartbeat;

   .. tab-item:: TypeScript
      :sync: ts

      .. code-block:: typescript

         import { Component, init, run } from '@crom/node';

         class Heartbeat extends Component {
           constructor() {
             super('heartbeat');
             this.schedule({ hz: 1 });
           }

           step(): void {
             this.info('Heartbeat');
           }
         }

         async function main(): Promise<void> {
           init();
           await run(new Heartbeat());
         }

         void main();

   .. tab-item:: C
      :sync: c

      .. code-block:: c

         #include <stdio.h>
         #include "crom/crom.h"

         static crom_status_t heartbeat(void *node, crom_step_t *step, const crom_tick_t *tick)
         {
           (void)step;
           (void)tick;
           return crom_log(node, CROM_LOG_INFO, "Heartbeat");
         }

         int main(int argc, char **argv)
         {
           crom_component_t *node = NULL;
           crom_activity_t *work = NULL;
           crom_schedule_t schedule = CROM_SCHEDULE_INIT;
           crom_status_t status = crom_init(argc, (const char *const *)argv);
           if (status == CROM_OK) status = crom_component_create("heartbeat", NULL, &node);
           if (status == CROM_OK) status = crom_schedule_hz(1.0, &schedule);
           if (status == CROM_OK) {
             crom_stage_t stage = CROM_STAGE_INIT;
             stage.step = heartbeat;
             stage.user = node;
             status = crom_component_schedule(node, &schedule, &stage, &work);
           }
           if (status == CROM_OK) {
             status = crom_run_components(&node, 1, NULL, 0, NULL, 0, NULL, 0);
           }
           if (status != CROM_OK) fprintf(stderr, "%s\n", crom_last_error());
           if (work != NULL) crom_activity_destroy(work);
           if (node != NULL) crom_component_destroy(node);
           return status == CROM_OK ? 0 : 1;
         }

.. code-block:: console

   $ colcon build --packages-select crom_first
   $ source install/setup.bash
   $ ros2 run crom_first present

In a second terminal, ``crom ps`` now shows a rate and a growing step count
for ``/heartbeat``. Ctrl-C lets the current step return and ends the run.

:ref:`Component, Schedule and Cycle <api-scheduling>` · :ref:`Run and reports <api-run>`

Going deeper into schedules and cycles
======================================

Choose what releases a step
---------------------------

.. list-table::
   :header-rows: 1

   * - Release
     - When to use it
   * - Period or frequency
     - Run a controller or a regular report with ``crom::every(period)`` or
       ``crom::hz(rate)``. Python and TypeScript accept seconds as ``period``.
   * - New data
     - Release work when an input changes. See :doc:`subscribing`.
   * - Request or goal
     - Release a :doc:`service <ch08_services>` on a request or
       an :doc:`action <ch09_actions>` on a goal in bindings that support it.
   * - Explicit trigger
     - Start work when a named producer raises a trigger. The
       :ref:`trigger examples <dark-triggers>` show the available forms.

A period sets release instants on a fixed timeline. At 1 Hz the step is
eligible at 0, 1, 2 seconds and so on. Work that finishes late leaves the
next releases on the same timeline. The :doc:`advanced scheduling chapter
<ch13_real_time>` explains missed releases, deadlines, CPU budgets and
real-time policy.

Use the cycle's data
--------------------

The step can read the cycle number, the time sampled for the cycle and the
start delay. Use that time for all computations in the same step. A step
that finishes its job can request a stop from the cycle. A fixed-length
demo can instead set ``max_cycles`` in its schedule. The :ex:`run_timer_cpp`
example takes that limit from the command line and prints its report.

In this example every step logs at info level. A line logged in a step goes to a queue
that a thread of CROM writes, so the step never waits for the console; print nothing in a
step. The :doc:`monitoring chapter <ch12_watching>` explains log levels, the console
queue, event traces, step duration and start delay.

Next, give a component :doc:`named activities <ch05_activities>`.
