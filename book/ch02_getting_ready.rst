Add CROM to your ROS 2 package
##############################

Use the workspace from :doc:`../getting_started/index`. Add CROM to the
package that owns your node.

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      Add ``crom_cpp`` to ``package.xml``, and ``crom_ros2``, which joins CROM
      and ``rclcpp`` in one program. The first talker in the next chapter also
      uses the standard ROS 2 packages ``rclcpp`` and ``example_interfaces``.

      .. code-block:: xml

         <depend>rclcpp</depend>
         <depend>example_interfaces</depend>
         <depend>crom_cpp</depend>
         <depend>crom_ros2</depend>

      In ``CMakeLists.txt``, link the existing executable with
      ``crom_ros2::crom_ros2``, which brings ``crom::crom`` and ``rclcpp``.
      The talker uses the following target.

      .. code-block:: cmake

         find_package(rclcpp REQUIRED)
         find_package(example_interfaces REQUIRED)
         find_package(crom_cpp REQUIRED)
         find_package(crom_ros2 REQUIRED)

         add_executable(talker src/talker.cpp)
         target_link_libraries(talker
           crom_ros2::crom_ros2 ${example_interfaces_TARGETS})
         install(TARGETS talker DESTINATION lib/${PROJECT_NAME})

      Include ``crom_ros2/rclcpp.hpp`` in a node that uses CROM (it includes
      ``crom/crom.hpp`` and ``rclcpp/rclcpp.hpp``); a program without ROS 2
      includes ``crom/crom.hpp``.

   .. tab-item:: Python
      :sync: python

      Add ``crom_py`` to the node's runtime dependencies in ``package.xml``.

      .. code-block:: xml

         <exec_depend>rclpy</exec_depend>
         <exec_depend>crom_py</exec_depend>
         <exec_depend>crom_ros2</exec_depend>

      Use ``import crom`` in the node, and ``from crom_ros2 import rclpy as
      crom_rclpy`` to start and run it with CROM.

   .. tab-item:: Rust
      :sync: rust

      Declare the CROM and Cargo dependencies in ``package.xml``.

      .. code-block:: xml

         <build_depend>cargo</build_depend>
         <depend>crom</depend>

      In ``Cargo.toml``, add the CROM crate.

      .. code-block:: toml

         [dependencies]
         crom = "0.0.1"

      Have CMake locate the installed CROM sources and pass the resulting
      arguments to Cargo to build offline.

      .. code-block:: cmake

         find_package(crom REQUIRED)
         crom_cargo_args(CARGO_ARGS)

      See the :repo:`examples' CMakeLists.txt <crom_examples/blob/main/CMakeLists.txt>`
      for the Cargo build and install targets.
