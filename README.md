# WAT Framework Project

This project uses the **WAT framework** (Workflows, Agents, Tools) - an architecture that separates probabilistic AI reasoning from deterministic code execution.

## Architecture

**Workflows** → **Agents** → **Tools**

- **Workflows** (`workflows/`): Markdown SOPs defining what to do and how
- **Agents**: AI coordination layer (Claude) that reads workflows and orchestrates execution
- **Tools** (`tools/`): Python scripts that perform deterministic tasks

## Directory Structure

```
.tmp/           # Temporary files (scraped data, intermediate exports)
tools/          # Python scripts for execution
workflows/      # Markdown SOPs and instructions
.env            # API keys and credentials (create from .env.example)
CLAUDE.md       # Agent instructions
```

## Setup

1. Copy the environment template:
   ```bash
   cp .env.example .env
   ```

2. Add your API keys and credentials to `.env`

3. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. For Google OAuth (if needed):
   - Place your `credentials.json` in the project root
   - Run authentication to generate `token.json`

## Usage

1. Define your workflow in `workflows/` as a markdown SOP
2. Build necessary tools in `tools/` as Python scripts
3. Let the agent coordinate execution based on the workflow

## Key Principles

- **Separation of concerns**: AI handles reasoning, code handles execution
- **Workflows evolve**: Update SOPs as you learn better approaches
- **Local files are temporary**: Deliverables go to cloud services (Google Sheets, Slides, etc.)
- **Credentials in .env only**: Never hardcode secrets

Read [CLAUDE.md](CLAUDE.md) for complete agent instructions.
