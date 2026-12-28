:nosearch:

Deploy CROM components to a robot
#################################

Put the first component on a robot as a managed process. The release
contains the runtime environment, the workspace and the service
configuration. You can validate the description and generate the release
files before you connect to the target.

Prepare a first release
=======================

Use a test Linux robot with systemd, SSH, rsync and bash. On the machine
building the release, use Pixi, SSH, rsync and curl. Keep the sources of
CROM and your ``crom_first`` package in the workspace so the release builds
the component you tried locally.

.. code-block:: console

   $ crom deploy init --robot custom --name crom_demo --ssh robot@robot.local --distro rolling

Replace the SSH address with your target. The command creates ``pixi.toml``
and ``crom.system.yaml``. Select the ROS distribution that your workspace
builds against. A minimal system file for the component is below.

.. code-block:: yaml

   system: crom_demo
   environment: robot
   machines:
     robot:
       ssh: robot@robot.local
       platform: linux-64
       root: ~/crom-demo
       processes:
         router:
           run: ros2 run rmw_zenoh_cpp rmw_zenohd
           describe: no
         present:
           run: ros2 run crom_first present
           after: router

Change the platform to ``linux-aarch64`` if the target uses ARM64. The
router uses an ordinary command so ``describe: no`` skips interrogation
of that process. The CROM component describes its own interfaces and
schedule. ``after`` expresses the start ordering.

From the workspace root, lock the environment, validate the configuration
and generate the release files locally.

.. code-block:: console

   $ pixi lock
   $ crom deploy check
   $ crom deploy --dry-run

On a target you administer, check the host, install the release and inspect
the component's log.

.. code-block:: console

   $ crom doctor
   $ crom deploy
   $ crom deploy status
   $ crom deploy logs present -n 10

``crom check`` and the execution contract are covered in :doc:`systems`.
Use the :ref:`system API reference <api-system>` or the
:doc:`Manager <manager>` when connecting a tool to a deployed domain.

Going deeper into releases and deployment
=========================================

.. crom-section:: /_external/CROM/docs/deploy.md
   :until-section: ## The description: `crom.system.yaml`
   :start-after: # Deploying to a robot: `crom deploy`

.. crom-section:: /_external/CROM/docs/deploy.md
   :from-section: ## What runs is what was built: signed releases
   :until-section: ## What falls is put back: `restart:`

.. crom-section:: /_external/CROM/docs/deploy.md
   :from-section: ## Built here, or on the robot: `build_on`
   :until-section: ## A secured network: `security: on`

Network access
--------------

Set ``security: on`` to have Deploy provision certificates and configure
mutual TLS. :doc:`security` shows how to verify the secured ROS 2 graph
and apply per-machine permissions.

.. crom-section:: /_external/CROM/docs/deploy.md
   :from-section: ## Is the robot ready? `crom doctor`
   :until-section: ### Hardware that speaks only DDS: `crom_dds_bridge`

.. crom-section:: /_external/CROM/docs/deploy.md
   :from-section: ## Trying it without a robot

.. crom-section:: /_external/CROM/docs/deploy.md
   :from-section: ## Commands

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom sbom`

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom shell`, `crom run`, `crom env`
