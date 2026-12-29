Design
######

CROM is a set of Rust crates with a C interface on top, the APIs of the other languages on
top of that, and a daemon that links a machine with the rest of the ROS 2 world.

.. image:: /images/crom-architecture.svg
   :class: crom-architecture
   :target: ../_images/crom-architecture.svg
   :alt: CROM architecture. Rust uses the runtime directly. C++, Python, Ada
         and TypeScript use its C interface. The local data path uses shared
         memory. The cromd daemon connects it to ROS 2 through crom-zenoh.

The Rust core implements scheduling, lifecycle, reactions, messaging and TF.
Bindings adapt those operations to the language's types, callback and
ownership rules. See the :doc:`feature matrix <../critical/maturity>` for
binding coverage.

The repository
==============

.. list-table::
   :header-rows: 1
   :widths: 24 76

   * - Directory
     - What it is
   * - ``crom``
     - The Rust workspace: the crates below, the ``cromd`` daemon and the ``crom`` command.
       Also ``verify`` (model checking of the store), ``gentest`` (the generated message
       code, compiled and checked against ROS 2) and ``fuzz`` (the fuzzing of the parsers),
       kept outside the released workspace, and ``watch``, ``libcrom_watch``: the
       interposer of ``malloc`` that lets the core see the allocations of real-time steps in
       C, C++ and Ada.
   * - ``crom_cpp``
     - The C++ API: headers on the C interface.
   * - ``crom_py``
     - The Python API: ``ctypes`` on the C interface.
   * - ``crom_ada``
     - The Ada API, built where an Ada compiler is installed.
   * - ``crom_ts``
     - The TypeScript API for Node, built where Node is installed: ``@crom/node`` on the C
       interface and ``@crom/types``, the messages in CDR with nothing native.
   * - ``crom_idl``
     - CMake that generates the types of a package of ROS 2 interfaces, once, and installs
       them.
   * - ``crom_interfaces``
     - The types of the usual ROS 2 interface packages: ``crom_std_msgs``,
       ``crom_sensor_msgs`` and so on.
   * - ``crom_dds_bridge``
     - A bridge of topics between DDS and CROM, for hardware that speaks only DDS.
   * - ``crom_bench``
     - The same publisher and subscriber as CROM components and as ROS 2 nodes, to measure,
       and ``crom_bench_wcet``, the worst case of each primitive.
   * - ``crom_guide_test``
     - Builds and runs the first package of the guide as it is written there (tests only).
   * - ``safety``
     - The safety evidence as data: hazards, unsafe control actions, failure modes,
       requirements with their code and tests, assumptions of use, the confidence in the
       tools, and the justified exceptions of coverage. ``docs/safety-analysis.md`` is
       generated from it, and a test checks that nothing is left uncontrolled.
   * - ``templates``
     - A template for a command of your own, ``crom-<name>``, in Python.
   * - ``docs``
     - User and developer documentation. The website includes its command options
       in the relevant Book chapters.
   * - ``tools``
     - Scripts for development: see :doc:`contributing`.

The crates
==========

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Crate
     - What it is
   * - ``crom-core``
     - The model shared by components and the daemon: names (resolved as in ROS 2, with
       the remapping rules of the command line), the domain and its directory, the
       endpoint records each component writes, the graph.
   * - ``crom-shm``
     - The shared-memory store: one segment per writer, sealed by it and mapped read-only
       by its readers, with pinning across processes so that a reader never sees a value
       being rewritten and never blocks the writer. Also the clock page of the domain, the
       status page of each cycle, the trace rings, the ring of the mailbox, the ring of
       the black box and the lock with priority inheritance. Model checked with ``loom``.
   * - ``crom-idl``
     - Interface definitions: the ``.msg``/``.srv``/``.action`` parser, the RIHS01 type hash
       of ROS 2, CDR, and the generators of message types for each language.
   * - ``crom``
     - The Rust API: components, inputs and outputs, cycles, sequences, activities and
       loops, the life cycle and groups, parameters, services, actions, TF, logging, what a
       program declares.
   * - ``crom-formats``
     - The formats of CROM as a library: recordings in MCAP, execution traces, the black
       box.
   * - ``crom-sys``
     - The C interface every other language is built on.
   * - ``crom-zenoh``
     - The wire protocol of ``rmw_zenoh`` and a session on Zenoh.
   * - ``cromd``
     - The daemon: announces the components on the ROS 2 graph, bridges topics, services and
       actions with Zenoh, follows ``/clock``, cleans up after components that die, keeps
       the modes and the restarts of the system, and writes the black box to disk.
   * - ``crom-cli``
     - The ``crom`` command: the tools that look (``ps``, ``top``, ``graph``, ``why``,
       ``trace``), ``crom check``, ``crom deploy`` and the rest.
   * - ``crom-stress``
     - The stress bench (not released): scenarios of scale, faults, dynamics, duration,
       real time under load and the network, each reproducible from its seed, that check
       the invariants of CROM from what every process reports.

