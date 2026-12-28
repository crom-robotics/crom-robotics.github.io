:nosearch:

Operating modes
###############

Suppose a robot can drive at reduced speed if it loses its camera. Declare a
``nominal`` mode with the camera active and a ``degraded`` mode with a lower
speed limit. A ``lost`` rule changes the mode when the camera drops out. Give
the system a safe mode for failures that require it to stop.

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
     on_unknown: keep        # a rule whose input cannot be read: keep (the default) or act
     when:
       lost /camera: degraded
       stale /scan 300ms: safe_stop

See ``crom mode`` for the current mode and ``crom mode log`` for the reason
it changed. The configuration is applied through each component's lifecycle and
parameters.

:ref:`Mode requests and status <api-system>`

Going deeper into operating modes
=================================

A **mode** says which of the components it names are active, and which parameters they
take. Components no mode names are left as they are. The modes are written from the most
capable to the safest: the first one is where the system starts (``initial:`` says
another), and the last one is the **safe mode**, where any failure ends (``safe:``). The
safe mode should need nothing that can be lost: a stopper, not the sensors.

The components need nothing for this. None of the parts of this robot knows about modes:
they are taken through their life cycle and given parameters, as any ROS 2 life cycle
manager would do. The daemon of the machine keeps the modes.

**A change of mode** is made whole and in order, within the time limit ``within:``:

1. what leaves is deactivated first, in reverse order;
2. the parameters are set, and judged by each component as in any other way;
3. what enters is activated, whoever writes before whoever reads.

**If any step fails** (a transition refused, a parameter refused, the time limit), the
system does not stay half way. It goes to the ``fallback:`` of the mode that was asked
for, if it has one, and from there down to the safe mode, saying why. A fallback is
always a safer mode, so this always ends.

**The rules** (``when:``) change the mode by themselves:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Rule
     - It holds when
   * - ``lost /camera: degraded``
     - a component of the current mode is lost: its process is gone, it is not active
       any more, or it is stuck in its step
   * - ``stale /scan 300ms: safe_stop``
     - a topic has had nothing new for that long

A rule whose input cannot be read (the status page of a component, a topic) is
**unknown**, for that rule only: the others are still evaluated. ``on_unknown`` says what
an unknown rule does: ``keep`` (the default) keeps the mode and says so, in the log of the
daemon and in ``crom mode``; ``act`` acts as if its condition held. The daemon that keeps
the modes answers ready or failed when it starts, and if it ends without being asked it
is said and started again: the modes never stop being watched in silence. A rule that
cannot change anything (the system is already in that mode or a safer one) does not wake
the daemon.

Rules only go **down**, towards safer modes. Going back up is never automatic: somebody
asks for it, a person or a program, once the cause is gone. Right after a change the
system can be given time to settle (``settle:``), during which the rules do not act.

``crom check`` verifies the modes before anything runs: every component named exists,
every parameter is declared and its value fits, every input with a freshness contract of
a component active in a mode has a writer active in that mode, and the rules name what
exists and only go down.

:ex:`system_rover` in ``crom_examples`` is a robot with these modes, in the five languages, and
``modes.system.yaml`` its system file:

.. code-block:: console

   $ ros2 run crom_examples system_rover lidar & ros2 run crom_examples system_rover_cpp camera &
   $ ros2 run crom_examples system_rover_py pilot & ros2 run crom_examples system_rover stopper &
   $ crom mode load $(ros2 pkg prefix crom_examples)/share/crom_examples/modes.system.yaml
   crom check: 4 components in 4 processes
   fine: 0 errors, 0 warnings
     1. nominal (initial): /lidar, /camera, /pilot
         /pilot max_speed=1.0
     2. degraded: /lidar, /pilot
         /pilot max_speed=0.3
     3. safe_stop (safe): /stopper
     when lost /camera -> degraded
     when stale /scan 300ms -> safe_stop
   cromd takes them now and goes to nominal
   $ crom mode set degraded
   degraded: reached
   $ crom mode               # which mode it is in, and why
   $ crom mode log           # every change, with its cause
   2026-12-16 06:21:55 UTC  (none) -> nominal  start  reached in 48 ms
   2026-12-16 06:21:59 UTC  nominal -> degraded  crom mode set (ana@laptop)  reached in 19 ms
   2026-12-16 06:22:00 UTC  degraded -> safe_stop  rule stale /scan 300ms: nothing new for 301 ms  reached in 46 ms

Stop the camera while in ``nominal`` and the system goes to ``degraded`` by its rule.
Stop the lidar and it goes to ``safe_stop``. ``crom mode set nominal`` then fails and says
why, with the component that did not follow, and the system is back in ``safe_stop``.

The mode is also published on ``/crom/mode``, for components and ROS 2 nodes (``ros2
topic echo /crom/mode``). A program can manage the modes too, in any language: ask for
one from inside its step without waiting, and follow how it went. :ex:`system_mode_manager` in
``crom_examples`` brings the rover back from ``safe_stop`` once it can, which rules never
do.

What falls is put back to work
------------------------------

Going to a safer mode is one answer to a failure. Often a better first answer is to try
again, a bounded number of times:

.. code-block:: yaml

   restart:
     /camera:
       max: 1          # restarts it may have...
       within: 60s     # ...in this window
       grace: 3s       # how long its process may take to come back (5 s if not said)

A component of this list that falls is put back to work. One that a reaction took out (a
fault on its deadlines, a deactivation) is taken through its life cycle again by the
daemon. One whose process died is started again by systemd, in a deployed system, and the
daemon takes it to work when it comes back. What somebody took out of work on purpose
(``crom lifecycle set``, a change of mode) is left as it is.

Past ``max`` restarts in ``within``, or when its process does not come back in ``grace``,
the component is **lost**: it is said as an incident, and the rule ``lost`` of the modes
takes over. So the two sections work together: first try again, then degrade. ``crom
restart`` and ``crom ps`` say how many restarts each component had in its window, and
which are lost.

.. _dark-mode-and-restart-configuration:

Mode and restart configuration
==============================

.. crom-section:: /_external/CROM/docs/deploy.md
   :from-section: ## Modes of the system: `modes:`

.. crom-section:: /_external/CROM/docs/deploy.md
   :from-section: ## What falls is put back: `restart:`

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom mode`

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom restart`
