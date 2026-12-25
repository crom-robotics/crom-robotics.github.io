:nosearch:

5. Activities: threads CROM makes
#################################

A robot does several things at several paces: it commands its motors every couple of
milliseconds and plans every hundred. Usually that means writing threads, and then the
locks and barriers that keep them from stepping on each other, which is the part of a
robot program where the hardest bugs live. In CROM you **declare** how a component runs and
CROM makes the threads, gives them their priority and stops them in order. Nobody writes a
thread, a lock or a barrier.

How code runs in CROM: the whole picture
========================================

Chapters 3 and 4 ran code in the thread that called ``run``. This chapter adds the
ways that run it in threads CROM makes. CROM has one model for all of them, with three
ideas:

- A **component** has names, ports, parameters and one life cycle. It runs nothing by
  itself.
- An **activity** is a step (a method or a lambda) and **when** it runs, its schedule. The
  component keeps every activity it made, and each runs in a thread CROM makes. A
  **chain** is an activity with steps of several components, run in order in one thread.
- **crom::run** runs them, until one ends or until Ctrl-C. The thread that calls it drives
  the life cycles.

.. list-table::
   :header-rows: 1
   :widths: 26 26 14 34

   * - Primitive
     - What it runs
     - Thread
     - Use it for
   * - ``schedule(s)`` in the constructor, then ``node.run()`` (chapter 3)
     - one component, one step per cycle
     - the caller's
     - a component that runs in **one** way: a driver, a relay, a monitor, a server. It is
       the timer (or the callback) of a ROS 2 node
   * - A chain run alone (chapter 4): ``chain.run_alone()`` in Rust and Python,
       ``crom::run(chain)`` in C++
     - several components, in an order you give, in every cycle
     - the caller's with ``run_alone``
     - a pipeline whose order matters, and nothing next to it
   * - ``component.activity(name, schedule, step)``
     - one step, by its clock, on new data, on a request or on a trigger
     - one CROM makes
     - a component that runs in **several** ways, each at a pace of its own: control at
       500 Hz and planning at 10 Hz
   * - A chain: ``crom::Activity(name, schedule)`` + ``add(component, ports, step)``
     - several components in a fixed order, in every cycle
     - one CROM makes
     - a pipeline that runs next to other work: EasyNav's real-time chain of sensors,
       localizer and controller
   * - ``crom::run(components, activities, chains)``
     - every activity of each component given, and the activities of the process and the
       chains given
     - one per activity and per chain; the caller's drives the life cycles
     - starting them, stopping them as one, and making transitions with no step in
       progress

A chain is ``crom::Activity`` with ``add`` in C++, ``crom.Chain`` in Python, ``crom::Chain``
in Rust and ``Sequence`` in Ada (``loop`` is a word of Ada).

**One step or a chain?** An activity of one step is *one* component doing *one* thing in its
own thread. A chain is *several* components (or several kinds of cycles of one) that must
run **in order** in the same thread, so that what one writes, the next reads in the same
cycle. If the order between two steps matters, put them in a chain; if they only need to
run at their own pace and exchange data, make them activities and let them talk through a
``Shared`` or a ``Mailbox``.

**One way or several?** A component that runs in one way says it with ``schedule(s)`` in
its constructor, after its ports, and its ``step()``. That *is* an activity: exactly
``activity(<its name>, s, step)``, made by the core, so ``crom ps``, the description,
``crom check`` and the trace see an activity, as for any other. A component that runs in
several ways makes one activity for each, and no ``schedule``: a declared schedule next to
activities of the same component is an error at ``run``, which says to make the step one
more activity. One way to say how a component runs. (``run(schedule)`` stays as the short
form of ``schedule(schedule)`` and ``run()``, for programs that set the rate from outside.)

**The run of a component, or crom::run?** ``node.run()`` (and ``chain.run_alone()``)
runs in your thread and returns when the run ends; it is the simplest thing, and enough for
a component that does one thing. ``crom::run`` (``crom.run`` in Python; in Rust
``crom::run(&[&c], activities, chains)``, three lists, since Rust has no variadic functions;
``Crom.Activities.Run`` in Ada) takes components, activities of the process and chains, in
any number. It starts every activity in a thread of its own, keeps your thread for the life
cycles, and returns when all of them stopped: when one ends — a ``stop()``, an exception,
Ctrl-C — the others end with it (``Together`` in their reports). Several components, each
with its own declared schedule, run in one process with ``crom::run(talker, listener,
server)``: one thread each.

