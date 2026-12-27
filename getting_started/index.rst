Get started
###########

Build CROM on Linux, run two components and check that a ROS 2 node can
receive their data.

Build the workspace
===================

Use ROS 2 Rolling, Lyrical or Jazzy with ``rosdep`` and ``colcon``. The
commands below use Rolling. Source the matching ROS 2 setup file if you use
another distribution.

.. code-block:: console

   $ source /opt/ros/rolling/setup.bash
   $ mkdir -p ~/crom_ws/src && cd ~/crom_ws
   $ git clone https://github.com/crom-robotics/CROM.git src/CROM
   $ git clone https://github.com/crom-robotics/crom_examples.git src/crom_examples
   $ rosdep install --from-paths src --ignore-src -y
   $ colcon build --symlink-install

Ada examples require GNAT and GPRbuild. TypeScript examples require Node.
For the dependencies of your own package, see :doc:`../book/ch02_getting_ready`.

Run a talker and a listener
===========================

In every terminal, source ``~/crom_ws/install/setup.bash`` after your ROS 2
setup. Start a CROM program in each of two terminals:

.. code-block:: console

   $ ros2 run crom_examples talker

.. code-block:: console

   $ ros2 run crom_examples listener

The listener should print each greeting received on ``/chatter``. Run ``crom ps``
in another terminal to find the two components and their cycle status.

.. _ros2-graph-setup:

Connect a ROS 2 node
====================

Keep the talker running. CROM starts ``cromd`` on demand, and the daemon makes
the CROM components and their endpoints visible in the ROS 2 graph. Use the same
``ROS_DOMAIN_ID`` for CROM, ROS 2 nodes and ``ros2`` commands. Start the Zenoh
router in a terminal with the workspace sourced.

.. code-block:: console

   $ ros2 run rmw_zenoh_cpp rmw_zenohd

Select the Zenoh RMW in every terminal where you run a ROS 2 node or a ``ros2``
command. In one of those terminals, start the standard ROS 2 listener.

.. code-block:: console

   $ export RMW_IMPLEMENTATION=rmw_zenoh_cpp
   $ ros2 run demo_nodes_cpp listener

The ROS 2 listener should print the same greetings. To verify discovery, use
``ros2 node list`` in a terminal with the Zenoh RMW selected.

If a node is missing or no messages arrive
==========================================

- If the CROM listener receives messages and the ROS 2 listener does not,
  check the Zenoh router and the ROS 2 listener's ``RMW_IMPLEMENTATION``. If
  the ROS 2 CLI daemon was started with another RMW, run ``ros2 daemon stop``
  in your development session, then retry ``ros2 node list``.
- If neither listener receives messages, check that the talker is still
  running and all terminals use the same domain and workspace. Run
  ``crom why /chatter`` to see which endpoints CROM sees.

Next, :doc:`replace a ROS 2 timer with an activity <../book/ch03_first_loop>`
or go to the :doc:`Book index <../book/index>`.
