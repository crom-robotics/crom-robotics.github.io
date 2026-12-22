Developers
##########

For those who want to know how CROM works inside, and for those who want to make it better.

.. grid:: 1 1 3 3
   :gutter: 2

   .. grid-item-card:: :octicon:`stack` Design
      :link: design
      :link-type: doc

      The pieces of CROM and how they fit: the repository, the crates, the store, the
      cycles and activities, the daemon, the clock, and what ``crom check`` is built on.

   .. grid-item-card:: :octicon:`git-pull-request` Contributing
      :link: contributing
      :link-type: doc

      Building and testing with colcon, cargo or Pixi, the scripts, what the CI checks and
      the rules of the code.

   .. grid-item-card:: :octicon:`plug` A new language
      :link: new_language
      :link-type: doc

      How C++, Python, Ada and TypeScript are built on the C interface, and how to add
      one more.

   .. grid-item-card:: :octicon:`terminal` Commands of your own
      :link: extending
      :link-type: doc

      ``crom-<name>``: a command of yours, on the public API of the core, tested the way
      CROM tests its own.

   .. grid-item-card:: :octicon:`versions` Formats and versions
      :link: formats
      :link-type: doc

      What CROM writes, the version of each format, and what happens when versions meet.

.. toctree::
   :hidden:

   design
   contributing
   new_language
   extending
   formats
