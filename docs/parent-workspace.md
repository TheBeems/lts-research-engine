# Parent workspace routing template

Replace PRIVATE_PROJECT and ENGINE_CHECKOUT with verified local paths in the private parent instructions. Confirm the trusted interpreter separately. Keep these bindings out of shared Git.

- For “Start LTS research” open PRIVATE_PROJECT, read its AGENTS.md and follow $lts-research there.
- For “Work on LTS <exact ID or path>” use the same project and pass the exact target through readiness and startup. Never substitute discovery.
- For engine development use ENGINE_CHECKOUT/DEVELOPER.md.
- For installation, repair or a missing project use ENGINE_CHECKOUT/.agents/skills/lts-install/SKILL.md. Stop after verification.
- Use the parent's Node.js research tools only for explicitly requested legacy work. Never use them as a fallback.

If a binding is missing or ambiguous, resolve it with the operator. Do not search unrelated directories or historical reports.
