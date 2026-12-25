:nosearch:

11. Time: one clock for the whole system
########################################

What time is it? In CROM the answer is the same for every component of a system: the time
of the application is **the clock of its domain**, a page of shared memory that every
component reads. Usually it is the clock of the system. When a simulator or a recording is
the source of time, it is so **for every component at once**, with nothing to set in any of
them: no ``use_sim_time`` in each node, no subscription to ``/clock``, no thread for it.

Who says what time it is
========================

The clock has a **source**, and one at a time:

.. list-table::
   :header-rows: 1
   :widths: 14 43 43

   * - Source
     - Who gives the time
     - How it becomes the source
   * - ``system``
     - The clock of the machine
     - It is the source when there is no other
   * - ``sim``
     - A ROS 2 node that publishes ``/clock``: Gazebo, ``ros2 bag play --clock``
     - By itself: the daemon follows ``/clock`` while somebody publishes it
   * - ``replay``
     - A recording that is played
     - ``crom bag play --clock`` (below)
   * - ``common``
     - Another machine of the domain, the reference
     - By itself, between machines whose clocks are not synchronized (below)

Nothing is configured in the components, and it does not matter what starts first. When
the source changes, time is **reset**, and each process says so once. When the source
goes (the simulator ends, the recording is over) the clock is the system's again.
``crom clock`` shows who says what time it is:

.. code-block:: console

   $ crom clock
   Source: sim
   Now:    25.340000000
   Pace:   advances when its source says
   Resets: 1
   Daemon: auto: follows /clock, from /bridge_ros_gz_clock

Because there is one clock for the domain, all the components of a system are always in
the same time: none can be left behind in real time while the others follow a simulator.

What follows that clock, and what does not
==========================================

.. list-table::
   :header-rows: 1
   :widths: 30 20 50

   * - What
     - Which clock
     - What it means
   * - ``cycle.now()``, and the stamps of what is published
     - the domain's
     - "Now" in a step is that time, the same for the whole step
   * - **When a cycle starts**
     - the domain's
     - Cycles are instants of that time: a component at 100 Hz runs a hundred times per
       second *of simulation*, slower if the simulation is slow, not at all while it is
       paused
   * - **Freshness** (``max_age``)
     - the domain's
     - Pausing a simulator makes no data stale
   * - Transforms
     - the domain's
     - A lookup at ``cycle.now()`` is a lookup at that time
   * - **Deadlines**, budgets, stuck steps, the times of ``crom ps``
     - the machine's
     - Computing takes what it takes: how long a step runs is measured on the wall

The last row is the one to remember. A deadline is about the **machine**: whether the step
computes in time on this processor. No simulator changes how long a step takes, so
simulated time is never used to measure it.

What a simulator does change is how much a late cycle means. On the clock of the system a
cycle can be late for two reasons: it started late, or its step took long. While a
simulator or a recording gives the time, only the second can be known: the deadline counts
from the moment the step starts, on the clock of the machine, and a step that takes longer
is counted as a miss. But it is only counted. The warning on the console and the reactions
of ``on_miss`` (chapter 3) act on the clock of the system alone: a simulation that runs
slowly on a laptop does not deactivate the controller it is testing.

It also means that a paused simulation looks right: no cycle runs, no data goes stale, no
deadline is missed, and nothing has to be "caught up" when it goes on.

**When time is reset** (a simulator that starts again, a recording played from its start)
everybody is told: cycles start afresh and transforms of the old time are forgotten. Every
input keeps its value but forgets its freshness: it is stale until a message of the new
time arrives, so a cycle with ``max_age`` waits for one. A step can ask
(``cycle.time_reset()``), to forget what it keeps with stamps of the old time: a filter, a
window of measures.

**A stamp from the future is not fresh.** A value stamped later than the time of the
domain is kept, but its input is in the state ``InvalidTime``: it holds a cycle with
``max_age`` as a stale value does, and ``invalid_times()`` counts it (chapter 2). An age
that cannot be measured is never taken as zero. And ``drain``, even with the clock gone
back, gives the messages of one writer in the order it wrote them.

