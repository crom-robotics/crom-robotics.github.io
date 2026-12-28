Secure a ROS 2 network
######################

Use ``crom security`` to secure the Zenoh network used by ROS 2 nodes and
CROM components. CROM prepares the certificates and configuration for
mutual TLS. Your existing ROS 2 talker and listener can use the generated
files as they are. In a deployment, ``security: on`` also provisions
credentials and configures the services on the target.

.. include:: /_includes/security-local.inc

Run the talker and listener
===========================

Use the standard ``demo_nodes_cpp`` package. Set the ROS 2 terminal environment
above in two terminals. Run the talker in the first and the listener in the
second.

.. code-block:: console

   $ ros2 run demo_nodes_cpp talker

.. code-block:: console

   $ ros2 run demo_nodes_cpp listener

The listener prints the talker's greetings. With the same settings, use
``ros2 node list`` to see both nodes and ``crom security`` to check the
certificates and the shell configuration. In this ROS 2-only exercise,
``cromd: not running`` is expected.

Going deeper into network security
==================================

.. _book-security-deploy:

.. include:: /_includes/security-operation.inc
   :end-before: .. security-access

.. _book-security-access:

.. include:: /_includes/security-operation.inc
   :start-after: .. security-access
   :end-before: .. security-commands

.. _book-security-commands:

.. include:: /_includes/security-operation.inc
   :start-after: .. security-commands

For the release workflow and command options, see :doc:`deploying`.
