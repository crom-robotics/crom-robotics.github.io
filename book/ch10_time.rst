Time, recordings and replay
###########################

Use the cycle's time to stamp data produced in that step. To measure a duration
in domain time, subtract two timestamps from the same clock epoch:

.. code-block:: cpp

   const crom::Time stamp = cycle.now();
   const crom::Duration age = stamp - last_sample;
   const double milliseconds = age.milliseconds();

Run ``crom clock`` to see which source is active. The domain can follow the system
clock, ROS 2 simulation time, a recording or another machine. When it resets,
discard state derived from the previous epoch before comparing timestamps.

ROS 2 nodes can opt into ``/clock`` through ``use_sim_time``. CROM gives its
activities one clock source per domain, and each cycle has one sampled time
for its computation. For debugging across several components, CROM's lockstep
replay can also wait for participating cycles before advancing the recording.
That lets you step through a failure even when the host runs some cycles more
slowly than the original robot. `ROS 2 clock design <https://github.com/ros2/design/blob/gh-pages/articles/130_ros_time.md>`__.

:ref:`Time, Duration and the cycle clock <api-clock>`

Going deeper into clocks and replay
===================================

One clock for the whole system
------------------------------

``cycle.now()`` and ``crom::now()`` give the time **of the domain**. It is one clock, kept
in a page of shared memory that every program of the domain reads, and it has one source
at a time:

.. list-table::
   :header-rows: 1
   :widths: 18 82

   * - Source
     - When
   * - ``system``
     - The clock of the system. It is the source when nobody else is
   * - ``sim``
     - While a ROS 2 node publishes ``/clock`` (Gazebo, ``ros2 bag play --clock``), the
       daemon makes the clock of the domain follow it
   * - ``replay``
     - While a recording is played with ``crom bag play --clock``
   * - ``common``
     - On a machine that follows the time of another machine of the domain

Nothing has to be set in any program: there is no ``use_sim_time`` for the loops of CROM.
Whoever gives the time is the source, whatever started first, and when the source goes
the clock is the system's again.

.. code-block:: console

   $ crom clock          # who says what time it is
   Source: replay
   Now:    1796665687.198475345
   Pace:   1 times the clock on the wall
   Resets: 2

``Pace`` is how fast that time goes against the clock on the wall (zero is time that
advances only when its source says so), and ``Resets`` counts the times time was set
back. When the source changes, or a simulator or a recording starts again, time is
**reset** and every loop is told: its cycles start afresh, and inside the step
``cycle.time_reset()`` (``cycle.time_reset`` in Python) is true once, to forget what the
step kept with stamps of the time before. Component inputs also reset their freshness state:
each keeps its value but flags it stale until a sample of the new time arrives, so a
freshness contract never takes a value of the old time as fresh. A stamp later than now is
never fresh either: it is an invalid time, counted and held as stale (:doc:`topics`). The
clock is read without spinning: a reader waits, with a bound, for the source to finish
writing it, and a source it cannot read is "not known", never taken for dead, so time does
not jump to the system clock in the middle of a simulation.

On a real robot that must never take another time, ``crom clock pin system`` keeps the
clock the system's whoever publishes ``/clock``. ``crom clock pin sim`` makes it wait for
``/clock`` instead, and ``crom clock unpin`` goes back to the default. A pin lasts as long
as the daemon.

A simulator tells its time in messages, and a message can arrive late. The clock does not
wait for it. It learns the pace of the simulator from the last messages and goes on at that
pace between two of them, so a late message delays no cycle. When the simulator stops, the
clock stops too, at most 50 ms of its time ahead. It never goes back: if it went ahead, it goes
slower until the simulator catches up.

What follows that clock, and what does not
------------------------------------------

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - Follows the clock of the domain
     - Stays on the clock of the system
   * - ``cycle.now()`` and ``crom::now()``
     - The deadline of a cycle, and its reactions
   * - **The instants of the cycles**: a loop at 500 Hz runs five hundred times per
       second *of that time*; slower if a simulation is slow, and not at all while it
       is paused
     - The budget, the time of each step and the late starts: everything ``crom ps``
       and ``crom trace`` measure
   * - The stamps you put with it, and so the ages you work out from them
     - A step that does not end (``on_stuck``)
   * - Whether an order is fresh: pausing a simulator makes no data stale
     - What your code reads from ``std::chrono`` or ``time`` by itself

The line between the two columns is this: **what the program computes with** is on the
clock of the domain, and **how long computing takes** is on the clock of the system. A
simulator or a recording that leads the time says nothing about how late a cycle is: a
step measured at 300 µs elapsed time took that long on the monotonic clock.

For the same reason, being late only has consequences while the system is the source of
time. While a simulator or a recording leads it, a cycle over its deadline is not said on
the console and sets off no reaction (``on_miss``): a simulation that runs at half speed
must not deactivate the robot. To try the reactions of :doc:`deadlines and reactions <ch04_deadlines>`, run on the clock of the
system.

