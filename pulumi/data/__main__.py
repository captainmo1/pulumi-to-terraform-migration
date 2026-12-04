"""Legacy data layer: empty since the data wave.

The artifact bucket (pilot) and the database (data wave) now belong to terraform/data (ADR-0003).
They were released with retain_on_delete (release.py), so removing the code made Pulumi forget them
without calling AWS. The secret's value (secret version) was released too but deliberately not
adopted: it stays in AWS, unmanaged, until step 16. The stack is removed in step 15.
"""
