5. The border between the callbacks and the loop
################################################

In chapter 3 the subscription and the loop shared one number. That works for a number, but
not for a whole message, and it says nothing about when it arrived. As soon as the data is
a ``Twist`` with its header, the temptation is a mutex, and with it the control loop may
end up waiting for a callback to finish. CROM has three pieces for this border. Two of
them never make anybody wait, and the third waits only for as long as it must.

Shared: the latest value of something
=====================================

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include "crom/ros/geometry_msgs/msg/twist_stamped.hpp"  // the type of CROM, and to_ros / from_ros

         crom::Shared<crom::geometry_msgs::msg::TwistStamped> order(
           "order", crom::geometry_msgs::msg::TwistStamped{}, 256);
         auto order_writer = order.writer();   // only one
         auto order_reader = order.reader();   // up to 16

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         Order = crom.message('geometry_msgs/msg/TwistStamped')

         order = crom.Shared('order', Order, capacity=256)
         order_writer = order.writer()   # only one
         order_reader = order.reader()   # up to 16

   .. tab-item:: Rust
      :sync: rust

      With the message type of the Rust example of chapter 6:

      .. code-block:: rust

         use example_interfaces::msg;
         // A text has no largest size: the room is given.
         let state = Shared::with_capacity("state", msg::String { data: "0.00".into() }, 64)?;
         let state_writer = state.writer()?;   // only one
         let state_reader = state.reader()?;   // up to 16

   .. tab-item:: Ada
      :sync: ada

      .. code-block:: ada

         --  The topics of a type come generated, ready to use:
         --  package Strings renames Example_Interfaces.String_Msg.Topics;
         Strings.Create (State, "state", Capacity => 64);
         Strings.Writer (State, State_Writer);   --  only one
         Strings.Reader (State, State_Reader);   --  up to 16

A ``Shared`` is **state**: the latest value of something, and only the latest. What it
gives:

- **One writer, up to 16 readers, and nobody ever waits.** The writer has a copy of its
  own to change, and publishing makes that copy the latest value. Reading is asking for
  the latest one published. There is no lock between them: the ``Shared`` keeps enough
  buffers for the writer to always find a free one, so a writer never waits for a reader
  and a reader never waits for the writer, however slow the other is.
- **The memory is taken when it is made** and never grows: room for the largest message of
  its type. A type without a largest message (one with a string or a sequence without a
  bound) needs the room to be given, and making it without one is an error that says so:
  here 256 bytes, because ``header.frame_id`` is a string. The prototype only has to fit.
  A value that does not fit is an error (``TooLarge``) and changes nothing: the readers
  keep seeing the value before. Nothing is allocated in the loop.
- **Inside a step, the reader sees one value** for the whole step: the one there was when
  the cycle began, even if the writer publishes another one meanwhile. Two reads in the
  same step never contradict each other.
- **Before the first publication there is nothing**: ``get()`` gives ``nullptr``
  (``None`` in Python), and the step has to decide what that means.

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      ``write()`` gives the writer's own copy, which keeps what it last published, so a
      step can change one field and leave the rest. Nobody sees the change until
      ``publish()``.

   .. tab-item:: Python
      :sync: python

      ``publish(value)`` takes the whole value.

Messages, on one side and on the other
======================================

The types of CROM are plain structures with the same fields as the ones you already use.

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      They live in ``crom::``, and each has its conversion:

      .. code-block:: cpp

         geometry_msgs::msg::TwistStamped for_ros = crom::to_ros(state);       // for rclcpp
         crom::geometry_msgs::msg::TwistStamped state = crom::from_ros(for_ros);  // for the loop

   .. tab-item:: Python
      :sync: python

      They are made by ``crom.message``. Copy the fields you need from one to the other:

      .. code-block:: python

         arrived = Order()
         arrived.twist.linear.x = asked.twist.linear.x

Never a stale order
===================

