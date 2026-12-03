# ADR-0003: Migrate from Pulumi to Terraform in place, wave by wave, with zero downtime

- Status: accepted
- Date: 2026-12-03

## Context and problem statement

A live system (ALB → 2 instances in an ASG → RDS PostgreSQL, in eu-north-1) is managed by three Pulumi stacks
written the way real Pulumi code tends to look: an awsx component, auto-generated names with random suffixes,
StackReferences, a stack-wide tag transform, a password in encrypted stack config, and one resource owned by one
stack but attached to another stack's security group.

The organization wants it managed by Terraform. It has to stay up while that happens: no failed requests, no lost
writes, and no resource recreated (same IDs, same creation timestamps). How do we move ownership of every resource
from one tool to the other without touching the infrastructure?

## Decision drivers

1. **Zero infrastructure change.** Moving ownership must not modify, replace or recreate anything in AWS.
2. **Every step reviewable before it runs:** a plan or preview in a PR, approved by a person.
3. **Small blast radius and a way back** at every point.
4. **Provable afterwards:** server-side metrics, a lost-writes check, and before/after snapshots of IDs and
   timestamps, not "it seemed fine".
5. **Keep it boring.** Standard features of both tools, nothing that rewrites state files by hand.

## Inventory

From the three stack exports (sanitized table: [`docs/evidence/06-plan/inventory.md`](../evidence/06-plan/inventory.md)):

| Stack | AWS resources | Notable |
|---|---|---|
| network | 20 | all children of one `awsx:ec2:Vpc` component; awsx brings its own provider (`aws` 7.53.0) |
| data | 10 | RDS + subnet/parameter groups, DB security group, secret + secret version, artifact bucket + 3 bucket sub-resources |
| compute | 12 | ALB/TG/listener, 2 security groups, the cross-stack SG rule, IAM role/policy/attachment/profile, launch template, ASG |
| **total** | **42** | plus 1 component, 3 stacks, providers and StackReferences, none of which exist in AWS |

Pulumi's stored ID often isn't what Terraform imports by. These are the cases the import mapping (step 7) must
handle:

| Resource | Pulumi ID | Terraform import ID |
|---|---|---|
| RDS instance | `DbiResourceId` (`db-IVQ…`) | the identifier (`dbafe69c3`) |
| Route | `r-rtb-…1080289494` | `rtb-…_0.0.0.0/0` |
| Route table association | `rtbassoc-…` | `subnet-…/rtb-…` |
| IAM role policy | `role:policy` | `role:policy` (same) |
| IAM policy attachment | `role/arn` | `role/arn` (same) |
| Bucket sub-resources | the bucket name | the bucket name (same) |

## Dependency graph

```mermaid
flowchart LR
  subgraph network
    VPC --> Subnets --> RT[Route tables + routes + associations]
    VPC --> IGW --> RT
    EIP --> NAT --> RT
  end
  subgraph data
    DBSG[DB security group] --> RDS
    SNG[Subnet group] --> RDS
    PG[Parameter group] --> RDS
    RDS --> Secret[Secret + version]
    Bucket[Artifact bucket + PAB/versioning/SSE]
  end
  subgraph compute
    ALBSG[ALB SG] --> ALB --> Listener
    TG[Target group] --> Listener
    APPSG[App SG] --> LT[Launch template]
    Role --> Profile --> LT --> ASG
    TG --> ASG
    Rule[SG rule app→db]
  end
  Subnets --> SNG
  VPC --> DBSG
  Subnets --> ALB
  Subnets --> ASG
  VPC --> ALBSG
  VPC --> APPSG
  VPC --> TG
  APPSG --> Rule
  Rule -. attached to .-> DBSG
  Secret --> Role
  Bucket --> Role
```

Dependencies only point "down": compute depends on data and network, data on network. The one exception is the
cross-stack rule, which is *attached to* a data resource but *depends on* a compute resource (the app SG).

## Considered options

**Approach**

1. **Import in place: Terraform adopts the existing resources with `import` blocks, then Pulumi lets go.**
2. Rebuild alongside (blue/green): build new infrastructure with Terraform, cut traffic over, delete the old.
3. Convert the state file: generate a `terraform.tfstate` from the Pulumi export.
4. Big bang: import everything in one change.

**Release method** (how Pulumi stops managing a resource without deleting it)

1. **`retainOnDelete` + `protect: false` in code → `pulumi up`, then remove the code → `pulumi up`.**
2. `pulumi state delete <urn>` per resource.

