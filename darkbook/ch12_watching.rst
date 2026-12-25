:nosearch:

12. Watching a system
#####################

A system you cannot see is a system you cannot trust. The ``crom`` command shows a CROM
system **without taking part in it**: the monitoring commands read the shared memory of the
machine and subscribe to nothing, so looking does not change what you look at. Run them
while the examples of the previous chapters run. ``crom help`` lists every command, and Tab
completes commands, topics and components.

Which tool answers which question
=================================

Each command answers one kind of question. Start from the question:

.. list-table::
   :header-rows: 1
   :widths: 46 26 28

   * - The question
     - The command
     - It reads
   * - What is running, in which state, and does it keep its pace?
     - ``crom ps``
     - the figures each component writes about its cycles
   * - Does the data flow? How often, how old, how large?
     - ``crom top``
     - the topics in shared memory
   * - Who is really connected to whom?
     - ``crom graph``
     - the readers attached to each writer
   * - What is wrong with this topic?
     - ``crom why <topic>``
     - the same, as a diagnosis in sentences
   * - What does a message say?
     - ``crom topic echo``, ``crom topic hz``
     - the messages (they join the topic)
   * - Do the parts fit together, before anything runs?
     - ``crom check``
     - what each program declares
   * - What ran, when, and for how long?
     - ``crom trace``
     - the trace each component leaves of its steps
   * - What happened in the seconds before?
     - ``crom blackbox``
     - what the components and the daemon said about themselves
   * - What is the whole system doing, and why?
     - ``crom mode``, ``crom restart``, ``crom clock``
     - what the daemon keeps

Why looking does not disturb
============================

A component that gives its cycles to CROM writes its own figures in shared memory as it
goes: how many steps, how many held or late, how long the last one took. Writing them makes
no system call. ``crom ps`` reads those figures without the component noticing. The same
holds for ``top``, ``graph``, ``why`` and ``trace``: they read the shared memory and the
records of the domain. They **do not subscribe**, **do not take a reader place** and **do
not copy data**. So:

- the answer is immediate: nothing has to arrive first;
- a topic is not sent to the network because you looked at it (chapter 14);
- the rates and ages you see are those of the system alone, not of the system plus an
  observer.

Two commands are the exception: ``crom topic echo`` and ``crom topic hz`` read the messages
themselves, so they join the topic as one more reader. For a local writer the data still
comes straight from shared memory.

How much the commands know depends on where a thing runs:

- **This machine, in detail**: everything above.
- **Other machines of the domain, in detail, when asked**: ``ps``, ``top``, ``why`` and
  ``graph`` (as a table) ask the daemon of each other machine what it has at that moment.
  Its components are marked ``crom@robot``. Nothing travels unless a command asks.
- **ROS 2 nodes, with less detail**: they are listed with their names and types (``ros2``
  in ``crom ps``), without figures: a ROS 2 node does not write them.

Without the daemon the commands still work for this machine, and say so.

What is there: ``crom ps``
==========================

.. code-block:: console

   $ crom ps
   COMPONENT    WHERE         PID     STATE  IN  OUT  SRV  RETRY  CYCLE
   /listener    local         495188  alive  1   0    -    0      -
   /relay       local         495201  alive  1   1    -    0      running: 2.0 Hz, 9 steps, 1 held, 0 late, 0 skipped, step 24 us (max 34 us)
   /talker      local         495216  alive  0   1    -    0      -
   /driver      crom@robot-b  -       alive  1   1    0    0      -
   /rviz        ros2          -       alive  3   1    7    0      -

One line per component or node. ``WHERE`` says where it runs: ``local``, another machine
(``crom@robot-b``) or a ROS 2 node (``ros2``). ``STATE`` is ``alive``, or ``dead`` for a
component whose process is gone and has not been cleaned up yet (the daemon does it within
a fraction of a second). ``IN`` and ``OUT`` count topics, and ``SRV`` the services of nodes
outside. ``RETRY`` counts the reads that had to look again because a new message was
published while they took one. A reader of a ``fixed`` topic, or of one a real-time cycle
uses, looks at most twice and is then given the message by its writer: it never waits.
Any other reader looks again as often as it needs, so a large count means its writer
publishes faster than it reads.

