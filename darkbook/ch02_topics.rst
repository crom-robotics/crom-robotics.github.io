:nosearch:

2. Topics: a value you set and get
##################################

A topic in CROM **holds a value**. A writer ``set``\ s it; a reader ``get``\ s the latest
one. There is no queue in between: if a writer publishes twice before a reader looks, the
reader sees the second value. That is exactly what state needs — a scan, a pose, a velocity
command: the newest one is the one that matters.

A talker
========

.. example:: talker

A component is created with a name, and connects to a topic for writing with
``connect_out``, giving the message type and the topic name. The types are the ROS 2 ones:
``example_interfaces/msg/String`` here, so a ROS 2 ``listener`` hears this talker too.
Every program starts with ``init``. The talker then says, in its constructor, how it runs:
``schedule(hz(1.0))``, its ``step`` once per second, and ``run()`` runs it until Ctrl-C
(or ``crom::shutdown``), which ends it in order. Chapter 3 is about what CROM does with
that schedule. (In TypeScript the component is not a class: ``run`` is given the schedule
and the step together.)

A listener
==========

.. example:: listener

``connect_in`` opens the topic for reading (``connect_out`` for writing). The listener has
no clock: ``schedule(on_new_data(chatter))`` runs its step as soon as ``/chatter`` has new
data (a program can also keep a loop of its own, ``while ok()``, with ``wait``: the
TypeScript tab). Its step uses ``drain``, which gives the new
value of **each writer** since the last look, oldest first: if a CROM talker and a ROS 2
talker both write ``/chatter``, the listener hears both. Run two talkers and see.

.. code-block:: console

   $ ros2 run crom_examples talker
   $ ros2 run crom_examples talker_py
   $ ros2 run crom_examples listener_cpp

Reading the latest value
========================

``get`` returns the latest value, or nothing if no writer has published yet:

.. code-block:: cpp

   auto chatter = component.connect_in<crom::example_interfaces::msg::String>("/chatter");
   if (const auto * message = chatter.get()) {   // null until somebody writes
     std::cout << "Last said: " << message->data << std::endl;
   }

.. code-block:: python

   chatter = component.connect_in(String, '/chatter')
   message = chatter.get()          # None until somebody writes
   if message is not None:
       print(f'Last said: {message.data}')

Reading, in every way
=====================

``get`` is the one you will use most, but an input answers more questions than "what is
the value?". Each of these is a different question:

.. list-table::
   :header-rows: 1
   :widths: 20 40 40

   * - Call
     - What it gives
     - Use it when
   * - ``get()``
     - The latest value, whoever wrote it, or nothing if nobody ever wrote. Asking again
       gives the same value until a newer one is published
     - Always, for state: a scan, a pose, a command
   * - ``updated()``
     - Whether there is a value newer than the last one you read. It does not read it
     - The work is only worth doing on new data: "process the image if it is a new one"
   * - ``get_fresh(max_age)``
     - The latest value, only if it is at most that old. Otherwise nothing
     - Old data is worse than no data, and your code has something to do without it: use
       the camera if it is recent, go on with the lidar if not
   * - ``age()``
     - How old the value you last read is
     - You want the number itself: to log it, to weigh a measurement, to slow down as it
       gets older
   * - ``drain()``
     - The new value of **each writer** since the last look, and who wrote each one: the
       messages of one writer in the order it wrote them, writers merged by when they
       wrote. With a history (below), every message kept that has not expired
     - A topic with several writers that say different things (``/tf``), and events
       where every message counts
   * - ``view()``
     - The latest value read in place, in shared memory, without copying it. Valid until
       the next call on the input
     - Large messages: an image, a point cloud. Rust and C++
   * - ``wait(timeout)``
     - Nothing: it sleeps until ``updated()`` would be true, or the time is over
     - A program with a loop of its own that has nothing to do until data comes. Not in a
       step: a step that asks to wait is refused
   * - ``info()``
     - Where the value you last read comes from: its sequence number, the time it was
       written, its writer, and (in a drain) how many messages of that writer were lost
       just before it (``lost``)
     - Telling whether messages were lost in between, or who said it
   * - ``refused()``, ``invalid_times()``, ``lost()``
     - Counters of the input: messages it refused (a wrong check, a damaged header, bytes
       that do not decode), values it took stamped ahead of the clock, and messages
       overwritten in their writer's history before a drain read them
     - Health: a link that corrupts data, a machine whose clock runs ahead, a reader that
       drains too slowly for its history

