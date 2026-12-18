Get started
###########

From a clone to CROM components that talk to each other and to ROS 2 nodes, in a few
minutes. Then the :doc:`Book <../book/index>` takes it from there.

Requirements
============

- Linux.
- ROS 2 Rolling, with ``rosdep`` and ``colcon``.
- An Ada compiler (``gnat`` and ``gprbuild``) only if you want the Ada examples.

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
   inside the CROM repository, ``pixi run test`` builds it and runs its tests.

Two components
==============

In two terminals:

.. code-block:: console

   $ ros2 run crom_examples talker

.. code-block:: console

   $ ros2 run crom_examples listener

The listener prints what the talker publishes, through shared memory: the data never
touches the network. ``talker_cpp``, ``talker_py`` and ``talker_ada`` are the same program in
C++, Python and Ada (and so are the listeners): any of them talks to any other.

The first component also started ``cromd``, the CROM daemon. Nothing is launched for it:
it connects the components with the ROS 2 graph and cleans up after the ones that die, and
it leaves by itself when the domain has had no components for a while.

Join the ROS 2 graph
====================

CROM talks to ROS 2 nodes that use ``rmw_zenoh``. Start the Zenoh router ROS 2 uses:

.. code-block:: console

   $ ros2 run rmw_zenoh_cpp rmw_zenohd

That is all. With ``RMW_IMPLEMENTATION=rmw_zenoh_cpp`` in your ROS 2 terminals, the CROM
components are nodes for every tool:

.. code-block:: console

   $ ros2 node list
   $ ros2 topic list -t
   $ ros2 topic info /chatter -v
   $ ros2 topic echo /chatter

Mix CROM and ROS 2
==================

With the CROM talker still running, start a ROS 2 listener — it hears it:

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

``ps``, ``top``, ``graph`` and ``why`` read the shared memory of the machine. They subscribe
to nothing: looking does not change what you look at.

Break things
============

- Kill the CROM talker with ``kill -9`` and run ``crom ps`` and ``ros2 node list``: it is gone
  from both within a fraction of a second, and the listeners keep running.
- Kill ``cromd``: the CROM components keep talking to each other, and ``crom ps`` says that
  ROS 2 no longer sees them. Start it again (``ros2 run crom cromd``) and they are back on
  the graph.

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

      Why CROM exists, and what it guarantees.

   .. grid-item-card:: :octicon:`git-merge` CROM and ROS 2
      :link: ../ros2/index
      :link-type: doc

      How CROM and ROS 2 work together.

   .. grid-item-card:: :octicon:`code` API
      :link: ../api/index
      :link-type: doc

      The reference of every language.
