:nosearch:

13. Real time
#############

A cycle at 1 kHz on an ordinary Linux machine starts late whenever something else needs the
processor: a compilation, a browser, the kernel itself. **Real-time scheduling** puts the
cycles of a component before the ordinary programs of the machine. In CROM it is one line,
and the priority is not chosen by hand.

A metronome
===========

A step that does nothing, a thousand times per second, and then how late the cycles
started:

.. example:: rt_metronome

.. code-block:: console

   $ ros2 run crom_examples rt_metronome
   1000 Hz for 5 s...
   Ordinary scheduling
   5000 cycles: latest start 1351 us, longest step 0 us, 2 late, 0 skipped

   $ ros2 run crom_examples rt_metronome rt
   1000 Hz for 5 s...
   Real time, priority 80
   5000 cycles: latest start 275 us, longest step 0 us, 0 late, 0 skipped
   0 allocated in real-time steps

The step is the same and takes the same time. What changed is how long it waited for the
processor: 1.3 ms at worst without real time, more than a whole period, and 0.3 ms with it.
The difference grows with a busy machine: start a compilation and run both again
(``metronome rt 20`` runs for 20 seconds). Where the system does not allow real time, the
program says so and goes on with ordinary scheduling:

.. code-block:: text

   Real time is not allowed here (see `ulimit -r` and `ulimit -l`): ordinary scheduling

What real time is, and what it is not
=====================================

Real time is not speed. A real-time step computes exactly as fast as before. Real time is
about **who gets the processor, and when**: under ordinary scheduling Linux shares the
processor among all programs as it sees fit; under real-time scheduling a thread with a
priority runs before every ordinary program, and before every real-time thread of lower
priority, until it has nothing to do.

When a schedule asks for real time, CROM does four things to the thread that runs its
cycles, before the first one:

.. list-table::
   :header-rows: 1
   :widths: 24 38 38

   * - What
     - What CROM does
     - Why
   * - The policy
     - puts the thread under fixed-priority real-time scheduling (``SCHED_FIFO``)
     - an ordinary program can no longer take the processor from the step
   * - The priority
     - derives it from the deadline of the cycles (next section)
     - nobody keeps a table of priorities, and every process orders its cycles the same way
   * - The memory
     - locks the memory of the process in RAM
     - a page that has to be brought from disk in the middle of a step is a missed deadline
   * - The outputs
     - takes all the memory of the topics the cycles write, once
     - growing a topic reserves memory and makes system calls, which a step must not do

And one more, if asked: ``cpu(n)`` ties the cycles to one processor.

What real time does **not** do:

- It does not make a slow step fast. A step of 3 ms in a period of 2 ms is late with any
  priority.
- It does not protect the machine from the step. A real-time step that never ends keeps its
  processor from everything below it. That is why there are rules for such a step, below.
- It does not bound, by itself, how late a cycle can start. That is the latency of the
  machine: the kernel and the hardware. On the desktop kernel of the runs above the latest
  start was 275 µs. A ``PREEMPT_RT`` kernel is made to keep that latency bounded when the
  machine is loaded: on a laptop with the ``PREEMPT_RT`` kernel of Ubuntu, one minute at
  1 kHz with 15 of its 16 cores under stress, the latest start was about half a millisecond,
  the same that ``cyclictest`` measures for that machine alone. CROM adds nothing measurable
  to it. What counts in the end is the figure on the robot itself, with its own load.

Priorities from deadlines
=========================

The priority follows from the **deadline** of the cycle (by default, its period): the
shorter the deadline, the higher the priority.

.. list-table::
   :header-rows: 1
   :widths: 40 30

   * - Deadline
     - Priority
   * - 100 µs or less
     - 90
   * - 1 ms
     - 80
   * - 5 ms (a loop at 200 Hz)
     - 73
   * - 10 ms
     - 70
   * - 100 ms
     - 60
   * - 1 s
     - 50

Each tenfold longer deadline is ten less. The metronome runs at 1000 Hz, so its deadline is
1 ms and its priority 80.

Why this rule, and not a number you choose?

