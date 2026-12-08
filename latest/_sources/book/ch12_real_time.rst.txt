12. Real time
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

The difference grows with a busy machine: start a compilation and run both again. These
figures are from a desktop kernel; a ``PREEMPT_RT`` kernel bounds them much more tightly.

Priorities from deadlines
=========================

The priority follows from the **deadline** of the cycle (by default, its period): the shorter
the deadline, the higher the priority — 100 µs or less is 90, 1 ms is 80, 10 ms is 70,
100 ms is 60. The same rule in every process means that every component of a system is
ordered the same way, without anybody keeping a table of priorities.

With real time, the memory of the process is **locked in RAM** (no page faults in the middle
of a step), and the cycles can be **tied to a processor**. ``crom ps`` shows the cycle as
``running rt80``.

Asking for it
=============

Two ways: *required* (the run fails, saying what is missing, if the system does not allow
it) or *if permitted* (it runs anyway, and the report says it was not real time). The
system has to allow it: ``ulimit -r`` must be 90 or more and ``ulimit -l`` ``unlimited``;
on Ubuntu they are set in ``/etc/security/limits.conf``.

A real-time step must not block, nor run without end. CROM helps: the data path does not
allocate, a step never waits for somebody else, and every step is measured.

Python is never real time: ``metronome_py`` shows what to expect of it.

**What you learned:** real-time scheduling in one line; priorities derived from deadlines;
memory locked; what the system must allow.