**Owner of the cross-stack SG rule in Terraform**

1. **The compute layer** (as in Pulumi today).
2. The data layer (next to the security group it modifies).
3. An inline `ingress` block on the DB security group.

## Decision outcome

### Target: Terraform, with HCL kept OpenTofu-compatible

Terraform ≥ 1.11 (CI pins 1.17.3, `docs/versions.md`). CI also runs `tofu validate` on every layer, so switching to
OpenTofu stays a choice, not a project. Terraform's AWS provider is the same upstream provider that pulumi-aws is
generated from, so resource schemas match one to one. Step 8 pins the exact provider version that pulumi-aws 7.53.0 is
built on, so adoption compares like with like.

### Approach: import in place, one wave at a time (option 1)

- **Adopt** = a PR that adds Terraform code describing the resources exactly as they are, plus `import` blocks
  generated by `scripts/gen_imports.py` from the stack export. The plan must show only imports and no-ops.
- **Release** = Pulumi stops managing those resources without deleting them (below).
- Option 2 recreates everything. That breaks the "same IDs" requirement, needs a database migration, and doubles cost
  during the cutover. Fine for stateless compute, wrong for this goal.
- Option 3 writes state that no plan ever reviewed, using tools that aren't part of either product. Import blocks
  produce the same end state through a normal, reviewable plan.
- Option 4 makes every mistake hit everything at once and gives no chance to learn from a small wave first.

`import` blocks rather than the `terraform import` CLI: they live in the PR, show up in the plan, and go through the
same review and CI apply as any other change. The HCL is hand-written; `terraform plan -generate-config-out` is only
used locally as a cross-check, because generated config contains every computed attribute and is unreadable.

### Waves: pilot → network → data → compute (foundation first)

| Wave | Resources | Why this order |
|---|---|---|
| 1. pilot | artifact bucket + public access block, versioning, encryption (4) | Lowest risk, but stateful: it exercises adopt, release **and** a timed rollback rehearsal on something that doesn't take the app down if it goes wrong |
| 2. network | the 20 awsx children | Everything depends on it. Moving it first means the remaining Pulumi stacks read Terraform state, which is supported (below). The other way round, Terraform would have to read Pulumi state, which it can't natively |
| 3. data | DB SG, subnet group, parameter group, RDS, secret (5) | The riskiest resources go after the process has been proven twice |
| 4. compute | ALB, TG, listener, 2 SGs, cross-stack rule, IAM ×4, launch template, ASG (12) | Last: nothing depends on it |

That's 41 resources adopted by Terraform. The 42nd, the **secret version**, is released from Pulumi but not imported:
importing it would copy the secret value into Terraform state. It stays in AWS, unchanged and unmanaged, until step 16
brings it back under Terraform as a write-only argument (`secret_string_wo`) fed from an ephemeral read, which never
stores the value.

### Coexistence: Pulumi reads Terraform state

After the network wave, data and compute still run on Pulumi but need the VPC and subnet IDs. They switch from
`StackReference("organization/network/prod")` to pulumi-terraform's `RemoteStateReference` reading the network
layer's state in S3. Each Terraform layer exports **the same output names** as the Pulumi stack it replaces
(`vpc_id`, `private_subnet_ids`, …), so the switch changes one line of source code, and `pulumi preview` on the
consumers must show no changes. The same happens for data's outputs after the data wave.

### Release method: retainOnDelete + reviewed `pulumi up` (option 1)

Two commits per wave, each applied with a reviewed `pulumi up`:

1. Set `protect=False` and `retain_on_delete=True` on the wave's resources (through a transform, so it also reaches
   awsx children). The preview shows no AWS changes, only state flags.
2. Delete the code. The preview shows the resources as **deletes marked `[retain]`**: Pulumi forgets them and never
   calls AWS.

Why not `pulumi state delete`:

- It's an imperative command per URN, with no preview and no PR. A typo removes the wrong resource from state.
- Between the command and the code removal, code and state disagree. The next `pulumi up` would **create a second
  copy** of every forgotten resource.
- Protected resources need `--force`, which removes the guardrail we just added.

With retainOnDelete, every commit leaves code and state consistent, and the riskiest step (the second `up`) has a
preview that says exactly which resources Pulumi will forget.

### Cross-stack SG rule: owned by the compute layer (option 1)

