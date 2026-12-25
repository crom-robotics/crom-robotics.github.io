7. Real time
############

With a rate and a deadline you know when you are late. To be late less often, the loop has
to go ahead of the normal programs of the machine when its time comes. That is the
real-time scheduling of Linux, and today you do it by hand: you create the thread, give it
a policy and a priority, lock the memory. With CROM you ask for it in the schedule.

What real time is, and what it is not
=====================================

Real time is not "fast". It is **a bound on how late**. A loop at 500 Hz whose cycles
start within 50 µs of their instant, always, is real time. One that usually starts within
5 µs and once a minute within 30 ms is not, however fast it looks on average.

Linux shares the processors among ordinary programs by turns: every thread gets its part,
and none can hold the others back for long. That is fair, and it is why the start of a
cycle can be a few milliseconds late when a build is running. Under real-time scheduling a
thread has a fixed priority, and the rule is another one: **the ready thread with the
highest priority runs, at once, until it has nothing more to do**. Every ordinary thread
waits for it.

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - What it gives
     - What it does not give
   * - The step starts when its instant comes, even with the machine loaded with
       ordinary work
     - A shorter step: the code takes what it takes
   * - The memory of the process stays in RAM: no step waits for a page to come back
       from disk
     - A bound on what the step itself does: if it allocates or blocks, it is late all
       the same
   * - An order between the loops of the machine: the most urgent goes first
     - A bound on the kernel itself: that is what a ``PREEMPT_RT`` kernel adds

The other side of the rule matters as much: a real-time step that does not end leaves the
ordinary threads of its processor waiting. A real-time step has to be short and bounded,
and ``on_stuck`` (chapter 4) is there for the day it is not.

Asking for it
=============

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Activity control(
           "control", crom::Schedule::every(2ms).deadline(1ms).realtime(crom::Realtime::IfPermitted));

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
  runs with ordinary scheduling. Which of the two it was is in the report of
  ``crom::run`` (``realtime``, the priority, or nothing) and in ``crom ps``.
- ``crom::Realtime::Required``: real time or nothing. If the system does not allow it,
  ``crom::run`` throws an error that says what is missing, and nothing runs.
- ``crom::Realtime::Off``: ordinary scheduling, which is what you get if you say nothing.

When the thread of the activity, which CROM makes (chapter 3), is about to run its first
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

Real time is offered in C++, Rust, Ada and C. Python is never real time: a Python
activity keeps its schedule and its deadline is watched, with a jitter of the order of a
millisecond. A usual split is the loop in C++ and the rest in whatever you like.

The priority is not chosen by hand
==================================

The priority follows from the deadline: **the shorter, the higher**.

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
deadline of chapter 4: a deadline shorter than the period also says "this loop is urgent".

Why it is done this way:

- **The loop that can wait least goes first.** With fixed priorities, ordering by
  deadline is the classic rule (deadline monotonic): a loop that must finish in 1 ms
  cannot stand behind one that has 100 ms, while the one with 100 ms can let it pass.
- **Every process computes the same.** The priority depends only on the deadline, so two
  loops in two programs written by two people are ordered correctly without anybody
  agreeing on numbers.
- **It can be checked.** Because the priorities follow a rule, ``crom check`` can work
  out, from the budgets of chapter 4, whether every real-time loop of a processor meets
  its deadline (chapter 14).
- **Above 90 are threads of the kernel** that a program must not starve.

The report of ``crom::run`` says which priority it ran with (``realtime``), and ``crom
ps`` shows it after the state: ``running rt80: 500 Hz, ...``.

One processor for the loop
==========================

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
==========================

A program may use real time only if the system lets its user do so. Look at:

.. code-block:: console

   $ ulimit -r     # must be 90 or more
   $ ulimit -l     # must be unlimited

The first is the highest real-time priority the user may ask for, and the second how much
memory a process may keep in RAM. On Ubuntu they are set in
``/etc/security/limits.conf`` (``rtprio`` and ``memlock``). With ``Required``, the error
of ``crom::run`` says which of the two is missing and how to allow it. For a robot you
deploy to, ``crom doctor`` checks the real-time limit from your computer and says what to
change (:doc:`deploying`).

The kernel counts too. With the desktop kernel the cycles of a real-time loop are no
longer delayed by ordinary programs, but the kernel itself may hold the processor for a
while. A ``PREEMPT_RT`` kernel bounds that much more tightly. And the processor matters:
idle cores that sleep deeply wake up late. A robot that needs less limits the sleep
states of its processor and keeps some cores for its loops (``isolcpus``), which is where
``.cpu(n)`` sends them. In the measurements of CROM, the late start of a cycle is the
latency of the machine itself: CROM adds nothing that can be measured to it. What counts
in the end is the figure on the robot, with its own load.

