1. What deterministic means, and what a node does not give you
###############################################################

A word with many meanings
=========================

"Deterministic" is used for different things. In this book it means four concrete things,
all of which can be measured:

#. **Rate.** The code that must run every 2 ms starts every 2 ms, at fixed instants,
   without drifting. And when it cannot, you know by how much it was late.
#. **Deadline.** Every execution has a maximum time to finish. When it takes longer,
   somebody finds out and something can be done about it: warn, stop the motor, go to a
   safe mode.
#. **Coherent and fresh data.** During one execution the code sees one version of each
   input (not one in the middle of the execution and another at the end), and it never
   acts on data older than what is accepted.
#. **Repeatable.** The same experiment, with the same input data, gives the same result
   again, whether the machine is more or less loaded.

None of the four depends on how messages travel. They depend on **when and in what order
your code runs**, and on what it sees when it runs.

What you have, and what is missing
==================================

With ROS 2 communication is solved: discovery, types, QoS, tools, visualization,
recordings. What your code does is decided by the executor: when something arrives or a
timer expires, the callback is queued, and the executor runs it when its turn comes. For
many parts of a robot that is exactly what you want.

For a control loop, a safety monitor or a chain sensor → filter → control, it leaves
several questions without an answer:

.. list-table::
   :header-rows: 1
   :widths: 45 55

   * - Question
     - With a typical ROS 2 node
   * - How late did this callback start?
     - You do not know, unless you measure it yourself
   * - How long did it take, and was that more than expected?
     - The same: you measure it and you publish it
   * - What happens when a slow callback meets the control timer?
     - With a single-threaded executor, control waits; with a multi-threaded one, you need
       locks
   * - Is the data I use 10 ms old, or 2 s old?
     - It depends on you looking at the stamp and deciding what to do
   * - Can this thread run with real-time priority?
     - Yes, if you create and configure the thread yourself
   * - Does the failure show again if I play the recording?
     - Only if the callbacks run in the same order, and nothing says they will

None of this is impossible. People do it, with a lot of care and a lot of code of their
own. The idea of CROM is that you do not have to write that code: you declare the rate,
the deadline and the freshness you need, and CROM keeps them, watches them and shows them.

An example you will recognize
=============================

A node that drives a motor from ``/cmd_vel``:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         class Motor : public rclcpp::Node
         {
         public:
           Motor() : Node("motor")
           {
             sub_ = create_subscription<geometry_msgs::msg::Twist>(
               "/cmd_vel", 10, [this](const geometry_msgs::msg::Twist & msg) {last_ = msg;});
             timer_ = create_wall_timer(2ms, [this] {drive(last_.linear.x);});
           }

         private:
           geometry_msgs::msg::Twist last_;
           rclcpp::Subscription<geometry_msgs::msg::Twist>::SharedPtr sub_;
           rclcpp::TimerBase::SharedPtr timer_;
         };

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         class Motor(Node):

             def __init__(self):
                 super().__init__('motor')
                 self.last = Twist()
                 self.sub = self.create_subscription(Twist, '/cmd_vel', self.on_order, 10)
                 self.timer = self.create_timer(0.002, self.on_timer)

             def on_order(self, msg):
                 self.last = msg

             def on_timer(self):
                 drive(self.last.linear.x)

It works, and in a demo it looks perfect. But:

- If the teleop dies, the node keeps the last order and the motor keeps going. Avoiding
  that takes a time stamp, a comparison and a decision.
- If another callback of the same executor takes 30 ms, the 2 ms timer waits 30 ms, and
  nobody finds out.
- If you move the subscription to another thread so that it does not disturb, the last
  order needs a lock, and the control loop may end up waiting for that lock.
- If you want real-time priority, you have to take the timer out to a thread of your own,
  set up its scheduling and make sure it does not allocate memory in every turn.

In the next chapters you will turn this node into one that runs its control every 2 ms for
real, brakes by itself when the order is old, says so when it is late and can be seen from
outside, **without ceasing to be a ROS 2 node** and without writing a single thread.

**What you learned:** what "deterministic" means here (rate, deadline, coherent and fresh
data, repeatable), and which questions a typical ROS 2 node leaves open.
