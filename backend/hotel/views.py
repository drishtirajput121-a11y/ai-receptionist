import os, httpx
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes, authentication_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from .models import Room, Reservation, WebCall

class ReservationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reservation
        exclude = ["call_id", "user", "room"]

class CallLimit(UserRateThrottle):
    rate = "10/hour"  # protects your Retell and OpenRouter credit

def listing(queryset):
    return Response(ReservationSerializer(queryset.order_by("-created_at"), many=True).data)

@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def register(request):
    username = str(request.data.get("username", "")).strip()
    password = str(request.data.get("password", ""))
    if not username or len(username) > 150 or User.objects.filter(username=username).exists():
        return Response({"detail": "Choose a different username"}, status=400)
    try:
        validate_password(password)
    except ValidationError as e:
        return Response({"detail": " ".join(e.messages)}, status=400)
    User.objects.create_user(username=username, password=password)
    return Response(status=201)

@api_view(["GET"])
def me(request):
    return Response({"username": request.user.username, "is_admin": request.user.is_staff})

@api_view(["GET"])
def rooms(request):
    return Response(list(Room.objects.order_by("place", "price").values("id", "place", "hotel", "room_type", "price", "max_guests")))

@api_view(["POST"])
@throttle_classes([CallLimit])
def web_call(request):
    r = httpx.post("https://api.retellai.com/v3/create-web-call",
        headers={"Authorization": f"Bearer {os.environ['RETELL_API_KEY']}"},
        json={"agent_id": os.environ["RETELL_AGENT_ID"]}, timeout=15)
    if r.is_error:
        print("Retell error:", r.status_code, r.text)
        return Response({"detail": "Could not start the call"}, status=502)
    WebCall.objects.create(call_id=r.json()["call_id"], user=request.user)
    return Response(r.json())

@api_view(["GET"])
def mine(request):
    return listing(Reservation.objects.filter(user=request.user))

@api_view(["GET"])
@permission_classes([IsAdminUser])
def reservations(request):
    return listing(Reservation.objects.all())

@api_view(["POST"])
@permission_classes([IsAdminUser])
def decide(request, pk, action):
    if action not in ("approve", "reject"):
        return Response(status=404)
    status = "approved" if action == "approve" else "rejected"
    changed = Reservation.objects.filter(pk=pk, status="pending").update(status=status, decided_at=timezone.now())
    return Response({"status": status}) if changed else Response({"detail": "Already decided"}, status=409)
