Make the control activity real time
###################################

Give the motor loop a 2 ms period, a 1 ms deadline and a real-time policy. Keep
the ROS callbacks and publisher on ordinary scheduling. With a ROS 2 executor,
the scheduling policy applies to the thread running it. By putting the control
step in its own CROM activity, you can configure real time for that step and
check which priority it actually obtained. This excerpt uses the motor step
from :doc:`ch03_first_loop`.

.. code-block:: cpp

   const auto schedule = crom::every(2ms)
     .deadline(1ms)
     .realtime(crom::Realtime::Required);
   crom::Activity control("control", schedule, control_step);
   crom::rclcpp::run(control, node);

``Required`` makes startup fail if CROM cannot apply real-time scheduling. Use
``IfPermitted`` to try it on a development machine and allow ordinary scheduling
if permission is missing. In ``crom ps``, ``rt`` followed by a number is the
priority in use. Compare the longest start delay and the missed cycles under
representative load against the loop's timing requirements.

:ref:`Schedule, Cycle and real-time options <api-scheduling>` · :ref:`Report fields <api-run>`

Going deeper into real-time scheduling
======================================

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
and ``on_stuck`` (:doc:`deadlines and reactions <ch04_deadlines>`) is there for the day it is not.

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

When the thread of the activity, which CROM makes (:doc:`periodic activities <ch03_first_loop>`), is about to run its first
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
deadline of :doc:`deadlines and reactions <ch04_deadlines>`: a deadline shorter than the period also says "this loop is urgent".

Why it is done this way:

- **The loop that can wait least goes first.** With fixed priorities, ordering by
  deadline is the classic rule (deadline monotonic): a loop that must finish in 1 ms
  cannot stand behind one that has 100 ms, while the one with 100 ms can let it pass.
- **Every process computes the same.** The priority depends only on the deadline, so two
  loops in two programs written by two people are ordered correctly without anybody
  agreeing on numbers.
- **It can be checked.** Because the priorities follow a rule, ``crom check`` can work
  out, from the budgets of :doc:`deadlines and reactions <ch04_deadlines>`, whether every real-time loop of a processor meets
  its deadline (:doc:`system checks <ch14_system>`).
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
change (:doc:`deploying`).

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
- ``crom trace stats`` (:doc:`monitoring <ch08_watching>`): the latest start of the loop, before and after.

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
  the step (:ref:`trace-spans`).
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
       (``crom::Status::WouldBlock``), and nothing is sent. :ref:`shared-state` and
       :ref:`mailbox-events` let the producer and consumer progress independently.
       A ``Guarded`` uses a lock with priority inheritance.
   * - Allocate memory in every cycle
     - The allocator may take a lock or ask the system for memory, and both take a time
       nobody bounds
     - ``Shared`` and ``Mailbox`` reserve their slots during setup. Account for
       allocations made by the value itself when copied, moved or encoded. See
       :ref:`shared-storage` for the binding-specific storage rules. Allocation
       monitoring counts allocations in the step, and ``on_alloc`` can stop the run.
   * - Touch memory that is not in RAM
     - A page that has to come from disk takes milliseconds
     - The memory of the process is kept in RAM
   * - Run without a bound
     - Every ordinary thread of that processor waits for it
     - The deadline, the budget and ``on_stuck`` (:doc:`deadlines and reactions <ch04_deadlines>`) tell you, and
       ``Stuck::Exit`` ends the process

Two details on the trace marks: one with a literal name (``cycle.span("filter")``)
copies nothing. A name made at run time goes in a ``crom::SpanName`` made once outside the
loop; given as a ``std::string`` it would be copied in every cycle.

No ``new``, no ``std::string`` that grows, no ``std::cout`` and no calls to ``rclcpp`` in
the real-time loop: that part is yours. That is why, in :ex:`ros2_with_crom`, publishing on
``/motor/velocity`` is done by the ``report`` activity and not by ``control``.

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
requiring the scheduler. See :ref:`topic-storage`.

ROS 2 callbacks and the real-time loop
--------------------------------------

In :doc:`periodic activities <ch03_first_loop>` the node's callbacks run in a thread of
CROM, seen in ``crom ps`` as ``serving``, when their messages arrive. They allocate memory
and may take as long as they take, so that thread stays on ordinary scheduling, and so
does an activity made with ``spin_at``: do not ask real time for it. Use :doc:`ch05_border` to choose a
bounded hand-off between ROS 2 callbacks and the control step.