The subscription keeps the order and stamps it with when it arrived, by the clock of CROM.
The loop decides whether it is recent enough:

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

         // The callbacks run in the `ros` activity (chapter 3): the writer is its own.
         crom::Activity ros("ros", crom::hz(100.0).outputs(order_writer), [&] {executor.spin_some(0ms);});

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
             nonlocal speed
             asked = order_reader.get()   # None before the first order
             fresh = (asked is not None
                      and cycle.now - crom.Time.from_msg(asked.header.stamp) < too_old)
             wanted = asked.twist.linear.x if fresh else 0.0   # no recent order: brake
             most = 2.0 * 0.002
             speed += min(max(wanted - speed, -most), most)

         # The callbacks run in the `ros` activity (chapter 3): the writer is its own.
         ros = crom.activity('ros', ros_step, hz=100.0, outputs=[order_writer])
         control = crom.activity('control', control_step, period=0.002, deadline=0.001,
                                 inputs=[order_reader])

- The schedule of ``control`` names the reader (``.inputs(order_reader)``,
  ``inputs=[order_reader]``): while it runs, the reader is its own, and it shows the
  picture of the beginning of each cycle. The schedule of ``ros`` names the writer in the
  same way, with ``outputs``.
- ``crom::now()`` is the time of the clock of CROM outside a step, and ``cycle.now()``
  (``cycle.now`` in Python) is one instant for the whole step. ``crom::Time`` and
  ``crom::Duration`` work like those of ``rclcpp``, convert to and from ``std::chrono`` and
  do not overflow.
- No recent order means **brake**. That decision is the loop's, in one line, and it holds
  whatever happens to the teleop, to the network or to the executor.

Why the stamp is put on arrival
-------------------------------

The stamp is put when the callback runs, with the clock of CROM, not taken from the
sender. There are three reasons:

- The sender's clock may not be yours. A teleop on another machine whose clock is half a
  second off would make every order look old, or never old.
- The sender may not stamp at all. ``ros2 topic pub`` leaves the header at zero unless
  you fill it, and a plain ``Twist`` has no header.
- The loop compares the stamp with ``cycle.now()``. Both are then the same clock, so the
  age means what it says, also when a simulator or a recording gives the time (chapter 10).

What it implies is just as important. The age the loop measures is the time since **the
callback ran**, not since the order was sent. The time the message spent on the network,
and the time it waited for the ``ros`` activity to spin (up to 10 ms at 100 Hz, and longer
if a callback is slow), is not in it. So "older than 0.2 s" really means "no callback
brought an order in the last 0.2 s". For a teleop that dies, that is exactly what you want
to detect. For a bound on the whole way from the sender, the data has to reach the loop
without going through a callback, and that is part two.

Why the ports belong to an activity
-----------------------------------

The writer is named by the ``ros`` activity, because the callback that publishes runs in
its steps. From then on only the steps of that activity can use it. If another thread
tries while it runs, that is an error (``crom::Status::Activity``), not a race.

"One writer" is not a convention here: it is what lets a ``Shared`` work without a lock.
Two threads publishing at once would break it in ways that show once a week. So CROM does
not trust that there is one writer. It checks it:

- A writer named by one activity cannot be named by another: that is refused before
  anything runs, with the names of both.
- While the activity runs, publishing from any other thread is refused.
- Before ``run`` starts and after it ends, the thread of your ``main`` may use it: to
  leave a first value, or to read what was left.

This matters more with ROS 2 in the same program than without it. Which thread runs a
callback depends on which executor the node was added to, and that is easy to change by
accident. If one day the subscription moves to another executor, in a thread of yours,
the first order that arrives gives an error that names the ``Shared`` and its activity.
The rule of chapter 3, one place where each piece of your code runs, is now something
CROM checks.

Mailbox: notices that arrive once
=================================

``Shared`` is state: if it is published twice before you read it, you see only the latest.
For notices that must not be lost or repeated ("brake", "recalibrate") there is the
mailbox:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Mailbox<crom::std_msgs::msg::String> notices("notices", 8, crom::std_msgs::msg::String{}, 64);
         auto sender = notices.sender();       // anybody may send
         auto receiver = notices.receiver();   // only one receives

         sender.send(msg);                     // false when full: it never waits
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

Here it holds 8 notices of up to 64 bytes each, with their memory taken when it is made.
What a ``Mailbox`` gives:

- **Anybody sends, one receives.** A sender belongs to nobody: a callback, any activity
  or a thread of yours may send. The receiver is one, and named by an activity it belongs to
  that activity, as the writer of a ``Shared`` does.
- **In order, each once.** ``drain`` hands over every notice that arrived since the last
  time, in the order they were sent. None is seen twice and none is skipped.
