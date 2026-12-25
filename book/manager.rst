Crom Manager: the console in a browser
######################################

Every chapter of this Book looked at the system with a command: ``crom ps``, ``crom top``,
``crom graph``, ``crom trace``, ``crom mode``, ``crom blackbox``, ``crom deploy``. **Crom
Manager** puts all of them in one page of your browser, live, and lets you act on what you see:
point a port elsewhere, take a component through its life cycle, change a parameter or the
mode, record traces, deploy.

It is a console, not another source of truth. Everything it shows is what the ``crom``
commands say, through the same core, and nothing is worked out on top of it. Every change it
makes goes through CROM's own checks and lands in the audit trail with your name.

**It says only what it knows.** Each view shows how old its evidence is. No data, or data
older than its window, is shown as **unknown**, never as healthy: a component whose figures
stopped coming is not painted green. After the connection drops and comes back, what was
seen before stays on the page, labelled old, until fresh data replaces it. A look that fails
is tried again, and a newer look cancels an older one, so a late answer never overwrites a
recent one.

Start it, open it, stop it
==========================

It is off until you start it, and it only runs on your own computer:

.. code-block:: console

   $ crom manager start
   Crom Manager is running: open this address in a browser
     http://127.0.0.1:7420/?token=bTqvC1wHrzt6LmnbUS6Boud3WeCkakyN7GRBoSmTkzE
   Stop it with: crom manager stop
   It looks at CROM domain 0.

``start`` gives the terminal back at once; the server goes on in the background. Open the
address in any browser. The token in it is a secret: without it, the console answers nothing.
``crom manager status`` prints the address again, and ``crom manager stop`` stops it.

It only listens on this computer (``127.0.0.1``). To open it from another one, forward the port
over ssh: ``ssh -L 7420:127.0.0.1:7420 operator-pc``. The page loads nothing from the
network, so it works on a robot's network with no Internet too.

To try it, start some of the examples first. The pictures on this page come from the robot with
modes of chapter 14 and the talker, relay and listener of the first chapters:

.. code-block:: console

   $ crom blackbox on
   $ ros2 run crom_examples talker_cpp &  ros2 run crom_examples relay &  ros2 run crom_examples listener_py &
   $ ros2 run crom_examples run_reconfigure &
   $ ros2 run crom_examples system_rover lidar &  ros2 run crom_examples system_rover_cpp camera &
   $ ros2 run crom_examples system_rover_py pilot &  ros2 run crom_examples system_rover stopper &
   $ crom mode load $(ros2 pkg prefix crom_examples)/share/crom_examples/modes.system.yaml
   $ crom manager start

What runs
=========

**Overview** answers the first question: is anything wrong? It counts the CROM components,
the ROS 2 nodes, the components of other machines and the topics, and lists under **Needs a
look** whatever is dead, stalled or held (with its cause), a machine that went silent, a topic
that is read but that nobody writes, or a ``cromd`` that is not running.

.. image:: /images/manager/overview-light.webp
   :target: ../_images/overview-light.webp
   :alt: The Overview of Crom Manager: ten CROM components, eight topics, nothing that needs a look
   :class: light-only

.. image:: /images/manager/overview-dark.webp
   :target: ../_images/overview-dark.webp
   :alt: The Overview of Crom Manager in dark mode
   :class: dark-only

The page follows the theme of your system; the button at the top right switches between
light and dark. The bar at the top says which CROM domain it looks at: click it to look at
another one. **Pause** freezes what is shown while you read it.

**Machines** shows every machine of the domain at once: its components, how many are dead, the
worst health of any of them, its topics, and whether its daemon answers.

.. image:: /images/manager/machines.webp
   :target: ../_images/machines.webp
   :alt: The Machines view: this machine, ten components, none dead, worst health warn

What it costs
=============

**Dashboard** draws, as charts that move, what the system costs while it runs: each machine
(its cores, memory, network and temperature), CROM as a whole (messages and bytes per second,
how many cycles run, what the daemons cost), and each component (its CPU and memory, and how
late its cycles start). Every machine of the domain is there, a robot included: each one
measures itself and its daemon answers when the page asks. These are the figures that
``crom usage`` gives in a terminal.

.. image:: /images/manager/dashboard-light.webp
   :target: ../_images/dashboard-light.webp
   :alt: The Dashboard: CPU, memory, network and temperature of this machine, a chart per core, and the messages, bytes, cycles and daemons of CROM
   :class: light-only

