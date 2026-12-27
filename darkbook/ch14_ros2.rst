:nosearch:

14. Living with ROS 2
#####################

Everything in this book was a ROS 2 node too. CROM is an extension of ROS 2: it adds a way
of writing the components that need a schedule, contracts and real time, and keeps them in
the ROS 2 world, with the same messages, the same graph, the same tools and the same
conventions. Nothing you have in ROS 2 has to change for a component to join it. This
chapter gathers what matters when a CROM system works next to ROS 2 software, which is the
usual case. See also :ref:`ros2-interoperability`.

One graph
=========

.. code-block:: text

        ROS 2 nodes                       one machine
   ┌──────────────────┐      ┌──────────────────────────────────────┐
   │ rviz2, nav2,     │      │  cromd ── shared memory ── component │
   │ ros2 cli, your   │◄────►│    │                    ├─ component │
   │ nodes (rmw_zenoh)│ Zenoh│    └── ROS 2 graph      └─ component │
   └──────────────────┘      └──────────────────────────────────────┘

There are two ways data moves, and it helps to know which is which:

.. list-table::
   :header-rows: 1
   :widths: 30 35 35

   * - Between
     - The data goes through
     - Who takes part
   * - two components of one machine
     - shared memory: the reader looks at what the writer wrote
     - only the two of them. No daemon, no router, no network
   * - a component and a ROS 2 node, or a component of another machine
     - Zenoh, the same protocol ``rmw_zenoh`` speaks
     - the daemon of the machine, ``cromd``

The **daemon** is the one door of a CROM system to the rest of the graph. It does three
things:

- It **announces** every component as a node, with its publishers, subscriptions, services
  and actions, so ``ros2 node list`` and every other tool see it. And it keeps track of the
  ROS 2 nodes, so ``crom ps`` and ``crom graph`` show them.
- It **carries data both ways**, and only when needed: a topic leaves the machine only
  while somebody outside subscribes to it. A point cloud that only local components read
  never touches the network.
- It **cleans up**: when a component dies, even with ``kill -9``, it removes it from the
  graph and frees what it held, within a fraction of a second.

What it does not do is stand between two local components. If the daemon stops, the
components keep exchanging data; only the link with ROS 2 and the cleaning up wait for it
to come back. Components open no network connections themselves: only the daemon does, so
there is a single place where what leaves and enters the machine is decided.

Nobody has to start it: the first component of a domain does, and it leaves when the
domain has been empty for a while. There is never more than one per domain.

To share a graph, three things must agree:

- ROS 2 nodes use ``rmw_zenoh``: set ``RMW_IMPLEMENTATION=rmw_zenoh_cpp`` in every terminal
  where a node or a ``ros2`` command runs (and ``ros2 daemon stop`` once, if a ROS 2 daemon
  was started with another RMW).
- The Zenoh router of ROS 2 runs: ``ros2 run rmw_zenoh_cpp rmw_zenohd``. The daemon connects
  to it as soon as it is there (``tcp/localhost:7447``, or ``CROM_ZENOH_ROUTER``). It does
  not matter what starts first.
- The same ``ROS_DOMAIN_ID`` everywhere (0 by default).

.. code-block:: console

   $ crom daemon
   cromd of domain 0: pid 3184875, started on demand: it leaves once the domain has had no component, and the crom tools have not looked through it, for a while
     reaches the router (tcp/localhost:7447), security off

When a ROS 2 node does not see a component, this is the first thing to look at. ``crom why
<topic>`` also says when the daemon is not running or does not reach the router.

The same messages
=================

A ``sensor_msgs/msg/LaserScan`` is the same type on both sides: the same ``.msg``
definition and the same type identity (the hash ROS 2 gives each definition). A component
and a ROS 2 node that name the same type mean the same thing.

One thing differs in how a topic is read, and it is on purpose. A CROM topic holds **the
latest value**: a reader slower than its writer sees the newest value, not a queue of old
ones. That is what state needs (a scan, an odometry, a command). For events, where every
message matters, an output keeps its last messages and a reader drains them (chapter 2),
and the daemon forwards every one of them to ROS 2. ROS 2 nodes keep their own queues, as
always.

