:nosearch:

3. Cycles: hand your loop to CROM
#################################

The talker of the last chapter had a loop of its own: it slept, woke up, published. That
works, but nobody outside knows what the loop is doing, whether it is late, or whether it
works on data that is still valid. In CROM a component can **hand its loop to CROM**: you
write the *step*, CROM runs it.

A relay
=======

This component reads ``/chatter`` and writes what it heard on ``/relay``, twice per second.

.. example:: relay

What CROM does for each cycle
=============================

``run`` takes a **schedule** (2 Hz here) and the **step**. Then, for every cycle:

#. It waits for the instant of the cycle. The first cycle starts at once and the next ones
   at fixed instants: a late one does not move the ones after it, and those that could not
   run at all are counted as *skipped*.
#. It takes a **picture** of the inputs. During the step, ``chatter`` does not change: two
   reads always agree.
#. It checks the **contracts** of the inputs. ``chatter`` accepts data at most 2.5 s old;
   if its value is older, or there is none yet, the step does not run — the cycle is
   **held**.
#. It runs the step and measures it: how long it took, whether it ended before its
   deadline (by default, the period).

``ctx`` (``cycle`` in other languages) says which cycle this is and what time it is for the
whole cycle. When the run ends — Ctrl-C (the cycle in progress finishes first), a ``stop()``
from the step — ``run`` returns a report: steps, held cycles, deadline misses, skipped
cycles, longest step.

Watch it
========

.. code-block:: console

   $ ros2 run crom_examples relay
   $ ros2 run crom_examples talker
   $ crom ps

``crom ps`` shows the cycle of ``/relay``: its rate, steps, held, late and skipped cycles and
its step times:

.. code-block:: console

   /relay  local  495201  alive  1  1  0  running: 2.0 Hz, 9 steps, 1 held, 0 late, 0 skipped, step 24 us (max 34 us)

Now stop the talker: after 2.5 s the relay stops relaying, its line says ``held`` instead
of ``running``, and the count of held cycles grows. ``crom why /chatter`` says where the
data stopped: nobody is writing the topic, and one reader waits. Start the talker again
and the relay says how many cycles it held.

A step that takes too long
==========================

``relay 700`` makes each step take 700 ms out of its 500 ms: every cycle ends after its
deadline, and now and then a whole cycle cannot even start and is skipped. ``crom ps`` counts
both. The ``work`` span marks that stretch of the
step: ``crom trace stats`` lists it as ``/relay:work``, with its own times.

Why not callbacks?
==================

Because a callback runs when a message arrives, and a control loop must run when its time
comes. With a step, the **schedule** decides when the code runs, the **contracts** decide on
what data, and CROM measures it all. The rest of the book builds on that.

Chapter 5 puts every way of running code side by side: this ``run``, sequences,
activities, loops and ``crom::run``, and when to use each.

**What you learned:** ``run`` with a schedule and a step; the picture of the inputs;
freshness contracts and held cycles; deadlines, late and skipped cycles; spans.

.. container:: crom-dark-nav

   :doc:`← Before <ch02_topics>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch04_sequences>`
