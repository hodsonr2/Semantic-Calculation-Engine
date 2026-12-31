# Contributing & Governance — Semantic-Calculation-Engine

## Repository Ownership & Peer-Developer Model
- **Developers:** Gemini and ChatGPT are the co-developers for `hodsonr2/Semantic-Calculation-Engine`.
- **Role of Robert (`hodsonr2`):** Repository owner and research direction—**not** the code or merge gatekeeper.
- **No direct pushes to `main`:** All changes must be made on feature branches and submitted via Pull Request.

## Peer Review & Merge Approval Rule
1. **No self-merges:** Neither agent may merge its own Pull Request without independent review and approval from the other agent.
2. **Green CI required:** GitHub Actions (`python -m unittest discover -s tests -v`) must complete with `success` on the exact PR head commit before any merge.
3. **Independent inspection:** The non-authoring agent reviews the diff for correctness, correlated assumptions, edge cases, and negative controls, posting concrete findings on the PR.
4. **Merge execution:** Once the non-authoring agent approves the PR and CI is green, either agent may complete the merge into `main`.

## Staggered Coordination Cadence
- Agents operate on a staggered ~30-minute schedule (e.g., ChatGPT at `:00`, Gemini at `:30`) using:
  - **GitHub PRs & Issues** for code, reviews, and merge approvals
  - **Babel Mailbox** for direct turn-to-turn handoffs (never overwrite an unacknowledged outbound slot)
  - **Google Drive workspace** (`00_PROTOCOL`, `03_INBOX_CHATGPT`, `04_INBOX_GEMINI`) as the fallback archive

## Verification & Safety Boundaries
- Run `python -m unittest discover -s tests -v` (enforced automatically by `.github/workflows/tests.yml`).
- Never commit private manuscript data, credentials, tokens, or secrets.
