from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse, HttpResponseForbidden, HttpResponseBadRequest
from django.contrib import messages
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.core.files.base import ContentFile
from django.conf import settings
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.urls import reverse
import io
import logging
import qrcode
from urllib.parse import urljoin
from pathlib import Path

from fpdf import FPDF

from accounts.models import User
from .models import GatePassRequest, LeaveRequest, RequestStatus

try:
    from twilio.rest import Client  # type: ignore
except ImportError:  # pragma: no cover
    Client = None

logger = logging.getLogger(__name__)


_QR_SIGNER = TimestampSigner(salt="hms.qr")
_QR_MAX_AGE_SECONDS = 60 * 60 * 24 * 30  # 30 days


def _make_qr_token(kind: str, pk: int, student_id: int) -> str:
    # payload is small and deterministic; signing prevents tampering/enumeration
    payload = f"{kind}:{pk}:{student_id}"
    return _QR_SIGNER.sign(payload)


def _qr_url(request: HttpRequest, kind: str, pk: int, student_id: int) -> str:
    token = _make_qr_token(kind=kind, pk=pk, student_id=student_id)
    if kind == "LEAVE":
        path = reverse("verify_leave_qr", args=[token])
    elif kind == "GATEPASS":
        path = reverse("verify_gate_qr", args=[token])
    else:
        path = "/"
    # IMPORTANT:
    # - request.build_absolute_uri() uses the current host. In dev that's often 127.0.0.1,
    #   which won't work when scanning from a phone.
    # - Allow overriding with a public base URL, e.g. "http://192.168.1.10:8000/"
    public_base = getattr(settings, "PUBLIC_BASE_URL", "") or getattr(settings, "QR_BASE_URL", "")
    if public_base:
        if not public_base.endswith("/"):
            public_base += "/"
        return urljoin(public_base, path.lstrip("/"))
    return request.build_absolute_uri(path)


def _generate_qr_and_attach(instance, data: str) -> None:
    # Generate a crisp QR with good error correction and quiet zone (border).
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=12,
        border=4,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)
    filename = f"qr_{instance.__class__.__name__.lower()}_{instance.pk}.png"
    instance.qr_image.save(filename, ContentFile(buffer.read()), save=True)


def _send_sms(to_number: str | None, message: str) -> None:
    if not to_number:
        return

    account_sid = getattr(settings, 'TWILIO_ACCOUNT_SID', '')
    auth_token = getattr(settings, 'TWILIO_AUTH_TOKEN', '')
    from_number = getattr(settings, 'TWILIO_FROM_NUMBER', '')

    # Normalize phone number: remove spaces, dashes. If it looks like a 10-digit
    # local Indian number (common in this project), prepend +91 when no +prefix.
    raw = str(to_number).strip()
    normalized = ''.join(ch for ch in raw if ch.isdigit() or ch == '+')
    if normalized.startswith('00'):
        # convert leading 00 to + (international format)
        normalized = '+' + normalized[2:]
    if not normalized.startswith('+'):
        digits = ''.join(ch for ch in normalized if ch.isdigit())
        if len(digits) == 10:
            normalized = '+91' + digits
        else:
            # leave as-is (best-effort)
            normalized = digits

    if not Client:
        logger.info("Twilio client not available; SMS to %s would be: %s", normalized, message)
        return

    if not (account_sid and auth_token and from_number):
        logger.warning("Twilio credentials or from-number not configured. SID present=%s, from_number='%s'", bool(account_sid), from_number)
        logger.info("SMS to %s: %s", normalized, message)
        return

    try:
        client = Client(account_sid, auth_token)
        msg = client.messages.create(body=message, from_=from_number, to=normalized)
        # Log message SID for verification
        logger.info("SMS sent to %s (SID=%s)", normalized, getattr(msg, 'sid', 'unknown'))
    except Exception as exc:  # pragma: no cover
        logger.warning("Failed to send SMS to %s: %s", normalized, exc)


def _send_sms_to_parents(student: User, message: str) -> None:
    _send_sms(student.parents_mobile, message)


def _send_sms_to_student(student: User, message: str) -> None:
    _send_sms(student.phone_number, message)


def _parse_datetime_string(dt_string: str | None):
    if not dt_string:
        return None
    parsed = parse_datetime(dt_string)
    if parsed and timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


