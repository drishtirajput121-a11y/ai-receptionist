import httpx
from dotenv import dotenv_values

cfg = dotenv_values(".env")
r = httpx.patch(
    f"https://api.retellai.com/update-agent/{cfg['RETELL_AGENT_ID']}",
    headers={"Authorization": f"Bearer {cfg['RETELL_API_KEY']}"},
    json={"voice_speed": 0.95, "voice_temperature": 1.1, "responsiveness": 1,
          "enable_backchannel": True, "backchannel_frequency": 0.4,
          "ambient_sound": "call-center", "ambient_sound_volume": 0.3},
)
print("Updated!" if r.is_success else f"FAILED {r.status_code}: {r.text}")