The data path
=============

A writer owns a segment of shared memory, and its readers map it read-only. Publishing
writes a new value and makes it visible atomically; readers take the latest one, or the new
value of each writer, without locks the writer would have to wait for. The daemon is not in
this path: two components of a machine keep talking without it. When somebody outside
subscribes to a topic, the daemon reads it like any other reader and forwards it to Zenoh;
what comes from outside it writes into shared memory as one more writer. Between CROM
machines every message carries a CRC-32C, made by the sending daemon as it reads the slot
and verified by the receiving one before anything is written or answered: a link cut in
the middle of a frame cannot hand a reader wrong bytes.

Who joins is prepared off the hot paths. One thread per process, the *discoverer*, sleeps
on the epoch of the domain (a futex) and does all the work of a change: it reads the
directory, maps the slots of new writers and the segments of new readers, and publishes per
port a table with a generation. Between cycles a port compares the generation and swaps
its table: no system call, no allocation, whatever the size of the domain.

A value is accepted whole, or not at all. Taking a sample gives a candidate (its bytes, its
information, its expiry); a decode that succeeds accepts it, and the value, the information,
the expiry and the topic are replaced together; one that fails refuses it, the port keeps
what it had and counts the refusal. Freshness is judged on accepted values only, and a
binding keeps no state of an input: it asks the core.

The memory of a topic comes from its type. A type with a largest message takes exactly
that. Any other starts small and grows when a message does not fit. A topic declared fixed
is reserved whole and never grows; a real-time cycle makes its outputs fixed by itself,
because growing reserves memory and makes system calls.

Cycles
======

A cycle runs a step at fixed instants of the clock of the domain. Before each step it takes
the picture of the declared inputs and checks their freshness contracts, the integrity of
each message and how long its writer said it is good for; after it, it accounts for the
step (time, deadline, budget, lateness, holds of guarded states past their declared most
and, in real time, allocations) and writes the status page that
``crom ps`` reads and the trace ring that ``crom trace`` reads. The reactions to missed
deadlines and stale inputs are decided there too. Between cycles it reads the beat of the
daemon, without a system call. A real-time cycle never looks a name up in the file
system: what it must open later (the beat of a daemon that comes after it) is opened by the
discoverer of its process and handed over, because an open can wait for any process that
creates or removes a file in the same directory. A late real-time cycle reads the kernel's
counters of its thread once, when it says it was late, to tell its own work from a wait for
its processor or a late wake-up. A thread per process watches the steps
in progress, to say when one does not end. It starts with a handshake, as every thread of
CROM that watches or decides does (each thread of an activity, the modes and the restarts
of the daemon): it answers ready or failed before the caller goes on, and a failure is an
error of the start, never a line in a log. Every wait has a deadline and a wake.

A line logged in a step never touches the console: it is made in a fixed buffer and put in
a bounded queue of the process, without locks or system calls, and the thread
``crom-console`` writes it. A full queue loses the line and counts it.

The files of a domain changed in place (the routers file, mode requests, the modes log)
have one writer at a time, under a lock file. A writer waits for that lock in the kernel
(an open file description lock, ``F_OFD_SETLKW``), woken when the holder lets go or dies;
none of these files is written from a real-time thread.

A sequence drives several cycles from one: each stage begins right before its own step. The
life cycle is attended at the start of a cycle, never during a step. Groups share one life
cycle, with the code of each member run in order, all or none going up, and only once no
step of the group is in progress going down.

Activities and loops
====================

An activity is a schedule, its ports and a step, in a thread CROM makes. A loop is a
sequence with a name, run the same way. One ``run`` starts all of them and stops them
together, and the thread that calls it makes the transitions of the life cycle, with no
step in progress. The ports given to an activity belong to it while it runs: a use from
another thread is an error, not a race.

