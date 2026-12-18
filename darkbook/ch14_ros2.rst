:nosearch:

14. Living with ROS 2
#####################

Everything in this book was a ROS 2 node too. This chapter gathers what matters when a
CROM system works next to ROS 2 software — which is the usual case. See also
:doc:`../ros2/index`.

The link
========

- The daemon (``cromd``) talks to ROS 2 nodes that use ``rmw_zenoh``: start ``ros2 run
  rmw_zenoh_cpp rmw_zenohd`` and set ``RMW_IMPLEMENTATION=rmw_zenoh_cpp`` on the ROS 2 side.
  The daemon connects to the router as soon as it is there (``tcp/localhost:7447``, or
  ``CROM_ZENOH_ROUTER``).
- Use the same ``ROS_DOMAIN_ID`` everywhere (0 by default).
- A topic leaves the machine only while somebody outside reads it.
- Between components of one machine the data stays in shared memory, with or without the
  daemon and the router.

Namespaces, names and parameters
================================

The command line of a component is that of a ROS 2 node:

.. code-block:: console

   $ ros2 run crom_examples talker --ros-args -r __ns:=/robot1
   $ ros2 run crom_examples listener --ros-args -r chatter:=/robot1/chatter
   $ ros2 run crom_examples cruise --ros-args -r __node:=cruise_left -p max_speed:=0.5
   $ ros2 run crom_examples cruise --ros-args --params-file my.params.yaml

With ``__ns``, every relative name of the component moves with it: write relative names
(``chatter``, not ``/chatter``) in components meant to run in several robots. A remapping
(``-r from:=to``) points a topic, service or action somewhere else before the component
connects; names are resolved as ROS 2 resolves them. A rule that cannot be read stops the
program, saying what is wrong in it. ``crom remap`` does the same to a component that is
already running.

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

Your interfaces
===============

Message types are those of ROS 2 interface packages. The common ones have a companion
package with their CROM types: ``crom_std_msgs``, ``crom_geometry_msgs``,
``crom_sensor_msgs``... A program finds the package and links its target:

.. code-block:: cmake

   find_package(crom_sensor_msgs REQUIRED)
   target_link_libraries(my_node crom_cpp::crom_cpp crom::sensor_msgs)

For your own package, call ``crom_interface_package`` in its ``CMakeLists.txt`` next to the
usual ``rosidl`` generation: the CROM types are generated once, when the package is built,
and both sides use the same definitions.

.. code-block:: cmake

   find_package(crom_idl REQUIRED)
   crom_interface_package(${PROJECT_NAME} DEPENDS std_msgs geometry_msgs)

``DEPENDS`` names the interface packages its types contain; ``package.xml`` depends on their
companions (``crom_std_msgs``, ``crom_geometry_msgs``).

Hardware that speaks only DDS
=============================

Some hardware comes with a ROS 2 driver over DDS that cannot be changed: the base of an
iRobot Create 3 (and of a TurtleBot 4) is one. ``crom_dds_bridge`` runs next to it, on the
robot, and passes its topics to CROM and back:

.. code-block:: console

   $ RMW_IMPLEMENTATION=rmw_fastrtps_cpp ros2 run crom_dds_bridge crom_dds_bridge \
       --to-crom /odom /tf /tf_static --to-dds /cmd_vel

The messages pass as they travel, with one copy and no code per type; from there on, the
components of CROM read them from shared memory, and your computer sees them over Zenoh.
Each DDS publisher becomes a writer of its own in CROM, with its history and durability, so
``/tf`` and ``/tf_static`` lose nothing. A topic goes one way only, and only topics pass:
the services and actions of the base do not. ``crom deploy init --robot icreate3`` (or
``turtlebot4``) puts it in the description of the robot (chapter 16).

CROM in a ROS 2 program
=======================

A ROS 2 node keeps being one, and takes from CROM what ROS 2 does not give it. The types
of CROM live in ``crom::`` and in ``crom/`` (``crom::geometry_msgs::msg::TwistStamped``,
``#include "crom/geometry_msgs/msg/twist_stamped.hpp"``), so they sit next to those of
``rosidl`` in the same program, and each has its conversion in ``crom/ros/...``:

.. code-block:: cpp

   #include "crom/ros/geometry_msgs/msg/twist_stamped.hpp"  // both types, and the conversion

   geometry_msgs::msg::TwistStamped theirs = crom::to_ros(ours);
   crom::geometry_msgs::msg::TwistStamped ours = crom::from_ros(theirs);

``ros2_with_crom`` in ``crom_examples`` is an ``rclcpp`` node — subscription to
``/cmd_vel``, publisher on ``/motor/velocity``, parameter ``max_accel`` — with three CROM
activities:

.. list-table::
   :widths: 25 75

   * - ``control``, 500 Hz
     - real time where permitted, a 1 ms deadline: drives the motor toward the order
       within ``max_accel``, and brakes when the order is older than 0.2 s
   * - ``ros``, 100 Hz
     - spins the executor of ``rclcpp``: its callbacks run in this activity
   * - ``report``, 10 Hz
     - publishes what the motor does, through ``rclcpp``

No component is made: the activities belong to the process, which CROM sees as
``/ros2_with_crom``, with its life cycle. ROS 2 sees the ``rclcpp`` node, ``motor_bridge``.

The subscription writes the latest order into a ``crom::Shared``, and the control loop
reads it without waiting:

.. literalinclude:: ../_external/crom_examples/cpp/ros2_with_crom.cpp
   :language: cpp
   :start-at: // What a teleop or a planner asks
   :end-before: // ROS 2 itself, scheduled by CROM

.. code-block:: console

   $ ros2 run crom_examples ros2_with_crom
   $ ros2 topic pub -r 20 /cmd_vel geometry_msgs/msg/TwistStamped "{twist: {linear: {x: 0.5}}}"
   $ ros2 topic echo /motor/velocity --field twist.linear.x
   $ crom ps                                         # /ros2_with_crom:control at 500 Hz
   $ crom lifecycle set /ros2_with_crom deactivate   # the loops stop, the motor braked

**What you learned:** what to set to share a graph; namespaces and parameters from the
command line; the ROS 2 tools on CROM components; your own interfaces; CROM activities
inside an ``rclcpp`` node, and ``crom::to_ros`` / ``crom::from_ros``; ``crom_dds_bridge``
for hardware that speaks only DDS.

.. container:: crom-dark-nav

   :doc:`← Before <ch13_real_time>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch15_easynav>`
