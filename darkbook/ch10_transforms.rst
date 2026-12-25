:nosearch:

10. Where things are: transforms
################################

A robot needs to know where its frames are with respect to each other: the laser on the
base, the base on the map. CROM speaks the **TF** of ROS 2, on its topics (``/tf``,
``/tf_static``), with lookups interpolated as ``tf2`` does.

There are two sides to it. Some components **tell** where a frame is with respect to
another, each one the frames it knows about. Others **ask** where any frame is with
respect to any other, and the answer is put together from what all of them told.

Telling where frames are
========================

A planet goes round the origin of ``world`` and a moon hangs half a metre from it.

.. example:: tf_broadcaster

A broadcaster says two kinds of things:

.. list-table::
   :header-rows: 1
   :widths: 18 41 41

   * -
     - ``send``
     - ``send_static``
   * - For
     - A frame that moves: the planet in ``world``, the base in ``odom``
     - A frame that never moves with respect to its parent: the moon on the planet, the
       laser on the base
   * - Says
     - Parent, child, **the instant** and the transform
     - Parent, child and the transform. It holds at every instant
   * - How often
     - In the step, in every cycle (fifty times per second here)
     - Once
   * - Topic
     - ``/tf``
     - ``/tf_static``, which keeps what was told for whoever arrives later

The instant of a moving transform is ``cycle.now()``, the time of the domain (chapter 11):
with a simulator or a recording the stamps follow that time, with nothing to change in
the broadcaster.

Each frame has one parent, so the frames of a robot make a tree, and a transform between
any two of them is the way up from one to the frame they share and down to the other.

Asking where a frame is
=======================

.. example:: tf_listener

.. code-block:: console

   $ ros2 run crom_examples tf_broadcaster
   $ ros2 run crom_examples tf_listener
   Cycle 2: moon is at (1.12, 1.73, 0.00) in world, turned 2.32 rad (a little ahead of what was told)
   Cycle 3: moon is at (0.65, 1.95, 0.00) in world, turned 2.57 rad (a little ahead of what was told)

Nobody told where the moon is in ``world``. The listener was told ``world`` → ``planet``
fifty times per second and ``planet`` → ``moon`` once, and the answer is the two together.

There are three questions to ask:

.. list-table::
   :header-rows: 1
   :widths: 24 38 38

   * - Lookup
     - What it answers
     - When to use it
   * - ``at(target, source, when)``
     - What takes data in ``source`` to ``target`` **at an instant**, interpolated between
       the two transforms that surround it
     - Almost always. With ``cycle.now()`` for "now"; with the stamp of a message for
       data that says when it was taken (a scan, an image)
   * - ``latest(target, source)``
     - The latest there is: at the latest instant every frame on the way has something
       about
     - When any recent value will do, and its age does not matter. Its stamp says how old
       it is
   * - ``at_through(...)``
     - ``source`` at one instant to ``target`` at another, through a frame that does not
       move meanwhile
     - "Where is **now** what I saw **then**": a point of a scan taken 100 ms ago, in the
       base as it is now, through ``odom``

What comes back says three things: the transform, its stamp, and whether it is a guess
(``extrapolated``, below).

Moving values, as ``tf2`` does
==============================

A transform is used to move data from one frame to another. CROM does it as ``tf2``'s
``doTransform`` and ``tf2_geometry_msgs`` do, on the messages of ``geometry_msgs``: a
point (turned and moved), a vector (only turned), a quaternion, a pose, a transform, a
wrench (force and torque turned) and a pose with its covariance (the covariance turned
too). The expected values are made with ``tf2`` itself, and every language is checked
against them.

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         const auto robot = tf.latest("world", "robot");        // std::optional<StampedTransform>
         const auto goal_in_world = robot->transform * goal;    // a Pose of CROM, moved
         const auto seen = tf.transform(point_stamped, "map");  // by the transform at its header
         const auto v = tf.lookup_velocity("base_link", "odom", cycle.now(), 100ms);

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         robot = tf.latest('world', 'robot')           # a StampedTransform, or None
         goal_in_world = robot.transform * goal        # a Pose, of CROM or of rclpy
         seen = tf.transform(point_stamped, 'map')     # by the transform at its header
         v = tf.lookup_velocity('base_link', 'odom', cycle.now, 0.1)

- ``*`` composes transforms (``a * b`` is *a* after *b*) and moves values, as in ``tf2``'s
  C++ and in PyKDL: ``*`` in Rust, C++ and Python, ``"*"`` in Ada. TypeScript has no
  operators, and its messages do not carry their type: ``mul`` and ``transform(type,
  value)``.
- ``tf.transform(msg, target)`` moves a stamped message (``PointStamped``,
  ``PoseStamped``, ``Vector3Stamped``, ``QuaternionStamped``, ``TransformStamped``,
  ``WrenchStamped``, ``PoseWithCovarianceStamped``) by the transform at the instant of its
  header (zero: the latest), **never waiting**. The copy it gives says ``target`` and the
  instant of the transform used; when the transform is not known it gives nothing, and
  ``why`` says why, as a lookup does.
- ``lookup_velocity`` is ``tf2``'s ``lookupVelocity``, with its window and its full form
  (reference frame, point and its frame). It gives what ``tf2`` documents, the velocity of
  the point in the reference frame.

The arithmetic lives once, in the core; the languages only carry the numbers.

A picture of the frames per cycle
=================================

The component keeps **its own picture of the frames**, fed from ``/tf`` and ``/tf_static``.
No daemon and no other process take part in a lookup: it is arithmetic on what the
component already has.

