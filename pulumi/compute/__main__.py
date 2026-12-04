"""Legacy compute layer: empty since the compute wave, the last one.

The ALB, target group, listener, ASG, launch template, instance role and profile, both security
groups and the cross-stack DB ingress rule now belong to terraform/compute (ADR-0003). They were
released with retain_on_delete (release.py), so removing the code made Pulumi forget them without
calling AWS. No Pulumi stack manages anything now; the stacks are removed in step 15.
"""
