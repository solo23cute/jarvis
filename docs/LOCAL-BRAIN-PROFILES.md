# Creative Brain — independent brain with shared-engine agent workflow

Creative Brain is an independently selectable brain inside Jarvis. It has its
own identity, personality profile, symbolic planning layer, and learning-memory
partition. For full language understanding and autonomous tool-assisted work,
it reuses the reasoning engine already configured for Jarvis. It does not
install or download a separate public model, inference runtime, API key, or
server.

## Jules-style software workflow

Creative Brain and every existing Jarvis persona use the same original
repository-agent workflow:

- Inspect the real repository, instructions, current changes, and tests.
- Define acceptance criteria and make a dependency-aware plan.
- Implement scoped changes across files using available Jarvis tools.
- Run tests/builds, diagnose failures, make corrections, and rerun checks.
- Review the final diff and report evidence, limitations, and blockers.
- Prepare reviewable branch/commit/PR changes when the available tools support it.
- Ask before destructive actions, publishing, releases, external messages,
  account changes, or merging.

This workflow does not replace or homogenize persona identities. Jarvis,
Lilbear, Ultron, Friday, Edith, Vision, Karen, Oracle, Gecko, Veronica, Forge,
Heimdall, Agata, and file-defined personas keep their own character prompts,
voice, memory scope, focus, and settings. The shared workflow only standardizes
how they approach engineering tasks. Existing safety and approval rules remain
in force.

## Local symbolic cognition

When the shared Jarvis reasoning engine is offline, Creative Brain retains a
transparent symbolic fallback. It can classify common task intents, extract
explicit constraints, decompose a request into repeatable steps, and retrieve
relevant lessons from local learning memory.

The fallback is not a trained neural language model and cannot independently
provide broad learned knowledge, fluent open-ended generation, code synthesis,
or autonomous tool use. Complex repository work requires the shared configured
engine and the corresponding Jarvis tools to be available. The system must
report that limitation rather than pretend a task was completed.

## Privacy and operation

- No separate model file, public model download, or separate runtime is needed.
- Creative Brain uses the Jarvis engine already configured on the installation.
- Local symbolic reasoning and learning-memory retrieval run in-process.
- Creative Brain's learning-memory scope remains distinct from Jarvis and
  Lilbear, while shared memory is used only according to existing settings.
- The common agent loop is used by PC and phone conversations.
- Tool availability depends on the installed Jarvis build and its permissions;
  no tool action is claimed successful without a confirming result.
