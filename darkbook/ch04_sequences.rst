:nosearch:

Chains: components in a fixed order
###################################

A robot is rarely one component. A sensor reads, a filter cleans, a controller decides.
If each one runs in its own process, on its own schedule, the age of what the controller
sees depends on who woke up first. A **chain** removes that question: several components
run **one after the other, in an order you give**, in every cycle.

A pipeline
==========

Three components pass a reading through two topics in one process.
The sensor simulates a new reading by publishing the current cycle
number. This makes its age visible at the end of the pipeline.

.. list-table::
   :header-rows: 1

   * - Component and step
     - What happens during the step
   * - ``Sensor::read``
     - Publishes the cycle number on ``/raw``.
   * - ``Filter::pass``
     - Reads ``/raw`` and forwards the value unchanged on ``/filtered``.
   * - ``Controller::decide``
     - Reads ``/filtered`` and logs the reading and its age in cycles.

Give the chain one 10 Hz schedule. Each ``chain.add`` supplies a component
instance, its ports, and the member function to call for that stage.
CROM calls those functions in the order they were added. When it reaches
the filter, it samples the input from ``/raw`` before calling ``pass``.
That lets the filter see what the sensor just published in the same cycle.

.. literalinclude:: examples/pipeline.cpp
   :language: cpp

Save :download:`pipeline.cpp <examples/pipeline.cpp>` in the ``src`` directory
of the ``crom_first`` package from :doc:`ch01_getting_ready`. Add
``<depend>crom_std_msgs</depend>`` to its ``package.xml`` and add these
lines before ``ament_package()`` in ``CMakeLists.txt``.

.. code-block:: cmake

   find_package(crom_std_msgs REQUIRED)
   add_executable(pipeline src/pipeline.cpp)
   target_link_libraries(pipeline PRIVATE crom::crom crom::std_msgs)
   install(TARGETS pipeline DESTINATION lib/${PROJECT_NAME})

Rebuild and source the workspace. Run the program to see the reading
arrive at the controller in the same cycle.

.. code-block:: console

   $ ros2 run crom_first pipeline
   ...
   [controller]: Cycle 1: reading 1 (0 cycles old)
   [controller]: Cycle 2: reading 2 (0 cycles old)

Run it again in reverse order. The controller runs before the filter,
and the filter before the sensor. Each now reads the value left from
the previous cycle, so the first reading reaches the controller in cycle 3.

.. code-block:: console

   $ ros2 run crom_first pipeline reverse
   ...
   [controller]: Cycle 3: reading 1 (2 cycles old)
   [controller]: Cycle 4: reading 2 (2 cycles old)

The complete Rust, Python and Ada examples follow the same three stages.
Rust and Python call the ordered activity ``Chain`` and Ada calls it
``Sequence``. Run the packaged examples with
``ros2 run crom_examples chain_pipeline`` (Rust), ``chain_pipeline_py``
or ``chain_pipeline_ada``. Each accepts ``reverse``.

.. example:: chain_pipeline
   :languages: rust python ada

:ref:`API signatures <api-scheduling>`

Going deeper into ordered chains and activation
===============================================

.. _dark-ordered-mailbox:

Put a mailbox hand-off in one cycle
-----------------------------------

Run the :ref:`mailbox hand-off <dark-mailbox-handoff>` again with
``--ordered``. The producer and consumer keep their step methods.
The same schedule releases both steps, and the producer queues its
number before the consumer reads it.

.. literalinclude:: examples/mailbox_handoff.cpp
   :language: cpp
   :start-at: crom::Activity chain("handoff", crom::hz(5.0));
   :end-at: crom::run(chain);
   :dedent: 4

.. code-block:: console

   $ ros2 run crom_first mailbox_handoff --ordered
   $ crom trace gantt --seconds 2

Compare this trace with the run at independent rates. In the ordered run,
the consumer sees one event per cycle as long as both stages run and the
send succeeds. With independent rates, it can read several events in a step
and their age depends on when the consumer takes them.

What the order does to the age of the data
------------------------------------------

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
--------------------------------------------------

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

The cycles of a chain begin when its components are at work: the chain waits, counting
nothing, until the first of them reaches its starting state, and its grid of instants
starts there. A ``max_cycles`` of 5 is five cycles in which the stages could run, never
one spent waiting for a component to be activated.

.. code-block:: console

   $ crom ps
   COMPONENT    WHERE  PID      STATE  IN  OUT  SRV  RETRY  CYCLE
   /controller  local  1016078  alive  1   0    -    0      running: 10 Hz, 16 steps, 0 held, 0 withheld, 0 late, 0 skipped, step 9 us (max 10 us)
   /filter      local  1016078  alive  1   1    -    0      running: 10 Hz, 16 steps, 0 held, 0 withheld, 0 late, 0 skipped, step 3 us (max 6 us)
   /sensor      local  1016078  alive  0   1    -    0      running: 10 Hz, 16 steps, 0 held, 0 withheld, 0 late, 0 skipped, step 6 us (max 8 us)

Three components, one process. ``crom trace gantt`` draws the three steps in
order. Increase ``max_cycles(6)`` in the C++ example to leave more time to
inspect a live run. The packaged Rust example accepts the same limit as an
argument, for example ``ros2 run crom_examples chain_pipeline 20``.

A stage at its own rate
-----------------------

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
     - The life-cycle state it starts in, and what it does in each transition (:doc:`ch06_life_cycle`)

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
---------------------------

Real systems mix rates that do not fit in one thread: a planner that takes 80 ms cannot
be a stage of a chain at 100 Hz. A component can have **cycles with a name** besides its
main ones, each with its rate, its thread and its line in ``crom ps``
(``/controller:fast``).

Two chains at two rates need two threads, and CROM makes them: the next chapter runs
:ex:`chain_on_ports`, with a **chain** woken by the data of its inputs next to a component
that declares its schedule, and one end for all of it.

The cycles of a component share one life cycle (:doc:`ch06_life_cycle`): the main ones take the
component through it, and the named ones follow. They only run while the component is
active.

An order the integrator declares
--------------------------------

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
   $ ros2 run crom_examples system_ordered camera & ros2 run crom_examples system_ordered_cpp smoother &
   $ ros2 run crom_examples system_ordered_py pilot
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
  response of such an activity is ``UNKNOWN`` (:doc:`ch13_real_time`).
- An activity that is not the main one of its component is named ``/component:activity``.

``crom check`` (:doc:`ch12_watching`) says whether an order fits before it is used: every component
is there, all on one machine, one period, the deadlines within it, and no order that goes
against the flow of the data. It also bounds how long data takes along a chain: in an
order, a stage adds its deadline to the bound and not its period (the ``chain`` line
above).

``crom schedule`` shows the table that is in the domain, and ``crom ps`` the place of each
component in it (``[order sense_to_drive #2, +20 ms]``). A process reads the table when it
starts: one that is already running keeps what it read.

Which one to use
----------------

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
     - Nothing: each runs at its rate, and a freshness contract (:doc:`ch13_real_time`) says how old
       its data may be

:doc:`ch05_activities` compares chains with the other ways of running code: activities of one step,
``node.run`` and ``crom::run``.
