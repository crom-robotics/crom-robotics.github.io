:nosearch:

Secure a CROM and ROS 2 network
################################

Use ``crom security`` to protect the connection from ``cromd`` and ROS 2
nodes to the Zenoh router. CROM generates and loads the credentials and
configurations for mutual TLS. The CROM component keeps the same topic
and schedule. Try the secured network with the talker from
:doc:`ch02_topics` and the standard ROS 2 listener from :doc:`subscribing`.

.. include:: /_includes/security-local.inc

Connect a CROM talker to a ROS 2 listener
=========================================

In another terminal, source the workspace and set ``ROS_DOMAIN_ID`` and
``CROM_SECURITY_DIR`` as above. Start the CROM talker. When it starts
``cromd`` in a fresh shell, the daemon finds the session file in the
enabled security directory automatically.

.. code-block:: console

   $ ros2 run crom_examples talker_cpp

In a ROS 2 terminal configured above, run the listener from
``demo_nodes_cpp``.

.. code-block:: console

   $ ros2 run demo_nodes_cpp listener

The ROS 2 listener prints the messages from CROM. In a further terminal
with the same settings, run ``ros2 node list`` and ``crom security``.
The node list includes both endpoints and the security status reports
whether ``cromd`` reaches the router with security enabled.

Going deeper into network security
==================================

.. _dark-security-deploy:

.. include:: /_includes/security-operation.inc
   :end-before: .. security-access

.. _dark-security-access:

.. include:: /_includes/security-operation.inc
   :start-after: .. security-access
   :end-before: .. security-commands

.. _dark-security-commands:

.. include:: /_includes/security-operation.inc
   :start-after: .. security-commands

For the release workflow with CROM components, see :doc:`ch16_deploying`.