A few things make them easy to use together:

- **Reading and looking are different.** ``get``, ``view`` and ``drain`` read: after
  them, ``updated()`` is false until something newer is published. ``updated``, ``age`` and
  ``info`` only look. ``age`` and ``info`` speak about the value you last read, not about
  one you have not read yet.
- **Ages are measured from the moment the value was written**, by the clock of the domain.
  When a simulator or a recording drives the time (chapter 11), ages follow it: a paused
  simulation makes no data old.
- **A value outlives its writer.** If the talker dies, ``get`` still gives the last thing
  it said. ``get_fresh`` is what tells stale data from good data, and ``has_writer()`` and
  ``writers()`` say whether anybody is still writing.
- **Read an input with** ``get`` **or with** ``view``, not with both: each is a reading.
- The names follow each language: ``Get_Fresh`` and ``Invalid_Times`` in Ada, a
  ``max_age`` in seconds and ``refused``, ``invalid_times`` and ``lost`` as properties in
  Python, ``invalidTimes()`` in TypeScript. TypeScript has all of them but ``view`` (``getFresh``, ``hasWriter``, ages in
  seconds), and ``take()``, which gives the newest message only if it was not taken yet.

Inside a cycle (the next chapter) the answers are the same, with one difference that
matters: ``get``, ``view``, ``updated`` and ``info`` speak about what the topic held when
the cycle began, for the whole step.

A value is accepted whole, or not at all
========================================

What an input holds is four things that belong to the same message: the value, its
``info()`` (writer, sequence, stamps), when it expires (``valid_for``, below) and the topic
it came from. The core takes a new message in two steps, the same in every language:

1. **A candidate.** Reading (``get``, ``drain``, ``view``, the start of a cycle) takes the
   newest message as a candidate. Nothing the input holds has changed yet, and the message
   is never offered again.
2. **Accepted or refused.** If it decodes (and its checks pass), value, ``info``, expiry
   and topic are replaced together. If it does not, it is **refused**: the input keeps what
   it held, with *its own* expiry, ``refused()`` counts it, and the reading reports the
   error as before.

So a malformed message never brings an old value back to life, and an expired command
stays expired. A cycle judges freshness on accepted values only: ``max_age`` and
``on_stale`` (chapter 3) see what the step will read. The bindings keep no copy of their
own beside the core's: a remap, yours or one made from outside, drops what they decoded.

Time is checked the same way:

- **A stamp from the future is not fresh.** A value stamped later than *now* is kept but
  marked ``InvalidTime`` (a state of the port, like stale): ``get_fresh`` gives nothing, a
  cycle with ``max_age`` is held, and ``invalid_times()`` counts it. An age is never zero
  by accident.
- **When time starts again** (the domain clock is reset, or jumps back: chapter 11), every
  input keeps its values but forgets their freshness: they are stale until a message of
  the new time arrives.
- **Durations are converted once,** in the core, for every API: a ``valid_for``, a
  ``max_age``, a period or a deadline that is negative, not a number, infinite, or
  positive but shorter than a nanosecond is an error, never "no limit".
- **The header that decides expiry is checked.** The writer seals the time it wrote and
  the ``valid_for`` it gave; a reader refuses a message whose header does not match, so a
  damaged header cannot make a value live longer.

How the data travels
====================

What ``set`` and ``get`` do explains most of how CROM behaves, so it is worth one page.

**A topic is memory that its writer owns.** When a component connects to a topic for
writing, the core reserves shared memory for it: a few buffers, each large enough for one
message. ``set`` encodes the message straight into a buffer that no reader is looking at,
and then makes it the latest one. A reader never sees a message half written.

**A reader looks at that memory.** A reader opens the memory of each writer of its topic,
read-only. ``get`` decodes the latest message into a value of its own; ``view`` reads it
where it is. Nothing goes through a socket, a broker or the daemon.

What follows from that:

