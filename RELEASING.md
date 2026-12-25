# Releasing xlbook

## GitHub Actions

The workflows in `.github/workflows/` run the test suite on Windows with Python 3.11–3.14. Windows runners are used because the tests create wxPython windows. The release workflow reuses these tests and builds the wheel and source distribution once; it verifies the metadata, archive contents, and an isolated wheel installation before passing the same artifacts to the publishing jobs.

- `CI` runs on every branch push and pull request.
- Manually run `Release` with **Actions → Release → Run workflow** to publish to TestPyPI.
- Pushing a `v<major>.<minor>.<patch>` tag with three numeric sections runs tests and the build, publishes to PyPI, then creates a GitHub Release with the verified distributions attached.

The version is read from `xlbook/__init__.py` without importing the package (which initializes wx). A release tag such as `v0.7.3` must exactly match `__version__ == '0.7.3'`. For a tag release, the workflow uses only the matching `CHANGELOG.md` section as the GitHub Release text, without its version heading; a missing, duplicated, or empty section stops the build before any PyPI upload. TestPyPI runs do not create tags or publish to PyPI.

## One-time repository setup

Follow the [GitHub, TestPyPI and PyPI setup checklist (German)](GITHUB_PYPI_SETUP.md) for the exact settings and a first test upload.

Configure Trusted Publishing (OIDC) instead of storing PyPI API tokens in GitHub:

1. In the GitHub repository, create environments named exactly `testpypi` and `pypi`. Restrict `testpypi` deployments to the default branch and `pypi` deployments to tags matching `v[0-9]*.[0-9]*.[0-9]*`. Add required reviewers to `pypi` if production publication should require approval. Protect the same tag pattern with a repository ruleset and limit who may create release tags. These GitHub settings use `fnmatch`, so the pattern is an approximation; the workflow filter accepts only `v[0-9]+.[0-9]+.[0-9]+` and checks that the tag exactly matches the package version.
2. In TestPyPI, configure a trusted publisher for owner `topic2k`, repository `xlbook`, workflow `release.yml`, environment `testpypi`. Use **Manage → Publishing** for an existing project or a pending publisher under **Account settings → Publishing** for a new project.
3. Configure the equivalent trusted publisher on PyPI, using environment `pypi`.
4. Keep Actions workflow permissions read-only by default. The workflows grant `id-token: write` only to the relevant publish job and `contents: write` only to the GitHub Release job.

No `UV_PUBLISH_TOKEN` GitHub secret is needed. The GitHub environment names, workflow filename, repository owner, and repository name must match the Trusted Publisher settings exactly.

## Release procedure

1. Update `__version__` in `xlbook/__init__.py` and add a non-empty changelog entry headed `## [<version>]` (optionally followed by ` - YYYY-MM-DD`), for example `## [0.7.3] - 2026-12-25`. The workflow copies the entry body up to the next level-two heading into the GitHub Release; it omits the version heading and does not append generated release notes. Use a new version that has not already been published to the corresponding index; PyPI does not allow replacing an existing release file.
2. Run the tests and package build locally:

   ```powershell
   uv sync --locked --group dev
   uv run --locked pytest
   uv build
   uvx --from twine twine check (Get-ChildItem dist -File | Where-Object { $_.Extension -eq ".whl" -or $_.Name.EndsWith(".tar.gz") } | ForEach-Object { $_.FullName })
   ```

3. Optionally run `Release` manually on the default branch to upload to TestPyPI. For a smoke test, run these commands from the repository root on Windows with a fresh environment. Replace `0.7.3` with the uploaded version. Install dependencies from PyPI and only the `xlbook` wheel from TestPyPI:

   ```powershell
   uv venv --python 3.11 .venv-testpypi
   $python = '.\.venv-testpypi\Scripts\python.exe'
   uv pip install --python $python --index-url https://pypi.org/simple/ -r pyproject.toml
   uv pip install --python $python --index-url https://test.pypi.org/simple/ --no-deps --only-binary=:all: xlbook==0.7.3
   & $python -I -c "import xlbook; print(xlbook.__version__, xlbook.__file__)"
   ```

   Check that the version matches and the import comes from `.venv-testpypi`, not the source checkout.

4. After confirming the candidate, push a matching version tag from the tested commit:

   ```powershell
   git tag v0.7.3
   git push origin v0.7.3
   ```

   This is the production release trigger. CI runs again, checks the tag against the package version and validates the changelog entry, then publishes the newly built and verified files to PyPI before creating the GitHub Release with that entry as its text.

## Local helper

`release.ps1` runs tests and builds both distributions. By default, and with `-BuildOnly`, it does not upload anything. `-TestPyPI` is an optional local upload that requires `$env:UV_PUBLISH_TOKEN`; it never creates or pushes a Git tag. Prefer the GitHub Actions manual run for TestPyPI so the tested artifact and audit trail remain in the workflow.

```powershell
.\release.ps1
.\release.ps1 -BuildOnly
.\release.ps1 -TestPyPI
```

Do not push a release tag immediately after a local TestPyPI upload as a way to trigger a second upload. Only push a `v<version>` tag when the version is ready for production PyPI.
