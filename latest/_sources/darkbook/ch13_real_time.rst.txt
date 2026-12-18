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

.. example:: metronome

.. code-block:: console

   $ ros2 run crom_examples metronome
   1000 Hz for 5 s...
   Ordinary scheduling
   5000 cycles: latest start 1351 us, longest step 0 us, 2 late, 0 skipped

   $ ros2 run crom_examples metronome rt
   1000 Hz for 5 s...
   Real time, priority 80
   5000 cycles: latest start 275 us, longest step 0 us, 0 late, 0 skipped

The difference grows with a busy machine: start a compilation and run both again
(``metronome rt 20`` runs for 20 seconds). These figures are from a desktop kernel; a
``PREEMPT_RT`` kernel bounds them much more tightly. Where the system does not allow real
time, the program says so and goes on with ordinary scheduling:

.. code-block:: text

   Real time is not allowed here (see `ulimit -r` and `ulimit -l`): ordinary scheduling

Priorities from deadlines
=========================

The priority follows from the **deadline** of the cycle (by default, its period): the shorter
the deadline, the higher the priority — 100 µs or less is 90, and each tenfold longer
deadline is ten less: 1 ms is 80, 10 ms is 70, 100 ms is 60, 1 s is 50. The metronome runs
at 1000 Hz, so its deadline is 1 ms and its priority 80. The same rule in every process
means that every component of a system is ordered the same way, without anybody keeping a
table of priorities. CROM never asks for more than 90: above are the threads of the kernel.

With real time, the memory of the process is **locked in RAM** (no page faults in the middle
of a step), and the cycles can be **tied to a processor** (``cpu(n)`` on the schedule, which
also works without real time). ``crom ps`` shows the cycle as ``running rt80``.

Asking for it
=============

Two ways: *required* (the run fails, saying what is missing, if the system does not allow
it) or *if permitted* (it runs anyway, and the report says it was not real time). The
system has to allow it: ``ulimit -r`` must be 90 or more (or the program has the
``CAP_SYS_NICE`` capability) and ``ulimit -l`` ``unlimited``; on Ubuntu they are set in
``/etc/security/limits.conf``. On a robot, ``crom doctor`` says whether its user may, and
what to change (chapter 16).

Real time is offered in Rust, C++, Ada and C. Python is never real time: ``metronome_py``
shows what to expect of it.

What a real-time step must do
=============================

A real-time step must not block, nor run without end: it would keep its processor from
everything below it. CROM helps:

- The data path does not allocate and makes no system call, a step never waits for
  somebody else, and every step is measured.
- An output of a real-time cycle should have its memory taken once: declare its size as
  fixed (the ``camera`` example of chapter 2). ``crom check`` says so when a type has no
  largest size and none is declared.
- A step still running after ten times its deadline (at least one second) is said, and
  ``crom ps`` shows it stuck. ``on_stuck(time, Exit)`` ends the process with code 70
  instead, so that whoever supervises it starts it again (``watchdog stuck``, chapter 5).

Proving that it fits
====================

A **budget** says how long a step takes at most: ``budget(5ms)`` on the schedule, or
``budgets:`` in the system file with what was measured on the robot. A step that takes
longer is counted (``budget_overruns`` in the report) and said. With budgets, ``crom check``
says before anything runs whether every real-time cycle of a machine always ends before its
deadline, one processor at a time:

.. code-block:: text

   processor 0 of this_computer: 2 real-time activities, utilization 0.10
     /camera  C 5ms (budget), T 100ms, D 20ms: R 10ms
     /smoother  C 5ms (budget), T 100ms, D 20ms: R 10ms

``C`` is the budget, ``T`` the period, ``D`` the deadline and ``R`` the response time: the
step and everything of more or equal priority that can run before it on that processor. It
fits when ``R`` is at most ``D``; if not, it is an error with the numbers. Only cycles tied
to a processor can be proved: the others get a warning. ``crom check --live`` uses the
longest step seen so far where there is no budget, which is a measure and not a guarantee.

**What you learned:** real-time scheduling in one line; priorities derived from deadlines;
memory locked; what the system must allow; budgets, and ``crom check`` proving that the
cycles fit; what happens to a step that does not end.

.. container:: crom-dark-nav

   :doc:`← Before <ch12_watching>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch14_ros2>`
