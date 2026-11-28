# Workflow pins

Actions are pinned to commit SHAs and npm CLIs to exact versions, because these
jobs hold write tokens and API keys. `tests/test_workflow_pins.py` enforces it.

To update: take the new version from the project's release page, resolve the
tag to a commit (`gh api repos/<owner>/<repo>/commits/<tag> -q .sha`), update
the `uses:` line and its version comment, and let CI run the change.
