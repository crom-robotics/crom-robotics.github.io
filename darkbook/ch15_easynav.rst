:nosearch:

15. A real system: EasyNav on CROM
##################################

Everything in this book comes together in a navigation stack. `EasyNav
<https://github.com/crom-robotics/EasyNavigation/tree/crom>`_ — costmaps, AMCL localization,
A* planning and an MPC controller — runs on CROM with the same algorithms, plugins and
parameters it has on ROS 2, and drives a simulated Kobuki through a house.

Seven components, three loops
=============================

EasyNav is seven components in one process: ``system_node``, ``sensors_node``,
``maps_manager_node``, ``localizer_node``, ``planner_node``, ``controller_node`` and
``recovery_node``. Their work runs in **three loops** (chapter 5) that CROM runs, each in a
thread it makes: EasyNav makes no thread of its own, and almost all the locks it needed between
its threads are gone (a necessary one is left, around the particles of the localizer, which
the real-time loop and the slow one both work on). Each stage goes at the rate of its plugin,
which cannot be above the rate of its loop (``rt_freq``, ``freq`` and ``slow_freq`` of
``system_node``); with the parameters of the Kobuki:

.. code-block:: text

   loop rt, 200 Hz, real time where permitted:
     /sensors_node:rt          every cycle     the sensors are read
     /localizer_node:rt        50 Hz           where the robot is
     /controller_node:rt       30 Hz           the command is computed
     /recovery_node:rt         10 Hz           the recovery system has its say
     /controller_node:cmd_vel  every cycle     the command is selected, smoothed, sent

   loop main, 200 Hz:
     /system_node:supervise    every cycle     supervision
     /sensors_node             every cycle     points for whoever looks
     /system_node:goals        every cycle     goals: requests, progress, arrival

   loop slow, 10 Hz:
     /localizer_node           5 Hz            localization that is not real-time
     /maps_manager_node        10 Hz           the costmap and its filters
     /planner_node             3 Hz            the path to the goals
     /recovery_node            10 Hz           the recovery system looks at it all
     /system_node:views        5 Hz            the text of each topic, for people

   /system_node                                drives the life cycle of all of them

The slow work never delays the real-time loop: it is in another thread, with another
priority. The real-time loop asks for real time *if permitted* (chapter 13;
``use_real_time: false`` turns it off), and EasyNav says at the end whether it had it.
When the recovery system decides to abort the mission, from the real-time loop or the slow
one, it sends a notice through a ``Mailbox`` to the goals stage, the only one that
touches the mission; sending never waits. And because no step runs while a transition is
made, what only changes in transitions — the plugins, the robot limits, the frames — is read
without locks.

A stage works on what the stages before it published **in that very cycle**. Nothing runs
because a message arrived: every stage runs when the schedule says, and ``crom ps`` shows
the schedule EasyNav really keeps.

Contracts that keep the robot safe
==================================

The controller stage declares two **freshness contracts**: on the robot pose
(``odometry/filtered``, at most ``pose_max_age``, 0.5 s by default) and on the obstacles it
avoids (``perceptions/points``, at most ``perceptions_max_age``, 0.5 s here; 0 is no
contract). Without a localizer, with a stuck one, or with a laser that went silent, its
cycles are held: nobody proposes a command, and the stage that sends ``cmd_vel`` brakes the
robot as soon as it sees the controller held, without waiting for ``cmd_timeout``. That
timeout is for any other command nobody renews. A stage of the real-time loop held for 15
cycles in a row says which input it waits for (``on_stale``); ``crom ps`` counts the held
cycles, and ``crom why odometry/filtered`` says who writes the pose and when it last did.

One life cycle
==============

The seven components form a **group** (chapter 6) led by ``system_node``. Going up: sensors,
maps, localizer, planner, recovery, controller — all or none. Going down, the other way
round, once no step of EasyNav is running: **the controller first**, so the robot is stopped
before anything else is touched.

Topics with the usual names
===========================

What used to be a shared blackboard inside EasyNav is now topics, in shared memory, with
the names a ROS 2 user expects: ``plan``, ``goals``, ``odometry/filtered``,
``navigation_state``, ``map``, ``global_costmap/costmap``, ``perceptions/points``,
``cmd_vel``, ``diagnostics``. All relative: ``-r __ns:=/robot1`` moves the whole stack.
``global_costmap/costmap`` is an occupancy grid for people, made only while somebody reads
it; the planner reads the exact costs in ``global_costmap/costmap_raw``. Most of them have a
``<topic>/stringview`` with their text, written only while somebody reads it (5 Hz,
``stringview_freq``; 0 is none); the EasyNav terminal UI shows them all, and its time
statistics come from ``crom trace stats``.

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

Send a goal with *2D Goal Pose* in RViz, and watch it with the tools of this book:

.. code-block:: console

   $ crom ps                    # the three loops, their stages and their rates
   $ crom graph
   $ crom clock                 # sim: the daemon follows /clock of the simulator
   $ crom trace stats
   $ crom trace gantt --seconds 0.5
   $ crom lifecycle set /system_node deactivate     # the controller brakes first
   $ crom lifecycle set /system_node activate

**What you learned:** what a real system looks like on CROM — and that everything in it is
something you already know.

.. container:: crom-dark-nav

   :doc:`← Before <ch14_ros2>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch16_deploying>`
