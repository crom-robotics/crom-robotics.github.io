:nosearch:

4. Chains: components in a fixed order
######################################

A robot is rarely one component. A sensor reads, a filter cleans, a controller decides.
If each one runs in its own process, on its own schedule, the age of what the controller
sees depends on who woke up first. A **chain** removes that question: several components
run **one after the other, in an order you give**, in every cycle.

A pipeline
==========

A sensor, a filter and a controller in one process, ten times per second. A chain is an
activity (chapter 5) with a name, a schedule and several steps, one per component, in the
order they are added:

.. tab-set::
   :sync-group: language

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         let mut chain = Chain::new("pipeline", Schedule::hz(10.0));
         chain.add(&sensor, &mut raw, read)?;
         chain.add(&filter, (&mut raw_in, &mut filtered), pass)?;
         chain.add(&controller, &mut filtered_in, decide)?;
         let report = chain.run_alone()?;

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Activity chain("pipeline", crom::hz(10.0));
         chain.add(sensor, read);
         chain.add(filter, crom::Inputs(raw_in), pass);
         chain.add(controller, crom::Inputs(filtered_in), decide);
         const auto report = crom::run(chain).chains.at(0);

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         chain = crom.Chain('pipeline', hz=10.0)
         chain.add(sensor, read)
         chain.add(filter_, pass_on, inputs=[raw_in])
         chain.add(controller, decide, inputs=[filtered_in])
         whole, stages = chain.run_alone()

In C++ a chain is a ``crom::Activity`` made without a step; Rust and Python call it
``Chain``, and Ada keeps the name ``Sequence`` (``loop`` is a word of Ada). This program runs
nothing else, so the chain runs alone: ``run_alone()`` in Rust and Python,
``crom::run(chain)`` in C++. Next to other activities it is given to ``crom::run`` with them
(chapter 5).

.. example:: chain_pipeline

Each reading is the number of the cycle that produced it, so the controller can tell how
old what it works on is:

.. code-block:: console

   $ ros2 run crom_examples chain_pipeline
   Cycle 1: the controller works on reading 1 (0 cycles old)
   Cycle 2: the controller works on reading 2 (0 cycles old)

Now run it the other way round:

.. code-block:: console

   $ ros2 run crom_examples chain_pipeline reverse
   Cycle 3: the controller works on reading 1 (2 cycles old)
   Cycle 4: the controller works on reading 2 (2 cycles old)

Same components, same code: only the order changed, and the reading is two cycles old.

What the order does to the age of the data
==========================================

The rule behind both results is one sentence: **each component takes the picture of its
inputs right before its own step**, not when the cycle of the chain begins. So a
component sees what the ones before it wrote in this same cycle, and what the ones after
it wrote in the cycle before.

Follow one reading through cycle 5, at 10 Hz:

.. list-table::
   :header-rows: 1
   :widths: 22 39 39

   * -
     - sensor, filter, controller
     - controller, filter, sensor
   * - First step
     - The sensor writes reading 5
     - The controller reads what the filter left in cycle 4: reading 3
   * - Second step
     - The filter reads reading 5 and passes it on
     - The filter reads what the sensor left in cycle 4, reading 4, and passes it on
   * - Third step
     - The controller works on reading 5
     - The sensor writes reading 5
   * - Age of what the controller uses
     - 0 cycles: a few microseconds
     - 2 cycles: 200 ms

Each link of the chain that runs **against** the order costs one whole period. With three
components in the wrong order, a robot at 10 Hz decides on what its sensor saw 200 ms ago,
and at 1 m/s that is 20 cm.

Now think of the same three components in three processes, each with its own loop at
10 Hz and nothing that orders them. Every link costs between nothing and one period,
depending on which process happened to start first, and it can change every time the
system starts. The reading is of any age up to two periods. That is the question a
chain removes: the age is a decision you make and can read in the code, not an
accident of the scheduler.

The order should follow the flow of the data: who writes before who reads. When the data
goes round in a loop (the controller commands the driver, the driver feeds the sensors),
one link has to go against the order, and you choose which one.

What a chain shares, and what each component keeps
==================================================