Check it
========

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
above are missing. Repeat both with the machine loaded (a large build): without real time
the latest start grows; with real time it hardly moves. :ex:`rt_metronome_py` shows what to
expect of Python.

In your own program there are three places to look:

- ``crom ps``: ``running rt80`` means the loop has real time, and plain ``running`` that
  it has not.
- The report of ``crom::run``: ``realtime`` has the priority, or nothing.
- ``crom trace stats`` (chapter 8): the latest start of the loop, before and after.

What a real-time step must not do
=================================

Asking for real time does not turn a step into a real-time one. Real time only makes sure
the step *starts* on time. Whether it *ends* on time is up to what it does:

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
       (``crom::Status::WouldBlock``), and nothing is sent. ``Shared`` and ``Mailbox``
       never wait. A ``Guarded`` waits only for what the other does inside ``with``,
       with priority inheritance
   * - Allocate memory in every cycle
     - The allocator may take a lock or ask the system for memory, and both take a time
       nobody bounds
     - ``Shared`` and ``Mailbox`` take their memory when they are made. In steady
       state, reading and publishing in them, sending and marking the trace allocate
       nothing. Where the program asks for it, every allocation of your own step is
       counted and said, and ``on_alloc`` can stop the run (below)
   * - Touch memory that is not in RAM
     - A page that has to come from disk takes milliseconds
     - The memory of the process is kept in RAM
   * - Run without a bound
     - Every ordinary thread of that processor waits for it
     - The deadline, the budget and ``on_stuck`` (chapter 4) tell you, and
       ``Stuck::Exit`` ends the process

Two details on the trace marks: one with a literal name (``cycle.span("filter")``)
copies nothing. A name made at run time goes in a ``crom::SpanName`` made once outside the
loop; given as a ``std::string`` it would be copied in every cycle.

No ``new``, no ``std::string`` that grows, no ``std::cout`` and no calls to ``rclcpp`` in
the real-time loop: that part is yours. That is why, in :ex:`ros2_with_crom`, publishing on
``/motor/velocity`` is done by the ``report`` activity and not by ``control``.

Allocations in a real-time step, watched
========================================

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
deadline. Use it while developing and in the tests of the loop, and keep it in the robot:
it costs nothing worth measuring. The Rust :ex:`rt_metronome` watches its steps and says
``0 allocated in real-time steps``.

CROM does not see inside your step anything else that takes time: a lock of your own, a
file, a call into a driver. The figures show those before they hurt: a longest step
(``max``) far from the usual one in ``crom ps``, budget overruns, and the histogram of
``crom trace hist`` with a long tail.

Topics read in real time
========================

The topics of CROM components (part two) can be read in real time too, and two things make
that hold when the system changes around the loop:

- **Who joins is prepared off the real-time thread.** When a writer or a reader appears or
  goes, finding it and mapping its memory is done by one thread of CROM per process, the
  *discoverer*, which sleeps until the domain changes. Between cycles the loop only compares
  a number and, if it moved, swaps a table: no system call, no allocation, nothing that
  grows with the size of the domain.
- **A real-time read needs a writer that helps it.** A writer whose memory is fixed gives a
  reader that keeps losing the race the message itself, so the read takes a counted number
  of steps. A writer whose memory grows cannot, and a real-time read of it could retry
  without bound. So a real-time input whose writer gives no help is an **error** when its
  cycle requires real time (``Realtime::Required``), and a warning otherwise. A cycle
  declared real-time makes the topics it writes fixed by itself (chapter 11); for a writer
  that is not real-time, declare its output ``fixed``. ``crom check`` (chapter 14) finds the
  pair before anything runs:

.. code-block:: console

   $ crom check talker.yaml relay.yaml listener.yaml
   crom check: 3 components in 3 files
     ~ /relay has a real-time cycle and reads /chatter, which /talker writes with memory that grows, without help: a real-time read of it may retry without bound; declare the output fixed, or write it from a real-time cycle
   ...

ROS 2 callbacks and the real-time loop
======================================

The ``ros`` activity of chapter 3 has a schedule and is seen in ``crom ps``, but its
callbacks allocate memory and may take as long as they take. Do not ask real time for it.
Leave it with normal scheduling, and let the real-time loop talk to it through ``Shared``
and ``Mailbox``, which never make it wait. The two worlds stay what they are: ROS 2 does
the communication, the loop keeps its time.

**What you learned:** what real time is (a bound on lateness, not speed) and what it does
not give; ``.realtime(...)`` in the schedule and what CROM does with the thread; the
priority that follows from the deadline, and why; ``.cpu(n)``; what the system must allow;
:ex:`rt_metronome` and the places to check it; what a real-time step must not do; and how CROM
watches the allocations of your step (``crom_watch_allocations``, ``on_alloc``); and why a
topic read in real time needs a writer that helps it.
