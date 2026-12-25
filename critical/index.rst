Critical systems and CROM
#########################

A robot that moves near people, carries a load or drives on a road is a critical system:
some of its failures are not bugs to fix in the next release, they are accidents. Such a
system has to answer questions that a demo never asks. *How late can this command be?
What happens if this sensor stops? Can this process take another one down with it? Will
the same input give the same output tomorrow?*

ROS 2 is where robot software lives today, and CROM is built to keep it there. What CROM
adds is a way of running your code in which those questions have answers. The answers are
given by the middleware and checked by it, so each programmer does not have to write
them.

This page goes through each guarantee: what it is, how CROM provides it, what happens when
it is broken, and how you see it with the tools. The :doc:`Book <../book/index>` teaches
the same things step by step, with programs.

.. contents:: On this page
   :local:
   :depth: 1

Where the guarantees apply
==========================

There are two ways to use CROM, and they give different things:

.. list-table::
   :header-rows: 1
   :widths: 22 39 39

   * -
     - Activities inside a ROS 2 program
     - A CROM component
   * - What it is
     - An ``rclcpp`` or ``rclpy`` program keeps its node, and gives some of its code to
       CROM to run on a schedule
     - A participant that reads and writes its topics through CROM, and is a node of the
       ROS 2 graph
   * - Time
     - Fixed rate, deadlines, reactions, budgets, real time, traces, the life cycle
     - The same
   * - Data
     - It arrives in the callbacks of ROS 2. Your code stamps it and decides whether it is
       recent enough
     - A picture of the inputs per cycle, freshness contracts kept by CROM, shared memory
   * - Repeatable runs
     - The loops repeat; the data from callbacks follows the timing of the executor
     - Yes: an order between components, and replays in lockstep

So the guarantees about **time** are there from the first activity you add to a node you
already have. The guarantees about **data** and **repeatability** need the component,
because they depend on CROM carrying the data. The sections below say which is which.

Time is explicit, and it is checked
===================================

Your code does not wait for a callback. It **hands its loop to CROM**: you give a *step*
and a *schedule*, and CROM runs the step in a thread it makes.

.. code-block:: cpp

   crom::Activity control(
     "control", crom::every(2ms).deadline(1ms).realtime(crom::Realtime::IfPermitted).inputs(order_reader),
     [&](crom::Cycle & cycle) {/* ... */});

That one line of schedule carries most of what follows.

A fixed rate, without drift
---------------------------

- **What it is.** The cycles start at fixed instants: 0, 2, 4, 6 ms. A step that takes
  more or less does not move the next ones, so the error does not add up.
- **How.** The instants are those of the schedule, not "one period after the step
  ended". CROM wakes the thread for each one.
- **When it is broken.** A step so long that it eats the next cycle makes that cycle
  *skipped*. It is counted, and it is not run later in a burst: the schedule keeps its
  phase. A cycle that starts late is measured.
- **How you see it.** ``crom ps`` shows the rate, the steps and the ``skipped`` cycles of
  every activity while it runs. The report of the run gives the latest start
  (``max_late``) and the longest step (``max_step``). ``crom trace stats`` shows how
  regular the period really was.

Deadlines, and a reaction when they are missed
----------------------------------------------

- **What it is.** The deadline is how long a cycle may take to finish, from the instant it
  had to start. If none is declared, it is the period.
- **How.** CROM measures every cycle. Nothing has to be written in the step.
- **When it is broken.** The cycle is counted as late and it is said on the console, at
  once and then at most every ten seconds. The schedule can ask for more, after a number
  of misses in the last cycles. One slow cycle need not be a fault; three of the last five
  usually is:

  .. list-table::
     :header-rows: 1
     :widths: 22 78

     * - Reaction
       - What happens
     * - warn
       - It is said, at most every ten seconds. This is the default.
     * - deactivate
       - The component goes to inactive: no step runs until something activates it.
     * - fault
       - The error processing of a ROS 2 managed node: its code for the ``error``
         transition runs.
     * - stop
       - The run ends, and says why.

  The same reactions exist for a number of cycles in a row held by a stale input
  (``on_stale``).
- **How you see it.** ``crom ps`` counts the ``late`` cycles and shows the cause of a
  reaction next to the state: ``running (deactivated: deadline: 3 of the last 5 cycles
  over 10ms)``. The reaction is an error on the console, and the black box keeps it.

Deadlines only count on the clock of the system. When a simulator or a recording drives
the time, it says nothing of how long the computing takes.

Budgets, and a proof before anything runs
-----------------------------------------

- **What it is.** The budget is how much computing the step itself needs, at most. The
  deadline is a requirement from outside ("the order must be out within 1 ms"). The budget
  is a property of your code on that machine ("my step needs 300 µs").
