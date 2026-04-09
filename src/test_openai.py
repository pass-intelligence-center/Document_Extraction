import requests
try:
    response = requests.get("https://api.openai.com/v1/models", timeout=5)
    print("Verbindung zu OpenAI möglich!")
except Exception as e:
    print(f"Verbindung blockiert: {e}")