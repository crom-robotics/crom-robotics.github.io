:nosearch:

Actions: goals that take time
#############################

An **action** is a goal that takes a while: news while it is pursued, and a result at the
end. The Fibonacci action of the ROS 2 tutorials is one, and so is "go to that point". In
CROM, again, no callbacks and no threads: the server pursues its goal **a bit in each
step**.

A server
========

.. example:: fibonacci_action_server

Five times per second the step does the same four things:

#. It asks for the goal to work on (``goal()``). If there is none, the step has nothing
   to do.
#. If the goal is new (``started``), it starts from scratch.
#. It looks whether it was asked to stop (``stop_requested``).
#. It moves the goal one number forward and says how it is going (``feedback``), or says
   how it ended (``succeed``, ``abort``, ``canceled``).

There is nothing to keep track of: no goal handles, no identifiers, no thread that runs
the goal while callbacks arrive in another. The state of the goal is the plain variables
of the step.

``accept_if`` says which goals the server takes, and rejects the others before they reach
the step (an order of ``-1`` here).

**Call goal() in every step.** It does more than give the goal: it is also what attends
whoever asks for the result or asks to stop. A step that does not call it leaves its
clients without an answer.

Run the server and send a goal from the usual ROS 2 action client. With the
:doc:`ROS 2 graph connected <ch01_getting_ready>` it can see the same server,
receive feedback and obtain the result.

.. code-block:: console

   $ ros2 run crom_examples fibonacci_action_server_cpp
   $ ros2 action send_goal /fibonacci example_interfaces/action/Fibonacci "{order: 4}" --feedback

:ref:`API signatures <api-calls>`

Going deeper into goal management and cancellation
==================================================

The life of a goal
------------------

A goal goes through the same moments in every action. Each one is something the step of
the server does, and something the client sees:

.. list-table::
   :header-rows: 1
   :widths: 18 41 41

   * - Moment
     - In the step of the server
     - What the client sees
   * - Asked for
     - ``accept_if`` decides. A goal it does not take never reaches the step
     - Rejected: ``ask`` ends with an error (``Unanswered``) that says the goal was not
       taken
   * - Accepted
     - ``goal()`` gives it, and ``started`` is true in that step and only in that one
     - The goal is being pursued
   * - News
     - ``feedback(news)``, as often as the step wants
     - ``ask`` hands each piece of news to what it was given; ``feedback()`` gives the
       latest, once
   * - Asked to stop
     - ``stop_requested`` is true. The step decides when and how to stop
     - It asked with ``stop()``. The goal still ends, and its result tells how
   * - Succeeded
     - ``succeed(result)``
     - The result, with the status *succeeded*
   * - Canceled
     - ``canceled(result)``, after being asked to stop
     - The result so far, with the status *canceled*
   * - Aborted
     - ``abort(result)``: the server gave up by itself
     - The result so far, with the status *aborted*

Three things about it:

- **Stopping is asked, not done.** ``stop()`` does not end the goal: it tells the server,
  which learns it in its next step and ends the goal in order (braking, in a robot). The
  client knows the goal ended when it gets the result.
- **Every end has a result.** A canceled or aborted goal says how far it got: the numbers
  computed so far, here.
- **The result waits for a late client.** It is kept ten seconds after the goal ended,
  for whoever asks for it late.

One goal at a time: ``when_busy``
---------------------------------

The usual server pursues one goal. What happens to a goal that arrives while another is
pursued is the choice of the server (``when_busy``):

.. list-table::
   :header-rows: 1
   :widths: 16 44 40

   * -
     - What happens
     - When to use it
   * - ``Replace``
     - The server is told to stop the goal it has (``stop_requested``), and the new one
       comes next. It is the default
     - The latest goal is the one that counts: a navigation goal, a set point
   * - ``Queue``
     - The new goal waits its turn
     - Every goal must be done, in order: pieces to move, one after another
   * - ``Reject``
     - The new goal is told no
     - Whoever asks must know at once that the server is busy

With ``Replace`` the step does not have to tell the two reasons to stop apart: it sees
``stop_requested`` and ends the goal as it would for a client that asked. CROM tells them
apart for it. The client of the goal that was replaced did not ask for anything to stop,
so what it gets is *aborted*, not *canceled*. The step is then given the new goal, with
``started`` true.

Several goals at once
---------------------

A server that really pursues several goals side by side (an arm and a gripper, several
robots) takes them **by name** instead (``serve_action_goals``). Each goal has an
identifier, and the step uses it for everything: it takes the next goal asked for
(``take_goal``) and accepts or rejects it, looks at the goals it pursues (``pursued``),
learns which ones were asked to stop, and tells the news and the end of each.

It is still one step and one thread. The goals advance side by side at the pace of the
schedule of the component, each a bit per cycle, and no lock is needed between them. Use
it only when goals truly overlap: with one goal at a time, the server above has less to
get wrong.

A client
--------

