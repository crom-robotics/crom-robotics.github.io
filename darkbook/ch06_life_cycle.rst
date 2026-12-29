:nosearch:

Control a component through its lifecycle
#########################################

Start an actuator-facing component inactive so the normal step begins only after
activation. ROS 2 managed nodes already define the states and transitions. CROM
uses the lifecycle to gate scheduled work and waits for in-flight steps before
running transition code. An actuator component can therefore give control of its
output to the deactivation hook once the current step has finished. The hook
implements the device-specific action. `ROS 2 managed node design <https://design.ros2.org/articles/node_lifecycle.html>`__.

With the :ref:`ROS 2 graph connected <dark-ros2-graph-setup>`, a CROM component that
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

Going deeper into lifecycle transitions and groups
==================================================

States and transitions
----------------------

A component is always in one of four states:

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - State
     - What it means
   * - *unconfigured*
     - It exists and can be seen, but it has set nothing up. Its step does not run.
   * - *inactive*
     - It is configured and ready. Its step does not run.
   * - *active*
     - It works: its step runs in every cycle.
   * - *finalized*
     - It ended. Its cycles are over and ``run`` returns (``Stop::Finalized``).

It goes from one to another through **transitions**, and a component can have code of its
own for each of them:

.. list-table::
   :header-rows: 1
   :widths: 18 20 20 42

   * - Transition
     - From
     - To
     - What its code is for
   * - ``configure``
     - unconfigured
     - inactive
     - Getting ready: open the device, read the configuration, reserve what it needs
   * - ``activate``
     - inactive
     - active
     - The last thing before working: the step runs from the next cycle
   * - ``deactivate``
     - active
     - inactive
     - Leaving things safe: the step does not run any more (the motor is braked)
   * - ``cleanup``
     - inactive
     - unconfigured
     - Undoing what ``configure`` did: close the device
   * - ``shutdown``
     - any but finalized
     - finalized
     - Ending in order
   * - ``error``
     - any but finalized
     - unconfigured, or finalized
     - Recovering from a fault (the transition 60 of ``lifecycle_msgs``). It is never asked
       from outside: a reaction makes it (last section), or code for another transition
       that failed (below)

A transition that does not start from the state the component is in is refused by CROM
itself, before it reaches the component: an unconfigured component cannot be activated.

A heater, driven from outside
-----------------------------

.. example:: lifecycle_heater

By default the transitions that lead to *active* are made when the run starts, with the
code of the component, like any other. The heater asks for something else: the component
says the state it starts in before it runs, ``component.start_in(state)`` (``start`` of
``run`` in TypeScript), the same for ``node.run`` and for activities run with ``crom::run``
(:doc:`ch05_activities`); ``crom::start_in(state)`` for the activities of the process. The heater starts
**unconfigured** and does nothing until it is told:

.. code-block:: console

   $ ros2 run crom_examples lifecycle_heater
   $ crom lifecycle list
   COMPONENT  WHERE  PID      STATE
   /heater    local  1051120  unconfigured
   $ crom lifecycle set /heater configure
   /heater: unconfigured -> inactive
   $ crom lifecycle set /heater activate
   /heater: inactive -> active
   $ crom lifecycle set /heater deactivate
   /heater: active -> inactive
   $ crom lifecycle set /heater cleanup      # refused while it is still hot
   crom: /heater refused to cleanup: it stays inactive
   $ crom lifecycle set /heater shutdown

Code for a transition that fails, instead of refusing, gets another answer:
``/heater failed to cleanup: its code failed and its run ends``.

While it is active it logs a temperature twice per second. Deactivated, the temperature
stops moving: the step is not running. ``crom ps`` shows the state of every component next
to its cycles.

``crom lifecycle set`` also works on a component with no code for its transitions: they
are simply made. Try ``crom lifecycle set /relay deactivate`` on the relay of :doc:`ch13_real_time`.

The step only runs while active
-------------------------------

That sentence holds for every way of running code of the last three chapters, because all
the cycles of a component share one life cycle:

.. list-table::
   :header-rows: 1
   :widths: 32 68

   * - Kind of cycle
     - What it does while the component is not active
   * - The main cycles (``run``)
     - They keep their pace and their step does not run. They are the ones that attend the
       transitions asked for
   * - A step of a chain
     - It sits its cycles out. The other steps of the chain run as usual
   * - Cycles with a name, and activities
     - They follow the life cycle of their component: they run while it is active, and end
       when it is shut down
   * - The cycles of a follower of a group
     - They follow the leader of the group (below)

So "inactive" is not a flag the step must remember to look at. Code that must not run
before ``configure`` or after ``deactivate`` goes in the step, and CROM does not call it.

Where the code of a transition runs
-----------------------------------

