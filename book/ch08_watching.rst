Seeing what really happens
##########################

Start with the command that answers your question. ``crom ps`` shows whether an
activity is running and meeting its timing targets. ``crom trace`` shows when
its steps ran. ``crom top`` lists active topics and rates, and ``crom why``
explains the state of a single topic.

.. code-block:: console

   $ crom ps
   $ crom trace stats

Open the commands while you run the periodic talker. Compare step count, late
starts and skipped cycles before changing the schedule. The full command and
option list is at the end of the Book.

:ref:`System and inspection API <api-system>` · :doc:`Command reference <cli>`

Going deeper into monitoring and traces
=======================================

``crom ps``: who runs, and how it is doing
------------------------------------------

*The question: is my loop running, at its rate, and in time?*

.. code-block:: console

   $ crom ps
   COMPONENT       WHERE  PID     STATE  IN  OUT  SRV  RETRY  LOST  CYCLE
   /motor          local  495188  alive  0   0    -    0      0     running: 100 Hz, 1210 steps, 0 held, 0 withheld, 0 late, 0 skipped, step 190 ns (max 3.8 us) [drives the life cycle]
   /motor:control  local  495188  alive  0   0    -    0      0     running rt80: 500 Hz, 6050 steps, 0 held, 0 withheld, 2 late, 0 skipped, step 1.4 us (max 1.3 ms)
   /motor:report   local  495188  alive  0   0    -    0      0     running: 10 Hz, 121 steps, 0 held, 0 withheld, 0 late, 0 skipped, step 38 us (max 95 us)
   /motor:rclcpp   local  495188  alive  0   0    -    0      0     serving: events, no schedule [rclcpp executor, event-driven, 1 node]

``LOST`` counts detected gaps in retained topic, request and answer histories.
Use the following fields to diagnose a cycle:

.. list-table::
   :header-rows: 1
   :widths: 32 68

   * - What you read
     - What it means
   * - ``running``
     - The last cycle ran its step
   * - ``unconfigured``, ``inactive``, ``finalized``
     - The program is not active: no step runs (:doc:`the lifecycle chapter <ch09_life_cycle>`)
   * - ``held``
     - The last cycle did not run its step because a contract broke: an input too old for
       its :ref:`freshness contract <topic-freshness>`, or a mandatory input missing. A fault
       of what it reads
   * - ``withheld``
     - The last cycle did not run its step because the life cycle had it: a transition, a
       change of parameters or work in quiet under way (:doc:`ch09_life_cycle`). Normal
       operation, not a warning
   * - ``serving``
     - An event loop, such as the executor of ROS 2 that ``crom_ros2`` spins: no schedule
       and no cycles to count, never ``stalled`` however quiet
   * - ``stalled``
     - No cycle finished for much longer than the period: a step that does not return
   * - ``rt80``, after the state
     - The cycles run under real-time scheduling, with that priority (:doc:`real-time scheduling <ch07_real_time>`)
   * - ``(deactivated: ...)``, after the state
     - A reaction of its schedule took it out of work, and why (:doc:`deadlines and reactions <ch04_deadlines>`)
   * - ``(stuck in its step for 3s)``, after the state
     - A step has been running for longer than it may. It goes away when the step ends.
       The watch that finds it sleeps until the next instant a step could be stuck, is
       woken by a step with a shorter limit, and checks again before saying it, so a step
       that ended meanwhile is never left marked
   * - ``steps``, ``held``, ``withheld``
     - Cycles that ran their step; cycles held by a broken contract; cycles given to the
       life cycle. ``on_stale``, the health on the map of ``crom graph`` and the description read only ``held``
   * - ``late``
     - Cycles that finished after their deadline
   * - ``skipped``
     - Instants that went by because the step before was still running
   * - ``step ... (max ...)``
     - How long the last step took, and the longest one so far
   * - ``guarded: ...``
     - Waits for a ``Guarded`` state, the longest wait and the longest hold (:ref:`guarded-state`)
   * - ``allocated in steps: N``
     - Allocations made inside real-time steps, only where the program watches them
       (:doc:`real-time scheduling <ch07_real_time>`). A real-time step must make none
   * - ``[drives the life cycle]``, at the end
     - The line of the thread that called ``run`` (:doc:`periodic activities <ch03_first_loop>`)

How to read the example: ``control`` has real time at priority 80 and keeps its rate
(nothing skipped), but two cycles ended after their deadline, and the longest step took
1.3 ms when the usual one takes 1.4 µs. Something made one step a thousand times slower.
``crom ps`` tells you *that* it happened. The trace, below, tells you *when* and *in which
part of the step*.

``crom ps --json`` gives the same to a program, with the times in seconds, the late starts,
the ``role`` of each line, ``lost``, ``held`` and ``withheld``, ``console_lost``,
``late_cause`` and ``late_cause_s`` (:doc:`ch07_real_time`), and ``allocations`` (``null``
where the program does not watch them) besides.

``crom trace``: what ran, and when
----------------------------------

*The question: when did each step run, how regular was it, and which part took the time?*

Every step of every loop of CROM is traced without writing anything, and the marks of
``cycle.span(...)`` too (:doc:`deadlines and reactions <ch04_deadlines>`). The last sixteen thousand of each activity are kept
in shared memory, so you can look at what **already happened**:

.. code-block:: console

   $ crom trace stats
   SPAN                   COUNT  HZ     TIME avg  max       p99      PERIOD avg  min       max       LATE max
   /motor:control         2500   500.0  1.4 us    1.30 ms   2.1 us   2.00 ms     1.71 ms   2.29 ms   291.0 us
   /motor:control:filter  2500   500.0  0.9 us    1.29 ms   1.3 us   2.00 ms     1.71 ms   2.29 ms   -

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
       (:doc:`periodic activities <ch03_first_loop>`)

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

.. _trace-spans:

Marking stretches of a step
---------------------------

:ref:`Signatures by language <api-span>`

Every step is traced without writing anything. If you want to know which part of a step
takes the time, mark it:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         void control_step(crom::Cycle & cycle)
         {
           {
             auto span = cycle.span("filter");
             filter();
           }
           auto span = cycle.span("command");
           command();
         }

      Each mark lasts until its value is destroyed.

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         def control_step(cycle):
             with cycle.span('filter'):
                 filter()
             with cycle.span('command'):
                 command()

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         // In the step:
         {
             let _filtering = ctx.span("filter");
             filter();
         }
         let _commanding = ctx.span("command");
         command();

      Each mark lasts until its value is dropped.

   .. tab-item:: TypeScript
      :sync: ts

      .. code-block:: typescript

         function controlStep(cycle: Cycle): void {
           cycle.span('filter', () => filter());
           cycle.span('command', () => command());
         }

      The mark lasts as long as the function given to ``span``; if it returns a promise,
      until the promise settles.

``crom trace`` (:doc:`monitoring <ch08_watching>`) shows the steps and their marks.

The black box
-------------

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

It is off unless you turn it on, or the system file asks for it (:doc:`system checks <ch14_system>`). Note the
first line it prints: it is on **for the processes that start from then on**, so turn it
on before starting your program.

``crom top`` and ``crom why``: the topics
-----------------------------------------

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

Rate, age, size and lag come from CROM topic statistics. For a ROS 2
publisher that CROM only sees in the graph, these tools show its endpoints
and type. Measure that publisher's rate with ``ros2 topic hz``.

Application logs
----------------

*The question: what did my program say, and when?*

A component says things with its logger, as a ROS 2 node does: ``info``, ``warn``,
``error``, ``debug`` and ``fatal`` on the component in C++, Python and TypeScript
(``info("I heard: [%s]", text)`` in C++, ``printf``-like), a ``logger()`` taken before
the run in Rust (``log.info(...)``), ``Log_Info`` and the rest in Ada, ``crom_log`` in C.
Each line goes to the console in the format of ROS 2, to ``/rosout`` (every component
opens it when it is made, so ``ros2 node list`` sees it at once, unless the program is
given ``--disable-rosout-logs``) and to the black box.
The level is ``info`` unless ``CROM_LOG_LEVEL`` says ``debug``, ``warn``, ``error`` or
``fatal``; ``set_log_level`` changes it from the program.

A program without a component of its own, such as the motor of :doc:`ch03_first_loop`,
says things **as the process**: ``crom::info(...)`` and the other levels in C++,
``crom.info(...)`` in Python, ``crom::process::info(...)`` in Rust, ``Crom.Log_Info (...)``
without a component in Ada, ``info(...)`` of ``@crom/node`` in TypeScript, and a ``NULL``
component to ``crom_log`` in C. The process appears in the graph of ROS 2 as a node named
as the program, and its lines go to the console, to ``/rosout`` and to the black box as a
component's do.

**Log in a step, never print.** A line said in a step, also a real-time one, is written in
a fixed buffer and put in a queue of the process: no allocation, no system call, no wait.
A thread of CROM, ``crom-console``, writes the queue to the standard error in order. A
console slower than the program (a pipe nobody reads, a loaded disk) never holds a step:
when the queue is full the line is lost and counted, the next line says how many were
lost, and ``crom ps`` shows ``console lines lost: N`` (``console_lost`` in ``--json``). A
line longer than 1 KB is cut and ends with ``[cut]``. The queue is emptied when the
process ends in order. ``printf``, ``std::cout`` and ``print`` write the console from the
step's own thread and can block it; the examples of CROM print only in ``main``, before
and after the run.

The same views, from a program
------------------------------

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

Rehearse a failure
==================

Use a separate test domain and deliberately opt the processes in to
``CROM_FAULTS=1``. For example, on a simulated system with a scan freshness
contract, pause the test writer and inspect whether the consumer holds its
step. Keep the fault duration finite.

.. code-block:: console

   $ crom fault /scan stop 2s
   $ crom fault list
   $ crom ps
   $ crom audit

The audit trail records management operations; the black box preserves events
around an incident. The :doc:`command reference <cli>` lists the other fault
types and the lifecycle of the settings.

Which tool for which question
-----------------------------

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
     - ``crom ps`` shows where they run as ``serving``, with no step times; to measure
       them, run them with ``spin_at``: ``step`` and ``max`` in the line of ``rclcpp_spin``
   * - How late do its cycles start, and how regular are they?
     - ``crom trace stats``: ``LATE max``, and ``PERIOD min`` and ``max``
   * - Which part of the step takes the time?
     - :ref:`trace-spans`, then ``crom trace stats`` and ``crom trace hist``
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
   * - Inspect a run in a browser
     - :doc:`manager`

.. _monitoring-command-options:

Monitoring command options
==========================

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## Two kinds of information
   :until-section: ## `crom remap`

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom fault`
   :until-section: ## `crom node list`, `crom topic list`, `crom topic info`

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom trace`

Black box configuration
=======================

.. crom-section:: /_external/CROM/docs/deploy.md
   :from-section: ## A black box: `blackbox:`