``CYCLE`` is the interesting column. It is there for a local component that hands its loop
to CROM (chapter 3); ``/talker`` and ``/listener`` above have loops of their own, so there is
nothing to say about them. It starts with the state of the cycles:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - It says
     - It means
   * - ``running``
     - the last cycle ran its step
   * - ``held``
     - the last cycle did not: an input has no data recent enough for its contract
       (chapter 3). The component is fine; what it reads is not
   * - ``unconfigured``, ``inactive``, ``finalized``
     - the component is not active: its step does not run (chapter 6)
   * - ``stalled``
     - no cycle finished for much longer than the period: a step that does not return
   * - ``rt80``, after the state
     - the cycles run under real-time scheduling, with that priority (chapter 13)
   * - ``(deactivated: ...)``, after the state
     - a reaction of its schedule took it out of work, and why: ``running (deactivated:
       deadline: 3 of the last 5 cycles over 10ms)``
   * - ``(stuck in its step for 3s)``, after the state
     - a step has been running for longer than it may (ten times the deadline, at least one
       second, or what ``on_stuck`` says). It goes away when the step ends

Then come the figures, counted since the component started:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Figure
     - What it counts
   * - ``2.0 Hz``
     - the rate the cycles really keep
   * - ``steps``, ``held``
     - cycles that ran their step, and cycles that were held
   * - ``late``
     - cycles that finished after their deadline
   * - ``skipped``
     - scheduled cycles that never started, because the ones before took too long
   * - ``step 24 us (max 34 us)``
     - how long the last step took, and the longest one
   * - ``allocated in steps: 0``
     - allocations made inside real-time steps, only where the process watches them
       (``crom::rt::Watching``, ``libcrom_watch``, chapter 13); a real-time step must make
       none

A healthy line says ``running``, a rate close to the one declared, and ``late`` and
``skipped`` that do not grow. ``held`` that grows points to the input, not to the component:
ask ``crom why`` about the topic it reads. ``late`` that grows with a short ``step`` means
the step started late: something else had the processor (chapter 13). ``late`` with a long
``step`` is the step itself.

A line can end with a mark in brackets: ``[chain rt]`` for a step of the chain ``rt``, and
``[drives the life cycle]`` for the cycles that make the transitions of a run of activities
and chains (chapter 5). For an activity that shares a ``Guarded`` state, ``crom ps`` also
shows how often it waited for it, and the longest wait and hold; a hold longer than the
most declared for it (``max_hold``) is counted and said. When the system has modes,
restarts or a seal (chapter 16), ``crom ps`` says each in a first line of its own.

The lists are what a ROS 2 user expects:

.. code-block:: console

   $ crom node list
   $ crom topic list -t
   $ crom topic info /chatter   # type, writers and readers, the memory of each writer
   $ crom service list -t
   $ crom action list -t
   $ crom lifecycle list

How the data flows: ``crom top`` and ``crom why``
=================================================

.. code-block:: console

   $ crom top
   TOPIC     TYPE                           WR   RD   HZ    AGE     SIZE     MEM      LAG
   /chatter  example_interfaces/msg/String  1+1  2+1  2.0   769 ms  24 B     1.8 MiB  0
   /cloud    sensor_msgs/msg/PointCloud2    1    1    30.0  12 ms   9.4 MiB  38 MiB   0

.. list-table::
   :header-rows: 1
   :widths: 18 82

   * - Column
     - Meaning
   * - ``WR``, ``RD``
     - writers and readers: on this machine, ``+`` outside it. ``1+1`` is one component
       here and one ROS 2 node or component of another machine
   * - ``HZ``
     - publications per second seen on this machine, between two looks
   * - ``AGE``
     - time since the last publication
   * - ``SIZE``
     - size of the newest message
   * - ``MEM``
     - shared memory the topic takes
   * - ``LAG``
     - how many messages the slowest reader is behind

It refreshes every second (``--period``); ``--once`` prints one table. Read ``HZ`` against
the rate the writer declares, and ``AGE`` against the freshness its readers ask for: an
``AGE`` that keeps growing is a writer that stopped. ``LAG`` matters for the topics that
keep their messages (events, chapter 2): a topic of state holds its latest value, and a
slow reader simply sees the newest.

When a topic does not do what it should, ask about it:

.. code-block:: console

   $ crom why /scan
   /scan: problems found
     ! reader /planner is 40 samples behind writer /lidar
     - type sensor_msgs/msg/LaserScan
     - writer /lidar: 5120 publications, the last one 3 ms ago, 8.2 KiB
     - read by /planner, /rviz [ros2]

Problems come first, marked ``!``; then the facts, marked ``-``. It reports, among others:
nobody writing, a writer that is gone, a writer that never published, endpoints that
disagree on the type, no reader places left, readers that fall behind, publishers outside
whose data has not arrived, the daemon not running, and the daemon not reaching the router.
It is the first thing to run when a cycle is ``held``.

To see the messages themselves:

.. code-block:: console

   $ crom topic echo /chatter --count 3
   $ crom topic hz /chatter

These two join the topic as a reader, as said above. ``echo`` prints the newest message of
each writer: if a writer publishes several times between two reads, the ones in between are
not shown, because a topic holds its latest value.

The live map: ``crom graph``
============================

``crom graph`` draws the system in the terminal and keeps it moving: a box for each
component or node, and a line for each topic (``─``), service (``═``) or action (``≡``),
going from who writes to who reads.

.. code-block:: text

      ╔════════════╗           ╭────────────────╮             ╭───────────────╮          ╭───────────────╮
      ║ /driver    ║─/scan─┐   │ /sensors       │─/points──*  │ /localizer    │─/pose─┐  │ /controller   │─/cmd_vel─┐
   ┌─▶║ ROS 2      ║       *──▶│ running 200 Hz │         ┌┼─▶│ running 50 Hz │       └*▶│ running 30 Hz │          │
   │  ║            ║─/tf───*┐  │                │         ││  │               │          ╰───────────────╯          *
   │  ║            ║        ├─▶│                │         │└─▶│               │                                     │
   │  ╚════════════╝        │  ╰────────────────╯         │   ╰───────────────╯                                     │
   │                        └─────────────────────────────┘                                                         │
   └────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘

.. list-table::
   :widths: 22 78

   * - Boxes
     - rounded: a component of this machine, with its state and its rate. Double: a ROS 2
       node or a component of another machine. Dashed: ``nobody``, the other end of a reader
       nothing feeds or of a client nothing serves
   * - Colours
     - green, fine; yellow, to look at (cycles held, late, not active, old data); red, wrong
       (dead, stalled, types that do not agree, a client nobody serves); grey, quiet; cyan,
       outside: seen, not measured
   * - What moves
     - a ``*`` runs along a topic while data flows, faster the higher the rate
   * - Keys
     - ``Tab`` chooses a box or a line and the pane below tells all about it; ``/``
       filters; ``a`` shows the topics every component has (``/rosout``, the parameter and
       lifecycle services), hidden by default; ``p`` stops the picture; ``q`` leaves

The map shows **real** connections, not names that happen to match. That is what
``--table`` prints (and what ``crom graph`` prints when its output is not a terminal):

.. code-block:: console

   $ crom graph --table
   FROM            TOPIC     TO                VIA
   /talker         /chatter  /listener         shm
   /talker         /chatter  /listener [ros2]  cromd
   /talker [ros2]  /chatter  /listener         cromd

``shm`` is a reader really attached to the memory of a writer; ``cromd`` goes through the
daemon, to or from ROS 2 or another machine. A writer nobody reads, or a reader nothing
feeds, shows ``(nobody)`` on the other side. ``--once`` prints the picture once, and
``--dot`` prints Graphviz.

Before it runs: ``crom check``
==============================

All the commands so far look at a system that runs. ``crom check`` looks at one that does
not run yet. It can, because a CROM program says what it declares without running: with
``--crom-describe`` it writes its components, their cycles, the topics they read and write
with their types and freshness contracts, and for each activity or step of a chain **what
is its own** (``owns: [output /wheels/command, shared reader speed]``). No step runs.

.. code-block:: console

   $ CROM_DESCRIBE=1 ros2 run crom_examples relay_cpp
   # What this program declares (crom --crom-describe).
   crom__describe:
     version: 2
     crom: 0.0.1
     program: "relay_cpp"
   /relay:
     crom:
       cycles:
         relay:
           period: 500ms
           deadline: 500ms
           realtime: try
           priority: 53
           cpus: [1]
           budget: 5ms
           owns: ["input /chatter", "output /relay"]
       inputs:
         /chatter:
           type: example_interfaces/msg/String
           hash: RIHS01_5509d866a579951f2fc6c19577c32605ba16f308cae7b498341d79536d4eb06b
           max_age: 2500ms
       outputs:
         /relay:
           type: example_interfaces/msg/String
           hash: RIHS01_5509d866a579951f2fc6c19577c32605ba16f308cae7b498341d79536d4eb06b
           bytes: 1664
           bytes_realtime: 7168
       memory:
         bytes: 1664

