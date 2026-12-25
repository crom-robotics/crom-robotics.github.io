:nosearch:

8. Services: answering in the step
##################################

A **service** is a request with its answer. In CROM there are no callbacks for them either:
a server **looks at the requests that arrived and answers them** when it decides to: in a
loop of its own that sleeps until it is asked, or in the step of a component, where the
schedule of the server, not its clients, says when a request is served.

A server
========

The ROS 2 demo service, ``example_interfaces/srv/AddTwoInts``:

.. example:: add_two_ints_server

The server says in its constructor how it runs: ``schedule(on_request(service))``, a step
with no clock that runs as soon as a request arrives (chapter 5). In its step ``serve``
takes what answers one request and answers every request that has arrived, once and in
order. No rate to choose: the answer goes out as soon as the request is there. (A program
with a loop of its own does the same with ``wait``, which sleeps until a request arrives or
the time given passes, and ``serve``: the TypeScript tab.)

**Answering in the step.** A component with cycles answers in its step instead: ``serve``
there answers what arrived since the step before (``wait`` is refused in a step: a step
never waits). With a callback, a request is served when it arrives, in the middle of
whatever the node was doing, as many times per second as its clients ask. In a step, the
requests wait, and the step takes them when its turn comes. Three things follow:

- The server has a **pace**. A hundred clients asking at once do not make it run more
  often: they make one step answer a hundred requests. How much of the processor the
  service takes is said by the schedule of the component, with its deadline and its
  budget, like any other work (chapter 3).
- The answer is computed **with the rest of the step**, on the same picture of the
  inputs. A service that reads the state of the component needs no lock: nothing else of
  the component runs meanwhile.
- A client waits **about one period** of the server at most, plus the answer itself: a
  server at 100 Hz answers within some 10 ms. That is the price, and it is known
  beforehand.

**What is guaranteed.** Every request is served once, in order, also when several arrive
between two looks. Every client gets its own answers and only those: the server answers
each client on a topic of that client alone (``<service>/_crom_reply/<client>``, opened
when the server first sees the client), so another client's traffic can never overwrite
its answers. A server does not do what was asked before it started. An answer is not lost
because the server that gave it has left.

A server that cannot answer in the same step (it has to wait for a device, or for another
component) takes the requests one at a time instead: ``take`` gives the next request with
its **ticket**, and ``reply`` answers it in a later cycle, with that ticket.

A client
========

.. example:: add_two_ints_client

``ask`` is one call: it waits for the server if it is not there yet, sends the request and
returns the answer, or says what was missing. Nothing to spin, no futures. It takes how long
to wait in all (ten seconds here); five if nothing is said, a value of the core
(``crom::SERVICE_TIMEOUT``) that every language takes. In Rust, which has no default
arguments, that is ``ask(&request)``, and ``ask_within(&request, time)`` gives another.

.. code-block:: console

   $ ros2 run crom_examples add_two_ints_server
   $ ros2 run crom_examples add_two_ints_client 20 22
   Result of add_two_ints: 42
   $ crom service list -t
   /add_two_ints [example_interfaces/srv/AddTwoInts]

It does not matter which of the two starts first: ``ask`` waits for the server. If the time
runs out, the error is of one kind (``Unanswered``) and its text says which part was
missing: nobody serves the service, or a server was there and did not answer in time.

A step never waits
==================

``ask`` waits, and a step must not: it has a pace to keep, and a slow server must not take
it away. A control loop at 100 Hz that waits half a second for an answer has skipped fifty
cycles, and the robot went on without control meanwhile.

So **inside a step** ``ask`` is refused, by CROM and not by convention. The call returns at
once with an error (``WouldBlock``) that says what to use instead, and nothing is sent.
The same holds for every call that waits for somebody else. A mistake that would only show
as a late cycle under load, some day, shows the first time the code runs.

In a step a client does what it does with any input: it sends the request in one cycle
(``call``) and looks at the answer in the ones that follow (``answer()``).

.. tab-set::
   :sync-group: language

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         // In a step, which must not wait: ask in one cycle, look in the ones that follow.
         service.call(&request)?;
         if let Some(response) = service.answer()? { /* the answer to the last request, once */ }

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         // In a step, which must not wait: ask in one cycle, look in the ones that follow.
         service.call(request);
         if (auto response = service.answer()) { /* the answer to the last request, once */ }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         def step(cycle):
             if cycle.number == 1:
                 service.call(AddTwoInts.Request(a=2, b=3))   # ask, and go on
             response = service.answer()                      # None until the answer is there
             if response is not None:
                 ...

``answer()`` gives the answer to the **last** request sent, once, when it has arrived;
until then, and afterwards, it gives nothing. Answers to older requests are dropped: a step
that asks again does not want the answer to what it asked before.

``ask``, or ``call`` and ``answer``?
====================================

