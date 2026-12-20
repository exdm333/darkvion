# Development rules

## Graphify
- Use Graphify first for codebase exploration when available.
- Prefer targeted symbol and dependency queries over full-file reads.
- Check callers, dependencies and change impact before editing.
- Verify indexed results against the current working tree.
- Avoid redundant queries and unnecessary context loading.

## Ponytail
- Apply Ponytail principles to implementation and refactoring.
- Prefer the simplest solution that satisfies requirements.
- Avoid overengineering and premature abstractions.
- Do not introduce unnecessary dependencies.
- Preserve existing behavior and security checks.

## Token efficiency
- Read only files relevant to the task.
- Avoid repeated file reads.
- Make minimal, targeted changes.
- Run relevant tests before broader verification.
- Keep explanations concise.
- Do not rewrite unrelated code.
- Report unavailable plugins and fall back to local tools.
