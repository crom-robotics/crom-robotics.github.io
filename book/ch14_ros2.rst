14. Living with ROS 2
#####################

Everything in this book was a ROS 2 node too. This chapter gathers what matters when a
CROM system works next to ROS 2 software — which is the usual case. See also
:doc:`../ros2/index`.

The link
========

- The daemon talks to ROS 2 nodes that use ``rmw_zenoh``: start ``ros2 run rmw_zenoh_cpp
  rmw_zenohd`` and set ``RMW_IMPLEMENTATION=rmw_zenoh_cpp`` on the ROS 2 side.
- Use the same ``ROS_DOMAIN_ID`` everywhere (0 by default).
- A topic leaves the machine only while somebody outside reads it.

Namespaces, names and parameters
================================

The command line of a component is that of a ROS 2 node:

.. code-block:: console

   $ ros2 run crom_examples talker --ros-args -r __ns:=/robot1
   $ ros2 run crom_examples cruise --ros-args -r __node:=cruise_left -p max_speed:=0.5
   $ ros2 run crom_examples cruise --ros-args --params-file my.params.yaml

With ``__ns``, every relative name of the component moves with it: write relative names
(``chatter``, not ``/chatter``) in components meant to run in several robots.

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

Message types are those of ROS 2 interface packages. For your own package, call
``crom_interface_package`` in its ``CMakeLists.txt`` next to the usual ``rosidl`` generation:
the CROM types are generated once, when the package is built, and both sides use the same
definitions.

**What you learned:** what to set to share a graph; namespaces and parameters from the
command line; the ROS 2 tools on CROM components; your own interfaces.
