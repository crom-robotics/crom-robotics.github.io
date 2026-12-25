3. A loop at a fixed rate inside your node
##########################################

We are going to take the 2 ms timer away from the node of chapter 1 and give it to CROM.
The node is still a ROS 2 node: it creates its subscription as always and its executor
serves it as always. What is new is **when** each thing runs: the control loop, and the
executor too, on a schedule that CROM keeps.

The program
===========

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <algorithm>
         #include <atomic>
         #include <chrono>
         #include <iostream>
         #include <memory>

         #include "crom/crom.hpp"
         #include "geometry_msgs/msg/twist.hpp"
         #include "rclcpp/rclcpp.hpp"

         using namespace std::chrono_literals;

         // What the callback and the control loop share.
         std::atomic<double> wanted{0.0};
         double speed = 0.0;
         rclcpp::Executor * executor = nullptr;

         // The callback of the subscription, as always.
         void on_order(const geometry_msgs::msg::Twist & msg)
         {
           wanted = msg.linear.x;
         }

         // The step of ros: the executor serves what waits.
         void ros_step(crom::Cycle &)
         {
           executor->spin_some(0ms);
         }

         // The step of control: one turn of the control loop.
         void control_step(crom::Cycle &)
         {
           const double most = 2.0 * 0.002;  // at most 2 m/s²
           speed += std::clamp(wanted.load() - speed, -most, most);
         }

         int main(int argc, char ** argv)
         {
           crom::init(argc, argv);
           // CROM takes Ctrl-C: it stops the activities in order.
           rclcpp::init(
             argc, argv, rclcpp::InitOptions(), rclcpp::SignalHandlerOptions::None);

           // The node, as always.
           auto node = std::make_shared<rclcpp::Node>("motor_bridge");
           auto sub = node->create_subscription<geometry_msgs::msg::Twist>(
             "/cmd_vel", 10, on_order);
           rclcpp::executors::SingleThreadedExecutor ros_executor;
           ros_executor.add_node(node);
           executor = &ros_executor;

           // The executor, on a schedule: a hundred times per second.
           crom::Activity ros("ros", crom::hz(100.0), ros_step);
           // The control loop, every 2 ms.
           crom::Activity control("control", crom::every(2ms), control_step);

           const auto reports = crom::run(control, ros);
           rclcpp::shutdown();
           const auto & r = reports.activities[0];
           std::cout << r.steps << " steps, " << r.skipped << " skipped, "
                     << "latest start " << r.max_late.count() / 1000 << " us\n";
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         import sys

         import crom
         from geometry_msgs.msg import Twist
         import rclpy
         from rclpy.executors import SingleThreadedExecutor
         from rclpy.signals import SignalHandlerOptions

         # What the callback and the control loop share.
         wanted = 0.0
         speed = 0.0
         executor = None


         def on_order(msg):
             """The callback of the subscription, as always."""
             global wanted
             wanted = msg.linear.x


         def ros_step(cycle):
             """The step of ros: the executor serves what waits."""
             executor.spin_once(timeout_sec=0.0)


         def control_step(cycle):
             """The step of control: one turn of the control loop."""
             global speed
             most = 2.0 * 0.002  # at most 2 m/s²
             speed += min(max(wanted - speed, -most), most)


         def main():
             global executor
             # CROM takes Ctrl-C: it stops the activities in order.
             rclpy.init(
                 args=sys.argv, signal_handler_options=SignalHandlerOptions.NO)

             # The node, as always.
             node = rclpy.create_node('motor_bridge')
             sub = node.create_subscription(Twist, '/cmd_vel', on_order, 10)
             executor = SingleThreadedExecutor()
             executor.add_node(node)

             # The executor, on a schedule: a hundred times per second.
             ros = crom.activity('ros', ros_step, hz=100.0)
             # The control loop, every 2 ms.
             control = crom.activity('control', control_step, period=0.002)

             reports = crom.run(control, ros)
             rclpy.shutdown()
             r = reports.activities[0]
             print(f'{r.steps} steps, {r.skipped} skipped')


         if __name__ == '__main__':
             crom.init()
             main()

``crom::init`` (``crom.init()``) comes first: CROM takes Ctrl-C and the arguments of the
program before anything else, so that every activity stops in order.

Two things are new:

- **Activities.** An activity is a *step* plus *when* it runs: its *schedule*. CROM calls
  the step, each time in a thread it makes for that activity. You do not write the thread,
  the loop or the wait. There are two here: ``control``, the loop, and ``ros``, which
  spins the executor of ROS 2. The step is a plain function, written before ``main``, and
  ``crom::hz(100.0)`` and ``crom::every(2ms)`` are the two ways of saying a rate.
- **run.** ``crom::run(control, ros)`` (``crom.run`` in Python) runs the activities it is
  given until one of them ends (the others end with it) or until Ctrl-C. When it returns,
  it gives a report of each activity, in the order you gave them.

What matters about the ``ros`` activity is that the callbacks of your node run **in it**,
at its rate. If a callback takes 30 ms, ``ros`` is late. ``control`` is not, because it
runs somewhere else. The number they share (``wanted``) is all that crosses between them
for now. In chapter 5 we change it for something better.

.. note::

   In C++ the step of ``ros`` calls ``spin_some(0ms)``, which serves every callback that
   waits. In Python it calls ``spin_once(timeout_sec=0.0)``, which serves one: at 100 Hz
   that is at most a hundred callbacks per second. Give ``ros`` a higher rate if your
   node receives more than that.

Who runs what
=============

It is worth being precise about threads, because this is where a node and a program with
CROM differ:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Thread
     - What runs in it
   * - One per activity, made by CROM
     - The step of that activity, and nothing else. CROM makes the thread when ``run``
       starts, wakes it at each instant of its schedule, and stops and joins it when the
       run ends. In chapter 7, CROM also gives it its real-time priority.
   * - The thread that calls ``run`` (your ``main``)
     - It stays inside ``run`` until the run ends, and it runs no step (unless the run has
       a single activity, or one asks for it: chapter 12). A hundred times
       per second it looks at what is asked of the program from outside (chapter 9: its
       life cycle), and it runs your code for those changes, if you give any. It also
       takes Ctrl-C. It never has real-time priority.
   * - One more of CROM, for the whole process
     - It watches for a step that does not end (chapter 4). It sleeps until the next
       instant a step could be stuck, and a new step with a shorter limit wakes it, so it
       costs nothing while all is well. It runs none of your code and never has real-time
       priority.
   * - The threads of ROS 2
     - Whatever ``rclcpp``, ``rclpy`` and the middleware make for themselves keep working
       as they did. Your *callbacks*, though, run only where the executor spins: in the
       steps of ``ros``.

Each of these threads answers when it starts: ready, or failed and why. If one cannot be
made (the system refuses another thread, say), ``run`` returns that error and every thread
already made ends: a program never goes on half started, and nothing that watches fails in
silence.

So you never create, prioritize or join a thread, and there is still exactly one place
where each piece of your code runs. Before ``run`` and after it, the program is yours as in
any ``main``.

How a run ends:

- **One activity ends, and the others end with it.** An activity ends when its step asks
  for it (``cycle.stop()``), or for the reasons of chapter 4. No activity is left running
  alone.
- **Ctrl-C** (SIGINT, and SIGTERM too). The step in progress of each activity finishes,
  the activities stop in order and ``run`` returns. A second signal ends the process as
  usual.
- **A step throws.** The run ends, and the exception leaves ``run`` once everything has
  stopped.

.. note::

   ``rclcpp::init`` is told not to install its signal handlers
   (``SignalHandlerOptions::None``; ``SignalHandlerOptions.NO`` in Python) because CROM
   takes Ctrl-C, as said above. Then you call ``shutdown`` yourself. In Python, call
   ``crom.run`` from the main thread, which is where the interpreter takes signals.

You did not have to create anything else. CROM groups the activities of your program
under the name of the executable (in Python, the name of the script, without ``.py``): if
it is called ``motor``, the activity is ``/motor:control`` in ``crom ps``. In the graph of
ROS 2 nothing changes: your program still has only its node ``motor_bridge``, with no
extra nodes in ``ros2 node list``.

What the schedule guarantees
============================

``crom::every(2ms)`` (``period=0.002`` in Python) means that the first cycle starts at once
and the next ones at **fixed instants**: 0, 2, 4, 6 ms… ``crom::hz(500.0)`` (``hz=500.0``)
is the same thing said in hertz.

**Fixed instants, not a pause between steps.** The loop most of us write first is "do the
work, then sleep 2 ms". Its period is the pause *plus* the work: with a step of 0.3 ms it
runs every 2.3 ms, that is 435 times per second and not 500, and the error adds up cycle
after cycle. CROM does not sleep *for* a time. It sleeps *until* the next instant, and
that instant is counted from the first one, not from the end of the step:

.. code-block:: text

   work, then sleep 2 ms:   0 ......... 2.3 ........ 4.6 ........ 6.9 ........ 9.2
   every(2ms):              0 ........ 2 ........ 4 ........ 6 ........ 8 ........ 10

So the error does not add up, whether a step takes more or less. A step that takes 0.3 ms
or 1.5 ms changes nothing in when the next one starts. A wall timer of ROS 2 aims at fixed
instants too. What an activity adds is around it: a thread for that step alone, and the
figures below.

**A cycle that is late is skipped, not caught up.** Suppose a step takes 5 ms once:

.. code-block:: text

   instant (ms):    0     2     4     6     8
   the long step:   [==============]                 from 0 to 5
   instant 2:             skipped
   instant 4:                      [=]               starts at 5, 1 ms late
   instant 6:                         [=]            on time again

The cycle of instant 2 went by whole while the step was still running: it is **skipped**,
and counted. The cycle of instant 4 starts as soon as the long step ends, 1 ms late. The
cycle of instant 6 is on time again. Two things were *not* done, on purpose:

- The lost cycles are not run one after the other in a burst to "catch up". A control
  step run three times in a row computes three times on the same inputs, a few
  microseconds apart, and loads the machine exactly when it is already behind.
- The schedule does not move. After the long step the instants are still 6, 8, 10: the
  schedule **keeps its phase**. Anything that counts on this loop running at even
  instants (a filter with a fixed time step, another machine) is right again one cycle
  later.

**Everything that goes wrong is counted.** There are three different ways of being late,
and each has its figure:

.. list-table::
   :header-rows: 1
   :widths: 22 43 35

   * - Figure
     - What it counts
     - Where you see it
   * - Late start
     - How long after its instant a cycle started. Usually the fault of the machine:
       the processor was busy with something else (chapter 7)
     - ``cycle.late()`` in the step (``cycle.late``), ``max_late`` in the report,
       ``crom trace stats`` (chapter 8)
   * - ``skipped``
     - Instants that went by whole because a step of this same activity was still running
     - ``crom ps``, ``skipped`` in the report
   * - ``late``
     - Cycles that **finished** after their deadline, which is counted from the instant
       the cycle had to start. With no deadline of its own, the deadline is the period
       (chapter 4)
     - ``crom ps``, ``deadline_misses`` in the report

They are related, but they are not the same. A cycle can start on time and finish late (a
slow step). It can start late and still finish in time (a short step and a generous
deadline). And a late start eats the deadline: the cycle of instant 4 above started at 5,
so with a deadline of 1 ms it had already missed it before running.

The report also has ``steps`` (how many steps ran), ``max_step`` (the longest one),
``budget_overruns`` (chapter 4) and ``allocations`` (chapter 7).

**What the schedule does not promise.** It says when a cycle *should* start. Whether the
thread gets the processor at that instant depends on what else the machine is doing:
that is what real time is for (chapter 7). And it does not make a step shorter.

.. note::

   Python keeps the schedule too, but it is never real time: expect a jitter of the order
   of a millisecond. And the interpreter runs the Python code of one thread at a time, so
   a long callback in ``ros`` can delay a step of ``control`` in a way it cannot in C++.
   For a loop at 500 Hz that has to be exact, write that loop in C++. The ideas of every
   chapter are the same in both.

Look at it from outside
=======================

With the program running, in another terminal:

.. code-block:: console

   $ crom ps
   COMPONENT       WHERE  PID     STATE  IN  OUT  SRV  RETRY  LOST  CYCLE
   /motor          local  495188  alive  0   0    -    0      0     running: 100 Hz, 409 steps, 0 held, 0 late, 0 skipped, step 210 ns (max 4.1 us) [drives the life cycle]
   /motor:control  local  495188  alive  0   0    -    0      0     running: 500 Hz, 2041 steps, 0 held, 0 late, 0 skipped, step 1.2 us (max 9 us)
   /motor:ros      local  495188  alive  0   0    -    0      0     running: 100 Hz, 408 steps, 0 held, 0 late, 0 skipped, step 3.5 us (max 61 us)

There is one line for your program, ``/motor``, and one for each of its activities,
``/motor:control`` and ``/motor:ros``. All have the same ``PID``: they are threads of one
process. The columns:

.. list-table::
   :header-rows: 1
   :widths: 18 82

   * - Column
     - What it says
   * - ``WHERE``
     - ``local``: it runs on this machine
   * - ``STATE``
     - ``alive``, or ``dead`` for a process that is gone and has not been cleaned up yet
   * - ``IN``, ``OUT``, ``SRV``
     - How many topics it reads and writes through CROM, and the services of a node
       outside (``-`` for a component of CROM). Zero here: the topics of this program
       belong to its ROS 2 node, ``motor_bridge``, which has a line of its own with
       ``ros2`` under ``WHERE``. They will count in part two
   * - ``RETRY``
     - Reads that had to look again because a new message was published while they took
       one. A reader of a fixed topic, or of one a real-time cycle uses, looks at most
       twice and is then given the message by its writer: it never waits. Elsewhere, a
       large count means the writer publishes faster than the reader reads
   * - ``LOST``
     - Messages it lost: overwritten in the history of their writer before it read them
       (part two). A loss is never silent: it is counted here and said
   * - ``CYCLE``
     - What its loop is doing, read from left to right below

And the text under ``CYCLE``:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Part
     - What it says
   * - ``running``
     - The last cycle ran its step. Chapters 4, 7 and 9 add more words here
   * - ``500 Hz``
     - The rate of the schedule
   * - ``2041 steps``
     - Cycles that ran their step, so far
   * - ``0 held``
     - Cycles in which the step was not run on purpose (chapter 9, and part two)
   * - ``0 late``, ``0 skipped``
     - The two counters of the table above
   * - ``step 1.2 us (max 9 us)``
     - How long the last step took, and the longest one so far
   * - ``[drives the life cycle]``
     - This line is the thread that called ``run``: it runs no step of yours

The line of ``/motor:ros`` tells you something you did not know before: how long your
callbacks take, all together, each time the executor spins (``step``), and the worst case
so far (``max``). The program writes these figures in shared memory as it goes, without
system calls, and ``crom ps`` reads them without the program noticing. ``crom ps --json``
gives the same to a program, with how late the last cycle started and the latest start
besides (``last_late``, ``max_late``).

Publish an order and watch how the rate stays as regular:

.. code-block:: console

   $ ros2 topic pub -r 20 /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.5}}"