In the :ref:`ROS 2 freshness example <shared-command-freshness>`, both sides of the comparison (the stamp put by ``crom::now()``
on arrival, and ``cycle.now()`` in the loop) are the clock of the domain, so the age of
the order means the same on the robot, in the simulator and during a replay.

Your ROS 2 node is still a ROS 2 node: its own clock (``node->now()``, its timers) follows
``use_sim_time`` as always. The daemon makes the clock of the domain follow ``/clock`` as
a node with ``use_sim_time`` does, so with a simulator both agree.

Recording and playing
---------------------

.. code-block:: console

   $ crom bag record -o run.mcap /cmd_vel /motor/velocity
   $ crom bag record -o run.mcap -a          # all of them, also those that appear later
   $ crom bag info run.mcap
   $ crom bag play run.mcap

``record`` writes what the topics carry until Ctrl-C, and says at the end how many
messages of each topic it wrote. It reads the shared memory of the machine, and what
ROS 2 nodes publish while ``cromd`` is running, which is the case of the topics of this
part. A file that exists is never written over.

``play`` publishes the messages again, each topic as it was announced, with the pace they
were recorded at. ``--rate 2`` changes the pace, ``--loop`` starts again at the end and
``--topics`` plays only some. Played like this, the messages are published **now**: the
stamps they carry inside are still those of the recording, and the clock is still the
system's.

The file is MCAP, the same format ``ros2 bag`` uses: each of them plays what the other
records. Use whichever you prefer.

With ``--clock``, the recording is also the time of the whole domain while it plays: each
message is published at its instant of that time, and every loop of CROM lives in the
instant that is being played. The time is told on ``/clock`` too, for ROS 2 nodes with
``use_sim_time``. It is refused if the clock already has another source.

Repeating a failure, figure by figure
-------------------------------------

A failure you see once on the robot and never again is the worst kind. With ``--clock``
the replay has the right time, but it is still a race: the recording advances at its pace
and each program keeps up as well as the machine lets it. On a loaded machine a loop may
skip a cycle that it ran the first time, and from there the results differ.

With ``--lockstep`` the recording does not only set the time: **it waits for the
programs**. For each instant:

#. The messages of that instant are published.
#. The cycles that are due at that instant run, **one at a time**, always in the same
   order (that of their names).
#. Only when all of them have ended does time go on to the next instant.

.. code-block:: console

   $ crom bag play run.mcap --lockstep --rate 1000

``--rate`` is then the fastest it may go: with 1000 it plays as fast as the programs can
compute, and with a slow machine it simply takes longer. Played again, it gives the same
again, figure by figure.

What lockstep guarantees:

- Every cycle runs, none is skipped, and each at the same instant of time as in any
  other replay.
- Two loops that are due at the same instant always run in the same order, in one
  process or in several.
- The result no longer depends on how fast or how loaded the machine is, or on which
  thread woke up first.
- A program that does not end its step in ten seconds stops the replay, which says which
  one it was. Time never goes on without it.

What it does not cover:

- **What does not go by the cycles of CROM.** A thread of your own with its own loop goes
  by itself, and so does what the executor of ROS 2 delivers (next section).
- **What your step takes from elsewhere.** A step that reads the clock of the system, a
  random number without a fixed seed, or a device, gives what those give.
- **The clock of the system.** Step times are still measured on it, so the figures of
  ``crom ps`` and ``crom trace`` differ from one replay to another. What repeats is what
  the loops compute, not how long they took.

The limit of the first part
---------------------------

Here you can see the limit of what we have done so far. The loops of CROM in your program
take part in the lockstep, but **what arrives through the callbacks of ROS 2** arrives
when the executor delivers it, with the timing of the network and of the middleware. That
is how ROS 2 is meant to work, and it is outside what CROM schedules. In
:ex:`ros2_with_crom` the order of ``/cmd_vel`` comes in through a callback, so two replays
may give the order to the loop in different cycles.

The same border showed up three times in this part:

- **Repeatability**, just above: the loop is repeated exactly, the moment a message
  reaches it is not.
- **Latency** (:doc:`periodic activities <ch03_first_loop>`): the callbacks run when the
  executor delivers their messages, outside the steps, so when an order reaches the loop
  depends on the network, the middleware and the other callbacks, not on a schedule.
- **Freshness** (:ref:`shared-command-freshness`): we put the stamp ourselves on arrival, because we do
  not know how long the message took to arrive, and an order that waited in a queue
  looks new.

For the data to be deterministic too (each cycle seeing exactly what the one before
published, being able to declare the maximum age of an input, the recording repeating that
as well), the data has to reach the loop without going through callbacks. That part of
the program has to be a **CROM component**. It is what comes next.

.. _clock-and-recording-command-options:

Clock and recording command options
===================================

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom bag`
   :until-section: ## `crom daemon`