Namespaces, names and remapping
===============================

The command line of a component is that of a ROS 2 node:

.. code-block:: console

   $ ros2 run crom_examples talker --ros-args -r __ns:=/robot1
   $ ros2 run crom_examples listener --ros-args -r chatter:=/robot1/chatter
   $ ros2 run crom_examples params --ros-args -r __node:=cruise_left -p max_speed:=0.5
   $ ros2 run crom_examples params --ros-args --params-file my.params.yaml

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Rule
     - What it does
   * - ``-r __ns:=/robot1``
     - moves the component, and every relative name it uses, to a namespace
   * - ``-r __node:=name``
     - renames the component
   * - ``-r from:=to``
     - points every topic, service or action the component calls ``from`` somewhere else,
       before it connects
   * - ``-r <node>:from:=to``
     - the same, for one component of a process that has several

Names are resolved as ROS 2 resolves them: a relative name (``chatter``) against the
namespace, an absolute one (``/chatter``) as it is, and ``~`` against the name of the
node. The first rule that matches wins. So the advice is the one you know: write relative
names in components meant to run in several robots, and ``-r __ns:=/robot1`` moves the
whole thing.

A rule that cannot be read stops the program, saying what is wrong in it. It is never
ignored: a robot that starts with a remapping silently dropped is listening to the wrong
topic.

CROM adds one thing: ``crom remap`` does the same to a component **that is already
running**, without touching its code.

.. code-block:: console

   $ crom remap /fusion
   /fusion (pid 4242)
     in  /scan                                    sensor_msgs/msg/LaserScan
     out /fused                                   sensor_msgs/msg/LaserScan
     client /get_map                              nav_msgs/srv/GetMap
     action_server /navigate                      nav2_msgs/action/NavigateToPose
   $ crom remap /fusion /scan:=/scan_back --when-ready 2
   /fusion: in  /scan → /scan_back (was /scan)
   $ crom remap /fusion --reset

The port changes between two cycles, never in the middle of a step, and the ROS 2 graph
follows. With ``--when-ready`` an input switches only once the new topic has data, so it is
never left without a value. Several rules at once are all or nothing. The remapping lasts
while the process does: started again, the component follows its command line.

Parameters
==========

The parameters of a component are those of a ROS 2 node (chapter 7): ``-p name:=value``
and ROS 2 parameter files when it starts, ``ros2 param list|get|set|describe|dump`` while it
runs. CROM adds two things to them:

- **A type and limits, enforced.** A parameter is declared with a default value, which
  fixes its type, and with what it admits. A value that breaks that is refused before it
  reaches the component, and whoever asked is told why. The component has no code to check
  values.
- **A moment.** A change is applied between two cycles: inside a step a parameter is one
  value.

``crom check`` reads the parameters a system gives (chapter 12): a wrong type, a value out
of range or a required one missing is found before anything runs, and a name nobody
declares, which a ROS 2 node ignores, is said with the name probably meant.

The ROS 2 tools
===============

.. list-table::
   :widths: 40 60

   * - ``ros2 node|topic|service|action list``
     - see the components and what they offer
   * - ``ros2 topic echo|hz|pub``
     - read and write their topics
   * - ``ros2 service call``, ``ros2 action send_goal``
     - ask them
   * - ``ros2 param get|set|dump``
     - their parameters
   * - ``ros2 lifecycle get|set``
     - drive the managed ones
   * - ``ros2 bag record|play``
     - record them, and play to them
   * - RViz, ``rqt_console``, ``tf2_echo``
     - see their data, their messages, their frames

Some notes on what is behind each row:

- **Services and actions** work both ways. A ROS 2 client calls a service a component
  serves, and a component calls a service of a ROS 2 node. An action is what it is in
  ROS 2 (three services and two topics, with the same messages).
