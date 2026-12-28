# ion7 Power

Official remote MCP server for ion7. Build, preview, and deploy full-stack Object Pascal (Free Pascal + HTMX) and PHP web apps through your AI assistant. Inspect runtimes and projects, create apps, steer builds, approve plans, ask read-only codebase questions, check live previews, and publish live URLs.

## Authentication

Uses native Streamable HTTP (`https://ion7.com/mcp`) with OAuth 2.1 (RFC 9728 + RFC 8414 + DCR + PKCE `S256`). Sign in when Kiro prompts for OAuth authorization.

## Tools

- `list_runtimes` (Read-only): List supported build stacks (such as fpc-httproute-htmx and php-htmx).
- `list_my_projects` (Read-only): List projects in your authenticated ion7 workspace.
- `get_my_project_summary` (Read-only): Read summary metadata, status, and links for a project.
- `get_build_progress` (Read-only): Inspect current build status and logs for a project.
- `get_preview` (Read-only): Retrieve the live preview URL for a project build.
- `ask_project` (Read-only, confirm — credits after free allowance): Ask read-only questions about an existing project's codebase (never modifies files; free daily allowance, then a small credit charge per answer).
- `create_project` (Write): Create or initialize a new Object Pascal or PHP web app project.
- `send_message` (Write): Steer an active app build with new instructions.
- `answer_question` (Write): Respond to a pending build or clarification prompt.
- `approve_plan` (Write (confirm)): Approve a proposed app build plan to start generation.
- `publish_project` (Write (confirm)): Publish the built web app to a live public URL.

## Safety & Support

- Always prefer read-only inspection tools before proposing writes or credit-consuming operations.
- Privacy Policy: https://ion7.com/privacy
- Terms of Service: https://ion7.com/terms
- Support: `mcp@peacekeeper.com`
