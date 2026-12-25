8. Seeing what really happens
#############################

Today you look at the messages: ``ros2 topic echo``, ``ros2 topic hz``, RViz. To know when
your code ran and how long it took, you have to measure it and publish it yourself. The
tools of CROM read that straight from the shared memory of the machine, without
subscribing to anything: looking does not change what you look at.

Each tool answers one question. This chapter goes through them in the order you usually
need them, and ends with a table of which one to use for what. The outputs shown are
examples.

``crom ps``: who runs, and how it is doing
==========================================

*The question: is my loop running, at its rate, and in time?*

.. code-block:: console

   $ crom ps
   COMPONENT       WHERE  PID     STATE  IN  OUT  SRV  RETRY  LOST  CYCLE
   /motor          local  495188  alive  0   0    -    0      0     running: 100 Hz, 1210 steps, 0 held, 0 late, 0 skipped, step 190 ns (max 3.8 us) [drives the life cycle]
   /motor:control  local  495188  alive  0   0    -    0      0     running rt80: 500 Hz, 6050 steps, 0 held, 2 late, 0 skipped, step 1.4 us (max 1.3 ms)
   /motor:report   local  495188  alive  0   0    -    0      0     running: 10 Hz, 121 steps, 0 held, 0 late, 0 skipped, step 38 us (max 95 us)
   /motor:ros      local  495188  alive  0   0    -    0      0     running: 100 Hz, 1210 steps, 0 held, 0 late, 0 skipped, step 4.1 us (max 61 us)

You read the columns in chapter 3. ``LOST`` counts the messages a component lost because
their writer overwrote them before it read them (a drain of events, the requests a server
takes, the answers a client takes): a loss is never silent, it is counted here, said in the
log and given to the code (part two). This is everything the text under ``CYCLE`` can say:

.. list-table::
   :header-rows: 1
   :widths: 32 68

   * - What you read
     - What it means
   * - ``running``
     - The last cycle ran its step
   * - ``unconfigured``, ``inactive``, ``finalized``
     - The program is not active: no step runs (chapter 9)
   * - ``held``
     - The last cycle did not run its step, on purpose (chapter 9, and part two)
   * - ``stalled``
     - No cycle finished for much longer than the period: a step that does not return
   * - ``rt80``, after the state
     - The cycles run under real-time scheduling, with that priority (chapter 7)
   * - ``(deactivated: ...)``, after the state
     - A reaction of its schedule took it out of work, and why (chapter 4)
   * - ``(stuck in its step for 3s)``, after the state
     - A step has been running for longer than it may. It goes away when the step ends.
       The watch that finds it sleeps until the next instant a step could be stuck, is
       woken by a step with a shorter limit, and checks again before saying it, so a step
       that ended meanwhile is never left marked
   * - ``steps``, ``held``
     - Cycles that ran their step, and cycles that did not
   * - ``late``
     - Cycles that finished after their deadline
   * - ``skipped``
     - Instants that went by because the step before was still running
   * - ``step ... (max ...)``
     - How long the last step took, and the longest one so far
   * - ``guarded: ...``
     - Waits for a ``Guarded`` state, the longest wait and the longest hold (chapter 6)
   * - ``allocated in steps: N``
     - Allocations made inside real-time steps, only where the program watches them
       (chapter 7). A real-time step must make none
   * - ``[drives the life cycle]``, at the end
     - The line of the thread that called ``run`` (chapter 3)

How to read the example: ``control`` has real time at priority 80 and keeps its rate
(nothing skipped), but two cycles ended after their deadline, and the longest step took
1.3 ms when the usual one takes 1.4 µs. Something made one step a thousand times slower.
``crom ps`` tells you *that* it happened. The trace, below, tells you *when* and *in which
part of the step*.

``crom ps --json`` gives the same to a program, with the times in seconds, the late starts,
the ``role`` of each line, ``lost``, and ``allocations`` (``null`` where the program does
not watch them) besides.

``crom trace``: what ran, and when
==================================

*The question: when did each step run, how regular was it, and which part took the time?*

Every step of every loop of CROM is traced without writing anything, and the marks of
``cycle.span(...)`` too (chapter 4). The last sixteen thousand of each activity are kept
in shared memory, so you can look at what **already happened**:

.. code-block:: console

   $ crom trace stats
   SPAN                   COUNT  HZ     TIME avg  max       p99      PERIOD avg  min       max       LATE max
   /motor:control         2500   500.0  1.4 us    1.30 ms   2.1 us   2.00 ms     1.71 ms   2.29 ms   291.0 us
   /motor:control:filter  2500   500.0  0.9 us    1.29 ms   1.3 us   2.00 ms     1.71 ms   2.29 ms   -
   /motor:ros             500    100.0  4.3 us    61.2 us   18.0 us  10.00 ms    9.82 ms   10.21 ms  188.4 us

One line for each step, named as its line in ``crom ps``, and one for each mark, named
after its step (``...:control:filter``):

.. list-table::
   :header-rows: 1
   :widths: 22 78

   * - Columns
     - What they say
   * - ``COUNT``, ``HZ``
     - How many times it ran in what the trace holds, and how often
   * - ``TIME avg, max, p99``
     - How long it took: on average, the longest, and the time 99 of every 100 stayed
       under. A ``max`` far above the ``p99`` is a rare slow step; a high ``p99`` is a
       step that is slow often
   * - ``PERIOD avg, min, max``
     - The time between two starts. ``min`` and ``max`` close to the period: a regular
       loop. Far apart: jitter
   * - ``LATE max``
     - For steps, the latest start: how long after its instant a cycle began at worst
       (chapter 3)

In the example the slow step is in the mark ``filter`` (its ``max`` is the ``max`` of the
whole step), so that is where to look. The rest of the tool shows the same data in other
ways:

.. code-block:: console

   $ crom trace gantt --seconds 2            # each step along time, one line per span
   $ crom trace hist /motor:control          # how its times are spread
   $ crom trace hist /motor:control --elapsed   # the same for the time between starts

``gantt`` draws one line per span with time from left to right: it is where you see that
a long step of one activity coincides with a late start of another. ``hist`` is the
histogram of one span: a single narrow peak is a predictable step, and a second peak or a
long tail is something that happens only sometimes (an allocation, a cache miss, a
branch of your code).

To keep a trace, or to open it in `Perfetto <https://ui.perfetto.dev>`_:

.. code-block:: console

   $ crom trace record --seconds 10 --out trace.txt
   $ crom trace record --seconds 10 --out trace.json --format perfetto

The first file has one line per span (``name start end``, in nanoseconds), the format of
`YAETS <https://github.com/fmrico/yaets>`_, and ``crom trace stats --file trace.txt`` reads
it back. ``--seconds S`` on the other commands keeps the last ``S`` seconds, and
``--machine robot`` reads the trace of another machine of the system, from your laptop.

Two limits to remember: the trace holds the last 16383 spans of each activity (at 500 Hz
with one mark, about 16 seconds), and it goes away when its cycles end. For what happened
before, record it, or use the black box.

The black box
=============

*The question: what happened, and what happened just before?*

A failure at night on the robot is not something you see live. The black box keeps, once
it is on, what the programs say about themselves: transitions of the life cycle,
reactions, late cycles, stuck steps, messages refused or lost (said at most every ten
seconds), deaths of processes and the warnings of their loggers, each with its instant. The programs only write to shared memory, without system
calls and without waiting, and the daemon puts it on disk. Around each grave event it
keeps a copy apart, an *incident*, with what came just before.

.. code-block:: console

   $ crom blackbox on
   the black box is on for the processes that start from now on; kept in /home/me/.local/state/crom/blackbox/0
   $ crom blackbox --since 1m
   2026-12-16 10:31:02.114  [WARN] [/motor:control] late: 3 cycle(s) over their deadline of 1ms (the worst took 3ms; said at most every 10 s)
   2026-12-16 10:31:02.120  [ERROR] [/motor:control] reaction: deadline: 3 of the last 5 cycles over 1ms: stopped
   $ crom blackbox incidents
   20261216-103102.120-reaction.crombox  412 events  [ERROR] /motor:control: deadline: 3 of the last 5 cycles over 1ms: stopped
   $ crom blackbox show 20261216-1031
   $ crom blackbox mark "it hit the door"

- ``crom blackbox`` shows the events of the last 30 seconds; ``--since`` goes further
  back (``1m``, ``2h``) and ``-f`` follows what comes.
- ``incidents`` lists the incidents kept, and ``show`` what one holds, by its name or the
  start of it.
- ``mark`` is for what the programs cannot know: you saw the robot do something wrong,
  you say so, and an incident is kept around that moment.

It is off unless you turn it on, or the system file asks for it (chapter 14). Note the
first line it prints: it is on **for the processes that start from then on**, so turn it
on before starting your program.

