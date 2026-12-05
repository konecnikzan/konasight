"""Microsoft Entra ID via Microsoft Graph, using app-only access after admin consent.

Requested permission: Microsoft Graph ``Application.Read.All`` (application). It is
the documented least-privileged permission for listing service principals, their
app role assignments and the principals assigned to them.
"""

from app.integrations.microsoft_entra.discovery import EntraDiscoveryClient

__all__ = ["EntraDiscoveryClient"]
