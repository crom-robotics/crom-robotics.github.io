14. A system checked before it starts
#####################################

Today you find out that a system fits together when you launch it: a topic with the wrong
type, a node that nobody feeds, two that publish on the same topic by mistake, a chain
that takes longer than it may. With CROM components, each program can say what it
declares, and that can be checked **before anything runs**.

What a program declares
=======================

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

That is the :ex:`relay` of chapter 11, in C++. Each cycle is said as its **execution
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

The system file
===============

``crom.system.yaml``, in the root of the workspace, says which processes make the system
and on which machines. They can be programs of CROM or any ROS 2 node. This is the one of
``crom_examples``, which puts four of its programs together, in three languages:

.. code-block:: yaml

   system: examples
   machines:
     this_computer:
       ssh: localhost
       processes:
         talker:
           run: ros2 run crom_examples talker_cpp
         relay:
           run: ros2 run crom_examples relay
         listener:
           run: ros2 run crom_examples listener_py
         cruise:
           run: ros2 run crom_examples params --ros-args --params-file params/params.yaml

   # Deployed (crom deploy), only what was checked runs: everything else is refused.
   closed: true

   # From /chatter to /relay through the relay: at most its period and its deadline.
   chains:
     chatter_to_relay:
       path: [/chatter, /relay, /relay]
       max_latency: 1500ms

The machines and their processes are the heart of the file. Each of the other sections
is optional and declares one more thing about the system. Simple is the default; rigor
comes when it is declared.

.. list-table::
   :header-rows: 1
   :widths: 22 78

   * - Section
     - What it says
   * - ``system``, ``domain``
     - The name of the system, and the ``ROS_DOMAIN_ID`` of every process
   * - ``machines``
     - Each computer: how to reach it (``ssh``), its ``platform``, and what ``crom check``
       needs to know about it (``cores``, ``shm``)
   * - ``processes``
     - Of each machine. Each one is a command line (``run``), with what it starts after
       (``after``), its scheduling (``realtime`` or ``nice``, ``cpus``), a memory limit
       (``memory``) and its environment (``env``). ``describe: no`` is for a process that
       only runs on the robot, such as a driver: it is not asked what it declares
   * - ``external``
     - Topics written by somebody outside what is checked (a ROS 2 driver)
   * - ``multi``
     - Topics with several writers on purpose
   * - ``chains``
     - Paths of data with the most they may take (below)
   * - ``budgets``
     - How long each step takes at most, measured on the robot (below)
   * - ``sections``, ``timing``
     - The most each guarded state is held, and the jitter of activations and the cost of
       a switch of each machine, for the proof of time (below)
   * - ``valid_for``
     - How long the messages of a topic are good for after they are published (chapter 11)
   * - ``schedule``
     - The order and the activation of activities (chapter 12)
   * - ``modes``, ``restart``
     - What the system does when a part fails (below)
   * - ``blackbox``
     - Keep what happens on each machine (below)
   * - ``closed``
     - Only what was checked runs (below)
   * - ``integrity``, ``security``
     - Checked messages, and a secured network (below)

A larger one, with a driver that is a ROS 2 node:

.. code-block:: yaml

   external: [/image_raw]               # written outside the system (a ROS 2 driver)
   multi: [/diagnostics]                # several writers, on purpose
   chains:
     scan_to_cmd:
       path: [/scan, /controller, /cmd_vel]
       max_latency: 30ms
   machines:
     robot:
       processes:
         camera:
           run: ros2 run usb_cam usb_cam_node_exe
           describe: no                 # only runs on the robot: not asked

``crom check``
==============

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
       memory grows): its read could retry without bound. A warning, or an error when the
       cycle requires real time (chapter 7)
   * - Parameters
     - What the command line and the parameter files of each process give, against what
       its components declare
   * - Memory
     - What the topics take, against the memory of each process and of each machine
   * - Guarded states
     - One shared by a real-time activity and one that is not, or by real-time ones with
       deadlines ten times apart, is a warning (chapter 6). The most it is held counts in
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
=======================