- **Life cycle.** A component written to be driven (one with code for its transitions, or
  one that does not start active, chapter 6) offers the services and the topic of
  ``lifecycle_msgs``: ``ros2 lifecycle`` and the lifecycle managers of ROS 2 work on it.
  They are answered between cycles, never inside a step.
- **Recordings** are MCAP with the profile of ROS 2: each side plays what the other
  recorded (chapter 11).
- **Time.** While a simulator publishes ``/clock``, it is the time of every component, with
  nothing to set in each (chapter 11).
- **TF.** The transforms a component tells are seen by ``tf2_echo`` and RViz, and a
  component asks for transforms ROS 2 nodes tell, ``/tf_static`` included (chapter 10).
- **Logging** goes to the console in the format of ROS 2 and to ``/rosout``.

To look at a robot from your computer, ``crom shell <robot>`` opens a shell in which
``rviz2``, ``ros2 topic list`` and every ROS 2 program see that robot, with the domain, the
RMW and the router already set (chapter 16).

Your interfaces
===============

CROM does not have message types of its own: it uses the ``.msg``, ``.srv`` and ``.action``
definitions of ROS 2 interface packages. What it needs is the code for them in its
languages, and there is **one generator** for that, run **once per interface package, when
the package is built**. The result is a **companion package**: ``crom_std_msgs`` for
``std_msgs``, ``crom_geometry_msgs`` for ``geometry_msgs``, ``crom_sensor_msgs``, and so
on. A program finds the package and links its target:

.. code-block:: cmake

   find_package(crom_sensor_msgs REQUIRED)
   target_link_libraries(my_node crom::crom crom::sensor_msgs)

In Rust the companion package is also a crate, ``crom_sensor_msgs``, with the names of
ROS 2 when it is renamed in ``Cargo.toml``:

.. code-block:: toml

   [dependencies]
   crom = "0.0.1"
   sensor_msgs = { package = "crom_sensor_msgs", version = "0.0.1" }

and the code says ``use sensor_msgs::msg::LaserScan;``. The package also depends on
``crom_sensor_msgs`` in its ``package.xml``, and its ``CMakeLists.txt`` finds it
(``find_package(crom_sensor_msgs REQUIRED)``) before ``crom_cargo_args()``, which points
cargo at the crates it uses.

Why once per package, and not in each program that uses a type: every program of a system
then uses the same generated code for the same definition, and a type is built one time
however many programs use it.

For your own interface package, or one that has no companion yet, call
``crom_interface_package`` in its ``CMakeLists.txt`` next to the usual ``rosidl``
generation. The package then serves both sides from the same definitions.

.. code-block:: cmake

   find_package(crom_idl REQUIRED)
   crom_interface_package(${PROJECT_NAME} DEPENDS std_msgs geometry_msgs)

``DEPENDS`` names the interface packages its types contain; ``package.xml`` depends on their
companions (``crom_std_msgs``, ``crom_geometry_msgs``).

If two programs ever disagree on a type (one was built against an older definition), it is
not silent: a writer of another type on a topic is an error for its readers, ``crom why``
says it as a problem, and ``crom check`` finds it before anything runs.

Hardware that speaks only DDS
=============================

Everything above needs the ROS 2 side to use ``rmw_zenoh``. For your own nodes that is one
environment variable. But some hardware comes with a ROS 2 driver over DDS that cannot be
changed: the base of an iRobot Create 3 (and of a TurtleBot 4) is one. For that case, and
only for it, there is ``crom_dds_bridge``. It runs next to the driver, on the robot, and
passes its topics to CROM and back:

.. code-block:: console

   $ RMW_IMPLEMENTATION=rmw_fastrtps_cpp ros2 run crom_dds_bridge crom_dds_bridge \
       --to-crom /odom /tf /tf_static --to-dds /cmd_vel