- **The deadline is what says how urgent the work is.** When two cycles want the processor
  at once, the one that must finish sooner should go first: the other has more time to
  wait. A motor loop that must answer in 1 ms goes before a localizer that has 20.
- **Every process computes the same.** The rule needs no table and no agreement: two
  programs written by different people, in different languages, are ordered correctly
  against each other without knowing of each other.
- **It can be reasoned about.** Because the priorities follow from what was declared,
  ``crom check`` knows them before anything runs, and can prove that the cycles fit (the
  last section of this chapter).

A deadline shorter than the period is therefore also the way to say "this loop is urgent":
a control loop at 500 Hz with ``deadline(1ms)`` gets priority 80, not the 77 of its 2 ms
period.

CROM never asks for more than 90: above are the threads of the kernel, which a component
must not starve. ``crom ps`` shows the cycle as ``running rt80``, and the report of the run
has the priority it ran with.

Asking for it
=============

There are two ways to ask, and they differ in what happens when the system says no:

.. list-table::
   :header-rows: 1
   :widths: 22 39 39

   * -
     - If the system does not allow it
     - Use it for
   * - *required*
     - the run does not start, and the error says what is missing
     - a robot, where running without real time would be a fault nobody sees
   * - *if permitted*
     - it runs anyway with ordinary scheduling, and the report says it was not real time
     - programs that must also run on a laptop, in a container, in tests

The system has to allow two things:

- **Real-time priorities**: ``ulimit -r`` must be 90 or more (or the program has the
  ``CAP_SYS_NICE`` capability).
- **Locked memory**: ``ulimit -l`` must be ``unlimited``. With a limit, locking would make
  some later allocation fail far from its cause, so CROM refuses at the start instead.

On Ubuntu both are set in ``/etc/security/limits.conf``. On a robot, ``crom doctor`` says
whether its user may, and what to change (chapter 16).

``cpu(n)`` on the schedule ties the cycles to processor ``n``. It also works without real
time. Tied cycles do not move between processors, and a processor can be kept apart for
them. It is also what lets ``crom check`` prove something, as shown below. A processor that
cannot be had ends the run with an error before its first cycle.

Real time is offered in Rust, C++, Ada and C. Python and TypeScript are never real time,
and real-time scheduling is not offered in them. :ex:`rt_metronome_py` shows what to expect of
Python: a jitter of the order of a millisecond.

What a real-time step must not do
=================================

A real-time step holds its processor until it ends. So it must not wait, and it must not
run without end. Each row below is something that makes a step wait, and what CROM does
about it:

.. list-table::
   :header-rows: 1
   :widths: 26 74

   * - A step must not
     - What CROM does
   * - wait for somebody else
     - Inside a step, the calls that wait (``ask`` of a service, waiting for a goal to end)
       are **refused**, with an error that says what to use instead: ask in one cycle and
       look at the answer in the ones that follow (chapters 8 and 9). Reading an input
       never waits: the step looks at whether there is something new
   * - reserve memory for what it writes
     - The topics a real-time cycle writes get all their memory **before the first
       cycle**, and never grow again: the largest message of the type, or the capacity
       declared. A type with no largest size (a string, a sequence without a bound) and no
       capacity declared is refused then, saying what to declare; ``crom check`` says it
       before the program ever starts. A message that does not fit later is an error with
       both sizes, and nothing is published. The :ex:`ros2_camera` example of chapter 2 declares
       its size
   * - make system calls to exchange data
     - Reading and writing a topic, taking the picture of the inputs, publishing the
       figures of ``crom ps`` and tracing the step reserve no memory and make no system
       call. Waiting for the next cycle is the only call a cycle makes. Two tests of CROM
       count every allocation and every system call over thousands of cycles, and fail on
       the first one
   * - wait for a lock held by slower code
     - ``Shared`` and ``Mailbox`` never make anybody wait, and their memory is taken when
       they are made (chapter 5). A ``Guarded`` state has a lock that inherits priority:
       whoever holds it is raised to the priority of the step that waits, so the step
       waits for that section and for nothing else. How long that section is at most is
       declared (``max_hold`` or ``sections:``), counted in the proof below, and watched.
       ``crom check`` warns when a real-time activity shares one with an activity that is
       not
   * - wait for a transition
     - No step runs while a transition of the life cycle is made, and a step that would
       start meanwhile is held, not blocked (chapter 5)
   * - take a page fault
     - The memory of the process is locked in RAM

