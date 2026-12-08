14. A real system: EasyNav on CROM
##################################

Everything in this book comes together in a navigation stack. `EasyNav
<https://github.com/crom-robotics/EasyNavigation/tree/crom>`_ — costmaps, AMCL localization,
A* planning and an MPC controller — runs on CROM with the same algorithms, plugins and
parameters it has on ROS 2, and drives a simulated Kobuki through a house.

Seven components, two loops
===========================

EasyNav is seven components in one process: ``system_node``, ``sensors_node``,
``maps_manager_node``, ``localizer_node``, ``planner_node``, ``controller_node`` and
``recovery_node``. Their work runs in **two sequences** (chapter 4), each stage at the rate
of its plugin:

.. code-block:: text

   real time, 200 Hz:
     /sensors_node:rt          every cycle     the sensors are read
     /localizer_node:rt        50 Hz           where the robot is
     /controller_node:rt       30 Hz           the command is computed
     /recovery_node:rt         10 Hz           the recovery system has its say
     /controller_node:cmd_vel  every cycle     the command is selected, smoothed, sent

   the rest, 200 Hz:
     /system_node              every cycle     life cycle, supervision
     /sensors_node             every cycle     points for whoever looks
     /localizer_node           5 Hz            localization that is not real-time
     /maps_manager_node        10 Hz           the costmap and its filters
     /system_node:goals        every cycle     goals: requests, progress, arrival
     /planner_node             3 Hz            the path to the goals
     /recovery_node            10 Hz           the recovery system looks at it all
     /system_node:views        5 Hz            the text of each topic, for people

A stage works on what the stages before it published **in that very cycle**. Nothing runs
because a message arrived: every stage runs when the schedule says, and ``crom ps`` shows
the schedule EasyNav really keeps.

Contracts that keep the robot safe
==================================

The controller stage declares a **freshness contract** on the robot pose
(``odometry/filtered``, at most 0.5 s old). Without a localizer, or with a stuck one, its
cycles are held: nobody proposes a command, and the robot is braked when ``cmd_timeout``
passes. ``crom why odometry/filtered`` says so.

One life cycle
==============

The seven components form a **group** (chapter 5) led by ``system_node``. Going up: sensors,
maps, localizer, planner, recovery, controller — all or none. Going down, the other way
round, once no step of EasyNav is running: **the controller first**, so the robot is stopped
before anything else is touched.

Topics with the usual names
===========================

What used to be a shared blackboard inside EasyNav is now topics, in shared memory, with
the names a ROS 2 user expects: ``plan``, ``goals``, ``odometry/filtered``,
``navigation_state``, ``map``, ``global_costmap/costmap``, ``perceptions/points``,
``cmd_vel``, ``diagnostics``. All relative: ``-r __ns:=/robot1`` moves the whole stack. Each of
them has a ``<topic>/stringview`` with its text, written only while somebody reads it; the
EasyNav terminal UI shows them all, and its time statistics come from ``crom trace``.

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

   $ crom ps
   $ crom clock
   $ crom trace stats
   $ crom lifecycle set /system_node deactivate     # the controller brakes first
   $ crom lifecycle set /system_node activate

**What you learned:** what a real system looks like on CROM — and that everything in it is
something you already know.
