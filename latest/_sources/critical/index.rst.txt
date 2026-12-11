Critical systems and CROM
#########################

A robot that moves near people, carries a load or drives on a road is a critical system:
some of its failures are not bugs to fix in the next release, they are accidents. Such a
system has to answer questions that a demo never asks. *How late can this command be?
What happens if this sensor stops? Can this process take another one down with it? Will
the same input give the same output tomorrow?*

ROS 2 is where robot software lives today, and CROM is built to keep it there. What CROM
adds is a way of writing components in which those questions have answers — answers given
by the middleware and checked by it, not left to the discipline of each programmer.

.. contents:: On this page
   :local:
   :depth: 1

Time is explicit, and it is checked
===================================

A CROM component does not wait for callbacks. It **hands its loop to CROM**, and CROM runs
its step at a fixed rate:

- **Without drift**: cycles are fixed instants. A late cycle does not move the next ones, and
  the cycles that could not run are counted as *skipped*, not silently piled up.
- **Deadlines** are declared and measured. A cycle that ends after its deadline is counted,
  per component, and shown live by ``crom ps``.
- **Real-time scheduling** is asked for in one line. The priority is not chosen by hand: it
  follows from the deadline (the shorter, the higher), with the same rule in every process,
  so priorities across a system are consistent by construction. The memory of the process
  is locked in RAM, and the cycles can be tied to a processor. Where the system does not
  allow it, the error says what to change.
- **A step never waits for somebody else.** Calls that wait (asking a service and waiting
  for the answer, waiting for an action to end) are **refused inside a step**, by CROM, with
  an error that says what to use instead: ask in one cycle, look at the answer in the next.
  A slow server cannot steal the pace of its clients.
- **The data path does not allocate.** In steady state, reading and writing topics, taking
  the picture of a cycle and tracing it reserve no memory and make no system call besides
  reading the clock. A test counts the allocations of thousands of cycles and fails on the
  first one.

Data you can trust
==================

- **A picture per cycle.** When a cycle begins, CROM takes a picture of the inputs of the
  component. During the step they do not change: two reads of one input never disagree,
  and the step reasons about one consistent instant.
- **Freshness contracts.** An input can declare how old its value may be. While that does
  not hold the step **does not run**: the cycle is *held*, counted, and ``crom why`` tells
  which input broke its contract and by how much. A controller that requires a pose newer
  than half a second simply cannot compute a command from an older one; with nobody
  commanding, the robot brakes.
- **Bounded messages.** A writer declares the largest message it publishes. A larger one is
  refused with an error that says both sizes; nothing half-written is ever read.
- **Types are checked.** Messages carry the type identity of ROS 2. A writer of another type
  on the same topic is an error for its readers, not silent garbage.

Determinism
===========

- **Components in a fixed order.** Several components can run one after the other in one
  sequence, every cycle, each on a fresh picture of what the ones before it just published.
  Data crosses the whole chain in one cycle, and the order never depends on which thread
  wakes up first. Each component of a sequence can still go at its own rate, kept without
  drift.
- **One clock for the whole system.** The time of a CROM system is the clock of its domain:
  the system's, or a simulator's, or a recording's — for every component at once, with
  nothing to set in each. Freshness is judged by that time, so pausing a simulator makes no
  data stale; deadlines are still measured on the wall.
- **Replays that are the same, bit by bit.** In *lockstep*, a recording advances instant by
  instant and waits for every component: the cycles due at an instant run one at a time, in
  a fixed order. What a component computes then depends on its inputs and on nothing else
  — not the load of the machine, not the scheduler. Every replay is the same replay.

Isolation and failures
======================

- **Each writer owns its memory**, and readers map it read-only. A component cannot corrupt
  the data of another one, by bug or by design.
- **A reader never blocks a writer.** A slow or stopped reader does not make anybody wait.
- **A crash stays where it happened.** When a component dies — even with ``kill -9`` — the
  daemon removes it from the graph, frees what it held and deletes its records within a
  fraction of a second. The other writers and readers of its topics are not disturbed, and
  a reader can tell that a value has no writer any more.
- **Private by default.** The shared memory of a system belongs to the user who runs it: no
  other user of the machine can read, write or prepare it. Components open no network
  connections; only the daemon does, so there is one place where what leaves and enters the
  machine is decided.

Systems that start and stop as one
==================================

Every component that hands its loop to CROM has the life cycle of a ROS 2 managed node, and
its step only runs while it is active — enforced by CROM, not left to the component.

Components can form a **group** with one life cycle, each with its own code for the
transitions:

- **Going up, all or none.** The leader goes first and then the others, in their order. If
  one refuses, those that already went are taken back, in reverse order: nothing is left
  half configured.
- **Going down, always.** The group first stops starting steps and **waits for the ones in
  progress, in every thread**; then the members go down in reverse order. No code for a
  transition ever runs during a step of its group. And the group goes down whoever refuses:
  stopping a robot cannot depend on one component agreeing.

In EasyNav on CROM, the controller is the last to go up and the first to go down: the
robot is braked before anything else is touched.

- **A fault is not a refusal.** Code for a transition that throws (or panics) does not just
  refuse it: the transition is undone and the run ends with that error, instead of waiting
  for ever in a state nobody can leave.

Threads you do not write
========================

A component that does several things at several paces declares **activities** and
**loops**, and CROM makes the threads, prioritizes them and stops them together. The ports
given to an activity are **its own**: its outputs are written from its step only — from
anywhere else it is an error, not a race. Activities cooperate through a ``Shared`` value
(the latest state, one writer, nobody waits) or a ``Mailbox`` (notices, in order, each once,
sending never waits): no locks in the application, no priority inversion. And no step of any
of them runs while a transition is made.

You can see what happens
========================

A system that cannot be observed cannot be trusted. In CROM:

- **Every step is traced**, always, in a ring of shared memory that costs the component a
  few words per step and no system call. A step can mark stretches of its own with a name.
  ``crom trace`` turns that into figures, a picture along time and histograms, or a file for
  Perfetto.
- **The state of every cycle is visible from outside** while it runs: rate, steps, held,
  late and skipped cycles, step times, or a step that does not return.
- **Looking does not disturb.** The tools read shared memory; they subscribe to nothing.

How CROM itself is built
========================

- **A core in Rust**, memory safe, with a C interface as the stable boundary underneath every
  language. No panic and no exception crosses it; every argument is checked.
- **Unsafe code kept small, in known places, and only going down.** The main crate forbids
  it. The shared-memory store keeps it in three modules: the system calls, the mapped memory
  (seen only through checked accessors) and its layout. The C interface converts every
  pointer it receives once, at its entry, into safe types. Every crate has a budget of
  ``unsafe`` that CI enforces and that can only go down. What runs without the operating
  system is checked with Miri, and the rest runs under AddressSanitizer.
- **Few dependencies.** The core uses one third-party crate, vendored. The shared-memory store
  is model checked with ``loom``, the code of every language is tested against hundreds of
  messages serialised by ROS 2 and against corrupted ones, and the C++ tests run under
  AddressSanitizer and UBSan.
- **Ada**, a language with a long history in critical software, is a first-class citizen
  next to Rust, C++ and Python.

What is not there yet
=====================

CROM is young, and honest about it. It is not certified, and it does not claim to be
certifiable today. On the way to critical deployments:

- evidence for certification and qualification of the tools;
- redundancy, fault injection and a black box;
- temporal partitioning and certified operating systems;
- modes of the whole system, and a controlled supply chain;
- encrypted, authenticated connections between machines, and per-component permissions.

Follow the progress on :repo:`GitHub <CROM>`.
