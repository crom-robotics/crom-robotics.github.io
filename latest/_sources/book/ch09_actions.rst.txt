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
server chooses.

A client
========

.. example:: fibonacci_action_client

``ask`` sends the goal, hands every piece of news to what you give it, and returns the
result. Inside a step, where nothing may wait, a client ``send``\ s the goal and looks later
at ``feedback()`` and ``result()``, as the second half of this client does.

.. code-block:: console

   $ ros2 run crom_examples fibonacci_action_server
   $ ros2 run crom_examples fibonacci_action_client 10
   $ ros2 run crom_examples fibonacci_action_client 30 3     # stop after 3 news

An action is what it is in ROS 2 — three services and two topics, with the same messages —
so ``ros2 action send_goal /fibonacci example_interfaces/action/Fibonacci "{order: 5}"``
drives the CROM server, and the CROM client asks a ROS 2 server.

**What you learned:** action servers that work a bit per step; clients that ask in one call
or look in each cycle; actions shared with ROS 2.
