13. Parameters, services, actions and TF without callbacks
##########################################################

In a ROS 2 node everything arrives through callbacks: that of the subscription, of the
server, of the answer, of the goal, of the parameter that changed. In a CROM component
there are none: the step asks when its time comes, and it never waits. That is what lets a
step keep a rate and a deadline even when it talks to slow services.

All of this is seen by the usual tools, and works with any node: ``ros2 param``,
``ros2 service call``, ``ros2 action send_goal``, ``tf2_echo``, RViz.

Parameters
==========

``cruise`` declares three parameters: one with limits, one free and one that is read
only.

.. example:: cruise

The default value fixes the type. They are given from outside as to any node:

.. code-block:: console

   $ ros2 run crom_examples cruise --ros-args -p max_speed:=0.5
   $ ros2 param set /cruise max_speed 1.5
   $ ros2 param set /cruise max_speed 5.0      # refused: out of its range

A value that breaks what was declared (another type, out of range, a change to a read-only
one) is refused, and whoever asked is told why. Changes from outside are applied **between
cycles**: a step sees the same value from start to end. ``updated()`` says whether it
changed since the last ``get()``.

Services
========

A server: its step answers what has arrived.

.. example:: add_two_ints_server

A client:

.. example:: add_two_ints_client

.. code-block:: console

   $ ros2 run crom_examples add_two_ints_server
   $ ros2 run crom_examples add_two_ints_client 2 3
   $ ros2 service call /add_two_ints example_interfaces/srv/AddTwoInts "{a: 2, b: 3}"
   $ ros2 run demo_nodes_cpp add_two_ints_client      # the ROS 2 demo client, on the same server

``ask`` is one call for a program that can wait: it waits for the server, asks and returns
the answer. Inside a step it is refused (``WouldBlock``) and nothing is sent: a slow
server cannot take the rate away from a step. A step asks in one cycle and looks in the
next ones:

.. code-block:: cpp

   service.call(request);
   if (auto response = service.answer()) {/* the answer to the last request, once */}

Actions
=======

A server, one goal at a time: the step asks for the goal and works on it.

.. example:: fibonacci_action_server

A client: it sends, and looks in the following cycles.

.. example:: fibonacci_action_client

.. code-block:: console

   $ ros2 run crom_examples fibonacci_action_server
   $ ros2 action send_goal /fibonacci example_interfaces/action/Fibonacci "{order: 8}" --feedback

No goal handles, no callbacks, no threads. ``ros2 action send_goal`` works on the server,
and the client asks any action server, whatever it is written with.

TF
==

.. example:: tf_broadcaster

.. example:: tf_listener

A query **never waits**: there is no ``waitForTransform`` in a step. ``run`` gathers what
has arrived when each cycle begins, and the picture stays still during the step. A
transform that is not known is not an exception: the query gives nothing and ``why`` says
what is missing, so the step asks again in its next cycle.

.. code-block:: console

   $ ros2 run crom_examples tf_broadcaster
   $ ros2 run tf2_ros tf2_echo world moon

What a component publishes is seen by ``tf2_echo``, RViz and every node, and the component
sees what they publish, ``/tf_static`` included.

**What you learned:** parameters with a type and limits, applied between cycles; services
and actions where the step asks and looks later, without waiting; TF with no waits inside
the step.
