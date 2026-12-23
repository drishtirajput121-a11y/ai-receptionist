import httpx
from dotenv import dotenv_values

cfg = dotenv_values(".env")
secret = input("Paste the LLM_SECRET from Render, then press Enter: ").strip()
url = f"wss://ai-receptionist-4cde.onrender.com/llm-websocket/{secret}"

r = httpx.patch(
    f"https://api.retellai.com/update-agent/{cfg['RETELL_AGENT_ID']}",
    headers={"Authorization": f"Bearer {cfg['RETELL_API_KEY']}"},
    json={"response_engine": {"type": "custom-llm", "llm_websocket_url": url},
          "language": ["en-IN", "hi-IN"]},
)
print("Updated!" if r.is_success else f"FAILED {r.status_code}: {r.text.replace(secret, '***')}")