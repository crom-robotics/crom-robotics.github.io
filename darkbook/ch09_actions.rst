:nosearch:

9. Actions: goals that take time
################################

An **action** is a goal that takes a while: news while it is pursued, and a result at the
end — the Fibonacci action of the ROS 2 tutorials, for instance. In CROM, again, no
callbacks and no threads: the server pursues its goal **a bit in each step**.

A server
========

.. example:: fibonacci_action_server

Five times per second the step asks for the goal to work on (``goal()``), moves it one
number forward and says how it is going (``feedback``), or how it ended (``succeed``,
``abort``, ``canceled``). It learns in the same step that the client asked it to stop
(``stop_requested``). ``accept_if`` rejects goals that make no sense before they reach the
step. A newer goal can replace the one in progress, wait its turn, or be rejected, as the
server chooses (``when_busy``; it replaces it unless told otherwise, and ``stop_requested``
tells the step). ``goal()`` is also what attends whoever asks for the result or asks to stop:
the step calls it in every cycle.

A server that pursues **several goals at once** takes them by name instead
(``serve_action_goals``): it accepts or rejects each one, and tells the news and the end of
each, all in the same step and without a thread per goal.

A client
========

.. example:: fibonacci_action_client

``ask`` waits for the server, sends the goal, hands every piece of news to what you give
it, and returns the result with how it ended (succeeded, canceled or aborted). Like the
``ask`` of a service, it is refused inside a step. There, where nothing may wait, a client
``send``\ s the goal and looks later at ``feedback()`` and ``result()``, and asks the server
to stop with ``stop()``, as the second half of this client does.

.. code-block:: console

   $ ros2 run crom_examples fibonacci_action_server
   $ ros2 run crom_examples fibonacci_action_client 10
   $ ros2 run crom_examples fibonacci_action_client 30 3     # stop after 3 news

An action is what it is in ROS 2 — three services and two topics, with the same messages —
so ``ros2 action send_goal /fibonacci example_interfaces/action/Fibonacci "{order: 5}"``
drives the CROM server, and the CROM client asks a ROS 2 server. An action is remapped as
one piece too, with ``--ros-args -r`` or ``crom remap``.

**What you learned:** action servers that work a bit per step, on one goal or on several;
clients that ask in one call or look in each cycle; actions shared with ROS 2.

.. container:: crom-dark-nav

   :doc:`← Before <ch08_services>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch10_transforms>`
