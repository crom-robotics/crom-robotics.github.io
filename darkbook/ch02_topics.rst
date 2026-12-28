:nosearch:

Publish to a topic
##################

Keep the structure of the heartbeat. In the constructor, open an output
named ``/chatter`` and give the component a 1 Hz schedule. In each step,
write an ``example_interfaces/msg/String``. CROM and ROS 2 identify that
message by the same ROS interface. The API supplies its representation in
each language.

The talker
==========

The class owns the output. ``set`` publishes the whole message. The C++
package needs the additional dependency ``crom_example_interfaces`` and its
CMake target ``crom::example_interfaces``.

.. code-block:: cpp

   #include "crom/crom.hpp"
   #include "crom/example_interfaces/msg/string.hpp"

   using crom::example_interfaces::msg::String;

   class Talker : public crom::Component
   {
   public:
     Talker() : crom::Component("talker")
     {
       chatter_ = connect_out<String>("/chatter");
       schedule(crom::hz(1.0).outputs(chatter_));
     }

   private:
     void step(crom::Cycle &) override
     {
       String message;
       message.data = "Hello from CROM";
       chatter_.set(message);
     }

     crom::Out<String> chatter_;
   };

   int main(int argc, char ** argv)
   {
     crom::init(argc, argv);
     Talker talker;
     crom::run(talker);
   }

The other bindings use the same topic and type. These are the complete
talkers shipped with the examples package.

.. example:: talker
   :languages: rust python ada ts

Run the packaged C++ talker and inspect it from another terminal. Use
``talker`` for Rust and the ``_py``, ``_ada`` or ``_ts`` suffix for the other
bindings.

.. code-block:: console

   $ ros2 run crom_examples talker_cpp

.. code-block:: console

   $ crom topic list
   $ crom topic info /chatter
   $ crom top

With the :doc:`ROS 2 graph connected <ch01_getting_ready>`, ordinary ROS 2
tools can see the same topic and read its messages.

.. code-block:: console

   $ ros2 topic list -t
   $ ros2 topic info /chatter
   $ ros2 topic echo /chatter --once

:ref:`Output and set <api-topics>` · :ref:`Message types and conversions <api-messages>`

Going deeper into message types and publication
===============================================

Use a ROS 2 interface in CROM
-----------------------------

The examples below use ``example_interfaces/msg/String``. Start with the
library dependencies in :doc:`ch01_getting_ready` and add the interface
dependencies for your binding.

.. tab-set::
   :sync-group: language

   .. tab-item:: C++
      :sync: cpp

      Add ``<depend>crom_example_interfaces</depend>`` to ``package.xml``.
      This package exports the CROM headers and CMake target for the interface.

      .. code-block:: cmake

         find_package(crom_example_interfaces REQUIRED)
         target_link_libraries(present crom::example_interfaces)

      This gives you ``crom::example_interfaces::msg::String``. For types from
      ``geometry_msgs``, use ``crom_geometry_msgs`` and ``crom::geometry_msgs``.
      A node that also uses the ROS 2 representation links its ROS 2 interface
      target and includes the :ref:`conversion header <dark-ros2-message-conversions>`
      where values cross between the two APIs.

   .. tab-item:: Python
      :sync: python

      Add ``<exec_depend>example_interfaces</exec_depend>`` to ``package.xml``.
      CROM constructs the message class from the installed ROS 2 definition on
      the first lookup.

      .. code-block:: python

         import crom

         String = crom.message('example_interfaces/msg/String')
         greeting = String()
         greeting.data = 'Hello World'

      ``String`` here is the CROM class. When passing values to or from a ROS 2
      node in the same process, copy the fields between the two classes.

   .. tab-item:: Rust
      :sync: rust

      Add ``<depend>crom_example_interfaces</depend>`` to ``package.xml`` and
      locate the package before collecting the Cargo arguments.

      .. code-block:: cmake

         find_package(crom REQUIRED)
         find_package(crom_example_interfaces REQUIRED)
         crom_cargo_args(CARGO_ARGS)

      In ``Cargo.toml``, add the generated crate under the name you import in
      your program.

      .. code-block:: toml

         [dependencies]
         crom = "0.0.1"
         example_interfaces = { package = "crom_example_interfaces", version = "0.0.1" }

      .. code-block:: rust

         use example_interfaces::msg::String;

         let greeting = String { data: "Hello World".into() };