(The relay of chapter 3, in C++: its step, declared with ``schedule``, is the cycle named
``relay``.) Each cycle is written as its **execution contract**
(chapter 3), version 2 of the description: ``period``, or what wakes it (``sources``:
``data``, ``requests``, ``trigger <name>``) and the least gap between two steps
(``min_gap``, from ``at_most``); its ``deadline`` (none when nothing gives one: CROM does
not invent it); ``realtime`` (``try`` or ``required``), ``priority``, ``cpus``,
``budget``; the ``chains`` it is part of, the triggers it ``raises``, what it ``owns``,
the guarded states it may hold (``locks``, with the longest hold or ``unknown``) and the
reactions that are not the default. ``crom check`` reads it back into the same contract
the program runs, so the two cannot disagree. A description of version 1 (``rate``,
``realtime: true``) is still read; ``realtime: true`` reads as ``try``, the weaker.

``crom check`` asks that of every process of ``crom.system.yaml`` (chapter 16), puts the
answers together and says what does not fit:

.. code-block:: console

   $ crom check
   crom check: 4 components in 5 processes (not described: camera)
     ! /listener reads /chater (example_interfaces/msg/String): nobody writes it, and it is not external
     ~ /relay reads /chatter with max_age 600ms: /talker writes it every 500ms, up to 1s old when it runs late
       chain chatter_to_relay (/chatter → /relay → /relay): at most 1s (limit 1500ms)
   1 error, 1 warning

How to read it:

- The first line says how much was looked at, and which processes did not describe
  themselves (a program that is not a CROM program, or one that only runs on the robot).
  What was not described is never hidden.
- ``!`` is an **error**: it makes ``crom check`` fail. Here, a typing mistake in the name
  of a topic, found before the robot ever moved.
- ``~`` is a **warning**: said, and it does not fail. Here, an input that wants data at
  most 600 ms old from a writer at 2 Hz: it is met only while the writer is never late.
- Lines without a mark are **facts** it worked out: the longest a chain of data may take,
  and whether the real-time cycles fit in their processors (chapter 13).

Every property of time (each response, each processor, each chain) gets a **verdict**:
``PASS`` (a line without a mark), ``FAIL``, or ``UNKNOWN`` with what is missing
(``not proven: its cost is not known (Schedule::budget, budgets: in the file)``). In a
system that declares no rigor, ``FAIL`` and ``UNKNOWN`` are warnings: advice. For a cycle
that declares rigor (real time required, a deadline with ``on_miss``, ``chains:``, a closed
system) they are errors: ``crom deploy`` stops, and a closed system does not start. A
closed system's seal covers the contracts too: a binary whose period, policy, deadline,
``max_age`` or reactions changed does not match what was checked.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - It checks
     - It is an error when
   * - Writers and servers
     - something is read and nobody writes it, or called and nobody serves it, unless it is
       said to come from outside (``external:``)
   * - Types
     - one name has two types, or two definitions of the same type
   * - One writer
     - a topic has two writers and is not in ``multi:`` (``/tf`` and ``/tf_static`` always
       are)
   * - Freshness
     - a ``max_age`` is below the period of the cycle that owns the output (below its
       period plus its deadline is a warning)
   * - Time
     - a real-time cycle can miss its deadline, or a processor is asked for more than it
       has (chapter 13). The response times count the blocking of guarded states
       (``max_hold`` or ``sections:``; without either, ``UNKNOWN``), the
       jitter of activation and the cost of a switch (``timing: jitter`` and ``switch`` in
       the file; without them, a note that they are left out)
   * - Messages that expire
     - an output with ``valid_for`` shorter than the period of its writer: its messages
       expire before the next one comes
   * - Integrity
     - a reader asks for checked messages from a writer that does not add the check
   * - Real-time inputs
     - a real-time input whose cycles require real time reads a writer that gives it no
       help (an elastic topic, not ``fixed``): its reads could retry without bound. A
       warning when real time is only tried; at run time the same input refuses that
       writer, or says it
   * - Parameters
     - a value given has another type or is out of range, or a required one is not given
       (a name nobody declares is a warning, with the name that was probably meant)
   * - Memory
     - the shared memory needed does not fit in the machine

