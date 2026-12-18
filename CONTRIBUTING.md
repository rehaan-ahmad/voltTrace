# Development and release workflow

Use a short-lived branch for one change. Keep raw experiments and generated runs outside commits. Put the rationale, tested data split and limitations in the pull request.

```bash
git switch -c experiment/observer-noise
python -m pip install -e . ruff
ruff check --select E4,E7,E9,F,I volttrace tests scripts
python -m unittest discover -s tests -v
python -m volttrace demo --seconds 120
```

One format integration test is skipped unless the verified data cache is present. Changes to dynamics or scores should also pass the [full reproduction workflow](docs/REPRODUCE.md). Explain intentional score changes and retain the old release for comparison. Avoid tuning against test runs. Add a fresh validation split for parameter sweeps.

The included GitHub Actions job targets Python 3.11, 3.12 and 3.13 on Linux. It uses synthetic data, runs the offline tests and uploads a demo report artifact. Its presence does not establish a passing remote CI run.

## Git and GitHub

The release package contains a portable Git bundle alongside a source snapshot. From the extracted parent directory, restore history with the commands below. The new destination must not already exist.

```bash
git clone volttrace.bundle volttrace-work
cd volttrace-work
git remote remove origin
git log --oneline --decorate
git tag --list
git fsck --full
```

The removed remote is the local bundle path. Add a new GitHub remote only after creating an empty repository in your chosen account. No credentials are stored in this release. Replace OWNER before running these optional publication commands.

```bash
git remote add origin https://github.com/OWNER/volttrace.git
git push -u origin main
git push origin v1.0.0
```

Review repository visibility and choose an appropriate code license before inviting reuse. Keep source attribution with the research documentation. Review dataset redistribution terms before posting any dashboard containing source samples. Use semantic versions for future tags. Record model, benchmark and data changes in [CHANGELOG.md](CHANGELOG.md).

## Deploy the simulator on Vercel

Import the GitHub repository with the root directory set to `./` and the framework preset set to **Other**. Leave the install, build and output overrides disabled so Vercel uses `vercel.json`. No environment variables or experimental datasets are required.

The build generates `runs/site/index.html` and `runs/site/simulator.html` from simulated data. After deployment, open the homepage, select **Sensor loss**, and confirm that `/simulator.html#dropout` opens the dropout scenario. Select **VoltTrace** to return home.
