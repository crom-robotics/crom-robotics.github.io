4. Deadlines: knowing when you are late, and what to do
#######################################################

A fixed rate says when each step starts. A deadline says when it must have finished, and
adds what the rate does not say: whether a step that took twice what was expected is a
problem. With CROM the deadline is declared and watched.

Declaring the deadline
======================

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Activity control("control", crom::Schedule::every(2ms).deadline(1ms));

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         control = crom.activity('control', control_step, period=0.002, deadline=0.001)

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         let every = Schedule::every(Duration::from_millis(2));
         let mut control = me.activity("control", every.deadline(Duration::from_millis(1)))?;

   .. tab-item:: Ada
      :sync: ada

      .. code-block:: ada

         Control.Create
           ("control", (Period => 0.002, Deadline => 0.001, others => <>),
            To_Control, Controlling'Access);

   .. tab-item:: TypeScript
      :sync: ts

      .. code-block:: typescript

         const control = run({ hz: 500, name: 'control', deadline: 0.001 }, controlStep);

The Rust, Ada and TypeScript tabs of this chapter are for a program of those languages that
takes its schedule from CROM in the same way (chapter 6 has one, complete). Times are in
seconds in TypeScript, as in Python; a schedule that cannot be (a rate of zero, a deadline
longer than a day) is an error when the run starts, which says what is wrong. So is a time
that is negative, not a number, infinite, or so small that it rounds to zero nanoseconds:
every language converts it with the same rule, in the core.

Without a deadline of its own, the deadline is the period: each step must have finished
before the next one starts. Here we ask for more: that it finishes within 1 ms.

A step that goes over its deadline **is said** on the console, at once and then at most
every ten seconds, and it is counted: ``crom ps`` shows it (``late``) and the report of
``run`` has it (``deadline_misses``).

Reacting
========

A slow step now and then does not have to be a failure. What usually matters is that it
repeats. The schedule says what to do when it happens several times in the last cycles:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Schedule::every(2ms)
           .deadline(1ms)
           .on_miss(crom::Miss::Stop, 3, 5);   // 3 misses in the last 5 cycles: stop

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         control = crom.activity(
             'control', control_step, period=0.002, deadline=0.001,
             on_miss=('stop', 3, 5))             # 3 misses in the last 5 cycles: stop

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         every.deadline(Duration::from_millis(1))
             .on_miss(Miss::Stop, 3, 5)   // 3 misses in the last 5 cycles: stop

   .. tab-item:: Ada
      :sync: ada

      .. code-block:: ada

         --  3 misses in the last 5 cycles: stop
         (Period => 0.002, Deadline => 0.001,
          On_Miss => Crom.Stop, Miss_After => 3, Miss_Within => 5, others => <>)

   .. tab-item:: TypeScript
      :sync: ts

      .. code-block:: typescript

         run({ hz: 500, name: 'control', deadline: 0.001,
               onMiss: ['stop', 3, 5] }, controlStep);   // 3 misses in the last 5 cycles: stop

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Reaction
     - What happens
   * - ``Miss::Warn`` (``'warn'``)
     - it is said, at most every ten seconds (this is what happens if you say nothing)
   * - ``Miss::Deactivate`` (``'deactivate'``)
     - the program becomes inactive: no step of any of its activities runs until something
       activates it
   * - ``Miss::Fault`` (``'fault'``)
     - the error processing of managed nodes: the ``error`` transition of the life cycle
   * - ``Miss::Stop`` (``'stop'``)
     - the run ends and says why (``crom::Stop::DeadlineMissed``)

The reaction is said as an error on the console, and ``crom ps`` shows its cause next to
the state, for instance ``running (deactivated: deadline: 3 of the last 5 cycles over
1ms)``. The life cycle is the subject of chapter 9.

The same reactions answer other faults the cycles see, each with its own count:

- ``on_stale``: an input that keeps breaking its freshness contract (chapter 11).
- ``on_daemon_lost``: the daemon of the machine, ``cromd``, gone for longer than declared
  (3 s if nothing is said; it is said once, and once more when it is back). Components keep
  exchanging data without it, but the link with ROS 2, the modes and the restarts go with
  it. ``.on_daemon_lost(crom::Miss::Stop, 2s)`` in C++ ends the run
  (``crom::Stop::DaemonLost``) for a program that systemd should start again.
- ``on_alloc``: a real-time step that allocates memory (chapter 7).

The :ex:`lifecycle_watchdog` example of ``crom_examples`` shows the four reactions. It is written as a
component (chapter 11), but its schedule is the one you are reading about:

.. code-block:: console

   $ ros2 run crom_examples lifecycle_watchdog_cpp

A budget
========

The deadline is when the step must have finished. The budget is how much **computing** the
step itself needs at most:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Schedule::every(2ms).deadline(1ms).budget(300us)

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         crom.activity('control', control_step, period=0.002, deadline=0.001, budget=0.0003)

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         every.deadline(Duration::from_millis(1)).budget(Duration::from_micros(300))

   .. tab-item:: Ada
      :sync: ada

      .. code-block:: ada

         (Period => 0.002, Deadline => 0.001, Budget => 0.0003, others => <>)

   .. tab-item:: TypeScript
      :sync: ts

      .. code-block:: typescript

         run({ hz: 500, name: 'control', deadline: 0.001, budget: 0.0003 }, controlStep);

A step that takes longer than its budget is counted (``budget_overruns``) and said.

Three different times
=====================

``every(2ms).deadline(1ms).budget(300us)`` says three things that are easy to mix up:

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
- **Knowing it from inside.** ``cycle.deadline_misses()`` and ``cycle.skipped()`` say how many
  cycles ended late, and how many never started, before this one. A step can lower its own
  load (fewer iterations, a coarser map) before a reaction has to stop it.
- **Reacting.** With ``on_miss``, above: stop, deactivate or fault after ``n`` misses in
  the last ``m`` cycles.
- **Finding a stuck step.** After ten times the deadline (next section).
- **Giving the real-time priority.** CROM derives it from the deadline: the shorter, the
  higher (chapter 7). A deadline shorter than the period is also the way to say "this
  loop is urgent".

Without a deadline of its own, the deadline is the period: the cycle only has to end
before the next one starts.

**What CROM uses the budget for:**

- **Proving, before anything runs,** that all the real-time activities of each processor
  meet their deadlines, if their steps keep the budgets declared. For each one ``crom check`` works out the worst response time
  ``R``: its budget plus what those of higher priority can take from it. And it checks
  that ``R ≤ D``. That is a line like ``C 5ms (budget), T 100ms, D 20ms: R 10ms`` in its
  output (chapter 14). Without a budget, ``crom check`` says ``UNKNOWN``: it cannot prove
  anything, and it says what is missing.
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

- **A deadline**, in any loop where latency matters (control, safety, the chain from a
  sensor to an actuator). Make it shorter than the period when the output has to be ready
  early in the period, or to give the loop more priority.
- **A budget**, in the real-time activities you want to *guarantee*, that is, the ones
  ``crom check`` must be able to prove, and to notice when the code gets slower. It is
  best measured on the robot and not on your computer, because the same step takes a
  different time on each machine. That is why ``budgets:`` in the system file, measured
  on the robot, takes precedence over the ``budget`` of the code.
- **Without real time** (a logger, a user interface) the period is enough, and perhaps a
  deadline if you want to be told when it runs late. A budget adds little there.

A step that does not end
========================

A step that hangs (a blocked driver, an endless loop) is worse than a slow one. If it is
still running after ten times its deadline (at least one second), it is said and ``crom
ps`` marks it as stuck. If you prefer the process to end, so that whoever supervises it
starts it again:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Schedule::every(2ms).deadline(1ms).on_stuck(2s, crom::Stuck::Exit)

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         crom.activity('control', control_step, period=0.002, deadline=0.001,
                       on_stuck=(2.0, 'exit'))

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         every.deadline(Duration::from_millis(1)).on_stuck(Duration::from_secs(2), Stuck::Exit)

   .. tab-item:: Ada
      :sync: ada

      .. code-block:: ada

         (Period => 0.002, Deadline => 0.001, Stuck_After => 2.0, On_Stuck => Crom.Stuck_Exit, others => <>)

   .. tab-item:: TypeScript
      :sync: ts

      .. code-block:: typescript

         run({ hz: 500, name: 'control', deadline: 0.001, onStuck: [2, 'exit'] }, controlStep);

The process ends with code 70. The units ``crom deploy`` creates start it again
(:doc:`deploying`).

Marking stretches of the step
=============================

Every step is traced without writing anything. If you want to know which part of a step
takes the time, mark it:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         control.step([&](crom::Cycle & cycle) {
           {
             auto s = cycle.span("filter");
             filter();
           }
           auto s = cycle.span("command");
           command();
         });

      Each mark lasts until its value is destroyed.

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         def control_step(cycle):
             with cycle.span('filter'):
                 filter()
             with cycle.span('command'):
                 command()

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         // In the step:
         {
             let _filtering = ctx.span("filter");
             filter();
         }
         let _commanding = ctx.span("command");
         command();

      Each mark lasts until its value is dropped.

   .. tab-item:: TypeScript
      :sync: ts

      .. code-block:: typescript

         function controlStep(cycle: Cycle): void {
           cycle.span('filter', () => filter());
           cycle.span('command', () => command());
         }

      The mark lasts as long as the function given to ``span``; if it returns a promise,
      until the promise settles.

``crom trace`` (chapter 8) shows the steps and their marks.

**What you learned:** the deadline and the reactions when it is missed (``on_miss``); the
budget, and how period, deadline and budget differ and what CROM uses each for; stuck
steps (``on_stuck``); and the marks inside a step (``span``).
