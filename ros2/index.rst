CROM and ROS 2
##############

CROM is an extension of ROS 2. It adds to a ROS 2 system a way to say **when** code runs
(rates, deadlines, real time), contracts on how old the data may be, and shared memory
between the parts of one machine. Everything it adds stays inside the ROS 2 world: the same
messages, the same graph, the same tools, the same conventions.

Nothing you have has to change. Your nodes, launch files, packages, recordings and
visualisations stay as they are. A robot can use CROM in one loop of one node, in a few
components, or in most of its software, and every part sees every other.

.. contents:: On this page
   :local:
   :depth: 1

Start inside the nodes you have
===============================

The first way to use CROM is inside an ordinary ``rclcpp`` or ``rclpy`` program. The node
keeps its subscriptions, publishers and parameters. You give CROM the code that has to run
on time, as an **activity**: a step and a schedule.

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Activity control(
           "control", crom::every(2ms).deadline(1ms).realtime(crom::Realtime::IfPermitted),
           [&](crom::Cycle & cycle) {/* ... */});
         crom::Activity ros("ros", crom::hz(100.0), [&] {executor.spin_some(0ms);});
         const auto reports = crom::run(control, ros);

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         ros = crom.activity('ros', ros_step, hz=100.0)
         control = crom.activity('control', control_step, period=0.002, deadline=0.001)
         reports = crom.run(control, ros)

There are two activities here, each a step and a schedule. ``control`` is the loop: it
runs every 2 ms, in a thread CROM makes, with a deadline that is watched. ``ros`` spins the executor of ROS 2, so the
callbacks of the node run in its steps, as they always did, a hundred times per second. A
slow callback delays ``ros`` and not ``control``.

What the program gains, without becoming anything else:

- a loop at a fixed rate, without drift, with late and skipped cycles counted;
- a deadline, and a reaction when it is missed too often (warn, deactivate, fault, stop);
- real-time scheduling asked for in the schedule, with the priority derived from the
  deadline (C++; Python is never real time);
- ``Shared`` and ``Mailbox`` to pass data between the callbacks and the loop without locks;
- a line per activity in ``crom ps``, and every step in ``crom trace``.

In the graph of ROS 2 nothing changes: the program still has only its own nodes. CROM sees
the program as one more component, called as the executable; ROS 2 does not see that one.

:ex:`ros2_with_crom` in :repo:`crom_examples` is a complete program in C++ and in Python
(:ex:`ros2_with_crom_py`, with ``rclpy``): a node that takes ``/cmd_vel``, and an activity that drives a simulated motor at 500 Hz and
brakes by itself when the last order is older than 0.2 s.

.. code-block:: console

   $ ros2 run crom_examples ros2_with_crom

The first part of :doc:`the Book <../book/index>` is about this way of using CROM, from
:doc:`../book/ch03_first_loop` on.

Then, the component
===================

Activities give your code its time. The data still reaches it through the callbacks of
ROS 2: it arrives when the executor delivers it, and your step decides whether it is recent
enough. That is how ROS 2 is meant to work, and for most of a robot it is what you want.

For the parts where the data has to be as predictable as the time (a controller, a safety
monitor, a chain sensor → filter → control), there is the **CROM component**. It reads and
writes its topics through CROM, and it is a node of the ROS 2 graph.

.. list-table::
   :header-rows: 1
   :widths: 24 38 38

   * -
     - Activities in a ROS 2 program
     - A CROM component
   * - What you write
     - Your ``rclcpp`` or ``rclpy`` node, plus the steps
     - The steps, and the inputs and outputs they use
   * - How data arrives
     - In the callbacks of the node
     - In a picture of the inputs, taken when each cycle begins
   * - Stale data
     - The step looks at the stamp and decides
     - A contract on the input: without recent data the step does not run
   * - Between programs of one machine
     - As your RMW carries it
     - In shared memory, with large messages read in place
   * - Replaying a recording
     - The loops repeat; the callbacks arrive when they arrive
     - The same run, in lockstep, for components whose own code is deterministic
   * - In ``ros2 node list``
     - The nodes the program had
     - One node per component

When to use each: start with activities, in the node you already have. Write a component
when a loop needs its inputs fresh by contract, when several steps must run in a fixed
order on the same data (a chain), or when a failure has to be reproduced from a recording.
A component that runs in one way overrides ``step()`` and says how in its constructor,
``schedule(crom::hz(10.0))`` or ``schedule(crom::on_new_data(scan_))``, and ``node.run()``
runs it, as the timer or the subscription of a ROS 2 node; one with several ways of running
has activities, made with ``component.activity(...)``, and ``crom::run(component)`` runs them
all. Both live
in the same system, and in the same graph. The second part of the Book starts at
:doc:`../book/ch11_component`.

One graph
=========

The ``cromd`` daemon connects a CROM system with ROS 2 nodes that use ``rmw_zenoh``, in both
directions. It is started by the first program that needs it: there is nothing to launch.

.. code-block:: text

        ROS 2 nodes                       one machine
   ┌──────────────────┐      ┌──────────────────────────────────────┐
   │ rviz2, nav2,     │      │  cromd ── shared memory ── component │
   │ ros2 cli, your   │◄────►│    │                    ├─ component │
   │ nodes (rmw_zenoh)│ Zenoh│    └── ROS 2 graph      └─ component │
   └──────────────────┘      └──────────────────────────────────────┘

- Every component **appears as a node**, with its publishers, subscriptions, services and
  actions. ``ros2 node list``, ``ros2 topic list|info|echo|hz`` and RViz work on it.
- Data flows **both ways, and only when needed**: a topic leaves the machine only while
  somebody outside subscribes to it. Between components of the same machine, the data never
  leaves shared memory.
- The daemon is not in the local data path. Components keep exchanging data if it stops;
  only the link with ROS 2 waits for it to come back.
- ``crom ps`` and ``crom graph`` list the ROS 2 nodes of the graph too, next to the
  components.

The ROS 2 side uses ``rmw_zenoh``: set ``RMW_IMPLEMENTATION=rmw_zenoh_cpp`` and start its
router, as in any system on that RMW (:doc:`../getting_started/index`).

**Hardware that speaks only DDS.** Some robot bases publish over DDS and cannot change.
``crom_dds_bridge`` is one process with an ``rclcpp`` node over DDS on one side and a CROM
component on the other. It passes the topics you name, in the direction you say, as the
bytes they travel in. It carries topics only: services and actions do not pass.

.. code-block:: console

   $ RMW_IMPLEMENTATION=rmw_fastrtps_cpp crom_dds_bridge --to-crom /odom /tf /tf_static --to-dds /cmd_vel

The same interfaces
===================

CROM uses the ``.msg``, ``.srv`` and ``.action`` definitions of ROS 2, with **the same type
identity** (the RIHS01 type hash): a ``sensor_msgs/msg/LaserScan`` is the same type on both
sides. The types of an interface package are generated once, when it is built, under their
ROS names: ``crom_sensor_msgs`` for ``sensor_msgs``, and so on. Your own interface packages
work the same way, with one call in CMake, and keep their ``rosidl`` generation for the
ROS 2 side.

In C++ the types of CROM live in ``crom::`` (``crom::geometry_msgs::msg::TwistStamped``), so
a program can use them next to those of ``rosidl``. Each one has its conversion:

.. code-block:: cpp

   #include "crom/ros/geometry_msgs/msg/twist_stamped.hpp"

   geometry_msgs::msg::TwistStamped theirs = crom::to_ros(ours);         // CROM -> ROS 2
   crom::geometry_msgs::msg::TwistStamped ours = crom::from_ros(theirs);  // ROS 2 -> CROM

Everything a node has
=====================

A CROM component offers what a ROS 2 node offers, and the tools of ROS 2 work on it.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - ROS 2
     - With CROM
   * - Topics
     - Any number of writers and readers, CROM components and ROS 2 nodes alike.
   * - Services
     - A ROS 2 client calls a service a component serves, and a component calls a service
       of a ROS 2 node. ``ros2 service list|call`` work on them.
   * - Actions
     - ``ros2 action send_goal`` drives a server written with CROM, and a CROM client asks
       a ROS 2 action server.
   * - Parameters
     - Typed and with limits. ``ros2 param list|get|set|describe|dump`` work, and so do
       ROS 2 parameter files: ``--ros-args --params-file file.yaml``.
   * - Command line
     - ``--ros-args -p name:=value``, ``-r __ns:=/robot1``, ``-r __node:=name`` and
       remapping (``-r chatter:=/robot/chatter``), resolved as ROS 2 resolves them.
   * - Life cycle
     - A managed component offers the ``lifecycle_msgs`` services and topic:
       ``ros2 lifecycle nodes|get|list|set`` and the lifecycle managers of ROS 2 work on it.
   * - TF
     - Transforms told by a component are seen by ``tf2_echo``, RViz and every node, and a
       component asks for the transforms ROS 2 nodes tell, ``/tf_static`` included. As in
       ``tf2``: interpolation, ``*`` between transforms and with the values of
       ``geometry_msgs``, ``tf.transform(msg, target)`` for a stamped message, and
       ``lookup_velocity``, checked against the answers of ``tf2`` itself. A lookup never
       waits, and each cycle sees the tree as it was when it began.
   * - Logging
     - To the console in the ROS 2 format and to ``/rosout``: ``rqt_console`` shows it.
   * - Recordings
     - MCAP with the ROS 2 profile: ``ros2 bag`` plays and inspects what CROM records, and
       CROM plays what ``ros2 bag`` records.
   * - Simulated time
     - While a simulator (or ``ros2 bag play --clock``) publishes ``/clock``, it is the time of
       every CROM component, with nothing to set.
   * - QoS
     - As in ``rmw_zenoh``: reliability, durability and depth apply, and no two profiles are
       incompatible. Deadline, lifespan and liveliness are announced and not applied, as
       in ``rmw_zenoh`` itself; CROM has its own for them, checked: ``max_age`` where a value
       is read, ``valid_for`` where it is written (announced to ROS 2 as the lifespan), and
       the lifeline of every writer. ``cromd`` says it once when a ROS 2 endpoint asks for
       them.
   * - Type descriptions
     - ``cromd`` answers ``get_type_description`` for every component, so the tools of ROS 2
       that ask for the definition of a type get it.

Every word of ROS 2 and its name in CROM, where it changes, is in
:doc:`From ROS 2 to CROM: the words <vocabulary>`.

.. toctree::
   :hidden:

   vocabulary

Three things to know when you come from a ROS 2 subscription:

- **A topic holds its latest value.** A reader that looks less often than the writer
  writes sees the newest message, not a backlog. That is what state needs (a scan, a
  velocity command). For events where every message counts, an output keeps its last
  messages and the reader drains them.
- **Services and actions have no callbacks.** A server looks at the requests in its step
  and answers them; a client asks with one call. When each request is served is decided by
  the schedule of the server.
- **Nothing is lost in silence.** Where a history overflows, the reader is told how many
  messages it lost (``SampleInfo.lost``, ``lost()``, the ``LOST`` column of ``crom ps``),
  and a value that does not decode is refused and counted, never taken in place of the one
  before.
- **A clock that comes from another machine is handled.** A ROS 2 node stamps with the
  clock of its own machine. When that clock is off, the daemon measures by how much and
  moves the stamps of the headers, so that ages and TF mean what they say. ``crom clock``
  lists it.

What CROM adds to a ROS 2 system
================================

- **Time you can declare**: loops at a fixed rate, deadlines with reactions, budgets, and
  real-time priorities derived from the deadlines. In your nodes, or in components.
- **Data with a contract**: a consistent picture of the inputs per cycle, and inputs that
  say how old their value may be.
- **Shared-memory transport between local components**, with large messages read in place
  (Rust, C++ and Python), and a writer that never waits for its readers.
