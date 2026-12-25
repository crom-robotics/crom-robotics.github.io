:nosearch:

1. Getting ready
################

CROM lives in a ROS 2 workspace, next to the examples of this book. If you followed
:doc:`../getting_started/index`, you have it already; if not:

.. code-block:: console

   $ mkdir -p crom_ws/src && cd crom_ws
   $ git clone https://github.com/crom-robotics/CROM.git src/CROM
   $ git clone https://github.com/crom-robotics/crom_examples.git src/crom_examples
   $ rosdep install --from-paths src --ignore-src -y
   $ colcon build --symlink-install
   $ source install/setup.bash

What you got
============

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Package
     - What it is
   * - ``crom``
     - The core, written in Rust; the ``cromd`` daemon; the ``crom`` command.
   * - ``crom_cpp``, ``crom_py``, ``crom_ada``, ``crom_ts``
     - The APIs for C++, Python, Ada and TypeScript, on top of the C interface of the core.
       The Rust API is the ``crom`` crate itself.
   * - ``crom_idl``, ``crom_interfaces``
     - The message types of ROS 2 interface packages, generated once for every language.
   * - ``crom_examples``
     - The programs of this book, each in several languages: :ex:`talker` is Rust,
       :ex:`talker_cpp` C++, :ex:`talker_py` Python, :ex:`talker_ada` Ada, :ex:`talker_ts`
       TypeScript (the Ada ones are built only where there is an Ada compiler, the
       TypeScript ones only where Node is found).

Three words
===========

A **component** is a participant with a name: what ROS 2 calls a node. It connects to
**topics** to read or write them. The components of a machine that share a **domain**
(``ROS_DOMAIN_ID``, 0 by default) exchange data through shared memory, and the **daemon**,
``cromd``, connects them with the rest of the ROS 2 world.

The pieces, and what each one does
==================================

Four things work together when a CROM system runs. It helps to know from the start which
one does what, because most questions ("why does ROS 2 not see my component?", "what
happens if this process dies?") are answered by it.

.. list-table::
   :header-rows: 1
   :widths: 16 20 34 30

   * - Piece
     - What it is
     - What it does
     - What it does not do
   * - The **core**
     - A library, written in Rust, that is part of your program
     - Everything a component does: its topics, its cycles and their contracts, its life
       cycle, its parameters, its traces. C++, Python, Ada and TypeScript reach it
       through one C interface, so a component behaves the same in all of them
     - It is not a process. Nothing has to be running for a component to start
   * - **Shared memory**
     - The memory where the topics of a domain live
     - It holds the values. Each writer owns the memory of what it writes; readers open it
       read-only. It is private to your user
     - It does not leave the machine
   * - The **daemon**, ``cromd``
     - One process per domain
     - It makes the components nodes of the ROS 2 graph, carries data to and from ROS 2
       nodes and other machines, and cleans up after a component that dies
     - It is not in the path of the data between the components of a machine: they never
       ask it for anything to read or write a topic
   * - The **router**
     - The Zenoh router of ROS 2 (``rmw_zenohd``)
     - It is where ``cromd`` meets the ROS 2 nodes that use ``rmw_zenoh``
     - It is not part of CROM, and components never talk to it: only ``cromd`` opens
       network connections

And one more that is not part of the system, but looks at it: the ``crom`` command. It
reads the shared memory of the domain without connecting to any topic, so looking at a
system does not change it.

**The core is where things happen.** When a talker sets a value, the core encodes the
message straight into shared memory. When a listener gets it, the core reads it from
there. No other process takes part. That is why two components exchange data at the same
speed with or without a daemon, and why a daemon that stops does not stop a robot.

**Shared memory belongs to a domain and to a user.** The domain of your user has a
directory of its own, ``/dev/shm/crom-<uid>-<domain>`` (``CROM_SHM_DIR`` changes it), and
no other user of the machine can read or write a topic in it. Two domains on one machine
do not see each other. There is nothing to configure.

**The daemon is the door to the outside.** The first component of a domain starts
``cromd`` if it is not running, and there is never more than one per domain. A daemon
started that way leaves by itself when the domain has had no components, and the ``crom``
tools have not looked through it, for a while. It
sends a topic to the network only while somebody outside subscribes to it, so what stays
between your components costs nothing outside.

**The router belongs to ROS 2.** ROS 2 nodes that use ``rmw_zenoh`` find each other
through a Zenoh router, and ``cromd`` connects to the same one. It looks for it at
``tcp/localhost:7447`` (``CROM_ZENOH_ROUTER`` changes it) and connects as soon as it is
there, in whatever order things start. You only need it to work with ROS 2 nodes or with
other machines:

.. code-block:: console

   $ export RMW_IMPLEMENTATION=rmw_zenoh_cpp
   $ ros2 run rmw_zenoh_cpp rmw_zenohd

The variable goes in every terminal where a ROS 2 node or a ``ros2`` command runs.
Chapter 14 is about working with ROS 2.

Without the daemon
==================

Because the daemon is not in the path of the data, a system without it still works. It is
only alone:

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - What
     - Without ``cromd``
   * - Topics between components of this machine
     - They work as before
   * - Services between components of this machine
     - They work as before
   * - Cycles, contracts, deadlines, life cycle
     - They work as before: they are in the core
   * - ``crom ps``, ``crom top``, ``crom graph``, ``crom why``
     - They work for this machine, and say that no daemon runs
   * - ROS 2 nodes and tools (``ros2 node list``, RViz)
     - They do not see the components, and no data crosses
   * - Components on other machines
     - Not reached
   * - A component that dies (``kill -9``)
     - Nobody removes what it left: ``crom ps`` shows it as ``dead`` until a daemon cleans
       up. Its readers still find out that its writer is gone

You do not have to do anything for the usual case: the daemon starts and leaves by itself.
A deployed robot does it the other way: ``CROM_AUTOSTART=0`` stops components from starting
it, and the system starts ``cromd`` as a service (chapter 16). A daemon you start yourself
does not leave by itself.

``crom daemon`` says which daemon serves the domain, who started it and whether it reaches
the router:

.. code-block:: console

   $ crom daemon
   cromd of domain 0: pid 3184875, started on demand: it leaves once the domain has had no component, and the crom tools have not looked through it, for a while
     reaches the router (tcp/localhost:7447), security off

``crom daemon stop`` asks it to leave in order, and ``crom daemon restart`` stops it and
starts another. Try it at the end of the next chapter, with a talker and a listener
running: they keep talking.

One more terminal
=================

Start something to look at — a talker, which publishes on ``/chatter`` once per second:

.. code-block:: console

   $ ros2 run crom_examples talker

and keep another terminal for watching:

.. code-block:: console

   $ crom ps
   COMPONENT  WHERE  PID     STATE  IN  OUT  SRV  RETRY  CYCLE
   /talker    local  612034  alive  0   1    -    0      -

It lists the components and the ROS 2 nodes of the domain, their state and what their
cycles are doing. Run it whenever a chapter starts something.

**What you learned:** the workspace and its packages; components, topics and domains; the
four pieces (the core in your program, shared memory, the daemon ``cromd`` and the Zenoh
router of ROS 2) and what each does; what still works without the daemon.

.. container:: crom-dark-nav

   :doc:`The Dark Book <index>` · :doc:`Next → <ch02_topics>`