A chain is one thread that runs several components. Some things belong to the chain, and
the rest stays with each component:

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - Of the chain
     - Of each component
   * - The thread, and its real-time scheduling
     - Its name, and its node in the ROS 2 graph
   * - The schedule: rate and deadline, unless a component says otherwise
     - Its inputs and outputs, and its freshness contracts
   * - The end of the run: Ctrl-C, ``max_cycles``, a ``stop()``
     - Its counters, its line in ``crom ps``, its trace
   * - The report of the whole (``whole``)
     - Its own report (``stages``, in order)

When the contract of one component does not hold, **only its step is held**: the others
still run. A filter without data does not stop the sensor before it or the watchdog after
it. And the deadline counts for every component **from the start of the cycle of the
chain**: the third component is late if it ends after the deadline, also when the
time went in the first two.

.. code-block:: console

   $ crom ps
   COMPONENT    WHERE  PID      STATE  IN  OUT  SRV  RETRY  CYCLE
   /controller  local  1016078  alive  1   0    -    0      running: 10 Hz, 16 steps, 0 held, 0 late, 0 skipped, step 9 us (max 10 us)
   /filter      local  1016078  alive  1   1    -    0      running: 10 Hz, 16 steps, 0 held, 0 late, 0 skipped, step 3 us (max 6 us)
   /sensor      local  1016078  alive  0   1    -    0      running: 10 Hz, 16 steps, 0 held, 0 late, 0 skipped, step 6 us (max 8 us)

Three components, one process. ``crom trace gantt`` draws the three steps, always in
order. A number as argument (``pipeline 20``) stops the run after that many cycles.

A stage at its own rate
=======================

Not everything in a pipeline has to run in every cycle. What ``add`` gives back is a
**stage**, and a stage can be told more:

.. tab-set::
   :sync-group: language

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         chain.add(&controller, &mut scan, command)?.hz(30.0);                     // its own rate
         chain.add(&planner, &mut map, plan)?.every(HALF_A_SECOND).deadline(SOON);

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         chain.add(controller, crom::Inputs(scan), command).hz(30.0);          // its own rate
         chain.add(planner, crom::Inputs(map), plan).every(500ms).deadline(200ms);

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         chain.add(controller, command, inputs=[scan], hz=30.0)             # its own rate
         chain.add(planner, plan, inputs=[map_], period=0.5, deadline=0.2)

.. list-table::
   :header-rows: 1
   :widths: 26 74

   * - A stage says
     - What it means
   * - ``hz(n)``, ``every(period)``
     - A rate of its own, slower than the chain's. The stage has its own fixed
       instants, and runs in the first cycle of the chain at or after each of them
   * - ``deadline(d)``
     - How long after the start of the cycle of the chain it may end. By default, the
       deadline of the chain
   * - ``cycle(name)``
     - These are not the main cycles of the component but others with this name, so that
       the same component can also run somewhere else (the next section)
   * - ``start_in(state)``, code for its transitions
     - The life-cycle state it starts in, and what it does in each transition (chapter 6)

**The rate is kept without drift**, whatever the two rates are. Thirty times per second in
a chain at fifty is thirty times per second: the stage runs in three cycles out of
five, not "every other cycle", which would be twenty-five. A stage cannot be more often
than its chain, and ``run`` says so. ``crom ps`` shows each stage at its own rate.

**What it does to the age.** A slower stage still takes its picture right before its own
step, so in the cycles where it runs it sees what the stages before it just wrote. The
stages after it read what it last wrote, which may be several cycles old: up to its own
period. That is the right thing for a filter at 10 Hz in front of a controller at 50 Hz:
the controller always has the newest filtered value there is, and never waits for one.

A fast chain and a slow one
===========================

Real systems mix rates that do not fit in one thread: a planner that takes 80 ms cannot
be a stage of a chain at 100 Hz. A component can have **cycles with a name** besides its
main ones, each with its rate, its thread and its line in ``crom ps``
(``/controller:fast``).

Two chains at two rates need two threads, and CROM makes them: the next chapter runs
:ex:`two_rates`, with a fast **chain** (the sensor, and the controller's ``fast`` cycles at
50 Hz) and a slow **activity** of the controller, and one life and one end for all of it.

The cycles of a component share one life cycle (chapter 6): the main ones take the
component through it, and the named ones follow. They only run while the component is
active.

An order the integrator declares
================================

