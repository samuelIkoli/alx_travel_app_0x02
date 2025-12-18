import uuid
import json
import urllib.request

# import requests
from rest_framework import viewsets, status
from .models import Listing, Booking
from .serializers import ListingSerializer, BookingSerializer
from .models import Listing, Booking, Payment
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.conf import settings
from django.shortcuts import get_object_or_404


class ListingViewSet(viewsets.ModelViewSet):
    """
    ViewSet for CRUD operations on Listings.
    """
    queryset = Listing.objects.all()
    serializer_class = ListingSerializer


class BookingViewSet(viewsets.ModelViewSet):
    """
    ViewSet for CRUD operations on Bookings.
    """
    queryset = Booking.objects.all()
    serializer_class = BookingSerializer


def _initiate_chapa_payment_for_booking(booking: Booking) -> dict:
    """
    Helper to call Chapa Initialize Transaction API for a booking.
    """
    tx_ref = f"booking-{booking.id}-{uuid.uuid4().hex[:8]}"

    url = "https://api.chapa.co/v1/transaction/initialize"
    headers = {
        "Authorization": f"Bearer {settings.CHAPA_SECRET_KEY}",
        "Content-Type": "application/json",
    }

    user = booking.user
    data = {
        "amount": str(booking.total_price),
        "currency": "ETB",  # per Chapa docs
        "email": getattr(user, "email", "") or "customer@example.com",
        "first_name": getattr(user, "first_name", "") or "Customer",
        "last_name": getattr(user, "last_name", "") or "Booking",
        "tx_ref": tx_ref,
        "callback_url": settings.CHAPA_CALLBACK_URL,
        "return_url": settings.CHAPA_RETURN_URL,
        "customization": {
            "title": "ALX Travel Booking",
            "description": f"Payment for booking #{booking.id}",
        },
    }

    try:
        # Replace requests.post with urllib.request
        request_data = json.dumps(data).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=request_data,
            headers=headers,
            method="POST",
        )
        resp = urllib.request.urlopen(req, timeout=15)
        body = resp.read().decode("utf-8")
        resp_data = json.loads(body)
        status_code = resp.status  # similar to requests.status_code
    except Exception as e:
        return {"error": f"Error connecting to Chapa: {e}"}

    # Typical Chapa response: { status: "success", data: { checkout_url: "..." } }
    if status_code not in (200, 201) or resp_data.get("status") != "success":
        return {"error": resp_data}

    checkout_url = resp_data["data"]["checkout_url"]

    # Create or update Payment record
    payment, created = Payment.objects.get_or_create(
        booking=booking,
        defaults={
            "amount": booking.total_price,
            "currency": "ETB",
            "tx_ref": tx_ref,
            "checkout_url": checkout_url,
            "status": Payment.STATUS_PENDING,
        },
    )
    if not created:
        payment.tx_ref = tx_ref
        payment.checkout_url = checkout_url
        payment.status = Payment.STATUS_PENDING
        payment.save()

    return {"tx_ref": tx_ref, "checkout_url": checkout_url}


@api_view(["GET"])
def verify_payment(request):
    """
    Verify payment status with Chapa using tx_ref,
    update Payment + (optionally) trigger confirmation email.
    """
    tx_ref = request.query_params.get("tx_ref")
    if not tx_ref:
        return Response(
            {"detail": "tx_ref query parameter is required"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    payment = get_object_or_404(Payment, tx_ref=tx_ref)

    url = f"https://api.chapa.co/v1/transaction/verify/{tx_ref}"
    headers = {
        "Authorization": f"Bearer {settings.CHAPA_SECRET_KEY}",
        "Content-Type": "application/json",
    }

    try:
        # Replace requests.get with urllib.request
        req = urllib.request.Request(
            url,
            headers=headers,
            method="GET",
        )
        resp = urllib.request.urlopen(req, timeout=15)
        body = resp.read().decode("utf-8")
        data = json.loads(body)
    except Exception as e:
        return Response(
            {"detail": f"Error verifying payment: {e}"},
            status=status.HTTP_502_BAD_GATEWAY,
        )

    chapa_status = data.get("data", {}).get("status")

    if chapa_status == "success":
        payment.status = Payment.STATUS_COMPLETED
        payment.chapa_reference = data["data"].get("reference")
        payment.save()

        # Optionally queue a Celery task for email
        # send_booking_confirmation_email.delay(payment.booking_id)

    elif chapa_status in ("failed", "error", "expired"):
        payment.status = Payment.STATUS_FAILED
        payment.save()

    # Return the updated status
    return Response(
        {
            "tx_ref": tx_ref,
            "status": payment.status,
            "chapa_status": chapa_status,
        },
        status=status.HTTP_200_OK,
    )
