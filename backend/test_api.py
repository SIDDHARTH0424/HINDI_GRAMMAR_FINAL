import requests
import sys

URL = "http://127.0.0.1:8000/check"
try:
    response = requests.post(URL, json={"text": "बड़ा और सुंदर लड़की घर जाती है।"})
    print("STATUS:", response.status_code)
    try:
         print(response.json())
    except Exception as e:
         print("JSON ERROR:", e)
         print("CONTENT:", response.text)
except Exception as e:
    print("REQUEST ERROR:", e)
