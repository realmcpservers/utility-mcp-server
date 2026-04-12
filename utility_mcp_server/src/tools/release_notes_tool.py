"""Release notes generation tool for the Utility MCP Server.

This tool provides functionality to fetch git commits between tags
for AI-powered release notes generation.

Supports both local and remote repositories (GitHub, GitLab).
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from utility_mcp_server.src.tools.git_providers import get_git_provider
from utility_mcp_server.utils.pylogger import get_python_logger

logger = get_python_logger()


def _categorize_commit(commit: Dict[str, str]) -> str:
    """Categorize a commit based on its message.

    Args:
        commit: Commit dictionary with 'message' key

    Returns:
        Category name: 'breaking', 'security', 'feature', 'bugfix', 'performance',
                      'docs', 'refactor', 'test', 'chore', or 'other'
    """
    message = commit["message"].lower()
    full_message = commit["message"]  # Keep original case for BREAKING CHANGE

    # Check for breaking changes
    if (
        "breaking change" in full_message
        or "breaking:" in message
        or message.startswith("!")
        or "!:" in message[:20]
    ):
        return "breaking"

    # Check for security updates
    if any(
        keyword in message
        for keyword in ["security", "cve-", "vulnerability", "exploit", "xss", "csrf"]
    ):
        return "security"

    # Check conventional commit prefixes and keywords
    if message.startswith("feat:") or message.startswith("feature:"):
        return "feature"

    if (
        message.startswith("fix:")
        or message.startswith("bugfix:")
        or "bug fix" in message
    ):
        return "bugfix"

    if (
        message.startswith("perf:")
        or message.startswith("performance:")
        or "performance" in message
    ):
        return "performance"

    if message.startswith("docs:") or message.startswith("doc:"):
        return "docs"

    if message.startswith("refactor:") or message.startswith("refactoring:"):
        return "refactor"

    if message.startswith("test:") or message.startswith("tests:"):
        return "test"

    if (
        message.startswith("chore:")
        or message.startswith("build:")
        or message.startswith("ci:")
    ):
        return "chore"

    # Keyword-based categorization for non-conventional commits
    if any(keyword in message for keyword in ["add", "new", "implement", "create"]):
        return "feature"

    if any(keyword in message for keyword in ["fix", "resolve", "correct", "patch"]):
        return "bugfix"

    if any(
        keyword in message
        for keyword in ["update", "improve", "enhance", "optimize", "speed"]
    ):
        return "performance"

    if any(keyword in message for keyword in ["document", "readme", "comment"]):
        return "docs"

    return "other"


def _format_commit_entry(commit: Dict[str, str], repo_url: str) -> str:
    """Format a single commit entry with links.

    Args:
        commit: Commit dictionary
        repo_url: Repository URL

    Returns:
        Formatted commit line
    """
    message = commit["message"].split("\n")[0]  # First line only
    pr_number = commit.get("pr_number", "Not Found")

    # Format commit entry
    if pr_number and pr_number != "Not Found":
        if "github.com" in (repo_url or ""):
            pr_link = f"[#{pr_number}]({repo_url}/pull/{pr_number})"
        elif "gitlab.com" in (repo_url or ""):
            pr_link = f"[!{pr_number}]({repo_url}/-/merge_requests/{pr_number})"
        else:
            pr_link = f"#{pr_number}"
        return f"- {message} ({pr_link})"
    else:
        # Use commit hash
        hash_short = commit["hash"][:7]
        if repo_url:
            commit_link = f"[{hash_short}]({repo_url}/commit/{commit['hash']})"
            return f"- {message} ({commit_link})"
        else:
            return f"- {message} ({hash_short})"


def _format_release_notes_markdown(
    version: str,
    previous_version: str,
    release_date: str,
    repo_url: str,
    compare_url: str,
    commits: List[Dict[str, str]],
) -> str:
    """Format release notes as markdown with emojis and statistics.

    Args:
        version: Version tag
        previous_version: Previous version tag
        release_date: Release date
        repo_url: Repository URL
        compare_url: Compare URL
        commits: List of commits

    Returns:
        Formatted markdown string
    """
    # Build header
    markdown = f"# {version} Release Notes\n\n"
    markdown += f"**Release Date:** {release_date}\n"
    if previous_version and previous_version != "auto-detected":
        markdown += f"**Previous Version:** {previous_version}\n"
    if repo_url:
        markdown += f"**Repository:** {repo_url}\n"
    if compare_url:
        markdown += f"\n[View Full Changelog]({compare_url})\n"
    markdown += "\n---\n\n"

    # Categorize commits
    categories: Dict[str, List[Dict[str, str]]] = {
        "breaking": [],
        "security": [],
        "feature": [],
        "bugfix": [],
        "performance": [],
        "docs": [],
        "refactor": [],
        "test": [],
        "chore": [],
        "other": [],
    }

    for commit in commits:
        category = _categorize_commit(commit)
        categories[category].append(commit)

    # Define category metadata (emoji, title, description)
    category_meta = {
        "breaking": ("⚠️", "Breaking Changes", "Changes that may require action"),
        "security": ("🔒", "Security Updates", "Security fixes and improvements"),
        "feature": ("🎉", "New Features", "New functionality added"),
        "bugfix": ("🐛", "Bug Fixes", "Issues resolved"),
        "performance": ("⚡", "Performance Improvements", "Speed and efficiency gains"),
        "docs": ("📚", "Documentation", "Documentation updates"),
        "refactor": (
            "🔄",
            "Refactoring",
            "Code improvements without functional changes",
        ),
        "test": ("🧪", "Testing", "Test additions and improvements"),
        "chore": ("🔧", "Chores", "Maintenance and tooling updates"),
        "other": ("📦", "Other Changes", "Miscellaneous updates"),
    }

    # Add categorized sections
    for category_key, (emoji, title, _) in category_meta.items():
        if categories[category_key]:
            markdown += f"## {emoji} {title}\n\n"
            for commit in categories[category_key]:
                markdown += _format_commit_entry(commit, repo_url) + "\n"
            markdown += "\n"

    # Add statistics section
    markdown += "---\n\n"
    markdown += "## 📊 Release Statistics\n\n"

    # Calculate contributors
    contributors = set(commit.get("author", "Unknown") for commit in commits)

    markdown += f"- **Total Commits:** {len(commits)}\n"
    markdown += f"- **Contributors:** {len(contributors)}\n"

    # Count commits with PR numbers
    prs = [c for c in commits if c.get("pr_number") and c["pr_number"] != "Not Found"]
    if prs:
        markdown += f"- **Pull Requests:** {len(prs)}\n"

    # Add category breakdown
    markdown += "\n**Commits by Category:**\n"
    for category_key, (emoji, title, _) in category_meta.items():
        count = len(categories[category_key])
        if count > 0:
            markdown += f"- {emoji} {title}: {count}\n"

    # Add contributor list
    if contributors and len(contributors) <= 20:
        markdown += f"\n**Contributors:** {', '.join(sorted(contributors))}\n"

    return markdown


async def generate_release_notes(
    version: str,
    previous_version: Optional[str] = None,
    repo_path: Optional[str] = None,
    repo_url: Optional[str] = None,
    github_token: Optional[str] = None,
    gitlab_token: Optional[str] = None,
    release_date: Optional[str] = None,
    formatted_output: bool = False,
) -> Dict[str, Any]:
    """Generate release notes from git commits between tags.

    TOOL_NAME=generate_release_notes
    DISPLAY_NAME=Release Notes Generator
    USECASE=Fetch git commits between tags for AI-powered release notes generation
    INSTRUCTIONS=1. Provide version tag, 2. Optionally provide previous version tag (auto-detected if omitted), 3. Specify repo_url for remote access or repo_path for local repos
    INPUT_DESCRIPTION=version (string): current version tag, previous_version (string, optional): previous version tag (auto-detected if omitted), repo_path (string, optional): path to local git repo, repo_url (string, optional): repository URL for remote access (GitHub/GitLab), github_token (string, optional): GitHub API token, gitlab_token (string, optional): GitLab API token, release_date (string, optional): release date in YYYY-MM-DD format, formatted_output (boolean, optional): return pre-formatted markdown with emojis and statistics (default: False for AI agents, set True for direct use in IDEs)
    OUTPUT_DESCRIPTION=Dictionary with raw commit data for AI processing, including commit hash, message, author, date, and PR/MR number
    EXAMPLES=generate_release_notes("v0.50.0", repo_url="https://github.com/org/repo")
    PREREQUISITES=Git repository with tags (local or remote)
    RELATED_TOOLS=None - standalone release notes data fetching

    I/O-bound operation - uses async def for API calls.

    Fetches git commits between two tags from local or remote repositories
    (GitHub, GitLab) and returns structured data for AI-powered categorization
    and release notes generation.

    The tool automatically detects the previous tag if not provided, validates
    that tags exist, and extracts PR/MR numbers from commits.

    Args:
        version: Current version tag (e.g., "v0.50.0")
        previous_version: Previous version tag (e.g., "v0.49.0"). If not provided,
                         automatically detects the tag before the current version.
        repo_path: Path to local git repository (for local repos)
        repo_url: Repository URL for remote access (e.g., "https://github.com/owner/repo")
        github_token: GitHub API token (optional, increases rate limits)
        gitlab_token: GitLab API token (optional, for private repos)
        release_date: Release date in YYYY-MM-DD format (None for today)
        formatted_output: If True, returns pre-formatted markdown with emojis and statistics.
                         Use this when calling directly from IDEs (Cursor, VS Code) for
                         immediate readable output. Keep False (default) for AI agents that
                         will do their own intelligent categorization.

    Returns:
        Dict[str, Any]: Dictionary with raw commit data and AI instructions:
            {
                "status": "success",
                "operation": "fetch_commits",
                "data": {
                    "version": "v1.0.0",
                    "previous_version": "v0.9.0",
                    "release_date": "2024-01-15",
                    "repo_url": "https://github.com/owner/repo",
                    "compare_url": "https://github.com/owner/repo/compare/v0.9.0...v1.0.0",
                    "commits": [
                        {
                            "hash": "abc123...",
                            "message": "feat: Add new feature",
                            "author": "John Doe",
                            "date": "2024-01-10",
                            "pr_number": "123" or "Not Found"
                        },
                        ...
                    ],
                    "commit_count": 42,
                    "metadata": {
                        "provider": "GitHubProvider",
                        "fetched_at": "2024-01-15T10:30:00"
                    }
                },
                "ai_instructions": {
                    "role": "release_notes_categorizer",
                    "task": "Analyze commits and create intelligent release notes",
                    "guidelines": [...],
                    "categorization_strategy": {...},
                    "suggested_sections": {...},
                    "output_format": {...},
                    "context_understanding": {...},
                    "best_practices": [...]
                },
                "message": "Successfully fetched 42 commits for AI processing"
            }

        The ai_instructions field provides comprehensive guidance for AI agents on how to
        analyze the commits and generate professional release notes with intelligent
        categorization. This ensures consistent, high-quality output regardless of which
        AI agent or workflow uses this tool.
    """
    try:
        if not version:
            raise ValueError("Version is required")

        if not release_date:
            release_date = datetime.now().strftime("%Y-%m-%d")

        logger.info(f"Generating release notes data for version {version}")

        # Use git provider abstraction for remote or local access
        provider = get_git_provider(
            repo_url=repo_url,
            repo_path=repo_path,
            github_token=github_token,
            gitlab_token=gitlab_token,
        )

        # Fetch commits between tags (auto-detects previous_version if None)
        commits = provider.fetch_commits(previous_version, version)

        if not commits:
            logger.warning(f"No commits found between {previous_version} and {version}")
            return {
                "status": "error",
                "error": f"No commits found between {previous_version or 'auto-detected previous tag'} and {version}",
                "message": "No commits to generate release notes from",
            }

        # Get compare URL if available
        compare_url = ""
        if hasattr(provider, "get_compare_url"):
            try:
                # If previous_version was auto-detected, extract it from first commit metadata
                actual_from_tag = previous_version
                if not actual_from_tag and commits:
                    # Provider already validated and set from_tag, we can get it from logs
                    # For now, we'll skip compare URL if previous_version wasn't explicit
                    pass
                if actual_from_tag:
                    compare_url = provider.get_compare_url(actual_from_tag, version)
            except Exception as e:
                logger.warning(f"Could not generate compare URL: {e}")

        logger.info(f"Successfully fetched {len(commits)} commits")

        # If formatted_output is True, return pre-formatted markdown
        if formatted_output:
            formatted_markdown = _format_release_notes_markdown(
                version=version,
                previous_version=previous_version or "auto-detected",
                release_date=release_date,
                repo_url=repo_url or "",
                compare_url=compare_url,
                commits=commits,
            )
            return {
                "status": "success",
                "operation": "generate_formatted_release_notes",
                "formatted_output": formatted_markdown,
                "data": {
                    "version": version,
                    "previous_version": previous_version or "auto-detected",
                    "release_date": release_date,
                    "commit_count": len(commits),
                },
                "message": f"Successfully generated formatted release notes for {len(commits)} commits",
            }

        # Default: Return raw data for AI processing
        return {
            "status": "success",
            "operation": "fetch_commits",
            "data": {
                "version": version,
                "previous_version": previous_version or "auto-detected",
                "release_date": release_date,
                "repo_url": repo_url,
                "compare_url": compare_url,
                "commits": commits,
                "commit_count": len(commits),
                "metadata": {
                    "provider": provider.__class__.__name__,
                    "fetched_at": datetime.now().isoformat(),
                },
            },
            "ai_instructions": {
                "role": "release_notes_categorizer",
                "task": "Analyze the provided commits and create intelligent, context-aware release notes with dynamic categorization",
                "architecture": {
                    "tool_responsibility": "Fetch raw commit data from git repositories (GitHub, GitLab, or local)",
                    "ai_responsibility": "Analyze commits, create dynamic categories, format professional release notes",
                },
                "guidelines": [
                    "Create dynamic categories based on actual changes (not predefined templates)",
                    "Group related commits together intelligently, even if they have different message formats",
                    "Understand context beyond pattern matching (e.g., 'refactor auth' might be a breaking change)",
                    "Highlight important changes: breaking changes, security fixes, critical bugs",
                    "Analyze ALL commits regardless of conventional commit format",
                    "Explain your categorization choices to help users understand the release narrative",
                ],
                "categorization_strategy": {
                    "step1": "Read all commits first to understand the release scope",
                    "step2": "Identify major themes: What are the key areas of change?",
                    "step3": "Create relevant categories that reflect actual changes",
                    "step4": "Group intelligently: Related commits go together even if messages differ",
                    "step5": "Prioritize: Breaking changes and security updates come first",
                },
                "suggested_sections": {
                    "always_consider": [
                        "⚠️ Breaking Changes (highest priority, always show first if any exist)",
                        "🔒 Security Updates (critical security fixes)",
                        "🎉 New Features (grouped by theme/component)",
                        "🐛 Bug Fixes (separate Critical from Minor)",
                    ],
                    "conditionally_add": [
                        "⚡ Performance Improvements (if multiple performance-related commits)",
                        "📚 Documentation (if significant doc updates)",
                        "🔧 Infrastructure/DevOps (if deployment/build changes)",
                        "♿ Accessibility (if a11y improvements)",
                        "🌍 Internationalization (if i18n work)",
                        "🧪 Testing (if major test additions)",
                        "🎨 UI/UX (if interface improvements)",
                        "🔄 Refactoring (if major code restructuring)",
                    ],
                    "note": "Don't force commits into categories - create sections that make sense for THIS release",
                },
                "output_format": {
                    "format": "markdown",
                    "structure": [
                        "# {version} Release Notes",
                        "**Release Date:** {release_date}",
                        "**Previous Version:** {previous_version}",
                        "**Repository:** {repo_url}",
                        "[View Full Changelog]({compare_url})",
                        "---",
                        "## Sections (dynamic based on commits)",
                        "---",
                        "## 📊 Release Statistics",
                        "- Total Commits: {commit_count}",
                        "- Contributors: {contributor_count}",
                        "- Other relevant stats...",
                    ],
                    "pr_links": "Use [#{pr_number}]({repo_url}/pull/{pr_number}) for GitHub or [!{mr_number}]({repo_url}/-/merge_requests/{mr_number}) for GitLab",
                    "commit_links": "Use [{short_hash}]({repo_url}/commit/{full_hash})",
                    "handle_not_found": "If pr_number is 'Not Found', reference commit hash instead",
                },
                "context_understanding": {
                    "examples": [
                        {
                            "commit": "refactor: rewrite authentication system",
                            "appears_to_be": "Enhancement/Refactoring",
                            "might_actually_be": "Breaking Change if API changes",
                            "action": "Read full commit message for context, check if it mentions breaking changes or API changes",
                        },
                        {
                            "commit": "update: dependencies",
                            "appears_to_be": "Chore/Maintenance",
                            "might_actually_be": "Security Update if fixing CVEs",
                            "action": "Check if commit mentions security, CVE, vulnerability",
                        },
                        {
                            "commit": "improve: performance",
                            "appears_to_be": "Enhancement",
                            "might_actually_be": "Critical Fix if resolving timeouts/crashes",
                            "action": "Look for context about severity in commit body",
                        },
                    ],
                    "tip": "Always read the full commit message (not just first line) for context",
                },
                "best_practices": [
                    "Lead with impact: Breaking changes and security updates come first",
                    "Group related changes: Create subsections for related features",
                    "Provide context: Explain WHY categories exist, what they mean to users",
                    "Be comprehensive: Don't skip commits that don't fit conventional formats",
                    "Be concise: Users want to understand changes quickly",
                    "Link to details: Use PR/MR numbers and commit links for more context",
                ],
            },
            "message": f"Successfully fetched {len(commits)} commits for AI processing",
        }

    except Exception as e:
        logger.error(f"Error in release notes tool: {e}")
        return {
            "status": "error",
            "error": str(e),
            "message": "Failed to fetch release notes data",
        }
