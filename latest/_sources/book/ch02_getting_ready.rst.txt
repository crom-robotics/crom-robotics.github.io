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

``rosdep`` brings what is missing: ``cargo`` for the core of CROM, which is written in
Rust, ``rmw_zenoh_cpp`` and the ROS 2 demo nodes the examples talk to. Source
``install/setup.bash`` in every terminal you use. The Ada examples are built only where
there is an Ada compiler (``gnat`` and ``gprbuild``); this part of the book does not need
them.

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
connects to the router as soon as it finds it. There is one per domain, and it leaves by
itself when the domain has been empty for a while. It is what lets the tools of CROM see
the ROS 2 nodes, and it cleans up after a program that died. It is not in the path of the
data: the programs of a machine keep working if it is not running.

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
   $ crom ps                   # each program and each node: where it runs, how many topics it reads and writes
   $ crom top                  # the topics, live: writers, readers, rate, age

``crom ps`` has one line for each of the two. Its column ``WHERE`` says ``local`` for what
CROM runs on this machine, which it knows in detail, and ``ros2`` for a ROS 2 node, which
it sees through the daemon. ``crom ps`` and ``crom top`` read the shared memory of the
machine. They do not subscribe to anything, so looking does not change what you look at.
You will use them in every chapter, and chapter 8 goes through them one by one.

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
           crom::crom crom::geometry_msgs)
         install(TARGETS motor DESTINATION lib/${PROJECT_NAME})

      ``crom_cpp`` is headers only (C++17). The message types of CROM live in a namespace of
      their own, ``crom::geometry_msgs::msg::Twist``, in ``crom/geometry_msgs/msg/twist.hpp``,
      so they sit next to those of ``rosidl`` in the same program without clashing.
      ``crom/ros/geometry_msgs/msg/twist.hpp`` includes both and adds the conversion
      between them (chapter 5).

   .. tab-item:: Python
      :sync: python

      A package of yours that uses CROM from Python depends on ``crom_py``:

      .. code-block:: xml

         <exec_depend>rclpy</exec_depend>
         <exec_depend>geometry_msgs</exec_depend>
         <exec_depend>crom_py</exec_depend>

      The module is ``crom``. A message type is asked by its ROS 2 name,
      ``crom.message('geometry_msgs/msg/Twist')``, and it is a class of its own, next to
      the one ``rclpy`` uses. There is no generation step: the class is built from the
      installed definition of the interface package the first time it is asked for.

   .. tab-item:: Rust
      :sync: rust

      A package of yours with Rust programs is built by colcon through CMake, with cargo
      against the crates that CROM installs (no network). The message types of an interface
      package are the crate ``crom_<package>``, installed by its CROM package; renamed in
      ``Cargo.toml``, the code uses them with the names of ROS 2:

      .. code-block:: xml

         <build_depend>cargo</build_depend>
         <depend>crom</depend>
         <depend>crom_geometry_msgs</depend>

      .. code-block:: toml

         [dependencies]
         crom = "0.0.1"
         geometry_msgs = { package = "crom_geometry_msgs", version = "0.0.1" }

      .. code-block:: cmake

         find_package(crom REQUIRED)  # brings cargo and crom_cargo_args()
         find_package(crom_geometry_msgs REQUIRED)
         crom_cargo_args(CARGO_ARGS)

      and ``use geometry_msgs::msg::Twist;`` in the code. The complete ``CMakeLists.txt``,
      which runs cargo and installs the programs, is in the :doc:`Rust API <../api/rust>`.

For your own interface packages one line in their ``CMakeLists.txt`` is enough, next to the
usual ``rosidl`` generation:

.. code-block:: cmake

   find_package(crom_idl REQUIRED)
   crom_interface_package(my_interfaces DEPENDS std_msgs geometry_msgs)

``DEPENDS`` names the other interface packages its types contain. Their CROM types come
from the packages ``crom_std_msgs`` and ``crom_geometry_msgs``, which the ``package.xml``
has to depend on. The types of CROM are generated once, when the package is built, from
the same ``.msg``, ``.srv`` and ``.action`` files: both sides use the same definitions.

**What you learned:** how to build CROM, one graph for everything (``rmw_zenoh``, the same
domain), what ``cromd`` is for, ``crom ps`` and ``crom top``, and which dependencies a
package of yours adds.
