:nosearch:

5. Activities: threads CROM makes
#################################

A robot does several things at several paces: it commands its motors every couple of
milliseconds and plans every hundred. In most middlewares that means writing threads, and
then the locks and barriers that keep them from stepping on each other — the part of a
robot program where the worst bugs live. In CROM you **declare** how a component runs and
CROM makes the threads, gives them their priority and stops them in order. Nobody writes a
thread, a lock or a barrier.

How code runs in CROM: the whole picture
========================================

Chapters 3 and 4 ran code in the thread that called ``run``. This chapter adds the
ways that run it in threads CROM makes. All of them share one idea: you write a **step**,
and a **schedule** says when it runs. What changes is how many components a thread runs,
who makes that thread, and who drives the life cycle.

.. list-table::
   :header-rows: 1
   :widths: 24 26 14 36

   * - Primitive
     - What it runs
     - Thread
     - Use it for
   * - ``component.run(schedule, inputs, step)``
       (chapter 3)
     - one component, one step per cycle
     - the caller's
     - a component that does one thing at one rate: a driver, a relay, a monitor
   * - ``Sequence`` + ``add`` + ``run(schedule)``
       (chapter 4)
     - several components, one after the other, in an order you give, in every cycle
     - the caller's
     - a pipeline whose order matters: sensor, filter, controller
   * - ``component.activity(name, schedule)`` + ``step(ports, step)``
     - one component, one step per cycle
     - one CROM makes
     - one more way the *same* component runs, at a pace of its own: control at 500 Hz
       and planning at 10 Hz
   * - ``Loop(name, schedule)`` + ``add(component, ports, step)``
     - a sequence: several components in a fixed order
     - one CROM makes
     - a pipeline that runs next to other work: EasyNav's real-time loop of sensors,
       localizer and controller
   * - ``crom::run(component, activities, loops)``
     - all the activities and loops given, together
     - one per activity and per loop; the caller's drives the life cycle
     - starting them, stopping them as one, and making transitions with no step in
       progress

**Activity or loop?** An activity is *one* component doing *one* thing in its own thread.
A loop is *several* components (or several kinds of cycles of one) that must run **in
order** in the same thread, so that what one writes, the next reads in the same cycle.
If the order between two steps matters, put them in a loop; if they only need to run at
their own pace and exchange data, make them activities and let them talk through a
``Shared`` or a ``Mailbox``.

**The run of a component, or crom::run?** ``component.run`` (and ``Sequence::run``)
runs in your thread and returns when the run ends; it is the simplest thing, and
enough for a component that does one thing. ``crom::run`` (``crom.run`` in Python,
``crom::run_all`` in Rust when there are loops, ``Crom.Activities.Run`` in Ada) starts
every activity and loop in a thread of its own, keeps your thread for the life cycle,
and returns when all of them stopped: when one ends — a ``stop()``, an exception, Ctrl-C
— the others end with it (``Together`` in their reports).

What each ``add`` of a sequence or a loop gives back is a **stage**, which can be told:

- ``hz(n)`` / ``every(period)``: a rate of its own, slower than the loop's. It runs in
  the first cycle of the loop at or after each of its instants, without drift: 30 Hz in a
  loop at 100 Hz is 30 Hz.
- ``cycle(name)``: not the main cycles of the component but others with this name, so
  that the same component can also run elsewhere (``/controller:fast`` in ``crom ps``).
- ``deadline(d)``: how long after the start of the loop's cycle it may end.
- ``start_in(state)``: the state it starts in.

And the **schedule**, the same for all of them, says:

.. list-table::
   :widths: 30 70

   * - ``hz(n)``, ``every(period)``
     - how often. The instants are fixed: a late cycle does not move the next ones, and a
       cycle that cannot start at all is *skipped*
   * - ``deadline(d)``
     - how long a cycle may take from its instant before it counts as *late* (by
       default, the period); also its real-time priority (chapter 13)
   * - ``on_miss(action, after, within)``
     - what a late cycle does when it happens too often: warn, deactivate, fault or stop
       (``watchdog``)
   * - ``on_stale(action, after)``
     - what to do when inputs break their freshness contract and cycles are *held*
   * - ``budget(d)``
     - how long a step takes at most: ``crom check`` uses it to prove that the real-time
       cycles of a machine fit in its processors, and a step that takes longer is counted
   * - ``on_stuck(after, action)``
     - what to do with a step that does not end: say it (by default, after ten times the
       deadline and at least one second), or end the process for its supervisor to start
       it again
   * - ``realtime(...)``, ``cpu(n)``
     - real-time scheduling, memory locked in RAM, tied to a processor (chapter 13)
   * - ``start_in(state)``
     - the life-cycle state it starts in (chapter 6)
   * - ``max_cycles(n)``, ``handle_signals(b)``
     - stop after *n* cycles; whether Ctrl-C stops it in order

