API Reference
#############

Find public signatures, types and fields for the CROM bindings. For a first use
or a complete program, start with :doc:`the Book <../book/index>`.

.. _api-native-references:

Complete references by language
===============================

Use each generated index to look up all its public symbols, including overloads,
arguments, defaults, fields and return values.

.. grid:: 2 2 3 3
   :gutter: 2
   :class-container: crom-api-reference-grid

   .. grid-item-card:: Rust
      :img-top: /images/languages/rust.png
      :class-img-top: crom-api-logo-monochrome
      :link: symbols/rust/crom/index.html
      :link-alt: Rust API reference
      :text-align: center

   .. grid-item-card:: C++
      :img-top: /images/languages/cpp.png
      :link: symbols/cpp/index.html
      :link-alt: C++ API reference
      :text-align: center

   .. grid-item-card:: Python
      :img-top: /images/languages/python.png
      :link: symbols/python/index.html
      :link-alt: Python API reference
      :text-align: center

   .. grid-item-card:: Ada
      :img-top: /images/languages/ada.png
      :class-img-top: crom-api-logo-monochrome crom-api-logo-ada
      :link: symbols/ada/index.html
      :link-alt: Ada API reference
      :text-align: center

   .. grid-item-card:: TypeScript
      :img-top: /images/languages/typescript.png
      :link: symbols/ts/index.html
      :link-alt: TypeScript runtime API reference
      :text-align: center

      `Shared types <symbols/ts-types/index.html>`__

   .. grid-item-card:: C
      :img-top: /images/languages/c.png
      :link: symbols/c/index.html
      :link-alt: C API reference
      :text-align: center

.. contents:: Operations by area
   :local:
   :depth: 1

.. _api-process:

Process lifetime
================

Initialize and shut down
------------------------

Initialization configures process arguments and orderly signal handling. Query
whether shutdown has been requested from an application-driven loop.

.. api-operation:: init

.. api-operation:: ok

A program with ROS 2 nodes starts both with the package ``crom_ros2``:
``crom::rclcpp::init(argc, argv)`` in C++ (header ``crom_ros2/rclcpp.hpp``) and
``crom_ros2.rclpy.init()`` in Python. ``crom::rclcpp::run(...)`` and
``crom_ros2.rclpy.run(...)`` take components, activities, chains, nodes and executors,
and spin each executor in an event loop of CROM; ``spin_at(node_or_executor, schedule)``
makes an activity that runs the callbacks at a schedule instead. See
:ref:`timer-or-activity`.

The generated references also list shutdown request functions, error and status
types, logging levels and the component's logging methods.

.. _api-scheduling:

Components, activities and schedules
====================================

A component names endpoints and owns its activities. A schedule specifies when
a step runs, its deadline, reactions and real-time options. A cycle exposes the
instant sampled for the step, timing and stop information. A chain places ordered
steps within one activity. A group coordinates component lifecycles.

- Rust: `Component <symbols/rust/crom/struct.Component.html>`__,
  `Schedule <symbols/rust/crom/struct.Schedule.html>`__,
  `Cycle <symbols/rust/crom/struct.Cycle.html>`__,
  `Activity <symbols/rust/crom/struct.Activity.html>`__,
  `Chain <symbols/rust/crom/struct.Chain.html>`__.
- C++: `Component <symbols/cpp/classcrom_1_1Component.html>`__,
  `Schedule <symbols/cpp/classcrom_1_1Schedule.html>`__,
  `Cycle <symbols/cpp/classcrom_1_1Cycle.html>`__,
  `Activity <symbols/cpp/classcrom_1_1Activity.html>`__.
- Python: `Component <symbols/python/crom.html#Component>`__,
  `Cycle <symbols/python/crom.html#Cycle>`__,
  `Activity <symbols/python/crom.html#Activity>`__.
- TypeScript: `Component <symbols/ts/classes/Component.html>`__,
  `Cycle <symbols/ts/classes/Cycle.html>`__,
  `Activity <symbols/ts/classes/Activity.html>`__.
- Ada: ``Crom`` and ``Crom.Activities``. C: the scheduling, step, activity and
  chain declarations in the C header. See :ref:`api-native-references`.

