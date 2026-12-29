Control a component through its lifecycle
#########################################

Start an actuator-facing component inactive so the normal step begins only after
activation. ROS 2 managed nodes already define the states and transitions. CROM
uses the lifecycle to gate scheduled work and waits for in-flight steps before
running transition code. An actuator component can therefore give control of its
output to the deactivation hook once the current step has finished. The hook
implements the device-specific action. `ROS 2 managed node design <https://design.ros2.org/articles/node_lifecycle.html>`__.

With the :ref:`ROS 2 graph connected <ros2-graph-setup>`, a CROM component that
exposes lifecycle services appears as a managed node. A ROS 2 lifecycle manager
or ``ros2 lifecycle`` can query its state and request transitions through the
standard services. The heater below exposes those services because it starts
inactive. In C++, ``Schedule::lifecycle_services(true)`` enables them explicitly.

Set the starting state in the constructor.

.. code-block:: cpp

   class Heater : public crom::Component
   {
   public:
     Heater() : crom::Component("heater")
     {
       schedule(crom::hz(10.0));
       start_in(crom::State::Inactive);
     }

     void step(crom::Cycle &) override { info("Heating cycle"); }
   };

Run it with ``crom::run(heater)`` and use the standard ROS 2 tools from another
terminal.

.. code-block:: console

   $ ros2 lifecycle get /heater
   $ ros2 lifecycle set /heater activate
   $ ros2 lifecycle set /heater deactivate

The step runs while the component is active. On deactivation it stops starting
new steps. ``crom lifecycle`` can request the same transitions and works on
every CROM component. Give a real device a transition hook that sets its output
to the required inactive state.

:ref:`Lifecycle states and hooks <api-lifecycle>`

Going deeper into lifecycle transitions
=======================================

The states and the transitions
------------------------------

.. list-table::
   :header-rows: 1
   :widths: 22 26 52

   * - Transition
     - From
     - To
   * - ``configure``
     - unconfigured
     - inactive
   * - ``activate``
     - inactive
     - active
   * - ``deactivate``
     - active
     - inactive
   * - ``cleanup``
     - inactive
     - unconfigured
   * - ``shutdown``
     - any
     - finalized: the run ends

There is one life cycle for the whole program, not one per activity: ``control`` and
``report`` are active together or not at all. The callbacks of a ROS 2 node in the same
program are not part of it (see below). A program that says nothing is active
from its first cycle, which is what you had until now.

What "enforced" means
---------------------

While the program is not active:

- **No step of any activity starts.** That is decided by CROM before the step is called,
  not by an ``if`` in your code. There is no way to forget it in one of the activities.
- **The threads are still there**, waiting, and the program is still in ``crom ps``, which
  says ``inactive`` (or ``unconfigured``) where it said ``running``.
- **Nothing is owed.** When the program is activated again the schedule starts afresh at
  that moment. The cycles that did not run while it was inactive are not counted as
  skipped and are not caught up.
- **The thread that called** ``run`` **goes on**, because it is the one that listens for
  the next transition.

What it does not cover is what is not a loop of CROM: your ROS 2 node is still in the
graph, its publishers and subscriptions exist, and the threads of the middleware keep
receiving. We come back to this below.

Code for the transitions
------------------------

