Topics and messages
###################

A name and a message type connect a talker and a listener. The talker publishes
once per second and the listener wakes when its input changes. The example uses the
ROS 2 type ``example_interfaces/msg/String`` on ``/chatter``. With the
:ref:`ROS 2 graph connected <ros2-graph-setup>`, an ordinary ROS 2 publisher can
send to a CROM listener, and an ordinary ROS 2 subscriber can receive from a
CROM talker. Use the same topic name and ROS 2 interface type in either case.
In C++ the CROM binding has its own header and namespace. See
:ref:`crom-message-bindings` for the package dependencies.

Use a ROS 2 subscription when receiving a message should dispatch a callback.
Use a CROM input when a scheduled computation needs to choose when it consumes
data. For a controller running every 2 ms, the input can hold one sample for the
step and let it check the sample's age before computing a command.

.. code-block:: cpp

   #include "crom/crom.hpp"
   #include "crom/example_interfaces/msg/string.hpp"

   using crom::example_interfaces::msg::String;

   class Listener : public crom::Component
   {
   public:
     Listener() : crom::Component("listener")
     {
       chatter_ = connect_in<String>("/chatter");
       activity("read", crom::on_new_data(chatter_), &Listener::read);
     }

   private:
     void read(crom::Cycle &)
     {
       if (const auto * message = chatter_.get()) {
         info("%s", message->data.c_str());
       }
     }

     crom::In<String> chatter_;
   };

Use ``drain()`` when the listener should process each new message still retained
by the writers. Where ``get()`` reads the latest value, ``drain()`` calls a
handler for each retained unread message, preserving each writer's publication
order. The handler receives the message and its ``crom::SampleInfo``. If nothing
new is available, ``drain()`` returns zero without calling the handler.
For a talker to retain more than its latest message, configure its output
:ref:`history <topic-history>`. Replace ``Listener::read`` with the version
below to log each retained message.

.. code-block:: cpp

   void read(crom::Cycle &)
   {
     chatter_.drain([this](const String & message, const crom::SampleInfo &) {
       info("%s", message.data.c_str());
     });
   }

The talker connects its publisher with ``connect_out<String>("/chatter")`` and
calls ``set`` from its step. With either version of ``read``, the listener runs
when its input changes. Use ``crom::run(talker, listener)`` to run both components
in one process, or try the complete examples in separate terminals.

.. code-block:: console

   $ ros2 run crom_examples talker_cpp
   $ ros2 run crom_examples listener_cpp

With the CROM talker running, use the standard ROS 2 topic tools from another
terminal to inspect its type and read a greeting.

.. code-block:: console

   $ ros2 topic info /chatter
   $ ros2 topic echo /chatter --once

Use ``crom top`` to see the topic's writers, readers, rate and memory use. Use
``crom why /chatter`` to find out why a value is missing. Both commands are covered
in :doc:`ch08_watching`.

:ref:`Input and output operations <api-topics>` · :ref:`Message types and conversions <api-messages>`

Going deeper into topics and messages
=====================================

.. _crom-message-bindings:

Use a ROS 2 interface in CROM
-----------------------------