It is one process with a node of ``rclcpp`` over DDS on one side and a component of CROM on
the other. The messages pass as they travel, with one copy and no code per type: the types
come from the DDS graph. From there on, the components of CROM read them from shared
memory, and your computer sees them over Zenoh. Each DDS publisher becomes a writer of its
own in CROM, with its history and durability, so ``/tf`` of several publishers loses none
and ``/tf_static`` keeps what each said. Nothing runs while nothing comes.

Its limits:

- **A topic goes one way only**: to CROM or to DDS, as its command line says.
- **Topics only.** The services and actions of the base do not pass.
- **Not for** ``rmw_zenoh``: there is nothing to bridge there, and it refuses to start.

``crom deploy init --robot icreate3`` (or ``turtlebot4``) puts it in the description of the
robot (chapter 16).

CROM in a ROS 2 program
=======================

So far a program was either a CROM component or a ROS 2 node. It can be both. A ROS 2 node
keeps being one, with its subscriptions, publishers and parameters, and takes from CROM, in
the same program, a loop with a schedule, a deadline, real time and ``crom ps``.

Two things make that possible. First, the types of CROM live in a namespace and a directory
of their own (``crom::geometry_msgs::msg::TwistStamped``, in
``crom/geometry_msgs/msg/twist_stamped.hpp``), so they sit next to those of ``rosidl`` in
the same program, and each has its conversion in ``crom/ros/...``:

.. code-block:: cpp

   #include "crom/ros/geometry_msgs/msg/twist_stamped.hpp"  // both types, and the conversion

   geometry_msgs::msg::TwistStamped theirs = crom::to_ros(ours);
   crom::geometry_msgs::msg::TwistStamped ours = crom::from_ros(theirs);

Second, an activity (chapter 5) does not need a component. One made without a component
belongs to **the component of the process**: there is one per process, made when first
needed and called as the program. CROM sees it as any component, with its life cycle, its
lines in ``crom ps`` and its trace. ROS 2 does not see it at all: it offers no services and
no topics, because the program already has its own nodes.

:ex:`ros2_with_crom` in ``crom_examples`` (C++, and :ex:`ros2_with_crom.py` with ``rclpy``) is
an ``rclcpp`` node, ``motor_bridge``, with
a subscription to ``/cmd_vel``, a publisher on ``/motor/velocity`` and a parameter
``max_accel``. In the same program, three CROM activities:

.. list-table::
   :widths: 25 75

   * - ``control``, 500 Hz
     - real time where permitted, a 1 ms deadline: drives the motor toward the order
       within ``max_accel``, and brakes when the order is older than 0.2 s
   * - ``ros``, 100 Hz
     - spins the executor of ``rclcpp``: its callbacks run in this activity
   * - ``report``, 10 Hz
     - publishes what the motor does, through ``rclcpp``

The subscription writes the latest order into a ``crom::Shared``, and the control loop
reads it without waiting:

.. literalinclude:: ../_external/crom_examples/cpp/ros2_with_crom.cpp
   :language: cpp
   :start-at: // What a teleop or a planner asks
   :end-before: // ROS 2 itself, scheduled by CROM

The executor of ``rclcpp`` is not spun by a thread of yours. It is the step of an activity:

.. code-block:: cpp

   rclcpp::executors::SingleThreadedExecutor executor;
   executor.add_node(node);
   crom::Activity ros("ros", crom::hz(100.0).outputs(order_writer), [&] {executor.spin_some(0ms);});

and the three are run together, with the code for the life cycle of the process given
first:

.. code-block:: cpp

   crom::set_on_transition(
     [&](crom::Transition t) {
       if (t == crom::Transition::Deactivate || t == crom::Transition::Shutdown) {
         speed = 0.0;
       }
       return true;
     });
   const auto reports_of = crom::run(control, ros, report);

The threads of this program
---------------------------

This is the part worth understanding well, because it is where a ROS 2 program with a fast
loop usually gets hard: who runs what, and what may touch what. Here nobody writes a
thread. ``crom::run(control, ros, report)`` makes one per activity, and the thread that
calls it stays inside until all of them end.

