:nosearch:

3. Cycles: hand your loop to CROM
#################################

A loop of your own (sleep, wake up, publish) works, but nobody outside knows what the loop
is doing, whether it is late, or whether it works on data that is still valid. The talker
and the listener of the last chapter did not have one: they **handed their loop to CROM**.
You write the *step* and say when it runs; CROM runs it. This chapter is what that gives.

A relay
=======

This component reads ``/chatter`` and writes what it heard on ``/relay``, twice per second.

.. example:: relay

What CROM does for each cycle
=============================

The component says, in its constructor, **how it runs**: ``schedule(...)`` with its rate
(2 Hz here) and the ports its step uses. The class gives the **step**, and ``run()`` runs
it. In Rust there is no class to override: ``schedule`` gives the activity, which is given
its step, and ``crom::run`` runs it. A component that is not a class (the TypeScript tab)
gives the schedule and the step to ``run`` together; it is the same thing. Then, for every
cycle:

#. It waits for the instant of the cycle. The first cycle starts at once and the next ones
   at fixed instants: a late one does not move the ones after it, and those that could not
   run at all are counted as *skipped*.
#. It takes a **picture** of the inputs. During the step, ``chatter`` does not change: two
   reads always agree.
#. It checks the **contracts** of the inputs. ``chatter`` accepts data at most 2.5 s old;
   if its value is older, stamped in the future, or there is none yet, the step does not
   run: the cycle is **held**. Only accepted values count (chapter 2): a malformed message
   is refused there, and the cycle is judged on what the input already had.
#. It runs the step and measures it: how long it took, whether it ended before its
   deadline (by default, the period).

``ctx`` (``cycle`` in other languages) says which cycle this is, what time it is for the
whole cycle, and how late it started. The run ends on Ctrl-C (the cycle in progress
finishes first), when the step calls ``stop()``, after ``max_cycles``, or when the step
fails. Then ``run`` returns a report: steps, held cycles, deadline misses, skipped cycles,
the longest step and the latest start.

The rest of the chapter takes those four things one by one.

Watch it
========

.. code-block:: console

   $ ros2 run crom_examples relay
   $ ros2 run crom_examples talker
   $ crom ps

``crom ps`` shows the cycle of ``/relay``: its rate, steps, held, late and skipped cycles and
its step times:

.. code-block:: console

   /relay  local  495201  alive  1  1  -  0  running: 2.0 Hz, 9 steps, 1 held, 0 late, 0 skipped, step 24 us (max 34 us)

The relay writes those figures in shared memory as it goes, and ``crom ps`` reads them
there: the relay is never asked anything, and does not notice.

Now stop the talker: after 2.5 s the relay stops relaying, its line says ``held`` instead
of ``running``, and the count of held cycles grows. ``crom why /chatter`` says where the
data stopped: nobody is writing the topic, and one reader waits. Start the talker again
and the relay says how many cycles it held.

Fixed instants: late, skipped and held
======================================

The schedule (``hz(n)`` or ``every(period)``; a rate that cannot be is an error when the
run starts) fixes the instants of the cycles when the run starts: at 2 Hz they are 0 ms, 500 ms, 1000 ms, 1500 ms and so on. They do not depend on
how long any step takes. That is what "without drift" means: a step that takes 510 ms
makes one cycle late, but the cycle of 1000 ms still starts at 1000 ms. A loop written as
"work, then sleep 500 ms" would be 10 ms later every time, for ever.

Three things can happen to a cycle that is not "it ran in time", and they are counted
apart because they have different causes:

.. list-table::
   :header-rows: 1
   :widths: 12 36 30 22

   * -
     - What happened
     - What it points to
     - Where you see it
   * - **late**
     - The step ran, and ended after its deadline
     - The step is slow, or the machine was busy with something else
     - ``late`` in ``crom ps``; ``deadline_misses`` in the report
   * - **skipped**
     - The cycle never started: when the one before ended, its instant was already gone
     - A step that takes longer than the period
     - ``skipped`` in both
   * - **held**
     - Its instant came and the cycle was in time, but the step did not run: an input
       broke its contract
     - The data, not the time: a writer that stopped, or that is too slow
     - ``held`` in both, and the state ``held`` in ``crom ps``