- **How.** With the budgets, ``crom check`` works out, for each processor, the worst
  response time of every real-time activity: its own budget, plus what the activities of
  higher or equal priority can take from it, plus the longest section of a guarded state
  that an activity of lower priority can hold (its blocking, B), the jitter of its
  activation on that machine (J, ``timing: jitter`` in the system file) and the cost of a
  switch to it and back (``timing: switch``). It fits if that time is at most the deadline.
  Without ``timing:``, ``crom check`` says the times leave jitter and switches out.

  .. code-block:: text

         processor 0 of this_computer: 2 real-time activities, utilization 0.10
           /camera  C 5ms (budget), T 100ms, D 20ms: R 10ms
           /smoother  C 5ms (budget), T 100ms, D 20ms: R 10ms
       ! processor 3 of robot: utilization 1.20 (more than 1): /a 6ms/10ms, /b 3ms/5ms
       ~ /x of robot: not proven: its cost is not known (Schedule::budget, budgets: in the file)

  The budget comes from the code (``.budget(...)`` in the schedule) or, better, from
  ``budgets:`` in the system file, measured on the robot: the same step takes a different
  time on each machine.
- **When it is broken.** Before running: an activity whose response time is longer than
  its deadline is an error of ``crom check`` (``FAIL``), with the numbers. One without a budget
  is ``UNKNOWN`` ("not proven: its cost is not known"): a warning, or an error if its contract
  declares rigor. While running: a step that takes longer than its budget is
  counted (``budget_overruns``) and said. It usually warns before any deadline is missed,
  because the proof stops holding before the margin is gone.
- **How you see it.** ``crom check`` before the system starts, and ``crom check --live``
  on the running system, where it uses the longest step seen so far (a measure, not a
  guarantee); a real-time cycle seen starting later than the jitter declared for its machine
  is a warning there: the response times are optimistic.

Only activities tied to a processor (``.cpu(n)``) can be proved. For the others Linux
decides where they run, and ``crom check`` gives the utilization and a warning.
:doc:`../book/ch04_deadlines` explains period, deadline and budget side by side.

A step that does not end
------------------------

- **What it is.** A step that hangs (a blocked driver, an endless loop) is worse than a
  slow one: no later cycle runs, so no deadline of a later cycle is ever counted.
- **How.** One thread per process watches the steps in progress. It starts with a
  handshake: a component whose watcher cannot start is not made, so nothing is left
  unwatched without an error. It sleeps until the next step is due, and a new step with a
  shorter threshold wakes it.
- **When it is broken.** A step still running after ten times its deadline (at least one
  second) is said. With ``on_stuck`` the schedule sets the time and can end the process
  instead, with exit code 70, so that whoever supervises it starts it again. The units
  that ``crom deploy`` writes do. A component stuck in its step also counts as *lost* for
  the modes of the system (below).
- **How you see it.** ``crom ps`` shows ``(stuck in its step for 3s)`` next to the state.
- **Its limit.** The watcher is an ordinary thread: while real-time tasks that never yield
  hold every processor it may run on, it has no bound. Keep a processor free of real-time
  work. The `detection table of the safety manual
  <safety-manual.html#what-crom-detects-and-how-soon>`_ gives, for this and every other
  mechanism, its threshold, how often it looks and the scheduling it depends on.

Nothing that watches or decides for others fails in silence: the watcher, each thread of
an activity, the modes and the restarts of the daemon answer *ready* or *failed* before
the program goes on, and a failure is an error of the start, not a line in a log. Every
wait has a deadline. What cannot be read is *unknown*, never taken as fine: an age that
cannot be measured is not zero.

Real time, with priorities that follow from the deadlines
---------------------------------------------------------

- **What it is.** The thread of the activity runs under the real-time scheduling of Linux,
  so the ordinary programs of the machine do not delay it.
- **How.** It is asked for in the schedule. The priority is not chosen by hand. It follows
  from the deadline, the shorter the higher: 1 ms is priority 80, 10 ms is 70, 100 ms is
  60. The rule is the same in every process, so the loops of a whole system are ordered
  the same way without anybody agreeing on numbers. The memory of the process is kept in
  RAM, and ``.cpu(n)`` ties the cycles to one processor. A real-time cycle also makes the
  topics it writes *fixed*: their memory is reserved whole before it starts and never
  grows.
- **When it is broken.** If the system does not allow real time, ``Realtime::Required``
  fails with an error that says what to change (``ulimit -r``, ``ulimit -l``), and
  ``Realtime::IfPermitted`` goes on with ordinary scheduling and says so. It never
  pretends.
- **Who joins does not cost the loop.** When writers and readers come and go, one thread
  per process, the *discoverer*, sleeps until the domain changes, reads it and maps what
  is new. A real-time loop only swaps in the table it prepared, between cycles: no system
  call, no allocation, whatever the size of the domain. A real-time input reads a writer
  that gives it help (a *fixed* topic): an elastic writer of an input of a cycle that
  requires real time is refused when it connects, and said otherwise; ``crom check`` names
  the pair before anything runs.
- **How you see it.** ``crom ps`` shows ``running rt80``. ``crom doctor`` checks what the
  machine allows. The :ex:`rt_metronome` example measures how late the cycles start, with and
  without real time.

