Ordered chains
##############

A sensor, a filter and a controller can run in order on one release. Put
their steps in a chain when the controller must see what the filter produced
in that same cycle. For independent rates, see :ref:`activities-rates`.
For a common lifecycle, see :ref:`lifecycle-groups`.

In a ROS 2 pipeline, topics let stages be deployed and scheduled independently.
A callback group controls which callbacks can overlap. Use a CROM chain for
stages in one process that need explicit execution order on the same release.
The filter can consume the sensor's output immediately in that chain, and the
report measures both the chain and its stages. A slow stage delays all later
stages, so give independent work its own :ref:`activity <timer-or-activity>`.

:ref:`Chain and schedule symbols <api-scheduling>`

Going deeper into ordered execution
===================================

A chain
-------

An activity, so far, had one step. A **chain** is an activity with several steps, of
several components, run in order in one thread. ``pipeline`` has three components in one
process: a sensor publishes a reading, a filter passes it on and a controller works on it,
ten times per second. As a chain:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Activity chain("pipeline", crom::hz(10.0));
         chain.add(sensor, read);
         chain.add(filter, crom::Inputs(raw_in), pass);
         chain.add(controller, crom::Inputs(filtered_in), decide);
         const auto report = crom::run(chain).chains.at(0);   // the chain, and each step

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         chain = crom.Chain('pipeline', hz=10.0)
         chain.add(sensor, read)
         chain.add(filter_, pass_on, inputs=[raw_in])
         chain.add(controller, decide, inputs=[filtered_in])
         whole, stages = chain.run_alone()

In C++ a chain is a ``crom::Activity`` made with a name and a schedule and no step, to
which ``add`` gives the steps. Python calls it ``crom.Chain``, Rust ``crom::Chain``, and Ada
``Sequence`` (``loop`` is a word of Ada). Here the chain is all the program runs, so it runs
alone: ``crom::run(chain)`` in C++, ``chain.run_alone()`` in Python and Rust. Its report has
one part for the whole chain and one per step. Next to other activities, it is given to
``crom::run`` with them (below).

.. example:: chain_pipeline

In every cycle the step of each component runs **in the order they were added**, in one
thread. Each component takes the picture of its inputs just before its own step: it works
on what the ones before published **in this same cycle**. The whole chain takes one
cycle, and always in the same order.

.. code-block:: console

   $ ros2 run crom_examples chain_pipeline
   Cycle 5: the controller works on reading 5 (0 cycles old)
   $ ros2 run crom_examples chain_pipeline reverse
   Cycle 5: the controller works on reading 3 (2 cycles old)

Run the other way round, each one works on what the next one left the cycle before: the
reading is two cycles old.

What the order does to the age of the data
------------------------------------------

The two runs have the same components, the same code and the same rate. Only the order
changes, and with it how old the data is when it is used:

.. list-table::
   :header-rows: 1
   :widths: 34 26 40

   * - How the three steps run
     - Age of the reading at the controller
     - Why
   * - A chain, in the order of the data
     - 0 cycles
     - Each step reads what the one before wrote in this cycle
   * - A chain, in reverse order
     - 2 cycles (200 ms at 10 Hz)
     - Each step reads what the next one wrote in the cycle before: one cycle is lost
       at each of the two hand-overs
   * - Three processes at 10 Hz, each waking when it happens to
     - Anything up to two periods, and different in every run
     - The age depends on which process started first

The last row is what separate processes at a fixed rate give when nothing orders them
(the end of this chapter shows it, and how to order them too). Up to one period is lost
at each hand-over, and the figure changes from one run to the next. A chain makes the
figure the smallest it can be, and the same every time. The order of execution is part of
the design, and here it is written down.

Each component keeps its identity: its freshness contracts (if one does not hold, its step
is held and the others go on), its counters, and its line in ``crom ps`` and in ``crom
trace``. ``crom trace gantt`` draws the three steps, always in order. And each is still a
node of its own for the ROS 2 tools. The rate, the deadline, real time and the end of the
run are those of the chain.

