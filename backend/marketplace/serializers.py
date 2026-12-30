from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from accounts.models import User
from accounts.serializers import validate_image_size

from .models import Booking, Session, holds_seat


class PersonSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="display_name")
    avatar_url = serializers.CharField(source="picture")

    class Meta:
        model = User
        fields = ["id", "name", "avatar_url"]


class SessionSerializer(serializers.ModelSerializer):
    creator = PersonSerializer(read_only=True)
    duration_minutes = serializers.IntegerField(min_value=5, max_value=1440)
    capacity = serializers.IntegerField(min_value=1, max_value=10000)
    price = serializers.DecimalField(max_digits=8, decimal_places=2, min_value=Decimal("0"), required=False)
    image = serializers.ImageField(write_only=True, required=False, validators=[validate_image_size])
    image_url = serializers.SerializerMethodField()
    seats_left = serializers.SerializerMethodField()

    class Meta:
        model = Session
        fields = [
            "id", "creator", "title", "description", "starts_at", "ends_at",
            "duration_minutes", "capacity", "price", "location", "join_info",
            "image", "image_url", "is_cancelled", "seats_left",
        ]
        read_only_fields = ["id", "ends_at", "is_cancelled"]

    def get_image_url(self, obj):
        return f"/media/{obj.image.name}" if obj.image else ""

    def get_seats_left(self, obj):
        taken = getattr(obj, "seats_taken", None)
        if taken is None:
            taken = obj.bookings.filter(holds_seat()).count()
        return max(obj.capacity - taken, 0)

    def validate_starts_at(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError("The start time must be in the future.")
        return value

    def validate_price(self, value):
        # Razorpay rejects very small amounts.
        if 0 < value < 1:
            raise serializers.ValidationError("Use 0 for free, or at least 1.")
        return value

    def validate(self, attrs):
        session = self.instance
        if session:
            if session.is_cancelled or session.starts_at <= timezone.now():
                raise serializers.ValidationError({"detail": "Cancelled or started sessions cannot be edited."})
            if "capacity" in attrs:
                taken = session.bookings.filter(holds_seat()).count()
                if attrs["capacity"] < taken:
                    raise serializers.ValidationError({"capacity": f"{taken} seats are already booked."})
        return attrs

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        user = request.user if request else None
        mine = None
        if user and user.is_authenticated:
            mine = instance.bookings.filter(holds_seat(), user=user).first()
        # Lists never include private join details.
        is_owner = bool(user and user.is_authenticated and instance.creator_id == user.id)
        attending = bool(mine and mine.status == Booking.Status.CONFIRMED and not instance.is_cancelled)
        if not (is_owner or attending):
            data["join_info"] = ""
        data["my_booking"] = {"id": mine.id, "status": mine.status} if mine else None
        return data


class BookingSessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Session
        fields = ["id", "title", "starts_at", "ends_at", "location", "join_info", "is_cancelled"]


class BookingSerializer(serializers.ModelSerializer):
    session = BookingSessionSerializer(read_only=True)

    class Meta:
        model = Booking
        fields = ["id", "session", "status", "payment_status", "amount", "created_at"]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if instance.status != Booking.Status.CONFIRMED or instance.session.is_cancelled:
            data["session"]["join_info"] = ""
        # An unpaid booking whose hold ran out is effectively cancelled.
        if instance.status == Booking.Status.PENDING and instance.hold_expires_at <= timezone.now():
            data["status"] = "expired"
        return data


class CreatorBookingSerializer(BookingSerializer):
    user = PersonSerializer(read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)

    class Meta(BookingSerializer.Meta):
        fields = BookingSerializer.Meta.fields + ["user", "email"]
