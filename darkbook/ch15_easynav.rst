:nosearch:

15. A real system: EasyNav on CROM
##################################

Everything in this book comes together in a navigation stack. `EasyNav
<https://github.com/crom-robotics/EasyNavigation/tree/crom>`_ — costmaps, AMCL localization,
A* planning and an MPC controller — runs on CROM with the same algorithms, plugins and
parameters it has on ROS 2, and drives a simulated Kobuki through a house.

This chapter reads it as a design: for each choice, what was chosen and **why**, with the
chapter that taught the tool. None of it is new. That is the point.

Seven components, two chains and three activities
=================================================

EasyNav is seven components in one process: ``system_node``, ``sensors_node``,
``maps_manager_node``, ``localizer_node``, ``planner_node``, ``controller_node`` and
``recovery_node``.

**Why seven components.** Each one is a job of a navigation stack, with its own plugins and
parameters: a user configures ``controller_node`` and ``planner_node`` apart, and each has
its own lines in ``crom ps`` and its own node in ``ros2 node list``. **Why one process:**
EasyNav is deployed as a single binary and a parameter file, and components of one process
can run in a fixed order and share one life cycle.

Their work runs in **two chains** and **three activities** (chapter 5) that CROM runs, each
in a thread it makes. EasyNav makes no thread of its own, and almost all the locks it needed
between its threads are gone (a necessary one is left, around the particles of the
localizer, which the real-time chain and the slow one both work on). Each step goes at the
rate of its plugin; with the parameters of the Kobuki:

.. code-block:: text

   chain rt, 200 Hz, real time where permitted:
     /system_node:safety       every cycle     may the robot move?
     /sensors_node:rt          every cycle     the sensors are read
     /localizer_node:rt        50 Hz           where the robot is
     /controller_node:rt       30 Hz           the command is computed
     /recovery_node:rt         every cycle     the recovery system has its say
     /controller_node:cmd_vel  every cycle     the command is selected, smoothed, sent
     /system_node:heartbeat    its period      the heartbeat, if it has one

   activities, 200 Hz, each in its thread:
     /system_node:supervise                    supervision
     /system_node:goals                        goals: requests, progress, arrival
     /sensors_node:sense                       points for whoever looks

   chain slow, 10 Hz:
     /localizer_node           5 Hz            localization that is not real-time
     /maps_manager_node        10 Hz           the costmap and its filters
     /system_node:goals_watch  every cycle     new goals?
     /planner_node             3 Hz            the path to the goals
     /recovery_node            10 Hz           the recovery system looks at it all
     /system_node:nav_state    5 Hz            the navigation state as text, for people

   one call runs them all: crom::run(*this, *sensors_node_, rt, slow)

Why two chains, three activities, and why these
-----------------------------------------------

The work of a navigation stack falls into three kinds, and they must not get in each
other's way:

.. list-table::
   :header-rows: 1
   :widths: 14 40 46

   * - Where
     - What is in it
     - Why it runs apart
   * - chain ``rt``
     - the way from the sensors to the motors: check it is safe to move, read, locate,
       compute a command, let the recovery system override it, send it
     - it is what keeps the robot from hitting things, so it gets real-time priority and
       nothing slow may be in it
   * - activities ``supervise``, ``goals``, ``sense``
     - supervision, the goals (requests, progress, arrival), and the points of the sensors
       for whoever looks
     - they are light and must answer quickly (a new goal, a cancel), but they handle
       requests and text, which have no place in real time. None of them needs another to
       run first, so each is an activity of its own
   * - chain ``slow``
     - the costmap, the planner, the part of the localizer that corrects with the map, and
       the recovery system that looks at them
     - its steps take long. In a thread of its own, with another priority, a slow plan
       never delays a command or a goal

**Why chains, and not one activity per step.** Chapter 5 gave the rule: when the order between
two steps matters, they go in a chain. In ``rt`` it does: the controller must compute with
the pose the localizer found **in that very cycle**, from the readings the sensors took in
that very cycle. In a chain each step takes the picture of its inputs right before it runs,
so the data crosses the whole chain in one cycle, and the order never depends on which
thread woke up first. The same holds in ``slow``, and that is why it stays a chain: the
planner plans on the costmap of that cycle, and the recovery system, last, must see what the
steps before it just made. Where the order does not matter (supervision, goals, the points
for people), the work is an activity, the simplest thing that runs at a rate.

