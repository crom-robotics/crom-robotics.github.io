:layout: landing

CROM
####

.. container:: crom-hero

   .. image:: /images/crom_logo.png
      :alt: CROM - Critical Robotics Open Middleware
      :class: light-only

   .. image:: /images/crom_logo_dark.png
      :alt: CROM - Critical Robotics Open Middleware
      :class: dark-only

.. rst-class:: lead

   Components for robots that cannot fail: real-time cycles, contracts that are checked
   and a behaviour you can predict — and still nodes of the ROS 2 graph, talking with every
   node, tool and package you already use.

.. container:: buttons

   `Get started <getting_started/index.html>`_
   `Read the Book <book/index.html>`_
   `GitHub <https://github.com/crom-robotics/CROM>`_

.. container:: crom-mascot

   .. image:: /images/crom_mascot.png
      :alt: Crom, the otter of CROM, on its throne of stone

ROS 2 gave robotics a common language: messages, tools, simulators and thousands of
packages that work together. CROM is built on that language. It adds what a robot needs
when a late cycle, a stale reading or a crashed process is not an inconvenience but a
failure: **time made explicit and checked, data that is fresh or not used, and processes
that cannot harm each other**.

.. container:: crom-claim

   A CROM component **is** a ROS 2 node. ``ros2 topic echo``, ``ros2 param set``,
   ``ros2 lifecycle``, ``ros2 bag``, RViz and ``tf2`` work on it, and it exchanges data with
   any node — you add CROM where it matters, and keep everything else.

.. grid:: 1 1 2 3
   :gutter: 2
   :padding: 0
   :class-row: surface

   .. grid-item-card:: :octicon:`clock` Cycles with a contract
      :link: critical/index
      :link-type: doc

      A component hands its loop to CROM: steps at a fixed rate without drift, on a
      picture of their inputs that cannot change mid-step, and never on data older than
      the component said it accepts.

   .. grid-item-card:: :octicon:`zap` Real time, measured
      :link: book/ch07_real_time
      :link-type: doc

      Priorities derived from deadlines, memory locked, cycles counted when late or
      skipped, and every step traced in shared memory at no cost.

   .. grid-item-card:: :octicon:`shield-check` Isolation
      :link: critical/index
      :link-type: doc

      Each writer owns its memory and readers map it read-only. A crashed component is
      cleaned up; nobody else waits for it or reads garbage from it.

   .. grid-item-card:: :octicon:`git-merge` Part of ROS 2
      :link: ros2/index
      :link-type: doc

      The same messages and type identity, the ROS 2 command line, parameters files,
      namespaces, recordings and TF. Your nodes and CROM components share one graph.

   .. grid-item-card:: :octicon:`book` The Book of CROM
      :link: book/index
      :link-type: doc

      From the ROS 2 node you already have to a system checked before it starts: a
      step-by-step guide with runnable examples in C++, Python, Rust and Ada.

   .. grid-item-card:: :octicon:`telescope` See what really happens
      :link: book/ch08_watching
      :link-type: doc

      ``crom ps``, ``crom top``, ``crom why`` and ``crom trace`` read the system from shared
      memory: rates, ages, lateness and who holds what, without disturbing it.

A navigation stack on CROM
--------------------------

`EasyNav <https://github.com/crom-robotics/EasyNavigation/tree/crom>`_, a complete
navigation system (costmaps, AMCL localization, A* planning and MPC control), runs on
CROM as seven components in three loops — a real-time one, a normal one and a slow one —
with each plugin at its own rate. It drives a simulated Kobuki through a house while ``crom ps``
shows the schedule it really keeps, and RViz, the ROS 2 tools and its terminal UI see it
as they always did. It is the proof that CROM is meant for real robots, and it closes the last
chapter of :doc:`the Book <book/ch14_system>`.

.. note::

   CROM is in its first steps: interfaces will still change, and it is not ready for
   production yet. It targets ROS 2 Rolling on Linux.

.. toctree::
   :hidden:

   getting_started/index
   critical/index
   ros2/index
   book/index
   api/index
   developer/index
   about/index