``crom check a.yaml b.yaml`` checks descriptions written before. ``crom check --live``
checks the running domain as it is, instead of asking the programs. It does not judge
freshness (the ages asked for are only in the descriptions), and where a real-time cycle has
no budget it uses the longest step seen so far, which is a measure and not a guarantee
(chapter 13). A real-time cycle seen starting later than the jitter declared for its
machine is a warning there: the response times are optimistic.

What ran, and when: ``crom trace``
==================================

Every step of a component that gives its cycles to CROM is traced, always, at the cost of
a few words in shared memory and no system call. A step can mark its own stretches with
``span`` (chapter 3). Each component keeps its last 16383 spans: older ones are
overwritten. So these commands show what already happened, at once.

.. code-block:: console

   $ crom trace stats
   SPAN         COUNT  HZ      TIME avg   max        p99        PERIOD avg  min        max        LATE max
   /metronome   5002   1000.0  0.1 us     0.8 us     0.2 us     1.00 ms     725.2 us   1.27 ms    327.5 us
   /relay       10     2.0     120.12 ms  120.21 ms  120.21 ms  500.01 ms   499.91 ms  500.06 ms  173.2 us
   /relay:work  10     2.0     120.09 ms  120.17 ms  120.17 ms  500.01 ms   499.92 ms  500.06 ms  -

A step is named after its component (``/relay``), a stretch inside it ``/relay:work``, and
a held cycle ``/relay:held``. The columns answer three questions:

.. list-table::
   :header-rows: 1
   :widths: 24 76

   * - Columns
     - The question
   * - ``TIME avg``, ``max``, ``p99``
     - **How long does it take?** The execution time: its average, the longest, and the
       time 99 of every 100 are under. ``max`` is the number to put next to a budget
   * - ``PERIOD avg``, ``min``, ``max``
     - **How regular is it?** The time between two starts. A metronome at 1 kHz whose
       period goes from 725 µs to 1.27 ms started some cycles late and the next ones on
       time
   * - ``LATE max``
     - **How late did it start?** For steps only: the latest start after its instant. It
       is the time the step waited for the processor

The same along time, and how the times of one span are spread:

.. code-block:: console

   $ crom trace gantt --seconds 2
   /metronome   |▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏▏|
   /relay       |████▎            ▏████▎            ▏████▎            ▏████▎             |
   /relay:work  |████▎            ▏████▎            ▏████▎            ▏████▎             |
                0                                                                   2.00 s
   each column is 27.81 ms
   $ crom trace hist /relay:work
   $ crom trace hist /metronome --elapsed

``gantt`` has one line per span and time from left to right. It is the picture to look at
for a chain: the order of its stages shows at a glance, and so does a stage
that eats the time of the next. ``hist`` shows how the execution times of one span are
spread (``--elapsed``: the times between two starts): one long step among thousands shows
there, and not in an average.

.. code-block:: console

   $ crom trace record --out run.json --format perfetto   # open it in ui.perfetto.dev
   $ crom trace stats --json                               # the figures, for programs

``record`` follows the system for 5 s (``--seconds``) and writes the trace to a file, in the
format of YAETS (``name start end`` per line) or for Perfetto. ``--machine robot`` reads the
trace of another machine of the domain, so a robot is traced from the laptop, and only
while it is asked.

What happened before: the black box
===================================

When a robot did something it should not have, the question is what happened in the seconds
before. The trace says what ran; the **black box** says what the components and the daemon
**said about themselves**: transitions, late cycles, stuck steps, reactions, changes of
mode, processes that died, and what the loggers say from a warning up. It is off until it is
asked for:

.. code-block:: console

   $ crom blackbox on
   the black box is on for the processes that start from now on; kept in /home/me/.local/state/crom/blackbox/0
   $ crom blackbox --since 1m
   2026-12-16 10:31:02.114  [WARN] [/pilot] late: 3 cycle(s) over their deadline of 10ms (the worst took 14ms; said at most every 10 s)
   2026-12-16 10:31:02.120  [ERROR] [/pilot] reaction: deadline: 3 of the last 10 cycles over 10ms: deactivated
   2026-12-16 10:31:02.131  [ERROR] [cromd] mode: nominal -> safe_stop (rule lost /pilot): reached in 4 ms
   $ crom blackbox incidents
   20261216-103102.120-reaction.crombox  412 events  [ERROR] /pilot: deadline: 3 of the last 10 cycles over 10ms: deactivated
   $ crom blackbox show 20261216-1031
   $ crom blackbox mark "it hit the door"

Each line is an instant, a level, who said it and what. Read from top to bottom, the three
lines above are a whole story: the pilot was late, its schedule reacted and deactivated it,
and the daemon took the system to its safe mode, 17 ms after the first sign.

Without ``--since`` it shows the last 30 s; ``-f`` follows what comes. Something grave (an
error or worse, or a mark of yours) makes an **incident**: five seconds later, a copy of
what was kept is put apart, so it is not overwritten. ``incidents`` lists them and ``show``
opens one, by the start of its name.

It does not disturb either. A component only writes into a ring in shared memory, without
system calls or waiting, at the cost of publishing a short string. Only the daemon writes to
disk: what is new every second, and a warning or worse at once. On a robot it is declared in
the system file (chapter 16).

The whole system: ``crom mode``
===============================

A system file can declare **modes** (chapter 16): which components are active in each, with
which parameters, and the rules that go to a safer mode when a component is lost or a topic
goes stale. The daemon keeps them, and ``crom mode`` says the mode the system is in, why,
and every mode.

.. code-block:: console

   $ crom mode set degraded
   degraded: reached
   $ crom mode log
   2026-12-16 06:21:55 UTC  (none) -> nominal  start  reached in 48 ms
   2026-12-16 06:21:59 UTC  nominal -> degraded  crom mode set (ana@laptop)  reached in 19 ms
   2026-12-16 06:22:00 UTC  degraded -> safe_stop  rule stale /scan 300ms: nothing new for 301 ms  reached in 46 ms

Each line of the log is a change: when, from which mode to which, **why** (the start, a
person, a rule and what set it off), how it ended and how long it took. ``crom mode set``
waits and says how it went: reached, or not reached and why. Rules only go down, to safer
modes; going back up is always asked for.

**Unknown is a state, not a default.** A rule whose input cannot be read (the status page
of a component, a topic) is *unknown* for that rule only: the other rules are still
evaluated. What an unknown does is the table's choice: ``on_unknown: keep`` (the default)
keeps the mode and says it, in the log of the daemon and in ``crom mode``
(``unknown: rule ...``); ``on_unknown: act`` acts as if the rule's condition held. A rule
that cannot change anything (the system is already in its mode, or a safer one) never
wakes the daemon. The modes manager starts with a handshake, like every watcher (chapter
5): if it fails, ``cromd`` says it and starts it again.

.. code-block:: console

   $ crom restart            # the components put back to work when they fall, and how often
   $ crom clock              # what time it is in the domain, and who says so (chapter 11)
   $ crom ps --json          # one JSON object, for programs

``ps``, ``top``, ``graph``, ``check``, ``clock``, ``mode``, ``blackbox`` and ``trace stats``
take ``--json``. The text and the JSON of a command come from the same answer, so they
always say the same things.

To see that a system reacts as declared, ``crom fault`` makes faults on purpose (a topic
that stops, a slow step, a process killed), only in the processes started with
``CROM_FAULTS=1``.

The same picture from ROS 2
===========================

``ros2 node list``, ``ros2 topic echo``, ``rqt_console`` and RViz see the components too,
through the daemon (chapter 14). The mode of the system is a topic as well: ``ros2 topic
echo /crom/mode``. The ``crom`` commands add what only the machine knows: ages, lateness,
readers' lag, the real schedule.

**What you learned:** which ``crom`` command answers which question, and why looking does
not disturb (except ``topic echo`` and ``topic hz``, which join the topic); how to read
``crom ps`` (states and counters), ``crom top``, ``crom why`` and ``crom graph``; ``crom
check`` before running and ``--live``; the trace (``stats``, ``gantt``, ``hist``,
``record``); the black box; modes, restarts and ``--json``.

.. container:: crom-dark-nav

   :doc:`← Before <ch11_time>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch13_real_time>`
