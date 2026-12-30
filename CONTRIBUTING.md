# Contributing to Block Administrator

Thank you for considering a contribution. This document explains how to set up the app, test a change and open a pull request.

## Setting Up Development Environment

### Prerequisites
- Python 3.14
- Node.js 24
- MariaDB 10.6 or later
- Redis
- [Frappe Bench](https://github.com/frappe/bench)

### Local setup
1. Fork the repository.
2. Create a bench with Frappe 15:
   ```
   bench init --frappe-branch version-15 frappe-bench
   cd frappe-bench
   ```
3. Get the app from your fork:
   ```
   bench get-app https://github.com/your-username/block_administrator.git --branch version-15
   ```
4. Create a test site and install the app:
   ```
   bench new-site test-site.localhost
   bench --site test-site.localhost install-app block_administrator
   ```

## Coding Guidelines

- Use Frappe's own hooks and functions. Do not monkey patch the framework.
- Run `pre-commit run --all-files` before you push. It formats the code with Ruff and runs Frappe's Semgrep rules.
- Give each public function a docstring that says why it is there.

## Pull Request Process

1. Create a new branch for your feature or bugfix:
   ```
   git checkout -b feature-name
   ```
2. Make your changes and commit them with clear, descriptive messages
3. Push your branch to your fork:
   ```
   git push origin feature-name
   ```
4. Create a pull request against the upstream repository
5. Ensure your PR description clearly describes the problem and solution

## Commit Guidelines
- Use clear, descriptive commit messages
- Reference issue numbers in commit messages when applicable
- Keep commits focused on single changes when possible
- Format: `[type]: Short description (#issue)` where type can be feat, fix, docs, etc.

## Testing

Before submitting your PR, ensure:
1. All tests pass: `bench --site test-site.localhost run-tests --app block_administrator`. Allow tests on that site first with `bench --site test-site.localhost set-config allow_tests true`.
2. New features have tests.
3. Bug fixes have a test that fails without the fix.

## Documentation

- Update documentation for any changed functionality
- Document new features thoroughly
- Update README if necessary
- Use clear language and provide examples where appropriate

## Communication

- For issues or feature requests, use the GitHub Issues page
- Join the Frappe community forum for discussions

## License

By contributing to this project, you agree that your contributions will be licensed under the project's [GNU General Public License v3.0](LICENSE).

Thank you for your contributions!
