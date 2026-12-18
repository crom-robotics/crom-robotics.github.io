:nosearch:

7. Parameters with a type and limits
####################################

A component is configured with **parameters**, as a ROS 2 node is. In CROM a parameter is
declared with a default value, which fixes its type, and with **what it admits**: a range,
or no change at all once the component runs. A value that breaks that is refused before it
reaches the component, so the component has no code to check values.

A cruise control
================

.. example:: cruise

Three parameters: ``max_speed`` (between 0 and 2 m/s), ``label`` (any text) and ``wheels``
(read-only: said once, when it starts). The step reads a parameter like it reads an input.

What a declaration says
=======================

A parameter exists from the moment the component declares it. The declaration is all there
is to write: there is no callback to validate a value, because everything a callback would
check is said here.

.. list-table::
   :header-rows: 1
   :widths: 20 40 40

   * - What is said
     - What it is
     - What CROM does with it
   * - The **default**
     - The value the parameter has when nobody gives another
     - It fixes the **type**. A value of another type is refused
   * - A **description**
     - What the parameter is for, in words
     - ``crom param describe`` and ``ros2 param describe`` show it
   * - A **range**
     - The smallest and the largest value a number admits, both included
     - A value outside it is refused
   * - **Read-only**
     - The parameter keeps the value it starts with
     - Any change once the component runs is refused. A value given at the start is
       taken
   * - **Required**
     - The parameter has no value of its own: one must be given from outside
     - Without a value, the component is not made. It is a parameter declared without a
       default in ``rclcpp``

The types are those of a ROS 2 parameter: a boolean, a whole number of 64 bits, a number
(a double), a text, bytes, and lists of each. Two things make values easier to write: a
whole number is taken where a number is expected (``1`` for ``1.0``), and ``[]`` is a list
of any type. NaN is never the value of a parameter; infinity is (``.inf``, ``-.inf``).

Use a range whenever a number has limits: it is the difference between a robot that is
told "no" and one that tries to go at 9 m/s. Use read-only for what the component only
looks at when it starts (the number of wheels, the size of a buffer): it tells whoever
changes it that the change would do nothing, instead of accepting it in silence. Use
required for what has no sensible default (the radius of *this* robot).

Reading a parameter in the step
===============================

A parameter is read like an input, and there is nothing else to do with it:

- ``get()`` gives the value. When nothing changed it costs one atomic load, so a step can
  call it in every cycle.
- ``updated()`` says whether the value changed since the last ``get()``. It is for the
  work that only has to be done when a value changes: the cruise control says its new
  speed once, not in every cycle.
- ``set()`` changes it from inside the component. The value is checked like one that
  comes from outside: what breaks the declaration is refused.

Declaring a parameter again in the same way gives another handle of the same parameter,
with the value it has now.

Giving values
=============

A parameter takes its value from the last of these that speaks:

.. list-table::
   :header-rows: 1
   :widths: 34 20 46

   * - Who gives the value
     - When
     - How
   * - The declaration
     - at the start
     - the default
   * - The command line
     - at the start
     - ``--ros-args -p max_speed:=0.5``
   * - A parameter file of ROS 2
     - at the start
     - ``--ros-args --params-file cruise.params.yaml``
   * - ``crom param set``
     - while it runs
     - it asks the parameter services of the component, in the shared memory of the
       machine: no daemon is needed
   * - ``ros2 param set``, ``rqt_reconfigure``
     - while it runs
     - through the Zenoh router and ``cromd``, as every exchange with ROS 2
   * - A mode of the system
     - when the mode changes
     - the daemon sets what the mode says (last section)
   * - The component itself
     - in its code
     - ``set()``

At the start:

.. code-block:: console

   $ ros2 run crom_examples cruise --ros-args -p max_speed:=0.5
   [INFO] [1765112345.123456789] [cruise]: 4 wheels, at most 0.5 m/s
   Cycle 1: Cruising at 0.5 m/s
   $ ros2 run crom_examples cruise --ros-args --params-file \
       $(ros2 pkg prefix crom_examples)/share/crom_examples/params/cruise.params.yaml

Parameter files are those of ROS 2 (the example installs its own, ``cruise.params.yaml``):
the name of the node, ``ros__parameters``, and the values. While it runs:

.. code-block:: console

   $ crom param list /cruise
   $ crom param describe /cruise max_speed wheels
   max_speed: double, 0 to 2
     How fast to go, in m/s
   wheels: integer, read only
   $ crom param set /cruise max_speed 1.5
   /cruise: max_speed = 1.5

``ros2 param list|get|set|describe|dump`` do the same. Values are written as on the command
line, which is how YAML writes them: ``true``, ``3``, ``1.5``, ``[1, 2.5]``, and anything
else is text.

