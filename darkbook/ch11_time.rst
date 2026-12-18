:nosearch:

11. Time: one clock for the whole system
########################################

What time is it? In CROM the answer is the same for every component of a system: the time
of the application is **the clock of its domain**, a page of shared memory that every
component reads. Usually it is the clock of the system. When a simulator or a recording is
the source of time, it is so **for every component at once**, with nothing to set in any of
them.

What depends on that time
=========================

- what is published is stamped with it, and "now" in a step (``cycle.now()``) is that time;
- **cycles are instants of that time**: a component at 100 Hz runs a hundred times per
  second of simulation, slower if the simulation is slow, not at all while it is paused;
- **freshness is judged by that time**: pausing a simulator makes no data stale;
- **deadlines are still measured on the wall**: computing takes what it takes;
- when time is reset (a simulator that starts again, a recording played from its start)
  everybody is told: cycles start afresh and transforms of the old time are forgotten. A
  step can ask (``cycle.time_reset()``), to forget what it keeps with stamps of the old time.

Instants and spans
==================

An instant of that clock is a ``Time``; what is between two is a ``Duration``, with a sign —
the same pair in every language (``crom::Time`` and ``crom::Duration`` in C++ and Rust,
``crom.Time`` and ``crom.Duration`` in Python, ``Crom.Time`` and ``Crom.Time_Span`` in Ada,
as in ``Ada.Real_Time``). ``cycle.now()`` gives a ``Time``, the same for the whole step. No bare count of nanoseconds that might be a stamp, an age or a
period:

.. code-block:: cpp

   const crom::Time now = cycle.now();
   if (now - last_seen > crom::Duration(500ms)) {/* it is stale */}
   msg.header.stamp = now.to_msg<builtin_interfaces::msg::Time>();

Their arithmetic **saturates instead of overflowing**, and they go to and from the stamps of
``builtin_interfaces`` the way ROS 2 writes them: whole seconds and the nanoseconds within
the second, never negative. The rules are written once, in the core, and every language uses
them: the same instant prints, compares and converts the same everywhere.

A simulator
===========

Whoever gives the time is its source, with nothing to configure. While a ROS 2 node
publishes ``/clock`` — Gazebo, ``ros2 bag play --clock`` — the daemon makes the clock of the
domain follow it, for CROM components and ROS 2 nodes alike. It does not matter what starts
first: when the source changes, time is reset, and each process says so once. The clock has
one source at a time, and when its source goes it is the system's again.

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

Following ``/clock``, the simulator runs freely: a component that cannot keep up skips
cycles. With ``crom clock pin gazebo <world>`` the daemon **drives** a world of Gazebo
instead, in lockstep with the cycles: the cycles due at an instant run, the world runs to the
next instant a cycle is due, and waits there. Simulated time never gets ahead of the cycles,
however slow the machine. It needs the control service of the world bridged to ROS 2
(``/world/<world>/control``); the ``lockstep`` example shows the difference with an empty
world. This one is not bit by bit, as the replay below is: the bridge with Gazebo is
asynchronous.

Machines with clocks of their own
=================================

A robot often carries more than one computer, and talks to ROS 2 nodes that run on others:
the base of a Create 3, a camera with its own board. Their clocks are not this one. CROM
deals with both, with nothing to set.

**Another CROM machine** of the domain: if the system keeps both clocks synchronized (NTP,
chrony), they agree already. Otherwise one machine is the reference (the one whose daemon
is started with ``--time-reference``, or that has ``time_reference: true`` in
``crom.system.yaml``, otherwise one the system keeps synchronized, otherwise
the first by name) and the others follow it: their daemon asks it what time it is once a
second, as NTP does, and makes the clock of its domain go a little faster or slower until
they agree, never jumping, never going back.

**A ROS 2 node with its own clock**, say a base whose clock is 1.5 s behind: its scans would
look 1.5 s old, and TF could not place them. Every message says when it was sent by that
clock and arrives at a time of this one; the daemon measures how far that clock is, and
moves the stamps of its headers (every ``std_msgs/Header``, the transforms of ``/tf`` too)
to this machine's, when that clock is off by more than 20 ms. One offset for each clock, the same for every topic of that machine and
held still, so that a scan and its transform are as far apart here as they were there.

.. code-block:: console

   $ crom clock
   Source: common
   Now:    1796765032.344290242
   Pace:   1.000005237 times the clock on the wall
   Resets: 1
   Daemon: auto: the system's, until a node publishes /clock
   Common: follows challenger: 0.0 ms apart, ±0.3 ms, drift 0 ppm
   Clocks outside:
     a clock 1500 ms behind, the stamps of its headers are moved: /scan, /tf

Headers that go by another clock (simulated time, a recording) and stamps at zero are left
as they come.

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
messages it misses none. ``crom bag record -a`` records every topic that is not hidden, also those that appear
later, and what ROS 2 nodes publish while ``cromd`` runs. ``crom bag play`` takes ``--rate``,
``--loop`` and ``--topics``. The files are **MCAP**, the format of ``ros2 bag``: each side plays what the other
recorded.

A recording as the time of the system
-------------------------------------

With ``--clock`` the recording is also **the time of the whole domain** while it plays.
Record the planet and the moon of the last chapter, stop the broadcaster, and ask where the
moon is "now" (stop the recorder with Ctrl-C before playing):

.. code-block:: console

   $ crom bag record -o moon.mcap -a
   $ ros2 run crom_examples tf_listener
   $ crom bag play moon.mcap --clock

The listener finds the moon where the recording says; without ``--clock`` it would say that
the transforms it gets are of a time long gone. The time is also told on ``/clock``, for
ROS 2 nodes with ``use_sim_time``. ``--clock`` is refused if the clock already has a source.

The same run, bit by bit
------------------------

With ``--lockstep`` the recording does not just set the time: **it waits for the
components**. At each instant the cycles that are due run one at a time, always in the same
order (that of the names of their components), and only then does time go on. Nothing depends on how fast the machine is:

.. code-block:: console

   $ crom bag play moon.mcap --lockstep --rate 1000

plays the recording as fast as the listener can follow, the listener still runs every one of
its cycles, and played again it prints the same, digit by digit. A failure seen once in a
recording is seen again every time. If a component does not end its step in ten seconds,
the replay stops and says which. The components that hand their loop to CROM take part; a
program with a loop of its own still goes by itself.

**What you learned:** the clock of the domain; simulators and recordings as the source of
time with nothing to set; one time for the machines of a robot, and the stamps of ROS 2
nodes with clocks of their own; a Gazebo world driven in lockstep; ``crom bag``; ``--clock``
and ``--lockstep``.

.. container:: crom-dark-nav

   :doc:`← Before <ch10_transforms>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch12_watching>`