**Who joins is prepared off the real-time thread.** Finding new writers and readers is
the job of one discoverer thread per process (chapter 2): it reads the directory of the
domain and maps what joined, and a port only swaps in the table it prepared, between
cycles, with no system call. With two thousand topics in another process and a writer
replaced every 300 ms, a 1 kHz real-time cycle reads every new writer and is not made late
by it.

**A real-time input reads writers that help it.** A writer whose topic is elastic (not
``fixed``) gives a reader no help: a read could retry without bound. A real-time input of
cycles that *require* real time refuses such a writer (an error when it is readied; a
writer that comes later is not read), and says it otherwise; ``crom check`` reports the
pair before anything runs. Writers of real-time cycles are fixed by themselves.

This is what CROM guarantees about **its** part of the step. The rest of the step is your
code, and the same rules are yours to keep there: no file, no network, no lock of your own,
and memory reserved before the cycles start. Messages with strings and sequences are read
into what the value before held, so in Rust and C++ they stop allocating once what is kept
is large enough.

No allocation in real time
==========================

One of those rules CROM can watch in your code too: that a real-time step allocates no
memory. Where the process asks for it, every allocation made inside a real-time step is
counted by its cycle (``allocations`` in the report, ``allocated in steps`` in ``crom ps``)
and said at most every ten seconds. In Rust it is one line, the allocator of CROM around
that of the system:

.. code-block:: rust

   #[global_allocator]
   static ALLOCATOR: crom::rt::Watching = crom::rt::Watching;

In C, C++ and Ada it is ``libcrom_watch``, which sees every ``malloc`` (so every ``new``
and every container that grows): ``crom_watch_allocations(my_program)`` in CMake, or
``LD_PRELOAD=libcrom_watch.so`` for a program already built. It costs a load and an add
per allocation, no lock. ``on_alloc`` in the schedule makes it more than a warning:
``Miss::Stop`` ends the run with ``Stop::Allocated``, which is what a test that must not
allocate wants; ``Fault`` and ``Deactivate`` act as for a deadline. The :ex:`rt_metronome`
above watches its steps in Rust: ``0 allocated in real-time steps``. Python and
TypeScript are never real time, so there is nothing to watch there.

A step that does not end
========================

A slow step is late. A step that never returns (a blocked driver, an endless loop) is
worse: in real time it keeps its processor from everything of lower priority, for ever.
It misses no deadline either, because the deadline is checked when the step ends. So a
thread of CROM watches the steps from outside:

- A step still running after **ten times its deadline** (and at least one second) is said
  on the console, and ``crom ps`` shows ``(stuck in its step for 3s)``. If it ends after
  all, that is said too.
- ``on_stuck(time, Exit)`` on the schedule sets that time and **ends the process** with
  code 70 instead. A stuck step cannot be repaired from inside; ending the process lets
  whoever supervises it start it again, and the units ``crom deploy`` writes do so
  (chapter 16).
- For the modes of a system (chapter 16), a component stuck in its step counts as **lost**:
  the rules can take the whole system to a safer mode.

The watcher never fails in silence. It starts with a handshake: if its thread cannot be
made, the run does not start (with ``Exit`` declared, or not). It sleeps until the next
step is due, and a new step with a shorter threshold wakes it, so a short step that hangs
is marked in time. A step that ends while it is being marked "stuck" is unmarked at once.
The watch is armed when the cycle starts, before its inputs are taken, so a wait while
taking them is watched too. It is an ordinary thread: under a real-time task that never
yields on every processor it can see, it has no bound. The safety manual gives the
detection time of each mechanism, with what it depends on.

The real-time state of a thread stays on that thread. The guards that give it (tied to a
processor, real-time priority) cannot be sent to another thread, and a cycle gives them
back on the thread that took them, when its run ends.

