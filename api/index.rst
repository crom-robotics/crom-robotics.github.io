API
###

Use the :doc:`reference` to look up an operation and compare its signatures across
languages. Each language guide also links to its generated symbol reference.

CROM has the same model in every language: a component, inputs and outputs, a step run by a
schedule, activities, services, actions, parameters, transforms, a life cycle. Each language
says it in its own way, and a program in one talks to programs in the others and to ROS 2
nodes. Everything is implemented once, in the Rust core. Underneath the other languages is
a **C interface**, the stable boundary of the core, which is also where a new language
starts.

The languages differ in a few things:

.. list-table::
   :header-rows: 1
   :widths: 34 13 13 13 13 14

   * -
     - Rust
     - C++
     - Python
     - Ada
     - TypeScript
   * - Topics, cycles, activities, the life cycle and groups
     - yes
     - yes
     - yes
     - yes
     - yes
   * - Services, actions, parameters, TF
     - yes
     - yes
     - yes
     - yes
     - yes
   * - A component that says how it runs (``step()`` and ``schedule``), or activities
     - yes
     - yes
     - yes
     - yes
     - yes
   * - Values accepted whole, refusals and losses counted (``refused()``, ``lost()``)
     - yes
     - yes
     - yes
     - yes
     - yes
   * - Real-time scheduling
     - yes
     - yes
     - no
     - yes
     - no
   * - Several components in a fixed order (``Sequence``)
     - yes
     - yes
     - yes
     - yes
     - no
   * - Large state shared between activities with a lock (``Guarded``)
     - yes
     - yes
     - no
     - yes
     - no
   * - Large messages read in place (``view()``)
     - yes
     - yes
     - yes
     - no
     - no

Python and TypeScript keep their schedules and their deadlines are watched, but they are
never real time. TypeScript runs every step in the one thread of Node. Ada and TypeScript
are optional: they are built where their tools are installed.

C++ and Python are also the languages of ``rclcpp`` and ``rclpy``: an ordinary ROS 2
program in them can run some of its code as CROM activities, without making a component
(:doc:`../ros2/index`).

.. grid:: 1 1 2 3
   :gutter: 2

   .. grid-item-card:: :octicon:`code` Rust
      :link: rust
      :link-type: doc

      The ``crom`` crate. The core is written in Rust.

   .. grid-item-card:: :octicon:`code` C++
      :link: cpp
      :link-type: doc

      ``crom_cpp``: C++17 headers, generated message types, and conversions to and from
      the types of ROS 2 for programs that use ``rclcpp`` too.

   .. grid-item-card:: :octicon:`code` Python
      :link: python
      :link-type: doc

      ``crom_py``: pure Python on the C interface. No generation step for messages.

   .. grid-item-card:: :octicon:`code` Ada
      :link: ada
      :link-type: doc

      ``crom_ada``: packages and generated message types, with real time.

   .. grid-item-card:: :octicon:`code` TypeScript
      :link: typescript
      :link-type: doc

      ``crom_ts``: components for Node, with the static types of their messages, and the
      types of what the ``crom`` command answers as JSON.

   .. grid-item-card:: :octicon:`plug` C — a new language
      :link: c
      :link-type: doc

      ``crom.h``: what every binding is built on.

   .. grid-item-card:: :octicon:`terminal` The crom command
      :link: cli
      :link-type: doc

      Every command and option: looking at a system, checking it, its modes, the black
      box, deploying.

   .. grid-item-card:: :octicon:`browser` Crom Manager
      :link: manager
      :link-type: doc

      The console in a browser: its commands, what each view shows, who can open it, and
      its HTTP API.

   .. grid-item-card:: :octicon:`checklist` Every feature
      :link: features
      :link-type: doc

      What CROM does and how it behaves, one feature after another: components and
      topics, cycles, activities, the life cycle, modes, safety, real time, the tools.

   .. grid-item-card:: :octicon:`database` Memory of a topic
      :link: memory
      :link-type: doc

      How much shared memory each topic takes, how it grows, and how to fix it for real
      time.

.. toctree::
   :hidden:

   reference
   rust
   cpp
   python
   ada
   typescript
   c
   cli
   manager
   features
   memory