The examples below use ``example_interfaces/msg/String``. Start with the
library dependencies in :doc:`ch02_getting_ready` and add the interface
dependencies for your binding.

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      Add ``<depend>crom_example_interfaces</depend>`` to ``package.xml``.
      This package exports the CROM headers and CMake target for the interface.

      .. code-block:: cmake

         find_package(crom_example_interfaces REQUIRED)
         target_link_libraries(listener crom::example_interfaces)

      This gives you ``crom::example_interfaces::msg::String``. For types from
      ``geometry_msgs``, use ``crom_geometry_msgs`` and ``crom::geometry_msgs``.
      A node that also uses the ROS 2 representation links its ROS 2 interface
      target and includes the :ref:`conversion header <ros2-message-conversions>`
      where values cross between the two APIs.

   .. tab-item:: Python
      :sync: python

      Add ``<exec_depend>example_interfaces</exec_depend>`` to ``package.xml``.
      CROM constructs the message class from the installed ROS 2 definition on
      the first lookup.

      .. code-block:: python

         import crom

         String = crom.message('example_interfaces/msg/String')
         greeting = String()
         greeting.data = 'Hello World'

      ``String`` here is the CROM class. When passing values to or from a ROS 2
      node in the same process, copy the fields between the two classes.

   .. tab-item:: Rust
      :sync: rust

      Add ``<depend>crom_example_interfaces</depend>`` to ``package.xml`` and
      locate the package before collecting the Cargo arguments.

      .. code-block:: cmake

         find_package(crom REQUIRED)
         find_package(crom_example_interfaces REQUIRED)
         crom_cargo_args(CARGO_ARGS)

      In ``Cargo.toml``, add the generated crate under the name you import in
      your program.

      .. code-block:: toml

         [dependencies]
         crom = "0.0.1"
         example_interfaces = { package = "crom_example_interfaces", version = "0.0.1" }

      .. code-block:: rust

         use example_interfaces::msg::String;

         let greeting = String { data: "Hello World".into() };

:ref:`Message types and conversions in the API reference <api-messages>`

.. _ros2-message-conversions:

Convert between CROM and ROS 2 values in C++
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The conversion header includes both representations. Here ``message`` is a
``crom::geometry_msgs::msg::TwistStamped``.

.. code-block:: cpp

   #include "crom/ros/geometry_msgs/msg/twist_stamped.hpp"

   geometry_msgs::msg::TwistStamped ros = crom::to_ros(message);
   auto copy = crom::from_ros(ros);

.. _generate-crom-types-for-an-interface-package:

Generate bindings for your own interfaces
-----------------------------------------

Declare ``crom_idl`` as a dependency in ``package.xml``. Add
``crom_interface_package`` to the interface package's ``CMakeLists.txt``
alongside the existing ROS interface generation.

.. code-block:: cmake

   find_package(crom_idl REQUIRED)
   crom_interface_package(${PROJECT_NAME} DEPENDS std_msgs geometry_msgs)

List under ``DEPENDS`` the packages whose types appear in your interfaces.
This example also declares ``crom_std_msgs`` and ``crom_geometry_msgs`` in
``package.xml``. The build generates the CROM C++ headers and Rust crate from
the same ``.msg``, ``.srv`` and ``.action`` definitions.

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom generate cpp`, `crom generate rust`, `crom generate ada`, `crom generate ts`

Inputs and outputs
------------------

``connect_in`` opens a topic for reading (an **input**) and ``connect_out`` for writing (an
**output**). An input can connect before a writer exists. One topic can have several CROM
or ROS 2 writers. Each CROM writer has a configurable reader limit.

.. list-table::
   :header-rows: 1
   :widths: 20 38 42

   * - Requirement
     - ROS 2 subscription with an executor
     - CROM input in a scheduled step
   * - Consume on arrival or on a schedule
     - The executor dispatches callbacks for messages available in the
       middleware history. To consume from a separate periodic callback,
       the application can cache the latest sample.
     - Declare the input in the activity's schedule. CROM gives that step a
       stable view of the input from the start of its cycle.
   * - Read only the newest state
     - ``KeepLast`` with depth one limits the pending history to one sample.
       The subscription still has its own callback.
     - ``get()`` reads the latest value available to the cycle. A slow control
       loop can use the newest scan or setpoint without processing a backlog.
   * - Handle stale data
     - QoS deadline expresses the expected interval between messages. Lifespan
       controls expiry in the middleware. The application decides what the
       control step does with its cached data.
     - Check age at the point of use with ``get_fresh(age)`` or declare a
       :ref:`freshness contract <topic-freshness>` that holds the cycle when
       its input is stale. Choose ``get_fresh`` when the step must still run
       to apply a fallback, such as braking.

ROS 2 QoS remains useful for how data travels between endpoints.
`ROS 2 QoS policy definitions <https://github.com/ros2/rmw/blob/rolling/rmw/include/rmw/types.h>`__.

The step can choose how it reads the input.

