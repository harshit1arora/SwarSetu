"""Create or verify the rehearsal account on the local SwarSetu server."""

import http.client
import json


def request(action):
    connection = http.client.HTTPConnection("127.0.0.1", 8810, timeout=10)
    try:
        credentials = {"name": "swarsetu123", "password": "swarsetu123"}
        connection.request("POST", "/api/account/" + action,
                           json.dumps(credentials), {"Content-Type": "application/json"})
        response = connection.getresponse()
        return response.status
    finally:
        connection.close()


if __name__ == "__main__":
    if request("signin") != 200:
        request("signup")
        if request("signin") != 200:
            raise SystemExit("Could not verify the demo account. Check the local server and username.")
    print("Demo login verified at http://127.0.0.1:8810/account")
