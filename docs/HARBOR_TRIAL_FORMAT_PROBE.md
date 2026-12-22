# Harbor synthetic single-trial result/lock probe

Terminal-Bench's [pinned repository](https://github.com/harbor-framework/terminal-bench/tree/3bfa2d17161485ac92f5c40abc1a585e2b8460a7)
uses Harbor and a [dataset manifest](https://github.com/harbor-framework/terminal-bench/blob/3bfa2d17161485ac92f5c40abc1a585e2b8460a7/tasks/dataset.toml)
with per-package content digests. A benchmark dataset revision is distinct from
the Harbor evaluation framework, task package digest, and agent/model revision.

At Harbor pin `b5c037049787823c6cd68e804bc84197916e56a7`, the reviewed
[trial result](https://github.com/harbor-framework/harbor/blob/b5c037049787823c6cd68e804bc84197916e56a7/src/harbor/models/trial/result.py)
and [trial lock](https://github.com/harbor-framework/harbor/blob/b5c037049787823c6cd68e804bc84197916e56a7/src/harbor/models/job/lock.py)
declare separately versioned formats. The legacy task checksum and modern
task-lock digest are distinct; they must not be substituted for one another.
Trial result reward validity depends on rewards and exception policy; job
statistics separately track errors and aggregate attempts.

The dependency-free `harness.harbor_trial.import_synthetic_trial` accepts
authored synthetic package-task result version 1 and trial-lock version 2.
The task package identity/ref must agree across result, config and lock.
The agent/model identity and verifier environment mode also must agree in the
selected declaration fields. The result must have a declared valid nonempty
reward, finished timestamp and no exception. Regrades, install-only,
multi-step, disabled-verifier and user-agent trials are outside this scope.
Other configuration is not validated as an executable Harbor manifest.

Rewards use `reward.` names; usage uses `usage.` names so they cannot
collide. Input tokens include cached tokens; unknown token counts or cost
remain missing, never zero. Negative cost and inconsistent cached/input
counts are refused. The source bytes of result and lock are separately
hashed. No task files, model outputs, environment config, credentials,
trajectories, or arbitrary metadata are copied to the result store.

These declarations are not authentication of task package content, agent
execution, grader validity, model identity or actual token/cost accounting.
The format probe does not execute Harbor or Terminal-Bench, retrieve packages,
launch containers or use a paid provider. It does not admit real Terminal-Bench
scores or qualify comparisons. The synthetic source has Harbor provenance,
not Terminal-Bench dataset provenance.
