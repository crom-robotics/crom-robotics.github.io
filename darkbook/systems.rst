:nosearch:

Check a system before it starts
###############################

Start with the system file from :doc:`ch16_deploying` and run ``crom check``.
Each process describes its ports and activities. The check finds incompatible
types, missing writers and parts of the timing contract that do not fit or
cannot be established.

.. code-block:: console

   $ crom check --file crom.system.yaml

Read the findings before you deploy. A task can pass the model only under its
input assumptions. Review the cost of each interfering activity, blocking, the
jitter of releases and the switch cost on the target.

:ref:`Execution and inspection API <api-system>` · :doc:`Command reference <cli>`

Going deeper into system checks and timing
==========================================

What a program declares
-----------------------

Everything you wrote in the last three chapters is a declaration: the topics a component
reads and writes, its rate and its deadline, the freshness it demands, its parameters and
their limits. Any program of CROM, in any language, says all of it without running:

.. code-block:: console

   $ CROM_DESCRIBE=1 ros2 run crom_examples relay_cpp    # or: ros2 run crom_examples relay_cpp --crom-describe
   # What this program declares (crom --crom-describe).
   crom__describe:
     version: 2
     crom: 0.0.1
     program: "relay_cpp"
   /relay:
     crom:
       cycles:
         relay:
           period: 500ms
           deadline: 500ms
           realtime: try
           priority: 53
           cpus: [1]
           budget: 5ms
           owns: ["input /chatter", "output /relay"]
       inputs:
         /chatter:
           type: example_interfaces/msg/String
           hash: RIHS01_5509d866a579951f2fc6c19577c32605ba16f308cae7b498341d79536d4eb06b
           max_age: 2500ms
       outputs:
         /relay:
           type: example_interfaces/msg/String
           hash: RIHS01_5509d866a579951f2fc6c19577c32605ba16f308cae7b498341d79536d4eb06b
           bytes: 1664
           bytes_realtime: 7168
       memory:
         bytes: 1664

That is the :ex:`relay` from :doc:`ch13_real_time`, in C++. Each cycle is described by its **execution
contract**: twice per second (``period``), a deadline equal to its period, real time when
the system allows it (``realtime: try``; ``required`` when it must have it), the priority
CROM gives it from its deadline, the processor it is tied to, the budget of its step and
the ports it owns. Its input says it accepts data at most 2.5 s old, and its output how
much memory it takes, and how much once it is fixed for real time. A component woken by
data (the :ex:`listener`) says ``sources: ["data"]`` instead of a period, and no deadline
if its code gives none: CROM never invents one. The description also has the services, the
actions and the parameters of each component (as a ROS 2 parameter file has them, with
their limits), the guarded states each cycle may hold (``locks``), the chain an activity
runs in, and the reactions that are not the default.

This contract is built once, by the core, when the cycle is made. The runtime runs it,
the description says it, and ``crom check`` reads it back into the same type: the three
can never disagree about what a cycle is.

The program runs as far as its cycles, in a domain of its own: nothing of the real domain
is touched, no daemon starts and **no step runs**. Then it writes and ends. The same
program says the same in every language (Python never says ``realtime``: it is never real
time).

.. _dark-system-description:

The system file
---------------

.. crom-section:: /_external/CROM/docs/deploy.md
   :from-section: ## The description: `crom.system.yaml`

Read the check results
----------------------

``crom check`` asks every process of the file what it declares, all at once, each in a
domain of its own and off the network, and says whether they fit together. None of them
runs a step. This is what it says of a system with two mistakes in it:

.. code-block:: console

   $ crom check
   crom check: 4 components in 5 processes (not described: camera)
     ! /listener reads /chater (example_interfaces/msg/String): nobody writes it, and it is not external
     ~ /relay reads /chatter with max_age 600ms: /talker writes it every 500ms, up to 1s old when it runs late
       chain chatter_to_relay (/chatter → /relay → /relay): at most 1s (limit 1500ms)
   1 error, 1 warning

Errors (``!``) make it fail; warnings (``~``) are said and do not. The first line here is
a misspelled topic, the kind of mistake that otherwise shows up as a robot that does
nothing. The second is a freshness contract that only holds when the talker is on time.

**A verdict per property, and what rigor does with it.** For each property it analyses (the
response of an activity, the utilization of a processor, the latency of a chain),
``crom check`` gives a verdict: ``PASS`` (proven), ``FAIL`` (proven not to hold),
``UNKNOWN`` (not proven either way, with what is missing) or ``NA`` (it does not apply).
``UNKNOWN`` is never turned into a pass, and a declared deadline is never printed as if it
were a proven bound. What a verdict does depends on what the program declared:

- **Without rigor**, a ``FAIL`` or an ``UNKNOWN`` is advice: a warning, and the system runs.
  Simple is the default.
- **With rigor**, it is an error: ``crom deploy`` stops, and a closed system does not
  start. A contract declares rigor with ``realtime: Required``, a deadline with an
  ``on_miss`` reaction, a ``chains:`` it is part of, or ``closed: true`` in the system
  file. There is no global "strict" switch: the declaration is the switch.

What it checks, from what the programs declare:

.. list-table::
   :header-rows: 1
   :widths: 26 74

   * - What
     - The rule
   * - Writers and servers
     - Everything that is read has somebody who writes it, and everything that is called
       has somebody who serves it, or it is said to come from outside (``external:``)
   * - Types
     - One type, with one definition (its hash), per name
   * - One writer
     - One writer per topic, except those of ``multi:`` (``/tf`` and ``/tf_static`` always
       are), and one server per service and per action
   * - Freshness
     - A ``max_age`` below the period of whoever writes is an error: the data would often
       be older. Below its period plus its deadline it is a warning: it fails when the
       writer runs late
   * - Loops
     - Components without cycles that feed each other, where each value may set off the
       next without end
   * - Chains
     - The longest a piece of data may take along a path, against its limit (below)
   * - Time
     - The real-time activities of each machine fit in its processors (next section)
   * - Real-time reads
     - A real-time cycle reading a topic whose writer gives it no help (an output whose
       memory grows): its read is bounded and may keep the prior value. A warning, or
       an error when the input requires wait-free reads (:doc:`real-time scheduling <ch13_real_time>`)
   * - Parameters
     - What the command line and the parameter files of each process give, against what
       its components declare
   * - Memory
     - What the topics take, against the memory of each process and of each machine
   * - Guarded states
     - One shared by a real-time activity and one that is not, or by real-time ones with
       deadlines ten times apart, is a warning (:ref:`dark-guarded`). The most it is held counts in
       the response time below; without it, the response of the activities that wait for
       it is ``UNKNOWN``. A guarded state with no declared users has an unknown holder,
       ``UNKNOWN`` too
   * - The rest of the file
     - The order (``schedule:``), the modes, the restarts and the checked topics are
       checked too: they name what exists, and they fit

A process that is not a program of CROM, that fails or that says nothing in 15 s is a
warning with its name: it is never hidden. What it might write makes a missing writer a
warning instead of an error. ``crom check --live`` checks the running domain as it is,
and ``crom check --file F`` another file:

.. code-block:: console

   $ crom check --file $(ros2 pkg prefix crom_examples)/share/crom_examples/crom.system.yaml

A program can also check **itself** before it moves anything. It writes what it declares with
the parameters it was really given (``CROM_DESCRIBE``), and gives that description to the
check in place of its process:

.. code-block:: console

   $ crom check --file robot.system.yaml navigation=/tmp/said.yaml

The process is not started again: the rest of the system is checked against what this one
said. EasyNav does this in its safety mode and does not start if it does not fit.

Whether it fits in time
-----------------------

On a critical deployment, declare both jitter and switch cost explicitly.
When ``timing:`` is omitted, the current calculation leaves both out and emits
a note. If a cost used in an analysis comes only from ``--live``, inspect every
response that depends on it. The current version can give a dependent task
``PASS`` even though the interferer's measured cost has no established bound.

With declared costs and interference, ``crom check`` calculates whether each
supported real-time activity meets its deadline. The inputs and the response
bound have the following meanings:

.. list-table::
   :header-rows: 1
   :widths: 10 30 60

   * -
     - What it is
     - Where it comes from
   * - ``C``
     - The cost: how long the step computes, at most
     - ``budgets:`` in the system file, measured on the robot (``file``); or the
       ``budget`` of the schedule in the code (``budget``); or, with ``--live``, the
       longest step seen so far (``measured``, which is not a guarantee)
   * - ``T``
     - The period
     - The schedule
   * - ``D``
     - The deadline
     - The schedule; the period if none is given
   * - ``R``
     - The **response time**: the longest it can take from the instant the cycle had to
       start until its step has ended
     - Worked out by ``crom check``

``R`` is not ``C``. While a step waits for the processor, or is interrupted, other work
runs: on its processor, everything of more or equal priority. CROM gives the priorities
from the deadlines (:doc:`real-time scheduling <ch13_real_time>`), so ``crom check`` knows them. For each processor it adds,
to the cost of each activity, what the others can take from it, and that is ``R``. The
activity fits if ``R ≤ D``.