.. list-table::
   :header-rows: 1
   :widths: 22 39 39

   * -
     - ``ask``
     - ``call`` and ``answer()``
   * - What it does
     - Waits for the server, sends, waits for the answer, returns it
     - ``call`` sends and returns at once; ``answer()`` looks, and never waits
   * - Where
     - Where nothing has a pace to keep: a tool, a script, the start of a program before
       its cycles
     - In a step. It works anywhere
   * - Inside a step
     - Refused (``WouldBlock``)
     - What a step uses
   * - If nobody serves
     - It waits for a server, up to its timeout
     - The request is asked to nobody: look at ``server_ready`` first
   * - How long to wait
     - Its timeout, for everything
     - The step decides: it counts cycles, or looks at ``cycle.now()``

Two details of the second column matter.

**server_ready.** ``call`` does not wait for a server, so a request sent while nobody
serves is asked to nobody, and a server that starts later will not do it (a server does
not do what was asked before it started). A step looks at ``server_ready`` and sends its
request in the first cycle in which somebody serves.

**Timeouts are yours.** ``answer()`` never fails because time went by: it gives nothing
until there is an answer. A step that needs the answer within 200 ms remembers when it
asked, and decides what to do when that time has passed: ask again, go on without it, or
stop. That decision belongs to the component, since only it knows what a missing answer
means for the robot.

There is a third way, for a client that keeps several requests in flight: ``call`` returns
the number of the request, and ``take`` gives the answers that arrive, each with the
number of the request it answers, once, in whatever order they come.

Nothing is lost in silence
==========================

A client that calls many times without looking, or faster than its server takes, can lose
something. CROM never lets that be a silent timeout:

- **Answers overwritten.** The topic of a client keeps as many answers as it can have
  requests waiting. A client that made more calls than that without looking loses the
  oldest answers, and its next ``take`` says so: an error ``Lost`` with how many, once,
  and then the answers kept.
- **Requests lost by the server.** A client that calls faster than its server takes loses
  requests in its own request history. Only the server can see that, so the server
  **tells the client which**: one message on the client's topic, in order with the
  answers. The next ``take`` gives ``Lost`` with how many, saying that the requests were
  lost (``requests`` in Rust).
- **Counted.** ``lost()`` of the client counts every call it was told lost, ``lost()`` of
  the server the requests it lost, and ``crom ps`` shows both in its ``LOST`` column.

``ask``, ``call_wait`` and ``answer()`` look for the answer to the newest request, which
only a newer one could overwrite, so they never meet a loss. The error is ``Error::Lost``
in Rust, ``Status::Lost`` in C++, ``Status.LOST`` in Python, ``Lost_Error`` in Ada and
``Status.Lost`` in TypeScript. :ex:`greedy_client` shows both kinds of greed, in every
language:

.. example:: greedy_client

.. code-block:: console

   $ ros2 run crom_examples add_two_ints_server
   $ ros2 run crom_examples greedy_client

Here and outside
================

Where the request travels depends on where the server is, and the client does not have to
know:

.. list-table::
   :header-rows: 1
   :widths: 34 66

   * - The server is
     - The request and the answer travel
   * - A component of the same machine
     - in shared memory, from one process to the other. ``cromd`` takes no part, and it
       works without it
   * - A ROS 2 node, or a component of another machine
     - through ``cromd`` and the Zenoh router (chapter 1)

A server on the same machine is always preferred. Only a client whose service nobody
serves on its machine is answered by whoever serves it outside.

For ROS 2 the service of a component is one more service of the graph:

.. code-block:: console

   $ ros2 service list
   $ ros2 service call /add_two_ints example_interfaces/srv/AddTwoInts "{a: 4, b: 5}"
   $ ros2 run demo_nodes_cpp add_two_ints_client        # asks the CROM server

And the other way round, with the CROM server stopped:

.. code-block:: console

   $ ros2 run demo_nodes_cpp add_two_ints_server
   $ ros2 run crom_examples add_two_ints_client 20 22   # answered by the ROS 2 node

The types are those of ROS 2 (``example_interfaces/srv/AddTwoInts``), with the same
messages on the wire, so neither side knows what the other is written with. What a ROS 2
client asks while a server is being replaced by another waits for the new one instead of
being lost.

``crom service list`` shows the services of the components of this machine and, while
``cromd`` runs, those offered by ROS 2 nodes and other machines.

Remapping
=========

A service is remapped like a topic: ``--ros-args -r add_two_ints:=/robot/add_two_ints``
when the program starts, or ``crom remap`` while it runs.

.. code-block:: console

   $ crom remap /add_two_ints_client /add_two_ints:=/robot/add_two_ints

Under its name a service is several hidden topics, for the requests and for the replies.
It is **one port** all the same, and it moves **as one piece**: all its parts at once, so
it is never half here and half there. The change is made between two cycles, never in the
middle of a step. What was in flight does not follow: a server that moves no longer
answers the requests it took and did not answer, and a client that moves no longer gets
what the old server still owed it.

**What you learned:** servers answer in their step, at their own pace, every request once
and in order; ``ask`` for programs without cycles, refused inside a step; ``call`` and
``answer()`` inside a step, with ``server_ready`` and timeouts of your own; each client
answered on its own topic, and every loss told (``Lost``, ``lost()``); requests in
shared memory on one machine and through the daemon outside; services shared with ROS 2,
and remapped as one piece.

.. container:: crom-dark-nav

   :doc:`← Before <ch07_parameters>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch09_actions>`