``crom top`` and ``crom why``: the topics
=========================================

*The question: is this topic flowing, and if not, why?*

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
     - Writers and readers: on this machine ``+`` outside it
   * - ``HZ``
     - Publications per second seen on this machine
   * - ``AGE``
     - Time since the last publication
   * - ``SIZE``, ``MEM``
     - Size of the newest message, and the shared memory the topic takes
   * - ``LAG``
     - How many messages the slowest reader is behind

It refreshes every second; ``--once`` prints one table.

.. code-block:: console

   $ crom why /scan
   /scan: problems found
     ! reader /planner is 40 samples behind writer /lidar
     ! writer /lidar has no reader places left (8 of 8): another reader cannot connect
     - type sensor_msgs/msg/LaserScan
     - writer /lidar: 5120 publications, the last one 3 ms ago, 8.2 KiB
     - read by /planner, /rviz [ros2]

``crom why`` is a diagnosis in sentences, problems first (``!``), then facts (``-``):
nobody writing, a writer that is gone, a writer that never published, two ends that
disagree on the type, a reader that falls behind, data from outside that has not arrived.

One thing to know in this first part. The figures of these two tools (rate, age, size,
lag) are **of this machine**: they are read from the shared memory where CROM keeps its
topics. ``/cmd_vel`` and ``/motor/velocity`` belong to your ROS 2 node, so CROM sees them
through the daemon, as it sees any ROS 2 node: who writes and who reads them, with their
types, but without figures, because it does not subscribe. For their rate, ``ros2 topic
hz`` is still the tool. The two examples above are from systems whose topics are written
by CROM components, which is where part two takes you.

The usual tools keep working
============================

All of the above adds to what you already use. Your node is still in ``ros2 node list``,
its topics in ``ros2 topic``, its log messages in ``rqt_console``, as always. The tools of
CROM answer a different question from the one the ROS 2 tools answer: not *what was said*,
but *when the code ran*.

The same views, from a program
==============================

What ``crom`` prints is there for your programs too, as ``--json`` says it, in every language.
A program that has no loop asks with ``crom::system_view("topic list")`` and waits for the
answer. That may take a while, because the other machines are asked too, so it is never done in
a step.

A step asks with a **manager** instead. ``manager.system_view(...)`` returns at once, and a
later step takes the answer when it has come:

.. example:: system_lookout

Start and stop :ex:`talker` while it runs, and it says what changed. The view called ``graph``
is the one for a program that watches the system: its ``ends`` list every end it sees, with
the topic, the component or node, the type, and whether it writes. That is how EasyNav tells
that a node or a topic it depends on is gone.

Which tool for which question
=============================

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - Question
     - Tool
   * - Is my loop running, and at its rate?
     - ``crom ps``: the state, the rate, ``steps`` growing, ``skipped``
   * - Does it finish in time?
     - ``crom ps``: ``late``
   * - Does it have real time?
     - ``crom ps``: ``rt80`` after the state
   * - How long do my callbacks take?
     - ``crom ps``: ``step`` and ``max`` in the line of the ``ros`` activity
   * - How late do its cycles start, and how regular are they?
     - ``crom trace stats``: ``LATE max``, and ``PERIOD min`` and ``max``
   * - Which part of the step takes the time?
     - Marks in the step (chapter 4), then ``crom trace stats`` and ``crom trace hist``
   * - What was running when this cycle was late?
     - ``crom trace gantt``, or a recording opened in Perfetto
   * - Why is it not working?
     - ``crom ps``: the cause after the state; ``crom blackbox`` for what came before
   * - What happened last night?
     - ``crom blackbox incidents`` and ``show``
   * - Is this topic flowing, and who reads it?
     - ``crom top`` and ``crom why`` for the topics of CROM; ``ros2 topic hz`` and
       ``ros2 topic info`` for those of your ROS 2 node
   * - What did the messages say?
     - ``ros2 topic echo``, RViz, ``rqt``: as always
   * - All of it at once, live, in a browser?
     - ``crom manager start``: Crom Manager (appendix :doc:`manager`)

**What you learned:** what each tool answers and how to read it: ``crom ps`` (every word of
its ``CYCLE`` column), ``crom trace`` (statistics, Gantt, histograms, recordings and
Perfetto), the black box and its incidents, ``crom top`` and ``crom why`` and what they
see of a ROS 2 topic, and which tool to pick for which question.