The threads CROM makes, and what yours does
===========================================

It helps to know exactly which threads a program has, because that is what decides what
may wait for what:

.. list-table::
   :header-rows: 1
   :widths: 28 22 50

   * - Thread
     - Who makes it
     - What it does
   * - The one that calls ``node.run`` or ``chain.run_alone()``
     - You (it is yours)
     - It runs the cycles, and between two cycles it makes the transitions of the life
       cycle and applies the changes of parameters. ``run`` returns when the run ends
   * - One per **activity**
     - CROM, in ``crom::run``
     - It runs the cycles of that activity, with its schedule: its rate, its deadline, its
       real-time priority and its processor, if it asked for them (chapter 13)
   * - One per **chain**
     - CROM, in ``crom::run``
     - It runs the steps of the chain, one after the other, in every cycle
   * - The one that calls ``crom::run``
     - You
     - It looks after the life cycle and the parameters of each component (the line
       ``[drives the life cycle]`` of ``crom ps``), and runs no step of yours, with two
       exceptions: a run of a single activity runs it here, and so does the one activity
       whose schedule says ``in_calling_thread()`` (two that say it are refused before
       anything runs). Then the transitions are made between its steps. ``crom::run``
       returns when every activity and chain has stopped
   * - One watcher per process
     - CROM, with the first component
     - It finds the steps that do not end (chapter 3). It runs under ordinary scheduling,
       and does not wake while there are no cycles to watch
   * - One discoverer per process
     - CROM, with the first port
     - It finds the writers and readers that join or leave, off your threads (chapter 2).
       It sleeps until the domain changes

So a program with two activities and a chain has three threads that run your steps, and
yours, which runs none of them. That last one matters: transitions and parameters are handled away from
the threads that have a pace to keep.

**Starting and stopping is CROM's job.** ``crom::run`` starts every thread, and when one
of them ends (a ``stop()``, an error or an exception in a step, Ctrl-C) it stops the
others, lets the cycles in progress finish, waits for all of them and only then returns.
The reports say how each one ended: the others say ``Together``. What a step throws leaves
``crom::run`` once everything has stopped, so an error never leaves a thread behind.

**Starting is a handshake.** Every thread of a run is made first and held at a gate; the
run goes on only when all of them answered that they are ready. If one cannot be made, the
run returns that error and every thread already made ends: a program never hangs waiting
for a start that will not come. The same holds for what watches (the watcher of stuck
steps, the modes manager of ``cromd``): it answers ready or failed, and failed is an error
of the start, not a line in a log.

**What you may do from each thread.** A port of an activity is used from its step only
(below). Anything else that two activities both touch must be one of the three channels of
this chapter. A plain variable written by one step and read by another is a data race, as
in any program with threads; the examples use an atomic counter only to count.

Two languages are different, and say so:

- **Python** activities run in threads CROM makes, but the interpreter runs one of them at
  a time, so Python is never real time. Expect a jitter of the order of a millisecond.
- **TypeScript** has one thread of JavaScript. A thread of CROM keeps the rate and the
  deadline of each activity, and the steps run in the thread of Node, one after another.
  What one step decides and another uses is then a plain variable, with no lock and no
  mailbox. Its activities are made with ``this.activity(name, options, step)`` and run with
  ``await run(component)``. There is no real time there either.

Stages and schedules
====================

What each ``add`` of a chain gives back is a **stage**, a step of the chain, which can be
told:

- ``hz(n)`` / ``every(period)``: a rate of its own, slower than the chain's. It runs in
  the first cycle of the chain at or after each of its instants, without drift: 30 Hz in a
  chain at 100 Hz is 30 Hz.
- ``cycle(name)``: not the main cycles of the component but others with this name, so
  that the same component can also run elsewhere (``/controller:fast`` in ``crom ps``).