Real time is offered in Rust, C++, Ada and C. Python and TypeScript keep the schedule and
their deadlines are watched, but they are never real time: expect a jitter of the order of
a millisecond.

A step never waits for somebody else
------------------------------------

- **What it is.** A loop has a pace to keep. A server that is slow to answer must not take
  it away.
- **How.** The calls that wait (asking a service and waiting for the answer, waiting for a
  goal of an action to end) are refused inside a step. CROM refuses them, it is not a
  convention. The step asks in one cycle and looks at the answer in the ones that follow,
  as it reads any input.
- **When it is broken.** The call returns an error (``crom::Status::WouldBlock`` in C++)
  that says what to use instead. Nothing blocks.

Between the activities of one program there are no locks to write either. ``Shared``
carries the latest value of something (one writer, nobody waits). ``Mailbox`` carries
notices, in order, each once, and sending never waits. ``Guarded`` holds state too large to
copy; its lock inherits priority, so a real-time step waits only for the section of the
other activity, never for whatever else runs. ``crom ps`` shows how long each activity
waited for it. The most it is held is declared, in the code (``max_hold``) or in the system
file (``sections:``, which wins): ``crom check`` counts it as the blocking of the activities
of higher priority, and a longer hold is counted (``hold_overruns``) and said. Without it,
an activity that waits for it is ``UNKNOWN`` in ``crom check``. If a step panics or throws
in the middle of an update, the state is *poisoned*: every use is refused (``Poisoned``) until its owner
calls ``recover``, which checks or rebuilds it and says so. A half-written state is never
read as if it were whole.

A data path that does not allocate
----------------------------------

- **What it is.** In steady state, reading and writing a topic, taking the picture of a
  cycle, publishing the status and tracing the step reserve no memory and make no system
  call. Waiting for the next cycle is the only call a cycle makes.
- **How it is kept.** Two tests run thousands of cycles. One counts every allocation and
  the other every system call of the thread, and they fail on the first one, also while
  readers join and leave and writers are replaced.
- **Your step, watched.** Not allocating in your own real-time step is your business, and
  CROM watches it where asked: with its allocator in Rust (one line,
  ``crom::rt::Watching``) or with ``libcrom_watch`` in C, C++ and Ada
  (``crom_watch_allocations(<target>)`` in CMake, or ``LD_PRELOAD``), every allocation
  inside a real-time step is counted (``allocations`` in the report, ``crom ps``) and said,
  and ``on_alloc`` can fault the component or stop the run (``Stop::Allocated``) instead.
  Python and Ada still allocate when they read messages with strings or sequences.

On a laptop with a ``PREEMPT_RT`` kernel, the cycles of a loop at 1 kHz started at most
about half a millisecond late in a minute, idle or loaded. That is the latency
``cyclictest`` measures on the same machine without CROM: CROM adds nothing measurable to
it. The figure that counts is the one on
your robot, and ``crom_bench_wcet`` (package ``crom_bench``) measures it there.

Data you can trust
==================

These guarantees are of the CROM component: they hold for the data that CROM carries. In a
ROS 2 program with activities, the data arrives through the callbacks of the node, and the
step decides on its age itself (:doc:`../book/ch05_border`).

A picture per cycle
-------------------

- **What it is.** When a cycle begins, CROM takes a picture of the inputs of the
  component. During the step they do not change.
- **Why.** Two reads of one input in one step never disagree, and a pose and a scan read
  in the same step belong to the same instant of the program. The step reasons about one
  moment, whatever is published meanwhile.
- **How you see it.** There is nothing to see, and that is the point: there is no
  callback that can run in the middle.

Freshness contracts
-------------------

.. code-block:: cpp

   auto scan = component.connect_in<crom::sensor_msgs::msg::LaserScan>("/scan");
   auto cmd = component.connect_out<crom::geometry_msgs::msg::Twist>("/cmd_vel");
   scan.set_max_age(150ms);

   const auto report = component.run(
     crom::hz(100.0), crom::Inputs(scan), [&](crom::Cycle & cycle) {
       const auto * reading = scan.get();      // never null here: the contract says so
       cmd.set(compute(*reading, cycle.now()));
     });

- **What it is.** An input declares how old its value may be.
- **How.** CROM checks it before each step, by the clock of the domain, on the value the
  step will read: a value is accepted whole (its bytes, its information, its expiry) or
  not at all. A sample that does not decode, or fails its check, is refused and counted
  (``refused()``): the input keeps what it had, with *its* age and expiry, so an expired
  command never comes back to life. A stamp from the future (later than now by more than
  the uncertainty of the clock) is not fresh: it is an invalid time, holds the cycle as a
  stale input does, and is counted (``invalid_times()``). When the time of the domain
  starts again, every input forgets its freshness until a sample of the new time comes.
