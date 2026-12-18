9. The life cycle
#################

You know the managed nodes of ROS 2: ``unconfigured``, ``inactive``, ``active``,
``finalized``, and the transitions ``configure``, ``activate``, ``deactivate``, ``cleanup``
and ``shutdown``. In ROS 2 it is a class of its own (``LifecycleNode``), and making your
code respect the state is up to you: if the node is inactive but its timer keeps firing,
nothing prevents it.

The loops of CROM have that same life cycle, with the same states and transitions, and
**it is enforced**: a step only runs while the program is active.

Code for the transitions
========================

``run`` takes, after the activities, the state the program starts in and a function for
the transitions:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         const auto reports = crom::run(
           {&control, &ros, &report}, crom::State::Active,
           [&](crom::Transition t) {
             if (t == crom::Transition::Deactivate || t == crom::Transition::Shutdown) {
               speed = 0.0;   // out of work, the motor braked
             }
             return true;     // false: refuse it
           });

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         def on_transition(transition):
             nonlocal speed
             if transition in ('deactivate', 'shutdown'):
                 speed = 0.0   # out of work, the motor braked
             return True       # False: refuse it

         reports = crom.run([control, ros, report], start='active', on_transition=on_transition)

- Returning ``false`` refuses the transition: the program stays in the state it was in,
  and whoever asked is told.
- An exception is not a refusal but a failure: the transition is not made and the run ends
  with that exception.
- The code of the transitions runs in the thread that called ``run`` (chapter 3), and
  **never at the same time as a step**. CROM waits until no step is in progress, in any
  thread; a real-time step whose time comes meanwhile holds that cycle instead of waiting.
  So this code may touch what the steps use (``speed``, here) without a lock.

Asking from outside
===================

With ``crom lifecycle``, by the name of your program:

.. code-block:: console

   $ crom lifecycle set /ros2_with_crom deactivate
   $ crom lifecycle get /ros2_with_crom
   inactive
   $ crom lifecycle set /ros2_with_crom activate

With ``deactivate`` the loop stops with the motor braked, and with ``activate`` it goes on.

The activities of your program are not one more node of the graph, so ``ros2 lifecycle``
does not list them: your ROS 2 node is still what it was. If you want that part to be a
managed node as well, driven with ``ros2 lifecycle`` by any life cycle manager, that is a
CROM component (chapter 11).

Starting without activating
===========================

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::run({&control, &ros, &report}, crom::State::Unconfigured, on_transition);

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         crom.run([control, ros, report], start='unconfigured', on_transition=on_transition)

The program starts, is seen in ``crom ps`` and does nothing until somebody configures it
and activates it. That is what you want for a driver that must only move when the rest of
the system is ready.

.. note::

   While the program is not active, **no** step runs, and that includes ``ros``: its
   callbacks wait in the queues of ROS 2 until it is active again, and are served then.
   Remember that the stamp of chapter 5 is put when the callback runs: an order that
   waited in a queue looks new. Chapter 10 comes back to this limit, and chapter 11
   removes it.

The reactions use the life cycle
================================

The reactions of chapter 4 rest on this:

- ``Miss::Deactivate`` takes the program to ``inactive``: no step runs until something
  activates it again.
- ``Miss::Fault`` makes the ``error`` transition of managed nodes: if your code accepts
  it, the program is left ``unconfigured`` (it recovered); if it refuses, ``finalized``.

So control being late three times in a row can mean, without writing anything else, that
the motor stops receiving orders and that whoever supervises the system sees it.

The end
=======

A run ends with ``crom::Stop::Finalized`` when the program is shut down (``shutdown``).

**What you learned:** the life cycle of managed nodes, which CROM enforces; the code of the
transitions in ``run``, and where it runs; asking for them with ``crom lifecycle``;
starting without activating; and the reactions that use it.