Chapter 4 left a promise: with a budget, ``crom check`` can **prove** that every
real-time activity meets its deadline. This is that proof. Four letters are used, which
are the three times of chapter 4 and the result:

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
from the deadlines (chapter 7), so ``crom check`` knows them. For each processor it adds,
to the cost of each activity, what the others can take from it, and that is ``R``. The
activity fits if ``R ≤ D``.

What CROM itself adds is counted too, each where it is declared, and the line of an
activity shows it when it is not zero:

- ``B``, **blocking**: the longest a guarded state (chapter 6) can be held by an activity of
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

The first three lines are the camera and the smoother of :ex:`system_ordered` (chapter 12), both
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

Chains: from a sensor to an actuator
====================================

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
known it is used instead of the deadline. And in an order of ``schedule:`` (chapter 12) a
stage adds its deadline and not its period, because it does not wait for its turn: this
is the figure that shows what declaring the order is worth.

A chain's bound is built only from proven responses. A component without cycles, or in
Python, a stage whose response is not proven, or a crossing between machines without
``network:``, makes the chain ``UNKNOWN``, and the output says which parts are hypotheses.
A system that declares chains is asking for rigor: there, what ``crom check`` finds stops
a deploy.

Parameters and memory
=====================

Two more things are known before starting, and are a common reason for a system that
does not come up:

.. code-block:: console

       memory of robot: 412 MiB of 1.9 GiB of /dev/shm (21%); largest: /points 256 MiB, /map 48 MiB
     ! /controller needs parameter robot_radius: give it with -p robot_radius:=<value> or in its parameter file
     ~ max_sped is given to /controller (in params/nav.yaml), which does not declare it (max_speed?)

- **Parameters** (chapter 13). A value of another type or out of range is an error, with
  where it was given. So is a required parameter nobody gives. A name nobody declares
  is a warning, with the name that was probably meant: CROM catches the typo before the
  robot starts.
- **Memory** (chapter 11). Each output says what it takes now and at most, and ``crom
  check`` adds it up: per process against its ``memory:``, and per machine against its
  ``/dev/shm`` (over 80 % is a warning, over 100 % an error). An output of a real-time
  activity whose type has no largest size and no capacity declared is an error.

Modes: what the system does when a part fails
=============================================

A robot without its camera can go on slowly with the laser; without the laser, it has to
stop. Every robot has rules like these, and they are usually spread over the code of
several nodes. With CROM they are declared in the system file:

.. code-block:: yaml

   modes:
     nominal:
       active: [/lidar, /camera, /pilot]
       parameters:
         /pilot:
           max_speed: 1.0
     degraded:
       active: [/lidar, /pilot]
       parameters:
         /pilot:
           max_speed: 0.3
     safe_stop:
       active: [/stopper]
     within: 500ms
     on_unknown: keep        # a rule whose input cannot be read: keep (the default) or act
     when:
       lost /camera: degraded
       stale /scan 300ms: safe_stop

A **mode** says which of the components it names are active, and which parameters they
take. Components no mode names are left as they are. The modes are written from the most
capable to the safest: the first one is where the system starts (``initial:`` says
another), and the last one is the **safe mode**, where any failure ends (``safe:``). The
safe mode should need nothing that can be lost: a stopper, not the sensors.

The components need nothing for this. None of the parts of this robot knows about modes:
they are taken through their life cycle and given parameters, as any ROS 2 life cycle
manager would do. The daemon of the machine keeps the modes.

**A change of mode** is made whole and in order, within the time limit ``within:``:

1. what leaves is deactivated first, in reverse order;
2. the parameters are set, and judged by each component as in any other way;
3. what enters is activated, whoever writes before whoever reads.

**If any step fails** (a transition refused, a parameter refused, the time limit), the
system does not stay half way. It goes to the ``fallback:`` of the mode that was asked
for, if it has one, and from there down to the safe mode, saying why. A fallback is
always a safer mode, so this always ends.