**Reading time is bounded too.** A process that reads the clock while its source is in the
middle of writing it waits on the bell the source rings, with a limit, instead of spinning;
if the source's lock cannot be read, the last coherent reading is kept with its age, and
only a source known to be dead hands the clock over. Time never jumps to the clock of the
system in the middle of a simulation because a read failed.

Instants and spans
==================

An instant of that clock is a ``Time``; what is between two is a ``Duration``, with a sign.
It is the same pair in every language: ``crom::Time`` and ``crom::Duration`` in C++ and
Rust, ``crom.Time`` and ``crom.Duration`` in Python, ``Crom.Time`` and ``Crom.Time_Span``
in Ada, as in ``Ada.Real_Time``. TypeScript has no type of its own for time: it uses
nanoseconds as a ``bigint`` (``cycle.nowNs``, ``stampNs``) and seconds as numbers.
``cycle.now()`` gives a ``Time``, the same for the whole
step. There is no bare count of nanoseconds that might be a stamp, an age or a period:

.. code-block:: cpp

   const crom::Time now = cycle.now();
   if (now - last_seen > crom::Duration(500ms)) {/* it is stale */}
   msg.header.stamp = now.to_msg<builtin_interfaces::msg::Time>();

Two types instead of one number catch a family of mistakes: adding two instants, comparing
a stamp with a period, taking an age for a time. The difference of two instants is a span;
an instant plus a span is an instant.

Every duration given to an API (a ``valid_for``, a ``max_age``, a period, a deadline) goes
through **one conversion**, in the core: negative, not a number, infinite, or positive but
shorter than a nanosecond is an error, in every language, never "no limit". (Waits are the
exception that says so: an infinite timeout means no limit.)

Their arithmetic **saturates instead of overflowing**, and they go to and from the stamps of
``builtin_interfaces`` the way ROS 2 writes them: whole seconds and the nanoseconds within
the second, never negative. The rules are written once, in the core, and every language uses
them: the same instant prints, compares and converts the same everywhere.

A simulator
===========

While a ROS 2 node publishes ``/clock`` the daemon makes the clock of the domain follow
it, for CROM components and ROS 2 nodes alike. Start a Gazebo with its clock bridged, and
every component already running goes to simulated time, saying so once.

For the cases where "by itself" is not what you want, the clock can be **pinned**:

.. list-table::
   :header-rows: 1
   :widths: 34 66

   * - Command
     - What it does
   * - ``crom clock pin system``
     - The clock stays the system's whoever publishes ``/clock``: for a real robot, which
       must never take another time
   * - ``crom clock pin sim``
     - The domain waits for ``/clock``, standing still until a node publishes it: for a
       run that must not start in real time
   * - ``crom clock pin gazebo <world>``
     - The daemon *drives* a world of Gazebo, in lockstep with the cycles (last section)
   * - ``crom clock unpin``
     - Back to following ``/clock`` while a node publishes it

A pin lasts as long as the daemon. A program can pin it too, as a supervisor or a launcher
would: :ex:`system_clock_pin` pins the clock, says what it is pinned to and takes the pin away
(``crom::clock::pin``, ``pinned`` and ``unpin`` in Rust; the same in every language).

.. example:: system_clock_pin

Following ``/clock``, the simulator runs freely, at its own pace. A component that cannot
keep up skips cycles, as it would on a robot. That is usually what you want from a
simulation: it shows what the machine can do. The last section is about the other case.

Machines with clocks of their own
=================================

A robot often carries more than one computer, and talks to ROS 2 nodes that run on others:
the base of a Create 3, a camera with its own board. Their clocks are not this one. CROM
deals with both, with nothing to set.

**Another CROM machine** of the domain: if the system keeps both clocks synchronized (NTP,
chrony), they agree already. Otherwise one machine is the reference (the one whose daemon
is started with ``--time-reference``, or that has ``time_reference: true`` in
``crom.system.yaml``, otherwise one the system keeps synchronized, otherwise the first by
name) and the others follow it: their daemon asks it what time it is once a
second, as NTP does, and makes the clock of its domain go a little faster or slower until
they agree, never jumping, never going back.

