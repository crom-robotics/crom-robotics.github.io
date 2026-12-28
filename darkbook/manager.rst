:nosearch:

Crom Manager: the console in a browser
######################################

Crom Manager shows the graph, component health, resource usage and traces.
Operators can remap ports, change parameters and modes, drive lifecycle
transitions and deploy a release.

Start and connect
=================

Start the console in the environment of the domain you want to inspect:

.. code-block:: console

   $ crom manager start
   Crom Manager is running: open this address in a browser
     http://127.0.0.1:7420/?token=<token>

Open the address printed by your process. Keep its token private. Use
``crom manager status`` to retrieve the address, or
``crom manager stop`` to stop the server. To try the console, leave the
talker and listener from :doc:`subscribing` running.

The server listens on loopback. For access from another machine, forward
the port over SSH:

.. code-block:: console

   $ ssh -L 7420:127.0.0.1:7420 operator-pc

The browser shows unavailable or stale observations as unknown. After a
disconnect, check the age of the observations before using them to decide
whether to act.

Going deeper into the Manager console
=====================================

What runs
---------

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
-------------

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

Choose the one-, five- or ten-minute window. Hover over a chart to compare
the same instant across charts. A missing measurement is shown as a gap.
The browser keeps up to ten minutes of data while it is open.

**Open** on a component shows it large: its CPU, memory, involuntary switches and faults, and,
for each of its cycles, how long its steps take (average and largest, with the 99th
percentile) and how late it starts. Those figures come from the traces of the component, read
each second only while it is open.

.. image:: /images/manager/dashboard-open.webp
   :target: ../_images/dashboard-open.webp
   :alt: A component opened in the Dashboard: its CPU, memory, switches and faults, the steps of its cycle and how late it starts

The graph
---------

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
---------------------

**Components** is ``crom ps`` as a table you can filter by name, state and machine. Click one
to open its inspector: every figure with its unit (period, deadline, cycles, late, held and
skipped, the longest step and the longest start delay, lock waits, allocations in steps), its
**life cycle** with the transitions it can take now, its **parameters** with their types,
descriptions and ranges, and its ports.

.. image:: /images/manager/components.webp
   :target: ../_images/components.webp
   :alt: The Components view with the inspector of /robot open

Confirm a parameter change or transition in the inspector. Each request
identifies the server and domain. If either has changed, the server refuses
the request with HTTP ``409``. The audit trail records applied changes.

**Topics** is ``crom top``: every topic with its writers and readers, rate, age, size, shared
memory and the lag of its slowest reader.

.. image:: /images/manager/topics.webp
   :target: ../_images/topics.webp
   :alt: The Topics view: chatter, cmd_vel, image, relay, scan and others with rates and ages

Modes
-----

**Modes** shows the modes from :doc:`modes`: which components run in each, with which parameters,
the mode the system is in, its rules, and every change with its cause and how long it took. Any
other mode is one click away (**Change to…**), with a reason that goes into the log.

.. image:: /images/manager/modes.webp
   :target: ../_images/modes.webp
   :alt: The Modes view: nominal, degraded and safe_stop, and the changes with their causes

Traces
------

**Traces** records the traces of a few seconds when you ask, as ``crom trace`` does. **Record
the figures** gives, for every span, how often it ran, how long it took (average, longest, 99 in
100) and how regular its period was. **Record a timeline** draws each span of that time on a
line of its own.

.. image:: /images/manager/traces-timeline.webp
   :target: ../_images/traces-timeline.webp
   :alt: The Traces view: a table of spans with their times and periods, and a timeline below

These figures describe the recorded interval. For a conditional response-time
bound, see the declared costs and assumptions in :doc:`systems`.

What the domain kept
--------------------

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
---------

Start the console with the system file from :doc:`ch16_deploying`. The server
uses the operator account's SSH credentials:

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

The console displays the progress reported by ``crom deploy``. A
percentage appears when the total is known. After a failure or timeout,
read the release reported by the target. An unreachable target leaves
the result unknown.

.. image:: /images/manager/deploy-progress.webp
   :target: ../_images/deploy-progress.webp
   :alt: A deploy in progress: rover at step 2 of 8, 12 of 33 packages built, arm pending

**Rollback…** takes one machine back to its previous good release, after a confirmation, and
**Logs** shows what its processes said lately. One deploy or rollback runs at a time.

.. note::

   The deployment action uses the system file given to ``crom manager start``
   and the machines declared in that file.

For programs
------------

Everything the pages show comes from an HTTP API on the same address, which a program can use
with the token as ``Authorization: Bearer <token>``. The endpoint and response reference is in :doc:`HTTP API <../api/manager>`.

A tool of your own can do what the console does without being a component itself, in any
language: a **system manager** acts on a domain in the name of whoever ``CROM_ACTOR`` says,
and the audit trail keeps that name. The example :ex:`system_console` shows it:

.. example:: system_console

Starting Crom Manager from the command line
-------------------------------------------

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom manager`