**The rules** (``when:``) change the mode by themselves:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Rule
     - It holds when
   * - ``lost /camera: degraded``
     - a component of the current mode is lost: its process is gone, it is not active
       any more, or it is stuck in its step
   * - ``stale /scan 300ms: safe_stop``
     - a topic has had nothing new for that long

A rule whose input cannot be read (the status page of a component, a topic) is
**unknown**, for that rule only: the others are still evaluated. ``on_unknown`` says what
an unknown rule does: ``keep`` (the default) keeps the mode and says so, in the log of the
daemon and in ``crom mode``; ``act`` acts as if its condition held. The daemon that keeps
the modes answers ready or failed when it starts, and if it ends without being asked it
is said and started again: the modes never stop being watched in silence. A rule that
cannot change anything (the system is already in that mode or a safer one) does not wake
the daemon.

Rules only go **down**, towards safer modes. Going back up is never automatic: somebody
asks for it, a person or a program, once the cause is gone. Right after a change the
system can be given time to settle (``settle:``), during which the rules do not act.

``crom check`` verifies the modes before anything runs: every component named exists,
every parameter is declared and its value fits, every input with a freshness contract of
a component active in a mode has a writer active in that mode, and the rules name what
exists and only go down.

:ex:`system_rover` in ``crom_examples`` is a robot with these modes, in the five languages, and
``modes.system.yaml`` its system file:

.. code-block:: console

   $ ros2 run crom_examples system_rover lidar & ros2 run crom_examples system_rover_cpp camera &
   $ ros2 run crom_examples system_rover_py pilot & ros2 run crom_examples system_rover stopper &
   $ crom mode load $(ros2 pkg prefix crom_examples)/share/crom_examples/modes.system.yaml
   crom check: 4 components in 4 processes
   fine: 0 errors, 0 warnings
     1. nominal (initial): /lidar, /camera, /pilot
         /pilot max_speed=1.0
     2. degraded: /lidar, /pilot
         /pilot max_speed=0.3
     3. safe_stop (safe): /stopper
     when lost /camera -> degraded
     when stale /scan 300ms -> safe_stop
   cromd takes them now and goes to nominal
   $ crom mode set degraded
   degraded: reached
   $ crom mode               # which mode it is in, and why
   $ crom mode log           # every change, with its cause
   2026-12-16 06:21:55 UTC  (none) -> nominal  start  reached in 48 ms
   2026-12-16 06:21:59 UTC  nominal -> degraded  crom mode set (ana@laptop)  reached in 19 ms
   2026-12-16 06:22:00 UTC  degraded -> safe_stop  rule stale /scan 300ms: nothing new for 301 ms  reached in 46 ms

Stop the camera while in ``nominal`` and the system goes to ``degraded`` by its rule.
Stop the lidar and it goes to ``safe_stop``. ``crom mode set nominal`` then fails and says
why, with the component that did not follow, and the system is back in ``safe_stop``.

The mode is also published on ``/crom/mode``, for components and ROS 2 nodes (``ros2
topic echo /crom/mode``). A program can manage the modes too, in any language: ask for
one from inside its step without waiting, and follow how it went. :ex:`system_mode_manager` in
``crom_examples`` brings the rover back from ``safe_stop`` once it can, which rules never
do.

What falls is put back to work
==============================

Going to a safer mode is one answer to a failure. Often a better first answer is to try
again, a bounded number of times:

.. code-block:: yaml

   restart:
     /camera:
       max: 1          # restarts it may have...
       within: 60s     # ...in this window
       grace: 3s       # how long its process may take to come back (5 s if not said)

A component of this list that falls is put back to work. One that a reaction took out (a
fault on its deadlines, a deactivation) is taken through its life cycle again by the
daemon. One whose process died is started again by systemd, in a deployed system, and the
daemon takes it to work when it comes back. What somebody took out of work on purpose
(``crom lifecycle set``, a change of mode) is left as it is.

Past ``max`` restarts in ``within``, or when its process does not come back in ``grace``,
the component is **lost**: it is said as an incident, and the rule ``lost`` of the modes
takes over. So the two sections work together: first try again, then degrade. ``crom
restart`` and ``crom ps`` say how many restarts each component had in its window, and
which are lost.