- ``deadline(d)``: how long after the start of the chain's cycle it may end.
- ``start_in(state)``: the state it starts in.
- ``raises(t)``, ``on(t)``, ``at_most(n)``, ``on_new_data()``: a trigger it raises, one
  that also makes it run in that same cycle, how often at most, and running on new data
  of its own inputs (chapter 4).

And the **schedule**, the same for all of them, says:

.. list-table::
   :widths: 30 70

   * - ``crom::hz(n)``, ``crom::every(period)``
     - how often. The instants are fixed: a late cycle does not move the next ones, and a
       cycle that cannot start at all is *skipped*
   * - ``crom::on_new_data(inputs...)``, ``crom::on_request(servers...)``, ``crom::on(trigger)``
     - no clock: it runs as soon as one of those inputs has new data, one of its servers is
       asked, or another activity of its component raises the trigger, in any thread. Each
       can also be added to a clock: ``crom::hz(20.0).on(path_ready).at_most(50.0)``
   * - ``inputs(...)``, ``outputs(...)``
     - the ports of the activity: the inputs whose picture each cycle takes when it begins,
       and the outputs it writes (below)
   * - ``in_calling_thread()``
     - it runs in the thread that calls ``crom::run``, not in one of CROM
   * - ``deadline(d)``
     - how long a cycle may take from its instant before it counts as *late* (by
       default, the period); also its real-time priority (chapter 13)
   * - ``on_miss(action, after, within)``
     - what a late cycle does when it happens too often: warn, deactivate, fault or stop
       (:ex:`lifecycle_watchdog`)
   * - ``on_stale(action, after)``
     - what to do when inputs break their freshness contract and cycles are *held*
   * - ``budget(d)``
     - how long a step takes at most: ``crom check`` uses it to prove that the real-time
       cycles of a machine fit in its processors, and a step that takes longer is counted
   * - ``on_stuck(after, action)``
     - what to do with a step that does not end: say it (by default, after ten times the
       deadline and at least one second), or end the process for its supervisor to start
       it again
   * - ``realtime(...)``, ``cpu(n)``
     - real-time scheduling, memory locked in RAM, tied to a processor (chapter 13)
   * - ``start_in(state)``
     - for ``node.run``, the life-cycle state it starts in (chapter 6). With
       ``crom::run`` the component says it: ``component.start_in(state)``
   * - ``lifecycle_services(b)``
     - whether the component offers the life-cycle services of a ROS 2 managed node
       (chapter 6)
   * - ``max_cycles(n)``, ``handle_signals(b)``
     - stop after *n* cycles; whether Ctrl-C stops it in order

Everything else is the same whichever you choose: the picture of the inputs at the start
of each step, freshness contracts and held cycles, deadlines, spans, the counters in
``crom ps`` and the traces of ``crom trace``.

Activities
==========

An **activity** is one way a component runs: its schedule (rate, deadline, real time), the
ports it works with, and its step. A wheel base that commands its motors at 500 Hz and plans
at 10 Hz is one component with two activities. :ex:`run_activities` is the smallest: one
component that counts ten times per second and reports once per second.

.. example:: run_activities

.. code-block:: console

   $ ros2 run crom_examples run_activities 3
   [INFO] [1798217629.726079417] [my_crom_node]: report 1, x = 2
   [INFO] [1798217630.726139549] [my_crom_node]: report 2, x = 12
   [INFO] [1798217631.726138165] [my_crom_node]: report 3, x = 22
   21 counts, 3 reports

The component makes its two activities with ``activity(...)`` and keeps them; nobody has to
hold them. ``crom::run(node)`` runs every activity it made until one ends — here report,
after three reports — and **the others end with it**: their report says ``Together``.
``crom ps`` shows ``/my_crom_node``, ``/my_crom_node:count`` and ``/my_crom_node:report``,
each with its rate. (A component that runs in one way says it with ``schedule`` instead: one
cycle and one line, ``/my_crom_node``, chapter 3.)

The ports of an activity are its own
====================================

The ports an activity names in its schedule (``inputs``, ``outputs``, ``on_new_data``,
``on_request``) become **its own** while it runs; in Rust, those given to its step, and in
Ada, its ``Port_Set``. They are known before anything runs, so a real-time activity prepares them all first
and ``crom check`` judges what each one reads and writes. A component with a single activity
names nothing: every port of the component is that activity's. With several, writing an
output no activity named is an error, which says which activity should name it. Once owned:

