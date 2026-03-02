# Workflows Directory

This directory contains Markdown SOPs (Standard Operating Procedures) that define how tasks should be executed in the WAT framework.

## Workflow Structure

Each workflow should include:

1. **Objective**: What this workflow accomplishes
2. **Required Inputs**: What information is needed to start
3. **Tools Required**: Which scripts in `tools/` to use
4. **Steps**: Sequential instructions for execution
5. **Expected Outputs**: What gets produced
6. **Edge Cases**: How to handle errors and special situations

## Example Workflow Format

```markdown
# Workflow Name

## Objective
Clear description of what this accomplishes

## Required Inputs
- Input 1: Description
- Input 2: Description

## Tools Required
- `tools/script_name.py`

## Steps
1. First step
2. Second step
3. Final step

## Expected Outputs
- Output description
- Where it's delivered (Google Sheets, etc.)

## Edge Cases
- Rate limits: How to handle
- Missing data: What to do
- API errors: Recovery approach
```

## Best Practices

- Keep workflows updated as you learn better approaches
- Document failures and how to recover
- Include timing considerations (rate limits, delays)
- Reference actual tool names and file paths
- Write for clarity - these are instructions for the agent
