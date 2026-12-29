Activities and scheduling
#########################

A ROS 2 wall timer is enough for a status publisher whose messages can arrive a
little late. Choose a CROM activity when a loop must progress independently of
the node's callbacks, when you need to measure its timing under load, or when a
late cycle needs a defined reaction. A motor controller that runs every 2 ms
while a subscription processes incoming commands is a case for an activity.

Think of a C++ activity as a loop that CROM runs on a thread. It has a step
and a schedule that decides when to call that step. When you run several
activities, CROM normally gives each its own thread. Their steps can overlap,
even when the activities belong to the same component. On one CPU the
threads take turns. On different CPUs they can execute at the same time.
Use :ref:`CROM's state exchange <choose-state-exchange>` when the steps
share data.

.. _timer-or-activity:

What an activity adds to a timer
================================

.. list-table::
   :header-rows: 1
   :widths: 20 38 42

   * - Requirement
     - ROS 2 wall timer in C++
     - CROM periodic activity in C++
   * - Progress during a slow callback
     - A single-threaded executor runs one callback at a time. Callback groups
       and a multi-threaded executor can allow overlap. A separate executor can
       give the timer its own thread.
     - With separate activities for control and ROS callbacks, CROM manages
       the threads. A slow callback keeps the ROS activity busy while control
       remains eligible to run on its own schedule.
   * - Observe timing under load
     - ``rclcpp::TimerInfo`` provides the expected and actual call times.
       Collect duration, overruns and missed releases in application code or
       use tracing.
     - ``crom ps`` gives live counts. The :ref:`run report <api-run>` includes
       the largest start delay, longest step, skipped cycles and deadline misses.
   * - React to a late finish
     - The period releases the callback. The application measures completion
       and decides how to react.
     - Declare a completion deadline separately from the period. CROM counts
       misses and can :ref:`warn or stop after repeated misses <deadline-reactions>`.
   * - Schedule a thread on Linux
     - Set policy, priority and affinity on the thread that runs the executor.
       A timer shares that thread's scheduling policy with other work there.
     - Set the :doc:`real-time policy and CPU <ch07_real_time>` in the activity's
       schedule. CROM applies them and reports the real-time priority it obtained.

An independent thread removes contention for the executor, while CPU load and
shared resources can still delay it. For the ROS 2 side, see the
`callback group guide <https://github.com/ros2/ros2_documentation/blob/rolling/source/How-To-Guides/Using-callback-groups.rst>`__,
the `executor API <https://github.com/ros2/rclcpp/blob/rolling/rclcpp/include/rclcpp/executor.hpp>`__
and the `timer API <https://github.com/ros2/rclcpp/blob/rolling/rclcpp/include/rclcpp/timer.hpp>`__.

Make the change in a ROS 2 talker
=================================

Keep the ROS 2 publisher and let ``Talker`` own the periodic activity: in its
constructor, ``crom::Activity("talker", crom::hz(1.0), &Talker::publish, this)``
makes it call ``publish()`` once a second, and it is kept in a member. The package ``crom_ros2`` joins the two in one
program: ``crom::rclcpp::init`` starts CROM and ROS 2 at once, and
``crom::rclcpp::run(talker.activity(), talker)`` runs the activity and the node
together until Ctrl-C.

.. code-block:: cpp

   #include <string>

   #include "crom_ros2/rclcpp.hpp"  // CROM and rclcpp in one program
   #include "example_interfaces/msg/string.hpp"

   class Talker : public rclcpp::Node
   {
   public:
     Talker() : Node("timer_talker")
     {
       publisher_ = create_publisher<example_interfaces::msg::String>("chatter", 10);
       activity_ = crom::Activity("talker", crom::hz(1.0), &Talker::publish, this);
     }

     crom::Activity & activity() { return activity_; }

   private:
     void publish()
     {
       example_interfaces::msg::String message;
       message.data = "Hello World: " + std::to_string(++count_);
       RCLCPP_INFO(get_logger(), "Publishing: '%s'", message.data.c_str());
       publisher_->publish(message);
     }

     rclcpp::Publisher<example_interfaces::msg::String>::SharedPtr publisher_;
     int count_ = 0;
     crom::Activity activity_;
   };

   int main(int argc, char ** argv)
   {
     crom::rclcpp::init(argc, argv);  // CROM keeps Ctrl-C, ROS 2 gets --ros-args
     Talker talker;
     crom::rclcpp::run(talker.activity(), talker);
   }