.. list-table::
   :header-rows: 1
   :widths: 22 40 38

   * - The step asks
     - What it gives
     - When to use it
   * - ``get()``
     - The latest value, or nothing if nothing was ever written
     - The usual reading of a state: the scan, the pose, the order
   * - ``get_fresh(age)``
     - The latest value only if it is at most that old, or nothing
     - When the step has something to do **without** the data: brake, hold, use a default
   * - ``age()``
     - How old the value last read is, by the clock of the domain
     - To decide by yourself, or to say it in a message for people
   * - ``updated()``
     - Whether a value newer than the last one read is available
     - To do work only once per new value (a costly computation, a log line)
   * - ``drain(f)``
     - The new value of **every** writer, oldest first, each with its writer, its number
       and its stamp
     - Topics fed by several sources (``/tf``), and events that must not be lost (below)
   * - ``view()``
     - The latest value with borrowed fields in Rust and C++. Python borrows byte fields through ``BytesView``.
     - Big messages: images, point clouds
   * - ``info()``
     - The sequence number, the stamp and the writer of the value last read, and how many
       messages of that writer were lost just before it (``lost``)
     - To know who wrote, and whether something was lost on the way
   * - ``refused()``, ``invalid_times()``, ``lost()``
     - How many samples this input refused (they did not decode, or their check failed),
       how many came with a stamp from the future, and how many it lost
     - To see, from the step or from a test, what never reached the step
   * - ``has_writer()``, ``writers()``
     - Whether the topic has live writers, and how many
     - To tell "nothing yet" from "nobody writes"

**A value is accepted whole, or not at all.** What an input holds (the value, its
``info()``, how long it is good for, the topic it came from) always belongs to one sample.
A sample that does not decode is **refused**: the input keeps the value it had, with that
value's own expiry, and counts it in ``refused()``. A malformed message never brings an
expired order back to life. A stamp later than now (beyond what the clocks of the domain may
differ) is an **invalid time**: it is not taken as fresh, it is counted in
``invalid_times()``, and for a freshness contract (below) it counts as stale. The same rules
hold in every language, because the core decides them, not the language.

On the other side there is one call: ``set(value)`` publishes. The value is encoded
straight into shared memory, and the call returns its sequence number. The writer never
waits for a reader.

``get()`` decodes the message into a value of your own, so the data is copied. That is
nothing for a ``Twist`` and a lot for an image. C++ and Rust can borrow strings
and byte buffers in the view. Python exposes borrowed byte buffers as ``BytesView``.
The view is valid only while the binding keeps the sample, and a subsequent
read can invalidate it.

.. code-block:: cpp

   if (const auto image = camera.view()) {
     process(image->data.data(), image->data.size(), image->encoding);
   }

Read an input with one of the two, ``get()`` or ``view()``: each is a reading, and
``updated()`` then says whether a newer value came.

.. _topic-history:

Process events from a bounded history
-------------------------------------

The latest value is all a topic of state needs. For events, requests and messages for
people, every message matters. An output can keep its last messages with ``history``:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Options options;
         options.history = 32;
         auto events = component.connect_out<Event>("/events", options);

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         events = component.connect_out(Event, '/events', crom.Options(history=32))

Use ``drain`` to read retained events. It reads messages from each writer in
publication order and merges writers by publication time. It omits expired
samples. When the history fills, a new message can overwrite an unread one.
The next sample from the same writer reports the gap in ``SampleInfo.lost``.
The input's ``lost()`` and the ``LOST`` column in ``crom ps`` show detected losses.

Use ``get`` for the latest sample across all writers. Use ``drain`` when each
source matters, as with ``/tf``. If multiple writers are intentional, declare
the topic in ``multi:`` for :doc:`ch14_system`. Configure each writer's
history for the rate it produces and check the loss counter under load.

Connection options
------------------

:ref:`api-topics` links to the binding declarations and their defaults.

