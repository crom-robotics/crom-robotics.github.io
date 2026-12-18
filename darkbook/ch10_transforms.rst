:nosearch:

10. Where things are: transforms
################################

A robot needs to know where its frames are with respect to each other: the laser on the
base, the base on the map. CROM speaks the **TF** of ROS 2, on its topics (``/tf``,
``/tf_static``), with lookups interpolated as ``tf2`` does.

Telling where frames are
========================

A planet goes round the origin of ``world`` and a moon hangs half a metre from it.

.. example:: tf_broadcaster

Fifty times per second the step tells where the planet is; where the moon is with respect to
the planet never changes, and is told once, as a static transform.

Asking where a frame is
=======================

.. example:: tf_listener

The component keeps **its own picture of the frames**, taken in when each cycle begins and
still during the step: no daemon and no other process take part in a lookup. And **a lookup
never waits**: the transform is there, or the step is told why not, and asks again in its
next cycle. ``at`` asks for an instant, ``latest`` for the latest there is, and
``at_through`` goes through a frame that does not move: "where is now what I saw then".

"Right now" is always a little ahead of the last transform that was told. Asked a little
ahead — up to 50 ms, or one and a half times the usual interval between transforms when
they come more slowly — the answer goes on at the speed the frames had, and **says that it
is a guess** (``extrapolated``). A control loop asking for "now" gets an answer it can use,
and knows what it is. The 50 ms can be changed, or turned off
(``set_future_extrapolation``). Transforms are kept for ten seconds.

.. code-block:: console

   $ ros2 run crom_examples tf_broadcaster
   $ ros2 run crom_examples tf_listener
   $ ros2 run tf2_ros tf2_echo world moon      # ROS 2 sees the same frames

Transforms told by ROS 2 nodes reach CROM components too, ``/tf_static`` included, even for
a component that starts after it was told: the daemon asks the publishers outside that keep
their messages, as a ROS 2 subscriber does.

**What you learned:** broadcasting and static transforms; a picture of the frames per cycle;
lookups that never wait and say when they extrapolate; TF shared with ROS 2.

.. container:: crom-dark-nav

   :doc:`← Before <ch09_actions>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch11_time>`
