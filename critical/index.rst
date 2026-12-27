CROM in critical systems
########################

Use this section to decide where CROM fits in a robot whose control loops
have timing and fault-handling requirements. The starting point is a concrete
requirement, such as a motor command that is valid for 100 ms and a drive
that must reach a safe state when valid commands stop.

Design the control path
=======================

1. **Give each control loop a timing contract.** Declare its period or minimum
   interval between releases, deadline and execution cost. If the task model
   fits, ``crom check`` calculates a response bound per CPU from those inputs,
   blocking and the declared platform overhead. Check that the assumptions
   also hold on the deployed equipment. A maximum measured during a run is
   evidence about that run.
2. **State how old the data may be.** An input with a freshness contract can
   hold a step when a sample is too old. Give each command an expiry when
   it has a finite useful life. Decide what the system should do when fresh
   inputs stop or a component fails.
3. **Observe timing and faults on the target.** Trace running cycles under
   representative load. Verify the deadline, freshness and restart reactions
   with the failure cases the system must tolerate.

The procedures are in :doc:`../book/ch14_system`, :doc:`../book/topics` and
:doc:`../book/ch08_watching`. The table of :doc:`guarantees` lists the
conditions for individual mechanisms.

Contain failures independently
==============================

A CROM activity granted real time runs under Linux ``SCHED_FIFO``.
A budget overrun is detected after the step returns. A step that fails to
yield can delay other threads on its CPU, including the process's own
watcher if the watcher cannot run elsewhere. A deadline reaction can occur
after a command was already published. A fallback software mode also takes
time to reach.

Place the last check before the actuator. Give the arbiter its own clock
and an independent stop path. It should accept only intact, unexpired
commands. The safety manual gives an architecture with a hardware watchdog
and a stop path that can act if the nominal control stops responding.
Keep safety inputs within the assumptions of use, which exclude data that
crosses the network or the ROS 2 gateway.

What to verify before commissioning
===================================

- The target kernel, permissions, CPU affinities, IRQ workload and worst
  case interference match the assumptions of the timing analysis.
- Cost, blocking, jitter and context-switch bounds have a stated basis.
  Comparisons against measurements expose violated assumptions. A timing
  verdict must carry any uncertainty inherited from its inputs.
- Each freshness fault, missed deadline, stuck step and loss of communication
  has a defined response. A test measures the time until the actuator reaches
  the required safe state.

Evidence and scope
==================

CROM supports nominal control in the reference safety architecture. The
safety analysis traces relevant hazards and failure modes to requirements,
implementation and verification. The evidence targets IEC 61508-3 SIL 2.
CROM is not certified. The system integrator is responsible for a safety
assessment of the complete system, including the actuator, platform and
independent protections.

.. toctree::
   :maxdepth: 1

   guarantees
   safety-manual
   safety-analysis
   threat-model
   maturity
