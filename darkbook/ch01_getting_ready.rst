:nosearch:

Your first CROM component
#########################

A component has a name in a CROM domain. Start with one called ``present``.
Its process stays alive until you press Ctrl-C. It has no application step.
First inspect its local registration, then give ROS 2 a way to discover it.

Build the workspace and package
===============================

Use a Linux machine with ROS 2 Rolling, Lyrical or Jazzy, ``rosdep`` and
``colcon``. Select your installed distribution in place of Rolling.

.. code-block:: console

   $ source /opt/ros/rolling/setup.bash
   $ mkdir -p ~/crom_ws/src
   $ cd ~/crom_ws/src
   $ git clone https://github.com/crom-robotics/CROM.git
   $ git clone https://github.com/crom-robotics/crom_examples.git
   $ ros2 pkg create crom_first --build-type ament_cmake --license Apache-2.0 --dependencies crom_cpp

For the C++ tab, save the program as ``src/crom_first/src/present.cpp`` under
the workspace. The generated manifest declares ``ament_cmake`` and
``crom_cpp``. Use this ``CMakeLists.txt`` in the package.

.. code-block:: cmake

   cmake_minimum_required(VERSION 3.16)
   project(crom_first LANGUAGES CXX)

   find_package(ament_cmake REQUIRED)
   find_package(crom_cpp REQUIRED)

   add_executable(present src/present.cpp)
   target_link_libraries(present PRIVATE crom::crom)
   install(TARGETS present DESTINATION lib/${PROJECT_NAME})
   ament_package()

Register and run the component
==============================

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      .. code-block:: cpp

         #include "crom/crom.hpp"

         int main(int argc, char ** argv)
         {
           crom::init(argc, argv);
           crom::Component present("present");
           crom::run(present);
         }

   .. tab-item:: Python
      :sync: python

      .. code-block:: python

         import crom

         crom.init()
         with crom.Component('present') as present:
             crom.run(present)

   .. tab-item:: Rust
      :sync: rust

      .. code-block:: rust

         fn main() -> Result<(), crom::Error> {
             crom::init();
             let present = crom::Component::new("present")?;
             crom::run(&[&present], vec![], vec![])?;
             Ok(())
         }

   .. tab-item:: Ada
      :sync: ada

      .. code-block:: ada

         with Crom;
         with Crom.Activities;

         procedure Present is
            Node : Crom.Component;
            Reports : Crom.Activities.Report_List (1 .. 0);
         begin
            Crom.Init;
            Node.Create ("present");
            Crom.Activities.Run (Node, Reports);
         end Present;

   .. tab-item:: TypeScript
      :sync: ts

      .. code-block:: typescript

         import { Component, init, run } from '@crom/node';

         async function main(): Promise<void> {
           init();
           const present = new Component('present');
           await run(present);
         }

         void main();

   .. tab-item:: C
      :sync: c

      .. code-block:: c

         #include <stdio.h>
         #include "crom/crom.h"

         int main(int argc, char **argv)
         {
           crom_component_t *present = NULL;
           crom_status_t status = crom_init(argc, (const char *const *)argv);
           if (status == CROM_OK) {
             status = crom_component_create("present", NULL, &present);
           }
           if (status == CROM_OK) {
             status = crom_run_components(&present, 1, NULL, 0, NULL, 0, NULL, 0);
           }
           if (status != CROM_OK) {
             fprintf(stderr, "%s\n", crom_last_error());
           }
           if (present != NULL) {
             crom_component_destroy(present);
           }
           return status == CROM_OK ? 0 : 1;
         }

Build and run from ``~/crom_ws``. Source the same workspace in each terminal.

.. code-block:: console

   $ rosdep install --from-paths src --ignore-src -y
   $ colcon build --symlink-install
   $ source install/setup.bash
   $ ros2 run crom_first present

From another terminal, run ``crom ps`` to find ``/present``. CROM can report
the component as soon as the process registers, even before it opens a port.
The runner can report an internal lifecycle cycle for a component that has
no application step.

.. _dark-ros2-graph-setup:

Discover the component from ROS 2
=================================

The ROS 2 gateway announces a CROM component when it has a topic, service
or action endpoint to advertise. Give ``present`` a standard endpoint with
no application-specific code. In the C++ program, add this line before
``crom::run(present)`` and rebuild:

.. code-block:: cpp

   present.start_in(crom::State::Inactive);

This starts the component inactive and exposes the standard ROS 2 lifecycle
services. The component still has no application step. The
:doc:`lifecycle chapter <ch06_life_cycle>` explains the services and the
equivalent options in each binding. You can now also find ``/present`` with
``crom node list``, which lists nodes with graph endpoints.

To join ROS 2, start its Zenoh router in a separate terminal. Use the same
``ROS_DOMAIN_ID`` in all terminals. Set ``RMW_IMPLEMENTATION`` in each terminal
that runs a ROS 2 node or CLI command.

.. code-block:: console

   $ ros2 run rmw_zenoh_cpp rmw_zenohd

Start ``present`` again. In another terminal, run ``ros2 node list`` to
find the node in the ROS 2 graph.

.. code-block:: console

   $ export RMW_IMPLEMENTATION=rmw_zenoh_cpp
   $ ros2 node list
   /present
   $ ros2 node info /present

The first component normally starts ``cromd`` automatically. The daemon
connects to the router and announces ``/present``; the node info shows its
lifecycle services. Stop ``present`` with Ctrl-C and repeat the node listing.

:ref:`Initialization <api-process>` · :ref:`Component and run <api-scheduling>` ·
:ref:`Run signatures <api-run>`

Going deeper into component lifetime and packages
=================================================

Choose where the run lives
--------------------------

The top-level ``run`` lists the components, activities and chains that share a
run. When a component has a declared schedule, C++ also offers ``node.run()``
and ``node.run(schedule)``, which return a single report. The latter is useful
when the caller chooses the schedule. The :ex:`run_timer_cpp` example takes
its maximum cycle count from the command line. The next chapter shows the
usual class with a schedule set by its constructor.

Rust passes components, activities and chains in separate lists. To run a
single component with an inline schedule and step, use ``Component::run``.
Ada provides both the generic ``Crom.Run_Alone`` and the managed
``Crom.Activities.Run``. In Python and TypeScript a component can also call its
own ``run``. C creates and destroys each handle explicitly. Compare the
:ref:`generated entry points <api-run>`.

Build a program in each binding
-------------------------------

- **C++** links ``crom::crom`` from ``find_package(crom_cpp REQUIRED)``, as above.
- **C** links ``crom::c`` from ``find_package(crom REQUIRED)``. Set the project
  language to ``C`` and save the C tab as ``present.c``.
- **Python** declares ``crom_py`` as an execution dependency and imports
  ``crom``. Run the file with ``python3`` from the sourced workspace.
- **Rust** declares ``crom`` and the Cargo build dependency. Add
  ``crom = "0.0.1"`` to ``Cargo.toml``. In CMake use ``find_package(crom REQUIRED)``
  and ``crom_cargo_args(CARGO_ARGS)``. Pass the resulting arguments to
  ``cargo build`` to use the installed crate sources and lockfile offline.
- **Ada** builds against the ``crom_ada`` GPR project from ``crom_ada``. Use GNAT and
  GPRbuild to compile ``present.adb`` in a project that imports that library.
- **TypeScript** imports from ``@crom/node``. Use Node and the CROM native
  library from the workspace. The examples build compiles ``.ts`` and arranges
  for the package and its native dependency to be found at runtime.

The :repo:`examples' build file <crom_examples/blob/main/CMakeLists.txt>` has
complete Cargo, GPRbuild and Node targets and installation rules.
:ref:`Generated API indexes for all bindings <api-native-references>`.

Which process can see the component
-----------------------------------

Components of one user and domain exchange data through local shared memory.
The default directory is ``/dev/shm/crom-<uid>-<domain>``. Use ``ROS_DOMAIN_ID``
for the domain and ``CROM_SHM_DIR`` when a test needs its own directory.

``cromd`` bridges the graph and handles discovery outside that local exchange.
Its default Zenoh endpoint is ``tcp/localhost:7447``. Set ``CROM_ZENOH_ROUTER``
to use another router. For service-managed deployments, ``CROM_AUTOSTART=0``
lets the supervisor own the daemon. If only ``crom ps`` can find ``/present``,
check that the component declares a graph endpoint. If ``crom node list``
finds it but the ROS 2 CLI does not, check the router, domain and ROS 2 RMW.

Next, give the component its :doc:`first scheduled step <ch03_cycles>`.