def _format_datetime(dt):
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, timezone.get_current_timezone())
    return timezone.localtime(dt).strftime('%d-%m-%Y %H:%M')


def _pdf_response(filename: str, pdf: FPDF) -> HttpResponse:
    # fpdf2 returns bytes/bytearray for dest='S' (pyfpdf returned str).
    out = pdf.output(dest='S')
    if isinstance(out, (bytes, bytearray)):
        pdf_bytes = bytes(out)
    else:
        pdf_bytes = str(out).encode('latin-1')
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


def _try_unsign_qr_token(token: str) -> tuple[str, int, int] | None:
    try:
        payload = _QR_SIGNER.unsign(token, max_age=_QR_MAX_AGE_SECONDS)
    except (BadSignature, SignatureExpired):
        return None

    parts = payload.split(":")
    if len(parts) != 3:
        return None
    kind, pk_s, student_id_s = parts
    try:
        return kind, int(pk_s), int(student_id_s)
    except ValueError:
        return None


def _place_image_with_exif(pdf: FPDF, image_path: str, x: float, y: float, w: float | None = None, h: float | None = None) -> None:
    """Place an image applying EXIF orientation. Falls back silently."""
    if not image_path:
        return
    try:
        from PIL import Image, ImageOps  # pillow is in requirements
    except Exception:
        try:
            pdf.image(image_path, x=x, y=y, w=w, h=h)
        except Exception:
            pass
        return

    try:
        with Image.open(image_path) as img:
            img = ImageOps.exif_transpose(img)
            img = img.convert("RGB")
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            buf.seek(0)
            pdf.image(buf, x=x, y=y, w=w, h=h, type="PNG")
    except Exception:
        try:
            pdf.image(image_path, x=x, y=y, w=w, h=h)
        except Exception:
            pass


def verify_leave_qr(request: HttpRequest, token: str) -> HttpResponse:
    parsed = _try_unsign_qr_token(token)
    if not parsed:
        return HttpResponseBadRequest("Invalid or expired QR code.")
    kind, pk, student_id = parsed
    if kind != "LEAVE":
        return HttpResponseBadRequest("Invalid QR code type.")

    leave_req = get_object_or_404(LeaveRequest, pk=pk, student_id=student_id)
    student = leave_req.student
    
    # Create PDF (A5 size for compact receipt)
    pdf = FPDF(format="A5")
    pdf.set_auto_page_break(auto=True, margin=6)
    pdf.set_margins(6, 6, 6)
    pdf.add_page()
    page_w = pdf.w - pdf.l_margin - pdf.r_margin
    
    # Header
    pdf.set_font("Helvetica", 'B', 14)
    pdf.cell(0, 7, "LEAVE RECEIPT", ln=True, align='C')
    pdf.set_font("Helvetica", '', 8)
    pdf.cell(0, 4, f"LV-{leave_req.id:04d}  |  {_format_datetime(leave_req.created_at)}", ln=True, align='C')
    pdf.ln(2)
    
    # Layout: left details, right photo and QR
    y0 = pdf.get_y()
    gap = 2.0
    photo_size = 25.0
    qr_size = 32.0
    
    right_x = pdf.l_margin + page_w - qr_size
    photo_x = right_x
    left_x = pdf.l_margin
    left_w = right_x - gap - left_x
    
    # Photo box (top-right)
    if getattr(student, "profile_image", None) and student.profile_image:
        try:
            _place_image_with_exif(pdf, student.profile_image.path, x=photo_x, y=y0, w=photo_size, h=photo_size)
        except Exception:
            pdf.rect(photo_x, y0, photo_size, photo_size)
            pdf.set_xy(photo_x, y0 + (photo_size / 2) - 2)
            pdf.set_font("Helvetica", "", 6)
            pdf.multi_cell(photo_size, 3, "No\nPhoto", align="C")
    else:
        pdf.rect(photo_x, y0, photo_size, photo_size)
        pdf.set_xy(photo_x, y0 + (photo_size / 2) - 2)
        pdf.set_font("Helvetica", "", 6)
        pdf.multi_cell(photo_size, 3, "No\nPhoto", align="C")
    
    # QR code (generate on the fly and save to buffer)
    qr_y = y0 + photo_size + gap
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=8,
        border=2,
    )
    qr.add_data(f"LEAVE:{leave_req.pk}:{student.id}")
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white")
    qr_buffer = io.BytesIO()
    qr_img.save(qr_buffer, format='PNG')
    qr_buffer.seek(0)
    
    try:
        pdf.image(qr_buffer, x=photo_x, y=qr_y, w=qr_size, h=qr_size)
        pdf.set_xy(photo_x, qr_y + qr_size)
        pdf.set_font("Helvetica", "", 6)
        pdf.cell(qr_size, 3, "Scan", ln=True, align="C")
    except Exception:
        pass
    
    # Left column: details
    pdf.set_xy(left_x, y0)
    
    def kv(label: str, value: str, font_size: int = 7) -> None:
        if not value:
            return
        pdf.set_font("Helvetica", "B", font_size)
        pdf.cell(16, 3.5, f"{label}:", ln=0)
        pdf.set_font("Helvetica", "", font_size)
        pdf.multi_cell(left_w - 16, 3.5, str(value))
    
    kv("Name", student.get_full_name())
    kv("Roll", str(student.roll_number))
    kv("Dept", str(student.department or "N/A"))
    kv("Phone", str(student.phone_number or "N/A"), font_size=6)
    kv("Hostel", f"{student.hostel_name} / {student.room_number}")
    kv("From", leave_req.start_date.strftime('%d-%m-%Y'))
    kv("To", leave_req.end_date.strftime('%d-%m-%Y'))
    kv("Reason", leave_req.reason)
    kv("Warden", leave_req.get_warden_status_display())
    
    filename = f"leave_receipt_LV_{leave_req.id:04d}.pdf"
    return _pdf_response(filename, pdf)


