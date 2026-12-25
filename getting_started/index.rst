Get started
###########

From a clone to programs that use CROM and talk to ROS 2 nodes, in a few minutes: two
components, the tools to look at them, a loop with a contract, and a ROS 2 node with a
CROM loop inside. Then the :doc:`Book <../book/index>` takes it from there.

Requirements
============

- Linux.
- ROS 2 Rolling, Lyrical or Jazzy, with ``rosdep`` and ``colcon``.
- An Ada compiler (``gnat`` and ``gprbuild``) only if you want the Ada examples.
- Node (``nodejs``) only if you want the TypeScript examples.

Ada and TypeScript are optional: without their tools those parts are skipped and the rest
of the workspace builds as before.

Build
=====

CROM and its examples live in two repositories. Clone both into a workspace:

.. code-block:: console

   $ mkdir -p crom_ws/src && cd crom_ws
   $ git clone https://github.com/crom-robotics/CROM.git src/CROM
   $ git clone https://github.com/crom-robotics/crom_examples.git src/crom_examples
   $ rosdep install --from-paths src --ignore-src -y
   $ colcon build --symlink-install
   $ source install/setup.bash

``rosdep`` brings what is missing: the Rust toolchain for the core, ``rmw_zenoh_cpp`` and the
ROS 2 demo nodes the examples talk to. Source ``install/setup.bash`` in every terminal below.

.. tip::

   `Pixi <https://pixi.sh>`_ works too for the core, with ROS 2 Rolling from RoboStack:
   inside the CROM repository, ``pixi run test`` builds it and runs its tests, and
   ``pixi shell -e pkg`` opens a shell with ROS 2 Rolling and the CROM packages installed,
   without the examples.

Two components
==============

In two terminals:

.. code-block:: console

   $ ros2 run crom_examples talker

.. code-block:: console

   $ ros2 run crom_examples listener

The listener prints what the talker publishes, through shared memory: the data never
touches the network. These two are written in Rust. :ex:`talker_cpp`, :ex:`talker_py`,
:ex:`talker_ada` and :ex:`talker_ts` are the same program in C++, Python, Ada and TypeScript
(and so are the listeners): any of them talks to any other.

The first component also started ``cromd``, the CROM daemon. Nothing is launched for it:
it connects the components with the ROS 2 graph and cleans up after the ones that die, and
it leaves by itself once the domain has had no component, and the tools of ``crom`` have
not looked through it, for a while.

A topic holds **its latest value**, not a queue: a listener that looks less often than the
talker writes sees the newest message, not a backlog. That is what state needs (a scan, a
velocity command). For events where every message counts, an output keeps its last ones
and a reader drains them.

Join the ROS 2 graph
====================

CROM talks to ROS 2 nodes that use ``rmw_zenoh``. In every terminal where a ROS 2 node or a
``ros2`` command runs, choose it first:

.. code-block:: console

   $ export RMW_IMPLEMENTATION=rmw_zenoh_cpp
   $ ros2 daemon stop    # once, if a ros2 daemon was started with another RMW

Then start the Zenoh router ROS 2 uses:

.. code-block:: console

   $ ros2 run rmw_zenoh_cpp rmw_zenohd

That is all: ``cromd`` is already running, and it connects to the router as soon as it is
there. Now the CROM components are nodes for every tool:

.. code-block:: console

   $ ros2 node list
   $ ros2 topic list -t
   $ ros2 topic info /chatter -v
   $ ros2 topic echo /chatter

Everything uses domain 0 unless ``ROS_DOMAIN_ID`` says otherwise. Set it the same in every
terminal.

Mix CROM and ROS 2
==================

With the CROM talker still running, start a ROS 2 listener. It hears it:

.. code-block:: console

   $ ros2 run demo_nodes_cpp listener

And the other way round: a ROS 2 talker is heard by the CROM listener. With both talkers
running, ``/chatter`` has two writers, and both listeners hear both.

.. code-block:: console

   $ ros2 run demo_nodes_cpp talker

Look at the system
==================

.. code-block:: console

   $ crom ps              # components and nodes: where they run, their state, inputs and outputs
   $ crom top             # live view of the topics: writers, readers, rate, age, size, lag
   $ crom graph           # who is really connected to whom, and through what
   $ crom why /chatter    # what is going on with a topic
   $ crom topic echo /chatter
   $ crom topic hz /chatter

``ps``, ``top``, ``graph`` and ``why`` read the shared memory of the machine. They subscribe
to nothing: looking does not change what you look at. They list the ROS 2 nodes too, with
less detail.

To see all of it at once in a browser, run ``crom manager start`` and open the address it
prints (:doc:`../book/manager`); ``crom manager stop`` stops it.

Break things
============

- Kill the CROM talker with ``kill -9`` and run ``crom ps`` and ``ros2 node list``: it is gone
  from both within a fraction of a second, and the listeners keep running.
- Stop ``cromd`` (``crom daemon stop``): the CROM components keep talking to each other, and
  ``crom ps`` says that ROS 2 no longer sees them. Start it again (``ros2 run crom cromd``)
  and they are back on the graph.

A loop with a contract
======================

:ex:`relay` hands its loop to CROM. Twice per second it reads ``/chatter`` and writes what it
heard on ``/relay``, and it declares that it only works on data at most 2.5 s old:

.. code-block:: console

   $ ros2 run crom_examples relay

.. code-block:: console

   $ ros2 run crom_examples talker

While both run, ``crom ps`` shows what the cycles of the relay are doing, without asking
the relay anything:

.. code-block:: console

   $ crom ps
   COMPONENT  WHERE  PID     STATE  IN  OUT  SRV  RETRY  LOST  CYCLE
   /relay     local  872106  alive  1   1    -    0      0     running: 2.0 Hz, 9 steps, 1 held, 0 late, 0 skipped, step 24 us (max 34 us)
   /talker    local  872108  alive  0   1    -    0      0     -