Skipped cycles are **not replayed**. After a step of 1.6 s at 2 Hz, CROM does not run three
steps in a burst to catch up: those instants are gone, they are counted, and the next cycle
starts at its own instant. A control loop wants to act on now, not on the three moments it
missed.

A step that takes too long
==========================

``relay 700`` makes each step take 700 ms out of its 500 ms: every cycle ends after its
deadline, and now and then a whole cycle cannot even start and is skipped. ``crom ps``
counts both:

.. code-block:: console

   $ ros2 run crom_examples relay 700
   $ crom ps
   /relay  local  872240  alive  1  1  -  0  running: 2.0 Hz, 8 steps, 0 held, 8 late, 3 skipped, step 700.2 ms (max 700.2 ms)

The picture of the inputs
=========================

When a cycle begins, CROM looks once at every input given to ``run`` and keeps what each
one held. That is the picture. During the whole step:

- ``get`` (and ``view``) give the value of the picture, however many times you ask and
  whatever is published meanwhile;
- ``updated`` says whether the cycle began with a new value;
- ``info`` and ``age`` speak about that value.

The relay shows it. The talker writes once per second and the relay runs twice per second,
so every other cycle prints ``again``: the same value, not a new one.

.. code-block:: console

   Cycle 4: heard 'Hello World: 1' (new)
   Cycle 5: heard 'Hello World: 1' (again)
   Cycle 6: heard 'Hello World: 2' (new)

**Why it matters.** Without a picture, a step that reads its scan at the top and again
twenty lines below may get two different scans, and a step with several inputs works on a
mix of moments it cannot know. Those bugs depend on timing, so they do not show up in
tests. With the picture, a step is a function of what there was when its cycle began, and
nothing else.

Two things are outside the picture. ``drain`` still looks at the topic when it is called,
because its job is to bring what arrived. And what the step **writes** is published at
once: the picture is about inputs.

Freshness: a contract, or a question
====================================

The relay never checks how old its data is. It declares it, on the input, and CROM checks
it before every step:

.. tab-set::
   :sync-group: language

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         // The contract: the step only runs on data this recent.
         chatter.set_max_age(Some(Duration::from_millis(2500)));

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         // The contract: the step only runs on data this recent.
         chatter.set_max_age(2500ms);

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         # The contract: the step only runs on data this recent.
         chatter.max_age = 2.5

   .. tab-item:: Ada
      :sync: ada

      .. code-block:: ada

         Crom.Set_Max_Age (Chatter, 2.5);

Chapter 2 had another way of asking for recent data, ``get_fresh(max_age)``. They look
alike and do different jobs:

.. list-table::
   :header-rows: 1
   :widths: 16 42 42

   * -
     - ``max_age`` on the input
     - ``get_fresh(max_age)`` in the step
   * - What it is
     - A **contract**: what the step needs in order to run at all
     - A **question**: is this value recent enough for this use?
   * - Who checks
     - CROM, before the step, in every cycle
     - Your code, where it calls it
   * - When it does not hold
     - The step does not run. The cycle is held and counted
     - The call gives nothing, and the step goes on and decides what to do
   * - Seen from outside
     - Yes: ``held`` in ``crom ps``, the contract in ``crom check``
     - No: it is a line of your code
   * - Use it for
     - An input the step cannot work without: the scan of an obstacle avoider
     - An input the step can do without: a camera that helps when there is one

The :ex:`system_rover` example uses both in the same step. Its pilot does not drive without a
recent scan, and uses the camera only when it has a recent image:

.. code-block:: cpp

   auto scan = pilot.connect_in<String>("/scan");
   // No step without a recent scan: driving blind is not an option.
   scan.set_max_age(300ms);
   auto image = pilot.connect_in<String>("/image");
   // ...
   pilot.run(
     schedule, crom::Inputs(scan, image), [&](crom::Cycle & cycle) {
       const bool seeing = image.get_fresh(300ms) != nullptr;
       // ...
     });