Which one to use: the default (say it) when nobody would start the process again; ``Exit``
where something supervises it, as on a deployed robot. ``watchdog stuck`` (chapter 3) shows
a step that hangs and the process ending.

Proving that it fits
====================

Chapter 3 introduced the three times of a schedule: the **period** (how often a cycle
starts), the **deadline** (when it must have ended) and the **budget** (how much computing
the step itself needs at most). This section is about what the budget is for.

Running a system and seeing no late cycles shows that it fitted **that time**. The worst
moment, when every urgent cycle wants the processor at once, may not come in an hour of
tests. So ``crom check`` does not measure: it **computes** the worst case, before anything
runs, for the real-time cycles of each processor of each machine.

.. code-block:: text

   processor 0 of this_computer: 2 real-time activities, utilization 0.10
     /camera  C 5ms (budget), T 100ms, D 20ms: R 10ms
     /smoother  C 5ms (budget), T 100ms, D 20ms: R 10ms

(This is ``ordered.system.yaml`` of ``crom_examples``: its camera and its smoother ask for
real time on processor 0, with ``deadline(20ms)`` and ``budget(5ms)``.)

.. list-table::
   :header-rows: 1
   :widths: 10 30 60

   * -
     - What it is
     - Where it comes from
   * - ``C``
     - the cost: the longest the step computes
     - the budget; the word in brackets says which one (below)
   * - ``T``
     - the period
     - the schedule. For a cycle woken by data, how often its data is written
   * - ``D``
     - the deadline
     - the schedule; the period if none was given. The priority comes from it
   * - ``R``
     - the **response time**: the longest from the instant of a cycle to the end of its
       step
     - computed by ``crom check``

``R`` is the cost of the step **plus everything that can run before it** on that processor:
each cycle of more or equal priority, as many times as it can come while the step waits.
Three more terms enter where they are not zero, and the line shows them (``C 5ms (budget),
T 100ms, D 20ms, B 300us, J 50us: R ...``): the **blocking** ``B``, the longest section of
a guarded state that a cycle of lower priority can hold while this one waits
(``max_hold`` or ``sections:``); the **jitter** ``J``, how late a cycle of that machine can
be woken (``timing: jitter``, measured on the robot), and for an activity that runs on a
topic, the deadline of its writer; and the **cost of a switch** (``timing: switch``), paid
twice by every cycle each time it is taken off the processor and given it back. Without
``timing:`` in the file, ``crom check`` says the times leave jitter and switches out.
Cycles of equal priority do not take the processor from each other, so the one that came
first ends first; in the worst case the other came first. That is the case above: both
have the same deadline, so the same priority, and each may have to wait for the other:
``R = 5 ms + 5 ms = 10 ms``.

With different priorities the sum is not symmetric. By hand, for a control cycle and a
planning cycle on one processor:

.. code-block:: text

   control   C 0.3 ms   T 2 ms     D 1 ms     priority 80
   plan      C 5 ms     T 100 ms   D 100 ms   priority 60

   control:  nothing is above it            R = 0.3 ms
   plan:     5 ms of its own, and control comes every 2 ms meanwhile:
             in 5 ms control comes 3 times   5 + 3 x 0.3 = 5.9 ms
             in 5.9 ms it still comes 3 times                      R = 5.9 ms

The control cycle is never delayed by the plan, however long the plan takes. The plan pays
for every control cycle that comes while it runs. That is what a priority means, in
numbers.

**It fits when** ``R`` **is at most** ``D``, for every cycle. If not, it is an error with
the numbers: the cycle *can miss its deadline*, with what runs before it there.

The **utilization** of the first line is the share of the processor the real-time cycles
ask for: the sum of ``C / T``. Above 0.10 means 10 %. More than 1 is asking a processor for
more time than there is, and is an error at once:

.. code-block:: text

   ! processor 3 of robot: utilization 1.20 (more than 1): /a 6ms/10ms, /b 3ms/5ms

A utilization below 1 is needed but is not enough: a cycle with a short deadline can still
be late behind a long step of more priority. That is why each ``R`` is worked out.