**A ROS 2 node with its own clock**, say a base whose clock is 1.5 s behind: its scans would
look 1.5 s old, and TF could not place them. Every message says when it was sent by that
clock and arrives at a time of this one; the daemon measures how far that clock is, and
moves the stamps of its headers (every ``std_msgs/Header``, the transforms of ``/tf`` too)
to this machine's, when that clock is off by more than 20 ms. One offset for each clock,
the same for every topic of that machine and held still, so that a scan and its transform
are as far apart here as they were there.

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
   Recording to run.mcap (Ctrl-C to stop)
   Recording /chatter [example_interfaces/msg/String]
   ^C
   5 messages of 1 topics written to run.mcap
     /chatter  5
   $ crom bag info run.mcap

Stop the talker, start a listener, and play the recording: the listener hears what the
talker said, with the pace it said it.

.. code-block:: console

   $ crom bag play run.mcap

**The recorder** reads the shared memory of the machine, with a thread per topic that
sleeps until something is published. Nothing goes through the network and it needs no
daemon. What it gets of each topic depends on what the topic keeps (chapter 2):

- of a topic that keeps its last messages, every message, none missed;
- of a topic that only holds its latest value, what it could read in time. When it ends
  it says how many messages of each topic it wrote and how many were gone before it could
  read them, instead of leaving it to be guessed.

``crom bag record -a`` records every topic that is not hidden, also those that appear
later, and what ROS 2 nodes publish while ``cromd`` runs. ``--duration 30`` stops by
itself. A file that exists is never written over, and a recording that was cut short (the
recorder was killed) is still read up to where it reaches.

**The player** publishes each topic as it was announced, with the pace it had. ``--rate``
changes the pace, ``--loop`` starts again at the end and ``--topics`` plays only some.

**The same format as ros2 bag.** The files are **MCAP** with the profile of ROS 2, what
``ros2 bag`` writes by default. Each side plays and inspects what the other recorded, and
``ros2 bag record`` records a CROM system like any other:

