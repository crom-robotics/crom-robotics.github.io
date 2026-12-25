13. Parameters, services, actions and TF without callbacks
##########################################################

In a ROS 2 node everything arrives through callbacks: that of the subscription, of the
server, of the answer, of the goal, of the parameter that changed. In a CROM component
there are none: the step asks when its time comes, and it never waits. That is what lets a
step keep a rate and a deadline even when it talks to slow services.

The rule behind the whole chapter is one: **a step never waits for somebody else.** A
component that runs cycles has a pace to keep, and a server that is slow to answer, a
transform that has not arrived or a user who changes a parameter must not take it away.
So everything here looks like reading an input: the step looks at what there is, does
what it can with it, and looks again in its next cycle.

All of this is seen by the usual tools, and works with any node: ``ros2 param``,
``ros2 service call``, ``ros2 action send_goal``, ``tf2_echo``, RViz.

Parameters
==========

:ex:`cruise` declares three parameters: one with limits, one free and one that is read
only.

.. example:: cruise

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

   $ ros2 run crom_examples cruise --ros-args -p max_speed:=0.5
   $ ros2 run crom_examples cruise --ros-args --params-file \
       $(ros2 pkg prefix crom_examples)/share/crom_examples/params/cruise.params.yaml
   $ ros2 param set /cruise max_speed 1.5
   $ ros2 param set /cruise max_speed 5.0      # refused: out of its range
   $ ros2 param set /cruise wheels 3           # refused: it is read only

.. code-block:: yaml

   cruise:
     ros__parameters:
       max_speed: 0.75        # between 0 and 2 m/s: the component says so
       label: "Strolling"
       wheels: 6

Two things are different from what you would write in a node, and both come from the rule
of this chapter.

**There is no code to check values.** A value that breaks what was declared (another
type, out of range, a change to a read-only parameter) is refused **before it reaches the
component**, at the start or later, and whoever asked is told why. The component never
sees a value it did not ask for, so there is no validation callback to write.

**A change is applied between two cycles.** Inside a step a parameter is one value, from
the first line to the last, whatever is asked meanwhile. It is the picture of the inputs
again (chapter 11): a step that reads ``max_speed`` twice gets the same number twice, and
a limit never changes in the middle of a computation that uses it. ``get()`` gives the
value, and ``updated()`` says whether it changed since the last ``get()``, for the step
that has something to redo when it does (:ex:`cruise` says it on the console).

In a component with several activities (chapter 12) the parameters are served by its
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
(chapter 14) compares what the command line of each process gives with what its
components declare, before anything runs: a value of another type or out of range, a
required parameter nobody gives, a name nobody declares.

Services
========

A server that only serves: a component whose one way of executing is "each time it is
asked". It declares that with ``schedule(crom::on_request(service_))`` (``on_request=`` in
Python), and its step answers.

.. example:: add_two_ints_server

The step sleeps until a request arrives, and ``serve`` answers every request that has
arrived, in order. There is no rate to choose: a request is answered as soon as it comes. A
server does not do what was asked before it started.

A server can also be part of a component with a clock: ``schedule(crom::hz(100.0))``, with
``serve`` in the step, which answers what arrived since the step before. **When** each
request is served is then decided by the schedule, not by the clients: at 100 Hz a request
waits at most 10 ms, and no burst of clients makes the step run more often. A program
without cycles can also sleep until it is asked with ``wait``, which is refused inside a
step, like every call that waits.

**Each client gets its own answers.** The server answers each client on a topic of that
client alone, so a busy client can never push the answer of another out of the way: what
one client does costs nothing to the others. And **nothing is lost in silence**. A client
that asks faster than its server takes loses requests in its own history: the server sees
it, and tells that client which of its requests were lost. A client that asks more times
than it keeps answers, without looking, loses answers. Either way, the client's ``take``
gives the error ``Lost`` once (saying whether it was requests or answers, and how many),
then the answers it kept; ``lost()`` on the client and on the server counts them, and
``crom ps`` shows them in its ``LOST`` column. :ex:`greedy_client` is a client that calls
faster than its server takes, and is told which requests were lost, in every language.