A chain puts its order in the code of one program. Often the components are in
different processes, written by others, in other languages, and the order is the business
of whoever puts the robot together. The system file says it, and no component changes:

.. code-block:: yaml

   schedule:
     sense_to_drive:
       order: [/camera, /smoother, /pilot]
       period: 100ms

``ordered.system.yaml`` of ``crom_examples`` (installed in its ``share/crom_examples``) orders
three processes in three languages, each a plain component at 10 Hz with a deadline of
20 ms. ``crom schedule set ordered.system.yaml`` checks the system and
puts the order in the domain; each process takes it when it starts:

.. code-block:: console

   $ crom schedule set ordered.system.yaml
   crom check: 3 components in 3 processes
       order sense_to_drive: every 100ms, /camera 20ms → /smoother 20ms → /pilot 20ms
       chain raw_to_smooth (/raw → /smoother → /smooth): at most 40ms (limit 50ms)
   fine: 0 errors, 0 warnings
   /camera  order sense_to_drive #1, +0 ms
   /smoother  order sense_to_drive #2, +20 ms
   /pilot  order sense_to_drive #3, +40 ms
   (each process takes it when it starts)
   $ ros2 run crom_examples ordered camera & ros2 run crom_examples ordered_cpp smoother &
   $ ros2 run crom_examples ordered_py pilot
   Cycle 23: the pilot works on a reading 39 ms old

**How processes are ordered without talking to each other.** Nobody sends a signal to
anybody. Each process is given an **offset** in the period of the machine, and starts its
cycles there: the camera at the start of every period, the smoother 20 ms later, the
pilot 40 ms later. The offsets come from the deadlines: the second starts when the
deadline of the first is over, and so on. If the camera keeps its deadline, its reading is
there when the smoother starts. The pilot always works on the reading of the same period,
about 40 ms old.

That is why a deadline matters in an order: it is the room each stage is given. A long
deadline pushes everything after it later. If a stage does not keep its deadline, its
value may not be there when the next one starts, and the late cycle is counted and said as
always.

Without the order (``crom schedule clear``) the same three give readings of any age up to
two periods, depending on when each started.

What else the ``schedule:`` of a system file says:

- **Two of an order in the same process** do not wait for their place: the next starts as
  soon as the one before ends, with its offset as the latest.
- ``period`` is that of all of them. Without it, it is the one they declare, which must
  be the same.
- ``activation: /planner: on /goals`` runs a component when its input has new data
  instead of by the clock. With none in a period it runs at its period anyway, and the
  input counts as stale.
  ``/planner: { on: /goals, at_most: 5 }`` also says how often at most (times per second):
  data that comes sooner waits for the least gap. ``crom check`` takes that gap as how
  often it may come, and as its deadline when its code gives none; without it, the
  response of such an activity is ``UNKNOWN`` (chapter 3).
- An activity that is not the main one of its component is named ``/component:activity``.

``crom check`` (chapter 12) says whether an order fits before it is used: every component
is there, all on one machine, one period, the deadlines within it, and no order that goes
against the flow of the data. It also bounds how long data takes along a chain: in an
order, a stage adds its deadline to the bound and not its period (the ``chain`` line
above).

``crom schedule`` shows the table that is in the domain, and ``crom ps`` the place of each
component in it (``[order sense_to_drive #2, +20 ms]``). A process reads the table when it
starts: one that is already running keeps what it read.

Which one to use
================

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - You have
     - Use
   * - Components of one program whose order matters
     - A chain: the order is in the code, data crosses the pipeline in the same cycle,
       and there is one thread to schedule
   * - Components in several processes or languages, on one machine, whose order matters
     - An ``order`` in the system file: nobody's code changes, and the data is as old as
       the offsets say
   * - Components that only need recent data, not an exact order
     - Nothing: each runs at its rate, and a freshness contract (chapter 3) says how old
       its data may be

Chapter 5 compares chains with the other ways of running code: activities of one step,
``node.run`` and ``crom::run``.

**What you learned:** chains, and running one alone; each component takes its picture right before its own
step, so the order decides the age of the data; what a chain shares and what each
component keeps; stages with a rate of their own; cycles with a name; the order declared
in the system file, with offsets taken from the deadlines.

.. container:: crom-dark-nav

   :doc:`← Before <ch03_cycles>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch05_activities>`
