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
its trace. ``crom trace gantt`` draws the three steps, always in order.

A fast loop and a slow one
==========================

Real systems mix rates. A component can have **cycles with a name** besides its main ones —
a fast loop next to a slow one — and a stage of a sequence can go **at a rate of its own**.

.. example:: two_rates

Two sequences, each in its own thread: a fast one at 100 Hz with the sensor and the
controller's ``fast`` cycles at 50 Hz, and a slow one at 5 Hz with the controller's main
cycles. The rates are kept without drift, each cycle of a slower stage running in the
first cycle of its sequence at or after its instant. ``crom ps`` shows ``/sensor``,
``/controller`` and ``/controller:fast``, each with its rate. Here the program starts the
second thread itself; the next chapter lets CROM make it — and the threads of every loop and
activity of a component — with one life and one end for all of them.

One component, one life
=======================

The cycles of a component share one life cycle (the next chapter): the main ones take the
component through it, and the named ones follow — they only run while the component is
active.

**What you learned:** ``Sequence``; the order of execution is part of the design; stages
with a rate of their own; cycles with a name.