**What a contract gives you.** Inside the step, an input with a contract always has a
value, and it is recent: the step needs no check of its own and cannot forget it. An input
with a contract and no value yet (nobody wrote it) holds the cycle too, so a component
that starts before its sensor simply waits for it.

**How to choose the age.** A contract below the period of the writer cannot be met: the
value is often older than that just before the next one arrives. ``crom check``
(chapter 12) says it before anything runs: a ``max_age`` below the period of its writer
is an error, and below its period plus its deadline a warning. The relay asks for 2.5 s of
a talker that writes every second, so one lost message does not hold it.

**When data stays stale.** Holding the cycles is all that happens by default: the
component is alive and on schedule, waiting. A component that should not wait for ever
says so in its schedule with ``on_stale(action, n)``: after ``n`` cycles in a row held by
a stale input it warns, deactivates the component, faults or stops the run, the same
actions as for a missed deadline (below). A run stopped that way says why (``Stale``).

Deadlines, and what to do when they are missed
==============================================

A fixed rate says when each step starts. A **deadline** says when it must have finished.
Without a deadline of its own, the deadline is the period: each step must have finished
before the next one starts. A schedule can ask for more:

.. tab-set::
   :sync-group: language

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         let schedule = Schedule::hz(50.0).deadline(Duration::from_millis(10));

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         auto schedule = crom::Schedule::hz(50.0);
         schedule.deadline(10ms);

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         self.schedule(hz=50.0, deadline=0.010)   # in the constructor; then run()

   .. tab-item:: Ada
      :sync: ada

      .. code-block:: ada

         Schedule  : Crom.Schedule := Crom.Hz (50.0);
         --  ...
         Schedule.Deadline := 0.010;

A step that goes over its deadline **is said** on the console, at once and then at most
every ten seconds, and it is counted: ``crom ps`` shows it (``late``) and the report of
``run`` has it (``deadline_misses``). The component goes on.

A slow step now and then does not have to be a failure. What usually matters is that it
repeats. ``on_miss(action, n, m)`` says what to do after ``n`` misses in the last ``m``
cycles:

.. list-table::
   :header-rows: 1
   :widths: 22 78

   * - Reaction
     - What happens
   * - warn
     - It is said, at most every ten seconds. This is what happens if you say nothing
   * - deactivate
     - The component becomes inactive: no step runs until something activates it
       (``crom lifecycle set``, chapter 6)
   * - fault
     - The error processing of a managed node: the code of the component for the
       ``error`` transition runs. If it accepts, the component is unconfigured; if it
       refuses, finalized
   * - stop
     - The run ends and says why (``DeadlineMissed``)

The reaction is said as an error on the console, and ``crom ps`` shows its cause next to
the state, for instance ``running (deactivated: deadline: 3 of the last 5 cycles over
10ms)``.

:ex:`lifecycle_watchdog` is a controller at 50 Hz whose step must take less than 10 ms. From its
cycle 20 on, one step in two takes 15 ms, as on an overloaded machine:

.. example:: lifecycle_watchdog

.. code-block:: console

   $ ros2 run crom_examples lifecycle_watchdog          # stops when it misses its deadline too often
   $ ros2 run crom_examples lifecycle_watchdog warn     # only warns, and runs its 60 cycles
   $ ros2 run crom_examples lifecycle_watchdog stuck    # its step 10 never ends
   $ ros2 run crom_examples lifecycle_watchdog daemon   # stops 2 s after the daemon of the domain is gone

**A step that does not end** is worse than a slow one, and it misses no deadline: the
deadline is looked at when the step ends. So a thread of CROM watches the steps. A step
still running after ten times its deadline (at least one second) is said, and ``crom ps``
marks it as stuck. With ``on_stuck(time, exit)`` the process ends instead, with code 70,
so that whoever supervises it starts it again: the units ``crom deploy`` creates do
(chapter 16).

Deadlines are measured on the clock of the system. When a simulator or a recording drives
the time (chapter 11), how late a cycle is says nothing, and the reactions do not count
it.

A budget
========

The deadline is when the step must have finished. The budget is how much **computing** the
step itself needs at most:

