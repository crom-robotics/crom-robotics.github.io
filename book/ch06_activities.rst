6. Several activities in one program
####################################

Since chapter 3 your program has two activities: ``control``, the loop, and ``ros``, which
spins the executor of ROS 2. A real program usually has more, each at its rate. This
chapter puts the pieces together: publishing the state without touching the loop, the
complete program, when one more activity is the right answer and when it is not, large
state between activities, and what happens with the multi-threaded executor.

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

         // control names it:  crom::every(2ms).inputs(order_reader).outputs(state_writer)
         // and in its step:    state_writer.write().twist.linear.x = speed;  state_writer.publish();

         crom::Activity report(
           "report", crom::hz(10.0).inputs(state_reader), [&](crom::Cycle &) {
             if (const auto * now_state = state_reader.get()) {
               velocity->publish(crom::to_ros(*now_state));
             }
           });

         const auto reports = crom::run(control, ros, report);

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         state = crom.Shared('state', Order, capacity=256)
         state_writer, state_reader = state.writer(), state.reader()
         velocity = node.create_publisher(TwistStamped, '/motor/velocity', 10)

         # control names it:  outputs=[state_writer]
         # and in its step:    state_writer.publish(now_state)

         def report_step(cycle):
             now_state = state_reader.get()
             if now_state is not None:
                 told = TwistStamped()
                 told.twist.linear.x = now_state.twist.linear.x
                 velocity.publish(told)

         report = crom.activity('report', report_step, hz=10.0, inputs=[state_reader])
         reports = crom.run(control, ros, report)

``run`` runs the three until one ends (the others end with it) or until Ctrl-C. Each one
in its thread, none of them yours. The schedule of each activity also names its ports:
``inputs`` for what it reads, ``outputs`` for what it writes (``inputs=[...]`` and
``outputs=[...]`` in Python). They are known before anything runs, and from then on they
belong to that activity (chapter 5). The loop does not publish through ROS 2 itself:
publishing allocates memory and may take long, and in chapter 7 the loop is going to run
in real time.

What crosses from ``control`` to ``report`` is a ``Shared``, so it is the latest state and
nothing more: ``control`` publishes 500 values per second and ``report`` sees one in fifty,
the one there is when each of its cycles begins. That is what a topic of state wants, and
the value it takes is normally no more than one period of ``control`` old (2 ms).

The complete program
====================

It is :ex:`ros2_with_crom` in ``crom_examples``: a ROS 2 node with its subscription to
``/cmd_vel``, its publisher on ``/motor/velocity`` and its parameter ``max_accel``, and
three activities of CROM:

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
   * - ``ros``
     - 100 Hz
     - spins the executor of ROS 2: its callbacks run here
     - the writer of ``order``
   * - ``report``
     - 10 Hz
     - publishes what the motor does, through ROS 2
     - the reader of ``state``

.. example:: ros2_with_crom

.. code-block:: console

   $ ros2 run crom_examples ros2_with_crom        # or ros2_with_crom_py
   $ ros2 topic pub -r 20 /cmd_vel geometry_msgs/msg/TwistStamped "{twist: {linear: {x: 0.5}}}"
   $ ros2 topic echo /motor/velocity --field twist.linear.x
   $ ros2 node list
   /motor_bridge
   $ crom ps

The motor climbs to 0.5 m/s, at most at ``max_accel``, and brakes to 0 when you stop the
publisher: the program then prints ``(no fresh order: braking)`` next to the speed.
``ros2 node list`` shows your node, and only your node. ``crom ps`` shows the program,
``/ros2_with_crom``, and its three activities. Ctrl-C stops them in order and says how
many control steps there were, how many missed their deadline and how many times it
braked. With a number, ``ros2_with_crom 30``, it stops by itself after that many reports.

The same loop in a program that is not a node
=============================================

The loop does not need the ROS 2 node around it. ``motor`` in ``crom_examples`` is the same
control loop in a program that is neither a node nor a component, in the five languages
of CROM. A ``teleop`` activity stands for whoever gives the orders: it asks for 0.5 m/s
for two seconds and then goes silent, as a teleop that died would.

.. example:: run_process

.. code-block:: console

   $ ros2 run crom_examples run_process 30   # or run_process_cpp, _py, _ada, _ts
   Report 2: speed 0.20 m/s
   Report 3: speed 0.40 m/s
   Report 4: speed 0.50 m/s
   ...
   Report 22: speed 0.50 m/s
   Report 23: speed 0.30 m/s
   Report 24: speed 0.10 m/s
   Report 25: speed 0.00 m/s
   ...
   Stopped: 1450 control steps, 0 late

The motor climbs at 2 m/s², holds what was asked, and brakes by itself 0.2 s after the
last order. Two things differ from :ex:`ros2_with_crom`, and both follow from chapter 5:

- **The orders come through a mailbox**, not through a ``Shared``. There is no callback
  to stamp them on arrival, so the loop notes when it took each one from the mailbox,
  with the instant of its cycle. That is the age it judges.
- **In TypeScript there is no mailbox and no shared state.** Every step runs in the thread
  of Node, one after another, so what one decides and another uses is a plain variable.

One more activity, or not?
==========================

An activity costs little to write, so it is tempting to make one for every piece of the
program. It is the right answer for some things and the wrong one for others.