- its outputs are written from its step only; writing ``/wheels/command`` from plan, or from
  anywhere else, is an error (``Activity``) instead of a race;
- its inputs show, during each step, what their topics held when its cycle began — the same
  value from the start of the step to its end, whatever arrives meanwhile.

That is how two activities share a component without sharing data by accident: each piece
of state has one owner, and the owner is written in the code.

Cooperation without locks: Shared, Mailbox and Guarded
======================================================

Activities still need to tell each other things. A mutex of your own would work, and
would bring back what activities took away: a control step at 500 Hz that waits behind a
planner holding a lock is late, and nobody can say for how long. CROM gives three
channels instead. Each fits one kind of data, and each says exactly who waits for whom.

.. list-table::
   :header-rows: 1
   :widths: 16 28 28 28

   * -
     - ``Shared``
     - ``Mailbox``
     - ``Guarded``
   * - What it is
     - The latest value of something: a speed, a pose, a plan
     - Notices, each to be handled once: "brake", "abort the mission"
     - One large state used in place: a costmap, a particle filter
   * - Who writes
     - One writer, which belongs to one activity
     - Anybody: senders go anywhere
     - The activities and chains of its component (C++), or those named when it is made
       (Rust, Ada)
   * - Who reads
     - Up to 16 readers
     - One receiver, which belongs to one activity
     - The same ones
   * - What a reader gets
     - The value there was when its cycle began, the same for the whole step. Nothing
       before the first publication
     - Every notice, in the order they were sent, each once
     - The state itself, inside ``with``
   * - Who waits
     - Nobody, ever
     - Nobody, ever
     - Whoever asks while another holds it, for as long as that one holds it
   * - When it is full
     - It cannot be: a newer value replaces the one before
     - ``send`` says ``false`` and nothing is sent. The sender decides what to do
     - It is one value: there is nothing to fill
   * - A value too large
     - An error (``TooLarge``), and nothing changes
     - An error (``TooLarge``), and nothing changes
     - It has the size it was made with
   * - Memory
     - Taken when it is made, 1 GiB at most for all its buffers. It never grows
     - Taken when it is made, 1 GiB at most for all its cells. It never grows
     - Taken when it is made
   * - After a panic in the middle
     - Nothing half written is ever seen: a value is published whole
     - Nothing half written is ever sent
     - The state is **poisoned** until its owner recovers it (below)
   * - Languages
     - Rust, C++, Python, Ada
     - Rust, C++, Python, Ada
     - Rust, C++, Ada

The rule of thumb: ``Shared`` for the latest value of a small or medium state,
``Mailbox`` for notices, ``Guarded`` only for large state that is changed in parts.

Shared: the latest value
------------------------

A ``Shared`` is a topic inside the process. It works as topics do (chapter 2): the writer
fills a buffer no reader is looking at and makes it the latest, so the writer always finds
a free one and a reader never sees a value half written. That is why nobody waits.

.. tab-set::
   :sync-group: language

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         let speed = crom::Shared::new("speed", Twist::default())?;           // the latest value
         plan.step((speed.writer()?, notices.sender()), |_, (speed, notices)| {
             *speed.write() = decide();
             speed.publish()?;
             Ok(())
         })?;
         control.step((speed.reader()?, notices.receiver()?), |_, (speed, notices)| {
             if let Some(speed) = speed.get()? { /* the same value for the whole step */ }
             Ok(())
         })?;

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Shared<Twist> speed("speed", Twist{});   // the latest value
         auto writer = speed.writer();     // to one activity: writer.write() = decide(); writer.publish();
         auto reader = speed.reader();     // to another: const Twist * now = reader.get();  (null before the first)

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         speed = crom.Shared('speed', Twist)                     # the latest value
         writer, reader = speed.writer(), speed.reader()         # writer.publish(value); reader.get() (None before the first)

- The writer changes **its own copy** (``write``) and makes it seen with ``publish``.
  Until it publishes, no reader sees anything of what it is changing.
- A reader among the inputs of an activity takes its value **when the cycle begins**, like an input: plan
  may publish ten times during a control step, and control works on one value from start
  to end.
