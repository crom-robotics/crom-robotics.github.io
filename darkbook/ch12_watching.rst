:nosearch:

Inspect timing and data flow
############################

Run the talker and the relay from :doc:`ch13_real_time`. Use ``crom ps``
to see whether the relay is releasing and finishing its steps, then
``crom top`` to inspect publication rates and sample age.

.. code-block:: console

   $ ros2 run crom_examples talker_cpp
   $ ros2 run crom_examples relay_cpp
   $ crom ps
   $ crom top

Stop the talker. Once the relay's freshness contract expires, its held
count grows. ``crom why /chatter`` shows the disappearance of its writer.
Use :doc:`systems` to examine the declarations before a run and
:doc:`modes` to configure reactions that affect more than one component.

:ref:`Inspection API <api-system>` · :ref:`Trace spans <api-span>`

.. _dark-span-example:

Measure one part of a step
==========================

CROM traces the whole relay step. To see where it spends its time, mark a
block inside the step with a **span**. The C++ relay already does this
around its optional delay. The command-line argument sets ``work_`` in
milliseconds.

.. code-block:: cpp

   if (work_ > 0ms) {
     const auto working = cycle.span("work");
     std::this_thread::sleep_for(work_);
   }

The span starts when ``cycle.span("work")`` creates ``working``. At the
closing brace, C++ destroys ``working`` and CROM records the interval.
Keep the span object alive for the whole block you want to measure.
In this example the relay forwards the message before the span begins.

Start the talker again if you stopped it. Restart the C++ relay with a
120 ms delay. This artificial delay makes the span easy to spot.

.. code-block:: console

   $ ros2 run crom_examples relay_cpp 120

While both programs are running, inspect the last two seconds in another
terminal. Here are the relay rows from one run.

.. code-block:: console

   $ crom trace stats --seconds 2
   SPAN               COUNT  HZ   TIME avg   max        p99        PERIOD avg  min        max        LATE max
   /relay             4      2.0  0.5 us     0.6 us     0.6 us     499.99 ms   499.94 ms  500.02 ms  143.9 us
   /relay:relay       4      2.0  120.14 ms  120.17 ms  120.17 ms  500.03 ms   499.93 ms  500.13 ms  163.2 us
   /relay:relay:work  4      2.0  120.09 ms  120.11 ms  120.11 ms  500.03 ms   499.94 ms  500.14 ms  -

Compare ``TIME avg`` for ``/relay:relay``, the complete application step,
and ``/relay:relay:work``, the marked block. Here both are close to 120 ms,
so the delay accounts for most of the step. The ``/relay`` row is the
component's internal lifecycle driver. The span measures elapsed time,
including time spent asleep or preempted. ``LATE max`` on the application
step reports how late it started. See :ref:`dark-trace-spans` for
timelines and histograms and :ref:`api-span` for the other bindings.

Going deeper into runtime observation
=====================================

Why looking does not disturb
----------------------------

A component that gives its cycles to CROM writes its own figures in shared memory as it
goes: how many steps, how many held or late, how long the last one took. Writing them makes
no system call. ``crom ps`` reads those figures without the component noticing. The same
holds for ``top``, ``graph``, ``why`` and ``trace``: they read the shared memory and the
records of the domain. They **do not subscribe**, **do not take a reader place** and **do
not copy data**. So:

- the answer is immediate: nothing has to arrive first;
- a topic is not sent to the network because you looked at it (:doc:`ch14_ros2`);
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
--------------------------

.. code-block:: console

   $ crom ps
   COMPONENT    WHERE         PID     STATE  IN  OUT  SRV  RETRY  CYCLE
   /relay       local         495201  alive  1   1    -    0      running: 2.0 Hz, 9 steps, 1 held, 0 withheld, 0 late, 0 skipped, step 24 us (max 34 us)
   /talker      local         495216  alive  0   1    -    0      running: 2.0 Hz, 10 steps, 0 held, 0 withheld, 0 late, 0 skipped, step 32 us (max 47 us)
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

``CYCLE`` shows the work managed by the CROM scheduler (:doc:`ch13_real_time`).
For scheduled work, the entry starts with the state of the cycles:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - It says
     - It means
   * - ``running``
     - the last cycle ran its step
   * - ``held``
     - the last cycle did not: an input has no data recent enough for its contract, or a
       mandatory input is missing (:doc:`ch13_real_time`). The component is fine; what it
       reads is not
   * - ``withheld``
     - the last cycle did not because its life cycle had it: a transition, a change of
       parameters or work in quiet (:doc:`ch06_life_cycle`). Normal operation
   * - ``serving``
     - an event loop (the executor of ROS 2 spun by ``crom_ros2``): no schedule, no cycles
   * - ``unconfigured``, ``inactive``, ``finalized``
     - the component is not active: its step does not run (:doc:`ch06_life_cycle`)
   * - ``stalled``
     - no cycle finished for much longer than the period: a step that does not return
   * - ``rt80``, after the state
     - the cycles run under real-time scheduling, with that priority (:doc:`ch13_real_time`)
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
   * - ``steps``, ``held``, ``withheld``
     - cycles that ran their step, cycles held by a broken contract, and cycles given to the
       life cycle
   * - ``late``
     - cycles that finished after their deadline
   * - ``skipped``
     - scheduled cycles that never started, because the ones before took too long
   * - ``step 24 us (max 34 us)``
     - how long the last step took, and the longest one
   * - ``allocated in steps: 0``
     - allocations made inside real-time steps, only where the process watches them
       (``crom::rt::Watching``, ``libcrom_watch``, :doc:`ch13_real_time`); a real-time step must make
       none