**Where the cost comes from.** There are three sources, and the most reliable one wins:

.. list-table::
   :header-rows: 1
   :widths: 16 44 40

   * - The word
     - The source
     - How far to trust it
   * - ``file``
     - ``budgets:`` in the system file (chapter 16)
     - the most: measured on the robot by whoever integrates the system. It wins over the
       code, because the same step takes a different time on each machine
   * - ``budget``
     - ``budget(5ms)`` on the schedule, in the code
     - the promise of the programmer. Used when the file says nothing
   * - ``measured``
     - with ``crom check --live``: the longest step seen so far
     - the least: it is what happened, not what can happen. Used only when there is no
       budget

A chain counts as **one** task with all its steps: its cost is the sum of theirs, at the
rate of its fastest step and the deadline of its strictest. So every step of a real-time
chain needs its budget.

**What** ``UNKNOWN`` **means.** Each response gets a verdict (chapter 3): ``PASS``,
``FAIL``, or ``UNKNOWN`` when it cannot be proven, which is not the same as saying it
will fail. ``UNKNOWN`` always says what is missing:

.. code-block:: text

   ~ /x of robot: not proven: its cost is not known (Schedule::budget, budgets: in the file)

- **No budget.** Without ``C`` there is nothing to add up, and a cycle below one without
  budget is not known either ("the cost of /x, which may run before it, is not known").
- **Not tied to a processor.** Linux places a cycle without ``cpu()`` where it can, so
  there is no single processor to do the sum for. Those get the utilization of the machine
  and ``UNKNOWN``. Only tied cycles can be proved; a cycle not tied counts against every
  processor it may run on.
- **A guarded state without its most held.** A real-time cycle that shares a guarded state
  whose ``max_hold`` (or ``sections:``) is not declared waits for a time nobody said:
  ``UNKNOWN``. Every activity that declares the state may hold it, real-time or not.
- **Outside the model.** A step woken by data or requests with neither ``at_most`` nor a
  deadline (how often it comes, and when it must end, are not known), a deadline longer
  than the period, or a guarded state shared by cycles on different processors.
- **Measured.** A cost seen with ``--live`` is a fact about the past: ``not proven: its
  cost is the longest step seen, not a guarantee``. A real-time cycle seen starting later
  than the jitter declared for its machine is a warning: the response times are
  optimistic.

Without declared rigor those are advice. A cycle that requires real time, or has a
deadline with ``on_miss``, turns its ``FAIL`` and ``UNKNOWN`` into errors that stop
``crom deploy``.

A system with no budgets and no ``cpu()`` still runs, with the right priorities. It is only
not proved. Add them to the cycles that matter.

**What the proof stands on.** It holds while the budgets hold. That is watched: a step that
takes longer than its budget is counted (``budget_overruns`` in the report) and said, even
when it still met its deadline. That warning is the proof telling you it no longer applies,
before any deadline is missed. And it counts the real-time cycles the system describes:
another program with real-time threads on the same processor is not in the sum.

``crom check`` also says: a processor the machine does not have; cycles that share a
priority on one processor; and a process the system file runs at a priority above what its
cycles get from their deadlines. The chains of data (chapter 12) use ``R`` instead of the
deadline where it is known, so their bounds get tighter.

In practice: run the system on the robot, read the longest time of each step in ``crom
trace stats`` (chapter 12), write it with some margin under ``budgets:``, tie the cycles
with ``cpu()``, and let ``crom check`` say whether it fits.

**What you learned:** what real time is and is not; the four things CROM does when it is
asked for (policy, priority from the deadline, memory locked, outputs fixed) and ``cpu``;
*required* and *if permitted*, and what the system must allow; what a real-time step must
not do, and what CROM refuses or guarantees; what happens to a step that does not end; and
how ``crom check`` proves that the cycles fit: ``C``, ``T``, ``D``, the response time ``R``,
the utilization, the three sources of the cost, and what ``UNKNOWN`` means; who joins
prepared off the real-time thread; a watcher that never fails in silence.

.. container:: crom-dark-nav

   :doc:`← Before <ch12_watching>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch14_ros2>`
