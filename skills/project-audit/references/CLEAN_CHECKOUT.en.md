# Clean checkout check

[Русский](CLEAN_CHECKOUT.md)

`python scripts/clean_checkout_check.py --repo <root> --revision <full-commit-sha> -- <command> <args>` creates a temporary local clone, checks out the exact commit and runs the supplied command there. The source tree must be clean. Git applies checkout line-ending rules. Use the project's own command to check actual bytes.

JSON includes the status and command exit code. Process exit 0 means PASS, 1 means CHECK_FAILED, and 2 means BLOCKED. Command output is suppressed to avoid disclosing data. The temporary clone is removed afterwards. Run only trusted code with owner authorization. The clone provides no OS isolation, does not initialize submodules, and does not inherit local source repository settings. The command can still access the network and cause side effects.
