11. The CROM component
######################

In the first part the activities belonged to your program: CROM grouped them under the
name of the executable, with no extra nodes in the graph, and the data came in and went
out through your ROS 2 node. A **CROM component** is the way to write, with CROM, a piece
of the system that **reads and writes topics itself**, and for which CROM takes care of
everything you saw in the first part and of the data as well.

What a component is
===================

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
     - Its parameters (chapter 13)
   * - ``ros2 service``, ``ros2 action``, ``tf2_echo``
     - Its services, its actions and its transforms (chapter 13)
   * - ``ros2 lifecycle``
     - A component written to be driven (one with code for its transitions, or one that
       does not start active) is a managed node. ``crom lifecycle`` works on every
       component
   * - ``ros2 bag``
     - It records and plays a system with components like any other

All of this goes through the daemon, ``cromd``, which connects the components with the
nodes that use ``rmw_zenoh`` (chapter 2). What changes is inside the component: there is
no executor and there are no callbacks. Its step reads its inputs when its time comes.

The motor, as a component
=========================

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

**One way of executing, one schedule.** A component that does one thing at one rhythm (a
rate, or each time data or a request comes) declares it with ``schedule`` and writes its
``step``. That is the simplest form, and the one to use first. A component with **several**
ways of executing (a fast loop and a slow report, say) uses activities instead, one per way
(chapter 12). Declaring a schedule and also making activities is an error at ``run``, which
says to make the step one more activity.

``schedule`` takes everything a schedule has: ``crom::hz(10.0)``, ``crom::every(2ms)``,
``crom::on_new_data(port)`` to run each time data comes, ``crom::on_request(server)`` for
the requests of a service (chapter 13), with ``deadline``, ``realtime``, ``cpu`` and
``budget``. In Python they are keywords: ``hz=``, ``period=``, ``on_new_data=``,
``on_request=``. ``crom::run(motor, sensor, logger)`` (``crom.run(...)``) runs several
components, each with its own schedule in a thread of its own; ``motor.run()`` runs one in
the thread that calls it. A program that wants to give the rate from outside can still
write ``motor.run(crom::hz(10.0))`` (``motor.run(hz=10)``): it is ``schedule`` and ``run``
in one call.

Compare it with :ex:`ros2_with_crom`: there is no executor, no ``Shared`` at the border and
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

``connect_in`` opens a topic for reading (an **input**) and ``connect_out`` for writing (an
**output**). A topic does not need to exist to connect to it, and it can have any number
of writers and readers, components and ROS 2 nodes alike.

The first thing to know is that a topic **holds its latest value**. ``set`` writes it and
``get`` reads it, and there is no queue between them. If a writer publishes twice before a
reader looks, the reader sees the second value. That is what data that describes a state
needs (a scan, an odometry, a velocity command): a reader that is slower than its writer
works on the newest value, not on a backlog. A ROS 2 subscription keeps a queue (10
messages by default), which is the right choice for a general-purpose system where every
message is handed to a callback. Here nobody is called, so the step asks for what it wants:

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
     - The latest value read in place, without copying it (Rust and C++)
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
nothing for a ``Twist`` and a lot for an image. ``view()`` reads it where it is: strings
and byte buffers are borrowed from the shared memory until the next call on the input.

.. code-block:: cpp

   if (const auto image = camera.view()) {
     process(image->data.data(), image->data.size(), image->encoding);   // no copy
   }

Read an input with one of the two, ``get()`` or ``view()``: each is a reading, and
``updated()`` then says whether a newer value came.

Events that are not lost
------------------------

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

A reader that drains the topic then gets every one of them, in order, and ``cromd``
forwards every one of them to ROS 2. ``drain`` gives the messages of each writer in the
order they were written, and never one whose ``valid_for`` is over. The writer still never
waits: when the history is full the oldest messages go. **That loss is never silent**: each
message a drain gives says in its ``info`` how many of its writer were lost just before it
(``lost``), the input adds them up in ``lost()``, and ``crom ps`` shows them in its ``LOST``
column. ``get()`` still gives the latest value, which loses nothing by its nature.

The other options of a connection (``crom::Options``, ``crom.Options``) are few:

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
     - The memory of the topic and how many readers it admits (64). See "How much memory
       a topic takes", below
   * - ``integrity``
     - Its messages carry a check the writer adds and the reader verifies (chapter 14)
   * - ``valid_for``
     - For an output: how long each message is good for after it is published. Past that,
       every reader of CROM takes it as none: ``get`` gives nothing, ``get_fresh`` too, and
       a cycle whose input has a freshness contract is held. It is the writer saying "this
       order is worth 300 ms" (``crom::Options{}.with_valid_for(300ms)``,
       ``crom.Options(valid_for=0.3)``, ``valid_for:`` in the system file), so a reader
       that forgot its own ``max_age`` still does not act on it. ROS 2 nodes see it as the
       lifespan of the topic. The :ex:`rt_deadman` example uses it. Like every duration
       given to CROM (``max_age``, periods, deadlines), a negative one, one that is not a
       number or infinite, or a positive one so small that it rounds to zero nanoseconds is
       an error, in every language
   * - ``wait_free_readers``
     - How many readers reading at once the writer never waits for (a few if not given)