You give the function for the transitions before the run. For the activities of the
program it is one call, and ``run`` uses it:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::set_on_transition(
           [&](crom::Transition t) {
             if (t == crom::Transition::Deactivate || t == crom::Transition::Shutdown) {
               speed = 0.0;   // out of work, the motor braked
             }
             return true;     // false: refuse it
           });
         const auto reports = crom::rclcpp::run(control, report, node);

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         @crom.set_on_transition
         def on_transition(transition):
             global speed
             if transition in ('deactivate', 'shutdown'):
                 speed = 0.0   # out of work, the motor braked
             return True       # False: refuse it

         reports = crom_rclpy.run(control, report, node)

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         me.on_transition(move |transition| {
             if matches!(transition, Transition::Deactivate | Transition::Shutdown) {
                 braked.store(0f64.to_bits(), Ordering::Relaxed);   // out of work, the motor braked
             }
             Ok(())   // Err(crom::refuse("why")) refuses it; any other Err is a failure
         });
         let done = crom::run(&[me], vec![control, teleop, report], vec![])?;

   .. tab-item:: Ada
      :sync: ada

      .. code-block:: ada

         type Braking is new Crom.Transition_Handler with null record;

         overriding function On_Transition (H : in out Braking; T : Crom.Transition) return Boolean is
         begin
            if T = Crom.Deactivate or else T = Crom.Shutdown then
               Speed := 0.0;   --  out of work, the motor braked
            end if;
            return True;       --  False: refuse it
         end On_Transition;

         Brakes : aliased Braking;
         --  With the activities already created:
         Crom.Activities.Set_On_Transition (Brakes'Access);
         Crom.Activities.Run
           (Crom.Activities.Activity_List'
              (Control'Unchecked_Access, Teleop'Unchecked_Access, Report'Unchecked_Access),
            Done);

   .. tab-item:: TypeScript
      :sync: ts

      .. code-block:: typescript

         const control = run(
           {
             hz: 500,
             onTransition: (transition) => {
               if (transition === 'deactivate' || transition === 'shutdown') speed = 0;
               return true;   // false: refuse it
             },
           },
           step,
         );

      The run without a name is the main one of the process: it drives its life cycle.
      A TypeScript program that is not a component has runs, not activities, so here the
      code goes with that run.

A component (:doc:`the component chapter <ch11_component>`) has its own function: its ``on_transition`` (in C++ a virtual to
override, or code given with ``component.set_on_transition``). All its activities follow
its life cycle.

With no function, a transition is simply made when it is asked for. With one, the function
decides, and there are three outcomes:

.. list-table::
   :header-rows: 1
   :widths: 24 38 38

   * - The function
     - What happens
     - What whoever asked sees
   * - returns ``true``
     - The transition is made
     - The change: ``/ros2_with_crom: active -> inactive``
   * - returns ``false``: a **refusal**
     - The program stays in the state it was in, and goes on working as before
     - That it was refused, and the state it stays in
   * - throws: a **failure**
     - The transition is not made and nothing is undone. The program goes through its
       **error processing** (below), **and then the run ends**: the exception leaves
       ``run``
     - That it failed, not that it was refused: ``/ros2_with_crom failed to configure: its
       code failed and its run ends``

In Rust the same three are ``Ok(())`` (made), ``Err(crom::refuse("why"))`` (a refusal) and
any other ``Err``, or a panic (a failure).

A refusal is a normal answer: "not now" (a heater that refuses to clean up while it is
still hot). A failure is a defect: the code that had to open the device broke. The run
ends because the alternative is worse: a program whose ``configure`` failed would stay
there for ever, alive and waiting, with nobody knowing why.

A failure is what ROS 2 calls ``ErrorProcessing``, as an exception in a callback of
``rclcpp_lifecycle`` is. The state the program is in is no longer known, so CROM gives it
the ``error`` transition, the same one a ``Fault`` reaction raises, and its code for
``error`` decides whether it can be trusted again:

- accepted: the program is left ``unconfigured``, and a new run starts from there;
- refused, or failed again: it is ``finalized`` **for good**. CROM keeps why, and neither
  a run nor a transition takes it further: it has to be made anew, as a finalized node of
  ROS 2.

The run that drives it still ends with the error, recovered or not: a defect in the code of
a transition ends the program visibly. A panic or exception inside that code never leaves a
lock half taken behind.

Where that code runs, and why it needs no lock
----------------------------------------------

The code of the transitions runs in the thread that called ``run`` (:doc:`periodic activities <ch03_first_loop>`), and
**never at the same time as a step**. When a transition is asked for, CROM does this:

#. It closes the door: from now on no step of any activity starts. A cycle whose instant
   comes meanwhile is not made to wait. It is **withheld**: it does not run, it is counted
   (``withheld`` in ``crom ps`` and in the report, apart from ``held``, which counts only
   broken contracts), and its thread goes on to the next instant. So a real-time loop
   never waits for a transition.
#. It waits until the steps that were already in progress have ended, in every thread.
#. It calls your function, and makes the transition or not.
#. It opens the door again.

So this code may touch what the steps use (``speed``, here) without a lock, and the steps
need no lock either. It is not a real-time thread: the code of a transition may allocate,
open a device or load a file. But no step runs while it does, so what is slow belongs in
``configure``, when nothing is active yet, and ``deactivate`` should be short.

One consequence: a transition waits for the step in progress. If a step never ends, no
transition can be made, not even ``deactivate``. That is the case ``on_stuck`` of chapter
4 is for.

Asking from outside
-------------------

With ``crom lifecycle``, by the name of your program:

.. code-block:: console

   $ crom lifecycle set /ros2_with_crom deactivate
   /ros2_with_crom: active -> inactive
   $ crom lifecycle get /ros2_with_crom
   inactive
   $ crom lifecycle set /ros2_with_crom configure
   crom: /ros2_with_crom is inactive: it cannot configure from there
   $ crom lifecycle set /ros2_with_crom activate
   /ros2_with_crom: inactive -> active

The Python program is ``/ros2_with_crom_py``, and those of :ex:`run_process` are
``/run_process``, ``/run_process_cpp`` and so on: CROM names the program as its executable.

With ``deactivate`` the loop stops with the motor braked, and with ``activate`` it goes on.
The node's callbacks are not stopped: this life cycle governs the activities of CROM,
and the subscription keeps taking orders, which the loop finds old when it comes back.
A ROS 2 node has its own life cycle (a managed node), and the two stay apart. An activity
made with ``spin_at`` (:doc:`periodic activities <ch03_first_loop>`) is an activity, so it
does follow this one.
``crom lifecycle list`` shows every program with a life cycle and its state.

``set`` leaves the request in the shared memory of the program, and the thread that called
``run`` looks at it a hundred times per second. Then ``set`` waits for the answer (5
seconds, or ``--timeout``) and prints one of these:

- the change, as above;
- that the transition does not start from the state the program is in (the third command
  above). This is answered before any code of yours runs;
- that the program refused it, and the state it stays in;
- that the program did not answer in time. Then the request is not left behind: if the
  program had not taken it, it is withdrawn and will not be made later by surprise; if
  it had, ``set`` says it is still being made.

The activities of your program are not one more node of the graph, so ``ros2 lifecycle``
does not list them: your ROS 2 node is still what it was. If you want that part to be a
managed node as well, driven with ``ros2 lifecycle`` by any life cycle manager, that is a
CROM component (:doc:`the component chapter <ch11_component>`).

Transitions by hand, before the run
-----------------------------------

A program can also make the transitions itself, as a ROS 2 program that configures and
activates its own node does. ``transition`` makes one at once, with the component's own
``on_transition`` (or with code given to it for that call), and says whether it was made:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         class Blinker : public crom::Component
         {
         public:
           Blinker()
           : crom::Component("blinker")
           {
             start_in(crom::State::Unconfigured);
             schedule(crom::hz(1.0));
           }

           bool on_transition(crom::Transition t) override
           {
             info("on_transition: %s", crom::to_string(t).c_str());   // the words of the core
             return true;
           }

           void step(crom::Cycle &) override {}
         };

         Blinker node;
         node.transition(crom::Transition::Configure);   // its own on_transition, before any run
         node.transition(crom::Transition::Activate);
         node.run();                                      // goes on from active: nothing undone

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         class Blinker(crom.Component):

             def __init__(self):
                 super().__init__('blinker')
                 self.start_in('unconfigured')
                 self.schedule(hz=1.0)

             def on_transition(self, transition):
                 self.info(f'on_transition: {transition}')
                 return True

             def step(self, cycle):
                 pass


         node = Blinker()
         node.transition('configure')   # its own on_transition, before any run
         node.transition('activate')
         node.run()                     # goes on from active: nothing undone

The run goes on **from where the program left it**: it takes the component up to its
``start_in`` if it is not there yet, and never down, so what was made by hand is not undone.
Make a manual transition on the component that owns the lifecycle before its
run starts. During a run, use ``when_quiet`` for a transition in your program, or
``in_quiet`` to wait for it from another thread.
Invalid or refused transitions report failure. An exception raised by the
handler propagates to the caller. See :ref:`lifecycle-groups`.

The names of the states and transitions (``unconfigured``, ``configure``...) are the same
in every language, because they come from the core: ``crom::to_string`` and ``<<`` in C++,
``Crom.To_String`` in Ada, the strings of Python and TypeScript.

Starting without activating
---------------------------

The state to start in is said before the run, with ``start_in``. For the activities of the
program it is one call, as the code for the transitions was:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::start_in(crom::State::Unconfigured);
         crom::rclcpp::run(control, report, node);

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         crom.start_in('unconfigured')
         crom_rclpy.run(control, report, node)

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         me.start_in(State::Unconfigured);   // the component of the process
         crom::run(&[me], vec![control, teleop, report], vec![])?;

   .. tab-item:: Ada
      :sync: ada

      .. code-block:: ada

         Crom.Activities.Start_In (Crom.Unconfigured);
         Crom.Activities.Run
           (Crom.Activities.Activity_List'
              (Control'Unchecked_Access, Teleop'Unchecked_Access, Report'Unchecked_Access),
            Done);

   .. tab-item:: TypeScript
      :sync: ts

      .. code-block:: typescript

         run({ hz: 500, start: 'unconfigured', onTransition }, step);

The program starts, is seen in ``crom ps`` and does nothing until somebody configures it
and activates it. That is what you want for a driver that must only move when the rest of
the system is ready.

It can start ``unconfigured``, ``inactive`` or ``active`` (the default); ``finalized`` is
refused. A component (:doc:`the component chapter <ch11_component>`) says it the same way, as a method of its own:
``driver.start_in(crom::State::Unconfigured)`` in C++, ``driver.start_in('unconfigured')`` in
Python, ``Crom.Start_In (Driver, Crom.Unconfigured)`` in Ada.

.. note::

   While the program is not active, **no** step runs, but the node's callbacks do: they
   run outside the steps, when their messages arrive. The subscription keeps stamping
   orders, so when the loop is active again it judges the latest one by its real age.
   With ``spin_at`` it is different: that activity does not run either, the callbacks
   wait in the queues of ROS 2, up to the depth of each subscription, and are served
   when it is active again. The stamp of :doc:`sharing data with the loop <ch05_border>`
   is put when the callback runs, so an order that waited in a queue looks new.
   :doc:`Time and replay <ch10_time>` comes back to this limit, and :doc:`topics` shows
   how managed ports remove it.

The reactions use the life cycle
--------------------------------

The reactions of :doc:`deadlines and reactions <ch04_deadlines>` rest on this:

- ``Miss::Deactivate`` takes the program to ``inactive``: no step runs until something
  activates it again.
- ``Miss::Fault`` is the error processing of managed nodes, the ``error`` transition:
  accepted, the program is left ``unconfigured`` (it recovered); refused, ``finalized``
  for good. It is never asked for from outside.

``crom ps`` shows the cause next to the state, for instance ``(deactivated: deadline: 3 of
the last 5 cycles over 1ms)``, until the program is active again. So control being late
three times in a row can mean, without writing anything else, that the motor stops
receiving orders and that whoever supervises the system sees it and can decide: look at
the cause, and ``crom lifecycle set ... activate`` when it is safe.

The end
-------

``shutdown`` can be asked from any state. The program becomes ``finalized``, every
activity ends and ``run`` returns. The report of each activity says why it ended
(``stop``):

.. list-table::
   :header-rows: 1
   :widths: 34 66

   * - ``stop``
     - Why the run ended
   * - ``Stop::Finalized``
     - The program was shut down (``shutdown``)
   * - ``Stop::Shutdown``
     - Ctrl-C (SIGINT or SIGTERM), or ``crom::shutdown()``
   * - ``Stop::Step``
     - Its step asked for it with ``cycle.stop()``
   * - ``Stop::MaxCycles``
     - The number of cycles its schedule gave was done
   * - ``Stop::DeadlineMissed``
     - The reaction ``Miss::Stop`` of :doc:`deadlines and reactions <ch04_deadlines>`
   * - ``Stop::Stale``
     - ``Miss::Stop`` in ``on_stale``: an input stayed stale (:doc:`topics`)
   * - ``Stop::DaemonLost``
     - ``Miss::Stop`` in ``on_daemon_lost``: the daemon of the machine was gone (:doc:`deadlines and reactions <ch04_deadlines>`)
   * - ``Stop::Allocated``
     - ``Miss::Stop`` in ``on_alloc``: a real-time step allocated (:doc:`real-time scheduling <ch07_real_time>`)
   * - ``Stop::Together``
     - Another activity of the run ended, and this one ended with it

In Python they are ``crom.Stop.FINALIZED``, ``SHUTDOWN``, ``STEP``, ``MAX_CYCLES``,
``DEADLINE_MISSED``, ``STALE``, ``DAEMON_LOST``, ``ALLOCATED`` and ``TOGETHER``. Ctrl-C is not a transition: it ends the run in order, whatever state the
program is in.

.. _lifecycle-groups:

Going deeper into component groups and reconfiguration
======================================================

Components that live as one
---------------------------

Several components of a process can share the life cycle of :doc:`the lifecycle chapter <ch09_life_cycle>`: they are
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
----------------------------------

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

**Waiting for it from outside the run.** A test, a supervisor or a tool in another thread
sometimes needs to read the state the steps use (a ``Guarded`` of the component) while the
run goes on. From an ordinary thread that is refused, because the threads of the steps
own it. ``in_quiet`` asks for the same moment and waits for it: the work runs as code of
the transitions of that component, with no step of its group in progress, and may use
every guarded state its cycles use. It returns what the work returns, or raises what it
raised; the run goes on either way. The example does it from a thread of its own:
``robot.in_quiet(work, 1s)`` in C++, ``robot.in_quiet(work, Duration::from_secs(1))`` in
Rust, ``robot.in_quiet(work, 1.0)`` in Python, ``Crom.In_Quiet (Robot, Seen, 1.0)`` in Ada
(``crom_component_in_quiet`` in C).

- With no run driving the group, before or after it, the work runs at once in the caller's
  thread.
- If the run ends before the work ran, the call fails with ``Closed``; if it did not start
  within the timeout, with ``Unanswered``, and it never runs. Once begun, it is waited for.
- From a step of the same group it is refused (``Activity``): the step would wait for its
  own end. A step keeps using ``when_quiet``.
- The cycles that come meanwhile do not run their step, as during a transition: they are
  counted as ``withheld``, not as ``held`` (:doc:`ch08_watching`).

The planner of the example has a **rate given as a function**. A rate that is part of the
configuration is asked again each time the component becomes active, before its first step.
The rate of the chain itself does not change while it runs: its deadline and its real-time
priority were taken from it.

TypeScript has no ``when_quiet``, no ``in_quiet`` and no rate given as a function: a thread of CROM would have to call JavaScript. There, a component
ends its run, configures itself and runs again.

Lifecycle command options
=========================

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom lifecycle`
