"""Retell custom-LLM websocket: Retell does speech, OpenRouter does the thinking."""
import asyncio, json, os, re, secrets, httpx
from django.db import transaction
from datetime import date
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.utils import timezone
from django.db.models import Q, Count, F
from .models import Room, Reservation, WebCall

GREETING = "Namaste, welcome to Lotus Stays. आप Hindi या English में बात कर सकते हैं। How may I help you?"
def tool(name, description, **props):
    return {"type": "function", "function": {"name": name, "description": description,
        "parameters": {"type": "object", "required": list(props),
                       "properties": {k: {"type": v} for k, v in props.items()}}}}

TOOLS = [
    tool("search_rooms", "Find the 3 most expensive free rooms. below_price is 0 unless the guest wants cheaper.",
         place="string", check_in="string", check_out="string", guests="integer", below_price="integer"),
    tool("create_reservation", "Submit a request, only after the guest confirms all details.",
         guest_name="string", phone="string", check_in="string", check_out="string",
         guests="integer", hotel="string", room_type="string"),
]

def prompt():
    return f"""You are the phone receptionist at Lotus Stays. Today is {timezone.localdate():%A, %d %B %Y}.
We have stays in Kasol, Manali, Shimla, Rishikesh, Nainital, Mussoorie, Goa, Jaipur, Udaipur and Munnar.
Speak in one or two short sentences, asking one thing at a time. No lists or markdown.
Never guess rooms or prices: call search_rooms and say the price of each option. Keep hotel names in English.
If the guest wants cheaper, search with below_price set to the lowest price you last offered.
To book, collect place, dates and guest count, search, then take the chosen hotel and room type, name and phone.
In tool calls, pass dates as YYYY-MM-DD. Never say that format aloud; say "10 January" or "10 जनवरी".
Always write guest_name in English letters, for example दृष्टि becomes Drishti.
Read back all details with the total price and get a clear yes before calling create_reservation.
It is only a request: never say it is confirmed. After saving, say hotel staff will call to confirm.
Don't say goodbye unless the guest does. If you don't know something, say the staff will help."""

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
    picks = free.order_by("-price")[:3]
    return {"options": [{"hotel": r.hotel, "room_type": r.room_type, "inr_per_night": r.price} for r in picks]}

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
        return {"error": "Missing or invalid details"}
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
        for t in transcript[-10:]]
    said = next((t["content"] for t in reversed(transcript)
                 if t["role"] == "user" and any(c.isalpha() for c in t["content"])), "")
    hindi = any("\u0900" <= c <= "\u097f" for c in said)
    messages[0]["content"] += ("\nThe guest is speaking Hindi. Reply only in simple Hindi, in Devanagari."
                               if hindi else "\nReply in English.")
    url = os.environ.get("LLM_URL", "https://openrouter.ai/api/v1/chat/completions")
    async with httpx.AsyncClient(timeout=20) as client:
        for _ in range(3):
            r = await client.post(url,
                headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"},
                json={"model": os.environ["OPENROUTER_MODEL"], "messages": messages,
                      "tools": TOOLS, "max_tokens": 600, "reasoning_effort": "low"})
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
                run = search if call["function"]["name"] == "search_rooms" else save
                result = await run(call_id, args)
                messages.append({"role": "tool", "tool_call_id": call["id"],
                                 "content": json.dumps(result)})
    return "Sorry, could you repeat that?"

class Receptionist(AsyncJsonWebsocketConsumer):
    async def connect(self):
        kwargs = self.scope["url_route"]["kwargs"]
        if not secrets.compare_digest(kwargs["secret"].encode(), os.environ["LLM_SECRET"].encode()):
            return await self.close()
        self.call_id, self.task = kwargs["call_id"], None
        await self.accept()
        await self.say(0, GREETING)

    async def say(self, response_id, text):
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
