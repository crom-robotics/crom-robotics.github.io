API
###

CROM has the same model in every language: a component, inputs and outputs, a step run by a
schedule, services, actions, parameters, transforms, a life cycle. Each language says it in
its own way. Underneath all of them is a **C interface**, the stable boundary of the core,
which is also where a new language starts.

.. grid:: 1 1 2 3
   :gutter: 2

   .. grid-item-card:: :octicon:`code` Rust
      :link: rust
      :link-type: doc

      The core is written in Rust: the ``crom`` crate.

   .. grid-item-card:: :octicon:`code` C++
      :link: cpp
      :link-type: doc

      ``crom_cpp``: C++17 headers, generated message types.

   .. grid-item-card:: :octicon:`code` Python
      :link: python
      :link-type: doc

      ``crom_py``: pure Python on the C interface.

   .. grid-item-card:: :octicon:`code` Ada
      :link: ada
      :link-type: doc

      ``crom_ada``: packages and generated message types.

   .. grid-item-card:: :octicon:`code` TypeScript
      :link: typescript
      :link-type: doc

      ``crom_ts``: components for Node, with the static types of their messages.

   .. grid-item-card:: :octicon:`plug` C — a new language
      :link: c
      :link-type: doc

      ``crom.h``: what every binding is built on.

   .. grid-item-card:: :octicon:`terminal` The crom command
      :link: cli
      :link-type: doc

      Every command and option.

.. toctree::
   :hidden:

   rust
   cpp
   python
   ada
   typescript
   c
   cli
