"""Legacy network layer: empty since the network wave.

The awsx VPC and its 20 resources now belong to terraform/network (ADR-0003). They were released
with retain_on_delete (release.py), so removing the code made Pulumi forget them without calling
AWS. The stack itself is removed in step 15, once nothing but the stack and its providers is left.
"""
