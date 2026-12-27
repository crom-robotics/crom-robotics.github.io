Transforms
##########

A TF broadcaster writes a frame relationship. A component that needs that
relationship asks its local TF buffer for a transform at the time of its data.
The usual ROS 2 TF tools can see the same frames.

Both ``tf2`` and CROM support querying the transform at a particular time.
Use the CROM buffer in a scheduled step when repeated queries need to see the
same frame data throughout that cycle. CROM samples what has arrived at the
start and returns immediately when the requested transform is unavailable.
The step can defer processing the data or apply its own fallback.
`ROS 2 tf2 buffer API <https://github.com/ros2/geometry2/blob/rolling/tf2_ros/include/tf2_ros/buffer.hpp>`__.

A broadcaster component sends a transform as part of its step. In this excerpt,
``broadcaster_`` is its TF broadcaster and ``pose_`` is the current pose of
``base_link`` in ``odom``.

.. code-block:: cpp

   void step(crom::Cycle & cycle) override
   {
     broadcaster_.send("odom", "base_link", cycle.now(), pose_);
   }

Run a complete broadcaster and inspect its frames:

.. code-block:: console

   $ ros2 run crom_examples tf_broadcaster_cpp
   $ crom tf tree

:ref:`Transform and broadcaster symbols <api-transforms>`

Going deeper into transforms
============================

.. example:: tf_broadcaster

.. example:: tf_listener

It is the TF of ROS 2, on its topics (``/tf``, ``/tf_static``). A component tells where
frames are with a broadcaster: ``send`` in its step for the frames that move, and
``send_static`` once for those that do not. A component that asks keeps its own picture
of the frames:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - The step asks
     - What it gives
   * - ``at(target, source, when)``
     - What takes data in ``source`` to ``target`` at an instant, interpolated between
       the two transforms that surround it, as ``tf2`` does
   * - ``latest(target, source)``
     - The latest there is, whenever it was told
   * - ``why``
     - After a query that gave nothing: what is missing

A query **never waits**: there is no ``waitForTransform`` in a step. ``run`` gathers what
has arrived when each cycle begins, and the picture stays still during the step. A
transform that is not known is not an exception: the query gives nothing and ``why`` says
what is missing, so the step asks again in its next cycle. Waiting would be the same
mistake as waiting for a service: the step would take as long as the slowest publisher of
transforms.

A control loop can ask for a transform at a time just after the most recent
sample. With ``tf2`` an application can query the latest known transform or
wait with a timeout for a transform at the requested time. CROM can project
recent motion forward within a configured limit and flags the estimate as
``extrapolated``. The default horizon is 50 ms or one and a half times the usual
interval for slower frames, for example 75 ms at 20 Hz. The limit can be changed
and extrapolation can be turned off. A query beyond the limit returns no value.

.. code-block:: console

   $ ros2 run crom_examples tf_broadcaster
   $ ros2 run crom_examples tf_listener
   $ ros2 run tf2_ros tf2_echo world moon
   $ ros2 run tf2_ros static_transform_publisher --x 10 --frame-id galaxy --child-frame-id world
   $ ros2 run crom_examples tf_listener galaxy moon

What a component publishes is seen by ``tf2_echo``, RViz and every node, and the component
sees what they publish, ``/tf_static`` included. The last command composes a transform
told once by a ROS 2 node, before the listener existed, with the ones the broadcaster
tells fifty times per second.

**What tf2 does, CROM does too.** Besides the queries of the table:

.. list-table::
   :header-rows: 1
   :widths: 34 66

   * - The step asks
     - What it gives
   * - ``transform(msg, target)``
     - A stamped message of ``geometry_msgs`` (a point, a vector, a quaternion, a pose,
       a transform, a wrench, a pose with its covariance) in another frame, by the
       transform at the instant of its header, as ``tf2``'s ``Buffer::transform``. The copy
       says the target frame and the instant of the transform used. It never waits: nothing
       if the transform is not known
   * - ``lookup_velocity(tracking, observation, when, averaging)``
     - How fast a frame moves with respect to another, as ``tf2``'s ``lookupVelocity``,
       also of a point and in a reference frame of your choice
   * - ``a * b``
     - Transforms composed, and values moved by a transform: ``*`` in C++, Rust and Python
       (``tf2``'s operator), ``"*"`` in Ada, ``mul`` in TypeScript

The answers are checked against those of ``tf2`` itself.

**A still picture per cycle, also with activities.** ``tf()`` is the buffer of every cycle
of the component, and ``tf("rt")`` that of one activity. Each cycle sees the frames as they
were when it began, even when several activities share one buffer: each gets its own view,
and nothing is copied for it.

Transform command options
=========================

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom tf`
