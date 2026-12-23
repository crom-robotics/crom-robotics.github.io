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
thread. Each component takes the picture of its inputs just before its own step: it works
on what the ones before published **in this same cycle**. The whole chain takes one
cycle, and always in the same order.

.. code-block:: console

   $ ros2 run crom_examples pipeline
   Cycle 5: the controller works on reading 5 (0 cycles old)
   $ ros2 run crom_examples pipeline reverse
   Cycle 5: the controller works on reading 3 (2 cycles old)

Run the other way round, each one works on what the next one left the cycle before: the
reading is two cycles old.

What the order does to the age of the data
==========================================

The two runs have the same components, the same code and the same rate. Only the order
changes, and with it how old the data is when it is used:

.. list-table::
   :header-rows: 1
   :widths: 34 26 40

   * - How the three stages run
     - Age of the reading at the controller
     - Why
   * - A sequence, in the order of the data
     - 0 cycles
     - Each stage reads what the one before wrote in this cycle
   * - A sequence, in reverse order
     - 2 cycles (200 ms at 10 Hz)
     - Each stage reads what the next one wrote in the cycle before: one cycle is lost
       at each of the two hand-overs
   * - Three processes at 10 Hz, each waking when it happens to
     - Anything up to two periods, and different in every run
     - The age depends on which process started first

The last row is what separate processes at a fixed rate give when nothing orders them
(the end of this chapter shows it, and how to order them too). Up to one period is lost
at each hand-over, and the figure changes from one run to the next. A sequence makes the
figure the smallest it can be, and the same every time. The order of execution is part of
the design, and here it is written down.

Each component keeps its identity: its freshness contracts (if one does not hold, its step
is held and the others go on), its counters, and its line in ``crom ps`` and in ``crom
trace``. ``crom trace gantt`` draws the three steps, always in order. And each is still a
node of its own for the ROS 2 tools. The rate, the deadline, real time and the end of the
run are those of the sequence.

Each at its rate
================

Not every stage of a chain has to run in every cycle. What ``add`` returns says more
about a component:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         sequence.add(controller, crom::Inputs(scan), command).hz(30.0);          // its own rate
         sequence.add(planner, crom::Inputs(map), plan).every(500ms).deadline(200ms);

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         sequence.add(controller, command, inputs=[scan], hz=30.0)             # its own rate
         sequence.add(planner, plan, inputs=[map_], period=0.5, deadline=0.2)

- **A rate of its own.** The component runs in the first cycle of the sequence at or
  after each of its own instants, without drift, instead of in every one. Thirty times
  per second inside a sequence at fifty is thirty times per second. It can run less often
  than the sequence, never more. ``crom ps`` shows each component at its rate.
- **Its deadline.** How long after the start of the cycle of the sequence the component
  may end. By default it is the deadline of the sequence.
- **Code for its transitions**, as one more argument, as in ``run``. In a cycle of the
  sequence a component is first taken through the transitions asked of it, and then its
  step runs, if it is active.

When something new arrives
==========================

A rate says how often a stage runs, not when its data comes. An estimator at 10 Hz works on
a reading up to 100 ms after it was taken. Running it at the rate of the sensor costs the
processor of every reading. What it needs is to run **also** when there is something new. A
stage that knows it raises a **trigger**, and the stages after it that listen to the trigger
run in that same cycle:

.. example:: on_new_data

Three things are declared, and nothing else happens:

- ``raises``: the stage that may raise the trigger. It does it in its step, when *it*
  decides there is something new. Running or publishing raises nothing by itself.
- ``on``: the stage that also runs when the trigger was raised, in the same cycle and in the
  order of the sequence. It keeps its own rate as well.
- ``at_most``: how often it runs at most, however often it is asked. A trigger that comes
  too soon is not lost: it waits for the first cycle in which the stage may run. A fast sensor
  cannot drag a slow stage to its rate.

.. code-block:: console

   $ ros2 run crom_examples on_new_data 100
   $ crom trace stats

``crom trace stats`` shows ``/estimator:triggered`` and ``/estimator:deferred``: the cycles
run for the news, and the news that had to wait. A cycle run for a trigger puts the next one
by the clock a whole period away, so the stage does not run twice for nothing.

A trigger never makes a loop late in a way you did not foresee. ``crom check`` (chapter 14)
counts every stage in every cycle of its loop, which is the most a trigger can ask for.

A fast loop and a slow one in the same component
================================================

