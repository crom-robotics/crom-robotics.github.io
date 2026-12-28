Enable security for a deployment
--------------------------------

Add ``security: on`` at the top level of ``crom.system.yaml`` and keep a Zenoh
router process in the deployment. On installation, ``crom deploy`` issues or
reuses a certificate for each target machine using the deployment authority. It
stages the target credentials and the authority's public certificate, and
configures the router, ROS 2 nodes and ``cromd`` started by the release.
Application code stays the same. The authority's private key stays on the
machine that issues the certificates.

On the computer you use to deploy the robot, run ``crom security enable`` in
the authority directory before deploying. This enrolls that computer with
the same authority and lets Deploy include it when it generates access
rules. After deployment, use:

.. code-block:: console

   $ crom shell robot
   $ ros2 node list

Replace ``robot`` with the deployed machine name. ``crom shell`` selects its
ROS domain, TLS router and session credentials. Set up separate credentials
for each machine you trust to join. Running ``enable`` with an empty
directory creates a separate authority, so reuse the deployment authority
for machines that belong to this network.

.. security-access

Who may do what
---------------

Mutual TLS encrypts the connection and verifies the peer's certificate.
The ``access:`` policy sets what an authenticated machine may publish,
subscribe to, call, serve, rewire or control. For example, add this to
the system description to give a monitoring computer read-only access:

.. code-block:: yaml

   security: on
   access:
     observer-laptop:
       role: viewer

Use the certificate name shown by ``crom security`` on that computer.
Certificates issued by deployment use the machine name from the system
file. The ``viewer`` role can subscribe and use inspection services.
Machines known to Deploy and omitted from ``access:`` have operator
permissions. List each machine you want to restrict, and redeploy the
policy when you add a member. Add explicit topic or service
rules to narrow a role further, such as ``subscribe: [/odom]`` under the
viewer entry. Use ``crom deploy --dry-run`` to review
``security/access.txt`` and ``security/access.json5`` before deploying.

``crom graph`` can show an endpoint whose traffic a rule blocks. Use
``crom why <topic>`` to see the policy diagnosis and ``crom audit`` to
inspect reported changes.

.. security-commands

Check and change the configuration
----------------------------------

.. list-table::
   :header-rows: 1

   * - Command
     - What it does
   * - ``crom security``
     - Reports the configured state, certificate names and expiry, this
       shell's session configuration, and whether ``cromd`` reaches the router.
   * - ``crom security enable``
     - Prepares the credentials and writes the router and session
       configurations. ``CROM_SECURITY_DIR`` selects their directory,
       normally ``~/.config/crom/security`` or
       ``$XDG_CONFIG_HOME/crom/security`` when XDG is configured.
   * - ``crom security disable``
     - Clears the default secure setting for future daemon starts and
       keeps the credentials. The router and clients continue using the
       configuration they were launched with until you restart them.

Check ``ZENOH_SESSION_CONFIG_URI`` first if a process joins a different
network than expected. A value set in its environment takes precedence
over CROM's automatically selected session file. For a manually started
daemon, ``crom daemon restart`` applies a changed setting. For a deployed
system, manage the service configuration through the release.

Trust boundaries
----------------

- CROM's generated Zenoh configuration checks the peer's certificate against
  the nominated authority. That authority defines membership, and access
  rules use the name in the machine certificate. Protect ``ca.key``, which
  signs both machine certificates and releases, and protect each machine's
  private key. The current release has no built-in certificate revocation
  or authority rotation.
- The network security described here applies to the Zenoh transport. On
  one machine, the operating system protects the private shared-memory
  directory by user account. Run untrusted code under a separate user or
  on a separate machine.
- Signed releases and sealed execution contracts cover different
  boundaries. The :doc:`threat model <../critical/threat-model>` explains
  the guarantees and limits of each mechanism.

See the
`ROS 2 Zenoh security tools <https://github.com/ros2/rmw_zenoh/blob/rolling/zenoh_security_tools/README.md>`__
and the `Zenoh TLS manual <https://zenoh.io/docs/manual/tls/>`__ for the
underlying transport configuration.