.. code-block:: console

   $ ros2 bag info run.mcap
   $ ros2 bag play run.mcap
   $ ros2 bag record --topics /chatter      # a CROM system, recorded by ROS 2
   $ crom bag play rosbag2_*/*.mcap

One thing is not read yet: recordings that ``ros2 bag`` compressed. ``crom bag`` says so,
and how to convert them.

A recording as the time of the system
-------------------------------------

Played like that, the messages are published **now**. What they say about time inside (the
stamp of a header) is still that of the recording, and a component that compares it with
its own "now" finds it hours old.

With ``--clock`` the recording is also **the time of the whole domain** while it plays.
Record the planet and the moon of the last chapter, stop the broadcaster, and ask where the
moon is "now" (stop the recorder with Ctrl-C before playing):

.. code-block:: console

   $ crom bag record -o moon.mcap -a
   $ ros2 run crom_examples tf_listener
   $ crom bag play moon.mcap --clock

The listener finds the moon where the recording says; without ``--clock`` it would say that
the transforms it gets are of a time long gone. Each message is published at its instant
of that time, and every component lives in it: its cycles, its stamps, its freshness, its
transforms. The time is also told on ``/clock``, for ROS 2 nodes with ``use_sim_time``.

``--clock`` is refused if the clock already has a source: there is one at a time, and a
recording does not take the time away from a simulator that is running.

Lockstep: the same run, bit by bit
==================================

With ``--clock`` the recording sets the time, and time goes on at its pace whether the
components keep up or not. On a loaded machine a component skips a cycle in one replay and
not in the next, and the two replays differ.

With ``--lockstep`` the recording does not just set the time: **it waits for the
components**. Time stands at an instant; the messages of that instant are published; the
cycles that are due at it run; and only when all of them have ended does time go on to
the next instant.

.. code-block:: console

   $ crom bag play moon.mcap --lockstep --rate 1000

plays the recording as fast as the listener can follow (``--rate`` is then the fastest it
may go), the listener still runs every one of its cycles, and played again it prints the
same, digit by digit.

**What it guarantees:**

- **No cycle is skipped.** Time does not go past an instant a cycle is due at until that
  cycle has run, however slow the machine or the step.
- **The order is always the same.** The cycles due at one instant run one at a time, in
  the order of the names of their components. A ``Sequence`` takes one turn for all its
  stages, in the order of the sequence. Which process woke up first no longer matters.
- **The same inputs give the same run.** What a component computes depends on what it is
  given and on nothing else: not on the load of the machine, not on its speed. A failure
  seen once in a recording is seen again every time, also under a debugger.

**What stays outside:**

.. list-table::
   :header-rows: 1
   :widths: 34 66

   * - What
     - What happens to it
   * - A program with a loop of its own
     - It goes by itself: it reads the time, but nobody waits for it. Only the components
       that hand their loop to CROM take part
   * - ROS 2 nodes
     - They follow the time told on ``/clock`` and are not waited for
   * - How long a step takes
     - It is real, and measured on the clock of the machine, as always. Lockstep makes the
       *results* the same, not the *timing*
   * - A step that hangs
     - Time does not go on without it. If a component does not end its step in ten
       seconds, the replay stops and says which

So lockstep is the tool for **what** a system computes: finding a bug, comparing two
versions of an algorithm on the same data, tests that must not depend on the machine. For
**whether it computes in time**, run it on the clock of the system and look at its
deadlines (chapter 12).

A simulator in lockstep
-----------------------

A simulator can be driven the same way. Following ``/clock``, Gazebo runs freely and a
component that cannot keep up skips cycles. With ``crom clock pin gazebo <world>`` the
daemon **drives** the world instead, in rounds:

#. the cycles due at this instant run, one at a time;
#. what they wrote leaves for the simulator;
#. the world runs to the next instant a cycle is due, and stops there;
#. what it published up to there (its sensors) comes in;
#. only then time advances.

Simulated time never gets ahead of the cycles: a step that takes long, or a slow machine,
takes longer on the wall and changes nothing in the world.

.. example:: system_lockstep

The component runs ten cycles per second, and each step works for 150 ms: more than its
period, so it cannot keep up in real time. Each second of the domain's time it says how
many cycles ran in it. It needs Gazebo with its clock and the control service of the world
bridged to ROS 2 (``/world/<world>/control``):

.. code-block:: console

   $ export RMW_IMPLEMENTATION=rmw_zenoh_cpp
   $ ros2 run rmw_zenoh_cpp rmw_zenohd &                 # the Zenoh router
   $ gz sim -r -s empty.sdf &                            # a world, without a window
   $ ros2 run ros_gz_bridge parameter_bridge /clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock \
       /world/empty/control@ros_gz_interfaces/srv/ControlWorld &
   $ ros2 run crom_examples system_lockstep 150 30              # 30 s of the simulation
   Second 9: 5 cycles, 1.00 s of wall time
   Second 10: 5 cycles, 1.00 s of wall time

Its clock follows ``/clock`` by itself and Gazebo runs freely: half of the cycles are
skipped. Now, while it runs, pin the clock from another terminal:

.. code-block:: console

   $ crom clock pin gazebo empty

.. code-block:: console

   Second 8: 10 cycles, 2.52 s of wall time
   Second 9: 10 cycles, 2.52 s of wall time

Every cycle runs, at its instant of the simulation, and a second of it takes longer on the
wall: 1.5 s of steps and 1 s of the world moving at its own pace. The components see no
reset when the clock is pinned or unpinned: time goes on from where it is.

Two things to know about it:

- **It is not bit by bit**, as the replay is: the bridge between CROM and Gazebo is
  asynchronous. It guarantees that no cycle is skipped and that the world does not move
  while a step computes; it does not guarantee the same digits in two runs.
- **It never leaves the world stopped.** While the world cannot be driven (it is not
  there, it does not answer in 10 s, or a cycle does not) the daemon says so, follows
  ``/clock`` meanwhile and tries again every 5 s. ``crom clock`` says what it is doing.

**What you learned:** the clock of the domain and its sources, one at a time; what follows
it (cycles, stamps, freshness, transforms) and what is measured on the machine (deadlines);
``Time`` and ``Duration``; simulators as the source of time, and pinning the clock; one
time for the machines of a robot, and the stamps of ROS 2 nodes with clocks of their own;
``crom bag``, in the format of ``ros2 bag``; ``--clock``; and lockstep, for a recording and
for a Gazebo world: what it guarantees and what stays outside.

.. container:: crom-dark-nav

   :doc:`← Before <ch10_transforms>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch12_watching>`