.. _api-activity:

Declare an activity
-------------------

.. api-operation:: activity

.. _api-run:

Run and report
--------------

A managed run observes shutdown and reports how it ended, the cycles that ran or
were skipped, deadline misses, and the real-time priority it obtained.

.. api-operation:: run

`Rust RunReport <symbols/rust/crom/struct.RunReport.html>`__ ·
`C++ RunReport <symbols/cpp/structcrom_1_1RunReport.html>`__ ·
`C++ RunReports <symbols/cpp/structcrom_1_1RunReports.html>`__

.. _api-topics:

Topics and ports
================

Connect an input or output
--------------------------

Connect a typed port by name or use the dynamic or byte-oriented API of the
binding. A port's options govern capacity, history, validity, integrity, local
visibility and the reader contract.

.. api-operation:: connect-in

.. api-operation:: connect-out

Read, publish or wait
---------------------

Read the latest value, read from retained history, borrow a view where supported,
or wait for a new value when the calling context permits blocking. Publication
takes a whole message; insufficient fixed capacity leaves the previous value
in place.

.. api-operation:: get

.. api-operation:: set

.. api-operation:: wait

.. _api-fresh-read:

Read a fresh value
------------------

.. api-operation:: fresh-read

`Rust Options <symbols/rust/crom/struct.Options.html>`__ ·
`Rust In <symbols/rust/crom/struct.In.html>`__ ·
`Rust Out <symbols/rust/crom/struct.Out.html>`__ ·
`C++ In <symbols/cpp/classcrom_1_1In.html>`__ ·
`C++ Out <symbols/cpp/classcrom_1_1Out.html>`__ ·
`TypeScript In <symbols/ts/classes/In.html>`__ ·
`TypeScript Out <symbols/ts/classes/Out.html>`__

.. _api-messages:

Messages and conversions
========================

Look up the binding's message traits or interfaces, type descriptions, generic
values, encoded buffers, sample metadata and conversion functions. ROS interface
packages supply their generated message, request, response and goal types.

`Rust public item index <symbols/rust/crom/all.html>`__ ·
`C++ namespace <symbols/cpp/namespacecrom.html>`__ ·
:api-reference:`ts-types` · :ref:`api-native-references`

.. _api-sharing:

Shared state and triggers
=========================

The public APIs cover latest-value sharing, bounded mailboxes, guarded state,
manual and data triggers, and trigger ownership. Consult the binding for which
primitives it provides.

`Rust Shared <symbols/rust/crom/struct.Shared.html>`__ ·
`Rust Guarded <symbols/rust/crom/struct.Guarded.html>`__ ·
`Rust Mailbox <symbols/rust/crom/struct.Mailbox.html>`__ ·
`C++ Guarded <symbols/cpp/classcrom_1_1Guarded.html>`__ ·
`C++ Mailbox <symbols/cpp/classcrom_1_1Mailbox.html>`__ ·
`C++ Trigger <symbols/cpp/classcrom_1_1Trigger.html>`__ ·
`TypeScript Trigger <symbols/ts/classes/Trigger.html>`__

.. _api-shared-value:

Create a shared value
---------------------

.. api-operation:: shared

`C++ Shared <symbols/cpp/classcrom_1_1Shared.html>`__ ·
`C++ SharedWriter <symbols/cpp/classcrom_1_1SharedWriter.html>`__ ·
`C++ SharedReader <symbols/cpp/classcrom_1_1SharedReader.html>`__ ·
`Python Shared <symbols/python/crom.html#Shared>`__ ·
`Python SharedWriter <symbols/python/crom.html#SharedWriter>`__ ·
`Python SharedReader <symbols/python/crom.html#SharedReader>`__ ·
`Rust SharedWriter <symbols/rust/crom/struct.SharedWriter.html>`__ ·
`Rust SharedReader <symbols/rust/crom/struct.SharedReader.html>`__

.. _api-mailbox:

Create a mailbox
----------------

.. api-operation:: mailbox

.. _api-guarded:

Declare guarded state
---------------------

.. api-operation:: guarded

.. _api-calls:

Services and actions
====================

Service client
--------------

