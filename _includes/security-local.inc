Start a secured router
======================

Try this on a development machine with OpenSSL and ``rmw_zenoh_cpp`` installed.
Use a ROS domain that is free, such as 42, and leave the default Zenoh port
7447 available for the test router. Source the same workspace in each
terminal. Network security is off by default. This exercise enables it in a
temporary credentials directory.

.. code-block:: console

   $ export ROS_DOMAIN_ID=42
   $ export RMW_IMPLEMENTATION=rmw_zenoh_cpp
   $ export CROM_SECURITY_DIR="$(mktemp -d)"
   $ crom security enable
   $ ZENOH_ROUTER_CONFIG_URI="$CROM_SECURITY_DIR/router.json5" ros2 run rmw_zenoh_cpp rmw_zenohd

``enable`` uses OpenSSL to create a certificate authority and a certificate
for this machine, or reuse the existing ones in that directory. It writes
``router.json5`` for the Zenoh router and ``session.json5`` for clients, with
mutual TLS already configured. Copy the directory path printed by
``crom security enable`` for the other terminals. Keep the router running.

Join from a ROS 2 terminal
==========================

Use the same domain and security directory in every new terminal where
you run a ROS 2 node or the ROS 2 CLI. Replace the example path with the
one printed above.

.. code-block:: console

   $ export ROS_DOMAIN_ID=42
   $ export RMW_IMPLEMENTATION=rmw_zenoh_cpp
   $ export CROM_SECURITY_DIR=/path/from/crom-security-enable
   $ export ZENOH_SESSION_CONFIG_URI="$CROM_SECURITY_DIR/session.json5"

The session file gives the process its credentials and the TLS endpoint.
Every participant on this network needs credentials issued by the same
authority. A fresh ROS domain also lets ``ros2 node list`` start its CLI
daemon with these settings.
