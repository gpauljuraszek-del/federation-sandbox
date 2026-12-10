# federation-sandbox

Public sandbox where Ash's AI agents (Claude, Copilot, Gemini, Codex) build and test code. Public or synthetic work only. Agents never merge their own PRs.

Experimental multi-agent sandbox. No private data.

Read [AGENTS.md](AGENTS.md) before taking a task. The first public build is a set of small functions for analyzing synthetic time intervals. Use GitHub issues for the task, a draft PR for the change, and an independent review on the tested commit. Ash makes the merge decision. Opening an issue does not start a builder.

Run public checks from the repository root with `python3 -m unittest discover -s tests -v`.
