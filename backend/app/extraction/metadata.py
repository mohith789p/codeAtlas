"""
Metadata Service
================
Transforms GitHub API payloads into RepositoryMetadata schemas using GitHubClient.
"""

from typing import Any, Dict, Optional

from app.integrations.github.client import GitHubClient, github_client
from app.models.repository import RepositoryMetadata


def fetch_repository_data(
    owner: str,
    repo: str,
    timeout: Optional[float] = None,
    client: Optional[GitHubClient] = None,
) -> Dict[str, Any]:
    """Fetches repository JSON data via the injected GitHub client."""
    gh = client or github_client
    return gh.get_repository(owner=owner, repo=repo, timeout=timeout)


def get_repository_metadata(
    owner: str,
    repo: str,
    timeout: Optional[float] = None,
    client: Optional[GitHubClient] = None,
) -> RepositoryMetadata:
    """
    Retrieves full repository metadata. Verifies existence and fetches metadata in one call.
    """
    data = fetch_repository_data(owner, repo, timeout=timeout, client=client)

    owner_info = data.get("owner", {})
    owner_login = owner_info.get("login", owner) if isinstance(owner_info, dict) else owner

    return RepositoryMetadata(
        name=data.get("name", repo),
        full_name=data.get("full_name", f"{owner}/{repo}"),
        owner=owner_login,
        description=data.get("description"),
        default_branch=data.get("default_branch", "main"),
        stars=data.get("stargazers_count", 0),
        forks=data.get("forks_count", 0),
        open_issues=data.get("open_issues_count", 0),
        language=data.get("language"),
        size_kb=data.get("size", 0),
        is_private=data.get("private", False),
        web_url=data.get("html_url", f"https://github.com/{owner}/{repo}"),
        clone_url=data.get("clone_url", f"https://github.com/{owner}/{repo}.git"),
        created_at=data.get("created_at"),
        updated_at=data.get("updated_at"),
        pushed_at=data.get("pushed_at"),
    )