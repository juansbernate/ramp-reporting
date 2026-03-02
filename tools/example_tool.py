#!/usr/bin/env python3
"""
Example Tool: Simple demonstration of WAT framework tool structure

Purpose: Shows how a basic tool should be structured
Inputs: None (example only)
Outputs: Success message
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

def example_function():
    """
    Example function that demonstrates tool structure.

    Returns:
        str: Success message
    """
    # Example: Access environment variables
    # api_key = os.getenv('YOUR_API_KEY')

    # Your tool logic goes here
    result = "Example tool executed successfully!"

    return result

def main():
    """Main execution function"""
    try:
        result = example_function()
        print(result)
        return 0
    except Exception as e:
        print(f"Error: {e}")
        return 1

if __name__ == "__main__":
    exit(main())
