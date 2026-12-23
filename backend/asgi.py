import os, django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "settings")
django.setup()
from django.core.asgi import get_asgi_application
from django.urls import path
from channels.routing import ProtocolTypeRouter, URLRouter
from hotel.agent import Receptionist

application = ProtocolTypeRouter({
    "http": get_asgi_application(),
    "websocket": URLRouter([path("llm-websocket/<str:secret>/<str:call_id>", Receptionist.as_asgi())]),
})
