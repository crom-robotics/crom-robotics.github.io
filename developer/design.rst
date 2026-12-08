Design
######

CROM is a set of Rust crates with a C interface on top, the APIs of the other languages on
top of that, and a daemon that links a machine with the rest of the ROS 2 world.

.. code-block:: text

     Rust API (crom)      C++ (crom_cpp)   Python (crom_py)   Ada (crom_ada)
          │                     └──────────────┬──────────────────┘
          │                          C interface (crom-sys: libcrom_c, crom.h)
          ├────────────────────────────────────┘
     crom-shm (store, clock, status, traces)   crom-idl (types, CDR, RIHS01)
     crom-core (names, domain, records, graph)
                                   ▲
     cromd (gateway, services, clock) ── crom-zenoh (rmw_zenoh protocol) ── ROS 2
     crom-cli (the crom command: reads shared memory, asks cromd)

The crates
==========

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Crate
     - What it is
   * - ``crom-core``
     - The model shared by components and the daemon: names (resolved as in ROS 2), the
       domain and its directory, the endpoint records each component writes, the graph.
   * - ``crom-shm``
     - The shared-memory store: one segment per writer, mapped read-only by its readers,
       with pinning across processes so that a reader never sees a value being rewritten
       and never blocks the writer. Also the clock page of the domain, the status page of
       each cycle, the trace rings and the locks. Model checked with ``loom``.
   * - ``crom-idl``
     - Interface definitions: the ``.msg``/``.srv``/``.action`` parser, the RIHS01 type hash
       of ROS 2, CDR, and the generators of message types for each language.
   * - ``crom``
     - The Rust API: components, inputs and outputs, cycles and sequences, the life cycle and
       groups, parameters, services, actions, TF, logging.
   * - ``crom-sys``
     - The C interface every other language is built on.
   * - ``crom-zenoh``
     - The wire protocol of ``rmw_zenoh`` and a session on Zenoh.
   * - ``cromd``
     - The daemon: announces the components on the ROS 2 graph, bridges topics, services and
       actions with Zenoh, follows ``/clock``, cleans up after components that die.
   * - ``crom-cli``
     - The ``crom`` command.

The data path
=============

A writer owns a segment of shared memory sized for its largest message, and its readers map
it read-only. Publishing writes a new value and makes it visible atomically; readers take
the latest one, or the new value of each writer, without locks the writer would have to wait
for. The daemon is not in this path: two components of a machine keep talking without it.
When somebody outside subscribes to a topic, the daemon reads it like any other reader and
forwards it to Zenoh; what comes from outside it writes into shared memory as one more
writer.

Cycles
======

A cycle runs a step at fixed instants of the clock of the domain. Before each step it takes
the picture of the declared inputs and checks their freshness contracts; after it, it
accounts for the step (time, deadline, lateness) and writes the status page that ``crom ps``
reads and the trace ring that ``crom trace`` reads. A sequence drives several cycles from
one: each stage begins right before its own step. The life cycle is attended at the start
of a cycle, never during a step; groups share one life cycle, with the code of each member
run in order, all or none going up, and only once no step of the group is in progress going
down.

The clock
=========

The time of a domain is a page of shared memory written by its single source: nobody (the
system's clock), a recording played with its clock, or the daemon following ``/clock``. A
change of source, or time going back, changes its epoch: cycles start afresh and transform
buffers forget what moved. In lockstep, the source waits for every due cycle before moving
time on.

Principles
==========

- **Checked, not documented.** A rule that matters is enforced: a step that would wait is
  refused, a value out of range never reaches the component, a contract that does not hold
  holds the cycle.
- **Errors that say what to do.** Every refusal says why, and what to change.
- **Nothing in the way.** No daemon in the local data path, no allocation in steady state,
  no system call but reading the clock.
- **Part of ROS 2.** Same interfaces, same tools, same conventions.
