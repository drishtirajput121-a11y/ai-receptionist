from django.core.management.base import BaseCommand
from hotel.models import Room

PLACES = {"Kasol": "Himachal Pradesh", "Manali": "Himachal Pradesh", "Shimla": "Himachal Pradesh",
          "Rishikesh": "Uttarakhand", "Nainital": "Uttarakhand", "Mussoorie": "Uttarakhand",
          "Goa": "Goa", "Jaipur": "Rajasthan", "Udaipur": "Rajasthan", "Munnar": "Kerala"}
STAYS = ["Pine Retreat", "River View Inn", "Heritage House", "Valley Resort", "Backpacker Lodge"]
TYPES = [("Standard", 1800, 2), ("Deluxe", 3200, 2), ("Suite", 5500, 3), ("Family Room", 7000, 5)]

class Command(BaseCommand):
    def handle(self, *args, **options):  # 10 places x 5 stays x 4 types = 200 demo rows
        for p, (place, state) in enumerate(PLACES.items()):
            for s, stay in enumerate(STAYS):
                for kind, price, guests in TYPES:
                    Room.objects.get_or_create(hotel=f"{place} {stay}", room_type=kind, defaults=dict(
                        place=place, state=state, max_guests=guests,
                        price=price + (p * 3 + s * 7) % 10 * 150, units=2 + (p + s) % 4))
        self.stdout.write(f"{Room.objects.count()} demo rooms ready")
