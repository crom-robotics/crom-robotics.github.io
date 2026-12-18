8. Seeing what really happens
#############################

Today you look at the messages: ``ros2 topic echo``, ``ros2 topic hz``, RViz. To know when
your code ran and how long it took, you have to measure it and publish it yourself. The
tools of CROM read that straight from the shared memory of the machine, without
subscribing to anything: looking does not change what you look at.

``crom ps``: who runs, and how it is doing
==========================================

.. code-block:: console

   $ crom ps

Each program and each node of the graph: where it runs, its state, how many topics it
reads and writes and, for each loop of CROM, its rate, how many steps it has run, how many
were late or skipped, how long its steps take, its real-time priority, and the cause if a
reaction took it out of work. ``crom ps --json`` gives the same to a program.

``crom top``: the topics, live
==============================

.. code-block:: console

   $ crom top

For each topic: writers and readers (on this machine and outside it), rate, age of the
last message, size and lag. It is ``ros2 topic hz`` of every topic at once, without
subscribing.

``crom why``: what is the matter with a topic
=============================================

.. code-block:: console

   $ crom why /cmd_vel

A diagnosis in sentences, problems first: who writes it, who reads it, whether nobody is
writing, whether a writer is gone, whether two ends disagree on the type, whether a reader
falls behind, whether what comes from outside has not arrived.

``crom trace``: what ran, and when
==================================

Every step of every loop of CROM is traced without writing anything, and the marks of
``cycle.span(...)`` too. The last sixteen thousand of each program are kept in shared
memory, so you can look at what **already happened**:

.. code-block:: console

   $ crom trace stats                 # per step: count, rate, average, longest and p99 time, latest start
   $ crom trace gantt --seconds 2     # the same steps along time
   $ crom trace hist /motor:control   # how the times of one of them are spread

To keep it, or to open it in `Perfetto <https://ui.perfetto.dev>`_:

.. code-block:: console

   $ crom trace record --seconds 10 --out trace.json --format perfetto

``--machine robot`` does the same with another machine of the system, from your laptop.

The black box
=============

A failure at night on the robot is not something you see live. The black box keeps, once
it is on, the events that matter (missed deadlines, reactions, mode changes, errors) and
what happened just before each incident:

.. code-block:: console

   $ crom blackbox on
   $ crom blackbox                    # the recent events
   $ crom blackbox incidents          # the incidents kept
   $ crom blackbox show <incident>

It is off unless you turn it on, or the system file asks for it (chapter 14).

The usual tools keep working
============================

All of the above adds to what you already use. Your node is still in ``ros2 node list``,
its topics in ``ros2 topic``, its log messages in ``rqt_console``, as always. The tools of
CROM answer the question the ROS 2 tools were never meant to answer: not *what was said*,
but *when the code ran*.

**What you learned:** ``crom ps``, ``crom top``, ``crom why``, ``crom trace`` (statistics,
Gantt, histograms, Perfetto) and the black box.
