Services and actions
####################

Use a service for one request and one reply. Use an action for work that reports
progress, can be cancelled and may finish on a later step.

Once the :ref:`ROS 2 graph is connected <ros2-graph-setup>`, ROS 2 and CROM
clients can call each other's service and action servers. They use the same
interface definitions, so standard ROS 2 clients can use a CROM server directly.

ROS 2 asynchronous clients let the executor process replies while the application
does other work. Use CROM when the reply or goal must be processed by the same
scheduled step that owns the application's state. For example, a control step can
send a request, keep running its scheduled work and consume the reply on a later
cycle. This avoids blocking the loop or updating its state from a separate reply
callback. Choose a request-triggered activity when a server should run as soon
as a request makes it eligible. `ROS 2 callback group guide <https://github.com/ros2/ros2_documentation/blob/rolling/source/How-To-Guides/Using-callback-groups.rst>`__.

A service in one step
=====================

The server wakes on a request and answers it from its step. The example uses the ROS
interface ``example_interfaces/srv/AddTwoInts``. The response function is named, so
the activity can hand it to the server directly. ROS 2 discovers this CROM
service as ``/add_two_ints``. Use a standard ROS 2 service client or call it
with ``ros2 service call``.

.. code-block:: cpp

   using crom::example_interfaces::srv::AddTwoInts;

   class Adder : public crom::Component
   {
   public:
     Adder() : crom::Component("adder")
     {
       server_ = serve<AddTwoInts>("/add_two_ints");
       schedule(crom::on_request(server_));
     }

     void step(crom::Cycle &) override { server_.serve(answer); }

   private:
     static AddTwoInts::Response answer(const AddTwoInts::Request & request)
     {
       AddTwoInts::Response response;
       response.sum = static_cast<std::int64_t>(
         static_cast<std::uint64_t>(request.a) + static_cast<std::uint64_t>(request.b));
       return response;
     }

     crom::Server<AddTwoInts> server_;
   };

Run the component with ``crom::run(adder)``. To try the packaged server, open two
terminals:

.. code-block:: console

   $ ros2 run crom_examples add_two_ints_server_cpp
   $ ros2 service list -t
   $ ros2 service call /add_two_ints example_interfaces/srv/AddTwoInts "{a: 2, b: 3}"

An action over several steps
============================

In :ex:`fibonacci_action_server_cpp`, the server is a component class with a periodic
step. Each step reads the current goal and handles a little work. It reports feedback,
ends with a result or acknowledges cancellation. A standard ROS 2 action client
can send goals, receive feedback and results, and request cancellation. Use
``ros2 action list`` to discover the server and ``ros2 action send_goal`` to try it.

.. code-block:: cpp

   void step(crom::Cycle &) override
   {
     if (const auto * goal = fibonacci_.goal()) {
       if (fibonacci_.started()) {
         start_sequence(*goal);
       }
       advance_or_finish();
     }
   }

Here ``start_sequence`` and ``advance_or_finish`` are application methods. In the
complete example you can see how the server advances the sequence, checks for a stop
request and reports the result.

.. code-block:: console

   $ ros2 run crom_examples fibonacci_action_server_cpp
   $ ros2 action list -t
   $ ros2 action send_goal /fibonacci example_interfaces/action/Fibonacci "{order: 8}" --feedback

:ref:`Service and action symbols <api-calls>`

Going deeper into services and actions
======================================

Services
--------

A server that only serves: a component whose one way of executing is "each time it is
asked". It declares that with ``schedule(crom::on_request(service_))`` (``on_request=`` in
Python), and its step answers.

.. example:: add_two_ints_server

A request makes the step eligible to run. ``serve`` handles the available
requests in order. Requests sent before the server exists do not receive
an answer. A step on requests runs on each request as it comes, also when it is a stage
of a chain with a slow clock; ``at_most`` limits how often (:doc:`ch12_sequences`).

A server can also be part of a component with a clock: ``schedule(crom::hz(100.0))``, with
``serve`` in the step, which answers what arrived since the step before. **When** each
request is served depends on the schedule. At 100 Hz, releases are 10 ms
apart. Response latency also includes scheduling delay and the time to
serve queued requests. A program
without cycles can also sleep until it is asked with ``wait``, which is refused inside a
step, like every call that waits.

**Each client gets its own answers.** The server answers each client on a topic of that
client alone, so one client's answers cannot overwrite another client's
answer history. They still share the server's execution time. A client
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
     - An absent result means no answer is available. The binding can still report
       call, decoding or transport errors. For loss reporting and multiple requests,
       use ``take()`` with the request identifiers.
   * - Where to use it
     - What has no cycle: a tool, a script, the start of a program
     - Inside a step

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         // In a step, which must not wait: ask in one cycle, look in the ones that follow.
         service.call(AddTwoInts::Request{2, 3});
         if (auto response = service.answer()) { /* the answer to the last request, once */ }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         # In a step, which must not wait: ask in one cycle, look in the ones that follow.
         service.call(AddTwoInts.Request(a=2, b=3))
         response = service.answer()         # the answer to the last request, once; None until then

Inside a step, ``ask`` raises ``WouldBlock`` before sending. Keep the
request and the response in separate cycles so the server's response time
does not block the step.

With ``call`` and ``answer`` the time limit is yours, in the terms of the step: the step
knows in which cycle it asked, and decides how many cycles it is worth waiting before it
does something else. ``server_ready()`` tells whether somebody serves. It is worth
looking before ``call``: a request made while nobody serves is asked to nobody.

Actions
-------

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

Service and action command options
==================================

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom service list`, `crom action list`
