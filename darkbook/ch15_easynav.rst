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

Contracts that keep the robot safe
==================================

A controller that computes with an old pose drives the robot from where it *was*. One that
computes without recent obstacles drives it blind. Neither fails loudly: the command looks
as good as any other. So the controller step declares two **freshness contracts**
(chapter 3), and CROM does not run its step unless both hold:

.. list-table::
   :header-rows: 1
   :widths: 26 34 40

   * - Input
     - At most
     - It protects from
   * - ``odometry/filtered``, the robot pose
     - ``pose_max_age``, 0.5 s by default
     - no localizer, or one that is stuck
   * - ``perceptions/points``, the obstacles
     - ``perceptions_max_age``, 0.5 s here (0 is no contract)
     - a laser that went silent

What happens when one breaks, step by step:

#. The input gets older than its limit. The cycles of ``/controller_node:rt`` are **held**:
   its step does not run, and nobody proposes a command.
#. The step that sends ``cmd_vel``, which runs every cycle, sees that the controller it
   was following stopped computing (two of its periods without a step), and **brakes the
   robot**, within its deceleration limits. It does not wait for ``cmd_timeout``; that
   timeout is for any other command nobody renews.
#. It is said: a step of the real-time chain held for 15 cycles in a row says which input it
   waits for (``on_stale``).
#. When the data is fresh again, the step runs again. Nothing has to be restarted.

The same chain starts at the sensor: the laser is declared ``required``, so with no recent
scan no perception is published, the contract on ``perceptions/points`` breaks, and the
robot brakes.

**Why a contract, and not a check in the controller.** The limit is declared once, where the
input is connected, and CROM enforces it for every cycle. The plugin has no code for it and
cannot forget it. And because it is declared, it is visible: ``crom ps`` counts the held
cycles, ``crom why odometry/filtered`` says who writes the pose and when it last did, and
``crom check`` can say before the robot moves whether the writer is fast enough for the age
asked.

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

Topics with the usual names
===========================

On ROS 2, EasyNav kept what its nodes know in a shared blackboard inside the process. It
existed for a good reason there: to avoid communication between nodes that live in the same
process. On CROM that reason is gone, because a topic between two components of a machine
*is* shared memory, and leaves the machine only while somebody outside reads it. So the
blackboard became topics, with the names a ROS 2 user expects:

.. list-table::
   :header-rows: 1
   :widths: 34 66

   * - Topic
     - What it is
   * - ``perceptions/points``
     - what the sensors see, filtered and fused
   * - ``odometry/filtered``
     - the robot pose, from the localizer
   * - ``map``, ``global_costmap/costmap_raw``
     - the map, and the costmap with its exact costs, which the planner reads
   * - ``goals``, ``navigation_state``
     - the goals of the mission and how it is going, from the goals activity
   * - ``plan``
     - the path, from the planner
   * - ``cmd_vel``
     - the command, from the controller
   * - ``diagnostics``
     - what each component says about itself

What is gained by that:

- **Every tool sees it.** A blackboard is visible only to code written for it. A topic is
  visible to ``crom top``, ``crom why``, ``crom graph``, RViz and ``ros2 topic echo``, with
  no publisher written for debugging.
- **Contracts apply.** The freshness contracts above are on topics. A value in a blackboard
  has no age anybody enforces.
- **It costs nothing when nobody looks.** ``global_costmap/costmap`` is an occupancy grid
  for people, made only while somebody reads it. Most topics have a ``<topic>/stringview``
  with their text, written only while somebody reads it (5 Hz, ``stringview_freq``; 0 is
  none). The EasyNav terminal UI shows them all, and its time statistics come from ``crom
  trace stats``.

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
       with their priority after the state. ``held`` on
       ``/controller_node:rt`` is a contract at work
   * - ``crom graph``
     - the simulator and RViz as ROS 2 nodes, the seven components, and the topics above
       between them
   * - ``crom why odometry/filtered``
     - who writes the pose and when it last did: the first question when the controller is
       held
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

To see a contract at work, make the perceptions stop on purpose (chapter 12): start
EasyNav with ``CROM_FAULTS=1`` in its environment, send a goal, and run ``crom fault
/perceptions/points stop 3s``. ``crom ps`` counts held cycles on ``/controller_node:rt``
while the robot brakes, and it goes on by itself when the three seconds are over.

**What you learned:** what a real system looks like on CROM, and why it is built that way:
one component per job in one process; two chains where order matters and activities where
it does not; steps at
the rate of their plugins, and the command sent every cycle; freshness contracts that stop
the robot when the pose or the obstacles are old; one life cycle for all, the controller
last up and first down; topics instead of a blackboard. Everything in it is something you
already know.

.. container:: crom-dark-nav

   :doc:`← Before <ch14_ros2>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch16_deploying>`