A client:

.. example:: add_two_ints_client

.. code-block:: console

   $ ros2 run crom_examples add_two_ints_server
   $ ros2 run crom_examples add_two_ints_client 2 3
   $ ros2 service call /add_two_ints example_interfaces/srv/AddTwoInts "{a: 2, b: 3}"
   $ ros2 run demo_nodes_cpp add_two_ints_client      # the ROS 2 demo client, on the same server

The service is one more service of ROS 2: nodes call it, and a component calls the
services of nodes. Between components of one machine the requests and the answers travel
in shared memory.

Asking: ``ask``, or ``call`` and ``answer``
-------------------------------------------

A client has two ways to ask, for two kinds of program:

.. list-table::
   :header-rows: 1
   :widths: 20 40 40

   * -
     - ``ask(request)``
     - ``call(request)`` and ``answer()``
   * - What it does
     - Waits for the server if it is not there yet, sends the request and returns the
       answer
     - ``call`` sends and returns at once. ``answer()`` gives the answer to the last
       request, once, or nothing while it has not come
   * - Does it wait
     - Yes, up to a time limit: 5 s if none is given (one value in the core,
       ``crom::SERVICE_TIMEOUT``; in Rust ``ask(&request)`` takes it and
       ``ask_within(&request, time)`` another)
     - Never
   * - When it fails
     - An error that says what was missing: no server, or no answer in time
     - There is nothing to fail: the answer is there or not yet
   * - Where to use it
     - What has no cycle: a tool, a script, the start of a program
     - Inside a step

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         // In a step, which must not wait: ask in one cycle, look in the ones that follow.
         service.call(request);
         if (auto response = service.answer()) { /* the answer to the last request, once */ }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         # In a step, which must not wait: ask in one cycle, look in the ones that follow.
         service.call(AddTwoInts.Request(a=2, b=3))
         response = service.answer()         # the answer to the last request, once; None until then

**Inside a step, ``ask`` is refused**, with an error that says what to use instead
(``WouldBlock``), and nothing is sent. This is enforced by CROM, not left to a
convention, and the reason is the deadline: a step that waited for an answer would take
as long as the server wanted, so its period and its deadline would be in the hands of
another program. It also means there is no way to deadlock by asking from the wrong
place, and nothing to spin while waiting.

With ``call`` and ``answer`` the time limit is yours, in the terms of the step: the step
knows in which cycle it asked, and decides how many cycles it is worth waiting before it
does something else. ``server_ready()`` tells whether somebody serves. It is worth
looking before ``call``: a request made while nobody serves is asked to nobody.

Actions
=======

An action is a goal that takes time, with news while it is pursued and a result at the
end. It is what it is in ROS 2 (three services and two topics, with the same messages),
so the two worlds ask each other.

A server, one goal at a time: the step asks for the goal and works on it.

.. example:: fibonacci_action_server

The step asks for the goal to work on in every cycle. If there is none, it has nothing to
do. If there is one, it moves it one step forward and says how it is going (feedback) or
how it ended: reached, aborted or canceled. It learns in the same step that the goal is a
new one, to start from scratch, and that somebody asked it to stop. The goal is pursued
at the pace the schedule sets (here one number per cycle, five per second), in the thread
of the step: there are no goal handles, no callbacks and no thread per goal. Asking for
the goal is also what attends whoever asks for results or asks to stop, so the step does
it in every cycle.

Two decisions are declared, not programmed:

- **Which goals are taken.** A condition on the goal (here, an order whose numbers fit in
  the message). The others are rejected, and never reach the step.
- **What happens to a goal that arrives while another is pursued** (``when_busy``):

  .. list-table::
     :header-rows: 1
     :widths: 22 78

     * - ``when_busy``
       - The new goal
     * - ``Replace``
       - wins: the step is told to stop the one it has, and the new goal comes next. This
         is what happens if nothing is said
     * - ``Queue``
       - waits its turn
     * - ``Reject``
       - is rejected: whoever asked is told at once