The black box
=============

``blackbox: on`` in the system file turns on the black box of chapter 8 on every machine
of the system, from the start. It keeps what the components and the daemon said about
themselves (transitions, reactions, late cycles, stuck steps, changes of mode, restarts,
processes that died, and what the loggers say from ``WARN`` up), and a copy around each
grave event. A component only writes to shared memory, with no system call in its step;
the daemon puts it on disk. With the modes and the restarts, it is what answers "why did
the robot stop last night": ``crom blackbox incidents`` and ``crom blackbox show``.

A sealed system
===============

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

``crom deploy`` does all of this by itself for a system with ``closed: true``. It is for
the robot that is delivered, not for the afternoon in which you are still changing
things: without it, a new node joins the system as it always did.

Two more declarations go in the same direction. ``integrity: [/cmd_vel]`` makes every
writer of a topic add to its messages a check of what they are and say, and every
reader refuse what does not match, as if it had not come (it does not prove who sent them:
that is what ``security`` and access control are for). And ``security: on`` gives each
machine a certificate when it is deployed, so that the router and the nodes speak with
mutual TLS and a node without a certificate does not get in.

Deploying
=========

``crom deploy`` builds (on your laptop, for the robot), sends and starts the system the
file describes, and runs ``crom check`` first. What the check finds is said, and the
deploy goes on, unless the system declares rigor (``closed: true``, ``chains:`` or
``modes:``, or a contract that demands it): then an error stops it. On the robot the
system runs as services that start at boot.

Switching from one release to the next is a **transaction kept on the robot**: each step
(stop, switch, start, verify, commit) is written in a journal of the release before it is
taken, so a cut connection or a reboot never leaves it half done; the next ``crom deploy``,
``crom deploy status`` or the boot finishes it. A release that does not come up gives way to
the one before, and the outcome of that is checked and said as it is: ``restored``,
``failed`` or ``unknown``, never assumed. Stopping is read back from the robot, too. What is
signed is the **whole release tree** as it is on the robot (programs, libraries, scripts,
units): before anything of a release runs, a verifier installed outside the releases checks
it, and a changed or added file is refused, by name. :doc:`deploying` has all of it.

A whole system: EasyNav
=======================

`EasyNav <https://github.com/crom-robotics/EasyNavigation/tree/crom>`_ is a complete
navigation stack: costmaps, AMCL localization, A* planning and MPC control. On CROM it
keeps the same algorithms, plugins and parameters, and its seven components run in two
chains (a real-time one and a slow one) and three activities, each plugin at its own rate, as
one group with one life cycle. The controller declares freshness contracts on the pose and on
the obstacles: without a recent one its cycles are held, and the robot brakes.

Meanwhile RViz, the ROS 2 command line, Gazebo and its own terminal interface keep working
with it as they always did, and ``crom ps`` shows the schedule it really keeps. It is the
best example of what this book has been saying: there is nothing to choose. ROS 2 is the
language the robot speaks, and CROM is the part of your system that takes care of time.

Where to go from here
=====================

- :repo:`crom_examples`: every program of this book and many more, in Rust, C++, Python
  and Ada, and nearly all of them in TypeScript.
- :doc:`The API <../api/index>` of each language, and the command line.
- :doc:`../critical/index` and :doc:`../ros2/index`, for what CROM gives to critical
  systems and how it lives with ROS 2.

**What you learned:** what a program declares; the system file and its sections; ``crom
check`` and what it verifies, with the proof that the real-time activities fit in time
(``C``, ``T``, ``D`` and ``R``) and the bound of a chain, each property with its verdict
(``PASS``, ``FAIL``, ``UNKNOWN``) and what rigor makes of it; the modes of the system, with
their rules and what happens when a change fails; restarts; the black box; sealing a
checked system; ``crom deploy``; and a whole navigation stack running this way.

.. container:: crom-by-crom

   .. image:: /images/by_crom.webp
      :alt: By Crom!
