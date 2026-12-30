Deploy to a robot
#################

You develop on your computer. ``crom deploy`` puts what you developed on the robot's
computer and runs it there as a service. The service starts when the robot boots, and the
robot goes back to the release before if a new one does not come up. You work from your
computer: you do not log in to the robot to install, build or start anything.

What is deployed
================

You deploy a **workspace**: a directory on your computer that holds everything the robot
must run. Each deploy turns it into a **release** on the robot, and gives it a number:
release 1, release 2, and so on. A release has four parts:

- **The environment.** This is all the software the processes need: ROS 2, the drivers,
  the libraries and the tools. Its exact versions come from the workspace, so the robot
  runs the versions you tested. The robot needs neither ROS 2 nor CROM installed.
- **Your packages.** The ROS 2 packages of the workspace (your nodes, and CROM and EasyNav
  while you take them from source) are built for the robot's processor, on your computer
  by default.
- **Your files.** These are parameters, maps and launch files, sent as they are in the
  workspace.
- **The services.** There is one systemd service for each process the workspace names, and
  one for ``cromd``, the daemon of CROM on the robot. systemd starts them in the order you
  give and starts them again at boot.

Each release is signed on your computer and checked on the robot before anything in it
runs. The robot keeps the last five good releases, so you can go back to any of them.

**Your programs do not need CROM.** A process is any command: ``ros2 run``, ``ros2 launch``,
a script or a binary, written with rclcpp, rclpy or without ROS 2 at all. They get all of
the above, and the rest of this chapter: signed releases, going back, services started at
boot and again when they fail, real-time priority, CPUs and memory per process, ``crom
doctor``, the core a crash leaves, and ``crom shell``. The one part of CROM every release
runs is ``cromd``, so the workspace brings CROM, in ``src/`` or in the environment. What
only CROM components get is what CROM knows of them inside: their cycles, modes and
contracts, checked by ``crom check`` and shown by Crom Manager.

What you need
=============

**The workspace** has these elements:

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Element
     - What it is
   * - ``crom.system.yaml``
     - What runs where: the robot (its SSH address and processor), its processes (the
       command that starts each one, and their order), and when a release counts as up.
   * - ``pixi.toml``
     - The software of the environment: the ROS 2 distribution and the packages to take
       from RoboStack, the ROS 2 packages for `pixi <https://pixi.sh>`__.
   * - ``pixi.lock``
     - The exact version of every package of the environment, written by ``pixi lock``.
       It is what the robot gets.
   * - ``src/``
     - The ROS 2 packages built for the robot: yours, and any that RoboStack does not
       have.
   * - Your files
     - For example ``config/`` with parameters and maps. Processes start in the root of
       the workspace, so ``config/robot.yaml`` names the same file on the robot.

**Your computer** needs the ``crom`` command (see :doc:`../getting_started/index`),
`pixi <https://pixi.sh>`__, ``ssh``, ``rsync`` and ``curl``.

**The robot's computer** needs Linux with systemd, an SSH server that you reach with a key
(never a password), ``rsync``, ``tar`` and ``bash``. Its user must be allowed to keep
services running while nobody is logged in (lingering). ``crom doctor`` checks all of this
and says what to change.

Deploying for the first time
============================

Each command says where it runs: ``[pc ...]`` on your computer, ``[robot ...]`` on the
robot's computer, followed by the directory it runs in. ``~`` is your home and
``~/kobuki_nav`` is the workspace. You run almost everything on your computer, in the
workspace. A ``ssh robot@kobuki ...`` command also runs on your computer, and acts on the
robot through SSH.

This example puts EasyNav on a Kobuki: the Kobuki base, a 2D lidar and a laptop on the
robot, reached as ``robot@kobuki``. The laptop is an x86-64 Linux computer. A Raspberry
Pi or another ARM computer uses ``linux-aarch64`` instead.

1. **Prepare the robot.** Copy your SSH key to it once, and allow its user to keep
   services running:

   .. code-block:: console

      [pc ~] $ ssh-copy-id robot@kobuki
      [pc ~] $ ssh -t robot@kobuki sudo loginctl enable-linger robot

2. **Make the workspace.** Put in ``src/`` the sources that the robot builds: CROM and
   EasyNav, whose CROM version is on the ``crom`` branch.

   .. code-block:: console

      [pc ~] $ mkdir -p kobuki_nav/src && cd kobuki_nav
      [pc ~/kobuki_nav] $ git clone https://github.com/crom-robotics/CROM.git src/CROM
      [pc ~/kobuki_nav] $ git clone -b crom https://github.com/crom-robotics/EasyNavigation.git src/EasyNavigation
      [pc ~/kobuki_nav] $ git clone -b crom https://github.com/crom-robotics/easynav_plugins.git src/easynav_plugins

3. **Describe the robot.** ``crom deploy init`` writes a first ``crom.system.yaml`` for a
   known robot, and a ``pixi.toml`` with ROS 2 of the distribution you name:

   .. code-block:: console

      [pc ~/kobuki_nav] $ crom deploy init --robot kobuki --ssh robot@kobuki --platform linux-64 --distro jazzy

   ``crom deploy init --list`` shows the robots it knows. ``custom`` is for any other
   robot.