- **No copy between processes.** A 900 KiB image is written once, into shared memory, and
  read from there by every reader. With ``view`` a reader does not copy it either.
- **Nobody waits for anybody.** A writer always finds a free buffer, so ``set`` takes the
  same time with no readers, with ten, or with one that stopped. A reader that only looks
  takes what is there and goes on. A slow or stopped reader does not slow its writer down,
  and cannot.
- **The newest value wins.** If a writer publishes twice before a reader looks, the reader
  sees the second value. There is no queue to fill, and so no question of what to do when
  it is full. Sequence numbers (``info()``) say how many were written in between.
- **Processes are isolated.** Readers cannot write the memory of a writer, so a component
  cannot corrupt the data of another one. When a component dies, even with ``kill -9``,
  ``cromd`` removes it from the ROS 2 graph and frees what it held within a fraction of a
  second, and the other writers and readers of its topics are not disturbed.
- **Types are checked.** A writer of another type on the same topic is an error for the
  readers while it is there, not garbage.
- **Waiting does not poll.** A reader in ``wait`` sleeps in the kernel and is woken by the
  publication.
- **Who joins is found by one thread, off your steps.** Each process has one discoverer:
  it sleeps until the set of writers or readers of the domain changes, then reads the
  directory and maps the new ones. A port only swaps in the table it prepared, between
  cycles, without a system call. Two thousand topics in another process do not make a
  real-time cycle late.

In steady state, setting and getting a topic reserve no memory and make no system call.
That is what lets the same ``set`` and ``get`` be used in a real-time step (chapter 13).

Data only leaves shared memory when somebody outside the machine asks for it: a ROS 2
node, or a component on another machine. Then ``cromd`` reads the topic like one more
reader and sends it out, and writes what comes from outside into a topic of the same
kind. The components do not notice the difference.

Several writers, several readers
================================

A topic can have any number of both, CROM components and ROS 2 nodes alike. Each writer
has memory of its own, so two writers never step on each other. ``get`` gives the value
published last, whoever wrote it; ``drain`` gives one per writer and says which writer
each one comes from.

Each writer admits up to 64 readers by default (``max_readers`` in the options of the
output). One reader too many is told so, with what to change, and the others are not
disturbed.

How much memory a topic takes
=============================

A topic takes its memory when its writer connects. You never have to size it, unless you
want a guarantee for real time. There are two kinds:

.. list-table::
   :header-rows: 1
   :widths: 18 41 41

   * -
     - **Elastic** (the default)
     - **Fixed** (``fixed``)
   * - Size of a message
     - What the type says, if the type has a largest message (a ``Twist``). Any other type
       (a ``LaserScan``, a ``String``) starts with 4 KiB, or with the ``capacity`` you
       declare
     - What the type says, or the ``capacity`` you declare. A type without a largest
       message must declare one: connecting is refused otherwise, and the error says what
       to declare
   * - A message that does not fit
     - The writer makes the topic larger, to the next power of two. The message is
       published and nothing is lost
     - It is refused with an error that says both sizes, and nothing is published
   * - Readers that hold every buffer
     - The writer adds buffers instead of waiting
     - It has a buffer for each of 8 readers reading at the same time
       (``wait_free_readers``), and two more for the writer
   * - When memory is reserved
     - When the writer connects, and again each time it grows
     - Once, when the writer connects. Never again
   * - Use it for
     - Almost everything
     - Real time, and data whose size you know: an image of a known resolution

**Why fixed exists.** Growing reserves memory and makes system calls, and a real-time
step must do neither while it runs. A cycle declared real-time (chapter 13) makes the
topics it writes fixed by itself, before it starts.

**How much it is.** A topic keeps several buffers, not one: the two the writer needs, and
one for each reader that may be reading at the same moment. An elastic topic starts with
four buffers and a fixed one has ten. So the memory of a topic is several times the size
of its largest message, and a history (below) adds to it. ``crom top`` shows the real
figure for each topic in its ``MEM`` column.

**Growing has a limit.** A topic never grows past the largest message its type allows.
What comes from another machine cannot make a topic grow without end either: for a type
without a largest message the limit is 64 MiB there, and what goes past it is counted as
dropped.