Everything else is the same whichever you choose: the picture of the inputs at the start
of each step, freshness contracts and held cycles, deadlines, spans, the counters in
``crom ps`` and the traces of ``crom trace``.

Activities
==========

An **activity** is one way a component runs: its schedule (rate, deadline, real time), the
ports it works with, and its step. A wheel base that commands its motors at 500 Hz and plans
at 10 Hz is one component with two activities.

.. example:: activities

.. code-block:: console

   $ ros2 run crom_examples activities 5
   Plan 1: 0 commands so far
   Plan 2: 50 commands so far
   Plan 3: 100 commands so far
   Control: brake at command 102
   Plan 4: 151 commands so far
   Plan 5: 201 commands so far
   Stopped: 5 plans, 201 commands

``run`` runs them until one ends — here plan, after five plans — and **the others end with
it**: their report says ``Together``. ``crom ps`` shows ``/base``, ``/base:control`` and
``/base:plan``, each with its rate.

What is given to an activity is its own
=======================================

The ports given to an activity become **its own** while it runs:

- its outputs are written from its step only; writing ``/wheels/command`` from plan, or from
  anywhere else, is an error (``Activity``) instead of a race;
- its inputs show, during each step, what their topics held when its cycle began — the same
  value from the start of the step to its end, whatever arrives meanwhile.

That is how two activities share a component without sharing data by accident: each piece
of state has one owner, and the owner is written in the code.

Cooperation without locks: Shared and Mailbox
=============================================

Activities still need to tell each other things. Two kinds of channel cover what robots do,
and neither ever makes anybody wait:

- a **Shared** value is the latest state of something — a speed, a pose, a plan. One writer,
  up to 16 readers; the reader sees one value for its whole step. In the example, plan
  decides the speed and control applies the latest one.
- a **Mailbox** carries notices — "brake", "abort the mission". Anybody sends, the owner of
  the receiver takes them in order, each once; sending to a full mailbox says so instead of
  waiting. In the example, plan tells control to brake, once.

Their memory is taken when they are made and never grows: a value that does not fit is an
error, never an allocation in a real-time step. They contain no ``unsafe`` code: even a
fault in their (model-checked) protocols could only give wrong bytes, never undefined
behaviour.

State too large to copy in every cycle, like a costmap that one activity changes in parts
and another looks at, is a **Guarded** state: it is reached only inside ``with``, by the
activities and loops it was given to, and its lock inherits priority, so a real-time step
never waits behind a slower thread for longer than that thread holds it. ``costmap_guard``
in ``crom_examples`` is a complete program (Rust, C++ and Ada).

Loops: sequences in threads CROM makes
======================================

A **loop** is a sequence (chapter 4) with a name and a schedule that ``run`` runs next to
the activities, in a thread of its own, with the same life and the same end. EasyNav runs
on three of them: a real-time loop with the sensors, the localizer's prediction and the
controller; a main loop with supervision and goals; and a slow loop with mapping and
planning (chapter 15).

``two_rates`` mixes both: a loop ``fast`` at 100 Hz with a sensor and the controller's
``fast`` cycles at 50 Hz, and an activity ``plan`` of the controller at 5 Hz.

.. example:: two_rates

.. code-block:: console

   /controller       running: 100 Hz, 200 steps, ...  [drives the life cycle]
   /controller:fast  running: 50 Hz, 99 steps, ...    [loop fast]
   /controller:plan  running: 5.0 Hz, 10 steps, ...
   /sensor           running: 100 Hz, 200 steps, ...  [loop fast]

``crom ps`` tells which loop each stage belongs to, and which cycles drive the life cycle.
In EasyNav:

.. code-block:: console

   /controller_node:rt       running: 30 Hz, 234 steps, 1 held, ... [loop rt]
   /planner_node             running: 3.0 Hz, 19 steps, 0 held, ...  [loop slow]
   /system_node              running: 100 Hz, ...                     [drives the life cycle]

One life, no step during a transition
=====================================

The thread that calls ``run`` drives the life cycle of the component (chapter 6). When a
transition is made — configure, activate, deactivate — **no step of any activity or loop is
in progress**: a step that would start meanwhile is held, counted in ``held``, and the
transition goes on. A real-time activity never waits for a transition, and the code of a
transition never sees half a step. That is what lets a component change its configuration
without a lock: nothing reads it while it changes.

**What you learned:** activities and loops instead of threads; ports owned by their
activity; ``Shared`` for state and ``Mailbox`` for notices, without locks or waits;
``Guarded`` for large state shared in place; no step runs during a transition.

.. container:: crom-dark-nav

   :doc:`← Before <ch04_sequences>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch06_life_cycle>`