- **Sending never waits.** When the mailbox is full, ``send`` returns ``false`` and
  nothing is sent. The receiver is never made to hurry and the sender is never blocked:
  the sender is told, and decides (count it, try again in its next cycle, or treat it as
  a failure). A notice larger than the size given is an error (``TooLarge``).

The memory of a ``Shared`` (its value, for each of its readers and two more) and of a
``Mailbox`` (all its notices) is taken when it is made, and it is bounded: 1 GiB at most
(``crom::MAX_EXCHANGE_BYTES``). Asking for more, or for memory the system refuses, is an
error that says why (``Argument``), never a crash. A larger state goes in a ``Guarded``.

How many notices it must hold follows from the two rates: at most as many as the senders
can send during one period of the receiver, plus some margin. A mailbox that is often full
is a sign that the receiver is too slow for what it is sent, or that what is sent is not
notices but state.

State too large to copy
=======================

A costmap of 2000 × 2000 cells is not copied in every cycle, as a ``Shared`` would do. For
that there is ``crom::Guarded``, in Rust, C++ and Ada (not in Python, whose interpreter
already runs one thread at a time):

.. code-block:: cpp

   crom::Guarded<Costmap> costmap("costmap", Costmap(2000, 2000), {&map, &control});
   costmap.with([&](Costmap & c) {c.paint(cell);});                           // in the step of map
   const double cost = costmap.with([&](Costmap & c) {return c.at(cell);});   // in the step of control

- **It is reached only inside** ``with``, which holds it while the function runs and
  returns what the function returns. That is a value, never a reference: the state is
  not reached outside.
- **Only the activities named when it is made** (here ``map`` and ``control``) can use it
  while they run. From anywhere else it is an error, not a race.
- **Here somebody may wait**, and that is the difference with the other two: an activity
  that finds it held waits until the other lets go. The wait is bounded by what the other
  does inside ``with``, and by nothing else: the lock inherits priority, so the activity
  that holds it runs with the priority of the one that waits until it is done. When it is
  free, taking it costs one atomic operation.
- **A** ``with`` **inside another one is an error**: two guarded states never lock each
  other.
- **An exception inside** ``with`` **poisons it.** The update may be half done, so the next
  ``with`` is an error (``Poisoned``) instead of handing over a state that looks whole.
  ``recover`` gives the state as it was left, to check it or build it again, says so in
  the log, and from then on ``with`` works as before:

  .. code-block:: cpp

     costmap.recover([&](Costmap & c) {c.clear();});   // after a step threw inside with()

Keep inside ``with`` only what needs the state: paint the cells, read one cell and copy it
out. Anything slow goes before or after. We come back to it in chapter 6, when there are
several activities.

Which one
=========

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
     - The activities named
   * - Who reads
     - Up to 16 readers
     - One receiver
     - The activities named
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
     - ``TooLarge``, and nothing changes
     - Full: ``send`` says ``false``. Too large: ``TooLarge``
     - It is your type: it holds what you made it for
   * - Languages
     - All
     - All
     - Rust, C++, Ada

The difference that matters:

- A ``Shared`` answers **"how is it now?"**: the order to follow, the speed of the motor,
  the pose. Old values have no interest, and losing them is right.
- A ``Mailbox`` answers **"what happened?"**: brake, recalibrate, a goal was cancelled.
  Each one counts, and losing one or doing one twice is a failure.
- A ``Guarded`` is for state that is **too large to copy** and that one activity changes
  in parts while another looks at it: a costmap, a particle filter.

And when not to use each:

- Not a ``Shared`` for events. If "brake" is published and then "go" before the loop
  reads, the loop never sees "brake".
- Not a ``Mailbox`` for state. A loop that reads slower than it is written to works on
  old values, one by one, until the mailbox fills.
- Not a ``Guarded`` for small state. Copying a ``Twist`` costs less than any lock, and a
  ``Shared`` never makes the loop wait.
- For a single number that needs no stamp, the ``std::atomic`` of chapter 3 is still
  fine.

**What you learned:** ``Shared`` for the latest state, ``Mailbox`` for notices, ``Guarded``
for large state, what each guarantees and when to use it; ``crom::from_ros`` and
``crom::to_ros`` at the border; why the stamp is put on arrival and what the age then
means; why CROM checks which activity owns a port; and how the loop decides by itself
that an order is too old.
