Parameters
##########

Declare a parameter in the component constructor. Its default gives it a type.
Read it in the step to get the value for that cycle.

ROS 2 parameters already support typed values and runtime updates. CROM adds
scheduling rules for those updates. For a component with one periodic step,
the runtime applies a new speed limit between steps, so one computation can
read the same limit throughout. The usual ``ros2 param`` commands still work.
`ROS 2 node parameter API <https://github.com/ros2/rclcpp/blob/rolling/rclcpp/include/rclcpp/node.hpp>`__.

.. code-block:: cpp

   class Cruise : public crom::Component
   {
   public:
     Cruise() : crom::Component("cruise")
     {
       max_speed_ = param("max_speed", 0.75);
       schedule(crom::hz(1.0));
     }

     void step(crom::Cycle &) override
     {
       info("Speed limit: %.2f m/s", max_speed_.get());
     }

   private:
     crom::Param<double> max_speed_;
   };

Call ``crom::run(cruise)`` from the process entry point. While it runs, use
``ros2 param set /cruise max_speed 0.5`` or look up the parameter with ``crom param``.

:ref:`Parameter types and options <api-parameters>`

Going deeper into parameters
============================

:ex:`params` shows validation, a read-only parameter and a change made from ROS 2.

.. example:: params

A parameter is declared with a **default value, which fixes its type**: a boolean, an
integer, a floating-point number, a string, bytes, or a list of one of them. The
declaration can also say what the parameter admits:

.. list-table::
   :header-rows: 1
   :widths: 24 76

   * - In the declaration
     - What it means
   * - A description
     - Text for people: ``ros2 param describe`` shows it
   * - A range
     - A number must be within it. ``max_speed`` is between 0 and 2
   * - Read only
     - It can be given when the component starts, and nobody changes it afterwards.
       ``wheels`` is one
   * - Required
     - It has no value of its own: one must be given from outside, as a parameter
       declared without a default in ``rclcpp``, or the component is not made

The values are given from outside as to any node, on the command line or in a parameter
file of ROS 2:

.. code-block:: console

   $ ros2 run crom_examples params --ros-args -p max_speed:=0.5
   $ ros2 run crom_examples params --ros-args --params-file \
       $(ros2 pkg prefix crom_examples)/share/crom_examples/params/params.yaml
   $ ros2 param set /cruise max_speed 1.5
   $ ros2 param set /cruise max_speed 5.0      # refused: out of its range
   $ ros2 param set /cruise wheels 3           # refused: it is read only

.. code-block:: yaml

   cruise:
     ros__parameters:
       max_speed: 0.75        # between 0 and 2 m/s: the component says so
       label: "Strolling"
       wheels: 6

**There is no code to check values.** A value that breaks what was declared (another
type, out of range, a change to a read-only parameter) is refused **before it reaches the
component**, at the start or later, and whoever asked is told why. The component never
sees a value it did not ask for, so there is no validation callback to write.

**A change is applied between two cycles.** Inside a step a parameter is one value, from
the first line to the last, whatever is asked meanwhile. It is the picture of the inputs
again (:doc:`topics`): a step that reads ``max_speed`` twice gets the same number twice, and
a limit never changes in the middle of a computation that uses it. ``get()`` gives the
value, and ``updated()`` says whether it changed since the last ``get()``, for the step
that has something to redo when it does (:ex:`params` says it on the console).

In a component with several activities (:doc:`chains and activities <ch12_sequences>`) the parameters are served by its
main cycles, between their steps. A step of another activity that needs one value from
start to end reads it once.

**The whole configuration, and freezing it.** ``param_values()`` gives every parameter of
the component with its value now, whatever its type, to show it, save it or sign it. A robot
whose configuration was checked should not change it while it moves, and
``freeze_parameters("why")`` sees to that: from then on every change is refused with that
reason, from outside or from the component's own code, until ``unfreeze_parameters()``.
EasyNav does both in its safety mode: it signs the configuration it starts with, and freezes
it.

What the tools see: the parameters are those of a ROS 2 node. ``ros2 param
list|get|set|describe|dump`` work on them, and so does ``crom param``. And ``crom check``
(:doc:`system checks <ch14_system>`) compares what the command line of each process gives with what its
components declare, before anything runs: a value of another type or out of range, a
required parameter nobody gives, a name nobody declares.

Parameter command options
=========================

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom param`
