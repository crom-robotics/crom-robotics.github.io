6. Parameters with a type and limits
####################################

A component is configured with **parameters**, as a ROS 2 node is. In CROM a parameter is
declared with a default value, which fixes its type, and with **what it admits**: a range,
or no change at all once the component runs. A value that breaks that is refused before it
reaches the component — so the component has no code to check values.

A cruise control
================

.. example:: cruise

Three parameters: ``max_speed`` (between 0 and 2 m/s), ``label`` (any text) and ``wheels``
(read-only: said once, when it starts). The step reads a parameter like it reads an input:
``updated()`` says whether it changed, ``get()`` gives the value. A change is applied
between two cycles, so **inside a step a parameter is one value** from start to end.

Giving and changing values
==========================

.. code-block:: console

   $ ros2 run crom_examples cruise --ros-args -p max_speed:=0.5
   $ ros2 run crom_examples cruise --ros-args --params-file cruise.params.yaml

Parameter files are those of ROS 2 (the example installs one in
``share/crom_examples/params``). While it runs:

.. code-block:: console

   $ crom param list /cruise
   $ crom param describe /cruise max_speed
   $ crom param set /cruise max_speed 1.5
   $ crom param set /cruise max_speed 9       # refused: out of range
   $ crom param set /cruise wheels 3          # refused: read-only

``ros2 param list|get|set|describe|dump`` do the same, through ``cromd``. Values are
written as in YAML (``.inf`` too); NaN is never the value of a parameter.

**What you learned:** declared parameters with types and limits; values from the command
line, from ROS 2 parameter files and at run time; one value per step.
