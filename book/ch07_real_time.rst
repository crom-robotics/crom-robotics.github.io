7. Real time
############

With a rate and a deadline you know when you are late. To be late less often, the loop has
to go ahead of the normal programs of the machine when its time comes. That is the
real-time scheduling of Linux, and today you do it by hand: you create the thread, give it
a policy and a priority, lock the memory. With CROM you ask for it in the schedule.

Asking for it
=============

.. code-block:: cpp

   crom::Activity control(
     "control", crom::Schedule::every(2ms).deadline(1ms).realtime(crom::Realtime::IfPermitted));

- ``crom::Realtime::IfPermitted``: real time if the system allows it; if not, it goes on
  with normal scheduling and says so.
- ``crom::Realtime::Required``: real time or nothing. If the system does not allow it,
  ``crom::run`` throws an error that says what is missing.

The thread of the activity, which CROM makes (chapter 3), is the one that gets the
real-time policy and priority. The memory of the process stays in RAM: no waiting for a
page to come back from disk in the middle of a step.

Real time is offered in C++, Rust, Ada and C. Python is never real time: a Python
activity keeps its schedule and its deadline is watched, with a jitter of the order of a
millisecond. A usual split is the loop in C++ and the rest in whatever you like.

The priority is not chosen by hand
==================================

The priority follows from the deadline: **the shorter, the higher**. A deadline of 1 ms is
priority 80, 10 ms is 70, 100 ms is 60: ten less each time the deadline is ten times
longer, and never above 90. So all the loops of a system are ordered in the same way,
without two people choosing priorities that step on each other. The report of
``crom::run`` says which priority it ran with (``realtime``), and ``crom ps`` shows it as
``running rt80``.

``.cpu(n)`` ties the cycles to one processor, with or without real time.

The system has to allow it
==========================

If it says ``Real time is not allowed here``, look at:

.. code-block:: console

   $ ulimit -r     # must be 90 or more
   $ ulimit -l     # must be unlimited

On Ubuntu they are set in ``/etc/security/limits.conf``. ``crom doctor`` checks them and
says what to change. With a ``PREEMPT_RT`` kernel the delays are bounded much more tightly
than with the desktop one.

Check it
========

``metronome`` runs a step that does nothing a thousand times per second, and says how late
its cycles started:

.. code-block:: console

   $ ros2 run crom_examples metronome_cpp
   $ ros2 run crom_examples metronome_cpp rt

Repeat it with the machine loaded (a large build): without real time the delays grow; with
real time they hardly move.

What a real-time step must not do
=================================

Asking for real time does not turn a step into a real-time one. The step must not block or
allocate memory in every turn either. CROM helps on its side:

- Reading a ``Shared``, publishing in it, sending to a ``Mailbox`` or touching a
  ``Guarded`` does not allocate memory and does not wait (the ``Guarded`` waits at most for
  as long as another one holds it, with priority inheritance).
- Calls that wait (asking a service and waiting for the answer, for instance) are refused
  inside a step with ``crom::Status::WouldBlock``: a step has a rate to keep.
- Trace marks with a literal name (``cycle.span("filter")``) do not allocate memory. A
  name made at run time goes in a ``crom::SpanName`` made once outside the loop.

What you do inside the step is your business: no ``new``, no ``std::string`` that grows,
no ``std::cout`` and no calls to ``rclcpp`` in the real-time loop. That is why, in
``ros2_with_crom``, publishing on ``/motor/velocity`` is done by the ``report`` activity
and not by ``control``.

The executor of ROS 2 is not real time
======================================

The ``ros`` activity of chapter 3 has a schedule and is seen in ``crom ps``, but its
callbacks allocate memory and may take as long as they take. Do not ask real time for it.
Leave it with normal scheduling, and let the real-time loop talk to it through ``Shared``
and ``Mailbox``, which never make it wait. The two worlds stay what they are: ROS 2 does
the communication, the loop keeps its time.

**What you learned:** ``.realtime(...)`` in the schedule, the priority that follows from
the deadline, what the system must allow, ``metronome`` to check it, and what a real-time
step must not do.
