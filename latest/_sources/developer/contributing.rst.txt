Contributing
############

CROM is developed in the open at :repo:`CROM`, with its examples at :repo:`crom_examples`.
Issues and pull requests are welcome.

Building and testing
====================

In a ROS 2 Rolling workspace (see :doc:`../getting_started/index`):

.. code-block:: console

   $ colcon build --symlink-install
   $ colcon test && colcon test-result --verbose

The Rust workspace can also be used directly, from ``CROM/crom``:

.. code-block:: console

   $ cargo test --workspace
   $ cargo fmt --all --check
   $ cargo clippy --workspace --all-targets -- -D warnings

What the CI checks
==================

Every push runs, in the ``ros:rolling`` image and as an unprivileged user:

- the colcon build and the tests of every package, Ada included;
- format and lint of the Rust code (``rustfmt``, ``clippy`` with warnings as errors);
- the Rust tests, the benchmark and the tests against real ROS 2 nodes;
- the core with the oldest supported Rust (1.75), offline, with the vendored crate;
- the model checking of the store (against a reference, and every interleaving with ``loom``).

``crom_examples`` has its own CI, daily against CROM ``main``: every example, in every
language, against each other and against ROS 2.

The rules of the code
=====================

- **Tests for situations**, not only for the happy path: edge values, sequences, failures,
  several threads. A fix comes with the test that failed without it.
- **Every feature with an example** in each language, in :repo:`crom_examples`, tested.
- **Every boundary validated**: arguments, sizes, names, values. No panic crosses the C
  interface.
- **Errors that say what to change.**
- **Short comments that say why**, not what.
- No new third-party dependency without a discussion first.

License
=======

Apache License 2.0. By contributing you agree that your contribution is licensed under it.
