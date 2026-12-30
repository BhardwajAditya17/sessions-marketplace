from django.core.management.base import BaseCommand

from marketplace.models import Booking
from marketplace.services import process_refund


class Command(BaseCommand):
    help = "Retry refunds that failed earlier."

    def handle(self, *args, **options):
        pending = Booking.objects.filter(payment_status=Booking.Payment.REFUND_PENDING)
        ids = list(pending.values_list("pk", flat=True))
        for pk in ids:
            process_refund(pk)
        self.stdout.write(f"Tried {len(ids)}; {pending.count()} still pending.")
