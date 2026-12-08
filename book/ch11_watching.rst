11. Watching a system
#####################

A system you cannot see is a system you cannot trust. The ``crom`` command shows a CROM
system **without taking part in it**: the monitoring commands read the shared memory of the
machine and subscribe to nothing, so looking does not change what you look at. Run them
while the examples of the previous chapters run.

What is there
=============

.. code-block:: console

   $ crom ps                 # components and nodes: state, inputs, outputs, cycles
   $ crom node list
   $ crom topic list -t
   $ crom service list -t
   $ crom action list -t
   $ crom lifecycle list

``crom ps`` shows each cycle of each component with its rate, steps, held, late and skipped
cycles and its step times — or a step that does not return. ROS 2 nodes are listed too,
with less detail.

How the data flows
==================

.. code-block:: console

   $ crom top                # live: writers, readers, rate, age, size, memory, reader lag
   $ crom graph              # who is really connected to whom
   $ crom why /chatter       # what is going on with one topic
   $ crom topic echo /chatter --count 3
   $ crom topic hz /chatter

``crom why`` explains: the writers and when each one last published, who reads, which
contract is broken and by how much, a reader that is too far behind.

What ran, and when
==================

Every step of every component is traced, always, at the cost of a few words in shared
memory; a step can mark its own stretches with ``span``.

.. code-block:: console

   $ crom trace stats                  # per span: count, rate, time, period, lateness
   $ crom trace stats --json           # the same, for programs
   $ crom trace gantt --seconds 0.5    # along time: the order of a sequence, at a glance
   $ crom trace hist /relay:work       # how the times of one span are spread
   $ crom trace record --out run.json --format perfetto   # open it in ui.perfetto.dev

The same picture from ROS 2
===========================

``ros2 node list``, ``ros2 topic echo``, ``rqt_console`` and RViz see the components too,
through the daemon. The ``crom`` commands see more, because they read what only the machine
knows: ages, lateness, readers' lag, the real schedule.

**What you learned:** the ``crom`` command, and that looking does not disturb.