**Why the same component in two chains.** ``localizer_node`` is in ``rt`` (it predicts where
the robot is, 50 times per second) and in ``slow`` (it corrects that with the map, 5 times
per second). They are two kinds of cycles of one component, each with its name
(``/localizer_node:rt`` and ``/localizer_node``), which is what ``cycle(name)`` on a step
is for. The sensors and the recovery system are split the same way, and the controller
has two steps in ``rt``: one that computes and one that sends.

Why these rates
---------------

- **The chain is the fastest thing in it.** ``rt`` runs at 200 Hz (``rt_freq`` of
  ``system_node``), the activities at 200 Hz (``freq``) and ``slow`` at 10 Hz
  (``slow_freq``).
- **Each step goes at the rate of its plugin**, kept without drift: the MPC controller
  computes at 30 Hz, the localizer predicts at 50 Hz. A plugin says how often it needs to
  work, and no faster.
- **A step cannot be faster than its chain.** EasyNav checks it before anything runs and
  refuses to start, naming the parameter.
- **The command goes out every cycle.** The controller computes 30 times per second, but
  the step that selects, smooths and sends ``cmd_vel`` runs at 200 Hz. So a brake, or an
  override of the recovery system, goes out in the next cycle of the chain, 5 ms later at
  most, not at the next computation of the MPC.
- **New data runs a step at once.** Besides its rate, the localizer runs when the sensors
  raise ``perceptions``, the controller when they do or the localizer raises ``pose``, and
  the planner when the goals change: in the same cycle and in order, never as a callback.
  The step of the sensors itself runs as soon as one of their inputs has data, also between
  cycles: a trigger on the inputs, not on topic names, so a sensor remapped while EasyNav
  runs still wakes it. The inputs exist once the sensors configure, so the trigger is given
  them then, and the new ones after each reconfiguration (``watch``).

The real-time chain asks for real time *if permitted* (chapter 13; ``use_real_time: false``
turns it off), so EasyNav also runs on a laptop or in a container, and it says at the end
whether it had it. Its priority follows from its 5 ms period: 73.

Between the chains and the activities, without locks
----------------------------------------------------

When the recovery system decides to abort the mission, from the real-time chain or the slow
one, it sends a notice through a ``Mailbox`` (chapter 5) to the ``goals`` activity, the only
one that touches the mission. Sending never waits, so the real-time chain can do it; and
since one activity owns the mission, nothing else has to be protected. And because no step
runs while a transition is made, what only changes in transitions — the plugins, the robot
limits, the frames — is read without locks.

Nothing runs because a message arrived: every step runs when the schedule says, and ``crom
ps`` shows the schedule EasyNav really keeps.

Checks that keep the robot safe
===============================

A controller that computes with an old pose drives the robot from where it *was*. One that
computes without recent obstacles drives it blind. Neither fails loudly: the command looks
as good as any other. The pose and the obstacles are not topics but values of the
navigation state (see below), so their age is checked by EasyNav itself, in the real-time
chain, against the stamp of each value:

.. list-table::
   :header-rows: 1
   :widths: 26 34 40

   * - Input
     - At most, checked by
     - It protects from
   * - ``robot_pose``, the robot pose
     - ``system_node`` ``safety.max_pose_age``, 1 s by default (0 is off), in the
       ``safety`` step, the first of every cycle
     - no localizer, or one that is stuck
   * - the point perceptions, the obstacles
     - ``controller_node`` ``perceptions_max_age``, 0.5 s here (0, the default, is no
       check), before the controller computes
     - a laser that went silent

What happens when the perceptions get old, step by step:

#. The newest valid perception is older than ``perceptions_max_age``, or there is none. The
   controller step still runs, but does not call the plugin, and nobody proposes a command.
   It says once why it does not compute (``The controller does not compute: its perceptions
   are too old``).
#. The step that sends ``cmd_vel``, which runs every cycle, sees that the controller it
   was following does not compute, and **brakes the robot** at once, within its
   deceleration limits. It does not wait for ``cmd_timeout``; that timeout is for any other
   command nobody renews.
#. When the data is fresh again, the controller computes again. Nothing has to be restarted.

