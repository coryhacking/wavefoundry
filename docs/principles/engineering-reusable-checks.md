# Keep a check another maintainer can run

Owner: Engineering
Status: active
Last verified: 2026-12-01

If another maintainer must repeat a consequential observation, keep the smallest input, invocation and expected observable result that distinguish the defect from a valid case. Use the existing test or evidence location. Include prerequisites, scope and any unavailable dependency.

Have a second reader rerun it without your conversation. Check that the expected defect actually changes the verdict. For a one-time observation, a command and result in the current progress record can be sufficient. Creating a shared tool is a separate design choice. [Choose a test boundary](../../.wavefoundry/framework/seeds/209-agent-harness-core.prompt.md#choose-a-test-boundary)
