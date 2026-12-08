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
   * - the value in place, without copying it (large messages)
     - ``view()``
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

A writer says the largest message it will publish (64 KiB by default; an option of
``connect_out``). A larger one is refused with an error that says both sizes, and nothing is
published. For an image or a point cloud, give it room: the size of the largest message you
expect, with some margin.

Events that must not be lost
============================

Some data is not state: requests, events, messages for people. For them an output can keep
its last messages (the ``history`` option): a reader that drains the topic gets every one of
them, in order, and the writer still never waits — when the history is full, the oldest go,
and the sequence numbers tell the reader.

Try it
======

- Run ``crom top`` while the talker and the listener run: the rate, the age of the last
  value, its size and how far behind each reader is.
- Kill the talker and run the listener's ``crom why /chatter``: it says the topic has no
  writer, and since when.

**What you learned:** a topic holds a value; ``set`` and ``get``; ``drain`` for several
writers; the same types as ROS 2.
