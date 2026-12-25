
from src.gemini_client import client

response = client.models.generate_content(
    model="gemini-3.1-flash-lite",
    contents="Reply with exactly: Gemini connection successful!"
)

print(response.text)

