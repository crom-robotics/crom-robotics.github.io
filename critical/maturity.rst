Maturity of each feature
########################

What each language offers today, read from the code of each binding and from the status of
each part in the :repo:`design <CROM/blob/main/docs/design.md>`.

- **stable**: implemented in the core, offered by the binding, and exercised by its tests;
- **experimental**: offered, but partly, or with tests that do not yet exercise its behaviour
  in that language;
- **not available**: not offered in that language (*by design* where it never will be).

Every language goes through the same core: a feature behaves the same wherever it is offered.
CROM as a whole is before 1.0, and its interfaces may still change.

Per language
============

.. list-table::
   :header-rows: 1
   :widths: 28 12 12 12 12 12 12

   * - Feature
     - Rust
     - C
     - C++
     - Python
     - Ada
     - TypeScript
   * - Topics: latest value, history
     - stable
     - stable
     - stable
     - stable
     - stable
     - stable
   * - Large messages read in place (views)
     - stable
     - stable
     - stable
     - stable
     - not available
     - not available
   * - Fixed memory, declared capacity
     - stable
     - stable
     - stable
     - stable
     - stable
     - stable
   * - Freshness (``max_age``, ``on_stale``)
     - stable
     - stable
     - stable
     - stable
     - stable
     - stable
   * - Messages that expire (``valid_for``)
     - stable
     - stable
     - stable
     - stable
     - stable
     - stable
   * - Checked messages (``integrity``) on topics
     - stable
     - stable
     - stable
     - stable
     - stable
     - stable
   * - Values accepted whole; refusals and invalid times counted (``refused()``, ``invalid_times()``)
     - stable
     - stable
     - stable
     - stable
     - stable
     - stable
   * - Losses told (``SampleInfo.lost``, ``lost()``; lost requests told to their client)
     - stable
     - stable
     - stable
     - stable
     - stable
     - stable
   * - Services and actions without callbacks
     - stable
     - stable
     - stable
     - stable
     - stable
     - stable
   * - Parameters with a type and limits
     - stable
     - stable
     - stable
     - stable
     - stable
     - stable
   * - Life cycle
     - stable
     - stable
     - stable
     - stable
     - stable
     - stable
   * - Groups with one life cycle
     - stable
     - stable
     - stable
     - stable
     - stable
     - stable (no ``followWith``, by design)
   * - Cycles: period, deadline, ``on_miss``
     - stable
     - stable
     - stable
     - stable
     - stable
     - stable
   * - ``on_stuck``, ``on_daemon_lost``
     - stable
     - stable
     - stable
     - stable
     - stable
     - experimental (tests of its arguments only)
   * - A component that says how it runs (``step()`` and ``schedule``)
     - stable
     - stable
     - stable
     - stable
     - stable
     - stable
   * - Several activities in one program
     - stable
     - stable
     - stable
     - stable
     - stable
     - experimental (named runs)
   * - Components in a declared order (chains)
     - stable
     - stable
     - stable
     - stable
     - stable
     - not available
   * - Activation by new data
     - stable
     - stable
     - stable
     - stable
     - stable
     - experimental (on an activity only)
   * - Real time (priority, locked memory, processor)
     - stable
     - stable
     - stable
     - not available (by design)
     - stable
     - not available (by design)
   * - ``Shared`` and ``Mailbox``
     - stable
     - stable
     - stable
     - stable
     - stable
     - not available (by design)
   * - ``Guarded`` with ``max_hold``
     - stable
     - stable
     - stable
     - not available (by design)
     - stable
     - not available (by design)
   * - ``Guarded`` poisoned after a panic, and ``recover``
     - stable
     - stable
     - stable
     - not available (by design)
     - stable
     - not available (by design)
   * - Allocations watched in real-time steps (``on_alloc``)
     - stable
     - stable
     - stable
     - not available
     - experimental (no test of its behaviour)
     - not available
   * - Activities inside an ``rclcpp`` or ``rclpy`` program
     - not available
     - not available
     - stable
     - stable
     - not available
     - not available
   * - TF
     - stable
     - stable
     - stable
     - stable
     - stable
     - experimental (no cache or extrapolation settings)
   * - TF as ``tf2``: values of ``geometry_msgs`` moved, ``lookup_velocity``, operators, a view per cycle
     - stable
     - stable (the math on structs; no stamped messages)
     - stable
     - stable
     - stable (``"*"`` and a generic ``Move``)
     - stable (``mul`` and ``transform(type, value)``: no operators)
   * - Logging to ``/rosout``
     - stable
     - stable
     - stable
     - stable
     - stable
     - experimental (level from ``CROM_LOG_LEVEL`` only)
   * - Clock of the domain
     - stable
     - stable
     - stable
     - stable
     - stable
     - stable
   * - Driving a lockstep from a program
     - stable
     - not available
     - not available
     - not available
     - not available
     - not available
   * - Watching other components and topics
     - stable
     - stable
     - stable
     - stable
     - stable
     - stable
   * - Asking for a mode of the system
     - stable
     - stable
     - stable
     - stable
     - stable
     - stable
   * - Spans in the trace
     - stable
     - stable
     - stable
     - stable
     - stable
     - stable

Logging allocates in every language: keep it out of real-time steps. Python and Ada copy
strings and sequences when they read a message.

The same in every language
==========================

These are done by the core, the daemon or the ``crom`` command, whatever the language of the
components.

.. list-table::
   :header-rows: 1
   :widths: 34 16 50

   * - Feature
     - Maturity
     - What is not there yet
   * - ``crom check`` (self-description of every program as its execution contract, the
       analysis with a verdict per property)
     - stable
     - Hold times of guarded state in ``--live``; holds per step are carried but nothing
       declares them yet
   * - Modes of the system, supervised restart
     - stable
     - A mode change coordinated across machines; a service for ROS 2 nodes to change the
       mode
   * - Checked messages on services and actions
     - not available
     - Designed (22.8, stage 2), not scheduled
   * - Faults on purpose (``crom fault``)
     - stable
     - Injecting on another machine
   * - Black box
     - stable
     - The data of the topics (a recording keeps them)
   * - A sealed system (``closed: true``)
     - stable
     -
   * - ``crom deploy`` (a transaction with a journal on the robot), signed releases of the
       whole tree, ``crom doctor``
     - experimental
     - Tested with a simulated robot and one real robot; a robot with two computers is
       pending; one machine at a time, not a transaction across machines; the packages of
       the environment are recorded by digest, not signed
   * - Secured network, ``access:``
     - stable
     - Access per topic between machines; separate authorities for TLS and releases
   * - Crom Manager
     - experimental
     - The pages of usage are being built (design 19.15)
   * - Topics from DDS (``crom_dds_bridge``)
     - stable
     - Only topics pass
   * - Real time measured on a robot
     - not available
     - Measured on a laptop with ``PREEMPT_RT``; the measurement on a robot is pending

What each guarantee holds under: :doc:`guarantees`.