A chain begins when its components are at work. Its first cycle waits until the first of
its components has reached the state it starts in (active, or inactive for one declared to
start there); until then nothing is counted and nothing is late, and its instants are
counted from that moment. So ``max_cycles`` counts cycles in which the components could
run. Once begun, a cycle in which a component is not active goes on without its step, as
before.

Each at its rate
----------------

Not every step of a chain has to run in every cycle. What ``add`` returns says more about
a step:

.. tab-set::
   :sync-group: language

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

- **A rate of its own.** The step runs in the first cycle of the chain at or after each of
  its own instants, without drift, instead of in every one. Thirty times per second inside
  a chain at fifty is thirty times per second. It can run less often than the chain, never
  more. ``crom ps`` shows each component at its rate.
- **Its deadline.** How long after the start of the cycle of the chain the step may end.
  By default it is the deadline of the chain.
- **Code for its transitions**, as one more argument of ``add``. In a cycle of the chain a
  component is first taken through the transitions asked of it, and then its step runs, if
  it is active.

When something new arrives
--------------------------

A rate says how often a step runs, not when its data comes. An estimator at 10 Hz works on
a reading up to 100 ms after it was taken. Running it at the rate of the sensor costs the
processor of every reading. What it needs is to run **also** when there is something new. A
step that knows it raises a **trigger**, and the steps after it that listen to the trigger
run in that same cycle:

.. example:: chain_triggers

Three things are declared, and nothing else happens:

- ``raises``: the step that may raise the trigger. It does it in its step, when *it*
  decides there is something new. Running or publishing raises nothing by itself.
- ``on``: the step that also runs when the trigger was raised, in the same cycle and in the
  order of the chain. It keeps its own rate as well.
- ``at_most``: how often it runs at most, however often it is asked. A trigger that comes
  too soon is not lost: it waits for the first cycle in which the step may run. A fast sensor
  cannot drag a slow step to its rate.

.. code-block:: console

   $ ros2 run crom_examples chain_triggers 100
   $ crom trace stats

``crom trace stats`` shows ``/estimator:triggered`` and ``/estimator:deferred``: the cycles
run for the news, and the news that had to wait. A cycle run for a trigger puts the next one
by the clock a whole period away, so the step does not run twice for nothing.

Triggers add work to the chain; allow for their rate in its timing contract. ``crom check`` (:doc:`system checks <ch14_system>`)
counts every step in every cycle of its chain, which is the most a trigger can ask for.

When somebody asks
------------------

A step can also run when its servers are asked (``on_request``). A request is one call
that somebody waits for, so it is served **as it comes**, also between the cycles of its
chain: a chain that looks at a battery every ten seconds still answers its service at
once, not at its next cycle.

.. example:: chain_on_requests

.. code-block:: console

   $ ros2 run crom_examples chain_on_requests
   $ ros2 run crom_examples add_two_ints_client 2 3

- **Without** ``at_most``, the step runs on each request as it comes. Its contract then has
  no least gap between runs, so ``crom check`` says ``UNKNOWN`` for its response and that of
  its chain until one is declared.
- **With** ``at_most`` (50 per second in the example), a request that comes sooner waits for
  the gap to end, several waiting are served in one run, and the chain wakes for it when the
  gap ends, not at its next tick. ``crom check`` analyses the step with that gap.
- A step woken only by data keeps the rule of triggers: without ``at_most``, at most one run
  for data per cycle of its chain. Data carries the latest value, and the next cycle sees it.
  A step woken by both follows the rule of its requests.

Which one to use
----------------

Every way of running the steps of components is an activity, run by the same engine. They
differ in who makes the thread and in how many steps run in it:

