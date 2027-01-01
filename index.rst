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

   An extension of ROS 2 for robots where timing, fault detection and controlled
   deployment matter. Give the loops of the nodes you already have a fixed rate,
   a deadline and real time, and see what they really do. Keep every node, tool
   and package you use.

.. container:: crom-mascot

   .. image:: /images/crom_mascot.png
      :alt: CROM otter mascot

ROS 2 gave robotics a common language for messages, tools, simulators and
thousands of packages that work together. CROM builds on that language for
robots where a late cycle, a stale reading or a crashed process can cause a
failure. It adds **control loops with explicit timing, input freshness
contracts and memory owned by the writer**. You choose the process boundaries
that contain faults and validate the resulting system on your robot.
:doc:`critical/guarantees` explains the conditions for each property.

.. grid:: 1 1 2 3
   :gutter: 2

   .. grid-item-card:: Build and run
      :link: getting_started/index
      :link-type: doc

      Set up a workspace and run the first examples.

   .. grid-item-card:: The Book of CROM
      :link: book/index
      :link-type: doc

      Replace a ROS 2 timer with an activity, then build, check and deploy a system.

   .. grid-item-card:: API reference
      :link: api/reference
      :link-type: doc

      Look up public functions, types and fields in each language.

.. rst-class:: crom-video-intro

   A `port to CROM <https://github.com/crom-robotics/EasyNavigation/tree/crom>`__ of
   `EasyNav <https://easynavigation.github.io/0.5.0/>`__, deployed on board a
   Unitree Go2 robot.

.. raw:: html

   <div class="crom-video">
     <iframe src="https://www.youtube-nocookie.com/embed/Q_lsL0SBRVs"
             title="A Unitree Go2 navigating on its own with EasyNav on CROM"
             loading="lazy" allowfullscreen
             allow="accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
             referrerpolicy="strict-origin-when-cross-origin"></iframe>
   </div>

What CROM adds to ROS 2
=======================

#. **Determinism and real time.** Request a real-time priority derived from the
   deadline and lock memory in RAM. The local data path can avoid allocations in
   steady state with fixed resources, and CROM can watch for allocations in a
   real-time step. Declare execution order within and across processes, and use
   lockstep replay to reproduce the execution of deterministic components.
   :doc:`Real-time scheduling <book/ch07_real_time>` · :doc:`Replay <book/ch10_time>`.
#. **Fault detection and configured reactions.** Configure what happens when
   deadlines are missed repeatedly, inputs become stale, the daemon is lost or a
   monitored real-time step allocates. The watchdog can report a step that stops
   returning or terminate the process when configured to do so.
   :doc:`Deadlines and watchdogs <book/ch04_deadlines>`.
#. **Checks before startup.** For supported task models, ``crom check`` computes
   response-time bounds per CPU using declared execution budgets, blocking,
   release jitter and context-switch costs. It reports when the available inputs
   cannot establish a bound. ``crom check --live`` adds observations from the
   running system. :doc:`System checks <book/ch14_system>`.
#. **Safety mechanisms and evidence.** The safety analysis traces hazards and
   failures to requirements, implementation and tests. The safety manual gives
   conditions of use and describes how to integrate an independent safety path.
   The evidence targets IEC 61508-3 SIL 2. CROM is currently uncertified.
   :doc:`Safety evidence and scope <critical/index>`.
#. **Runtime visibility and operations.** Use ``crom ps``, ``crom top``,
   ``crom why`` and ``crom trace`` to investigate timing, data freshness and
   contention. A black box preserves recent events for diagnosis. Supervised
   restarts and operating modes define how the system changes after a fault.
   :doc:`Monitoring <book/ch08_watching>`.
#. **Scheduled code with explicit ownership.** Run related work in activities,
   share larger state with the priority-inheriting lock of
   :ref:`Guarded <guarded-state>` and process service requests and action goals
   from a scheduled step. Follow examples in C++, Rust, Python, Ada and
   TypeScript for the mechanisms each binding supports.
   :doc:`The Book of CROM <book/index>` · :doc:`API reference <api/reference>`.
#. **A console and controlled deployments.** Crom Manager shows the graph,
   component health, resource usage and traces of a running robot in a browser.
   ``crom deploy`` takes one description of the system, builds it for the robot's
   processor on your computer or on the robot itself, and installs it as a
   numbered release with its exact environment and one systemd service per
   process. Each release is signed and checked on the robot before it starts. The
   robot keeps the last five good releases, and ``crom deploy rollback`` goes back
   to one of them. The programs of a release do not need to use CROM.
   :doc:`Crom Manager <book/manager>` · :doc:`Deployment <book/deploying>`.

The name
========

.. crom-section:: /_external/CROM/README.md
   :start-after: ## The name
   :until-section: ## License

.. toctree::
   :hidden:

   getting_started/index
   book/index
   api/reference
   developer/index
   critical/index
   about/index