For ROS 2 the component is a node with parameters like any other: the first parameter it
declares brings the parameter services of ``rcl_interfaces`` with it, and every change is
told on ``/parameter_events``.

When a change is applied, and why
=================================

A change asked from outside is not applied when it arrives. It is applied **between two
cycles**, by the thread that runs the cycles of the component, with no step of any of its
activities in progress. So **inside a step a parameter is one value** from start to end,
whatever is asked meanwhile:

.. code-block:: console

   Cycle 7: Cruising at 0.5 m/s
   [INFO] [1765112349.623456789] [cruise]: max_speed is now 1.5 m/s
   Cycle 8: Cruising at 1.5 m/s

It is the rule of the picture of the inputs (chapter 3), for the same reasons:

- **Two reads agree.** A step that reads ``max_speed`` twice, or reads two parameters
  that belong together (a gain and its limit), never sees half a change.
- **No lock, no callback.** Nothing interrupts the step to hand it a value, and the step
  shares nothing with a thread that sets values.
- **The cost is one cycle.** A change waits at most until the cycle in progress ends,
  which for a parameter is soon enough.

A component with a loop of its own (chapter 2) has no "between cycles" that CROM knows of:
it calls ``serve_parameters()`` in its loop, where it wants the changes applied.

What is refused, and how the asker is told
==========================================

Every value goes through the same check, whoever gives it: its type, its range, whether
the parameter may change, whether it was declared at all. The component never sees a value
it did not ask for. What changes with the way the value is given is who is told, and how:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - The value came from
     - A value that breaks the declaration is
   * - The command line or a parameter file
     - an error where the parameter is declared: the component does not start with it.
       ``crom check`` says it before anything runs
   * - ``crom param set``
     - refused: the command prints the reason and fails
   * - ``ros2 param set``
     - refused: the answer of the service carries the same reason, and the tool prints it
   * - A mode of the system
     - a change of mode that failed: the system goes to the fallback of that mode, saying
       why
   * - ``set()`` in the component
     - an error for the code that called it (a ``crom::Error``, an exception)

.. code-block:: console

   $ crom param set /cruise max_speed 9
   crom: /cruise: parameter 'max_speed' must be between 0 and 2: 9 is not
   $ crom param set /cruise wheels 3
   crom: /cruise: parameter 'wheels' cannot be changed: it is read only

The value the component had is untouched in both cases, and its step never knew.

One case is different on purpose. A name **nobody declares**, given at the start with
``-p`` or in a file, is not an error: a ROS 2 node ignores it, and so does a component.
It is usually a typing mistake, and ``crom check`` is what finds it:

.. code-block:: console

   ! /controller needs parameter robot_radius: give it with -p robot_radius:=<value> or in its parameter file
   ~ max_sped is given to /controller (in params/nav.yaml), which does not declare it (max_speed?)

The first line is a required parameter nobody gives (an error); the second, a name that
is not declared, with the name that was probably meant (a warning). ``crom check`` knows
both without running anything, because a program can say what it declares (chapter 12).

Parameters and the modes of the system
======================================

A system can have **modes**: ``nominal``, ``degraded``, ``safe_stop``. Each mode says which
components are active (the life cycle of chapter 6) and which parameters they take, in the
system file:

.. code-block:: yaml

   modes:
     nominal:
       active: [/lidar, /camera, /pilot]
       parameters:
         /pilot:
           max_speed: 1.0
       fallback: degraded      # a failed change to nominal goes here (safe if not said)
     degraded:
       active: [/lidar, /pilot]
       parameters:
         /pilot:
           max_speed: 0.3

When the mode changes, the daemon deactivates what leaves, **sets the parameters** and
activates what enters. For the component it is a change like any other: judged against
what it declared, applied between two cycles, seen by the step with ``updated()``. The
pilot does not know that there are modes; it knows that its ``max_speed`` is now 0.3.

Because the values of a mode are checked like any other, a mode can be wrong: 3 m/s for a
parameter that admits 2. ``crom check`` proves before anything runs that every parameter a
mode names is declared and that its value fits. If one is refused all the same while the
system runs, the change of mode fails and the system goes to the fallback of that mode,
and from there down to the safe mode, saying why. Modes are the subject of chapters 12 and
16.

**What you learned:** what a declaration says (type, description, range, read-only,
required) and what CROM does with each; ``get()``, ``updated()`` and ``set()``; values from
the command line, from ROS 2 parameter files, from ``crom param`` and ``ros2 param``;
changes applied between cycles, so a parameter is one value per step; how each asker is
told of a refusal; and parameters set by the modes of the system.

.. container:: crom-dark-nav

   :doc:`← Before <ch06_life_cycle>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch08_services>`