.. image:: /images/manager/dashboard-dark.webp
   :target: ../_images/dashboard-dark.webp
   :alt: The Dashboard in dark mode
   :class: dark-only

Each card has a title, the figure of now and a small line of what it drew in the window you
chose (one, five or ten minutes); a dashed line is the second thing the card names. Move the
pointer over a chart and every chart shows the same instant. A value that cannot be read (a
machine without a temperature sensor, a component that just started) is a gap in the line,
never a zero. Each component has a border by its health (green; amber and dashed; red and
double), and those with trouble come first. The charts hold the last ten minutes seen while the
page was open, also while you look at another view, so coming back to the Dashboard shows what
happened meanwhile. Nothing else keeps them, and nothing is read while the page is closed.

**Open** on a component shows it large: its CPU, memory, involuntary switches and faults, and,
for each of its cycles, how long its steps take (average and largest, with the 99th
percentile) and how late it starts. Those figures come from the traces of the component, read
each second only while it is open.

.. image:: /images/manager/dashboard-open.webp
   :target: ../_images/dashboard-open.webp
   :alt: A component opened in the Dashboard: its CPU, memory, switches and faults, the steps of its cycle and how late it starts

The graph
=========

**Graph** is the map that ``crom graph`` draws in the terminal, with the same judgement of
health: a box for each component and node, a line for each topic (solid), service (dashed) and
action (dotted), with its rate. Marks move along the lines while data flows. Green is fine,
amber is something to look at (here, ``/stopper`` is inactive, as the mode ``nominal`` wants),
red is wrong. Click a box or a line to read what the core says of it.

.. image:: /images/manager/graph-light.webp
   :target: ../_images/graph-light.webp
   :alt: The Graph view: lidar and camera feed the pilot; the talker feeds the listener and the relay
   :class: light-only

.. image:: /images/manager/graph-dark.webp
   :target: ../_images/graph-dark.webp
   :alt: The Graph view in dark mode
   :class: dark-only

**Rewire** points the port of a running component somewhere else, as ``crom remap`` does: drag
the end of a line to another box, and the console asks CROM first what would happen (who would
write and read there, whether the type fits, whether the system is sealed), shows it, and
applies it only when you confirm. The change is checked again when it is made, and the page
then looks at the ports again to show that it took. **Reset** undoes it the same way.

Components and topics
=====================

**Components** is ``crom ps`` as a table you can filter by name, state and machine. Click one
to open its inspector: every figure with its unit (period, deadline, cycles, late, held and
skipped, the longest step and the longest start delay, lock waits, allocations in steps), its
**life cycle** with the transitions it can take now, its **parameters** with their types,
descriptions and ranges, and its ports.

.. image:: /images/manager/components.webp
   :target: ../_images/components.webp
   :alt: The Components view with the inspector of /robot open

Each change is confirmed first, and it waits, saying why, until the page has confirmed
which server and which domain it is talking to. Every change carries that identity: a server
that was started again, or one that looks at another domain, refuses it (``409``) instead of
applying it somewhere you did not mean. Deactivate ``/robot`` and it says ``inactive`` a moment later;
set ``rate`` to a value the node refuses and the page shows the node's own reason. These are
the same requests that ``ros2 lifecycle set`` and ``ros2 param set`` make, and the audit trail
keeps them.

**Topics** is ``crom top``: every topic with its writers and readers, rate, age, size, shared
memory and the lag of its slowest reader.

.. image:: /images/manager/topics.webp
   :target: ../_images/topics.webp
   :alt: The Topics view: chatter, cmd_vel, image, relay, scan and others with rates and ages

Modes
=====

**Modes** shows the modes of chapter 14: which components run in each, with which parameters,
the mode the system is in, its rules, and every change with its cause and how long it took. Any
other mode is one click away (**Change to…**), with a reason that goes into the log.

.. image:: /images/manager/modes.webp
   :target: ../_images/modes.webp
   :alt: The Modes view: nominal, degraded and safe_stop, and the changes with their causes

Traces
======

**Traces** records the traces of a few seconds when you ask, as ``crom trace`` does. **Record
the figures** gives, for every span, how often it ran, how long it took (average, longest, 99 in
100) and how regular its period was. **Record a timeline** draws each span of that time on a
line of its own.