**An activity is a thread with a schedule.** What it gives is that its step starts at its
own instants, with its own deadline and its own priority, and that a slow step of another
activity does not delay it. What it does not give is an order: two activities are two
threads, each woken at its instants, and nothing says which of the two runs first when
both are due.

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - One more activity, when
     - The same activity, when
   * - The work has **another rate**: control at 500 Hz, a report at 10 Hz
     - Two pieces run at the same rate, one after the other, on the same data: they are
       one step with two functions (and two marks, chapter 4)
   * - The work has **another urgency**: one part must meet 1 ms and run in real time,
       another may take 50 ms now and then
     - The second piece needs what the first just computed, **in this same cycle**
   * - The work **may block or allocate** (publishing through ROS 2, writing a file,
       printing) and must stay away from a loop that must not
     - The pieces would share so much state that most of the step would be inside a
       ``Guarded``
   * - You want its figures **apart**: its own line in ``crom ps``, its own deadline and
       reaction
     - You only want the computation to go faster on several cores: an activity is not
       a pool of workers

Three consequences of splitting that are easy to forget:

- **What crosses takes time.** A value published in a ``Shared`` is seen by the other
  activity when its next cycle begins: up to one period of the reader later. Data that
  goes through three activities is not three steps in a row. It is three loops that each
  look at what the one before left.
- **What crosses is the latest.** Through a ``Shared`` the slower one sees some values and
  not others. If every value counts, it is a ``Mailbox``, or it is one activity.
- **A deadline belongs to one activity.** It says nothing about the whole way of a piece
  of data through several of them. A limit on that way is declared for the system, in
  part two (chapter 14).

The same rule holds for the components of part two. A component that executes in **one**
way, at one rate or each time its data comes, is written with a ``step`` and declares that
way with ``schedule`` (chapter 11): one activity, made for it, with its name. Only a
component with **several** ways of executing (a loop at 500 Hz and a report at 10 Hz)
makes activities, one per way (chapter 12). One way of executing: ``step`` and
``schedule``. Several: activities.

In :ex:`ros2_with_crom` the three are well apart: three rates, one of them in real time, one
that runs callbacks of unknown length and one that publishes through ROS 2. The filter and
the command of chapter 4 are the opposite case: same rate, one after the other, one step.

When the pieces *are* different parts of the system and still have to run in a fixed order
in every cycle, the answer is not more activities but a **chain**: one activity whose steps
are of several components, run in order in one thread. That is chapter 12.

Large state between activities
==============================

If ``control`` and another activity need the same map, do not copy it: use
``crom::Guarded`` (chapter 5). In C++ it belongs to a component (chapter 11), and every
activity of that component may use it:

.. code-block:: cpp

   auto costmap = base.guarded("costmap", Costmap(2000, 2000));

You do not list who uses it. When the run starts, CROM shares it among the activities of
``base`` and the chains with a step of ``base``. In Rust and Ada you still name its users
when you make it. Only those activities can touch it while they run; before and after, any
thread. From anywhere else it is an error, not a race. A ``with`` inside another one is an error too:
two guarded states never lock each other.

A ``Guarded`` is the one piece of chapter 5 where an activity may wait, so CROM measures
it. ``crom ps`` adds to the line of each activity how often it waited, the longest wait
and the longest it held the state:

.. code-block:: text

   ... step 3 us (max 41 us), guarded: 12 waits (max 85 us), held max 310 us

and a cycle that is late because it waited says for what, and who held it (``it waited
1.8ms for 'costmap', held by map``). How to read it: ``held max`` of the *other* activity
is the longest your loop may have to wait. If that figure does not fit in the deadline of
the loop, less has to be done inside ``with``.

Sharing a ``Guarded`` between a real-time activity (chapter 7) and one that is not works,
thanks to the priority the lock inherits, but the real-time one then waits for as long as
the other holds it. So say how long that is, before they run:

.. code-block:: cpp

   costmap.max_hold(1ms);   // painting a row never takes longer

``crom check`` (chapter 14) counts it as the time the real-time loop may be blocked, and a
``with`` that holds it longer is counted (``stats().hold_overruns``) and said by the cycle
of that step: the proof is watched while it runs. Without it, ``crom check`` cannot prove the
real-time activity: its verdict is ``UNKNOWN``, saying what is missing. The integrator can also say it in the system file
(``sections:``, measured on the robot), which wins. :ex:`shared_costmap` in ``crom_examples``
is a complete program, in Rust, C++ and Ada (``max_hold`` in Rust and C++,
``Set_Max_Hold`` in Ada).

And the multi-threaded executor?
================================

You can keep using it inside an activity if your callbacks need it. But think first
whether what you wanted was real parallelism, or only that control did not wait for the
callbacks. The second you already have: each activity is a thread with its schedule, and
what they share goes through ``Shared``, ``Mailbox`` or ``Guarded``, with no locks of
yours. If some callbacks do end up running in threads of their own and not in a step of
``ros``, remember chapter 5: they cannot publish in a ``Shared`` whose writer belongs to
``ros``. A ``Mailbox`` is the piece for that case, because anybody may send.

**What you learned:** several activities at different rates in one program, publishing the
state from an activity of its own, :ex:`ros2_with_crom` as a complete program, when one more
activity is the right answer and when one step is, ``Guarded`` for large state and how
``crom ps`` shows its waits, and why you normally do not need the multi-threaded executor.
