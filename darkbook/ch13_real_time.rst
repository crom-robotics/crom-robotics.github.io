:nosearch:

Advanced scheduling and real time
#################################

Give each control step a deadline and measure what happens when the
system is busy. Then try the same work with real-time scheduling. A
configured deadline describes when the step must finish. The policy
decides how Linux schedules the thread.

Start with a timing contract
============================

The existing :ex:`relay_cpp` runs every 500 ms. Pass a duration in
milliseconds to make its step take longer. Run a talker as its input,
then compare ``relay_cpp 700`` with the normal relay.

.. code-block:: console

   $ ros2 run crom_examples talker_cpp
   $ ros2 run crom_examples relay_cpp 700
   $ crom ps
   $ crom trace stats

A late start is the delay from release to execution. A deadline miss
means the step finishes after the allowed time from release. A skipped
cycle is a release that passed without running. A held cycle reaches
its release but a condition such as input freshness prevents the step.
CROM resumes on its existing periodic timeline.

The :ex:`rt_metronome` makes the scheduling effect easier to inspect.
Run it once under ordinary scheduling and once requesting real time.
It reports the priority obtained, start delays and skipped cycles.

.. code-block:: console

   $ ros2 run crom_examples rt_metronome
   $ ros2 run crom_examples rt_metronome rt

The ``rt`` mode requests real time if permitted. Check the report for the
actual policy. A small delay in a test run describes that run and workload.

.. example:: rt_metronome

:ref:`Schedule, Cycle and real-time options <api-scheduling>` · :ref:`Reports <api-run>`

Going deeper into deadlines, budgets and watchdogs
==================================================

