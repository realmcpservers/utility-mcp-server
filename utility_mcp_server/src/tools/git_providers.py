"""Git provider abstractions for fetching commits from various sources.

This module provides a unified interface for fetching git commits from:
- GitHub (via PyGithub API)
- GitLab (via python-gitlab API)
- Local git repositories (via subprocess)
"""

import os
import re
import subprocess
from abc import ABC, abstractmethod
from typing import Dict, List, Optional

from utility_mcp_server.utils.pylogger import get_python_logger

logger = get_python_logger()


class GitProvider(ABC):
    """Abstract base class for git hosting providers."""

    @abstractmethod
    def fetch_commits(
        self, from_tag: Optional[str], to_tag: str
    ) -> List[Dict[str, str]]:
        """Fetch commits between tags.

        Args:
            from_tag: Starting tag (None for all commits up to to_tag)
            to_tag: Ending tag

        Returns:
            List of commit dictionaries with keys:
                - hash: Commit SHA
                - message: Full commit message
                - author: Author name
                - date: Commit date in YYYY-MM-DD format
                - pr_number: PR/MR number (if available)
        """
        pass

    @abstractmethod
    def get_compare_url(self, from_tag: str, to_tag: str) -> str:
        """Get URL for comparing tags."""
        pass


class GitHubProvider(GitProvider):
    """GitHub provider using PyGithub API."""

    def __init__(self, repo_url: str, token: Optional[str] = None):
        """Initialize GitHub provider.

        Args:
            repo_url: Repository URL (e.g., https://github.com/owner/repo)
            token: GitHub API token (optional, increases rate limits)
        """
        try:
            from github import Github
        except ImportError:
            raise ImportError(
                "PyGithub not installed. Install with: pip install PyGithub"
            )

        self.token = token or os.getenv("GITHUB_TOKEN")
        self.g = Github(self.token) if self.token else Github()

        # Parse owner/repo from URL
        # https://github.com/owner/repo.git -> owner/repo
        parts = repo_url.rstrip("/").replace(".git", "").split("/")
        self.owner = parts[-2]
        self.repo_name = parts[-1]
        self.repo = self.g.get_repo(f"{self.owner}/{self.repo_name}")
        self.repo_url = f"https://github.com/{self.owner}/{self.repo_name}"

        logger.info(f"Initialized GitHub provider for {self.owner}/{self.repo_name}")

    def fetch_commits(
        self, from_tag: Optional[str], to_tag: str
    ) -> List[Dict[str, str]]:
        """Fetch commits using GitHub API."""
        try:
            logger.info(
                f"Fetching commits from GitHub: {from_tag or 'beginning'} to {to_tag}"
            )

            if from_tag:
                comparison = self.repo.compare(from_tag, to_tag)
            else:
                # Get all commits up to to_tag
                tag_commit = self.repo.get_git_ref(f"tags/{to_tag}").object.sha
                comparison = self.repo.compare(self.repo.default_branch, tag_commit)

            commits = []
            for commit in comparison.commits:
                # Try to get associated PR
                pr_number = None
                try:
                    prs = commit.get_pulls()
                    if prs.totalCount > 0:
                        pr_number = str(prs[0].number)
                except Exception:
                    # PR extraction failed, try from message
                    pr_number = self._extract_pr_from_message(
                        commit.commit.message
                    )

                commits.append(
                    {
                        "hash": commit.sha,
                        "message": commit.commit.message,
                        "author": commit.commit.author.name,
                        "date": commit.commit.author.date.strftime("%Y-%m-%d"),
                        "pr_number": pr_number,
                    }
                )

            logger.info(f"Fetched {len(commits)} commits from GitHub")
            return commits

        except Exception as e:
            logger.error(f"Failed to fetch commits from GitHub: {e}")
            raise RuntimeError(f"Failed to fetch commits from GitHub: {str(e)}")

    def _extract_pr_from_message(self, message: str) -> Optional[str]:
        """Extract PR number from commit message."""
        patterns = [r"#(\d+)", r"\(#(\d+)\)", r"PR\s*#(\d+)"]
        for pattern in patterns:
            match = re.search(pattern, message)
            if match:
                return match.group(1)
        return None

    def get_compare_url(self, from_tag: str, to_tag: str) -> str:
        """Get GitHub compare URL."""
        return f"{self.repo_url}/compare/{from_tag}...{to_tag}"


