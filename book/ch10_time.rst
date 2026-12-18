10. Time, recordings and repeating a failure
############################################

One clock for the whole system
==============================

``cycle.now()`` and ``crom::now()`` give the time **of the domain**: the clock of the
system, or that of a simulator, or that of a recording that is being played. While
somebody publishes ``/clock`` (Gazebo, ``ros2 bag play --clock``), that is the time of all
your loops, without setting ``use_sim_time`` in any of them. The cycles are instants of
that clock, the stamps are put with it and freshness is judged with it.

.. code-block:: console

   $ crom clock          # who says what time it is

The deadlines, on the other hand, count only with the clock of the system: a simulator or
a recording that lead the time say nothing about how late a cycle is.

Recording and playing
=====================

.. code-block:: console

   $ crom bag record -o run.mcap /cmd_vel /motor/velocity
   $ crom bag record -o run.mcap -a          # all of them, also those that appear later
   $ crom bag info run.mcap
   $ crom bag play run.mcap

The file is MCAP, the same format ``ros2 bag`` uses: each of them plays what the other
records. Use whichever you prefer.

With ``--clock``, the recording is also the time of the whole domain while it plays: every
program lives in the instant that is being played.

Repeating a failure, figure by figure
=====================================

A failure you see once on the robot and never again is the worst kind. With ``--lockstep``
the recording does not only set the time: **it waits for the programs**. At each instant,
the cycles that are due run one after another, always in the same order, and only then
does time advance. It no longer depends on how fast or how loaded the machine is:

.. code-block:: console

   $ crom bag play run.mcap --lockstep --rate 1000

plays as fast as the programs can follow and, played again, gives the same again, figure
by figure.

The limit of the first part
===========================

Here you can see the limit of what we have done so far. The loops of CROM in your program
take part in the lockstep, but **what arrives through the callbacks of ROS 2** arrives
when the executor delivers it, with the timing of the network and of the middleware. That
is how ROS 2 is meant to work, and nobody controls it. In ``ros2_with_crom`` the order of
``/cmd_vel`` comes in through a callback, so two replays may give the order to the loop in
different cycles.

The same goes for the rate: the ``ros`` activity serves the callbacks a hundred times per
second, so a message that arrives just after one of its steps waits up to 10 ms. And for
freshness: we put the stamp ourselves on arrival, because we do not know how long the
message took to arrive.

For the data to be deterministic too (each cycle seeing exactly what the one before
published, being able to declare the maximum age of an input, the recording repeating that
as well), the data has to reach the loop without going through callbacks. That part of
the program has to be a **CROM component**. It is what comes next.

**What you learned:** the clock of the domain (system, simulator or recording), ``crom bag
record`` and ``play``, ``--clock``, ``--lockstep`` to repeat a failure, and why the data
that arrives through ROS 2 callbacks stays out of the determinism.
