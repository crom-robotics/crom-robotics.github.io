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

   An extension of ROS 2 for robots that cannot fail. Give the loops of the nodes you
   already have a fixed rate, a deadline and real time, and see what they really do. Keep
   every node, tool and package you use.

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

   Start inside your ``rclcpp`` or ``rclpy`` node: CROM runs its control loop on a
   schedule, watches its deadline and shows it in ``crom ps``, and the node stays a node.
   When a part needs more, write it as a CROM component. It **is** a ROS 2 node too:
   ``ros2 topic echo``, ``ros2 param set``, ``ros2 lifecycle``, ``ros2 bag``, RViz and
   ``tf2`` work on it.

.. grid:: 1 1 2 3
   :gutter: 2
   :padding: 0
   :class-row: surface

   .. grid-item-card:: :octicon:`git-merge` In the nodes you have
      :link: ros2/index
      :link-type: doc

      A loop of your ROS 2 node, run by CROM at a fixed rate without drift, with its
      deadline watched. The same messages, the same graph, the same tools. Nothing to
      throw away.

   .. grid-item-card:: :octicon:`zap` Real time, measured
      :link: book/ch07_real_time
      :link-type: doc

      Priorities derived from deadlines, memory locked, cycles counted when late or
      skipped, and every step traced in shared memory without a system call.

   .. grid-item-card:: :octicon:`clock` Cycles with a contract
      :link: critical/index
      :link-type: doc

      A component steps on a picture of its inputs that cannot change mid-step, and never
      on data older than it said it accepts. A crashed component is cleaned up, and nobody
      else waits for it.

   .. grid-item-card:: :octicon:`shield-check` Checked before it starts
      :link: book/ch14_system
      :link-type: doc

      ``crom check`` asks every program what it declares and says whether they fit: writers,
      types, freshness, and real-time loops that meet their deadlines. Modes say what the
      system does when a part fails.

   .. grid-item-card:: :octicon:`book` The Book of CROM
      :link: book/index
      :link-type: doc

      From the ROS 2 node you already have to a system checked before it starts: a
      step-by-step guide with runnable examples in C++ and Python, and then in Rust and
      Ada too.

   .. grid-item-card:: :octicon:`telescope` See what really happens
      :link: book/ch08_watching
      :link-type: doc

      ``crom ps``, ``crom top``, ``crom why`` and ``crom trace`` read the system from shared
      memory: rates, ages, lateness and who holds what, without disturbing it. A black box
      keeps what happened before a failure.

A navigation stack on CROM
--------------------------

`EasyNav <https://github.com/crom-robotics/EasyNavigation/tree/crom>`_, a complete
navigation system (costmaps, AMCL localization, A* planning and MPC control), runs on
CROM as seven components in three loops (a real-time one, a normal one and a slow one),
with each plugin at its own rate. It drives a simulated Kobuki through a house while
``crom ps`` shows the schedule it really keeps, and RViz, the ROS 2 tools and its terminal
UI see it as they always did. It closes the last chapter of
:doc:`the Book <book/ch14_system>`.

.. note::

   CROM is in its first steps: interfaces will still change, and it is not ready for
   production yet. It targets ROS 2 Rolling on Linux, with APIs in Rust, C++, Python, Ada
   and TypeScript.

.. toctree::
   :hidden:

   getting_started/index
   critical/index
   ros2/index
   book/index
   api/index
   developer/index
   about/index