.. list-table::
   :header-rows: 1
   :widths: 20 20 60

   * - Thread
     - Who makes it
     - What runs in it
   * - of ``control``
     - CROM
     - the control step, 500 times per second, under real-time scheduling where permitted
       (priority 80, from its 1 ms deadline). No code of ``rclcpp`` runs here
   * - of ``ros``
     - CROM
     - ``executor.spin_some``, 100 times per second, under ordinary scheduling. **Every
       callback of the node runs here**: the subscription to ``/cmd_vel``, and whatever
       else the node has
   * - of ``report``
     - CROM
     - the report step, 10 times per second: it calls ``velocity->publish``
   * - the one that calls ``crom::run`` (``main``)
     - the program
     - no step. It looks after the life cycle: it runs the code given with
       ``crom::set_on_transition`` (here, the motor is set to zero on ``deactivate`` and
       ``shutdown``), with no step of any activity in progress

What follows from that:

- **A slow callback cannot delay the control loop.** A callback runs in the thread of
  ``ros``, with ordinary scheduling; the control step runs in another thread with real-time
  priority. If a callback takes long, ``crom ps`` shows ``/ros2_with_crom:ros`` late, and
  ``control`` keeps its 500 Hz.
- **The executor has a pace, and it is visible.** Spinning at 100 Hz means a message waits
  about 10 ms at most for its callback. That is a choice written in the schedule, not an effect
  of what else the process does. For a teleop order that is plenty; the loop that must be
  fast does not go through the executor at all.
- **The two sides meet in one place.** The callback writes the order into a ``Shared``; the
  control step reads the latest one. Nobody waits and there is no lock. The writer is named
  by the schedule of ``ros`` (``outputs(order_writer)``) and the reader by that of
  ``control`` (``inputs(order_reader)``): each end has one owner, written in the code
  (chapter 5).
- **The age of the order is judged, not assumed.** The callback stamps the order when it
  arrives, and the control step brakes when that stamp is older than 0.2 s. A teleop that
  died never leaves a stale order driving the motor.
- **Ctrl-C is CROM's.** The program starts ``rclcpp`` without its signal handlers
  (``rclcpp::SignalHandlerOptions::None``), so CROM takes Ctrl-C and stops every activity
  in order. When one activity ends, the others end with it.

.. code-block:: console

   $ ros2 run crom_examples ros2_with_crom
   $ ros2 topic pub -r 20 /cmd_vel geometry_msgs/msg/TwistStamped "{twist: {linear: {x: 0.5}}}"
   $ ros2 topic echo /motor/velocity --field twist.linear.x
   $ crom ps                                         # /ros2_with_crom:control at 500 Hz
   $ crom lifecycle set /ros2_with_crom deactivate   # the loops stop, the motor braked

``ros2 node list`` shows ``motor_bridge``, the node. ``crom ps`` shows ``/ros2_with_crom``,
the program, with its three activities, the rate of each and how late the control loop ever
started. Its life cycle is driven with ``crom lifecycle``; ``ros2 lifecycle`` does not see
it, since it is not in the ROS 2 graph.

When the node later needs topics in shared memory, freshness contracts or a place in a
fixed order, it becomes a component: with one loop, its ``step()`` and a ``schedule`` in
the constructor (chapter 3); with several, activities of the component
(``component.activity``, chapter 5), or steps of a chain, and ``crom::run(component)``
runs them.

**What you learned:** how CROM and ROS 2 share a graph: the daemon, Zenoh, what stays in
shared memory and what travels, and what to set; names, namespaces and remapping, also
while a component runs; parameters; the ROS 2 tools on CROM components; interfaces, with
one generator and companion packages; ``crom_dds_bridge`` for hardware that speaks only
DDS, and its limits; CROM activities inside an ``rclcpp`` node, the threads there, and
``crom::to_ros`` / ``crom::from_ros``.

.. container:: crom-dark-nav

   :doc:`← Before <ch13_real_time>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch15_easynav>`