Declaring the deadline
----------------------

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Activity control("control", crom::every(2ms).deadline(1ms), control_step);

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         control = crom.activity('control', control_step, period=0.002, deadline=0.001)

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         let every = Schedule::every(Duration::from_millis(2));
         let mut control = me.activity("control", every.deadline(Duration::from_millis(1)))?;

   .. tab-item:: Ada
      :sync: ada

      .. code-block:: ada

         Control.Create
           ("control", (Period => 0.002, Deadline => 0.001, others => <>),
            To_Control, Controlling'Access);

   .. tab-item:: TypeScript
      :sync: ts

      .. code-block:: typescript

         const control = run({ hz: 500, name: 'control', deadline: 0.001 }, controlStep);

The Rust, Ada and TypeScript tabs of this chapter are for a program of those languages that
takes its schedule from CROM in the same way (:ref:`activities and executors <dark-independent-activities>` has one, complete). Times are in
seconds in TypeScript, as in Python; a schedule that cannot be (a rate of zero, a deadline
longer than a day) is an error when the run starts, which says what is wrong. So is a time
that is negative, not a number, infinite, or so small that it rounds to zero nanoseconds:
every language converts it with the same rule, in the core.

Without a deadline of its own, the deadline is the period: each step must have finished
before the next one starts. Here we ask for more: that it finishes within 1 ms.

A step that goes over its deadline **is said** on the console, at once and then at most
every ten seconds, and it is counted: ``crom ps`` shows it (``late``) and the report of
``run`` has it (``deadline_misses``).

.. _dark-deadline-reactions:

Reacting
--------

A slow step now and then does not have to be a failure. What usually matters is that it
repeats. The schedule says what to do when it happens several times in the last cycles:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Schedule::every(2ms)
           .deadline(1ms)
           .on_miss(crom::Miss::Stop, 3, 5);   // 3 misses in the last 5 cycles: stop

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         control = crom.activity(
             'control', control_step, period=0.002, deadline=0.001,
             on_miss=('stop', 3, 5))             # 3 misses in the last 5 cycles: stop

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         every.deadline(Duration::from_millis(1))
             .on_miss(Miss::Stop, 3, 5);  // 3 misses in the last 5 cycles: stop

   .. tab-item:: Ada
      :sync: ada

      .. code-block:: ada

         --  3 misses in the last 5 cycles: stop
         (Period => 0.002, Deadline => 0.001,
          On_Miss => Crom.Stop, Miss_After => 3, Miss_Within => 5, others => <>)

   .. tab-item:: TypeScript
      :sync: ts

      .. code-block:: typescript

         run({ hz: 500, name: 'control', deadline: 0.001,
               onMiss: ['stop', 3, 5] }, controlStep);   // 3 misses in the last 5 cycles: stop

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Reaction
     - What happens
   * - ``Miss::Warn`` (``'warn'``)
     - it is said, at most every ten seconds (this is what happens if you say nothing)
   * - ``Miss::Deactivate`` (``'deactivate'``)
     - the program becomes inactive: no step of any of its activities runs until something
       activates it
   * - ``Miss::Fault`` (``'fault'``)
     - the error processing of managed nodes: the ``error`` transition of the life cycle
   * - ``Miss::Stop`` (``'stop'``)
     - the run ends and says why (``crom::Stop::DeadlineMissed``)

The reaction is said as an error on the console, and ``crom ps`` shows its cause next to
the state, for instance ``running (deactivated: deadline: 3 of the last 5 cycles over
1ms)``. The life cycle is the subject of :doc:`the lifecycle chapter <ch06_life_cycle>`.

The same reactions answer other faults the cycles see, each with its own count:

- ``on_stale``: an input that keeps breaking its :ref:`freshness contract <dark-topic-freshness>`.
- ``on_daemon_lost``: the daemon of the machine, ``cromd``, gone for longer than declared
  (3 s if nothing is said; it is said once, and once more when it is back). Components keep
  exchanging data without it, but the link with ROS 2, the modes and the restarts go with
  it. ``.on_daemon_lost(crom::Miss::Stop, 2s)`` in C++ ends the run
  (``crom::Stop::DaemonLost``) for a program that systemd should start again.
- ``on_alloc``: a real-time step that allocates memory (see :ref:`dark-rt-allocations`).

The :ex:`lifecycle_watchdog` example of ``crom_examples`` shows the four reactions. It is written as a
component (:doc:`the component chapter <ch01_getting_ready>`), but its schedule is the one you are reading about:

.. code-block:: console

   $ ros2 run crom_examples lifecycle_watchdog_cpp

A budget
--------

The deadline is when the step must have finished. The budget is how much **computing** the
step itself needs at most:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Schedule::every(2ms).deadline(1ms).budget(300us)

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         crom.activity('control', control_step, period=0.002, deadline=0.001, budget=0.0003)

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         every.deadline(Duration::from_millis(1)).budget(Duration::from_micros(300))

   .. tab-item:: Ada
      :sync: ada

      .. code-block:: ada

         (Period => 0.002, Deadline => 0.001, Budget => 0.0003, others => <>)

   .. tab-item:: TypeScript
      :sync: ts

      .. code-block:: typescript

         run({ hz: 500, name: 'control', deadline: 0.001, budget: 0.0003 }, controlStep);

A step that takes longer than its budget is counted (``budget_overruns``) and said.

Three different times
---------------------

``every(2ms).deadline(1ms).budget(300us)`` says three things that are easy to mix up:

.. list-table::
   :header-rows: 1
   :widths: 18 42 40

   * -
     - What it is
     - Who decides it
   * - ``every(2ms)``
     - The **period**: how often a cycle starts
     - The system: at what rate this has to be controlled
   * - ``deadline(1ms)``
     - The **deadline**: how long the cycle may take to finish, at most, from the moment
       it had to start
     - The problem: how much latency it can stand (the physics, the control loop)
   * - ``budget(300us)``
     - The **budget**: how much computing the step itself needs, at most
     - The code, on that machine: it is your promise of how long it takes

The difference that matters:

- The **deadline** is a requirement from outside: "the order to the motor has to be out
  within 1 ms".
- The **budget** is a property of your code: "my step needs 300 µs of processor".

The response time includes the time your code spends computing, the time
spent waiting for the processor, and interference from other work. The budget
bounds the computation time you declare to the analyzer. The analyzer then
checks whether the resulting worst-case response time fits the deadline.
For a periodic real-time cycle, CROM requires the deadline to be at most the period.

.. code-block:: text

   worst-case response time (R) ≤ deadline (D) ≤ period (T)
                 R              ≤     1 ms     ≤    2 ms

The 300 µs computation budget leaves 700 µs for all other delays when the
step uses its entire budget.

**What CROM uses the deadline for:**

- **Watching.** Every cycle that ends late counts as a ``deadline_misses`` and is said.
- **Knowing it from inside.** ``cycle.deadline_misses()`` and ``cycle.skipped()`` say how many
  cycles ended late, and how many never started, before this one. A step can lower its own
  load (fewer iterations, a coarser map) before a reaction has to stop it.
- **Reacting.** With ``on_miss``, above: stop, deactivate or fault after ``n`` misses in
  the last ``m`` cycles.
- **Finding a stuck step.** After ten times the deadline (next section).
- **Giving the real-time priority.** CROM derives it from the deadline: the shorter, the
  higher (see :ref:`dark-rt-priority`). A deadline shorter than the period
  expresses that the loop must finish before its next release.

Without a deadline of its own, the deadline is the period: the cycle only has to end
before the next one starts.

**What CROM uses the budget for:**

- **Proving, before anything runs,** that all the real-time activities of each processor
  meet their deadlines, if their steps keep the budgets declared. For each one ``crom check`` works out the worst response time
  ``R``: its budget plus what those of higher priority can take from it. And it checks
  that ``R ≤ D``. That is a line like ``C 5ms (budget), T 100ms, D 20ms: R 10ms`` in its
  output (:doc:`system checks <systems>`). Without a budget, ``crom check`` says ``UNKNOWN``: it cannot prove
  anything, and it says what is missing.
- **Warning while it runs.** A step that takes longer than its budget counts as a
  ``budget_overruns`` and is said.

**Why both are needed:**

- A **missed deadline** may not be the fault of your step. Perhaps your code took its
  300 µs, but other work of higher priority held the processor. It is a problem **of the
  system**.
- A **budget overrun** is the fault of your step: it took longer than you promised. And it
  usually warns **before** anything fails. If the step starts taking 600 µs it still
  meets the 1 ms deadline, but the proof of ``crom check`` no longer holds. That warning
  reaches you before the day when, with more load, the missed deadlines begin.

**When to use each:**

- **A deadline**, in any loop where latency matters (control, safety, the chain from a
  sensor to an actuator). Make it shorter than the period when the output has to be ready
  early in the period, or to give the loop more priority.
- **A budget**, in the real-time activities you want to *guarantee*, that is, the ones
  ``crom check`` must be able to prove, and to notice when the code gets slower. It is
  best measured on the robot and not on your computer, because the same step takes a
  different time on each machine. That is why ``budgets:`` in the system file, measured
  on the robot, takes precedence over the ``budget`` of the code.
- **Without real time** (a logger, a user interface) the period is enough, and perhaps a
  deadline if you want to be told when it runs late. A budget adds little there.

A step that does not end
------------------------

A step that hangs (a blocked driver, an endless loop) is worse than a slow one. If it is
still running after ten times its deadline (at least one second), it is said and ``crom
ps`` marks it as stuck. If you prefer the process to end, so that whoever supervises it
starts it again:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Schedule::every(2ms).deadline(1ms).on_stuck(2s, crom::Stuck::Exit)

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         crom.activity('control', control_step, period=0.002, deadline=0.001,
                       on_stuck=(2.0, 'exit'))

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         every.deadline(Duration::from_millis(1)).on_stuck(Duration::from_secs(2), Stuck::Exit)

   .. tab-item:: Ada
      :sync: ada

      .. code-block:: ada

         (Period => 0.002, Deadline => 0.001, Stuck_After => 2.0, On_Stuck => Crom.Stuck_Exit, others => <>)

   .. tab-item:: TypeScript
      :sync: ts

      .. code-block:: typescript

         run({ hz: 500, name: 'control', deadline: 0.001, onStuck: [2, 'exit'] }, controlStep);

The process ends with code 70. The units ``crom deploy`` creates start it again
(:doc:`ch16_deploying`).

See :ref:`dark-span-example` to measure one section of a step and compare
it with the whole step in ``crom trace stats``.

Going deeper into Linux real-time execution
===========================================

Scheduling policy and latency
-----------------------------

A real-time requirement specifies a bound, such as a maximum 50 µs delay
between release and the start of a cycle. Compare the worst observed delay
with that requirement when testing the target.

``SCHED_FIFO`` gives an eligible thread precedence over ordinary work on the
same CPU. Higher-priority work, kernel execution, interrupts and RT
throttling can still delay it. See `Linux scheduling policies
<https://www.man7.org/linux/man-pages/man7/sched.7.html>`_.

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - What it gives
     - What it does not give
   * - An eligible FIFO thread takes precedence over ordinary work on its CPU
     - A shorter step: the code takes what it takes
   * - The memory of the process stays in RAM: no step waits for a page to come back
       from disk
     - A bound on what the step itself does: if it allocates or blocks, it is late all
       the same
   * - An order between the loops of the machine: the most urgent goes first
     - A platform latency bound. Validate PREEMPT_RT and interference on the target.

The other side of the rule matters as much: a real-time step that does not end leaves the
ordinary threads of its processor waiting. A real-time step has to be short and bounded,
and ``on_stuck`` (see :ref:`dark-deadline-reactions`) is there for the day it is not.

Asking for it
-------------

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Activity control(
           "control", crom::every(2ms).deadline(1ms).realtime(crom::Realtime::IfPermitted),
           control_step);

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         let every = Schedule::every(Duration::from_millis(2));
         let mut control = me.activity(
             "control", every.deadline(Duration::from_millis(1)).realtime(Realtime::IfPermitted))?;

   .. tab-item:: Ada
      :sync: ada

      .. code-block:: ada

         Control.Create
           ("control", (Period => 0.002, Deadline => 0.001, Realtime => Crom.If_Permitted, others => <>),
            To_Control, Controlling'Access);

- ``crom::Realtime::IfPermitted``: real time if the system allows it; if not, the activity
  can run with ordinary scheduling. Which of the two it was is in the report of
  ``crom::run`` (``realtime``, the priority, or nothing) and in ``crom ps``.
- ``crom::Realtime::Required``: the activity fails before its first step if
  the required real-time setup fails. The run reports the setup error.
- ``crom::Realtime::Off``: ordinary scheduling, which is what you get if you say nothing.

When the thread of the activity, which CROM makes (:doc:`periodic activities <ch05_activities>`), is about to run its first
cycle, CROM does for it what you would do by hand:

#. It checks that the process may lock its memory, and refuses now if it may not, instead
   of failing somewhere else later.
#. It keeps the memory of the process in RAM, the one there is and the one it takes
   later. This is for the whole process and stays so until it ends.
#. It ties the thread to a processor, if the schedule says ``.cpu(n)``.
#. It puts the thread under the real-time policy of Linux with fixed priorities
   (``SCHED_FIFO``), with the priority that follows from its deadline.

Only that thread is real time. The thread of ``main``, the other activities and the
threads of ROS 2 stay as they were.

Rust, C, C++ and Ada can request the native real-time policy. Python and
TypeScript support scheduled work and deadline monitoring under ordinary
scheduling.

.. _dark-rt-priority:

The priority follows from the deadline
--------------------------------------

Unless you give one (below), the priority follows from the deadline: **the shorter, the
higher**.

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - Deadline
     - Priority
   * - 100 µs or less
     - 90
   * - 1 ms
     - 80
   * - 2 ms
     - 77
   * - 10 ms
     - 70
   * - 100 ms
     - 60
   * - 1 s
     - 50

It is ten less each time the deadline is ten times longer, never above 90 and never below
1. Our ``control`` has a deadline of 1 ms, so it runs at 80. Without ``.deadline(1ms)``
its deadline would be its period, 2 ms, and its priority 77. That is the fourth use of the
deadline described in :ref:`dark-deadline-reactions`.

Why it is done this way:

- **The loop that can wait least goes first.** With fixed priorities, ordering by
  deadline is the classic rule (deadline monotonic): a loop that must finish in 1 ms
  cannot stand behind one that has 100 ms, while the one with 100 ms can let it pass.
- **Every process computes the same.** The priority depends only on the deadline, so two
  loops in two programs written by two people are ordered correctly without anybody
  agreeing on numbers.
- **It can be checked.** Because the priorities follow a rule, ``crom check`` can work
  out, from the declared budgets, whether every real-time loop of a processor meets
  its deadline (:doc:`system checks <systems>`).
- **Priorities above 90 remain available to the platform.** Check actual IRQ
  and system thread priorities on the target.

The report of ``crom::run`` says which priority it ran with (``realtime``), and ``crom
ps`` shows it after the state: ``running rt80: 500 Hz, ...``.

A priority you give
-------------------

Where the integrator has decided the priorities of a processor (other programs, a
driver, an analysis of their own), the schedule takes one: ``.priority(85)`` in C++ and
Rust, ``Priority => 85`` in Ada, from 1 to 90 and only with real time (without it the
schedule is refused). The thread runs with that priority, the report and ``crom ps`` say
it, and its contract carries it, so the description, the seal and ``crom check`` analyse
the system with the priority really used. Without ``priority``, it is the one that follows
from the deadline. Python and TypeScript have no real time and no priority.

One processor for the loop
--------------------------

``.cpu(n)`` ties the cycles to one processor, by its number, with or without real time:

.. code-block:: cpp

   crom::Schedule::every(2ms).deadline(1ms).realtime(crom::Realtime::IfPermitted).cpu(3)

A thread that is not tied is moved by Linux from one processor to another as it sees fit.
Tied, the loop always finds its data where it left it, and it competes only with what
runs on that processor. It also makes the guarantee possible: ``crom check`` proves the
deadlines one processor at a time, so it can only prove the activities that are tied to
one. For the others it gives the load and a warning. A processor the machine does not
have is an error when the run starts.

The system has to allow it
--------------------------

A program may use real time only if the system lets its user do so. Look at:

.. code-block:: console

   $ ulimit -r     # must be 90 or more
   $ ulimit -l     # must be unlimited

The first is the highest real-time priority the user may ask for, and the second how much
memory a process may keep in RAM. On Ubuntu they are set in
``/etc/security/limits.conf`` (``rtprio`` and ``memlock``). With ``Required``, the error
of ``crom::run`` says which of the two is missing and how to allow it. For a robot you
deploy to, ``crom doctor`` checks the real-time limit from your computer and says what to
change (:doc:`ch16_deploying`).

``PREEMPT_RT`` reduces kernel wake-up latency. Test on the deployed
configuration, including power states, CPU placement, IRQs and concurrent
load. ``.cpu(n)`` sets affinity, and the kernel configuration determines
which other work may run there. See `PREEMPT_RT theory
<https://docs.kernel.org/core-api/real-time/theory.html>`_.

Check it
--------

:ex:`rt_metronome` runs a step that does nothing a thousand times per second, and says how late
its cycles started:

.. code-block:: console

   $ ros2 run crom_examples rt_metronome_cpp
   1000 Hz for 5 s...
   Ordinary scheduling
   5000 cycles: latest start 1351 us, longest step 0 us, 2 late, 0 skipped
   $ ros2 run crom_examples rt_metronome_cpp rt
   1000 Hz for 5 s...
   Real time, priority 80
   5000 cycles: latest start 275 us, longest step 0 us, 0 late, 0 skipped

The figures are examples, from a desktop kernel. The priority is 80 because its deadline
is its period, 1 ms. If the second run says ``Real time is not allowed here``, the limits
above are missing. Repeat both under representative load and compare the latest start and the
missed cycles. The example figures describe one test environment.
:ex:`rt_metronome_py` measures ordinary scheduling in Python.

In your own program there are three places to look:

- ``crom ps``: ``running rt80`` means the loop has real time, and plain ``running`` that
  it has not.
- The report of ``crom::run``: ``realtime`` has the priority, or nothing.
- ``crom trace stats`` (:doc:`monitoring <ch12_watching>`): the latest start of the loop, before and after.

You can print the figures you need from each activity after the run. With
the scheduled ``heartbeat`` component from :doc:`ch03_cycles`, use this in
``main`` and include ``<iostream>``:

.. code-block:: cpp

   const auto reports = crom::run(heartbeat);
   for (const auto & report : reports.activities) {
     const auto longest = crom::Duration::from_nanoseconds(report.max_step.count());
     const auto latest = crom::Duration::from_nanoseconds(report.max_late.count());
     std::cout << "Longest step: " << longest.milliseconds() << " ms\n"
               << "Latest start: " << latest.milliseconds() << " ms late\n"
               << "Missed deadlines: " << report.deadline_misses << '\n';
   }

:ref:`Run report fields <api-run>` · :ref:`Duration and clocks <api-clock>`

When a real-time cycle is late, it says why
-------------------------------------------

A real-time cycle that ends after its deadline says so (at once, then at most every ten
seconds), and it says which of three causes explains it. It reads the counters the kernel
keeps of its thread (``/proc/thread-self/schedstat``) only then, never in a step or in a
cycle that was on time:

.. code-block:: text

   ...; its own work took 3.1 ms
   ...; it waited 12 ms for its processor (a thread of more priority, or real-time throttling)
   ...; it was woken 2 ms late (the kernel)

- **Its own work**: the step, or CROM's work between cycles, took the deadline. Look at
  the step (:ref:`dark-trace-spans`).
- **It waited for its processor**: it was ready and did not run. Another real-time thread of
  more priority on that processor, or real-time throttling (by default Linux keeps 50 ms of
  each second for threads that are not real time).
- **It was woken late**: neither; the kernel woke it late. A kernel without ``PREEMPT_RT``
  has a wake-up latency that no program can remove.

The same cause is in the black box and in ``crom ps --json`` (``late_cause``: ``own
work``, ``preempted`` or ``woken late``, and ``late_cause_s``). A cycle without real time,
or where ``/proc`` cannot be read, says the line without a cause.

What a real-time step must not do
---------------------------------

To meet a deadline, bound the delay before the step starts, interference
while it runs and the work it performs. The main sources of delay inside a
step are:

.. list-table::
   :header-rows: 1
   :widths: 30 35 35

   * - A real-time step must not
     - Why
     - What CROM does about it
   * - Wait for somebody else: an answer, a lock held by an ordinary thread, a file, the
       network
     - Whoever it waits for has no real time, so the wait has no bound
     - The calls of CROM that wait are refused inside a step
       (``crom::Status::WouldBlock``), and nothing is sent. :ref:`dark-shared` and
       :ref:`dark-mailbox` let the producer and consumer progress independently.
       A ``Guarded`` uses a lock with priority inheritance.
   * - Allocate memory in every cycle
     - The allocator may take a lock or ask the system for memory, and both take a time
       nobody bounds
     - ``Shared`` and ``Mailbox`` reserve their slots during setup. Account for
       allocations made by the value itself when copied, moved or encoded. See
       :ref:`dark-sharing-details` for the binding-specific storage rules. Allocation
       monitoring counts allocations in the step, and ``on_alloc`` can stop the run.
   * - Touch memory that is not in RAM
     - A page that has to come from disk takes milliseconds
     - The memory of the process is kept in RAM
   * - Run without a bound
     - Every ordinary thread of that processor waits for it
     - The deadline, the budget and ``on_stuck`` (see :ref:`dark-deadline-reactions`) tell you, and
       ``Stuck::Exit`` ends the process

The :ref:`relay tracing example <dark-span-example>` shows how to scope a
span and read its timing. In a real-time step, use a literal name such as
``cycle.span("filter")`` or construct a ``crom::SpanName`` before the run
and keep it alive throughout. Both forms avoid copying the name inside
the step. The ``std::string`` overload copies it and may allocate.

No ``new``, no ``std::string`` that grows, no ``std::cout`` and no calls to ``rclcpp`` in
the real-time loop: that part is yours. That is why, in :ex:`ros2_with_crom`, publishing on
``/motor/velocity`` is done by the ``report`` activity and not by ``control``.

.. _dark-rt-allocations:

Allocations in a real-time step, watched
----------------------------------------

An allocation is the easiest of those to let slip in: a string that grows, a vector that
is copied, a message built in the step. CROM can watch it for you. Link your program with
``libcrom_watch``, one line in CMake:

.. code-block:: cmake

   crom_watch_allocations(motor)

(in Rust, one line in the program: ``#[global_allocator] static ALLOCATOR:
crom::rt::Watching = crom::rt::Watching;``; for a program already built,
``LD_PRELOAD=libcrom_watch.so``). From then on, every ``malloc`` made inside a real-time
step, and so every ``new`` and every container that grows, is counted by its cycle: the
report has it (``allocations``), ``crom ps`` shows it (``allocated in steps: 3``), and it
is said on the console at most every ten seconds. Outside real-time steps nothing is
counted, and the cost is one load and one add per allocation.

What happens when it fails is up to you, as with deadlines: by default it is said and
counted; ``.on_alloc(crom::Miss::Stop)`` ends the run (``crom::Stop::Allocated``), which is
what a test of the loop wants, and ``Fault`` or ``Deactivate`` react as for a missed
deadline. Use it in tests that exercise the allocation behavior of the loop. The Rust :ex:`rt_metronome` watches its steps and says
``0 allocated in real-time steps``.

CROM does not see inside your step anything else that takes time: a lock of your own, a
file, a call into a driver. The figures show those before they hurt: a longest step
(``max``) far from the usual one in ``crom ps``, budget overruns, and the histogram of
``crom trace hist`` with a long tail.

Topics read in real time
------------------------

Real-time outputs use fixed storage prepared before the step. An input reading
an elastic writer makes at most 16 attempts and can keep its previous sample if
it cannot read a new one. The input counts that event as busy and still applies
its freshness contract. Ask for ``wait_free`` on the input if it must refuse
writers that cannot support wait-free reads. This is a separate choice from
requiring the scheduler. See :ref:`dark-topic-storage`.