.. image:: /images/manager/traces-timeline.webp
   :target: ../_images/traces-timeline.webp
   :alt: The Traces view: a table of spans with their times and periods, and a timeline below

As in the terminal, these are times observed in this recording, not proven worst cases: the
proof is ``crom check`` with a budget (chapter 4).

What the domain kept
====================

**Audit trail** is ``crom audit``: every request that changed the running system, who made it,
from which process and machine, and on whose behalf. A change appears where it was asked and
where it was made. Filter it by text and by how far back.

.. image:: /images/manager/audit.webp
   :target: ../_images/audit.webp
   :alt: The Audit trail: transitions and parameters, made by cromd and by crom, for operator

**Black box** is ``crom blackbox``: whether it is on and where it keeps, what it kept lately
(warnings, missed deadlines, changes of mode and of life cycle), and its incidents, each
opened by its name.

.. image:: /images/manager/blackbox.webp
   :target: ../_images/blackbox.webp
   :alt: The Black box: the last five minutes, with a late cycle of /robot and the changes of mode

Deploying
=========

Started with a system file, the console deploys it to its machines with ``crom deploy``
(appendix :doc:`deploying`), as you would from a terminal, with your own ssh credentials. They
never reach the page:

.. code-block:: console

   $ crom manager start --system ~/robot_ws/crom.system.yaml

**Deployments** lists the machines of that file and what runs on each: the release, whether it
is active, whether its signature is valid and what it covers, the last switch from one release
to another, and the good releases kept to go back to.

.. image:: /images/manager/deploy-machines.webp
   :target: ../_images/deploy-machines.webp
   :alt: The Deployments view: two machines, rover and arm, each running release 5

Choose the machines (the order you choose them in is the order of the deploy). **Check the
machines** runs ``crom doctor`` on each: a machine that is not ready blocks the deploy, with
what to fix there. Then the plan says what will happen: one machine after another, the first
alone first, and none after one that fails. You confirm it by typing the name of the system.

.. image:: /images/manager/deploy-plan.webp
   :target: ../_images/deploy-plan.webp
   :alt: The plan of a deploy to rover and arm, after crom doctor said both are ready

Each machine then goes through the steps of ``crom deploy``: it is checked, the packages are
built here for its processor, its environment and sources are sent, the release is written,
signed and started, and it goes back by itself to the release before if the new one does not
come up. The switch from one release to the other is a transaction kept on the robot, with a
journal, so a lost connection never leaves it half done; going back is checked, and said as
it is: restored, failed or not known. A long step has a bar with how far it is, as ``crom deploy`` measures it: packages
built, bytes sent, processes started. There is a percentage only when the total is known, never
an estimate of the time left. If the tool below has said nothing for 20 seconds, the page says
so.

A deploy has a deadline: past it, the tool below is stopped (asked first, then forced), and
the result is what the robot is found to run, read back from it, or "not known" until it can
be read. A deploy counts as done only when the tool said so, ended without error and in time,
all three; anything else is shown as it is (failed, timed out, or contradicted), with the
release found on the robot.

.. image:: /images/manager/deploy-progress.webp
   :target: ../_images/deploy-progress.webp
   :alt: A deploy in progress: rover at step 2 of 8, 12 of 33 packages built, arm pending

**Rollback…** takes one machine back to its previous good release, after a confirmation, and
**Logs** shows what its processes said lately. One deploy or rollback runs at a time.

.. note::

   The page never runs a command nor names a file of its own: it deploys only the file given to
   ``crom manager start``, only to its machines, and runs ``crom deploy`` with fixed arguments.

For programs
============

Everything the pages show comes from an HTTP API on the same address, which a program can use
with the token as ``Authorization: Bearer <token>``. The reference of the commands, the views,
the security and the API is in :doc:`../api/manager`.

A tool of your own can do what the console does without being a component itself, in any
language: a **system manager** acts on a domain in the name of whoever ``CROM_ACTOR`` says,
and the audit trail keeps that name. The example :ex:`system_console` shows it:

.. example:: system_console

**What you learned:** how to start, open and stop Crom Manager and who can reach it; what each
view shows and which command it stands for; how to rewire a running system, change life cycles,
parameters and modes, record traces and read the audit trail and the black box; and how to
deploy a system file from the browser, checked first and followed step by step.