Now load the machine (a large build, for instance), let it run for a while and stop the
program with Ctrl-C: the latest start of its report (``max_late``) has grown, and ``crom
ps`` may have shown cycles ``late`` or ``skipped``. We will fix that in chapter 7 with real time. What matters now is
that **you see it**: CROM gives you the figure.

In Rust, Ada and TypeScript
===========================

This part of the book is written with ``rclcpp`` and ``rclpy``, because that is where most
ROS 2 nodes are. The activities themselves do not need them: a program in any language of
CROM can take a schedule for some of its code in the same way, without being a node and
without making a component. Where a fragment of the next chapters is only CROM, its tabs
show it in Rust and Ada too, and in TypeScript where it has it:

.. tab-set::
   :sync-group: language

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         // The component of the process: made the first time it is asked for.
         let me = crom::process::component()?;
         let every = Schedule::every(Duration::from_millis(2));
         let mut control = me.activity("control", every)?;
         control.step(ports, |ctx, ports| { /* the step */ Ok(()) })?;
         // The components, the activities, the chains: Rust takes three lists.
         let done = crom::run(&[me], vec![control, teleop, report], vec![])?;

   .. tab-item:: Ada
      :sync: ada

      .. code-block:: ada

         --  The step is the On_Step of a Crom.Activities.Step_Handler.
         Control.Create ("control", (Period => 0.002, others => <>), To_Control, Controlling'Access);
         Crom.Activities.Run
           (Crom.Activities.Activity_List'
              (Control'Unchecked_Access, Teleop'Unchecked_Access, Report'Unchecked_Access),
            Done);

      Each activity runs in a task CROM makes.

   .. tab-item:: TypeScript
      :sync: ts

      .. code-block:: typescript

         import { run } from '@crom/node';

         const control = run({ hz: 500 }, (cycle) => { /* the step */ });
         const report = run({ hz: 10, name: 'report' }, (cycle) => { /* the step */ });

      A TypeScript program that is not a component uses runs with a name: a thread of
      CROM keeps each rate, and every step runs in the thread of Node, one after another.
      Its components have activities, as in the other languages (chapter 12). There is no
      real time in TypeScript, as in Python.

Chapter 6 has the whole program in the five languages.

What still fails
================

This program has a rate, but it still carries a problem from chapter 1: if the teleop
dies, ``wanted`` keeps the last order and the motor keeps going. We fix it in chapter 5.

**What you learned:** activities of CROM inside a ROS 2 program, the executor of ROS 2
spinning in one of them, which thread runs what and how a run ends, what a schedule
guarantees (fixed instants without drift, late cycles skipped and not caught up) and its
three figures (late start, ``skipped``, ``late``), ``run`` and its report, and how to read
each activity in ``crom ps``.