.. tab-set::
   :sync-group: language

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         let schedule = Schedule::hz(10.0)
             .deadline(Duration::from_millis(20))
             .budget(Duration::from_millis(5));

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Schedule::hz(10.0).deadline(20ms).budget(5ms)

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         self.schedule(hz=10.0, deadline=0.02, budget=0.005)

A step that takes longer than its budget is counted (``budget_overruns``) and said. A
budget is more than zero and at most the deadline.

Three different times
=====================

A schedule such as ``every(2ms).deadline(1ms).budget(300us)`` says three things that are
easy to mix up:

.. list-table::
   :header-rows: 1
   :widths: 18 42 40

   * -
     - What it is
     - Who decides it
   * - ``every(2ms)``
     - The **period**: how often a cycle starts
     - The system: at what rate this has to be controlled
   * - ``deadline(1ms)``
     - The **deadline**: how long the cycle may take to finish, at most, from the moment
       it had to start
     - The problem: how much latency it can stand (the physics, the control loop)
   * - ``budget(300us)``
     - The **budget**: how much computing the step itself needs, at most
     - The code, on that machine: it is your promise of how long it takes

The difference that matters:

- The **deadline** is a requirement from outside: "the order to the motor has to be out
  within 1 ms".
- The **budget** is a property of your code: "my step needs 300 µs of processor".

Between the two is everything that is not your code: waiting for the processor to be free,
other work of higher priority that gets in the way. These always hold:

.. code-block:: text

   budget (C)  ≤  real response time (R)  ≤  deadline (D)  ≤  period (T)
     300 µs    ≤            R             ≤      1 ms      ≤     2 ms

In the example the step computes for 300 µs, and there are 700 µs of margin for whatever
else the machine does before the cycle is late.

**What CROM uses the deadline for:**

- **Watching.** Every cycle that ends late counts as a ``deadline_misses`` and is said.
- **Reacting.** With ``on_miss``, above: stop, deactivate or fault after ``n`` misses in
  the last ``m`` cycles.
- **Finding a stuck step.** After ten times the deadline (above).
- **Giving the real-time priority.** CROM derives it from the deadline: the shorter, the
  higher (chapter 13). A deadline shorter than the period is also the way to say "this
  component is urgent".

Without a deadline of its own, the deadline is the period: the cycle only has to end
before the next one starts.

**What CROM uses the budget for:**

- **Proving, before anything runs,** that all the real-time cycles of each processor
  meet their deadlines. For each one ``crom check`` works out the worst response time
  ``R``: its budget plus what those of higher priority can take from it. And it checks
  that ``R ≤ D``. That is a line like ``C 5ms (budget), T 100ms, D 20ms: R 10ms`` in its
  output (chapter 13). Without a budget, its verdict is ``UNKNOWN``: "not proven: its
  cost is not known". ``crom check`` never turns what it does not know into a pass.
- **Warning while it runs.** A step that takes longer than its budget counts as a
  ``budget_overruns`` and is said.

**Why both are needed:**

- A **missed deadline** may not be the fault of your step. Perhaps your code took its
  300 µs, but other work of higher priority held the processor. It is a problem **of the
  system**.
- A **budget overrun** is the fault of your step: it took longer than you promised. And it
  usually warns **before** anything fails. If the step starts taking 600 µs it still
  meets the 1 ms deadline, but the proof of ``crom check`` no longer holds. That warning
  reaches you before the day when, with more load, the missed deadlines begin.

**When to use each:**

- **A deadline**, in any component where latency matters (control, safety, the chain from
  a sensor to an actuator). Make it shorter than the period when the output has to be
  ready early in the period, or to give the component more priority.
- **A budget**, in the real-time cycles you want to *guarantee*, that is, the ones
  ``crom check`` must be able to prove, and to notice when the code gets slower. It is
  best measured on the robot and not on your computer, because the same step takes a
  different time on each machine. That is why ``budgets:`` in the system file, measured
  on the robot, takes precedence over the ``budget`` of the code.
- **Without real time** (a logger, a user interface) the period is enough, and perhaps a
  deadline if you want to be told when it runs late. A budget adds little there.

