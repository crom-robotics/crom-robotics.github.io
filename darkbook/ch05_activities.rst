:nosearch:

Activities inside and outside components
########################################

Give a step its own name when you want to schedule it independently of other
work. First change the heartbeat from a component's declared step to a named
activity. The message and the rate stay easy to compare.

An activity inside a component
==============================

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
             activity("tick", crom::hz(1.0), &Heartbeat::tick);
           }

         private:
           void tick(crom::Cycle &)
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
                 self.activity('tick', self.tick, hz=1.0)

             def tick(self, cycle):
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
             let mut tick = heartbeat.activity("tick", crom::hz(1.0))?;
             tick.step((), |_, ()| {
                 log.info("Heartbeat");
                 Ok(())
             })?;
             crom::run(&[&heartbeat], vec![tick], vec![])?;
             Ok(())
         }

   .. tab-item:: Ada
      :sync: ada

      In the Ada heartbeat, use ``Create`` in place of ``Set_Schedule`` and give
      the activity a name. The handler and its port set are the same.

      .. code-block:: ada

         Create (Work, Node, "tick", (Period => 1.0, others => <>), Ports, Step'Access);
         Run (Node, Report);

   .. tab-item:: TypeScript
      :sync: ts

      .. code-block:: typescript

         import { Component, init, run } from '@crom/node';

         class Heartbeat extends Component {
           constructor() {
             super('heartbeat');
             this.activity('tick', { hz: 1 }, this.tick.bind(this));
           }

           private tick(): void {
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

      In the C heartbeat, ``stage`` still contains the step and its context. Give
      the activity a name while creating it on the component.

      .. code-block:: c

         status = crom_activity_create(node, "tick", &schedule, &stage, &work);

Run the program and look for ``/heartbeat:tick`` in ``crom ps``. A second
activity could log status at a different rate while the heartbeat keeps
its own schedule. Declare all the work of a component using either one
component schedule or named activities.

An activity for the process
===========================

A periodic task can also belong to the process. This example logs once per
second, as the process: with no component in hand, the process says it. The step is a named function, and the top-level run owns its lifetime.

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include "crom/crom.hpp"

         void tick()
         {
           crom::info("Heartbeat");
         }

         int main(int argc, char ** argv)
         {
           crom::init(argc, argv);
           crom::Activity heartbeat("tick", crom::hz(1.0), tick);
           crom::run(heartbeat);
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         import crom


         def tick(cycle):
             crom.info('Heartbeat')


         crom.init()
         crom.run(crom.activity('tick', tick, hz=1.0))

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         fn main() -> Result<(), crom::Error> {
             crom::init();
             let process = crom::process::component()?;
             let mut tick = process.activity("tick", crom::hz(1.0))?;
             tick.step((), |_, ()| {
                 crom::process::info("Heartbeat");
                 Ok(())
             })?;
             crom::run(&[process], vec![tick], vec![])?;
             Ok(())
         }

   .. tab-item:: Ada
      :sync: ada

      Create the activity using the overload with no component. Give its handle
      to the run as an activity list. The complete process example is
      :ex:`run_process_ada`.

      .. code-block:: ada

         Create (Work, "tick", (Period => 1.0, others => <>), Ports, Step'Access);
         Run (Activity_List'(1 => Work'Unchecked_Access), Reports);

   .. tab-item:: TypeScript
      :sync: ts

      .. code-block:: typescript

         import { info, init, run } from '@crom/node';

         function tick(): void {
           info('Heartbeat');
         }

         init();
         void run({ name: 'tick', hz: 1 }, tick);

   .. tab-item:: C
      :sync: c

      Pass ``NULL`` as the component when creating the activity, then pass the
      list of activities to ``crom_run``. For a process-only demo, set
      ``stage.step`` to a callback that logs with ``crom_log(NULL, CROM_LOG_INFO, "Heartbeat")``:
      a ``NULL`` component is the process.

      .. code-block:: c

         status = crom_activity_create(NULL, "tick", &schedule, &stage, &work);
         if (status == CROM_OK) {
           status = crom_run(NULL, 0, NULL, NULL, &work, 1, NULL, 0, NULL, 0);
         }

:ref:`Activity signatures <api-activity>` · :ref:`Run and reports <api-run>`

.. _dark-independent-activities:

Going deeper into independent activities
========================================

The program :ex:`run_activities` gives a single component a producer at one
rate and a consumer at another. Run it and inspect their separate rows
with ``crom ps``.

.. example:: run_activities

A native run of several activities normally gives each its own worker, while
the caller drives lifecycle transitions and coordinates shutdown. A single
activity usually runs in the caller's thread. TypeScript steps execute on
the Node.js thread, and Python code is subject to the interpreter's GIL.
If a library needs the calling thread, a run with several activities can pin
one of them there. Use ``.in_calling_thread()`` on its C++ schedule or
``in_calling_thread=True`` on its Python activity. The :ex:`run_calling_thread`
example shows which thread runs a step.
For hard real-time threads and the policy on shared CPUs, see
:doc:`ch13_real_time`.

A scheduled input is sampled for the activity's cycle. Declare the outputs
it owns and the inputs it reads before starting the run. The same writer
cannot belong to two running activities. Configure rates independently for
work such as control and status reporting. Use a :doc:`chain <ch04_sequences>`
when several steps have to complete on one release and in a specified order.
Use the :doc:`state-exchange mechanisms <sharing>` for data inside the process.

A stop request or an error can end the managed run and its other activities.
Keep any captured objects, ports and handlers alive until then. Use the report
to identify the activity that stopped and inspect counts per activity. A
component's lifecycle still governs all of its activities together. See
:doc:`ch06_life_cycle` for transitions and groups.
