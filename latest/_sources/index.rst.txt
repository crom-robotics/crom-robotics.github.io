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
      types, freshness, and real-time loops that meet their deadlines, with the blocking,
      jitter and switches they pay. Modes say what the system does when a part fails, and
      the evidence for certification is written down and checked.

   .. grid-item-card:: :octicon:`book` The Book of CROM
      :link: book/index
      :link-type: doc

      From the ROS 2 node you already have to a system checked before it starts: a
      step-by-step guide with runnable examples in C++ and Python, and then in Rust, Ada
      and TypeScript too.

   .. grid-item-card:: :octicon:`telescope` See what really happens
      :link: book/ch08_watching
      :link-type: doc

      ``crom ps``, ``crom top``, ``crom why`` and ``crom trace`` read the system from shared
      memory: rates, ages, lateness and who holds what, without disturbing it. A black box
      keeps what happened before a failure. Crom Manager shows it all in a browser, and
      rewires, reconfigures and deploys from there.

CROM and ROS 2, side by side
----------------------------

CROM is not another ROS: it brings to ROS 2 what a robot that cannot fail needs. It speaks
the protocol of ROS 2 over Zenoh, so its components are nodes for ``ros2 topic``, ``ros2
service``, ``ros2 lifecycle``, ``ros2 bag``, RViz and Nav2, and it uses the same ``.msg``,
``.srv`` and ``.action`` types. It lives with ROS 2 nodes in the same system, and even in the
same program.

.. list-table::
   :header-rows: 1
   :widths: 16 42 42

   * -
     - What you have in ROS 2
     - What CROM adds to it
   * - **Running code**
     - Callbacks and executors, to react to whatever arrives.
     - Cycles: a step at its rate, on a picture of its inputs taken when it starts, in an
       order you can declare.
   * - **Moving data**
     - One graph of topics, services and actions, across machines and vendors.
     - Shared memory between the components of a machine, with no allocation and no system
       call, while they stay in that same graph through ``cromd``.
   * - **Time**
     - Timers and QoS profiles.
     - Period, deadline and budget of each step, how fresh each input must be
       (``max_age``), how long each message is good for (``valid_for``), and a declared
       reaction when any of them is not met.

What CROM adds to ROS 2:

#. **Determinism and real time.** Real-time priority derived from the deadline and memory
   locked in RAM; a data path with no allocation and no system call, and a watch on the
   allocations of your own real-time steps; an order of execution declared between
   components, across processes too, and replays repeatable bit by bit.
   :doc:`More <book/ch07_real_time>`.
#. **Faults that are seen, with a declared reaction.** A missed deadline, a stale input, a
   step that does not end, a daemon that is gone or an allocation in real time is counted
   and said, and can deactivate the component, put it in fault or stop it, with no
   watchdog code of yours. :doc:`More <critical/index>`.
#. **Checked before it runs.** ``crom check`` reads the declared system and says whether
   the cycles fit in the processors of each machine: response times with the blocking of
   shared state, the jitter of activations and the cost of switches. ``--live`` compares
   it with what is measured. :doc:`More <book/ch14_system>`.
#. **Functional safety as a goal.** Hazard and failure analysis, requirements traced to the
   code and the tests, confidence in the tools, with IEC 61508-3 SIL 2 as the target of the
   evidence. :doc:`More <critical/index>`.
#. **Tools that see more.** ``crom ps``, ``top``, ``why`` and ``trace`` read shared memory
   without disturbing anyone: lateness, waits for locks, who blocked whom, a trace of every
   step. Also a black box, supervised restart, modes of the system and deployment to the
   robot with ``crom deploy``. :doc:`More <book/ch08_watching>`.
#. **Simpler for the same.** No executors, callback groups or mutexes between callbacks;
   state shared between activities with priority inheritance (``Guarded``); services and
   actions without callbacks; five languages with one meaning: Rust, C++, Python, Ada and
   TypeScript. :doc:`More <api/index>`.

What it does not cover: from DDS only topics pass (through ``crom_dds_bridge``), and Python
and TypeScript are never real time.

.. container:: crom-claim

   Keep ROS 2 for its whole ecosystem. Use CROM in the components where it matters when the
   code runs and how long it takes: control, real-time perception, safety. There you get
   behaviour that is predictable, checked before it runs and watched while it runs, and the
   component is still a ROS 2 node for the rest of the system.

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
   production yet. It targets ROS 2 Rolling, Lyrical and Jazzy on Linux, with APIs in Rust,
   C++, Python, Ada and TypeScript.

.. toctree::
   :hidden:

   getting_started/index
   critical/index
   ros2/index
   book/index
   api/index
   developer/index
   about/index
