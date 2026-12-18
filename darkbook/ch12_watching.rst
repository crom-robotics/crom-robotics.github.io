:nosearch:

12. Watching a system
#####################

A system you cannot see is a system you cannot trust. The ``crom`` command shows a CROM
system **without taking part in it**: the monitoring commands read the shared memory of the
machine and subscribe to nothing, so looking does not change what you look at. Run them
while the examples of the previous chapters run. ``crom help`` lists every command, and Tab
completes commands, topics and components.

What is there
=============

.. code-block:: console

   $ crom ps                 # components and nodes: state, inputs, outputs, cycles
   $ crom node list
   $ crom topic list -t
   $ crom topic info /chatter   # type, writers and readers, the memory of each writer
   $ crom service list -t
   $ crom action list -t
   $ crom lifecycle list

``crom ps`` shows each cycle of each component with its rate, steps, held, late and skipped
cycles and its step times. After the state it says ``rt80`` when the cycles run in real time
with that priority (chapter 13), and ``(stuck in its step for 3s)`` when a step does not
return. ROS 2 nodes and the components of other machines are listed too; ROS 2 nodes with
less detail. A stage of a loop ends its line with ``[loop rt]``, and the
cycles that drive the life cycle of a run with ``[drives the life cycle]`` (chapter 5).

Before running anything, a program can say what it declares: ``--crom-describe`` writes its
components, their cycles, the topics they read and write, and for each activity or stage of a
loop **what is its own** (``owns: [output /wheels/command, shared reader speed]``).
``crom check`` puts the descriptions of a whole system together and says what does not fit —
an input that wants data at most 50 ms old, from an output that the activity owning it
writes every 500 ms, is an error before the robot ever moves. It reads the processes of
``crom.system.yaml`` (chapter 16), or descriptions written before (``crom check a.yaml
b.yaml``); ``crom check --live`` checks the running system instead. Errors are marked ``!``
and warnings ``~``. It also says whether the real-time cycles fit in their processors
(chapter 13), and whether the parameters given and the shared memory needed fit.

How the data flows
==================

.. code-block:: console

   $ crom top                # live: writers, readers, rate, age, size, memory, reader lag
   $ crom graph              # the live map: who is really connected to whom, and how
   $ crom why /chatter       # what is going on with one topic
   $ crom topic echo /chatter --count 3
   $ crom topic hz /chatter

``crom why`` explains, problems first: the writers and when each one last published, who
reads, nobody writing, types that do not agree, a reader that is too far behind.

``crom topic echo`` and ``crom topic hz`` are the exception to "looking does not disturb":
they read the messages, so they join the topic as one more reader.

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

Rounded boxes are components of this machine; double ones are ROS 2 nodes and components
of other machines. ``Tab`` chooses a box or a line and the pane below tells all about it;
``/`` filters; ``p`` stops the picture and ``q`` leaves. ``--once`` prints one picture,
``--table`` the connections as a table (``shm`` for shared memory, ``cromd`` through the
daemon) and ``--dot`` Graphviz.

What ran, and when
==================

Every step of a component that gives its cycles to CROM is traced, always, at the cost of
a few words in shared memory; a step can mark its own stretches with ``span``. Each
component keeps its last 16383 spans: older ones are overwritten.

.. code-block:: console

   $ crom trace stats                  # per span: count, rate, time, period, lateness
   $ crom trace stats --json           # the same, for programs
   $ crom trace gantt --seconds 0.5    # along time: the order of a sequence, at a glance
   $ crom trace hist /relay:work       # how the times of one span are spread
   $ crom trace record --out run.json --format perfetto   # open it in ui.perfetto.dev

A step is named after its component (``/relay``), a stretch inside it ``/relay:work``, and
a held cycle ``/relay:held``. ``record`` follows the system for 5 s (``--seconds``).
``--machine robot`` reads the trace of another machine of the domain, so a robot is traced
from the laptop.

What happened before
====================

When a robot did something it should not have, the question is what happened in the seconds
before. The **black box** keeps what the components and the daemon said about themselves:
transitions, late cycles, stuck steps, reactions, changes of mode, processes that died,
warnings. It is off until it is asked for:

.. code-block:: console

   $ crom blackbox on                      # for the processes that start from now on
   $ crom blackbox --since 1m              # the events of the last minute (30 s by default)
   $ crom blackbox incidents               # what was kept around each grave event
   $ crom blackbox show 20261216-1031      # one incident
   $ crom blackbox mark "it hit the door"  # keep what is around this moment

Components only write to shared memory; the daemon puts it on disk. On a robot it is
declared in the system file (chapter 16).

The whole system, and programs
==============================

.. code-block:: console

   $ crom mode               # the mode the system is in, why, and every mode
   $ crom mode log           # the last changes of mode
   $ crom restart            # the components put back to work when they fall, and how often
   $ crom clock              # what time it is in the domain, and who says so
   $ crom ps --json          # one JSON object, for programs

Modes and restarts are declared in the system file (chapter 16); ``crom ps`` says the mode
in its first line. ``ps``, ``top``, ``graph``, ``check``, ``mode``, ``blackbox`` and ``trace
stats`` take ``--json``. To see that a system reacts as declared, ``crom fault`` makes faults
on purpose (a topic that stops, a slow step, a process killed), only in the processes
started with ``CROM_FAULTS=1``.

The same picture from ROS 2
===========================

``ros2 node list``, ``ros2 topic echo``, ``rqt_console`` and RViz see the components too,
through the daemon. The mode of the system is a topic as well: ``ros2 topic echo
/crom/mode``. The ``crom`` commands see more, because they read what only the machine
knows: ages, lateness, readers' lag, the real schedule.

**What you learned:** the ``crom`` command, and that looking does not disturb: ``ps``,
``top``, ``graph`` and ``why``; ``crom check`` before running; the trace; the black box;
modes, restarts and ``--json``.

.. container:: crom-dark-nav

   :doc:`← Before <ch11_time>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch13_real_time>`
