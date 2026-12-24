CROM and ROS 2
##############

CROM is an extension of ROS 2. It adds to a ROS 2 system a way to say **when** code runs
(rates, deadlines, real time), contracts on how old the data may be, and shared memory
between the parts of one machine. Everything it adds stays inside the ROS 2 world: the same
messages, the same graph, the same tools, the same conventions.

Nothing you have has to change. Your nodes, launch files, packages, recordings and
visualisations stay as they are. A robot can use CROM in one loop of one node, in a few
components, or in most of its software, and every part sees every other.

.. contents:: On this page
   :local:
   :depth: 1

Start inside the nodes you have
===============================

The first way to use CROM is inside an ordinary ``rclcpp`` or ``rclpy`` program. The node
keeps its subscriptions, publishers and parameters. You give CROM the code that has to run
on time, as an **activity**: a step and a schedule.

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Activity control(
           "control", crom::every(2ms).deadline(1ms).realtime(crom::Realtime::IfPermitted).inputs(order_reader),
           [&](crom::Cycle & cycle) {/* ... */});
         crom::Activity ros("ros", crom::hz(100.0).outputs(order_writer), [&] {executor.spin_some(0ms);});
         const auto reports = crom::run(control, ros);

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         ros = crom.activity('ros', ros_step, hz=100.0, outputs=[order_writer])
         control = crom.activity('control', control_step, period=0.002, deadline=0.001, inputs=[order_reader])
         reports = crom.run(control, ros)

There are two activities here, each a step and a schedule. ``control`` is the loop: it
runs every 2 ms, in a thread CROM makes, with a deadline that is watched. ``ros`` spins the executor of ROS 2, so the
callbacks of the node run in its steps, as they always did, a hundred times per second. A
slow callback delays ``ros`` and not ``control``.

What the program gains, without becoming anything else:

- a loop at a fixed rate, without drift, with late and skipped cycles counted;
- a deadline, and a reaction when it is missed too often (warn, deactivate, fault, stop);
- real-time scheduling asked for in the schedule, with the priority derived from the
  deadline (C++; Python is never real time);
- ``Shared`` and ``Mailbox`` to pass data between the callbacks and the loop without locks;
- a line per activity in ``crom ps``, and every step in ``crom trace``.

In the graph of ROS 2 nothing changes: the program still has only its own nodes. CROM sees
the program as one more component, called as the executable; ROS 2 does not see that one.

``ros2_with_crom`` in :repo:`crom_examples` is a complete program in C++ and in Python
(``ros2_with_crom_py``, with ``rclpy``): a node that takes ``/cmd_vel``, and an activity that drives a simulated motor at 500 Hz and
brakes by itself when the last order is older than 0.2 s.

.. code-block:: console

   $ ros2 run crom_examples ros2_with_crom

The first part of :doc:`the Book <../book/index>` is about this way of using CROM, from
:doc:`../book/ch03_first_loop` on.

Then, the component
===================

Activities give your code its time. The data still reaches it through the callbacks of
ROS 2: it arrives when the executor delivers it, and your step decides whether it is recent
enough. That is how ROS 2 is meant to work, and for most of a robot it is what you want.

For the parts where the data has to be as predictable as the time (a controller, a safety
monitor, a chain sensor → filter → control), there is the **CROM component**. It reads and
writes its topics through CROM, and it is a node of the ROS 2 graph.

.. list-table::
   :header-rows: 1
   :widths: 24 38 38

   * -
     - Activities in a ROS 2 program
     - A CROM component
   * - What you write
     - Your ``rclcpp`` or ``rclpy`` node, plus the steps
     - The steps, and the inputs and outputs they use
   * - How data arrives
     - In the callbacks of the node
     - In a picture of the inputs, taken when each cycle begins
   * - Stale data
     - The step looks at the stamp and decides
     - A contract on the input: without recent data the step does not run
   * - Between programs of one machine
     - As your RMW carries it
     - In shared memory, with large messages read in place
   * - Replaying a recording
     - The loops repeat; the callbacks arrive when they arrive
     - The same run, bit by bit, in lockstep
   * - In ``ros2 node list``
     - The nodes the program had
     - One node per component