Activities exchange data through ``Shared`` (the latest value, one writer, nobody waits),
``Mailbox`` (notices in order) and ``Guarded`` (large state, with a lock that inherits
priority). They are in the core, so every language has the same ones.

A program that makes no component still has one: **the component of the process**, made
when an activity first needs it and called as the program. That is what lets an
``rclcpp`` or ``rclpy`` program use activities next to its own nodes. It is also the
logger of the process (``crom::info``, ``crom.info``, ``crom::process::info``): its
lines go to the console, the black box and ``/rosout``, and the process appears in the
ROS 2 graph as a node named as the program. The package ``crom_ros2`` joins the two: one ``init`` for
both, and one ``run`` that takes activities and nodes and spins each executor in an
**event loop** of CROM (a thread with no schedule and no life cycle), so callbacks run
when their messages arrive, not when an activity polls.

Languages that cannot be called from another thread go through a bridge: a thread of CROM
keeps the rate, the deadline and the life cycle, and the step runs in the thread of the
language. TypeScript works this way: no thread of CROM ever calls JavaScript.

The clock
=========

The time of a domain is a page of shared memory written by its single source: nobody (the
system's clock), a recording played with its clock, or the daemon following ``/clock``. A
change of source, or time going back, changes its epoch: cycles start afresh and transform
buffers forget what moved. In lockstep, the source waits for every due cycle before moving
time on. Machines whose clocks are not synchronized take the time of one of them, and
follow it by going a little faster or slower.

What a program declares
=======================

When a cycle is made, the core builds its **execution contract** once, from its schedule
and its ports: its identity (machine, process, component, activity), its executor (real
time off, tried or required, processors, priority), its arrival (periodic, sporadic with its
least gap, or both), its deadline and budget, the guarded states it may hold, the ports it
owns and its reactions. The runtime runs from it, the description writes it, ``crom check``
reads it into the same type, and the seal keeps it: the three never rebuild it with rules
of their own, so they cannot disagree.

Any CROM program describes itself without running (``CROM_DESCRIBE=1``): it runs as far as
its cycles, in a domain of its own, writes as YAML the components, the contract of each
cycle (description format 2), ports, types and parameters it made, and ends. No step runs.

``crom check`` is built on that. It asks every process of the system file, all at once and
off the network, and checks that they fit: writers, types, freshness, chains, the response
time of the real-time activities of each processor (with the blocking of guarded states,
the jitter of activations and the cost of switches: ``sections:`` and ``timing:`` in the
file), parameters, memory and modes. Each property gets a verdict, ``PASS``, ``FAIL``,
``UNKNOWN`` (with what is missing) or ``NA``, and the model is kept to what can be proven
simply: what is outside it is ``UNKNOWN``, never a number. A contract that declares rigor
turns its ``FAIL`` and ``UNKNOWN`` into errors. ``crom
check --seal`` writes what it checked, contracts included, and a sealed domain refuses
everything else.
``crom deploy`` runs the check, packs the pixi environment of the workspace for the robot,
and installs the system there as units of systemd. The switch from one release to the next
is a transaction kept on the robot: a program outside the releases (``crom-switch``) writes
a journal before each step, so a switch cut by a lost connection or a reboot is finished or
undone, and a verifier outside the releases (``crom-verify``) checks the signed manifest of
the whole release tree before anything of it runs.

Principles
==========

- **Checked, not documented.** A rule that matters is enforced: a step that would wait is
  refused, a value out of range never reaches the component, a contract that does not hold
  holds the cycle.
- **Errors that say what to do.** Every refusal says why, and what to change.
- **Nothing in the way.** No daemon in the local data path, no allocation in steady state,
  and no system call in a cycle but waiting for the next one.
- **Simple by default, strict when declared.** A program written as in ROS 2 works with
  nothing declared. Budgets, chains, a sealed system and security appear only when
  somebody asks for them.
- **One way to do each thing.** What has a home in the core is done nowhere else. CI counts
  the exceptions, and the count only goes down.
- **Light.** The machinery of CROM works on demand and does not poll: a reader that waits
  sleeps in the kernel, and a topic leaves the machine only while somebody outside wants
  it.
- **Part of ROS 2.** Same interfaces, same tools, same conventions.
