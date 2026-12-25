12. Several components in a fixed order
#######################################

Today a chain sensor → filter → control is three nodes, or three callbacks, each fired
when the message before arrives. How long the whole chain takes depends on when each
executor serves them, and the order in which they run may change from one run to the
next. With components you can say the order.

A chain
=======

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
==========================================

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

Each at its rate
================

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
==========================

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

A trigger never makes a chain late in a way you did not foresee. ``crom check`` (chapter 14)
counts every step in every cycle of its chain, which is the most a trigger can ask for.

A fast loop and a slow one in the same component
================================================

A chain is one thread: a slow step delays the ones after it. When a component has work at
very different rates (a command at 500 Hz, a plan at 10 Hz), each rate needs a thread of
its own. This is the case of a component with **several ways of executing**: it makes
activities instead of declaring one ``schedule`` (a component that does both is refused by
``run``, which says to make the step one more activity). A component can have several activities, each with its rate and its thread. They
are the activities of the first part, now made by the component with ``activity`` and kept
by it, with its inputs and outputs:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         base.activity(
           "control", crom::every(2ms).realtime(crom::Realtime::IfPermitted).inputs(encoders).outputs(motors),
           [&](crom::Cycle & cycle) {/* ... */});
         base.activity("plan", crom::hz(10.0).inputs(goal).outputs(path), [&](crom::Cycle & cycle) {/* ... */});
         crom::Activity rt("rt", crom::hz(200.0));
         rt.add(localizer, crom::Inputs(odom), [&](crom::Cycle & c) {localizer.predict(c);});
         const auto reports = crom::run(base, localizer, rt);

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         base.activity('control', follow, period=0.002, inputs=[pose], outputs=[motors])
         base.activity('plan', replan, hz=10.0, inputs=[goal], outputs=[path])
         fast = crom.Chain('fast', hz=200.0).add(localizer, predict, [odom]).add(controller, command, [pose], hz=100.0)
         reports = crom.run(base, localizer, controller, fast)

Three things happen here:

- **An activity** is a step and its schedule, in a thread CROM makes, gives a priority to
  and stops. The component keeps every activity it made: you do not have to keep the
  handle. ``crom ps`` and ``crom trace`` show it as ``/base:control``.
- **A chain** (``rt``, ``fast``) is an activity with several steps of several components,
  in a fixed order, in one thread CROM makes.
- **``crom::run``** is given components, activities of the process and chains. It runs
  every activity each component made, and the chains, until one ends, and the others end
  with it. As in chapter 3, the thread that calls it looks after the life cycle and the
  parameters of each component, with no step of it in progress. A step that would start
  meanwhile holds its cycle, so one in real time never waits.

The ports an activity names (``inputs``, ``outputs``) and those given to the steps of a
chain are its own while it runs: its outputs are written only from its steps (anything else
is refused), and its inputs show, during each step, the picture of the beginning of **its**
cycle. A component with a single activity names nothing: all its ports are that activity's.
Nobody writes a thread, a lock or a barrier. The component has one life cycle, and all its
activities follow it: their steps run while the component is active. What the activities
need to tell each other goes through ``Shared``, ``Mailbox`` and ``Guarded``, as in
chapters 5 and 6.

:ex:`chain_on_ports` is a complete program: a driver that declares its schedule and
publishes ten times per second, and a chain at 5 Hz with the perception, woken too by the
data of its two inputs, both in one ``crom::run``.

.. example:: chain_on_ports

.. code-block:: console

   $ ros2 run crom_examples chain_on_ports
   $ crom ps
   $ crom lifecycle set /driver deactivate

``crom ps`` shows ``/driver`` and ``/perception``, each with its rate, and the chain the
perception runs in. Deactivating the driver stops it, with no step of it in progress while
it happens; the perception goes on, waking at its own rate.

What wakes an activity
======================

