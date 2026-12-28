# Command index

Choose a command to find its examples and options in the chapter that explains what it does.
Run `crom help` for the installed list and `crom <command> --help` for the syntax supported
by that version.

| I want to… | Commands and examples |
|---|---|
| Inspect a domain, record traces or test reactions | [ps, top, usage, graph, why, trace, fault, audit, blackbox](ch08_watching.rst#monitoring-command-options) |
| Inspect or rewire a topic or the ROS 2 graph | [node list, topic list, topic info, topic echo, topic hz, remap, daemon](topics.rst#topic-graph-and-remapping-command-options) |
| Inspect frames | [tf](transforms.rst#crom-tf) |
| List endpoints | [service list, action list](ch13_without_callbacks.rst#crom-service-list-crom-action-list) |
| Inspect or change a parameter | [param](parameters.rst#crom-param) |
| Record a run or choose its time source | [bag, clock](ch10_time.rst#clock-and-recording-command-options) |
| Drive component transitions | [lifecycle](ch09_life_cycle.rst#crom-lifecycle) |
| Set the execution order | [schedule](ch12_sequences.rst#crom-schedule) |
| Check or seal a system | [check, seal](ch14_system.rst#checking-and-sealing-command-options) |
| Select a mode or configure restarts | [mode, restart](modes.rst#mode-and-restart-configuration) |
| Deploy and manage a release | [deploy, doctor, sbom, shell, run, env](deploying.rst#deployment-command-options) |
| Secure the network and inspect credentials | [security](security.rst#book-security-commands) |
| Open the browser console | [manager](manager.rst#crom-manager) |
| Generate bindings for ROS interfaces | [generate cpp, generate rust, generate ada, generate ts](topics.rst#crom-generate-cpp-crom-generate-rust-crom-generate-ada-crom-generate-ts) |

## Shared command conventions

```{include} ../_external/CROM/docs/cli.md
:start-after: "## Commands of your own, and JSON for programs"
:end-before: "## Two kinds of information"
```

Source the workspace setup to load shell completion for bash or zsh. For fish,
run `crom completion fish | source`.

## Environment variables

```{include} ../_external/CROM/docs/cli.md
:start-after: "## Environment variables"
```
