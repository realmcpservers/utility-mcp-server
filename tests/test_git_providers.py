"""Tests for git provider abstractions."""

from unittest.mock import Mock, patch, MagicMock
import pytest

from utility_mcp_server.src.tools.git_providers import (
    GitHubProvider,
    GitLabProvider,
    LocalGitProvider,
    get_git_provider,
)


class TestGitHubProvider:
    """Tests for GitHubProvider class."""

    @patch("utility_mcp_server.src.tools.git_providers.Github")
    def test_init_with_token(self, mock_github_class):
        """Test initialization with GitHub token."""
        mock_repo = Mock()
        mock_github = Mock()
        mock_github.get_repo.return_value = mock_repo
        mock_github_class.return_value = mock_github

        provider = GitHubProvider(
            "https://github.com/owner/repo",
            token="test_token"
        )

        assert provider.owner == "owner"
        assert provider.repo_name == "repo"
        assert provider.repo_url == "https://github.com/owner/repo"
        mock_github_class.assert_called_once_with("test_token")

    @patch("utility_mcp_server.src.tools.git_providers.Github")
    def test_validate_tag_exists(self, mock_github_class):
        """Test tag validation for existing tag."""
        mock_repo = Mock()
        mock_repo.get_git_ref.return_value = Mock()
        mock_github = Mock()
        mock_github.get_repo.return_value = mock_repo
        mock_github_class.return_value = mock_github

        provider = GitHubProvider("https://github.com/owner/repo")

        assert provider._validate_tag("v1.0.0") is True
        mock_repo.get_git_ref.assert_called_with("tags/v1.0.0")

    @patch("utility_mcp_server.src.tools.git_providers.Github")
    def test_validate_tag_not_exists(self, mock_github_class):
        """Test tag validation for non-existing tag."""
        mock_repo = Mock()
        mock_repo.get_git_ref.side_effect = Exception("Tag not found")
        mock_github = Mock()
        mock_github.get_repo.return_value = mock_repo
        mock_github_class.return_value = mock_github

        provider = GitHubProvider("https://github.com/owner/repo")

        assert provider._validate_tag("v1.0.0") is False

    @patch("utility_mcp_server.src.tools.git_providers.Github")
    def test_get_previous_tag(self, mock_github_class):
        """Test auto-detection of previous tag."""
        # Mock tags
        tag1 = Mock()
        tag1.name = "v1.0.0"
        tag2 = Mock()
        tag2.name = "v0.9.0"
        tag3 = Mock()
        tag3.name = "v0.8.0"

        mock_repo = Mock()
        mock_repo.get_tags.return_value = [tag1, tag2, tag3]
        mock_github = Mock()
        mock_github.get_repo.return_value = mock_repo
        mock_github_class.return_value = mock_github

        provider = GitHubProvider("https://github.com/owner/repo")

        prev_tag = provider._get_previous_tag("v1.0.0")
        assert prev_tag == "v0.9.0"

    @patch("utility_mcp_server.src.tools.git_providers.Github")
    def test_extract_pr_from_message(self, mock_github_class):
        """Test PR number extraction from commit message."""
        mock_repo = Mock()
        mock_github = Mock()
        mock_github.get_repo.return_value = mock_repo
        mock_github_class.return_value = mock_github

        provider = GitHubProvider("https://github.com/owner/repo")

        # Test various formats
        assert provider._extract_pr_from_message("feat: add feature (#123)") == "123"
        assert provider._extract_pr_from_message("Merge pull request #456") == "456"
        assert provider._extract_pr_from_message("PR #789: fix bug") == "789"
        assert provider._extract_pr_from_message("feat: no PR here") == "Not Found"

    @patch("utility_mcp_server.src.tools.git_providers.Github")
    def test_get_compare_url(self, mock_github_class):
        """Test compare URL generation."""
        mock_repo = Mock()
        mock_github = Mock()
        mock_github.get_repo.return_value = mock_repo
        mock_github_class.return_value = mock_github

        provider = GitHubProvider("https://github.com/owner/repo")

        url = provider.get_compare_url("v0.9.0", "v1.0.0")
        assert url == "https://github.com/owner/repo/compare/v0.9.0...v1.0.0"


class TestGitLabProvider:
    """Tests for GitLabProvider class."""

    @patch("utility_mcp_server.src.tools.git_providers.gitlab.Gitlab")
    def test_init_with_token(self, mock_gitlab_class):
        """Test initialization with GitLab token."""
        mock_project = Mock()
        mock_gitlab = Mock()
        mock_gitlab.projects.get.return_value = mock_project
        mock_gitlab_class.return_value = mock_gitlab

        provider = GitLabProvider(
            "https://gitlab.com/owner/repo",
            token="test_token"
        )

        assert provider.gitlab_url == "https://gitlab.com"
        assert provider.project_path == "owner/repo"
        mock_gitlab_class.assert_called_once_with(
            "https://gitlab.com",
            private_token="test_token"
        )

    @patch("utility_mcp_server.src.tools.git_providers.gitlab.Gitlab")
    def test_validate_tag_exists(self, mock_gitlab_class):
        """Test tag validation for existing tag."""
        mock_tag = Mock()
        mock_project = Mock()
        mock_project.tags.get.return_value = mock_tag
        mock_gitlab = Mock()
        mock_gitlab.projects.get.return_value = mock_project
        mock_gitlab_class.return_value = mock_gitlab

        provider = GitLabProvider("https://gitlab.com/owner/repo")

        assert provider._validate_tag("v1.0.0") is True
        mock_project.tags.get.assert_called_with("v1.0.0")

    @patch("utility_mcp_server.src.tools.git_providers.gitlab.Gitlab")
    def test_extract_mr_from_message(self, mock_gitlab_class):
        """Test MR number extraction from commit message."""
        mock_project = Mock()
        mock_gitlab = Mock()
        mock_gitlab.projects.get.return_value = mock_project
        mock_gitlab_class.return_value = mock_gitlab

        provider = GitLabProvider("https://gitlab.com/owner/repo")

        # Test various formats
        assert provider._extract_mr_from_message("feat: add feature (!123)") == "123"
        assert provider._extract_mr_from_message("Merge request !456") == "456"
        assert provider._extract_mr_from_message("MR !789: fix bug") == "789"
        assert provider._extract_mr_from_message("feat: no MR here") == "Not Found"

    @patch("utility_mcp_server.src.tools.git_providers.gitlab.Gitlab")
    def test_get_compare_url(self, mock_gitlab_class):
        """Test compare URL generation."""
        mock_project = Mock()
        mock_gitlab = Mock()
        mock_gitlab.projects.get.return_value = mock_project
        mock_gitlab_class.return_value = mock_gitlab

        provider = GitLabProvider("https://gitlab.com/owner/repo")

        url = provider.get_compare_url("v0.9.0", "v1.0.0")
        assert url == "https://gitlab.com/owner/repo/-/compare/v0.9.0...v1.0.0"


