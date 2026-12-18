:nosearch:

4. Sequences: components in a fixed order
#########################################

A robot is rarely one component. A sensor reads, a filter cleans, a controller decides.
If each one runs in its own process, on its own schedule, the age of what the controller
sees depends on who woke up first. A **sequence** removes that question: several
components run **one after the other, in an order you give**, in every cycle.

A pipeline
==========

A sensor, a filter and a controller in one process, ten times per second.

.. example:: pipeline

Each reading is the number of the cycle that produced it, so the controller can tell how
old what it works on is:

.. code-block:: console

   $ ros2 run crom_examples pipeline
   Cycle 1: the controller works on reading 1 (0 cycles old)
   Cycle 2: the controller works on reading 2 (0 cycles old)

Each component takes the picture of its inputs **right before its own step**: what the
sensor publishes in a cycle reaches the controller in the same cycle. Now run it the other
way round:

.. code-block:: console

   $ ros2 run crom_examples pipeline reverse
   Cycle 3: the controller works on reading 1 (2 cycles old)

Same components, same code: only the order changed, and the reading is two cycles old.
In a sequence that is a decision you make and can read in the code, not an accident of the
scheduler.

Every component keeps its identity: its contracts, its counters, its line in ``crom ps``,
its trace. When the contract of one does not hold, only its step is held: the others still
run. ``crom trace gantt`` draws the three steps, always in order. A number as argument
(``pipeline 20``) stops the run after that many cycles.

An order the integrator declares
================================

A sequence puts its order in the code of one program. Often the components are in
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
   ...
   /camera  order sense_to_drive #1, +0 ms
   /smoother  order sense_to_drive #2, +20 ms
   /pilot  order sense_to_drive #3, +40 ms
   $ ros2 run crom_examples ordered camera & ros2 run crom_examples ordered_cpp smoother &
   $ ros2 run crom_examples ordered_py pilot
   Cycle 23: the pilot works on a reading 39 ms old

Each runs at its place in the period of the machine: the camera at its start, the smoother
when the camera's deadline is over, the pilot when the smoother's is. The pilot always
works on the reading of the same period. Without the order (``crom schedule clear``) the
same three give readings of any age up to two periods, depending on when each started.
Two of an order in the same process do not wait for their place: the next starts as soon
as the one before ends. And ``activation: /planner: on /goals`` runs a component when its
input has new data instead of by the clock. ``crom schedule`` shows the table that is in
the domain, and ``crom ps`` the place of each component in it
(``[order sense_to_drive #2, +20 ms]``).

A fast loop and a slow one
==========================

Real systems mix rates. A component can have **cycles with a name** besides its main ones —
a fast loop next to a slow one — and a stage of a sequence can go **at a rate of its own**.

Two sequences at two rates need two threads, and CROM makes them: the next chapter
runs ``two_rates``, with a fast **loop** (the sensor, and the controller's ``fast``
cycles at 50 Hz) and a slow **activity** of the controller, and one life and one end for
all of it.

One component, one life
=======================

The cycles of a component share one life cycle (chapter 6): the main ones take the
component through it, and the named ones follow — they only run while the component is
active.

Chapter 5 compares sequences with the other ways of running code: activities, loops and
``crom::run``.

**What you learned:** ``Sequence``; the order of execution is part of the design, in the
code or in the system file; stages with a rate of their own; cycles with a name.

.. container:: crom-dark-nav

   :doc:`← Before <ch03_cycles>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch05_activities>`
