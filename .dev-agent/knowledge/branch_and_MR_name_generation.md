# Branch and pull request naming

Use the following branch format for Telemed work:

```text
chore/telemed-<short-slug>
```

- Do not use `PLTX` issue IDs, timestamps, or placeholder identifiers in branch names.
- Keep the slug short, lowercase, descriptive, and prefixed with `telemed-`.

## Delivery workflow

- By default, after implementing and validating project changes, create a commit
  on the task branch, push it to the remote, and open a pull request.
- Skip any of these steps only when the user asks otherwise or the environment
  prevents completing them; report the limitation clearly.
- Do not merge a pull request unless explicitly requested, and only after the
  required CI checks pass.

Pull requests should target `main` unless the issue explicitly names another
base branch. Use the same short description for the branch and pull request,
and include the relevant verification results in the pull request description.