**A full shared memory is an error at the start,** when a topic is made, that says how
much was needed and how much is left. It is never a process killed in the middle of a
write. ``/dev/shm`` is half of the memory of the machine by default; in a container, give
it room (``--shm-size``).

:ex:`rt_memory` shows both kinds side by side. Once per second it publishes a longer note on
an elastic topic and on a fixed one of 2 KiB:

.. example:: rt_memory

.. code-block:: console

   $ ros2 run crom_examples rt_memory_cpp
   $ crom topic info /notes

A camera is the typical case for a declared size: 640x480 color images are 900 KiB each,
ten times per second.

.. example:: ros2_camera

The capacity is the pixels plus some room for the header. ``crom topic info /image`` says
the size of the topic and whether it is fixed or grows; ``crom topic hz /image`` its rate.

Events that must not be lost
============================

Some data is not state: requests, events, messages for people. For them the newest value
is not enough: every message counts. An output can keep its last messages with the
``history`` option:

.. tab-set::
   :sync-group: language

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         let options = Options { history: 32, ..Options::default() };
         let mut events = component.connect_out_with::<Event>("/events", options)?;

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

A reader that drains the topic then gets every one of those messages, in order, and
``cromd`` forwards every one of them to ROS 2. What does not change:

- **The writer still never waits.** When the history is full, the oldest messages go.
  **That loss is never silent:** the next message of that writer a drain gives says how
  many were lost just before it (``info.lost``), the input counts them (``lost()``), and
  ``crom ps`` shows them in its ``LOST`` column. A history is as long as you
  declare it, not endless: size it for the slowest reader you expect.
- ``get`` **still gives the latest value.** ``get`` and ``drain`` are two readings of the
  same topic: what ``get`` read, a drain still brings, once.
- **It costs memory and one copy per message**: about ``history`` times the capacity.
  That is why it is not the default. State does not need it.

What a reader that arrives late gets
====================================

A robot does not start all at once, so it matters what a reader finds when it connects
after its writer:

.. list-table::
   :header-rows: 1
   :widths: 45 55

   * - The reader connects, and
     - It gets
   * - a writer is there, and has written
     - its latest value, at once: a topic holds a value
   * - a writer is there, with a history
     - its latest value. The messages kept from before the reader arrived are for a reader
       that asks for them (``transient_local`` in the options of the input)
   * - a writer appears later
     - everything it writes from then on (with ``drain`` and a history, every message)
   * - the writer is gone
     - nothing. What a writer that left wrote is not shown to a reader that arrives later.
       A reader that was already there keeps the last value

So a map, a configuration or a static transform written once is there for whoever comes
later, as long as its writer lives. The same holds across the border with ROS 2: the
daemon asks the ROS 2 publishers that keep their messages for what they said before, so a
``/tf_static`` told once by ``robot_state_publisher`` reaches a component that starts
later (chapter 10). The other options of this kind (``depth``, ``reliable``) are what the
topic announces to ROS 2 nodes, for their own queues: between components there is no queue.

Messages that expire, stay home, or are checked
===============================================

Three options of an output, declared where it is written (in the code, or for that topic
in the system file):

- ``valid_for``: each message is good for that long after it is published. Older, every
  reader of CROM takes it as none: ``get`` gives nothing and a cycle that needs it is held.
  A teleop that goes silent without leaving stops its robot by itself (``deadman teleop``
  and ``deadman driver``):

  .. code-block:: rust

     let good_for = Options::default().valid_for(Duration::from_millis(300));
     let mut cmd = component.connect_out_with::<msg::String>("/cmd", good_for)?;

- ``local``: the topic never leaves the machine; ROS 2 nodes and other machines do not see
  it (:ex:`data_local_talker`).
- ``integrity``: each message carries a CRC of what it is and says, and a reader refuses
  what does not match (:ex:`data_checked_talker` and :ex:`data_guarded_listener`).

A reader learns the ``valid_for`` and ``integrity`` of a topic from the domain. If that
table is damaged, opening the port that needs it is an error with its path: never "no
limits" because it could not be read.

Looking at topics from outside
==============================