.. list-table::
   :header-rows: 1
   :widths: 26 74

   * - Option
     - What it says
   * - ``history``
     - How many of its last messages an output keeps for the readers that drain (0: only
       the latest value)
   * - ``depth``, ``reliable``, ``transient_local``
     - The QoS the topic announces to ROS 2 nodes, for their own queues (depth 10,
       reliable and volatile by default, as in ROS 2). An input with ``transient_local``
       also asks for what its writers still keep from before it arrived, ROS 2 nodes
       included, as a ROS 2 subscriber does
   * - ``local``
     - The topic never leaves this machine: an output is not sent outside, and an input is
       not fed from outside
   * - ``capacity``, ``fixed``, ``max_readers``
     - Storage and the maximum readers per writer (64 by default). See
       :ref:`topic-storage`.
   * - ``integrity``
     - The writer attaches an integrity check that the reader verifies. See
       :ref:`topic-integrity`.
   * - ``valid_for``
     - A publication lifetime enforced by CROM readers on the same host. An
       expired sample is unavailable to those readers. See :ref:`topic-integrity`
       and :ex:`rt_deadman`. Remote and ROS 2 readers have their own delivery
       and freshness rules.
   * - ``wait_free_readers``
     - How many readers reading at once the writer never waits for (a few if not given)

The picture of the inputs
-------------------------

When a cycle begins, CROM looks once at every input given to ``run`` and keeps what each
one holds. That is the **picture**. During the whole step, ``get()``, ``view()`` and
``get_fresh()`` answer from the picture, and ``updated()`` says whether the cycle began
with a new value. What is published while the step runs is for the next cycle.

Why it matters:

- **Two reads never disagree.** A step that reads the pose at its start and again at its
  end gets the same pose, without a lock and without a copy made by hand.
- **Several inputs belong to the same instant.** The scan and the pose a step works on are
  those that were there when the cycle began, both. Neither is "the one that happened to
  arrive while I was computing".
- **The step can be reasoned about.** Its result depends on the picture and on what the
  step keeps, and on nothing else. That is what makes a replay give the same figures
  (below).

``drain`` is the exception, on purpose: it still looks at the topic when it is called. It
is a way to take messages, not to look at a state.

.. _topic-freshness:

Freshness as a contract
-----------------------

:ref:`Signatures by language <api-fresh-read>`

