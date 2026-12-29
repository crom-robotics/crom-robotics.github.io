:nosearch:

Share state and events in one process
#####################################

Activities in the same process can run on different threads, even when they
belong to one component. If one step writes an ordinary field while another
reads it without synchronization, they have a data race. Use CROM's local
exchange mechanisms to pass information safely between activities:
``Shared`` publishes a complete value, ``Mailbox`` queues events, and
``Guarded`` holds a lock around access to mutable state.

Each example starts two named activities in one component. The producer
and consumer have independent schedules. Run the program and use ``crom ps``
in another terminal to see both activities.

.. _dark-shared:

Read the latest setpoint with Shared
====================================

The ``command`` activity publishes a setpoint at 5 Hz. The ``report`` activity
reads it at 2 Hz. CROM gives a declared reader a stable value for the whole
step, even while the writer publishes again. The reporter can skip intermediate
setpoints. A struct or tuple can hold a speed and its timestamp in one value.

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include "crom/crom.hpp"

         class SpeedControl : public crom::Component
         {
         public:
           SpeedControl() : crom::Component("speed_control")
           {
             activity("command", crom::hz(5.0).outputs(writer_), &SpeedControl::command);
             activity("report", crom::hz(2.0).inputs(reader_), &SpeedControl::report);
           }

         private:
           void command(crom::Cycle & cycle)
           {
             const double setpoint = cycle.number() % 2 == 1 ? 0.25 : 0.50;
             writer_.publish(setpoint);
           }

           void report(crom::Cycle &)
           {
             if (const auto * latest = reader_.get()) {
               info("Setpoint %.2f m/s", *latest);
             }
           }

           crom::Shared<double> speed_{"speed"};
           crom::SharedWriter<double> writer_{speed_.writer()};
           crom::SharedReader<double> reader_{speed_.reader()};
         };

         int main(int argc, char ** argv)
         {
           crom::init(argc, argv);
           SpeedControl control;
           crom::run(control);
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         import crom


         class SpeedControl(crom.Component):
             def __init__(self):
                 super().__init__('speed_control')
                 self.speed = crom.Shared('speed')
                 self.writer = self.speed.writer()
                 self.reader = self.speed.reader()
                 self.activity('command', self.command, hz=5.0, outputs=[self.writer])
                 self.activity('report', self.report, hz=2.0, inputs=[self.reader])

             def command(self, cycle):
                 setpoint = 0.25 if cycle.number % 2 == 1 else 0.50
                 self.writer.publish(setpoint)

             def report(self, cycle):
                 latest = self.reader.get()
                 if latest is not None:
                     self.info(f'Setpoint {latest:.2f} m/s')


         crom.init()
         with SpeedControl() as control:
             crom.run(control)

.. _dark-mailbox:

Handle each request with a mailbox
==================================

The ``request`` activity queues a recalibration followed by a request for a
report. The ``handle`` activity takes both in order, even if they arrive
between two of its steps. The mailbox owns the hand-off. Its sender checks
whether there is room in the two-slot queue, and only the receiver takes
events out of it. A receiver can also wake its activity: with no clock and
``on_new_data(receiver)``, the step runs on every notice sent
(:ex:`run_mailbox`).

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <string>

         #include "crom/crom.hpp"

         class Calibration : public crom::Component
         {
         public:
           Calibration() : crom::Component("calibration")
           {
             activity("request", crom::hz(1.0).outputs(sender_), &Calibration::request);
             activity("handle", crom::hz(4.0).inputs(receiver_), &Calibration::handle);
           }

         private:
           void request(crom::Cycle &)
           {
             const bool recalibrate_queued = sender_.send("recalibrate");
             const bool report_queued = sender_.send("report");
             if (!recalibrate_queued || !report_queued) {
               warn("The request queue is full");
             }
           }

           void handle(crom::Cycle &)
           {
             while (const auto request = receiver_.take()) {
               info("Handling %s", request->c_str());
             }
           }

           crom::Mailbox<std::string> requests_{"requests", 2};
           crom::MailboxSender<std::string> sender_{requests_.sender()};
           crom::MailboxReceiver<std::string> receiver_{requests_.receiver()};
         };

         int main(int argc, char ** argv)
         {
           crom::init(argc, argv);
           Calibration calibration;
           crom::run(calibration);
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         import crom


         class Calibration(crom.Component):
             def __init__(self):
                 super().__init__('calibration')
                 self.requests = crom.Mailbox('requests', 2)
                 self.sender = self.requests.sender()
                 self.receiver = self.requests.receiver()
                 self.activity('request', self.request, hz=1.0, outputs=[self.sender])
                 self.activity('handle', self.handle, hz=4.0, inputs=[self.receiver])

             def request(self, cycle):
                 recalibrate_queued = self.sender.send('recalibrate')
                 report_queued = self.sender.send('report')
                 if not recalibrate_queued or not report_queued:
                     self.warn('The request queue is full')

             def handle(self, cycle):
                 for request in self.receiver.drain():
                     self.info(f'Handling {request}')


         crom.init()
         with Calibration() as calibration:
             crom.run(calibration)

.. _dark-guarded:

Update a costmap in place with Guarded
======================================

The ``mark`` activity updates a cell of a costmap and the ``report`` activity
reads that cell. Both use ``with()`` so the update and the read cannot
overlap. The reader copies out the one Boolean it needs and logs it after
the lock has been released. The grid stays in place.

.. code-block:: cpp

   #include <array>

   #include "crom/crom.hpp"

   class Costmap : public crom::Component
   {
     using Grid = std::array<bool, 16>;

   public:
     Costmap() : crom::Component("costmap"), map_(guarded("map", Grid{}))
     {
       activity("mark", crom::hz(5.0), &Costmap::mark);
       activity("report", crom::hz(2.0), &Costmap::report);
     }

   private:
     void mark(crom::Cycle &)
     {
       map_.with(&mark_occupied);
     }

     void report(crom::Cycle &)
     {
       const bool occupied = map_.with(&is_occupied);
       info("Cell 3 is %s", occupied ? "occupied" : "free");
     }

     static void mark_occupied(Grid & grid) { grid[3] = true; }
     static bool is_occupied(const Grid & grid) { return grid[3]; }

     crom::Guarded<Grid> map_;
   };

   int main(int argc, char ** argv)
   {
     crom::init(argc, argv);
     Costmap map;
     crom::run(map);
   }

Build the C++ examples as separate executables using the package setup in
:doc:`ch01_getting_ready`. You can run each Python example directly from that
sourced workspace.

:ref:`Shared <api-shared-value>` · :ref:`Mailbox <api-mailbox>` ·
:ref:`Guarded <api-guarded>`

.. _dark-sharing-details:

Going deeper into local exchange and ownership
==============================================

.. list-table::
   :header-rows: 1

   * - Exchange
     - Ownership
     - Behaviour under load
   * - ``Shared``
     - One writer and up to 16 readers. Give each consuming activity its own reader.
     - A reader holds one sample during a declared step. A later update can replace
       intermediate values. The writer and readers proceed independently.
   * - ``Mailbox``
     - Multiple senders and one receiver. Sending returns whether the item fit.
     - Retains order for accepted requests. Handle full capacity in the sending code.
   * - ``Guarded``
     - The component declares which activities may reach the protected state.
     - A waiting higher-priority thread can lend its priority to the holder.
       The cost still includes time inside the critical section.

When scheduling activities, list a Shared reader or mailbox receiver in
the consumer's inputs and a Shared writer in the producer's outputs. A
callback that publishes through a writer owned by an activity must run in
that activity. If several executor workers send requests, each can use a
mailbox sender. Give the mailbox capacity for the bursts the receiver has
to handle.

.. _dark-mailbox-handoff:

Pass events between two components
----------------------------------

The :download:`mailbox hand-off <examples/mailbox_handoff.cpp>` gives the
producer and consumer one component each. The producer queues a number at
5 Hz. The consumer wakes at 2 Hz and takes every number waiting in the
mailbox, so a single step can log several consecutive numbers. The
sender reports an event it could not queue when all eight slots are full.

.. literalinclude:: examples/mailbox_handoff.cpp
   :language: cpp

Save the file as ``src/mailbox_handoff.cpp`` in the ``crom_first`` package
from :doc:`ch01_getting_ready`. Add these lines before ``ament_package()``
in its ``CMakeLists.txt``.

.. code-block:: cmake

   add_executable(mailbox_handoff src/mailbox_handoff.cpp)
   target_link_libraries(mailbox_handoff PRIVATE crom::crom)
   install(TARGETS mailbox_handoff DESTINATION lib/${PROJECT_NAME})

Rebuild and source the workspace. Run the program and look for the two
activity rates in ``crom ps`` from another terminal.

.. code-block:: console

   $ ros2 run crom_first mailbox_handoff
   $ crom ps

To run the same producer and consumer in one cycle at a single rate,
try :ref:`dark-ordered-mailbox`.

Storage and binding details
---------------------------

C++ sharing stores copyable objects. In Python omit the message class to
share ordinary values and use immutable objects, or supply a class for
encoded messages. Rust and Ada examples use the generated message types
and explicit capacity for unbounded serialized types. An oversized
encoded sample is rejected and leaves the previous one available. C uses
byte-buffer operations or caller-owned slots, as specified in the
:ref:`C reference <api-native-references>`.

In the costmap example, Rust, C++ and Ada update shared state in place.
Declare the largest lock hold with the binding's hold-time option and keep
the locked work short. Access a protected state through its closure or
callback. If the callback throws, the guard can be poisoned and recovery
has to restore consistent state before later reads.

.. example:: shared_costmap

To combine Shared and Mailbox in one program, see :ex:`run_process` and
its other bindings.

.. example:: run_process

TypeScript's steps run on the Node thread. The TypeScript version of this
example shares ordinary program state. Check which of these primitives
your binding exposes in :ref:`the generated reference <api-sharing>`.

Next, :doc:`deploy the components <ch16_deploying>`.
