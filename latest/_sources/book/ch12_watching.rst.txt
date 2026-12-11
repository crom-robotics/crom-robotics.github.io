12. Watching a system
#####################

A system you cannot see is a system you cannot trust. The ``crom`` command shows a CROM
system **without taking part in it**: the monitoring commands read the shared memory of the
machine and subscribe to nothing, so looking does not change what you look at. Run them
while the examples of the previous chapters run.

What is there
=============

.. code-block:: console

   $ crom ps                 # components and nodes: state, inputs, outputs, cycles
   $ crom node list
   $ crom topic list -t
   $ crom service list -t
   $ crom action list -t
   $ crom lifecycle list

``crom ps`` shows each cycle of each component with its rate, steps, held, late and skipped
cycles and its step times — or a step that does not return. ROS 2 nodes are listed too,
with less detail. A stage of a loop ends its line with ``[loop rt]``, and the
cycles that drive the life cycle of a run with ``[drives the life cycle]`` (chapter 5).

Before running anything, a program can say what it declares: ``--crom-describe`` writes its
components, their cycles, the topics they read and write, and for each activity or stage of a
loop **what is its own** (``owns: [output /wheels/command, shared reader speed]``).
``crom check`` puts the descriptions of a whole system together and says what does not fit —
an input that wants data at most 50 ms old, from an output that the activity owning it
writes every 500 ms, is an error before the robot ever moves.

How the data flows
==================

.. code-block:: console

   $ crom top                # live: writers, readers, rate, age, size, memory, reader lag
   $ crom graph              # the live map: who is really connected to whom, and how
   $ crom why /chatter       # what is going on with one topic
   $ crom topic echo /chatter --count 3
   $ crom topic hz /chatter

``crom why`` explains: the writers and when each one last published, who reads, which
contract is broken and by how much, a reader that is too far behind.

The live map
============

``crom graph`` draws the system in the terminal and keeps it moving: a box for each
component or node, a line for each topic (``─``), service (``═``) or action (``≡``), green
when fine, yellow when something is to look at, red when something is wrong, grey when
quiet. A ``*`` runs along a topic while data flows.

.. code-block:: text

      ╔════════════╗           ╭────────────────╮             ╭───────────────╮          ╭───────────────╮
      ║ /driver    ║─/scan─┐   │ /sensors       │─/points──*  │ /localizer    │─/pose─┐  │ /controller   │─/cmd_vel─┐
   ┌─▶║ ROS 2      ║       *──▶│ running 200 Hz │         ┌┼─▶│ running 50 Hz │       └*▶│ running 30 Hz │          │
   │  ║            ║─/tf───*┐  │                │         ││  │               │          ╰───────────────╯          *
   │  ║            ║        ├─▶│                │         │└─▶│               │                                     │
   │  ╚════════════╝        │  ╰────────────────╯         │   ╰───────────────╯                                     │
   │                        └─────────────────────────────┘                                                         │
   └────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘

``Tab`` chooses a box or a line and the pane below tells all about it; ``/`` filters;
``--once`` prints one picture and ``--table`` the connections as a table.

What ran, and when
==================

Every step of every component is traced, always, at the cost of a few words in shared
memory; a step can mark its own stretches with ``span``.

.. code-block:: console

   $ crom trace stats                  # per span: count, rate, time, period, lateness
   $ crom trace stats --json           # the same, for programs
   $ crom trace gantt --seconds 0.5    # along time: the order of a sequence, at a glance
   $ crom trace hist /relay:work       # how the times of one span are spread
   $ crom trace record --out run.json --format perfetto   # open it in ui.perfetto.dev

The same picture from ROS 2
===========================

``ros2 node list``, ``ros2 topic echo``, ``rqt_console`` and RViz see the components too,
through the daemon. The ``crom`` commands see more, because they read what only the machine
knows: ages, lateness, readers' lag, the real schedule.

**What you learned:** the ``crom`` command, and that looking does not disturb.
