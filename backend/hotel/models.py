from django.conf import settings
from django.db import models

class Room(models.Model):
    place = models.CharField(max_length=50)
    state = models.CharField(max_length=50)
    hotel = models.CharField(max_length=100)
    room_type = models.CharField(max_length=30)
    price = models.PositiveIntegerField()
    max_guests = models.PositiveIntegerField()
    units = models.PositiveIntegerField()

    def free_units(self, start, end, skip_call=None):
        booked = Reservation.objects.filter(room=self, check_in__lt=end, check_out__gt=start)
        return self.units - booked.exclude(status="rejected").exclude(call_id=skip_call).count()

class WebCall(models.Model):
    call_id = models.CharField(max_length=100, unique=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

class Reservation(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    call_id = models.CharField(max_length=100, unique=True)
    guest_name = models.CharField(max_length=100)
    phone = models.CharField(max_length=20)
    check_in = models.DateField()
    check_out = models.DateField()
    guests = models.PositiveIntegerField()
    room = models.ForeignKey(Room, null=True, blank=True, on_delete=models.SET_NULL)
    room_type = models.CharField(max_length=150)
    quoted_price = models.PositiveIntegerField()
    status = models.CharField(max_length=10, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)