The ``crom`` command answers different questions with different tools. ``ps``, ``top``,
``graph`` and ``why`` read the shared memory of the domain: they do not connect to the
topic and do not take a reader place, so looking changes nothing. ``topic echo`` and
``topic hz`` read the messages, so they join the topic as one more reader.

.. list-table::
   :header-rows: 1
   :widths: 24 76

   * - Command
     - What it shows
   * - ``crom ps``
     - The components and the ROS 2 nodes: where each runs (``local``, ``ros2``, or another
       machine), its process, whether it is alive, how many topics it reads (``IN``) and
       writes (``OUT``), how many reads had to look again because a message was published
       meanwhile (``RETRY``), how many messages its inputs lost (``LOST``), and what its cycles are doing (the next chapter)
   * - ``crom top``
     - One line per topic, refreshed every second: writers and readers (on this machine
       ``+`` outside it), publications per second (``HZ``), time since the last one
       (``AGE``), size of the newest message (``SIZE``), shared memory the topic takes
       (``MEM``), and how many messages the slowest reader is behind (``LAG``)
   * - ``crom why <topic>``
     - A diagnosis in sentences, problems first: nobody writing, a writer that is gone or
       that never published, endpoints that disagree on the type, no reader places left,
       readers that fall behind, ``cromd`` not running or not reaching the router
   * - ``crom topic info <topic>``
     - The type and its hash, and each writer and reader with its process, its capacity,
       whether its memory is fixed or grows (and how often it grew), and the settings it
       announces to ROS 2
   * - ``crom graph``
     - The live map: who is really connected to whom, and whether through shared memory
       or through ``cromd``
   * - ``crom topic echo``, ``crom topic hz``
     - What is said, and how often. ``echo`` prints the newest message of each writer: a
       topic holds its latest value, so messages in between are not shown

.. code-block:: console

   $ crom top --once
   TOPIC     TYPE                           WR   RD   HZ    AGE     SIZE     MEM      LAG
   /chatter  example_interfaces/msg/String  1+1  2+1  2.0   769 ms  24 B     1.8 MiB  0
   /cloud    sensor_msgs/msg/PointCloud2    1    1    30.0  12 ms   9.4 MiB  38 MiB   0

(The figures are an example.) Reach for ``crom top`` when the question is "is data
flowing, and how fast?", for ``crom why`` when it is "why does my reader get nothing?",
and for ``crom topic info`` when it is about memory or types.

Try it
======

In three terminals, a talker, a listener, and the tools:

.. code-block:: console

   $ ros2 run crom_examples talker
   $ ros2 run crom_examples listener
   $ crom ps                    # the components, their state
   $ crom graph                 # who is connected to whom, live
   $ crom top                   # each topic: rate, age of the last value, size, readers behind
   $ crom topic echo /chatter   # what is said
   $ crom topic hz /chatter     # how often
   $ crom topic info /chatter   # its writers, readers and memory

- Stop the talker and run ``crom why /chatter``: it says that nobody is writing the topic,
  and how many readers wait. Kill it with ``kill -9`` instead, and it says that the writer
  is gone and how old its last value is, until ``cromd`` cleans up.
- Run ``ros2 run crom_examples ros2_camera_cpp`` and look at ``/image`` with ``crom topic hz``,
  ``crom topic info`` and the ``MEM`` column of ``crom top``.
- Run ``ros2 run crom_examples rt_memory_cpp`` and ask ``crom topic info /notes`` every few
  seconds: it says how often the topic was made again.
- With the talker and the listener running, stop the daemon (``crom daemon stop``): they
  keep talking. ``crom ps`` still lists them, and says that no daemon runs.

**What you learned:** a topic holds a value; ``set`` and ``get``, and the other ways of
reading (``updated``, ``get_fresh``, ``age``, ``drain``, ``view``, ``wait``, ``info``) and
when to use each; a value accepted whole or refused, and never brought back to life; losses
that are always counted; how data travels through shared memory, and why nobody waits and nobody
copies; elastic and fixed topics and the memory they take; ``history`` for events; what a
late reader gets; the tools that look at topics; the same types as ROS 2.

.. container:: crom-dark-nav

   :doc:`← Before <ch01_getting_ready>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch03_cycles>`
