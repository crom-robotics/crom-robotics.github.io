1. What deterministic means, and what CROM brings to your node
##############################################################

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

What you have, and what CROM adds
=================================

With ROS 2 communication is solved: discovery, types, QoS, tools, visualization,
recordings. When your code runs is decided by the executor: when something arrives or a
timer expires, the callback is queued, and the executor runs it when its turn comes. For
many parts of a robot that is exactly what you want.

ROS 2 is a general-purpose system, and it leaves the timing of each application to the
application. For a control loop, a safety monitor or a chain sensor → filter → control,
that means some questions are yours to answer:

.. list-table::
   :header-rows: 1
   :widths: 45 55

   * - Question
     - How it is answered in a ROS 2 node
   * - How late did this callback start?
     - You measure it yourself
   * - How long did it take, and was that more than expected?
     - The same: you measure it and you publish it
   * - What happens when a slow callback meets the control timer?
     - With a single-threaded executor, control waits its turn; with a multi-threaded
       one, they run at once and what they share needs locks
   * - Is the data I use 10 ms old, or 2 s old?
     - You look at the stamp and decide what to do
   * - Can this loop run with real-time priority?
     - Yes: you create the thread and set up its scheduling yourself
   * - Does the failure show again if I play the recording?
     - If the callbacks run in the same order, which is not fixed

None of this is impossible. People do it, with care and with code of their own. CROM is
an extension of ROS 2 that brings that code with it: you declare the rate, the deadline
and the freshness you need, and CROM keeps them, watches them and shows them. Your node,
its topics and its tools stay as they are.

This is where each of the four meanings appears in the first part of the book:

.. list-table::
   :header-rows: 1
   :widths: 22 58 20

   * - Meaning
     - What you will do
     - Chapter
   * - Rate
     - Give a loop a schedule, and see from outside how it keeps it
     - 3
   * - Deadline
     - Declare it, and say what happens when it is missed
     - 4
   * - Coherent and fresh data
     - Pass data between the callbacks and the loop without locks, with one value for
       the whole step, and brake when the order is old
     - 5 and 6
   * - Repeatable
     - Play a recording with the programs in step with it
     - 10

Chapters 7, 8 and 9 add what a loop needs around that: real time, the tools to see what
happened, and a life cycle.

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

It works, and for many nodes it is all you need. A control loop asks a little more of each
of the four meanings:

- **Fresh data.** If the teleop dies, the node keeps the last order and the motor keeps
  going. Avoiding that takes a time stamp, a comparison and a decision.
- **Rate.** If another callback of the same executor takes 30 ms, the 2 ms timer waits
  30 ms, and you only know if you measure it.
- **Coherent data.** If you move the subscription to another thread so that it does not
  disturb, the last order needs a lock, and the control loop may end up waiting for that
  lock.
- **Deadline.** If you want real-time priority, the timer goes out to a thread of your
  own, with its scheduling set up and with care not to allocate memory in every turn.

In the next chapters you will turn this node into one that runs its control every 2 ms for
real, brakes by itself when the order is old, says so when it is late and can be seen from
outside, **without ceasing to be a ROS 2 node** and without writing a single thread.

**What you learned:** what "deterministic" means here (rate, deadline, coherent and fresh
data, repeatable), which of those questions each ROS 2 application answers on its own
today, and where CROM brings an answer to each of them in this part.
