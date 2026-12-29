Pass data between the callbacks and the loop
############################################

.. _shared-state:

Shared: the latest value of something
=====================================

A ROS 2 subscription can update the target speed while a control activity
reads it in another thread. With a single number, an atomic variable can be
enough. When the target also has a timestamp, publish the pair together so
the loop never combines a new speed with an old timestamp. ``crom::Shared<T>``
(``crom.Shared`` in Python) passes the latest complete value between threads
in one process. It works in an ordinary ROS 2 node with CROM activities.

ROS 2 callback groups can serialize callbacks that access the same object. That
works when those callbacks can wait for one another. If control runs separately
and a subscription can take longer than a control cycle, use ``Shared`` for the
handoff. The writer can publish while the reader uses an earlier sample, and
the control step keeps one sample for the duration of its cycle. The callback
group still governs concurrency among the ROS callbacks.

Create one writer and a separate reader for each consumer. The writer publishes
a complete sample, and each reader takes the latest sample available to it.
An intermediate update can be skipped. Use a :ref:`mailbox <mailbox-events>`
when every update must be processed in order.

Run two activities to see the handoff. ``teleop`` publishes a setpoint through
the writer, which it declares in ``outputs``. On each cycle, ``control`` calls
``reader.get()`` on its declared input. It logs the speed and timestamp from
the sample it receives.

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <cstdint>
         #include <functional>

         #include "crom/crom.hpp"

         struct Setpoint
         {
           double speed_mps;
           std::uint64_t stamp_ns;
         };

         void publish_order(crom::SharedWriter<Setpoint> & writer)
         {
           writer.publish(Setpoint{0.50, 200000000});
         }

         void read_order(crom::SharedReader<Setpoint> & reader, crom::Cycle & cycle)
         {
           if (const auto * latest = reader.get()) {
             crom::info(
               "%g m/s at %llu ns", latest->speed_mps, static_cast<unsigned long long>(latest->stamp_ns));
             cycle.stop();
           }
         }

         int main(int argc, char ** argv)
         {
           crom::init(argc, argv);
           crom::Shared<Setpoint> order("order");
           auto writer = order.writer();
           auto reader = order.reader();

           crom::Activity teleop(
             "teleop", crom::hz(10.0).outputs(writer),
             std::bind(&publish_order, std::ref(writer)));
           crom::Activity control(
             "control", crom::hz(100.0).inputs(reader),
             std::bind(&read_order, std::ref(reader), std::placeholders::_1));
           crom::run(teleop, control);
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         import crom

         crom.init()
         order = crom.Shared('order')
         writer = order.writer()
         reader = order.reader()


         def publish_order(_cycle):
             writer.publish((0.50, 200_000_000))


         def read_order(cycle):
             latest = reader.get()
             if latest is not None:
                 speed_mps, stamp_ns = latest
                 crom.info(f'{speed_mps} m/s at {stamp_ns} ns')
                 cycle.stop()


         teleop = crom.activity('teleop', publish_order, hz=10.0, outputs=[writer])
         control = crom.activity('control', read_order, hz=100.0, inputs=[reader])
         crom.run(teleop, control)

If ``control`` runs before the first publication, ``reader.get()`` returns
``nullptr`` in C++ or ``None`` in Python, so the step leaves the run active and
tries again on its next cycle. When it sees a sample, it logs
``0.5 m/s at 200000000 ns`` as the process (``crom::info``, ``crom.info``: there is no
component to say it) and calls ``cycle.stop()`` to finish the demonstration.
In the :ref:`ROS 2 motor example <shared-reporting>`, a subscription callback acts
as the producer and the control step uses the received speed to drive the motor.

:ref:`Shared, reader and writer signatures <api-shared-value>`

Going deeper into shared state
==============================

Readers, writers and cycle snapshots
------------------------------------

One writer and up to 16 readers can use each ``Shared``. CROM rotates through
several buffers so a writer can publish while readers hold earlier samples.
Exchanging a sample does not make the writer wait for the readers or the
readers wait for the writer. Copying, encoding or decoding the value still
takes time and can allocate (see :ref:`shared-storage`).

With CROM activities, declare the reader in the consumer's ``inputs`` and the
writer in the producer's ``outputs``. In C++ these are methods on the
:ref:`schedule <api-scheduling>`. In Python they are keyword arguments to
``crom.activity``. A declared reader sees the value sampled at the beginning of
that activity's cycle, including the absence of a value. Even if the writer
publishes again, repeated reads in the step see the same sample. Each reader
has its own snapshot.

CROM checks that a writer is declared by at most one activity. While that
activity runs, publishing from another thread is rejected
(``crom::Status::Activity`` in C++). Give each consuming activity its own reader.
Set up the exchange before calling ``run``. The producer may publish an initial
value before the run, and the reader may inspect the final value after the run
returns. Use the pointer returned by C++ ``get()`` within the step. Outside a
step it is valid until the next ``get()`` on that reader or the reader is
destroyed. Copy the fields you need to keep.

.. _shared-ros-executors:

Which thread owns a ROS 2 callback
----------------------------------

``crom::rclcpp::run`` (``crom_rclpy.run``) spins the executor of your nodes in
one thread of CROM, outside every activity: a ``SingleThreadedExecutor`` runs its
callbacks there, one at a time, when their messages arrive. A subscription can
then publish with a writer that no activity declares in its ``outputs``: the
callbacks are its only producer. With ``spin_at`` the callbacks run inside the
steps of that activity instead. A callback dispatched on a worker of a
multi-threaded executor runs on one thread or another, and a writer has one
producer. If callbacks can run on several threads, let them send to a
:ref:`mailbox <mailbox-events>` and have one activity drain it. That activity can
publish a ``Shared`` snapshot of the resulting state for other readers.

To choose the executor yourself, give it to ``run`` as you give a node:
``crom::rclcpp::run(guard, executor)`` (``crom_rclpy.run(guard, executor)``). It
spins in a thread of CROM with the threads it makes, and stops after the
activities when the run ends. Loose nodes still go to the executor that ``run``
makes. :ex:`ros2_executor` puts two nodes in a ``MultiThreadedExecutor``: a
sonar whose ROS 2 timer publishes a distance, and a monitor whose subscription
hands it to a 100 Hz guard activity through a ``Shared``. Only that one callback
writes, and a node's default callback group never runs it twice at once, so the
writer still has one producer.

.. _shared-storage:

Object and message storage
--------------------------

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      ``crom::Shared<T>(name, prototype)`` stores copyable C++ objects in a fixed
      number of slots. The optional ``prototype`` (default ``T{}``) initializes
      the writer's private working value. It is not a publication. ``write()``
      gives a reference to that value, and ``publish()`` publishes a copy of it.
      ``publish(value)`` publishes the supplied value directly. Both overloads
      return the publication sequence number. Copying a type that owns a string
      or vector can allocate.

      The CROM message types have the same fields as their ROS 2 counterparts.
      Include the conversion header for the message, for example
      ``crom/ros/geometry_msgs/msg/twist_stamped.hpp``. Use ``crom::from_ros`` at
      the subscription and ``crom::to_ros`` at the publisher.

   .. tab-item:: Python
      :sync: python

      Without a message type, ``crom.Shared(name)`` shares the published Python
      object itself. Use immutable values or treat the object as read-only after
      publishing. Use a new object for each update.

      Pass a ``crom.message`` class to exchange encoded messages. For example,
      ``crom.Shared('order', Order, capacity=256)`` with
      ``Order = crom.message('geometry_msgs/msg/TwistStamped')`` reserves 256
      bytes per encoded value. ``capacity`` is optional for bounded types. Copy
      the fields you need between the ROS 2 message and the CROM message.

   .. tab-item:: Rust
      :sync: rust

      For a message with an unbounded string, give the serialized capacity when
      constructing the shared value:

      .. code-block:: rust

         use crom::Shared;
         use example_interfaces::msg;

         let state = Shared::with_capacity("state", msg::String { data: "0.00".into() }, 64)?;
         let mut writer = state.writer()?;
         let mut reader = state.reader()?;
         writer.write().data = "0.50".into();
         writer.publish()?;
         let latest = reader.get()?;

   .. tab-item:: Ada
      :sync: ada

      For a message with an unbounded string, the interface's generated topics
      package creates the exchange with an explicit capacity:

      .. code-block:: ada

         --  Strings renames Example_Interfaces.String_Msg.Topics.
         Strings.Create (State, "state", Capacity => 64);
         Strings.Writer (State, State_Writer);
         Strings.Reader (State, State_Reader);

In the encoded forms, give a capacity in bytes when the message type has no
maximum serialized size. An oversized publication is rejected and leaves the
previous value available. The C API exposes byte buffers and operations for
values kept by the caller. TypeScript activities execute on the Node thread and
can pass a value through a variable.

.. _shared-reporting:

Publishing the state without touching the loop
----------------------------------------------

The motor uses two exchanges. The subscription to ``/cmd_vel`` publishes the
latest command to ``order`` for ``control``. The control step publishes its
latest speed to ``state`` for ``report``. Only ``report`` converts the latter
back to a ROS 2 message and publishes on ``/motor/velocity``. This keeps ROS 2
publication, including its potential allocation and blocking, out of the
control step.

.. code-block:: text

   /cmd_vel -> callback -> order -> control -> state -> report -> /motor/velocity
               on arrival          500 Hz              10 Hz

Declare the handles each step uses in its schedule. The writer of ``order`` is
the subscription's, not an activity's. With the writer and reader of each
exchange, the node and the two step functions in scope, the wiring is:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         using namespace std::chrono_literals;

         crom::Activity control(
           "control", crom::every(2ms).inputs(order_reader).outputs(state_writer), control_step);
         crom::Activity report("report", crom::hz(10.0).inputs(state_reader), report_step);
         crom::rclcpp::run(control, report, node);

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         control = crom.activity('control', control_step, period=0.002,
                                 inputs=[order_reader], outputs=[state_writer])
         report = crom.activity('report', report_step, hz=10.0, inputs=[state_reader])
         crom_rclpy.run(control, report, node)

Each control step calls ``state_writer.publish()`` after updating its working
value in C++, or ``state_writer.publish(value)`` with a new message in Python.
``report_step`` reads ``state_reader.get()`` and publishes to ROS 2 only when
a value exists. At the configured rates it samples the latest state every
100 ms while control can update it every 2 ms.

The complete ROS 2 node
-----------------------

It is :ex:`ros2_with_crom` in ``crom_examples``: a ROS 2 node with its subscription to
``/cmd_vel``, its publisher on ``/motor/velocity`` and its parameter ``max_accel``, and
two activities of CROM. ``crom_ros2`` joins them: one ``init`` for both, and one ``run``
that takes the activities and the node.

.. list-table::
   :header-rows: 1
   :widths: 13 20 37 30

   * - Activity
     - Rate
     - What it does
     - What is its own
   * - ``control``
     - 500 Hz, 1 ms deadline
     - takes the motor toward the order within ``max_accel``; brakes when the order is
       older than 0.2 s
     - the reader of ``order``, the writer of ``state``
   * - ``report``
     - 10 Hz
     - publishes what the motor does, through ROS 2
     - the reader of ``state``
   * - (the node's callbacks)
     - when messages arrive
     - the subscription to ``/cmd_vel`` stamps the order and publishes it
     - the writer of ``order``

.. example:: ros2_with_crom

.. code-block:: console

   $ ros2 run crom_examples ros2_with_crom        # or ros2_with_crom_py
   $ ros2 topic pub -r 20 /cmd_vel geometry_msgs/msg/TwistStamped "{twist: {linear: {x: 0.5}}}"
   $ ros2 topic echo /motor/velocity --field twist.linear.x
   $ ros2 node list
   /motor_bridge
   $ crom ps

The motor climbs to 0.5 m/s, at most at ``max_accel``, and brakes to 0 when you stop the
publisher: the program then logs ``(no fresh order: braking)`` next to the speed.
``ros2 node list`` shows your node, and only your node. ``crom ps`` shows the program,
``/ros2_with_crom``, its two activities, and ``/ros2_with_crom:rclcpp``, the thread where
the node's callbacks run, ``serving`` (``rclpy`` in Python). Ctrl-C stops the activities,
then ROS 2, and the program says how many control steps there were, how many missed their
deadline and how many times it braked. With a number, ``ros2_with_crom 30``, it stops by itself after that many reports.

.. _shared-command-freshness:

Rejecting stale commands
------------------------

The subscription stamps the command when its callback runs. The loop checks
that timestamp before using the command. These excerpts use the ROS 2 node
and ``order`` exchange from the complete example above.

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         auto sub = node->create_subscription<geometry_msgs::msg::TwistStamped>(
           "/cmd_vel", 10, [&](const geometry_msgs::msg::TwistStamped & asked) {
             auto & next = order_writer.write();
             next = crom::from_ros(asked);
             next.header.stamp = crom::now().to_msg<crom::builtin_interfaces::msg::Time>();
             order_writer.publish();
           });

         const crom::Duration too_old = 200ms;
         crom::Activity control(
           "control", crom::every(2ms).deadline(1ms).inputs(order_reader), [&](crom::Cycle & cycle) {
             const crom::Time now = cycle.now();
             const auto * asked = order_reader.get();   // nullptr before the first order
             const bool fresh = asked && now - crom::Time::from_msg(asked->header.stamp) < too_old;
             const double wanted = fresh ? asked->twist.linear.x : 0.0;   // no recent order: brake
             const double most = 2.0 * 0.002;
             speed += std::clamp(wanted - speed, -most, most);
           });

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         Stamp = crom.message('builtin_interfaces/msg/Time')

         def on_order(asked):
             arrived = Order()
             arrived.header.stamp = crom.now().to_msg(Stamp)
             arrived.twist.linear.x = asked.twist.linear.x
             order_writer.publish(arrived)

         sub = node.create_subscription(TwistStamped, '/cmd_vel', on_order, 10)

         too_old = crom.Duration(0.2)

         def control_step(cycle):
             global speed
             asked = order_reader.get()   # None before the first order
             fresh = (asked is not None
                      and cycle.now - crom.Time.from_msg(asked.header.stamp) < too_old)
             wanted = asked.twist.linear.x if fresh else 0.0   # no recent order: brake
             most = 2.0 * 0.002
             speed += min(max(wanted - speed, -most), most)

         control = crom.activity('control', control_step, period=0.002, deadline=0.001,
                                 inputs=[order_reader])

The clock used by ``crom::now()`` (``crom.now()`` in Python) in the callback is
also the clock used by ``cycle.now()`` (``cycle.now`` in Python) for the control
cycle. The loop selects a target of zero before the first order and once the
latest order is 200 ms old, then reduces speed within its acceleration limit.
See :doc:`ch10_time` for clock sources and time types.

Why the stamp is put on arrival
-------------------------------

The stamp is put when the callback runs, with the clock of CROM, not taken from the
sender. There are three reasons:

- The sender's clock may not be yours. A teleop on another machine whose clock is half a
  second off would make every order look old, or never old.
- The sender may not stamp at all. ``ros2 topic pub`` leaves the header at zero unless
  you fill it, and a plain ``Twist`` has no header.
- The loop compares the stamp with ``cycle.now()``. Both are then the same clock, so the
  age means what it says, also when a simulator or a recording gives the time (:doc:`time and replay <ch10_time>`).

This measures time since the callback ran. Network transit and executor
queueing happened before that timestamp. Use it to detect that teleoperation
messages stopped arriving. For a sensor-to-actuator bound, include the
producer, transport and consumer in a :ref:`system chain <system-chain>`.

.. _mailbox-events:

Mailbox: notices that arrive once
---------------------------------

:ref:`Constructors by language <api-mailbox>`

``Shared`` is state: if it is published twice before you read it, you see only the latest.
For notices that must not be lost or repeated ("brake", "recalibrate") there is the
mailbox:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Mailbox<crom::std_msgs::msg::String> notices("notices", 8);
         auto sender = notices.sender();       // anybody may send
         auto receiver = notices.receiver();   // only one receives

         const bool sent = sender.send(crom::std_msgs::msg::String{"0.50"});
         receiver.drain([](const crom::std_msgs::msg::String & n) {/* in order, each notice once */});

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         String = crom.message('std_msgs/msg/String')
         notices = crom.Mailbox('notices', String, 8, size=64)
         sender = notices.sender()       # anybody may send
         receiver = notices.receiver()   # only one receives

         sender.send(msg)                # False when full: it never waits
         for notice in receiver.drain():
             ...                         # in order, each notice once

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         // 8 notices of at most 64 bytes: a text has no largest size of its own.
         let orders = Mailbox::with_size("orders", 8, msg::String { data: "0.00".into() }, 64)?;
         let mut sender = orders.sender();        // anybody may send
         let mut receiver = orders.receiver()?;   // only one receives

         sender.send(&msg::String { data: "0.50".into() })?;   // Ok(false) when full: it never waits
         receiver.drain(|order| { /* in order, each notice once */ })?;

   .. tab-item:: Ada
      :sync: ada

      .. code-block:: ada

         Strings.Create (Orders, "orders", Capacity => 8, Size => 64);
         Strings.Sender (Orders, Sender);       --  anybody may send
         Strings.Receiver (Orders, Receiver);   --  only one receives

         Sent := Strings.Send (Sender, Text ("0.50"));   --  False when full: it never waits
         Take_Orders (Receiver, Count);   --  an instance of Strings.Drain_Mailbox: in order, each once

Each mailbox has eight slots. C++ holds objects in those slots. The encoded
examples in Python, Rust and Ada give each slot 64 bytes.

What a ``Mailbox`` gives:

- **Anybody sends, one receives.** A sender belongs to nobody: a callback, any activity
  or a thread of yours may send. The receiver is one, and named by an activity it belongs to
  that activity, as the writer of a ``Shared`` does.
- **In order, each once.** ``drain`` hands over every notice that arrived since the last
  time, in the order they were sent. None is seen twice and none is skipped.
- **Sending never waits.** When the mailbox is full, ``send`` returns ``false`` and
  nothing is sent. The receiver is never made to hurry and the sender is never blocked:
  the sender is told, and decides (count it, try again in its next cycle, or treat it as
  a failure). Encoded mailboxes also reject a message that exceeds the slot size.
- **A notice can wake its receiver.** An activity with no clock and
  ``crom::on_new_data(receiver)`` (``on_new_data=receiver`` in Python) runs on every notice
  sent, as it does for a topic: :ex:`run_mailbox`. A component can declare its ends empty
  (``crom::MailboxSender``, ``crom::MailboxReceiver`` members in C++) and take them later;
  take the receiver once (``receiver()``) and keep it.

CROM reserves the slot storage when the exchange is created. For encoded
exchanges, the core caps the storage at 1 GiB and rejects a configuration that
exceeds the limit. In C++ budget separately for allocations that the value
type performs when copied or moved.

How many notices it must hold follows from the two rates: at most as many as the senders
can send during one period of the receiver, plus some margin. A mailbox that is often full
is a sign that the receiver is too slow for what it is sent, or that what is sent is not
notices but state.

.. _guarded-state:

State too large to copy
-----------------------

:ref:`Signatures by language <api-guarded>`

A costmap of 2000 × 2000 cells is not copied in every cycle, as a ``Shared`` would do. For
that there is ``crom::Guarded``, in Rust, C++ and Ada (not in Python, whose interpreter
already runs one thread at a time):

.. code-block:: cpp

   auto costmap = base.guarded("costmap", Costmap(2000, 2000));
   costmap.max_hold(200us);   // example bound for the analysis
   costmap.with([&](Costmap & map) {map.paint(cell);});                      // map activity
   const double cost = costmap.with([&](const Costmap & map) {return map.at(cell);});   // control

- **It is reached only inside** ``with``, which holds it while the function runs and
  returns what the function returns. That is a value, never a reference: the state is
  not reached outside.
- **Ownership is declared through the component.** ``base.guarded(name, value)``
  shares the state among the activities of ``base`` and chains that include its
  steps. Before the run, call ``other.uses(costmap)`` to share with another C++
  component. ``max_hold`` declares a bound for analysis and monitors its overruns.
- **Here somebody may wait**, and that is the difference with the other two: an activity
  that finds it held waits until the other lets go. The lock uses priority inheritance while a higher-priority thread waits. Keep
  the critical section short and declare its maximum hold time for
  :doc:`ch14_system`. Higher-priority work can still delay the holder.
- **A** ``with`` **inside another one is an error**: two guarded states never lock each
  other.
- **An exception inside** ``with`` **poisons it.** The update may be half done, so the next
  ``with`` is an error (``Poisoned``) instead of handing over a state that looks whole.
  ``recover`` gives the state as it was left, to check it or build it again, says so in
  the log, and from then on ``with`` works as before:

  .. code-block:: cpp

     costmap.recover([&](Costmap & c) {c.clear();});   // after a step threw inside with()

Keep inside ``with`` only what needs the state: paint the cells, read one cell and copy it
out. Anything slow goes before or after. We come back to it in :ref:`activities and executors <activities-rates>`, when there are
several activities.

.. _which-one:
.. _choose-state-exchange:

Choose a state exchange
-----------------------

.. list-table::
   :header-rows: 1
   :widths: 19 27 27 27

   * -
     - ``Shared``
     - ``Mailbox``
     - ``Guarded``
   * - What it holds
     - The latest value of something
     - Notices, in the order they were sent
     - One large state, changed in place
   * - Who writes
     - One writer
     - Any number of senders
     - The declared users
   * - Who reads
     - Up to 16 readers
     - One receiver
     - The declared users
   * - Does anybody wait?
     - Never
     - Never
     - Yes, for as long as the other is inside ``with``
   * - Two writes before a read
     - The reader sees the second
     - The receiver gets both
     - Both changes are there
   * - Inside one step
     - One value for the whole step
     - Each notice once
     - What it is while ``with`` holds it
   * - When it does not fit
     - Encoded value too large: the prior value is retained
     - Full: ``send`` says ``false``. Encoded values must fit their slot.
     - It is your type: it holds what you made it for
   * - Languages
     - Rust, C++, Ada, Python
     - Rust, C++, Ada, Python
     - Rust, C++, Ada

For a single number with no associated fields, the ``std::atomic`` in
:doc:`ch03_first_loop` is sufficient. The :ex:`run_process` example uses a
mailbox to receive commands in order. The TypeScript version uses a plain
variable because its steps run one at a time on the Node thread.
