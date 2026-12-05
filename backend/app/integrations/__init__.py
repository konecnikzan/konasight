"""Discovery integrations: provider-specific code behind a provider-neutral interface.

Business logic (matching, inventory, evidence) lives in ``app.services`` and only
sees the types in ``base``. Provider modules never touch the database.
"""
