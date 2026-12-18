12. Several components in a fixed order
#######################################

Today a chain sensor → filter → control is three nodes, or three callbacks, each fired
when the message before arrives. How long the whole chain takes depends on when each
executor serves them, and the order in which they run may change from one run to the
next. With components you can say the order.

A sequence
==========

``pipeline`` has three components in one process: a sensor publishes a reading, a filter
passes it on and a controller works on it, ten times per second.

.. example:: pipeline

In every cycle the step of each component runs **in the order they were added**, in one
thread. Each component takes the picture of its inputs just before its step: it works on
what the ones before published **in this same cycle**. The whole chain takes one cycle,
and always in the same order.

.. code-block:: console

   $ ros2 run crom_examples pipeline
   Cycle 5: the controller works on reading 5 (0 cycles old)
   $ ros2 run crom_examples pipeline reverse
   Cycle 5: the controller works on reading 3 (2 cycles old)

Run the other way round, each one works on what the next one left the cycle before: the
reading is two cycles old. The order of execution is part of the design, and here it is
written down.

Each component keeps its identity: its freshness contracts (if one does not hold, its step
is held and the others go on), its counters, and its line in ``crom ps`` and in ``crom
trace``. ``crom trace gantt`` draws the three steps, always in order. And each is still a
node of its own for the ROS 2 tools.

Each at its rate
================

.. code-block:: cpp

   sequence.add(controller, crom::Inputs(scan), command).hz(30.0);
   sequence.add(planner, crom::Inputs(map), plan).every(500ms).deadline(200ms);

A component can run less often than the sequence (never more): it runs in the first cycle
of the sequence at or after each of its own instants, without drift. Thirty times per
second inside a sequence at fifty is thirty times per second.

A fast loop and a slow one in the same component
================================================

A component can have, besides its main cycles, others with a name, each with its rate and
its thread. They are the activities of the first part, now belonging to a component and
with its inputs and outputs:

.. code-block:: cpp

   auto control = base.activity("control", crom::Schedule::every(2ms).realtime(crom::Realtime::IfPermitted));
   control.step(crom::Ports(encoders, motors), [&](crom::Cycle & cycle) {/* ... */});
   auto plan = base.activity("plan", crom::Schedule::hz(10.0));
   plan.step(crom::Ports(cmd_vel), [&](crom::Cycle & cycle) {/* ... */});
   crom::Loop rt("rt", crom::Schedule::hz(200.0));
   rt.add(localizer, crom::Inputs(odom), [&](crom::Cycle & c) {localizer.predict(c);});
   const auto reports = crom::run(base, {&control, &plan}, {&rt});

The ports given to an activity are its own while it runs: its outputs are written only
from its steps, and its inputs show the picture of the beginning of its cycle. A
``crom::Loop`` is a sequence with a name and a schedule, run in the same way. As in
chapter 3, CROM makes one thread per activity and per loop, and the thread that calls
``crom::run`` looks after the life cycle and the parameters of the component, with no step
in progress.

``two_rates`` is a complete program: a controller that plans five times per second, and
commands fifty times per second on what a sensor reads a hundred times per second.

.. example:: two_rates

Components that live as one
===========================

Several components of a process can share the life cycle: they are configured, activated
and shut down together.

.. code-block:: cpp

   sensors.follow(system);                                          // before sensors has cycles
   arm.follow(system, [](crom::Transition t) {return ready(t);});   // with its own code

Going up (``configure``, ``activate``) the leader goes first and then the followers, in
order. If one refuses, those that had gone up are taken back and nobody changes state.
Going down, the group stops starting steps, waits for those in progress in every thread,
and then the followers go down in reverse order and the leader last. You ask the leader:
``crom lifecycle set /system activate``.

.. example:: group

An order between processes
==========================

A sequence puts its order in the code of one program. Often the components are in
different processes, written by different people in different languages, and the order is
the business of whoever puts the robot together. The system file (chapter 14) says it,
and no component changes:

.. code-block:: yaml

   schedule:
     sense_to_drive:
       order: [/camera, /smoother, /pilot]
       period: 100ms

``crom schedule set ordered.system.yaml`` checks it and puts the order in the domain. Each
process takes its place in the period when it starts: the camera at its beginning, the
smoother when the deadline of the camera is over, the pilot when that of the smoother is.
``ordered`` in ``crom_examples`` runs it with three processes in three languages.

**What you learned:** sequences for chains in a fixed order within one cycle, rates of
their own inside a sequence, activities and loops in a component, groups with one life
cycle, and an order between processes declared in the system file.
