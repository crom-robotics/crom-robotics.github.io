10. Time: one clock for the whole system
########################################

What time is it? In CROM the answer is the same for every component of a system: the time
of the application is **the clock of its domain**, a page of shared memory that every
component reads. Usually it is the clock of the system. When a simulator or a recording is
the source of time, it is so **for every component at once**, with nothing to set in any of
them.

What depends on that time
=========================

- what is published is stamped with it, and "now" in a step (``ctx.now_ns``) is that time;
- **cycles are instants of that time**: a component at 100 Hz runs a hundred times per
  second of simulation, slower if the simulation is slow, not at all while it is paused;
- **freshness is judged by that time**: pausing a simulator makes no data stale;
- **deadlines are still measured on the wall**: computing takes what it takes;
- when time is reset (a simulator that starts again, a recording played from its start)
  everybody is told: cycles start afresh and transforms of the old time are forgotten.

A simulator
===========

Whoever gives the time is its source, with nothing to configure. While a ROS 2 node
publishes ``/clock`` — Gazebo, ``ros2 bag play --clock`` — the daemon makes the clock of the
domain follow it, for CROM components and ROS 2 nodes alike. It does not matter what starts
first: when the source changes, time is reset, and each process says so once.

.. code-block:: console

   $ crom clock
   Source: sim
   Now:    25.340000000
   Pace:   advances when its source says
   Resets: 1
   Daemon: auto: follows /clock, from /bridge_ros_gz_clock

For a robot that must never take another time, ``crom clock pin system`` keeps the system's
clock whoever publishes ``/clock``; ``crom clock pin sim`` makes the domain wait for
``/clock``. A pin lasts as long as the daemon; ``crom clock unpin`` goes back.

Recording and playing back
==========================

With the talker running, record what it says, and stop with Ctrl-C:

.. code-block:: console

   $ crom bag record -o run.mcap /chatter
   $ crom bag info run.mcap

Stop the talker, start a listener, and play the recording: the listener hears what the
talker said, with the pace it said it.

.. code-block:: console

   $ crom bag play run.mcap

The recorder reads shared memory: it needs no daemon, and on a topic that keeps its last
messages it misses none. ``crom bag record -a`` records every topic, also those that appear
later. The files are **MCAP**, the format of ``ros2 bag``: each side plays what the other
recorded.

A recording as the time of the system
-------------------------------------

With ``--clock`` the recording is also **the time of the whole domain** while it plays.
Record the planet and the moon of the last chapter, stop the broadcaster, and ask where the
moon is "now":

.. code-block:: console

   $ crom bag record -o moon.mcap -a
   $ ros2 run crom_examples tf_listener
   $ crom bag play moon.mcap --clock

The listener finds the moon where the recording says; without ``--clock`` it would say that
the transforms it gets are of a time long gone.

The same run, bit by bit
------------------------

With ``--lockstep`` the recording does not just set the time: **it waits for the
components**. At each instant the cycles that are due run one at a time, always in the same
order, and only then does time go on. Nothing depends on how fast the machine is:

.. code-block:: console

   $ crom bag play moon.mcap --lockstep --rate 1000

plays the recording as fast as the listener can follow, the listener still runs every one of
its cycles, and played again it prints the same, digit by digit. A failure seen once in a
recording is seen again every time.

**What you learned:** the clock of the domain; simulators and recordings as the source of
time with nothing to set; ``crom bag``; ``--clock`` and ``--lockstep``.