:ref:`Message types and conversions in the API reference <api-messages>`

.. _dark-ros2-message-conversions:

Convert between CROM and ROS 2 values in C++
--------------------------------------------

The conversion header includes both representations. Here ``message`` is a
``crom::geometry_msgs::msg::TwistStamped``.

.. code-block:: cpp

   #include "crom/ros/geometry_msgs/msg/twist_stamped.hpp"

   geometry_msgs::msg::TwistStamped ros = crom::to_ros(message);
   auto copy = crom::from_ros(ros);

.. _dark-generate-interfaces:

Generate bindings for your own interfaces
-----------------------------------------

Declare ``crom_idl`` as a dependency in ``package.xml``. Add
``crom_interface_package`` to the interface package's ``CMakeLists.txt``
alongside the existing ROS interface generation.

.. code-block:: cmake

   find_package(crom_idl REQUIRED)
   crom_interface_package(${PROJECT_NAME} DEPENDS std_msgs geometry_msgs)

List under ``DEPENDS`` the packages whose types appear in your interfaces.
This example also declares ``crom_std_msgs`` and ``crom_geometry_msgs`` in
``package.xml``. The build generates the CROM C++ headers and Rust crate from
the same ``.msg``, ``.srv`` and ``.action`` definitions.

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom generate cpp`, `crom generate rust`, `crom generate ada`, `crom generate ts`

.. _dark-topic-storage:

Storage, locality and integrity
-------------------------------

A local CROM writer encodes into its own shared-memory slots. The readers
access them read-only. Configure output capacity when you know the maximum
encoded size. Fixed capacity makes a large sample fail rather than grow the
buffer. A failed write leaves the previous publication available. The
:ex:`ros2_camera` example declares storage for image messages, and
:ex:`rt_memory` shows the handling of longer values.

.. list-table::
   :header-rows: 1

   * - Output option
     - When to use it
   * - ``capacity`` and ``fixed``
     - Reserve encoded storage for a known bound. Set both where a real-time
       path has to avoid resizing.
   * - ``history``
     - Retain up to the configured count for clients that read each event.
       The :doc:`subscriber chapter <subscribing>` explains how they drain it.
   * - ``local``
     - Keep this endpoint on its machine. CROM and ROS 2 interoperability is
       available for endpoints exposed to the transport.
   * - ``valid_for``
     - Give a publication an expiry for CROM readers on this machine.
       Use an input freshness contract for the reader's own age requirement.
   * - ``integrity``
     - Add the integrity check verified by CROM readers of the topic.
       See the conditions in :doc:`../critical/guarantees`.
   * - ``max_readers`` and ``wait_free_readers``
     - Size reader capacity and the configured number of readers covered by
       the wait-free path. Consult the binding's defaults before changing them.

Publish encoded bytes from C
-----------------------------

The :download:`C talker <examples/talker.c>` publishes the same ROS type.
Its constant sample contains the little-endian CDR header, the string length
including the terminator, and the characters. ``crom_out_set`` publishes the
encoded sample. Use the generated types in the other bindings for variable
messages and complex interfaces.

.. literalinclude:: examples/talker.c
   :language: c

To build it in ``crom_first``, use ``LANGUAGES C``, ``find_package(crom REQUIRED)``
and ``target_link_libraries(present PRIVATE crom::c)``. Point ``add_executable`` at
the C file instead of the C++ file. Keep the ROS interface package available so
the runtime can resolve ``example_interfaces/msg/String``.

:ref:`Generated C declarations <api-native-references>`.

ROS 2 QoS and remote readers
----------------------------

``cromd`` bridges between local memory and the Zenoh graph. Reliability,
durability and depth are transport settings. CROM's local validity and
integrity checks have their own scope. From a DDS-only node, use the
``crom_dds_bridge`` for topics. :doc:`ch14_ros2` describes the paths and
visibility rules.

Next, :doc:`read the topic <subscribing>` from a component that wakes when
a new sample arrives.
