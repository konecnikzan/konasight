"""Enterprise application discovery from Microsoft Entra (service principals)."""

from typing import Any

from app.integrations.base import ApplicationSignals, IntegrationError, SourceApplication
from app.integrations.microsoft_entra.graph import GraphClient
from app.services.normalization import normalize_domain

_SP_FIELDS = ",".join(
    [
        "id",
        "appId",
        "displayName",
        "appDisplayName",
        "servicePrincipalType",
        "accountEnabled",
        "appRoleAssignmentRequired",
        "homepage",
        "loginUrl",
        "replyUrls",
        "info",
        "verifiedPublisher",
    ]
)
_INFO_URLS = ("marketingUrl", "privacyStatementUrl", "supportUrl", "termsOfServiceUrl")
MAX_DOMAINS = 20
# Assignment pages of 100: counts above 2,000 are reported as "at least".
MAX_ASSIGNMENT_PAGES = 20


def _domains(sp: dict[str, Any]) -> tuple[str, ...]:
    urls: list[str] = [sp.get("homepage") or "", sp.get("loginUrl") or ""]
    urls.extend(u for u in sp.get("replyUrls") or [] if isinstance(u, str))
    info = sp.get("info") or {}
    urls.extend(info.get(key) or "" for key in _INFO_URLS)
    found: dict[str, None] = {}
    for url in urls:
        domain = normalize_domain(url) if url else None
        if domain and domain != "localhost":
            found.setdefault(domain)
    return tuple(found)[:MAX_DOMAINS]


def normalize_service_principal(sp: dict[str, Any]) -> SourceApplication | None:
    """Only application service principals (not managed identities or legacy ones)."""
    if sp.get("servicePrincipalType") != "Application":
        return None
    name = (sp.get("displayName") or sp.get("appDisplayName") or "").strip()
    if not name or not sp.get("id"):
        return None
    publisher = (sp.get("verifiedPublisher") or {}).get("displayName") or None
    return SourceApplication(
        external_id=str(sp["id"]),
        app_id=sp.get("appId"),
        name=name[:300],
        publisher=publisher,
        domains=_domains(sp),
        enabled=sp.get("accountEnabled") is not False,
        assignment_required=sp.get("appRoleAssignmentRequired"),
    )


class EntraDiscoveryClient:
    def __init__(self, graph: GraphClient) -> None:
        self._graph = graph
        self._app_roles: dict[str, tuple[str, dict[str, str]]] = {}

    def validate_connection(self) -> None:
        self._graph.get("servicePrincipals", {"$top": "1", "$select": "id"})

    def list_applications(self) -> list[SourceApplication]:
        apps: list[SourceApplication] = []
        params = {"$select": _SP_FIELDS, "$top": "100"}
        for items, truncated in self._graph.paged("servicePrincipals", params):
            if truncated:
                raise IntegrationError("too_many_applications")
            apps.extend(a for sp in items if (a := normalize_service_principal(sp)))
        return apps

    def get_signals(self, application: SourceApplication) -> ApplicationSignals:
        users = groups = 0
        truncated = False
        for items, more in self._graph.paged(
            f"servicePrincipals/{application.external_id}/appRoleAssignedTo",
            {"$select": "principalType", "$top": "100"},
            max_pages=MAX_ASSIGNMENT_PAGES,
        ):
            truncated = truncated or more
            for item in items:
                principal = item.get("principalType")
                users += principal == "User"
                groups += principal == "Group"

        permissions: set[str] = set()
        for items, _ in self._graph.paged(
            f"servicePrincipals/{application.external_id}/appRoleAssignments",
            {"$select": "resourceId,appRoleId,resourceDisplayName", "$top": "100"},
        ):
            for item in items:
                permissions.add(self._permission_label(item))
        return ApplicationSignals(
            assigned_users=users,
            assigned_groups=groups,
            assignments_truncated=truncated,
            application_permissions=tuple(sorted(permissions)),
        )

    def _permission_label(self, assignment: dict[str, Any]) -> str:
        resource_id = str(assignment.get("resourceId") or "")
        role_id = str(assignment.get("appRoleId") or "")
        fallback = str(assignment.get("resourceDisplayName") or "Unknown API")
        if resource_id not in self._app_roles:
            try:
                resource = self._graph.get(
                    f"servicePrincipals/{resource_id}", {"$select": "displayName,appRoles"}
                )
            except IntegrationError as exc:
                if exc.retryable:
                    raise
                resource = {}
            roles = {
                str(r.get("id")): str(r.get("value") or r.get("displayName") or r.get("id"))
                for r in resource.get("appRoles") or []
            }
            self._app_roles[resource_id] = (str(resource.get("displayName") or fallback), roles)
        resource_name, roles = self._app_roles[resource_id]
        return f"{resource_name}: {roles.get(role_id, role_id)}"