What ``run`` gives
==================

A component's schedule is the activity of the first part, with more:

- **A picture of the inputs.** What each of the inputs of its schedule (``.inputs(...)``,
  ``inputs=``) held when the cycle began is what ``get()`` gives during the whole step,
  whoever publishes meanwhile.
- **Freshness as a contract.** An input can say how old its value may be, and the step
  does not run without it.
- Everything else from the first part: a rate without drift, the deadline, the reactions,
  the budget, real time, the trace, and the life cycle (its ``on_transition``, chapter 9).

The threads are those of chapter 3. ``motor.run()`` runs the step in the thread that calls
it, so the simplest component has no other thread at all. ``crom::run(a, b)`` gives each
component a thread of its own. Chapter 12 shows components with several activities.

The picture of the inputs
=========================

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

Freshness as a contract
=======================

A value has an age: the time since its writer published it, by the clock of the domain.
In chapter 5 the loop decided by hand whether the order was recent enough. A component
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
reacts after a number of cycles held **in a row**, with the reactions of chapter 4:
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
       verifies before anything runs that the writer can keep it (chapter 14)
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
late: the deadline of chapter 4, on a component.

How the data travels
====================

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
     - Bounded: no system call and no allocation to read or to write, once running
     - That of the network and of the middleware

What that means for a step:

- **Nobody waits for anybody.** A reader never blocks a writer, and a slow or stopped
  reader does not make it wait. A step that reads does not wait either: the value is
  there or it is not.
- **Nobody breaks anybody.** Readers map the memory of a writer read-only, and the
  memory of a domain belongs to the user who runs it. When a component dies, even with
  ``kill -9``, ``cromd`` takes it out of the graph and frees what it held within a
  fraction of a second, and the other writers and readers of its topics are not
  disturbed. A reader keeps the last value of a writer that is gone, and can tell that
  it has no writer (``has_writer()``).
- **The age is the real one.** The stamp is put by whoever publishes, with the clock of
  the domain, and freshness is judged with that same clock. No callback has to stamp
  the data on arrival, as the one of chapter 5 did.

This is the reason to write the parts of a control chain as components of one machine:
from the sensor to the motor, nothing in the path depends on the network or on an
executor. The rest of the system, which can be anything, is still there on the other side
of the daemon.

How much memory a topic takes
=============================

You never have to size a topic, unless you want a guarantee for real time.

- **A type with a largest message** (no unbounded strings or sequences, such as
  ``geometry_msgs/msg/Twist``) gets exactly that room. It never grows.
- **Any other type** (``sensor_msgs/msg/LaserScan``) starts with 4 KiB. When a message
  does not fit, the writer makes the topic large enough for it, to the next power of two,
  and the message is published like any other. A declared ``capacity`` is where such a
  topic starts.
- **A fixed topic** (``fixed`` in the options) reserves all its memory when it is made
  and never grows. A message that does not fit is an error that says both sizes, and
  nothing is published. It needs a known size: from the type, or a declared ``capacity``.

Growing reserves memory and makes system calls, which a real-time step must not do. So a
cycle declared real-time makes the topics it writes fixed by itself, before it starts: at
the largest message of the type, or at the capacity declared. That is why :ex:`system_ordered`, in
the next chapter, declares the room of what it writes in real time:

.. code-block:: cpp

   auto raw = camera.connect_out<String>("/raw", crom::Options::with_capacity(64));

Every topic takes its memory when it is made. A shared memory that is full is an error
then, which says how much was needed and how much is left, never a process killed when it
writes. ``crom top`` shows what each topic takes (``MEM``), and ``crom check`` adds it up
for the whole machine before anything runs (chapter 14). The :ex:`rt_memory` example of
``crom_examples`` shows a topic that grows and one that is fixed.

Why the data is now deterministic too
=====================================

Chapter 10 ended at a limit: what arrives through callbacks arrives when the executor
delivers it. With components that limit is gone, for three reasons you have just seen:

- **The step sees what there was when the cycle began** (the picture), not what an
  executor delivered when it could.
- **The data does not wait in a queue**, and its age is the real one.
- **In a lockstep replay** (``--lockstep``, chapter 10), the data between components takes
  part in the fixed order too. The cycles due at an instant run one at a time, in the
  order of the names of their components, and time goes on only when all of them have
  ended. Each cycle sees exactly what those that ran before published, so the same
  recording gives the same results, whatever the load of the machine.

What a node that is not a component publishes still comes in with the timing of the
network, and gets its age when it enters the machine.

Components and nodes, together
==============================

There is nothing to choose. One program can have a ROS 2 node and components, as in the
first part, and a system can have components, nodes or any mix of them: each part sees
the others. The usual shape of a robot is exactly that: drivers, perception,
visualization and tools as the ROS 2 nodes they already are, and components where time
matters.

**What you learned:** what a CROM component is and what ROS 2 sees of it; its inputs and
outputs without callbacks, and what each reading is for (``get``, ``get_fresh``, ``age``,
``updated``, ``drain``, ``view``, ``set``); events with ``history``; the picture of the
inputs; freshness as a contract (``max_age``, held cycles, ``on_stale``) and when to use
``get_fresh`` instead; how the data travels and what a topic takes in memory; and why the
data is deterministic too this way.