A controller with no ``robot_pose`` at all is held the same way. A pose that is there but
old is the job of the ``safety`` step: it is an ERROR (``diagnostics.robot_pose``:
``robot_pose is ... s old``), and in safety mode (``safety.mode``) it also inhibits motion,
so the robot brakes to zero until the pose is usable again.

The same chain starts at the sensor: the laser is declared ``required``, so with no recent
scan no new perception is set and the ones there are left as not valid, the check of the
controller fails, and the robot brakes.

**Why the limit is a parameter, and not code in each plugin.** The age is checked once, by
the node that runs the plugin, for every controller plugin. The plugin has no code for it
and cannot forget it.

One life cycle
==============

A navigation stack that is half active is dangerous: a controller that runs while the
localizer is being configured, or a planner alive after the controller went away. So the
seven components form a **group** (chapter 6) led by ``system_node``, and are configured,
activated and shut down as one:

- **Going up**: sensors, maps, localizer, planner, recovery, controller. All or none: if one
  refuses, what was done is undone. The controller is last, so nothing commands the robot
  until everything it needs is there.
- **Going down**: the other way round, once no step of EasyNav is running. **The controller
  first**, so the robot is stopped before anything else is touched.

However the chains and activities end (Ctrl-C, a request of the recovery system, an exception), EasyNav
shuts the group down, and the controller leaves the robot stopped.

One navigation state, and topics at its edges
=============================================

On ROS 2, EasyNav keeps what its nodes know in a shared blackboard inside the process, the
**navigation state** (``NavState``): values of any type by key, such as ``robot_pose``, the
point perceptions, the maps, the goals and the path. On CROM it is still there, with the
same keys and the same ``get``, ``set`` and ``has`` for the plugins. ``system_node`` makes
it and gives it to the other six components. What changed is underneath: each key is a
``crom::Shared`` (chapter 5), a value shared without locks.

**Why a shared state, and not topics, between the components.**

- **Any type, no message.** A key holds any C++ value: a costmap, a list of perceptions. Nothing is converted to a message and back, and the plugins keep the
  interface they have on ROS 2.
- **Reading never waits and never copies.** A real-time step that reads the map never waits
  for the slow step that writes it, and a writer in a real-time step allocates nothing once
  its key is warm.
- **One coherent picture per cycle.** Each step keeps still, for its whole cycle, the values
  it has read, whatever other threads write meanwhile.
- **One writer per key.** The first component that sets a key owns it; another one that
  tries throws, unless the key was opened for several writers (the few that are orders
  given by several parts).

What is still a topic is what crosses the edge of EasyNav, or what a person looks at. In the
Kobuki playground:

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Topic
     - What it is
   * - ``scan_raw``, ``odom``
     - read: the laser (the ``topic`` of each sensor) and the odometry, which AMCL reads
   * - ``goal_pose``, ``initialpose``
     - read: a goal and an initial pose, as RViz sends them
   * - ``easynav_control``, ``easynav_manager_info``
     - the goals of the mission and how it is going, from the goals activity
   * - ``cmd_vel``
     - the command (``cmd_vel_stamped`` with ``use_cmd_vel_stamped``)
   * - ``diagnostics``, ``mitigation``
     - what each component says about itself, and what the mitigations of the recovery
       system do
   * - ``sensors_node/perceptions``
     - the points of every sensor together, while somebody reads them
   * - ``maps_manager_node/costmap/map``, ``maps_manager_node/costmap/dynamic_map``
     - the base map, latched, and the costmap, while somebody reads it
   * - ``localizer_node/costmap/pose``, ``localizer_node/costmap/particles``
     - the estimate of AMCL and its particles
   * - ``planner_node/astar/path``
     - the path, while somebody reads it
   * - ``controller_node/mpc/predicted``, ``.../reference``, ``.../obstacles``
     - what the MPC predicts, follows and avoids
   * - ``easynav_navstate``
     - the whole navigation state as text

A plugin names its topics ``<component>/<plugin>/<name>``, so two plugins never collide.
The safety layer adds ``easynav_configuration``, the parameters of the run, latched, and
``easynav_heartbeat`` and ``easynav_safety_status`` when they are configured.

What the tools see:

- **Every topic**, as any other: ``crom top``, ``crom why``, ``crom graph``, RViz and ``ros2
  topic echo``.
