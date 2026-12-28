:nosearch:

Subscribe and wake on new data
##############################

The talker publishes at 1 Hz. The listener declares an input on the same
topic and runs when new data arrives. This lets the listener process
messages without polling at a second, independently chosen rate.

The listener
============

.. code-block:: cpp

   #include "crom/crom.hpp"
   #include "crom/example_interfaces/msg/string.hpp"

   using crom::example_interfaces::msg::String;

   class Listener : public crom::Component
   {
   public:
     Listener() : crom::Component("listener")
     {
       chatter_ = connect_in<String>("/chatter");
       schedule(crom::on_new_data(chatter_));
     }

   private:
     void step(crom::Cycle &) override
     {
       if (const auto * message = chatter_.get()) {
         info("%s", message->data.c_str());
       }
     }

     crom::In<String> chatter_;
   };

   int main(int argc, char ** argv)
   {
     crom::init(argc, argv);
     Listener listener;
     crom::run(listener);
   }

``get()`` reads the latest sample. If several messages arrive before the
next step, ``drain()`` calls your function once for each unread sample
still in the publisher's history, oldest first. The function receives the
message and its metadata. This version only needs the message, so it leaves
the second argument unnamed. Replace ``step`` with:

.. code-block:: cpp

   void step(crom::Cycle &) override
   {
     chatter_.drain([this](const String & message, const crom::SampleInfo &) {
       info("%s", message.data.c_str());
     });
   }

The other language examples use the same topic and message type.

.. example:: listener
   :languages: rust python ada ts

Run these in separate terminals. ``crom graph`` shows the two CROM
components joined by ``/chatter``.

.. code-block:: console

   $ ros2 run crom_examples talker_cpp
   $ ros2 run crom_examples listener_cpp
   $ crom graph

Exchange messages in both directions with ROS 2
===============================================

Start the router and set the domain and RMW as in :doc:`ch01_getting_ready`.
Keep the CROM listener running, stop the CROM talker in its terminal and
start the ROS 2 talker there. The CROM listener prints the ROS 2 greetings.

.. code-block:: console

   $ ros2 run demo_nodes_cpp talker

Now stop that ROS 2 talker and the CROM listener. Start a CROM talker and
a ROS 2 listener in separate terminals. The ROS 2 listener prints the CROM
greetings. ``ros2 topic info /chatter -v`` shows the endpoints.

.. code-block:: console

   $ ros2 run crom_examples talker_cpp
   $ ros2 run demo_nodes_cpp listener

:ref:`Input and read operations <api-topics>` · :ref:`Activity and Schedule <api-scheduling>`

Going deeper into reading and triggers
======================================

Choose how to consume data
--------------------------

.. list-table::
   :header-rows: 1

   * - Read
     - What the step gets
   * - ``get()``
     - The latest available sample. Before the first sample, handle the empty result.
   * - ``drain(handler)``
     - Each retained unread sample, in order within a writer. The handler
       receives the sample and metadata. CROM merges writers by publication time.
   * - ``view()``
     - A borrowed representation where supported. Use it for large arrays or
       byte fields. Check lifetimes before retaining it past the next read.
   * - ``updated()`` and ``info()``
     - Whether a newer sample is available, and metadata for the last accepted
       sample such as sequence, timestamp and writer.
   * - ``wait(timeout)``
     - Wait for new data in a loop you own. A scheduled step uses triggers for
       wake-ups and leaves blocking operations outside the step.

``get`` serves a controller that needs current state. ``drain`` is useful when
every retained event matters or several publishers feed a topic such as
``/tf``. A history is bounded. An unread event can be overwritten and the
next sample exposes the gap in ``SampleInfo.lost``. Use the loss counter to
size the history under load. A publisher that defaults to latest-value
storage provides at most its most recent unread sample.

If a sample cannot be decoded, CROM refuses it and keeps the previous
accepted value and its original expiry. Declare intentional multiple writers
when you :doc:`check the system <systems>`. Use :ex:`run_own_loop` to compare an
application-driven listener to the scheduled example.

Measure the age of each received sample
---------------------------------------

Replace the listener's step with this version to print the age of every
sample it takes. ``SampleInfo::stamp`` is the source timestamp on the
domain clock. Subtract it from the time at which the callback handles
the sample to get a ``crom::Duration``.

.. code-block:: cpp

   void step(crom::Cycle &) override
   {
     chatter_.drain([this](const String & message, const crom::SampleInfo & sample) {
       const auto age = now() - sample.stamp;
       info("%s (age %.3f ms)", message.data.c_str(), age.milliseconds());
     });
   }

The observed age includes time spent waiting for the listener to process
the sample. Compare timestamps in the same clock epoch. For enforcing an
age limit or handling a change of epoch, see the next section and
:doc:`ch11_time`.

.. _dark-topic-freshness:

Sample inputs once per cycle
----------------------------

A declared input is sampled when the cycle starts. The step can read that
sample more than once even as the publisher updates in another thread.
With multiple inputs, each has its own sample and timestamp. Use age limits
when the controller requires recent data.

A declared ``max_age`` holds the step when its input is missing, too old or
expired. The run counts held cycles, and ``on_stale`` can react to repeated
holds. Use ``get_fresh(age)`` when the step needs to run anyway and decide
how to handle an unusable input, for example to request braking when fresh
commands stop. The domain clock decides age. See
:doc:`ch11_time` for changes of clock epoch.

:ref:`Freshness signatures <api-fresh-read>`

.. _dark-triggers:

Release work on data and explicit triggers
------------------------------------------

.. list-table::
   :header-rows: 1

   * - Source
     - What it does
   * - Saved input
     - ``on_new_data(input)`` releases a step when the input it reads has
       new data. Several inputs can wake the same activity.
   * - Observed input or topic name
     - A step can wake on another activity's input or on a topic without
       taking a reader from it. Check the generated signatures for the
       specific binding.
   * - Period plus data
     - A periodic step can also run on an arrival. Its periodic release
       timeline stays fixed. Use a minimum separation when analysing a
       data-triggered task.
   * - Explicit trigger
     - A producer declares the trigger it can raise and a consumer declares
       the trigger it waits for. Use this when the producer must decide that
       work is ready, for example after it completes a plan.
   * - A chain trigger
     - Release the chain on data, or enable a later stage when an earlier
       stage raises a trigger in the same cycle.

:ex:`run_trigger_between` shows a hand-off between activities.
:ex:`chain_triggers` shows conditional stages in a chain. A trigger requests
execution. Use a topic or :doc:`local exchange <sharing>` to carry data.
See :ref:`Trigger and sharing APIs <api-sharing>` and
:ref:`Schedule options <api-scheduling>`.

Read encoded samples from C
----------------------------

The :download:`C listener <examples/listener.c>` declares its input port and
sets ``CROM_RUN_ON_NEW_DATA`` and ``CROM_RUN_WITHOUT_CLOCK`` in the schedule.
It takes the sample once per release and checks
the little-endian CDR string used by the :doc:`C talker <ch02_topics>`. The
pointer returned by ``crom_in_take`` belongs to the input. Finish reading it
before using the input again. ``crom_in_settle`` explicitly refuses a sample
if the decoder cannot read it.

.. literalinclude:: examples/listener.c
   :language: c

.. crom-section:: /_external/CROM/docs/cli.md
   :from-section: ## `crom remap`

A listening input follows its remapping between cycles. The CLI can show
what writers and readers see before and after the change.