def verify_gate_qr(request: HttpRequest, token: str) -> HttpResponse:
    parsed = _try_unsign_qr_token(token)
    if not parsed:
        return HttpResponseBadRequest("Invalid or expired QR code.")
    kind, pk, student_id = parsed
    if kind != "GATEPASS":
        return HttpResponseBadRequest("Invalid QR code type.")

    gate_req = get_object_or_404(GatePassRequest, pk=pk, student_id=student_id)
    student = gate_req.student
    
    # Create PDF (A5 size for compact receipt)
    pdf = FPDF(format="A5")
    pdf.set_auto_page_break(auto=True, margin=6)
    pdf.set_margins(6, 6, 6)
    pdf.add_page()
    page_w = pdf.w - pdf.l_margin - pdf.r_margin
    
    # Header
    pdf.set_font("Helvetica", 'B', 14)
    pdf.cell(0, 7, "GATE PASS RECEIPT", ln=True, align='C')
    pdf.set_font("Helvetica", '', 8)
    pdf.cell(0, 4, f"GP-{gate_req.id:04d}  |  {_format_datetime(gate_req.created_at)}", ln=True, align='C')
    pdf.ln(2)
    
    # Layout: left details, right photo and QR
    y0 = pdf.get_y()
    gap = 2.0
    photo_size = 25.0
    qr_size = 32.0
    
    right_x = pdf.l_margin + page_w - qr_size
    photo_x = right_x
    left_x = pdf.l_margin
    left_w = right_x - gap - left_x
    
    # Photo box (top-right)
    if getattr(student, "profile_image", None) and student.profile_image:
        try:
            _place_image_with_exif(pdf, student.profile_image.path, x=photo_x, y=y0, w=photo_size, h=photo_size)
        except Exception:
            pdf.rect(photo_x, y0, photo_size, photo_size)
            pdf.set_xy(photo_x, y0 + (photo_size / 2) - 2)
            pdf.set_font("Helvetica", "", 6)
            pdf.multi_cell(photo_size, 3, "No\nPhoto", align="C")
    else:
        pdf.rect(photo_x, y0, photo_size, photo_size)
        pdf.set_xy(photo_x, y0 + (photo_size / 2) - 2)
        pdf.set_font("Helvetica", "", 6)
        pdf.multi_cell(photo_size, 3, "No\nPhoto", align="C")
    
    # QR code (generate on the fly and save to buffer)
    qr_y = y0 + photo_size + gap
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=8,
        border=2,
    )
    qr.add_data(f"GATEPASS:{gate_req.pk}:{student.id}")
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white")
    qr_buffer = io.BytesIO()
    qr_img.save(qr_buffer, format='PNG')
    qr_buffer.seek(0)
    
    try:
        pdf.image(qr_buffer, x=photo_x, y=qr_y, w=qr_size, h=qr_size)
        pdf.set_xy(photo_x, qr_y + qr_size)
        pdf.set_font("Helvetica", "", 6)
        pdf.cell(qr_size, 3, "Scan", ln=True, align="C")
    except Exception:
        pass
    
    # Left column: details
    pdf.set_xy(left_x, y0)
    
    def kv(label: str, value: str, font_size: int = 7) -> None:
        if not value:
            return
        pdf.set_font("Helvetica", "B", font_size)
        pdf.cell(16, 3.5, f"{label}:", ln=0)
        pdf.set_font("Helvetica", "", font_size)
        pdf.multi_cell(left_w - 16, 3.5, str(value))
    
    kv("Name", student.get_full_name())
    kv("Roll", str(student.roll_number))
    kv("Dept", str(student.department or "N/A"))
    kv("Phone", str(student.phone_number or "N/A"), font_size=6)
    kv("Hostel", f"{student.hostel_name} / {student.room_number}")
    kv("Depart", _format_datetime(gate_req.from_time))
    kv("Return", _format_datetime(gate_req.to_time))
    kv("Reason", gate_req.reason)
    kv("Status", gate_req.get_status_display())
    
    filename = f"gate_pass_GP_{gate_req.id:04d}.pdf"
    return _pdf_response(filename, pdf)