Build the talker as shown in :doc:`ch02_getting_ready`. Run
``ros2 topic echo /chatter`` to see the sequence and ``crom ps`` to inspect
the activity's rate and timing counters while it runs. Press Ctrl-C to stop it.

There is no ``spin`` and no ``rclcpp::shutdown``: ``run`` spins the node for you, and
ROS 2 is shut down when the run ends with Ctrl-C. Link the program to
``crom_ros2::crom_ros2`` (``find_package(crom_ros2)``). This publisher has no callbacks
yet; the motor example below adds a subscription. In :doc:`ch07_real_time`, keep ROS
publication off the real-time step.

:ref:`Activity and Schedule <api-scheduling>` · :ref:`Run and report <api-run>`

Going deeper into periodic activities
=====================================

A motor with a subscription
---------------------------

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

         #include "crom_ros2/rclcpp.hpp"
         #include "geometry_msgs/msg/twist.hpp"

         using namespace std::chrono_literals;

         // What the callback and the control loop share.
         std::atomic<double> wanted{0.0};
         double speed = 0.0;

         // The callback of the subscription, as always.
         void on_order(const geometry_msgs::msg::Twist & msg)
         {
           wanted = msg.linear.x;
         }

         // The step of control: one turn of the control loop.
         void control_step(crom::Cycle &)
         {
           const double most = 2.0 * 0.002;  // at most 2 m/s²
           speed += std::clamp(wanted.load() - speed, -most, most);
         }

         int main(int argc, char ** argv)
         {
           // CROM and ROS 2 at once: CROM takes Ctrl-C, ROS 2 gets --ros-args.
           crom::rclcpp::init(argc, argv);

           // The node, as always.
           auto node = std::make_shared<rclcpp::Node>("motor_bridge");
           auto sub = node->create_subscription<geometry_msgs::msg::Twist>(
             "/cmd_vel", 10, on_order);

           // The control loop, every 2 ms.
           crom::Activity control("control", crom::every(2ms), control_step);

           // The activity and the node, until Ctrl-C.
           const auto reports = crom::rclcpp::run(control, node);
           const auto & r = reports.activities[0];
           std::cout << r.steps << " steps, " << r.skipped << " skipped, "
                     << "latest start " << r.max_late.count() / 1000 << " us\n";
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         import crom
         from crom_ros2 import rclpy as crom_rclpy
         from geometry_msgs.msg import Twist
         import rclpy

         # What the callback and the control loop share.
         wanted = 0.0
         speed = 0.0


         def on_order(msg):
             """The callback of the subscription, as always."""
             global wanted
             wanted = msg.linear.x


         def control_step(cycle):
             """The step of control: one turn of the control loop."""
             global speed
             most = 2.0 * 0.002  # at most 2 m/s²
             speed += min(max(wanted - speed, -most), most)


         def main():
             # The node, as always.
             node = rclpy.create_node('motor_bridge')
             sub = node.create_subscription(Twist, '/cmd_vel', on_order, 10)

             # The control loop, every 2 ms.
             control = crom.activity('control', control_step, period=0.002)

             # The activity and the node, until Ctrl-C.
             reports = crom_rclpy.run(control, node)
             r = reports.activities[0]
             print(f'{r.steps} steps, {r.skipped} skipped')


         if __name__ == '__main__':
             # CROM and ROS 2 at once: CROM takes Ctrl-C, ROS 2 gets --ros-args.
             crom_rclpy.init()
             main()

``crom::rclcpp::init`` (``crom_rclpy.init()``) comes first: it starts CROM, which takes
Ctrl-C and the arguments of the program so that every activity stops in order, and then
ROS 2, which gets its own arguments (``--ros-args``).

Two things are new:

- **Activities.** An activity is a *step* plus *when* it runs: its *schedule*. CROM calls
  the step, each time in a thread it makes for that activity. You do not write the thread,
  the loop or the wait. Here there is one, ``control``, the loop. The step is a plain
  function, written before ``main``, and ``crom::hz(100.0)`` and ``crom::every(2ms)`` are
  the two ways of saying a rate.
- **run.** ``crom::rclcpp::run(control, node)`` (``crom_rclpy.run`` in Python) takes the
  activities and the nodes, in any order, and runs them until one activity ends (the
  others end with it) or until Ctrl-C. When it returns, it gives a report of each
  activity, in the order you gave them.

The node needs no activity of its own: ``run`` spins its executor in a thread of CROM,
so each callback runs **when its message arrives**, as in any ROS 2 program, outside the
steps of ``control`` and with no polling. The callbacks and ``control`` run in different
threads, but they still compete for the CPUs available to the process. Here they exchange a single number
(``wanted``). To exchange a group of fields together, see :ref:`shared-state`.

.. note::

   If you want the callbacks inside a schedule of CROM instead, never between two turns,
   give ``run`` an activity that spins the node:
   ``crom::rclcpp::run(control, crom::rclcpp::spin_at(node, crom::hz(100.0)))``
   (``crom_rclpy.spin_at(node, hz=100.0)`` in Python). Its callbacks then wait for its
   next turn. Running when they arrive is the default.

Who runs what
-------------

It is worth being precise about threads, because this is where a node and a program with
CROM differ:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Thread
     - What runs in it
   * - One worker per activity
     - The step of that activity. CROM makes each worker when ``run``
       starts, wakes it at each instant of its schedule, and stops and joins it when the
       run ends. In :doc:`real-time scheduling <ch07_real_time>`, CROM also gives it its real-time priority.
   * - The thread that calls ``run`` (your ``main``)
     - It stays inside ``run`` until the run ends, and it runs no step (unless the run has
       a single activity, or one asks for it: :doc:`chains and activities <ch12_sequences>`). A hundred times
       per second it looks at what is asked of the program from outside (:doc:`the lifecycle chapter <ch09_life_cycle>`: its
       life cycle), and it runs your code for those changes, if you give any. It also
       takes Ctrl-C.
   * - One more of CROM, for the whole process
     - It watches for a step that does not end (:doc:`deadlines and reactions <ch04_deadlines>`). It sleeps until the next
       instant a step could be stuck, and a new step with a shorter limit wakes it, so it
       costs nothing while all is well. It runs none of your code and never has real-time
       priority.
   * - One more of CROM for the executor of ROS 2
     - ``run`` spins the executor of your nodes here: your *callbacks* run in it, when
       their messages arrive. It has no schedule and no life cycle; ``crom ps`` shows it
       as ``serving`` (``/motor:rclcpp``, ``rclpy`` in Python). When the run ends it stops
       after the activities, so no callback runs after ``run`` returns.
   * - The threads of ROS 2
     - Whatever ``rclcpp``, ``rclpy`` and the middleware make for themselves keep working
       as they did.

Each of these threads answers when it starts: ready, or failed and why. If one cannot be
made (the system refuses another thread, say), ``run`` returns that error and every thread
already made ends: a program never goes on half started, and nothing that watches fails in
silence.

So you never create, prioritize or join a thread, and there is still exactly one place
where each piece of your code runs. Before ``run`` and after it, the program is yours as in
any ``main``.

How a run ends:

- **One activity ends, and the others end with it.** An activity ends when its step asks
  for it (``cycle.stop()``), or for the reasons of :doc:`deadlines and reactions <ch04_deadlines>`. No activity is left running
  alone.
- **Ctrl-C** (SIGINT, and SIGTERM too). The step in progress of each activity finishes,
  the activities stop in order and ``run`` returns. A second signal ends the process as
  usual.
- **A step throws.** The run ends, and the exception leaves ``run`` once everything has
  stopped.

.. note::

   ``crom::rclcpp::init`` starts ROS 2 without its own signal handlers, because CROM
   takes Ctrl-C, as said above. ROS 2 is shut down for you when CROM stops (Ctrl-C, or
   ``crom::shutdown()``) and the run returns, or when the program exits. A run that ends
   because an activity ended leaves ROS 2 up, so ``main`` can still use its nodes. In
   Python, call ``crom_rclpy.run`` from the main thread, which is where the interpreter
   takes signals. ``crom_ros2`` exists for C++ and Python, the languages of the ROS 2
   client libraries; Rust, Ada and TypeScript programs have no ROS 2 node to spin.

You did not have to create anything else. CROM groups the activities of your program
under the name of the executable (in Python, the name of the script, without ``.py``): if
it is called ``motor``, the activity is ``/motor:control`` in ``crom ps``. In the graph of
ROS 2 your program keeps its node ``motor_bridge`` and shows one more, ``/motor``: the
process, which says on ``/rosout`` what its activities log (``crom::info(...)``,
``crom.info(...)``: :doc:`ch08_watching`).

What the schedule guarantees
----------------------------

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

**Whole missed periods are skipped.** Suppose a step takes 5 ms once:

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
       the processor was busy with something else (:doc:`real-time scheduling <ch07_real_time>`)
     - ``cycle.late()`` in the step (``cycle.late``), ``max_late`` in the report,
       ``crom trace stats`` (:doc:`monitoring <ch08_watching>`)
   * - ``skipped``
     - Instants that went by whole because a step of this same activity was still running
     - ``crom ps``, ``skipped`` in the report
   * - ``late``
     - Cycles that **finished** after their deadline, which is counted from the instant
       the cycle had to start. With no deadline of its own, the deadline is the period
       (:doc:`deadlines and reactions <ch04_deadlines>`)
     - ``crom ps``, ``deadline_misses`` in the report

They are related, but they are not the same. A cycle can start on time and finish late (a
slow step). It can start late and still finish in time (a short step and a generous
deadline). And a late start eats the deadline: the cycle of instant 4 above started at 5,
so with a deadline of 1 ms it had already missed it before running.

The report also has ``name`` (what ran: ``/motor:control`` for an activity, ``/talker``
for the schedule of a component, ``/component:chain.name`` for a chain), ``steps`` (how
many steps ran), ``held`` (cycles whose step did not run because a contract broke),
``withheld`` (cycles given to the life cycle: a transition, a change of parameters, work in
quiet), ``max_step`` (the longest one), ``budget_overruns`` (:doc:`deadlines and reactions
<ch04_deadlines>`) and ``allocations`` (:doc:`real-time scheduling <ch07_real_time>`).

**One origin for the whole run.** The threads of a run are let go together, and that
instant is the origin every periodic activity and chain of the run counts its periods
from. Activities of the same rate fire together, and harmonic rates (10 and 50 Hz) fall on
the same instants. To stagger one, give it an **offset**, less than its period and only with
a clock: ``crom::hz(5.0).offset(50ms)`` in C++, ``.offset(Duration::from_millis(50))`` in
Rust, ``offset=0.05`` in Python, ``offset`` in TypeScript, ``Offset => 0.05`` in Ada. Its
cycles then fall 50 ms after the shared instants. Across processes, the order tables of
the system file do the same with the machine's clock as the origin (:ref:`ordered-processes`).

**What the schedule does not promise.** It says when a cycle *should* start. Whether the
thread gets the processor at that instant depends on what else the machine is doing:
that is what real time is for (:doc:`real-time scheduling <ch07_real_time>`). And it does not make a step shorter.

.. note::

   Python keeps the schedule too, but it is never real time: expect a jitter of the order
   of a millisecond. And the interpreter runs the Python code of one thread at a time, so
   a long callback can delay a step of ``control`` in a way it cannot in C++.
   For a loop at 500 Hz that has to be exact, write that loop in C++. The ideas of every
   chapter are the same in both.

Read the timing report
----------------------

When a run ends, ``crom::run`` returns its report. The C++ motor example saves
that result and prints the control activity's step count, skipped cycles and
largest start delay after Ctrl-C. The report also records the stop reason. Use
``crom ps`` to see counters while the process runs. See :doc:`ch08_watching` for
the difference between delay at the start and duration of the step.

In Rust, Ada and TypeScript
---------------------------

This part of the book is written with ``rclcpp`` and ``rclpy``, because that is where most
ROS 2 nodes are. The activities themselves do not need them: a program in any language of
CROM can take a schedule for some of its code in the same way, without being a node and
without making a component. Where a fragment of a later chapters is only CROM, its tabs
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
      Its components have activities, as in the other languages. See :ref:`activities-components`. There is no
      real time in TypeScript, as in Python.

:ref:`activities-rates` has the whole program and its language variants.

What still fails
----------------

If teleoperation stops publishing, ``wanted`` still contains the last command.
Use a :ref:`freshness limit <shared-command-freshness>` to decide when the loop should brake.

.. _activities-rates:

Going deeper into independent activities and executors
======================================================

For a motor, let ROS callbacks run as their messages arrive, give control a 2 ms
period, and status publication a 10 Hz activity. If publication stalls, the slow report is
visible in its own timing data. If control starts late, check its start delay
and CPU interference. If control starts on time and finishes late, measure
the step itself. The :ref:`comparison with a timer <timer-or-activity>` explains
how to get these measurements in each model.

.. code-block:: cpp

   crom::Activity control("control", crom::every(2ms), control_step);
   crom::Activity report("report", crom::hz(10.0), report_step);
   crom::rclcpp::run(control, report, node);

Each step has a named function and a schedule; the node has none, its callbacks run
when their messages come. Give ``run`` your own executor instead of the node to keep
the rules of its callback groups. A CROM component can use the same activity
pattern with member functions, as shown below.

:ref:`Activity and Schedule <api-scheduling>`

.. _the-complete-program:

Publishing the state without touching the loop
----------------------------------------------

Keep ROS 2 publication on the slower report activity. It needs one coherent
sample of the latest motor state from the control activity. See :ref:`shared-state`
for the first example, then :ref:`shared-reporting` for the motor's publisher and
its complete ROS 2 node.

The same loop in a program that is not a node
---------------------------------------------

The loop does not need the ROS 2 node around it. ``motor`` in ``crom_examples`` is the same
control loop in a program that is neither a node nor a component, in the five languages
of CROM. A ``teleop`` activity stands for whoever gives the orders: it asks for 0.5 m/s
for two seconds and then goes silent, as a teleop that died would.

.. example:: run_process

.. code-block:: console

   $ ros2 run crom_examples run_process 30   # or run_process_cpp, _py, _ada, _ts
   Report 2: speed 0.20 m/s
   Report 3: speed 0.40 m/s
   Report 4: speed 0.50 m/s
   ...
   Report 22: speed 0.50 m/s
   Report 23: speed 0.30 m/s
   Report 24: speed 0.10 m/s
   Report 25: speed 0.00 m/s
   ...
   Stopped: 1450 control steps, 0 late

.. _and-the-multi-threaded-executor:

The motor climbs at 2 m/s², holds what was asked, and brakes by itself 0.2 s after the
last order. The :ref:`sharing comparison <choose-state-exchange>` explains the
choices for transferring orders between activities. If your ROS 2 callbacks run
on several threads, see :ref:`shared-ros-executors` for how that affects writers.

.. _activities-components:

Going deeper into activities inside a component
===============================================

There are two ways to give a C++ component application work. Calling
``schedule(...)`` creates one primary activity that calls the component's
overridden ``step()``. A plain component can also run with just its internal
lifecycle driver. That driver handles lifecycle work in the thread that
called ``crom::run``.

To run several steps independently, register each with ``activity(...)``.
Inside one component, a control step and a report can have different rates.
Register a member function per activity. The component owns both activities;
``crom::run`` starts them with their own schedules and their steps can overlap.

.. code-block:: cpp

   class Motor : public crom::Component
   {
   public:
     Motor() : crom::Component("motor")
     {
       activity("control", crom::every(std::chrono::milliseconds(2)), &Motor::control);
       activity("report", crom::hz(10.0), &Motor::report);
     }

   private:
     void control(crom::Cycle &) { /* update the control state */ }
     void report(crom::Cycle &) { /* read and report the published state */ }
   };

Declare each activity's inputs and outputs, and use the state transfer you saw
in :doc:`ch05_border` between their steps.

For steps that must run in a fixed order see :doc:`ch12_sequences`.

A fast loop and a slow one in the same component
------------------------------------------------

:ref:`Signatures by language <api-activity>`

A chain runs its steps in order on one thread. Use separate activities when
work at different rates must progress independently, such as a command at
500 Hz and a plan at 10 Hz. Declare every step with ``activity(...)`` in
that case. CROM rejects a run that combines a component's ``schedule(...)``
with named activities of the same component. Give each activity its own
schedule, inputs and outputs:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         base.activity(
           "control", crom::every(2ms).realtime(crom::Realtime::IfPermitted).inputs(encoders).outputs(motors),
           [&](crom::Cycle & cycle) {/* ... */});
         base.activity("plan", crom::hz(10.0).inputs(goal).outputs(path), [&](crom::Cycle & cycle) {/* ... */});
         crom::Activity rt("rt", crom::hz(200.0));
         rt.add(localizer, crom::Inputs(odom), [&](crom::Cycle & c) {localizer.predict(c);});
         const auto reports = crom::run(base, rt);

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         base.activity('control', follow, period=0.002, inputs=[pose], outputs=[motors])
         base.activity('plan', replan, hz=10.0, inputs=[goal], outputs=[path])
         fast = crom.Chain('fast', hz=200.0).add(localizer, predict, [odom]).add(controller, command, [pose], hz=100.0)
         reports = crom.run(base, fast)

Three things happen here:

- **An activity** is a step and its schedule, in a thread CROM makes, gives a priority to
  and stops. The component keeps every activity it made: you do not have to keep the
  handle. ``crom ps`` and ``crom trace`` show it as ``/base:control``.
- **A chain** (``rt``, ``fast``) is an activity with several steps of several components,
  in a fixed order, in one thread CROM makes.
- **``crom::run``** is given components, activities of the process and chains. It runs
  every activity each component made, and the chains, until one ends, and the others end
  with it. As in :doc:`periodic activities <ch03_first_loop>`, the thread that calls it looks after the life cycle and the
  parameters of each component, with no step of it in progress. A step that would start
  meanwhile is withheld by the lifecycle barrier, and counted as ``withheld``.

The ports an activity names (``inputs``, ``outputs``) and those given to the steps of a
chain are its own while it runs: its outputs are written only from its steps (anything else
is refused), and its inputs show, during each step, the picture of the beginning of **its**
cycle. A component with a single activity names nothing: all its ports are that activity's.
Nobody writes a thread, a lock or a barrier. The component has one life cycle, and all its
activities follow it: their steps run while the component is active. Use :doc:`ch05_border` to choose between ``Shared``, ``Mailbox`` and ``Guarded``.

:ex:`chain_on_ports` is a complete program: a driver that declares its schedule and
publishes ten times per second, and a chain at 5 Hz with the perception, woken too by the
data of its two inputs, both in one ``crom::run``.

.. example:: chain_on_ports

.. code-block:: console

   $ ros2 run crom_examples chain_on_ports
   $ crom ps
   $ crom lifecycle set /driver deactivate

``crom ps`` shows ``/driver`` and ``/perception``, each with its rate, and the chain the
perception runs in. Deactivating the driver stops it, with no step of it in progress while
it happens; the perception goes on, waking at its own rate.

What wakes an activity
----------------------

A clock is one way to wake an activity. Its schedule can also wake it on new data of its
inputs, on a request to a server it owns, or on a trigger that another activity of the
same component raises in its own thread. In :ex:`run_trigger_between` the planner plans ten times
per second and, when it has a new path, the follower runs at once:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         Planner() : crom::Component("planner"), path_ready_(trigger("path_ready"))
         {
           activity("plan", crom::hz(10.0).raises(path_ready_), &Planner::plan);  // path_ready_.raise()
           activity("follow", crom::on(path_ready_), &Planner::follow);           // no clock
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         self.path_ready = self.trigger('path_ready')
         self.activity('plan', self.plan, hz=10.0, raises=[self.path_ready])   # self.path_ready.raise_()
         self.activity('follow', self.follow, on=[self.path_ready])            # no clock

The other schedules are written the same way:

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Schedule (C++; Python)
     - The activity runs
   * - ``crom::on_new_data(chatter_1_, chatter_2_)``; ``on_new_data=[...]``
     - as soon as one of those inputs has new data, and sleeps while none comes
       (:ex:`listener_cpp`)
   * - ``crom::on_request(service_)``; ``on_request=[...]``
     - as soon as its server is asked (:ex:`add_two_ints_server_cpp`)
   * - ``crom::on(trigger)``; ``on=[...]``
     - as soon as another activity raises the trigger
   * - ``crom::hz(20.0).on(trigger).at_most(50.0)``
     - by its clock, and also on the trigger, at most fifty times per second
   * - ``crom::hz(30.0).in_calling_thread()``; ``in_calling_thread=True``
     - in the thread that calls ``run`` and not in one of CROM, for a library that wants
       the main thread (:ex:`run_calling_thread`). At most one activity of a run says so; a run
       of a single activity runs it there anyway

In C++ the steps can be methods of the component (``&Planner::plan``), as here. In Ada the
schedules with no clock are ``Crom.On_New_Data``, ``Crom.On_Request`` and
``Crom.On_Trigger``.

Change rates and wake on data without owning the port
-----------------------------------------------------

A C++ schedule can use ``hz_from`` to read a configured frequency each time
the component becomes active. Its declared ``hz`` sets the highest allowed
frequency. Use ``on_new_data_of`` to wake on an input owned elsewhere
and ``on_topics`` to wake by topic name. Declare an ``at_most`` rate
when the wake-up demand needs a bound for :doc:`ch14_system`. Waking on a port
does not transfer its ownership.

Look up these functions on the :ref:`generated Schedule types <api-scheduling>`.