When to use each: start with activities, in the node you already have. Write a component
when a loop needs its inputs fresh by contract, when several steps must run in a fixed
order on the same data (a chain), or when a failure has to be reproduced from a recording.
A component has activities too, made with ``component.activity(...)``, and
``crom::run(component)`` runs them all; the simplest one, ``node.run(schedule)``, is the
timer of a ROS 2 node. Both live
in the same system, and in the same graph. The second part of the Book starts at
:doc:`../book/ch11_component`.

One graph
=========

The ``cromd`` daemon connects a CROM system with ROS 2 nodes that use ``rmw_zenoh``, in both
directions. It is started by the first program that needs it: there is nothing to launch.

.. code-block:: text

        ROS 2 nodes                       one machine
   ┌──────────────────┐      ┌──────────────────────────────────────┐
   │ rviz2, nav2,     │      │  cromd ── shared memory ── component │
   │ ros2 cli, your   │◄────►│    │                    ├─ component │
   │ nodes (rmw_zenoh)│ Zenoh│    └── ROS 2 graph      └─ component │
   └──────────────────┘      └──────────────────────────────────────┘

- Every component **appears as a node**, with its publishers, subscriptions, services and
  actions. ``ros2 node list``, ``ros2 topic list|info|echo|hz`` and RViz work on it.
- Data flows **both ways, and only when needed**: a topic leaves the machine only while
  somebody outside subscribes to it. Between components of the same machine, the data never
  leaves shared memory.
- The daemon is not in the local data path. Components keep exchanging data if it stops;
  only the link with ROS 2 waits for it to come back.
- ``crom ps`` and ``crom graph`` list the ROS 2 nodes of the graph too, next to the
  components.

The ROS 2 side uses ``rmw_zenoh``: set ``RMW_IMPLEMENTATION=rmw_zenoh_cpp`` and start its
router, as in any system on that RMW (:doc:`../getting_started/index`).

**Hardware that speaks only DDS.** Some robot bases publish over DDS and cannot change.
``crom_dds_bridge`` is one process with an ``rclcpp`` node over DDS on one side and a CROM
component on the other. It passes the topics you name, in the direction you say, as the
bytes they travel in. It carries topics only: services and actions do not pass.

.. code-block:: console

   $ RMW_IMPLEMENTATION=rmw_fastrtps_cpp crom_dds_bridge --to-crom /odom /tf /tf_static --to-dds /cmd_vel

The same interfaces
===================

CROM uses the ``.msg``, ``.srv`` and ``.action`` definitions of ROS 2, with **the same type
identity** (the RIHS01 type hash): a ``sensor_msgs/msg/LaserScan`` is the same type on both
sides. The types of an interface package are generated once, when it is built, under their
ROS names: ``crom_sensor_msgs`` for ``sensor_msgs``, and so on. Your own interface packages
work the same way, with one call in CMake, and keep their ``rosidl`` generation for the
ROS 2 side.

In C++ the types of CROM live in ``crom::`` (``crom::geometry_msgs::msg::TwistStamped``), so
a program can use them next to those of ``rosidl``. Each one has its conversion:

.. code-block:: cpp

   #include "crom/ros/geometry_msgs/msg/twist_stamped.hpp"

   geometry_msgs::msg::TwistStamped theirs = crom::to_ros(ours);         // CROM -> ROS 2
   crom::geometry_msgs::msg::TwistStamped ours = crom::from_ros(theirs);  // ROS 2 -> CROM

Everything a node has
=====================

