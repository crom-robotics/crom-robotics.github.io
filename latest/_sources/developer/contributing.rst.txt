Contributing
############

CROM is developed in the open at :repo:`CROM`, with its examples at :repo:`crom_examples`.
Issues and pull requests are welcome.

Building and testing
====================

In a ROS 2 Rolling workspace (see :doc:`../getting_started/index`):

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

- the colcon build and the tests of every package, Ada included;
- format and lint of the Rust code (``rustfmt``, ``clippy`` with warnings as errors);
- the ``unsafe`` budget and the one-way count;
- the Rust tests, the benchmark and the tests against real ROS 2 nodes;
- a reproducible build: CROM built twice and compared, and its SBOM;
- the core with the oldest supported Rust (1.75), offline, with the vendored crate;
- the model checking of the store and of the ring of the mailbox (against a reference, and
  every interleaving with ``loom``), and the generated message code;
- coverage.

``crom_examples`` has its own CI, on every push and daily against CROM ``main``: every
example, in every language it is written in, against each other and against ROS 2.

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

A change to the C interface raises its version (``CROM_ABI_VERSION`` in ``crom.h``): a test
keeps the layout of every structure under each version and fails when one changes without
it.

The documentation
=================

The user documentation is in ``CROM/docs`` and changes with the code, in the same pull
request. This website is in :repo:`crom-robotics.github.io`: its API pages include
``CROM/docs``, and the complete programs of the Book come from :repo:`crom_examples`.

License
=======

Apache License 2.0. By contributing you agree that your contribution is licensed under it.
