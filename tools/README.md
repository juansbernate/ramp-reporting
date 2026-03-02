# Tools Directory

This directory contains Python scripts that perform deterministic execution tasks in the WAT framework.

## Tool Design Principles

1. **Single Responsibility**: Each tool does one thing well
2. **Consistent Interface**: Accept inputs, return outputs, handle errors predictably
3. **Fail Gracefully**: Clear error messages and proper exception handling
4. **Credentials from .env**: Use `python-dotenv` to load API keys
5. **Documented**: Docstrings explaining purpose, parameters, and returns

## Example Tool Structure

```python
#!/usr/bin/env python3
"""
Tool Name: Brief description

Purpose: What this tool does
Inputs: What it requires
Outputs: What it produces
"""

import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def main():
    """Main execution function"""
    try:
        # Tool logic here
        pass
    except Exception as e:
        print(f"Error: {e}")
        return 1

    return 0

if __name__ == "__main__":
    exit(main())
```

## Common Patterns

- **API calls**: Use `requests` library, handle rate limits
- **Data processing**: Use `pandas` for structured data
- **File operations**: Read/write to `.tmp/` directory
- **Cloud services**: Google Sheets, Slides via official APIs
- **Web scraping**: BeautifulSoup or Selenium for dynamic content

## Testing

Test your tools independently before integrating into workflows:
```bash
python tools/your_tool.py
```