The service API defines the server and client, request identifiers, answers,
timeouts, and request and answer loss reporting. A scheduled client can send
a request and collect its answer on another step.

.. api-operation:: service-client

`C++ Server <symbols/cpp/classcrom_1_1Server.html>`__ ·
`TypeScript Server <symbols/ts/classes/Server.html>`__

Action client
-------------

The action API covers goal submission and acceptance, feedback, results and
cancellation. Server options define what to do when a goal arrives while the
server is busy.

.. api-operation:: action-client

`C++ ActionServer <symbols/cpp/classcrom_1_1ActionServer.html>`__ ·
`C++ ActionClient <symbols/cpp/classcrom_1_1ActionClient.html>`__ ·
`TypeScript ActionServer <symbols/ts/classes/ActionServer.html>`__

.. _api-parameters:

Parameters
==========

Parameter declarations define a type, default or required value, and optional
limits or read-only access. The parameter handle reads the value available to
the current step. The component also exposes inspection and freezing of its
parameter configuration.

.. api-operation:: param

`TypeScript Param <symbols/ts/classes/Param.html>`__ ·
:ref:`api-native-references`

.. _api-clock:

Clocks and durations
====================

The clock API distinguishes domain time from elapsed duration. The cycle
reports its domain time and whether that clock reset. Time and duration offer
unit and ROS message conversions.

.. api-operation:: now

Convert a duration to milliseconds
----------------------------------

The millisecond conversion returns a floating-point value and retains fractional
milliseconds. The C interface takes a signed nanosecond count.

.. api-operation:: milliseconds

`Rust Time <symbols/rust/crom/struct.Time.html>`__ ·
`Rust Duration <symbols/rust/crom/struct.Duration.html>`__ ·
`C++ Time <symbols/cpp/classcrom_1_1Time.html>`__ ·
`C++ Duration <symbols/cpp/classcrom_1_1Duration.html>`__ ·
`Python Duration <symbols/python/crom.html#Duration>`__

.. _api-transforms:

Transforms
==========

Look up the transform from a source to a target frame at a given instant.
The lookup returns immediately. The generated references cover broadcasting,
geometry, interpolation and the transform result and error types.

.. api-operation:: transform-at

`C++ TfBroadcaster <symbols/cpp/classcrom_1_1TfBroadcaster.html>`__ ·
`TypeScript TfBroadcaster <symbols/ts/classes/TfBroadcaster.html>`__

.. _api-lifecycle:

Lifecycle and groups
====================

The component and group APIs define states, transitions, hooks, and requests to
configure, activate, deactivate, clean up or shut down. See the binding's
component type for the transition hook and reporting types. ``when_quiet`` queues work for
a moment with no step of the group in progress; ``in_quiet(work, timeout)`` (C
``crom_component_in_quiet``, Ada ``In_Quiet``; not in TypeScript) waits for that work from
outside the run and returns its result (:doc:`../book/ch09_life_cycle`).

`Rust State <symbols/rust/crom/enum.State.html>`__ ·
`Rust Transition <symbols/rust/crom/enum.Transition.html>`__ ·
`Rust Component <symbols/rust/crom/struct.Component.html>`__ ·
`C++ Component <symbols/cpp/classcrom_1_1Component.html>`__ ·
`TypeScript Component <symbols/ts/classes/Component.html>`__

.. _api-system:

System control and inspection
=============================

The manager APIs provide graph and status queries, watches, remapping,
parameter changes and mode requests. The Rust modules also expose formats,
inspection, recording, tracing and tools that operate on domain data.

`Rust system modules <symbols/rust/crom/index.html>`__ ·
`C++ Manager <symbols/cpp/classcrom_1_1Manager.html>`__ ·
`C++ Modes <symbols/cpp/classcrom_1_1Modes.html>`__ ·
`Python manager module <symbols/python/crom/manage.html>`__ ·
`TypeScript Manager <symbols/ts/classes/Manager.html>`__ ·
:doc:`Crom Manager HTTP API <manager>` · :doc:`Command reference <../book/cli>`

.. _api-span:

Mark a span in the cycle trace
------------------------------

.. api-operation:: span

.. toctree::
   :hidden:

   manager
