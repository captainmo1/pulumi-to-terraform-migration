# Step 7 evidence: gen_imports.py against the real stacks

`scripts/gen_imports.py` run on the three real `pulumi stack export` files from step 6 (read-only; the exports
themselves stay out of git), with `--account-expr data.aws_caller_identity.current.account_id` so no account ID ends
up in the generated code. Reports redacted with `scripts/redact.py`.

| Run | Mapped | Skipped | Other waves | Unmapped | Report |
|---|---|---|---|---|---|
| network | 20 | 5 (stack, 2 providers, awsx provider, awsx component) | 0 | 0 | `report-network.md` |
| data | 9 | 5 (stack, 2 providers, StackReference, **secret version**: deliberately not imported) | 0 | 0 | `report-data.md` |
| compute | 12 | 5 (stack, 2 providers, 2 StackReferences) | 0 | 0 | `report-compute.md` |
| data, `--wave pilot` | 4 (the bucket and its 3 sub-resources) | 4 | 6 | 0 | `report-pilot.md` |

41 of 42 AWS resources mapped; the 42nd (the secret version) is skipped on purpose (ADR-0003).
