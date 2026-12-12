# Dispute status service

Card dispute services for the mobile banking app, owned by the card servicing team.

Python 3.12 and FastAPI. See `AGENTS.md` for how to build, test and run it.

---

**About this repository.** This is the *governed* arm in a side-by-side experiment. It pins
governance release `v1.0.0` from [governance-releases](https://github.com/matthewbakerthompson/governance-releases) in
`.architecture/governance.lock`, and its pipeline fetches that release for the agent and runs
the pattern's checks on every pull request. The same AI coding agent got the same issue in
[dispute-status-a](https://github.com/matthewbakerthompson/dispute-status-a), which has no
governance. Issues #1 to #3 and pull requests #4 to #6 are the three counted runs. The results,
the hand review and the transcripts are in [governance-releases](https://github.com/matthewbakerthompson/governance-releases/tree/main/experiment).
This note was added after the runs.
