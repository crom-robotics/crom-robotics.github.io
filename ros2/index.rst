CROM and ROS 2
##############

CROM is an extension of ROS 2. It brings a different way of writing the components that
need it — cycles, contracts, shared memory — and keeps them inside the ROS 2 world: same
messages, same graph, same tools, same conventions. A robot can be all ROS 2, all CROM, or
anything in between, and every part sees every other.

.. contents:: On this page
   :local:
   :depth: 1

One graph
=========

The ``cromd`` daemon connects a CROM system with ROS 2 nodes that use ``rmw_zenoh``, in both
directions.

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

The same interfaces
===================

CROM uses the ``.msg``, ``.srv`` and ``.action`` definitions of ROS 2, with **the same type
identity** (the RIHS01 type hash): a ``sensor_msgs/msg/LaserScan`` is the same type on both
sides. The types of an interface package are generated once, when it is built, under their
ROS names. Your own interface packages work the same way, and keep their ``rosidl``
generation for the ROS 2 side.

Everything a node has
=====================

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
     - ``--ros-args -p name:=value``, ``-r __ns:=/robot1`` and ``-r __node:=name``, as in any node.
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

What CROM brings to a ROS 2 system
==================================

- **A component model for the parts that must be predictable**: cycles at a fixed rate, a
  consistent picture of the inputs per cycle, freshness contracts, deadlines, real-time
  priorities, life cycles that are enforced. See :doc:`../critical/index`.
- **Shared-memory transport between local components**, with reads of large messages in
  place, and a writer that never waits for its readers.
- **Tools that show the real schedule**: ``crom ps``, ``crom top``, ``crom why`` and
  ``crom trace`` read rates, ages, lateness and traces from shared memory. They see the
  ROS 2 nodes of the graph too.
- **Rust, C++, Python and Ada** with the same model, and a C interface for any other
  language.

Adopting CROM, one component at a time
======================================

Nothing has to change at once. Keep your ROS 2 nodes, launch files, tools and visualisations;
write in CROM the components where timing, isolation or predictability matter — a controller,
a safety monitor, a sensor pipeline — and they join the graph like any node.

That is how EasyNav was moved to CROM: the same algorithms, plugins and parameters, its
components now running in CROM sequences, while RViz, the ROS 2 command line, Gazebo and
its own terminal UI keep working with it. See :doc:`../book/ch15_easynav`.