A server that really pursues **several goals at once** has them by name
(``serve_action_goals``): its step takes the goals asked for, accepts or rejects each,
and says how each one it pursues is going and how it ends, all in one loop.

A client: it sends, and looks in the following cycles.

.. example:: fibonacci_action_client

.. code-block:: console

   $ ros2 run crom_examples fibonacci_action_server
   $ ros2 run crom_examples fibonacci_action_client 10
   $ ros2 run crom_examples fibonacci_action_client 30 3      # asks to stop after 3 news
   $ ros2 action send_goal /fibonacci example_interfaces/action/Fibonacci "{order: 8}" --feedback

The client has the same two ways as a service. ``ask`` is one call for a program without
a cycle: it waits for the server, sends the goal, hands each piece of news to a function
and returns how it ended (succeeded, canceled or aborted) with the result. It fails with
an error if nobody serves, the goal is not taken or it does not end in time (60 s if no
time is given: ``crom::ACTION_TIMEOUT``; then it asks the server to stop; in Rust
``ask(&goal, news)`` or ``ask_within(&goal, time, news)``), and it is refused inside a
step. A step **sends** the goal (``send``) and looks in the cycles that
follow at the latest news (``feedback()``) and at whether it ended (``result()``), and
asks the server to stop with ``stop()``. The example does both: the second way when it is
given the number of news after which to stop.

``ros2 action send_goal`` works on the server, and the client asks any action server,
whatever it is written with.

TF
==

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

Not waiting has a consequence that TF users know well. A control loop asks for the
transform "now", and "now" is always a little ahead of the last transform that was told.
With ``tf2`` the usual answers are to wait for the transform or to ask for the latest
one. A step cannot wait, so CROM answers such a query by **going on at the speed the
frames had**, and says that it is a guess (``extrapolated`` in the answer; the listener
prints "a little ahead of what was told"). It does so only a little ahead: 50 ms, or one
and a half times the usual interval between transforms when they come more slowly (75 ms
for a frame told at 20 Hz). The limit can be changed, and the guess turned off. Further
ahead than that the query gives nothing, as in ``tf2``.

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

Remapping
=========

Names are moved as in ROS 2, with the same arguments:

.. code-block:: console

   $ ros2 run crom_examples listener --ros-args -r chatter:=/robot/chatter
   $ ros2 run crom_examples listener --ros-args -r __ns:=/robot1 -r __node:=ears

A rule points every topic, service or action the component calls ``chatter`` somewhere
else, before it connects. Relative, absolute and ``~`` names are resolved as ROS 2
resolves them, and the first rule that matches wins. A rule that cannot be read stops the
program with what is wrong in it: it is never ignored.

A component can also be rewired **while it runs**, from outside and without code for it:

.. code-block:: console

   $ crom remap /fusion
   /fusion (pid 4242)
     in  /scan                                    sensor_msgs/msg/LaserScan
     out /fused                                   sensor_msgs/msg/LaserScan
   $ crom remap /fusion /scan:=/scan_back --when-ready 2
   /fusion: in  /scan → /scan_back (was /scan)
   $ crom remap /fusion --reset

The change is made between two cycles, never in the middle of a step, and the ROS 2 graph
follows. With ``--when-ready`` an input switches only once its new topic has data, so it
is never left without a value. A service or an action moves as one, with all its hidden
topics. Several rules at once are all or nothing.

**What you learned:** that a step never waits for somebody else, and what follows from
it: parameters with a type and limits, checked before they reach the component and
applied between cycles; services where the server answers in its step and the client
asks and looks later (``call``, ``answer``), with ``ask`` for programs without a cycle;
actions with one goal at a time, ``when_busy`` and a client that sends and looks; TF
with no waits inside the step and a short guess ahead; and remapping, at the start and
while it runs.