A healthy line says ``running``, a rate close to the one declared, and ``late`` and
``skipped`` that do not grow. ``held`` that grows points to the input, not to the component:
ask ``crom why`` about the topic it reads. ``late`` that grows with a short ``step`` means
the step started late: something else had the processor (:doc:`ch13_real_time`). ``late`` with a long
``step`` is the step itself.

A line can end with a mark in brackets: ``[chain rt]`` for a step of the chain ``rt``, and
``[drives the life cycle]`` for the cycles that make the transitions of a run of activities
and chains (:doc:`ch05_activities`). For an activity that shares a ``Guarded`` state, ``crom ps`` also
shows how often it waited for it, and the longest wait and hold; a hold longer than the
most declared for it (``max_hold``) is counted and said. When the system has modes,
restarts or a seal (:doc:`ch16_deploying`), ``crom ps`` says each in a first line of its own.

The lists are what a ROS 2 user expects:

.. code-block:: console

   $ crom node list
   $ crom topic list -t
   $ crom topic info /chatter   # type, writers and readers, the memory of each writer
   $ crom service list -t
   $ crom action list -t
   $ crom lifecycle list

How the data flows: ``crom top`` and ``crom why``
-------------------------------------------------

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
keep their messages (events, :doc:`subscribing`): a topic of state holds its latest value, and a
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
----------------------------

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

.. _dark-trace-spans:

What ran, and when: ``crom trace``
----------------------------------

Every step of a component that gives its cycles to CROM is traced at the
cost of a few words in shared memory and no system call. The same trace
holds the intervals you mark with ``span()`` (see :ref:`dark-span-example`).
Each component keeps its last 16383 spans. New records overwrite old ones.

The columns in ``crom trace stats`` answer three questions:

.. list-table::
   :header-rows: 1
   :widths: 24 76

   * - Columns
     - The question
   * - ``TIME avg``, ``max``, ``p99``
     - **How long does it take?** The average elapsed time, the longest
       recorded interval, and the 99th percentile
   * - ``PERIOD avg``, ``min``, ``max``
     - **How regular is it?** The time between two starts. Compare the
       shortest and longest observed intervals with the expected period
   * - ``LATE max``
     - **How late did it start?** For steps only: the latest start after its instant. It
       can include waiting for the processor

Inspect the same relay on a timeline, then look at the spread of durations
for the marked block or the intervals between starts of the application step.

.. code-block:: console

   $ crom trace gantt --seconds 2 --width 55
   /relay             |             ▏             ▏             ▏            ▏|
   /relay:relay       |███▎         ▏███▏         ▎███          ▌██▌          |
   /relay:relay:work  |███▎         ▏███▏         ▎███          ▌██▌          |
   ...
   $ crom trace hist /relay:relay:work --seconds 2
   $ crom trace hist /relay:relay --elapsed --seconds 2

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
-----------------------------------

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
the system file (:doc:`ch16_deploying`).

What the programs say: the log
------------------------------

A component logs with ``info``, ``warn``, ``error``, ``debug`` and ``fatal`` (a
``logger()`` taken before the run in Rust, ``Log_Info`` and the rest in Ada,
``crom_log`` in C). A program without a component logs as the process: ``crom::info``,
``crom.info``, ``crom::process::info``, ``Crom.Log_Info`` without a component, ``info``
of ``@crom/node``, ``crom_log(NULL, ...)``; the process appears in the ROS 2 graph as a
node named as the program. Every line goes to the console in the format of ROS 2, to
``/rosout`` and to the black box. ``CROM_LOG_LEVEL`` (``debug``, ``info``, ``warn``,
``error``, ``fatal``) sets the first level, and ``set_log_level`` changes it.

A step never writes the console itself. Its line is made in a fixed buffer and put in a
queue of the process, with no allocation and no system call; the thread ``crom-console``
writes it. When the console cannot keep up the queue fills, a line is lost and counted
instead of holding the step, the next line says how many, and ``crom ps`` shows
``console lines lost: N``. A line over 1 KB is cut and ends with ``[cut]``. So log in a
step, and never print there: ``print`` and ``std::cout`` write from the step's thread and
can block it.

Resource use, fault experiments and audits
------------------------------------------

Inspect CPU and shared-memory use with ``crom usage``. Record a baseline
before changing the schedule or the transport configuration. Use
``crom fault`` in a test deployment to exercise a known delay or missing
publication and compare the result with your deadline, age and mode rules.
The feature must be enabled in the system configuration. In the simple
talker/relay exercise you can also stop the talker to exercise freshness
without enabling fault injection.

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom usage`

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom fault`

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom audit`