What CROM itself adds is counted too, each where it is declared, and the line of an
activity shows it when it is not zero:

- ``B``, **blocking**: the longest a guarded state (:ref:`dark-guarded`) can be held by an activity of
  lower priority that shares it, once per state and once per activity below. It comes from
  ``max_hold`` in the code or from ``sections:`` in the file, which wins; and a hold longer
  than declared is counted and said while it runs.
- ``J``, **jitter**: how late a real-time thread may be woken on that machine
  (``timing: jitter``, measured there), and, for an activity woken by data, the deadline
  of its writer.
- The cost of a **switch** (``timing: switch``): each step pays one to it and one away.

.. code-block:: yaml

   sections:          # the most each guarded state is held, measured on the robot
     costmap: 300us
   timing:            # for every machine; a machine can give its own
     jitter: 50us
     switch: 5us

Without ``timing:``, a note says that the response times leave jitter and switches out.
With ``--live``, a real-time cycle seen starting later than the jitter declared for its
machine is a warning: the response times are optimistic, and the jitter needs measuring
again.

.. code-block:: console

       processor 0 of this_computer: 2 real-time activities, utilization 0.10
         /camera  C 5ms (budget), T 100ms, D 20ms: R 10ms
         /smoother  C 5ms (budget), T 100ms, D 20ms: R 10ms
     ! processor 3 of robot: utilization 1.20 (more than 1): /a 6ms/10ms, /b 3ms/5ms
     ~ /x of robot: not proven: its cost is not known (Schedule::budget, budgets: in the file)

The first three lines are the camera and the smoother of :ex:`system_ordered` (:doc:`chains and activities <ch04_sequences>`), both
tied to processor 0 with a budget of 5 ms. They have the same deadline, so the same
priority, and each may have to wait for the other: 5 ms of its own and 5 ms of the other
are 10 ms, less than the 20 ms of the deadline. It fits, whatever else the machine does
at a lower priority.

The **utilization** of a processor is the share of its time that its activities ask for:
each ``C / T``, added up. Two steps of 5 ms every 100 ms are 0.10. Above 1 they ask for
more time than there is, and no order of execution can help: the fourth line is that
error. Below 1 it may still not fit, and that is what ``R`` is for.

What the proof needs, and what it says when it does not have it:

- **A budget.** Without one there is no ``C``: the response of the activity is
  ``UNKNOWN`` ("not proven: its cost is not known"), a warning, or an error if it declares
  rigor.
- **The most each guarded state it waits for is held** (``max_hold`` or ``sections:``),
  for the same reason.
- **A processor.** Only activities tied to a processor (``cpu()`` in the schedule) can
  be proved. An activity not tied to one may run on every processor, so it counts against
  all of them, and its own response is ``UNKNOWN``.
- **What the model covers.** A guarded state shared by activities on different processors,
  or a deadline longer than the least time between two activations, is outside what
  ``crom check`` can prove simply: ``UNKNOWN``, not a number. So is an activity woken by data
  with neither ``at_most`` nor a deadline.
- **Real time.** The proof is about activities with real-time scheduling. Python is
  never real time.

It also says when the file asks for a processor the machine does not have (``cores:``),
when two activities have equal priorities on one processor, and when a process is given
a ``realtime:`` above its own activities. A chain counts as one task with all its steps,
and an activity woken by data comes as often as its data is written.

The budgets are best measured on the robot, since the same step takes a different time on
each machine. That is why the file can give them, and why what the file says takes
precedence over the code:

.. code-block:: yaml

   budgets:                    # how long each step takes at most, measured on the robot
     /controller_node:rt: 2ms

.. _dark-system-chain:

Chains: from a sensor to an actuator
------------------------------------

A deadline bounds one step. What matters to the robot is usually longer: from the scan to
the command. A **chain** is a path of data, written as topics and the components between
them, with the most it may take:

.. code-block:: yaml

   chains:
     scan_to_cmd:
       path: [/scan, /controller, /cmd_vel]
       max_latency: 30ms
       network: 2ms            # what the network adds where it goes from machine to machine

``crom check`` bounds it and compares. Each component on the path adds its **period plus
its deadline**: in the worst case the data arrives just after a cycle began, waits a whole
period for the next one, and that cycle ends at its deadline. That is the ``at most 1s``
of the relay above: 500 ms of period and 500 ms of deadline. Where the response time is
known it is used instead of the deadline. And in an order of ``schedule:`` (:doc:`chains and activities <ch04_sequences>`) a
stage adds its deadline and not its period, because it does not wait for its turn: this
is the figure that shows what declaring the order is worth.

