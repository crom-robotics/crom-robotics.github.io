2. Getting ready
################

What you need
=============

- Linux, with ROS 2 Rolling, ``rosdep`` and ``colcon``.
- A workspace like the ones you already use.

Build CROM and its examples
===========================

CROM is built like any other package of your workspace:

.. code-block:: console

   $ mkdir -p ~/crom_ws/src && cd ~/crom_ws
   $ git clone https://github.com/crom-robotics/CROM.git src/CROM
   $ git clone https://github.com/crom-robotics/crom_examples.git src/crom_examples
   $ rosdep install --from-paths src --ignore-src -y
   $ colcon build --symlink-install
   $ source install/setup.bash

``rosdep`` brings what is missing: the Rust toolchain for the core of CROM, ``rmw_zenoh_cpp``
and the ROS 2 demo nodes the examples talk to. Source ``install/setup.bash`` in every
terminal you use.

One graph
=========

Your nodes and everything CROM adds share one graph through ``rmw_zenoh``. In every terminal
where a node or a ``ros2`` command runs:

.. code-block:: console

   $ export RMW_IMPLEMENTATION=rmw_zenoh_cpp
   $ ros2 daemon stop          # once, if a ros2 daemon was running with another RMW

And start the Zenoh router, as with any system on ``rmw_zenoh``:

.. code-block:: console

   $ ros2 run rmw_zenoh_cpp rmw_zenohd

Use the same ``ROS_DOMAIN_ID`` everywhere (0 if you say nothing). There is nothing else to
do. The daemon of CROM, ``cromd``, is started by the first program that needs it, and it
connects to the router as soon as it finds it.

A first look
============

Start two nodes, one of ``demo_nodes_cpp`` and one of the examples of CROM:

.. code-block:: console

   $ ros2 run demo_nodes_cpp talker

.. code-block:: console

   $ ros2 run crom_examples listener

The listener hears the talker, as always. Now look at the system:

.. code-block:: console

   $ ros2 node list            # the two nodes
   $ crom ps                   # each program and each node: where it runs, what it reads and writes
   $ crom top                  # the topics, live: writers, readers, rate, age

``crom ps`` and ``crom top`` read the shared memory of the machine. They do not subscribe to
anything, so looking does not change what you look at. You will use them in every chapter.

What your package adds
======================

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      A package of yours that uses CROM from C++ depends on ``crom_cpp`` and, for the
      message types, on the CROM package of each interface package
      (``crom_geometry_msgs`` for ``geometry_msgs``, and so on):

      .. code-block:: xml

         <depend>rclcpp</depend>
         <depend>geometry_msgs</depend>
         <depend>crom_cpp</depend>
         <depend>crom_geometry_msgs</depend>

      .. code-block:: cmake

         find_package(rclcpp REQUIRED)
         find_package(geometry_msgs REQUIRED)
         find_package(crom_cpp REQUIRED)
         find_package(crom_geometry_msgs REQUIRED)

         add_executable(motor src/motor.cpp)
         target_link_libraries(motor
           rclcpp::rclcpp ${geometry_msgs_TARGETS}
           crom_cpp::crom_cpp crom::geometry_msgs)
         install(TARGETS motor DESTINATION lib/${PROJECT_NAME})

      ``crom_cpp`` is headers only (C++17). The message types of CROM live in a namespace of
      their own, ``crom::geometry_msgs::msg::Twist``, in ``crom/geometry_msgs/msg/twist.hpp``,
      so they sit next to those of ``rosidl`` in the same program without clashing.

   .. tab-item:: Python
      :sync: python

      A package of yours that uses CROM from Python depends on ``crom_py``:

      .. code-block:: xml

         <exec_depend>rclpy</exec_depend>
         <exec_depend>geometry_msgs</exec_depend>
         <exec_depend>crom_py</exec_depend>

      The module is ``crom``. A message type is asked by its ROS 2 name,
      ``crom.message('geometry_msgs/msg/Twist')``, and it is a class of its own, made from
      the definition of the interface package, next to the one ``rclpy`` uses.

For your own interface packages one line in their ``CMakeLists.txt`` is enough, next to the
usual ``rosidl`` generation:

.. code-block:: cmake

   find_package(crom_idl REQUIRED)
   crom_interface_package(my_interfaces DEPENDS std_msgs geometry_msgs)

The types of CROM are generated once, when the package is built, from the same ``.msg``,
``.srv`` and ``.action`` files: both sides use the same definitions.

**What you learned:** how to build CROM, one graph for everything (``rmw_zenoh``, the same
domain), ``crom ps`` and ``crom top``, and which dependencies a package of yours adds.
