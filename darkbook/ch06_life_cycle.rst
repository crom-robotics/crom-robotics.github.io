:nosearch:

6. Life cycles: start, stop, and stop together
##############################################

A component that drives a motor should not drive it before it is configured, nor after it
was told to stop. CROM gives every component that hands its loop to it the **life cycle of
a ROS 2 managed node**: *unconfigured*, *inactive*, *active*, *finalized*. Its step only
runs while it is **active**, and that is enforced by CROM, not left to the component.
A component that says nothing is active from its first cycle, so the examples so far never
had to think about it.

States and transitions
======================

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
     - Recovering from a fault. It is never asked from outside: only a reaction makes it
       (last section)

A transition that does not start from the state the component is in is refused by CROM
itself, before it reaches the component: an unconfigured component cannot be activated.

A heater, driven from outside
=============================

.. example:: heater

By default the transitions that lead to *active* are made when the run starts, with the
code of the component, like any other. The heater asks for something else: the component
says the state it starts in before it runs, ``component.start_in(state)`` (``start`` of
``run`` in TypeScript), the same for ``node.run`` and for activities run with ``crom::run``
(chapter 5); ``crom::start_in(state)`` for the activities of the process. The heater starts
**unconfigured** and does nothing until it is told:

.. code-block:: console

   $ ros2 run crom_examples heater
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

While it is active it prints a temperature twice per second. Deactivated, the temperature
stops moving: the step is not running. ``crom ps`` shows the state of every component next
to its cycles.

``crom lifecycle set`` also works on a component with no code for its transitions: they
are simply made. Try ``crom lifecycle set /relay deactivate`` on the relay of chapter 3.

The step only runs while active
===============================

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
===================================

A request for a transition is not attended when it arrives. It waits, and the thread that
drives the life cycle looks at it **between two cycles**: the one that runs the main cycles
(``node.run``), or the one that called ``crom::run``. It looks at least twenty
times per second, however slow the rate of the component is. The code of the transition
runs there, in that thread.

That is why it needs no lock. The step and the code of the transitions are run by the same
thread, one after the other, so they never run at the same time. When the component has
activities or chains in other threads, the transition also waits until no step of any of
them is in progress, and none starts until it is done (chapter 5). ``configure`` can fill
the tables the step reads, and ``cleanup`` can close the device the step uses: nothing
reads them meanwhile.

The price is that a transition takes at least until the cycle in progress ends. A step
that takes long, or that hangs, delays it. ``crom lifecycle set`` waits five seconds for
the answer (``--timeout``). Out of time, the request is never left behind: if the
component had not taken it, it is withdrawn and will not be done; if it had, the command
says the component is still doing it, and ``crom lifecycle get`` shows how it ends.

Refusing and failing
====================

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
     - The transition is refused in the same way, and the run **ends with that error**

A refusal leaves the component working, or waiting, where it was. A failure does not,
because a component whose code for ``configure`` is broken would otherwise wait for ever,
unconfigured, for a transition that will never be accepted. Each language says the two in
its own way:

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
     - any other ``Err``, or a panic: refused, and the run ends with that error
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
``node.run`` and for ``crom::run`` with activities (chapter 5): the thread that drives the
life cycle runs it, with no step in progress. Where it starts is the component's too:
``start_in``. For the activities of the process it is ``crom::set_on_transition`` and
``crom::start_in`` (``crom.set_on_transition``, ``crom.start_in``;
``Crom.Activities.Set_On_Transition``, ``Crom.Activities.Start_In``). TypeScript has no
activities yet: its ``run`` keeps ``onTransition`` and ``start``.

``crom lifecycle`` and ``ros2 lifecycle``
=========================================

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
     - The Zenoh router and ``cromd`` (chapter 1), as every exchange with ROS 2, and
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
============================

A robot is configured, activated and stopped **as one**. Components of one process can
form a **group**: one leads, the others follow it (``follow``), each with its own code for
the transitions (``follow_with``; in C++, a second argument of ``follow``). The cycles of the followers run while the leader is
active, and it is the leader that is asked for transitions.

.. example:: group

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

   $ ros2 run crom_examples group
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
=======

A program without cycles, or a test, can make a transition by hand (``transition``;
``transition_with`` in Rust, to give code for it; ``Make_Transition`` in Ada), with the
code of the leader and of its followers, exactly as the cycles would, as long as no cycle
of the group is running. The :ex:`group` example configures its robot this way before its
cycles start, and shuts it down this way if the run ended with Ctrl-C. A run goes on from
the state the component is in.

When the system reacts: ``Deactivate`` and ``Fault``
====================================================

The life cycle is also what CROM uses to take a component out of work by itself. The
schedule can react when cycles keep missing their deadline (``on_miss``), when an input
keeps being stale (``on_stale``), when the daemon of the domain is gone (``on_daemon_lost``)
or when a real-time step allocates memory (``on_alloc``, chapter 13). Two of the reactions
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
       unconfigured and can be configured again; refused, it is finalized

The heater has code for ``error``: it stops heating and accepts, so after a fault it can
be configured anew. The reaction is said as an error on the console, and ``crom ps`` shows
its cause next to the state, for instance ``running (deactivated: deadline: 3 of the last
5 cycles over 10ms)``. A ROS 2 tool that follows ``transition_event`` sees the fault as the
error transitions of ``lifecycle_msgs``. The reactions to missed deadlines only act while
the clock of the domain is the system's: a slow simulation takes no component out of work
(chapter 11).

Use ``Deactivate`` when the component can simply wait until somebody decides (a manager,
a person). Use ``Fault`` when it must put its hardware in a safe state by itself and start
from scratch. The other two reactions, warning and stopping the run, do not touch the life
cycle. The :ex:`watchdog` example shows them.

**What you learned:** the four states and the transitions between them; that no step of any
kind of cycle runs unless the component is active; transitions attended between cycles, in
the thread of the cycles, so their code needs no lock; code that refuses, and that ends the
run when it fails; ``crom lifecycle`` for every component and ``ros2 lifecycle`` for the
ones written to be driven; groups that go up all or none and go down always; and the
reactions that use the life cycle.

.. container:: crom-dark-nav

   :doc:`← Before <ch05_activities>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch07_parameters>`