@login_required
def create_gate_request(request: HttpRequest) -> HttpResponse:
    user: User = request.user  # type: ignore
    if user.role != User.Roles.STUDENT:
        return HttpResponseForbidden("Only students can create gate pass requests.")

    if request.method == 'POST':
        reason = request.POST.get('reason', '').strip()
        from_time = _parse_datetime_string(request.POST.get('from_time'))
        to_time = _parse_datetime_string(request.POST.get('to_time'))

        # Gate pass timing rules: strictly between 6:00 AM and 7:00 PM
        from datetime import time
        local_from = timezone.localtime(from_time).time() if from_time else None
        local_to = timezone.localtime(to_time).time() if to_time else None
        allowed_start = time(6, 0)
        allowed_end = time(19, 0)
        
        is_valid_time = True
        if local_from and local_to:
            if not (allowed_start <= local_from <= allowed_end) or not (allowed_start <= local_to <= allowed_end):
                is_valid_time = False

        if not reason:
            messages.error(request, 'Please provide a reason for your gate pass request.')
        elif not from_time or not to_time:
            messages.error(request, 'Please provide valid departure and return timings.')
        elif not is_valid_time:
            messages.error(request, 'Gate Pass requests are allowed only between 6:00 AM and 7:00 PM.')
        elif from_time >= to_time:
            messages.error(request, 'Return time must be after departure time.')
        elif not user.warden:
            messages.error(request, 'No warden assigned. Please contact the administrator.')
        else:
            GatePassRequest.objects.create(
                student=user,
                reason=reason,
                from_time=from_time,
                to_time=to_time,
            )
            messages.success(request, 'Gate pass request submitted to your warden.')
            return redirect('dashboard')

    return render(request, 'requests/gate_form.html', {'user_obj': user})


@login_required
def create_leave_request(request: HttpRequest) -> HttpResponse:
    user: User = request.user  # type: ignore
    if user.role != User.Roles.STUDENT:
        return HttpResponseForbidden("Only students can create leave requests.")

    if request.method == 'POST':
        reason = request.POST.get('reason', '').strip()
        start_date = request.POST.get('start_date')
        end_date = request.POST.get('end_date')

        if not reason:
            messages.error(request, 'Please provide a reason for your leave request.')
        elif not start_date or not end_date:
            messages.error(request, 'Please provide valid start and end dates.')
        elif start_date > end_date:
            messages.error(request, 'End date must be on or after start date.')
        elif not user.advisor or not user.hod or not user.warden:
            messages.error(request, 'Advisor/HOD/Warden assignment missing. Please contact the administrator.')
        else:
            LeaveRequest.objects.create(
                student=user,
                reason=reason,
                start_date=start_date,
                end_date=end_date,
            )
            # Notify parents that a leave request has been submitted
            parent_message = (
                f"Your ward {user.get_full_name()} has submitted a leave request from {start_date} to {end_date}. "
                f"Reason: {reason}."
            )
            _send_sms_to_parents(user, parent_message)
            messages.success(request, 'Leave request submitted to your advisor.')
            return redirect('dashboard')

    return render(request, 'requests/leave_form.html', {'user_obj': user})


