14. A system checked before it starts
#####################################

Today you find out that a system fits together when you launch it: a topic with the wrong
type, a node that nobody feeds, two that publish on the same topic by mistake, a chain
that takes longer than it may. With CROM components, each program can say what it
declares, and that can be checked **before anything runs**.

What a program declares
=======================

.. code-block:: console

   $ CROM_DESCRIBE=1 ros2 run my_robot motor        # or: ros2 run my_robot motor --crom-describe

A program of CROM, instead of starting, says which components it has, what it reads and
writes and with which types, at what rate and with what deadline, what freshness it
demands, which parameters it needs and what computing budgets its loops have.

The system file
===============

``crom.system.yaml``, in the root of the workspace, says which processes make the system
and on which machines. They can be programs of CROM or any ROS 2 node:

.. code-block:: yaml

   external: [/image_raw]               # written by somebody outside (a driver)
   multi: [/diagnostics]                # several writers, on purpose
   chains:
     scan_to_cmd:
       path: [/scan, /controller, /cmd_vel]
       max_latency: 30ms
   machines:
     robot:
       processes:
         camera:
           run: ros2 run usb_cam usb_cam_node_exe
           describe: no                 # it only runs on the robot: it is not asked
         motor:
           run: ros2 run my_robot motor

``crom check``
==============

.. code-block:: console

   $ crom check
   crom check: 4 components in 5 processes (not described: camera)
     ! /listener reads /chater (example_interfaces/msg/String): nobody writes it, and it is not external
     ~ /relay reads /chatter with max_age 600ms: /talker writes it every 500ms, up to 1s old when it runs late
       chain chatter_to_relay (/chatter → /relay → /relay): at most 1s (limit 1500ms)
   1 error, 1 warning

It asks each process what it declares (all at once, each one isolated and off the
network) and says whether they fit. Errors (``!``) make it fail; warnings (``~``) are
said:

- Everything that is read has somebody who writes it, and everything that is called has
  somebody who serves it, or it is said to come from outside (``external:``).
- One type, with one definition, per name.
- One writer per topic, except those of ``multi:``.
- Freshness that can be kept: a ``max_age`` below the period of whoever writes is an
  error.
- Chains: the path of a piece of data with the most it may take. Its bound is the period
  plus the deadline of each component on the path; one without cycles, or in Python,
  cannot be bounded.
- The real-time loops of each machine fit in its processors, with their budgets
  (chapter 4).

A process that is not of CROM, or that fails to describe itself, is a warning: it is
never hidden. ``crom check --live`` checks the running system as it is.

Modes: what the system does when a part fails
=============================================

A robot without its camera can go on slowly with the laser; without the laser, it has to
stop. That is declared in the system file, not programmed in every component:

.. code-block:: yaml

   modes:
     nominal:
       active: [/lidar, /camera, /pilot]
       parameters:
         /pilot:
           max_speed: 1.0
     degraded:
       active: [/lidar, /pilot]
       parameters:
         /pilot:
           max_speed: 0.3
     safe_stop:
       active: [/stopper]
     within: 500ms
     when:
       lost /camera: degraded
       stale /scan 300ms: safe_stop

Each mode says which components are active and with which parameters, and the rules go to
a safer mode when a component is lost or a topic stops arriving. The daemon makes each
change whole and in order, within a time limit; if it fails, it goes down to the safe
mode, saying why. The components need nothing for this: they are taken through their life
cycle and given parameters, as any ROS 2 life cycle manager would do. ``crom check``
verifies before starting that every mode has what its components need.

.. code-block:: console

   $ crom mode               # which mode it is in, and why
   $ crom mode set degraded
   $ crom mode log           # every change, with its cause

``rover`` in ``crom_examples`` is a robot with these modes, in three languages, and
``modes.system.yaml`` its system file.

What falls is put back to work
==============================

``restart:`` in the system file gives each component how many restarts it may have in a
window of time. The daemon takes it through its life cycle again; if the process died,
systemd starts it again. Past the limit the component is given up as lost, and the rules
of the modes take over.

Deploying
=========

``crom deploy`` builds (on your laptop, for the robot), sends and starts the system the
file describes, and runs ``crom check`` first. With ``closed: true`` it seals what was
checked: on the robot only what was verified runs. Simple is the default; rigour, when it
is declared. :doc:`deploying` has all of it.

A whole system: EasyNav
=======================

`EasyNav <https://github.com/crom-robotics/EasyNavigation/tree/crom>`_ is a complete
navigation stack: costmaps, AMCL localization, A* planning and MPC control. On CROM it
keeps the same algorithms, plugins and parameters, and its seven components run in three
loops (a real-time one, a normal one and a slow one), each plugin at its own rate, as one
group with one life cycle. The controller declares freshness contracts on the pose and on
the obstacles: without a recent one its cycles are held, and the robot brakes.

Meanwhile RViz, the ROS 2 command line, Gazebo and its own terminal interface keep working
with it as they always did, and ``crom ps`` shows the schedule it really keeps. It is the
best example of what this book has been saying: there is nothing to choose. ROS 2 is the
language the robot speaks, and CROM is the part of your system that takes care of time.

Where to go from here
=====================

- :repo:`crom_examples`: every program of this book and many more, in Rust, C++, Python
  and Ada.
- :doc:`The API <../api/index>` of each language, and the command line.
- :doc:`../critical/index` and :doc:`../ros2/index`, for what CROM gives to critical
  systems and how it lives with ROS 2.

**What you learned:** what a program declares, the system file, ``crom check`` and what it
verifies, the modes of the system, restarts, ``crom deploy``, and a whole navigation stack
running this way.

.. container:: crom-by-crom

   .. image:: /images/by_crom.webp
      :alt: By Crom!
