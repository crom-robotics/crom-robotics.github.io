Your first CROM component
#########################

A CROM component owns its schedule and its ports. Start with one schedule and one
``step``. Here the constructor starts a component called ``talker`` and registers one
step per second. Once you :ref:`connect ROS 2 to the domain <ros2-graph-setup>`,
``cromd`` exposes the component as a node in the ROS 2 graph. ROS 2 nodes can
discover it and use the interfaces it offers with their usual APIs. You will
add the first topic in :doc:`topics`.

Keep an existing ROS 2 node when a :ref:`standalone activity <timer-or-activity>`
already gives its loop the timing it needs. Use a CROM component when the loop's
schedule, input sampling and lifecycle need to be managed together. For example,
the scheduler can sample the inputs before control runs and hold the next step
when the component is deactivated.

.. code-block:: cpp

   #include "crom/crom.hpp"

   class Talker : public crom::Component
   {
   public:
     Talker() : crom::Component("talker")
     {
       schedule(crom::hz(1.0));
     }

     void step(crom::Cycle &) override
     {
       info("Hello World");
     }
   };

   int main(int argc, char ** argv)
   {
     crom::init(argc, argv);
     Talker talker;
     crom::run(talker);
   }

Run the component and inspect it from ROS 2. ``ros2 node info`` lists the
interfaces it currently exposes. ``crom ps`` shows its schedule and timing.

.. code-block:: console

   $ ros2 node list
   $ ros2 node info /talker

When there is one way of running a component, use its ``schedule`` and ``step``.
For two rates, declare two activities in the component and give each a member
function. You will build that arrangement in :ref:`activities-components`.

:ref:`Component and activities <api-scheduling>` · :ref:`Run reports <api-run>`

Going deeper into components
============================

What a component is
-------------------

A component is a participant with a name that connects to topics, by name and message
type, for reading or for writing. For ROS 2 it is a node like any other. The names follow
the ROS rules and resolve the same way, and the messages are the standard ones, with the
same type identity.

.. list-table::
   :header-rows: 1
   :widths: 32 68

   * - What you look at
     - What you see
   * - ``ros2 node list``
     - The component, as a node, with its publishers and subscriptions
   * - ``ros2 topic list|info|echo|hz``, RViz
     - Its topics, with the usual types. Other nodes publish to it and read from it
   * - ``ros2 param list|get|set|describe|dump``
     - Its :doc:`parameters`
   * - ``ros2 service``, ``ros2 action``, ``tf2_echo``
     - Its :doc:`services and actions <ch13_without_callbacks>` and :doc:`transforms`
   * - ``ros2 lifecycle``
     - Components that expose the standard :doc:`lifecycle services <ch09_life_cycle>`.
       ``crom lifecycle`` works on every component.
   * - ``ros2 bag``
     - It records and plays a system with components like any other

All of this goes through the daemon, ``cromd``, which connects the components with the
nodes that use ``rmw_zenoh`` (:doc:`getting started <../getting_started/index>`). What changes is inside the component: there is
no executor and there are no callbacks. Its step reads its inputs when its time comes.

**One way of executing, one schedule.** A component that does one thing at one rhythm (a
rate, or each time data or a request comes) declares it with ``schedule`` and writes its
``step``. That is the simplest form, and the one to use first. A component with **several**
ways of executing (a fast loop and a slow report, say) uses activities instead, one per way
(:ref:`activities-components`). Declaring a schedule and also making activities is an error at ``run``, which
says to make the step one more activity.

``schedule`` takes everything a schedule has: ``crom::hz(10.0)``, ``crom::every(2ms)``,
``crom::on_new_data(port)`` to run each time data comes, ``crom::on_request(server)`` for
the requests of a service (:doc:`services and actions <ch13_without_callbacks>`), with ``deadline``, ``realtime``, ``cpu`` and
``budget``. In Python they are keywords: ``hz=``, ``period=``, ``on_new_data=``,
``on_request=``. ``crom::run(motor, sensor, logger)`` (``crom.run(...)``) runs several
components, each with its own schedule in a thread of its own; ``motor.run()`` runs one in
the thread that calls it. A program that wants to give the rate from outside can still
write ``motor.run(crom::hz(10.0))`` (``motor.run(hz=10)``): it is ``schedule`` and ``run``
in one call. The declared schedule is the component's one cycle, so ``crom ps`` and the
report name it as the component (``/motor``), not as an activity. ``schedule`` also takes
``offset`` and ``priority`` (:doc:`ch03_first_loop`, :doc:`ch07_real_time`).

A C++ component stays where it was made: it is neither copied nor moved, because CROM
keeps pointers to its ports. Give several to a run as references, ``crom::run({motor,
sensor, chain})`` or a ``std::vector<crom::Runnable>`` (``crom.run([...])`` in Python). The
ports a schedule, an activity or a chain names are found when the run starts, so the order
in which a component connects them does not matter; one never connected, or gone, is an
error that names the activity, the component and the port, never a crash.

Components and nodes, together
------------------------------

A process can contain both an ``rclcpp`` node and CROM components: give both to
``crom::rclcpp::run(robot, node)`` (``crom_rclpy.run`` in Python). Across
processes, ``cromd`` joins their graph over Zenoh. See :ref:`ros2-interoperability`
for type conversions, QoS and bridging DDS topics.