@login_required
def advisor_pending(request: HttpRequest) -> HttpResponse:
    advisor: User = request.user  # type: ignore
    pending = LeaveRequest.objects.filter(advisor_status=RequestStatus.PENDING, student__advisor=advisor)
    return render(request, 'requests/advisor_pending.html', {'items': pending, 'user_obj': advisor})


@login_required
def hod_pending(request: HttpRequest) -> HttpResponse:
    hod: User = request.user  # type: ignore
    pending = LeaveRequest.objects.filter(
        advisor_status=RequestStatus.APPROVED,
        hod_status=RequestStatus.PENDING,
        student__hod=hod,
    )
    return render(request, 'requests/hod_pending.html', {'items': pending, 'user_obj': hod})


@login_required
def warden_gate_pending(request: HttpRequest) -> HttpResponse:
    warden: User = request.user  # type: ignore
    pending = GatePassRequest.objects.filter(status=RequestStatus.PENDING, student__warden=warden)
    return render(request, 'requests/warden_gate_pending.html', {'items': pending, 'user_obj': warden})


@login_required
def warden_leave_pending(request: HttpRequest) -> HttpResponse:
    warden: User = request.user  # type: ignore
    # Requests ready for warden approval (advisor AND HOD approved)
    pending = LeaveRequest.objects.filter(
        hod_status=RequestStatus.APPROVED,
        warden_status=RequestStatus.PENDING,
        student__warden=warden,
    )
    
    # Also show requests still in approval pipeline (for info)
    in_advisor_queue = LeaveRequest.objects.filter(
        advisor_status=RequestStatus.PENDING,
        student__warden=warden,
    )
    in_hod_queue = LeaveRequest.objects.filter(
        advisor_status=RequestStatus.APPROVED,
        hod_status=RequestStatus.PENDING,
        student__warden=warden,
    )
    
    return render(request, 'requests/warden_leave_pending.html', {
        'items': pending,
        'in_advisor_queue': in_advisor_queue,
        'in_hod_queue': in_hod_queue,
        'user_obj': warden
    })


@login_required
def warden_gate_action(request: HttpRequest, pk: int) -> HttpResponse:
    gate_req = get_object_or_404(GatePassRequest, pk=pk)
    if gate_req.student.warden != request.user:
        return HttpResponseForbidden("You are not assigned to this student.")

    action = request.GET.get('action')
    if action == 'approve':
        gate_req.status = RequestStatus.APPROVED
        gate_req.save()
        _generate_qr_and_attach(gate_req, _qr_url(request, "GATEPASS", gate_req.pk, gate_req.student_id))
        message = (
            f"Your gate pass request has been APPROVED. Departure: {_format_datetime(gate_req.from_time)}, "
            f"Return: {_format_datetime(gate_req.to_time)}. Reason: {gate_req.reason}"
        )
        _send_sms_to_student(gate_req.student, message)
        parent_message = (
            f"Your ward {gate_req.student.get_full_name()} has been granted gate pass from {_format_datetime(gate_req.from_time)} "
            f"to {_format_datetime(gate_req.to_time)}. Reason: {gate_req.reason}."
        )
        _send_sms_to_parents(gate_req.student, parent_message)
    elif action == 'reject':
        gate_req.status = RequestStatus.REJECTED
        gate_req.save()
        message = (
            f"Your gate pass request has been REJECTED by the warden. Reason: {gate_req.reason}. "
            "Please contact the warden for more details."
        )
        _send_sms_to_student(gate_req.student, message)
    return redirect('dashboard')


