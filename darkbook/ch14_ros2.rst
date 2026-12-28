:nosearch:

Combine CROM components and ROS 2 nodes
#######################################

A system can run CROM components and ROS 2 nodes in the same graph.
Choose the execution model of each part. For example, a CROM controller
can read a command from a ROS 2 teleoperation node while RViz observes
the robot's transforms. The public topic names and ROS interface
definitions carry across the boundary.

Inspect a mixed graph
=====================

Start the CROM talker and the ROS 2 listener from :doc:`subscribing`.
Use ``ros2 node info /talker`` to inspect the component through the ROS
graph, then use ``crom ps`` to inspect its schedule. The graph supplies
endpoints for both implementations. The CROM timing information comes
from the components whose steps CROM runs.

.. code-block:: console

   $ ros2 node info /talker
   $ crom graph
   $ crom ps

Services, actions and managed lifecycle requests use the ROS 2
interfaces explained in :doc:`ch08_services`, :doc:`ch09_actions` and
:doc:`ch06_life_cycle`. Use :ref:`topic types and ports <api-topics>` and
the :ref:`graph inspection API <api-system>` when building a client or tool.

Going deeper into the boundary with ROS 2
=========================================

Where the data goes
-------------------

.. list-table::
   :header-rows: 1

   * - Route
     - Path
   * - Two CROM components in the same user and domain on one machine
     - CROM shared memory. The daemon keeps discovery and external transport.
   * - CROM and a ROS 2 node using ``rmw_zenoh_cpp``
     - ``cromd`` and the Zenoh router. Data and endpoint discovery cross the
       bridge through standard ROS interface types.
   * - ROS 2 nodes using a DDS-only RMW
     - Deploy the topic bridge when DDS devices must exchange topics with CROM.

CROM applies local freshness, storage and timing contracts where it runs the
component. Evaluate the age and integrity of remote data on arrival for your
application's own requirements. The :doc:`guarantees and conditions
<../critical/guarantees>` describe the scope.

Keep names consistent
---------------------

Use the same namespace and remapping arguments when composing the graph.
For example, this puts the relative name ``chatter`` under ``/robot1``.
The parameter node name should follow the component's namespace.

.. code-block:: console

   $ ros2 run crom_examples talker_cpp --ros-args -r chatter:=/robot1/chatter
   $ ros2 topic info /robot1/chatter

For live changes to an already connected port, see the remapping commands
in :doc:`subscribing`. For C++ conversions between generated CROM types and
ROS 2 values inside a process, see :ref:`the conversion headers
<dark-ros2-message-conversions>`.

Run both in one process
-----------------------

The :ex:`ros2_with_crom` example keeps an ``rclcpp`` node, its executor and
its publishers. A CROM process activity runs the control step, and the
ROS executor runs outside that control step. The two sides exchange the
latest setpoint and state through the mechanisms in :doc:`sharing`. This
makes it possible to give a control step its own scheduling contract while
reusing the surrounding node.

.. example:: ros2_with_crom

Network visibility comes from the deployment configuration. Topic routing
and recording should be checked on the actual graph used by the robot.
See :doc:`ch16_deploying` for service configuration and :doc:`ch11_time`
for recordings and the domain clock.

DDS topic bridge
----------------

.. crom-section:: /_external/CROM/docs/deploy.md
   :from-section: ### Hardware that speaks only DDS: `crom_dds_bridge`
