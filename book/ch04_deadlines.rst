4. Deadlines: knowing when you are late, and what to do
#######################################################

A fixed rate says when each step starts. A deadline says when it must have finished.
Today, if a callback takes twice what was expected, nothing visible happens: the next one
is simply late. With CROM the deadline is declared and watched.

Declaring the deadline
======================

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Activity control("control", crom::Schedule::every(2ms).deadline(1ms));

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         control = crom.activity('control', control_step, period=0.002, deadline=0.001)

Without a deadline of its own, the deadline is the period: each step must have finished
before the next one starts. Here we ask for more: that it finishes within 1 ms.

A step that goes over its deadline **is said** on the console, at once and then at most
every ten seconds, and it is counted: ``crom ps`` shows it (``late``) and the report of
``run`` has it (``deadline_misses``).

Reacting
========

A slow step now and then does not have to be a failure. What usually matters is that it
repeats. The schedule says what to do when it happens several times in the last cycles:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Schedule::every(2ms)
           .deadline(1ms)
           .on_miss(crom::Miss::Stop, 3, 5);   // 3 misses in the last 5 cycles: stop

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         control = crom.activity(
             'control', control_step, period=0.002, deadline=0.001,
             on_miss=('stop', 3, 5))             # 3 misses in the last 5 cycles: stop

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Reaction
     - What happens
   * - ``Miss::Warn`` (``'warn'``)
     - it is said, at most every ten seconds (this is what happens if you say nothing)
   * - ``Miss::Deactivate`` (``'deactivate'``)
     - the program becomes inactive: no step of any of its activities runs until something
       activates it
   * - ``Miss::Fault`` (``'fault'``)
     - the error processing of managed nodes: the ``error`` transition of the life cycle
   * - ``Miss::Stop`` (``'stop'``)
     - the run ends and says why (``crom::Stop::DeadlineMissed``)

The reaction is said as an error on the console, and ``crom ps`` shows its cause next to
the state, for instance ``running (deactivated: deadline: 3 of the last 5 cycles over
1ms)``. The life cycle is the subject of chapter 9.

The ``watchdog`` example of ``crom_examples`` shows the four reactions. It is written as a
component (chapter 11), but its schedule is the one you are reading about:

.. code-block:: console

   $ ros2 run crom_examples watchdog_cpp

A budget
========

The deadline is when the step must have finished. The budget is how much **computing** it
needs at most:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Schedule::every(2ms).deadline(1ms).budget(300us)

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         crom.activity('control', control_step, period=0.002, deadline=0.001, budget=0.0003)

A step that goes over its budget is counted (``budget_overruns``) and said. But the budget
is most useful before anything starts: with the budgets of all the real-time loops of a
machine, ``crom check`` verifies that they fit in its processors before anything runs
(chapter 14).

A step that does not end
========================

A step that hangs (a blocked driver, an endless loop) is worse than a slow one. If it is
still running after ten times its deadline (at least one second), it is said and ``crom
ps`` marks it as stuck. If you prefer the process to end, so that whoever supervises it
starts it again:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Schedule::every(2ms).deadline(1ms).on_stuck(2s, crom::Stuck::Exit)

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         crom.activity('control', control_step, period=0.002, deadline=0.001,
                       on_stuck=(2.0, 'exit'))

The process ends with code 70. The units ``crom deploy`` creates start it again
(:doc:`deploying`).

Marking stretches of the step
=============================

Every step is traced without writing anything. If you want to know which part of a step
takes the time, mark it:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         control.step(crom::Ports(), [&](crom::Cycle & cycle) {
           {
             auto s = cycle.span("filter");
             filter();
           }
           auto s = cycle.span("command");
           command();
         });

      Each mark lasts until its value is destroyed.

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         def control_step(cycle):
             with cycle.span('filter'):
                 filter()
             with cycle.span('command'):
                 command()

``crom trace`` (chapter 8) shows the steps and their marks.

**What you learned:** the deadline, the reactions when it is missed (``on_miss``), the
budget, stuck steps (``on_stuck``) and the marks inside a step (``span``).