One contract, from the code to the verdict
==========================================

Rate, deadline, budget, real time, processors, the ports a step owns and the guarded
states it may hold: when a cycle is made, the core builds **one execution contract** from
its schedule and its ports, validated once, with one conversion for every duration. It has:

- an **identity** (machine, process, component, activity), as fields;
- an **executor**: its real-time policy (off, try, required: chapter 13), processors and
  priority;
- an **arrival**: periodic (a period), sporadic (woken by data, requests or triggers, with
  the least gap between two steps if it is known), or both;
- a **deadline** and a **budget**. The deadline is the one declared, or the period, or the
  least gap (``at_most``). A step woken by data with none of them has **no deadline**:
  CROM does not invent one;
- the **locks** it may hold (guarded states, chapter 5) and what it **owns**.

The runtime runs that contract, ``--crom-describe`` writes it (chapter 12) and
``crom check`` reads it back into the same type. The three cannot disagree about the same
cycle.

``crom check`` gives a **verdict per property** (each response time, each processor, each
chain): ``PASS``, ``FAIL``, ``UNKNOWN`` with what is missing, or not applicable. What is
outside its model (a step with no known arrival, a deadline longer than the period, a lock
shared across processors, a cost only measured) is ``UNKNOWN``, never a number. What
``UNKNOWN`` does depends on what you declared:

- **without rigor**, a ``FAIL`` or ``UNKNOWN`` is advice (a warning);
- a contract that **declares rigor** (``realtime`` required, a deadline with ``on_miss``,
  ``chains:``, a closed system) turns them into errors: ``crom deploy`` stops, and a
  closed system does not start.

There is no global "strict" switch: what you declare is the switch.

Marking stretches of the step
=============================

Every step is traced without writing anything: when it started, when it ended. If you want
to know which part of a step takes the time, mark it with a **span**. The relay marks its
pretended work:

.. tab-set::
   :sync-group: language

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         // A stretch with a name: `crom trace` shows it under `/relay:work`.
         let _working = ctx.span("work");
         std::thread::sleep(work);

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         // A stretch with a name: `crom trace` shows it under `/relay:work`.
         const auto working = cycle.span("work");
         std::this_thread::sleep_for(work);

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         # A stretch with a name: `crom trace` shows it under `/relay:work`.
         with cycle.span('work'):
             time.sleep(work)

   .. tab-item:: TypeScript
      :sync: ts

      .. code-block:: typescript

         // A stretch with a name: `crom trace` shows it under `/relay:work`.
         if (work > 0) cycle.span('work', () => busy(work));

In Rust and C++ the span lasts until its value goes away; in Python, as long as the
``with``; in TypeScript, the function given to ``span`` (until the promise it returns
settles, if it returns one). ``crom trace stats`` lists the step as ``/relay``, the span as ``/relay:work``
and the held cycles as ``/relay:held``, each with its own times. The trace is kept in a
ring of shared memory, at the cost of a few words per step and no system call, so it is
on in a real-time step too. Chapter 12 is about ``crom trace``.

Why not callbacks?
==================

A callback runs when a message arrives. That fits code that reacts to events. A control
loop is different: it must run when its time comes, on the data there is. With a step, the
**schedule** decides when the code runs, the **contracts** decide on what data, and CROM
measures it all. The rest of the book builds on that.

Chapter 5 puts every way of running code side by side: this ``schedule`` and ``run``, sequences,
activities, chains and ``crom::run``, and when to use each.

**What you learned:** ``step()`` with a ``schedule`` declared in the constructor, and
``run()``; fixed instants, and the
difference between late, skipped and held cycles; the picture of the inputs; freshness as
a contract (``max_age``, ``on_stale``) and as a question (``get_fresh``); deadlines and
the reactions to missing them (``on_miss``, ``on_stuck``); the budget, and how period,
deadline and budget differ and what CROM uses each for; one execution contract per cycle,
and the verdicts of ``crom check``; spans.

.. container:: crom-dark-nav

   :doc:`← Before <ch02_topics>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch04_sequences>`
