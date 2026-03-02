# Example Workflow

## Objective
Demonstrate the basic structure of a WAT framework workflow. This serves as a template for creating new workflows.

## Required Inputs
- None (this is an example)

## Tools Required
- `tools/example_tool.py`

## Steps
1. Read this workflow to understand the task
2. Verify that `tools/example_tool.py` exists
3. Execute the tool: `python tools/example_tool.py`
4. Verify the output is successful
5. Report results

## Expected Outputs
- Console message confirming successful execution
- Demonstration of the workflow → agent → tool flow

## Edge Cases
- **Missing tool**: If the tool doesn't exist, check that the project was initialized correctly
- **Python errors**: Ensure Python 3 is installed and dependencies are available
- **Permission errors**: Make sure the tool has execute permissions

## Notes
This is a minimal example. Real workflows will:
- Define specific business objectives
- Use actual APIs and services
- Handle complex data transformations
- Deliver outputs to cloud services (Google Sheets, Slides, etc.)
- Include detailed error recovery procedures
