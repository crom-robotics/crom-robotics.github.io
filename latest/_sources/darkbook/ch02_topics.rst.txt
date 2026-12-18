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

A listener
==========

.. example:: listener

``connect`` opens the topic for reading. This listener uses ``drain``, which gives the new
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

   auto chatter = component.connect<crom::example_interfaces::msg::String>("/chatter");
   if (const auto * message = chatter.get()) {   // null until somebody writes
     std::cout << "Last said: " << message->data << std::endl;
   }

.. code-block:: python

   chatter = component.connect(String, '/chatter')
   message = chatter.get()          # None until somebody writes
   if message is not None:
       print(f'Last said: {message.data}')

Reading, in every way
=====================

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - A reader asks
     - With
   * - the latest value, whoever wrote it
     - ``get()``
   * - whether there is a newer one than the last it took
     - ``updated()``
   * - to sleep until there is (outside a cycle)
     - ``wait(timeout)``
   * - the value only if it is recent enough
     - ``get_fresh(max_age)``
   * - the new value of each writer
     - ``drain()``
   * - how old the last value is
     - ``age()``
   * - the value in place, without copying it (large messages)
     - ``view()`` (Rust and C++)
   * - where the value comes from
     - ``info()``: sequence number, source stamp, writer

Several writers, several readers
================================

A topic can have any number of both, CROM components and ROS 2 nodes alike. ``get`` gives
the value published last; ``drain`` gives one per writer and says which writer each one
comes from. A writer never waits for its readers: a slow or stopped reader does not slow it
down, and cannot.

Sizes
=====

A topic takes its memory when its writer connects. By default it is **elastic**: a type
with a largest message (a ``Twist``) takes exactly that room, and any other starts small
(4 KiB) and grows when a message does not fit, with nothing lost. For real time, or when the
size is known, declare it: ``capacity`` is the largest message, and ``fixed`` takes that
memory once, at the start, and never again — a message that does not fit is refused with
an error that says both sizes, and nothing is published.

A camera is the typical case: 640x480 color images are 900 KiB each, ten times per second.

.. example:: camera

The capacity is the pixels plus some room for the header. ``crom topic info /image`` says
the size of the topic and how often an elastic one grew; ``crom topic hz /image`` its rate.

Events that must not be lost
============================

Some data is not state: requests, events, messages for people. For them an output can keep
its last messages (the ``history`` option): a reader that drains the topic gets every one of
them, in order, and the writer still never waits — when the history is full, the oldest go,
and the sequence numbers tell the reader.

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
- Run ``ros2 run crom_examples camera_cpp`` and look at ``/image`` with ``crom topic hz``
  and ``crom topic info``.

**What you learned:** a topic holds a value; ``set`` and ``get``; ``drain`` for several
writers; the same types as ROS 2.

.. container:: crom-dark-nav

   :doc:`← Before <ch01_getting_ready>` · :doc:`The Dark Book <index>` · :doc:`Next → <ch03_cycles>`