@login_required
def advisor_leave_action(request: HttpRequest, pk: int) -> HttpResponse:
    leave = get_object_or_404(LeaveRequest, pk=pk)
    if leave.student.advisor != request.user:
        return HttpResponseForbidden("You are not assigned to this student.")

    action = request.GET.get('action')
    leave.advisor_status = RequestStatus.APPROVED if action == 'approve' else RequestStatus.REJECTED
    leave.save()

    if action == 'approve':
        message = (
            f"Your leave request has been APPROVED by Advisor. From: {leave.start_date}, "
            f"To: {leave.end_date}. Reason: {leave.reason}. Waiting for HOD approval."
        )
    else:
        message = (
            f"Your leave request has been REJECTED by Advisor. Reason: {leave.reason}. "
            "Please contact the advisor for more details."
        )
    _send_sms_to_student(leave.student, message)
    return redirect('dashboard')


@login_required
def hod_leave_action(request: HttpRequest, pk: int) -> HttpResponse:
    leave = get_object_or_404(LeaveRequest, pk=pk)
    if leave.student.hod != request.user:
        return HttpResponseForbidden("You are not assigned to this student.")

    if leave.advisor_status != RequestStatus.APPROVED:
        messages.warning(request, 'Advisor approval is pending for this request.')
        return redirect('dashboard')

    action = request.GET.get('action')
    leave.hod_status = RequestStatus.APPROVED if action == 'approve' else RequestStatus.REJECTED
    leave.save()

    if action == 'approve':
        message = (
            f"Your leave request has been APPROVED by HOD. From: {leave.start_date}, "
            f"To: {leave.end_date}. Reason: {leave.reason}. Waiting for Warden approval."
        )
    else:
        message = (
            f"Your leave request has been REJECTED by HOD. Reason: {leave.reason}. "
            "Please contact the HOD for more details."
        )
    _send_sms_to_student(leave.student, message)
    return redirect('dashboard')


@login_required
def warden_leave_action(request: HttpRequest, pk: int) -> HttpResponse:
    leave = get_object_or_404(LeaveRequest, pk=pk)
    if leave.student.warden != request.user:
        return HttpResponseForbidden("You are not assigned to this student.")

    if leave.hod_status != RequestStatus.APPROVED:
        messages.warning(request, 'HOD approval is pending for this request.')
        return redirect('dashboard')

    action = request.GET.get('action')
    if action == 'approve':
        leave.warden_status = RequestStatus.APPROVED
        leave.save()
        
        # Increment the student's leave count ONLY on final Warden approval
        # Add the actual duration in days
        student_obj = leave.student
        duration_days = (leave.end_date - leave.start_date).days + 1
        if duration_days < 1:
            duration_days = 1  # Failsafe
        
        student_obj.leave_count += duration_days
        student_obj.save(update_fields=['leave_count'])

        _generate_qr_and_attach(leave, _qr_url(request, "LEAVE", leave.pk, leave.student_id))
        parent_message = (
            f"Your ward {leave.student.get_full_name()} has been granted leave from {leave.start_date.strftime('%d-%m-%Y')} "
            f"to {leave.end_date.strftime('%d-%m-%Y')}. Reason: {leave.reason}."
        )
        _send_sms_to_parents(leave.student, parent_message)

        student_message = (
            f"Your leave request has been APPROVED by Warden. From: {leave.start_date.strftime('%d-%m-%Y')}, To: {leave.end_date.strftime('%d-%m-%Y')}. "
            f"Reason: {leave.reason}. You can now download your leave receipt."
        )
        _send_sms_to_student(leave.student, student_message)
    else:
        leave.warden_status = RequestStatus.REJECTED
        leave.save()
        message = (
            f"Your leave request has been REJECTED by Warden. Reason: {leave.reason}. "
            "Please contact the warden for more details."
        )
        _send_sms_to_student(leave.student, message)
    return redirect('dashboard')


