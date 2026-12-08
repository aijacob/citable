# Releasing

1. Bump `VERSION` in `skills/citable/scripts/citable.py`, `version` in `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` and `skills/citable/SKILL.md`, and add a CHANGELOG entry.
2. Run the tests: `python -m unittest discover -s tests -v`.
3. Build the claude.ai upload package from the repo root:
   - macOS/Linux: `cd skills && zip -r ../citable.skill citable -x "*/__pycache__/*" && cd ..`
   - Windows PowerShell: `Compress-Archive -Path skills\citable -DestinationPath citable.zip; Rename-Item citable.zip citable.skill`
4. Push `main`, then wait for CI to go green on it.
5. Draft a GitHub release, create the new `vX.Y.Z` tag on `main` from the release form, and attach `citable.skill`.
6. Update the `uses: aijacob/citable@vX.Y.Z` example in the README. To list the Action on GitHub Marketplace, tick "Publish this Action to the GitHub Marketplace" on the release form (requires `action.yml` at the root, which it is).