The rule exists so that compute can reach the database. It's created and destroyed with the app security group, and
it references the app SG's ID. In the compute layer, Terraform keeps all dependencies pointing down
(compute → data → network), exactly as in Pulumi today, and the compute wave moves the rule one to one.

- Option 2 would make data read compute's state for the app SG ID while compute reads data's state: a dependency
  cycle between layers.
- Option 3 would make the DB security group manage all of its ingress. Any rule not in that block (including this
  one, during the transition) would be removed on the next apply.

The DB security group in the data layer declares **no** `ingress` blocks, so Terraform doesn't manage its ingress at
all (as in Pulumi). The rule is an `aws_vpc_security_group_ingress_rule` in `terraform/compute`.

### Definition of done, per wave

A wave is done only when every item holds, with evidence in `docs/evidence/<wave>/`:

1. **Adopt plan contains only `import` and `no-op` actions:** 0 to add, 0 to change, 0 to destroy. CI's migration
   gate checks the plan JSON and fails otherwise.
2. After the apply, `terraform plan` on the layer shows **no changes**.
3. After the release, `pulumi preview` on every remaining stack shows **no changes**, and the released stack shows
   only `[retain]` deletes before the final `up`.
4. **ALB `HTTPCode_ELB_5XX_Count` = 0 and `HTTPCode_Target_5XX_Count` = 0** over the whole wave window (CloudWatch,
   server-side, so a blip on the load-testing laptop doesn't count either way).
5. **Lost writes = 0:** every write k6 saw acknowledged exists in the database.
6. **Snapshot diff:** resource IDs and creation timestamps unchanged for every resource in every layer, and the
   checksum of rows that existed before the wave is unchanged.
7. Runbook and README results updated.

If any check fails, the wave stops. Nothing goes on to the release step with an open question.

### Rollback

- **Before release** (Terraform has adopted, Pulumi still manages): Terraform lets go with
  `removed { from = … lifecycle { destroy = false } }`. Pulumi never stopped managing, so nothing else is needed.
- **After release:** the reverse move. Terraform lets go the same way, then `pulumi import` (or the `import` resource
  option in code) brings the resources back. The pilot rehearses this and records how long it takes.
- **Never** destroy and recreate. During the transition, stateful resources are guarded in both tools: Pulumi
  `protect` + RDS deletion protection (added in this step), and `lifecycle { prevent_destroy = true }` in Terraform.

### Known traps (the work each wave has to absorb)

- **Auto-generated names** (`dbafe69c3`, `artifacts-c44cadd`, …) are written literally into the HCL from the stack
  export. A `name_prefix` would force a replacement. The names in a preview aren't the real ones (they're generated
  again on each operation), so only the export counts.
- **State-only arguments:** `force_destroy`, `skip_final_snapshot`, `recovery_window_in_days`,
  `wait_for_elb_capacity` and the like exist only in a tool's state, so an import can't read them from AWS. At
  adoption the HCL uses the import defaults, so the plan stays a pure no-op. The intended values come back afterwards
  in a separate, labeled PR whose plan shows only those state-only updates.
- **The DB password:** `ignore_changes = [password]` during adoption; step 16 replaces it with a write-only argument
  fed from an ephemeral read.
- **Launch template user data** must be byte-identical (same rendering, same trailing newline), or the template gets
  a new version.
- **ASG desired capacity:** `ignore_changes` only if scaling activity makes it drift during a wave.
- **Tags:** Terraform `default_tags` must equal the Pulumi transform's tags exactly. Per-resource tags (`Name`,
  `SubnetType`) stay on the resources.
- **Provider versions:** awsx and the stacks both use `aws` 7.53.0, so step 8 has a single upstream version to pin.

### Consequences

- Good: nothing in AWS changes, and every step has a plan or preview reviewed in a PR.
- Good: the pilot turns the process into a tested procedure, with a measured rollback, before it touches anything
  the app needs.
- Bad: four waves and two tools in parallel for the duration. The coexistence layer (RemoteStateReference) is
  temporary code that has to be added and later removed.
- Bad: the state-only argument follow-ups add a few small PRs that don't change AWS but must still be reviewed.

## What we deliberately don't do

- **No improvements during the migration.** Not one attribute changes "while we're at it". Hardening is step 16,
  after every wave.
- No extra environments, no HTTPS or custom domain, no modules library, no Terragrunt/Atlantis/HCP Terraform.
- No state-file conversion tools, no hand-edited state.
- No EKS or other platform changes. The point is the migration method, not the architecture.