Now stop the talker with Ctrl-C and wait a few seconds. The last value gets older than
2.5 s and the step stops running: the same line says ``held``. The relay is alive and on
schedule, waiting for data that is recent enough. The program has no check for that; the
contract on the input does it.

To see a loop that does not keep its rate, give the relay some pretended work per step, in
milliseconds. With 700 ms of work on a period of 500 ms every cycle ends late, and some
never start:

.. code-block:: console

   $ ros2 run crom_examples relay 700

.. code-block:: text

   /relay     local  872240  alive  1   1    -    0      0     running: 2.0 Hz, 8 steps, 0 held, 8 late, 3 skipped, step 700.2 ms (max 700.2 ms)

Every step is traced too, without writing anything for it:

.. code-block:: console

   $ crom trace stats
   $ crom trace gantt --seconds 2

:ex:`relay_cpp`, :ex:`relay_py`, :ex:`relay_ada` and :ex:`relay_ts` are the same program in the other
languages. In C++ and Python it is a class: its constructor connects its ports and declares
how it runs (``schedule``: twice per second, on a picture of ``/chatter``), and its
``step`` is what runs each time:

.. example:: relay
   :languages: cpp python

Inside a ROS 2 node
===================

A ROS 2 node does not have to become a component to use CROM. :ex:`ros2_with_crom` is an
``rclcpp`` node, with its subscription to ``/cmd_vel``, its publisher on
``/motor/velocity`` and its parameter ``max_accel``. In the same program a CROM activity
drives a simulated motor at 500 Hz, in real time where the system allows it, with a
deadline, and brakes by itself when the last order is older than 0.2 s. The executor of
``rclcpp`` is spun by another activity.

With the router running and ``RMW_IMPLEMENTATION=rmw_zenoh_cpp``, in three terminals:

.. code-block:: console

   $ ros2 run crom_examples ros2_with_crom

.. code-block:: console

   $ ros2 topic pub -r 20 /cmd_vel geometry_msgs/msg/TwistStamped "{twist: {linear: {x: 0.5}}}"

.. code-block:: console

   $ ros2 topic echo /motor/velocity --field twist.linear.x

The motor ramps to 0.5 m/s, and brakes to 0 when the publisher stops. ``crom ps`` shows
the program with its three activities, the rate of each and how late the control loop
ever started. ROS 2 sees only the node ``motor_bridge``. Ctrl-C stops the activities in
order and says how many control steps missed their deadline.

This is where the :doc:`Book <../book/index>` starts: the node you already have, with a
loop that CROM keeps on time.

Check a system before it runs
=============================

Any CROM program says what it declares, as YAML, without running. Each cycle is said as its
contract: its period, deadline, real time, processor and budget, and the ports it owns:

.. code-block:: console

   $ CROM_DESCRIBE=1 ros2 run crom_examples relay_cpp
   # What this program declares (crom --crom-describe).
   crom__describe:
     version: 2
     crom: 0.0.1
     program: "relay_cpp"
   /relay:
     crom:
       cycles:
         relay:
           period: 500ms
           deadline: 500ms
           realtime: try
           priority: 53
           cpus: [1]
           budget: 5ms
           owns: ["input /chatter", "output /relay"]
       inputs:
         /chatter:
           type: example_interfaces/msg/String
           hash: RIHS01_5509d866a579951f2fc6c19577c32605ba16f308cae7b498341d79536d4eb06b
           max_age: 2500ms
   ...

``crom.system.yaml`` in ``crom_examples`` puts some of the examples together as one
system, in three languages. ``crom check`` asks each process what it declares (none of
them runs) and says whether they fit together:

.. code-block:: console

   $ crom check --file $(ros2 pkg prefix crom_examples)/share/crom_examples/crom.system.yaml

Each property it analyses (the response of a real-time activity, the latency of a chain)
gets a verdict: ``PASS``, ``FAIL``, or ``UNKNOWN`` with what is missing. By default what
fails or is not proven is advice; what declares rigor (``closed: true`` or ``chains:`` in
the system file, a cycle that requires real time) turns it into errors that stop a deploy. Chapter 14 of
the Book has the whole story.

Notes
=====

- ``cromd`` looks for the router at ``tcp/localhost:7447``. ``CROM_ZENOH_ROUTER`` changes
  it.
- The shared memory of a domain is private to your user.
- ``CROM_AUTOSTART=0`` stops components from starting ``cromd``: run it yourself, for
  example as a service. A ``cromd`` you start does not leave by itself, and there is never
  more than one per domain.
- For real time the system has to allow it: ``ulimit -r`` must be 90 or more and
  ``ulimit -l`` must be ``unlimited``. ``ros2 run crom_examples rt_metronome rt`` tells you.

Where next
==========

.. grid:: 1 1 2 2
   :gutter: 2

   .. grid-item-card:: :octicon:`book` The Book of CROM
      :link: ../book/index
      :link-type: doc

      Step by step, from the ROS 2 node you already have: a loop at a fixed rate,
      deadlines, real time, the tools, the life cycle, and then the CROM component.

   .. grid-item-card:: :octicon:`shield-check` Critical systems and CROM
      :link: ../critical/index
      :link-type: doc

      What CROM guarantees, how, and what happens when a guarantee is broken.

   .. grid-item-card:: :octicon:`git-merge` CROM and ROS 2
      :link: ../ros2/index
      :link-type: doc

      How CROM and ROS 2 work together.

   .. grid-item-card:: :octicon:`code` API
      :link: ../api/index
      :link-type: doc

      The reference of every language, and of the ``crom`` command.
