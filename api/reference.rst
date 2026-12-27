API Reference
#############

Choose a language to see its public signatures. The same choice follows you across
operations and the examples in the Book.

For the complete list of types and functions, open a generated reference.

:api-reference:`rust` · :api-reference:`cpp` · :api-reference:`python` ·
:api-reference:`ada` · :api-reference:`ts` · :api-reference:`ts-types` · :api-reference:`c`

.. contents::
   :local:
   :depth: 2

Process lifetime
================

Initialize
----------

Initialize CROM before creating components to set up orderly shutdown on SIGINT and
SIGTERM. Components use the process arguments for remapping and parameter overrides.
The C++ overload with arguments and the Python and TypeScript optional arguments let the
caller supply them. Rust has a separate ``init_with`` function.

.. api-operation:: init

Check for shutdown
------------------

In a loop driven by the application, check whether the process should keep running.
A managed run observes shutdown itself. Its report records how the run stopped.
See :doc:`../book/ch03_first_loop` for the complete programs.

.. api-operation:: ok

Topics
======

Connect an input
----------------

Open a typed input on a named topic. The input may be opened before any writer exists.
Keep the input handle while reading. In Ada, instantiate ``Crom.Topics`` for the message type
and pass the input to ``Connect``. In Python the message type is a runtime value, and in
TypeScript the ROS type name determines the static type.

.. api-operation:: connect-in

Connect an output
-----------------

Open a typed output on a named topic. The options control capacity and the history that
the writer can retain. An elastic topic can grow. For a real-time data path, prepare the
connections and their memory outside the step and size the fixed topics for the maximum
encoded message. See :doc:`memory` and :doc:`../book/ch07_real_time`.

.. api-operation:: connect-out

Read the latest value
---------------------

Read the latest value, which can be the same as on the previous read. With no available
value, Rust returns ``None``, C++ returns a null pointer, Python returns ``None``, Ada sets
``Available`` to false and TypeScript returns ``undefined``. The Rust borrow and C++ pointer
are tied to the input's storage. In C++ copy the value before calling another
operation on the input if the caller still needs it.
Use the language's history API to process the values retained since the previous read.

.. api-operation:: get

Publish a value
---------------

Write a complete message. An encoding error or a message too large for a fixed topic
leaves the previously published value in place. Rust and C++ return the sequence number,
and Ada has an overload that writes it to an output parameter. Follow the ownership and
concurrency rules of the binding when sharing a port between execution contexts.

.. api-operation:: set

Wait for an update
------------------

Wait for a value newer than the last one read, up to a timeout. Wait from code that
can suspend its execution. In a scheduled step, use an input trigger to wake the step
instead. The TypeScript binding returns a promise.

.. api-operation:: wait

See the talker below and the matching listener in :doc:`../darkbook/ch02_topics`.

.. example:: talker

Scheduling
==========

Drive the component's declared schedule, or combine several activities in one run.
Use the report to inspect the outcome. A step runs under the constraints of the selected
schedule, so move blocking work out of it. See :doc:`../book/ch11_component` and
:doc:`../book/ch12_sequences` for component and sequence examples.

.. api-operation:: run

Services and actions
====================

Service client
--------------

Create a service client with a service name and a request and response type. From
a scheduled step, send the request and collect its answer on a later step. The service
guide covers timeouts and the blocking convenience calls for application-driven code.
See :doc:`../darkbook/ch08_services`.

.. api-operation:: service-client

Action client
-------------

Use an action when work needs progress reports, cancellation or a result available
later. The client creates a goal and uses its goal handle to follow the work.
See :doc:`../darkbook/ch09_actions`.

.. api-operation:: action-client

Parameters
==========

Declare a named parameter with its type and default value. The component can then
read it and configure validation such as ranges or read-only access. Apply incoming
changes at the boundaries described in the language guide.
See :doc:`../darkbook/ch07_parameters`.

.. api-operation:: param

Transforms and time
===================

Look up a transform
-------------------

Look up the transform from a source frame into a target frame at a given instant.
The lookup returns immediately. When the transform is unavailable, the binding reports
an error or an empty result. See :doc:`../darkbook/ch10_transforms` for broadcasting,
the latest available transform and the conditions for interpolation.

.. api-operation:: transform-at

Read domain time
----------------

Read the time used for timestamps, including during simulation or replay.
Within a step, use the cycle's time so every operation in that step uses the same
instant. See :doc:`../book/ch10_time`.

.. api-operation:: now

Lifecycle
=========

A component can be unconfigured, inactive, active or finalized. Its transition
handler can accept or refuse a requested transition. See :doc:`../book/ch09_life_cycle`
for the hooks that run on a transition and how lifecycle state affects scheduling.