.. example:: fibonacci_action_client

``ask`` waits for the server, sends the goal, hands every piece of news to what you give
it, and returns the result with how it ended (succeeded, canceled or aborted). It takes
how long to wait in all: sixty seconds unless another time is given, a value of the core
(``crom::ACTION_TIMEOUT``; in Rust ``ask(&goal, news)``, and ``ask_within(&goal, time,
news)`` for another). If nobody serves, the goal is not taken, or
it does not end in time, it is an error (``Unanswered``) that says which; out of time, the
server is also asked to stop.

.. code-block:: console

   $ ros2 run crom_examples fibonacci_action_server
   $ ros2 run crom_examples fibonacci_action_client 6
   Sending goal: order 6
   Feedback: 0 1 1
   Feedback: 0 1 1 2
   ...
   Result: 0 1 1 2 3 5 8 13
   $ ros2 run crom_examples fibonacci_action_client 30 3     # stop after 3 news
   $ ros2 run crom_examples fibonacci_action_client -1       # a goal the server does not take

Like the ``ask`` of a service (:doc:`ch08_services`), it is refused inside a step, for the same
reason: a goal takes seconds, and a step that waited for it would lose its pace. There a
client ``send``\ s the goal and looks later at what happened to it, as the second half of
this client does:

.. tab-set::
   :sync-group: language

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         // In a step that must not wait: send, and look in the cycles that follow.
         if ctx.number() == 1 {
             fibonacci.send(&goal)?;
         }
         if let Some(news) = fibonacci.feedback()? { /* the latest news */ }
         if let Some(outcome) = fibonacci.result()? { /* it ended */ }
         // Call fibonacci.stop()? when the application requests cancellation.

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         // In a step, which must not wait: send, and look in the cycles that follow.
         if (cycle.number() == 1) {
           fibonacci.send(goal);
         }
         if (auto news = fibonacci.feedback()) { /* the latest news */ }
         if (auto outcome = fibonacci.result()) { /* it ended */ }
         // Call fibonacci.stop() when the application requests cancellation.

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         # In a step, which must not wait: send, and look in the cycles that follow.
         if cycle.number == 1:
             fibonacci.send(Fibonacci.Goal(order=10))
         news = fibonacci.feedback()          # the latest news, or None
         outcome = fibonacci.result()         # how it ended, or None until it has
         # Call fibonacci.stop() when the application requests cancellation.

.. list-table::
   :header-rows: 1
   :widths: 22 39 39

   * -
     - ``ask``
     - ``send``, ``feedback()``, ``result()``
   * - What it does
     - Everything, in one call that returns when the goal ended
     - ``send`` returns at once; the others look, and never wait
   * - Where
     - A tool, a script, a program with nothing else to do meanwhile
     - In a step: a component that goes on controlling while its goal is pursued
   * - Inside a step
     - Refused (``WouldBlock``)
     - What a step uses
   * - The news
     - Every piece, handed to your code as it comes
     - The latest, once: ``feedback()`` gives nothing until there is something newer
   * - The end
     - The value it returns
     - ``result()`` gives it once, when the goal has ended
   * - Stopping
     - Only by running out of time
     - ``stop()``, whenever the step decides

As with ``call``, ``send`` does not wait for a server: look at ``server_ready`` first. A
goal sent again becomes the one the client follows: ``feedback()`` and ``result()`` speak
of the last one.

What belongs to one client (whether its goal was accepted, and its result) is answered on
that client's own topics, as the answers of a service are (:doc:`ch08_services`): another client's
goals cannot overwrite them. The news of a goal is a topic shared by its clients, with a
history; what a client's reader loses there is counted, as on any topic (:doc:`subscribing`). A
loss of the client's own answers is said by the client as an error of its ``take``.

Shared with ROS 2
-----------------

An action is what it is in ROS 2: three services (to send the goal, to cancel it, to get
its result) and two topics (the news and the status), under ``<name>/_action``, with the
same messages. So nothing has to be translated, and each side asks the other:

.. code-block:: console

   $ ros2 action info /fibonacci
   $ ros2 action send_goal /fibonacci example_interfaces/action/Fibonacci "{order: 4}" --feedback

drive the CROM server, and the CROM client asks a ROS 2 action server (written with
``rclcpp_action`` or ``rclpy``) the same way it asks the CROM one. That goes through
``cromd`` and the Zenoh router (:doc:`ch01_getting_ready`).

The parts of an action are hidden: ``crom service list`` and ``crom topic list`` leave them
out, and ``crom action list`` shows the action as one thing:

.. code-block:: console

   $ crom action list -t
   /fibonacci [example_interfaces/action/Fibonacci]

An action is remapped as one piece too, with ``--ros-args -r`` or ``crom remap``: its three
services and its two topics move at once. A client that is pointed elsewhere while it
follows a goal is told so: the goal ends for it with an error that says the client was
pointed elsewhere before the goal ended.
