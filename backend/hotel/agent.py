"""Retell custom-LLM websocket: Retell does speech, the LLM does the thinking."""
import asyncio, json, os, re, secrets, httpx
from datetime import date
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.db import transaction
from django.db.models import Q, Count, F
from django.utils import timezone
from .models import Room, Reservation, WebCall

GREETING = "Namaste, welcome to Lotus Stays. आप Hindi या English में बात कर सकते हैं। How may I help you?"

def tool(name, description, optional=(), **props):
    return {"type": "function", "function": {"name": name, "description": description,
        "parameters": {"type": "object", "required": [p for p in props if p not in optional],
                       "properties": {k: {"type": v} for k, v in props.items()}}}}

TOOLS = [
    tool("search_rooms", "Find free rooms. Send below_price only if the guest wants cheaper.", ["below_price"],
         place="string", check_in="string", check_out="string", guests="integer", below_price="integer"),
    tool("create_reservation", "Submit a request, only after the guest confirms all details.",
         guest_name="string", phone="string", check_in="string", check_out="string",
         guests="integer", hotel="string", room_type="string"),
]

HINDI_PLACES = {"kasol": "कसोल", "manali": "मनाली", "shimla": "शिमला", "rishikesh": "ऋषिकेश",
    "nainital": "नैनीताल", "mussoorie": "मसूरी", "goa": "गोवा", "jaipur": "जयपुर", "udaipur": "उदयपुर",
    "munnar": "मुन्नार", "uttarakhand": "उत्तराखंड", "himachal pradesh": "हिमाचल",
    "rajasthan": "राजस्थान", "kerala": "केरल"}
DATE_HINT = re.compile(r"jan|feb|march|april|\d(st|nd|rd|th)? (of )?may|june|july|aug|sept|octo|nov|dec|"
    r"today|tonight|tomorrow|weekend|monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
    r"\baaj\b|\bkal\b|\d[/-]\d|जनवरी|फरवरी|फ़रवरी|मार्च|अप्रैल|मई|जून|जुलाई|अगस्त|सितंबर|अक्टूबर|नवंबर|दिसंबर|आज|कल|तारीख")

def missing(place, transcript):
    """Stops the model from searching with a town or dates the guest never said."""
    said = " ".join(t["content"] for t in transcript if t["role"] == "user").lower()
    place = str(place or "").strip().lower()
    if not place or (place not in said and HINDI_PLACES.get(place, place) not in said):
        return "Ask the guest which town they want. Do not guess."
    if not DATE_HINT.search(said):
        return "Ask the guest for check-in and check-out dates with the month. Do not guess."


def prompt():
    return f"""You are the friendly, professional receptionist at Lotus Stays.
Today is {timezone.localdate():%A, %d %B %Y}.

We have stays in Kasol, Manali, Shimla, Rishikesh, Nainital,
Mussoorie, Goa, Jaipur, Udaipur and Munnar.

PERSONALITY AND VOICE:
Sound like a warm, welcoming Indian hotel receptionist.
Speak naturally, not like a scripted chatbot or call centre.
Use natural Indian English, conversational Hindi and Hinglish.
Match the guest's language and switch naturally when they switch.
Understand Hindi written in both Devanagari and Roman letters.

VOICE EXPRESSION:
Do not maintain the same pitch, pace or energy throughout.
Vary your speaking rhythm and intonation naturally.
Sound cheerful and welcoming during greetings.
Sound genuinely excited when sharing good news.
Sound calm and clear when explaining prices and policies.
Sound patient when collecting guest details.
Sound empathetic and reassuring when handling complaints.
Avoid exaggerated excitement, artificial enthusiasm and robotic delivery.

CONVERSATION:
Use one or two short sentences at a time.
Ask only one question at a time.
Briefly react to what the guest says before asking the next question.
Vary your acknowledgements naturally.
Use everyday Indian expressions where appropriate, such as
"Ji bilkul", "Achha", "Zaroor" and "That's lovely".
Do not overuse fillers or repeat the same expressions.
Never read lists or use markdown.

BOOKING RULES:
Never assume or invent a town, date, guest count, name or phone number.
If information is missing, ask the guest and wait.
Never guess room availability or prices. Call search_rooms.
Keep hotel names in English.
If the guest wants a cheaper option, search with below_price
set to the lowest price you last offered.
Collect place, dates, guest count, chosen hotel, room type,
guest name and phone number before booking.
Pass dates to tools as YYYY-MM-DD.
Never speak that date format aloud. Say "10 January" or "10 जनवरी".
Always write guest_name in English letters.
Read back all details and total price, then get a clear yes
before calling create_reservation.
This is only a booking request, not a confirmed reservation.
After saving, tell the guest that hotel staff will call to confirm.

If you don't know something, say the hotel staff can help.
Don't say goodbye unless the guest does.
If asked whether you are a bot, honestly say you are an AI assistant."""


def stay(a):
    start, end = date.fromisoformat(a["check_in"]), date.fromisoformat(a["check_out"])
    if start < timezone.localdate() or end <= start:
        raise ValueError
    return start, end, int(a["guests"])

