"""Tests for the release notes generation tool."""

from unittest.mock import Mock, patch
import pytest

from utility_mcp_server.src.tools.release_notes_tool import generate_release_notes


class TestGenerateReleaseNotes:
    """Tests for generate_release_notes function."""

    @pytest.mark.asyncio
    @patch("utility_mcp_server.src.tools.release_notes_tool.get_git_provider")
    async def test_generate_release_notes_success(self, mock_get_provider):
        """Test successful release notes generation."""
        # Mock provider
        mock_provider = Mock()
        mock_provider.__class__.__name__ = "GitHubProvider"
        mock_provider.fetch_commits.return_value = [
            {
                "hash": "abc123",
                "message": "feat: add new feature",
                "author": "John Doe",
                "date": "2024-01-01",
                "pr_number": "123",
            },
            {
                "hash": "def456",
                "message": "fix: bug fix",
                "author": "Jane Smith",
                "date": "2024-01-02",
                "pr_number": "124",
            },
        ]
        mock_provider.get_compare_url.return_value = (
            "https://github.com/owner/repo/compare/v0.9.0...v1.0.0"
        )
        mock_get_provider.return_value = mock_provider

        result = await generate_release_notes(
            version="v1.0.0",
            previous_version="v0.9.0",
            repo_url="https://github.com/owner/repo",
        )

        assert result["status"] == "success"
        assert result["operation"] == "fetch_commits"
        assert result["data"]["version"] == "v1.0.0"
        assert result["data"]["previous_version"] == "v0.9.0"
        assert result["data"]["commit_count"] == 2
        assert len(result["data"]["commits"]) == 2
        assert result["data"]["commits"][0]["hash"] == "abc123"
        assert result["data"]["commits"][1]["hash"] == "def456"
        assert result["data"]["metadata"]["provider"] == "GitHubProvider"

        # Verify ai_instructions are included
        assert "ai_instructions" in result
        assert result["ai_instructions"]["role"] == "release_notes_categorizer"
        assert "guidelines" in result["ai_instructions"]
        assert "categorization_strategy" in result["ai_instructions"]
        assert "suggested_sections" in result["ai_instructions"]

    @pytest.mark.asyncio
    @patch("utility_mcp_server.src.tools.release_notes_tool.get_git_provider")
    async def test_generate_release_notes_no_version(self, mock_get_provider):
        """Test error when version is not provided."""
        result = await generate_release_notes(
            version="", repo_url="https://github.com/owner/repo"
        )

        assert result["status"] == "error"
        assert "Version is required" in result["error"]

    @pytest.mark.asyncio
    @patch("utility_mcp_server.src.tools.release_notes_tool.get_git_provider")
    async def test_generate_release_notes_no_commits(self, mock_get_provider):
        """Test when no commits are found between tags."""
        mock_provider = Mock()
        mock_provider.fetch_commits.return_value = []
        mock_get_provider.return_value = mock_provider

        result = await generate_release_notes(
            version="v1.0.0",
            previous_version="v0.9.0",
            repo_url="https://github.com/owner/repo",
        )

        assert result["status"] == "error"
        assert "No commits found" in result["error"]

    @pytest.mark.asyncio
    @patch("utility_mcp_server.src.tools.release_notes_tool.get_git_provider")
    async def test_generate_release_notes_with_github(self, mock_get_provider):
        """Test release notes generation with GitHub."""
        mock_provider = Mock()
        mock_provider.__class__.__name__ = "GitHubProvider"
        mock_provider.fetch_commits.return_value = [
            {
                "hash": "abc123",
                "message": "feat: GitHub feature",
                "author": "Author",
                "date": "2024-01-01",
                "pr_number": "42",
            }
        ]
        mock_provider.get_compare_url.return_value = (
            "https://github.com/owner/repo/compare/v0.9.0...v1.0.0"
        )
        mock_get_provider.return_value = mock_provider

        result = await generate_release_notes(
            version="v1.0.0",
            previous_version="v0.9.0",
            repo_url="https://github.com/owner/repo",
            github_token="test_token",
        )

        assert result["status"] == "success"
        assert result["data"]["commits"][0]["pr_number"] == "42"
        mock_get_provider.assert_called_once_with(
            repo_url="https://github.com/owner/repo",
            repo_path=None,
            github_token="test_token",
            gitlab_token=None,
        )

    @pytest.mark.asyncio
    @patch("utility_mcp_server.src.tools.release_notes_tool.get_git_provider")
    async def test_generate_release_notes_with_gitlab(self, mock_get_provider):
        """Test release notes generation with GitLab."""
        mock_provider = Mock()
        mock_provider.__class__.__name__ = "GitLabProvider"
        mock_provider.fetch_commits.return_value = [
            {
                "hash": "abc123",
                "message": "feat: GitLab feature",
                "author": "Author",
                "date": "2024-01-01",
                "pr_number": "21",
            }
        ]
        mock_provider.get_compare_url.return_value = (
            "https://gitlab.com/owner/repo/-/compare/v0.9.0...v1.0.0"
        )
        mock_get_provider.return_value = mock_provider

        result = await generate_release_notes(
            version="v1.0.0",
            previous_version="v0.9.0",
            repo_url="https://gitlab.com/owner/repo",
            gitlab_token="test_token",
        )

        assert result["status"] == "success"
        assert result["data"]["commits"][0]["pr_number"] == "21"
        mock_get_provider.assert_called_once_with(
            repo_url="https://gitlab.com/owner/repo",
            repo_path=None,
            github_token=None,
            gitlab_token="test_token",
        )

    @pytest.mark.asyncio
    @patch("utility_mcp_server.src.tools.release_notes_tool.get_git_provider")
    async def test_generate_release_notes_with_local_repo(self, mock_get_provider):
        """Test release notes generation with local repository."""
        mock_provider = Mock()
        mock_provider.__class__.__name__ = "LocalGitProvider"
        mock_provider.fetch_commits.return_value = [
            {
                "hash": "abc123",
                "message": "feat: local feature",
                "author": "Author",
                "date": "2024-01-01",
                "pr_number": "Not Found",
            }
        ]
        mock_provider.get_compare_url.return_value = ""
        mock_get_provider.return_value = mock_provider

        result = await generate_release_notes(
            version="v1.0.0", previous_version="v0.9.0", repo_path="/path/to/repo"
        )

        assert result["status"] == "success"
        assert result["data"]["commits"][0]["pr_number"] == "Not Found"
        mock_get_provider.assert_called_once_with(
            repo_url=None,
            repo_path="/path/to/repo",
            github_token=None,
            gitlab_token=None,
        )

    @pytest.mark.asyncio
    @patch("utility_mcp_server.src.tools.release_notes_tool.get_git_provider")
    async def test_generate_release_notes_auto_previous_version(
        self, mock_get_provider
    ):
        """Test auto-detection of previous version."""
        mock_provider = Mock()
        mock_provider.__class__.__name__ = "GitHubProvider"
        mock_provider.fetch_commits.return_value = [
            {
                "hash": "abc123",
                "message": "feat: feature",
                "author": "Author",
                "date": "2024-01-01",
                "pr_number": "123",
            }
        ]
        mock_get_provider.return_value = mock_provider

        result = await generate_release_notes(
            version="v1.0.0", repo_url="https://github.com/owner/repo"
        )

        assert result["status"] == "success"
        assert result["data"]["previous_version"] == "auto-detected"
        # Provider's fetch_commits should be called with None as from_tag
        mock_provider.fetch_commits.assert_called_once_with(None, "v1.0.0")

    @pytest.mark.asyncio
    @patch("utility_mcp_server.src.tools.release_notes_tool.get_git_provider")
    async def test_generate_release_notes_with_custom_date(self, mock_get_provider):
        """Test release notes generation with custom release date."""
        mock_provider = Mock()
        mock_provider.__class__.__name__ = "GitHubProvider"
        mock_provider.fetch_commits.return_value = [
            {
                "hash": "abc123",
                "message": "feat: feature",
                "author": "Author",
                "date": "2024-01-01",
                "pr_number": "123",
            }
        ]
        mock_get_provider.return_value = mock_provider

        result = await generate_release_notes(
            version="v1.0.0",
            previous_version="v0.9.0",
            repo_url="https://github.com/owner/repo",
            release_date="2024-12-25",
        )

        assert result["status"] == "success"
        assert result["data"]["release_date"] == "2024-12-25"

    @pytest.mark.asyncio
    @patch("utility_mcp_server.src.tools.release_notes_tool.get_git_provider")
    async def test_generate_release_notes_provider_error(self, mock_get_provider):
        """Test error handling when provider fails."""
        mock_get_provider.side_effect = Exception("Provider initialization failed")

        result = await generate_release_notes(
            version="v1.0.0", repo_url="https://github.com/owner/repo"
        )

        assert result["status"] == "error"
        assert "Provider initialization failed" in result["error"]