.. list-table::
   :header-rows: 1
   :widths: 26 26 48

   * - How
     - Threads
     - Use it when
   * - ``step`` + ``schedule``, with ``node.run()`` or ``crom::run(a, b)``
     - The one that calls ``node.run()``; one per component with ``crom::run``
     - One component executes in one way: at one rate (the timer of a ROS 2 node), or
       each time its data or a request comes. Most components start here (:doc:`the component chapter <ch11_component>`)
   * - Activities (``component.activity``) with ``crom::run``
     - One per activity, made by CROM
     - One component has work at different rates or priorities, or work that waits for
       data, requests or triggers: a fast command and a slow plan, a real-time part and one
       that is not
   * - A chain (``crom::Activity`` + ``add``) with ``crom::run``
     - One per chain, made by CROM
     - Several components form a chain, and the data must cross it in one cycle, always
       in the same order. Several chains at different rates can run in one process, next
       to activities

The rule of thumb: put in the **same** thread (a chain) what must happen in order, and in
**different** threads (activities, chains) what must not wait for each other. A component
can also be in both: a step of a fast chain and an activity of its own, each a cycle with a
name (``/controller:fast``).

.. _ordered-processes:

An order between processes
--------------------------

A chain puts its order in the code of one program. Often the components are in
different processes, written by different people in different languages, and the order is
the business of whoever puts the robot together. The system file (:doc:`system checks <ch14_system>`) says it,
and no component changes:

.. code-block:: yaml

   schedule:
     sense_to_drive:
       order: [/camera, /smoother, /pilot]
       period: 100ms

The activities of an ``order`` (``/component``, or ``/component:activity`` for one that
is not the main one) are of one machine and run one after the other in every period, each
seeing what those before it wrote in that same period. Processes cannot hand the
processor to each other as the steps of a chain do, so each one is given an **offset**
in the period of the machine, taken from the deadlines: the first at the beginning, the
second when the deadline of the first is over, and so on. ``period`` is that of all of
them; without it, the one they declare, which must be the same.

:ex:`system_ordered` in ``crom_examples`` is the pipeline again, as three processes in three
languages. Each stage declares a deadline of 20 ms:

.. code-block:: console

   $ F=$(ros2 pkg prefix crom_examples)/share/crom_examples/ordered.system.yaml
   $ crom schedule set $F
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

``crom schedule set`` runs ``crom check`` first, and nothing is written unless it fits:
every activity is there, on one machine, with one period, the deadlines fit within it,
and the order does not go against the flow of the data. Then the table goes into the
domain, and each process takes its place when it starts (one that already runs keeps what
it read). The pilot now works on the reading of that same period, always as old as the
deadlines before it: about 40 ms. Take the order away (``crom schedule clear``) and start
the same three programs: the readings are of any age up to two periods, the last row of
the table above. No code changed.

``crom schedule`` shows the table, and ``crom ps`` the place of each activity (``[order
sense_to_drive #2, +20 ms]``).

The same section of the file can say that an activity runs **when its data arrives**
instead of by the clock:

.. code-block:: yaml

   schedule:
     activation:
       /planner_node: on /goals

The activity then runs when its input has new data. With none in a period it runs at its
period anyway, and the input counts as stale. It is for work that only makes sense when
something new comes (a goal, a map), without a rate to choose for it.

The three ways to give an order, side by side:

.. list-table::
   :header-rows: 1
   :widths: 24 24 52

   * - Where the order is
     - Who decides it
     - What it gives
   * - A chain
     - The programmer, in the code
     - Components of one process, one right after the other: the data crosses the chain
       in one cycle
   * - ``schedule: order:``
     - Whoever integrates the system, in the system file
     - Activities of one machine, in any process and language, each at its offset: the
       data crosses the chain in the sum of the deadlines before
   * - Nothing
     - Nobody
     - Each one wakes when it happens to: up to a period more at each hand-over

Configure the machine order
===========================

.. crom-section:: /_external/CROM/docs/deploy.md
   :from-section: ## The order of a machine: `schedule:`

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom schedule`