4. **Adapt it to your robot.** The lines marked ``CHECK`` in ``crom.system.yaml`` depend
   on your robot:

   - ``base`` and ``lidar`` start the drivers. Set the launch file and the serial port of
     your lidar. A driver that RoboStack does not have goes in ``src/``, like EasyNav.
   - ``easynav`` reads ``config/easynav.params.yaml``. Start from the Kobuki parameters of
     the EasyNav playground
     (``easynav_system/params/kobuki_costmap_mpc.params.yaml``). Set the topic of your
     lidar there (the simulator's is ``/scan_raw``, a real lidar's is usually ``/scan``)
     and the map of your building.
   - ``external`` lists the topics that the drivers and RViz write. Use the names of
     yours.

   Then check the description on your computer. This needs no robot: it reads the
   processes, their topics and their contracts, and says what does not fit.

   .. code-block:: console

      [pc ~/kobuki_nav] $ crom deploy check

5. **Fix the environment.** ``pixi lock`` solves the packages of ``pixi.toml`` for the
   robot's processor and writes ``pixi.lock``:

   .. code-block:: console

      [pc ~/kobuki_nav] $ pixi lock

6. **Check the robot.** ``crom doctor`` connects once and says what to fix before the
   first deploy: the platform, systemd, lingering, free space, clock synchronization,
   ``/dev/shm`` and real-time limits. A navigation stack needs at least 1 GiB of
   ``/dev/shm``.

   .. code-block:: console

      [pc ~/kobuki_nav] $ crom doctor

7. **Deploy.** ``crom deploy`` runs ``crom doctor`` again and stops if the robot is not
   ready. Then it:

   1. builds the packages of ``src/`` on your computer for the robot's processor;
   2. sends the environment and installs it there;
   3. sends the sources and your files, and puts release 1 together;
   4. signs the release, and the robot checks it;
   5. starts the services and waits for the release to come up.

   The release is up when its leader (``/system_node``, the system node of EasyNav) is
   Active and every process has run for 5 s. The first deploy builds and sends
   everything, so it takes minutes. Later ones send only what changed.

   .. code-block:: console

      [pc ~/kobuki_nav] $ crom deploy

8. **Look at it working.**

   .. code-block:: console

      [pc ~/kobuki_nav] $ crom deploy status            # the release that runs, its services, the releases kept
      [pc ~/kobuki_nav] $ crom deploy logs easynav -f   # what a process says, as it says it
      [pc ~/kobuki_nav] $ crom manager start --system crom.system.yaml   # Crom Manager, in a browser

   On the robot, ``~/crom/current/bin/run`` runs any command in the release's
   environment, for example the components that run and their cycles:

   .. code-block:: console

      [robot ~] $ ~/crom/current/bin/run crom ps

   To use ROS 2 tools on the robot from your computer, such as RViz or
   ``ros2 topic``, open a shell that points at it. ``robot`` is the name of the machine
   in ``crom.system.yaml``. The shell runs on your computer, and its prompt says which
   robot it sees. ``exit`` gives the terminal back.

   .. code-block:: console

      [pc ~/kobuki_nav] $ crom shell robot
      (crom@robot) $ ros2 topic list
      (crom@robot) $ rviz2
      (crom@robot) $ exit

   The router of the ROS 2 nodes, ``rmw_zenohd``, runs on the robot as one more process
   of the release (``router`` in ``crom.system.yaml``). Your computer needs no router:
   each deploy writes down the robot's router, and ``crom shell`` connects to it, with
   the robot's domain, and with TLS when the network is secured (your computer then needs
   a certificate: ``crom security enable``). Without a router on your
   computer, ``crom ps`` and Crom Manager there also see the last robot you deployed to.
   If a router runs on your computer, for example for a simulation, they see that one
   instead, and ``crom shell robot`` still points at the robot.

If release 1 does not come up, ``crom deploy`` says which process failed and shows its
last lines. Everything the processes said is kept in ``~/crom/releases/1/start.log`` on
the robot. Fix the cause and deploy again.

Next deployments
================

After a change, deploy again. You can change code, parameters, the map or a package of
the environment.

.. code-block:: console

   [pc ~/kobuki_nav] $ crom deploy

Each deploy makes a new release, and sends and builds only what changed:

- A change in ``src/`` or in your files rebuilds the packages it touches, and what depends
  on them.
- A change of the environment starts in ``pixi.toml``. Run ``pixi lock`` again, and only
  the packages that changed are sent.

The release that runs keeps running until the new one is ready, and then the switch is
one step. If the new release does not come up, the robot goes back to the one before by
itself, and ``crom deploy`` says so.

To manage what is on the robot:

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Command
     - What it does
   * - ``crom deploy status``
     - The release that runs, whether it is still the one that was signed, its services,
       and the releases kept.
   * - ``crom deploy logs <process> [-f] [-n N]``
     - What a process (or ``cromd``) said.
   * - ``crom deploy rollback``
     - Goes back to the release before.
   * - ``crom deploy stop`` / ``start``
     - Stops the system now, or starts it again.
   * - ``crom deploy disable`` / ``enable``
     - Keeps the system from starting when the robot boots, or lets it start again.
   * - ``crom deploy remove``
     - Stops the system and deletes everything deploy put on the robot. It asks first.

A system with several machines names one with ``--target``. Only one deploy at a time
goes to a machine.

Without CROM components
=======================

The processes can be any command: ROS 2 nodes and launch files work as they are. This
system runs the standard ROS 2 talker and listener. Add
``ros-jazzy-demo-nodes-cpp = "*"`` under ``[dependencies]`` in ``pixi.toml``:

.. code-block:: yaml

   system: ros2_demo
   environment: robot
   machines:
     robot:
       ssh: robot@robot.local
       platform: linux-64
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

``describe: no`` tells ``crom deploy check`` that a process has no CROM contracts to read.
:doc:`ch14_system` explains how the check uses contracts when the system has CROM
components.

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