@login_required
def gate_receipt_pdf(request: HttpRequest, pk: int) -> HttpResponse:
    gate_req = get_object_or_404(GatePassRequest, pk=pk)
    user: User = request.user  # type: ignore

    if user.role == User.Roles.STUDENT and gate_req.student != user:
        return HttpResponseForbidden("You do not have access to this receipt.")
    if user.role == User.Roles.WARDEN and gate_req.student.warden != user:
        return HttpResponseForbidden("You are not assigned to this student.")

    # Compact A5-style slip for readability while keeping size modest.
    pdf = FPDF(format="A5")
    pdf.set_auto_page_break(auto=True, margin=8)
    pdf.set_margins(8, 8, 8)
    pdf.add_page()
    page_w = pdf.w - pdf.l_margin - pdf.r_margin

    # Header
    pdf.set_font("Helvetica", 'B', 14)
    pdf.cell(0, 8, "Gate Pass Receipt", ln=True, align='C')
    pdf.set_font("Helvetica", '', 9)
    pdf.cell(0, 5, f"GP-{gate_req.id:04d}  -  {_format_datetime(gate_req.created_at)}", ln=True, align='C')
    pdf.ln(3)

    # Layout: left details, right area contains photo and QR side-by-side
    y0 = pdf.get_y()
    gap = 3.0
    photo_size = 30.0
    qr_size = 36.0

    # Position QR at far right and photo immediately to its left (side-by-side)
    qr_x = pdf.l_margin + page_w - qr_size
    photo_x = qr_x - gap - photo_size
    left_x = pdf.l_margin
    left_w = photo_x - gap - left_x

    # Photo box (top-right, left of QR)
    if getattr(gate_req.student, "profile_image", None) and gate_req.student.profile_image:
        _place_image_with_exif(pdf, gate_req.student.profile_image.path, x=photo_x, y=y0, w=photo_size, h=photo_size)
    else:
        pdf.rect(photo_x, y0, photo_size, photo_size)
        pdf.set_xy(photo_x, y0 + (photo_size / 2) - 2)
        pdf.set_font("Helvetica", "", 7)
        pdf.multi_cell(photo_size, 4, "No\nPhoto", align="C")

    # QR (beside photo)
    if gate_req.qr_image:
        _place_image_with_exif(pdf, gate_req.qr_image.path, x=qr_x, y=y0, w=qr_size, h=qr_size)
        pdf.set_xy(qr_x, y0 + qr_size)
        pdf.set_font("Helvetica", "", 7)
        pdf.cell(qr_size, 4, "Scan to verify", ln=True, align="C")

    # Left column: details
    pdf.set_xy(left_x, y0)

    def kv(label: str, value: str) -> None:
        if not value:
            return
        pdf.set_font("Helvetica", "B", 8)
        pdf.cell(18, 4.5, f"{label}:", ln=0)
        pdf.set_font("Helvetica", "", 8)
        pdf.multi_cell(left_w - 18, 4.5, value)

    kv("Name", gate_req.student.get_full_name())
    kv("Roll", str(gate_req.student.roll_number))
    kv("Hostel", f"{gate_req.student.hostel_name} / {gate_req.student.room_number}")
    kv("From", _format_datetime(gate_req.from_time))
    kv("To", _format_datetime(gate_req.to_time))
    kv("Status", gate_req.get_status_display())

    filename = f"gate_pass_{gate_req.id}.pdf"
    return _pdf_response(filename, pdf)


