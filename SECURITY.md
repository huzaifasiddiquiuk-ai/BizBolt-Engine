# Security policy

Security fixes are maintained on `main`. Use GitHub's private vulnerability
reporting to share the affected version, impact, and a sanitized reproduction.
If private reporting is unavailable, contact the maintainer through GitHub
to arrange a private channel. [Report a vulnerability](https://github.com/huzaifasiddiquiuk-ai/BizBolt-Engine/security/advisories/new)

## Cloud and media handling

- Store OAuth client JSON, refresh tokens, and webhook URLs in secret storage.
  Keep n8n credentials scoped to their providers and the dispatch token scoped
  to one repository. Configure the Telegram allowlist before enabling the trigger.
- Keep uploads private while verifying a deployment. Enable cleanup only for
  working assets you are prepared to move to Drive Trash.
- Use a dedicated n8n worker with restricted access to the host and isolated
  credentials. Its Code nodes invoke FFmpeg and Edge TTS using argument lists
  and per-execution temporary directories.
- Keep FFmpeg, libass, font libraries, and dependencies patched. Use trusted
  fonts and restrict access to private inputs and temporary directories.
- Review ambiguous YouTube attempts in Studio before retrying. Preserve
  pending videos when investigating upload failures.