A request for a transition is not attended when it arrives. It waits, and the thread that
drives the life cycle looks at it **between two cycles**: the one that runs the main cycles
(``node.run``), or the one that called ``crom::run``. It looks at least twenty
times per second, however slow the rate of the component is. The code of the transition
runs there, in that thread.

That is why it needs no lock. The step and the code of the transitions are run by the same
thread, one after the other, so they never run at the same time. When the component has
activities or chains in other threads, the transition also waits until no step of any of
them is in progress, and none starts until it is done (:doc:`ch05_activities`). ``configure`` can fill
the tables the step reads, and ``cleanup`` can close the device the step uses: nothing
reads them meanwhile.

The price is that a transition takes at least until the cycle in progress ends. A step
that takes long, or that hangs, delays it. ``crom lifecycle set`` waits five seconds for
the answer (``--timeout``). Out of time, the request is never left behind: if the
component had not taken it, it is withdrawn and will not be done; if it had, the command
says the component is still doing it, and ``crom lifecycle get`` shows how it ends.

Refusing and failing
--------------------

The code of a transition can end in three ways. Two of them are easy to mix up:

.. list-table::
   :header-rows: 1
   :widths: 16 40 44

   * -
     - What it means
     - What happens
   * - **Accepting**
     - The transition is done
     - The component changes state, and whoever asked is told
   * - **Refusing**
     - A decision: "not now". The heater will not be cleaned up while it is hot
     - The component stays in the state it was in, whoever asked is told that it refused,
       and the run goes on. The transition can be asked for again
   * - **Failing**
     - A fault: the code broke while it tried
     - The transition is not made and nothing is undone. The component goes through the
       **error processing** of ROS 2 (below), and the run **ends with that error**

A refusal leaves the component working, or waiting, where it was. A failure does not:
after it the state of the component is not known, so it goes where ROS 2 sends a managed
node whose callback failed. Its code for ``error`` runs (for a group, the followers first,
in reverse order, then the leader) and decides:

- **accepted**: the component is *unconfigured*, and can be configured again. A new run
  starts from there;
- **refused, or failed again**: it is *finalized* **for good**. The core keeps why, and
  neither a run nor a transition takes it further: it must be made anew. ``crom ps`` says
  ``error: its code for configure failed: ...``.

Either way the run that drives it ends with the error, once the error processing is over:
a broken ``configure`` is a defect that ends the program visibly, instead of leaving it
waiting for ever, unconfigured. Whoever asked from outside is told it **failed**, not that
it was refused (``TRANSITION_ERROR`` for ``ros2 lifecycle``). A panic in that code leaves
no lock poisoned behind: what it may have left half done is what the code for ``error``
validates or rebuilds. Each language says the two in its own way:

.. list-table::
   :header-rows: 1
   :widths: 16 34 22 28

   * - Language
     - The code for the transitions
     - Refusing
     - Failing
   * - Rust
     - ``component.on_transition(code)``
     - returning ``Err(crom::refuse("why"))``
     - any other ``Err``, or a panic: error processing, and the run ends with that error
   * - C++
     - ``component.set_on_transition(code)``, or the virtual ``on_transition`` of the class
     - returning ``false``
     - an exception, which leaves ``run`` as it was thrown
   * - Python
     - the ``on_transition`` method (or attribute) of the component
     - returning ``False``
     - an exception, which leaves ``run``
   * - Ada
     - ``Crom.Set_On_Transition (Component, Handler)``, a ``Transition_Handler`` with
       ``On_Transition``
     - returning ``False``
     - an exception
   * - TypeScript
     - ``onTransition`` of ``run`` (it may be ``async``)
     - returning ``false``
     - what it throws

The code is the component's, given before the run (D-161), and it is the same for
``node.run`` and for ``crom::run`` with activities (:doc:`ch05_activities`): the thread that drives the
life cycle runs it, with no step in progress. Where it starts is the component's too:
``start_in``. For the activities of the process it is ``crom::set_on_transition`` and
``crom::start_in`` (``crom.set_on_transition``, ``crom.start_in``;
``Crom.Activities.Set_On_Transition``, ``Crom.Activities.Start_In``). In TypeScript a
component's ``onTransition`` is its code; a ``run`` of the process takes ``onTransition``
and ``start``.

``crom lifecycle`` and ``ros2 lifecycle``
-----------------------------------------

Two commands drive the same life cycle. They differ in what they need and in what they
reach:

.. list-table::
   :header-rows: 1
   :widths: 22 39 39

   * -
     - ``crom lifecycle``
     - ``ros2 lifecycle``
   * - Which components
     - Every component that hands its loop to CROM
     - The ones written to be driven: those with code for their transitions, or that do
       not start active
   * - What it needs
     - Nothing: it reads and writes the shared memory of the machine
     - The Zenoh router and ``cromd`` (:doc:`ch01_getting_ready`), as every exchange with ROS 2, and
       ``lifecycle_msgs`` installed
   * - How it asks
     - It leaves the request in the status of the component
     - It calls the services of a managed node (``change_state``, ``get_state``...), which
       the component offers
   * - Other machines
     - ``list`` and ``get`` show them too; ``set`` acts on this machine
     - Wherever ROS 2 reaches

A component written to be driven is a managed node for ROS 2 in full: it offers the
services of ``lifecycle_msgs`` and tells every transition on ``<node>/transition_event``.
So the lifecycle managers of ROS 2 drive it like any other managed node:

.. code-block:: console

   $ ros2 lifecycle nodes
   /heater
   $ ros2 lifecycle get /heater
   unconfigured [1]
   $ ros2 lifecycle set /heater configure
   Transitioning successful

Both ways end in the same place: the request is attended between two cycles, by the thread
that runs them, with the same code and the same rules. The other components are not
offered to ``ros2 lifecycle`` because they were not written to be stopped from outside;
``Schedule::lifecycle_services`` says otherwise for one of them.

Several components, one life
----------------------------

A lifecycle group lets you activate or stop several components in the
same process with one request. Start with two components. The line
``follower.follow(leader)`` joins their lifecycles. Call it before giving
the follower a schedule. Each component keeps its own scheduled step,
and both start out inactive because the leader starts inactive.

.. code-block:: cpp

   #include "crom/crom.hpp"

   class Worker : public crom::Component
   {
   public:
     explicit Worker(const char * name) : crom::Component(name)
     {}

   private:
     void step(crom::Cycle &) override
     {
       info("Working");
     }
   };

   int main(int argc, char ** argv)
   {
     crom::init(argc, argv);
     Worker leader("leader");
     Worker follower("follower");
     leader.start_in(crom::State::Inactive);
     follower.follow(leader);
     leader.schedule(crom::hz(1.0));
     follower.schedule(crom::hz(1.0));
     crom::run(leader, follower);
   }

In the ``crom_first`` package from :doc:`ch01_getting_ready`, save the
program as ``src/lifecycle_follow.cpp`` and use the same CMake target and
install rules with ``lifecycle_follow`` in place of ``present``. Build and
start the demo.

.. code-block:: console

   $ ros2 run crom_first lifecycle_follow

From a second terminal, ask the leader to activate. Both components start
logging ``Working``. Ask the leader to deactivate and both stop logging
once their current steps finish. A shutdown ends the run.

.. code-block:: console

   $ crom lifecycle set /leader activate
   $ crom lifecycle set /leader deactivate
   $ crom lifecycle set /leader shutdown

:ref:`Lifecycle states and hooks <api-lifecycle>`

With more members, each can provide its own transition code
(``follow_with`` in bindings that expose it, or a second argument to
``follow`` in C++). The next example adds a base and an arm to one group
and shows what happens when the arm refuses activation.

.. example:: lifecycle_group

The order is not the same going up and going down, and neither is what a refusal does:

.. list-table::
   :header-rows: 1
   :widths: 20 40 40

   * -
     - Going up (``configure``, ``activate``)
     - Going down (``deactivate``, ``cleanup``, ``shutdown``)
   * - Order
     - The leader first, then the followers in the order they followed
     - The followers in reverse order, the leader last
   * - Before it starts
     - Nothing special
     - The group stops starting steps and **waits for the steps in progress, in every
       thread**
   * - When one refuses
     - **All or none**: those that already went are taken back, in reverse order, the
       leader included, and nobody changes state
     - The group goes down **whoever refuses**. The refusal is said, and it leaves no part
       of the group behind

Why the difference? Going up is a promise that everything is ready, so half a robot
activated is worse than none. Going down is what makes a robot safe, so stopping cannot
depend on one member agreeing.

In this example the arm is not calibrated, so it refuses to be activated the first time.
Watch the base being taken back:

.. code-block:: console

   $ ros2 run crom_examples lifecycle_group
   robot: configure
   base: configure
   arm: configure
   Waiting to be activated: crom lifecycle set /robot activate
   robot: activate
   base: activate
   arm: activate
   arm: not calibrated yet: refused (calibrated now)
   base: deactivate
   robot: deactivate

The group stays inactive. Ask again (the arm is calibrated now) and it works. Then shut it
down and see the order reversed:

.. code-block:: console

   $ crom lifecycle set /robot activate
   $ crom lifecycle set /robot shutdown

The life cycle belongs to the leader: ``crom lifecycle set /arm activate`` is refused. No
code for a transition runs during a step of the group, and code that tries to change its
own group from inside a transition (another transition, a new member) is told no. The
failure of the code of a follower ends the run of its leader with that error.