A clock is one way to wake an activity. Its schedule can also wake it on new data of its
inputs, on a request to a server it owns, or on a trigger that another activity of the
same component raises in its own thread. In :ex:`run_trigger_between` the planner plans ten times
per second and, when it has a new path, the follower runs at once:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         Planner() : crom::Component("planner"), path_ready_(trigger("path_ready"))
         {
           activity("plan", crom::hz(10.0).raises(path_ready_), &Planner::plan);  // path_ready_.raise()
           activity("follow", crom::on(path_ready_), &Planner::follow);           // no clock
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         self.path_ready = self.trigger('path_ready')
         self.activity('plan', self.plan, hz=10.0, raises=[self.path_ready])   # self.path_ready.raise_()
         self.activity('follow', self.follow, on=[self.path_ready])            # no clock

The other schedules are written the same way:

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Schedule (C++; Python)
     - The activity runs
   * - ``crom::on_new_data(chatter_1_, chatter_2_)``; ``on_new_data=[...]``
     - as soon as one of those inputs has new data, and sleeps while none comes
       (``listener_class_trigger``)
   * - ``crom::on_request(service_)``; ``on_request=[...]``
     - as soon as its server is asked (``add_two_ints_server_class``)
   * - ``crom::on(trigger)``; ``on=[...]``
     - as soon as another activity raises the trigger
   * - ``crom::hz(20.0).on(trigger).at_most(50.0)``
     - by its clock, and also on the trigger, at most fifty times per second
   * - ``crom::hz(30.0).in_calling_thread()``; ``in_calling_thread=True``
     - in the thread that calls ``run`` and not in one of CROM, for a library that wants
       the main thread (:ex:`run_calling_thread`). At most one activity of a run says so; a run
       of a single activity runs it there anyway

In C++ the steps can be methods of the component (``&Planner::plan``), as here. In Ada the
schedules with no clock are ``Crom.On_New_Data``, ``Crom.On_Request`` and
``Crom.On_Trigger``.

Which one to use
================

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
       each time its data or a request comes. Most components start here (chapter 11)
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

Components that live as one
===========================

Several components of a process can share the life cycle of chapter 9: they are
configured, activated and shut down together. One of them is the **leader**, the one that
is asked for transitions, and the others **follow** it.

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         base.follow(robot, member("base"));     // before base has cycles; with its own code

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         base.follow_with(robot, member('base'))

Without code of its own a follower is one call, ``sensors.follow(system)``, made before
``sensors`` has any cycle. The order in which the transitions are made is fixed, and it
is the one a robot needs:

.. list-table::
   :header-rows: 1
   :widths: 22 39 39

   * -
     - Going up (``configure``, ``activate``)
     - Going down (``deactivate``, ``cleanup``, ``shutdown``)
   * - Order
     - The leader first, then the followers in the order they followed
     - First the group stops starting steps and waits for those in progress, in every
       thread. Then the followers in reverse order, and the leader last
   * - If one refuses
     - Those that had made it are taken back, in reverse order, and **nobody changes
       state**. Whoever asked is told
     - The refusal is said, and the group goes down all the same: no part of it is left
       behind

Going up is all or nothing, because a system with half of its parts active is not a
system. Going down always ends, because stopping must not depend on the agreement of the
part that is failing. No code for a transition runs during a step of the group.

In :ex:`lifecycle_group` a robot leads, and its base and its arm follow, each with its own code,
which says what it is asked. The program configures the group and then its cycles try to
activate it. The arm refuses the first time, because it is not calibrated yet, so the
robot and the base are taken back and the group starts inactive:

.. example:: lifecycle_group

.. code-block:: console

   $ ros2 run crom_examples lifecycle_group
   $ crom lifecycle set /robot activate      # now the three go up, and the robot runs
   $ crom lifecycle set /robot shutdown      # the arm, the base, and the robot last

You ask the leader, with ``crom lifecycle`` or, as the robot has code for its
transitions, with ``ros2 lifecycle set /robot activate`` or a ROS 2 life cycle manager.

Configuring again without stopping
==================================

A robot that changes its configuration goes down, takes the new values and comes up again.
Written by hand, that ends the activities, undoes their threads and makes new ones. Whatever is
asked of the program in that gap is lost, a shutdown too.

``when_quiet`` leaves the work to be done a moment later, **with no step of the group in
progress**. It never waits, so a step can ask for it:

.. example:: run_reconfigure

.. code-block:: console

   $ ros2 run crom_examples run_reconfigure 200

- The work runs in the thread that drives the life cycle, the one that called ``run``. It
  makes the transitions by hand and sets the parameters. The code of the followers runs as in
  any transition.
- What is asked from outside meanwhile (``crom lifecycle set``) waits, and is done after.
- The activities and chains, their threads and their real-time priority stay as they
  were.
- If the work fails, the run ends and says why: a robot is never left half configured in
  silence.

The planner of the example has a **rate given as a function**. A rate that is part of the
configuration is asked again each time the component becomes active, before its first step.
The rate of the chain itself does not change while it runs: its deadline and its real-time
priority were taken from it.

TypeScript has no ``when_quiet`` and no rate given as a function: a thread of CROM would have to call JavaScript. There, a component
ends its run, configures itself and runs again.

An order between processes
==========================

A chain puts its order in the code of one program. Often the components are in
different processes, written by different people in different languages, and the order is
the business of whoever puts the robot together. The system file (chapter 14) says it,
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

**What you learned:** chains, activities with steps of several components in a fixed order
within one cycle, and what the order does to the age of the data; rates of their own inside
a chain; activities and chains in a component, what can wake an activity, and when to use
each way of running; groups with one life cycle and
the order of their transitions; and an order between processes declared in the system
file (``schedule:``, ``crom schedule``), with activation by data.
