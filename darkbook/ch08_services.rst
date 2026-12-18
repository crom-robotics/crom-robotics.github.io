:nosearch:

8. Services: answering in the step
##################################

A **service** is a request with its answer. In CROM there are no callbacks for them either:
a server **looks at the requests that arrived in its step and answers them**, so *when* a
request is served is decided by the schedule of the server, not by its clients.

A server
========

The ROS 2 demo service, ``example_interfaces/srv/AddTwoInts``, served a hundred times per
second:

.. example:: add_two_ints_server

``serve`` takes what answers one request, and answers every request that arrived — once,
in order. A client gets its own answers, and an answer is not lost because the server that
gave it has left.

A client
========

.. example:: add_two_ints_client

``ask`` is one call: it waits for the server if it is not there yet, sends the request and
returns the answer, or says what was missing. Nothing to spin, no futures. It takes how long
to wait (ten seconds here; five if nothing is said).

.. code-block:: console

   $ ros2 run crom_examples add_two_ints_server
   $ ros2 run crom_examples add_two_ints_client 20 22
   Result of add_two_ints: 42

They mix with ROS 2 in both directions: ``ros2 service call /add_two_ints
example_interfaces/srv/AddTwoInts "{a: 2, b: 3}"`` asks the CROM server, and the CROM client
is answered by ``ros2 run demo_nodes_cpp add_two_ints_server``. That goes through
``cromd``; between components of one machine, requests and answers travel in shared memory,
without it. A server on the same machine is always preferred.

A service is remapped like a topic, and moves as one piece: ``--ros-args -r
add_two_ints:=/robot/add_two_ints`` when the program starts, or ``crom remap`` while it runs.

A step never waits
==================

``ask`` waits, and a step must not: it has a pace to keep, and a slow server must not take it
away. So **inside a step** ``ask`` is refused — by CROM, not by convention — with an error
that says what to use instead: in a step a client sends the request with ``call`` in one
cycle and looks at ``answer()`` in the ones that follow, like it reads any input.
``server_ready`` tells it whether somebody serves: a request made while nobody does is
asked to nobody. ``ask`` is for what has no cycle: a tool, a script, the start of a program.

**What you learned:** servers answer in their step; ``ask`` for programs without cycles;
``call`` and ``answer`` inside a step; services shared with ROS 2, and remapped as one piece.

.. container:: crom-dark-nav

   :doc:`← Before <ch07_parameters>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch09_actions>`