In TypeScript the code of the members goes in the ``onTransition`` of the leader, which
calls them in order and takes back the ones that went up when one refuses: the example
shows it.

By hand
-------

A program can make transitions by hand, as a ROS 2 program does with its managed node
(configure, activate, run, deactivate, shut down): ``transition`` (``transition_with`` in
Rust, to give code for it; ``Make_Transition`` in Ada), with the code of the leader and of
its followers, exactly as the cycles would. Three rules make that work with the runs:

- **Without code, the component's own.** ``transition(t)`` uses the component's own code
  for its transitions (the ``on_transition`` of the class, or what was set with
  ``on_transition``), and without any simply makes it. What that code raises,
  ``transition`` raises; a failure goes through the error processing above.
- **By hand is refused only while a run drives the group.** Activities made and not yet
  running drive nothing, so a component with activities can be configured by hand before
  its run. While a run drives it, it is asked for transitions instead.
- **A run goes on from where the program left it.** After a transition by hand, the run
  takes the component from where it is *up* to its ``start_in``, never down: what the
  program made is not undone.

.. code-block:: cpp

   Blinker node;                                  // start_in(Unconfigured), on_transition()
   node.transition(crom::Transition::Configure);  // its on_transition("configure")
   node.transition(crom::Transition::Activate);
   node.run(crom::hz(1.0));                       // active from its first cycle
   node.transition(crom::Transition::Deactivate);

The :ex:`lifecycle_group` example configures its robot this way before its cycles start, and shuts
it down this way if the run ended with Ctrl-C.

The words of the states and transitions (``unconfigured``, ``configure``...) are the
core's, the same in every language and in every tool: ``crom::to_string`` and ``<<`` in
C++, ``Crom.To_String`` in Ada, the strings of Python and TypeScript.

Reconfigure without ending the run
----------------------------------

Use ``when_quiet`` on a component to queue configuration work for a point
when no step of its lifecycle group is in flight. The thread driving
lifecycle transitions does the work. Requests for transitions from other
threads wait until it finishes. In the example, the planner reads its rate
from the new configuration when it next activates. The chain keeps the
deadline and priority it received when its run started.

.. example:: run_reconfigure

.. code-block:: console

   $ ros2 run crom_examples run_reconfigure 200

``in_quiet`` does the same work and waits for it, from a thread outside the run: the
example reads the robot's guarded counter that way while its cycles go on. The work is
code of the transitions of the component, so it may use every guarded state the
component's cycles use; it returns what the work returns or raises what it raised. With no
run driving the group it runs at once; a run that ends first gives ``Closed``, a timeout
``Unanswered`` (it then never runs), and a call from a step of the same group is refused.
The cycles that come meanwhile are counted as ``withheld``.

TypeScript performs this procedure between runs: stop the run, apply the
configuration, and start again. It has neither ``when_quiet`` nor ``in_quiet``.

When the system reacts: ``Deactivate`` and ``Fault``
----------------------------------------------------

The life cycle is also what CROM uses to take a component out of work by itself. The
schedule can react when cycles keep missing their deadline (``on_miss``), when an input
keeps being stale (``on_stale``), when the daemon of the domain is gone (``on_daemon_lost``)
or when a real-time step allocates memory (``on_alloc``, :doc:`ch13_real_time`). Two of the reactions
are transitions:

.. list-table::
   :header-rows: 1
   :widths: 22 78

   * - Reaction
     - What it does
   * - ``Miss::Deactivate``
     - The ``deactivate`` transition, with the code of the component: it is inactive, and
       no step runs until something activates it again (``crom lifecycle set``, a manager)
   * - ``Miss::Fault``
     - The ``error`` transition, the error processing of ROS 2. Its code makes things
       safe and says whether the component recovered: accepted, the component is
       unconfigured and can be configured again; refused, it is finalized for good

The heater has code for ``error``: it stops heating and accepts, so after a fault it can
be configured anew. The reaction is said as an error on the console, and ``crom ps`` shows
its cause next to the state, for instance ``running (deactivated: deadline: 3 of the last
5 cycles over 10ms)``. A ROS 2 tool that follows ``transition_event`` sees the fault as the
error transitions of ``lifecycle_msgs``. The reactions to missed deadlines only act while
the clock of the domain is the system's: a slow simulation takes no component out of work
(:doc:`ch11_time`).

Use ``Deactivate`` when the component can simply wait until somebody decides (a manager,
a person). Use ``Fault`` when it must put its hardware in a safe state by itself and start
from scratch. The other two reactions, warning and stopping the run, do not touch the life
cycle. The :ex:`lifecycle_watchdog` example shows them.