A CROM component offers what a ROS 2 node offers, and the tools of ROS 2 work on it.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - ROS 2
     - With CROM
   * - Topics
     - Any number of writers and readers, CROM components and ROS 2 nodes alike.
   * - Services
     - A ROS 2 client calls a service a component serves, and a component calls a service
       of a ROS 2 node. ``ros2 service list|call`` work on them.
   * - Actions
     - ``ros2 action send_goal`` drives a server written with CROM, and a CROM client asks
       a ROS 2 action server.
   * - Parameters
     - Typed and with limits. ``ros2 param list|get|set|describe|dump`` work, and so do
       ROS 2 parameter files: ``--ros-args --params-file file.yaml``.
   * - Command line
     - ``--ros-args -p name:=value``, ``-r __ns:=/robot1``, ``-r __node:=name`` and
       remapping (``-r chatter:=/robot/chatter``), resolved as ROS 2 resolves them.
   * - Life cycle
     - A managed component offers the ``lifecycle_msgs`` services and topic:
       ``ros2 lifecycle nodes|get|list|set`` and the lifecycle managers of ROS 2 work on it.
   * - TF
     - Transforms told by a component are seen by ``tf2_echo``, RViz and every node, and a
       component asks for the transforms ROS 2 nodes tell, ``/tf_static`` included.
   * - Logging
     - To the console in the ROS 2 format and to ``/rosout``: ``rqt_console`` shows it.
   * - Recordings
     - MCAP with the ROS 2 profile: ``ros2 bag`` plays and inspects what CROM records, and
       CROM plays what ``ros2 bag`` records.
   * - Simulated time
     - While a simulator (or ``ros2 bag play --clock``) publishes ``/clock``, it is the time of
       every CROM component, with nothing to set.
   * - QoS
     - As in ``rmw_zenoh``: reliability, durability and depth apply, and no two profiles are
       incompatible. Deadline, lifespan and liveliness are announced and not applied, as
       in ``rmw_zenoh`` itself; CROM has its own for them, checked: ``max_age`` where a value
       is read, ``valid_for`` where it is written (announced to ROS 2 as the lifespan), and
       the lifeline of every writer. ``cromd`` says it once when a ROS 2 endpoint asks for
       them.
   * - Type descriptions
     - ``cromd`` answers ``get_type_description`` for every component, so the tools of ROS 2
       that ask for the definition of a type get it.

Every word of ROS 2 and its name in CROM, where it changes, is in
:doc:`From ROS 2 to CROM: the words <vocabulary>`.

.. toctree::
   :hidden:

   vocabulary

Three things to know when you come from a ROS 2 subscription:

- **A topic holds its latest value.** A reader that looks less often than the writer
  writes sees the newest message, not a backlog. That is what state needs (a scan, a
  velocity command). For events where every message counts, an output keeps its last
  messages and the reader drains them.
- **Services and actions have no callbacks.** A server looks at the requests in its step
  and answers them; a client asks with one call. When each request is served is decided by
  the schedule of the server.
- **A clock that comes from another machine is handled.** A ROS 2 node stamps with the
  clock of its own machine. When that clock is off, the daemon measures by how much and
  moves the stamps of the headers, so that ages and TF mean what they say. ``crom clock``
  lists it.

What CROM adds to a ROS 2 system
================================

- **Time you can declare**: loops at a fixed rate, deadlines with reactions, budgets, and
  real-time priorities derived from the deadlines. In your nodes, or in components.
- **Data with a contract**: a consistent picture of the inputs per cycle, and inputs that
  say how old their value may be.
- **Shared-memory transport between local components**, with large messages read in place
  (Rust, C++ and Python), and a writer that never waits for its readers.
- **Tools that show the real schedule**: ``crom ps``, ``crom top``, ``crom graph``,
  ``crom why`` and ``crom trace`` read rates, ages, lateness and traces from shared memory,
  without subscribing to anything. They list the ROS 2 nodes of the graph too.
- **A system that is checked before it starts**: ``crom check`` asks every program what it
  declares and says whether they fit together, in data and in time.
- **What the system does when a part fails**, declared in one file: modes, restarts, a
  black box.
- **From the desk to the robot**: ``crom deploy`` installs a workspace on a robot and runs
  it as a service; ``crom security`` turns on mutual TLS for the ``rmw_zenoh`` network.
- **More languages for the same graph**: Rust, C++, Python, Ada and TypeScript (for Node),
  with the same model, and a C interface for any other language.

:doc:`../critical/index` explains each guarantee in detail.

Adopting CROM, one loop at a time
=================================

Nothing has to change at once.

#. Keep your ROS 2 nodes, launch files, tools and visualisations.
#. Give the loop that matters most to CROM, inside its node, as an activity. Look at it
   with ``crom ps``. This alone tells you how late it runs today.
#. Add a deadline, a reaction, real time, as the loop needs them.
#. Write as components the parts where the data must be fresh by contract, or the order
   fixed. They join the graph like any node.
#. When the system matters as a whole, describe it in a system file and let ``crom check``
   verify it.

You can stop at any step, and what you have is still a ROS 2 system.

That is how EasyNav runs on CROM: the same algorithms, plugins and parameters, its
components in CROM chains, while RViz, the ROS 2 command line, Gazebo and its own terminal
UI keep working with it. See :doc:`../book/ch14_system`.