- **Tools that show the real schedule**: ``crom ps``, ``crom top``, ``crom graph``,
  ``crom why`` and ``crom trace`` read rates, ages, lateness and traces from shared memory,
  without subscribing to anything. They list the ROS 2 nodes of the graph too.
- **A system that is checked before it starts**: ``crom check`` asks every program what it
  declares and says whether they fit together, in data and in time.
- **What the system does when a part fails**, declared in one file: modes, restarts, a
  black box.
- **From the desk to the robot**: ``crom deploy`` installs a workspace on a robot and runs
  it as a service; ``crom security`` turns on mutual TLS for the ``rmw_zenoh`` network.
- **More languages for the same graph**: Rust, C++, Python, Ada and TypeScript (for Node),
  with the same model, and a C interface for any other language.

:doc:`../critical/index` explains each guarantee in detail.

Code examples
=============

Ten programs of growing complexity, each written for ROS 2 and then for CROM, in C++ and in Python. The CROM version is not a literal translation: it uses what CROM has (a step and the schedule its component declares, inputs read in the step, servers without callbacks, ``crom::run`` for several components together, and activities only where one component runs in several ways). Every program here was built and run as it is shown, on ROS 2 Rolling; the output is the real one, cut with ``...`` where it was long. Each program is one file: the ``Run`` lines call them from a package of their own, ``crom_web_cpp`` for C++ and ``crom_web_py`` for Python, which you make as in :doc:`../getting_started/index` with these files in it.

A node that exists and does nothing
-----------------------------------

The program lives until Ctrl-C. In ROS 2 ``spin`` keeps it alive; in CROM, ``crom::run`` of a component with nothing to run: it stays alive, as one more node (serving its parameter services), until it is asked to stop. ``crom::init`` takes Ctrl-C and SIGTERM for an orderly end.