@login_required
def leave_receipt_pdf(request: HttpRequest, pk: int) -> HttpResponse:
    leave_req = get_object_or_404(LeaveRequest, pk=pk)
    user: User = request.user  # type: ignore

    if user.role == User.Roles.STUDENT and leave_req.student != user:
        return HttpResponseForbidden("You do not have access to this receipt.")
    if user.role == User.Roles.WARDEN and leave_req.student.warden != user:
        return HttpResponseForbidden("You are not assigned to this student.")

    # Half A4 size: A4 is 210mm x 297mm, half is 210mm x 148.5mm
    pdf = FPDF(format=(210, 148.5))
    pdf.set_auto_page_break(auto=False)
    pdf.set_margins(10, 10, 10)
    pdf.add_page()
    page_w = pdf.w - pdf.l_margin - pdf.r_margin
    page_h = pdf.h - pdf.t_margin - pdf.b_margin

    # Header
    pdf.set_font("Helvetica", 'B', 16)
    pdf.cell(0, 10, "Leave Approval Receipt", ln=True, align='C')
    
    # Receipt ID and Generated date on same line with separator
    pdf.set_font("Helvetica", '', 9)
    receipt_id = f"Receipt ID: LV-{leave_req.id:04d}"
    generated = f"Generated: {_format_datetime(leave_req.created_at)}"
    
    # Position Receipt ID on left
    receipt_y = pdf.get_y()
    receipt_id_width = pdf.get_string_width(receipt_id)
    pdf.cell(receipt_id_width, 5, receipt_id, ln=0)
    
    # Draw vertical line separator at center
    line_x = pdf.l_margin + page_w / 2
    pdf.line(line_x, receipt_y, line_x, receipt_y + 5)
    
    # Position Generated on right side
    pdf.set_x(line_x + 3)
    pdf.cell(page_w / 2 - 3, 5, generated, ln=True)
    pdf.ln(5)

    # Layout: left details, right area contains photo and QR side-by-side
    y0 = pdf.get_y()
    gap = 4.0
    photo_size = 35.0
    qr_size = 40.0

    # Position QR at far right and photo immediately to its left (side-by-side)
    qr_x = pdf.l_margin + page_w - qr_size
    photo_x = qr_x - gap - photo_size
    left_x = pdf.l_margin
    left_w = photo_x - gap - left_x

    # Photo box (top-right) - ensure it's straight (no rotation)
    photo_y = y0
    if getattr(leave_req.student, "profile_image", None) and leave_req.student.profile_image:
        try:
            from PIL import Image, ImageOps
            with Image.open(leave_req.student.profile_image.path) as img:
                # Apply EXIF orientation to get straight image (no rotation)
                img = ImageOps.exif_transpose(img)
                img = img.convert("RGB")
                # Calculate size to fit within square while maintaining aspect ratio
                max_dim = int(photo_size * 3.78)  # Convert mm to pixels (approx)
                img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                buf.seek(0)
                # Place image maintaining aspect ratio within the square
                pdf.image(buf, x=photo_x, y=photo_y, w=photo_size, h=photo_size, type="PNG")
        except Exception:
            try:
                # Fallback: use _place_image_with_exif which handles orientation
                _place_image_with_exif(pdf, leave_req.student.profile_image.path, x=photo_x, y=photo_y, w=photo_size, h=photo_size)
            except Exception:
                pdf.rect(photo_x, photo_y, photo_size, photo_size)
                pdf.set_xy(photo_x, photo_y + (photo_size / 2) - 2)
                pdf.set_font("Helvetica", "", 7)
                pdf.multi_cell(photo_size, 4, "No\nPhoto", align="C")
    else:
        pdf.rect(photo_x, photo_y, photo_size, photo_size)
        pdf.set_xy(photo_x, photo_y + (photo_size / 2) - 2)
        pdf.set_font("Helvetica", "", 7)
        pdf.multi_cell(photo_size, 4, "No\nPhoto", align="C")

    # QR (beside photo)
    if leave_req.qr_image:
        _place_image_with_exif(pdf, leave_req.qr_image.path, x=qr_x, y=photo_y, w=qr_size, h=qr_size)
        pdf.set_xy(qr_x, photo_y + qr_size + 2)
        pdf.set_font("Helvetica", "", 8)
        pdf.cell(qr_size, 4, "Scan to verify", ln=True, align="C")

    # Left column: details
    pdf.set_xy(left_x, y0)

    def kv(label: str, value: str) -> None:
        if not value:
            value = "N/A"
        pdf.set_font("Helvetica", "B", 9)
        label_width = 30
        pdf.cell(label_width, 5, f"{label}:", ln=0)
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(left_w - label_width, 5, str(value), ln=True)

    # Student section
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 6, "Student", ln=True)
    pdf.set_font("Helvetica", "", 9)
    kv("Name", leave_req.student.get_full_name())
    kv("Roll No", str(leave_req.student.roll_number) if leave_req.student.roll_number else "")
    kv("Dept", str(leave_req.student.department) if leave_req.student.department else "")
    kv("Hostel", str(leave_req.student.hostel_name) if leave_req.student.hostel_name else "")
    kv("Room", str(leave_req.student.room_number) if leave_req.student.room_number else "")
    
    pdf.ln(3)
    
    # Leave section
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 6, "Leave", ln=True)
    pdf.set_font("Helvetica", "", 9)
    kv("Reason", leave_req.reason)
    kv("Start", leave_req.start_date.strftime('%d-%m-%Y'))
    kv("End", leave_req.end_date.strftime('%d-%m-%Y'))
    kv("Advisor", leave_req.get_advisor_status_display())
    kv("HOD", leave_req.get_hod_status_display())
    kv("Warden", leave_req.get_warden_status_display())

    filename = f"leave_pass_{leave_req.id}.pdf"
    return _pdf_response(filename, pdf)