- **The navigation state**, as text on ``easynav_navstate``: every key with its value. A
  ``nav_state`` step at the end of the slow chain writes it, 5 times per second
  (``nav_state_freq``; 0 is never), and only while somebody reads it, because making the
  text is not free. The EasyNav terminal UI and ``ros2 easynav nav_state`` read it, and the
  time statistics of the terminal UI come from ``crom trace stats``.

All the names are relative: ``-r __ns:=/robot1`` moves the whole stack (chapter 14).

Run it
======

With the EasyNav playgrounds installed (for the simulator and the map), in separate
terminals:

.. code-block:: console

   $ ros2 run rmw_zenoh_cpp rmw_zenohd
   $ ros2 launch easynav_playground_kobuki_worlds gazebo_sim.launch.yaml
   $ ros2 run easynav_system system_main --ros-args \
       --params-file src/easynav/EasyNavigation/easynav_system/params/kobuki_costmap_mpc.params.yaml
   $ rviz2 -d install/easynav_system/share/easynav_system/rviz/kobuki_costmap_mpc.rviz \
       --ros-args -p use_sim_time:=true
   $ ros2 run easynav_tools tui

The simulator, RViz and the terminal UI are ROS 2 programs, and stay as they were: the
daemon makes one graph of them and EasyNav (chapter 14).

What each tool shows
====================

Send a goal with *2D Goal Pose* in RViz, and look at it with the tools of chapter 12:

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Command
     - What to look for
   * - ``crom ps``
     - one line per step, with ``[chain rt]`` or ``[chain slow]``, one line per activity
       (``/system_node:supervise``, ``/system_node:goals``, ``/sensors_node:sense``), and
       the line marked ``[drives the life cycle]``. Each at its rate; the real-time ones
       with their priority after the state
   * - ``crom graph``
     - the simulator and RViz as ROS 2 nodes, the seven components, and the topics above
       between them
   * - ``crom why scan_raw``
     - who writes the laser and when it last did: the first question when the controller
       says it does not compute because its perceptions are too old
   * - ``crom clock``
     - ``sim``: the daemon follows ``/clock`` of the simulator, and every step runs in
       that time (chapter 11)
   * - ``crom trace stats``
     - how long each step takes, and how regular it is. The marks of the plugins are there
       as stretches of their own
   * - ``crom trace gantt --seconds 0.5``
     - the chains and the activities along time: the steps of ``rt`` one after the other in every cycle,
       and the long steps of ``slow`` next to them, not in their way
   * - ``crom lifecycle set /system_node deactivate``
     - the whole group goes down, the controller first: the robot brakes. ``activate``
       brings it back

.. code-block:: console

   $ crom ps
   $ crom graph
   $ crom clock
   $ crom trace stats
   $ crom trace gantt --seconds 0.5
   $ crom lifecycle set /system_node deactivate     # the controller brakes first
   $ crom lifecycle set /system_node activate

To see the check at work, cut the laser while the robot follows a path: stop whatever
publishes ``scan_raw`` in the simulator. Half a second after the last scan (``forget_time``
and ``perceptions_max_age`` are both 0.5 s here) the sensors say
``No data for more than 0.500000 s from: laser1`` (a WARN in ``diagnostics.sensors``), the
controller logs ``The controller does not compute: its perceptions are too old`` and
``The controller is held (...): stopping the robot``, and the robot brakes. When scans
arrive again the controller logs ``The controller computes again``, and the robot goes on
by itself.

``crom fault scan_raw stop 3s`` (chapter 12) does not do it here: a ``stop`` is applied by
the writer of the topic, if it accepts faults, and ``scan_raw`` comes from a ROS 2 program
through the daemon, which applies none.

**What you learned:** what a real system looks like on CROM, and why it is built that way:
one component per job in one process; two chains where order matters and activities where
it does not; steps at
the rate of their plugins, and the command sent every cycle; a controller that does not
compute with old obstacles, and a robot that brakes meanwhile; one life cycle for all, the
controller last up and first down; one navigation state shared in the process without
locks, and topics only at its edges. Everything in it is something you
already know.

.. container:: crom-dark-nav

   :doc:`← Before <ch14_ros2>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch16_deploying>`
