5. Activities: threads CROM makes
#################################

A robot does several things at several paces: it commands its motors every couple of
milliseconds and plans every hundred. In most middlewares that means writing threads, and
then the locks and barriers that keep them from stepping on each other — the part of a
robot program where the worst bugs live. In CROM you **declare** how a component runs and
CROM makes the threads, gives them their priority and stops them in order. Nobody writes a
thread, a lock or a barrier.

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

Loops: sequences in threads CROM makes
======================================

A **loop** is a sequence (chapter 4) with a name and a schedule that ``run`` runs next to
the activities, in a thread of its own, with the same life and the same end. EasyNav runs
on three of them: a real-time loop with the sensors, the localizer's prediction and the
controller; a main loop with supervision and goals; and a slow loop with mapping and
planning (chapter 15).

``crom ps`` tells which loop each stage belongs to, and which cycles drive the life cycle:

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
activity; ``Shared`` for state and ``Mailbox`` for notices, without locks or waits; no step
runs during a transition.