A chain's bound is built only from proven responses. A component without cycles, or in
Python, a stage whose response is not proven, or a crossing between machines without
``network:``, makes the chain ``UNKNOWN``, and the output says which parts are hypotheses.
A system that declares chains is asking for rigor: there, what ``crom check`` finds stops
a deploy.

Parameters and memory
---------------------

Two more things are known before starting, and are a common reason for a system that
does not come up:

.. code-block:: console

       memory of robot: 412 MiB of 1.9 GiB of /dev/shm (21%); largest: /points 256 MiB, /map 48 MiB
     ! /controller needs parameter robot_radius: give it with -p robot_radius:=<value> or in its parameter file
     ~ max_sped is given to /controller (in params/nav.yaml), which does not declare it (max_speed?)

- **Parameters** (:doc:`ch07_parameters`). A value of another type or out of range is an error, with
  where it was given. So is a required parameter nobody gives. A name nobody declares
  is a warning, with the name that was probably meant: CROM catches the typo before the
  robot starts.
- **Memory** (:ref:`dark-topic-storage`). Each output says what it takes now and at most, and ``crom
  check`` adds it up: per process against its ``memory:``, and per machine against its
  ``/dev/shm`` (over 80 % is a warning, over 100 % an error). An output of a real-time
  activity whose type has no largest size and no capacity declared is an error.

.. _dark-system-seal:

A sealed system
---------------

``crom check`` verifies what the file describes. On a robot, the next question is whether
what runs **is** what was verified. A system that declares ``closed: true`` answers it for
the components, their ports and types, and their contracts; the signed release covers the
files. A process of the same user that means harm can go around the library
(:doc:`../critical/threat-model`):

.. code-block:: console

   $ crom check --seal crom.sealed.yaml       # write what was checked, when it fits
   $ crom seal crom.sealed.yaml               # seal the domain with it
   $ crom ps
   sealed 3f2a91c4 as robot: complete
   ...
   $ ros2 run crom_examples listener --ros-args -r chatter:=/chater
   sealed system: /listener: input /chater (example_interfaces/msg/String) is not in the sealed
   system (fingerprint 3f2a91c4)

The seal is what ``crom check`` found to fit together: every component, the machine it
runs on, its ports with their types and definitions, the execution contract of each cycle
and the freshness of each input, and what is outside, with a fingerprint. A binary whose
period, real time, deadline, ``max_age`` or reactions changed does not match what was
checked: its cycle is refused when it starts, saying what runs and what was checked. In a sealed domain:

- a component, a port or a type that is not in the seal is refused when it is made, with
  why. A component of the seal may start again and connect its ports again;
- nothing is rewired: the connections are the ones that were verified;
- ``crom ps`` says whether everything sealed for the machine runs (``complete``, or what
  is missing), and ``crom seal`` lists what was refused;
- a seal that cannot be read, or that was edited afterwards, refuses everything new: it
  is closed, never open by mistake. ``crom seal --off`` lifts it.

``crom deploy`` does all of this by itself for a system with ``closed: true``. Use a seal for a deployment that requires the declared set of CROM components
and endpoints.

Two more declarations go in the same direction. ``integrity: [/cmd_vel]`` makes every
writer of a topic add to its messages a check of what they are and say, and every
reader refuse what does not match, as if it had not come (it does not prove who sent them:
that is what ``security`` and access control are for). And ``security: on`` gives each
machine a certificate when it is deployed, so that the router and the nodes speak with
mutual TLS and a node without a certificate does not get in.

A whole system: EasyNav
-----------------------

`EasyNav <https://github.com/crom-robotics/EasyNavigation/tree/crom>`_ is a complete
navigation stack: costmaps, AMCL localization, A* planning and MPC control. On CROM it
keeps the same algorithms, plugins and parameters, and its seven components run in two
chains (a real-time one and a slow one) and three activities, each plugin at its own rate, as
one group with one life cycle. The controller declares freshness contracts on the pose and on
the obstacles: without a recent one its cycles are held, and the robot brakes.

In the simulated system, use ``crom ps`` to inspect the control schedule and
held cycles. Use RViz and the ROS 2 tools to inspect the same robot's graph
and messages.

Use :doc:`ch16_deploying` again to install this checked system on the target machine.
For modes, restarts and the audit trail see :doc:`modes` and :doc:`ch12_watching`.

.. _dark-checking-and-sealing-command-options:

Checking and sealing command options
====================================

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom seal`
   :until-section: ## `crom schedule`