- **When it is broken.** The step **does not run**: the cycle is *held* and counted. The
  program has no check for it, so it cannot forget it. A controller that needs a scan
  newer than 150 ms cannot compute a command from an older one; with nobody commanding,
  the robot brakes. After a number of held cycles in a row, ``on_stale`` reacts as for
  deadlines: warn, deactivate, fault or stop.
- **How you see it.** ``crom ps`` shows the cycle as ``held`` and counts the held cycles.
  ``crom why <topic>`` says what is the matter with the topic: nobody writing, a writer
  that is gone, a writer that never published.
- **Before it runs.** ``crom check`` compares each contract with the writer of its topic:
  a ``max_age`` below the period of the writer can never be met and is an error; one below
  its period plus its deadline is a warning, because the value is too old whenever the
  writer runs late.

The latest value, or every message
----------------------------------

A topic holds its **latest value**, with no queue. A reader that is slower than its writer
sees the newest value, not a backlog. That is what state needs: a scan, an odometry, a
velocity command. For a controller, CROM gives the newest command, not a backlog.

For events and requests, where every message counts, an output keeps its last messages
(``history``) and a reader drains them, in order. The writer still never waits: when the
history is full the oldest go. **A loss is never silent**: each message drained says how
many of its writer were lost just before it (``SampleInfo.lost``), the input counts them
(``lost()``), and ``crom ps`` shows them per component (``LOST``).

Services follow the same rule. Each client is answered on its own topic, so the traffic of
other clients never costs it an answer. A client that calls more often than its history
holds without looking is told ``Lost`` by its next ``take``, not left to time out; and when
it calls faster than its server takes, the server tells it which requests were lost.

Memory that is known
--------------------

- **What it is.** Every topic takes its memory when it is made. By default it takes what
  its type needs and grows if a larger message comes. Declared *fixed*, it is reserved
  whole and never grows.
- **When it is broken.** A message that does not fit in a fixed topic is refused with an
  error that gives both sizes, and nothing is published. Nothing half written is ever
  read. A shared memory that is full is an error when the topic is made, never a process
  killed when it writes.
- **Before it runs.** ``crom check`` adds up the memory of every output, per process and
  per machine, and says when it does not fit. An output of a real-time activity whose type
  has no largest size and no declared capacity is an error.

Types and bytes that are checked
--------------------------------

- **Types.** Messages carry the type identity of ROS 2. A writer of another type on the
  same topic is an error for its readers, not silent garbage, and ``crom check`` says it
  before anything runs.
- **Checked messages.** Freshness says whether a value is recent. It does not say whether
  its bytes are the ones that were written. With integrity declared for a topic, each
  message carries a CRC-32C of its topic, number, stamp, length and bytes, and a reader
  refuses what does not match: a byte changed by a faulty process, a message damaged on
  the network, one whose writer does not sign. What is refused is as if it had not come.
  It is counted, said and kept in the black box, and if it goes on the freshness contract
  reacts as to a topic that stops. It is off unless declared. ``crom topic info`` says
  what each reader refused.

Determinism
===========

Components in a fixed order
---------------------------

- **What it is.** Several components of a process run one after the other, in the order
  the program gives, in every cycle: a chain, one activity with a step of each.
- **Why.** Each one takes the picture of its inputs right before its own step, so data
  crosses the whole chain sensor → filter → controller in one cycle. The order never
  depends on which thread wakes up first. Each component can still go at a rate of its
  own, kept without drift.
- **Between processes.** The order can be declared in the system file instead
  (``schedule:``), without touching the code: each process starts at its offset in the
  period. ``crom check`` says whether it fits and bounds the chains with it.
