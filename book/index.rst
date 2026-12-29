The Book of CROM
################

.. container:: crom-book

   .. image:: /images/crom_book.webp
      :alt: The Book of CROM

Start with a ROS 2 timer, deploy the workspace, then build and check a system with
CROM components. Each chapter pairs a first example with advanced uses and
command options. Use the :doc:`API reference <../api/reference>` for signatures
and the generated documentation of each binding.

Find a concept
==============

- **An activity or chain.** :ref:`timer-or-activity` compares a ROS 2 timer and
  a CROM activity. :doc:`ch12_sequences` covers steps that run in order,
  within a process or across processes.
- **Deadlines, budgets and watchdogs.** :doc:`ch04_deadlines` gives the timing
  contract and its reactions. :doc:`ch07_real_time` gives the executor policy,
  setup and rules for a real-time step.
- **Sharing state or moving messages.** :ref:`shared-state` covers latest-value
  exchange and ROS 2 callback examples. :ref:`choose-state-exchange` compares
  Shared, Mailbox and Guarded. :doc:`topics` covers CROM topics between components.
- **Watching or operating a system.** :doc:`ch08_watching` covers traces,
  the black box and fault injection. :doc:`modes` covers modes and supervised
  restarts. :doc:`cli` leads from each command to the chapter that explains it.
- **Installing a workspace on a robot.** :doc:`deploying` explains what is
  deployed and what it needs, deploys EasyNav to a Kobuki step by step, and
  shows how to manage the releases that follow.
- **Securing the network.** :doc:`security` covers certificate setup,
  mutual TLS for ROS 2 and CROM, and permissions for deployed machines.

.. toctree::
   :maxdepth: 1
   :caption: Keep your ROS 2 node

   ch02_getting_ready
   ch03_first_loop
   ch05_border
   ch07_real_time
   ch04_deadlines
   ch08_watching
   deploying
   security

.. toctree::
   :maxdepth: 1
   :caption: Build CROM components

   ch11_component
   parameters
   ch10_time
   topics
   ch12_sequences
   ch13_without_callbacks
   transforms
   ch09_life_cycle

.. toctree::
   :maxdepth: 1
   :caption: Run a system

   modes
   ch14_system
   manager
   cli

.. _crom-seal:

.. container:: crom-by-crom

   .. image:: /images/by_crom.webp
      :alt: Seal of Crom

   *The first echo is yours. The second belongs to the mountain.
   The last is Crom's.*
