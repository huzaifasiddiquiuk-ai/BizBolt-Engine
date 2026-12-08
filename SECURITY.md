# Security policy

Only the latest version on `main` receives fixes.

## Reporting a vulnerability

Use **Security > Report a vulnerability** on this repository. Do not open a public
issue for security problems.

## Running your own copy

- Keep all keys in GitHub secrets or n8n credentials.
- Restrict the Telegram Trigger to your chat ID, or anyone who finds the bot can
  start a run and spend your quota.
- Scripts are written by a language model from web search results. Treat them as
  untrusted input, and never place them inside a shell command.
- The n8n Code nodes can run programs on the n8n host. Run n8n in an isolated
  container.
