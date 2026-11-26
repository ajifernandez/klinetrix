# Branch and pull request naming

Use the following branch format:

```text
<type>/PLTX-<numeric-id>/<short-slug>
```

- Use the assigned numeric issue ID when one exists.
- If no issue ID exists, use the branch-creation timestamp in UTC as
  `YYYYMMDDHHMMSS` (for example, `PLTX-20261125052702`).
- If two branches would otherwise get the same timestamp ID, append a
  two-digit sequence beginning at `01` and increment it for each collision.
- Never use placeholders such as `XXXXX`, `TODO`, or `0000` in branch names.
- Keep the type meaningful (`feat`, `bug`, `chore`, or `docs`) and the slug
  short, lowercase, and descriptive.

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