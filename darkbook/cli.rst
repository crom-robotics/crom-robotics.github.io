:nosearch:

Command index
#############

Use ``crom help`` for the installed list and ``crom <command> --help`` for the
syntax supported by that version. Each entry leads to the chapter that
shows the command in use.

.. list-table::
   :header-rows: 1

   * - Command
     - Where to use it
   * - ``node list``, ``ps``
     - :doc:`ch01_getting_ready` for discovery and :doc:`ch12_watching`
       for timing and state.
   * - ``topic list``, ``topic info``, ``top``
     - :doc:`ch02_topics` for a first topic and :doc:`ch12_watching` for diagnostics.
   * - ``graph``, ``why``, ``remap``, ``topic echo``, ``topic hz``
     - :doc:`subscribing` for the connected graph and remapping, and
       :doc:`ch12_watching` for diagnosis.
   * - ``trace``, ``blackbox``, ``fault``, ``usage``, ``audit``
     - :doc:`ch12_watching`.
   * - ``generate cpp``, ``generate rust``, ``generate ada``, ``generate ts``
     - :ref:`How interface bindings are generated <dark-generate-interfaces>`.
   * - ``param``
     - :doc:`ch07_parameters`.
   * - ``lifecycle``
     - :doc:`ch06_life_cycle`.
   * - ``service list``, ``action list``
     - :doc:`ch08_services` and :doc:`ch09_actions`.
   * - ``tf``
     - :doc:`ch10_transforms`.
   * - ``bag``, ``clock``
     - :doc:`ch11_time`.
   * - ``schedule``, ``check``, ``seal``
     - :doc:`ch04_sequences` and :doc:`systems`.
   * - ``mode``, ``restart``
     - :doc:`modes`.
   * - ``deploy``, ``doctor``, ``sbom``, ``shell``, ``run``, ``env``
     - :doc:`ch16_deploying`.
   * - ``security``
     - :doc:`security`.
   * - ``manager``
     - :doc:`manager`.

Going deeper into command conventions
=====================================

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## Commands of your own, and JSON for programs
   :until-section: ## Two kinds of information

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## Environment variables
