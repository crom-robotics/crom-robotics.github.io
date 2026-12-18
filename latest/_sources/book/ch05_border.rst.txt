5. The border between the callbacks and the loop
################################################

In chapter 3 the subscription and the loop shared one number. That works for a number, but
not for a whole message, and it says nothing about when it arrived. As soon as the data is
a ``Twist`` with its header, the temptation is a mutex, and with it the control loop may
end up waiting for a callback to finish. CROM has two pieces for this border that never
make anybody wait.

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

- **One writer, up to 16 readers, and nobody ever waits.** Writing is preparing the value
  and publishing it. Reading is asking for the latest one published.
- **The memory is taken when it is made**: what fits in the prototype, or in the capacity
  given (here, 256 bytes). A value that does not fit is an error (``TooLarge``) and changes
  nothing. Nothing is allocated in the loop.
- **Inside a step, the reader sees one value** for the whole step: the one there was when
  the cycle began, even if the writer publishes another one meanwhile. Two reads in the
  same step never contradict each other.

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
         crom::Activity ros("ros", crom::Schedule::hz(100.0));
         ros.step(crom::Ports(order_writer), [&](crom::Cycle &) {executor.spin_some(0ms);});

         const crom::Duration too_old = 200ms;
         crom::Activity control("control", crom::Schedule::every(2ms).deadline(1ms));
         control.step(crom::Ports(order_reader), [&](crom::Cycle & cycle) {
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
         ros = crom.activity('ros', ros_step, hz=100.0, inputs=[order_writer])
         control = crom.activity('control', control_step, period=0.002, deadline=0.001,
                                 inputs=[order_reader])

- The reader is **given** to the ``control`` activity (``crom::Ports(order_reader)``,
  ``inputs=[order_reader]``): while it runs, the reader is its own, and it shows the
  picture of the beginning of each cycle.
- ``crom::now()`` is the time of the clock of CROM outside a step, and ``cycle.now()``
  (``cycle.now`` in Python) is one instant for the whole step. ``crom::Time`` and
  ``crom::Duration`` work like those of ``rclcpp``, convert to and from ``std::chrono`` and
  do not overflow.
- The stamp is put **on arrival**, with the clock of the domain, not with the sender's:
  you judge the age, with your clock.

The writer is given to the ``ros`` activity, because the callback that publishes runs in
its steps. From then on only the steps of that activity can use it. If another thread
tries while it runs, that is an error (``crom::Status::Activity``), not a race. The rule
of chapter 3, one place where each piece of your code runs, is now something CROM checks.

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

Here it holds 8 notices of up to 64 bytes each, with their memory taken when it is made.

State too large to copy
=======================

A costmap of 2000 × 2000 cells is not copied in every cycle. For that there is
``crom::Guarded``, in Rust, C++ and Ada. It is reached only inside ``with``, with a lock
that inherits priority and that, when free, costs one atomic operation:

.. code-block:: cpp

   crom::Guarded<Costmap> costmap("costmap", Costmap(2000, 2000), {&map, &control});
   costmap.with([&](Costmap & c) {c.paint(cell);});                           // in the step of map
   const double cost = costmap.with([&](Costmap & c) {return c.at(cell);});   // in the step of control

We look at it more calmly in chapter 6, when there are several activities.

**What you learned:** ``Shared`` for the latest state, ``Mailbox`` for notices, ``Guarded``
for large state; ``crom::from_ros`` and ``crom::to_ros`` at the border; and how the loop
decides by itself that an order is too old.