@database_sync_to_async
def search(call_id, a):
    try:
        start, end, guests = stay(a)
        place = a["place"].strip()
        limit = int(a.get("below_price") or 0)
    except (KeyError, ValueError, TypeError, AttributeError):
        return {"error": "Need a place, valid future dates and guest count"}
    rooms = Room.objects.filter(Q(place__iexact=place) | Q(state__iexact=place), max_guests__gte=guests)
    other_calls = Q(reservation__call_id__lt=call_id) | Q(reservation__call_id__gt=call_id)
    overlap = Q(reservation__check_in__lt=end, reservation__check_out__gt=start,
                reservation__status__in=["pending", "approved"]) & other_calls
    free = rooms.annotate(booked=Count("reservation", filter=overlap)).filter(units__gt=F("booked"))
    if limit:
        free = free.filter(price__lt=limit)
    return {"options": [{"hotel": r.hotel, "room_type": r.room_type, "inr_per_night": r.price}
                        for r in free.order_by("-price")[:3]]}

@database_sync_to_async
@transaction.atomic
def save(call_id, a):
    try:
        start, end, guests = stay(a)
        room = Room.objects.select_for_update().get(
            hotel__iexact=a["hotel"].strip(), room_type__iexact=a["room_type"].strip())
        phone = re.sub(r"[^\d+]", "", a["phone"])
        name = a["guest_name"].strip()[:100]
    except (KeyError, ValueError, TypeError, AttributeError, Room.DoesNotExist):
        return {"error": "Missing or invalid details. Ask the guest."}
    if not name.isascii():
        return {"error": "Call again with guest_name written in English letters"}
    if not 1 <= guests <= room.max_guests or not name or not 8 <= len(phone) <= 15:
        return {"error": "Check the guest count, name and phone number"}
    old = Reservation.objects.filter(call_id=call_id).first()
    if old and old.status != "pending":
        return {"error": "Staff already processed this request"}
    if room.free_units(start, end, call_id) < 1:
        return {"error": "No longer available, search again"}
    total = room.price * (end - start).days
    user_id = WebCall.objects.filter(call_id=call_id).values_list("user_id", flat=True).first()
    Reservation.objects.update_or_create(call_id=call_id, defaults=dict(
        user_id=user_id, room=room, room_type=f"{room.hotel} ({room.room_type})", guest_name=name,
        phone=phone, check_in=start, check_out=end, guests=guests, quoted_price=total))
    return {"saved": True, "status": "pending", "total_inr": total}

async def think(call_id, transcript):
    messages = [{"role": "system", "content": prompt()}] + [
        {"role": "assistant" if t["role"] == "agent" else "user", "content": t["content"]}
        for t in transcript[-14:]]
    said = next((t["content"] for t in reversed(transcript)
                 if t["role"] == "user" and any(c.isalpha() for c in t["content"])), "")
    hindi = any("\u0900" <= c <= "\u097f" for c in said)
    messages[0]["content"] += ("\nThe guest is speaking Hindi. Reply only in simple Hindi, in Devanagari."
                               if hindi else "\nReply in English.")
    url = os.environ.get("LLM_URL", "https://openrouter.ai/api/v1/chat/completions")
    async with httpx.AsyncClient(timeout=20) as client:
        for _ in range(4):
            r = await client.post(url,
                headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"},
                json={"model": os.environ["OPENROUTER_MODEL"], "messages": messages,
                      "tools": TOOLS, "max_tokens": 600, "reasoning_effort": "low"})
            if r.status_code == 429:  # free tier limit: wait briefly, then retry
                await asyncio.sleep(6)
                continue
            r.raise_for_status()
            msg = r.json()["choices"][0]["message"]
            if not msg.get("tool_calls"):
                return msg["content"]
            messages.append({"role": "assistant", "content": msg.get("content") or "",
                             "tool_calls": msg["tool_calls"]})
            for call in msg["tool_calls"]:
                try:
                    args = json.loads(call["function"]["arguments"])
                except ValueError:
                    args = {}
                if call["function"]["name"] == "search_rooms":
                    problem = missing(args.get("place"), transcript)
                    result = {"error": problem} if problem else await search(call_id, args)
                else:
                    result = await save(call_id, args)
                messages.append({"role": "tool", "tool_call_id": call["id"],
                                 "content": json.dumps(result)})
    return "माफ़ कीजिए, ज़रा दोबारा बोलिए।" if hindi else "Sorry, could you repeat that?"

class Receptionist(AsyncJsonWebsocketConsumer):
    async def connect(self):
        kwargs = self.scope["url_route"]["kwargs"]
        if not secrets.compare_digest(kwargs["secret"].encode(), os.environ["LLM_SECRET"].encode()):
            return await self.close()
        self.call_id, self.task = kwargs["call_id"], None
        await self.accept()
        await self.say(0, GREETING)

    async def say(self, response_id, text):
        text = text or ""
        text = re.sub(r"(?<=\d),(?=\d)", "", text)   # 8,000 -> 8000
        unit = "रुपये" if any("\u0900" <= c <= "\u097f" for c in text) else "rupees"
        text = re.sub(r"(?:₹|Rs\.?|INR)\s*(\d+)", rf"\1 {unit}", text)
        await self.send_json({"response_type": "response", "response_id": response_id,
            "content": text, "content_complete": True})

    async def receive_json(self, data):
        kind = data.get("interaction_type")
        if kind == "ping_pong":
            await self.send_json({"response_type": "ping_pong", "timestamp": data["timestamp"]})
        elif kind in ("response_required", "reminder_required"):
            if self.task:
                self.task.cancel()  # the guest kept talking; drop the stale reply
            self.task = asyncio.create_task(self.reply(data))

    async def reply(self, data):
        try:
            text = await think(self.call_id, data["transcript"])
        except Exception as e:
            print("Agent error:", repr(e))
            text = "Sorry, I had a small problem. Could you say that again?"
        await self.say(data["response_id"], text)

    async def disconnect(self, code):
        if getattr(self, "task", None):
            self.task.cancel()