- **How you see it.** ``crom ps`` shows the place of each one (``[chain rt]``, ``[order
  sense_to_drive #2, +20 ms]``), and ``crom trace gantt`` draws what ran and when.

A bound for a chain
-------------------

A chain is a path of data (``/scan`` → the controller → ``/cmd_vel``) with the longest it
may take, declared in the system file. ``crom check`` bounds it with the period and the
deadline of each component on the path, or with the response time where it knows it, and
fails when the bound is over the limit. A component without cycles, or in Python or
TypeScript, cannot be bounded, and it says so.

One clock for the whole system
------------------------------

- **What it is.** The time of the application is the clock of its domain, a page of shared
  memory that every component reads. It is the clock of the system, or of a simulator, or
  of a recording, for every component at once. There is nothing to set in each one.
- **What follows from it.** Cycles are instants of that time: a component at 100 Hz runs a
  hundred times per second of simulation, and not at all while it is paused. Freshness is
  judged by that time, so pausing a simulator makes no data stale. Deadlines are still
  measured on the wall, because computing takes what it takes.
- **When time is reset** (a simulator that starts again, a recording played from its
  start) every component is told: cycles start afresh and transforms of the old time are
  forgotten.
- **How you see it.** ``crom clock`` says who gives the time.

Replays that repeat, in lockstep
--------------------------------

- **What it is.** In *lockstep*, the source of time advances instant by instant and waits
  for the components. The cycles due at an instant run one at a time, in the order of the
  names of their components, and time goes on only when all of them have ended.
- **Why.** What a component computes then depends on what it is given, not on the load of
  the machine or on which process woke up first, as long as its own code is deterministic
  (no threads, random seeds or wall clock of its own). A failure seen once can be seen
  again, for reproducible testing.
- **How.** ``crom bag play --lockstep`` plays a recording that way, as fast as the
  components can follow or as slowly as they need. ``crom clock pin gazebo`` drives a
  world of Gazebo the same way: simulated time never gets ahead of the cycles, however
  slow the machine.
- **When it is broken.** A component that does not answer is named, and time does not go
  on without it.
- **Who takes part.** The components that hand their loop to CROM. A program with a loop
  of its own still goes by itself.

Fault containment and failures
==============================

- **Each writer owns its memory**, and readers map it read-only. On Linux 5.1 or newer the
  memory of a topic is sealed by its writer when it is made: the kernel lets no other
  process write it or change its size. A mistake in one component cannot corrupt the data
  of another one. Containment stops at what the processes share: the user (a hostile
  process of the same user can do anything that user can), the kernel, memory and
  processors (:doc:`guarantees`).
- **A reader never blocks a writer.** A slow or stopped reader does not make anybody wait.
- **A crash stays where it happened.** When a component dies, even with ``kill -9``, the
  daemon removes it from the graph, frees what it held and deletes its records within a
  fraction of a second (under 100 ms with the daemon, under 500 ms without it, measured
  in tests). The other writers and readers of its topics are not disturbed. A
  reader keeps the last value and can tell that it has no writer any more.
- **The daemon is not in the data path.** Components of a machine keep exchanging data if
  ``cromd`` stops. The link with ROS 2, the cleaning up, the modes and the restarts wait
  for it. Every cycle reads its beat in shared memory, without a system call: a daemon
  silent for 3 s is said, and ``on_daemon_lost`` can take any reaction instead (stopping
  the run with ``DaemonLost``, for example). A change of mode asked meanwhile fails at once.
- **Private by default.** The shared memory of a system belongs to the user who runs it:
  no other user of the machine can read, write or prepare it. Components open no network
  connections. Only the daemon does, so there is one place where what leaves and enters
  the machine is decided.

You can try the third one in a minute: :doc:`../getting_started/index`, "Break things".

A system that degrades on purpose
=================================

A failure that is contained still leaves a robot without one of its parts. What the whole
system does then is declared in the system file. It is not programmed in each component.

Modes
-----

.. code-block:: yaml

   modes:
     nominal:
       active: [/lidar, /camera, /pilot]
       parameters:
         /pilot:
           max_speed: 1.0
     degraded:
       active: [/lidar, /pilot]
       parameters:
         /pilot:
           max_speed: 0.3
     safe_stop:
       active: [/stopper]
     within: 500ms             # what a change may take
     when:                     # by themselves, only towards safer modes
       lost /camera: degraded
       stale /scan 300ms: safe_stop

- **What it is.** A mode says which components are active and which parameters they take.
  The rules go to a safer mode when a component is *lost* (its process gone, not active
  any more, or stuck in its step) or a topic is *stale*.
- **How.** The daemon makes each change whole and in order: first it deactivates what
  leaves, then it sets the parameters, then it activates what enters, whoever writes
  before whoever reads. All within the time limit. The components need nothing for this:
  they are taken through their life cycle and given parameters.
- **When it is broken.** A change that fails (a transition refused, a parameter refused,
  the time) goes to the fallback of the mode, and from there down to the safe mode, saying
  why. Rules only go down. Going back up is asked for, by a person or by a program. A rule
  whose input cannot be read is *unknown*, for that rule only: the others are still
  evaluated, and ``on_unknown`` says what it does (``keep``, the default, keeps the mode and
  says so; ``act`` acts as if it held).
- **Before it runs.** ``crom check`` proves that every mode has what its components need:
  every input with a freshness contract has a writer that is active in that mode.
- **How you see it.** ``crom mode`` says the mode and why, ``crom mode log`` every change
  with its cause and how long it took, and the mode is on the topic ``/crom/mode`` for
  components and ROS 2 nodes.

What falls is put back to work
------------------------------

``restart:`` in the system file gives each component how many restarts it may have in a
window of time, and how long its process has to come back. A component that a reaction
took out of work is taken through its life cycle again by the daemon. A process that died
is started again by systemd, limited by the same numbers. Past its restarts, the component
is lost: it is said as an incident, and the rules of the modes take over. What somebody
took out of work on purpose is left alone. ``crom restart`` and ``crom ps`` say how many
restarts each had.

Faults on purpose
-----------------

Reactions are only proven if the faults happen. ``crom fault`` makes them happen, when
wanted and the same way each time: a topic that loses messages, stops, arrives late or
corrupted; a component whose steps take longer, one that never ends, a process killed;
the time that starts again. Only the components that accept faults apply them
(``CROM_FAULTS=1``): on a robot that did not declare it, there is no way to inject one.

Systems that start and stop as one
==================================

Every component that hands its loop to CROM has the life cycle of a ROS 2 managed node
(unconfigured, inactive, active, finalized), and its step only runs while it is active.
CROM enforces that; it is not left to the component. A ROS 2 program with activities has
it too: the thread that calls ``run`` looks after it.

Components can form a **group** with one life cycle, each with its own code for the
transitions:

- **Going up, all or none.** The leader goes first and then the others, in their order. If
  one refuses, those that already went are taken back, in reverse order: nothing is left
  half configured.
- **Going down, always.** The group first stops starting steps and waits for the ones in
  progress, in every thread. Then the members go down in reverse order. No code for a
  transition ever runs during a step of its group. And the group goes down whoever
  refuses: stopping a robot cannot depend on one component agreeing.
- **A fault is not a refusal.** A refusal is said explicitly: ``false``, or
  ``Err(crom::refuse("why"))`` in Rust. Code for a transition that fails (an exception, any
  other ``Err`` or a panic in Rust) goes where ROS 2 sends it, the error processing: the
  transition is not made, and the component (its group, followers first) receives
  ``error``. Its code for ``error`` decides: accepted, the component is unconfigured;
  refused or failed again, it is finalized for good, and no run takes it further until it
  is made anew. The run that drives it ends with that error, instead of waiting for ever
  in a state nobody can leave.

In EasyNav on CROM, the controller is the last to go up and the first to go down: the
robot is braked before anything else is touched.

The transitions can be asked from outside with ``crom lifecycle``, and with ``ros2
lifecycle`` for a component written to be driven. They are answered between cycles, never
inside a step.

Threads you do not write
========================

A program that does several things at several paces declares **activities** and **chains**,
and CROM makes the threads, gives them their priorities and stops them together. The ports
given to an activity are **its own**: its outputs are written from its step only. From
anywhere else it is an error (``crom::Status::Activity``), not a race. No step of any of
them runs while a transition is made.

So there is exactly one place where each piece of your code runs, and CROM checks it. In a
ROS 2 program the executor is one more activity: the callbacks of the node run in its
steps, at its rate, and a callback that takes 30 ms delays that activity and not the
control loop (:doc:`../book/ch03_first_loop`).

Checked before it starts
========================

Much of the above is checked while it runs. ``crom check`` checks what it can before
anything does. Every program of CROM, in any language, says what it declares without
running (``CROM_DESCRIBE=1``): its components, cycles, topics, types, contracts and
parameters. ``crom check`` asks every process of the system file and says whether they fit
together:

.. code-block:: console

   $ crom check
   crom check: 4 components in 5 processes (not described: camera)
     ! /chatter has 2 writers (/talker, /talker2): add it to multi: if that is meant
     ! /controller reads /odom with max_age 50ms: /base writes it every 100ms, so it is often older
     ~ process lidar: ended with code 1 before saying what it declares: cannot open /dev/ttyUSB0
       chain scan_to_cmd (/scan → /controller → /cmd_vel): at most 15ms (limit 30ms)
   2 errors, 1 warning

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - It checks
     - What is an error
   * - Writers and servers
     - Something read that nobody writes, or called that nobody serves, unless it is said
       to come from outside
   * - Types
     - Two types, or two definitions, under one name
   * - One writer per topic
     - Two writers of a topic that was not declared to have several
   * - Freshness
     - A ``max_age`` below the period of its writer
   * - Chains
     - A path of data whose bound is over its limit, or cannot be bounded
   * - Real time
     - An activity whose response time is longer than its deadline; a processor used over
       100 %; with rigor declared, a response that cannot be proven (``UNKNOWN``); a
       real-time input that requires real time and reads an elastic writer
   * - Parameters
     - A value of another type or out of range; a required parameter nobody gives
   * - Memory
     - More shared memory than the machine has
   * - Modes
     - A mode in which a component lacks the writer of an input with a contract

A process that is not a CROM program, or that fails to describe itself, is a warning. It
is never hidden.

**One contract, from the code to the verdict.** What a cycle asks of its execution (period
or what wakes it, deadline, budget, real time, processors, guarded states, its ports, its
reactions) is one *execution contract*, built once by the core when the cycle is made. The
runtime runs it, the description writes it, and ``crom check`` reads it into the same type:
the three cannot disagree. The analysis gives a verdict per property: ``PASS``, ``FAIL``,
``UNKNOWN`` (saying what is missing) or ``NA``. Outside its model it says ``UNKNOWN``, never
a number: a sporadic activity with no least gap, a guarded state whose users were not all
declared, a lock shared across processors, a deadline longer than the period, a chain through
a stage whose response is not proven or across machines without ``network:``. No deadline is
invented: an activity woken by data with neither a deadline nor ``at_most`` has none, and
its response is ``UNKNOWN``. A declared deadline is never printed as a proven bound.

**A sealed system.** ``crom check --seal`` writes what it checked, with a fingerprint, and
``crom seal`` makes a domain run only that. A component, a port or a type that is not in
the seal is refused when it is made, with why, and nothing is rewired. ``crom ps`` says
whether everything sealed runs. A seal that was edited refuses everything new: closed,
never open by mistake.

The seal covers the contracts too: a binary whose period, real time, deadline, ``max_age``
or reactions changed does not match what was checked, and its cycle does not start.

This is strict only when declared. ``crom deploy`` runs ``crom check`` first. A contract
that declares rigor (``realtime: Required``, a deadline with ``on_miss``, ``chains:``,
``closed: true``) turns the ``FAIL`` and ``UNKNOWN`` of its properties into errors, which
stop the deploy, and a closed system does not start; without it they are advice. :doc:`../book/ch14_system` shows a system file and its check.

You can see what happens
========================

A system that cannot be observed cannot be trusted. In CROM:

- **Every step is traced**, always, in a ring of shared memory that costs the component a
  few words per step and no system call. A step can mark stretches of its own with a name.
  ``crom trace`` turns that into figures, a picture along time and histograms, or a file
  for Perfetto.
- **The state of every cycle is visible from outside** while it runs: rate, steps, held,
  late and skipped cycles, step times, a step that does not return.
- **Looking does not disturb.** ``crom ps``, ``crom top``, ``crom graph`` and ``crom why``
  read shared memory. They subscribe to nothing, take no reader place and copy no data.
- **A program can look too.** In any language, a supervisor reads the life cycle and the
  cycles of another component, and the rate and age of a topic without subscribing to it.

The black box
-------------

When a robot did something it should not have, the question is what happened in the
seconds before.

- **What it is.** With ``blackbox:`` in the system file (or ``crom blackbox on``), CROM
  keeps what its components and its daemon said about themselves: transitions, reactions,
  late cycles, stuck steps, faults, changes of mode, processes that died, warnings of the
  loggers. It does not keep the data of the topics; a recording does that.
- **How.** A component only writes into a ring in shared memory, with no system call in
  the step. The daemon puts it on disk: what is new every second, and a warning or worse
  at once, so that what happened right before a crash is there. Something grave makes an
  *incident*: a copy of what came before is kept apart.
- **How you see it.** ``crom blackbox --since 1m`` and ``crom blackbox incidents``:

  .. code-block:: console

     $ crom blackbox --since 1m
     2026-12-16 10:31:02.114  [WARN] [/pilot] late: 3 cycle(s) over their deadline of 10ms (the worst took 14ms; said at most every 10 s)
     2026-12-16 10:31:02.120  [ERROR] [/pilot] reaction: deadline: 3 of the last 10 cycles over 10ms: deactivated
     2026-12-16 10:31:02.131  [ERROR] [cromd] mode: nominal -> safe_stop (rule lost /pilot): reached in 4 ms

It is off unless declared.

From the desk to the robot
==========================

What runs on the robot should be what was checked on the desk.

- **Deploying, as a transaction.** ``crom deploy`` takes the workspace to the computer of
  the robot, runs it there as services of systemd, checks that the new release comes up
  (five seconds steady, on a monotonic clock), and goes back to the release before when it
  does not. The switch is one program on the robot that writes a journal before each step,
  so a switch cut by a lost connection or a reboot is finished or undone by the next
  ``crom deploy``, ``crom deploy status`` or the boot. Going back is checked like a deploy,
  and its outcome is said as it is: *restored*, *failed* or *unknown*. A stop is read back
  from systemd, never assumed. The robot needs neither ROS 2 nor CROM installed.
- **Signed releases: what is signed is what runs.** The manifest of a release lists every
  file of its tree as it is on the robot after building (``install/``, ``src/``, scripts,
  units), with its hash, and is signed. A verifier installed with the daemon, outside the
  releases, checks it before anything of the release is sourced or run, at each start: a
  changed or an added file is refused, and stops the release in a system that declares
  rigor. The packages of the environment come from its lock file: its digest is recorded,
  not signed.
- **An operator console that tells the truth.** Crom Manager shows the age of everything it
  shows: no data, or data older than its window, is *unknown*, never healthy. A deploy from
  it has a deadline; its result is the state read back from the robot, and a contradiction is
  shown as such. A change is sent only to the server and domain it was confirmed for.
- **Known contents.** The same sources give the same binaries wherever they are built (the
  CI builds CROM twice and compares), and ``crom sbom`` writes what a system is made of as
  an SPDX document.
- **A secured network.** Off by default, and one step to turn on: ``crom security enable``
  (or ``security: on`` when deploying) gives each machine a certificate, and the router
  and the nodes of ``rmw_zenoh`` use mutual TLS. A node without a certificate does not get
  in. A machine can also say which names leave it and which enter, and ``access:`` what
  each other machine may publish, subscribe, call and rewire.

:doc:`../book/deploying` has all of it.

How CROM itself is built
========================

- **A core in Rust**, memory safe, with a C interface as the stable boundary underneath
  every other language. No panic and no exception crosses it; every argument is checked.
  Everything is implemented once, in the core: the languages only adapt it.
- **Unsafe code kept small, in known places, and only going down.** The ``crom`` crate,
  the daemon, the command and the crates of names, interfaces and formats forbid it.
  ``unsafe`` is confined to three crates: the shared-memory store (four modules: the
  system calls, the mapped memory, seen only through checked accessors, its layout, and
  the allocator that watches real-time steps), the C interface and the binding of Zenoh.
  The C interface converts every pointer it receives once, at its entry, into
  safe types. Every crate has a budget of ``unsafe`` that CI enforces: it may only go
  down, and every exception is written down with its reason. What runs without the
  operating system is checked with Miri.
- **Few dependencies.** The core uses one third-party crate, vendored, and builds offline
  with the oldest Rust it supports (1.75).
- **Tested for the bad cases.** The store and the ring of the mailbox are model checked
  (against a reference, and every interleaving with ``loom``). The code of every language
  is tested against messages serialised by ROS 2 and against corrupted ones. The C
  interface and the C++ tests run under AddressSanitizer, UBSan and ThreadSanitizer. The
  parsers of CDR, ``.msg`` files and YAML, the C interface and the recordings are fuzzed,
  and Miri runs every week. A stress bench takes CROM to its limits (thousands of topics,
  processes killed at random, writers that come and go, hours of soak, real time under
  load, two machines) and checks that no message is torn, no loss goes uncounted and no
  call goes unanswered. Every branch and condition of the safety core is tested
  or excused one by one, measured in CI. The core is also built for ARM and tested there
  under emulation.
- **Five languages, one model.** Rust, C++, Python, Ada and TypeScript. Ada, a language
  with a long history in critical software, is a first-class citizen. Python and
  TypeScript are for what is not real time: tools, supervision, interfaces.

Evidence for certification
==========================

CROM is designed to be certifiable and does not claim a certificate: the safety case of a
system is made by whoever builds it, for its own hazards and under its own standard (ISO
13849, ISO 10218, ISO 13482 or another). What CROM contributes to it is written down and
checked, with IEC 61508-3 as the reference and SIL 2 as the target of the evidence:

- **A hazard analysis of its safety core** (the shared-memory store, the cycle and its
  ports, the modes, the supervised restart and the C interface): the hazards, the unsafe
  control actions that lead to them (STPA), the failure modes of each module (FMEA), the
  requirements that control them, and the assumptions the system around CROM must make
  true. Each requirement points to the code that implements it and to the tests that
  verify it, and a test of CROM checks the whole chain on every run: a failure mode without
  a requirement, a requirement without code or without a test, is a failed build. The
  document is generated from that data: :doc:`safety-analysis`.
- **A safety manual**: what CROM guarantees, the assumptions of use with how each one is
  covered (by ``crom check``, by the runtime, or as the integrator's duty) and what happens
  when it does not hold, what it detects and how soon, what it does not detect, how to
  configure a system for safety, and how to integrate a safety function, with a checklist
  for commissioning: :doc:`safety-manual`.
- **Confidence in the tools**: what ``crom generate``, ``crom check`` and ``crom deploy``
  can get wrong and how it would be found. Every rule of ``crom check`` has a test that makes
  it fire.
- **Coverage of the safety core**: every branch and condition tested, or excused with its
  reason.
- **A threat model** for what crosses the network: :doc:`threat-model`.

CROM 1.0 is the middleware of nominal control with verified contracts, not the safety
path. A safety function stays outside it: in the reference architecture of the
`safety manual <safety-manual.html#integrating-a-safety-function>`_, an independent
supervisor and an arbiter with its own time base apply only commands that are valid,
unexpired and intact, and take the robot to its safe output when they stop. CROM gives it
expiring commands that cannot be revived, freshness contracts and their reactions, modes
with a safe mode, end-to-end integrity, and watchers that never fail in silence. :doc:`guarantees` sums up what
CROM guarantees, under which conditions, and what it does not provide, and
:doc:`maturity` what is stable in each language.

.. toctree::
   :hidden:

   guarantees
   maturity
   safety-manual
   safety-analysis
   threat-model

What is not there yet
=====================

CROM is young, and honest about it. Not there yet:

- a safety path inside CROM: a command lease checked by its receiver, a token of a cycle
  completed in time (so that the output of a cycle that failed is never applied), the
  physical effect of the safe mode acknowledged, and a campaign of fault-tolerant time
  intervals on a robot with a real supervisor. They come after 1.0;
- redundancy (voting, a hot standby);
- temporal partitioning: budgets are checked and overruns are said, but a step is not
  stopped when it uses more processor than it declared;
- admission of components by the resources they need, and a deny-by-default access
  profile for connected systems;
- certifiable operating systems. CROM runs on Linux;
- a black box that also keeps the data of the topics;
- restricting what each component of the same user may read;
- the measure of real time on a robot, not only on a laptop;
- access control per topic between machines;
- separate authorities for TLS and for the releases.

Follow the progress on :repo:`GitHub <CROM>`.
