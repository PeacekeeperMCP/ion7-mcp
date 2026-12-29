# Changelog

All notable changes to the **ion7 MCP** Visual Studio Code extension will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.2] - 2026-12-29

### Added
- Initial Visual Studio Code Marketplace release (`peacekeeper.ion7-mcp`), aligned with remote MCP server manifest `1.0.2` (`io.github.PeacekeeperMCP/ion7`).
- Desktop and Web (`vscode.dev` / `github.dev`) extension support via zero-dependency `main` and `browser` entry points (`extension.js`).
- Programmatic MCP server registration via `contributes.mcpServerDefinitionProviders` and `vscode.McpHttpServerDefinition` pointing to `https://ion7.com/mcp` (Streamable HTTP + OAuth 2.1 DCR/PKCE `S256`).
- Dedicated VS Code Marketplace `README.md`, `SUPPORT.md`, `LICENSE`, and PNG icon asset.