class TestLocalGitProvider:
    """Tests for LocalGitProvider class."""

    def test_init(self):
        """Test initialization."""
        provider = LocalGitProvider("/path/to/repo")
        assert provider.repo_path == "/path/to/repo"

    @patch("utility_mcp_server.src.tools.git_providers.subprocess.run")
    def test_validate_tag_exists(self, mock_run):
        """Test tag validation for existing tag."""
        mock_run.return_value = Mock(returncode=0)

        provider = LocalGitProvider("/path/to/repo")

        assert provider._validate_tag("v1.0.0") is True
        mock_run.assert_called_once()

    @patch("utility_mcp_server.src.tools.git_providers.subprocess.run")
    def test_validate_tag_not_exists(self, mock_run):
        """Test tag validation for non-existing tag."""
        from subprocess import CalledProcessError
        mock_run.side_effect = CalledProcessError(1, "git")

        provider = LocalGitProvider("/path/to/repo")

        assert provider._validate_tag("v1.0.0") is False

    @patch("utility_mcp_server.src.tools.git_providers.subprocess.run")
    def test_get_previous_tag(self, mock_run):
        """Test auto-detection of previous tag."""
        mock_run.return_value = Mock(
            stdout="v1.0.0\nv0.9.0\nv0.8.0\n",
            returncode=0
        )

        provider = LocalGitProvider("/path/to/repo")

        prev_tag = provider._get_previous_tag("v1.0.0")
        assert prev_tag == "v0.9.0"

    @patch("utility_mcp_server.src.tools.git_providers.subprocess.run")
    def test_fetch_commits(self, mock_run):
        """Test fetching commits between tags."""
        # Mock tag validation
        mock_run.side_effect = [
            Mock(returncode=0),  # validate to_tag
            Mock(stdout="v1.0.0\nv0.9.0\n", returncode=0),  # get_previous_tag
            Mock(returncode=0),  # validate from_tag
            Mock(  # fetch commits
                stdout="abc123|feat: add feature|Author|2024-01-01\n",
                returncode=0
            )
        ]

        provider = LocalGitProvider("/path/to/repo")

        commits = provider.fetch_commits(None, "v1.0.0")

        assert len(commits) == 1
        assert commits[0]["hash"] == "abc123"
        assert commits[0]["message"] == "feat: add feature"
        assert commits[0]["author"] == "Author"
        assert commits[0]["date"] == "2024-01-01"
        assert commits[0]["pr_number"] == "Not Found"

    def test_get_compare_url(self):
        """Test compare URL returns empty for local repos."""
        provider = LocalGitProvider("/path/to/repo")
        url = provider.get_compare_url("v0.9.0", "v1.0.0")
        assert url == ""


class TestGetGitProvider:
    """Tests for get_git_provider factory function."""

    @patch("utility_mcp_server.src.tools.git_providers.GitHubProvider")
    def test_github_provider(self, mock_provider):
        """Test GitHub provider selection."""
        provider = get_git_provider(
            repo_url="https://github.com/owner/repo",
            github_token="token"
        )

        mock_provider.assert_called_once_with(
            "https://github.com/owner/repo",
            "token"
        )

    @patch("utility_mcp_server.src.tools.git_providers.GitLabProvider")
    def test_gitlab_provider(self, mock_provider):
        """Test GitLab provider selection."""
        provider = get_git_provider(
            repo_url="https://gitlab.com/owner/repo",
            gitlab_token="token"
        )

        mock_provider.assert_called_once_with(
            "https://gitlab.com/owner/repo",
            "token"
        )

    @patch("utility_mcp_server.src.tools.git_providers.LocalGitProvider")
    def test_local_provider(self, mock_provider):
        """Test local provider selection."""
        provider = get_git_provider(repo_path="/path/to/repo")

        mock_provider.assert_called_once_with("/path/to/repo")

    def test_no_provider_error(self):
        """Test error when no provider can be determined."""
        with pytest.raises(ValueError, match="Must provide either repo_url or repo_path"):
            get_git_provider()

    def test_unsupported_provider_error(self):
        """Test error for unsupported git hosting service."""
        with pytest.raises(ValueError, match="Unsupported git hosting service"):
            get_git_provider(repo_url="https://bitbucket.org/owner/repo")
