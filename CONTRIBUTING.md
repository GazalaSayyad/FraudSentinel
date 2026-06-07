# Contributing to FraudSentinel

Thank you for your interest in contributing to FraudSentinel! This project is open source under the **MIT License** and welcomes contributions from the community.

---

## 🚀 How to Contribute

### 1. Report Issues

Found a bug or have a feature request? 
- Open an [GitHub Issue](../../issues) with a clear title and description
- Include steps to reproduce (for bugs)
- Mention your environment (OS, Python version, etc.)

### 2. Submit a Pull Request

**Before you start:**
- Fork the repository
- Create a feature branch: `git checkout -b feature/your-feature-name`
- Make your changes
- Ensure no secrets are committed (check `.env*` in `.gitignore`)

**Code Standards:**
- Follow PEP 8 for Python code
- Add docstrings to functions and classes
- Write tests for new features
- Update documentation if needed

**Before pushing:**
```bash
# Check for secrets
git diff --cached | grep -i "api_key\|password\|token"

# Verify .gitignore excludes .env
cat .gitignore | grep -E "\.env|secrets"

# Format code (optional but appreciated)
black . --line-length=100
pylint agents/ orchestrator/ mcp_elastic_server/
```

**Commit Message Format:**
```
[Type] Brief description

Optional detailed explanation of changes.

- Change 1
- Change 2
```

**Types:** `feat`, `fix`, `docs`, `refactor`, `test`, `chore`

### 3. Development Workflow

```bash
# Clone and setup
git clone https://github.com/your-org/fraudsentinel.git
cd fraudsentinel

# Create virtual environment
python -m venv venv
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run local tests
python demo.py

# Make your changes
# Test thoroughly
# Commit and push
```

---

## 📋 Code of Conduct

- Be respectful and inclusive
- Provide constructive feedback
- No harassment, discrimination, or abuse
- Report violations to maintainers

---

## 🏗️ Project Structure

- **agents/** — Fraud detection agents
- **orchestrator/** — Root orchestration agent
- **mcp_elastic_server/** — Elasticsearch MCP server
- **shared/** — Shared utilities
- **frontend/** — Dashboard UI
- **setup/** — Elasticsearch setup
- **demo.py** — Local test script

---

## 🔐 Security Considerations

- Never commit `.env` files or API keys
- Use Google Secret Manager for credentials
- Sanitize user input
- Review security implications of PRs
- Report security vulnerabilities privately (don't open public issues)

---

## 📚 Documentation

When contributing:
- Update README.md if you change setup/installation
- Add docstrings to new functions
- Update deploy.md if you change deployment process
- Include examples in PR description

---

## 🧪 Testing

```bash
# Run demo scenarios
python demo.py

# Test specific agent
python -c "from agents.transaction_sentinel.agent import transaction_sentinel; print(transaction_sentinel)"

# Query Elasticsearch
python -c "from shared.es_client import es; print(es.info())"
```

---

## 📝 License

By contributing to this project, you agree that your contributions will be licensed under the **MIT License**. See [LICENSE](LICENSE) for details.

---

## 🤝 Recognition

Contributors will be recognized in:
- Project README
- Release notes
- GitHub contributors page

---

## 📞 Questions?

- Check existing [GitHub Issues](../../issues) and [Discussions](../../discussions)
- Review [README.md](README.md) and [deploy.md](deploy.md)
- Ask in the project discussions

**Thank you for contributing!** 🎉