- The writer among the outputs of an activity belongs to it: writing from another one is an
  error (``Activity``) while it runs. Readers go anywhere.
- It takes room for the largest message of its type, once, when it is made. A type
  without a largest message (a string, an unbounded sequence) needs a capacity
  (``Shared::with_capacity`` in Rust, ``capacity=`` in Python, a third argument in C++),
  and the error says so. A value that does not fit is an error instead of an allocation in
  a real-time step. In :ex:`run_process` the state is a text, so it declares 64 bytes.
- Every publication copies the whole value. That is nothing for a ``Twist`` and too much
  for a costmap of 2000 x 2000 cells: for that there is ``Guarded``.

Mailbox: notices, each once
---------------------------

Some things must not be "the latest": if plan says "brake" and then "resume", control has
to see both, in that order. A ``Mailbox`` is a bounded queue for that.

.. tab-set::
   :sync-group: language

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         let notices = crom::Mailbox::with_size("notices", 8, Text::default(), 64)?;   // notices, in order (a text: 64 bytes each)
         // In plan's step:
         if must_brake() && !notices.send(&Text::new("brake"))? { /* full: said, not waited */ }
         // In control's step:
         notices.drain(|notice| brake(notice))?;

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         crom::Mailbox<String> notices("notices", 8, String{}, 64);   // notices, in order; 8 of up to 64 bytes
         auto sender = notices.sender();   // anybody: sender.send(String{...}) is false when full
         auto receiver = notices.receiver();  // one: receiver.drain([](const String & n) {...});

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         notices = crom.Mailbox('notices', String, 8, size=64)   # notices, in order
         sender, receiver = notices.sender(), notices.receiver() # sender.send(value) is False when full; receiver.drain()

- **Sending never waits.** A mailbox has room for the number of notices it was made with.
  When it is full, ``send`` returns ``false``: nothing is lost in silence, and the sender
  chooses (try again in the next cycle, count it, stop). In :ex:`run_process`, the teleop
  prints ``Teleop: no room for the order``.
- **One receiver.** It belongs to the activity that names it among its inputs, which takes
  the notices with ``drain`` at the pace of its own cycles. A mailbox that fills up means
  that the receiver is too slow for what it is sent, or the mailbox too small.
- **Anybody sends**, from any activity.

``Shared`` and ``Mailbox`` contain no ``unsafe`` code. Their buffers are atomic words, so
even a fault in their (model-checked) protocols could only give wrong bytes, never
undefined behaviour. And they reserve no memory while they work. The memory they take
when they are made is bounded: all the buffers of a ``Shared`` (its readers and two more)
or all the cells of a ``Mailbox`` take ``MAX_EXCHANGE_BYTES`` (1 GiB) at most, counted
without overflow and asked of the system without aborting. More, or memory the system
refuses, is an error (``Argument``) that says why, never a crash. Values larger than that
are kept by the program, which passes only what it needs.

Guarded: large state, in place
------------------------------

A costmap that one activity paints a few cells of and another looks at cannot be copied
in every cycle. A ``Guarded`` keeps the value in one place, behind a lock. It is the only
one of the three where somebody waits, so it is built to make that wait short and known:

.. tab-set::
   :sync-group: language

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         let costmap = crom::Guarded::new("costmap", Costmap::new(2000, 2000), &[map.owner(), control.owner()])?;
         costmap.max_hold(Duration::from_millis(1))?;        // the most any `with` holds it
         let (painted, looked) = (costmap.clone(), costmap.clone());   // clones are the same state
         map.step((), move |_, ()| { painted.with(|c| c.paint(cell))?; Ok(()) })?;
         control.step((), move |_, ()| { let cost = looked.with(|c| c.at(cell))?; /* ... */ Ok(()) })?;

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         auto costmap = base.guarded("costmap", Costmap(2000, 2000));          // used by the activities of base
         costmap.max_hold(1ms);                                               // the most any with() holds it
         costmap.with([&](Costmap & c) {c.paint(cell);});                     // in map's step
         const double cost = costmap.with([&](Costmap & c) {return c.at(cell);});  // in control's

   .. tab-item:: Ada
      :sync: ada

      .. code-block:: ada

         package Costmaps is new Crom.Activities.Guarded_States (Costmap);
         Grid : Costmaps.Guarded;
         Costmaps.Create (Grid, "costmap", Empty, (Map'Unchecked_Access, Control'Unchecked_Access));
         Costmaps.Set_Max_Hold (Grid, 0.001);   --  the most any Use_State holds it

