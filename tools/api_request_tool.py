import requests
import json
from typing import Optional, Dict, Any

class ApiRequestTools:
    def __init__(self, truncate_length: Optional[int] = 10000):
        """
        Initialize ApiRequestTools with configuration options.

        Args:
            truncate_length: Maximum length of output before truncation
        """
        self.truncate_length = truncate_length

    def api_request(self, method: str, url: str, headers: Optional[Dict[str, str]] = None, data: Optional[Dict[str, Any]] = None) -> str:
        """
        Make an API request.

        Args:
            method: The HTTP method (e.g., GET, POST, PUT, DELETE).
            url: The URL for the request.
            headers: A dictionary of headers to send with the request.
            data: A dictionary of data to send with the request (for POST, PUT, etc.).

        Returns:
            The response from the API as a string.
        """
        try:
            response = requests.request(method, url, headers=headers, json=data)
            response.raise_for_status()  # Raise an exception for bad status codes
            output = json.dumps(response.json())
            if self.truncate_length and len(output) > self.truncate_length:
                output = output[:self.truncate_length] + "<truncated>"
            return output
        except requests.exceptions.RequestException as e:
            return f"Error: {e}"

    def get_tools(self):
        """
        Get list of available api request tools.

        Returns:
            List of callable tools.
        """
        return [self.api_request]