class GitLabProvider(GitProvider):
    """GitLab provider using python-gitlab API."""

    def __init__(self, repo_url: str, token: Optional[str] = None):
        """Initialize GitLab provider.

        Args:
            repo_url: Repository URL (e.g., https://gitlab.com/owner/repo)
            token: GitLab API token (optional, for private repos)
        """
        try:
            import gitlab
        except ImportError:
            raise ImportError(
                "python-gitlab not installed. Install with: pip install python-gitlab"
            )

        self.token = token or os.getenv("GITLAB_TOKEN")

        # Parse GitLab URL
        # https://gitlab.com/owner/repo.git -> gitlab.com, owner/repo
        parts = (
            repo_url.replace("https://", "")
            .replace("http://", "")
            .rstrip("/")
            .replace(".git", "")
            .split("/")
        )
        self.gitlab_url = f"https://{parts[0]}"
        self.project_path = "/".join(parts[1:])

        self.gl = gitlab.Gitlab(self.gitlab_url, private_token=self.token)
        self.project = self.gl.projects.get(self.project_path)

        logger.info(f"Initialized GitLab provider for {self.project_path}")

    def fetch_commits(
        self, from_tag: Optional[str], to_tag: str
    ) -> List[Dict[str, str]]:
        """Fetch commits using GitLab API."""
        try:
            logger.info(
                f"Fetching commits from GitLab: {from_tag or 'beginning'} to {to_tag}"
            )

            # Get commits between tags
            comparison = self.project.repository_compare(
                from_tag if from_tag else self.project.default_branch, to_tag
            )

            commits = []
            for commit in comparison["commits"]:
                commits.append(
                    {
                        "hash": commit["id"],
                        "message": commit["message"],
                        "author": commit["author_name"],
                        "date": commit["created_at"][:10],  # YYYY-MM-DD
                        "pr_number": self._extract_mr_from_message(
                            commit["message"]
                        ),
                    }
                )

            logger.info(f"Fetched {len(commits)} commits from GitLab")
            return commits

        except Exception as e:
            logger.error(f"Failed to fetch commits from GitLab: {e}")
            raise RuntimeError(f"Failed to fetch commits from GitLab: {str(e)}")

    def _extract_mr_from_message(self, message: str) -> Optional[str]:
        """Extract MR (Merge Request) number from commit message."""
        patterns = [r"!(\d+)", r"\(!(\d+)\)", r"MR\s*!(\d+)"]
        for pattern in patterns:
            match = re.search(pattern, message)
            if match:
                return match.group(1)
        return None

    def get_compare_url(self, from_tag: str, to_tag: str) -> str:
        """Get GitLab compare URL."""
        return f"{self.gitlab_url}/{self.project_path}/-/compare/{from_tag}...{to_tag}"


class LocalGitProvider(GitProvider):
    """Fallback provider for local git repositories."""

    def __init__(self, repo_path: str):
        """Initialize local git provider.

        Args:
            repo_path: Path to local git repository
        """
        self.repo_path = repo_path
        logger.info(f"Initialized local git provider for {repo_path}")

    def fetch_commits(
        self, from_tag: Optional[str], to_tag: str
    ) -> List[Dict[str, str]]:
        """Fetch commits using local git commands."""
        try:
            logger.info(
                f"Fetching commits from local repo: {from_tag or 'beginning'} to {to_tag}"
            )

            if from_tag:
                range_spec = f"{from_tag}..{to_tag}"
            else:
                range_spec = f"..{to_tag}"

            format_str = "%H|%s|%an|%ad"
            date_format = "%Y-%m-%d"
            cmd = [
                "git",
                "log",
                f"--format={format_str}",
                f"--date=format:{date_format}",
                range_spec,
            ]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                cwd=self.repo_path,
                check=True,
            )

            commits = []
            for line in result.stdout.strip().split("\n"):
                if not line.strip():
                    continue
                parts = line.split("|", 3)
                if len(parts) >= 4:
                    commits.append(
                        {
                            "hash": parts[0],
                            "message": parts[1],
                            "author": parts[2],
                            "date": parts[3],
                            "pr_number": None,
                        }
                    )

            logger.info(f"Fetched {len(commits)} commits from local git")
            return commits

        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to run git command: {e.stderr}")
            raise RuntimeError(f"Failed to fetch commits from local git: {e.stderr}")
        except Exception as e:
            logger.error(f"Failed to fetch commits: {e}")
            raise RuntimeError(f"Failed to fetch commits from local git: {str(e)}")

    def get_compare_url(self, from_tag: str, to_tag: str) -> str:
        """No URL for local repos."""
        return ""


def get_git_provider(
    repo_url: Optional[str] = None,
    repo_path: Optional[str] = None,
    github_token: Optional[str] = None,
    gitlab_token: Optional[str] = None,
) -> GitProvider:
    """Factory function to get appropriate git provider.

    Args:
        repo_url: Repository URL (for remote providers)
        repo_path: Local repository path (fallback)
        github_token: GitHub API token
        gitlab_token: GitLab API token

    Returns:
        GitProvider instance

    Raises:
        ValueError: If neither repo_url nor repo_path is provided,
                   or if repo_url is from unsupported hosting service
    """
    if repo_url:
        if "github.com" in repo_url:
            return GitHubProvider(repo_url, github_token)
        elif "gitlab.com" in repo_url or "gitlab" in repo_url:
            return GitLabProvider(repo_url, gitlab_token)
        else:
            raise ValueError(
                f"Unsupported git hosting service: {repo_url}. "
                "Supported: GitHub, GitLab"
            )
    elif repo_path:
        return LocalGitProvider(repo_path)
    else:
        raise ValueError("Must provide either repo_url or repo_path")
