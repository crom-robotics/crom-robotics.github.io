Guarantees and conditions
#########################

What CROM guarantees, under which conditions each guarantee holds, and what CROM does not
provide. CROM is the middleware of nominal control with verified contracts, next to the ROS 2
software you already have. It is not the safety path: a safety function stays outside it, and
the :doc:`safety manual <safety-manual>` says how to integrate one. Each row names its
evidence: requirements (SR-n) and rules of ``crom check`` (CK-n) are in the
:doc:`safety analysis <safety-analysis>`, with the code and the tests of each; the sections
are those of the :repo:`design <CROM/blob/main/docs/design.md>`.

.. contents:: On this page
   :local:
   :depth: 1

What CROM guarantees
====================

.. list-table::
   :header-rows: 1
   :widths: 18 34 32 16

   * - Property
     - What CROM guarantees
     - Under which conditions
     - Evidence
   * - Fresh inputs
     - A step never runs on an input older than its ``max_age``; the cycle is held, counted,
       and reacted to after ``on_stale``.
     - The input declares ``max_age``, and CROM carries its data (a CROM component, not the
       callbacks of a ROS 2 node). The age is judged on the clock of the domain; a stamp from
       the future is never fresh.
     - SR-25, SR-26; design 6.6, 6.12
   * - Messages that expire
     - A message is not taken as valid after its ``valid_for``, even if its writer blocks or
       dies; a sample that cannot be decoded never brings an expired value back.
     - Counted from the publication, on the monotonic clock of the machine. Applied by CROM
       readers on the same machine: not by readers on other machines nor by ROS 2 nodes.
     - SR-5; design 5.16, 6.12
   * - Whole values
     - A sample is read whole, as it was published; a value is accepted with its information
       and expiry, or not at all.
     - Data carried by CROM.
     - SR-1, SR-2, SR-29; design 6.12
   * - Checked messages
     - A sample whose CRC-32C does not match is refused, counted and never decoded.
     - The topic declares ``integrity``, end to end from its writer to its readers. Topics only.
     - SR-12; design 22.8
   * - Checked between machines
     - Every sample, request and reply that one CROM machine sends another carries a CRC-32C of
       its bytes, topic, number and stamp; the receiving daemon verifies it before writing or
       answering. A message that does not match is never read: it is counted (``refused_in``)
       and told lost (a gap before the writer's next message; ``Loss::OnLink`` to a client).
     - Between CROM daemons. Messages from ROS 2 nodes (``rmw_zenoh``) carry no check and are
       taken as they come, unless the topic declares ``integrity``. The check is a CRC: it
       detects corruption, not forgery (that is TLS, :doc:`threat-model`).
     - Design 13.22
   * - Fault containment between processes
     - Each writer owns its memory and readers map it read-only; a reader never blocks a
       writer; a writer that dies is seen by its readers, who keep its last value.
     - Against mistakes, not malice: a process of the same user can do anything that user
       can. Memory is sealed against other processes on Linux 5.1 or newer. Processes still
       share the kernel, memory, ``/dev/shm`` and processors, and a process that dies takes
       all its activities with it.
     - SR-3, SR-6, SR-8, SR-9; :doc:`threat-model`
   * - A fast path without allocation
     - Reading, writing, the picture of a cycle, the status and the trace reserve no memory and
       make no system call, except the wait itself and the line that says a cycle was late.
     - In steady state, with fixed topics. Python and Ada still allocate to read strings and
       sequences. A line logged in a step is made in a fixed buffer and queued for the
       console, ``/rosout`` included: nothing allocated, no wait for the console, and the
       lines a full queue cannot take are counted (design 13.23).
     - SR-21, SR-30; design 13.11
   * - Schedulability analysis
     - ``crom check`` computes the worst response time of each real-time activity, with the
       blocking of guarded state, jitter and switches, and compares it with its deadline.
     - Requires defensible cost, blocking and platform timing bounds and an activity
       tied to one CPU. The model supports periodic tasks and sporadic tasks with a
       minimum separation and constrained deadlines. See
       :doc:`../book/ch14_system` for current verdict limitations.
     - CK-50, CK-55 to CK-60, CK-72 to CK-77; design 11.11
   * - Faults that are seen
     - A missed deadline, a stale input, a step that never ends, a daemon that is gone, a
       writer that dies are counted and said, with the declared reaction.
     - The detection times and what each one depends on are in the
       :doc:`safety manual <safety-manual>`. The watcher of stuck steps runs with ordinary
       scheduling: it has no bound while real-time tasks that never yield hold every
       processor. A missed deadline is seen when the step ends.
     - SR-26 to SR-28, SR-33, SR-6
   * - Real time
     - Before the first step, a cycle that requires real time obtains its FIFO priority (the
       one given, or the one its deadline gives), locks memory, prepares the stack and
       applies CPU affinity if requested. If setup fails, the cycle returns the error. Once
       running, CROM's path of the cycle takes no lock without priority inheritance, opens
       no file, writes no console and allocates nothing.
     - Rust, C, C++ and Ada; never Python or TypeScript. Real time granted: the limits of
       the user (``rtprio``, ``memlock``), shown as ``rt80`` in ``crom ps``. How late a cycle
       starts is bounded by the kernel, not by CROM: a kernel without ``PREEMPT_RT`` has a
       wake-up latency that CROM cannot remove. CROM's tests judge a real-time cycle
       against the same cycle without CROM: a plain thread on the same processor, priority
       and period, doing the same work, under the same load (``cyclictest`` does no work,
       and does not show what the kernel does to a cycle that works). On a laptop with
       ``PREEMPT_RT`` CROM's worst start was that of ``cyclictest`` alone. Not yet measured
       on a robot.
     - SR-23, SR-30; AoU-4; design 8.36, 23
   * - A late cycle says why
     - A real-time cycle that ends late says whether its own work, a wait for its processor
       (a thread of more priority, real-time throttling) or a late wake-up of the kernel
       explains it, in its warning, the black box and ``crom ps --json``.
     - Linux with ``/proc/thread-self/schedstat`` readable; otherwise the warning has no
       cause. The cause is read once per warning, never in a step.
     - Design 8.33
   * - Modes of the system
     - Rules only go to safer modes; a change that fails or runs out of time goes down to the
       safe mode, and what was reached is said.
     - On one machine. The safe mode is a configuration of the software: it does not
       acknowledge that the actuator is at rest.
     - SR-34 to SR-37, CK-69; design 22.3
   * - A sealed system
     - A component, port, type or contract that is not in the seal is refused when it is made,
       and nothing is rewired.
     - ``closed: true`` and a seal made with ``crom check --seal``. A process of the same user
       that means harm can go around the library.
     - Design 11.8, 11.11
   * - Signed releases and going back
     - The signature of a release is checked before it starts and each time its daemon starts;
       a release that does not come up is replaced by the one before, and a switch cut by a
       lost connection or a reboot is finished or undone.
     - Releases made with ``crom deploy``. A binary changed inside an environment already
       installed is not seen (that needs dm-verity or IMA). When the result of going back
       cannot be known, it is said, and the machine needs someone to look at it.
     - :doc:`threat-model`; design 20.13
   * - Lockstep replay
     - The cycles due at an instant run one at a time, in a fixed order, and time goes on when
       all have ended.
     - For reproducible testing of components that hand their loop to CROM and whose own code
       is deterministic. A program with a loop of its own does not take part.
     - Design 10.7
   * - Life in the ROS 2 graph
     - CROM components are ROS 2 nodes for the ROS 2 tools, with the same message types.
     - Over ``rmw_zenoh``. From DDS only topics pass, through ``crom_dds_bridge``.
     - :ref:`ros2-interoperability`

What CROM does not provide
==========================

- **It is not the safety path.** There is no command lease checked by its receiver, and no
  token of a cycle completed in time: a command published by a step that then misses its
  deadline stays valid until its ``valid_for`` passes. The safety function, its arbiter and
  its stop path are outside CROM.
- **No enforced time partitioning.** A real-time step that runs too long delays what has
  lower priority on its processor.
- **No bound on the kernel's latency.** CROM wakes a cycle at its instant; how soon the
  kernel runs it depends on the kernel (``PREEMPT_RT`` or not), the interrupts, power states
  and other real-time work of the machine. Measure it on the target with a plain cycle that
  does the same work as yours (``cyclictest`` alone does none), and compare CROM's with it.
- **A response-time bound only where it is proven.** ``crom check`` gives ``UNKNOWN``,
  never a number, for what is outside its model: a sporadic step without ``at_most``, an
  activity not tied to one processor, a cost not declared.
- **No protection against** a hostile process of the same user, root, the kernel or
  physical access, and none against denial of service.
- **No certificate.** IEC 61508-3 SIL 2 is the target of the evidence, not a certification;
  Linux is not a certified operating system. The safety case of a robot is made by whoever
  builds it.
- **No redundancy** (voting, a hot standby), and no mode change coordinated across machines.
- **No real time in Python or TypeScript.**
- **Assumptions of use.** What the system around CROM must make true, and which of it no tool
  can check, is in the :doc:`safety manual <safety-manual>`, with what happens when each one
  does not hold.

What is stable in each language: :doc:`maturity`. How the network is secured and what it does
not cover: :doc:`threat-model`.
