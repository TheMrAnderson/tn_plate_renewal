# Contributing to TN License Plate Renewal Reminder

Thank you for your interest in contributing! This document provides guidelines and instructions for contributing to this project.

## Getting Started

### Prerequisites

- Python 3.11 or higher
- Git
- Familiarity with Home Assistant custom integrations (helpful but not required)

### Development Setup

1. **Fork and Clone**

   ```bash
   git clone https://github.com/themranderson/tncountyrenewalreminder.git
   cd tncountyrenewalreminder
   ```

2. **Create Virtual Environment**

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

3. **Install Dependencies**

   ```bash
   pip install -r requirements-dev.txt
   ```

4. **Verify Setup**

   ```bash
   # Run tests
   pytest

   # Syntax check
   python -m py_compile custom_components/tn_plate_renewal/*.py
   ```

## Development Workflow

### Branch Strategy

- `main` - stable releases
- `develop` - integration branch for features
- `feature/*` - individual feature branches
- `bugfix/*` - bug fix branches

### Making Changes

1. **Create a feature branch**

   ```bash
   git checkout -b feature/your-feature-name
   ```

2. **Make your changes**
   - Follow existing code style
   - Add/update tests as needed
   - Update documentation

3. **Run tests locally**

   ```bash
   # Run all tests
   pytest -v

   # Run with coverage
   pytest --cov=custom_components.tn_plate_renewal --cov-report=term-missing
   ```

4. **Commit your changes**

   ```bash
   git add .
   git commit -m "feat: add feature description"
   ```

   Use [Conventional Commits](https://www.conventionalcommits.org/) format:
   - `feat:` - new feature
   - `fix:` - bug fix
   - `docs:` - documentation changes
   - `test:` - test additions/changes
   - `refactor:` - code refactoring
   - `chore:` - maintenance tasks

5. **Push and create Pull Request**

   ```bash
   git push origin feature/your-feature-name
   ```

   Then create a PR on GitHub targeting the `develop` branch.

## Code Style

### Python

- Follow [PEP 8](https://pep8.org/)
- Use type hints where appropriate
- Maximum line length: 120 characters
- Use docstrings for public functions/classes

### Example

```python
from __future__ import annotations

from typing import Any


def parse_data(html: str) -> dict[str, Any]:
    """Parse HTML response and return structured data.

    Args:
        html: Raw HTML content to parse

    Returns:
        Dictionary containing parsed data with keys:
        - status: Current renewal status
        - date: Transaction date if found
    """
    # Implementation here
    pass
```

## Testing

### Writing Tests

- Place tests in `tests/` directory
- Test file names: `test_<module>.py`
- Use descriptive test function names: `test_<what_is_tested>`

### Test Example

```python
def test_parse_plate_html_with_accepted_status():
    """Test parser correctly identifies accepted renewal status."""
    html = """
    <html>
    Transaction Date: 10/15/2025<br>
    Status: Accepted
    </html>
    """
    result = parse_plate_html(html)
    assert result["status"] == "accepted"
    assert "date" in result
```

### Running Tests

```bash
# All tests
pytest

# Specific test file
pytest tests/test_parser.py

# Specific test
pytest tests/test_parser.py::test_parse_plate_html_with_accepted_status

# With coverage report
pytest --cov=custom_components.tn_plate_renewal --cov-report=html
# Open htmlcov/index.html in browser
```

## Documentation

### Update README

If your changes affect:

- Installation steps
- Configuration options
- Features
- API/usage

Please update `README.md` accordingly.

### Code Comments

- Comment complex logic
- Explain "why" not "what"
- Keep comments up-to-date with code changes

## Pull Request Process

### Before Submitting

- [ ] All tests pass locally
- [ ] Code follows style guidelines
- [ ] New tests added for new features
- [ ] Documentation updated
- [ ] Commit messages follow Conventional Commits
- [ ] No merge conflicts with `develop`

### PR Template

When creating your PR, include:

```markdown
## Description
Brief description of changes

## Type of Change
- [ ] Bug fix (non-breaking change)
- [ ] New feature (non-breaking change)
- [ ] Breaking change (fix or feature that breaks existing functionality)
- [ ] Documentation update

## Testing
Describe how you tested your changes

## Checklist
- [ ] Tests pass locally
- [ ] Added/updated tests
- [ ] Updated documentation
- [ ] Follows code style guidelines
```

### Review Process

1. Automated CI checks run (tests, linting)
2. Maintainer reviews code
3. Address feedback if requested
4. Approval → merge to `develop`
5. Periodic releases from `develop` → `main`

## Reporting Issues

### Bug Reports

Use the bug report template and include:

- Home Assistant version
- Integration version
- Steps to reproduce
- Expected vs actual behavior
- Relevant logs (with sensitive data removed)

### Feature Requests

Describe:

- Use case / problem it solves
- Proposed solution
- Alternatives considered

## Community Guidelines

- Be respectful and inclusive
- Help others when you can
- Provide constructive feedback
- Follow the [Code of Conduct](CODE_OF_CONDUCT.md) (if present)

## Questions?

- Open a [Discussion](https://github.com/themranderson/tncountyrenewalreminder/discussions)
- Check existing [Issues](https://github.com/themranderson/tncountyrenewalreminder/issues)
- Review [README.md](README.md) and documentation

## License

By contributing, you agree that your contributions will be licensed under the same license as the project.

---

Thank you for contributing! 🎉