- **It is reached only inside** ``with``, which holds the lock while your function runs
  and gives it back when it returns, also when it throws. There is no way to keep a
  pointer to the state and use it later.
- **Its lock inherits priority.** If control, in real time, asks for the costmap while map
  paints, map runs at the priority of control until it lets go. So control waits for the
  painting and for nothing else: not for whatever other thread would have got in front of
  map. This is the classic problem of priority inversion, solved once, in CROM.
- **Its users are known.** In C++ it is made with its component, and when the run starts
  CROM shares it among the activities of that component and the chains with a step of it:
  you list nobody. In Rust and Ada its users are named when it is made. Only those may use
  it while they run; from anywhere else it is an error (``Activity``). Before the run and
  after it, any thread may, to prepare the state or to read what is left.
- **No** ``with`` **inside another**, of this state or of any other: it is refused. Two
  guarded states can therefore never lock each other.
- **A panic poisons it.** If the function given to ``with`` panics or throws half way
  through an update, the next ``with`` is an error (``Poisoned``), not the half-written
  state as if it were whole. The owner calls ``recover``, whose function validates or
  rebuilds the state; the trace says it was recovered. Then ``with`` works again
  (``recover`` in Rust and C++, ``Recover_State`` in Ada, where the error is
  ``Poisoned_Error``).
- **Free, it costs almost nothing:** one atomic operation, no system call, no allocation.
- **The waits are measured.** ``crom ps`` shows, for each activity, how often it waited,
  its longest wait and the longest it held the state. The trace marks each wait
  (``wait:costmap``), and a cycle that is late because it waited says for what and who
  held it (``it waited 1.8ms for 'costmap', held by map``).

Keep inside ``with`` only what needs the state: copy out, or write in, the least. The
expensive work goes outside. **Say how long that is**: ``max_hold``, before the run, or
``sections:`` in the system file (which wins, measured on the robot). ``crom check`` counts
it as the blocking of the activities of higher priority that share the state (chapter
13), and a ``with`` that holds it longer is counted (``hold_overruns`` in ``stats()``) and
said by the cycle of its step. Without it, the response of a real-time activity that shares
the state is ``UNKNOWN`` (chapter 3): who holds it, and for how long, is not known. Every
activity that declares the state counts as one that may hold it, real-time or not.
``crom check`` also warns about a guarded state shared by a real-time
activity and one that is not (the real-time one waits as long as the other holds it), or
by real-time activities with deadlines ten times apart.

Python has no ``Guarded``: its own lock already runs one thread at a time.

:ex:`shared_costmap` is a complete program: ``map`` paints a row of obstacles five times per
second, and ``control`` looks at the cell under the robot a hundred times per second.

.. example:: shared_costmap

Chains: several components in one activity
===========================================

A **chain** of chapter 4 can also run next to the other activities: given to
``crom::run`` with them, its steps run in order in a thread of its own, with the same life
and the same end. In C++ it is a ``crom::Activity`` made with no step,
to which ``add`` gives them:

.. code-block:: cpp

   crom::Activity rt("rt", crom::every(10ms).deadline(5ms).realtime(crom::Realtime::Required));
   rt.add(sensors, &Sensors::read);
   rt.add(localizer, &Localizer::predict).cycle("rt");         // not its main cycles
   rt.add(controller, &Controller::compute).on_new_data();     // also on new data
   crom::run(sensors, localizer, controller, rt);

EasyNav runs on three of them: a real-time chain with the sensors, the localizer's
prediction and the controller; a main chain with supervision and goals; and a slow chain
with mapping and planning (chapter 15).

:ex:`chain_on_ports` mixes both: a chain ``perceive`` at 5 Hz with the perception, woken
too by the data of its two inputs, and a driver that declares its schedule, at 10 Hz, in one
``crom::run``.

.. example:: chain_on_ports

