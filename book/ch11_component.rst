11. The CROM component
######################

In the first part the activities belonged to your program: CROM grouped them under the
name of the executable, with no extra nodes in the graph, and the data came in and went
out through your ROS 2 node. A **CROM component** is the way to write, with CROM, a piece
of the system that **reads and writes topics itself**, and for which CROM takes care of
everything you saw in the first part and of the data as well.

A component is a node like any other. It appears in ``ros2 node list``, its topics are
seen with ``ros2 topic``, RViz draws them, the other nodes publish to it and read from it
as with any node, and ``ros2 lifecycle`` and ``ros2 param`` work on it. What changes is
inside.

The motor, as a component
=========================

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <algorithm>
         #include <chrono>

         #include "crom/crom.hpp"
         #include "crom/geometry_msgs/msg/twist_stamped.hpp"

         using namespace std::chrono_literals;

         int main()
         {
           crom::Component motor("motor");
           auto order = motor.connect<crom::geometry_msgs::msg::TwistStamped>("/cmd_vel");
           auto velocity = motor.connect_out<crom::geometry_msgs::msg::TwistStamped>("/motor/velocity");
           auto max_accel = motor.param("max_accel", 2.0);

           double speed = 0.0;
           crom::geometry_msgs::msg::TwistStamped state;
           const auto report = motor.run(
             crom::Schedule::every(2ms).deadline(1ms).realtime(crom::Realtime::IfPermitted),
             crom::Inputs(order),
             [&](crom::Cycle & cycle) {
               const auto * asked = order.get_fresh(200ms);   // nullptr if there is none, or it is older
               const double wanted = asked ? asked->twist.linear.x : 0.0;
               const double most = max_accel.get() * 0.002;
               speed += std::clamp(wanted - speed, -most, most);
               state.header.stamp = cycle.now().to_msg<crom::builtin_interfaces::msg::Time>();
               state.twist.linear.x = speed;
               velocity.set(state);
             });
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         import crom


         def main():
             Order = crom.message('geometry_msgs/msg/TwistStamped')
             Stamp = crom.message('builtin_interfaces/msg/Time')
             motor = crom.Component('motor')
             order = motor.connect(Order, '/cmd_vel')
             velocity = motor.connect_out(Order, '/motor/velocity')
             max_accel = motor.param('max_accel', 2.0)
             speed = 0.0

             def step(cycle):
                 nonlocal speed
                 asked = order.get_fresh(0.2)   # None if there is none, or it is older
                 wanted = asked.twist.linear.x if asked is not None else 0.0
                 most = max_accel.get() * 0.002
                 speed += min(max(wanted - speed, -most), most)
                 state = Order()
                 state.header.stamp = cycle.now.to_msg(Stamp)
                 state.twist.linear.x = speed
                 velocity.set(state)

             motor.run(step, period=0.002, deadline=0.001, inputs=[order])


         if __name__ == '__main__':
             main()

Compare it with ``ros2_with_crom``: there is no executor, no ``Shared`` at the border and
no stamp put by hand. And still you can command it with ``ros2 topic pub`` and look at it
with ``ros2 topic echo``, as before:

.. code-block:: console

   $ ros2 topic pub -r 20 /cmd_vel geometry_msgs/msg/TwistStamped "{twist: {linear: {x: 0.5}}}"
   $ ros2 topic echo /motor/velocity --field twist.linear.x
   $ ros2 node list
   /motor
   $ ros2 param set /motor max_accel 1.0

Inputs and outputs
==================

- ``connect`` opens a topic for reading (an input) and ``connect_out`` for writing (an
  output). There are no callbacks: the step reads when its time comes.
- ``get()`` gives the latest value (or nothing), ``get_fresh(age)`` only if it is recent
  enough, ``age()`` how old it is, and ``drain(f)`` every new value of every writer, in
  order.
- ``set(value)`` publishes. The value is written straight into shared memory.

What ``run`` gives
==================

``motor.run(schedule, inputs, step)`` is the activity of the first part, with more:

- **A picture of the inputs.** What each of the inputs given held when the cycle began is
  what ``get()`` gives during the whole step, whoever publishes meanwhile. Two reads in
  one step never contradict each other.
- **Freshness as a contract.** ``order.set_max_age(200ms)`` (``order.max_age = 0.2``) says
  that this input must have a value that recent, or the step does not run in that cycle:
  the cycle is **held** and counted (``held``). That is what you want for a component that
  must never work on old data. We do not use it here because the motor has to brake
  precisely when the order is old, and that is why it uses ``get_fresh``.
  ``.on_stale(reaction, n)`` in the schedule reacts after ``n`` cycles held in a row.
- Everything else from the first part: a rate without drift, the deadline, the reactions,
  real time, the trace, and the life cycle (one more argument, with the code of the
  transitions).

The threads are those of chapter 3. With ``run`` the step runs in the thread that calls it,
so the simplest component has no other thread at all. Chapter 12 shows components with
several activities, each in a thread CROM makes.

The same ideas in a program you can run: ``relay`` reads ``/chatter`` and writes what it
heard on ``/relay``, twice per second, and accepts data at most 2.5 s old.

.. example:: relay

.. code-block:: console

   $ ros2 run crom_examples relay
   $ ros2 run demo_nodes_cpp talker
   $ crom ps

Stop the talker: after 2.5 s the relay stops relaying, and ``held`` grows in ``crom ps``.
Start it again and the relay says how many cycles it held.

Why the data is now deterministic too
=====================================

- **Between components of the same machine, the data does not leave shared memory.** The
  daemon is not in the way: a large message is read where it is, without copying it, and
  whoever writes never waits for whoever reads.
- **The step sees what there was when the cycle began**, not what an executor delivered
  when it could.
- **The age is the real one.** The stamp is put by whoever publishes, with the clock of
  the domain, and freshness is judged with that same clock.
- **In a lockstep replay** (``--lockstep``, chapter 10), the data between components takes
  part in the fixed order too: each cycle sees exactly what those that ran before
  published.

What comes from a node on another machine, or from a node that is not a component, comes
in through the daemon (``cromd``), which writes it into shared memory. From there on it is
one more piece of data for the component, with its age.

Components and nodes, together
==============================

There is nothing to choose. One program can have a ROS 2 node and components, as in the
first part, and a system can have components, nodes or any mix of them: each part sees
the others. The usual shape of a robot is exactly that: drivers, perception,
visualization and tools as the ROS 2 nodes they already are, and components where time
matters.

**What you learned:** what a CROM component is, its inputs and outputs without callbacks,
``run`` with the picture of the inputs and freshness as a contract, and why the data is
deterministic too this way.