.. rubric:: ROS 2

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <memory>

         #include "rclcpp/rclcpp.hpp"

         int main(int argc, char ** argv)
         {
           rclcpp::init(argc, argv);
           auto node = std::make_shared<rclcpp::Node>("idle");
           rclcpp::spin(node);  // until Ctrl-C
           rclcpp::shutdown();
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import rclpy
         from rclpy.executors import ExternalShutdownException


         def main():
             try:
                 with rclpy.init():
                     node = rclpy.create_node('idle')
                     rclpy.spin(node)  # until Ctrl-C
             except (KeyboardInterrupt, ExternalShutdownException):
                 pass


         if __name__ == '__main__':
             main()


Run:

.. code-block:: bash

   ros2 run ros2_web_cpp ex01_idle        # Ctrl-C to end
   ros2 run ros2_web_py ex01_idle.py

Output (C++, on Ctrl-C):

.. code-block:: text

   [INFO] [1798190510.868233701] [rclcpp]: signal_handler(signum=2)

.. rubric:: CROM

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include "crom/crom.hpp"

         int main(int argc, char ** argv)
         {
           crom::init(argc, argv);
           crom::Component node("idle");
           crom::run(node);  // no activity: alive until Ctrl-C
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import crom

         if __name__ == '__main__':
             crom.init()
             crom.run(crom.Component('idle'))  # no activity: alive until Ctrl-C


Run:

.. code-block:: bash

   ros2 run crom_web_cpp ex01_idle
   ros2 run crom_web_py ex01_idle.py

CROM writes nothing on Ctrl-C: the process stays alive meanwhile and ends with code 0.

A message every half second
---------------------------

Two variants: with a loop of its own, and with a timer. ``RCLCPP_INFO`` / ``get_logger().info()`` is ``component.info()`` in CROM: the same format on the console, and to ``/rosout`` too. In C++ ``info()`` takes a printf-like format.

.. rubric:: ROS 2, with a loop

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <memory>

         #include "rclcpp/rclcpp.hpp"

         int main(int argc, char ** argv)
         {
           rclcpp::init(argc, argv);
           auto node = std::make_shared<rclcpp::Node>("hello");

           rclcpp::Rate rate(2.0);  // 2 Hz: every half second
           int count = 0;
           while (rclcpp::ok()) {
             RCLCPP_INFO(node->get_logger(), "Hello %d", ++count);
             rate.sleep();
           }
           rclcpp::shutdown();
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import time

         import rclpy
         from rclpy.executors import ExternalShutdownException


         def main():
             try:
                 with rclpy.init():
                     node = rclpy.create_node('hello')
                     count = 0
                     while rclpy.ok():
                         count += 1
                         node.get_logger().info(f'Hello {count}')
                         time.sleep(0.5)
             except (KeyboardInterrupt, ExternalShutdownException):
                 pass


         if __name__ == '__main__':
             main()


Run:

.. code-block:: bash

   ros2 run ros2_web_cpp ex02_loop
   ros2 run ros2_web_py ex02_loop.py

Output (C++):

.. code-block:: text

   [INFO] [1798190525.573614824] [hello]: Hello 1
   [INFO] [1798190526.073682774] [hello]: Hello 2
   [INFO] [1798190526.573822517] [hello]: Hello 3
   [INFO] [1798190527.073747690] [hello]: Hello 4
   ...

.. rubric:: ROS 2, with a timer

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <chrono>
         #include <memory>

         #include "rclcpp/rclcpp.hpp"

         using namespace std::chrono_literals;

         int main(int argc, char ** argv)
         {
           rclcpp::init(argc, argv);
           auto node = std::make_shared<rclcpp::Node>("hello");

           int count = 0;
           auto timer = node->create_wall_timer(
             500ms, [&]() {RCLCPP_INFO(node->get_logger(), "Hello %d", ++count);});

           rclcpp::spin(node);
           rclcpp::shutdown();
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import rclpy
         from rclpy.executors import ExternalShutdownException


         def main():
             try:
                 with rclpy.init():
                     node = rclpy.create_node('hello')
                     count = 0

                     def say_hello():
                         nonlocal count
                         count += 1
                         node.get_logger().info(f'Hello {count}')

                     node.create_timer(0.5, say_hello)
                     rclpy.spin(node)
             except (KeyboardInterrupt, ExternalShutdownException):
                 pass


         if __name__ == '__main__':
             main()


Run:

.. code-block:: bash

   ros2 run ros2_web_cpp ex02_timer
   ros2 run ros2_web_py ex02_timer.py

Output (Python):

.. code-block:: text

   [INFO] [1798190551.304761109] [hello]: Hello 1
   [INFO] [1798190551.800868923] [hello]: Hello 2
   [INFO] [1798190552.301131423] [hello]: Hello 3
   [INFO] [1798190552.800686044] [hello]: Hello 4
   ...

.. rubric:: CROM, with a loop

``crom::Rate`` sleeps until the next fixed instant, without drift, and ``crom::ok()`` turns false with Ctrl-C (the wait wakes at once).

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include "crom/crom.hpp"

         int main(int argc, char ** argv)
         {
           crom::init(argc, argv);
           crom::Component node("hello");

           crom::Rate rate(2.0);  // 2 Hz: every half second, without drift
           int count = 0;
           while (crom::ok()) {
             node.info("Hello %d", ++count);
             rate.sleep();
           }
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import crom


         def main():
             node = crom.Component('hello')
             rate = crom.Rate(2.0)  # 2 Hz: every half second, without drift
             count = 0
             while crom.ok():
                 count += 1
                 node.info(f'Hello {count}')
                 rate.sleep()


         if __name__ == '__main__':
             crom.init()
             main()


Run:

.. code-block:: bash

   ros2 run crom_web_cpp ex02_loop
   ros2 run crom_web_py ex02_loop.py

Output (C++):

.. code-block:: text

   [INFO] [1798190890.197157032] [hello]: Hello 1
   [INFO] [1798190890.695481910] [hello]: Hello 2
   [INFO] [1798190891.195156652] [hello]: Hello 3
   [INFO] [1798190891.695230701] [hello]: Hello 4
   ...

.. rubric:: CROM, with a timer

The timer of CROM is a cycle: the class overrides ``step()``, and ``run`` calls it at 2 Hz at fixed instants, counts late and skipped cycles, and ``crom ps`` shows them.

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include "crom/crom.hpp"

         class Hello : public crom::Component
         {
         public:
           Hello()
           : crom::Component("hello") {}

           // Its step: what it does in each cycle of run().
           void step(crom::Cycle &) override {info("Hello %d", ++count_);}

         private:
           int count_ = 0;
         };

         int main(int argc, char ** argv)
         {
           crom::init(argc, argv);
           Hello node;
           node.run(crom::hz(2.0));  // until Ctrl-C
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import crom


         class Hello(crom.Component):

             def __init__(self):
                 super().__init__('hello')
                 self.count = 0

             def step(self, cycle):
                 """What it does in each cycle of run()."""
                 self.count += 1
                 self.info(f'Hello {self.count}')


         if __name__ == '__main__':
             crom.init()
             Hello().run(hz=2.0)  # until Ctrl-C


Run:

.. code-block:: bash

   ros2 run crom_web_cpp ex02_timer
   ros2 run crom_web_py ex02_timer.py

Output (Python):

.. code-block:: text

   [INFO] [1798194756.974221332] [hello]: Hello 1
   [INFO] [1798194757.474111619] [hello]: Hello 2
   [INFO] [1798194757.974107824] [hello]: Hello 3
   [INFO] [1798194758.474075502] [hello]: Hello 4
   [INFO] [1798194758.974151585] [hello]: Hello 5
   [INFO] [1798194759.474112644] [hello]: Hello 6
   ...
   [INFO] [1798194760.474093772] [hello]: Hello 8

A node that publishes with a timer
----------------------------------

In CROM the class derives from ``crom::Component``, the output is a member connected in the constructor (as the ``SharedPtr`` of the publisher in ROS 2), and the timer is its **step**: ``step()``, which ``run(crom::hz(2.0))`` calls at 2 Hz.

.. rubric:: ROS 2

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <chrono>
         #include <memory>
         #include <string>

         #include "rclcpp/rclcpp.hpp"
         #include "std_msgs/msg/string.hpp"

         using namespace std::chrono_literals;

         class Talker : public rclcpp::Node
         {
         public:
           Talker()
           : Node("talker")
           {
             publisher_ = create_publisher<std_msgs::msg::String>("chatter", 10);
             timer_ = create_wall_timer(500ms, std::bind(&Talker::publish, this));
           }

         private:
           void publish()
           {
             std_msgs::msg::String message;
             message.data = "Hello World: " + std::to_string(++count_);
             RCLCPP_INFO(get_logger(), "Publishing: '%s'", message.data.c_str());
             publisher_->publish(message);
           }

           rclcpp::Publisher<std_msgs::msg::String>::SharedPtr publisher_;
           rclcpp::TimerBase::SharedPtr timer_;
           int count_ = 0;
         };

         int main(int argc, char ** argv)
         {
           rclcpp::init(argc, argv);
           rclcpp::spin(std::make_shared<Talker>());
           rclcpp::shutdown();
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import rclpy
         from rclpy.executors import ExternalShutdownException
         from rclpy.node import Node
         from std_msgs.msg import String


         class Talker(Node):

             def __init__(self):
                 super().__init__('talker')
                 self.publisher = self.create_publisher(String, 'chatter', 10)
                 self.timer = self.create_timer(0.5, self.publish)
                 self.count = 0

             def publish(self):
                 self.count += 1
                 message = String(data=f'Hello World: {self.count}')
                 self.get_logger().info(f"Publishing: '{message.data}'")
                 self.publisher.publish(message)


         def main():
             try:
                 with rclpy.init():
                     rclpy.spin(Talker())
             except (KeyboardInterrupt, ExternalShutdownException):
                 pass


         if __name__ == '__main__':
             main()


Run:

.. code-block:: bash

   ros2 run ros2_web_cpp ex03_publisher
   ros2 run ros2_web_py ex03_publisher.py

Output (C++):

.. code-block:: text

   [INFO] [1798190563.761944650] [talker]: Publishing: 'Hello World: 1'
   [INFO] [1798190564.261957929] [talker]: Publishing: 'Hello World: 2'
   [INFO] [1798190564.761917414] [talker]: Publishing: 'Hello World: 3'
   [INFO] [1798190565.261922422] [talker]: Publishing: 'Hello World: 4'
   ...

.. rubric:: CROM

One way of running: the class overrides ``step()`` and ``run(crom::hz(2.0))`` calls it at 2 Hz at fixed instants, with no timer and no callback.

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <string>

         #include "crom/crom.hpp"
         #include "crom/std_msgs/msg/string.hpp"

         using crom::std_msgs::msg::String;

         class Talker : public crom::Component
         {
         public:
           Talker()
           : crom::Component("talker")
           {
             chatter_ = connect_out<String>("/chatter");
           }

           // Its step: what it does in each cycle of run().
           void step(crom::Cycle &) override
           {
             String message;
             message.data = "Hello World: " + std::to_string(++count_);
             info("Publishing: '%s'", message.data.c_str());
             chatter_.set(message);
           }

         private:
           crom::Out<String> chatter_;
           int count_ = 0;
         };

         int main(int argc, char ** argv)
         {
           crom::init(argc, argv);
           Talker talker;
           talker.run(crom::hz(2.0));  // until Ctrl-C
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import crom

         String = crom.message('std_msgs/msg/String')


         class Talker(crom.Component):

             def __init__(self):
                 super().__init__('talker')
                 self.chatter = self.connect_out(String, '/chatter')
                 self.count = 0

             def step(self, cycle):
                 """What it does in each cycle of run()."""
                 self.count += 1
                 message = String(data=f'Hello World: {self.count}')
                 self.info(f"Publishing: '{message.data}'")
                 self.chatter.set(message)


         if __name__ == '__main__':
             crom.init()
             Talker().run(hz=2.0)  # until Ctrl-C


Run:

.. code-block:: bash

   ros2 run crom_web_cpp ex03_publisher
   ros2 run crom_web_py ex03_publisher.py

Output (C++):

.. code-block:: text

   [INFO] [1798194773.643614966] [talker]: Publishing: 'Hello World: 1'
   [INFO] [1798194774.143472727] [talker]: Publishing: 'Hello World: 2'
   [INFO] [1798194774.643544961] [talker]: Publishing: 'Hello World: 3'
   [INFO] [1798194775.143448934] [talker]: Publishing: 'Hello World: 4'
   [INFO] [1798194775.643489222] [talker]: Publishing: 'Hello World: 5'
   [INFO] [1798194776.143450497] [talker]: Publishing: 'Hello World: 6'
   ...
   [INFO] [1798194777.643489866] [talker]: Publishing: 'Hello World: 9'

A node that subscribes to a topic
---------------------------------

In CROM there is no subscription callback: the input is read in the step. The component runs without a clock (``on_new_data``): its thread sleeps until data comes, and then ``drain`` hands over every new message. Run with the publisher of the previous example.

.. rubric:: ROS 2

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <functional>
         #include <memory>

         #include "rclcpp/rclcpp.hpp"
         #include "std_msgs/msg/string.hpp"

         using std::placeholders::_1;

         class Listener : public rclcpp::Node
         {
         public:
           Listener()
           : Node("listener")
           {
             subscription_ = create_subscription<std_msgs::msg::String>(
               "chatter", 10, std::bind(&Listener::on_message, this, _1));
           }

         private:
           void on_message(const std_msgs::msg::String & message)
           {
             RCLCPP_INFO(get_logger(), "I heard: '%s'", message.data.c_str());
           }

           rclcpp::Subscription<std_msgs::msg::String>::SharedPtr subscription_;
         };

         int main(int argc, char ** argv)
         {
           rclcpp::init(argc, argv);
           rclcpp::spin(std::make_shared<Listener>());
           rclcpp::shutdown();
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import rclpy
         from rclpy.executors import ExternalShutdownException
         from rclpy.node import Node
         from std_msgs.msg import String


         class Listener(Node):

             def __init__(self):
                 super().__init__('listener')
                 self.subscription = self.create_subscription(String, 'chatter', self.on_message, 10)

             def on_message(self, message):
                 self.get_logger().info(f"I heard: '{message.data}'")


         def main():
             try:
                 with rclpy.init():
                     rclpy.spin(Listener())
             except (KeyboardInterrupt, ExternalShutdownException):
                 pass


         if __name__ == '__main__':
             main()


Run:

.. code-block:: bash

   ros2 run ros2_web_cpp ex03_publisher &
   ros2 run ros2_web_cpp ex04_subscriber

Output (C++):

.. code-block:: text

   [INFO] [1798190564.762323090] [listener]: I heard: 'Hello World: 3'
   [INFO] [1798190565.262373888] [listener]: I heard: 'Hello World: 4'
   [INFO] [1798190565.762285046] [listener]: I heard: 'Hello World: 5'
   [INFO] [1798190566.262361864] [listener]: I heard: 'Hello World: 6'
   ...

.. rubric:: CROM

The step runs when ``/chatter`` brings data, without a clock: the component says so in its constructor, ``schedule(crom::on_new_data(chatter_))`` (in Python ``self.schedule(on_new_data=self.chatter)``), because only the component knows its input. ``run()`` runs that schedule until Ctrl-C. It is the component's one cycle, which also takes it through its life cycle: ``crom ps`` and ``crom check`` see one line, ``/listener``.

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include "crom/crom.hpp"
         #include "crom/std_msgs/msg/string.hpp"

         using crom::std_msgs::msg::String;

         class Listener : public crom::Component
         {
         public:
           Listener()
           : crom::Component("listener")
           {
             chatter_ = connect_in<String>("/chatter");
             schedule(crom::on_new_data(chatter_));  // no clock: it runs when /chatter has new data
           }

           void step(crom::Cycle &) override
           {
             chatter_.drain(
               [this](const String & message, const crom::SampleInfo &) {
                 info("I heard: '%s'", message.data.c_str());
               });
           }

         private:
           crom::In<String> chatter_;
         };

         int main(int argc, char ** argv)
         {
           crom::init(argc, argv);
           Listener listener;
           listener.run();  // until Ctrl-C
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import crom

         String = crom.message('std_msgs/msg/String')


         class Listener(crom.Component):

             def __init__(self):
                 super().__init__('listener')
                 self.chatter = self.connect_in(String, '/chatter')
                 self.schedule(on_new_data=self.chatter)  # no clock: it runs when /chatter has new data

             def step(self, cycle):
                 for message, _info in self.chatter.drain():
                     self.info(f"I heard: '{message.data}'")


         if __name__ == '__main__':
             crom.init()
             Listener().run()  # until Ctrl-C


Run:

.. code-block:: bash

   ros2 run crom_web_cpp ex03_publisher &
   ros2 run crom_web_cpp ex04_subscriber

Output (Python):

.. code-block:: text

   [INFO] [1798202443.390935889] [listener]: I heard: 'Hello World: 2'
   [INFO] [1798202443.394962250] [listener]: I heard: 'Hello World: 3'
   [INFO] [1798202443.894997112] [listener]: I heard: 'Hello World: 4'
   [INFO] [1798202444.395079656] [listener]: I heard: 'Hello World: 5'
   ...

A service server and client
---------------------------

The CROM server has no callback: it wakes with each request (``on_request``) and ``serve`` answers all that came. The CROM client, once per second, takes the answer to the previous request (``answer()``) and asks again (``call()``); a step never waits, so the answer is seen in the next cycle. (A program without cycles waits for the answer in one call: ``ask(request)``.) Each client is answered on a topic of its own, so the traffic of other clients never costs it an answer; and nothing is lost in silence: a client whose answers, or whose requests, were lost because it called more often than its history holds is told so by ``take`` (``Lost``), not left to a timeout.

.. rubric:: ROS 2

**Server**

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <functional>
         #include <memory>

         #include "example_interfaces/srv/add_two_ints.hpp"
         #include "rclcpp/rclcpp.hpp"

         using example_interfaces::srv::AddTwoInts;
         using std::placeholders::_1;
         using std::placeholders::_2;

         class Adder : public rclcpp::Node
         {
         public:
           Adder()
           : Node("adder")
           {
             service_ = create_service<AddTwoInts>(
               "add_two_ints", std::bind(&Adder::add, this, _1, _2));
           }

         private:
           void add(
             const AddTwoInts::Request::SharedPtr request, AddTwoInts::Response::SharedPtr response)
           {
             response->sum = request->a + request->b;
             RCLCPP_INFO(get_logger(), "%ld + %ld = %ld", request->a, request->b, response->sum);
           }

           rclcpp::Service<AddTwoInts>::SharedPtr service_;
         };

         int main(int argc, char ** argv)
         {
           rclcpp::init(argc, argv);
           rclcpp::spin(std::make_shared<Adder>());
           rclcpp::shutdown();
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         from example_interfaces.srv import AddTwoInts
         import rclpy
         from rclpy.executors import ExternalShutdownException
         from rclpy.node import Node


         class Adder(Node):

             def __init__(self):
                 super().__init__('adder')
                 self.service = self.create_service(AddTwoInts, 'add_two_ints', self.add)

             def add(self, request, response):
                 response.sum = request.a + request.b
                 self.get_logger().info(f'{request.a} + {request.b} = {response.sum}')
                 return response


         def main():
             try:
                 with rclpy.init():
                     rclpy.spin(Adder())
             except (KeyboardInterrupt, ExternalShutdownException):
                 pass


         if __name__ == '__main__':
             main()


**Client**

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <chrono>
         #include <functional>
         #include <memory>

         #include "example_interfaces/srv/add_two_ints.hpp"
         #include "rclcpp/rclcpp.hpp"

         using example_interfaces::srv::AddTwoInts;
         using namespace std::chrono_literals;

         class Asker : public rclcpp::Node
         {
         public:
           Asker()
           : Node("asker")
           {
             client_ = create_client<AddTwoInts>("add_two_ints");
             timer_ = create_wall_timer(1s, std::bind(&Asker::ask, this));
           }

         private:
           // Once per second: ask, and take the answer in a callback.
           void ask()
           {
             if (!client_->service_is_ready()) {
               RCLCPP_INFO(get_logger(), "Waiting for the server");
               return;
             }
             auto request = std::make_shared<AddTwoInts::Request>();
             request->a = ++count_;
             request->b = 10;
             client_->async_send_request(
               request, [this](rclcpp::Client<AddTwoInts>::SharedFuture answer) {
                 RCLCPP_INFO(get_logger(), "The sum is %ld", answer.get()->sum);
               });
           }

           rclcpp::Client<AddTwoInts>::SharedPtr client_;
           rclcpp::TimerBase::SharedPtr timer_;
           int count_ = 0;
         };

         int main(int argc, char ** argv)
         {
           rclcpp::init(argc, argv);
           rclcpp::spin(std::make_shared<Asker>());
           rclcpp::shutdown();
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         from example_interfaces.srv import AddTwoInts
         import rclpy
         from rclpy.executors import ExternalShutdownException
         from rclpy.node import Node


         class Asker(Node):

             def __init__(self):
                 super().__init__('asker')
                 self.client = self.create_client(AddTwoInts, 'add_two_ints')
                 self.timer = self.create_timer(1.0, self.ask)
                 self.count = 0

             # Once per second: ask, and take the answer in a callback.
             def ask(self):
                 if not self.client.service_is_ready():
                     self.get_logger().info('Waiting for the server')
                     return
                 self.count += 1
                 future = self.client.call_async(AddTwoInts.Request(a=self.count, b=10))
                 future.add_done_callback(self.on_answer)

             def on_answer(self, future):
                 self.get_logger().info(f'The sum is {future.result().sum}')


         def main():
             try:
                 with rclpy.init():
                     rclpy.spin(Asker())
             except (KeyboardInterrupt, ExternalShutdownException):
                 pass


         if __name__ == '__main__':
             main()


Run:

.. code-block:: bash

   ros2 run ros2_web_cpp ex05_server &
   ros2 run ros2_web_cpp ex05_client

Output (Python, server):

.. code-block:: text

   [INFO] [1798190593.482720615] [adder]: 1 + 10 = 11
   [INFO] [1798190594.478826338] [adder]: 2 + 10 = 12
   [INFO] [1798190595.478960181] [adder]: 3 + 10 = 13

Output (Python, client):

.. code-block:: text

   [INFO] [1798190593.486460110] [asker]: The sum is 11
   [INFO] [1798190594.479584425] [asker]: The sum is 12
   [INFO] [1798190595.479579326] [asker]: The sum is 13

.. rubric:: CROM

Both have one way of running. The client, once per second: ``step()`` and ``run(crom::hz(1.0))``. The server runs when a request comes, without a clock: it says so in its constructor, ``schedule(crom::on_request(service_))`` (in Python ``self.schedule(on_request=self.service)``), and ``run()`` runs it.

**Server**

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include "crom/crom.hpp"
         #include "crom/example_interfaces/srv/add_two_ints.hpp"

         using crom::example_interfaces::srv::AddTwoInts;

         class Adder : public crom::Component
         {
         public:
           Adder()
           : crom::Component("adder")
           {
             service_ = serve<AddTwoInts>("/add_two_ints");
             schedule(crom::on_request(service_));  // no clock: it runs when a request comes
           }

           void step(crom::Cycle &) override
           {
             service_.serve(
               [this](const AddTwoInts::Request & request) {
                 AddTwoInts::Response response;
                 response.sum = request.a + request.b;
                 info("%ld + %ld = %ld", request.a, request.b, response.sum);
                 return response;
               });
           }

         private:
           crom::Server<AddTwoInts> service_;
         };

         int main(int argc, char ** argv)
         {
           crom::init(argc, argv);
           Adder adder;
           adder.run();  // until Ctrl-C
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import crom

         AddTwoInts = crom.service('example_interfaces/srv/AddTwoInts')


         class Adder(crom.Component):

             def __init__(self):
                 super().__init__('adder')
                 self.service = self.serve(AddTwoInts, '/add_two_ints')
                 self.schedule(on_request=self.service)  # no clock: it runs when a request comes

             def step(self, cycle):
                 self.service.serve(self.add)

             def add(self, request):
                 total = request.a + request.b
                 self.info(f'{request.a} + {request.b} = {total}')
                 return AddTwoInts.Response(sum=total)


         if __name__ == '__main__':
             crom.init()
             Adder().run()  # until Ctrl-C


**Client**

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include "crom/crom.hpp"
         #include "crom/example_interfaces/srv/add_two_ints.hpp"

         using crom::example_interfaces::srv::AddTwoInts;

         class Asker : public crom::Component
         {
         public:
           Asker()
           : crom::Component("asker")
           {
             service_ = client<AddTwoInts>("/add_two_ints");
           }

           // Each cycle (once per second): take the answer to the last request, and ask again.
           void step(crom::Cycle &) override
           {
             if (auto response = service_.answer()) {
               info("The sum is %ld", response->sum);
             }
             if (!service_.server_ready()) {
               info("Waiting for the server");
               return;
             }
             AddTwoInts::Request request;
             request.a = ++count_;
             request.b = 10;
             service_.call(request);  // never waits
           }

         private:
           crom::Client<AddTwoInts> service_;
           int count_ = 0;
         };

         int main(int argc, char ** argv)
         {
           crom::init(argc, argv);
           Asker asker;
           asker.run(crom::hz(1.0));  // until Ctrl-C
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import crom

         AddTwoInts = crom.service('example_interfaces/srv/AddTwoInts')


         class Asker(crom.Component):

             def __init__(self):
                 super().__init__('asker')
                 self.service = self.client(AddTwoInts, '/add_two_ints')
                 self.count = 0

             # Each cycle (once per second): take the answer to the last request, and ask again.
             def step(self, cycle):
                 response = self.service.answer()
                 if response is not None:
                     self.info(f'The sum is {response.sum}')
                 if not self.service.server_ready():
                     self.info('Waiting for the server')
                     return
                 self.count += 1
                 self.service.call(AddTwoInts.Request(a=self.count, b=10))  # never waits


         if __name__ == '__main__':
             crom.init()
             Asker().run(hz=1.0)  # until Ctrl-C


Run:

.. code-block:: bash

   ros2 run crom_web_cpp ex05_server &
   ros2 run crom_web_cpp ex05_client

Output (C++, server):

.. code-block:: text

   [INFO] [1798202453.958885698] [adder]: 1 + 10 = 11
   [INFO] [1798202454.958205716] [adder]: 2 + 10 = 12
   [INFO] [1798202455.958192464] [adder]: 3 + 10 = 13

Output (C++, client):

.. code-block:: text

   [INFO] [1798202452.958232097] [asker]: Waiting for the server
   [INFO] [1798202454.958015066] [asker]: The sum is 11
   [INFO] [1798202455.957993115] [asker]: The sum is 12

An action server and client
---------------------------

The ROS 2 server needs three callbacks and a thread per goal not to block its executor. The CROM server is a component whose step runs at 2 Hz: in each step it takes the goal in progress (``goal()``), moves it one number forward and says how it goes (``feedback``, ``succeed``, ``canceled``). No goal handles, no callbacks, no threads. The CROM client is another component, with its step at 10 Hz: it sends the goal once the server is there, looks at the feedback and the result in the next cycles, and ends with ``cycle.stop()``. Fibonacci of order 8 everywhere.

.. rubric:: ROS 2

**Server**

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <chrono>
         #include <functional>
         #include <memory>
         #include <thread>

         #include "example_interfaces/action/fibonacci.hpp"
         #include "rclcpp/rclcpp.hpp"
         #include "rclcpp_action/rclcpp_action.hpp"

         using Fibonacci = example_interfaces::action::Fibonacci;
         using GoalHandle = rclcpp_action::ServerGoalHandle<Fibonacci>;
         using namespace std::placeholders;
         using namespace std::chrono_literals;

         class FibonacciServer : public rclcpp::Node
         {
         public:
           FibonacciServer()
           : Node("fibonacci_server")
           {
             server_ = rclcpp_action::create_server<Fibonacci>(
               this, "fibonacci",
               std::bind(&FibonacciServer::on_goal, this, _1, _2),
               std::bind(&FibonacciServer::on_cancel, this, _1),
               std::bind(&FibonacciServer::on_accepted, this, _1));
           }

         private:
           rclcpp_action::GoalResponse on_goal(
             const rclcpp_action::GoalUUID &, std::shared_ptr<const Fibonacci::Goal> goal)
           {
             RCLCPP_INFO(get_logger(), "Goal: order %d", goal->order);
             return rclcpp_action::GoalResponse::ACCEPT_AND_EXECUTE;
           }

           rclcpp_action::CancelResponse on_cancel(const std::shared_ptr<GoalHandle>)
           {
             return rclcpp_action::CancelResponse::ACCEPT;
           }

           // The work must not block the executor: a thread per goal.
           void on_accepted(const std::shared_ptr<GoalHandle> goal_handle)
           {
             std::thread{std::bind(&FibonacciServer::execute, this, _1), goal_handle}.detach();
           }

           void execute(const std::shared_ptr<GoalHandle> goal_handle)
           {
             const auto goal = goal_handle->get_goal();
             auto feedback = std::make_shared<Fibonacci::Feedback>();
             auto result = std::make_shared<Fibonacci::Result>();
             feedback->sequence = {0, 1};
             rclcpp::Rate rate(2.0);  // one number every half second
             for (int i = 1; i < goal->order && rclcpp::ok(); ++i) {
               if (goal_handle->is_canceling()) {
                 result->sequence = feedback->sequence;
                 goal_handle->canceled(result);
                 return;
               }
               auto & s = feedback->sequence;
               s.push_back(s[s.size() - 1] + s[s.size() - 2]);
               goal_handle->publish_feedback(feedback);
               rate.sleep();
             }
             if (rclcpp::ok()) {
               result->sequence = feedback->sequence;
               goal_handle->succeed(result);
               RCLCPP_INFO(get_logger(), "Goal succeeded");
             }
           }

           rclcpp_action::Server<Fibonacci>::SharedPtr server_;
         };

         int main(int argc, char ** argv)
         {
           rclcpp::init(argc, argv);
           rclcpp::spin(std::make_shared<FibonacciServer>());
           rclcpp::shutdown();
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import time

         from example_interfaces.action import Fibonacci
         import rclpy
         from rclpy.action import ActionServer
         from rclpy.executors import ExternalShutdownException
         from rclpy.node import Node


         class FibonacciServer(Node):

             def __init__(self):
                 super().__init__('fibonacci_server')
                 self.server = ActionServer(self, Fibonacci, 'fibonacci', self.execute)

             def execute(self, goal_handle):
                 self.get_logger().info(f'Goal: order {goal_handle.request.order}')
                 feedback = Fibonacci.Feedback(sequence=[0, 1])
                 for _ in range(1, goal_handle.request.order):
                     s = feedback.sequence
                     s.append(s[-1] + s[-2])
                     goal_handle.publish_feedback(feedback)
                     time.sleep(0.5)  # one number every half second
                 goal_handle.succeed()
                 self.get_logger().info('Goal succeeded')
                 return Fibonacci.Result(sequence=feedback.sequence)


         def main():
             try:
                 with rclpy.init():
                     rclpy.spin(FibonacciServer())
             except (KeyboardInterrupt, ExternalShutdownException):
                 pass


         if __name__ == '__main__':
             main()


**Client**

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <memory>
         #include <string>

         #include "example_interfaces/action/fibonacci.hpp"
         #include "rclcpp/rclcpp.hpp"
         #include "rclcpp_action/rclcpp_action.hpp"

         using Fibonacci = example_interfaces::action::Fibonacci;
         using GoalHandle = rclcpp_action::ClientGoalHandle<Fibonacci>;
         using namespace std::chrono_literals;

         std::string text(const std::vector<int32_t> & sequence)
         {
           std::string out;
           for (auto n : sequence) {
             out += std::to_string(n) + " ";
           }
           return out;
         }

         class FibonacciClient : public rclcpp::Node
         {
         public:
           FibonacciClient()
           : Node("fibonacci_client")
           {
             client_ = rclcpp_action::create_client<Fibonacci>(this, "fibonacci");
           }

           void send_goal(int order)
           {
             if (!client_->wait_for_action_server(10s)) {
               RCLCPP_ERROR(get_logger(), "No server");
               rclcpp::shutdown();
               return;
             }
             Fibonacci::Goal goal;
             goal.order = order;
             rclcpp_action::Client<Fibonacci>::SendGoalOptions options;
             options.feedback_callback =
               [this](GoalHandle::SharedPtr, const std::shared_ptr<const Fibonacci::Feedback> feedback) {
                 RCLCPP_INFO(get_logger(), "Feedback: %s", text(feedback->sequence).c_str());
               };
             options.result_callback = [this](const GoalHandle::WrappedResult & result) {
                 RCLCPP_INFO(get_logger(), "Result: %s", text(result.result->sequence).c_str());
                 rclcpp::shutdown();  // done: end the program
               };
             RCLCPP_INFO(get_logger(), "Sending goal: order %d", order);
             client_->async_send_goal(goal, options);
           }

         private:
           rclcpp_action::Client<Fibonacci>::SharedPtr client_;
         };

         int main(int argc, char ** argv)
         {
           rclcpp::init(argc, argv);
           auto node = std::make_shared<FibonacciClient>();
           node->send_goal(8);
           rclcpp::spin(node);
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         from example_interfaces.action import Fibonacci
         import rclpy
         from rclpy.action import ActionClient
         from rclpy.executors import ExternalShutdownException
         from rclpy.node import Node


         class FibonacciClient(Node):

             def __init__(self):
                 super().__init__('fibonacci_client')
                 self.client = ActionClient(self, Fibonacci, 'fibonacci')
                 self.done = False

             def send_goal(self, order):
                 self.client.wait_for_server()
                 self.get_logger().info(f'Sending goal: order {order}')
                 sent = self.client.send_goal_async(
                     Fibonacci.Goal(order=order), feedback_callback=self.on_feedback)
                 sent.add_done_callback(self.on_accepted)

             def on_feedback(self, message):
                 self.get_logger().info(f'Feedback: {list(message.feedback.sequence)}')

             def on_accepted(self, future):
                 future.result().get_result_async().add_done_callback(self.on_result)

             def on_result(self, future):
                 self.get_logger().info(f'Result: {list(future.result().result.sequence)}')
                 self.done = True


         def main():
             try:
                 with rclpy.init():
                     node = FibonacciClient()
                     node.send_goal(8)
                     while not node.done:
                         rclpy.spin_once(node)
             except (KeyboardInterrupt, ExternalShutdownException):
                 pass


         if __name__ == '__main__':
             main()


Run:

.. code-block:: bash

   ros2 run ros2_web_cpp ex06_action_server &
   ros2 run ros2_web_cpp ex06_action_client

Output (C++, server):

.. code-block:: text

   [INFO] [1798190606.387615939] [fibonacci_server]: Goal: order 8
   [INFO] [1798190609.888112288] [fibonacci_server]: Goal succeeded
   [INFO] [1798190612.254771438] [rclcpp]: signal_handler(signum=2)

Output (C++, client):

.. code-block:: text

   [INFO] [1798190606.387175175] [fibonacci_client]: Sending goal: order 8
   [INFO] [1798190606.387964746] [fibonacci_client]: Feedback: 0 1 1 
   [INFO] [1798190606.888478105] [fibonacci_client]: Feedback: 0 1 1 2 
   [INFO] [1798190607.388809298] [fibonacci_client]: Feedback: 0 1 1 2 3 
   [INFO] [1798190607.888871819] [fibonacci_client]: Feedback: 0 1 1 2 3 5 
   [INFO] [1798190608.388842708] [fibonacci_client]: Feedback: 0 1 1 2 3 5 8 
   [INFO] [1798190608.888615148] [fibonacci_client]: Feedback: 0 1 1 2 3 5 8 13 
   [INFO] [1798190609.388527530] [fibonacci_client]: Feedback: 0 1 1 2 3 5 8 13 21 
   [INFO] [1798190609.888362521] [fibonacci_client]: Result: 0 1 1 2 3 5 8 13 21 

.. rubric:: CROM

Server and client have one way of running each: ``step()`` and ``run()`` with its rate (the server at 2 Hz, a number every half second; the client at 10 Hz, stopping with ``cycle.stop()`` once it has the result).

**Server**

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <cstdint>
         #include <vector>

         #include "crom/crom.hpp"
         #include "crom/example_interfaces/action/fibonacci.hpp"

         using crom::example_interfaces::action::Fibonacci;

         class FibonacciServer : public crom::Component
         {
         public:
           FibonacciServer()
           : crom::Component("fibonacci_server")
           {
             fibonacci_ = serve_action<Fibonacci>("/fibonacci");
           }

           // No thread and no callbacks: each step moves the goal one number forward.
           void step(crom::Cycle &) override
           {
             const auto * goal = fibonacci_.goal();
             if (goal == nullptr) {
               return;
             }
             if (fibonacci_.started()) {
               info("Goal: order %d", goal->order);
               sequence_ = {0, 1};
             }
             Fibonacci::Result result;
             result.sequence = sequence_;
             if (fibonacci_.stop_requested()) {
               fibonacci_.canceled(result);
             } else if (sequence_.size() > static_cast<std::size_t>(goal->order)) {
               fibonacci_.succeed(result);
               info("Goal succeeded");
             } else {
               sequence_.push_back(sequence_[sequence_.size() - 1] + sequence_[sequence_.size() - 2]);
               Fibonacci::Feedback feedback;
               feedback.sequence = sequence_;
               fibonacci_.feedback(feedback);
             }
           }

         private:
           crom::ActionServer<Fibonacci> fibonacci_;
           std::vector<std::int32_t> sequence_;
         };

         int main(int argc, char ** argv)
         {
           crom::init(argc, argv);
           FibonacciServer server;
           server.run(crom::hz(2.0));  // one number every half second, until Ctrl-C
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import crom

         Fibonacci = crom.action('example_interfaces/action/Fibonacci')


         class FibonacciServer(crom.Component):

             def __init__(self):
                 super().__init__('fibonacci_server')
                 self.fibonacci = self.serve_action(Fibonacci, '/fibonacci')
                 self.sequence = []

             # No thread and no callbacks: each step moves the goal one number forward.
             def step(self, cycle):
                 goal = self.fibonacci.goal()
                 if goal is None:
                     return
                 if self.fibonacci.started:
                     self.info(f'Goal: order {goal.order}')
                     self.sequence = [0, 1]
                 if self.fibonacci.stop_requested():
                     self.fibonacci.canceled(Fibonacci.Result(sequence=self.sequence))
                 elif len(self.sequence) > goal.order:
                     self.fibonacci.succeed(Fibonacci.Result(sequence=self.sequence))
                     self.info('Goal succeeded')
                 else:
                     self.sequence.append(self.sequence[-1] + self.sequence[-2])
                     self.fibonacci.feedback(Fibonacci.Feedback(sequence=self.sequence))


         if __name__ == '__main__':
             crom.init()
             FibonacciServer().run(hz=2.0)  # one number every half second, until Ctrl-C


**Client**

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <cstdint>
         #include <string>
         #include <vector>

         #include "crom/crom.hpp"
         #include "crom/example_interfaces/action/fibonacci.hpp"

         using crom::example_interfaces::action::Fibonacci;

         std::string text(const std::vector<std::int32_t> & sequence)
         {
           std::string out;
           for (auto n : sequence) {
             out += std::to_string(n) + " ";
           }
           return out;
         }

         class FibonacciClient : public crom::Component
         {
         public:
           explicit FibonacciClient(int order)
           : crom::Component("fibonacci_client"), order_(order)
           {
             fibonacci_ = action_client<Fibonacci>("/fibonacci");
           }

           // Send the goal once the server is there, then look at how it goes: never waits.
           void step(crom::Cycle & cycle) override
           {
             if (!sent_) {
               if (fibonacci_.server_ready()) {
                 Fibonacci::Goal goal;
                 goal.order = order_;
                 info("Sending goal: order %d", order_);
                 fibonacci_.send(goal);
                 sent_ = true;
               }
               return;
             }
             if (auto feedback = fibonacci_.feedback()) {
               info("Feedback: %s", text(feedback->sequence).c_str());
             }
             if (auto outcome = fibonacci_.result()) {
               info("Result: %s", text(outcome->result.sequence).c_str());
               cycle.stop();  // done: the run ends
             }
           }

         private:
           crom::ActionClient<Fibonacci> fibonacci_;
           int order_;
           bool sent_ = false;
         };

         int main(int argc, char ** argv)
         {
           crom::init(argc, argv);
           FibonacciClient client(8);
           client.run(crom::hz(10.0));  // until the result comes
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import crom

         Fibonacci = crom.action('example_interfaces/action/Fibonacci')


         class FibonacciClient(crom.Component):

             def __init__(self, order):
                 super().__init__('fibonacci_client')
                 self.fibonacci = self.action_client(Fibonacci, '/fibonacci')
                 self.order = order
                 self.sent = False

             # Send the goal once the server is there, then look at how it goes: never waits.
             def step(self, cycle):
                 if not self.sent:
                     if self.fibonacci.server_ready():
                         self.info(f'Sending goal: order {self.order}')
                         self.fibonacci.send(Fibonacci.Goal(order=self.order))
                         self.sent = True
                     return
                 feedback = self.fibonacci.feedback()
                 if feedback is not None:
                     self.info(f'Feedback: {list(feedback.sequence)}')
                 outcome = self.fibonacci.result()
                 if outcome is not None:
                     self.info(f'Result: {list(outcome.result.sequence)}')
                     cycle.stop()  # done: the run ends


         if __name__ == '__main__':
             crom.init()
             FibonacciClient(8).run(hz=10.0)  # until the result comes


Run:

.. code-block:: bash

   ros2 run crom_web_py ex06_action_server.py &
   ros2 run crom_web_py ex06_action_client.py

Output (Python, server):

.. code-block:: text

   [INFO] [1798194829.620687263] [fibonacci_server]: Goal: order 8
   [INFO] [1798194833.120040994] [fibonacci_server]: Goal succeeded

Output (Python, client):

.. code-block:: text

   [INFO] [1798194829.126175072] [fibonacci_client]: Sending goal: order 8
   [INFO] [1798194829.625774274] [fibonacci_client]: Feedback: [0, 1, 1]
   [INFO] [1798194830.125669866] [fibonacci_client]: Feedback: [0, 1, 1, 2]
   [INFO] [1798194830.625676639] [fibonacci_client]: Feedback: [0, 1, 1, 2, 3]
   [INFO] [1798194831.125681810] [fibonacci_client]: Feedback: [0, 1, 1, 2, 3, 5]
   [INFO] [1798194831.625682347] [fibonacci_client]: Feedback: [0, 1, 1, 2, 3, 5, 8]
   [INFO] [1798194832.125696570] [fibonacci_client]: Feedback: [0, 1, 1, 2, 3, 5, 8, 13]
   [INFO] [1798194832.625649101] [fibonacci_client]: Feedback: [0, 1, 1, 2, 3, 5, 8, 13, 21]
   [INFO] [1798194833.125636582] [fibonacci_client]: Result: [0, 1, 1, 2, 3, 5, 8, 13, 21]

Several nodes, each at its own rate
-----------------------------------

Three nodes at 1, 2 and 5 Hz in one program. In ROS 2 they share a single-threaded executor: a slow callback delays the others. In CROM each component has its own thread and its own schedule (``/slow``, ``/medium`` and ``/fast`` in ``crom ps``, one line each). The three start together and stay in phase.

.. rubric:: ROS 2

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <chrono>
         #include <memory>
         #include <string>

         #include "rclcpp/rclcpp.hpp"

         using namespace std::chrono_literals;

         // A node that says hello at its own rate.
         class Ticker : public rclcpp::Node
         {
         public:
           Ticker(const std::string & name, std::chrono::milliseconds period)
           : Node(name)
           {
             timer_ = create_wall_timer(period, [this]() {RCLCPP_INFO(get_logger(), "Tick %d", ++count_);});
           }

         private:
           rclcpp::TimerBase::SharedPtr timer_;
           int count_ = 0;
         };

         int main(int argc, char ** argv)
         {
           rclcpp::init(argc, argv);
           auto slow = std::make_shared<Ticker>("slow", 1000ms);   // 1 Hz
           auto medium = std::make_shared<Ticker>("medium", 500ms);  // 2 Hz
           auto fast = std::make_shared<Ticker>("fast", 200ms);    // 5 Hz

           rclcpp::executors::SingleThreadedExecutor executor;
           executor.add_node(slow);
           executor.add_node(medium);
           executor.add_node(fast);
           executor.spin();
           rclcpp::shutdown();
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import rclpy
         from rclpy.executors import ExternalShutdownException, SingleThreadedExecutor
         from rclpy.node import Node


         class Ticker(Node):
             """A node that says hello at its own rate."""

             def __init__(self, name, period):
                 super().__init__(name)
                 self.timer = self.create_timer(period, self.tick)
                 self.count = 0

             def tick(self):
                 self.count += 1
                 self.get_logger().info(f'Tick {self.count}')


         def main():
             try:
                 with rclpy.init():
                     executor = SingleThreadedExecutor()
                     executor.add_node(Ticker('slow', 1.0))    # 1 Hz
                     executor.add_node(Ticker('medium', 0.5))  # 2 Hz
                     executor.add_node(Ticker('fast', 0.2))    # 5 Hz
                     executor.spin()
             except (KeyboardInterrupt, ExternalShutdownException):
                 pass


         if __name__ == '__main__':
             main()


Run:

.. code-block:: bash

   ros2 run ros2_web_cpp ex07_rates

Output (C++):

.. code-block:: text

   [INFO] [1798190630.179138307] [fast]: Tick 1
   [INFO] [1798190630.379174543] [fast]: Tick 2
   [INFO] [1798190630.477807295] [medium]: Tick 1
   [INFO] [1798190630.579113770] [fast]: Tick 3
   [INFO] [1798190630.779103823] [fast]: Tick 4
   [INFO] [1798190630.976467052] [slow]: Tick 1
   [INFO] [1798190630.977767005] [medium]: Tick 2
   [INFO] [1798190630.979039038] [fast]: Tick 5
   ...

.. rubric:: CROM

Each component says its rate in its constructor, ``schedule(crom::hz(hz))``, and ``crom::run(slow, medium, fast)`` runs them together in one process, each with its schedule in its own thread. No activities: each has one way of running.

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <string>

         #include "crom/crom.hpp"

         // A component that says hello at its own rate.
         class Ticker : public crom::Component
         {
         public:
           Ticker(const std::string & name, double hz)
           : crom::Component(name)
           {
             schedule(crom::hz(hz));
           }

           void step(crom::Cycle &) override {info("Tick %d", ++count_);}

         private:
           int count_ = 0;
         };

         int main(int argc, char ** argv)
         {
           crom::init(argc, argv);
           Ticker slow("slow", 1.0);
           Ticker medium("medium", 2.0);
           Ticker fast("fast", 5.0);
           crom::run(slow, medium, fast);  // each at its rate, in its own thread
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import crom


         class Ticker(crom.Component):
             """A component that says hello at its own rate."""

             def __init__(self, name, hz):
                 super().__init__(name)
                 self.count = 0
                 self.schedule(hz=hz)

             def step(self, cycle):
                 self.count += 1
                 self.info(f'Tick {self.count}')


         if __name__ == '__main__':
             crom.init()
             # Each at its rate, in its own thread.
             crom.run(Ticker('slow', 1.0), Ticker('medium', 2.0), Ticker('fast', 5.0))


Run:

.. code-block:: bash

   ros2 run crom_web_cpp ex07_rates

Output (C++):

.. code-block:: text

   [INFO] [1798202473.135625765] [medium]: Tick 1
   [INFO] [1798202473.135660320] [fast]: Tick 1
   [INFO] [1798202473.135662536] [slow]: Tick 1
   [INFO] [1798202473.334924595] [fast]: Tick 2
   [INFO] [1798202473.534841718] [fast]: Tick 3
   [INFO] [1798202473.635045476] [medium]: Tick 2
   [INFO] [1798202473.734974026] [fast]: Tick 4
   [INFO] [1798202473.934881154] [fast]: Tick 5
   ...

Three nodes in a chain
----------------------

The producer publishes on ``/numbers`` at 10 Hz, the second node doubles it and publishes on ``/doubled``, the third prints it. In ROS 2 with a ``MultiThreadedExecutor``. In CROM the producer runs by its clock and the other two are woken by their data (``on_new_data``): each sleeps in its own thread until a message comes, and between the components of one machine the data goes through shared memory.

.. rubric:: ROS 2

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <chrono>
         #include <functional>
         #include <memory>

         #include "rclcpp/rclcpp.hpp"
         #include "std_msgs/msg/int32.hpp"

         using std_msgs::msg::Int32;
         using std::placeholders::_1;
         using namespace std::chrono_literals;

         // 10 Hz: publishes a count on /numbers.
         class Producer : public rclcpp::Node
         {
         public:
           Producer()
           : Node("producer")
           {
             publisher_ = create_publisher<Int32>("numbers", 10);
             timer_ = create_wall_timer(100ms, std::bind(&Producer::produce, this));
           }

         private:
           void produce()
           {
             Int32 message;
             message.data = ++count_;
             publisher_->publish(message);
           }

           rclcpp::Publisher<Int32>::SharedPtr publisher_;
           rclcpp::TimerBase::SharedPtr timer_;
           int count_ = 0;
         };

         // Takes /numbers, publishes the double on /doubled.
         class Doubler : public rclcpp::Node
         {
         public:
           Doubler()
           : Node("doubler")
           {
             publisher_ = create_publisher<Int32>("doubled", 10);
             subscription_ = create_subscription<Int32>(
               "numbers", 10, std::bind(&Doubler::on_number, this, _1));
           }

         private:
           void on_number(const Int32 & number)
           {
             Int32 doubled;
             doubled.data = 2 * number.data;
             publisher_->publish(doubled);
           }

           rclcpp::Publisher<Int32>::SharedPtr publisher_;
           rclcpp::Subscription<Int32>::SharedPtr subscription_;
         };

         // Takes /doubled and prints it.
         class Printer : public rclcpp::Node
         {
         public:
           Printer()
           : Node("printer")
           {
             subscription_ = create_subscription<Int32>(
               "doubled", 10, std::bind(&Printer::on_doubled, this, _1));
           }

         private:
           void on_doubled(const Int32 & doubled)
           {
             RCLCPP_INFO(get_logger(), "Got %d", doubled.data);
           }

           rclcpp::Subscription<Int32>::SharedPtr subscription_;
         };

         int main(int argc, char ** argv)
         {
           rclcpp::init(argc, argv);
           rclcpp::executors::MultiThreadedExecutor executor;
           auto producer = std::make_shared<Producer>();
           auto doubler = std::make_shared<Doubler>();
           auto printer = std::make_shared<Printer>();
           executor.add_node(producer);
           executor.add_node(doubler);
           executor.add_node(printer);
           executor.spin();
           rclcpp::shutdown();
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import rclpy
         from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
         from rclpy.node import Node
         from std_msgs.msg import Int32


         class Producer(Node):
             """10 Hz: publishes a count on /numbers."""

             def __init__(self):
                 super().__init__('producer')
                 self.publisher = self.create_publisher(Int32, 'numbers', 10)
                 self.timer = self.create_timer(0.1, self.produce)
                 self.count = 0

             def produce(self):
                 self.count += 1
                 self.publisher.publish(Int32(data=self.count))


         class Doubler(Node):
             """Takes /numbers, publishes the double on /doubled."""

             def __init__(self):
                 super().__init__('doubler')
                 self.publisher = self.create_publisher(Int32, 'doubled', 10)
                 self.subscription = self.create_subscription(Int32, 'numbers', self.on_number, 10)

             def on_number(self, number):
                 self.publisher.publish(Int32(data=2 * number.data))


         class Printer(Node):
             """Takes /doubled and prints it."""

             def __init__(self):
                 super().__init__('printer')
                 self.subscription = self.create_subscription(Int32, 'doubled', self.on_doubled, 10)

             def on_doubled(self, doubled):
                 self.get_logger().info(f'Got {doubled.data}')


         def main():
             try:
                 with rclpy.init():
                     executor = MultiThreadedExecutor()
                     executor.add_node(Producer())
                     executor.add_node(Doubler())
                     executor.add_node(Printer())
                     executor.spin()
             except (KeyboardInterrupt, ExternalShutdownException):
                 pass


         if __name__ == '__main__':
             main()


Run:

.. code-block:: bash

   ros2 run ros2_web_cpp ex08_pipeline

Output (C++):

.. code-block:: text

   [INFO] [1798190652.167681624] [printer]: Got 2
   [INFO] [1798190652.267249397] [printer]: Got 4
   [INFO] [1798190652.367463617] [printer]: Got 6
   [INFO] [1798190652.467168257] [printer]: Got 8
   [INFO] [1798190652.567171717] [printer]: Got 10
   ...

.. rubric:: CROM

Three components in one process, each with its schedule in its constructor: the first by its clock, ``schedule(crom::hz(10.0))``, and the others woken by their data, ``schedule(crom::on_new_data(numbers_))``. ``crom::run(producer, doubler, printer)`` runs them together, each in its own thread.

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include "crom/crom.hpp"
         #include "crom/std_msgs/msg/int32.hpp"

         using crom::std_msgs::msg::Int32;

         // 10 Hz: publishes a count on /numbers.
         class Producer : public crom::Component
         {
         public:
           Producer()
           : crom::Component("producer")
           {
             numbers_ = connect_out<Int32>("/numbers");
             schedule(crom::hz(10.0));
           }

           void step(crom::Cycle &) override
           {
             Int32 message;
             message.data = ++count_;
             numbers_.set(message);
           }

         private:
           crom::Out<Int32> numbers_;
           int count_ = 0;
         };

         // Runs when /numbers has data: publishes the double on /doubled.
         class Doubler : public crom::Component
         {
         public:
           Doubler()
           : crom::Component("doubler")
           {
             numbers_ = connect_in<Int32>("/numbers");
             doubled_ = connect_out<Int32>("/doubled");
             schedule(crom::on_new_data(numbers_));
           }

           void step(crom::Cycle &) override
           {
             numbers_.drain(
               [this](const Int32 & number, const crom::SampleInfo &) {
                 Int32 doubled;
                 doubled.data = 2 * number.data;
                 doubled_.set(doubled);
               });
           }

         private:
           crom::In<Int32> numbers_;
           crom::Out<Int32> doubled_;
         };

         // Runs when /doubled has data: prints it.
         class Printer : public crom::Component
         {
         public:
           Printer()
           : crom::Component("printer")
           {
             doubled_ = connect_in<Int32>("/doubled");
             schedule(crom::on_new_data(doubled_));
           }

           void step(crom::Cycle &) override
           {
             doubled_.drain(
               [this](const Int32 & doubled, const crom::SampleInfo &) {info("Got %d", doubled.data);});
           }

         private:
           crom::In<Int32> doubled_;
         };

         int main(int argc, char ** argv)
         {
           crom::init(argc, argv);
           Producer producer;
           Doubler doubler;
           Printer printer;
           crom::run(producer, doubler, printer);  // three threads; doubler and printer sleep until data
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import crom

         Int32 = crom.message('std_msgs/msg/Int32')


         class Producer(crom.Component):
             """10 Hz: publishes a count on /numbers."""

             def __init__(self):
                 super().__init__('producer')
                 self.numbers = self.connect_out(Int32, '/numbers')
                 self.count = 0
                 self.schedule(hz=10.0)

             def step(self, cycle):
                 self.count += 1
                 self.numbers.set(Int32(data=self.count))


         class Doubler(crom.Component):
             """Runs when /numbers has data: publishes the double on /doubled."""

             def __init__(self):
                 super().__init__('doubler')
                 self.numbers = self.connect_in(Int32, '/numbers')
                 self.doubled = self.connect_out(Int32, '/doubled')
                 self.schedule(on_new_data=self.numbers)

             def step(self, cycle):
                 for number, _info in self.numbers.drain():
                     self.doubled.set(Int32(data=2 * number.data))


         class Printer(crom.Component):
             """Runs when /doubled has data: prints it."""

             def __init__(self):
                 super().__init__('printer')
                 self.doubled = self.connect_in(Int32, '/doubled')
                 self.schedule(on_new_data=self.doubled)

             def step(self, cycle):
                 for doubled, _info in self.doubled.drain():
                     self.info(f'Got {doubled.data}')


         if __name__ == '__main__':
             crom.init()
             crom.run(Producer(), Doubler(), Printer())


Run:

.. code-block:: bash

   ros2 run crom_web_cpp ex08_pipeline

Output (C++):

.. code-block:: text

   [INFO] [1798202492.316223685] [printer]: Got 2
   [INFO] [1798202492.415605858] [printer]: Got 4
   [INFO] [1798202492.515649525] [printer]: Got 6
   [INFO] [1798202492.615598146] [printer]: Got 8
   [INFO] [1798202492.715613196] [printer]: Got 10
   ...

Publishing a transform at 100 Hz and reading it once per second
---------------------------------------------------------------

One node says where ``robot`` is in ``world`` (going round the origin) at 100 Hz, and another asks every second, and also says where a point one metre ahead of the robot is in ``world``. In CROM there is no listener to keep and no exception to catch: ``tf.latest()`` (or ``tf.at(..., cycle.now())``) gives an optional, and ``why()`` says what is missing; a lookup never waits. Transforms are operated as in tf2: ``transform * point`` (and ``*`` between transforms and with the messages of ``geometry_msgs``, and ``tf.transform(msg, target)`` for one with a header).

.. rubric:: ROS 2

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <chrono>
         #include <cmath>
         #include <functional>
         #include <memory>

         #include "geometry_msgs/msg/point_stamped.hpp"
         #include "geometry_msgs/msg/transform_stamped.hpp"
         #include "rclcpp/rclcpp.hpp"
         #include "tf2/LinearMath/Quaternion.hpp"
         #include "tf2/exceptions.hpp"
         #include "tf2_geometry_msgs/tf2_geometry_msgs.hpp"
         #include "tf2_ros/buffer.hpp"
         #include "tf2_ros/transform_broadcaster.hpp"
         #include "tf2_ros/transform_listener.hpp"

         using namespace std::chrono_literals;

         // 100 Hz: the robot goes round the origin of world.
         class TfPublisher : public rclcpp::Node
         {
         public:
           TfPublisher()
           : Node("tf_publisher")
           {
             broadcaster_ = std::make_unique<tf2_ros::TransformBroadcaster>(*this);
             start_ = now();
             timer_ = create_wall_timer(10ms, std::bind(&TfPublisher::publish, this));
           }

         private:
           void publish()
           {
             const auto stamp = now();
             const double angle = 0.5 * (stamp - start_).seconds();
             geometry_msgs::msg::TransformStamped t;
             t.header.stamp = stamp;
             t.header.frame_id = "world";
             t.child_frame_id = "robot";
             t.transform.translation.x = 2.0 * std::cos(angle);
             t.transform.translation.y = 2.0 * std::sin(angle);
             tf2::Quaternion q;
             q.setRPY(0.0, 0.0, angle);
             t.transform.rotation.x = q.x();
             t.transform.rotation.y = q.y();
             t.transform.rotation.z = q.z();
             t.transform.rotation.w = q.w();
             broadcaster_->sendTransform(t);
           }

           std::unique_ptr<tf2_ros::TransformBroadcaster> broadcaster_;
           rclcpp::Time start_;
           rclcpp::TimerBase::SharedPtr timer_;
         };

         // 1 Hz: where is the robot in world?
         class TfReader : public rclcpp::Node
         {
         public:
           TfReader()
           : Node("tf_reader")
           {
             buffer_ = std::make_unique<tf2_ros::Buffer>(get_clock());
             listener_ = std::make_shared<tf2_ros::TransformListener>(*buffer_);
             timer_ = create_wall_timer(1s, std::bind(&TfReader::read, this));
           }

         private:
           void read()
           {
             try {
               const auto t = buffer_->lookupTransform("world", "robot", tf2::TimePointZero);
               // A point one metre ahead of the robot, in world.
               geometry_msgs::msg::PointStamped ahead, seen;
               ahead.point.x = 1.0;
               tf2::doTransform(ahead, seen, t);
               RCLCPP_INFO(
                 get_logger(), "robot at (%.2f, %.2f) in world, looking at (%.2f, %.2f)",
                 t.transform.translation.x, t.transform.translation.y, seen.point.x, seen.point.y);
             } catch (const tf2::TransformException & e) {
               RCLCPP_INFO(get_logger(), "Not yet: %s", e.what());
             }
           }

           std::unique_ptr<tf2_ros::Buffer> buffer_;
           std::shared_ptr<tf2_ros::TransformListener> listener_;
           rclcpp::TimerBase::SharedPtr timer_;
         };

         int main(int argc, char ** argv)
         {
           rclcpp::init(argc, argv);
           auto publisher = std::make_shared<TfPublisher>();
           auto reader = std::make_shared<TfReader>();
           rclcpp::executors::SingleThreadedExecutor executor;
           executor.add_node(publisher);
           executor.add_node(reader);
           executor.spin();
           rclcpp::shutdown();
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import math

         from geometry_msgs.msg import PointStamped, TransformStamped
         import rclpy
         from rclpy.executors import ExternalShutdownException, SingleThreadedExecutor
         from rclpy.node import Node
         from rclpy.time import Time
         from tf2_geometry_msgs import do_transform_point
         from tf2_ros import Buffer, TransformBroadcaster, TransformException, TransformListener


         class TfPublisher(Node):
             """100 Hz: the robot goes round the origin of world."""

             def __init__(self):
                 super().__init__('tf_publisher')
                 self.broadcaster = TransformBroadcaster(self)
                 self.start = self.get_clock().now()
                 self.timer = self.create_timer(0.01, self.publish)

             def publish(self):
                 stamp = self.get_clock().now()
                 angle = 0.5 * (stamp - self.start).nanoseconds / 1e9
                 t = TransformStamped()
                 t.header.stamp = stamp.to_msg()
                 t.header.frame_id = 'world'
                 t.child_frame_id = 'robot'
                 t.transform.translation.x = 2.0 * math.cos(angle)
                 t.transform.translation.y = 2.0 * math.sin(angle)
                 t.transform.rotation.z = math.sin(angle / 2)
                 t.transform.rotation.w = math.cos(angle / 2)
                 self.broadcaster.sendTransform(t)


         class TfReader(Node):
             """1 Hz: where is the robot in world?"""

             def __init__(self):
                 super().__init__('tf_reader')
                 self.buffer = Buffer()
                 self.listener = TransformListener(self.buffer, self)
                 self.timer = self.create_timer(1.0, self.read)

             def read(self):
                 try:
                     t = self.buffer.lookup_transform('world', 'robot', Time())
                     p = t.transform.translation
                     ahead = PointStamped()
                     ahead.point.x = 1.0  # a point one metre ahead of the robot, in world
                     seen = do_transform_point(ahead, t).point
                     self.get_logger().info(
                         f'robot at ({p.x:.2f}, {p.y:.2f}) in world, looking at ({seen.x:.2f}, {seen.y:.2f})')
                 except TransformException as e:
                     self.get_logger().info(f'Not yet: {e}')


         def main():
             try:
                 with rclpy.init():
                     executor = SingleThreadedExecutor()
                     executor.add_node(TfPublisher())
                     executor.add_node(TfReader())
                     executor.spin()
             except (KeyboardInterrupt, ExternalShutdownException):
                 pass


         if __name__ == '__main__':
             main()


Run:

.. code-block:: bash

   ros2 run ros2_web_cpp ex09_tf

Output (C++):

.. code-block:: text

   [INFO] [1798199221.524010090] [tf_reader]: robot at (1.76, 0.96) in world, looking at (2.63, 1.44)
   [INFO] [1798199222.523501417] [tf_reader]: robot at (1.08, 1.68) in world, looking at (1.62, 2.52)
   [INFO] [1798199223.523482540] [tf_reader]: robot at (0.14, 1.99) in world, looking at (0.21, 2.99)
   [INFO] [1798199224.523446377] [tf_reader]: robot at (-0.83, 1.82) in world, looking at (-1.25, 2.73)
   [INFO] [1798199225.523564145] [tf_reader]: robot at (-1.60, 1.20) in world, looking at (-2.40, 1.80)
   [INFO] [1798199225.918964737] [rclcpp]: signal_handler(signum=2)

.. rubric:: CROM

Two components in one process, each with its rate in its constructor (``schedule(crom::hz(100.0))`` and ``schedule(crom::hz(1.0))``), as the ROS 2 executor with two nodes; ``crom::run(publisher, reader)`` runs them together. Each cycle takes the transforms in when it begins and sees them still for its whole step: nothing to update by hand. The first lookup of the reader may come before the first transform is told (the first line of the output).

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <array>
         #include <cmath>
         #include <optional>

         #include "crom/crom.hpp"

         // 100 Hz: the robot goes round the origin of world.
         class TfPublisher : public crom::Component
         {
         public:
           TfPublisher()
           : crom::Component("tf_publisher")
           {
             tf_ = tf_broadcaster();
             schedule(crom::hz(100.0));
           }

           void step(crom::Cycle & cycle) override
           {
             if (!start_) {
               start_ = cycle.now();
             }
             const double angle = 0.5 * (cycle.now() - *start_).seconds();
             tf_.send(
               "world", "robot", cycle.now(),
               crom::Transform::from_xy_yaw(2.0 * std::cos(angle), 2.0 * std::sin(angle), angle));
           }

         private:
           crom::TfBroadcaster tf_;
           std::optional<crom::Time> start_;
         };

         // 1 Hz: where is the robot in world?
         class TfReader : public crom::Component
         {
         public:
           TfReader()
           : crom::Component("tf_reader")
           {
             tf_ = tf();
             schedule(crom::hz(1.0));
           }

           void step(crom::Cycle &) override
           {
             if (const auto found = tf_.latest("world", "robot")) {
               const auto & p = found->transform.translation;
               // A point one metre ahead of the robot, in world: transform * point, as in tf2.
               const auto ahead = found->transform * std::array<double, 3>{1.0, 0.0, 0.0};
               info("robot at (%.2f, %.2f) in world, looking at (%.2f, %.2f)", p[0], p[1], ahead[0], ahead[1]);
             } else {
               info("Not yet: %s", tf_.why().c_str());  // a lookup never waits
             }
           }

         private:
           crom::Tf tf_;
         };

         int main(int argc, char ** argv)
         {
           crom::init(argc, argv);
           TfPublisher publisher;
           TfReader reader;
           crom::run(publisher, reader);
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import math

         import crom


         class TfPublisher(crom.Component):
             """100 Hz: the robot goes round the origin of world."""

             def __init__(self):
                 super().__init__('tf_publisher')
                 self.broadcaster = self.tf_broadcaster()
                 self.start = None
                 self.schedule(hz=100.0)

             def step(self, cycle):
                 if self.start is None:
                     self.start = cycle.now
                 angle = 0.5 * (cycle.now - self.start).seconds
                 self.broadcaster.send('world', 'robot', cycle.now, crom.Transform.from_xy_yaw(
                     2.0 * math.cos(angle), 2.0 * math.sin(angle), angle))


         class TfReader(crom.Component):
             """1 Hz: where is the robot in world?"""

             def __init__(self):
                 super().__init__('tf_reader')
                 self.buffer = self.tf()
                 self.schedule(hz=1.0)

             def step(self, cycle):
                 found = self.buffer.latest('world', 'robot')
                 if found is None:
                     self.info(f'Not yet: {self.buffer.why}')  # a lookup never waits
                     return
                 x, y, _ = found.transform.translation
                 ax, ay, _ = found.transform * (1.0, 0.0, 0.0)  # one metre ahead of the robot, as in tf2
                 self.info(f'robot at ({x:.2f}, {y:.2f}) in world, looking at ({ax:.2f}, {ay:.2f})')


         if __name__ == '__main__':
             crom.init()
             crom.run(TfPublisher(), TfReader())


Run:

.. code-block:: bash

   ros2 run crom_web_cpp ex09_tf

Output (C++):

.. code-block:: text

   [INFO] [1798202509.507055160] [tf_reader]: Not yet: frame 'world' does not exist
   [INFO] [1798202510.506826774] [tf_reader]: robot at (1.76, 0.96) in world, looking at (2.63, 1.44)
   [INFO] [1798202511.506798089] [tf_reader]: robot at (1.08, 1.68) in world, looking at (1.62, 2.52)
   [INFO] [1798202512.506735836] [tf_reader]: robot at (0.14, 1.99) in world, looking at (0.21, 2.99)
   [INFO] [1798202513.506757648] [tf_reader]: robot at (-0.82, 1.82) in world, looking at (-1.24, 2.73)
   [INFO] [1798202514.506756381] [tf_reader]: robot at (-1.60, 1.20) in world, looking at (-2.40, 1.80)

Output (Python):

.. code-block:: text

   [INFO] [1798202521.122857816] [tf_reader]: Not yet: frame 'world' does not exist
   [INFO] [1798202522.122507607] [tf_reader]: robot at (1.76, 0.95) in world, looking at (2.64, 1.43)
   [INFO] [1798202523.122492530] [tf_reader]: robot at (1.09, 1.68) in world, looking at (1.63, 2.52)
   [INFO] [1798202524.122638281] [tf_reader]: robot at (0.15, 1.99) in world, looking at (0.23, 2.99)
   [INFO] [1798202525.122520594] [tf_reader]: robot at (-0.82, 1.82) in world, looking at (-1.23, 2.73)
   [INFO] [1798202526.122531662] [tf_reader]: robot at (-1.60, 1.20) in world, looking at (-2.39, 1.81)

A node with a life cycle
------------------------

It starts unconfigured, the program itself takes it to configured and active, while active it writes a message at 1 Hz, and with Ctrl-C it goes to *finalized* before it ends. In ROS 2 the orderly stop after Ctrl-C has to be built by hand (a pre-shutdown callback in C++, catching ``KeyboardInterrupt`` without the handlers of rclpy in Python). In CROM every component has the life cycle of a managed node: ``start_in`` says where it starts, ``on_transition`` is its code, the step only runs while it is active, and ``crom lifecycle`` / ``ros2 lifecycle`` manage it from outside.

.. rubric:: ROS 2

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <chrono>
         #include <memory>

         #include "rclcpp/rclcpp.hpp"
         #include "rclcpp_lifecycle/lifecycle_node.hpp"

         using namespace std::chrono_literals;
         using CallbackReturn = rclcpp_lifecycle::node_interfaces::LifecycleNodeInterface::CallbackReturn;

         class Blinker : public rclcpp_lifecycle::LifecycleNode
         {
         public:
           Blinker()
           : LifecycleNode("blinker") {}

           CallbackReturn on_configure(const rclcpp_lifecycle::State &) override
           {
             RCLCPP_INFO(get_logger(), "on_configure");
             return CallbackReturn::SUCCESS;
           }

           CallbackReturn on_activate(const rclcpp_lifecycle::State &) override
           {
             RCLCPP_INFO(get_logger(), "on_activate");
             timer_ = create_wall_timer(1s, [this]() {RCLCPP_INFO(get_logger(), "Active");});
             return CallbackReturn::SUCCESS;
           }

           CallbackReturn on_deactivate(const rclcpp_lifecycle::State &) override
           {
             RCLCPP_INFO(get_logger(), "on_deactivate");
             timer_.reset();
             return CallbackReturn::SUCCESS;
           }

           CallbackReturn on_shutdown(const rclcpp_lifecycle::State & from) override
           {
             RCLCPP_INFO(get_logger(), "on_shutdown (from %s)", from.label().c_str());
             timer_.reset();
             return CallbackReturn::SUCCESS;
           }

         private:
           rclcpp::TimerBase::SharedPtr timer_;
         };

         int main(int argc, char ** argv)
         {
           rclcpp::init(argc, argv);
           auto node = std::make_shared<Blinker>();

           // Ctrl-C: to Finalized while the context is still valid.
           rclcpp::contexts::get_global_default_context()->add_pre_shutdown_callback(
             [node]() {
               node->deactivate();
               node->shutdown();
               RCLCPP_INFO(node->get_logger(), "State: %s", node->get_current_state().label().c_str());
             });

           RCLCPP_INFO(node->get_logger(), "State: %s", node->get_current_state().label().c_str());
           node->configure();
           node->activate();
           RCLCPP_INFO(node->get_logger(), "State: %s", node->get_current_state().label().c_str());

           rclcpp::spin(node->get_node_base_interface());
           rclcpp::shutdown();
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import rclpy
         from rclpy.lifecycle import Node, TransitionCallbackReturn
         from rclpy.signals import SignalHandlerOptions


         class Blinker(Node):

             def __init__(self):
                 super().__init__('blinker')
                 self.timer = None

             def on_configure(self, state):
                 self.get_logger().info('on_configure')
                 return TransitionCallbackReturn.SUCCESS

             def on_activate(self, state):
                 self.get_logger().info('on_activate')
                 self.timer = self.create_timer(1.0, lambda: self.get_logger().info('Active'))
                 return TransitionCallbackReturn.SUCCESS

             def on_deactivate(self, state):
                 self.get_logger().info('on_deactivate')
                 self.destroy_timer(self.timer)
                 return TransitionCallbackReturn.SUCCESS

             def on_shutdown(self, state):
                 self.get_logger().info(f'on_shutdown (from {state.label})')
                 return TransitionCallbackReturn.SUCCESS


         def main():
             # Ctrl-C is a KeyboardInterrupt: the context stays valid for the last transitions.
             rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
             node = Blinker()
             node.trigger_configure()
             node.trigger_activate()
             try:
                 rclpy.spin(node)
             except KeyboardInterrupt:
                 node.trigger_deactivate()
                 node.trigger_shutdown()
             node.destroy_node()
             rclpy.shutdown()


         if __name__ == '__main__':
             main()


Run:

.. code-block:: bash

   ros2 run ros2_web_cpp ex10_lifecycle        # Ctrl-C to end

Output (C++):

.. code-block:: text

   [INFO] [1798190716.531501632] [blinker]: State: unconfigured
   [INFO] [1798190716.531592120] [blinker]: on_configure
   [INFO] [1798190716.531602105] [blinker]: on_activate
   [INFO] [1798190716.531620315] [blinker]: State: active
   [INFO] [1798190717.532064620] [blinker]: Active
   [INFO] [1798190718.532140016] [blinker]: Active
   [INFO] [1798190719.532135031] [blinker]: Active
   [INFO] [1798190720.010466903] [rclcpp]: signal_handler(signum=2)
   ...

.. rubric:: CROM

One way of running: ``step()`` and ``run(crom::hz(1.0))``. The program takes itself through its life cycle, as in ROS 2: ``configure`` and ``activate`` before ``run``, ``deactivate`` and ``shutdown`` after, each with its ``on_transition()``; ``transition(t)`` uses the class's own ``on_transition()``, and ``crom::to_string`` gives the word of a state or a transition. Transitions made by hand before ``run`` are kept: the run goes on from where the program left the component, never back. Returning ``false`` refuses a transition; an exception in ``on_transition()`` is a failure, and goes where ``rclcpp_lifecycle`` sends one, the error processing: the component receives ``error``, its code decides whether it is unconfigured again or finalized for good, and the run ends with that error.

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include "crom/crom.hpp"

         class Blinker : public crom::Component
         {
         public:
           Blinker()
           : crom::Component("blinker")
           {
             start_in(crom::State::Unconfigured);
           }

           // The step: runs only while active.
           void step(crom::Cycle &) override {info("Active");}

           // Its code for each transition: transition() and the run call it.
           bool on_transition(crom::Transition transition) override
           {
             info("on_%s", crom::to_string(transition).c_str());
             return true;
           }
         };

         int main(int argc, char ** argv)
         {
           crom::init(argc, argv);
           Blinker node;
           node.transition(crom::Transition::Configure);
           node.transition(crom::Transition::Activate);

           node.run(crom::hz(1.0));  // goes on from active, until Ctrl-C

           node.transition(crom::Transition::Deactivate);
           node.transition(crom::Transition::Shutdown);
           node.info("State: %s", crom::to_string(node.state()).c_str());
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         #!/usr/bin/env python3
         import crom


         class Blinker(crom.Component):

             def __init__(self):
                 super().__init__('blinker')
                 self.start_in('unconfigured')

             def step(self, cycle):
                 """Runs only while active."""
                 self.info('Active')

             def on_transition(self, name):
                 """Its code for each transition: transition() and the run call it."""
                 self.info(f'on_{name}')
                 return True


         if __name__ == '__main__':
             crom.init()
             node = Blinker()
             node.transition('configure')
             node.transition('activate')
             node.run(hz=1.0)  # goes on from active, until Ctrl-C
             node.transition('deactivate')
             node.transition('shutdown')
             node.info(f'State: {node.state}')


Run:

.. code-block:: bash

   ros2 run crom_web_cpp ex10_lifecycle

Output (C++):

.. code-block:: text

   [INFO] [1798194860.749938648] [blinker]: on_configure
   [INFO] [1798194860.749981413] [blinker]: on_activate
   [INFO] [1798194860.751318406] [blinker]: Active
   [INFO] [1798194861.751459168] [blinker]: Active
   [INFO] [1798194862.751452168] [blinker]: Active
   [INFO] [1798194863.751452329] [blinker]: Active
   [INFO] [1798194864.751463172] [blinker]: on_deactivate
   [INFO] [1798194864.751493693] [blinker]: on_shutdown
   [INFO] [1798194864.751498968] [blinker]: State: finalized

Output (Python):

.. code-block:: text

   [INFO] [1798194870.195294753] [blinker]: on_configure
   [INFO] [1798194870.195366400] [blinker]: on_activate
   [INFO] [1798194870.196629766] [blinker]: Active
   [INFO] [1798194871.196912102] [blinker]: Active
   [INFO] [1798194872.196766753] [blinker]: Active
   [INFO] [1798194873.196865201] [blinker]: Active
   [INFO] [1798194874.163666589] [blinker]: on_deactivate
   [INFO] [1798194874.163705787] [blinker]: on_shutdown
   [INFO] [1798194874.163726087] [blinker]: State: finalized

Adopting CROM, one loop at a time
=================================

Nothing has to change at once.

#. Keep your ROS 2 nodes, launch files, tools and visualisations.
#. Give the loop that matters most to CROM, inside its node, as an activity. Look at it
   with ``crom ps``. This alone tells you how late it runs today.
#. Add a deadline, a reaction, real time, as the loop needs them.
#. Write as components the parts where the data must be fresh by contract, or the order
   fixed. They join the graph like any node.
#. When the system matters as a whole, describe it in a system file and let ``crom check``
   verify it.

You can stop at any step, and what you have is still a ROS 2 system.

That is how EasyNav runs on CROM: the same algorithms, plugins and parameters, its
components in CROM chains, while RViz, the ROS 2 command line, Gazebo and its own terminal
UI keep working with it. See :doc:`../book/ch14_system`.