A sequence is one thread: a slow stage delays the ones after it. When a component has
work at very different rates (a command at 500 Hz, a plan at 10 Hz), each rate needs a
thread of its own. A component can have, besides its main cycles, others with a name,
each with its rate and its thread. They are the activities of the first part, now
belonging to a component and with its inputs and outputs:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         auto control = base.activity("control", crom::Schedule::every(2ms).realtime(crom::Realtime::IfPermitted));
         control.step(crom::Ports(encoders, motors), [&](crom::Cycle & cycle) {/* ... */});
         auto plan = base.activity("plan", crom::Schedule::hz(10.0));
         plan.step(crom::Ports(cmd_vel), [&](crom::Cycle & cycle) {/* ... */});
         crom::Loop rt("rt", crom::Schedule::hz(200.0));
         rt.add(localizer, crom::Inputs(odom), [&](crom::Cycle & c) {localizer.predict(c);});
         const auto reports = crom::run(base, {&control, &plan}, {&rt});

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         control = base.activity('control', follow, period=0.002, inputs=[pose, motors])
         plan = base.activity('plan', replan, hz=10.0, inputs=[goal, path])
         fast = crom.Loop('fast', hz=200.0).add(localizer, predict, [odom]).add(controller, command, [pose], hz=100.0)
         reports = crom.run(base, [control, plan], [fast])     # start=..., on_transition=...

Three things happen here:

- **An activity** is one way a component runs: its schedule, its ports and its step, in a
  thread CROM makes, gives a priority to and stops. ``crom ps`` and ``crom trace`` show it
  as ``/base:control``.
- **A loop** (``crom::Loop``) is a sequence with a name and a schedule, run in the same
  way: a thread CROM makes, with several components in a fixed order inside.
- **``crom::run``** runs all of them until one ends, and the others end with it. As in
  chapter 3, the thread that calls it looks after the life cycle and the parameters of
  the component, with no step of any of them in progress. A step that would start
  meanwhile holds its cycle, so one in real time never waits.

The ports given to an activity or to a loop are its own while it runs: its outputs are
written only from its steps (anything else is refused), and its inputs show, during each
step, the picture of the beginning of **its** cycle. Nobody writes a thread, a lock or a
barrier. The component has one life cycle, and all its activities follow it: their steps
run while the component is active. What the activities need to tell each other goes
through ``Shared``, ``Mailbox`` and ``Guarded``, as in chapters 5 and 6.

``two_rates`` is a complete program: a controller that plans five times per second, and
commands fifty times per second on what a sensor reads a hundred times per second.

.. example:: two_rates

.. code-block:: console

   $ ros2 run crom_examples two_rates
   $ crom ps
   $ crom lifecycle set /controller deactivate

``crom ps`` shows ``/controller``, ``/controller:plan``, ``/controller:fast`` and
``/sensor``, each with its rate and the loop it runs in. Deactivating the controller stops
both of its rates, with no step in progress while it happens.

Which one to use
================

There are now four ways to run the steps of components. They are the same engine, and
they differ in who makes the thread and in how many things run in it:

.. list-table::
   :header-rows: 1
   :widths: 22 30 48

   * - How
     - Threads
     - Use it when
   * - ``component.run``
     - The one that calls it
     - One component does one thing at one rate. Most components
   * - A sequence (``Sequence``, ``sequence.run``)
     - The one that calls it, for all its components
     - Several components form a chain, and the data must cross it in one cycle, always
       in the same order
   * - Activities (``component.activity``)
     - One per activity, made by CROM
     - One component has work at different rates or priorities: a fast command and a slow
       plan, a real-time part and one that is not
   * - Loops (``Loop``) with ``crom::run``
     - One per loop, made by CROM
     - Several chains at different rates in one process, next to activities: a
       real-time chain, a slow one

The rule of thumb: put in the **same** thread (a sequence, a loop) what must happen in
order, and in **different** threads (activities, loops) what must not wait for each
other. A component can also be in both: a stage of a fast loop and an activity of its
own, as the controller of ``two_rates``.

Components that live as one
===========================

Several components of a process can share the life cycle of chapter 9: they are
configured, activated and shut down together. One of them is the **leader**, the one that
is asked for transitions, and the others **follow** it.

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         base.follow(robot, member("base"));     // before base has cycles; with its own code

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         base.follow_with(robot, member('base'))

Without code of its own a follower is one call, ``sensors.follow(system)``, made before
``sensors`` has any cycle. The order in which the transitions are made is fixed, and it
is the one a robot needs:

.. list-table::
   :header-rows: 1
   :widths: 22 39 39

   * -
     - Going up (``configure``, ``activate``)
     - Going down (``deactivate``, ``cleanup``, ``shutdown``)
   * - Order
     - The leader first, then the followers in the order they followed
     - First the group stops starting steps and waits for those in progress, in every
       thread. Then the followers in reverse order, and the leader last
   * - If one refuses
     - Those that had made it are taken back, in reverse order, and **nobody changes
       state**. Whoever asked is told
     - The refusal is said, and the group goes down all the same: no part of it is left
       behind

Going up is all or nothing, because a system with half of its parts active is not a
system. Going down always ends, because stopping must not depend on the agreement of the
part that is failing. No code for a transition runs during a step of the group.

In ``group`` a robot leads, and its base and its arm follow, each with its own code,
which says what it is asked. The program configures the group and then its cycles try to
activate it. The arm refuses the first time, because it is not calibrated yet, so the
robot and the base are taken back and the group starts inactive:

.. example:: group

.. code-block:: console

   $ ros2 run crom_examples group
   $ crom lifecycle set /robot activate      # now the three go up, and the robot runs
   $ crom lifecycle set /robot shutdown      # the arm, the base, and the robot last

You ask the leader, with ``crom lifecycle`` or, as the robot has code for its
transitions, with ``ros2 lifecycle set /robot activate`` or a ROS 2 life cycle manager.

Configuring again without stopping
==================================

A robot that changes its configuration goes down, takes the new values and comes up again.
Written by hand, that ends the loops, undoes their threads and makes new ones. Whatever is
asked of the program in that gap is lost, a shutdown too.

``when_quiet`` leaves the work to be done a moment later, **with no step of the group in
progress**. It never waits, so a step can ask for it:

.. example:: reconfigure

.. code-block:: console

   $ ros2 run crom_examples reconfigure 200

- The work runs in the thread that drives the life cycle, the one that called ``run``. It
  makes the transitions by hand and sets the parameters. The code of the followers runs as in
  any transition.
- What is asked from outside meanwhile (``crom lifecycle set``) waits, and is done after.
- The loops, their threads and their real-time priority stay as they were.
- If the work fails, the run ends and says why: a robot is never left half configured in
  silence.

The planner of the example has a **rate given as a function**. A rate that is part of the
configuration is asked again each time the component becomes active, before its first step.
The rate of the loop itself does not change while it runs: its deadline and its real-time
priority were taken from it.

TypeScript has neither: a thread of CROM would have to call JavaScript. There, a component
ends its run, configures itself and runs again.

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

The activities of an ``order`` (``/component``, or ``/component:activity`` for one that
is not the main one) are of one machine and run one after the other in every period, each
seeing what those before it wrote in that same period. Processes cannot hand the
processor to each other as the stages of a sequence do, so each one is given an **offset**
in the period of the machine, taken from the deadlines: the first at the beginning, the
second when the deadline of the first is over, and so on. ``period`` is that of all of
them; without it, the one they declare, which must be the same.

``ordered`` in ``crom_examples`` is the pipeline again, as three processes in three
languages. Each stage declares a deadline of 20 ms:

.. code-block:: console

   $ F=$(ros2 pkg prefix crom_examples)/share/crom_examples/ordered.system.yaml
   $ crom schedule set $F
   crom check: 3 components in 3 processes
       order sense_to_drive: every 100ms, /camera 20ms → /smoother 20ms → /pilot 20ms
       chain raw_to_smooth (/raw → /smoother → /smooth): at most 40ms (limit 50ms)
   fine: 0 errors, 0 warnings
   /camera  order sense_to_drive #1, +0 ms
   /smoother  order sense_to_drive #2, +20 ms
   /pilot  order sense_to_drive #3, +40 ms
   (each process takes it when it starts)
   $ ros2 run crom_examples ordered camera & ros2 run crom_examples ordered_cpp smoother &
   $ ros2 run crom_examples ordered_py pilot

``crom schedule set`` runs ``crom check`` first, and nothing is written unless it fits:
every activity is there, on one machine, with one period, the deadlines fit within it,
and the order does not go against the flow of the data. Then the table goes into the
domain, and each process takes its place when it starts (one that already runs keeps what
it read). The pilot now works on the reading of that same period, always as old as the
deadlines before it: about 40 ms. Take the order away (``crom schedule clear``) and start
the same three programs: the readings are of any age up to two periods, the last row of
the table above. No code changed.

``crom schedule`` shows the table, and ``crom ps`` the place of each activity (``[order
sense_to_drive #2, +20 ms]``).

The same section of the file can say that an activity runs **when its data arrives**
instead of by the clock:

.. code-block:: yaml

   schedule:
     activation:
       /planner_node: on /goals

The activity then runs when its input has new data. With none in a period it runs at its
period anyway, and the input counts as stale. It is for work that only makes sense when
something new comes (a goal, a map), without a rate to choose for it.

The three ways to give an order, side by side:

.. list-table::
   :header-rows: 1
   :widths: 24 24 52

   * - Where the order is
     - Who decides it
     - What it gives
   * - A sequence or a loop
     - The programmer, in the code
     - Components of one process, one right after the other: the data crosses the chain
       in one cycle
   * - ``schedule: order:``
     - Whoever integrates the system, in the system file
     - Activities of one machine, in any process and language, each at its offset: the
       data crosses the chain in the sum of the deadlines before
   * - Nothing
     - Nobody
     - Each one wakes when it happens to: up to a period more at each hand-over

**What you learned:** sequences for chains in a fixed order within one cycle, and what the
order does to the age of the data; rates of their own inside a sequence; activities and
loops in a component, and when to use each way of running; groups with one life cycle and
the order of their transitions; and an order between processes declared in the system
file (``schedule:``, ``crom schedule``), with activation by data.
