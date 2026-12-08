# Releasing

1. Bump `VERSION` in `skills/citable/scripts/citable.py`, `version` in `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` and `skills/citable/SKILL.md`, and add a CHANGELOG entry.
2. Run the tests: `python -m unittest discover -s tests -v`.
3. Build the claude.ai upload package from the repo root:
   - macOS/Linux: `cd skills && zip -r ../citable.skill citable -x "*/__pycache__/*" && cd ..`
   - Windows PowerShell: `Compress-Archive -Path skills\citable -DestinationPath citable.zip; Rename-Item citable.zip citable.skill`
4. Tag and push: `git tag v1.0.0 && git tag -f v1 && git push origin v1.0.0 && git push -f origin v1`
5. Create a GitHub release for the tag and attach `citable.skill`.
6. To list the Action on GitHub Marketplace, tick "Publish this Action to the GitHub Marketplace" on the release form (requires `action.yml` at the root, which it is).