A value has an age: the time since its writer published it, by the clock of the domain.
A loop can decide whether a ROS callback delivered an order recently enough. A component
can **declare** it:

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         // In the constructor:
         scan_ = connect_in<crom::sensor_msgs::msg::LaserScan>("/scan");
         cmd_ = connect_out<crom::geometry_msgs::msg::Twist>("/cmd_vel");
         scan_.set_max_age(150ms);
         schedule(crom::hz(100.0).inputs(scan_));

         // The step:
         void step(crom::Cycle & cycle) override
         {
           const auto * reading = scan_.get();      // never null here: the contract says so
           cmd_.set(compute(*reading, cycle.now()));
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         # In __init__:
         self.scan = self.connect_in('sensor_msgs/msg/LaserScan', '/scan')
         self.cmd = self.connect_out('geometry_msgs/msg/Twist', '/cmd_vel')
         self.scan.max_age = 0.15
         self.schedule(hz=20.0, inputs=self.scan)

         def step(self, cycle):
             reading = self.scan.get()          # never None here: the contract says so
             self.cmd.set(compute(reading, cycle.now))

An input with ``max_age`` must have a value that recent when the cycle begins, or **the
step does not run in that cycle**. The cycle is **held**:

- it is counted: ``held`` in the report of ``run`` and in ``crom ps``, whose state says
  ``held`` instead of ``running`` while it lasts;
- the schedule goes on: the next cycle starts at its instant and looks again. When a
  fresh value is back, the step runs again, with nothing to restart;
- nothing is published by the step, because it did not run. The readers of its outputs
  see their age grow, and their own contracts do their work. Staleness travels down the
  chain by itself.

An input that never had a value holds the cycle too: inside the step, ``get()`` is never
empty for an input with a contract. Freshness is judged on accepted values only: a sample
that arrived but was refused does not make the input fresh, and one with a stamp from the
future (``InvalidTime``) holds the cycle as a stale one does.

A component that stays held may need more than waiting. ``on_stale`` in the schedule
reacts after a number of cycles held **in a row**, with the reactions of :doc:`deadlines and reactions <ch04_deadlines>`:
``.on_stale(crom::Miss::Stop, 5)`` in C++, ``on_stale=('stop', 5)`` in Python. ``Warn``
says it, at most every ten seconds; ``Deactivate`` takes the component to inactive;
``Fault`` runs its error processing; and ``Stop`` ends the run, which says why
(``crom::Stop::Stale``). With nothing declared, the cycles are held and counted, and
that is all.

``max_age`` or ``get_fresh``
----------------------------

Both look at the same age. The difference is who decides what happens without the data:

.. list-table::
   :header-rows: 1
   :widths: 20 40 40

   * -
     - ``max_age`` on the input
     - ``get_fresh(age)`` in the step
   * - Who decides
     - CROM, before the step
     - The step
   * - Without fresh data
     - The step does not run; the cycle is held and counted
     - The step runs, and gets nothing from that call
   * - Who knows about it
     - Everybody: ``crom ps`` (``held``), ``on_stale``, and ``crom check``, which
       verifies before anything runs that the writer can keep it (:doc:`system checks <ch14_system>`)
     - Only your code
   * - Use it when
     - The step has **nothing useful to do** without the data: a filter, a planner, a
       controller that follows a pose
     - The step has **something to do precisely then**: the last stage before the
       hardware, which must brake

The motor of this chapter is of the second kind. If its order is old it must not stop
running: it must run, and brake. So it uses ``get_fresh(200ms)`` and takes "no order" as
"speed zero". A component can use both on different inputs: a contract on the pose it
cannot work without, and ``get_fresh`` on an optional hint.

The same ideas in a program you can run: :ex:`relay` reads ``/chatter`` and writes what it
heard on ``/relay``, twice per second, and accepts data at most 2.5 s old.

.. example:: relay

.. code-block:: console

   $ ros2 run crom_examples relay
   $ ros2 run demo_nodes_cpp talker
   $ crom ps

Each step says whether what it heard is ``new`` or the same value ``again``
(``updated()``). Stop the talker: after 2.5 s the relay stops relaying, and ``held`` grows
in ``crom ps``. Start it again and the relay says how many cycles were held. With a number
of milliseconds as its argument every step takes that long, so ``relay 700`` is always
late: the deadline of :doc:`deadlines and reactions <ch04_deadlines>`, on a component.

.. _freshness-ros-callback:
.. _never-a-stale-order:

Freshness for ROS 2 callbacks
-----------------------------

For data passed directly from a ROS 2 callback to a CROM activity in the same
process, see :ref:`shared-command-freshness`. The example there stamps commands
on arrival and shows the loop's reaction when they stop coming.

How the data travels
--------------------

**Between components of the same machine, the data never leaves shared memory.** Each
writer owns the memory of what it writes, and its readers look at it there.

**To and from everything else** (a ROS 2 node, a component on another machine) the data
goes through the daemon, ``cromd``, which speaks Zenoh as ``rmw_zenoh`` does. What comes
from outside it writes into shared memory, stamped with the time of this machine, and
from there on it is one more piece of data for the component, with its age. What goes out
it sends only while somebody outside subscribes to the topic.

.. list-table::
   :header-rows: 1
   :widths: 24 38 38

   * -
     - Between components of a machine
     - With ROS 2 nodes and other machines
   * - The path
     - Shared memory, writer to reader
     - Shared memory, ``cromd``, Zenoh
   * - The daemon
     - Not in the way: the data keeps flowing if it is not running
     - Needed: it is the one place where what leaves and enters the machine is decided
   * - Copies
     - A writer encodes straight into shared memory; a reader copies when it decodes
       (``get``) or not at all (``view``)
     - Those of any network
   * - Timing
     - Fixed storage supports steady-state reads and writes without allocation or system calls
     - That of the network and of the middleware

Readers map the writer's memory read-only. ``cromd`` removes a failed writer
from discovery. A reader can keep that writer's last value until it expires,
while ``has_writer()`` reports whether a writer is live. Set a
:ref:`freshness limit <topic-freshness>` when a retained value has a limited
useful life. See :doc:`../critical/threat-model` for the limits of process
and user isolation.

The motor, as a component
-------------------------

A component is written as a class. Its constructor connects its ports and says **how it
runs**: ``schedule(...)``, with the same rates, deadlines and real time as an activity. Its
``step`` is what runs each time. ``run()`` runs it.

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include <algorithm>
         #include <chrono>

         #include "crom/crom.hpp"
         #include "crom/geometry_msgs/msg/twist_stamped.hpp"

         using crom::geometry_msgs::msg::TwistStamped;
         using namespace std::chrono_literals;

         class Motor : public crom::Component
         {
         public:
           Motor()
           : crom::Component("motor")
           {
             order_ = connect_in<TwistStamped>("/cmd_vel");
             velocity_ = connect_out<TwistStamped>("/motor/velocity");
             max_accel_ = param("max_accel", 2.0);
             // How it runs: every 2 ms, a picture of its order at each cycle.
             schedule(crom::every(2ms).deadline(1ms).realtime(crom::Realtime::IfPermitted).inputs(order_));
           }

           void step(crom::Cycle & cycle) override
           {
             const auto * asked = order_.get_fresh(200ms);   // nullptr if there is none, or it is older
             const double wanted = asked ? asked->twist.linear.x : 0.0;
             const double most = max_accel_.get() * 0.002;
             speed_ += std::clamp(wanted - speed_, -most, most);
             state_.header.stamp = cycle.now().to_msg<crom::builtin_interfaces::msg::Time>();
             state_.twist.linear.x = speed_;
             velocity_.set(state_);
           }

         private:
           crom::In<TwistStamped> order_;
           crom::Out<TwistStamped> velocity_;
           crom::Param<double> max_accel_;
           double speed_ = 0.0;
           TwistStamped state_;
         };

         int main(int argc, char ** argv)
         {
           crom::init(argc, argv);
           Motor motor;
           motor.run();
           return 0;
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         import crom

         Order = crom.message('geometry_msgs/msg/TwistStamped')
         Stamp = crom.message('builtin_interfaces/msg/Time')


         class Motor(crom.Component):

             def __init__(self):
                 super().__init__('motor')
                 self.order = self.connect_in(Order, '/cmd_vel')
                 self.velocity = self.connect_out(Order, '/motor/velocity')
                 self.max_accel = self.param('max_accel', 2.0)
                 self.speed = 0.0
                 # How it runs: every 2 ms, a picture of its order at each cycle.
                 self.schedule(period=0.002, deadline=0.001, inputs=self.order)

             def step(self, cycle):
                 asked = self.order.get_fresh(0.2)   # None if there is none, or it is older
                 wanted = asked.twist.linear.x if asked is not None else 0.0
                 most = self.max_accel.get() * 0.002
                 self.speed += min(max(wanted - self.speed, -most), most)
                 state = Order()
                 state.header.stamp = cycle.now.to_msg(Stamp)
                 state.twist.linear.x = self.speed
                 self.velocity.set(state)


         if __name__ == '__main__':
             crom.init()
             Motor().run()

Compare it with :ex:`ros2_with_crom`: there is no ``rclcpp`` node with its callbacks, no
``Shared`` at the border and no stamp put by hand. And still you can command it with ``ros2 topic pub`` and look at it
with ``ros2 topic echo``, as before:

.. code-block:: console

   $ ros2 topic pub -r 20 /cmd_vel geometry_msgs/msg/TwistStamped "{twist: {linear: {x: 0.5}}}"
   $ ros2 topic echo /motor/velocity --field twist.linear.x
   $ ros2 node list
   /motor
   $ ros2 param set /motor max_accel 1.0

.. _ros2-interoperability:

ROS 2 interoperability
----------------------

With the Zenoh router running and ``rmw_zenoh_cpp`` selected, ROS 2 and CROM discover
each other's endpoints and exchange values with the same ROS type identity.
See :ref:`generate-crom-types-for-an-interface-package` for custom interfaces.

The daemon supplies type descriptions to ROS tools. Reliability, durability and depth
follow ``rmw_zenoh``. Its deadline, lifespan and liveliness policies do not enforce a
CROM timing contract. Use input freshness and output validity for the local data
path. For remote header timestamps and clock uncertainty, see :doc:`ch10_time`.

**What crosses machines is checked.** Every message one CROM machine sends another (a
sample, a request, a reply) carries a CRC-32C of its bytes, its topic, its number and its
stamp, made by the sending daemon as it reads the message and verified by the receiving
one before it writes it into shared memory or answers with it. A message that does not
match is never handed to a reader: the daemon counts it (``refused_in``) and says so in
its log at most every ten seconds. A refused sample is told lost to its readers, as a gap
before the next message of that writer; a refused request or reply leaves its client
without an answer, which it is told as ``Error::Lost`` with the cause ``Loss::OnLink``.
A message from a ROS 2 node carries no check and is taken as it comes, unless its topic is
declared with ``integrity`` (:ref:`topic-integrity`). The check costs about 1 µs per KiB of
message, half at each end.

**What the link loses is counted.** A topic with history is never dropped in silence by a
congested link: the sending daemon waits instead, and local writers never wait for it. The
receiving daemon counts the gaps in each writer's numbers and tells them as losses of that
writer, as a local loss is told (``SampleInfo.lost``, ``lost()``, ``LOST`` in ``crom ps``).
A request or an answer lost between machines is told to its client as ``Error::Lost`` with
the cause ``Loss::OnLink``. A latest-only topic may skip values on a congested link: the
next value replaces them.

Use ``local`` on a port to keep its data on the machine. To control what a
machine exports or imports, set ``network:`` in the
:ref:`system file <system-description>`. For authentication and per-machine
access rules, see :ref:`network access in deployment <network-access>`.

For DDS equipment, use the topic bridge:

.. crom-section:: /_external/CROM/docs/deploy.md
   :from-section: ### Hardware that speaks only DDS: `crom_dds_bridge`

.. _topic-remapping:

Remapping
---------

Names are moved as in ROS 2, with the same arguments:

.. code-block:: console

   $ ros2 run crom_examples listener --ros-args -r chatter:=/robot/chatter
   $ ros2 run crom_examples listener --ros-args -r __ns:=/robot1 -r __node:=ears

A rule points every topic, service or action the component calls ``chatter`` somewhere
else, before it connects. Relative, absolute and ``~`` names are resolved as ROS 2
resolves them, and the first rule that matches wins. A rule that cannot be read stops the
program with what is wrong in it: it is never ignored.

A component can also be rewired **while it runs**, from outside and without code for it:

.. code-block:: console

   $ crom remap /fusion
   /fusion (pid 4242)
     in  /scan                                    sensor_msgs/msg/LaserScan
     out /fused                                   sensor_msgs/msg/LaserScan
   $ crom remap /fusion /scan:=/scan_back --when-ready 2
   /fusion: in  /scan → /scan_back (was /scan)
   $ crom remap /fusion --reset

The change is made between two cycles, never in the middle of a step, and the ROS 2 graph
follows. With ``--when-ready`` an input switches only once its new topic has data, so it
is never left without a value. A service or an action moves as one, with all its hidden
topics. Several rules at once are all or nothing.

.. _topic-storage:

Storage and real-time reads
===========================

.. crom-section:: /_external/CROM/docs/memory.md
   :start-line: 2

.. _topic-integrity:

Integrity and expiry options
============================

.. crom-section:: /_external/CROM/docs/deploy.md
   :from-section: ## Checked messages: `integrity:`
   :until-section: ## Built here, or on the robot: `build_on`

.. _topic-graph-and-remapping-command-options:

Topic, graph and remapping command options
==========================================

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom remap`

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom node list`, `crom topic list`, `crom topic info`

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom topic echo` and `crom topic hz`

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom daemon`
