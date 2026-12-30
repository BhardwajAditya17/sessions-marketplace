from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import User
from marketplace.models import Session

SAMPLES = [
    ("Morning Breathwork", "A gentle guided breathing practice to start the day with focus.", 2, 45, 20, 0),
    ("Sound Bath Meditation", "Rest while singing bowls and soft chimes fill the room.", 4, 60, 12, 499),
    ("Introduction to Mindfulness", "Simple techniques you can use at work and at home.", 7, 60, 30, 0),
    ("Restorative Yoga", "Slow, supported postures. Suitable for complete beginners.", 10, 75, 15, 299),
]


class Command(BaseCommand):
    help = "Add sample sessions to an empty catalog."

    def handle(self, *args, **options):
        if Session.objects.exists():
            return
        host, created = User.objects.get_or_create(
            username="demo_host", defaults={"name": "Demo Host", "role": User.Role.CREATOR},
        )
        if created:
            host.set_unusable_password()
            host.save()
        start = timezone.now().replace(minute=0, second=0, microsecond=0)
        for title, description, days, minutes, capacity, price in SAMPLES:
            Session.objects.create(
                creator=host, title=title, description=description,
                starts_at=start + timedelta(days=days), duration_minutes=minutes,
                capacity=capacity, price=price, location="Online",
                join_info="The host will share the video link before the session.",
            )
        self.stdout.write("Added sample sessions.")
