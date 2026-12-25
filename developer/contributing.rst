Contributing
############

CROM is developed in the open at :repo:`CROM`, with its examples at :repo:`crom_examples`.
Issues and pull requests are welcome.

Building and testing
====================

In a ROS 2 Rolling, Lyrical or Jazzy workspace (see :doc:`../getting_started/index`):

.. code-block:: console

   $ colcon build --symlink-install
   $ colcon test --parallel-workers 1 && colcon test-result --verbose

The tests run one package at a time, as in CI: many of them start processes and measure
times, and they disturb each other when they run side by side.

Ada and TypeScript are optional. Without an Ada compiler ``crom_ada`` is skipped, and
without Node ``crom_ts`` is. ``CROM_REQUIRE_ADA=1`` and ``CROM_REQUIRE_TS=1`` make a
missing tool an error instead; CI builds with the first.

The Rust workspace can also be used directly, from ``CROM/crom``:

.. code-block:: console

   $ cargo build -p crom-sys && cargo test --workspace
   $ cargo fmt --all --check
   $ cargo clippy --workspace --all-targets -- -D warnings

With `Pixi <https://pixi.sh>`_, from the root of the CROM repository, the same things are
tasks, with ROS 2 Rolling from RoboStack:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Task
     - What it runs
   * - ``pixi run test``
     - The tests of the Rust workspace and of ``crom_bench``
   * - ``pixi run test-release``
     - The same tests optimized, as the ROS build runs them: timing bugs show up here
   * - ``pixi run lint``
     - ``clippy`` with warnings as errors
   * - ``pixi run fmt-check``
     - ``rustfmt``
   * - ``pixi run coverage``
     - Coverage of the workspace, with ``cargo llvm-cov``
   * - ``pixi run verify-model``
     - The store against a reference model
   * - ``pixi run verify-loom``
     - Every interleaving of the store, the rings and the requests, with ``loom``
   * - ``pixi run verify-gen``
     - The generated message code, compiled for every installed interface and checked
       against ROS 2
   * - ``pixi run interop``
     - The tests against real ROS 2 nodes, with a router of their own
   * - ``pixi run router``
     - The Zenoh router of ``rmw_zenoh``

The scripts in ``tools/``
=========================

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Script
     - What it does
   * - ``unsafe_budget.sh``
     - Counts the ``unsafe`` of each crate against its budget
       (``crom/unsafe-budget.txt``). It fails if a crate is over. Raising a budget needs
       its reason written in that file.
   * - ``one_way.sh``
     - Counts the places where something is done outside the one mechanism that has it.
       What is left is listed in ``one_way.txt`` and may only go down.
   * - ``public_api.sh``
     - Counts the uses of the inside of the core by the command and the daemon, which
       should go through the public API of ``crom``; what is left is in ``public_api.txt``
       and may only go down.
   * - ``coverage_core.sh``
     - Measures the coverage of branches and conditions of the safety core, against the
       exceptions written in ``safety/coverage_exceptions.yaml``.
   * - ``gen_cdr_fixtures.py``
     - Writes the messages serialised by ROS 2 itself that every binding is tested
       against, for the distribution in use.
   * - ``cargo.sh``
     - Runs cargo in a clean environment, with a memory limit.
   * - ``miri.sh``
     - Runs under Miri the tests that do not need the operating system.
   * - ``reproducible.sh``
     - Builds twice, in two places, and compares the binaries.
   * - ``fake_robot/``
     - A container that stands for a robot, to try ``crom deploy`` without one.
   * - ``bench/``
     - Runs the same publish and subscribe load on CROM, on ROS 2 and on their
       combinations, and makes the report.
   * - ``interop/``
     - Small C programs that talk to ``rmw_zenoh`` with nothing but Zenoh, used to pin
       down its wire protocol.

What the CI checks
==================

Every push runs, in the ``ros:rolling`` image and as an unprivileged user:

- the colcon build and the tests of every package, Ada included, also in the ``ros:lyrical``
  and ``ros:jazzy`` images;
- format and lint of the Rust code (``rustfmt``, ``clippy`` with warnings as errors);
- the ``unsafe`` budget, the one-way count and the count of the command's uses of the
  public API, which may only go down;
