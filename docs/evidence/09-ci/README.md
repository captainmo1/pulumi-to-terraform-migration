# Step 9 evidence: CI end to end

PR [#1](https://github.com/captainmo1/pulumi-to-terraform-migration/pull/1), merged as `f97cd4f`. Times UTC,
2026-12-03. Run list: `runs.txt`. Local logs redacted with `scripts/redact.py`.

| When | What | Run | Result |
|---|---|---|---|
| 20:45 | PR opened: `ci` | [47199385489](https://github.com/captainmo1/pulumi-to-terraform-migration/actions/runs/47199385489) | all checks pass |
| 20:45 | PR opened: `terraform` | [47199385399](https://github.com/captainmo1/pulumi-to-terraform-migration/actions/runs/47199385399) | **plan failed** at OIDC: `Not authorized to perform sts:AssumeRoleWithWebIdentity` (`first-pr-run-error.txt`) |
| — | cause: the repo issues tokens with GitHub's **immutable subject** (`repo:<owner>@<owner-id>/<repo>@<repo-id>:...`); the trust policies expected the name-only form | — | read-only: `gh api repos/.../actions/oidc/customization/sub` |
| — | fix `ce8b417`: bootstrap trusts the immutable prefix. Plan: 2 roles updated in place, trust policy only (approved); applied locally: **0 added, 2 changed, 0 destroyed**; follow-up plan: no changes | — | `plan-oidc-fix.log`, `apply-oidc-fix.log`, `plan-after-oidc-fix.log` |
| 20:52 | `terraform` after the fix | [47200625327](https://github.com/captainmo1/pulumi-to-terraform-migration/actions/runs/47200625327) | plan role assumed; PR comment **"No changes"** created (comment 7391967174) |
| 20:55 | `terraform` after `9478c0d` (run attempt in the footer, created/updated logged) | [47201197555](https://github.com/captainmo1/pulumi-to-terraform-migration/actions/runs/47201197555) | log: **"updated plan comment 7391967174"**; still exactly 1 plan comment; `updated_at` 20:53:41 → 20:56:52 |
| 21:19 | merged: `terraform` on main | [47205432343](https://github.com/captainmo1/pulumi-to-terraform-migration/actions/runs/47205432343) | plan (read-only role): no changes → `prod` approved by the reviewer at ~21:22 → apply job assumed the **apply role** via OIDC, skipped bootstrap with the ADR-0004 notice |
| 21:19 | merged: `ci` on main | [47205432367](https://github.com/captainmo1/pulumi-to-terraform-migration/actions/runs/47205432367) | all checks pass |
| 21:24 | `drift` by hand (`workflow_dispatch`) | [47206238574](https://github.com/captainmo1/pulumi-to-terraform-migration/actions/runs/47206238574) | plan role assumed from main; no drift; `drift` label created, no issue opened |

## Also checked

- **Public output:** 0 twelve-digit numbers in the PR's comments; the account ID is masked in logs
  (`mask-aws-account-id`) and redacted from plan text before it's commented.
- **Migration gate** (`scripts/check_migration_plan.py`): 5 unit tests, and on the real bootstrap plan JSON:
  "0 to import, 14 unchanged ... passed". It runs in CI only on `migrate/*` branches, so its first CI run is the
  pilot wave (step 11).
- **actionlint** 1.7.12: 0 errors in all 3 workflows before the first push.

## Mistake on the way

Setting the two role-ARN secrets first wrote **empty values**: the `aws login` session had expired, `terraform
output` failed, and the pipeline didn't check its input. Both secrets were reset to validated ARNs (built from the
fixed role names) before the PR was opened; the passing plan and apply jobs confirm both values.