That picture follows the rule of the inputs (chapter 3). It takes in what arrived when
each cycle begins, and holds still during the step. Two lookups in one step agree with
each other, and a step that asks twice for the same transform gets the same answer. A
program with a loop of its own (chapter 2) calls ``update()`` where it wants the picture
brought up to date. Nobody passes the buffer to ``run``: the cycles of the component keep
its buffers up to date when they begin.

**With several activities**, each cycle still sees a picture of its own. ``tf()`` is the
buffer of every cycle of the component; ``tf("rt")`` is one of the activity ``rt`` alone.
A buffer read by two activities gives each a **view**: what the frames were when *that*
cycle began, whatever the other activity takes in meanwhile. Nothing is copied for it:
what an open view still sees is kept until the view ends.

Transforms are kept for ten seconds, as in ``tf2`` (``set_cache`` changes it). When the
time of the domain is reset (chapter 11), the transforms of the old time are forgotten.

A lookup never waits
====================

In ``tf2`` a lookup can take a timeout: wait up to so long for the transform to arrive.
That suits code with nothing else to do meanwhile. It does not suit a step, for the
reason of chapter 8: a step has a pace to keep, and waiting for somebody else's
transform would take it away.

So in CROM **a lookup never waits**. The transform is there, or the step is told why not:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Why not
     - What it means
   * - The frame does not exist
     - Nothing was ever said about it: nobody tells it yet, or its name is wrong
   * - The frames are not connected
     - Both are known, but they are not part of one tree: a transform in between is
       missing (no localization yet, so no ``map`` → ``odom``)
   * - It would be a guess
     - The instant asked for is outside what is known of a frame: too far ahead of its
       latest transform, or before the oldest one kept. The answer names the frame and
       says from when to when it is known

.. code-block:: console

   $ ros2 run crom_examples tf_listener world nowhere
   Cycle 3: not known yet: frame 'nowhere' does not exist

A missing transform is not an exception, because at the start of every robot it is the
normal case. In Rust the lookup returns the reason as its error; in C++ and Python it
returns nothing, and ``why`` says the reason; the same in Ada (``Known``, ``Why``) and in
TypeScript.

**What to do instead of waiting.** The step has its next cycle:

- **Ask again in the next cycle.** It is what the listener does. A step at 50 Hz that
  asks in every cycle waits, in effect, with a resolution of 20 ms, and goes on doing
  everything else meanwhile.
- **Ask for the instant of the data, not for now.** A scan stamped 30 ms ago asks for a
  transform of 30 ms ago, which is between two transforms already told: an exact answer,
  with no guess.
- **Take the latest** (``latest``) when an old value is better than none, and look at its
  stamp.
- **Do without.** A controller with no transform brakes. Say so in the step, instead of
  hoping that the transform arrives in time.

A little ahead: extrapolation
=============================

"Right now" is always a little ahead of the last transform that was told. A broadcaster at
50 Hz told its last transform up to 20 ms ago, and what it told took some time to arrive.
Asked strictly, a lookup for "now" would fail in almost every cycle, and a control loop
asks for "now" in every cycle.

So a lookup a little ahead of the latest transform is answered by **going on at the speed
the frames had**, and the answer **says that it is a guess** (``extrapolated``):

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - How far ahead
     - 50 ms; or one and a half times the usual interval between the transforms of the
       slowest frame on the way, when that is further (75 ms for a frame told at 20 Hz)
   * - With what speed
     - The one the frames had over the last 50 ms that were told
   * - Further ahead than that
     - Not answered: "it would be a guess", as in ``tf2``
   * - Into the past
     - Never a guess. Between two transforms it is interpolated; before the oldest one
       kept, it is not answered

The limits are there because a guess gets worse with every millisecond: 50 ms at the
speed of a moment ago is a small error for a robot, and half a second is not. One more
case is never guessed: a frame that **another writer** starts telling (one localizer after
another) has jumped, not moved. No speed is taken across the two, and the latest transform
is held until the new writer has told a stretch of its own.

A control loop asking for "now" gets an answer it can use, and knows what it is. Code that
needs what was really told (building a map, measuring an error) looks at ``extrapolated``,
or asks for the instant of its data. The 50 ms can be changed
(``set_future_extrapolation``), and zero turns the guessing off: a lookup ahead of what is
known is then not answered. ``set_extrapolation_window`` is the stretch of the past the
speed is measured over.

Shared with ROS 2
=================

.. code-block:: console

   $ ros2 run tf2_ros tf2_echo world moon      # ROS 2 sees the same frames
   $ ros2 run tf2_ros static_transform_publisher --x 10 --frame-id galaxy --child-frame-id world
   $ ros2 run crom_examples tf_listener galaxy moon

The transforms are the messages of ROS 2 (``tf2_msgs/msg/TFMessage``) on the topics of
ROS 2, so with ``cromd`` and the Zenoh router running (chapter 1) each side uses the
frames of the other. The last command composes a transform told once by a ROS 2 node,
before the listener existed, with the ones the CROM broadcaster tells fifty times per
second.

That works for ``/tf_static`` even for a component that starts after it was told: the
daemon asks the publishers outside that keep their messages, as a ROS 2 subscriber does.
A ``/tf_static`` told once by ``robot_state_publisher`` reaches a component that starts
later.

Between components of one machine nothing of this is needed: the transforms travel in
shared memory like any other topic.

**What you learned:** telling transforms that move and static ones; ``at``, ``latest`` and
``at_through``; values of ``geometry_msgs`` moved as ``tf2`` does, ``*`` and
``lookup_velocity``; a picture of the frames per cycle, also per activity; lookups that never wait, the three
reasons they give, and what to do instead of waiting; extrapolation a little ahead, its
limits, and how it is said; TF shared with ROS 2.

.. container:: crom-dark-nav

   :doc:`← Before <ch09_actions>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch11_time>`
