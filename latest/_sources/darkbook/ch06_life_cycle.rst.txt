:nosearch:

6. Life cycles: start, stop, and stop together
##############################################

A component that drives a motor should not drive it before it is configured, nor after it
was told to stop. CROM gives every component that hands its loop to it the **life cycle of
a ROS 2 managed node**: *unconfigured*, *inactive*, *active*, *finalized*. Its step only
runs while it is **active** — and that is enforced by CROM, not left to the component.
A component that says nothing is active from its first cycle, so the examples so far never
had to think about it.

A heater, driven from outside
=============================

.. example:: heater

The heater starts **unconfigured** and does nothing until it is told:

.. code-block:: console

   $ ros2 run crom_examples heater
   $ crom lifecycle list
   $ crom lifecycle set /heater configure
   $ crom lifecycle set /heater activate
   $ crom lifecycle set /heater deactivate
   $ crom lifecycle set /heater cleanup      # refused while it is still hot
   $ crom lifecycle set /heater shutdown

Its code for each transition can **refuse** it: the heater will not be cleaned up while it
is hot, and stays inactive. A transition that does not start from the current state is
refused by CROM itself. And because the heater is a managed node for ROS 2 too,
``ros2 lifecycle set /heater activate`` and the lifecycle managers of ROS 2 drive it the
same way (with ``cromd`` and the Zenoh router running, as in every exchange with ROS 2).
``crom lifecycle set`` also works on a component with no code for its transitions.

Transitions are attended between cycles, never inside a step: the code of a transition never
runs at the same time as the step of its component.

Refusing is a decision; **failing** is a fault. Returning ``false`` (an error, in Rust)
refuses a transition, and the component stays where it was. An exception in the code of a transition (a panic in
Rust) is not a refusal: the transition is refused and undone in the same way, and the run
**ends with that error** — instead of waiting for ever, unconfigured, for a transition that
will never be accepted. The exception leaves ``run`` as it was thrown.

Several components, one life
============================

A robot is configured, activated and stopped **as one**. Components can form a **group**:
one leads, the others follow it, each with its own code for the transitions.

.. example:: group

- **Going up** (configure, activate): the leader first, then the followers in the order they
  followed. **All or none**: if one refuses, those that already went are taken back, in
  reverse order, the leader included, and nobody changes state.
- **Going down** (deactivate, cleanup, shutdown): the group first stops starting steps and
  **waits for the steps in progress, in every thread**. Then the followers go down in reverse
  order and the leader last — and the group goes down **whoever refuses**: stopping cannot
  depend on one member agreeing. The refusal is said.

In this example the arm is not calibrated, so it refuses to be activated the first time.
Watch the base being taken back:

.. code-block:: console

   $ ros2 run crom_examples group
   robot: configure
   base: configure
   arm: configure
   Waiting to be activated: crom lifecycle set /robot activate
   robot: activate
   base: activate
   arm: activate
   arm: not calibrated yet: refused (calibrated now)
   base: deactivate
   robot: deactivate

The group stays inactive. Ask again — the arm is calibrated now — and it works. Then shut it
down and see the order reversed:

.. code-block:: console

   $ crom lifecycle set /robot activate
   $ crom lifecycle set /robot shutdown

The life cycle belongs to the leader: ``crom lifecycle set /arm activate`` is refused.

By hand
=======

A program without cycles, or a test, can make a transition by hand (``transition``;
``transition_with`` in Rust, to give code for it), with the code of the leader and of its
followers, exactly as the cycles would — as long as no cycle of the group is running. The
``group`` example configures its robot this way before its cycles start.

**What you learned:** the managed life cycle of every component; code for transitions that
can refuse, and that ends the run when it fails; groups that go up all or none and go down
always, never during a step.

.. container:: crom-dark-nav

   :doc:`← Before <ch05_activities>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch07_parameters>`
