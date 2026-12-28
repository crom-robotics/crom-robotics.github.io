Deploy ROS 2 nodes to a robot
#############################

``crom deploy`` runs the commands in your workspace as services on the robot.
Those commands can be ROS 2 nodes or launch files you already use. In this
example the robot runs the standard ROS 2 talker and listener on a Zenoh graph.

.. code-block:: console

   $ mkdir -p ros2_demo/src
   $ cd ros2_demo
   $ crom deploy init --robot custom --name ros2_demo --ssh robot@robot.local --distro rolling

Use the SSH address of your robot in place of ``robot@robot.local``. The
command creates ``pixi.toml`` and ``crom.system.yaml``. Add
``ros-rolling-demo-nodes-cpp = "*"`` under ``[dependencies]`` in
``pixi.toml`` and use this system file:

.. code-block:: yaml

   system: ros2_demo
   environment: robot
   machines:
     robot:
       ssh: robot@robot.local
       platform: linux-64
       root: ~/crom-ros2-demo
       processes:
         router:
           run: ros2 run rmw_zenoh_cpp rmw_zenohd
           describe: no
         talker:
           run: ros2 run demo_nodes_cpp talker
           after: router
           describe: no
         listener:
           run: ros2 run demo_nodes_cpp listener
           after: router
           describe: no

``run`` is the command systemd starts through the release environment.
``after`` orders the service starts. ``describe: no`` tells the deployment
check that these processes do not expose CROM execution contracts. The
example uses an x86-64 Linux target. For an ARM64 Linux target, set
``platform: linux-aarch64``.

Lock the environment, validate the configuration and generate the release
files locally. Then check the target over SSH and install the release.

.. code-block:: console

   $ pixi lock
   $ crom deploy check
   $ crom deploy --dry-run
   $ crom doctor
   $ crom deploy
   $ crom deploy status
   $ crom deploy logs listener -n 10

The listener's log shows what it heard from the talker. Use the same
configuration for your own nodes by changing the package or ``ros2 launch``
command and including its dependencies or source packages. Later,
:doc:`ch14_system` explains how the check uses contracts when your system
also has CROM components.

Going deeper into deployment
============================

.. crom-section:: /_external/CROM/docs/deploy.md
   :until-section: ## The description: `crom.system.yaml`
   :start-after: # Deploying to a robot: `crom deploy`

.. crom-section:: /_external/CROM/docs/deploy.md
   :from-section: ## What runs is what was built: signed releases
   :until-section: ## What falls is put back: `restart:`

.. crom-section:: /_external/CROM/docs/deploy.md
   :from-section: ## Built here, or on the robot: `build_on`
   :until-section: ## A secured network: `security: on`

.. _network-access:
.. _a-secured-network-security-on:
.. _who-may-do-what-access:
.. _crom-security:

Network access
--------------

Set ``security: on`` to have Deploy provision certificates and configure
mutual TLS. See :doc:`security` for ``crom security``, how to join a secured
system, and how to set per-machine permissions.

Target checks and profiles
--------------------------

.. crom-section:: /_external/CROM/docs/deploy.md
   :from-section: ## Is the robot ready? `crom doctor`
   :until-section: ### Hardware that speaks only DDS: `crom_dds_bridge`

.. crom-section:: /_external/CROM/docs/deploy.md
   :from-section: ## Trying it without a robot

.. crom-section:: /_external/CROM/docs/deploy.md
   :from-section: ## Commands

.. _deployment-command-options:

Deployment command options
==========================

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom sbom`

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom doctor` and `crom deploy`

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom shell`, `crom run`, `crom env`
   :until-section: ## `crom generate cpp`, `crom generate rust`, `crom generate ada`, `crom generate ts`
