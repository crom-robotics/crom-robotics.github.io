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

         int main(int argc, char ** argv)
         {
           // CROM takes Ctrl-C: it stops the activities in order.
           rclcpp::init(
             argc, argv, rclcpp::InitOptions(), rclcpp::SignalHandlerOptions::None);

           // The node, as always.
           auto node = std::make_shared<rclcpp::Node>("motor_bridge");
           std::atomic<double> wanted{0.0};
           auto sub = node->create_subscription<geometry_msgs::msg::Twist>(
             "/cmd_vel", 10,
             [&](const geometry_msgs::msg::Twist & msg) {wanted = msg.linear.x;});
           rclcpp::executors::SingleThreadedExecutor executor;
           executor.add_node(node);

           // The executor, on a schedule: a hundred times per second
           // it serves what waits.
           crom::Activity ros("ros", crom::Schedule::hz(100.0));
           ros.step(crom::Ports(), [&](crom::Cycle &) {
             executor.spin_some(0ms);
           });

           // The control loop, every 2 ms.
           double speed = 0.0;
           crom::Activity control("control", crom::Schedule::every(2ms));
           control.step(crom::Ports(), [&](crom::Cycle &) {
             const double most = 2.0 * 0.002;  // at most 2 m/s²
             speed += std::clamp(wanted.load() - speed, -most, most);
           });

           const auto reports = crom::run({&control, &ros});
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


         def main():
             # CROM takes Ctrl-C: it stops the activities in order.
             rclpy.init(
                 args=sys.argv, signal_handler_options=SignalHandlerOptions.NO)

             # The node, as always.
             node = rclpy.create_node('motor_bridge')
             wanted = 0.0

             def on_order(msg):
                 nonlocal wanted
                 wanted = msg.linear.x

             sub = node.create_subscription(Twist, '/cmd_vel', on_order, 10)
             executor = SingleThreadedExecutor()
             executor.add_node(node)

             # The executor, on a schedule: a hundred times per second
             # it serves what waits.
             def ros_step(cycle):
                 executor.spin_once(timeout_sec=0.0)

             # The control loop, every 2 ms.
             speed = 0.0

             def control_step(cycle):
                 nonlocal speed
                 most = 2.0 * 0.002  # at most 2 m/s²
                 speed += min(max(wanted - speed, -most), most)

             ros = crom.activity('ros', ros_step, hz=100.0)
             control = crom.activity('control', control_step, period=0.002)
             reports = crom.run([control, ros])
             rclpy.shutdown()
             r = reports.activities[0]
             print(f'{r.steps} steps, {r.skipped} skipped')


         if __name__ == '__main__':
             main()

Two things are new:

- **Activities.** An activity is one way of running: a *step*, which CROM calls according
  to a *schedule*. You do not write the thread, the loop or the wait. There are two here:
  ``control``, the loop, and ``ros``, which spins the executor of ROS 2.
- **run.** ``crom::run`` (``crom.run`` in Python) runs the activities until one of them
  ends (the others end with it) or until Ctrl-C. When it returns, it gives a report of
  each activity.

What matters about the ``ros`` activity is that the callbacks of your node run **in it**,
at its rate. If a callback takes 30 ms, ``ros`` is late. ``control`` never is, because it
runs somewhere else. The number they share (``wanted``) is all that crosses between them
for now. In chapter 5 we change it for something better.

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
     - The step of that activity, and nothing else. CROM creates the thread when ``run``
       starts, wakes it at each instant of its schedule, and stops and joins it when the
       run ends. In chapter 7, CROM also gives it its real-time priority.
   * - The thread that calls ``run`` (your ``main``)
     - It stays inside ``run`` until the run ends. It takes Ctrl-C and looks after the
       life cycle of the program (chapter 9). It runs no step.
   * - The threads of ROS 2
     - Whatever ``rclcpp``, ``rclpy`` and the middleware make for themselves keep working
       as they did. Your *callbacks*, though, run only where the executor spins: in the
       steps of ``ros``.

So you never create, prioritize or join a thread, and there is still exactly one place
where each piece of your code runs. Before ``run`` and after it, the program is yours as in
any ``main``.

.. note::

   ``rclcpp::init`` is told not to install its signal handlers
   (``SignalHandlerOptions::None``; ``SignalHandlerOptions.NO`` in Python) because CROM
   takes Ctrl-C: the step in progress of each activity finishes, the activities stop in
   order and ``run`` returns. Then you call ``shutdown`` yourself.

You did not have to create anything else. CROM groups the activities of your program
under the name of the executable: if it is called ``motor``, the activity is
``/motor:control`` in ``crom ps``. In the graph of ROS 2 nothing changes: your program still
has only its node ``motor_bridge``, with no extra nodes in ``ros2 node list``.

What the schedule guarantees
============================

``crom::Schedule::every(2ms)`` (``period=0.002`` in Python) means:

- The first cycle starts at once, and the next ones at **fixed instants**: 0, 2, 4, 6 ms…
  The error does not add up, whether a step takes more or less.
- If a step takes so long that it eats the next cycle, that cycle is **skipped** and
  counted (``skipped``). Late steps are not caught up in a burst: the schedule keeps its
  phase.
- Every start that comes late is measured. The report gives the latest start
  (``max_late``), the longest step (``max_step``) and how many steps there were.

``crom::Schedule::hz(500.0)`` (``hz=500.0``) is the same thing said in hertz.

.. note::

   Python keeps the schedule too, but it is never real time: expect a jitter of the order
   of a millisecond. For a loop at 500 Hz that has to be exact, write that loop in C++.
   The ideas of every chapter are the same in both.

Look at it from outside
=======================

With the program running, in another terminal:

.. code-block:: console

   $ crom ps
   COMPONENT       WHERE  PID     STATE  IN  OUT  SRV  CYCLE
   /motor          local  495188  alive  0   0    0    running: ... [drives the life cycle]
   /motor:control  local  495188  alive  0   0    0    running: 500 Hz, 2041 steps, 0 held, 0 late, 0 skipped, step 1.2 us (max 9 us)
   /motor:ros      local  495188  alive  0   0    0    running: 100 Hz, 408 steps, 0 held, 0 late, 0 skipped, step 3.5 us (max 61 us)

You see your program, ``/motor``, and its activities, each with its rate, how many steps it
has run and how late it has been. The first line is the thread that called ``run``. Now you
also know whether your callbacks are keeping up. Publish an order and watch how the rate
stays as regular:

.. code-block:: console

   $ ros2 topic pub -r 20 /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.5}}"

Now load the machine (a large build, for instance) and look again: the delays grow. We
will fix that in chapter 7 with real time. What matters now is that **you see it**:
before, you did not even have the figure.

What still fails
================

This program has a rate, but it still carries a problem from chapter 1: if the teleop
dies, ``wanted`` keeps the last order and the motor keeps going. We fix it in chapter 5.

**What you learned:** activities of CROM inside a ROS 2 program, the executor of ROS 2
spinning in one of them, which thread runs what, the schedule (``every``, ``hz``), ``run``
and its report, and ``crom ps`` showing each activity with its rate and its delays.
