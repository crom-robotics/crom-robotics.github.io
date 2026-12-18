6. Several activities in one program
####################################

Since chapter 3 your program has two activities: ``control``, the loop, and ``ros``, which
spins the executor of ROS 2. A real program usually has more, each at its rate. This
chapter puts the pieces together: publishing the state without touching the loop, the
complete program, large state between activities, and what happens with the multi-threaded
executor.

Publishing the state without touching the loop
==============================================

The loop computes the speed of the motor. Publishing it on ``/motor/velocity`` is work for
another activity, a slower one, which reads the state from a ``Shared``:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Shared<crom::geometry_msgs::msg::TwistStamped> state(
           "state", crom::geometry_msgs::msg::TwistStamped{}, 256);
         auto state_writer = state.writer();
         auto state_reader = state.reader();
         auto velocity = node->create_publisher<geometry_msgs::msg::TwistStamped>("/motor/velocity", 10);

         // In the step of control:  state_writer.write().twist.linear.x = speed;  state_writer.publish();

         crom::Activity report("report", crom::Schedule::hz(10.0));
         report.step(crom::Ports(state_reader), [&](crom::Cycle &) {
           if (const auto * now_state = state_reader.get()) {
             velocity->publish(crom::to_ros(*now_state));
           }
         });

         const auto reports = crom::run({&control, &ros, &report});

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         state = crom.Shared('state', Order, capacity=256)
         state_writer, state_reader = state.writer(), state.reader()
         velocity = node.create_publisher(TwistStamped, '/motor/velocity', 10)

         # In the step of control:  state_writer.publish(now_state)

         def report_step(cycle):
             now_state = state_reader.get()
             if now_state is not None:
                 told = TwistStamped()
                 told.twist.linear.x = now_state.twist.linear.x
                 velocity.publish(told)

         report = crom.activity('report', report_step, hz=10.0, inputs=[state_reader])
         reports = crom.run([control, ros, report])

``run`` runs the three until one ends (the others end with it) or until Ctrl-C. Each one
in its thread, none of them yours. The loop does not publish through ROS 2 itself:
publishing allocates memory and may take long, and in chapter 7 the loop is going to run
in real time.

The complete program
====================

It is ``ros2_with_crom`` in ``crom_examples``: a ROS 2 node with its subscription to
``/cmd_vel``, its publisher on ``/motor/velocity`` and its parameter ``max_accel``, and
three activities of CROM:

.. list-table::
   :header-rows: 1
   :widths: 15 25 60

   * - Activity
     - Rate
     - What it does
   * - ``control``
     - 500 Hz, 1 ms deadline
     - takes the motor toward the order within ``max_accel``; brakes when the order is
       older than 0.2 s
   * - ``ros``
     - 100 Hz
     - spins the executor of ROS 2: its callbacks run here
   * - ``report``
     - 10 Hz
     - publishes what the motor does, through ROS 2

.. example:: ros2_with_crom

.. code-block:: console

   $ ros2 run crom_examples ros2_with_crom
   $ ros2 topic pub -r 20 /cmd_vel geometry_msgs/msg/TwistStamped "{twist: {linear: {x: 0.5}}}"
   $ ros2 topic echo /motor/velocity --field twist.linear.x
   $ ros2 node list
   /motor_bridge
   $ crom ps

The motor climbs to 0.5 m/s, at most at ``max_accel``, and brakes to 0 when you stop the
publisher. ``ros2 node list`` shows your node, and only your node. ``crom ps`` shows the
program and its three activities. Ctrl-C stops them in order and says how many control
steps missed their deadline.

Large state between activities
==============================

If ``control`` and another activity need the same map, do not copy it: use
``crom::Guarded`` (chapter 5) and say which activities use it:

.. code-block:: cpp

   crom::Guarded<Costmap> costmap("costmap", Costmap(2000, 2000), {&map, &control});

Only those activities can touch it while they run. From anywhere else it is an error, not
a race. A ``with`` inside another one is an error too: two guarded states never lock each
other. ``crom ps`` shows, for each activity, how long it waited for it and how long it
held it. ``costmap_guard`` in ``crom_examples`` is a complete program, in Rust, C++ and
Ada.

And the multi-threaded executor?
================================

You can keep using it inside an activity if your callbacks need it. But think first
whether what you wanted was real parallelism, or only that control did not wait for the
callbacks. The second you already have: each activity is a thread with its schedule, and
what they share goes through ``Shared``, ``Mailbox`` or ``Guarded``, with no locks of
yours.

**What you learned:** several activities at different rates in one program, publishing the
state from an activity of its own, ``ros2_with_crom`` as a complete program, ``Guarded``
for large state, and why you normally do not need the multi-threaded executor.
