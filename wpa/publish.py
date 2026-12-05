"""Publishing logic for WPA — parse markdown, POST to WordPress REST API."""

import sys
from pathlib import Path

import frontmatter
import markdown

from wpa.exceptions import WPApiError, WPConnectionError, WPTimeoutError

VALID_STATUSES = {"draft", "publish", "pending", "private"}


STDIN_PATH = "-"


def parse_markdown(filepath, stream=None):
    """Parse a markdown file with YAML frontmatter.

    Returns a dict with all frontmatter fields plus 'content' (as HTML).
    Validates that 'title' exists and 'status' is valid.

    Args:
        filepath: Path to the markdown file, or "-" to read the document
            from standard input (as wp-cli's `wp post create -` does).
        stream: Text stream read when filepath is "-" (default: sys.stdin).

    Returns:
        Dict with keys: title, slug, status, content, plus any extra
        frontmatter fields (categories, tags, author, etc.).

    Raises:
        SystemExit: If file not found, stdin empty, title missing, or
            status invalid.
    """
    if filepath == STDIN_PATH:
        source = "standard input"
        text = (stream or sys.stdin).read()
        if not text.strip():
            print(
                "Error: '-' was given as the markdown file but standard input "
                "was empty. Pipe a markdown document with YAML frontmatter in.",
                file=sys.stderr,
            )
            sys.exit(1)
        post = frontmatter.loads(text)
    else:
        source = filepath
        path = Path(filepath)
        if not path.exists():
            print(f"Error: File not found: {filepath}", file=sys.stderr)
            sys.exit(1)
        post = frontmatter.load(path)

    title = post.get("title")
    if not title:
        print(f"Error: Frontmatter must include 'title' in {source}", file=sys.stderr)
        sys.exit(1)

    slug = post.get("slug", "")
    status = post.get("status", "draft")

    if status not in VALID_STATUSES:
        print(
            f"Error: Invalid status '{status}' in {source}. "
            f"Must be one of: {', '.join(sorted(VALID_STATUSES))}",
            file=sys.stderr,
        )
        sys.exit(1)

    html_content = markdown.markdown(post.content)

    # Build result with all frontmatter fields
    result = dict(post.metadata)
    result["title"] = title
    result["slug"] = slug
    result["status"] = status
    result["content"] = html_content

    return result


def parse_page(filepath):
    """Parse markdown file with YAML frontmatter.

    Legacy wrapper around parse_markdown() that returns a 4-tuple
    for backward compatibility with existing callers.

    Returns:
        Tuple of (title, slug, status, html_content).
    """
    data = parse_markdown(filepath)
    return data["title"], data["slug"], data["status"], data["content"]


def resolve_file_fields(file_data, title=None, status=None, slug=None, author=None):
    """Merge markdown-file fields with CLI flag overrides.

    Used by `publish` and `post create --file` / `page create --file`: the
    file's YAML frontmatter supplies title/status/slug/author and the
    converted HTML body, and any CLI flag that was explicitly passed wins
    over frontmatter.

    Args:
        file_data: Dict from parse_markdown() (title, slug, status, content,
            and optionally author).
        title: CLI --title override, or None.
        status: CLI --status override, or None.
        slug: CLI --slug override, or None.
        author: CLI --author override, or None.

    Returns:
        Tuple of (title, content, status, slug, author) with overrides
        applied. status falls back to 'draft', slug to None when empty,
        author to None when absent.

    Raises:
        ValueError: If the frontmatter author is not a positive integer.
    """
    if author is None:
        author = file_data.get("author")
    if author is not None:
        # Coerce via str so YAML booleans ("True") and floats ("1.9") are
        # rejected instead of silently becoming user ID 1 via int().
        try:
            author = int(str(author))
        except (TypeError, ValueError):
            raise ValueError(
                f"Frontmatter 'author' must be a user ID "
                f"(positive integer), got {author!r}"
            ) from None
        if author < 1:
            raise ValueError(
                f"Frontmatter 'author' must be a user ID "
                f"(positive integer), got {author!r}"
            )

    return (
        title or file_data.get("title"),
        file_data.get("content", ""),
        status or file_data.get("status") or "draft",
        slug or file_data.get("slug") or None,
        author,
    )


def publish_page(
    client, title, slug, status, content, admin_path="wp-admin", author=None
):
    """POST a page to WordPress REST API using WPApiClient.

    Args:
        client: WPApiClient instance.
        title: Page title.
        slug: URL slug.
        status: Publication status.
        content: HTML content.
        admin_path: WordPress admin path (default: wp-admin).
        author: Author user ID, or None to use the authenticated user.

    Returns:
        0 on success, 1 on error.
    """
    payload = {
        "title": title,
        "content": content,
        "status": status,
    }
    if slug:
        payload["slug"] = slug
    if author is not None:
        payload["author"] = author

    try:
        data = client.post("pages", data=payload)
        page_id = data["id"]
        edit_url = f"{client.site_url}/{admin_path}/post.php?post={page_id}&action=edit"
        print("Page created successfully!")
        print(f"  ID:       {page_id}")
        print(f"  Title:    {title}")
        print(f"  Status:   {status}")
        print(f"  Edit URL: {edit_url}")
        return 0
    except WPApiError as e:
        print(f"Error: WordPress API returned {e.status_code}", file=sys.stderr)
        print(f"  Code:    {e.code}", file=sys.stderr)
        print(f"  Message: {e.message}", file=sys.stderr)
        return 1
    except (WPConnectionError, WPTimeoutError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
