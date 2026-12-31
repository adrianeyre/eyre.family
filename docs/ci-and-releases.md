# CI and releases

[Back to the README](../README.md)

| Workflow     | Runs on          | What it does                                                    |
| ------------ | ---------------- | --------------------------------------------------------------- |
| `ci.yml`     | Pull requests    | Calls `checks.yml`                                              |
| `deploy.yml` | Merges to `main` | Calls `checks.yml`, then releases, builds and publishes         |
| `checks.yml` | Called by both   | Formatting, lint, types and three browsers, each in its own job |

The jobs in `checks.yml` run side by side, so the whole takes as long as the slowest. Every action is
pinned to a commit.

If you protect `main`, ask for the check called "All checks passed".

## Releases

[semantic-release](https://semantic-release.org) runs after every merge to `main`. It reads the
commit messages since the last release and:

1. chooses the next version
2. updates `CHANGELOG.md` and the version in `package.json`, and commits them
3. tags the commit, and makes a GitHub release

The site is then built from that commit, so its footer shows the new version. The first release is
1.0.0.

Write commit messages as [Conventional Commits](https://www.conventionalcommits.org):

| Message       | Release                            |
| ------------- | ---------------------------------- |
| `fix: …`      | Patch, such as 1.0.1               |
| `feat: …`     | Minor, such as 1.1.0               |
| `feat!: …`    | Major, such as 2.0.0               |
| Anything else | None, though the site is published |

When a pull request is squashed, its title becomes the message.

## The domain

The site is published by GitHub Pages. In the repository's settings, under Pages, the source is
"GitHub Actions" and the custom domain is `eyre.family`. The domain's DNS has to point at
[GitHub's addresses](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site#configuring-an-apex-domain).
Turn on "Enforce HTTPS" there once GitHub has issued the certificate.