.. code-block:: console

   /driver      running: 10 Hz, 15 steps, ...
   /perception  running: 5.0 Hz, 21 steps, ...  [chain perceive]

``crom ps`` tells which chain each step belongs to, and which cycles drive the life cycle
(a run of activities and chains has one that only does that, ``[drives the life cycle]``).
In EasyNav:

.. code-block:: console

   /controller_node:rt       running: 30 Hz, 234 steps, 1 held, ... [chain rt]
   /planner_node             running: 3.0 Hz, 19 steps, 0 held, ...  [chain slow]
   /system_node              running: 100 Hz, ...                     [drives the life cycle]

One life, no step during a transition
=====================================

The thread that calls ``run`` drives the life cycle of each component (chapter 6). When a
transition is made — configure, activate, deactivate — **no step of any activity or chain
of that component is in progress**: a step that would start meanwhile is held, counted in ``held``, and the
transition goes on. A real-time activity never waits for a transition, and the code of a
transition never sees half a step. That is what lets a component change its configuration
without a lock: nothing reads it while it changes.

Activities without a component
==============================

Everything so far belonged to a component you made. Sometimes there is none to make: an
ordinary ROS 2 program, with its own nodes, that only wants a schedule, a deadline,
reactions, real time and a line in ``crom ps`` for **some** of its code. It can have
activities without making a component:

.. code-block:: cpp

   crom::Activity control(
     "control", crom::every(2ms).deadline(1ms).realtime(crom::Realtime::IfPermitted).inputs(order_reader),
     [&](crom::Cycle & cycle) {/* ... */});
   crom::Activity ros("ros", crom::hz(100.0).outputs(order_writer), [&] {executor.spin_some(0ms);});
   crom::set_on_transition([&](crom::Transition t) {/* ... */ return true;});   // optional
   const auto reports = crom::run(control, ros);
   const crom::Time now = crom::now();             // the clock of the domain, outside a step

These activities belong to **the component of the process**:

.. list-table::
   :widths: 30 70

   * - What it is
     - A component like any other, one per process, made the first time it is needed, in
       the domain of the environment
   * - Its name
     - That of the program: ``/ros2_with_crom`` for the program ``ros2_with_crom``
   * - What CROM sees
     - Everything: its activities in ``crom ps`` (``/ros2_with_crom:control``), its steps
       in ``crom trace``, its life cycle (``crom lifecycle set /ros2_with_crom
       deactivate``)
   * - What ROS 2 sees
     - Nothing of it. It offers no services and no topics: the program has its own nodes
       for that
   * - Its life cycle
     - Driven by the thread that calls ``crom::run``, with the code of
       ``crom::set_on_transition``. It starts active

In the fragment above the two halves of the program meet in a ``Shared``: the activity
that spins the ROS 2 executor writes the last order it received, and the control activity
reads it, in real time, without a lock. The control loop keeps its 2 ms whatever the
callbacks of the ROS 2 side take.

The other languages have the same thing: ``crom::process::component()`` in Rust (a
component you hold, so ``start_in`` and ``on_transition`` are its own),
``crom.activity(...)``, ``crom.set_on_transition`` and ``crom.run(control, ros)`` in Python,
``Create`` without a node, ``Set_On_Transition`` and ``Run`` of an ``Activity_List`` in Ada.
In TypeScript, ``run({ hz }, step)`` imported from ``@crom/node`` gives a run of the process.

Use it when CROM comes to a program that already exists and is going to stay a ROS 2
program. When you write something new, make a component: it has a name of its own in the
ROS 2 graph, parameters, and topics the tools can see. Chapter 14 runs :ex:`ros2_with_crom`
and looks at the border between the two sides.

**What you learned:** the ways of running code and when to use each (``schedule`` for one
way, activities for several); which threads CROM
makes and what the calling thread does; ports owned by their activity; ``Shared`` for the
latest value, ``Mailbox`` for notices and ``Guarded`` for large state in place, with who
waits in each, their bounded memory, and a poisoned ``Guarded``; chains; no step runs during a transition; activities of the component of
the process, for a program without a component.

.. container:: crom-dark-nav

   :doc:`← Before <ch04_sequences>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch06_life_cycle>`