- the licences, advisories and sources of every dependency (``cargo-deny``);
- the memory budgets: under 1 MiB per component, under 10 MiB for the daemon;
- the safety trace: the safety analysis is generated again from ``safety/*.yaml`` and fails
  if a failure mode is left without a requirement, or a requirement without code or test;
- the coverage of branches and conditions of the safety core;
- a cross build for ARM, with the tests of the core under emulation;
- the Rust tests, the benchmark and the tests against real ROS 2 nodes;
- a reproducible build: CROM built twice and compared, and its SBOM;
- the core with the oldest supported Rust (1.75), offline, with the vendored crate;
- the model checking of the store and of the ring of the mailbox (against a reference, and
  every interleaving with ``loom``), and the generated message code;
- the C interface, the C program and the tests of ``crom_cpp`` under AddressSanitizer with
  UBSan and LeakSanitizer, then ThreadSanitizer;
- coverage.

Miri and the fuzzing of the parsers (CDR, ``.msg`` files, YAML) run every week, and by
hand.

``crom_examples`` has its own CI, on every push and daily against CROM ``main``: every
example, in every language it is written in, against each other and against ROS 2.

How CROM is tested
==================

CROM is tested from what its users want, in every combination, under four rules (design
16.22). They were accepted for 1.0 and are being put in place:

#. **The matrix.** Every feature a step uses (topics, history and drain, services,
   actions, parameters, TF, life cycle, modes, shared state and mailboxes, triggers) is
   tested in every execution model (a component's own run, an activity, a chain, a step
   triggered by data) and in every language that offers it. The matrix is generated from
   one table of features and models: a new feature adds a row, a new model a column, and a
   cell that does not apply says why.
#. **Examples from the user's goal are acceptance tests.** The programs of
   :doc:`../ros2/index` (each written first for ROS 2, then for CROM) run in CI and must
   pass. When one needs a workaround, the API is fixed, not the example.
#. **Round trips between layers.** For each cell of the matrix, what the program runs, what
   it describes and what ``crom check`` analyses are the same execution contract, and what
   an input accepted is what every binding shows.
#. **Under load.** The suites that depend on timing run a second time with background load
   on part of the cores (``stress-ng``), so that what fails only under load fails at home.

A feature or an execution model is not done until its row or column of the matrix passes,
and a defect found outside the tests gets the test that would have found it.

**The stress bench** (``crom_stress``, crate ``crom-stress``) takes CROM to its limits:
scale (thousands of topics), faults (processes killed at random moments), dynamics
(writers and readers that come and go), duration (a soak of hours), real time under load
and the network (two machines, the bridge to ROS 2 under load). Each scenario is
reproducible from its seed and checks invariants: no torn or corrupt message, no loss that
is not counted, no unanswered call, no late cycle where real time is granted. The quick
level runs in minutes, without root, with ``cargo test -p crom-stress``; the concurrency and
memory of the core are checked by ``loom`` models, Miri, the sanitizers and fuzzing of the C
interface, the system files and the recordings.

The rules of the code
=====================

- **In the core, once.** A feature is implemented in the Rust core and the bindings only
  adapt it. If two languages need the same logic, it belongs in the core, behind the C
  interface.
- **Tests for situations**, not only for the happy path: edge values, sequences, failures,
  several threads. A fix comes with the test that failed without it.
- **Every feature with an example** in each language, in :repo:`crom_examples`, tested.
- **Every boundary validated**: arguments, sizes, names, values. No panic crosses the C
  interface.
- **No new** ``unsafe`` **without a reason.** It lives in the few modules that allow it,
  each block with its ``SAFETY`` comment.
- **Errors that say what to change.**
- **Simple by default.** A new feature must not ask anything of a program that does not
  use it. What is demanding appears when it is declared.
- **Short comments that say why**, not what.
- No new third-party dependency without a discussion first.

- **The safety evidence in step**: a change to the safety core keeps ``safety/*.yaml`` up to
  date, and ``CROM_SAFETY_WRITE=1 cargo test -p crom --test safety_trace`` writes
  ``docs/safety-analysis.md`` again; every new branch of the core is tested or excused in
  ``safety/coverage_exceptions.yaml``.

The C interface is 1.x: a minor version only adds functions, and fields at the end of the
structs that start with their size; nothing is removed and no signature changes (see
:doc:`new_language`). ``crom-sys/abi/layout.txt`` keeps the layout of every struct under
``CROM_ABI_MAJOR``.``CROM_ABI_MINOR``, and the layout tests (of the library, Python, Ada and
TypeScript) fail on any other change, or on a change without a new version.
``docs/formats.md`` has the line of each version.

The documentation
=================

The user documentation is in ``CROM/docs`` and changes with the code, in the same pull
request. This website is in :repo:`crom-robotics.github.io`: its API pages include
``CROM/docs``, and the complete programs of the Book come from :repo:`crom_examples`.

License
=======

Apache License 2.0. By contributing you agree that your contribution is licensed under it.
