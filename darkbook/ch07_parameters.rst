:nosearch:

7. Parameters with a type and limits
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
   $ ros2 run crom_examples cruise --ros-args --params-file \
       $(ros2 pkg prefix crom_examples)/share/crom_examples/params/cruise.params.yaml

Parameter files are those of ROS 2 (the example installs its own, ``cruise.params.yaml``).
A value given at the start that breaks the limits (``-p max_speed:=9``) is an error where
the parameter is declared: the component does not start with it. While it runs:

.. code-block:: console

   $ crom param list /cruise
   $ crom param describe /cruise max_speed
   $ crom param set /cruise max_speed 1.5
   $ crom param set /cruise max_speed 9       # refused: out of range
   $ crom param set /cruise wheels 3          # refused: read-only

``ros2 param list|get|set|describe|dump`` do the same, through ``cromd``. Values are
written as in YAML (``.inf`` too); NaN is never the value of a parameter.

A parameter can also be declared **required**: it has no value of its own, and one must be
given from outside, like a parameter declared without a default in ``rclcpp``. ``crom check``
says what is missing or wrong before anything runs.

**What you learned:** declared parameters with types and limits; values from the command
line, from ROS 2 parameter files and at run time; required parameters; one value per step.

.. container:: crom-dark-nav

   :doc:`← Before <ch06_life_cycle>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch08_services>`
